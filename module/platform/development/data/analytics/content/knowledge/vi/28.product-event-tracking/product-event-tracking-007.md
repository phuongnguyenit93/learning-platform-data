# Khử sự kiện gửi lại theo mã sự kiện và kiểm tra bản ghi đến muộn

> **Chương:** Theo dõi sự kiện sản phẩm  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Một hành động có thể xuất hiện nhiều lần trong log

Người dùng hoàn tất đặt thuê. Ứng dụng tạo sự kiện `rental_completed` và gửi lên server. Server đã nhận, nhưng phản hồi xác nhận bị mất; SDK **gửi lại chính sự kiện đó**. Nếu nhóm phân tích `COUNT(*)` trên raw log, một đơn có thể bị tính thành hai lần hoàn tất.

Vấn đề thứ hai: một event xảy ra lúc **22:20 ngày 30/06/2026** nhưng vì mạng hoặc queue chậm, pipeline chỉ nhận vào **09:00 ngày 03/07/2026**. Nếu nhóm dữ liệu chốt số tháng 6 ngay đêm 30/06, số hoàn tất và tổng giá trị có thể thay đổi khi truy vấn lại vài ngày sau.

Hai câu hỏi phải được xử lý **độc lập nhưng theo đúng thứ tự**:

1. **Một `event_id` có bao nhiêu lượt giao?** Các bản có cùng payload bất biến hay có xung đột?
2. **Một event thực sự xảy ra khi nào và hệ thống biết nó từ khi nào?** Có vào đúng kỳ báo cáo và cutoff as-of không?

Bài học này xây dựng một pipeline product event tracking từ **raw append-only → canonical events → KPI theo event time**, đồng thời tách retry, xung đột payload và bản ghi đến muộn. Nó giúp người làm phân tích kinh doanh, Python/R, A/B test và funnel không kết luận sai từ số đếm bị lặp hoặc dữ liệu chưa hoàn chỉnh.

**Tất cả dữ liệu, sự kiện, mã đơn và thời điểm trong bài là giả định học tập, không phải thông tin của sản phẩm hay dữ liệu doanh nghiệp thật.**

### Kết quả học tập

Sau bài, bạn có thể:

- Phân biệt **raw delivery**, **logical event**, **order** và **unique user**.
- Định nghĩa `event_id` ổn định khi gửi lại; xác minh payload có bất biến hay không.
- Đưa bản cùng ID/cùng payload về **một canonical event**; quarantine ID có nhiều payload mâu thuẫn.
- Tách **`event_at`** khỏi **`ingested_at`**, áp dụng cutoff `as_of` trước khi dedup.
- Tính **first-arrival latency**, nhận biết retry đến muộn không phải event mới.
- So sánh hai snapshot và giải thích chênh KPI bằng **additions/retractions**.
- Phân biệt watermark, allowed lateness, dữ liệu final/provisional và restatement.
- Tạo phép kiểm tra có thể tái lập bằng Python/pandas, R và PostgreSQL.
- Thiết lập kiểm tra chất lượng, cảnh báo và báo cáo minh bạch cho người ra quyết định.

## 2. Bốn đơn vị đếm không thể thay thế nhau

| Loại bản ghi | Khóa/grain | Câu hỏi trả lời | Rủi ro nếu nhầm |
| --- | --- | --- | --- |
| **Lượt ingest** (*raw delivery*) | `raw_id` | Pipeline đã nhận bao nhiêu lần? | Retry bị tính thành hành động mới |
| **Sự kiện logic** (*logical event*) | `event_id` cùng namespace | Có bao nhiêu hành động được phát một lần? | Cùng ID nhiều payload không được phát hiện |
| **Đơn thuê** (*business entity*) | `order_id` | Bao nhiêu đơn ở trạng thái phù hợp? | Cùng đơn có thể có nhiều event |
| **Người dùng** (*user*) | `user_id` | Bao nhiêu người có hành vi? | Một user nhiều đơn bị nhân |

Một SDK giao nhận kiểu **at-least-once** có thể gửi một logical event hơn một lần. `event_id` dùng để làm xử lý **idempotent**, còn `raw_id` ghi nhận từng lần pipeline thực sự nhận dữ liệu.

**Không dùng `order_id` làm `event_id`:** một đơn có thể có `checkout_started`, `payment_attempted`, `rental_completed`, `rental_cancelled` và sự kiện điều chỉnh. Chúng liên quan cùng order nhưng không phải cùng event.

Ngược lại, **hai event ID khác nhau cùng `order_id` và `event_name`** có thể là instrumentation double-fire hoặc hai chuyển trạng thái khác nhau. Khử gửi lại theo ID không tự giải quyết các quy tắc nghiệp vụ của state machine; cần kiểm toán riêng.

## 3. Hợp đồng product event và hai chiếc đồng hồ

Bộ minh họa có các trường:

| Field | Ý nghĩa | Điều kiện chất lượng |
| --- | --- | --- |
| `raw_id` | ID của mỗi delivery, R01…R14 | Duy nhất, không tái sử dụng |
| `event_id` | ID logical event E101…E111 | Sinh **một lần**, giữ qua retry |
| `event_name` | `checkout_started` / `rental_completed` | Đúng taxonomy được duyệt |
| `user_id` | Người tạo event | Không rỗng theo contract |
| `order_id` | Đơn liên kết | Không rỗng trong ví dụ |
| `event_at` | Khi hành động xảy ra | Có timezone và nguồn thời gian tin cậy |
| `ingested_at` | Khi tầng ingest nhận delivery | Ghi ở server; có thể khác giữa các retry |
| `amount_vnd` | Giá trị của `rental_completed` | Số nguyên VND không âm; checkout là NULL |

**Event time** trả lời “hành động diễn ra khi nào?”. **Ingestion time** trả lời “pipeline biết đến hành động khi nào?”. **Report cutoff** quyết định ở lần tái chạy nào raw delivery được phép tham gia.

~~~text
Hành động của người dùng  -> event_at
       |
SDK offline / retry      -> sent_at (nếu có)
       |
API / queue nhận         -> received_at (nếu có)
       |
Data ingestion           -> ingested_at
       |
Canonical + báo cáo      -> data_as_of / snapshot cutoff
~~~

Trong bài, hai timestamp chính là `event_at` và `ingested_at`. Production có thể bổ sung `sent_at`, `received_at`, `producer_id`, `schema_version`, `session_id`, `trace_id` và offset của queue.

Nếu một producer chỉ bảo đảm ID duy nhất **trong phạm vi của nó**, khóa dedup phải là **(`producer_id`, `event_id`)**, không phải một `event_id` toàn cục. Bộ minh họa này chỉ có **một producer**, nên dùng `event_id` là đủ.

**Điểm thời gian quan trọng:** `event_at` của client có thể bị sai giờ, gửi từ vùng khác hoặc nằm trong tương lai. Cần validate timezone/clock skew; không coi độ trễ âm là “nhanh hơn 0” mà không điều tra.

## 4. Bộ dữ liệu gốc: 14 lượt nhận, 11 ID khác nhau

Cohort giả định gồm các thao tác cuối tháng 6 và đầu tháng 7 năm **2026**, theo múi giờ **Asia/Ho_Chi_Minh (UTC+7)**. Mỗi dòng là một lần nhận raw; tất cả thời điểm không nêu năm trong bảng đều thuộc 2026.

| Raw | Event ID | Event | User / Order | `event_at` (UTC+7) | `ingested_at` (UTC+7) | VND |
| --- | --- | --- | --- | --- | --- | ---: |
| **R01** | E101 | checkout_started | U1 / O1 | 30/06 20:00:00 | 30/06 20:00:03 | — |
| **R02** | E102 | rental_completed | U1 / O1 | 30/06 20:05:00 | 30/06 20:05:04 | **500.000** |
| **R03** | E102 | rental_completed | U1 / O1 | 30/06 20:05:00 | 30/06 20:05:08 | **500.000** |
| **R04** | E103 | checkout_started | U2 / O2 | 30/06 20:10:00 | 30/06 20:10:02 | — |
| **R05** | E104 | rental_completed | U2 / O2 | 30/06 20:15:00 | **01/07 00:05:00** | **1.200.000** |
| **R06** | E105 | checkout_started | U3 / O3 | 30/06 21:00:00 | 30/06 21:00:01 | — |
| **R07** | E106 | rental_completed | U3 / O3 | 30/06 21:06:00 | 30/06 21:06:04 | **800.000** |
| **R08** | E106 | rental_completed | U3 / O3 | 30/06 21:06:00 | **01/07 08:00:00** | **800.000** |
| **R09** | E107 | checkout_started | U4 / O4 | 30/06 22:00:00 | 30/06 22:00:02 | — |
| **R10** | E108 | rental_completed | U4 / O4 | 30/06 22:20:00 | **03/07 09:00:00** | **700.000** |
| **R11** | E109 | checkout_started | U5 / O5 | 30/06 23:00:00 | 30/06 23:00:03 | — |
| **R12** | E110 | rental_completed | U5 / O5 | **01/07 00:02:00** | 01/07 00:02:02 | **600.000** |
| **R13** | E111 | rental_completed | U6 / O6 | 30/06 19:00:00 | 30/06 19:00:03 | **300.000** |
| **R14** | E111 | rental_completed | U6 / O6 | 30/06 19:00:00 | **01/07 12:00:00** | **900.000** |

