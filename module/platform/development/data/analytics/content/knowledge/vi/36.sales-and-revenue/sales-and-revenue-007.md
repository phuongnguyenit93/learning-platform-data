# Xử lý hủy một phần, đổi hàng và nhiều lần hoàn cho cùng giao dịch

> **Chương:** Bán hàng và doanh thu  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt đặt hàng, hủy trước khi bàn giao, trả hàng sau khi bàn giao, đổi hàng và thanh toán; xử lý nhiều refund thuộc cùng payment mà không làm trùng hoặc bỏ sót dòng tiền; thiết kế mô hình event/ledger có khóa, trạng thái, số lượng và chính sách chiết khấu; đối soát net sales, doanh thu ghi nhận, các khoản refund, store credit và net cash; dùng SQL/Python/R để tái lập kết quả, phát hiện lỗi và lập khuyến nghị có căn cứ.

## 1. Tại sao một đơn hàng có thể có nhiều số “doanh thu đúng”?

Giả sử một người mua ba loại sản phẩm trong cùng đơn: hai áo, một đôi giày và một chiếc mũ. Sau khi thanh toán, người đó:

1. **Hủy một áo** trước khi đơn vị bán bàn giao hàng.
2. Nhận các sản phẩm còn lại.
3. **Trả lại mũ** sau khi nhận, nhưng được hoàn tiền thành **hai khoản riêng**.
4. **Đổi đôi giày** đã mua thành một đôi giày mới đắt hơn; tiền của giày cũ được chuyển thành **tín dụng đổi hàng**, khách trả thêm phần chênh.

Nếu analyst lấy `orders.total_amount` của đơn gốc rồi trừ `refunds.amount`, kết quả có thể không bằng net sales. Nếu analyst thấy **hai refund cùng `payment_id`** rồi chỉ giữ một dòng, chi phí hoàn tiền sẽ bị thiếu. Nếu analyst lại trừ **store credit của đổi hàng như refund tiền mặt**, dòng tiền sẽ bị giảm giả.

Một bài phân tích tốt phải trả lời **ít nhất ba câu hỏi tách biệt**:

| Câu hỏi | Thước đo | Bản chất |
|:--|:--|:--|
| **Khách giữ những sản phẩm nào và giá trị thuần là bao nhiêu?** | **Net merchandise sales/value** theo các line đã được giữ sau hủy/trả/đổi. | Giá trị hàng hóa, sau phân bổ discount và điều chỉnh. |
| **Đã được phép ghi nhận doanh thu kỳ nào?** | **Recognized revenue** theo chính sách chuyển giao quyền kiểm soát, ghi nhận hàng trả lại và dịch vụ giao hàng. | Có thể khác ngày đặt đơn và ngày tiền về. |
| **Đã thu và hoàn qua cổng thanh toán bao nhiêu?** | **Net captured cash = successful captures − successful cash refunds**. | Không cộng store credit nội bộ như tiền đã thu từ ngân hàng. |

Trong ví dụ hoàn chỉnh dưới đây, ba phép đối soát có thể dẫn về một số cuối **1.380.000 VND** khi cộng giá trị hàng và phí vận chuyển khách trả theo đúng giả định. **Nhưng sự bằng nhau ở trạng thái cuối không có nghĩa các chỉ số hoặc mốc thời gian là đồng nhất.**

### 1.1. Phạm vi và giả định của bài

- Một cửa hàng bán lẻ trực tuyến; **một đơn giả định `O-1001`**. Tên sản phẩm và dữ liệu đều hư cấu.
- Giá hàng, giảm giá và phí giao hàng được trình bày **chưa gồm các sắc thuế phải xử lý riêng**. Bài không suy diễn chính sách VAT hay chuẩn mực kế toán bắt buộc cho một doanh nghiệp cụ thể.
- Chiết khấu tại thời điểm mua được **phân bổ đến từng đơn vị sản phẩm**; hoàn/trả/đổi sử dụng **giá đã thanh toán sau phân bổ giảm giá**, không hoàn theo giá niêm yết.
- Phí giao hàng khách trả **30.000 VND**, được giữ nguyên, không hoàn trong ví dụ; doanh thu phí giao hàng được ghi nhận khi nghĩa vụ vận chuyển tương ứng hoàn tất.
- Hủy áo diễn ra **trước khi bàn giao**, do đó **không từng ghi nhận doanh thu hàng hóa** cho áo bị hủy.
- Giày và mũ đã bàn giao, sau đó được nhận trả; theo chính sách minh họa, reversal doanh thu diễn ra khi hàng được chấp nhận trả và quyền kiểm soát quay lại.
- Đổi giày có giá mới cao hơn: **giày cũ trả lại sinh store credit**, store credit dùng ngay cho giày mới, chỉ phần chênh được thu thêm qua cổng thanh toán. Không có cash refund cho giày cũ.
- Các giao dịch hoàn tiền chỉ tác động dòng tiền khi có **trạng thái `SUCCEEDED` đã đối soát**; `FAILED`, `PENDING` và callback lặp không được tự coi là tiền hoàn thêm.
- Tất cả số cuối được đọc tại **snapshot 25/10/2026 12:00 UTC**, sau khi các sự kiện giả định đã hoàn tất. Mốc ngày, chính sách ghi nhận và số tiền chỉ dùng để học.

## 2. Khóa đơn vị dữ liệu: order, line, quantity, claim, payment và refund

### 2.1. Những khóa không được dùng thay nhau

| Đơn vị | Khóa ví dụ | Một dòng biểu thị | Quan hệ quan trọng |
|:--|:--|:--|:--|
| **Order** | `order_id=O-1001` | Một ý định mua/đơn | Một order có nhiều order line. |
| **Original order line** | `line_id=L-A` | Một SKU với số lượng và giá tại checkout | Một line có thể hủy/trả **một phần số lượng**. |
| **Unit / quantity** | `unit_key` hoặc `line_id + unit index` | Đơn vị vật lý/entitlement | Ngăn hủy và return quá số đã bán. |
| **Adjustment claim** | `claim_id=CXL-A-1` | Một quyền/đề nghị hủy hoặc trả một phần được duyệt | Có thể được chi trả bằng **nhiều refunds**. |
| **Payment capture** | `payment_id=P-1` | Một lần thu tiền thành công qua gateway | Một payment có thể liên quan nhiều refund ID. |
| **Refund attempt** | `refund_id=RF-02` | Một lệnh hoàn tiền cụ thể, có trạng thái | Có thể nhiều refund dưới **một payment** và **một claim**. |
| **Gateway callback** | `webhook_event_id` | Một thông báo trạng thái từ provider | Một refund có thể gửi **nhiều callback**. |
| **Store credit** | `credit_id=SC-1` | Quyền dùng giá trị trả hàng cho mua khác | **Không phải** bank refund; phải theo dõi liability và usage. |
| **Exchange link** | `exchange_id=EX-B-D` | Liên kết return line cũ và sale line mới | Hai mặt hàng, hai tác động merchandise. |

**Cấp độ bản ghi (grain)** là yếu tố quyết định tính đúng. Một bảng refund có **mỗi refund một dòng** không thể gộp thành **mỗi payment một dòng** bằng cách lấy `MIN(refund_id)` hoặc `FIRST(refund_amount)`, vì làm vậy loại mất những lần hoàn tiền hợp lệ về sau.

### 2.2. Hướng của các phép tính

- Từ **gross list value** tới **booked net goods**: trừ discount ở cấp line.
- Từ **booked net goods** tới **final kept merchandise**: hủy đơn vị chưa giao, trả hàng đã giao, thêm line mới của exchange.
- Từ **payment captures** tới **net cash**: trừ **cash refunds thành công thực sự**, cộng capture trả thêm, không trừ store credit như tiền mặt.
- Từ **fulfillment/transfer-of-control events** tới **recognized revenue**: ghi tăng khi nghĩa vụ được hoàn thành, ghi giảm khi có return/reversal hợp lệ.

Ba luồng có thể khớp ở cuối vòng đời, nhưng **không chạy cùng thời gian**, và mỗi luồng có các trường trạng thái riêng.

## 3. Bộ dữ liệu xuyên suốt: đơn `O-1001`

**Thời điểm checkout:** 03/10/2026 09:00 UTC. Một khách mua sản phẩm A, B và C:

| Line gốc | SKU | Số lượng | Giá niêm yết/đơn vị | Discount phân bổ/đơn vị | Giá thuần/đơn vị | Giá trị thuần line tại checkout |
|:--|:--|--:|--:|--:|--:|--:|
| **L-A** | Áo A | **2** | **500.000** | **50.000** | **450.000** | **900.000 VND** |
| **L-B** | Giày B | **1** | **800.000** | **80.000** | **720.000** | **720.000 VND** |
| **L-C** | Mũ C | **1** | **200.000** | **20.000** | **180.000** | **180.000 VND** |
| **Tổng hàng** | | **4 đơn vị** | | | | **1.800.000 VND** |

Kiểm nhanh:

```text
Gross merchandise list value:
  2 × 500.000 + 800.000 + 200.000
  = 2.000.000 VND.

Discount đã phân bổ:
  2 × 50.000 + 80.000 + 20.000
  = 200.000 VND.

Net goods at checkout:
  2.000.000 − 200.000 = 1.800.000 VND.

Phí giao hàng khách trả và không hoàn:
  +30.000 VND.

Payment capture P-1:
  1.800.000 + 30.000 = 1.830.000 VND.
```

Một line mới **L-D** chỉ sinh ra **sau yêu cầu đổi hàng**:

| Line mới | SKU | Qty | Giá thuần/đơn vị | Giá trị |
|:--|:--|--:|--:|--:|
| **L-D** | Giày D | **1** | **900.000 VND** | **900.000 VND** |

Giày B sẽ được chấp nhận trả với **giá đã bán 720.000 VND** làm store credit; để lấy giày D giá **900.000 VND**, khách cần trả thêm:

\[
900.000-720.000=\boxed{180.000\ \mathrm{VND}}.
\]

**Không hoàn theo giá niêm yết 800.000 VND của giày B**: khách đã nhận chiết khấu 80.000 VND trong giá thuần. Nếu chương trình ưu đãi có điều kiện theo giá trị giỏ hàng và có quy tắc tái tính voucher khi hoàn, đó là **một chính sách khác**; phải được mô hình hóa riêng trước khi xử lý, không tự suy.

## 4. Chuỗi sự kiện: một order nhưng nhiều dòng điều chỉnh

### 4.1. Event log kinh doanh giả định

| Thời điểm UTC | Event ID | Đối tượng | Diễn biến và tác động |
|:--|:--|:--|:--|
| **03/10 09:00** | `EV-01` | O-1001 | Đặt 2 A, 1 B, 1 C. Booked net goods **1.800.000** + shipping **30.000**. |
| **03/10 09:05** | `EV-02` | P-1 | Capture thành công **1.830.000 VND**. |
| **04/10 10:00** | `EV-03` | `CXL-A-1` | Hủy **1/2 áo A** trước bàn giao; entitlement trả tiền **450.000 VND**. |
| **05/10 10:00** | `EV-04` | `RF-01` | Hoàn **200.000 VND** vào P-1, trạng thái SUCCEEDED. |
| **06/10 12:00** | `EV-05` | L-A còn 1, L-B, L-C | Bàn giao **1 A + 1 B + 1 C** và hoàn tất dịch vụ ship. |
| **08/10 09:00** | `EV-06` | `RF-02` | Hoàn **250.000 VND** vào P-1, trạng thái SUCCEEDED; hoàn đủ claim hủy A. |
| **10/10 10:00** | `EV-07` | `RET-C-1` | Nhận lại mũ C đã bàn giao; entitlement cash refund **180.000 VND**. |
| **11/10 09:00** | `EV-08` | `RF-03` | Refund attempt **100.000 VND** cho C nhưng **FAILED**, chưa chuyển tiền. |
| **11/10 10:00** | `EV-09` | `RF-04` | Refund attempt mới cho C **100.000 VND**, **SUCCEEDED**. |
| **14/10 10:00** | `EV-10` | `RF-05` | Refund tiếp cho C **80.000 VND**, **SUCCEEDED**; hoàn đủ claim C. |
| **16/10 09:00** | `EV-11` | `EX-B-D` | Khách yêu cầu đổi B sang D; **chưa** tính hai lần doanh thu ngay tại yêu cầu. |
| **18/10 10:00** | `EV-12` | `RET-B-EX` | Nhận trả B, đảo giá trị hàng B **720.000 VND**, phát hành store credit `SC-1` **720.000 VND**. |
| **18/10 10:10** | `EV-13` | L-D và SC-1 | Tạo line D **900.000**; áp dụng **credit 720.000** làm một phương thức thanh toán. |
| **18/10 10:15** | `EV-14` | P-2 | Capture thành công tiền chênh cho D **180.000 VND**. |
| **22/10 12:00** | `EV-15` | L-D | Bàn giao D, hoàn thành sale mới. |
| **25/10 12:00** | `SNAP-01` | Báo cáo | Snapshot sau khi trạng thái nguồn được giả định đã đối soát. |

