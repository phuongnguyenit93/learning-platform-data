# Xác định phạm vi, mức chi tiết và khóa nghiệp vụ của dữ liệu

**Chương:** Ngữ cảnh đánh giá  
**Module:** `DATA_QUALITY`

Trước khi hỏi “Dữ liệu có đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời không?”, phải trả lời ba câu hỏi nền tảng: **đang đánh giá những dữ liệu nào, mỗi dòng đại diện cho điều gì, và dựa vào đâu để nhận diện cùng một đối tượng nghiệp vụ?** Nếu trả lời sai, chỉ số chất lượng dù được tính đúng bằng SQL vẫn có thể dẫn đến kết luận sai.

Ví dụ, một đơn hàng có ba dòng sản phẩm không phải ba đơn hàng trùng. Một dòng sản phẩm được cập nhật hai lần cũng không nhất thiết là hai dòng trùng. Ngược lại, hệ thống tiếp nhận hai lần cùng một sự kiện thanh toán có thể làm tăng doanh thu nếu không có quy tắc nhận diện sự kiện lặp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa **phạm vi đánh giá** (*evaluation scope*) theo nguồn, đối tượng, thời gian, trạng thái, phiên bản và thời điểm chốt dữ liệu.
2. Chỉ rõ **mức chi tiết của dòng dữ liệu** (*grain*) và phân biệt dữ liệu sự kiện, lịch sử cập nhật với ảnh chụp trạng thái hiện tại.
3. Xác định **khóa nghiệp vụ** (*business key*), khóa ghép, khóa sự kiện và phân biệt chúng với khóa kỹ thuật.
4. Viết các phép kiểm tra SQL/Java dựa trên đúng phạm vi và khóa; phân tích tác động đến tính đầy đủ, duy nhất, nhất quán và các chiều chất lượng khác.
5. Đề xuất cách xử lý bản ghi thiếu khóa, gửi lặp hoặc xung đột phiên bản và giám sát chất lượng trong pipeline.

## 1. Vì sao phải xác định ngữ cảnh trước khi kiểm tra?

Giả sử hệ thống lưu dữ liệu mua hàng theo ba dạng:

| Tập dữ liệu | Mỗi dòng biểu diễn | Ví dụ khóa nhận diện | Ý nghĩa của hai dòng có cùng `order_id` |
| --- | --- | --- | --- |
| `orders` | Một đơn hàng | `(tenant_id, source_system, order_id)` | Có thể trùng **nếu** bảng chỉ lưu một trạng thái mỗi đơn. |
| `order_lines` | Một dòng sản phẩm trong đơn | `(tenant_id, source_system, order_id, line_id)` | Có thể hoàn toàn hợp lệ vì một đơn có nhiều sản phẩm. |
| `order_line_events` | Một sự kiện tạo/sửa dòng hàng | `(tenant_id, source_system, event_id)` | Có thể hợp lệ vì cùng dòng hàng thay đổi qua thời gian. |

Nếu kiểm tra `COUNT(*) - COUNT(DISTINCT order_id)` trên `order_lines`, người học sẽ báo lỗi trùng cho các sản phẩm khác nhau trong cùng đơn. Nếu làm phép kiểm tra đó trên bảng sự kiện, cả những lần cập nhật hợp lệ cũng bị xem là lỗi. Trước khi viết `GROUP BY`, hãy xác định **ý nghĩa nghiệp vụ của một dòng** và **quy tắc về số dòng được phép tồn tại cho cùng đối tượng**.

Một phép đo chất lượng nên được diễn giải như sau:

> Trong **phạm vi S**, ở **mức chi tiết G**, theo **khóa K** và tại **thời điểm chốt T**, có bao nhiêu đối tượng thỏa **quy tắc R**?

Thiếu một trong các thành phần này, kết quả có thể thiếu khả năng tái lập hoặc bị so sánh nhầm với các báo cáo khác.

## 2. Xác định phạm vi đánh giá: những gì được tính và những gì không?

**Phạm vi đánh giá** xác định tập đối tượng đủ điều kiện tham gia một phép đo. Phạm vi không chỉ là một mệnh đề `WHERE`: nó là một thỏa thuận giữa người quản lý dữ liệu, bên cung cấp dữ liệu và bên sử dụng kết quả.

