# Điều tra bất thường chỉ số và phân biệt lỗi dữ liệu với thay đổi thực

> **Chương:** Dự án thực hành  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Bối cảnh dự án

Dashboard vận hành của một nền tảng cho thuê hiển thị tỷ lệ hủy booking tăng mạnh. Nhóm kinh doanh muốn biết đây là thay đổi thật trong hành vi vận hành hay do lỗi tracking, pipeline hoặc định nghĩa metric.

Một kết luận vội vàng có thể dẫn tới hành động sai:
- Nếu chỉ là duplicate event, đội vận hành có thể bị yêu cầu xử lý một vấn đề không tồn tại.
- Nếu là thay đổi thực nhưng bị coi là lỗi dữ liệu, doanh nghiệp có thể bỏ lỡ sự cố nguồn cung hoặc chất lượng dịch vụ.
- Nếu vừa có thay đổi thực vừa có lỗi pipeline, chỉ sửa một phía sẽ vẫn để lại báo cáo sai.

Dự án này hướng dẫn một cuộc điều tra có thể tái lập: xác nhận tín hiệu, kiểm tra cách đo, đối chiếu nguồn độc lập, phân rã theo nhóm, kiểm tra nguyên nhân và đưa ra khuyến nghị theo mức bằng chứng.

**Dữ kiện giả định của bài thực hành:**
- Metric: tỷ lệ booking bị hủy trong vòng 7 ngày kể từ lúc tạo.
- Kỳ nền: một tuần đã trưởng thành đầy đủ, có 1.000 booking đủ điều kiện và 80 booking hủy.
- Kỳ bất thường: một tuần tiếp theo đã trưởng thành đầy đủ, có 1.000 booking đủ điều kiện và 140 booking hủy duy nhất.
- Dashboard đầu tiên hiển thị 16% cho kỳ bất thường.
- Đối chiếu bảng sự kiện cho thấy có 160 dòng cancellation event, trong đó 20 dòng là bản ghi lặp của event đã có.
- Khi đếm booking duy nhất từ trạng thái chuẩn, tỷ lệ hủy là 14%.

Các con số chỉ phục vụ học tập, không mô tả dữ liệu thực của bất kỳ doanh nghiệp nào. Câu hỏi chính là: tại sao dashboard hiển thị 16%, và trong 14% đã xác nhận có bao nhiêu phần là thay đổi thực?

## 2. Kết quả cần bàn giao

Một analyst hoàn thành dự án cần tạo được các đầu ra sau:

1. Định nghĩa metric và đơn vị quan sát.
2. Bản ghi nhận bất thường có thời điểm phát hiện và phạm vi ảnh hưởng.
3. Kiểm tra chất lượng dữ liệu, freshness, duplicate và schema.
4. Đối chiếu dashboard với nguồn dữ liệu độc lập.
5. Phân tích theo thời gian, khu vực, kênh và lý do hủy.
6. Ước lượng mức thay đổi cùng bất định.
7. Phân biệt phát hiện đã xác nhận, giả thuyết và điều chưa biết.
8. Kết luận phần nào do lỗi đo lường, phần nào là thay đổi thực.
9. Đề xuất sửa pipeline hoặc hành động vận hành có owner.
10. Kế hoạch theo dõi để xác nhận metric sau sửa.

Không phải mọi cuộc điều tra đều kết thúc bằng một nguyên nhân duy nhất. Có thể có nhiều vấn đề đồng thời hoặc chưa đủ bằng chứng để phân loại.

## 3. Định nghĩa metric trước khi điều tra

Tỷ lệ hủy cần có numerator, denominator, grain, cohort và cửa sổ quan sát rõ ràng.

Trong dự án này:

\[
Cancellation\ Rate =
\frac{\text{Số booking đủ điều kiện bị hủy trong 7 ngày}}
{\text{Số booking đủ điều kiện đã trưởng thành}}
\]

- **Đơn vị quan sát:** một booking duy nhất.
- **Numerator:** booking có trạng thái hủy hợp lệ trong 7 ngày sau khi tạo.
- **Denominator:** booking đủ điều kiện, có đủ 7 ngày quan sát.
- **Cohort:** tuần theo ngày tạo booking.
- **Timezone:** giờ Việt Nam theo lịch báo cáo giả định.
- **Grain đầu ra:** tuần, có thể phân nhóm theo khu vực hoặc kênh.
- **Loại trừ:** booking test, booking nội bộ và bản ghi bị xác định là không hợp lệ theo rule đã duyệt.

Không lấy số cancellation event chia cho số booking nếu một booking có thể phát sinh nhiều event. Metric phải đếm booking bị hủy duy nhất, trừ khi mục tiêu là đếm số lần chuyển trạng thái.

## 4. Phân biệt booking cohort với event period

Có hai câu hỏi khác nhau:

- **Cohort view:** booking được tạo trong tuần nào và trong 7 ngày sau đó có bị hủy không?
- **Event-period view:** trong tuần này có bao nhiêu sự kiện hủy được ghi nhận?

Một booking tạo cuối tháng 1 nhưng hủy đầu tháng 2 thuộc cohort tháng 1 trong phân tích cancellation-within-7-days, nhưng event hủy xuất hiện trong tháng 2 trên event-period dashboard.

Không trộn hai cách nhìn trong một tỷ lệ. Nếu so sánh cohort, phải đợi đủ 7 ngày maturity. Nếu báo cáo event period, cần xác định một event hợp lệ có thể lặp hoặc bị đảo hay không.

## 5. Tín hiệu ban đầu: tính lại từ dữ kiện gốc

Từ dữ kiện giả định:

| Kỳ | Booking đủ điều kiện | Booking hủy duy nhất | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Nền | 1.000 | 80 | 8% |
| Bất thường, theo trạng thái chuẩn | 1.000 | 140 | 14% |
| Bất thường, theo số dòng event | 1.000 | 160 | 16% |

Có hai thay đổi khác nhau:
- Tỷ lệ hủy duy nhất tăng 6 điểm phần trăm, từ 8% lên 14%.
- Dashboard đếm event row hiển thị 16%, cao hơn tỷ lệ booking hủy duy nhất 2 điểm phần trăm.

Không nên gọi toàn bộ chênh lệch 8% lên 16% là lỗi dữ liệu. Phần 8% lên 14% là thay đổi cần điều tra ở nghiệp vụ; phần 14% lên 16% là sai lệch đo lường trong ví dụ.

## 6. Bắt đầu bằng kiểm tra định nghĩa và lineage

