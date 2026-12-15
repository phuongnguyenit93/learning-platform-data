# Thiết kế dữ liệu để phân biệt chưa biết, không áp dụng và chưa được cung cấp

> **Chương:** NULL và phép so sánh  
> **Module:** `DATABASE_FUNDAMENTALS` — học về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, khóa, ràng buộc toàn vẹn, SQL, giao dịch, chỉ mục, kết nối và vận hành dữ liệu.  
> **Bài toán xuyên suốt:** Cửa hàng trực tuyến nhận yêu cầu xuất hóa đơn, cần phân biệt mã số thuế doanh nghiệp *đã biết*, *chưa xác định được*, *chưa được cung cấp* và *không áp dụng*.

Một cơ sở dữ liệu có thể lưu một ô trống bằng giá trị SQL `NULL`. Nhưng “ô trống” không trả lời được **vì sao** dữ liệu vắng mặt. Chẳng hạn, mã số thuế doanh nghiệp của một yêu cầu hóa đơn có thể trống vì khách chưa nhập, nhân viên đã tra cứu nhưng chưa xác định được, hoặc yêu cầu đó dành cho cá nhân nên hoàn toàn không cần thông tin doanh nghiệp.

Ba trường hợp này cần những cách xử lý khác nhau:

- **Chưa biết:** thông tin có ý nghĩa nhưng hiện không xác định được; có thể cần xác minh.
- **Chưa được cung cấp:** thông tin có ý nghĩa nhưng chưa nhận được từ nguồn có trách nhiệm cung cấp; có thể cần yêu cầu bổ sung.
- **Không áp dụng:** thông tin không có ý nghĩa trong trường hợp đó; không nên yêu cầu cung cấp.

SQL `NULL` không tự mã hóa đủ ba ý nghĩa này. Thiết kế dữ liệu phải thể hiện được sự khác nhau bằng **cấu trúc, quy tắc hoặc trạng thái rõ ràng**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa giới hạn của `NULL` trong SQL và tại sao không nên mặc định nó là số 0, chuỗi rỗng hoặc một trạng thái nghiệp vụ.
2. Định nghĩa nhất quán các trạng thái **chưa biết**, **không áp dụng**, **chưa được cung cấp** theo hợp đồng dữ liệu của một hệ thống.
3. Thiết kế cột **giá trị + trạng thái** hoặc mô hình thay thế để tránh nhập nhằng.
4. Dùng `NOT NULL`, `CHECK`, `IS NULL`, `CASE`, `COUNT` và `FILTER` để bảo vệ dữ liệu và truy vấn theo đúng ý nghĩa.
5. Giải thích logic ba giá trị của SQL, bao gồm khác biệt giữa `= NULL` và `IS NULL`, ảnh hưởng đến `WHERE`, `JOIN` và tập kết quả.
6. Phân biệt **thuộc tính vắng mặt** với **thuộc tính có giá trị JSON `null`** khi trao đổi dữ liệu qua API.
7. Thiết kế thao tác cập nhật, nhập dữ liệu và báo cáo thống kê mà không làm mất lý do dữ liệu vắng mặt.
8. Nhận diện lúc nào cần giữ lại nguồn gốc, lịch sử, mức độ xác minh và chính sách bảo vệ dữ liệu.

## 2. Ba trạng thái nghiệp vụ phải được định nghĩa rõ

Trước khi chọn kiểu SQL, nhóm phát triển cần **thỏa thuận về ngữ nghĩa** của mỗi trạng thái.

| Trạng thái | Định nghĩa trong ví dụ | Tình huống | Hành động có thể cần |
|---|---|---|---|
| **Chưa biết** — `unknown` | Trường có áp dụng; hệ thống hoặc người vận hành đã cố xác định nhưng chưa có giá trị đáng tin cậy. | Mã số thuế doanh nghiệp đang chờ xác minh qua nguồn có thẩm quyền. | Kiểm tra/đối soát; ghi rõ nguồn và thời điểm xem xét. |
| **Chưa được cung cấp** — `not_provided` | Trường có áp dụng nhưng hệ thống chưa nhận giá trị từ nguồn cần cung cấp. | Khách chọn yêu cầu hóa đơn doanh nghiệp nhưng để trống mã số thuế. | Yêu cầu bổ sung khi quy trình cần; không tự suy diễn giá trị. |
| **Không áp dụng** — `not_applicable` | Theo quy tắc nghiệp vụ, trường không có ý nghĩa cho trường hợp này. | Yêu cầu hóa đơn cá nhân không dùng trường mã số thuế **doanh nghiệp** trong mô hình bài học. | Bỏ qua bước yêu cầu; không tính là dữ liệu thiếu. |
| **Đã biết** — `known` | Có một giá trị đã được ghi nhận theo tiêu chí của hệ thống. | Mã số thuế đã nhận dưới dạng chuỗi. | Có thể sử dụng nếu đạt thêm các kiểm tra bắt buộc. |

**Quan trọng về cách đặt tên:** Đây là **quy ước cho bài toán ví dụ**, không phải định nghĩa bắt buộc cho mọi ngành. Đội ngũ phải xác định ranh giới giữa `unknown` và `not_provided`. Nếu chưa có bất kỳ dữ kiện nào về việc đã tra cứu, không được tự khẳng định “đã cố xác minh nhưng chưa biết”. Nếu khách không gửi giá trị, cũng không được tự suy ra họ **từ chối** cung cấp hay có ý định che giấu.

“Đã biết” cũng **khác** với “đã được xác minh chính thức”. Nếu ứng dụng cần kiểm chứng với một cơ quan hoặc đối tác, nên có thêm quy trình/trạng thái **xác minh**, thay vì dùng `known` để ngầm cam kết rằng thông tin luôn đúng.

### Một ví dụ với bốn yêu cầu

Cửa hàng giả định nhận bốn yêu cầu xuất hóa đơn:

| Yêu cầu | Loại yêu cầu | Mã số thuế doanh nghiệp | Trạng thái |
|---|---|---|---|
| `R101` | Doanh nghiệp | `0301234567` | `known` |
| `R102` | Doanh nghiệp | Chưa xác định sau bước kiểm tra | `unknown` |
| `R103` | Doanh nghiệp | Khách chưa nhập | `not_provided` |
| `R104` | Cá nhân | Không dùng trường này | `not_applicable` |

Ba dòng cuối **đều không có mã số thuế để lưu vào cột giá trị**, nhưng không nên được xử lý giống nhau. Trong ví dụ, quy tắc “yêu cầu cá nhân không cần mã số thuế doanh nghiệp” là một quyết định của phạm vi bài học; không dùng ví dụ này để kết luận về nghĩa vụ hóa đơn hoặc thuế của mọi cá nhân theo luật thực tế.

## 3. SQL `NULL` diễn đạt được gì và không diễn đạt được gì?

Trong mô hình quan hệ SQL, `NULL` thường đại diện cho **thiếu hoặc không xác định một giá trị**; tùy miền và quy ước, nó có thể xuất hiện ở trường không áp dụng hoặc chưa được cung cấp.

Ví dụ:

```sql
CREATE TABLE incomplete_requests (
    request_id BIGINT PRIMARY KEY,
    company_tax_code TEXT
);

INSERT INTO incomplete_requests (request_id, company_tax_code)
VALUES
    (101, '0301234567'),
    (102, NULL),
    (103, NULL),
    (104, NULL);
```

