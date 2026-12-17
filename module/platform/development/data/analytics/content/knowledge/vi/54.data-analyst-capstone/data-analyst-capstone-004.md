# Tính tay đơn A có hai dòng hàng 60 và 40 với hai lần thu 70 và 30 trong tháng 1

## 1. Mục tiêu của bài capstone

Bài thực hành này yêu cầu người học tự đối soát một đơn hàng đơn giản bằng phép tính tay trước khi chuyển logic sang SQL, Python hoặc R. Một đơn có hai dòng hàng trị giá 60 và 40; trong tháng 1 có hai lần thu lần lượt 70 và 30. Nhiệm vụ là xác định tổng giá trị đơn, tổng tiền đã thu, số dư còn phải thu và cách trình bày kết quả sao cho không nhầm lẫn giữa đơn hàng, thanh toán và doanh thu.

Đây là một bài nhỏ nhưng thể hiện đúng công việc cốt lõi của Data Analyst: xác định grain, đọc đúng dữ kiện, nêu giả định, tính toán có thể kiểm tra và giải thích điều gì chưa thể kết luận. Nếu tổng hợp sai grain hoặc nối hai bảng chi tiết trực tiếp, một phép tính tưởng đơn giản cũng có thể tạo ra kết quả sai.

Trong mô-đun **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Bài thuộc chương **Dự án tổng hợp Data Analyst**, tập trung vào việc biến một tình huống giao dịch thành bảng đối soát và một kết luận ngắn gọn, có căn cứ.

## 2. Đề bài và dữ kiện

Đơn hàng **A** có hai dòng hàng:

| Đơn hàng | Dòng hàng | Giá trị dòng |
| --- | --- | ---: |
| A | Hàng 1 | 60 |
| A | Hàng 2 | 40 |

Trong tháng 1, có hai lần thu được ghi nhận cho đơn A:

| Đơn hàng | Lần thu | Số tiền thu |
| --- | --- | ---: |
| A | Lần 1 | 70 |
| A | Lần 2 | 30 |

**Yêu cầu:** Tính tổng giá trị đơn A, tổng tiền đã thu trong tháng 1 và số dư của đơn sau hai lần thu.

## 3. Giả định cần nói rõ trước khi tính

Đề bài không nêu đơn vị tiền tệ, ngày cụ thể, trạng thái thanh toán hay chính sách phân bổ tiền vào từng dòng hàng. Để giải bài toán ở cấp đơn hàng, ta dùng các giả định học tập sau:

1. Các số 60, 40, 70 và 30 cùng một đơn vị tiền tệ, ký hiệu là **U**.
2. Giá trị hai dòng hàng là số tiền phải thanh toán của đơn A; thuế, chiết khấu, phí, hoàn tiền và điều chỉnh khác bằng 0 trong ví dụ.
3. Cả hai lần thu đều đã **thành công/settled**, không phải giao dịch pending, failed hoặc chỉ mới khởi tạo.
4. Cả hai lần thu đều được phân bổ cho đúng đơn A.
5. Không có số dư đầu kỳ, khoản thu khác, credit note, refund hoặc chargeback.
6. Cả hai lần thu diễn ra trong tháng 1 của cùng kỳ báo cáo.

Nếu một trong các giả định này không đúng, phải bổ sung dữ kiện và tính lại. Không được tự suy ra tiền đã thu chỉ từ một payment attempt hoặc từ số tiền không có liên kết với đơn.

## 4. Tính tổng giá trị đơn hàng bằng tay

Tổng giá trị đơn bằng tổng giá trị các dòng hàng:

\[
\text{Order total}=60+40=\boxed{100\ U}.
\]

Đơn A có giá trị phải thu là **100 U** theo giả định của bài.

## 5. Tính tổng tiền đã thu trong tháng 1

Tổng tiền thu bằng tổng hai giao dịch đã settled:

\[
\text{Collected in January}=70+30=\boxed{100\ U}.
\]

Trong tháng 1, đơn A đã nhận **100 U** theo dữ kiện và giả định.

## 6. Tính số dư còn phải thu

Ở cấp đơn hàng, nếu không có số dư đầu kỳ và mọi khoản thu được phân bổ cho đơn A:

\[
\text{Outstanding}
=\text{Order total}-\text{Collected}
=100-100
=\boxed{0\ U}.
\]

**Kết quả:** đơn A đã được thu đủ; số dư còn phải thu sau hai lần thu là **0 U**.

## 7. Bảng đối soát cuối cùng

| Chỉ tiêu | Phép tính | Kết quả |
| --- | --- | ---: |
| Giá trị dòng hàng 1 | 60 | 60 U |
| Giá trị dòng hàng 2 | 40 | 40 U |
| **Tổng giá trị đơn A** | **60 + 40** | **100 U** |
| Lần thu 1 trong tháng 1 | 70 | 70 U |
| Lần thu 2 trong tháng 1 | 30 | 30 U |
| **Tổng đã thu trong tháng 1** | **70 + 30** | **100 U** |
| **Số dư sau hai lần thu** | **100 − 100** | **0 U** |

Tỷ lệ thu so với giá trị đơn:

\[
\text{Collection coverage}
=\frac{100}{100}\times100\%
=\boxed{100\%}.
\]

Theo giả định, đơn A được thanh toán đủ trong tháng 1.

## 8. Theo dõi số dư sau từng lần thu

Để tránh chỉ nhìn số cuối kỳ, hãy tính số dư lũy kế:

| Thời điểm | Số dư đầu bước | Tiền thu | Số dư còn lại |
| --- | ---: | ---: | ---: |
| Trước lần thu 1 | 100 U | 0 U | 100 U |
| Sau lần thu 1 | 100 U | 70 U | 30 U |
| Sau lần thu 2 | 30 U | 30 U | 0 U |

