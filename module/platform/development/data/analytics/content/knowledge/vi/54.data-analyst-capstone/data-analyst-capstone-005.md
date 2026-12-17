# Đối soát đơn A sau khi hoàn 20 vào tháng 2 với tiền thuần hai tháng là 80

> **Chương:** Dự án tổng hợp Data Analyst  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Bài toán cần giải quyết

Một báo cáo hai tháng cho biết đơn A có khoản hoàn 20 trong tháng 2 và tổng tiền thuần của hai tháng là 80. Analyst cần đối soát để trả lời:

- Đơn A đã phát sinh những dòng tiền nào?
- Khoản hoàn 20 đã được ghi nhận đúng một lần chưa?
- Tổng tiền thuần hai tháng có khớp 80 không?
- Có thể suy ra số tiền trước hoàn là bao nhiêu?
- Khoản hoàn thuộc tháng 2 theo ngày xử lý, ngày quyết định hay ngày ghi sổ?
- Con số 80 đang mô tả dòng tiền, tiền thanh toán đã quyết toán hay doanh thu thuần?
- Bằng chứng nào đủ để kết luận đơn A đã đối soát?

Đây là bài toán đối soát ở cấp đơn hàng. Mục tiêu không chỉ là tính một phép trừ, mà là chứng minh các giao dịch liên quan cùng thuộc đơn A, đúng trạng thái, đúng kỳ và không bị thiếu hoặc đếm trùng.

**Dữ kiện được giao:**
- Mã đơn: A.
- Có một khoản hoàn trị giá 20 được nêu cho tháng 2.
- Tiền thuần cộng gộp trong hai tháng là 80.

Đề bài không nêu loại tiền, số tiền thanh toán ban đầu, phí, thuế, chiết khấu, chargeback hoặc quy tắc ghi nhận kế toán. Vì vậy, cần giữ rõ ranh giới giữa dữ kiện đã biết và giả định dùng để minh họa.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định grain của đối soát và phạm vi thời gian.
2. Phân biệt đơn hàng, payment, refund và settlement.
3. Phân biệt gross, refund, net cash movement và net revenue.
4. Tính số tiền trước hoàn khi các điều kiện cho phép.
5. Lập ledger có dấu dương/âm và kiểm tra tổng.
6. Gán giao dịch vào tháng theo đúng ngày nghiệp vụ được chọn.
7. Ghép giao dịch bằng khóa ổn định, tránh join làm nhân bản số tiền.
8. Xử lý partial refund, nhiều refund và refund thất bại.
9. Kiểm tra phí, thuế, discount, chargeback và currency.
10. Viết SQL, Python và R để tái lập phép đối soát.
11. Xác định mismatch và phân loại nguyên nhân.
12. Trình bày kết quả cùng giả định, bằng chứng và giới hạn.

## 3. Trước hết phải định nghĩa “tiền thuần hai tháng”

Cụm từ “tiền thuần hai tháng” có thể được dùng cho nhiều đại lượng. Analyst phải hỏi báo cáo đang dùng định nghĩa nào.

| Đại lượng | Ý nghĩa | Ví dụ có thể bao gồm |
| --- | --- | --- |
| Net cash movement | Dòng tiền vào trừ dòng tiền ra trong kỳ | Payment capture, refund, chargeback |
| Net payment amount | Tiền thanh toán sau điều chỉnh theo định nghĩa của hệ thống payment | Capture, void, refund |
| Net settlement | Tiền nhà cung cấp thanh toán chuyển về sau phí/điều chỉnh | Settlement, processing fee, reserve |
| Net sales/revenue | Doanh thu sau các khoản giảm trừ theo chính sách ghi nhận | Giá bán, discount, return/refund, thuế tùy cách trình bày |
| Order net amount | Giá trị thuần được gắn với đơn theo định nghĩa sản phẩm/tài chính | Order line, discount, refund, adjustment |

Các đại lượng này có thể khác nhau. Ví dụ, payment gateway có thể hoàn 20 cho khách nhưng settlement về tài khoản còn chịu phí xử lý; báo cáo doanh thu cũng có thể áp dụng quy tắc ghi nhận khác với ngày tiền thực sự chuyển.

Trong bài, nếu chưa có định nghĩa chính thức, hãy gọi 80 là **tiền thuần đối soát theo định nghĩa của đề bài**, không tự gắn nhãn là doanh thu kế toán hay tiền ngân hàng đã quyết toán.

## 4. Phép tính cốt lõi và điều kiện suy ra số tiền trước hoàn

Nếu giả định:
- 80 là tổng tiền thuần hai tháng của riêng đơn A;
- 20 là khoản hoàn duy nhất được trừ khỏi khoản tiền thu vào;
- không có phí, thuế, discount, chargeback, void hoặc điều chỉnh khác;
- không có khoản thu/hoàn nào ngoài phạm vi hai tháng;

thì:

\[
\text{Tiền thuần}=\text{Tiền thu trước hoàn}-\text{Tiền hoàn}
\]

\[
80=G-20 \quad\Rightarrow\quad G=80+20=100
\]

Theo các giả định đó, tiền thu trước hoàn là **100 đơn vị tiền**.

Đây là phép suy luận có điều kiện. Nếu còn khoản phí 3 được trừ:

\[
80=G-20-3 \quad\Rightarrow\quad G=103
\]

