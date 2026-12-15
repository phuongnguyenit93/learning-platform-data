# Đối soát và làm sạch dữ liệu mà không làm mất ý nghĩa nghiệp vụ

> **Chương:** Vòng đời dữ liệu  
> **Phạm vi:** DATABASE_FUNDAMENTALS — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Vì sao phải đối soát và làm sạch dữ liệu cẩn thận?

Một hệ thống bán hàng có thể ghi nhận cùng một giao dịch ở nhiều nơi: ứng dụng tạo đơn, cổng thanh toán xác nhận tiền, hệ thống kho cập nhật xuất hàng, còn sổ cái ghi nhận nghiệp vụ kế toán. Các hệ thống này có thể cập nhật ở những thời điểm khác nhau và dùng cách biểu diễn khác nhau.

Ví dụ, đơn hàng được tạo lúc 10:00, cổng thanh toán gửi xác nhận lúc 10:02, nhưng file đối soát chỉ được tải về vào cuối ngày. Trong khoảng thời gian đó, trạng thái đơn có thể vẫn là `PAYMENT_PENDING`. Nếu một job làm sạch coi mọi đơn đang chờ là sai và tự chuyển sang `CANCELED`, hệ thống có thể hủy một đơn đã thanh toán thành công.

Một số lỗi khác cũng thường gặp:

- Một khách hàng xuất hiện hai lần vì khác dấu tiếng Việt hoặc khoảng trắng, nhưng thực tế là hai người khác nhau có tên gần giống.
- Một giao dịch bị gửi lại nhiều lần do retry mạng; các bản ghi giống nhau có thể là bản sao kỹ thuật hoặc nhiều lần thanh toán thực sự.
- Tổng tiền đơn hàng khác tổng tiền thanh toán vì phí, giảm giá, thuế, hoàn tiền hoặc quy tắc làm tròn.
- Một bản ghi thiếu mã tỉnh vì dữ liệu cũ, nhưng không có đủ bằng chứng để suy ra mã đúng.
- Dữ liệu đến muộn khiến báo cáo trong ngày tạm thời lệch dù hệ thống chưa có lỗi.
- Hai nguồn cùng cung cấp địa chỉ nhưng một nguồn mới hơn, nguồn kia được xác minh chính thức; chọn bản ghi mới nhất chưa chắc đúng.
- Một phép chuẩn hóa xóa số 0 ở đầu mã khách hàng, làm thay đổi định danh.
- Một bản ghi bị xóa vật lý trong lúc vẫn cần giữ dấu vết cho kiểm toán và đối chiếu.

**Đối soát** là quá trình so sánh dữ liệu giữa các nguồn hoặc giữa các bước nghiệp vụ để xác định phần khớp, phần lệch và nguyên nhân. **Làm sạch dữ liệu** là phát hiện, phân loại và xử lý vấn đề chất lượng dữ liệu theo quy tắc có thể giải thích và kiểm chứng.

Mục tiêu không phải làm cho mọi dòng dữ liệu trông giống nhau. Mục tiêu là đưa dữ liệu về trạng thái có thể tin cậy, đồng thời giữ nguyên ý nghĩa, nguồn gốc, lịch sử và các khác biệt có thật trong nghiệp vụ.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt đối soát, kiểm tra chất lượng, chuẩn hóa và sửa dữ liệu.
2. Xác định nguồn dữ liệu, khóa đối chiếu và các bất biến nghiệp vụ.
3. Phân biệt sai lệch thật với dữ liệu đến trễ, trạng thái trung gian và khác biệt hợp lệ.
4. Xây dựng quy trình profiling và phân loại lỗi trước khi sửa.
5. Chuẩn hóa định dạng mà không làm thay đổi định danh hoặc ý nghĩa.
6. Phát hiện bản ghi trùng và ghép thực thể với tiêu chí có kiểm soát.
7. Xử lý NULL, missing, empty và giá trị mặc định theo hợp đồng nghiệp vụ.
8. Thiết kế staging, quarantine, audit trail và bảng dữ liệu chuẩn.
9. Dùng SQL để phát hiện sai lệch, tạo báo cáo đối soát và ghi nhận sửa chữa an toàn.
10. Bảo đảm quy trình chạy lặp lại được, có thể khôi phục và không tạo tác động trùng lặp.

## 2. Phân biệt đối soát với làm sạch

Hai hoạt động thường đi cùng nhau nhưng giải quyết hai câu hỏi khác nhau.

| Hoạt động | Câu hỏi chính | Ví dụ |
|---|---|---|
| Đối soát (reconciliation) | Hai nguồn có phản ánh cùng sự kiện hoặc cùng tổng thể không? | So sánh payment provider với đơn hàng |
| Profiling | Dữ liệu hiện có hình dạng và chất lượng ra sao? | Đếm NULL, giá trị ngoài miền, phân bố trạng thái |
| Validation | Bản ghi có thỏa quy tắc đã định nghĩa không? | Số tiền không âm, mã tiền tệ hợp lệ |
| Chuẩn hóa (standardization) | Có thể đưa cách biểu diễn về định dạng thống nhất nào? | Trim khoảng trắng, chuẩn hóa chữ hoa mã quốc gia |
| Deduplication | Có bản ghi nào đại diện cùng một thực thể/sự kiện không? | Phát hiện hồ sơ khách hàng trùng |
| Correction | Có đủ bằng chứng để sửa giá trị sai không? | Sửa mã tỉnh dựa trên nguồn xác minh |
| Enrichment | Có thể bổ sung thông tin từ nguồn đáng tin cậy không? | Bổ sung mã vùng từ danh mục chuẩn |
| Quarantine | Bản ghi nào cần chờ kiểm tra trước khi vào dữ liệu chuẩn? | Giao dịch thiếu khóa đối chiếu |

Không nên dùng một bước UPDATE lớn để thực hiện tất cả các hoạt động này cùng lúc. Trước hết cần biết loại vấn đề, mức độ chắc chắn và quy tắc xử lý tương ứng.

## 3. Xác định nguồn dữ liệu và thẩm quyền của từng nguồn

Đối soát chỉ có ý nghĩa khi biết đang so sánh những gì. Hai hệ thống có thể cùng lưu trường tên là `amount` nhưng định nghĩa khác nhau: một bên là tổng trước thuế, bên kia là số tiền thực thu sau phí.

Trước khi viết SQL, hãy lập mô tả nguồn:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Chủ sở hữu nguồn | Hệ thống hoặc tổ chức nào tạo dữ liệu? |
| Định nghĩa nghiệp vụ | Một dòng biểu diễn sự kiện, trạng thái hay số dư? |
| Khóa nguồn | ID có duy nhất trong phạm vi nào? |
| Thời gian | Thời gian sự kiện, thời gian ghi nhận hay thời gian nhận file? |
| Đơn vị | VND, USD, số lượng, gram hay đơn vị khác? |
| Trạng thái | Những trạng thái nào là hợp lệ và chuyển đổi ra sao? |
| Tính đầy đủ | Có thể đến muộn, thiếu hoặc bị gửi lại không? |
| Thẩm quyền | Nguồn nào là chuẩn cho từng trường cụ thể? |
| Cơ chế sửa | Nguồn có gửi bản cập nhật, reversal hay correction event không? |

### 3.1. Không có một nguồn luôn đúng cho mọi trường

Ví dụ:
- Hệ thống đơn hàng có thẩm quyền về nội dung đơn và giá tại thời điểm đặt.
- Cổng thanh toán có thẩm quyền về kết quả authorize/capture/refund.
- Sổ cái có thẩm quyền về bút toán kế toán đã ghi sổ.
- Hệ thống kho có thẩm quyền về số lượng thực tế đã xuất/nhập.