| Câu hỏi cần chốt | Ví dụ cho hệ thống đơn hàng | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Mục đích dùng dữ liệu?** | Đối soát doanh thu, chăm sóc khách hàng hay chống gian lận? | Áp sai ngưỡng chất lượng cho tác vụ khác. |
| **Đối tượng/nghiệp vụ nào?** | Đơn hàng, dòng hàng, lần thanh toán hay sự kiện cập nhật? | Đếm sai mẫu số và quy tắc duy nhất. |
| **Nguồn và không gian định danh?** | Tenant `A`, nguồn `WEB`; hoặc tất cả nguồn `WEB`, `POS`. | Hai mã giống nhau thuộc hai nguồn bị coi nhầm là trùng. |
| **Khoảng thời gian theo đồng hồ nào?** | Đơn phát sinh trong ngày 01/11/2026 theo giờ Việt Nam. | Nhầm `ordered_at` với `ingested_at`, lệch ranh giới ngày. |
| **Trạng thái nào được tính?** | Bao gồm đơn đã hủy trong kiểm tra ghi nhận; chỉ tính đơn thanh toán khi đo doanh thu. | Lọc bỏ chính bản ghi cần phát hiện lỗi. |
| **Thời điểm chốt (*as-of*)?** | Dữ liệu quan sát được đến 06:00 ngày 02/11/2026. | Kết quả đổi khi dữ liệu đến muộn hoặc được sửa lại. |
| **Ngoại lệ và điều kiện loại trừ?** | Môi trường thử nghiệm, đơn giả lập, dữ liệu chưa được hệ thống nguồn cam kết. | Chỉ số bị pha loãng hoặc tăng giả tạo. |

### 2.1. Phân biệt thời gian sự kiện và thời gian nạp

Hai cột phổ biến là:

- `ordered_at`: thời điểm đơn hàng phát sinh theo nghiệp vụ (*event/business time*).
- `ingested_at`: thời điểm bản ghi được nạp vào hệ thống kiểm tra (*processing/ingestion time*).

Một đơn tạo lúc **23:58 ngày 01/11** và được nạp lúc **00:03 ngày 02/11** thuộc ngày 01/11 nếu báo cáo phân nhóm theo `ordered_at`, nhưng thuộc ngày 02/11 nếu đo khối lượng dữ liệu nạp theo `ingested_at`. Cả hai cách chia đều hợp lệ nếu được đặt tên, định nghĩa rõ và dùng nhất quán. Để đo **độ trễ**, phải xét cả hai cột và quy tắc về dữ liệu đến trước thời điểm sự kiện do lệch đồng hồ.

Với khoảng thời gian, nên dùng **đầu bao gồm, cuối không bao gồm**: `[2026-11-01 00:00, 2026-11-02 00:00)`. Cách này tránh đếm trùng bản ghi nằm đúng ranh giới giữa hai ngày. Đặt múi giờ rõ ràng; không coi giá trị ngày/giờ thiếu thông tin múi giờ là hiển nhiên tương đương UTC.

### 2.2. Tập quan sát được không đồng nghĩa tập đáng lẽ phải có

Chạy `COUNT(*)` trên bảng đích chỉ đếm **những bản ghi đã đến**. Một luồng bị mất toàn bộ dữ liệu trong một giờ vẫn có thể đạt 100% “không NULL” đối với các dòng còn lại. Muốn đánh giá **đầy đủ về số lượng**, cần thêm một căn cứ như danh sách ID ở nguồn, số lượng sự kiện nguồn công bố, số thứ tự liên tục, bảng đối soát hoặc cam kết khối lượng theo thời gian.

Vì vậy, cần phân biệt:

- **Đầy đủ thuộc tính:** những dòng đã quan sát có đủ trường bắt buộc không?
- **Đầy đủ bản ghi:** các đối tượng/sự kiện đáng lẽ phải nhận có thực sự xuất hiện không?

Không nên tuyên bố đầy đủ bản ghi chỉ dựa trên tỷ lệ trường không `NULL` ở bảng đích.

## 3. Xác định mức chi tiết (*grain*): một dòng đại diện cho điều gì?

**Grain** là phát biểu chính xác về một hàng trong tập dữ liệu. Câu hỏi thực hành tốt nhất là: “Nếu có thêm một dòng với cùng giá trị ở một số cột, đó là bản ghi mới hợp lệ, phiên bản mới của bản ghi cũ hay lỗi trùng?”

| Kiểu tập dữ liệu | Grain thường gặp | Khi nào nhiều dòng cho cùng thực thể là đúng? |
| --- | --- | --- |
| **Snapshot hiện tại** | Một dòng cho mỗi đối tượng nghiệp vụ ở trạng thái mới nhất đã biết. | Thông thường không; ngoại lệ phải được mô hình hóa rõ. |
| **Lịch sử thay đổi** | Một dòng cho mỗi phiên bản thay đổi của đối tượng. | Đúng khi phiên bản/thời gian hiệu lực khác nhau. |
| **Nhật ký sự kiện** | Một dòng cho mỗi sự kiện logic; bảng tiếp nhận thô có thể chứa sự kiện gửi lặp. | Đúng khi `event_id` khác nhau, kể cả cùng đối tượng nghiệp vụ. |
| **Dòng giao dịch/chi tiết** | Một dòng cho mỗi mặt hàng hoặc thành phần giao dịch. | Đúng khi cùng đơn có nhiều `line_id`. |
| **Tổng hợp** | Một dòng cho mỗi tổ hợp chiều và khoảng thời gian, ví dụ `(store_id, report_date)`. | Có thể trùng ở dữ liệu trung gian; không được trùng trong bảng tổng hợp đã chốt nếu không có chiều khác. |

