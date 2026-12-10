# Phân biệt thiếu giá trị, thiếu bản ghi và thiếu phạm vi dữ liệu

## Mục tiêu học tập

Trong chương **Tính đầy đủ** của module **DATA_QUALITY**, dữ liệu có thể thiếu theo ba cách khác nhau: một bản ghi đã có nhưng thiếu trường quan trọng; một đối tượng nghiệp vụ đáng lẽ phải xuất hiện lại không có bản ghi; hoặc cả một phần phạm vi cần quan sát (kênh bán, vùng, khoảng thời gian, nguồn dữ liệu) chưa được thu thập hay xử lý. Ba hiện tượng này có nguyên nhân, cách đo và hậu quả khác nhau.

Ví dụ, báo cáo ghi “98% đơn hàng có đủ mã khách hàng” chỉ nói về các đơn **đã có trong báo cáo**. Báo cáo vẫn có thể bỏ sót hàng trăm đơn từ một chi nhánh, thậm chí thiếu toàn bộ một kênh bán. Vì vậy, đánh giá completeness không dừng ở kiểm tra NULL hay định dạng cột.

Sau bài này, người học có thể:

1. Phân biệt **thiếu giá trị (value/attribute completeness)**, **thiếu bản ghi (record completeness/record coverage)** và **thiếu phạm vi dữ liệu (scope/coverage completeness)**.
2. Xác định đối tượng kỳ vọng, khóa nghiệp vụ, đơn vị đếm, thời gian chốt dữ liệu và nguồn đối chiếu độc lập.
3. Xây dựng phép đo có **tử số, mẫu số, điều kiện áp dụng, ngoại lệ và trường hợp không thể xác minh**.
4. Thực hành profiling và đối soát bằng **PostgreSQL**, đồng thời minh họa kiểm tra bằng **Java 17**.
5. Khoanh vùng lỗi do nhập liệu, parse, lọc, JOIN, mất sự kiện, thay đổi nguồn, độ trễ hoặc thiếu cấu hình phạm vi.
6. Đưa kết quả vào quy tắc giám sát pipeline, phân loại bản ghi lỗi và quyết định nghiệp vụ phù hợp.

> **Nguyên tắc:** Chỉ một tỷ lệ “không NULL” không đủ chứng minh dữ liệu đầy đủ. Hãy hỏi: **đã nhận đủ đối tượng cần có chưa, có bao phủ toàn bộ phạm vi cần đánh giá chưa, và các bản ghi nhận được đã đủ trường cần dùng chưa?**

## 1. Ba loại thiếu dữ liệu

| Loại thiếu | Đối tượng bị thiếu | Ví dụ | Bằng chứng cần có |
|---|---|---|---|
| **Thiếu giá trị** | Một hoặc nhiều thuộc tính trên **bản ghi đã tồn tại** | Đơn O102 có trạng thái PAID nhưng thiếu mã giao dịch | Bản ghi thực nhận và quy tắc trường bắt buộc theo nghiệp vụ |
| **Thiếu bản ghi** | Một **đối tượng hoặc sự kiện kỳ vọng** không xuất hiện trong tập đích | Đơn A02 tồn tại ở nguồn nhưng không có trong bảng báo cáo | Danh sách khóa/manifest nguồn để anti-join với đích |
| **Thiếu phạm vi** | Một **phân vùng của không gian dữ liệu kỳ vọng** bị bỏ qua | Kênh STORE không được nạp trong kỳ báo cáo dù nằm trong phạm vi | Danh mục kênh, vùng, nguồn, ngày hoặc phân vùng phải được nạp |

Trong thực tế, ba loại có thể xảy ra đồng thời. Cần đặt các phép đo cạnh nhau, vì mỗi tỷ lệ trả lời một câu hỏi khác nhau.

### 1.1. Thiếu giá trị: bản ghi có mặt nhưng trường bắt buộc chưa có

Giả sử dòng đơn hàng tồn tại:

| order_id | payment_state | payment_reference |
|---|---|---|
| O101 | PAID | TX101 |
| O102 | PAID | NULL |
| O103 | PENDING | NULL |

Với quy tắc **“đơn PAID phải có payment_reference”**, chỉ O102 vi phạm. O103 là **không áp dụng** (NOT_APPLICABLE), vì chưa thanh toán; không được coi là lỗi chỉ vì mã tham chiếu rỗng.

Các biểu hiện cần nhận biết:

- **NULL thực:** cột không có giá trị.
- **Chuỗi rỗng:** giá trị là chuỗi độ dài 0.
- **Khoảng trắng hoặc ký tự trống:** ví dụ một dấu cách; quy tắc trim phải thống nhất với hợp đồng.
- **Sentinel do nguồn quy định:** “N/A”, “UNKNOWN”, “-”, “0000”. Không được tự coi mọi token là thiếu nếu nghiệp vụ chưa xác nhận.
- **Giá trị mặc định che sự thiếu:** ngày 1970-01-01, số 0 hoặc false có thể là giá trị đúng hoặc giá trị thay thế sai; phải đối chiếu cách sinh dữ liệu.

Một giá trị **không rỗng** có thể vẫn **không hợp lệ** (mã giao dịch sai pattern) hoặc **không chính xác** (mã không tồn tại ở cổng thanh toán). Completeness chỉ trả lời “đã có thông tin cần thiết chưa?”, chưa chứng minh thông tin đó đúng sự thật.

### 1.2. Thiếu bản ghi: đối tượng cần có biến mất

Có thể hệ thống nguồn đã ghi nhận bảy đơn, nhưng data warehouse chỉ có bốn đơn. Tất cả bốn dòng ở warehouse đều đủ trường bắt buộc thì **field completeness trên warehouse vẫn có thể đạt 100%**, song **record coverage chỉ là 4/7**.

Những nguyên nhân phổ biến: sự kiện bị mất, connector lỗi, job chỉ xử lý một phần, filter nhầm, JOIN làm rơi dòng, parse failure không được ghi nhận, dedup sai khóa, hoặc bản ghi đến muộn sau thời điểm chốt.

