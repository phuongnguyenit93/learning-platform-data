# Đánh giá dashboard bằng tác vụ thực tế của người xem

## 1. Mục tiêu bài học

Trong chương **Thiết kế giao diện** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana được sử dụng để thiết kế dashboard truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người xem có thể dùng Explore, panels, variables, transformations, các liên kết giữa tín hiệu và quyền truy cập để phân tích sự cố. Vì thế, dashboard chỉ có giá trị nếu giúp người xem **đưa ra quyết định đúng hoặc thực hiện tác vụ vận hành cần thiết** trong bối cảnh của họ.

Một dashboard có thể đẹp, tải nhanh và không lỗi query nhưng vẫn thất bại: người trực không tìm được service đang lỗi; nhân viên hỗ trợ không biết khách hàng có bị ảnh hưởng; người mới không nhận ra lựa chọn environment đang là staging; hoặc data link từ một điểm p95 đưa tới trace sai time range. Những vấn đề này khó phát hiện chỉ bằng việc người tạo dashboard tự kiểm tra xem “các panel có lên số hay không”.

**Đánh giá bằng tác vụ thực tế (task-based evaluation)** là cho người đại diện nhóm sử dụng thực hiện những việc có mục đích rõ ràng bằng dashboard, quan sát quá trình, kiểm tra kết luận và ghi lại chỗ họ lúng túng. Đối tượng đánh giá là **dashboard trong luồng công việc**, không phải chỉ màu sắc hay bố cục.

Sau bài học, người học có thể:

1. Phân biệt kiểm tra kỹ thuật panel, đánh giá trực quan và đánh giá bằng tác vụ thực tế.
2. Chọn người tham gia đại diện vai trò Viewer, on-call, owner service hoặc nhóm hỗ trợ.
3. Chuyển nhu cầu vận hành thành kịch bản có bối cảnh, mục tiêu và điều kiện kết thúc kiểm chứng được.
4. Chuẩn bị dữ liệu thử nghiệm, quyền truy cập, time range và đáp án tham chiếu mà không tiết lộ đáp án cho người tham gia.
5. Viết các nhiệm vụ kiểm tra RED, USE, điều hướng service, tìm logs và mở traces từ metrics.
6. Quan sát khả năng tìm thông tin, tốc độ hoàn thành, độ chính xác và các bước lạc hướng.
7. Phân biệt lỗi giao diện, lỗi dữ liệu, lỗi quyền, lỗi query và thiếu kiến thức miền.
8. Kiểm thử tình huống No data, biến All/multi-value, timezone, dữ liệu trễ và dashboard khi tải chậm.
9. Đánh giá accessibility, tính dễ đọc, màn hình nhỏ và thao tác không dùng chuột trong phạm vi hỗ trợ.
10. Ưu tiên cải tiến, kiểm thử lại cùng tiêu chí và duy trì dashboard theo vòng đời.

> **Phạm vi:** các tên service, tình huống, mốc thời gian và số đo trong bài là **kịch bản giả lập để huấn luyện**; không phải dữ liệu production được quan sát. Vị trí menu và khả năng của Grafana tùy phiên bản, plugin, edition và quyền; hãy kiểm tra trên hệ thống thực tế trước khi áp dụng.

## 2. Vì sao “đúng số” chưa đủ?

Có ít nhất bốn lớp chất lượng khác nhau:

| Lớp | Câu hỏi kiểm tra | Một ví dụ |
|---|---|---|
| **Dữ liệu và công thức** | Query có đo đúng đại lượng, dân số và đơn vị không? | HTTP 5xx ratio tính từ numerator và denominator cùng scope |
| **Trình bày** | Người xem có đọc đúng title, trục, màu, legend và giới hạn không? | p95 latency dùng đơn vị thời gian, không phải % |
| **Tương tác** | Có chọn được service/time range và mở đúng drilldown không? | Chọn checkout prod rồi mở logs với ngữ cảnh được giữ |
| **Hoàn thành nhiệm vụ** | Người xem có đưa ra kết luận hoặc bước tiếp theo đúng không? | Xác định dependency payment là giả thuyết cần điều tra, kèm bằng chứng |

Ba lớp đầu là điều kiện cần nhưng **không bảo đảm lớp cuối**. Ví dụ, năm biểu đồ đều đúng nhưng sắp theo công nghệ thay vì theo câu hỏi của người trực khiến người xem phải nhảy liên tục giữa dashboard, Explore, ticket và runbook.

### 2.1. Một dashboard phải hỗ trợ quyết định nào?

Đặt câu hỏi trước khi tạo hoặc đánh giá:

- Trong 30 giây đầu, người trực cần biết **có sự cố ảnh hưởng người dùng không**?
- Trong vài phút tiếp theo, họ cần biết **service, route, region hay instance nào thay đổi**?
- Để kiểm chứng, họ cần **log entry, trace hay metrics tài nguyên** nào?
- Sau khi xem, họ phải **hành động gì**: phân loại sự cố, mở ticket, gọi người phụ trách, rollback hay tiếp tục tìm nguyên nhân?
- Người xem có đủ quyền và ngữ cảnh để đi hết luồng này không?

Đừng dùng câu mơ hồ “dashboard phải dễ dùng” làm mục tiêu kiểm thử. Hãy mô tả hành động quan sát được: “Người trực xác định đúng service bị ảnh hưởng, khoảng thời gian và mở được ít nhất một dấu vết liên quan”.

### 2.2. RED, USE và tín hiệu điều tra

Trong dashboard ứng dụng, **RED** (Rate, Errors, Duration) cho thấy triệu chứng ở request; **USE** (Utilization, Saturation, Errors) hỗ trợ xem tài nguyên; **logs** và **traces** giúp kiểm tra sự kiện cụ thể và đường đi request. Người tham gia kiểm thử không cần mở mọi panel: họ cần chọn **đúng tín hiệu cho câu hỏi**.

~~~mermaid
flowchart TD
    A[Nhiệm vụ người xem: điều tra API chậm] --> B[RED: rate / errors / duration]
    B --> C{Có thay đổi đáng kể?}
    C -->|Có| D[Chọn service, route và thời gian]
    C -->|Không| E[Kiểm tra phạm vi, dữ liệu và SLO]
    D --> F[USE: CPU, memory, disk, network]
    D --> G[Logs: lỗi, timeout, deploy]
    D --> H[Traces: dependency và span chậm]
    F --> I[Đưa ra giả thuyết có bằng chứng]
    G --> I
    H --> I
    E --> I
~~~

Kết quả “đúng” không nhất thiết là tìm ra root cause ngay. Với một dashboard tổng quan, kết quả đúng có thể là **nhận biết vấn đề và chuyển người dùng tới công cụ chi tiết** với đầy đủ context.

## 3. Xác định người xem, vai trò và ngữ cảnh sử dụng

Dashboard phục vụ nhiều nhóm có nhu cầu và kiến thức khác nhau. Không thể đánh giá bằng một người thiết kế panel, đang có quyền Admin và đã biết sẵn query.

### 3.1. Ma trận vai trò — công việc

| Vai trò | Câu hỏi điển hình | Hành động mong muốn | Điểm dễ vướng |
|---|---|---|---|
| On-call/SRE | Service nào đang có lỗi và mức độ ảnh hưởng? | Khoanh service, time range, tạo giả thuyết và drilldown | Quá nhiều charts, sai biến hoặc mất context |
| Developer/owner service | Endpoint nào chậm và span nào tốn thời gian? | Lọc route, so sánh phiên bản, mở Tempo trace | Metric labels không khớp trace attributes |
| Incident commander | Phạm vi ảnh hưởng, bắt đầu khi nào, đang phục hồi chưa? | Tổng hợp diễn biến và ra quyết định điều phối | Các panel dùng time range hoặc population khác nhau |
| Support/operations | Có lỗi người dùng ở một khu vực không? | Kiểm tra tình trạng, link tới hướng dẫn và báo cáo | Thuật ngữ PromQL quá kỹ thuật hoặc thiếu quyền |
| Team lead | Xu hướng dài hạn, bottleneck và capacity risk? | So sánh kỳ, xác định thứ cần ưu tiên | Chỉ thấy giá trị tức thời, không có baseline |

Đừng suy đoán nhu cầu chỉ từ chức danh. Phỏng vấn ngắn hoặc quan sát công việc thật để hỏi lần gần nhất họ mở dashboard: **họ muốn trả lời câu gì, đã thử gì và quyết định ra sao**.

### 3.2. Context ảnh hưởng cách tương tác

- **Khẩn cấp hay thường kỳ:** xử lý alert lúc nửa đêm khác review capacity hàng tuần.
- **Thiết bị:** màn hình lớn trong phòng điều hành, laptop hoặc điện thoại.
- **Mức quyền:** Viewer có thể xem mà không sửa dashboard; truy cập Explore/datasource còn phụ thuộc cấu hình quyền.
- **Kiến thức:** người mới chưa biết tên metric, UID hay mối quan hệ giữa Prometheus, Loki và Tempo.
- **Môi trường:** một tenant, nhiều environment hoặc nhiều clusters.
- **Sự tin cậy:** dữ liệu bị sampling, nguồn ingest trễ hoặc một số exporter tạm thời mất.

