# Chốt thời điểm trích xuất từ cơ sở dữ liệu để đối chiếu với báo cáo

> **Chương:** Nguồn dữ liệu  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao một báo cáo “tháng 6” có thể ra hai kết quả khác nhau?

Giả sử nhóm vận hành công bố số lượt thuê hoàn tất trong tháng 6. Sáng ngày 02/07, dashboard báo **1.240** lượt; ngày 04/07, cùng bộ lọc “tháng 6” lại báo **1.249**. Liệu truy vấn sai, báo cáo bị chỉnh sửa hay có vấn đề ở dữ liệu?

Không thể trả lời chỉ bằng tên tháng. Một báo cáo chịu ảnh hưởng của **hai chiều thời gian** ít nhất:

1. **Thời gian nghiệp vụ:** sự kiện được tính cho kỳ nào? Ví dụ lượt thuê hoàn tất từ đầu đến cuối tháng 6.
2. **Thời gian dữ liệu được hệ thống biết đến:** tại lúc truy vấn, đã nhận được những bản ghi nào, những bản ghi nào đã được sửa trạng thái?

Để đối chiếu có căn cứ, nhóm phân tích phải **chốt thời điểm và phiên bản trích xuất** (data cut/snapshot), kèm định nghĩa metric, nguồn, độ trễ và dấu vết xử lý. Chỉ ghi “báo cáo tháng 6” không đủ để tái lập con số.

**Kết quả học tập:** Sau bài này, người học có thể phân biệt các loại mốc thời gian, thiết lập quy tắc chốt dữ liệu, lấy một tập dữ liệu nhất quán, kiểm tra báo cáo với nguồn, giải thích chênh lệch giữa hai lần trích xuất và thiết kế biên bản truy vết (manifest).

## 2. Phân biệt các mốc thời gian thường bị gọi chung là “ngày chốt”

| Mốc | Ý nghĩa | Ví dụ trong báo cáo tháng 6 | Nếu nhầm sẽ xảy ra gì? |
| --- | --- | --- | --- |
| **Business period / reporting cutoff** | Khoảng nghiệp vụ được tính và ranh giới kết thúc kỳ | Từ 01/06/2026 00:00 đến **trước** 01/07/2026 00:00 theo giờ Việt Nam | Một sự kiện bị tính sai tháng hoặc tính hai lần |
| **Event time / effective time** | Lúc giao dịch thực sự hoàn tất hoặc trạng thái có hiệu lực | Lượt thuê hoàn tất lúc 30/06 23:55 | Sự kiện đến muộn bị chuyển nhầm sang tháng 7 |
| **Ingestion time** | Lúc sự kiện đến kho dữ liệu/luồng thu thập | Bản ghi của sự kiện trên chỉ tới kho ngày 02/07 | Dữ liệu kỳ cũ thay đổi khi hệ thống nhận thêm bản ghi |
| **Transaction/system time** | Lúc CSDL ghi nhận phiên bản dữ liệu hoặc một lần cập nhật | Trạng thái đơn được sửa ngày 03/07 | Truy vấn bảng trạng thái hiện tại làm báo cáo lịch sử đổi |
| **Extraction time** | Thời điểm tác vụ lấy dữ liệu quan sát nguồn | Chạy trích xuất 02/07 09:00 | Hai lần chạy đọc hai trạng thái dữ liệu khác nhau |
| **Source snapshot / version** | Phiên bản cụ thể của dữ liệu thực sự được đọc | Ảnh chụp giao dịch CSDL trong một transaction hoặc phiên bản kho | Không tái tạo được tập bản ghi của lần chạy |
| **Data watermark / completeness marker** | Mốc nguồn tuyên bố đã đồng bộ đến đâu, theo ngữ nghĩa được định nghĩa | Nguồn giao dịch đã xử lý dữ liệu đến hết 30/06 | Một nguồn chưa đủ dữ liệu nhưng dashboard đã gọi là “chốt” |
| **Report publication time** | Lúc phát hành kết quả cho người dùng | Báo cáo được gửi 04/07 10:00 | Ngày phát hành bị hiểu nhầm là thời điểm phát sinh sự kiện |

**Kỳ được báo cáo** và **thời điểm trích xuất** không giống nhau. Báo cáo ngày 04/07 có thể vẫn thống kê các giao dịch của tháng 6; ngược lại, truy vấn chạy ngày 02/07 không tự bảo đảm dữ liệu tháng 6 đã đầy đủ.

### Hai câu hỏi phải luôn đi cùng nhau

- **“Dữ liệu thuộc kỳ nào?”**: mô tả bằng **business event time** và khoảng thời gian xác định.
- **“Vào thời điểm nào hệ thống đã biết những dữ kiện ấy?”**: mô tả bằng **source snapshot/extraction as-of** và mức hoàn chỉnh của nguồn.

Nếu số liệu quan trọng cho tài chính, kiểm toán hoặc quyết định kinh doanh, còn cần hỏi **“khi xuất bản chúng ta đã chốt phiên bản nào?”**.

## 3. Ví dụ xuyên suốt: đối chiếu lượt thuê hoàn tất tháng 6

Một nền tảng cho thuê xác định chỉ số:

> **Completed rentals (tháng 6/2026):** số lượt thuê có trạng thái hoàn tất hợp lệ với thời điểm hoàn tất thuộc khoảng từ **01/06/2026 00:00** đến **trước 01/07/2026 00:00**, theo múi giờ **Asia/Ho_Chi_Minh**. Mỗi rental_id chỉ được tính một lần. Đơn hủy không tính.

Tất cả số liệu sau **giả định phục vụ học tập**, không phải số liệu thực tế của nền tảng.

