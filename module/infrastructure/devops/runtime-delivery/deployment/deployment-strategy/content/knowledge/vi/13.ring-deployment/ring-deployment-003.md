# Xây dựng tiêu chí chọn nhóm để tránh chỉ thử trên đối tượng ít rủi ro

## 1. Vì sao cách chọn ring quyết định chất lượng phát hành?

**Ring Deployment** là cách mở rộng một bản phát hành qua các nhóm người dùng, tenant, thiết bị, khu vực hoặc workload theo từng vòng. Mỗi ring nhận phiên bản mới sau khi ring trước đã được quan sát và vượt qua các tiêu chí an toàn. Nếu có lỗi, đội vận hành có thể dừng ở phạm vi hiện tại, sửa vấn đề hoặc đưa ring bị ảnh hưởng về phiên bản ổn định.

Một lỗi thường gặp là chọn toàn bộ người tham gia ring đầu tiên từ nhóm dễ hỗ trợ, ít giao dịch, dùng ít tính năng hoặc có cấu hình đơn giản. Nhóm này hữu ích để kiểm tra thao tác cơ bản, nhưng không đại diện cho hệ thống production. Một phiên bản có thể hoạt động tốt với tenant nhỏ và request đơn giản nhưng thất bại khi gặp tenant lớn, dữ liệu lịch sử phức tạp, tích hợp riêng, tải cao hoặc luồng nghiệp vụ ít phổ biến.

Vì vậy, tiêu chí chọn ring phải cân bằng hai mục tiêu:

1. **Giới hạn tác động:** bắt đầu với phạm vi đủ nhỏ để lỗi có thể được phát hiện và xử lý trước khi lan rộng.
2. **Độ đại diện:** mỗi vòng phải bao phủ có chủ đích các phân khúc, workload và tình huống thực tế quan trọng, thay vì chỉ thử trên nhóm dễ nhất.

Ring đầu tiên không cần đại diện cho mọi biến thể, nhưng kế hoạch tổng thể phải cho thấy từng phân khúc quan trọng sẽ được kiểm chứng ở vòng nào, với guardrail nào và ai chịu trách nhiệm.

## 2. Ring là gì và khác gì với Canary hoặc A/B testing?

Ring là một **nhóm triển khai có ranh giới rõ ràng**. Thành viên được chọn theo tiêu chí như tenant, user, region, thiết bị, loại workload hoặc tổ hợp các thuộc tính. Khi ring hiện tại đạt điều kiện, đội vận hành mở rộng sang ring kế tiếp.

| Cách tiếp cận | Cách xác định phạm vi | Mục tiêu chính |
| --- | --- | --- |
| Ring Deployment | Nhóm có tiêu chí thành viên cụ thể: nội bộ, tenant pilot, phân khúc đại diện, vùng, rồi diện rộng | Mở rộng phát hành có kiểm soát qua các nhóm đã định |
| Canary theo tỷ lệ | Một phần request/user được route tới phiên bản mới, ví dụ 5% | Đánh giá độ an toàn của phiên bản dưới traffic thật |
| Blue-Green | Hai môi trường cùng sẵn sàng; chuyển route giữa Blue và Green | Kiểm tra môi trường mới rồi chuyển traffic |
| A/B testing | Người dùng được phân vào các biến thể theo thiết kế experiment | Đo tác động của biến thể lên KPI sản phẩm |
| Feature flag rollout | Bật hành vi mới theo user, tenant hoặc điều kiện | Kiểm soát thời điểm và đối tượng được sử dụng tính năng |

Ring có thể dùng Canary routing hoặc feature flag để thực hiện, nhưng quyết định chọn thành viên ring là một lớp riêng. Một ring có thể chỉ gồm 20 tenant được chọn có chủ đích, dù tổng số tenant đó chiếm 2% hoặc 40% traffic. Tỷ lệ traffic không tự nói lên độ đại diện của nhóm.

### 2.1. Ring kết hợp với chiến lược triển khai

Ring xác định **ai hoặc workload nào** được đưa vào vòng phát hành; Recreate, Rolling Update, Blue-Green và Canary xác định **cách thay phiên bản hoặc chuyển traffic** trong phạm vi đó.

| Chiến lược | Cách áp dụng theo ring | Điểm cần kiểm tra |
| --- | --- | --- |
| **Recreate** | Thực hiện stop-and-start lần lượt trên từng nhóm môi trường/tenant được cô lập | Mỗi ring có cửa sổ downtime; không có Pod cũ phục vụ trong lúc tạo Pod mới |
| **Rolling Update** | Cập nhật workload của một ring theo từng đợt | Pod cũ/mới có thể cùng tồn tại; kiểm tra tương thích schema, API và config |
| **Blue-Green** | Dựng Green cho ring mục tiêu rồi chuyển route của ring đó | Green phải đủ capacity và có route tách biệt; Blue giữ khả năng rollback |
| **Canary** | Đưa cohort ring đã chọn tới candidate bằng weighted routing hoặc assignment ổn định | Đo traffic thực tế, guardrail theo cohort và khả năng đưa riêng ring về Stable |

