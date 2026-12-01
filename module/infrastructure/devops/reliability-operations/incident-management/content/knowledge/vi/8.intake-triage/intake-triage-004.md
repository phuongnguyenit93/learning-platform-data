# Xác định thời điểm bắt đầu và phạm vi bị ảnh hưởng

Khi một cảnh báo kích hoạt lúc 09:12, điều đó **không chứng minh sự cố bắt đầu lúc 09:12**. Người dùng có thể đã gặp lỗi từ 09:03; một batch chạy mỗi giờ có thể đã ghi dữ liệu sai từ đêm trước; một dashboard tổng hợp có thể chỉ phát hiện vấn đề khi đủ mẫu; hoặc telemetry bị trễ khiến sự kiện cũ xuất hiện trong log sau khi hệ thống đã phục hồi. Cùng lúc, câu “toàn bộ dịch vụ bị ảnh hưởng” có thể quá rộng: chỉ một region, một phiên bản client, một nhóm tenant hay một hành trình cụ thể mới thực sự gặp vấn đề.

**Xác định thời điểm bắt đầu và phạm vi bị ảnh hưởng** là kỹ năng dựng lại hai ranh giới quan trọng của incident: **khi nào tác động tới người dùng bắt đầu, và tác động bao phủ những ai, thao tác nào, vùng nào, trong khoảng nào**. Kết quả phải đủ chính xác để hỗ trợ triage, phân cấp SEV, chọn biện pháp giảm thiểu, truyền thông và đo thời gian ảnh hưởng; đồng thời phải thể hiện rõ sai số và những phần chưa quan sát được.

Bài học thuộc chương **Tiếp nhận và đánh giá** của module `DEVOPS_INCIDENT_MANAGEMENT`. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nội dung này tập trung vào **impact onset và impact scope trong intake/triage**; đây là một đánh giá có thể cập nhật theo bằng chứng mới, không phải lời khẳng định rằng nguyên nhân gốc đã được xác định.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **impact onset, detection time, declaration time, event time, ingestion time, mitigation time và recovery time**.
2. Ước lượng onset bằng khoảng thời gian có căn cứ thay vì tạo timestamp chính xác giả.
3. Xử lý clock skew, sampling, telemetry delay, missing data, batch workload và nguồn quan sát không đầy đủ.
4. Xác định phạm vi theo user journey, operation, tenant, region, client version, dependency và dữ liệu.
5. Phân loại **confirmed affected, likely affected, checked unaffected và unknown/unobserved**.
6. Tạo timeline và impact snapshot có nguồn, time range, query, confidence, giới hạn và owner.
7. Dùng onset/scope để cung cấp đầu vào cho IC, SEV, communications và các quyết định ứng cứu.

## 1. Hai câu hỏi phải trả lời riêng

**Thời điểm bắt đầu** và **phạm vi bị ảnh hưởng** liên hệ chặt chẽ nhưng không thể thay thế nhau.

- *Onset:* tác động đầu tiên tới người dùng hoặc nghiệp vụ có bằng chứng xuất hiện khi nào? Đây thường là một mốc ước tính hoặc một khoảng.
- *Scope:* nhóm người dùng, hành trình, operations, vùng, phiên bản, dependency hoặc dữ liệu nào bị tác động? Phần nào đã kiểm tra mà chưa thấy ảnh hưởng? Phần nào chưa thể quan sát?

Ví dụ:

> Từ khoảng 09:02–09:05 UTC, một phần logical checkout operations trên production tại region A bị timeout sau khi đi qua Inventory. Đã xác nhận ảnh hưởng trên web client v5.8 và tenant thuộc cohort X; mobile và region B chưa có bằng chứng ảnh hưởng, nhưng chưa được kiểm tra đầy đủ. Một số payment operations ở trạng thái pending/unknown và đang được đối soát.

Mô tả này tốt hơn:

> Checkout lỗi từ 09:04, ảnh hưởng toàn bộ người dùng.

Vì mô tả thứ nhất tách **khoảng onset**, **phạm vi xác nhận**, **phần chưa biết** và **hậu quả nghiệp vụ**. Nó cũng không khẳng định nguyên nhân chỉ từ việc Inventory xuất hiện trên đường đi.

### 1.1. Không đồng nhất các mốc thời gian

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| **Impact onset** | Tác động người dùng/nghiệp vụ bắt đầu | Logical checkout operation đầu tiên thất bại hoặc dữ liệu bắt đầu sai |
| **Event time** | Thời điểm sự kiện xảy ra tại nguồn | Request timeout tại service |
| **Detection time** | Hệ thống hoặc con người nhận ra tín hiệu | Alert firing hoặc Support nhận phản ánh |
| **Ingestion time** | Collector/stream nhận sự kiện | Log tới hệ phân tích trễ 90 giây |
| **Declaration time** | Incident được declare/phân cấp theo policy | IC mở incident lúc 09:18 |
| **Mitigation applied** | Controller/lệnh nhận thay đổi | Rollback command được chấp nhận |
| **Mitigation effective** | Hành vi hệ thống thực sự thay đổi | Traffic mới rời revision lỗi |
| **Recovery verified** | User/business outcome đạt tiêu chí | Checkout completion ổn định qua cửa sổ phù hợp |

Alert có thể phát hiện muộn; event có thể được ingest muộn; lệnh mitigation có thể được chấp nhận trước khi traffic đổi. Nếu dùng nhầm một mốc làm onset, báo cáo thời lượng và mức độ ảnh hưởng sẽ sai.

## 2. Định nghĩa onset theo tác động, không theo lúc phát hiện

Impact onset là **thời điểm sớm nhất có thể bảo vệ bằng bằng chứng** mà người dùng hoặc nghiệp vụ bắt đầu chịu ảnh hưởng trong phạm vi đang xét. Tùy loại dịch vụ, onset có thể là:

- Request đầu tiên thất bại trong một journey quan trọng.
- Tỷ lệ hoàn tất bắt đầu suy giảm vượt ngưỡng đã định.
- Dữ liệu được ghi sai hoặc stale vượt cam kết freshness.
- Batch đầu tiên bỏ lỡ deadline.
- Giao dịch bắt đầu ở trạng thái pending/unknown bất thường.
- Một nhóm tenant/client không còn truy cập được chức năng.
- Quyền truy cập sai bắt đầu có hiệu lực.

Không nhất thiết onset là thời điểm CPU tăng, deployment hoàn tất hay alert firing. Những mốc đó có thể là **dấu hiệu liên quan**; cần liên kết với tác động thực tế.

### 2.1. Onset có thể là khoảng, không phải một giây

Giả sử:

- 09:00–09:05: business completion bình thường.
- 09:05–09:10: không có dữ liệu đủ tin cậy do collector gián đoạn.
- 09:10–09:15: 5% logical operations thất bại.
- 09:17: alert firing.

Không thể kết luận onset đúng 09:10. Có thể ghi:

> Impact onset nằm trong khoảng **sau 09:05 và không muộn hơn 09:15 UTC**, với độ tin cậy trung bình; telemetry bị thiếu trong cửa sổ 09:05–09:10.