| Thành phần | Giá trị/định nghĩa |
| --- | --- |
| Đầu kỳ nghiệp vụ | 01/06/2026 00:00:00 +07 |
| Cuối kỳ nghiệp vụ | 01/07/2026 00:00:00 +07, **không bao gồm** mốc này |
| Lần trích xuất A | 02/07/2026 09:00 +07 |
| Lần trích xuất B | 04/07/2026 09:00 +07 |
| Đơn vị phân tích | Một rental_id hợp lệ, trạng thái hoàn tất |
| Phân nhóm kiểm tra | Kênh thu hút ban đầu: organic/paid |

Kết quả quan sát được tại hai lần trích xuất:

| Chỉ số tháng 6 | Trích xuất A | Trích xuất B | Chênh lệch |
| --- | ---: | ---: | ---: |
| Thuê hoàn tất — organic | 750 | 762 | +12 |
| Thuê hoàn tất — paid | 490 | 487 | −3 |
| **Tổng thuê hoàn tất** | **1.240** | **1.249** | **+9** |

Giả sử điều tra trên dữ liệu phiên bản cho thấy **12 giao dịch organic hoàn tất trong tháng 6 nhưng chỉ đến kho sau lần A**, đồng thời **3 giao dịch paid từng được đánh dấu hoàn tất ở A đã được sửa thành hủy trước lần B**. Khi đó:

\[
1.240 + 12 - 3 = \boxed{1.249}.
\]

**Hai kết quả không tự mâu thuẫn**: A là kết quả tính từ dữ liệu mà lần A quan sát, B là kết quả tính từ dữ liệu mà lần B quan sát. Câu hỏi “kết quả nào dùng làm báo cáo chính thức?” phải dựa trên **chính sách chốt và phiên bản đã phê duyệt**.

Ví dụ có thể quy định báo cáo ngày 02/07 là **sơ bộ**, báo cáo ngày 04/07 sau khi đủ thời gian nhận sự kiện là **bản chốt**. Nếu một báo cáo đã phát hành là chính thức rồi bị phát hiện sai, phải dùng quy trình **đính chính/cấp phiên bản mới**, không lặng lẽ đổi con số đã công bố.

## 4. Chốt khoảng nghiệp vụ đúng cách

Một mốc business cutoff cần đủ bốn thành phần:

1. **Chỉ số và sự kiện được tính:** “hoàn tất thuê” dựa trên trường nào, có loại trừ hủy/hoàn tiền không?
2. **Múi giờ:** mốc chốt theo UTC, giờ Việt Nam hay múi giờ cửa hàng?
3. **Quy ước hai đầu khoảng:** nên dùng \([start,end)\), bao gồm đầu và loại trừ cuối.
4. **Độ trưởng thành kỳ:** dữ liệu có cần chờ SLA đồng bộ hoặc cửa sổ theo dõi sau sự kiện không?

Ví dụ tháng 6 theo giờ Việt Nam là:

\[
[\text{2026-06-01 00:00 +07},\ \text{2026-07-01 00:00 +07}).
\]

Mốc **01/07/2026 00:00 +07** tương đương **30/06/2026 17:00 UTC**. Do đó, nếu CSDL lưu UTC, việc lọc theo ngày UTC mà không chuyển múi giờ có thể làm mất sự kiện cuối tối 30/06 theo giờ Việt Nam hoặc tính nhầm sự kiện đầu tháng 7.

Đối với KPI như “thuê lại trong 30 ngày sau lượt thuê đầu”, một người có lần thuê đầu ngày 30/06 chưa đủ 30 ngày theo dõi vào 01/07. **Business cutoff tháng 6** không đồng nghĩa **đủ dữ liệu đo Repeat30 cho toàn cohort tháng 6**. Phải định riêng mốc trưởng thành của KPI.

### Nguyên tắc đặt khoảng thời gian

- Lưu thời điểm bằng kiểu có hỗ trợ múi giờ hoặc quy ước UTC nhất quán.
- Chuyển sang múi giờ nghiệp vụ để xác định ngày/kỳ khi cần.
- Dùng điều kiện **lớn hơn hoặc bằng đầu kỳ** và **nhỏ hơn cuối kỳ**.
- Lưu mốc **thời gian tuyệt đối** (bao gồm offset hoặc UTC), tránh chuỗi “30/06 23:59:59” dễ bỏ sót phần mili giây.
- Khi báo cáo theo địa bàn nhiều múi giờ, ghi rõ mốc theo địa phương của từng địa bàn hay cùng một mốc UTC.

## 5. Chốt thời điểm quan sát nguồn: nhất quán khác với “quay về quá khứ”

Khi một báo cáo cần nhiều truy vấn — ví dụ tổng số lượt hoàn tất, phân nhóm theo kênh và tổng tiền thu — các truy vấn nên đọc **cùng phiên bản nguồn**. Nếu một truy vấn chạy trước khi dữ liệu được sửa và truy vấn khác chạy sau khi sửa, tổng và phân nhóm có thể không khớp dù từng truy vấn riêng đều đúng.

### Một snapshot nhất quán trong CSDL giao dịch

Với PostgreSQL, một transaction **READ ONLY, REPEATABLE READ** cho các câu lệnh trong cùng transaction đọc một góc nhìn dữ liệu MVCC nhất quán (snapshot được thiết lập khi cần). Ví dụ minh họa:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

-- Metadata để lưu vào log trích xuất.
-- transaction_timestamp() là thời điểm bắt đầu transaction,
-- không phải lời bảo đảm rằng dữ liệu đến đủ tới mốc này.
SELECT
    transaction_timestamp() AS tx_started_at,
    pg_current_snapshot()::text AS mvcc_snapshot_ref;

