# Đo mức đầy đủ ở cấp trường và cấp bản ghi

**Chương:** Tính đầy đủ  
**Module:** `DATA_QUALITY`

Một bảng có 100% giá trị `order_id` khác rỗng **không có nghĩa** hệ thống đã nhận đủ mọi đơn hàng. Ngược lại, đủ 1.000/1.000 sự kiện nguồn dự kiến cũng **không có nghĩa** các sự kiện đều chứa đủ trường bắt buộc để phục vụ nghiệp vụ. Khi đánh giá **completeness — tính đầy đủ của dữ liệu**, chúng ta phải phân biệt điều gì được kỳ vọng hiện diện, kỳ vọng ở **mức trường**, **mức hàng dữ liệu** hay **mức tập bản ghi**, và kỳ vọng đó lấy từ nguồn nào.

Trong module `DATA_QUALITY`, mục đích không chỉ kiểm tra định dạng mà là đánh giá dữ liệu có **đủ để sử dụng cho một quyết định cụ thể** hay không. Bài này sử dụng tình huống luồng sự kiện đơn hàng, thực hành data profiling với SQL/Java và thiết kế cách giám sát, xử lý thiếu dữ liệu trong pipeline.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **đầy đủ ở cấp trường**, **đầy đủ thuộc tính trên từng bản ghi** và **đầy đủ số bản ghi so với kỳ vọng nguồn**.
2. Xác định điều kiện một trường **bắt buộc**, **không áp dụng**, **thiếu ngữ cảnh** và cách tính tử số/mẫu số phù hợp.
3. Tính các chỉ số field completeness, row completeness và record coverage mà không nhầm lẫn giữa số dòng vật lý với số đối tượng nghiệp vụ.
4. Dùng SQL để profiling trường thiếu và **anti-join** giữa danh sách bản ghi dự kiến với bản ghi đã nhận; dùng Java để kiểm tra đầy đủ ở mức một sự kiện.
5. Nhận diện các bẫy về `NULL`, chuỗi rỗng, khóa trùng, dữ liệu đến muộn, ảnh chụp theo thời điểm chốt và việc cách ly bản ghi.
6. Đưa kết quả vào hệ thống quy tắc, chỉ số, cảnh báo và quy trình nạp bù có thể kiểm toán.

## 1. Ba câu hỏi khác nhau về tính đầy đủ

| Cấp độ | Câu hỏi chính | Ví dụ | Căn cứ cần có |
| --- | --- | --- | --- |
| **Trường (field / attribute completeness)** | Trong những bản ghi **bắt buộc có trường X**, bao nhiêu bản ghi thực sự có giá trị X? | Tỷ lệ đơn của khách đã đăng ký có `customer_id`. | Quy tắc nghiệp vụ về trường bắt buộc và điều kiện áp dụng. |
| **Một bản ghi (row completeness)** | Mỗi bản ghi có đủ **toàn bộ các trường bắt buộc đối với chính nó** không? | Một đơn có đủ `order_id`, `currency` và mã khách nếu là khách đăng ký. | Tập trường bắt buộc, các nhánh điều kiện và cách xử lý thiếu ngữ cảnh. |
| **Tập bản ghi (record/population coverage)** | Hệ thống có nhận đủ **các bản ghi/sự kiện lẽ ra phải xuất hiện** không? | Nguồn công bố 1.000 sự kiện; đích nhận được bao nhiêu ID trong danh sách đó? | Manifest, danh sách ID/sequence hoặc cơ sở đối soát từ nguồn có thẩm quyền. |

Trong một số tài liệu, “record completeness” được dùng để nói về **bản ghi có đủ trường**, trong tài liệu khác lại là **không thiếu bản ghi trong quần thể**. Vì vậy, bài này luôn gọi rõ **row completeness (đủ thuộc tính trong một dòng)** và **record coverage (đủ các bản ghi dự kiến)**, tránh để cùng một tên chỉ số mang hai nghĩa khác nhau.

### Ví dụ đơn giản: 100% đủ giá trị nhưng vẫn thiếu dữ liệu

Giả sử nguồn có danh sách 100 đơn hàng cần chuyển sang hệ thống phân tích. Hệ thống đích nhận **90 đơn** và cả 90 đều có `order_id` khác rỗng.

- **Độ đầy đủ trường `order_id` trên dữ liệu đã nhận:** 90/90 = **100%**.
- **Độ bao phủ bản ghi so với danh sách nguồn:** 90/100 = **90%**, nếu đúng 90 khóa ở đích thuộc danh sách 100 khóa dự kiến.

Không có sự mâu thuẫn: hai phép đo dùng **mẫu số khác nhau**, phục vụ **câu hỏi khác nhau**. Truy vấn `COUNT(*)` trên bảng đích không phát hiện được 10 đơn **không bao giờ đến** nếu không có thông tin kỳ vọng từ nguồn.

## 2. Định nghĩa “đủ” trước khi đo

### 2.1. “Có giá trị” không nhất thiết là “đủ để sử dụng”

Phân tích thiếu dữ liệu có thể cần nhận diện nhiều dạng:

| Giá trị | Vấn đề tiềm ẩn | Hướng đánh giá |
| --- | --- | --- |
| `NULL` | Không có giá trị. | Thường là thiếu nếu trường bắt buộc. |
| Chuỗi rỗng `''` hoặc toàn khoảng trắng | Trông có cột nhưng không mang nội dung. | Có thể coi là thiếu cho trường văn bản theo hợp đồng. |
| `'UNKNOWN'`, `'N/A'`, `'-'` | Mã sentinel do nguồn quy ước. | Chỉ tính là thiếu khi hợp đồng xác nhận đó là giá trị biểu thị không biết/không áp dụng; không tự gộp mọi chuỗi như vậy. |
| Số `0`, ngày `1970-01-01` | Có thể là giá trị hợp lệ hoặc placeholder. | Không tự coi là thiếu nếu nghiệp vụ chưa xác nhận. |
| Chuỗi mã khách `'C-117'` | Trường có giá trị nhưng có thể không khớp khách hàng thật. | **Completeness đạt** về hiện diện, nhưng cần rule **validity/accuracy** khác. |
| Không có bản ghi | Không có trường nào để kiểm tra. | Cần **record coverage** và thông tin từ nguồn dự kiến. |

