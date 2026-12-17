# Ghi nhận quy tắc biến đổi và bảo toàn khả năng truy vết

## 1. Vì sao làm sạch dữ liệu phải đi kèm khả năng truy vết?

Trong Business Intelligence (BI), dữ liệu ERP, CRM, kế toán hoặc vận hành thường có mã không thống nhất, ngày giờ khác múi giờ, số tiền lưu dưới dạng chuỗi, bản ghi cập nhật nhiều lần và những giá trị thiếu. Nhóm BI cần làm sạch trước khi dùng dữ liệu để chuẩn hóa chỉ số, lập mô hình, xây bảng tính Excel và dashboard Power BI, Tableau hoặc Looker. Nhưng một con số sau biến đổi chỉ đáng tin cậy khi có thể trả lời: **Nó đến từ dòng dữ liệu gốc nào, đã trải qua quy tắc nào, do phiên bản xử lý nào tạo ra và có thể tái hiện hay không?**

Ví dụ, dashboard hiển thị doanh thu thuần **1.800.000 VND**. Nếu khi đối soát thấy hệ thống nguồn có sáu dòng, còn bảng sạch chỉ có ba dòng, người vận hành cần chứng minh được: một dòng là phiên bản cũ của cùng đơn hàng, hai dòng bị cách ly do vi phạm chất lượng, và ba dòng còn lại tạo ra kết quả đúng. Việc chỉ nói “đã xóa dữ liệu trùng và lỗi” là chưa đủ.

**Ghi nhận quy tắc biến đổi** nghĩa là mô tả rõ đầu vào, điều kiện, phép xử lý, đầu ra, ngoại lệ, phiên bản và người phê duyệt. **Bảo toàn khả năng truy vết (data lineage/provenance)** nghĩa là giữ thông tin để lần từ kết quả về dữ liệu gốc, các bước trung gian và lần chạy đã tạo ra kết quả. Đây là nền tảng để kiểm tra số liệu, giải thích chênh lệch, xử lý lỗi, chạy lại và quản trị thay đổi KPI.

Sau bài học thuộc chương **Làm sạch dữ liệu**, người học có thể:

- Viết một quy tắc làm sạch có thể triển khai và kiểm thử, thay vì chỉ mô tả chung chung như “chuẩn hóa dữ liệu”.
- Phân biệt dữ liệu gốc, bản hiện hành, bản hợp lệ, bản bị cách ly và dữ liệu đã tổng hợp.
- Thiết kế bảng danh mục quy tắc, bản ghi lỗi và metadata truy vết ở mức dòng, cột và lần chạy.
- Giải thích tác động của thứ tự xử lý, khóa nghiệp vụ, thời điểm hiệu lực và phiên bản quy tắc đến chỉ số.
- Đối soát dòng và số tiền sau biến đổi, truy ngược một giá trị trên báo cáo và tái xử lý có kiểm soát khi quy tắc thay đổi.

## 2. Phân biệt quy tắc làm sạch, quy tắc KPI và truy vết

Ba khái niệm có liên hệ nhưng không giống nhau:

| Khái niệm | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Quy tắc làm sạch/chuẩn hóa** | Đưa dữ liệu nguồn về dạng thống nhất, đánh dấu hoặc xử lý giá trị không hợp lệ | Cắt khoảng trắng ở mã cửa hàng; đổi `paid` thành `PAID`; chuyển chuỗi tiền sang số |
| **Quy tắc nghiệp vụ/KPI** | Định nghĩa bản ghi nào đóng góp vào chỉ số và tính theo công thức nào | Đơn `PAID` đóng góp `gross_vnd - refund_vnd`; đơn `CANCELLED` đóng góp 0 vào doanh thu quản trị |
| **Truy vết dữ liệu** | Chứng minh một kết quả được hình thành từ nguồn, quy tắc và lần chạy nào | Dòng `line_id=L101` trong fact đến từ raw `R04`, dùng bộ quy tắc `RSET-1.0.0` trong lần chạy `RUN-001` |

Làm sạch không được âm thầm quyết định thay bộ phận nghiệp vụ. Chẳng hạn, chuyển `CANCELLED` thành `PAID` để báo cáo “khớp tổng” là thay đổi ý nghĩa giao dịch, không phải chuẩn hóa định dạng. Tương tự, gán giá trị `0` cho một số tiền không đọc được sẽ khiến lỗi chất lượng bị che giấu trong KPI.

**Khả năng truy vết có nhiều cấp:**

- **Cấp hệ thống/bảng:** bảng dashboard nhận từ data mart nào, bảng mart nhận từ staging nào, staging lấy từ hệ thống nào.
- **Cấp cột/quy tắc:** `net_revenue_vnd` được tạo từ `gross_text`, `refund_text`, `status_raw` và các quy tắc phiên bản nào.
- **Cấp bản ghi:** dòng fact `L101` liên kết được với raw event `R04`, cùng lịch sử phiên bản nguồn.
- **Cấp lần chạy:** dữ liệu được xử lý trong `run_id` nào, với mốc chốt nguồn, mã chương trình và phiên bản quy tắc nào.