Không nên xem ring và Canary là hai tên gọi cho cùng một thứ. Canary thường mô tả cách giới hạn traffic tới candidate; ring mô tả cách chia population thành các nhóm rollout có tiêu chí và thứ tự rõ ràng. Một ring có thể được triển khai bằng Canary, Blue-Green hoặc Rolling Update tùy kiến trúc và yêu cầu downtime.

## 3. Xác định population và các phân khúc cần đại diện

### 3.1. Xác định tổng thể trước khi chọn mẫu

Trước khi lập ring, xác định rõ population mà release sẽ ảnh hưởng:

- Toàn bộ user, tenant, account, thiết bị hoặc workload có thể sử dụng dịch vụ.
- Các môi trường, region, zone và loại kết nối được hỗ trợ.
- Các API/client version còn được phép hoạt động.
- Các luồng nghiệp vụ có thể đi qua code thay đổi.
- Những nhóm bị loại khỏi rollout vì điều kiện pháp lý, hợp đồng, cấu hình hoặc yêu cầu an toàn.

Không chọn mẫu từ danh sách user đang hoạt động gần đây nếu release cũng ảnh hưởng tới user ít hoạt động, dữ liệu lưu trữ lâu năm hoặc tác vụ nền. Phạm vi phân tích phải khớp với phạm vi tác động của thay đổi.

### 3.2. Lập bản đồ phân khúc

Các chiều phân tầng thường hữu ích:

| Chiều phân khúc | Ví dụ nhóm cần cân nhắc | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| Quy mô tenant | Nhỏ, vừa, lớn, rất lớn | Hiệu năng truy vấn, batch, quota và dữ liệu lớn |
| Mức sử dụng | Ít, trung bình, cao, đột biến | Chỉ kiểm tra được tải nhẹ |
| Độ phức tạp dữ liệu | Tài khoản mới, lịch sử lâu năm, nhiều trạng thái/quan hệ | Lỗi migration, parser hoặc logic chuyển đổi |
| Tính năng sử dụng | Chỉ luồng cơ bản, nhiều module, tính năng nâng cao | Nhánh code ít dùng không được kiểm chứng |
| Tích hợp | Không tích hợp, tích hợp chuẩn, tích hợp riêng hoặc hệ thống cũ | Lỗi API contract, credential, timeout và retry |
| Địa lý và mạng | Region/zone, độ trễ cao, kết nối không ổn định | Lỗi phụ thuộc vùng hoặc network path |
| Client/runtime | Web, mobile, API client, phiên bản cũ/mới | Không tương thích giao thức hoặc thiết bị |
| Mức độ quan trọng | Sandbox, nội bộ, nghiệp vụ thường, nghiệp vụ trọng yếu | Tác động lớn nếu lỗi ở luồng quan trọng |
| Thời điểm hoạt động | Giờ hành chính, ngoài giờ, cuối ngày, batch window | Lỗi chỉ xuất hiện theo lịch hoặc tải |
| Quyền và chính sách | Vai trò cơ bản, admin, quyền tùy chỉnh, policy đặc biệt | Sai authorization hoặc tenant isolation |

Không cần dùng mọi chiều cho mọi release. Chọn các chiều liên quan trực tiếp tới code, dữ liệu, dependency và traffic path bị thay đổi. Ghi lý do nếu một phân khúc không liên quan hoặc được kiểm thử bằng cách khác.

### 3.3. Tìm nhóm có thể làm lộ lỗi khó thấy

Đối tượng thử nghiệm nên bao gồm những trường hợp có khả năng bộc lộ giới hạn của thay đổi:

- Tenant có nhiều dữ liệu và lịch sử lâu năm.
- Tenant dùng nhiều tích hợp hoặc cấu hình tùy chỉnh.
- Request có payload lớn, batch dài hoặc nhiều thao tác đồng thời.
- Người dùng có quyền và workflow khác nhau.
- Client cũ vẫn được hỗ trợ.
- Region có latency cao hoặc kết nối không ổn định.
- Luồng nghiệp vụ trọng yếu như thanh toán, tạo đơn, đồng bộ hoặc hoàn tiền.

Không nhất thiết đưa mọi trường hợp rủi ro cao vào ring đầu tiên. Có thể dùng synthetic test, bản sao dữ liệu, sandbox hoặc một tenant được phê duyệt để kiểm tra trước. Tuy nhiên, kế hoạch ring phải có thời điểm và điều kiện để xác minh trên đại diện production phù hợp; không được kết luận an toàn toàn hệ thống chỉ từ nhóm dễ nhất.

