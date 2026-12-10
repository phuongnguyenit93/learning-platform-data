# Nhất quán giữa các trường trong cùng một bản ghi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **nhất quán nội bản ghi (intra-record consistency)**: các trường trong một bản ghi phải cùng tuân thủ những ràng buộc nghiệp vụ và quan hệ logic đã được xác định.
2. Phân biệt kiểm tra nhất quán với **đầy đủ, hợp lệ, chính xác, duy nhất và kịp thời**; nhận ra một bản ghi có thể có tất cả trường đúng định dạng nhưng vẫn tự mâu thuẫn.
3. Thiết kế các quy tắc **phụ thuộc điều kiện**, **tổ hợp trạng thái**, **thứ tự mốc thời gian**, **ràng buộc số học** và **sự phù hợp của đơn vị/tiền tệ**.
4. Xử lý đúng `NULL`, trường chưa đến thời hạn điền, trường không áp dụng và quy tắc không đủ dữ kiện; không coi `UNKNOWN` là `PASS` hoặc `FAIL` một cách tùy tiện.
5. Hiện thực phép đo và bằng chứng bằng **PostgreSQL**, mô hình hóa kết quả **Java 17+**, tránh sai số tiền tệ và lỗi truy vết khi dữ liệu có phiên bản.
6. Định nghĩa tỷ lệ lỗi, mẫu số, mức ảnh hưởng và quy trình phát hiện–cách ly–khắc phục–đánh giá lại trong pipeline.

**Bối cảnh:** Bài học thuộc chương **Tính nhất quán** của module **DATA_QUALITY**. Module tập trung đánh giá chất lượng dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, kết hợp data profiling, thiết kế chỉ số/quy tắc, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Ở bài này, phạm vi chính là **một bản ghi logic**: không chỉ hỏi mỗi trường có “đúng riêng lẻ” không, mà còn hỏi **những trường đó có thể cùng đúng theo nghiệp vụ hay không**.

## 1. Một bản ghi có thể hợp lệ từng trường nhưng tự mâu thuẫn

Hãy xem một bản ghi đơn hàng minh họa:

```json
{
  "order_id": "O-203",
  "order_status": "DELIVERED",
  "fulfillment_method": "SHIP",
  "paid_at": "2026-12-09T10:00:00+07:00",
  "shipped_at": "2026-12-09T15:00:00+07:00",
  "delivered_at": "2026-12-09T13:00:00+07:00",
  "item_subtotal_vnd": 300000,
  "discount_vnd": 20000,
  "shipping_fee_vnd": 15000,
  "tax_vnd": 0,
  "payable_total_vnd": 300000
}
```

Mỗi timestamp đều có cú pháp hợp lệ. Các khoản tiền đều là số không âm. Giá trị trạng thái `DELIVERED` thuộc danh mục cho phép. Nhưng bản ghi có ít nhất **hai mâu thuẫn**:

- `delivered_at` là 13:00, **sớm hơn `shipped_at` 15:00**. Nếu hợp đồng yêu cầu hàng phải được bàn giao vận chuyển trước khi ghi hoàn tất giao, đây là lỗi thứ tự.
- Theo công thức giá đã duyệt trong ví dụ, tổng phải thanh toán là `300000 - 20000 + 15000 + 0 = 295000` VND, **khác** `payable_total_vnd=300000`.

Đó là vấn đề **nhất quán nội bản ghi**: hai hay nhiều trường cùng xuất hiện nhưng không thỏa một quan hệ logic. Việc tất cả giá trị đều `NOT NULL` hoặc parse được không có nghĩa bản ghi đáng tin.

Ngược lại, nếu đơn được giao theo quy trình đặc biệt không cần trạng thái `SHIPPED`, hoặc `payable_total_vnd` bao gồm một khoản phí chưa mô hình hóa, kết luận ở trên **phụ thuộc hợp đồng nghiệp vụ**. Không được tự tạo invariant rồi tuyên bố dữ liệu sai khi các quy trình thực tế không tuân theo giả định đó.

### 1.1. Thế nào là một bản ghi logic?

Một hàng trong bảng snapshot đơn hàng có thể là **trạng thái hiện hành của một đơn**. Một hàng trong event log lại có thể là **một sự kiện thay đổi trạng thái**. Hai trường hợp khác nhau:

| Mô hình | Grain | Quy tắc hợp lý | Quy tắc dễ gây sai |
| --- | --- | --- | --- |
| `orders_current` | Một dòng hiện hành / đơn | `status=DELIVERED` yêu cầu `delivered_at` hợp lệ và không trước `shipped_at`, nếu đó là hợp đồng | Đếm hai sự kiện của cùng đơn là trùng bản ghi |
| `order_events` | Một dòng / sự kiện | `event_type=SHIPPED` cần `occurred_at` và thông tin vận chuyển phù hợp | Yêu cầu mọi sự kiện đều phải có `delivered_at` |
| `order_line` | Một dòng / mặt hàng của đơn | `line_total` phải nhất quán với `quantity × unit_price` sau các phép điều chỉnh đã định | So từng `line_total` với tổng tiền toàn đơn |

Muốn kiểm tra **giữa các trường trong cùng bản ghi**, phải cố định đúng **grain, loại đối tượng và phiên bản của bản ghi**. Nếu chuyển qua nhiều bảng hoặc nhiều dòng sự kiện để đối chiếu, đó là bài toán nhất quán liên bản ghi/nguồn và cần hợp đồng riêng.

## 2. Phân biệt nhất quán với các chiều chất lượng khác

| Khía cạnh | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Completeness — đầy đủ** | Trường bắt buộc có giá trị không? | `shipped_at` bị thiếu khi đơn đã giao |
| **Validity — hợp lệ** | Giá trị riêng lẻ thuộc miền hợp lệ không? | `order_status='DELIVERD'` sai danh mục; ngày 31/2 không tồn tại |
| **Consistency — nhất quán** | Những trường có phù hợp về logic không? | `delivered_at < shipped_at`; tổng tiền khác công thức |
| **Accuracy — chính xác** | Giá trị có đúng với bằng chứng thực tế không? | Số tiền có khớp sổ thanh toán đã đối soát không? |
| **Uniqueness — duy nhất** | Có nhiều bản ghi cùng khóa không được phép trùng? | Hai dòng hiện hành cùng `order_id` |
| **Timeliness — kịp thời** | Dữ liệu có sẵn đúng SLA không? | Đơn giao lúc 09:00 nhưng kho dữ liệu cập nhật lúc 15:00 |

Một điều kiện có thể liên quan **nhiều chiều**. Ví dụ “đã giao thì phải có `delivered_at`” vừa là **đầy đủ có điều kiện**, vừa là điều kiện để các trường nhất quán. Nhóm quản trị cần quyết định cách gắn `dimension` chính và nhãn phụ mà không **đếm lại cùng một lỗi** như hai bản ghi lỗi riêng biệt trong chỉ số tổng.

**Nhất quán không chứng minh chính xác.** Nếu `payable_total=295000` khớp công thức tính từ các dòng tiền trong cùng bản ghi, cả năm trường vẫn có thể cùng sai do bảng giá đầu vào sai. Muốn kiểm tra accuracy, cần chứng từ hoặc nguồn độc lập có thẩm quyền.

## 3. Các nhóm ràng buộc nội bản ghi