Không phải dashboard nào cũng cần lưu toàn bộ raw ID trong từng ô hiển thị. Có thể lưu đường dẫn truy vết ở tầng dữ liệu đã quản trị, đồng thời dùng metadata cấp bảng/cột cho người xem; quyền truy xuất chi tiết phụ thuộc vai trò của người sử dụng.

## 3. Kiến trúc lưu dữ liệu để không mất dấu đầu vào

Một luồng làm sạch có thể tổ chức như sau:

```mermaid
flowchart TD
    A["Nguồn ERP / CRM / kế toán / tệp"] --> B["Raw: dữ liệu gốc và metadata lần nạp"]
    B --> C["Chọn phiên bản bản ghi theo khóa và mốc chốt"]
    C --> D["Chuẩn hóa kiểu, mã, thời gian, đơn vị"]
    D --> E{"Kiểm tra chất lượng và quy tắc nghiệp vụ"}
    E -->|Đạt| F["Clean fact / dimension có raw_event_id, rule_version, run_id"]
    E -->|Không đạt| G["Quarantine: bản ghi, mã lỗi, bằng chứng"]
    F --> H["Data mart và KPI có định nghĩa chung"]
    H --> I["Excel / Power BI / Tableau / Looker"]
    B -.-> J["Danh mục nguồn, manifest, đối soát"]
    C -.-> J
    D -.-> K["Danh mục quy tắc và phiên bản xử lý"]
    E -.-> K
    F -.-> L["Metadata lineage và log chạy"]
    G -.-> L
    H -.-> L
```

Các vai trò của từng vùng:

1. **Raw/landing:** giữ bản dữ liệu như đã nhận, cùng `source_system`, `raw_event_id`, `ingested_at`, đường dẫn/file hoặc batch ID và thông tin phiên bản nguồn nếu có. Hạn chế sửa đè; cần kiểm soát quyền và thời gian lưu theo chính sách.
2. **Selected/current:** chọn phiên bản phù hợp của mỗi khóa nghiệp vụ tại một thời điểm. Các phiên bản cũ vẫn truy xuất được ở raw hoặc lịch sử; không bị coi là bản ghi trùng do lỗi khi thực chất là cập nhật hợp lệ.
3. **Standardized/staging:** chuyển kiểu, làm sạch định dạng, ánh xạ mã và đồng nhất múi giờ theo quy tắc được ghi nhận.
4. **Validated/clean:** lưu bản ghi đạt kiểm tra, khóa đã xác thực và thông tin để lần ngược về nguồn; bản lỗi đi vào **quarantine** với lý do cụ thể.
5. **Mart/semantic:** tạo số đo và chiều phân tích; công thức KPI cũng phải có phiên bản và mốc hiệu lực, không mặc định là “bước dọn dữ liệu”.

Lưu dữ liệu gốc không có nghĩa giữ vô hạn mọi thông tin nhạy cảm. Doanh nghiệp phải áp dụng quyền truy cập, che/giảm dữ liệu cá nhân và chính sách thời hạn lưu giữ. Một dấu vết an toàn có thể dùng mã định danh nội bộ hoặc tham chiếu đến vùng dữ liệu có bảo vệ; không đưa token truy cập, số thẻ hoặc nội dung riêng tư vào nhật ký xử lý.

## 4. Viết danh mục quy tắc biến đổi có thể kiểm chứng

Mỗi quy tắc nên có **mã duy nhất**, mô tả nghiệp vụ, trường đầu vào/đầu ra, điều kiện áp dụng, hành động khi lỗi, thứ tự phụ thuộc, người phê duyệt, phiên bản và ngày hiệu lực. Một mẫu rút gọn:

| Trường metadata | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| `rule_id`, `rule_version` | Quy tắc nào và phiên bản nào? | `CLN-STORE-01`, `1.0.0` |
| `source/target` | Đọc từ trường nào, ghi ra đâu? | `store_raw` → `store_id` |
| `scope/grain` | Áp cho những hệ thống, loại bản ghi, kỳ nào? | ERP, một dòng bán trên `line_id` |
| `condition` | Khi nào quy tắc chạy? | Mã không null và không rỗng sau trim |
| `transform` | Phép biến đổi chính xác là gì? | `UPPER(TRIM(store_raw))` |
| `on_error` | Không hợp lệ thì cách ly, giữ null hay yêu cầu sửa? | Cách ly `STORE_MISSING`, không tự gán cửa hàng |
| `effective_from/to` | Có hiệu lực với dữ liệu từ thời điểm nào? | Áp cho lô được xử lý từ 01/11/2026 |
| `owner/approval` | Ai đồng ý về nghĩa nghiệp vụ và ai triển khai? | Vận hành phê duyệt, nhóm BI triển khai |
| `tests` | Thế nào là đúng? | `" hn01 "` → `HN01`; chuỗi rỗng → lỗi |
| `code_ref`, `run_id` | Có thể tìm mã xử lý và lần chạy không? | Commit/phiên bản pipeline và `RUN-001` |

