# Phân biệt chỉ số tạm thời và kết quả đã hoàn tất cửa sổ

## Mục tiêu bài học

Trong module **DATA_QUALITY**, số liệu về **độ đầy đủ, tính hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** thường được tính liên tục trên các sự kiện đang đến. Một dashboard có thể hiển thị **100% bản ghi hợp lệ** lúc 10:05, sau đó giảm còn **83,33%** lúc 10:10, dù không có lỗi cấu hình nào. Vấn đề có thể chỉ là **mẫu số chưa ổn định**, dữ liệu đến muộn hoặc cửa sổ chưa có bằng chứng nguồn đã chốt.

Bài thuộc chương **Kiểm soát luồng**, chủ đề **“Phân biệt chỉ số tạm thời và kết quả đã hoàn tất cửa sổ”**. Người học sẽ phân biệt **kết quả tạm thời (provisional/early result)** với **cửa sổ đã đóng theo watermark**, **cửa sổ đã đối soát nguồn**, và **kết quả được phép công bố**. Bốn trạng thái này liên quan nhưng **không đồng nghĩa**.

Câu hỏi cốt lõi:

> Một hệ thống đã ngừng cập nhật cửa sổ không có nghĩa dữ liệu đã đến đủ; dữ liệu đến đủ cũng không có nghĩa tất cả dữ liệu hợp lệ hoặc consumer được phép sử dụng.

Sau bài học, người học có thể:

1. Giải thích **event time**, **ingestion/processing time**, **window**, **watermark**, **allowed lateness**, **as-of** và ý nghĩa của kết quả tạm thời.
2. Xác định các mốc **PROVISIONAL → CLOSED_BY_WATERMARK → FINAL_RECONCILED**, cùng trường hợp **CLOSED_AWAITING_MANIFEST** hoặc **CLOSED_SOURCE_GAP**.
3. Tách ba trục **tiến độ xử lý**, **completeness/reconciliation** và **quality/publication**.
4. Thiết kế metric có **mẫu số, mốc quan sát, trạng thái, phiên bản** để dashboard không trình bày số tạm như số cuối.
5. Thực hành PostgreSQL với **2 cửa sổ 5 phút × 4 checkpoint**, **13 event IDs**, **2 lần retry**, **2 lỗi nội dung** và **1 event quá muộn**.
6. Đối chiếu **10 ACCEPT + 2 INVALID + 1 TOO_LATE**, bảo toàn **2.660.000 VND** trong luồng dữ liệu giả định.
7. Viết **Java 17+** để kiểm tra invariant, finality và publication gate độc lập.
8. Xây quy trình **late correction, upsert/retraction, monitoring, backfill, audit** và truyền đạt kết quả có thể tin cậy.

---

## 1. “Tạm thời” và “hoàn tất” mô tả điều gì?

Một phép đo trên stream cần ít nhất ba loại chứng cứ khác nhau:

| Trục kiểm soát | Câu hỏi | Ví dụ trạng thái |
| --- | --- | --- |
| **Tiến độ event time** | Engine có còn nhận thêm event vào cửa sổ không? | `PROVISIONAL`, `CLOSED_BY_WATERMARK`. |
| **Độ đầy đủ nguồn** | Đã nhận đúng những event mà nguồn xác nhận thuộc kỳ chưa? | `MANIFEST_NOT_FINAL`, `SOURCE_GAP`, `SOURCE_RECONCILED`. |
| **Chất lượng và công bố** | Event có hợp lệ, số liệu có được đối soát, consumer có chấp nhận thiếu/quá muộn không? | `HOLD_QUALITY`, `PASS_PARTIAL`, `PASS_FULL`. |

**Từ “final” phải có phạm vi.** Nó có thể chỉ có nghĩa:

- **Final về phép gom cửa sổ:** engine đã kết thúc các lần cập nhật theo chính sách watermark hiện hành.
- **Final về tập nguồn được xác nhận:** source manifest/offset và tập event đã đối soát.
- **Final về số liệu được công bố:** đã vượt tất cả quality gate, version, deadline và consumer contract.

Một hệ thống có thể **FINAL_RECONCILED + HOLD_QUALITY**: cửa sổ không còn chờ event theo chính sách và nguồn đã khớp manifest, nhưng vẫn có bản ghi không hợp lệ.

### 1.1. Các tên trạng thái nên dùng rõ ràng

| State | Ý nghĩa chính xác | Có được gọi “báo cáo cuối đã tin cậy” không? |
| --- | --- | --- |
| **PROVISIONAL** | Cửa sổ còn mở, số liệu có thể tiếp tục thay đổi. | Không. |
| **CLOSED_AWAITING_MANIFEST** | Watermark đã đóng, nhưng nguồn chưa hoàn tất xác nhận. | Không. |
| **CLOSED_SOURCE_GAP** | Đã đóng, manifest có rồi nhưng số event/giá trị chưa khớp. | Không. |
| **FINAL_RECONCILED** | Đã đóng theo policy, manifest có hiệu lực và số liệu nguồn đã được đối soát. | Chưa đủ; còn quality gate. |
| **HOLD_QUALITY** | Có vi phạm chất lượng hoặc late exclusions không được consumer chấp nhận. | Không. |
| **PASS_PARTIAL** | Chỉ một phần dữ liệu đạt, consumer chấp nhận phạm vi thiếu có phê duyệt. | Chỉ đúng phạm vi đã công bố. |
| **PASS_FULL** | Đủ nguồn, đúng policy, không còn vi phạm bắt buộc, đã phê duyệt. | Có, với version/as-of cụ thể. |
| **CORRECTED_REVISION** | Có kết quả mới sau late replay/sửa lỗi, không ghi đè lịch sử. | Cần chấm lại các gate. |

**Đừng thiết kế một boolean `is_final` duy nhất** rồi dùng nó để cho phép cả báo cáo, thanh toán, cảnh báo và feature store. Ít nhất cần trạng thái **window_state**, **source_state** và **publish_gate**.

### 1.2. Vì sao nhầm hai loại số liệu gây thiệt hại?

Giả sử dashboard công bố tỷ lệ thiếu dữ liệu tại 10:05 là 0%, sau đó dữ liệu đến muộn mang giá trị NULL. Nếu báo cáo 0% như kết quả cuối, người dùng có thể:

- Đóng incident quá sớm.
- Kích hoạt thanh toán/delivery dựa trên tập đơn chưa đầy đủ.
- Ra quyết định phân bổ nguồn lực khi nhóm dữ liệu chậm chưa xuất hiện.
- Kết luận sai rằng chất lượng đã tăng/giảm, thực chất do thay đổi mẫu số.
- Ghi đè kết quả thời điểm trước và làm mất khả năng kiểm toán.
- Dùng một metric tạm để đánh giá SLA của toàn ngày.

Việc ghi “provisional” không làm dữ liệu vô dụng: số tạm hữu ích cho cảnh báo sớm, dự báo tải và điều phối. Nhưng phải chỉ rõ **khả năng sửa đổi**, **độ phủ hiện tại** và **giới hạn sử dụng**.

## 2. Cửa sổ được hình thành từ event time

### 2.1. Ba loại thời gian cần phân biệt

| Khái niệm | Field | Ví dụ |
| --- | --- | --- |
| **Event time** | `event_at` | Đơn phát sinh 10:04:30. |
| **Ingestion time** | `received_at` | Hệ thống nhận đơn 10:09:00. |
| **Processing time** | `processed_at` | Worker tính điểm 10:09:02. |
| **As-of checkpoint** | `as_of` | Snapshot chất lượng lúc 10:10:30. |
| **Manifest finalized** | `manifest_finalized_at` | Nguồn xác nhận đủ dữ liệu lúc 10:18. |
| **Consumer deadline** | `publish_due_at` | Báo cáo phải có trước 10:20. |

Đơn lúc 10:04:30 thuộc **cửa sổ event time** `[10:00,10:05)` dù đến lúc 10:09. Nếu đưa nó vào cửa sổ 10:05–10:10 dựa trên ingestion time thì **distribution theo thời điểm nghiệp vụ** bị sai.

Các mốc cần có timezone nhất quán; ví dụ thực hành dùng **Asia/Ho_Chi_Minh (UTC+07)**. Trong sản xuất, nên lưu instant chuẩn và phiên bản quy tắc timezone/business calendar, tránh để timezone hệ điều hành quyết định kỳ.

### 2.2. Cửa sổ ví dụ

Ta dùng hai **tumbling windows** không chồng nhau:

\[
W_1=[10{:}00,10{:}05),\qquad
W_2=[10{:}05,10{:}10).
\]

Sự kiện đúng **10:05:00** thuộc **W2**. Ký hiệu `[start,end)` bao gồm `start` và loại `end`.

Nếu dùng **sliding window**, một event có thể thuộc nhiều cửa sổ và **tổng `COUNT` của các cửa sổ không bằng số distinct event của toàn kỳ**. Nếu dùng **session window**, event đến muộn có thể làm gộp hai sessions. Vì vậy, không áp dụng bất biến của tumbling window trực tiếp cho mọi mô hình cửa sổ.

### 2.3. Watermark là tiến độ, không phải xác nhận nguồn

**Watermark** là tín hiệu của engine về tiến độ event time, thường dùng để quyết định khi nào xử lý/đóng cửa sổ.

Với chính sách minh họa **allowed lateness = 0**:

\[
\operatorname{windowClosed}(W,t)
\iff \mathrm{watermark}(t)\ge W_{\mathrm{end}}.
\]

Một event mới đến khi cửa sổ đã đóng sẽ được chuyển sang **late side output/quarantine**, không tự cộng vào aggregation đã chốt.

Nhưng **watermark có thể không phản ánh mọi nguồn**: một partition bị im lặng, một upstream còn backlog hoặc một bản ghi thất lạc có thể khiến cửa sổ đóng dù chưa nhận đủ. Vì vậy:

\[
\boxed{\text{Watermark closed}\not\Rightarrow\text{Source complete}}.
\]

**Source complete** cần thêm bằng chứng như manifest độc lập, source event IDs/offsets, checksum và source-finalization theo đúng partition.

### 2.4. Một event cũ vẫn có thể được nhận trước lúc cửa sổ đóng

Không dùng phép kiểm tra đơn giản `event_at < watermark` để tự tuyên bố TOO_LATE. Quy tắc ở bài là:

\[
\operatorname{TooLate}(e)
\iff \mathrm{watermark\_at\_arrival}(e)
\ge \operatorname{windowEnd}(e).
\]