-- Cùng một transaction: lấy số liệu tổng và theo kênh.
WITH bounds AS (
    SELECT
        TIMESTAMPTZ '2026-06-01 00:00:00+07' AS period_start,
        TIMESTAMPTZ '2026-07-01 00:00:00+07' AS period_end
)
SELECT
    COALESCE(r.acquisition_channel, 'unknown') AS channel,
    COUNT(*) AS completed_rentals
FROM rentals AS r
CROSS JOIN bounds AS b
WHERE r.status = 'completed'
  AND r.completed_at >= b.period_start
  AND r.completed_at < b.period_end
GROUP BY 1
ORDER BY 1;

-- Các truy vấn đối soát khác chạy trong chính transaction này.
COMMIT;
~~~

**Giả định của ví dụ:** mỗi rental_id có một dòng trong bảng rentals; completed_at là lúc nghiệp vụ hoàn tất; acquisition_channel đã được định nghĩa thống nhất. Cần kiểm tra khóa duy nhất, bản ghi hủy, luồng cập nhật và phép nối trước khi dùng truy vấn trong sản xuất.

Quan trọng: REPEATABLE READ giúp các truy vấn **trong lần trích xuất này** thấy cùng ảnh chụp dữ liệu. Nó **không** tự cho phép chạy hôm sau để đọc lại trạng thái CSDL của hôm trước. Một số hệ CSDL có tính năng time travel/historical query, nhưng cần dữ liệu lịch sử và chính sách lưu giữ tương ứng.

Không nên giữ transaction rất lâu trên hệ thống giao dịch đang hoạt động vì có thể tăng chi phí lưu phiên bản và ảnh hưởng vận hành. Với khối lượng lớn, ưu tiên kho dữ liệu có bảng snapshot, dữ liệu bất biến theo batch, hoặc cơ chế đồng bộ hỗ trợ chốt phiên bản.

### “CSDL tại 09:00” không có nghĩa “biết hết mọi sự kiện trước 09:00”

Sự kiện thuê lúc 23:55 ngày 30/06 nhưng chỉ được đồng bộ vào ngày 03/07 **không xuất hiện trong bản trích xuất A ngày 02/07**. Snapshot nhất quán vẫn có thể **chưa đầy đủ về mặt nghiệp vụ**. Vì vậy phải tách:

- **Consistency:** mọi truy vấn trong bản trích xuất nhìn thấy trạng thái phù hợp với một snapshot.
- **Completeness:** nguồn đã nhận đủ dữ liệu cần thiết cho KPI/kỳ báo cáo, theo tiêu chuẩn chấp nhận.
- **Reproducibility:** sau này có thể tái tạo hoặc kiểm chứng đúng tập dữ liệu đã dùng.

Một bản trích xuất có thể nhất quán nhưng chưa đầy đủ; cũng có thể đầy đủ về số sự kiện nhưng không thể tái lập vì không lưu phiên bản nguồn.

## 6. Source data, replica, warehouse và các giới hạn đồng bộ

Trong kiến trúc dữ liệu thực tế, báo cáo thường không đọc trực tiếp CSDL giao dịch (OLTP) mà qua read replica, dữ liệu CDC hoặc data warehouse. Mỗi lớp có độ trễ riêng.

~~~mermaid
flowchart LR
    B["Hệ thống nghiệp vụ\nsự kiện theo event time"]
    R["CSDL nguồn\nphiên bản bản ghi"]
    C["CDC / ETL\nnhật ký đồng bộ"]
    W["Kho dữ liệu\nbatch + watermark"]
    X["Trích xuất chốt\nsnapshot / batch id"]
    P["Báo cáo\nphiên bản đã phát hành"]
    B --> R
    R --> C
    C --> W
    W --> X
    X --> P
~~~

Ví dụ các mức độ trễ:

| Nguồn/khâu | Nguy cơ | Bằng chứng cần lưu |
| --- | --- | --- |
| CSDL giao dịch | Cập nhật trạng thái sau ngày hoàn tất | Lịch sử thay đổi, thời gian cập nhật, version |
| Read replica | Chậm nhận commit từ primary | Vị trí/độ trễ replay, thời điểm quan sát replica |
| CDC | Event chưa truyền hết hoặc chạy lại | Offset/LSN/checkpoint, số bản ghi lỗi, batch |
| ETL theo lịch | Tải thiếu phân vùng, job lỗi, backfill | Run ID, trạng thái job, partitions và thời gian xử lý |
| Warehouse | Bảng phân tích được cập nhật nhiều lần trong ngày | Snapshot/version/table commit hoặc batch ID |
| Hệ khác (thanh toán, CSKH) | Mốc đồng bộ của từng hệ không cùng nhau | Watermark riêng của mỗi nguồn, quy tắc join |

Một transaction nhất quán ở **một** CSDL không tạo snapshot nguyên tử cho **nhiều** hệ thống độc lập. Nếu báo cáo kết hợp hợp đồng từ CSDL A và thanh toán từ CSDL B, phải có quy tắc đóng băng chung ở lớp dữ liệu tổng hợp hoặc lưu riêng những phiên bản nguồn đã dùng.

### Watermark là bằng chứng có điều kiện

Một **watermark** có thể là mốc event time mà pipeline tuyên bố dữ liệu trước đó đã được xử lý theo một mức độ trễ cho phép. Nó cũng có thể chỉ là mốc offset/LSN của luồng CDC. Hai cách dùng **không tương đương**.