| Nhóm kiểm tra | Invariant minh họa | Vấn đề phát hiện |
| --- | --- | --- |
| **Phụ thuộc điều kiện** | Nếu `fulfillment_method=SHIP` và `status=READY_TO_SHIP` thì `shipping_address` phải có | Trạng thái đã cần vận chuyển nhưng thiếu thuộc tính phục vụ vận chuyển |
| **Tổ hợp trạng thái** | `status=CANCELLED` không đồng thời mang `delivered_at` trong quy trình không cho hoàn tất sau hủy | Hai trạng thái giai đoạn loại trừ nhau |
| **Thứ tự thời gian** | Khi cả hai có nghĩa, `created_at <= paid_at <= shipped_at <= delivered_at` trong luồng giao chuẩn | Sự kiện bị đảo thứ tự, sai vùng giờ hoặc nhập tay |
| **Tổng số học** | `total = subtotal - discount + shipping + tax` | Tổng sai, thiếu khoản điều chỉnh, sai quy tắc làm tròn |
| **Ràng buộc miền liên quan** | Nếu `currency=VND` thì tiền được lưu đúng đơn vị VND nguyên | Một trường quy định ý nghĩa của trường khác |
| **Khoảng giá trị phụ thuộc** | `0 <= discount <= item_subtotal` theo chính sách giảm trực tiếp mặt hàng | Chiết khấu vượt số tiền được phép |
| **Lựa chọn độc quyền** | Nếu `fulfillment_method=PICKUP` thì phải có `pickup_location_id`; nếu `SHIP` thì địa chỉ giao là bắt buộc ở mốc thích hợp | Đối tượng không có dữ liệu phục vụ nhánh đã chọn |
| **Cờ và giá trị** | `refund_applied=true` yêu cầu `refund_amount>0`, nếu nghiệp vụ định nghĩa một lần hoàn thực tế | Cờ không khớp giá trị liên quan |

Những invariant trên **chỉ là ví dụ cần được ký duyệt theo nghiệp vụ**. Chẳng hạn:

- Đơn được giao vẫn có thể bị **hoàn tiền sau giao**; không được đặt quy tắc “`REFUNDED` ⇒ `delivered_at IS NULL`” nếu thực tế cho phép.
- Đơn **có thanh toán một phần** có thể có `paid_amount < payable_total`. Quy tắc “`paid_amount=payable_total`” chỉ áp dụng nếu trạng thái thanh toán định nghĩa đã **thu đủ** và tất cả khoản hoàn/điều chỉnh được xử lý cùng kỳ.
- Đơn **nhận tại cửa hàng** không bắt buộc có địa chỉ giao hàng; nếu một bản ghi chứa địa chỉ từ hồ sơ khách thì cũng không tự động là mâu thuẫn.
- Ngày hoàn thành có thể sớm hơn **ngày dự kiến**, đây thường là điều tốt chứ không phải lỗi thứ tự.

Mỗi rule cần nêu rõ **khi nào được áp dụng**, không chỉ nêu biểu thức logic.

## 4. Viết rule có điều kiện áp dụng, tiền đề và kết luận

Một quy tắc đáng tin thường có dạng:

\[
\text{Applicability}(r) \;\Rightarrow\; \text{Invariant}(r).
\]

Ví dụ:

> Với bản ghi thuộc snapshot đơn hàng hiện hành, nếu `fulfillment_method=SHIP` và `order_status=DELIVERED`, thì `shipped_at` và `delivered_at` phải cùng có, và `delivered_at >= shipped_at`.

Điều kiện trên có bốn thành phần:

1. **Phạm vi:** bảng trạng thái hiện hành, một dòng mỗi đơn, snapshot/version cố định.
2. **Điều kiện áp dụng:** một đơn giao tận nơi có trạng thái `DELIVERED`.
3. **Tiền đề đánh giá:** có đủ hai timestamp để so; nếu thiếu, cần lỗi đầy đủ riêng hoặc trạng thái chưa thể đánh giá.
4. **Kết luận:** thời điểm nhận hàng không được trước thời điểm giao cho đơn vị vận chuyển.

Hãy định nghĩa cụ thể sự khác nhau giữa:

- `PASS`: điều kiện áp dụng đã biết rõ và invariant đạt.
- `FAIL`: đã đánh giá với đủ dữ kiện và invariant bị vi phạm.
- `SKIPPED`: rule không áp dụng theo hợp đồng, ví dụ đơn `PICKUP` trong rule giao vận chuyển.
- `INDETERMINATE`: thiếu ngữ cảnh/timestamp cần thiết hoặc version quy tắc không đủ để kết luận.
- `ERROR`: engine không tính được do lỗi kỹ thuật, không phải dữ liệu đã được chứng minh là sai.

Với các rule **bắt buộc có trường phụ thuộc**, có thể phát một kết quả `FAIL` riêng cho **độ đầy đủ có điều kiện**. Không nên vừa đánh dấu `FAIL` thứ tự thời gian vừa dùng `NULL` làm số 0 để bịa một mốc; rule thứ tự chỉ có căn cứ khi hai timestamp hợp lệ.

### 4.1. Biểu diễn implication với logic ba giá trị

Trong SQL, biểu thức `NULL` làm nhiều phép so sánh thành **`UNKNOWN`** chứ không phải `FALSE`. Ví dụ:

```sql
-- SQL ba giá trị: cả hai phép so có thể trả UNKNOWN nếu một vế NULL.
SELECT
    NULL::timestamptz
      <= TIMESTAMPTZ '2026-12-10 12:00:00+07' AS is_before,
    (NULL::numeric = 100::numeric) AS amount_matches;
```

Nếu dùng:

```sql
-- Không đủ: các dòng NULL không xuất hiện vì WHERE chỉ chọn TRUE.
SELECT *
FROM orders_current
WHERE NOT (delivered_at >= shipped_at);
```

Hai timestamp bị thiếu không thuộc `WHERE` vì `NOT UNKNOWN` vẫn là `UNKNOWN`. Điều đó không chứng minh bản ghi đạt rule. Cần **phân loại tiền đề và kết quả**, ví dụ bằng `CASE` có nhánh `IS NULL` rõ ràng.

### 4.2. Phân biệt thiếu trước hạn với thiếu khi đã phải có

`created_at` nên có ngay khi đơn được tạo; `delivered_at` có thể trống ở trạng thái `PAID` hoặc `SHIPPED`. Nếu rule yêu cầu tất cả timestamp không rỗng ở mọi giai đoạn, tỷ lệ lỗi sẽ cao giả tạo. Sử dụng **state machine** hoặc danh mục vòng đời theo phiên bản để biết khi nào một trường phải có.

Ví dụ một luồng đơn giao hàng được phép:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID
    PAID --> READY_TO_SHIP
    READY_TO_SHIP --> SHIPPED
    SHIPPED --> DELIVERED
    CREATED --> CANCELLED
    PAID --> CANCELLED
    READY_TO_SHIP --> CANCELLED