Cơ sở dữ liệu biết dòng `102`, `103` và `104` đều có `company_tax_code IS NULL`. Nhưng **không có dữ liệu nào** trong lược đồ trên nói được dòng nào cần đi xác minh, dòng nào cần hỏi khách và dòng nào không áp dụng.

**Không thể suy ra lý do `NULL` chỉ từ kiểu dữ liệu `TEXT` hoặc từ chính `NULL`.** Ngay cả khi có thể lấy lý do từ một bảng khác (chẳng hạn loại hóa đơn), cần viết rõ quy tắc suy ra và bảo đảm dữ liệu liên quan nhất quán.

### `NULL` khác các giá trị giả thay thế

| Cách lưu | Rủi ro khi dùng thay cho dữ liệu vắng mặt |
|---|---|
| `NULL` | Không chứa lý do thiếu, nhưng diễn đạt đúng rằng không có giá trị để sử dụng. |
| `''` (chuỗi rỗng) | Vẫn là một chuỗi; có thể vượt qua kiểm tra chỉ dựa vào `IS NOT NULL`. |
| `'N/A'` | Chuỗi thông thường, có thể bị coi là mã hợp lệ hoặc làm sai thống kê. |
| `'UNKNOWN'` trong cột mã | Trộn mã định danh thật với mã giả, phá hợp đồng kiểu/giá trị. |
| `'0000000000'` | Có hình dạng mã thật; dễ trùng, dễ bị gửi cho hệ thống đối tác. |
| `0` trong cột tiền/số lượng | Biến “chưa biết” thành “giá trị bằng không”, làm sai tổng hợp. |
| `DATE '1900-01-01'` trong cột ngày | Dễ bị hiểu là ngày thật, làm sai tuổi, thời gian và thống kê. |

Chọn một **giá trị sentinel** chỉ hợp lý khi nó là phần chính thức của miền dữ liệu được quy định, không thể nhầm với giá trị thật và mọi thành phần tích hợp đều biết quy tắc ấy. Đối với phần lớn trường nghiệp vụ, cách dễ kiểm soát hơn là dùng giá trị có kiểu đúng và một trạng thái riêng.

## 4. Mẫu thiết kế chính: giá trị có thể `NULL` + trạng thái bắt buộc

Một cách triển khai rõ ràng là lưu **hai thông tin độc lập nhưng có ràng buộc tương thích**:

1. `company_tax_code`: giá trị thực, dùng `TEXT` vì mã là định danh, không dùng phép tính số học.
2. `company_tax_code_state`: lý do/tình trạng có hoặc không có giá trị.

```mermaid
flowchart TD
    A["Yêu cầu có dùng mã số thuế doanh nghiệp?"] -->|Không| NA["not_applicable<br/>value = NULL"]
    A -->|Có| B{"Đã có giá trị đạt điều kiện lưu?"}
    B -->|Có| K["known<br/>value = mã thật"]
    B -->|Chưa| C{"Nguồn đã cung cấp<br/>giá trị hay chưa?"}
    C -->|"Chưa cung cấp"| NP["not_provided<br/>value = NULL"]
    C -->|"Đã thử xác minh<br/>nhưng chưa xác định"| U["unknown<br/>value = NULL"]
```

Sơ đồ thể hiện **quy tắc phân loại mẫu**, không ngụ ý ứng dụng có thể luôn biết “đã thử xác minh” chỉ nhờ payload. Nếu chưa đủ thông tin để phân loại, hệ thống cần hỏi rõ hoặc có một trạng thái quy trình khác như `unclassified` trong mô hình thực tế; đừng tự ghi sai `unknown` hay `not_provided` cho thuận tiện.

### 4.1. Tạo lược đồ PostgreSQL có ràng buộc

Đoạn mã sau dành cho một **database thử nghiệm** và có thể chạy độc lập:

```sql
CREATE TABLE invoice_requests (
    request_id BIGINT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    invoice_kind TEXT NOT NULL
        CHECK (invoice_kind IN ('personal', 'business')),

    company_tax_code TEXT,
    company_tax_code_state TEXT NOT NULL
        CHECK (company_tax_code_state IN (
            'known', 'unknown', 'not_provided', 'not_applicable'
        )),

    state_recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT ck_invoice_tax_code_consistency CHECK (
        (
            invoice_kind = 'personal'
            AND company_tax_code_state = 'not_applicable'
            AND company_tax_code IS NULL
        )
        OR
        (
            invoice_kind = 'business'
            AND (
                (
                    company_tax_code_state = 'known'
                    AND company_tax_code IS NOT NULL
                    AND char_length(btrim(company_tax_code)) BETWEEN 1 AND 40
                    AND company_tax_code = btrim(company_tax_code)
                )
                OR
                (
                    company_tax_code_state IN ('unknown', 'not_provided')
                    AND company_tax_code IS NULL
                )
            )
        )
    )
);
```

Điều kiện kiểm tra trong ví dụ được chọn để đảm bảo:

- Nếu `invoice_kind = 'personal'`, trạng thái bắt buộc là `not_applicable` và giá trị phải `NULL`.
- Nếu `invoice_kind = 'business'` và trạng thái `known`, phải có mã không rỗng, không chỉ gồm khoảng trắng, độ dài trong phạm vi minh họa.
- Nếu `invoice_kind = 'business'` với `unknown` hoặc `not_provided`, cột mã phải `NULL`.
- Không cho một bản ghi vừa có mã thật vừa bị gắn nhãn “không được cung cấp”.

Độ dài `1..40` chỉ là **giới hạn minh họa**, chưa phải bộ quy tắc xác thực mã số thuế thực tế. Nếu cần kiểm tra tính hợp lệ theo quốc gia/đơn vị cấp mã, nên xây một chức năng xác thực riêng.

Ở đây, `NOT NULL` được dùng cho cả `invoice_kind` và `company_tax_code_state` để tránh ràng buộc `CHECK` rơi vào kết quả `UNKNOWN` do thiếu trạng thái.

### 4.2. Nạp dữ liệu mẫu

```sql
INSERT INTO invoice_requests
    (request_id, customer_id, invoice_kind,
     company_tax_code, company_tax_code_state)
VALUES
    (101, 'C101', 'business', '0301234567', 'known'),
    (102, 'C102', 'business', NULL, 'unknown'),
    (103, 'C103', 'business', NULL, 'not_provided'),
    (104, 'C104', 'personal', NULL, 'not_applicable');
```

Sau khi nạp, truy vấn cả hai cột cho thấy rõ lý do:

```sql
SELECT
    request_id,
    invoice_kind,
    company_tax_code,
    company_tax_code_state
FROM invoice_requests
ORDER BY request_id;
```

| request_id | invoice_kind | company_tax_code | company_tax_code_state |
|---|---|---|---|
| 101 | business | 0301234567 | known |
| 102 | business | `NULL` | unknown |
| 103 | business | `NULL` | not_provided |
| 104 | personal | `NULL` | not_applicable |

Các kết quả này đều được xác định bằng chính dữ liệu lưu trữ, không phải do suy đoán từ một ô trống.

## 5. Quy tắc nghiệp vụ và vòng đời dữ liệu

