# Xử lý khóa thiếu, khóa tái sử dụng và khóa thay đổi theo thời gian

## Mục tiêu bài học

Trong module **DATA_QUALITY**, **tính duy nhất (uniqueness)** không chỉ là kiểm tra `COUNT(DISTINCT id)` hoặc đặt ràng buộc `UNIQUE` trên một cột. Trong dữ liệu thực tế, mã định danh có thể **thiếu**, **bị tái sử dụng cho một thực thể khác** hoặc **thay đổi trong khi thực thể vẫn là một**. Khi ấy, một truy vấn khử trùng đơn giản có thể gộp nhầm hai khách hàng, tách đôi lịch sử của cùng một khách, hoặc loại bỏ một sự kiện hợp lệ.

Bài này thuộc chương **Tính duy nhất**, hướng dẫn thiết kế quy tắc và xử lý các tình huống đó dựa trên **hạt dữ liệu (grain), phạm vi khóa, thời gian hiệu lực, registry định danh và bằng chứng nguồn**. Các phép kiểm tra liên kết với sáu chiều chất lượng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**, đồng thời sử dụng profiling, SQL, Java và quality gate để bảo vệ pipeline.

Sau bài học, người học có thể:

1. Phân biệt **event ID**, **khóa nghiệp vụ**, **khóa phiên bản** và **định danh thực thể ổn định**.
2. Phát hiện khóa `NULL`/rỗng, khóa trùng do retry, khóa tái sử dụng và xung đột phân bổ khóa.
3. Quản lý lịch sử ánh xạ theo **khoảng hiệu lực nửa mở** để một mã có thể hợp lệ thuộc hai thực thể ở **hai giai đoạn khác nhau**, nhưng không được đồng thời thuộc hai thực thể.
4. Bảo toàn lịch sử khi khách hàng chuyển từ khóa cũ sang khóa mới, không làm hỏng khóa ngoại và phép tổng hợp.
5. Viết kiểm tra PostgreSQL và Java 17+ có phân loại rõ **đã xác minh**, **thiếu khóa**, **thiếu ánh xạ**, **mơ hồ** và **mâu thuẫn định danh**.
6. Thiết lập metric, quality gate, quarantine và quy trình sửa/replay an toàn.

## 1. Trước tiên phải hỏi: “Duy nhất theo cái gì?”

Không có một loại khóa duy nhất dùng được cho mọi tầng dữ liệu.

| Loại định danh | Ví dụ | Phạm vi duy nhất đúng | Điều cần tránh |
| --- | --- | --- | --- |
| **Event ID** | `event_id=E012` | Mỗi sự kiện nguồn trong namespace đã định | Một sự kiện retry được ghi hai lần không phải hai giao dịch mới. |
| **Khóa nghiệp vụ** | `customer_code=C300` | Theo source, tenant và chính sách hiệu lực | Không mặc định một mã thuộc cùng người mãi mãi. |
| **Khóa phiên bản** | `(customer_id, version)` | Một phiên bản thay đổi của một thực thể | Nhiều version của cùng customer trong CDC không tự là lỗi trùng. |
| **Định danh nội bộ ổn định** | `identity_id=P5` | Một thực thể theo registry có thẩm quyền | Không dùng mã nghiệp vụ có thể đổi làm khóa thực thể vĩnh viễn. |
| **Khóa ghép** | `(source_system, tenant_id, external_key)` | Không gian mã đã khai báo | Hai tenant có thể hợp lệ cùng dùng `C100`. |
| **Khóa surrogate kỹ thuật** | `customer_sk=...` | Một dòng hoặc một phiên bản dimension, tùy mô hình | Surrogate của một dòng SCD2 không nhất thiết là ID ổn định của toàn thực thể. |

**Grain** trả lời “mỗi dòng đại diện cho cái gì?”:

- Trong raw event log: một **lần nhận** có thể lặp do retry; grain của sự kiện thực tế là một **`event_id`**.
- Trong lịch sử thay đổi: một dòng là một **phiên bản**, nên có thể có nhiều dòng trên cùng `customer_code`.
- Trong bảng khách hàng hiện hành: mỗi `identity_id` có thể có một dòng, còn `external_key` là thuộc tính hiện thời.
- Trong bảng ánh xạ khóa: một dòng là một **quãng thời gian phân bổ khóa cho thực thể**.

Không kiểm tra `UNIQUE(external_key)` trên bảng lịch sử rồi coi mọi lần xuất hiện sau là lỗi. Ngược lại, nếu bảng hiện hành có hai thực thể cùng chiếm một khóa trong **cùng khoảng hiệu lực**, đó có thể là xung đột nghiêm trọng.

### 1.1. Bốn tình huống dễ nhầm

| Tình huống | Minh họa | Kết luận |
| --- | --- | --- |
| **Khóa thiếu** | Đơn có `customer_code=NULL` hoặc chỉ khoảng trắng | Không thể xác minh liên kết theo mã này; cần chính sách xử lý missing key. |
| **Retry cùng sự kiện** | `E012` xuất hiện hai lần với payload nghiệp vụ như nhau | Thừa một **lần nhận**, không nhất thiết có hai khách. |
| **Khóa tái sử dụng theo thời gian** | `C300` thuộc P3 đến 05/12, thuộc P4 từ 08/12 | Có thể hợp lệ nếu có chính sách thu hồi và hiệu lực **không chồng lấn**. |
| **Khóa thay đổi cho cùng thực thể** | P5 dùng `C400` đến 04/12, sau đó `C401` | Cần giữ hai alias lịch sử cùng trỏ về P5; không tạo hai người chỉ vì đổi mã. |

Còn một trường hợp khác: `C500` được cấp đồng thời cho P6 và P7. Đây là **xung đột ánh xạ đang có hiệu lực**, không được giải quyết bằng `MIN(identity_id)` hoặc tùy tiện giữ dòng đến trước.

## 2. Khóa thiếu: đừng chế định danh không có bằng chứng

### 2.1. Phân biệt những loại “thiếu”

Một khóa có thể thiếu dưới nhiều dạng:

- SQL `NULL`;
- chuỗi rỗng `''` hoặc chỉ khoảng trắng;
- placeholder `'N/A'`, `'UNKNOWN'`, `'0000'` nếu contract xác nhận chúng không phải mã thực;
- ID parse được nhưng **không thuộc namespace** hiện hành;
- có business key nhưng thiếu **định danh thực thể tham chiếu** để xác minh ánh xạ;
- có event ID nhưng thiếu business key; hoặc ngược lại.

Không tự mặc định mọi `'0'` hay `'UNKNOWN'` là rỗng nếu đây có thể là mã hợp lệ theo hệ thống nguồn. Quy tắc chuẩn hóa phải có **version** và được data owner phê duyệt.

### 2.2. Vì sao `COUNT(DISTINCT key)` có thể gây hiểu nhầm?

PostgreSQL `COUNT(DISTINCT external_key)` **không đếm `NULL`**. Trong khi đó, `GROUP BY external_key` gom các `NULL` thành một nhóm. Hai dòng không có khóa không trở thành cùng một thực thể chỉ vì nằm trong cùng nhóm NULL.

Ví dụ:

~~~sql
WITH sample(customer_code) AS (
    VALUES ('C100'), ('C100'), (NULL), (NULL), ('')
)
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT customer_code) AS distinct_nonnull_values,
    COUNT(*) FILTER (
        WHERE customer_code IS NULL
           OR BTRIM(customer_code) = ''
    ) AS missing_key_rows
FROM sample;
~~~

Kết quả là **5 dòng**, **2 giá trị khác `NULL`** (gồm `C100` và chuỗi rỗng), **3 dòng thiếu khóa** theo chính sách bài học. Nếu chuẩn hóa chuỗi rỗng thành `NULL` thì số giá trị mã hợp lệ duy nhất chỉ còn **1**.

Một cách tính có ngữ nghĩa rõ:

\[
\text{missing\_key\_pct}
=100\times
\frac{\text{số dòng đủ điều kiện nhưng thiếu khóa bắt buộc}}
{\text{số dòng đủ điều kiện cần có khóa}}.
\]

Mẫu số không mặc định là toàn bộ bảng. Chẳng hạn khách vãng lai có thể được phép chưa có mã CRM ở bước tạo giỏ hàng, nhưng đơn đã thanh toán bắt buộc phải có định danh khách hoặc một loại định danh thay thế đã phê duyệt.

### 2.3. Chiến lược xử lý khóa thiếu

1. **Quarantine/hold:** nếu khóa là điều kiện bắt buộc cho ghi sổ, join hoặc tính tiền.
2. **Dùng định danh tạm có namespace:** khi business flow cho phép thực thể tạm. Phải gắn `provisional=true`, nguồn cấp, hạn sử dụng và cách hòa giải; ID tạm không được giả làm ID đã xác minh.
3. **Yêu cầu bổ sung từ nguồn:** nếu nguồn có thẩm quyền đã biết khóa nhưng payload bỏ sót.
4. **Ánh xạ theo bằng chứng độc lập:** chỉ khi có một `identity_id` đáng tin từ registry/identity service; không suy đoán “hai người có cùng tên thì là một”.
5. **Theo dõi trạng thái chưa xác minh:** `MISSING_KEY` khác với `NO_ACTIVE_ASSIGNMENT` (có khóa nhưng chưa tìm thấy ánh xạ).

**Không dùng số thứ tự dòng, thời gian ingest hoặc hash của tên/email như bằng chứng nhận dạng thực thể.** Chúng có thể hữu ích để theo dõi một record kỹ thuật nhưng không chứng minh bản ghi thuộc cùng một người; email/điện thoại có thể thay đổi, được tái sử dụng và chứa thông tin nhạy cảm.

## 3. Khóa tái sử dụng: một mã có thể hợp lệ mang hai chủ sở hữu khác thời điểm

Giả sử `(source=CRM, tenant=A, external_key=C300)` có lịch sử:

| Identity | `valid_from` UTC | `valid_to` UTC | Ý nghĩa |
| --- | --- | --- | --- |
| P3 | 01/11/2026 | 05/12/2026 | C300 thuộc P3 trong khoảng này. |
| — | 05/12/2026 | 08/12/2026 | Mã không được cấp cho ai. |
| P4 | 08/12/2026 | chưa kết thúc | C300 được cấp lại cho P4. |

Dùng khoảng **nửa mở** \([valid\_from, valid\_to)\): có hiệu lực ở đầu khoảng, không còn hiệu lực tại đúng mốc kết thúc.

\[
\operatorname{active}(k,t)
\iff k.valid\_from\leq t
\land(k.valid\_to=\mathrm{NULL}\ \lor\ t<k.valid\_to).
\]

Điều kiện này tránh trường hợp hai khoảng tiếp giáp cùng chứa thời điểm chuyển giao. **Mã được tái sử dụng không tự động là lỗi** nếu contract cho phép và có lịch sử không chồng lấn. Nhưng những giao dịch quá khứ phải tiếp tục liên kết với identity cũ.

### 3.1. Ba quy tắc tối thiểu cho registry

- **Không chồng lấn:** cùng `(source, tenant, external_key)` không được có hai assignment có khoảng hiệu lực giao nhau.
- **Có thẩm quyền và thời gian:** một assignment phải có `identity_id` ổn định và `valid_from`/`valid_to` rõ ràng, hoặc trạng thái chưa xác nhận.
- **Không tái sử dụng trước khi hết hạn cách ly mã:** nếu nghiệp vụ yêu cầu một *cooldown/embargo period*, phải đo thêm khoảng giữa lần giải phóng và lần cấp lại.

Lưu ý: một mã từng cấp cho nhiều identity **không chứng minh lỗi**. Chỉ khi chúng **chồng lấn**, thiếu bằng chứng chuyển quyền, hoặc sự kiện ở thời điểm đó ánh xạ sai thì mới có vấn đề.

### 3.2. Rủi ro nếu chỉ join bằng mã

Một sự kiện mang `C300` ngày **03/12** phải gắn với **P3**. Một sự kiện khác mang `C300` ngày **09/12** phải gắn với **P4**. Nếu join cả hai với bảng hiện hành mà không có điều kiện ngày hiệu lực, cả hai đều bị nối tới P4: lịch sử P3 sẽ mất hoặc báo cáo doanh thu P4 bị tăng sai.

**Chọn sự kiện theo thời gian nghiệp vụ có hiệu lực, không phải thời gian nhận.** Một sự kiện ngày 03/12 đến pipeline vào 10/12 vẫn thuộc khoảng lịch sử của P3, không phải P4. Nếu thời gian nguồn không đáng tin, phải đánh dấu `UNKNOWN_EVIDENCE` và xác minh lại.

## 4. Khóa thay đổi: cùng thực thể có thể có nhiều mã qua thời gian

Khác tái sử dụng mã, **thay khóa** là một identity tiếp tục tồn tại nhưng dùng alias nghiệp vụ mới:

| Identity | Khóa | Khoảng hiệu lực |
| --- | --- | --- |
| P5 | `C400` | 01/11 đến trước 04/12 |
| P5 | `C401` | Từ 04/12 trở đi |

Một kho dữ liệu cần bảo toàn cả ba thông tin:

1. **`identity_id=P5`**: nhận diện cùng một khách trên trục thời gian.
2. **`external_key`**: mã do hệ thống nguồn công bố tại giai đoạn tương ứng.
3. **Khoảng hiệu lực**: biết lúc nào mỗi mã hợp lệ và nguồn nào chịu trách nhiệm thay đổi.

Không chỉ chạy:

~~~sql
-- Phản ví dụ: đổi mã trực tiếp trong toàn bộ fact lịch sử
-- mà không có bảng mapping và audit sẽ làm mất ngữ cảnh lịch sử.
UPDATE some_order_fact
SET external_customer_code = 'C401'
WHERE external_customer_code = 'C400';
~~~

Bài thực hành không chạy câu `UPDATE` trên vì bảng đó không tồn tại; đây là **phản ví dụ thiết kế**. Việc thay toàn bộ lịch sử có thể xóa dấu vết mã cũ trên hóa đơn, phá liên kết với chứng từ gốc hoặc khiến replay cho kết quả khác trước.

### 4.1. SCD Type 2 và identity bridge

Một hệ thống thường tách:

- **Identity registry/bridge:** quan hệ `(source, tenant, external_key, valid_from, valid_to) → identity_id`.
- **Dimension hiện hành:** thông tin mới nhất của identity.
- **Dimension lịch sử/SCD Type 2:** các phiên bản thuộc tính, mỗi phiên bản có `customer_sk` riêng.
- **Fact:** giữ mã sự kiện gốc và, khi đã xác minh, liên kết đến `identity_id` cùng khóa phiên bản dimension đúng thời điểm.

Đừng đồng nhất `customer_sk` của một phiên bản dimension với ID ổn định. SCD2 có thể sinh nhiều surrogate row key cho **cùng P5**. Để báo cáo xuyên thời gian, cần cách nhóm về định danh thực thể được quản trị và bảo toàn giao dịch quá khứ theo logic nghiệp vụ.

### 4.2. Những sai lầm phổ biến khi thay mã

- Gộp hai identity vì cùng có một mã tại hai thời điểm khác nhau mà không xét thời gian.
- Tách P5 thành hai người vì C400 và C401 khác nhau.
- Thấy C400 đã hết hiệu lực rồi xóa mọi fact mang C400 trong lịch sử.
- Dùng số điện thoại/email làm identity vĩnh viễn.
- Tự đổi mã cũ sang mã mới trong raw mà không lưu original key và version mapping.
- Không kiểm tra tham chiếu ở bảng downstream nên sinh orphan sau đổi mã.

## 5. Thực hành PostgreSQL: mô phỏng ba loại vấn đề

Các câu SQL dưới đây chạy **theo thứ tự trong một session PostgreSQL**, dùng bảng tạm để người học thực hành mà không ghi vào hệ thống thật. Tất cả mốc thời gian dùng UTC, dữ liệu hoàn toàn giả định.

### 5.1. Tạo lịch sử phân bổ khóa

~~~sql
CREATE TEMP TABLE key_assignments (
    assignment_id bigint PRIMARY KEY,
    source_system text NOT NULL,
    tenant_id     text NOT NULL,
    external_key  text NOT NULL,
    identity_id   text NOT NULL,
    valid_from    timestamptz NOT NULL,
    valid_to      timestamptz,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO key_assignments
    (assignment_id, source_system, tenant_id,
     external_key, identity_id, valid_from, valid_to)
VALUES
    (1, 'CRM', 'A', 'C100', 'P1',
     '2026-11-01 00:00+00', NULL),
    (2, 'CRM', 'B', 'C100', 'P8',
     '2026-11-01 00:00+00', NULL),
    (3, 'CRM', 'A', 'C200', 'P2',
     '2026-11-01 00:00+00', NULL),
    (4, 'CRM', 'A', 'C300', 'P3',
     '2026-11-01 00:00+00', '2026-12-05 00:00+00'),
    (5, 'CRM', 'A', 'C300', 'P4',
     '2026-12-08 00:00+00', NULL),
    (6, 'CRM', 'A', 'C400', 'P5',
     '2026-11-01 00:00+00', '2026-12-04 00:00+00'),
    (7, 'CRM', 'A', 'C401', 'P5',
     '2026-12-04 00:00+00', NULL),
    (8, 'CRM', 'A', 'C500', 'P6',
     '2026-11-01 00:00+00', NULL),
    (9, 'CRM', 'A', 'C500', 'P7',
     '2026-12-01 00:00+00', NULL);
~~~

Registry có **9 assignment**. Trong đó C300 được cấp tuần tự cho P3 rồi P4; C400/C401 là hai alias nối tiếp của P5; C100 được dùng độc lập ở tenant A/B. **Hai assignment C500 (P6/P7) cố ý chồng lấn** để kiểm tra chất lượng registry. Đây là dữ liệu **lỗi minh họa**; hệ thống sản xuất cần ngăn việc cấp trùng này.

### 5.2. Tạo 16 lần nhận sự kiện nguồn

Một sự kiện có `event_id` ổn định qua các lần retry. `person_ref` trong mẫu là định danh ổn định **do hệ thống identity có thẩm quyền cung cấp** để kiểm chứng ánh xạ (không suy ra từ tên/điện thoại). Có một sự kiện thiếu `person_ref` để minh họa trạng thái chưa xác minh.

~~~sql
CREATE TEMP TABLE raw_customer_events (
    ingest_row_id bigint PRIMARY KEY,
    source_system text NOT NULL,
    tenant_id     text NOT NULL,
    event_id      text,
    external_key  text,
    person_ref    text,
    observed_at   timestamptz NOT NULL,
    ingested_at   timestamptz NOT NULL
);

INSERT INTO raw_customer_events
    (ingest_row_id, source_system, tenant_id, event_id,
     external_key, person_ref, observed_at, ingested_at)
VALUES
    (1,  'CRM','A','E001','C100','P1',
     '2026-12-02 08:00+00','2026-12-02 08:02+00'),
    (2,  'CRM','B','E002','C100','P8',
     '2026-12-02 08:05+00','2026-12-02 08:06+00'),
    (3,  'CRM','A','E003',NULL,'P10',
     '2026-12-02 08:10+00','2026-12-02 08:11+00'),
    (4,  'CRM','A','E004','   ','P11',
     '2026-12-02 08:12+00','2026-12-02 08:13+00'),
    (5,  'CRM','A','E005','C300','P3',
     '2026-12-03 09:00+00','2026-12-10 09:05+00'),
    (6,  'CRM','A','E006','C300','P4',
     '2026-12-09 09:00+00','2026-12-09 09:02+00'),
    (7,  'CRM','A','E007','C400','P5',
     '2026-12-03 10:00+00','2026-12-03 10:02+00'),
    (8,  'CRM','A','E008','C401','P5',
     '2026-12-05 10:00+00','2026-12-05 10:02+00'),
    (9,  'CRM','A','E009','C400','P5',
     '2026-12-06 10:00+00','2026-12-06 10:02+00'),
    (10, 'CRM','A','E010','C500','P6',
     '2026-12-03 10:00+00','2026-12-03 10:02+00'),
    (11, 'CRM','A','E011','C999','P12',
     '2026-12-09 10:00+00','2026-12-09 10:02+00'),
    (12, 'CRM','A','E012','C200','P2',
     '2026-12-09 10:30+00','2026-12-09 10:31+00'),
    (13, 'CRM','A','E012','C200','P2',
     '2026-12-09 10:30+00','2026-12-09 10:33+00'),
    (14, 'CRM','A','E013','C300','P3',
     '2026-12-09 11:00+00','2026-12-09 11:02+00'),
    (15, 'CRM','A','E014','C200',NULL,
     '2026-12-10 10:00+00','2026-12-10 10:02+00'),
    (16, 'CRM','A','E015','C100','P9',
     '2026-12-10 10:30+00','2026-12-10 10:32+00');
~~~

Những ca cần chú ý:

- **E001 và E002:** cùng `C100` nhưng khác tenant A/B, ánh xạ tới P1/P8 là hợp lệ.
- **E003–E004:** thiếu business key (`NULL` hoặc chỉ khoảng trắng).
- **E005:** sự kiện lịch sử ngày 03/12 tới rất muộn vào 10/12; phải nối C300 về **P3**, không về P4 hiện hành.
- **E006:** C300 ngày 09/12 nối về P4 theo lịch sử cấp lại.
- **E007 và E008:** P5 chuyển C400 → C401 hợp lệ.
- **E009:** còn dùng C400 sau khi khóa đó đã hết hiệu lực.
- **E010:** C500 đang được gán đồng thời cho P6 và P7, không chọn một dòng bằng may rủi.
- **E011:** C999 không có assignment hiện hành trong registry.
- **E012:** cùng `event_id` đến hai lần; payload nghiệp vụ giống nhau, lần thứ hai là retry.
- **E013:** còn gửi C300/P3 ngày 09/12, nhưng C300 lúc đó thuộc P4.
- **E014:** có C200 nhưng không có `person_ref` nên không kiểm chứng được identity đầu vào.
- **E015:** C100/A đang thuộc P1 nhưng sự kiện lại tham chiếu P9.

### 5.3. Kiểm tra trùng sự kiện mà không gộp nhầm khách hàng

~~~sql
CREATE TEMP VIEW normalized_intake AS
SELECT
    r.*,
    NULLIF(BTRIM(event_id), '') AS event_key,
    NULLIF(UPPER(BTRIM(external_key)), '') AS key_norm,
    ROW_NUMBER() OVER (
        PARTITION BY
            source_system, tenant_id, NULLIF(BTRIM(event_id), '')
        ORDER BY ingested_at, ingest_row_id
    ) AS occurrence_no
FROM raw_customer_events r;

-- Trong bộ mẫu, event_id đều có mặt. Với event_id rỗng ở
-- dữ liệu thực: không được gộp tất cả NULL thành một sự kiện.
CREATE TEMP VIEW canonical_events AS
SELECT *
FROM normalized_intake
WHERE event_key IS NULL OR occurrence_no = 1;

SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE event_key IS NOT NULL AND occurrence_no > 1
    ) AS duplicate_retry_rows,
    COUNT(*) FILTER (WHERE event_key IS NULL) AS missing_event_id_rows