### Ví dụ xuyên suốt: sự kiện thay đổi dòng hàng

Giả sử hệ thống nhận các bản ghi như sau (các thời gian đều thuộc cùng ngày, rút gọn để dễ đọc):

| Tenant | Nguồn | `event_id` | `order_id` | `line_id` | `change_seq` | Số lượng | Diễn giải |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| A | WEB | E01 | O-17 | L1 | 1 | 2 | Dòng L1 được tạo. |
| A | WEB | E02 | O-17 | L1 | 2 | 3 | L1 được cập nhật, **không** phải đơn mới. |
| A | WEB | E03 | O-17 | L2 | 1 | 1 | Dòng sản phẩm khác trong cùng đơn. |
| B | WEB | E04 | O-17 | L1 | 1 | 1 | Tenant khác; mã đơn được dùng lại hợp lệ. |
| A | POS | E05 | O-17 | L1 | 1 | 4 | Hệ thống nguồn khác; không tự gộp với WEB. |
| A | WEB | E02 | O-17 | L1 | 2 | 3 | Cùng sự kiện E02 được gửi lại (*replay*). |

Trong mẫu này có **6 lần tiếp nhận vật lý**, **5 sự kiện logic** nếu ID sự kiện là duy nhất trong từng tenant/nguồn, và **4 dòng hàng nghiệp vụ hiện tại** nếu xét toàn bộ tenant/nguồn. Nếu chỉ xét `tenant=A, source=WEB`, có **4 lần tiếp nhận**, **3 sự kiện logic** và **2 dòng hàng hiện tại**. Những con số này khác nhau vì **grain và phạm vi khác nhau**, không phải vì phép đếm bị lỗi.

Trong lịch sử cập nhật, hai dòng `O-17/L1` với `change_seq=1` và `change_seq=2` là hợp lệ. Trong bảng snapshot, sau khi xử lý phiên bản, chỉ dòng `change_seq=2` của `O-17/L1` được giữ làm trạng thái mới nhất. Sự kiện `E02` nhận hai lần cần được kiểm tra lặp theo **khóa sự kiện**, không đánh đồng với việc dòng hàng được cập nhật hai lần.

## 4. Khóa nghiệp vụ: xác định cùng một đối tượng theo quy tắc nào?

**Khóa nghiệp vụ** (*business key*) là một hoặc nhiều thuộc tính mà nghiệp vụ dùng để nhận diện cùng một thực thể trong một **không gian định danh** đã xác định. Một khóa tốt phải đủ phân biệt các thực thể khác nhau và đủ ổn định trong khoảng thời gian mà người dùng cần theo dõi.

Trong ví dụ trên, giả sử `order_id` chỉ duy nhất trong từng cặp `(tenant_id, source_system)`, còn `line_id` chỉ duy nhất trong một đơn. Khi đó:

```text
Khóa đơn hàng:      (tenant_id, source_system, order_id)
Khóa dòng hàng:     (tenant_id, source_system, order_id, line_id)
Khóa sự kiện logic: (tenant_id, source_system, event_id)
Khóa phiên bản:     (tenant_id, source_system, order_id, line_id, change_seq)
```

Các khóa này phục vụ **những câu hỏi khác nhau**:

- Khóa dòng hàng giúp hỏi “hai bản ghi đang nói về cùng một sản phẩm trong đơn hay không?”.
- Khóa phiên bản giúp hỏi “hai bản ghi có cùng một lần sửa đổi không?”.
- Khóa sự kiện giúp hỏi “hệ thống có nhận lại cùng một thông điệp không?”.

### 4.1. Khóa nghiệp vụ khác khóa kỹ thuật

| Loại khóa | Ví dụ | Điểm cần lưu ý |
| --- | --- | --- |
| **Khóa nghiệp vụ (natural/business key)** | `(tenant_id, source_system, order_id, line_id)` | Dựa trên hợp đồng định danh của nghiệp vụ; có thể là khóa ghép. |
| **Khóa kỹ thuật (surrogate key)** | `order_line_sk = 812934` | Thường do kho dữ liệu cấp; hai dòng trùng nghiệp vụ vẫn có thể nhận hai surrogate key khác nhau. |
| **Khóa sự kiện/idempotency** | `(tenant_id, source_system, event_id)` | Dùng nhận diện gửi lại cùng sự kiện; phải biết nhà cung cấp có tái sử dụng ID không. |
| **Khóa phiên bản** | Khóa dòng hàng cộng `change_seq` | Phân biệt các trạng thái hợp lệ trong lịch sử. |

