# Phân biệt mất khả dụng, mất dữ liệu, sai dữ liệu và dữ liệu chậm

Trong một incident dữ liệu, câu “dữ liệu không đúng” có thể mô tả **bốn tình huống rất khác nhau**: hệ thống không thể đọc dữ liệu đang tồn tại; dữ liệu đã bị mất; dữ liệu vẫn có nhưng giá trị sai; hoặc dữ liệu chính xác về mặt lịch sử song **đến muộn, không còn đủ mới** cho quyết định hiện tại. Nếu phân loại sai, đội ứng cứu có thể thử restore trong khi chỉ cần khôi phục đường truy cập, ghi đè lên bản dữ liệu còn nguyên, tuyên bố phục hồi khi báo cáo vẫn sai hoặc chấp nhận một cache cũ trong giao dịch yêu cầu dữ liệu thời gian thực.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**. Nội dung phục vụ năng lực phát hiện và đánh giá hậu quả, phân cấp mức độ nghiêm trọng, tổ chức Incident Command, điều tra và giảm thiểu, xác minh khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, hoàn thiện runbook và diễn tập. Trọng tâm là **xác định đúng loại tổn hại trước khi chọn biện pháp**, chứ không chỉ tìm ra thành phần kỹ thuật nào phát cảnh báo.

> **Nguyên tắc:** “Không đọc được” **không chứng minh** “đã mất”; “có bản ghi” **không chứng minh** “đúng”; “giá trị đúng ở một thời điểm” **không chứng minh** “đủ mới”; và “API hoạt động” **không chứng minh** cả ba điều còn lại. Cần kiểm tra **khả dụng, tính đầy đủ, tính đúng đắn và độ mới** như những chiều riêng biệt nhưng có thể đồng thời bị vi phạm.

Các mức severity và ngưỡng trong bài chỉ là ví dụ để luyện phương pháp. Chỉ tiêu RPO/RTO, SLO dữ liệu, quy trình bảo mật, quyền thay đổi production và điều kiện đóng sự cố phải tuân theo chính sách được phê duyệt cho từng hệ thống và hành trình.

## 1. Bốn loại sự cố: định nghĩa và dấu hiệu phân biệt

### 1.1. Ma trận chẩn đoán cơ bản

| Loại | Câu hỏi cốt lõi | Biểu hiện điển hình | Điều **chưa được suy ra** | Trọng tâm ứng cứu |
|---|---|---|---|---|
| **Mất khả dụng (unavailability)** | Dữ liệu có thể được truy cập và sử dụng trong thời hạn cần thiết không? | Query timeout, database không kết nối, API 5xx, quyền truy cập hợp lệ bị từ chối | Dữ liệu trên đĩa đã bị xóa | Khôi phục đường đọc/ghi và kiểm tra dữ liệu còn nguyên |
| **Mất dữ liệu (data loss)** | Những dữ liệu lẽ ra đã được lưu bền vững còn tồn tại hoặc có thể phục hồi không? | Bản ghi đã xác nhận ghi nhưng biến mất, object bị xóa, log nguồn thiếu không thể replay | Không tìm thấy trong một cache/index nghĩa là bản gốc đã mất | Ngăn mất thêm, tìm bản chuẩn, kiểm tra khôi phục và RPO thực |
| **Sai dữ liệu (corruption / incorrectness)** | Dữ liệu hiện có có thỏa bất biến và ý nghĩa nghiệp vụ không? | Sai số tiền, nhầm tenant, trạng thái không nhất quán, duplicate, định dạng/quan hệ sai | HTTP 200 và số hàng đầy đủ nghĩa là dữ liệu đúng | Cô lập nguồn tạo sai, đo phạm vi, đối soát và sửa có kiểm soát |
| **Dữ liệu chậm hoặc cũ (staleness / delayed data)** | Dữ liệu có cập nhật đủ kịp thời cho tác vụ không? | Dashboard trễ 25 phút, CDC lag, watermark đứng, cache không làm mới | Dữ liệu đến muộn nhất thiết là mất vĩnh viễn hoặc giá trị sai | Đo tuổi dữ liệu, tìm điểm nghẽn và bắt kịp an toàn |

**Đơn vị phân loại nên là hành trình hoặc tập dữ liệu cụ thể**, không phải một nhãn cho toàn hệ thống. Ví dụ database gốc vẫn có đủ đơn hàng, nhưng chỉ mục tìm kiếm thiếu một số đơn và dashboard cập nhật muộn. Người dùng gặp hai hậu quả: **không tìm thấy đơn trong search** và **thấy báo cáo cũ**; chưa có cơ sở kết luận đơn hàng gốc bị mất.

### 1.2. Các loại không loại trừ nhau

Một incident có thể phát triển theo chuỗi:

1. Cơ sở dữ liệu ngừng trả lời → **mất khả dụng**.
2. Failover sang replica chưa bắt kịp, một số ghi đã được ACK nhưng không còn trên bản chính mới → **có thể mất dữ liệu**.
3. Replay thiếu idempotency tạo đơn trùng → **sai dữ liệu**.
4. Pipeline phân tích dừng tiêu thụ sự kiện khi failover → **dữ liệu chậm**.

Đừng buộc chọn **duy nhất một loại**. Hãy gắn nhãn cho **các chiều hậu quả đã xác nhận** và giữ riêng các rủi ro còn đang điều tra. Sau khi sửa availability, một incident vẫn có thể cần điều tra loss/corruption/staleness.

### 1.3. “Thiếu” không đồng nghĩa “mất”

Một dữ liệu “không có trên màn hình” có thể là:

- **Không thể truy cập:** request chưa tới nguồn do mạng/quyền/timeouts.
- **Chưa từng được tạo:** thao tác chưa commit hoặc bị từ chối hợp lệ.
- **Đã tạo nhưng chưa lan tới view:** CDC, index, cache hoặc materialized view chậm.
- **Bị lọc sai:** truy vấn, quyền tenant, múi giờ hoặc điều kiện lọc sai.
- **Bị xóa khỏi nguồn chuẩn:** mất dữ liệu thật nếu không có bản phục hồi đáp ứng yêu cầu.
- **Còn bản ghi nhưng giá trị sai:** dữ liệu hỏng/sai, không phải thiếu hàng.

Trước khi nói “mất dữ liệu”, xác minh **nghĩa vụ phải có dữ liệu** (đã ghi thành công tới đâu), **vị trí nguồn chuẩn (system of record)**, **định danh**, **cửa sổ thời gian** và **khả năng phục hồi**.

## 2. Xác định hợp đồng dữ liệu và đường đi của một bản ghi

### 2.1. Bản ghi đi qua nhiều trạng thái

Một thao tác đặt hàng minh họa:

```mermaid
flowchart LR
    U["Người dùng đặt hàng"] --> A["API / Command"]
    A --> T["Transaction DB: nguồn chuẩn"]
    T --> O["Outbox / CDC"]
    O --> Q["Queue / Stream"]
    Q --> P["Processor / ETL"]
    P --> V["Analytics / Search Index"]
    V --> R["Dashboard / Người dùng đọc"]
    T --> C["Cache / Read Replica"]
    C --> B["Ứng dụng đọc giao dịch"]
```

Các điểm cần tách:

- **Command accepted:** yêu cầu tới API; chưa chắc transaction đã commit.
- **Committed/acknowledged:** thao tác ghi được xác nhận theo semantics của dịch vụ; phải biết ACK được phát trước hay sau durability.
- **Durable in source:** bản ghi tồn tại trong hệ thống nguồn với điều kiện bền vững được cam kết.
- **Replicated/projected:** sự kiện đã tới replica, index, analytics hoặc cache.
- **Visible to consumer:** kết quả hiển thị cho người sử dụng và phù hợp nhu cầu nghiệp vụ.

Một sự kiện chưa tới dashboard có thể làm dashboard stale nhưng **nguồn gốc không mất**. Ngược lại, một bản ghi sai ở nguồn có thể được lan nhanh tới mọi view: **fresh nhưng incorrect**.

### 2.2. Data contract tối thiểu

Mỗi tập dữ liệu quan trọng nên trả lời:

| Thuộc tính | Ý nghĩa vận hành |
|---|---|
| **Nguồn chuẩn** | Hệ thống nào có quyền quyết định giá trị đúng? Bản nào chỉ là cache/index? |
| **Điều kiện tồn tại** | Sự kiện nào bảo đảm bản ghi phải được tạo và lưu? |
| **Khóa định danh** | Dùng order_id, event_id, transaction_id hay cặp khóa nào để kiểm tra thiếu/trùng? |
| **Bất biến dữ liệu** | Tổng tiền, khóa ngoại, trạng thái nghiệp vụ, tenant ownership, uniqueness nào phải đúng? |
| **Ngưỡng độ mới** | Bao lâu sau thay đổi ở nguồn thì consumer phải thấy, tính theo nhóm/hành trình nào? |
| **Mô hình nhất quán** | Strong, eventual, snapshot hay batch; có độ trễ hợp lệ theo thiết kế không? |
| **Durability và backup** | ACK ở mức nào, retention, RPO/RTO, kiểm tra restore thực tế ra sao? |
| **Chủ trách nhiệm** | Service owner, data owner, downstream consumer và người phê duyệt khôi phục là ai? |

**Không thể định nghĩa stale nếu không có kỳ vọng độ mới.** Một báo cáo chạy cuối ngày hợp lệ dù chậm hơn thời gian thực; một bộ định giá trong giao dịch trực tiếp có thể không chấp nhận cùng độ trễ đó.

### 2.3. Phân biệt sự thật nghiệp vụ và cách biểu diễn

Một order có thể có nhiều bản biểu diễn:

- Bản chuẩn trong transaction database.
- Event `OrderCreated` trong outbox/stream.
- Tài liệu trong search index.
- Snapshot trong cache.
- Hàng tổng hợp trong data warehouse.
- Bản xuất gửi đối tác.

Khi phát hiện lệch, ghi rõ **bản nào** đang sai/chậm/không khả dụng và **bản nào được xem là nguồn đối chiếu**. Không coi dữ liệu phân tích là nguồn chuẩn cho quyết định tài chính nếu hợp đồng dữ liệu không quy định như vậy.

## 3. Mất khả dụng: dữ liệu còn nhưng không truy cập hoặc sử dụng được

### 3.1. Các dạng mất khả dụng

- **Read path unavailable:** API timeout, pool cạn kết nối, DNS/network partition, read replica không phục vụ.
- **Write path unavailable:** request ghi bị từ chối, transaction không commit, hệ thống đặt ở read-only để bảo toàn dữ liệu.
- **Partial availability:** chỉ một vùng, tenant, permission class, loại truy vấn hoặc hành trình gặp lỗi.
- **Logical unavailability:** dữ liệu hiện hữu nhưng index/query/filter sai khiến người dùng không tìm được, dù truy cập trực tiếp theo ID vẫn thành công.
- **Operational unavailability:** bản sao có thể còn nguyên nhưng không được phép phục vụ do chưa chứng minh tính đúng đắn hoặc thiếu khóa giải mã hợp lệ.

Mất khả dụng **không nhất thiết liên quan đến dung lượng lưu trữ hoặc số bản ghi**. Một sự cố credential có thể khóa tất cả truy cập hợp lệ trong khi dữ liệu vẫn bền vững.

### 3.2. Cách xác minh

1. Xác nhận **hành trình thất bại**: người dùng đọc/gửi dữ liệu nào, có deadline nào?
2. Phân tách **read và write**. Có trường hợp đọc được dữ liệu cũ nhưng ghi không thể commit.
3. Kiểm tra **endpoint, vùng, tenant, client version**, kết nối và độ trễ.
4. Xác nhận hệ thống nguồn có tồn tại bằng chứng durability, **không suy từ health check**.
5. Tìm đường truy cập an toàn đã được kiểm chứng: replica phù hợp, failover có kiểm soát, cache với giới hạn freshness rõ.
6. Sau mitigation, kiểm tra **đọc và ghi end-to-end**, kết quả nghiệp vụ và dữ liệu nhận được sau retry.

### 3.3. Cảnh báo sai thường gặp

HTTP 200 không đủ để kết luận availability theo nghiệp vụ: một API có thể trả “đang xử lý” vô thời hạn, hoặc hiển thị cache cũ vượt thời hạn chấp nhận. Ngược lại HTTP 5xx tăng không chứng minh mất dữ liệu.

Ví dụ người dùng gửi thanh toán rồi gặp timeout. Phải xác định timeout xảy ra **trước hay sau commit**. Không khuyên người dùng thử lại vô điều kiện nếu thao tác có thể đã thực hiện; dùng transaction ID/idempotency key và cơ chế đối soát.

## 4. Mất dữ liệu: đã cam kết tồn tại nhưng không còn hoặc không thể khôi phục đủ

### 4.1. Cần phân biệt mất tạm thời với mất bền vững

Một bản ghi không tìm được trên replica không chứng minh mất vĩnh viễn. Với từng ID, đặt các câu hỏi:

- Có bằng chứng lệnh ghi **được chấp nhận và commit** không? Ngữ nghĩa ACK là gì?
- Bản ghi còn trong **primary, replica, WAL/binlog, outbox, backup, object version, event stream** không?
- Có bị **xóa logic (soft delete), retention, TTL, partition drop** hoặc quyền lọc nhầm không?
- Dữ liệu có thể dựng lại từ **nguồn được phép và đủ độ tin cậy** không?
- Khoảng mất bắt đầu/kết thúc lúc nào, có tiếp tục lan hay không?

**Mất dữ liệu thật** cần gắn với hợp đồng lưu giữ: dữ liệu lẽ ra phải tồn tại/khôi phục được nhưng hiện không còn đáp ứng cam kết đó. Nếu còn nguồn chuẩn có thể dựng đầy đủ, có thể là **mất bản sao/index** (và gây mất khả dụng), không phải mất bản ghi gốc.

### 4.2. Nguyên nhân phổ biến

- Lệnh `DELETE` / `TRUNCATE` / migration sai điều kiện hoặc nhầm tenant.
- Retention/TTL bị đặt ngắn, lifecycle xóa object không đúng.
- Failover bất đồng bộ trước khi replica nhận đủ những commit đã được ACK.
- Backup có nhưng không chứa các bản ghi mới nhất hoặc không dùng được.
- Sự kiện bị bỏ qua bởi consumer, dead-letter queue, checkpoint sai; ở góc nhìn consumer dữ liệu “mất” nhưng nguồn còn.
- Xử lý idempotency sai khiến event mới bị coi là đã xử lý.
- Lỗi thao tác hoặc mã hóa khiến dữ liệu chưa thể giải mã, chưa thể xác định khả năng phục hồi.

### 4.3. RPO và RTO: hai câu hỏi khác nhau

- **RPO — Recovery Point Objective:** mức mất dữ liệu theo thời gian tối đa *có thể chấp nhận* theo cam kết. Ví dụ RPO mục tiêu 5 phút nghĩa là mục tiêu phục hồi không mất hơn khoảng 5 phút thay đổi gần nhất; đây không phải cam kết tự động hoàn thành hay bảo đảm dữ liệu có thể khôi phục.
- **RTO — Recovery Time Objective:** thời gian mục tiêu để khôi phục dịch vụ/chức năng chấp nhận được sau sự cố theo định nghĩa đo của tổ chức.

Cần đo **mức thực tế** sau incident: điểm dữ liệu cuối cùng phục hồi so với điểm được cam kết, **giao dịch nào còn thiếu**, mất bao nhiêu lâu, và hệ thống đã thực sự phục vụ nghiệp vụ chưa. RPO đạt không đồng nghĩa dữ liệu đúng; RTO đạt không đồng nghĩa không có tổn thất.

Ví dụ backup gần nhất lúc 09:00, mất primary lúc 09:07, nhưng có các thay đổi đã ACK trong khoảng đó. Restore bản 09:00 có thể gây mất tới 7 phút dữ liệu nếu không replay được log. **Không kết luận “chỉ mất 7 phút”** trước khi kiểm tra log, replication và các transaction ID thực tế.

### 4.4. Quy tắc an toàn khi nghi mất dữ liệu