**Không đánh đồng đầy đủ với đúng.** Một email khác rỗng nhưng sai định dạng là vấn đề **hợp lệ**; mã khách có định dạng đúng nhưng trỏ đến người khác là vấn đề **chính xác/nhất quán**; sự kiện đủ trường nhưng đến quá hạn là vấn đề **kịp thời**. Các chiều **duy nhất** và **đầy đủ** cũng tương tác: một sự kiện được gửi lặp không làm nguồn gửi đủ nhiều sự kiện logic hơn.

### 2.2. Tính bắt buộc phụ thuộc ngữ cảnh

Giả sử hợp đồng quy định:

- `customer_type = 'REGISTERED'`: `customer_id` **bắt buộc**.
- `customer_type = 'GUEST'`: `customer_id` **không bắt buộc**; thiếu giá trị không phải vi phạm quy tắc này.
- `customer_type` bị thiếu hoặc ngoài hai giá trị: **chưa rõ ngữ cảnh** để quyết định `customer_id` có bắt buộc không; cần rule kiểm tra ngữ cảnh riêng.

| Sự kiện | `customer_type` | `customer_id` | Kết quả kiểm tra đầy đủ `customer_id` |
| --- | --- | --- | --- |
| E01 | `REGISTERED` | `C-17` | **PASS** |
| E02 | `REGISTERED` | `NULL` | **FAIL** |
| E03 | `GUEST` | `NULL` | **NOT_APPLICABLE** |
| E04 | `NULL` | `NULL` | **UNKNOWN_CONTEXT**, không phải PASS hoặc N/A |

Số lượng **NOT_APPLICABLE**, **UNKNOWN_CONTEXT** và bản ghi **EXEMPTED** (miễn trừ có phê duyệt, nếu hệ thống áp dụng) nên được báo riêng. Không nên tính bản ghi được miễn trừ là bản ghi đã có giá trị thật.

### 2.3. Chốt thời gian, grain và khóa nghiệp vụ

Với một bảng sự kiện nhận thô, một dòng có thể là **một lần tiếp nhận vật lý**, trong khi các lần retry chứa cùng `event_id` có thể đại diện cho **một sự kiện logic**. Nếu muốn đo tỷ lệ khách hàng có mã trên **sự kiện logic**, trước tiên cần kiểm tra tính ổn định của ID, loại xung đột payload và xử lý bản gửi lặp theo hợp đồng. Nếu muốn đo số lần truyền lỗi, lại có thể sử dụng grain **lần tiếp nhận**.

Cùng một chỉ số phải nêu:

- **Đối tượng:** đơn hàng, dòng sản phẩm, phiên bản hay sự kiện logic?
- **Khóa:** ví dụ `(tenant_id, source_system, event_id)`; có được tái sử dụng giữa các nguồn không?
- **Cửa sổ:** theo `event_at` hay `ingested_at`, múi giờ nào, ranh giới bao gồm/không bao gồm?
- **As-of:** quan sát đến thời điểm nào? Sự kiện đến muộn sau chốt có được đo lại không?
- **Quy tắc bắt buộc:** mỗi trường bắt buộc ở những loại bản ghi nào?
- **Lớp dữ liệu:** bảng raw, bảng canonical đã khử lặp hay bảng phục vụ người dùng?

Nếu không định nghĩa các yếu tố này, so sánh tỷ lệ giữa hai ngày hoặc hai nguồn dễ dẫn đến kết luận sai.

## 3. Chỉ số đầy đủ ở cấp trường

Gọi \(A_f\) là tập **đối tượng trong phạm vi mà trường \(f\) bắt buộc phải có**, và \(V_f\) là tập con của \(A_f\) có giá trị **hiện diện theo chuẩn đã chốt**:

\[
\operatorname{FieldCompleteness}(f)
=\frac{|V_f|}{|A_f|}\times100\%, \qquad |A_f|>0.
\]

**Mẫu số không phải luôn là tổng số dòng.** Với `customer_id`, nếu chỉ `REGISTERED` bắt buộc, mẫu số là số sự kiện `REGISTERED` hợp lệ về ngữ cảnh, không cộng thêm `GUEST` chỉ để tăng tỷ lệ.

Ví dụ trong tập **940 sự kiện logic dự kiến đã đến**, có:

- **840** sự kiện `REGISTERED` và **100** sự kiện `GUEST`.
- **28** sự kiện `REGISTERED` thiếu `customer_id`.
- **10** sự kiện thiếu `currency` (trường này bắt buộc cho cả hai loại sự kiện trong ví dụ).

Khi đó:

\[
\operatorname{FieldCompleteness}(\texttt{customer\_id})
=\frac{840-28}{840}\times100\%
\approx96{,}67\%.
\]

\[
\operatorname{FieldCompleteness}(\texttt{currency})
=\frac{940-10}{940}\times100\%
\approx98{,}94\%.
\]

Hai tỷ lệ này **không** cho biết có bao nhiêu bản ghi đồng thời đủ cả hai trường. Muốn đo điều đó phải xét **cùng từng dòng**.

### Những trường thường cần profiling riêng

| Nhóm trường | Ví dụ | Câu hỏi cần làm rõ |
| --- | --- | --- |
| Khóa nghiệp vụ | `tenant_id`, `source_system`, `event_id` | Thiếu một thành phần thì có xác định được sự kiện không? |
| Thuộc tính quan trọng | `customer_id`, `currency`, `amount` | Bắt buộc theo loại nghiệp vụ nào? `0` có hợp lệ không? |
| Thời gian | `event_at`, `ingested_at` | Thiếu timestamp có khiến không thể đo độ trễ/kỳ chốt không? |
| Tham chiếu | `payment_id`, `order_id` | Có loại sự kiện nào được phép thiếu không? |
| Dữ liệu tùy chọn | `note`, `campaign_code` | Thiếu trường có thật sự là lỗi hay chỉ là tỷ lệ sử dụng tính năng thấp? |

Với trường không có đối tượng nào bắt buộc trong kỳ (\(|A_f|=0\)), chỉ số là **không xác định/không áp dụng**, không tự công bố 100%.