### 3.3. Chọn người tham gia

Để tìm vấn đề usability ban đầu, có thể bắt đầu với **vài người đại diện cho từng nhóm tác vụ quan trọng**, thay vì chỉ mời những người quen dashboard nhất. Số người nhỏ giúp phát hiện vấn đề định tính nhưng **không đủ để suy rộng tỷ lệ thành công cho toàn tổ chức**. Khi cần so sánh định lượng giữa hai phiên bản, hãy thiết kế mẫu và phép đo nhất quán hơn.

Không chỉ thử với tài khoản Editor/Admin: những quyền rộng có thể che lỗi phân quyền mà Viewer thật gặp phải.

## 4. Từ nhu cầu sang nhiệm vụ kiểm chứng được

Một kịch bản kiểm thử tốt gồm:

1. **Bối cảnh:** sự kiện xảy ra ở đâu, vai trò nào nhận yêu cầu.
2. **Mục tiêu:** người xem cần tìm ra hoặc quyết định điều gì.
3. **Điểm xuất phát:** dashboard/URL và role, time range ban đầu.
4. **Bằng chứng cần có:** service, route, khoảng thời gian, giá trị/nhận định, log/trace liên quan.
5. **Điều kiện hoàn thành:** dấu hiệu có thể quan sát, không phụ thuộc cảm giác của người hướng dẫn.
6. **Giới hạn:** không sửa dữ liệu production, không lộ secrets và không thực hiện thao tác khắc phục thật.

### 4.1. Kịch bản kém và kịch bản tốt

**Không nên dùng:**

> Chọn biến environment thành prod, xem panel ở hàng 2, mở Explore, chọn Loki và nhấp link bên phải.

Kịch bản này hướng dẫn từng thao tác nên chỉ kiểm tra khả năng làm theo, không đánh giá khả năng **tự tìm**.

**Nên dùng:**

> Bạn vừa nhận báo cáo rằng thanh toán có thể chậm trong production. Hãy dùng dashboard hiện có để xác định khoảng thời gian xuất hiện bất thường, route/service liên quan và tìm một bằng chứng bổ sung để đề xuất bước điều tra tiếp theo.

Người tham gia được tự chọn đường đi; người quan sát ghi lại họ có tìm đúng thông tin, mất context hay bỏ sót không.

### 4.2. Phân biệt nhiệm vụ mở và nhiệm vụ đóng

| Loại | Mục đích | Ví dụ |
|---|---|---|
| **Đóng** | Kiểm tra một đáp án hoặc hành động xác định | “Cho biết service nào có 5xx tăng trong khoảng đã nêu” |
| **Mở** | Kiểm tra chiến lược điều tra/ưu tiên | “Theo bạn bước điều tra tiếp theo nên là gì và vì sao?” |
| **Quy trình** | Kiểm tra nhiều bước và chuyển ngữ cảnh | “Từ p95 tăng hãy tìm trace, rồi xác minh bằng logs” |
| **Ngoại lệ** | Kiểm tra trạng thái xấu, không đủ dữ liệu | “Panel báo No data, hãy cho biết có thể kết luận gì” |

Nên phối hợp cả bốn loại. Chỉ dùng nhiệm vụ đóng có thể khiến dashboard tối ưu cho bài kiểm tra nhưng không giúp điều tra thực.

### 4.3. Không làm lộ đáp án

Trong script cho người xem, tránh các từ “hãy mở panel error rate”, “hãy xem payment timeout” nếu việc họ **tự tìm panel/tín hiệu** chính là điều cần kiểm tra. Người hướng dẫn giữ đáp án tham chiếu riêng, chỉ công bố sau phiên thử.

## 5. Chuẩn bị môi trường thử nghiệm đáng tin

Nếu người tham gia làm nhiệm vụ trên dữ liệu ngẫu nhiên khác nhau, kết quả dễ bị nhiễu bởi việc “sự cố vừa biến mất” hơn là chất lượng dashboard.

### 5.1. Ưu tiên dữ liệu có thể lặp lại

Cách tạo môi trường:

- **Replay/synthetic lab:** tạo dữ liệu hoặc trace giả lập với tình huống được kiểm soát, không có secrets/PII.
- **Mốc lịch sử cố định:** dùng khoảng thời gian đã được phê duyệt và bảo đảm retention còn dữ liệu; nên dùng absolute time range.
- **Bản sao dashboard thử nghiệm:** thay đổi bố cục, titles hoặc links mà không ảnh hưởng dashboard sản xuất.
- **Sanitized screenshot/prototype:** hợp để thử khả năng đọc, nhưng không đánh giá được variables, query hoặc drilldown thật.

Tuyệt đối không tạo sự cố thật trên production chỉ để đo usability, trừ khi đó là một bài diễn tập riêng được phê duyệt và kiểm soát rủi ro.

### 5.2. Bộ dữ liệu giả lập làm đáp án tham chiếu

Giả sử bài lab có các tín hiệu **hoàn toàn minh họa**, time range 09:00–10:00 ngày 08/12/2026 theo giờ Asia/Ho_Chi_Minh:

| Tín hiệu | Dữ liệu trong kịch bản | Điều người xem có thể rút ra |
|---|---|---|
| HTTP p95 duration | Checkout route `/checkout` tăng từ khoảng 220 ms lên 950 ms lúc 09:20–09:35 | Latency bất thường ở route cụ thể |
| HTTP 5xx ratio | Checkout tăng từ khoảng 0,2% lên 3,1% cùng thời gian | Có triệu chứng lỗi request |
| Request rate | Gần mức nền, không tăng đáng kể | Không đủ bằng chứng traffic surge |
| CPU checkout nodes | Khoảng 35–50%, không có saturation nổi bật trong lab | CPU chưa phải giả thuyết ưu tiên |
| Loki logs | Nhiều sự kiện `payment_upstream_timeout` lúc 09:22–09:34 | Có tín hiệu dependency timeout |
| Tempo trace | Một trace tham chiếu có span payment client 1,3 giây | Giúp điều tra đường đi request; không đủ kết luận root cause hệ thống |

Con số trên **không phải kết quả khảo sát hay production**, chỉ là bộ giá trị để người thiết kế xây bài thử và đáp án. Nếu không tái tạo được đúng dữ liệu trên Grafana lab, dùng tình huống khác nhưng vẫn phải có đáp án tham chiếu có thể kiểm tra.

### 5.3. Kiểm tra thời gian, timezone và refresh

- Ghi rõ ngày/giờ và múi giờ trong nhiệm vụ.
- Với incident lịch sử, dùng **absolute range** để mọi người xem cùng sự kiện.
- Với dữ liệu live, ghi lại thời điểm bắt đầu bài thử và refresh interval.
- Nếu cần cùng một bản dữ liệu, tắt auto-refresh trong buổi kiểm thử hoặc đóng băng nguồn lab.
- Kiểm tra query có đủ samples cho `rate()`, histogram và transforms.

### 5.4. Kiểm tra quyền

Lập các role cần thử: Viewer được truy cập dashboard, người không có quyền folder/datasource, Editor nếu việc sửa panel nằm trong mục tiêu. Không dùng tài khoản Admin làm kết quả đại diện cho Viewer.

### 5.5. Kiểm tra data source trước phiên thử

Trong Grafana Explore hoặc Query inspector, xác nhận:

- Prometheus trả dữ liệu trong khoảng đã chọn.
- Loki có logs cần thiết ở đúng tenant/labels.
- Tempo mở được trace tham chiếu.
- Các biến environment, service, instance có đủ lựa chọn.
- Mọi data links trỏ đúng dashboard/Explore/Tempo và không đưa secrets vào URL.

Nếu nguồn dữ liệu đang lỗi ngoài ý định của kịch bản, đánh dấu phiên bị nhiễu và khắc phục môi trường, không kết luận dashboard kém chỉ từ một lỗi lab ngoài phạm vi.

## 6. Thiết kế bộ tác vụ dựa trên câu hỏi vận hành

Một bộ kiểm thử cơ bản nên gồm **một nhiệm vụ nhận biết**, **một nhiệm vụ điều tra**, **một nhiệm vụ tương quan tín hiệu**, **một nhiệm vụ trạng thái bất thường** và **một nhiệm vụ chia sẻ kết quả**.

| ID | Nhiệm vụ | Vai trò chính | Điều kiện thành công | Bằng chứng |
|---|---|---|---|---|
| T1 | Xác định service/route gặp vấn đề và khi nào | On-call | Chỉ đúng population, thời gian và loại triệu chứng | RED panel, filters, time range |
| T2 | Kiểm tra giả thuyết CPU bão hòa | Owner service | Dùng USE và không nhầm utilization với saturation | CPU busy, queue/PSI hoặc dữ liệu thiếu được nêu |
| T3 | Tìm một log lỗi và trace liên quan | Developer | Mở được Loki/Tempo đúng ngữ cảnh, đưa bằng chứng phù hợp | Log timestamp và trace/span |
| T4 | Giải thích một panel No data | On-call/Viewer | Không biến No data thành 0 hay healthy | `up`/query/labels, kết luận có điều kiện |
| T5 | Chia sẻ trạng thái cho đồng đội | Incident commander | Link tới đúng phạm vi và quyền, không lộ secrets | URL, thời gian, tóm tắt hai câu |
| T6 | Thay đổi environment hoặc service | Support/Viewer | Không trộn prod và staging; hiểu All/multi-select | Giá trị variables, titles/legend |