**Đừng chỉ lưu câu SQL hoặc tên bước Power Query.** Phép tính có thể được thực hiện đúng về kỹ thuật nhưng sai nghiệp vụ nếu thiếu phạm vi, điều kiện ngoại lệ, phiên bản hoặc người phê duyệt. Ngược lại, văn bản quy tắc cũng cần liên kết tới mã triển khai và bộ kiểm thử để tránh hai bản định nghĩa tách rời nhau.

### 4.1. Ví dụ bộ quy tắc cho đơn bán

Giả sử nguồn ERP xuất nhiều phiên bản của **mỗi dòng bán**. Doanh nghiệp duyệt bộ quy tắc `RSET-1.0.0` gồm:

| Mã | Quy tắc | Hành động khi không đạt | Điểm cần truy vết |
| --- | --- | --- | --- |
| `CLN-01` | Chọn bản cập nhật mới nhất tại mốc chốt theo khóa `tenant_id + line_id`, phiên bản nguồn đã được xác nhận | Nếu hai payload mâu thuẫn cùng phiên bản: cách ly/xử lý xung đột | `raw_event_id` được chọn, phiên bản cũ và mốc chốt |
| `CLN-02` | `store_id = UPPER(TRIM(store_raw))`; kiểm tra mã trong danh mục cửa hàng hợp lệ | Mã trống/không khớp: `STORE_MISSING` hoặc `STORE_UNKNOWN` | Mã gốc, mã chuẩn, phiên bản danh mục |
| `CLN-03` | `status = UPPER(TRIM(status_raw))`, chấp nhận `PAID`, `CANCELLED` theo từ điển đã duyệt | Mã ngoài danh sách: `STATUS_UNKNOWN` | Trạng thái nguồn và từ điển hiệu lực |
| `CLN-04` | Chuyển chuỗi tiền gồm chữ số sang `NUMERIC`; đơn vị VND, không chứa phân cách hàng nghìn | Không parse được: `AMOUNT_PARSE_ERROR` | Chuỗi gốc, kiểu đích, quy ước đơn vị |
| `CLN-05` | Kiểm tra `gross_vnd >= 0`, `refund_vnd >= 0`, `refund_vnd <= gross_vnd` | Không đạt: `AMOUNT_INVALID` | Giá trị và kiểm tra thất bại |
| `CLN-06` | Doanh thu thuần: với `PAID` lấy `gross_vnd - refund_vnd`; với `CANCELLED` đóng góp 0 | Không tính KPI nếu bản ghi bị cách ly | Định nghĩa KPI và phiên bản |

**Thứ tự xử lý là một phần của đặc tả.** Ví dụ, phải chọn bản hiện hành trước khi cộng doanh thu để không tính cả phiên bản cũ. Không được lấy một phiên bản cũ hợp lệ thay cho phiên bản mới bị lỗi mà không có quy tắc đặc biệt được duyệt. Tương tự, phải chuẩn hóa và kiểm tra mã cửa hàng trước khi nhóm số liệu theo cửa hàng.

### 4.2. Xử lý ngoại lệ phải là một quyết định minh bạch

Có ba kiểu kết quả thường gặp:

- **Biến đổi hợp lệ:** có ánh xạ rõ, không thay đổi bản chất nghiệp vụ; ví dụ `" paid "` thành `PAID`.
- **Giữ giá trị thiếu có kiểm soát:** nếu một chiều không bắt buộc và KPI cho phép nhóm `Chưa xác định`, có thể giữ null/unknown, nhưng phải ghi phạm vi và tỷ lệ thiếu. Không áp dụng mặc định cho mọi khóa.
- **Cách ly để sửa:** nếu thiếu khóa bắt buộc hoặc số tiền âm trái quy tắc, lưu bản ghi ở khu vực riêng, mã lỗi, dữ liệu nguồn tham chiếu và chủ sở hữu giải quyết. Không tự xóa im lặng hoặc thay bằng `0` để qua bước kiểm tra.

Một bản ghi có thể có **nhiều lỗi**. Nếu hệ thống chỉ lưu mã lỗi đầu tiên để ưu tiên xử lý thì phải nói rõ; nếu lưu danh sách lỗi, cần chuẩn hóa thứ tự và mã lỗi để phân tích được xu hướng qua các lần chạy.

## 5. Ví dụ xuyên suốt: làm sạch đơn hàng và truy ngược doanh thu

Đây là **dữ liệu giả định để học tập**, không phải dữ liệu doanh nghiệp thật. ERP cung cấp một bản ghi cho **một dòng bán tại một phiên bản nguồn**; các sự kiện có `raw_event_id` khác nhau có thể nói về cùng `line_id`. Phạm vi gồm một tenant, tất cả bản cập nhật được nhận trước mốc chốt **08:00 ngày 06/11/2026 theo giờ Việt Nam**. Trường tiền gốc là **chuỗi chữ số VND chưa VAT**; dấu âm trong ví dụ là dữ liệu lỗi, không phải cú pháp chuẩn của nguồn.