Nếu nguồn có request cụ thể lúc 09:08:32 cho thấy tác động đã xảy ra, khoảng onset có thể được thu hẹp. Nếu không, giữ khoảng sai số.

### 2.2. Ba khái niệm onset hữu ích

- **Earliest plausible onset:** mốc sớm nhất có thể đã bắt đầu dựa trên bằng chứng và giới hạn quan sát.
- **Latest confirmed onset bound:** mốc muộn nhất mà tại đó tác động chắc chắn đã xuất hiện.
- **Best estimate:** ước lượng trung tâm nếu phương pháp và dữ liệu hỗ trợ; phải giữ khoảng và confidence bên cạnh.

Ví dụ, metric 5 phút cho thấy bucket 09:10–09:15 đã xấu, bucket trước 09:05–09:10 tốt nhưng có khoảng mất telemetry. Có thể ghi:

| Trường | Giá trị |
|---|---|
| Earliest plausible | Sau 09:05 UTC |
| Latest confirmed bound | Không muộn hơn 09:15 UTC |
| Best estimate | Chưa đủ dữ liệu để đưa ra |
| Confidence | Medium/low tùy độ tin cậy của nguồn |
| Limitation | Missing telemetry 09:05–09:10 |

Không lấy trung điểm 09:10 rồi ghi như fact. Nếu tổ chức yêu cầu một con số cho dashboard, phải lưu **phương pháp ước lượng và khoảng gốc**.

## 3. Xây timeline bằng nguồn dữ liệu có ngữ nghĩa rõ

### 3.1. Xác định mỗi nguồn ghi thời gian nào

| Nguồn | Mốc thường có | Câu hỏi kiểm tra |
|---|---|---|
| Edge gateway | Request arrival/response | Timestamp theo clock nào? Có request bị chặn trước service không? |
| Application logs | Event/exception time | App clock có đồng bộ? Log được buffer hay flush trễ? |
| Distributed traces | Span start/end và collector time | Sampling có bỏ request lỗi hoặc request thành công không? |
| Metrics | Bucket/window evaluation | Bucket là thời gian sự kiện hay lúc scrape/ingest? |
| Business ledger | Commit/recorded time | Commit time khác request time và provider event time ra sao? |
| Queue | Enqueue, delivery, ACK, completion | Timestamp producer, broker và worker có cùng clock không? |
| Deployment audit | Requested/accepted/started/completed | Mốc nào phản ánh actual serving behavior? |
| Client/RUM | Client event time | Device clock, offline buffer, timezone và consent ảnh hưởng thế nào? |
| Support case | Customer observed/reported time | Khách hàng nhớ mốc chính xác hay chỉ khoảng? |
| Vendor status | Provider event/update time | Đây là lúc provider gặp lỗi hay lúc họ công bố? |

**Không trộn event time và ingestion time trong một timeline mà không gắn nhãn.** Một log đến sau có thể mô tả sự kiện đã xảy ra trước đó.

### 3.2. Timestamp chuẩn

Trong incident record, ưu tiên ISO 8601 có timezone, ví dụ `2026-11-20T09:12:30Z`. Nếu có timestamp địa phương, giữ offset:

- `2026-11-20T16:12:30+07:00`
- `2026-11-20T09:12:30Z`

Hai mốc trên biểu diễn cùng thời điểm. Không lưu chỉ “9:12” hoặc “16:12” mà không ghi timezone. Với các hệ thống chạy ở nhiều khu vực, dùng UTC làm mốc đối chiếu chung; lịch vận hành vẫn có thể hiển thị giờ địa phương.

### 3.3. Clock skew và timestamp không đáng tin

Clock skew xảy ra khi đồng hồ giữa host, container, client, database, broker hoặc vendor lệch nhau. Nếu app server chậm 45 giây so với edge, log app có thể trông như xuất hiện sau một event downstream dù thực tế xảy ra trước.

Kiểm tra:

- NTP/time synchronization và trạng thái đồng hồ ở các host liên quan.
- Timestamp tạo ở client hay server; có thể bị người dùng chỉnh giờ không?
- Timestamp là wall clock hay monotonic clock?
- Event được buffer, retry hoặc replay không?
- Correlation ID/trace ID có cho phép ghép cùng một thao tác qua các nguồn không?
- Có sequence number, queue offset hoặc audit ordering đáng tin hơn timestamp không?

Khi clock skew chưa được giải quyết, **không sắp thứ tự sự kiện chỉ theo timestamp**. Ghi sai số ước tính và dùng quan hệ nhân quả/sequence để dựng timeline. Nếu cần, nêu rằng thứ tự giữa hai event chưa xác định được.

## 4. Khoanh onset bằng cách so sánh trước và sau

Một phương pháp thực tế là tìm **ranh giới giữa cửa sổ cuối cùng được xác nhận bình thường và cửa sổ đầu tiên được xác nhận có tác động**.

### 4.1. Temporal bracketing

1. Chọn business SLI/telemetry đại diện cho hành trình.
2. Xác định cửa sổ gần nhất trước sự cố đã đạt baseline/guardrail.
3. Xác định cửa sổ đầu tiên có bằng chứng impact.
4. Thu hẹp khoảng bằng dữ liệu có độ phân giải cao hơn nếu sẵn có.
5. Ghi khoảng onset, nguồn, độ phân giải và giới hạn.

Ví dụ:

| Cửa sổ UTC | Logical completion | Đánh giá |
|---|---:|---|
| 09:00–09:05 | 99,7% | Bình thường theo baseline |
| 09:05–09:10 | Không có dữ liệu đầy đủ | Unknown |
| 09:10–09:15 | 91,2% | Impact đã xác nhận |
| 09:15–09:20 | 83,4% | Tác động nặng hơn |

Kết luận phù hợp: onset sau 09:05 và không muộn hơn 09:15 trong phạm vi metric; chưa thể thu hẹp hơn nếu không có nguồn khác.

### 4.2. Tìm kiếm theo độ phân giải

Nếu metric có bucket 5 phút, log có timestamp từng event và ledger có commit time, hãy kết hợp chúng. Nhưng đừng giả định log chi tiết bao phủ toàn bộ traffic. Có thể dùng:

- Business ledger để xác nhận side effect.
- Edge request records để tìm request gốc.
- Traces để hiểu đường đi của một mẫu.
- Deployment/change audit để kiểm tra tương quan.
- Support/RUM để tìm thời điểm người dùng đầu tiên báo lỗi.

Một event đầu tiên trong log chỉ chứng minh **đã có ít nhất một event quan sát được tại thời điểm đó**, không nhất thiết là event đầu tiên thật sự.

### 4.3. Binary search trên khoảng thời gian

Nếu truy vấn lịch sử có thể chạy lại theo time range, có thể chia đôi khoảng để tìm bucket đầu tiên vượt ngưỡng. Phương pháp này chỉ hữu ích khi:

- Dữ liệu còn đầy đủ và query semantics ổn định.
- Metric có tính so sánh qua các bucket.
- Không có thay đổi lớn về sampling hoặc traffic.
- Ngưỡng được định nghĩa trước, không chọn sau để tạo kết quả mong muốn.

Nếu dữ liệu bị thiếu ở một nửa khoảng, binary search không thể lấp chỗ trống. Ghi giới hạn và dùng nguồn độc lập.