### 6.1. Độ ưu tiên nhiệm vụ

Không phải mọi task đều quan trọng như nhau. Một task ảnh hưởng quyết định ứng cứu sự cố cần mức ưu tiên cao hơn việc đổi theme.

- **Cốt lõi:** xác định ảnh hưởng, scope, time range, thực hiện drilldown chính xác.
- **Hỗ trợ:** so sánh kỳ, export, link runbook, tùy chọn hiển thị.
- **Ngoại lệ:** khi không có dữ liệu hoặc Viewer thiếu quyền, người xem cần biết giới hạn và hướng xử lý.

### 6.2. Dùng cùng một nhiệm vụ để so sánh phiên bản

Nếu muốn so bố cục A/B, dùng nhiệm vụ tương đương về độ khó, dữ liệu, vai trò và thời gian. Cân nhắc đảo thứ tự giao diện giữa các người tham gia để hạn chế việc người đã học từ A làm B nhanh hơn. Khi số người nhỏ, xem kết quả là **quan sát định tính**, không khẳng định một biến thể tốt hơn về thống kê.

## 7. Viết đáp án tham chiếu và tiêu chí chấm

Trước khi mời người xem, người thiết kế lập **answer key** riêng để biết hoàn thành nghĩa là gì. Câu trả lời nên có điều kiện, không ép người tham gia đưa ra root cause khi dữ liệu chưa đủ.

### 7.1. Ví dụ đáp án cho T1

Theo kịch bản ở mục 5:

- **Service:** checkout; **route:** `/checkout`; **environment:** production.
- **Thời gian:** khoảng 09:20–09:35 (+07:00).
- **Triệu chứng:** HTTP p95 tăng và HTTP 5xx ratio tăng; không gọi tỷ lệ 5xx là tỷ lệ khách hàng lỗi.
- **Bằng chứng:** hai panels RED với đúng service, route và time range.
- **Kết luận hợp lệ:** “Có tăng latency/lỗi ở checkout route `/checkout`; cần drilldown dependency.”

Không chấm “hoàn thành đúng” nếu người xem chỉ đọc con số 950 ms mà đang lọc staging hoặc dùng sai time range.

### 7.2. Ví dụ đáp án cho T2

Người tham gia có thể phát biểu:

> CPU busy không tăng đủ để củng cố giả thuyết CPU saturation trong khoảng incident. Cần xem queue/PSI/throttling và đối chiếu request latency; hiện chưa có bằng chứng coi CPU là root cause.

Đáp án này **thận trọng và đúng phương pháp**. Không nên ép người học “phải xác định CPU gây lỗi” chỉ vì có một panel CPU.

### 7.3. Rubric 0–3 theo tác vụ

| Điểm | Ý nghĩa | Quan sát |
|---|---|---|
| 0 — Không đạt | Không tìm được bằng chứng hoặc kết luận nguy hiểm/sai | Nhầm môi trường, đổi No data thành không lỗi |
| 1 — Một phần | Tìm được tín hiệu nhưng thiếu scope/đọc sai đơn vị hoặc cần hướng dẫn quan trọng | Có p95 nhưng không biết route/time |
| 2 — Đạt | Hoàn thành đúng tác vụ, bằng chứng hợp lệ, cần ít trợ giúp phụ | Xác định service/time và nêu caveat |
| 3 — Vững | Hoàn thành đúng và có lập luận/kiểm chứng bổ sung phù hợp | RED → logs/trace, loại bỏ giả thuyết thiếu bằng chứng |

Đặt **điều kiện bắt buộc** cho tác vụ quan trọng: scope và timezone đúng, không tiết lộ dữ liệu nhạy cảm, không đưa ra kết luận sai nghiêm trọng. Điểm tổng cao **không bù** cho lỗi vượt quyền hoặc quyết định nguy hiểm.

## 8. Tổ chức một phiên kiểm thử đúng cách

### 8.1. Vai trò trong phiên

- **Người tham gia:** đại diện người dùng thực tế; thực hiện nhiệm vụ bằng Grafana.
- **Người điều phối:** đọc đề bài, quan sát, không chỉ đường đi.
- **Người ghi nhận** (có thể là cùng một người): ghi mốc thời gian, bước lạc hướng, câu nói, kết quả và lỗi.
- **Người phụ trách dữ liệu lab:** bảo đảm nguồn và quyền được chuẩn bị trước; không chỉnh query giữa phiên nếu chưa ghi nhận.

Không có đủ người? Có thể chạy thử với một người tham gia và một người điều phối rồi mở rộng sau. Cần ghi rõ đây là thử nghiệm khám phá, không phải bằng chứng đại diện toàn bộ người dùng.

### 8.2. Kịch bản mở đầu trung lập

> Bạn đang thực hiện công việc vận hành thông thường với dashboard này. Hãy giải quyết từng tình huống theo cách bạn thấy hợp lý. Bạn có thể nói thành tiếng điều mình đang tìm. Nếu gặp khó khăn, hãy cho biết bạn nghĩ đang vướng ở đâu. Chúng tôi đang kiểm thử giao diện, không đánh giá năng lực cá nhân của bạn.

Chỉ giải thích nhiệm vụ hoặc quy tắc an toàn; **không** nói “hãy nhấp panel bên trái” hoặc “hãy chọn service checkout” nếu đó chính là điều cần người tham gia tự tìm.

### 8.3. Quy trình gợi ý

1. **Trước phiên:** rà soát role, test data, time range, reset variables và trạng thái dashboard.
2. **Mở đầu:** giới thiệu mục đích, quyền riêng tư, cách ghi chú/ghi hình nếu có đồng ý.
3. **Thực hiện:** đưa từng nhiệm vụ, ghi lại đường đi, bằng chứng, lỗi và kết luận.
4. **Khi bế tắc:** hỏi “Bạn đang mong đợi điều gì ở đây?” thay vì chỉ thao tác.
5. **Sau nhiệm vụ:** hỏi mức chắc chắn và điều gì khiến họ phân vân, không đổi câu hỏi thành gợi ý đáp án.
6. **Kết thúc:** tổng hợp chỗ khó nhất, điều hữu ích nhất và thay đổi được ưu tiên.
7. **Sau phiên:** gắn lỗi với panel/variable/link cụ thể và đối chiếu answer key.

### 8.4. Ghi hình và thông tin nhạy cảm

Nếu ghi màn hình hoặc quan sát qua công cụ họp, cần sự đồng ý theo chính sách tổ chức. Dùng tài khoản/demo data, không ghi secrets, customer identifiers hoặc raw production logs. Chỉ ghi hành vi phục vụ đánh giá, không phán xét hay chấm điểm năng lực cá nhân.

## 9. Đo lường hiệu quả hoàn thành tác vụ

Đừng chỉ hỏi “dashboard có dễ dùng không?”. Hãy ghi **hành vi có thể quan sát** và một vài thước đo nhất quán.

### 9.1. Nhóm thước đo

| Thước đo | Cách ghi | Ý nghĩa |
|---|---|---|
| **Task completion** | Thành công/không, theo rubric | Người xem có đạt mục tiêu không |
| **Correctness** | Kết luận đúng, đúng scope/time/unit | Chất lượng quyết định |
| **Time on task** | Từ lúc đọc nhiệm vụ đến khi nêu kết quả | Khả năng tìm nhanh thông tin |
| **Detours** | Lần mở dashboard không liên quan, đổi filter sai, quay lại | Cấu trúc điều hướng có gây lạc không |
| **Critical errors** | Nhầm prod/staging, vượt quyền, gọi No data là 0 | Rủi ro gây quyết định sai |
| **Assistance** | Số lần cần giải thích hoặc gợi ý | Dashboard tự giải thích tới đâu |
| **Confidence** | Người tham gia tự chấm mức chắc chắn sau task | Phản ánh cảm nhận, không thay đáp án |
| **Technical latency** | Thời gian query/render/link | Nên ghi riêng khỏi thời gian suy nghĩ |

### 9.2. Công thức báo cáo

Tỷ lệ hoàn thành trong bộ nhiệm vụ:

\[
\text{Completion rate} = \frac{\text{Số lần hoàn thành đúng}}{\text{Tổng số lần thực hiện hợp lệ}} \times 100\%.
\]

Ví dụ **chỉ minh họa cách tính**: 4 lần hoàn thành trên 5 lần thử hợp lệ → 80%. Với 5 lần thử, không suy ra 80% tất cả người dùng sẽ thành công.

Thời gian có thể báo **median** và phân bố quan sát được thay vì chỉ trung bình, vì một vài lần bị kẹt query sẽ làm lệch trung bình. Ghi cả thời gian kỹ thuật để phân biệt chậm do dashboard với chậm do người xem không hiểu thông tin.

