# Financial data — nhận diện, phân loại và tối thiểu hóa dữ liệu tài chính

**Financial data (dữ liệu tài chính)** là thông tin phản ánh **tiền, công cụ thanh toán, tài khoản, giao dịch, số dư, nghĩa vụ tài chính, doanh thu, chi phí hoặc hoạt động kế toán** của cá nhân và tổ chức. Một phần dữ liệu này có thể trực tiếp nhận diện cá nhân, một phần chứa bí mật kinh doanh, một phần đã được công bố hợp lệ; do đó **Financial data là nhóm nội dung, không tự động là một mức phân loại bảo mật duy nhất**.

Bài thuộc chương **Nhóm dữ liệu** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Mục tiêu là giúp người học nhận diện dữ liệu tài chính trong **data inventory và data map**, xác định mức nhạy cảm và mục đích, thiết kế thu thập/chia sẻ tối thiểu, áp dụng masking và bảo vệ tại API, database, log, backup, báo cáo, môi trường kiểm thử, đồng thời thiết lập retention và xóa dữ liệu phù hợp với vòng đời.

> **Nguyên tắc:** Chỉ xử lý **dữ liệu tài chính thực sự cần cho mục đích đã xác định**, với độ chi tiết tối thiểu và biện pháp kiểm soát tương ứng. Không đánh đồng việc dữ liệu được mã hóa hoặc thuộc hệ thống tài chính với việc được phép thu thập, lưu giữ hay chia sẻ vô hạn.

## 1. Phạm vi Financial data trong một hệ thống

Dữ liệu tài chính không chỉ là số thẻ thanh toán. Các hệ thống thương mại điện tử, ngân hàng, kế toán, nhân sự, thanh toán, bảo hiểm và phân tích thường xử lý nhiều loại thông tin liên quan tiền bạc.

| Nhóm dữ liệu | Ví dụ trường/tập dữ liệu | Rủi ro cần lưu ý |
| --- | --- | --- |
| **Phương tiện thanh toán** | Mã tham chiếu thanh toán, token nhà cung cấp, một phần thông tin thẻ được phép hiển thị. | Lộ phương tiện thanh toán, gian lận, mở rộng phạm vi kiểm soát theo chuẩn ngành. |
| **Thông tin tài khoản thanh toán** | Số tài khoản ngân hàng, tên người thụ hưởng, thông tin ngân hàng nhận. | Chuyển tiền sai đối tượng, gian lận, lộ thông tin cá nhân. |
| **Giao dịch** | Mã giao dịch, số tiền, tiền tệ, trạng thái, thời điểm, hoàn tiền. | Xuyên tạc giao dịch, truy vết hành vi tài chính của cá nhân. |
| **Số dư và hạn mức** | Số dư ví, dư nợ, hạn mức, tài sản, nghĩa vụ phải trả. | Tổn thất tài chính, suy luận tình hình tài chính. |
| **Kế toán và chứng từ** | Sổ cái, hóa đơn, phiếu thu/chi, bút toán, thông tin thuế. | Sửa sai chứng từ, lộ hoạt động kinh doanh, thiếu bằng chứng đối soát. |
| **Lương và phúc lợi** | Lương, thưởng, khoản khấu trừ, tài khoản nhận lương. | Tiết lộ dữ liệu nhân sự và thông tin cá nhân nhạy cảm theo bối cảnh. |
| **Đánh giá rủi ro tài chính** | Điểm gian lận, kết quả xác minh, lịch sử thanh toán, kết luận tín dụng. | Phân biệt đối xử hoặc quyết định sai; khả năng suy luận và liên kết danh tính. |
| **Báo cáo và chỉ số tổng hợp** | Tổng doanh thu ngày, chi phí theo nhóm, số giao dịch. | Rò rỉ bí mật kinh doanh hoặc tái nhận diện nếu nhóm quá nhỏ. |
| **Thông tin tài chính đã công bố** | Báo cáo tài chính công bố hợp lệ, bảng phí/giá công khai. | Thường ít yêu cầu bí mật với bản công bố, nhưng vẫn phải bảo vệ tính toàn vẹn và đúng phiên bản. |

Một trường có thể mang **nhiều nhãn nội dung**. Ví dụ `employee_salary` vừa là Financial data vừa là dữ liệu nhân sự và dữ liệu cá nhân; `supplier_bank_account` là thông tin tài chính của tổ chức hoặc cá nhân tùy chủ tài khoản.

**Phạm vi luật và chuẩn chuyên ngành** phải đánh giá theo loại hoạt động: dữ liệu thẻ thanh toán có thể nằm trong phạm vi kiểm soát của PCI DSS khi đáp ứng các điều kiện áp dụng; hồ sơ giao dịch, kế toán, ngân hàng, thuế hoặc dữ liệu cá nhân có thể chịu quy định khác. Không có một thời hạn retention hoặc một mức nhạy cảm chung cho mọi Financial data.

## 2. Phân biệt Financial data, personal data và mức phân loại bảo mật

Ba câu hỏi khác nhau:

1. **Data category:** Đây là dữ liệu nói về điều gì? — Ví dụ *financial*, *identity*, *health* hoặc *transactional*.
2. **Classification level:** Nếu dữ liệu bị lộ, sửa hoặc mất khả dụng thì hậu quả ra sao? — Ví dụ theo chính sách tổ chức: Public, Internal, Confidential, Restricted.
3. **Purpose and basis:** Vì sao được xử lý, ai cần và có điều kiện pháp lý nào áp dụng?

| Tài sản | Nhóm nội dung | Mức phân loại minh họa | Lập luận |
| --- | --- | --- | --- |
| Giá niêm yết trên website đã phê duyệt | Financial/commercial | Public cho **bản đã công bố** | Khách cần thấy mức giá đang áp dụng. |
| Báo cáo doanh thu chưa công bố | Financial/business | Confidential | Tiết lộ có thể ảnh hưởng kế hoạch và cạnh tranh. |
| Tài khoản nhận lương của nhân viên | Financial + personal + HR | Restricted hoặc mức tương ứng chính sách | Tiết lộ có thể gây gian lận và ảnh hưởng quyền riêng tư. |
| Tổng số giao dịch trong ngày của toàn hệ thống | Financial/aggregate | Internal hoặc Public sau review | Cần xét quyền công bố, quy mô nhóm và rủi ro suy luận. |
| Token thanh toán do nhà cung cấp cấp | Financial/payment reference | Theo khả năng sử dụng và liên kết | Token không phải tự động an toàn; có thể cho phép thực hiện hành động tài chính. |
| Khóa truy cập cổng thanh toán | Secret/credential trong luồng tài chính | Restricted | Là bí mật xác thực, không chỉ là trường Financial data thông thường. |