```

Đây là **một mô hình minh họa tối giản**. Trong hệ thống thực tế có thể có `PARTIALLY_PAID`, `PAYMENT_FAILED`, `RETURNED`, `REFUNDED`, tái giao hoặc hủy sau giao. Không áp dụng state machine này lên mọi đơn/hệ thống nếu chưa xác minh quy trình thật.

## 5. Thiết kế rule tiền tệ: ràng buộc số học và làm tròn

Giả sử bộ phận giá hàng định nghĩa:

\[
\text{payable\_total\_vnd}
=\text{item\_subtotal\_vnd}
-\text{discount\_vnd}
+\text{shipping\_fee\_vnd}
+\text{tax\_vnd}.
\]

Điều kiện cần:

- Bốn thành phần và tổng đều ở **cùng đơn vị VND**, cùng định nghĩa **đã/ chưa bao gồm thuế**, cùng snapshot và cùng grain.
- `discount_vnd` là khoản giảm trực tiếp trong mô hình, **không** đại diện cho hoàn tiền được hạch toán sau giao.
- Các giá trị làm tròn theo chính sách đã duyệt. Với VND nguyên, dùng `NUMERIC(18,0)` hoặc `BigDecimal`; không dùng `double` để kiểm tra số tiền giao dịch.
- Nếu `shipping_fee_vnd` đã được bao gồm trong `item_subtotal_vnd`, công thức trên **không áp dụng**; phải dùng định nghĩa khác.

Với ví dụ:

```text
item_subtotal_vnd = 300000
discount_vnd      = 20000
shipping_fee_vnd  = 15000
tax_vnd           = 0
payable_total_vnd = 300000
expected_total    = 295000
difference        = 5000
```

Theo hợp đồng này, bất biến tổng tiền **FAIL**, nhưng không đủ để xác định **trường nào sai**: có thể tổng sai, discount thiếu cập nhật, phí giao sai hoặc cấu trúc công thức chưa phản ánh điều chỉnh mới. Kết quả phải nêu **các thành phần và phiên bản công thức**, không tự ghi đè `payable_total_vnd` bằng con số tính lại khi chưa có căn cứ.

### 5.1. Tolerance có được chấp nhận không?

Khi dữ liệu đã là số nguyên VND và hợp đồng yêu cầu khớp tuyệt đối, dùng:

```text
ABS(payable_total_vnd - expected_total_vnd) = 0
```

Nếu hệ thống thực tế cho phép chênh lệch do quy tắc phân bổ thuế/điểm thưởng, **mức dung sai phải có nguồn phê duyệt**, là một phần của `rule_version` và phù hợp đơn vị. Đừng tự đặt `±1000 VND` để giảm số lỗi. Có thể cần so từng thành phần trước khi so tổng để phát hiện chính xác loại chênh lệch.

### 5.2. Đúng phép cộng chưa chứng minh đúng tiền thực thu

Phép cộng nội bản ghi đo **consistency** giữa các thành phần. Nếu mọi thành phần đều lấy từ một bảng giá sai, phép cộng vẫn PASS. Muốn xác nhận tiền đã thực thu, cần đối chiếu **accuracy** với chứng từ/ledger đáng tin và đúng thời điểm; muốn xác nhận không có dòng giao dịch lặp, cần **uniqueness** ở grain giao dịch.

## 6. Nhất quán của các mốc thời gian

Các quy tắc thời gian phải so sánh **instant đã chuẩn hóa cùng hệ quy chiếu**. Không so chuỗi timestamp vì hai chuỗi có offset khác nhau vẫn có thể mô tả **cùng thời điểm tuyệt đối**.

Ví dụ:

```text
2026-12-09T10:00:00+07:00
2026-12-09T03:00:00Z
```

Hai giá trị là cùng một instant. Truy vấn `TIMESTAMPTZ` trong PostgreSQL và `Instant` trong Java có thể so chính xác theo trục thời gian; còn `TIMESTAMP WITHOUT TIME ZONE` là ngày giờ cục bộ và cần ngữ cảnh zone/offset trước khi suy ra thứ tự tuyệt đối.

Các ràng buộc minh họa:

- `paid_at >= created_at` nếu `paid_at` thực sự là lúc đã trả tiền và quy trình không cho thanh toán trước khi tạo đơn.
- `delivered_at >= shipped_at` nếu có cả hai và định nghĩa “giao” diễn ra sau “bàn giao vận chuyển”.
- `cancelled_at >= created_at` nếu thời điểm hủy được ghi sau tạo đơn; không yêu cầu đơn hủy phải chưa từng được thanh toán.
- `received_at >= event_at` **không luôn đúng tuyệt đối** nếu nguồn bị lệch đồng hồ hoặc timestamp sự kiện được sinh sau khi nhận; cần quy tắc **clock skew** và đây thường liên quan đến timeliness/validity thời gian hơn là lỗi trạng thái nội bản ghi.

**Ngữ cảnh bất đồng bộ:** Dữ liệu denormalized có thể cập nhật trạng thái `DELIVERED` trước khi đồng bộ xong `delivered_at`. Tại một snapshot tạm, quan hệ bị thiếu không tự chứng minh sự kiện nguồn sai. Cần phân biệt:

1. **Trạng thái tạm/chưa chín dữ liệu**: chờ cửa sổ grace và đánh giá lại.
2. **Mâu thuẫn bền vững**: sau deadline đồng bộ vẫn không thỏa invariant.
3. **Sai định nghĩa**: trạng thái và timestamp biểu diễn các sự kiện khác nhau hoặc contract không còn phù hợp.

Những điều này phải phản ánh trong phép đo: `snapshot_id`, `as_of`, mức hoàn tất và lịch sử chạy lại.

## 7. Thiết kế mã quy tắc và hợp đồng kết quả

Tổ chức nên dùng mã rule ổn định, có phiên bản:

| Rule ID minh họa | Điều kiện áp dụng | Kiểm tra | Loại lỗi |
| --- | --- | --- | --- |
| `DQ.ORDER.DELIVERY_CHRONOLOGY` | `SHIP`, `DELIVERED`, đủ hai mốc | `delivered_at >= shipped_at` | `DELIVERY_BEFORE_SHIPPING` |
| `DQ.ORDER.PAYABLE_COMPONENT_SUM` | Đơn sử dụng công thức tiền được duyệt, đủ các khoản | Tổng tiền khớp công thức | `PAYABLE_TOTAL_MISMATCH` |
| `DQ.ORDER.DISCOUNT_WITHIN_SUBTOTAL` | Đơn áp dụng discount trực tiếp trên hàng | `0 <= discount <= subtotal` | `DISCOUNT_OUT_OF_BOUND` |
| `DQ.ORDER.READY_SHIP_ADDRESS_REQUIRED` | `SHIP`, `READY_TO_SHIP` | Địa chỉ giao có giá trị đủ theo contract | `REQUIRED_ADDRESS_MISSING` |
| `DQ.ORDER.CANCEL_NOT_DELIVERED` | Quy trình đơn chuẩn không cho hủy sau giao | `CANCELLED` không đi cùng `delivered_at` | `CANCELLED_WITH_DELIVERY_TIMESTAMP` |
| `DQ.ORDER.FULFILLMENT_STATE_COMBINATION` | Có mã fulfillment và status | Tổ hợp nằm trong bảng trạng thái cho phép | `INVALID_STATE_COMBINATION` |

Kết quả nên chứa tối thiểu:

```json
{
  "result_id": "run-20261210-01:O-203:DQ.ORDER.DELIVERY_CHRONOLOGY",
  "run_id": "run-20261210-01",
  "rule_id": "DQ.ORDER.DELIVERY_CHRONOLOGY",
  "rule_version": "1.0.0",
  "dimension": "CONSISTENCY",
  "dataset": "orders_current",
  "snapshot_id": "orders-20261210-1200",
  "scope_type": "ROW",
  "scope_key": {
    "source_system": "checkout",
    "order_id": "O-203"
  },
  "outcome": "FAIL",
  "reason_code": "DELIVERY_BEFORE_SHIPPING",
  "observed": {
    "shipped_at": "2026-12-09T08:00:00Z",
    "delivered_at": "2026-12-09T06:00:00Z"
  },
  "expected_condition": "delivered_at >= shipped_at",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:01:00Z",
  "severity": "HIGH"
}
```

Mốc `shipped_at=08:00Z` tương đương 15:00 +07; `delivered_at=06:00Z` tương đương 13:00 +07. Bằng chứng giữ rõ cả hai mốc; không tự suy đoán trường nào phải sửa.

Trong môi trường có dữ liệu cá nhân hoặc tài chính, tránh đưa nguyên văn `shipping_address`, số thẻ hoặc thông tin khách vào log lỗi. Ưu tiên lưu **cờ rỗng, ID bản ghi, độ lệch số, metadata rule và `evidence_ref`** trỏ đến chứng cứ có phân quyền.

### 7.1. Phân biệt kết quả rule và trạng thái khắc phục

`outcome=FAIL` là kết luận ở snapshot hiện tại. `remediation_state=WAITING_FOR_SOURCE` chỉ nói đang chờ nguồn xác minh. Khi được sửa, lần chạy mới có thể `PASS`, còn kết quả `FAIL` cũ phải được giữ để kiểm toán. Không xóa lịch sử hoặc làm số liệu kỳ trước thay đổi âm thầm.

## 8. Data profiling cho các mối quan hệ nội bản ghi

Trước khi chốt invariant, nên khảo sát **những tổ hợp đang tồn tại**:

- Đếm phân bố `order_status × fulfillment_method` và tỷ lệ theo nguồn/app version.
- Đếm những dòng có cả `shipped_at` và `delivered_at` để biết coverage của kiểm tra thứ tự; đếm riêng dòng thiếu từng mốc.
- Xem phân bố `payable_total - expected_total`, nhóm sai lệch phổ biến, median và giá trị cực trị; không tự sửa tất cả về số phổ biến.
- Phân tích cờ `cancelled_at IS NOT NULL` theo trạng thái và cửa sổ thời gian.
- Kiểm tra rule theo **phân vùng, source_system, product/fulfillment type**, vì có thể có quy trình hợp lệ khác nhau.
- Xác định có **schema hoặc rule version** cũ ở những snapshot lịch sử, tránh gắn nhãn sai cho dữ liệu từ quy trình chưa sử dụng trường mới.

Một dấu hiệu chưa đủ để kết luận: nếu 99,9% đơn `DELIVERED` có `shipped_at`, vẫn có thể có 0,1% luồng giao nội bộ không tạo `shipped_at` theo thiết kế. Cần hỏi owner nghiệp vụ trước khi biến mô hình quan sát thành quy tắc bắt buộc.

**Khuyến nghị lưu đường cơ sở:** số trường hợp áp dụng, số `PASS`, `FAIL`, `SKIPPED`, `INDETERMINATE`, số bản ghi lỗi duy nhất, và snapshot/version cho mỗi kỳ. Tỷ lệ lỗi chỉ có ý nghĩa khi cùng định nghĩa rule và mẫu số.

## 9. PostgreSQL: tạo kết quả kiểm tra liên trường theo từng bản ghi

Giả sử hệ thống có bảng snapshot bất biến `orders_current`, với một dòng cho mỗi đơn:

```text
orders_current(
    order_row_id         BIGINT PRIMARY KEY,
    snapshot_id          TEXT,
    source_system        TEXT,
    order_id             TEXT,
    order_status         TEXT,
    fulfillment_method   TEXT,
    shipping_address     TEXT,
    created_at           TIMESTAMPTZ,
    paid_at              TIMESTAMPTZ,
    shipped_at           TIMESTAMPTZ,
    delivered_at         TIMESTAMPTZ,
    cancelled_at         TIMESTAMPTZ,
    currency             TEXT,
    item_subtotal_vnd    NUMERIC(18,0),
    discount_vnd         NUMERIC(18,0),
    shipping_fee_vnd     NUMERIC(18,0),
    tax_vnd              NUMERIC(18,0),
    payable_total_vnd    NUMERIC(18,0),
    available_at         TIMESTAMPTZ
)
```

Trong bài thực hành, bảng này **đã được khử trùng theo đơn** ở tầng trước; kết quả ở cấp `ROW` không tự bảo đảm khóa nghiệp vụ duy nhất. `snapshot_id` trỏ tới **phiên bản có thể tái hiện**. Các mã trạng thái giả định là `CREATED`, `PAID`, `READY_TO_SHIP`, `SHIPPED`, `DELIVERED` và `CANCELLED`; phương thức fulfillment là `SHIP` hoặc `PICKUP`. Những giá trị này cần được thay bằng contract thực tế khi triển khai.

### 9.1. Phân loại PASS/FAIL/SKIPPED/INDETERMINATE

Đo ba quy tắc ở cấp dòng:

1. `DELIVERY_CHRONOLOGY`: trong luồng `SHIP`, đơn `DELIVERED` phải có hai timestamp và `delivered_at >= shipped_at`.
2. `PAYABLE_COMPONENT_SUM`: đối với đơn dùng tiền VND và công thức đã duyệt, `payable_total` phải bằng tổng thành phần.
3. `DISCOUNT_WITHIN_SUBTOTAL`: ở đơn có đủ hai số tiền, chiết khấu trong khoảng từ 0 đến giá trị hàng.

```sql
-- PostgreSQL. Phân loại theo grain một đơn / một snapshot.
WITH scoped AS (
    SELECT *
    FROM orders_current
    WHERE snapshot_id = 'orders-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
),
evaluated AS (
    SELECT o.*,
        CASE
            WHEN order_status IS NULL OR fulfillment_method IS NULL
                THEN 'INDETERMINATE'
            WHEN order_status NOT IN (
                'CREATED', 'PAID', 'READY_TO_SHIP',
                'SHIPPED', 'DELIVERED', 'CANCELLED'
            ) OR fulfillment_method NOT IN ('SHIP', 'PICKUP')
                THEN 'INDETERMINATE'
            WHEN order_status <> 'DELIVERED'
              OR fulfillment_method <> 'SHIP'
                THEN 'SKIPPED'
            WHEN shipped_at IS NULL OR delivered_at IS NULL
                THEN 'INDETERMINATE'
            WHEN delivered_at < shipped_at
                THEN 'FAIL'
            ELSE 'PASS'
        END AS chronology_outcome,
        CASE
            WHEN currency IS NULL
                THEN 'INDETERMINATE'
            WHEN currency <> 'VND'
                THEN 'SKIPPED'
            WHEN item_subtotal_vnd IS NULL
              OR discount_vnd IS NULL
              OR shipping_fee_vnd IS NULL
              OR tax_vnd IS NULL
              OR payable_total_vnd IS NULL
                THEN 'INDETERMINATE'
            WHEN payable_total_vnd <> (
                item_subtotal_vnd - discount_vnd
                + shipping_fee_vnd + tax_vnd
            )
                THEN 'FAIL'
            ELSE 'PASS'
        END AS amount_outcome,
        CASE
            WHEN currency IS NULL
                THEN 'INDETERMINATE'
            WHEN currency <> 'VND'
                THEN 'SKIPPED'
            WHEN item_subtotal_vnd IS NULL OR discount_vnd IS NULL
                THEN 'INDETERMINATE'
            WHEN discount_vnd < 0
              OR item_subtotal_vnd < 0
              OR discount_vnd > item_subtotal_vnd
                THEN 'FAIL'
            ELSE 'PASS'
        END AS discount_outcome
    FROM scoped AS o
),
rule_results AS (
    SELECT
        e.snapshot_id,
        e.order_row_id,
        e.source_system,
        e.order_id,
        x.rule_id,
        x.rule_version,
        x.outcome,
        x.evidence,
        CASE
            WHEN x.outcome = 'FAIL'
                THEN x.failure_reason
            WHEN x.outcome = 'SKIPPED'
                THEN 'RULE_NOT_APPLICABLE'
            WHEN x.outcome = 'INDETERMINATE'
                THEN 'INSUFFICIENT_OR_INVALID_PREREQUISITE'
            ELSE 'CONDITION_SATISFIED'
        END AS reason_code
    FROM evaluated AS e
    CROSS JOIN LATERAL (
        VALUES
        (
            'DQ.ORDER.DELIVERY_CHRONOLOGY'::text,
            '1.0.0'::text,
            e.chronology_outcome,
            'DELIVERY_BEFORE_SHIPPING'::text,
            jsonb_build_object(
                'order_status', e.order_status,
                'fulfillment_method', e.fulfillment_method,
                'shipped_at', e.shipped_at,
                'delivered_at', e.delivered_at
            )
        ),
        (
            'DQ.ORDER.PAYABLE_COMPONENT_SUM'::text,
            '1.0.0'::text,
            e.amount_outcome,
            'PAYABLE_TOTAL_MISMATCH'::text,
            jsonb_build_object(
                'currency', e.currency,
                'subtotal', e.item_subtotal_vnd,
                'discount', e.discount_vnd,
                'shipping_fee', e.shipping_fee_vnd,
                'tax', e.tax_vnd,
                'payable_total', e.payable_total_vnd,
                'expected_total',
                    e.item_subtotal_vnd - e.discount_vnd
                    + e.shipping_fee_vnd + e.tax_vnd
            )
        ),
        (
            'DQ.ORDER.DISCOUNT_WITHIN_SUBTOTAL'::text,
            '1.0.0'::text,
            e.discount_outcome,
            'DISCOUNT_OUT_OF_BOUND'::text,
            jsonb_build_object(
                'currency', e.currency,
                'subtotal', e.item_subtotal_vnd,
                'discount', e.discount_vnd
            )
        )
    ) AS x(
        rule_id, rule_version, outcome, failure_reason, evidence
    )
)
SELECT
    snapshot_id, order_row_id, source_system, order_id,
    rule_id, rule_version, outcome, reason_code, evidence
