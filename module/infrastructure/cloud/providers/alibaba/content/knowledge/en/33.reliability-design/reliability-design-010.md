# Đánh đổi consistency, availability, latency và chi phí

> **Chương:** Thiết kế độ tin cậy  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Xây dựng và vận hành ứng dụng Alibaba Cloud với VPC, ECS/ACK, ALB, OSS, RDS/PolarDB, Tair, dịch vụ hàng đợi, quan sát hệ thống và kiểm soát chi phí.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **consistency (nhất quán dữ liệu)**, **availability (khả dụng)**, **latency (độ trễ)** và **cost (chi phí)** trong thiết kế hệ thống phân tán.
2. Giải thích đúng phạm vi của **CAP theorem**, biết vì sao khẩu hiệu “chọn hai trong ba” dễ gây hiểu lầm; sử dụng **PACELC** như một cách phân tích bổ sung.
3. Mô tả **strong/linearizable consistency**, **session/read-your-writes**, **bounded staleness**, **eventual consistency**, tính nhất quán trong giao dịch và **replication lag**.
4. Chọn chiến lược nhất quán khác nhau cho **thanh toán, tồn kho, đơn hàng, giỏ hàng, catalogue, gợi ý và phân tích**.
5. Đánh giá tác động tới p95/p99 latency, tỷ lệ thành công, khả năng phục vụ khi mất mạng/replica chậm, yêu cầu RPO/RTO và tổng chi phí.
6. Liên hệ với **ApsaraDB RDS read/write splitting**, **PolarDB consistency levels/GDN**, **OSS strong consistency và CRR**, **Tablestore**, **Tair** và **Simple Message Queue** của Alibaba Cloud.
7. Thiết kế kiểm thử và đo đạc có kiểm soát nhằm xác minh độ tươi dữ liệu, tính đúng đắn nghiệp vụ, khả năng chịu lỗi và ngân sách.
8. Viết **Architecture Decision Record (ADR)** giải thích sự đánh đổi, giới hạn, hướng hồi phục và tín hiệu theo dõi.

**Tình huống xuyên suốt:** Một cửa hàng trực tuyến chạy Spring Boot trên ECS hoặc ACK, phía trước là ALB. Đơn hàng và tồn kho trong ApsaraDB RDS MySQL hoặc PolarDB; ảnh trên OSS; dữ liệu danh mục có thể cache bằng Tair; sự kiện xử lý bất đồng bộ qua Simple Message Queue (SMQ, tên cũ MNS). Khách mua hàng tại một khu vực, hệ thống có thể mở rộng sang khu vực khác. Câu hỏi là: **ở đâu phải tuyệt đối đúng ngay, ở đâu có thể chấp nhận chậm vài giây, và khả năng chịu lỗi có đáng phần chi phí tăng thêm hay không?**

## 2. Bốn thuộc tính thiết kế phải đánh giá cùng nhau

| Thuộc tính | Câu hỏi trọng tâm | Ví dụ khi xử lý đơn hàng |
| --- | --- | --- |
| **Consistency** | Những người đọc khác nhau thấy dữ liệu có phù hợp hợp đồng nhất quán không? | Đã trừ tồn kho thì lượt mua tiếp theo có thấy số lượng mới không? |
| **Availability** | Một yêu cầu hợp lệ có được hệ thống phản hồi có ý nghĩa trong điều kiện lỗi đã xác định không? | Khi read replica hỏng, khách còn đặt được hàng không? |
| **Latency** | Người dùng đợi bao lâu, nhất là tail latency p95/p99? | Từ lúc bấm “Đặt hàng” đến khi thấy xác nhận mất bao lâu? |
| **Cost** | Năng lực tính toán, lưu trữ, mạng, HA/replication, vận hành và rủi ro nghiệp vụ tốn bao nhiêu? | Thêm read replica có đáng giảm latency nhưng tăng chi phí không? |

Bốn thuộc tính liên quan chặt chẽ nhưng **không đồng nghĩa**. Một dịch vụ có tỷ lệ HTTP 200 rất cao vẫn có thể sai nghiệp vụ do trả dữ liệu cũ. Một hệ thống bảo đảm dữ liệu mới nhất có thể tăng thời gian chờ hoặc trả lỗi khi không xác định được trạng thái. Một kiến trúc nhiều replica vẫn có thể không chịu được một lỗi cấu hình chung.

**Định nghĩa quan trọng:** Từ “availability” trong **CAP** mang nghĩa lý thuyết: mỗi yêu cầu đến một node còn sống phải nhận được phản hồi, không phải chỉ số uptime/SLA 99,9% hay yêu cầu trả **đúng dữ liệu mới nhất**. Khi vận hành, cần định nghĩa thêm **tỷ lệ request thành công** và **chỉ số nghiệp vụ thành công**.

### 2.1. Không có một cấu hình “tốt nhất” cho mọi dữ liệu

- **Ghi thanh toán hai lần:** sai nghiêm trọng. Ưu tiên idempotency, đúng trạng thái và đối soát, ngay cả khi phải chờ.
- **Hiển thị giá/tồn kho tham khảo:** có thể hiển thị số cũ ngắn hạn nếu checkout kiểm tra lại.
- **Đọc đơn vừa tạo:** người dùng mong thấy đơn ngay; cần read-your-writes hoặc đọc primary.
- **Gợi ý sản phẩm:** dữ liệu chậm vài phút thường chấp nhận được nếu không vi phạm quyền riêng tư.
- **Dashboard phân tích:** có thể xử lý chậm hơn để giảm ảnh hưởng lên DB giao dịch.

Từ đó, **hợp đồng nhất quán nên được định nghĩa ở cấp nghiệp vụ và access path**, không gắn một nhãn “hệ thống này AP/CP” cho toàn bộ mọi thao tác.

## 3. CAP theorem: hiểu đúng thay vì “chọn hai trong ba”

**CAP** liên quan ba thuộc tính theo mô hình hệ thống phân tán:

- **C – Consistency:** tính nhất quán theo nghĩa **atomic/linearizable consistency** trong mô hình CAP: thao tác có thể được quan sát như diễn ra theo một thứ tự đơn nhất phù hợp với thời gian thực.
- **A – Availability:** các node không lỗi phải trả lời yêu cầu, không được chờ vô thời hạn.
- **P – Partition tolerance:** hệ thống tiếp tục hoạt động theo chính sách đã chọn khi mạng bị chia cắt, thông điệp giữa các nhóm node chậm hoặc mất.

Trong môi trường phân tán, **phân hoạch mạng có thể xảy ra**; khi nó xảy ra, một thiết kế không thể đồng thời giữ mọi read/write luôn linearizable và bảo đảm mọi node còn sống đều trả lời thành công. Hệ thống phải có chính sách cho yêu cầu trong phân hoạch.

~~~mermaid
flowchart LR
    C["Client nhóm A"] --> A["Replica A"]
    D["Client nhóm B"] --> B["Replica B"]
    A -.->|Liên kết bị chia cắt / timeout| B
    A --> E{"Yêu cầu ghi vào A?"}
    B --> F{"Yêu cầu ghi vào B?"}
    E --> G["Ưu tiên nhất quán: chặn/từ chối ghi thiếu quorum"]
    F --> H["Ưu tiên trả lời: có thể nhận ghi độc lập"]
    H --> I["Cần hòa giải xung đột khi kết nối phục hồi"]
~~~

Sơ đồ minh họa hai **chính sách thiết kế có thể có**, không mô tả một sản phẩm Alibaba Cloud cụ thể.

### 3.1. Tại sao “chọn hai trong ba” chưa đủ?

1. **Không có partition**, hệ thống có thể đạt cả nhất quán mạnh và khả dụng trong nhiều điều kiện, với giá độ trễ/chi phí nhất định.
2. **Có partition**, bài toán mới buộc đánh đổi giữa phản hồi ngay và không chấp nhận kết quả trái với thứ tự ghi toàn cục.
3. Một hệ thống có thể **chọn theo thao tác**: đọc dữ liệu cache với điều kiện cũ được, nhưng ghi đơn hàng cần giao dịch và có thể từ chối khi không bảo đảm.
4. CAP **không định lượng** timeout, latency, chi phí, dữ liệu cũ trong bao lâu hoặc số phút gián đoạn được phép.
5. “CP”/“AP” là mô tả hành vi trong một mô hình lỗi cụ thể, **không phải tem chứng nhận cố định** cho toàn bộ sản phẩm RDS, Tair hoặc OSS.

### 3.2. Hai tình huống phân hoạch minh họa

**Ưu tiên consistency cho trừ tồn kho:** Nếu node chưa xác nhận mình có quyền ghi duy nhất hoặc không liên lạc được với leader/quorum theo cơ chế hệ thống, nó **từ chối hoặc tạm dừng nhận ghi**. Khách có thể phải thử lại, nhưng giảm nguy cơ ghi hai giá trị không thể hòa giải.

**Ưu tiên availability cho lượt xem catalogue:** Một vùng có thể tiếp tục **trả bản catalogue đã cache**, dù cập nhật mới chưa đến. Khách vẫn xem được sản phẩm nhưng cần biết có khả năng thấy giá cũ; bước checkout vẫn phải xác nhận giá/tồn kho ở nguồn có thẩm quyền.

**Bài học:** Không dùng “AP cho checkout” nếu hậu quả là bán quá tồn hoặc thu tiền hai lần mà không có cơ chế đối soát và ràng buộc nghiệp vụ.