Không thể chỉ lấy giá trị lớn nhất của event_at đã thấy rồi kết luận tất cả sự kiện trước mốc đó đã đến. Sự kiện cũ có thể đến trễ. Muốn tuyên bố “dữ liệu đến hết ngày 30/06 đã đủ”, cần một hợp đồng dữ liệu hoặc SLA cụ thể: nguồn nào chịu trách nhiệm, chờ bao lâu, theo dõi tỷ lệ trễ, có mất sự kiện hay không, và cách xử lý ngoại lệ.

Khi các nguồn có độ trễ khác nhau, chỉ công bố kỳ cuối cùng mà **mọi nguồn bắt buộc** đã đáp ứng chính sách hoàn chỉnh hoặc ghi rõ phần dữ liệu còn sơ bộ.

## 7. Chốt phiên bản thật sự có thể tái lập

Có ba cơ chế thường dùng, với mức khả năng truy xuất quá khứ khác nhau.

| Cơ chế | Có gì được lưu? | Có thể làm gì? | Giới hạn |
| --- | --- | --- | --- |
| **Lưu bản trích xuất bất biến** | Bảng/file snapshot riêng theo run_id, checksum và metadata | Đọc lại đúng dữ liệu đã xuất, đối chiếu một-một | Tốn lưu trữ; cần kiểm soát bảo mật |
| **Lưu lịch sử thay đổi/CDC/bitemporal** | Mọi phiên bản cần thiết và thời điểm có hiệu lực/hệ thống biết | Dựng lại trạng thái từng thời điểm theo quy tắc | Chỉ đúng nếu lịch sử đầy đủ và còn lưu giữ |
| **Time travel của warehouse** | Các phiên bản bảng/snapshot theo tính năng hệ quản trị | Query lại bản bảng ở version cụ thể | Phụ thuộc thời gian retention, DDL và chính sách nhà cung cấp |

**Không đủ:** chỉ lưu câu SQL và ngày chạy. Nếu bảng nguồn bị cập nhật, chạy lại SQL y hệt có thể ra dữ liệu khác.

**Cũng không đủ:** thêm điều kiện cập nhật hiện tại kiểu **updated_at ≤ ngày trích xuất cũ** vào một bảng chỉ lưu phiên bản mới nhất. Một bản ghi vốn tồn tại và được tính ở lần A nhưng bị sửa ngày 03/07 sẽ bị loại hoàn toàn khỏi truy vấn chạy lại, thay vì được phục hồi về trạng thái cũ. Muốn truy vấn **“hệ thống biết gì tại thời điểm A?”**, cần snapshot lịch sử hoặc lịch sử phiên bản thực sự.

### Hai chiều thời gian trong dữ liệu lịch sử

Với mô hình có lịch sử đầy đủ, có thể cần phân biệt:

- **Valid time:** trạng thái nghiệp vụ có hiệu lực từ lúc nào đến lúc nào?
- **System time:** phiên bản bản ghi được hệ thống biết/lưu từ lúc nào đến lúc nào?

Câu hỏi “Có bao nhiêu hợp đồng **đang hiệu lực cuối tháng 6, theo dữ liệu mà hệ thống biết vào ngày 02/07?**” cần **cả hai trục**. Nếu chỉ chọn trạng thái đang hiệu lực tại 30/06 nhưng dùng phiên bản CSDL mới nhất, báo cáo có thể thay đổi khi thông tin đến muộn.

### Dữ liệu sự kiện bất biến và khóa đóng băng

Nếu bảng lưu sự kiện bất biến có các trường **event_id, occurred_at, ingested_at** và chỉ muốn thống kê các sự kiện **đã đến trước mốc chốt dữ liệu**, có thể xét:

~~~sql
-- Ví dụ giới hạn đơn giản: log sự kiện hoàn tất bất biến,
-- không có sửa/hủy/bù trừ, event_id là duy nhất.
SELECT COUNT(DISTINCT event_id) AS events_known_by_freeze
FROM rental_completed_events
WHERE occurred_at >= TIMESTAMPTZ '2026-06-01 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
  AND ingested_at < TIMESTAMPTZ '2026-07-04 09:00:00+07';
~~~

Điều kiện **ingested_at** ở đây trả lời “sự kiện đã có mặt trước thời điểm đóng băng nào?”, còn **occurred_at** trả lời “sự kiện thuộc kỳ nghiệp vụ nào?”. Truy vấn này **không xử lý các sửa trạng thái** trong ví dụ 3 giao dịch paid nếu log không có bản ghi hiệu chỉnh. Khi nghiệp vụ có sửa/hủy, phải có **correction event**, phiên bản dữ liệu hoặc quy tắc tính trạng thái cuối cùng **tại freeze**.

Ngoài ra, thời điểm ingestion phải đáng tin cậy và được ghi theo quy tắc ổn định; backfill không được tự đặt ngày đến bằng ngày phát sinh rồi làm mất khả năng phân biệt hai mốc.

## 8. Quy trình chốt thời điểm trích xuất và đối chiếu báo cáo

Một quy trình cho báo cáo quan trọng có thể được tổ chức thành tám bước liên tiếp:

1. **Chốt định nghĩa metric:** chỉ số, tử số/mẫu số, đơn vị, trạng thái, các ngoại lệ, quy tắc phân khúc, phiên bản công thức.
2. **Chốt business period:** đầu kỳ, cuối kỳ theo \([start,end)\), múi giờ, trường event time cần lọc.
3. **Xác nhận dữ liệu đã đủ chín:** kiểm tra SLA, watermark, độ trễ theo nguồn, batch và các giao dịch được ghi nhận muộn.
4. **Chọn nguồn/phiên bản:** snapshot warehouse, bản trích xuất bất biến, transaction nhất quán hay lịch sử CDC; ghi dấu vết chính xác.
5. **Thực hiện trích xuất nhất quán:** khóa logic theo run_id, bảo đảm mọi bảng liên quan dùng phiên bản đã thỏa thuận; tránh đọc xen nhiều trạng thái.
6. **Đối soát kết quả:** kiểm đếm số dòng, số khóa duy nhất, tổng theo phân khúc, bất thường theo kỳ, chênh lệch với lần chạy/truy vấn nguồn.
7. **Phê duyệt và phát hành:** gắn nhãn sơ bộ/chốt/đính chính, lưu dataset và report version, phân quyền người chịu trách nhiệm.
8. **Bảo lưu khả năng truy nguyên:** lưu manifest, mã SQL/pipeline, cấu hình, kết quả đối soát và chính sách điều chỉnh dữ liệu đến muộn.

~~~mermaid
flowchart TD
    A["Metric + business cutoff"] --> B["Watermark và SLA đủ chín?"]
    B -- "Chưa" --> C["Gắn sơ bộ / chờ nguồn / điều tra"]
    B -- "Đủ" --> D["Chọn source snapshot + run_id"]
    D --> E["Trích xuất nhất quán"]
    E --> F["Đối soát và kiểm tra chất lượng"]
    F --> G{"Có chênh lệch chưa giải thích?"}
    G -- "Có" --> H["So khóa, event time, trạng thái, lineage"]
    H --> F
    G -- "Không" --> I["Đóng băng + công bố phiên bản"]
    I --> J["Lưu manifest và cơ chế đính chính"]
~~~

**Bước quan trọng nhất khi so với báo cáo đã phát hành:** tìm đúng **dataset/report version** mà báo cáo dùng. Nếu người kiểm tra chạy truy vấn mới trên bảng hiện tại, hai bên đang đối chiếu **hai trạng thái dữ liệu khác nhau**. Cần trước hết tái lập đúng phiên bản được công bố, rồi mới phân tích thay đổi.

## 9. Manifest: nhật ký tối thiểu cho một lần trích xuất

Manifest là hồ sơ mô tả đầu vào, thời điểm, công thức và đầu ra của lần trích xuất. Nó có thể nằm trong bảng điều phối, metadata của batch hoặc tệp cấu hình đi kèm bản snapshot; ví dụ bên dưới chỉ là mẫu minh họa.

~~~yaml
report_id: completed_rentals_monthly
report_version: "2026-06-final-v1"
status: FINAL
metric_definition_version: "completed-rentals-v3"
business_timezone: "Asia/Ho_Chi_Minh"
period_start: "2026-06-01T00:00:00+07:00"
period_end_exclusive: "2026-07-01T00:00:00+07:00"
freeze_at: "2026-07-04T09:00:00+07:00"
extraction_run_id: "extract-rentals-20260704-0900"
source_system: "rental-warehouse"
source_snapshot_ref: "<table-version-or-immutable-snapshot-id>"
source_watermark: "<documented-completeness-marker>"
pipeline_version: "<git-commit-or-release-id>"
query_version: "<sql-version-id>"
row_count: 1249
distinct_rental_ids: 1249
result_total: 1249
result_by_channel:
  organic: 762
  paid: 487
source_checksum: "<hash-of-canonical-export>"
reconciliation_status: "PASS"
approved_by: "<owner-or-approval-record>"
published_at: "<timestamp-when-published>"
~~~

Ký hiệu trong dấu ngoặc nhọn là **trường cần điền từ hệ thống thực**; không phải giá trị đã được xác minh. Nếu nguồn còn kênh “unknown”, phải lưu và cộng vào phân rã; ví dụ này giả định chỉ có organic/paid. **Row count** chưa chắc bằng **distinct_rental_ids** trong mô hình nhiều dòng cho mỗi lượt thuê; khi đó cần lưu cả hai và quy tắc xử lý.

### Vì sao cần nhiều trường metadata như vậy?

- **period_start/period_end** ngăn nhầm phạm vi và múi giờ.
- **freeze_at** giúp phân biệt hai lần quan sát nguồn, nhưng **không thay thế** source snapshot ref.
- **source_snapshot_ref** là cơ sở truy xuất đúng phiên bản nguồn, nếu hệ thống hỗ trợ.
- **pipeline/query/metric version** giúp tái lập cách tính, vì cùng dữ liệu nhưng đổi logic cũng ra số khác.
- **row_count, distinct, tổng phân khúc** giúp phát hiện mất/trùng dữ liệu hoặc sai phép nối.
- **checksum** có thể chứng minh hai tập dữ liệu xuất ra giống nhau theo quy tắc chuẩn hóa nhất định. Hash không tự chứng minh dữ liệu đúng hay đầy đủ.
- **approved_by và trạng thái báo cáo** ngăn số sơ bộ bị nhầm là bản phát hành chính thức.

Với báo cáo đã phát hành, giữ nguyên **manifest và dataset của bản cũ**; khi có sửa số liệu, tạo bản đính chính với nguyên nhân và quan hệ tới phiên bản cũ.

## 10. Đối chiếu bằng những kiểm tra có thể lặp lại

Để đối chiếu **lần trích xuất B** với **lần A**, không nên chỉ tính tổng chênh. Cần có bảng giải thích từng biến động đủ để truy ngược từ nguồn:

| Loại kiểm tra | Câu hỏi | Minh họa |
| --- | --- | --- |
| Tổng lượng | Chênh lệch là bao nhiêu? | 1.249 − 1.240 = **+9** |
| Theo phân khúc | Nhóm nào tăng/giảm? | Organic +12; paid −3 |
| Khóa bản ghi | Rental_id nào mới xuất hiện hoặc không còn hợp lệ? | 12 ID mới; 3 ID đổi trạng thái |
| Thời điểm nghiệp vụ | Những ID mới có thật sự thuộc tháng 6? | completed_at trong khoảng tháng 6 |
| Thời điểm đến kho | Vì sao A không có mà B có? | ingested_at sau A, trước B |
| Trạng thái và lịch sử | Ai/luồng nào đổi từ completed sang canceled? | Lịch sử sửa 3 ID paid |
| Quy tắc đếm | Có join 1–n, record trùng hoặc khác phiên bản công thức không? | count distinct/snapshot cùng định nghĩa |
| Chất lượng nguồn | Có batch lỗi, thiếu vùng dữ liệu, duplicate hoặc rollback không? | Log ETL và số liệu kiểm tra |

### Đối soát tổng theo phân khúc

Với hai tập dữ liệu giả định:

\[
\begin{aligned}
A &= 750 + 490 = 1.240,\\
B &= 762 + 487 = 1.249,\\
B-A &= (762-750) + (487-490)=12-3=9.
\end{aligned}
\]

Nếu tổng theo phân khúc **không** bằng tổng chung, cần xem nhóm không xác định, nhóm chồng lấn, join làm nhân bản dữ liệu hoặc bộ lọc ở hai bảng khác nhau. Không ép số “unknown” vào một nhóm chỉ để phương trình khớp.

### Python minh họa kiểm tra tổng và nhật ký biến động

~~~python
import pandas as pd

# Số liệu giả định trích từ hai manifest đã được lưu.
comparison = pd.DataFrame({
    "channel": ["organic", "paid"],
    "run_A": [750, 490],
    "run_B": [762, 487],
})
comparison["delta"] = comparison["run_B"] - comparison["run_A"]

assert int(comparison["run_A"].sum()) == 1240
assert int(comparison["run_B"].sum()) == 1249
assert int(comparison["delta"].sum()) == 9

# Nhật ký đối soát phiên bản ở cấp rental_id:
# +12 sự kiện đến muộn, -3 sự kiện đã được sửa khỏi 'completed'.
late_arrivals = 12
status_corrections = -3
assert late_arrivals + status_corrections == 9

print(comparison.to_string(index=False))
print("Total delta:", int(comparison["delta"].sum()))
~~~

Đây chỉ là kiểm tra số học trên dữ liệu đã tổng hợp. Trong thực tế, cần đối chiếu **danh sách rental_id** và phiên bản trạng thái tương ứng với từng run; code không tự xác nhận “12 đến muộn, 3 sửa trạng thái” nếu không có log nguồn hỗ trợ.

### So sánh ở cấp bản ghi khi có hai bản trích xuất bất biến

Với hai dataset đã đóng băng, mỗi dataset cần chứa **khóa duy nhất**, các trường dùng trong KPI và mốc thời gian liên quan. Có thể thực hiện **full outer join theo rental_id** để phân loại:

- **Chỉ có ở A:** bị loại trong B do hủy/đổi định nghĩa/lỗi đồng bộ; cần kiểm chứng nguyên nhân.
- **Chỉ có ở B:** dữ liệu đến muộn hoặc mới được đưa vào phạm vi.
- **Có ở cả hai nhưng thuộc tính thay đổi:** bản ghi được sửa, đổi phân khúc hoặc thời điểm hoàn tất.
- **Không đổi:** giúp xác nhận phần dữ liệu ổn định.

Nếu hai dataset dùng khác kiểu xử lý trùng, cần đưa về cùng **grain một dòng trên rental_id** trước khi join. Không dùng số dòng sau join làm số đơn nếu các bảng có quan hệ 1–n.

## 11. Các cách xử lý dữ liệu đến muộn và sửa ngược kỳ

Không có chính sách nào đúng cho mọi báo cáo. Hãy chọn theo yêu cầu kinh doanh và mức cần truy vết.

| Chính sách | Cách vận hành | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **Sơ bộ → chốt** | Báo số sơ bộ sau kỳ; chờ watermark/SLA rồi đóng băng bản chính thức | Dễ giải thích và chốt số liệu | Có độ trễ trước khi phát hành bản cuối |
| **Chốt rồi đính chính** | Giữ nguyên bản đã phát hành; khi phát hiện sai, xuất bản phiên bản sửa có nhật ký | Có lịch sử kiểm toán rõ | Người dùng cần phân biệt bản cũ và bản mới |
| **Báo cáo luôn cập nhật** | Dashboard thay đổi khi nguồn thay đổi; kèm as-of và trạng thái | Phản ánh dữ liệu mới | Không phù hợp nếu mọi người kỳ vọng “số chốt” cố định |
| **Lưu nhiều lớp** | Dashboard vận hành cập nhật liên tục, báo cáo tài chính/đối soát dùng snapshot khóa | Vừa linh hoạt vừa tái lập được | Cần thống nhất mục đích và tên metric |

Ví dụ, ngày 02/07 có thể hiển thị: **“Completed rentals tháng 6: 1.240 — SƠ BỘ, dữ liệu tính đến 02/07 09:00”**. Ngày 04/07, sau phê duyệt: **“1.249 — CHÍNH THỨC, snapshot/runs đã lưu”**.

Nếu phát hiện thêm lỗi vào ngày 06/07, không tự thay bản 1.249 mà phải ghi bản mới, tác động, người duyệt và lý do. Người dùng báo cáo có thể lựa chọn xem bản “đã phát hành tại thời điểm X” hay bản “được điều chỉnh mới nhất”.

**Đối chiếu về sau phải xác định phiên bản mục tiêu**: so với báo cáo đã công bố hay so với hiểu biết mới nhất về cùng kỳ. Đây là hai phép kiểm tra khác nhau.