Ví dụ E06 xảy ra **10:04:30**, đến lúc **10:09:00** và watermark lúc nhận chỉ **10:04:40**, **nhỏ hơn 10:05** nên vẫn được chấp nhận vào W1. Đây là event **đến chậm/sai thứ tự nhưng vẫn trong cửa sổ được phép nhận**, không phải event quá muộn.

Ngược lại E07 xảy ra **10:03:20** nhưng chỉ đến **10:17**, lúc watermark đã vượt **10:05**, nên là **TOO_LATE** trong chính sách minh họa.

### 2.5. Allowed lateness và update firing

Một engine có thể cho phép cập nhật trong một **grace period**. Khi đó chính sách đóng hoàn toàn có thể dùng:

\[
\mathrm{watermark}\ge
\mathrm{windowEnd}+\mathrm{allowedLateness}.
\]

Tùy framework và trigger, có thể có:

- **Early firing:** phát chỉ số tạm trước khi đóng.
- **On-time firing:** phát khi watermark vượt cuối cửa sổ.
- **Late firing:** phát bản sửa khi event tới trong grace.
- **Discarding mode:** mỗi firing chỉ gồm delta kể từ lần phát trước.
- **Accumulating mode:** mỗi firing mang aggregate tới thời điểm đó.
- **Accumulating and retracting:** gửi thêm lệnh rút kết quả cũ để downstream không cộng hai lần.

**Tên “final” không đồng nhất giữa các thư viện.** Consumer cần biết **trigger + accumulation mode + allowed lateness + policy version**, không suy ngữ nghĩa chỉ từ một cờ `is_final=true`.

## 3. Vòng đời kết quả: từ early result tới số được phê duyệt

### 3.1. Ba trục độc lập

| Watermark | Manifest | Chất lượng | Kết luận |
| --- | --- | --- | --- |
| Chưa đóng | Chưa chốt | Chưa biết/đang đo | **PROVISIONAL**. |
| Đã đóng | Chưa chốt | Có/không lỗi | **CLOSED_AWAITING_MANIFEST**. |
| Đã đóng | Chốt nhưng thiếu event | Có thể toàn bộ event đã nhận đều hợp lệ | **CLOSED_SOURCE_GAP**. |
| Đã đóng | Khớp count/amount/keys | Có lỗi critical | **FINAL_RECONCILED + HOLD_QUALITY**. |
| Đã đóng | Khớp | Không có lỗi bắt buộc | **FINAL_RECONCILED + PASS_FULL**, còn xét SLA/publish. |
| Đã đóng | Khớp | Có lỗi nhưng consumer chấp nhận phần hợp lệ | **PASS_PARTIAL**, nhãn phạm vi bắt buộc. |

Các cột “manifest khớp” phải được hiểu theo **đúng hợp đồng**. Count và amount trùng chưa chứng minh tập **event IDs** bằng nhau nếu có một ID thiếu và một ID thừa cùng giá trị. Production có thể cần thêm **set equality, checksums, source sequence/offset range**.

### 3.2. Finality không xóa tính kịp thời lịch sử

Nếu tại 10:16 hệ thống có đủ dữ liệu và công bố muộn so với deadline 10:15:

- **Completeness cuối** có thể đạt.
- **Timeliness/SLA** vẫn vi phạm.

Nếu sau đó backfill thành công thì **không xóa mốc vi phạm**. Công bố trạng thái **RECOVERED_LATE**, timestamp và phiên bản corrected snapshot. Việc đủ dữ liệu sau cùng không làm cho một consumer đã ra quyết định lúc trước tự nhiên nhận được dữ liệu đúng hạn.

### 3.3. Final không có nghĩa bất biến vĩnh viễn

Các trường hợp vẫn cần thay kết quả “final”:

1. Source phát correction/CDC update có authority.
2. Phát hiện lỗi logic đo lường hoặc phiên bản rule.
3. Producer gửi sự kiện quá muộn và policy cho phép sửa hồi tố.
4. Reference data được sửa theo effective time.
5. Sự cố hồi phục state/checkpoint khiến thiếu hoặc nhân bản output.
6. Điều chỉnh quy định nghiệp vụ sau phê duyệt.

Cách làm đúng là **phát revision/retraction** theo hợp đồng, không âm thầm cập nhật số “cuối” của ngày trước để dashboard trở nên không thể kiểm toán.

## 4. Tỷ lệ tạm thời phải có mẫu số và điều kiện dừng

Một tỷ lệ chất lượng trên stream có dạng:

\[
r(t,W)=\frac{\text{số event đạt điều kiện tại }(t,W)}
{\text{số event thuộc mẫu đánh giá tại }(t,W)}.
\]

Nếu cả tử và mẫu thay đổi, tỷ lệ có thể tăng hoặc giảm khi không có dữ liệu cũ nào bị sửa.

### 4.1. Bốn mẫu số thường bị nhầm

| Metric | Tử số | Mẫu số | Diễn giải |
| --- | --- | --- | --- |
| `retry_rate` | Số lần giao exact retry dư | **Raw deliveries** | Hiệu ứng delivery, không phải tỷ lệ đơn lỗi. |
| `content_invalid_rate` | Event vi phạm rule nội dung | **Distinct source events đã đánh giá** | Lỗi field được xác minh. |
| `too_late_rate` | Distinct event quá muộn | **Distinct source events đã quan sát** | Bị loại theo policy cửa sổ. |
| `accepted_rate` | Event được nhận vào nhánh hợp lệ | **Distinct source events đã quan sát** | Khả năng sử dụng quan sát được. |
| `admitted_content_pass_rate` | Event đạt nội dung trong cửa sổ | **Events không bị TOO_LATE** | Chất lượng nội dung của tập được phép vào window. |
| `source_coverage` | Event IDs nhận được theo contract | **Manifest expected**, khi finalized | Độ đầy đủ nguồn. |
| `publish_coverage` | Event IDs thực sự được công bố | **Manifest expected** | Phạm vi kết quả consumer nhận được. |

Ví dụ W1 lúc 10:10:30 có **5/6 ≈ 83,33%** accepted trên sáu event đã quan sát. Lúc 10:21 có thêm E07 quá muộn, tỷ lệ **5/7 ≈ 71,43%** nếu tính trên toàn bộ event nguồn. Điều này **không chứng minh** nội dung năm event cũ xấu đi: tập nguồn đã quan sát tăng và có một event bị loại do policy.

Nếu chỉ xét **event được tiếp nhận đúng cửa sổ**, W1 vẫn có **5/6 ≈ 83,33%** content-pass. Hai tỷ lệ 71,43% và 83,33% đo **hai population khác nhau**, đều cần tên và mẫu số rõ.

### 4.2. Đừng đánh dấu 100% từ một event là chất lượng hoàn hảo

W2 lúc 10:05:30 chỉ nhận **một event hợp lệ**: accepted rate trên mẫu đã nhận là **1/1 = 100%**. Chỉ số này **PROVISIONAL**, không thể tuyên bố cả cửa sổ đạt chất lượng. Sau đó W2 nhận thêm năm event, có một event sai amount.

Khi hiển thị số tạm, kèm ít nhất:

- `numerator` và `denominator`, không chỉ phần trăm.
- `as_of`, `window_start/end`, `watermark_at_as_of`.
- `expected_count` chỉ khi có manifest finalized.
- `window_state` và `manifest_state`.
- `rule_set_version`, `source_snapshot_id`, `tenant/source`.
- `revision` và liệu số liệu có thể bị sửa.
- Mốc **readiness/consumer deadline** riêng.

## 5. Hợp đồng nguồn và sink để phân biệt kết quả cuối

### 5.1. Manifest độc lập

Một nguồn có thể cung cấp:

- Danh sách window/partition bắt buộc.
- Số event unique theo namespace và grain.
- Source event IDs, offsets/sequence ranges, checksum, sum theo currency.
- Mốc nguồn đã chốt.
- Source snapshot và rule/contract version.
- Số event bị hủy/tombstone hoặc bù đắp có version.

**Không tự lấy `COUNT(*)` của stream đã nhận làm `expected_count`**. Nếu mất toàn bộ một partition và tạo expected từ tập đã nhận, cửa sổ vẫn “đủ 100%” giả.

Manifest có thể tới **sau khi watermark đã đóng**: đây không phải lỗi thiết kế bắt buộc, nhưng phải có trạng thái **CLOSED_AWAITING_MANIFEST** và thời hạn/owner xử lý.

### 5.2. Kiểm tra đúng grain và lineage

Khóa cần phân biệt:

- `raw_delivery_id`: mỗi lần broker/connector giao vật lý.
- `(tenant_id,source_event_id)`: một logical event đã dedupe.
- `(tenant_id,business_key,source_version)`: phiên bản nghiệp vụ/CDC.
- `(window_start,metric_version)`: trạng thái aggregate.
- `(window_start,policy_version,revision)`: bản phát hành có thể kiểm toán.

**Không dùng source event ID để tự gộp CDC UPDATE/DELETE** nếu chúng là event có semantics khác nhau. Không dùng bản retry làm tăng volume hoặc doanh thu.

### 5.3. Dữ liệu đến sau checkpoint không được làm thay đổi ảnh chụp quá khứ

Một snapshot tại `as_of=10:05:30` chỉ được dùng những event đã nhận **tới 10:05:30**, manifest đã finalized tới mốc đó và watermark/progress tương ứng. Event E07 đến 10:17 không được đưa ngược vào lần tính 10:05:30.

Khi tính lại dashboard sau này, phải giữ `as_of` và input policy, tránh **hindsight leakage**. Nếu mục tiêu là báo số mới đã điều chỉnh, tạo **corrected revision**, không ghi đè kết quả đã công bố.

## 6. Bộ dữ liệu thực hành và kết quả mong đợi

Ví dụ dùng **PostgreSQL 14+ trong cùng một session**, không cần Kafka/Flink chạy thật. Các bảng tạm mô phỏng đầy đủ giao nhận, watermark và manifest để người học kiểm tra các phép tính.

**Ngày nghiệp vụ:** 09/12/2026 theo giờ Việt Nam. **Hai cửa sổ event time:**

- **W1:** `[10:00,10:05)`.
- **W2:** `[10:05,10:10)`.

**Bốn checkpoint:**

- **10:05:30:** cả hai provisional.
- **10:10:30:** W1 đóng theo watermark nhưng **chưa có manifest**, W2 còn mở.
- **10:16:00:** W2 đã đóng, đã khớp manifest, nhưng còn lỗi amount; W1 vẫn chờ manifest.
- **10:21:00:** manifest W1 đã chốt, event E07 đã tới nhưng **quá muộn** để vào output cửa sổ v1; cả hai window có thể **FINAL_RECONCILED**, publication vẫn **HOLD_QUALITY** theo hợp đồng nghiêm ngặt.