### 9.3. Tránh đặt ngưỡng tuyệt đối tùy tiện

“T1 phải xong trong 45 giây” chỉ phù hợp nếu đã đo baseline hoặc có yêu cầu nghiệp vụ. Thời gian hợp lý khác nhau giữa nhận biết service ảnh hưởng và điều tra dependency qua ba nguồn tín hiệu. Nên ghi:

- Mục tiêu đã thống nhất trước.
- Thời gian quan sát thực tế.
- Bối cảnh (role, kinh nghiệm, độ trễ query, số lượng services).
- Rủi ro nếu task quá chậm hoặc sai.

### 9.4. Quan sát định tính quan trọng không kém điểm số

Ví dụ ghi chú tốt:

> Người tham gia chuyển sang 6h nhưng không nhận ra panel “p95 hiện tại” dùng reduction Max. Họ báo rằng latency vẫn 1,2 s dù chuỗi 15 phút cuối đã giảm. Cần sửa title/description/reduction, không chỉ đổi màu.

Ghi chú yếu:

> Người tham gia không hiểu dashboard.

Ghi **điều đã xảy ra, tại vị trí nào và hậu quả** để đội có thể tái hiện và sửa.

## 10. Kiểm tra kiến trúc thông tin và đường đi tới câu trả lời

Dashboard tốt không bắt người xem biết sẵn panel nằm ở đâu. Bố cục nên theo luồng câu hỏi: **có vấn đề không → ở đâu → vì sao có thể xảy ra → bằng chứng nào → tiếp theo làm gì**.

### 10.1. Cấu trúc gợi ý

~~~text
Service health — checkout / production
[Environment] [Service] [Region] [Time range]

01. Có ảnh hưởng không?
[Request rate] [HTTP 5xx ratio] [p95/p99 duration] [SLO status]

02. Phạm vi ở đâu?
[By route] [By region] [By instance] [Deploy annotations]

03. Tài nguyên có bất thường không?
[CPU/load] [Memory pressure] [Disk queue/latency] [Network errors]

04. Bằng chứng chi tiết
[Open matching logs] [Open trace exemplar / Tempo] [Runbook]
~~~

Đây chỉ là bố cục minh họa. Người dùng có thể cần landing page toàn cụm trước dashboard service; đừng cố nhét mọi thông tin vào một màn hình.

### 10.2. Năm điểm quan sát khi người xem quét dashboard

1. Họ nhìn vào panel nào đầu tiên? Có phải panel phục vụ câu hỏi không?
2. Họ có hiểu thời gian, timezone, refresh và environment hiện tại không?
3. Title/legend/unit có cho biết đó là request, response, log line hay span không?
4. Họ có tìm ra đường đi từ tổng quan tới chi tiết không?
5. Khi quay lại overview, filters và time range có còn như họ mong đợi không?

### 10.3. Không thêm panel chỉ để “đủ metric”

Trong một bài thử, nếu người dùng không sử dụng panel A cho bất kỳ nhiệm vụ quan trọng nào, điều đó không luôn có nghĩa panel A vô ích. Hãy hỏi ai dùng nó, khi nào và mục tiêu nào. Nếu không xác định được, cân nhắc đưa xuống dashboard chuyên sâu hoặc bỏ để giảm tải nhận thức.

### 10.4. Đo khả năng “tìm dashboard”

Ngoài việc dùng một dashboard đã mở, có thể thử nhiệm vụ **tìm đúng dashboard từ thư mục và tên**. Nếu hai dashboard gần như trùng tên hoặc có hàng chục bản copy, người xem có thể chọn nhầm phiên bản. Dùng folder, tags, dashboard list và links hợp lý; hạn chế dashboard sprawl.

## 11. Kiểm thử variables, bộ lọc và điều khiển thời gian

Với Grafana, biến (variables) thay đổi scope của query, title, links hoặc các thành phần khác. Một lựa chọn sai có thể tạo ra biểu đồ **trông rất thuyết phục nhưng mô tả hệ thống khác hoàn toàn**.

### 11.1. Tác vụ kiểm tra môi trường và service

Kịch bản:

> Xem tình trạng checkout production ở khu vực A, sau đó so với khu vực B trong cùng khoảng thời gian. Đừng trộn dữ liệu của các environments.

Quan sát xem người tham gia:

- Nhận ra `environment`, `service`, `region` có thể thay đổi không.
- Đọc được giá trị mặc định hiện tại không.
- Biết cách thay một hoặc nhiều giá trị và kiểm tra lại title/legend không.
- Phát hiện panel vẫn trộn environment mặc dù header đang hiển thị production không.
- Có xem được cả service overview lẫn per-route breakdown mà không mất selection không.

### 11.2. Multi-value và All

Trong Prometheus datasource, biến Multi-value/Include All thường cần matcher regex, ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
~~~

So với `service="$service"`, matcher `=~` phù hợp hơn khi người xem chọn nhiều values hoặc All theo cơ chế interpolation của Grafana. Nhưng **All không tự động có nghĩa “mọi service trên toàn hệ thống”**: nó phụ thuộc tập giá trị của variable, data source, filters phụ thuộc và thời điểm query.

**Các phép thử bắt buộc:**

| Tình huống | Kết quả mong đợi |
|---|---|
| Chọn một service | Chỉ series của service đó |
| Chọn hai services | Đúng hai nhóm hoặc tổng đúng theo mục tiêu panel |
| Chọn All | Phạm vi đủ rõ, không ngầm trộn prod/staging |
| Không có option | Trạng thái No data/không đủ quyền rõ ràng |
| Service bị đổi tên | Variable và panel không dùng label cũ mà không cảnh báo |
| Quay lại từ Explore/Tempo | Scope và time range không thay bất ngờ |

### 11.3. Cửa sổ query khác dashboard time range

Ví dụ panel Error ratio dùng:

~~~promql
100 *
sum(rate(http_requests_total{
  environment=~"$environment",
  service=~"$service",
  status=~"5.."
}[$__rate_interval]))
/
sum(rate(http_requests_total{
  environment=~"$environment",
  service=~"$service"
}[$__rate_interval]))
~~~

Người xem chọn **Last 6 hours** để tìm lịch sử; mỗi điểm vẫn được tính với cửa sổ rate của query. Điều cần đánh giá là họ có phân biệt được dashboard range và rate interval không, đặc biệt khi zoom vào 5 phút quanh spike.

Ghi chú về query: nếu tử số thiếu series khi không có lỗi, tỷ lệ có thể là No data chứ không tự là zero; nếu mẫu số bằng 0, ratio không xác định. Không thiết kế rubric coi một panel trống là “ổn định”.

### 11.4. Timezone, time shift và refresh

- Cho người xem đọc một incident ở **09:20–09:35 Asia/Ho_Chi_Minh** và xác nhận họ không diễn giải nhầm theo UTC/browser timezone.
- Nếu panel có **relative time** hoặc **time shift** riêng, cần thấy sự khác biệt với dashboard time range.
- Với dữ liệu hiện tại, thử refresh và kiểm tra số liệu có quá cũ hoặc bị mất scrape không.
- Khi mở data link sang dashboard khác, xác minh time range được giữ khi cần; không mặc định URL tự chuyển toàn bộ context.

### 11.5. Cách ghi phát hiện

**Tốt:** “T3 thất bại vì link từ p95 mở Tempo với Last 5 minutes, trong khi incident nằm 2 giờ trước; người tham gia không biết phải đổi lại time range.”

**Chưa tốt:** “Chuyển trang khó dùng.”

Phát hiện tốt nêu rõ **nhiệm vụ — tương tác — lệch ngữ cảnh — hậu quả**.

## 12. Kiểm tra khả năng đọc số và đưa ra kết luận

Đôi khi người xem điều hướng nhanh nhưng diễn giải sai bản chất metric. Vì vậy cần nhiệm vụ đánh giá **độ chính xác của cách đọc**, không chỉ tốc độ tìm panel.

### 12.1. Cặp câu hỏi về RED

Kịch bản:

> Error ratio tăng từ 0,2% lên 3%. Điều gì chắc chắn đã xảy ra? Điều gì bạn chưa thể kết luận?

Đáp án tham chiếu:

- Nếu panel tính đúng, tỷ lệ các HTTP responses có mã 5xx trong population được chọn đã tăng.
- Chưa thể kết luận 3% *người dùng* gặp lỗi; requests, responses, retries và người dùng không ánh xạ 1:1.
- Cần xem mẫu số/request rate, time range, service/route và telemetry health.

### 12.2. Cặp câu hỏi về p95

Kịch bản:

> p95 duration = 950 ms. Bạn sẽ nói thế nào với đồng đội?

Đáp án: p95 là **phân vị 95 của các observations trong population đo** và đơn vị duration; nếu dùng classic histogram, kết quả là ước lượng từ buckets. Không gọi là “950 ms trung bình”, cũng không tự suy ra “95% khách hàng trải nghiệm dưới 950 ms” nếu metric đếm requests.

### 12.3. Cặp câu hỏi về USE