Nếu còn một khoản điều chỉnh dương 5:

\[
80=G-20-3+5 \quad\Rightarrow\quad G=98
\]

Do đó, không được kết luận chắc chắn số tiền thanh toán ban đầu là 100 nếu chưa kiểm tra các loại giao dịch khác. Dữ kiện chắc chắn của đề là khoản hoàn 20 và tiền thuần hai tháng 80; số 100 chỉ suy ra dưới giả định “hoàn là điều chỉnh duy nhất”.

## 5. Ledger minh họa cho đơn A

Để minh họa một trường hợp khớp với dữ kiện, giả sử đơn A có một payment capture 100 trong tháng 1 và một refund thành công 20 trong tháng 2. Không có giao dịch điều chỉnh nào khác.

| Tháng | Sự kiện | Dòng tiền có dấu | Lũy kế |
| --- | --- | ---: | ---: |
| Tháng 1 | Thu tiền payment capture | +100 | 100 |
| Tháng 2 | Hoàn tiền refund | -20 | 80 |
| **Hai tháng** | **Tổng tiền thuần** | **+80** | **80** |

Kiểm tra: 100 + (-20) = 80.

Bảng trên là **ledger minh họa**, không phải dữ liệu bổ sung được xác nhận trong đề. Ngày payment capture và số tiền 100 là giả định để diễn giải cách phép tính hoạt động. Nếu giao dịch thật khác, phải dùng transaction record và quy tắc báo cáo thực tế.

## 6. Đơn hàng không đồng nghĩa với payment

Một order có thể có nhiều payment attempt, nhiều lần capture, nhiều lần refund hoặc nhiều giao dịch điều chỉnh. Không nên giả định một order luôn tương ứng một dòng payment.

Các thực thể thường gặp:

- **Order:** yêu cầu mua/đặt dịch vụ, có order ID và trạng thái vòng đời.
- **Payment intent/attempt:** lần thử thanh toán, có thể thất bại hoặc được retry.
- **Capture:** khoản tiền thực sự được ghi nhận đã thu theo hệ thống payment.
- **Void/reversal:** hủy hoặc đảo một giao dịch theo trạng thái và cơ chế của nhà cung cấp.
- **Refund:** khoản trả lại tiền cho khách, có thể partial hoặc full.
- **Settlement:** khoản nhà cung cấp thanh toán chuyển cho merchant sau các điều chỉnh.
- **Ledger entry:** dòng ghi nhận có dấu, phục vụ đối soát và audit.

Một payment attempt thất bại không được tính như tiền đã thu. Một refund ở trạng thái requested hoặc pending không nhất thiết đã được thanh toán thành công. Cần chọn trạng thái cuối cùng theo quy tắc nghiệp vụ.

Capture và settlement cũng không mặc định là hai khoản thu độc lập. Capture mô tả khoản đã thu từ khách qua payment flow; settlement mô tả việc provider chuyển tiền cho merchant sau các khoản bù trừ. Nếu một bảng lưu cả hai giai đoạn, không cộng cả capture và payout vào cùng metric net cash như thể merchant nhận tiền hai lần. Hãy chọn một lớp đo lường và dùng các lớp còn lại để đối chiếu.

## 7. Xác định đúng grain trước khi cộng tiền

Grain là ý nghĩa của một dòng dữ liệu. Ví dụ:

| Bảng | Grain có thể có |
| --- | --- |
| orders | Một dòng cho mỗi order |
| payment_transactions | Một dòng cho mỗi payment event |
| refund_transactions | Một dòng cho mỗi refund event |
| order_items | Một dòng cho mỗi order line |
| settlement_lines | Một dòng cho mỗi settlement component |

Nếu join orders với order_items và payment_transactions, một order có 2 item và 3 payment events có thể tạo 6 dòng. Nếu cộng payment_amount sau join, số tiền bị nhân bản.

Quy tắc:
1. Xác định bảng nguồn và grain của từng bảng.
2. Đối soát transaction ở grain transaction trước.
3. Tổng hợp transaction theo order_id.
4. Sau đó mới join kết quả đã tổng hợp với order dimension nếu cần.
5. Kiểm tra count và tổng tiền trước/sau join.

Không dùng DISTINCT như cách chữa mặc định. Hai giao dịch hợp lệ có thể có cùng số tiền và timestamp; loại trùng sai sẽ làm mất giao dịch thật.

## 8. Chọn khóa ghép và kiểm tra tính duy nhất

Các khóa hữu ích có thể gồm:
- order_id: định danh đơn.
- payment_transaction_id: định danh capture/payment event.
- refund_transaction_id: định danh refund.
- provider_reference: mã tham chiếu từ payment provider.
- idempotency_key: khóa chống xử lý lặp nếu hệ thống hỗ trợ.
- event_id: định danh sự kiện trong ledger.

order_id dùng để gom các sự kiện thuộc cùng đơn nhưng không đủ để xác định một transaction duy nhất. Cần giữ transaction ID để phát hiện duplicate và truy ngược nguồn.

Kiểm tra:
- Mỗi transaction ID có duy nhất không?
- Một refund có reference đến payment/order nào?
- Có retry tạo nhiều event nhưng chỉ một giao dịch thành công không?
- Event có bị ingest lặp không?
- Provider reference có thể rỗng hoặc tái sử dụng theo scope nào?