Nếu trạng thái đơn là `PAID` nhưng chưa có capture thành công, cần kiểm tra định nghĩa trạng thái và luồng nghiệp vụ. Không nên mặc định một bảng nào đó luôn đúng cho tất cả các trường.

### 3.2. Source of truth có thể theo trường và theo thời điểm

Một hệ thống có thể là nguồn chuẩn về địa chỉ hiện tại, nhưng hồ sơ lịch sử cần giữ địa chỉ tại thời điểm phát sinh hợp đồng. Một nguồn mới hơn không được phép ghi đè dữ liệu lịch sử nếu nghiệp vụ yêu cầu lưu snapshot.

Hãy xác định:
- Trường nào lấy từ nguồn nào.
- Khi nào bản ghi nguồn có hiệu lực.
- Nguồn nào được ưu tiên nếu có xung đột.
- Có cần giữ cả giá trị gốc và giá trị chuẩn hóa không.

## 4. Định nghĩa khóa và phạm vi đối soát

Muốn so sánh hai tập dữ liệu, phải xác định cách nhận diện cùng một đối tượng hoặc sự kiện.

### 4.1. Khóa kỹ thuật và khóa nghiệp vụ

- **Khóa kỹ thuật (surrogate key):** ID do hệ thống tạo, ví dụ `order_id`.
- **Khóa nghiệp vụ (business key):** mã có ý nghĩa trong quy trình, ví dụ mã giao dịch từ nhà cung cấp thanh toán.
- **Khóa ghép:** tổ hợp nhiều trường, ví dụ `(provider_code, provider_transaction_id)`.
- **Correlation ID:** mã liên kết các sự kiện qua nhiều dịch vụ; có thể không phải khóa duy nhất của bản ghi.

Ví dụ một mã giao dịch `TX-100` có thể xuất hiện ở hai cổng thanh toán khác nhau. Khóa đối chiếu nên gồm cả nhà cung cấp:

~~~sql
UNIQUE (provider_code, provider_transaction_id)
~~~

Chỉ dùng `provider_transaction_id` có thể ghép nhầm hai giao dịch khác nhà cung cấp.

### 4.2. Khóa phải có phạm vi và thời hạn rõ

Một mã có thể duy nhất trong một ngày, một cửa hàng, một tenant hoặc một hệ thống nguồn. Hãy ghi rõ phạm vi uniqueness.

Không tự bỏ số 0 đầu của mã dạng chuỗi. Mã `000123` và `123` có thể là hai mã khác nhau dù cùng biểu diễn được dưới dạng số nguyên.

### 4.3. Đối soát theo khóa ghép

Giả sử hệ thống lưu payment:

~~~sql
CREATE TABLE provider_payments (
    provider_code TEXT NOT NULL,
    provider_transaction_id TEXT NOT NULL,
    order_id BIGINT,
    amount NUMERIC(18, 2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    provider_status TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (provider_code, provider_transaction_id)
);
~~~

Khóa chính ghép giúp ngăn cùng một giao dịch nguồn được nạp hai lần theo cùng định danh. Nếu provider có quy tắc tái sử dụng ID, cần bổ sung phạm vi như merchant account hoặc environment.

## 5. Các chiều chất lượng dữ liệu

Chất lượng dữ liệu không chỉ là “không có NULL”. Một tập dữ liệu tốt cần được đánh giá theo nhiều chiều.

| Chiều chất lượng | Ý nghĩa | Ví dụ kiểm tra |
|---|---|---|
| Accuracy | Giá trị phản ánh đúng thực tế/nghiệp vụ | Số tiền khớp chứng từ |
| Completeness | Trường bắt buộc có đủ | Không thiếu order_id |
| Consistency | Các nguồn/quy tắc không mâu thuẫn | Tổng chi tiết khớp tổng đơn |
| Validity | Giá trị thuộc miền/định dạng hợp lệ | Currency code hợp lệ |
| Uniqueness | Không trùng theo khóa đã định nghĩa | Một provider transaction chỉ có một bản |
| Timeliness | Dữ liệu đến đúng hạn kỳ vọng | File settlement đến trước cutoff |
| Referential integrity | Quan hệ tham chiếu tồn tại | payment.order_id có đơn tương ứng |

Một bản ghi có thể hợp lệ về định dạng nhưng sai về nghiệp vụ. Ví dụ ngày giao hàng là một ngày hợp lệ nhưng lại trước ngày đặt hàng. Ngược lại, dữ liệu thiếu trường tùy chọn không nhất thiết là lỗi.

## 6. Profiling trước khi sửa

Profiling là bước đo lường dữ liệu hiện có trước khi quyết định hành động. Không nên bắt đầu bằng việc UPDATE những gì trông khác thường.

### 6.1. Đếm số lượng và NULL

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(order_id) AS rows_with_order_id,
    COUNT(*) FILTER (WHERE amount IS NULL) AS missing_amount,
    COUNT(*) FILTER (WHERE currency_code IS NULL) AS missing_currency
FROM staging_orders;
~~~

Cú pháp FILTER là ví dụ PostgreSQL. DBMS khác có thể dùng SUM(CASE WHEN ... THEN 1 ELSE 0 END).

### 6.2. Xem phân bố giá trị

~~~sql
SELECT status, COUNT(*) AS row_count
FROM staging_orders
GROUP BY status
ORDER BY row_count DESC;
~~~

Phân bố giúp phát hiện trạng thái lạ, viết hoa/thường không nhất quán hoặc giá trị mới chưa được hệ thống xử lý.

### 6.3. Kiểm tra miền và ràng buộc

~~~sql
SELECT *
FROM staging_orders
WHERE amount < 0
   OR currency_code NOT IN ('VND', 'USD', 'EUR')
   OR order_id IS NULL;
~~~

Truy vấn này chỉ là ví dụ. Nếu hoàn tiền được biểu diễn bằng số tiền âm, điều kiện `amount < 0` có thể hợp lệ trong một bảng ledger. Quy tắc phải dựa vào định nghĩa của bảng, không sao chép từ bảng khác.

### 6.4. Kiểm tra tính đầy đủ theo kỳ

~~~sql
SELECT
    date_trunc('day', imported_at) AS import_day,
    COUNT(*) AS imported_rows
FROM staging_orders
GROUP BY 1
ORDER BY 1;
~~~

Số dòng giảm bất thường có thể do thiếu file, thay đổi nguồn hoặc kỳ báo cáo. Nhưng không được suy ra chắc chắn dữ liệu mất chỉ từ một biểu đồ số lượng.

### 6.5. Ghi nhận baseline

Lưu kết quả profiling theo batch/run:
- Tổng số dòng.
- Số dòng hợp lệ.
- Số dòng quarantine.
- Số khóa duy nhất.
- Tổng tiền theo currency.
- Phân bố trạng thái.
- Thời điểm dữ liệu mới nhất.
- Số dòng bị thay đổi so với lần chạy trước.

Baseline giúp nhận ra thay đổi chất lượng theo thời gian và xác định liệu một lần làm sạch có cải thiện dữ liệu hay chỉ làm giảm số lượng bản ghi.

## 7. Phân loại sai lệch trước khi xử lý

Không phải mọi khác biệt đều là lỗi. Một hệ thống đối soát nên gán mã lý do có thể thống kê và điều tra.

| Mã phân loại | Tình huống | Hướng xử lý |
|---|---|---|
| MATCHED | Hai nguồn khớp theo quy tắc | Ghi nhận kết quả đối soát |
| SOURCE_ONLY | Có ở nguồn A, chưa có ở B | Chờ dữ liệu đến hoặc điều tra thiếu |
| TARGET_ONLY | Có ở B, không thấy ở A | Kiểm tra nguồn, kỳ và phạm vi |
| AMOUNT_MISMATCH | Số tiền khác | Kiểm tra phí, thuế, refund, rounding |
| CURRENCY_MISMATCH | Khác tiền tệ | Kiểm tra chuyển đổi và currency |
| STATUS_PENDING | Giao dịch chưa hoàn tất | Chờ trong thời hạn hợp lệ |
| DUPLICATE_CANDIDATE | Có nhiều bản ghi có thể trùng | Review theo khóa và bằng chứng |
| INVALID_FORMAT | Không đúng định dạng | Chuẩn hóa nếu an toàn hoặc quarantine |
| REFERENTIAL_GAP | Thiếu bản ghi được tham chiếu | Chờ, bổ sung hoặc điều tra |
| BUSINESS_CONFLICT | Nguồn mâu thuẫn về nghiệp vụ | Áp dụng authority rule hoặc review |

Mã phân loại cần ổn định để báo cáo xu hướng. Tránh chỉ lưu một cột `error = true`, vì nó không cho biết nguyên nhân và cách xử lý.

## 8. Đối soát tổng thể và đối soát từng bản ghi

Có hai mức kiểm tra bổ sung cho nhau.

### 8.1. Đối soát tổng thể (control totals)

So sánh tổng số dòng, tổng tiền, số giao dịch theo trạng thái hoặc tổng số lượng theo kỳ.

Ví dụ:

~~~sql
SELECT
    currency_code,
    COUNT(*) AS payment_count,
    SUM(amount) AS gross_amount
FROM provider_payments
WHERE occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
GROUP BY currency_code
ORDER BY currency_code;
~~~

Tổng hợp theo currency riêng, không cộng trực tiếp VND với USD. Cần thống nhất kỳ, timezone cutoff, trạng thái nào được tính và cách xử lý refund/chargeback.

### 8.2. Đối soát từng bản ghi

Tổng tiền bằng nhau không chứng minh từng giao dịch đều khớp. Một giao dịch thiếu 100.000 và một giao dịch thừa 100.000 có thể làm tổng vẫn bằng nhau.

Cần đối chiếu từng khóa, xác định:
- Có ở cả hai nguồn?
- Có đúng một bản ghi mỗi nguồn?
- Số tiền/currency/trạng thái có khớp?
- Timestamp nằm trong cửa sổ hợp lệ?
- Có reversal hoặc adjustment liên quan?

### 8.3. Đối soát hai chiều

Kiểm tra cả:
- Bản ghi có ở nguồn nhưng không có ở đích.
- Bản ghi có ở đích nhưng không tìm thấy nguồn.

Chỉ kiểm tra một chiều sẽ bỏ sót dữ liệu dư hoặc bản ghi không có nguồn gốc.

## 9. Ví dụ SQL đối soát đơn hàng và thanh toán

Giả sử có bảng orders và provider_payments với các trường cần thiết.

~~~sql
SELECT
    o.order_id,
    o.amount AS order_amount,
    p.amount AS provider_amount,
    o.currency_code AS order_currency,
    p.currency_code AS provider_currency,
    p.provider_status,
    CASE
        WHEN p.provider_transaction_id IS NULL THEN 'ORDER_ONLY'
        WHEN o.currency_code <> p.currency_code THEN 'CURRENCY_MISMATCH'
        WHEN o.amount <> p.amount THEN 'AMOUNT_MISMATCH'
        WHEN p.provider_status NOT IN ('CAPTURED', 'SETTLED') THEN 'STATUS_PENDING'
        ELSE 'MATCHED'
    END AS reconciliation_status
FROM orders AS o
LEFT JOIN provider_payments AS p
  ON p.order_id = o.order_id;
~~~

Đây là ví dụ đơn giản, cần điều chỉnh nếu:
- Một đơn có nhiều lần thanh toán.
- Có thanh toán một phần.
- Có nhiều lần capture/refund.
- Một provider transaction được phân bổ cho nhiều đơn.
- Số tiền provider là net sau phí.
- Trạng thái SETTLED đến sau CAPTURED.

Không nên JOIN chỉ theo order_id nếu quan hệ thực tế là một-nhiều rồi so sánh từng hàng như thể một-một. Trước tiên phải tổng hợp hoặc mô hình hóa đúng cardinality.

### 9.1. Tránh nhân bản dòng do JOIN một-nhiều

Nếu một đơn có ba payment event, JOIN trực tiếp sẽ tạo ba dòng cho cùng đơn. Tổng tiền đơn hàng khi cộng sau JOIN có thể bị nhân ba.

Hãy tổng hợp payment theo đơn và currency trước:

~~~sql
WITH payment_totals AS (
    SELECT
        order_id,
        currency_code,
        SUM(amount) FILTER (
            WHERE provider_status IN ('CAPTURED', 'SETTLED')
        ) AS captured_total,
        COUNT(*) FILTER (
            WHERE provider_status IN ('CAPTURED', 'SETTLED')
        ) AS captured_count
    FROM provider_payments
    GROUP BY order_id, currency_code
)
SELECT
    o.order_id,
    o.amount AS order_amount,
    p.captured_total,
    p.captured_count,
    o.currency_code,
    p.currency_code AS payment_currency
FROM orders AS o
LEFT JOIN payment_totals AS p
  ON p.order_id = o.order_id
 AND p.currency_code = o.currency_code;
~~~

Nếu có nhiều currency cho một đơn, cần xử lý theo mô hình nghiệp vụ rõ ràng thay vì ép vào một tổng duy nhất.

Để phát hiện cả payment không có order, dùng tập đã tổng hợp và đối chiếu hai chiều. Ví dụ sau phân loại sự hiện diện của order và payment; nó vẫn cần rule riêng để so sánh amount, currency và trạng thái:

~~~sql
WITH payment_totals AS (
    SELECT
        order_id,
        currency_code,
        SUM(amount) FILTER (
            WHERE provider_status IN ('CAPTURED', 'SETTLED')
        ) AS captured_total
    FROM provider_payments
    GROUP BY order_id, currency_code
)
SELECT
    COALESCE(o.order_id, p.order_id) AS order_id,
    o.amount AS order_amount,
    p.captured_total,
    CASE
        WHEN o.order_id IS NULL THEN 'PAYMENT_ONLY'
        WHEN p.order_id IS NULL THEN 'ORDER_ONLY'
        ELSE 'PRESENT_IN_BOTH'
    END AS presence_status
FROM orders AS o
FULL OUTER JOIN payment_totals AS p
  ON p.order_id = o.order_id
 AND p.currency_code = o.currency_code;
~~~

Nếu một payment chưa được gắn order_id, hoặc một order có nhiều currency, cần quy tắc riêng để xử lý các hàng có khóa NULL hay nhiều dòng theo cùng order. FULL OUTER JOIN chỉ giúp nhìn thấy hai phía; nó không tự giải quyết nghiệp vụ ghép cặp.

## 10. Đối soát tiền, phí và sai số cho phép

So sánh số tiền cần hiểu định nghĩa của từng số.

Ví dụ:
- Tổng dòng hàng.
- Giảm giá.
- Thuế.
- Phí vận chuyển.
- Phí cổng thanh toán.
- Số tiền khách trả.
- Số tiền nhà cung cấp quyết toán.
- Số tiền ghi sổ.

Các đại lượng này có thể khác nhau hợp lệ. Hãy viết phương trình nghiệp vụ:

~~~text
customer_payable =
    merchandise_subtotal
  - discount
  + tax
  + shipping_fee

provider_settlement =
    captured_amount
  - provider_fee
  - refund_amount
  - chargeback_amount
~~~

Hai số chỉ nên so sánh trực tiếp khi chúng cùng định nghĩa và cùng currency.

### 10.1. Dùng NUMERIC cho giá trị tài chính

Không chuyển tiền sang float để đối soát. Dùng kiểu decimal có precision/scale được thống nhất, cùng currency.

### 10.2. Tolerance phải có căn cứ

Một số hệ thống cần tolerance do quy tắc làm tròn hoặc chuyển đổi. Tolerance phải:
- Được quy định theo nghiệp vụ.
- Theo currency hoặc đơn vị đo.
- Có lý do và phiên bản quy tắc.
- Không che giấu chênh lệch bất thường.

Không dùng một điều kiện chung kiểu `ABS(a-b) < 1000` cho mọi loại tiền và giao dịch.

### 10.3. Làm tròn ở đúng cấp

Có thể làm tròn từng dòng, từng hóa đơn hoặc tổng kỳ. Những cách này có thể cho kết quả khác. Đối soát phải sử dụng cùng chính sách rounding với hệ thống tạo ra giá trị được so sánh.

## 11. Đối soát theo thời gian và dữ liệu đến muộn

Dữ liệu phân tán không nhất thiết đến theo thứ tự thời gian nghiệp vụ.

Một payment có thể:
1. Xảy ra lúc 23:59.
2. Provider xác nhận sau vài giây.
3. Webhook bị retry.
4. File settlement đến vào sáng hôm sau.
5. Sổ cái ghi nhận theo ngày làm việc tiếp theo.

### 11.1. Phân biệt event time và ingestion time

- **Event time:** thời điểm sự kiện thực sự xảy ra theo nguồn.
- **Ingestion time:** thời điểm hệ thống nhận dữ liệu.
- **Processing time:** thời điểm job xử lý dữ liệu.
- **Business date:** ngày nghiệp vụ theo timezone/quy tắc chốt sổ.

Lưu riêng các thời điểm khi cần. Không dùng thời điểm import làm đại diện cho thời điểm giao dịch.

### 11.2. Cutoff và grace period

Mỗi quy trình cần quy định:
- Múi giờ dùng để xác định kỳ.
- Thời điểm chốt.
- Thời hạn chờ dữ liệu đến muộn.
- Khi nào một mismatch chuyển từ pending sang exception.
- Cách xử lý bản ghi đến sau khi kỳ đã đóng.

Một giao dịch chưa xuất hiện trước cutoff có thể chỉ là `PENDING_SOURCE`, chưa phải `MISSING_PERMANENTLY`.

### 11.3. Late-arriving data và backfill

Khi dữ liệu đến muộn:
- Ghi nhận thời điểm nhận thực tế.
- Gắn lại đúng kỳ nghiệp vụ nếu quy tắc yêu cầu.
- Tạo adjustment hoặc chạy lại đối soát có version.
- Giữ lịch sử kết quả đối soát trước đó.
- Không âm thầm sửa báo cáo đã phát hành.

## 12. Chuẩn hóa biểu diễn mà không thay đổi định danh

Chuẩn hóa có ích khi đưa dữ liệu về một định dạng thống nhất, nhưng có thể gây hỏng dữ liệu nếu áp dụng sai.

### 12.1. Trim khoảng trắng

Với trường tên hoặc địa chỉ, khoảng trắng đầu/cuối thường không mang ý nghĩa:

~~~sql
SELECT
    raw_name,
    BTRIM(raw_name) AS normalized_name
FROM staging_customers;
~~~

Nhưng với mật khẩu, chữ ký, mã token hoặc chuỗi opaque, không được tự trim nếu hợp đồng yêu cầu giữ nguyên byte/character.

### 12.2. Chữ hoa/thường

Mã tiền tệ, mã quốc gia có thể được chuẩn hóa uppercase nếu tiêu chuẩn định nghĩa như vậy. Tên người và tên tổ chức không nên tự động viết hoa toàn bộ vì có thể làm thay đổi cách viết chính thức.

~~~sql
SELECT UPPER(BTRIM(currency_code))
FROM staging_payments;
~~~

### 12.3. Unicode và dấu tiếng Việt

Hai chuỗi nhìn giống nhau có thể có cách mã hóa Unicode khác nhau, ví dụ ký tự có dấu được biểu diễn bằng một code point dựng sẵn hoặc ký tự cơ sở cộng combining mark.

Nếu cần so sánh chuỗi:
- Xác định normalization form phù hợp ở tầng ứng dụng.
- Dùng collation phù hợp với mục đích so sánh.
- Giữ giá trị gốc khi cần hiển thị hoặc audit.
- Không coi hai tên gần giống là cùng một người chỉ dựa vào so sánh text.

### 12.4. Số 0 ở đầu

Mã bưu chính, mã khách hàng, số tài khoản, mã vùng và số chứng từ có thể là định danh dạng chuỗi. Không chuyển sang integer chỉ vì chúng gồm chữ số.

Ví dụ `001245` có thể khác `1245`. Nếu chuyển thành số, số 0 đầu sẽ mất và không thể khôi phục chắc chắn.

### 12.5. Chuẩn hóa địa chỉ và điện thoại

Có thể tạo cột canonical cho dạng chuẩn, nhưng phải giữ raw value:
- phone_raw
- phone_normalized
- country_code
- normalization_rule_version

Không tự thêm mã quốc gia khi không biết quốc gia; không tự sửa số thiếu chữ số dựa trên phỏng đoán.

## 13. Phát hiện trùng lặp và ghép thực thể

Hai dòng giống nhau không nhất thiết là bản sao. Cần phân biệt duplicate event với duplicate entity.

### 13.1. Duplicate event

Một webhook thanh toán được gửi lại ba lần với cùng event ID. Đây có thể là retry của cùng một sự kiện. Có thể dùng khóa duy nhất nguồn để chống nạp lặp.

~~~sql
CREATE UNIQUE INDEX uq_provider_event
ON provider_events (provider_code, provider_event_id);
~~~

Nếu provider không cung cấp event ID ổn định, cần thiết kế khóa idempotency dựa trên hợp đồng nguồn; không tự ghép bằng timestamp gần đúng mà không phân tích.

### 13.2. Duplicate entity

Hai hồ sơ khách hàng có cùng số điện thoại có thể:
- Là cùng một người.
- Là người thân dùng chung số.
- Là số điện thoại doanh nghiệp.
- Là số đã được tái cấp.
- Là dữ liệu nhập sai.

Do đó, không xóa một hồ sơ chỉ vì một trường trùng.

### 13.3. Exact duplicate theo khóa nghiệp vụ

~~~sql
SELECT
    provider_code,
    provider_transaction_id,
    COUNT(*) AS copies
FROM staging_provider_payments
GROUP BY provider_code, provider_transaction_id
HAVING COUNT(*) > 1;
~~~

Truy vấn này phát hiện trùng theo khóa đã chọn. Nó không tự chứng minh các dòng hoàn toàn giống nhau hay có thể xóa an toàn.

### 13.4. Candidate matching và fuzzy matching

Khi không có khóa chung, có thể tạo danh sách ứng viên dựa trên:
- Tên chuẩn hóa.
- Email.
- Số điện thoại.
- Ngày sinh.
- Địa chỉ.
- Mã định danh khác.

Các tín hiệu có độ tin cậy khác nhau. Một địa chỉ giống nhau ở chung cư không chứng minh hai hồ sơ cùng người. Fuzzy matching nên tạo candidate để review, không tự động hợp nhất mọi trường hợp.

### 13.5. Chọn bản ghi chuẩn (survivorship)

Khi xác nhận hai hồ sơ cùng một thực thể, cần quy tắc chọn giá trị:
- Nguồn có thẩm quyền cho trường đó.
- Giá trị đã được xác minh.
- Thời điểm có hiệu lực.
- Độ đầy đủ.
- Lịch sử thay đổi.
- Quy tắc giữ dữ liệu theo pháp lý/nghiệp vụ.

Không dùng quy tắc “bản ghi cập nhật gần nhất thắng” cho mọi trường. Dữ liệu mới hơn có thể là bản nhập sai hoặc được sửa từ nguồn ít tin cậy hơn.

## 14. NULL, missing, empty và giá trị không áp dụng

Đối soát thường gặp dữ liệu thiếu. Cần hiểu các trạng thái khác nhau:

| Trạng thái | Ví dụ | Ý nghĩa có thể có |
|---|---|---|
| SQL NULL | phone IS NULL | Chưa biết, không có hoặc không áp dụng theo hợp đồng |
| Missing | API không gửi key | Không cập nhật hoặc nguồn không cung cấp |
| Empty string | phone = chuỗi rỗng | Có chuỗi rỗng, có thể là dữ liệu lỗi hoặc giá trị hợp lệ |
| Unknown code | region_code = mã không xác định | Có giá trị nhưng không thuộc danh mục |
| Not applicable | Loại khách không có mã thuế | Trường không áp dụng |
| Redacted | Giá trị bị che theo chính sách | Có dữ liệu nhưng không được hiển thị |

Không thay tất cả trạng thái này bằng NULL. Nếu cần phân biệt unknown và not applicable, có thể dùng thêm status/reason hoặc mô hình hóa riêng.

### 14.1. Không tự điền giá trị thiếu bằng giá trị phổ biến nhất

Điền tỉnh thành phổ biến nhất, ngày hiện tại hoặc số 0 để “đủ dữ liệu” làm tăng completeness giả tạo nhưng giảm accuracy. Chỉ bổ sung khi có nguồn hoặc quy tắc nghiệp vụ được phê duyệt.

### 14.2. Default chỉ dùng khi đúng ý nghĩa

Default FALSE cho cờ marketing có thể có nghĩa từ chối mặc định. Default CURRENT_TIMESTAMP có thể hợp lý cho thời điểm tạo bản ghi. Nhưng không dùng default để che trường bắt buộc mà nguồn không cung cấp.

## 15. Staging, canonical data và quarantine

Một kiến trúc an toàn thường tách ba lớp:

1. **Raw/staging:** lưu dữ liệu nhận được gần nguyên bản, kèm nguồn, batch, thời gian nhận.
2. **Canonical/curated:** dữ liệu đã validate, chuẩn hóa và ánh xạ vào mô hình thống nhất.
3. **Quarantine:** bản ghi chưa đủ điều kiện hoặc cần review.

~~~mermaid
flowchart TD
    A[Source systems / files / APIs] --> B[Raw landing / staging]
    B --> C[Profiling and validation]
    C -->|Valid and understood| D[Canonical data]
    C -->|Invalid or ambiguous| E[Quarantine]
    D --> F[Reconciliation]
    E --> G[Review and evidence]
    G -->|Approved correction| D
    F --> H[Reconciliation result and audit]
~~~

### 15.1. Giữ dữ liệu gốc

Raw layer nên giữ:
- Source system.
- Source record ID.
- Batch/file ID.
- Payload hoặc các trường gốc theo chính sách.
- Ingestion timestamp.
- Schema/version nguồn.
- Checksum nếu phù hợp.

Giữ raw data giúp có thể chạy lại quy trình với quy tắc mới và giải thích vì sao canonical value khác source value.

### 15.2. Quarantine không phải thùng rác

Quarantine là vùng cách ly có trạng thái và người chịu trách nhiệm. Mỗi bản ghi cần:
- Mã lý do.
- Thời điểm phát hiện.
- Batch/run.
- Trạng thái review.
- Người xử lý.
- Bằng chứng.
- Quyết định giữ, sửa, loại hoặc yêu cầu nguồn gửi lại.

Không xóa bản ghi quarantine theo lịch ngắn nếu nó còn là bằng chứng của một vấn đề chưa giải quyết; áp dụng chính sách retention phù hợp.

### 15.3. Canonical không nhất thiết ghi đè raw

Giữ cả raw value và normalized value khi việc chuẩn hóa có thể ảnh hưởng diễn giải. Ví dụ tên hiển thị gốc và tên dùng để tìm kiếm có thể là hai cột khác nhau.

## 16. Sửa dữ liệu có kiểm soát

Mỗi thay đổi dữ liệu cần trả lời:
- Giá trị nào sai?
- Bằng chứng nào xác nhận giá trị đúng?
- Ai/logic nào quyết định?
- Quy tắc nào được áp dụng?
- Thay đổi ảnh hưởng đến báo cáo hoặc hệ thống downstream nào?
- Có thể khôi phục giá trị trước không?

### 16.1. Không sửa trực tiếp nguồn gốc nếu không có quyền

Nếu lỗi xuất phát từ hệ thống nguồn, có thể cần sửa tại nguồn để tránh lỗi tái diễn. Một data warehouse không nên âm thầm sửa dữ liệu rồi làm cho nguồn và đích không thể giải thích chênh lệch.

### 16.2. Lưu before/after và reason

Một bảng audit minh họa:

~~~sql
CREATE TABLE data_correction_audit (
    correction_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_key TEXT NOT NULL,
    field_name TEXT NOT NULL,
    old_value JSONB,
    new_value JSONB,
    reason_code TEXT NOT NULL,
    evidence_ref TEXT,
    changed_by TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    rule_version TEXT
);
~~~

Không phải mọi hệ thống đều cần lưu mọi trường dưới dạng JSONB; có thể dùng bảng audit chuyên biệt hoặc event log. Cần kiểm soát dữ liệu nhạy cảm trong before/after.

### 16.3. Correction khác deletion

Nếu một bản ghi bị xác nhận là duplicate, có thể:
- Đánh dấu superseded/merged.
- Liên kết bản ghi trùng với canonical record.
- Giữ lịch sử và nguồn gốc.
- Chặn sử dụng bản ghi cũ trong truy vấn nghiệp vụ.

Chỉ xóa vật lý khi chính sách retention, pháp lý và dependency cho phép. Với ledger hoặc audit events, thường cần reversal/adjustment thay vì xóa bút toán cũ.

## 17. Idempotency và chạy lại an toàn

Một quy trình ETL/reconciliation có thể bị retry do timeout hoặc worker khởi động lại. Nếu chạy lại tạo thêm correction hoặc cộng tiền lần nữa, dữ liệu sẽ sai.

**Idempotency** nghĩa là cùng một yêu cầu/batch được áp dụng nhiều lần nhưng không tạo thêm tác động nghiệp vụ ngoài dự kiến.

### 17.1. Khóa idempotency

Dùng định danh ổn định cho:
- Source event.
- Import batch.
- Reconciliation run.
- Correction request.

Ví dụ:

~~~sql
CREATE TABLE imported_batches (
    source_code TEXT NOT NULL,
    batch_id TEXT NOT NULL,
    file_checksum TEXT NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_code, batch_id)
);
~~~