## 5. Phân biệt onset của triệu chứng, onset của business impact và trigger kỹ thuật

Một incident có thể có nhiều mốc “bắt đầu” hợp lệ, tùy câu hỏi:

| Loại onset | Ví dụ | Dùng để trả lời |
|---|---|---|
| **Change onset** | Release được rollout lúc 09:00 | Khi nào thay đổi có thể bắt đầu tác động? |
| **Technical symptom onset** | Inventory latency bắt đầu tăng lúc 09:03 | Khi nào tín hiệu kỹ thuật xuất hiện? |
| **User impact onset** | Checkout completion giảm từ 09:05 | Khi nào người dùng bắt đầu chịu ảnh hưởng? |
| **Data impact onset** | Ledger bắt đầu có duplicate từ 09:07 | Khi nào correctness bị ảnh hưởng? |
| **Detection onset** | Alert firing lúc 09:12 | Khi nào hệ thống/đội phát hiện? |

Đừng dùng change onset thay cho user impact onset trong báo cáo khách hàng. Tuy nhiên, cả hai đều có giá trị cho điều tra và postmortem.

### 5.1. Tác động có thể bắt đầu trước khi service phát lỗi

Một job batch ghi dữ liệu sai nhưng API vẫn trả 200; người dùng chỉ nhìn thấy báo cáo sai vào sáng hôm sau. Có thể:

- Data impact onset: thời điểm job ghi sai.
- User-visible impact onset: thời điểm báo cáo sai được phát hành/được xem.
- Detection: lúc người dùng hoặc kiểm tra chất lượng phát hiện.

Hồ sơ nên giữ cả các mốc theo loại tác động, không ép mọi thứ thành một timestamp.

### 5.2. Tác động có thể xuất hiện trước deployment gần nhất

Một release mới có thể chỉ làm lộ một cấu hình cũ hoặc dữ liệu đã sai từ trước. Nếu user impact bắt đầu trước release, không được kết luận release là nguyên nhân duy nhất. Ghi các mốc riêng và tiếp tục điều tra.

## 6. Xác định phạm vi theo nhiều chiều

Impact scope không chỉ là “bao nhiêu phần trăm traffic”. Hãy xác định **đối tượng, chức năng, địa lý, phiên bản, thời gian và loại kết quả**.

| Chiều | Phân đoạn ví dụ | Vì sao quan trọng |
|---|---|---|
| User/account | Anonymous, authenticated, account class | Một nhóm có thể bị khóa trong khi nhóm khác hoạt động |
| Tenant/customer | Tenant ID/cohort/gói dịch vụ | B2B impact thường tập trung theo tenant |
| Region/zone | Region A/B, zone 1/2 | Traffic routing và failover không đồng đều |
| Client | Web, iOS, Android, SDK, app version | Bug có thể chỉ xảy ra trên phiên bản cụ thể |
| Journey | Login, search, checkout, reporting | Một service có nhiều hành trình với mức impact khác nhau |
| Operation | Create, read, update, refund, callback | Side effect và mức độ đúng sai khác nhau |
| Dependency | Identity, payment, DNS, queue, database | Lỗi lan qua service và tạo tác động downstream |
| Data class | Transaction, personal data, report, event | Quyền, retention và hậu quả khác nhau |
| Time | Peak, batch, business cutoff | Impact có thể chỉ xuất hiện ở một chu kỳ |
| Release/config | Revision, feature flag, routing policy | Giúp xác định cohort kỹ thuật bị tác động |

### 6.1. Bắt đầu bằng scope theo hành trình

Ví dụ với Checkout:

- Tạo đơn mới.
- Cập nhật giỏ hàng.
- Xác nhận payment.
- Xem trạng thái đơn.
- Hủy/hoàn tiền.
- Callback từ provider.

Không nói “Checkout bị ảnh hưởng toàn bộ” nếu chỉ payment confirmation và order creation bị ảnh hưởng, còn xem trạng thái đơn vẫn hoạt động.

### 6.2. Phân biệt phạm vi kỹ thuật và phạm vi người dùng

**Technical scope:** revision, pod, cluster, endpoint, queue partition, database shard.

**User/business scope:** account, tenant, user journey, operation, order, payment, report hoặc quyền lợi.

Liên kết hai lớp bằng request ID, trace, tenant routing hoặc audit khi được phép. Đừng giả định một pod lỗi đồng nghĩa mọi request qua service đều lỗi; cũng đừng bỏ qua một tenant bị route cố định tới pod đó.

## 7. Xác định nhóm affected, unaffected và unknown

Một trong những lỗi phổ biến nhất là diễn đạt phần chưa đo thành “không bị ảnh hưởng”.

### 7.1. Bốn nhãn scope

- **Confirmed affected:** có bằng chứng trực tiếp cho thấy nhóm/hành trình bị tác động trong time range.
- **Likely affected:** có tín hiệu mạnh hoặc phụ thuộc chung, nhưng chưa có xác nhận trực tiếp đầy đủ.
- **Checked unaffected:** đã kiểm tra bằng nguồn phù hợp trong cửa sổ xác định và chưa thấy impact.
- **Unknown/unobserved:** chưa có dữ liệu, telemetry không bao phủ, quyền truy cập thiếu hoặc mẫu quá nhỏ.

Không dùng “unaffected” nếu chỉ không có alert. **Không quan sát thấy lỗi không đồng nghĩa đã chứng minh không có lỗi.**

### 7.2. Scope matrix

| Nhóm | Journey | Trạng thái | Cơ sở | Giới hạn |
|---|---|---|---|---|
| Tenant cohort X / region A / web v5.8 | Checkout create | Confirmed affected | Business SLI và Support case | Số user duy nhất chưa xác định |
| Tenant cohort X / region A / web v5.8 | Payment status | Likely affected | Pending tăng cùng cửa sổ | Cần ledger/provider reconciliation |
| Region B / mobile | Checkout create | Checked unaffected trong cửa sổ | Synthetic và business SLI | Chưa bao phủ app version cũ |
| Tenant khác / region A | Checkout create | Unknown | Chưa có phân đoạn đủ | Cần query theo tenant |
| Reporting worker | Report freshness | Confirmed degraded | Oldest age tăng vượt baseline | Chưa xác nhận job nào hết TTL |

### 7.3. Không dùng sample nhỏ để khẳng định phạm vi rộng

Ba Support ticket cùng mô tả một lỗi có thể đến từ một khách hàng liên hệ nhiều lần. Một synthetic check thành công không chứng minh mọi tenant hoạt động. Ghi số mẫu, cách khử trùng lặp, sampling và độ bao phủ.

## 8. Xác định số lượng bị ảnh hưởng đúng đơn vị

Các đơn vị thường bị nhầm:

- **Request attempts:** số lần gọi, có thể gồm retry.
- **Logical operations:** thao tác nghiệp vụ gốc.
- **Sessions:** phiên sử dụng, không phải user duy nhất.
- **Unique users/accounts:** định danh theo nguồn identity được phép.
- **Tenants/customers:** tổ chức hoặc khách hàng.
- **Transactions/orders/jobs:** đối tượng nghiệp vụ.
- **Records/events:** dòng dữ liệu hoặc sự kiện bị tác động.