Trước khi truy vấn, ghi lại:
- Tên metric và phiên bản định nghĩa.
- Dashboard, chart, filter và timezone.
- Source table và transformation model.
- Owner của metric, nguồn và pipeline.
- Lịch refresh và thời điểm dữ liệu mới nhất.
- Cách xử lý duplicate, retry, reversal và late-arriving events.
- Ngày triển khai thay đổi code hoặc schema gần đây.
- Thay đổi về eligibility, status mapping hoặc event taxonomy.

Đọc SQL/logic tạo metric và truy dấu từng trường về nguồn. Không chỉ nhìn biểu đồ cuối cùng. Một thay đổi nhỏ như chuyển từ count distinct booking sang count event rows có thể làm metric tăng dù số booking hủy không đổi.

## 7. Ghi nhận bất thường có thể kiểm tra lại

Tạo incident/analysis record với:
- Anomaly ID.
- Metric, dashboard và link nội bộ nếu có.
- Thời điểm phát hiện, kỳ bị ảnh hưởng.
- Giá trị quan sát, baseline và mức chênh.
- Phạm vi: toàn hệ thống hay một số segment.
- Data snapshot và query version.
- Owner điều tra dữ liệu và owner nghiệp vụ.
- Giả thuyết, bằng chứng ủng hộ/phản bác.
- Trạng thái: mới phát hiện, đang xác minh, xác nhận, đã khắc phục, theo dõi.

Không dùng nhãn “data bug” trước khi kiểm tra. Ban đầu chỉ ghi “anomaly đang điều tra”.

## 8. Xây danh sách giả thuyết theo từng lớp

| Lớp | Giả thuyết | Dấu hiệu cần tìm |
| --- | --- | --- |
| Metric logic | Numerator đếm event thay vì booking | COUNT(*) khác COUNT(DISTINCT booking_id) |
| Event delivery | Retry gửi event lặp | Cùng event ID xuất hiện nhiều lần |
| Ingestion | Backfill hoặc replay | Ingest time tăng nhưng event time cũ |
| Schema/status | Mapping trạng thái thay đổi | Status mới hoặc enum đổi |
| Join | Join one-to-many nhân dòng | Row count tăng sau join |
| Freshness | Một nguồn cập nhật trễ | Dữ liệu thiếu theo source/partition |
| Cohort | Kỳ gần nhất chưa đủ maturity | Booking chưa đủ 7 ngày |
| Mix | Tỷ trọng khu vực/kênh thay đổi | Segment weights thay đổi |
| Operations | Nguồn cung hoặc trải nghiệm xấu đi | Lý do hủy và source records thay đổi |
| External | Ngày lễ, thời tiết, campaign hoặc policy | Mốc sự kiện trùng thời gian |
| Instrumentation | App release thay đổi cách phát event | Chênh lệch theo app version/platform |

Một giả thuyết tốt có thể kiểm tra và có khả năng bị bác bỏ. Tránh viết “có thể do hệ thống” mà không chỉ ra bảng, trường hoặc so sánh cần thực hiện.

## 9. Thứ tự điều tra giúp tiết kiệm thời gian

Đi theo thứ tự từ phép đo đến nguyên nhân:

1. Xác nhận metric, filter, denominator và cohort maturity.
2. Kiểm tra freshness, schema, null, duplicate và row count.
3. Tính lại từ bảng canonical hoặc nguồn độc lập.
4. Đối chiếu transaction/event ID và status history.
5. Phân rã theo ngày, khu vực, kênh, app version và lý do.
6. So với thay đổi release, policy, nguồn cung hoặc chiến dịch.
7. Ước lượng mức thay đổi và uncertainty.
8. Kết luận mức bằng chứng và đề xuất hành động.
9. Sau sửa, chạy backfill/reconciliation và theo dõi metric.

Nếu thấy duplicate rõ ràng, vẫn phải kiểm tra xem tỷ lệ unique booking có thay đổi không. Phát hiện một bug không tự động giải thích mọi bất thường.

## 10. Kiểm tra freshness và completeness

Các câu hỏi cần trả lời:
- Partition mới nhất đã được nạp chưa?
- Số booking trong source có khớp warehouse không?
- Có khu vực hoặc ngày nào chưa có dữ liệu?
- Event time và ingestion time có độ trễ bất thường không?
- Số lượng null của booking ID, status, created_at có tăng không?
- Có schema field mới hoặc đổi kiểu dữ liệu không?
- Pipeline có retry, replay hoặc backfill không?

So sánh số record theo source, ngày và partition. Nếu dữ liệu hiện tại ít hơn thường lệ, tỷ lệ có thể tăng hoặc giảm do numerator và denominator không được cập nhật cùng lúc.

Freshness không chỉ là thời điểm refresh thành công. Cần kiểm tra completeness: một partition có thể được nạp nhưng thiếu một phần sự kiện.

## 11. Kiểm tra duplicate ở đúng grain

Có nhiều loại lặp:
- Lặp event ID do ingest retry.
- Nhiều event hợp lệ cho cùng một booking.
- Nhiều status transition cho cùng một booking.
- Duplicate booking ID do lỗi nguồn.
- Join làm nhân bản dòng.

Chỉ trường hợp lặp cùng một financial/business event mới nên được xem là duplicate theo event identity. Hai event khác ID cho cùng booking có thể là hai lần chuyển trạng thái hợp lệ.

Trong ví dụ, 160 event rows gồm 140 event/booking hủy duy nhất và 20 bản ghi lặp. Cần xác minh 20 dòng lặp có cùng event ID hoặc idempotency key, cùng payload và cùng nguồn hay không.

## 12. Kiểm tra schema và status mapping

Lập bảng mapping trạng thái:
- Trạng thái nguồn.
- Ý nghĩa nghiệp vụ.
- Có tính là cancelled không?
- Có phải trạng thái cuối không?
- Thời điểm hiệu lực.
- Phiên bản mapping.

Một thay đổi từ “cancelled_by_partner” sang enum mới như “partner_unavailable” có thể khiến ETL bỏ sót hoặc đếm nhầm nếu mapping chưa cập nhật.

Không gộp mọi trạng thái chứa chữ “cancel” vào numerator. Cần thống nhất trạng thái cuối cùng và quy tắc xử lý cancellation bị đảo hoặc booking được khôi phục.

## 13. Đối chiếu ba lớp: nguồn, event log và bảng mart

Tối thiểu nên so sánh:
1. **Canonical booking source:** số booking và trạng thái hiện tại/history.
2. **Raw event log:** event ID, event type, event time, ingest time, payload.
3. **Curated analytics mart:** dữ liệu đã transform dùng cho dashboard.