| Raw ID | `line_id` | Phiên bản | `source_updated_at` (giờ VN) | `store_raw` | `status_raw` | `gross_text` | `refund_text` |
| --- | --- | ---: | --- | --- | --- | ---: | ---: |
| R01 | L101 | 1 | 05/11 09:00 | ` hn01 ` | `paid` | `1200000` | `100000` |
| R02 | L102 | 1 | 05/11 09:05 | `HCM01` | `PAID` | `800000` | `0` |
| R03 | L103 | 1 | 05/11 09:10 | `HCM01` | `CANCELLED` | `500000` | `0` |
| R04 | L101 | 2 | 05/11 14:00 | `HN01` | `PAID` | `1200000` | `200000` |
| R05 | L104 | 1 | 05/11 09:15 | *(trống)* | `PAID` | `400000` | `0` |
| R06 | L105 | 1 | 05/11 09:20 | `HN01` | `PAID` | `-300000` | `0` |

Các bước xử lý tại bộ quy tắc `RSET-1.0.0`:

1. **Giữ đủ sáu dòng raw.** `R01` và `R04` là hai phiên bản của L101, không tự động được gọi là lỗi nguồn.
2. **Chọn năm khóa hiện hành.** L101 lấy R04 vì phiên bản 2 mới hơn; R01 được giữ làm lịch sử nhưng không cộng vào KPI hiện hành. L102–L105 mỗi dòng có một phiên bản.
3. **Chuẩn hóa và kiểm tra.** `R04` có mã `HN01`, trạng thái `PAID`, số tiền hợp lệ; `R02` tương tự. `R03` hợp lệ nhưng đã hủy. `R05` thiếu cửa hàng bắt buộc; `R06` có tiền gộp âm: cả hai đi vào quarantine.
4. **Tính doanh thu từ ba dòng hợp lệ.** L101: `1.200.000 − 200.000 = 1.000.000 VND`; L102: `800.000 − 0 = 800.000 VND`; L103: `CANCELLED` đóng góp **0 VND**.

| `line_id` | Dòng raw được chọn | Trạng thái xử lý | `store_id` | Doanh thu thuần (VND) | Truy vết/ngoại lệ |
| --- | --- | --- | --- | ---: | --- |
| L101 | R04 | ACCEPTED | HN01 | 1.000.000 | `R01` là bản cũ đã được thay thế |
| L102 | R02 | ACCEPTED | HCM01 | 800.000 | Áp `CLN-02` đến `CLN-06` |
| L103 | R03 | ACCEPTED | HCM01 | 0 | Đơn hủy vẫn có dấu vết trong bảng sạch |
| L104 | R05 | QUARANTINED | Trống | *Không tính* | `STORE_MISSING` |
| L105 | R06 | QUARANTINED | HN01 | *Không tính* | `AMOUNT_INVALID` |

**Kết quả của cửa sổ minh họa:** 6 dòng raw → 5 khóa nghiệp vụ hiện hành → 3 dòng hợp lệ + 2 dòng cách ly. Trong 3 dòng hợp lệ có 2 dòng `PAID`, 1 dòng `CANCELLED`; **doanh thu thuần được công nhận cho báo cáo mẫu là 1.800.000 VND**. Tổng tiền của các dòng bị cách ly không được tùy tiện gán vào kết quả. Việc công bố KPI khi còn bản ghi lỗi cần chính sách chất lượng và chấp thuận phù hợp: trong thực tế có thể phải đánh dấu dữ liệu chưa hoàn tất hoặc chặn công bố.

### 5.1. Minh họa SQL chuẩn hóa, chọn phiên bản và giữ khóa truy vết

Ví dụ sau dùng cú pháp **GoogleSQL (BigQuery)** trên bảng giả định `raw_order_lines`. Bảng raw có thêm `source_system`, `tenant_id`, `order_at` kiểu timestamp, `ingested_at`, `source_updated_at`, `version_no`, `raw_event_id`; dữ liệu tiền là chuỗi chưa có dấu ngăn cách. Ví dụ **giả định** mỗi khóa `(source_system, tenant_id, line_id, version_no)` chỉ có một payload hợp lệ; trường hợp xung đột cùng phiên bản phải được kiểm tra, cách ly **trước** truy vấn này. Danh mục cửa hàng hợp lệ cũng cần được kiểm tra ở bước chất lượng riêng.