Ví dụ, 2.400 HTTP attempts có thể đến từ 800 logical operations do mỗi operation có ba lần retry. Nếu 120 operations thất bại cuối cùng và 50 pending, báo:

> 120/800 logical operations thất bại cuối cùng; 50/800 pending/unknown tại snapshot. Không có đủ dữ liệu để suy ra số người dùng duy nhất.

Không báo 120/2.400 và không gọi 2.400 là số user.

### 8.1. Chọn mẫu số đúng với câu hỏi

| Câu hỏi | Mẫu số phù hợp |
|---|---|
| Tỷ lệ thao tác checkout thất bại? | Logical checkout operations đã bắt đầu |
| Tỷ lệ request bị gateway từ chối? | Original requests nhận tại edge |
| Bao nhiêu tenant bị ảnh hưởng? | Tenant duy nhất trong phạm vi xác minh |
| Bao nhiêu giao dịch payment pending? | Logical payment transactions chưa có trạng thái cuối |
| Tỷ lệ report jobs trễ? | Jobs đến hạn trong cửa sổ |
| Bao nhiêu user không đăng nhập được? | Unique accounts/users theo identity source, nếu được phép |

Nếu nguồn không hỗ trợ đúng mẫu số, nêu giới hạn và dùng chỉ số thay thế có tên chính xác.

## 9. Xác định ranh giới thời gian của từng nhóm

Không phải mọi nhóm bắt đầu bị ảnh hưởng cùng lúc. Ví dụ:

- Region A lỗi lúc 09:02.
- Region B lỗi lúc 09:17 sau khi failover traffic.
- Web client bị ảnh hưởng từ 09:02; mobile cũ chỉ bắt đầu lỗi khi token refresh lúc 09:30.
- Batch report không sai ngay, nhưng dữ liệu stale sau kỳ chạy lúc 10:00.

Vì vậy, scope matrix có thể cần **onset và recovery riêng theo cohort/journey**.

| Cohort | Impact onset | Recovery verified | Impact type |
|---|---|---|---|
| Region A / web v5.8 / checkout | 09:02–09:05 UTC | 09:24–09:27 UTC | Timeout, pending |
| Region B / traffic failover | 09:17–09:19 UTC | 09:40–09:45 UTC | Latency, reject |
| Mobile v5.4 / token refresh | 09:28–09:32 UTC | Chưa xác nhận | Authentication |
| Reporting jobs due 10:00 | 10:00 UTC hoặc trước đó theo freshness contract | Chưa xác nhận | Stale data |

Các mốc trong bảng là ví dụ. Đừng gộp tất cả thành một khoảng chung nếu các cohort có onset khác nhau. Một incident có thể có một ID nhưng nhiều **impact intervals**.

## 10. Xác định phạm vi theo change và cohort kỹ thuật

Deployment, feature flag, routing, schema hoặc policy có thể tạo cohort kỹ thuật:

- Một phần traffic được route tới revision mới.
- Chỉ tenant có feature flag bật mới dùng code path lỗi.
- Một số app version gửi request theo schema cũ.
- Một shard/database region có dữ liệu hoặc connection khác.
- Một partition queue bị backlog.

### 10.1. Tạo ma trận change × cohort

| Cohort | Revision/config | Journey | Impact evidence | Kết luận |
|---|---|---|---|---|
| Region A / web v5.8 | Checkout v2, flag ON | Create order | Timeout và completion giảm | Confirmed affected |
| Region A / mobile v5.4 | Checkout v1, flag OFF | Create order | SLI ổn trong mẫu quan sát | Checked unaffected trong cửa sổ |
| Region B / web v5.8 | Checkout v2, flag ON nhưng traffic thấp | Create order | Mẫu nhỏ | Unknown |
| Region A / report worker | Concurrency giảm | Report freshness | Oldest age tăng | Confirmed degraded |

### 10.2. Tương quan không phải nguyên nhân

Nếu impact xuất hiện sau deployment, có thể ghi **temporally associated with change**. Để ghi caused-by cần thêm bằng chứng: code path, trace, reproduction, rollback/canary comparison, audit và các giả thuyết đối lập. Bài này xác định onset/scope, không kết luận root cause chỉ từ timeline.

## 11. Scope theo dependency và blast radius

Một dependency có thể tác động nhiều hành trình; một service lỗi có thể chỉ làm một nhánh downstream suy giảm.

```mermaid
flowchart LR
    U["Client / người dùng"] --> E["Edge"]
    E --> A["Authentication"]
    E --> C["Checkout"]
    C --> I["Inventory"]
    C --> P["Payment"]
    C --> O["Order DB"]
    C --> Q["Queue"]
    Q --> R["Reporting"]
    Q --> N["Notification"]
```

Khi Inventory chậm:

- Checkout có thể timeout nếu dependency nằm trên critical path.
- Recommendation có thể suy giảm nhưng có fallback.
- Reporting có thể chưa bị ảnh hưởng trực tiếp.
- Payment có thể đã commit nhưng response bị timeout ở tầng gọi.

Hãy đánh giá **từng hành trình và side effect**, không tuyên bố toàn bộ downstream bị ảnh hưởng chỉ vì dependency đỏ.

### 11.1. Dependency map cần thêm chiều dữ liệu

Ngoài đường request, hãy xem:

- Event/queue flow.
- Replication và CDC.
- Cache invalidation.
- Scheduled jobs.
- Webhook/callback.
- Shared database/connection pool.
- Identity, secrets, certificates và DNS.

Một lỗi có thể không đi theo đường request đồng bộ mà xuất hiện ở dữ liệu hoặc job nhiều giờ sau đó.

### 11.2. Kiểm tra tác động gián tiếp

Ví dụ API phục hồi sau rollback nhưng worker bị pause:

- Request mới hoàn tất.
- Event đã enqueue trước đó chưa xử lý.
- Queue oldest age tăng.
- Một số message sắp hết TTL.
- Report hoặc notification bị trễ.

Scope của incident cần ghi **tác động trực tiếp và tác động hậu trường** riêng; không kết luận toàn hệ thống đã phục hồi chỉ vì endpoint xanh.

## 12. Độ tin cậy, missing data và giới hạn quan sát

### 12.1. Những nguyên nhân làm scope bị thiếu

- Client offline hoặc không gửi telemetry.
- Collector mất kết nối, buffer đầy hoặc drop.
- Log sampling bỏ qua request.
- Trace chỉ giữ một phần traffic.
- Metric label không có tenant/client dimension.
- Privacy/consent không cho phép thu một số dữ liệu.
- Vendor chỉ báo cáo tổng hợp.
- Data source đến muộn hoặc bị replay.
- Dashboard filter mặc định loại region/tenant.
- Query thay đổi giữa các snapshot.

### 12.2. Ghi giới hạn một cách cụ thể

Không ghi chung chung “data may be incomplete”. Hãy viết:

> Client telemetry không bao phủ offline sessions và app version dưới 5.2. Scope mobile cũ hiện là UNKNOWN. Edge metrics chỉ đo request đã tới gateway, không đo thao tác bị chặn ở client. Payment ledger snapshot được chụp lúc 09:40 UTC; callback đến muộn có thể làm số pending thay đổi.