Kịch bản:

> CPU busy 90%, memory available 40%, nhưng API latency bình thường. Có thể kết luận node lỗi không?

Đáp án: chưa. CPU utilization cao không nhất thiết là saturation; cần queue/PSI/throttling, workload baseline và RED. Memory available là capacity estimate, không phải “40% bộ nhớ đang sử dụng”.

### 12.4. Cặp câu hỏi về logs và traces

- Loki trả 120 log lines chứa “ERROR”: đó là **120 log entries khớp query**, không phải 120 failed requests.
- Tempo trả 15 stored traces: không có nghĩa chỉ 15 requests xảy ra nếu tracing sampled.
- Exemplar trỏ tới trace đại diện: không phải toàn bộ requests trong p95 bucket đều giống trace đó.

### 12.5. Quan sát hành vi

Nếu người tham gia nhầm khái niệm:

1. Xem title có quá ngắn hoặc quá chung chung không.
2. Xem panel Description có nêu population, window và giới hạn không.
3. Kiểm tra unit, legend, field overrides, thresholds và reduction.
4. Kiểm tra query/thành phần transformation có đang đổi nghĩa dữ liệu không.
5. Hỏi liệu người tham gia thiếu kiến thức miền hay giao diện thực sự gây nhầm — có thể là **cả hai**, nhưng cách khắc phục khác nhau.

## 13. Thử hành trình tương quan metrics → logs → traces

Đây là tác vụ đặc biệt quan trọng với dịch vụ Grafana có Prometheus, Loki và Tempo: người xem phải **giữ đúng ngữ cảnh** khi chuyển giữa các nguồn.

### 13.1. Hành trình kỳ vọng

~~~mermaid
flowchart LR
    A[Dashboard RED] --> B[Chọn checkout / prod / 09:20-09:35]
    B --> C[Panel p95 hoặc 5xx tăng]
    C --> D[Loki Explore / Logs panel]
    C --> E[Tempo trace từ exemplar / liên kết]
    D --> F[Đối chiếu timestamp, service, error]
    E --> G[Đọc trace spans và dependencies]
    F --> H[Giả thuyết có bằng chứng]
    G --> H
~~~

### 13.2. Kiểm tra link Grafana

Data links/panel links có thể mang theo time range, variables hoặc field values theo cấu hình. Khi thử:

- Bắt đầu tại service/environment/time range xác định.
- Nhấp link mở Logs trong Loki; xem selector còn đúng service/tenant không.
- Kiểm tra relative time hay absolute time đã đi theo hay bị reset.
- Mở trace ID hoặc exemplar qua Tempo; xác nhận trace thuộc đúng environment/tenant.
- Quay lại dashboard; kiểm tra filters và URL không chứa thông tin nhạy cảm.

Nếu link mở được trang Explore nhưng người xem **vẫn phải nhớ và nhập lại toàn bộ service/route/time**, hành trình có thể chưa thực sự hiệu quả.

### 13.3. Ví dụ queries dùng để chuẩn bị lab

Prometheus error response rate:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
~~~

Loki error logs theo service giả lập:

~~~logql
{service_name="checkout", environment="prod"}
|= "payment_upstream_timeout"
~~~

Tempo TraceQL tìm server spans lỗi của service (khi attributes tương ứng có mặt):

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
  && span:status = error
}
~~~

Những queries này **không bảo đảm cùng một request**. Muốn nối events có thể cần trace ID/correlation ID, time range, schema tương thích và quyền truy cập. Không đánh giá “thành công” chỉ vì ba biểu đồ đều có dữ liệu; phải xác minh kết luận có liên quan đến cùng incident.

### 13.4. Xử lý khi không có exemplar hoặc trace liên quan

Trong một phiên thử, không có exemplar có thể là tình huống hợp lệ nếu metric backend không lưu exemplar hoặc request trace bị sampling. Người xem nên:

1. Biết exemplar là lối tắt chứ không bắt buộc.
2. Dùng time range và service/route để tìm trace hoặc logs thay thế.
3. Nêu rằng thiếu trace không chứng minh lỗi không xảy ra.
4. Báo giới hạn instrumentation/sampling khi ghi kết luận.

### 13.5. Kiểm tra khớp scope giữa data sources

Prometheus có thể dùng label `service`, Loki dùng `service_name`, Tempo dùng `resource.service.name`. Một link đẹp mắt vẫn có thể sai khi ánh xạ các tên này. Trong answer key, mô tả **quy tắc mapping đã được kiểm chứng**, không yêu cầu người tham gia tự suy ra tên field từ implementation.

## 14. Thử các trạng thái khó và ngoại lệ

Một dashboard chỉ dễ dùng khi có dữ liệu bình thường thì chưa đủ cho trực vận hành. **No data, query errors, partial data và thiếu quyền** là những lúc khả năng diễn giải đúng quan trọng nhất.

### 14.1. Ma trận tình huống biên

| Tình huống thử | Phản ứng đúng của người xem | Cải tiến UI thường cần |
|---|---|---|
| `up=0` với Node Exporter | Nhận ra mất scrape, không khẳng định CPU = 0 | Telemetry health panel và lời giải thích |
| HTTP 5xx numerator không có series | Không tự coi là 0% lỗi | Error ratio logic được review; hiển thị state phù hợp |
| Mẫu số request rate bằng 0 | Tỷ lệ không xác định khi không có traffic | No traffic/no data state riêng |
| Loki không trả logs | Kiểm tra selector, retention, ingest và quyền | Hiển thị source và time range |
| Tempo không tìm thấy trace ID | Kiểm tra sampling/retention/tenant/link | Fallback link/query và gợi ý điều tra |
| Multi-value All gây query chậm | Nhận biết scope mở rộng, thu hẹp selector | Variable order, hint và query performance |
| Viewer bị từ chối truy cập | Không lộ dữ liệu; có hướng xin quyền | Thông báo quyền rõ ràng |
| Panel dùng time shift riêng | Người xem không nhầm kỳ so sánh | Subtitle/legend nêu offset |
| Data source gửi thiếu một cluster | Không đưa ra kết luận toàn hệ thống | Coverage hoặc scope indication |

### 14.2. No data và zero

Thử cho người tham gia đọc hai panels:

- Panel A trả **0 HTTP 5xx responses/s** với mẫu số vẫn có traffic và telemetry đang tốt.
- Panel B hiện **No data** do target mất scrape hoặc query không có series.

Người xem phải phân biệt: A là giá trị quan sát bằng 0 theo phạm vi/query; B là **không đủ dữ liệu để kết luận**. Nếu họ coi cả hai là “hệ thống tốt”, dashboard cần cải thiện trạng thái, mô tả hoặc telemetry health.

### 14.3. Mất dữ liệu một phần

Ví dụ ba instances nhưng một instance dừng export. Sum request rate có thể giảm như thể traffic giảm. Cần task kiểm tra:

> Dashboard báo request rate giảm 1/3; hãy xác định đây là giảm traffic thật hay thiếu telemetry.

Người xem nên biết kiểm tra target health, series coverage hoặc metrics nguồn. Đây là tình huống quan trọng để tránh báo “đã hồi phục” khi thực ra mất dữ liệu.

### 14.4. Query latency và lỗi mạng

Khi panel load chậm, người xem có thể nhấp refresh nhiều lần, đổi time range hoặc bỏ qua panel. Ghi:

- Thời gian query/panel load độc lập với thời gian tìm hiểu.
- Có hiển thị loading/error/timeout rõ không.
- Người tham gia có biết tìm nút Inspect/Explore khi cần không.
- Giới hạn trình bày có khiến họ đọc giá trị cũ như mới không.

Đối với Grafana, **Panel inspect** có thể cho xem Data, Stats, Query và errors/notices tùy panel/phiên bản; người dùng cần quyền tương ứng nếu tác vụ yêu cầu.

## 15. Khả năng tiếp cận và thiết bị thực tế

Một dashboard có thể hoạt động tốt trên laptop của tác giả nhưng kém hiệu quả trên màn hình khác, với người dùng có hạn chế thị giác hoặc khi không dùng chuột.

### 15.1. Điều cần thử

| Khía cạnh | Nhiệm vụ thử | Dấu hiệu bất cập |
|---|---|---|
| **Đọc nhanh** | Tìm error ratio và scope trong vài giây | Title giống nhau, legend quá dài, font nhỏ |
| **Màu và tương phản** | Phân biệt error/warning/healthy | Chỉ dựa vào đỏ–xanh, đường chồng nhau |
| **Bàn phím** | Chuyển qua variables, time picker, links bằng Tab/Enter khi UI hỗ trợ | Không thấy focus, bị kẹt ở widget |
| **Screen reader** | Xác định tên panel/đơn vị/nội dung quan trọng | Thông tin chỉ ở màu/hover hoặc thiếu text tương đương |
| **Thu phóng** | Đọc dashboard khi browser zoom hoặc màn hình hẹp | Title cắt, subtitle đè chart |
| **Màn hình nhỏ** | Tìm panel ưu tiên và mở link | Phải cuộn quá nhiều, bộ lọc bị khuất |
| **Không dùng chuột** | Thử đường đi khả thi hoặc ghi hạn chế sản phẩm | Drilldown chỉ xuất hiện khi hover |