Cần đối chiếu:
- Booking IDs bị hủy ở source có mặt trong mart không?
- Có booking bị hủy trong mart nhưng source không xác nhận không?
- Số event rows và event IDs duy nhất là bao nhiêu?
- Status transition nào tạo numerator?
- Chênh lệch phát sinh ở ingestion hay transformation?

Nếu source và mart cùng dùng một pipeline upstream, chúng không hoàn toàn độc lập. Ghi rõ mức độc lập của bằng chứng.

## 14. Phân tích theo thời gian và điểm bắt đầu thay đổi

Vẽ chuỗi ngày/giờ với:
- Số booking đủ điều kiện.
- Số booking hủy duy nhất.
- Cancellation rate.
- Event row count.
- Duplicate rate.
- Data freshness/lag.

Tìm:
- Bắt đầu thay đổi ở ngày nào?
- Tăng đột ngột một lần hay tăng dần?
- Có thay đổi cùng lúc với deployment hoặc policy không?
- Có chỉ một partition hoặc source bị ảnh hưởng không?
- Sau một ngày có trở về mức cũ không?

Không dùng trung bình toàn tháng nếu một sự cố chỉ xảy ra vài giờ. Chọn độ phân giải phù hợp với cơ chế và volume của metric.

## 15. Phân rã theo segment để tìm nơi phát sinh

Các segment có thể xem:
- Khu vực hoặc thành phố.
- Kênh acquisition.
- Platform/app version.
- Loại tài sản hoặc dịch vụ.
- Khách mới và khách quay lại.
- Đối tác/nhà cung cấp.
- Ngày trong tuần và khung giờ.
- Lý do hủy.

Giữ denominator của từng nhóm. Một nhóm có 5 booking và 2 hủy không nên được so trực tiếp với nhóm 5.000 booking và 200 hủy chỉ bằng tỷ lệ phần trăm.

Không phân nhóm quá sâu nếu có nguy cơ lộ thông tin hoặc sample quá nhỏ. Gộp nhóm theo policy và ghi rõ suppression khi cần.


## 16. Đọc lý do hủy để phân biệt thay đổi vận hành

Giả sử có phân rã lý do hủy từ nguồn trạng thái chuẩn:

| Lý do | Kỳ nền | Kỳ bất thường | Thay đổi |
| --- | ---: | ---: | ---: |
| Đối tác không còn khả dụng | 20 | 80 | +60 |
| Khách thay đổi kế hoạch | 40 | 40 | 0 |
| Vấn đề thanh toán | 20 | 20 | 0 |
| **Tổng booking hủy** | **80** | **140** | **+60** |

Trong ví dụ, toàn bộ mức tăng ròng 60 booking hủy đến từ nhóm “đối tác không còn khả dụng”. Đây là tín hiệu nghiệp vụ cần kiểm tra với đội nguồn cung và đối tác.

Không mặc định lý do hủy được nhập chính xác. Hãy kiểm tra:
- Reason code có thay đổi theo release không?
- Có lý do mới bị map vào nhóm này không?
- Tỷ lệ lý do “unknown/other” có thay đổi không?
- Nhân viên hoặc khách có được yêu cầu chọn lý do khác trước không?
- Có bằng chứng độc lập như partner inventory, lịch bảo trì hoặc log liên hệ không?

Một mã lý do có thể phản ánh cách ghi nhận thay đổi, không nhất thiết nguyên nhân gốc đã thay đổi.

## 17. Tách hiệu ứng volume, rate và composition

Một chỉ số tổng hợp có thể thay đổi vì:
- Số booking đủ điều kiện tăng hoặc giảm.
- Tỷ lệ hủy trong từng nhóm thay đổi.
- Tỷ trọng booking giữa các nhóm thay đổi.
- Định nghĩa eligibility hoặc cohort thay đổi.

Trong dữ kiện chính, denominator đều là 1.000 nên volume không giải thích mức tăng. Nhưng trong thực tế, phải báo cả numerator và denominator.

Nếu tỷ lệ chung tăng, hãy xem:
1. Tỷ lệ trong từng segment.
2. Tỷ trọng của từng segment ở mỗi kỳ.
3. Tỷ lệ tổng theo cơ cấu thực tế.
4. Tỷ lệ chuẩn hóa theo một mix tham chiếu chung.

Nếu chỉ một segment tăng, điều tra segment đó. Nếu tất cả segment cùng tăng, xem thay đổi quy trình hoặc yếu tố chung. Nếu từng segment ổn định nhưng tổng thể đổi, có thể là composition effect.

## 18. Định lượng mức thay đổi và độ bất định

Với hai cohort độc lập trong ví dụ:
- Kỳ nền: 80/1.000 = 8%.
- Kỳ bất thường: 140/1.000 = 14%.
- Chênh lệch: 6 điểm phần trăm.
- Tỷ số tỷ lệ: 14% / 8% = 1,75.

Ước lượng sai số chuẩn gần đúng của chênh lệch hai tỷ lệ độc lập:

\[
SE(\hat p_2-\hat p_1)=
\sqrt{\frac{\hat p_1(1-\hat p_1)}{n_1}+
\frac{\hat p_2(1-\hat p_2)}{n_2}}
\]

Với các số trên, SE xấp xỉ 1,39 điểm phần trăm. Khoảng tin cậy 95% gần đúng cho chênh lệch là:

\[
0,06 \pm 1,96(0,0139)
\]

tức khoảng 3,3 đến 8,7 điểm phần trăm.

Đây là minh họa với giả định mỗi booking độc lập và hai cohort được định nghĩa nhất quán. Nếu nhiều booking thuộc cùng khách hàng hoặc đối tác, các quan sát có thể tương quan; khi đó cần bootstrap/cluster-robust method phù hợp.

## 19. Ý nghĩa thống kê không đồng nghĩa nguyên nhân đã được tìm ra

Một chênh lệch có khoảng tin cậy không chứa 0 cho thấy dữ liệu không phù hợp với giả thuyết hai tỷ lệ bằng nhau dưới các giả định kiểm định. Nó không chứng minh:
- Một release cụ thể gây ra tăng hủy.
- Đối tác là nguyên nhân gốc.
- Thay đổi có tính lâu dài.
- Mọi khu vực đều bị ảnh hưởng như nhau.
- Metric không có lỗi đo lường.

Cần kết hợp kiểm định với:
- Timeline deployment và policy.
- Đối chiếu nguồn độc lập.
- Segment và reason code.
- Bằng chứng vận hành.
- Kiểm tra thay đổi cách thu thập dữ liệu.