### 12.3. Confidence không thay thế nguồn

Nhãn High/Medium/Low hữu ích cho người đọc, nhưng phải đi kèm:

- Nguồn nào hỗ trợ?
- Time range và sampling ra sao?
- Có nguồn độc lập xác minh không?
- Những nhóm nào chưa quan sát?
- Điều gì sẽ làm thay đổi kết luận?

Không dùng “High confidence” để che việc mẫu số chưa biết.

## 13. Tạo impact timeline và scope snapshot

### 13.1. Timeline sự kiện

| Time (UTC) | Event | Source | Confidence | Ý nghĩa |
|---|---|---|---|---|
| 09:00:00 | Revision v2 rollout bắt đầu | Deployment audit | Confirmed | Change start, chưa phải impact |
| 09:02–09:05 | Checkout completion bắt đầu giảm | Business SLI | Estimated interval | Impact onset |
| 09:07:12 | Trace đầu tiên có Inventory timeout | Trace store | Confirmed observation | Có ít nhất một request bị lỗi |
| 09:12:00 | Alert firing | Alert event | Confirmed | Detection |
| 09:18:00 | IC declare incident | Incident record | Confirmed | Declaration |
| 09:24:00 | Rollback controller accepted | Change audit | Confirmed | Applied request |
| 09:27–09:30 | Traffic về revision v1 | Routing metrics | Confirmed window | Mitigation effective |
| 09:36–09:41 | Business completion phục hồi | Business SLI | Confirmed window | Recovery evidence |

### 13.2. Impact scope snapshot

| Scope dimension | Confirmed affected | Checked unaffected | Unknown |
|---|---|---|---|
| Region | A | — | B có mẫu thấp |
| Client | Web v5.8 | Mobile v5.4 trong cửa sổ kiểm tra | Mobile cũ/offline |
| Tenant | Cohort X | Cohort Y trong phạm vi đo | Các tenant chưa query |
| Journey | Create order, payment status | Order history read | Refund/cancel |
| Data | 70 operations pending tại snapshot | Chưa có kết luận đầy đủ | Callback đến muộn |

### 13.3. Snapshot phải có as-of

Mỗi snapshot cần:

- Incident ID và version.
- Timestamp chụp và timezone.
- Time range được phân tích.
- Nguồn, query/version, sampling.
- Định nghĩa operation và mẫu số.
- Scope confirmed/likely/unaffected/unknown.
- Onset interval và confidence.
- Người chuẩn bị và người xác minh.
- Lần cập nhật tiếp theo và trigger.

Không sửa snapshot v1 thành v2 khi có callback mới. Tạo version mới để người đọc hiểu số liệu đã thay đổi như thế nào.

## 14. Quy trình thực hành xác định onset và scope

```mermaid
flowchart TD
    A["Nhận tín hiệu incident"] --> B["Chốt service, journey và impact cần kiểm tra"]
    B --> C["Xác định nguồn có event time và ingestion time"]
    C --> D["Tìm cửa sổ cuối bình thường và cửa sổ đầu có impact"]
    D --> E["Ước lượng onset interval và clock uncertainty"]
    E --> F["Phân đoạn theo region, tenant, client, operation"]
    F --> G["Đánh nhãn affected / likely / checked unaffected / unknown"]
    G --> H["Đối chiếu dependency, business data và side effects"]
    H --> I["Tạo timeline + scope snapshot có provenance"]
    I --> J["Cung cấp impact/SEV inputs cho IC"]
    J --> K["Giao owner cho unknowns và next update"]
    K --> L["Cập nhật version khi có bằng chứng mới"]
```

### Bước 1 — Chốt câu hỏi đo

Đừng truy vấn “tất cả log” ngay. Xác định journey, operation, loại impact và quyết định cần hỗ trợ. Ví dụ: cần biết login mới có lỗi ở region A hay chỉ refresh token.

### Bước 2 — Chọn nguồn và hiểu timestamp

Ghi nguồn nào có event time, ingestion time, bucket size, clock sync và sampling. Chọn business SLI làm nguồn impact chính nếu nó đo đúng kết quả người dùng.

### Bước 3 — Khoanh khoảng onset

Tìm cửa sổ cuối được xác nhận bình thường và cửa sổ đầu có impact. Nếu có missing data, giữ khoảng rộng; tìm nguồn độc lập để thu hẹp.

### Bước 4 — Phân đoạn scope

Query theo dimension có thể thay đổi ưu tiên/mitigation: region, tenant, client version, operation, dependency. Ghi confirmed/unknown thay vì giả định.

### Bước 5 — Xác minh nghiệp vụ và dữ liệu

Đối chiếu ledger, order, payment, queue, report freshness và các side effects. Tách completed/failed/pending/duplicate.

### Bước 6 — Ghi confidence và limitation

Nêu sampling, telemetry gaps, clock skew, query version và phạm vi chưa quan sát. Không đưa một con số duy nhất nếu dữ liệu chỉ hỗ trợ một khoảng.

### Bước 7 — Chuyển thông tin cho IC

Tóm tắt onset interval, scope, user/business consequence, rủi ro đặc biệt, unknowns, owner và thời điểm cập nhật tiếp theo.

## 15. Phối hợp với Incident Command và các owner

| Vai trò | Trách nhiệm về onset/scope |
|---|---|
| **Incident Commander** | Dùng assessment để phân cấp SEV, đặt ưu tiên và huy động người |
| **Scribe/Incident Recorder** | Ghi timeline, nguồn, timestamp, confidence và version |
| **SRE/Observability** | Giải thích metric, query, sampling, scrape/ingest và telemetry gaps |
| **Service Technical Lead** | Xác định route, revision, dependency và cohort kỹ thuật |
| **Product/Business Owner** | Xác định journey, tenant, business outcome và deadline |
| **Data/Payment Owner** | Xác minh transaction, ledger, event, queue và data correctness |
| **Support/Comms** | Thu phản ánh, nhóm khách hàng, thời điểm quan sát và thông báo |
| **Security/Privacy** | Xác định phạm vi nhạy cảm, quyền truy cập và quy trình chuyên biệt |

### 15.1. Một owner cho mỗi câu hỏi chưa biết

Ví dụ:

| Unknown | Owner | Evidence cần có | Mốc cập nhật |
|---|---|---|---|
| Tenant nào ở region A bị ảnh hưởng? | Service/Data analyst | Query theo tenant, logical operation | Theo cadence IC |
| Mobile v5.2 có lỗi không? | Mobile owner | RUM và synthetic theo version | Sau khi query đủ mẫu |
| Payment pending đã commit chưa? | Payment owner | Ledger/provider reconciliation | Theo mức rủi ro |
| Batch report có mất job không? | Reporting owner | Accepted/completed/DLQ/TTL | Trước khi queue gần hết retention |

Không để dòng “scope TBD” không có người xử lý. Nếu chưa thể xác minh, ghi lý do và tác động của việc chưa biết.

### 15.2. Impact update cho IC

Một bản cập nhật ngắn có thể gồm:

> **As of:** [timestamp/timezone]. **Onset:** [khoảng và confidence]. **Confirmed scope:** [journey/cohort/region]. **Likely/unknown:** [nhóm chưa xác minh]. **Magnitude:** [numerator/denominator/unit/time window]. **Business consequence:** [transaction/data/deadline]. **Evidence:** [IDs/query]. **Current mitigation:** [applied/effective]. **Owners:** [unknowns]. **Next update:** [time/trigger].

## 16. Truyền thông phạm vi có trách nhiệm

Thông báo phải phản ánh điều đã xác minh và tránh mở rộng phạm vi quá mức.

### 16.1. Thông báo nội bộ

> “Từ khoảng [onset interval] UTC, [journey] bị suy giảm trên [confirmed scope]. Hiện đã xác nhận [số logical operations/tenant/region] trong cửa sổ [time range]. [Nhóm] chưa được quan sát đầy đủ. [Business consequence] đang được [owner] xác minh. Nguồn chính: [evidence IDs]. Cập nhật tiếp theo: [time/trigger].”

### 16.2. Thông báo khách hàng

> “Một phần người dùng tại [phạm vi đã xác minh, nếu được phép công bố] có thể gặp khó khăn khi [hành trình] từ khoảng [mốc]. Chúng tôi đang kiểm tra phạm vi và khôi phục dịch vụ. Nếu trạng thái [đơn/giao dịch] chưa rõ, vui lòng kiểm tra qua [kênh chính thức] trước khi thử lại. Chúng tôi sẽ cập nhật khi có thông tin đã xác minh.”

### 16.3. Không nói quá phạm vi

| Cách nói không tốt | Vì sao sai | Cách nói tốt hơn |
|---|---|---|
| “Toàn bộ khách hàng bị ảnh hưởng.” | Chưa kiểm tra mọi cohort | “Đã xác nhận ảnh hưởng tại region A; phạm vi còn lại đang được xác minh.” |
| “Chỉ web bị ảnh hưởng.” | Mobile chưa có telemetry | “Đã xác nhận web; mobile hiện chưa đủ dữ liệu để kết luận.” |
| “Lỗi bắt đầu lúc 09:12.” | Đó là detection time | “Alert kích hoạt 09:12; impact onset ước tính trong khoảng 09:02–09:05.” |
| “Không có giao dịch bị mất.” | Ledger chưa đối soát | “Một số giao dịch đang pending/unknown và được kiểm tra.” |
| “Region B an toàn.” | Chỉ chưa có alert | “Chưa ghi nhận tín hiệu trong nguồn hiện có; region B chưa được xác minh đầy đủ.” |

## 17. Ví dụ truy vấn để xác định onset và scope

Các ví dụ sau **mang tính minh họa**. Tên metric, label, schema và semantics phải được thay bằng dữ liệu thật đã được xác minh. Không chạy truy vấn chỉ vì tên ví dụ trông hợp lý.

### 17.1. PromQL: tỷ lệ lỗi theo region và revision

```promql
# Ví dụ minh họa: rate lỗi trên tổng request đã tới service.
# Không đo client requests bị chặn trước edge và không tự suy ra unique users.
sum by (region, revision) (
  rate(http_requests_total{
    environment="production",
    service="checkout",
    `outcome`="error"
  }[5m])
)
/
sum by (region, revision) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
```

Khi dùng truy vấn này:

- Kiểm tra label outcome có định nghĩa nhất quán không.
- Xem traffic quá thấp có làm tỷ lệ dao động lớn không.
- Phân biệt request attempts với logical operations.
- Đối chiếu business completion và edge rejects.
- Giữ time range tuyệt đối và query revision trong evidence manifest.

### 17.2. SQL: scope theo tenant và cửa sổ thời gian

```sql
-- Pseudocode: logical operations đã được chuẩn hóa và khử retry.
-- Thay table, columns, timezone và trạng thái bằng schema thực tế.
SELECT
    region,
    tenant_cohort,
    client_version,
    journey,
    COUNT(*) AS logical_operations,
    SUM(CASE WHEN final_state = 'completed' THEN 1 ELSE 0 END) AS completed,
    SUM(CASE WHEN final_state = 'failed' THEN 1 ELSE 0 END) AS failed,
    SUM(CASE WHEN final_state = 'pending' THEN 1 ELSE 0 END) AS pending
FROM normalized_operations
WHERE event_time >= TIMESTAMP '2026-11-20 09:00:00 UTC'
  AND event_time <  TIMESTAMP '2026-11-20 10:00:00 UTC'
  AND environment = 'production'
GROUP BY region, tenant_cohort, client_version, journey
ORDER BY failed DESC;
```

**Không dùng bảng raw attempts thay cho normalized operations** nếu một thao tác có nhiều retry. Nếu event_time là client clock, phải kiểm tra clock skew; nếu là ingestion time, truy vấn có thể xếp sai onset.

### 17.3. Tìm cửa sổ cuối bình thường và đầu tiên bất thường

```sql
-- Pseudocode: bucket đã được tổng hợp từ business SLI.
SELECT
    bucket_start_utc,
    region,
    tenant_cohort,
    completed_operations,
    started_operations,
    failed_operations,
    pending_operations,
    CASE
      WHEN started_operations = 0 THEN NULL
      ELSE 1.0 * completed_operations / started_operations
    END AS completion_ratio
FROM business_impact_5m
WHERE bucket_start_utc >= TIMESTAMP '2026-11-20 08:30:00 UTC'
  AND bucket_start_utc <  TIMESTAMP '2026-11-20 10:00:00 UTC'
ORDER BY bucket_start_utc, region, tenant_cohort;
```

Query này hỗ trợ temporal bracketing nếu bucket đầy đủ, định nghĩa ổn định và baseline phù hợp. Một bucket không có dữ liệu phải được phân biệt với bucket có 0 operations.

## 18. Mã giả tạo onset interval từ các quan sát

Python sau minh họa cách ghi **khoảng** giữa quan sát bình thường cuối cùng và impact đầu tiên được xác nhận. Đây không phải thuật toán thống kê hoặc quyết định tự động.

```python
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Observation:
    at: datetime
    state: str       # "normal", "impacted", or "unknown"
    source: str
    confidence: str


def estimate_onset_interval(observations):
    ordered = sorted(observations, key=lambda item: item.at)
    last_normal = None
    first_impacted = None

    for item in ordered:
        if item.state == "normal":
            last_normal = item
        elif item.state == "impacted":
            first_impacted = item
            break

    if first_impacted is None:
        return {
            "status": "NO_CONFIRMED_IMPACT",
            "reason": "No impacted observation in supplied evidence",
        }

    if last_normal is None:
        return {
            "status": "LEFT_BOUND_UNKNOWN",
            "latest_confirmed_bound": first_impacted.at.isoformat(),
            "first_impact_source": first_impacted.source,
        }

    return {
        "status": "BOUNDED_INTERVAL",
        "earliest_after": last_normal.at.isoformat(),
        "latest_by": first_impacted.at.isoformat(),
        "normal_source": last_normal.source,
        "impact_source": first_impacted.source,
        "confidence": "Review source quality and missing windows",
    }


# Tất cả timestamp trong ví dụ phải có timezone.
observations = [
    Observation(datetime.fromisoformat("2026-11-20T09:00:00+00:00"),
                "normal", "business-sli", "high"),
    Observation(datetime.fromisoformat("2026-11-20T09:05:00+00:00"),
                "unknown", "metrics-gap", "low"),
    Observation(datetime.fromisoformat("2026-11-20T09:10:00+00:00"),
                "impacted", "business-sli", "high"),
]
print(estimate_onset_interval(observations))
```