## 4. PACELC: cả lúc không bị partition vẫn có đánh đổi

**PACELC** bổ sung góc nhìn:

- **P:** Khi có **Partition**, hệ thống phải chọn chính sách ưu tiên **Availability hay Consistency**.
- **E:** **Else** (khi không có partition), thiết kế vẫn đánh đổi giữa **Latency** và **Consistency**.

Mô hình này hữu ích vì phần lớn thời gian hệ thống **không bị phân hoạch**, nhưng ứng dụng vẫn phải quyết định chờ một replica bắt kịp hay trả kết quả nhanh.

~~~text
Nếu có partition:
    ưu tiên trả lời ngay?  ↔  chỉ trả lời khi bảo đảm nhất quán?

Nếu mạng hoạt động bình thường:
    đọc gần người dùng, có thể cũ?  ↔  chờ dữ liệu bắt kịp, tăng latency?

Chi phí:
    thêm replica + network + observability
    hoặc chấp nhận độ trễ/gián đoạn/phần doanh thu mất đi
~~~

**Không gán nhãn PACELC cho Alibaba Cloud services nếu chưa xác định engine, edition, phiên bản và chế độ đọc/ghi.** Một RDS primary transaction có ngữ nghĩa khác proxy read-only endpoint; một OSS bucket có đặc tính khác bản sao CRR ở vùng khác.

## 5. Các mức consistency trong ứng dụng

### 5.1. Bảng khái niệm

| Mức/thuộc tính | Cam kết mong đợi | Ví dụ | Chi phí kỹ thuật có thể tăng |
| --- | --- | --- | --- |
| **Linearizability / strong read** | Sau khi ghi thành công, đọc tiếp theo phản ánh thứ tự real-time thích hợp | Đọc số dư/tồn kho authoritative | Giao tiếp node/leader hoặc chờ dữ liệu |
| **Transaction isolation** | Các transaction đồng thời tuân thủ mức isolation xác định | Trừ tồn và tạo order trong một DB | Lock, conflict, retry, throughput giảm |
| **Session consistency** | Trong phạm vi session được xác định, quan sát đủ các ghi trước của chính session | Khách cập nhật địa chỉ rồi đọc lại | Phải duy trì thông tin session/GTID |
| **Read-your-writes** | Người vừa ghi nhìn thấy ghi của mình | Trang “Đơn hàng vừa tạo” | Đọc primary, sticky routing hoặc chờ replica |
| **Monotonic reads** | Trong cùng phiên không thấy phiên bản cũ hơn sau khi đã thấy mới | Danh sách trạng thái giao hàng | Theo dõi version/đường định tuyến |
| **Bounded staleness** | Dữ liệu có thể cũ nhưng có giới hạn đo/định nghĩa | Bảng thống kê chậm tối đa N giây | Tracking lag, fallback khi vượt ngưỡng |
| **Eventual consistency** | Khi ngừng cập nhật và đồng bộ được khôi phục, các bản sao sẽ hội tụ | Cache/search index/replica liên vùng | Phải xử lý stale data, xung đột |
| **Causal consistency** | Giữ trật tự các thao tác có quan hệ nhân quả theo mô hình | Bình luận và phản hồi phải đi sau sự kiện nguồn | Theo dõi quan hệ nhân quả |

**Cẩn thận:** “Strong consistency” là thuật ngữ có thể mang nghĩa hơi khác giữa các sản phẩm và API. Khi cần tính đúng đắn tuyệt đối, đọc cam kết **cụ thể của endpoint, chế độ và kiểu thao tác** thay vì dựa vào tên marketing.

### 5.2. Transaction ACID không đồng nghĩa mọi read replica linearizable

RDS MySQL có transaction và isolation tại DB, nhưng **read-only instance nhận thay đổi qua replication**, có thể chậm hơn primary. Nếu truy cập read-only instance ngay sau khi commit trên primary, ứng dụng có thể đọc giá trị cũ.

Tương tự, **isolation level** chỉ là một khía cạnh của transaction; một transaction ở mức `READ COMMITTED` không tự bảo đảm chống mọi anomaly khi có nhiều transaction đồng thời. Với tồn kho hay tiền, phải thiết kế ràng buộc dữ liệu và thao tác nguyên tử thích hợp.

## 6. ApsaraDB RDS: read/write splitting và độ tươi dữ liệu

Một thiết kế phổ biến cho web Spring Boot:

~~~mermaid
flowchart LR
    U["Người dùng"] --> ALB["ALB"]
    ALB --> APP["ECS / ACK: shop-api"]
    APP --> W["Write & critical read"]
    W --> P["RDS primary"]
    APP --> R["Read-heavy queries"]
    R --> PX["RDS read/write splitting proxy"]
    PX --> RO1["Read-only replica 1"]
    PX --> RO2["Read-only replica 2"]
    P -. "Async / semi-async replication theo loại instance" .-> RO1
    P -. "Replication lag" .-> RO2
~~~

**Quan trọng:** **Standby/secondary của cấu hình HA** không đồng nghĩa **read-only instance** được tạo để mở rộng lượng đọc. RDS cung cấp read-only instance cho các engine/gói hỗ trợ; kiến trúc và cấu hình read/write splitting phụ thuộc engine/edition.

### 6.1. Cửa sổ stale read

Ví dụ thời gian giả định:

~~~text
t = 10:00:00.000  Client A ghi địa chỉ mới vào primary (COMMIT).
t = 10:00:00.020  Primary phản hồi thành công.
t = 10:00:00.040  Client A GET /profile, proxy chọn read replica.
t = 10:00:00.050  Replica chưa áp log, trả địa chỉ cũ.
t = 10:00:00.150  Replica bắt kịp, GET tiếp sẽ thấy dữ liệu mới.
~~~

Ở đây lỗi không nằm ở **“COMMIT chưa thành công”** mà ở **đường đọc không có cam kết read-your-writes**.

### 6.2. Các mức nhất quán của proxy MySQL

Tài liệu ApsaraDB RDS for MySQL mô tả ba mức cho **database proxy ở chế độ read/write splitting**:

| Mức trong tài liệu | Ý nghĩa khái quát | Đánh đổi |
| --- | --- | --- |
| **Eventual consistency** | Đọc có thể tới replica chưa bắt kịp | Thường giảm thời gian chờ, dùng replica tốt |
| **Session consistency** | Bảo đảm phiên đọc thấy những ghi của phiên theo cơ chế GTID/proxy hỗ trợ | Có thể phải đợi hoặc đổi hướng |
| **Global consistency** | Cung cấp yêu cầu dữ liệu mới hơn theo cam kết proxy cho phiên bản hỗ trợ | Có thể tăng chờ, tải lên primary và giảm throughput |

Tài liệu nhấn mạnh **eventual consistency là mặc định** trong chế độ này và các mức cao hơn cần xác nhận **phiên bản MySQL/proxy, tính năng và thời gian chờ**.

Đối với MySQL, tài liệu cũng hướng dẫn **đưa truy vấn cần dữ liệu mới nhất về primary** thông qua hint `/*FORCE_MASTER*/` trong trường hợp proxy tương thích. Đó là **tính năng theo sản phẩm/cấu hình**, không phải SQL chuẩn áp dụng mọi driver, engine hay proxy.

~~~sql
-- Minh họa cú pháp do tài liệu RDS MySQL hỗ trợ
-- trong ngữ cảnh read/write splitting proxy phù hợp:
SELECT order_status FROM orders WHERE order_id = 1001;

-- Khi cần đọc primary ngay sau ghi:
 /*FORCE_MASTER*/ SELECT order_status
 FROM orders
 WHERE order_id = 1001;
~~~

**Không mặc định nhúng hint này cho toàn bộ SELECT.** Điều đó có thể triệt tiêu lợi ích read replica, dồn tải lên primary và tăng chi phí/tắc nghẽn. Thay vào đó phân loại endpoint cần fresh read; kiểm chứng provider, driver và proxy version trên môi trường test.

### 6.3. Chỉ số cần theo dõi trên RDS

- **Replica replication latency:** số giây/phút chậm so với primary, theo phương pháp đo của dịch vụ.
- **Read vs write QPS**, tỷ lệ read bị route về primary.
- **p95/p99 query latency**, kết nối và transaction lock wait.
- **CPU, IOPS, storage, binlog backlog** của primary/read-only instance.
- **Stale-read rate do ứng dụng đo** trên marker/version thực, thay vì suy ra từ một mẫu `Seconds_Behind_Master`.
- **Error rate và timeout** khi replica mất khả dụng, proxy fallback hoặc thay đổi chế độ nhất quán.

Tài liệu RDS có chỉ số `Seconds_Behind_Master` cho MySQL read replica; chỉ số có độ phân giải và điều kiện đo, **không tự chứng minh mọi truy vấn đều stale chính xác N giây**.

## 7. PolarDB: chọn cấp độ consistency và GDN liên vùng

PolarDB for MySQL có chế độ read/write splitting và các mức **eventual, session, global consistency**, cùng một số chế độ tối ưu theo phiên bản. Tài liệu chính thức nêu **độ nhất quán càng chặt có thể khiến read đợi replica bắt kịp**, tăng latency hoặc chuyển thêm tải về primary.

### 7.1. Chọn theo đường truy cập