Không chạy nhiều kiểm định segment rồi chỉ chọn p-value nhỏ nhất. Nếu phân tích nhiều nhóm, nêu đây là exploratory, cân nhắc multiple comparisons và xác nhận bằng dữ liệu kỳ tiếp theo.

## 20. Dùng baseline phù hợp để phát hiện anomaly

Baseline có thể là:
- Cùng thứ trong tuần của các tuần trước.
- Trung vị rolling 4–8 tuần.
- Seasonal baseline nếu metric có chu kỳ.
- Control limits từ giai đoạn quy trình ổn định.
- Baseline theo segment có đủ lịch sử.

Không so ngày cuối tuần với ngày thường nếu hành vi khác nhau. Không dùng kỳ đang điều tra để tự định nghĩa baseline.

Với chuỗi thời gian, có thể dùng robust z-score:

\[
z_{robust} = \frac{0,6745(x-\operatorname{median}(X))}
{MAD(X)}
\]

MAD là median của độ lệch tuyệt đối quanh median. Nếu MAD bằng 0, không chia cho 0; dùng rule khác hoặc kiểm tra volume nhỏ/metric rời rạc.

Anomaly detector chỉ báo tín hiệu cần điều tra. Nó không tự phân loại lỗi dữ liệu hay nguyên nhân kinh doanh.

## 21. SQL: tính cancellation rate từ cohort booking chuẩn

Ví dụ PostgreSQL. Giả định bảng canonical booking và status history đã được owner xác nhận; booking cần đủ 7 ngày maturity tại thời điểm as-of.

~~~sql
WITH eligible AS (
    SELECT
        b.booking_id,
        b.created_at,
        b.area_group
    FROM core.bookings AS b
    WHERE b.created_at >= $1::timestamptz
      AND b.created_at <  $2::timestamptz
      AND b.created_at <= $3::timestamptz - INTERVAL '7 days'
      AND b.is_test = FALSE
),
cancelled AS (
    SELECT DISTINCT
        e.booking_id
    FROM eligible AS e
    JOIN core.booking_status_history AS s
      ON s.booking_id = e.booking_id
    WHERE s.status = 'cancelled'
      AND s.is_reversed = FALSE
      AND s.event_at >= e.created_at
      AND s.event_at < e.created_at + INTERVAL '7 days'
)
SELECT
    e.area_group,
    COUNT(*) AS eligible_bookings,
    COUNT(c.booking_id) AS cancelled_bookings,
    COUNT(c.booking_id)::numeric
      / NULLIF(COUNT(*), 0) AS cancellation_rate
FROM eligible AS e
LEFT JOIN cancelled AS c
  ON c.booking_id = e.booking_id
GROUP BY e.area_group
ORDER BY e.area_group;
~~~

Lưu ý:
- Ba tham số là cohort start, cohort end và as-of timestamp.
- Query giả định mỗi booking chỉ có một dòng trong bảng canonical.
- Nếu status history có nhiều trạng thái hủy rồi khôi phục, cần xác định state machine và trạng thái hiệu lực theo nghiệp vụ.
- Cohort chỉ gồm booking đã đủ 7 ngày quan sát.
- Nếu cần metric toàn hệ thống, bỏ area_group khỏi SELECT/GROUP BY nhưng vẫn giữ đúng grain.

## 22. SQL: phát hiện event bị lặp

~~~sql
SELECT
    event_id,
    COUNT(*) AS row_count,
    COUNT(DISTINCT booking_id) AS booking_count,
    COUNT(DISTINCT payload_hash) AS payload_versions,
    MIN(ingested_at) AS first_ingested_at,
    MAX(ingested_at) AS last_ingested_at
FROM raw.booking_events
WHERE event_type = 'booking_cancelled'
  AND event_at >= $1::timestamptz
  AND event_at <  $2::timestamptz
GROUP BY event_id
HAVING COUNT(*) > 1
ORDER BY row_count DESC;
~~~

Nếu cùng event ID, booking ID và payload hash xuất hiện nhiều lần nhưng ingestion time khác nhau, có thể là retry/replay. Nếu payload khác nhau, không tự loại một bản ghi; cần điều tra producer contract và event identity.

Kiểm tra tổng số dòng và số event ID duy nhất:

~~~sql
SELECT
    COUNT(*) AS event_rows,
    COUNT(DISTINCT event_id) AS unique_event_ids,
    COUNT(DISTINCT booking_id) AS unique_cancelled_bookings
FROM raw.booking_events
WHERE event_type = 'booking_cancelled'
  AND event_at >= $1::timestamptz
  AND event_at <  $2::timestamptz;
~~~

Đây là ba số khác nhau. Không thay metric booking cancellation bằng event count.

## 23. SQL: so sánh raw event, canonical source và mart

Mẫu dưới đây minh họa cách đặt các nguồn cạnh nhau trên cùng cohort booking. Tên bảng và điều kiện phải được thay theo schema đã được phê duyệt. Giả định bảng canonical có một cờ outcome đã được tính theo đúng cửa sổ 7 ngày.

~~~sql
WITH eligible AS (
    SELECT
        booking_id,
        created_at
    FROM core.bookings
    WHERE created_at >= $1::timestamptz
      AND created_at <  $2::timestamptz
      AND created_at <= $3::timestamptz - INTERVAL '7 days'
      AND is_test = FALSE
),
source_counts AS (
    SELECT
        COUNT(DISTINCT e.booking_id) AS source_bookings,
        COUNT(DISTINCT e.booking_id) FILTER (
            WHERE s.cancelled_within_7d = TRUE
        ) AS source_cancelled
    FROM eligible AS e
    JOIN core.booking_current_state AS s
      ON s.booking_id = e.booking_id
),
event_counts AS (
    SELECT
        COUNT(*) AS event_rows,
        COUNT(DISTINCT event_id) AS unique_events,
        COUNT(DISTINCT booking_id) AS event_bookings
    FROM raw.booking_events AS ev
    JOIN eligible AS e
      ON e.booking_id = ev.booking_id
    WHERE ev.event_type = 'booking_cancelled'
      AND ev.event_at >= e.created_at
      AND ev.event_at < e.created_at + INTERVAL '7 days'
),
mart_counts AS (
    SELECT
        COUNT(*) AS mart_rows,
        COUNT(DISTINCT booking_id) AS mart_bookings
    FROM analytics.booking_cancellation_mart
    WHERE cohort_start >= $1::timestamptz
      AND cohort_start <  $2::timestamptz
      AND is_matured_7d = TRUE
      AND is_cancelled_7d = TRUE
)
SELECT * FROM source_counts
CROSS JOIN event_counts
CROSS JOIN mart_counts;
~~~

