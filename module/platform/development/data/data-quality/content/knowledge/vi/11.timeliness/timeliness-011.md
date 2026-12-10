# Theo dõi khả năng đáp ứng thời hạn qua lịch sử vận hành

## Mục tiêu học tập

Trong chương **Tính kịp thời** của module **DATA_QUALITY**, một bản ghi có thể đã được xử lý đúng hạn nhưng kết quả giám sát lại nhận bằng chứng muộn. Ngược lại, một dashboard báo “100% đúng hạn” trên những bản ghi đã đến vẫn có thể bỏ qua hàng trăm nghĩa vụ chưa được xử lý. Vì thế, giám sát timeliness cần **lịch sử các kỳ phải hoàn thành**, **bằng chứng hoàn thành**, **thời điểm ghi nhận bằng chứng** và **lịch sử các lần đánh giá**.

Bài học kết nối giám sát SLA với mục tiêu của DATA_QUALITY: đánh giá chất lượng dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, thực hành data profiling, quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline bằng **SQL/PostgreSQL** và **Java 17**.

Sau bài học, người học có thể:

1. Phân biệt **deadline**, thời điểm hoàn thành, thời điểm ghi bằng chứng và thời điểm đánh giá.
2. Thiết kế chỉ số **khả năng đáp ứng thời hạn theo cohort** có tử số, mẫu số, PASS/FAIL/UNKNOWN rõ ràng.
3. Phân biệt **hoàn thành trễ đã xác nhận** với **đã quá hạn nhưng chưa có bằng chứng**, tránh kết luận sai nguyên nhân.
4. Lưu và tái hiện kết quả theo góc nhìn **as-of** khi bằng chứng đến muộn hoặc dữ liệu được backfill.
5. Truy vấn xu hướng theo kỳ, tỷ lệ quá hạn, backlog và tác động theo nhóm bằng **PostgreSQL**.
6. Xây một bộ phân loại và đối chiếu số đếm bằng **Java 17**.
7. Thiết kế cảnh báo, ngưỡng, trạng thái PROVISIONAL/FINAL và cơ chế xử lý có thể kiểm toán.

> **Tư tưởng quan trọng:** Lịch sử timeliness không chỉ là chuỗi phần trăm. Nó là chuỗi **nghĩa vụ phải hoàn thành theo đúng hạn**, kèm những bằng chứng hệ thống đã biết **tại từng thời điểm đánh giá**.

## 1. Thời hạn phải được xác định từ hợp đồng nghiệp vụ

Một chỉ số “đúng hạn” chỉ có ý nghĩa khi trả lời được: **ai phải làm gì, trước khi nào, và điều gì chứng minh đã hoàn thành?**

Ví dụ trong dữ liệu và vận hành:

| Nghĩa vụ | Mốc bắt đầu hoặc kỳ | Mốc phải hoàn tất | Bằng chứng |
|---|---|---|---|
| Đưa giao dịch vào landing | event_at của giao dịch | Không muộn hơn 5 phút sau event_at | first_durable_received_at |
| Xử lý thông điệp | received_at tại broker | Không muộn hơn 3 phút sau nhận | first_successful_processed_at |
| Chốt báo cáo ngày | Ngày nghiệp vụ và lịch chốt | 08:00 ngày nghiệp vụ kế tiếp | Báo cáo đã publish, đầy đủ scope |
| Hoàn tất lô dữ liệu | Lô nguồn được ghi vào manifest | 10:00 giờ địa phương của ngày hạn | Event xác nhận hoàn thành lô |
| Giao bằng chứng xử lý | Công việc đã hoàn tất | Trong 5 phút sau completed_at | recorded_at tại kho giám sát |

Một công việc có thể **đúng hạn ở SLA hoàn thành** nhưng **trễ ở SLA cung cấp bằng chứng**. Không nên dùng một tên metric chung để thay cho cả hai.

### 1.1. Những mốc thời gian cần giữ

| Trường gợi ý | Định nghĩa | Chức năng |
|---|---|---|
| **event_at / created_at** | Thời điểm sự kiện phát sinh hoặc nghĩa vụ bắt đầu | Chọn cửa sổ nghiệp vụ và thời gian chờ |
| **received_at** | Thời điểm nền tảng ghi nhận đã tiếp nhận bền vững | Đo độ trễ nhập dữ liệu |
| **processing_started_at** | Lúc worker bắt đầu xử lý | Tách thời gian chờ queue và thực thi |
| **completed_at** | Thời điểm **hoàn thành thành công** | Đối chiếu SLA hoàn thành |
| **due_at** | Deadline đã được xác nhận của nghĩa vụ | Mốc chuẩn của phép so sánh |
| **recorded_at** | Khi bằng chứng hoàn thành đã có thể đọc trong kho giám sát | Tái hiện trạng thái đã biết tại as-of |
| **as_of / evaluated_at** | Thời điểm tính snapshot đánh giá | Phân loại pending/overdue tại thời điểm đó |
| **published_at** | Khi kết quả báo cáo được công bố | Theo dõi SLA công bố |
| **source_watermark_at** | Mốc tiến độ event time theo một chính sách | Giúp đánh giá mức độ hoàn tất của kỳ |

**completed_at không phải recorded_at.** Nếu công việc hoàn thành 09:58, bằng chứng đến hệ giám sát 10:20 và hạn là 10:00, thì công việc hoàn thành đúng hạn nhưng hệ giám sát biết điều đó muộn 22 phút.

~~~mermaid
flowchart LR
    A["Nguồn tạo nghĩa vụ"] --> B["Hạn phải hoàn thành<br/>due_at"]
    A --> C["Thực hiện công việc"]
    C --> D["Hoàn thành thật<br/>completed_at"]
    D --> E["Bằng chứng có trong kho<br/>recorded_at"]
    E --> F["Snapshot đánh giá<br/>as_of"]
    B -. "SLA hoàn thành" .-> D
    B -. "Kiểm tra quá hạn" .-> F
~~~

### 1.2. Deadline có thể dựa trên thời gian thực hoặc lịch nghiệp vụ

- **SLA theo thời gian trôi qua:** hoàn tất trong 5 phút kể từ event_at, không tính theo giờ địa phương đơn thuần.
- **SLA theo lịch:** hoàn tất trước 08:00 ngày làm việc kế tiếp, phụ thuộc lịch nghỉ và timezone.
- **SLA có tạm dừng:** đồng hồ được pause khi chờ tài liệu từ nguồn, phải có lý do và thời gian pause được phê duyệt.
- **SLA theo phân khúc:** đối tác quan trọng có deadline ngắn hơn; một số sản phẩm cần xử lý gần thời gian thực.

Với deadline theo lịch, phải lưu **business calendar, timezone, rule version** và deadline đã chốt. Không được đổi đồng loạt deadline của các kỳ trước khi quy tắc mới có hiệu lực. Với các khu vực có DST, “ngày nghiệp vụ tiếp theo” không luôn tương đương cộng chính xác 24 giờ.

### 1.3. Phân biệt kịp thời với các chiều DQ khác

- **Completeness:** có đủ mọi việc phải hoàn thành và đủ bản ghi kết quả chưa?
- **Validity:** deadline, timestamp và trạng thái xử lý có hợp lệ không?
- **Accuracy:** completed_at có phản ánh thời điểm thật hay chỉ là giờ worker bắt đầu?
- **Consistency:** sổ nguồn và kho giám sát có cùng kết quả/phiên bản không?
- **Uniqueness:** một delivery_id có bị đếm nhiều lần do retry không?
- **Timeliness:** hoàn thành và cung cấp dữ liệu có đáp ứng thời hạn không?

Một pipeline hoàn thành nhanh nhưng bỏ mất một kênh dữ liệu **không thể được coi là đạt chất lượng tổng thể** chỉ vì timeliness cao trên phần dữ liệu còn lại.

## 2. Mô hình trạng thái của một nghĩa vụ theo thời điểm đánh giá