| Endpoint nghiệp vụ | Yêu cầu tối thiểu khuyến nghị | Đường đọc có thể cân nhắc |
| --- | --- | --- |
| GET thông tin catalogue | Chấp nhận stale ngắn | Read-only node/cache |
| GET đơn vừa tạo | Read-your-writes trong phiên hoặc strong read | Primary hoặc proxy session consistency phù hợp |
| GET tồn kho để xác nhận checkout | Authoritative read/transaction | Primary, kèm thao tác trừ tồn nguyên tử |
| GET lịch sử đơn nhiều tháng | Dữ liệu mới trễ ít có thể chấp nhận | Read-only node nếu policy cho phép |
| Dashboard tổng hợp | Stale nhiều phút có kiểm soát | Replica/analytics pipeline |

**Đừng gọi global consistency là “mọi request tuyến tính theo mọi vùng”** nếu tài liệu và cấu hình sản phẩm không cam kết như vậy. Cần hiểu phạm vi endpoint, replication và timeout cụ thể.

### 7.2. PolarDB Global Database Network (GDN)

GDN hỗ trợ **cluster primary** phục vụ ghi và **secondary clusters liên vùng** phục vụ đọc gần người dùng; chế độ phiên bản có thể khác về khả năng multi-write. Ở mô hình cơ bản, **đồng bộ vật lý xuyên vùng bất đồng bộ** nên đọc secondary có thể chưa thấy ghi mới nhất. Tài liệu đề cập replication lag thường rất thấp ở điều kiện bình thường, nhưng **không biến thành cam kết 0 giây cho mọi lỗi/tải**.

Ví dụ:

~~~mermaid
flowchart LR
    V["Shop API khu vực A"] --> P["PolarDB primary: ghi & đọc chính xác"]
    P -. "Async replication liên vùng" .-> R["PolarDB secondary khu vực B"]
    S["Shop API khu vực B"] --> R
    S --> W["Ghi yêu cầu"]
    W --> P
    R --> X["Đọc gần người dùng, có thể chậm dữ liệu"]
~~~

**Điểm đánh đổi:**
- Đọc ở B có thể nhanh hơn do gần người dùng, nhưng thấy dữ liệu chưa cập nhật.
- Ghi từ B về primary ở A phải chịu RTT liên vùng, nhất là khi có transaction nhiều lượt.
- Thêm secondary cluster tăng chi phí compute, storage, replication và giám sát.
- Chuyển vai trò/failover không phải thao tác tức thì, có thể gián đoạn kết nối; cần thử reconnect/idempotency.
- Dữ liệu sao chép xuyên vùng cần kiểm tra **region availability, data residency, bảo mật và phí**.

Không tự thiết kế **dual-write vào hai primary độc lập** chỉ để giảm latency mà thiếu mô hình ownership, conflict resolution và cơ chế tránh ghi trùng; xung đột tồn kho/đơn hàng có thể khó hòa giải.

## 8. OSS: strong consistency tại bucket khác eventual replication liên vùng

Đây là điểm dễ nhầm khi thiết kế độ tin cậy.

### 8.1. Thao tác object trong OSS

Tài liệu OSS mô tả **atomicity và strong consistency** cho object operations trên OSS: sau khi `PUT Object` thành công, đọc tiếp có thể lấy object đã ghi; thao tác không trả về object upload một phần. Sau khi xóa thành công, trạng thái đọc phù hợp chính sách versioning/endpoint và operation.

Điều này **không có nghĩa** mọi bản sao hoặc cache ở toàn thế giới đều cập nhật ngay.

### 8.2. Cross-Region Replication (CRR)

OSS CRR **bất đồng bộ** giữa hai bucket ở region khác nhau. Tài liệu CRR mô tả **eventual consistency giữa source và destination buckets theo mặc định**.

~~~text
Region A / source bucket:
  PUT invoice/1001.pdf thành công.
  GET ngay tại source → có bản mới theo OSS consistency contract.

Region B / CRR destination:
  GET ngay sau PUT tại A → có thể chưa thấy invoice/1001.pdf.
  Khi replication áp dụng xong → destination hội tụ.
~~~

Những hệ quả vận hành:

- Nếu application vừa upload file rồi cần lập tức tải ở region B, **không giả định CRR đã hoàn thành**; kiểm tra trạng thái replication hoặc đọc từ nguồn trong cửa sổ chờ.
- **Object metadata / ACL / versioning và delete marker** có các quy tắc đồng bộ cụ thể; đọc lại tài liệu tính năng đang bật.
- Đừng trực tiếp ghi cùng một object key vào **destination** trong khi CRR đang đồng bộ nếu không có chiến lược xung đột; có thể phá giả định eventual convergence.
- **RTC (Replication Time Control)** là tính năng có điều kiện vùng/tier và phí, không phải đồng bộ bằng 0; không suy ra toàn bộ object chắc chắn tới đích ngay.
- CRR tạo thêm **request, cross-region transfer và storage charges**; region đích có thể chịu quy định dữ liệu khác.

### 8.3. CDN và cache là lớp consistency khác

OSS source có thể nhất quán mạnh nhưng **CDN edge** vẫn đang giữ bản cache cũ theo TTL. Vì thế:

- **Versioned asset URL** như `/assets/app.abcd1234.js` phù hợp nội dung tĩnh ít sửa, giảm phụ thuộc purge.
- Với nội dung thay đổi cùng đường dẫn, thiết kế TTL/Cache-Control/invalidation và quan sát hit/miss.
- Nếu nội dung có chính sách quyền, phải xác minh cache key, token và khả năng lộ dữ liệu; không cache response chứa dữ liệu riêng tư vào nơi public.
- Đối với giao dịch/giá/tồn kho, đừng chỉ dựa vào cache để cam kết kết quả cuối cùng.

**Kết luận:** Nhất quán của **source object store**, **CRR destination** và **CDN edge** là ba phạm vi khác nhau.

## 9. Tablestore, Tair và tìm kiếm: không đồng nhất mọi đường đọc

### 9.1. Tablestore SQL/query engine

Trong một số cấu hình SQL mapping table của Tablestore, tài liệu nêu thuộc tính `consistency` có giá trị `strong` hoặc `eventual`; mặc định **eventual**. Chế độ strong có thể khiến engine **không chọn search index**, vì search index có ngữ nghĩa eventual consistency.

Điều này minh họa rằng **chọn nhất quán mạnh có thể hạn chế đường thực thi truy vấn và thay đổi latency/chi phí**. Không suy ra tất cả API/query của Tablestore dùng cùng mode; cần phân biệt **Primary Key operations, Search Index, SQL mapping và phiên bản API**.

~~~sql
-- Ví dụ cú pháp SQL mapping được tài liệu Tablestore mô tả,
-- KHÔNG phải lệnh chung có thể chạy trên RDS MySQL:
CREATE TABLE exampletable2 (
  id BIGINT(20),
  colvalue VARCHAR(1024),
  content MEDIUMTEXT,
  PRIMARY KEY(id, colvalue)
) ENGINE_ATTRIBUTE='{"consistency": "strong"}';
~~~

Chỉ áp dụng sau khi kiểm tra **schema, primary key thứ tự/kiểu**, engine và cú pháp thực tế trên môi trường được cấp quyền. Không dùng snippet này để thay SQL migration của RDS.

### 9.2. Tair (Redis OSS-compatible)

Tair/Redis thường được dùng làm cache/session/rate-limit hoặc dữ liệu key-value nóng. Theo tài liệu Alibaba Cloud:

- Một số loại Tair dùng **asynchronous master–replica replication mặc định**, nên replica có thể chưa có ghi mới nhất.
- Một số edition/instance hỗ trợ **semi-synchronous replication** để nâng bảo vệ khi switchover, đổi lại ghi có thể chờ replica xác nhận.
- Trong các tình huống replica không sẵn hoặc RTT vượt ngưỡng, cơ chế có thể **degrade sang async**; cam kết RPO trong semi-sync không giữ nguyên ở chế độ degraded.

**Không xem cache là nguồn duy nhất cho số dư hoặc tồn kho authoritative.** Dữ liệu cache có thể hết hạn, bị evict, mất khi failover hoặc cũ hơn DB. Nếu cần thao tác nguyên tử trong Redis/Tair, phải hiểu giới hạn và cách đồng bộ về DB nguồn.

### 9.3. Elasticsearch/search index/analytics

Các chỉ mục tìm kiếm và pipeline phân tích thường được cập nhật **sau giao dịch nguồn**. Ngay sau khi đơn được tạo, dashboard hoặc search index có thể chưa thấy đơn đó; đây có thể là hành vi có thiết kế.

Cần ghi rõ **chỉ số độ tươi**, ví dụ “95% sự kiện phản ánh trong index trong 5 giây” — mục tiêu này do đội phát triển chọn và kiểm thử, không phải SLA mặc định Alibaba Cloud.

## 10. Simple Message Queue: availability qua bất đồng bộ và giá của tính nhất quán

Một cách giảm latency trên HTTP path là không đợi mọi bước phụ:

~~~mermaid
flowchart LR
    C["Client POST /orders"] --> APP["Spring Boot API"]
    APP --> DB["RDS: ghi order + outbox"]
    DB --> PUB["Publisher"]
    PUB --> Q["SMQ queue"]
    Q --> W["Worker: email / search index / báo cáo"]
    W --> R["Downstream state"]
    APP --> ACK["202 Accepted hoặc 201 Created theo hợp đồng"]
~~~