Không kỳ vọng mọi cột count phải bằng nhau: source là booking grain, raw là event grain, mart có thể đã aggregate. Hãy so sánh đúng đại lượng tương ứng, ví dụ distinct booking IDs và cancellation state, không so tổng row count khác grain.

## 24. Python: tái tạo chênh lệch giữa event rows và booking duy nhất

~~~python
import pandas as pd

periods = pd.DataFrame([
    {
        "period": "baseline",
        "eligible_bookings": 1000,
        "unique_cancelled_bookings": 80,
        "cancellation_event_rows": 80,
    },
    {
        "period": "anomaly",
        "eligible_bookings": 1000,
        "unique_cancelled_bookings": 140,
        "cancellation_event_rows": 160,
    },
])

periods["true_booking_rate"] = (
    periods["unique_cancelled_bookings"]
    / periods["eligible_bookings"]
)
periods["event_row_rate"] = (
    periods["cancellation_event_rows"]
    / periods["eligible_bookings"]
)
periods["duplicate_excess"] = (
    periods["cancellation_event_rows"]
    - periods["unique_cancelled_bookings"]
)

print(periods)
~~~

Kết quả kỳ bất thường:
- Booking cancellation rate: 14%.
- Event row rate: 16%.
- Số event row vượt số booking hủy duy nhất: 20.

Đây là phép tái tạo số liệu giả định. Khi dùng dữ liệu thật, phải xác định event identity và kiểm tra duplicate trước khi gán phần chênh cho lỗi ingest.

## 25. Python: so sánh hai tỷ lệ và khoảng tin cậy gần đúng

~~~python
import math

n1, cancelled1 = 1000, 80
n2, cancelled2 = 1000, 140

p1 = cancelled1 / n1
p2 = cancelled2 / n2
difference = p2 - p1

se = math.sqrt(
    p1 * (1 - p1) / n1
    + p2 * (1 - p2) / n2
)

ci_low = difference - 1.96 * se
ci_high = difference + 1.96 * se

pooled = (cancelled1 + cancelled2) / (n1 + n2)
se_null = math.sqrt(
    pooled * (1 - pooled) * (1 / n1 + 1 / n2)
)
z_stat = difference / se_null
p_value_approx = math.erfc(abs(z_stat) / math.sqrt(2))

print({
    "baseline_rate": p1,
    "anomaly_rate": p2,
    "difference_pp": difference * 100,
    "difference_ci95_pp": (ci_low * 100, ci_high * 100),
    "z_statistic": z_stat,
    "two_sided_p_approx": p_value_approx,
})
~~~

Đây là xấp xỉ hai tỷ lệ độc lập. Cần xác minh cohort không chồng lặp, booking độc lập gần đúng và định nghĩa nhất quán. P-value không chỉ ra nguyên nhân. Nếu nhiều booking phụ thuộc cùng khách hoặc partner, dùng phương pháp phản ánh cluster.

## 26. Python: kiểm tra duplicate theo event ID

~~~python
import pandas as pd

events = pd.DataFrame([
    ("EV-001", "B-001", "hash-a"),
    ("EV-002", "B-002", "hash-b"),
    ("EV-003", "B-003", "hash-c"),
    ("EV-003", "B-003", "hash-c"),
], columns=["event_id", "booking_id", "payload_hash"])

duplicate_report = (
    events.groupby("event_id", as_index=False)
    .agg(
        rows=("event_id", "size"),
        bookings=("booking_id", "nunique"),
        payload_versions=("payload_hash", "nunique"),
    )
    .query("rows > 1")
)

print(duplicate_report)
~~~

Ví dụ EV-003 xuất hiện hai lần với cùng booking và payload. Đây là ứng viên duplicate/replay. Trước khi loại khỏi mart, hãy kiểm tra event contract, idempotency key, producer retry policy và audit log.


## 27. R: kiểm định chênh lệch hai tỷ lệ

~~~r
baseline_cancelled <- 80
baseline_eligible <- 1000

anomaly_cancelled <- 140
anomaly_eligible <- 1000

rates <- c(baseline_cancelled, anomaly_cancelled)
totals <- c(baseline_eligible, anomaly_eligible)

prop.test(
  x = rates,
  n = totals,
  correct = FALSE
)
~~~

prop.test kiểm tra sự khác biệt tỷ lệ theo xấp xỉ chi-square. Với mẫu nhỏ hoặc tỷ lệ rất thấp, cân nhắc exact test phù hợp. Kết quả kiểm định chỉ nói về chênh lệch theo giả định thống kê; không chứng minh release, partner hay policy nào gây ra thay đổi.

Có thể tính khoảng tin cậy cho từng tỷ lệ bằng:

~~~r
binom.test(baseline_cancelled, baseline_eligible)
binom.test(anomaly_cancelled, anomaly_eligible)
~~~

Khoảng của từng tỷ lệ không thay thế trực tiếp khoảng của chênh lệch. Khi cần CI cho difference, chọn phương pháp phù hợp với thiết kế và đơn vị lấy mẫu.

## 28. Phân tích segment và lý do bằng Python

~~~python
import pandas as pd

segments = pd.DataFrame([
    ("baseline", "A", 500, 40),
    ("baseline", "B", 500, 40),
    ("anomaly", "A", 500, 90),
    ("anomaly", "B", 500, 50),
], columns=["period", "area", "eligible", "cancelled"])

segments["rate"] = segments["cancelled"] / segments["eligible"]

reasons = pd.DataFrame([
    ("baseline", "partner_unavailable", 20),
    ("baseline", "customer_changed_plan", 40),
    ("baseline", "payment_issue", 20),
    ("anomaly", "partner_unavailable", 80),
    ("anomaly", "customer_changed_plan", 40),
    ("anomaly", "payment_issue", 20),
], columns=["period", "reason", "cancelled_bookings"])

print(segments)
print(reasons)
~~~

Kết quả minh họa:
- Khu vực A tăng từ 8% lên 18%.
- Khu vực B tăng từ 8% lên 10%.
- Lý do partner_unavailable tăng từ 20 lên 80.
- Hai nhóm lý do còn lại không đổi về số booking.

Điều tra tiếp khu vực A, partner inventory, partner availability, lịch nhận booking và thay đổi hợp đồng. Không suy ra đối tác cụ thể có lỗi nếu chưa kiểm tra bằng chứng ở cấp partner và thời điểm.

## 29. Đánh giá thay đổi thực bằng nhiều nguồn bằng chứng

