# Phân biệt thời điểm phát sinh, tiếp nhận và xử lý dữ liệu

## Mục tiêu học tập

Trong chương **Tính kịp thời** của module **DATA_QUALITY**, một bản ghi không chỉ có câu hỏi “dữ liệu đã tới hay chưa?” mà còn có ba câu hỏi về thời gian: **sự kiện thực sự phát sinh khi nào, hệ thống nhận được khi nào, và pipeline xử lý xong khi nào?** Nếu trộn những mốc này, một đơn hàng đến muộn có thể bị tính sang sai ngày; một pipeline xử lý chậm có thể bị nhầm là mạng truyền chậm; hoặc một sự kiện có đồng hồ sai vẫn được báo là “đúng hạn”.

Bài học giúp người học đánh giá chất lượng dữ liệu theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, với trọng tâm là thiết kế mốc thời gian, đo độ trễ và giám sát pipeline. Các ví dụ kết hợp **data profiling**, quy tắc và chỉ số DQ, xử lý bản ghi lỗi, **PostgreSQL** và **Java 17**.

Sau bài này, người học có thể:

1. Phân biệt **event time** (thời điểm phát sinh), **receive/ingestion time** (thời điểm tiếp nhận) và **processing time** (thời điểm xử lý), đồng thời nhận biết những mốc phụ như thời gian nguồn phát, thời gian công bố và thời điểm kiểm tra.
2. Tính **độ trễ nguồn → tiếp nhận**, **độ trễ tiếp nhận → xử lý**, và **độ trễ đầu cuối**, xác định đúng thành phần gây chậm.
3. Xác định **SLA, grain, tập bản ghi kỳ vọng, tử số, mẫu số, PASS/FAIL/UNKNOWN** và ranh giới của từng phép đo.
4. Phát hiện **timestamp NULL, sự kiện đến muộn, đồng hồ lệch, sự kiện đến sai thứ tự, retry** và trường hợp pipeline chưa hoàn tất.
5. Viết truy vấn **PostgreSQL** và chương trình **Java 17** để phân loại chỉ số kịp thời, kể cả những sự kiện chưa từng tới hệ thống tiếp nhận.
6. Áp dụng **watermark, grace period, phân vùng thời gian, trạng thái tạm tính/chính thức và backfill** để bảo vệ độ tin cậy của báo cáo.

> **Ý chính:** Thời điểm phát sinh, thời điểm tiếp nhận và thời điểm xử lý đại diện cho **ba sự kiện kỹ thuật/nghiệp vụ khác nhau**. Không được thay một mốc thiếu bằng mốc khác mà vẫn gọi chỉ số là cùng một phép đo.

## 1. Ba mốc thời gian trả lời ba câu hỏi khác nhau

Giả sử một khách hàng hoàn tất thanh toán lúc **10:00**, hệ thống thu thập dữ liệu nhận thông điệp lúc **10:04**, và pipeline xác minh, chuẩn hóa rồi ghi bảng phục vụ lúc **10:07**. Ba timestamp phải có ý nghĩa được mô tả rõ.

| Mốc | Tên trường gợi ý | Câu hỏi trả lời | Nơi tạo mốc |
|---|---|---|---|
| **Thời điểm phát sinh** | **event_at**, **occurred_at** | Biến cố nghiệp vụ xảy ra khi nào? | Hệ thống ghi nhận sự kiện nghiệp vụ, thiết bị hoặc nguồn thẩm quyền |
| **Thời điểm tiếp nhận** | **received_at**, **ingested_at** | Nền tảng dữ liệu nhận và ghi nhận sự kiện tại ranh giới nào? | Gateway, broker hoặc landing zone theo hợp đồng |
| **Thời điểm xử lý** | **processed_at** | Bước xử lý đã kết thúc thành công khi nào? | Worker/transform hoặc dịch vụ xử lý dữ liệu |

Trong bài này, **received_at** là lúc hệ thống tiếp nhận đã **ghi bền vững** thông điệp vào landing/broker đã chọn; **processed_at** là lúc bước kiểm tra/chuyển đổi và ghi kết quả của pipeline minh họa đã **thành công**. Đó là các định nghĩa có chủ ý. Ở một hệ thống khác, “received” có thể là lúc API nhận request, còn “processed” là lúc job bắt đầu thay vì kết thúc. Nếu không chỉ rõ điểm đặt đồng hồ, cùng một trường có thể bị hai nhóm hiểu khác nhau.

~~~mermaid
flowchart LR
    A["10:00<br/>Sự kiện phát sinh<br/>event_at"] --> B["10:04<br/>Đã nhận ở landing<br/>received_at"]
    B --> C["10:07<br/>Xử lý thành công<br/>processed_at"]
    A -. "4 phút<br/>event → receive" .-> B
    B -. "3 phút<br/>receive → process" .-> C
~~~

**Tổng độ trễ đầu cuối = 7 phút**, gồm **4 phút tới khâu tiếp nhận** và **3 phút từ tiếp nhận tới xử lý**. Việc tổng cộng đúng trong trường hợp này dựa trên các mốc thời gian đáng tin, cùng một sự kiện, cùng đồng hồ tham chiếu và không có mốc trung gian bị định nghĩa chồng lấn.

### 1.1. Những mốc khác dễ bị gọi nhầm

| Trường bổ sung | Ý nghĩa | Khác gì so với ba mốc chính? |
|---|---|---|
| **source_emitted_at** | Nguồn phát thông điệp ra broker/API lúc nào | Có thể trễ sau khi nghiệp vụ phát sinh |
| **queued_at** | Thông điệp được đưa vào hàng đợi lúc nào | Giúp tách thời gian mạng với thời gian chờ queue |
| **processing_started_at** | Worker bắt đầu xử lý lúc nào | Khác với thời điểm xử lý **hoàn tất** |
| **published_at** | Kết quả được công bố cho consumer lúc nào | Có thể muộn hơn processed_at |
| **business_effective_at** | Quyết định hoặc giá trị có hiệu lực nghiệp vụ từ khi nào | Có thể là ngày hẹn trước, không phải lúc sự kiện được ghi |
| **checked_at / evaluated_at** | Kiểm tra DQ được chạy khi nào | Dùng đánh giá trạng thái chưa tới/chưa xử lý; không thay mốc nghiệp vụ |
| **source_watermark_at** | Mốc event time mà hệ thống tuyên bố đã xử lý đủ theo một chính sách | Không đồng nghĩa bản ghi nào có event_at trước đó cũng chắc chắn tồn tại |

Ví dụ một hợp đồng có hiệu lực từ ngày 01/12 nhưng được ký ngày 25/11, nhận vào hệ thống ngày 26/11, xử lý ngày 27/11. **Ngày hiệu lực** không phải **ngày ký**, **ngày nhận** hay **ngày xử lý**. Phân tích phải chọn đúng loại thời gian tương ứng với câu hỏi.

### 1.2. Không phải mọi nguồn đều cung cấp event time đáng tin

Timestamp từ thiết bị khách hàng có thể bị chỉnh đồng hồ; nguồn phát sự kiện có thể gửi timestamp ở dạng local không có múi giờ; một batch CSV có thể ghi **ngày nghiệp vụ** nhưng không có giờ. Khi chưa xác minh được nguồn thời gian, không nên tự coi event_at là thời điểm tuyệt đối chính xác để đánh giá SLA từng phút.

Nếu **event_at** bị thiếu, có thể vẫn đánh giá **thời gian từ tiếp nhận tới xử lý** khi hai mốc này đáng tin. Nhưng **không thể** đánh giá chính xác độ trễ từ sự kiện tới tiếp nhận hoặc đầu cuối chỉ bằng cách lấy received_at thay thế event_at.

## 2. Ba đại lượng độ trễ và cách tính

Với cùng một sự kiện, đặt:

- **Tₑ:** event_at — lúc sự kiện phát sinh;
- **Tᵣ:** received_at — lúc nền tảng ghi nhận tiếp nhận;
- **Tₚ:** processed_at — lúc pipeline hoàn thành thành công.

Ba đại lượng:

~~~text
Độ trễ tiếp nhận  L_receive = Tᵣ - Tₑ
Độ trễ xử lý     L_process = Tₚ - Tᵣ
Độ trễ đầu cuối  L_e2e     = Tₚ - Tₑ

Khi mọi mốc hợp lệ:
L_e2e = L_receive + L_process
~~~

Tùy hợp đồng, SLA có thể là **L_receive ≤ 5 phút**, **L_process ≤ 3 phút**, **L_e2e ≤ 8 phút**. Đây là **ba SLA khác nhau**, không nên thay thế cho nhau.

### 2.1. Một bản ghi có thể đạt một SLA nhưng trượt SLA khác

Ví dụ: sự kiện phát sinh 10:00, nhận 10:07, xử lý 10:08.

- L_receive = **7 phút** ⇒ **FAIL** SLA tiếp nhận 5 phút.
- L_process = **1 phút** ⇒ **PASS** SLA xử lý 3 phút.
- L_e2e = **8 phút** ⇒ **PASS** SLA đầu cuối 8 phút, vì ranh giới được định nghĩa là **≤**, không phải **<**.

Không có mâu thuẫn trong ba kết luận này. Chúng kiểm tra những giai đoạn khác nhau. Nếu chỉ báo “data timeliness = PASS” mà không ghi tên SLA, người vận hành sẽ bỏ lỡ việc khâu tiếp nhận đang trễ.

Ví dụ khác: sự kiện 10:00, nhận 10:02, xử lý 10:10. Khâu tiếp nhận **đạt 2 phút**, nhưng khâu xử lý mất **8 phút**, kéo độ trễ đầu cuối lên **10 phút**. Cần kiểm tra backlog, CPU/IO, transform, retry hoặc độ trễ dependency, không chỉ mạng.

### 2.2. Độ trễ âm là dấu hiệu cần điều tra

Nếu **received_at sớm hơn event_at**, không vội nói dữ liệu “siêu nhanh” hay cho PASS. Có thể:

- Đồng hồ trên nguồn và máy tiếp nhận bị lệch.
- Một bên ghi UTC, bên kia gắn nhầm UTC cho giờ Việt Nam.
- Event_at mang ý nghĩa **thời điểm có hiệu lực trong tương lai**, không phải lúc biến cố phát sinh.
- Giá trị timestamp bị parse sai, cập nhật lại hoặc lấy nhầm trường.
- Dữ liệu ghép với sự kiện khác qua khóa không chính xác.

Quy tắc minh họa trong bài phân loại **received_at < event_at** là **UNKNOWN_TIME_ORDER** để xác minh. Một chính sách khác có thể coi đây là **FAIL** của rule thứ tự timestamp; dù vậy, không được tính độ trễ âm thành “đạt SLA” mà không có giải thích.

Nếu **processed_at < received_at**, cần kiểm tra đồng hồ, thứ tự commit và cách đặt timestamp. Hai mốc này phải mô tả cùng một lần xử lý; không lấy processed_at của lần replay cũ ghép với received_at của lần replay mới.

### 2.3. SLA theo thời gian đã hoàn thành và theo trạng thái còn chờ

Với một sự kiện **đã được xử lý**, độ trễ được xác định từ timestamp hoàn tất. Nhưng với sự kiện **chưa tới** hoặc **chưa xử lý xong**, không được làm nó biến mất khỏi mẫu số nếu nguồn biết sự kiện phải có.

Dùng một **checked_at cố định**:

~~~text
Sự kiện chưa được nhận:
  Nếu checked_at > event_at + receive_SLA
      => FAIL_OVERDUE_RECEIPT (đã quá hạn nhận)
  Nếu vẫn trong hạn
      => UNKNOWN_PENDING_RECEIPT (chưa thể kết luận thành công)

Sự kiện đã nhận nhưng chưa xử lý:
  Nếu checked_at > received_at + process_SLA
      => FAIL_OVERDUE_PROCESSING
  Nếu vẫn trong hạn
      => UNKNOWN_PENDING_PROCESSING

Sự kiện chưa xử lý xong:
  Nếu checked_at > event_at + e2e_SLA
      => FAIL_OVERDUE_E2E
  Nếu vẫn trong hạn
      => UNKNOWN_PENDING_E2E
~~~

Dấu **>** được dùng cho quá hạn. Chính xác tại thời điểm deadline, một sự kiện vẫn có thể hoàn thành đúng ranh giới, nên chưa gọi FAIL cho trường hợp còn chờ ở đúng mốc đó.

Đây là đánh giá **SLA tại thời điểm kiểm tra**, không khẳng định sự kiện bị mất vĩnh viễn. Khi bản ghi đến sau, trạng thái hiện hành có thể trở thành “đã hoàn tất muộn”, còn lịch sử cho biết nó **đã trượt SLA**.

## 3. Chốt tập đo và mẫu số trước khi đo độ trễ

Chỉ số kịp thời dễ bị làm đẹp nếu chỉ tính trên những bản ghi đã tới và đã xử lý. Ví dụ một pipeline mất 20% sự kiện hoàn toàn có thể báo “100% xử lý trong 3 phút” trên 80% còn lại.

### 3.1. Ba tập dữ liệu cần phân biệt

- **U_expected:** sự kiện *được kỳ vọng phát sinh* theo log nguồn, manifest, outbox hoặc danh sách sự kiện thẩm quyền.
- **U_received:** sự kiện đã xuất hiện tại ranh giới tiếp nhận được chọn.
- **U_processed:** sự kiện có bằng chứng đã hoàn tất bước xử lý theo hợp đồng.

Trong hệ thống đúng kỳ vọng và đã chốt, **U_processed** thường thuộc **U_received**, và **U_received** thuộc **U_expected**, sau khi giải quyết bản ghi bất thường. Tuy nhiên retry, replay, nhận ngoài nguồn hoặc sai khóa có thể khiến quan hệ này không hiển nhiên; cần đối soát bằng **event_id/khóa nghiệp vụ**.

Khi nguồn có bản ghi **đã phát** nhưng kho không nhận, không thể tự tìm bản ghi thiếu chỉ bằng truy vấn bảng landing. Cần **source outbox, delivery manifest hoặc nguồn thống kê kỳ vọng độc lập** để đưa nó trở lại mẫu số.

### 3.2. Hợp đồng phép đo

| Thành phần | Cần ghi rõ | Ví dụ trong bài |
|---|---|---|
| **Đối tượng/grain** | Một sự kiện là một đơn vị đếm | Một event_id, không phải một order_id |
| **Nguồn kỳ vọng** | Đâu là danh sách sự kiện phải tới? | Sổ sự kiện nguồn đã đối soát |
| **Phạm vi** | Kênh, product, loại sự kiện, kỳ nghiệp vụ | Các event nguồn thuộc lô thử nghiệm |
| **Time semantics** | Event, received, processed đo tại ranh giới nào? | Nhận bền vững và xử lý hoàn tất |
| **Thời điểm chốt** | Cửa sổ event time, timezone, watermark và grace period | Snapshot được kiểm tra lúc 10:12 UTC+07 |
| **SLA** | Giới hạn, toán tử, điều kiện miễn trừ | Nhận ≤5 phút; xử lý ≤3; đầu cuối ≤8 |
| **Tử số P** | Sự kiện được chứng minh đáp ứng SLA | Số PASS |
| **Mẫu số D** | Số sự kiện trong tập được yêu cầu đánh giá | 10 sự kiện từ nguồn, kể cả chưa nhận |
| **FAIL / UNKNOWN** | Trường hợp quá hạn, sai thứ tự, thiếu timestamp | Tách riêng theo mã lý do |
| **Owner / action** | Ai xử lý từng giai đoạn? | Ingestion, transform, chủ dữ liệu nguồn |

Với từng phép đo, nếu mọi sự kiện đều được phân loại đúng một nhãn:

~~~text
D = P + F + Q

Strict pass rate = 100 × P / D
Failure rate     = 100 × F / D
Unknown rate     = 100 × Q / D

Observed pass rate = 100 × P / (P + F)
  (chỉ trên những trường hợp đã kết luận PASS/FAIL)
~~~

**Strict pass rate** không tính UNKNOWN là đã chứng minh đạt. **Observed pass rate** chỉ dùng khi ghi rõ cách chọn mẫu và công bố Q, vì loại bỏ các sự kiện không xác minh được thường khiến tỷ lệ trông tốt hơn.