Trong ví dụ, **dữ liệu đã biết** chưa chắc là **dữ liệu đã xác minh**. Có thể cần thêm `verification_state` hoặc nhật ký kiểm tra bên cạnh `company_tax_code_state` nếu mã bắt buộc xác minh trước khi xuất hóa đơn.

Một tập quy tắc vận hành hợp lý:

| Trạng thái hiện tại | Sự kiện | Trạng thái dự kiến | Giải thích |
|---|---|---|---|
| `not_provided` | Khách gửi mã hợp lệ theo quy tắc nhập | `known` | Đã nhận giá trị. |
| `not_provided` | Khách chưa gửi nhưng nhân viên thử tra cứu, chưa tìm được giá trị tin cậy | `unknown` | Đã có hoạt động tìm hiểu nhưng vẫn chưa biết. |
| `unknown` | Nhận được giá trị đủ điều kiện lưu | `known` | Không còn thiếu giá trị. |
| `known` | Phát hiện giá trị cũ sai và chưa xác định được mã đúng | `unknown` | Trạng thái có thể quay lại thiếu giá trị. |
| `business / not_provided` | Đổi loại yêu cầu sang `personal` | `not_applicable` | Điều kiện áp dụng của trường thay đổi. |

**Không tồn tại một thứ tự tăng tiến bắt buộc** giữa các trạng thái. Cập nhật trạng thái phải đi cùng giá trị và điều kiện nghiệp vụ, không chỉ thay một chuỗi nhãn.

Ví dụ khi `R103` nhận được mã do khách bổ sung:

```sql
BEGIN;

UPDATE invoice_requests
SET company_tax_code = '0317654321',
    company_tax_code_state = 'known',
    state_recorded_at = now()
WHERE request_id = 103
  AND invoice_kind = 'business'
  AND company_tax_code_state = 'not_provided'
RETURNING request_id, company_tax_code, company_tax_code_state;

-- Ứng dụng phải kiểm tra đã cập nhật đúng một dòng.
-- Nếu không thỏa điều kiện chuyển trạng thái, ROLLBACK.
-- Nếu nghiệp vụ yêu cầu, ghi audit event trong cùng transaction.

COMMIT;
```

Vì `UPDATE` ghi cả **giá trị** và **trạng thái** trong cùng một transaction, người đọc không nhìn thấy một trạng thái trung gian đã commit kiểu “known nhưng mã vẫn NULL”. Điều kiện `WHERE` còn giúp tránh cập nhật ngoài ý muốn nếu yêu cầu đã thay đổi bởi giao dịch khác.

Khi quy trình phức tạp hoặc cần giải thích dữ liệu cho khách, có thể giữ thêm **nguồn thông tin**, **thời điểm ghi nhận**, **người thay đổi** và **nhật ký chuyển trạng thái**, đồng thời kiểm soát quyền truy cập vào dữ liệu cá nhân. Lịch sử cần được lưu theo chính sách lưu giữ phù hợp, không tự động giữ vô hạn.

## 6. Một giá trị `NULL` không cho phép truy vấn suy ra lý do thiếu

Xét:

```sql
SELECT request_id
FROM invoice_requests
WHERE company_tax_code IS NULL
ORDER BY request_id;
```

Kết quả là `102`, `103`, `104`. Truy vấn đúng khi câu hỏi là **“những dòng nào không có mã thực?”**, nhưng sai khi mục tiêu là **“những yêu cầu doanh nghiệp cần nhắc khách bổ sung?”**.

Truy vấn theo mục đích:

```sql
-- Cần nhắc khách cung cấp:
SELECT request_id
FROM invoice_requests
WHERE invoice_kind = 'business'
  AND company_tax_code_state = 'not_provided';

-- Đang cần kiểm tra/xác minh:
SELECT request_id
FROM invoice_requests
WHERE invoice_kind = 'business'
  AND company_tax_code_state = 'unknown';

-- Không yêu cầu trường mã doanh nghiệp:
SELECT request_id
FROM invoice_requests
WHERE company_tax_code_state = 'not_applicable';
```

Ba kết quả tương ứng là `103`, `102` và `104`. **Một điều kiện `IS NULL` không thay thế được mô hình trạng thái**, dù nó hoàn toàn phù hợp để kiểm tra việc thiếu giá trị vật lý.

### 6.1. Chỉ hiển thị nhãn, không biến nhãn thành mã

```sql
SELECT
    request_id,
    CASE company_tax_code_state
        WHEN 'known'          THEN company_tax_code
        WHEN 'unknown'        THEN '(đang xác minh)'
        WHEN 'not_provided'   THEN '(chưa được cung cấp)'
        WHEN 'not_applicable' THEN '(không áp dụng)'
    END AS display_tax_code
FROM invoice_requests
ORDER BY request_id;
```

`display_tax_code` là chuỗi dành cho **giao diện hoặc báo cáo dễ đọc**. Không nên ghi ngược các chuỗi như `'(chưa được cung cấp)'` vào cột `company_tax_code`, vì chúng sẽ bị hiểu nhầm là mã thật khi xuất dữ liệu hoặc tích hợp hệ thống khác.

### 6.2. `COALESCE` có thể che mất lý do thiếu

```sql
SELECT
    request_id,
    COALESCE(company_tax_code, 'N/A') AS tax_code_display
FROM invoice_requests
ORDER BY request_id;
```

Lệnh này thay cả ba `NULL` bằng cùng một chuỗi `N/A`. Nó có thể thuận tiện trong một màn hình đơn giản, nhưng **không giải quyết được bài toán nghiệp vụ** và làm mất khác biệt trong kết quả hiển thị.

Tương tự, `COALESCE(amount, 0)` chỉ thích hợp khi quy tắc tổng hợp đã xác định “thiếu” có thể được diễn giải thành 0. Với khoản hoàn tiền chưa được xác định, tự biến `NULL` thành 0 sẽ gây sai báo cáo.

## 7. Logic ba giá trị: TRUE, FALSE và UNKNOWN

SQL sử dụng **logic ba giá trị** khi có `NULL` trong nhiều phép so sánh: `TRUE`, `FALSE` và `UNKNOWN` (kết quả truy vấn thường hiển thị là `NULL`).

```sql
SELECT
    NULL::TEXT = NULL::TEXT  AS equality_result,
    NULL::TEXT <> 'ABC'     AS inequality_result,
    NULL::TEXT IS NULL      AS is_null_result;
-- equality_result   = NULL/UNKNOWN
-- inequality_result = NULL/UNKNOWN
-- is_null_result    = TRUE
```

Dù hai toán hạng đều `NULL`, `NULL = NULL` **không trả về TRUE**. Toán tử `=` không phải cách kiểm tra thiếu giá trị.

### 7.1. Một số kết quả logic cần nhớ

| Biểu thức logic SQL | Kết quả |
|---|---|
| `NOT UNKNOWN` | `UNKNOWN` |
| `TRUE AND UNKNOWN` | `UNKNOWN` |
| `FALSE AND UNKNOWN` | `FALSE` |
| `TRUE OR UNKNOWN` | `TRUE` |
| `FALSE OR UNKNOWN` | `UNKNOWN` |
| `UNKNOWN AND UNKNOWN` | `UNKNOWN` |