Khi nhận lại batch cùng ID, kiểm tra checksum:
- Cùng ID và cùng checksum: có thể coi là retry của cùng nội dung.
- Cùng ID nhưng checksum khác: cần báo conflict, không ghi đè âm thầm.
- ID mới nhưng nội dung giống: cần quy tắc nguồn xác định đó là batch mới hay gửi lại.

### 17.2. Upsert phải có điều kiện

INSERT ... ON CONFLICT DO UPDATE hữu ích nhưng không phải giấy phép ghi đè mọi cột. Chỉ cập nhật trường mà nguồn có thẩm quyền và phiên bản dữ liệu mới hơn theo quy tắc rõ.

Không cho một file cũ chạy lại ghi đè trạng thái mới hơn của đơn hàng.

### 17.3. Correction cần idempotency riêng

Mỗi correction nên có correction_request_id hoặc khóa duy nhất theo thực thể, trường, quy tắc và phiên bản. Chạy lại cùng correction không được tạo thêm adjustment lặp.

## 18. Giao dịch, khóa và tính nhất quán khi làm sạch

Một batch làm sạch có thể thay đổi nhiều hàng liên quan. Cần tránh trạng thái nửa chừng.

### 18.1. Dùng transaction cho một đơn vị công việc hợp lý

~~~sql
BEGIN;