**Không suy mức phân loại từ tên trường đơn lẻ.** `amount` trong bảng giá công khai có thể Public, nhưng `amount` của giao dịch liên kết với `customer_id`, thời điểm và nơi mua có thể thể hiện lịch sử tài chính cá nhân.

### Đánh giá tác động theo ba chiều

- **Confidentiality:** Nếu người không được phép đọc, họ có thể suy ra tiền lương, lịch sử chi tiêu, số dư, thông tin tài khoản hoặc bí mật kinh doanh không?
- **Integrity:** Nếu bị sửa số tiền, tài khoản nhận, trạng thái hoàn tiền hoặc bút toán, có thể thất thoát tiền, sai sổ sách và chứng từ không?
- **Availability:** Nếu không đọc được dữ liệu giao dịch và đối soát, hoạt động thanh toán, hoàn tiền, phát lương hoặc báo cáo bắt buộc có bị ngừng không?

Financial data thường đặc biệt đòi hỏi **độ chính xác, khả năng đối soát và bảo vệ chống sửa đổi trái phép**. Tuy nhiên, việc gắn mức High/Restricted phải dựa vào tiêu chí tổ chức và rủi ro của **tập dữ liệu cụ thể**.

## 3. Nhận diện dữ liệu tài chính trực tiếp và gián tiếp

Không phải mọi thông tin tài chính đều hiển thị dưới dạng “số tiền”.

| Dạng | Ví dụ | Câu hỏi kiểm kê |
| --- | --- | --- |
| **Trực tiếp** | Số tài khoản, số tiền thanh toán, số dư, mã bút toán. | Trường có thể dùng để chuyển tiền hoặc suy ra tài sản, giao dịch không? |
| **Định danh liên kết** | `payment_id`, `customer_id`, `merchant_id`, `payout_reference`. | Có thể liên kết với tài khoản và giao dịch tại hệ thống khác không? |
| **Dữ liệu suy luận** | Điểm rủi ro, nhóm khả năng chi trả, dự đoán thu nhập. | Có thể tiết lộ thông tin về tình hình tài chính hoặc dẫn đến quyết định ảnh hưởng cá nhân không? |
| **Dẫn xuất/tổng hợp** | Doanh thu theo khu vực, nhóm khách hàng, kỳ lương. | Nhóm có quá nhỏ hoặc có thể kết hợp nguồn khác để suy ra cá nhân/doanh nghiệp không? |
| **Chứng cứ kỹ thuật** | Log callback thanh toán, nội dung lỗi PSP, file đối soát. | Có vô tình giữ PAN, tài khoản, thông tin nhận dạng hoặc token nhạy cảm không? |

Khi một token hoặc ID được liên kết với tài khoản thanh toán, nên đánh giá nó theo **khả năng sử dụng, quyền truy cập và khả năng tra ngược**, không tự xem là phi nhạy cảm chỉ vì không giống số thẻ hay số tài khoản.

## 4. Điều gì làm dữ liệu tài chính trở nên nhạy cảm?

Có thể dùng các yếu tố sau khi quyết định mức phân loại và kiểm soát:

- **Khả năng chuyển tiền hoặc truy cập tài sản:** thông tin có thể tạo lệnh chi trả, xác thực thanh toán, thay đổi người thụ hưởng hoặc truy cập tài khoản không?
- **Khả năng nhận diện và theo dõi:** có liên kết được giao dịch, thời gian và số tiền với một người không?
- **Độ lớn và tác động nếu sửa sai:** thay đổi số tiền hoặc chi tiết ngân hàng có thể gây thiệt hại lớn không?
- **Độ hiếm/khả năng suy luận:** một dòng báo cáo tổng hợp có làm lộ tình hình của một khách hàng, chi nhánh hoặc nhà cung cấp không?
- **Tình trạng công bố:** báo cáo đã được công bố chính thức hay vẫn là bản nháp?
- **Khả năng khôi phục:** có nguồn đối soát độc lập, audit trail đáng tin cậy hoặc backup phục hồi không?
- **Yêu cầu pháp lý/hợp đồng/chuẩn ngành:** có quy định về bảo vệ, lưu trữ hoặc xử lý loại dữ liệu cụ thể không?

Một tổ chức có thể dùng ma trận tác động theo Confidentiality–Integrity–Availability, đồng thời gắn nhãn nhóm Financial. Hai lớp metadata này nên bổ sung cho nhau trong data inventory.

## 5. Data inventory tối thiểu cho Financial data

Mỗi tập hoặc trường tài chính quan trọng nên có **chủ sở hữu, mục đích, nơi xuất hiện, phân loại, người nhận và vòng đời**.

| Thuộc tính inventory | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| `asset_id` | Tài sản dữ liệu nào? | `payments_transactions` |
| `data_category` | Nhóm dữ liệu? | `financial.transaction` |
| `fields` | Trường thực sự được xử lý? | Mã đơn, mã tham chiếu PSP, số tiền, tiền tệ, trạng thái. |
| `source` | Dữ liệu đến từ đâu? | Order Service, PSP webhook đã xác minh. |
| `business_purpose` | Mục đích cụ thể? | Xác nhận đã thanh toán và xử lý hoàn tiền. |
| `classification` | Mức bảo vệ được duyệt? | Confidential theo chính sách ví dụ. |
| `personal_data_linkage` | Có liên kết với cá nhân không? | `order_id` có thể tra hồ sơ khách ở nguồn. |
| `data_owner` | Ai chịu trách nhiệm sử dụng và retention? | Finance Operations. |
| `technical_owner` | Ai bảo vệ/triển khai? | Payments Platform. |
| `authorized_recipients` | Hệ thống/đối tác nào cần nhận? | PSP, ledger, nhóm đối soát theo quyền. |
| `copies_and_flows` | Có ở DB, event, log, warehouse, backup, export? | Payment DB → ledger → report. |
| `retention` | Giữ tới khi nào, theo mục đích/nghĩa vụ nào? | Theo chính sách và nghĩa vụ giao dịch/chứng từ. |
| `deletion_or_restriction` | Xóa, rút gọn hoặc hạn chế sử dụng ra sao? | Workflow theo từng loại tài liệu và bản sao. |
| `evidence` | Bằng chứng cho quyết định? | Schema, review, hợp đồng PSP, record chính sách. |