Hoặc viết gọn:

\[
\begin{aligned}
B_0&=100,\\
B_1&=B_0-70=30,\\
B_2&=B_1-30=0.
\end{aligned}
\]

Số dư không âm ở cả hai bước. Đây là một kiểm tra nhanh cho ví dụ này.

## 9. Một cách phân bổ tiền vào hai dòng hàng

Đề bài chỉ cho biết tổng giá trị từng dòng và tổng tiền mỗi lần thu. Đề bài **không nói** khách hàng đã thanh toán cho dòng hàng nào trước. Vì vậy không thể khẳng định cách phân bổ dòng hàng là duy nhất.

Nếu doanh nghiệp áp dụng quy tắc **FIFO theo thứ tự dòng hàng**, có thể minh họa:

| Dòng hàng | Giá trị | Phân bổ từ lần thu 1 | Phân bổ từ lần thu 2 | Còn lại |
| --- | ---: | ---: | ---: | ---: |
| Hàng 1 | 60 U | 60 U | 0 U | 0 U |
| Hàng 2 | 40 U | 10 U | 30 U | 0 U |
| **Tổng** | **100 U** | **70 U** | **30 U** | **0 U** |

Giải thích:

- Lần thu 1 là 70 U: thanh toán hết dòng hàng 1 (60 U), còn 10 U chuyển sang dòng hàng 2.
- Dòng hàng 2 còn 30 U.
- Lần thu 2 là 30 U: thanh toán hết phần còn lại của dòng hàng 2.

Đây là **một cách phân bổ minh họa theo FIFO**, không phải dữ kiện đã được cung cấp. Nếu hệ thống dùng phân bổ theo invoice, theo dòng do khách chọn hoặc theo quy tắc khác, bảng phân bổ có thể khác nhưng tổng số dư cấp đơn vẫn là 0 U.

## 10. Điều gì đã biết và điều gì chưa biết?

| Có thể kết luận theo giả định | Chưa thể kết luận từ đề bài |
| --- | --- |
| Tổng giá trị hai dòng là 100 U | Đơn được tạo vào ngày nào |
| Tổng hai lần thu là 100 U | Ngày giờ cụ thể của từng lần thu |
| Tổng thu bằng tổng giá trị đơn | Phương thức thanh toán |
| Số dư cấp đơn sau hai lần thu là 0 U | Thuế, phí hoặc chiết khấu thực tế |
| Cả hai lần thu nằm trong tháng 1 | Thời điểm giao hàng/nghiệm thu |
| Đơn được thanh toán đủ theo giả định | Doanh thu kế toán được ghi nhận vào tháng nào |
| FIFO có thể phân bổ 60/10 rồi 30 | Chính sách phân bổ thực tế của hệ thống |

Phân biệt dữ kiện với giả định giúp người phân tích không biến một phép tính đúng thành một kết luận vượt quá bằng chứng.

## 11. Không nhầm giá trị đơn, tiền thu và doanh thu

Ba khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Trong ví dụ |
| --- | --- | ---: |
| Order value | Giá trị các dòng hàng của đơn | 100 U |
| Cash collected | Tiền đã thu thành công và được phân bổ cho đơn | 100 U |
| Recognized revenue | Doanh thu được ghi nhận theo chính sách kế toán và nghĩa vụ thực hiện | Chưa đủ dữ kiện |

Một đơn có thể đã được thanh toán trước khi giao hàng. Khi đó tiền thu có thể là tiền ứng trước hoặc khoản phải trả/contract liability tùy chính sách kế toán, chưa chắc là doanh thu đã ghi nhận.

Ngược lại, đơn có thể đã giao hàng và ghi nhận doanh thu nhưng khách chưa thanh toán đủ. Khi đó doanh thu và tiền thu không bằng nhau trong cùng tháng.

Vì vậy, kết luận của bài này là **đối soát giá trị đơn và tiền thu theo giả định**, không phải kết luận doanh thu kế toán tháng 1.

## 12. Không nhầm tháng thu tiền với tháng tạo đơn

Đề chỉ nói hai lần thu xảy ra trong tháng 1. Không có ngày tạo đơn, ngày giao hàng hay ngày ghi nhận doanh thu.

Một báo cáo tháng cần phân biệt:

- order_created_at: thời điểm đơn được tạo.
- fulfilled_at hoặc delivered_at: thời điểm nghĩa vụ giao hàng được hoàn tất theo định nghĩa nghiệp vụ.
- payment_received_at: thời điểm nhận tiền.
- payment_settled_at: thời điểm giao dịch được xác nhận thành công.
- revenue_recognized_at: thời điểm ghi nhận doanh thu theo chính sách.

Nếu chỉ lọc payment date trong tháng 1, ta tính **cash collected in January**. Không tự đổi nhãn thành sales in January hoặc revenue in January.

## 13. Data grain: mỗi bảng mô tả một loại sự kiện

Một hệ thống thương mại thường có ít nhất hai bảng chi tiết:

**Order lines** — một dòng cho mỗi dòng hàng trong đơn:

| order_id | line_id | item | line_amount |
| --- | --- | --- | ---: |
| A | 1 | Hàng 1 | 60 U |
| A | 2 | Hàng 2 | 40 U |

**Collections** — một dòng cho mỗi lần thu/settlement:

| collection_id | order_id | received_at | amount | status |
| --- | --- | --- | ---: | --- |
| C1 | A | Tháng 1 | 70 U | settled |
| C2 | A | Tháng 1 | 30 U | settled |

Grain:

- order_lines: order_id + line_id.
- collections: collection_id.
- Kết quả đối soát: một dòng cho mỗi order_id và currency.

Không giả định hai bảng có cùng grain. Một đơn có thể có nhiều dòng hàng và nhiều lần thu.

## 14. Lỗi join làm nhân bản số tiền