-- Kiểm tra và ghi nhận correction đã được duyệt.
-- Cập nhật canonical record với điều kiện trạng thái hiện tại vẫn phù hợp.
-- Ghi audit record trong cùng transaction.

COMMIT;
~~~

Nếu một bước thất bại, ROLLBACK để tránh dữ liệu chỉ được cập nhật một nửa.

### 18.2. Guarded update

Đừng update theo ID mà không kiểm tra trạng thái hiện tại:

~~~sql
UPDATE orders
SET reconciliation_status = 'MATCHED',
    reconciled_at = CURRENT_TIMESTAMP
WHERE order_id = 1001
  AND reconciliation_status = 'PENDING';
~~~

Ứng dụng cần kiểm tra số dòng bị ảnh hưởng. Nếu bằng 0, trạng thái có thể đã đổi, bản ghi không tồn tại hoặc điều kiện không còn đúng. Cần đọc lại và phân loại, không retry mù.

### 18.3. Concurrent workers

Nếu hai worker cùng xử lý một batch hoặc một thực thể:
- Dùng unique constraint để bảo vệ khóa idempotency.
- Dùng row lock hoặc cơ chế claim công việc phù hợp.
- Xử lý deadlock/retry có giới hạn.
- Không giữ transaction mở quá lâu trong lúc chờ người review.
- Dùng optimistic version nếu cần phát hiện cập nhật đồng thời.