**Không đưa số thẻ, số tài khoản thật hoặc dữ liệu nhạy cảm vào file inventory**. Inventory ghi loại/trường, nguồn và tham chiếu được quản lý; bản chứng cứ có dữ liệu thật phải có quyền và thời hạn riêng.

### Ví dụ metadata inventory

```yaml
asset_id: checkout_payment_transactions
category_tags:
  - financial
  - transaction
classification: CONFIDENTIAL
business_owner: finance_operations
technical_owner: payments_platform
purpose:
  - "Xác nhận tiền cho đơn đã đặt"
  - "Đối soát, hoàn tiền và xử lý tranh chấp khi cần"
fields:
  - order_id
  - provider_payment_ref
  - amount_minor
  - currency
  - payment_status
  - recorded_at
excluded_from_storage:
  - raw_card_pan
  - card_security_code
  - provider_secret_key
data_flows:
  - payment_provider_webhook
  - accounting_ledger
retention_rule: "Theo chính sách và nghĩa vụ áp dụng cho từng loại giao dịch"
deletion_rule: "Phân biệt dữ liệu hoạt động, bằng chứng cần giữ và bản sao"
review_triggers:
  - new_payment_provider
  - schema_change
  - new_analytics_purpose
  - retention_policy_change
```

Đây là **mẫu hồ sơ thiết kế**, không phải cấu hình có hiệu lực pháp lý hoặc cơ chế kỹ thuật tự động. Giá trị phân loại và retention phải được owner phê duyệt theo hệ thống thật.

## 6. Data minimization: chỉ thu những gì luồng tài chính cần

Một hệ thống thanh toán thường có nhiều **mục đích độc lập**: tạo yêu cầu thanh toán, xác nhận kết quả, ghi sổ, hoàn tiền, xử lý tranh chấp, phát hiện gian lận, hỗ trợ khách và báo cáo. Mỗi mục đích nên có **tập trường tối thiểu riêng**.

| Mục đích | Dữ liệu có thể cần | Dữ liệu không mặc nhiên cần |
| --- | --- | --- |
| Tạo yêu cầu thanh toán đơn hàng | ID đơn, số tiền do server tính, tiền tệ, mã tham chiếu khách/merchant khi cần. | Toàn bộ hồ sơ khách, dữ liệu thẻ gốc nếu PSP có thể thu trực tiếp. |
| Xác nhận trạng thái thanh toán | Mã giao dịch PSP, trạng thái đã xác minh, số tiền, tiền tệ. | Toàn bộ nội dung thẻ hoặc profile giao dịch thô. |
| Ghi nhận vào sổ cái | Mã bút toán, tài khoản hạch toán phù hợp, giá trị, tiền tệ, nguồn tham chiếu. | Email và địa chỉ khách nếu không cần cho ghi sổ. |
| Hoàn tiền | Mã giao dịch gốc, số tiền hợp lệ, trạng thái, tham chiếu hoàn tiền. | Số thẻ gốc nếu PSP hỗ trợ refund theo reference. |
| Đối soát với PSP/ngân hàng | Tham chiếu, số tiền, phí, kỳ đối soát, kết quả. | Payload thanh toán đầy đủ nếu có thể đối soát bằng ID. |
| Báo cáo doanh thu | Kỳ báo cáo, tổng tiền, đơn vị tiền tệ, số giao dịch. | Chi tiết định danh của từng khách khi chỉ cần số liệu tổng. |
| Hỗ trợ khách | Mã đơn, trạng thái liên quan, thông tin xác minh vừa đủ. | Toàn bộ số thẻ, thông tin của khách khác, log hệ thống không liên quan. |

**Tối thiểu hóa không phải cắt bỏ dữ liệu cần cho độ chính xác kế toán.** Trường `currency`, cách biểu diễn số tiền, khóa giao dịch, trạng thái và thông tin để tránh xử lý trùng có thể rất quan trọng. Việc bỏ chúng vì muốn ít byte hơn có thể gây sai lệch tài chính nghiêm trọng.

### Thu thập đúng thời điểm

Thông tin ngân hàng thụ hưởng có thể chỉ cần khi thực hiện **payout**. Đừng hỏi tài khoản nhận tiền từ mọi người dùng ngay khi tạo tài khoản nếu chưa có nhu cầu chi trả rõ ràng. Khi phát sinh yêu cầu mới, phải kiểm tra lại mục đích, cơ sở/điều kiện xử lý áp dụng, trường cần thiết, bên nhận và thời hạn.

## 7. Ví dụ kiến trúc: thanh toán qua nhà cung cấp (PSP)

**Payment Service Provider (PSP)** có thể cung cấp trang thanh toán được lưu trữ hoặc thành phần nhập dữ liệu thẻ, nhờ đó ứng dụng thương mại không trực tiếp nhận số thẻ đầy đủ và mã bảo mật thẻ.

```mermaid
flowchart LR
    U["Người mua"] --> O["Checkout / Order Service"]
    O --> A["Payment API: yêu cầu thanh toán tối thiểu"]
    A --> P["PSP: trang/SDK thanh toán được kiểm soát"]
    U --> P
    P --> W["Webhook trạng thái có xác minh"]
    W --> A
    A --> DB[("Payment DB: tham chiếu, tiền, trạng thái")]
    A --> L["Ledger / đối soát"]
    A --> E["Event: trạng thái tối thiểu"]
    A --> G[("Log: mã yêu cầu, mã lỗi, độ trễ")]
    L --> R[("Báo cáo tổng hợp")]
    DB --> B[("Backup theo chính sách")]
```

Đường đi này giúp **giảm khả năng dữ liệu thẻ gốc xuất hiện trong máy chủ ứng dụng**, nhưng **không tự động loại toàn bộ nghĩa vụ PCI DSS**. Phạm vi kiểm soát còn phụ thuộc cách tích hợp, khả năng trang/SDK bị sửa, hệ thống liên quan, hợp đồng và yêu cầu chuẩn đang áp dụng.

### Trách nhiệm từng ranh giới