**Quan trọng:** Nếu trả `201 Created`, phải xác định **đơn đã được tạo bền vững ở đâu**. Nếu chỉ ghi một message rồi trả thành công, chưa chắc giao dịch business ở DB đã hoàn tất. `202 Accepted` có nghĩa công việc đã được tiếp nhận để xử lý, không cam kết xử lý xong ngay.

### 10.1. At-least-once và idempotency

Alibaba Cloud Simple Message Queue (formerly MNS) mô tả ngữ nghĩa **at-least-once delivery**: cùng thông điệp có thể được giao lại khi worker xử lý chậm, mất kết nối trước khi xóa message, hoặc broker/consumer khởi động lại.

Vì vậy consumer phải **idempotent**:

1. Chọn **business idempotency key**: chẳng hạn `orderId + "capture-payment"`, không chỉ broker message ID.
2. Ghi nhận processing status bằng ràng buộc **UNIQUE** hoặc cơ chế atomic check-and-insert trong nơi lưu bền vững.
3. Chỉ tạo side effect sau khi đảm bảo không xử lý lặp, hoặc phối hợp provider payment qua idempotency token.
4. Nếu hoàn tất nhưng chưa ack message, lần giao lại phải nhận diện đã xử lý.
5. Có retry với backoff, **dead-letter policy** khi có thể và đường xử lý nghiệp vụ cho thông điệp lỗi.

**“At-least-once” không phải “exactly once business effect”.** Điều sau chỉ đạt được khi thiết kế xử lý trùng, ràng buộc dữ liệu và tích hợp idempotent đúng cách.

### 10.2. Transactional outbox giảm khoảng mất sự kiện

Một vấn đề nguy hiểm:

~~~text
Ứng dụng commit order vào RDS → gọi gửi message đến SMQ
           ↑
       Ứng dụng crash tại đây
    Kết quả: order đã có nhưng event không được gửi.
~~~

Một giải pháp là **transactional outbox**:

- Trong **cùng transaction DB**, ghi `orders` và `outbox_events`.
- Worker/publisher độc lập đọc các event chưa phát, gửi tới queue, đánh dấu tình trạng phát.
- Khi bị lặp sau retry, consumer vẫn idempotent.
- Đo **queue age, outbox lag, retry count và dead-letter count**.

Outbox **không tự biến một workflow nhiều dịch vụ thành transaction ACID duy nhất**; nó giúp giảm khoảng mất thông điệp giữa DB và publish. Cần xử lý tính trùng, ordering và lỗi lâu dài.

## 11. Thiết kế checkout: correctness trước, tối ưu latency có kiểm soát

### 11.1. Phân loại hành vi theo mức nhất quán

| Thao tác | Hợp đồng dữ liệu | Đề xuất |
| --- | --- | --- |
| Xem catalogue và ảnh | Có thể chậm cập nhật vài giây | Cache/Tair/OSS/CDN, TTL có chủ đích |
| Hiển thị tồn kho tham khảo | Được phép trễ có gắn nhãn nếu business chấp nhận | Cache/read-only để hiển thị, xác nhận lại lúc đặt |
| Giữ chỗ/trừ tồn kho | Không được vượt số lượng bán được | Transaction/ràng buộc tại DB nguồn |
| Tạo đơn có mã duy nhất | Không tạo trùng khi client retry | UNIQUE key + idempotency |
| Ghi trạng thái thanh toán | Phải không ghi nhận hai lần và có reconciliation | DB transaction + provider idempotency + state machine |
| Xem đơn vừa tạo | Read-your-writes hoặc kết quả tạo trả trực tiếp | Primary read hoặc session consistency |
| Email xác nhận | Chậm vài giây/phút thường chấp nhận | Queue/outbox/retry idempotent |
| Thống kê doanh thu | Có thể trễ theo SLA analytics | Async pipeline |

### 11.2. Trừ tồn kho theo giao dịch nguyên tử

Giả sử bảng `inventory(sku, available)` trên **RDS MySQL**. Cách an toàn hơn “đọc số lượng rồi ghi số mới” là cập nhật có điều kiện:

~~~sql
-- Pseudocode SQL cho một transaction business, chưa gồm toàn bộ schema.
START TRANSACTION;

UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-1001'
  AND available >= 1;

-- Kiểm tra affected_rows == 1 trong application.
-- Nếu 0, ROLLBACK và phản hồi hết hàng.

INSERT INTO orders(order_id, idempotency_key, sku, status)
VALUES ('ORDER-1001', 'checkout-key-xyz', 'SKU-1001', 'PENDING_PAYMENT');

COMMIT;
~~~

**Điều kiện áp dụng:** Bảng phải có khóa đúng, `idempotency_key` có UNIQUE constraint phù hợp, và code phải bắt **duplicate key / transaction rollback / deadlock** theo quy tắc nghiệp vụ. Nếu `INSERT` thất bại, cần rollback transaction để không trừ tồn sai. Đừng cố áp dụng nguyên xi khi xử lý nhiều kho, reservations, timeout payment và transaction liên dịch vụ.

**Ví dụ tránh:**

~~~text
Client A đọc available=1.
Client B đọc available=1.
A ghi available=0 và tạo đơn.
B cũng ghi available=0 và tạo đơn.
→ Hai đơn cho một sản phẩm còn một chiếc.
~~~

Nâng số read replica hoặc cache không giải quyết **lost update/overselling**. Cần transaction, conditional update, version check hoặc invariant được thực thi ở nơi có thẩm quyền.

### 11.3. Read-your-writes ở trải nghiệm khách hàng

Sau khi `POST /orders` thành công, màn hình nên dùng:

- **Response chứa orderId và trạng thái đã commit**, hoặc
- **`GET /orders/{id}`** đọc primary / session consistency theo cơ chế hỗ trợ, hoặc
- Chờ replica bắt kịp với giới hạn thời gian và **fallback được xác định**.

Không nên đặt một `sleep(200ms)` cố định rồi tin chắc replica đã đồng bộ. Delay dao động theo transaction, network, áp lực I/O và thời điểm failover.

### 11.4. Thanh toán bên thứ ba và tính nhất quán nghiệp vụ

Một giao dịch DB local không thể tự rollback **thao tác đã hoàn tất tại gateway thanh toán**. Cần state machine và reconciliation:

~~~text
ORDER_CREATED
  → PAYMENT_PENDING
  → PAYMENT_CONFIRMED
  → STOCK_COMMITTED / FULFILLMENT_PENDING

Nếu payment timeout:
  → PAYMENT_UNKNOWN
  → tra soát trạng thái bằng API/provider event
  → cập nhật idempotent, không tự charge lại mù quáng
~~~

Có thể dùng **Saga/compensating actions** khi không có distributed transaction xuyên dịch vụ. Compensation không luôn là thao tác đảo ngược tức thì; ví dụ hoàn tiền là giao dịch nghiệp vụ riêng có chi phí/độ trễ và trạng thái cần giám sát.

## 12. Cache: giảm latency và chi phí DB nhưng tăng bề mặt stale data

### 12.1. Những mẫu phổ biến

| Mẫu | Đường ghi/đọc | Đánh đổi |
| --- | --- | --- |
| **Cache-aside** | App đọc cache; miss thì đọc DB rồi set cache | Dễ kiểm soát; invalidation và race khó |
| **Read-through** | Lớp cache tự tải khi miss | Giảm logic app nhưng phụ thuộc hỗ trợ |
| **Write-through** | Ghi qua cache và backing store theo cơ chế | Tăng write path latency, cần rõ commit semantics |
| **Write-behind** | Cache trả trước rồi ghi DB sau | Giảm write latency nhưng tăng nguy cơ mất/không nhất quán |
| **TTL cache** | Cho phép bản cũ đến thời hạn hoặc khi invalidated | Rẻ và đơn giản, stale window phải đo |
| **Versioned key** | Thêm version vào key hoặc URL | Dễ chuyển sang bản mới, cần dọn key cũ |

Ví dụ `catalogue:SKU-1001:v42` thay vì chỉ `catalogue:SKU-1001`. Tuy nhiên nếu version number được lấy từ nơi không nhất quán, versioned key cũng không giải quyết toàn bộ stale reads.

### 12.2. Hai tình huống rủi ro

**Cache stampede:** Một key nóng hết hạn; hàng ngàn request cùng miss, đồng loạt truy vấn RDS. Giải pháp có thể gồm jitter TTL, request coalescing, stale-while-revalidate cho dữ liệu được phép cũ, prewarm hoặc giới hạn concurrency.

**Cache invalidation race:** App cập nhật DB, xóa key cache; một reader đang tải giá trị cũ có thể set lại key sau khi invalidation. Cần kiểm tra thứ tự, version token, serialization/key policy hoặc giảm TTL theo rủi ro; không tuyên bố một lệnh DEL giải quyết mọi race.

### 12.3. Dùng Tair nhưng không bỏ kiểm tra ở authoritative DB

Nếu cache hiển thị tồn kho 5 nhưng DB còn 0, checkout vẫn phải **từ chối hoặc xử lý theo chính sách backorder** sau transaction check. Cache có thể phục vụ **khả dụng giao diện**, không là cơ chế duy nhất bảo đảm correctness.

## 13. Multi-AZ và multi-region: độ tin cậy khác nhau

### 13.1. Multi-AZ trong một region