FROM rule_results
ORDER BY order_row_id, rule_id;
```

**Giải thích kết quả:**

1. `scoped` chọn một snapshot và cutoff cố định. Việc dùng `available_at` **không tự tái hiện được giá trị cũ** nếu bảng bị cập nhật trực tiếp; snapshot phải thực sự có lịch sử hoặc được đóng băng.
2. Rule thời gian chỉ **đánh giá khi `status=DELIVERED` và `method=SHIP`**, tránh gắn lỗi thiếu `delivered_at` ở đơn chưa giao. Nếu một trong hai mốc thiếu, trả `INDETERMINATE`; quy tắc đầy đủ có điều kiện nên xử lý thiếu mốc riêng.
3. Rule tiền chỉ áp dụng cho `currency=VND`. Khi tiền tệ khác, `SKIPPED` vì phải có rule/công thức tương ứng; khi thiếu `currency`, không biết có áp dụng công thức VND hay không nên trả `INDETERMINATE`.
4. Rule chiết khấu và rule cộng tiền là **hai khẳng định khác nhau**. Một đơn có `discount<0` nhưng tổng cộng đúng công thức có thể `PASS` ở rule cộng và `FAIL` ở rule miền chiết khấu; cần điều tra cả hai.
5. `CROSS JOIN LATERAL VALUES` tạo **một kết quả / quy tắc / dòng** và giữ các bằng chứng liên quan. Không nhúng `shipping_address` thô vào `evidence` để tránh lộ dữ liệu cá nhân.
6. `reason_code` của các trạng thái không xác định ở đây là mã tổng quát; hệ thống vận hành có thể tách cụ thể `MISSING_STATUS`, `MISSING_SHIPPED_AT`, `MISSING_AMOUNT_COMPONENT`, `UNMAPPED_FULFILLMENT` để điều phối đúng owner.

**Lưu ý về trạng thái không hợp lệ:** Khi `order_status` nằm ngoài domain, rule chronology không đưa vào nhóm `SKIPPED`. Kết quả là `INDETERMINATE` vì chưa đủ điều kiện ứng dụng rule; quy tắc **validity** riêng phải báo trạng thái ngoài danh mục.

### 9.2. Tính mẫu số và tỷ lệ lỗi cho từng quy tắc

Giả sử kết quả đã được lưu vào bảng `dq_consistency_results`, mỗi `(run_id, snapshot_id, rule_id, rule_version, order_row_id)` có **đúng một bản kết quả có hiệu lực**:

```text
dq_consistency_results(
    run_id TEXT,
    snapshot_id TEXT,
    rule_id TEXT,
    rule_version TEXT,
    order_row_id BIGINT,
    outcome TEXT,
    reason_code TEXT
)
```

```sql
SELECT
    rule_id,
    rule_version,
    COUNT(*) AS target_rows,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE outcome = 'SKIPPED') AS skipped,
    COUNT(*) FILTER (
        WHERE outcome = 'INDETERMINATE'
    ) AS indeterminate,
    COUNT(*) FILTER (WHERE outcome = 'ERROR') AS execution_errors,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS failure_pct_evaluated