```sql
WITH selected_version AS (
  SELECT * EXCEPT(row_number)
  FROM (
    SELECT
      r.*,
      ROW_NUMBER() OVER (
        PARTITION BY source_system, tenant_id, line_id
        ORDER BY version_no DESC, source_updated_at DESC,
                 ingested_at DESC, raw_event_id DESC
      ) AS row_number
    FROM raw_order_lines AS r
    WHERE source_updated_at < TIMESTAMP '2026-11-06 01:00:00+00'
  )
  WHERE row_number = 1
),
normalized AS (
  SELECT
    raw_event_id, source_system, tenant_id, line_id,
    DATE(order_at, 'Asia/Ho_Chi_Minh') AS business_date,
    NULLIF(UPPER(TRIM(store_raw)), '') AS store_id,
    CASE
      WHEN UPPER(TRIM(status_raw)) IN ('PAID', 'CANCELLED')
        THEN UPPER(TRIM(status_raw))
      ELSE NULL
    END AS order_status,
    SAFE_CAST(gross_text AS NUMERIC) AS gross_vnd,
    SAFE_CAST(refund_text AS NUMERIC) AS refund_vnd
  FROM selected_version
),
classified AS (
  SELECT *,
    CASE
      WHEN store_id IS NULL THEN 'STORE_MISSING'
      WHEN order_status IS NULL THEN 'STATUS_UNKNOWN'
      WHEN gross_vnd IS NULL OR refund_vnd IS NULL THEN 'AMOUNT_PARSE_ERROR'
      WHEN gross_vnd < 0 OR refund_vnd < 0
        OR refund_vnd > gross_vnd THEN 'AMOUNT_INVALID'
      ELSE NULL
    END AS reject_reason
  FROM normalized
)
SELECT
  source_system, tenant_id, line_id, raw_event_id,
  business_date, store_id, order_status,
  gross_vnd, refund_vnd,
  CASE WHEN order_status = 'PAID'
       THEN gross_vnd - refund_vnd
       ELSE 0
  END AS net_revenue_vnd,
  'RSET-1.0.0' AS rule_set_version,
  'RUN-001' AS run_id
FROM classified
WHERE reject_reason IS NULL;
```

Truy vấn trên **chỉ minh họa nhánh ACCEPTED**. Hệ thống thực tế còn phải **ghi nhánh `reject_reason IS NOT NULL`** kèm raw ID, mã lỗi, thời gian và lần chạy vào bảng quarantine. Không được chạy một lệnh `DELETE` để xóa dữ liệu nguồn bị lỗi. Với dữ liệu nhiều tiền tệ, mã cửa hàng thay đổi theo thời gian hoặc chính sách hoàn tiền phức tạp, cần bổ sung quy tắc và các phép nối tương ứng trước khi dùng SQL này trên dữ liệu thật.

### 5.2. Bảng ghi nhận việc xử lý ngoại lệ

Một bản ghi quarantine có thể chứa:

| Trường | Mẫu giá trị | Tác dụng |
| --- | --- | --- |
| `run_id` | `RUN-001` | Xác định lần xử lý phát hiện lỗi |
| `raw_event_id`, `line_id` | `R05`, `L104` | Truy về dữ liệu gốc và khóa nghiệp vụ |
| `rule_set_version`, `rule_id` | `RSET-1.0.0`, `CLN-02` | Xác định điều kiện kiểm tra bị vi phạm |
| `issue_code` | `STORE_MISSING` | Thống kê và điều phối sửa lỗi |
| `observed_value` | Trống | Bằng chứng lỗi; cần che thông tin nhạy cảm nếu có |
| `detected_at`, `resolution_status` | Thời điểm phát hiện, `OPEN` | Theo dõi hạn xử lý và tình trạng |
| `resolution_note`, `resolved_by` | Mã cửa hàng được xác nhận lại từ nguồn | Giải thích cách sửa với người có thẩm quyền |

Việc sửa nên đi qua **hệ thống nguồn** khi có thể. Nếu cần ánh xạ ngoại lệ ngay ở tầng BI, phải ghi rõ quy tắc đã duyệt, ngày hiệu lực và lần tái xử lý; không sửa trực tiếp số trong bảng mart mà mất dấu nguồn.

## 6. Bảo toàn lineage từ dòng dữ liệu đến ô chỉ số

Để giải thích **1.000.000 VND của L101**, nhóm BI cần nối được một chuỗi bằng chứng:

```mermaid
flowchart LR
    R["Raw R01: L101 v1, hoàn 100.000"] --> S["Lịch sử phiên bản L101"]
    N["Raw R04: L101 v2, hoàn 200.000"] --> S
    S --> V["CLN-01 chọn R04 theo bản nguồn mới nhất"]
    V --> C["CLN-02 đến CLN-05: chuẩn hóa và kiểm tra"]
    C --> K["CLN-06: 1.200.000 - 200.000 = 1.000.000"]
    K --> F["Fact L101, raw_event_id R04, RSET-1.0.0, RUN-001"]
    F --> M["Mart doanh thu theo cửa hàng/kỳ"]
    M --> D["Dashboard BI"]
```