- **ALB** có khả năng multi-zone theo điều kiện region, giúp giảm phụ thuộc một AZ.
- ECS/ACK application replicas nên phân tán giữa AZ khi kiến trúc hỗ trợ; cần đánh giá capacity, vSwitch, scheduler và storage affinity.
- RDS/PolarDB có các edition/HA mode theo vùng; phải kiểm tra **failover, endpoint và reconnect**.
- **HA không phải backup:** lỗi logic, xóa dữ liệu hoặc corruption có thể lan sang các bản sao.

Với nhiều AZ, chi phí có thể tăng ở instance/volume dự phòng, truyền dữ liệu cross-zone, ALB usage, egress và công vận hành. Giá phụ thuộc dịch vụ: không mặc định “mỗi AZ của ALB luôn thu thêm một mức phí cố định”; phải đối chiếu từng billing item.

### 13.2. Multi-region

~~~mermaid
flowchart LR
    U["Người dùng vùng A"] --> ALBA["ALB A"]
    V["Người dùng vùng B"] --> ALBB["ALB B"]
    ALBA --> APPA["App A"]
    ALBB --> APPB["App B"]
    APPA --> D1["DB primary A"]
    APPB --> D2["Read replica B"]
    D1 -. "Async" .-> D2
    APPB --> W["Write có thẩm quyền"]
    W --> D1
~~~

**Ưu điểm:** người dùng ở B đọc gần hơn, có đường phục hồi vùng, tăng khả năng xử lý sự cố region.

**Nhược điểm:** ghi từ B vẫn chịu RTT tới A; sự cố liên vùng có thể khiến chức năng ghi không sẵn; replica B có thể stale; DNS/traffic shifting, identity và dữ liệu cần kế hoạch hòa giải khi failover.

### 13.3. RPO/RTO khi failover

- **RPO:** mức mất dữ liệu tối đa tính từ mốc cuối được bảo vệ đến sự cố.
- **RTO:** thời gian tối đa để chức năng mục tiêu hoạt động trở lại.
- **Replication lag** là tín hiệu hữu ích nhưng **không đồng nhất với RPO thực đo** trong mọi kịch bản failover.
- Với đồng bộ async, một số commit đã được xác nhận ở primary **có thể chưa sang region B** khi region A lỗi. Cần business decision về recovery, reconciliation và thông báo người dùng.
- **Split brain**/hai bên cùng nhận ghi có thể làm phát sinh xung đột không thể tự động gộp. Cần cơ chế leader/fencing/ownership rõ.

Một sơ đồ hai region đẹp không chứng minh RTO/RPO: phải **diễn tập failover**, đo lại dữ liệu và nghiệp vụ.

## 14. Availability và degradations khi dependency gặp sự cố

Một hệ thống “luôn trả 200” nhưng ghi nhận thanh toán sai không phải khả dụng theo mục tiêu nghiệp vụ. Nên phân loại chức năng:

| Chức năng | Khi DB primary không thể xác nhận | Hành vi an toàn |
| --- | --- | --- |
| Checkout/trừ tồn | Không xác định được tính đúng | Tạm dừng ghi, trả trạng thái rõ ràng hoặc tiếp nhận pending nếu có cơ chế bền vững đã thiết kế |
| Xem catalogue | Cache còn hợp lệ theo policy | Trả dữ liệu cũ có giới hạn, gắn trạng thái nếu phù hợp |
| Xem đơn cũ | Replica sẵn nhưng có lag | Cho phép đọc có cảnh báo/giới hạn staleness theo policy |
| Gửi email | Queue unavailable | Retry qua outbox, không làm thất bại transaction đã commit nếu thiết kế cho phép |
| Gợi ý | Service phụ không sẵn | Fallback danh sách mặc định |
| Hệ thống hỗ trợ | Report warehouse chưa đồng bộ | Hiển thị last-updated timestamp |

### 14.1. Circuit breaker, timeout, retry và bulkhead

- **Timeout:** đặt thời gian chờ hữu hạn dựa vào latency budget; tổng timeout của các tầng phải hợp lý.
- **Retry:** chỉ retry thao tác an toàn hoặc có idempotency key; dùng exponential backoff+jitter và giới hạn số lần, tránh retry storm.
- **Circuit breaker:** khi dependency lỗi kéo dài, ngừng gọi tạm để tránh cạn thread/connection; chỉ fallback nơi có thể đảm bảo nghĩa vụ dữ liệu.
- **Bulkhead:** tách thread pool/quota của tính năng chính và phụ để lỗi gợi ý không làm sập checkout.
- **Load shedding:** từ chối có kiểm soát khi quá tải, ưu tiên giao dịch thiết yếu.

**Không retry mù một yêu cầu thanh toán đã timeout:** phía gateway có thể đã xử lý. Cần kiểm tra trạng thái theo khóa nghiệp vụ trước khi thử lại.

### 14.2. Degradation cần có “hợp đồng” rõ

Ví dụ response API catalogue trả:

~~~json
{
  "sku": "SKU-1001",
  "displayPrice": 125000,
  "updatedAt": "2026-11-29T02:45:00Z",
  "dataFreshness": "STALE_ALLOWED",
  "warning": "Price and stock are confirmed at checkout"
}
~~~

Đây là **định dạng JSON minh họa do ứng dụng định nghĩa**, không phải API mặc định Alibaba Cloud. Không tiết lộ metadata nội bộ hoặc thông tin nhạy cảm không cần thiết. Nếu giá cũ có thể gây tranh chấp, phải hiển thị và xử lý theo quy định kinh doanh/pháp lý.

## 15. Latency budget: tính từ trải nghiệm người dùng đến dependency

### 15.1. End-to-end latency không chỉ là DB latency

Một request có các giai đoạn:

~~~text
Client ↔ DNS/TLS/Network ↔ ALB ↔ App queue/CPU ↔ DB/cache/SMQ ↔ Response

P95 của từng thành phần KHÔNG đơn giản cộng lại thành P95 toàn request.
Cần đo phân bố end-to-end và tương quan traces.
~~~

Một mô hình phân bổ budget minh họa cho API `POST /orders`:

| Thành phần | Ngân sách giả định |
| --- | ---: |
| Client → ALB và chiều về (mạng) | 80 ms |
| ALB ↔ ứng dụng/queue | 30 ms |
| Xử lý business không gồm DB | 50 ms |
| RDS transaction | 140 ms |
| Dự phòng cho biến động | 100 ms |
| **Tổng budget thiết kế** | **400 ms** |

Các giá trị là **ngân sách mục tiêu minh họa**, không phải số đo hoặc SLA Alibaba Cloud. Chúng **không bảo đảm p95 = 400ms**; phải đo phân bố và tình huống tail.

### 15.2. Vì sao consistency mạnh có thể tốn latency?

Khi một read phải chờ replica theo kịp vị trí transaction/GTID hoặc khi write phải xác nhận từ nhiều node/region:

- Có thêm **round trip, chờ log replay, disk flush hoặc coordination**.
- Khi replica chậm, **tail latency** tăng; timeout/fallback có thể dồn tải primary.
- Khi mạng partition, hệ thống phải **tạm ngừng/timeout** một số thao tác để tránh kết quả sai.
- Thêm retry khi mạng chậm có thể khuếch đại tải và làm hệ thống tệ hơn.

Tuy nhiên, **consistency không phải lúc nào cũng làm chậm mọi request**: một read primary gần ứng dụng có thể nhanh và đúng hơn read replica bị chậm hoặc proxy routing phức tạp. Kết quả phụ thuộc topology và tải.

### 15.3. p50, p95, p99 và sai lầm của trung bình

| Chỉ số | Cách hiểu | Vì sao quan trọng |
| --- | --- | --- |
| p50 | 50% request có latency không vượt mốc này | Trải nghiệm thông thường |
| p95 | 95% request không vượt mốc | Hiệu quả trong tải cao |
| p99 | 99% request không vượt mốc | Tail latency, timeout và lỗi hiếm |
| Average | Giá trị trung bình | Có thể che giấu nhóm request chậm |
| Error rate | Tỷ lệ lỗi theo định nghĩa | Nhiều timeout không xuất hiện trong latency success |
| Timeout rate | Tỷ lệ quá hạn | Phản ánh chờ dependency và quy tắc retry |

**Đo cả request thành công và thất bại**: nếu bỏ mọi timeout khỏi mẫu latency, bảng điều khiển có thể báo “latency cải thiện” chỉ vì request chậm đã thất bại.

## 16. SLO, error budget và nhất quán nghiệp vụ

### 16.1. SLI/SLO tách nhiều chiều

- **Availability SLI:** request hợp lệ thành công / tổng request hợp lệ, với định nghĩa chi tiết loại trừ request không hợp lệ do client.
- **Latency SLI:** tỷ lệ request dưới ngưỡng latency target.
- **Freshness SLI:** tỷ lệ read đáp ứng ngưỡng dữ liệu mới nhất hoặc giới hạn staleness được phép.
- **Correctness SLI:** tỷ lệ transaction bảo toàn invariant (không bán quá tồn, không charge trùng).
- **Recovery SLI:** tỷ lệ bài kiểm thử failover/restore đạt RPO/RTO.

Một dịch vụ có **availability 99,99%** nhưng thường xuyên trả trạng thái đơn cũ sau thanh toán vẫn có thể **không đáp ứng SLO trải nghiệm**, do thiếu freshness/correctness indicators.

### 16.2. Error budget tính như thế nào?