1. **Ngăn phá hủy thêm**: dừng luồng ghi/xóa sai theo quyền hạn và đánh giá tác động của việc dừng.
2. **Bảo toàn chứng cứ**: snapshot, log, ID đối tượng và timeline theo quy trình; không ghi đè nguồn tốt.
3. **Tìm nguồn chuẩn và bản sao có thể tin cậy**; kiểm tra độ bao phủ theo thời gian, tenant, partition.
4. **Thử restore trong môi trường cô lập**, đối chiếu checksum, count, khóa định danh và bất biến.
5. **Lập kế hoạch merge/replay** với idempotency, thứ tự sự kiện, xử lý conflict và phê duyệt dữ liệu.
6. **Kiểm chứng kết quả cuối** ở hệ thống nghiệp vụ và downstream trước khi tuyên bố phục hồi.

Không chạy thao tác restore đè production hoặc replay toàn bộ stream khi chưa có phân tích phạm vi và kế hoạch rollback. **Một bản backup hiện hữu chưa đủ chứng minh có thể phục hồi**.

## 5. Sai dữ liệu: có bản ghi nhưng phá vỡ sự thật hoặc bất biến nghiệp vụ

### 5.1. Những kiểu sai dữ liệu cần nhận diện

| Nhóm sai | Ví dụ | Vì sao chỉ kiểm tra có/không chưa đủ |
|---|---|---|
| **Sai giá trị** | Đơn 100.000 đồng bị ghi thành 1.000.000 đồng | Bản ghi vẫn tồn tại và truy vấn trả thành công |
| **Sai quan hệ** | Hóa đơn liên kết sai order_id hoặc tenant_id | Các bảng riêng lẻ đầy đủ nhưng quan hệ sai |
| **Sai trạng thái** | Đã thanh toán nhưng trạng thái còn pending; đã hủy nhưng vẫn xuất kho | Ngữ nghĩa nghiệp vụ không nhất quán |
| **Bản ghi trùng** | Replay tạo hai khoản thu cho một ý định thanh toán | Tổng hàng tăng nhưng không đúng giao dịch thật |
| **Thiếu thành phần của bản ghi** | Có header của đơn nhưng mất một item bắt buộc | Số order không đổi, nội dung sai |
| **Sai thứ tự/phiên bản** | Event cũ ghi đè phiên bản mới | Giá trị quay về quá khứ dù cập nhật gần đây |
| **Sai schema/đơn vị** | Đổi cents thành currency units mà không quy đổi | Dữ liệu có thể đúng kiểu nhưng sai ý nghĩa |
| **Sai quyền hoặc liên tenant** | Người dùng tenant A thấy dữ liệu tenant B | Vừa sai kết quả vừa có nguy cơ phơi nhiễm thông tin |

Khi liên quan đến đọc dữ liệu ngoài quyền, cần kích hoạt **quy trình bảo mật** phù hợp. Không chỉ coi đây là bug hiển thị hoặc lỗi chất lượng dữ liệu thông thường.

### 5.2. Bất biến nghiệp vụ (invariants)

Một bất biến là điều kiện phải đúng với dữ liệu hợp lệ. Ví dụ:

- `order_total_cents = SUM(line_total_cents)` cho các dòng đã được xác nhận, sau khi áp đúng quy tắc thuế, phí và giảm giá.
- Mỗi `payment_intent_id` chỉ có một kết quả thanh toán cuối cùng hợp lệ theo quy tắc idempotency.
- Một record có `tenant_id` khớp chủ sở hữu được xác thực và quyền truy cập.
- Trạng thái có chuyển tiếp hợp lệ, ví dụ `CREATED → PAID → FULFILLED`, không tự quay ngược nếu không có sự kiện bù trừ.
- Hệ thống tồn kho không được âm **khi nghiệp vụ không cho phép**.
- Dữ liệu tổng hợp phải đối chiếu với nguồn trong một độ trễ và tập lọc được định nghĩa.

Không biến mọi giá trị “lạ” thành lỗi: nghiệp vụ có thể cho phép số dư âm, giao dịch hoàn/điều chỉnh hoặc dữ liệu chưa hoàn tất trong một khoảng thời gian. **Bất biến phải do chủ dữ liệu/nghiệp vụ xác nhận**, không suy diễn từ tên cột.

### 5.3. Rủi ro lan truyền của dữ liệu sai

Một giá trị sai trong nguồn chuẩn có thể chảy qua CDC, stream, warehouse, search index và thông báo gửi khách hàng. Khi điều tra cần xác định:

1. **Nguồn phát sinh sai:** code, migration, batch, cấu hình, thao tác thủ công, hợp đồng dữ liệu.
2. **Cửa sổ và tập đối tượng:** phiên bản, thời điểm, partition, tenant, transaction IDs.
3. **Những nơi đã nhận:** consumer groups, cache, index, report, API bên thứ ba.
4. **Cơ chế bù trừ:** event correction, backfill, replay, reindex; cần idempotency và ordering.
5. **Hành động bảo toàn:** ngăn tiếp tục phát dữ liệu sai nếu được ủy quyền; giữ chứng cứ và nguồn đúng.

Một `UPDATE` “sửa vài hàng” trong production không chứng minh mọi downstream đã được sửa. Cũng không nên phát lại event nhiều lần khi chưa đảm bảo logic deduplication.

### 5.4. Sai dữ liệu và dữ liệu chậm có thể tạo hậu quả tương tự

Nếu hệ thống hiển thị giá đúng của **30 phút trước**, giá có thể là lịch sử hợp lệ nhưng **không hợp lệ cho giao dịch hiện tại**. Lúc đó:

- Xét nguồn/vùng đệm: **stale** vì vượt freshness SLO.
- Xét kết quả giao dịch: **incorrect** nếu người dùng bị tính tiền theo giá không còn được phép dùng.

Có thể cần gắn **cả hai loại** và đánh giá theo hậu quả, thay vì tranh cãi chỉ chọn một nhãn.

## 6. Dữ liệu chậm: đúng tại nguồn nhưng không kịp tới người sử dụng

### 6.1. Freshness khác query latency

**Query latency** là thời gian từ khi một người dùng gửi yêu cầu tới lúc nhận được phản hồi. **Data freshness** là mức độ mới của thông tin được trả về so với thay đổi nguồn cần được phản ánh.

Ví dụ dashboard phản hồi trong 80 ms nhưng dữ liệu bán hàng là của 25 phút trước: latency tốt nhưng freshness kém. Ngược lại, truy vấn mất 3 giây nhưng trả đủ dữ liệu tới thời điểm hiện tại: freshness tốt, latency chưa đạt. Hai SLI phải được theo dõi riêng.

### 6.2. Những loại thời gian trong pipeline

| Trường thời gian | Nghĩa | Cẩn trọng |
|---|---|---|
| **Event time** | Thời điểm sự kiện thực sự phát sinh theo nguồn nghiệp vụ | Đồng hồ nguồn có thể lệch, client offline hoặc event đến muộn |
| **Ingestion time** | Thời điểm pipeline nhận sự kiện | Không chứng minh thời điểm sự kiện xảy ra |
| **Processing time** | Thời điểm một bước xử lý chạy | Có thể nhiều lần do retry/reprocessing |
| **Commit/visibility time** | Lúc trạng thái trở nên bền vững hoặc nhìn thấy trong hệ tiêu thụ | Tùy hệ thống, có thể khác nhau giữa source và read model |
| **Watermark/progress marker** | Dấu tiến độ logic của stream/batch đã hoàn thành một phạm vi nhất định | Không phải lúc nào cũng bằng max event time thấy được |

**Không dùng `MAX(event_time)` làm bằng chứng duy nhất cho freshness.** Một event mới bất thường có thể kéo max lên gần hiện tại, trong khi hàng nghìn sự kiện cũ còn kẹt; cũng có thể nguồn ít phát sinh event nên max cũ là bình thường. Cần biết **có sự kiện mới được kỳ vọng không**, checkpoint, độ bao phủ và backlog.

### 6.3. Công thức đo độ mới có điều kiện

Với một tập dữ liệu có lịch cập nhật được xác định, có thể xem:

```text
observed_age = observation_time - latest_valid_source_event_time
delivery_lag = destination_visible_time - source_commit_time
end_to_end_lateness = consumer_visible_time - event_time

freshness_violation = observed_age > freshness_objective
                      AND expected_updates_exist
```