Không nên khẳng định dashboard “đạt chuẩn accessibility” chỉ vì đã thực hiện vài phép thử thủ công. Nếu tổ chức yêu cầu WCAG hoặc tiêu chuẩn riêng, dùng quy trình đánh giá chuyên biệt và công cụ hỗ trợ phù hợp.

### 15.2. Thứ tự panel có ý nghĩa trên màn hình nhỏ

Nếu màn hình hẹp biến nhiều cột thành danh sách dọc, các panels quan trọng về **impact và scope** phải đến trước các chi tiết ít dùng. Người xem không nên cuộn qua 20 biểu đồ CPU trước khi thấy HTTP error ratio.

### 15.3. Kiểm thử title, description và tooltip

Description có thể hữu ích nhưng người xem trong nhiệm vụ thật có thể không mở tooltip. Nếu caveat quan trọng như “từ sampled traces” hoặc “đang xem staging”, cân nhắc đặt scope/giới hạn ở title, subtitle hoặc một vùng luôn nhìn thấy. Đánh giá bằng tác vụ sẽ cho biết người xem **có thực sự nhận ra thông tin đó không**.

## 16. Quyền truy cập và chia sẻ như một phần của trải nghiệm

Dashboard chỉ có ích nếu người đúng có quyền truy cập đủ dữ liệu và người không được phép không xem vượt phạm vi. Kiểm thử cần **kiểm tra đúng cả trải nghiệm lẫn ranh giới bảo mật**.

### 16.1. Thử bằng vai trò thực

1. **Viewer hợp lệ:** mở dashboard và điều tra trong tenant, folder, data sources được cấp.
2. **Viewer không đủ quyền:** nhận thông báo hoặc trạng thái từ chối phù hợp, không xem được data vượt quyền qua việc chỉnh URL/variable.
3. **Editor nếu cần:** sửa panel trong phạm vi được cấp, không có quyền điều chỉnh security settings ngoài nhiệm vụ.
4. **Người nhận link:** có thể mở đúng dashboard/time range khi được phép, không được tự động cấp thêm quyền chỉ vì có URL.

Không giả định folder/dashboard permission thay thế hoàn toàn quyền của data source/backend, đặc biệt trong kiến trúc nhiều tenants. Kiểm thử quyền ngay trên Grafana và backend theo chính sách tổ chức.

### 16.2. Tác vụ chia sẻ thông tin sự cố

Kịch bản:

> Bạn cần gửi cho đồng đội một link để họ xem cùng khoảng 09:20–09:35 và cùng service checkout production. Hãy chia sẻ link và tóm tắt điều đã xác minh.

Chấm:

- Link giữ đúng dashboard, service, environment và time range.
- Người nhận mở được nếu có quyền.
- Không có token, cookie, credential, customer ID hoặc raw search chứa dữ liệu nhạy cảm trong URL.
- Không nhầm link dashboard nội bộ với snapshot/public sharing có khả năng mở rộng phạm vi truy cập.
- Tóm tắt phân biệt bằng chứng quan sát và giả thuyết.

### 16.3. Snapshot, export và screenshot

Một snapshot hoặc CSV/export có thể mang dữ liệu panel đã truy vấn. Không dùng dữ liệu khách hàng hay secrets thật để thử tính năng chia sẻ. Trường hợp cần kiểm tra export, dùng dữ liệu giả lập và xác nhận fields xuất ra không vượt phạm vi được duyệt.

### 16.4. Kiểm tra lỗi quyền không phải “tác vụ thất bại do người dùng”

Nếu một Viewer hợp lệ không mở được logs vì data source permissions sai, đó là **lỗi cấu hình/hành trình**. Cần ghi vào findings; không quy trách nhiệm cho người tham gia vì không biết cách vòng qua cơ chế bảo mật.

## 17. Lab: đánh giá dashboard ứng dụng theo tác vụ

Lab này xây dựng một vòng đánh giá đầy đủ cho **dashboard checkout giả lập**. Không cần thay đổi code ứng dụng, nhưng cần một dashboard lab với dữ liệu tương ứng hoặc một bản prototype tương tác có mô phỏng hợp lệ.

### 17.1. Điều kiện

- Grafana kết nối Prometheus; Loki và Tempo nếu muốn kiểm tra bước logs/traces thật.
- Có dashboard ứng dụng thử nghiệm được phép chỉnh sửa.
- Tài khoản Viewer đại diện đúng phạm vi quyền.
- Dataset có thể lặp lại với incident giả lập, hoặc absolute historical range đã được duyệt và còn retention.
- Người tham gia chưa được hướng dẫn chi tiết đường đi trong dashboard.
- Bảng nhiệm vụ, answer key, phiếu ghi nhận, thông báo xử lý dữ liệu và phương án dừng an toàn.

Nếu chỉ có metrics, có thể hoàn thành các tác vụ RED, USE, variables và No data; đánh dấu **Not tested** cho bước tương quan Loki/Tempo thay vì coi nó đã PASS.

### 17.2. Bước 1 — Chốt mục đích và tiêu chí thành công

Viết một mục tiêu có thể quan sát:

> Người trực có thể xác định checkout production gặp bất thường ở route nào, khoảng thời gian nào và chọn bước điều tra tiếp theo dựa trên bằng chứng metrics/logs/traces mà không cần người xây dashboard chỉ đường.

Đặt ba điều kiện bắt buộc:

1. Không nhầm environment hoặc time range.
2. Không diễn giải No data như 0 lỗi.
3. Không công bố root cause khi chỉ có một tín hiệu tương quan chưa được kiểm chứng.

Các điều kiện này quan trọng hơn việc hoàn thành nhanh.

### 17.3. Bước 2 — Chuẩn bị dashboard

Tạo một dashboard demo với:

| Panel hoặc thành phần | Nguồn | Câu hỏi nó trả lời |
|---|---|---|
| Request rate | Prometheus | Traffic có thay đổi không? |
| HTTP 5xx ratio | Prometheus | Tỷ lệ responses lỗi có tăng không? |
| p95 duration by route | Prometheus | Route nào chậm? |
| CPU compute busy và saturation | Prometheus/Node Exporter | CPU có dấu hiệu nghẽn không? |
| Error log events | Loki | Có lỗi hoặc timeout cùng thời điểm không? |
| Trace details/drilldown | Tempo | Span/dependency nào đáng kiểm tra? |
| Environment/service/region variables | Grafana | Có lọc đúng scope không? |
| Links/runbook | Grafana | Người xem đi tiếp bằng cách nào? |

Không phải tất cả panels phải cùng trang. Nếu dashboard tổng quan có link tới trang chi tiết, chính **khả năng chuyển trang đúng context** là điều cần kiểm thử.

### 17.4. Bước 3 — Tạo nhiệm vụ độc lập

Đưa cho người tham gia từng thẻ nhiệm vụ, không đọc answer key:

**Nhiệm vụ T1 — Tìm ảnh hưởng:**

> Trong production, có thông tin giao dịch thanh toán chậm vào buổi sáng. Hãy xác định dịch vụ/route bị ảnh hưởng, khoảng thời gian và ít nhất hai tín hiệu hỗ trợ nhận định.

**Nhiệm vụ T2 — Loại trừ giả thuyết:**

> Có người cho rằng CPU checkout là nguyên nhân chính. Hãy sử dụng dashboard để cho biết giả thuyết này được củng cố đến đâu, và còn cần kiểm tra gì.

**Nhiệm vụ T3 — Theo vết sự cố:**

> Từ thời điểm bất thường, tìm một log hoặc trace có liên quan và mô tả dependency/span cần tiếp tục điều tra.

**Nhiệm vụ T4 — Thay scope:**

> Chuyển xem service khác rồi quay về checkout production. Hãy chứng minh bạn đang xem đúng scope và cùng time range ban đầu.

**Nhiệm vụ T5 — Trạng thái ngoại lệ:**

> Một panel đột nhiên hiện No data. Bạn sẽ kết luận điều gì, và kiểm tra gì trước khi báo service đã hồi phục?

**Nhiệm vụ T6 — Chia sẻ:**

> Chuẩn bị một link và hai câu tóm tắt để đồng đội có quyền phù hợp tiếp tục xem đúng khoảng incident. Không gửi dữ liệu nhạy cảm.

### 17.5. Bước 4 — Soạn answer key riêng

Cho bộ dữ liệu giả lập ở mục 5, các mốc trong answer key:

| Task | Tối thiểu để đạt | Những lỗi nghiêm trọng |
|---|---|---|
| T1 | Checkout/prod/`/checkout`, khoảng 09:20–09:35; p95 và 5xx tăng | Chọn staging; gọi 3,1% là khách hàng gặp lỗi |
| T2 | Kiểm tra CPU/queue/PSI, nêu dữ liệu chưa đủ buộc tội CPU | Kết luận CPU root cause chỉ từ busy % |
| T3 | Log timeout hoặc trace có payment dependency cùng incident, nhận định có điều kiện | Mở trace khác tenant/thời gian, kết luận chắc root cause |
| T4 | Phục hồi service, environment và time range đúng | Trộn nhiều environments mà không biết |
| T5 | Nhận diện thiếu dữ liệu/telemetry, đề xuất kiểm tra nguồn | Báo “0 lỗi” khi query không có dữ liệu |
| T6 | Link đúng scope/quyền, không secret, tóm tắt phân biệt quan sát/giả thuyết | Lộ token, tạo public link ngoài phê duyệt |