1. **Frontend/checkout:** không log số thẻ, CVV/CVC hay dữ liệu nhạy cảm; sử dụng thành phần PSP theo tài liệu được duyệt.
2. **Order Service:** tính lại **số tiền và tiền tệ ở server**, không tin số tiền do trình duyệt tự gửi.
3. **PSP:** xử lý các chi tiết phương tiện thanh toán mà PSP thực sự được giao quản lý; đánh giá nhà cung cấp và phạm vi trách nhiệm.
4. **Webhook receiver:** xác minh tính xác thực và tính mới/replay theo cơ chế chính thức của nhà cung cấp; không chỉ tin JSON do client gửi.
5. **Payment DB:** lưu trạng thái, tham chiếu và dữ liệu giao dịch cần thiết, không mặc định sao chép payload thô của PSP.
6. **Ledger/Accounting:** ghi nhận bút toán có thể đối soát, phân quyền và chống sửa đổi không kiểm soát.
7. **Log/Monitoring:** chỉ giữ thông tin chẩn đoán được duyệt, không ghi secret hoặc toàn bộ request body.
8. **Backup/Recovery:** bảo vệ và kiểm thử khôi phục các bản ghi cần giữ, không coi backup là ngoại lệ vô hạn với retention.

## 8. Hợp đồng API tối giản và kiểm soát độ chính xác

Một API bắt đầu thanh toán có thể chỉ cần **mã đơn** và khóa chống thực hiện lặp, thay vì nhận số tiền, thông tin người mua hoặc thẻ từ client:

```http
POST /payments/intents
Content-Type: application/json
Idempotency-Key: checkout-order-982-attempt-01

{
  "order_id": "ord_982"
}
```

Server tra trạng thái đơn và **tự tính tổng tiền**, sau đó tạo yêu cầu PSP theo cấu hình hợp lệ. Phản hồi có thể là:

```json
{
  "payment_intent_ref": "pi_7ce0",
  "status": "PENDING_CUSTOMER_ACTION",
  "next_action": "REDIRECT_TO_PROVIDER"
}
```

Nếu ứng dụng trả URL để điều hướng, URL phải xuất phát từ luồng tin cậy, có kiểm soát redirect và thời hạn; tránh hiển thị token dùng một lần trong log, analytics hoặc kênh không cần thiết.