**Các trường hợp cố ý cài vào ví dụ:**

- **R02/R03 (E102):** cùng ID, cùng nội dung event, chỉ delivery khác → **retry hợp lệ**.
- **R07/R08 (E106):** cùng ID/payload; lần gửi lại tới **ngày hôm sau** → vẫn chỉ là **một event logic**.
- **E104:** event 30/06 đến sau nửa đêm, trễ **3 giờ 50 phút**.
- **E108:** event 30/06 tới tận 03/07 09:00, trễ **58 giờ 40 phút**.
- **E110:** event **thực sự xảy ra 01/07 00:02**, không phải event completed của tháng 6.
- **R13/R14 (E111):** cùng ID, user/order/time nhưng **300.000 khác 900.000** → **xung đột payload**.

Bảng này là **đầu vào duy nhất** cho tất cả phép tính số ở bài. Không cộng thêm ví dụ khác vào 14 raw rows.

## 5. Hợp đồng bất biến khi retry: cùng ID phải cùng payload

Chọn các trường bất biến:

\[
P(e)=(\mathrm{event\_name},\mathrm{user\_id},\mathrm{order\_id},
\mathrm{event\_at},\mathrm{amount\_vnd}).
\]

Với hai raw deliveries \(r_i,r_j\), chúng là retry tương đương nếu:

\[
\mathrm{event\_id}_i=\mathrm{event\_id}_j
\quad\text{và}\quad
P(r_i)=P(r_j).
\]

**Không** đưa `raw_id` và `ingested_at` vào payload bất biến; chính hai trường đó được phép đổi giữa các lần giao nhận.

Trước khi so payload, hệ thống cần canonical hóa **timestamp UTC, số tiền nguyên, currency, NULL, kiểu trường và schema version**. Hai JSON có thứ tự key khác nhau nhưng cùng dữ liệu nghiệp vụ không nên bị gắn conflict vì biểu diễn chuỗi khác.

Có thể lưu `payload_hash` để so nhanh nhưng phải tính từ serialization ổn định và version hóa. Hash **không thay thế event ID** và phải có đường kiểm tra payload khi phát hiện nghi ngờ.

| Trường hợp | Cùng ID | Payload | Xử lý |
| --- | --- | --- | --- |
| E102 qua R02/R03 | Có | Giống nhau | Giữ một canonical E102 |
| E106 qua R07/R08 | Có | Giống nhau | Giữ một canonical E106 |
| E111 qua R13/R14 | Có | **Amount khác** | Quarantine toàn bộ ID |
| E102 và E106 | Không | Cùng event_name | Hai logical events khác nhau |
| Event mới điều chỉnh giá | ID mới + tham chiếu | Payload thay đổi có hợp đồng revision | Không giả làm retry |

**Chính sách bài học:** khi một ID có **hơn một payload bất biến** trong snapshot, quarantine **tất cả** bản ghi của ID đó và không cộng ID ấy vào KPI trước khi điều tra. Hệ thống có hợp đồng correction/revision chính thức có thể làm khác, nhưng **không tự chọn bản đến sau** là “đúng”.

## 6. Lọc theo cutoff trước, rồi mới kiểm xung đột

Chúng ta có **hai ảnh chụp ingestion khác nhau**:

| Snapshot | Cutoff theo giờ Việt Nam | Quy ước |
| --- | --- | --- |
| **A** | **01/07/2026 00:00:00+07** | Raw đã nhận **trước** nửa đêm |
| **B** | **03/07/2026 12:00:00+07** | Raw đã nhận **trước** trưa ngày 03/07 |

Định nghĩa:

\[
R_S=\{r\in R_{\mathrm{all}}:
r.\mathrm{ingested\_at}<\mathrm{cutoff}_S\}.
\]

Đây là khoảng **nửa mở**: một raw giao **đúng bằng cutoff** chưa được tính vào snapshot ấy.

**Thứ tự xử lý đúng:**

1. Lấy raw append-only, **lọc `ingested_at < as_of`**.
2. Validate `event_id`, `event_at`, amount, timezone và schema.
3. Nhóm theo khóa logical ID và kiểm tra **số biến thể payload bất biến**.
4. Quarantine toàn bộ ID có conflict trong những raw đã được biết.
5. Với ID hợp lệ, sắp theo `ingested_at, raw_id`, giữ một lần giao đầu tiên.
6. Tính độ trễ từ **lần nhận đầu**, gắn nhãn late.
7. Chọn business window theo **`event_at`** để tính KPI.
8. Lưu `data_as_of`, rule version và bảng đối soát.

Lỗi **look-ahead**: Nếu hôm nay kiểm toàn bộ 14 raw rồi tái dựng A, sẽ nhìn thấy R14 (chỉ đến sau A) và loại E111 khỏi số A. Đây là **sửa lịch sử bằng tri thức tương lai**, không phải tái tạo snapshot A như thời điểm đó thực sự biết.

## 7. KPI minh họa: completed event xảy ra trong tháng 6

**Định nghĩa:** số `rental_completed` hợp lệ có `event_at` thuộc **tháng 6/2026 theo giờ Việt Nam**, và tổng amount VND của các event đó.

\[
W=[\text{01/06/2026 00:00+07},\text{01/07/2026 00:00+07}).
\]

\[
C_S=\#\{e\in\mathrm{canonical}(S):
e.\mathrm{event\_name}=\mathrm{rental\_completed},\ e.\mathrm{event\_at}\in W\}.
\]

\[
V_S=\sum_{e\in\mathrm{canonical}(S),\
e.\mathrm{event\_name}=\mathrm{rental\_completed},\
e.\mathrm{event\_at}\in W}e.\mathrm{amount\_vnd}.
\]

**Nội dung số KPI:** ở tập ví dụ, mỗi logical completed hợp lệ thuộc một order khác nhau nên số completed event bằng số distinct order completed. Trong production, đếm **số đơn hoàn tất** còn cần kiểm tra state machine: hai event khác ID trên một order không tự bằng hai đơn.

**E110 chỉ thuộc tháng 7**, vì completed xảy ra **01/07 00:02**, dù checkout O5 xảy ra tháng 6. Đừng gắn kỳ completed bằng thời điểm checkout hoặc ingestion.

## 8. Snapshot A: chín raw rows, tám logical events

Ở A, raw đã có:

\[
\{R01,R02,R03,R04,R06,R07,R09,R11,R13\}.
\]

- **9** raw deliveries.
- **8** distinct event IDs.
- **1** retry excess row của E102 (R03).
- **0** conflict IDs: khi ấy chỉ có R13 của E111, **chưa biết R14**.
- **8** canonical events sau dedup, trong đó **5 checkout** và **3 completed tháng 6**.

Bảng completed được thấy trong tháng 6 tại A:

| Event | Order | Amount VND | Trạng thái ở A |
| --- | --- | ---: | --- |
| E102 | O1 | 500.000 | Hợp lệ; R03 bị khử |
| E106 | O3 | 800.000 | Hợp lệ |
| E111 | O6 | 300.000 | **Tạm hợp lệ**, chưa phát hiện conflict |
| **Tổng A** | **3** | **1.600.000** | Báo cáo **provisional** |

\[
\boxed{C_A=3,\qquad V_A=1.600.000\ \text{VND}.}
\]

Không được gọi số A là tháng 6 “đã đóng mãi mãi”: event có thể đến muộn và lỗi ID có thể lộ ra sau cutoff.

## 9. Snapshot B: mười canonical events và một conflict ID

Ở B, **cả 14 raw rows** đều đã đến:

- **11 distinct event IDs** (E101–E111).
- E102 có 2 deliveries cùng payload → **1 retry excess**.
- E106 có 2 deliveries cùng payload → **1 retry excess**.
- E111 có 2 deliveries khác amount → **quarantine cả 2 raw rows**.
- **10 canonical events** còn lại: **5 checkout_started**, **5 rental_completed**.

Đối soát raw:

\[
14\ \text{raw}
-2\ \text{retry excess}
-2\ \text{quarantined raw}
=\boxed{10\ \text{canonical events}}.
\]

Trong số 5 completed hợp lệ, E110 **thuộc tháng 7**. Bốn completed thuộc **tháng 6**:

| Event | Order | Event time | First ingest | Amount VND |
| --- | --- | --- | --- | ---: |
| E102 | O1 | 30/06 20:05 | 30/06 20:05:04 | 500.000 |
| E104 | O2 | 30/06 20:15 | **01/07 00:05** | 1.200.000 |
| E106 | O3 | 30/06 21:06 | 30/06 21:06:04 | 800.000 |
| E108 | O4 | 30/06 22:20 | **03/07 09:00** | 700.000 |
| **Tổng B** | **4** | — | — | **3.200.000** |

\[
\boxed{C_B=4,\qquad V_B=3.200.000\ \text{VND}.}
\]

**Không cộng E111 vào B** dù R13 từng có ở A. Chính sách quarantine ở B rút cả event logic này ra khỏi canonical.