### 18.4. Không biến một transaction thành batch vô hạn

Batch lớn có thể giữ lock lâu, tăng WAL, làm phình bảng và gây ảnh hưởng ứng dụng. Chia theo partition/khoảng khóa hoặc batch ID, có checkpoint tiến độ và khả năng resume.

## 19. Reconciliation run, trạng thái và lịch sử

Đối soát nên là một quy trình có danh tính và version, không chỉ là một truy vấn tạm thời.

Ví dụ bảng run:

~~~sql
CREATE TABLE reconciliation_runs (
    run_id UUID PRIMARY KEY,
    source_a TEXT NOT NULL,
    source_b TEXT NOT NULL,
    business_period DATE NOT NULL,
    rule_version TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    run_status TEXT NOT NULL,
    matched_count BIGINT,
    exception_count BIGINT,
    notes TEXT
);
~~~

Mỗi kết quả nên tham chiếu run_id và ghi:
- Khóa đối chiếu.
- Mã kết quả.
- Giá trị từ nguồn A/B.
- Chênh lệch nếu có.
- Rule version.
- Thời điểm đánh giá.
- Trạng thái xử lý tiếp theo.

### 19.1. Không ghi đè kết quả run cũ

Nếu quy tắc thay đổi, chạy lại với rule_version mới. Giữ kết quả trước để giải thích vì sao cùng dữ liệu có thể được phân loại khác nhau ở hai lần chạy.

### 19.2. Trạng thái exception

Một exception có thể đi qua:
OPEN → INVESTIGATING → WAITING_SOURCE → APPROVED_CORRECTION → RESOLVED

Tên trạng thái cụ thể tùy tổ chức. Điều quan trọng là trạng thái có nghĩa rõ và chuyển trạng thái được kiểm soát.

Không tự đóng exception chỉ vì lần chạy tiếp theo không nhìn thấy nó; có thể do dữ liệu nguồn đã bị lọc hoặc kỳ đối soát thay đổi.

## 20. Bảo vệ dữ liệu nhạy cảm trong quá trình làm sạch

Dữ liệu chất lượng kém đôi khi chứa thông tin cá nhân, tài khoản hoặc dữ liệu thanh toán. Quá trình profiling và quarantine cũng phải tuân thủ quyền truy cập.

Nguyên tắc:
- Chỉ hiển thị các cột cần thiết cho người review.
- Mask/tokenize dữ liệu nhạy cảm khi có thể.
- Không ghi toàn bộ payload cá nhân vào log lỗi.
- Giới hạn quyền truy cập raw/quarantine.
- Mã hóa dữ liệu lưu trữ và truyền tải theo chính sách.
- Ghi audit khi truy cập hoặc xuất dữ liệu.
- Áp dụng retention và deletion theo yêu cầu pháp lý/nghiệp vụ.

Không dùng một file CSV chứa toàn bộ dữ liệu khách hàng làm công cụ debug mặc định. Hãy tạo sample tối thiểu đã che thông tin.

## 21. Đo lường hiệu quả đối soát và làm sạch

Không đánh giá thành công chỉ bằng số dòng đã sửa hoặc số exception giảm. Có thể giảm exception bằng cách bỏ qua dữ liệu, làm tròn sai hoặc gộp nhầm thực thể.

Một số chỉ số hữu ích:

| Chỉ số | Cách hiểu |
|---|---|
| Match rate | Tỷ lệ bản ghi khớp theo rule đã công bố |
| Exception rate | Tỷ lệ bản ghi cần điều tra |
| Duplicate candidate rate | Tỷ lệ bản ghi có khả năng trùng |
| Confirmed duplicate rate | Tỷ lệ duplicate được xác minh |
| Quarantine aging | Thời gian bản ghi nằm trong quarantine |
| Late arrival rate | Tỷ lệ dữ liệu đến sau cutoff |
| Correction rate | Tỷ lệ bản ghi cần correction |
| Reopen rate | Tỷ lệ exception đã đóng nhưng mở lại |
| False merge rate | Tỷ lệ gộp nhầm thực thể |
| Data loss indicator | Số bản ghi/giá trị không còn truy vết được |

Luôn giữ mẫu số, kỳ đo và định nghĩa chỉ số. Match rate 99% có thể không tốt nếu 1% còn lại chứa toàn bộ giao dịch giá trị lớn hoặc dữ liệu nhạy cảm.

## 22. Ví dụ quy trình đầu cuối cho một batch thanh toán

Giả sử nhận file thanh toán hàng ngày từ provider.

### Bước 1: Tiếp nhận raw

- Lưu file/payload theo batch ID.
- Tính checksum.
- Ghi source code, thời gian nhận, schema version.
- Không sửa nội dung gốc.

### Bước 2: Kiểm tra batch

- Định dạng file đúng?
- Header/cột bắt buộc đủ?
- Kỳ dữ liệu đúng?
- Checksum và batch ID có bị trùng?
- Tổng số dòng và control total có sẵn?