Dùng ma trận sau để tránh kết luận dựa trên một dấu hiệu:

| Bằng chứng | Data defect | Thay đổi thực | Ý nghĩa |
| --- | --- | --- | --- |
| Event ID lặp, payload giống nhau | Ủng hộ | Không giải thích phần unique rate tăng | Kiểm tra retry/ingestion |
| Canonical booking state tăng hủy | Không ủng hộ lỗi đếm event đơn thuần | Ủng hộ | Có thay đổi trong trạng thái nguồn |
| Provider/partner record xác nhận unavailable | Không ủng hộ | Ủng hộ | Bằng chứng vận hành độc lập |
| Chỉ mart tăng, source không đổi | Ủng hộ | Chưa ủng hộ | Kiểm tra transform/mapping |
| Tăng chỉ ở app version vừa release | Có thể | Cũng có thể | Cần đối chiếu instrumentation và behavior |
| Tăng trên nhiều nguồn độc lập cùng thời điểm | Ít phù hợp lỗi một pipeline | Ủng hộ | Tìm sự kiện chung |

Một bằng chứng có thể có nhiều cách giải thích. Ví dụ tăng theo app version có thể do app gửi event lỗi, hoặc người dùng app đó thật sự gặp trải nghiệm khác. Cần kiểm tra cả event delivery lẫn trạng thái booking canonical.

## 30. Phân loại kết luận theo mức độ bằng chứng

Có thể dùng bốn trạng thái:

- **Data defect confirmed:** có bằng chứng tái lập được về lỗi đo lường/transform, xác định được phạm vi và tác động.
- **Real change supported:** nguồn chuẩn hoặc bằng chứng độc lập cho thấy outcome thật đã thay đổi.
- **Mixed:** vừa có lỗi dữ liệu vừa có thay đổi thực.
- **Inconclusive:** bằng chứng chưa đủ hoặc các nguồn mâu thuẫn.

Trong dữ kiện dự án:
- Dashboard 16% do đếm 160 event rows thay vì 140 booking hủy duy nhất: data defect đã xác nhận trong ví dụ.
- Tỷ lệ booking hủy chuẩn tăng 8% lên 14%: thay đổi thực được hỗ trợ bởi canonical status.
- Mức tăng tập trung ở khu vực A và lý do partner unavailable: giả thuyết nguyên nhân vận hành cần xác minh thêm.
- Chưa đủ dữ kiện để quy trách nhiệm cho một đối tác cụ thể.

Không ép kết luận thành “chỉ lỗi dữ liệu” hoặc “chỉ thay đổi thực”. Mixed là kết quả hợp lệ.

## 31. Khắc phục lỗi dữ liệu mà không xóa dấu vết

Nếu xác nhận mart đếm event row:
1. Xác định khóa event duy nhất và quy tắc idempotency.
2. Sửa transform để đếm booking duy nhất cho metric booking cancellation.
3. Giữ event-level metric riêng nếu có nhu cầu vận hành.
4. Tạo test cho duplicate event, retry và event hợp lệ nhiều lần.
5. Backfill các partition bị ảnh hưởng theo quy trình.
6. So sánh trước/sau và lưu reconciliation report.
7. Thông báo owner dashboard về thời điểm và phạm vi sửa.

Không xóa raw event để che duplicate. Raw log cần được bảo toàn theo retention và access policy; xử lý duplicate ở tầng curated theo quy tắc minh bạch.

Nếu lỗi ở instrumentation:
- Sửa producer/event contract.
- Bổ sung event ID/idempotency key.
- Kiểm schema compatibility.
- Theo dõi delivery rate và duplicate rate.
- Không dùng client event làm nguồn duy nhất cho outcome nếu có canonical server state.

## 32. Hành động vận hành khi thay đổi thực được xác nhận

Nếu booking cancellation thật sự tăng:
- Đối chiếu partner availability theo ngày và khu vực.
- Kiểm tra inventory, lịch bảo trì và trạng thái tài sản.
- Xem thời gian từ booking đến lúc partner hủy.
- So sánh tỷ lệ hủy theo partner cohort và loại tài sản.
- Phỏng vấn đội vận hành/partner theo quy trình.
- Kiểm tra policy, giá, thời gian xác nhận và SLA.
- Đề xuất thử nghiệm hoặc can thiệp có kiểm soát nếu cần.

Không tự động phạt, giảm hiển thị hoặc chặn partner chỉ từ một dashboard anomaly. Phân tích quan sát giúp khoanh vùng; quyết định tác động tới đối tác cần bằng chứng, quy trình review và owner phù hợp.

## 33. Theo dõi sau khi sửa và sau khi hành động

Tạo monitoring cho cả chất lượng dữ liệu và kết quả nghiệp vụ:

| Chỉ số | Mục tiêu theo dõi |
| --- | --- |
| Event duplicate rate | Phát hiện retry/replay |
| Event-to-booking ratio | Phát hiện count inflation |
| Source-to-mart reconciliation | Kiểm tra transform |
| Data freshness/lag | Phát hiện thiếu partition |
| Cancellation rate unique booking | Theo dõi thay đổi thực |
| Cancellation by reason/area | Xác định nơi phát sinh |
| Unknown reason share | Phát hiện thay đổi taxonomy |
| Cohort maturity coverage | Tránh so sánh cohort chưa đủ thời gian |
| Backfill/restatement count | Theo dõi sửa dữ liệu hồi tố |

Đặt ngưỡng cảnh báo theo baseline và mức rủi ro, không dùng một ngưỡng chung cho mọi metric. Có thể yêu cầu cảnh báo khi duplicate rate vượt mức lịch sử, source-to-mart difference khác 0 hoặc cancellation rate vượt control limit trong nhiều kỳ liên tiếp.

## 34. Báo cáo kết quả điều tra

Một báo cáo cho decision owner nên có:

**1. Tóm tắt:** metric nào bất thường, khi nào và quy mô.

**2. Định nghĩa:** numerator, denominator, grain, cohort, maturity, timezone.

**3. Phát hiện dữ liệu:** duplicate, freshness, schema, join, source-to-mart reconciliation.

**4. Phát hiện nghiệp vụ:** thay đổi unique outcome, segment và reason.

**5. Bất định:** cỡ mẫu, CI, giả định độc lập, giới hạn nguồn.

**6. Kết luận:** data defect confirmed, real change supported, mixed hay inconclusive.

**7. Tác động:** phần nào của dashboard sai, phần nào phản ánh thay đổi thật.

**8. Hành động:** sửa transform, backfill, điều tra vận hành hoặc thu thập thêm bằng chứng.

