# Đối chiếu bất thường với thay đổi tracking, quy trình và sự kiện thực

> **Nguyên tắc quan trọng:** Một đường biểu đồ tăng vọt hoặc sụt đột ngột **chỉ là tín hiệu cần điều tra**, không tự chứng minh nhu cầu khách hàng thay đổi. Trước khi giải thích một điểm bất thường, phải kiểm tra: (1) **tracking/định nghĩa sự kiện** có đổi không; (2) **quy trình nghiệp vụ hoặc pipeline dữ liệu** có đổi không; và (3) có **sự kiện kinh doanh thực** được nguồn độc lập xác nhận không. Có ngày **nhiều nguyên nhân đồng thời**, nên không buộc dữ liệu vào một nhãn đơn giản.

Bài thuộc chương **Phát hiện bất thường** của module **DATA_ANALYTICS**. Theo phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo nhằm đưa ra khuyến nghị có căn cứ. Trọng tâm bài này là **đối soát, kiểm chứng giả thuyết và xác định hành động phù hợp sau khi hệ thống cảnh báo có điểm bất thường**.

**Dữ liệu, ngày triển khai, chiến dịch, đơn hàng và chính sách trong bài đều là ví dụ tổng hợp giả định**. Không có tuyên bố về hành vi thực tế của doanh nghiệp hoặc sản phẩm cụ thể. Các phép tính minh họa được xác định từ bảng giả định; mã Python/R/SQL là tài liệu thực hành, chưa được thực thi tại bước biên soạn này.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **anomaly detection** với **root-cause analysis** và suy luận nhân quả.
2. Tách ba lớp nguyên nhân: **tracking/instrumentation**, **quy trình vận hành hoặc xử lý dữ liệu**, **thay đổi thực tế của người dùng/kinh doanh**.
3. Chuẩn hóa **grain, timezone, event time, received time, snapshot as-of, definition version** trước khi so sánh KPI.
4. Dựng và đọc bảng đối soát **14 ngày**, gồm sự kiện đến trùng, sự kiện trễ và tăng booking thực.
5. Giải thích vì sao **deduplication** chưa đủ nếu còn nhóm theo **ngày nhận** thay vì **ngày phát sinh**.
6. Tính đúng ba tín hiệu: **11/11 raw +100% nhưng booking thực 0% thay đổi**, **13/11 raw −37,5% nhưng booking thực +4,17%**, **14/11 raw +77,27% nhưng booking thực +40,91%** so với cùng thứ tuần trước.
7. Dùng **Python/pandas**, **R** và **SQL** để điều tra theo bằng chứng có thể truy vết.
8. Thiết kế checklist, dashboard, quy tắc cảnh báo, chủ sở hữu hành động, phân tầng, theo dõi sau sửa và bài tập có đáp án.
9. Nhận diện giới hạn của **ngưỡng cố định**, mùa vụ, mẫu nhỏ, nhiều phép kiểm và các lỗi attribution.

## 2. Cảnh báo bất thường trả lời câu hỏi gì?

Một quy tắc đơn giản có thể nói: “Booking-event hôm nay khác thường so với thứ tương ứng tuần trước.” Nhưng một điểm bất thường còn ít nhất **bốn câu hỏi**:

| Câu hỏi | Muốn biết | Chưa thể khẳng định |
|---|---|---|
| **Có lệch không?** | Giá trị khác mốc so sánh bao nhiêu? | Vì sao lệch |
| **Nguồn ghi nhận có tin cậy không?** | Event phát sinh, nhận, đếm và dedup đúng không? | Nhu cầu thật tăng/giảm |
| **Quy trình có đổi không?** | ETL, approval flow, scheduler, routing, giờ xử lý có đổi? | Thay đổi quy trình gây ra mọi biến động |
| **Có biến cố thực được xác nhận không?** | Ledger, thanh toán, hoạt động, chiến dịch, sự cố hỗ trợ cùng phản ánh? | Tác động nhân quả của một chiến dịch |

**Anomaly detection ≠ diagnosis ≠ causal attribution**:

- *Detection* đánh dấu điểm cần điều tra bằng ngưỡng, mô hình hoặc kiểm soát chất lượng.
- *Diagnosis* so giả thuyết với nguồn chứng cứ độc lập, thay đổi hệ thống, log và thứ tự thời gian.
- *Causal attribution* cần thiết kế phù hợp (thử nghiệm, đối chứng, phương pháp suy luận nhân quả), không đủ chỉ vì hai đường dữ liệu biến động cùng ngày.

### 2.1. Ba lớp nguyên nhân có thể cùng tồn tại

```mermaid
flowchart TD
    A["Alert: số sự kiện booking_confirmed bất thường"] --> B{"Nguồn metric có thay đổi?"}
    B -->|Có| C["Tracking: duplicate, đổi event, đổi SDK, thiếu sự kiện"]
    B -->|Không/chưa rõ| D{"Lịch xử lý và nghiệp vụ có thay đổi?"}
    C --> D
    D -->|Có| E["Quy trình: đến trễ, backlog, batch, approval/routing"]
    D -->|Không/chưa rõ| F{"Nguồn nghiệp vụ độc lập có xác nhận?"}
    E --> F
    F -->|Có| G["Biến động kinh doanh thực có thể hiện diện"]
    F -->|Không| H["Kiểm định dữ liệu, độ trưởng thành, source completeness"]
    G --> I["Tách từng đóng góp; cân nhắc bằng chứng nhân quả"]
    H --> I
```

Các nhánh **không loại trừ nhau**. Trong ngày có chiến dịch thật, dữ liệu cũng có thể đến muộn hoặc bị gửi trùng. Không mặc định một alert chỉ có một root cause.

## 3. Định nghĩa KPI ở đúng grain

Trong bộ ví dụ, quan tâm **số booking đã xác nhận theo ngày phát sinh**, không phải “số lần hệ thống nhận event”.

- `booking_id`: định danh **một booking nghiệp vụ**.
- `event_id`: định danh logic của **một event**; retry/replay của cùng event phải giữ cùng event ID theo giả định bài học.
- `receipt_id`: định danh **một lần hệ thống nhận**; một `event_id` có thể có **nhiều receipt IDs**.
- `event_at`: booking được xác nhận khi nào.
- `received_at` / `ingested_at`: pipeline nhận event khi nào.
- `ledger_confirmed_at`: thời điểm confirmed theo **sổ cái booking độc lập**.
- `metric_version`, `sdk_version`, `pipeline_version`, `snapshot_as_of`: xác định phép đếm và trạng thái hệ thống.
- `is_eligible`: booking có thuộc phạm vi KPI không (status confirmed, không phải test/duplicate nghiệp vụ).

Với `D` là một ngày địa phương và `L` là tập booking nghiệp vụ đã đối soát:

\[
\mathrm{ConfirmedBookings}(D)
=\left|\{b\in L:\mathrm{confirmed\_at}(b)\in[D,D+1)\}\right|.
\]

Không thay bằng:

\[
\mathrm{RawReceivedEvents}(D)
=\#\{\text{receipt có received_at trong ngày }D\},
\]

vì một booking có thể có nhiều receipts và event có thể **phát sinh hôm qua nhưng đến hôm nay**.

### 3.1. Nhiều “đồng hồ” cần giữ riêng

| Mốc | Tác dụng | Nguy cơ nhầm |
|---|---|---|
| `event_at` | Phân bổ theo **ngày nghiệp vụ** | Client clock sai, event name không tương ứng booking |
| `received_at` | Giám sát độ trễ **đường truyền** | Đếm theo ngày nhận sẽ đổi phân phối ngày |
| `ingested_at` | Theo dõi ETL/warehouse | Retry hoặc batch làm vọt ingestion |
| `processed_at` | Lúc một bản ghi đã qua xử lý | Xử lý lại làm nhảy count |
| `ledger_confirmed_at` | Nguồn kiểm soát nghiệp vụ | Ledger cũng có thể bị trễ/backfill |
| `as_of` | Chốt những gì đã biết ở thời điểm báo cáo | Backfill làm KPI quá khứ đổi |

Dùng khoảng **[start,end)** để tránh đếm booking tại đúng 00:00 hai lần. Khi so sánh phải xác nhận timezone: ở đây mọi ngày thuộc **Asia/Ho_Chi_Minh (UTC+07)**. Không lấy `DATE(timestamp UTC)` rồi giả đó là ngày Việt Nam.

## 4. Bộ dữ liệu tổng hợp 14 ngày: ba hiện tượng khác nhau

**Thời gian:** 02–15/11/2026, đủ hai tuần thứ Hai–Chủ nhật. **Snapshot sau backfill:** 16/11/2026 **09:00 UTC+07**. Trong ví dụ, tất cả booking, sự kiện trễ và ledger đã hoàn chỉnh tại snapshot này.

**Chỉ số và đơn vị**:
- **Raw received**: số lần nhận event `booking_confirmed` trong ngày theo `received_at`, **chưa dedup**.
- **Ledger**: số booking confirmed theo ngày `ledger_confirmed_at`, được đối soát với hệ thống giao dịch **độc lập**.
- **Corrected event-time**: số event canonical sau dedup và gán về ngày `event_at`, chỉ tính khi dữ liệu đủ muộn đến snapshot.
- Mỗi booking của bộ giả định phát **đúng một event logic**; chỉ có một ngày replay và một nhóm nhận trễ.

| Ngày | Thứ | Raw received | Ledger confirmed | Corrected event-time | Ghi chú |
|---|---|---:|---:|---:|---|
| **02/11** | Hai | **80** | **80** | **80** | Tuần chuẩn |
| **03/11** | Ba | **84** | **84** | **84** | Tuần chuẩn |
| **04/11** | Tư | **92** | **92** | **92** | Tuần chuẩn |
| **05/11** | Năm | **88** | **88** | **88** | Tuần chuẩn |
| **06/11** | Sáu | **96** | **96** | **96** | Tuần chuẩn |
| **07/11** | Bảy | **110** | **110** | **110** | Tuần chuẩn |
| **08/11** | CN | **105** | **105** | **105** | Tuần chuẩn |
| **09/11** | Hai | **82** | **82** | **82** | Không có vấn đề pipeline |
| **10/11** | Ba | **86** | **86** | **86** | Không có vấn đề pipeline |
| **11/11** | Tư | **184** | **92** | **92** | **92 receipts bị replay trùng** |
| **12/11** | Năm | **90** | **90** | **90** | Không có vấn đề pipeline |
| **13/11** | Sáu | **60** | **100** | **100** | **40 sự kiện Fri đến ngày Sat** |
| **14/11** | Bảy | **195** | **155** | **155** | **40 sự kiện Fri đến trễ + tăng booking thực** |
| **15/11** | CN | **105** | **105** | **105** | Không có vấn đề pipeline |