Muốn đo thiếu bản ghi, cần một **tập đối tượng kỳ vọng đáng tin cậy**. Nếu chỉ có bảng đích, không thể biết đối tượng nào hoàn toàn vắng mặt. Số dòng của ngày hôm qua có thể gợi ý bất thường nhưng không tự chứng minh một đơn cụ thể đã bị mất.

### 1.3. Thiếu phạm vi: cả nhóm dữ liệu ngoài tầm quan sát

“Phạm vi” là phần dữ liệu mà quyết định nghiệp vụ phải bao trùm. Ví dụ:

- Báo cáo doanh thu cần **WEB, APP và STORE**, nhưng pipeline chỉ đọc WEB/APP.
- Kho dữ liệu cần các ngày trong một kỳ kế toán, nhưng mất **toàn bộ phân vùng ngày cuối tháng**.
- Báo cáo thị trường cần đủ **miền Bắc, Trung, Nam**, nhưng một hệ thống chi nhánh chưa được tích hợp.
- Dashboard hoạt động cho mọi đối tác, nhưng chỉ có dữ liệu của các đối tác đã đăng ký connector.

Thiếu phạm vi khác với thiếu bản ghi ở **đơn vị theo dõi**: ngoài việc đối chiếu khóa từng dòng, cần danh mục các **nguồn, kênh, vùng, thời kỳ hoặc nhóm bắt buộc**. Nếu một kênh không gửi bất kỳ bản ghi nào, không nên ngay lập tức kết luận không có đơn phát sinh: có thể kênh đó thực sự không có giao dịch, hoặc kết nối đã hỏng. Phải kiểm tra **manifest, trạng thái lô, heartbeat hoặc số lượng kỳ vọng từ nguồn**.

### 1.4. Các loại thiếu liên hệ với nhau thế nào?

~~~mermaid
flowchart TD
    A["Phạm vi nghiệp vụ kỳ vọng<br/>Kênh, vùng, thời kỳ, nguồn"] --> B["Nguồn phải có dữ liệu<br/>Registry/manifest/số đếm"]
    B --> C["Các đối tượng/bản ghi kỳ vọng<br/>Khóa nghiệp vụ"]
    C --> D["Các bản ghi thực nhận<br/>Raw, staging, đích"]
    D --> E["Trường bắt buộc theo điều kiện<br/>NULL/blank/sentinel"]
    A -. "Thiếu phạm vi" .-> F["Kênh/partition không được phủ"]
    C -. "Thiếu bản ghi" .-> G["Khóa có ở nguồn, không ở đích"]
    E -. "Thiếu giá trị" .-> H["Bản ghi có, thuộc tính thiếu"]
~~~

Một phép đo completeness tốt nên có ít nhất **ba lát cắt** khi chúng liên quan tới quyết định sử dụng dữ liệu: đầy đủ trường trên tập hiện có, bao phủ đối tượng kỳ vọng, và bao phủ nhóm/phân vùng bắt buộc.

## 2. Chốt điều kiện đánh giá trước khi tính tỷ lệ

Trước khi viết SQL, xác định:

| Nội dung | Câu hỏi | Ví dụ |
|---|---|---|
| **Consumer và quyết định** | Ai dùng dữ liệu để làm gì? | Kế toán chốt doanh thu ngày theo mọi kênh bán |
| **Nguồn kỳ vọng** | Nơi nào biết số đối tượng phải có? | Sổ đơn hàng vận hành; manifest nạp dữ liệu |
| **Data product đích** | Đang kiểm tra bảng/API nào? | Bảng snapshot order_snapshot |
| **Grain** | Một đơn vị đếm là gì? | 1 dòng cho mỗi order_id trong ngày |
| **Khóa đối chiếu** | Ghép nguồn–đích bằng khóa nào? | order_id toàn cục duy nhất; nếu không, dùng khóa ghép |
| **Scope** | Những kênh, vùng, trạng thái, phiên bản nào cần có? | WEB, APP, STORE của ngày nghiệp vụ |
| **Thời điểm chốt** | Đã kết thúc cửa sổ và thời hạn nhận trễ chưa? | Chốt sau watermark/grace period đã phê duyệt |
| **Eligibility của trường** | Bản ghi nào phải có giá trị này? | Chỉ đơn PAID phải có mã giao dịch |
| **Thiếu bằng chứng** | Khi nguồn/manifest không sẵn sàng thì làm gì? | UNKNOWN; tạm dừng kết luận coverage |
| **Owner và xử lý** | Ai xác minh và ai sửa? | Nhóm ingest, chủ nguồn và chủ báo cáo |

**Không dùng dữ liệu đích làm bằng chứng duy nhất cho tổng số đối tượng kỳ vọng.** Nếu dữ liệu mất trước khi vào đích, một query trên đích không thể tìm ra khóa đã biến mất. Cần một trong các bằng chứng độc lập: danh sách khóa nguồn, event log đáng tin, manifest số đếm, registry kỳ vọng, lịch phân vùng hoặc hệ thống đối soát.

Một phép **JOIN** cũng có thể che lỗi: JOIN một-nhiều làm tăng số dòng; INNER JOIN loại bỏ bản ghi thiếu quan hệ. Cần chuẩn hóa đơn vị đếm và thực hiện kiểm tra khóa trước khi cộng số đếm.

## 3. Công thức và mẫu số của ba phép đo

### 3.1. Field completeness — tỷ lệ có giá trị theo điều kiện

Với quy tắc **đơn PAID phải có payment_reference**, gọi:

- **S:** tập đơn thuộc phạm vi đã nhận ở bảng đích.
- **E:** các đơn thuộc S có payment_state = PAID.
- **D_value = |E|:** số đơn cần có reference.
- **P_value:** số đơn trong E có reference đáp ứng quy tắc **có giá trị**.

~~~text
Field completeness (%) = 100 × P_value / D_value
~~~

Đơn PENDING/FAILED là **NOT_APPLICABLE**. Đơn có payment_state NULL hoặc token chưa được xác nhận thuộc **UNKNOWN_ELIGIBILITY** và cần thống kê riêng, không tự xem là PENDING.