FROM normalized_intake;
~~~

Kết quả: **16 dòng vật lý**, **1 lần nhận trùng** (E012 dòng 13), **0 lần nhận thiếu event ID**; còn **15 sự kiện canonical**. `event_id` là khóa sự kiện trong `(source_system, tenant_id)`, không phải khóa khách hàng; nhiều sự kiện của cùng C300 theo thời gian không phải là retry của nhau.

Chỉ loại retry một cách an toàn khi **payload nghiệp vụ của các lần nhận cùng event ID thực sự giống nhau**. Kiểm tra:

~~~sql
SELECT
    source_system, tenant_id, event_key,
    COUNT(*) AS received_copies,
    COUNT(DISTINCT ROW(
        key_norm, person_ref, observed_at
    )) AS distinct_business_payloads
FROM normalized_intake
WHERE event_key IS NOT NULL
GROUP BY source_system, tenant_id, event_key
HAVING COUNT(*) > 1;
~~~

E012 có `received_copies=2`, `distinct_business_payloads=1`. Nếu cùng một event ID có **payload khác nhau**, phải ghi `EVENT_ID_PAYLOAD_CONFLICT` và giữ bằng chứng; không lặng lẽ chọn bản có `ingested_at` sớm nhất rồi bỏ phần còn lại. Ở ví dụ, canonical chọn lần nhận đầu để minh họa retry an toàn.

## 6. Phát hiện việc cấp lại khóa không an toàn

### 6.1. Kiểm tra khoảng hiệu lực bị chồng lấn

Với hai assignment A và B cùng `(source, tenant, key)`, khoảng nửa mở giao nhau khi:

\[
A.from < B.to \quad \text{và}\quad B.from < A.to,
\]

với `valid_to=NULL` được hiểu là chưa có giới hạn kết thúc.

~~~sql
SELECT
    a.source_system,
    a.tenant_id,
    a.external_key,
    a.assignment_id AS first_assignment_id,
    a.identity_id AS first_identity,
    b.assignment_id AS second_assignment_id,
    b.identity_id AS second_identity
FROM key_assignments a
JOIN key_assignments b
  ON a.assignment_id < b.assignment_id
 AND a.source_system = b.source_system
 AND a.tenant_id = b.tenant_id
 AND a.external_key = b.external_key
 AND a.valid_from < COALESCE(
        b.valid_to, 'infinity'::timestamptz
     )
 AND b.valid_from < COALESCE(
        a.valid_to, 'infinity'::timestamptz
     )
ORDER BY a.external_key, a.assignment_id;
~~~

Kết quả: **1 cặp xung đột** giữa assignment **8 và 9**, cùng mã `CRM/A/C500` thuộc P6/P7 đồng thời. Ngược lại, `C300` được gán cho P3/P4 ở **hai khoảng không giao nhau**, vì vậy không bị cờ overlap.

Một truy vấn chỉ đếm `COUNT(DISTINCT identity_id)>1` trên cùng khóa sẽ báo cả **C300 lẫn C500**; nó **không phân biệt được tái sử dụng hợp lệ theo thời gian với cấp khóa đồng thời**.

Nếu registry dùng PostgreSQL hỗ trợ GiST exclusion constraint, có thể ngăn chồng lấn ở tầng dữ liệu:

~~~sql
-- Minh họa thiết kế migration, KHÔNG chạy trên registry mẫu
-- đang cố ý chứa C500 xung đột (lệnh sẽ thất bại).
-- Extension btree_gist có thể yêu cầu quyền tạo extension.
-- CREATE EXTENSION IF NOT EXISTS btree_gist;
--
-- ALTER TABLE key_assignments
-- ADD CONSTRAINT one_identity_per_key_interval
-- EXCLUDE USING gist (
--   source_system WITH =,
--   tenant_id WITH =,
--   external_key WITH =,
--   tstzrange(valid_from, valid_to, '[)') WITH &&
-- );
~~~

Exclusion constraint ngăn cả hai assignment cùng một identity bị chồng khoảng ngoài ý muốn. Trong sản xuất, còn cần xử lý transaction đồng thời, quyền cấp mã, kiểm tra gap/cooldown nếu có và migration dữ liệu cũ trước khi bật constraint.

### 6.2. Không được coi mọi lần tái sử dụng là xung đột

~~~sql
SELECT
    source_system, tenant_id, external_key,
    COUNT(DISTINCT identity_id) AS historical_owners
FROM key_assignments
GROUP BY source_system, tenant_id, external_key
HAVING COUNT(DISTINCT identity_id) > 1
ORDER BY external_key;
~~~

Truy vấn này trả cả `C300` và `C500`; đó là danh sách **cần xem lịch sử**, không phải danh sách chứng minh cấp mã sai. Chỉ phép kiểm tra **giao khoảng hiệu lực** mới cho biết có chồng lấn hay không. Nếu chính sách cấm tái sử dụng **vĩnh viễn**, thì cả C300 cũng phải bị xem là vi phạm contract – nhưng đó là một **quy tắc nghiệp vụ khác**.

## 7. Đối chiếu từng sự kiện với registry đúng thời điểm

### 7.1. Ánh xạ theo event time, không theo ingest time