## 4. Đầy đủ ở cấp một bản ghi: tất cả trường bắt buộc phải có

Đối với từng sự kiện \(i\), đặt \(R_i\) là tập các trường **bắt buộc theo ngữ cảnh của sự kiện đó**. Định nghĩa:

\[
\operatorname{RowComplete}(i)
=\begin{cases}
1 & \text{khi mọi } f\in R_i \text{ đều có giá trị},\\
0 & \text{khi có trường bắt buộc bị thiếu}.
\end{cases}
\]

Nếu chưa xác định được \(R_i\) vì `customer_type` bị lỗi, phải có trạng thái **UNKNOWN_CONTEXT** riêng thay vì ép kết quả về `PASS`. Khi đo tỷ lệ đầy đủ hàng trên nhóm xác định được ngữ cảnh:

\[
\operatorname{RowCompleteness}
=\frac{\text{số bản ghi đủ tất cả trường bắt buộc}}
{\text{số bản ghi đủ điều kiện và xác định được ngữ cảnh}}\times100\%.
\]

Đồng thời công bố số/ tỷ lệ **không đủ ngữ cảnh** trên toàn bộ bản ghi quan sát được.

### Vì sao không thể lấy trung bình hai tỷ lệ trường?

Giả sử 100 bản ghi có hai trường bắt buộc `A` và `B`, mỗi trường đều đầy đủ **90%**:

- Nếu **10 bản ghi thiếu A** cũng chính là **10 bản ghi thiếu B**, có **90/100 bản ghi** đầy đủ cả hai.
- Nếu **10 bản ghi thiếu A** và **10 bản ghi khác thiếu B**, chỉ có **80/100 bản ghi** đầy đủ cả hai.

Vậy **90% từng trường không đủ để kết luận 90% bản ghi đầy đủ**. Cần kiểm tra giao nhau của các tập lỗi theo khóa bản ghi. Việc tính trung bình tỷ lệ của các trường cũng có thể che lỗi ở một trường đặc biệt quan trọng.

### Tiếp tục ví dụ 940 sự kiện

Giả sử toàn bộ **10 trường hợp thiếu currency** đều thuộc nhóm `REGISTERED`, trong đó có **6 trường hợp** cũng nằm trong **28 sự kiện thiếu customer_id**. Ngoài ra, mọi trường bắt buộc khác của 940 sự kiện đều đủ:

- Sự kiện thiếu ít nhất một trong hai trường: \(28+10-6=32\).
- Sự kiện **đủ tất cả trường theo quy tắc điều kiện**: \(940-32=908\).
- **Row completeness**: \(908/940\approx96{,}60\%\).

Nếu báo cáo chỉ ghi “customer_id đạt 96,67% và currency đạt 98,94%” mà không tính mức bản ghi, người dùng không biết **bao nhiêu sự kiện thực sự dùng được ngay**.

## 5. Đầy đủ tập bản ghi: so sánh dự kiến và thực nhận

Để biết thiếu **bản ghi nào**, cần xác định quần thể kỳ vọng:

- \(E\): tập **khóa logic dự kiến phải nhận** do nguồn có thẩm quyền công bố.
- \(R\): tập **khóa logic đã quan sát ở đích** trước thời điểm chốt.
- \(E\cap R\): tập khóa dự kiến đã xuất hiện.
- \(E\setminus R\): tập khóa **thiếu ở đích**.
- \(R\setminus E\): tập khóa đã nhận nhưng **không nằm trong kỳ vọng theo cùng định nghĩa** (cần điều tra, không tự kết luận mọi khóa này là lỗi).

Khi tập \(E\) đã được xác nhận đầy đủ, duy nhất và ổn định trong phạm vi kỳ đo:

\[
\operatorname{RecordCoverage}
=\frac{|E\cap R|}{|E|}\times100\%,\qquad |E|>0.
\]

### Ví dụ: danh sách 1.000 sự kiện dự kiến

Nguồn `WEB` của tenant `A` công bố **1.000 ID sự kiện logic** phát sinh trong một ngày. Trước thời điểm chốt:

- Đích ghi nhận **970 khóa logic phân biệt** trong tập quan sát liên quan.
- Trong đó, **940 khóa** thuộc danh sách 1.000 ID dự kiến.
- **30 khóa** không thuộc danh sách kỳ vọng.
- Luồng raw có **50 lần tiếp nhận dư** do gửi lại một số khóa, vì vậy tổng số lần tiếp nhận vật lý tương ứng **1.020**.

Kết quả:

| Đại lượng | Giá trị | Diễn giải |
| --- | ---: | --- |
| `|E|` | **1.000** | Sự kiện logic nguồn cam kết. |
| `|E∩R|` | **940** | Sự kiện logic kỳ vọng đã có ở đích. |
| `|E\R|` | **60** | Sự kiện nguồn kỳ vọng nhưng đích chưa có. |
| `|R\E|` | **30** | Sự kiện đích có nhưng không thuộc danh sách kỳ vọng. |
| `|R|` | **970** | Khóa logic phân biệt đã quan sát. |
| Lần tiếp nhận vật lý | **1.020** | Bao gồm 50 dòng nhận lại, **không** phải 1.020 sự kiện logic. |

\[
\operatorname{RecordCoverage} = \frac{940}{1\,000}\times100\% = \boxed{94\%}.
\]

Nếu lấy \(1.020/1.000=102\%\) hoặc \(970/1.000=97\%\) rồi gọi đó là completeness, kết luận sẽ sai: **dòng gửi lại** và **khóa ngoài kỳ vọng** không thể bù cho 60 sự kiện dự kiến bị thiếu.

### 5.1. Khi nào 30 khóa “ngoài kỳ vọng” chưa phải lỗi?

Có thể do event time và ingestion time khác nhau, nguồn chưa công bố manifest mới, thay đổi phạm vi tenant/nguồn, giao dịch thử nghiệm, hoặc mã sự kiện không ổn định. Nên đo riêng `unexpected_count` và điều tra hợp đồng nguồn, thay vì xóa ngay.