FROM dq_consistency_results
WHERE run_id = 'dq-run-20261210-01'
  AND snapshot_id = 'orders-20261210-1200'
GROUP BY rule_id, rule_version
ORDER BY rule_id, rule_version;
```

Tỷ lệ `failure_pct_evaluated` có mẫu số là **`PASS + FAIL`**, không gồm `SKIPPED`, `INDETERMINATE` và `ERROR`. Đây là tỷ lệ trên **những đối tượng đánh giá được**, không được gọi là “tỷ lệ dòng sai trên tất cả đơn” nếu một phần lớn số đơn không thuộc phạm vi hoặc thiếu tiền đề.

Nếu muốn đo **evaluation coverage** trên tập thực sự **đủ điều kiện áp dụng** của quy tắc, cần theo dõi riêng `eligible_count`. Không thể mặc nhiên dùng `target_rows` vì trong đó có đơn `PICKUP` được `SKIPPED` hợp lệ. Ngoài ra, các nhóm `UNKNOWN_APPLICABILITY` phải được công bố và điều tra.

### 9.3. Đếm bản ghi lỗi duy nhất qua nhiều rule

```sql
SELECT
    COUNT(*) AS failed_rule_results,
    COUNT(DISTINCT order_row_id) AS distinct_failed_order_rows
FROM dq_consistency_results
WHERE run_id = 'dq-run-20261210-01'
  AND snapshot_id = 'orders-20261210-1200'
  AND outcome = 'FAIL';