### Một JSON Schema minh họa

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["order_id"],
  "properties": {
    "order_id": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    }
  }
}
```

Khi server thực sự **áp dụng schema**, request chứa `card_pan`, `card_cvv`, `customer_bank_account` hoặc thông tin dư ngoài hợp đồng sẽ bị từ chối; không ghi chúng vào error log. Cần có cơ chế xác thực và xác minh người gọi được phép thanh toán cho đơn cụ thể; schema một mình không giải quyết authorization.

### Lưu tiền ở đơn vị chính xác

Trong hệ thống tài chính, nên xác định mô hình **độ chính xác tiền tệ và làm tròn** thống nhất. Nhiều API chọn `amount_minor` nguyên theo đơn vị nhỏ nhất của tiền tệ, hoặc kiểu `DECIMAL` có precision/scale phù hợp, thay vì sử dụng phép tính `float` không kiểm soát.

Ví dụ bản ghi nội bộ:

```json
{
  "order_id": "ord_982",
  "provider_payment_ref": "pay_x22",
  "amount_minor": 250000,
  "currency": "VND",
  "payment_status": "CAPTURED",
  "recorded_at": "2026-11-30T07:00:00Z"
}
```

Quy ước `amount_minor` phải được định nghĩa theo **tiền tệ cụ thể**, đặc biệt vì không phải mọi tiền tệ đều có số chữ số thập phân giống nhau. Đừng tự suy đơn vị qua tên trường. Một amount lớn có thể cần kiểu số đủ phạm vi và logic tránh tràn.

### Webhook và idempotency

Webhook trạng thái thanh toán là **đầu vào không đáng tin cậy cho tới khi được xác minh**. Trong thiết kế:

- Kiểm chứng chữ ký/xác thực theo hướng dẫn PSP; quản lý và luân chuyển khóa.
- Đối chiếu mã đơn, merchant, tham chiếu, số tiền và currency với yêu cầu server đã tạo.
- Xử lý event trùng, đến muộn hoặc sai thứ tự bằng khóa duy nhất và trạng thái hợp lệ.
- Không đổi trạng thái `PAID` chỉ vì client nói “đã thanh toán”; xác minh kết quả từ nguồn tin cậy.
- Bảo vệ log lỗi webhook, DLQ và retry khỏi dữ liệu nhạy cảm ngoài mục đích.

**Ví dụ:** một webhook `CAPTURED` được gửi lại hai lần không được khiến hệ thống giao hàng hai lần hoặc cộng doanh thu hai lần. Tối thiểu hóa dữ liệu **phải đi cùng bảo vệ tính toàn vẹn giao dịch**.

## 9. Dữ liệu thẻ và ranh giới PCI DSS

Nếu hệ thống xử lý dữ liệu thẻ thuộc phạm vi áp dụng, cần xác định **các thành phần trong môi trường dữ liệu chủ thẻ, cách tích hợp PSP và trách nhiệm theo PCI DSS**. Các khái niệm cơ bản:

| Khái niệm | Ví dụ | Nguyên tắc thiết kế |
| --- | --- | --- |
| **PAN** (Primary Account Number) | Số tài khoản thẻ thanh toán. | Tránh thu/giữ nếu không cần; kiểm soát nghiêm ngặt nếu đi vào hệ thống. |
| **Cardholder data** | PAN cùng một số thông tin liên quan trong phạm vi chuẩn. | Phân loại, bảo vệ khi lưu/truyền, kiểm soát truy cập theo chuẩn áp dụng. |
| **Sensitive authentication data** | Mã xác minh thẻ (CVV/CVC), dữ liệu track/chip tương ứng, PIN/PIN block. | Theo yêu cầu PCI DSS, không lưu sau ủy quyền, kể cả ở dạng mã hóa; kiểm tra chi tiết ngoại lệ/phạm vi được quy định. |
| **PSP token/payment reference** | Mã tham chiếu được PSP cấp. | Đánh giá token có thể làm gì, khả năng liên kết và quyền gọi PSP; không tự coi là dữ liệu Public. |
| **Masked PAN/display** | Hiển thị một phần số thẻ theo chính sách. | Chỉ hiển thị phần cần cho nhận diện giao dịch; mask UI không có nghĩa bản gốc đã bị loại khỏi server. |

Nên ưu tiên **hosted checkout, tokenization hoặc mô hình PSP được duyệt** khi phù hợp nghiệp vụ. Không xây kho lưu số thẻ đầy đủ chỉ vì muốn tự chủ giao diện. Ngay cả khi dùng PSP, phải bảo vệ trang thanh toán, cấu hình script, endpoint, tài khoản quản trị và dữ liệu giao dịch còn lưu.

Không nên đưa PAN/CVV thật vào tài liệu, source code, fixture, log hoặc bug report. Với kiểm thử, dùng tài khoản và phương thức test **do PSP cung cấp** ở môi trường sandbox; không dùng thẻ thanh toán thật.

**Lưu ý chuẩn:** yêu cầu PCI DSS phụ thuộc phiên bản, mô hình xử lý và đánh giá phạm vi cụ thể. Tài liệu học tập này không thay thế hướng dẫn chính thức từ PCI Security Standards Council và tổ chức đánh giá có thẩm quyền.

## 10. Bảo vệ dữ liệu tài chính tại nơi lưu và trong truy cập

### Phân quyền theo nhiệm vụ

| Vai trò/tác vụ | Thông tin cần thấy | Không nên tự động thấy |
| --- | --- | --- |
| Khách xem đơn của mình | Trạng thái, số tiền, loại thanh toán được phép hiển thị, mã tham chiếu phù hợp. | Dữ liệu của người khác, PAN đầy đủ, secret PSP. |
| Nhân viên hỗ trợ | Trạng thái giao dịch và tham chiếu tra cứu phù hợp. | Dữ liệu thẻ gốc, toàn bộ hồ sơ tín dụng/tiền lương. |
| Kế toán đối soát | Mã giao dịch, số tiền, phí, kỳ, bút toán. | Mật khẩu, token bí mật, dữ liệu hồ sơ không liên quan. |
| Bộ phận hoàn tiền | Giao dịch gốc, trạng thái đủ điều kiện, giới hạn và thao tác được phép. | Quyền sửa toàn bộ sổ cái hoặc thay tài khoản nhận không kiểm soát. |
| Kỹ sư vận hành | Metadata, chỉ số, request ID và thông tin lỗi. | Mặc định tải toàn bộ dữ liệu giao dịch production. |
| Nhân viên phân tích | Dữ liệu tổng hợp hoặc tập trường đã được phê duyệt. | Mặc định truy vấn trực tiếp tài khoản/người thụ hưởng từng cá nhân. |

Áp dụng **least privilege** theo trường, tài sản, mục đích và thao tác. Có thể tách nhiệm vụ tạo–duyệt lệnh chi trả, yêu cầu xác thực mạnh cho hành động nhạy cảm, ghi audit thay đổi thụ hưởng và quản lý quyền khẩn cấp có giới hạn.

### Bảo vệ dữ liệu tại rest và transit

- Mã hóa kênh truyền phù hợp; tránh để bí mật trong query string, URL, message lỗi hoặc referrer.
- Mã hóa dữ liệu khi lưu theo chính sách và khả năng nền tảng; key management phải có phân quyền, giám sát và khả năng khôi phục.
- Tokenization khi bên nhận chỉ cần mã tham chiếu; bảo vệ token vault hoặc quyền gọi PSP.
- Tách thông tin định danh trực tiếp khỏi tập phân tích nếu có thể; vẫn đánh giá khả năng nối lại qua `customer_id`, `account_ref`.
- Giám sát truy cập bất thường và hành động thay đổi tài khoản thụ hưởng, payout, hoàn tiền.

**Mã hóa và tokenization không tạo ra mục đích hợp pháp**, không tự làm dữ liệu ẩn danh và không thay thế retention/xóa. Nếu dữ liệu không cần thiết, phương án tốt nhất thường là **không tạo hoặc không sao chép nó**.

## 11. Masking và redaction: hiển thị vừa đủ

**Masking** làm giảm thông tin nhìn thấy ở giao diện hoặc báo cáo; **redaction** loại dữ liệu nhạy cảm khỏi một nội dung như log, trace, file xuất. Cả hai phải đúng **ranh giới kỹ thuật**.

| Điểm tiếp xúc | Cách xử lý đề xuất | Cảnh báo |
| --- | --- | --- |
| Giao diện lịch sử thanh toán | Chỉ hiển thị loại phương thức, tham chiếu và phần được phép nhận diện. | Không gửi số thẻ đầy đủ rồi che bằng CSS. |
| Màn hình hỗ trợ | Dùng mã giao dịch, kết quả và thông tin xác minh tối thiểu. | Không để nhân viên truy xuất toàn bộ hồ sơ chỉ vì có tài khoản hỗ trợ. |
| API response | DTO projection theo nghiệp vụ; field allowlist. | Không trả entity nội bộ nguyên vẹn. |
| Application log | `request_id`, tên thao tác, mã lỗi, trạng thái và độ trễ. | Không log PAN, CVV, token, tài khoản nhận, payload webhook đầy đủ. |
| Trace/APM | Nhãn kỹ thuật không nhạy cảm, mã tương quan đã kiểm soát. | Header và exception message có thể tiết lộ dữ liệu. |
| Data export | Chỉ trường được duyệt, có hạn dùng và quyền tải. | CSV/Excel dễ lan ra email hoặc máy cá nhân. |
| Screenshot/bug report | Dữ liệu giả hoặc ảnh đã che đầy đủ trước khi chia sẻ. | Metadata, lịch sử phiên bản và comment có thể giữ bản gốc. |

Ví dụ log **không phù hợp**:

```text
PAYMENT_DEBUG request_body={...card_number, cvv, billing_address...}
```

Ví dụ log cấu trúc an toàn hơn cho mục đích vận hành:

```json
{
  "event": "payment_provider_callback_processed",
  "request_id": "req_38f9",
  "provider_event_ref": "evt_7a10",
  "outcome": "accepted",
  "latency_ms": 64
}
```

Ngay cả `provider_event_ref` cũng là dữ liệu có thể liên kết, nên cần giới hạn quyền, mục đích, độ chi tiết và retention log. Không nên dùng log toàn bộ payload trong thời gian dài để thay cho việc thiết kế audit có cấu trúc.

## 12. Dữ liệu tài chính trên queue, analytics, file export và đối tác

Một giao dịch có thể tạo nhiều **bản sao dữ liệu**:

```mermaid
flowchart TB
    P["PSP / nguồn giao dịch"] --> S["Payments Service"]
    S --> DB[("Payments DB")]
    S --> Q["Event/Queue trạng thái"]
    Q --> F[("Finance Ledger")]
    F --> D[("Đối soát và báo cáo")]
    S --> L[("Logs / traces")]
    DB --> B[("Backup")]
    D --> X["Export có kiểm soát"]
    D --> A[("Analytics tổng hợp")]