**Điều kiện tiên quyết:** danh sách nguồn được coi là đáng tin cậy và được chốt vào đúng thời điểm. Nếu nguồn chỉ công bố **tổng số 1.000**, không cung cấp ID, bạn có thể phát hiện chênh lệch tổng lượng nhưng **không biết chính xác 60 ID nào bị thiếu**, cũng không thể loại trừ trường hợp có cả bản ghi thiếu và bản ghi thừa bù trừ nhau.

### 5.2. Đến muộn và as-of

Một sự kiện được phát lúc **23:58 ngày 01/11** nhưng chỉ nạp lúc **00:03 ngày 02/11** vẫn thuộc kỳ theo **event_at ngày 01/11**, nếu đã có trước thời điểm chốt. Với mục tiêu chốt lúc 06:00 ngày 02/11, sự kiện đến sau 06:00 **chưa được tính có mặt tại as-of đó**, dù sau này backfill thành công.

Khi nạp bù, có thể báo:

- **Coverage tại as-of gốc:** 94%.
- **Coverage đã phục hồi tại as-of mới:** ví dụ 98% sau khi nhận thêm 40 ID kỳ vọng.
- **Timeliness của kỳ gốc:** số sự kiện đến quá hạn vẫn phải được giữ như lịch sử vi phạm; nạp bù không biến sự kiện đến muộn thành đúng hạn.

Đây là lý do completeness và timeliness **liên quan nhưng không thay thế nhau**.

## 6. SQL: đo đầy đủ tập bản ghi bằng đối soát khóa

Giả sử PostgreSQL có hai nguồn:

~~~text
expected_event_manifest(
    tenant_id TEXT,
    source_system TEXT,
    event_id TEXT,
    event_at TIMESTAMPTZ,
    published_at TIMESTAMPTZ
)

raw_event_ingest(
    ingest_id BIGINT,
    tenant_id TEXT,
    source_system TEXT,
    event_id TEXT,
    customer_type TEXT,
    customer_id TEXT,
    currency TEXT,
    event_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
)
~~~

**Giả định:** theo hợp đồng, khóa sự kiện logic là `(tenant_id, source_system, event_id)` và không bị tái sử dụng trong những kỳ cần đối soát. `expected_event_manifest` bao gồm danh sách sự kiện nguồn cam kết, đã đủ thông tin đến `as_of`; nếu manifest thay đổi, cần lưu phiên bản. Phạm vi là các sự kiện nguồn `tenant=A`, `source=WEB` phát sinh ngày 01/11/2026 theo UTC+07. Chỉ tính lần tiếp nhận đích có `ingested_at` không muộn hơn 06:00 ngày 02/11/2026.

### 6.1. Đếm số dự kiến, có mặt và thiếu

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-01 00:00:00+07' AS window_start,
        TIMESTAMPTZ '2026-11-02 00:00:00+07' AS window_end,
        TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of
),
expected AS (
    -- Khóa hợp lệ; số khóa thiếu trong manifest phải kiểm tra riêng.
    SELECT DISTINCT m.tenant_id, m.source_system, m.event_id
    FROM expected_event_manifest AS m
    CROSS JOIN params AS p
    WHERE m.tenant_id = 'A'
      AND m.source_system = 'WEB'
      AND m.event_at >= p.window_start
      AND m.event_at < p.window_end
      AND m.published_at <= p.as_of
      AND m.event_id IS NOT NULL AND BTRIM(m.event_id) <> ''
),
received AS (
    SELECT DISTINCT r.tenant_id, r.source_system, r.event_id
    FROM raw_event_ingest AS r
    CROSS JOIN params AS p
    WHERE r.tenant_id = 'A'
      AND r.source_system = 'WEB'
      AND r.ingested_at <= p.as_of
      AND r.event_id IS NOT NULL AND BTRIM(r.event_id) <> ''
),
coverage AS (
    SELECT
        e.tenant_id, e.source_system, e.event_id,
        CASE WHEN r.event_id IS NOT NULL THEN 1 ELSE 0 END AS arrived
    FROM expected AS e
    LEFT JOIN received AS r
      ON r.tenant_id = e.tenant_id
     AND r.source_system = e.source_system
     AND r.event_id = e.event_id
)
SELECT
    COUNT(*) AS expected_events,
    COALESCE(SUM(arrived), 0) AS received_expected_events,
    COUNT(*) - COALESCE(SUM(arrived), 0) AS missing_expected_events,
    ROUND(
        100.0 * SUM(arrived) / NULLIF(COUNT(*), 0), 2
    ) AS record_coverage_pct
FROM coverage;
~~~

**Vì sao truy vấn dùng `DISTINCT`?** Để đếm **ID sự kiện logic** thay vì số lần nguồn công bố hoặc đích nhận lại. Tuy nhiên, `DISTINCT` không tự sửa lỗi dữ liệu: cần một kiểm tra riêng phát hiện **manifest trùng khóa, ID rỗng, sự kiện có cùng ID nhưng payload mâu thuẫn** và lưu bằng chứng. Những dòng sai không được âm thầm biến mất khỏi báo cáo chất lượng.

**Vì sao không lọc `raw_event_ingest.event_at` trong CTE received?** Khi đối soát một sự kiện **đã có trong tập kỳ vọng theo ID**, ta cần tìm ID đó trong mọi lần tiếp nhận có trước `as_of`, kể cả khi timestamp bản ghi đích bị lệch. Lỗi timestamp được ghi bằng rule riêng. Điều này dựa trên giả định `event_id` là khóa ổn định trong không gian định danh; nếu ID được dùng lại theo ngày, phải bổ sung thành phần khóa được nguồn xác nhận.

Truy vấn trả về **NULL** khi không có event dự kiến; không được tự biến `NULL` thành 100%. Một kỳ không có manifest có thể là nguồn chưa xuất bản dữ liệu hoặc lỗi hệ thống, không nhất thiết là “không có sự kiện nào cần nhận”.

### 6.2. Liệt kê các sự kiện thiếu để xử lý

Sử dụng lại **ba CTE `params`, `expected`, `received`** trong truy vấn trên, thay phần `coverage` và `SELECT` bằng:

~~~sql
SELECT e.tenant_id, e.source_system, e.event_id
FROM expected AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM received AS r
    WHERE r.tenant_id = e.tenant_id
      AND r.source_system = e.source_system
      AND r.event_id = e.event_id
)
ORDER BY e.event_id;
~~~

Đây là **anti-join** tìm \(E\setminus R\). Danh sách này giúp yêu cầu nguồn phát lại **đúng những sự kiện thiếu**, điều tra queue/dead-letter và đối soát kết quả sau nạp bù. Khi nguồn chỉ công bố tổng số mà không có ID, không thể viết anti-join chính xác theo bản ghi.

### 6.3. Đếm lần tiếp nhận dư và khóa thiếu ở vùng raw

Để không bị tỷ lệ coverage che khuất lỗi idempotency và khóa thiếu:

~~~sql
WITH scoped AS (
    SELECT r.*
    FROM raw_event_ingest AS r
    WHERE r.tenant_id = 'A'
      AND r.source_system = 'WEB'
      AND r.ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND r.ingested_at <  TIMESTAMPTZ '2026-11-02 06:00:00+07'
),
invalid_keys AS (
    SELECT COUNT(*) AS missing_event_id_rows
    FROM scoped
    WHERE event_id IS NULL OR BTRIM(event_id) = ''
),
repeated_keys AS (
    SELECT COALESCE(SUM(copies - 1), 0) AS extra_received_copies
    FROM (
        SELECT COUNT(*) AS copies
        FROM scoped
        WHERE event_id IS NOT NULL AND BTRIM(event_id) <> ''
        GROUP BY tenant_id, source_system, event_id
        HAVING COUNT(*) > 1
    ) AS groups_with_copies
)
SELECT i.missing_event_id_rows, d.extra_received_copies
FROM invalid_keys AS i
CROSS JOIN repeated_keys AS d;
~~~

Kết quả **khác bản chất** với tỷ lệ coverage:

- `missing_event_id_rows` là số lần tiếp nhận thiếu thành phần khóa cần thiết.
- `extra_received_copies` là số **dòng dư** khi giữ một lần cho mỗi khóa hợp lệ trong cửa sổ nhận đã chọn. Đây là ứng viên replay; cần so payload để phát hiện xung đột.
- Để tính 50 dòng dư trong **cả tập minh họa**, phải dùng đúng tập quan sát và cửa sổ tương ứng; **không so các tổng đếm từ hai phạm vi khác nhau** như thể có cùng mẫu số.

Với bảng raw cho nhiều tenant/nguồn, không gian định danh phải được đưa vào nhóm, không lấy `event_id` đơn lẻ nếu nguồn có thể cấp lại cùng mã.

## 7. SQL: đo đầy đủ trường và bản ghi trên sự kiện đã chuẩn hóa

Giả sử bước chuẩn hóa đã tạo bảng `canonical_event`, **một dòng cho mỗi khóa sự kiện logic hợp lệ** sau khi kiểm tra lặp/xung đột; bảng có:

~~~text
tenant_id TEXT
source_system TEXT
event_id TEXT
customer_type TEXT
customer_id TEXT
currency TEXT
available_at TIMESTAMPTZ
~~~

Để đo đúng **các sự kiện thuộc kỳ vọng và đã sẵn sàng tại `as_of`**, có thể dùng tập `expected` theo định nghĩa ở phần trước và nối với `canonical_event`:

~~~sql
WITH expected AS (
    SELECT DISTINCT m.tenant_id, m.source_system, m.event_id
    FROM expected_event_manifest AS m
    WHERE m.tenant_id = 'A'
      AND m.source_system = 'WEB'
      AND m.event_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND m.event_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND m.published_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
      AND m.event_id IS NOT NULL AND BTRIM(m.event_id) <> ''
),
scoped AS (
    SELECT c.*
    FROM canonical_event AS c
    INNER JOIN expected AS e
      ON e.tenant_id = c.tenant_id
     AND e.source_system = c.source_system
     AND e.event_id = c.event_id
    WHERE c.available_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
),
flags AS (
    SELECT
        customer_type,
        NULLIF(BTRIM(customer_id), '') IS NOT NULL AS has_customer_id,
        NULLIF(BTRIM(currency), '') IS NOT NULL AS has_currency
    FROM scoped
),
counts AS (
    SELECT
        COUNT(*) AS examined_events,
        COUNT(*) FILTER (
            WHERE customer_type = 'REGISTERED'
        ) AS registered_events,
        COUNT(*) FILTER (
            WHERE customer_type = 'GUEST'
        ) AS guest_events,
        COUNT(*) FILTER (
            WHERE customer_type IS NULL
               OR customer_type NOT IN ('REGISTERED', 'GUEST')
        ) AS unknown_context_events,
        COUNT(*) FILTER (
            WHERE customer_type = 'REGISTERED' AND has_customer_id
        ) AS registered_with_customer_id,
        COUNT(*) FILTER (WHERE has_currency) AS with_currency,
        COUNT(*) FILTER (
            WHERE customer_type IN ('REGISTERED', 'GUEST')
              AND has_currency
              AND (customer_type = 'GUEST' OR has_customer_id)
        ) AS complete_rows,
        COUNT(*) FILTER (
            WHERE customer_type IN ('REGISTERED', 'GUEST')
        ) AS known_context_rows
    FROM flags
)
SELECT
    examined_events,
    registered_events,
    guest_events,
    unknown_context_events,
    registered_with_customer_id,
    with_currency,
    complete_rows,
    ROUND(
        100.0 * registered_with_customer_id
        / NULLIF(registered_events, 0), 2
    ) AS customer_id_field_pct,
    ROUND(
        100.0 * with_currency / NULLIF(examined_events, 0), 2
    ) AS currency_field_pct,
    ROUND(
        100.0 * complete_rows / NULLIF(known_context_rows, 0), 2
    ) AS row_completeness_pct
FROM counts;
~~~

**Cách đọc:**