### Bước 3: Nạp staging

Nạp mọi dòng vào staging, giữ raw value và số dòng nguồn. Lỗi parse nên được ghi nhận theo dòng thay vì làm mất dấu toàn bộ file.

### Bước 4: Profiling và validation

- Thiếu provider transaction ID?
- Currency ngoài danh mục?
- Timestamp parse được?
- Amount có đúng scale?
- Status thuộc tập hợp hợp lệ?
- Trùng khóa nguồn?

### Bước 5: Phân loại

- Valid: tiếp tục đối soát.
- Pending/late: chờ trong grace period.
- Invalid: quarantine.
- Duplicate candidate: kiểm tra event ID và checksum.
- Conflict: chuyển review theo thẩm quyền nguồn.

### Bước 6: Đối soát

- So khóa provider với payment nội bộ.
- So amount/currency theo định nghĩa.
- So trạng thái và thời gian.
- So control totals theo currency/kỳ.
- Tạo exception cho unmatched hoặc mismatch.

### Bước 7: Correction được duyệt

- Lưu evidence và reason.
- Tạo correction request có idempotency key.
- Cập nhật canonical record có guarded condition.
- Ghi audit trong cùng transaction.
- Không xóa raw record.

### Bước 8: Đóng run và báo cáo

- Ghi matched/exception/quarantine counts.
- Ghi rule version và thời điểm cutoff.
- Giữ kết quả run.
- Xuất danh sách exception cho người phụ trách.
- Theo dõi late arrivals và exception mở lâu.

## 23. Những lỗi thường gặp

**“Hai tổng bằng nhau nghĩa là dữ liệu khớp.”** Không. Một số giao dịch thiếu và giao dịch khác thừa có thể triệt tiêu nhau. Cần đối soát cả control totals lẫn từng khóa.

**“Bản ghi nào không tìm thấy ở nguồn kia là sai.”** Không. Có thể là dữ liệu đến muộn, khác kỳ, khác phạm vi hoặc nguồn chưa phát sự kiện.

**“Dòng trùng là có thể xóa một dòng.”** Không. Phải phân biệt retry event, duplicate entity và nhiều giao dịch hợp lệ có giá trị giống nhau.

**“Bản ghi mới nhất luôn đúng.”** Không. Authority và thời điểm hiệu lực quan trọng hơn timestamp cập nhật đơn thuần.

**“Chuẩn hóa chuỗi là vô hại.”** Không. Trim, uppercase, Unicode normalization hoặc bỏ số 0 đầu có thể làm đổi mã/định danh.

**“Thiếu dữ liệu thì điền giá trị phổ biến nhất.”** Không. Điều đó tạo accuracy giả. Chỉ bổ sung khi có nguồn hoặc quy tắc được phê duyệt.

**“Mọi NULL đều có nghĩa giống nhau.”** Không. Unknown, not applicable, redacted, missing và empty có thể cần phân biệt.

**“Sai số tiền nhỏ có thể bỏ qua.”** Chỉ khi có tolerance được quy định theo currency, phép tính và quy tắc rounding. Không tự đặt ngưỡng chung.

**“Có thể sửa trực tiếp dữ liệu raw để báo cáo đẹp hơn.”** Không. Giữ raw và tạo canonical/correction layer có thể truy vết.

**“Chạy lại batch sẽ cho cùng kết quả nên không cần idempotency.”** Retry có thể tạo duplicate hoặc cộng adjustment lần nữa. Phải có khóa và trạng thái xử lý.

**“Một UPDATE chạy thành công nghĩa là đã sửa đúng.”** Không. Phải kiểm tra số dòng, điều kiện trước đó, audit và kết quả sau cập nhật.

**“Xóa duplicate là đủ, không cần lưu lịch sử.”** Không. Cần giữ liên kết bản ghi gốc, canonical record, bằng chứng và quyết định merge.

**“Quarantine là nơi bỏ các dòng lỗi.”** Không. Nó cần owner, reason, lifecycle, retention và quy trình giải quyết.

**“Một transaction càng lớn càng an toàn.”** Không. Transaction quá dài giữ lock và gây ảnh hưởng hệ thống; cần batch nhỏ, checkpoint và resume.

**“Giảm exception rate luôn là cải thiện.”** Không nếu false match, false merge hoặc data loss tăng. Theo dõi accuracy, false merge và auditability cùng lúc.

## 24. Bài tập thực hành

### Bài 1. Đối soát hai chiều

Nguồn A có 1.000 payment, nguồn B có 998 payment. Có thể kết luận B thiếu đúng hai giao dịch không?

*Đáp án:* Chưa thể. Có thể có bản ghi dư ở B, duplicate ở một nguồn hoặc khác phạm vi/kỳ. Phải so khóa hai chiều và kiểm tra duplicates.

### Bài 2. Tổng tiền khớp

Tổng tiền của hai hệ thống bằng nhau nhưng một giao dịch 100.000 thiếu và giao dịch khác thừa 100.000. Phép kiểm tra nào phát hiện?

*Đáp án:* Đối soát từng bản ghi theo business key; control total đơn thuần không phát hiện được.

### Bài 3. Nhiều payment trên một order

Một đơn có một lần authorize, hai lần capture và một lần refund. Vì sao JOIN trực tiếp orders với payment events rồi SUM order.amount có thể sai?

*Đáp án:* Quan hệ một-nhiều nhân bản hàng order. Cần tổng hợp payment events theo đúng loại sự kiện và currency trước khi so sánh.

### Bài 4. Mã có số 0 đầu

Mã khách hàng 001245 được chuyển thành integer 1245. Có thể phục hồi mã ban đầu chắc chắn không?

*Đáp án:* Không, số 0 đầu đã mất và có thể có nhiều biểu diễn gốc. Mã định danh nên được lưu dạng chuỗi theo hợp đồng.

### Bài 5. Khách hàng cùng số điện thoại

Hai hồ sơ có cùng số điện thoại. Có nên tự động gộp không?

*Đáp án:* Không. Số có thể dùng chung hoặc được tái cấp. Cần nhiều tín hiệu, authority rule và review theo mức rủi ro.

### Bài 6. Dữ liệu đến muộn

Webhook xác nhận thanh toán đến sau cutoff 10 phút. Có nên đánh dấu giao dịch missing permanently ngay tại cutoff không?

*Đáp án:* Không nếu SLA/grace period cho phép đến muộn. Phân loại pending/late, chờ theo quy tắc rồi mới nâng thành exception.

### Bài 7. Chuẩn hóa tên

Có nên uppercase toàn bộ tên khách hàng để chuẩn hóa?

*Đáp án:* Không mặc định. Có thể tạo normalized search key riêng; giữ tên hiển thị gốc và tôn trọng cách viết chính thức.

### Bài 8. NULL và missing

Một PATCH không có trường address, một PATCH có address = null. Hai request có nên tạo cùng một UPDATE không?

*Đáp án:* Không nhất thiết. Missing thường giữ nguyên; explicit null có thể yêu cầu xóa theo API contract.

### Bài 9. Quarantine

Một dòng thiếu currency code. Có nên mặc định VND vì 95% dữ liệu nguồn là VND?

*Đáp án:* Không. Tần suất không phải bằng chứng cho dòng cụ thể. Quarantine hoặc bổ sung từ nguồn đáng tin cậy.

### Bài 10. Tolerance

Một payment khác order amount 500 đơn vị. Có thể chấp nhận nếu tolerance chung là 1.000 không?