**Bằng chứng nguồn cuối:**

| Cửa sổ | Manifest unique events | Reported amount theo nguồn |
| --- | ---: | ---: |
| W1 | **7** | **1.160.000 VND** |
| W2 | **6** | **1.500.000 VND** |
| **Tổng** | **13** | **2.660.000 VND** |

Có **2 retry kỹ thuật** (E02, E09) làm raw deliveries = 15; **E03** thiếu customer, **E10** amount sai công thức, **E07** đến sau cửa sổ. Cuối cùng:

\[
13=10_{\mathrm{ACCEPT}}+2_{\mathrm{INVALID}}+
1_{\mathrm{TOO\_LATE}}.
\]

\[
2.660.000=2.050.000+450.000+160.000\ \mathrm{VND}.
\]

Tổng này là **giá trị reported từ nguồn**, không có nghĩa E10 với amount sai đã được xác minh chính xác.

## 7. PostgreSQL: mô phỏng các cửa sổ và dữ liệu nguồn

### 7.1. Danh sách cửa sổ độc lập

~~~sql
CREATE TEMP TABLE scheduled_windows (
    window_start timestamptz PRIMARY KEY,
    window_end timestamptz NOT NULL,
    CHECK (window_end > window_start)
);

INSERT INTO scheduled_windows VALUES
    (TIMESTAMPTZ '2026-12-09 10:00:00+07',
     TIMESTAMPTZ '2026-12-09 10:05:00+07'),
    (TIMESTAMPTZ '2026-12-09 10:05:00+07',
     TIMESTAMPTZ '2026-12-09 10:10:00+07');

SELECT *
FROM scheduled_windows
ORDER BY window_start;
~~~

Danh sách này không lấy từ bảng event. Nếu một window không nhận event nào, nó vẫn phải xuất hiện để phân biệt **0 quan sát** với **0 event kỳ vọng đã xác minh**.

### 7.2. Manifest đến bất đồng bộ

~~~sql
CREATE TEMP TABLE source_window_manifest (
    window_start timestamptz PRIMARY KEY
        REFERENCES scheduled_windows(window_start),
    expected_unique bigint NOT NULL CHECK (expected_unique >= 0),
    expected_amount_vnd numeric(18,0) NOT NULL
        CHECK (expected_amount_vnd >= 0),
    finalized_at timestamptz NOT NULL,
    source_snapshot_version text NOT NULL
);

INSERT INTO source_window_manifest VALUES
    (TIMESTAMPTZ '2026-12-09 10:00:00+07',
     7,1160000,
     TIMESTAMPTZ '2026-12-09 10:18:00+07',
     'manifest-source-v1'),
    (TIMESTAMPTZ '2026-12-09 10:05:00+07',
     6,1500000,
     TIMESTAMPTZ '2026-12-09 10:15:00+07',
     'manifest-source-v1');
~~~

**W1 manifest chỉ có thể xem là finalized từ 10:18**, muộn hơn thời điểm đóng cửa sổ W1. W2 manifest finalized từ 10:15. Lúc 10:10:30 **không** được đưa expected của W1/W2 vào kết luận dù dữ liệu fixture trên máy đã chứa bảng manifest.

Trong production, manifest cần có phạm vi tenant/partition/source, checksum/ID coverage, chữ ký/version và quyền xác nhận. Bộ dữ liệu giả định này mô phỏng **bằng chứng số lượng và tổng reported amount**, không thay thế kiểm tra tập ID nguồn của hệ thống thật.

### 7.3. Watermark progression

~~~sql
CREATE TEMP TABLE watermark_progress (
    observed_at timestamptz PRIMARY KEY,
    watermark_at timestamptz NOT NULL
);

INSERT INTO watermark_progress VALUES
    ('2026-12-09 10:00:00+07','2026-12-09 09:59:00+07'),
    ('2026-12-09 10:05:00+07','2026-12-09 10:03:30+07'),
    ('2026-12-09 10:08:30+07','2026-12-09 10:04:40+07'),
    ('2026-12-09 10:10:00+07','2026-12-09 10:07:00+07'),
    ('2026-12-09 10:13:30+07','2026-12-09 10:11:00+07'),
    ('2026-12-09 10:18:00+07','2026-12-09 10:14:00+07');

SELECT observed_at, watermark_at
FROM watermark_progress
ORDER BY observed_at;
~~~

Watermark trong fixture **đơn điệu và đã được tổng hợp hợp lệ**. Ở hệ thống nhiều partitions, không lấy **MAX** của các partition để đóng cửa sổ nếu một partition chậm chưa được đánh dấu idle theo policy. Cần quản lý partition watermarks, idleness, grace period và source ordering.

### 7.4. Ghi raw deliveries (13 event IDs + 2 retries)

~~~sql
CREATE TEMP TABLE raw_deliveries (
    raw_delivery_id bigint
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_event_id text NOT NULL,
    tenant_id text NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    customer_id text,
    quantity integer,
    unit_price_vnd numeric(18,0),
    reported_amount_vnd numeric(18,0)
);

INSERT INTO raw_deliveries (
    source_event_id, tenant_id, event_at, received_at,
    customer_id, quantity, unit_price_vnd, reported_amount_vnd
)
VALUES
    ('E01','A','2026-12-09 10:00:20+07','2026-12-09 10:00:35+07',
     'C01',1,100000,100000),
    ('E02','A','2026-12-09 10:01:00+07','2026-12-09 10:01:15+07',
     'C02',1,150000,150000),
    ('E03','B','2026-12-09 10:01:40+07','2026-12-09 10:01:50+07',
     NULL,1,180000,180000),
    ('E04','A','2026-12-09 10:02:10+07','2026-12-09 10:02:20+07',
     'C04',2,60000,120000),
    ('E05','B','2026-12-09 10:04:00+07','2026-12-09 10:04:10+07',
     'C05',1,200000,200000),
    ('E06','B','2026-12-09 10:04:30+07','2026-12-09 10:09:00+07',
     'C06',1,250000,250000),
    ('E07','A','2026-12-09 10:03:20+07','2026-12-09 10:17:00+07',
     'C07',1,160000,160000),
    ('E08','A','2026-12-09 10:05:10+07','2026-12-09 10:05:20+07',
     'C08',1,300000,300000),
    ('E09','B','2026-12-09 10:05:40+07','2026-12-09 10:06:00+07',
     'C09',2,110000,220000),
    ('E10','B','2026-12-09 10:06:10+07','2026-12-09 10:07:00+07',
     'C10',2,125000,270000),
    ('E11','A','2026-12-09 10:07:50+07','2026-12-09 10:09:20+07',
     'C11',1,140000,140000),
    ('E12','B','2026-12-09 10:08:40+07','2026-12-09 10:11:00+07',
     'C12',1,310000,310000),
    ('E13','A','2026-12-09 10:09:10+07','2026-12-09 10:12:30+07',
     'C13',2,130000,260000);

-- Hai exact retries; giữ nguyên event time và nghiệp vụ.
INSERT INTO raw_deliveries (
    source_event_id, tenant_id, event_at, received_at,
    customer_id, quantity, unit_price_vnd, reported_amount_vnd
)
SELECT
    source_event_id, tenant_id, event_at,
    CASE
        WHEN source_event_id = 'E02'
            THEN TIMESTAMPTZ '2026-12-09 10:04:20+07'
        ELSE TIMESTAMPTZ '2026-12-09 10:06:30+07'
    END,
    customer_id, quantity, unit_price_vnd, reported_amount_vnd
FROM raw_deliveries
WHERE source_event_id IN ('E02','E09');

SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT (tenant_id,source_event_id))
        AS unique_source_events,
    SUM(reported_amount_vnd) AS raw_reported_amount
FROM raw_deliveries;
~~~

Kết quả cuối: **15 raw deliveries**, **13 distinct source events**, **3.030.000 VND** tổng raw. Số tiền raw bị cộng thêm **150.000 + 220.000 VND** do retry, không phải doanh thu nguồn unique.

### 7.5. Phát hiện conflicting retries trước khi chọn canonical

~~~sql
CREATE TEMP VIEW delivery_integrity AS
SELECT
    tenant_id, source_event_id,
    COUNT(*) AS raw_copies,
    COUNT(DISTINCT ROW(
        event_at, customer_id, quantity,
        unit_price_vnd, reported_amount_vnd
    )) AS distinct_payloads
FROM raw_deliveries
GROUP BY tenant_id, source_event_id;

SELECT *
FROM delivery_integrity
WHERE raw_copies > 1
ORDER BY tenant_id, source_event_id;
~~~

Kết quả E02 và E09 đều có **raw_copies=2, distinct_payloads=1**. Cùng event ID mà **payload khác** phải **BLOCK/HOLD**, không chọn tùy tiện bản đến trước hoặc sau.

Fixture giả định `source_event_id` là identity bất biến của một sự kiện. Trong hệ thống CDC có UPDATE/DELETE, cần namespace, source transaction/version, operation type và cách chọn current-state riêng, không gộp mọi lần xuất hiện của một business key thành duplicate.

### 7.6. Giữ bản nhận đầu tiên và xác định watermark khi nó tới

~~~sql
CREATE TEMP VIEW canonical_source_events AS
WITH ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, source_event_id
            ORDER BY received_at, raw_delivery_id
        ) AS rn
    FROM raw_deliveries r
)
SELECT
    tenant_id, source_event_id, event_at,
    received_at AS first_received_at,
    customer_id, quantity, unit_price_vnd,
    reported_amount_vnd
FROM ranked
WHERE rn = 1;

-- Đảm bảo không có event ngoài hai window được giao.
SELECT COUNT(*) AS out_of_scope_unique_events
FROM canonical_source_events e
LEFT JOIN scheduled_windows w
  ON e.event_at >= w.window_start
 AND e.event_at < w.window_end
WHERE w.window_start IS NULL;

CREATE TEMP VIEW classified_source_events AS
SELECT
    e.*,
    w.window_start,
    w.window_end,
    wm.watermark_at AS watermark_at_arrival,
    CASE
        WHEN wm.watermark_at IS NULL
            THEN 'UNKNOWN_WATERMARK'
        WHEN wm.watermark_at >= w.window_end
            THEN 'TOO_LATE'
        WHEN NULLIF(BTRIM(e.customer_id),'') IS NULL
            THEN 'MISSING_CUSTOMER'
        WHEN e.quantity IS NULL OR e.quantity <= 0
          OR e.unit_price_vnd IS NULL
          OR e.unit_price_vnd <= 0
          OR e.reported_amount_vnd IS NULL
          OR e.reported_amount_vnd < 0
            THEN 'INVALID_DOMAIN'
        WHEN e.reported_amount_vnd
             IS DISTINCT FROM
             (e.quantity * e.unit_price_vnd)
            THEN 'AMOUNT_MISMATCH'
        ELSE 'ACCEPT'
    END AS outcome