**Quy ước khép kín:** `Corrected event-time` đã tính với **toàn bộ event có trước snapshot 16/11 09:00**, sau dedup đúng `event_id` và ghi ngày của `event_at`. Cột này bằng Ledger trong bộ tổng hợp **do cách dựng dữ liệu**, không phải định lý rằng mọi ledger và tracking trong đời thực luôn khớp.

### 4.1. Quy trình và sự kiện giả định trong hệ thống

- **11/11:** Một lần cập nhật bộ SDK gửi lại `booking_confirmed`; **92 event IDs** được nhận **hai lần**, mỗi lần có `receipt_id` khác nhau. Ledger chỉ có **92 booking**. Đây là **lỗi tracking/duplicate replay**, không có thêm 92 booking.
- **13/11:** Thay đổi routing của **một phân vùng đồng bộ** sang batch: trong **100 event thực phát sinh ngày Sáu**, **60 được nhận cùng ngày** và **40 chỉ nhận 08:00 thứ Bảy 14/11**. Ledger vẫn có **100 booking** ngày Sáu. Đây là **độ trễ pipeline/quy trình dữ liệu**, không chứng minh giảm nhu cầu.
- **14/11:** Có một chiến dịch marketing giả định bắt đầu buổi sáng và **booking theo ledger là 155**, so với **110 thứ Bảy tuần trước**; hệ thống nhận thêm **40 event thuộc ngày Sáu**, vì vậy raw received tăng thành **155+40=195**. Có **biến động kinh doanh thật** (booking confirmed thực sự nhiều hơn), đồng thời **artefact từ nhận trễ**. Không suy chiến dịch là nguyên nhân duy nhất của +45 booking nếu chưa thiết kế đánh giá nhân quả.

**Thứ tự và thời điểm thực tế** cần được xác nhận bằng release logs, ingestion logs và transaction ledger. Trong bài, những log này là **giả định được nêu sẵn** để thực hành kiểm chứng.

## 5. Ba phép tính khiến cách đọc dashboard thay đổi

### 5.1. Thứ Tư 11/11: tưởng tăng gấp đôi

So với **Thứ Tư 04/11**:

\[
\mathrm{RawWoW}_{11/11}
=\frac{184-92}{92}
=\boxed{+100\%}.
\]

Nhưng ledger và corrected event-time đều là **92** ở cả hai thứ Tư:

\[
\mathrm{LedgerWoW}_{11/11}
=\frac{92-92}{92}
=\boxed{0\%}.
\]

Vì **92 event IDs có hai receipts**, không phát sinh thêm 92 booking. Kết luận: **bất thường ở phép đo tracking**, cần sửa replay/dedup và kiểm soát release, **không báo kinh doanh tăng 100%**.

### 5.2. Thứ Sáu 13/11: tưởng giảm mạnh

So với **Thứ Sáu 06/11**:

\[
\mathrm{RawWoW}_{13/11}
=\frac{60-96}{96}
=\boxed{-37{,}5\%}.
\]

Ledger đã confirmed **100** booking:

\[
\mathrm{LedgerWoW}_{13/11}
=\frac{100-96}{96}
\approx\boxed{+4{,}17\%}.
\]

Chênh `100-60=40` là **40 event có event_at Fri nhưng received_at Sat**. Kết luận: theo dữ liệu có tại snapshot, **đây là sự chậm trễ trong quy trình đồng bộ**. Việc nhìn số raw Friday ở cuối ngày **chưa đủ** để kết luận demand giảm.

### 5.3. Thứ Bảy 14/11: tăng thật nhưng raw phóng đại

So với **Thứ Bảy 07/11**:

\[
\mathrm{RawWoW}_{14/11}
=\frac{195-110}{110}
=\frac{85}{110}\approx\boxed{+77{,}27\%}.
\]

Dựa trên ledger/corrected event-time:

\[
\mathrm{RealBookingsWoW}_{14/11}
=\frac{155-110}{110}
=\frac{45}{110}\approx\boxed{+40{,}91\%}.
\]

Trong 85 receipts tăng thêm so cùng thứ tuần trước:
- **+40** là sự kiện thực thuộc **ngày Sáu 13/11** nhưng nhận thứ Bảy.
- **+45** là **booking confirmed thực tăng** so với thứ Bảy trước (theo ledger).

Đây là phép phân rã **số học trên bộ giả định**, không phải bằng chứng chiến dịch *gây ra* 45 booking. **Một ngày có hai nguyên nhân**, nên việc gắn nhãn “toàn bộ tăng do marketing” hoặc “toàn bộ tăng do ETL” đều sai.

## 6. Đối soát ở cấp tuần tránh nhầm ảnh hưởng của dịch ngày

Tổng tuần **02–08/11**:

\[
80+84+92+88+96+110+105=\boxed{655}.
\]

Tổng tuần **09–15/11** theo **ledger/corrected event-time**:

\[
82+86+92+90+100+155+105=\boxed{710}.
\]

Trong khi tổng theo **raw received**:

\[
82+86+184+90+60+195+105=\boxed{802}.
\]

| Tổng tuần | Tuần 02–08/11 | Tuần 09–15/11 | Chênh số | Tăng trưởng |
|---|---:|---:|---:|---:|
| **Raw received** | **655** | **802** | **+147** | **+22,44%** |
| **Ledger confirmed** | **655** | **710** | **+55** | **+8,40%** |
| **Corrected event-time** | **655** | **710** | **+55** | **+8,40%** |

Vì **40 sự kiện** chỉ dời từ thứ Sáu sang thứ Bảy **trong cùng tuần**, sai lệch do pipeline delay **tổng tuần bằng 0** sau khi toàn bộ dữ liệu đã đến. Phần **+92 raw** vẫn còn ở tổng tuần do **duplicate receipts 11/11**:

\[
802-710=\boxed{92}.
\]

Giải thích tổng +55 của booking thực:
- Hai +2 ngày Hai/Ba; thứ Tư không đổi; thứ Năm +2; thứ Sáu +4; thứ Bảy +45; Chủ nhật không đổi.
- `2+2+0+2+4+45+0=\boxed{55}`.
- Đây là đối chiếu **định lượng**, không phân bổ nhân quả của các ngày.

**Bài học:** Một thay đổi thuần **received-day shift** có thể làm đột biến **theo ngày** mà không làm đổi tổng **theo tuần**, nếu tất cả receipt vẫn nằm cùng tuần và không có mất dữ liệu. Nhưng nếu event đến sang tuần sau, tổng tuần cũng có thể sai tạm thời.

## 7. Hai bước khác nhau: dedup và gán đúng event-time

Giả sử dashboard ban đầu đếm **receipt theo ngày nhận**. Có thể sửa theo hai bước:

1. **Dedup:** Giữ một receipt đại diện cho mỗi `event_id`. Replay 92 IDs ở 11/11 được loại khỏi số logical events.
2. **Gán theo event time:** Với logical event đã dedup, lấy `DATE(event_at tại business timezone)`, không lấy `DATE(received_at)`.

| Phương án | 11/11 | 13/11 | 14/11 | Tổng tuần 09–15/11 |
|---|---:|---:|---:|---:|
| **Raw receipts theo received-day** | 184 | 60 | 195 | **802** |
| **Dedup theo event_id nhưng vẫn theo received-day** | 92 | 60 | 195 | **710** |
| **Dedup + group theo event-day** | 92 | 100 | 155 | **710** |
| **Booking ledger theo confirmed-day** | 92 | 100 | 155 | **710** |

**Điểm dễ bỏ sót:** Dedup làm tổng tuần đúng nhưng **không sửa sai phân bố ngày 13–14/11**. Để giải thích KPI kinh doanh theo ngày, cần **cả event-time grouping** và **late-arrival policy**. Ngược lại, dashboard SRE/ETL về *khối lượng được nhận* có thể cố ý nhóm theo received-day; khi đó phải **đổi tên chỉ số** thay vì ép mọi loại dashboard dùng event-day.

## 8. Không có “nguồn đúng tuyệt đối” nếu thiếu kiểm tra độc lập

Trong ví dụ ledger là **nguồn kiểm soát**; ngoài đời thực nó cũng có thể:
- có bản ghi chuyển trạng thái chậm, hoàn tác, sửa lịch sử hoặc duplicate booking;
- dùng `confirmed_at` khác chuẩn định nghĩa của event tracking;
- có ngoại lệ test booking, khoản thanh toán thất bại hoặc đơn chưa đủ điều kiện;
- bị thay đổi logic `confirmed` trong một release.

Vì vậy, cần **tam giác kiểm chứng (triangulation)** bằng **nguồn có đường ghi nhận thực sự khác nhau**:

| Nguồn | Chứng cứ đóng góp | Giới hạn cần kiểm |
|---|---|---|
| **Booking ledger** | Booking IDs và confirmed timestamp | Backfill, definition version, status transitions |
| **Event receipts** | Replay/duplicate, received lag, client/server SDK | Clock skew, loss, multiple events per booking |
| **API/server access logs** | Request accepted/status, endpoint throughput | Request ≠ booking confirmed |
| **Payment/settlement** | Trạng thái giao dịch tiền | Thanh toán có thể đi trước/sau confirmed; refunds |
| **Experiment/marketing plan** | Campaign ID, launch timestamp, exposure | Chạy cùng ngày ≠ tác động nhân quả |
| **Support/incident/change logs** | Deploy, batch backlog, queue lag, approval changes | Tương quan thời gian chưa đủ để kết luận nguyên nhân |
| **Traffic/sessions** | Số lượt truy cập và funnel denominator | Bot, consent, attribution, tracking khác version |

**Độc lập** ở đây nghĩa là không cùng sao chép **một bảng hỏng**. Nếu hai dashboard đều dựng từ cùng pipeline tracking, việc chúng đồng thuận **không phải xác nhận độc lập**.

### 8.1. Checklist hạt nhân trước khi gọi một spike là “thật”