- `customer_id_field_pct` có mẫu số **registered_events**, không cộng `guest_events`.
- `currency_field_pct` dùng toàn bộ `examined_events` vì currency được giả định bắt buộc cho tất cả sự kiện này; nếu hợp đồng có loại sự kiện không dùng currency, phải sửa điều kiện áp dụng.
- `row_completeness_pct` là tỷ lệ sự kiện có **đủ cả currency và customer_id khi bắt buộc** trong nhóm đã biết loại khách; `unknown_context_events` phải được báo riêng, không âm thầm coi là PASS.
- `canonical_event` phải bảo đảm **một dòng cho mỗi khóa logic**. Nếu bước chuẩn hóa lọc bỏ bản ghi lỗi/quarantine, số `examined_events` có thể **thấp hơn** số sự kiện raw đã nhận. Cần báo số bản ghi cách ly và so cùng lớp dữ liệu khi đánh giá pipeline.
- Bài chỉ kiểm tra **hai trường minh họa**. Row completeness thực tế phải bao gồm **toàn bộ trường bắt buộc cho mục đích sử dụng**, kể cả `event_id`, `event_at` và các trường nghiệp vụ liên quan.

**Đối chiếu số học:** với tập minh họa ở phần trên và giả định mọi sự kiện đã vào `canonical_event`, có `registered_events=840`, `guest_events=100`, `registered_with_customer_id=812`, `with_currency=930` và `complete_rows=908`. Kết quả tương ứng là **96,67%**, **98,94%** và **96,60%**.

## 8. Java: đánh giá thiếu trường theo ngữ cảnh của một bản ghi

Ở tầng nhận dữ liệu, Java có thể ghi trạng thái từng trường và lý do bản ghi không đủ thông tin để downstream sử dụng. Ví dụ Java 17+:

~~~java
enum FieldState {
    PRESENT, MISSING, NOT_APPLICABLE, UNKNOWN_CONTEXT
}

record OrderEvent(
        String eventId,
        String customerType,
        String customerId,
        String currency) {}

record CompletenessCheck(
        FieldState customerIdState,
        FieldState currencyState,
        boolean contextKnown,
        boolean rowComplete) {}

final class CompletenessRules {
    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    static CompletenessCheck evaluate(OrderEvent event) {
        if (event == null) {
            return new CompletenessCheck(
                    FieldState.UNKNOWN_CONTEXT,
                    FieldState.UNKNOWN_CONTEXT,
                    false, false);
        }

        FieldState currencyState = present(event.currency())
                ? FieldState.PRESENT : FieldState.MISSING;

        boolean registered = "REGISTERED".equals(event.customerType());
        boolean guest = "GUEST".equals(event.customerType());
        boolean knownType = registered || guest;

        FieldState customerState;
        if (!knownType) {
            customerState = FieldState.UNKNOWN_CONTEXT;
        } else if (guest) {
            customerState = FieldState.NOT_APPLICABLE;
        } else {
            customerState = present(event.customerId())
                    ? FieldState.PRESENT : FieldState.MISSING;
        }

        // Giả định eventId và các trường khác được kiểm tra bởi rule riêng.
        boolean rowComplete = knownType
                && currencyState == FieldState.PRESENT
                && customerState != FieldState.MISSING;

        return new CompletenessCheck(
                customerState, currencyState, knownType, rowComplete);
    }
}
~~~

Hàm này cho biết **bản ghi có đủ hai trường minh họa theo loại khách hay không**. Nó chưa đo population coverage, chưa kiểm tra ID có đúng, chưa khử gửi lặp và chưa đối chiếu tính chính xác của currency. Một pipeline thực tế cần ghi `rule_id`, `version`, `run_id`, `source`, khóa tham chiếu, trạng thái và số liệu theo cửa sổ thời gian.

**Lưu ý về `eventId`:** vì đây là quy tắc minh họa cho `customer_id` và `currency`, hàm chưa kết luận `eventId` thiếu. Nếu dùng kết quả `rowComplete` như chứng nhận **toàn bộ bản ghi**, phải bổ sung vào `rowComplete` mọi trường thực sự bắt buộc (bao gồm event ID) hoặc đặt tên rõ là `selectedFieldsComplete`. Không dùng mã ví dụ này để cho phép bản ghi thiếu khóa đi vào bảng giao dịch.

### Các ca kiểm thử cần có

| Ca | Dữ liệu | Trạng thái mong đợi |
| --- | --- | --- |
| T1 | REGISTERED, ID có giá trị, currency có giá trị. | Hai trường có mặt; đủ trên các trường được minh họa. |
| T2 | REGISTERED, ID rỗng, currency có giá trị. | ID MISSING, rowComplete = false. |
| T3 | GUEST, ID rỗng, currency có giá trị. | ID NOT_APPLICABLE, rowComplete = true đối với hai trường này. |
| T4 | customer_type ngoài miền, currency có giá trị. | ID UNKNOWN_CONTEXT, rowComplete = false. |
| T5 | REGISTERED, ID có giá trị, currency trống. | Currency MISSING, rowComplete = false. |
| T6 | Sự kiện NULL. | UNKNOWN_CONTEXT, không đủ điều kiện xác nhận đầy đủ. |

SQL và Java phải thống nhất **cách nhận diện giá trị rỗng, điều kiện áp dụng, ngoại lệ và phạm vi**. Một chương trình coi `'   '` là “có giá trị” trong khi chương trình khác coi là thiếu sẽ tạo dashboard mâu thuẫn.

## 9. Tính đầy đủ trong pipeline và hành động khi phát hiện thiếu

Tính đầy đủ phải được giám sát trên **cả dòng đã đến lẫn dòng dự kiến chưa đến**. Các điểm kiểm soát có thể phân tách:

~~~mermaid
flowchart TD
    A[Manifest/danh sách sự kiện nguồn dự kiến] --> D[Đối soát E và R]
    B[Luồng sự kiện được tiếp nhận] --> C[Kiểm tra khóa, trường bắt buộc và retry]
    C --> D
    C --> E{Bản ghi có đủ trường bắt buộc?}
    E -->|Có| F[Chuẩn hóa và đưa vào tập canonical]
    E -->|Không| G[Ghi lỗi, cách ly hoặc xử lý bù]
    D --> H{Thiếu ID dự kiến?}
    H -->|Có| I[Đối chiếu nguồn/queue và yêu cầu nạp bù]
    H -->|Không| J[Theo dõi coverage và thời điểm chốt]
    G --> K[Khắc phục nguồn, kiểm tra lại]
    I --> K
    K --> C
    F --> L[Đo chỉ số theo nhóm, cảnh báo và báo cáo]
    J --> L