FROM canonical_source_events e
JOIN scheduled_windows w
  ON e.event_at >= w.window_start
 AND e.event_at < w.window_end
LEFT JOIN LATERAL (
    SELECT p.watermark_at
    FROM watermark_progress p
    WHERE p.observed_at <= e.first_received_at
    ORDER BY p.observed_at DESC
    LIMIT 1
) wm ON TRUE;
~~~

**Điều kiện để chạy thật:** phải **BLOCK preflight** khi còn `out_of_scope_unique_events>0`, `distinct_payloads>1` hoặc event identity chưa rõ. Truy vấn `JOIN scheduled_windows` làm mất event ngoài phạm vi; phép kiểm tra anti-join phía trên bảo đảm chúng không biến mất im lặng.

Trong hệ thống streaming thật, **watermark_at_arrival phải được lưu từ engine lúc xử lý**, không tra cứu một watermark hiện tại sau này. Bảng `watermark_progress` trong fixture là lịch sử minh họa dùng để tái hiện quyết định tại thời điểm event vào luồng.

### 7.7. Kiểm tra outcome trước khi tổng hợp

~~~sql
SELECT
    window_start, source_event_id,
    event_at, first_received_at,
    watermark_at_arrival, outcome,
    reported_amount_vnd
FROM classified_source_events
ORDER BY window_start, source_event_id;

SELECT
    window_start, outcome,
    COUNT(*) AS event_count,
    SUM(reported_amount_vnd) AS reported_amount_vnd
FROM classified_source_events
GROUP BY window_start, outcome
ORDER BY window_start, outcome;
~~~

Kết quả cuối:

| Window | Outcome | IDs | Số sự kiện | Reported amount |
| --- | --- | --- | ---: | ---: |
| W1 | ACCEPT | E01, E02, E04, E05, E06 | **5** | **820.000 VND** |
| W1 | MISSING_CUSTOMER | E03 | **1** | **180.000 VND** |
| W1 | TOO_LATE | E07 | **1** | **160.000 VND** |
| W2 | ACCEPT | E08, E09, E11, E12, E13 | **5** | **1.230.000 VND** |
| W2 | AMOUNT_MISMATCH | E10 | **1** | **270.000 VND** |
| **Tổng** | **ACCEPT** | | **10** | **2.050.000 VND** |
| **Tổng** | **INVALID** | | **2** | **450.000 VND** |
| **Tổng** | **TOO_LATE** | | **1** | **160.000 VND** |

E10 có `quantity=2` và `unit_price=125.000`, vì thế tính ra **250.000 VND**, không bằng reported **270.000 VND**. Ta giữ giá trị reported **270.000** trong dòng nguồn/quarantine để đối soát, **không tự sửa** nếu chưa có authoritative correction.

E07 vẫn thuộc **W1 theo event time**, nhưng vì đến khi W1 đã đóng nên nó nằm ở **late side output**, không được cộng vào accepted output của W1 dưới policy hiện hành.

## 8. PostgreSQL: tính bốn checkpoint mà không nhìn trước tương lai

### 8.1. View snapshot theo đúng as-of

Ví dụ dùng lịch checkpoint; SQL tính từ **lịch cửa sổ độc lập**, lấy raw/events đã nhận trước `as_of` và chỉ xuất hiện expected khi nguồn đã finalized.

~~~sql
CREATE TEMP VIEW stream_window_snapshots AS
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-09 10:05:30+07'),
        (TIMESTAMPTZ '2026-12-09 10:10:30+07'),
        (TIMESTAMPTZ '2026-12-09 10:16:00+07'),
        (TIMESTAMPTZ '2026-12-09 10:21:00+07')
),
scope AS (
    SELECT
        c.as_of,
        w.window_start,
        w.window_end,
        p.watermark_at AS watermark_at_as_of,
        m.expected_unique,
        m.expected_amount_vnd,
        m.source_snapshot_version
    FROM checkpoints c
    CROSS JOIN scheduled_windows w
    LEFT JOIN LATERAL (
        SELECT p.watermark_at
        FROM watermark_progress p
        WHERE p.observed_at <= c.as_of
        ORDER BY p.observed_at DESC
        LIMIT 1
    ) p ON TRUE
    LEFT JOIN source_window_manifest m
      ON m.window_start = w.window_start
     AND m.finalized_at <= c.as_of
),
event_stats AS (
    SELECT
        s.as_of,
        s.window_start,
        COUNT(*) AS source_unique,
        COUNT(*) FILTER (
            WHERE e.outcome = 'ACCEPT'
        ) AS accepted,
        COUNT(*) FILTER (
            WHERE e.outcome NOT IN ('ACCEPT','TOO_LATE')
        ) AS invalid,
        COUNT(*) FILTER (
            WHERE e.outcome = 'TOO_LATE'
        ) AS too_late,
        COALESCE(SUM(e.reported_amount_vnd),0)
            AS source_amount,
        COALESCE(SUM(e.reported_amount_vnd)
            FILTER (WHERE e.outcome = 'ACCEPT'),0)
            AS accepted_amount,
        COALESCE(SUM(e.reported_amount_vnd)
            FILTER (
                WHERE e.outcome NOT IN ('ACCEPT','TOO_LATE')
            ),0) AS invalid_amount,
        COALESCE(SUM(e.reported_amount_vnd)
            FILTER (WHERE e.outcome = 'TOO_LATE'),0)
            AS too_late_amount
    FROM scope s
    JOIN classified_source_events e
      ON e.window_start = s.window_start
     AND e.first_received_at <= s.as_of
    GROUP BY s.as_of, s.window_start
),
raw_stats AS (
    SELECT
        s.as_of, s.window_start,
        COUNT(*) AS raw_deliveries
    FROM scope s
    JOIN raw_deliveries r
      ON r.event_at >= s.window_start
     AND r.event_at < s.window_end
     AND r.received_at <= s.as_of
    GROUP BY s.as_of, s.window_start
),
numbers AS (
    SELECT
        s.*,
        COALESCE(r.raw_deliveries,0) AS raw_deliveries,
        COALESCE(e.source_unique,0) AS source_unique,
        COALESCE(e.accepted,0) AS accepted,
        COALESCE(e.invalid,0) AS invalid,
        COALESCE(e.too_late,0) AS too_late,
        COALESCE(e.source_amount,0) AS source_amount,
        COALESCE(e.accepted_amount,0) AS accepted_amount,
        COALESCE(e.invalid_amount,0) AS invalid_amount,
        COALESCE(e.too_late_amount,0) AS too_late_amount
    FROM scope s
    LEFT JOIN event_stats e
      ON e.as_of = s.as_of
     AND e.window_start = s.window_start
    LEFT JOIN raw_stats r
      ON r.as_of = s.as_of
     AND r.window_start = s.window_start
),
states AS (
    SELECT
        n.*,
        raw_deliveries - source_unique AS exact_retry_copies,
        source_unique - too_late AS ontime_admitted,
        CASE
            WHEN watermark_at_as_of IS NULL
                THEN 'UNKNOWN_WATERMARK'
            WHEN watermark_at_as_of < window_end
                THEN 'PROVISIONAL'
            ELSE 'CLOSED_BY_WATERMARK'
        END AS window_state,
        CASE
            WHEN expected_unique IS NULL
                THEN 'MANIFEST_NOT_FINAL'
            WHEN source_unique < expected_unique
                THEN 'SOURCE_GAP'
            WHEN source_unique > expected_unique
                THEN 'SOURCE_OVER_EXPECTED'
            WHEN source_amount <> expected_amount_vnd
                THEN 'SOURCE_AMOUNT_MISMATCH'
            ELSE 'SOURCE_RECONCILED'
        END AS source_state
    FROM numbers n
)
SELECT
    t.*,
    CASE
        WHEN window_state = 'UNKNOWN_WATERMARK'
            THEN 'HOLD_WATERMARK'
        WHEN window_state = 'PROVISIONAL'
            THEN 'PROVISIONAL'
        WHEN source_state = 'MANIFEST_NOT_FINAL'
            THEN 'CLOSED_AWAITING_MANIFEST'
        WHEN source_state <> 'SOURCE_RECONCILED'
            THEN 'CLOSED_SOURCE_GAP'
        ELSE 'FINAL_RECONCILED'
    END AS finality_state,
    CASE
        WHEN raw_deliveries < source_unique
          OR source_unique <> accepted + invalid + too_late
          OR source_amount <>
              accepted_amount + invalid_amount + too_late_amount
            THEN 'BLOCK_INVARIANT'
        WHEN window_state <> 'CLOSED_BY_WATERMARK'
            THEN 'HOLD_WINDOW_OPEN'
        WHEN source_state = 'MANIFEST_NOT_FINAL'
            THEN 'HOLD_MANIFEST'
        WHEN source_state <> 'SOURCE_RECONCILED'
            THEN 'HOLD_SOURCE_GAP'
        WHEN invalid > 0 OR too_late > 0
            THEN 'HOLD_QUALITY'
        ELSE 'PASS_FULL'
    END AS publish_gate
FROM states t;
~~~

**Hai điểm cần nhớ:**

1. `outcome` của một event dựa vào **watermark tại lần nhận đầu tiên**, không dùng watermark mới nhất ở mọi checkpoint để hồi tố đánh giá E06.
2. `expected_unique`/`expected_amount_vnd` là **NULL trước khi manifest finalized**, không biến thành số 0 hoặc số quan sát.

View này là **mô phỏng SQL dùng dữ liệu lịch sử**. Một streaming engine thật có thể phát early/late triggers khác nhau; cần đảm bảo code engine và SQL audit thống nhất **policy**, đặc biệt khi allowed lateness khác 0.

### 8.2. Kết quả theo từng cửa sổ và checkpoint

~~~sql
SELECT
    as_of,
    window_start,
    raw_deliveries, source_unique,
    accepted, invalid, too_late,
    source_amount,
    expected_unique,
    window_state, source_state,
    finality_state, publish_gate
FROM stream_window_snapshots
ORDER BY as_of, window_start;
~~~