## 4. Chấm điểm rủi ro và độ đại diện

### 4.1. Đánh giá rủi ro của thay đổi

Trước khi chọn ring, mô tả thay đổi:

- Code path/API/worker nào bị tác động?
- Có thay đổi schema, format message, cache key hoặc contract không?
- Có ghi dữ liệu, phát event, thu tiền hoặc gọi dịch vụ bên ngoài không?
- Có thay đổi authorization, tenant isolation hoặc dữ liệu cá nhân không?
- Có thể rollback code/flag/route độc lập không?
- Lỗi có thể được phát hiện bằng metric nào và mất bao lâu để xuất hiện?

Có thể dùng thang điểm nội bộ cho xác suất, mức ảnh hưởng và khả năng phát hiện. Ví dụ:

[
RiskScore = Likelihood \times Impact \times DetectionDifficulty
\]

Đây là cách xếp hạng tương đối để hỗ trợ thảo luận, không phải công thức chuẩn áp dụng cho mọi tổ chức. Cần mô tả lý do và người chịu trách nhiệm cho từng điểm; không để điểm số che khuất một rủi ro nghiêm trọng như mất dữ liệu hoặc giao dịch trùng.

### 4.2. Đánh giá độ đại diện của ring

Độ đại diện không chỉ là số lượng thành viên. Một ring có 100 tenant nhỏ vẫn có thể bỏ sót toàn bộ tenant lớn hoặc tích hợp riêng. Hãy kiểm tra:

- Ring có bao phủ các phân khúc liên quan tới thay đổi không?
- Có đủ request/giao dịch để tạo tín hiệu trong cửa sổ quan sát không?
- Có chứa workflow chính và edge case quan trọng không?
- Có phân bố phù hợp theo region, client và mức tải không?
- Có tránh để một tenant lớn chiếm gần hết traffic trong khi các tenant khác không được thử không?
- Có cách xác định thành viên và giữ cohort ổn định qua các request không?

Có thể lập coverage matrix:

| Phân khúc | Liên quan tới thay đổi? | Ring kiểm chứng | Bằng chứng cần thu |
| --- | --- | --- | --- |
| Tenant nhỏ, luồng chuẩn | Có | Ring 1 | Tạo/đọc dữ liệu, error rate |
| Tenant lớn, dữ liệu nhiều | Có | Ring 2 | p95/p99, query, batch và data integrity |
| Tenant dùng tích hợp riêng | Có | Ring 2 hoặc ring chuyên biệt | API contract, timeout, retry |
| Client phiên bản cũ | Có | Ring 1 và 2 | Contract compatibility |
| Region có latency cao | Có | Ring 2 | Network error, latency và timeout |
| Workflow thanh toán trọng yếu | Có | Ring có phê duyệt và kiểm soát riêng | Payment success, duplicate và reconciliation |

Mỗi hàng cần có chủ sở hữu, điều kiện tham gia và cách kiểm thử. Nếu một phân khúc chưa được đưa vào production ring, ghi rõ lý do và bằng chứng thay thế.

## 5. Chọn thành viên ring mà không thiên lệch về nhóm ít rủi ro

### 5.1. Dùng phân tầng thay vì chọn thuận tiện

Chọn mẫu ngẫu nhiên đơn giản trên toàn bộ population có thể bỏ sót phân khúc nhỏ nhưng quan trọng. Chọn theo lời mời tự nguyện có thể thiên lệch về người dùng kỹ thuật, nhiệt tình hoặc có hành vi khác mức trung bình.

Một phương pháp hữu ích là **stratified sampling**:

1. Chia population thành các tầng theo thuộc tính có liên quan.
2. Xác định số lượng hoặc tỷ lệ thành viên cần có ở từng tầng.
3. Chọn ngẫu nhiên trong mỗi tầng khi phù hợp.
4. Bổ sung các trường hợp đặc biệt cần kiểm thử có chủ đích.
5. Ghi lại phân bố thực tế và so sánh với population.

Ví dụ, nếu thay đổi ảnh hưởng tới xử lý dữ liệu lớn, không nên để ring đầu chỉ có tenant nhỏ. Hãy dành một phần ring cho tenant có quy mô dữ liệu lớn đã được phê duyệt, với giới hạn tải và guardrail riêng.

### 5.2. Phân biệt đại diện và chủ động kiểm thử rủi ro

Hai nhóm có vai trò khác nhau:

- **Representative cohort:** phản ánh phân bố và hành vi phổ biến của population.
- **Risk-focused cohort:** được chọn vì có khả năng bộc lộ một rủi ro cụ thể, ví dụ tenant lớn, tích hợp cũ hoặc workflow nhạy cảm.