- `event_id` và `booking_id` có **uniqueness** đúng grain không?
- Có dữ liệu **late hoặc missing** khi nhìn snapshot ngắn không?
- `confirmed_at` cùng timezone/định nghĩa trên các nguồn không?
- Cùng cohort eligible, loại test/cancel/failed đúng policy?
- Có release, flags, routing, SDK, jobs hoặc lịch xử lý trùng mốc cảnh báo không?
- Nguồn ledger và hành vi khác có **cùng hướng và độ lớn hợp lý** không?
- Có phân biệt **sự kiện kinh doanh thực** với **nguyên nhân tạo ra sự kiện đó** không?

**Chốt:** Độ khớp giữa nguồn hỗ trợ giả thuyết “có thay đổi trong nghiệp vụ”, nhưng muốn giải thích **tại sao** thay đổi vẫn cần phân tích và thiết kế kiểm định tiếp theo.

## 9. Triage: quy trình điều tra một cảnh báo theo thứ tự rẻ đến đắt

Không bắt đầu bằng “chọn một mô hình mạnh hơn”. Bắt đầu bằng việc **xác nhận số liệu và ảnh hưởng quyết định**.

| Bước | Câu hỏi | Dữ liệu cần lấy | Quyết định tạm thời |
|---|---|---|---|
| **1. Xác định alert** | Chỉ số nào, grain nào, ngày nào, so với baseline nào? | Metric definition, chart query, timezone, threshold | Tránh tranh luận khi các bên nhìn hai KPI khác nhau |
| **2. Kiểm completeness** | Pipeline đã xử lý hết sự kiện trong cửa sổ chưa? | Ingestion watermark, partitions, queue lag, late rate | Cảnh báo “dữ liệu chưa hoàn chỉnh” thay vì “kinh doanh giảm” |
| **3. Kiểm cardinality** | `COUNT(*)` có khác `COUNT(DISTINCT event_id)` không? | Event ID, receipt ID, retry logs, SDK version | Nếu có replay, ưu tiên sửa measurement |
| **4. Kiểm clock và status** | Event-day khác receipt-day; status có đúng confirmed? | `event_at`, `received_at`, status ledger, revisions | Recompute event-time/canonical metric |
| **5. Kiểm change log** | Trước spike có deploy, routing, feature flag, quy trình review? | Deployment history, pipeline schedule, workflow audit | Mở giả thuyết tracking/quy trình |
| **6. Đối soát nguồn độc lập** | Ledger, payments, API logs có cùng hình dạng? | Booking IDs, confirmed ledger, reconciliation report | Phân biệt số đo và nghiệp vụ |
| **7. Phân rã theo nhóm** | Có tập trung ở SDK, app version, partition, địa bàn, kênh? | Segment dims as-of, event & business timestamps | Chọn nhóm kiểm tra, tránh suy diễn tổng |
| **8. Tìm biến cố thật** | Chiến dịch, hết hàng, thời tiết, tăng traffic, sự cố? | Campaign plan, session/traffic, inventory, incident log | Nêu bằng chứng phù hợp, không vội quy nhân quả |
| **9. Ra quyết định** | Có cần roll back, backfill, sửa metric, thêm capacity? | Mức ảnh hưởng, cost/error trade-off, owner | Giao hành động rõ điều kiện |
| **10. Theo dõi xác nhận** | Sau sửa, nguồn và KPI có trở lại đối soát? | Dashboard trước/sau, controls, audit trail | Đóng incident khi có evidence và quan sát lại |

### 9.1. Ba tình trạng triage cần tách

1. **Measurement incident**: Dashboard không đo đúng điều nó tuyên bố đo. Ví dụ `raw receipt count` bị coi nhầm là booking unique.
2. **Operational/process incident**: Hệ thống/nhân viên thay đổi cách xử lý hoặc tiến độ, làm một số trạng thái được xác nhận trễ, chưa mature hoặc backlog tăng.
3. **Business anomaly**: Đầu ra nghiệp vụ đã xác nhận thực sự khác baseline, có thể tốt hoặc xấu. **Nguyên nhân** vẫn cần nghiên cứu riêng.

Một alert có thể có **tối đa cả ba**. Ví dụ campaign thật được triển khai đúng lúc pipeline cũng chuyển sang batch.

### 9.2. Quy tắc “không im lặng”

Nếu số liệu chưa mature tại cutoff, người phân tích nên **báo provisional, độ trễ và giờ sẽ chốt**; không tự điền zero hoặc báo “đã mất 40 booking”. Nếu metric được restate sau backfill, phải lưu **phiên bản báo cáo trước/sau** và nguyên nhân đổi.

## 10. Phân biệt thay đổi **quy trình nghiệp vụ** với **quy trình dữ liệu**

Bộ 14 ngày chính có thay đổi **quy trình đồng bộ** (40 receipt đến muộn). Nhưng **quy trình nghiệp vụ** có thể đổi thật mà không gây lỗi tracking. Ví dụ **độc lập hoàn toàn**:

Một đội duyệt booking thêm bước **manual review** cho một số hồ sơ. So sánh hai cohort, mỗi cohort có **100 yêu cầu** độc lập theo mô tả giả định:

| Trạng thái theo mốc | Quy trình trước | Quy trình sau |
|---|---:|---:|
| Tổng yêu cầu | **100** | **100** |
| **Sau 1 giờ:** confirmed | **80** | **50** |
| Sau 1 giờ: pending | **15** | **45** |
| Sau 1 giờ: rejected | **5** | **5** |
| **Đến 48 giờ:** confirmed cuối cùng | **80** | **80** |
| Đến 48 giờ: không confirmed | **20** | **20** |

**Giả định maturation:** Trước đổi, 15 pending lúc 1 giờ sau đó bị từ chối/hết hạn. Sau đổi, trong 45 pending có **30 được duyệt trước mốc 48 giờ**, 15 bị từ chối/hết hạn; cộng với 5 bị từ chối sớm. Hai cohort ở 48 giờ đều có 80 confirmed và 20 không confirmed.

\[
\begin{aligned}
\mathrm{ConfirmWithin1h}_{\mathrm{before}}&=80/100=80\%,\\
\mathrm{ConfirmWithin1h}_{\mathrm{after}}&=50/100=50\%,\\
\mathrm{ConfirmWithin48h}_{\mathrm{before}}&=80/100=80\%,\\
\mathrm{ConfirmWithin48h}_{\mathrm{after}}&=80/100=80\%.
\end{aligned}
\]

**Cách diễn giải đúng:** Metric “confirmed trong 1 giờ” **giảm 30 điểm phần trăm** sau thay đổi, dù tỷ lệ cuối 48 giờ **không đổi** trong ví dụ. Đó là thay đổi **thời điểm trạng thái nghiệp vụ trở nên confirmed**; không nhất thiết là bug tracking, không cho phép kết luận tỷ lệ cuối cùng đã giảm 30 điểm.

**Không gộp** 200 yêu cầu ở kịch bản này với 14 ngày/booking của bộ chính. Đây là ca riêng nhằm phân biệt **maturation lag do quy trình duyệt** với **ingestion lag do pipeline**.

### 10.1. Khác biệt giữa các loại lag

| Loại trễ | Điều gì chưa có? | Ví dụ |
|---|---|---|
| **Business processing lag** | Booking **chưa thật sự confirmed** | Đang chờ duyệt khách/hồ sơ |
| **Instrumentation lag** | Booking confirmed rồi nhưng **event chưa phát ra** | Job phát event theo batch |
| **Transport/ingestion lag** | Event đã phát nhưng **chưa đến warehouse** | Queue/batch trễ 40 event |
| **Ledger reporting lag** | Booking có trạng thái nhưng báo cáo ledger **chưa công bố** | Chốt sổ kỳ sau |
| **Restatement lag** | Đã công bố nhưng sau đó **sửa lại** | Cancel/reversal hoặc bổ sung dữ liệu |

Không gán mọi trễ là “lỗi dữ liệu”: nếu nghiệp vụ chưa xác nhận, **booking confirmed tại thời điểm đó thực sự thấp**; dashboard phải nói rõ là **first-hour**, **as-of** hay **finalized**.

## 11. Tìm bất thường trên chuỗi có mùa vụ và thay đổi mức nền

Trong bộ 14 ngày, cuối tuần bình thường có volume cao hơn ngày đầu tuần. So “Saturday 155” với “Monday 82” là một **baseline không đồng nhất**, dễ tạo alert vô nghĩa.

**Một phép phát hiện minh họa**, chỉ dùng để học:

\[
r_D=\frac{x_D-x_{D-7}}{x_{D-7}},\qquad
\mathrm{flag}(D)=\mathbf1(|r_D|>0.30)
\]

khi `x_{D-7}>0` và cả hai ngày đã đủ dữ liệu. Đây là ngưỡng **±30% giả định của bài**, không phải chuẩn ngành hay mức kiểm định thống kê.

Áp dụng với `x_D` là **raw received count**:

| Ngày tuần 2 | Raw so cùng thứ tuần 1 | Tỷ lệ | Flag ±30%? |
|---|---|---:|---|
| 09/11 | 82 vs 80 | +2,50% | Không |
| 10/11 | 86 vs 84 | +2,38% | Không |
| **11/11** | **184 vs 92** | **+100,00%** | **Có** |
| 12/11 | 90 vs 88 | +2,27% | Không |
| **13/11** | **60 vs 96** | **−37,50%** | **Có** |
| **14/11** | **195 vs 110** | **+77,27%** | **Có** |
| 15/11 | 105 vs 105 | 0,00% | Không |

Nếu áp dụng cùng quy tắc trên **ledger/corrected event-time**, chỉ còn **14/11 (+40,91%)** vượt ngưỡng. **Cách tính thay đổi tập alert**, không phải nghiệp vụ tự biến đổi.

### 11.1. Vì sao một tuần trước là baseline yếu?

Chỉ có **một quan sát thứ Tư** và **một thứ Bảy** ở tuần chuẩn: không biết độ dao động tự nhiên của từng ngày. Biến động ±30% có thể phù hợp nhóm nhỏ nhưng quá nhạy hoặc quá trễ với nhóm khác.

Trong triển khai thật:
- dùng nhiều chu kỳ cùng thứ/giờ, tách ngày nghỉ, khuyến mãi, release windows;
- cân nhắc **median + MAD**, model seasonal residuals, count distribution với exposure, forecast intervals hoặc control charts có giả định thích hợp;
- để ý **regime change** khi sản phẩm mở rộng hoặc logic booking đổi;
- đặt **minimum count/exposure**, mức tác động nghiệp vụ và quy tắc xử lý denominator bằng 0.