**Ký hiệu thời gian** trong bảng là ngày/tháng **2026**, UTC. Thời gian ghi nhận doanh thu có thể theo mốc **chuyển giao quyền kiểm soát** được chính sách xác định, không bắt buộc đúng lúc nhà vận chuyển báo “delivered” trong mọi doanh nghiệp. Bài giả định bàn giao thành công đáp ứng điều kiện ghi nhận.

### 4.2. Callback trùng không tạo refund thứ năm

Cổng thanh toán gửi lại callback thành công của **`RF-02` vào 08/10 09:03 UTC**. Đây là **retry notification** cùng `refund_id=RF-02`, `payment_id=P-1`, số tiền `250.000` và trạng thái `SUCCEEDED`, không phải giao dịch refund mới.

Trạng thái raw có **6 thông báo refund** vì RF-02 xuất hiện hai lần:

```text
RF-01 SUCCESS 200.000
RF-02 SUCCESS 250.000
RF-02 SUCCESS 250.000  ← callback trùng, KHÔNG cộng lại.
RF-03 FAILED  100.000  ← không làm tiền đã hoàn tăng.
RF-04 SUCCESS 100.000
RF-05 SUCCESS  80.000

5 refund_id logic, 4 refund_id thành công,
1 refund_id thất bại, 1 callback lặp.

Successful cash refunds = 200.000 + 250.000
                        + 100.000 + 80.000
                        = 630.000 VND.
```

**Không bỏ `RF-02` chỉ vì có cùng `payment_id=P-1` với `RF-01`.** Một payment hợp pháp có thể bị hoàn nhiều đợt. Dedup theo **provider refund ID + merchant scope + phiên bản trạng thái đáng tin** (và audit callback ID), không dedup theo payment ID.

### 4.3. State machine giúp phát hiện bước chuyển trạng thái sai

```mermaid
flowchart TD
    A["ORDER_PLACED / P-1 CAPTURED"] --> B["CXL-A-1 được chấp nhận (qty 1)"]
    B --> C["RF-01 200k + RF-02 250k SUCCEEDED"]
    A --> D["Bàn giao 1 A + 1 B + 1 C"]
    D --> E["RET-C-1: trả 1 C"]
    E --> F["RF-03 FAILED; RF-04 100k và RF-05 80k SUCCESS"]
    D --> G["EX-B-D: trả B (720k)"]
    G --> H["SC-1 tín dụng 720k"]
    H --> I["Bán D 900k, dùng credit 720k và P-2 180k"]
    I --> J["Bàn giao D"]
    C --> K["Đối soát cuối"]
    F --> K
    J --> K
```

Các nhánh thời gian đan xen: việc chấp nhận hủy không nhất thiết đồng thời với refund thành công, và việc yêu cầu đổi không nhất thiết là lúc ghi giảm/tăng doanh thu. **Đừng suy trạng thái tiền từ trạng thái order duy nhất `COMPLETED`.**

## 5. Phân bổ giảm giá và giới hạn số lượng theo line

### 5.1. Giá trị hoàn cho mỗi đơn vị

Nếu discount đã phân bổ và giữ nguyên:

\[
p_l^{net}
=p_l^{list}-d_l^{allocated},
\]

\[
\mathrm{AdjustmentValue}_l
=q_l^{accepted}\times p_l^{net}.
\]

Áp dụng cho **L-A**:

\[
q_{\mathrm{cancel}}=1,\quad p_A^{net}
=500.000-50.000=450.000,
\]

\[
\boxed{\mathrm{CancelValue}_A=450.000\;\mathrm{VND}}.
\]

Áp dụng cho **L-C**:

\[
q_{\mathrm{return}}=1,\quad p_C^{net}
=200.000-20.000=180.000,
\]

\[
\boxed{\mathrm{ReturnValue}_C=180.000\;\mathrm{VND}}.
\]

Áp dụng cho **L-B**:

\[
q_{\mathrm{exchange\_return}}=1,\quad p_B^{net}
=800.000-80.000=720.000,
\]

\[
\boxed{\mathrm{ExchangeCredit}_B=720.000\;\mathrm{VND}}.
\]

Không lấy giá niêm yết, không dùng toàn bộ discount của giỏ hàng để trừ vào mỗi line và không áp voucher theo tỷ lệ mới một cách âm thầm sau khi khách trả hàng.

### 5.2. Giới hạn số lượng: kiểm ở cấp **unit entitlement**

Với từng line gốc:

\[
q_{\mathrm{remaining}}
=q_{\mathrm{ordered}}
-q_{\mathrm{cancelled}}
-q_{\mathrm{returned}},
\]

trong đó `returned` chỉ là số **đã bán/bàn giao hợp lệ rồi trả**, còn `cancelled` là số **chưa bàn giao bị hủy**; một unit không được nằm cả hai loại.

| Line | Ordered qty | Cancelled qty | Returned qty | Kept qty | Kept net value |
|:--|--:|--:|--:|--:|--:|
| **L-A (450k/unit)** | **2** | **1** | **0** | **1** | **450.000** |
| **L-B (720k/unit)** | **1** | **0** | **1** | **0** | **0** |
| **L-C (180k/unit)** | **1** | **0** | **1** | **0** | **0** |
| **L-D (900k/unit), sale mới** | **1** | **0** | **0** | **1** | **900.000** |
| **Giá trị giữ cuối** | | | | | **1.350.000 VND** |

Với mỗi unit, áp các bất biến:

```text
0 ≤ cancelled_qty ≤ ordered_qty.
0 ≤ returned_qty ≤ delivered_qty.
cancelled_qty + returned_qty ≤ ordered_qty.
Nếu có replacement line D, nó có line_id và qty riêng.
Không đếm return B như cancel B lần nữa.
Không tự cộng line D vào original checkout 1.800.000.
```

Trong hệ thống thực, có thể một original line chứa `qty=2` nhưng chỉ một unit có serial/fulfillment ID; khi yêu cầu hoàn/hủy song song, cần giữ khóa **unit allocation** hoặc reservation transactional để chặn hai nhân viên cùng duyệt hoàn cho một unit.

## 6. Hủy một phần trước bàn giao: đừng giả nhận doanh thu rồi trừ vô điều kiện

### 6.1. Hủy và hoàn tiền là hai sự kiện

Hủy `L-A qty=1` được **chấp nhận 04/10** trước khi bàn giao. Claim `CXL-A-1` tạo quyền hoàn **450.000 VND**, nhưng gateway xử lý:

```text
05/10: RF-01 SUCCEEDED = 200.000 VND.
08/10: RF-02 SUCCEEDED = 250.000 VND.
Tổng refund cho CXL-A-1 = 450.000 VND.
Unpaid refund obligation cuối = 0.
```

Tại ngày 06/10, order có thể đã được bàn giao phần còn lại, nhưng vẫn còn **250.000 VND refund chưa hoàn thành**. Vì vậy:

**Cancellation accepted ≠ Refund succeeded.**

Không dùng `order_status="partially_cancelled"` làm bằng chứng gateway đã chuyển đủ tiền.

### 6.2. Booked adjustment và recognized revenue khác thời điểm

Ở lớp **đơn đặt hàng**, analyst có thể báo:

\[
\mathrm{BookedNetGoodsAfterCancel}
=1.800.000-450.000=1.350.000.
\]

Đây là **giá trị đơn đặt sau hủy** trước các return/exchange tiếp theo, chưa phải toàn bộ doanh thu giao hàng đã được phép ghi nhận.

Ở lớp **recognized goods revenue**, áo A bị hủy **trước khi được bàn giao**, nên **chưa bao giờ ghi doanh thu cho unit này**; không cần hạch toán một dòng doanh thu dương 450.000 rồi một dòng doanh thu âm −450.000 chỉ để mô phỏng cancellation. Tuy nhiên hệ thống quản trị booked sales có thể giữ **adjustment −450.000** để giải thích biến động đơn đặt. **Không cộng cả hai lớp booked và recognized vào một ledger duy nhất.**

### 6.3. Phần hủy có thể kéo theo quy tắc khác

Trong dữ liệu thực:

- Hủy trước khi thu tiền có thể là **void authorization** chứ không phải refund capture.
- Hủy sau khi thanh toán và trước fulfill có thể cần cash refund nhưng không có hàng đã ghi nhận revenue.
- Hủy một sản phẩm có thể khiến phí vận chuyển thay đổi hoặc voucher không còn đạt ngưỡng áp dụng.
- Có thể cần giảm tồn kho đã giữ chỗ, phát hành release inventory và điều chỉnh tax base.
- Hệ thống đôi khi hoàn dưới hình thức **store credit** nếu khách đồng ý, thay vì tiền về payment method gốc.

Chính sách phải nêu rõ **ai có quyền quyết định, đơn vị nào được hoàn, quy tắc phí/thuế/giảm giá, cut-off và bằng chứng fulfillment**; không hardcode “mọi hủy đều bằng refund_amount”.

## 7. Trả hàng và nhiều lần hoàn cho một payment

### 7.1. Nhóm refund theo cả `payment_id` và `claim_id`

Hai claim tiền mặt trong ví dụ:

| Claim | Nguồn | Giá trị khách được nhận | Refund thành công | Số tiền thực hoàn |
|:--|:--|--:|:--|--:|
| **CXL-A-1** | Hủy 1 áo A | **450.000** | RF-01 200k + RF-02 250k | **450.000** |
| **RET-C-1** | Trả 1 mũ C | **180.000** | RF-04 100k + RF-05 80k | **180.000** |
| **Tổng cash entitlement** | | **630.000** | **4 refund thành công** | **630.000** |

**RF-03 FAILED 100.000 VND** của claim C **không** cộng vào cash outflow. Nếu một trạng thái `PENDING` còn tồn tại ở snapshot, phải báo refund **đang chờ xử lý**, không tuyên bố tất cả entitlement đã thực hoàn.

Tất cả bốn refund thành công tham chiếu **cùng `payment_id=P-1`**. Vì thế hai phép đối soát đồng thời cần đạt:

\[
\sum_{\text{successful refunds, payment }P-1}r_j=630.000,
\]

\[
\sum_{\text{successful refunds, claim }CXL-A-1}r_j=450.000,\qquad
\sum_{\text{successful refunds, claim }RET-C-1}r_j=180.000.
\]

**Payment cap** và **claim cap** khác nhau:

- `P-1` đã capture **1.830.000**, hoàn **630.000**, không vượt capture.
- `CXL-A-1` chỉ được hoàn tối đa **450.000** theo quyền được duyệt (trong giả định không có phí/điều chỉnh).
- `RET-C-1` chỉ được hoàn tối đa **180.000**.
- Không cho khoản tiền hoàn của một claim “ăn nhầm” entitlement chưa dùng của claim khác để hợp thức hóa **over-refund**.

### 7.2. Quy tắc chống hoàn trùng và hoàn vượt

Với mỗi refund request:

1. Kiểm `refund_id` hoặc provider transaction identity đã từng được thực thi chưa.
2. Giữ `idempotency_key` ổn định khi retry **cùng một lệnh**; không tạo refund mới chỉ vì client timeout.
3. Kiểm trạng thái cuối dựa trên **source of truth** của provider, không dựa trên thứ tự callback đến mạng.
4. Đối chiếu `SUM(successful_refunds_by_claim) ≤ approved_claim_amount`.
5. Đồng thời đối chiếu `SUM(successful_refunds_by_payment) ≤ captured_amount`, có xét những reservation đang pending theo policy an toàn.
6. Chặn các lệnh đồng thời bằng **transactional reservation/locking** theo claim/payment để hai request cùng vượt cap không lọt khi đọc số dư cũ.
7. Không coi `FAILED` là tiền đã chi; nhưng **không xóa lịch sử failed attempt**, vì nó có thể giải thích retry, lỗi ngân hàng hoặc chi phí vận hành.

**Tình huống race condition:** khi `RET-C-1` còn 80.000 VND chưa hoàn, hai worker cùng đọc số dư 80.000 rồi mỗi worker gửi một refund 80.000. Nếu chỉ kiểm trước bằng phép đọc không khóa, có thể hoàn **160.000 VND** cho một entitlement còn 80.000. Cần reservation nguyên tử và idempotency qua toàn bộ luồng.

### 7.3. Không thể dedup theo `order_id`, `payment_id` hoặc chỉ `amount`

| Cách dedup sai | Ví dụ thất bại | Khóa/cách xử lý đúng hơn |
|:--|:--|:--|
| Một dòng mỗi `order_id` | RF-01, RF-02, RF-04, RF-05 bị gộp. | Một dòng mỗi refund logic, liên kết nhiều refund với order. |
| Một dòng mỗi `payment_id` | Mất ba lần hoàn dưới P-1. | `provider+merchant+refund_id` cho refund identity. |
| Một dòng mỗi `amount` | Hai refund 100k độc lập có thể bị gộp. | Không dùng amount như unique key. |
| Cộng mọi webhook | Callback RF-02 bị nhân đôi. | Lưu raw callback riêng và canonical refund state riêng. |
| Chọn refund status mới nhất theo arrival time không kiểm | Callback cũ `PENDING` tới sau `SUCCEEDED` làm lùi trạng thái. | Dùng provider state version, state machine và truy vấn xác nhận khi mâu thuẫn. |

Đối với trạng thái refund có thể thay đổi `PENDING→SUCCEEDED` hoặc `PENDING→FAILED`, việc chỉ `DROP DUPLICATES(refund_id)` rồi giữ dòng đầu tiên **cũng sai**. Cần xem **phiên bản/trạng thái cuối hợp lệ** trước khi tính tiền.