## 9. Ngày giao dịch và kỳ đối soát

Một khoản refund có thể có nhiều mốc thời gian:

- requested_at: khách hoặc hệ thống yêu cầu hoàn.
- approved_at: yêu cầu được duyệt.
- processed_at: hệ thống gửi lệnh xử lý.
- settled_at: nhà cung cấp hoàn tất thanh toán.
- posted_at: thời điểm ghi nhận vào ledger.
- created_at: thời điểm record được tạo trong hệ thống.

Báo cáo tháng 2 có thể dùng posted_at, trong khi dashboard hỗ trợ dùng requested_at. Hai báo cáo có thể khác nhau nhưng đều đúng nếu định nghĩa được ghi rõ.

Đối soát phải xác định:
1. Kỳ hai tháng là tháng 1 và tháng 2 hay một cửa sổ khác?
2. Dùng timezone nào?
3. Dùng ngày phát sinh, ngày xử lý, ngày settlement hay ngày posting?
4. Refund pending được đưa vào kỳ nào?
5. Giao dịch late-arriving/backfill được cập nhật thế nào?

Không trộn created_at của hệ thống nội bộ với settled_at của provider trong cùng một phép cộng mà không có quy tắc chuyển đổi rõ ràng.

## 10. Phân biệt refund requested, processed, settled và failed

Một refund có thể đi qua các trạng thái:

| Trạng thái | Cách hiểu | Xử lý phân tích cần cân nhắc |
| --- | --- | --- |
| Requested | Có yêu cầu hoàn | Chưa mặc định là tiền đã ra |
| Approved | Được duyệt | Chưa chắc đã xử lý thành công |
| Processing | Đang gửi/đợi provider | Cần theo dõi |
| Succeeded | Provider xác nhận thành công | Có thể ghi dòng refund theo rule |
| Settled | Đã quyết toán theo provider/bank | Dùng cho reconciliation tiền thực chuyển |
| Failed | Không thành công | Không trừ như refund thành công |
| Reversed | Giao dịch đã bị đảo | Cần xác định entry đối ứng |

Nếu bảng có một dòng refund requested 20 và một dòng succeeded 20, không được tự động trừ cả hai. Phải xác định đâu là event trạng thái và đâu là financial transaction.

## 11. Partial refund và nhiều lần hoàn

Một đơn có thể được hoàn nhiều lần. Ví dụ giả định:
- Capture: +100.
- Refund lần 1: -10.
- Refund lần 2: -10.
- Net: 80.

Tổng refund là 20, nhưng có hai refund transaction. Đối soát phải giữ từng refund ID và kiểm tra không ghi lặp.

Với partial refund, cần kiểm tra:
- Tổng refund có vượt số tiền capture được phép hoàn không?
- Refund gắn với đúng payment/order không?
- Có refund một phần cho từng item hoặc phí giao hàng không?
- Refund có bị chia thành nhiều lần settlement không?
- Một refund transaction có nhiều status event nhưng chỉ một financial effect không?

Không đếm số status event như số refund tiền thật.

## 12. Những khoản điều chỉnh có thể làm thay đổi phép tính

Tùy định nghĩa báo cáo, net amount có thể bị ảnh hưởng bởi:

| Khoản mục | Có thể tác động thế nào? |
| --- | --- |
| Discount | Giảm số tiền khách phải trả |
| Tax/VAT | Có thể được thu hộ và trình bày riêng |
| Processing fee | Giảm settlement hoặc được ghi riêng |
| Chargeback | Khoản bị ngân hàng/issuer thu hồi |
| Void | Hủy capture trước settlement tùy trạng thái |
| Reversal | Đảo một entry trước đó |
| Shipping/service fee | Có thể thu hoặc hoàn riêng |
| Compensation/credit | Khoản bù trừ hoặc credit cho khách |
| FX adjustment | Chênh lệch quy đổi khi nhiều currency |
| Reserve/hold | Tiền tạm giữ, chưa được payout |

Nếu các khoản này nằm ngoài định nghĩa “tiền thuần” của báo cáo, không đưa chúng vào công thức. Nếu nằm trong, phải có dòng riêng, dấu và nguồn tham chiếu. Không gộp mọi điều chỉnh thành một số âm không giải thích.

## 13. Phân biệt cash movement với revenue recognition

Đây là điểm cần đặc biệt cẩn thận khi đối soát.

- **Cash movement** ghi nhận tiền thực thu/chi theo thời điểm dòng tiền.
- **Payment status** phản ánh trạng thái giao dịch theo provider.
- **Settlement** phản ánh khoản provider chuyển cho merchant sau các thành phần điều chỉnh.
- **Revenue recognition** theo chính sách kế toán và thời điểm nghĩa vụ cung cấp dịch vụ được đáp ứng.
- **Refund accounting** có thể điều chỉnh doanh thu, liability hoặc khoản phải trả tùy tình huống và policy.

Nếu đơn A được thu 100 trong tháng 1 và hoàn 20 trong tháng 2, cash movement minh họa là +100 tháng 1 và -20 tháng 2. Nhưng không tự động kết luận doanh thu tháng 1 là 100 và doanh thu tháng 2 là -20. Cần Finance/Accounting xác nhận chính sách ghi nhận, thuế, phí và nghĩa vụ dịch vụ.