**Flag = cần kiểm tra**, không phải p-value hay “có bằng chứng 95%”.

## 12. Robust baselines, độ không chắc chắn và nhiều alert

### 12.1. Median absolute deviation có vai trò gì?

Cho các residuals đã tách mùa vụ `e_t=y_t-\hat y_t`, định nghĩa:

\[
m=\operatorname{median}(e_t),\quad
MAD=\operatorname{median}(|e_t-m|).
\]

Một robust z-score minh họa cho data gần đối xứng:

\[
z_t^{\mathrm{robust}}
=\frac{e_t-m}{1.4826\,MAD}
\quad\text{khi }MAD>0.
\]

Hệ số **1,4826** chuẩn hóa MAD gần SD khi phân phối chuẩn; không có nghĩa dữ liệu booking luôn chuẩn. Nếu `MAD=0` (nhiều ngày giống nhau), **không chia cho zero**: cần phương án khác (count threshold, dispersion model, absolute difference) và giữ flag chất lượng.

**Không tính median/MAD bằng cả tương lai của điểm đang đánh giá** trong backtest online. Baseline phải chỉ dùng quá khứ **đã biết tại detection time**, tránh look-ahead. Với một mẫu 14 ngày và ba incident cùng tuần, không fit robust model phức tạp rồi coi threshold là kết luận.

### 12.2. False positives, false negatives và volume

- **False positive**: cảnh báo mà sau điều tra không có biến động có ý nghĩa kinh doanh hoặc lỗi đo thực tế.
- **False negative**: bỏ sót biến động có hậu quả lớn.
- **Detection delay**: thời gian từ incident đến khi hệ thống có đủ evidence phát alert.
- **Precision of alerts**: `TP/(TP+FP)` trên các alert đã được đánh nhãn/điều tra, nếu có ground truth đáng tin.
- **Recall**: `TP/(TP+FN)` nếu thực sự có cơ sở ghi nhận cả incident bỏ sót.

Một hệ thống báo hàng trăm metric, hàng trăm nhóm mỗi phút dễ tăng **số lượng false alerts**, kể cả khi mỗi phép thử có mức false positive nhỏ. Chọn quy tắc ưu tiên theo **business impact, điều kiện chất lượng dữ liệu và chi phí điều tra**, thay vì tự áp p-value 0.05 khắp nơi.

### 12.3. Severity và điều kiện dừng phát cảnh báo kinh doanh

Một dashboard nên phân biệt:
- `DATA_QUALITY_BLOCKED`: dữ liệu chưa đủ/đúng, không đưa ra kết luận kinh doanh;
- `MEASUREMENT_DRIFT`: định nghĩa tracking hoặc độ trùng/độ trễ thay đổi;
- `BUSINESS_CHANGE_POSSIBLE`: nguồn độc lập xác nhận biến động, chờ xác định nguyên nhân;
- `BUSINESS_CHANGE_CONFIRMED`: đã đối soát thay đổi outcome theo chuẩn, **không đồng nghĩa xác định tác nhân**;
- `UNRESOLVED`: chứng cứ mâu thuẫn, cần tiếp tục kiểm tra.

Các tên trạng thái trên là **đề xuất trong bài học**, không phải một chuẩn áp dụng bắt buộc.

## 13. Chiến dịch thật: xác nhận outcome khác chứng minh nguyên nhân

Ngày **14/11** trong bộ chính, ledger ghi **155 booking**, thứ Bảy trước là **110**. Giả sử có thêm **nguồn session độc lập**:

| Chỉ số | Thứ Bảy 07/11 | Thứ Bảy 14/11 | Thay đổi |
|---|---:|---:|---:|
| Sessions đủ điều kiện | **1.100** | **1.450** | **+350 = +31,82%** |
| Booking ledger confirmed | **110** | **155** | **+45 = +40,91%** |
| Conversion booking/sessions | **10,00%** | **10,69%** | **+0,69 điểm %** |

\[
\begin{aligned}
CVR_{07/11}&=110/1100=0.10,\\
CVR_{14/11}&=155/1450\approx0.10690,\\
\Delta CVR&\approx+0.00690
=\boxed{+0.69\text{ điểm phần trăm}}.
\end{aligned}
\]

Đây là **bằng chứng kết quả kinh doanh và lượng truy cập có thay đổi**. Nhưng chiến dịch cũng có thể trùng với mùa vụ, ngày trả lương, thay đổi giá/hàng tồn, thay đổi traffic mix hoặc chiến dịch khác.

Muốn ước lượng **hiệu quả tăng thêm của marketing** (*incrementality*), cần:
- mục tiêu can thiệp, đối tượng đủ điều kiện, người được exposure;
- thử nghiệm random hóa, geo holdout hoặc thiết kế quasi-experimental phù hợp;
- kiểm tra interference/spillovers, sample-ratio mismatch và tính nhất quán metric;
- baseline/covariates hợp lý, pre-trends nếu dùng Difference-in-Differences;
- interval uncertainty và giới hạn nhận diện.

**Không được nói “chiến dịch tạo thêm 45 booking”** chỉ từ phép trừ hai thứ Bảy; ta mới có bằng chứng **số booking đã xác nhận nhiều hơn 45** giữa hai ngày.

## 14. Phân rã theo phân khúc nhưng tránh Simpson và multiple comparisons

Các biến nên kiểm tra theo thứ tự có giả thuyết:
- `sdk_version`, `app_version`, `event_source` cho lỗi tracking;
- `ingestion_partition`, `queue`, `ETL_job` cho delay/loss;
- `approval_flow_version`, `status`, `reviewer_team` cho đổi quy trình;
- `city`, `channel`, `device`, `inventory_type`, `campaign_id` cho thay đổi kinh doanh.

**Nguyên tắc hai câu hỏi tách biệt**:

1. **Bất thường tập trung ở đâu?** Ví dụ raw receipts gấp đôi chỉ ở SDK v4.2, event IDs replay; đây là evidence trực tiếp hơn cho instrumentation.
2. **Tập trung nghĩa là tác nhân gây ra?** Chưa chắc. Traffic mix, thời điểm rollout, self-selection và cùng nền tảng ghi nhận có thể tạo tương quan.

Nếu chia 100 phân khúc, ít nhất một phân khúc có thể “vọt” do ngẫu nhiên. Không chọn đúng phân khúc tăng mạnh nhất rồi báo là nguyên nhân mà bỏ qua **mẫu số, nhiều phép kiểm, các cohort nhỏ, so sánh sau chọn mẫu**.

### 14.1. Cách đối chiếu denominator

Với `CVR=\mathrm{confirmed\ bookings}/\mathrm{eligible\ sessions}`:
- Nếu **numerator** là ledger confirmed booking theo booking date,
- nhưng **denominator** là sessions nhận theo ingest date hoặc chỉ app có tracking consent,
- ratio có thể méo **dù từng nguồn đếm đúng theo định nghĩa riêng**.

Phải nêu cohort, exposure time window và thời gian nhãn trưởng thành. Với nhiều sessions/người, CVR **bookings/sessions** khác **bookers/unique-users**; không dùng hai định nghĩa xen kẽ qua release.

## 15. Mô hình bằng chứng: hypothesis log, falsification và quyết định

Ghi **trước khi xem mọi dashboard tùy ý** một danh sách giả thuyết để tránh chỉ tìm evidence thuận chiều:

| Giả thuyết | Dấu hiệu **ủng hộ** | Dấu hiệu **bác bỏ/giảm tin cậy** | Hành động tiếp |
|---|---|---|---|
| **H1: replay tracking 11/11** | Raw tăng, `event_id` lặp; SDK retry log; ledger không tăng | Unique event IDs và ledger cũng tăng tương ứng; không có retry | Fix idempotence/dedup; xem lại dashboard lịch sử |
| **H2: late ingress 13–14/11** | Event_at Fri, received_at Sat; backlog partition; raw âm Fri/dương Sat | Không thấy 40 event Fri trong receipts Sat; ledger Fri cũng giảm | Fix pipeline/backfill, watermark monitoring |
| **H3: business spike 14/11** | Ledger/event-time unique tăng +45; traffic tăng; payment/API đối soát | Chỉ raw tăng, còn ledger/transaction unchanged | Phân tích mix, chiến dịch/sản phẩm, năng lực |
| **H4: chiến dịch gây spike** | Có exposure/đối chứng phù hợp và estimate tăng thêm có uncertainty | Không có exposure, biến gây nhiễu mạnh, placebo không đạt | Thiết kế thí nghiệm/đối chứng trước khi nêu causal effect |
| **H5: chậm vì approval flow** | Pending tăng, first-hour confirmed giảm; 48h matured không đổi | Các cohorts 48h confirmed cũng giảm độc lập | Phân tích SLA workflow, age và trường hợp chờ |

**Bằng chứng trực tiếp mạnh hơn việc trùng thời điểm:** Có log 92 event IDs replay ở 11/11 là chứng cứ chẩn đoán sát cơ chế; chiến dịch bắt đầu 14/11 chỉ là một giả thuyết **nguyên nhân của tăng booking thật**, không có bằng chứng causal chỉ từ timestamp.

### 15.1. Ghi lại quyết định tạm thời trước khi chốt

Một **incident investigation record** hữu ích có:
- `incident_id`, affected metric version, detector version;
- ngày/giờ theo timezone, `as_of` và số liệu provisional/final;
- biểu đồ raw, unique, corrected event-time, ledger cùng grain;
- release/job change IDs và `event_id/booking_id` mẫu kiểm chứng, không chia sẻ PII;
- giả thuyết, phép kiểm bác bỏ, kết quả, mức tin cậy và các **chỗ chưa biết**;
- owner, rollback/backfill/fix, giờ công bố lại, guardrail sau fix.

**Không âm thầm sửa số quá khứ**: nếu trước đây dashboard báo 184 raw booking ở 11/11 và nay điều chỉnh thành 92 booking canonical, phải version hóa và nêu lý do. KPI nghiệp vụ nên dùng canonical ledger/event-time theo định nghĩa đã công bố; còn raw receipts nên giữ làm chỉ số theo dõi pipeline.

## 16. Python: tái tạo từng event trong 14 ngày