Khi `WHERE` lọc một tập dòng, **chỉ dòng có điều kiện là TRUE** được giữ. Điều kiện `FALSE` hoặc `UNKNOWN` đều không qua bộ lọc. Vì vậy câu lệnh sau không tìm thấy hàng có mã thiếu:

```sql
-- Sai cách hỏi "không có mã":
SELECT request_id
FROM invoice_requests
WHERE company_tax_code = NULL;

-- Đúng cách kiểm tra giá trị không có:
SELECT request_id
FROM invoice_requests
WHERE company_tax_code IS NULL;
```

### 7.2. So sánh an toàn với `NULL` trong PostgreSQL

PostgreSQL hỗ trợ `IS DISTINCT FROM` và `IS NOT DISTINCT FROM` để so sánh có tính đến `NULL`:

```sql
SELECT
    NULL::TEXT IS DISTINCT FROM NULL::TEXT AS different_missing,
    'ABC'::TEXT IS DISTINCT FROM NULL::TEXT AS different_present,
    NULL::TEXT IS NOT DISTINCT FROM NULL::TEXT AS both_missing;
-- FALSE, TRUE, TRUE.
```

Các toán tử này hữu ích khi **so sánh giá trị có thể thiếu** và muốn kết quả TRUE/FALSE xác định. Nhưng `NULL` của `not_provided` và `NULL` của `not_applicable` vẫn được coi là “cùng thiếu” tại **cột giá trị**. Muốn phân biệt *ý nghĩa*, phải xét **cột trạng thái**.

## 8. Ràng buộc SQL: `CHECK` và `NOT NULL` giải quyết những việc khác nhau

Trong SQL, `CHECK` thông thường bác bỏ dòng khi biểu thức **FALSE**; biểu thức `UNKNOWN` do `NULL` có thể **được chấp nhận**.

Ví dụ:

```sql
CREATE TEMP TABLE demo_quantity (
    quantity INTEGER CHECK (quantity > 0)
);

INSERT INTO demo_quantity (quantity) VALUES (NULL);
-- PostgreSQL chấp nhận vì CHECK(quantity > 0) là UNKNOWN.
```

Nếu nghiệp vụ không cho thiếu số lượng, cần cả:

```sql
CREATE TEMP TABLE demo_quantity_required (
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

Trong `invoice_requests`, chúng ta dùng `company_tax_code_state TEXT NOT NULL` để bảo đảm trạng thái luôn có giá trị, cộng với `CHECK` để điều phối **tính hợp lệ của cặp giá trị–trạng thái**.

### 8.1. Các trường hợp cố ý bị từ chối

Các lệnh sau là **ví dụ lỗi**, không chạy trong cùng một transaction mà bạn còn muốn giữ dữ liệu khác, nếu không có `SAVEPOINT` phù hợp:

```sql
-- Lỗi: business nhưng báo 'known' và không có giá trị.
INSERT INTO invoice_requests
    (request_id, customer_id, invoice_kind,
     company_tax_code, company_tax_code_state)
VALUES (201, 'C201', 'business', NULL, 'known');

-- Lỗi: personal nhưng ghi 'not_provided' thay vì 'not_applicable'.
INSERT INTO invoice_requests
    (request_id, customer_id, invoice_kind,
     company_tax_code, company_tax_code_state)
VALUES (202, 'C202', 'personal', NULL, 'not_provided');

-- Lỗi: business báo 'unknown' nhưng lại có mã thực.
INSERT INTO invoice_requests
    (request_id, customer_id, invoice_kind,
     company_tax_code, company_tax_code_state)
VALUES (203, 'C203', 'business', '0300000000', 'unknown');
```

Bản ghi sai được từ chối vì **ràng buộc nhất quán** chứ không chỉ vì chọn kiểu `TEXT`.

### 8.2. `UNIQUE` và `NULL` không giống “một giá trị trống duy nhất”

Trong PostgreSQL, một ràng buộc `UNIQUE` thông thường cho phép **nhiều hàng có `NULL`** ở cột duy nhất. Ví dụ hai khách đều chưa có email có thể cùng mang `email = NULL` mà không vi phạm `UNIQUE(email)`. Điều này thường hợp lý: chưa biết email của hai người không có nghĩa họ có cùng email.

Nếu nghiệp vụ yêu cầu một cách xử lý `NULL` khác trong chỉ mục duy nhất, phải thiết kế riêng; một số phiên bản PostgreSQL hỗ trợ `NULLS NOT DISTINCT`. Đừng thay `NULL` bằng một email giả chung để “ép unique”, vì cách đó lại tạo ra dữ liệu sai.

## 9. Đếm và tính tỷ lệ mà không trộn lẫn ba trạng thái

Câu hỏi “bao nhiêu hồ sơ đã có mã số thuế?” có thể trả lời bằng `COUNT(company_tax_code)`, vì `COUNT(cột)` bỏ qua các `NULL`. Nhưng câu hỏi “tỷ lệ hồ sơ còn thiếu thông tin?” cần **định nghĩa mẫu số**.

```sql
SELECT
    COUNT(*) AS all_requests,
    COUNT(company_tax_code) AS rows_with_value,
    COUNT(*) FILTER (
        WHERE company_tax_code_state = 'unknown'
    ) AS unknown_requests,
    COUNT(*) FILTER (
        WHERE company_tax_code_state = 'not_provided'
    ) AS not_provided_requests,
    COUNT(*) FILTER (
        WHERE company_tax_code_state = 'not_applicable'
    ) AS not_applicable_requests
FROM invoice_requests;
```

Với **bốn dòng ban đầu**, kết quả là:

| all_requests | rows_with_value | unknown_requests | not_provided_requests | not_applicable_requests |
|---:|---:|---:|---:|---:|
| 4 | 1 | 1 | 1 | 1 |

**Chú ý:** Sau khi chạy ví dụ `UPDATE R103` ở phần 5, thống kê sẽ thay đổi. Hãy dùng dữ liệu gốc khi so sánh với các bảng kết quả minh họa.

### 9.1. Chọn mẫu số đúng

Nếu muốn đo **tỷ lệ yêu cầu doanh nghiệp đã có mã**, hãy loại các yêu cầu cá nhân `not_applicable` khỏi mẫu số:

```sql
WITH counts AS (
    SELECT
        COUNT(*) FILTER (
            WHERE invoice_kind = 'business'
        ) AS business_total,
        COUNT(*) FILTER (
            WHERE invoice_kind = 'business'
              AND company_tax_code_state = 'known'
        ) AS business_known
    FROM invoice_requests
)
SELECT
    business_known,
    business_total,
    ROUND(
        100.0 * business_known / NULLIF(business_total, 0),
        2
    ) AS known_percent