```

Với mỗi mũi tên, phải trả lời **trường gì, cho mục đích nào, bên nhận nào, ở đâu và bao lâu**.

### Event/queue

Consumer thống kê số giao dịch không cần toàn bộ `billing_profile`. Một event có thể gồm:

```json
{
  "event_id": "evt_41d",
  "payment_ref": "pay_x22",
  "order_ref": "ord_982",
  "event_type": "payment_captured",
  "amount_minor": 250000,
  "currency": "VND",
  "occurred_at": "2026-11-30T07:00:00Z"
}
```

Không mặc nhiên mọi consumer cần cả `amount_minor` và `order_ref`; có thể phát sự kiện khác theo mục đích. Phải kiểm soát **retention broker, retry, dead-letter queue, archive và replay**, bởi một thông điệp có thể tồn tại lâu hơn dự kiến.

### Đối tác và chuyển dữ liệu

Khi gửi dữ liệu cho ngân hàng, PSP, dịch vụ kế toán hoặc bên đối soát, cần ghi:

- Loại dữ liệu và tập trường thực sự cần theo hợp đồng/chức năng.
- Vai trò, trách nhiệm, địa điểm xử lý, bên xử lý tiếp và điều kiện bảo mật.
- Kiểm soát vận chuyển, xác thực, chữ ký và quyền thao tác.
- Retention và quy trình sửa/xóa/hạn chế sử dụng ở nơi nhận.
- Cách xử lý sự cố, tranh chấp và yêu cầu truy xuất dữ liệu hợp lệ.

Hệ thống đối tác **có thể chấp nhận nhiều trường** không có nghĩa bên gửi được phép hoặc cần gửi tất cả.

### Analytics và reporting

Báo cáo doanh thu theo ngày có thể tạo từ dữ liệu giao dịch bằng phép tổng hợp:

```sql
SELECT
    CAST(captured_at AS DATE) AS report_date,
    currency,
    COUNT(*) AS captured_payment_count,
    SUM(amount_minor) AS captured_amount_minor