### Giới hạn cần hiểu

- Mã chỉ tìm quan sát cuối normal và đầu impacted trong danh sách đã nhập; nó không biết có nguồn bị thiếu trước/sau.
- Một quan sát normal không đại diện mọi tenant/region.
- Nếu thứ tự timestamp bị clock skew, sắp xếp có thể sai.
- Nếu trạng thái impacted chỉ là alert kỹ thuật, không chứng minh user impact.
- Không có impact observation không có nghĩa chắc chắn không có incident.

## 19. Mẫu impact onset và scope snapshot YAML

Mẫu dưới đây là **khung ghi nhận minh họa**, không phải schema production. Các trường và enum phải được ánh xạ vào công cụ thật; số liệu chỉ là ví dụ.

```yaml
incident:
  id: "INC-EXAMPLE-TRIAGE-004"
  service: "checkout-platform"
  module: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Tiếp nhận và đánh giá"
  assessment_version: 1
  assessed_at: "2026-11-20T09:40:00Z"
  prepared_by: "Impact/Scribe Owner"
  reviewed_by: "Incident Commander theo policy"

impact_definition:
  primary_journey: "Checkout / create order"
  business_outcome: "Logical order và payment state đúng, có thể đối soát"
  impact_type:
    - "AVAILABILITY"
    - "LATENCY"
    - "TRANSACTION_STATE_UNKNOWN"

onset:
  impact_interval:
    earliest_plausible: "2026-11-20T09:02:00Z"
    latest_confirmed_bound: "2026-11-20T09:05:00Z"
    best_estimate: "PENDING_IF_NOT_SUPPORTED"
    confidence: "MEDIUM"
    method: "Temporal bracketing from business SLI buckets"
  related_timestamps:
    change_started_at: "2026-11-20T09:00:00Z"
    first_technical_symptom: "2026-11-20T09:07:12Z"
    detected_at: "2026-11-20T09:12:00Z"
    declared_at: "2026-11-20T09:18:00Z"
  clock_quality:
    reference_timezone: "UTC"
    known_skew: "PENDING_VALIDATION"
    event_time_vs_ingestion_time: "Recorded separately"
    limitations:
      - "Telemetry gap in one source may widen onset interval"

scope:
  environment: "production"
  affected:
    - dimension: "region"
      value: "region-a"
      journey: "checkout-create"
      status: "CONFIRMED_AFFECTED"
      evidence: ["EVD-BIZ-01", "EVD-EDGE-01"]
    - dimension: "client"
      value: "web-v5.8"
      journey: "checkout-create"
      status: "CONFIRMED_AFFECTED"
      evidence: ["EVD-RUM-01"]
  likely_affected:
    - dimension: "operation"
      value: "payment-status"
      reason: "Pending count rose in same window"
      evidence: ["EVD-PAY-01"]
  checked_unaffected:
    - dimension: "client"
      value: "mobile-v5.4"
      window: "2026-11-20T09:00:00Z..09:40:00Z"
      method: "Business SLI and synthetic"
      limitations: "Older mobile versions not covered"
  unknown:
    - dimension: "tenant"
      value: "Remaining tenants in region-a"
      reason: "Tenant-level query not yet complete"
    - dimension: "client"
      value: "Offline/older clients"
      reason: "No reliable telemetry"

measurements:
  unit: "logical checkout operations"
  time_window: "2026-11-20T09:10:00Z..09:15:00Z"
  started: 1000
  completed: 750
  failed_definitive: 180
  pending_unknown: 70
  sampling: "No sampling if confirmed; otherwise record actual rate"
  query_reference: "Saved query ID and revision"
  baseline_reference: "Approved business SLI baseline"
  limitations:
    - "Not equivalent to unique users"
    - "Does not include client attempts that never reached edge"

evidence:
  - id: "EVD-BIZ-01"
    source: "Business operation ledger"
    event_time_field: "created_at/committed_at as defined by source"
    ingestion_time_field: "collector_received_at"
    query_version: "Actual query revision"
    time_range: "Absolute UTC range"
    classification: "Restricted business"
  - id: "EVD-EDGE-01"
    source: "Edge gateway metrics"
    event_time_field: "request_received_at"
    time_range: "Absolute UTC range"
    classification: "Internal"
  - id: "EVD-RUM-01"
    source: "Client telemetry"
    sampling: "Actual sampling rate"
    client_versions: ["web-v5.8"]
    limitations:
      - "Offline clients not represented"

dependencies:
  checked:
    - "Inventory latency"
    - "Payment provider status"
    - "Order database"
    - "Queue/reporting"
  unknown:
    - "Delayed callback impact"

assessment:
  facts:
    - "Business completion ratio dropped in region-a"
  estimates:
    - "Impact onset bounded by the interval above"
  hypotheses:
    - "Checkout retry amplification may be contributing"
  next_update:
    owner: "Impact/Scribe Owner"
    at: "Next IC update time"
    trigger: "Tenant query or payment reconciliation result"

audit:
  snapshot_version: 1
  previous_version: null
  approved_by: "IC according to policy"
  approval_at: "PENDING"
```

Không điền best_estimate nếu không có phương pháp đủ cơ sở. checked_unaffected phải kèm time window và nguồn; không chỉ dựa vào việc chưa có alert.

## 20. Khi nào cần cập nhật onset/scope?

Impact assessment là bản ghi sống có version, nhưng lịch sử phải giữ nguyên.

### Các trigger cập nhật

- Có business ledger/callback đến muộn làm thay đổi trạng thái operation.
- Một tenant/region/client mới được xác nhận bị ảnh hưởng.
- Query mới phát hiện cohort trước đó bị bỏ sót.
- Phát hiện clock skew hoặc timestamp semantics sai.
- Thấy một nhóm đã phục hồi sớm hơn hoặc muộn hơn phạm vi chung.
- Dependency/downstream bắt đầu chịu tác động sau thời gian trễ.
- Security/Data owner xác nhận phạm vi khác với giả định ban đầu.
- Mitigation thay đổi đường traffic khiến mẫu số hoặc scope quan sát đổi.

### Versioning

Ví dụ:

| Version | Thời điểm snapshot | Thay đổi | Lý do |
|---|---|---|---|
| v1 | 09:15 UTC | Region A/web confirmed; payment pending | Initial triage |
| v2 | 09:40 UTC | Thêm tenant cohort X; onset interval thu hẹp | Tenant query và ledger |
| v3 | 10:20 UTC | Payment pending được phân loại, mobile cũ vẫn unknown | Provider reconciliation |

Mỗi version ghi người tạo, người review, evidence, query và phần thay đổi. Không sửa v1 thành v3 như thể đội đã biết mọi thứ ngay từ đầu.

## 21. Tình huống thực hành tổng hợp

### Tình huống A — Alert muộn hơn impact