Nếu bản ghi PAID thiếu reference, đó là **FAIL** của field completeness. Nếu một phép đối soát accuracy thiếu chứng từ đối chiếu, đó có thể là **UNKNOWN** của accuracy; các trạng thái cần được định nghĩa theo từng chỉ số.

### 3.2. Record coverage — tỷ lệ đối tượng kỳ vọng đã đến

Với tập khóa nguồn **K_expected** và tập khóa đích **K_received** trong cùng thời gian/scope:

~~~text
D_record = |K_expected|

P_record = |K_expected ∩ K_received|

Record coverage (%) = 100 × P_record / D_record

Missing records = |K_expected \ K_received|
Unexpected records = |K_received \ K_expected|
~~~

Với nguồn có khóa đúng và đủ, **P_record + missing_records = D_record**. Trường hợp mục đích là đo *sự kiện* thì khóa có thể là **event_id**; với snapshot là **order_id**; không lấy cùng một đơn trong bảng lịch sử sự kiện làm nhiều đơn nghiệp vụ.

**Không chỉ so sánh COUNT(*)**. Nguồn có bảy khóa, đích cũng có bảy dòng nhưng mất một khóa và xuất hiện một khóa ngoài danh sách: tổng số dòng bằng nhau mà coverage vẫn thấp hơn 100%. Anti-join theo khóa giúp chỉ ra chính xác đối tượng thiếu.

### 3.3. Scope coverage — tỷ lệ nhóm/phân vùng kỳ vọng đã được phục vụ

Với tập nhóm bắt buộc **G_expected** được khai báo độc lập và tập nhóm đã được xác nhận có dữ liệu/chạy nạp thành công **G_ready**:

~~~text
D_scope = |G_expected|

P_scope = |G_expected ∩ G_ready|

Scope coverage (%) = 100 × P_scope / D_scope
~~~

Phải định nghĩa **ready** theo nghiệp vụ:

- Nếu từng nhóm *được kỳ vọng có bản ghi* trong kỳ, có thể xác định ready là **có ít nhất một bản ghi đã nhận**, đồng thời kiểm tra record coverage của nhóm.
- Nếu nhóm có thể **hợp lệ khi không có giao dịch**, ready nên dựa vào **manifest hoặc xác nhận hoàn thành của nguồn**, thay vì yêu cầu tối thiểu một dòng.
- Nếu cần **bao phủ theo ngày × kênh × vùng**, mẫu số là tập các tổ hợp bắt buộc, không phải riêng số kênh hay số vùng.

**G_expected = rỗng** phải được xử lý riêng: có thể “không có nhóm nào được cấu hình” chứ không phải 100% bao phủ. Khi mẫu số bằng 0, trả trạng thái **N/A/UNKNOWN** theo chính sách, không mặc định 100%.

### 3.4. Đừng trộn mẫu số của ba chỉ số

| Chỉ số | Mẫu số đúng | Điều không thể kết luận từ chỉ số |
|---|---|---|
| Field completeness | Bản ghi nhận được **có nghĩa vụ** chứa trường | Những bản ghi biến mất có đủ trường hay không |
| Record coverage | Tập khóa/bản ghi **kỳ vọng** từ nguồn đáng tin | Những nhóm kỳ vọng chưa bao giờ được nguồn cung cấp có được phủ không |
| Scope coverage | Tập nhóm/phân vùng **bắt buộc** từ registry/hợp đồng | Mỗi nhóm đã nhận đủ từng bản ghi và đủ từng trường hay chưa |

Không cộng hoặc lấy trung bình ba tỷ lệ rồi gọi là “overall completeness 90%” nếu chưa có mô hình tổng hợp, trọng số và cách giải thích được chủ quyết định phê duyệt.

## 4. Tình huống thực tế: dữ liệu bán hàng ba kênh

Giả định ngày 05/11/2026, nguồn nghiệp vụ có **7 đơn** thuộc ba kênh WEB, APP và STORE. Kho phân tích mới nhận **4 đơn**:

| Đơn | Kênh | Trạng thái | Reference ở nguồn | Đã tới đích? | Ghi chú |
|---|---|---|---|---|---|
| W01 | WEB | PAID | TX-W01 | Có | Đủ trường |
| W02 | WEB | PAID | NULL | Có | **Thiếu giá trị** |
| W03 | WEB | PENDING | NULL | Có | Reference không áp dụng |
| A01 | APP | PAID | TX-A01 | Có | Đủ trường |
| A02 | APP | PAID | Chuỗi chỉ có dấu cách | **Không** | **Thiếu bản ghi** tại kênh vẫn có dữ liệu |
| S01 | STORE | PAID | TX-S01 | **Không** | Không có bản ghi nào của STORE |
| S02 | STORE | PENDING | NULL | **Không** | Không có bản ghi nào của STORE |

**Tính tay:**

1. **Field completeness ở đích** cho payment_reference của đơn PAID: W01 và A01 đạt, W02 thiếu. Tử số **2**, mẫu số **3**, tỷ lệ **66,67%**.
2. **Record coverage từ nguồn sang đích**: có 4/7 đơn, tỷ lệ **57,14%**. Khóa thiếu: **A02, S01, S02**.
3. **Scope coverage theo kênh** (giả định cả ba kênh đều phải có đơn trong kỳ): WEB và APP có dữ liệu, STORE vắng hoàn toàn ⇒ **2/3 = 66,67%**.
4. Nếu tính field completeness trên **toàn bộ 7 đơn nguồn** với điều kiện PAID, có 5 đơn PAID và 3 đơn có reference ⇒ **3/5 = 60%**.

Kết quả **66,67% ở đích** không thể dùng để khẳng định chất lượng toàn nguồn là 66,67%: nó chỉ nói về **3 đơn PAID đã đến**. Sự thiếu bản ghi và thiếu một kênh có thể tạo **selection bias** khiến tỷ lệ trường nhìn tốt hơn hoặc xấu hơn thực tế.

### 4.1. Vai trò của nguồn kỳ vọng