Trong bài Analytics, hãy đặt nhãn chính xác: “net payment movement theo transaction posting date” nếu đó là metric đang tính. Không đổi tên thành “net revenue” nếu chưa có định nghĩa được duyệt.

## 14. Quy tắc dấu và đơn vị tiền

Một ledger cần quy ước dấu thống nhất:

- Capture/collection thành công: số dương.
- Refund/chargeback thành công: số âm.
- Fee: âm nếu metric là tiền merchant nhận sau phí.
- Reversal: entry đối ứng theo quy tắc ledger, không tự xóa lịch sử.
- Void chưa từng capture: không tạo dòng thu âm giả nếu không có dòng thu trước đó.

Cần giữ:
- currency_code.
- Amount ở đơn vị minor unit hoặc decimal chính xác.
- Precision/scale theo currency.
- Quy tắc rounding.
- FX rate, nguồn tỷ giá và thời điểm nếu quy đổi.

Không cộng 100 USD với -20 VND. Nếu đơn A có nhiều currency, phải báo riêng theo currency hoặc quy đổi bằng phương pháp được Finance phê duyệt.

## 15. Đối soát từ nguồn đến báo cáo: ba lớp bằng chứng

Một quy trình tốt kiểm tra ít nhất ba lớp:

1. **Order/payment platform:** đơn A và payment/refund transaction liên quan.
2. **Provider/settlement:** provider xác nhận capture/refund/settlement và reference.
3. **Analytics ledger/report:** các dòng được ingest, transform và tổng hợp vào kỳ báo cáo.

Các lớp cần được nối bằng transaction reference và kiểm tra:
- Transaction có ở nguồn nhưng thiếu trong warehouse?
- Warehouse có duplicate?
- Status có nhất quán?
- Amount/currency có khớp?
- Posting date có đúng kỳ?
- Refund có provider reference?
- Tổng theo order có khớp tổng theo transaction?

Một dashboard khớp với bảng trung gian không chứng minh tiền đã được provider settlement. Cần xác định báo cáo đang đối soát đến lớp nào.

## 16. Bảng ledger tối thiểu cho một đơn

Có thể chuẩn hóa các cột sau:

| Cột | Mục đích |
| --- | --- |
| order_id | Mã đơn |
| transaction_id | ID duy nhất của financial event |
| transaction_type | capture, refund, fee, chargeback... |
| status | Trạng thái cuối hoặc trạng thái được chọn |
| event_at | Thời điểm nghiệp vụ |
| posted_at | Thời điểm ghi ledger |
| amount_signed | Amount có dấu |
| currency_code | Loại tiền |
| provider_reference | Mã đối chiếu với provider |
| source_system | Hệ thống nguồn |
| ingested_at | Thời điểm vào warehouse |
| is_reversal | Có phải entry đảo không |
| original_transaction_id | Giao dịch gốc nếu entry đảo |

Không nhất thiết mọi hệ thống có đủ các cột, nhưng thiếu trường nào thì phải nêu giới hạn kiểm chứng tương ứng.

## 17. SQL: lấy ledger event cho đơn A

Ví dụ PostgreSQL. Giả định bảng analytics.payment_ledger đã được chuẩn hóa một dòng cho mỗi financial event, amount_signed dùng cùng currency, và status succeeded là trạng thái đủ điều kiện theo định nghĩa minh họa.

~~~sql
SELECT
    order_id,
    transaction_id,
    transaction_type,
    status,
    posted_at,
    amount_signed,
    currency_code,
    provider_reference
FROM analytics.payment_ledger
WHERE order_id = 'A'
  AND status = 'succeeded'
  AND posted_at >= $1::timestamptz
  AND posted_at <  $2::timestamptz
ORDER BY posted_at, transaction_id;
~~~

Lưu ý:
- Hai tham số là đầu kỳ và đầu kỳ kế tiếp, có timezone theo lịch báo cáo đã duyệt.
- Ví dụ minh họa giả định cửa sổ tháng 1–2; cần xác nhận kỳ thực tế.
- Không lọc chỉ transaction_type = 'capture'; như vậy sẽ bỏ refund.
- Nếu status model khác, thay bằng mapping trạng thái đã được Data Owner/Finance xác nhận.
- Dùng bind parameter trong ứng dụng thay vì nối chuỗi đầu vào vào SQL.

## 18. SQL: tổng hợp tiền thuần và kiểm tra giả định

~~~sql
WITH eligible_events AS (
    SELECT
        order_id,
        transaction_id,
        transaction_type,
        amount_signed,
        currency_code
    FROM analytics.payment_ledger
WHERE order_id = 'A'
  AND status = 'succeeded'
  AND posted_at >= $1::timestamptz
  AND posted_at <  $2::timestamptz
)
SELECT
    order_id,
    currency_code,
    SUM(amount_signed) AS net_amount_two_months,
    SUM(
        CASE WHEN transaction_type = 'refund'
             THEN -amount_signed ELSE 0 END
    ) AS refund_amount_positive,
    COUNT(*) AS financial_event_count
FROM eligible_events
GROUP BY order_id, currency_code;
~~~

Trong query, amount_signed của refund đã là số âm; phép -amount_signed tạo số refund dương để hiển thị. Query giả định transaction ID đã được kiểm tra là duy nhất. Nếu có duplicate, hãy đưa vào exception trước khi tổng hợp; không tự giữ một dòng hoặc xóa trùng âm thầm.