Ring tốt thường kết hợp cả hai. Không nên chỉ chọn nhóm đại diện theo trung bình, vì các trường hợp hiếm có thể gây thiệt hại lớn. Cũng không nên chỉ chọn nhóm rủi ro cao, vì kết quả có thể không phản ánh trải nghiệm thông thường.

### 5.3. Dùng điều kiện loại trừ có thời hạn

Có thể tạm thời loại một tenant hoặc workflow khỏi ring nếu:

- Đang trong thời điểm chốt sổ, xử lý giao dịch quan trọng hoặc cửa sổ bảo trì khác.
- Dữ liệu chưa có backup/khả năng khôi phục phù hợp.
- Tích hợp của họ chưa có môi trường kiểm thử an toàn.
- Có ràng buộc hợp đồng hoặc phê duyệt chưa hoàn tất.

Mỗi exclusion phải có lý do, người phê duyệt, thời điểm xem xét lại và phương án kiểm thử thay thế. Tránh loại các nhóm phức tạp vô thời hạn vì điều đó tạo ra một vùng mù trong đánh giá phát hành.

### 5.4. Giữ cohort ổn định

Nếu thành viên ring thay đổi ngẫu nhiên theo từng request, một người dùng có thể đi qua nhiều phiên bản hoặc hành vi. Điều này gây khó hiểu cho người dùng và làm nhiễu số liệu.

Có thể dùng assignment ổn định theo tenant/user/session phù hợp:

~~~text
bucket = stable_hash(release_id, tenant_id) mod 100

if tenant_id is approved_for_ring_1:
    ring = ring_1
else if bucket < ring_1_percentage:
    ring = ring_1
else:
    ring = stable
~~~

Đây là pseudocode minh họa. Với dịch vụ đa tenant, phân nhóm theo tenant thường giúp tránh một tenant có user ở nhiều phiên bản; nhưng nếu tenant quá lớn, cần giới hạn tải và có thể chia theo workload/region khi kiến trúc hỗ trợ. Không dùng ID do client tự khai báo nếu chưa xác thực.

## 6. Thiết kế các vòng rollout

Một trình tự tham khảo:

~~~mermaid
flowchart TD
    R0[Ring 0: Lab và nội bộ] --> G0{Health, config và smoke test đạt?}
    G0 -- Không --> STOP[Dừng, sửa và kiểm thử lại]
    G0 -- Có --> R1[Ring 1: Pilot đại diện có giới hạn]
    R1 --> G1{Coverage và guardrail đạt?}
    G1 -- Không --> STOP
    G1 -- Có --> R2[Ring 2: Nhiều phân khúc, region và workload]
    R2 --> G2{SLO và nghiệp vụ đạt?}
    G2 -- Không --> STOP
    G2 -- Có --> R3[Ring 3: Mở rộng phần lớn population]
    R3 --> G3{Không có regression trọng yếu?}
    G3 -- Không --> STOP
    G3 -- Có --> R4[Ring 4: Hoàn tất rollout]
~~~

Tên và số ring tùy tổ chức. Điều quan trọng là mỗi vòng phải tăng phạm vi hoặc độ đa dạng theo kế hoạch, không chỉ tăng số lượng.

| Ring | Mục tiêu | Thành phần nên có | Cổng trước khi mở rộng |
| --- | --- | --- | --- |
| Ring 0 – Lab/internal | Xác minh artifact, cấu hình, health và luồng cơ bản | Synthetic data, nhân viên kỹ thuật, sandbox | Startup/readiness, smoke test, quyền và config |
| Ring 1 – Pilot đại diện | Kiểm chứng production có giới hạn | Một phần tenant/user có quy mô và hành vi khác nhau | Error/latency, data integrity, support signal |
| Ring 2 – Đa dạng mở rộng | Kiểm tra phân khúc phức tạp và vùng khác nhau | Tenant lớn, tích hợp, client/region/workflow liên quan | SLO theo phân khúc, capacity, dependency |
| Ring 3 – Phần lớn population | Xác nhận khả năng vận hành trên tải rộng | Phần lớn tenant đủ điều kiện | Không có regression trọng yếu, rollback còn khả thi |
| Ring 4 – Hoàn tất | Đưa release tới toàn bộ phạm vi đã duyệt | Population còn lại | Health ổn định, reconciliation và owner xác nhận |

Không cần luôn có năm ring. Với thay đổi nhỏ có thể gộp vòng; với thay đổi database, security hoặc payment có thể cần thêm ring chuyên biệt. Không bỏ qua ring chỉ vì tiến độ phát hành.

## 7. Định nghĩa cổng PASS, HOLD và ROLLBACK cho từng ring

### 7.1. Guardrail kỹ thuật

Theo dõi tối thiểu:

- Tỷ lệ HTTP 5xx, timeout và exception theo release/ring.
- p50/p95/p99 latency theo route và phân khúc.
- CPU, memory, throttling, restart và số replica Ready.
- Database connection, lock, slow query và replication lag.
- Queue lag, retry, dead-letter và lỗi dependency.
- Network error, TLS/auth failure và route distribution.

### 7.2. Guardrail nghiệp vụ và dữ liệu

Đặt tiêu chí theo luồng bị ảnh hưởng:

- Tỷ lệ tạo đơn/checkout/thanh toán thành công.
- Duplicate transaction, trạng thái dữ liệu không hợp lệ và sai lệch đối soát.
- Tỷ lệ refund/cancel hoặc ticket hỗ trợ bất thường.
- Số event phát ra và số lần consumer xử lý.
- Tính nhất quán giữa database, queue và hệ thống ngoài.

Một lỗi dữ liệu nghiêm trọng cần kích hoạt dừng ngay, dù error rate tổng vẫn nằm trong ngưỡng.

### 7.3. Cỡ mẫu và thời gian quan sát

Ring nhỏ có thể không tạo đủ request hoặc giao dịch để kết luận. Trước khi mở rộng, xác định:

- Số request/giao dịch tối thiểu cần quan sát.
- Cửa sổ thời gian bao phủ các workflow quan trọng.
- Các tác vụ định kỳ cần đợi, ví dụ batch cuối ngày hoặc đồng bộ.
- Mức tải và phân bố request có đủ đại diện không.
- Metric có bị thiếu, stale hoặc gộp nhầm giữa các ring không.

Nếu chưa đủ mẫu, trạng thái phải là HOLD. Không diễn giải “chưa thấy lỗi” thành “đã chứng minh không có lỗi”.

### 7.4. Ma trận quyết định

| Trạng thái | Điều kiện | Hành động |
| --- | --- | --- |
| **PASS** | Đủ mẫu, coverage đạt, guardrail kỹ thuật/nghiệp vụ đạt, dữ liệu nhất quán | Phê duyệt ring tiếp theo |
| **HOLD** | Thiếu mẫu, telemetry không đầy đủ, propagation chậm hoặc phân khúc chưa được kiểm tra | Giữ nguyên ring, bổ sung quan sát hoặc khắc phục đo lường |
| **ROLLBACK** | Lỗi nghiêm trọng, vi phạm SLO, dữ liệu sai hoặc side effect không kiểm soát | Dừng mở rộng, đưa cohort về stable/flag OFF theo runbook |
| **REMEDIATE** | Lỗi có thể sửa trong phạm vi hẹp nhưng chưa cần rollback toàn bộ | Cô lập phân khúc, sửa, chạy lại test và xin phê duyệt |

Quyết định phải có người chịu trách nhiệm, timestamp, release ID, ring, bằng chứng và lý do. Không để pipeline tự tăng ring khi metric không có dữ liệu.

## 8. Ví dụ chọn ring cho dịch vụ orders

Giả sử dịch vụ orders phát hành v2 thay đổi cách tính phí giao hàng và thêm một API carrier. Population gồm tenant nhỏ/vừa/lớn, nhiều region, có cả tenant dùng tích hợp riêng.

### 8.1. Phân tầng trước khi chọn

| Tầng | Đặc điểm | Rủi ro cần kiểm tra |
| --- | --- | --- |
| A | Tenant nhỏ, ít đơn, luồng chuẩn | Logic cơ bản và response |
| B | Tenant vừa, nhiều loại đơn và phương thức giao hàng | Phân nhánh nghiệp vụ và tính phí |
| C | Tenant lớn, nhiều đơn và batch | Throughput, DB load, queue lag |
| D | Tenant dùng carrier tích hợp riêng | API contract, auth, timeout và retry |
| E | Tenant ở region có latency cao | Network, TLS và timeout |
| F | Workflow hoàn tiền/điều chỉnh đơn | Tính nhất quán dữ liệu và side effect |

### 8.2. Lập ring có độ đa dạng

Một kế hoạch minh họa:

- **Ring 0:** synthetic tenant và nhân viên nội bộ; kiểm tra luồng cơ bản, quyền và cấu hình.
- **Ring 1:** một số tenant nhỏ/vừa được chọn ngẫu nhiên trong từng tầng, đồng thời có một tenant dùng workflow giao hàng khác chuẩn đã được phê duyệt.
- **Ring 2:** bổ sung tenant lớn, tenant có carrier riêng và region latency cao; giới hạn số đơn/giờ hoặc bật theo tenant để giảm blast radius.
- **Ring 3:** mở rộng theo region/segment sau khi đo được hiệu năng và đối soát dữ liệu.
- **Ring 4:** mở cho phần population còn lại; tiếp tục giữ dashboard và rollback window.