| As-of | Window | Raw | Unique | ACCEPT | INVALID | TOO_LATE | Finality |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **10:05:30** | W1 | 6 | 5 | 4 | 1 | 0 | PROVISIONAL |
| **10:05:30** | W2 | 1 | 1 | 1 | 0 | 0 | PROVISIONAL |
| **10:10:30** | W1 | 7 | 6 | 5 | 1 | 0 | CLOSED_AWAITING_MANIFEST |
| **10:10:30** | W2 | 5 | 4 | 3 | 1 | 0 | PROVISIONAL |
| **10:16:00** | W1 | 7 | 6 | 5 | 1 | 0 | CLOSED_AWAITING_MANIFEST |
| **10:16:00** | W2 | 7 | 6 | 5 | 1 | 0 | FINAL_RECONCILED |
| **10:21:00** | W1 | 8 | 7 | 5 | 1 | 1 | FINAL_RECONCILED |
| **10:21:00** | W2 | 7 | 6 | 5 | 1 | 0 | FINAL_RECONCILED |

**Tất cả các hàng `FINAL_RECONCILED` đều có `publish_gate=HOLD_QUALITY`** trong policy strict vì vẫn có lỗi nội dung hoặc event quá muộn.

Kết quả W1 lúc 10:10:30 là ví dụ trung tâm: **watermark đã đóng W1 nhưng manifest chưa finalized**. Không được quảng bá là “100% hoàn tất”. Chỉ đến 10:21, sau E07 và manifest W1, mới có bằng chứng **đủ nguồn**, mặc dù E07 không được đưa vào accepted output.

### 8.3. Tổng hợp theo checkpoint

~~~sql
SELECT
    as_of,
    SUM(raw_deliveries) AS raw_deliveries,
    SUM(source_unique) AS source_unique,
    SUM(exact_retry_copies) AS retries,
    SUM(accepted) AS accepted,
    SUM(invalid) AS invalid,
    SUM(too_late) AS too_late,
    SUM(source_amount) AS source_amount,
    SUM(accepted_amount) AS accepted_amount,
    SUM(invalid_amount) AS invalid_amount,
    SUM(too_late_amount) AS too_late_amount,
    COUNT(*) FILTER (
        WHERE expected_unique IS NULL
    ) AS windows_without_final_manifest
FROM stream_window_snapshots
GROUP BY as_of
ORDER BY as_of;
~~~

| Checkpoint | Raw | Unique | Retry | ACCEPT | INVALID | TOO_LATE | Reported amount |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **10:05:30** | **7** | **6** | 1 | 5 | 1 | 0 | **1.050.000 VND** |
| **10:10:30** | **12** | **10** | 2 | 8 | 2 | 0 | **1.930.000 VND** |
| **10:16:00** | **14** | **12** | 2 | 10 | 2 | 0 | **2.500.000 VND** |
| **10:21:00** | **15** | **13** | 2 | 10 | 2 | 1 | **2.660.000 VND** |

Điểm đáng chú ý: từ 10:16 sang 10:21, `unique` tăng 12 → 13 và `source_amount` tăng 2.500.000 → 2.660.000, nhưng `accepted` **giữ 10** vì E07 chỉ được ghi vào **TOO_LATE**.

### 8.4. Kiểm tra invariant bằng SQL

~~~sql
SELECT
    as_of,
    window_start,
    raw_deliveries,
    source_unique,
    accepted, invalid, too_late,
    raw_deliveries - source_unique AS retry_copies,
    source_unique - (accepted + invalid + too_late)
        AS event_count_delta,
    source_amount
        - (accepted_amount + invalid_amount + too_late_amount)
        AS reported_amount_delta_vnd,
    CASE
        WHEN raw_deliveries >= source_unique
         AND source_unique = accepted + invalid + too_late
         AND source_amount =
             accepted_amount + invalid_amount + too_late_amount
            THEN 'TRANSFORM_RECONCILED'
        ELSE 'TRANSFORM_NOT_RECONCILED'
    END AS transform_gate
FROM stream_window_snapshots
ORDER BY as_of, window_start;
~~~

Toàn bộ tám hàng phải có:

- `event_count_delta = 0`.
- `reported_amount_delta_vnd = 0`.
- `transform_gate = TRANSFORM_RECONCILED`.

Điều đó cho thấy **đường phân luồng nội bộ bảo toàn event và reported amount**. Nó **không** thay thế manifest source reconciliation, xác minh tính chính xác E10 hay quyền publish.

### 8.5. Đọc trạng thái as-of thay vì chỉ đọc số mới nhất

~~~sql
SELECT
    as_of, window_start, window_end,
    watermark_at_as_of,
    expected_unique,
    source_unique,
    ROUND(
        100.0 * accepted / NULLIF(source_unique,0), 2
    ) AS accepted_pct_of_observed,
    ROUND(
        100.0 * accepted / NULLIF(ontime_admitted,0), 2
    ) AS accepted_pct_of_admitted,
    finality_state, publish_gate
FROM stream_window_snapshots
ORDER BY as_of, window_start;
~~~

Hai tỷ lệ của W1 tại 10:21 là:

- **Accepted / observed source:** \(5/7 \approx 71,43\%\).
- **Accepted / on-time admitted:** \(5/6 \approx 83,33\%\).

**Không đặt cùng nhãn cho hai phép đo khác mẫu số**, đặc biệt khi đưa vào dashboard hoặc rule threshold.

## 9. Công bố kết quả: early, on-time, final và corrected

### 9.1. Mẫu bản ghi kết quả phải có version

Một hợp đồng đầu ra nên bao gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `window_id`, `window_start/end` | Cửa sổ theo event time. |
| `as_of` | Snapshot dữ liệu tại thời điểm đo. |
| `watermark_at_as_of` | Bằng chứng tiến độ của stream. |
| `manifest_version/finalized_at` | Bằng chứng nguồn chốt, có thể chưa tồn tại. |
| `policy_version` | Allowed lateness, luật quality, xử lý NULL. |
| `aggregation_mode` | Early/on-time/late, accumulating hoặc discarding. |
| `metric_name`, `numerator`, `denominator` | Không mất nghĩa tỷ lệ. |
| `revision` | Phiên bản phát hành cho cùng window/policy. |
| `change_type` | INSERT, UPSERT, RETRACT, CORRECTION. |
| `window_state` | PROVISIONAL hay CLOSED_BY_WATERMARK. |
| `source_state` | MANIFEST_NOT_FINAL, SOURCE_GAP, SOURCE_RECONCILED. |
| `publish_gate` | PASS_FULL, PASS_PARTIAL, HOLD, BLOCK. |
| `producer/source_scope` | Source, partition, tenant, offset range. |
| `lineage` | Run ID, source snapshot, rule hash, reference snapshot. |

Một ví dụ **chỉ số tạm thời**:

~~~text
dataset=order_events
window=W1:[10:00,10:05)
as_of=2026-12-09T10:05:30+07:00
policy_version=stream-dq-v1
watermark=2026-12-09T10:03:30+07:00
source_manifest_status=MANIFEST_NOT_FINAL
raw_deliveries=6
observed_unique=5
accepted=4
invalid=1
too_late=0
accepted_rate_observed=4/5=80.00%
window_state=PROVISIONAL
publish_gate=HOLD_WINDOW_OPEN
revision=early-001
report_label=EARLY_ESTIMATE_SUBJECT_TO_CHANGE
~~~

Một ví dụ **kết quả W1 đã đối soát nguồn nhưng chưa được phát hành full**:

~~~text
dataset=order_events
window=W1:[10:00,10:05)
as_of=2026-12-09T10:21:00+07:00
policy_version=stream-dq-v1
watermark=2026-12-09T10:14:00+07:00
manifest_version=manifest-source-v1
manifest_expected_events=7
observed_unique=7
on_time_admitted=6
accepted=5
invalid=1
too_late=1
reported_source_amount_vnd=1160000
accepted_amount_vnd=820000
invalid_amount_vnd=180000
too_late_amount_vnd=160000
window_state=CLOSED_BY_WATERMARK
source_state=SOURCE_RECONCILED
finality_state=FINAL_RECONCILED
publish_gate=HOLD_QUALITY
revision=final-001
report_label=SOURCE_FINAL_NOT_FULLY_PUBLISHABLE
~~~

**Bản ghi thứ hai vẫn không phải báo cáo doanh thu đã hoàn chỉnh của bảy event**. Nếu consumer chỉ nhận accepted subset, số **820.000 VND** phải được gắn rõ là reported amount của **năm event accepted**, không phải doanh thu toàn W1.

### 9.2. Cập nhật hay cộng dồn emission?

Giả sử W1 phát:

1. Early emission: `accepted=4`.
2. On-time emission: `accepted=5`.
3. Final-confirmed emission: `accepted=5`.

Nếu consumer **cộng** ba emission, sẽ thu được **14**, một con số vô nghĩa. Cần hợp đồng:

- **UPSERT/replace** cùng `window_id,metric_name,policy_version` khi đây là **cumulative snapshot**, hoặc
- **RETRACT old + INSERT new**, hoặc
- **DELTA ADD** nếu chính engine phát delta đúng nghĩa (không phải giá trị tích lũy).

Không thể phân biệt chỉ từ tên `count`. Phải lưu **emission_type**, **revision** và **accumulation_mode**.

### 9.3. Khi nào được đánh dấu final?

Một policy strict có thể yêu cầu tất cả điều kiện:

1. Watermark đóng window và không còn accepted late firing dưới version đó.
2. Source manifest finalized và đúng phạm vi tenant/partition.
3. Unique event IDs/offset ranges, count và reported sum đối soát.
4. Mọi event được phân loại không mất/nhân key.
5. Các rule critical hoàn thành có evidence; không có UNKNOWN đang chờ.
6. Không còn quarantine chưa được consumer chấp thuận.
7. Reference and schema versions đã chốt.
8. Snapshot/sink đã commit và downstream biết revision.
9. Deadline được đo riêng, kể cả khi kết quả cuối đủ.

Nếu window đã đóng nhưng không có manifest: dùng **CLOSED_AWAITING_MANIFEST**, không trả `PASS_FULL`. Nếu manifest có nhưng ít hơn expected: **CLOSED_SOURCE_GAP** và điều tra.

## 10. Late corrections sau khi đã chốt cửa sổ

### 10.1. E07 đến sau watermark đóng

E07 là event **hợp lệ về nội dung** (customer, quantity, amount) nhưng thuộc W1 và đến lúc **10:17**, khi W1 đã đóng từ watermark 10:07 tại mốc 10:10.

Theo policy v1:

- Ghi E07 vào **TOO_LATE side output** với reason và provenance.
- Đếm E07 trong **source observed/reconciled** khi có manifest.
- **Không tự cộng** E07 vào accepted aggregation đã đóng.
- Giữ số accepted W1 ở **5 event / 820.000 VND**.
- Báo ảnh hưởng **160.000 VND source reported bị loại do policy**.

Đến 10:21, W1 **source count = manifest count = 7** nhưng **full publication vẫn HOLD_QUALITY** vì E03 lỗi trường và E07 quá muộn.

### 10.2. Nếu doanh nghiệp quyết định nhận correction thì sao?

Một policy mới có thể cho phép:

- **Correction run** do owner phê duyệt.
- Dữ liệu nguồn, CDC version, event ID, watermark history, consumer scope được ghi lại.
- Re-evaluate E07 như một event có thể chấp nhận trong **corrected window revision**.
- Công bố một **retraction** cho aggregate cũ và **replacement** có version, hoặc UPSERT dựa trên version.
- Giữ lịch sử sự kiện đã trễ và SLA breach.

Nếu chỉ bổ sung E07 hợp lệ mà không sửa E03, bản corrected W1 giả định có:

- **6 accepted events** (E01, E02, E04, E05, E06, E07).
- **980.000 VND accepted** (820.000 + 160.000).
- **1 invalid event** (E03), **180.000 VND**.
- **0 event bị loại khỏi corrected aggregate do lateness**, nhưng **1 event đã thực sự đến sau hạn trong lịch sử**.

Vì vậy, số `historical_late_event_count=1` **không được đổi thành 0**. Và dù đã chấp nhận E07, policy nghiêm ngặt vẫn có thể **HOLD_QUALITY** do E03.

### 10.3. Hai biến chất lượng khác nhau

- **Event admitted to corrected result:** một trạng thái theo *correction policy*.
- **Event arrived late originally:** một sự thật theo *thời điểm nhận và watermark lịch sử*.

Không dùng việc hồi tố accepted để xóa vi phạm timeliness. Hai metric phải duy trì riêng nhằm tránh một đợt backfill làm SLA lịch sử trông đẹp giả.

### 10.4. Giữ kết quả lịch sử như thế nào?

Có thể sử dụng bảng append-only với khóa:

`(window_start,metric_name,policy_version,revision)`

và các cột `as_of,source_snapshot,watermark,evaluation_mode,emission_type,counts,sums,gate,published_at`. Chỉ đánh dấu **revision hiện hành** qua một con trỏ được cập nhật có kiểm soát; không xóa revision cũ. Nếu consumer yêu cầu tương thích ngược, phân tách API **latest provisional** và **latest approved final** thay vì một endpoint thay số bất ngờ.

## 11. Java 17+: quality gate hai trục cho một cửa sổ