## 19. SQL: kiểm tra duplicate, currency và giao dịch ngoài quy tắc

~~~sql
-- Transaction ID bị lặp trong phạm vi đơn A
SELECT
    transaction_id,
    COUNT(*) AS row_count,
    COUNT(DISTINCT amount_signed) AS distinct_amounts,
    COUNT(DISTINCT currency_code) AS distinct_currencies
FROM analytics.payment_ledger
WHERE order_id = 'A'
GROUP BY transaction_id
HAVING COUNT(*) > 1;

-- Refund có amount không mang dấu âm theo ledger convention
SELECT *
FROM analytics.payment_ledger
WHERE order_id = 'A'
  AND transaction_type = 'refund'
  AND status = 'succeeded'
  AND amount_signed > 0;

-- Giao dịch có currency khác với currency được cấu hình cho đơn
SELECT l.*
FROM analytics.payment_ledger AS l
JOIN analytics.orders AS o
  ON o.order_id = l.order_id
WHERE l.order_id = 'A'
  AND l.currency_code <> o.currency_code;
~~~

Các truy vấn là exception checks. Không tự sửa amount hoặc currency trong query để làm tổng khớp. Hãy giữ record lỗi trong danh sách cần xử lý và ghi nguyên nhân sau khi xác minh.

## 20. Python: tạo ledger minh họa và tính net

Ví dụ dưới đây dùng số liệu minh họa theo giả định capture 100 trong tháng 1 và refund 20 trong tháng 2. Không coi các dòng này là transaction thật của đơn A.

~~~python
import pandas as pd

ledger = pd.DataFrame([
    {
        "order_id": "A",
        "transaction_id": "PAY-A-001",
        "transaction_type": "capture",
        "status": "succeeded",
        "posted_month": "2026-01",
        "amount_signed": "100.00",
        "currency_code": "XXX",
    },
    {
        "order_id": "A",
        "transaction_id": "REF-A-001",
        "transaction_type": "refund",
        "status": "succeeded",
        "posted_month": "2026-02",
        "amount_signed": "-20.00",
        "currency_code": "XXX",
    },
])

from decimal import Decimal

assert ledger["transaction_id"].is_unique
assert ledger["order_id"].eq("A").all()
assert ledger["currency_code"].nunique() == 1

net_two_months = sum(
    ledger["amount_signed"].map(Decimal),
    Decimal("0")
)

refund_total = -sum(
    ledger.loc[
        ledger["transaction_type"].eq("refund"),
        "amount_signed"
    ].map(Decimal),
    Decimal("0")
)

print({
    "refund_total": str(refund_total),
    "net_two_months": str(net_two_months),
    "gross_before_refund_if_no_other_adjustments": str(
        net_two_months + refund_total
    ),
})
~~~

Kết quả minh họa:
- Refund: 20.
- Net hai tháng: 80.
- Gross trước hoàn, nếu không có điều chỉnh khác: 100.

Trong dữ liệu thật, hãy đọc amount từ source đã đối soát, kiểm tra transaction status, duplicate, currency và posting date trước khi cộng.

## 21. Python: tạo bảng đối soát và phát hiện mismatch

~~~python
from decimal import Decimal
import pandas as pd

# Giả sử events là dữ liệu đã trích xuất từ approved ledger view.
events = pd.DataFrame([
    ("A", "PAY-A-001", "capture", "succeeded", "2026-01", "100.00", "XXX"),
    ("A", "REF-A-001", "refund", "succeeded", "2026-02", "-20.00", "XXX"),
], columns=[
    "order_id", "transaction_id", "transaction_type",
    "status", "posted_month", "amount", "currency_code"
])

# Không âm thầm loại duplicate.
duplicate_ids = events.loc[
    events["transaction_id"].duplicated(keep=False)
]

if not duplicate_ids.empty:
    raise ValueError("Duplicate transaction IDs require investigation")

eligible = events.loc[
    events["order_id"].eq("A")
    & events["status"].eq("succeeded")
].copy()

if eligible["currency_code"].nunique() != 1:
    raise ValueError("Mixed currencies: reconcile separately or convert by approved FX")

eligible["amount_decimal"] = eligible["amount"].map(Decimal)
net = sum(eligible["amount_decimal"], Decimal("0"))

expected_net = Decimal("80.00")
difference = net - expected_net

result = {
    "net_calculated": str(net),
    "net_expected": str(expected_net),
    "difference": str(difference),
    "reconciled": difference == Decimal("0.00"),
}

print(result)
~~~

Decimal phù hợp hơn float khi đối soát số tiền vì float có biểu diễn nhị phân gần đúng. Precision và rounding vẫn phải theo currency và quy tắc hệ thống. Ví dụ dùng XXX như mã placeholder vì đề bài không nêu loại tiền.

## 22. Python: kiểm tra tổng theo tháng và tổng hai tháng

~~~python
monthly = (
    eligible.groupby("posted_month", as_index=False)
    .agg(
        net_amount=(
            "amount_decimal",
            lambda values: sum(values, Decimal("0"))
        )
    )
)

two_month_total = sum(monthly["net_amount"], Decimal("0"))

print(monthly)
print("Two-month net:", two_month_total)
~~~

Với ledger minh họa:
- Tháng 1: +100.
- Tháng 2: -20.
- Hai tháng: +80.