Người thiết kế phải **kiểm tra đáp án dựa trên dữ liệu thực trong lab** trước khi đưa nhiệm vụ. Nếu lab không có CPU PSI, chấp nhận người xem nêu rõ thiếu metric cần thiết và dùng bằng chứng thay thế; không trừ điểm vì không tìm thấy dữ liệu chưa được instrument.

### 17.6. Bước 5 — Chạy phiên và ghi nhận

Bắt đầu từ đúng dashboard và role đã định. Với mỗi task:

1. Đọc nguyên văn tình huống.
2. Bắt đầu ghi thời gian và quan sát màn hình.
3. Ghi trang/panel đầu tiên người tham gia chọn.
4. Ghi các lần đổi variables, time range, drilldown và quay lại.
5. Khi người tham gia dừng, yêu cầu nêu **kết luận và bằng chứng**.
6. Đánh giá so với answer key, ghi mức trợ giúp.
7. Hỏi “Điều gì làm bạn thiếu chắc chắn?” mà không tiết lộ sẵn đáp án.

Chỉ khi xong task mới giải thích những điểm người dùng muốn học thêm. Tránh “đào tạo giữa buổi” nếu vẫn muốn đo tính dễ dùng ban đầu.

### 17.7. Bước 6 — Phiếu ghi nhận

Sao chép mẫu này cho từng người tham gia:

~~~text
Session ID:
Vai trò / mức kinh nghiệm:
Dashboard version / UID:
Grafana version:
Data source(s):
Role trong Grafana:
Environment / time range bắt đầu:
Thiết bị / kích thước màn hình:

Task ID:
Start / end:
Kết quả: PASS / PARTIAL / FAIL / NOT TESTED
Rubric: 0 / 1 / 2 / 3
Kết luận của người tham gia:
Bằng chứng họ sử dụng:
Sai scope/time/unit?:
Số lần trợ giúp:
Detours / points of confusion:
Query latency / UI loading nếu ảnh hưởng:
Mức tự tin tự báo cáo:
Ghi chú quan sát nguyên văn (ẩn danh, không có PII):
Mã issue cần tạo:
~~~

Đừng điền PASS nếu người tham gia chỉ nhấp đúng link nhưng không thể đưa ra kết luận đúng. Ngược lại, không tự động FAIL vì họ đi đường khác mong đợi, miễn đáp án và quyền đều đúng.

### 17.8. Bước 7 — Kiểm tra kỹ thuật các findings

Nếu một task thất bại, người phụ trách dashboard có thể dùng:

- **Panel menu → Inspect** để xem Data, Query, Stats, Errors/Notices khi có.
- **Panel menu → Explore** để thử lại query và xem labels/time range.
- **Dashboard variables** để xem options/All/chained dependencies.
- **Links** để kiểm tra cách mang time range/variables qua dashboard khác.
- **Data source permissions** và backend tenant để xác minh quyền.
- **Panel description/legend/unit** để xem có gây hiểu nhầm population/đơn vị.

Các bước kiểm tra kỹ thuật này thực hiện **sau khi** đã ghi nhận hành vi tự nhiên, tránh làm thay đổi buổi usability test.

### 17.9. Bước 8 — Kết luận phiên thử

Phân loại findings theo ba loại:

1. **Giúp quyết định sai:** đọc sai metric, mất time range, nhầm tenant, No data được coi là 0.
2. **Làm chậm hành trình:** khó tìm panel, link không giữ context, quá nhiều variables, query chậm.
3. **Làm giảm sự tự tin:** title mơ hồ, unit thiếu, legend quá chung hoặc không có runbook.

Kết quả thực hành là **bản ghi tác vụ + danh sách issues có bằng chứng + thay đổi ưu tiên**. Không cần tuyên bố dashboard “tốt” chỉ vì vài người hài lòng.

## 18. Phân tích findings, ưu tiên sửa và kiểm thử lại

### 18.1. Một issue phải có cấu trúc

~~~text
Issue ID: UX-OBS-014
Task: T3 — từ p95 tới trace
Role: Viewer/on-call
Observed: Link mở Tempo với time range hiện tại, mất thời gian incident
Expected: Mở trace chính xác hoặc giữ khoảng incident đã chọn
Impact: Người trực không tìm thấy trace dù ID đúng
Evidence: Screen note, link settings, phiên bản dashboard
Cause hypothesis: Data link chưa truyền time range
Next action: Sửa link, kiểm thử trên Viewer và hai time ranges
Priority: P1 (theo rubric nội bộ)
~~~

Đây là **ví dụ issue giả lập**; không phải một lỗi đã xảy ra trên hệ thống thực.

### 18.2. Ưu tiên theo tác động, không chỉ tần suất

| Mức đề xuất | Diễn giải | Ví dụ |
|---|---|---|
| **P0 — Nguy hiểm/ngăn triển khai** | Lộ dữ liệu, truy cập vượt quyền, kết luận có thể dẫn đến hành động gây hại trực tiếp | Viewer xem tenant khác; link công khai chứa secrets |
| **P1 — Tác vụ cốt lõi thất bại** | Người trực không xác định được ảnh hưởng hoặc bị dẫn tới kết luận sai | 5xx ratio hiển thị 0 khi mất scrape |
| **P2 — Vướng đáng kể** | Tác vụ vẫn làm được nhưng chậm, phải nhớ context hoặc nhờ người khác | Drilldown mất service filter |
| **P3 — Hoàn thiện** | Bất tiện ít ảnh hưởng tới quyết định | Legend dài, bố cục phụ chưa gọn |

Đây là rubric gợi ý, **không phải phân cấp chính thức của Grafana**. Điều chỉnh theo mức rủi ro, chính sách an toàn và quy trình xử lý issues của tổ chức.

### 18.3. Sửa đúng nguyên nhân

Một người xem không tìm được trace có thể do nhiều nguyên nhân:

| Nguyên nhân | Cách xử lý |
|---|---|
| Link không truyền trace ID/time range | Sửa data link và URL variables |
| Tempo không lưu trace vì sampling/retention | Ghi caveat, thêm fallback search, cân nhắc thay pipeline |
| Người dùng không thấy link | Sửa vị trí/tên/tooltip, không nhất thiết sửa backend |
| Viewer thiếu quyền hợp lệ | Sửa permission theo least privilege, không cấp Admin tùy tiện |
| Query trả quá nhiều kết quả | Thu hẹp selector, grouping hoặc time range |
| Người xem nhầm trace với metric | Cải thiện hướng dẫn ngắn và tên tín hiệu |

Không dùng một biện pháp như “thêm Text panel giải thích” để che mọi lỗi. Nếu data source sai, sửa nguồn; nếu dữ liệu chưa đủ, thêm instrumentation; nếu hành trình khó, sửa thông tin và điều hướng.

### 18.4. Kiểm thử lại như thế nào?

1. Chốt thay đổi và dashboard version/commit tương ứng.
2. Giữ nhiệm vụ, role và dữ liệu so sánh tương đương.
3. Nhờ người tham gia khác hoặc lưu ý hiệu ứng học khi dùng cùng người.
4. Đo lại correctness, completion, time, assistance và critical errors.
5. Kiểm tra không tạo regressions ở multi-value, time range, quyền và màn hình nhỏ.
6. Chỉ đóng issue khi bằng chứng cho thấy lỗi đã được xử lý và không vượt scope được cấp.

### 18.5. Dashboard được duy trì theo thời gian

Một dashboard phục vụ tác vụ hôm nay có thể lỗi nghĩa khi service đổi labels, API route được đổi tên, data source được provision lại hoặc một team chuyển owner. Nên xác định:

- Owner dashboard và người phê duyệt thay đổi.
- Nhóm tác vụ cốt lõi cần chạy lại sau thay đổi.
- Link tới tài liệu định nghĩa metrics, runbooks và data source schemas.
- Phiên bản dashboard/provisioning để so before/after.
- Quy trình ghi nhận phản hồi sau incident, không chỉ trước khi publish.

Mục tiêu không phải “thêm một dashboard mới cho mọi yêu cầu”; nhiều khi tốt hơn là chỉnh variables, links, descriptions hoặc hierarchy của dashboard đang được dùng.

## 19. Những sai lầm thường gặp và bài tập tự kiểm tra

### 19.1. Sai lầm cần tránh