Ở ví dụ này, tập nguồn có cả STORE nên anti-join theo khóa có thể phát hiện STORE bị thiếu ở đích. Tuy nhiên, nếu connector STORE dừng **trước cả khi ghi dữ liệu vào bảng nguồn dùng để đối chiếu**, phép so sánh nguồn–đích có thể cho kết quả hoàn hảo giả. Muốn biết một kênh phải được thu thập, cần **danh mục kênh bắt buộc**, lịch giao nhận/manifest và trạng thái nguồn.

Nói cách khác:

- **Thiếu bản ghi** trả lời “khóa nào có ở nguồn nhưng chưa tới đích?”.
- **Thiếu phạm vi** trả lời “những nguồn/phân vùng nào bắt buộc nhưng chưa được thu thập, chưa hoàn tất hoặc chưa có bằng chứng sẵn sàng?”.
- Nếu cả nguồn và đích cùng thiếu một phân vùng, **registry kỳ vọng** vẫn có thể phát hiện sự thiếu đó.

## 5. Thực hành SQL: phân biệt ba loại thiếu

Các ví dụ dùng **PostgreSQL**, bảng tạm và dữ liệu giả lập. Không cần tạo bảng trong hệ thống thật. Các truy vấn bên dưới chủ yếu đo theo **ngày 2026-11-05** và giả định **order_id** là khóa duy nhất toàn cục. Khi khóa chỉ duy nhất trong một kênh, phải dùng khóa ghép **(channel, order_id)** ở cả nguồn và đích.

### 5.1. Khởi tạo dữ liệu và danh mục kênh

~~~sql
CREATE TEMP TABLE required_channels (
    channel text PRIMARY KEY
);

INSERT INTO required_channels (channel)
VALUES ('WEB'), ('APP'), ('STORE');

CREATE TEMP TABLE source_orders (
    order_id          text PRIMARY KEY,
    business_date     date NOT NULL,
    channel           text NOT NULL,
    payment_state     text,
    payment_reference text
);

CREATE TEMP TABLE target_orders (
    order_id          text PRIMARY KEY,
    business_date     date NOT NULL,
    channel           text NOT NULL,
    payment_state     text,
    payment_reference text
);

INSERT INTO source_orders VALUES
('W01', DATE '2026-11-05', 'WEB',   'PAID',    'TX-W01'),
('W02', DATE '2026-11-05', 'WEB',   'PAID',    NULL),
('W03', DATE '2026-11-05', 'WEB',   'PENDING', NULL),
('A01', DATE '2026-11-05', 'APP',   'PAID',    'TX-A01'),
('A02', DATE '2026-11-05', 'APP',   'PAID',    ' '),
('S01', DATE '2026-11-05', 'STORE', 'PAID',    'TX-S01'),
('S02', DATE '2026-11-05', 'STORE', 'PENDING', NULL);

INSERT INTO target_orders VALUES
('W01', DATE '2026-11-05', 'WEB', 'PAID',    'TX-W01'),
('W02', DATE '2026-11-05', 'WEB', 'PAID',    NULL),
('W03', DATE '2026-11-05', 'WEB', 'PENDING', NULL),
('A01', DATE '2026-11-05', 'APP', 'PAID',    'TX-A01');
~~~

Các bảng thực tế nên lưu **batch_id, thời điểm nhận, version schema, nguồn và tham chiếu kiểm toán**. Dữ liệu trong bộ ví dụ đã xác định cùng ngày, cùng grain và không có bản ghi trùng khóa để tập trung vào ba loại thiếu.

### 5.2. Kiểm tra thiếu giá trị trên những bản ghi đã đến

~~~sql
WITH scoped AS (
    SELECT *
    FROM target_orders
    WHERE business_date = DATE '2026-11-05'
),
measured AS (
    SELECT
        count(*) FILTER (
            WHERE payment_state = 'PAID'
        ) AS eligible_paid,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        ) AS with_reference,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND (payment_reference IS NULL
                   OR btrim(payment_reference) = '')
        ) AS missing_reference,
        count(*) FILTER (
            WHERE payment_state IS NULL
               OR payment_state NOT IN ('PAID', 'PENDING', 'FAILED')
        ) AS unknown_eligibility
    FROM scoped
)
SELECT *,
       round(
           100.0 * with_reference / nullif(eligible_paid, 0), 2
       ) AS reference_completeness_pct
FROM measured;
~~~

Kết quả: **eligible_paid = 3**, **with_reference = 2**, **missing_reference = 1**, **unknown_eligibility = 0**, **reference_completeness_pct = 66,67%**.

Tỷ lệ này **không bao gồm những đơn PAID chưa tới target**. Phải nêu rõ phạm vi đo là *đơn PAID hiện có ở target*, không gắn nhãn “toàn bộ đơn PAID”. Nếu trạng thái thanh toán NULL, số bản ghi không thể xác định eligibility phải được công bố riêng, không tự loại khỏi hệ thống cảnh báo.

Để tìm dòng lỗi:

~~~sql
SELECT order_id, channel, payment_state, payment_reference
FROM target_orders
WHERE business_date = DATE '2026-11-05'
  AND payment_state = 'PAID'
  AND (
      payment_reference IS NULL
      OR btrim(payment_reference) = ''
  )
ORDER BY channel, order_id;
~~~

Truy vấn trả về **W02**. Quy tắc **btrim** mặc định xử lý dấu cách ở hai đầu; nếu hợp đồng yêu cầu xử lý tab, khoảng trắng Unicode hoặc sentinel, cần bổ sung bước nhận diện có chủ đích. Không tự coi “0” hoặc false là thiếu.

### 5.3. Kiểm tra thiếu bản ghi bằng anti-join

~~~sql
SELECT
    s.order_id,
    s.channel,
    s.business_date
FROM source_orders AS s
LEFT JOIN target_orders AS t
       ON t.order_id = s.order_id
      AND t.business_date = s.business_date
WHERE s.business_date = DATE '2026-11-05'
  AND t.order_id IS NULL
ORDER BY s.channel, s.order_id;
~~~