~~~

### 9.1. Khi thiếu một trường

1. Gắn mã lỗi cụ thể như `COM-CUSTOMER-ID-01`, ghi tên trường, phạm vi áp dụng, nguồn và tham chiếu bản ghi.
2. Xác định mức nghiêm trọng theo **mục đích sử dụng**. Ví dụ thiếu mã khách có thể chặn đối soát khách hàng, còn thiếu ghi chú tùy chọn có thể không cần xử lý.
3. Giữ dữ liệu gốc; **không tự thay bằng `UNKNOWN`, `0` hoặc chuỗi mặc định** nếu hợp đồng không cho phép.
4. Nếu trường bắt buộc cho nghiệp vụ trọng yếu, có thể **cách ly bản ghi hoặc chặn công bố tập ảnh hưởng**; nếu lỗi nhẹ, cảnh báo và xử lý bù có kiểm soát.
5. Sửa nguyên nhân ở nguồn/mapping, chạy lại kiểm tra và theo dõi tỷ lệ lỗi sau khắc phục.

### 9.2. Khi thiếu nguyên một bản ghi dự kiến

Không thể cách ly một bản ghi **chưa từng được nhận**. Hành động phù hợp là tạo danh sách khóa thiếu \(E\setminus R\), đối chiếu với log nguồn, message broker, dead-letter queue và lịch batch; sau đó yêu cầu **replay/backfill** các ID thiếu.

Nạp lại cần đảm bảo **idempotency**: cùng sự kiện không được tính hai lần hoặc tạo hai giao dịch nghiệp vụ. Sau phục hồi, đo lại coverage tại `as_of` mới, đồng thời giữ chỉ số đúng hạn của `as_of` cũ để biết mức trễ thực tế.

### 9.3. Những chỉ số nên có trên dashboard

| Chỉ số | Mẫu số | Điểm cần cảnh giác |
| --- | --- | --- |
| Field completeness theo cột và điều kiện áp dụng | Đối tượng phải có trường đó. | N/A hoặc unknown tăng đột ngột khiến tỷ lệ đẹp giả. |
| Row completeness | Bản ghi đã biết ngữ cảnh và có nghĩa vụ đáp ứng các trường. | Có thể bị nâng giả nếu hàng thiếu bị cách ly trước khi đo. |
| Record coverage | Danh sách ID/đối tượng nguồn dự kiến. | Manifest không đầy đủ hoặc chưa được chốt; khóa trùng. |
| Số bản ghi dự kiến còn thiếu | Số ID dự kiến nhưng chưa có trong tập nhận. | Thiếu tập nguồn đối chiếu hoặc thời gian chốt không khớp. |
| Tỷ lệ khóa thiếu và số bản ghi trùng | Lần tiếp nhận vật lý hoặc đối tượng logic theo rule. | Không thể gộp replay làm tăng completeness. |
| Dòng bị cách ly / chưa đủ ngữ cảnh | Tập raw đầu vào trong kỳ. | Tỷ lệ PASS downstream tăng vì dữ liệu lỗi bị loại. |
| Tỷ lệ sự kiện đến sau hạn và tồn đọng | Sự kiện logic đủ điều kiện. | Completeness có thể phục hồi nhưng timeliness không. |

Phân nhóm theo **tenant, hệ thống nguồn, event_type, phiên bản schema, giờ và điểm sử dụng**. Một tỷ lệ đầy đủ chung 99,5% có thể che khuất một đối tác chỉ đạt 70%; báo cáo cần hiển thị **cả số lượng và tỷ lệ** của từng nhóm.

### 9.4. Lưu metadata để so sánh và kiểm toán

Một lần đo nên lưu tối thiểu `run_id`, `rule_id`, `rule_version`, `dataset`, `layer`, `grain`, `key_definition`, `scope_filter`, `window_start`, `window_end`, `as_of`, `numerator`, `denominator`, `unknown_count`, `not_applicable_count`, `quarantine_count`, nguồn manifest và liên kết bằng chứng. Nếu thay đổi định nghĩa, không so hai phần trăm như thể cùng phép đo.

## 10. Những lỗi thường gặp khi đo completeness

| Lỗi thiết kế | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| `COUNT(*)` ở bảng đích rồi kết luận đủ bản ghi. | Không thấy những ID chưa bao giờ đến. | Đối soát tập nguồn kỳ vọng với tập đích. |
| Đếm mọi dòng raw là sự kiện logic. | Replay làm coverage vượt 100% hoặc che mất ID thiếu. | Dùng khóa nghiệp vụ và so payload/ID trước khi đếm. |
| Dùng tổng số bản ghi làm mẫu số của trường có điều kiện. | Khách vãng lai làm sai tỷ lệ `customer_id`. | Tính riêng số bản ghi thuộc đối tượng áp dụng. |
| Đếm chuỗi rỗng/space là đầy đủ. | Trường không dùng được vẫn được tính đạt. | Quy ước giá trị rỗng theo loại dữ liệu và hợp đồng. |
| Gọi mã sentinel bất kỳ là thiếu. | Có thể loại sai giá trị nghiệp vụ hợp lệ. | Xác nhận danh mục giá trị và ý nghĩa với chủ sở hữu nguồn. |
| Lấy trung bình tỷ lệ từng trường làm row completeness. | Không biết sự trùng nhau của các trường thiếu. | Kiểm tra toàn bộ điều kiện **trên từng bản ghi**. |
| Loại bản ghi lỗi timestamp trước khi đo rồi báo 100%. | Mẫu số bị thu nhỏ, lỗi ẩn khỏi báo cáo. | Đo lỗi timestamp tại tầng tiếp nhận và báo nhóm UNKNOWN. |
| Bỏ bản ghi quarantine khỏi mọi báo cáo. | Dữ liệu downstream trông tốt nhưng thực tế thiếu. | Ghi số quarantine, phân biệt input/accepted/served coverage. |
| Dùng kết quả cuối ngày để khẳng định dữ liệu có mặt đúng hạn. | Backfill che giấu tình trạng đến muộn. | Lưu as-of gốc và độ trễ theo timestamp thực. |
| Khẳng định thiếu chính xác N ID khi nguồn chỉ có tổng số. | Không biết tập thiếu/thừa bù trừ. | Dùng manifest ID hoặc báo rõ chỉ là chênh lệch số lượng. |
| So sánh các kỳ có tập nguồn khác nhau. | Chỉ số biến động do thay đổi scope, không phản ánh chất lượng. | Lưu và so cùng phạm vi/khóa/quy tắc/thời điểm chốt. |