Ví dụ Java dưới đây dùng thư viện chuẩn, `BigDecimal` và `Instant`. Nó **không cần Kafka**, chỉ nhận profile đã có bằng chứng từ tầng ingest/stream processor. Trả về **finality** và **publish gate** riêng biệt, với chính sách **full output chỉ được phát khi không còn invalid/too-late**.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public class WindowFinalityAndQualityGate {

    enum Finality {
        PROVISIONAL,
        CLOSED_AWAITING_MANIFEST,
        CLOSED_SOURCE_GAP,
        FINAL_RECONCILED
    }

    enum Gate {
        BLOCK_INVARIANT,
        HOLD_WINDOW_OPEN,
        HOLD_MANIFEST,
        HOLD_SOURCE_GAP,
        HOLD_QUALITY,
        PASS_FULL
    }

    record WindowProfile(
        String windowId,
        Instant windowEnd,
        Instant asOf,
        Instant watermarkAtAsOf,
        Instant manifestFinalizedAt,
        Long expectedUnique,
        BigDecimal expectedAmountVnd,
        long rawDeliveries,
        long sourceUnique,
        long accepted,
        long invalid,
        long tooLate,
        BigDecimal sourceAmount,
        BigDecimal acceptedAmount,
        BigDecimal invalidAmount,
        BigDecimal tooLateAmount,
        long conflictingRetryKeys
    ) {}

    record Result(
        String windowId,
        Finality finality,
        Gate gate,
        String reason,
        long sourceUnique,
        long accepted,
        long invalid,
        long tooLate
    ) {}

    private static boolean same(BigDecimal a, BigDecimal b) {
        return a != null && b != null && a.compareTo(b) == 0;
    }

    static Result evaluate(WindowProfile p) {
        if (p == null) {
            return new Result(
                "UNKNOWN", Finality.PROVISIONAL,
                Gate.BLOCK_INVARIANT, "MISSING_PROFILE", 0, 0, 0, 0
            );
        }

        String id = p.windowId() == null ? "UNKNOWN" : p.windowId();
        boolean validStructure =
            !id.isBlank()
            && p.windowEnd() != null
            && p.asOf() != null
            && p.watermarkAtAsOf() != null
            && p.rawDeliveries() >= 0
            && p.sourceUnique() >= 0
            && p.accepted() >= 0
            && p.invalid() >= 0
            && p.tooLate() >= 0
            && p.conflictingRetryKeys() == 0
            && p.rawDeliveries() >= p.sourceUnique()
            && p.sourceUnique() == p.accepted()
                + p.invalid() + p.tooLate()
            && p.sourceAmount() != null
            && p.acceptedAmount() != null
            && p.invalidAmount() != null
            && p.tooLateAmount() != null
            && same(
                p.sourceAmount(),
                p.acceptedAmount()
                    .add(p.invalidAmount())
                    .add(p.tooLateAmount())
            );

        if (!validStructure) {
            return new Result(
                id, Finality.PROVISIONAL,
                Gate.BLOCK_INVARIANT, "CONFLICT_OR_NON_CONSERVATION",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        boolean closed =
            !p.watermarkAtAsOf().isBefore(p.windowEnd());

        if (!closed) {
            return new Result(
                id, Finality.PROVISIONAL,
                Gate.HOLD_WINDOW_OPEN, "WAIT_FOR_WATERMARK",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        boolean manifestVisible =
            p.manifestFinalizedAt() != null
            && !p.manifestFinalizedAt().isAfter(p.asOf())
            && p.expectedUnique() != null
            && p.expectedAmountVnd() != null;

        if (!manifestVisible) {
            return new Result(
                id, Finality.CLOSED_AWAITING_MANIFEST,
                Gate.HOLD_MANIFEST, "SOURCE_NOT_FINAL",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        if (p.expectedUnique() < 0
                || p.sourceUnique() > p.expectedUnique()) {
            return new Result(
                id, Finality.CLOSED_SOURCE_GAP,
                Gate.BLOCK_INVARIANT, "INVALID_OR_EXCESS_SOURCE_COUNT",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        if (p.sourceUnique() < p.expectedUnique()
                || !same(
                    p.sourceAmount(), p.expectedAmountVnd()
                )) {
            return new Result(
                id, Finality.CLOSED_SOURCE_GAP,
                Gate.HOLD_SOURCE_GAP, "SOURCE_NOT_RECONCILED",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        if (p.invalid() > 0 || p.tooLate() > 0) {
            return new Result(
                id, Finality.FINAL_RECONCILED,
                Gate.HOLD_QUALITY, "SOURCE_FINAL_BUT_QUALITY_NOT_FULL",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        return new Result(
            id, Finality.FINAL_RECONCILED,
            Gate.PASS_FULL, "FULL_WINDOW_PASSED",
            p.sourceUnique(), p.accepted(),
            p.invalid(), p.tooLate()
        );
    }

    static BigDecimal vnd(long amount) {
        return BigDecimal.valueOf(amount);
    }

    public static void main(String[] args) {
        Instant w1End = Instant.parse("2026-12-09T03:05:00Z");
        Instant w2End = Instant.parse("2026-12-09T03:10:00Z");
        Instant at1030 = Instant.parse("2026-12-09T03:10:30Z");
        Instant at1600 = Instant.parse("2026-12-09T03:16:00Z");
        Instant at2100 = Instant.parse("2026-12-09T03:21:00Z");
        Instant wm1030 = Instant.parse("2026-12-09T03:07:00Z");
        Instant wm1600 = Instant.parse("2026-12-09T03:11:00Z");
        Instant wm2100 = Instant.parse("2026-12-09T03:14:00Z");
        Instant manifestW1 = Instant.parse("2026-12-09T03:18:00Z");
        Instant manifestW2 = Instant.parse("2026-12-09T03:15:00Z");

        List<WindowProfile> samples = List.of(
            new WindowProfile(
                "W1@10:10:30", w1End, at1030, wm1030,
                manifestW1, null, null,
                7, 6, 5, 1, 0,
                vnd(1000000), vnd(820000), vnd(180000), vnd(0), 0
            ),
            new WindowProfile(
                "W2@10:10:30", w2End, at1030, wm1030,
                manifestW2, null, null,
                5, 4, 3, 1, 0,
                vnd(930000), vnd(660000), vnd(270000), vnd(0), 0
            ),
            new WindowProfile(
                "W2@10:16:00", w2End, at1600, wm1600,
                manifestW2, 6L, vnd(1500000),
                7, 6, 5, 1, 0,
                vnd(1500000), vnd(1230000), vnd(270000), vnd(0), 0
            ),
            new WindowProfile(
                "W1@10:21:00", w1End, at2100, wm2100,
                manifestW1, 7L, vnd(1160000),
                8, 7, 5, 1, 1,
                vnd(1160000), vnd(820000), vnd(180000), vnd(160000), 0
            )
        );

        for (WindowProfile p : samples) {
            System.out.println(evaluate(p));
        }
        // W1@10:10:30: CLOSED_AWAITING_MANIFEST / HOLD_MANIFEST
        // W2@10:10:30: PROVISIONAL / HOLD_WINDOW_OPEN
        // W2@10:16:00: FINAL_RECONCILED / HOLD_QUALITY
        // W1@10:21:00: FINAL_RECONCILED / HOLD_QUALITY
    }
}
~~~

### 11.1. Java mẫu chưa chứng minh điều gì?

- Manifest ở đây là **giả định đã được source xác minh**, Java chỉ kiểm tra số và thời điểm hiển thị; production cần kiểm tra **source signature, event IDs/sequence, partition/tenant coverage**.
- `conflictingRetryKeys` là kết quả từ **identity/payload profiling** độc lập, không phải Java tự tìm trong raw.
- `watermarkAtAsOf` phải lấy đúng watermark theo partition/stream ở checkpoint tương ứng.
- Không có `UNKNOWN_REFERENCE` hoặc `NOT_APPLICABLE` trong fixture; production phải xử lý chúng tách biệt.
- `PASS_FULL` chỉ có ý nghĩa **trong phạm vi invariant và policy đã cung cấp**, không chứng minh các trường đúng với thế giới thực.
- Một số event có thể mang nhiều rule findings; `invalid` trong profile là **số event duy nhất bị loại**, không phải số rule violations.
- Java không thực thi transaction ở sink, không đảm bảo quyền publish hoặc SLA consumer.
- Nếu source có CDC updates và retractions, phải tính trạng thái **đúng as-of và operation version**, không cộng mọi emission như sự kiện mới.

## 12. Những tình huống dễ gây hiểu nhầm

### 12.1. “Đã qua giờ kết thúc cửa sổ, tức là final”

**Sai.** Thời gian đồng hồ qua 10:05 không đồng nghĩa watermark đã qua 10:05. Worker có thể backlog, partition chậm hoặc source idle. Ở ví dụ, W1 còn mở lúc 10:05:30 vì watermark mới 10:03:30.

### 12.2. “Watermark đóng rồi thì không thể có event mới”

**Sai.** E07 có event time thuộc W1 nhưng đến lúc 10:17. Chính sách allowed lateness=0 phân loại nó vào late output; nguồn vẫn có thể gửi sau khi watermark đóng.

### 12.3. “Watermark đóng nghĩa là source completeness 100%”

**Sai.** 10:10:30 W1 đã đóng nhưng manifest chưa final. Không đủ căn cứ nói tập nguồn đã nhận đầy đủ.

### 12.4. “Manifest khớp nghĩa là chất lượng hợp lệ”

**Sai.** Đến 10:21 manifest và số event/amount khớp nhưng E03 thiếu customer, E10 sai amount và E07 quá muộn. Data completeness và data validity/timeliness là các chiều khác nhau.

### 12.5. “Cửa sổ final rồi thì aggregate không bao giờ được sửa”

**Sai.** Có thể có late correction/CDC/backfill có phê duyệt; nhưng phải phát **revision hoặc retraction**, giữ kết quả đã công bố trước và bằng chứng về thay đổi.

### 12.6. “Một chỉ số 80% giảm thành 71% nghĩa là hệ thống xấu đi”

Không nhất thiết. W1 có **5/6** accepted trong tập on-time, còn **5/7** khi nguồn đến đủ thêm một event TOO_LATE. Phải xem **định nghĩa mẫu số, policy, window state và nguồn** trước khi nói về xu hướng chất lượng.

### 12.7. “Lấy AVG(window_error_rate) là error rate toàn luồng”

Không đúng nếu số event mỗi window khác nhau. Với cửa sổ có \(n_j\) event và \(b_j\) event lỗi:

\[
r_{\mathrm{global}}=\frac{\sum_j b_j}{\sum_j n_j}.
\]

Chỉ lấy trung bình các tỷ lệ \(b_j/n_j\) khi hợp đồng cố ý cho mọi cửa sổ **trọng số như nhau**. Không gộp hai metric khác phạm vi/denominator mà giữ cùng tên.

### 12.8. “Một lần receive mỗi event đủ để đảm bảo exactly-once”

Không đúng. End-to-end semantics phụ thuộc producer identity, broker replay, engine state, checkpoint, sink transaction và idempotency. Hai event IDs khác nhau đại diện cùng một business order vẫn có thể gây duplicate nghiệp vụ dù xử lý kỹ thuật “mỗi event một lần”.

## 13. Kiểm soát đồng thời timeliness, reference và chất lượng nguồn

### 13.1. Late event có thể đúng nội dung

E07 không vi phạm amount, customer, quantity. Nó chỉ không được nhận vào **W1 published aggregate theo policy v1** vì đã đến sau khi watermark đóng.

Những metric cần tách:

- `field_invalid_count`: lỗi có bằng chứng trong record.
- `too_late_count`: không được nhận vào window output theo policy.
- `historical_late_arrival_count`: các event thực sự đến sau mốc.
- `source_unique_count`: những gì nguồn đã gửi/ta đã quan sát.
- `accepted_window_count`: những event có thể dùng trong aggregate theo policy.
- `recovery_count`: event được sửa/bổ sung sau đó.

Một event có thể **TOO_LATE + INVALID_FIELD** nếu có nhiều findings; giữ full findings nhưng không cộng hai lần trong tổng distinct event quarantine.

### 13.2. Reference bất đồng bộ

Nếu event đặt hàng đến trước thông tin product, trạng thái `UNKNOWN_REFERENCE_WAITING` có thể là **thiếu bằng chứng tạm thời**, không nhất thiết `INVALID_REFERENCE`. Cần:

- Grace period theo hợp đồng.
- Source/reference effective time.
- Temporal join đúng tenant/source.
- Rule version và TTL của pending state.
- Đếm record chưa thể kết luận.
- Chuyển trạng thái khi reference đến hoặc hết hạn.
- Reconciliation sau cập nhật.

Không gán UNKNOWN thành PASS để có 100% pass rate tạm thời; cũng không gán thành FAIL nếu chưa đủ bằng chứng.

### 13.3. Streaming drift và sample size

Nếu một cửa sổ provisional có một event và không có NULL, missing-rate 0% là kết quả trên **một quan sát**, không đủ kết luận pipeline đã ổn định. Dashboard nên giữ count, sample size, baseline và seasonality; policy có thể yêu cầu lượng tối thiểu trước khi phát cảnh báo tổng hợp.

Tuy nhiên **một lỗi critical có bằng chứng** vẫn phải quarantine event đó ngay, không cần đợi đủ cỡ mẫu để “chứng minh thống kê”.

## 14. Monitoring: một dashboard phải thể hiện trạng thái của số liệu

| Metric | Ví dụ mẫu số / scope | Ý nghĩa |
| --- | --- | --- |
| `window_state` | Watermark so window_end | Cửa sổ còn mở hay đã đóng. |
| `finality_state` | Window + manifest evidence | Provisional, closed awaiting, source gap, final reconciled. |
| `source_state` | Manifest finalized / expected / observed | Độ đầy đủ nguồn. |
| `raw_delivery_count` | Số lần nhận vật lý | Chẩn đoán broker/retry. |
| `distinct_source_event_count` | Event IDs sau dedupe | Quy mô dữ liệu nguồn đã quan sát. |
| `exact_retry_copies` | Raw − distinct, khi không conflict | Lượng retry kỹ thuật. |
| `conflicting_retry_keys` | Same ID, different payload | Critical integrity. |
| `accepted_count` | Unique accepted | Kết quả hợp lệ hiện có. |
| `invalid_count` | Unique source events fail content | Lỗi field. |
| `too_late_count` | Unique events rejected by window admission | Ảnh hưởng watermark/latency. |
| `source_manifest_coverage` | Distinct / manifest expected, nếu finalized | Source completeness. |
| `accepted_rate_observed` | Accepted / observed unique | Tỷ lệ chấp nhận trên tập quan sát. |
| `accepted_rate_admitted` | Accepted / non-too-late unique | Chất lượng trên tập được phép vào window. |
| `reported_amount_delta_vnd` | Source − (accepted+invalid+late) | Bảo toàn giá trị nguồn. |
| `event_time_lag_p95` | Receive − event_at | Phát hiện nguồn trễ. |
| `watermark_lag` | Wall clock − watermark | Cửa sổ bị trì hoãn. |
| `manifest_finalization_lag` | Manifest finalized − window_end | Nguồn chốt muộn. |
| `quality_hold_age` | Age of HOLD_QUALITY | Quarantine/backlog kéo dài. |
| `revision_count` | Số lần sửa snapshot/window | Tác động corrections. |
| `historical_sla_breach_count` | Vi phạm chưa xóa sau recovery | Timeliness theo kỳ. |
| `sink_upsert_conflict_count` | Sink key/version mismatch | Chống ghi chồng kết quả. |

Những metric này cần nhãn **window, source, tenant, rule version**, nhưng **không đưa PII hoặc payload nhạy cảm vào nhãn**. Dữ liệu chi tiết/quarantine dùng ACL và retention policy phù hợp.

### 14.1. Alert mẫu theo trạng thái

~~~text
DATA_QUALITY / WINDOW_FINALITY
source=orders_stream
window=W1:[10:00,10:05)
as_of=2026-12-09T10:10:30+07:00
watermark=2026-12-09T10:07:00+07:00
window_state=CLOSED_BY_WATERMARK
source_state=MANIFEST_NOT_FINAL
finality_state=CLOSED_AWAITING_MANIFEST
raw_deliveries=7
observed_unique=6
accepted=5
invalid=1
too_late=0
publish_gate=HOLD_MANIFEST
next_action=wait_or_escalate_source_finalization_by_SLA
~~~

Thông báo trên có thể kích hoạt **theo dõi hoặc escalation** nếu manifest quá hạn, nhưng không tự xem nguồn thiếu chỉ vì manifest chưa tới. Khi W1 manifest cuối cùng xuất hiện 10:18, cần đổi trạng thái theo **revision mới** và giữ alert history.

### 14.2. Cảnh báo khác nhau cho từng nguyên nhân

| Trigger | Owner/nhóm điều tra | Hành động |
| --- | --- | --- |
| Watermark đứng yên | Streaming platform / source | Kiểm tra partition lag, idleness và backpressure. |
| Window closed, manifest chưa final | Producer / source owner | Xác định finalization SLA. |
| Manifest final, source count thấp | Producer + ingestion | Đối chiếu source offsets/IDs, missing partition. |
| Raw tăng nhưng unique không tăng | Ingestion/retry | Kiểm tra retry storm, idempotency. |
| Too-late tăng | Producer latency / watermark policy | Chẩn đoán lateness và sai policy. |
| Field-invalid tăng | Data owner / schema team | Điều tra mapping và contract. |
| Sink total không bảo toàn | Pipeline owner | BLOCK publish, đối soát key-level. |
| Revision lặp quá nhiều | Platform + consumer | Kiểm tra trigger/accumulation/retraction. |
| Chỉ số provisional bị đọc như official | BI/API owner | Thêm output contract và cờ finality. |

Một quality gate tốt cần **owner, severity, scope, threshold, thời hạn và runbook** cụ thể. Chưa rõ trạng thái **không được đồng nhất với PASS**.

## 15. Quy trình incident khi số liệu “đã final” bỗng thay đổi

1. **Xác định phiên bản:** window ID, policy version, revision, as-of và publication mode.
2. **Lấy ảnh chụp nguồn:** source snapshot/manifest/offset và trạng thái producer.
3. **Lấy bằng chứng watermark:** watermark từng partition lúc event đến và lúc window đóng.
4. **Kiểm tra event identities:** raw deliveries, retry IDs, CDC versions, payload conflicts.
5. **Đối soát tập khóa:** event nào mới, bị xóa, sửa, trùng hoặc thuộc nhầm window?
6. **Kiểm tra denominators:** số tạm và số cuối có dùng cùng population/eligibility không?
7. **Kiểm tra reference/schema:** rule logic, version, effective time, NULL/UNKNOWN.
8. **Kiểm tra sink semantics:** UPSERT/retraction/delta, idempotency, offsets đã commit.
9. **Phân loại lý do:** late event, source correction, trigger replay, configuration bug hay mất partition.
10. **Bảo vệ consumer:** tạm dừng full publish khi chưa rõ phạm vi, xuất incident notice.
11. **Khắc phục:** cập nhật source/policy, bổ sung event/correction theo authority.
12. **Backfill/replay có kiểm soát:** cố định input, expected IDs, watermark history, output version.
13. **Reconcile sau sửa:** count/amount, keys, accepted/quarantine, downstream.
14. **Công bố revision mới:** giữ bản cũ, nêu impact và timeliness breach.
15. **Giám sát:** kiểm tra lỗi không tái diễn trong các cửa sổ sau.

**Không thao tác sửa trực tiếp “final=true”** nếu chưa giải quyết source evidence. Gắn cờ final theo tiến độ kỹ thuật là một điều; tuyên bố số liệu sẵn sàng cho quyết định nghiệp vụ là một trách nhiệm khác.

## 16. Sơ đồ vận hành ba quality gates

~~~mermaid
flowchart TD
    A["Producer + source evidence"] --> B["Raw stream delivery"]
    B --> C{"Event identity / retry conflict?"}
    C -->|Conflict| X["BLOCK integrity + quarantine"]
    C -->|Pass| D["Canonical event + watermark at arrival"]
    D --> E{"Window admission policy"}
    E -->|Too late| F["Late side output + audit"]
    E -->|Admitted| G["Field/reference validation"]
    G -->|Invalid / unknown| H["Invalid or pending queue"]
    G -->|Pass| I["Accepted window aggregate"]
    F --> J["Window snapshot by as-of"]
    H --> J
    I --> J
    J --> K{"Watermark closed?"}
    K -->|No| L["PROVISIONAL result"]
    K -->|Yes| M{"Manifest finalized and reconciled?"}
    M -->|No| N["CLOSED_AWAITING / SOURCE_GAP"]
    M -->|Yes| O["FINAL_RECONCILED"]
    O --> P{"Quality + consumer gate"}
    P -->|No| Q["HOLD_QUALITY / approved partial"]
    P -->|Yes| R["PASS_FULL publish, versioned"]
    Q --> S["Correction / replay / revision"]
    N --> S
    S --> J
~~~

**Nguồn chưa đủ hoặc chưa chốt** được giữ riêng với **dữ liệu đã nhận nhưng không đạt field rules**. Sơ đồ cũng cho thấy phép quyết định **publish** chỉ xảy ra sau khi đã biết cả trạng thái cửa sổ, nguồn và chất lượng.

## 17. Bài tập thực hành

Sử dụng các bảng `scheduled_windows`, `source_window_manifest`, `watermark_progress`, `raw_deliveries` và các view `delivery_integrity`, `canonical_source_events`, `classified_source_events`, `stream_window_snapshots`:

1. **Khái niệm:** phân biệt PROVISIONAL, CLOSED_BY_WATERMARK, FINAL_RECONCILED và PASS_FULL.
2. **Thời gian:** giải thích sự khác nhau giữa `event_at`, `received_at`, `as_of` và `manifest_finalized_at`.
3. **Window boundary:** một event đúng 10:05:00 thuộc W1 hay W2? Vì sao?
4. **Watermark vs manifest:** tại 10:10:30 W1 đã đóng nhưng chưa có manifest. Có được gọi “source complete” không?
5. **Late acceptance:** vì sao E06 event 10:04:30 tới 10:09 vẫn thuộc accepted W1?
6. **Too late:** vì sao E07 tới 10:17 bị loại khỏi accepted W1 trong policy v1?
7. **Raw retry:** chứng minh 15 raw deliveries, 13 unique events và 2 exact retry copies.
8. **Payload conflict:** thay amount của một retry E02; cần xử lý gì trước dedupe?
9. **Manifest timing:** tại sao query không được dùng expected W1 trước 10:18 dù có bảng chứa manifest?
10. **Checkpoint 10:05:30:** tính raw/unique/accepted/invalid cho W1 và W2.
11. **Checkpoint 10:10:30:** tính W1 7 raw/6 unique, W2 5 raw/4 unique; phân loại finality.
12. **Checkpoint 10:16:** vì sao W2 FINAL_RECONCILED nhưng vẫn HOLD_QUALITY?
13. **Checkpoint 10:21:** tính W1 7 unique, 5 accepted, 1 invalid, 1 late; có đạt PASS_FULL không?
14. **Amount preservation:** kiểm tra 2.660.000 = 2.050.000 + 450.000 + 160.000 VND.
15. **Sample denominator:** tính accepted rate W1 theo observed source và theo on-time admitted ở 10:21.
16. **Empty windows:** nếu W2 không có event nhưng source manifest expected=6, trạng thái phải là gì?
17. **UNKNOWN vs FAIL:** nếu catalog chưa tải, có nên tự đánh dấu mọi product reference là invalid không?
18. **W2 100% provisional:** tại 10:05:30 W2 1/1 accepted. Vì sao không tuyên bố chất lượng hoàn hảo?
19. **SLA:** W1 khớp nguồn lúc 10:21 nhưng consumer cần 10:20. Cần ghi nhận thế nào?
20. **Policy change:** bật allowed lateness=10 phút có làm E07 được nhận không? Phải dùng watermark tại arrival và window_end cộng grace để tính.
21. **Early firing:** nếu engine emit accepted=4 rồi accepted=5, downstream có được cộng thành 9 không?
22. **Update semantics:** so UPSERT, RETRACT+INSERT và DELTA trên aggregate.
23. **Revision:** đề xuất schema lưu kết quả provisional/final/corrected không overwrite lịch sử.
24. **Correction:** nếu nhận E07 có phê duyệt, accepted W1 đổi số và amount thế nào?
25. **Giữ timeliness:** vì sao event đã được corrected không thể xóa historical_late_event_count?
26. **Source ID completeness:** count và amount khớp nhưng thay một event bằng event khác cùng amount; cần kiểm tra gì?
27. **State TTL:** retry sau bảy ngày mà dedupe TTL một giờ có thể gây lỗi gì?
28. **Multi-partition:** một partition có watermark 10:14 và một partition còn 10:03; cách đóng window join hai nguồn?
29. **Java:** chạy `WindowFinalityAndQualityGate` với bốn profile; kiểm tra kết quả.
30. **Java fail test:** tăng accepted W1 từ 5 lên 6 nhưng giữ sourceUnique=7, invalid=1, tooLate=1; gate phải trả gì?
31. **Manifest gap:** sau khi W2 closed, đặt expected=7, observed=6; finality và gate phải là gì?
32. **Reference late:** product catalog tới sau window close có thể sửa kết quả thế nào theo policy?
33. **Quality dimensions:** một cửa sổ source completeness PASS nhưng timeliness/validity FAIL có hợp lý không?
34. **Monitoring:** thiết kế alert cho CLOSED_AWAITING_MANIFEST quá hạn, TOO_LATE spike và report provisional bị dùng như official.
35. **Case report:** viết hai câu báo cáo W1 tại 10:10:30 và 10:21 với giới hạn và phép đối soát rõ.
36. **Consumer safety:** với consumer chỉ chấp nhận 100% data quality, được phép dùng W1/W2 ở checkpoint nào và vì sao?

### Đáp án kiểm tra nhanh

- **W1:** `[10:00,10:05)`; **W2:** `[10:05,10:10)` theo event time, giờ Việt Nam.
- **10:05:30:** W1 **6 raw/5 unique/4 accepted/1 invalid**, W2 **1 raw/1 unique/1 accepted**, cả hai **PROVISIONAL**, manifest chưa final.
- **10:10:30:** W1 **7 raw/6 unique/5 accepted/1 invalid**, watermark đã đóng nhưng **CLOSED_AWAITING_MANIFEST**; W2 **5 raw/4 unique/3 accepted/1 invalid**, còn **PROVISIONAL**.
- **10:16:** W1 vẫn chờ manifest, W2 **7 raw/6 unique/5 accepted/1 invalid**, manifest **6 / 1.500.000 VND** đã final, **FINAL_RECONCILED + HOLD_QUALITY**.
- **10:21:** W1 **8 raw/7 unique/5 accepted/1 invalid/1 TOO_LATE**, manifest **7 / 1.160.000 VND** đã final; W2 vẫn **6 unique/5 accepted/1 invalid**.
- Tổng cuối **15 raw = 13 unique + 2 exact retry**; **13 unique = 10 ACCEPT + 2 INVALID + 1 TOO_LATE**.
- Tổng reported amount cuối: **2.660.000 = 2.050.000 accepted + 450.000 invalid + 160.000 too late** (VND).
- **E06** được nhận trước watermark đóng W1; **E07** đến sau khi W1 đóng. Hai event cùng event-time window nhưng khác outcome vì **watermark tại lúc nhận**.
- **W1 accepted rate cuối:** `5/7≈71,43%` trên observed source; `5/6≈83,33%` trên on-time admitted.
- **FINAL_RECONCILED khác PASS_FULL**: cả hai cửa sổ đều đã đối soát nguồn ở 10:21 nhưng quality gate **HOLD_QUALITY** do lỗi hoặc late exclusion.

## Ghi nhớ

**Một chỉ số trên luồng không thể gọi là “đã hoàn tất” chỉ vì đồng hồ qua giờ kết thúc cửa sổ hoặc watermark đã tiến lên.** Phải tách **cửa sổ tạm thời/đóng theo event time**, **nguồn đã chốt/đối soát** và **quality gate cho consumer**. Gắn mọi metric với **tử số, mẫu số, as-of, watermark, manifest, policy version và revision**; không cộng dồn nhầm early snapshots, không bỏ qua sự kiện tới sau checkpoint và không hồi tố xóa vi phạm timeliness sau correction. Với SQL, Java, giám sát và xử lý lỗi có bằng chứng, hệ thống DATA_QUALITY mới phân biệt được **tín hiệu sớm để theo dõi** với **kết quả cuối đủ điều kiện để sử dụng**.