```

Một đơn có ba rule `FAIL` sinh **3 kết quả lỗi** nhưng vẫn chỉ là **1 dòng đơn duy nhất bị ảnh hưởng**. Nếu `order_row_id` chỉ duy nhất bên trong từng `source_system`, phải đưa nguồn vào khóa đếm, hoặc sử dụng khóa kỹ thuật thật sự duy nhất. Khi so giữa các lần chạy, phải cố định snapshot để không đếm lại cùng đơn trên nhiều thời điểm.

## 10. PostgreSQL: ràng buộc ngay trong bảng khác gì kiểm soát chất lượng?

Một số invariant có thể được biểu diễn bằng **`CHECK` constraint** hoặc điều kiện ghi dữ liệu:

```sql
-- Ví dụ ràng buộc hẹp trên bảng minh họa, KHÔNG chạy tự động.
ALTER TABLE orders_current
ADD CONSTRAINT chk_discount_range_example
CHECK (
    discount_vnd IS NULL
    OR item_subtotal_vnd IS NULL
    OR (
        item_subtotal_vnd >= 0
        AND discount_vnd >= 0
        AND discount_vnd <= item_subtotal_vnd
    )
);
```

Ví dụ `CHECK` trên **cho phép NULL có chủ đích**, tức **không kiểm tra đầy đủ**; nó chỉ ngăn cặp số có mặt nhưng sai quan hệ. Một `CHECK (discount_vnd <= item_subtotal_vnd)` trong SQL thông thường **không từ chối hàng có biểu thức `UNKNOWN`** do `NULL`. Nếu nghiệp vụ yêu cầu cả hai trường luôn có, còn cần `NOT NULL` hoặc kiểm tra đầy đủ có điều kiện.

Nên phân biệt:

- **Constraint tại điểm ghi:** ngăn bản ghi trái bất biến đi vào bảng nếu có thể, hữu ích cho điều kiện đơn giản và ổn định.
- **Kiểm tra DQ trên dữ liệu đã có:** phát hiện lỗi nguồn, các phiên bản lịch sử, hệ thống kế thừa, bản ghi đến muộn và các quy tắc nghiệp vụ phức tạp.
- **Quy tắc tại workflow:** có thể điều chỉnh theo trạng thái/phiên bản nghiệp vụ, chặn bước nguy hiểm thay vì chỉ từ chối mọi bản ghi.

Không thể dùng một `CHECK` nội bảng để chứng minh hai hệ thống cùng đúng hoặc đã khớp số tiền thực tế. Các phép đối chiếu đó cần nguồn chuẩn/bối cảnh riêng.

## 11. Java 17+: rule engine đơn giản cho một đơn hàng

Ví dụ Java dưới đây thực thi hai invariant: **thứ tự vận chuyển** và **tổng tiền VND**. Kết quả trả một outcome và mã lý do thay vì một boolean. Mã phù hợp cho bài tập hoặc xử lý một bản ghi; sản phẩm cần bổ sung cấu hình rule/version, chính sách nguồn, khả năng ghi kết quả có audit và bảo vệ dữ liệu.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public class RowConsistencyChecks {
    enum Outcome { PASS, FAIL, SKIPPED, INDETERMINATE }

    record Order(
        String orderId,
        String status,
        String fulfillmentMethod,
        Instant shippedAt,
        Instant deliveredAt,
        String currency,
        BigDecimal subtotal,
        BigDecimal discount,
        BigDecimal shippingFee,
        BigDecimal tax,
        BigDecimal payableTotal
    ) {}

    record Result(
        String ruleId,
        String ruleVersion,
        Outcome outcome,
        String reasonCode,
        String evidenceSummary
    ) {}

    static Result chronology(Order order) {
        String rule = "DQ.ORDER.DELIVERY_CHRONOLOGY";
        if (order.status() == null || order.fulfillmentMethod() == null) {
            return new Result(
                rule, "1.0.0", Outcome.INDETERMINATE,
                "MISSING_APPLICABILITY_CONTEXT", "status/method missing"
            );
        }
        if (!List.of(
                "CREATED", "PAID", "READY_TO_SHIP",
                "SHIPPED", "DELIVERED", "CANCELLED"
            ).contains(order.status())
                || !List.of("SHIP", "PICKUP")
                    .contains(order.fulfillmentMethod())) {
            return new Result(
                rule, "1.0.0", Outcome.INDETERMINATE,
                "UNMAPPED_BUSINESS_STATE", "state/method needs mapping"
            );
        }
        if (!"DELIVERED".equals(order.status())
                || !"SHIP".equals(order.fulfillmentMethod())) {
            return new Result(
                rule, "1.0.0", Outcome.SKIPPED,
                "RULE_NOT_APPLICABLE", "not a shipped delivery completion"
            );
        }
        if (order.shippedAt() == null || order.deliveredAt() == null) {
            return new Result(
                rule, "1.0.0", Outcome.INDETERMINATE,
                "MISSING_CHRONOLOGY_TIMESTAMP", "required timestamp missing"
            );
        }
        boolean ordered =
            !order.deliveredAt().isBefore(order.shippedAt());
        return new Result(
            rule, "1.0.0", ordered ? Outcome.PASS : Outcome.FAIL,
            ordered ? "CONDITION_SATISFIED" : "DELIVERY_BEFORE_SHIPPING",
            "shipped=" + order.shippedAt()
                + "; delivered=" + order.deliveredAt()
        );
    }

    static Result payableSum(Order order) {
        String rule = "DQ.ORDER.PAYABLE_COMPONENT_SUM";
        if (order.currency() == null) {
            return new Result(
                rule, "1.0.0", Outcome.INDETERMINATE,
                "MISSING_CURRENCY", "currency missing"
            );
        }
        if (!"VND".equals(order.currency())) {
            return new Result(
                rule, "1.0.0", Outcome.SKIPPED,
                "NON_VND_FORMULA", "different currency policy required"
            );
        }
        if (order.subtotal() == null
                || order.discount() == null
                || order.shippingFee() == null
                || order.tax() == null
                || order.payableTotal() == null) {
            return new Result(
                rule, "1.0.0", Outcome.INDETERMINATE,
                "MISSING_MONETARY_COMPONENT", "amount component missing"
            );
        }
        BigDecimal expected = order.subtotal()
            .subtract(order.discount())
            .add(order.shippingFee())
            .add(order.tax());
        BigDecimal difference = order.payableTotal().subtract(expected);
        boolean matches = difference.compareTo(BigDecimal.ZERO) == 0;
        return new Result(
            rule, "1.0.0", matches ? Outcome.PASS : Outcome.FAIL,
            matches ? "CONDITION_SATISFIED" : "PAYABLE_TOTAL_MISMATCH",
            "expected=" + expected
                + "; observed=" + order.payableTotal()
                + "; difference=" + difference
        );
    }

    static List<Result> evaluate(Order order) {
        Objects.requireNonNull(order);
        return List.of(chronology(order), payableSum(order));
    }

    public static void main(String[] args) {
        Order order = new Order(
            "O-203", "DELIVERED", "SHIP",
            Instant.parse("2026-12-09T08:00:00Z"),
            Instant.parse("2026-12-09T06:00:00Z"),
            "VND",
            new BigDecimal("300000"),
            new BigDecimal("20000"),
            new BigDecimal("15000"),
            BigDecimal.ZERO,
            new BigDecimal("300000")
        );
        for (Result r : evaluate(order)) {
            System.out.println(r.ruleId() + " -> " + r.outcome()
                + " (" + r.reasonCode() + ") " + r.evidenceSummary());
        }
        // DELIVERY_CHRONOLOGY -> FAIL (DELIVERY_BEFORE_SHIPPING)
        // PAYABLE_COMPONENT_SUM -> FAIL (PAYABLE_TOTAL_MISMATCH)
    }
}
```

**Giải thích các lựa chọn:**

- `Instant` giúp so thời điểm tuyệt đối; không cần tự cộng trừ múi giờ. Với chuỗi giờ địa phương chưa có offset, phải xác thực zone/DST trước khi tạo `Instant`.
- `BigDecimal` tránh sai số dấu phẩy động khi cộng số tiền. `compareTo` kiểm tra **giá trị số**, còn kiểm tra thang/định dạng tiền thuộc rule riêng. Ví dụ yêu cầu VND nguyên, nên có thêm kiểm soát scale và không chấp nhận số ảo làm tiền thật.
- `List.of` cho kết quả bất biến và `Result` không chứa địa chỉ giao hàng. Nếu cần lưu evidence có dữ liệu nhạy cảm, hãy chuyển sang kho có phân quyền và dùng reference ID.
- Khi timestamp thiếu, chronology trả `INDETERMINATE`, không suy ra `PASS`. Nếu hợp đồng còn yêu cầu `DELIVERED` bắt buộc có cả hai timestamp, chạy **rule completeness có điều kiện** để gắn lỗi thiếu trường tương ứng.
- Việc số tiền cộng khớp không có nghĩa `discount_vnd` hợp lệ; vẫn cần rule riêng về khoảng chiết khấu và accuracy so với nguồn có thẩm quyền.

### 11.1. Duy trì tương đương giữa SQL và Java

Nếu PostgreSQL dùng `NUMERIC(18,0)` nhưng Java nhận số tiền có phần thập phân, hai engine có thể đưa ra kết quả khác nhau do cách làm tròn và scale. Nếu SQL coi `BTRIM` là rỗng nhưng Java dùng `String.isBlank()`, tập ký tự khoảng trắng Unicode mà hai engine nhận diện cũng có thể khác. Một chiến lược an toàn:

1. Định nghĩa **schema, đơn vị, timezone, trạng thái hợp lệ và cách xử lý null** tập trung.
2. Gắn `rule_version` cho cả hai cách thực thi và version của phép chuẩn hóa.
3. Kiểm tra các bộ dữ liệu biên: null, số âm, trùng trạng thái, mốc đúng bằng nhau, timestamp có offset khác nhau, số tiền rất lớn và rounding.
4. Lưu **kết quả chạy kép** có cùng snapshot để phát hiện chênh giữa engine, nhưng không tùy tiện tin một engine khi hai bên bất đồng.