~~~sql
CREATE TEMP VIEW resolved_events AS
SELECT
    e.ingest_row_id,
    e.source_system,
    e.tenant_id,
    e.event_key,
    e.key_norm,
    e.person_ref,
    e.observed_at,
    e.ingested_at,
    m.active_assignments,
    m.registered_identity,
    CASE
        WHEN e.event_key IS NULL
            THEN 'MISSING_EVENT_ID'
        WHEN e.key_norm IS NULL
            THEN 'MISSING_KEY'
        WHEN m.active_assignments = 0
            THEN 'NO_ACTIVE_ASSIGNMENT'
        WHEN m.active_assignments > 1
            THEN 'AMBIGUOUS_ACTIVE_KEY'
        WHEN e.person_ref IS NULL
            THEN 'IDENTITY_UNVERIFIED'
        WHEN e.person_ref IS DISTINCT FROM m.registered_identity
            THEN 'IDENTITY_MISMATCH'
        ELSE 'VERIFIED_MATCH'
    END AS resolution_status
FROM canonical_events e
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS active_assignments,
        MIN(k.identity_id) AS registered_identity
    FROM key_assignments k
    WHERE k.source_system = e.source_system
      AND k.tenant_id = e.tenant_id
      AND k.external_key = e.key_norm
      AND e.observed_at >= k.valid_from
      AND (
          k.valid_to IS NULL OR e.observed_at < k.valid_to
      )
) m;
~~~

`MIN(identity_id)` chỉ được dùng làm **giá trị đại diện sau khi biết chỉ có đúng một assignment**. Khi `active_assignments>1`, kết quả bắt buộc là `AMBIGUOUS_ACTIVE_KEY`; không được dùng giá trị MIN để chọn người thắng.

Trong hệ thống có event hiệu lực hồi tố, version tách riêng với `observed_at`, hoặc xử lý theo thời gian commit, cần dùng mốc/sequence **được contract xác định làm thời gian hiệu lực của khóa**. Mốc `observed_at` trong ví dụ được giả định đáng tin và chính là thời gian nghiệp vụ.

### 7.2. Đọc kết quả phân loại

~~~sql
SELECT
    ingest_row_id,
    event_key,
    tenant_id,
    key_norm,
    person_ref,
    registered_identity,
    active_assignments,
    resolution_status
FROM resolved_events
ORDER BY ingest_row_id;

SELECT resolution_status, COUNT(*) AS events
FROM resolved_events
GROUP BY resolution_status
ORDER BY resolution_status;
~~~

Kết quả kỳ vọng:

| Trạng thái | Số sự kiện canonical | Các dòng tiêu biểu |
| --- | ---: | --- |
| `VERIFIED_MATCH` | **7** | E001, E002, E005, E006, E007, E008, E012 |
| `MISSING_KEY` | **2** | E003, E004 |
| `NO_ACTIVE_ASSIGNMENT` | **2** | E009, E011 |
| `AMBIGUOUS_ACTIVE_KEY` | **1** | E010 |
| `IDENTITY_MISMATCH` | **2** | E013, E015 |
| `IDENTITY_UNVERIFIED` | **1** | E014 |
| **Tổng canonical** | **15** | Một E012 retry đã được loại khỏi tập canonical. |

Điều quan trọng:

- E005 nhận muộn ngày **10/12** nhưng `observed_at` là **03/12**, nên ánh xạ đúng về **P3**.
- E006 cùng khóa C300 nhưng `observed_at` ngày **09/12**, ánh xạ về **P4**.
- E007 và E008 có **hai mã C400/C401** nhưng đều về **P5**.
- E009 dùng C400 sau khi hết hiệu lực; không đổi tùy tiện thành C401 nếu chưa có bằng chứng phép chuyển đổi trong source contract.
- E010 có hai assignment hiện hành; phải điều tra registry trước khi tiếp tục.
- E014 không có `person_ref`; registry có thể xác định một identity ứng với C200 nhưng **chưa kiểm chứng được sự đồng nhất với identity mà sự kiện định nói tới**.
- E013, E015 là các trường hợp **bằng chứng về định danh mâu thuẫn** trong mô hình nguồn có thẩm quyền.

Không phải mọi trạng thái chưa đạt đều là “trùng khóa”. `MISSING_KEY` thuộc completeness, `NO_ACTIVE_ASSIGNMENT` có thể do lỗi tham chiếu hoặc trễ đồng bộ, `IDENTITY_MISMATCH` là vấn đề nhất quán/chính xác về identity, còn `AMBIGUOUS_ACTIVE_KEY` là vi phạm uniqueness của registry.

## 8. Các chỉ số cần báo cáo cùng nhau

~~~sql
WITH s AS (
    SELECT
        COUNT(*) AS checked_canonical_events,
        COUNT(*) FILTER (
            WHERE active_assignments = 1
        ) AS uniquely_mapped_events,
        COUNT(*) FILTER (
            WHERE resolution_status = 'VERIFIED_MATCH'
        ) AS verified_matches,
        COUNT(*) FILTER (
            WHERE resolution_status = 'IDENTITY_MISMATCH'
        ) AS identity_mismatches,
        COUNT(*) FILTER (
            WHERE resolution_status = 'MISSING_KEY'
        ) AS missing_key_events,
        COUNT(*) FILTER (
            WHERE resolution_status = 'AMBIGUOUS_ACTIVE_KEY'
        ) AS ambiguous_events
    FROM resolved_events
)
SELECT
    *,
    verified_matches + identity_mismatches AS comparable_events,
    ROUND(
        100.0 * uniquely_mapped_events
              / NULLIF(checked_canonical_events, 0), 2
    ) AS unique_mapping_coverage_pct,
    ROUND(
        100.0 * verified_matches
              / NULLIF(verified_matches + identity_mismatches, 0), 2
    ) AS verified_identity_match_pct,
    ROUND(
        100.0 * verified_matches
              / NULLIF(checked_canonical_events, 0), 2
    ) AS confirmed_match_over_canonical_pct
FROM s;
~~~

Kết quả đối với mẫu:

| Metric | Giá trị | Diễn giải |
| --- | ---: | --- |
| `raw_received_rows` | **16** | Gồm cả sự kiện retry. |
| `canonical_events` | **15** | Sau loại một bản sao E012 cùng payload. |
| `duplicate_retry_rows` | **1** | 1/16 = **6,25%** lần nhận bị trùng. |
| `missing_key_events` | **2** | 2/15 ≈ **13,33%** canonical events thiếu business key. |
| `uniquely_mapped_events` | **10** | Có đúng một assignment hiệu lực (kể cả một sự kiện thiếu person_ref và hai mismatches). |
| `unique_mapping_coverage_pct` | **66,67%** | 10/15 được ánh xạ tới **một** assignment. Chưa chứng minh identity của event khớp. |
| `comparable_events` | **9** | Có đủ person_ref và một assignment để so đúng/sai. |
| `verified_matches` | **7** | Khớp với registry đúng thời điểm. |
| `identity_mismatches` | **2** | Có căn cứ xác định định danh event không khớp registry. |
| `verified_identity_match_pct` | **77,78%** | 7/9 **trên tập so sánh được**. |
| `confirmed_match_over_canonical_pct` | **46,67%** | 7/15 đã xác minh khớp, không được gọi là tỷ lệ chính xác toàn bộ. |
| `ambiguous_events` | **1** | E010 thuộc nhóm registry đang chồng lấn. |