Kết quả: **A02**, **S01** và **S02**. Điều kiện thời gian trong **ON** giúp tránh ghép nhầm snapshot khác ngày.

Tính record coverage theo **khóa nguồn**:

~~~sql
WITH expected AS (
    SELECT order_id, business_date
    FROM source_orders
    WHERE business_date = DATE '2026-11-05'
),
counts AS (
    SELECT
        count(*) AS expected_count,
        count(t.order_id) AS matched_count
    FROM expected AS e
    LEFT JOIN target_orders AS t
           ON t.order_id = e.order_id
          AND t.business_date = e.business_date
)
SELECT
    expected_count,
    matched_count,
    expected_count - matched_count AS missing_count,
    round(
        100.0 * matched_count / nullif(expected_count, 0), 2
    ) AS record_coverage_pct
FROM counts;
~~~

Kết quả: **7 kỳ vọng, 4 đã đến, 3 thiếu, record_coverage_pct = 57,14%**.

Truy vấn giả định **khóa không lặp** trên từng bảng; nếu dữ liệu không có ràng buộc unique, phải kiểm tra trùng và chọn grain đúng trước khi kết luận. Ngoài chiều nguồn → đích, nên khảo sát cả chiều **bản ghi chỉ có ở đích** để phát hiện bản ghi ngoài danh sách kỳ vọng:

~~~sql
SELECT t.order_id, t.channel
FROM target_orders AS t
LEFT JOIN source_orders AS s
       ON s.order_id = t.order_id
      AND s.business_date = t.business_date
WHERE t.business_date = DATE '2026-11-05'
  AND s.order_id IS NULL;
~~~

Với mẫu này, không có bản ghi ngoài nguồn.

### 5.4. Kiểm tra thiếu phạm vi theo danh mục kênh

Phải bắt đầu từ danh sách **required_channels**, không chỉ GROUP BY các kênh đang xuất hiện trong target. Nếu chỉ GROUP BY target, kênh STORE bị mất sẽ không xuất hiện trong kết quả.

~~~sql
WITH source_counts AS (
    SELECT channel, count(*) AS source_rows
    FROM source_orders
    WHERE business_date = DATE '2026-11-05'
    GROUP BY channel
),
target_counts AS (
    SELECT channel, count(*) AS target_rows
    FROM target_orders
    WHERE business_date = DATE '2026-11-05'
    GROUP BY channel
)
SELECT
    c.channel,
    coalesce(s.source_rows, 0) AS source_rows,
    coalesce(t.target_rows, 0) AS target_rows,
    CASE
        WHEN coalesce(s.source_rows, 0) = 0
            THEN 'NO_SOURCE_ROWS_CHECK_MANIFEST'
        WHEN coalesce(t.target_rows, 0) = 0
            THEN 'MISSING_CHANNEL_AT_TARGET'
        WHEN t.target_rows < s.source_rows
            THEN 'PARTIAL_RECORD_COVERAGE'
        ELSE 'ROWS_PRESENT_RECONCILE_KEYS'
    END AS finding
FROM required_channels AS c
LEFT JOIN source_counts AS s USING (channel)
LEFT JOIN target_counts AS t USING (channel)
ORDER BY c.channel;
~~~

Kết quả:

| Kênh | Source rows | Target rows | Phát hiện |
|---|---:|---:|---|
| APP | 2 | 1 | PARTIAL_RECORD_COVERAGE |
| STORE | 2 | 0 | MISSING_CHANNEL_AT_TARGET |
| WEB | 3 | 3 | ROWS_PRESENT_RECONCILE_KEYS |

**Lưu ý:** nguồn và đích có số dòng bằng nhau **không chứng minh** khóa khớp; phải anti-join. Trạng thái **NO_SOURCE_ROWS_CHECK_MANIFEST** là chưa đủ bằng chứng, không tự kết luận nguồn lỗi hay không có đơn.

Tỷ lệ bao phủ kênh bằng **định nghĩa minh họa** “kênh kỳ vọng có giao dịch nguồn và đã nhận ít nhất một dòng ở target”:

~~~sql
WITH target_channels AS (
    SELECT DISTINCT channel
    FROM target_orders
    WHERE business_date = DATE '2026-11-05'
),
counts AS (
    SELECT
        count(*) AS expected_channels,
        count(t.channel) AS channels_present_in_target
    FROM required_channels AS e
    LEFT JOIN target_channels AS t USING (channel)
)
SELECT
    expected_channels,
    channels_present_in_target,
    round(
        100.0 * channels_present_in_target
        / nullif(expected_channels, 0), 2
    ) AS observed_channel_coverage_pct
FROM counts;
~~~

Kết quả: **3 kênh bắt buộc, 2 kênh có dữ liệu, 66,67%**.

Nếu có kênh được phép không phát sinh giao dịch, **“ít nhất một dòng” không phải điều kiện bao phủ thích hợp**. Lúc đó xây dựng bảng manifest có **(business_date, channel, expected_partition, delivery_status, expected_count, watermark)**; channel/partition sẵn sàng khi **manifest xác nhận hoàn tất**, kể cả số đơn bằng 0. Thiếu manifest/heartbeat là một trường hợp **chưa thể xác minh** cần cảnh báo phù hợp.

### 5.5. Kiểm tra cả tầng nguồn để tránh mẫu số lệch

Nếu dữ liệu nguồn đủ tin cậy, có thể đo cùng quy tắc trên **toàn tập nguồn**:

~~~sql
WITH metric AS (
    SELECT
        count(*) FILTER (
            WHERE payment_state = 'PAID'
        ) AS eligible_paid,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        ) AS pass_rows
    FROM source_orders
    WHERE business_date = DATE '2026-11-05'
)
SELECT eligible_paid, pass_rows,
       round(
           100.0 * pass_rows / nullif(eligible_paid, 0), 2
       ) AS source_field_completeness_pct
FROM metric;
~~~

Kết quả **3/5 = 60%** so với **2/3 = 66,67%** ở target. Chênh lệch thể hiện tập quan sát khác nhau; từ phép đo này **không thể suy kết luận** pipeline đã sửa hay làm hỏng reference nếu chưa đối chiếu giá trị từng khóa và các phép biến đổi.