*Đáp án:* Chỉ khi quy tắc đã được phê duyệt cho currency, phí, rounding và loại giao dịch. Không dùng ngưỡng chung không có căn cứ.

### Bài 11. Retry batch

Một batch được xử lý hai lần do worker timeout. Cần cơ chế gì để không ghi hai lần?

*Đáp án:* Batch ID/idempotency key, unique constraint và trạng thái xử lý; cùng ID/checksum phải nhận diện retry thay vì tạo lần nhập mới.

### Bài 12. Correction audit

Một nhân viên sửa amount nhưng chỉ lưu giá trị mới. Những thông tin nào còn thiếu?

*Đáp án:* Giá trị cũ, reason code, evidence, người thực hiện, thời điểm, nguồn, rule version và correction request ID.

### Bài 13. Source of truth

CRM mới cập nhật địa chỉ hôm nay, nhưng hợp đồng đã ký tháng trước cần giữ địa chỉ tại ngày ký. Nguồn nào và thời điểm nào cần dùng?

*Đáp án:* Cần giữ snapshot/giá trị có hiệu lực tại thời điểm hợp đồng; địa chỉ hiện tại của CRM không tự thay thế dữ liệu lịch sử.

### Bài 14. Deduplication

Hai event giống hệt payload nhưng có hai event ID khác nhau. Có thể chắc chắn là duplicate không?

*Đáp án:* Không. Có thể là hai sự kiện hợp lệ có cùng nội dung. Cần hiểu semantics event ID và nguồn phát.

### Bài 15. Guarded update

Một UPDATE có điều kiện status = PENDING nhưng ảnh hưởng 0 hàng. Nên làm gì?

*Đáp án:* Đọc trạng thái hiện tại và phân loại conflict/no-op/already processed; không lặp lại update mù.

### Bài 16. Data quality metrics

Match rate tăng từ 96% lên 99% nhưng false merge tăng. Có thể kết luận chất lượng tốt hơn không?

*Đáp án:* Không. Match rate tăng có thể do ghép quá rộng. Theo dõi false merge, accuracy, exception reopen và auditability.

### Bài 17. Chọn raw hay canonical

Một nguồn gửi tên có khoảng trắng đầu/cuối. Có nên sửa trực tiếp raw value?

*Đáp án:* Không. Giữ raw value; tạo normalized value riêng với rule version và có thể truy vết.

### Bài 18. Đối soát theo kỳ

Một giao dịch xảy ra 23:59 theo giờ Việt Nam nhưng được ghi vào provider settlement ngày hôm sau UTC. Vì sao có thể lệch báo cáo ngày?

*Đáp án:* Hai bên dùng timezone/cutoff khác nhau. Cần định nghĩa business date, event time, settlement date và timezone của kỳ.

### Bài 19. Bản ghi trùng trong ledger

Một bút toán bị ghi nhầm. Có nên DELETE hàng ledger cũ?

*Đáp án:* Thường cần reversal/adjustment có liên kết tới bút toán gốc để giữ audit trail, theo quy tắc kế toán và hệ thống.

### Bài 20. Thiết kế quy trình

Hãy nêu các bước xử lý file provider có dòng hợp lệ, dòng trùng, dòng thiếu khóa và dòng lệch số tiền.

*Đáp án gợi ý:* Lưu raw và batch metadata; validate/profiling; nhận diện duplicate theo khóa nguồn; đưa dòng thiếu khóa vào quarantine; đối soát dòng hợp lệ theo khóa, currency, amount và trạng thái; tạo exception cho mismatch; chỉ correction sau khi có evidence/approval; ghi audit và chạy idempotently.

## 25. Checklist vận hành đối soát và làm sạch

- [ ] Đã định nghĩa nguồn, phạm vi, kỳ và thẩm quyền từng trường.
- [ ] Khóa đối chiếu có phạm vi uniqueness rõ.
- [ ] Đã phân biệt event time, ingestion time, processing time và business date.
- [ ] Đã profiling trước khi thay đổi dữ liệu.
- [ ] Có kiểm tra tổng thể và kiểm tra từng bản ghi.
- [ ] JOIN đúng cardinality; không nhân bản dòng một-nhiều.
- [ ] Amount được so sánh cùng currency, scale và quy tắc rounding.
- [ ] Late-arriving data có cutoff/grace period.
- [ ] Sai lệch được phân loại bằng reason code.
- [ ] Raw data được giữ theo retention policy.
- [ ] Canonical values có thể truy về nguồn và rule version.
- [ ] Chuẩn hóa không làm thay đổi định danh hoặc dữ liệu hiển thị gốc.
- [ ] Duplicate candidate được xác minh trước khi merge.
- [ ] Missing, NULL, empty và not applicable được phân biệt.
- [ ] Bản ghi không đủ bằng chứng được quarantine.
- [ ] Correction có before/after, reason, evidence và người chịu trách nhiệm.
- [ ] Có idempotency key và unique constraints để chống xử lý lặp.
- [ ] Update có điều kiện và kiểm tra row count.
- [ ] Transaction và batch size phù hợp với tải hệ thống.
- [ ] Reconciliation run lưu kỳ, cutoff, rule version và kết quả.
- [ ] Có chỉ số false merge, reopen, late arrival và data loss.
- [ ] Dữ liệu nhạy cảm được mask và giới hạn quyền truy cập.
- [ ] Có quy trình review và xử lý exception còn mở.

## 26. Ghi nhớ

- **Đối soát** so sánh dữ liệu giữa nguồn hoặc bước nghiệp vụ; **làm sạch** phát hiện và xử lý vấn đề chất lượng theo quy tắc có thể giải thích.
- Xác định **source of truth theo trường, phạm vi và thời điểm**; không có một nguồn luôn đúng cho mọi thuộc tính.
- Đối soát cần cả **control totals** và **row-level matching**. Tổng bằng nhau không chứng minh từng giao dịch khớp.
- Chọn **business key** có phạm vi rõ; không làm mất số 0 đầu hoặc thay đổi mã định danh khi chuẩn hóa.
- Phân biệt **late data, pending, mismatch, duplicate và invalid** trước khi hành động.
- Profiling và validation phải diễn ra trước UPDATE; giữ baseline để đo thay đổi chất lượng.
- Chuẩn hóa chỉ thay đổi biểu diễn khi an toàn; giữ raw value, canonical value và rule version khi cần truy vết.
- **Duplicate candidate không đồng nghĩa duplicate đã xác nhận**; không gộp người hoặc xóa sự kiện chỉ dựa trên một trường trùng.
- **NULL, missing, empty, not applicable và redacted** có thể mang ý nghĩa khác nhau; không tự điền giá trị phỏng đoán.
- Dùng staging, canonical và quarantine để tách dữ liệu gốc, dữ liệu đã kiểm tra và dữ liệu cần review.
- Correction phải có evidence, reason, before/after và audit trail; ledger thường dùng reversal/adjustment thay vì xóa lịch sử.
- Quy trình cần **idempotency, transaction, guarded update và unique constraints** để chạy lại an toàn.
- Đo cả match rate lẫn false merge, exception aging, late arrival và dấu hiệu mất dữ liệu.

Đối soát và làm sạch dữ liệu tốt không cố ép mọi nguồn thành một kết quả giống nhau. Nó làm rõ nguồn nào nói gì, khác biệt nào hợp lệ, sai lệch nào cần xử lý và bằng chứng nào hỗ trợ mỗi thay đổi. Khi giữ được raw data, quy tắc, lịch sử và trách nhiệm xử lý, dữ liệu chuẩn mới có thể được tin cậy trong vận hành và ra quyết định.