Các công thức là **khung định nghĩa**. Thực tế phải làm rõ: event-time có đáng tin; dữ liệu nào đủ điều kiện; hệ thống có hỗ trợ late arrivals; đo theo từng partition/tenant; SLA độ mới tính từ event, commit hay kỳ batch. Không lấy hiệu hai đồng hồ chưa đồng bộ làm sự thật tuyệt đối.

### 6.4. Nguyên nhân dữ liệu chậm

- Consumer group bị đứng hoặc partition backlog tăng.
- CDC connector mất kết nối, checkpoint không tiến.
- Batch chạy muộn, upstream không giao tệp đúng giờ.
- Queue bị throttle, worker thiếu tài nguyên.
- Dependency cung cấp dữ liệu bị chậm, dù API đọc cuối vẫn khỏe.
- Cache TTL quá dài hoặc invalidation bị bỏ lỡ.
- Schema thay đổi làm message bị reject, dead-letter queue tăng.
- Đường mạng giữa vùng có độ trễ hoặc dữ liệu đến sai thứ tự.
- Một partition/tenant bị “kẹt” trong khi trung bình toàn hệ thống vẫn tốt.

Khi phục hồi, phải kiểm tra **watermark theo từng partition quan trọng**, backlog age và dữ liệu hiển thị thật, không chỉ consumer process ở trạng thái `running`.

### 6.5. Dữ liệu cũ bao lâu là sự cố?

Tùy data contract:

- Giá/tồn kho cho checkout có thể cần rất mới; độ trễ quá ngưỡng làm sai nghiệp vụ.
- Báo cáo doanh thu có thể chấp nhận cập nhật định kỳ nếu người dùng biết và đúng cam kết.
- Một chỉ số không phát sinh event trong 2 giờ có thể bình thường với tập dữ liệu hiếm sự kiện.
- Báo cáo đã đóng kỳ có thể **cố ý bất biến**, không được coi stale chỉ vì timestamp cũ.

Không gán một ngưỡng 5 phút hoặc 30 phút cho mọi dataset. Nếu chưa có freshness objective, incident cần chủ nghiệp vụ xác nhận **kết quả nào phải đến đúng lúc để còn hữu ích**.

## 7. Cây quyết định chẩn đoán: nhận diện chiều tổn hại

```mermaid
flowchart TD
    A["Người dùng báo thiếu/sai/chậm dữ liệu"] --> B["Xác định hành trình, khóa bản ghi, cửa sổ, nguồn chuẩn"]
    B --> C{"Đường đọc hoặc ghi hiện có hoạt động đúng hạn?"}
    C -->|"Không"| D["Ghi nhận mất khả dụng; kiểm tra đường mạng/quyền/service"]
    C -->|"Có hoặc một phần"| E["So với nguồn chuẩn và chứng cứ commit"]
    D --> E
    E --> F{"Đối tượng được cam kết tồn tại có còn hoặc phục hồi được?"}
    F -->|"Không, đã xác minh"| G["Mất dữ liệu; ngăn phá hủy và lập kế hoạch phục hồi"]
    F -->|"Chưa biết"| H["Giữ nghi vấn; bảo toàn chứng cứ, không tuyên bố mất vĩnh viễn"]
    F -->|"Có"| I{"Giá trị, quan hệ, quyền và trạng thái đúng?"}
    I -->|"Không"| J["Sai dữ liệu; cô lập nguồn tạo sai và đối soát"]
    I -->|"Có"| K{"Đủ mới cho mục tiêu nghiệp vụ?"}
    K -->|"Không"| L["Dữ liệu chậm/cũ; kiểm tra pipeline, watermark, cache"]
    K -->|"Có"| M["Kiểm tra nhóm khác và các triệu chứng còn lại"]
    G --> N["IC đánh giá hậu quả và ưu tiên hành động"]
    H --> N
    J --> N
    L --> N
    M --> N
    N --> O["Giảm thiểu; xác minh độc lập, tiếp tục đánh giá"]
```

**Cây không buộc kết quả chỉ có một nhánh.** Nếu đường đọc hỏng, chưa thể kiểm tra dữ liệu nguồn trong thời điểm đó; trạng thái loss/corruption/freshness vẫn là **chưa xác định**. Nếu đồng thời có hai dấu hiệu, tạo hai workstream và gộp quyết định severity theo hậu quả có căn cứ.

### 7.1. Bốn câu hỏi bắt buộc trước khi đặt nhãn

1. **Dữ liệu có tồn tại ở nguồn đúng không?** Nếu nguồn không thể truy cập, câu trả lời có thể là “chưa biết”, không phải “không”.
2. **Dữ liệu đó có đúng không?** Kiểm tra giá trị, quan hệ, quyền, idempotency, bất biến và tập đã ảnh hưởng.
3. **Dữ liệu có đủ mới không?** Dựa trên yêu cầu nghiệp vụ cụ thể và mốc thời gian đáng tin.
4. **Người dùng có truy cập và sử dụng được không?** Kể cả deadline, hành trình cuối và chất lượng kết quả.

Ghi kèm **nguồn kiểm tra và độ tin cậy**. Nhãn một chiều cần được xem lại khi có bằng chứng mới.

## 8. Thiết kế SLI và tín hiệu cảnh báo cho từng loại

### 8.1. Bảng chỉ số

| Chiều | SLI đề xuất | Phương pháp | Điểm mù cần kiểm tra |
|---|---|---|---|
| **Availability** | Tỷ lệ hành trình đọc/ghi hoàn tất đúng hạn | Synthetic + kết quả giao dịch end-to-end trên eligible operations | Request không vào backend bị loại khỏi mẫu |
| **Durability / Loss** | Số operation đã ACK nhưng không tồn tại/không phục hồi được; phạm vi RPO thực | Đối chiếu commit/outbox/backup và ID ở nguồn đáng tin | Sự kiện chưa từng commit bị nhầm là mất |
| **Correctness** | Tỷ lệ bản ghi/transaction vi phạm bất biến, giá trị bị lệch, quan hệ không hợp lệ | Reconciliation, validation, business invariant, sampling có kiểm soát | Thông số SLI không bao phủ logic nghiệp vụ |
| **Freshness** | Tuổi dữ liệu theo consumer, % partition/tenant vượt SLO, lag/watermark, backlog age | Event/commit/visible timestamps, checkpoint, heartbeat, lịch kỳ | Một max timestamp mới che backlog ở nhóm khác |
| **Observability** | Độ tươi log, sample count, coverage, ingestion lag | So sánh nguồn đo, freshness của collector, synthetic độc lập | “0 lỗi” khi “0 telemetry” |

Ví dụ với hành trình checkout, kết quả **thành công về nghiệp vụ** phải bao gồm việc đơn được xác nhận đúng và thanh toán có trạng thái nhất quán. Một HTTP 200 từ gateway chưa đủ.

### 8.2. Đếm đúng mẫu số

Một failure rate có ý nghĩa khi mẫu số là **lượt hành trình đủ điều kiện** trong cùng cửa sổ, không phải tất cả request của site. Tương tự:

- Số order bị sai phải dùng **số order thuộc cửa sổ/phiên bản nguy cơ** làm mẫu số, không lấy toàn bộ order lịch sử.
- Tỷ lệ missing records phải so **tập source đã commit và phải xuất hiện ở đích**, sau khi trừ điều kiện lọc/retention hợp lệ.
- Độ mới của từng tenant/partition phải so theo **kỳ vọng cập nhật tương ứng**, tránh lấy trung bình toàn cục.
- Số người dùng duy nhất bị ảnh hưởng không thể suy từ số retry hoặc số bản ghi.

Không cộng các tập `COUNT(DISTINCT user_id)` theo vùng nếu cùng một người có thể đi qua nhiều vùng. Cần tính hợp tập hợp hoặc nêu phép ước lượng và sai số.

### 8.3. Phân cấp theo hậu quả, không theo triệu chứng

Một báo cáo chậm vài phút có thể ít nghiêm trọng nếu phù hợp lịch công bố; nhưng vài giây dữ liệu sai trong thanh toán có thể tạo hậu quả lớn. Một bản ghi nhạy cảm bị hiển thị sai tenant có thể cần escalation bảo mật dù số lượng nhỏ. Incident Commander nên xét:

- Hành trình và đối tượng chịu tác động; phạm vi đã xác nhận và tiềm năng.
- Hậu quả availability, completeness, correctness, freshness và bảo mật.
- Thời lượng, deadline nghiệp vụ, khả năng đảo ngược, khả năng phục hồi.
- Độ tin cậy và dữ liệu chưa có; nguy cơ lan rộng khi hệ thống tiếp tục chạy.
- Quy tắc SEV chính thức và nhánh ngoại lệ cần chuyên gia dữ liệu/an ninh.

Không tự động phân loại một “data incident” thành SEV1; cũng không hạ mức chỉ vì không có 5xx hay ảnh hưởng ít người.

## 9. Truy vấn kiểm tra an toàn: ba câu hỏi thực tiễn

**Lưu ý chung:** Các ví dụ SQL sau là **minh họa PostgreSQL theo giả định schema**, không phải script chạy thẳng trên production. Thực thi bằng quyền **read-only**, giới hạn tenant/cửa sổ và tài nguyên, không đưa ID nhạy cảm vào kênh rộng. Với database lớn, chủ hệ thống cần chọn snapshot/replica an toàn và kiểm tra kế hoạch truy vấn; phép đo có thể bị sai do độ trễ replica. Không dùng truy vấn SELECT đơn lẻ làm lý do chạy sửa dữ liệu.

### 9.1. Kiểm tra bản ghi có ở nguồn nhưng thiếu ở read model

Giả định:

- `orders_source(order_id, committed_at, tenant_id)` là tập order đã commit.
- `orders_search(order_id, indexed_at)` là bản chỉ mục.
- Search có nghĩa vụ cập nhật các order sau một khoảng trễ tối đa đã biết.

```sql
WITH committed AS (
    SELECT s.order_id, s.committed_at, s.tenant_id
    FROM orders_source AS s
    WHERE s.committed_at >= :start_time
      AND s.committed_at <  :end_time
      AND s.tenant_id = :tenant_id
),
missing_index AS (
    SELECT c.order_id, c.committed_at
    FROM committed AS c
    WHERE NOT EXISTS (
        SELECT 1
        FROM orders_search AS i
        WHERE i.order_id = c.order_id
    )
)
SELECT COUNT(*) AS missing_in_search
FROM missing_index;
```

Kết quả dương **không tự chứng minh loss ở nguồn**. Nó chỉ chứng minh chênh lệch giữa hai tập trong cửa sổ định nghĩa, và có thể là **index lag**, lỗi điều kiện lọc, eventual consistency hợp lệ hoặc mất bản sao. Cần loại những order còn nằm trong cửa sổ trễ chấp nhận được và đảm bảo `orders_search` không dùng predicate nghiệp vụ khác.

### 9.2. Kiểm tra sai giá trị bằng bất biến đã được phê duyệt

Giả định `orders(order_id, total_cents, status)` và `order_lines(order_id, line_total_cents)`, trong đó `total_cents` có nghĩa đúng bằng tổng các dòng của order đã hoàn tất, **không có thuế/phí/giảm giá riêng**:

```sql
WITH line_totals AS (
    SELECT order_id, SUM(line_total_cents) AS computed_total_cents
    FROM order_lines
    WHERE order_id IN (
        SELECT order_id
        FROM orders
        WHERE completed_at >= :start_time
          AND completed_at < :end_time
          AND status = 'COMPLETED'
    )
    GROUP BY order_id
)
SELECT o.order_id,
       o.total_cents AS stored_total_cents,
       l.computed_total_cents
FROM orders AS o
LEFT JOIN line_totals AS l
       ON l.order_id = o.order_id
WHERE o.completed_at >= :start_time
  AND o.completed_at < :end_time
  AND o.status = 'COMPLETED'
  AND (l.order_id IS NULL
       OR o.total_cents IS DISTINCT FROM l.computed_total_cents)
ORDER BY o.order_id
LIMIT 100;
```

Nếu hệ thống có phí, thuế, coupon, partial refund hoặc công thức khác thì ví dụ này **không còn là bất biến đúng**. Hãy điều chỉnh logic với chủ nghiệp vụ trước khi dùng kết quả để phân loại corruption. `LIMIT 100` chỉ giới hạn số dòng trả về, **không phải toàn bộ số order sai**.

### 9.3. Kiểm tra độ mới theo partition/tenant

Giả định `pipeline_progress(consumer_name, partition_id, last_committed_event_at, last_visible_at, sampled_at)`. Mỗi partition được kỳ vọng có tiến độ thường xuyên, các timestamp cùng chuẩn UTC và đang được cập nhật đáng tin.

```sql
SELECT consumer_name,
       partition_id,
       last_committed_event_at,
       last_visible_at,
       sampled_at,
       EXTRACT(EPOCH FROM (sampled_at - last_visible_at))
           AS observed_visibility_age_seconds
FROM pipeline_progress
WHERE consumer_name = :consumer_name
  AND sampled_at >= :freshness_check_start
ORDER BY observed_visibility_age_seconds DESC
LIMIT 100;
```

Chỉ số này đo **tuổi của dấu tiến độ hiển thị theo thời điểm lấy mẫu**, không tự chứng minh dữ liệu người dùng thiếu bao lâu. Để đo end-to-end, cần so `source_commit_time` với `consumer_visible_time` trên **cùng event ID**, đồng thời xem backlog, update expectation và trạng thái missing sample. Nếu bảng progress bị stale, phép đo cũng có thể sai.

### 9.4. Kiểm tra completeness cần đối chiếu khóa, không chỉ số hàng

Hai bảng đều có 10.000 hàng **không chứng minh cùng 10.000 record**. Một bảng có thể mất 20 ID và thêm 20 ID trùng/khác. Tốt nhất đối chiếu **tập ID** (và phiên bản, tenant, phân vùng nếu thích hợp), sau đó tính số trùng, số thiếu, độ lệch giá trị và phạm vi thời gian. Các phép kiểm tra tốn kém cần có kế hoạch tải, quyền truy cập và thời gian phù hợp trước khi chạy.

## 10. Quy trình triage cho Incident Commander và data responders

### 10.1. Phối hợp theo các workstream

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Duy trì bức tranh hậu quả, phân cấp tạm thời, quyết định nguồn lực, owner, cadence, trigger escalation và tiêu chí recovery |
| **Technical Lead / On-call** | Khoanh vùng kết nối, dịch vụ, deployment, chọn mitigation và kiểm chứng end-to-end |
| **Data Owner / DBA / Data Engineer** | Xác nhận nguồn chuẩn, commit semantics, backup, RPO, checkpoint, bất biến, phương án restore/replay |
| **Impact Lead** | Định lượng người dùng/tenant/partition/giao dịch, phân biệt confirmed/potential/unknown, đo freshness và coverage |
| **Business Owner** | Xác nhận deadline, giá trị đúng và mức chấp nhận được của tính mới/dữ liệu, phê duyệt xử lý nghiệp vụ |
| **Security / Privacy** | Xử lý nghi truy cập ngoài quyền, chứng cứ nhạy cảm và yêu cầu thông báo chuyên biệt |
| **Comms / Scribe** | Ghi timeline, quyết định, bằng chứng, cập nhật đúng đối tượng và mốc thông báo |

Một người có thể kiêm nhiều vai trò khi sự cố nhỏ; với restore, sửa dữ liệu hoặc giao dịch tài chính quan trọng, cần phân biệt **người đề xuất** và **người phê duyệt** theo quyền hạn. Không để một kỹ sư một mình chạy restore đè dữ liệu chỉ vì áp lực khôi phục nhanh.

### 10.2. Bảy bước từ phát hiện tới quyết định

**Bước 1 — Định nghĩa triệu chứng theo người dùng:** “Từ 14:10, dashboard tồn kho tenant A không phản ánh giao dịch mới” tốt hơn “Kafka consumer lag tăng”. Ghi người báo, thời điểm và điều kiện đủ.

**Bước 2 — Tìm nguồn chuẩn và hợp đồng dữ liệu:** dataset nào là system of record, bảng nào là view, thời hạn freshness và bất biến nào áp dụng.

**Bước 3 — Phân loại theo bốn chiều:** availability, loss, correctness, freshness, mỗi chiều đánh dấu **confirmed / suspected / unknown**. Nếu chưa đọc được nguồn, **loss=unknown** là trạng thái hợp lệ.