Tổng tháng phải khớp tổng hai tháng:

\[
Net_{Jan}+Net_{Feb}=Net_{Jan-Feb}
\]

Nếu báo cáo tháng 2 chỉ hiển thị -20 nhưng báo cáo hai tháng hiển thị 80, điều đó không mâu thuẫn; chúng đang trả lời hai câu hỏi khác nhau. Phải hiển thị rõ cả kỳ và dấu của giao dịch.

## 23. R: tạo ledger và đối soát tổng

~~~r
ledger <- data.frame(
  order_id = c("A", "A"),
  transaction_id = c("PAY-A-001", "REF-A-001"),
  transaction_type = c("capture", "refund"),
  status = c("succeeded", "succeeded"),
  posted_month = c("2026-01", "2026-02"),
  amount_minor = c(10000L, -2000L),
  currency_code = c("XXX", "XXX")
)

stopifnot(!anyDuplicated(ledger$transaction_id))
stopifnot(all(ledger$order_id == "A"))
stopifnot(length(unique(ledger$currency_code)) == 1)

minor_unit_scale <- 100L # chỉ minh họa currency có 2 chữ số thập phân
net_two_months_minor <- sum(ledger$amount_minor)
refund_total_minor <- -sum(
  ledger$amount_minor[ledger$transaction_type == "refund"]
)

c(
  refund_total = refund_total_minor / minor_unit_scale,
  net_two_months = net_two_months_minor / minor_unit_scale,
  gross_if_refund_is_only_adjustment = (
    net_two_months_minor + refund_total_minor
  ) / minor_unit_scale
)
~~~

Ví dụ dùng integer minor units để tránh cộng tiền bằng số thực nhị phân. Scale 100 chỉ minh họa currency có hai chữ số thập phân; hệ thống thật phải lấy scale từ currency metadata. Với giá trị lớn hoặc phép tính phức tạp, dùng kiểu integer/decimal phù hợp và quy tắc rounding được phê duyệt. Kết quả là refund 20, net 80 và gross suy ra 100 theo giả định.

## 24. R: exception report cho transaction ID trùng

~~~r
duplicate_ids <- ledger$transaction_id[
  duplicated(ledger$transaction_id) |
  duplicated(ledger$transaction_id, fromLast = TRUE)
]

if (length(duplicate_ids) > 0) {
  stop("Duplicate transaction IDs require investigation")
}
~~~

Đoạn kiểm tra này dừng quy trình nếu transaction ID bị lặp. Không nên tự giữ dòng đầu tiên vì record lặp có thể khác amount, status hoặc provider reference.

## 25. Kiểm tra các bất biến đối soát

Một bộ kiểm tra tối thiểu cho đơn A:

| Kiểm tra | Điều kiện mong đợi | Nếu không đạt |
| --- | --- | --- |
| Order identity | Mọi event đều thuộc order A | Kiểm tra khóa join |
| Transaction uniqueness | Mỗi financial transaction ID chỉ có một hiệu lực | Điều tra duplicate/retry |
| Status | Chỉ lấy trạng thái đủ điều kiện theo rule | Kiểm tra mapping |
| Currency | Không cộng lẫn currency | Tách hoặc quy đổi được duyệt |
| Sign convention | Capture dương, refund âm theo ledger | Kiểm tra transform |
| Refund linkage | Refund gắn với order/payment hợp lệ | Kiểm tra provider reference |
| Time window | Event thuộc đúng hai tháng theo ngày đã chọn | Kiểm tra timezone/cutoff |
| Net total | Tổng amount_signed bằng 80 theo định nghĩa bài | Lập exception |
| Gross inference | 100 chỉ khi refund là điều chỉnh duy nhất | Xác minh fees/discounts/chargebacks |
| Source match | Provider và ledger không có chênh chưa giải thích | Escalate owner |

Không được đổi dữ liệu nguồn để làm bất biến đạt. Ghi mismatch thành exception có owner, lý do và trạng thái xử lý.

## 26. Bảng kết quả đối soát mẫu

Một báo cáo kết quả có thể trình bày như sau:

| Chỉ tiêu | Kết quả minh họa | Diễn giải |
| --- | ---: | --- |
| Order | A | Đơn đang đối soát |
| Refund tháng 2 | 20 | Giả định refund thành công |
| Net hai tháng | 80 | Dữ kiện được giao |
| Gross trước hoàn suy ra | 100 | Chỉ đúng nếu không có điều chỉnh khác |
| Difference so với expected net | 0 | Trong ledger minh họa |
| Currency | Chưa được cung cấp | Chưa thể xác nhận đơn vị tiền |
| Provider reference | Chưa được cung cấp | Cần tra cứu để xác minh |
| Accounting revenue | Chưa xác định | Cần policy/Finance xác nhận |

Cần phân biệt rõ **đối soát số học khớp** với **đối soát tài chính hoàn tất**. Một phép tính khớp 80 chưa chứng minh provider đã chuyển tiền hoặc Finance đã ghi nhận doanh thu đúng.

## 27. Phân loại mismatch và cách điều tra