FROM counts;
```

Với dữ liệu gốc: `business_known = 1`, `business_total = 3`, `known_percent = 33.33` (%). Nếu lấy `1 / 4` và báo 25%, ta đã đưa một trường hợp **không áp dụng** vào mẫu số và đánh giá sai mức đầy đủ dữ liệu của các yêu cầu doanh nghiệp.

`NULLIF(business_total, 0)` tránh chia cho 0 khi không có yêu cầu doanh nghiệp. Khi đó kết quả tỷ lệ là `NULL` (không có mẫu số để tính), **không mặc định bằng 0%**.

### 9.2. Thiếu dữ liệu có thể làm lệch phân tích

Giả sử hệ thống muốn tính tuổi trung bình của khách. Nếu khách không cung cấp ngày sinh, việc tính trung bình trên những người **có ngày sinh** chỉ phản ánh **tập đã cung cấp**, chưa chắc đại diện cho toàn bộ khách hàng. Cần báo rõ **số người có dữ liệu, số người thiếu và lý do thiếu** nếu biết.

Tương tự, doanh thu chưa đối soát không được tự tính là 0 và khoản thanh toán đang chờ không tự được xem là đã thu. Trong kho dữ liệu, bộ quy tắc phân loại và tính KPI nên được lưu nhất quán với nguồn nghiệp vụ.

## 10. Không có bản ghi khác với bản ghi có `NULL`

Một nhầm lẫn phổ biến khác: **không tồn tại một dòng trong bảng** có thể mang ý nghĩa khác với **dòng đã tồn tại nhưng có thuộc tính chưa được cung cấp**.

Trong bộ dữ liệu:

- `R103` là **yêu cầu hóa đơn đã tồn tại** và chưa nhận mã số thuế doanh nghiệp.
- `R105` **chưa có dòng yêu cầu** trong `invoice_requests`.

`R105` chưa chắc là `not_provided`: có thể người dùng **chưa tạo yêu cầu** và chưa đến bước cung cấp mã. Hệ thống không được coi sự vắng mặt của cả bản ghi như một trạng thái đã được xác nhận nếu hợp đồng nghiệp vụ chưa quy định.

Ví dụ truy vấn phân biệt hai tình huống, dùng danh sách yêu cầu dự kiến trong CTE:

```sql
WITH expected_requests(request_id) AS (
    VALUES (103::BIGINT), (105::BIGINT)
)
SELECT
    e.request_id,
    CASE
        WHEN r.request_id IS NULL THEN 'no_request_record'
        ELSE r.company_tax_code_state
    END AS request_state
FROM expected_requests AS e
LEFT JOIN invoice_requests AS r
    ON r.request_id = e.request_id
ORDER BY e.request_id;
```

Với dữ liệu gốc: `103 → not_provided`, `105 → no_request_record`.

**Để kiểm tra có dòng hay không**, sau `LEFT JOIN` nên xét một cột khóa chính không thể `NULL` ở bảng bên phải, chẳng hạn `r.request_id IS NULL`. Xét `r.company_tax_code IS NULL` sẽ không phân biệt được dòng thực có mã thiếu với dòng không có bản ghi kết nối.

### 10.1. Tránh bẫy `NOT IN` khi danh sách có `NULL`

```sql
SELECT 3 NOT IN (1, NULL::INTEGER) AS result;
-- result = NULL/UNKNOWN, không phải TRUE.
```

Nếu truy vấn con có `NULL`, `NOT IN` có thể tạo kết quả không mong muốn vì logic ba giá trị. Khi tìm những bản ghi **không tồn tại** trong bảng khác, `NOT EXISTS` thường rõ ý định hơn:

```sql
WITH expected_requests(request_id) AS (
    VALUES (103::BIGINT), (105::BIGINT)
)
SELECT e.request_id
FROM expected_requests AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM invoice_requests AS r
    WHERE r.request_id = e.request_id
);
-- Chỉ trả 105.
```

Tuy nhiên, **không có yêu cầu** và **chưa cung cấp mã trong yêu cầu** vẫn là hai câu hỏi khác nhau.

## 11. API và JSON: thiếu khóa không giống khóa mang `null`

Ở ranh giới API, có thêm một phân biệt nữa: **trường không xuất hiện** và **trường có xuất hiện với giá trị `null`**.

```json
{
  "requestId": 103,
  "invoiceKind": "business"
}
```

JSON trên **không có khóa `companyTaxCode`**. Trong JSON dưới đây, khóa có mặt nhưng giá trị của nó là `null`:

```json
{
  "requestId": 103,
  "invoiceKind": "business",
  "companyTaxCode": null
}
```

**Cả hai chưa đủ để suy ra `unknown`, `not_provided` hay `not_applicable`** trừ khi API có quy tắc cụ thể. Không nên tự suy luận “người dùng cố tình không cung cấp” chỉ vì trường mang `null`.

### 11.1. Định nghĩa hợp đồng cập nhật

Ví dụ một API cập nhật từng phần (`PATCH`) có thể quy định:

| Payload | Ý nghĩa trong hợp đồng ví dụ |
|---|---|
| `{}` | Không thay đổi dữ liệu mã và trạng thái. |
| `{"companyTaxCode":"0317654321","companyTaxCodeState":"known"}` | Ghi giá trị thực và trạng thái đã biết. |
| `{"companyTaxCode":null,"companyTaxCodeState":"not_provided"}` | Ghi nhận nguồn chưa cung cấp giá trị. |
| `{"companyTaxCode":null,"companyTaxCodeState":"unknown"}` | Ghi nhận trường có áp dụng nhưng vẫn chưa xác định được. |
| `{"companyTaxCode":null,"companyTaxCodeState":"not_applicable"}` | Chỉ hợp lệ nếu loại yêu cầu không sử dụng trường này. |

Đây là **một hợp đồng API do chúng ta định nghĩa**, không phải ngữ nghĩa mặc định của mọi endpoint `PATCH`. Hệ thống có thể chọn JSON Merge Patch, JSON Patch hoặc định dạng riêng; mỗi dạng có quy tắc khác nhau đối với trường thiếu và `null`.

Nếu API đòi cập nhật hai trường đồng bộ, nên **từ chối payload chỉ gửi một trong hai trường** thay vì tự chọn trạng thái mới. Với thao tác thay cả bản ghi (`PUT`), chính sách giá trị thiếu cũng phải được quy định riêng.

### 11.2. PostgreSQL `JSONB` cũng phân biệt được hai dạng nếu kiểm tra đúng

```sql
SELECT
    '{}'::JSONB ? 'companyTaxCode'
        AS absent_has_key,
    '{"companyTaxCode":null}'::JSONB ? 'companyTaxCode'
        AS explicit_null_has_key,
    ('{}'::JSONB -> 'companyTaxCode') IS NULL
        AS absent_returns_sql_null,
    ('{"companyTaxCode":null}'::JSONB -> 'companyTaxCode')
        = 'null'::JSONB AS explicit_json_null;