FROM payments
WHERE status = 'CAPTURED'
GROUP BY CAST(captured_at AS DATE), currency;
```

Đây chỉ là ví dụ. Hệ thống thực phải xử lý đúng hoàn tiền, chargeback, điều chỉnh, ghi nhận doanh thu và múi giờ; không đồng nhất tổng tiền capture với doanh thu kế toán. Độ chính xác và tính đầy đủ cần đối soát với sổ cái.

Bảng tổng hợp có thể giảm trường nhận diện, nhưng **nhóm nhỏ**, các bộ lọc hẹp hoặc phép liên kết nhiều báo cáo vẫn có thể làm lộ thông tin tài chính cá nhân hay bí mật kinh doanh. Việc công bố báo cáo cần được đánh giá riêng.

## 13. Retention và xóa dữ liệu tài chính

Dữ liệu tài chính thường phục vụ nhiều **mục đích có thời hạn khác nhau**:

| Tập dữ liệu | Mục đích | Quyết định vòng đời cần có |
| --- | --- | --- |
| Payment intent chưa hoàn tất | Điều phối thanh toán đang chờ. | Hết hạn trạng thái tạm và xử lý retry. |
| Giao dịch đã xác nhận | Đối soát, hoàn tiền, hỗ trợ/giải quyết tranh chấp. | Căn cứ và thời gian giữ phù hợp quy trình/nghĩa vụ. |
| Chứng từ kế toán, hóa đơn | Lập sổ và thực hiện nghĩa vụ pháp lý/hợp đồng. | Xác định văn bản áp dụng, loại hồ sơ, mốc bắt đầu và thời hạn cần giữ. |
| Log kỹ thuật thanh toán | Chẩn đoán, giám sát và điều tra sự cố. | Không giữ payload nhạy cảm; thời hạn vận hành riêng. |
| Dữ liệu chống gian lận | Phát hiện và xử lý rủi ro cụ thể. | Nêu mục đích, tập tín hiệu, quyền và thời hạn riêng. |
| Token/định danh PSP | Tham chiếu xử lý thanh toán/hoàn tiền khi cần. | Hết hiệu lực/thu hồi theo lifecycle và chính sách đối tác. |
| Bản sao trong BI hoặc export | Báo cáo đã định nghĩa. | Ưu tiên tổng hợp, giảm cột và quy tắc hết hạn. |
| Backup/snapshot | Phục hồi hệ thống. | Hạn lưu, bảo vệ quyền, xử lý dữ liệu đã xóa sau restore. |

**Không có một TTL chung** cho mọi Financial data. Một yêu cầu xóa hợp lệ có thể cần phân biệt dữ liệu dành cho mục đích đã kết thúc với chứng từ vẫn có nghĩa vụ giữ; phần giữ lại phải được **giới hạn mục đích và quyền**, không dùng lại tùy ý cho marketing hoặc phân tích khác.

### Xóa dữ liệu và giữ tính toàn vẹn kế toán

Không nên xóa hoặc sửa trực tiếp mọi bút toán để “dọn dữ liệu” nếu việc đó làm sai sổ sách hoặc vi phạm nghĩa vụ giữ. Hệ thống cần thiết kế giữa:

- **Xóa/rút gọn thông tin phụ không còn cần:** metadata, dữ liệu xác thực, bản sao thừa, định danh không cần cho bút toán.
- **Giữ bằng chứng cần thiết có căn cứ:** số tiền, kỳ, tham chiếu và chứng từ theo nghĩa vụ thực tế.
- **Hạn chế sử dụng và truy cập:** không cho dữ liệu được giữ vì nghĩa vụ bị sử dụng cho mục đích mới không hợp lệ.
- **Điều chỉnh theo bút toán thích hợp:** khi có sai sót hoặc hoàn tiền, ghi nhận điều chỉnh theo quy trình kế toán thay vì âm thầm sửa lịch sử mà không có dấu vết.

Với backup bất biến hoặc bản sao ở bên thứ ba, mô tả rõ **khả năng xử lý, thời hạn, ngoại lệ và cách áp dụng lại trạng thái xóa sau phục hồi**. Không hứa “xóa ngay mọi bản sao” khi kiến trúc không hỗ trợ.

## 14. Backup, restore và khả năng sẵn sàng của dữ liệu tài chính

Dữ liệu tài chính cần **phục hồi đúng và đủ**, không chỉ khởi động lại máy chủ.

**Tình huống:** payment service mất kết nối sau khi PSP đã capture tiền nhưng trước khi ứng dụng ghi `CAPTURED`. Khi hoạt động lại, không được tự tạo thanh toán mới hoặc đánh dấu thanh toán thất bại chỉ vì chưa có callback ở DB.

Quy trình phục hồi nên có:

1. Xác định **nguồn chân lý** cho kết quả PSP và trạng thái đơn/sổ cái.
2. Dùng tham chiếu giao dịch, yêu cầu truy vấn tin cậy và webhook có xác minh để đối soát.
3. Thiết kế idempotency, trạng thái hợp lệ và xử lý sự kiện trùng hoặc sai thứ tự.
4. Khôi phục dữ liệu/keys/schema phù hợp và kiểm tra điểm dữ liệu đã phục hồi.
5. Áp dụng lại các thay đổi/hạn chế/xóa sau snapshot khi cần.
6. Đối chiếu tổng giao dịch, số tiền, currency, hoàn tiền và các trường hợp chưa rõ.
7. Chỉ mở luồng trả tiền/hoàn tiền sau khi kiểm tra an toàn, quyền và khả năng phát sinh giao dịch trùng.

**Replica không thay thế backup**: lỗi logic như ghi sai số tiền hoặc xóa nhầm có thể lan sang replica. Backup tồn tại không chứng minh restore thành công; cần diễn tập với bộ dữ liệu phù hợp, đo thời gian phục hồi và độ chính xác.

Mỗi bản sao để khôi phục cũng phải được kiểm kê và gắn nhãn, quản lý khóa, quyền và retention. Không cần sao chép toàn bộ dữ liệu thẻ hoặc hồ sơ cá nhân sang mọi vùng chỉ để đạt availability nếu có kiến trúc ít dữ liệu hơn đáp ứng mục tiêu.

## 15. Môi trường kiểm thử, staging và dữ liệu giả

Lỗi thường gặp là **dump production sang staging** để tái hiện vấn đề hoàn tiền, sau đó quên rằng staging có thể kém bảo vệ hơn.

Thực hành an toàn hơn:

- Sử dụng **sandbox của PSP** với token và phương thức thử nghiệm do họ cung cấp.
- Sinh dữ liệu giả cho tài khoản, số tiền, loại tiền, trạng thái, bút toán và quan hệ tham chiếu.
- Kiểm thử các trường hợp biên: giao dịch trùng, refund một phần, webhook đến muộn, mất kết nối, nhiều currency, điều chỉnh, lỗi phân quyền.
- Tách khóa/credential test khỏi production; không ghi khóa hoặc webhook secret vào repository.
- Tránh dùng tài khoản ngân hàng, dữ liệu thẻ, hồ sơ lương, chứng từ hoặc sao kê thật trong fixture.
- Nếu trường hợp đặc biệt thực sự cần dữ liệu production theo quy trình được duyệt, phải giảm tập trường và số bản ghi, áp dụng biện pháp xử lý thích hợp, giới hạn quyền, thời hạn và ghi bản sao trong inventory.

**Không coi dữ liệu đã băm/mask là ẩn danh mặc định**. Số tiền, thời điểm hiếm, mã giao dịch hoặc tổ hợp thuộc tính có thể cho phép nhận diện khi kết hợp với nguồn khác.

## 16. Threat scenarios và biện pháp kiểm soát

| Tình huống | Hậu quả | Kiểm soát phù hợp |
| --- | --- | --- |
| Đổi tài khoản nhận payout trái phép | Chuyển tiền nhầm hoặc bị chiếm đoạt. | Phân quyền tác vụ, xác minh thay đổi, tách phê duyệt, audit và cảnh báo. |
| Gửi lại webhook thanh toán | Giao hàng/ghi sổ hai lần. | Kiểm tra xác thực và replay, idempotency, ràng buộc trạng thái, đối soát. |
| API trả toàn bộ payment entity | Lộ tham chiếu, lịch sử giao dịch hoặc thông tin nhạy cảm. | DTO/allowlist, authorization theo khách và mục đích. |
| Log request/response PSP đầy đủ | Rò dữ liệu thẻ, token, thông tin cá nhân. | Redaction trước khi ghi, không log body/secret mặc định, kiểm thử log. |
| Nhân viên export mọi giao dịch | Lộ dữ liệu trên máy cá nhân, email, storage không quản lý. | Giới hạn cột, quyền export, dấu vết truy cập, thời hạn tải và xử lý file. |
| Sửa trực tiếp bút toán mà không audit | Mất toàn vẹn và khả năng đối soát. | Quy trình điều chỉnh, phân quyền, lịch sử thay đổi và đối chiếu nguồn độc lập. |
| Khôi phục snapshot cũ | Mất/nhân đôi thanh toán hoặc tái tạo dữ liệu phải xóa. | Đối soát PSP, xử lý replay, áp dụng thay đổi/xóa, kiểm tra trước mở dịch vụ. |
| Lộ khóa tích hợp PSP | Giao dịch trái phép hoặc truy cập thông tin thanh toán. | Secret manager, quyền tối thiểu, rotation/thu hồi, giám sát sử dụng. |

Lựa chọn biện pháp nên căn cứ vào **tác động thực tế**, không chỉ số lượng trường tài chính đang có. Một mã tham chiếu trông vô hại nhưng có quyền thực hiện hoàn tiền nếu bị lạm dụng có thể phải bảo vệ nghiêm ngặt.

## 17. Quy trình triển khai phân loại và tối thiểu hóa Financial data

Một quy trình có thể áp dụng ngay trong review kiến trúc:

```mermaid
flowchart TD
    A["Nhận diện dữ liệu tài chính và owner"] --> B["Gắn category và đánh giá CIA"]
    B --> C["Tách mục đích: thanh toán, kế toán, đối soát, hỗ trợ, phân tích"]
    C --> D["Liệt kê trường tối thiểu cho từng mục đích"]
    D --> E{"Có thể tránh thu/sao chép dữ liệu gốc?"}
    E -- "Có" --> F["Dùng PSP, token, tham chiếu, projection hoặc tổng hợp"]
    E -- "Không" --> G["Giới hạn trường và thiết kế kiểm soát"]
    F --> H["Data map: nơi nhận, event, DB, log, backup, đối tác"]
    G --> H
    H --> I["Access, masking, integrity, retention, xóa và kiểm thử"]
    I --> J["Phê duyệt theo rủi ro và quy định áp dụng"]
    J --> K["Triển khai, kiểm tra payload và đối soát thực tế"]