## 12. Từ kiểm tra nội bản ghi đến xử lý và giám sát pipeline

```mermaid
flowchart TD
    A["Snapshot / batch đầu vào"] --> B["Data profiling: phân bố tổ hợp trường"]
    B --> C["Kiểm tra domain và điều kiện áp dụng"]
    C --> D["Chạy các invariant nội bản ghi"]
    D --> E["Ghi rule_id + scope + outcome + evidence"]
    E --> F["Metrics theo rule / nguồn / partition"]
    E --> G{"Mức ảnh hưởng và tính chắc chắn?"}
    G -->|"FAIL nghiêm trọng"| H["Quarantine / giữ bước nguy hiểm"]
    G -->|"INDETERMINATE"| I["Bổ sung ngữ cảnh / nguồn xác minh"]
    G -->|"FAIL mức thấp"| J["Gắn cờ / khắc phục theo SLA"]
    H --> K["Điều tra và sửa nguồn phù hợp"]
    I --> K
    J --> K
    K --> L["Re-evaluate trên snapshot mới"]
    L --> E
```

### 12.1. Quarantine đúng mức, không xóa bằng chứng

Một đơn `DELIVERED` có `delivered_at < shipped_at` không nên được tự động sửa bằng cách đổi hai timestamp chỗ cho nhau. Nguyên nhân có thể là sai múi giờ, ingest event đảo thứ tự, nhập nhầm thời điểm hoặc quy trình giao hàng đặc biệt. Hệ thống có thể:

- Tạm chặn **báo cáo SLA giao hàng** của bản ghi có lỗi thời gian nếu báo cáo không chấp nhận độ bất định.
- Giữ bản gốc và chuyển **bằng chứng timestamp** cho owner vận chuyển xác minh.
- Khi nguồn xác minh trả mốc được phê duyệt, tạo phiên bản/correction với audit và tính lại chỉ số bị ảnh hưởng.
- Với dữ liệu không trọng yếu, cho đi tiếp **có cờ** thay vì xóa; quyết định này phụ thuộc rủi ro và người sử dụng dữ liệu.

Không đánh đồng **xử lý lỗi** với **làm biến mất dòng lỗi khỏi tập đo**. Nếu tất cả dòng có lỗi bị cách ly và dashboard chỉ đo dòng còn lại, tỷ lệ FAIL có thể về 0% trong khi dữ liệu đầu vào vẫn có nhiều mâu thuẫn. Cần hai chỉ số tách biệt: **quality của toàn bộ đầu vào** và **tỷ lệ dữ liệu đủ điều kiện downstream sử dụng**.

### 12.2. Khi dữ liệu thay đổi sau snapshot

Các hệ thống thường có:

- Cập nhật trạng thái trước, timestamp đến sau.
- Sự kiện đến muộn, retry hoặc chạy lại ETL.
- Sửa hồi tố sau khi nghiệp vụ xác nhận.
- Thay version công thức giá, thuế hoặc state machine.

Để không gây cảnh báo giả, đo với **`as_of`, `snapshot_id`, thời gian grace và trạng thái hoàn tất** rõ ràng. Khi chốt kỳ, lưu bản số liệu `FINALIZED` theo chính sách; nếu quá khứ thay đổi, phát hành `REVISED` với nguyên nhân, version dữ liệu/quy tắc và tác động downstream. Không thay kết quả cũ vô dấu vết.

### 12.3. Chỉ số giám sát cần theo dõi

| Chỉ số | Định nghĩa | Lưu ý |
| --- | --- | --- |
| `evaluated_rows` | Số kết quả `PASS + FAIL` theo rule và snapshot | Không gồm `SKIPPED`/`INDETERMINATE` |
| `failure_rate_evaluated` | `FAIL / (PASS + FAIL)` | Chỉ đo tập có kết luận |
| `indeterminate_count` | Số thiếu tiền đề hoặc chưa rõ rule áp dụng | Phải được điều tra, không coi là PASS |
| `distinct_failed_rows` | Số dòng riêng biệt có ít nhất một rule FAIL | Tránh cộng lặp nhiều rule |
| `max_abs_amount_difference` | Chênh lệch tiền tuyệt đối lớn nhất theo rule cộng tiền | Đúng đơn vị VND, không dùng chung các tiền tệ |
| `chronology_failure_count` | Số đơn có timestamp đảo thứ tự theo hợp đồng | Chia theo nguồn, ứng dụng, kỳ |
| `unmapped_state_count` | Số tổ hợp trạng thái/phương thức chưa có định nghĩa | Có thể là lỗi domain hoặc version nghiệp vụ mới |
| `quarantine_backlog` | Số dòng chưa được xác minh và xử lý | Kèm tuổi tồn và tác động |
| `revision_count` | Số lần phải sửa kết quả đã chốt | Dấu hiệu thiếu kiểm soát late data/rule change |

Một cảnh báo nên kèm **rule, version, nguồn, cửa sổ, snapshot, số dòng, mẫu số, mức lệch, mức ảnh hưởng và owner**. Ví dụ: “Nguồn checkout, snapshot 12:00, rule PAYABLE_COMPONENT_SUM: 36/5.200 đơn đánh giá được không khớp tổng; chênh tuyệt đối cao nhất 250.000 VND; cần xác minh phí và công thức trước xuất báo cáo kế toán”. Đây là **tình huống minh họa**, không phải ngưỡng chung.

## 13. Lỗi thiết kế dễ mắc

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra từng trường `NOT NULL` / regex | Không phát hiện mâu thuẫn giữa trường | Thiết kế invariant theo ngữ cảnh |
| Áp một quy tắc cho mọi trạng thái | Báo sai đơn nháp, pickup hoặc workflow đặc biệt | Có điều kiện áp dụng và state machine/version |
| Dùng `WHERE NOT(expression)` với `NULL` | Dòng chưa đủ dữ kiện bị bỏ qua như thể đạt | `CASE` phân loại `INDETERMINATE`, rule đầy đủ riêng |
| Coi `SKIPPED` là `PASS` | Tỷ lệ đạt giả cao | Công bố riêng trạng thái không áp dụng |
| Tính tổng tiền bằng `double` | Sai lệch dấu phẩy động, đối soát khó | `NUMERIC` / `BigDecimal` và chính sách rounding |
| Không xác định gross/net, thuế và khuyến mại | Công thức sai báo lỗi giả | Measurement contract và version |
| So chuỗi timestamp với nhau | Hai offset khác nhau mô tả cùng instant | Chuẩn hóa/so `TIMESTAMPTZ` hoặc `Instant` |
| Yêu cầu `paid_at <= shipped_at` cho mọi workflow | Báo sai COD hoặc thanh toán sau giao hợp lệ | Ràng buộc theo loại thanh toán/quy trình |
| Mặc định trạng thái `CANCELLED` không bao giờ được giao | Báo sai ở nghiệp vụ cho hủy/hồi hoàn sau giao | Xác minh chuyển trạng thái hợp lệ |
| Dùng trạng thái mới với timestamp chưa kịp đồng bộ | Phát hiện mâu thuẫn tạm thành lỗi vĩnh viễn | Snapshot/grace/watermark và đánh giá lại |
| Tổng `FAIL` của mọi rule thành số đơn sai | Đếm trùng khi một đơn vi phạm nhiều rule | `COUNT(DISTINCT order_row_id)` đúng grain |
| Tự sửa số tiền/timestamp để thỏa invariant | Giữ sự nhất quán nhưng làm sai sự thật | Xác minh bằng chứng, correction có audit |
| Dùng kết quả so công thức làm bằng chứng tiền thực thu | Bỏ qua sai hệ thống nguồn | Đối chiếu accuracy với ledger có thẩm quyền |
| Không lưu `rule_version` và snapshot | Không giải thích được xu hướng khi rule thay đổi | Version + lineage + lịch sử kết quả |