| Mismatch | Dấu hiệu | Bước kiểm tra |
| --- | --- | --- |
| Missing capture | Refund có nhưng không thấy capture | Tra provider reference và kỳ trước |
| Duplicate refund | Tổng refund cao hơn expected | Kiểm transaction ID, retry và ingest |
| Refund pending | Yêu cầu hoàn nhưng chưa thành công | Kiểm status và settlement |
| Wrong month | Giao dịch nằm ở kỳ khác | Kiểm posted_at, settled_at và timezone |
| Wrong currency | Tổng cộng lẫn currency | Kiểm currency code và FX policy |
| Fee omitted | Net settlement khác net payment | Kiểm fee line |
| Chargeback omitted | Provider/bank thấp hơn ledger | Kiểm chargeback event |
| Join multiplication | Tổng tăng sau join | Kiểm grain/cardinality |
| Sign error | Refund bị cộng dương | Kiểm sign convention |
| Late-arriving event | Kết quả thay đổi sau backfill | Kiểm ingest time và restatement policy |

Không tự sửa mismatch bằng cách thêm một “plug number” để tổng khớp. Mọi adjustment phải có nguồn, transaction reference, lý do, người duyệt và audit trail.

## 28. Khi nào cần điều tra hoặc chuyển chuyên gia?

Analyst cần phối hợp đúng owner khi:
- Không rõ “tiền thuần” là cash, payment, settlement hay revenue.
- Refund status giữa platform và provider khác nhau.
- Có giao dịch trùng hoặc thiếu không giải thích được.
- Currency/FX hoặc rounding không thống nhất.
- Refund vượt số tiền capture hoặc không liên kết được payment.
- Chargeback, reserve hoặc fee chưa có định nghĩa.
- Số liệu dùng cho closing, tax, financial statements hoặc báo cáo chính thức.
- Có thay đổi dữ liệu sau khi kỳ đã khóa.

Vai trò thường gặp:
- **Data Owner/Payment Operations:** định nghĩa event, nguồn và trạng thái.
- **Engineering/Data Platform:** ingest, idempotency, lineage và join.
- **Finance/Accounting:** net revenue, recognition, fee, tax, closing và restatement.
- **Payment Provider/Operations:** transaction reference và settlement evidence.
- **Analyst:** query, phép tính, kiểm tra grain, exception report và diễn giải giới hạn.

Analyst không tự quyết định chính sách kế toán hoặc điều chỉnh sổ cái chính thức.

## 29. Ghi audit trail để phép đối soát có thể tái lập

Mỗi lần chạy đối soát nên lưu:
- reconciliation_run_id.
- Order ID và phạm vi thời gian.
- Metric definition/version.
- Source tables và snapshot/as-of.
- Query/code version.
- Transaction IDs đã bao gồm.
- Status mapping và sign convention.
- Currency và FX rule.
- Expected net, calculated net và difference.
- Exception IDs, owner và trạng thái.
- Người review, thời điểm và approval nếu cần.

Không chỉ lưu con số 80. Phải có khả năng truy ngược từ 80 về từng transaction event và nguồn gốc của nó.

## 30. Bài tập thực hành

Dùng đúng dữ kiện được giao: đơn A, khoản hoàn 20 trong tháng 2 và tiền thuần hai tháng 80. Các con số capture bổ sung dưới đây chỉ là giả định để làm bài tính, không phải dữ kiện mới của đề.

1. Viết công thức tổng quát để tính tiền thuần hai tháng.
2. Nếu refund 20 là điều chỉnh duy nhất, tính tiền trước hoàn.
3. Lập ledger minh họa có capture tháng 1 và refund tháng 2.
4. Vì sao không thể khẳng định gross là 100 nếu còn phí?
5. Phân biệt net cash movement và net revenue.
6. Nêu ba mốc thời gian có thể gán refund vào tháng khác nhau.
7. Vì sao một order có thể có nhiều payment transaction?
8. Phân biệt refund requested và refund succeeded.
9. Nếu đơn có hai refund 10 và 10, tổng refund là bao nhiêu?
10. Nếu capture 100, refund 20, fee 3 và chargeback 2 cùng được trừ trong metric, net là bao nhiêu?
11. Vì sao không được cộng USD và VND trực tiếp?
12. Một order có 2 item và 3 payment events; join trực tiếp có thể tạo bao nhiêu dòng?
13. Tại sao transaction ID cần duy nhất?
14. Nêu bốn bất biến cần kiểm tra trước khi kết luận.
15. Viết query SQL lấy event của order A trong hai tháng.
16. Viết công thức Python dùng Decimal để cộng amount.
17. Viết kiểm tra R để phát hiện duplicate transaction ID.
18. Nếu refund ở trạng thái pending, có tự động trừ vào net cash đã settlement không?
19. Nếu platform có refund 20 nhưng provider chưa có reference, cần làm gì?
20. Viết kết luận ngắn, nêu điều đã biết, điều suy ra và điều còn cần xác minh.

## 31. Đáp án và hướng suy luận