Giả sử cửa sổ 30 ngày (43.200 phút) và SLO availability tính theo thời gian:

| SLO | Thời gian không đạt SLO tối đa theo phép tính đơn giản |
| --- | ---: |
| 99,9% | 43,2 phút/30 ngày |
| 99,95% | 21,6 phút/30 ngày |
| 99,99% | 4,32 phút/30 ngày |

Đây là **mô hình phần trăm thời gian**, không áp dụng trực tiếp cho mọi request-based SLO hoặc SLA nhà cung cấp. Một request-based SLO phải dùng số request hợp lệ theo cửa sổ. Khi error budget bị tiêu hao quá nhanh, nhóm có thể giảm tốc độ phát hành, ưu tiên sửa độ tin cậy hoặc siết các thay đổi rủi ro.

### 16.3. Budget cho sự “cũ” của dữ liệu

Ngoài error budget có thể định nghĩa:

~~~text
Catalogue:
  99% GET trả snapshot không cũ quá 30 giây.
Order details:
  99,99% GET ngay sau POST thành công thấy đơn mới tạo.
Stock reservation:
  100% thao tác commit phải giữ available >= 0 trong DB nguồn.
Analytics:
  95% sự kiện phản ánh trong 5 phút.
~~~

Đây là **mục tiêu do nhóm sản phẩm đề xuất**, không phải cam kết sẵn của RDS, PolarDB, OSS hay SMQ. Mục tiêu “100% correctness” phải đi kèm phương pháp kiểm thử ràng buộc và quy trình giải quyết sự cố; không suy ra hệ thống không bao giờ có bug.

## 17. Mô hình chi phí: đừng tối ưu riêng hóa đơn hạ tầng

### 17.1. Chi phí trực tiếp và gián tiếp

| Nhóm chi phí | Tác nhân | Ví dụ |
| --- | --- | --- |
| Compute | ECS/ACK nodes, PolarDB/RDS compute, gateway | Thêm read replica hoặc cluster liên vùng |
| Storage | DB/OSS snapshots, index, cache persistence | Nhiều bản dữ liệu hoặc backup |
| Network | Cross-zone, cross-region, EIP/egress, replication | GDN/CRR, ứng dụng đọc DB ở xa |
| Managed service | ALB, Tair, SMQ, monitoring | Hạ tầng tăng lớp |
| Operations | On-call, backup drill, conflict resolution | Phức tạp khi active-active/multi-write |
| Business loss | Mất đơn, overbooking, charge trùng, trải nghiệm chậm | Tốn hoàn tiền, hỗ trợ và uy tín |

**Tối ưu tổng chi phí** có thể khiến chọn một read replica với eventual consistency cho catalogue, nhưng dùng một primary giao dịch được bảo vệ cho thanh toán, thay vì triển khai nhất quán mạnh xuyên nhiều region cho mọi thao tác.

### 17.2. Tình huống định lượng giả định

Một cửa hàng có **8.000 request/giây**, trong đó **7.600 read catalogue** và **400 request giao dịch** (số giả định). Hai lựa chọn:

| Thiết kế | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- |
| Mọi request đọc primary RDS | Dễ suy luận độ tươi với một điểm nguồn | Primary quá tải, tốn nâng cấp DB và tăng tail latency |
| Catalogue từ Tair/cache, đơn hàng từ primary | Giảm read load chính, checkout giữ invariant | Cache stale/invalidation, cần TTL và telemetry |
| Thêm read-only replica cho toàn bộ GET | Mở rộng đọc tổng thể | GET đơn vừa tạo có thể stale, cần routing/freshness policy |
| Multi-region GDN cho mọi luồng | Local read ở các vùng | Chi phí liên vùng, write RTT, replication lag, DR phức tạp |

Để so sánh, không chọn bằng số request/giây tổng hợp; cần đo **QPS theo endpoint, hit ratio, giá trị doanh thu, p95/p99, replica lag, connection count, chi phí trên mỗi giao dịch thành công**.

### 17.3. Công thức đánh giá đơn giản

~~~text
Total cost of ownership (TCO)
  ≈ compute + storage + managed services + network
    + observability + operations + expected failure loss

Expected failure loss
  ≈ probability of incident × business impact per incident

Cost per successful order
  = total relevant spend / number of completed valid orders
~~~

Đây là **khung ước lượng**, không phải công thức billing Alibaba Cloud. Các chi phí business incident khó đo chính xác; dùng khoảng giá trị và phân tích độ nhạy. Đừng dùng số trung bình để bỏ qua hậu quả hiếm nhưng nghiêm trọng của charge trùng hoặc mất dữ liệu.

## 18. Bảng quyết định thiết kế theo loại nghiệp vụ

| Bài toán | Consistency | Availability khi dependency lỗi | Latency target | Chi phí ưu tiên |
| --- | --- | --- | --- | --- |
| Thanh toán | Không charge trùng, state authoritative, idempotent | Có thể tạm dừng thanh toán mới, giữ trạng thái pending | Không cần nhanh hơn correctness | Đầu tư guardrail và đối soát |
| Trừ tồn kho | Transaction/invariant mạnh | Từ chối khi không thể xác nhận | Tối ưu trong một region | Primary DB và index đúng |
| GET đơn mới | Read-your-writes | Fallback về primary/response đã commit | Nhỏ hơn ngưỡng UX | Tránh chuyển mọi read sang primary |
| Giỏ hàng | Quy tắc hợp nhất/phiên, có thể eventual nếu nghiệp vụ cho phép | Cho phép hiển thị state trước với reconciliation | Thấp | Cache/TTL, kiểm thử multi-device |
| Catalogue | Eventual/TTL với chính sách rõ | Stale-while-revalidate, fallback | Rất thấp | Cache/OSS/CDN |
| Hình ảnh sản phẩm | OSS source strong, CDN cache policy | Từ edge nếu hợp lệ | Rất thấp | CDN + object storage |
| Analytics | Eventual, độ trễ theo batch/window | Chấp nhận backlog | Không chặn checkout | SMQ/stream/warehouse |
| Multi-region read | Eventual có giới hạn, redirect nếu cần fresh | Local read khi region nguồn chậm | RTT thấp tới local secondary | GDN/CRR theo nhu cầu thực |
| Audit/security events | Không mất event quan trọng, idempotent processing | Backlog cho phép theo retention | Có thể xử lý async | Durable queue và giám sát |

Bảng là **đề xuất minh họa** cần điều chỉnh theo luật, hợp đồng, nghiệp vụ, region, edition và tải được đo thực tế.

## 19. Đo kiểm tradeoff có kiểm soát

Không chủ động tạo phân hoạch mạng trên production. Dùng **môi trường dev/staging và dữ liệu tổng hợp** để so sánh hai thiết kế.

### 19.1. Kịch bản A — read-after-write trên RDS

1. Tạo một bảng thử `consistency_lab` trên RDS test được phép, có khóa chính và trường `version` tăng dần.
2. Cho writer ghi bản mới vào primary, ghi `commit_timestamp` và `version`.
3. Cho client **đọc ngay** qua endpoint read replica/proxy được hỗ trợ.
4. Ghi `observed_version` và thời gian đọc; lặp với các mức read policy (eventual/session/primary) có sẵn.
5. Đo **tỷ lệ đọc stale**, thời gian stale theo quan sát và p50/p95/p99.
6. So sánh mức tải primary, replica và cấu hình proxy.
7. Xác minh không có thao tác thay đổi schema/tải trên dữ liệu production.

**Lưu ý:** Đồng hồ giữa các máy có thể lệch; dùng **monotonic clock** để đo latency trong cùng tiến trình, và version monotonic/GTID để xác định stale read. Khi đo replication lag liên máy, cần đồng bộ thời gian hoặc dùng đo tương đối có giới hạn.

### 19.2. Kịch bản B — cache catalogue

1. Định nghĩa `SKU-TEST-001` trong DB test, thay giá trị/version theo lịch có kiểm soát.
2. Chạy cache-aside với TTL giả định 5 giây và 30 giây.
3. Đo hit rate, độ tươi, p95 GET, query load primary và số lỗi.
4. Thêm invalidation/version check khi ghi; kiểm tra tình huống đọc cũ tái chèn cache.
5. So sánh tổng chi phí ước lượng theo QPS và dung lượng cache.

**Không thực hiện thay đổi giá thật của sản phẩm production.** Tính đúng của checkout vẫn kiểm tra tại DB nguồn dù cache tham khảo được phép stale.

### 19.3. Kịch bản C — OSS CRR

1. Tạo hai bucket lab ở hai region **được phép lưu dữ liệu tổng hợp**, bật CRR theo quyền/phí được phê duyệt.
2. Upload object nhỏ có `version-id` hoặc nội dung hash riêng tới source; ghi thời gian PUT thành công.
3. Poll nhẹ (không spam) tại destination tới khi thấy bản mới, ghi delay quan sát.
4. Thử với nhiều kích thước object trong giới hạn chi phí lab; kiểm tra lỗi/metadata và tình trạng replication.
5. So sánh thời điểm source readable với destination readable, tránh kết luận vì một lần thành công mà “đồng bộ luôn dưới N giây”.
6. Dọn bucket/CRR theo quy trình; kiểm tra versioning/retention để tránh dữ liệu và phí còn lại.

### 19.4. Kịch bản D — queue và idempotency