### 5.6. Câu hỏi dành cho dữ liệu quy mô lớn

Đối với hàng triệu bản ghi, phép anti-join theo khóa có thể tốn tài nguyên. Có thể dùng phân vùng ngày, kênh, hash/bucket, snapshot increment hoặc bảng đối soát đã chuẩn hóa. Tuy nhiên:

- **Tổng count** và checksum tổng quan chỉ là bước sàng lọc; không thay thế kiểm tra khóa khi cần xác định bản ghi thiếu.
- **Bloom filter** hay đối chiếu xác suất có thể giúp giảm chi phí nhưng cần hiểu sai số, đặc biệt khi quyết định mang rủi ro cao.
- Khi nguồn có biến động, cần **chốt snapshot nhất quán** trước khi so sánh; nếu nguồn và đích chụp ở hai thời điểm khác nhau, kết quả có thể báo thiếu giả.
- Khi sự kiện đến muộn, phải có **watermark/grace period**, ghi kỳ nào còn tạm tính và khi nào backfill đã hoàn tất.

## 6. Thực hành kiểm tra completeness bằng Java 17

Java hữu ích khi pipeline cần phát hiện thiếu trường ngay khi nhận bản ghi và đối soát tập khóa theo batch. Ví dụ sau thực hiện ba phép đo với dữ liệu đã giải mã, giả định **source** và **target** đã được chọn cùng ngày/scope, có cùng grain. Nó ném lỗi nếu có **order_id trùng trong cùng tập** để tránh biến mất bản ghi do Map ghi đè.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

public final class CompletenessProfiler {
    public record Order(
            String orderId,
            String channel,
            String paymentState,
            String paymentReference) {}

    public record Results(
            long expectedRecords,
            long receivedExpectedRecords,
            long eligiblePaidInTarget,
            long withReference,
            long missingPaidReference,
            long unknownEligibility,
            long expectedChannels,
            long observedChannels) {

        public long missingRecords() {
            return expectedRecords - receivedExpectedRecords;
        }

        public Optional<BigDecimal> recordCoveragePercent() {
            return percent(receivedExpectedRecords, expectedRecords);
        }

        public Optional<BigDecimal> fieldCompletenessPercent() {
            return percent(withReference, eligiblePaidInTarget);
        }

        public Optional<BigDecimal> channelCoveragePercent() {
            return percent(observedChannels, expectedChannels);
        }

        private static Optional<BigDecimal> percent(
                long numerator, long denominator) {
            if (denominator == 0) {
                return Optional.empty();
            }
            return Optional.of(
                BigDecimal.valueOf(numerator)
                    .multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(denominator),
                            2, RoundingMode.HALF_UP)
            );
        }
    }

    private static Map<String, Order> byId(
            Collection<Order> orders) {
        Map<String, Order> result = new HashMap<>();
        for (Order row : orders) {
            if (row.orderId() == null) {
                throw new IllegalArgumentException("Missing order ID");
            }
            if (result.putIfAbsent(row.orderId(), row) != null) {
                throw new IllegalArgumentException(
                    "Duplicate order ID: " + row.orderId());
            }
        }
        return result;
    }

    public static Results profile(
            Collection<Order> source,
            Collection<Order> target,
            Set<String> requiredChannels) {

        Map<String, Order> sourceById = byId(source);
        Map<String, Order> targetById = byId(target);
        long matched = sourceById.keySet().stream()
                .filter(targetById::containsKey)
                .count();

        long eligiblePaid = 0;
        long withReference = 0;
        long unknownEligibility = 0;
        Set<String> observedChannels = new HashSet<>();

        for (Order row : targetById.values()) {
            if (requiredChannels.contains(row.channel())) {
                observedChannels.add(row.channel());
            }
            if ("PAID".equals(row.paymentState())) {
                eligiblePaid++;
                // Tương đương btrim() mặc định trong bài: trim dấu cách ASCII.
                String ref = row.paymentReference();
                if (ref != null
                        && !ref.replaceAll("^ +| +$", "").isEmpty()) {
                    withReference++;
                }
            } else if (!"PENDING".equals(row.paymentState())
                    && !"FAILED".equals(row.paymentState())) {
                unknownEligibility++;
            }
        }

        return new Results(
            sourceById.size(),
            matched,
            eligiblePaid,
            withReference,
            eligiblePaid - withReference,
            unknownEligibility,
            requiredChannels.size(),
            observedChannels.size()
        );
    }
}
~~~

Với các danh sách Java tương ứng bảng SQL và **requiredChannels = {WEB, APP, STORE}**, kết quả kỳ vọng:

~~~text
expectedRecords           = 7
receivedExpectedRecords   = 4
missingRecords            = 3
eligiblePaidInTarget      = 3
withReference             = 2
missingPaidReference      = 1
unknownEligibility        = 0
expectedChannels          = 3
observedChannels          = 2

recordCoveragePercent     = 57.14%
fieldCompletenessPercent  = 66.67%
channelCoveragePercent    = 66.67%
~~~

**Giới hạn của đoạn mã:** Nó đo sự hiện diện của kênh dựa vào bản ghi target và **chưa** xác minh manifest của kênh không giao dịch. Nó cũng giả định source/target không có khóa trùng, cùng scope, cùng ngày và cùng cách ghi nhận. Trước khi dùng trong hệ thống thực, cần kiểm soát **đơn ngoài scope**, **khóa chỉ tồn tại ở target**, **số dòng bị parser loại**, **nguồn snapshot**, **timestamp**, **manifest** và các trường hợp UNKNOWN. Với dữ liệu rất lớn, nên dùng đối soát phân vùng/distributed thay vì tải toàn bộ bản ghi vào bộ nhớ Java.

## 7. Nguyên nhân gốc và các lớp kiểm soát

