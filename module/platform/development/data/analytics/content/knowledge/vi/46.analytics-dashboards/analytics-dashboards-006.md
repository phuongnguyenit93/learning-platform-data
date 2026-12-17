# Hiển thị độ mới dữ liệu, định nghĩa và giới hạn diễn giải

Một dashboard hiển thị **1.500 phiên truy cập** ngày 14/12 nhưng chỉ **90 yêu cầu thuê**. Người quản lý nhìn hai con số rồi kết luận “tỷ lệ yêu cầu đã giảm còn 6%” và đề xuất đổi trải nghiệm đặt thuê. Vấn đề là nguồn phiên truy cập đã hoàn tất ngày 14/12, còn **90 yêu cầu chỉ là số đã ghi nhận tạm thời** vì dữ liệu yêu cầu của ngày đó chưa được đối soát đủ. Tỷ lệ 90/1.500 không phải KPI đủ điều kiện để ra quyết định. Nếu dashboard chỉ ghi “Cập nhật lần cuối 08:40”, người xem khó biết điều này.

Một dashboard phân tích đáng tin phải nói rõ đồng thời ba điều:

1. **Dữ liệu mới đến đâu và có đủ để so sánh chưa?** Gồm nguồn, mốc thời gian, watermark, trạng thái hoàn chỉnh, độ trễ, phiên bản sửa số liệu.
2. **Mỗi chỉ số thực sự được định nghĩa như thế nào?** Gồm đơn vị đo, tử số, mẫu số, cửa sổ, đối tượng đủ điều kiện, lọc trùng, timezone, owner và logic nguồn.
3. **Đâu là giới hạn diễn giải và hành động được phép?** Gồm dữ liệu tạm, thiếu mẫu, selection bias, chênh lệch mô tả so với hiệu quả nhân quả, bất định thống kê và giới hạn quan sát.

Bài **“Hiển thị độ mới dữ liệu, định nghĩa và giới hạn diễn giải”** thuộc chương **Dashboard phân tích** của module **DATA_ANALYTICS**. Theo định hướng module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra **khuyến nghị có căn cứ**. Bài tập trung vào việc biến chất lượng dữ liệu, định nghĩa metric và sự thận trọng phân tích thành **thông tin hiển thị ngay tại nơi người xem ra quyết định**, chứ không chôn trong tài liệu kỹ thuật.

> **Nguyên tắc:** “Pipeline vừa chạy” không đồng nghĩa dữ liệu **đã đủ**; “con số nhìn chính xác” không đồng nghĩa metric **được hiểu đúng**; và “biểu đồ có chênh lệch” không tự chứng minh **nguyên nhân**.

*Toàn bộ tên nguồn, thị trường, thời điểm, con số, ngưỡng SLA, vai trò và tình huống dưới đây đều là **giả định để học tập**. Chúng không phải thông số thực tế của một sản phẩm đang vận hành. Các tình huống ghi rõ “độc lập” không được cộng gộp với case xuyên suốt.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích sự khác nhau giữa **dashboard render time, source ingestion time, event-time watermark, latest complete business date, data finality, snapshot as-of** và **source correction/restatement**.
2. Thiết kế các trạng thái **FRESH/ON_SCHEDULE, LATE/STALE, PARTIAL, PENDING, INVALID, UNKNOWN, NOT_ELIGIBLE** dựa trên **hợp đồng dữ liệu** thay vì ngưỡng thời gian tùy ý.
3. Xác định **mốc thời gian dùng chung cuối cùng** cho một KPI cần nhiều nguồn, bao gồm calendar, marketing, requests và bookings.
4. Đặt **data-as-of**, độ mới, phạm vi ảnh hưởng và hành động xử lý vào **vị trí dễ thấy** ở dashboard; phân biệt badge cảnh báo thật với chú thích trang trí.
5. Viết metric contract gồm tên, câu hỏi, đơn vị quan sát, tử số, mẫu số, ngày giờ, loại trừ, grain, logic JOIN, owner, version và giới hạn sử dụng.
6. Phân biệt **session-based request rate** với conversion theo người, booking count theo completion day với conversion theo request cohort.
7. Tính các KPI trên **dữ liệu đã hoàn chỉnh**, không tự điền missing bằng zero hoặc lấy dữ liệu provisional để tạo tỷ lệ có vẻ chính xác.
8. Phân biệt **trung bình tỷ lệ ngày** và **tỷ lệ gộp có trọng số bởi mẫu số**; ghi rõ cách aggregation trong tooltip.
9. Xác định các biểu đồ cần che, làm mờ hoặc dừng ra quyết định khi dữ liệu thiếu, quá hạn, vừa đổi định nghĩa hoặc không cùng kỳ.
10. Tạo **giao diện thông tin theo tầng**: trạng thái toàn trang → trạng thái thẻ KPI → tooltip/metric dictionary → drilldown đến nguồn và ticket.
11. Lập bảng giới hạn diễn giải cho **mẫu nhỏ, không đại diện, seasonality, confounding, missingness, quyền dữ liệu và hiệu ứng do can thiệp**.
12. Viết SQL PostgreSQL tự chứa để tính eligible windows, freshness statuses và chỉ số hợp lệ.
13. Dùng Python pandas và R base tái dựng các phép tính, kiểm tra deadline, nguồn bị thiếu, mẫu số và logic chặn KPI.
14. Thiết kế một runbook về owner, mức độ ưu tiên, rollback, cảnh báo chất lượng và thông báo khi dữ liệu được backfill.
15. Làm bài tập độc lập và tự đối chiếu các phép tính as-of, trạng thái và giới hạn của từng loại dashboard card.

## 1. Dashboard là giao diện ra quyết định, không chỉ là tập biểu đồ

Một biểu đồ có thể đúng về kỹ thuật nhưng gây hiểu lầm về vận hành. Ví dụ:

- **1.500 sessions** là số đã chốt ngày 14/12.
- **90 requests** là số đang nạp dở, chưa có nghĩa là “chỉ có 90 requests”.
- **104 bookings** là số completion-date ngày 12/12 đã chốt, không phải số bookings được tạo ra từ requests ngày 12/12.
- Một KPI tăng **5%** có thể do thay đổi thành phần thị trường, không phải sản phẩm tốt hơn.
- Một số liệu 0 có thể là **zero đã xác minh** hoặc **chưa nhận partition nào**.

Vì vậy, dashboard phải hỗ trợ **câu hỏi quyết định**, không chỉ liệt kê dữ liệu. Trước khi vẽ, hỏi:

| Câu hỏi người dùng | Điều cần hiển thị | Vì sao |
| --- | --- | --- |
| Hôm qua thị trường có hoạt động bình thường không? | Sessions đã hoàn chỉnh; requests hoàn chỉnh? | Cần tách traffic với độ đầy đủ nguồn |
| Tỷ lệ tạo yêu cầu có giảm không? | Tử số, mẫu số **cùng kỳ đủ dữ liệu** | Tránh chia số provisional |
| Bao nhiêu booking đã hoàn tất? | Completion-date count và finality cutoff | Không đánh đồng với request cohort conversion |
| Có nên rollback một thay đổi UX? | Bằng chứng, experiment context và guardrails | Chênh KPI chưa chứng minh nguyên nhân |
| Báo cáo này có thể gửi lãnh đạo chưa? | Data-quality status, version, as-of, uncertainty | Kiểm soát độ tin cậy |
| Ai chịu trách nhiệm nếu số chậm? | Source owner, SLA, incident link, ETA nếu có căn cứ | Không tạo dashboard “mù trách nhiệm” |

### 1.1. Ba tầng niềm tin

- **Tầng số liệu:** Giá trị, ngày, đơn vị và filter.
- **Tầng chất lượng:** Dữ liệu có sẵn từ đâu, hoàn chỉnh đến khi nào, có bị sửa lại hay không.
- **Tầng ý nghĩa:** Metric trả lời được câu hỏi nào, những suy luận nào chưa đủ căn cứ.

Mất một tầng là có thể ra quyết định sai. Dashboard không có quyền tuyên bố “chuyển đổi giảm vì giá” khi chỉ đo được requests/sessions giảm trong hai ngày.

### 1.2. “Latest” có nhiều nghĩa

Khi giao diện ghi “mới nhất”, người xem có thể hiểu:
- Lần browser refresh gần nhất.
- Thời gian dashboard query xong.
- Lần job ETL chạy thành công.
- Lần một record mới được ingest.
- Mốc event-time cuối cùng xuất hiện.
- Ngày kinh doanh cuối cùng **đầy đủ và được phép so sánh**.
- Ngày có outcome đủ maturity theo business definition.

**Không có một timestamp đơn lẻ thay thế được tất cả ý nghĩa đó.** Một thiết kế tốt hiển thị mốc phù hợp với quyết định đang xét và cho phép mở chi tiết các mốc còn lại.

## 2. Những khái niệm thời gian phải phân biệt

### 2.1. Event time và processing/ingestion time

**Event time** là thời điểm sự kiện kinh doanh xảy ra, ví dụ người dùng tạo request lúc 22:10. **Ingestion time** là lúc collector/warehouse nhận record. Nếu sự kiện đến muộn hoặc retry, hai thời điểm có thể cách nhau hàng giờ/ngày.

Một pipeline có record ingest lúc 08:40 sáng nay **không chứng minh** các request của hôm qua đã nhận đủ. Có thể record chỉ là backfill của ba ngày trước.

### 2.2. Watermark và latest complete period

Một **event-time watermark** diễn tả mức tiến của stream/cutoff theo hợp đồng xử lý. Tùy engine, watermark có thể gắn với **giả định allowed lateness** và **không tuyệt đối bảo đảm không có late events**. Dashboard cần tách:
- `event_time_watermark`: Mốc event-time đến đâu theo pipeline.
- `latest_complete_business_date`: Ngày cuối cùng đã **vượt tất cả kiểm tra completeness/finality** và được chấp nhận trong metric contract.
- `late_event_policy`: Số đến muộn được xử lý, backfill hoặc đóng sổ như thế nào.

Không hiển thị “dữ liệu đầy đủ tới 14/12” chỉ vì watermark đã vượt 14/12 nếu reconciliation với ledger/partition manifest vẫn thiếu.

### 2.3. Finality/maturity là điều kiện nghiệp vụ

Một booking có thể tạo ngày 12/12 nhưng hoàn tất hoặc bị hủy ngày sau. Nếu KPI yêu cầu **ít nhất 48 giờ sau cuối ngày để outcome chốt**, ta phải đợi đủ maturity. Đây là **đặc tính định nghĩa metric**, không phải lỗi ETL mặc định.

Tương tự:
- Refund rate cần cửa sổ quan sát đủ dài.
- Retention D+7 cần bảy ngày sau cohort origin.
- A/B outcomes cần chờ conversion window.
- Revenue có thể được restate sau thanh toán/đối soát.

**Dữ liệu “cũ có chủ đích” có thể hoàn toàn ON_SCHEDULE** nếu SLA/finality quy định như vậy.

### 2.4. Snapshot as-of và version

`dashboard_as_of` trả lời: “Ảnh chụp số liệu hiện tại được tạo từ nguồn/với rule nào?” Nếu một báo cáo xuất lúc 09:00 ngày 15/12 nhưng số liệu chỉnh sửa lúc 14:00, phải biết:
- Report snapshot lúc 09:00 hay 14:00?
- Source extract cutoff lúc nào?
- Metric definition version nào?
- Có điều chỉnh historical numbers không?
- Có đang xem **bản xuất đã phát hành** hay bản live?

Không được so chênh lệch hai lần export mà không ghi as-of và version, rồi gọi đó là “doanh thu tăng”.

### 2.5. Độ trễ khác với trạng thái lỗi

Ta có thể đo:

\[
IngestionAge = t_{\mathrm{asof}}-t_{\mathrm{last\ ingestion}}.
\]

Nhưng **IngestionAge nhỏ không đồng nghĩa số liệu đủ**. Dashboard cần thêm:

\[
CompletenessLag =
t_{\mathrm{asof}}-
t_{\mathrm{end\ of\ latest\ complete\ period}}.
\]

Chỉ số này phụ thuộc lịch daily/hourly và finality window; không thể dùng cùng ngưỡng “30 phút” cho mọi nguồn daily, hourly và cohort.

## 3. Tình huống xuyên suốt: dashboard thị trường cho thuê

*Case hoàn toàn giả định. Mọi timestamp dùng múi giờ **Asia/Ho_Chi_Minh (UTC+07:00)**, trừ khi ghi rõ là UTC. Dashboard được phát hành **15/12/2026 lúc 09:00 +07**, không phải thời gian hiện tại của người đọc.*

### 3.1. Cấu hình nguồn tại thời điểm phát hành

| Nguồn | Lần ingestion mới nhất | Ngày đã complete tới | Hợp đồng kỳ vọng | Trạng thái lúc 15/12 09:00 |
| --- | --- | --- | --- | --- |
| **Sessions** | **15/12 08:55** | **14/12** | Ngày D complete trước **D+1 lúc 03:00** | **ON_SCHEDULE** |
| **Qualified requests** | **15/12 08:40** | **13/12** | Ngày D complete trước **D+1 lúc 06:00** | **LATE / STALE** |
| **Completed bookings** | **15/12 08:50** | **12/12** | Ngày D complete khi đủ **48 giờ sau cuối ngày D**, kèm source QA | **ON_SCHEDULE / MATURITY** |

Vào 09:00 ngày 15/12:
- Sessions **đáng lẽ đã complete ngày 14/12**, và thật sự đã complete.
- Requests **đáng lẽ đã complete ngày 14/12** trước 06:00, nhưng mới complete tới 13/12 → **đã quá deadline 3 giờ**. Timestamp ingestion 08:40 vẫn mới nhưng **không làm biến mất việc thiếu ngày 14/12**.
- Bookings **dự kiến mới complete tới ngày 12/12**, vì cuối ngày 13/12 + 48 giờ phải đến **23:59 ngày 15/12** mới đủ; trạng thái qua ngày 12/12 là **đúng kế hoạch**, không phải lỗi stale.

*Lưu ý về tính tròn giờ:* Có thể sử dụng mốc [ngày D 00:00, D+1 00:00) và deadline cho booking là đúng 00:00 ngày D+3 thay vì 23:59. Hai cách biểu đạt cùng tinh thần “48 giờ sau cuối ngày” nếu đóng/mở thống nhất. Bài dùng **00:00 ngày D+3** làm mốc kỹ thuật, tức booking ngày 13/12 được chốt dự kiến **00:00 ngày 16/12**.

### 3.2. Dữ liệu bảy ngày để dựng dashboard

| Ngày địa phương | Sessions | Qualified requests | Completed bookings **theo ngày completion** | Chất lượng requests | Chất lượng bookings |
| --- | ---: | ---: | ---: | --- | --- |
| **08/12** | **1.000** | **100** | **80** | COMPLETE | FINAL |
| **09/12** | **1.100** | **110** | **88** | COMPLETE | FINAL |
| **10/12** | **1.200** | **120** | **96** | COMPLETE | FINAL |
| **11/12** | **1.000** | **90** | **72** | COMPLETE | FINAL |
| **12/12** | **1.300** | **130** | **104** | COMPLETE | FINAL |
| **13/12** | **1.400** | **112** | **Chưa chốt** | COMPLETE | PENDING_MATURITY |
| **14/12** | **1.500** | **90 đang nạp** | **Chưa chốt** | **PARTIAL / LATE** | PENDING_MATURITY |

**Những điều phải nói rõ với người xem:**

- `sessions` là số phiên đã dedup/QA cho ngày kinh doanh địa phương và **đã đầy đủ cả bảy ngày**.
- `qualified_requests` là số **yêu cầu thuê canonical đủ điều kiện** theo ngày tạo yêu cầu. Giá trị **90 ngày 14/12 chỉ provisional**, không dùng làm finalized request metric.
- `completed_bookings` được đếm theo **ngày booking hoàn tất**, không cùng cohort với requests của ngày đó. Chỉ các ngày 08–12/12 đã chốt; ngày 13–14/12 là **chưa có số cuối cùng**, không phải 0.
- `dashboard_as_of` = **15/12/2026 09:00 +07**; phiên bản nguồn và định nghĩa được giả định là `metric_contract_v2`.
- Tất cả ngày trong case là **ngày market hoạt động và đủ điều kiện**. Production phải lấy calendar từ nguồn đáng tin, không đoán đủ điều kiện chỉ từ việc có event.
- Nhãn COMPLETE/FINAL ở đây là **dữ kiện giả định đã được nguồn QA xác nhận**; trong thực tế cần partition manifests, reconciliation và data owner sign-off.