1. Tạo một message test có stable business key `ORDER-LAB-01/CAPTURE`.
2. Giả lập gửi/nhận trùng bằng test fixture, **không thực hiện thanh toán thật**.
3. Consumer ghi nhận key với UNIQUE constraint hoặc cơ chế bền vững tương đương.
4. Gọi consumer hai lần; xác nhận **chỉ một business effect** xảy ra.
5. Đo queue age, retry count, handler latency và event completion delay.

### 19.5. Kịch bản E — failure modes

Dùng **tabletop** hoặc fault injection được tổ chức cho phép trong dev/test:

- Read replica lag cao.
- Primary unreachable.
- Cache stale hoặc Tair unavailable.
- SMQ redelivery và consumer restart.
- Cross-region network RTT tăng.
- Một AZ hỏng, ALB chuyển sang backend khỏe.
- Rollback application khi dữ liệu đã ghi bởi phiên bản mới.

Ghi mỗi tình huống: **bất biến nghiệp vụ có giữ không?** và **người dùng có nhận trạng thái chính xác/đúng hạn không?**. Không chỉ ghi hệ thống có tự restart thành công.

## 20. Chỉ số và dashboard vận hành

### 20.1. Bốn nhóm tín hiệu

| Nhóm | Chỉ số gợi ý | Nguồn |
| --- | --- | --- |
| **Correctness/freshness** | stale read %, age of read, duplicate effects, oversell events, ordering violations | Instrumentation ứng dụng, DB/test |
| **Availability** | success rate theo endpoint, timeout, health check, queue dependency availability | ALB, app, CloudMonitor, ARMS |
| **Latency** | p50/p95/p99 end-to-end, DB/query time, queuing, replication catch-up | ARMS APM, RDS/PolarDB metrics |
| **Cost/capacity** | CPU/IOPS, replica count, cache hit, network cross-region, storage, queue requests | Billing, CloudMonitor, OSS/ACR/Tair/RDS |

Một dashboard hữu ích **phân nhóm theo critical path**:

- **Order checkout:** `orders_created`, invariant violations, p99, payment unknown count.
- **Read freshness:** `replica_stale_reads_total`, `read_after_write_violation_total`, `replica_lag_seconds`.
- **Cache:** hit ratio, key eviction, `stale_served_total`, refresh errors.
- **Async:** `outbox_oldest_age_seconds`, queue backlog age, retries, DLQ count.
- **Regions:** cross-region RTT, sync lag, read route to primary, failover status.
- **Cost:** mức chi theo thành phần và biến động sau khi bật replica/HA.

Tên metric trên là **đề xuất tự instrument**, không mặc định có sẵn trong Alibaba Cloud. Xác nhận nhãn cardinality để không tạo chi phí giám sát lớn khi gắn mỗi order ID thành label Prometheus.

### 20.2. Cảnh báo theo tác động, tránh báo sai

| Mức | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| Critical | Oversell hoặc duplicate charge được xác nhận | Chặn luồng nguy hiểm, mở incident nghiệp vụ |
| Critical | Checkout success rate dưới SLO kéo dài | On-call + DB/app owner điều tra |
| Warning | Replica lag vượt ngưỡng khiến stale read có tác động | Điều chỉnh routing/fallback, kiểm tra IO |
| Warning | p99 tăng sau bật global/session consistency | Kiểm tra chờ replica và primary load |
| Warning | Outbox backlog age vượt ngưỡng nghiệp vụ | Kiểm tra worker/queue/DB |
| Operational | CloudMonitor/ARMS dữ liệu bị gián đoạn | Kiểm tra instrumentation; không coi dữ liệu trống là ổn định |
| FinOps | Chi phí cross-region tăng bất thường | Rà soát GDN, CRR, traffic route và retention |

Các ngưỡng là **do SLO và baseline của tổ chức xác định**, không phải giá trị mặc định mà Alibaba Cloud bảo đảm.

## 21. ADR: ghi lại lựa chọn kiến trúc để dễ bảo trì

Một Architecture Decision Record ngắn nhưng đủ dữ kiện:

~~~yaml
# Mẫu tài liệu quyết định, không phải cấu hình dịch vụ Alibaba Cloud.
id: "ADR-SHOP-010"
title: "RDS read consistency for order details"
status: "proposed"
date: "2026-11-29"
context:
  application: "shop-api"
  users: "Khu vực Đông Nam Á"
  critical_paths:
    - "POST /orders"
    - "GET /orders/{id}"
constraints:
  checkout_invariant: "Không bán quá tồn và không charge trùng"
  read_your_writes: "Phải thấy đơn vừa commit"
  latency_slo: "p95 GET < 300 ms (mục tiêu giả định)"
  availability_slo: "99.95% theo cửa sổ đã định nghĩa"
options:
  - "Mọi read từ primary"
  - "Read-only replica cho GET, primary cho critical reads"
  - "Proxy session consistency theo engine/edition"
decision: "Read-only cho catalogue; primary/session cho GET đơn vừa tạo"
consequences:
  benefits:
    - "Giảm read load của primary trên catalogue"
  costs:
    - "Replica + network + operational observability"
  risks:
    - "Routing sai gây stale order"
verification:
  - "Read-after-write integration test"
  - "p95/p99 theo path và replica lag"
  - "Stale read rate <= ngưỡng do nhóm phê duyệt"
fallback: "Route critical read về primary khi phù hợp"
owner: "commerce-platform"
review_trigger: "Thay engine/proxy/region hoặc workload"
~~~

**Mọi số SLO trong ADR là ví dụ.** Khi triển khai thật phải có **baseline, đo kiểm và người chịu trách nhiệm**. Một quyết định mang tính đánh đổi cần được xem lại khi tăng tải, mở region, thay sản phẩm hoặc có yêu cầu dữ liệu mới.

## 22. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “CAP luôn buộc chọn hai trong ba” | Phân tích sai khi không có partition | Phân biệt tình huống có partition, thêm PACELC |
| Gán một nhãn CP/AP cho toàn bộ cloud service | Bỏ qua khác biệt endpoint và operation | Phân tích theo access path và mode |
| Nhầm ACID transaction với strong read replica | Đơn vừa tạo không hiện | Read-your-writes hoặc primary routing |
| Bật read/write splitting cho mọi read | Stale trên trang đơn hàng | Phân loại critical read và đo lag |
| Dùng cache làm số tồn authoritative | Bán quá số lượng | Conditional DB transaction |
| Tin rằng OSS source strong = CRR destination strong | File vừa upload chưa thấy ở region B | Xác nhận trạng thái replication |
| Tin rằng OSS source strong = CDN luôn mới | Khách thấy giá/ảnh cũ | TTL, cache key/versioning, invalidate |
| Coi queue at-least-once là exactly-once | Charge hoặc gửi mail trùng | Idempotency + outbox + unique constraint |
| Retry payment timeout vô hạn | Giao dịch trùng | Trạng thái UNKNOWN và đối soát |
| “Chạy multi-AZ là có DR liên region” | Hỏng region vẫn gián đoạn | Xác định failure domain, RPO/RTO, diễn tập |
| Bật global consistency mọi endpoint | Tăng chờ, dồn tải primary | Dùng đúng mức cần theo từng endpoint |
| Chỉ xem p50 latency | Bỏ sót p99 và timeout | Theo dõi tail + errors |
| Chỉ xem HTTP 200 để đánh giá availability | Dữ liệu sai nhưng dashboard xanh | Business correctness/freshness SLI |
| Đồng bộ kép đa vùng thiếu fencing | Split brain, conflict | Chọn owner/leader rõ, reconciliation |
| Dùng `sleep(100ms)` để đợi replica | Không bảo đảm dữ liệu mới | GTID/version-aware wait hoặc primary read |
| Bật CRR/GDN mà không xét nơi lưu | Vượt ngân sách, sai residency | Duyệt region, phí, data flow |
| Không thử failover | RTO/RPO là giả định chưa kiểm chứng | Restore/failover drill và bằng chứng |

## 23. Câu hỏi tự kiểm tra

1. Vì sao **CAP** không thể rút gọn thành “một hệ thống chỉ chọn hai trong ba C/A/P” trong mọi thời điểm?
2. **Consistency** trong CAP có giống hoàn toàn **ACID consistency** của transaction trong RDS không?
3. **PACELC** thêm đánh đổi gì khi không có network partition?
4. Vì sao `GET /orders/{id}` ngay sau `POST /orders` có thể trả 404 nếu truy vấn read replica?
5. **Session consistency** và **eventual consistency** khác nhau thế nào theo trải nghiệm một người dùng?
6. Tại sao không dùng một giá trị `sleep(500ms)` để bảo đảm read-after-write?
7. Trong RDS MySQL, khi nào nên ưu tiên đọc primary hoặc sử dụng cơ chế consistency cao hơn?
8. OSS bảo đảm đọc ngay sau PUT thành công tại source; vậy có bảo đảm object đã xuất hiện ở bucket CRR destination không?
9. Vì sao GDN read local ở vùng xa có thể giảm latency nhưng write vẫn phải chịu RTT liên vùng?
10. Một cache Tair hiển thị còn một sản phẩm, hai khách cùng checkout. Ràng buộc nào phải được kiểm tra ở nguồn dữ liệu?
11. Vì sao queue **at-least-once** yêu cầu consumer idempotent và business key ổn định?
12. Transactional outbox giải quyết loại khoảng trống nào giữa DB và message queue?
13. Tại sao một API trả 200 liên tục nhưng vẫn có thể vi phạm SLO độ tin cậy?
14. Hai service đều có 99,9% uptime. Có thể kết luận service nào phục vụ checkout tốt hơn mà không xét correctness và latency không?
15. Sự khác nhau giữa p95, p99 và latency trung bình trong giai đoạn có timeout?
16. CRR, HA replica và backup giải quyết những lỗi khác nhau như thế nào?
17. Những khoản phí nào tăng khi thêm read replica/GDN/CRR và bộ giám sát?
18. Khi nào nên fallback về stale catalogue thay vì trả 503? Khi nào điều đó không được chấp nhận?
19. Một chiến lược tăng availability bằng cách cho cả hai region nhận write có nguy cơ gì?
20. Những phép đo nào cần ghi vào ADR khi đề xuất chuyển đọc từ primary sang read-only replica?