```

Kết quả tương ứng: `FALSE`, `TRUE`, `TRUE`, `TRUE`.

Giải thích:

- Toán tử `?` trên đối tượng JSONB kiểm tra **khóa có tồn tại hay không**.
- `->` lấy giá trị JSONB: khóa vắng mặt trả **SQL `NULL`**, còn khóa có giá trị JSON `null` trả **giá trị JSONB `null`**.
- `->>` chuyển kết quả ra văn bản và có thể trả **SQL `NULL`** trong cả hai trường hợp, nên không đủ để phân biệt nếu dùng một mình.

**Dữ liệu bán cấu trúc không loại bỏ nhu cầu đặt quy ước vắng mặt.** Khi ánh xạ JSON sang bảng quan hệ hoặc kho dữ liệu, phải quyết định giữ nguyên khác biệt nào, gộp trường hợp nào và ghi lại quy tắc chuyển đổi.

## 12. Có những mẫu mô hình dữ liệu nào khác?

**Giá trị + trạng thái** là mẫu phù hợp khi một thuộc tính vừa có giá trị vừa cần phân loại trường hợp thiếu. Nhưng không phải lúc nào cũng là cách tốt nhất.

| Phương án | Ý tưởng | Phù hợp khi | Rủi ro cần kiểm soát |
|---|---|---|---|
| **Cột giá trị + cột trạng thái** | `company_tax_code` và `company_tax_code_state` | Một trường có ít loại vắng mặt rõ ràng, cần truy vấn trạng thái | Hai cột có thể mâu thuẫn nếu thiếu `CHECK` hoặc validation. |
| **Bảng con theo loại nghiệp vụ** | Chỉ tạo bảng thông tin doanh nghiệp cho yêu cầu doanh nghiệp | Sự khác biệt về thuộc tính giữa các loại đối tượng rất lớn | Thiếu dòng trong bảng con vẫn phải có quy tắc nghĩa rõ ràng. |
| **Bảng sự kiện/lịch sử** | Ghi ai yêu cầu, ai cung cấp, lần tra cứu và kết quả | Cần truy vết quy trình, nhiều nguồn, trạng thái biến đổi phức tạp | Phải tính trạng thái hiện tại từ sự kiện; chi phí lưu trữ và quyền riêng tư. |
| **Bảng trạng thái tham chiếu** | `missing_reason_code` là FK tới danh mục lý do | Các lý do được quản trị có metadata, hiển thị đa ngôn ngữ | Cần khớp lý do với loại giá trị và quy tắc nghiệp vụ. |
| **Cột tùy chọn không trạng thái** | Một cột `NULL` và quy tắc rõ ràng trong ngữ cảnh | Chỉ có **một** cách diễn giải thiếu giá trị | Không đủ khi người dùng cần phân biệt nhiều lý do. |

### 12.1. Khi nào chỉ cần `NULL`?

Nếu một cột `middle_name` có thể không có và **không quy trình nào quan tâm lý do**, `NULL` có thể đủ. Thêm bốn trạng thái vào mọi cột sẽ làm hệ thống khó hiểu và tốn chi phí bảo trì mà không mang lại giá trị.

**Chỉ thêm trạng thái khi sự khác nhau dẫn tới quyết định, cách xử lý, kiểm toán hoặc báo cáo khác nhau.** Trong bài toán hóa đơn, điều này có ích vì “nhắc khách cung cấp” và “không áp dụng” rõ ràng là hai luồng nghiệp vụ riêng.

### 12.2. Khi nào dùng bảng con?

Giả sử hệ thống có hai loại yêu cầu hóa đơn, với rất nhiều trường chỉ áp dụng cho doanh nghiệp. Có thể tách:

- `invoice_requests`: thông tin chung.
- `business_invoice_details`: thông tin riêng của yêu cầu doanh nghiệp.
- `business_tax_code_events`: lịch sử cung cấp/xác minh mã doanh nghiệp.

Nhưng **việc không tồn tại hàng `business_invoice_details`** phải được giải thích bằng quy tắc rõ: chưa tạo, không áp dụng, hoặc lỗi đồng bộ? Nếu thiếu hàng không có nghĩa duy nhất, tình trạng nhập nhằng vẫn tồn tại dù đã chuẩn hóa bảng.

### 12.3. Đừng tạo cột trạng thái tổng quát áp cho mọi trường

Một bản ghi khách hàng có thể thiếu email vì chưa cung cấp, thiếu ngày sinh vì không biết và không có mã doanh nghiệp vì không áp dụng. Một cột `record_missing_state` chung không thể diễn đạt **từng thuộc tính**. Hãy đặt trạng thái ở đúng cấp độ: **thuộc tính**, **thực thể** hay **quy trình**, tùy điều gì cần giải thích.

## 13. Thiết kế nhập dữ liệu và đối soát qua nhiều hệ thống

Giả sử dữ liệu đi qua:

```mermaid
flowchart LR
    A["Form/API<br/>field absent, null, value"] --> B["Staging<br/>giữ raw + nguồn"]
    B --> C["Phân loại ý nghĩa<br/>và kiểm tra miền"]
    C --> D[("Database nghiệp vụ<br/>value + state")]
    D --> E["ETL/ELT<br/>quy tắc ánh xạ"]
    E --> F[("Kho dữ liệu<br/>metric + lý do thiếu")]
```

Một pipeline an toàn có thể thực hiện:

1. **Giữ dữ liệu đầu vào và nguồn gốc** khi nghiệp vụ/bảo mật cho phép: nguồn, thời điểm, phiên bản schema, dấu hiệu khóa vắng mặt hoặc JSON `null`.
2. **Xác định có áp dụng không** từ điều kiện nghiệp vụ, chẳng hạn loại yêu cầu.
3. **Nếu áp dụng**, phân biệt “chưa nhận từ nguồn” với “đã thử xác minh nhưng chưa xác định được” dựa vào **sự kiện có bằng chứng**.
4. **Nếu có giá trị**, kiểm tra định dạng, miền, quy tắc xác minh và ghi trạng thái phù hợp.
5. **Ghi giá trị + trạng thái nhất quán** trong một transaction.
6. **Đối soát** số bản ghi/đếm trạng thái khi chuyển sang kho dữ liệu; không âm thầm biến cả ba trạng thái thành cùng một chuỗi `N/A` hoặc số 0.

Khi nguồn dữ liệu không đủ để biết lý do thiếu, không nên “đoán đại” trạng thái. Cân nhắc thêm trạng thái `unclassified` (chưa phân loại), **nhưng chỉ khi nghiệp vụ thật sự cần và schema được thiết kế để chấp nhận nó**. Ví dụ SQL của bài đang giới hạn đúng bốn trạng thái đã nêu, nên hệ thống phải bảo đảm có quy trình phân loại trước khi ghi.

### 13.1. Phân biệt “chưa được cung cấp” với “khách không đồng ý cung cấp”

Cần tránh kết luận về **ý định** từ việc thiếu dữ liệu. “Chưa được cung cấp” có thể do form chưa hiển thị, lỗi mạng, nguồn chưa nhập hoặc khách không muốn cung cấp. Nếu cần biết khách **đã từ chối** hay **rút lại sự đồng ý**, phải có **sự kiện được ghi nhận riêng và hợp lệ**, tuân thủ yêu cầu quyền riêng tư. Không gộp “không có giá trị” với “đã từ chối” trong một nhãn tùy tiện.

### 13.2. Hệ thống ngoài có quy ước NULL khác nhau

Một số hệ thống có thể:

- Bỏ hẳn thuộc tính không có.
- Gửi chuỗi rỗng `""`.
- Gửi JSON `null`.
- Gửi chuỗi `"N/A"` hoặc `"unknown"`.
- Gửi giá trị số `0` theo quy ước cũ.

Không nên áp dụng cùng một phép `NULLIF(raw, '')` cho mọi nguồn nếu cách biểu diễn có nghĩa khác nhau. Mỗi luồng tích hợp cần **hợp đồng dữ liệu**, bộ ánh xạ và kiểm tra chất lượng riêng; trường hợp không nhận diện được nên được tách ra báo lỗi hoặc chờ phân loại.

## 14. Truy vấn hiệu quả và chỉ mục cho dữ liệu thiếu

Nếu ứng dụng thường tìm các yêu cầu doanh nghiệp đang chờ xử lý, có thể dùng chỉ mục một phần của PostgreSQL:

```sql
CREATE INDEX idx_invoice_requests_followup
ON invoice_requests (state_recorded_at, request_id)
WHERE invoice_kind = 'business'
  AND company_tax_code_state IN ('unknown', 'not_provided');