Khi **D = 0**, trả **N/A**, không mặc định 100%. Song song cần đo **source count, received count, processed count, quarantined count** để phát hiện nguồn hoặc pipeline bất ngờ trống.

## 4. Bộ dữ liệu xuyên suốt: 10 sự kiện và ba SLA

Giả định một hệ thống nhận sự kiện đơn hàng. Sổ nguồn xác nhận có **10 event_id** phải được theo dõi. Thời điểm kiểm tra là **10:12:00 ngày 05/11/2026 theo UTC+07**.

Để đơn giản, tất cả timestamp có giờ trong bảng thuộc **cùng ngày**; dấu “—” nghĩa là NULL/không có bằng chứng. E109 có event_at thiếu, nhưng **event_id** vẫn tồn tại trong sổ nguồn. E110 là sự kiện nguồn đã xác nhận, **chưa có** tại landing/đích; dòng của E110 xuất hiện trong bảng đối soát vì nối **từ sổ nguồn**.

Các SLA minh họa:

- **Receive SLA:** thời điểm tiếp nhận không muộn hơn **5 phút** sau event_at.
- **Process SLA:** thời điểm xử lý hoàn tất không muộn hơn **3 phút** sau received_at.
- **End-to-end SLA:** xử lý hoàn tất không muộn hơn **8 phút** sau event_at.
- Nếu thiếu timestamp hoặc thứ tự thời gian không hợp lệ, áp chính sách **PASS/FAIL/UNKNOWN** ở mục 2.3 và 5, không điền timestamp giả.

### 4.1. Mẫu dữ liệu

| Event | event_at | received_at | processed_at | Điều đáng chú ý |
|---|---|---|---|---|
| E101 | 10:00 | 10:01 | 10:02 | Đạt cả ba |
| E102 | 10:00 | 10:07 | 10:08 | Nhận trễ 7 phút; xử lý nhanh |
| E103 | 10:00 | 10:02 | 10:10 | Nhận nhanh, xử lý chậm 8 phút |
| E104 | 10:00 | 10:00 | 10:01 | Nhận ngay tại thời điểm nguồn ghi sự kiện |
| E105 | 10:00 | 10:03 | — | Đã nhận, chưa xử lý khi kiểm tra lúc 10:12 |
| E106 | 10:05 | 10:04 | 10:06 | **Nhận trước lúc được ghi là phát sinh**: bất thường đồng hồ/semantics |
| E107 | 10:00 | 10:05 | 10:07 | Nhận đúng ranh giới 5 phút |
| E108 | 10:00 | 10:02 | 10:05 | Xử lý đúng ranh giới 3 phút |
| E109 | — | 10:01 | 10:02 | Thiếu thời điểm phát sinh |
| E110 | 10:00 | — | — | Có ở nguồn kỳ vọng nhưng chưa tới pipeline |

### 4.2. Tính tay theo từng giai đoạn

| Event | Receive SLA (≤5 phút) | Process SLA (≤3 phút) | End-to-end SLA (≤8 phút) |
|---|---|---|---|
| E101 | PASS: 1 phút | PASS: 1 phút | PASS: 2 phút |
| E102 | **FAIL: 7 phút** | PASS: 1 phút | PASS: **8 phút** |
| E103 | PASS: 2 phút | **FAIL: 8 phút** | **FAIL: 10 phút** |
| E104 | PASS: 0 phút | PASS: 1 phút | PASS: 1 phút |
| E105 | PASS: 3 phút | **FAIL: đang chờ 9 phút >3** | **FAIL: đang chờ 12 phút >8** |
| E106 | **UNKNOWN: thời gian đảo chiều** | PASS: 2 phút | **UNKNOWN: thời gian đảo chiều** |
| E107 | PASS: **5 phút** | PASS: 2 phút | PASS: 7 phút |
| E108 | PASS: 2 phút | PASS: **3 phút** | PASS: 5 phút |
| E109 | **UNKNOWN: thiếu event_at** | PASS: 1 phút | **UNKNOWN: thiếu event_at** |
| E110 | **FAIL: chưa nhận sau 12 phút >5** | **UNKNOWN: chưa có mốc nhận để đo** | **FAIL: chưa hoàn tất sau 12 phút >8** |

**Lưu ý quan trọng với E106:** Nhận lúc 10:04, hoàn tất xử lý lúc 10:06, nên riêng giai đoạn **receive → process** có thời gian hợp lệ là **2 phút**. Nhưng quan hệ **event → receive** đảo chiều; vì thế không nên tính nhận hoặc đầu cuối là PASS, kể cả phép trừ processed_at − event_at có thể ra số dương.

Kết quả đếm từ cả **10 sự kiện kỳ vọng**:

| Phép đo | PASS | FAIL | UNKNOWN | Strict pass rate |
|---|---:|---:|---:|---:|
| Tiếp nhận | **6** | **2** | **2** | **60,00%** |
| Xử lý kể từ tiếp nhận | **7** | **2** | **1** | **70,00%** |
| Đầu cuối | **5** | **3** | **2** | **50,00%** |

Nếu chỉ tính các trường hợp đã phân loại được PASS hoặc FAIL, lần lượt là **6/8 = 75%**, **7/9 ≈ 77,78%**, **5/8 = 62,5%**. Nhưng các tỷ lệ này không nói đã có đủ bằng chứng cho tất cả 10 sự kiện; phải luôn hiển thị **UNKNOWN** và **độ bao phủ nguồn → đích**.

### 4.3. Kết luận vận hành từ từng loại sự cố

- **E102:** khâu tiếp nhận cần điều tra (nguồn phát, connector, mạng, queue đầu vào); bước xử lý sau nhận vẫn đạt SLA.
- **E103:** khâu tiếp nhận không gây chậm; kiểm tra backlog, worker, phụ thuộc và retry của pipeline xử lý.
- **E105:** pipeline đã nhận nhưng **không có dấu hoàn tất**. Tại 10:12 đã quá cả process SLA và E2E SLA; cần kiểm tra job đang chờ, lỗi hoặc bị giữ.
- **E106:** phải xác minh đồng hồ nguồn, timezone và cách sinh event_at; không được tự chữa bằng cách đảo timestamp.
- **E109:** có thể đo xử lý sau nhận, nhưng không thể xác nhận SLA event → receive hoặc event → process.
- **E110:** không xuất hiện ở landing vẫn phải nằm trong báo cáo, nhờ **manifest/outbox nguồn**.

## 5. Thực hành PostgreSQL: xây phép kiểm tra có thể tái lập

Bộ dữ liệu được tạo bằng **bảng tạm PostgreSQL**. Trong thực tế, mỗi hàng ở bảng đối soát phải xuất phát từ danh sách sự kiện nguồn kỳ vọng và được **LEFT JOIN** sang landing/process ledger, không thể chỉ SELECT từ bảng đích vốn không chứa E110.

### 5.1. Khởi tạo dữ liệu

~~~sql
CREATE TEMP TABLE expected_event_progress (
    event_id      text PRIMARY KEY,
    event_at      timestamptz,
    received_at   timestamptz,
    processed_at  timestamptz
);

INSERT INTO expected_event_progress VALUES
('E101',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:01:00+07',
 TIMESTAMPTZ '2026-11-05 10:02:00+07'),
('E102',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:07:00+07',
 TIMESTAMPTZ '2026-11-05 10:08:00+07'),
('E103',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:02:00+07',
 TIMESTAMPTZ '2026-11-05 10:10:00+07'),