**Gợi ý trả lời:** (1) Tradeoff xảy ra trong partition; không phải lựa chọn cố định toàn thời gian. (2) Khác ngữ nghĩa. (3) Latency versus consistency. (4) Replica lag. (5) Session bảo đảm đọc của phiên theo cam kết hỗ trợ; eventual có thể stale. (6) Lag biến động. (7) Đọc critical/read-after-write. (8) Không, CRR async. (9) Ghi về primary. (10) Transaction/atomic conditional update. (11) Message có thể redeliver. (12) DB commit rồi app crash trước publish. (13) 200 với dữ liệu sai. (14) Không. (15) Tail quan trọng, cần đếm timeout. (16) Các failure domains khác nhau. (17) Compute/network/storage/ops. (18) Catalogue có giới hạn stale, không phải payment. (19) Split brain/conflict. (20) Freshness, p95/p99, success rate, replica lag, cost, invariant.

## 24. Bài tập thực hành: chọn sự đánh đổi cho cửa hàng trên Alibaba Cloud

**Bối cảnh:** Hệ thống Spring Boot có 2.000 request/giây giờ cao điểm (giả định). Khoảng 90% là đọc catalogue, 7% là đọc giỏ hàng/đơn hàng và 3% là thao tác có ghi. Primary RDS bị quá tải read QPS, người dùng ở vùng xa có p99 cao.

**Phần A — Phân loại:**

1. Liệt kê 8 API: xem catalogue, xem ảnh, xem tồn kho, tạo đơn, thanh toán, xem đơn vừa tạo, xem lịch sử đơn, xem dashboard.
2. Với mỗi API, ghi **read/write**, critical invariant, mức stale tối đa, error behavior và SLO.
3. Tách **business correctness SLI** với availability/latency SLI.

**Phần B — Thiết kế:**

1. Vẽ đường đi ALB → ECS/ACK → RDS primary/read-only → Tair → OSS và hàng đợi.
2. Quyết định endpoint nào đọc replica/cache; endpoint nào cần primary hoặc session consistency.
3. Thiết kế cách xử lý read-after-write và update tồn kho có điều kiện.
4. Nếu dùng OSS CRR cho vùng khác, ghi cách nhận biết object đã sao chép xong.
5. Nếu gửi email qua SMQ, mô tả idempotency và outbox.
6. Viết hành vi khi primary hỏng, cache hỏng, SMQ lag hoặc liên vùng bị partition.

**Phần C — Đo và kiểm chứng:**

1. Dùng dữ liệu tổng hợp, đo p50/p95/p99, stale read %, replica lag, QPS và timeout.
2. Dùng thử TTL cache 5s và 30s; đo khác biệt về freshness và RDS QPS.
3. Với đơn hàng, kiểm tra 20 thao tác concurrent dựa trên dữ liệu test; xác nhận không oversell.
4. Cho message test giao lại hai lần; xác nhận chỉ một tác động nghiệp vụ.
5. Thực hiện tabletop khi read replica chậm 10s và region B không thấy ghi mới; không gây lỗi trên production.
6. Ước lượng phí bổ sung cho replica, cache, cross-region, giám sát và so với chi phí business incident.

**Phần D — Báo cáo:**

| Bằng chứng | Điều cần trình bày |
| --- | --- |
| Architecture diagram | Primary, replica, cache, queue, OSS/CRR, vùng |
| Decision matrix | Consistency/availability/latency/cost theo endpoint |
| Measurements | p95/p99, success, stale rate, lag, QPS |
| Correctness | Không oversell, không duplicate charge/effect |
| Failure behavior | Fallback, timeout, retry, idempotency |
| Costs | Compute, storage, network, monitoring, vận hành |
| ADR | Quyết định, lý do, phương án khác và hạn chế |
| Recovery | Kế hoạch failover/rollback, chứng cứ RPO/RTO |

**Đạt yêu cầu khi:** Học viên giải thích được **không dùng một consistency level cho toàn bộ hệ thống**, bảo vệ đường ghi quan trọng, chứng minh cache/read replica có lợi về latency hoặc cost bằng số liệu, và xác định rõ khi nào nên trả lỗi thay vì trả kết quả sai.

## 25. Tài liệu tham khảo chính thức

Các tài liệu sau được đối chiếu với **Alibaba Cloud Documentation Center** cập nhật trong năm 2026. **Tên sản phẩm, giới hạn, phiên bản, region, edition và giá** có thể thay đổi; phải kiểm tra khi cấu hình thực tế.

1. [ApsaraDB RDS — Configure consistency levels](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-consistency-levels) — eventual/session/global consistency của proxy MySQL.
2. [ApsaraDB RDS — Read/write splitting and read-only instances](https://www.alibabacloud.com/help/en/rds/support/does-apsaradb-for-rds-support-read-only-instances-and-read-or-write-splitting) — phân biệt standby và read-only instance.
3. [ApsaraDB RDS — Causes and solutions for replica lag](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-my-read-only-apsaradb-rds-for-mysql-instance-synchronizes-data-from-its-primary-instance-at-a-latency) — các nguyên nhân và chỉ số replication delay.
4. [ApsaraDB RDS — Force queries to the primary](https://www.alibabacloud.com/help/en/rds/support/how-do-i-ensure-the-timeliness-of-reading-data-on-an-apsaradb-rds-for-mysql-instance-when-the-read-or-write-splitting-feature-is-enabled) — sử dụng hint đọc dữ liệu mới trên MySQL.
5. [PolarDB for MySQL — Consistency levels](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/consistency-levels) — sự đánh đổi giữa mức nhất quán và độ trễ.
6. [PolarDB for MySQL — Global Database Network](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/global-database-network) — đọc liên vùng và sao chép bất đồng bộ.
7. [OSS — What is OSS?](https://www.alibabacloud.com/help/en/oss/user-guide/what-is-oss) — atomicity và strong consistency của object operations.
8. [OSS — Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/) — eventual consistency liên bucket và các giới hạn CRR.
9. [OSS — Cross-region replication within an account](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account) — điều kiện tạo rule, replication progress và tác động chi phí.
10. [Tablestore — SQL mapping DDL](https://www.alibabacloud.com/help/en/tablestore/table-store-service/ddl-statements) — `consistency=strong/eventual` và ảnh hưởng tới search indexes.
11. [Tair (Redis OSS-compatible) — Replication consistency](https://www.alibabacloud.com/help/en/redis/support/do-a-replica-node-and-the-corresponding-master-node-receive-data-and-perform-updates-simultaneously) — asynchronous replication và stale reads.
12. [Tair — Change synchronization mode](https://www.alibabacloud.com/help/en/redis/user-guide/modify-the-synchronization-mode-of-a-persistent-memory-optimized-instance) — semi-sync, latency và degradation.
13. [Simple Message Queue — Consumption idempotence](https://www.alibabacloud.com/help/en/mns/use-cases/consumption-idempotent) — at-least-once và thiết kế xử lý trùng.
14. [Simple Message Queue — Prevent loss or duplicate consumption](https://www.alibabacloud.com/help/en/mns/support/how-does-mns-prevent-message-loss-or-repeated-consumption-when-multiple-consumer-clients-attempt-to-retrieve-a-message-from-a-queue-at-the-same-time) — visibility timeout và delete/ack.
15. [Application Load Balancer — What is ALB?](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb) — vùng khả dụng và phân phối lưu lượng.
16. [Cloud Monitor 2.0 — Alert rules](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/alert-rules-cms-2-0) — alert cho dịch vụ và ứng dụng.
17. [Cloud Monitor — Cloud service monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/cloud-service-monitoring) — quan sát metric theo dịch vụ.

Tài liệu nền tảng nên đọc thêm: nghiên cứu về **CAP/linearizability**, mô hình **PACELC**, **transaction isolation**, **distributed sagas**, **idempotency**, **SRE SLI/SLO**. Các mô hình này cung cấp khuôn khổ phân tích, **không thay thế tài liệu kỹ thuật và SLA đúng phiên bản của dịch vụ**.

---

**Ghi nhớ:** Thiết kế độ tin cậy không phải cố đạt **consistency mạnh, availability tuyệt đối, latency thấp nhất và chi phí tối thiểu** cho mọi request. Hãy bắt đầu từ **invariant nghiệp vụ**, sau đó chọn **mức nhất quán và khả năng giảm cấp thích hợp** cho từng đường đọc/ghi, **đo p95/p99 và độ tươi dữ liệu**, **diễn tập lỗi/failover**, rồi so sánh **tổng chi phí và rủi ro kinh doanh** trước khi ra quyết định.