## 14. Bài tập thực hành

Một pipeline có snapshot `orders_current` với các bản ghi sau. Quy tắc giả định: đơn `SHIP` có `status=DELIVERED` phải có `shipped_at`/`delivered_at` và `delivered_at >= shipped_at`; tiền VND phải thỏa `total = subtotal - discount + shipping + tax`; `discount` thuộc `[0, subtotal]`.

| Đơn | Status | Fulfillment | Shipped at | Delivered at | Subtotal | Discount | Shipping | Tax | Payable |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| O-1 | `DELIVERED` | `SHIP` | 09/12 10:00 | 09/12 13:00 | 100000 | 10000 | 10000 | 0 | 100000 |
| O-2 | `DELIVERED` | `SHIP` | 09/12 15:00 | 09/12 13:00 | 200000 | 20000 | 15000 | 0 | 200000 |
| O-3 | `PAID` | `SHIP` | `NULL` | `NULL` | 50000 | 0 | 5000 | 0 | 55000 |
| O-4 | `DELIVERED` | `SHIP` | `NULL` | 09/12 17:00 | 120000 | 10000 | 10000 | 0 | 120000 |
| O-5 | `DELIVERED` | `PICKUP` | `NULL` | `NULL` | 100000 | 0 | 0 | 0 | 100000 |
| O-6 | `SHIPPED` | `SHIP` | 09/12 09:00 | `NULL` | 100000 | 120000 | 10000 | 0 | -10000 |

*Để dễ đọc, mốc giờ dùng cùng một timezone giả định và đã được parse thành instant. Trong bài toán thật cần ghi đầy đủ ngày, zone/cutoff, tiền tệ VND và snapshot.*

**Yêu cầu:**

1. Với rule `DELIVERY_CHRONOLOGY`, phân loại từng đơn `PASS`, `FAIL`, `SKIPPED` hay `INDETERMINATE`. Nêu rõ mẫu số cho tỷ lệ FAIL trên tập đánh giá được.
2. Với rule `PAYABLE_COMPONENT_SUM`, tính tổng kỳ vọng từng đơn. Đơn nào không khớp? Đâu là điểm chưa thể kết luận thuộc tính nào sai?
3. Với rule `DISCOUNT_WITHIN_SUBTOTAL`, đơn nào vi phạm? Phân biệt việc công thức tổng khớp với việc discount nằm trong miền được phép.
4. Bổ sung một rule `READY_SHIP_ADDRESS_REQUIRED` cho đơn `SHIP`, `READY_TO_SHIP`; trình bày vì sao `SHIPPED` hoặc `DELIVERED` có thể cần quy tắc đầy đủ khác nhưng không áp cho `PICKUP`.
5. Nếu `O-4` nhận `shipped_at` sau cutoff do đồng bộ muộn, bạn có nên viết đè kết quả `INDETERMINATE` của snapshot cũ thành `PASS` không? Nêu cách lưu phiên bản đánh giá mới.
6. Nếu cả `O-2` và `O-6` cùng có hai rule `FAIL`, vì sao không được cộng tổng lỗi của các rule thành số đơn lỗi?
7. Chọn một rule mà không thể kết luận **accuracy** chỉ từ việc hai trường nhất quán; đề xuất nguồn đối chiếu độc lập phù hợp.
8. Viết một truy vấn PostgreSQL dùng `CASE` để đánh dấu `UNKNOWN` cho chronology khi `shipped_at IS NULL`; so với hành vi `WHERE NOT(delivered_at >= shipped_at)`.

### Đáp án định hướng

- **Chronology:** `O-1 PASS`; `O-2 FAIL` (giao trước khi vận chuyển); `O-3 SKIPPED` (chưa giao); `O-4 INDETERMINATE` (thiếu `shipped_at`); `O-5 SKIPPED` (pickup không theo rule SHIP); `O-6 SKIPPED` (chưa giao). Tập đánh giá được có 2 đơn, tỷ lệ FAIL = **1/2 = 50%**; cần công bố thêm 1 trường hợp không xác định và 3 trường hợp không áp dụng.
- **Tổng tiền:** `O-1` kỳ vọng 100000, khớp; `O-2` kỳ vọng **195000** nhưng ghi 200000, FAIL; `O-3` kỳ vọng 55000, khớp; `O-4` kỳ vọng 120000, khớp; `O-5` kỳ vọng 100000, khớp; `O-6` kỳ vọng **-10000**, khớp về phép cộng. **O-6 vẫn có discount vượt subtotal**; giá trị tổng âm còn có thể vi phạm rule validity khác. Bài này cho thấy **cộng đúng không chứng minh logic các thành phần hợp lệ**.
- Nếu `O-4` có bằng chứng mới, ghi snapshot hoặc run mới và đánh giá lại. Kết quả `INDETERMINATE` ở snapshot cũ vẫn có giá trị lịch sử.
- Nguồn ledger/chứng từ đối soát có thể kiểm tra **accuracy của số tiền thực thu**, nhưng phải so đúng ngữ nghĩa và thời điểm, không lấy tổng đơn làm tiền đã thanh toán nếu chưa có hợp đồng như vậy.

## Checklist khi thiết kế invariant nội bản ghi

- [ ] Xác định grain, loại bản ghi, phiên bản schema và snapshot.
- [ ] Viết khẳng định liên trường thành điều kiện áp dụng + invariant có thể kiểm tra.
- [ ] Xác nhận quy trình nghiệp vụ thực tế, state machine và ngoại lệ hợp lệ.
- [ ] Tách rule về completeness, validity, consistency, accuracy và timeliness dù chúng liên quan.
- [ ] Phân loại rõ `PASS`, `FAIL`, `SKIPPED`, `INDETERMINATE` và `ERROR`.
- [ ] Không dùng kết quả boolean chứa `NULL` để suy ra bản ghi đạt.
- [ ] Định nghĩa đúng công thức tiền, đơn vị, làm tròn, tax, discount, các khoản điều chỉnh.
- [ ] So sánh timestamp trên instant, có kiểm tra timezone và quyền áp dụng rule.
- [ ] Có dữ liệu test cho nhánh trạng thái, null, giới hạn, số âm, rollback và bản ghi đến muộn.
- [ ] Trả kết quả theo `rule_id`/`rule_version`, khóa bản ghi, reason code, evidence và cutoff.
- [ ] Đếm tách biệt số kết quả lỗi và số bản ghi lỗi duy nhất.
- [ ] Công bố mẫu số, coverage, snapshot, nguồn và mức hoàn tất khi so xu hướng.
- [ ] Quarantine đúng bước nghiệp vụ, giữ dữ liệu gốc và lịch sử kết quả lỗi.
- [ ] Đánh giá lại có version khi dữ liệu/quy tắc đổi, không tự chỉnh dữ liệu cho “khớp”.

## Ghi nhớ

**Nhất quán giữa các trường trong cùng một bản ghi** là việc các trường **có thể đồng thời đúng** theo **cùng một hợp đồng nghiệp vụ, grain và mốc dữ liệu**. Nó gồm quan hệ trạng thái–thuộc tính, thứ tự thời gian, tổng số học, miền giá trị phụ thuộc và các tổ hợp được phép. Một phép kiểm tra tốt phải có **điều kiện áp dụng**, xử lý **`NULL`/trạng thái chưa đủ căn cứ** minh bạch, và lưu **rule ID, version, phạm vi lỗi, bằng chứng và snapshot**. Trong **DATA_QUALITY**, SQL và Java giúp tự động hóa các bất biến, còn sự đáng tin của kết quả đến từ việc không nhầm **nhất quán nội bộ** với **sự thật bên ngoài**, không đếm lặp bản ghi lỗi và không che sự cố bằng cách xóa hoặc tự sửa giá trị thiếu căn cứ.