Nếu join trực tiếp hai bảng chi tiết theo order_id, mỗi dòng hàng sẽ ghép với mỗi lần thu:

| order_id | line_id | line_amount | collection_id | collection_amount |
| --- | --- | ---: | --- | ---: |
| A | 1 | 60 | C1 | 70 |
| A | 1 | 60 | C2 | 30 |
| A | 2 | 40 | C1 | 70 |
| A | 2 | 40 | C2 | 30 |

Sau join:

- SUM(line_amount) = \(60+60+40+40=200\), sai so với 100.
- SUM(collection_amount) = \(70+30+70+30=200\), sai so với 100.

Đây là lỗi **fanout / many-to-many join multiplication**. Hai bảng đều có nhiều dòng cho cùng order_id nên tổng bị nhân lên.

**Cách đúng:** tổng hợp từng bảng về grain order trước, rồi mới join hai bảng đã tổng hợp.

## 15. Quy trình đối soát cấp đơn

1. Lọc đúng order A và kỳ cần phân tích.
2. Kiểm tra currency nhất quán.
3. Tính tổng line amounts từ order lines.
4. Chọn đúng các collection đã settled và được phân bổ cho order A.
5. Tính tổng collection amounts theo order.
6. Đối chiếu order total với collected total.
7. Tách outstanding và overpayment.
8. Kiểm tra refund, reversal, chargeback, credit note và opening balance.
9. Lưu kết quả, giả định, snapshot và người kiểm tra.

Ở bài cơ bản, các bước 2, 4 và 8 được đơn giản hóa bằng giả định ở mục 3. Trong dữ liệu thực, đó là các điều kiện bắt buộc phải xác minh.

## 16. Công thức tổng quát

Gọi:

- \(L_i\): giá trị dòng hàng thứ \(i\).
- \(P_j\): số tiền của lần thu thứ \(j\) hợp lệ, đã phân bổ cho đơn.
- \(O\): tổng giá trị đơn.
- \(C\): tổng tiền thu được phân bổ.

Khi đó:

\[
O=\sum_{i=1}^{n}L_i,
\qquad
C=\sum_{j=1}^{m}P_j.
\]

Số dư phải thu và khoản thu vượt:

\[
Outstanding=\max(O-C,0),
\]

\[
Overpayment=\max(C-O,0).
\]

Net balance có dấu:

\[
Net\ balance=O-C.
\]

Trong bài A:

\[
O=60+40=100,\quad C=70+30=100,
\]

\[
Outstanding=0,\quad Overpayment=0,\quad Net\ balance=0.
\]

Nếu có opening balance, credit note, refund hoặc adjustment, phải đưa chúng vào phương trình riêng; không gộp tất cả thành một con số không giải thích.

## 17. Đối soát theo thời điểm

Nếu có nhiều giao dịch qua các tháng, cần tính số dư tại từng thời điểm:

\[
B_t=B_{t-1}+Charges_t-SettledCollections_t
+Credits_t-Refunds_t,
\]

trong đó dấu của Credits/Refunds cần thống nhất với cách lưu dữ liệu. Một quy ước dễ kiểm tra:

- Charge làm tăng phải thu.
- Settled collection làm giảm phải thu.
- Credit note làm giảm phải thu.
- Refund trả lại tiền cho khách, nhưng ảnh hưởng AR, cash và revenue tùy bản chất; không tự động trừ AR nếu refund không liên quan tới invoice còn nợ.

Bài A không có các thành phần điều chỉnh này. Với dữ liệu thực, hãy xây ledger theo sự kiện và quy tắc nghiệp vụ được duyệt.

## 18. Phân biệt payment attempt, authorization và settlement

Không phải mọi dòng trong payment log đều là tiền đã thu:

| Trạng thái | Ý nghĩa thường gặp | Có tính là settled collection? |
| --- | --- | --- |
| initiated | Yêu cầu thanh toán được tạo | Không |
| pending | Đang xử lý | Chưa |
| authorized | Được cấp phép/giữ hạn mức | Chưa chắc đã thu |
| captured | Đã capture theo cổng thanh toán | Theo contract nguồn |
| settled | Đã hoàn tất đối soát/settlement | Có, nếu được phân bổ cho đơn |
| failed | Thất bại | Không |
| voided | Hủy authorization/transaction | Không |
| refunded | Đã hoàn tiền toàn phần/một phần | Ghi nhận adjustment riêng |
| chargeback | Giao dịch bị tranh chấp/thu hồi | Ghi nhận adjustment riêng |

Tên trạng thái và ý nghĩa khác nhau theo cổng thanh toán. Phải dựa vào data contract, không chỉ dựa vào tên trường.

## 19. Tiền thu không liên kết đơn

Nếu collection record không có order_id trực tiếp, không được tự gán khoản thu cho đơn A chỉ vì:

- Số tiền giống nhau.
- Cùng khách hàng.
- Cùng tháng.
- Thời điểm gần nhau.

Cần bảng phân bổ (allocation) hoặc quy tắc nghiệp vụ được phê duyệt:

| allocation_id | collection_id | order_id | allocated_amount |
| --- | --- | --- | ---: |
| AL1 | C1 | A | 70 U |
| AL2 | C2 | A | 30 U |

Một collection có thể được chia cho nhiều đơn; một đơn có thể nhận nhiều collection. Khi đó grain của allocation là allocation_id, và tổng allocated amount của một collection không được vượt số tiền hợp lệ của collection sau khi xét currency, fee và adjustment.

## 20. Nhiều currency không được cộng thẳng

Nếu dòng hàng là VND nhưng lần thu là USD, tổng 60+40 và 70+30 không thể đối chiếu trực tiếp. Cần:

- Currency của order line và collection.
- Currency gốc và currency settlement.
- FX rate, nguồn tỷ giá, thời điểm áp dụng.
- Quy tắc rounding.
- Fee hoặc conversion spread.

Bài A giả định tất cả số tiền cùng đơn vị U. Không suy ra U là VND, USD hoặc bất kỳ currency cụ thể nào.

## 21. Thuế, chiết khấu và phí

Giá trị dòng hàng có thể là:

- Giá niêm yết trước chiết khấu.
- Giá sau chiết khấu.
- Giá chưa thuế.
- Giá đã gồm thuế.

Để đối soát, cần chọn một basis nhất quán. Ví dụ:

\[
Invoice\ payable=Subtotal-Discount+Tax+Shipping+Fees-Credits.
\]

Nếu 60 và 40 là giá chưa thuế, tổng phải thu có thể lớn hơn 100. Nếu là giá đã gồm mọi khoản, tổng phải thu là 100. Bài tập đã giả định 60 và 40 chính là line amounts phải thanh toán.

## 22. Rounding và độ chính xác số học

Tiền nên được lưu bằng kiểu decimal/fixed-point hoặc đơn vị nhỏ nhất theo currency. Tránh dùng floating-point để đối soát chính xác các giá trị tài chính trong hệ thống.

Với bài số nguyên 60, 40, 70, 30, phép tính tay không có vấn đề rounding:

\[
60+40=70+30=100.
\]

Nếu có tỷ giá, phần trăm phí hoặc thuế, cần xác định:

- Làm tròn từng dòng hay tổng invoice.
- Scale/precision lưu trong warehouse.
- Rounding mode.
- Tolerance cho reconciliation.

Không tự tạo tolerance để biến chênh lệch chưa giải thích thành số dư bằng 0.

## 23. Những kiểm tra dữ liệu cơ bản

| Kiểm tra | Quy tắc |
| --- | --- |
| Order ID | Không null; đúng một order A |
| Line ID | Duy nhất trong order |
| Collection ID | Duy nhất theo transaction/event contract |
| Amount | Numeric, không null, đúng currency |
| Status | Chỉ trạng thái settled đủ điều kiện được tính |
| Allocation | Tổng phân bổ không vượt amount có thể phân bổ |
| Timestamp | Parse đúng timezone và nằm trong kỳ |
| Duplicate | Retry/event replay không nhân đôi tiền |
| Reversal/refund | Có liên kết tới giao dịch gốc và adjustment |
| Grain | Tổng hợp trước khi join |

## 24. Checklist tính tay trước khi mở công cụ

- [ ] Đã liệt kê đủ hai dòng hàng: 60 và 40?
- [ ] Đã cộng thành order total 100?
- [ ] Đã liệt kê đủ hai lần thu: 70 và 30?
- [ ] Đã xác nhận cả hai khoản thu hợp lệ và cùng đơn vị?
- [ ] Đã xác nhận cả hai khoản được phân bổ cho đơn A?
- [ ] Đã cộng thành collection total 100?
- [ ] Đã tính balance 100 − 100 = 0?
- [ ] Đã nêu giả định về thuế, phí, discount, refund và opening balance?
- [ ] Đã phân biệt tiền thu với doanh thu?
- [ ] Đã tránh kết luận về ngày tạo đơn hoặc ngày ghi nhận doanh thu khi chưa có dữ kiện?

Nếu mọi điều kiện của bài cơ bản đều đúng, kết quả là **đơn A còn phải thu 0 U**.

## 25. SQL: tổng hợp dòng hàng và lần thu riêng biệt

Giả sử có hai bảng:

- order_lines: một dòng cho mỗi line item, gồm order_id, currency và line_amount.
- collections: một dòng cho mỗi lần thu, gồm collection_id, order_id, currency, settled_at, amount và status.

Truy vấn sau dùng cú pháp PostgreSQL minh họa. Các placeholder ngày là bind parameters của ứng dụng truy vấn:

~~~sql
WITH order_totals AS (
    SELECT
        order_id,
        currency,
        SUM(line_amount) AS order_total
    FROM order_lines
    WHERE order_id = 'A'
    GROUP BY order_id, currency
),
collection_totals AS (
    SELECT
        order_id,
        currency,
        SUM(amount) AS collected_to_as_of
    FROM collections
    WHERE order_id = 'A'
      AND status = 'settled'
      AND settled_at < :as_of
    GROUP BY order_id, currency
),
january_totals AS (
    SELECT
        order_id,
        currency,
        COUNT(*) AS january_collection_count,
        SUM(amount) AS january_collected
    FROM collections
    WHERE order_id = 'A'
      AND status = 'settled'
      AND settled_at >= :january_start
      AND settled_at < :february_start
    GROUP BY order_id, currency
)
SELECT
    o.order_id,
    o.currency,
    o.order_total,
    COALESCE(c.collected_to_as_of, 0) AS collected_to_as_of,
    COALESCE(j.january_collection_count, 0) AS january_collection_count,
    COALESCE(j.january_collected, 0) AS january_collected,
    GREATEST(
        o.order_total - COALESCE(c.collected_to_as_of, 0),
        0
    ) AS outstanding,
    GREATEST(
        COALESCE(c.collected_to_as_of, 0) - o.order_total,
        0
    ) AS overpayment
FROM order_totals o
LEFT JOIN collection_totals c
  ON c.order_id = o.order_id
 AND c.currency = o.currency
LEFT JOIN january_totals j
  ON j.order_id = o.order_id
 AND j.currency = o.currency;
~~~

Với dữ liệu bài A và thời điểm as-of sau cả hai lần thu trong tháng 1, kết quả:

| order_id | currency | order_total | collected_to_as_of | january_collection_count | january_collected | outstanding | overpayment |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | U | 100 | 100 | 2 | 100 | 0 | 0 |

Lưu ý:

- Query chỉ tính collection có status settled.
- Hai bảng được aggregate riêng trước khi join nên không nhân đôi amount.
- Query giả định collection có order_id và currency trực tiếp. Nếu cần allocation table, phải aggregate theo allocated_amount.
- Phải kiểm tra duplicate collection_id, reversal và refund trước khi tin kết quả.
- Nếu muốn số dư đúng tại một thời điểm, dùng settled_at và as-of cutoff nhất quán.

## 26. SQL: xem từng lần thu và số dư lũy kế

Để nhìn thứ tự thanh toán, có thể tính running total:

~~~sql
WITH settled AS (
    SELECT
        collection_id,
        order_id,
        currency,
        settled_at,
        amount
    FROM collections
    WHERE order_id = 'A'
      AND status = 'settled'
      AND settled_at >= :january_start
      AND settled_at < :february_start
),
running AS (
    SELECT
        collection_id,
        order_id,
        currency,
        settled_at,
        amount,
        SUM(amount) OVER (
            PARTITION BY order_id, currency
            ORDER BY settled_at, collection_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_collected
    FROM settled
),
order_totals AS (
    SELECT
        order_id,
        currency,
        SUM(line_amount) AS order_total
    FROM order_lines
    WHERE order_id = 'A'
    GROUP BY order_id, currency
)
SELECT
    r.collection_id,
    r.settled_at,
    r.amount,
    r.cumulative_collected,
    o.order_total - r.cumulative_collected AS signed_balance
FROM running r
JOIN order_totals o
  ON o.order_id = r.order_id
 AND o.currency = r.currency
ORDER BY r.settled_at, r.collection_id;
~~~

Nếu lần thu 1 là 70 và lần thu 2 là 30, signed balance lần lượt là 30 và 0. Nếu có overpayment, signed balance sẽ âm; không nên ép thành 0 trước khi kiểm tra overpayment.

Thứ tự settled timestamp và collection_id tạo thứ tự xác định khi timestamp trùng. Nếu business có sequence number riêng, dùng sequence đã được chuẩn hóa.

## 27. Python: tính tay bằng Decimal

Đối với tiền trong ứng dụng Python, Decimal giúp tránh sai số nhị phân của float:

~~~python
from decimal import Decimal

order_lines = [
    {"order_id": "A", "line_id": 1, "amount": Decimal("60")},
    {"order_id": "A", "line_id": 2, "amount": Decimal("40")},
]

collections = [
    {
        "collection_id": "C1",
        "order_id": "A",
        "amount": Decimal("70"),
        "status": "settled",
        "month": "January",
    },
    {
        "collection_id": "C2",
        "order_id": "A",
        "amount": Decimal("30"),
        "status": "settled",
        "month": "January",
    },
]

order_total = sum(
    (row["amount"] for row in order_lines),
    Decimal("0"),
)

january_collected = sum(
    (
        row["amount"]
        for row in collections
        if row["order_id"] == "A"
        and row["status"] == "settled"
        and row["month"] == "January"
    ),
    Decimal("0"),
)

outstanding = max(order_total - january_collected, Decimal("0"))
overpayment = max(january_collected - order_total, Decimal("0"))

assert order_total == Decimal("100")
assert january_collected == Decimal("100")
assert outstanding == Decimal("0")
assert overpayment == Decimal("0")

print({
    "order_total": order_total,
    "january_collected": january_collected,
    "outstanding": outstanding,
    "overpayment": overpayment,
})
~~~

Kết quả dự kiến:

~~~text
{
    'order_total': Decimal('100'),
    'january_collected': Decimal('100'),
    'outstanding': Decimal('0'),
    'overpayment': Decimal('0')
}
~~~

Trong hệ thống thật, không hard-code month bằng chuỗi nếu có timestamp. Hãy parse ngày theo timezone và lọc khoảng thời gian dạng [January 1, February 1). Dữ liệu minh họa dùng chuỗi January để tập trung vào phép tính.

## 28. Python: kiểm tra phân bổ FIFO

Nếu policy quy định phân bổ tiền theo FIFO của dòng hàng, có thể mô phỏng:

~~~python
from decimal import Decimal

remaining_by_line = [
    {"line_id": 1, "remaining": Decimal("60")},
    {"line_id": 2, "remaining": Decimal("40")},
]

payments = [Decimal("70"), Decimal("30")]
allocations = []

for payment_number, payment in enumerate(payments, start=1):
    available = payment
    for line in remaining_by_line:
        allocated = min(available, line["remaining"])
        if allocated > 0:
            allocations.append({
                "payment_number": payment_number,
                "line_id": line["line_id"],
                "allocated": allocated,
            })
            line["remaining"] -= allocated
            available -= allocated
        if available == 0:
            break

    if available > 0:
        raise ValueError("Payment exceeds remaining order balance")

assert remaining_by_line == [
    {"line_id": 1, "remaining": Decimal("0")},
    {"line_id": 2, "remaining": Decimal("0")},
]

print(allocations)
~~~

Phân bổ dự kiến:

| Lần thu | Dòng hàng | Số tiền phân bổ |
| --- | --- | ---: |
| 1 | 1 | 60 U |
| 1 | 2 | 10 U |
| 2 | 2 | 30 U |

Đoạn code chỉ minh họa một policy FIFO. Nếu doanh nghiệp không có policy này, chỉ tính balance cấp đơn; không tự tạo allocation cấp dòng.

## 29. R: tính tổng và số dư

Với số nguyên trong bài học, R có thể tính trực tiếp:

~~~r
order_lines <- data.frame(
  order_id = c("A", "A"),
  line_id = c(1, 2),
  amount = c(60, 40)
)

collections <- data.frame(
  collection_id = c("C1", "C2"),
  order_id = c("A", "A"),
  amount = c(70, 30),
  status = c("settled", "settled"),
  month = c("January", "January")
)

order_total <- sum(
  order_lines$amount[order_lines$order_id == "A"]
)

january_collected <- sum(
  collections$amount[
    collections$order_id == "A" &
    collections$status == "settled" &
    collections$month == "January"
  ]
)

outstanding <- max(order_total - january_collected, 0)
overpayment <- max(january_collected - order_total, 0)

stopifnot(
  order_total == 100,
  january_collected == 100,
  outstanding == 0,
  overpayment == 0
)

data.frame(
  order_id = "A",
  order_total = order_total,
  january_collected = january_collected,
  outstanding = outstanding,
  overpayment = overpayment
)
~~~

R numeric dùng floating-point. Với dữ liệu tiền có phần thập phân hoặc quy mô lớn, giữ decimal ở database/nguồn hoặc dùng representation phù hợp; không dùng tolerance tùy tiện cho reconciliation chính xác.

## 30. R: running balance theo lần thu

~~~r
library(dplyr)

payments <- tibble::tibble(
  collection_id = c("C1", "C2"),
  settled_order = c(1, 2),
  amount = c(70, 30)
) |>
  arrange(settled_order, collection_id) |>
  mutate(
    cumulative_collected = cumsum(amount),
    signed_balance = 100 - cumulative_collected
  )

stopifnot(
  payments$cumulative_collected[1] == 70,
  payments$signed_balance[1] == 30,
  payments$cumulative_collected[2] == 100,
  payments$signed_balance[2] == 0
)

print(payments)
~~~

Trong production, thứ tự phải lấy từ settled timestamp và một tie-breaker duy nhất; không dùng thứ tự dòng tình cờ trong file.

## 31. Báo cáo tháng 1 và số dư cuối tháng

Một báo cáo đối soát tháng thường cần ba góc nhìn riêng:

| Chỉ tiêu | Câu hỏi | Trong bài A |
| --- | --- | ---: |
| Order value | Đơn có tổng giá trị bao nhiêu? | 100 U |
| Collections in January | Tháng 1 thu được bao nhiêu cho đơn? | 100 U |
| Outstanding as of January 31 | Cuối tháng còn phải thu bao nhiêu? | 0 U |

Để tính số dư cuối tháng, phải xác định cutoff cụ thể, ví dụ cuối ngày 31 tháng 1 theo timezone nghiệp vụ. Payment settled sau cutoff không được đưa ngược vào số dư cuối tháng, trừ khi quy tắc kế toán/data contract quy định khác.

Đề không cho năm, ngày và timezone nên bài chỉ yêu cầu tổng tiền thu trong tháng 1, không dựng một timestamp cụ thể.

## 32. Ledger đối soát mẫu

Một ledger có thể lưu các thành phần riêng:

| Record | Loại | Order | Amount | Dấu tác động lên balance | Balance sau sự kiện |
| --- | --- | --- | ---: | ---: | ---: |
| O-A-L1 | Order line | A | 60 U | +60 U | 60 U |
| O-A-L2 | Order line | A | 40 U | +40 U | 100 U |
| C1 | Settled collection | A | 70 U | −70 U | 30 U |
| C2 | Settled collection | A | 30 U | −30 U | 0 U |

Ledger là cách trình bày sự kiện theo thứ tự. Trong warehouse, order lines và collections thường nằm ở bảng riêng; bảng ledger ở đây là kết quả hợp nhất theo một quy ước dấu đã công bố.

## 33. Trạng thái đối soát

Một hệ thống báo cáo có thể phân loại kết quả:

| Trạng thái | Điều kiện | Xử lý |
| --- | --- | --- |
| PAID | Settled allocated collections bằng amount phải thu | Số dư 0 |
| PARTIALLY_PAID | Settled allocated collections lớn hơn 0 nhưng thấp hơn amount phải thu | Theo dõi số dư |
| UNPAID | Chưa có collection hợp lệ | Theo dõi toàn bộ số dư |
| OVERPAID | Collection phân bổ lớn hơn amount phải thu | Điều tra khoản thừa/unapplied cash |
| UNALLOCATED_CASH | Có tiền thu nhưng chưa phân bổ vào đơn | Không tự giảm AR của đơn |
| ON_HOLD | Dữ liệu hoặc trạng thái thanh toán chưa đủ | Chờ xác minh |

Theo giả định của bài A, trạng thái là **PAID**.

## 34. Nếu lần thu thứ hai chưa settled thì sao?

Giả sử lần thu 70 đã settled nhưng giao dịch 30 chỉ ở trạng thái pending. Khi đó:

\[
Collected=70\ U,
\]

\[
Outstanding=100-70=\boxed{30\ U}.
\]

Không được cộng khoản pending 30 vào cash collected. Dashboard có thể hiển thị thêm pending amount, nhưng cần tách khỏi settled amount.

## 35. Nếu khoản thu 30 chưa được phân bổ cho đơn A?

Giả sử cả hai giao dịch đều settled, nhưng chỉ 70 U được phân bổ cho A; 30 U đang ở trạng thái unapplied:

- Order A amount: 100 U.
- Applied collections: 70 U.
- Unapplied cash: 30 U.
- Order A outstanding: 30 U.

Tổng tiền doanh nghiệp nhận có thể là 100 U, nhưng không thể kết luận đơn A đã được thanh toán đủ nếu 30 U chưa được liên kết với đơn.

## 36. Nếu tổng tiền thu vượt giá trị đơn?

Giả sử hai lần thu là 70 và 40 thay vì 70 và 30:

\[
C=70+40=110\ U.
\]

\[
Net\ balance=100-110=-10\ U.
\]

\[
Outstanding=0,\quad Overpayment=10\ U.
\]

Không ghi outstanding âm là −10 U nếu trường đó được định nghĩa là số phải thu không âm. Hãy lưu overpayment/unapplied credit riêng và điều tra có phải giao dịch trùng, thu thừa hoặc phân bổ sai hay không.

## 37. Nếu có refund hoặc chargeback?

Refund và chargeback không nên bị coi như một collection âm tùy tiện:

- Refund có thể trả lại tiền cho khách sau khi đơn đã thanh toán.
- Refund có thể phát sinh do hủy một phần dòng hàng.
- Chargeback có thể làm tiền bị thu hồi sau settlement.
- Credit note có thể giảm số phải thu.

Hãy lưu reference tới giao dịch gốc, loại adjustment, amount, currency, trạng thái và thời điểm. Xác định adjustment ảnh hưởng cash, receivable, revenue hay nhiều tài khoản theo quy tắc kế toán. Nếu bài A có refund/chargeback thì giả định đơn giản ban đầu không còn đúng.

## 38. Phân tích độ nhạy với các giả định

| Thay đổi giả định | Tổng thu được tính | Số dư phải thu |
| --- | ---: | ---: |
| Cả 70 và 30 settled, phân bổ cho A | 100 U | 0 U |
| 70 settled, 30 pending | 70 U | 30 U |
| 70 settled cho A, 30 settled nhưng chưa phân bổ | 70 U | 30 U |
| 70 settled cho A, 30 thuộc đơn khác | 70 U | 30 U |
| 70 và 40 settled, đều phân bổ cho A | 110 U | 0 U; overpayment 10 U |
| 70 và 30 settled nhưng khác currency | Chưa thể cộng | Chưa thể xác định |

Bảng này cho thấy kết quả 0 U phụ thuộc vào việc cả hai khoản thu được settled và allocated đúng cho A, không chỉ vào việc hai con số cộng lại bằng 100.

## 39. Những lỗi phân tích thường gặp

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Cộng hai dòng hàng rồi cộng lại sau join với payment | Join fanout nhân bản giá trị | Aggregate mỗi bảng trước khi join |
| Tính cả pending/failed vào tiền thu | Chưa có cash settlement hợp lệ | Lọc status theo contract |
| Gán khoản thu cho đơn theo số tiền giống nhau | Trùng số tiền không chứng minh liên kết | Dùng order_id/allocation |
| Cộng khác currency | Đơn vị không tương đương | FX conversion có policy |
| Dùng tổng thu tháng làm doanh thu tháng | Cash timing khác revenue recognition | Dùng revenue ledger |
| Tính refund như payment dương/âm không phân loại | Làm sai cash/AR/revenue | Adjustment type và reference |
| Dùng float cho đối soát tiền chính xác | Có thể phát sinh sai số nhị phân | Decimal/fixed-point |
| Bỏ qua opening balance | Số dư cuối kỳ sai | Roll-forward từ opening balance |
| Không xét cutoff | Giao dịch sau kỳ lọt vào báo cáo | As-of và timezone rõ |
| Phân bổ FIFO dù không có policy | Bịa chi tiết dòng hàng | Chỉ báo balance cấp đơn |

## 40. Cách viết kết luận ngắn gọn cho người kinh doanh

Một câu trả lời tốt cho đúng bài tập:

> “Theo giả định cả hai lần thu 70 U và 30 U đều đã settled và được phân bổ cho đơn A, tổng giá trị hai dòng hàng là 60 + 40 = 100 U, tổng tiền thu trong tháng 1 là 70 + 30 = 100 U. Vì vậy, sau hai lần thu, đơn A đã được thanh toán đủ và số dư còn phải thu là 0 U. Chưa thể suy ra doanh thu ghi nhận trong tháng 1 hoặc cách phân bổ từng lần thu vào từng dòng hàng nếu chưa có ngày giao hàng, chính sách kế toán và allocation rule.”

Kết luận này có kết quả số học, điều kiện áp dụng và giới hạn cần thiết.

## 41. Câu hỏi mở rộng cho analyst

Nếu được cấp dữ liệu thật, hãy hỏi:

1. 60 và 40 là gross line amount hay net payable sau discount/tax?
2. Hai khoản 70 và 30 là initiated, captured hay settled?
3. Có transaction ID và order ID liên kết trực tiếp không?
4. Có allocation table không, và một payment có thể phân bổ cho nhiều order không?
5. Có refund, reversal, chargeback hoặc credit note không?
6. Có opening balance hoặc khoản thu trước tháng 1 không?
7. Tháng 1 được xác định theo timezone nào?
8. Báo cáo cần số dư cuối tháng hay tổng cash collected trong tháng?
9. Người dùng muốn đối soát invoice, cash, accounts receivable hay recognized revenue?
10. Ai là owner phê duyệt quy tắc phân bổ và trạng thái?

## 42. Bài tập tự kiểm tra

Không cộng dồn với đơn A. Đây là tình huống riêng để kiểm tra khả năng áp dụng công thức:

**Đơn B** có ba dòng hàng lần lượt 25 U, 35 U và 40 U. Trong tháng 1, có hai khoản thu 50 U và 25 U. Giả sử cả hai đã settled, cùng currency và được phân bổ toàn bộ cho đơn B; không có điều chỉnh khác.

Hãy tự tính:

1. Tổng giá trị đơn B.
2. Tổng tiền thu tháng 1.
3. Số dư còn phải thu.
4. Collection coverage.
5. Số dư sau lần thu thứ nhất và sau lần thu thứ hai.
6. Nếu dùng FIFO theo dòng hàng, khoản thu 50 U đầu tiên được phân bổ thế nào?

## 43. Đáp án tự kiểm tra

Tổng giá trị đơn B:

\[
25+35+40=\boxed{100\ U}.
\]

Tổng tiền thu:

\[
50+25=\boxed{75\ U}.
\]

Số dư:

\[
100-75=\boxed{25\ U}.
\]

Collection coverage:

\[
75/100=\boxed{75\%}.
\]

Số dư lũy kế:

- Sau lần thu 1: \(100-50=50\ U\).
- Sau lần thu 2: \(50-25=25\ U\).

Nếu áp dụng FIFO:

- Lần thu 1: 25 U cho dòng 1, 25 U cho dòng 2.
- Lần thu 2: 10 U còn lại của dòng 2, 15 U cho dòng 3.
- Dòng 3 còn 25 U.

FIFO là giả định phân bổ của phần mở rộng, không phải điều suy ra chỉ từ tổng tiền.

## 44. Mẫu báo cáo đối soát một đơn

Có thể chuẩn hóa kết quả thành một record:

| Trường | Giá trị cho đơn A |
| --- | --- |
| order_id | A |
| currency | U (đơn vị giả định) |
| line_count | 2 |
| order_total | 100 |
| collection_count_in_january | 2 |
| january_collected | 100 |
| collected_to_as_of | 100 |
| outstanding | 0 |
| overpayment | 0 |
| collection_coverage | 100% |
| reconciliation_status | PAID |
| assumptions | settled, allocated to A, same currency, no adjustments |

Mẫu record này là kết quả phân tích cấp đơn, không thay thế chứng từ kế toán hoặc sổ cái.

## 45. Mẫu methodology card

~~~yaml
analysis_id: "ORDER-A-RECONCILIATION"
question: "Has order A been fully collected in January?"
unit: "order_id + currency"
order_value:
  source: "order_lines"
  formula: "sum(line_amount)"
collection_value:
  source: "settled_collections_or_allocations"
  formula: "sum(settled allocated amount)"
period:
  label: "January"
  start: "January 1 inclusive"
  end: "February 1 exclusive"
balance:
  formula: "order_total - collected_to_as_of"
  outstanding_floor: 0
  overpayment_formula: "max(collected_to_as_of - order_total, 0)"
assumptions:
  - "same currency"
  - "both receipts settled"
  - "both receipts allocated to order A"
  - "no opening balance or adjustments"
limitations:
  - "does not determine revenue recognition date"
  - "does not infer line allocation without policy"
~~~

Đây là mẫu ghi phương pháp cho bài học. Trong hệ thống thật, thay nguồn, period, currency và status mapping bằng data contract đã được phê duyệt.

## 46. Audit trail tối thiểu

Để người khác tái lập kết quả, lưu:

- Snapshot/source version của order lines.
- Snapshot/source version của collections và allocation.
- Thời điểm as-of và timezone.
- Filter status và lý do loại transaction.
- Quy tắc currency và amount basis.
- Query/script revision.
- Số dòng trước/sau dedup và aggregate.
- Kết quả reconciliation và người review.

Không cần lưu raw customer details trong báo cáo đối soát đơn giản nếu order key và amount đã đủ cho mục đích được cấp quyền.

## 47. Kiểm tra độc lập bằng phương trình cân bằng

Một phép kiểm tra nhanh:

\[
\text{Order total}
-\text{Collected}
-\text{Outstanding}
+\text{Overpayment}
=0
\]

Với đơn A:

\[
100-100-0+0=\boxed{0}.
\]

Nếu phương trình không cân bằng, kiểm tra:

- Có bỏ sót dòng hàng hoặc lần thu?
- Có cộng trùng do join?
- Có giao dịch pending/failed bị tính?
- Có khoản thu không thuộc đơn?
- Có khác currency?
- Có refund/credit/adjustment?
- Có opening balance?

Phương trình là invariant của quy ước đơn giản ở bài học; khi thêm các loại adjustment, phải mở rộng phương trình theo accounting contract.

## 48. Đánh giá chất lượng lời giải

Một lời giải capstone tốt cần đáp ứng:

| Tiêu chí | Đạt khi |
| --- | --- |
| Đọc đúng đề | Không thêm dòng hàng hoặc lần thu ngoài dữ kiện |
| Tính order value | 60 + 40 = 100 U |
| Tính collections | 70 + 30 = 100 U |
| Tính balance | 100 − 100 = 0 U |
| Nêu giả định | Settled, allocated, same currency, no adjustments |
| Hiểu grain | Không join hai bảng detail rồi sum trực tiếp |
| Phân biệt khái niệm | Cash collection không đồng nghĩa revenue recognition |
| Giới hạn kết luận | Không tự đoán ngày giao hàng hoặc line allocation |
| Tái lập | Có phép tính tay và code/query kiểm tra |

Nếu chỉ có đáp số 0 mà không nêu điều kiện khoản thu hợp lệ và phân bổ đúng đơn, lời giải chưa đủ để dùng trong báo cáo dữ liệu thực tế.

## 49. Kết luận cho đơn A

Theo dữ kiện và các giả định đã nêu:

\[
\boxed{\begin{aligned}
\text{Order total}&=60+40=100\ U,\\
\text{January collections}&=70+30=100\ U,\\
\text{Outstanding}&=100-100=0\ U.
\end{aligned}}
\]

Đơn A được thanh toán đủ sau hai lần thu trong tháng 1. Collection coverage là 100%.

Kết quả này chỉ xác nhận **đối soát cấp đơn**. Muốn kết luận doanh thu ghi nhận, cần thêm ngày và trạng thái giao hàng/nghiệm thu cùng chính sách ghi nhận doanh thu. Muốn phân bổ từng lần thu vào từng dòng hàng, cần allocation records hoặc policy rõ ràng.

**Bài học chính:** tính đúng là bước đầu; analyst còn phải xác minh grain, trạng thái, liên kết, currency và thời điểm. Một kết luận tốt cho biết con số là bao nhiêu, dựa trên giả định nào và dữ liệu nào còn thiếu để trả lời câu hỏi tiếp theo.