Kế hoạch này không chỉ chọn các tenant nhỏ ít rủi ro. Các phân khúc phức tạp được đưa vào vòng có guardrail và phê duyệt phù hợp, sau khi đã có bằng chứng cơ bản từ ring trước.

### 8.3. Guardrail minh họa

| Chỉ báo | Điều kiện ví dụ để tiếp tục |
| --- | --- |
| HTTP 5xx/timeout | Không tăng vượt ngưỡng SLO đã chốt so với stable |
| p95/p99 | Không vượt ngân sách latency của API |
| Carrier API | Không tăng timeout/4xx do contract sai; retry có giới hạn |
| Phí giao hàng | Kết quả tính phí khớp bộ test và đối soát mẫu |
| Duplicate order | Không có giao dịch trùng do retry |
| Queue/DB | Lag, lock và connection còn trong giới hạn |
| Coverage | Đã có bằng chứng cho tenant lớn, tích hợp riêng và region liên quan trước khi mở rộng diện rộng |

Các ngưỡng cụ thể cần lấy từ SLO và baseline thật; bảng chỉ minh họa cấu trúc gate.

## 9. Triển khai ring trên Kubernetes và cloud

### 9.1. Tách workload theo ring

Có thể dùng Deployment riêng cho candidate ring với label:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-ring-1
  namespace: prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
      ring: ring-1
  template:
    metadata:
      labels:
        app: orders
        ring: ring-1
        app-version: v2.4.0
      annotations:
        release-id: orders-2.4.0
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders@sha256:REPLACE_WITH_APPROVED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
~~~

Digest là chỗ giữ chỗ; cần thay bằng digest đã được phê duyệt. Trong thực tế, cấu hình còn cần service account, security context, limits, startup/liveness probes, ConfigMap/Secret revision, autoscaling và graceful shutdown.

### 9.2. Route theo thuộc tính ring

Một cách triển khai là để gateway hoặc service mesh xác định ring từ tenant assignment đã được xác thực rồi route tới backend tương ứng. Ví dụ Istio VirtualService minh họa route request có header ring do gateway tin cậy thiết lập:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders
  namespace: prod
spec:
  hosts:
    - orders
  http:
    - match:
        - headers:
            x-deployment-ring:
              exact: ring-1
      route:
        - destination:
            host: orders
            subset: ring-1
          weight: 100
    - route:
        - destination:
            host: orders
            subset: stable
          weight: 100
~~~

Ví dụ cần DestinationRule khai báo subset stable/ring-1, Service và Pod label phù hợp. Header ring phải được gateway tạo sau khi xác thực tenant assignment; strip giá trị do client gửi vào để tránh người dùng tự đưa mình vào ring. Nếu dùng header để route, cần kiểm tra cả đường nội bộ để không thể giả mạo ring.

Với hệ thống đa tenant, assignment có thể được lưu trong feature flag/rollout service hoặc một bảng cấu hình có audit. Gateway chỉ nhận quyết định từ nguồn tin cậy. Không nên route dựa trên email, tenant ID hoặc header chưa xác thực.

### 9.3. Các lệnh quan sát

~~~bash
kubectl -n prod rollout status deployment/orders-ring-1 --timeout=5m
kubectl -n prod get pods -l app=orders,ring=ring-1 -o wide
kubectl -n prod get endpointslice
kubectl -n prod describe deployment orders-ring-1
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Theo dõi thêm metric theo ring, release ID, tenant segment và region. Không đưa tenant ID có cardinality cao vào label Prometheus; dùng log/trace hoặc hệ thống phân tích có kiểm soát để truy vết từng tenant.

### 9.4. Trên cloud

Ring có thể được thực hiện bằng:

- Target group/backend pool riêng cho từng ring.
- Gateway rule hoặc traffic manager dựa trên tenant/claim.
- Feature flag/rollout service quản lý danh sách tenant.
- Deployment slot hoặc environment riêng trong nền tảng ứng dụng.
- Region/cluster ring khi rollout hạ tầng hoặc runtime.

Phải xác minh cơ chế định tuyến có giữ cohort ổn định, có thể quan sát traffic thực tế và có thao tác rollback ở đúng phạm vi. Tên dịch vụ và khả năng cụ thể phụ thuộc cloud provider.

## 10. Bảo vệ dữ liệu, quyền riêng tư và tính công bằng

### 10.1. Không chọn ring bằng dữ liệu nhạy cảm tùy tiện

Chỉ dùng thuộc tính cần thiết để phân nhóm. Nếu cần phân tích theo region, quy mô tenant hoặc loại workflow, ưu tiên metadata nghiệp vụ được phê duyệt. Không dùng race, religion, health, political opinion hoặc dữ liệu nhạy cảm khác làm tiêu chí rollout trừ khi có cơ sở pháp lý, mục đích hợp lệ và phê duyệt riêng.