## 10. Bridge A → B: additions, retractions và retry không tác động KPI

| Diễn biến | Số completed tháng 6 | Amount VND |
| --- | ---: | ---: |
| **Snapshot A** | **3** | **1.600.000** |
| **+ E104** đến sau A | +1 | +1.200.000 |
| **+ E108** đến sau A | +1 | +700.000 |
| **− E111** bị quarantine khi R14 đến | −1 | −300.000 |
| E106 retry R08 | **0** | **0** |
| E110 thật sự xảy ra tháng 7 | **0** | **0** |
| **Snapshot B** | **4** | **3.200.000** |

\[
C_B-C_A=1+1-1=\boxed{+1},
\]

\[
V_B-V_A=1.200.000+700.000-300.000
=\boxed{1.600.000\ \text{VND}}.
\]

**Điểm cần nhớ:** ingestion có thể tăng theo thời gian, nhưng KPI **không nhất thiết chỉ tăng**. Một ID từng được tính có thể bị rút khi phát hiện payload xung đột hoặc có correction theo hợp đồng.

Đây là **restatement của cùng kỳ tháng 6**, **không phải tăng trưởng doanh thu giữa hai tháng**. Báo cáo phải có cả `event_window`, `data_as_of`, additions/retractions và trạng thái `provisional/final/restated`.

## 11. “Bản ghi đến muộn” phải đo trên lần nhận đầu của event logic

Định nghĩa ngưỡng cảnh báo **minh họa**:

\[
L_{\mathrm{late}}=2\ \text{giờ}.
\]

Với mỗi logical event hợp lệ, tính:

\[
L_{\mathrm{first}}(e)=
\min_{r:\mathrm{event\_id}(r)=e}
\mathrm{ingested\_at}(r)-\mathrm{event\_at}(e).
\]

Khi \(L_{\mathrm{first}}>2\) giờ, gắn cờ **late first arrival**.

| Event | Event time | Lần nhận đầu tiên | Trễ | Có vượt 2h? |
| --- | --- | --- | --- | --- |
| E102 | 30/06 20:05 | 30/06 20:05:04 | **4 giây** | Không |
| E104 | 30/06 20:15 | 01/07 00:05 | **3 giờ 50 phút** | **Có** |
| E106 | 30/06 21:06 | 30/06 21:06:04 | **4 giây** | Không |
| E108 | 30/06 22:20 | 03/07 09:00 | **58 giờ 40 phút** | **Có** |
| E110 | 01/07 00:02 | 01/07 00:02:02 | **2 giây** | Không |
| E111 | 30/06 19:00 | 30/06 19:00:03 | **3 giây** | Bị quarantine ở B |

E106 nhận lại ở R08 sau nhiều giờ, nhưng **lần đầu E106 đã đến trong 4 giây**. Nếu đếm R08 như một event đến muộn mới, sẽ phóng đại late-event rate.

Snapshot B có **10 canonical events**, trong đó E104/E108 đến đầu tiên trễ >2 giờ:

\[
\boxed{\mathrm{LateRate}_B=2/10=20\%.}
\]

Đây là tỷ lệ tính trên **event logic hợp lệ tại B**, không phải số lượt raw và không phải tổng đơn tháng 6. Ngưỡng 2 giờ chỉ là thỏa thuận vận hành của ví dụ, cần chốt SLA theo hệ thống thực.

**Ba điều thường bị nhầm:**

- E104: event xảy ra tháng 6, nhận tháng 7 → **late event**.
- E110: event và ingest đều đầu tháng 7 → **không phải late June event**.
- R08: retry đến muộn của E106 → **late delivery**, không phải first late logical event.

## 12. Watermark, allowed lateness và việc đóng cửa sổ

Trong xử lý streaming, **watermark** biểu thị tiến độ event-time mà pipeline **ước lượng** đã xử lý đủ ở mức thiết kế. Nó giúp quyết định khi nào tổng hợp một cửa sổ và khi nào dữ liệu tới sau phải đi luồng xử lý bổ sung.

Giả sử chính sách cho một window tháng 6 là **chờ 48 giờ kể từ khi cửa sổ kết thúc**:

~~~text
Business window:   [01/06 00:00+07 ------------ 01/07 00:00+07)
                                                    |
Allowed lateness 48 giờ                              |
                                                    v
Lịch xét đóng window:                          03/07 00:00+07
                                                    |
E108 first ingest:                             03/07 09:00+07
                                                    |
                                          Muộn hơn mốc này 9 giờ
~~~

E108 là một ví dụ **late beyond window-closing policy** dù event vẫn **thuộc tháng 6 theo event_at**.

Không có định luật “qua watermark chắc chắn mọi event đã đến”. Phải chốt một trong các chính sách:

1. **Cho phép restatement:** lưu late side output, xác minh, tái tính cửa sổ tháng 6, phát hành report version mới kèm bridge.
2. **Cửa sổ đã đóng cứng:** ghi rõ các late events không đi vào số chính thức, số tiền/số lượng bị loại và quy trình duyệt ngoại lệ.
3. **Giữ provisional lâu hơn:** báo lý do, phân phối latency lịch sử và thời hạn tối đa hợp lý.

**Không âm thầm loại E108 vì nó làm thay đổi số**, cũng không tự động đưa late event vào chỉ số đã công bố mà không ghi thay đổi lịch sử.

Đặc biệt, watermark thực của một stream có thể do **partition, source timestamp, idle partition hoặc delay estimator** quyết định, không chỉ là “now − 48h”. Ví dụ 48 giờ ở đây mô tả **chính sách đóng window minh họa**, không khẳng định cơ chế của một công nghệ cụ thể.

## 13. Funnel theo cohort checkout không đồng nghĩa completed event theo tháng

Năm checkout bắt đầu ngày **30/06** ở các order O1–O5:

| Checkout | Order | Bắt đầu | Completed | Thời điểm completed | Trong 24 giờ? |
| --- | --- | --- | --- | --- | --- |
| E101 | O1 | 30/06 20:00 | E102 | 30/06 20:05 | Có |
| E103 | O2 | 30/06 20:10 | E104 | 30/06 20:15 | Có, dù ingest tháng 7 |
| E105 | O3 | 30/06 21:00 | E106 | 30/06 21:06 | Có |
| E107 | O4 | 30/06 22:00 | E108 | 30/06 22:20 | Có, dù ingest 03/07 |
| E109 | O5 | 30/06 23:00 | E110 | **01/07 00:02** | Có, khác tháng |

Ở snapshot B, cả năm order checkout trong cohort đều có completed trong vòng 24 giờ, tức **5/5 trong ví dụ rất nhỏ**. Nhưng số `rental_completed` **xảy ra trong tháng 6** tại B chỉ là **4**.

Không có mâu thuẫn: KPI thứ nhất phân loại **theo checkout event_at**, rồi mở cửa sổ 24h vượt ranh giới tháng; KPI thứ hai phân loại **theo completed event_at** trong tháng 6.

**Không đưa số 5/5 của bộ ví dụ có chủ ý thành tỷ lệ chuyển đổi của doanh nghiệp thực.** Nó chỉ minh họa cách lựa chọn denominator, event time và outcome window.

**Cảnh báo snapshot A:** checkout lúc 23:00 ngày 30/06 còn chưa qua 24 giờ quan sát ở nửa đêm. Khi chưa đủ follow-up và chưa xác minh log completeness, không thể gán các checkout chưa thấy completed là **outcome 0 cuối cùng**.

## 14. Quy trình canonical: raw → kiểm định → khử → tổng hợp

~~~mermaid
flowchart TD
    A["SDK / server producer"] --> B["API, queue, ingestion"]
    B --> C["Raw deliveries append-only"]
    C --> D["Lọc raw theo ingested_at < as_of"]
    D --> E["Validate schema và immutable payload"]
    E --> F{"Cùng event_id có >1 payload?"}
    F -->|"Có"| Q["Conflict quarantine + audit"]
    F -->|"Không"| G["Sort deterministic, dedup retry"]
    G --> H["Canonical logical events"]
    H --> I["Lọc business window bằng event_at"]
    I --> J["KPI snapshot + data_as_of"]
    Q --> K["Monitoring + incident"]
    G --> K
    J --> L["Diff/additions/retractions khi backfill"]
~~~

**Lưu ba lớp riêng:**

1. **Raw append-only:** giữ từng lượt delivery, timestamp, ID, source offset, phiên bản schema. Đây là bằng chứng khi lỗi.
2. **Canonical event ledger:** tối đa một bản cho một logical ID hợp lệ tại cutoff và rule, có trạng thái `valid/quarantined` và `first_ingested_at`.
3. **Reporting mart/snapshots:** số theo cửa sổ **event_at**, `as_of`, metric version, QA và quyết định `provisional/final/restated`.

Đừng chỉ lưu canonical và xóa raw: khi R14 xuất hiện, không còn bằng chứng đối chiếu R13. Cũng không để từng dashboard tự định nghĩa dedup khác nhau trên raw rồi chấp nhận nhiều số KPI không thống nhất.

## 15. Pseudocode để chống nhìn trước dữ liệu và replay ngẫu nhiên