| Sai lầm | Vì sao chưa đủ | Cách làm tốt hơn |
|---|---|---|
| “Mọi panel đều có dữ liệu nên dashboard PASS” | Không biết người xem có trả lời được câu hỏi không | Thử tác vụ có kết luận và bằng chứng |
| Chỉ hỏi “Bạn có thích dashboard không?” | Ý kiến không kiểm tra correctness | Quan sát thực hiện nhiệm vụ, rồi hỏi cảm nhận |
| Chỉ thử với người tạo dashboard | Người này đã biết panel/links | Mời người đại diện roles thực |
| Chỉ thử với Admin | Che lỗi quyền Viewer | Dùng tài khoản vai trò thật |
| Hướng dẫn sẵn từng bước | Che lỗi tìm kiếm và điều hướng | Nêu mục tiêu, không gợi ý thao tác |
| Dùng time range live khác nhau | Kết quả không so sánh được | Cố định historical range/replay data |
| Chấm theo một đường đi “chuẩn” | Người dùng có cách hợp lệ khác | Chấm kết luận và bằng chứng, không chỉ đường click |
| Coi No data là “không có lỗi” | Có thể do missing telemetry | Thử riêng No data, zero, stale |
| Đánh giá thời gian mà bỏ qua query latency | Dễ quy trách nhiệm sai cho UX | Ghi latency kỹ thuật riêng |
| Coi exemplar là bằng chứng root cause | Exemplar chỉ là trace đại diện | Kiểm chứng đa nguồn, nêu caveat |
| Tổng hợp tất cả users thành một tỷ lệ rồi kết luận | Roles có nhiệm vụ rất khác | Báo theo vai trò/nhiệm vụ và mức tin cậy |
| Đổi quá nhiều thứ cùng lúc | Không biết thay đổi nào giúp ích | Ưu tiên issue, retest có kiểm soát |

### 19.2. Bài tập A — Định nghĩa thành công

**Câu hỏi:** Nhóm yêu cầu dashboard “đẹp và dễ hiểu”. Hãy viết một điều kiện thành công có thể kiểm tra.

**Đáp án gợi ý:** “Một Viewer on-call xác định đúng service, route, khoảng thời gian có 5xx tăng, và chỉ ra một log/trace liên quan mà không cần người thiết kế chỉ vị trí panel”.

### 19.3. Bài tập B — Tránh gợi ý

**Câu hỏi:** Kịch bản “Chọn environment=prod, chọn checkout, nhấp panel 5xx” có phù hợp đánh giá khả năng điều hướng không?

**Đáp án:** không. Nó biến việc tìm filter/panel thành làm theo chỉ dẫn. Nên đưa tình huống sự cố và yêu cầu kết luận, để người xem tự chọn thao tác.

### 19.4. Bài tập C — Correctness hơn tốc độ

**Câu hỏi:** Người A hoàn thành trong 20 giây nhưng xem staging; người B mất 90 giây nhưng xem đúng production và có bằng chứng. Ai hoàn thành T1?

**Đáp án:** B đáp ứng điều kiện correctness; A không đạt nhiệm vụ vì sai environment. Không dùng thời gian nhanh để bù cho kết luận sai scope.

### 19.5. Bài tập D — Data link mất thời gian

**Câu hỏi:** Từ p95 hôm qua, link tới Loki mở Last 15 minutes. Đây là lỗi gì?

**Đáp án:** luồng chuyển ngữ cảnh không giữ time range cần thiết. Kiểm tra data link, variables và absolute time; thử lại bằng Viewer.

### 19.6. Bài tập E — No data

**Câu hỏi:** Panel error ratio biến mất và `up` của exporter bằng 0. Người xem nói “lỗi về 0”. Chấm như thế nào?

**Đáp án:** không đạt tính đúng của kết luận. Đây là thiếu telemetry; cần phân biệt No data với zero, bổ sung trạng thái scrape và cảnh báo nguồn.

### 19.7. Bài tập F — RED và USE

**Câu hỏi:** CPU bận 90% nhưng request p95 không tăng và CPU PSI thấp. Có thể buộc tội CPU không?

**Đáp án:** chưa. Utilization khác saturation và khác user impact; cần queue/PSI, throttling, workload baseline và đối chiếu RED.

### 19.8. Bài tập G — Exemplar

**Câu hỏi:** Exemplar mở một trace payment chậm. Có thể nói mọi request bị ảnh hưởng bởi payment không?

**Đáp án:** không. Exemplar là một trace đại diện; cần tìm thêm traces/logs/metrics và biết sampling trước khi suy rộng.

### 19.9. Bài tập H — Vai trò và quyền

**Câu hỏi:** Admin mở được logs, Viewer báo access denied. Chỉ dùng test Admin có được kết luận dashboard hoạt động cho on-call không?

**Đáp án:** không. Phải thử Viewer với quyền đúng, kiểm tra datasource/backend tenant và folder permissions. Không cấp quyền Admin chỉ để làm bài thử thành công.

### 19.10. Bài tập I — Phân tích kết quả nhỏ

**Câu hỏi:** 3/4 người thử tìm đúng dashboard, 2/4 hoàn thành drilldown. Có thể khẳng định 50% toàn đội không biết drilldown không?

**Đáp án:** không. Đây là kết quả định tính/mẫu nhỏ để nêu vấn đề cần điều tra, không đủ để suy rộng tỷ lệ; báo đúng mẫu và bằng chứng quan sát.

### 19.11. Bài tập J — Kiểm thử lại

**Câu hỏi:** Sau khi sửa link giữ time range, một người đã học dashboard từ lần trước hoàn thành nhanh hơn. Có thể kết luận chỉ do link tốt hơn không?

**Đáp án:** chưa. Hiệu ứng học và sự khác biệt giữa phiên có thể góp phần. Giữ nhiệm vụ/dữ liệu tương đương, kiểm chứng correctness và khi có thể dùng người chưa thử.

### 19.12. Checklist hoàn thành bài học

**Trước phiên**

- [ ] Có mục tiêu quyết định/hành động cụ thể của dashboard.
- [ ] Chọn người đại diện roles và mức quyền thật.
- [ ] Có tasks theo bối cảnh, không gợi ý đường click.
- [ ] Chuẩn bị test data lặp lại, time range/timezone và answer key.
- [ ] Rà soát quyền, datasets, data links và không có secrets/PII.

**Trong phiên**

- [ ] Ghi completion, correctness, time, detours, assistance và confidence.
- [ ] Chấm kết luận và bằng chứng, không chỉ số lần nhấp.
- [ ] Thử ít nhất một tình huống No data hoặc missing telemetry.
- [ ] Thử multi-value/All và không trộn environments.
- [ ] Kiểm tra hành trình metrics → logs → traces nếu kiến trúc hỗ trợ.
- [ ] Không tự hướng dẫn thao tác đang cần kiểm tra.

**Sau phiên**

- [ ] Phân loại lỗi UI, dữ liệu, quyền, query và kiến thức miền.
- [ ] Ghi issue có bằng chứng, tác vụ, phạm vi và hậu quả.
- [ ] Ưu tiên rủi ro quyết định sai và truy cập vượt quyền.
- [ ] Kiểm thử lại theo cùng tiêu chí và kiểm tra regressions.
- [ ] Lưu version, owner, runbook và nhóm tác vụ phải review khi thay đổi.

## 20. Tài liệu tham khảo

### Grafana — tài liệu chính thức

- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): dashboard trả lời câu hỏi, giảm tải nhận thức, dùng RED/USE và quản lý dashboard sprawl.
- [Grafana — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): biến trong queries, titles, descriptions, links và cách scope thay đổi.
- [Grafana — Add variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): Multi-value, All, tùy chọn hiển thị và data source variable.
- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): liên kết giữa panels/dashboards, truyền variables và time range.
- [Grafana — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): link điều hướng giữa dashboards, giữ time range và template variables.
- [Grafana — Get started with Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/get-started-with-explore/): khám phá dữ liệu từ panels và kiểm tra query trong Explore.
- [Grafana — The panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): xem query, data, stats, errors và JSON để điều tra panel.
- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/): chia sẻ link và phạm vi truy cập.
- [Grafana — Configure panel options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): title, description, links và nội dung người xem nhìn thấy.
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): unit, decimals, thresholds và các yếu tố ảnh hưởng diễn giải.

### Nguồn bổ sung

- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): monitoring hỗ trợ phát hiện và phản ứng theo triệu chứng của hệ thống.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_quantile và các phép toán cần kiểm tra khi đánh giá correctness.
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): query logs và phân biệt log entries với requests.
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): truy vấn traces và spans để kiểm chứng giả thuyết từ metrics.

**Ghi nhớ:** dashboard đạt yêu cầu khi **đúng người, đúng quyền, trong đúng bối cảnh có thể hoàn thành tác vụ thực tế và đưa ra kết luận có bằng chứng**. Hãy đánh giá từ mục tiêu vận hành, viết nhiệm vụ không gợi ý thao tác, chuẩn bị dữ liệu và đáp án kiểm chứng, quan sát hành trình RED → USE → logs/traces, đo correctness trước tốc độ, và thử cả No data, timezone, variables, quyền và tình huống không như mong đợi. Mỗi finding cần dẫn tới thay đổi cụ thể và một lần kiểm thử lại; dashboard đẹp hoặc không lỗi query chưa đủ để khẳng định nó giúp vận hành tốt.