Dùng Python 3, **pandas**, **NumPy**. Mỗi booking của ví dụ chính phát một `event_id` logic; replay tạo **receipt_id thứ hai** nhưng giữ `event_id/booking_id`. Toàn bộ dữ liệu là **giả định có thể kiểm thử**, không lấy từ hệ thống thật. Các ví dụ **chưa được chạy trong bước viết**, người học có thể thực thi `assert` khi thực hành.

```python
import pandas as pd
import numpy as np

TZ = "Asia/Ho_Chi_Minh"
days = pd.date_range("2026-11-02", periods=14, freq="D", tz=TZ)
ledger_counts = [
    80, 84, 92, 88, 96, 110, 105,
    82, 86, 92, 90, 100, 155, 105
]
as_of = pd.Timestamp("2026-11-16 09:00", tz=TZ)
ledger = pd.DataFrame({
    "business_day": days,
    "confirmed_bookings": ledger_counts
})
assert len(ledger) == 14
assert ledger["business_day"].is_unique
assert ledger["confirmed_bookings"].iloc[:7].sum() == 655
assert ledger["confirmed_bookings"].iloc[7:].sum() == 710

receipts = []
for day, n in zip(days, ledger_counts):
    ds = day.strftime("%Y%m%d")
    for i in range(1, n+1):
        event_id = f"evt-{ds}-{i:03d}"
        booking_id = f"booking-{ds}-{i:03d}"
        event_at = day + pd.Timedelta(hours=10)
        delayed = (ds == "20261113" and i > 60)
        received_at = (
            day + pd.Timedelta(days=1, hours=8)
            if delayed else event_at + pd.Timedelta(minutes=2)
        )
        receipts.append({
            "receipt_id": f"r-{ds}-{i:03d}-a",
            "event_id": event_id, "booking_id": booking_id,
            "event_at": event_at, "received_at": received_at,
            "sdk": "4.2" if ds == "20261111" else "4.1",
            "route": "batch" if delayed else "stream"
        })
        if ds == "20261111":
            # Replay nhận cùng logical event thứ hai, KHÔNG là booking mới.
            receipts.append({
                "receipt_id": f"r-{ds}-{i:03d}-b",
                "event_id": event_id, "booking_id": booking_id,
                "event_at": event_at,
                "received_at": event_at + pd.Timedelta(minutes=3),
                "sdk": "4.2", "route": "stream_replay"
            })

events = pd.DataFrame(receipts)
assert events["receipt_id"].is_unique
assert len(events) == 1457        # 655 + 802 receipts
assert events["event_id"].nunique() == 1365  # 655 + 710 events
assert len(events) - events["event_id"].nunique() == 92
assert (events["received_at"] <= as_of).all()
```

**Lưu ý:** `receipt_id` duy nhất không đồng nghĩa `event_id` duy nhất. Trong đời thực một `booking_id` có thể có nhiều sự kiện trạng thái khác nhau; cần lọc **đúng loại event và trạng thái nghiệp vụ**, không tự `drop_duplicates(booking_id)` mọi loại event.

### 16.1. Độ trễ 40 event

Trong ví dụ, **40 event** có `event_at=13/11 10:00` nhưng `received_at=14/11 08:00`, tức **22 giờ**. Các event bình thường đến sau 2 phút; replay 11/11 sau 3 phút. Đây là đặc tả giả định để luyện phân biệt **processing latency** với **thời điểm phát sinh**.

## 17. Python: đối soát raw, dedup và event-time

```python
available = events.loc[events["received_at"] <= as_of].copy()
available["received_day"] = available[
    "received_at"
].dt.normalize()
available["event_day"] = available["event_at"].dt.normalize()

raw_by_received = (
    available.groupby("received_day")
    .size().reindex(days, fill_value=0)
)
canonical = (
    available.sort_values(["received_at", "receipt_id"])
    .drop_duplicates("event_id", keep="first")
    .copy()
)
dedup_by_received = (
    canonical.groupby("received_day")
    .size().reindex(days, fill_value=0)
)
corrected_by_event = (
    canonical.groupby("event_day")
    .size().reindex(days, fill_value=0)
)

audit = ledger.set_index("business_day").copy()
audit["raw_received"] = raw_by_received
audit["dedup_received_day"] = dedup_by_received
audit["corrected_event_day"] = corrected_by_event
audit["raw_minus_ledger"] = (
    audit["raw_received"] - audit["confirmed_bookings"]
)

d11 = pd.Timestamp("2026-11-11", tz=TZ)
d13 = pd.Timestamp("2026-11-13", tz=TZ)
d14 = pd.Timestamp("2026-11-14", tz=TZ)

assert audit.loc[d11, "raw_received"] == 184
assert audit.loc[d11, "dedup_received_day"] == 92
assert audit.loc[d11, "corrected_event_day"] == 92
assert audit.loc[d13, "raw_received"] == 60
assert audit.loc[d13, "dedup_received_day"] == 60
assert audit.loc[d13, "corrected_event_day"] == 100
assert audit.loc[d14, "raw_received"] == 195
assert audit.loc[d14, "dedup_received_day"] == 195
assert audit.loc[d14, "corrected_event_day"] == 155
assert audit["corrected_event_day"].eq(
    audit["confirmed_bookings"]
).all()
assert audit["raw_received"].iloc[7:].sum() == 802
assert audit["corrected_event_day"].iloc[7:].sum() == 710

print(audit[[
    "confirmed_bookings", "raw_received",
    "dedup_received_day", "corrected_event_day",
    "raw_minus_ledger"
]])
```

**Dedup không tự sửa ngày**: `dedup_received_day` đã loại replay nên tuần 2 về 710, nhưng **Fri=60 và Sat=195** vẫn sai cho **booking theo ngày phát sinh**. Chỉ khi tiếp tục `groupby(event_day)`, lịch sử Fri=100, Sat=155 mới đối soát ledger.

### 17.1. Nhận diện trễ và duplicate là hai phép kiểm riêng

```python
late = available.loc[
    available["received_day"] != available["event_day"]
]
extra = len(available) - available["event_id"].nunique()

assert len(late) == 40
assert late["event_day"].eq(d13).all()
assert late["received_day"].eq(d14).all()
assert late["route"].eq("batch").all()
assert late["event_id"].is_unique
assert extra == 92
```

**40 late events không phải duplicates**; **92 extra receipts không phải bookings mới**. Production còn cần `event_name`, `status`, `metric_version`, `source`, watermark và quy tắc chọn revision khi cùng event ID được cập nhật.

## 18. Python: detector đơn giản theo cùng thứ

Ngưỡng **±30%** chỉ là quy tắc **đặt ra để luyện tập**, không phải ngưỡng phát hiện thống kê phổ quát. Hai ngày cùng thứ chỉ đáng so khi **đã đủ dữ liệu**, cùng timezone/grain và baseline đáng tin.

```python
audit = audit.sort_index()
week1_baseline = audit["confirmed_bookings"].shift(7)
compare = audit.iloc[7:].copy()
compare["prior_same_weekday"] = week1_baseline.iloc[7:]
assert compare["prior_same_weekday"].gt(0).all()

compare["raw_wow"] = (
    compare["raw_received"] /
    compare["prior_same_weekday"] - 1
)
compare["ledger_wow"] = (
    compare["confirmed_bookings"] /
    compare["prior_same_weekday"] - 1
)
compare["raw_flag"] = compare["raw_wow"].abs() > 0.30
compare["ledger_flag"] = compare["ledger_wow"].abs() > 0.30

assert set(compare.index[compare["raw_flag"]]) == {
    d11, d13, d14
}
assert set(compare.index[compare["ledger_flag"]]) == {d14}
assert np.isclose(compare.loc[d11, "raw_wow"], 1.0)
assert np.isclose(compare.loc[d11, "ledger_wow"], 0.0)
assert np.isclose(compare.loc[d13, "raw_wow"], -0.375)
assert np.isclose(compare.loc[d13, "ledger_wow"], 4/96)
assert np.isclose(compare.loc[d14, "raw_wow"], 85/110)
assert np.isclose(compare.loc[d14, "ledger_wow"], 45/110)

print(compare[[
    "raw_received", "confirmed_bookings", "prior_same_weekday",
    "raw_wow", "ledger_wow", "raw_flag", "ledger_flag"
]])
```

Trong **tuần baseline** mọi raw event count bằng ledger, nên có thể dùng chung `prior_same_weekday` để cô lập khác biệt của tuần hai. Trong production, cả hai chuỗi cần được **chuẩn hóa riêng** trước khi so, đặc biệt nếu baseline cũng có lỗi đo.

**Không dùng tỷ lệ WoW khi baseline bằng 0** hoặc dữ liệu chưa mature. Dùng mức chênh tuyệt đối và exposure/count-model phù hợp, phát cảnh báo trạng thái `DATA_QUALITY_BLOCKED` khi pipeline chưa hoàn chỉnh.

## 19. Python: scorecard và đồ thị đối chiếu

```python
w1, w2 = audit.iloc[:7], audit.iloc[7:]
summary = {
    "week1_raw": int(w1["raw_received"].sum()),
    "week1_ledger": int(w1["confirmed_bookings"].sum()),
    "week2_raw": int(w2["raw_received"].sum()),
    "week2_ledger": int(w2["confirmed_bookings"].sum()),
    "week2_corrected": int(w2["corrected_event_day"].sum()),
    "extra_replay_receipts": extra,
    "late_friday_to_saturday": len(late)
}
assert summary == {
    "week1_raw": 655, "week1_ledger": 655,
    "week2_raw": 802, "week2_ledger": 710,
    "week2_corrected": 710,
    "extra_replay_receipts": 92,
    "late_friday_to_saturday": 40
}
assert np.isclose((802-655)/655, 147/655)
assert np.isclose((710-655)/655, 55/655)
assert 802 - 710 == 92
assert (195-110) == (155-110) + 40
print(summary)
```

Một visualization có thể dùng chính `audit`, giữ cả ba chuỗi để nhìn rõ raw bị lệch:

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(audit.index, audit["raw_received"],
        marker="o", label="Raw received")
ax.plot(audit.index, audit["confirmed_bookings"],
        marker="s", label="Ledger confirmed")
ax.plot(audit.index, audit["corrected_event_day"],
        linestyle="--", label="Canonical event-time")