~~~text
INPUT: raw append-only, cutoff A/B, immutable-field contract,
       business_timezone, event_time window, schema version

available := raw WHERE ingested_at < cutoff
assert row_id unique in available
validate required fields, timezone, event_name, amount/currency

FOR EACH (producer_id, event_id) in available:
    payloads := distinct immutable payload variants
    IF count(payloads) > 1:
        quarantine ALL raw rows of this event_id
        record conflicting fields and source lineage
    ELSE:
        sort deliveries by (ingested_at, row_id)
        keep FIRST as canonical
        count other deliveries as retry excess

for each canonical event:
    first_latency := first_ingested_at - event_at
    is_late_first := first_latency > 2 hours

selected := canonical WHERE event_at in business window
kpi := count/sum selected by exact metric definition
write QA metrics, data_as_of, report version, conflict log
compare prior snapshot for additions and retractions
~~~

**Vì sao sắp theo hai khóa?** Nhiều lượt có thể trùng `ingested_at` do độ phân giải timestamp, nên `row_id` bền vững giúp chọn cùng một bản khi replay. Nếu hai delivery mang cùng payload nhưng thứ tự vật lý thay đổi, KPI không được đổi.

**Vì sao không giữ bản cuối?** Không có version/correction contract, bản cuối có thể chính là payload xung đột. Với ID hợp lệ và payload giống nhau, first/last cho KPI giống nhau, nhưng chọn first giúp giải thích **first-arrival latency** chính xác.

## 16. Python/pandas: tạo 14 bản raw với timestamp có timezone

Dữ liệu sau là toàn bộ 14 raw rows ở mục 4; code tự chứa và không cần file ngoài.

~~~python
import pandas as pd
import numpy as np

records = [
    # raw_id, event_id, event_name, user_id, order_id,
    # event_at, ingested_at, amount_vnd
    ("R01", "E101", "checkout_started", "U1", "O1",
     "2026-06-30T20:00:00+07:00", "2026-06-30T20:00:03+07:00", None),
    ("R02", "E102", "rental_completed", "U1", "O1",
     "2026-06-30T20:05:00+07:00", "2026-06-30T20:05:04+07:00", 500000),
    ("R03", "E102", "rental_completed", "U1", "O1",
     "2026-06-30T20:05:00+07:00", "2026-06-30T20:05:08+07:00", 500000),
    ("R04", "E103", "checkout_started", "U2", "O2",
     "2026-06-30T20:10:00+07:00", "2026-06-30T20:10:02+07:00", None),
    ("R05", "E104", "rental_completed", "U2", "O2",
     "2026-06-30T20:15:00+07:00", "2026-07-01T00:05:00+07:00", 1200000),
    ("R06", "E105", "checkout_started", "U3", "O3",
     "2026-06-30T21:00:00+07:00", "2026-06-30T21:00:01+07:00", None),
    ("R07", "E106", "rental_completed", "U3", "O3",
     "2026-06-30T21:06:00+07:00", "2026-06-30T21:06:04+07:00", 800000),
    ("R08", "E106", "rental_completed", "U3", "O3",
     "2026-06-30T21:06:00+07:00", "2026-07-01T08:00:00+07:00", 800000),
    ("R09", "E107", "checkout_started", "U4", "O4",
     "2026-06-30T22:00:00+07:00", "2026-06-30T22:00:02+07:00", None),
    ("R10", "E108", "rental_completed", "U4", "O4",
     "2026-06-30T22:20:00+07:00", "2026-07-03T09:00:00+07:00", 700000),
    ("R11", "E109", "checkout_started", "U5", "O5",
     "2026-06-30T23:00:00+07:00", "2026-06-30T23:00:03+07:00", None),
    ("R12", "E110", "rental_completed", "U5", "O5",
     "2026-07-01T00:02:00+07:00", "2026-07-01T00:02:02+07:00", 600000),
    ("R13", "E111", "rental_completed", "U6", "O6",
     "2026-06-30T19:00:00+07:00", "2026-06-30T19:00:03+07:00", 300000),
    ("R14", "E111", "rental_completed", "U6", "O6",
     "2026-06-30T19:00:00+07:00", "2026-07-01T12:00:00+07:00", 900000),
]

cols = [
    "raw_id", "event_id", "event_name", "user_id",
    "order_id", "event_at", "ingested_at", "amount_vnd"
]
raw = pd.DataFrame(records, columns=cols)
raw["event_at"] = pd.to_datetime(raw["event_at"], utc=True)
raw["ingested_at"] = pd.to_datetime(raw["ingested_at"], utc=True)
raw["amount_vnd"] = raw["amount_vnd"].astype("Int64")

assert len(raw) == 14
assert raw["raw_id"].is_unique
assert raw["event_id"].notna().all()
assert raw[["event_at", "ingested_at"]].notna().all().all()
assert (raw["ingested_at"] >= raw["event_at"]).all()
assert set(raw["event_name"]) == {
    "checkout_started", "rental_completed"
}
assert raw.loc[
    raw["event_name"].eq("rental_completed"), "amount_vnd"
].notna().all()
assert raw.loc[
    raw["event_name"].eq("checkout_started"), "amount_vnd"
].isna().all()

print(raw[["raw_id", "event_id", "event_at",
           "ingested_at", "amount_vnd"]])
~~~

**Đơn vị và thời gian:** `amount_vnd=1200000` nghĩa là 1.200.000 VND (không phải 1,2 VND hay 1,2 triệu bị nhân thêm). `utc=True` chuẩn hóa timestamps tuyệt đối; khi phân kỳ Việt Nam phải dùng mốc UTC+7 hoặc chuyển về `Asia/Ho_Chi_Minh`, không nhóm theo UTC date một cách vô thức.

Trong dữ liệu thật, `ingested_at < event_at` có thể do clock skew và cần **quarantine/diagnostic**; không được tự loại rồi làm biến mất nguồn vấn đề.

## 17. Python: canonical theo cutoff, quarantine và đếm retry

~~~python
IMMUTABLE_FIELDS = [
    "event_name", "user_id", "order_id", "event_at", "amount_vnd"
]

def make_snapshot(raw_events, cutoff_text):
    cutoff = pd.Timestamp(cutoff_text)
    if cutoff.tz is None:
        raise ValueError("Cutoff phải có timezone")

    # As-of filter TRƯỚC khi kiểm conflict.
    available = raw_events.loc[
        raw_events["ingested_at"] < cutoff
    ].copy()

    variants = (
        available.groupby("event_id")[IMMUTABLE_FIELDS]
                 .nunique(dropna=False)
    )
    # NULL được tính như một trạng thái khác với 0.
    conflict_ids = set(
        variants.index[variants.gt(1).any(axis=1)]
    )
    quarantined = available.loc[
        available["event_id"].isin(conflict_ids)
    ].copy()
    valid_raw = available.loc[
        ~available["event_id"].isin(conflict_ids)
    ].copy()

    retry_excess = (
        len(valid_raw) - valid_raw["event_id"].nunique()
    )
    canonical = (
        valid_raw
        .sort_values(["ingested_at", "raw_id"])
        .drop_duplicates(subset=["event_id"], keep="first")
        .copy()
        .reset_index(drop=True)
    )
    canonical["first_latency"] = (
        canonical["ingested_at"] - canonical["event_at"]
    )
    canonical["late_first_gt_2h"] = (
        canonical["first_latency"] > pd.Timedelta(hours=2)
    )

    metrics = {
        "cutoff": cutoff.isoformat(),
        "raw_count": len(available),
        "distinct_ids": available["event_id"].nunique(),
        "conflict_ids": len(conflict_ids),
        "quarantine_rows": len(quarantined),
        "retry_excess": retry_excess,
        "canonical_count": len(canonical),
        "late_first_gt_2h": int(
            canonical["late_first_gt_2h"].sum()
        ),
    }
    assert (
        metrics["raw_count"]
        == metrics["quarantine_rows"]
        + metrics["retry_excess"]
        + metrics["canonical_count"]
    )
    return canonical, quarantined, metrics

CUTOFF_A = "2026-07-01T00:00:00+07:00"
CUTOFF_B = "2026-07-03T12:00:00+07:00"

a, quarantine_a, qa_a = make_snapshot(raw, CUTOFF_A)
b, quarantine_b, qa_b = make_snapshot(raw, CUTOFF_B)

assert qa_a["raw_count"] == 9
assert qa_a["distinct_ids"] == 8
assert qa_a["retry_excess"] == 1
assert qa_a["conflict_ids"] == 0
assert qa_a["canonical_count"] == 8
assert qa_a["late_first_gt_2h"] == 0

assert qa_b["raw_count"] == 14
assert qa_b["distinct_ids"] == 11
assert qa_b["retry_excess"] == 2
assert qa_b["conflict_ids"] == 1
assert qa_b["quarantine_rows"] == 2
assert qa_b["canonical_count"] == 10
assert qa_b["late_first_gt_2h"] == 2
assert set(quarantine_b["event_id"]) == {"E111"}
assert set(quarantine_b["raw_id"]) == {"R13", "R14"}

print("QA A:", qa_a)
print("QA B:", qa_b)
~~~

**Hai kiểm tra quan trọng:**