Hạn chế xuất danh sách user/tenant chi tiết ra file hoặc dashboard không kiểm soát. Dùng ID nội bộ, quyền truy cập theo vai trò, retention phù hợp và audit.

### 10.2. Không để ring tạo ra trải nghiệm bất công hoặc rủi ro không được chấp thuận

Nếu một nhóm khách hàng luôn bị đưa vào ring đầu tiên vì họ ít quan trọng hoặc dễ chấp nhận lỗi hơn, tổ chức có thể chuyển rủi ro sang chính nhóm đó. Cần có tiêu chí minh bạch, owner phê duyệt và giới hạn tác động. Ring pilot nên có đại diện đa dạng và có cơ chế hỗ trợ/opt-out phù hợp.

Đối với workflow trọng yếu, có thể kiểm thử bằng synthetic hoặc sandbox trước rồi mới mở một phạm vi production có giám sát. Không dùng “đã có người dùng pilot đồng ý” để bỏ qua yêu cầu an toàn dữ liệu hoặc hợp đồng.

## 11. Rollback theo ring

### 11.1. Rollback phạm vi nhỏ trước

Nếu lỗi chỉ ảnh hưởng ring-1:

1. Dừng promotion sang ring kế tiếp.
2. Đưa assignment của ring-1 về stable hoặc tắt feature flag tương ứng.
3. Xác nhận request mới không còn đi vào candidate.
4. Kiểm tra request đang xử lý, queue và job nền.
5. Đối soát dữ liệu/side effect đã phát sinh.
6. Giữ lại telemetry và release record để điều tra.

Nếu lỗi nằm ở schema hoặc dependency dùng chung, có thể cần dừng nhiều ring hoặc toàn bộ release. Không giả định lỗi luôn bị giới hạn trong nhóm đã route.

### 11.2. Rollback code không tự rollback dữ liệu

Chuyển tenant về stable chỉ đổi đường đi. Dữ liệu do candidate tạo vẫn còn. Cần xác minh phiên bản cũ đọc được dữ liệu đó hay không, đặc biệt khi có trạng thái mới, enum mới, event mới hoặc thay đổi schema.

Dùng Expand–Migrate–Contract:

- Expand schema tương thích trước khi mở ring.
- Migrate dữ liệu theo lô và kiểm tra invariant.
- Chỉ contract sau khi mọi ring đã hoàn tất và hết cửa sổ rollback.

Nếu dữ liệu không tương thích, có thể cần roll forward hoặc phục hồi có đánh giá RPO thay vì chỉ đổi route.

### 11.3. Giữ Stable đủ capacity

Khi một ring rollback, traffic của ring đó quay về stable. Stable phải có đủ capacity để nhận thêm tải đột ngột. Nếu stable đã scale down hoặc bị giới hạn connection, rollback có thể làm sự cố lan rộng. Đưa capacity stable vào tiêu chí promotion và kế hoạch autoscaling.

## 12. Các sai lầm thường gặp khi chọn ring

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ chọn tenant nhỏ, ít giao dịch | Không phát hiện lỗi dữ liệu lớn hoặc tải cao | Phân tầng theo quy mô và đưa tenant lớn vào vòng có kiểm soát |
| Chỉ chọn nhân viên kỹ thuật | Không đại diện client, workflow và hành vi thật | Kết hợp internal, representative cohort và risk-focused cohort |
| Chọn volunteer không phân tầng | Thiên lệch về nhóm tích cực/dễ hỗ trợ | Có tiêu chí eligibility và sampling rõ |
| Tăng số user nhưng không tăng độ đa dạng | Vẫn bỏ sót region, integration hoặc client cũ | Theo dõi coverage matrix, không chỉ số lượng |
| Đưa toàn bộ nhóm rủi ro cao vào ring đầu | Blast radius lớn | Chia nhỏ, dùng sandbox/synthetic trước và giới hạn side effect |
| Cohort thay đổi theo từng request | Hành vi không ổn định, metric nhiễu | Assignment ổn định theo tenant/user/session |
| Không có thời hạn cho exclusion | Phân khúc khó không bao giờ được kiểm chứng | Ghi owner, expiry và test thay thế |
| Dùng tỷ lệ traffic làm đại diện duy nhất | Tenant lớn hoặc workload nặng có thể bị bỏ sót | Đo traffic, workload mix và coverage theo segment |
| Promotion tự động khi thiếu metric | Không có bằng chứng nhưng vẫn mở rộng | Missing/stale telemetry phải là HOLD |
| Rollback route mà không đối soát dữ liệu | Lỗi vẫn tồn tại sau khi quay về stable | Kiểm tra schema, record, event và side effect |

## 13. Bài thực hành: xây dựng ring cho dịch vụ orders