### 7.4. Return accepted khác ngày cash refund

Mũ C được nhận trả ngày **10/10** và cash refund hoàn tất thành hai phần ngày **11/10, 14/10**. Một hệ thống có thể đã ghi **điều chỉnh doanh thu −180.000** tại thời điểm quyền kiểm soát hàng hoàn lại (theo chính sách đã chốt), trong khi sổ ngân hàng/cổng thanh toán chỉ thấy 100.000 vào ngày 11 và 80.000 vào ngày 14.

Không lấy ngày giao dịch refund làm ngày ghi giảm doanh thu cho mọi doanh nghiệp; phải dùng **business effective date và revenue policy**. Ngược lại, khi tính net cash thực nhận, không lấy ngày return accepted làm ngày tiền đã ra.

## 8. Đổi hàng: hai mặt merchandise, một store credit và một khoản thu thêm

### 8.1. Không ghi “exchange = refund 720k + sale 900k” trong cash ledger

Khách **trả lại B** đã bán với giá thuần **720.000 VND** để đổi lấy D **900.000 VND**. Cửa hàng:

1. Chấp nhận trả B: **merchandise return/reversal −720.000**.
2. Phát hành **store credit SC-1 +720.000** cho khách theo policy.
3. Tạo line mua D: **new merchandise sale +900.000**.
4. Dùng **SC-1 −720.000** để thanh toán một phần D.
5. Capture thêm **P-2 +180.000 tiền thật**.

Do đó:

\[
\Delta \mathrm{NetMerchandise}_{exchange}
=-720.000+900.000=+180.000,
\]

\[
\Delta \mathrm{Cash}_{exchange}
=+180.000\quad\text{(không có cash refund B)},
\]

\[
\Delta \mathrm{CreditOutstanding}_{exchange}
=+720.000-720.000=0.
\]

**Store credit là phương thức thanh toán/giá trị được ghi nợ-phải trả**, không phải lần cổng thanh toán trả 720.000 VND vào tài khoản ngân hàng. Nếu báo cáo thực sự phát hiện refund tiền mặt cho B, phải xác định đó là một giao dịch khác hoặc phát hiện **double compensation**.

### 8.2. Khoản credit phát hành trước khi mua lại cần được theo dõi

Trong bài, credit được dùng ngay. Nhưng nếu khách trả B ngày 18/10 và chưa chọn D:

```text
Returned merchandise B: −720.000 VND.
Store credit issued:    +720.000 VND credit liability.
Store credit redeemed:        0 VND.
Store credit balance:   720.000 VND đang lưu hành.
Gateway cash refund B:       0 VND.
```

Không cho phép lấy **số credit phát hành** làm doanh thu bán hàng mới. Khi credit được redeem cho một đơn khác, ghi nhận doanh thu của **hàng/dịch vụ mới khi điều kiện ghi nhận được thỏa**, và giảm credit liability tương ứng.

Nếu chính sách cho phép credit hết hạn hoặc hoàn lại tiền, việc ghi nhận khoản hết hạn/breakage cần phân tích kế toán riêng; **không tự chuyển toàn bộ credit chưa dùng thành doanh thu tại thời điểm phát hành**.

### 8.3. Đổi ngang giá, chênh cao và chênh thấp

| Trường hợp minh họa | Credit hàng cũ | Giá thuần hàng mới | Cash top-up | Phần dư |
|:--|--:|--:|--:|:--|
| **Đổi ngang giá** | 720k | 720k | 0 | 0 |
| **Đổi lên giá cao (bài này)** | 720k | 900k | **180k** | 0 |
| **Đổi xuống giá thấp** | 720k | 650k | 0 | **70k** còn credit hoặc refund theo policy |

Trường hợp đổi xuống giá, **không mặc định** hoàn 70k bằng tiền mặt nếu policy phát hành phần dư dưới dạng store credit. Chỉ khi có refund gateway thành công thật mới ghi cash outflow.

### 8.4. Exchange cũng cần kiểm tồn kho, quantity và link lineage

Để không lẫn một return thông thường và exchange:

```text
exchange_id=EX-B-D
old_line_id=L-B
return_claim_id=RET-B-EX
old_qty=1, old_paid_net_unit_price=720000
new_line_id=L-D
new_qty=1, new_net_unit_price=900000
credit_issued_id=SC-1 amount=720000
credit_redeemed_id=SC-1 amount=720000
topup_payment_id=P-2 captured=180000
```

Một luồng đổi có thể thất bại sau khi trả hàng cũ, ví dụ D hết tồn kho hoặc khách từ chối chênh lệch. Hệ thống phải giữ được **trạng thái độc lập** của return, credit, replacement sale, fulfillment và capture; không dùng một flag `is_exchanged=true` để giả rằng mọi mặt đều hoàn thành.

## 9. Đối soát ba lớp ledger ở trạng thái cuối

### 9.1. Lớp A — net merchandise từ giá trị đơn đặt

```text
Original booked net goods:
    1.800.000

− Cancellation of one A before delivery:
    −450.000

− Return of C after delivery:
    −180.000

− Return of B in exchange:
    −720.000

+ New sale of D in exchange:
    +900.000

Final net merchandise:
    1.800.000 − 450.000 − 180.000
    − 720.000 + 900.000
    = 1.350.000 VND.
```

Tách **gross list value 2.000.000**, **discount 200.000** và **net booked 1.800.000**; đừng trừ discount 200.000 lần nữa sau khi đã dùng `net_price` để tính các return.

### 9.2. Lớp B — recognized goods revenue theo bàn giao

Ở ví dụ, hủy A trước giao nên chỉ bàn giao một đơn vị A còn lại, B và C ngày 06/10; D bàn giao ngày 22/10. Nếu chính sách ghi revenue tại bàn giao, có:

| Sự kiện | Goods revenue được ghi nhận/điều chỉnh |
|:--|--:|
| **06/10:** giao A còn lại + B + C | `450.000+720.000+180.000=+1.350.000` |
| **10/10:** nhận lại C | **−180.000** |
| **18/10:** nhận lại B | **−720.000** |
| **22/10:** giao D | **+900.000** |
| **Lũy kế goods revenue cuối** | **1.350.000 VND** |

Đối với phí giao hàng:

\[
\mathrm{ShippingServiceRevenue}=+30.000
\]

khi nghĩa vụ vận chuyển được giả định đã hoàn tất ngày 06/10. **Total recognized revenue** của hàng giữ và phí dịch vụ giao hàng, **trước các sắc thuế ngoài phạm vi**, là:

\[
\boxed{1.350.000+30.000=1.380.000\;\mathrm{VND}}.
\]

**Chú ý thời gian:** ngày 03/10 order được đặt và thu P-1 nhưng chưa bàn giao nên không mặc định ghi toàn bộ **1.830.000** thành recognized revenue ngay. Ở doanh nghiệp khác, chính sách transfer of control/returns, principal-vs-agent và các nghĩa vụ thực hiện có thể khác; analyst phải theo revenue recognition policy được phê duyệt, không tự quyết từ tên trường `payment_status`.

### 9.3. Lớp C — tiền thật qua gateway

| Dòng tiền | Payment/refund | Signed amount VND |
|:--|:--|--:|
| Capture ban đầu | **P-1 SUCCEEDED** | **+1.830.000** |
| Refund hủy A, đợt 1 | **RF-01 SUCCEEDED** | **−200.000** |
| Refund hủy A, đợt 2 | **RF-02 SUCCEEDED** | **−250.000** |
| Attempt hoàn C thất bại | **RF-03 FAILED** | **0 tiền thực chuyển** |
| Refund C, đợt 1 | **RF-04 SUCCEEDED** | **−100.000** |
| Refund C, đợt 2 | **RF-05 SUCCEEDED** | **−80.000** |
| Thu phần chênh mua D | **P-2 SUCCEEDED** | **+180.000** |
| Sử dụng credit SC-1 | Nội bộ, **không vào cash ledger** | **0 tiền gateway** |
| **Net cash gateway** | | **1.380.000 VND** |

\[
\mathrm{NetCapturedCash}
=(1.830.000+180.000)
-(200.000+250.000+100.000+80.000)
=\boxed{1.380.000\;\mathrm{VND}}.
\]

**Số tiền P-1 còn lại sau hoàn** `=1.830.000-630.000=1.200.000`, cộng **P-2 180.000** thành **1.380.000**. Một đơn có **hai captures** và **bốn refunds** không còn là mô hình “một order một payment một refund”.

### 9.4. Đối chiếu cuối: giá trị hàng + phí ship = net cash

\[
\underbrace{1.350.000}_{\mathrm{FinalGoods}}
+\underbrace{30.000}_{\mathrm{ShippingFee}}
=\underbrace{1.380.000}_{\mathrm{NetCash}}.
\]

**Bằng nhau vì** các giả định của bài: tất cả captures/refunds đã thành công, credit đổi hàng được sử dụng hết, không có fee/tax khác, không có công nợ, payment processor phí giao dịch không được trừ vào đây, tất cả hàng/sản phẩm liên quan đã bàn giao hoặc trả lại hợp lệ.

Nếu có refund pending, credit chưa dùng, chargeback, fee/thuế hoặc khác thời điểm ghi nhận, **chênh ledger cần được giải thích**, không tự bù để ép bằng nhau.

### 9.5. Bất biến kiểm tra ba ledger

```text
MERCHANDISE:
  Original net goods 1.800.000.
  Signed adjustments −450.000−180.000−720.000+900.000.
  Final kept goods 1.350.000.

ORDER QUANTITY:
  A: ordered2−cancelled1−returned0=kept1.
  B: ordered1−cancelled0−returned1=kept0.
  C: ordered1−cancelled0−returned1=kept0.
  D: new qty1−cancelled0−returned0=kept1.

CASH:
  Captures 2.010.000.
  Successful refunds 630.000 (4 refund IDs).
  Net cash 1.380.000.

CLAIMS:
  CXL-A-1: entitlement450.000, cash refunds450.000.
  RET-C-1: entitlement180.000, cash refunds180.000.
  RET-B-EX: entitlement720.000, store credit720.000,
             cash refunds0.

CREDIT:
  SC-1 issued720.000 − redeemed720.000 = balance0.

RECOGNITION:
  Goods recognized and reversed:
    1.350.000−180.000−720.000+900.000 = 1.350.000.
  Shipping recognized 30.000.
  Total recognized at final snapshot 1.380.000.
```

## 10. Hai đồng hồ: ngày hiệu lực kinh doanh và ngày cổng thanh toán báo thành công

### 10.1. `event_at`, `effective_at`, `posted_at` và `ingested_at`

Một refund có thể được yêu cầu ngày 10, provider báo SUCCEEDED ngày 11 và webhook tới warehouse ngày 12. Nếu dashboard chia theo ngày:

- **Sales adjustment business date:** dựa vào ngày return/cancellation theo policy và bằng chứng quyền kiểm soát.
- **Cash refund date:** dựa vào thời điểm refund thành công/settlement theo hợp đồng nguồn.
- **Report as-of:** chỉ tính những trạng thái đã biết và đạt watermark tại snapshot.
- **Booking date:** đơn được đặt 03/10, thích hợp cho chỉ số order intake, **không nhất thiết** cho recognized sales.

**Không gộp bừa:** `return_accepted_at`, `refund_succeeded_at`, `capture_at`, `fulfilled_at` là những mốc khác nhau. Khi báo số theo tháng, một claim ngày cuối tháng nhưng refund đầu tháng sau có thể làm số ở hai bảng khác tháng **mà cả hai cùng đúng**.

### 10.2. Ví dụ snapshot ở giữa vòng đời

Giả sử trích báo cáo **12/10 00:00 UTC**, trước khi RF-05 hoàn thành và trước đổi hàng:

- Capture đã có: **P-1 1.830.000**.
- Successful refunds đến lúc đó: **RF-01 200.000 + RF-02 250.000 + RF-04 100.000 = 550.000**.
- **Net captured cash as-of = 1.280.000 VND**.
- Claim hủy A đã hoàn đủ 450.000, claim trả C còn **80.000 VND** pending obligation theo giả định.
- Goods đã được bàn giao A còn lại/B/C: **1.350.000**, đã nhận lại C **−180.000**, còn **1.170.000** merchandise recognized, shipping **30.000**, tổng **1.200.000**.
- **Chênh net cash 1.280.000 − recognized 1.200.000 = 80.000**, chính là khoản còn phải hoàn cho C trong tình huống này.

Một đối soát theo snapshot không được âm thầm dùng RF-05 ngày 14/10 và exchange ngày 18–22/10 nếu đang báo **as-of 12/10**. Nếu hệ thống chỉ giữ trạng thái cuối rồi tính lùi ngày quá khứ, sẽ tạo **look-ahead/revision bias**.

### 10.3. Late arrival và restatement

Nếu callback SUCCEEDED của RF-02 về chậm:

1. Ghi raw webhook với `received_at` và signature/source version.
2. Xác minh refund đã hoàn thành ở provider (source of truth).
3. Gắn `effective/succeeded_at` theo policy nghiệp vụ.
4. Cập nhật canonical refund state có version.
5. Recompute các snapshot bị ảnh hưởng hoặc tạo restatement, **không im lặng đổi báo cáo lịch sử** nếu dashboard yêu cầu tái lập as-of.