Ràng buộc `PRIMARY KEY (order_line_sk)` chỉ chứng minh khóa kỹ thuật không trùng. Nó **không chứng minh** bảng chỉ có một dòng hiện tại cho mỗi khóa nghiệp vụ. Cần thêm quy tắc hoặc ràng buộc duy nhất trên khóa nghiệp vụ phù hợp với grain của bảng đích.

### 4.2. Không tự động coi một tập cột là khóa chỉ vì dữ liệu mẫu không trùng

Quy trình chọn khóa nên gồm:

1. Hỏi **hệ thống nguồn và chủ sở hữu nghiệp vụ** xem ID được cấp theo phạm vi nào, có tái sử dụng, thay đổi hay hợp nhất hay không.
2. Xác định **đối tượng** cần nhận diện: đơn hàng, dòng hàng, sự kiện hay phiên bản.
3. Kiểm tra **NULL, chuỗi rỗng, độ phân biệt, ổn định** của các thành phần khóa qua nhiều thời điểm và nguồn.
4. Thử các ca biên: cùng `order_id` khác tenant, cùng đơn khác dòng, bản ghi sửa đổi, bản ghi gửi lại, đơn được chuyển nguồn.
5. Ghi quy tắc **chuẩn hóa ID** nếu có: khoảng trắng, chữ hoa/thường, số `001` và `1`, mã alias. Chỉ chuẩn hóa khi hợp đồng nguồn cho phép; tự ý `TRIM` hoặc đổi chữ có thể gộp hai ID thực sự khác nhau.
6. Chốt cách giải quyết **xung đột khóa** và thay đổi định danh: bảng ánh xạ, lịch sử alias, ưu tiên nguồn có thẩm quyền, hoặc cách ly để điều tra.

Một khóa ghép có thành phần `NULL` hoặc chuỗi rỗng thường **không đủ để xác định thực thể**. Không nên biến mọi ID thiếu thành cùng một giá trị như `UNKNOWN`, bởi cách đó tạo các va chạm giả và có thể khiến nhiều dòng lỗi bị gộp thành một.

### 4.3. Thời gian có thể thuộc khóa, nhưng phải theo ngữ nghĩa

Ở bảng chụp trạng thái **mới nhất**, `(tenant_id, source_system, order_id, line_id)` cần duy nhất. Ở bảng **lịch sử**, cùng khóa đó có thể xuất hiện nhiều lần nếu mỗi lần tương ứng một `change_seq` hoặc khoảng hiệu lực khác nhau. Với lịch sử kiểu SCD2, còn cần kiểm tra rằng **các khoảng hiệu lực không chồng lấn** trái quy tắc đối với cùng khóa, ngoài việc kiểm tra mỗi phiên bản có định danh riêng.

Thêm `updated_at` vào khóa chỉ để “làm hết trùng” là nguy hiểm: hai bản ghi lỗi có thể mang timestamp khác nhau. Chỉ đưa thời gian vào khóa khi nghiệp vụ thật sự định nghĩa một đối tượng mới theo thời gian (chẳng hạn `(store_id, report_date)` cho báo cáo ngày).

## 5. Từ phạm vi, grain và khóa đến quy tắc chất lượng

Sau khi chốt ngữ cảnh, mỗi chiều chất lượng mới có mẫu số và phép kiểm tra rõ ràng:

| Chiều chất lượng | Ví dụ quy tắc theo ngữ cảnh | Mẫu số hoặc đối tượng đo |
| --- | --- | --- |
| **Đầy đủ** | Không thiếu thành phần nào của khóa dòng hàng; đối soát đủ số sự kiện mà nguồn công bố. | Lần tiếp nhận thuộc phạm vi; hoặc tổng số sự kiện **dự kiến** từ nguồn để đo thiếu bản ghi. |
| **Hợp lệ** | `change_seq > 0`, `quantity >= 0` theo hợp đồng, các trường ID không rỗng. | Bản ghi/sự kiện cần kiểm tra; hoàn trả có thể cần quy tắc số lượng riêng. |
| **Chính xác** | Số lượng và đơn giá ở phiên bản đã chốt khớp hệ thống quản lý đơn. | Dòng hàng đối soát được với nguồn có thẩm quyền. |
| **Nhất quán** | Các sự kiện cùng khóa và `change_seq` không mang nội dung mâu thuẫn; trạng thái dòng hàng phù hợp trạng thái đơn. | Nhóm phiên bản hoặc quan hệ liên bảng thuộc phạm vi. |
| **Duy nhất** | Trong snapshot chỉ có một dòng cho mỗi khóa dòng hàng; sự kiện logic không bị tính hai lần khi nhận lại. | Khóa dòng hàng ở snapshot; hoặc khóa sự kiện ở luồng tiếp nhận. |
| **Kịp thời** | Sự kiện được nhận trước thời hạn nghiệp vụ; snapshot phản ánh phiên bản đã biết tại thời điểm chốt. | Sự kiện logic trong kỳ đo, theo `ordered_at`/`updated_at` và `ingested_at` đã định nghĩa. |