### 3.3. Trạng thái số liệu vào dashboard

- **Ngày 14/12:** Có thể trình bày số phiên 1.500 như một KPI riêng, nhưng **không** trình bày requests/session cuối cùng vì requests chưa đủ.
- **Ngày 13/12:** Sessions 1.400 và requests 112 đã complete, nên có thể tính request rate ngày này.
- **Ngày 12/12:** Sessions, requests và booking count đều final theo từng nguồn. Nhưng **booking count theo completion date** vẫn không phải tử số hợp lệ để chia cho requests tạo cùng ngày.

## 4. Phép tính mẫu: chỉ dùng ngày đã đủ nguồn

### 4.1. Tỷ lệ yêu cầu trên phiên ở ngày mới nhất đủ điều kiện

Định nghĩa `request_rate`:

\[
RequestRate_{d}
=
\frac{\#QualifiedRequests\ created\ on\ d}
{\#EligibleSessions\ on\ d}.
\]

Dùng nguồn cùng ngày **13/12** đã hoàn chỉnh:

\[
RequestRate_{13/12}
=
\frac{112}{1400}
=\boxed{8\%}.
\]

Ngày 12/12:

\[
RequestRate_{12/12}
=
\frac{130}{1300}
=\boxed{10\%}.
\]

Chênh **mô tả giữa hai ngày**:

\[
8\%-10\%=\boxed{-2\text{ điểm phần trăm}}.
\]

Chênh tương đối so với ngày 12/12:

\[
\frac{8\%-10\%}{10\%}
=\boxed{-20\%}.
\]

**Cách diễn giải đúng:** Trên hai ngày đã complete của một thị trường giả định, requests/eligible sessions từ 10% xuống 8%. Đây chưa phải kết luận *vì sao* giảm, cũng không phải hiệu ứng của một thay đổi sản phẩm. Hai ngày riêng lẻ có thể chịu mùa vụ, traffic mix, inventory, noise và sự phụ thuộc giữa các sessions.

### 4.2. Tỷ lệ ngày 14/12 trông có vẻ là 6% — nhưng không hợp lệ

Nếu lấy 90 provisional requests chia cho 1.500 sessions:

\[
\frac{90}{1500}=6\%.
\]

Con số 6% **có thể tính bằng số học nhưng không phải KPI hoàn chỉnh**. Dashboard phải ghi:

**“14/12: request rate = Chưa có số liệu cuối cùng — requests còn PARTIAL; không đưa vào so sánh.”**

Không nên hiển thị 6% trên đường xu hướng như một điểm dữ liệu bình thường. Nếu thực sự cần quan sát provisional cho vận hành, phải có **đường/dải provisional tách biệt**, watermark và giới hạn sử dụng, không trộn với KPI finalized.

### 4.3. Tỷ lệ gộp có trọng số trên 08–13/12

Số sessions đã complete qua sáu ngày:

\[
1000+1100+1200+1000+1300+1400
=\boxed{7000}.
\]

Số requests đã complete:

\[
100+110+120+90+130+112
=\boxed{662}.
\]

\[
RequestRate_{\mathrm{pooled,\ 08-13}}
=
\frac{662}{7000}
\approx\boxed{9,46\%}.
\]

Đây là tỷ lệ có **mẫu số gộp** (ratio of sums). Khác trung bình không trọng số của sáu tỷ lệ ngày:

\[
\frac{10\%+10\%+10\%+9\%+10\%+8\%}{6}
=\boxed{9,50\%}.
\]

Vì mỗi ngày có số sessions khác nhau, hai cách không đồng nhất. Tooltip phải ghi **“Tổng qualified requests / tổng eligible sessions, các ngày đủ nguồn”**, không ghi chung chung “trung bình chuyển đổi”.

### 4.4. Booking hoàn tất 08–12/12

Theo ngày completion, tổng booking đã chốt:

\[
80+88+96+72+104=\boxed{440}.
\]

Đây là **440 completed bookings trong năm ngày theo ngày hoàn tất**, không tự là 440 conversions của 550 requests tạo trong cùng năm ngày. Cách tính \(440/550=80\%\) **không đo đúng request-to-booking conversion** nếu không nối canonical request cohort và cửa sổ maturation. Một booking có thể đến từ request tạo những ngày trước; một request tạo ngày 12 có thể hoàn tất ngày sau.

### 4.5. Điểm mới nhất chung cho nhiều KPI

| KPI | Nguồn cần | Mốc cuối cùng đủ điều kiện | Có thể hiển thị gì? |
| --- | --- | --- | --- |
| Sessions theo ngày | Sessions | **14/12** | 1.500 final ở 14/12 |
| Qualified requests theo ngày | Requests | **13/12** | 112 final ở 13/12; 90 của 14/12 provisional |
| Request rate theo ngày | Sessions + Requests | **13/12** | 8% ở 13/12 |
| Completed bookings theo completion date | Booking ledger | **12/12** | 104 ở 12/12; không có final 13–14/12 |
| Request-cohort booking conversion | Request + booking association + maturity | **Không thể suy từ bảng ngày completion này** | Cần cohort-level contract và JOIN |

**Quy tắc thực dụng:** KPI nhiều nguồn chỉ được coi complete đến **mốc cuối cùng mà *tất cả* nguồn liên quan và toàn bộ điều kiện metric đều complete**. Đừng lấy max timestamp nguồn nào mới nhất rồi áp cho tất cả KPI.

## 5. Sáu đồng hồ và sáu nhãn trạng thái khác nhau

Một dashboard thông minh không gộp mọi trường hợp “chưa có số” thành cùng màu đỏ.

### 5.1. Sáu loại mốc cần lưu

1. `dashboard_rendered_at`: Trang/biểu đồ hiển thị lúc nào.
2. `query_finished_at`: Lần truy vấn hoặc cache snapshot hoàn tất.
3. `last_ingested_at`: Source gần nhất nhận record vào hệ thống lúc nào.
4. `event_time_watermark`: Đầu tiến độ event-time theo hệ xử lý.
5. `latest_complete_business_date`: Ngày cuối đã qua QA/finality contract.
6. `source_as_of` / `snapshot_version`: Phiên bản snapshot đã dùng để tính và có thể tái hiện.

Ngoài ra có `metric_definition_version`, `report_published_at` và `data_maturity_cutoff`; không nên loại bỏ chúng khi quyết định nhạy cảm với source restatements.

### 5.2. Nhãn trạng thái không nên chồng ý nghĩa

| Status | Nghĩa | Hành động UI |
| --- | --- | --- |
| **ON_SCHEDULE** | Hoàn chỉnh đúng hạn theo SLA/finality | Hiển thị KPI final, as-of và nguồn |
| **LATE / STALE** | Đã qua deadline phải complete nhưng vẫn thiếu | Cảnh báo nổi bật, vô hiệu hóa KPI bị ảnh hưởng |
| **PARTIAL** | Có một phần số nhưng chưa qua completeness QA | Dùng nhãn tạm, không trộn vào final comparison |
| **PENDING_MATURITY** | Chưa đến thời điểm được phép chốt outcome | Ghi ngày dự kiến mature; không xem là lỗi |
| **INVALID / DQ_INCIDENT** | Có sai lệch schema, source hoặc reconciliation | Chặn KPI, gắn incident/owner |
| **UNKNOWN** | Thiếu bằng chứng kiểm tra hoặc metadata | Không mặc định “xanh”; báo chưa xác minh |
| **NOT_ELIGIBLE** | Ngày/nhóm không thuộc phạm vi KPI | Hiển thị N/A, không tính là 0 |
| **RESTATED** | Một kỳ đã chốt bị sửa/version mới | Ghi chú phạm vi sửa, có thể đối soát bản cũ |

Trạng thái **ON_SCHEDULE** không đồng nghĩa “toàn bộ tương lai đã biết”. Booking ngày 13/12 PENDING_MATURITY là bình thường tại as-of 15/12 09:00. Ngược lại, requests ngày 14/12 thiếu dù deadline 06:00 đã qua là **LATE**, không được gọi PENDING để che sự cố.


## 6. Tính deadline, trạng thái và mức trễ theo hợp đồng nguồn

Không có công thức “mới trong vòng 30 phút” phù hợp cho mọi bảng. Trước hết phải định nghĩa **cadence + finality + deadline + completeness evidence**.

### 6.1. Deadline dự kiến theo mỗi nguồn

Trong case giả định:

- **Sessions:** Ngày D phải complete **không muộn hơn 03:00 ngày D+1**.
- **Requests:** Ngày D phải complete **không muộn hơn 06:00 ngày D+1**.
- **Completed bookings:** Ngày D chỉ có thể final **từ 00:00 ngày D+3**, tức 48 giờ sau ranh giới kết thúc ngày D (00:00 ngày D+1); còn cần qua reconciliation.

Tại 15/12 09:00:
- Sessions ngày 14/12 được complete đúng hạn → **ON_SCHEDULE**.
- Requests ngày 14/12 đáng lẽ complete từ 06:00 mà vẫn PARTIAL → **LATE**, quá hạn **3 giờ**.
- Bookings ngày 13/12 chờ đến 00:00 ngày 16/12 → **PENDING_MATURITY**, không có SLA violation.

### 6.2. Tính business day theo timezone, không trừ 24 giờ một cách mơ hồ

Một ngày kinh doanh cần xác định:
- Múi giờ (ở đây `Asia/Ho_Chi_Minh`).
- Start inclusive, end exclusive: \([D\ 00{:}00,\ (D+1)\ 00{:}00)\).
- Quy tắc ngày đóng cửa/holiday hoặc market launch.
- Nguồn có late arrivals hoặc timezone conversions.
- Deadline có tính ngày nghỉ hay chỉ business days.

Nếu doanh nghiệp mở thị trường ở vùng có daylight-saving time, một local day có thể **23 hoặc 25 giờ**; dùng ngày lịch địa phương theo timezone database, không nhân bừa \(24\times3600\) để suy finality. Việt Nam trong case không có thay đổi DST nhưng cách thiết kế phải hỗ trợ đa thị trường.

### 6.3. Deadline đã qua không có nghĩa một bản ghi thiếu là zero

Nếu 14/12 requests chưa đủ mà source chưa bàn giao, có hai câu hỏi khác:
1. **Hiện đang có bao nhiêu requests được ingest?** → 90 **provisional**.
2. **Ngày 14/12 có bao nhiêu requests đủ điều kiện đã chốt?** → **UNKNOWN/PARTIAL**, không phải 90 hay 0.

Khi đến deadline 06:00, trạng thái vận hành chuyển sang **LATE**; dữ liệu business vẫn **không complete**. Trễ SLA không biến provisional thành final.

### 6.4. Mức chênh lệch so với SLA khác age của latest ingestion

Vào 09:00 ngày 15/12:
- Request ingestion 08:40 → age **20 phút**.
- Request completeness đã quá deadline ngày 14/12 từ 06:00 → overdue **180 phút**.

Nếu dashboard chỉ chọn màu từ `now-last_ingested_at`, nó sẽ hiện màu xanh **sai**. Cần ít nhất một **quality/finality status** riêng bên cạnh tuổi dữ liệu.

### 6.5. Phân biệt delay có thể chấp nhận và incident cần xử lý

Đề xuất rule minh họa:

~~~text
FUNCTION status(source, target_business_day, dashboard_as_of):
    if target day outside source eligibility:
        return NOT_ELIGIBLE
    if source schema/data-quality validation fails:
        return INVALID
    if metadata/health missing:
        return UNKNOWN
    if finality deadline for target day is in the future:
        return PENDING_MATURITY
    if verified completeness for target day is true:
        return ON_SCHEDULE
    if dashboard_as_of > deadline and completeness not verified:
        return LATE
    return PARTIAL / WAITING_WITHIN_SLA
~~~

**Thứ tự rule phải được kiểm tra trong từng hệ thống**: Nếu một ngày đã xác minh complete nhưng được backfill sửa sai schema, **INVALID** có thể ghi đè ON_SCHEDULE. Nếu ngày future chưa đủ maturity nhưng nguồn có DQ incident, cần hiển thị cả **maturity** và **quality** thay vì ép mọi chiều thành một status không đủ nghĩa.

### 6.6. Hai chiều trạng thái dễ audit hơn một màu duy nhất

Một record nên có:

\[
Status=(CompletenessState,\ TimelinessState,\ QualityState).
\]

Ví dụ 14/12 requests:
- Completeness: `PARTIAL`.
- Timeliness: `LATE_180_MIN`.
- Quality: `NOT_VERIFIED`.

Bookings ngày 13/12:
- Completeness: `PENDING`.
- Timeliness: `NOT_DUE`.
- Quality: `NO_KNOWN_INCIDENT`.

Hai trường hợp cùng **không có final KPI**, nhưng hành động khác hẳn. Giao diện có thể gộp chúng thành một mô tả dễ đọc, còn metadata vẫn giữ ba chiều cho hệ thống cảnh báo.

## 7. KPI dùng nhiều nguồn: tính freshness theo lineage, không lấy timestamp lớn nhất

Một thẻ KPI thường dựa trên nhiều bảng:
- Request rate cần sessions và qualified requests.
- Paid conversion cần assigned users, booking/payment ledger, eligibility và cohort maturity.
- Marketing ROI cần spend, attribution/booking và margin.
- Retention cần signup cohort, active events, finality D+7/D+30.
- Refund rate cần booking cohort và cửa sổ refund.

### 7.1. Biến tập nguồn thành điều kiện logic

Gọi \(S(k)\) là tập **nguồn bắt buộc** cho KPI \(k\). Mốc cuối cùng được công nhận hoàn chỉnh:

\[
T_{\mathrm{complete}}(k)
=
\min_{s\in S(k)}
T_{\mathrm{complete}}(s),
\]

**chỉ khi** các nguồn cùng lịch ngày/grain và mọi điều kiện eligibility, maturity, logic transformation đều hợp lệ. Với ngày cuối cùng mỗi nguồn khác nhau, công thức min này là quy tắc khởi đầu, **không đủ** nếu các nguồn có lỗ hổng ở giữa kỳ hoặc cohort lag khác nhau. Production phải check completeness **theo từng kỳ và từng segment**, không chỉ một con số latest date.

Trong case:
- \(T_{\mathrm{complete}}(Sessions)=14/12\).
- \(T_{\mathrm{complete}}(Requests)=13/12\).
- \(T_{\mathrm{complete}}(Bookings)=12/12\).

Với `RequestRate`:

\[
T_{\mathrm{complete}}(RequestRate)
=\min(14/12,13/12)
=\boxed{13/12}.
\]

Với `SessionsOnly`: 14/12.

Với một KPI thực sự cần cả ba nguồn cùng daily grain, mốc giao nhau tối đa là **12/12**, nhưng vẫn phải kiểm tra xem metric có được định nghĩa hợp lệ khi gộp các ngày khác nhau của luồng request→booking hay không.

### 7.2. “Min completeness” không thay cohort semantics

Một KPI `bookings/requests` có thể yêu cầu:
- Request IDs được tạo trong cùng cohort origin.
- Outcome booking status được chốt sau một window.
- Dedup canonical booking và treatment of cancels/refunds.
- Không dùng booking hoàn tất theo **completion date** làm tử số cho requests mới tạo cùng ngày.

Dù source bookings đã complete đến 12/12, không được tính request-cohort conversion của 12/12 nếu cohort đó chưa đủ outcome window theo contract. Metric freshness phải dựa trên **maturity của target**, không chỉ physical table freshness.

### 7.3. Filter thay đổi thì freshness có thể thay đổi

Một nguồn có thể complete toàn quốc nhưng thiếu riêng thị trường B hoặc kênh organic. Ví dụ:
- All-market requests snapshot tới 13/12.
- Market A requests tới 14/12.
- Market B requests chỉ tới 12/12 do shard lỗi.

Nếu dashboard cho filter market, **nhãn “cập nhật tới 14/12” ở góc toàn trang không đủ**. Phải tính trạng thái theo **active filter/slice**, hoặc ghi rõ all-market status không bảo đảm cho từng nhóm.

Trong production, metadata nguồn nên có ít nhất:
- `source_name`, `business_date`, `market_id`/eligible partition keys.
- `expected_partition` và `received_partition`.
- `complete_flag` theo vùng.
- `reconciliation_passed`.
- `last_ingested_at`, `source_as_of`.
- `known_late_corrections`/finalization version.

### 7.4. Các nguồn optional và required phải tách

Một KPI request rate có thể không cần `campaign_spend`; nếu spend bị trễ không nên làm tắt toàn dashboard. Ngược lại, chỉ số ROI **bắt buộc** có spend nên phải cảnh báo.

Thiết kế một **dependency map**:

| Metric | Required sources | Optional context | Block nếu thiếu gì? |
| --- | --- | --- | --- |
| Sessions | Sessions ledger | Campaign calendar | Sessions source |
| Qualified request count | Request ledger | Device mix | Request source |
| Request rate | Sessions + request ledger | Marketing channel | Một trong hai nguồn bắt buộc |
| Completed booking count | Booking ledger + finality | Listing supply | Booking source/finality |
| ROAS | Marketing spend + attributable revenue | Campaign labels | Spend hoặc revenue attribution |
| Booking-cohort conversion | Requests + linked booking outcomes + cohort maturity | Support context | Một trong các nguồn/lineage/maturity |

Đây là **hợp đồng dữ liệu cho card**, không phải chỉ mô tả bảng SQL.

## 8. Metric dictionary: định nghĩa nên mở được ngay trong dashboard

Một dashboard hiển thị “conversion 8%” mà không có metric definition là không đủ điều kiện để tái sử dụng trong nhiều cuộc họp. Metric dictionary cần truy cập từ nhãn card, tooltip hoặc panel chi tiết.

### 8.1. Metric contract mẫu: Qualified Request Rate

| Thành phần | Hợp đồng trong ví dụ |
| --- | --- |
| **metric_id** | `qualified_requests_per_eligible_session_v2` |
| **Tên hiển thị** | Qualified requests / eligible sessions |
| **Câu hỏi** | Trong một ngày đủ nguồn, trung bình có bao nhiêu yêu cầu đủ điều kiện trên mỗi phiên hợp lệ? |
| **Đơn vị** | Requests per session, thường hiển thị % vì tỷ lệ này dưới 1 trong dữ liệu minh họa |
| **Grain** | Market × local business date |
| **Tử số** | Count **canonical unique qualified request IDs** tạo trong ngày, sau rule loại test/bot/duplicate |
| **Mẫu số** | Count **eligible canonical sessions** trong cùng market/ngày, sau filter theo contract |
| **Cửa sổ** | Ngày địa phương \([00{:}00,D+1\ 00{:}00)\) theo market timezone |
| **Eligibility** | Market open/đủ tracking, session đủ điều kiện; không đoán từ raw row absence |
| **Cần nguồn** | Sessions và requests sources cùng complete status |
| **Khi mẫu số bằng 0** | `NOT_APPLICABLE`, không chia 0/0; không tự gán rate bằng 0 |
| **Aggregation** | Ratio of sums khi gộp nhiều ngày/market |
| **Loại trừ** | Test, bots, retry duplicates, không đủ consent/scope theo policy |
| **Freshness** | Latest date cả hai nguồn qua QA/finality; ở case là **13/12** |
| **Owner** | Product Analytics phụ trách logic; Data Engineering phụ trách pipeline |
| **Phiên bản** | `metric_contract_v2` |
| **Giới hạn** | Không phải unique-user conversion probability; một session có thể sinh nhiều requests |
| **Kết luận không được đưa** | “8% khách hàng đặt thuê” hoặc “giảm do giá” |

Một tooltip ngắn có thể ghi:

> **Qualified requests per eligible session (v2)** = Số yêu cầu hợp lệ đã lọc trùng / số phiên hợp lệ, cùng ngày & thị trường; gộp bằng ratio of sums. **Hoàn chỉnh tới 13/12/2026**; ngày 14/12 chưa đủ dữ liệu request. Không phải tỷ lệ khách hoàn tất booking.

### 8.2. Tránh đặt tên “conversion rate” cho mọi tỷ số

Có ít nhất ba KPI khác nhau:
1. **Requests/session:** Events per session; có thể vượt 100% nếu một session tạo nhiều requests.
2. **Requesting users/eligible users:** Tỷ lệ người dùng tạo ít nhất một request; ở [0,1] nếu cohort được chốt hợp lệ.
3. **Completed bookings/request cohort:** Tỷ lệ canonical requests dẫn tới completed bookings trong observation window, cần linkage và maturity.

Nếu dashboard đặt cả ba tên “conversion”, người xem dễ so sai sản phẩm/kênh hoặc lấy sai KPI làm guardrail. Tên phải thể hiện **đơn vị kết quả, denominator và chiều thời gian**.

### 8.3. Định nghĩa không chỉ nằm ở tài liệu ngoài

Một liên kết đến wiki hữu ích nhưng không đủ. Dashboard nên hiển thị tại chỗ:
- Tên và đơn vị.
- Nút/mục **“Định nghĩa”** để mở tử số–mẫu số.
- Ngày complete và as-of.
- Caveat một dòng quan trọng nhất.
- Link “Xem nguồn và chi tiết” nếu người dùng có quyền.

Người xem trong cuộc họp phải hiểu metric mà không cần rời trang để tìm hàng chục bảng.

### 8.4. Versioning khi định nghĩa đổi

Giả sử ngày 01/12 đội dữ liệu đổi cách lọc bots:
- `v1` tính mọi session không test.
- `v2` loại thêm sessions nghi bots.
- Requests numerator không đổi.

Tỷ lệ v2 có thể tăng do mẫu số giảm, **không phải do funnel tốt hơn**. Cần:
- Thông báo định nghĩa đổi, hiệu lực từ ngày nào.
- Hoặc backfill cả chuỗi theo v2, hoặc hiển thị đường ngắt/annotation rõ.
- Không vẽ một đường liên tục qua version khác mà không nói.
- Có khả năng đối chiếu before/after restatement.
- Lưu version vào từng export và alert.

Nếu metric contract thay đổi đáng kể, tránh dùng baseline của v1 để chấm anomaly/drift v2 mà không recalibrate.

## 9. Giao diện hiển thị trạng thái: thông tin cần thấy trong ba giây

Người ra quyết định hiếm khi mở tooltip trước khi nhìn KPI. Thông tin quan trọng nhất phải hiển thị gần con số.

### 9.1. Một wireframe bằng văn bản

~~~text
DASHBOARD — Nhu cầu và hiệu quả tạo yêu cầu
Market: Tất cả   |   Date TZ: Asia/Ho_Chi_Minh
Snapshot: 15/12/2026 09:00 (+07)    Metric version: v2

DATA READINESS
Requests:   LATE — ngày 14/12 chưa hoàn chỉnh; quá hạn 3h
Sessions:   ON SCHEDULE — hoàn chỉnh tới 14/12
Bookings:   ON SCHEDULE — hoàn chỉnh tới 12/12
AFFECTED: Request rate / request trend on 14/12
Owner: Data Engineering    Incident: link if available

┌────────────────────────┐ ┌────────────────────────┐
│ Sessions 14/12         │ │ Request rate 13/12     │
│ 1,500                  │ │ 8.00%                  │
│ FINAL through 14/12    │ │ FINAL through 13/12    │
│ Definition: sessions v2│ │ 112 / 1,400            │
└────────────────────────┘ └────────────────────────┘

┌────────────────────────┐ ┌────────────────────────┐
│ Requests 14/12         │ │ Bookings by completion │
│ PENDING FINALIZATION   │ │ 104 on 12/12           │
│ 90 provisional         │ │ FINAL through 12/12    │
│ LATE — DO NOT COMPARE  │ │ Not request conversion │
└────────────────────────┘ └────────────────────────┘

REQUEST RATE TREND
08  10% final
09  10% final
10  10% final
11   9% final
12  10% final
13   8% final
14  N/A (requests partial; cannot calculate final rate)

[Open metric definition] [View source quality]
[Report export with status/version] [Owner/runbook]
~~~

*Wireframe chỉ mô tả nội dung và cách phân cấp; các đường viền/nhãn chỉ là minh họa Markdown, không phải ứng dụng tương tác thật.*

### 9.2. Không dùng màu làm tín hiệu duy nhất

- Màu cảnh báo có thể giúp nhận biết trạng thái, nhưng kèm **text label**.
- Dùng icon/shape/pattern và caption cho người có khó khăn phân biệt màu.
- Không dựa vào một chấm xanh nhỏ để chứng nhận all sources complete.
- Dùng thứ tự ưu tiên: *critical data incomplete* đứng trên *biến động KPI thông thường*.
- Tránh màu đỏ trang trí cho KPI giảm nếu metric có chiều “giảm là tốt” như error rate.

### 9.3. Khác nhau giữa “giá trị bị che” và “không có giá trị”

Một card blocked có thể hiển thị:
- “**Chưa có giá trị cuối cùng**”.
- “Nguồn requests 14/12 còn PARTIAL”.
- “Lần cuối cùng đủ nguồn: 13/12”.
- “Người phụ trách và link incident”.
- Nếu có, “Dữ liệu tạm: 90 requests”, chỉ trong panel riêng, có caveat mạnh.

Không đặt giá trị provisional cùng kích thước/độ nổi bật như KPI final để người xem dễ vô thức sao chép và so sánh.

### 9.4. Data-as-of phải nằm trong export

Chụp ảnh dashboard và tải CSV/PDF thường làm mất tooltip. Mỗi export quan trọng nên kèm:
- `generated_at`, `source_as_of`, `latest_complete_date`.
- `metric_definition_version`.
- Danh sách filters: market, channel, period.
- Status các nguồn ảnh hưởng.
- Ghi chú nếu có provisional data.
- Statement về giới hạn diễn giải và người chịu trách nhiệm.

Nếu số đã được restate sau khi export, cần biết bản nào được dùng để ra quyết định lúc trước.

## 10. Data caveats phải nằm cạnh điểm rủi ro nhất

Một trang đầy chú thích dài sẽ không được đọc. Nhưng ẩn hết cảnh báo ở footer khiến người xem bỏ sót điều quan trọng. Nên dùng **caveat theo cấp độ**:

| Cấp | Ví dụ | Vị trí |
| --- | --- | --- |
| **Blocker** | “Requests 14/12 chưa complete; request rate ngày này không có giá trị final” | Ngay card, biểu đồ và đầu trang |
| **Warning** | “KPI so hai ngày, chưa điều chỉnh seasonality” | Dưới chênh KPI/tooltip nổi bật |
| **Metric definition** | “Requests per session, không phải user conversion” | Nhãn và popover định nghĩa |
| **Context** | “Có chiến dịch/kỳ nghỉ 12–14/12” | Annotation trên biểu đồ |
| **Detailed methodology** | Sampling, SQL, schema, owner, QA tests | Drilldown/documentation |
| **Information** | “Nguồn booking chốt sau 48h” | Khi xem booking card, legend |

### 10.1. Câu cảnh báo phải nói được “thế thì sao?”

**Kém:** “Data may be incomplete.”

**Tốt:** “Nguồn requests **14/12 còn thiếu** dù deadline 06:00 đã qua. **Không dùng 14/12 để so request rate hoặc ra quyết định funnel**. Ngày cuối cùng đủ nguồn là 13/12; Data Engineering đang kiểm tra.”

Một caveat tốt có bốn thành phần: **trạng thái → phạm vi ảnh hưởng → giới hạn hành động → owner/next step**.

### 10.2. Không “bình thường hóa” cảnh báo bằng cách hiện mãi

Nếu banner luôn xuất hiện, người dùng có xu hướng bỏ qua. Nên có:
- Mức độ theo tác động KPI.
- Auto-resolve khi source pass, nhưng giữ incident history.
- Suppression hợp lý cho maintenance đã thông báo, không che critical blocker.
- Trách nhiệm cập nhật status.
- Owner escalation khi quá SLA.
- UI bảo đảm status thay đổi thật, không là text tĩnh.

### 10.3. Nếu người dùng chọn filter làm thay đổi mức độ chắc chắn

Ví dụ chỉ chọn market B:
- Nếu partition B 14/12 chưa có, dashboard phải hiển thị **filter-specific incomplete**.
- Nếu định nghĩa KPI ở thị trường B khác do currency/tax, phải hiển thị **metric applicability**.
- Nếu số quá nhỏ và vượt privacy disclosure rule, phải **suppress** dù dữ liệu pipeline đã complete.

Do đó một màu xanh toàn cục không đảm bảo mọi biểu đồ/popup đủ tin cậy.


## 11. Giới hạn diễn giải: có chênh lệch không đồng nghĩa biết nguyên nhân

Dashboard thường khiến người xem đi từ “số thay đổi” sang “nguyên nhân thay đổi” quá nhanh. Có ít nhất bốn loại phát biểu cần tách:

1. **Đo lường:** Requests ngày 13/12 =112, sessions =1.400, tỷ lệ8%.
2. **So sánh mô tả:** Tỷ lệ13/12 thấp hơn12/12 hai điểm phần trăm.
3. **Dự báo:** Nếu xu hướng tiếp diễn dưới giả định phù hợp, mức độ trong vài ngày tới có thể nằm trong khoảng dự báo.
4. **Nhân quả:** Một thay đổi UI/campaign *gây* giảm requests — cần experiment hoặc thiết kế nhân quả phù hợp.

Thẻ KPI và lời diễn giải nên gắn với cấp bằng chứng. Không gắn nhãn “phát hiện nguyên nhân” khi chỉ có biểu đồ theo ngày.

### 11.1. Các biến gây nhiễu thường gặp

Trong nền tảng cho thuê, một ngày có request rate thấp hơn có thể do:
- Channel mix chuyển sang quảng cáo awareness.
- Giá/nhu cầu thị trường biến động.
- Lịch listings không phù hợp với dates khách tìm.
- Market mới mở, khách exploratory nhiều hơn.
- UX friction hoặc release error.
- Ngày trong tuần/holiday/đợt khuyến mại.
- Bot/test filtering được sửa.
- Sessionization thay đổi cách đếm denominator.
- Requests ingestion chưa complete (trường hợp đặc biệt 14/12).

Các yếu tố không loại trừ nhau. Dashboard có thể nêu **giả thuyết**, không kết luận cơ chế nếu chưa kiểm tra.

### 11.2. Sự khác biệt giữa % và điểm phần trăm

Từ 10% xuống 8%:
- **−2 điểm phần trăm** là hiệu số tuyệt đối.
- **−20%** là mức thay đổi tương đối so với 10%.

Một biểu đồ ghi đơn vị không rõ có thể khiến người xem hiểu “giảm 20 điểm” thay vì “giảm 20% tương đối”. Tooltip nên luôn nêu baseline và công thức.

### 11.3. Bắt đầu trục tung ở đâu?

Với biểu đồ cột so absolute counts, trục nên thường bắt đầu ở 0 để không phóng đại chiều cao. Với biểu đồ đường theo thời gian đo tỷ lệ 8–10%, có thể zoom trục để thấy biến động **nếu** ghi rõ range, có context và không làm chênh lệch nhỏ thành khủng hoảng. Nên tránh trục cắt tùy tiện và dual-axis dễ gây liên tưởng tương quan.

### 11.4. Một “xu hướng” gồm hai điểm rất yếu

Hai ngày 12/12 và 13/12 là quá ít để:
- Tách seasonality.
- Kiểm tra random fluctuations hoặc autocorrelation.
- So với forecast/target.
- Xác định change point.
- Tìm nguyên nhân.
- Dự báo mức giảm tiếp diễn.

Nếu câu hỏi là “có xu hướng giảm bất thường?”, nên so với baseline đủ dài, theo weekday/market segment, phân tích dữ liệu complete và có intervals thích hợp.

## 12. Bất định, sample size và coverage phải hiển thị đúng

Độ mới nguồn là một dạng bất định đo lường; **sampling/statistical uncertainty** là dạng khác. Cần phân biệt, không gộp cả hai vào một “confidence=90%”.

### 12.1. Tử số/mẫu số quan trọng hơn tỷ lệ làm tròn

Ví dụ:
- Market A có **2 requests/20 sessions =10%**.
- Market B có **200 requests/2.000 sessions =10%**.

Hai tỷ lệ bằng nhau nhưng nếu sessions đủ độc lập và mục tiêu là xác suất Bernoulli (mỗi session tối đa một success), độ biến thiên lấy mẫu sẽ khác nhau. Tuy nhiên **requests/session** trong case có thể nhiều hơn một request/session; vì thế không mặc định dùng **binomial CI** với \(n=sessions\) cho KPI nếu session có thể tạo nhiều requests.

Để tính uncertainty hợp lệ, cần metric semantics:
- Nếu target là proportion users converted, có thể dùng binomial methods phù hợp và xử lý clustering.
- Nếu target là count per session, có thể dùng Poisson/negative-binomial hoặc bootstrap theo user/session phù hợp phân phối và phụ thuộc.
- Nếu đang so series theo ngày, phải xử lý temporal dependence và seasonality.
- Nếu là A/B, dùng đơn vị randomization và phương pháp thử nghiệm phù hợp.

Một banner “95% confidence” mà không nói CI cho **đại lượng nào**, phương pháp nào và assumptions là không đủ.

### 12.2. Không lấy số chữ số sau dấu phẩy làm độ chính xác thống kê

Hiển thị `8,0000%` không làm dữ liệu đáng tin hơn `8,0%`. Nếu requests count provisional, bốn chữ số thập phân chỉ tạo **cảm giác chính xác giả**. Nên:
- Làm tròn phù hợp độ lớn/decision.
- Báo counts ngay bên cạnh rate.
- Dùng intervals hoặc band khi có estimation uncertainty.
- Đánh dấu trạng thái finality bằng text.
- Hiển thị \(\pm\) với ý nghĩa và mức tin cậy nếu đã tính đúng.

### 12.3. Missing data không phải random

Ngày 14/12 yêu cầu chưa hoàn chỉnh có thể do:
- Partition ngày cuối bị chậm.
- Một channel/market bị mất event.
- Collector bỏ sót các request tạo muộn ban đêm.
- API retry/dedup đang xử lý.
- Job reconciliation lỗi.

Nếu phần thiếu tập trung ở khu vực request rate thấp hoặc cao, phép ước lượng provisional dễ lệch có hệ thống. Không ngoại suy bằng “ngày thiếu sẽ giống ngày hôm qua” mà không kiểm tra và ghi assumption.

### 12.4. Coverage kỹ thuật khác độ bao phủ người dùng

Cần phân biệt:
- **Date completeness:** Bao nhiêu ngày nguồn được QA complete.
- **Partition coverage:** Bao nhiêu shard/market/channel đã nhận đủ.
- **Event capture coverage:** Bao nhiêu hành động thực có được tracking, dựa vào kiểm chứng.
- **Population representation:** Khách nào không được tracking hoặc không thuộc eligible.
- **Outcome maturity:** Nhãn có đủ thời gian quan sát chưa.

Một nguồn có 100% ngày complete vẫn có thể thiếu 20% users vì consent/tracking policy hoặc mất một thiết bị. Dashboard nên ghi coverage **theo chiều có thể ra quyết định**, tránh dùng một badge xanh để thay mọi kiểm tra.

### 12.5. Quyền riêng tư và sample nhỏ

Khi filter tới một listing/user cohort rất nhỏ, một dashboard có thể làm lộ hành vi cá nhân dù query chạy đúng. Phải kiểm tra:
- Quyền xem metric theo role.
- Ngưỡng k-anonymity/aggregation do chính sách tổ chức quy định.
- Suppression cells và nguy cơ suy lại từ totals.
- Không export raw user IDs/notes nếu không cần.
- Ghi access logs và purpose limitation.

Một thẻ “dữ liệu đã cập nhật” không đồng nghĩa **được phép công khai**.

## 13. Trạng thái trên biểu đồ: không nối đường qua những điểm không cùng mức tin cậy

Có ba cách trình bày thường gặp:

### 13.1. Chỉ vẽ giá trị finalized

Đường requests/session dừng ở 13/12, còn 14/12 là ô **“N/A — source partial”**. Đây là cách an toàn nhất khi dashboard dùng để ra quyết định tuần/ngày.

**Ưu:** Không trộn provisional và final. **Nhược:** Người vận hành muốn nhìn tín hiệu sớm có thể cần một panel riêng.

### 13.2. Vẽ provisional nhưng mã hóa phân biệt mạnh

Nếu việc xem số tạm thực sự hữu ích:
- Dùng đường nét đứt/ký hiệu rỗng cho provisional.
- Ghi “**90 observed so far, not finalized**”.
- Không dùng provisional để tính KPI trend/alert/điều kiện rollout.
- Gắn tooltip về incomplete source, deadline quá hạn, owner.
- Nếu provisional bị sửa, hiển thị restatement/revision history.

**Không biến provisional thành một điểm final chỉ bằng cách dùng màu xám nhạt mà không có nhãn.**

### 13.3. Các điểm không hợp lệ phải là NULL/N/A, không zero

Nhiều chart tools sẽ nối hai điểm valid qua một ngày missing, tạo ấn tượng dữ liệu liên tục. Cần lựa chọn rõ:
- **Gap** cho missing/invalid period.
- **N/A annotation** và mẫu số coverage.
- Có thể giữ thời gian trống trên trục, không xóa ngày khỏi chart nếu xóa khiến trend nhìn mượt giả.
- Không impute zero vào ratio cho ngày không đủ dữ liệu.

Nếu một ngày thực sự có 0 requests với sessions>0 và nguồn hoàn chỉnh, đó là **0 thật** cần vẽ, không tự coi là outlier cần xóa.

### 13.4. Alert theo trend phải chọn nguồn final

Một cảnh báo “request rate giảm 20%” chỉ nên kích hoạt trên các ngày có metric complete. Ngày 14/12 provisional 6% **không thuộc** rule bình thường nếu dashboard đang dùng finalized series.

Nếu muốn early-warning trên provisional, phải tạo **rule riêng**, có:
- Tên “early signal”.
- Allowed partial observation stage.
- False-alert budget.
- So sánh cùng elapsed interval của các ngày tương tự.
- Điều kiện source completeness theo phút/giờ.
- Không trình bày như KPI final.

### 13.5. Filter date range chứa ngày provisional

Ví dụ người dùng chọn 08–14/12 và yêu cầu “tỷ lệ gộp tuần”:
- Tất cả bảy ngày eligible.
- Chỉ **sáu ngày** có đủ requests và sessions.
- Nếu silently drop ngày14, tỷ lệ sẽ là \(662/7000\approx9,46\%\) nhưng không phải **tỷ lệ đầy đủ 08–14**.
- Phải hiện “**08–13/12 (6/7 ngày final)**” hoặc “Không thể tính tỷ lệ tuần hoàn chỉnh; thiếu 14/12”.
- Nếu dùng partial90 để tính \(752/8500\), sẽ tạo tỷ lệ khoảng **8,85%**, nhưng không hợp lệ cho full-week final.

**Một tỷ lệ có 6/7 ngày coverage phải mang chính phạm vi 6/7 đó ở tên/tooltip**, không được đặt tên “7-day conversion” mà không ghi thiếu ngày.

## 14. Thiết kế card cho từng cấp quyết định

### 14.1. Card traffic

~~~text
Sessions — 14/12
1,500 eligible sessions
Complete through: 14/12
Definition: unique canonical sessions in market-local day
Last ingestion: 15/12 08:55 +07
Source: sessions ledger / contract v2
Use: finalized traffic count; not unique active users
~~~

Trạng thái **ON_SCHEDULE** trong case.

### 14.2. Card request rate

~~~text
Qualified requests per eligible session — 13/12
8.0%  [112 qualified requests / 1,400 sessions]
Complete through: 13/12
Source quality: requests 14/12 LATE by 3h
Do not compare a provisional Dec 14 rate.
Metric version: v2; aggregated by ratio of sums
~~~

Một thẻ có giá trị 8% final ở 13/12 **không cần bị xóa** vì nguồn 14/12 lỗi; tuy nhiên phải ghi **nguồn đang trễ và card không cập nhật tới hôm qua**.

### 14.3. Card bookings

~~~text
Completed bookings — 12/12
104 completed bookings
Complete through: 12/12
Finality policy: end of business day + 48h
Status: ON_SCHEDULE
Important: completion-date count, NOT request-cohort rate
~~~

Cùng “lạc hậu hơn hôm qua” nhưng khác trạng thái hoàn toàn với request rate vì booking phải chờ maturity.

### 14.4. Card không đủ điều kiện

~~~text
Request rate — 14/12
N/A — request source incomplete
Observed provisional requests: 90 [not final]
Sessions: 1,500 [final]
Do not calculate 90/1,500 as finalized metric
Incident/SLA: late from 15/12 06:00
Owner: Data Engineering
~~~

Có thể cung cấp 90 provisional trong drilldown, không làm nó thành KPI headline.

### 14.5. Cảnh báo toàn trang không nên làm mất đúng KPI khác

Nếu requests stale:
- Blocks: request daily count ngày14, request rate ngày14, weekly complete request rate nếu chứa ngày14.
- Does not block: sessions ngày14; bookings ngày12; historical request rate ngày13 đã chốt.
- Could affect: experiment metrics/marketing attribution dùng request event ngày14.
- Requires review: Một hành động vận hành phụ thuộc vào request trend chưa thể đưa ra từ ngày14.

Đây là **impact mapping**: cảnh báo tập trung vào những card bị ảnh hưởng thay vì đánh dấu đỏ toàn trang không giải thích.

## 15. Data-quality contract và kiểm tra tự động

Dashboard không nên tự chấm “COMPLETE” chỉ từ phép kiểm `row_count > 0`. Cần nhiều tầng QA.

### 15.1. Các kiểm tra nên có

| Nhóm | Kiểm tra | Vì sao |
| --- | --- | --- |
| **Arrival** | Partition/stream checkpoint đến đúng hạn | Phát hiện trễ |
| **Completeness** | Expected partitions vs arrived, late-event cutoff | Phát hiện partial |
| **Uniqueness** | Unique canonical IDs và daily grain | Chống nhân bản |
| **Schema** | Các trường required, unit, timezone | Chống sai định nghĩa |
| **Range** | Counts ≥0, rates hợp lệ theo metric semantics | Chống dữ liệu vô lý |
| **Reconciliation** | Đối soát ledger, transactions, source system | Row count có thể đủ giả |
| **Join cardinality** | 1:1 hoặc 1:n đúng grain, không fanout | Chống bơm chỉ số |
| **Temporal** | Event time trước finality, no future leakage | Chống sai as-of |
| **Version** | Metric/source versions đồng nhất | Chống gộp metric cũ-mới |
| **Population** | Eligible, consent/scope, markets | Chống denominator sai |
| **Drift** | Bất thường volume/ratio so baseline có ngữ cảnh | Phát hiện vấn đề mới |
| **Correction** | Restatement và audit trail | Bảo đảm tái hiện |

Không có cách nào một rule volume duy nhất phát hiện mọi lỗi; ví dụ số đủ nhưng toàn request IDs bị duplication vẫn có thể vượt completeness check.

### 15.2. Thứ tự xử lý trạng thái theo nguồn

Đối với một ngày:
1. Kiểm tra **market/day eligible**.
2. Kiểm tra metadata & schema.
3. Kiểm tra partition arrival và watermark.
4. Chờ đến deadline/maturity nếu chưa due.
5. Reconcile canonical IDs và source counts.
6. Gắn `final_flag` chỉ khi tất cả required checks pass.
7. Nếu quá deadline mà chưa final, gắn `LATE`, mở incident/runbook.
8. Nếu dữ liệu đã final bị sửa, gắn version `RESTATED` và ghi diff.

Một rule hợp lý là **fail closed** cho KPI có ảnh hưởng quyết định: nếu metadata completeness không có, không đoán complete.

### 15.3. Cách hiển thị một exception

Ví dụ:
- `incident_id`: `DQ-DEMO-014` (giả định).
- Affected source: `qualified_requests`.
- Affected date: 14/12/2026.
- Reason observed: `partition_reconciliation_incomplete`.
- Current status: `LATE / PARTIAL`.
- Owner role: `DATA_ENGINEERING_ONCALL`.
- First missed deadline: 15/12/2026 06:00 +07.
- Dashboard snapshot: 09:00 +07.
- Next action: Tìm partition thiếu, kiểm tra raw ledger và rerun reconciliation.
- Expected update: **Chỉ ghi nếu owner đã xác nhận**, không tự đặt một ETA.
- Business consequence: Không đưa 14/12 request metrics vào quyết định funnel.

Cần tránh tiết lộ raw logs/IDs nhạy cảm trong dashboard chung; mở link chi tiết với phân quyền.


## 16. PostgreSQL tự chứa: tạo thẻ nguồn và giá trị KPI đủ điều kiện

Đây là hai query **giả định độc lập, tự chứa bằng `VALUES`**. Không đọc warehouse production. Chúng dùng as-of cố định **15/12/2026 09:00 +07**, để kết quả không đổi theo thời gian máy người chạy. Code dùng PostgreSQL; hệ SQL khác có thể cần sửa cú pháp `FILTER`, `TIMESTAMPTZ` và `INTERVAL`.

### 16.1. Query trạng thái nguồn

~~~sql
-- PostgreSQL. Synthetic source-readiness snapshot.
-- All dates are business dates in Asia/Ho_Chi_Minh.
-- This fixture assumes the source QA has already verified
-- the supplied 'latest_complete_date' values.
WITH
params AS (
  SELECT TIMESTAMPTZ '2026-12-15 09:00:00+07' AS as_of
),
source_manifest (
  source_name,
  last_ingested_at,
  latest_complete_date,
  expected_complete_date,
  due_at
) AS (
  VALUES
    (
      'sessions',
      TIMESTAMPTZ '2026-12-15 08:55:00+07',
      DATE '2026-12-14',
      DATE '2026-12-14',
      TIMESTAMPTZ '2026-12-15 03:00:00+07'
    ),
    (
      'requests',
      TIMESTAMPTZ '2026-12-15 08:40:00+07',
      DATE '2026-12-13',
      DATE '2026-12-14',
      TIMESTAMPTZ '2026-12-15 06:00:00+07'
    ),
    (
      'bookings',
      TIMESTAMPTZ '2026-12-15 08:50:00+07',
      DATE '2026-12-12',
      DATE '2026-12-12',
      TIMESTAMPTZ '2026-12-15 00:00:00+07'
    )
),
evaluated AS (
  SELECT
    s.*,
    p.as_of,
    EXTRACT(
      EPOCH FROM (p.as_of - s.last_ingested_at)
    )/60.0 AS ingestion_age_minutes,
    CASE
      WHEN s.latest_complete_date >= s.expected_complete_date
        THEN 'ON_SCHEDULE'
      WHEN p.as_of > s.due_at
        THEN 'LATE'
      ELSE 'WAITING_WITHIN_SLA'
    END AS timeliness_status,
    CASE
      WHEN s.latest_complete_date < s.expected_complete_date
           AND p.as_of > s.due_at
        THEN EXTRACT(
          EPOCH FROM (p.as_of - s.due_at)
        ) / 60.0
      ELSE 0.0
    END AS overdue_minutes
  FROM source_manifest s CROSS JOIN params p
)
SELECT source_name, latest_complete_date,
       expected_complete_date, timeliness_status,
       ROUND(ingestion_age_minutes,1) AS ingestion_age_min,
       ROUND(overdue_minutes,1) AS overdue_min,
       as_of
FROM evaluated
ORDER BY source_name;
~~~

**Các kết quả kỳ vọng:**

| Nguồn | Last complete | Expected complete | Status | Ingestion age | Overdue |
| --- | --- | --- | --- | ---: | ---: |
| **Sessions** | **14/12** | **14/12** | ON_SCHEDULE | **5 phút** | **0** |
| **Requests** | **13/12** | **14/12** | **LATE** | **20 phút** | **180 phút** |
| **Bookings** | **12/12** | **12/12** | ON_SCHEDULE | **10 phút** | **0** |

**Giới hạn của code:** Đây là snapshot lúc 09:00, khi deadline của các nguồn daily đã qua. `expected_complete_date` và `due_at` được cung cấp từ business/source contract **đã giả định**, chứ code này không tự xác minh partitions hay tính deadline cho mọi timezone/schedule. Hệ thống production phải sinh các mốc đó từ lịch, finality policy và nguồn QA chứ không hard-code ngày mãi.

### 16.2. Query giá trị ngày với quality gate

~~~sql
-- PostgreSQL. Synthetic daily fixture.
-- 14 Dec requests_observed=90 is PROVISIONAL, not final.
-- 13/14 Dec bookings unknown, NOT zero.
WITH
daily (
  local_date,
  sessions,
  requests_observed,
  completed_bookings,
  sessions_final,
  requests_final,
  bookings_final
) AS (
  VALUES
    (DATE '2026-12-08',1000,100, 80,TRUE,TRUE,TRUE),
    (DATE '2026-12-09',1100,110, 88,TRUE,TRUE,TRUE),
    (DATE '2026-12-10',1200,120, 96,TRUE,TRUE,TRUE),
    (DATE '2026-12-11',1000, 90, 72,TRUE,TRUE,TRUE),
    (DATE '2026-12-12',1300,130,104,TRUE,TRUE,TRUE),
    (DATE '2026-12-13',1400,112,NULL::integer,
      TRUE,TRUE,FALSE),
    (DATE '2026-12-14',1500, 90,NULL::integer,
      TRUE,FALSE,FALSE)
),
checked AS (
  SELECT *,
    (
      sessions_final
      AND requests_final
      AND sessions IS NOT NULL
      AND sessions > 0
      AND requests_observed IS NOT NULL
      AND requests_observed >= 0
    ) AS request_rate_scorable
  FROM daily
),
rates AS (
  SELECT *,
    CASE WHEN request_rate_scorable THEN
      ROUND(
        100.0 * requests_observed::numeric
        / NULLIF(sessions,0),
        2
      )
    ELSE NULL::numeric
    END AS request_rate_pct,
    CASE
      WHEN requests_final THEN 'FINAL'
      ELSE 'PARTIAL_NOT_FINAL'
    END AS request_display_status,
    CASE
      WHEN bookings_final THEN 'FINAL'
      ELSE 'PENDING_MATURITY'
    END AS booking_display_status
  FROM checked
)
SELECT local_date,sessions,requests_observed,
       completed_bookings,
       request_rate_scorable,
       request_rate_pct,
       request_display_status,
       booking_display_status
FROM rates
ORDER BY local_date;
~~~

**Dự kiến:**
- 08,09,10,12/12: request rate **10,00%**.
- 11/12: **9,00%**.
- 13/12: **8,00%**.
- 14/12: `request_rate_pct=NULL` vì `request_rate_scorable=FALSE`.
- Booking hoàn tất của 13–14/12 vẫn **NULL/PENDING_MATURITY**, không phải zero.

### 16.3. Query tổng hợp có kiểm soát phạm vi

Giữ nguyên CTE `daily`, `checked`, `rates` ở truy vấn 16.2 rồi **thay SELECT cuối** bằng:

~~~sql
SELECT
  COUNT(*) AS eligible_days,
  COUNT(*) FILTER (WHERE request_rate_scorable)
    AS complete_request_rate_days,
  COUNT(*) FILTER (WHERE NOT request_rate_scorable)
    AS incomplete_request_rate_days,

  SUM(sessions) FILTER (WHERE request_rate_scorable)
    AS eligible_sessions_on_valid_days,
  SUM(requests_observed) FILTER (WHERE request_rate_scorable)
    AS qualified_requests_on_valid_days,

  ROUND(
    100.0 * SUM(requests_observed)
      FILTER (WHERE request_rate_scorable)
    / NULLIF(
        SUM(sessions) FILTER (WHERE request_rate_scorable),
        0
      ),
    2
  ) AS pooled_rate_pct_on_valid_days,

  ROUND(
    AVG(request_rate_pct)
      FILTER (WHERE request_rate_scorable),
    2
  ) AS unweighted_mean_daily_rate_pct,

  SUM(completed_bookings) FILTER (WHERE bookings_final)
    AS finalized_completed_bookings
FROM rates;
~~~

Expected:
- Eligible days **7**.
- Days complete for request rate **6**; incomplete **1**.
- Sessions trên sáu ngày valid **7.000**.
- Requests trên sáu ngày valid **662**.
- Pooled rate **9,46%**.
- Mean daily rate **9,50%**.
- Booking completions final 08–12/12 **440**.

**Quan trọng:** Kết quả 9,46% không được gắn tên “request rate 08–14/12 hoàn chỉnh”. Tên đúng là **“08–13/12, 6/7 ngày đủ điều kiện trong date selection 08–14/12”**. Nếu toàn bộ date range 08–14 là requirement bắt buộc, phải trả status **BLOCKED** thay vì công bố một tỷ lệ thiếu ngày.

### 16.4. Một truy vấn sai mà dashboard thường dùng

~~~sql
-- WRONG for a finalized rate: partial requests leak into numerator.
SELECT 100.0 * 90 / 1500 AS request_rate_pct_dec14;
-- Result 6%, but NOT a FINAL KPI.

-- Also wrong: unknown booking outcome becomes zero.
SELECT COALESCE(NULL::integer,0) AS bookings_dec14;
-- Result 0, falsely interpreted as "no bookings".
~~~

Một phép tính có thể **đúng về SQL và số học** nhưng **sai về ý nghĩa dữ liệu**. Sự khác biệt nằm ở metric contract và quality gate, không phải cú pháp `SELECT`.

## 17. Python pandas: đối soát nguồn, chặn tỷ lệ tạm và tạo card payload

Đoạn Python dùng `pandas`/thư viện chuẩn, tự tạo toàn bộ dữ liệu case; không đọc nguồn thật. Các `assert` giúp người học tự kiểm tra phép tính và trạng thái.

~~~python
import math
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
as_of = pd.Timestamp("2026-12-15 09:00:00", tz=TZ)

def ts(value):
    return pd.Timestamp(value, tz=TZ)

# 1. Source metadata: assumed verified by source QA.
sources = pd.DataFrame({
    "name": ["sessions","requests","bookings"],
    "last_ingested_at": [
        ts("2026-12-15 08:55:00"),
        ts("2026-12-15 08:40:00"),
        ts("2026-12-15 08:50:00"),
    ],
    "latest_complete": pd.to_datetime([
        "2026-12-14","2026-12-13","2026-12-12"
    ]),
    "expected_complete": pd.to_datetime([
        "2026-12-14","2026-12-14","2026-12-12"
    ]),
    "due_at": [
        ts("2026-12-15 03:00:00"),
        ts("2026-12-15 06:00:00"),
        ts("2026-12-15 00:00:00"),
    ],
})

sources["ingestion_age_minutes"] = [
    (as_of - stamp).total_seconds()/60
    for stamp in sources["last_ingested_at"]
]
sources["status"] = [
    "ON_SCHEDULE" if done >= expected
    else "LATE" if as_of > deadline
    else "WAITING_WITHIN_SLA"
    for done,expected,deadline in zip(
        sources["latest_complete"],
        sources["expected_complete"],
        sources["due_at"]
    )
]
sources["overdue_minutes"] = [
    max(0.0,(as_of-deadline).total_seconds()/60)
    if status == "LATE" else 0.0
    for deadline,status in zip(
        sources["due_at"],sources["status"]
    )
]

s = sources.set_index("name")
assert s.loc["sessions","status"] == "ON_SCHEDULE"
assert s.loc["requests","status"] == "LATE"
assert s.loc["bookings","status"] == "ON_SCHEDULE"
assert math.isclose(s.loc["sessions","ingestion_age_minutes"],5)
assert math.isclose(s.loc["requests","ingestion_age_minutes"],20)
assert math.isclose(s.loc["bookings","ingestion_age_minutes"],10)
assert math.isclose(s.loc["requests","overdue_minutes"],180)

# 2. Seven daily rows; one provisional request value.
daily = pd.DataFrame({
    "local_date": pd.to_datetime([
        "2026-12-08","2026-12-09","2026-12-10",
        "2026-12-11","2026-12-12","2026-12-13",
        "2026-12-14"
    ]),
    "sessions": [1000,1100,1200,1000,1300,1400,1500],
    "requests_observed": [100,110,120,90,130,112,90],
    "bookings_completed": [80,88,96,72,104,None,None],
    "sessions_final": [True]*7,
    "requests_final": [True]*6+[False],
    "bookings_final": [True]*5+[False,False],
})

# Ensure one record per business date and valid counts.
assert daily["local_date"].is_unique
assert daily["sessions"].ge(0).all()
assert daily["requests_observed"].ge(0).all()

daily["rate_scorable"] = (
    daily["sessions_final"]
    & daily["requests_final"]
    & daily["sessions"].gt(0)
    & daily["requests_observed"].notna()
)
daily["request_rate"] = (
    daily["requests_observed"] / daily["sessions"]
).where(daily["rate_scorable"])

# 3. Only count sources whose values are FINAL.
valid = daily.loc[daily["rate_scorable"]].copy()
assert len(valid) == 6
assert not daily.loc[6,"rate_scorable"]
assert pd.isna(daily.loc[6,"request_rate"])

sessions_total = int(valid["sessions"].sum())
requests_total = int(valid["requests_observed"].sum())
pooled_rate = requests_total / sessions_total
mean_daily_rate = valid["request_rate"].mean()

assert sessions_total == 7000
assert requests_total == 662
assert math.isclose(pooled_rate,662/7000)
assert math.isclose(mean_daily_rate,.095)
assert math.isclose(daily.loc[5,"request_rate"],.08)

bookings_final = daily.loc[
    daily["bookings_final"],"bookings_completed"
].sum()
assert bookings_final == 440

# 4. Latest complete day for a metric requiring both sources.
latest_session_day = s.loc["sessions","latest_complete"]
latest_request_day = s.loc["requests","latest_complete"]
latest_rate_day = min(latest_session_day,latest_request_day)

assert latest_rate_day == pd.Timestamp("2026-12-13")

card = {
    "metric_id":"qualified_requests_per_eligible_session_v2",
    "name":"Qualified requests per eligible session",
    "value":float(daily.loc[5,"request_rate"]),
    "value_unit":"requests_per_session",
    "numerator":112,
    "denominator":1400,
    "latest_complete_day":latest_rate_day.strftime("%Y-%m-%d"),
    "dashboard_as_of":as_of.isoformat(),
    "quality_status":"FINAL_THROUGH_13_DEC",
    "next_day_status":"BLOCKED_SOURCE_REQUESTS_LATE",
    "definition_version":"v2",
    "interpretation":"Not unique-user booking conversion",
}

print("SOURCE READINESS")
print(s[["latest_complete","status",
         "ingestion_age_minutes","overdue_minutes"]])
print("DAILY QUALITY")
print(daily[["local_date","sessions","requests_observed",
             "rate_scorable","request_rate",
             "bookings_completed","bookings_final"]])
print("CARD METADATA",card)
print("Valid 6/7-day pooled rate:",pooled_rate)
print("Unweighted daily mean:",mean_daily_rate)
print("Final booking completions through 12 Dec:",bookings_final)

# 5. Explicitly reject the common mistake.
naive_dec14 = daily.loc[6,"requests_observed"] / daily.loc[6,"sessions"]
assert math.isclose(naive_dec14,.06)
assert pd.isna(daily.loc[6,"request_rate"])
print("DO NOT SHOW AS FINAL: provisional Dec14 6%")
~~~

### 17.1. Điều `assert` chứng minh và không chứng minh

Các kiểm tra cho thấy phép tính **đúng với fixture đã cho**, không chứng nhận:
- Thực tế source events đã hoàn chỉnh.
- `requests_final=True` trong warehouse là đúng; đó là metadata cần QA độc lập.
- Funnel giảm do lỗi UX.
- Booking conversion từ cùng ngày request tạo.
- Ingestion age đủ để chấp nhận data.
- Result dùng được cho thị trường, segment hoặc thời gian khác.

Nếu dùng Python dashboard/app production, cần giữ **time zone, as-of metadata, version/owner và quality status** cùng value; đừng trả về mỗi một số float.

### 17.2. Cách hiển thị giá trị vào biểu đồ

Một lớp trình bày có thể tách:
- `final_series`: Chỉ các rows `rate_scorable=True`.
- `provisional_series`: Các rows có partial values, chỉ dành cho analyst/operations.
- `blocked_dates`: Những kỳ cần hiển thị dấu ngắt/gap.
- `annotations`: Ngày thay metric definition, campaign, data incident.
- `source_readiness_panel`: Trạng thái từng nguồn.

Đừng dùng một series được forward-fill tự động để vẽ qua ngày 14/12 bị missing.


## 18. R base: tính freshness, tỷ lệ hợp lệ và trạng thái không thể so

Đoạn R dùng **base R** và dữ liệu tự chứa. Không cần kết nối database, không chạy ETL, không phụ thuộc thư viện visualization. Nó kiểm tra chính các số mà dashboard sẽ đưa ra.

~~~r
# Synthetic source status; timezone explicitly set.
tz <- "Asia/Ho_Chi_Minh"
as_of <- as.POSIXct("2026-12-15 09:00:00",tz=tz)

ingestion <- as.POSIXct(
  c("2026-12-15 08:55:00",
    "2026-12-15 08:40:00",
    "2026-12-15 08:50:00"),
  tz=tz
)
due <- as.POSIXct(
  c("2026-12-15 03:00:00",
    "2026-12-15 06:00:00",
    "2026-12-15 00:00:00"),
  tz=tz
)

source <- data.frame(
  name=c("sessions","requests","bookings"),
  latest_complete=as.Date(c(
    "2026-12-14","2026-12-13","2026-12-12"
  )),
  expected_complete=as.Date(c(
    "2026-12-14","2026-12-14","2026-12-12"
  )),
  stringsAsFactors=FALSE
)

source$ingestion_age_min <- as.numeric(
  difftime(as_of,ingestion,units="mins")
)
source$timeliness <- ifelse(
  source$latest_complete >= source$expected_complete,
  "ON_SCHEDULE",
  ifelse(as_of>due,"LATE","WAITING_WITHIN_SLA")
)
source$overdue_min <- ifelse(
  source$timeliness=="LATE",
  pmax(0,as.numeric(difftime(as_of,due,units="mins"))),
  0
)

stopifnot(
  identical(source$timeliness,
            c("ON_SCHEDULE","LATE","ON_SCHEDULE")),
  all(abs(source$ingestion_age_min-c(5,20,10))<1e-9),
  abs(source$overdue_min[2]-180)<1e-9,
  all(source$overdue_min[c(1,3)]==0)
)

cat("SOURCE READINESS\n")
print(source)

# Seven market-local dates in the dashboard.
d <- data.frame(
  day=as.Date(c(
    "2026-12-08","2026-12-09","2026-12-10",
    "2026-12-11","2026-12-12","2026-12-13",
    "2026-12-14"
  )),
  sessions=c(1000,1100,1200,1000,1300,1400,1500),
  requests_observed=c(100,110,120,90,130,112,90),
  completed_bookings=c(80,88,96,72,104,NA,NA),
  sessions_final=rep(TRUE,7),
  requests_final=c(rep(TRUE,6),FALSE),
  bookings_final=c(rep(TRUE,5),FALSE,FALSE)
)

d$rate_scorable <- (
  d$sessions_final
  & d$requests_final
  & !is.na(d$sessions) & d$sessions>0
  & !is.na(d$requests_observed)
)
d$request_rate <- ifelse(
  d$rate_scorable,
  d$requests_observed / d$sessions,
  NA_real_
)

stopifnot(
  nrow(d)==7L,
  sum(d$rate_scorable)==6L,
  !d$rate_scorable[7],
  is.na(d$request_rate[7]),
  abs(d$request_rate[6]-.08)<1e-9
)

valid <- d[d$rate_scorable,,drop=FALSE]
total_sessions <- sum(valid$sessions)
total_requests <- sum(valid$requests_observed)
pooled_rate <- total_requests/total_sessions
unweighted <- mean(valid$request_rate)
booking_volume_final <- sum(
  d$completed_bookings[d$bookings_final]
)

stopifnot(
  total_sessions==7000,
  total_requests==662,
  abs(pooled_rate-662/7000)<1e-9,
  abs(unweighted-.095)<1e-9,
  booking_volume_final==440
)

cat("DAILY METRIC STATES\n")
print(d[,c("day","sessions","requests_observed",
          "rate_scorable","request_rate",
          "completed_bookings","bookings_final")])
cat("Pooled request rate on six valid days:",
    round(100*pooled_rate,2),"%\n")
cat("Mean of six daily rates:",
    round(100*unweighted,2),"%\n")
cat("Final booking completions 08-12:",booking_volume_final,"\n")

# The latest date of the two required sources is:
rate_complete_day <- min(
  source$latest_complete[source$name=="sessions"],
  source$latest_complete[source$name=="requests"]
)
stopifnot(
  as.character(rate_complete_day)=="2026-12-13"
)

# A raw provisional number can be 90 but its final KPI
# must remain NA. It is not equivalent to a true zero.
naive_dec14 <- 90/1500
stopifnot(
  abs(naive_dec14-.06)<1e-9,
  is.na(d$request_rate[7])
)
cat("DO NOT PUBLISH AS FINAL: Dec14 raw 6%\n")
~~~

### 18.1. Tại sao không dùng `na.rm=TRUE` để giải quyết mọi vấn đề?

Hàm `mean(d$request_rate,na.rm=TRUE)` có thể tính **trung bình của sáu ngày**, nhưng không tự làm tỷ lệ này trở thành **chỉ số hoàn chỉnh cho bảy ngày**. Muốn dùng được, tiêu đề/caption phải ghi “6/7 ngày đủ dữ liệu” hoặc “08–13/12”. Nếu mục tiêu báo cáo yêu cầu 08–14/12 **đủ cả tuần**, phải đánh dấu **BLOCKED**.

Đối với completed bookings, `sum(bookings,na.rm=TRUE)=440` cũng chỉ là tổng **các ngày final**. Không được gọi “tổng 08–14/12 là 440” vì 13–14/12 chưa mature.

### 18.2. Vì sao không tự điền zero cho bookings chưa chốt?

Booking ngày 14/12 chưa đến thời điểm chốt, chứ không được xác nhận là không có booking nào. Nếu fill zero:
- Tổng kỳ bị thấp giả.
- Trend nhìn như rơi xuống 0.
- Alert anomaly bị kích hoạt sai.
- Người xem có thể rollback tính năng tốt chỉ vì late maturation.

Một zero **được QA xác nhận** là giá trị business quan trọng; một missing **chưa chốt** phải giữ NULL/NA với trạng thái.

### 18.3. Bài kiểm tra mang tính kỹ thuật, không là kiểm toán nguồn thực

Các `stopifnot` trong ví dụ chứng minh code nhất quán với giả định fixture. Production vẫn phải kiểm tra ingestion manifests, raw ledger, sessionization, request dedup, market calendar, settlement finality và version metrics. Không nên thấy code không lỗi rồi tuyên bố business data đáng tin.

## 19. Kiểm thử chấp nhận dashboard: từ requirement tới PASS/WARN/BLOCK

Một dashboard tin cậy cần test những trường hợp dễ gây hiểu sai, chứ không chỉ test tính năng mở biểu đồ.

### 19.1. Bộ kiểm thử T01–T15

| Test | Dữ liệu/kích hoạt | Kết quả đúng |
| --- | --- | --- |
| **T01** | Requests last ingestion rất mới nhưng latest complete thiếu một ngày | **LATE/PARTIAL**, không xanh |
| **T02** | Bookings last complete D−3 theo 48h maturity | **ON_SCHEDULE**, không ghi outage |
| **T03** | Sessions complete D−1, requests complete D−2 | Request rate **chỉ final tới D−2** |
| **T04** | D−1 requests có số provisional | Không tính final request rate cho D−1 |
| **T05** | Ngày có 0 requests đã QA, sessions>0 | Tính 0% thật, không N/A |
| **T06** | Ngày source không complete, requests NULL/0 sentinel | Hiển thị N/A/partial, không tự 0% |
| **T07** | Sessions=0 và market vẫn eligible | Ratio N/A, không chia0 |
| **T08** | User chọn 7 ngày nhưng chỉ 6 complete | Báo 6/7 coverage; không gọi full-week KPI |
| **T09** | Booking completion count và request-created count cùng ngày | Không được đặt tên request-cohort conversion |
| **T10** | Một market shard bị trễ | Filter tới market đó đổi trạng thái cho đúng slice |
| **T11** | Metric definition từ v1 sang v2 giữa chuỗi | Annotation/version; không so thẳng khi không comparable |
| **T12** | Dữ liệu một ngày đã final bị backfill | Gắn RESTATED và provenance; export lịch sử tái hiện được |
| **T13** | KPI cần hai nguồn, một nguồn INVALID | Block KPI dù nguồn kia healthy |
| **T14** | Report export CSV/PDF/screenshot | Chứa as-of, filters, source status và metric version |
| **T15** | Sample nhỏ hoặc cell nhạy cảm | Có caveat/suppression theo chính sách, không lộ dữ liệu |

### 19.2. Kiểm tra đối chiếu số liệu cho fixture

Tại as-of 15/12 09:00:
- [ ] Sessions complete đến 14/12, card 14/12 =1.500.
- [ ] Requests complete đến 13/12, 14/12 =90 **provisional**, không final.
- [ ] Booking completions complete đến 12/12, ngày13/14 chờ maturity.
- [ ] Requests source overdue **180 phút**.
- [ ] Latest request rate final ngày13/12 =**112/1.400=8%**.
- [ ] Rate ngày12/12 =**130/1.300=10%**.
- [ ] Chênh ngày13 so12 là **−2 điểm phần trăm**, tương đối **−20%**.
- [ ] Pooled 08–13/12 =**662/7.000≈9,46%**.
- [ ] Trung bình các tỷ lệ ngày =**9,50%**.
- [ ] Bookings final 08–12/12 =**440** theo completion dates.
- [ ] Không tính `440/550` thành request-cohort conversion.
- [ ] Không tính 14/12 request rate là 6% final.
- [ ] Date range 08–14 có **6/7 ngày final** đối với request rate.
- [ ] Mỗi export nêu timezone, as-of, completeness và metric version.

### 19.3. Điều kiện PASS/WARN/BLOCK theo mục đích

**PASS** khi:
- Nguồn required đủ cho đúng time range/filter.
- Metric contract và version đã được xác minh.
- Không có unresolved data incident ảnh hưởng card.
- User được quyền xem metric.
- Có đủ caveat để không suy sai vấn đề nghiệp vụ.

**WARN** khi:
- Dữ liệu final nhưng sample nhỏ/coverage thấp của một subgroup.
- Chênh lệch mô tả dễ bị nhiễu do seasonality; cần điều tra thêm.
- Một nguồn optional/context đến chậm nhưng không phá KPI.
- Có data restatement đã công bố, ảnh hưởng nhỏ và không thay quyết định.

**BLOCK** khi:
- Một nguồn required chưa complete cho kỳ người dùng đang hỏi.
- Metric có denominator=0/không đủ eligibility.
- Không có metadata source/finality đáng tin.
- JOIN nhân bản hoặc reconciliation thất bại.
- Phiên bản metric không comparable mà bị vẽ như một chuỗi.
- Hết quyền truy cập, có nguy cơ lộ dữ liệu.
- Actual outcome chưa mature nhưng được trình bày là 0 hoặc negative.

Một card có thể PASS trong **ngày 13/12** nhưng BLOCK khi người dùng chọn **ngày 14/12**; cần status gắn với **query selection** chứ không phải trạng thái vĩnh viễn của metric.

### 19.4. Kiểm thử UI/hành vi người dùng

Ngoài SQL/data tests, kiểm tra với người dùng dashboard:
- Khi nhìn 3 giây, họ có biết ngày requests cuối cùng complete không?
- Họ có nhầm 90 provisional thành 90 finalized không?
- Họ có đọc bookings count như request conversion không?
- Khi filter thị trường, nhãn freshness có đổi?
- Khi export, người nhận file có thấy caveat không?
- Khi lỗi source xảy ra, người dùng có biết ai xử lý không?
- Với screen reader, status và mức độ có được đọc bằng text không?
- Nếu có auto-refresh, UI có thay status chính xác hay chỉ làm mới hình ảnh?

Nếu người dùng vẫn liên tục ra quyết định sai, dashboard **chưa hoàn thành chức năng**, dù truy vấn trả đúng số.

## 20. Vận hành sau xuất bản: owner, incident, sửa số và thông báo

### 20.1. Tách trách nhiệm rõ ràng

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Product Analytics / Metric owner** | Metric definition, eligibility, interpretation, decisions |
| **Data Engineering / Source owner** | Pipeline, partitions, watermark, reconciliation, backfill |
| **Analytics Engineering** | Semantic layer, JOIN grain, dashboards và tests |
| **Product / Operations decision owner** | Quyết định khi nào hành động, chấp nhận rủi ro/guardrails |
| **Finance/Payments owner** | Nếu liên quan settlement, booking status và doanh thu |
| **Security/Privacy** | Quyền xem, redaction và disclosure controls |
| **Data QA / On-call** | Incident triage, runbook, tracking SLA, escalation |

Một incident phải có **một đầu mối điều phối trách nhiệm rõ**; có thể có nhiều đơn vị tham gia xác minh. Không gán lỗi hết cho “dashboard team” khi nguồn upstream chưa complete.

### 20.2. Runbook cho case requests 14/12

**Điều kiện kích hoạt:** Đến 15/12 06:00, source requests của 14/12 chưa vượt QA completeness.

**Các bước:**

1. Kiểm tra manifest theo partition (market, source shard, ingest hour).
2. So raw request ledger và canonical dedup request IDs.
3. Kiểm tra job errors, retry/dead-letter và schema changes.
4. Đối chiếu event-time vs processing-time của late events.
5. Xác định thiếu toàn bộ ngày hay chỉ một channel/market.
6. Gắn ngày 14/12 là PARTIAL; deadline đã qua → LATE.
7. Block các KPI phụ thuộc requests 14/12; giữ KPI historical final và sessions 14.
8. Thông báo owner của các quyết định có dùng request trend.
9. Backfill/replay theo policy có idempotency; không tạo duplicates.
10. Rerun reconciliation và completeness tests.
11. Chỉ khi pass mới nâng status FINAL cho 14/12.
12. Version/restatement nếu giá trị provisional90 đổi.
13. Lưu timeline, root cause, affected users/reports và cách ngăn tái diễn.
14. Không đưa “ETA 11:00” vào dashboard nếu người phụ trách chưa xác nhận.

### 20.3. Sau backfill, số liệu có thể thay đổi

Giả sử sau sửa lỗi, requests 14/12 cuối cùng là **150** thay vì 90 provisional (một **kịch bản hậu kiểm giả định khác**, không phải số final của fixture ban đầu). Khi đó:

\[
RequestRate_{14/12,\ final}
=
\frac{150}{1500}
=\boxed{10\%}.
\]

Việc trước đó lấy 90/1.500=6% rồi kết luận funnel “sụp” sẽ sai hoàn toàn. **Độ thiếu 60 requests** đủ để đổi đánh giá từ 6% thành 10%.

Đừng ghi 150 thành “sự thật đã biết” ở snapshot ban đầu. Phải phân biệt rõ:
- **Trước backfill, 15/12 09:00:** 90 provisional, final request rate **N/A**.
- **Sau backfill, tại snapshot mới:** 150 final nếu reconciliation pass, final rate **10%**.
- **Change log:** Nêu nguyên nhân và ngày/phiên bản số liệu được cập nhật.

### 20.4. Restatement phải gắn theo snapshot

Một số cuối cùng có thể tiếp tục thay đổi khi:
- Refund/cancellation updates.
- Retry dedup sửa canonical mapping.
- Thị trường đổi timezone/eligibility.
- Bản ghi đến muộn vượt grace period.
- Lỗi schema/source được khắc phục.
- Metric definition thay đổi.

Nếu không lưu snapshot history, hai người xuất cùng dashboard ở hai thời điểm có thể dùng hai số khác nhau mà không biết. Cần:
- `source_as_of` và `metric_version`.
- `old_value`/`new_value` nếu chính sách cho phép.
- `reason`, owner, review status.
- `affected_periods` và downstream decision impact.
- Link communication tới stakeholders.
- Backfill idempotent và rollback plan.

### 20.5. Khi nào cần thông báo chủ động?

Ví dụ:
- Một metric lãnh đạo đang dùng để quyết định launch đã bị invalid.
- Sự cố ảnh hưởng một market lớn hoặc nhiều KPI.
- Chênh số sau sửa vượt ngưỡng materiality đã thống nhất.
- Kết luận trước đó có nguy cơ phải đảo.
- Khác biệt giữa báo cáo tài chính và dashboard.

Thông báo nên chứa **điều gì thay đổi, vì sao, kỳ nào, tác động nào, ai phụ trách, hành động được khuyến nghị**. Tránh diễn đạt chung “số liệu vừa được tối ưu” nếu thực chất là sửa lỗi đo lường.

### 20.6. Mẫu thông báo ngắn cho stakeholders

> “Tại snapshot **15/12/2026 09:00 (+07)**, dữ liệu qualified requests của **14/12** chưa hoàn chỉnh dù deadline 06:00 đã qua. Con số **90** hiện là provisional, **không được dùng để tính request rate cuối cùng hoặc đánh giá hiệu quả funnel ngày 14/12**. Request rate hoàn chỉnh gần nhất là **8% ngày 13/12 (112/1.400)**. Sessions tới 14/12 và booking completions tới 12/12 vẫn đúng theo hợp đồng tương ứng. Data Engineering đang đối soát nguồn; chúng tôi sẽ công bố bản chốt cùng change log sau khi kiểm tra hoàn tất.”

Mẫu không tự đưa ETA. Sau khi nguồn khôi phục, cần thông báo kết quả và nếu số sửa làm thay đổi quyết định trước đó, phải ghi rõ điều cần xem xét lại.


## 21. Những lỗi dashboard thường gặp và cách tránh

| Cách làm sai | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Ghi “Cập nhật 09:00” mà không nói timestamp gì | UI refresh không chứng minh nguồn complete | Hiển thị as-of, latest complete và source status |
| Ingestion vừa chạy nên badge xanh | Có thể chỉ ingest backfill cũ | Đối soát deadline + completeness manifest |
| Booking D−3 bị gọi stale vì sessions D−1 | Không xét outcome maturity | SLA riêng theo nguồn và metric |
| Ngày partial được gán 0 | Biến missing thành biến động kinh doanh giả | Giữ NULL/PENDING/PARTIAL rõ |
| Provisional được vẽ chung với final | Người đọc copy số tạm như số thật | Tách series, pattern và caveat |
| KPI đa nguồn lấy ngày mới nhất bất kỳ | Một nguồn che nguồn còn thiếu | Giao nhau của kỳ complete, QA từng partition |
| Ghi all-market complete rồi suy mọi market complete | Shard của market có thể trễ | Freshness theo filter/segment |
| Nguồn có rows thì coi complete | Có thể thiếu partitions hoặc duplicate | Reconciliation, watermark, manifest |
| Count booking theo ngày completion / request tạo cùng ngày | Lệch cohort | Nối canonical request→booking + maturity |
| Gọi requests/session là “tỷ lệ user đặt thuê” | Sai đơn vị phân tích | Ghi tử số, mẫu số và grain |
| AVG tỷ lệ ngày khi business cần pooled rate | Trọng số ngày không đúng | Ratio of sums và tooltip |
| Gộp dữ liệu v1 và v2 không thông báo | Trend giả do metric redefinition | Version/annotation hoặc backfill đồng nhất |
| Forward-fill đường qua ngày missing | Che đoạn mất nguồn | Gap/N/A rõ ràng |
| Ghi full-week KPI khi chỉ 6/7 ngày final | Mẫu số không đầy đủ | Báo 6/7 và chỉ đúng kỳ |
| Trục tung cắt để phóng đại chênh lệch | Người xem ước lượng sai magnitude | Rõ range, context và counts |
| “Giảm 20 điểm” thay vì “giảm 20% tương đối” | Nhầm % và điểm % | Hiển thị cả baseline và đơn vị |
| Hai ngày thấp hơn nhau thì do release | Confounding/noise | Baseline dài hơn và experiment |
| Hiển thị nhiều chữ số thập phân cho số provisional | Chính xác giả | Chặn KPI final, làm tròn phù hợp |
| Dùng binomial CI cho requests/session có multiple requests | Sai giả định Bernoulli | Phương pháp theo metric/grain |
| Sample hai users, ratio 100% không chú thích | Không chắc và có thể lộ dữ liệu | Counts/uncertainty/privacy suppression |
| Source optional lỗi làm tắt cả trang | Chặn những KPI không phụ thuộc | Dependency map từng card |
| Source required invalid mà vẫn tính | Hướng quyết định sai | BLOCK card có explanation |
| Restatement không gắn old/new/as-of | Không tái hiện được báo cáo trước | Snapshot version và change log |
| Export mất caveat/filters | Báo cáo bị hiểu sai ngữ cảnh | Nhúng metadata/definition/status |
| Cảnh báo chỉ màu đỏ | Accessibility và độ nhận biết thấp | Text label + icon/shape/caption |
| Một banner chung không nêu card bị ảnh hưởng | Không giúp hành động | Impact mapping và owner |
| Tự hứa ETA khôi phục khi owner chưa xác nhận | Hứa không có căn cứ | Chỉ ETA đã xác minh |
| Source vừa final thì chắc hiểu nguyên nhân biến động | Finality ≠ causal evidence | Caveats, đối chứng, kiểm định |
| Không phân quyền vì chart chỉ là tổng số | Small-cell re-identification | Access control/suppression |

### 21.1. Ba cách diễn đạt kết luận

**Sai:** “Request rate ngày 14/12 giảm còn 6% vì thay đổi giao diện, cần rollback.”

**Chưa đủ:** “Dữ liệu đang trễ.”

**Đúng với snapshot:** “Ngày **14/12 chưa thể công bố request rate final** vì requests PARTIAL và trễ SLA ba giờ. Ngày final mới nhất là **13/12, 8% (112/1.400)**, thấp hơn ngày 12/12 hai điểm phần trăm. Đây là chênh mô tả; cần kiểm tra traffic mix, inventory, seasonality và logs trước khi quy nguyên nhân hoặc thay đổi sản phẩm.”

### 21.2. Một card ngắn nhưng đầy đủ

~~~text
Qualified request rate — 13 Dec 2026
8.0%   (112 qualified requests / 1,400 eligible sessions)
Final through: 13 Dec
Definition: requests per session, NOT booking conversion
As-of: 15 Dec 2026 09:00 +07
Dec 14 blocked: requests partial / LATE by 3h
Next: Data Engineering verifies missing request partitions
~~~

Nếu diện tích hẹp, giữ **giá trị, ngày cuối đủ nguồn, trạng thái ảnh hưởng quyết định**, rồi cho mở định nghĩa/runbook để đọc sâu. Không hy sinh cảnh báo quan trọng chỉ để chứa thêm một biểu đồ.

## 22. Bài tập độc lập: freshness, metric contract và sự cố backfill

*Bài tập này độc lập với case 08–14/12 ở trên. Không cộng số liệu hai case. Tất cả là dữ liệu giả định.*

### Phần A — Snapshot khác, lúc 20/12/2026 10:00 +07

Một dashboard được chụp lúc **20/12/2026 10:00 +07**, timezone **Asia/Ho_Chi_Minh**. Hợp đồng nguồn:
- Sessions ngày D complete trước **03:00 ngày D+1**.
- Qualified requests ngày D complete trước **06:00 ngày D+1**.
- Completed bookings theo ngày hoàn tất chỉ mature tại **00:00 ngày D+3**.
- Tất cả các ngày 15–19/12 đủ điều kiện. Nguồn đã FINAL được giả định QA đầy đủ.

**Metadata:**

| Source | Last ingestion | Last complete date | Expected complete at as-of |
| --- | --- | --- | --- |
| **Sessions** | **20/12 09:55** | **19/12** | **19/12** |
| **Requests** | **20/12 09:50** | **18/12** | **19/12** |
| **Bookings** | **20/12 09:40** | **17/12** | **17/12** |

**Số liệu:**

| Date | Sessions FINAL | Requests observed | Booking completions | Request status | Booking status |
| --- | ---: | ---: | ---: | --- | --- |
| **15/12** | **800** | **80** | **70** | FINAL | FINAL |
| **16/12** | **1.000** | **90** | **76** | FINAL | FINAL |
| **17/12** | **900** | **99** | **82** | FINAL | FINAL |
| **18/12** | **1.100** | **110** | **Chưa chốt** | FINAL | PENDING_MATURITY |
| **19/12** | **1.200** | **60 tạm thời** | **Chưa chốt** | **PARTIAL / LATE** | PENDING_MATURITY |

`RequestRate_d` = qualified requests tạo ngày D / eligible sessions ngày D, chỉ khi cả nguồn đều final. `CompletedBookings_d` là số theo **ngày hoàn tất**, không phải request-cohort conversion.

**Câu hỏi A:**

1. Tính ingestion age theo phút của ba nguồn lúc 10:00.
2. Requests của ngày 19/12 đã quá deadline bao lâu?
3. Gắn trạng thái ON_SCHEDULE/LATE/PENDING_MATURITY cho từng nguồn và ngày.
4. Request rate ngày 17/12 là bao nhiêu?
5. Request rate ngày 18/12 là bao nhiêu?
6. Chênh ngày18 so17 là bao nhiêu **điểm phần trăm** và bao nhiêu **% tương đối**?
7. Có được công bố rate cuối cùng ngày19 bằng \(60/1200=5\%\) không?
8. Latest complete day cho request-rate KPI là ngày nào?
9. Trong date selection 15–19/12 có bao nhiêu ngày đủ nguồn để tính rate?
10. Tính tổng sessions/requests **chỉ trên ngày đủ nguồn**.
11. Tính ratio of sums cho các ngày complete, làm tròn hai chữ số phần trăm.
12. Tính trung bình không trọng số của bốn tỷ lệ ngày. Vì sao khác pooled rate?
13. Tổng completed bookings đã FINAL theo completion date là bao nhiêu?
14. Có được dùng tổng bookings chia requests cùng mấy ngày để gọi request-cohort conversion không?
15. Nếu sếp cần **full 5-day request rate 15–19/12**, dashboard phải làm gì?
16. Viết ba dòng tooltip tối thiểu cho card request rate cuối cùng.

### Phần B — Sau khi sửa nguồn

Đây là **kịch bản giả định sau snapshot**, không phải số đã biết lúc 10:00 ngày20/12. Data Engineering xác nhận requests **19/12 là 120 final** thay vì 60 provisional. Sessions ngày19 vẫn 1.200; không số nào khác đổi.

17. Request rate final ngày19/12 là bao nhiêu?
18. Tính pooled rate đầy đủ 15–19/12 sau backfill.
19. Nếu ai đó đã dùng 60 provisional để tính full-five-day rate, họ sẽ báo sai bao nhiêu %?
20. Có cần cập nhật snapshot/version và change log không? Nên lưu gì?
21. Giải thích vì sao “ngày19 rate còn5% nên rollback” là quyết định sai.
22. Nếu bookings ngày18 vẫn PENDING_MATURITY, có được nói booking source stale không?

### Phần C — Metric definition và giới hạn đọc số

Một bảng khác, **không gộp với phần A/B**, có số liệu đã chốt:
- **500 eligible sessions**.
- **60 qualified request events**.
- **200 eligible unique users**.
- **45 unique users** tạo ít nhất một request.
- **50 completed bookings** theo completion date, có thể đến từ request các ngày khác.
- Một session có thể tạo nhiều requests.

**Câu hỏi C:**

23. Tính qualified requests per session, ghi đúng unit.
24. Tính requesting users / eligible unique users.
25. Tại sao không được gọi \(50/60\) là request-cohort booking conversion?
26. Khi session metric chuyển từ v1 sang v2 còn requests không đổi, phải làm gì với so sánh trend?
27. Nếu filter market B có latest complete date lùi hai ngày so toàn quốc, UI đổi như thế nào?
28. Một segment chỉ có hai users, conversion 100%; vì sao có thể phải suppress?
29. Nêu ít nhất hai loại uncertainty khác nhau.
30. Viết đoạn 5–7 câu phân biệt source status, metric definition và giới hạn nhân quả.

**Câu hỏi thiết kế:**

31. Thiết kế alert khi requests quá SLA nhưng last ingestion chỉ mới 10 phút.
32. Nêu ba acceptance tests để người xem không nhầm provisional với final.
33. Nguồn optional lỗi có nên BLOCK một KPI không phụ thuộc nguồn đó?
34. Nêu bốn trường metadata cần có trong CSV/PDF export.
35. Nếu muốn kết luận chênh request rate là tác động của một release, cần phương pháp nào ngoài biểu đồ hai ngày?

**Tự giải trước khi đọc lời giải.** Cẩn thận phân biệt ingestion mới, source complete, maturity, tỷ lệ gộp, số tạm và bằng chứng nhân quả.


## 23. Lời giải tự đối chiếu và lý do

### Phần A — Trạng thái nguồn và các phép tính

**1. Ingestion age lúc 20/12 10:00 +07:**
- Sessions last ingestion 09:55 → **5 phút**.
- Requests last ingestion 09:50 → **10 phút**.
- Bookings last ingestion 09:40 → **20 phút**.

Đây là **tuổi bản ghi đến gần nhất**, chưa kết luận finality.

**2. Requests ngày19/12 overdue:**

Deadline ngày19 là **20/12 06:00**. Tại 10:00:

\[
Overdue
=10{:}00-06{:}00
=\boxed{4\text{ giờ}=240\text{ phút}}.
\]

Đáng chú ý, requests ingest gần nhất 10 phút trước nhưng vẫn **LATE 240 phút**, minh họa vì sao dashboard phải dùng **latest complete + deadline** thay vì ingestion time.

**3. Trạng thái:**

| Source | Expected | Last complete | Đánh giá |
| --- | --- | --- | --- |
| Sessions | 19/12 | 19/12 | **ON_SCHEDULE** |
| Requests | 19/12 | 18/12 | **LATE / PARTIAL** |
| Bookings | 17/12 | 17/12 | **ON_SCHEDULE** |

Booking hoàn tất theo completion-date ngày18–19/12 vẫn **PENDING_MATURITY**, không phải zero hay lỗi nguồn. Ngày18 cần đến **21/12 00:00** để đủ 48 giờ sau ngày, ngày19 cần đến **22/12 00:00**, nếu các điều kiện QA khác cũng pass.

**4. Request rate ngày17/12:**

\[
Rate_{17}
=\frac{99}{900}
=\boxed{11\%}.
\]

**5. Request rate ngày18/12:**

\[
Rate_{18}
=\frac{110}{1100}
=\boxed{10\%}.
\]

**6. Chênh ngày18 so17:**

\[
RD =10\%-11\%
=\boxed{-1\text{ điểm phần trăm}}.
\]

\[
RelativeChange
=\frac{10\%-11\%}{11\%}
\approx\boxed{-9,09\%}.
\]

Nên ghi rõ **−1 pp** và **−9,09% tương đối**, không chỉ ghi “giảm một phần trăm” gây nhập nhằng.

**7.** Không. Mặc dù:

\[
60/1200=5\%,
\]

60 mới là **requests provisional** ngày19; thiếu source completeness. Card request rate ngày19 phải **N/A — requests PARTIAL/LATE**, không vẽ 5% như một điểm final.

**8.** Ngày cuối cùng cả sessions và requests đã complete là **18/12/2026**, vì requests chỉ complete đến ngày đó.

**9.** Có **4/5 ngày đủ nguồn**: 15,16,17,18/12. Ngày19 thiếu request source.

**10. Tổng số trên bốn ngày valid:**

\[
Sessions=800+1000+900+1100
=\boxed{3800}.
\]

\[
Requests=80+90+99+110
=\boxed{379}.
\]

**11. Pooled rate:**

\[
PooledRate_{\mathrm{15-18}}
=
\frac{379}{3800}
\approx\boxed{9,97\%}.
\]

Nhãn đúng: “Request rate 15–18/12 — 4/5 ngày final trong selection 15–19/12”. Không gọi đơn giản “full five-day rate”.

**12. Trung bình không trọng số:**

\[
\bar r_{\mathrm{daily}}
=\frac{10\%+9\%+11\%+10\%}{4}
=\boxed{10\%}.
\]

Nó khác pooled rate khoảng **0,03 điểm phần trăm** sau làm tròn. Pooled rate cho mỗi session trọng số ngang nhau; trung bình ngày cho mỗi ngày trọng số ngang nhau. Các ngày có số sessions không bằng nhau.

**13. Completed bookings final 15–17/12:**

\[
70+76+82
=\boxed{228}.
\]

Đây là **228 booking hoàn tất theo completion dates** trên ba ngày final, không phải full five-day bookings.

**14.** Không. Booking count theo **ngày hoàn tất** có thể đến từ requests tạo trước đó; requests theo **ngày tạo**. Chia hai tổng không đo tỷ lệ chuyển đổi từ cùng cohort. Cần canonical linkage request→booking, policy outcome window và maturity.

**15.** Nếu yêu cầu là **full 15–19/12**, dashboard phải đánh dấu **BLOCKED/NOT_FINAL**, chỉ có thể cung cấp bản 15–18/12 (4/5 ngày) **nếu người xem chấp nhận phạm vi được ghi rõ**. Không silently loại ngày19 rồi giữ tên full five-day.

**16. Tooltip mẫu:**

~~~text
Qualified requests per eligible session — FINAL through 18/12
10.0% on 18/12 = 110 requests / 1,100 eligible sessions
19/12 unavailable: requests PARTIAL and LATE 4h; as-of 20/12 10:00 +07
~~~

Nếu có chỗ, thêm metric version, owner, data-quality incident link và lưu ý “không phải conversion theo người”.

### Phần B — Backfill và độ thay đổi kết luận

**17. Sau backfill:**

\[
Rate_{19,\ final}
=\frac{120}{1200}
=\boxed{10\%}.
\]

Đây là dữ kiện **chỉ biết ở snapshot hậu kiểm**, không được quay lại gán cho snapshot ban đầu 10:00 ngày20 khi sources còn PARTIAL.

**18. Full five-day pooled rate sau khi đủ nguồn:**

\[
Sessions_{15-19}
=3800+1200
=\boxed{5000}.
\]

\[
Requests_{15-19}
=379+120
=\boxed{499}.
\]

\[
Rate_{\mathrm{full}}
=\frac{499}{5000}
=\boxed{9,98\%}.
\]

**19. Nếu dùng sai 60 provisional:**

\[
Requests_{\mathrm{wrong}}=379+60=439.
\]

\[
Rate_{\mathrm{wrong}}
=\frac{439}{5000}
=\boxed{8,78\%}.
\]

Chênh:

\[
9,98\%-8,78\%
=\boxed{1,20\text{ điểm phần trăm}}.
\]

Kết luận vận hành có thể khác hẳn: rate cuối 19/12 là 10%, chứ không phải “rơi xuống 5%”. Bài toán cho thấy **sai lệch do dữ liệu thiếu có thể lớn hơn biến động thật**.

**20.** Cần ghi:
- `old_snapshot_as_of` và `new_snapshot_as_of`.
- `source_name`, `affected_date`, market/filter.
- `old_provisional_value=60`, `new_final_value=120`.
- `completeness_status` và bản ghi reconciliation.
- `metric_definition_version` không đổi hay đã đổi.
- `reason`, người xử lý, thời điểm pass QA.
- `affected_cards/reports` và communication/incident ID.
- Quyết định cũ có cần được đánh giá lại không.

**21.** Kết luận rollback dựa trên 5% **chưa final** là sai. Nguồn đã trễ và thiếu nên 5% là phép tính từ partial count, không phải business KPI. Chỉ khi nguồn chốt (rate10%) mới có thể mô tả ngày19, còn muốn quy về release vẫn cần đối chứng, seasonality và bằng chứng nhân quả.

**22.** Không. Bookings ngày18 chưa đến **00:00 ngày21/12**, vẫn trong maturity window. `bookings latest_complete=17/12` là **ON_SCHEDULE** lúc 20/12 10:00, không stale.

### Phần C — Metric semantics và giới hạn

**23. Requests per session:**

\[
\frac{60}{500}
=\boxed{0,12\text{ requests/session}}
=\boxed{12\%\text{ nếu trình bày dạng phần trăm}}.
\]

Đây là **tần suất request events trên session**, không nhất thiết xác suất session có request nếu một session sinh nhiều requests.

**24. Requesting user conversion:**

\[
\frac{45}{200}
=\boxed{22,5\%\text{ eligible users tạo ≥1 request}}.
\]

Khác 12% requests/session vì tử số, mẫu số và grain khác.

**25.** Không. \(50/60\approx83,33\%\) là số học của **50 booking completions by completion date** và **60 request events by creation date**; chưa có canonical cohort linkage. Booking ngày đó có thể đến từ request trước, trong khi nhiều request ngày đó chưa có thời gian hoàn tất. Không gọi đây là booking conversion.

**26.** Khi session metric đổi v1→v2:
- Báo ngày hiệu lực, định nghĩa cũ/mới.
- Kiểm tra thay đổi denominator.
- Có thể backfill toàn chuỗi theo v2, hoặc phân đoạn chart có annotation.
- Không so chênh trước/sau như product effect khi metrics không comparable.
- Version metric vào export, alert và dashboard snapshots.

**27.** Freshness phải **đổi theo filter market B**; latest complete business date, quality status, denominator và impacted cards tính lại trên market B. Badge xanh all-market không có giá trị chứng nhận cho partition B.

**28.** Tỷ lệ 100% của **2 users** rất bất ổn thống kê và có nguy cơ tái nhận dạng. Cần hiển thị \(2/2\) theo quyền hạn hoặc suppress/nâng grain theo ngưỡng disclosure policy của tổ chức; không công khai chỉ vì source complete.

**29.** Ít nhất:
- **Độ bất định do dữ liệu chưa đầy đủ/measurement error:** Source partial, stale, bot filtering, missing users.
- **Độ bất định thống kê:** Sample variability, small n, model uncertainty/forecast interval khi phù hợp.
- **Độ bất định nhân quả:** Không biết một thay đổi sản phẩm có gây chênh metric không.
- **Độ bất định định nghĩa:** Metric v1/v2 hoặc eligibility chưa thống nhất.

Các loại này cần **nhãn và phương pháp kiểm tra khác nhau**; không gộp thành “95% confidence” tùy tiện.

**30. Đoạn diễn giải mẫu:**

> “Dashboard được chốt **20/12/2026 lúc 10:00 (+07)**. Sessions đã hoàn chỉnh đến **19/12**, trong khi requests chỉ hoàn chỉnh đến **18/12** và đã trễ SLA **4 giờ** đối với ngày19. Vì vậy, request rate final mới nhất là **10% ngày18 (110/1.100)**; 60 requests đang nạp ngày19 không đủ điều kiện tạo KPI ngày19. Bookings theo completion date đã final đến **17/12** với tổng **228** trên ngày15–17 và không đo cùng cohort requests. Trên bốn ngày đủ nguồn, pooled request rate là **379/3.800≈9,97%**, không đại diện một full five-day KPI. Độ trễ dữ liệu và khác biệt định nghĩa khiến chúng tôi chưa đủ cơ sở kết luận funnel suy giảm do release; cần khôi phục requests, đối soát nguồn và phân tích thêm bối cảnh trước khi can thiệp.”

### Phần thiết kế — Trả lời 31–35

**31. Alert kiểm tra freshness đúng:**

~~~text
IF as_of > requests_day_deadline
   AND NOT (requests_day_complete AND QA_passed):
    STATUS = LATE / PARTIAL
    OVERDUE = as_of - deadline
    BLOCK affected request-rate cards for this day
    INCLUDE latest_complete_date and source owner
    DO NOT treat recent ingestion as completeness
ELSE:
    USE source-contract-specific status
~~~

Có thể gửi on-call và ghi incident theo severity. Không cần alert với booking chưa tới maturity deadline.

**32. Ba acceptance tests:**
- Ngày sessions FINAL nhưng requests PARTIAL → KPI request rate hiển thị **N/A**, không 5%.
- Tooltips/exports chứa **provisional** và as-of, không copy raw60 thành final.
- Trend không nối đường final xuyên ngày19; filtering và aggregation phải giữ quality status.

Có thể thêm test true zero và version change.

**33.** Không nên block KPI **không phụ thuộc** nguồn optional nếu dữ liệu required hoàn chỉnh; có thể hiển thị cảnh báo context optional để không nhầm rằng mọi feature đều sẵn. Nếu nguồn optional thực ra có ảnh hưởng logic metric, cần nâng nó thành **required dependency** và test lại.

**34. Metadata export tối thiểu:**
- `dashboard_as_of`/`report_generated_at`.
- `latest_complete_business_date` và `quality_status`.
- `metric_definition_version`.
- `filters`/`time_zone`/`date_range`.
- Ngoài ra nên có source lineage, owner, restatement reference và provisional caveat.

**35.** Cần:
- QA nguồn đúng ngày, same metric definitions và no missing.
- Historical baseline nhiều ngày/tuần theo mùa vụ và context.
- Kiểm tra thay đổi traffic, campaign, market, availability.
- Nếu muốn **nhân quả do release**, dùng A/B randomized hoặc causal design phù hợp assumptions; không chỉ so trước/sau hai ngày.
- Kèm guardrails và uncertainty.

### Bảng tự đối chiếu nhanh

| Đại lượng | Đáp án |
| --- | --- |
| Ingestion age sessions/requests/bookings | **5 / 10 / 20 phút** |
| Requests deadline overdue | **4 giờ = 240 phút** |
| Latest complete rate day | **18/12** |
| Request rate 17 và 18 | **11% và 10%** |
| Chênh ngày18 so17 | **−1 pp; −9,09% tương đối** |
| Ngày19 từ số tạm | **5% về số học, không phải final KPI** |
| Rate-complete days | **4/5** |
| Sessions và requests trên ngày valid | **3.800 và 379** |
| Pooled request rate valid | **9,97%** |
| Unweighted mean daily rate | **10,00%** |
| Booking completions final 15–17 | **228** |
| Request final sau backfill ngày19 | **120** |
| Request rate ngày19 sau backfill | **10%** |
| Full pooled 15–19 sau backfill | **499/5.000=9,98%** |
| Wrong provisional full pooled | **439/5.000=8,78%** |
| Chênh đúng và sai do dữ liệu partial | **1,20 pp** |
| Qualified requests per session độc lập | **60/500=12%** |
| Requesting users / eligible users | **45/200=22,5%** |
| Booking conversion \(50/60\) | **Không hợp lệ do lệch cohort** |

**Điểm rút ra:** Timestamp ingest mới có thể đi cùng dữ liệu còn quá hạn; nguồn booking có vẻ cũ nhưng đúng maturity; và một số provisional nếu bị coi là final có thể đổi hẳn quyết định. Định nghĩa metric, phạm vi kỳ hoàn chỉnh và giới hạn suy luận phải được trình bày **ngay bên cạnh số liệu**.


## 24. Checklist phát hành dashboard có thể tin cậy và có giới hạn diễn giải rõ

### A. Câu hỏi quyết định và đối tượng người xem

- [ ] Dashboard có câu hỏi và **quyết định cần hỗ trợ** rõ, không chỉ bố trí biểu đồ.
- [ ] Biết đối tượng xem: analyst, operations, manager, finance hay external partner.
- [ ] Nêu mức dữ liệu nào đủ để **theo dõi**, mức nào đủ để **ra quyết định**.
- [ ] Có danh sách những metric thật sự quan trọng, không làm mờ chúng bằng quá nhiều chỉ số.
- [ ] Một card có thể gắn status riêng thay vì chỉ một màu toàn trang.
- [ ] Có owner của metric, owner nguồn và người quyết định.
- [ ] Các hành động có rủi ro cao cần thêm xác minh, không tự lấy alert làm kết luận.
- [ ] Có hướng dẫn hành động khi nguồn thiếu/trễ và cách liên hệ owner.

### B. Mốc thời gian và độ mới

- [ ] Có `dashboard_as_of` rõ timezone.
- [ ] Phân biệt browser refresh, query/cache refresh và `source_as_of`.
- [ ] Có `last_ingested_at` để chẩn đoán nhưng không dùng một mình chứng nhận finality.
- [ ] Có event-time watermark với semantics và allowed-lateness policy.
- [ ] Có **latest complete business date** dựa trên evidence source.
- [ ] Có cadence, deadline, holiday calendar theo từng nguồn.
- [ ] Có finality/maturity window cho booking, revenue, retention, refunds và experiment outcomes.
- [ ] Có kiểm tra mốc deadline đã đến hay chưa trước khi gắn LATE.
- [ ] Mốc business date dùng timezone địa phương với ranh giới \([start,end)\).
- [ ] Có kế hoạch xử lý đa múi giờ/DST nếu cần.
- [ ] Có trạng thái riêng **ON_SCHEDULE, PARTIAL, LATE, PENDING_MATURITY, INVALID, UNKNOWN, NOT_ELIGIBLE**.
- [ ] Gắn `RESTATED`/snapshot version cho dữ liệu đã sửa.
- [ ] Ngày hoặc partition thiếu không được tự đổi thành zero.
- [ ] Verified zero không bị tự xóa vì nhìn như một anomaly.
- [ ] Số cuối cùng chỉ được công bố khi completeness và reconciliation pass.
- [ ] Filter market/channel/segment làm tính lại quality và latest complete đúng slice.
- [ ] Ingestion mới không che deadline đã quá hạn.

### C. Metric contract và lineage

- [ ] Mỗi card có `metric_id` và `definition_version`.
- [ ] Tên chỉ số nêu đúng tử số, mẫu số/đơn vị, không lạm dụng “conversion”.
- [ ] Grain market/day, user/cohort, session/event được xác định.
- [ ] Có business eligibility, exclusions, dedup keys và denominator policy.
- [ ] Cửa sổ đo, observation lag, cohort finality và timezone đồng nhất.
- [ ] Chỉ JOIN các nguồn cùng grain hoặc aggregate/dedup trước khi JOIN.
- [ ] Có owner metric và source lineage với quyền xem phù hợp.
- [ ] Dashboard nêu aggregation là **ratio of sums** hay mean of daily ratios.
- [ ] Denominator bằng 0 hoặc unknown được xử lý N/A, không dùng 0/0=0.
- [ ] Nếu một session sinh nhiều requests, không gọi requests/session là xác suất chuyển đổi theo session.
- [ ] Completion-date bookings không bị dùng như request-cohort outcome không liên kết.
- [ ] Metric v1/v2 có annotation, backfill hoặc tách chuỗi để không so sai.
- [ ] Tooltips đủ nội dung để người không biết SQL hiểu được metric.
- [ ] Có link drilldown để đọc chi tiết logic/source nếu được cấp quyền.

### D. Chất lượng và kiểm toán

- [ ] Kiểm tra expected partitions với arrived partitions.
- [ ] Có manifest, schema, volume và null/duplicate checks.
- [ ] Có reconciliation nguồn canonical, không chỉ dựa vào row count.
- [ ] Có kiểm tra timezone và sai đơn vị phần trăm/tiền.
- [ ] Có kiểm tra fanout hoặc row-loss sau JOIN.
- [ ] Có nguồn calendar/market eligibility độc lập với event counts.
- [ ] DQ incidents có ID, owner, trạng thái và phạm vi ảnh hưởng.
- [ ] Có runbook phát hiện, triage, backfill, idempotence và validation.
- [ ] Chỉ nâng final khi đã qua required checks.
- [ ] Source invalid có khả năng BLOCK các KPI phụ thuộc.
- [ ] Optional source lỗi không làm hỏng những card không phụ thuộc.
- [ ] Historical restatement có old/new/as-of/version và thông báo cần thiết.
- [ ] Export được tái hiện theo snapshot được lưu.
- [ ] Chất lượng nguồn bị theo dõi cả theo market/segment, không chỉ aggregate.

### E. Thể hiện dữ liệu trên giao diện

- [ ] Người xem nhìn 3 giây là biết ngày final gần nhất của card chính.
- [ ] Banner cảnh báo nêu **điều gì sai, KPI nào ảnh hưởng, không nên làm gì và ai xử lý**.
- [ ] Các giá trị provisional không được xem giống finalized values.
- [ ] Biểu đồ có gap hoặc pattern rõ tại ngày thiếu/invalid.
- [ ] Không impute/forward-fill vô cớ để tạo đường xu hướng liên tục.
- [ ] Ngày kỳ vọng chưa tới deadline có trạng thái PENDING chứ không đỏ “lỗi”.
- [ ] Một đoạn 6/7 ngày final không được ghi tên “full 7-day metric”.
- [ ] Có counts/numerators/denominators bên cạnh tỷ lệ quan trọng.
- [ ] Hiệu số **điểm phần trăm** khác thay đổi **% tương đối** được ghi đúng.
- [ ] Có chú thích ngày campaign/metric definition change khi cần.
- [ ] Cảnh báo được hỗ trợ bằng text/shape, không chỉ màu.
- [ ] Không dùng trục tung/dual-axis dễ khiến người đọc phóng đại tương quan.
- [ ] Có unit, date range, timezone, active filters và version cạnh chart.
- [ ] Tooltip không giấu caveat cấp blocker.
- [ ] Trạng thái đúng vẫn hiện khi screenshot/export/file chia sẻ.
- [ ] Nhóm có sample nhỏ có privacy suppression theo chính sách.

### F. Giới hạn diễn giải và độ bất định

- [ ] Phân biệt **mô tả, dự báo và kết luận nhân quả**.
- [ ] Không quy UX release gây thay đổi chỉ từ hai ngày KPI.
- [ ] Có xem seasonality, weekday, traffic mix và market composition.
- [ ] Chỉ dùng dữ liệu complete, same metric version khi so trends.
- [ ] Có xem data missingness có tập trung ở nhóm quan trọng không.
- [ ] Không nói tỷ lệ của sample nhỏ là ước lượng chính xác toàn population.
- [ ] Không dùng CI/statistics trái giả định metric, ví dụ binomial cho request count/session có nhiều events.
- [ ] Phân biệt statistical uncertainty, measurement uncertainty và causal uncertainty.
- [ ] Có baseline và guardrails cho các quyết định quan trọng.
- [ ] Kiểm tra outcomes đủ maturity khi đánh giá experiments/retention.
- [ ] Nếu có causal recommendation, có experiment hoặc thiết kế quan sát với assumptions rõ.
- [ ] Không suy từ dashboard khác grain rằng hai số có cùng cohort.
- [ ] Giới hạn quan sát được ghi ngay dưới kết luận có rủi ro cao.

### G. Phát hành, giám sát và phối hợp

- [ ] Có bộ test T01–T15 và kiểm tra với người dùng dashboard.
- [ ] QA nguồn và kiểm tra hiển thị sau khi đổi filters.
- [ ] Có PASS/WARN/BLOCK dựa trên data readiness và decision risk.
- [ ] Có ngưỡng cảnh báo severity theo owner và impact.
- [ ] Không hứa ETA nếu chưa được xác nhận.
- [ ] Có đường escalation và trách nhiệm rõ.
- [ ] Có kế hoạch sửa/khôi phục data mà không tạo duplicate records.
- [ ] Có version cho dashboard logic, metric definition và source snapshot.
- [ ] Có so sánh trước/sau backfill và stakeholder communication.
- [ ] Người quyết định biết phải xem lại kết luận cũ khi số đã restate.
- [ ] Monitoring có both technical SLA và real business usage/errors.
- [ ] Dữ liệu và quyền truy cập được tuân thủ trong cả dashboard lẫn export.

### Ghi nhớ cốt lõi

Một dashboard đủ tin cậy trả lời được **ba câu hỏi bên cạnh mỗi con số**:

**1. “Đây là số đã hoàn chỉnh của kỳ nào?”** → Ngày cuối complete, as-of, nguồn bắt buộc, maturity và status.

**2. “Số này thực sự đo điều gì?”** → Tên có đơn vị, tử số, mẫu số, grain, window, filtering và metric version.

**3. “Từ số này được kết luận gì, chưa được kết luận gì?”** → Phạm vi dữ liệu, bất định, confounding, đúng cohort, yêu cầu kiểm chứng và quyết định tiếp theo.

Trong **DATA_ANALYTICS**, dashboard không chỉ hiển thị kết quả SQL hoặc biểu đồ Python/R. Nó là **lớp kiểm soát chất lượng và truyền đạt căn cứ ra quyết định**. Khi một nguồn chậm, hãy hiện rõ phần thiếu; khi định nghĩa thay đổi, hãy giữ provenance; khi bằng chứng mới dừng ở chênh lệch mô tả, hãy nêu giới hạn thay vì khẳng định nguyên nhân. **Độ mới dữ liệu, định nghĩa chỉ số và giới hạn diễn giải là thành phần của chính kết quả phân tích — không phải ghi chú có cũng được, không có cũng được.**