Chỉ đánh `FINAL` khi nguồn payment/fulfillment/returns đã đạt watermark và các claim/refund có trạng thái xử lý phù hợp. Nếu chênh lệch chưa được giải thích, báo **DATA_ISSUE**; nếu chỉ chưa tới hạn, báo **PROVISIONAL**.

## 11. Thiết kế dữ liệu, trạng thái và phép kiểm chất lượng cho production

### 11.1. Bộ bảng hạt nhân

| Tên bảng | Grain | Trường cần có | Ràng buộc mẫu |
|:--|:--|:--|:--|
| `orders` | 1 order | `order_id, buyer_id, placed_at, currency, shipping_fee, order_status` | `order_id` unique theo merchant. |
| `order_lines` | 1 line hoặc line version | `line_id, order_id, sku, original_qty, gross_unit, discount_unit, net_unit, source_line_id` | `net_unit=gross_unit−discount_unit` theo policy. |
| `fulfillment_units` | 1 unit/fulfillment | `unit_id, line_id, shipped_at, delivered_at, returned_at` | Không bàn giao unit đã hủy. |
| `adjustment_claims` | 1 hủy/trả được duyệt | `claim_id, line_id, claim_type, qty, approved_net_amount, settlement_method, approved_at` | Không hoàn quá unit hoặc entitlement. |
| `exchange_links` | 1 exchange | `exchange_id, return_claim_id, old_line_id, new_line_id, credit_id` | Trace B → D và credit. |
| `payment_captures` | 1 capture thật | `payment_id, order_id, captured_amount, currency, succeeded_at, status` | Count duy nhất capture SUCCESS. |
| `refund_attempts` | 1 refund ID logic | `refund_id, payment_id, claim_id, amount, status_version, succeeded_at` | Một refund nhiều callback nhưng một tiền thực. |
| `payment_webhooks_raw` | 1 callback provider | `webhook_event_id, refund_id, received_at, payload, signature` | Immutable raw, giữ lịch sử retry. |
| `store_credit_ledger` | 1 biến động credit | `credit_txn_id, credit_id, customer_id, issue/redeem/expire, signed_amount` | Credit balance không âm theo policy. |
| `revenue_events` | 1 điều chỉnh revenue kế toán | `revenue_event_id, source_ref, effective_at, recognized_at, signed_amount, category` | Gắn nguồn fulfillment/return, không lấy gateway làm source duy nhất. |

**Khóa doanh nghiệp** cần có namespace merchant/tenant nếu hệ thống nhiều đơn vị bán; hai cửa hàng có thể cùng phát hành `refund_id="123"`. Hãy dùng khóa kết hợp chính xác, chẳng hạn `provider_id + merchant_account + provider_refund_id`.

### 11.2. Một source ID không đồng nghĩa một sự kiện đã kết thúc

Provider có thể gửi:

```text
refund_id=RF-04: REQUESTED → PROCESSING → SUCCEEDED.
webhook_event_id=WH-1, WH-2, WH-3 là ba callback khác nhau.
refund_id=RF-04 vẫn là MỘT refund logic.
```

Cần lưu:

- **Raw immutable callbacks** cho kiểm toán, có checksum/signature và thời điểm nhận.
- **Canonical refund state** được dựng từ source event version có thứ tự tin cậy.
- **Economic cash movement** dựa trên trạng thái chuyển tiền cuối được provider xác nhận.
- **Reversal/chargeback** dưới dạng event kinh tế riêng khi có, không lặng lẽ xóa lịch sử đã thanh toán.

**Không dùng `MAX(status)` theo thứ tự chữ cái** để quyết định trạng thái cuối. Các trạng thái phải theo state machine và provider version/timestamp đáng tin; nếu callback đến ngược thứ tự, cần reconcile API chính thức.

### 11.3. Kiểm khóa và foreign key

```text
Mỗi payment capture:
  payment_id duy nhất trong merchant/provider scope;
  order_id tồn tại; currency khớp policy.

Mỗi refund thành công:
  refund_id duy nhất sau canonicalization;
  payment_id tham chiếu capture đã thành công;
  claim_id tham chiếu claim hợp lệ;
  refund amount dương ở bản ghi provider;
  khi đưa vào cash ledger, sign = âm;
  succeeded_at đáng tin và không sau snapshot.

Mỗi claim:
  line_id tồn tại;
  qty được duyệt không vượt entitlement còn lại;
  claim type CANCEL hoặc RETURN/EXCHANGE theo trạng thái giao hàng;
  approved_amount có cơ sở net price/discount;
  settlement method CASH hoặc CREDIT theo quy định.

Mỗi store credit:
  issued amount ≥ redeemed amount + cash_out_via_credit
  nếu không có expiry/điều chỉnh khác;
  một credit redemption chỉ được áp cho một giao dịch xác định;
  credit issuance không là cash capture hay revenue.
```

Không nên tùy tiện `INNER JOIN` từ orders sang refunds rồi từ refunds sang lines: nếu một đơn có 3 line và 4 refund, `COUNT(*)` có thể thành **12**. Để báo net cash, **aggregate refunds theo payment/order trước**, rồi join tới order ở grain đã kiểm bằng `one_to_one` hoặc `many_to_one` phù hợp.

### 11.4. Khoản tiền âm và số tiền hoàn dương ở nguồn

Gateway thường trả `refund_amount=200000` dương, vì đó là **độ lớn khoản hoàn**. Ở cash ledger nội bộ:

\[
\mathrm{cash\_signed\_amount}=
\begin{cases}
+\mathrm{capture\_amount},&\mathrm{CAPTURE\_SUCCEEDED}\\
-\mathrm{refund\_amount},&\mathrm{REFUND\_SUCCEEDED}\\
0,&\mathrm{FAILED/PENDING\ (cash)}.
\end{cases}
\]

**Không biến mọi adjustment thành số âm**. Exchange tạo **return −720k và sale +900k** ở net merchandise, nhưng chỉ **capture +180k** ở dòng tiền. Credit issue/redeem có **sổ riêng** với hai hướng đối ứng.

### 11.5. Làm tròn và đa tiền tệ

Trong ví dụ chỉ có **VND nguyên**, nên các phép cộng chính xác nếu dùng integer hoặc Decimal. Khi doanh nghiệp thực có USD/JPY, discount tỷ lệ phần trăm và thuế:

1. Lưu **currency ISO 4217** trên mọi payment/claim/line cần thiết.
2. Lưu **số tiền nguyên theo đơn vị nhỏ nhất** hoặc Decimal với scale quy định.
3. Chốt phương pháp **discount allocation** theo line/quantity (ví dụ phân bổ phần dư vào một unit có quy tắc).
4. Chốt thuế/phí theo policy, không trộn giá có/không thuế.
5. Giữ **FX rate/version** nếu ghi báo cáo VND cho transaction ngoại tệ; không đem native amount của hai loại tiền cộng trực tiếp.
6. Kiểm refund nhiều đợt **không vượt nguyên entitlement theo currency của giao dịch** rồi mới quy đổi để báo cáo.

**Không chuyển tỷ giá từng refund sang VND rồi dùng tổng VND ấy làm giới hạn refundable của một capture bằng USD:** chênh do tỷ giá không đồng nghĩa over-refund trong tiền gốc.

## 12. Python/pandas: dựng một đơn có partial cancel, nhiều refunds và exchange

Ví dụ tự chứa dùng `pandas` để tạo bảng line, claim, callback, payment, store credit và revenue event. Dùng số **integer VND** trong toàn bộ chương trình để không phát sinh sai số float. Mã được viết để người học có thể chạy; **chưa thực thi Python trong quá trình biên soạn bài**.

### 12.1. Tạo line và claims có khóa rõ ràng

```python
import pandas as pd

SNAPSHOT = pd.Timestamp("2026-10-25T12:00:00Z")
EARLY_SNAPSHOT = pd.Timestamp("2026-10-12T00:00:00Z")

lines = pd.DataFrame([
    ("L-A", "O-1001", "A", 2, 500_000, 50_000, "ORIGINAL"),
    ("L-B", "O-1001", "B", 1, 800_000, 80_000, "ORIGINAL"),
    ("L-C", "O-1001", "C", 1, 200_000, 20_000, "ORIGINAL"),
    ("L-D", "O-1001", "D", 1, 900_000,      0, "EXCHANGE_NEW"),
], columns=[
    "line_id", "order_id", "sku", "qty_ordered",
    "list_unit_vnd", "discount_unit_vnd", "origin"
])
lines["net_unit_vnd"] = (
    lines["list_unit_vnd"] - lines["discount_unit_vnd"]
)
lines["net_line_vnd"] = (
    lines["qty_ordered"] * lines["net_unit_vnd"]
)
assert lines["line_id"].is_unique
assert lines["net_unit_vnd"].ge(0).all()
assert lines.loc[
    lines.origin.eq("ORIGINAL"), "net_line_vnd"
].sum() == 1_800_000
assert (
    lines.loc[lines.origin.eq("ORIGINAL"),
              "qty_ordered"].mul(
        lines.loc[lines.origin.eq("ORIGINAL"),
                  "list_unit_vnd"]
    ).sum()
) == 2_000_000
assert (
    lines.loc[lines.origin.eq("ORIGINAL"),
              "qty_ordered"].mul(
        lines.loc[lines.origin.eq("ORIGINAL"),
                  "discount_unit_vnd"]
    ).sum()
) == 200_000

# Mỗi claim được duyệt là một entitlement riêng.
# CANCEL trước giao; RETURN_CASH sau giao;
# RETURN_CREDIT là trả để đổi hàng, KHÔNG refund gateway.
claims = pd.DataFrame([
    ("CXL-A-1", "L-A", "CANCEL",        1, 450_000, "CASH"),
    ("RET-C-1", "L-C", "RETURN_CASH",   1, 180_000, "CASH"),
    ("RET-B-EX","L-B", "RETURN_CREDIT", 1, 720_000, "CREDIT"),
], columns=[
    "claim_id", "line_id", "claim_type",
    "accepted_qty", "approved_vnd", "settlement_method"
])
assert claims["claim_id"].is_unique
claims = claims.merge(
    lines[["line_id", "qty_ordered", "net_unit_vnd"]],
    on="line_id", how="left", validate="many_to_one"
)
assert claims["net_unit_vnd"].notna().all()
assert (
    claims["accepted_qty"] * claims["net_unit_vnd"]
    == claims["approved_vnd"]
).all()

# Đối soát số lượng: claimed CANCEL/RETURN không vượt
# qty nguyên gốc; do bài không có claims trùng unit.
qty_by_line = (
    claims.groupby("line_id")["accepted_qty"].sum()
)
qty_cap = lines.set_index("line_id")["qty_ordered"]
assert (qty_by_line <= qty_cap.loc[qty_by_line.index]).all()
assert claims.loc[
    claims.settlement_method.eq("CASH"), "approved_vnd"
].sum() == 630_000
assert claims.loc[
    claims.settlement_method.eq("CREDIT"), "approved_vnd"
].sum() == 720_000

booked_net_original = int(
    lines.loc[
        lines.origin.eq("ORIGINAL"), "net_line_vnd"
    ].sum()
)
replacement_sales = int(
    lines.loc[
        lines.origin.eq("EXCHANGE_NEW"), "net_line_vnd"
    ].sum()
)
all_claim_adjustments = int(claims["approved_vnd"].sum())
final_kept_goods = (
    booked_net_original
    - all_claim_adjustments
    + replacement_sales
)
assert (booked_net_original, all_claim_adjustments,
        replacement_sales, final_kept_goods) == (
    1_800_000, 1_350_000, 900_000, 1_350_000
)
print("Final kept goods:", final_kept_goods)
```

**Quan trọng:** nếu claim có nhiều lần duyệt partial cho cùng line, cần kiểm **tổng `accepted_qty`** và đơn vị nào đã được claim, không chỉ kiểm mỗi claim có `qty≤qty_ordered`. Hệ thống thực cần transaction để chặn hai claim đồng thời trên cùng một unit.

### 12.2. Payment, refund callback và idempotency