- A: \(9=1\ \text{retry}+0\ \text{quarantine}+8\ \text{canonical}\).
- B: \(14=2\ \text{retry}+2\ \text{quarantine}+10\ \text{canonical}\).

Khử trùng đúng không chỉ là `drop_duplicates(event_id)`; phải biết ID bị xung đột trước khi chọn bản.

## 18. Python: lọc event-time tháng 6 rồi đối chiếu KPI

~~~python
june_start = pd.Timestamp("2026-06-01T00:00:00+07:00")
july_start = pd.Timestamp("2026-07-01T00:00:00+07:00")

def completed_june(canonical):
    mask = (
        canonical["event_name"].eq("rental_completed")
        & (canonical["event_at"] >= june_start)
        & (canonical["event_at"] < july_start)
    )
    selected = canonical.loc[mask]
    return {
        "count": len(selected),
        "orders": selected["order_id"].nunique(),
        "amount_vnd": int(selected["amount_vnd"].sum()),
        "ids": set(selected["event_id"]),
    }

kpi_a = completed_june(a)
kpi_b = completed_june(b)

assert kpi_a == {
    "count": 3, "orders": 3,
    "amount_vnd": 1_600_000,
    "ids": {"E102", "E106", "E111"},
}
assert kpi_b == {
    "count": 4, "orders": 4,
    "amount_vnd": 3_200_000,
    "ids": {"E102", "E104", "E106", "E108"},
}
added = kpi_b["ids"] - kpi_a["ids"]
retracted = kpi_a["ids"] - kpi_b["ids"]

assert added == {"E104", "E108"}
assert retracted == {"E111"}
assert kpi_b["count"] - kpi_a["count"] == 1
assert kpi_b["amount_vnd"] - kpi_a["amount_vnd"] == 1_600_000

# E110 ở tháng 7: không cộng vào tháng 6.
july_done = b.loc[
    b["event_name"].eq("rental_completed")
    & (b["event_at"] >= july_start)
]
assert set(july_done["event_id"]) == {"E110"}
assert int(july_done["amount_vnd"].sum()) == 600_000

# Khử retry đúng: R08 không thành late-first event mới.
late_ids = set(
    b.loc[b["late_first_gt_2h"], "event_id"]
)
assert late_ids == {"E104", "E108"}

print(kpi_a, kpi_b)
print("Added:", added, "Retracted:", retracted)
print("Late first arrivals:", late_ids)
~~~

Kết quả trên thể hiện sự khác biệt giữa:

- **Số raw tăng** do ingest/được gửi lại;
- **Số canonical thay đổi** do event đến sau và ID bị quarantine;
- **KPI tháng 6 thay đổi** chỉ khi một event có `event_at` trong tháng 6 được thêm/rút.

Dữ liệu hiện tại không được dùng để “tái viết” bản snapshot A mà không giữ `as_of=A`. Nếu cần cập nhật báo cáo chính thức, phát hành **restatement bridge**.

## 19. Python: funnel 24 giờ theo checkout cohort

~~~python
checkout = (
    b.loc[b["event_name"].eq("checkout_started"),
          ["order_id", "event_at"]]
     .rename(columns={"event_at": "checkout_at"})
)
completed = (
    b.loc[b["event_name"].eq("rental_completed"),
          ["order_id", "event_at"]]
     .rename(columns={"event_at": "completed_at"})
)

assert checkout["order_id"].is_unique
assert completed["order_id"].is_unique

funnel = checkout.merge(
    completed, on="order_id", how="left",
    validate="one_to_one"
)
funnel["completed_within_24h"] = (
    funnel["completed_at"].notna()
    & (funnel["completed_at"] >= funnel["checkout_at"])
    & (
        funnel["completed_at"]
        < funnel["checkout_at"] + pd.Timedelta(hours=24)
    )
)

assert set(funnel["order_id"]) == {"O1", "O2", "O3", "O4", "O5"}
assert len(funnel) == 5
assert int(funnel["completed_within_24h"].sum()) == 5
print(funnel)
~~~

Một production funnel có thể có nhiều `checkout_started` cho cùng order hoặc nhiều trạng thái COMPLETED do sửa, hủy rồi làm lại. Khi đó cần **hợp đồng episode/state machine**, không chỉ dùng `merge` một-một. Bộ này cố ý chỉ có 5 checkout độc nhất để kiểm tra **ranh giới tháng** và **sự kiện đến muộn**.

## 20. Những lỗi phải xử lý trước khi gọi một event là hợp lệ

| Lỗi | Nguy cơ | Hành động |
| --- | --- | --- |
| `event_id` rỗng | Không thể dedup tin cậy | Quarantine/điều tra producer, không tạo ID dự đoán mù |
| Tái sử dụng ID giữa hai producer | Xóa nhầm event thật | Khóa theo namespace `producer_id,event_id` |
| `event_at` null, sai múi giờ | Gán kỳ sai | Validate/canonicalize, không tự quy về ingest date |
| `event_at > ingested_at` bất thường | Clock skew, parser lỗi | Quarantine/tolerance theo contract |
| `amount_vnd` NULL ở completed | Sai tổng tiền | Tách event khỏi KPI tiền hoặc quarantine theo metric rule |
| `amount_vnd=0` ở checkout | Nhầm 0 và không áp dụng | Dùng NULL đúng semantics |
| ID giống nhưng amount khác | Conflict | Quarantine tất cả versions tại cutoff |
| Nhiều event ID, cùng order/hoàn tất | Business duplicate có thể xảy ra | Kiểm tra order state machine và unique-order KPI |
| User có nhiều orders | Trùng user không phải event retry | Tính đúng distinct user/order tùy KPI |
| Event đến sau watermark | Cửa sổ có thể cần restate | Side output + diff + owner |
| Schema đổi đơn vị VND/nghìn VND | “Đuôi doanh thu” giả | Version schema, unit conversion có audit |

**Trường hợp hợp pháp cần correction:** nếu một giao dịch thật được điều chỉnh tiền, producer nên phát **event điều chỉnh có ID mới**, tham chiếu `original_event_id`, `revision` và thời điểm hiệu lực. Không dùng cùng `event_id` của `rental_completed` để âm thầm sửa payload.

## 21. PostgreSQL: từ raw ingest đến canonical theo as-of

Schema minh họa cho raw event ledger (bảng production thực sẽ có thêm producer, version và metadata):

~~~sql
-- DDL khái niệm, không cần chạy tạo bảng cho ví dụ này.
CREATE TABLE product_event_raw (
    raw_id text PRIMARY KEY,
    producer_id text NOT NULL,
    event_id text NOT NULL,
    event_name text NOT NULL,
    user_id text,
    order_id text,
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    amount_vnd bigint,
    schema_version integer NOT NULL
);
~~~

**Pattern khử trùng trong PostgreSQL:** lọc cutoff trước; phát hiện nhiều phiên bản payload; chỉ chọn bản đầu từ nhóm không conflict.

~~~sql
WITH
params AS (
    SELECT
        TIMESTAMPTZ '2026-07-03 12:00:00+07' AS cutoff,
        TIMESTAMPTZ '2026-06-01 00:00:00+07' AS june_start,
        TIMESTAMPTZ '2026-07-01 00:00:00+07' AS july_start
),
available AS (
    SELECT r.*
    FROM product_event_raw AS r
    CROSS JOIN params AS p
    WHERE r.ingested_at < p.cutoff
),
variants AS (
    SELECT
        producer_id, event_id,
        COUNT(*) AS raw_deliveries,
        COUNT(DISTINCT ROW(
            event_name, user_id, order_id, event_at,
            amount_vnd, schema_version
        )) AS payload_versions
    FROM available
    GROUP BY producer_id, event_id
),
ranked AS (
    SELECT a.*,
        v.payload_versions,
        ROW_NUMBER() OVER (
            PARTITION BY a.producer_id, a.event_id
            ORDER BY a.ingested_at, a.raw_id
        ) AS first_rank
    FROM available AS a
    JOIN variants AS v
      ON a.producer_id = v.producer_id
     AND a.event_id = v.event_id
),
canonical AS (
    SELECT *
    FROM ranked
    WHERE payload_versions = 1 AND first_rank = 1
)
SELECT
    COUNT(*) AS june_completed_events,
    COUNT(DISTINCT c.order_id) AS june_distinct_orders,
    COALESCE(SUM(c.amount_vnd), 0) AS june_amount_vnd
FROM canonical AS c
CROSS JOIN params AS p
WHERE c.event_name = 'rental_completed'
  AND c.event_at >= p.june_start
  AND c.event_at < p.july_start;
~~~

Nếu nạp đúng **14 raw rows** minh họa với cùng `producer_id` và cùng `schema_version`, truy vấn ở cutoff B trả về **4 event**, **4 distinct orders**, **3.200.000 VND**.

### Truy vấn QA conflict riêng