**Không cộng số lượt lỗi từ nhiều quy tắc thành số dòng lỗi.** Một sự kiện có thể vừa không có key vừa đến muộn; một registry có thể vừa bị overlap vừa có nhiều bản ghi orphan. Hãy ghi số sự kiện canonical bị ảnh hưởng, số nhóm khóa xung đột và số assignment chồng lấn **riêng biệt**.

Một số tỷ lệ có mẫu số bằng 0 phải biểu diễn `NULL` hoặc `NO_DATA`, kèm kiểm tra xem dữ liệu lẽ ra có tồn tại hay không. Khi gộp nhiều tenant/nguồn, cộng **tử số và mẫu số của các phạm vi không chồng lấn** rồi mới chia; không lấy trung bình phần trăm các tenant khác quy mô.

## 9. Giữ lịch sử fact khi khóa nghiệp vụ thay đổi

Ví dụ P5 đổi từ C400 sang C401. Hai giao dịch nằm ở hai ngày khác nhau có thể cần cùng xuất hiện dưới identity P5 trong báo cáo trọn đời khách hàng, đồng thời vẫn giữ mã xuất hiện trên chứng từ gốc.

~~~sql
WITH order_facts(
    fact_id, source_system, tenant_id, external_key,
    occurred_at, amount_vnd
) AS (
    VALUES
      (101, 'CRM'::text, 'A'::text, 'C400'::text,
       TIMESTAMPTZ '2026-12-03 12:00+00', 10000::numeric),
      (102, 'CRM', 'A', 'C401',
       TIMESTAMPTZ '2026-12-05 12:00+00', 20000::numeric)
),
resolved_facts AS (
    SELECT
        f.fact_id,
        f.external_key AS original_customer_key,
        f.amount_vnd,
        k.identity_id
    FROM order_facts f
    JOIN key_assignments k
      ON k.source_system = f.source_system
     AND k.tenant_id = f.tenant_id
     AND k.external_key = f.external_key
     AND f.occurred_at >= k.valid_from
     AND (k.valid_to IS NULL OR f.occurred_at < k.valid_to)
)
SELECT
    identity_id,
    COUNT(*) AS transactions,
    SUM(amount_vnd) AS amount_vnd
FROM resolved_facts
GROUP BY identity_id;
~~~

Kết quả: **P5 có 2 giao dịch, tổng 30.000 VND**. Nếu nhóm trực tiếp theo `external_key`, hai giao dịch bị chia thành C400 và C401. Nếu JOIN fact với mapping **không giới hạn thời gian** ở nhóm tái sử dụng C300 hoặc xung đột C500, fact có thể **bị nhân dòng hoặc gắn nhầm identity**.

Trong sản xuất cần đối chiếu thêm: tất cả fact đủ điều kiện phải tìm được **đúng một** mapping; fact nào tìm thấy 0 hoặc nhiều mapping phải được báo riêng. `INNER JOIN` đơn thuần có thể che mất fact không ghép được.

### 9.1. Bảo toàn tính tham chiếu và lineage

Khi thay mã, các hệ thống downstream có thể vẫn gửi khóa cũ. Nên:

- Giữ `original_external_key` và `source_system/tenant` ở vùng raw/audit.
- Lưu mapping có `valid_from/valid_to`, phiên bản, lý do đổi và người/nguồn xác nhận.
- Dùng `identity_id` cho liên kết thực thể sau khi xác minh; dùng `customer_sk` đúng phiên bản khi cần chiều lịch sử.
- Thông báo chuyển đổi khóa cho producer/consumer theo data contract và quy định cửa sổ tương thích.
- Chạy kiểm tra anti-join để tìm fact không tìm thấy assignment hợp lệ tại thời điểm event.
- Đối soát số dòng/số khóa/tổng tiền trước và sau mapping; không để JOIN 1:N tạo báo cáo tăng doanh thu.

## 10. Kiểm tra phía Java 17+ theo thời gian hiệu lực

SQL thích hợp cho profiling và kiểm tra overlap tập lớn. Java hữu ích khi validate event ở ingest hoặc khi service cần quyết định tức thời. Ví dụ dùng **Java 17+**, thư viện chuẩn; giả định danh sách assignment lấy từ snapshot registry được phê duyệt.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class TemporalIdentityResolver {
    enum Status {
        VERIFIED_MATCH,
        MISSING_EVENT_ID,
        MISSING_KEY,
        NO_ACTIVE_ASSIGNMENT,
        AMBIGUOUS_ACTIVE_KEY,
        IDENTITY_UNVERIFIED,
        IDENTITY_MISMATCH,
        UNKNOWN_EVIDENCE
    }

    record Assignment(
        String source, String tenant, String key,
        String identity, Instant validFrom, Instant validTo
    ) {}

    record Event(
        String eventId, String source, String tenant,
        String externalKey, String personRef, Instant observedAt
    ) {}

    record Decision(Status status, String resolvedIdentity) {}

    static String normalizeKey(String raw) {
        if (raw == null || raw.isBlank()) return null;
        return raw.strip().toUpperCase(Locale.ROOT);
    }

    static Decision resolve(Event event, List<Assignment> registry) {
        if (event == null || registry == null
                || event.source() == null || event.tenant() == null
                || event.observedAt() == null) {
            return new Decision(Status.UNKNOWN_EVIDENCE, null);
        }
        if (event.eventId() == null || event.eventId().isBlank()) {
            return new Decision(Status.MISSING_EVENT_ID, null);
        }

        String key = normalizeKey(event.externalKey());
        if (key == null) {
            return new Decision(Status.MISSING_KEY, null);
        }

        List<Assignment> active = new ArrayList<>();
        for (Assignment a : registry) {
            if (!Objects.equals(event.source(), a.source())
                    || !Objects.equals(event.tenant(), a.tenant())
                    || !Objects.equals(key, a.key())) {
                continue;
            }
            if (a.validFrom() == null) {
                return new Decision(Status.UNKNOWN_EVIDENCE, null);
            }
            if (!event.observedAt().isBefore(a.validFrom())
                    && (a.validTo() == null
                        || event.observedAt().isBefore(a.validTo()))) {
                active.add(a);
            }
        }

        if (active.isEmpty()) {
            return new Decision(Status.NO_ACTIVE_ASSIGNMENT, null);
        }
        if (active.size() > 1) {
            return new Decision(Status.AMBIGUOUS_ACTIVE_KEY, null);
        }
        String identity = active.get(0).identity();
        if (identity == null || identity.isBlank()) {
            return new Decision(Status.UNKNOWN_EVIDENCE, null);
        }
        if (event.personRef() == null || event.personRef().isBlank()) {
            return new Decision(Status.IDENTITY_UNVERIFIED, identity);
        }
        if (!identity.equals(event.personRef())) {
            return new Decision(Status.IDENTITY_MISMATCH, identity);
        }
        return new Decision(Status.VERIFIED_MATCH, identity);
    }

    public static void main(String[] args) {
        Instant nov = Instant.parse("2026-11-01T00:00:00Z");
        Instant endOld = Instant.parse("2026-12-05T00:00:00Z");
        Instant startNew = Instant.parse("2026-12-08T00:00:00Z");

        List<Assignment> registry = List.of(
            new Assignment("CRM", "A", "C300", "P3",
                nov, endOld),
            new Assignment("CRM", "A", "C300", "P4",
                startNew, null)
        );

        Event historical = new Event(
            "E005", "CRM", "A", "C300", "P3",
            Instant.parse("2026-12-03T09:00:00Z")
        );
        Event afterReuse = new Event(
            "E006", "CRM", "A", "C300", "P4",
            Instant.parse("2026-12-09T09:00:00Z")
        );
        Event wrongPerson = new Event(
            "E013", "CRM", "A", "C300", "P3",
            Instant.parse("2026-12-09T11:00:00Z")
        );

        System.out.println(resolve(historical, registry));
        // VERIFIED_MATCH / P3
        System.out.println(resolve(afterReuse, registry));
        // VERIFIED_MATCH / P4
        System.out.println(resolve(wrongPerson, registry));
        // IDENTITY_MISMATCH / P4
    }
}
~~~