Ví dụ, **tỷ lệ đầy đủ khóa dòng hàng** có thể được định nghĩa:

\[
\text{Completeness}_{\text{key}} = \frac{\text{Số dòng thuộc phạm vi có đủ thành phần khóa}}{\text{Tổng số dòng thuộc phạm vi}} \times 100\%.
\]

**Tỷ lệ lần tiếp nhận lặp** có thể được định nghĩa là số dòng dư sau khi giữ một bản ghi cho mỗi khóa sự kiện hợp lệ, chia cho tổng số lần tiếp nhận thuộc phạm vi. Chỉ số này khác với **tỷ lệ khóa dòng hàng trùng trong snapshot**. Nên công bố rõ phép đo nào đang được sử dụng, không gọi cả hai chung là “duplicate rate”.

## 6. Thực hành SQL: profiling theo đúng phạm vi và khóa

Giả sử dùng PostgreSQL và bảng tiếp nhận `stg_order_line_events` có schema tối thiểu:

```sql
-- Minh họa cấu trúc cột; không cần chạy lệnh CREATE TABLE trong hệ thống thật.
-- tenant_id, source_system, event_id: TEXT
-- order_id, line_id, sku, status: TEXT
-- change_seq: BIGINT
-- quantity: INTEGER
-- unit_price: NUMERIC(14,2)
-- ordered_at, updated_at, ingested_at: TIMESTAMPTZ
```

**Hợp đồng kiểm tra ví dụ:** chỉ kiểm tra đơn phát sinh trong ngày **01/11/2026, theo múi giờ UTC+07**, thuộc tenant `A` và nguồn `WEB`; dữ liệu đã đến trước **06:00 ngày 02/11/2026** được coi là ảnh chụp *as-of*. Không lọc trạng thái `CANCELLED` ngay từ đầu, vì trạng thái bị hủy vẫn cần kiểm tra đủ khóa và lịch sử cập nhật. Muốn tính doanh thu từ các trạng thái hợp lệ thì thực hiện thành quy tắc nghiệp vụ riêng.

### 6.1. Đếm dòng, khóa thiếu và lần tiếp nhận lặp

```sql
WITH scoped AS (
    SELECT *
    FROM stg_order_line_events
    WHERE tenant_id = 'A'
      AND source_system = 'WEB'
      AND ordered_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ordered_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
), profile AS (
    SELECT
        COUNT(*) AS received_rows,
        COUNT(*) FILTER (
            WHERE order_id IS NULL OR BTRIM(order_id) = ''
               OR line_id IS NULL OR BTRIM(line_id) = ''
        ) AS missing_business_key_rows,
        COUNT(*) FILTER (
            WHERE event_id IS NULL OR BTRIM(event_id) = ''
        ) AS missing_event_id_rows,
        COUNT(*) FILTER (
            WHERE change_seq IS NULL OR change_seq <= 0
        ) AS invalid_sequence_rows
    FROM scoped
), replays AS (
    SELECT COALESCE(SUM(copies - 1), 0) AS extra_event_copies
    FROM (
        SELECT COUNT(*) AS copies
        FROM scoped
        WHERE event_id IS NOT NULL AND BTRIM(event_id) <> ''
        GROUP BY tenant_id, source_system, event_id
        HAVING COUNT(*) > 1
    ) repeated_event_ids
)
SELECT
    p.received_rows,
    p.missing_business_key_rows,
    p.missing_event_id_rows,
    p.invalid_sequence_rows,
    r.extra_event_copies,
    ROUND(100.0 * (p.received_rows - p.missing_business_key_rows)
          / NULLIF(p.received_rows, 0), 2) AS business_key_completeness_pct
FROM profile p
CROSS JOIN replays r;
```

Kết quả theo **6 dòng minh họa ở trên**, khi chỉ chọn tenant `A`, nguồn `WEB` và giả định tất cả sự kiện đó ở trong thời gian chốt, là **4 lần tiếp nhận**, **0 dòng thiếu khóa** và **1 lần tiếp nhận lặp**. Tuy nhiên phép đo chỉ đáng tin cậy khi hợp đồng nguồn bảo đảm `event_id` nhận diện một sự kiện logic; nếu một ID được dùng lại cho hai nội dung khác nhau, đó là **xung đột sự kiện**, không thể tự động xóa một bản ghi.