~~~sql
WITH available AS (
    SELECT *
    FROM product_event_raw
    WHERE ingested_at < TIMESTAMPTZ '2026-07-03 12:00:00+07'
),
variants AS (
    SELECT producer_id, event_id,
        COUNT(*) AS deliveries,
        COUNT(DISTINCT ROW(
            event_name, user_id, order_id, event_at,
            amount_vnd, schema_version
        )) AS payload_variants
    FROM available
    GROUP BY producer_id, event_id
)
SELECT
    COUNT(*) FILTER (WHERE payload_variants > 1)
        AS conflicting_ids,
    COALESCE(SUM(deliveries)
        FILTER (WHERE payload_variants > 1), 0)
        AS conflicting_raw_rows,
    COALESCE(SUM(deliveries - 1)
        FILTER (WHERE payload_variants = 1), 0)
        AS retry_excess_rows
FROM variants;
~~~

Kỳ vọng B: **1 conflicting ID**, **2 conflicting raw rows** và **2 retry excess rows**.

**Giới hạn quan trọng:**

- `COUNT(DISTINCT ROW(...))` so phiên bản payload composite theo ngữ nghĩa PostgreSQL. Với producer nhiều schema, phải canonical hóa dữ liệu có version trước khi áp dụng; không gộp các kiểu/đơn vị khác nhau theo chuỗi thô.
- Nếu ID chỉ duy nhất theo producer, **luôn group theo `producer_id,event_id`**.
- `ROW_NUMBER` được dùng **sau kiểm conflict**, không phải cách giải quyết conflict.
- Bảng raw cần retention và quyền truy cập phù hợp; không lưu vô hạn dữ liệu cá nhân trái chính sách.
- SQL được viết dựa trên **schema minh họa** và không khẳng định bảng có trong môi trường thực.

## 22. R: tự kiểm tra lại 14 raw deliveries theo thời gian Việt Nam

Đoạn R base sau tạo cùng ID, event, amount và thời gian. Trong bộ dữ liệu này mọi timestamp đều ở UTC+7, nên đọc bằng `Asia/Ho_Chi_Minh` là nhất quán.

~~~r
d <- data.frame(
  raw_id = sprintf("R%02d", 1:14),
  event_id = c(
    "E101","E102","E102","E103","E104","E105","E106",
    "E106","E107","E108","E109","E110","E111","E111"
  ),
  event_name = c(
    "checkout_started","rental_completed","rental_completed",
    "checkout_started","rental_completed","checkout_started",
    "rental_completed","rental_completed","checkout_started",
    "rental_completed","checkout_started","rental_completed",
    "rental_completed","rental_completed"
  ),
  user_id = c(
    "U1","U1","U1","U2","U2","U3","U3",
    "U3","U4","U4","U5","U5","U6","U6"
  ),
  order_id = c(
    "O1","O1","O1","O2","O2","O3","O3",
    "O3","O4","O4","O5","O5","O6","O6"
  ),
  event_text = c(
    "2026-06-30 20:00:00","2026-06-30 20:05:00",
    "2026-06-30 20:05:00","2026-06-30 20:10:00",
    "2026-06-30 20:15:00","2026-06-30 21:00:00",
    "2026-06-30 21:06:00","2026-06-30 21:06:00",
    "2026-06-30 22:00:00","2026-06-30 22:20:00",
    "2026-06-30 23:00:00","2026-07-01 00:02:00",
    "2026-06-30 19:00:00","2026-06-30 19:00:00"
  ),
  ingest_text = c(
    "2026-06-30 20:00:03","2026-06-30 20:05:04",
    "2026-06-30 20:05:08","2026-06-30 20:10:02",
    "2026-07-01 00:05:00","2026-06-30 21:00:01",
    "2026-06-30 21:06:04","2026-07-01 08:00:00",
    "2026-06-30 22:00:02","2026-07-03 09:00:00",
    "2026-06-30 23:00:03","2026-07-01 00:02:02",
    "2026-06-30 19:00:03","2026-07-01 12:00:00"
  ),
  amount_vnd = c(
    NA,500000,500000,NA,1200000,NA,800000,
    800000,NA,700000,NA,600000,300000,900000
  ),
  stringsAsFactors = FALSE
)

parse_local <- function(x) as.POSIXct(
  x, format = "%Y-%m-%d %H:%M:%S", tz = "Asia/Ho_Chi_Minh"
)
d$event_at <- parse_local(d$event_text)
d$ingested_at <- parse_local(d$ingest_text)

immutable <- c(
  "event_name", "user_id", "order_id", "event_at", "amount_vnd"
)

summarize_as_of <- function(cutoff_text) {
  seen <- d[d$ingested_at < parse_local(cutoff_text), , drop = FALSE]
  id_groups <- split(seq_len(nrow(seen)), seen$event_id)

  is_conflict <- vapply(id_groups, function(ix) {
    any(vapply(immutable, function(field) {
      length(unique(seen[[field]][ix])) > 1L
    }, logical(1)))
  }, logical(1))
  conflict_ids <- names(is_conflict)[is_conflict]

  quarantine <- seen[seen$event_id %in% conflict_ids, , drop = FALSE]
  valid_rows <- seen[!(seen$event_id %in% conflict_ids),
                     , drop = FALSE]
  retry_excess <- nrow(valid_rows) -
    length(unique(valid_rows$event_id))

  valid_rows <- valid_rows[
    order(valid_rows$ingested_at, valid_rows$raw_id), , drop = FALSE
  ]
  canonical <- valid_rows[
    !duplicated(valid_rows$event_id), , drop = FALSE
  ]

  month_start <- parse_local("2026-06-01 00:00:00")
  month_end <- parse_local("2026-07-01 00:00:00")
  done <- canonical[
    canonical$event_name == "rental_completed" &
      canonical$event_at >= month_start &
      canonical$event_at < month_end, , drop = FALSE
  ]
  latency_h <- as.numeric(
    difftime(canonical$ingested_at, canonical$event_at,
             units = "hours")
  )

  answer <- c(
    raw = nrow(seen),
    distinct_ids = length(unique(seen$event_id)),
    conflict_ids = length(conflict_ids),
    quarantine_rows = nrow(quarantine),
    retry_excess = retry_excess,
    canonical = nrow(canonical),
    late_first_gt_2h = sum(latency_h > 2),
    june_completed = nrow(done),
    june_vnd = sum(done$amount_vnd, na.rm = TRUE)
  )
  stopifnot(
    answer["raw"] ==
      answer["quarantine_rows"] +
      answer["retry_excess"] +
      answer["canonical"]
  )
  answer
}

qa_a <- summarize_as_of("2026-07-01 00:00:00")
qa_b <- summarize_as_of("2026-07-03 12:00:00")

stopifnot(
  qa_a["raw"] == 9, qa_a["canonical"] == 8,
  qa_a["june_completed"] == 3, qa_a["june_vnd"] == 1600000,
  qa_a["late_first_gt_2h"] == 0,
  qa_b["raw"] == 14, qa_b["distinct_ids"] == 11,
  qa_b["conflict_ids"] == 1,
  qa_b["quarantine_rows"] == 2,
  qa_b["retry_excess"] == 2,
  qa_b["canonical"] == 10,
  qa_b["late_first_gt_2h"] == 2,
  qa_b["june_completed"] == 4, qa_b["june_vnd"] == 3200000
)
print(rbind(A = qa_a, B = qa_b))
~~~

**Điểm tự kiểm:** R và Python dùng cùng **14 records**, cùng cutoff, cùng `NULL/NA` và cùng quan niệm ID xung đột. Kết quả mong đợi khớp số học; nếu không, kiểm tra timezone, việc `NA` có được coi là một trạng thái riêng, và thứ tự sort.

## 23. Hợp đồng correction và idempotence khi triển khai thực

**Retry** và **sửa sự kiện** là hai quy trình khác nhau:

| Nhu cầu | Contract nên dùng |
| --- | --- |
| SDK không chắc ack, gửi lại | **Cùng event_id**, payload bất biến |
| Một hành động nghiệp vụ mới | **Event ID mới** |
| Đơn chuyển PENDING → COMPLETED | Event trạng thái mới, liên kết cùng order |
| Sửa amount hoặc hủy hiệu lực event cũ | Correction/retraction event hoặc revision có version, `original_event_id`, `effective_at` |
| Cùng ID có hai payload không thuộc revision contract | Quarantine và incident |
| Xử lý quyền xóa dữ liệu | Quy trình riêng cho privacy/retention, không giả làm retry |

Về **idempotence**:

> Cùng raw snapshot, cùng cutoff `as_of`, cùng định nghĩa payload và cùng version code phải cho cùng một tập canonical và cùng KPI, bất kể pipeline replay bao nhiêu lần.

Ví dụ chạy B ba lần trên cùng input → **4 completed event tháng 6**, **3.200.000 VND** mỗi lần. A khác B vì **input knowledge theo cutoff khác nhau**, chứ không phải replay làm nhân event.

**Không thiết kế "exactly-once" chỉ bằng một câu quảng cáo SDK.** Có thể có idempotent write/key ở từng tầng, nhưng cần chứng minh semantics end-to-end, retries ở queue, backfill và consumer.

## 24. Backfill và restatement: thông báo thay đổi của cùng kỳ

Khi E104/E108 đến muộn hoặc E111 bị quarantine, một hệ thống báo cáo cần:

1. Xác định **cửa sổ event time bị ảnh hưởng** — trong bài là tháng 6.
2. Tính lại từ raw theo **cutoff mới**, không chỉ cộng số vào aggregate cũ.
3. Lưu **delta theo event ID**: additions E104/E108; retraction E111.
4. Lưu **version của rule** và checksum/snapshot ID.
5. Đối soát KPI mới với KPI cũ và đánh giá downstream: dashboards, báo cáo tài chính, alert, A/B test.
6. Ghi **trạng thái** `provisional`, `final`, `restated` theo chính sách.
7. Gửi thông báo thay đổi số đến người dùng báo cáo và người sở hữu metric.

Một manifest **minh họa** (không tạo thêm file):

~~~yaml
metric: june_rental_completed
event_timezone: Asia/Ho_Chi_Minh
event_window_start: "2026-06-01T00:00:00+07:00"
event_window_end_exclusive: "2026-07-01T00:00:00+07:00"
as_of_exclusive: "2026-07-03T12:00:00+07:00"
producer_namespace: example_single_source
immutable_rule_version: 1
conflict_policy: quarantine_entire_event_id
dedup_order: "ingested_at, raw_id"
late_threshold_hours: 2
raw_rows: 14
distinct_event_ids: 11
conflicting_ids: 1
retry_excess_rows: 2
canonical_events: 10
june_completed_events: 4
june_completed_amount_vnd: 3200000
report_status: provisional
~~~

Đặt `report_status: provisional` vì **B không tự chứng minh tương lai không còn event mới đến**. Một báo cáo `final` cần hợp đồng SLA/closing đã được owner phê duyệt, không chỉ mốc thời gian thuận tiện.

## 25. Giám sát: tách duplicate, conflict và late events

| Metric chất lượng | Định nghĩa / mẫu số | Tín hiệu |
| --- | --- | --- |
| Raw deliveries | Số lần nhận ở tầng ingest | Tải hạ tầng, không phải số hành động |
| Distinct event IDs | Khóa logical ID khác nhau | Số event ID nhìn thấy tại cutoff |
| Retry excess | Lượt thừa của ID payload thống nhất | Network/queue retry |
| Conflict ID rate | Số ID có nhiều payload / distinct IDs | Lỗi producer/serializer/revision |
| Quarantine raw fraction | Số raw thuộc ID conflict / raw total | Quy mô raw bị giữ để điều tra |
| Canonical event count | Logical ID hợp lệ sau dedup | Nguồn số cho KPI event |
| Late first rate | Canonical event có first latency > SLA / canonical | Độ trễ first arrival |
| First latency p50/p95/p99 | Quantile theo event logic hợp lệ | Tình trạng luồng event |
| Late past watermark | Số event vào kỳ đã đóng nhưng nhận sau mốc | Nguy cơ restatement |
| Clock-skew anomalies | Số timestamp âm/trong tương lai theo rule | Lỗi đồng hồ/parse |
| Missing ID/schema | Số delivery không qua validation | Rủi ro mất khả năng dedup |
| KPI revisions | Delta kỳ mới so kỳ cũ, theo count và VND | Độ ổn định báo cáo |

Ở B:

- **Conflict ID rate:** \(1/11\approx\boxed{9,09\%}\).
- **Quarantined raw fraction:** \(2/14\approx\boxed{14,29\%}\).
- **Late-first rate:** \(2/10=\boxed{20\%}\).
- **June KPI revision:** **+1 event**, **+1.600.000 VND**.

Các tỷ lệ này rất cao vì **dataset được cố ý cài lỗi và chỉ có 14 raw deliveries**; không được khái quát sang production.

### Cảnh báo theo nguyên nhân, không theo một tỷ lệ trộn

- Retry excess tăng: kiểm tra SDK ack timeout, API retries, queue redelivery.
- Conflict tăng: kiểm tra event ID reuse, amount serialization, schema drift.
- First latency p95 tăng: kiểm tra offline clients, queue lag, backlog ETL.
- Late beyond watermark tăng: kiểm tra closing policy, side output, tần suất restatement.
- Clock skew: đối soát timezone, source clock, parsing.
- KPI count tăng nhưng distinct business orders không đổi: kiểm tra double-fire và order state transitions.

Ngưỡng cảnh báo phải dựa trên **baseline, SLA, cỡ mẫu tối thiểu và rủi ro kinh doanh**. Một tỷ lệ 50% trên 2 event không tương đương 5% trên 100.000 event.

## 26. Quyền riêng tư, retention và kiểm toán nguồn

Product tracking không được lấy nhu cầu phân tích làm lý do lưu thông tin cá nhân quá mức:

- Chỉ ghi ID/thuộc tính tối thiểu cần thiết để tái lập hành vi sản phẩm.
- Phân quyền raw; không đưa token, mật khẩu, số thẻ hoặc nội dung nhạy cảm vào payload.
- Dùng thời hạn retention và quy trình xóa/hạn chế xử lý phù hợp chính sách.
- Khi phải xóa theo quyền của người dùng, cần có **workflow audit** không làm lộ dữ liệu đã xóa, và biết hệ quả tới historical aggregates.
- Không dùng `event_id` như định danh user có thể theo dõi xuyên nền tảng nếu không có cơ sở phù hợp.

Một pipeline raw append-only cần được thiết kế cùng **privacy controls**, không có nghĩa “giữ mãi mọi bản ghi” bất kể yêu cầu xóa.

## 27. Những lỗi thường gặp và cách sửa

| Thao tác sai | Hậu quả | Cách đúng |
| --- | --- | --- |
| Đếm `COUNT(*)` raw để báo số đơn hoàn tất | R03/R08 bị tính thêm | Canonical hợp lệ rồi kiểm grain KPI |
| `drop_duplicates(event_id)` không kiểm immutable payload | Che E111 conflict | So biến thể payload, quarantine ID |
| Luôn giữ bản đến muộn nhất | Chọn payload sửa sai không có contract | Version/correction riêng |
| Dùng `ingested_at` để gán tháng kinh doanh | E104/E108 vào tháng 7 sai | Business window theo `event_at` |
| Tái lập A từ raw B không có cutoff | Look-ahead leakage | Lọc `ingested_at<as_of` trước |
| Gọi R08 là event đến muộn mới | Inflate late rate | First latency trên canonical |
| Đưa E110 vào tháng 6 do checkout O5 | Trộn completed event count và cohort conversion | Chốt KPI riêng |
| Tin watermark = dữ liệu 100% đầy đủ | Bỏ qua E108 sau closing 48h | Side output, audit, restatement |
| Gán mọi timestamp thiếu thành ngày ingest | Lệch cửa sổ KPI | Quarantine/timestamp source policy |
| Thay NULL amount bằng 0 | Mất dấu thiếu dữ liệu | Validate event-specific schema |
| Sinh event ID mới mỗi lần retry | Dedup bất lực | Giữ ID khi retry |
| Dùng một event ID cho nhiều action trên cùng order | Gộp nhầm event | Event identity riêng, business ID liên kết |
| Dùng event ID cục bộ không namespace | Xóa nhầm event app khác | Producer + event ID |
| Không lưu raw lineage | Không điều tra E111 | Append-only có retention phù hợp |
| Chạy lại số tháng 6 rồi gọi tăng trưởng | Gây hiểu lầm kinh doanh | Ghi rõ A/B là hai as-of cùng kỳ |
| Chỉ báo KPI, không báo late/conflict | Người đọc không đánh giá được chất lượng | QA metrics và report status |
| Không có owner restatement | Downstream dùng số cũ mới lẫn lộn | Version ledger và approval |

## 28. Checklist triển khai trước khi đưa dữ liệu event vào phân tích

~~~text
IDENTITY & EVENT CONTRACT
[ ] event_id sinh một lần và giữ nguyên qua retry.
[ ] Namespace event ID rõ nếu nhiều producer.
[ ] raw delivery ID tách khỏi logical event ID.
[ ] event_name, user/order ID, timestamp, amount/currency có contract.
[ ] Immutable fields có so sánh NULL, kiểu dữ liệu, schema version.
[ ] Correction/revision không mạo danh retry.

AS-OF & RAW
[ ] Raw append-only có ingest timestamp tin cậy và lineage.
[ ] Cutoff lọc theo ingested_at trước dedup.
[ ] Cùng ID cùng payload chỉ giữ một canonical.
[ ] Cùng ID khác payload phải quarantine và ghi incident.
[ ] Sort deterministic theo ingested_at, raw_id.
[ ] Không xóa raw làm mất khả năng điều tra.

EVENT TIME & LATE
[ ] Business window tính bằng event_at theo timezone chốt.
[ ] First-arrival latency không tính trùng retry.
[ ] Clock skew, event future/null và timezone được kiểm tra.
[ ] Watermark/allowed lateness và side output có policy.
[ ] Event sau closing được theo dõi và xử lý restatement rõ.
[ ] Funnel có maturity rule trước khi gán outcome 0.