**9. Owner và thời hạn:** người chịu trách nhiệm, trạng thái và ngày review.

**10. Monitoring:** chỉ số xác nhận vấn đề đã được giải quyết.

Mẫu kết luận cho dữ kiện học tập:

> Dashboard hiển thị cancellation rate 16% vì phép tính đếm 160 event rows. Trong đó có 20 dòng lặp; số booking hủy duy nhất theo canonical source là 140/1.000, tương ứng 14%. Tỷ lệ hủy chuẩn tăng từ 8% ở kỳ nền lên 14% ở kỳ bất thường, tức tăng 6 điểm phần trăm. Như vậy, có cả lỗi đo lường làm dashboard cao thêm 2 điểm phần trăm và thay đổi thực của outcome cần điều tra. Phần tăng tập trung ở khu vực A và lý do partner unavailable; cần xác minh partner inventory và vận hành trước khi kết luận nguyên nhân gốc.


## 35. Những sai lầm thường gặp trong điều tra anomaly

| Sai lầm | Vì sao nguy hiểm | Cách tránh |
| --- | --- | --- |
| Kết luận lỗi dữ liệu chỉ từ biểu đồ | Không kiểm tra outcome ở nguồn | Đối chiếu canonical source |
| Kết luận thay đổi thực chỉ từ event count | Event có thể bị lặp | Đếm đúng grain |
| Chỉ xem COUNT(*) | Che duplicate và nhiều event hợp lệ | So row count, event ID và booking ID |
| So cohort chưa mature | Numerator/denominator chưa đầy đủ | Dùng maturity window nhất quán |
| So event period với cohort period | Khác đối tượng và thời điểm | Chọn một metric definition |
| Chỉ kiểm tra null | Không phát hiện mapping hoặc join sai | Kiểm tra lineage, status, cardinality |
| Xóa duplicate trong raw | Mất audit trail | Giữ raw, deduplicate ở curated |
| Dùng DISTINCT tùy tiện | Có thể xóa event hợp lệ | Dùng event identity/idempotency |
| Bỏ qua thay đổi schema | Status mới có thể bị map sai | Contract/schema monitoring |
| Chỉ so tổng thể | Segment có thể bị che | Phân rã có denominator |
| Chọn segment sau khi nhìn kết quả | Dễ overfit và multiple testing | Nêu exploratory, xác nhận kỳ sau |
| Chỉ báo p-value | Không cho biết nguyên nhân hay ý nghĩa kinh doanh | Báo effect size và evidence |
| Nhầm statistical với practical significance | Chênh nhỏ vẫn có thể có p nhỏ khi n lớn | Nêu ngưỡng tác động có ý nghĩa |
| Không kiểm external event | Bỏ qua yếu tố giải thích | Lập timeline policy, campaign, release |
| Đổ lỗi partner từ reason code | Reason code có thể sai hoặc đổi mapping | Xác minh nguồn độc lập |
| Backfill không kiểm tra | Có thể tạo duplicate lần nữa | Reconcile trước/sau |
| Sửa metric nhưng không đổi tài liệu | Người dùng vẫn đọc định nghĩa cũ | Version metric và thông báo |
| Đóng incident ngay sau deploy | Chưa xác nhận dữ liệu ổn định | Theo dõi sau sửa và review |

## 36. Bài tập thực hành

Dùng dữ kiện giả định của dự án:
- Kỳ nền: 1.000 booking đủ điều kiện, 80 booking hủy duy nhất.
- Kỳ bất thường: 1.000 booking đủ điều kiện, 140 booking hủy duy nhất.
- Dashboard ghi nhận 160 cancellation event rows ở kỳ bất thường.
- Có 20 dòng event lặp.
- Khu vực A: 40/500 lên 90/500 booking hủy.
- Khu vực B: 40/500 lên 50/500 booking hủy.
- Lý do partner unavailable: 20 lên 80; customer changed plan: 40 lên 40; payment issue: 20 lên 20.

Hãy trả lời trước khi xem đáp án.

### A. Định nghĩa và phát hiện bất thường

1. Viết công thức cancellation rate theo booking cohort trong bài.
2. Vì sao phải đếm booking duy nhất thay vì event rows?
3. Tính tỷ lệ hủy kỳ nền.
4. Tính tỷ lệ hủy kỳ bất thường theo canonical booking.
5. Tính tỷ lệ dashboard nếu lấy 160 event rows chia cho 1.000 booking.
6. Tính chênh lệch giữa dashboard rate và canonical rate.
7. Giải thích vì sao 20 event rows lặp không giải thích toàn bộ mức tăng từ 8% lên 16%.
8. Vì sao cohort cần đủ 7 ngày maturity?

### B. Kiểm tra dữ liệu và nguồn

9. Nêu năm kiểm tra freshness/completeness.
10. Nêu bốn khóa hoặc trường cần giữ để điều tra event duplicate.
11. Nếu cùng event ID xuất hiện hai lần nhưng payload khác nhau, xử lý thế nào?
12. Vì sao không nên dùng DISTINCT một cách tùy tiện?
13. Nêu ba lớp dữ liệu cần đối chiếu.
14. Vì sao source và mart có thể cùng sai nếu chúng dùng chung upstream pipeline?
15. Nêu ba mốc thời gian cần phân biệt khi kiểm tra kỳ.

### C. Phân tích nguyên nhân và bất định

16. Tính tỷ lệ hủy của khu vực A ở hai kỳ.
17. Tính tỷ lệ hủy của khu vực B ở hai kỳ.
18. Lý do nào đóng góp phần tăng ròng 60 booking hủy trong bảng giả định?
19. Tính chênh lệch tỷ lệ hủy toàn hệ thống theo điểm phần trăm.
20. Nêu hai giả định của phép so sánh hai tỷ lệ độc lập.
21. Vì sao p-value nhỏ không chứng minh release hoặc partner gây ra anomaly?
22. Nêu bốn bằng chứng cần có trước khi quy nguyên nhân cho partner.
23. Phân biệt data defect confirmed, real change supported, mixed và inconclusive.

### D. Hành động và báo cáo

24. Nêu ba hành động để sửa dashboard đang đếm event rows.
25. Viết đoạn kết luận 3–5 câu, tách lỗi đo lường khỏi thay đổi thực và nêu phần còn cần xác minh.

## 37. Đáp án và hướng suy luận