Chú ý: `NULL` ở `ordered_at` bị loại khỏi bộ lọc thời gian. Với hệ thống thực, phải có một chỉ số **riêng ở vùng tiếp nhận chưa lọc** để ghi nhận các dòng thiếu `ordered_at`; nếu không, chỉ số trong tập đã lọc có thể đẹp lên vì dữ liệu lỗi bị loại khỏi mẫu số. Tương tự, sự kiện không bao giờ đến bảng đích cần đối soát với nguồn, không thể phát hiện chỉ bằng truy vấn trên `stg_order_line_events`.

### 6.2. Kiểm tra xung đột phiên bản trước khi dựng snapshot

Nếu hai sự kiện cùng khóa dòng hàng và cùng `change_seq` nhưng mang nội dung nghiệp vụ khác nhau, không thể chọn “dòng đến cuối” một cách tùy tiện. Truy vấn sau minh họa phép phát hiện **khác biệt payload** của cùng phiên bản trong phạm vi đã chốt:

```sql
WITH scoped AS (
    SELECT *
    FROM stg_order_line_events
    WHERE tenant_id = 'A' AND source_system = 'WEB'
      AND ordered_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ordered_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
)
SELECT order_id, line_id, change_seq,
       COUNT(*) AS received_copies,
       COUNT(DISTINCT (sku, quantity, unit_price, status)) AS payload_variants
FROM scoped
WHERE order_id IS NOT NULL AND BTRIM(order_id) <> ''
  AND line_id IS NOT NULL AND BTRIM(line_id) <> ''
  AND change_seq IS NOT NULL
GROUP BY order_id, line_id, change_seq
HAVING COUNT(DISTINCT (sku, quantity, unit_price, status)) > 1;
```

Khi truy vấn trả về dòng, cần cách ly các phiên bản mâu thuẫn, đối chiếu lại nguồn và làm rõ quy tắc tăng `change_seq`. Nếu `event_id` giống nhau nhưng payload khác nhau, cũng cần một kiểm tra đối chiếu nhóm theo `event_id`; không được xem đó là sự kiện gửi lặp an toàn. Các trường được đưa vào so sánh payload phải phản ánh đầy đủ nội dung quan trọng của sự kiện trong hệ thống thực.

### 6.3. Dựng snapshot chỉ sau khi kiểm tra điều kiện đầu vào

Sau khi **đảm bảo** các khóa không thiếu, `event_id` gửi lặp không có payload khác biệt và cùng phiên bản không mâu thuẫn, có thể giữ một bản ghi cho mỗi sự kiện, rồi chọn phiên bản mới nhất của mỗi dòng hàng:

```sql
WITH scoped AS (
    SELECT *
    FROM stg_order_line_events
    WHERE tenant_id = 'A' AND source_system = 'WEB'
      AND ordered_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ordered_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
), event_copies AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY tenant_id, source_system, event_id
               ORDER BY ingested_at DESC
           ) AS copy_no
    FROM scoped
), latest_versions AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY tenant_id, source_system, order_id, line_id
               ORDER BY change_seq DESC, updated_at DESC, event_id DESC
           ) AS version_no
    FROM event_copies
    WHERE copy_no = 1
)
SELECT tenant_id, source_system, order_id, line_id,
       change_seq, quantity, unit_price, status
FROM latest_versions
WHERE version_no = 1;
```

Đây là **ví dụ lựa chọn phiên bản**, không phải quy trình tự chữa lỗi: kết quả phải được ghi nhận kèm số sự kiện cách ly, số dòng thiếu khóa, phiên bản xung đột và thời điểm chốt. Truy vấn dựa vào giả định `change_seq` tăng theo mỗi dòng hàng; nếu nguồn chỉ cung cấp thời gian cập nhật hoặc có sự kiện đến sai thứ tự, phải thống nhất quy tắc xác định thứ tự và xử lý các lần hòa trước khi áp dụng.

Trong pipeline thực tế, nên dùng một bước **validation/quarantine** riêng để loại hoặc chặn các dòng không đủ điều kiện trước truy vấn snapshot, thay vì để `ROW_NUMBER()` tùy ý chọn ra một “dòng thắng cuộc”.

## 7. Dùng Java biểu diễn khóa và kiểm tra điều kiện nhận diện

Java `record` giúp diễn đạt khóa ghép tường minh và sử dụng phép so sánh theo giá trị khi gom nhóm hoặc lưu trong `Set`/`Map`. Ví dụ sau dùng Java 17+:

```java
record OrderLineEvent(
        String tenantId,
        String sourceSystem,
        String eventId,
        String orderId,
        String lineId,
        long changeSeq) {}

record BusinessKey(
        String tenantId,
        String sourceSystem,
        String orderId,
        String lineId) {

    static BusinessKey from(OrderLineEvent e) {
        return new BusinessKey(
                required(e.tenantId(), "tenantId"),
                required(e.sourceSystem(), "sourceSystem"),
                required(e.orderId(), "orderId"),
                required(e.lineId(), "lineId"));
    }

    private static String required(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_KEY_COMPONENT: " + name);
        }
        return value;
    }
}

record EventKey(String tenantId, String sourceSystem, String eventId) {
    static EventKey from(OrderLineEvent e) {
        if (e.eventId() == null || e.eventId().isBlank()) {
            throw new IllegalArgumentException("MISSING_EVENT_ID");
        }
        return new EventKey(e.tenantId(), e.sourceSystem(), e.eventId());
    }
}

// Ví dụ diễn giải:
// BusinessKey.from(e) nhận diện dòng hàng qua nhiều lần cập nhật.
// EventKey.from(e) nhận diện một sự kiện logic để phát hiện gửi lặp.
// (BusinessKey, changeSeq) nhận diện một phiên bản dòng hàng.
```

Hàm kiểm tra khóa chỉ trả lời xem các thành phần có hiện diện; nó **không** chứng minh khóa được cấp đúng, không trùng theo nguồn hay phản ánh đúng một đơn hàng có thật. Khi phát hiện `MISSING_KEY_COMPONENT`, pipeline nên giữ bản ghi gốc trong vùng lỗi, gắn mã vi phạm và có cơ chế truy vết về nguồn.

Đối với `Map<EventKey, ...>`, nếu cùng `EventKey` xuất hiện lần nữa, phải **so nội dung nghiệp vụ** trước khi kết luận đó là replay có thể bỏ qua; nếu nội dung khác nhau, ghi nhận xung đột. Tránh tự động đổi chữ hoa/thường, xóa số 0 đầu hay cắt khoảng trắng khỏi ID khi chưa có hợp đồng chuẩn hóa rõ ràng.

## 8. Thiết kế quy trình đánh giá và giám sát pipeline

Một quy trình chất lượng dữ liệu thực tế có thể triển khai theo chuỗi:

```mermaid
flowchart TD
    A[Định nghĩa mục đích sử dụng] --> B[Chốt phạm vi và thời điểm chốt]
    B --> C[Xác định grain và các loại khóa]
    C --> D[Profiling: NULL, nhóm khóa, phiên bản, độ trễ]
    D --> E{Bản ghi/phiên bản hợp lệ?}
    E -->|Có| F[Khử gửi lặp có kiểm chứng]
    F --> G[Tạo snapshot hoặc lịch sử đúng grain]
    E -->|Không| H[Cách ly, ghi mã lỗi, đối soát nguồn]
    G --> I[Tính chỉ số theo đúng mẫu số]
    H --> I
    I --> J[Giám sát, cảnh báo, điều tra và nạp bù]
```

Để kết quả có thể kiểm toán và so sánh, một lần chạy nên lưu tối thiểu: `rule_id`, phiên bản quy tắc, tên tập dữ liệu, **scope_id** hoặc bộ lọc đã dùng, **grain**, **key_columns**, `window_start`, `window_end`, `as_of`, số dòng đầu vào, số dòng đủ điều kiện, số dòng lỗi, phương pháp tính, ngưỡng, người phụ trách và đường dẫn tập bản ghi lỗi. Đặc biệt, tỷ lệ chất lượng tăng khi **mẫu số giảm** có thể chỉ là do lọc nhầm dữ liệu.

Các tín hiệu giám sát có giá trị gồm: số lượng sự kiện so với nguồn, tỷ lệ thiếu từng thành phần khóa, tỷ lệ `event_id` lặp, số phiên bản xung đột, số dòng snapshot vi phạm duy nhất theo khóa nghiệp vụ, độ trễ p95/p99, số bản ghi cách ly và độ lớn của luồng nạp bù. Cần phân nhóm theo tenant, nguồn và cửa sổ thời gian để tránh chỉ số tổng thể che khuất một nguồn bị lỗi.

### Những lỗi thiết kế cần tránh