**Bước 4 — Định lượng phạm vi:** tập khóa ID đã commit, người dùng/tenant/vùng/partition, cửa sổ, tỷ lệ và mức độ nhạy cảm. Tránh lấy tổng request làm số người dùng.

**Bước 5 — Khống chế an toàn:** cô lập đường ghi sai/xóa sai, dừng rollout nếu cần, bảo toàn log/snapshot, giảm tác động bằng fallback đã kiểm chứng. Không tự sửa dữ liệu trực tiếp nếu chưa có kế hoạch.

**Bước 6 — Chọn phục hồi theo loại:** khôi phục đường truy cập; restore/replay có kiểm tra; sửa correctness có đối soát; bắt kịp pipeline/reindex với ordering và idempotency.

**Bước 7 — Kiểm chứng và cập nhật:** đo lại bốn chiều, mốc phục hồi theo nghiệp vụ, trạng thái backlog, rủi ro tồn dư; cập nhật SEV/priority, thông báo và mốc review theo policy.

### 10.3. Khung ghi nhận mức chắc chắn

| Mức thông tin | Cách ghi |
|---|---|
| **Đã xác nhận** | “1.200 order IDs đã commit ở source không hiện trong search index lúc 14:20” |
| **Có nguy cơ** | “Các event từ partition 5 có thể chưa được áp dụng đúng sau checkpoint mới” |
| **Chưa biết** | “Chưa xác định liệu dữ liệu có mất trong source vì primary hiện không truy cập được” |
| **Đã loại trừ trong phạm vi kiểm tra** | “Đã so khớp 200 transaction IDs của tenant B và không thấy lệch giá trị” |

Không viết “đã mất 1.200 đơn” khi mới chứng minh **không có trong search index**. Tương tự không nói “dữ liệu an toàn” khi còn cửa sổ audit hoặc backup chưa kiểm tra.

## 11. Chiến lược giảm thiểu và khôi phục khác nhau theo loại

### 11.1. Ma trận thao tác

| Loại đã xác nhận | Giảm thiểu ưu tiên | Phục hồi thích hợp | Bằng chứng hoàn tất |
|---|---|---|---|
| **Mất khả dụng** | Khôi phục kết nối, giới hạn tải, chuyển tuyến an toàn, read-only/fallback theo policy | Khôi phục read/write path với tính nhất quán được kiểm chứng | Journey thành công cho các nhóm bị ảnh hưởng, dữ liệu đúng và đủ mới |
| **Mất dữ liệu** | Chặn xóa/ghi đè tiếp, bảo vệ bản tốt, snapshot/audit | Restore thử trong môi trường cô lập, replay/merge có idempotency và phê duyệt | Danh sách ID đã mất/được phục hồi, RPO thực, bất biến và downstream đối chiếu |
| **Sai dữ liệu** | Dừng nguồn tạo sai hoặc cô lập bản sai; ngăn lan nếu an toàn | Sửa/bù trừ có kế hoạch, đối soát nguồn đúng, rebuild projections | Tập bị ảnh hưởng đạt invariant, không sai mới và các consumer nhất quán |
| **Dữ liệu chậm** | Duy trì cảnh báo dữ liệu cũ, công bố freshness rõ; mở kênh tạm nếu hợp lệ | Sửa connector/worker, xử lý backlog, replay/reindex với thứ tự đúng | Lag/watermark và dữ liệu hiển thị đạt freshness objective theo từng nhóm |

**Mọi phương án khôi phục cần xét tác động phụ.** Failover có thể tạo loss nếu replica chưa đồng bộ; replay có thể tạo duplication; cache có thể làm sai dữ liệu; backfill có thể đẩy tải làm dịch vụ lại mất khả dụng.

### 11.2. Thứ tự an toàn khi loss và corruption đi cùng

Một quy trình minh họa:

1. Bảo đảm không còn đường **xóa/ghi sai đang tiếp diễn** (nếu khống chế được an toàn).
2. Giữ các bản dữ liệu và log có thể dùng để đối chiếu; tránh ghi chồng lên nguồn còn đúng.
3. Xác định cửa sổ nguồn lỗi, tập transaction ID và các hệ thống đã nhận.
4. Tạo **bản ứng viên phục hồi** trong môi trường tách biệt, đo count, checksum, invariants, độ mới.
5. Lập phương án **merge/bù trừ/replay** với người phê duyệt; dự đoán hiệu ứng lên consumer và hàng đợi.
6. Kiểm tra ở phạm vi nhỏ, ghi chứng cứ trước/sau, rồi triển khai có giám sát.
7. Xác nhận người dùng và hệ thống downstream, xử lý giao dịch pending/trùng; truyền thông phần còn chưa giải quyết.

Không sửa hàng loạt trong production bằng một `UPDATE` hoặc `DELETE` chưa được kiểm chứng. Khi cần sửa dữ liệu nhạy cảm hoặc tài chính, tuân thủ thẩm quyền và kênh kiểm toán tương ứng.

### 11.3. Khôi phục freshness không có nghĩa “chạy lại mọi event”

Backfill/replay từ vị trí checkpoint cũ có thể làm chậm pipeline thêm, tạo bản ghi trùng hoặc phát sai thứ tự. Trước khi làm:

- Kiểm tra **consumer semantics** (at-least-once, effectively-once, exactly-once theo phạm vi cụ thể).
- Xác định **idempotency key**, thứ tự xử lý theo entity và các điều kiện event version.
- Xác định **window cần chạy lại**, những consumer nào có thể nhận lại event.
- Kiểm soát tải lên source/destination, giới hạn tốc độ và độ trễ người dùng.
- Đo **backlog decreasing**, độ mới đến người dùng và correctness sau khi bắt kịp.
- Ghi dữ liệu vẫn có thể đến muộn hơn watermark và cách xử lý out-of-order.

Một pipeline báo lag=0 sau khi **bỏ qua** các event lỗi không phải phục hồi hợp lệ nếu hợp đồng yêu cầu xử lý chúng.

## 12. Bảy tình huống so sánh để tránh phân loại nhầm

### Tình huống A — Primary database không truy cập được, bản ghi vẫn nguyên

**Quan sát:** API đọc đơn hàng timeout trong 9 phút; replication/backup vẫn có nhưng chưa thử failover. Người dùng không xem được đơn.

**Phân loại:** **Mất khả dụng đã xác nhận**. **Mất dữ liệu chưa xác định**, không có cơ sở kết luận tất cả order đã biến mất.

**Ứng cứu:** Khôi phục đường đọc có kiểm soát, đánh giá failover và RPO/RTO trước khi chuyển, xác minh read/write end-to-end cùng các nhóm bị lỗi.

**Không nên làm:** Restore đè primary chỉ vì ứng dụng không kết nối được.

### Tình huống B — Job dọn dẹp xóa nhầm đơn đã commit

**Quan sát:** Một job có quyền xóa ghi nhận xóa ngoài phạm vi; bản ghi source từng tồn tại theo transaction log. Một backup có thể chứa bản tốt, nhưng chưa kiểm tra khả năng restore.

**Phân loại:** Có **dấu hiệu mất dữ liệu** nghiêm trọng và nguy cơ còn tăng; phạm vi mất thực và phục hồi là nội dung cần xác minh.

**Ứng cứu:** Dừng job an toàn, bảo toàn chứng cứ, kiểm tra backup/log trong môi trường cô lập, lập danh sách ID và kế hoạch merge/replay có phê duyệt.

**Không nên làm:** Tuyên bố “đã phục hồi 100%” chỉ vì file backup tồn tại.

### Tình huống C — Số dư và chứng từ đều hiển thị nhưng số tiền sai

**Quan sát:** Tất cả record đọc được, API 200, nhưng đối soát xác nhận một số giao dịch lệch giá trị do chuyển đổi đơn vị tiền.

**Phân loại:** **Sai dữ liệu**; availability có thể vẫn bình thường, freshness cũng có thể bình thường.

**Ứng cứu:** Khoanh phạm vi phiên bản lỗi và transaction IDs, ngăn phát kết quả sai thêm, đối soát nguồn đúng, sửa có phê duyệt và kiểm tra downstream/đối tác.

**Không nên làm:** Chỉ restart service hoặc reindex rồi kết luận dữ liệu đúng.

### Tình huống D — Báo cáo bán hàng mới đến 10:00 vẫn hiển thị bản 09:20