```python
# Hai captures thành công; paid_at dùng ở lớp cash.
payments = pd.DataFrame([
    ("P-1", "O-1001", 1_830_000,
     "2026-10-03T09:05:00Z", "SUCCEEDED"),
    ("P-2", "O-1001", 180_000,
     "2026-10-18T10:15:00Z", "SUCCEEDED"),
], columns=[
    "payment_id", "order_id", "captured_vnd",
    "succeeded_at", "status"
])
payments["succeeded_at"] = pd.to_datetime(
    payments["succeeded_at"], utc=True
)
assert payments["payment_id"].is_unique
assert payments["captured_vnd"].gt(0).all()

# 6 callbacks: RF-02 xuất hiện 2 lần do webhook retry.
# RF-03 là attempt FAILED, không là cash refund.
refund_callbacks = pd.DataFrame([
    ("RF-01", "P-1", "CXL-A-1", 200_000, "SUCCEEDED",
     "2026-10-05T10:00:00Z"),
    ("RF-02", "P-1", "CXL-A-1", 250_000, "SUCCEEDED",
     "2026-10-08T09:00:00Z"),
    ("RF-02", "P-1", "CXL-A-1", 250_000, "SUCCEEDED",
     "2026-10-08T09:03:00Z"),
    ("RF-03", "P-1", "RET-C-1", 100_000, "FAILED",
     "2026-10-11T09:00:00Z"),
    ("RF-04", "P-1", "RET-C-1", 100_000, "SUCCEEDED",
     "2026-10-11T10:00:00Z"),
    ("RF-05", "P-1", "RET-C-1", 80_000, "SUCCEEDED",
     "2026-10-14T10:00:00Z"),
], columns=[
    "refund_id", "payment_id", "claim_id",
    "refund_vnd", "status", "received_at"
])
refund_callbacks["received_at"] = pd.to_datetime(
    refund_callbacks["received_at"], utc=True
)
assert len(refund_callbacks) == 6

# Đây là retry cùng trạng thái, cùng amount và linkage.
# Trong dữ liệu thật, status có thể evolve: khi đó
# cần provider version/state-machine trước khi chọn final.
for _, g in refund_callbacks.groupby("refund_id"):
    assert g[[
        "payment_id", "claim_id", "refund_vnd", "status"
    ]].nunique(dropna=False).eq(1).all()

refunds = (
    refund_callbacks.sort_values("received_at")
    .drop_duplicates("refund_id", keep="last")
    .copy()
)
assert len(refunds) == 5
assert refunds["refund_id"].is_unique
assert refunds["payment_id"].isin(
    payments["payment_id"]
).all()
assert refunds["claim_id"].isin(claims["claim_id"]).all()

success_refunds = refunds.loc[
    refunds.status.eq("SUCCEEDED")
].copy()
assert len(success_refunds) == 4
assert success_refunds["refund_vnd"].sum() == 630_000
assert refunds.loc[
    refunds.status.eq("FAILED"), "refund_vnd"
].sum() == 100_000  # attempted, không đã hoàn.

# Không được bỏ RF-02 vì RF-01 cùng payment P-1.
paid_back_by_payment = (
    success_refunds.groupby("payment_id")[
        "refund_vnd"
    ].sum()
)
assert paid_back_by_payment.loc["P-1"] == 630_000
assert "P-2" not in paid_back_by_payment.index

paid_back_by_claim = (
    success_refunds.groupby("claim_id")[
        "refund_vnd"
    ].sum()
)
assert paid_back_by_claim.to_dict() == {
    "CXL-A-1": 450_000,
    "RET-C-1": 180_000,
}

# Mỗi claim phải không vượt approved amount, payment
# cũng không bị over-refund. Đây là QA hậu kiểm, không
# thay thế transactional locking khi phát hành refunds.
cash_claims = claims.loc[
    claims.settlement_method.eq("CASH")
].set_index("claim_id")["approved_vnd"]
for claim_id, approved in cash_claims.items():
    assert paid_back_by_claim.get(claim_id, 0) <= approved
payment_cap = payments.set_index("payment_id")[
    "captured_vnd"
]
for payment_id, returned in paid_back_by_payment.items():
    assert returned <= payment_cap.loc[payment_id]

captured_vnd = int(
    payments.loc[
        payments.status.eq("SUCCEEDED"), "captured_vnd"
    ].sum()
)
refunded_vnd = int(success_refunds["refund_vnd"].sum())
net_cash_vnd = captured_vnd - refunded_vnd
assert (captured_vnd, refunded_vnd, net_cash_vnd) == (
    2_010_000, 630_000, 1_380_000
)
print("Captures:", captured_vnd)
print("Successful cash refunds:", refunded_vnd)
print("Net cash:", net_cash_vnd)
```

**Không dùng đoạn `drop_duplicates("refund_id")` này như logic production nếu cùng refund có `PENDING→SUCCEEDED` và callback đến sai thứ tự.** Nó an toàn **trong dữ liệu dựng riêng** vì trạng thái của mọi bản cùng ID hoàn toàn khớp; ngoài thực tế cần chính sách version/state machine và reconcile provider.

### 12.3. Store credit và revenue-recognition ledger

```python
# Credit không phải cash refund.
credit_entries = pd.DataFrame([
    ("SC-1", "ISSUED", 720_000, "RET-B-EX"),
    ("SC-1", "REDEEMED", -720_000, "L-D"),
], columns=[
    "credit_id", "movement_type",
    "signed_credit_vnd", "source_ref"
])
assert credit_entries.groupby("credit_id")[
    "signed_credit_vnd"
].sum().to_dict() == {"SC-1": 0}
assert credit_entries.loc[
    credit_entries.movement_type.eq("ISSUED"),
    "signed_credit_vnd"
].sum() == 720_000

# Goods revenue events ghi khi bàn giao/trả hợp lệ.
# L-A cancelled unit không xuất hiện trong recognized ledger.
revenue_events = pd.DataFrame([
    ("REV-01", "L-A", "GOODS_DELIVERED", +450_000,
     "2026-10-06T12:00:00Z"),
    ("REV-02", "L-B", "GOODS_DELIVERED", +720_000,
     "2026-10-06T12:00:00Z"),
    ("REV-03", "L-C", "GOODS_DELIVERED", +180_000,
     "2026-10-06T12:00:00Z"),
    ("REV-04", "L-C", "GOODS_RETURNED", -180_000,
     "2026-10-10T10:00:00Z"),
    ("REV-05", "L-B", "GOODS_RETURNED", -720_000,
     "2026-10-18T10:00:00Z"),
    ("REV-06", "L-D", "GOODS_DELIVERED", +900_000,
     "2026-10-22T12:00:00Z"),
    ("REV-07", "SHIP", "SHIPPING_SERVICE", +30_000,
     "2026-10-06T12:00:00Z"),
], columns=[
    "event_id", "source_ref", "category",
    "signed_revenue_vnd", "effective_at"
])
revenue_events["effective_at"] = pd.to_datetime(
    revenue_events["effective_at"], utc=True
)
assert revenue_events["event_id"].is_unique
assert revenue_events["effective_at"].le(SNAPSHOT).all()

goods_categories = {"GOODS_DELIVERED", "GOODS_RETURNED"}
recognized_goods_vnd = int(
    revenue_events.loc[
        revenue_events.category.isin(goods_categories),
        "signed_revenue_vnd"
    ].sum()
)
recognized_shipping_vnd = int(
    revenue_events.loc[
        revenue_events.category.eq("SHIPPING_SERVICE"),
        "signed_revenue_vnd"
    ].sum()
)
recognized_total_vnd = (
    recognized_goods_vnd + recognized_shipping_vnd
)
assert recognized_goods_vnd == 1_350_000
assert recognized_shipping_vnd == 30_000
assert recognized_total_vnd == 1_380_000

# Bốn lớp đối chiếu cùng một snapshot cuối.
assert recognized_goods_vnd == final_kept_goods
assert final_kept_goods + recognized_shipping_vnd == net_cash_vnd
assert credit_entries["signed_credit_vnd"].sum() == 0
print("Goods net sales:", recognized_goods_vnd)
print("Shipping revenue:", recognized_shipping_vnd)
print("Recognized total:", recognized_total_vnd)
```

**Một quan hệ đáng lưu ý:** store credit issue **không xuất hiện** trong `success_refunds` và cũng không được cộng `720.000` vào `payments.captured_vnd`. Dòng credit có ledger riêng; giá trị của nó đã được phản ánh qua `B returned −720.000` và `D delivered +900.000` theo business policy.

### 12.4. Đối soát snapshot sớm và snapshot cuối

```python
def net_cash_as_of(cutoff):
    captured = int(payments.loc[
        payments.status.eq("SUCCEEDED")
        & payments["succeeded_at"].lt(cutoff),
        "captured_vnd"
    ].sum())
    refunded = int(success_refunds.loc[
        success_refunds["received_at"].lt(cutoff),
        "refund_vnd"
    ].sum())
    return captured-refunded

def recognized_as_of(cutoff):
    return int(revenue_events.loc[
        revenue_events["effective_at"].lt(cutoff),
        "signed_revenue_vnd"
    ].sum())

assert net_cash_as_of(EARLY_SNAPSHOT) == 1_280_000
assert recognized_as_of(EARLY_SNAPSHOT) == 1_200_000
assert (
    net_cash_as_of(EARLY_SNAPSHOT)
    - recognized_as_of(EARLY_SNAPSHOT)
) == 80_000  # Refund C còn phải chi ở ví dụ.

assert net_cash_as_of(SNAPSHOT) == 1_380_000
assert recognized_as_of(SNAPSHOT) == 1_380_000
print("Early snapshot difference:", 80_000)
```

**Caveat quan trọng:** dùng `received_at` làm refund effective time ở mã trên **chỉ do bộ mẫu đặt callback thành công đúng thời điểm provider xác nhận**. Trong dữ liệu thật, phải có `succeeded_at/provider_settled_at` riêng và chọn mốc theo payment metric contract. Không dùng thời gian ingest webhook làm thời điểm tiền chuyển nếu có delay.

### 12.5. Test âm: phát hiện over-refund trước khi phát hành

Giả sử một request mới `RF-06` đòi hoàn thêm **20.000 VND** từ claim `RET-C-1` sau khi RF-04 và RF-05 đã thành công. Claim C đã sử dụng đủ **180.000 VND**, do đó:

```python
def can_refund_claim(claim_id, requested_vnd):
    assert requested_vnd > 0
    approved = int(cash_claims.loc[claim_id])
    paid = int(paid_back_by_claim.get(claim_id, 0))
    return paid + requested_vnd <= approved

assert can_refund_claim("RET-C-1", 20_000) is False
assert can_refund_claim("CXL-A-1", 20_000) is False

# Với nguồn thực còn phải trừ các reservation PENDING
# và khóa transaction, không chỉ đọc biến trong memory.
print("Blocked over-refund on fully settled claims")
```

## 13. R cơ bản: tái lập giao dịch, refund và đối chiếu ba ledger

Mã dưới chỉ dùng **base R**, không tải dữ liệu ngoài. Các khoản tiền mẫu là số nguyên VND nhỏ hơn giới hạn chính xác của `double`, nhưng trong hệ thống đa tiền tệ hoặc giao dịch quy mô rất lớn cần kiểu decimal/integer chuyên dụng phù hợp.