Ví dụ Java minh họa **phân giải một event đã có đầy đủ metadata**, chưa quản lý retry, sự kiện thiếu manifest, hiệu lực theo múi giờ nguồn, logic transaction đồng thời hoặc cache registry hết hạn. Trong sản phẩm, cần kiểm tra `registry_snapshot_id`, `rule_version`, tính hoàn chỉnh của danh sách assignment và **bảo đảm lookup không chọn một mapping tùy tiện nếu có hơn một kết quả**.

Nếu không có `person_ref` có thẩm quyền, không nên tự biến một kết quả ánh xạ duy nhất thành “đã chứng minh event thuộc đúng người”. Có thể sử dụng identity do mapping đề xuất cho xử lý tạm có giới hạn quyền, nhưng giữ `IDENTITY_UNVERIFIED` cho tới khi bằng chứng đủ.

## 11. Quality gate: chặn sai định danh trước khi công bố

Một chính sách minh họa cho dữ liệu khách hàng dùng trong thanh toán:

| Quy tắc | Severity | Quyết định |
| --- | --- | --- |
| `MISSING_EVENT_ID` hoặc duplicate event ID có payload mâu thuẫn | **BLOCK** | Không được khử trùng mù hoặc tạo sự kiện nghiệp vụ mới. |
| `MISSING_KEY` khi khách bắt buộc có mã | **BLOCK** | Cách ly, yêu cầu nguồn sửa hoặc cung cấp identity có thẩm quyền. |
| `AMBIGUOUS_ACTIVE_KEY` / registry intervals chồng lấn | **BLOCK** | Không gắn nhầm danh tính; khoanh vùng khóa bị xung đột. |
| `IDENTITY_MISMATCH` | **BLOCK** | Đối soát hệ thống định danh và sự kiện nguồn. |
| `NO_ACTIVE_ASSIGNMENT` | **HOLD** trước SLA, **BLOCK** sau SLA | Có thể do mapping chưa đồng bộ hoặc mã cũ; cần điều tra. |
| `IDENTITY_UNVERIFIED` | **HOLD** nếu consumer cần chứng thực, **BLOCK** sau hạn | Không gán `VERIFIED_MATCH` khi thiếu chứng cứ. |
| Retry cùng event/payload | WARN hoặc metric vận hành | Cho phép dedupe idempotent, vẫn theo dõi tần suất retry. |
| Sự kiện đến muộn nhưng ánh xạ lịch sử đúng | WARN/đánh giá SLA riêng | Không gắn với identity hiện hành chỉ vì đến muộn. |

Với bộ mẫu, có **registry overlap C500** và những sự kiện `MISSING_KEY`, `AMBIGUOUS_ACTIVE_KEY`, `IDENTITY_MISMATCH`; do đó một gate yêu cầu định danh được xác minh cho **mọi** bản ghi trước khi công bố nguyên batch sẽ **BLOCK**. Dù **7/15 canonical events** đã khớp, chúng không đủ để tuyên bố cả tập sẵn sàng dùng cho báo cáo tài chính.

Gate theo dòng có thể quarantine các event không đạt, nhưng **partial publish** chỉ phù hợp khi consumer chấp nhận thiếu dữ liệu, có manifest, số dòng accepted/quarantined, identity coverage, phiên bản registry và kế hoạch replay rõ ràng.

### 11.1. Các trạng thái cần lưu

| Trường kết quả | Ý nghĩa |
| --- | --- |
| `event_id`, `ingest_row_id` | Phân biệt sự kiện nghiệp vụ với lần nhận kỹ thuật. |
| `source_system`, `tenant_id`, `external_key_raw`, `normalized_key` | Namespace và dấu vết chuẩn hóa. |
| `identity_id`, `assignment_id` | Kết quả gắn thực thể sau khi đã xác minh, nếu có. |
| `observed_at`, `ingested_at`, `registry_snapshot_id` | Thời gian nghiệp vụ, thời gian nhận và phiên bản mapping. |
| `resolution_status`, `rule_code`, `severity` | Phân loại kết luận và lý do. |
| `policy_version`, `evaluation_run_id`, `as_of` | Tái lập quyết định và kiểm toán. |
| `recheck_due_at`, `quarantine_ref` | Lịch tái kiểm chứng và bằng chứng lỗi. |

Thông tin định danh khách hàng có thể nhạy cảm: không đưa mã khách hoặc thông tin cá nhân vào nhãn time-series metric; chỉ dùng `source_system`, tenant, partition, trạng thái và mã luật, còn chi tiết nằm trong kho có phân quyền.

## 12. Giám sát và phát hiện bất thường về khóa

Dữ liệu có thể thay đổi cơ chế cấp mã sau một lần cập nhật ứng dụng. Vì vậy ngoài kiểm tra từng event còn cần profiling theo **nguồn, tenant, partition, phiên bản schema và thời gian**.

| Metric | Công thức/đơn vị | Dấu hiệu cần điều tra |
| --- | --- | --- |
| `missing_key_pct` | Dòng thiếu khóa / dòng bắt buộc có khóa | Producer bỏ trường ID hoặc thay placeholder. |
| `duplicate_retry_rows` | Các lần nhận dư cùng event ID/payload | Retry tăng mạnh, consumer mất idempotency. |
| `payload_conflict_count` | Số event ID có nhiều payload nghiệp vụ | Reuse event ID sai hoặc sự kiện bị sửa không có version. |
| `registry_overlap_pairs` | Số cặp assignment cùng namespace/key có giao khoảng | Bộ cấp mã phát trùng hoặc cập nhật lịch sử không atomic. |
| `no_active_assignment_pct` | Canonical events không có mapping đúng thời gian / canonical events | Mapping trễ hoặc mã cũ không còn hợp lệ. |
| `identity_mismatch_pct` | Mismatch / event có đúng một mapping và person_ref | Dữ liệu nguồn sai định danh hoặc registry lỗi. |
| `key_reuse_count` | Số mã được phân cho nhiều identity theo thời gian | Đánh giá chính sách reuse/cooldown; **không mặc nhiên là lỗi**. |
| `key_change_count` | Identity có nhiều alias khác nhau qua thời gian | Theo dõi thay đổi mã và orphan downstream. |
| `mapping_resolution_latency` | Thời gian từ khi phát hiện chưa có mapping đến lúc giải quyết | Giám sát SLA và sức khỏe đồng bộ registry. |
| `verified_match_coverage_pct` | VERIFIED_MATCH / canonical eligible events | Độ phủ đã chứng minh liên kết thực thể. |

