# Liên kết nhiều cảnh báo với một sự cố duy nhất

Lúc 10:02, hệ thống giám sát phát cảnh báo tỷ lệ lỗi 5xx của API tăng. Hai phút sau, cảnh báo độ trễ cao xuất hiện; tiếp đó là hàng đợi xử lý đơn tăng, tỷ lệ giao dịch thanh toán thành công giảm và một loạt pod khởi động lại. Nếu hệ thống trực ca tạo **một incident cho mỗi cảnh báo**, nhiều nhóm có thể cùng bị gọi, mỗi nhóm điều tra một triệu chứng và không ai chịu trách nhiệm bức tranh tác động tổng thể. Nhưng nếu tự động gộp tất cả cảnh báo trong cùng 10 phút thành **một incident**, đội có thể che khuất hai lỗi không liên quan đang xảy ra đồng thời.

**Liên kết cảnh báo (alert correlation)** nhằm xác định những tín hiệu nào cùng mô tả **một đợt gián đoạn hoặc suy giảm cần điều phối chung**. Từ đó, tổ chức duy trì một incident ID, một Incident Commander (IC), một dòng thời gian và một nhịp truyền thông, trong khi vẫn giữ nguyên nguồn gốc từng cảnh báo để điều tra.

Bài này thuộc chương **Vòng đời sự cố** của module **DEVOPS_INCIDENT_MANAGEMENT**. Kỹ năng liên kết cảnh báo giúp phát hiện, phân cấp tác động, tổ chức Incident Command, điều tra và giảm thiểu nhanh hơn; đồng thời hỗ trợ xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Mục tiêu học tập:** Sau bài học, bạn sẽ biết phân biệt alert với incident; quyết định khi nào nên **deduplicate**, **group/correlate**, **link** hoặc **tách** cảnh báo; thiết kế tiêu chí dựa trên ảnh hưởng, dịch vụ và thời gian; xây dựng cơ chế tự động hóa có kiểm soát; và ghi bằng chứng đủ để kiểm toán toàn bộ quyết định.

## 1. Tách event, alert, incident và notification