## 12. Lấy dữ liệu theo batch, phân trang và nhiều nguồn

### Phân trang từ bảng đang thay đổi

Một rủi ro phổ biến là trích xuất từng trang bằng OFFSET/LIMIT, mỗi trang chạy một transaction khác nhau trong khi nguồn vẫn có insert/update. Bản ghi có thể dịch vị trí giữa các trang, dẫn tới thiếu hoặc trùng. Một giải pháp phù hợp tùy quy mô là:

- Đọc trong cùng snapshot transaction **khi khả thi**.
- Ưu tiên cơ chế export/snapshot của kho dữ liệu hoặc bảng stage bất biến để tách tải khỏi OLTP.
- Nếu lấy tăng dần, dùng khóa/offset/CDC checkpoint có ngữ nghĩa rõ, xử lý idempotent và lưu **high-watermark** của lần chạy.
- Xác minh số khóa duy nhất, tổng theo partition và đối chiếu khi kết thúc.

**Không được mặc định** keyset pagination hoặc chỉ thêm điều kiện updated_at nhỏ hơn mốc chốt là đủ để tái tạo trạng thái lịch sử nếu các hàng có thể bị sửa/xóa và không có dữ liệu phiên bản.

### Nhiều nguồn độc lập

Giả sử số hợp đồng đến từ hệ rental, tiền hoàn trả đến từ hệ thanh toán. Hai hệ có mốc cập nhật khác nhau. Muốn đối soát doanh thu ròng cuối tháng:

1. Chốt cùng quy tắc **thời gian nghiệp vụ** và định nghĩa hoàn tiền.
2. Xác nhận **watermark riêng của mỗi hệ**; đừng dùng thời điểm mới nhất của một hệ làm mốc chốt cho cả hai.
3. Lưu **snapshot ID/batch ID cho từng nguồn**, khóa nối và quy tắc xử lý sự kiện đến muộn.
4. Đối soát tổng theo từng nguồn trước khi join, rồi đối soát các khoản không tìm thấy đối tác.
5. Ghi phần chênh lệch là do **độ trễ xử lý**, **sai phạm vi**, **định nghĩa** hay **lỗi dữ liệu**.

Nếu không thể đảm bảo hai nguồn ở cùng một mốc trạng thái, phải ghi rõ giới hạn đó; không tuyên bố “đối soát nhất quán tại cùng một thời điểm” chỉ vì hai truy vấn đều chạy lúc 09:00.

## 13. Ranh giới giữa dữ liệu “as-of” và dữ liệu “current”

Cụm **as-of** có hai cách dùng cần ghi rõ:

1. **As-of business time:** Trạng thái hoặc sự kiện **có hiệu lực vào ngày X**. Ví dụ “hợp đồng đang hiệu lực cuối ngày 30/06”.
2. **As-of system/extraction time:** Những thông tin **hệ thống đã ghi nhận trước ngày Y**. Ví dụ “theo dữ liệu sẵn có tại ngày 02/07 09:00”.

Một báo cáo lịch sử có thể cần cả hai: **hợp đồng hiệu lực tại 30/06, theo hồ sơ mà hệ thống biết vào 02/07**. Từ **as-of** đơn lẻ mà không nói rõ chiều thời gian có thể dẫn tới những báo cáo tưởng giống nhau nhưng tính khác nhau.

Bảng current-state có thể trả lời “hợp đồng đang ở trạng thái gì **hiện giờ**?”. Để trả lời “hợp đồng ở trạng thái gì **khi báo cáo lần trước được xuất**?”, cần bảng lịch sử hoặc snapshot cũ. Không nên thay lịch sử bằng trạng thái hiện tại rồi gắn nhãn “as-of”.

## 14. Khi đối chiếu không khớp: quy trình tìm nguyên nhân

Nếu báo cáo và truy vấn mới khác nhau, xử lý theo thứ tự dưới đây để tránh vội sửa SQL sai chỗ:

1. **Xác nhận đang so đúng báo cáo:** report_id, version, loại sơ bộ/chính thức, phạm vi kinh doanh, đơn vị.
2. **So thời gian:** timezone, đầu/cuối kỳ, event time hay ingestion time, cutoff và extraction/as-of.
3. **So định nghĩa metric:** trạng thái hợp lệ, đơn hủy/hoàn tiền, record distinct, phiên bản quy tắc tính.
4. **So nguồn và phiên bản:** DB/table/view, replica, batch, watermark, snapshot/ref và pipeline version.
5. **So tổng và phân nhóm:** row count, distinct key, số theo ngày/kênh/vùng, ngày nào phát sinh chênh.
6. **So bản ghi khác biệt:** ID mới, ID mất, thuộc tính đổi, lý do cập nhật, log đến muộn, backfill.
7. **Đánh giá tác động:** khác biệt có thay đổi quyết định kinh doanh hay báo cáo bắt buộc phải đính chính?
8. **Ghi kết luận và hành động:** nguyên nhân đã xác minh, bằng chứng, owner, thời hạn, báo cáo/manifest mới.

Một số **dấu hiệu chẩn đoán**:

| Hiện tượng | Nguyên nhân đáng kiểm tra |
| --- | --- |
| Cả tổng và mọi nhóm đều cùng tăng | Sự kiện đến muộn, backfill, đổi filter |
| Tổng bằng nhau nhưng phân nhóm thay đổi | Thuộc tính phân khúc được sửa, mapping kênh mới |
| Tổng lớn hơn distinct rental_id | Nối bảng 1–n, trùng bản ghi hoặc nhiều sự kiện cùng hợp đồng |
| Chênh lệch tập trung ở 00:00 đầu/cuối kỳ | Sai timezone, phép so sánh đầu/cuối bao gồm |
| Một nguồn khớp, nguồn khác thiếu | Replica/CDC/ETL chậm hoặc batch lỗi |
| Cùng snapshot, cùng dữ liệu nhưng tổng khác | Thay metric/query version hoặc lỗi logic/aggregation |
| Chạy lại sau vài ngày mới khác | Bảng current-state thay đổi, late arrival, correction |
| Cohort gần nhất thấp bất thường | KPI chưa đủ thời gian quan sát, dữ liệu mới chưa đồng bộ |

Không kết luận “nguồn sai” chỉ dựa vào tổng chênh. Muốn sửa hay đính chính cần chỉ ra **những bản ghi hoặc quy tắc** tạo khác biệt và có người sở hữu xác nhận.

## 15. Bài tập thực hành

### Đề bài

Nhóm kinh doanh báo số lượt thuê hoàn tất trong tháng 6/2026 theo giờ Việt Nam. Chỉ số tính **mỗi rental_id một lần** khi completed_at thuộc tháng 6 và trạng thái tại bản dữ liệu được trích xuất là **completed**.

Có hai lần chạy:

- **Run A:** 02/07/2026 09:00 +07; organic 750, paid 490.
- **Run B:** 04/07/2026 09:00 +07; organic 762, paid 487.
- Nhật ký phiên bản cho thấy 12 lượt organic hoàn tất trong tháng 6 nhưng **đến kho sau run A**; 3 lượt paid được sửa khỏi trạng thái **completed** trước run B.
- Giả sử không có thay đổi khác, không có trùng rental_id và toàn bộ bản ghi liên quan đều thuộc kỳ nghiệp vụ tháng 6.

Hãy trả lời:

1. **Reporting cutoff** nào cần dùng để lọc tháng 6 theo giờ Việt Nam?
2. Run A và run B có tổng lượt hoàn tất là bao nhiêu? Chênh lệch bao nhiêu?
3. Vì sao chạy cùng SQL vào hai ngày có thể ra hai kết quả dù SQL không đổi?
4. Muốn công bố run B là báo cáo chính thức và tái lập được, cần tối thiểu những thông tin nào?
5. Nếu chạy lại ngày 10/07 trên bảng current-state và thu được 1.251, có nên tự thay số 1.249 đã phát hành không?
6. Nếu có thêm dữ liệu thanh toán từ nguồn khác, chỉ lưu ngày chạy SQL cho hai hệ có đủ để nói hai nguồn nhất quán không?

### Tự đối chiếu

1. Lọc \([\text{01/06/2026 00:00 +07},\ \text{01/07/2026 00:00 +07})\); dùng event time và quy tắc trạng thái phù hợp.
2. A \(=750+490=\boxed{1.240}\); B \(=762+487=\boxed{1.249}\); chênh \(=+9\) với giải thích \(+12-3=+9\).
3. Vì bản ghi đến muộn và cập nhật trạng thái thay đổi **trạng thái dữ liệu được nhìn thấy tại từng lần trích xuất**. Snapshot nhất quán trong một run không ngăn hai run khác ngày đọc hai phiên bản khác nhau.
4. Cần business period/timezone, metric/query version, source snapshot hoặc bản export bất biến, run_id, thời gian, watermark, nguồn, tổng và kiểm tra khóa, trạng thái chốt, người phê duyệt và manifest. Để tái lập chính xác cần **dữ liệu phiên bản hoặc lịch sử đầy đủ**, không chỉ timestamp.
5. **Không tự thay.** Giữ bản 1.249 đã phát hành; điều tra hai bản ghi chênh, đánh giá quy tắc và phát hành bản đính chính khi có căn cứ và phê duyệt.
6. **Chưa đủ.** Phải xác minh độ trễ và snapshot/offset riêng của mỗi nguồn, cùng quy tắc business cutoff, cách join và giới hạn hoàn chỉnh.

## 16. Checklist dùng trước mỗi lần công bố và đối chiếu

~~~text
[ ] Đã chốt tên KPI, định nghĩa trạng thái, grain và phiên bản công thức.
[ ] Đã chốt period_start, period_end_exclusive và business timezone.
[ ] Đã phân biệt event_time, ingestion_time và system/update_time.
[ ] Đã kiểm tra dữ liệu đủ kỳ và đủ thời gian quan sát KPI.
[ ] Đã kiểm tra watermark, SLA và trạng thái batch từng nguồn.
[ ] Đã trích xuất trong một snapshot hoặc từ phiên bản bất biến.
[ ] Đã lưu run_id, source version, query/pipeline version và freeze_at.
[ ] Đã đối soát row count, distinct key, tổng và các nhóm không chồng lấn.
[ ] Đã xác minh các chênh lệch tới mức bản ghi hoặc lịch sử thay đổi.
[ ] Đã lưu dataset/manifest/checksum theo chính sách lưu giữ, phân quyền.
[ ] Đã phân biệt PRELIMINARY, FINAL và CORRECTED; có người phê duyệt.
[ ] Đã có quy trình xử lý late-arrival, backfill và đính chính sau chốt.
~~~

**Ghi nhớ:** Đối chiếu một báo cáo không chỉ là chạy lại câu truy vấn. Phải chốt **kỳ nghiệp vụ**, **trạng thái dữ liệu quan sát tại lần trích xuất**, **phiên bản công thức** và **bằng chứng nguồn đã đủ chín**. Khi lưu được những thông tin đó cùng bản dữ liệu có thể tái lập, nhóm DATA_ANALYTICS mới giải thích được vì sao một con số thay đổi và đưa ra khuyến nghị đáng tin cậy.