('E104',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:01:00+07'),
('E105',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:03:00+07',
 NULL),
('E106',
 TIMESTAMPTZ '2026-11-05 10:05:00+07',
 TIMESTAMPTZ '2026-11-05 10:04:00+07',
 TIMESTAMPTZ '2026-11-05 10:06:00+07'),
('E107',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:05:00+07',
 TIMESTAMPTZ '2026-11-05 10:07:00+07'),
('E108',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:02:00+07',
 TIMESTAMPTZ '2026-11-05 10:05:00+07'),
('E109',
 NULL,
 TIMESTAMPTZ '2026-11-05 10:01:00+07',
 TIMESTAMPTZ '2026-11-05 10:02:00+07'),
('E110',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 NULL, NULL);
~~~

Cột **processed_at** biểu diễn xử lý hoàn tất thành công. Nếu bản ghi bị từ chối hoặc lỗi, một hệ thống thực cần thêm **processing_status**, **failure_at**, **retry_count** và lịch sử attempt để không dùng timestamp “thử xử lý” làm bằng chứng đã hoàn tất.

### 5.2. Profiling ba khoảng độ trễ

~~~sql
SELECT
    event_id,
    event_at,
    received_at,
    processed_at,
    round(
        extract(epoch FROM (received_at - event_at))::numeric / 60,
        2
    ) AS receive_lag_minutes,
    round(
        extract(epoch FROM (processed_at - received_at))::numeric / 60,
        2
    ) AS process_lag_minutes,
    round(
        extract(epoch FROM (processed_at - event_at))::numeric / 60,
        2
    ) AS end_to_end_lag_minutes
FROM expected_event_progress
ORDER BY event_id;
~~~

Trong PostgreSQL, phép trừ **timestamptz** cho ra **interval** giữa hai thời điểm tuyệt đối. Với NULL, hiệu cũng là NULL. **Không COALESCE timestamp thiếu thành giờ hiện tại rồi lưu như độ trễ thực tế.** Giờ kiểm tra chỉ được dùng để quyết định một sự kiện **đang chờ có trượt deadline chưa**, không phải thay mốc đã xảy ra.

Truy vấn này sẽ cho E106 **receive_lag_minutes = −1**, nhưng **−1 không phải kết quả PASS**. Cần phân loại bất thường thời gian thay vì lấy trực tiếp dấu số để so với ngưỡng.

### 5.3. Tạo view phân loại PASS/FAIL/UNKNOWN

Dùng một **checked_at cố định** để có thể tính lại và đối chiếu bằng tay, không để kết quả thay đổi theo thời điểm chạy SQL. Các CASE được viết tách riêng cho ba giai đoạn.

~~~sql
CREATE TEMP VIEW timeliness_assessment AS
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-05 10:12:00+07' AS checked_at,
        interval '5 minutes' AS receive_sla,
        interval '3 minutes' AS process_sla,
        interval '8 minutes' AS end_to_end_sla
)
SELECT
    e.*,
    p.checked_at,
    CASE
        WHEN e.event_at IS NULL
            THEN 'UNKNOWN_EVENT_TIME'
        WHEN e.event_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_EVENT_TIME'
        WHEN e.received_at IS NOT NULL
         AND e.received_at < e.event_at
            THEN 'UNKNOWN_TIME_ORDER'
        WHEN e.received_at IS NOT NULL
         AND e.received_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_RECEIPT'
        WHEN e.received_at IS NULL
         AND p.checked_at > e.event_at + p.receive_sla
            THEN 'FAIL_OVERDUE_RECEIPT'
        WHEN e.received_at IS NULL
            THEN 'UNKNOWN_PENDING_RECEIPT'
        WHEN e.received_at <= e.event_at + p.receive_sla
            THEN 'PASS'
        ELSE 'FAIL_LATE_RECEIPT'
    END AS receive_result,

    CASE
        WHEN e.received_at IS NULL
            THEN 'UNKNOWN_NO_RECEIPT'
        WHEN e.received_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_RECEIPT'
        WHEN e.processed_at IS NOT NULL
         AND e.processed_at < e.received_at
            THEN 'UNKNOWN_TIME_ORDER'
        WHEN e.processed_at IS NOT NULL
         AND e.processed_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_PROCESSING'
        WHEN e.processed_at IS NULL
         AND p.checked_at > e.received_at + p.process_sla
            THEN 'FAIL_OVERDUE_PROCESSING'
        WHEN e.processed_at IS NULL
            THEN 'UNKNOWN_PENDING_PROCESSING'
        WHEN e.processed_at <= e.received_at + p.process_sla
            THEN 'PASS'
        ELSE 'FAIL_SLOW_PROCESSING'
    END AS process_result,

    CASE
        WHEN e.event_at IS NULL
            THEN 'UNKNOWN_EVENT_TIME'
        WHEN e.event_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_EVENT_TIME'
        WHEN e.received_at IS NOT NULL
         AND e.received_at < e.event_at
            THEN 'UNKNOWN_TIME_ORDER'
        WHEN e.processed_at IS NOT NULL
         AND e.received_at IS NULL
            THEN 'UNKNOWN_NO_RECEIPT'
        WHEN e.processed_at IS NOT NULL
         AND e.processed_at < e.received_at
            THEN 'UNKNOWN_TIME_ORDER'
        WHEN e.processed_at IS NOT NULL
         AND e.processed_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_PROCESSING'
        WHEN e.processed_at IS NULL
         AND p.checked_at > e.event_at + p.end_to_end_sla
            THEN 'FAIL_OVERDUE_E2E'
        WHEN e.processed_at IS NULL
            THEN 'UNKNOWN_PENDING_E2E'
        WHEN e.processed_at <= e.event_at + p.end_to_end_sla
            THEN 'PASS'
        ELSE 'FAIL_LATE_E2E'
    END AS end_to_end_result
FROM expected_event_progress AS e
CROSS JOIN params AS p;
~~~

Tại đây **UNKNOWN_TIME_ORDER** là nhãn chưa xác minh do thứ tự timestamp bất thường. Đồng thời, có thể định nghĩa một rule **timestamp_order_validity** riêng để coi điều kiện “received_at phải không sớm hơn event_at” là **FAIL**. Kết quả của rule validity và kết quả latency không được trộn vào cùng một nhãn PASS.

### 5.4. Xem nguyên nhân theo sự kiện

~~~sql
SELECT
    event_id,
    receive_result,
    process_result,
    end_to_end_result
FROM timeliness_assessment
ORDER BY event_id;
~~~

Các trường hợp trọng tâm:

| Event | receive_result | process_result | end_to_end_result |
|---|---|---|---|
| E102 | FAIL_LATE_RECEIPT | PASS | PASS |
| E103 | PASS | FAIL_SLOW_PROCESSING | FAIL_LATE_E2E |
| E105 | PASS | FAIL_OVERDUE_PROCESSING | FAIL_OVERDUE_E2E |
| E106 | UNKNOWN_TIME_ORDER | PASS | UNKNOWN_TIME_ORDER |
| E109 | UNKNOWN_EVENT_TIME | PASS | UNKNOWN_EVENT_TIME |
| E110 | FAIL_OVERDUE_RECEIPT | UNKNOWN_NO_RECEIPT | FAIL_OVERDUE_E2E |

Những nhãn chứa **FAIL** đều có căn cứ theo đúng SLA và mốc quan sát đã quy định. Đối với E110, việc kết luận chưa tới sau deadline dựa vào **danh sách event nguồn độc lập**; nếu chỉ đọc landing, E110 sẽ không xuất hiện và không thể đánh giá.

### 5.5. Tính chỉ số tổng hợp cho ba giai đoạn

~~~sql
WITH counts AS (
    SELECT
        count(*) AS expected_events,
        count(*) FILTER (
            WHERE receive_result = 'PASS'
        ) AS receive_pass,
        count(*) FILTER (
            WHERE receive_result LIKE 'FAIL_%'
        ) AS receive_fail,
        count(*) FILTER (
            WHERE receive_result LIKE 'UNKNOWN_%'
        ) AS receive_unknown,
        count(*) FILTER (
            WHERE process_result = 'PASS'
        ) AS process_pass,
        count(*) FILTER (
            WHERE process_result LIKE 'FAIL_%'
        ) AS process_fail,
        count(*) FILTER (
            WHERE process_result LIKE 'UNKNOWN_%'
        ) AS process_unknown,
        count(*) FILTER (
            WHERE end_to_end_result = 'PASS'
        ) AS e2e_pass,
        count(*) FILTER (
            WHERE end_to_end_result LIKE 'FAIL_%'
        ) AS e2e_fail,
        count(*) FILTER (
            WHERE end_to_end_result LIKE 'UNKNOWN_%'
        ) AS e2e_unknown
    FROM timeliness_assessment
)
SELECT
    *,
    round(
        100.0 * receive_pass / nullif(expected_events, 0), 2
    ) AS receive_strict_pct,
    round(
        100.0 * process_pass / nullif(expected_events, 0), 2
    ) AS process_strict_pct,
    round(
        100.0 * e2e_pass / nullif(expected_events, 0), 2
    ) AS e2e_strict_pct