Giả sử mỗi nghĩa vụ có **due_at**, nếu hoàn thành thì có **completed_at** được xác nhận; bằng chứng này chỉ khả dụng tại **recorded_at**. Mọi lần đánh giá dùng một **as_of** cố định.

| Nhãn | Bằng chứng tại as_of | Nhóm chỉ số |
|---|---|---|
| **PASS_ON_TIME** | Đã biết completed_at, và completed_at không sau due_at | PASS |
| **FAIL_COMPLETED_LATE** | Đã biết completed_at, và completed_at sau due_at | FAIL |
| **OVERDUE_NO_PROOF** | Đã quá due_at, nhưng chưa có bằng chứng hoàn thành có thể dùng | UNKNOWN về kết quả hoàn thành; **cảnh báo vận hành** |
| **PENDING_BEFORE_DUE** | Chưa tới deadline, chưa có bằng chứng | Chưa đủ điều kiện vào cohort đã tới hạn |
| **UNKNOWN_TIME_OR_EVIDENCE** | Thiếu deadline, timestamp mâu thuẫn hoặc bằng chứng không đủ tin | UNKNOWN cần điều tra |
| **NOT_APPLICABLE** | Công việc được phê duyệt nằm ngoài tập phải chịu SLA | Ngoài mẫu số, báo riêng |

**OVERDUE_NO_PROOF không đồng nghĩa đã chứng minh hoàn thành trễ.** Ví dụ sự kiện thật sự hoàn thành trước hạn nhưng event xác nhận thất lạc hoặc chậm đi qua CDC. Tuy vậy, trường hợp này phải tạo cảnh báo vì **người sử dụng chưa có đủ bằng chứng đúng hạn**. Nếu hợp đồng yêu cầu *bằng chứng xuất hiện trước cutoff*, đây có thể là FAIL của **một metric riêng** về thời gian công bố.

### 2.1. Quy tắc phân loại theo thời gian

~~~text
Nếu có bằng chứng đã xuất hiện trước hoặc tại as_of:
    completed_at <= due_at  -> PASS_ON_TIME
    completed_at >  due_at  -> FAIL_COMPLETED_LATE

Nếu chưa có bằng chứng đã biết tại as_of:
    as_of > due_at         -> OVERDUE_NO_PROOF
    as_of <= due_at        -> PENDING_BEFORE_DUE

Nếu thiếu/mâu thuẫn timestamp hoặc không rõ nguồn:
    -> UNKNOWN_TIME_OR_EVIDENCE
~~~

Tại đúng deadline, việc **chưa có bằng chứng** chưa đủ để khẳng định công việc quá hạn; quy tắc quá hạn dùng **dấu lớn hơn (>)**. Một công việc hoàn thành **đúng bằng due_at** đạt vì điều kiện PASS dùng **≤**.

Đừng tự thay completed_at thiếu bằng recorded_at hoặc current_timestamp: như vậy một lỗi thiếu giá trị được biến thành một kết quả timeliness sai mà không có bằng chứng.

### 2.2. Tử số, mẫu số và trạng thái UNKNOWN

Với cohort đã đến hạn tại một thời điểm đánh giá sau cutoff:

~~~text
D = số nghĩa vụ thuộc scope phải hoàn thành trước deadline
P = số đã chứng minh hoàn thành đúng hạn
F = số đã xác nhận hoàn thành trễ
Q = số chưa thể xác minh thời điểm hoàn thành
    (bao gồm quá hạn không có bằng chứng và timestamp không tin cậy)

D = P + F + Q

Strict verified on-time rate = 100 × P / D
Confirmed late rate         = 100 × F / D
Unknown rate                = 100 × Q / D

Verified-only pass rate     = 100 × P / (P + F)
~~~

**Strict rate** chỉ tính PASS khi có bằng chứng. **Verified-only rate** có thể hữu ích để phân tích nhóm đã kiểm chứng, nhưng không được dùng thay chỉ số trên toàn bộ nghĩa vụ nếu Q đáng kể. Khi **D = 0**, trả **N/A**, không mặc định 100%.