**Bối cảnh:** dịch vụ orders có nhiều tenant với quy mô và tích hợp khác nhau. Release v2 thay đổi tính phí giao hàng, thêm carrier API và cải thiện xử lý batch. Người học cần thiết kế các ring sao cho không chỉ thử trên tenant nhỏ, ít rủi ro.

### Phần A – Xây dựng population và phân khúc

1. Xác định toàn bộ tenant/user/workflow có thể bị ảnh hưởng.
2. Chia theo quy mô dữ liệu, tải, region, client version, integration và nghiệp vụ.
3. Xác định phân khúc trọng yếu và trường hợp hiếm nhưng có impact lớn.
4. Ghi rõ nhóm bị loại tạm thời, lý do, owner và thời hạn xem xét lại.

**Kết quả cần ghi:** population definition và coverage matrix.

### Phần B – Chọn ring

1. Tạo ring 0 cho lab/internal.
2. Chọn ring 1 bằng stratified sampling từ nhiều phân khúc, không chỉ tenant nhỏ.
3. Chọn ring 2 để bổ sung tenant lớn, tích hợp riêng, region latency cao và workflow trọng yếu.
4. Xác định số lượng, tỷ lệ traffic và thời gian quan sát cho từng ring.
5. Ghi assignment rule ổn định và nguồn dữ liệu xác thực thành viên.

**Kết quả cần ghi:** danh sách ring theo tiêu chí, số lượng/coverage và lý do lựa chọn.

### Phần C – Đặt guardrail và quyết định

1. Định nghĩa error rate, p95/p99, CPU/DB/queue và business KPI.
2. Xác định sample size và cửa sổ thời gian tối thiểu.
3. Đặt PASS/HOLD/ROLLBACK theo từng ring.
4. Xác định người phê duyệt và người trực rollback.
5. Kiểm tra stable còn capacity nhận lại traffic.

**Kết quả cần ghi:** rollout gate và runbook.

### Phần D – Diễn tập

1. Route ring-1 tới candidate trong môi trường lab.
2. Xác minh request thực sự vào đúng ring và telemetry có nhãn tương ứng.
3. Mô phỏng lỗi chỉ xảy ra với tenant lớn hoặc carrier API.
4. Dừng promotion, đưa ring bị ảnh hưởng về stable.
5. Kiểm tra dữ liệu, event và side effect sau rollback.
6. Cập nhật coverage matrix nếu phát hiện phân khúc chưa được bao phủ.

**Tiêu chí hoàn thành:** người học giải thích được cách xác định population, chọn ring đại diện và ring tập trung rủi ro; chứng minh được cohort ổn định; thiết lập guardrail theo từng phân khúc; và rollback được trong phạm vi phù hợp.

## 14. Checklist chọn nhóm và mở rộng ring

### Population và coverage

- [ ] Đã xác định population và phạm vi tác động của release.
- [ ] Đã phân tầng theo quy mô, tải, dữ liệu, tính năng, integration, region và client.
- [ ] Ring đầu không chỉ gồm nhóm ít rủi ro hoặc nhân viên nội bộ.
- [ ] Có representative cohort và risk-focused cohort phù hợp.
- [ ] Mỗi phân khúc quan trọng có ring kiểm chứng hoặc bằng chứng thay thế.
- [ ] Exclusion có lý do, owner và thời hạn xem xét lại.

### Assignment và bảo vệ thành viên

- [ ] Cohort được xác định từ identity/metadata đáng tin cậy.
- [ ] Assignment ổn định theo đơn vị phù hợp, ví dụ tenant hoặc account.
- [ ] Header/claim dùng để route không thể bị client giả mạo.
- [ ] Dữ liệu phân nhóm tối thiểu, có kiểm soát quyền và retention.
- [ ] Tác động tới nhóm pilot có giới hạn, hỗ trợ và phê duyệt phù hợp.

### Gate và khôi phục

- [ ] Mỗi ring có mục tiêu, owner, sample size và cửa sổ quan sát.
- [ ] Guardrail kỹ thuật, dữ liệu và nghiệp vụ được định nghĩa trước.
- [ ] Thiếu telemetry hoặc thiếu mẫu dẫn tới HOLD.
- [ ] Có điều kiện PASS/REMEDIATE/ROLLBACK và runbook cụ thể.
- [ ] Stable còn capacity để nhận lại traffic.
- [ ] Đã kiểm thử tương thích dữ liệu và side effect sau rollback.

**Ghi nhớ:** ring đầu tiên phải nhỏ đủ để giới hạn tác động nhưng đủ đa dạng để phát hiện những lỗi mà nhóm đơn giản không thể bộc lộ. Hãy chọn thành viên theo phân tầng và rủi ro của thay đổi, theo dõi coverage qua từng vòng, giữ cohort ổn định và chỉ mở rộng khi có đủ bằng chứng kỹ thuật lẫn nghiệp vụ.