Khi người dùng đặt câu hỏi về một số trên dashboard, đường truy vết đi ngược từ **ô chỉ số + bộ lọc/kỳ báo cáo**, về các **dòng fact tham gia tổng hợp**, rồi đến **raw ID** và **các quy tắc áp dụng**. Các số tổng hợp có thể do hàng triệu dòng đóng góp; vì vậy thực tế thường lưu lineage theo **công thức/quan hệ** cùng khóa truy xuất để chọn tập dòng khi cần, thay vì liệt kê mọi raw ID ngay trong dashboard.

### 6.1. Metadata tối thiểu để truy vết và tái hiện

| Loại metadata | Trường gợi ý | Lý do cần |
| --- | --- | --- |
| Nguồn gốc | `source_system`, `source_object`, `raw_event_id`, `source_batch_id` | Biết dữ liệu đến từ đâu và bản nào |
| Khóa và thời gian | `tenant_id`, `line_id`, `source_updated_at`, `ingested_at`, `business_date` | Phân biệt thay đổi nguồn với thời gian nghiệp vụ |
| Quy tắc | `rule_id`, `rule_set_version`, `effective_from` | Chỉ ra định nghĩa và thời điểm hiệu lực |
| Mã xử lý | `code_version` hoặc commit/tag bất biến, tham số chạy | Tái hiện logic được triển khai, không chỉ mô tả |
| Lần chạy | `run_id`, `window_start`, `window_end`, `started_at`, `completed_at` | Xác định lần xử lý và phạm vi dữ liệu |
| Kết quả | `target_table`, `target_key`, `status`, `reject_reason` | Lần theo bản ghi thành công hoặc bị cách ly |
| Kiểm soát | Số dòng nhận, chọn, hợp lệ, lỗi; tổng tiền; nguồn đã chốt đến đâu | Đối soát và phát hiện mất/nhân dữ liệu |

Có thể bổ sung `input_hash`, `output_hash` để phát hiện thay đổi payload, nhưng hash **không tự chứng minh dữ liệu đúng** và không thay thế khóa định danh, kiểm soát truy cập hoặc đối soát nghiệp vụ. Nếu cần tái hiện chính xác theo lịch sử, phải bảo đảm vẫn còn dữ liệu/ảnh chụp nguồn, phiên bản quy tắc, mã chạy và các bảng ánh xạ có hiệu lực lúc đó.

### 6.2. Quy tắc thay đổi theo thời gian cần chính sách versioning

Giả sử tháng 12, doanh nghiệp sửa chính sách phân bổ hoàn tiền. Có hai cách quản lý lịch sử:

- **Tái trình bày (*restatement*):** chạy lại dữ liệu kỳ cũ với bộ quy tắc mới, ghi phiên bản KPI và thời điểm tái xử lý; có thể làm thay đổi dashboard lịch sử, cần công bố rõ.
- **Giữ phiên bản theo kỳ hiệu lực:** số liệu cũ tiếp tục dùng định nghĩa cũ, dữ liệu kỳ mới dùng định nghĩa mới; khi so sánh nhiều kỳ cần giải thích tính không hoàn toàn tương đương.

Quyết định thuộc chủ sở hữu KPI và bộ phận nghiệp vụ. Dù chọn phương án nào, không ghi đè lịch sử không có dấu vết. Với một số chỉ số tài chính, yêu cầu quản trị và quy định có thể khác; không tự áp quy tắc báo cáo quản trị sang sổ kế toán.

## 7. Nhật ký chạy và đối soát: biến khả năng truy vết thành bằng chứng

Một bản **run manifest** cho ví dụ L101–L105 có thể là:

| Trường kiểm soát | Giá trị minh họa |
| --- | --- |
| `run_id` | `RUN-001` |
| `source_window_end` | 06/11/2026 08:00, Asia/Ho_Chi_Minh |
| `rule_set_version` | `RSET-1.0.0` |
| Số dòng raw nhận | 6 |
| Số khóa nghiệp vụ hiện hành | 5 |
| Phiên bản cũ không được tính hiện hành | 1 (R01) |
| Dòng sạch đạt kiểm tra | 3 |
| Dòng cách ly | 2 (R05, R06) |
| Dòng `PAID` hợp lệ | 2 |
| Dòng `CANCELLED` hợp lệ | 1 |
| Tổng tiền gộp dòng `PAID` hợp lệ | 2.000.000 VND |
| Tổng hoàn của dòng `PAID` hợp lệ | 200.000 VND |
| Doanh thu thuần dùng cho báo cáo mẫu | **1.800.000 VND** |

Ba đối soát độc lập cần kiểm tra:

1. **Bảo toàn số dòng qua từng nhánh:** `6 raw = 1 bản cũ + 5 bản hiện hành`; `5 hiện hành = 3 ACCEPTED + 2 QUARANTINED`. Không được chỉ so số dòng đầu và cuối rồi gọi phần chênh là “đã làm sạch”.
2. **Bảo toàn khóa:** một `line_id` hiện hành xuất hiện tối đa một lần ở bảng clean trong cùng tenant/phạm vi; hai phiên bản R01/R04 của L101 không cùng tham gia KPI. Các khóa bị cách ly phải có dòng giải thích trong quarantine.
3. **Đối soát tiền sau khi áp quy tắc:** `2.000.000 gross_PAID − 200.000 refund_PAID = 1.800.000 net_PAID`; doanh thu của dòng `CANCELLED` bằng 0 theo định nghĩa, số dòng bị cách ly không được cộng thêm.

Các đẳng thức này phụ thuộc **định nghĩa và phạm vi** của ví dụ; không phải mọi pipeline đều có số dòng raw bằng một phiên bản cũ cộng số khóa hiện hành, chẳng hạn khi có sự kiện xóa, join nhiều–nhiều, nhiều trạng thái, hoặc nạp phân đoạn chưa đầy đủ. Khi ấy phải thiết kế phương trình kiểm soát thích hợp cho từng bước.

### 7.1. Những câu hỏi kiểm tra khi làm dashboard

| Tình huống | Câu hỏi truy vết | Bằng chứng cần xem |
| --- | --- | --- |
| Doanh thu cửa hàng giảm bất ngờ | Có bản ghi nào mới bị quarantine, hoặc phiên bản nguồn sửa số tiền? | Danh sách issue code theo ngày, raw version, delta giữa lần chạy |
| Một đơn xuất hiện hai lần | Bảng fact có đúng grain, khóa và phiên bản hiện hành không? | Khóa nghiệp vụ, `raw_event_id`, kiểm tra uniqueness và join |
| Excel và Power BI khác số | Hai bên có cùng kỳ, bộ lọc, phiên bản KPI và thời điểm dữ liệu? | Metadata KPI, `data_as_of`, rule version, nguồn fact |
| Báo cáo cũ đổi số sau chạy lại | Có dữ liệu đến muộn, quy tắc mới hoặc bảng ánh xạ lịch sử bị sửa? | Watermark, manifest, thay đổi rule/map, log rerun |
| Một dòng sai mã cửa hàng | Giá trị gốc là gì, ai duyệt ánh xạ, hiệu lực từ khi nào? | Raw event, mapping version, người phê duyệt |

Khi bảng sạch được dùng nhiều nơi, nên để Excel/Power BI/Tableau/Looker đọc từ một **lớp KPI hoặc bảng dữ liệu đã kiểm soát**, giảm nguy cơ mỗi công cụ tự áp bộ quy tắc làm sạch khác nhau. Nếu vẫn phải biến đổi trong Power Query hoặc công cụ BI, phải ghi nhận **Applied Steps**, công thức, phiên bản tệp, nguồn dữ liệu và người phụ trách như một phần của lineage; phép biến đổi ở tầng hiển thị cũng có thể làm sai số liệu.

## 8. Vận hành an toàn: chạy lại, kiểm soát thay đổi và bảo mật

Một quy trình làm sạch có khả năng truy vết nên có các nguyên tắc:

- **Idempotency:** cùng dữ liệu nguồn, cùng quy tắc, cùng mốc chốt và tham số phải cho cùng kết quả; chạy lại không nhân dòng. Dùng upsert/merge theo khóa và quản lý các phiên bản nguồn.
- **Atomicity khi phát hành:** chỉ thay bảng phục vụ báo cáo sau khi tất cả kiểm tra bắt buộc đã đạt, hoặc sử dụng cơ chế đổi phiên bản/bảng đích nguyên tử. Nếu đợt chạy dở, giữ bản báo cáo đã xác minh gần nhất và hiển thị thời điểm dữ liệu đúng theo chính sách.
- **Lịch cập nhật rõ:** ghi nhận độ mới theo nguồn, số bản ghi bị cách ly, tỷ lệ lỗi và người nhận cảnh báo. Nếu số liệu thiếu bản ghi trọng yếu, không mặc định báo cáo đã đầy đủ.
- **Kiểm soát thay đổi:** rule/catalog, mã chương trình, bảng mapping và KPI cần review, phê duyệt, ngày hiệu lực và khả năng quay lại phiên bản trước khi cần.
- **Bảo mật và tối thiểu hóa:** người xem dashboard chỉ nhận dữ liệu cần thiết; bảng raw và quarantine chứa dữ liệu nhạy cảm cần hạn chế truy cập, tránh đưa giá trị bí mật vào log.

Đối với dữ liệu đến muộn, checkpoint và watermark phải phân biệt **ngày nghiệp vụ** với **ngày nạp**. Nếu L101 được cập nhật khoản hoàn sau khi báo cáo cũ đã công bố, luồng phải nhận diện kỳ báo cáo bị ảnh hưởng, tính lại phần cần thiết và ghi dấu lần chạy đã thay đổi con số. Không âm thầm coi bản mới là giao dịch bán mới.