ax.set_title("Ví dụ: replay + late ingress + booking tăng thực")
ax.set_xlabel("Ngày Việt Nam")
ax.set_ylabel("Số lượng/ngày")
ax.legend()
fig.autofmt_xdate()
plt.show()
```

**Không xem hình như bằng chứng nhân quả:** Dashboard cho biết **kết quả đối soát**, không xác định chiến dịch nào đã tạo thêm booking. Sau correction vẫn cần kiểm completeness, định nghĩa trạng thái confirmed và độ độc lập thực sự giữa các nguồn.

## 20. SQL: tách raw receipts, canonical event và ledger

Với mô hình dữ liệu thực tế, cần các bảng/view có grain rõ ràng:

- `event_receipts(receipt_id,event_id,booking_id,event_name,event_at,received_at,sdk_version,pipeline_route)`: **một row cho một lần nhận**; retry có `receipt_id` khác nhưng cùng `event_id`.
- `booking_ledger(booking_id,confirmed_at,is_confirmed,is_test,ledger_version)`: một booking canonical theo snapshot ledger, có kiểm tra status và phạm vi.
- `data_snapshot`: cutoff nhận dữ liệu, phiên bản mapping và trạng thái chốt.

**Giả định query**: `event_at`, `received_at` và `confirmed_at` là `timestamptz`; dữ liệu đã được as-of-filter đúng **16/11/2026 09:00+07**; `event_id` ổn định cho retry. Những tên bảng trên chỉ mang tính minh họa, **không phải tên bảng có thật của công ty**.

### 20.1. Số lượng theo ngày nhận, trước và sau dedup

PostgreSQL-style SQL:

```sql
WITH valid_receipts AS (
    SELECT
        receipt_id, event_id, booking_id,
        event_at, received_at,
        (received_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
          AS received_day,
        (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
          AS event_day
    FROM event_receipts
    WHERE event_name = 'booking_confirmed'
      AND received_at < TIMESTAMPTZ '2026-11-16 09:00:00+07'
      AND event_at >= TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND event_at < TIMESTAMPTZ '2026-11-16 00:00:00+07'
),
canonical AS (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY received_at, receipt_id
        ) AS rn
    FROM valid_receipts
),
raw_daily AS (
    SELECT received_day AS day, COUNT(*) AS raw_received
    FROM valid_receipts
    GROUP BY received_day
),
dedup_received_daily AS (
    SELECT received_day AS day, COUNT(*) AS dedup_received
    FROM canonical
    WHERE rn = 1
    GROUP BY received_day
),
corrected_event_daily AS (
    SELECT event_day AS day, COUNT(*) AS corrected_event_time
    FROM canonical
    WHERE rn = 1
    GROUP BY event_day
)
SELECT
    d.day,
    COALESCE(r.raw_received, 0) AS raw_received,
    COALESCE(dr.dedup_received, 0) AS dedup_received_day,
    COALESCE(ce.corrected_event_time, 0) AS corrected_event_day
FROM generate_series(
    DATE '2026-11-02', DATE '2026-11-15', INTERVAL '1 day'
) AS d(day)
LEFT JOIN raw_daily AS r ON r.day = d.day::date
LEFT JOIN dedup_received_daily AS dr ON dr.day = d.day::date
LEFT JOIN corrected_event_daily AS ce ON ce.day = d.day::date
ORDER BY d.day;
```

**Kỳ vọng của bộ giả định:** Ngày 11/11 có `184/92/92`; 13/11 `60/60/100`; 14/11 `195/195/155` (tương ứng raw/dedup-by-received/corrected-event-day).

**Lưu ý production:** Điều kiện `event_at` ở đây chỉ xét đúng cohort hai tuần. Nếu mục tiêu là **thống kê mọi receipt thực tế nhận theo ngày**, cần bỏ/đổi filter event-time cho phù hợp; không gọi một cohort-restricted receipt count là tổng traffic ingestion toàn bộ hệ thống. `COALESCE(0)` chỉ hợp lệ sau khi xác nhận **lịch ngày và completeness**. Nếu source thiếu chưa final, phải trả trạng thái provisional thay vì tự coi ngày thiếu là 0.

### 20.2. Đối chiếu với ledger ở cùng business day

```sql
WITH ledger_daily AS (
    SELECT
        (confirmed_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
           AS business_day,
        COUNT(DISTINCT booking_id) AS confirmed_bookings
    FROM booking_ledger
    WHERE is_confirmed = TRUE
      AND is_test = FALSE
      AND confirmed_at >= TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND confirmed_at < TIMESTAMPTZ '2026-11-16 00:00:00+07'
    GROUP BY 1
)
SELECT business_day, confirmed_bookings
FROM ledger_daily
ORDER BY business_day;
```

Trong **hệ thống thật** còn phải loại hoặc theo dõi cancelled/reversed, snapshot revisions và chính sách “confirmed” (first confirmed hay latest final). Nếu một booking đổi trạng thái nhiều lần, `COUNT(DISTINCT booking_id)` chỉ đúng khi đã lọc lifecycle và version **cùng hợp đồng định nghĩa KPI**.

### 20.3. Tại sao `COUNT(DISTINCT booking_id)` không thay thế mọi công việc?

- Một booking có thể phát **nhiều event hợp lệ** cùng ngày (created, confirmed, modified).
- Một booking có thể đi qua nhiều trạng thái; `booking_id` unique chưa xác nhận status confirmed.
- Dữ liệu có booking ID null, client ID mismatch hoặc mapping hai ID về một thực thể?
- Không đủ thông tin về **event-day**, **received-day** và **receipt retry** nếu chỉ nhìn tổng distinct IDs.

Cách bền vững là **chuẩn hóa định nghĩa**, **khôi phục canonical event/booking lifecycle**, sau đó mới đếm theo đúng grain.

## 21. SQL QA cho tracking, pipeline và change logs

```sql
-- Receipts thừa so với logical events theo từng ngày nhận:
SELECT
    (received_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS day,
    COUNT(*) AS receipt_count,
    COUNT(DISTINCT event_id) AS distinct_event_ids,
    COUNT(*) - COUNT(DISTINCT event_id) AS excess_receipts
FROM event_receipts
WHERE event_name = 'booking_confirmed'
  AND received_at >= TIMESTAMPTZ '2026-11-02 00:00:00+07'
  AND received_at < TIMESTAMPTZ '2026-11-16 00:00:00+07'
GROUP BY 1
ORDER BY day;

-- Trễ liên ngày khi event_at và received_at khác ngày địa phương:
SELECT
    event_id, booking_id, event_at, received_at,
    EXTRACT(EPOCH FROM (received_at - event_at))/3600.0
      AS lag_hours,
    pipeline_route
FROM event_receipts
WHERE (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
   <> (received_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;

-- Kiểm tra receipt_id không duy nhất (data contract violation):
SELECT receipt_id, COUNT(*) AS n
FROM event_receipts
GROUP BY receipt_id
HAVING COUNT(*) > 1;
```

**Cảnh báo về `excess_receipts` trong query thứ nhất:** `COUNT(*)-COUNT(DISTINCT event_id)` theo **ngày nhận** là chỉ báo nhanh, **không phải tổng duplicate chuẩn** nếu cùng `event_id` xuất hiện trên **nhiều ngày** hoặc có `event_id` null. Muốn dedup chính xác phải nhóm theo `event_id` toàn cửa sổ sự kiện (kể cả history cần thiết), kiểm phiên bản; nếu source ghi null IDs, ưu tiên sửa instrumentation. Trong bộ giả định replay diễn ra **cùng ngày**, nên query minh họa trả **92 extras vào 11/11**.

Một kiểm tra bổ sung nên gồm:
- `received_at < event_at`: clock skew/timezone? Nên tách **negative lag**.
- So sánh lag p50/p95/p99 theo partition và SDK, kiểm traffic volume để tránh chỉ p95 trên vài events.
- `event_name` mới hoặc đổi enum sau deploy?
- `app_version`, `sdk_version`, `pipeline_route` có release windows và rollout cohorts rõ?
- Kiểm counts theo `booking_id` của ledger đã confirmed **vs** canonical event IDs.
- `ingestion_watermark` thực sự vượt **điểm kết thúc ngày + allowed lateness** trước khi chốt anomaly?
- Rerun/backfill/replay có `job_id` và idempotency key? Có versioned restatement?
- Nếu process thay đổi approval time, so **pending→confirmed transition** và age cohort thay vì gán mọi thứ là ingestion.

## 22. R: bảng đối chiếu độc lập không cần thêm package

Base R đủ tái tạo **phép tính và phân loại** của bộ 14 ngày, dù không tái tạo từng receipt như Python. Đây là **phép kiểm chéo độc lập ở grain ngày**.

```r
dates <- seq(as.Date("2026-11-02"),
             as.Date("2026-11-15"), by="day")
raw <- c(
  80,84,92,88,96,110,105,
  82,86,184,90,60,195,105
)
ledger <- c(
  80,84,92,88,96,110,105,
  82,86,92,90,100,155,105
)
corrected <- ledger  # đã dedup + event-time như giả định

d <- data.frame(
  day=dates, raw=raw, ledger=ledger,
  corrected=corrected
)
stopifnot(
  nrow(d)==14L,
  sum(d$raw[1:7])==655,
  sum(d$raw[8:14])==802,
  sum(d$ledger[8:14])==710,
  all(d$corrected==d$ledger)
)

# Thứ tương ứng: chỉ so 7 ngày tuần 2 với 7 ngày tuần 1.
prior <- d$ledger[1:7]
raw_wow <- d$raw[8:14]/prior - 1
ledger_wow <- d$ledger[8:14]/prior - 1
raw_alert_days <- d$day[8:14][abs(raw_wow) > 0.30]
ledger_alert_days <- d$day[8:14][abs(ledger_wow) > 0.30]

stopifnot(
  identical(raw_alert_days, as.Date(c(
    "2026-11-11","2026-11-13","2026-11-14"
  ))),
  identical(ledger_alert_days, as.Date("2026-11-14")),
  isTRUE(all.equal(raw_wow[3], 1.0)),
  isTRUE(all.equal(raw_wow[5], -0.375)),
  isTRUE(all.equal(raw_wow[6], 85/110)),
  isTRUE(all.equal(ledger_wow[6], 45/110))
)

print(data.frame(
  day=d$day[8:14],
  raw_wow_pct=100*raw_wow,
  ledger_wow_pct=100*ledger_wow
))
```

**Diễn giải:** Alert không thể tự xác định nguyên nhân. R code chỉ **khẳng định phép toán trên dữ liệu được cấp**, không tự xác minh các event IDs, deployment logs, payment hoặc campaign. Khi áp dụng thật phải nối thêm nguồn kiểm chứng.

### 22.1. Cách kiểm tra độ lệch ngay trên tỷ lệ conversion

Với số sessions giả định **1.100 vs 1.450** của hai thứ Bảy, tính:

```r
sessions <- c(1100, 1450)
bookings <- c(110, 155)

conversion <- bookings / sessions
conversion_pp <- 100 * (conversion[2] - conversion[1])

stopifnot(
  isTRUE(all.equal(conversion[1], 0.10)),
  isTRUE(all.equal(conversion[2], 155/1450)),
  isTRUE(all.equal(conversion_pp,
                   100*(155/1450 - 110/1100)))
)
print(conversion_pp)  # khoảng +0.69 điểm phần trăm
```

Tỷ lệ tăng khác nhau giữa sessions và bookings có thể do mix, sản phẩm, giá, campaign hoặc noise; không suy ra hiệu ứng nhân quả từ hai điểm.

## 23. Snapshot, late arrivals và quy tắc điều chỉnh sau công bố

Khi dữ liệu đến muộn, có ít nhất **hai bản sự thật báo cáo** cần phân biệt:

1. **As-known-at-time:** tại thời điểm nhận báo cáo `t`, dữ liệu mới biết gì? Ví dụ chiều 13/11 raw nhận được 60 events dù ledger đã biết 100.
2. **Event-time restated/final:** sau khi nhận đủ trễ và được xác thực, event thuộc ngày nghiệp vụ nào? Trong bộ chính, 40 events được gán lại vào 13/11 sau snapshot ngày 16/11.

**Không được lặng lẽ thay bản xuất trước** bằng số final mà không nêu **thời điểm công bố và phiên bản nguồn**. Một data contract nên có:

| Trường | Chức năng |
|---|---|
| `metric_name`, `metric_version` | Định nghĩa KPI (booking canonical vs raw receipts) |
| `business_date` | Ngày phát sinh theo timezone được chọn |
| `data_as_of` | Dữ liệu đã biết đến lúc nào |
| `event_time_watermark` | Nguồn đã xử lý event-time tới đâu |
| `allowed_lateness` | Khoảng trễ được chấp nhận trước khi chốt |
| `source_system`, `source_version` | Đường ghi nhận và release version |
| `report_version`, `restated_at` | Lịch sử công bố/điều chỉnh |
| `quality_status` | Provisional, complete, blocked, restated |
| `reconciliation_delta` | Chênh so với nguồn kiểm soát đúng grain |
| `owner`, `reason_code` | Ai xác nhận và vì sao đổi |

### 23.1. Watermark không phải một mốc kỳ diệu

Một pipeline xử lý streaming có thể dùng **watermark** để ước lượng dữ liệu event-time đã tiến tới đâu; khái niệm và cách cấu hình tùy hệ thống. Một watermark chỉ hữu ích khi **độ trễ thực tế được giám sát**, vẫn có thể có late events sau ngưỡng, cần policy side output/backfill/retractions. Không tự suy “đúng 00:00 là mọi event ngày cũ đã có”.

**Lưu hai ảnh chụp**, nếu cần:
- Báo cáo provisional ở cuối 13/11: raw Friday **60** và trạng thái completeness chưa đủ.
- Báo cáo restated sau 16/11 09:00: corrected Friday **100** với **40 late events** được cộng vào ngày nghiệp vụ, có audit trail.

### 23.2. Quy tắc điều tra khi ledger và tracking không khớp

Nếu `corrected_events - ledger != 0`:
- so `booking_id` có trong một bên không có bên kia (anti-join);
- kiểm status/eligibility (test, cancelled, retry, merged orders, fraud);
- kiểm `event_at` vs `confirmed_at` và timezone;
- xem records đến muộn, client clock drift, event naming/version;
- lưu số missing/extra **theo cả hai phía**, không chỉ tổng chênh (ví dụ 10 missing và 10 extra có net delta 0).

**Net delta=0 không chứng minh one-to-one matching.** Khi có thể, làm đối soát **tập ID** cùng trạng thái/phiên bản, không chỉ hai tổng bằng nhau.

## 24. Checklist nghiệm thu một kết luận “anomaly đã được giải thích”

### 24.1. Metric và dữ liệu

1. **Tên metric** phân biệt booking canonical, event logical, receipt raw, cohort theo status?
2. **Grain và ID**: `booking_id, event_id, receipt_id` có rõ ràng, uniqueness đúng?
3. **Cửa sổ** `[start,end)`, timezone, granularity và cohort eligibility nhất quán?
4. **Completeness**: ingestion watermark đủ, nguồn chưa mature được đánh provisional?
5. **Dedup**: replay cùng logical event ID, hoặc quy tắc business-key nếu event ID khác?
6. **Event-time**: sau dedup đã trả event về đúng ngày phát sinh chưa?
7. **Status/ledger**: confirmed, cancel/refund/reversal, test bookings xử lý đúng policy?
8. **Reconciliation**: so cả **ID sets** và số counts, không chỉ net delta?
9. **Versioning**: tracking, ETL, ledger, dashboard query cùng version/historic snapshot?
10. **Nguồn độc lập**: dashboard đối soát có thật sự dựa trên pipeline khác không?

### 24.2. Baseline và tính xác thực của alert

11. **Cùng thứ/giờ**: Có tránh so weekend với weekday không?
12. **Độ dài lịch sử**: Có đủ nhiều tuần/mùa để ước tính biến động tự nhiên không?
13. **Ngưỡng**: Ngưỡng ±30% chỉ để học, đã chọn theo false alarm/business cost chưa?
14. **Denominator**: Nếu baseline 0, có báo absolute delta thay vì chia bừa?
15. **Matured window**: Có hoãn kết luận khi ngày mới chưa có toàn bộ event?
16. **Outliers/missing**: Hệ thống phân biệt genuine zero với missing records?
17. **Multiple comparisons**: Nhiều segment/metrics có khiến false alerts tăng không?
18. **Drift**: Có policy thay baseline khi business regime/metric definition đổi không?

### 24.3. Chẩn đoán ba lớp nguyên nhân

19. **Tracking**: Release/SDK version, duplicate receipts, event name, client clock và consent thay đổi?
20. **Pipeline**: Queue delay, batch reroute, retry, backfill và ingestion lag theo partition?
21. **Quy trình nghiệp vụ**: Pending, manual review, approval SLA, status transition/maturity thay đổi?
22. **Biến cố thực**: Ledger, sessions, requests, payments/inventory/support logs cùng phản ánh?
23. **Phân tách**: Có ngày nhiều nguyên nhân, đã lượng hóa từng phần và giữ residual chưa rõ?
24. **Causality**: Không nói campaign tạo thêm booking chỉ vì launched cùng ngày?
25. **Phân khúc**: Có xem mix/denominator, sample sizes và tổ hợp nhiều phép thử?
26. **Falsification**: Có liệt kê bằng chứng có thể bác bỏ từng giả thuyết?
27. **Hành động**: Đã rõ owner, cách sửa, backfill, release rollback, guardrails?
28. **Theo dõi**: Có xác nhận chênh đã về 0 sau fix và không tái diễn qua vài chu kỳ?
29. **Báo cáo**: Ghi as-of, chất lượng dữ liệu, certainty và limitations?
30. **Kiểm toán**: Lưu incident decision log, source/revision và báo cáo đã restate?

**Một phân tích tốt cần biết nói “chưa rõ”** khi bằng chứng không đủ. Nên giữ trạng thái `UNRESOLVED` và nêu phép kiểm kế tiếp thay vì chọn bừa một nguyên nhân.

## 25. Bài tập thực hành

Trừ khi ghi rõ **“ví dụ độc lập”**, bài tập sử dụng **bộ 14 ngày ở mục 4**, cùng thứ tuần trước làm baseline, số liệu đã final **16/11/2026 09:00+07**. Ngưỡng ±30% là ngưỡng giả định học tập, không được diễn giải như mức ý nghĩa thống kê.

**Bài 1 — Ba loại nguyên nhân.** Phân biệt tracking anomaly, data-processing anomaly và genuine business anomaly bằng một câu cho mỗi loại.

**Bài 2 — Cùng thứ.** Tính mức tăng `raw received` 11/11 so với 04/11.

**Bài 3 — Ledger 11/11.** Tính mức thay đổi số booking confirmed của hai thứ Tư và giải thích vì sao khác raw.

**Bài 4 — Duplicate.** Có bao nhiêu receipt “thừa” vào 11/11? Nếu mỗi event bị gửi hai lần, số event IDs độc nhất là bao nhiêu?

**Bài 5 — Friday raw.** Tính phần trăm thay đổi raw 13/11 so với 06/11.

**Bài 6 — Friday ledger.** Tính phần trăm thay đổi confirmed booking theo ledger trên hai thứ Sáu.

**Bài 7 — Delay.** Bao nhiêu event thuộc Friday 13/11 được nhận Saturday 14/11? Theo thông số Python giả định, độ trễ mỗi event đó là mấy giờ?

**Bài 8 — Saturday raw.** So 195 receipts với 110 của thứ Bảy trước, tính mức tăng tuyệt đối và tương đối.

**Bài 9 — Saturday thực.** So 155 booking với 110 của thứ Bảy trước; tăng tuyệt đối và tương đối thế nào?

**Bài 10 — Một ngày hai nguyên nhân.** Giải thích phép phân rã `195-110=(155-110)+40`. Có được gọi +45 là tăng thêm do chiến dịch không?

**Bài 11 — Tuần chuẩn.** Tính tổng 7 ngày 02–08/11.

**Bài 12 — Tuần 2 raw.** Tính tổng raw events 09–15/11 và tăng trưởng so tuần chuẩn.

**Bài 13 — Tuần 2 canonical.** Tính tổng ledger/corrected và tăng trưởng so tuần chuẩn.

**Bài 14 — Đối soát tổng tuần.** Raw và corrected tuần 2 lệch bao nhiêu? Vì sao 40 late events không làm tổng tuần 2 lệch thêm?

**Bài 15 — Detector.** Nếu flag khi `|WoW|>30%`, raw có những ngày nào bị flag? Corrected/ledger có ngày nào?

**Bài 16 — Dedup nhưng sai ngày.** Sau khi loại replay 11/11, nếu vẫn group theo received-day thì Friday và Saturday còn bao nhiêu? Tại sao chưa đúng KPI kinh doanh?

**Bài 17 — Chỉnh ngày.** Sau khi dedup và group theo event-day, Friday và Saturday là bao nhiêu? So với ledger thế nào?

**Bài 18 — Snapshot sớm.** Nếu chốt dashboard vào cuối Friday 13/11 **trước khi 40 event nhận sang Sat**, có được kết luận booking confirmed thực giảm mạnh không? Nên ghi quality status gì?

**Bài 19 — Hai loại thời gian.** Phân biệt `event_at` với `received_at` và chỉ ra chỉ số nào cố ý nên dùng received-time.

**Bài 20 — Sessions.** Với 1.100 sessions/110 booking và 1.450 sessions/155 booking ở hai thứ Bảy, tính conversion rate và chênh **điểm phần trăm**.

**Bài 21 — Tác động nhân quả.** Vì sao có chiến dịch vào 14/11 và booking tăng 45 không đủ để kết luận chiến dịch gây ra 45 booking?

**Bài 22 — Nguồn “độc lập”.** Hai dashboard cùng lấy dữ liệu từ một ETL có đủ để xác nhận business spike không? Nêu hai loại nguồn kiểm tra khác.

**Bài 23 — Quy trình duyệt (ví dụ độc lập).** Từ bảng 100 yêu cầu trước/sau manual review ở mục 10, tính tỷ lệ confirmed trong 1 giờ và 48 giờ. Diễn giải vì sao hai kết luận có thể khác nhau.

**Bài 24 — Maturity.** Phân biệt business processing lag với ingestion lag. Một ticket pending thật và một event confirmed nhưng chờ batch có cùng ý nghĩa không?

**Bài 25 — Nguồn mâu thuẫn.** Nếu event IDs unique đúng nhưng ledger ít hơn 10 booking, nêu ít nhất bốn nguyên nhân cần kiểm chứng trước khi gọi “10 booking mới”.

**Bài 26 — Alert baseline.** Vì sao so Saturday với Monday, dùng một tuần baseline, hoặc chia cho giá trị baseline 0 có thể gây báo động sai?

**Bài 27 — Triaging/hành động.** Giao owner và hành động khắc phục cho ba điểm 11/11, 13/11, 14/11. Có cần rollback campaign ngay không?

**Bài 28 — Viết báo cáo.** Viết 6–8 câu nêu cohort, snapshot, raw và canonical totals, ba ngày nổi bật, chênh lệch tracking/quy trình/booking thật và giới hạn nhân quả.

## 26. Đáp án và tự đối chiếu

1. **Tracking:** hệ thống ghi event sai (replay/thiếu/đổi event name). **Data-processing:** event đúng nhưng tới hoặc được xử lý trễ nên hiện sai kỳ. **Business:** số booking confirmed theo nguồn giao dịch đã đối soát thực sự đổi; có thể do nhiều nguyên nhân.
2. `(184-92)/92=\boxed{+100\%}`.
3. `(92-92)/92=\boxed{0\%}`. Raw có **92 receipts replay**, không có thêm 92 bookings.
4. `184-92=\boxed{92}` extra receipts, **92 event IDs logic** và **184 receipts** cho ngày 11/11.
5. `(60-96)/96=-36/96=\boxed{-37.5\%}`.
6. `(100-96)/96=4/96≈\boxed{+4.17\%}`.
7. **40 event IDs distinct** phát sinh Fri, nhận Sat. `14/11\ 08{:}00-13/11\ 10{:}00=\boxed{22\text{ giờ}}`.
8. `195-110=\boxed{85}`; `85/110≈\boxed{+77.27\%}`.
9. `155-110=\boxed{45}`; `45/110≈\boxed{+40.91\%}`.
10. **+40** đến trễ từ Friday và **+45** booking Sat tăng so thứ Bảy trước. Không khẳng định toàn bộ 45 do campaign: chưa có counterfactual/đối chứng.
11. `80+84+92+88+96+110+105=\boxed{655}`.
12. `82+86+184+90+60+195+105=\boxed{802}`; tăng `(802-655)/655=147/655≈\boxed{22.44\%}`.
13. `82+86+92+90+100+155+105=\boxed{710}`; tăng `(710-655)/655=55/655≈\boxed{8.40\%}`.
14. `802-710=\boxed{92}` do replay. 40 late chuyển **Fri→Sat trong cùng tuần**, nên tổng tuần không đổi sau khi đủ dữ liệu.
15. Raw flags: **11,13,14/11**. Corrected/ledger flags: **chỉ 14/11** (+40,91%). Threshold là demo, không phải kết luận significance.
16. Sau dedup mà vẫn group by received-day: **Fri=60, Sat=195**. Vẫn gán 40 event Fri vào Sat, nên không đúng metric booking theo ngày nghiệp vụ.
17. Sau dedup + group by event-day: **Fri=100, Sat=155**, khớp ledger giả định.
18. **Không.** Ít nhất 40 events chưa hoàn tất ingest; nên báo `PROVISIONAL/DATA_QUALITY_BLOCKED` và độ trễ, sau đó restate theo event-time.
19. `event_at` là thời điểm nghiệp vụ được ghi nhận; `received_at` là thời điểm hệ thống nhận. KPI **lưu lượng ingestion hoặc pipeline load** có thể dùng received-time một cách có chủ đích, còn booking theo ngày confirmed nên dùng business/event time đã xác thực.
20. `110/1100=10.00\%`; `155/1450≈10.6897\%`; chênh ≈ **+0,69 điểm phần trăm**. Đây là ratio booking/sessions giả định, không phải hiệu ứng nhân quả.
21. Thiếu counterfactual và kiểm soát mùa vụ, mix, traffic, giá, inventory, các chương trình khác. Tăng **45 booking thực** là so sánh hai ngày, không phải incremental uplift đã nhận diện.
22. **Không.** Hai dashboard có thể đồng thời sai nếu cùng pipeline. Dùng booking ledger với lifecycle độc lập, logs API/payment phù hợp, sessions từ nguồn khác, support/change logs và đối soát IDs.
23. Trước: **80/100=80% trong 1 giờ**, **80% đến 48 giờ**. Sau: **50/100=50% trong 1 giờ**, **80% đến 48 giờ**. KPI nhanh giảm **30 điểm phần trăm**, final conversion không đổi trong ví dụ; thay đổi do trạng thái pending/approval chứ không phải chắc chắn tracking hỏng.
24. **Business lag**: booking chưa được duyệt/confirmed trong thực tế. **Ingestion lag**: đã confirmed, event tồn tại nhưng chưa nhận/chưa ghi warehouse. Hai trạng thái không tương đương.
25. Kiểm event status khác ledger, event phát sai thời gian/timezone, booking test/failed/cancelled, ledger chốt muộn, event ID/booking ID mapping sai, duplicate logic events khác IDs, snapshot/source version chưa đồng bộ. Không gọi lệch +10 là 10 booking thật ngay.
26. Thứ Bảy có seasonality khác thứ Hai; một thứ Bảy baseline không ước lượng được variance; baseline bằng 0 không có tỷ lệ thay đổi xác định. Dùng nhiều chu kỳ, exposure, mốc cùng thứ, kiểm data completeness.
27. **11/11 tracking owner:** kiểm retry/idempotence/SDK, fix dedup, restate raw KPI. **13/11 data pipeline owner:** kiểm batch route/backlog, watermark, SLA ingestion và backfill. **14/11 analytics/business owner:** đối soát ledger/sessions, đánh giá nhu cầu, capacity, kiểm chiến dịch bằng thiết kế phù hợp; **không rollback campaign chỉ vì raw spike** khi chưa có bằng chứng tác hại.
28. Bản tốt nêu **02–15/11**, snapshot **16/11 09:00+07**, tuần chuẩn **655**, raw tuần 2 **802 (+22,44%)**, canonical **710 (+8,40%)**, 92 replay 11/11, 40 late Fri→Sat, booking Sat **155 vs110 (+40,91%)**. Phân biệt metric/data issues với biến động nghiệp vụ, chốt hành động và cảnh báo **chưa đủ bằng chứng nhân quả của campaign**.

## 27. Ghi nhớ

- **Phát hiện bất thường là điểm bắt đầu điều tra, không phải bản án về nguyên nhân**. Luôn xác định KPI, grain, snapshot và baseline trước.
- **Raw receipts**, **logical event IDs** và **booking IDs** là ba đối tượng khác nhau. Retry có thể khiến raw tăng mà booking không đổi.
- **Dedup không đủ nếu vẫn group theo received-day**: 40 event Fri nhận Sat không bị trùng, nhưng cần được gán về event-day để tính KPI booking theo ngày.
- Bộ ví dụ 14 ngày có **11/11 raw 184 nhưng ledger 92**, **13/11 raw 60 nhưng ledger 100**, **14/11 raw 195 nhưng ledger 155**. Đây lần lượt là tracking replay, late ingress và một ngày có **cả event nhận trễ lẫn booking thực tăng**.
- Tổng tuần hai theo raw **802** khác corrected/ledger **710** đúng **92 receipts replay**; 40 event bị dời giữa hai ngày cùng tuần không làm lệch tổng tuần sau khi dữ liệu đã đủ.
- Phân biệt **quy trình dữ liệu** (đến trễ) và **quy trình nghiệp vụ** (chờ duyệt, thay thời điểm confirmed). Đo theo cùng mốc trạng thái/maturation trước khi nói performance giảm.
- Sử dụng **ledger độc lập, các tập ID, release logs, pipeline lags, sessions và phân khúc** để hỗ trợ hoặc bác bỏ giả thuyết. Hai dashboard cùng lấy một bảng không phải hai nguồn độc lập.
- Một **biến động kinh doanh thật** không tự cho biết **điều gì gây ra nó**: 155 vs 110 booking thứ Bảy chứng minh chênh **+45** trong dữ liệu giả định, không chứng minh marketing tạo thêm 45 booking.
- Theo dõi **watermark, completeness, data as-of, metric/version, restatement và owner**. Báo provisional/unresolved khi chưa có đủ chứng cứ.
- Khi đặt detector thực tế, xét **mùa vụ, baseline đủ dài, counts/exposure, sai số và false alerts**, không dùng ngưỡng ±30% minh họa như chuẩn chung.
- Kết luận có giá trị khi dẫn tới hành động **sửa đo lường, sửa pipeline, điều tra quy trình hoặc xác minh nhu cầu kinh doanh** đúng chủ sở hữu và có kiểm tra lại sau khắc phục.