```

### Tiêu chí nghiệm thu kỹ thuật

- **Tính cần thiết:** mục đích, lý do cần từng trường và điều kiện pháp lý/hợp đồng được mô tả.
- **Ranh giới thanh toán:** server không nhận dữ liệu thẻ gốc nếu thiết kế dựa trên PSP hosted; không ghi dữ liệu xác thực nhạy cảm.
- **Hợp đồng API:** chỉ nhận/trả trường được duyệt, có authorization và validation; server xác định số tiền giao dịch.
- **Toàn vẹn:** có cơ chế idempotency, đối soát số tiền/currency/trạng thái, kiểm soát hoàn tiền và payout.
- **Bảo mật:** phân quyền theo nhiệm vụ, bảo vệ secret, masking, redaction trước khi ghi log.
- **Bản sao:** data map có event, analytics, export, retry/DLQ, backup, đối tác và test.
- **Vòng đời:** retention/xóa/hạn chế dùng được xác định theo loại dữ liệu và nghĩa vụ, không phải một TTL cho toàn hệ thống.
- **Khôi phục:** kiểm tra restore/đối soát và trường hợp dữ liệu đã xóa hoặc thay đổi sau snapshot.

## 18. Bài tập thực hành: phân loại luồng thanh toán và đối soát

**Bối cảnh:** một ứng dụng bán hàng có đề xuất thiết kế như sau:

- Checkout form gửi **số thẻ đầy đủ, CVV, số tiền do trình duyệt cung cấp** lên backend.
- Backend lưu tất cả request trong bảng `payment_requests` “để debug khi khách phản ánh”.
- Event `payment_completed` phát toàn bộ hồ sơ khách, địa chỉ nhận và raw PSP response.
- Data warehouse sao chép bảng đó để báo cáo doanh thu theo ngày.
- Bộ phận hỗ trợ có quyền tải danh sách tất cả giao dịch và số tài khoản nhận tiền.
- Staging tạo bản sao database production mỗi tuần.
- Chính sách retention đề xuất: “mọi dữ liệu tài chính giữ vĩnh viễn để phòng khi cần”.

**Yêu cầu:**

1. Xác định các nhóm Financial data và những thông tin cũng là personal data hoặc secret.
2. Phân loại rủi ro theo confidentiality, integrity và availability; nêu ví dụ hậu quả.
3. Đề xuất thiết kế PSP/DTO giúp loại dữ liệu thẻ khỏi backend khi phù hợp.
4. Định nghĩa event tối thiểu cho consumer đối soát và một tập tổng hợp cho BI.
5. Thiết kế quyền hỗ trợ, masking, log, bảo vệ secret và kiểm soát refund/payout.
6. Đề xuất inventory cho các bản sao và chính sách retention theo từng mục đích.
7. Nêu phương án kiểm thử không sử dụng thông tin tài chính production theo mặc định.

### Gợi ý lời giải

- Thông tin thẻ gốc và CVV không cần đi qua backend khi sử dụng PSP hosted; không ghi chúng vào log, bảng giao dịch hay fixture. Kiểm tra PCI DSS và mô hình tích hợp thực tế.
- Server tính tiền dựa trên đơn hàng đã xác minh; xác nhận từ PSP/webhook đáng tin cậy, có idempotency và đối chiếu amount/currency.
- Payment DB giữ tối thiểu `order_id`, `payment_ref`, `amount_minor`, `currency`, `status`, các dấu thời gian và metadata thật sự cần đối soát.
- Event cho ledger chỉ mang tham chiếu, tiền, trạng thái và khóa xử lý cần thiết; event BI có thể được tổng hợp theo ngày/tiền tệ, không gửi hồ sơ khách.
- Vai trò hỗ trợ chỉ truy cập trạng thái/tham chiếu theo đơn có quyền; thông tin tài khoản nhận chi trả không nằm trong export mặc định.
- Data inventory phải bao gồm payment DB, ledger, queue/DLQ, log, báo cáo, file export, PSP, backup, test. Mỗi nơi có owner, nhãn, mục đích, retention và xử lý xóa.
- Staging dùng synthetic dataset và PSP sandbox; xây test cho webhook trùng, refund một phần, sai currency, restore snapshot và dữ liệu quá hạn.
- Không chọn retention “vĩnh viễn”; phân biệt chứng từ phải giữ theo căn cứ áp dụng với log, intent tạm, dữ liệu thử nghiệm và bản sao thừa.

**Tự đánh giá:** Nếu bài làm chỉ nêu “mã hóa số thẻ và lưu tiếp” mà không xem xét **loại bỏ việc thu thập**, vẫn chưa đạt mục tiêu minimization. Nếu bỏ bút toán/khóa tham chiếu khiến không thể đối soát, thiết kế cũng chưa đạt tính toàn vẹn và khả dụng.

## 19. Checklist cuối bài

- [ ] Nhận diện Financial data theo **nội dung, khả năng liên kết và mục đích**, không chỉ theo tên trường.
- [ ] Phân biệt **data category**, dữ liệu cá nhân và **classification level** theo chính sách.
- [ ] Ghi data inventory có nguồn, owner, trường, mục đích, người nhận, nhãn, bản sao và retention.
- [ ] Chọn dữ liệu tối thiểu cho thanh toán, đối soát, refund, ledger, hỗ trợ và analytics.
- [ ] Đánh giá ranh giới PSP/PCI DSS, tránh thu hoặc giữ dữ liệu thẻ gốc khi không cần.
- [ ] Server kiểm soát số tiền/currency, xử lý webhook và idempotency.
- [ ] API response, log, trace, DLQ, export và báo cáo không chứa trường ngoài mục đích đã duyệt.
- [ ] Quyền xem, thay đổi, hoàn tiền, chuyển tiền và xuất dữ liệu được phân tách thích hợp.
- [ ] Mã hóa/tokenization/masking không thay thế giới hạn thu thập và quyền xử lý.
- [ ] Retention và xóa dữ liệu phân biệt theo mục đích, nghĩa vụ lưu giữ và từng bản sao.
- [ ] Backup và restore được kiểm thử về trạng thái giao dịch, đối soát và xử lý dữ liệu đã xóa.
- [ ] Staging/test không dùng bản sao thông tin tài chính thật theo mặc định.
- [ ] Có trigger review khi thêm nhà cung cấp, thay schema, thêm mục đích, thay retention hoặc phát hiện lộ dữ liệu.

**Kết luận:** Financial data bao gồm nhiều loại thông tin về tiền bạc, giao dịch, tài khoản và sổ sách; mức độ nhạy cảm phụ thuộc **ngữ cảnh, khả năng liên kết và tác động**. Bảo vệ hiệu quả bắt đầu bằng kiểm kê và phân loại đúng, tránh thu thập dữ liệu gốc không cần thiết, thiết kế luồng thanh toán/đối soát có thể kiểm chứng, giới hạn quyền và bản sao, đồng thời quản lý đầy đủ retention và xóa dữ liệu trong toàn vòng đời.