```

Truy vấn tương ứng:

```sql
SELECT
    request_id,
    company_tax_code_state,
    state_recorded_at
FROM invoice_requests
WHERE invoice_kind = 'business'
  AND company_tax_code_state IN ('unknown', 'not_provided')
ORDER BY state_recorded_at, request_id
LIMIT 100;
```

Chỉ mục một phần hữu ích **nếu có đủ dữ liệu và dạng truy vấn phù hợp**. Với bảng nhỏ, PostgreSQL có thể quét bảng là nhanh hơn. Trong ứng dụng thật, dùng `EXPLAIN (ANALYZE, BUFFERS)` trên môi trường phù hợp để đánh giá chi phí thực tế.

Đừng tạo chỉ mục hoặc phân mảnh bảng cho từng trạng thái chỉ vì chúng tồn tại. Quan trọng hơn là **xác định đúng điều kiện lọc**: `IS NULL` chỉ kiểm tra giá trị, còn `company_tax_code_state IN (...)` tìm đúng những yêu cầu cần theo dõi.

### Giao dịch và truy cập đồng thời

Nếu một worker xác minh mã trong khi khách đang đổi loại yêu cầu hóa đơn, hai thao tác có thể tranh chấp. Cần dùng transaction, cập nhật có điều kiện/khóa phù hợp và ràng buộc database. Ví dụ điều kiện `WHERE invoice_kind = 'business'` khi cập nhật giúp tránh ghi mã doanh nghiệp cho yêu cầu vừa chuyển sang loại cá nhân.

Tùy mức cô lập, ứng dụng còn phải xử lý trường hợp cập nhật được **0 dòng** hoặc giao dịch cần retry. Không có kiểu dữ liệu hay `CHECK` nào tự bảo đảm toàn bộ quy trình nhiều bước nếu thiếu thiết kế đồng thời đúng.

## 15. Kiểm thử các giá trị biên và bất biến

Mỗi mô hình giá trị + trạng thái nên có **bộ trường hợp hợp lệ và không hợp lệ** trước khi dùng với dữ liệu thật.

| Loại yêu cầu | Giá trị | Trạng thái | Kết quả kỳ vọng |
|---|---|---|---|
| business | `'0301234567'` | `known` | Hợp lệ theo schema ví dụ |
| business | `NULL` | `unknown` | Hợp lệ |
| business | `NULL` | `not_provided` | Hợp lệ |
| personal | `NULL` | `not_applicable` | Hợp lệ |
| business | `NULL` | `known` | **Từ chối** |
| business | `'0301234567'` | `not_provided` | **Từ chối** |
| business | `'   '` | `known` | **Từ chối** |
| personal | `NULL` | `unknown` | **Từ chối** |
| business | `NULL` | `not_applicable` | **Từ chối** |
| business | `NULL` | `NULL` | **Từ chối** vì `NOT NULL` |

Các kiểm thử này bảo vệ **bất biến dữ liệu** tại database. Bên ngoài cần thêm kiểm thử quy trình: yêu cầu chưa tồn tại, dữ liệu đến trễ, sự kiện gửi lặp, đồng bộ bản sao và quyền truy cập.

### Ví dụ câu hỏi kiểm thử nghiệp vụ

- Khách đổi từ yêu cầu doanh nghiệp sang cá nhân: hệ thống có đổi trạng thái thành `not_applicable` và xóa/điều chỉnh giá trị riêng doanh nghiệp theo chính sách không?
- Nhân viên đã kiểm tra nhưng chưa xác định được mã: có lý do hoặc nguồn chứng minh để ghi `unknown` không?
- API `PATCH` không chứa trường mã: có giữ nguyên cặp giá trị–trạng thái không?
- ETL nhận chuỗi `"N/A"` từ đối tác: có biết đó là *không áp dụng* hay chỉ là *chưa có* theo hợp đồng nguồn không?
- Báo cáo “tỷ lệ đủ thông tin doanh nghiệp” có loại cá nhân `not_applicable` khỏi mẫu số không?
- Giao dịch có bao giờ để `company_tax_code_state = 'known'` trong khi `company_tax_code IS NULL` không?

## 16. Các lỗi thường gặp

| Thiết kế hoặc truy vấn sai | Hậu quả | Cách xử lý |
|---|---|---|
| Lưu mọi trường hợp thiếu dưới một `NULL` rồi cố đoán lý do về sau | Không phân biệt được các luồng nghiệp vụ | Định nghĩa và lưu trạng thái hoặc xây mô hình mà lý do có thể suy ra tin cậy. |
| Ghi `'N/A'` vào cột mã thực | Mã giả bị xuất đi như dữ liệu thật | Giá trị có kiểu đúng; trạng thái riêng. |
| Dùng `company_tax_code = NULL` | Không tìm thấy dòng thiếu như mong muốn | Dùng `IS NULL` để kiểm tra vắng giá trị. |
| Dùng `IS NULL` để tìm người cần được nhắc cung cấp | Lấy luôn trường `not_applicable` và `unknown` | Lọc bằng trạng thái và loại nghiệp vụ. |
| Chỉ viết `CHECK(quantity > 0)`, bỏ `NOT NULL` | Cho phép `quantity = NULL` | Thêm `NOT NULL` nếu bắt buộc. |
| Dùng `COALESCE(amount, 0)` để ghi đè dữ liệu nguồn | Thiếu dữ liệu bị xem là giá trị 0 | Chỉ dùng thay thế khi quy tắc nghiệp vụ cho phép. |
| Tính tỷ lệ hoàn thành trên cả trường `not_applicable` | Mẫu số sai, KPI thấp giả tạo | Xác định đúng tập áp dụng và tập có dữ liệu. |
| Xem JSON thiếu khóa đồng nghĩa người dùng từ chối | Gán sai ý định/nguồn gốc dữ liệu | Xác định contract, lưu hành động đã biết. |
| Bỏ qua ràng buộc giữa trạng thái và giá trị | Dòng `known` vẫn có thể `NULL` | Dùng `CHECK` và cập nhật hai cột cùng transaction. |
| Xem việc không có bản ghi là `not_provided` | Nhầm “chưa tạo yêu cầu” với “đã tạo nhưng thiếu trường” | Quy định và truy vấn sự tồn tại dòng riêng. |

## 17. Bài tập áp dụng có đáp án

### Bài 1 — Phân loại tình huống

Ba khách lần lượt: (A) chọn hóa đơn doanh nghiệp nhưng chưa nhập mã; (B) đã gửi hồ sơ, bộ phận xử lý thử kiểm tra nhưng chưa xác định mã đáng tin cậy; (C) chọn loại cá nhân không dùng trường mã doanh nghiệp trong hệ thống. Gán ba trạng thái.

**Đáp án:** A = `not_provided`, B = `unknown`, C = `not_applicable`. Lý do phân loại phải đến từ **sự kiện có chứng cứ**, không chỉ từ giá trị `NULL`.

### Bài 2 — Có thể dùng một cột không?

Bảng chỉ có `company_tax_code TEXT NULL`, lưu `NULL` cho cả ba trường hợp ở Bài 1. Có thể truy vấn riêng những người cần nhắc cung cấp bằng `IS NULL` không?

**Đáp án:** Không. `IS NULL` chỉ biết thiếu giá trị, sẽ bao gồm cả chưa xác minh và không áp dụng. Cần thêm trạng thái hoặc thông tin liên quan đủ để suy ra một cách xác định.

### Bài 3 — Phân biệt phép so sánh

Trong PostgreSQL, kết quả của `NULL::INTEGER = 5` và `NULL::INTEGER IS NULL` là gì?

**Đáp án:** Biểu thức thứ nhất là `UNKNOWN` (trong kết quả SQL hiển thị `NULL`), biểu thức thứ hai là `TRUE`.

### Bài 4 — Vì sao `CHECK` chưa đủ?

Cột `age INTEGER CHECK(age >= 0)` có cho nhập `NULL` không? Làm sao cấm thiếu?

**Đáp án:** Có thể nhận `NULL` vì phép so sánh trở thành `UNKNOWN` và `CHECK` không bác bỏ. Thêm `NOT NULL` nếu tuổi bắt buộc.

### Bài 5 — Kiểm tra loại yêu cầu

Một dòng `invoice_kind = 'personal'`, `company_tax_code = NULL` và `company_tax_code_state = 'not_provided'` có được chấp nhận trong schema bài học không?

**Đáp án:** Không. Quy tắc bài học quy định trường doanh nghiệp **không áp dụng** cho yêu cầu cá nhân, nên trạng thái phải là `not_applicable`.

### Bài 6 — Báo cáo đầy đủ dữ liệu

Có 10 yêu cầu: 4 cá nhân, 6 doanh nghiệp. Trong 6 doanh nghiệp, 3 có mã, 2 chưa cung cấp và 1 chưa xác định. Tỷ lệ yêu cầu doanh nghiệp đã có mã là bao nhiêu?

**Đáp án:** `3 / 6 = 50%`. Không dùng `3 / 10 = 30%` vì bốn yêu cầu cá nhân không thuộc đối tượng cần mã doanh nghiệp.

### Bài 7 — JSON thiếu khóa

Payload `{}` và `{"companyTaxCode":null}` có luôn đồng nghĩa là “khách từ chối cung cấp mã” không?

**Đáp án:** Không. JSON thứ nhất thiếu khóa, JSON thứ hai có khóa với `null`; cách hiểu ý định tùy hợp đồng API. Không được suy đoán sự từ chối khi không có bằng chứng.

### Bài 8 — `LEFT JOIN` và giá trị thiếu

Sau `LEFT JOIN` từ danh sách yêu cầu dự kiến sang `invoice_requests`, nên kiểm tra `r.request_id IS NULL` hay `r.company_tax_code IS NULL` để biết **không tồn tại bản ghi yêu cầu**?

**Đáp án:** `r.request_id IS NULL`, vì đây là khóa chính không thể `NULL` của bảng được nối. `company_tax_code` có thể `NULL` ngay trên một dòng hợp lệ đã tồn tại.

### Bài 9 — Cập nhật hai cột

Khách từ trạng thái `not_provided` gửi mã hợp lệ. Vì sao việc chỉ đổi `company_tax_code_state` thành `known` trước, chờ một worker khác cập nhật mã sau là nguy hiểm?

**Đáp án:** Có thể tạo trạng thái tạm thời mâu thuẫn hoặc lỗi đồng bộ. Cập nhật giá trị và trạng thái cùng một transaction, dùng ràng buộc `CHECK` để chặn dữ liệu đã commit không nhất quán.

### Bài 10 — Mở rộng sang kho dữ liệu

Khi ETL chuyển ba trạng thái thiếu thành chuỗi `"N/A"` trong kho báo cáo, hậu quả gì?

**Đáp án:** Mất lý do thiếu, làm sai phân nhóm và mẫu số KPI, không còn biết trường hợp nào cần bổ sung hoặc không áp dụng. Nên giữ mã trạng thái riêng hoặc ánh xạ sang chiều trạng thái có định nghĩa rõ.

## 18. Checklist thiết kế trước khi triển khai

Với mỗi thuộc tính có thể thiếu, hãy trả lời:

1. **Thuộc tính có áp dụng cho mọi bản ghi không?** Nếu không, điều kiện nào quyết định `not_applicable`?
2. **Khi áp dụng nhưng thiếu giá trị, có cần phân biệt chưa biết và chưa cung cấp?** Hai tình huống dẫn đến hành động khác nhau không?
3. **Có bằng chứng để phân loại không?** Nếu không, quy trình xử lý “chưa phân loại” là gì?
4. **Giá trị và trạng thái có ràng buộc chặt chẽ không?** Có thể tồn tại `known` với `NULL` hoặc `not_applicable` với giá trị không?
5. **`NULL`, chuỗi rỗng, số 0, JSON `null` và trường vắng mặt có được giải thích nhất quán không?**
6. **Truy vấn và số liệu thống kê có lọc đúng trạng thái không?** `COUNT(cột)` có phù hợp với mẫu số không?
7. **Dữ liệu thay đổi bằng transaction nào?** Các lần cập nhật cạnh tranh có được xử lý an toàn không?
8. **API/CSV/ETL có giữ nguyên sự khác biệt cần thiết không?** Nếu không, có thông báo rõ dữ liệu bị mất nghĩa không?
9. **Có yêu cầu truy vết nguồn, xác minh hoặc quyền riêng tư không?** Ai được xem và sửa lý do thiếu?
10. **Có bộ test hợp lệ và không hợp lệ cho từng trạng thái không?** Có kiểm thử cả các trường hợp không có bản ghi và dữ liệu đến trễ không?

## 19. Ghi nhớ cốt lõi

**`NULL` trong SQL cho biết một giá trị đang vắng mặt, nhưng không tự kể câu chuyện vì sao nó vắng mặt.** Trong thiết kế dữ liệu, **chưa biết**, **chưa được cung cấp** và **không áp dụng** là những trạng thái nghiệp vụ khác nhau nếu chúng dẫn đến cách xử lý hoặc cách tính toán khác nhau.

Một mô hình tốt bảo đảm **giá trị và trạng thái tương thích**, phân biệt **không có bản ghi** với **có bản ghi nhưng thiếu thuộc tính**, hiểu logic ba giá trị SQL và giữ đúng ý nghĩa khi chuyển qua API, JSON, ETL hoặc kho dữ liệu.

Trong **DATABASE_FUNDAMENTALS**, đây là nền tảng của việc thiết kế **miền giá trị, khóa và ràng buộc toàn vẹn**, viết truy vấn SQL chính xác, tránh sai lệch khi truy cập đồng thời và xây chỉ tiêu phân tích đáng tin cậy. Hãy đặt câu hỏi “*thiếu vì sao, có áp dụng không, cần ai xử lý tiếp?*” trước khi quyết định chỉ dùng một ô `NULL`.