```r
# 1. Dòng hàng gốc và replacement.
lines <- data.frame(
  line_id=c("L-A","L-B","L-C","L-D"),
  origin=c("ORIGINAL","ORIGINAL","ORIGINAL","EXCHANGE_NEW"),
  qty=c(2L,1L,1L,1L),
  gross_unit=c(500000,800000,200000,900000),
  discount_unit=c(50000,80000,20000,0),
  stringsAsFactors=FALSE
)
lines$net_unit <- lines$gross_unit-lines$discount_unit
lines$net_line <- lines$qty*lines$net_unit
stopifnot(
  nrow(lines)==4,
  !anyDuplicated(lines$line_id),
  sum(lines$net_line[lines$origin=="ORIGINAL"])==1800000,
  sum(lines$net_line[lines$origin=="EXCHANGE_NEW"])==900000
)

# 2. Claims duyệt theo unit và settlement method.
claims <- data.frame(
  claim_id=c("CXL-A-1","RET-C-1","RET-B-EX"),
  line_id=c("L-A","L-C","L-B"),
  claim_type=c("CANCEL","RETURN_CASH","RETURN_CREDIT"),
  qty=c(1L,1L,1L),
  approved=c(450000,180000,720000),
  method=c("CASH","CASH","CREDIT"),
  stringsAsFactors=FALSE
)
unit_price <- setNames(lines$net_unit,lines$line_id)
qty_limit <- setNames(lines$qty,lines$line_id)
stopifnot(
  all(claims$approved ==
      claims$qty*unname(unit_price[claims$line_id])),
  all(claims$qty <= unname(qty_limit[claims$line_id])),
  sum(claims$approved[claims$method=="CASH"])==630000,
  sum(claims$approved[claims$method=="CREDIT"])==720000
)
original <- sum(lines$net_line[lines$origin=="ORIGINAL"])
replacement <- sum(lines$net_line[lines$origin=="EXCHANGE_NEW"])
kept <- original-sum(claims$approved)+replacement
stopifnot(kept==1350000)

# 3. Captures: hai lần thu tiền thành công.
captures <- data.frame(
  payment_id=c("P-1","P-2"),
  captured=c(1830000,180000),
  at=c("2026-10-03 09:05:00","2026-10-18 10:15:00"),
  stringsAsFactors=FALSE
)
captures$at <- as.POSIXct(
  captures$at,format="%Y-%m-%d %H:%M:%S",tz="UTC"
)
stopifnot(
  !anyDuplicated(captures$payment_id),
  sum(captures$captured)==2010000
)

# 4. Callback RF-02 xuất hiện hai lần;
# RF-03 FAILED không đi vào successful cash.
raw_refunds <- data.frame(
  refund_id=c(
    "RF-01","RF-02","RF-02","RF-03","RF-04","RF-05"
  ),
  payment_id=rep("P-1",6),
  claim_id=c(
    "CXL-A-1","CXL-A-1","CXL-A-1",
    "RET-C-1","RET-C-1","RET-C-1"
  ),
  amount=c(200000,250000,250000,100000,100000,80000),
  status=c(
    "SUCCEEDED","SUCCEEDED","SUCCEEDED",
    "FAILED","SUCCEEDED","SUCCEEDED"
  ),
  received_at=c(
    "2026-10-05 10:00:00",
    "2026-10-08 09:00:00",
    "2026-10-08 09:03:00",
    "2026-10-11 09:00:00",
    "2026-10-11 10:00:00",
    "2026-10-14 10:00:00"
  ),
  stringsAsFactors=FALSE
)
raw_refunds$received_at <- as.POSIXct(
  raw_refunds$received_at,
  format="%Y-%m-%d %H:%M:%S",tz="UTC"
)
stopifnot(nrow(raw_refunds)==6)

# Chỉ trong bộ ví dụ: callback trùng có nội dung kinh tế
# hoàn toàn giống nhau. Production cần provider-version.
duplicated_refund <- raw_refunds[
  duplicated(raw_refunds$refund_id) |
  duplicated(raw_refunds$refund_id,fromLast=TRUE),]
stopifnot(
  nrow(duplicated_refund)==2,
  all(duplicated_refund$refund_id=="RF-02"),
  length(unique(duplicated_refund$amount))==1,
  length(unique(duplicated_refund$status))==1
)
raw_refunds <- raw_refunds[
  order(raw_refunds$received_at),]
refunds <- raw_refunds[
  !duplicated(raw_refunds$refund_id,fromLast=TRUE),]
stopifnot(
  nrow(refunds)==5,
  !anyDuplicated(refunds$refund_id)
)
successful <- refunds[refunds$status=="SUCCEEDED",]
stopifnot(
  nrow(successful)==4,
  sum(successful$amount)==630000,
  sum(refunds$amount[refunds$status=="FAILED"])==100000
)

by_claim <- tapply(
  successful$amount,successful$claim_id,sum
)
stopifnot(
  by_claim[["CXL-A-1"]]==450000,
  by_claim[["RET-C-1"]]==180000
)
cash_cap <- setNames(
  claims$approved[claims$method=="CASH"],
  claims$claim_id[claims$method=="CASH"]
)
stopifnot(
  all(by_claim[names(cash_cap)]<=cash_cap)
)
net_cash <- sum(captures$captured)-sum(successful$amount)
stopifnot(net_cash==1380000)

# 5. Credit issuance/redeem không phải bank refunds.
credit <- data.frame(
  credit_id=c("SC-1","SC-1"),
  movement=c("ISSUED","REDEEMED"),
  signed_amount=c(720000,-720000),
  stringsAsFactors=FALSE
)
stopifnot(
  sum(credit$signed_amount)==0,
  sum(credit$signed_amount[
    credit$movement=="ISSUED"
  ])==720000
)

# 6. Revenue theo bàn giao/return, khác timestamp capture.
rev <- data.frame(
  ref=c("A delivered","B delivered","C delivered",
        "C returned","B returned","D delivered",
        "Shipping service"),
  category=c(
    rep("GOODS",6),"SHIPPING"
  ),
  signed=c(450000,720000,180000,
           -180000,-720000,900000,30000),
  at=c(
    rep("2026-10-06 12:00:00",3),
    "2026-10-10 10:00:00",
    "2026-10-18 10:00:00",
    "2026-10-22 12:00:00",
    "2026-10-06 12:00:00"
  ),
  stringsAsFactors=FALSE
)
rev$at <- as.POSIXct(
  rev$at,format="%Y-%m-%d %H:%M:%S",tz="UTC"
)
stopifnot(
  sum(rev$signed[rev$category=="GOODS"])==1350000,
  sum(rev$signed[rev$category=="SHIPPING"])==30000,
  sum(rev$signed)==1380000,
  kept+30000==net_cash
)

# 7. Snapshot 12/10 trước lần hoàn 80k và exchange.
early <- as.POSIXct(
  "2026-10-12 00:00:00",
  format="%Y-%m-%d %H:%M:%S",tz="UTC"
)
cash_early <- sum(captures$captured[captures$at<early]) -
  sum(successful$amount[
    successful$received_at<early
  ])
revenue_early <- sum(rev$signed[rev$at<early])
stopifnot(
  cash_early==1280000,
  revenue_early==1200000,
  cash_early-revenue_early==80000
)

cat("Original booked goods:",original,"\n")
cat("Final kept goods:",kept,"\n")
cat("Successful refunds:",sum(successful$amount),"\n")
cat("Net cash:",net_cash,"\n")
cat("Recognized revenue:",sum(rev$signed),"\n")
cat("Early cash/revenue:",cash_early,revenue_early,"\n")
```

**Giới hạn của mã:** đây là bảng minh họa có **refund callback trùng cùng trạng thái** và chỉ một order, không đủ cho production nhiều tenant, currency, refund reversals, order-line bundles, thuế/phí và xử lý cạnh tranh. Mã cung cấp **cách kiểm toán logic và số học**, không thay hệ thống thanh toán có giao dịch nguyên tử.

## 14. SQL/PostgreSQL: tránh nhân dòng khi join order, refund và revenue

Ví dụ **SQL tự chứa** bằng `VALUES` dưới đây tái hiện nguồn kinh tế của một đơn, chuẩn hóa refund callback rồi tổng hợp **riêng từng ledger**. PostgreSQL hỗ trợ `ROW_NUMBER` và `numeric`. Với sản xuất, bảng nguồn thực cần khóa theo provider/merchant và version trạng thái.

```sql
-- Mọi số tiền là VND; bỏ qua VAT/processor fee theo giả định.
-- Bảng refund_callbacks có 6 thông báo cho 5 refund_id.
WITH original_lines(line_id, qty, list_unit, discount_unit) AS (
    VALUES
    ('L-A',2,500000::numeric,50000::numeric),
    ('L-B',1,800000::numeric,80000::numeric),
    ('L-C',1,200000::numeric,20000::numeric)
),
booked AS (
    SELECT
        SUM(qty*list_unit) AS list_total_vnd,
        SUM(qty*discount_unit) AS discount_vnd,
        SUM(qty*(list_unit-discount_unit)) AS net_goods_vnd
    FROM original_lines
),
claims(claim_id,line_id,claim_type,qty,approved_vnd,method) AS (
    VALUES
    ('CXL-A-1','L-A','CANCEL',1,450000::numeric,'CASH'),
    ('RET-C-1','L-C','RETURN',1,180000::numeric,'CASH'),
    ('RET-B-EX','L-B','EXCHANGE_RETURN',1,720000::numeric,'CREDIT')
),
captured(payment_id,captured_vnd,succeeded_at_utc) AS (
    VALUES
    ('P-1',1830000::numeric,
     TIMESTAMPTZ '2026-10-03 09:05:00+00'),
    ('P-2',180000::numeric,
     TIMESTAMPTZ '2026-10-18 10:15:00+00')
),
refund_callbacks(
    refund_id,payment_id,claim_id,amount_vnd,status,received_at_utc
) AS (
    VALUES
    ('RF-01','P-1','CXL-A-1',200000::numeric,'SUCCEEDED',
     TIMESTAMPTZ '2026-10-05 10:00:00+00'),
    ('RF-02','P-1','CXL-A-1',250000::numeric,'SUCCEEDED',
     TIMESTAMPTZ '2026-10-08 09:00:00+00'),
    ('RF-02','P-1','CXL-A-1',250000::numeric,'SUCCEEDED',
     TIMESTAMPTZ '2026-10-08 09:03:00+00'),
    ('RF-03','P-1','RET-C-1',100000::numeric,'FAILED',
     TIMESTAMPTZ '2026-10-11 09:00:00+00'),
    ('RF-04','P-1','RET-C-1',100000::numeric,'SUCCEEDED',
     TIMESTAMPTZ '2026-10-11 10:00:00+00'),
    ('RF-05','P-1','RET-C-1',80000::numeric,'SUCCEEDED',
     TIMESTAMPTZ '2026-10-14 10:00:00+00')
),
ranked_callbacks AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY refund_id
            ORDER BY received_at_utc DESC
        ) AS rn
    FROM refund_callbacks
),
canonical_refunds AS (
    SELECT
        refund_id,payment_id,claim_id,amount_vnd,
        status,received_at_utc
    FROM ranked_callbacks
    WHERE rn=1
),
successful_refunds AS (
    SELECT *
    FROM canonical_refunds
    WHERE status='SUCCEEDED'
),
credit_transactions(credit_id,movement,signed_vnd) AS (
    VALUES
    ('SC-1','ISSUED',720000::numeric),
    ('SC-1','REDEEMED',-720000::numeric)
),
revenue_events(event_id,event_category,signed_vnd) AS (
    VALUES
    ('REV-01','GOODS',450000::numeric),
    ('REV-02','GOODS',720000::numeric),
    ('REV-03','GOODS',180000::numeric),
    ('REV-04','GOODS',-180000::numeric),
    ('REV-05','GOODS',-720000::numeric),
    ('REV-06','GOODS',900000::numeric),
    ('REV-07','SHIPPING',30000::numeric)
)
SELECT
    (SELECT list_total_vnd FROM booked) AS original_list_vnd,
    (SELECT discount_vnd FROM booked) AS allocated_discount_vnd,
    (SELECT net_goods_vnd FROM booked) AS original_net_goods_vnd,
    (
        (SELECT net_goods_vnd FROM booked)
        - (SELECT SUM(approved_vnd) FROM claims)
        + 900000::numeric
    ) AS final_net_goods_vnd,
    (SELECT SUM(captured_vnd) FROM captured)
        AS captured_vnd,
    (SELECT COUNT(*) FROM refund_callbacks)
        AS raw_refund_callback_n,
    (SELECT COUNT(*) FROM canonical_refunds)
        AS canonical_refund_n,
    (SELECT COUNT(*) FROM successful_refunds)
        AS successful_refund_n,
    (SELECT SUM(amount_vnd) FROM successful_refunds)
        AS successful_refunded_vnd,
    (
        (SELECT SUM(captured_vnd) FROM captured)
        - (SELECT SUM(amount_vnd) FROM successful_refunds)
    ) AS net_cash_vnd,
    (
        SELECT SUM(signed_vnd)
        FROM credit_transactions
    ) AS remaining_credit_vnd,
    (
        SELECT SUM(signed_vnd)
        FROM revenue_events
        WHERE event_category='GOODS'
    ) AS recognized_goods_vnd,
    (
        SELECT SUM(signed_vnd)
        FROM revenue_events
        WHERE event_category='SHIPPING'
    ) AS recognized_shipping_vnd,
    (
        SELECT SUM(signed_vnd)
        FROM revenue_events
    ) AS recognized_total_vnd;
```

**Kết quả kỳ vọng:**

```text
original_list_vnd             = 2.000.000
allocated_discount_vnd        =   200.000
original_net_goods_vnd        = 1.800.000
final_net_goods_vnd           = 1.350.000
captured_vnd                  = 2.010.000
raw_refund_callback_n         = 6
canonical_refund_n            = 5
successful_refund_n           = 4
successful_refunded_vnd       =   630.000
net_cash_vnd                  = 1.380.000
remaining_credit_vnd          =         0
recognized_goods_vnd          = 1.350.000
recognized_shipping_vnd       =    30.000
recognized_total_vnd          = 1.380.000
```

### 14.1. SQL này chỉ đúng với điều kiện minh họa

- `ROW_NUMBER` giữ callback cuối theo `received_at_utc` vì các bản callback trùng **giống nhau về trạng thái và tiền**. Nếu status provider có thay đổi hoặc message đến ngược thứ tự, phải có logic version/state machine và xác minh provider; **không** lấy SQL này làm state handler sản xuất.
- Một query tổng đơn **không đủ kiểm cap theo claim**. Hãy có riêng validation tổng successful refund theo `claim_id`, đối chiếu `approved_vnd` và trạng thái tài khoản.
- Khi nhiều order/refund/capture, phải aggregate **mỗi ledger về đúng order_id** trước khi join; `LEFT JOIN` raw tables trực tiếp có thể nhân tiền.
- `canonical_refunds` cần `provider/merchant` trong unique key; cùng `refund_id` text trên hai merchant không phải duplicate.
- Nếu invoice có tax/fees hoặc currency khác, không dùng `net_cash_vnd=recognized_total_vnd` làm invariant chung; cần **bridge** theo loại tài khoản kế toán và chính sách.
- Nếu order mới bị hủy sau khi đã recognized, event reversal phải theo **thời điểm và nghĩa vụ thực sự**, không xóa history.

### 14.2. Câu hỏi SQL để tìm các refund bất thường

Với các bảng sản xuất đã chuẩn hóa, truy vấn kiểm tra từng claim có thể theo cấu trúc:

```sql
-- Pseudocode PostgreSQL cho bảng canonical thực.
-- Không chạy cùng câu SELECT CTE demo bên trên.
WITH refund_by_claim AS (
    SELECT
        merchant_id,
        claim_id,
        SUM(amount_vnd) AS successful_refund_vnd
    FROM canonical_refunds
    WHERE status='SUCCEEDED'
    GROUP BY merchant_id,claim_id
)
SELECT
    c.merchant_id,
    c.claim_id,
    c.approved_vnd,
    COALESCE(r.successful_refund_vnd,0) AS refunded_vnd,
    c.approved_vnd-COALESCE(
        r.successful_refund_vnd,0
    ) AS remaining_vnd
FROM adjustment_claims c
LEFT JOIN refund_by_claim r
  ON r.merchant_id=c.merchant_id
 AND r.claim_id=c.claim_id
WHERE c.settlement_method='CASH'
  AND (
      COALESCE(r.successful_refund_vnd,0)>c.approved_vnd
      OR COALESCE(r.successful_refund_vnd,0)<0
  );
```