Những lần đánh giá trước hạn cần tách **PENDING_BEFORE_DUE** khỏi mẫu số cohort đã đến hạn. Khi tính đúng tại ranh giới cutoff, hợp đồng phải nêu có dùng \`due_at <= as_of\` cho tập đến hạn hay chỉ chốt ngay sau deadline. Bài thực hành bên dưới dùng các snapshot **sau 10:00**, nên không có tranh chấp ranh giới.

### 2.3. Khóa nghiệp vụ và tập kỳ vọng

Một chỉ số đúng hạn phải bắt đầu từ **sổ nghĩa vụ kỳ vọng**, không chỉ từ các hàng đã hoàn thành. Nếu một batch **chưa từng xuất hiện** ở bảng kết quả, nó vẫn là nghĩa vụ cần điều tra.

Tối thiểu xác định:

- **Grain:** một delivery_id (không phải một attempt hay một thông điệp retry).
- **Scope:** nguồn, kênh, loại lô, kỳ ngày, SLA version, quy tắc miễn trừ.
- **Danh sách kỳ vọng:** manifest/outbox, lịch orchestration hoặc registry độc lập đã xác minh.
- **Thời điểm nghĩa vụ ra đời:** tránh dùng thông tin từ tương lai để đếm các công việc chưa tồn tại tại as_of.
- **Chứng cứ hoàn thành:** event xác nhận thành công, có event_id và version.
- **Mốc ghi bằng chứng:** khi bản chứng cứ trở nên khả dụng để giám sát.

Cần xử lý **dedup, missing source, late arrivals, replay, corrections** trước khi kết luận tử số/mẫu số.

## 3. Hai loại lịch sử không thể trộn làm một

### 3.1. Xu hướng theo kỳ đến hạn

So sánh công việc phải xong **ngày 05/11** với công việc phải xong **ngày 06/11** là so sánh **hai cohort khác nhau**. Mỗi nghĩa vụ thuộc kỳ mà deadline của nó có hiệu lực, ngay cả khi thực tế hoàn thành sang ngày hôm sau.

Nếu GROUP BY **ngày hoàn thành**, những công việc hoàn thành trễ ngày 06/11 có thể biến mất khỏi mẫu của ngày 05/11, làm tỷ lệ ngày 05/11 trông cao hơn thực tế. Với metric **đúng hạn theo nghĩa vụ**, nhóm theo **due_date**, không theo completed_at.

### 3.2. Nhiều lần đánh giá cùng kỳ

Cùng cohort ngày 06/11 có thể được kiểm tra lúc **10:10**, **10:30** và ngày hôm sau sau khi đối soát. Số nghĩa vụ không đổi, nhưng **tập bằng chứng đã biết** có thể thay đổi.

- **10:10:** một công việc chưa có bằng chứng; cảnh báo quá hạn thiếu chứng cứ.
- **10:20:** nguồn bổ sung bằng chứng, xác nhận công việc đã xong lúc 09:58.
- **10:30:** run mới chứng minh công việc đó đã hoàn thành đúng hạn.

Sự thay đổi giữa các run của **cùng một ngày hạn** là **revision/availability effect**, không nhất thiết là cải thiện vận hành thực trong khoảng 20 phút.

### 3.3. Lỗi nhìn thấy tương lai

Nếu chạy lại báo cáo lúc 10:10 sau khi đã có toàn bộ dữ liệu của ngày, mà không lọc theo **recorded_at ≤ 10:10**, truy vấn có thể nhìn thấy sự kiện chỉ xuất hiện lúc 10:20. Đây là **look-ahead leakage**.

Muốn tái hiện điều dashboard **đã biết** tại một thời điểm, phải sử dụng:
1. Tập nghĩa vụ có hiệu lực và đã được biết tại thời điểm đó.
2. Những bằng chứng có **recorded_at không sau as_of**.
3. Phiên bản deadline/SLA có hiệu lực khi đánh giá.
4. Kết quả đã được công bố và mọi correction được biết **không muộn hơn as_of**.

Chỉ có **completed_at** là chưa đủ để tái dựng lịch sử hiểu biết của hệ thống.

## 4. Ví dụ: 12 lô dữ liệu và bốn lần đánh giá

Giả định một nền tảng cần hoàn tất 12 lô dữ liệu của ba kênh WEB, APP và STORE. Mỗi lô có hạn **10:00 giờ Việt Nam** trong ngày nghiệp vụ. Quy tắc là **SLA-1**, không có ngoại lệ pause/holiday trong ví dụ.

**Bằng chứng hoàn thành có hai mốc:** completed_at là lúc thành công, recorded_at là lúc kho giám sát nhận kết quả đó. Tất cả giờ dưới đây cùng ngày với **ngày hạn** ở cột thứ hai.

| Lô | Ngày hạn | Kênh | Deadline | Hoàn thành | Ghi bằng chứng | Tình huống |
|---|---|---|---|---|---|---|
| A01 | 05/11/2026 | WEB | 10:00 | 09:57 | 09:58 | Đúng hạn |
| A02 | 05/11/2026 | APP | 10:00 | 10:00 | 10:01 | Đúng ranh giới |
| A03 | 05/11/2026 | APP | 10:00 | 10:04 | 10:05 | Trễ |
| A04 | 05/11/2026 | STORE | 10:00 | 10:07 | 10:08 | Trễ |
| B01 | 06/11/2026 | WEB | 10:00 | 09:55 | 09:56 | Đúng hạn |
| B02 | 06/11/2026 | APP | 10:00 | 09:59 | 10:00 | Đúng hạn |
| B03 | 06/11/2026 | STORE | 10:00 | **09:58** | **10:20** | Hoàn thành đúng, bằng chứng muộn |
| B04 | 06/11/2026 | STORE | 10:00 | 10:05 | 10:06 | Trễ |
| C01 | 07/11/2026 | WEB | 10:00 | 09:56 | 09:57 | Đúng hạn |
| C02 | 07/11/2026 | APP | 10:00 | 09:59 | 10:00 | Đúng hạn |
| C03 | 07/11/2026 | STORE | 10:00 | 10:03 | 10:04 | Trễ |
| C04 | 07/11/2026 | STORE | 10:00 | — | — | Chưa có chứng cứ |

**C04** vẫn nằm trong danh sách nghĩa vụ kỳ vọng; không được xóa nó khỏi mẫu số chỉ vì kho bằng chứng chưa có dòng.

### 4.1. Bốn snapshot kết quả

| Run | Cohort hạn | as_of | Công bố | PASS | Trễ đã biết | Quá hạn thiếu bằng chứng | Strict % |
|---|---|---|---|---:|---:|---:|---:|
| **R05-F** | 05/11 | 10:30 | FINAL | **2** | **2** | **0** | **50,00%** |
| **R06-E** | 06/11 | **10:10** | PROVISIONAL | **2** | **1** | **1** (B03) | **50,00%** |
| **R06-F** | 06/11 | **10:30** | FINAL | **3** | **1** | **0** | **75,00%** |
| **R07-P** | 07/11 | 10:30 | PROVISIONAL | **2** | **1** | **1** (C04) | **50,00%** |

Mọi run đều sau deadline, mỗi mẫu số **4 nghĩa vụ**.

**Với B03:** tại 10:10, kho chưa có bằng chứng vì recorded_at là 10:20, nên trạng thái là OVERDUE_NO_PROOF. Đến run 10:30, kho biết completed_at = 09:58, nên B03 là PASS_ON_TIME. Tử số tăng từ 2 lên 3, UNKNOWN giảm từ 1 xuống 0. Nghĩa vụ vẫn là bốn, **không phải tám**.

### 4.2. Những câu hỏi cần phân biệt

- **Vận hành ngày 06/11 tốt hơn 05/11?** Hai kết quả FINAL là 75% so với 50%, chênh **+25 điểm phần trăm** trên hai cohort độc lập.
- **R06-E so với R06-F tăng +25 điểm?** Có, nhưng đó là **thay đổi kết quả được chứng minh của cùng cohort do bằng chứng đến muộn**, không chứng minh B03 được xử lý nhanh hơn trong khoảng 10:10–10:30.
- **R07-P có thể gọi là kết quả cuối?** Không. C04 vẫn thiếu bằng chứng, nên cần giữ nhãn **PROVISIONAL** và điều tra.
- **Bao nhiêu công việc thực sự trễ ở R07-P?** Chỉ **một** công việc đã xác nhận trễ (C03); C04 là **quá hạn thiếu bằng chứng**, chưa biết thời điểm hoàn thành thực.

## 5. Thực hành PostgreSQL: dựng lịch sử có khả năng tái lập

Các ví dụ dùng **bảng tạm PostgreSQL**, không cần sửa bảng production. Chúng tập trung vào **một lần hoàn thành hợp lệ cho mỗi delivery_id**. Trong thực tế phải lưu nhật ký attempts, raw event, correction và kiểm tra idempotency trước khi dựng bằng chứng canonical.

### 5.1. Dữ liệu nghĩa vụ kỳ vọng

~~~sql
CREATE TEMP TABLE expected_deliveries (
    delivery_id  text PRIMARY KEY,
    channel      text NOT NULL,
    due_date     date NOT NULL,
    due_at       timestamptz,
    rule_version text NOT NULL
);

INSERT INTO expected_deliveries VALUES
('A01', 'WEB',   DATE '2026-11-05',
 TIMESTAMPTZ '2026-11-05 10:00:00+07', 'SLA-1'),
('A02', 'APP',   DATE '2026-11-05',
 TIMESTAMPTZ '2026-11-05 10:00:00+07', 'SLA-1'),
('A03', 'APP',   DATE '2026-11-05',
 TIMESTAMPTZ '2026-11-05 10:00:00+07', 'SLA-1'),
('A04', 'STORE', DATE '2026-11-05',
 TIMESTAMPTZ '2026-11-05 10:00:00+07', 'SLA-1'),

('B01', 'WEB',   DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:00:00+07', 'SLA-1'),
('B02', 'APP',   DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:00:00+07', 'SLA-1'),
('B03', 'STORE', DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:00:00+07', 'SLA-1'),
('B04', 'STORE', DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:00:00+07', 'SLA-1'),

('C01', 'WEB',   DATE '2026-11-07',
 TIMESTAMPTZ '2026-11-07 10:00:00+07', 'SLA-1'),
('C02', 'APP',   DATE '2026-11-07',
 TIMESTAMPTZ '2026-11-07 10:00:00+07', 'SLA-1'),
('C03', 'STORE', DATE '2026-11-07',
 TIMESTAMPTZ '2026-11-07 10:00:00+07', 'SLA-1'),
('C04', 'STORE', DATE '2026-11-07',
 TIMESTAMPTZ '2026-11-07 10:00:00+07', 'SLA-1');
~~~

Lưu **due_date** riêng giúp giữ được cohort nếu **due_at bị thiếu**. Trường hợp deadline NULL phải là UNKNOWN_DEADLINE và được đưa vào báo cáo quản trị chất lượng, thay vì tự loại khỏi mọi mẫu số. Trong mẫu thực hành, mọi deadline đều đủ.

### 5.2. Dữ liệu bằng chứng hoàn thành

~~~sql
CREATE TEMP TABLE completion_evidence (
    delivery_id  text PRIMARY KEY
                 REFERENCES expected_deliveries(delivery_id),
    completed_at timestamptz NOT NULL,
    recorded_at  timestamptz NOT NULL,
    evidence_id  text NOT NULL UNIQUE
);

INSERT INTO completion_evidence VALUES
('A01',
 TIMESTAMPTZ '2026-11-05 09:57:00+07',
 TIMESTAMPTZ '2026-11-05 09:58:00+07', 'EV-A01'),
('A02',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:01:00+07', 'EV-A02'),
('A03',
 TIMESTAMPTZ '2026-11-05 10:04:00+07',
 TIMESTAMPTZ '2026-11-05 10:05:00+07', 'EV-A03'),
('A04',
 TIMESTAMPTZ '2026-11-05 10:07:00+07',
 TIMESTAMPTZ '2026-11-05 10:08:00+07', 'EV-A04'),

('B01',
 TIMESTAMPTZ '2026-11-06 09:55:00+07',
 TIMESTAMPTZ '2026-11-06 09:56:00+07', 'EV-B01'),
('B02',
 TIMESTAMPTZ '2026-11-06 09:59:00+07',
 TIMESTAMPTZ '2026-11-06 10:00:00+07', 'EV-B02'),
('B03',
 TIMESTAMPTZ '2026-11-06 09:58:00+07',
 TIMESTAMPTZ '2026-11-06 10:20:00+07', 'EV-B03'),
('B04',
 TIMESTAMPTZ '2026-11-06 10:05:00+07',
 TIMESTAMPTZ '2026-11-06 10:06:00+07', 'EV-B04'),

('C01',
 TIMESTAMPTZ '2026-11-07 09:56:00+07',
 TIMESTAMPTZ '2026-11-07 09:57:00+07', 'EV-C01'),
('C02',
 TIMESTAMPTZ '2026-11-07 09:59:00+07',
 TIMESTAMPTZ '2026-11-07 10:00:00+07', 'EV-C02'),
('C03',
 TIMESTAMPTZ '2026-11-07 10:03:00+07',
 TIMESTAMPTZ '2026-11-07 10:04:00+07', 'EV-C03');
~~~

**Không có bằng chứng cho C04**. C04 vẫn có trong expected_deliveries nên sẽ xuất hiện trong phép đối soát khi dùng **LEFT JOIN từ tập kỳ vọng**.

Bảng bằng chứng trên là **curated proof**, không thay raw log. Production phải lưu các lần thử, lần thành công đầu tiên theo quy tắc, sự kiện trùng, nguồn/phiên bản, hành động sửa và thời điểm chứng cứ có hiệu lực. Không được dùng event chưa xác minh hoặc bản ghi “processing started” làm completed_at.

### 5.3. Bốn lần đánh giá theo as-of

~~~sql
CREATE TEMP TABLE dq_sla_runs (
    run_id            text PRIMARY KEY,
    due_date          date NOT NULL,
    as_of             timestamptz NOT NULL,
    publication_state text NOT NULL CHECK (
        publication_state IN ('PROVISIONAL', 'FINAL')
    ),
    rule_version      text NOT NULL
);

INSERT INTO dq_sla_runs VALUES
('R05-F', DATE '2026-11-05',
 TIMESTAMPTZ '2026-11-05 10:30:00+07', 'FINAL', 'SLA-1'),
('R06-E', DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:10:00+07', 'PROVISIONAL', 'SLA-1'),
('R06-F', DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:30:00+07', 'FINAL', 'SLA-1'),
('R07-P', DATE '2026-11-07',
 TIMESTAMPTZ '2026-11-07 10:30:00+07', 'PROVISIONAL', 'SLA-1');
~~~

Mỗi run đo **cohort hạn tương ứng**, không phải những công việc được ghi bằng chứng trong ngày đánh giá. R06-E và R06-F cùng có **bốn nghĩa vụ**.

### 5.4. Phân loại từng nghĩa vụ theo thời điểm đã biết

~~~sql
CREATE TEMP VIEW sla_assessed AS
SELECT
    r.run_id,
    r.due_date,
    r.as_of,
    r.publication_state,
    r.rule_version,
    e.delivery_id,
    e.channel,
    e.due_at,
    c.completed_at,
    c.recorded_at,
    CASE
        WHEN e.due_at IS NULL
            THEN 'UNKNOWN_DEADLINE'
        WHEN c.delivery_id IS NOT NULL
         AND c.completed_at > c.recorded_at
            THEN 'UNKNOWN_TIME_ORDER'
        WHEN c.delivery_id IS NOT NULL
         AND c.completed_at <= e.due_at
            THEN 'PASS_ON_TIME'
        WHEN c.delivery_id IS NOT NULL
            THEN 'FAIL_COMPLETED_LATE'
        WHEN r.as_of > e.due_at
            THEN 'OVERDUE_NO_PROOF'
        ELSE 'PENDING_BEFORE_DUE'
    END AS verdict
FROM dq_sla_runs AS r
JOIN expected_deliveries AS e
  ON e.due_date = r.due_date
 AND e.rule_version = r.rule_version
LEFT JOIN completion_evidence AS c
  ON c.delivery_id = e.delivery_id
 AND c.recorded_at <= r.as_of;
~~~

**Điều kiện quan trọng là c.recorded_at ≤ r.as_of.** Nếu thiếu, run R06-E lúc 10:10 sẽ nhìn thấy bằng chứng B03 chỉ có từ 10:20. Khi đó báo cáo tái hiện quá khứ không còn đúng.

Trong hệ thống thật, còn cần xác minh **khóa nghiệp vụ, timestamp không ở tương lai so với thời điểm ghi nhận, version, nguồn chuẩn, status thành công, quyền ghi và tính nhất quán của correction**. Các bất thường phải được trả UNKNOWN hoặc trạng thái lỗi phù hợp thay vì tự thành PASS.

### 5.5. So sánh hai lần đánh giá cùng cohort

~~~sql
SELECT
    run_id,
    delivery_id,
    completed_at,
    recorded_at,
    verdict
FROM sla_assessed
WHERE run_id IN ('R06-E', 'R06-F')
ORDER BY run_id, delivery_id;
~~~

Kết quả:

| Run | B01 | B02 | B03 | B04 |
|---|---|---|---|---|
| R06-E lúc 10:10 | PASS_ON_TIME | PASS_ON_TIME | **OVERDUE_NO_PROOF** | FAIL_COMPLETED_LATE |
| R06-F lúc 10:30 | PASS_ON_TIME | PASS_ON_TIME | **PASS_ON_TIME** | FAIL_COMPLETED_LATE |

B03 là **revision do bằng chứng đến muộn**, không phải một công việc mới. Nếu hệ thống xóa run R06-E, người vận hành sẽ không giải thích được cảnh báo đã hiển thị tại 10:10.

### 5.6. Tổng hợp P/F/UNKNOWN cho mỗi run

~~~sql
CREATE TEMP VIEW sla_run_results AS
SELECT
    run_id,
    due_date,
    as_of,
    publication_state,
    rule_version,
    count(*) AS expected_count,
    count(*) FILTER (
        WHERE verdict = 'PASS_ON_TIME'
    ) AS pass_count,
    count(*) FILTER (
        WHERE verdict = 'FAIL_COMPLETED_LATE'
    ) AS confirmed_late_count,
    count(*) FILTER (
        WHERE verdict = 'OVERDUE_NO_PROOF'
    ) AS overdue_no_proof_count,
    count(*) FILTER (
        WHERE verdict = 'PENDING_BEFORE_DUE'
    ) AS pending_count,
    count(*) FILTER (
        WHERE verdict LIKE 'UNKNOWN_%'
    ) AS unknown_timestamp_count,
    round(
        100.0 * count(*) FILTER (
            WHERE verdict = 'PASS_ON_TIME'
        ) / nullif(count(*), 0), 2
    ) AS strict_pass_pct
FROM sla_assessed
GROUP BY run_id, due_date, as_of,
         publication_state, rule_version;
~~~

~~~sql
SELECT
    run_id, due_date, publication_state,
    expected_count, pass_count, confirmed_late_count,
    overdue_no_proof_count, pending_count,
    unknown_timestamp_count, strict_pass_pct
FROM sla_run_results
ORDER BY as_of;
~~~

Kết quả kỳ vọng:

| Run | Expected | PASS | Trễ | Quá hạn thiếu chứng cứ | Pending | Unknown timestamp | Strict % |
|---|---:|---:|---:|---:|---:|---:|---:|
| R05-F | 4 | 2 | 2 | 0 | 0 | 0 | **50,00** |
| R06-E | 4 | 2 | 1 | 1 | 0 | 0 | **50,00** |
| R06-F | 4 | 3 | 1 | 0 | 0 | 0 | **75,00** |
| R07-P | 4 | 2 | 1 | 1 | 0 | 0 | **50,00** |

Do tất cả run trong mẫu đều **sau deadline**, ta có:

~~~text
expected_count =
  pass_count + confirmed_late_count
  + overdue_no_proof_count + unknown_timestamp_count

R06-E: 4 = 2 + 1 + 1 + 0
R06-F: 4 = 3 + 1 + 0 + 0
~~~

Trong production, nếu chạy snapshot **trước deadline**, không nên dùng expected_count gồm cả PENDING_BEFORE_DUE làm mẫu số của “tỷ lệ đã đến hạn”. Cần xây **due_eligible_count** theo cutoff và công bố riêng tỷ lệ pending.

### 5.7. Chọn kết quả hiệu lực khi so sánh các ngày

Không đếm hai lần cùng cohort. Trong bộ dữ liệu, mỗi ngày có nhiều nhất **một run FINAL**:

~~~sql
SELECT
    due_date, run_id,
    pass_count, expected_count, strict_pass_pct
FROM sla_run_results
WHERE publication_state = 'FINAL'
ORDER BY due_date;
~~~

Kết quả:

~~~text
2026-11-05  R05-F  2/4  50.00%
2026-11-06  R06-F  3/4  75.00%
~~~

Ngày 07/11 vẫn đang PROVISIONAL và phải được hiển thị ở khu vực giám sát riêng thay vì âm thầm bỏ khỏi dashboard.

Tính biến động giữa hai kỳ FINAL:

~~~sql
WITH series AS (
    SELECT
        due_date,
        run_id,
        strict_pass_pct,
        lag(strict_pass_pct) OVER (
            PARTITION BY rule_version
            ORDER BY due_date
        ) AS previous_pct
    FROM sla_run_results
    WHERE publication_state = 'FINAL'
)
SELECT
    due_date,
    run_id,
    strict_pass_pct,
    strict_pass_pct - previous_pct
      AS change_percentage_points
FROM series
ORDER BY due_date;
~~~

Ngày 06/11 có **+25 điểm phần trăm** so với 05/11. Nếu có nhiều phiên bản FINAL của cùng ngày, cần lưu **revision/supersedes_run_id**, chọn đúng kết quả FINAL hiện hành và giữ kết quả cũ để kiểm toán. Truy vấn trên chỉ minh họa trường hợp **một FINAL được chọn cho mỗi kỳ**.

### 5.8. Tính độ trễ ghi nhận bằng chứng

~~~sql
SELECT
    delivery_id,
    completed_at,
    recorded_at,
    round(
        extract(epoch FROM (
            recorded_at - completed_at
        ))::numeric / 60, 2
    ) AS visibility_lag_minutes
FROM completion_evidence
ORDER BY visibility_lag_minutes DESC, delivery_id;
~~~

B03 có **22 phút** giữa hoàn thành 09:58 và ghi vào kho 10:20. Nếu quy tắc công bố bằng chứng yêu cầu **≤5 phút sau completed_at**, B03 **không đạt chỉ số cung cấp bằng chứng kịp thời**, dù đạt chỉ số hoàn thành trước due_at.

### 5.9. Đánh giá theo phân khúc, tránh tỷ lệ chung che lỗi

~~~sql
SELECT
    due_date,
    channel,
    count(*) AS expected_count,
    count(*) FILTER (
        WHERE verdict = 'PASS_ON_TIME'
    ) AS pass_count,
    count(*) FILTER (
        WHERE verdict = 'FAIL_COMPLETED_LATE'
    ) AS late_count,
    count(*) FILTER (
        WHERE verdict = 'OVERDUE_NO_PROOF'
    ) AS overdue_no_proof_count
FROM sla_assessed
WHERE run_id IN ('R05-F', 'R06-F', 'R07-P')
GROUP BY due_date, channel
ORDER BY due_date, channel;
~~~

Trong R07-P, hai công việc thuộc STORE gồm một công việc hoàn thành trễ (C03) và một chưa có bằng chứng (C04). WEB và APP đã đạt. Tỷ lệ toàn ngày là 50% nhưng nguyên nhân cần được xử lý theo **kênh**.

Nếu một kênh hoàn toàn vắng mặt khỏi dữ liệu đích, GROUP BY chỉ trên bảng đích sẽ **không tạo hàng kênh đó**. Cần registry hoặc manifest nguồn độc lập để bảo đảm scope coverage.

## 6. Thực hành Java 17: tái dựng lịch sử đánh giá

Java có thể tạo snapshot đúng bằng chứng **đã biết tại as_of**. Chương trình sau dùng **Instant** cho thời điểm tuyệt đối và **LocalDate** để lưu ngày hạn.

Đây là phép đo trên những nghĩa vụ đã được đối soát; phần tạo nguồn kỳ vọng, dedup event và bảo đảm tính bất biến của recorded_at thuộc các thành phần trước đó của pipeline.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

public final class TimelinessHistoryInspector {
    enum Verdict {
        PASS_ON_TIME,
        FAIL_COMPLETED_LATE,
        OVERDUE_NO_PROOF,
        PENDING_BEFORE_DUE,
        UNKNOWN_TIME_OR_EVIDENCE
    }

    record Delivery(
        String id,
        LocalDate dueDate,
        Instant dueAt,
        Instant completedAt,
        Instant recordedAt
    ) {}

    record Snapshot(
        int pass, int completedLate, int overdueNoProof,
        int pendingBeforeDue, int unknown
    ) {
        int dueCount() {
            return pass + completedLate + overdueNoProof + unknown;
        }

        Optional<BigDecimal> strictPassPercent() {
            int d = dueCount();
            if (d == 0) return Optional.empty();
            return Optional.of(
                BigDecimal.valueOf(pass)
                    .multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(d),
                            2, RoundingMode.HALF_UP)
            );
        }
    }

    static Verdict evaluate(Delivery d, Instant asOf) {
        if (d.dueAt() == null) {
            return Verdict.UNKNOWN_TIME_OR_EVIDENCE;
        }

        boolean hasCompletion = d.completedAt() != null;
        boolean hasRecorded = d.recordedAt() != null;
        if (hasCompletion != hasRecorded) {
            return Verdict.UNKNOWN_TIME_OR_EVIDENCE;
        }

        // Không dùng bằng chứng có recordedAt nằm sau asOf.
        if (hasRecorded && !d.recordedAt().isAfter(asOf)) {
            if (d.completedAt().isAfter(d.recordedAt())) {
                return Verdict.UNKNOWN_TIME_OR_EVIDENCE;
            }
            return d.completedAt().isAfter(d.dueAt())
                ? Verdict.FAIL_COMPLETED_LATE
                : Verdict.PASS_ON_TIME;
        }

        return asOf.isAfter(d.dueAt())
            ? Verdict.OVERDUE_NO_PROOF
            : Verdict.PENDING_BEFORE_DUE;
    }

    static Snapshot snapshot(
            List<Delivery> deliveries,
            LocalDate cohortDate,
            Instant asOf) {
        int pass = 0, late = 0, overdue = 0;
        int pending = 0, unknown = 0;

        for (Delivery d : deliveries) {
            if (!d.dueDate().equals(cohortDate)) continue;
            switch (evaluate(d, asOf)) {
                case PASS_ON_TIME -> pass++;
                case FAIL_COMPLETED_LATE -> late++;
                case OVERDUE_NO_PROOF -> overdue++;
                case PENDING_BEFORE_DUE -> pending++;
                case UNKNOWN_TIME_OR_EVIDENCE -> unknown++;
            }
        }
        return new Snapshot(pass, late, overdue, pending, unknown);
    }

    static Instant t(String iso) {
        return iso == null ? null
            : OffsetDateTime.parse(iso).toInstant();
    }

    static Delivery d(
            String id, String date,
            String due, String completed, String recorded) {
        return new Delivery(
            id, LocalDate.parse(date),
            t(due), t(completed), t(recorded)
        );
    }

    public static void main(String[] args) {
        List<Delivery> all = List.of(
            d("A01", "2026-11-05", "2026-11-05T10:00:00+07:00",
              "2026-11-05T09:57:00+07:00", "2026-11-05T09:58:00+07:00"),
            d("A02", "2026-11-05", "2026-11-05T10:00:00+07:00",
              "2026-11-05T10:00:00+07:00", "2026-11-05T10:01:00+07:00"),
            d("A03", "2026-11-05", "2026-11-05T10:00:00+07:00",
              "2026-11-05T10:04:00+07:00", "2026-11-05T10:05:00+07:00"),
            d("A04", "2026-11-05", "2026-11-05T10:00:00+07:00",
              "2026-11-05T10:07:00+07:00", "2026-11-05T10:08:00+07:00"),

            d("B01", "2026-11-06", "2026-11-06T10:00:00+07:00",
              "2026-11-06T09:55:00+07:00", "2026-11-06T09:56:00+07:00"),
            d("B02", "2026-11-06", "2026-11-06T10:00:00+07:00",
              "2026-11-06T09:59:00+07:00", "2026-11-06T10:00:00+07:00"),
            d("B03", "2026-11-06", "2026-11-06T10:00:00+07:00",
              "2026-11-06T09:58:00+07:00", "2026-11-06T10:20:00+07:00"),
            d("B04", "2026-11-06", "2026-11-06T10:00:00+07:00",
              "2026-11-06T10:05:00+07:00", "2026-11-06T10:06:00+07:00"),

            d("C01", "2026-11-07", "2026-11-07T10:00:00+07:00",
              "2026-11-07T09:56:00+07:00", "2026-11-07T09:57:00+07:00"),
            d("C02", "2026-11-07", "2026-11-07T10:00:00+07:00",
              "2026-11-07T09:59:00+07:00", "2026-11-07T10:00:00+07:00"),
            d("C03", "2026-11-07", "2026-11-07T10:00:00+07:00",
              "2026-11-07T10:03:00+07:00", "2026-11-07T10:04:00+07:00"),
            d("C04", "2026-11-07", "2026-11-07T10:00:00+07:00",
              null, null)
        );

        Snapshot r05 = snapshot(all, LocalDate.parse("2026-11-05"),
            t("2026-11-05T10:30:00+07:00"));
        Snapshot r06Early = snapshot(all, LocalDate.parse("2026-11-06"),
            t("2026-11-06T10:10:00+07:00"));
        Snapshot r06Final = snapshot(all, LocalDate.parse("2026-11-06"),
            t("2026-11-06T10:30:00+07:00"));
        Snapshot r07 = snapshot(all, LocalDate.parse("2026-11-07"),
            t("2026-11-07T10:30:00+07:00"));

        if (!r05.equals(new Snapshot(2, 2, 0, 0, 0))
                || !r06Early.equals(new Snapshot(2, 1, 1, 0, 0))
                || !r06Final.equals(new Snapshot(3, 1, 0, 0, 0))
                || !r07.equals(new Snapshot(2, 1, 1, 0, 0))) {
            throw new AssertionError("Sai kết quả snapshot");
        }

        System.out.println("R05-F=" + r05.strictPassPercent());
        System.out.println("R06-E=" + r06Early.strictPassPercent());
        System.out.println("R06-F=" + r06Final.strictPassPercent());
        System.out.println("R07-P=" + r07.strictPassPercent());
    }
}
~~~

Kết quả dự kiến:

~~~text
R05-F=Optional[50.00]
R06-E=Optional[50.00]
R06-F=Optional[75.00]
R07-P=Optional[50.00]
~~~

**Giới hạn của code:** Chương trình giả định bằng chứng chỉ có một phiên bản đã xác minh cho mỗi delivery_id và danh sách nguồn kỳ vọng đã đầy đủ. Trong production, cần thêm xử lý **correction append-only, source version, trạng thái thành công, các attempts, duplicate/retry, clock skew và lịch sử bằng chứng**. Không dùng trạng thái “success” do nguồn chưa đáng tin tự khai báo làm bằng chứng hoàn thành.

Chú ý: khi một run được tạo trước deadline, hàm snapshot vẫn có thể hiển thị PASS sớm, nhưng **dueCount() loại PENDING_BEFORE_DUE**. Để tổng hợp theo tập những nghĩa vụ đã đến hạn, cần kết hợp danh mục deadline và mốc cutoff, không chỉ lấy tất cả hàng dự kiến của một ngày.

## 7. Theo dõi xu hướng mà không tạo cải thiện giả

### 7.1. Dùng đúng kỳ đến hạn

Nếu một lô phải hoàn thành ngày 05/11 nhưng hoàn thành sau nửa đêm 06/11, nó vẫn thuộc **cohort đến hạn ngày 05/11** để tính SLA. GROUP BY ngày hoàn thành chỉ trả lời câu hỏi “khối lượng đã làm trong ngày nào?”, không trả lời “nghĩa vụ của ngày nào đã đúng hạn?”.

### 7.2. Phân biệt trend với revision

Run R06-E (50%) và R06-F (75%) đo **cùng bốn công việc**. Đó là hai lần nhìn khác nhau về cùng một kỳ vì bằng chứng B03 xuất hiện muộn. Khi tính xu hướng theo ngày, chỉ chọn **bản kết quả có hiệu lực** theo quy tắc công bố và lưu run trước để kiểm toán.

Không cộng R06-E và R06-F thành **5 PASS/8**. Cũng không tính sự thay đổi 50% → 75% giữa 10:10 và 10:30 thành “đã cải thiện SLA nghiệp vụ trong 20 phút”.

### 7.3. Trung bình tỷ lệ cần trọng số hợp lý

~~~text
Ngày X: 9/10 đúng hạn = 90%
Ngày Y: 1/2 đúng hạn  = 50%

Trung bình đơn giản của hai ngày = 70%
Tỷ lệ trên tổng 12 nghĩa vụ = (9+1)/(10+2)
                            = 10/12 ≈ 83,33%
~~~

**70%** có thể là một chỉ số về **trung bình các ngày** nếu đó là mục tiêu phân tích. Nếu mục tiêu là tỷ lệ công việc đúng hạn trên **toàn bộ 12 nghĩa vụ**, kết quả đúng là **83,33%**.

### 7.4. Một điểm dữ liệu có thể chưa hoàn tất

Ngày 07/11 có R07-P = 50% nhưng **một nghĩa vụ quá hạn chưa có bằng chứng**. Khi biểu diễn trên dashboard, phải gắn rõ **PROVISIONAL, expected_count, confirmed_late, overdue_no_proof**. Không tự coi nó như kết quả FINAL tương đương ngày 05/11 và 06/11.

Nếu lượng dữ liệu đến muộn hoặc tình trạng kiểm toán thay đổi, cần xuất **revision** thay vì xóa lịch sử.

## 8. Những metric nên theo dõi song song

| Chỉ số | Tử số, mẫu số hoặc đơn vị | Tác dụng |
|---|---|---|
| **Verified on-time rate** | PASS / số nghĩa vụ đến hạn | Xu hướng đáp ứng SLA đã chứng minh |
| **Confirmed late rate** | Công việc xác nhận hoàn thành muộn / số nghĩa vụ đến hạn | Phân biệt xử lý trễ thực với chưa có bằng chứng |
| **Overdue without proof rate** | Quá hạn nhưng không có chứng cứ / nghĩa vụ đến hạn | Đo backlog hoặc trễ đồng bộ bằng chứng |
| **Evidence visibility lag** | recorded_at − completed_at | Xác định độ trễ truyền và ghi nhận kết quả |
| **Current overdue age** | as_of − due_at cho việc đang quá hạn không có bằng chứng | Ưu tiên các việc tồn đọng lâu |
| **Confirmed lateness** | completed_at − due_at khi hoàn thành muộn | Đo số phút/giờ trễ thật |
| **P50/P95 completion lateness** | Phân vị trễ trên cohort được chọn | Nhận diện đuôi dài, tránh trung bình che lỗi |
| **Time to detect / recover** | Từ mốc vi phạm tới alert / tới khi xử lý | Đo chất lượng ứng cứu |
| **Missing run / stale metric store** | Kỳ không có snapshot hoặc kết quả cập nhật | Phát hiện hệ thống giám sát tự dừng |
| **Revision frequency** | Số kỳ phải sửa, lý do và mức thay đổi | Theo dõi độ ổn định bằng chứng và quy trình chốt |

**Phân vị P95 phải có mẫu rõ ràng.** Nếu chỉ lấy những việc đã xong, nhóm đang tồn đọng và chưa hoàn thành bị loại khỏi phân tích; kết quả có thể đánh giá quá lạc quan. Nên theo dõi riêng **age of overdue backlog**, và với phân tích thống kê chuyên sâu cân nhắc xử lý dữ liệu chưa quan sát được điểm kết thúc (*right-censoring*).

### 8.1. Theo dõi đồng thời volume và coverage

Một hệ thống kỳ vọng 100 công việc nhưng chỉ nhận 60 bằng chứng đúng hạn có thể báo **60/60 = 100%** trên tập đã nhận. Đây không phải chứng cứ toàn bộ 100 nghĩa vụ đều đạt. Dashboard nên hiển thị **expected, completed, on-time, confirmed-late, overdue-no-proof, unknown, quarantine**.

Nếu một nguồn hoặc kênh hoàn toàn không gửi dữ liệu, tỷ lệ trên các dòng đã đến có thể vẫn rất đẹp. Dùng **registry/manifest nguồn độc lập**, không chỉ bảng kết quả.

### 8.2. Mùa vụ và tính so sánh của kỳ

Để so sánh các kỳ công bằng, giữ cùng **grain, scope, rule version, thời điểm chốt, timezone và SLA**. Khi điều kiện thay đổi, đánh dấu điểm **đứt chuỗi** hoặc tính lại theo quy tắc thống nhất nếu có đủ dữ liệu và được phê duyệt.

Xem thêm theo kênh/nguồn, ngày trong tuần, kỳ đóng sổ, lượng backlog, tài nguyên xử lý và lỗi retry. Một mức giảm từ 90% xuống 80% có thể do tải tăng, do thêm nguồn mới khó xử lý hoặc do deadline bị siết, không nhất thiết một nguyên nhân duy nhất.

## 9. Quy tắc cảnh báo và xử lý vận hành

| Phát hiện | Có thể do | Hành động |
|---|---|---|
| **FAIL_COMPLETED_LATE** tăng | Worker quá tải, dependency chậm, queue tồn đọng | Phân tích thời gian từng stage, tối ưu và điều chỉnh công suất |
| **OVERDUE_NO_PROOF** tăng | Job không chạy, connector không gửi, ledger chậm cập nhật | Đối soát manifest và source of truth, kiểm tra pipeline |
| Tỷ lệ tăng đột ngột sau backfill | Bằng chứng cũ được ghi thêm | Gắn nhãn revision, không diễn giải như tốc độ xử lý tăng đột ngột |
| Một kênh biến mất khỏi báo cáo | Thiếu scope, connector hoặc phân vùng | Kiểm tra registry kênh và dữ liệu đầu vào kỳ vọng |
| Timestamp hoàn thành đồng loạt trùng giờ chạy batch | Gán completed_at từ giờ ghi thay vì giờ hoàn thành thật | Kiểm tra event gốc, sửa quy tắc thời gian |
| Nhiều lô có event_id trùng | Retry/replay không idempotent | Phân biệt attempt và công việc, không nhân mẫu số |
| Không có run mới, dashboard vẫn hiển thị kết quả cũ | Giám sát bị ngừng hoặc metric store stale | Cảnh báo missing run, metric freshness |
| Quy tắc SLA bị sửa không có version | Lịch sử bị đánh giá bằng ngưỡng mới | Khóa definition, tạo version và lưu audit |

### 9.1. Quarantine không có nghĩa xóa khỏi chỉ số

Bản ghi sai timestamp hoặc chưa xác minh có thể bị giữ khỏi bảng phục vụ nghiệp vụ, nhưng vẫn phải có dấu trong **expected_count** và trong báo cáo lỗi. Nếu xóa mọi dòng sai trước khi tính chỉ số, mẫu số sẽ giảm và mức đạt bị thổi phồng.

Nên giữ:

- Khóa nghĩa vụ và event_id; nguồn, kênh, kỳ hạn.
- Deadline và rule_version đã áp dụng.
- Bằng chứng raw, completed_at, recorded_at, timestamp nhận, phiên bản pipeline.
- Mã lỗi, nguyên nhân và trạng thái đang điều tra.
- Người chịu trách nhiệm, thời điểm sửa và chứng cứ đã phê duyệt.
- Run kết quả trước/sau khi correction, liên kết revision.

### 9.2. Từ cảnh báo tới khôi phục có kiểm soát

~~~mermaid
flowchart TD
    A["Sổ nghĩa vụ / deadline"] --> B["So nguồn với bằng chứng hoàn thành"]
    B --> C["Đánh giá snapshot as-of"]
    C --> D{"PASS / FAIL / UNKNOWN?"}
    D -->|PASS| E["Công bố nếu đủ điều kiện"]
    D -->|FAIL| F["Alert stage gây chậm"]
    D -->|UNKNOWN| G["Điều tra thiếu chứng cứ"]
    F --> H["Khôi phục / sửa / replay"]
    G --> H
    H --> I["Tạo run mới cùng cohort"]
    I --> J["Giữ lịch sử revision"]
    J --> C
~~~

Cần phân biệt **đã hoàn tất nhưng bằng chứng ghi chậm**, **chưa hoàn tất thật**, **mất sự kiện**, **clock skew**, **sai đơn vị thời gian**, **quy tắc deadline sai**. Không tự gán completed_at bằng recorded_at để khỏi cảnh báo.

### 9.3. Cơ chế retry và watermark

Một lô có thể phát nhiều event, nhưng grain của chỉ số là **delivery_id**. Hãy xác định **lần hoàn thành thành công đầu tiên được phê duyệt**, không phải attempt cuối cùng hoặc thời gian replay. Retry cùng event_id phải idempotent. Payload khác nhau cùng event_id là **xung đột**, cần giữ bằng chứng.

Watermark giúp nhận biết tiến độ xử lý event time và thời điểm kỳ có thể chốt, nhưng **watermark không tự chứng minh danh sách nguồn đã đủ**. Cần manifest hoặc hệ thống nghiệp vụ độc lập để phát hiện lô chưa bao giờ vào pipeline.

## 10. Lưu lịch sử để tái hiện dashboard và điều chỉnh số liệu

Một kho lịch sử tối thiểu nên có ba lớp:

**(1) Sổ nghĩa vụ:** delivery_id, due_date, due_at, scope, SLA version, business calendar, nguồn kỳ vọng, created_at của nghĩa vụ và các ngoại lệ đã phê duyệt.

**(2) Nhật ký bằng chứng:** completed_at, recorded_at, evidence_id, event status, attempt_id, source version, pipeline version, correction/supersedes và audit. Không xóa bằng chứng cũ khi nhận bản sửa.

**(3) Kết quả run:** run_id, cohort, as_of, publication_state, P/F/UNKNOWN, pending, expected_count, source snapshot, rule version, tỷ lệ, lý do sửa và thời điểm công bố.

Quy tắc tối thiểu:

1. **Không ghi đè số đếm của run đã công bố** khi tính lại cùng kỳ.
2. **Tạo run mới**, gắn supersedes/revision và lý do thay đổi.
3. **Không dùng bằng chứng ghi sau as_of** khi tái hiện run cũ.
4. **Không lấy run PROVISIONAL thay FINAL** nếu consumer yêu cầu kết quả chính thức.
5. **Không cộng run trùng cohort** vào cùng thống kê kỳ.
6. **Không quên số lượng nguồn kỳ vọng**, kể cả nhóm không gửi bản ghi.
7. **Không tự nhận thành công** khi kho metric không có run mới; cần giám sát chính hệ thống giám sát.

Kết quả FINAL chỉ nên công bố khi điều kiện chốt được thỏa: nguồn kỳ vọng đầy đủ, mốc thời gian đáng tin, rule version đúng, các ngoại lệ được xử lý theo chính sách và provenance đầy đủ. Bằng chứng correction sau FINAL cần tạo **revision**, không sửa ngược âm thầm màn hình lịch sử.

## 11. Bài tập tình huống

### Bài 1 — Phân biệt hai SLA

Một lô đến hạn 10:00, thực sự hoàn thành 09:58, nhưng bằng chứng chỉ có thể truy vấn từ 10:20. Đánh giá SLA hoàn thành trước 10:00 và SLA cung cấp bằng chứng trước 10:05. Hai kết luận có nhất thiết giống nhau không?

### Bài 2 — So sánh hai lần đánh giá cùng ngày

Trong dữ liệu mục 4, B03 có trạng thái nào tại R06-E lúc 10:10 và R06-F lúc 10:30? Sự khác nhau có chứng minh đội vận hành đã xử lý nhanh hơn trong 20 phút đó không?

### Bài 3 — Tính tỷ lệ theo cohort

Dùng 12 công việc của ví dụ:

1. Tính P/F/OVERDUE_NO_PROOF cho cả bốn run.
2. Tính strict pass rate và verified-only rate cho R06-E và R07-P.
3. So R05-F với R06-F; tính chênh điểm phần trăm.
4. Giải thích vì sao không cộng R06-E và R06-F làm 8 nghĩa vụ.

### Bài 4 — Chỉ số không có đủ bằng chứng

Một ngày có 100 nghĩa vụ đã đến hạn; 80 có bằng chứng hoàn thành đúng hạn, 10 được xác nhận hoàn thành trễ, 10 quá hạn chưa có chứng cứ. Hãy tính strict pass rate, confirmed late rate, overdue-no-proof rate và verified-only pass rate.

### Bài 5 — Tổng hợp theo trọng số

Ngày X có 9/10 đúng hạn; ngày Y có 1/2 đúng hạn. Tính tỷ lệ chung của 12 nghĩa vụ và so với trung bình đơn giản của hai tỷ lệ.

### Bài 6 — Ghi nhận muộn sau công bố FINAL

Một run FINAL ban đầu ghi 80% đúng hạn. Sau backfill, 5 nghĩa vụ từng thiếu bằng chứng được chứng minh đã hoàn thành trước deadline. Bạn sẽ lưu bản sửa, thông báo consumer và đối chiếu nguồn như thế nào? Có nên xóa run cũ không?

### Bài 7 — Thiết kế metric cho pipeline thật

Hãy đề xuất ba metric: **COMPLETED_BY_DEADLINE**, **EVIDENCE_VISIBLE_WITHIN_5_MIN** và **OVERDUE_NO_PROOF**. Với mỗi metric, nêu grain, nguồn kỳ vọng, deadline, P/F/UNKNOWN, cách xử lý pending, rule version, ngưỡng và owner.

### Bài 8 — Sự kiện hoàn thành sang ngày sau

Một lô đến hạn 23:59 ngày 05/11, hoàn thành 00:10 ngày 06/11. Nên gắn vào ngày nào khi đo SLA theo cohort hạn? Nếu dashboard muốn đo khối lượng đã xử lý thì dùng ngày nào? Vì sao cần timezone và business calendar rõ?

### Đáp án gợi ý

1. **PASS** cho SLA hoàn thành (09:58 trước 10:00); **FAIL** cho SLA bằng chứng trước 10:05 (ghi 10:20). Hai phép đo bảo vệ hai yêu cầu khác nhau.
2. R06-E: **OVERDUE_NO_PROOF**; R06-F: **PASS_ON_TIME**. Thời gian hoàn thành thực không thay đổi; bằng chứng chỉ được nhìn thấy muộn.
3. R05-F **2/2/0**; R06-E **2/1/1**; R06-F **3/1/0**; R07-P **2/1/1** (P/F/quá hạn thiếu chứng cứ). Strict của R06-E/R07-P là **2/4 = 50%**; verified-only là **2/3 ≈ 66,67%**. R06-F so R05-F tăng **+25 điểm phần trăm**. Hai run R06 là **hai quan sát của cùng bốn việc**, không phải tám việc khác nhau.
4. Strict **80%**, late **10%**, overdue-no-proof **10%**, verified-only **80/90 ≈ 88,89%**. Không được khẳng định 20% đã hoàn thành trễ vì 10% chưa có chứng cứ.
5. Tỷ lệ toàn bộ công việc **10/12 ≈ 83,33%**, trung bình hai ngày **(90%+50%)/2 = 70%**. Chúng trả lời hai câu hỏi khác nhau.
6. Tạo **run revision mới**, giữ run cũ, liên kết nguyên nhân, completed_at/recorded_at, nguồn, rule version, P/F/Q trước/sau, thời điểm công bố và người phê duyệt. Không kết luận cải thiện vận hành thực nếu chỉ là bổ sung bằng chứng của kỳ cũ.
7. Xác định nghĩa vụ từ source outbox/manifest, completion ledger cho thời điểm hoàn thành thật, reporting ledger cho thời điểm bằng chứng khả dụng. Metric và SLA của từng lớp phải **khác nhau**, có version, trạng thái chưa kết luận và lịch sử sửa.
8. Đo SLA theo **cohort đến hạn 05/11**, ghi hoàn thành trễ; khối lượng xử lý theo **ngày hoàn thành 06/11**. Múi giờ/giờ mùa hè và quy tắc ngày làm việc phải được định nghĩa trước.

## 12. Checklist trước khi công bố chuỗi lịch sử timeliness

- [ ] Đã xác định **consumer, quyết định, grain, nguồn kỳ vọng và phạm vi**.
- [ ] Có **due_at, due_date, SLA version, timezone, lịch nghiệp vụ và ngoại lệ** được phê duyệt.
- [ ] Phân biệt **event_at, completed_at, recorded_at, evaluated_at/as_of, published_at**.
- [ ] Không trộn **SLA hoàn thành** với **SLA công bố bằng chứng**.
- [ ] Đã phân loại riêng **PASS, hoàn thành trễ, quá hạn chưa có bằng chứng, pending trước hạn và UNKNOWN**.
- [ ] Có **tử số, mẫu số, P/F/Q, expected volume, pending volume và source coverage**.
- [ ] Chọn **cohort theo deadline**, không chỉ theo ngày có kết quả.
- [ ] Có khả năng tái hiện **những gì dashboard biết tại as_of**, không nhìn thấy dữ liệu tương lai.
- [ ] Giữ nhiều lần đánh giá cùng kỳ và **revision/supersedes** khi có late evidence/backfill.
- [ ] Không tính trùng cùng nghĩa vụ do **retry, replay hoặc hai run của cùng cohort**.
- [ ] Theo dõi **xu hướng theo version, mức độ trưởng thành của kỳ và phân khúc**, không chỉ phần trăm toàn hệ thống.
- [ ] Có **cảnh báo missing run, stale watermark, overdue backlog, evidence visibility lag**.
- [ ] Có **owner, severity, lịch khắc phục, cách quarantine và audit**.
- [ ] Đã xác nhận kịp thời không chứng minh dữ liệu đã **đầy đủ, hợp lệ, chính xác, nhất quán hay duy nhất**.

**Kết luận:** Theo dõi khả năng đáp ứng thời hạn qua lịch sử vận hành đòi hỏi lưu được **những công việc phải hoàn thành, deadline, thời gian hoàn thành thực, thời gian ghi bằng chứng và các lần đánh giá có phiên bản**. Khi tách được sự chậm trễ nghiệp vụ với sự chậm trễ của dữ liệu giám sát, đồng thời giữ đúng cohort, mẫu số và lịch sử as-of, nhóm DATA_QUALITY mới có thể phân tích xu hướng SLA công bằng, phát cảnh báo đúng nguyên nhân và hỗ trợ quyết định nghiệp vụ đáng tin cậy.