1. Net bằng tổng các financial event đủ điều kiện có dấu trong kỳ, theo đúng metric definition, currency và date basis.
2. Gross = 80 + 20 = 100, chỉ khi refund 20 là adjustment duy nhất và cùng phạm vi.
3. Minh họa: tháng 1 capture +100; tháng 2 refund -20; tổng +80. Đây là giả định ví dụ.
4. Vì fee, tax, discount, chargeback, reserve hoặc adjustment có thể làm net khác. Cần đưa đúng các khoản thuộc metric vào phương trình.
5. Net cash movement là dòng tiền vào/ra; net revenue theo chính sách ghi nhận kế toán, không nhất thiết cùng ngày hoặc cùng số.
6. requested_at, processed_at, settled_at, posted_at là các mốc có thể khác nhau.
7. Payment có thể retry, split tender, partial capture hoặc nhiều lần xử lý.
8. Requested là yêu cầu; succeeded là provider xác nhận giao dịch hoàn thành theo status mapping.
9. 20, nếu cả hai refund thành công, cùng currency và không bị ghi trùng.
10. 100 - 20 - 3 - 2 = 75, nếu cả ba khoản đều thuộc metric và được ghi nhận trong cùng kỳ.
11. Vì đơn vị khác nhau; cần tách theo currency hoặc dùng FX rule được duyệt.
12. Tối đa 6 dòng nếu join mỗi item với từng payment event theo order mà không tổng hợp trước (2 × 3).
13. Để phân biệt financial event, phát hiện duplicate/retry và truy vết provider reference.
14. Ví dụ: order identity, transaction uniqueness, status, currency, sign, time window, refund linkage, net total.
15. SELECT các trường transaction từ analytics.payment_ledger, lọc order_id = A, status đủ điều kiện và posted_at nằm trong khoảng đầu kỳ đến trước đầu tháng kế tiếp.
16. sum(events["amount"].map(Decimal), Decimal("0")), sau khi lọc event hợp lệ và kiểm currency.
17. anyDuplicated(ledger$transaction_id) hoặc kiểm tra duplicated() cả chiều đầu/cuối.
18. Không. Phải theo metric definition; pending chưa mặc định là tiền đã ra hoặc settlement hoàn tất.
19. Tra provider reference, kiểm trạng thái, ingest lag và payment transaction gốc; đưa vào exception chờ Payment Operations xác nhận, không tự đánh dấu reconciled.
20. Ví dụ: “Đơn A có refund 20 trong tháng 2 và tiền thuần hai tháng theo đề bài là 80. Nếu refund là điều chỉnh duy nhất, tiền thu trước hoàn suy ra là 100. Cần xác minh transaction capture, refund status, currency, posting date và các phí/điều chỉnh khác trước khi kết luận đối soát tài chính hoàn tất.”

## 32. Checklist trước khi đóng đối soát đơn A

~~~text
A. SCOPE / DEFINITION
[ ] Order ID và cửa sổ hai tháng đã xác định.
[ ] Định nghĩa net amount đã rõ: cash, payment, settlement hay revenue.
[ ] Date basis, timezone và cutoff được ghi.
[ ] Currency và rounding rule đã xác nhận.

B. TRANSACTIONS
[ ] Capture/payment events có transaction ID và provider reference.
[ ] Refund 20 có trạng thái đủ điều kiện theo metric.
[ ] Refund được liên kết với đúng order/payment.
[ ] Partial/multiple refund và reversal được xử lý đúng.
[ ] Không có duplicate hoặc missing event chưa giải thích.
[ ] Fee, tax, discount, chargeback và adjustment đã được xem xét.

C. RECONCILIATION
[ ] Grain và join cardinality được kiểm.
[ ] Sign convention thống nhất.
[ ] Tổng từng tháng khớp tổng hai tháng.
[ ] Net calculated khớp expected 80 theo định nghĩa.
[ ] Gross 100 chỉ được kết luận khi điều kiện điều chỉnh duy nhất đúng.
[ ] Provider/settlement evidence được kiểm ở đúng lớp cần thiết.

D. REVIEW / AUDIT
[ ] Mismatch có exception ID, owner và trạng thái.
[ ] Query/code, source snapshot và transaction list được lưu.
[ ] Finance/Payment Operations review khi phạm vi yêu cầu.
[ ] Kết luận phân biệt dữ kiện, giả định và suy luận.
[ ] Không gọi đối soát tài chính hoàn tất khi còn bằng chứng trọng yếu thiếu.
~~~

## 33. Kết luận: khớp số phải đi cùng khớp nguồn và khớp định nghĩa

Với dữ kiện đơn A có khoản hoàn 20 trong tháng 2 và tiền thuần hai tháng là 80, phép tính cho thấy tiền thu trước hoàn là 100 **nếu** refund là điều chỉnh duy nhất. Ledger minh họa khi đó là +100 ở tháng 1 và -20 ở tháng 2, tổng hai tháng +80.

Nhưng một phép trừ đúng chưa đủ để xác nhận đối soát. Analyst phải xác minh transaction ID, trạng thái refund, ngày posting/settlement, currency, phí và các điều chỉnh khác; đồng thời tránh join làm nhân bản dòng tiền. Cũng phải gọi đúng tên metric: cash movement, payment, settlement hay revenue.

Một báo cáo có thể kiểm tra được cần giữ cả dữ kiện, giả định, query, transaction reference và exception. Khi còn thiếu bằng chứng, kết luận đúng là “khớp theo dữ liệu và định nghĩa hiện có, còn chờ xác minh” thay vì tuyên bố đã đối soát tài chính hoàn tất.

**Thông điệp cuối:** Đối soát tốt không chỉ tạo ra tổng 80. Nó giải thích được từng dòng tạo nên 80, tại sao khoản hoàn 20 nằm trong tháng 2, điều kiện nào cho phép suy ra 100 và bằng chứng nào còn cần trước khi đóng kỳ.