1. Số booking duy nhất bị hủy trong 7 ngày chia số booking đủ điều kiện đã đủ 7 ngày quan sát.
2. Một booking có thể tạo nhiều event hoặc status transition; event count đo số event, không đo số booking hủy.
3. 80/1.000 = 8%.
4. 140/1.000 = 14%.
5. 160/1.000 = 16%.
6. 16% − 14% = 2 điểm phần trăm.
7. 20 dòng lặp làm dashboard tăng từ 14% lên 16%; phần unique cancellation vẫn tăng từ 8% lên 14%, tức tăng 6 điểm phần trăm.
8. Booking mới tạo chưa có đủ thời gian để phát sinh outcome trong cửa sổ 7 ngày; nếu so với cohort trưởng thành sẽ bị right-censoring/under-observation.
9. Ví dụ: latest partition, source-to-warehouse count, missing date/area, ingestion lag, null ID/status/time, schema change, backfill/replay.
10. event_id, booking_id, payload_hash, event_at, ingested_at, producer/source hoặc idempotency key.
11. Không tự loại một bản ghi; tạo exception, kiểm tra event contract, producer retry và xác minh payload với nguồn.
12. Có thể xóa các event hợp lệ khác nhau nhưng cùng booking, amount hoặc timestamp; deduplicate phải dựa trên identity đã định nghĩa.
13. Canonical booking source, raw event log và curated analytics mart; provider/partner evidence có thể là nguồn bổ sung độc lập.
14. Vì lỗi upstream có thể được truyền vào cả hai bảng; hai bảng không độc lập chỉ vì tên khác nhau.
15. created_at, event_at và ingested_at; tùy mục tiêu còn cần posted_at hoặc effective_at.
16. A: 40/500 = 8%; kỳ bất thường 90/500 = 18%.
17. B: 40/500 = 8%; kỳ bất thường 50/500 = 10%.
18. Partner unavailable tăng từ 20 lên 80, đóng góp +60; hai nhóm lý do còn lại không đổi.
19. 14% − 8% = 6 điểm phần trăm.
20. Cohort độc lập và booking gần độc lập; định nghĩa, eligibility và cách đo nhất quán. Nếu có clustering cần điều chỉnh.
21. P-value chỉ đánh giá tương thích dữ liệu với giả thuyết thống kê dưới giả định; không xác định cơ chế nhân quả hoặc loại bỏ confounding.
22. Partner inventory/status log, thời điểm unavailable, booking IDs liên quan, đối chiếu partner confirmation, lịch bảo trì hoặc trao đổi vận hành có audit.
23. Data defect confirmed là lỗi đo lường có bằng chứng; real change supported là outcome nguồn chuẩn thay đổi; mixed là cả hai; inconclusive là bằng chứng chưa đủ/mâu thuẫn.
24. Sửa metric về distinct booking theo định nghĩa, giữ event metric riêng nếu cần, thêm test duplicate/idempotency, backfill có kiểm soát và reconcile trước/sau.
25. Ví dụ: “Dashboard báo 16% do 160 event rows, trong đó 20 dòng lặp; tỷ lệ booking hủy duy nhất là 14%. So với kỳ nền 8%, outcome chuẩn tăng 6 điểm phần trăm nên có thay đổi thực cùng tồn tại với lỗi đo lường làm dashboard cao thêm 2 điểm. Mức tăng tập trung ở khu vực A và reason partner unavailable; cần xác minh partner inventory và status history trước khi kết luận nguyên nhân gốc.”

## 38. Checklist đóng cuộc điều tra anomaly

~~~text
A. METRIC / SCOPE
[ ] Metric definition, numerator, denominator và grain được ghi.
[ ] Cohort/event period được phân biệt.
[ ] Maturity window, timezone và filter nhất quán.
[ ] Baseline và anomaly window được chọn hợp lý.

B. DATA QUALITY / LINEAGE
[ ] Freshness và completeness đã kiểm.
[ ] Duplicate, retry, replay và idempotency đã kiểm.
[ ] Schema, status mapping và join cardinality đã kiểm.
[ ] Source, raw events và mart được đối chiếu đúng grain.
[ ] Không xóa raw event hoặc deduplicate âm thầm.
[ ] Data snapshot và query version được lưu.

C. REAL-WORLD CHANGE
[ ] Unique outcome được tính lại từ nguồn chuẩn.
[ ] Phân tích theo thời gian và segment có denominator.
[ ] Reason code được kiểm tra về mapping và nguồn gốc.
[ ] Deployment, policy, campaign và external event được đối chiếu.
[ ] Bằng chứng độc lập được thu thập khi quy nguyên nhân.
[ ] Effect size và uncertainty được báo cáo.

D. CONCLUSION / ACTION
[ ] Kết luận phân biệt data defect, real change, mixed, inconclusive.
[ ] Không diễn giải tương quan thành nhân quả.
[ ] Fix có owner, version, backfill và reconciliation.
[ ] Hành động vận hành có bằng chứng và owner.
[ ] Monitoring và review date được đặt.
[ ] Phạm vi ảnh hưởng tới dashboard/report consumers được thông báo.
~~~

## 39. Kết luận: điều tra cả phép đo lẫn hiện tượng

Một anomaly trên dashboard là tín hiệu cần xác minh, không phải kết luận về dữ liệu hay hoạt động kinh doanh. Analyst phải bắt đầu từ định nghĩa metric, grain, cohort và maturity; sau đó kiểm tra freshness, duplicate, schema, join và lineage. Đối chiếu canonical source, raw event log và mart giúp xác định sai lệch phát sinh ở đâu.

Trong ví dụ, 160 event rows làm dashboard hiển thị 16%, nhưng 20 dòng lặp khiến số booking hủy duy nhất chỉ là 140/1.000, tương ứng 14%. Tỷ lệ chuẩn vẫn tăng từ 8% lên 14%, tức có thay đổi thực cần điều tra. Phân tích theo khu vực và lý do chỉ ra nơi cần tập trung, nhưng chưa đủ để quy nguyên nhân cho một partner cụ thể.

Kết luận tốt có thể là **mixed**: lỗi đo lường đã xác nhận và thay đổi nghiệp vụ được hỗ trợ bởi nguồn chuẩn. Sửa pipeline cần đi cùng hành động điều tra vận hành; sau đó phải backfill, reconcile và theo dõi để xác nhận cả metric lẫn outcome đã ổn định.

**Thông điệp cuối:** Đừng hỏi anomaly là “lỗi dữ liệu hay thay đổi thực” như thể chỉ được chọn một. Hãy xác định phần nào do cách đo, phần nào do hiện tượng, bằng chứng nào hỗ trợ từng kết luận và điều gì còn cần kiểm tra trước khi hành động.