| Lớp pipeline | Thiếu giá trị có thể xuất phát từ | Thiếu bản ghi/phạm vi có thể xuất phát từ |
|---|---|---|
| **Hệ thống nhập liệu** | Người nhập bỏ trường bắt buộc, hệ thống không validate | Chi nhánh chưa tạo giao dịch, sự kiện chưa được phát |
| **Connector/file/API** | Mapping cột sai, API trả field thiếu | Một trang phân trang bị bỏ, file chưa tới, connector của một đối tác tắt |
| **Parse/staging** | Parser chuyển token thành NULL, cắt chuỗi | Dòng parse lỗi bị drop, schema không tương thích, partition không được xử lý |
| **Transform/SQL** | LEFT JOIN tạo cột NULL, COALESCE che thiếu | INNER JOIN loại bản ghi, filter sai, dedup nhầm khóa |
| **Orchestration** | Bảng làm giàu cập nhật muộn | Job không chạy, một nhánh DAG fail, watermark đứng yên |
| **Reporting** | Dashboard hiển thị blank thay NULL | Bộ lọc ẩn kênh/vùng, dùng thiếu ngày, chỉ tổng hợp một phần dữ liệu |

Cần lưu **đếm đầu vào–đầu ra** qua từng giai đoạn:

~~~text
Source expected
    |
    |-- Source emitted
          |-- Connector received
                 |-- Parsed valid
                 |-- Parse rejected / quarantine
                       |-- Transformed
                       |-- Filtered by approved rule
                       |-- Unexpectedly dropped
                             |-- Loaded at destination
~~~

Sơ đồ thể hiện các bước phân loại ý nghĩa; số lượng có thể thay đổi có chủ đích khi **lọc, ghép, tách, explode hoặc dedup**. Không áp bất biến “count trước = count sau” cho mọi phép biến đổi. Thay vào đó, định nghĩa **grain và phép đối soát thích hợp cho từng cạnh** của pipeline.

### 7.1. Phản ứng theo loại thiếu

| Phát hiện | Hành động phù hợp |
|---|---|
| Đơn PAID thiếu payment_reference | Giữ riêng đơn cần xác minh; hỏi nguồn; không tạo mã giả |
| Đơn A02 không tới đích | Truy vết khóa qua landing → staging → transform → target; backfill có idempotency |
| STORE mất toàn bộ kênh | Kiểm tra connector, lịch nhận, registry, manifest, watermark; cảnh báo chủ vận hành |
| Có kênh không phát sinh đơn hợp lệ | Yêu cầu manifest “đã giao đủ, count=0” trước khi xác nhận phạm vi đã phủ |
| Không có nguồn đối soát độc lập | Ghi **UNKNOWN / chưa thể đo record coverage**, không khẳng định 100% |
| Một phân vùng đến sau cutoff | Đánh dấu **PROVISIONAL**, tính lại sau grace period, lưu revision |

**Không xóa các bản ghi lỗi để làm tăng tỷ lệ field completeness.** Quarantine có thể cần thiết để ngăn quyết định sai, nhưng số bản ghi bị giữ phải được đưa vào **báo cáo bao phủ và đối soát**, tránh biến mất khỏi mẫu số một cách âm thầm.

## 8. Giám sát completeness theo nhiều tầng

Một dashboard DQ nên cho thấy ít nhất:

| Metric | Đơn vị/mẫu số | Trả lời |
|---|---|---|
| **Required-field completeness** | PASS / số bản ghi thuộc diện cần trường | Các bản ghi đã nhận có đủ thông tin phải có không? |
| **Record coverage** | Khóa nguồn tìm thấy ở đích / tất cả khóa kỳ vọng | Có mất bản ghi trong đường truyền/biến đổi không? |
| **Scope coverage** | Nhóm hoàn tất / số nhóm bắt buộc | Có thiếu cả kênh, ngày, vùng hoặc nguồn không? |
| **Unknown eligibility** | Không xác định áp dụng quy tắc / số bản ghi trong scope | Có bao nhiêu trường hợp không thể gán nghĩa? |
| **Rejected/quarantined** | Số bản ghi bị loại/giữ theo batch và mã lỗi | Có bản ghi bị ẩn khỏi bảng đầu ra không? |
| **Freshness / last successful batch** | Độ trễ từ mốc chốt đến khi có dữ liệu | Chỉ số thiếu là do bản ghi đến muộn hay nguồn ngừng? |
| **Source–target key mismatch** | Khóa thiếu và khóa bất thường theo nhóm | Sự cố xảy ra ở phân khúc nào? |

Theo dõi các metric trên theo **ngày, nguồn, kênh, vùng, phiên bản schema và kỳ vận hành**. Tỷ lệ tổng có thể che việc STORE hoàn toàn biến mất trong khi WEB vẫn tốt. Với tính kịp thời, cần lưu cả **event time, ingestion time, watermark và trạng thái công bố** để tránh báo nhầm khi dữ liệu còn trong thời gian cho phép đến trễ.

Không nên đặt cùng một ngưỡng cho mọi quyết định. Ví dụ một đơn thiếu xác nhận thanh toán có thể phải bị chặn riêng dù chỉ là 1/10.000 đơn; trong báo cáo khám phá dữ liệu, có thể cho phép một số trường phụ không có giá trị nếu đã được chú thích. **Ngưỡng và hành động** phải do chủ quyết định nghiệp vụ phê duyệt.

### 8.1. Hợp đồng chỉ số minh họa

~~~yaml
data_product: daily_order_snapshot
business_date: "2026-11-05"
grain: "one row per order_id per business_date"
required_scope:
  channels: [WEB, APP, STORE]
field_metric:
  id: PAID_REFERENCE_COMPLETENESS
  eligibility: "payment_state = PAID"
  pass: "payment_reference non-null and non-blank"
  numerator: 2
  denominator: 3
  pass_pct: 66.67
record_metric:
  id: SOURCE_TO_TARGET_ORDER_COVERAGE
  source_of_expected_keys: "source_orders"
  numerator_matched_keys: 4
  denominator_expected_keys: 7
  pass_pct: 57.14
scope_metric:
  id: REQUIRED_CHANNEL_PRESENCE
  assumption: "each required channel has source orders this day"
  numerator_channels_present: 2
  denominator_required_channels: 3
  pass_pct: 66.67