| Đối tượng | Nó biểu diễn điều gì? | Ví dụ | Quan hệ với đối tượng khác |
|---|---|---|---|
| **Event** | Sự kiện hoặc phép đo từ một nguồn quan sát. | Log timeout, metric vượt ngưỡng, pod restart, deploy hoàn tất. | Nhiều event có thể làm một rule alert kích hoạt. |
| **Alert** | Điều kiện giám sát cho thấy bất thường cần chú ý, có thời điểm bắt đầu/kết thúc và thuộc tính. | \`checkout_success_rate_low\` tại vùng A. | Một incident có thể có nhiều alert, hoặc alert không đủ để declare incident. |
| **Notification/page** | Tin nhắn hoặc cuộc gọi chuyển một alert/incident cho người phụ trách. | Pager gửi tới on-call lúc 10:03. | Một alert có thể tạo nhiều notification khi retry/escalate. |
| **Incident** | Đợt gián đoạn, suy giảm hoặc rủi ro cần tổ chức phối hợp xử lý theo quy định. | \`INC-2026-061\`: checkout vùng A thất bại trên diện rộng. | Một incident có thể liên kết nhiều alert, ticket, thay đổi và chứng cứ. |
| **Incident episode** | Khoảng ảnh hưởng cụ thể trong vòng đời incident, hữu ích khi lỗi tái phát. | Đợt lỗi 10:01–10:42; đợt tái phát 11:05–11:20. | Có thể cùng incident hoặc là incident liên kết mới theo policy. |

Quan hệ phổ biến là **nhiều event → một alert**, **nhiều alert → một incident**, nhưng không phải lúc nào cũng là quan hệ một chiều cố định. Một cảnh báo cấp dependency có thể là triệu chứng chung được **tham chiếu** bởi nhiều incident của khách hàng độc lập; trong trường hợp này cần giữ một bản ghi nguồn và liên kết tham chiếu đúng, thay vì sao chép hoặc xóa đi.

**Điểm mấu chốt:** “Gộp cảnh báo” là tổ chức các tín hiệu để hiểu sự cố; **không phải xóa cảnh báo**. Lịch sử alert, thời điểm kích hoạt, nhãn, nguồn và trạng thái hồi phục của từng alert phải vẫn truy vết được.

## 2. Ba thao tác dễ bị gọi chung là “gộp”

### 2.1. Deduplication: loại bỏ những bản sao của cùng một alert

Deduplication xử lý những thông báo lặp về **cùng một điều kiện giám sát**, chẳng hạn alert \`checkout_5xx_high\` bị gửi lại bởi retry hoặc lặp mỗi phút khi điều kiện vẫn còn vi phạm.

- Có thể dựa trên **alert ID gốc** hoặc **fingerprint** tạo từ các thuộc tính ổn định như rule, dịch vụ, vùng, resource và tập nhãn quan trọng.
- Hệ thống giữ một alert đang hoạt động và cập nhật \`last_seen_at\`, \`occurrence_count\`, thời điểm đổi severity hoặc giá trị metric gần nhất.
- Không xem tất cả notification lặp là các incident mới; cũng không xóa thời điểm tín hiệu đầu tiên.

Ví dụ: cùng rule \`checkout_5xx_high\`, vùng A, deployment \`checkout-api\` phát 12 lần trong 6 phút. Nếu đây là **cùng điều kiện chưa được giải quyết**, việc dedup tạo một alert duy nhất với lịch sử 12 lần quan sát là hợp lý.

### 2.2. Grouping/correlation: liên kết những alert khác nhau có liên hệ vận hành

Correlation xem xét **nhiều tín hiệu không trùng nhau**: 5xx tăng, latency cao, queue tăng và lỗi cổng thanh toán. Nếu chúng cùng mô tả một đợt ảnh hưởng, các tín hiệu được gắn vào **một incident**, giúp IC điều phối một mục tiêu phục hồi.

Tín hiệu tương quan có thể đến từ **cùng dịch vụ** hoặc **các dịch vụ có quan hệ phụ thuộc**, ví dụ checkout phụ thuộc payment-gateway và order-worker.

### 2.3. Linking: giữ quan hệ nhưng không nhất thiết gộp thành một incident

Không phải mọi cảnh báo hoặc incident có liên quan đều phải dùng một ID. Hai vùng chịu ảnh hưởng độc lập vì cùng nhà cung cấp có thể có các yêu cầu phục hồi, chính sách truyền thông hoặc IC khác nhau. Khi đó có thể:

- Liên kết nhiều incident đến một **parent incident / tình trạng dependency chung**.
- Lưu \`related_incident_ids\` và mô tả dạng quan hệ: \`suspected_common_dependency\`, \`same_change\`, \`possible_duplicate\`.
- Giữ trách nhiệm, severity, người dùng và timeline riêng cho từng đợt; chỉ gộp hẳn sau khi đã có đủ bằng chứng và chính sách cho phép.

**Deduplication giảm bản sao; correlation giảm phân mảnh của cùng một sự cố; linking bảo toàn quan hệ giữa các hồ sơ vẫn cần xử lý riêng.**

## 3. Khi nào nhiều alert thực sự thuộc một incident?

Quyết định nên xét **nhiều loại tín hiệu cùng lúc**, không chọn một trường như \`service_name\` hoặc khoảng cách thời gian làm tiêu chí duy nhất.

| Tiêu chí | Dấu hiệu ủng hộ một incident | Lưu ý hoặc lý do không nên vội gộp |
|---|---|---|
| **Tác động người dùng** | Cùng luồng checkout thất bại, cùng nhóm người dùng và cửa sổ tác động. | Cùng tên dịch vụ không đồng nghĩa cùng đợt lỗi. |
| **Thời gian** | Các alert khởi phát gần nhau hoặc có mô hình lan truyền hợp lý. | Hai lỗi độc lập có thể xảy ra đúng cùng một phút. |
| **Đường phụ thuộc** | 5xx checkout tăng sau timeout ở payment-gateway; queue order-worker tăng sau checkout retry. | Quan hệ topo chỉ nêu khả năng lan truyền, chưa chứng minh nhân quả. |
| **Triệu chứng và xu hướng** | Nhiều biểu đồ cùng thay đổi sau một sự kiện, rồi cùng cải thiện khi giảm thiểu. | Các tín hiệu chung như CPU cao dễ gây gộp sai. |
| **Thay đổi gần đây** | Một deploy/config/feature flag tác động nhiều thành phần trong cùng đường xử lý. | “Có deploy” chỉ là tương quan thời gian, không đủ kết luận root cause. |
| **Phạm vi và vùng** | Cùng khu vực, tenant, cluster hoặc request path chịu ảnh hưởng. | Vùng A và B có thể mắc hai lỗi độc lập; một dependency chung cũng có thể ảnh hưởng nhiều vùng. |
| **Điều phối và khôi phục** | Cần một IC, một mục tiêu khôi phục, cùng biện pháp giảm thiểu hoặc phối hợp chặt. | Nếu có hai việc ứng phó độc lập với mức độ ảnh hưởng khác nhau, có thể cần hai incident liên kết. |
| **Chứng cứ phản bác** | Không có dữ liệu cho thấy hai vấn đề độc lập. | Thiếu dữ liệu không chứng minh có cùng nguyên nhân; phải ghi mức chắc chắn. |

Một cách diễn đạt có thể dùng trong triage là: **“Các alert này có đủ bằng chứng cùng mô tả một đợt ảnh hưởng đang được xử lý chung không?”**. Không nên hỏi “chúng có cùng root cause không?” như điều kiện bắt buộc, vì nguyên nhân thường chưa rõ khi incident mới bắt đầu.

### Phân biệt tương quan và quan hệ nhân quả

Nếu latency và CPU cùng tăng sau deploy, ta mới biết chúng **đồng biến**, chưa biết CPU cao gây latency hay một dependency chậm làm ứng dụng giữ kết nối lâu, dẫn đến CPU tăng. Có thể gắn cả hai vào incident để điều tra, nhưng phần \`correlation_reason\` cần ghi “cùng cửa sổ và luồng dịch vụ, đang xác minh” thay vì “đã xác nhận CPU gây lỗi”.

**Có thể gộp về mặt điều phối trước khi tìm ra root cause**, miễn là mức chắc chắn được lưu rõ và có cách **tách lại** nếu bằng chứng mới cho thấy hai vấn đề độc lập.

## 4. Cảnh báo nào là chính, cảnh báo nào là triệu chứng?

Một incident có thể có các nhóm nguồn:

| Loại tín hiệu | Vai trò trong điều tra | Ví dụ |
|---|---|---|
| **User-impact/SLI alert** | Thể hiện trực tiếp mục tiêu phục vụ đang bị vi phạm; thường có trọng số cao khi đánh severity. | Checkout success rate giảm, tỷ lệ 5xx tăng, latency p95 vượt SLO. |
| **Dependency alert** | Gợi ý thành phần bên ngoài hoặc nội bộ đang suy giảm. | Payment provider timeout, database connection pool hết khả dụng. |
| **Infrastructure alert** | Cho biết triệu chứng tài nguyên, giúp truy dấu đường lỗi. | Pod restart, CPU saturation, disk pressure. |
| **Async/background alert** | Chỉ ra hậu quả dây chuyền ít thấy trên API. | Queue lag tăng, dead-letter tăng, job bị retry quá nhiều. |
| **Change event** | Bối cảnh về thời điểm triển khai, feature flag, cấu hình. | Deploy checkout 09:58, bật retry policy 10:00. |
| **Customer report** | Bằng chứng thực tế, có thể phát hiện trước monitoring. | Ticket “thanh toán bị trừ tiền nhưng đơn chưa xác nhận”. |

Nên chọn **primary impact** dựa trên **ảnh hưởng khách hàng/nghiệp vụ**, không dựa trên cảnh báo nào ồn nhất. Cảnh báo CPU có thể bật trước, nhưng headline incident vẫn nên là “Thanh toán thất bại tại vùng A”, nếu đó là điều người dùng đang gặp.

Nếu chỉ có một tín hiệu hạ tầng nhưng rủi ro mất dữ liệu cao, vẫn có thể declare incident theo tiêu chí rủi ro. Tác động người dùng hiện tại và nguy cơ phải được mô tả riêng.

## 5. Cấu trúc dữ liệu liên kết cảnh báo với incident

Thiết kế dữ liệu tốt cần hỗ trợ **nhiều cảnh báo, nhiều nguồn và lịch sử thay đổi quyết định**, mà không mất dấu cảnh báo riêng lẻ.

### 5.1. Dữ liệu tối thiểu của một alert

~~~yaml
alert_id: alert-9f32
source: monitoring
rule_id: checkout_success_rate_low
fingerprint: 'checkout_success_rate_low|checkout|region-a'
service: checkout
environment: production
region: region-a
labels:
  team: payments
  payment_method: card
first_fired_at: '2026-12-01T10:02:00+07:00'
last_seen_at: '2026-12-01T10:05:00+07:00'
status: firing
summary: 'Tỷ lệ thanh toán thành công xuống dưới ngưỡng'
metric_reference: 'Dashboard/SLI checkout theo khu vực'
~~~

Các giá trị là **ví dụ học tập**, không phải cấu hình mặc định của công cụ giám sát. Alert cần có **ID riêng từ nguồn** nếu có; fingerprint nên được tính từ các nhãn có ý nghĩa ổn định. Không đưa những giá trị thay đổi mỗi lần phát như timestamp hoặc request ID vào fingerprint, vì sẽ khiến một alert trở thành vô số bản ghi “mới”.

Tương tự, fingerprint quá thô như \`service=checkout\` sẽ gộp lỗi ở nhiều vùng và luồng nghiệp vụ thành một cảnh báo, làm mất thông tin có thể quyết định severity.

### 5.2. Bản ghi liên kết, tách khỏi alert gốc

~~~yaml
incident_id: INC-2026-061
service_impact: 'Checkout thất bại tại vùng A'
workflow_state: RESPONDING
severity: SEV2
incident_commander: 'IC ca truc'
impact_started_at: '2026-12-01T10:01:00+07:00'
detected_at: '2026-12-01T10:02:00+07:00'
declared_at: '2026-12-01T10:06:00+07:00'
related_alerts:
  - alert_id: alert-9f32
    role: primary_user_impact
    relation: confirmed_same_incident
    linked_at: '2026-12-01T10:06:00+07:00'
  - alert_id: alert-b514
    role: dependency_symptom
    relation: suspected_same_incident
    linked_at: '2026-12-01T10:07:00+07:00'
  - alert_id: alert-c203
    role: async_consequence
    relation: suspected_same_incident
    linked_at: '2026-12-01T10:09:00+07:00'
~~~

Gắn alert vào incident **không được thay đổi \`first_fired_at\` của alert**. Một liên kết nên có \`linked_at\`, \`linked_by\` (người hay rule), lý do và mức chắc chắn; nếu rút lại liên kết, lưu **sự kiện unlink** có lý do, thay vì xóa lịch sử.

### 5.3. Mối liên hệ có thể thay đổi theo điều tra

Trường \`relation\` có thể dùng các giá trị rõ nghĩa, chẳng hạn:

- \`confirmed_same_incident\`: bằng chứng đủ để điều phối như một đợt ảnh hưởng.
- \`suspected_same_incident\`: có tín hiệu phù hợp nhưng chưa xác minh đủ.
- \`related_dependency\`: liên quan về phụ thuộc, chưa khẳng định thuộc cùng đợt.
- \`independent_incident\`: đã có bằng chứng hai vấn đề độc lập, cần tách/điều phối riêng.

Những trạng thái này là **ví dụ thiết kế schema**, cần thống nhất enum và tiêu chí trong hệ thống thật. Nếu chưa chắc, dùng “suspected” cùng owner và mốc đánh giá lại; **đừng giả lập sự chắc chắn**.

## 6. Thuật toán triage và correlation theo nhiều lớp

Một quy trình vận hành thường đi qua các lớp sau:

1. **Nhận alert:** chuẩn hóa ID, service, region, môi trường, timestamp và nguồn; giữ bản gốc.
2. **Dedup bản sao:** nếu cùng alert fingerprint và vòng đời đang firing, cập nhật bản ghi thay vì page lại vô hạn.
3. **Tìm incident ứng viên:** dựa trên phạm vi dịch vụ, topology phụ thuộc, tác động người dùng, thời gian và liên kết thay đổi.
4. **Kiểm tra điều kiện loại trừ:** khác phạm vi dữ liệu, khác kênh khôi phục, đã chứng minh nguyên nhân độc lập hoặc nằm ngoài ranh giới được phép chia sẻ.
5. **Chấm mức tin cậy:** tự động gắn khi điều kiện rõ ràng; trường hợp mơ hồ chuyển cho on-call/IC xác nhận.
6. **Liên kết và cập nhật:** ghi sự kiện, giữ alert gốc, tính lại ảnh hưởng/severity, điều chỉnh phân công và thông tin chung.
7. **Theo dõi, tách hoặc mở incident mới:** khi bằng chứng đổi, xử lý ngay mà vẫn giữ audit trail.

~~~mermaid
flowchart TD
    A["Alert hoặc phản ánh mới"] --> B["Chuẩn hóa ID, nhãn, nguồn và thời gian"]
    B --> C{"Bản sao của alert đang hoạt động?"}
    C -->|"Có"| D["Cập nhật alert hiện có và lịch sử"]
    C -->|"Không"| E["Tạo alert record riêng"]
    D --> F["Tìm incident có liên quan"]
    E --> F
    F --> G{"Có candidate và điều kiện phù hợp?"}
    G -->|"Có, đủ bằng chứng"| H["Liên kết vào incident; lưu lý do"]
    G -->|"Mơ hồ"| I["On-call / IC đánh giá"]
    G -->|"Không"| J["Triage riêng; declare nếu đủ ngưỡng"]
    I -->|"Cùng đợt"| H
    I -->|"Độc lập"| J
    H --> K["Cập nhật tác động, severity, owner và timeline"]
    J --> L["Incident mới hoặc event không cần declare"]
    K --> M["Tiếp tục kiểm chứng, có thể unlink/split"]
~~~

### Những trường hợp nên ưu tiên con người quyết định

- Nhiều dịch vụ cùng suy giảm nhưng chỉ **nghi ngờ** một dependency chung.
- Hai alert có thời gian gần nhau nhưng tác động tới **nhóm người dùng/tenant khác nhau**.
- Một trong các alert liên quan **tính toàn vẹn dữ liệu, bảo mật hoặc rủi ro nghiêm trọng**, cần chính sách chuyên biệt.
- Có incident cũ đã **RESOLVED/CLOSED**; cần phân biệt tái phát cùng đợt với ảnh hưởng mới.
- Nhóm khác đã nhận trách nhiệm hoặc đang có hai IC điều phối độc lập.

Tự động hóa nên giúp **đề xuất nhóm hợp lý và giảm page trùng**. Với những quyết định có thể che mất tác động, tốt hơn là liên kết tạm với nhãn \`suspected\` và để IC xác nhận.

## 7. Cửa sổ thời gian và tuổi thọ nhóm

Khoảng cách thời gian là một tín hiệu hữu ích nhưng **không đủ một mình**. Cần phân biệt ít nhất ba loại:

| Khoảng thời gian | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| **Dedup window** | Các bản phát lại của cùng điều kiện đang firing được cập nhật trên một alert. | Một rule tiếp tục firing trong 10 phút. |
| **Correlation lookback** | Thời gian tìm các alert/incident liên quan khi tín hiệu mới đến. | Xét các alert trong 15 phút vừa qua và dependency graph. |
| **Incident episode/window** | Khoảng một đợt ảnh hưởng và thời gian xác minh ổn định; dùng cho tái phát và đóng. | Reopen trước khi CLOSED nếu cùng đợt chưa ổn định. |

Các số **10 và 15 phút chỉ là ví dụ**, cần hiệu chỉnh theo chu kỳ sampling, SLO, topology và đặc tính nghiệp vụ. Hệ thống thanh toán đồng bộ có thể phát nhiều alert trong vài phút; xử lý batch theo giờ cần khoảng nhìn khác. Một alert queue tăng muộn 30 phút vẫn có thể là hậu quả của cùng incident, dù vượt correlation lookback mặc định.

**Không tạo incident mới chỉ vì correlation window đã hết** nếu có bằng chứng nó tiếp tục mô tả đợt ảnh hưởng đang xử lý. Ngược lại, hai incident cách nhau 2 phút vẫn nên tách nếu chứng cứ cho thấy độc lập.

### Dùng thời gian sự kiện, không chỉ thời gian nhận

Một alert có thể được gửi muộn do network/paging outage. Nên lưu:

- \`event_at\` hoặc \`first_fired_at\`: khi điều kiện phát sinh trong nguồn.
- \`ingested_at\`: khi pipeline correlation nhận bản ghi.
- \`linked_at\`: khi alert được liên kết với incident.
- \`impact_started_at\`: khi tác động người dùng thực sự bắt đầu, có thể ước lượng.
- \`declared_at\`: khi IC/hệ thống chính thức công bố incident.

Không dùng \`linked_at\` để thay cho \`detected_at\` hoặc \`impact_started_at\`. Nếu alert đến muộn, nó có thể giúp **hiệu chỉnh timeline có giải thích**, chứ không ghi đè mốc đã lưu một cách im lặng.

## 8. Severity, paging và ownership khi gom cảnh báo

### 8.1. Một incident có một đầu mối điều phối

Khi gắn nhiều alert vào một incident, cần chỉ định **Incident Commander** hoặc người tạm nhận vai trò, cùng Technical Lead/SME của từng dịch vụ, Communications Lead và người giữ timeline nếu quy mô sự cố yêu cầu.

Các alert có thể thuộc các đội khác nhau, nhưng điều đó không bắt buộc mở nhiều incident. Ví dụ đội checkout, payment-platform và messaging cùng tham gia giải quyết một lỗi thanh toán; IC thống nhất mục tiêu phục hồi, phân công kỹ thuật theo workstream và giữ một nhịp thông báo.

Nếu có hai nhóm khách hàng độc lập, hai luồng khôi phục khác nhau hoặc rủi ro cần chỉ huy riêng, nên cân nhắc **incident liên kết có IC riêng**. Quyết định dựa trên khả năng điều phối hữu hiệu, không phải muốn làm nhỏ số ticket.

### 8.2. Không tính severity bằng số lượng alert

Mười cảnh báo cùng một triệu chứng không nhất thiết là SEV1; một alert duy nhất về mất tính toàn vẹn dữ liệu có thể rất nghiêm trọng. Khi correlation thay đổi phạm vi, severity cần được **đánh giá lại theo ảnh hưởng**:

| Yếu tố | Bằng chứng |
|---|---|
| Số/tỷ lệ người dùng thực tế bị ảnh hưởng | Tỷ lệ giao dịch thất bại, số khách hàng, vùng, tenant. |
| Chức năng cốt lõi và SLO | Checkout, login, khả dụng, độ trễ, dữ liệu đúng. |
| Rủi ro tính toàn vẹn và an toàn | Ghi trùng tiền, mất dữ liệu, ảnh hưởng bảo mật. |
| Xu hướng lan rộng hoặc kéo dài | Lỗi tăng theo vùng, retry làm lan sang dependency khác. |
| Khả năng giảm thiểu | Có tuyến dự phòng, rollback an toàn hoặc workaround không? |

Alert được thêm vào có thể cho thấy phạm vi ảnh hưởng rộng hơn dự kiến và cần nâng severity, huy động SME hoặc đổi chiến lược truyền thông. Ngược lại, dedup 100 notification không phải lý do tự hạ severity.

### 8.3. Giảm alert storm mà không mất khả năng nhận biết

Trong cùng incident, có thể gom hoặc tạm giảm **notification trùng lặp** sau khi người phụ trách đã acknowledge. Nhưng phải bảo đảm:

1. **Alert nguồn vẫn được ghi nhận và hiển thị**; không xóa bằng chứng.
2. **Có trang incident/timeline tập trung** với danh sách tín hiệu mới và những thay đổi quan trọng.
3. **Điều kiện nâng severity, tác động mới hoặc rủi ro dữ liệu** vẫn có cơ chế page/escalation riêng.
4. **Owner được thông báo khi xuất hiện triệu chứng bất thường** không khớp nhóm hiện có.
5. **Có thời điểm hết hiệu lực và cách hủy suppress** khi incident thay trạng thái hoặc có tái phát.

Silence tất cả alert của một service cho đến khi CLOSED có thể che mất một lỗi thứ hai nghiêm trọng. Nên giảm page **theo quan hệ được xác nhận và chính sách cảnh báo**, không suppress vô điều kiện cả namespace hoặc cluster.

## 9. Tình huống xuyên suốt: một đợt lỗi, nhiều cảnh báo

Giả định hệ thống checkout gọi payment-gateway, ghi đơn vào order-worker và gửi biên nhận bất đồng bộ. Lúc 10:00 có một thay đổi cấu hình retry tại payment-gateway. Các thời điểm và giá trị dưới đây chỉ để minh họa.

| Giờ (UTC+07:00) | Tín hiệu/sự kiện | Đánh giá correlation |
|---|---|---|
| **10:00** | Cấu hình retry của payment-gateway thay đổi. | Change event, bối cảnh để điều tra; **chưa phải bằng chứng nguyên nhân**. |
| **10:01** | Checkout success rate bắt đầu giảm, khoảng 18% giao dịch thất bại. | Mốc ảnh hưởng ước lượng từ dữ liệu nghiệp vụ. |
| **10:02** | Alert A: \`checkout_success_rate_low\` tại vùng A. | Alert tác động chính, ứng viên khởi tạo incident. |
| **10:03** | Alert B: \`checkout_http_5xx_high\`; cùng luồng thanh toán. | Liên kết vào incident vì cùng phạm vi, thời gian và user journey. |
| **10:04** | Alert C: \`checkout_latency_p95_high\`. | Liên kết tạm; có thể là triệu chứng của timeout. |
| **10:05** | Alert D: \`payment_gateway_timeout\` tăng. | Liên kết do dependency của checkout, ghi quan hệ đang xác minh. |
| **10:06** | IC công bố \`INC-2026-061\`, SEV2, phân vai và kênh điều phối. | Một incident thống nhất cho ảnh hưởng checkout vùng A. |
| **10:08** | Alert E: \`order_queue_age_high\` do retry và giao dịch treo tăng. | Liên kết như hậu quả bất đồng bộ, cần kiểm tra backlog trước recovery. |
| **10:09** | Alert F: \`payment_gateway_timeout\` lại firing 3 lần. | **Dedup cùng alert D**, tăng occurrence/last_seen; không tạo ba incident. |
| **10:10** | Ticket G: khách hàng bị trừ tiền nhưng đơn chưa xác nhận. | Bổ sung bằng chứng tác động nghiệp vụ và yêu cầu kiểm tra dữ liệu. |
| **10:12** | Alert H: \`search_index_lag\` ở dịch vụ search độc lập, vừa deploy lúc 10:11. | **Không tự gộp** dù gần thời gian; triage riêng, có thể là incident khác. |
| **10:16** | Technical Lead khoanh vùng timeout trong nhánh retry mới. | Ghi giả thuyết đã có bằng chứng; vẫn giữ trạng thái ứng phó. |
| **10:20** | Rollback cấu hình retry; 5xx giảm nhưng queue còn tồn. | Mitigated một phần; chưa đủ điều kiện resolved. |
| **10:27** | Queue giảm về ngưỡng, synthetic checkout và đối soát thành công. | Bắt đầu/tiếp tục Monitoring theo tiêu chí dịch vụ. |
| **10:47** | Đủ cửa sổ ổn định và xác minh các phân đoạn từng lỗi. | IC ghi nhận Recovered/Resolved. |
| **10:55** | Thông báo phục hồi, bàn giao postmortem và hành động sửa runbook. | Closed theo quy trình. |

### Vì sao A–E cùng incident?

Các alert cùng xuất hiện quanh một đợt checkout thất bại, liên kết qua đường gọi checkout → payment-gateway → order-worker và phản ánh **một mục tiêu khôi phục là thanh toán thành công, đơn hàng đúng**. IC có thể điều phối rollback retry và xử lý queue trong cùng một timeline. Tuy nhiên, tại 10:05 chưa đủ để khẳng định chắc chắn retry là root cause; điều đó phải được đối chiếu sau.

### Vì sao H không được tự động gộp?

Search lag xuất hiện cùng phút nhưng thuộc **luồng nghiệp vụ khác** và có thay đổi riêng. Chỉ gộp vì \`environment=production\` hoặc “trong 15 phút” sẽ có nguy cơ bỏ qua một sự cố tìm kiếm độc lập. Đội vẫn có thể tạo một bản ghi **cần đánh giá** và liên kết tham khảo khi có căn cứ, không tự kéo H vào incident checkout.

### Điều gì xảy ra nếu gộp sai?

Giả sử sau điều tra phát hiện Alert E về queue là hậu quả của một lỗi scheduler hoàn toàn khác, không liên quan timeout checkout. Scribe/IC cần:

1. Ghi **sự kiện bỏ liên kết** E khỏi \`INC-2026-061\`, có lý do và bằng chứng.
2. Triage ảnh hưởng scheduler, declare incident mới nếu đạt ngưỡng.
3. Liên kết hai incident theo quan hệ “được phát hiện đồng thời” nếu có ích; không giữ sai trong cùng mục tiêu phục hồi.
4. Điều chỉnh mức ảnh hưởng/timeline và thông tin stakeholder nếu điều đó làm thay đổi kết luận trước.

Quyết định gộp ban đầu không nhất thiết sai về mặt quy trình nếu lúc đó bằng chứng hợp lý và đội đã ghi mức chắc chắn. **Việc cập nhật theo bằng chứng mới là một phần vận hành tốt**, không phải lý do để xóa vết các quyết định trước đó.

## 10. Mẫu runbook xử lý nhiều alert cùng lúc

Khi hệ thống paging gửi một loạt cảnh báo, người trực có thể sử dụng trình tự sau:

### Bước 1: Xác định tác động quan trọng nhất

Hỏi: Người dùng mất chức năng gì, dịch vụ và vùng nào, dữ liệu có nguy cơ sai không? Ưu tiên **SLI và kết quả nghiệp vụ**; đừng bắt đầu từ alert phát nhiều lần nhất.

### Bước 2: Lập danh sách alert cùng nguồn và thời điểm

Ghi alert ID, rule, service, region, \`first_fired_at\`, \`last_seen_at\`, trạng thái và link tới dashboard. Kiểm tra bản sao/retry để dedup mà không làm mất tín hiệu mới.

### Bước 3: Xác định ứng viên chung incident

Đối chiếu luồng nghiệp vụ, dependency graph, thay đổi gần đây, thời gian và phạm vi. Nếu có bằng chứng đủ để phối hợp dưới một mục tiêu phục hồi, đề xuất chung incident; nếu mơ hồ, đánh dấu **suspected relation**.

### Bước 4: Công bố và phân vai

Nếu tác động đạt ngưỡng incident, công bố sớm theo chính sách; lập ID, severity tạm thời, chỉ định IC và Technical Lead/SME, nhịp truyền thông. **Không đợi tìm được root cause để nhóm các alert vận hành.**

### Bước 5: Liên kết có kiểm toán

Gắn alert ID vào incident; ghi ai/cơ chế nào liên kết, khi nào, vì sao, mức chắc chắn. Chỉ giảm thông báo trùng, vẫn giữ các đường cảnh báo về tác động mới hoặc severity tăng.

### Bước 6: Điều tra và giảm thiểu

Đặt giả thuyết, chọn hành động có thể đảo ngược và tiêu chí thành công. Khi một alert mới đến, hỏi nó có thay đổi phạm vi tác động, giả thuyết, nhóm phụ trách hay mức severity không.

### Bước 7: Xác minh phục hồi trên mọi nhánh bị ảnh hưởng

Một alert \`checkout_5xx_high\` đã resolved **không đủ** để đóng incident nếu queue age vẫn cao, giao dịch chưa đối soát hoặc một tenant còn lỗi. Xác nhận điều kiện phục hồi trên các luồng chính và hậu quả dây chuyền, theo cửa sổ ổn định phù hợp.

### Bước 8: Đóng và học từ việc gộp

Ghi timeline alert đến, alert được gắn/tách, lý do, những gì bị bỏ sót và các lần notification/escalation. Giao action item để tinh chỉnh rule, topology, grouping, runbook và diễn tập.

## 11. Mô hình tự động hóa minh họa

Đoạn sau chỉ là **YAML thiết kế quy tắc**, không phải cấu hình có thể dùng trực tiếp với Prometheus Alertmanager, PagerDuty hay một sản phẩm cụ thể:

~~~yaml
alert_correlation_policy:
  environment: production
  duplicate_identity:
    keys: [source, rule_id, service, environment, region, resource_key]

  candidate_lookup:
    lookback_minutes: 15
    require_one_of:
      - same_user_journey_and_scope
      - verified_dependency_relation
      - same_change_with_supporting_evidence
    do_not_merge_when:
      - confirmed_independent_impact
      - incompatible_incident_ownership
      - prohibited_data_access_boundary

  actions:
    high_confidence: link_with_audit
    uncertain: request_on_call_review
    no_candidate: triage_for_new_incident

  notification_policy:
    deduplicate_repeated_pages: true
    preserve_original_alert_events: true
    always_escalate:
      - material_customer_impact_increase
      - data_integrity_risk
      - new_critical_security_signal
~~~

Giá trị 15 phút và các tên rule chỉ là gợi ý để hiểu cách xây policy. **Trong triển khai thật**, cần định nghĩa đầy đủ ngưỡng, quyền quyết định, khả năng kiểm tra các quan hệ dependency và các ngoại lệ. Với sự cố liên quan an ninh hoặc dữ liệu nhạy cảm, phải tôn trọng quy trình chuyên biệt và quyền truy cập; cơ chế gom không được làm lộ chi tiết giữa các đội/tenant không có quyền.

### Pseudocode cho một alert mới

~~~text
handle_alert(alert_event):
    alert = normalize_and_store_original(alert_event)

    if is_duplicate_of_active_alert(alert):
        update_last_seen_and_count(alert)
    else:
        create_alert_record(alert)

    candidates = find_active_incidents(
        service=alert.service,
        related_dependencies=alert.topology,
        user_impact=alert.impact_scope,
        time_window=policy.correlation_lookback
    )

    decision = correlate_with_evidence(alert, candidates)

    if decision == CONFIRMED_SAME_INCIDENT:
        link_alert_with_reason_and_actor(alert, decision.incident)
    else if decision == UNCERTAIN:
        request_on_call_review(alert, candidates)
    else:
        triage_as_independent_signal(alert)

    reevaluate_impact_and_severity_if_needed()
    preserve_escalation_for_new_critical_effects()
~~~

Mẫu này cố ý không dùng “cùng thời gian” làm điều kiện quyết định cuối. Đối với sự cố nghiêm trọng, việc page đúng người và triển khai ứng phó phải diễn ra ngay khi đạt tiêu chí, không chờ một thuật toán correlation hoàn tất.

## 12. Những lỗi triển khai thường gặp và cách phòng ngừa

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Một alert firing nhiều lần tạo nhiều incident. | Alert storm, paging quá tải, trùng IC và kênh liên lạc. | Dedup bằng ID/fingerprint ổn định, giữ occurrence và timeline. |
| Chỉ gộp theo thời gian. | Hai lỗi độc lập bị nhập làm một, tác động bị che giấu. | Dùng thêm user journey, dependency và phạm vi; giữ đường tách. |
| Chỉ gộp theo service. | Lỗi login và thanh toán trên cùng ứng dụng trở thành một incident vô nghĩa. | Phân biệt luồng nghiệp vụ, nhóm người dùng và biện pháp khôi phục. |
| Chỉ gộp khi đã biết root cause. | Delay triage và Incident Command trong giai đoạn khẩn cấp. | Cho phép correlation vận hành với mức chắc chắn rõ, điều chỉnh sau. |
| Xóa alert con sau khi group. | Mất nguồn, thời điểm, độ phủ phục hồi và dữ liệu postmortem. | Lưu alert nguyên bản, bảng liên kết và audit event. |
| Lấy severity theo alert “đỏ nhất”. | Sai mức huy động, không phản ánh tác động người dùng. | Đánh giá severity ở cấp incident dựa vào impact và rủi ro. |
| Silence toàn bộ service khi có incident. | Không phát hiện lỗi thứ hai hoặc ảnh hưởng mới nghiêm trọng. | Chỉ giảm thông báo trùng; giữ escalation cho nguy cơ mới. |
| Mọi alert hết firing là resolved. | Queue, dữ liệu hoặc tenant ít lưu lượng vẫn lỗi. | Check nghiệp vụ end-to-end, backlog, SLI theo phân đoạn và độ ổn định. |
| Gộp mà không xác định owner. | Nhiều nhóm tự sửa, không có IC điều phối. | Một IC, nhiều technical workstream với người phụ trách rõ. |
| Không thể unlink/split. | Hồ sơ sai tồn tại mãi, thống kê và truyền thông bị méo. | Ghi quyết định tách với actor, thời điểm, bằng chứng; link incident mới. |
| Dùng dữ liệu nhãn không ổn định làm fingerprint. | Dedup không hoạt động, sinh vô số alert giả mới. | Chọn thuộc tính định danh ổn định, quản lý vòng đời firing/resolved. |

## 13. Đo chất lượng correlation, không chạy theo số lượng incident thấp

Mục tiêu là **giảm nhiễu và cải thiện tốc độ khôi phục** mà không bỏ sót sự cố độc lập. Các chỉ số gợi ý:

| Chỉ số | Đo điều gì | Cách tránh ngộ nhận |
|---|---|---|
| **Duplicate notifications per active alert** | Mức độ page lặp khi cùng điều kiện firing. | Giảm page không được làm mất escalation thật. |
| **Alerts per incident** | Độ tập trung của nhiều tín hiệu vào một hồ sơ. | Cao hơn không tự động tốt: có thể đã over-merge. |
| **Time to first actionable incident** | Từ tín hiệu có ý nghĩa tới thời điểm người chịu trách nhiệm điều phối. | Dùng quy ước rõ về phát hiện, acknowledgment và declare. |
| **False merge rate** | Tỷ lệ quyết định liên kết sau đó phải tách vì độc lập. | Cần audit và quy ước đánh giá; thấp giả nếu không ai được phép unlink. |
| **Missed grouping rate** | Những incident cùng đợt đáng ra phối hợp chung nhưng bị tách. | Đánh giá postmortem, không chỉ nhìn số ID. |
| **Escalation misses after grouping** | Ảnh hưởng mới/severity tăng nhưng bị suppress nên không page. | Đây là tín hiệu rủi ro quan trọng hơn số notification tiết kiệm. |
| **Recovery verification completeness** | Tỷ lệ incident có kiểm tra đủ SLI, nghiệp vụ, queue, dữ liệu. | Đủ điều kiện phục hồi quan trọng hơn tất cả alert đã xanh. |

Một mục tiêu kiểu “giảm 50% incident” dễ tạo động lực gộp quá mức và làm méo báo cáo. Tốt hơn là đo **độ chính xác correlation, tiếng ồn paging, thời gian điều phối và khả năng phát hiện tác động mới**.

### Ví dụ tính mức giảm paging

Trong một đợt lỗi, sáu rule tạo tổng cộng 30 notification trong 10 phút. Khi dedup đúng, hệ thống có thể giữ **sáu alert gốc** và giảm các page lặp; khi correlation, sáu alert có thể được gắn vào **một incident**. Nếu sau tối ưu chỉ còn 5 notification cần người trực xử lý, mức giảm notification so với trước là:

~~~text
(30 - 5) / 30 * 100% = 83,3%
~~~

Điều này **không có nghĩa đã giảm 83,3% ảnh hưởng dịch vụ**, cũng không chứng minh correlation đúng. Cần kiểm tra đồng thời xem các tín hiệu quan trọng vẫn được chuyển đến đúng người và incident độc lập không bị che khuất.

## 14. Truyền thông và postmortem khi có nhiều alert

Khách hàng thường không cần thấy từng rule nội bộ. Thông báo nên tổng hợp **tác động thực**, trạng thái ứng phó và mốc cập nhật:

> **10:08 — Đang điều tra.** Chúng tôi ghi nhận một phần giao dịch thanh toán tại vùng A thất bại hoặc xử lý chậm. Các tín hiệu trên API, cổng thanh toán và hàng đợi đang được nhóm kỹ thuật điều tra trong một sự cố điều phối chung. Chưa xác nhận nguyên nhân cuối cùng; cập nhật tiếp lúc 10:20.

> **10:28 — Đang theo dõi.** Biện pháp điều chỉnh cấu hình đã làm tỷ lệ thanh toán lỗi giảm rõ rệt. Chúng tôi tiếp tục kiểm tra giao dịch đầu-cuối, xử lý đơn tồn và độ ổn định trước khi xác nhận phục hồi; cập nhật lúc 10:45.

Đừng nói “sáu hệ thống đều hỏng” chỉ vì có sáu alert. Ngược lại, nếu nhiều dịch vụ thật sự chịu ảnh hưởng, phải mô tả phạm vi và cập nhật severity phù hợp.

Trong postmortem không đổ lỗi, hãy hỏi:

1. Alert nào **phát hiện tác động đầu tiên**, alert nào đến muộn, alert nào chỉ là bản sao?
2. Correlation được quyết định theo bằng chứng nào, có những giả thuyết nào lúc đó?
3. Alert nào giúp phát hiện **phạm vi mở rộng, nguy cơ dữ liệu hoặc backlog**, và nó có được nâng ưu tiên đúng không?
4. Có alert độc lập bị gộp nhầm hoặc alert cùng đợt bị xử lý như incident riêng không?
5. Thông báo nào bị suppress; việc suppress có làm chậm escalation hoặc phát hiện tái phát không?
6. Runbook, dependency map, SLI, cơ chế dedup và diễn tập cần thay đổi gì?

Hành động cải tiến nên có **owner, thời hạn và kiểm thử có thể kiểm chứng**, ví dụ thêm nhãn \`user_journey\` vào alert, bổ sung rule tránh gộp giữa tenant có phân quyền khác nhau, hoặc chạy diễn tập hai lỗi độc lập cùng thời điểm để bảo đảm thuật toán không over-merge.

## 15. Bài tập thực hành và đáp án

### Bài 1: Dedup hay correlation?

Alert \`checkout_5xx_high\` cho vùng A firing lại 20 lần trong 5 phút. Cùng lúc xuất hiện alert \`checkout_latency_high\`. Có bao nhiêu loại thao tác?

**Đáp án:** Các lần gửi lại của cùng điều kiện \`checkout_5xx_high\` cần **dedup** thành một alert có lịch sử/counter. \`checkout_latency_high\` là **alert khác**; nếu nó phản ánh cùng đợt ảnh hưởng thì **correlate** cả hai vào một incident. Cần kiểm tra phạm vi và bằng chứng, không coi hai rule khác nhau là bản sao.

### Bài 2: Cùng thời gian nhưng khác nghiệp vụ

Lúc 13:00 checkout lỗi 15% tại vùng A. Lúc 13:02 search index lag tăng do một deploy search độc lập. Hai alert đều production và cùng cluster. Có nên tự gộp?

**Đáp án:** **Không tự động gộp.** Cùng thời gian/cluster chưa đủ. Cần xem luồng nghiệp vụ, dependency, ảnh hưởng và bằng chứng. Nếu không có quan hệ đủ mạnh, triage thành **hai incident hoặc một incident và một event độc lập** theo ngưỡng; có thể liên kết tham khảo nếu sau này thấy một nguyên nhân chung.

### Bài 3: Gộp khiến severity tăng

Một incident ban đầu ảnh hưởng checkout của 5% người dùng. Alert mới cho thấy các giao dịch ví điện tử bị lỗi 100% tại một vùng lớn hơn. Alert liên quan đến cùng dependency. Có được chỉ thêm alert rồi giữ nguyên severity?

**Đáp án:** Phải **đánh giá lại severity theo ảnh hưởng thực tế**. Có thể giữ chung incident nếu đây là cùng đợt cần điều phối, nhưng tăng phạm vi tác động có thể đòi nâng severity, gọi thêm SME và cập nhật khách hàng. Số alert không quyết định severity; tác động mới quyết định.

### Bài 4: Một alert đã hết, những alert khác còn firing

Sau rollback, tỷ lệ 5xx về bình thường nhưng queue lag cao, giao dịch chưa đối soát. Có thể đánh incident RESOLVED và tự silence queue alert không?

**Đáp án:** **Không.** Cần xem queue và hậu quả nghiệp vụ có còn vi phạm tiêu chí phục hồi không. Nếu còn tác động, giữ ứng phó; nếu tác động đã được kiểm soát, có thể Monitoring theo runbook. Chỉ xác nhận RESOLVED khi đủ bằng chứng phục hồi trên các luồng bị ảnh hưởng.

### Bài 5: Phát hiện gộp sai khi đang ứng phó

Alert timeout checkout được gộp cùng alert dữ liệu của order-worker. Sau điều tra, đội xác minh lỗi order-worker là do một cron job độc lập và cần phương án khôi phục khác. Nên xử lý thế nào?

**Đáp án:** IC ghi quyết định **unlink/split có kiểm toán**, triage lỗi order-worker như một sự cố riêng nếu đủ ngưỡng, chỉ định owner và severity tương ứng; giữ liên kết tham khảo khi có ích. Không xóa lịch sử gộp cũ, và cập nhật timeline/truyền thông nếu kết luận ảnh hưởng đã thay đổi.

### Bài 6: Suppression an toàn

IC muốn tắt mọi page trong namespace \`payments\` sau khi declare một incident checkout để giảm tiếng ồn. Cách này có phù hợp không?

**Đáp án:** **Không nên suppress vô điều kiện cả namespace**. Cần dedup những notification lặp thuộc các alert đã được điều phối, vẫn duy trì thông báo cho ảnh hưởng mới, tăng severity, rủi ro dữ liệu hoặc alert không phù hợp với incident đang mở. Suppression phải có phạm vi, owner, thời hạn và cách hoàn tác.

## 16. Checklist ra quyết định khi có nhiều alert

- [ ] Đã tách rõ **event, alert, notification, incident** và giữ ID nguồn chưa?
- [ ] Có alert bị gửi lại nhiều lần và cần **dedup theo fingerprint ổn định** không?
- [ ] Các alert khác nhau có thực sự cùng **luồng người dùng, phạm vi và đợt tác động** không?
- [ ] Có bằng chứng quan hệ dependency/change hay chỉ cùng thời điểm?
- [ ] Có tín hiệu **độc lập, rủi ro dữ liệu/bảo mật hoặc khác quyền truy cập** không được gộp tự động?
- [ ] Đã có IC và technical owner; severity được tính theo **impact** thay vì số alert chưa?
- [ ] Mỗi alert được link có **lý do, actor, thời điểm và mức chắc chắn** chưa?
- [ ] Các alert con và evidence nguồn có được lưu, kể cả khi giảm notification không?
- [ ] Nếu thông báo trùng bị suppress, tác động mới và escalation quan trọng vẫn phát được chứ?
- [ ] Có cách **unlink, split, liên kết incident mới hoặc xử lý tái phát** có kiểm toán không?
- [ ] Tiêu chí Monitoring/Resolved kiểm tra toàn bộ luồng nghiệp vụ, backlog, dữ liệu và phân đoạn bị ảnh hưởng chưa?
- [ ] Quy tắc grouping đã được **diễn tập với cả nhiều triệu chứng cùng nguyên nhân và hai lỗi độc lập cùng thời điểm** chưa?

**Điểm cần nhớ:** **Một sự cố có thể sinh nhiều cảnh báo, nhưng nhiều cảnh báo không tự động có nghĩa một sự cố.** Dedup giúp tránh bản sao, correlation giúp tập hợp triệu chứng chung, linking giúp giữ quan hệ giữa các hồ sơ còn cần điều phối riêng. Mọi quyết định nên dựa trên **tác động người dùng, phạm vi, bằng chứng, quyền điều phối và khả năng phục hồi chung**; tự động hóa phải giảm nhiễu mà vẫn giữ được alert gốc, lịch sử và tín hiệu mới quan trọng.