**Đây là báo lỗi hậu kiểm**, không thay cơ chế **chặn chuyển tiền khi hai request đồng thời**. Nên thêm alert cho failed/pending quá hạn, refund không có claim, nhiều refund ID gắn cùng idempotency key, refund dưới payment chưa capture hoặc payment bị chargeback/reversed.

## 15. Chuyển đối soát giao dịch thành KPI bán hàng và doanh thu đáng tin

### 15.1. Mỗi KPI có một mẫu số và thời điểm riêng

| KPI | Công thức minh họa | Ý nghĩa | Không nên hiểu thành |
|:--|:--|:--|:--|
| **Original gross list value** | `2.000.000` | Tổng giá niêm yết hàng trong order ban đầu, chưa trừ discount. | Tiền thật đã thu hoặc recognized revenue. |
| **Original booked net goods** | `2.000.000−200.000=1.800.000` | Giá trị hàng thuần tại checkout, chưa có điều chỉnh sau bán. | Giá trị hàng cuối khách giữ. |
| **Final kept net merchandise** | `1.800.000−450.000−180.000−720.000+900.000=1.350.000` | Giá trị hàng cuối cùng sau cancel, return, exchange. | Captures trừ refund trong mọi trường hợp. |
| **Customer shipping revenue** | `30.000` | Phí khách trả và được ghi nhận theo fulfillment policy. | Merchandise value hay lợi nhuận giao vận. |
| **Net captures/refunds** | `2.010.000−630.000=1.380.000` | Tiền gateway thu ròng ở snapshot cuối. | Revenue ghi nhận trong mọi kỳ, hoặc tiền ngân hàng sau phí processor. |
| **Successful cash refund count** | `4 refund_id` | Số lệnh hoàn tiền thành công độc lập. | Số order bị hủy hoặc số callback. |
| **Affected claim count** | `3 claim_id` | Hai claim CASH và một claim CREDIT. | Ba lần cash refund. |
| **Original cancelled units** | `1/4=25\%` | Tỷ trọng **unit của đơn ban đầu** bị hủy trước giao. | Tỷ trọng VND hủy; các unit có giá khác nhau. |
| **Original returned units** | `2/4=50\%` | Tỷ trọng **unit của đơn ban đầu** được nhận trả sau giao (B và C). | Tỷ lệ đơn hàng hoàn tiền; B là exchange credit. |

**Lưu ý:** `1/4=25\%` và `2/4=50\%` chỉ hợp lệ khi định nghĩa mẫu số là **4 đơn vị hàng gốc**. Một đơn hàng có ít nhất một cancel được tính **1 order affected**; tỷ lệ đơn bị hủy trên tổng đơn trong cả doanh nghiệp cần mẫu số số đơn của cohort được chọn, không chia `1/1` rồi coi như KPI thị trường.

### 15.2. Gross merchandise, net sales, revenue và tiền thu ròng không tương đương

Trong thương mại điện tử, “GMV” có thể bao gồm giá trước hoặc sau discount, có/không thuế, và có/không return tùy hợp đồng số liệu. Vì vậy cần dùng tên cụ thể:

```text
gross_list_goods_original_vnd = 2.000.000
allocated_discount_original_vnd = 200.000
booked_net_goods_original_vnd = 1.800.000
final_kept_net_goods_vnd = 1.350.000
recognized_shipping_service_vnd = 30.000
recognized_total_revenue_vnd = 1.380.000
cash_captured_vnd = 2.010.000
cash_refunded_success_vnd = 630.000
gateway_net_cash_vnd = 1.380.000
open_store_credit_vnd = 0
```

**Không đổi nhãn `gross_merchandise_value` thành `net_revenue` chỉ vì số nhìn nhỏ hơn.** Cần lưu metric version, revenue policy, nguồn số và thời điểm chốt.

### 15.3. Báo hiệu quả theo nhóm sản phẩm và kênh bán

Nếu muốn biết áo A có tỷ lệ hủy cao:

- Tử số quantity: **1 áo hủy**, mẫu số **2 áo A ban đầu** → 50% cancellation units của A.
- Tử số VND: **450.000 VND hủy**, mẫu số **900.000 VND net booked áo A ban đầu** → 50% cancellation value của A.
- Không quy khoản **720.000 VND store credit** của B thành cash refund rồi cộng nó vào tỷ lệ **cash refunds của kênh**.

Nếu muốn đo **net sales theo thời điểm đặt đơn**, có thể đưa adjustments về order cohort. Nếu muốn đo **recognized revenue của tháng**, dùng revenue events theo policy. Hai báo cáo là hai câu hỏi khác nhau, phải có **bridge theo tháng**.

### 15.4. Lãi gộp và đóng góp không thể lấy chỉ từ cash ledger

Giả sử sau cùng khách giữ **1 áo A** và **1 giày D**, cửa hàng cần thêm **COGS/inventory valuation**, chi phí logistics và payment processing để tính gross profit/contribution. **1.380.000 VND net captured** chưa phải lợi nhuận.

Hàng B và C đã trả có thể cần kiểm định, giảm giá trị tồn kho hoặc bỏ đi; chi phí return shipping có thể phát sinh mà không có trong revenue events. Một chiến dịch “đổi hàng miễn phí” có thể giữ doanh số nhưng tăng **chi phí xử lý đổi/trả**. Đưa khuyến nghị cho quản lý nên báo **net sales và contribution** cùng return/exchange operational costs nếu mục tiêu là tối ưu lợi nhuận.

## 16. Các lỗi thường gặp khi có hủy một phần và nhiều lần hoàn

| Sai lầm | Hậu quả | Cách xử lý đúng |
|:--|:--|:--|
| **Một order chỉ có một refund** | Bỏ RF-02, RF-04, RF-05 hoặc gộp sai claims. | Refund grain theo refund ID, có foreign key payment/claim. |
| **Dedup theo payment_id** | Chỉ còn một refund P-1 trong khi thực tế bốn khoản thành công. | Dedup callback theo refund identity, giữ nhiều refunds/payment. |
| **Cộng mọi webhook thành tiền** | Callback RF-02 lặp làm tiền hoàn sai **+250k**. | Canonical refund state, event idempotency. |
| **Cộng cả refund FAILED** | RF-03 làm cash refund sai **+100k**. | Chỉ money movement thành công đã đối soát. |
| **Coi store credit là bank refund** | Exchange B bị trừ **720k** khỏi net cash sai. | Store-credit ledger riêng, không đưa vào gateway refund. |
| **Chỉ trừ refund cash để tính net goods** | B exchange trả hàng qua credit bị bỏ sót, D sale có thể bị thiếu. | Return old line và sale new line trong merchandise. |
| **Hoàn theo list price** | B sẽ hoàn 800k thay vì 720k đã trả. | Dùng giá net theo discount allocation/policy. |
| **Hủy qty cả line khi chỉ hủy 1/2** | Áo A bị trừ 900k thay vì 450k. | Claim qty, unit IDs và cap theo line. |
| **Một unit vừa CANCEL vừa RETURN** | Double reversal cùng sản phẩm. | State machine và reservation ở cấp unit. |
| **Ghi đơn đặt thành recognized revenue ngay** | Lệch timing và có thể ghi doanh thu chưa bàn giao. | Revenue recognition theo nghĩa vụ thực hiện. |
| **Refund succeeded = ngày ghi giảm doanh thu** | Return C ngày 10 và refund ngày 11/14 lệch kỳ. | Giữ business effective time và cash time riêng. |
| **Nhân dòng khi join nhiều bảng con** | Một order 3 line × nhiều refund bị nhân gross/net tiền. | Aggregate từng child theo đúng grain trước khi join. |
| **Trừ discount lần nữa sau dùng net_unit** | Hạ net sales giả. | Hợp đồng giá đã bao gồm discount allocation. |
| **Không kiểm refund cap theo claim** | Hai refund có thể vượt quyền đã duyệt dù chưa vượt payment capture. | Claim cap + payment cap + reservation nguyên tử. |
| **Chỉ kiểm trạng thái cuối và làm mất event history** | Không tái lập as-of hoặc phát hiện fraud/refund retry. | Raw immutable log, canonical snapshots và versions. |
| **Đếm exchange D là khách hàng/đơn mua mới hoàn toàn** | AOV, conversion count và order volume bị thổi phồng. | Link exchange master order và replacement line. |
| **Đồng nhất cash net với lợi nhuận** | Bỏ COGS, phí giao dịch, vận chuyển, thuế. | Phân biệt revenue, cash, contribution, profit. |
| **Ép số sales = cash ở mọi snapshot** | Che công nợ/refund pending và các khác biệt timing hợp lệ. | Tạo bridge có lý do và trạng thái maturity. |

### 16.1. Một checklist phát hiện số “đẹp” nhưng sai

Khi thấy một báo cáo tuyên bố:

> “Doanh thu đơn O-1001 = 1.830.000 − 450.000 − 180.000 − 720.000 = 480.000 VND.”

Hãy hỏi:

1. **1.830.000** có chứa shipping và đã là **capture**, không phải merchandise net?
2. **450.000 và 180.000** là cash refunds đã thành công hay claims?
3. **720.000** là credit exchange, không phải gateway refund — có được dùng làm trừ cash chưa?
4. Hàng mới **D +900.000** đâu rồi?
5. Khoản **P-2 +180.000** thu thêm đâu rồi?
6. Ngày báo cáo là checkout, delivered, return accepted hay gateway refund succeeded?

Từ các câu hỏi này, ta thấy số **480.000 VND** chỉ là phép trừ hỗn hợp giữa **cash gốc, adjustments hàng hóa và store credit**, không phải net sales hay net cash cuối cùng. Phép đối soát đúng đã được phân tích tại mục 9.

## 17. Bài tập tự kiểm tra: đơn thứ hai với hủy, trả và đổi

**Tình huống độc lập** với `O-1001` ở trên; không cộng số hai đơn vào nhau. Đơn mới **`O-2002`** thuộc một khách khác, ghi nhận và xử lý bằng các giả định tương tự:

- Giá và chiết khấu đều **chưa tính thuế**; phí shipping khách trả **20.000 VND** và không hoàn.
- Hàng bị hủy **trước bàn giao** chưa từng được recognized revenue.
- Hàng trả **sau bàn giao** đảo doanh thu theo giá đã bán net và thời điểm được chấp nhận trả.
- Store credit đổi hàng chỉ là phương thức thanh toán, **không phải cash refund**.
- Tất cả refund có trạng thái SUCCEEDED được provider xác nhận; retry callback cùng refund ID không tạo tiền mới.
- Snapshot cuối sau khi mọi event đã hoàn thành, không có balance credit còn lại, chargeback hoặc phụ phí khác.

### 17.1. Order lines ban đầu

| Line | SKU | Ordered qty | Giá niêm yết/đơn vị | Discount/đơn vị | Net paid/đơn vị |
|:--|:--|--:|--:|--:|--:|
| **X-1** | Bình giữ nhiệt | **3** | **300.000 VND** | **60.000 VND** | **240.000 VND** |
| **Y-1** | Túi đeo | **1** | **550.000 VND** | **50.000 VND** | **500.000 VND** |

Thanh toán ban đầu qua `PAY-A` bằng **giá trị hàng thuần + phí giao hàng 20.000 VND**, đã capture thành công.

### 17.2. Diễn biến đã duyệt

1. Hủy **1/3 bình X** trước bàn giao. Claim `CXL-X-1` hoàn giá thuần của **1 bình** bằng **hai khoản**: `R-01 SUCCEEDED 100.000` và `R-02 SUCCEEDED 140.000` VND.
2. Provider gửi **hai callback cùng refund_id `R-02`**, cùng tiền và trạng thái — một callback lặp.
3. Hai bình X còn lại và túi Y được bàn giao; shipping service hoàn tất.
4. Khách trả **1 bình X khác** sau bàn giao. Claim `RET-X-1` có một attempt `R-03 FAILED 80.000`, rồi `R-04 SUCCEEDED 80.000` và `R-05 SUCCEEDED 160.000` VND. Cả hai refunds thành công cùng `PAY-A` như những refund trước.
5. Khách trả lại **túi Y** để đổi sang **túi Z giá net 650.000 VND**. Cửa hàng phát hành **store credit 500.000 VND**, dùng toàn bộ cho Z; khách trả thêm **150.000 VND** qua `PAY-B` thành công. Túi Z đã bàn giao.
6. Cuối kỳ, khách giữ **1 bình X** và **1 túi Z**. Mọi khoản hoàn tiền đã thành công theo trạng thái hợp lệ; không còn store credit chưa dùng.

### 17.3. Câu hỏi