status: PROVISIONAL
~~~

Mẫu YAML trên là **ví dụ tài liệu phép đo**, không phải cấu hình tự động của module. Trong sản phẩm thật cần bổ sung **metric version**, kỳ hiệu lực, timestamp, nguồn đối chiếu, owner, số UNKNOWN, số quarantine, trạng thái hoàn tất và quy trình sửa.

## 9. Bài tập tình huống

### Bài 1 — Phân loại thiếu dữ liệu

Báo cáo tháng 11 có các phát hiện: (a) một đơn đã ghi nhưng mã khách hàng NULL; (b) 15 sự kiện có trong log nguồn nhưng không có ở warehouse; (c) hai ngày cuối tháng không có partition dù lịch yêu cầu; (d) một chi nhánh không có giao dịch, nhưng manifest xác nhận chạy thành công với count = 0.

Hãy phân loại từng trường hợp và nêu bằng chứng cần để kết luận.

### Bài 2 — Tính ba chỉ số

Dùng dữ liệu bảy đơn ở mục 4. Tính:

1. Field completeness của mã tham chiếu trong **các đơn PAID đã tới target**.
2. Record coverage giữa nguồn và đích.
3. Scope coverage theo kênh khi cả ba kênh đều bắt buộc và đều có giao dịch nguồn.
4. Giải thích vì sao không thể cộng hoặc lấy trung bình ba tỷ lệ thành một “overall completeness” duy nhất.

### Bài 3 — Bẫy tổng dòng

Nguồn có các khóa **A, B, C, D**. Đích có các khóa **A, B, C, X**. COUNT(*) đều bằng 4. Hỏi có bao nhiêu khóa thiếu và vì sao COUNT(*) không phát hiện?

### Bài 4 — Chưa có dữ liệu kỳ vọng

Bảng đích có 100% bản ghi không NULL. Không có manifest nguồn, danh mục nhóm kỳ vọng hay số đếm nguồn. Nhóm dự án muốn công bố “100% completeness”. Hãy chỉ ra điều được biết, điều chưa biết và ba nguồn bằng chứng nên bổ sung.

### Bài 5 — Ảnh hưởng của đến trễ

Báo cáo lúc 08:00 có coverage 80% cho sự kiện ngày hôm qua, nhưng nguồn xác nhận còn trong grace period đến 10:00. Đến 10:30, tỷ lệ đạt 99,9%. Bạn sẽ ghi các kết quả ra sao để người dùng không hiểu sai?

### Gợi ý đáp án

1. (a) **Thiếu giá trị**, xác nhận trường có bắt buộc với dòng đó; (b) **thiếu bản ghi**, đối soát khóa và batch; (c) **thiếu phạm vi**, đối chiếu lịch phân vùng; (d) **không nhất thiết thiếu**, manifest xác nhận nguồn hoàn thành với 0 bản ghi hợp lệ.
2. Field = **2/3 = 66,67%**; record = **4/7 = 57,14%**; scope = **2/3 = 66,67%**. Ba chỉ số có **đơn vị đo, mẫu số và ý nghĩa khác nhau**, không nên gộp vô điều kiện.
3. Thiếu **D**, thừa **X**. Tổng số dòng bằng nhau dù tập khóa khác nhau; cần anti-join hai chiều.
4. Chỉ biết các bản ghi **đã đến** có giá trị theo quy tắc. Chưa biết các khóa kỳ vọng và nhóm kỳ vọng đã đủ chưa. Cần log/manifest nguồn, registry phạm vi và sổ sự kiện/đếm khóa độc lập.
5. Đánh dấu bản 08:00 là **PROVISIONAL**, ghi watermark và số chưa đến; bản 10:30 là một kết quả mới (**FINAL** nếu hoàn tất theo chính sách), bảo toàn lịch sử và giải thích sự thay đổi do dữ liệu đến trễ.

## 10. Checklist trước khi kết luận dữ liệu “đầy đủ”

- [ ] Đã xác định **người sử dụng, quyết định và phạm vi nghiệp vụ cần phủ**.
- [ ] Có **grain và khóa nghiệp vụ** chính xác, nhất quán ở nguồn–đích.
- [ ] Có **nguồn đối chiếu độc lập** cho số bản ghi kỳ vọng; biết giới hạn của nguồn đó.
- [ ] Có **registry/manifest** cho kênh, vùng, ngày, partition hoặc nguồn bắt buộc.
- [ ] Đã đo **thiếu giá trị** theo điều kiện nghiệp vụ, phân biệt NULL/blank/sentinel.
- [ ] Đã đo **thiếu bản ghi** bằng tập khóa kỳ vọng, không chỉ so sánh tổng số dòng.
- [ ] Đã đo **thiếu phạm vi** kể cả các nhóm không xuất hiện trong dữ liệu đích.
- [ ] Đã công bố **tử số, mẫu số, N/A, UNKNOWN, NOT_APPLICABLE**, cửa sổ và thời điểm chốt.
- [ ] Đã kiểm soát **late arrivals, watermark, source snapshot, replay và dedup**.
- [ ] Đã theo dõi **bản ghi bị parser từ chối/quarantine và số dòng qua từng tầng pipeline**.
- [ ] Có **owner, ngưỡng, cảnh báo, cách truy vết và hành động khi phát hiện thiếu**.
- [ ] Đã xác nhận **field completeness không thay cho record/scope coverage**, và completeness không thay cho validity/accuracy.

**Kết luận:** Tính đầy đủ của dữ liệu phải được nhìn ở ba cấp: **các giá trị bắt buộc trong bản ghi**, **các đối tượng cần có** và **toàn bộ phạm vi cần quan sát**. Khi kết hợp nguồn kỳ vọng, registry phạm vi, profiling SQL/Java và giám sát pipeline, nhóm DATA_QUALITY mới phát hiện được thiếu hụt bị che khuất và đưa ra quyết định dựa trên bằng chứng. Dữ liệu có đủ mặt vẫn cần được đánh giá tiếp về **hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.