## 11. Bài tập tình huống

Một nguồn gửi danh sách **1.500 sự kiện logic dự kiến** trong một ngày. Tại thời điểm chốt:

- Đích có **1.490 khóa logic phân biệt**, trong đó **1.455 khóa thuộc danh sách kỳ vọng** và **35 khóa không thuộc danh sách**.
- Tầng raw có thêm **45 lần tiếp nhận dư** do các khóa đã đến được gửi lại.
- Trong 1.455 sự kiện đúng kỳ vọng đã nhận, có **1.300 khách REGISTERED** và **155 khách GUEST**.
- **39** sự kiện REGISTERED thiếu `customer_id`.
- **25** sự kiện thiếu `currency`; trong đó **8** cũng nằm trong nhóm 39 sự kiện thiếu `customer_id`. Giả định tất cả 25 thuộc REGISTERED; mọi trường bắt buộc khác đều có và ngữ cảnh khách đã xác định.
- Sau thời điểm chốt, nguồn phát lại **30 ID kỳ vọng** trước đó chưa đến, không tạo ID mới ngoài kỳ vọng.

**Câu hỏi**

1. Tính **record coverage** tại thời điểm chốt, số ID kỳ vọng còn thiếu và số ID ngoài kỳ vọng; giải thích vì sao 45 lần nhận dư không giúp cải thiện coverage.
2. Tính **field completeness** của `customer_id` và `currency` với mẫu số phù hợp.
3. Tính **row completeness** trên hai trường minh họa theo quy tắc ngữ cảnh; không cộng số lỗi nếu hai nhóm giao nhau.
4. Khi đã nhận thêm 30 ID kỳ vọng, coverage mới là bao nhiêu? Có thể thay đổi kết quả lịch sử tại `as_of` cũ không?
5. Một nhóm vận hành đề nghị chỉ đo trên bảng đã loại bỏ mọi bản ghi thiếu currency. Vì sao cách đó làm kết quả đẹp giả?
6. Nếu manifest nguồn chưa được xác minh đầy đủ, nên báo kết luận completeness như thế nào?

### Gợi ý đáp án

1. Coverage gốc = \(1.455/1.500=\mathbf{97\%}\); còn **45 ID kỳ vọng thiếu**; **35 ID ngoài kỳ vọng**. Có **1.490 khóa logic phân biệt** ở đích nhưng chỉ 1.455 khớp kỳ vọng. **45 lần tiếp nhận dư** có thể là retry, không tạo ra ID kỳ vọng mới.
2. `customer_id` chỉ bắt buộc với 1.300 REGISTERED: \((1.300-39)/1.300=\mathbf{97\%}\). `currency` bắt buộc với toàn bộ 1.455: \((1.455-25)/1.455\approx\mathbf{98{,}28\%}\).
3. Số dòng thiếu ít nhất một trong hai trường là \(39+25-8=56\). Số dòng đủ cả hai theo ngữ cảnh là \(1.455-56=1.399\), nên row completeness \(1.399/1.455\approx\mathbf{96{,}15\%}\).
4. Đã có \(1.455+30=1.485\) ID kỳ vọng, coverage mới \(1.485/1.500=\mathbf{99\%}\), còn **15 ID thiếu**. Ghi kết quả theo **as-of mới** và bảo toàn chỉ số 97% ở as-of cũ; dữ liệu đến muộn không làm sự kiện đã trễ thành đúng hạn.
5. Việc loại 25 dòng thiếu currency trước khi đo sẽ bỏ **chính những bản ghi vi phạm** khỏi mẫu số, khiến tỷ lệ trên phần còn lại tăng giả tạo. Phải báo số dòng nhận, số lỗi, số cách ly và cùng định nghĩa kỳ đo.
6. Đặt trạng thái **PROVISIONAL/NEEDS_VALIDATION**, mô tả rõ nguồn kỳ vọng, mức xác nhận của manifest, phạm vi/as-of và các giới hạn. Chỉ công bố “đủ bản ghi” theo hợp đồng khi tập nguồn được xác nhận; nếu chỉ có tổng số, nên trình bày là **đối soát số lượng**, chưa phải coverage theo danh sách ID.

## Ghi nhớ

- **Field completeness** hỏi trường bắt buộc có giá trị không; **row completeness** hỏi một dòng có đủ **tất cả trường cần thiết** không; **record coverage** hỏi đã nhận đủ **những đối tượng/sự kiện dự kiến** chưa.
- Mọi tỷ lệ cần gắn với **đối tượng, điều kiện áp dụng, tử số, mẫu số, grain, khóa, kỳ đo và as-of**. Không có mẫu số thích hợp thì không thể kết luận đầy đủ.
- `NULL`, chuỗi rỗng, dữ liệu thiếu ngữ cảnh, sự kiện gửi lặp và bản ghi chưa bao giờ tới đích là **những tình huống khác nhau**.
- **Completeness không thay thế validity, accuracy, consistency, uniqueness hoặc timeliness**; có giá trị chưa chắc đúng, có mặt sau thời hạn chưa chắc dùng kịp.
- **SQL** hỗ trợ profiling và anti-join với manifest; **Java** hỗ trợ kiểm tra trường bắt buộc theo ngữ cảnh; pipeline cần bảo toàn dữ liệu lỗi, nạp bù idempotent, đối soát nguồn và giám sát theo nhóm.
- Trong `DATA_QUALITY`, chỉ số có giá trị khi giúp người dùng xác định **dữ liệu nào đủ cho mục đích sử dụng, thiếu ở đâu, ai xử lý và làm sao chứng minh đã phục hồi**.