**Quan sát:** Dữ liệu ở source cập nhật liên tục; dashboard trả trong 100 ms nhưng watermark consumer đứng ở 09:20. Freshness objective minh họa là 5 phút.

**Phân loại:** **Dữ liệu chậm/stale đã xác nhận** nếu dữ liệu kỳ vọng đã đến nguồn và vượt objective; chưa có chứng cứ nguồn bị mất.

**Ứng cứu:** Kiểm tra connector, partition lag, checkpoint, dead-letter queue; bắt kịp an toàn. Cảnh báo rõ người dùng về thời điểm dữ liệu.

**Không nên làm:** Coi latency API thấp là đã khôi phục, hoặc cho chạy lại toàn bộ stream thiếu idempotency.

### Tình huống E — Search index thiếu 12.000 sản phẩm, database vẫn đủ

**Quan sát:** Người dùng không tìm thấy sản phẩm bằng tìm kiếm, nhưng truy cập theo ID ở source vẫn đọc đúng; quá trình reindex trước đó bị dừng.

**Phân loại:** **Mất khả dụng logic của hành trình search** và có thể **projection chưa đầy đủ/stale**. **Không phải mất dữ liệu gốc** khi source vẫn đủ.

**Ứng cứu:** Xác nhận nguồn chuẩn, reindex theo snapshot có kiểm soát, đối chiếu ID và quyền hiển thị, kiểm tra search end-to-end.

**Không nên làm:** Restore cả product database chỉ để làm đầy search index.

### Tình huống F — CDC bắt kịp nhưng replay làm trạng thái quay ngược

**Quan sát:** Consumer lag về 0 sau replay, nhưng một số đơn từ `PAID` trở lại `CREATED` vì event cũ áp sau event mới.

**Phân loại:** Ban đầu **dữ liệu chậm**, sau phục hồi xuất hiện **sai dữ liệu**. “Lag=0” không chứng minh dữ liệu đúng.

**Ứng cứu:** Ngừng ghi trạng thái sai nếu an toàn, kiểm tra ordering/version, idempotency, reprocess tập sai theo nghiệp vụ và đối soát.

**Không nên làm:** Báo resolved ngay khi queue rỗng.

### Tình huống G — Một record hiển thị sang tenant khác

**Quan sát:** Người dùng tenant A mở được tài liệu của tenant B. Tài liệu tồn tại và trả HTTP 200, có vẻ mới.

**Phân loại:** **Sai dữ liệu hoặc sai phân quyền trong kết quả truy cập** và **nguy cơ lộ thông tin**; không xem đây là availability thành công. Cần điều tra đường đọc sai quyền theo security process.

**Ứng cứu:** Thu hẹp/đóng đường truy cập sai theo runbook, giữ audit, xác minh phạm vi và thời gian, phối hợp security/privacy và truyền thông có phê duyệt.

**Không nên làm:** Khẳng định “đã có truy cập trái phép từ bên ngoài” chỉ vì audit thiếu, hoặc hạ severity do chỉ một bản ghi.

## 13. Truyền thông theo từng loại sự cố, tránh khẳng định quá mức

### 13.1. Cách nói đúng tình trạng

| Chưa đủ căn cứ | Diễn đạt có thể kiểm chứng |
|---|---|
| “Dữ liệu đã bị mất” khi DB timeout | “Dịch vụ đọc dữ liệu đang không khả dụng; đang xác minh tính toàn vẹn và khả năng khôi phục của dữ liệu” |
| “Tất cả đơn hàng bị xóa” khi search thiếu kết quả | “Một phần dữ liệu không xuất hiện trong chỉ mục tìm kiếm; dữ liệu nguồn đang được đối chiếu” |
| “Dữ liệu đúng vì API thành công” | “API phục vụ bình thường; đang kiểm tra tính đúng đắn của kết quả nghiệp vụ” |
| “Hệ thống theo thời gian thực đã hồi phục” khi cache còn cũ | “Luồng cập nhật đã tiếp tục; dữ liệu hiển thị vẫn trễ so với yêu cầu và đang bắt kịp” |
| “Có backup nên không thiệt hại” | “Đã xác định được nguồn khôi phục ứng viên, đang thử restore và đo khoảng dữ liệu có thể mất” |
| “Không ai truy cập tài liệu” khi audit có khoảng thiếu | “Đã đóng đường truy cập không phù hợp; phạm vi truy cập trong khoảng log thiếu đang được điều tra” |

### 13.2. Mẫu cập nhật nội bộ

> **14:28 ICT — Incident dữ liệu đơn hàng đang điều tra**
>
> **Đã xác nhận:** API đọc đơn hoạt động trở lại sau failover. Trong cửa sổ 14:10–14:22, 680 order IDs đã commit tại nguồn chưa xuất hiện trong search projection; consumer progress chậm hơn cam kết độ mới.
>
> **Phân loại hiện tại:** Mất khả dụng của hành trình tìm kiếm/tra cứu theo index và dữ liệu chậm. Chưa có bằng chứng mất bản ghi trong nguồn chuẩn; trạng thái correctness của các giao dịch pending còn đang đối soát.
>
> **Hành động:** Data owner kiểm tra nguồn và đối soát IDs; Technical Lead sửa connector và reindex có kiểm soát; Impact Lead đo tenant bị ảnh hưởng; IC giữ phân cấp theo chính sách.
>
> **Điều chưa biết:** Có event sai hoặc bị bỏ qua sau checkpoint không; hiệu quả reindex ở toàn bộ partition.
>
> **Cập nhật tiếp:** Sau khi kiểm tra completeness và freshness theo các nhóm bị tác động.

Khi cung cấp thông tin cho khách hàng, ưu tiên **họ đang gặp vấn đề gì, dữ liệu từ thời điểm nào, có nên trì hoãn thao tác hay không nếu đã được nghiệp vụ phê duyệt, và lần cập nhật tiếp theo**. Không nêu loại dữ liệu nhạy cảm, ID thô hoặc chi tiết bảo mật chưa được phép công bố.

### 13.3. Khi nào phải cập nhật severity?

- Xác nhận mất dữ liệu nguồn hoặc không thể khôi phục trong mục tiêu RPO quan trọng.
- Xác nhận sai kết quả tài chính/định danh/ủy quyền hoặc hậu quả lan rộng.
- Phát hiện dữ liệu cũ làm một hành trình thiết yếu không hoàn tất đúng hạn.
- Biện pháp giảm thiểu tạo tác động phụ: replay sai, failover làm mất phiên ghi, fallback trả dữ liệu sai.
- Bằng chứng mới chứng minh phạm vi nhỏ hơn, phục hồi đã kiểm chứng và hậu quả tồn dư được xử lý theo policy.

IC cần ghi **mức cũ/mới hoặc quyết định giữ nguyên**, bằng chứng, người phê duyệt, mức đỉnh và các vai trò phải được huy động thêm. Đừng hạ mức chỉ vì API/queue xanh khi bản chất hậu quả là correctness hoặc loss.

## 14. Hồ sơ incident và checklist xác minh khôi phục

### 14.1. YAML ghi nhận bốn chiều tác động

Ví dụ minh họa sau là **hồ sơ học tập**, không phải schema production hay khai báo severity bắt buộc:

```yaml
incident_id: INC-DATA-CLASSIFICATION-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: investigating
severity:
  current: "Theo policy của tổ chức"
  provisional: true
  confidence: medium

scope:
  source_dataset: orders
  system_of_record: transaction-db
  affected_read_model: orders-search
  affected_tenants: "Đang xác minh"
  window: "14:10-14:28 ICT"

impact_dimensions:
  availability:
    status: confirmed
    evidence: "Search theo order_id thất bại với tập đã cam kết"
  data_loss:
    status: unknown
    evidence: "Source còn một số ID, chưa đối soát toàn bộ"
  correctness:
    status: unknown
    evidence: "Giao dịch pending chưa được đối soát"
  freshness:
    status: confirmed
    evidence: "Read model chậm hơn freshness objective"
  exposure:
    status: not_indicated
    evidence: "Chưa có tín hiệu truy cập ngoài quyền trong phạm vi đã kiểm tra"

response:
  immediate_action: "Bảo toàn chứng cứ, sửa pipeline có kiểm soát"
  data_owner: "data-oncall"
  technical_lead: "service-oncall"
  decision_owner: "incident-commander"
  next_review: "Sau khi đối chiếu source IDs và consumer progress"

recovery_evidence_required:
  - "User journey có thể đọc đúng order"
  - "Source và projection khớp tập ID hợp lệ"
  - "Các invariant nghiệp vụ được xác minh"
  - "Freshness đáp ứng objective theo partition"
  - "Đã xử lý hoặc bàn giao hậu quả tồn dư có owner"
```