FROM counts;
~~~

**Kết quả kỳ vọng:**

| expected_events | receive (P/F/Q) | process (P/F/Q) | E2E (P/F/Q) | Strict rates |
|---:|---|---|---|---|
| **10** | **6/2/2** | **7/2/1** | **5/3/2** | **60% / 70% / 50%** |

Các bất biến phải đúng:

~~~text
10 = 6 + 2 + 2    (receive)
10 = 7 + 2 + 1    (process)
10 = 5 + 3 + 2    (end-to-end)
~~~

Lưu riêng **tử số, mẫu số, FAIL, UNKNOWN và mã nguyên nhân**, thay vì chỉ giữ phần trăm. Nếu các đẳng thức phân hoạch không khớp, phép đo đã đếm trùng, làm rơi hoặc chưa phân loại hết đối tượng kỳ vọng.

### 5.6. Kiểm tra độ đầy đủ timestamp và số sự kiện đã tới

~~~sql
SELECT
    count(*) AS expected_events,
    count(event_at) AS with_event_time,
    count(received_at) AS received_events,
    count(processed_at) AS processed_events,
    count(*) FILTER (
        WHERE received_at IS NOT NULL
          AND processed_at IS NULL
    ) AS received_but_unfinished
FROM expected_event_progress;
~~~

Kết quả: **10 kỳ vọng, 9 có event_at, 9 đã nhận, 8 đã xử lý, 1 đã nhận nhưng chưa xong**. Tỷ lệ bao phủ nguồn → tiếp nhận là **9/10 = 90%**, còn nguồn → xử lý là **8/10 = 80%**. Đây là **chỉ số completeness/coverage**, không phải tỷ lệ đạt SLA. Chúng giúp giải thích vì sao kết quả timeliness có UNKNOWN hoặc lỗi overdue.

Nếu bên nhận đã đánh dấu **processed_at** cho bản ghi bị quarantine thay vì chỉ các bản ghi hoàn thành thành công, phải điều chỉnh định nghĩa và truy vấn theo **processing_status** trước khi đo.

### 5.7. Phân tích theo ngày nghiệp vụ và tránh thay mốc thời gian

Muốn tính sự kiện phát sinh trong ngày **05/11/2026 tại Việt Nam**, chọn cửa sổ event time với mốc có timezone rõ:

~~~sql
SELECT count(*) AS known_event_time_rows
FROM expected_event_progress
WHERE event_at >= TIMESTAMPTZ '2026-11-05 00:00:00+07'
  AND event_at <  TIMESTAMPTZ '2026-11-06 00:00:00+07';
~~~

Truy vấn có **9** sự kiện có event_at trong ngày; E109 thiếu event_at nên không thể phân vào ngày theo event time. Muốn đánh giá tính đầy đủ của *mọi event_id kỳ vọng*, phải quản lý E109 trong nhóm **UNKNOWN_EVENT_TIME** hoặc dùng manifest có khóa kỳ, không lặng lẽ loại nó khỏi báo cáo.

Một sự kiện phát sinh **23:59** ngày 05/11 nhưng đến **00:03** ngày 06/11:

- Với báo cáo **ngày phát sinh**, sự kiện thuộc **05/11**.
- Với báo cáo **lưu lượng nhận**, sự kiện thuộc **06/11**.
- Với báo cáo **khối lượng xử lý**, dùng thời điểm hoàn tất xử lý, có thể là ngày sau nữa.

Ba báo cáo có tổng theo ngày khác nhau là điều có thể hợp lý **nếu tên và ngữ nghĩa thời gian được công bố rõ**. Không nên tự gọi khác biệt đó là mâu thuẫn dữ liệu.

## 6. Kiểm tra tương tự bằng Java 17

Java có thể phân loại sự kiện khi pipeline cập nhật trạng thái, hoặc khi job giám sát đánh giá một snapshot đối soát từ nguồn. Ví dụ dùng **Instant** và **Duration**, đảm bảo các mốc thời gian được so theo thời điểm tuyệt đối; múi giờ chỉ phục vụ biểu diễn.

Code minh họa tái tạo **cùng mười sự kiện**, cùng giờ kiểm tra và cùng SLA như PostgreSQL.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.function.Function;

public final class TimelinessInspector {
    enum Verdict { PASS, FAIL, UNKNOWN }

    record EventProgress(
        String eventId,
        Instant eventAt,
        Instant receivedAt,
        Instant processedAt
    ) {}

    record StageResult(Verdict verdict, String reason) {}

    record Assessment(
        StageResult receive,
        StageResult process,
        StageResult endToEnd
    ) {}

    record Counts(long pass, long fail, long unknown) {
        long denominator() { return pass + fail + unknown; }
    }

    private static final Duration RECEIVE_SLA = Duration.ofMinutes(5);
    private static final Duration PROCESS_SLA = Duration.ofMinutes(3);
    private static final Duration E2E_SLA = Duration.ofMinutes(8);

    private static StageResult pass() {
        return new StageResult(Verdict.PASS, "PASS");
    }

    private static StageResult fail(String reason) {
        return new StageResult(Verdict.FAIL, reason);
    }

    private static StageResult unknown(String reason) {
        return new StageResult(Verdict.UNKNOWN, reason);
    }