**Phát hiện bất thường không phải kết luận lỗi.** Ví dụ một đợt chuyển hệ thống có thể hợp lệ khiến nhiều identity đổi mã; chỉ khi xuất hiện mapping giao nhau hoặc orphan không giải quyết được thì cần xác nhận lỗi theo hợp đồng. Nếu tỷ lệ retry tăng đột ngột, vẫn phải kiểm tra xem event ID/payload có thực sự trùng trước khi xóa.

Không lấy trung bình các phần trăm của nhóm có quy mô khác nhau; muốn có tỷ lệ toàn hệ thống, cộng đúng tử số/mẫu số trên các phạm vi không chồng lấn rồi chia.

### 12.1. Điều tra và phục hồi an toàn

1. **Khoanh vùng:** xác định event, source, tenant, namespace, time, identity và các bảng/downstream bị ảnh hưởng.
2. **Giữ bằng chứng:** raw event, event ID, payload, timestamp, assignment history, registry snapshot, rule version và kết quả trước sửa.
3. **Phân biệt nguyên nhân:** producer thiếu mã, retry, mã tái sử dụng đúng chính sách, overlap cấp mã sai, mapping đổi mã chưa đến, out-of-order hoặc source identity sai.
4. **Sửa tại hệ thống có thẩm quyền:** sửa registry hoặc producer, không cập nhật identity theo tên trùng hoặc chọn MIN/MAX để qua gate.
5. **Bảo toàn lịch sử:** sửa phiên bản mapping với hiệu lực rõ và audit trail; kiểm tra fact cũ không bị chuyển sang identity mới chỉ vì external key được tái sử dụng.
6. **Replay idempotent:** dùng event ID và source version; không cho sự kiện cũ ghi đè mapping mới; xử lý retry có payload giống nhau.
7. **Đối soát lại:** số event trước/sau, số accepted/quarantined, khóa tham chiếu, registry overlap, tổng số bản ghi và tổng tiền báo cáo downstream.
8. **Ra quyết định mới:** tái chạy quality gate trên snapshot mới, ghi liên kết với evaluation trước; nếu công bố lại, thực hiện thay phiên bản dữ liệu có kiểm soát.

Không âm thầm viết lại lịch sử rồi ghi đè trạng thái cũ của quality gate. Kết quả quá khứ cần có thể tái lập theo chính registry snapshot đã dùng ở thời điểm đó.

## 13. Bài tập thực hành

Sử dụng `key_assignments`, `raw_customer_events`, `normalized_intake`, `canonical_events` và `resolved_events` của bài:

1. **Phân loại khóa:** phân biệt event ID, business key, identity ID và surrogate key. Vì sao cùng C100 ở tenant A và B không phải lỗi trùng?
2. **Missing key:** tính số dòng `NULL`/rỗng. Tại sao `COUNT(DISTINCT external_key)` không đủ đo số dòng thiếu?
3. **Retry:** chứng minh E012 có hai lần nhận nhưng chỉ một sự kiện canonical. Sửa payload của lần nhận thứ hai và giải thích vì sao không còn đủ điều kiện dedupe im lặng.
4. **Tái sử dụng theo thời gian:** xác nhận C300/P3 tại 03/12 và C300/P4 tại 09/12 đều hợp lệ; giải thích vì sao E013 ngày 09/12 lại sai.
5. **Late event:** E005 chỉ nhận ngày 10/12. Nếu JOIN với mapping hiện hành thay vì lịch sử theo `observed_at`, nó sẽ bị gắn nhầm cho ai?
6. **Khóa thay đổi:** truy vấn hai giao dịch của P5 qua C400/C401. Nếu gộp theo external key, số dòng báo cáo thay đổi ra sao?
7. **Overlap:** chạy truy vấn kiểm tra hai khoảng hiệu lực chồng nhau; giải thích vì sao C500 lỗi còn C300 không lỗi. Nếu contract cấm reuse vĩnh viễn, kết luận với C300 thay đổi thế nào?
8. **Metrics:** tính số canonical events, `verified_match_pct`, mapping coverage và số sự kiện không xác minh được. Phân biệt `7/9` với `7/15`.
9. **Java:** chạy `TemporalIdentityResolver`; thêm một sự kiện C300 trong khoảng 06/12 khi mã chưa được cấp và một sự kiện thiếu key.
10. **Quality gate:** thiết kế cách xử lý E003, E009, E010 và E014 theo điều kiện deadline; mô tả quarantine, bổ sung bằng chứng và tái kiểm tra.
11. **Chống gộp nhầm:** một nhà cung cấp đề nghị dùng email đã hash làm identity ổn định. Nêu các vấn đề khi email thay đổi/tái sử dụng và yêu cầu kiểm soát dữ liệu cá nhân.
12. **Production hardening:** đề xuất constraint, test concurrent assignment, SLA ánh xạ và cách đo orphan fact sau một lần chuyển mã hàng loạt.

### Đáp án kiểm tra nhanh

Bộ mẫu có **16 lần nhận**, **15 sự kiện canonical**, **1 retry dư**. Trong các sự kiện canonical: **7 VERIFIED_MATCH**, **2 MISSING_KEY**, **2 NO_ACTIVE_ASSIGNMENT**, **1 AMBIGUOUS_ACTIVE_KEY**, **2 IDENTITY_MISMATCH** và **1 IDENTITY_UNVERIFIED**. Tỷ lệ mapping một-một là **10/15 = 66,67%**; tỷ lệ khớp trên tập so sánh được là **7/9 = 77,78%**, còn phần đã xác minh khớp trên toàn tập là **7/15 = 46,67%**. Registry có **1 cặp khoảng chồng lấn** ở C500. C300 có **hai chủ sở hữu tại những khoảng khác nhau**, C400/C401 là **hai mã của cùng P5**, và C100 ở hai tenant không xung đột namespace.

## Ghi nhớ

**Tính duy nhất phụ thuộc vào grain, namespace và thời gian hiệu lực.** Khóa thiếu không được coi là định danh đã biết; retry cùng event ID khác với hai thực thể; mã nghiệp vụ có thể được tái sử dụng theo thời gian mà vẫn hợp lệ nếu không chồng lấn; và một thực thể có thể thay khóa mà không trở thành thực thể mới. Hãy quản lý lịch sử ánh xạ **`(source, tenant, key, valid_from, valid_to) → identity_id`**, đối chiếu theo thời gian nghiệp vụ, giữ bằng chứng và phân biệt **VERIFIED / UNKNOWN / CONFLICT**. Kết hợp SQL, Java, profiling, quality gate, quarantine và replay idempotent để ngăn gộp nhầm/tách nhầm định danh trước khi dữ liệu được công bố.