| Cách làm dễ sai | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `order_id` làm khóa của bảng dòng hàng. | Coi các dòng sản phẩm khác nhau là trùng. | Thêm `line_id` và không gian định danh cần thiết. |
| Đếm mọi lần cập nhật là trùng. | Loại bỏ lịch sử hợp lệ. | Phân biệt grain sự kiện, phiên bản và snapshot. |
| Dựa vào surrogate key để chứng minh duy nhất nghiệp vụ. | Lỗi trùng nghiệp vụ bị bỏ sót. | Kiểm tra theo business key của bảng đích. |
| Chỉ chọn dữ liệu có đủ timestamp rồi tính “100% đầy đủ”. | Dòng thiếu timestamp bị ẩn khỏi mẫu số. | Đo lỗi đầu vào trước khi lọc, công bố ngoại lệ. |
| Lấy `MAX(updated_at)` để tự động xóa mọi xung đột. | Chọn sai phiên bản hoặc che giấu nguồn phát sinh lỗi. | Kiểm tra tính duy nhất phiên bản, thứ tự và payload trước. |
| So tỷ lệ của các kỳ có phạm vi hoặc cách chốt khác nhau. | Cảnh báo giả hoặc kết luận cải thiện giả. | Lưu định nghĩa phạm vi, khóa và as-of cùng chỉ số. |

## 9. Bài tập tình huống

Hệ thống có bảng tiếp nhận chứa **1.200 lần tiếp nhận** của luồng cập nhật dòng hàng cho tenant `A`, nguồn `WEB`, trong một ngày đã chốt. Profiling ghi nhận:

- **18 lần tiếp nhận** thiếu ít nhất một thành phần của khóa dòng hàng.
- **24 dòng dư** do cùng khóa sự kiện logic được nhận nhiều lần với payload giống nhau; các sự kiện đó đều có khóa dòng hàng đầy đủ.
- Sau khi loại các lần gửi lặp, trong số các khóa dòng hàng hợp lệ còn có **5 cặp phiên bản mâu thuẫn về số lượng** ở cùng `change_seq`.

**Câu hỏi:**

1. Tính tỷ lệ đầy đủ khóa dòng hàng ở mức **lần tiếp nhận**.
2. Tính tỷ lệ số lần tiếp nhận lặp trên tổng số lần tiếp nhận (không gọi đây là tỷ lệ trùng snapshot).
3. Vì sao không được cộng `18 + 24 + 5` rồi kết luận có đúng 47 dòng lỗi phân biệt?
4. Nếu đơn `O-17` có ba `line_id` và mỗi dòng có hai phiên bản cập nhật hợp lệ, bảng lịch sử cần bao nhiêu dòng? Bảng snapshot hiện tại cần bao nhiêu dòng?
5. Khi so sánh số lượng sự kiện nhận được với số lượng đáng lẽ nhận từ nguồn, cần bổ sung thông tin nào?

**Gợi ý đáp án:**

1. Tỷ lệ đầy đủ khóa = `(1.200 - 18) / 1.200 × 100% = 98,5%`.
2. Tỷ lệ lần tiếp nhận lặp = `24 / 1.200 × 100% = 2%`.
3. Vì **5 cặp xung đột** là số nhóm/cặp phiên bản, không đồng nhất với số dòng lỗi. Một số dòng có thể đồng thời vi phạm nhiều quy tắc; phải đếm bản ghi phân biệt hoặc nhóm khóa trên cùng một tập dữ liệu đã định nghĩa mới kết luận được.
4. Nếu mỗi phiên bản ứng với một dòng và không có lần gửi lặp, bảng **lịch sử có 3 × 2 = 6 dòng**; bảng **snapshot có 3 dòng** (một dòng mới nhất cho mỗi `line_id`).
5. Cần tổng số hoặc danh sách sự kiện **được nguồn công bố là phải gửi**, phạm vi thời gian, điều kiện lọc, phiên bản nguồn, thời gian chốt và quy tắc xử lý sự kiện đến muộn hoặc gửi bù.

## Ghi nhớ

- **Phạm vi** trả lời *đánh giá tập dữ liệu nào và tại thời điểm nào*; **grain** trả lời *mỗi dòng đại diện cho gì*; **khóa nghiệp vụ** trả lời *thế nào là cùng một đối tượng*.
- Cùng `order_id` có thể xuất hiện hợp lệ nhiều lần ở bảng dòng hàng và nhật ký sự kiện. Khóa duy nhất phải phù hợp **đúng grain** và **không gian định danh**.
- Không thể suy ra “trùng nghiệp vụ” từ surrogate key, cũng không thể suy ra “đầy đủ bản ghi” chỉ từ các dòng đã đến.
- Khi có nhiều phiên bản, phải phân biệt **gửi lặp**, **cập nhật hợp lệ** và **xung đột payload** trước khi dựng snapshot.
- Mỗi chỉ số chất lượng trong `DATA_QUALITY` cần gắn với **mục đích sử dụng, mẫu số, khóa, cửa sổ thời gian, thời điểm chốt và hành động xử lý**. Đây là cơ sở để dùng SQL/Java kiểm tra, phát hiện bất thường, xử lý lỗi và giám sát pipeline đáng tin cậy.