    static StageResult checkReceive(EventProgress e, Instant checkedAt) {
        if (e.eventAt() == null)
            return unknown("UNKNOWN_EVENT_TIME");
        if (e.eventAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_EVENT_TIME");
        if (e.receivedAt() != null
                && e.receivedAt().isBefore(e.eventAt()))
            return unknown("UNKNOWN_TIME_ORDER");
        if (e.receivedAt() != null
                && e.receivedAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_RECEIPT");
        if (e.receivedAt() == null) {
            return checkedAt.isAfter(e.eventAt().plus(RECEIVE_SLA))
                ? fail("FAIL_OVERDUE_RECEIPT")
                : unknown("UNKNOWN_PENDING_RECEIPT");
        }
        return e.receivedAt().isAfter(e.eventAt().plus(RECEIVE_SLA))
            ? fail("FAIL_LATE_RECEIPT") : pass();
    }

    static StageResult checkProcess(EventProgress e, Instant checkedAt) {
        if (e.receivedAt() == null)
            return unknown("UNKNOWN_NO_RECEIPT");
        if (e.receivedAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_RECEIPT");
        if (e.processedAt() != null
                && e.processedAt().isBefore(e.receivedAt()))
            return unknown("UNKNOWN_TIME_ORDER");
        if (e.processedAt() != null
                && e.processedAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_PROCESSING");
        if (e.processedAt() == null) {
            return checkedAt.isAfter(e.receivedAt().plus(PROCESS_SLA))
                ? fail("FAIL_OVERDUE_PROCESSING")
                : unknown("UNKNOWN_PENDING_PROCESSING");
        }
        return e.processedAt().isAfter(e.receivedAt().plus(PROCESS_SLA))
            ? fail("FAIL_SLOW_PROCESSING") : pass();
    }

    static StageResult checkEndToEnd(EventProgress e, Instant checkedAt) {
        if (e.eventAt() == null)
            return unknown("UNKNOWN_EVENT_TIME");
        if (e.eventAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_EVENT_TIME");
        if (e.receivedAt() != null
                && e.receivedAt().isBefore(e.eventAt()))
            return unknown("UNKNOWN_TIME_ORDER");
        if (e.processedAt() != null && e.receivedAt() == null)
            return unknown("UNKNOWN_NO_RECEIPT");
        if (e.processedAt() != null
                && e.processedAt().isBefore(e.receivedAt()))
            return unknown("UNKNOWN_TIME_ORDER");
        if (e.processedAt() != null
                && e.processedAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_PROCESSING");
        if (e.processedAt() == null) {
            return checkedAt.isAfter(e.eventAt().plus(E2E_SLA))
                ? fail("FAIL_OVERDUE_E2E")
                : unknown("UNKNOWN_PENDING_E2E");
        }
        return e.processedAt().isAfter(e.eventAt().plus(E2E_SLA))
            ? fail("FAIL_LATE_E2E") : pass();
    }

    static Assessment assess(EventProgress e, Instant checkedAt) {
        return new Assessment(
            checkReceive(e, checkedAt),
            checkProcess(e, checkedAt),
            checkEndToEnd(e, checkedAt)
        );
    }

    static Counts count(
            List<Assessment> rows,
            Function<Assessment, StageResult> pick) {
        long pass = 0, fail = 0, unknown = 0;
        for (Assessment a : rows) {
            switch (pick.apply(a).verdict()) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case UNKNOWN -> unknown++;
            }
        }
        return new Counts(pass, fail, unknown);
    }

    private static Instant minute(Instant base, long offset) {
        return base.plus(Duration.ofMinutes(offset));
    }

    public static void main(String[] args) {
        // 03:00 UTC = 10:00 theo UTC+07, ngày 05/11/2026.
        Instant base = Instant.parse("2026-11-05T03:00:00Z");
        Instant checked = minute(base, 12);

        List<EventProgress> events = List.of(
            new EventProgress("E101", minute(base, 0),
                              minute(base, 1), minute(base, 2)),
            new EventProgress("E102", minute(base, 0),
                              minute(base, 7), minute(base, 8)),
            new EventProgress("E103", minute(base, 0),
                              minute(base, 2), minute(base, 10)),
            new EventProgress("E104", minute(base, 0),
                              minute(base, 0), minute(base, 1)),
            new EventProgress("E105", minute(base, 0),
                              minute(base, 3), null),
            new EventProgress("E106", minute(base, 5),
                              minute(base, 4), minute(base, 6)),
            new EventProgress("E107", minute(base, 0),
                              minute(base, 5), minute(base, 7)),
            new EventProgress("E108", minute(base, 0),
                              minute(base, 2), minute(base, 5)),
            new EventProgress("E109", null,
                              minute(base, 1), minute(base, 2)),
            new EventProgress("E110", minute(base, 0), null, null)
        );

        List<Assessment> results = events.stream()
            .map(e -> assess(e, checked))
            .toList();

        Counts r = count(results, Assessment::receive);
        Counts p = count(results, Assessment::process);
        Counts e2e = count(results, Assessment::endToEnd);

        if (!r.equals(new Counts(6, 2, 2))
                || !p.equals(new Counts(7, 2, 1))
                || !e2e.equals(new Counts(5, 3, 2))) {
            throw new AssertionError("Sai thống kê PASS/FAIL/UNKNOWN");
        }

        System.out.println("Receive " + r);
        System.out.println("Process " + p);
        System.out.println("E2E " + e2e);
    }
}
~~~

Kết quả kỳ vọng:

~~~text
Receive Counts[pass=6, fail=2, unknown=2]
Process Counts[pass=7, fail=2, unknown=1]
E2E Counts[pass=5, fail=3, unknown=2]
~~~

**Giới hạn của ví dụ:** Hàm nhận danh sách **đã đối soát từ nguồn kỳ vọng**, không chứng minh event_id thực sự đã được phát. Trong production, cần đối soát **source outbox / manifest**, xử lý nhiều attempt, khóa duy nhất, version sự kiện, trạng thái thành công của xử lý và lịch sử sửa/replay. Nếu checked_at sớm hơn ngày tạo sự kiện hoặc nguồn timestamp không đáng tin, kết quả phải được xem xét theo quy tắc hợp đồng; code cố ý giữ những bất thường timestamp ở trạng thái UNKNOWN thay vì tự sửa giờ.

Để tính phần trăm trong Java, nên dùng **BigDecimal** khi cần hiển thị số thập phân và xử lý **D=0** thành N/A. Kết quả phân loại bằng **Instant** không chịu ảnh hưởng timezone mặc định của máy chạy; timezone chỉ được dùng để chuyển đổi ngày nghiệp vụ/hiển thị.

## 7. Cửa sổ event time, processing time và watermark

Trong hệ thống streaming, câu hỏi “đơn hàng của ngày hôm qua” thường phải hiểu theo **event time**. Nhưng một bản ghi xảy ra hôm qua có thể tới hoặc được xử lý hôm nay. Nếu tạo báo cáo theo **received_at** hay **processed_at** mà không nói rõ, số liệu doanh thu/người dùng theo ngày sẽ khác.

### 7.1. Ba cách tổ chức cửa sổ

| Loại cửa sổ | Dựa trên timestamp | Phù hợp | Rủi ro |
|---|---|---|---|
| **Event-time window** | event_at | Báo cáo theo thời điểm nghiệp vụ phát sinh | Dữ liệu đến muộn có thể làm cập nhật kỳ đã phát hành |
| **Ingestion-time window** | received_at | Lưu lượng vào, sức khỏe connector, dữ liệu nhận theo ca | Sự kiện cũ đến hôm nay bị tính vào lưu lượng nhận hôm nay |
| **Processing-time window** | Mốc worker xử lý/hoàn tất theo hợp đồng | Công suất worker, kết quả xử lý theo kỳ vận hành | Không đại diện đúng ngày sự kiện phát sinh |

Một bản ghi **event_at = 23:58 ngày 05/11**, **received_at = 00:04 ngày 06/11**, **processed_at = 00:08 ngày 06/11** sẽ thuộc:

- Ngày **05/11** theo event time.
- Ngày **06/11** theo ingestion time.
- Ngày **06/11** theo processing time.

Cần lưu cả ba mốc để giải thích vì sao số sự kiện “phát sinh”, “đã tiếp nhận” và “đã xử lý” trong ngày khác nhau. Không chọn một mốc rồi đổi tên thành “transaction date” cho mọi báo cáo.

### 7.2. Watermark không phải timestamp lớn nhất quan sát được

**Watermark** thường là tín hiệu về tiến độ xử lý theo **event time**: hệ thống cho biết mình đã xử lý hoặc kỳ vọng đã thấy phần lớn sự kiện tới một mốc event time theo chính sách đã chọn. Nó giúp đóng cửa sổ và xác định late events, nhưng **không tự chứng minh không có bản ghi bị mất**.

- **Max(event_at) quan sát được** chỉ là thời điểm lớn nhất trong các sự kiện đã thấy; không phải watermark đáng tin.
- **Allowed lateness/grace period** là khoảng cho phép sự kiện tới muộn để cập nhật kết quả của cửa sổ.
- **Watermark có thể khác nhau giữa các phân vùng/nguồn**. Nếu một connector ngừng gửi, watermark chung có thể đứng yên hoặc quy tắc loại nguồn idle làm thay đổi khả năng kết luận.
- Một sự kiện đến muộn sau khi chốt phải được **ghi lại, đưa vào correction/backfill theo chính sách**, không tự xóa để tỷ lệ nhìn tốt.

Ví dụ một cửa sổ tính doanh thu sự kiện phát sinh trong ngày 05/11: báo cáo lúc 00:30 ngày 06/11 có thể là **PROVISIONAL** nếu vẫn còn thời gian nhận late events. Sau khi watermark và các bằng chứng nguồn được chấp thuận, báo cáo có thể thành **FINAL**. Một lần backfill sau đó tạo **revision** giữ được kết quả đã công bố trước đây.

### 7.3. Đừng nhầm “kịp thời” với “có đủ dữ liệu”

Một luồng có 100 sự kiện nguồn, nhưng chỉ 60 được nhận và cả 60 xử lý trong 1 phút. Tỷ lệ **thời gian xử lý trên 60 sự kiện đã nhận** có thể là 100%, trong khi **coverage nguồn → xử lý** chỉ 60%.

Nên báo song song:

- Số sự kiện nguồn kỳ vọng.
- Số đã nhận / số chưa tới.
- Số đã xử lý / số pending / số lỗi/quarantine.
- P/F/UNKNOWN cho từng SLA tiếp nhận, xử lý và đầu cuối.
- Sự kiện đến muộn và cập nhật lại kết quả cửa sổ.

Nếu không có nguồn kỳ vọng độc lập, chỉ có thể công bố giới hạn: “đo trên những sự kiện đã quan sát”, không thể gọi là tỷ lệ đầu cuối trên toàn bộ sự kiện phát sinh.

## 8. Các nguyên nhân làm sai chỉ số thời gian

### 8.1. Timezone, offset và DST

Một thời điểm tuyệt đối có thể được biểu diễn bằng nhiều chuỗi:

~~~text
2026-11-05T10:00:00+07:00
2026-11-05T03:00:00Z
~~~

Hai chuỗi trên biểu diễn **cùng một thời điểm**. Nếu hệ thống cắt bỏ offset rồi so như hai local datetime, nó có thể tưởng dữ liệu lệch **7 giờ**.

Lưu ý:

- **PostgreSQL timestamptz** giữ thời điểm tuyệt đối; dạng hiển thị phụ thuộc session timezone.
- **Java Instant** biểu diễn thời điểm tuyệt đối; **LocalDateTime** không mang timezone/offset.
- **Ngày nghiệp vụ** phải có zone cụ thể; ví dụ **Asia/Ho_Chi_Minh**. Những thị trường có DST cần xử lý ngày 23/25 giờ khi đổi giờ, không cộng cứng 24 giờ nếu ngữ nghĩa là ngày theo lịch.
- Khi nguồn chỉ gửi **2026-11-05 10:00:00** không offset, phải biết timezone của nguồn trước khi diễn giải thành Instant.

### 8.2. Clock skew và đồng bộ máy chủ

Nếu client tự tạo event_at, server tiếp nhận tạo received_at, sai số đồng hồ giữa hai máy có thể tạo độ trễ âm hoặc khuếch đại độ trễ thực. Hãy giám sát **NTP/clock synchronization**, khoảng lệch cho phép và độ đáng tin của đồng hồ.

Không nên tự “sửa” mọi độ trễ âm bằng **ABS(received_at − event_at)** hoặc **GREATEST(0, lag)**; hai phép này có thể biến lỗi timestamp thành tỷ lệ PASS giả. Nếu quy tắc cho phép một ngưỡng clock skew, cần ghi rõ ngưỡng, tác động tới SLA và phân loại uncertainty.

### 8.3. Retry, replay và sự kiện đến sai thứ tự

Một sự kiện có thể được phát lại nhiều lần, và những bản copy có:

- Cùng **event_id** nhưng **received_at khác nhau**.
- Cùng event_id nhưng payload/timestamp mâu thuẫn.
- Version 3 đến trước version 2 của cùng đối tượng.
- Một lần nhận thành công nhưng nhiều lần thử xử lý thất bại trước khi thành công.

Cần xác định chính sách:

- Với **receive SLA**, muốn dùng lần nhận đầu tiên vào ranh giới nào? Nên giữ **first_durable_received_at** của event_id, không để replay muộn làm ghi đè.
- Với **process SLA**, có tính từ **lần nhận đầu** đến **hoàn tất thành công lần đầu** hay tính từng attempt riêng? Hai chỉ số có ý nghĩa khác nhau.
- Với replay/backfill, không đếm thêm một event_id nếu grain là **sự kiện nguồn duy nhất**.
- Nếu cùng event_id có payload khác, báo **CONFLICTING_EVENT**, không âm thầm chọn timestamp thuận tiện nhất.

### 8.4. Dữ liệu đúng thứ tự thời gian nhưng sai nguồn

Ba timestamp có thể tăng theo thứ tự đúng nhưng vẫn không đáng tin nếu:

- Số liệu thuộc **hai event_id khác nhau** bị JOIN nhầm.
- processed_at chỉ là lúc worker bắt đầu chứ chưa hoàn tất.
- received_at là thời điểm phát lại, không phải lúc nhận lần đầu.
- event_at do client tự khai báo nhưng không đối soát với nguồn thẩm quyền.
- Một batch bị bỏ rơi trước landing, nên không có record để đo.

**Validity của thứ tự timestamp**, **accuracy của mốc thời gian**, **uniqueness của event_id**, **completeness của tập sự kiện** và **timeliness của pipeline** phải được kiểm soát đồng thời.

## 9. Phát hiện bất thường và ứng cứu vận hành

| Phát hiện | Khả năng nguyên nhân | Hành động |
|---|---|---|
| **FAIL_LATE_RECEIPT** | Source publish chậm, broker backlog, connector/network lỗi | Tách source_emitted_at, queued_at; kiểm tra queue/consumer |
| **FAIL_SLOW_PROCESSING** | Worker thiếu tài nguyên, transform nặng, phụ thuộc phản hồi chậm | Đo queue wait và thời gian thực thi, tăng khả năng xử lý |
| **FAIL_OVERDUE_PROCESSING** | Job đứng, dead-letter, retry không thành công, dependency mất | Kiểm tra trạng thái attempt, DLQ, replay có idempotency |
| **FAIL_OVERDUE_RECEIPT** | Sự kiện có ở nguồn nhưng chưa vào landing | Đối soát outbox/manifest, connector, offset, partition |
| **UNKNOWN_TIME_ORDER** | Clock skew, timezone/mapping sai, dữ liệu join nhầm | Đối chiếu nguồn thời gian, timestamp raw, cấu hình UTC |
| **UNKNOWN_EVENT_TIME** | Nguồn không gửi trường hoặc parser làm mất | Quarantine/đề nghị sửa nguồn, giữ mã lỗi completeness |
| **UNKNOWN_NO_RECEIPT** | Chưa có ranh giới tiếp nhận; không đo được khâu processing | Theo dõi nhận, không gán PASS processing |
| **Volume giảm nhưng SLA trên dữ liệu đến vẫn tốt** | Bản ghi bị mất trước khi đo, kênh bị tắt | Đối soát nguồn kỳ vọng và registry phân vùng |
| **Late arrivals sau FINAL** | Watermark/allowed lateness không phù hợp, backfill | Đánh giá ảnh hưởng và xuất revision có audit |

Không phải mọi lỗi đều cần chặn toàn pipeline. Với một dashboard thống kê, có thể hiển thị dữ liệu **PROVISIONAL** kèm coverage và watermark. Với một quyết định thanh toán, tồn kho hoặc bảo mật, sự kiện chưa xác minh có thể cần **giữ giao dịch** thay vì suy từ một bản ghi đến muộn.

### 9.1. Luồng kiểm soát đề xuất

~~~mermaid
flowchart TD
    A["Danh sách event_id kỳ vọng từ nguồn"] --> B["Đối soát nhận ở landing"]
    B --> C["Đối soát hoàn tất xử lý"]
    C --> D["Chuẩn hóa/kiểm tra timestamp"]
    D --> E["Tính 3 SLA trên cùng checked_at"]
    E --> F{"PASS / FAIL / UNKNOWN"}
    F -->|PASS| G["Công bố khi đủ điều kiện"]
    F -->|FAIL| H["Alert + xác định stage lỗi"]
    F -->|UNKNOWN| I["Bổ sung nguồn, giờ hoặc lịch sử"]
    H --> J["Quarantine / replay / backfill"]
    I --> J
    J --> K["Đánh giá lại cùng cửa sổ"]
    K --> E
~~~

### 9.2. Bản ghi chỉ số cần lưu để so sánh lần đánh giá

Mỗi kết quả nên giữ:

| Trường | Mục đích |
|---|---|
| **metric_id + metric_version** | Biết chính xác SLA, điều kiện, ranh giới và cách xử lý UNKNOWN |
| **event source / data product / grain** | Tránh trộn sự kiện và snapshot |
| **window_start, window_end, timezone** | Biết kỳ nghiệp vụ đo |
| **checked_at, watermark, source_snapshot_id** | Tái hiện quyết định đúng thời điểm |
| **expected_count, received_count, processed_count** | Đo coverage và mất dữ liệu |
| **pass_count, fail_count, unknown_count** | Tính lại tỷ lệ, kiểm tra phân hoạch |
| **reason code, source/partition, stage** | Điều tra và cảnh báo đúng nhóm |
| **PROVISIONAL/FINAL, revision, pipeline version** | So sánh lịch sử khi late events/backfill |

Khi tổng hợp theo nhiều kênh/ngày, **cộng tử số và mẫu số** của các nhóm không trùng nhau rồi mới chia. Không lấy trung bình các tỷ lệ khi phân khúc có số lượng sự kiện khác nhau. Khi thay SLA 5 phút thành 10 phút hoặc đổi mốc received_at từ API sang landing durable, tạo **metric version mới**, không nối hai tỷ lệ như cùng một chuỗi.

## 10. Bài tập thực hành

### Bài 1 — Phân biệt ba mốc

Một giao dịch phát sinh lúc 09:00, broker nhận lúc 09:06, worker bắt đầu chạy lúc 09:07 và hoàn tất lúc 09:12. Hãy xác định **event_at, received_at, processed_at** theo định nghĩa bài học và tính ba khoảng độ trễ. Giải thích vì sao **processing_started_at** không thể tự thay cho processed_at.

### Bài 2 — Tính SLA theo từng bước

SLA nhận ≤5 phút, xử lý ≤3 phút, đầu cuối ≤8 phút. Một event có ba mốc 10:00, 10:07, 10:08. Event có đạt từng SLA không? Nếu báo cáo chỉ “timeliness PASS”, điều gì bị che?

### Bài 3 — Xử lý sự kiện còn chờ

Sự kiện nguồn phát 10:00, nhận lúc 10:03, chưa xử lý xong. Tại checked_at = 10:05 và 10:12, hãy phân loại **process SLA 3 phút** và **E2E SLA 8 phút**. Sử dụng đúng toán tử ranh giới.

### Bài 4 — Truy vết độ trễ âm

Sự kiện ghi event_at = 10:05, received_at = 10:04, processed_at = 10:06. Phép trừ ba độ trễ cho kết quả số nào? Phép đo nào nên là UNKNOWN thay vì PASS? Nêu các nguyên nhân cần kiểm chứng.

### Bài 5 — Mẫu số bị mất

Nguồn có 1.000 event_id, landing nhận 900 và 890 được xử lý xong. Trong 890 sự kiện đã xử lý có 880 sự kiện đạt SLA xử lý. Có thể nói “98,88% tất cả sự kiện nguồn được xử lý đúng hạn” không? Hãy tính tỷ lệ trên tập đã hoàn tất và cho biết điều cần bổ sung để đo SLA của **toàn bộ 1.000**.

### Bài 6 — Đổi cửa sổ báo cáo

Một sự kiện xảy ra 23:59 ngày 05/11, vào landing 00:03 ngày 06/11, được xử lý 00:06 ngày 06/11. Hãy xác định ngày nó thuộc về khi tổng hợp theo event time, ingestion time và processing time, cùng rủi ro nếu dùng ingestion time thay cho event time trong báo cáo doanh thu.

### Bài 7 — Đặt quy tắc giám sát

Hãy thiết kế ba metric **RECEIVE_WITHIN_SLA**, **PROCESS_WITHIN_SLA**, **END_TO_END_WITHIN_SLA** cho một pipeline mà nguồn có outbox. Nêu tên trường timestamp, tập eligible, P/F/Q, cách xử lý pending, rule version, hành động với bản ghi quá hạn và cách giữ lịch sử sau backfill.

### Đáp án và gợi ý

1. **event_at = 09:00**, **received_at = 09:06**, **processed_at = 09:12**. Độ trễ nhận **6 phút**, xử lý sau nhận **6 phút**, đầu cuối **12 phút**. Worker bắt đầu 09:07 chỉ là mốc phụ để tách thời gian chờ và thời gian chạy.
2. Nhận **FAIL** 7>5; xử lý **PASS** 1≤3; đầu cuối **PASS** 8≤8. Chỉ báo PASS chung che lỗi chậm tiếp nhận.
3. **Lúc 10:05:** nhận đã có, processing pending mới 2 phút → **UNKNOWN_PENDING_PROCESSING**; E2E pending 5 phút → **UNKNOWN_PENDING_E2E**. **Lúc 10:12:** processing chờ 9 phút → **FAIL_OVERDUE_PROCESSING**; E2E chờ 12 phút → **FAIL_OVERDUE_E2E**. Ở đúng thời điểm deadline, chưa tự xem pending là FAIL.
4. Theo phép trừ số học: receive lag **−1 phút**, processing lag **2 phút**, E2E lag **1 phút**. Tuy nhiên receive và E2E nên **UNKNOWN_TIME_ORDER** do thứ tự sự kiện bất thường. Kiểm tra đồng hồ, offset, semantic event_at, khóa và nguồn timestamp.
5. Trong 890 event đã hoàn tất, tỷ lệ đạt trên tập được kiểm chứng đó là **880/890 ≈ 98,88%**. Để báo theo **1.000 event kỳ vọng**, phải đối soát 110 sự kiện còn lại theo receive/process, deadline, FAIL/UNKNOWN và checked_at. Không biến tỷ lệ trên 890 thành tỷ lệ toàn nguồn; cũng không coi 900–890 đang chờ là đạt.
6. **Event time: 05/11**; ingestion time và processing time: **06/11**. Nếu dùng ngày nhận thay ngày phát sinh, doanh thu của ngày 05/11 có thể bị thiếu, ngày 06/11 bị cộng tăng.
7. Ví dụ: grain **event_id**, dữ liệu kỳ vọng từ **source outbox**, checked_at cố định, receive SLA ≤5 phút, process SLA ≤3 phút, E2E SLA ≤8 phút. PASS khi chứng minh đúng hạn, FAIL khi hoàn tất muộn hoặc pending đã quá deadline, UNKNOWN khi chưa đủ timestamp hoặc vẫn pending trong hạn. Lưu PASS/FAIL/UNKNOWN, số nguồn kỳ vọng, thời gian, watermark, source snapshot, rule version, mã lỗi và revision sau backfill.

## 11. Checklist trước khi công bố chỉ số kịp thời

- [ ] Đã xác định **consumer, quyết định, sự kiện nghiệp vụ và grain**.
- [ ] Đã mô tả riêng **event_at, received_at, processed_at** và điểm bắt đầu/kết thúc tương ứng.
- [ ] Có **source outbox/manifest** để đếm cả những sự kiện chưa tới landing.
- [ ] Đã chọn **cửa sổ event time / ingestion time / processing time** phù hợp câu hỏi.
- [ ] Có **SLA, toán tử ranh giới, timezone và checked_at** được công bố.
- [ ] Đã tách **receive lag, process lag, end-to-end lag** và phân loại từng SLA riêng.
- [ ] Đã xử lý **timestamp NULL, đảo chiều, clock skew, tương lai, timezone thiếu offset** mà không tự biến thành PASS.
- [ ] Đã phân loại **PASS, FAIL, UNKNOWN**, trong đó pending chưa tới deadline không bị gọi là đã hoàn tất đúng hạn.
- [ ] Đã đo **volume/coverage/quarantine/replay** cùng các tỷ lệ kịp thời.
- [ ] Có chính sách **watermark, grace period, late events, provisional/final, backfill**.
- [ ] Đã xử lý **duplicate event_id, out-of-order, processing attempts và idempotency** theo hợp đồng.
- [ ] Có **owner, severity, alert, quy trình điều tra** và hành động cho từng giai đoạn lỗi.
- [ ] Đã lưu **metric version, source snapshot, tử số/mẫu số, lịch sử kết quả và revision**.
- [ ] Đã xác nhận **tính kịp thời không thay thế độ đầy đủ, hợp lệ, chính xác, nhất quán hay duy nhất**.

**Kết luận:** Để đánh giá dữ liệu có kịp thời hay không, trước hết phải biết **khi nào sự kiện phát sinh, khi nào dữ liệu được tiếp nhận và khi nào xử lý hoàn tất**. Ba mốc sinh ra ba phép đo độ trễ với nguyên nhân và SLA riêng. Kết hợp đối soát sự kiện kỳ vọng, timestamp đáng tin, PostgreSQL/Java, watermark và lịch sử đánh giá giúp DATA_QUALITY tìm đúng điểm nghẽn, không che bản ghi mất hoặc đến muộn, và cung cấp chỉ số có thể dùng an toàn cho quyết định nghiệp vụ.