Business completion giảm từ 09:04 nhưng alert chỉ firing lúc 09:16. Log app đầu tiên có timestamp 09:09; ingestion tới 09:14.

*Gợi ý:* Onset không phải 09:16. Dùng business SLI làm bằng chứng impact; ghi event time và ingestion time riêng; xác định khoảng dựa trên bucket cuối bình thường và bucket đầu bất thường.

### Tình huống B — Client clock sai

Một mobile device gửi report lỗi với timestamp 08:30, trong khi server nhận lúc 09:20 và device có clock lệch gần một giờ.

*Gợi ý:* Không dùng client wall clock làm onset chính xác. Ghi observed/received time và giới hạn clock; tìm server request/trace correlation hoặc event sequence.

### Tình huống C — Một tenant bị ảnh hưởng, global metric xanh

Một tenant có 95% thao tác thất bại, nhưng tenant đó chỉ chiếm 0,2% traffic toàn hệ thống.

*Gợi ý:* Segment theo tenant và critical journey; global average không đại diện. Ghi tenant scope và business criticality.

### Tình huống D — Một phần region chưa có telemetry

Region B không có alert do collector mất kết nối. Region A có impact xác nhận.

*Gợi ý:* Region B là UNKNOWN, không phải unaffected. Gọi owner vùng và kiểm tra nguồn độc lập/synthetic/business data.

### Tình huống E — Retry làm phình số

2.400 attempts tương ứng 800 logical operations. Có 120 failed definitive và 50 pending.

*Gợi ý:* Báo theo logical operations; giữ pending riêng, không gọi attempts là users.

### Tình huống F — Batch impact xuất hiện muộn

Job ghi sai lúc 23:00; báo cáo sai được tạo lúc 00:30 và khách hàng mở lúc 08:00.

*Gợi ý:* Ghi data impact onset, publication/user-visible onset và detection riêng. Scope theo batch, report, tenant và người đã nhận dữ liệu.

### Tình huống G — Traffic shift tạo false green

Sau khi chuyển traffic khỏi region A, error rate của region A giảm về 0 nhưng người dùng region A bị từ chối.

*Gợi ý:* Đo original demand và edge rejects, không chỉ request tới application. Ghi degraded/blocked scope.

### Tình huống H — Sampling bỏ sót lỗi hiếm

Trace sampling 1% không có lỗi trong 100 trace được giữ, nhưng ledger cho thấy duplicate transaction.

*Gợi ý:* Trace sample không đủ phủ side effect hiếm. Business ledger/audit là nguồn quan trọng hơn; ghi sampling và không kết luận unaffected.

### Tình huống I — Recovery khác nhau theo cohort

Web đã phục hồi lúc 09:30; mobile cũ chỉ phục hồi sau token refresh lúc 10:15.

*Gợi ý:* Ghi impact interval và recovery riêng theo client version. Không lấy mốc web làm recovery toàn dịch vụ.

### Tình huống J — Dependency trễ tác động downstream

Payment provider đã ổn định nhưng queue callback vẫn backlog và order status chưa cập nhật.

*Gợi ý:* Scope gồm tác động hậu trường sau khi provider hồi phục; kiểm tra accepted/delivered/processed, oldest age và user-visible status.

### Tình huống K — Hai nguồn mâu thuẫn

Edge ghi request timeout lúc 09:12:10, app log ghi handler start lúc 09:11:40; clocks có thể lệch.

*Gợi ý:* Ghi clock uncertainty, correlation IDs và quan hệ event; không tự chọn một timestamp theo cảm giác.

### Tình huống L — Onset chỉ biết là trước alert

Alert 09:15, dashboard chỉ lưu retention từ 09:00, dữ liệu 09:00–09:10 đã aggregate mất.

*Gợi ý:* Onset có thể là “không muộn hơn 09:15; earliest plausible trước 09:00 chưa loại trừ được”. Ghi giới hạn retention và tìm nguồn khác.

## 22. Checklist xác định onset và impact scope

**Onset và timeline**

- [ ] Đã phân biệt impact onset, event, detection, ingestion, declaration, mitigation và recovery.
- [ ] Onset được gắn với business/user impact, không chỉ CPU, deployment hoặc alert.
- [ ] Có cửa sổ cuối bình thường và đầu tiên có impact khi nguồn cho phép.
- [ ] Onset interval, best estimate và confidence được tách rõ.
- [ ] Timestamp có timezone; clock skew, buffering, replay và ingestion delay đã được xem xét.
- [ ] Các loại impact khác nhau (user-visible, data, batch, security) có mốc riêng nếu cần.

**Scope**

- [ ] Đã xác định journey, operation, service và môi trường.
- [ ] Đã phân đoạn region, tenant, client/version, dependency và thời gian theo nhu cầu.
- [ ] Phân biệt technical scope và user/business scope.
- [ ] Có nhãn confirmed affected, likely affected, checked unaffected và unknown.
- [ ] Không suy số user từ request attempts; mẫu số và đơn vị được ghi rõ.
- [ ] Các cohort có onset/recovery khác nhau được thể hiện riêng.
- [ ] Tác động gián tiếp, queue, callback, batch và data side effects được xem xét.

**Bằng chứng và độ tin cậy**

- [ ] Nguồn, query/version, time range, event-time/ingestion-time và sampling được ghi.
- [ ] Có business evidence hoặc nguồn độc lập phù hợp.
- [ ] Missing telemetry, clock uncertainty, retention và scope chưa quan sát được được nêu cụ thể.
- [ ] Impact snapshot có as-of, version, người chuẩn bị/review và next update.
- [ ] Không dùng “không có alert” làm bằng chứng nhóm không bị ảnh hưởng.

**Điều phối và truyền thông**

- [ ] IC nhận được onset interval, scope, business consequence, confidence và unknowns.
- [ ] Mỗi unknown quan trọng có owner và mốc cập nhật.
- [ ] SEV được quyết định theo policy, không tự suy từ một điểm số tùy ý.
- [ ] Thông báo không nói quá phạm vi hoặc khẳng định root cause chưa được chứng minh.
- [ ] Snapshot mới được tạo khi evidence thay đổi; lịch sử cũ được giữ.

## Ghi nhớ

**Onset không phải lúc alert reo; scope không phải toàn bộ hệ thống chỉ vì một service phát lỗi.** Hãy xác định tác động người dùng/nghiệp vụ trước, phân biệt event time với ingestion/detection time, khoanh onset thành một khoảng có căn cứ và chia scope theo journey, tenant, region, client, operation cùng các phụ thuộc.

Một impact assessment tốt cho thấy rõ **đã xác nhận điều gì, có khả năng điều gì, đã kiểm tra mà chưa thấy gì và điều gì vẫn chưa biết**. Ghi nguồn, mẫu số, timezone, sampling, clock uncertainty và người chịu trách nhiệm xác minh phần còn thiếu. Khi bằng chứng mới xuất hiện, cập nhật snapshot có version thay vì viết lại lịch sử. Nhờ vậy Incident Commander có thể phân cấp và điều phối đúng, đội kỹ thuật giảm thiểu đúng nhóm bị ảnh hưởng, truyền thông trung thực và tạo dữ liệu đáng tin cho postmortem sau này.