KPI & BÁO CÁO
[ ] Raw = canonical + retry excess + quarantine raw.
[ ] Count sự kiện tách distinct order và distinct user.
[ ] Có count, amount, first-late, conflict metrics đúng mẫu số.
[ ] Snapshot có data_as_of, event window, code/metric version.
[ ] Có additions/retractions bridge khi KPI kỳ cũ thay đổi.
[ ] Không gọi restatement cùng kỳ là tăng trưởng kinh doanh.
[ ] Pipeline idempotent khi replay cùng input/cutoff/rule.
[ ] Có owner phê duyệt báo cáo final, xử lý conflict và thông báo.
[ ] Privacy/retention và quyền truy cập raw phù hợp.
~~~

## 29. Bài tập thực hành: tái tạo hai snapshot và kiểm tra bản ghi đến muộn

### Đề bài

Chỉ dùng **14 raw rows** ở mục 4, chính sách quarantine E111, cutoff A/B và ngưỡng late 2 giờ. Không tự thêm event ngoài bảng.

1. Phân biệt vai trò của `raw_id`, `event_id`, `order_id`, `user_id`.
2. R02 và R03 khác nhau ở trường nào? Vì sao khử còn một E102?
3. Tại sao R07 và R08 không phải hai lượt `rental_completed` mới?
4. R13 và R14 xung đột ở trường nào? Nên chọn bản nào làm đúng?
5. Liệt kê các raw IDs đã nhận trước A `01/07 00:00+07`.
6. Tính số raw, distinct IDs, retry excess, conflict IDs và canonical tại A.
7. Liệt kê completed event tháng 6 tại A và tính tổng amount.
8. Tính số raw, distinct IDs và canonical tại B.
9. Đếm retry excess và số raw bị quarantine tại B. Kiểm tra phương trình cân bằng.
10. Liệt kê completed tháng 6 hợp lệ tại B và tổng amount.
11. E110 thuộc tháng 6 hay tháng 7? Vì sao?
12. Viết bridge A→B: các event cộng thêm, event bị rút, tác động count/amount.
13. Tính first-arrival latency của E104 và E108.
14. R08 có tính vào late-first event rate không? Vì sao?
15. Tính late-first rate ở B với ngưỡng 2 giờ.
16. Tính conflict ID rate trên 11 IDs và quarantined raw fraction trên 14 raw.
17. Nếu báo theo `ingested_at`, E104/E108 sẽ bị phân kỳ ra sao?
18. Nếu E102 có thêm một delivery **cùng payload** sau B, KPI tháng 6 có thay đổi không?
19. Nếu E102 có thêm một delivery **khác amount**, chính sách conflict ảnh hưởng KPI thế nào?
20. Một SDK dùng `event_id` chỉ duy nhất trong mỗi app. Khóa dedup cần bao gồm gì?
21. Giải thích vì sao cùng cutoff/rule phải replay ra cùng canonical.
22. E108 đến sau mốc closing 48h bao lâu? Giải thích vì sao watermark không đảm bảo 100% completeness.
23. Tại sao số completed event xảy ra tháng 6 ở B là 4, còn checkout cohort 30/06 hoàn tất trong 24 giờ là 5?
24. Vì sao không tính được tỷ lệ 24h funnel chốt cuối cùng từ snapshot A?
25. Một đơn bị chuyển trạng thái COMPLETED hai lần với hai event ID khác nhau. Có được xóa một event theo `order_id` ngay không?
26. Nêu ít nhất sáu trường manifest để người khác tái lập KPI B.
27. Vì sao sửa một event bằng cách đổi amount giữ nguyên ID khác gửi lại qua mạng?
28. Viết một câu mô tả đúng cho trưởng nhóm rằng tháng 6 từ 1,6 lên 3,2 triệu là restatement, không phải tăng trưởng.

### Tự đối chiếu

1. `raw_id` định danh lượt ingest, `event_id` định danh hành động logic, `order_id` định danh đơn, `user_id` định danh người.
2. Chỉ khác `raw_id` và `ingested_at`; payload bất biến trùng → một E102.
3. Một E106 được retry; lần đầu đã nhận trong **4 giây**.
4. Amount **300.000 vs 900.000 VND**; quarantine cả E111, **không chọn bản mới nhất**.
5. **R01,R02,R03,R04,R06,R07,R09,R11,R13**.
6. A: **9 raw, 8 IDs, 1 retry, 0 conflict, 8 canonical**.
7. E102 (500.000), E106 (800.000), E111 (300.000) → **3 event, 1.600.000 VND**.
8. B: **14 raw, 11 IDs, 10 canonical**.
9. **2 retry excess**, **2 conflict raw**, \(14=2+2+10\).
10. E102, E104, E106, E108 → **4 event, 3.200.000 VND**.
11. E110 xảy ra **01/07 00:02**, nên completed **tháng 7**.
12. +E104 **1,2 triệu**, +E108 **0,7 triệu**, −E111 **0,3 triệu**: **+1 event, +1,6 triệu**.
13. E104 **3 giờ 50 phút**, E108 **58 giờ 40 phút**.
14. Không; E106 first ingest trễ 4 giây, R08 chỉ là retry delivery.
15. **2/10=20%** canonical hợp lệ.
16. **1/11≈9,09%** distinct ID; **2/14≈14,29%** raw deliveries.
17. Cả E104 và E108 bị đẩy sang **tháng 7** dù xảy ra tháng 6.
18. **Không đổi** nếu cùng ID/payload; tăng raw, tăng retry excess.
19. E102 thành conflict, bị quarantine tại cutoff có bản khác; phải **rút** E102 khỏi KPI kỳ ảnh hưởng và điều tra.
20. `(producer_id, event_id)` hoặc namespace tương đương.
21. Lọc cutoff, chọn first deterministic, version rule/transform ổn định; rerun không nhân event.
22. E108 nhận 03/07 09:00, mốc 48h sau cuối June là 03/07 00:00 → **muộn 9 giờ**.
23. Funnel theo **checkout cohort 30/06** cho phép completed của O5 vào **01/07**, còn June completed event chỉ tính event xảy ra tháng 6.
24. Checkout cuối ngày 30/06 chưa đủ **24h follow-up** tại A; một số completed còn chưa ingest.
25. Không ngay; cần state machine, version và điều kiện business duplicate; khác ID có thể là hai action thật.
26. Ví dụ `as_of`, `event_window`, timezone, namespace, payload rule version, conflict policy, dedup order, counts, checksum, report status.
27. Retry giữ payload bất biến và ID cũ; sửa giao dịch cần correction/revision event **ID mới và tham chiếu**.
28. Hai con số là **KPI cùng tháng 6 ở hai cutoff khác nhau**, thêm event đến muộn và rút conflict; không phải so sánh hai giai đoạn tăng trưởng.

## 30. Mẫu báo cáo và sổ giải thích phiên bản KPI

> **Chỉ số:** Số event `rental_completed` hợp lệ phát sinh trong tháng 6/2026, giờ Việt Nam.  
> **Cutoff A — 01/07 00:00:** 9 raw deliveries, 8 canonical events, tháng 6 có **3 completed events**, **1.600.000 VND**, trạng thái **tạm thời**.  
> **Cutoff B — 03/07 12:00:** 14 raw deliveries, 10 canonical events sau dedup/quarantine, tháng 6 có **4 completed events**, **3.200.000 VND**.  
> **Lý do:** thêm E104 **+1,2 triệu**, E108 **+0,7 triệu**; quarantine E111 **−0,3 triệu** vì payload mâu thuẫn; retry E106 không làm tăng số. E110 xảy ra tháng 7 nên không thuộc tháng 6.  
> **Chất lượng:** 2/10 canonical events trễ first arrival hơn 2 giờ; E108 vượt mốc closing giả định 48h.  
> **Hành động:** kiểm tra nguyên nhân E111, điều chỉnh chính sách late data/monitoring, phát hành manifest và bridge cho downstream; không gọi thay đổi A→B là tăng trưởng.

Sổ restatement nên có **metric ID**, cửa sổ business, `as_of` cũ/mới, data source version, canonical code version, event IDs added/retracted, tác động count/amount, reason code, approver và downstream notification.

## 31. Kết luận: một event đáng tin cần danh tính và thời điểm rõ

**Khử retry theo `event_id`** giúp một hành động logic không bị đếm nhiều lần khi mạng hoặc queue giao lại; **kiểm xung đột payload** giúp không chấp nhận im lặng những sự thật trái nhau dưới cùng ID; **kiểm tra late arrival** giúp không nhầm thời điểm pipeline nhận với thời điểm người dùng hành động.

Với **14 raw deliveries** của bài:

- **Snapshot A:** 9 raw → 8 canonical; tháng 6 có **3 completed events, 1.600.000 VND**.
- **Snapshot B:** 14 raw → 10 canonical; tháng 6 có **4 completed events, 3.200.000 VND**.
- **Cầu đối soát:** +E104, +E108, −E111; retry E106 không tăng KPI; E110 thuộc tháng 7.
- **Độ trễ:** E104/E108 là **2/10 first-late canonical events** ở B, còn R08 chỉ là retry đến sau.

**Nguyên tắc cuối:** với cùng **raw snapshot + cutoff + rule version**, pipeline phải cho cùng canonical và KPI khi chạy lại; với **cutoff khác**, mọi thay đổi phải có **bridge, dữ liệu gốc, data-as-of và trạng thái báo cáo** để người ra quyết định hiểu đúng.