### 8.1. Checklist nghiệm thu trước khi công bố số liệu

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| Danh mục quy tắc | Mỗi phép biến đổi có ID, đầu vào/đầu ra, phiên bản, hiệu lực và cách xử lý ngoại lệ |
| Nguồn và khóa | Mọi dòng clean có thể truy về raw; khóa hiện hành duy nhất theo grain và tenant |
| Tái hiện | Cùng raw snapshot, mapping, mã xử lý và rule version tái tạo được kết quả |
| Chất lượng | Null, parse lỗi, giá trị ngoài phạm vi, khóa chiều thiếu được ghi nhận và có chính sách xử lý |
| Đối soát | Số dòng qua từng nhánh và tổng tiền theo định nghĩa đều giải thích được |
| Thay đổi lịch sử | Bản cập nhật, dữ liệu muộn, thay đổi rule được gắn run ID và lý do điều chỉnh |
| Công bố | Có `data_as_of`, `last_successful_refresh`, trạng thái đợt và người chịu trách nhiệm |
| Quyền truy cập | Dữ liệu cá nhân không cần thiết bị hạn chế; raw và quarantine có kiểm soát truy cập |

## 9. Bài thực hành và tự đối chiếu

**Tình huống độc lập:** Nhóm BI nhận năm dòng thô từ một nguồn bán hàng, trong đó mỗi dòng có mã `raw_id`, khóa `line_id`, `version_no`, `store_raw`, `status_raw`, `gross_text` và `refund_text`. Doanh thu thuần được tính cho bản hiện hành có `status=PAID`, tiền không âm, mã cửa hàng bắt buộc; bản `CANCELLED` hợp lệ đóng góp 0. Mỗi `line_id` là một dòng bán, các phiên bản được đánh số tăng dần; tất cả thuộc cùng tenant và đã ở trong mốc dữ liệu chốt.

| Raw ID | `line_id` | Version | Cửa hàng | Trạng thái | Tiền gộp (VND) | Hoàn (VND) |
| --- | --- | ---: | --- | --- | ---: | ---: |
| A | K201 | 1 | `HN01` | `PAID` | 500.000 | 0 |
| B | K202 | 1 | `HCM01` | `paid` | 400.000 | 50.000 |
| C | K201 | 2 | `HN01` | `PAID` | 500.000 | 100.000 |
| D | K203 | 1 | *(trống)* | `PAID` | 200.000 | 0 |
| E | K204 | 1 | `HN01` | `CANCELLED` | 300.000 | 0 |

Hãy thực hiện các nhiệm vụ:

1. Viết ít nhất **năm quy tắc** với mã, đầu vào, phép xử lý, điều kiện lỗi và thứ tự áp dụng.
2. Xác định bản hiện hành của từng `line_id`, dòng nào được nhận và dòng nào đi quarantine; giữ raw ID để truy vết.
3. Tính tổng doanh thu thuần của dữ liệu hợp lệ, số dòng raw, số khóa hiện hành, số dòng sạch và số dòng cách ly.
4. Thiết kế một bản ghi lineage cho K201 gồm raw ID được chọn, raw ID cũ, bộ quy tắc và run ID minh họa.
5. Nêu các kiểm tra cần chạy nếu ngày mai nguồn gửi phiên bản 3 của K201 hoặc nghiệp vụ thay đổi định nghĩa hoàn tiền.

**Tự đối chiếu sau khi làm:**

- Chọn C (K201 phiên bản 2) thay A (phiên bản 1); giữ A trong lịch sử raw. B (K202) được chuẩn hóa `paid` thành `PAID`; D (K203) bị cách ly vì thiếu cửa hàng; E (K204) hợp lệ nhưng `CANCELLED`, nên doanh thu bằng 0.
- `K201 = 500.000 − 100.000 = 400.000 VND`; `K202 = 400.000 − 50.000 = 350.000 VND`; tổng doanh thu thuần hợp lệ là **750.000 VND**.
- Đối soát: **5 dòng raw = 1 phiên bản cũ + 4 khóa hiện hành**; **4 khóa hiện hành = 3 dòng hợp lệ + 1 dòng cách ly**.
- Lineage của K201 cần chỉ tới raw C, lịch sử A, bộ quy tắc và lần chạy cụ thể. Nếu có phiên bản 3, phải cập nhật cùng khóa hiện hành, giữ lịch sử phiên bản, ghi lại run ID và đối soát phần thay đổi; nếu đổi quy tắc hoàn tiền, cần quyết định tái trình bày hay hiệu lực từ kỳ mới trước khi chạy lại.

**Ghi nhớ:** Làm sạch dữ liệu BI đạt yêu cầu khi **mọi thay đổi đều có quy tắc rõ ràng, mọi bản ghi loại trừ đều có lý do, và mọi số liệu tổng hợp đều có thể lần về nguồn, phiên bản và lần chạy đã tạo ra nó**. Nhờ đó, việc kiểm tra và cập nhật báo cáo kinh doanh trở thành quy trình có thể kiểm chứng thay vì phụ thuộc vào trí nhớ của người xử lý.