1. Tính **gross list goods**, discount ban đầu, **booked net goods** và số capture `PAY-A`.
2. Tính entitlement của `CXL-X-1` và `RET-X-1`. Sau cancel, return, exchange, mỗi line X/Y/Z còn bao nhiêu **quantity**?
3. Có bao nhiêu **raw refund callbacks**, bao nhiêu **refund IDs**, bao nhiêu refund thành công? Tổng cash refund thành công là bao nhiêu? Có tính `R-03 FAILED` không?
4. Giải thích xử lý túi Y → Z: return adjustment, credit issue/use và top-up capture là bao nhiêu? Có cash refund cho Y không?
5. Tính **final kept net merchandise value** theo booked goods và các adjustments.
6. Tính **successful captures**, **successful cash refunds** và **net gateway cash**. Kiểm hai vế **kept goods + shipping = net cash**.
7. Nếu nhận thêm request hoàn **30.000 VND** theo `RET-X-1` sau R-04, R-05 thành công, có được phép phát hành không? Vì sao chỉ kiểm tổng refund ≤ `PAY-A` là chưa đủ?
8. Tính **recognized goods revenue** theo chuỗi: bàn giao 2 bình X và 1 túi Y, nhận trả 1 bình X, nhận trả Y, bàn giao Z. Shipping revenue được ghi riêng bao nhiêu?
9. Nếu analyst cộng callback R-02 lặp và cả R-03 FAILED như hai khoản tiền hoàn thêm, total refunds và net cash bị sai bao nhiêu?
10. Nếu người khác trừ **store credit 500.000** như cash refund nhưng vẫn tính top-up `PAY-B`, số cash net sai còn bao nhiêu? Viết một câu sửa.
11. Viết **3–5 câu** kết luận cho trưởng nhóm: ba thước đo chính, lý do có nhiều refunds/payment và rủi ro cần kiểm trước khi báo doanh thu.

## 18. Lời giải và tự đối chiếu bài tập

### 18.1. Từ gross list đến net booked

```text
Gross list value:
  X: 3 × 300.000 =   900.000
  Y: 1 × 550.000 =   550.000
  Gross total     = 1.450.000 VND.

Discount allocated:
  X: 3 × 60.000 = 180.000
  Y: 1 × 50.000 =  50.000
  Discount total = 230.000 VND.

Booked net goods:
  1.450.000 − 230.000 = 1.220.000 VND.

Shipping customer fee: 20.000 VND.
Initial capture PAY-A:
  1.220.000 + 20.000 = 1.240.000 VND.
```

### 18.2. Quantity, cash claims và refund IDs

**Claim hủy X:**

\[
1\times240.000=240.000
=100.000+140.000\;\mathrm{VND}.
\]

**Claim trả X:**

\[
1\times240.000=240.000
=80.000+160.000\;\mathrm{VND}.
\]

**Túi Y trả để đổi:** `1×500.000=500.000` thành **store credit**, không phải cash refund.

| Line | Đặt | Hủy trước giao | Trả sau giao | Giữ cuối |
|:--|--:|--:|--:|--:|
| **X-1** | **3** | **1** | **1** | **1** |
| **Y-1** | **1** | **0** | **1** | **0** |
| **Z-1 (mua mới qua exchange)** | **1** | **0** | **0** | **1** |

Danh sách callback của refund:

```text
R-01 SUCCEEDED 100.000
R-02 SUCCEEDED 140.000
R-02 SUCCEEDED 140.000  <- retry webhook, không cộng.
R-03 FAILED     80.000  <- attempt, không chuyển tiền.
R-04 SUCCEEDED  80.000
R-05 SUCCEEDED 160.000

Raw callbacks = 6.
Distinct refund IDs = 5.
Successful refund IDs = 4.
Successful cash refund = 100.000+140.000+80.000+160.000
                       = 480.000 VND.
```

**Câu 4:** Y được chấp nhận trả **−500.000 net merchandise**, phát hành credit **500.000**, dùng credit **500.000** cho Z giá net **650.000**, capture thêm `PAY-B=150.000`. **Không có cash refund cho Y**.

### 18.3. Giá trị hàng cuối, cash và revenue

**Câu 5 — final net merchandise:**

\[
\begin{aligned}
\mathrm{NetGoods}
&=1.220.000-240.000-240.000-500.000+650.000\\
&=\boxed{890.000\ \mathrm{VND}}.
\end{aligned}
\]

Kiểm bằng những hàng còn giữ:

\[
1\ \mathrm{X}\times240.000
+1\ \mathrm{Z}\times650.000
=890.000\ \mathrm{VND}.
\]

**Câu 6 — net cash:**

```text
Captures:
  PAY-A = 1.240.000
  PAY-B =   150.000
  Total captures = 1.390.000 VND.

Successful cash refunds:
  Hủy X = 240.000
  Trả X = 240.000
  Total refunds = 480.000 VND.

Net gateway cash:
  1.390.000 − 480.000 = 910.000 VND.

Kept goods + shipping:
  890.000 + 20.000 = 910.000 VND. PASS.

Store credit:
  issued 500.000 − redeemed 500.000 = 0.
```

**Câu 7 — đề nghị hoàn thêm 30k theo RET-X-1:** claim trả một bình đã hoàn **80.000+160.000=240.000**, đúng bằng entitlement **240.000**; phát hành 30.000 nữa sẽ thành **270.000**, **vượt claim** nên phải chặn. Tổng refund của `PAY-A` có thể vẫn thấp hơn capture 1.240.000, nhưng **payment cap** không thay được **claim cap**.

**Câu 8 — recognized goods revenue:**

```text
Bàn giao 2 X và Y:
  2×240.000 + 500.000 = +980.000.

Trả 1 X:
  −240.000.

Trả Y đổi Z:
  −500.000.

Bàn giao Z:
  +650.000.

Recognized goods revenue cuối:
  980.000 −240.000 −500.000 +650.000
  = 890.000 VND.

Shipping revenue: +20.000.
Recognized total final: 910.000 VND.
```

**Câu 9 — lỗi cộng callback trùng và failed attempt:**

```text
Refund thực: 480.000 VND.
Đếm trùng R-02: +140.000 VND sai.
Đếm R-03 FAILED: +80.000 VND sai.

Refund bị báo sai:
  480.000 +140.000 +80.000 = 700.000 VND.

Net cash bị báo sai:
  1.390.000 − 700.000 = 690.000 VND.
Chênh so với đúng 910.000: thấp giả 220.000 VND.
```

**Câu 10 — sai vì trừ store credit như cash refund:**

\[
910.000-500.000=\boxed{410.000\ \mathrm{VND\ (sai)}}.
\]

**Sửa:** `500.000` là **credit nội bộ trả Y để thanh toán Z**, đã phản ánh trong merchandise return/new sale; không có `refund_id` gateway tương ứng nên **không trừ khỏi net cash**.

### 18.4. Mẫu kết luận cho trưởng nhóm

> “Đơn `O-2002` có booked net goods ban đầu **1.220.000 VND**; sau hủy một bình, trả một bình và đổi Y sang Z, giá trị hàng thực giữ cuối là **890.000 VND**, cộng shipping **20.000 VND**. Cổng thanh toán ghi **1.390.000 VND captures** và **480.000 VND refunds thành công** qua bốn refund ID thuộc một payment ban đầu, nên net cash **910.000 VND**; recognized revenue cuối cũng **910.000 VND** theo giả định bàn giao/trả của bài. Callback lặp R-02, attempt thất bại R-03 và store credit 500.000 VND phải được xử lý khác cash refund. Trước khi báo chính thức, cần kiểm line/unit caps, trạng thái gateway, discount allocation, revenue-recognition timing và source watermark.”

### 18.5. Python ngắn để người học kiểm phép tính bài tập

```python
# Dữ liệu bài tập O-2002, KHÔNG cộng với O-1001.
list_total = 3*300_000 + 550_000
discount = 3*60_000 + 50_000
booked_goods = list_total - discount
ship = 20_000
capture_A = booked_goods + ship

cancel_X = 240_000
return_X = 240_000
return_Y_credit = 500_000
new_Z_sale = 650_000
capture_B = new_Z_sale - return_Y_credit

successful_refunds = [
    ("R-01", 100_000),
    ("R-02", 140_000),
    ("R-04", 80_000),
    ("R-05", 160_000),
]
refund_sum = sum(v for _,v in successful_refunds)
final_goods = (
    booked_goods - cancel_X - return_X
    - return_Y_credit + new_Z_sale
)
captures = capture_A + capture_B
net_cash = captures - refund_sum
recognized_goods = (
    2*240_000 + 500_000  # Hai X + Y đã bàn giao.
    -240_000 -500_000    # X và Y nhận trả.
    +650_000             # Z được bàn giao.
)

assert (list_total,discount,booked_goods,capture_A) == (
    1_450_000,230_000,1_220_000,1_240_000
)
assert (cancel_X,return_X,return_Y_credit) == (
    240_000,240_000,500_000
)
assert (capture_B,refund_sum,final_goods) == (
    150_000,480_000,890_000
)
assert (captures,net_cash,recognized_goods+ship) == (
    1_390_000,910_000,910_000
)
assert final_goods+ship==net_cash
assert refund_sum +30_000 > cancel_X+return_X
assert (captures-(refund_sum+140_000+80_000)) == 690_000
assert net_cash-return_Y_credit==410_000  # Cách làm SAI.

print("Final goods VND:",final_goods)
print("Cash refunds VND:",refund_sum)
print("Net cash VND:",net_cash)
print("Recognized total VND:",recognized_goods+ship)
```

## 19. Checklist vận hành trước khi chốt doanh thu và hoàn tiền

- [ ] Mỗi metric có **grain** rõ: order, line, unit, claim, payment, refund, callback, credit hay revenue event.
- [ ] Đã chốt **order date, fulfillment date, return effective date, refund succeeded date và as-of**; không đồng nhất các mốc.
- [ ] Mỗi line có **ordered qty**, unit net price và discount allocation; không hoàn theo list price khi khách đã được giảm giá.
- [ ] Cancellation trước giao được phân biệt với return sau giao và exchange return; không xử lý cùng unit hai lần.
- [ ] Tổng cancelled+returned không vượt ordered; return qty không vượt delivered qty theo chính sách.
- [ ] Một replacement line có khóa mới và **liên kết exchange_id** với line cũ để tránh đếm đơn mới giả.
- [ ] Các claims có approved entitlement và settlement method **CASH/CREDIT** riêng; refund không vượt approved per claim.
- [ ] Một payment có thể có nhiều refund; **không dedup theo payment_id hoặc order_id**.
- [ ] Một refund có thể có nhiều webhook; chống đếm trùng theo refund identity và state version đáng tin.
- [ ] Refund `FAILED`/`PENDING` không được cộng vào cash outflow đã thực hiện; giữ liability và aging riêng khi cần.
- [ ] Có **idempotency key** khi retry và reservation/locking nguyên tử để chặn hai refund đồng thời vượt cap.
- [ ] Tổng refunds thành công theo payment không vượt số capture hợp lệ (có kiểm pending reservation và chargeback policy).
- [ ] Store credit issuance/redemption được ghi vào ledger riêng; **không** coi issuance là cash refund hoặc sale revenue.
- [ ] Cash top-up của đổi hàng là **payment capture mới** có khóa, không lẫn revenue sale của replacement line.
- [ ] Có raw event immutable và canonical state version để tái lập snapshot, nhận diện callback muộn và correction.
- [ ] Net sales từ **giá trị hàng được giữ**, tách discount, shipping, fee và tax theo metric contract.
- [ ] Recognized revenue theo **chuyển giao quyền kiểm soát/nghĩa vụ thực hiện** theo chính sách được duyệt, không mặc định là `order_total` hoặc `captured_cash`.
- [ ] Payment/claims/revenue đã được aggregate **theo đúng grain trước join**, ngăn many-to-many duplication.
- [ ] Có kiểm đối soát theo **claim, payment, order, line và snapshot**; chênh được phân loại và giải thích.
- [ ] Tiền đa currency có mã tiền và rounding/FX policy; không cộng USD/JPY trước quy đổi hoặc dùng VND báo cáo để kiểm cap native currency.
- [ ] Refund, exchange, shipping, processor fees và return handling costs được phân biệt khi phân tích **contribution/profit**.
- [ ] Dashboard có trạng thái **FINAL/PROVISIONAL/DATA_ISSUE**, watermark và quy trình restatement nếu event đến muộn.
- [ ] Report giữ **số gốc, dấu của adjustment, mã giao dịch, version, chính sách và câu lệnh kiểm toán** để tái chạy.

**Ghi nhớ:** Một order có thể có **hủy một phần**, **trả một phần**, **đổi sang mặt hàng khác** và **nhiều lần hoàn tiền thành công cho cùng payment**. Phải tách **quantity/line entitlement**, **claim**, **refund gateway**, **store credit**, **fulfillment** và **recognized revenue**; chỉ sau đó mới đối soát. Trong ví dụ `O-1001`, net goods cuối là **1.350.000 VND**, shipping **30.000 VND**, captures **2.010.000 VND**, cash refunds thành công **630.000 VND** và net cash **1.380.000 VND**. Callback refund trùng, attempt thất bại hay credit đổi hàng **không** làm tăng số tiền hoàn thực tế. Đó là cách DATA_ANALYTICS biến lịch sử giao dịch phức tạp thành **số liệu bán hàng/doanh thu đúng mẫu số, đúng trạng thái, đúng thời điểm và có thể kiểm toán**.