Các giá trị `unknown` là có chủ đích: không ép mọi trường thành PASS/FAIL khi thiếu nguồn đo. Trong hồ sơ thật, cần timestamps tuyệt đối có timezone, query/trace reference, phương pháp lấy mẫu và quyền truy cập chứng cứ.

### 14.2. Cổng xác minh theo bốn chiều

| Cổng | Điều kiện thành công cần chứng minh | Không được lấy thay thế |
|---|---|---|
| **Availability** | Hành trình đọc/ghi của nhóm bị lỗi hoạt động đúng hạn | Pod `Ready`, HTTP 200 đơn lẻ |
| **Completeness/durability** | Dữ liệu cam kết phải tồn tại đã được đối chiếu/khôi phục; đo được khoảng thiếu và RPO thực | “Có backup”, COUNT hàng bằng nhau |
| **Correctness** | Bất biến, trạng thái, quan hệ và quyền truy cập đúng trên phạm vi đã xác định | Không còn request lỗi |
| **Freshness** | Dữ liệu người dùng nhìn thấy đạt freshness objective, backlog/partition bắt kịp | Consumer đang chạy, một event mới |
| **Stability và hậu quả tồn dư** | Không phát sinh lỗi mới, remediation được duyệt, có owner cho việc chưa xong | Chỉ thấy dashboard xanh vài phút |
| **Phê duyệt và truyền thông** | IC/chủ dữ liệu xác nhận đúng vai trò, cập nhật rõ phần còn chưa biết và mốc xử lý | Ticket chuyển trạng thái tự động |

Một sự cố có thể được khống chế khi job xóa đã dừng, nhưng **chưa khôi phục** nếu dữ liệu thiếu chưa tìm thấy. Một pipeline có thể đã bắt kịp nhưng **chưa resolved** nếu state sai sau replay. Việc đóng incident và chuyển remediation dài hạn phải được quyết định theo runbook, có owner và tiêu chí nghiệm thu; không được che hậu quả dữ liệu tồn dư.

## 15. Postmortem không đổ lỗi, diễn tập và cải tiến

### 15.1. Câu hỏi cần đưa vào hậu kiểm

- Tại sao dashboard chỉ có `5xx` mà không theo dõi **completeness, correctness, freshness** ở cấp nghiệp vụ?
- Hệ thống có biết đâu là **nguồn chuẩn** và ACK có nghĩa commit/durability ở mức nào không?
- Vì sao thiếu **transaction ID, event ID, tenant ID hoặc correlation ID** để đối soát?
- Có phải nhóm trực hiểu “search không thấy” là “database mất”, làm restore quá sớm?
- Backup có được **thử restore định kỳ**, đo RPO/RTO thực thay vì chỉ kiểm tra có file?
- Các **invariants** nào thiếu khiến dữ liệu sai lan qua CDC/replay mà không bị phát hiện?
- Freshness SLO có được xác định theo nhu cầu consumer hay chỉ dùng lag trung bình?
- Hệ thống có theo dõi **telemetry freshness và coverage** để tránh nhầm thiếu số liệu với an toàn?
- Quy trình sửa có giữ chứng cứ, kiểm soát quyền, idempotency, thứ tự sự kiện và ảnh hưởng downstream không?
- Tiêu chí `resolved` có yêu cầu kiểm chứng từng chiều và khách hàng chịu tác động mạnh nhất không?

Mục tiêu hậu kiểm là xác định **điều kiện kỹ thuật và tổ chức** khiến sự cố phát sinh hoặc không được nhận biết sớm. Chuyển kết quả thành việc có **owner, hạn và tiêu chí nghiệm thu**, không quy lỗi cho cá nhân bằng thông tin chỉ biết sau incident.

### 15.2. Bốn bài diễn tập ngắn

**Bài tập A — Không đọc được nhưng dữ liệu còn.** Primary DB timeout, replica có snapshot, nhưng replication lag chưa rõ. Nhóm phải chọn cách khôi phục read path mà không kết luận mất dữ liệu hoặc failover thiếu kiểm tra RPO.

**Bài tập B — Nguồn và projection lệch.** Một đơn tồn tại ở source nhưng không có ở search index. Nhóm phân biệt projection thiếu/stale với loss của source và đề xuất phép kiểm tra đủ chứng cứ.

**Bài tập C — Lag bằng 0 nhưng tổng tiền sai.** Sau replay, consumer báo bắt kịp nhưng reconciliation phát hiện giá trị nhân đôi. Nhóm phải giữ correctness incident mở và lập kế hoạch bù trừ an toàn.

**Bài tập D — Báo cáo chính xác nhưng quá muộn.** Dashboard nhận đủ dữ liệu sau hạn khóa sổ; các giá trị khớp nhưng quyết định nghiệp vụ đã bị ảnh hưởng. Nhóm đánh giá freshness theo deadline, truyền thông hậu quả và cách theo dõi tránh tái diễn.

Mỗi nhóm cần trình bày **bốn nhãn hậu quả, bằng chứng đủ/thiếu, quyết định khống chế, thẩm quyền, thông điệp cho người dùng và điều kiện xác minh khôi phục**. Chấm theo chất lượng lý do và tính an toàn của phương pháp, không theo việc đoán đúng một mã SEV.

## 16. Checklist phân loại nhanh cho người trực và IC

- [ ] Đã xác định **hành trình người dùng, dataset, nguồn chuẩn và cửa sổ sự cố**.
- [ ] Đã kiểm tra **đọc/ghi khả dụng** theo nhóm bị ảnh hưởng; không suy mất dữ liệu từ timeout.
- [ ] Đã xác minh **nghĩa vụ phải có record** bằng ACK/commit semantics trước khi tuyên bố mất.
- [ ] Đã phân biệt **source, replica, cache, search index, analytics projection và bản xuất**.
- [ ] Có **tập khóa ID, tenant/partition và mẫu số** để đo thiếu/trùng/lệch, không dựa riêng COUNT hàng.
- [ ] Đã kiểm tra **bất biến nghiệp vụ**, trạng thái, quyền truy cập, idempotency và đơn vị giá trị.
- [ ] Đã định nghĩa **freshness objective**, event/commit/visible time và khoảng cập nhật hợp lệ.
- [ ] Đã kiểm tra **watermark, backlog, DLQ, checkpoint và telemetry freshness** của pipeline.
- [ ] Đã ghi rõ từng chiều **confirmed, suspected, unknown**, không đổi unknown thành 0.
- [ ] Có đánh giá hậu quả **mất khả dụng, loss, corruption, stale** và nhánh bảo mật nếu cần.
- [ ] Đã giao **IC, Technical Lead, data owner, impact lead và comms** theo phạm vi thực.
- [ ] Hành động khống chế **ngăn hại tiếp diễn**, giữ chứng cứ và không tự restore/replay/sửa dữ liệu thiếu phê duyệt.
- [ ] Kế hoạch khôi phục có **bản ứng viên, đối soát ID, tính đúng đắn, thứ tự và idempotency**.
- [ ] Xác minh phục hồi đo **trải nghiệm người dùng, dữ liệu đủ/đúng/mới và hậu quả tồn dư**.
- [ ] Truyền thông phân biệt **điều đã xác nhận, rủi ro và điều chưa biết**, có mốc cập nhật.
- [ ] Sau sự cố có **postmortem không đổ lỗi**, cải tiến data contract, SLI, runbook và diễn tập.

**Ghi nhớ:** Hãy hỏi bốn câu độc lập: **“Có truy cập được không? Có còn đầy đủ không? Có đúng không? Có đủ mới không?”**. Chỉ khi trả lời bằng chứng cho từng câu, đội ứng cứu mới lựa chọn được biện pháp khôi phục đúng, tránh tạo lỗi dữ liệu thứ hai và tuyên bố dịch vụ thật sự đã phục hồi khi người dùng có thể dựa vào kết quả của hệ thống.
