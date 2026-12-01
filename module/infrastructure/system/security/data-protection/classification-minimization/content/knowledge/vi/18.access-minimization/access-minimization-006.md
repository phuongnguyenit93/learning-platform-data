# Mask dữ liệu không cần: giảm thông tin hiển thị theo đúng mục đích truy cập

**Mask dữ liệu không cần** là việc **không tiết lộ toàn bộ giá trị** của một trường, đoạn tài liệu hoặc thuộc tính khi người nhận **không cần biết nội dung đầy đủ** để thực hiện nhiệm vụ hợp lệ. Thay vì trả số điện thoại, tài khoản ngân hàng, địa chỉ hoặc dữ liệu giao dịch nguyên vẹn cho mọi người dùng có quyền vào ứng dụng, hệ thống chỉ cung cấp **những trường cần thiết**, và nếu vẫn cần một dấu hiệu nhận biết thì dùng **giá trị che một phần** theo chính sách.

Bài thuộc chương **Minimization truy cập** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module tập trung vào phân loại dữ liệu, xác định mục đích và phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao cùng dữ liệu kiểm thử. Trong bối cảnh này, masking là **một biện pháp giới hạn khả năng nhìn thấy dữ liệu**, không phải lý do để thu thập hoặc giữ thêm dữ liệu ngoài nhu cầu.

> **Quy tắc ưu tiên:** **Không cần thì không lấy/không gửi.** Nếu người nhận chỉ cần biết rằng một phương thức thanh toán đã được liên kết, hãy trả trạng thái. Chỉ khi cần đối chiếu đúng phương thức mới cân nhắc hiển thị vài ký tự đã che; việc cung cấp giá trị đầy đủ phải được kiểm soát riêng theo nhiệm vụ, mục đích và tác động.

## 1. Bản chất của access minimization

**Access minimization (tối thiểu hóa truy cập)** giới hạn **ai được xem dữ liệu nào, ở độ chi tiết nào, vào thời điểm nào và qua kênh nào**. Nó bổ sung cho hai nguyên tắc khác:

- **Collection minimization:** không thu trường không cần cho mục đích đã định.
- **Storage minimization:** không lưu nhiều bản sao hoặc giữ dữ liệu lâu hơn cần thiết.
- **Access minimization:** dù dữ liệu có lý do tồn tại trong hệ thống, không phải mọi người sử dụng hệ thống đều cần nhìn thấy nó.

Ví dụ: dịch vụ giao hàng có thể cần **số điện thoại đầy đủ của người nhận** để liên hệ. Nhân viên thống kê chỉ cần số đơn giao thành công. Nhân viên hỗ trợ thường chỉ cần **trạng thái giao hàng và cách nhận diện đơn**, không tự động cần thấy toàn bộ điện thoại, địa chỉ và lịch sử thanh toán.

| Tình huống | Dữ liệu có thể cần ở nguồn | Đầu ra phù hợp cho người dùng cụ thể |
| --- | --- | --- |
| Gửi vận đơn cho đơn vị giao hàng đã được duyệt | Tên, địa chỉ, liên hệ theo hợp đồng và nhiệm vụ. | Dữ liệu giao nhận cần thiết qua kênh đã kiểm soát. |
| Xem trạng thái đơn trên giao diện khách hàng | Mã đơn và trạng thái từ hệ thống. | Chỉ trạng thái và dữ liệu đã được phép hiển thị cho đúng khách. |
| Đối soát khoản thanh toán | Số tiền, tiền tệ, trạng thái, mã giao dịch. | Không cần địa chỉ giao hàng nếu không phục vụ đối soát. |
| Nhân viên hỗ trợ xác định tài khoản liên kết | Loại phương thức thanh toán và tham chiếu. | Có thể chỉ cần loại phương thức và vài ký tự nhận diện. |
| Dashboard doanh thu | Giao dịch nguồn dùng để tổng hợp. | Số liệu tổng hợp; không gửi danh sách người mua. |
| Log lỗi kết nối | Trạng thái kỹ thuật và mã tương quan. | Không ghi raw request có dữ liệu khách. |

**Masking chỉ giải quyết phần hiển thị trong một ngữ cảnh**. Nếu ứng dụng đã lưu dữ liệu thừa ở nguồn, che nó ở UI không sửa được collection minimization. Nếu API đã trả raw value rồi frontend mới che, access minimization cũng chưa đạt.

## 2. Phân biệt omit, projection, masking, redaction và encryption

Đây là những biện pháp có tác dụng khác nhau:

| Biện pháp | Làm gì? | Thí dụ phù hợp | Điều không bảo đảm |
| --- | --- | --- | --- |
| **Omit / không trả trường** | Loại hẳn field khỏi đầu ra. | Support không cần `bank_account` nên DTO không có field này. | Không tự xóa giá trị ở database nguồn. |
| **Projection / allowlist** | Chỉ chọn tập trường được phê duyệt. | Báo cáo chỉ lấy `date`, `status`, `amount` cần dùng. | Không thay kiểm soát quyền của query/dataset. |
| **Masking một phần** | Thay một phần giá trị bằng ký tự che hoặc dạng rút gọn. | Hiển thị `**** 4821` để người sở hữu nhận diện phương thức. | Vẫn có thể tiết lộ phần dữ liệu còn lại hoặc liên kết người dùng. |
| **Redaction thực** | Loại nội dung nhạy cảm khỏi bản xuất/tài liệu theo cách không thể trích lại từ bản đó. | Xóa vùng thông tin khỏi PDF chia sẻ. | Không tự xóa file nguồn, các revision và backup khác. |
| **Pseudonymization/tokenization** | Thay định danh bằng tham chiếu; có thể còn bảng ánh xạ. | Thống kê dùng customer token có quản lý. | Không mặc nhiên là dữ liệu ẩn danh. |
| **Encryption** | Bảo vệ tính bí mật bằng khóa khi lưu/truyền. | Mã hóa dữ liệu và bản sao tại rest/transit. | Người đã giải mã vẫn có thể thấy toàn bộ dữ liệu nếu được cấp quá nhiều quyền. |
| **Aggregation** | Chỉ công bố kết quả tổng hợp. | Doanh thu theo ngày/nhóm. | Nhóm quá nhỏ hoặc nhiều phép lọc có thể dẫn đến tái nhận diện. |

Khi mục đích không yêu cầu một trường, **omit/projection thường tốt hơn masking**: không truyền phần giá trị còn lại, không buộc consumer phân biệt dữ liệu gốc với dữ liệu giả định dạng, không tạo thêm chi tiết để liên kết.

**Che một phần không giống xóa.** Giá trị đã mask có thể vẫn là **dữ liệu cá nhân hoặc dữ liệu bí mật theo ngữ cảnh**, nên vẫn cần phân quyền, retention và xử lý bản sao phù hợp.

## 3. Những câu hỏi quyết định có nên mask hay không

Trước khi thiết kế chuỗi `****`, hỏi theo thứ tự:

1. **Mục đích:** Người dùng đang làm việc gì? Có căn cứ/điều kiện xử lý phù hợp với mục đích đó chưa?
2. **Nhu cầu field:** Họ thật sự cần giá trị, cần biết có/không, hay cần một dấu hiệu để phân biệt nhiều lựa chọn?
3. **Bản ghi:** Đây có phải dữ liệu của đúng khách/tenant/đơn hàng người dùng được phép xử lý?
4. **Hành động:** Họ chỉ xem tóm tắt, thực hiện giao dịch, sửa, download bản gốc hay export hàng loạt?
5. **Độ nhạy cảm:** Trường là PII, dữ liệu tài chính, địa chỉ, secret, token có thể thực hiện hành động hay dữ liệu nghiệp vụ?
6. **Khả năng liên kết:** Dù mask một phần, có thể kết hợp với thời gian, tên, mã đơn hoặc dữ liệu khác để nhận diện không?
7. **Bản sao:** Nội dung sẽ đi vào log, trace, cache, search, file export, queue hay thiết bị người nhận không?
8. **Giải pháp ít dữ liệu hơn:** Có thể chỉ trả trạng thái hoặc ID tham chiếu được kiểm soát không?

Một quyết định “mask ở màn hình” không áp dụng tự động cho **download/export**. Hành động tải có thể mang dữ liệu ra ngoài phạm vi kiểm soát, nên phải có policy riêng.

## 4. Data category, classification level và field sensitivity

Không thể chỉ dựa vào tên cột để quyết định cách che. Một dữ liệu có thể có:

- **Data category:** `PERSONAL`, `FINANCIAL`, `LOCATION`, `CREDENTIAL`, `CONTRACTUAL`.
- **Classification level:** `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` theo taxonomy minh họa của tổ chức.
- **Field handling:** `OMIT_BY_DEFAULT`, `MASK_FOR_SUPPORT`, `NEVER_LOG`, `REVIEW_EXPORT`.
- **Ownership/purpose:** record thuộc tenant nào, chủ thể nào, xử lý cho nhiệm vụ nào.
- **Label provenance:** ai gắn nhãn, dựa vào schema hay scanner, phiên bản và trạng thái review.

| Trường hoặc tài sản | Category | Gợi ý cho người không có nhu cầu đầy đủ |
| --- | --- | --- |
| Email cá nhân | Personal/contact | Omit hoặc mask nếu cần nhận diện trong thao tác đã được duyệt. |
| Điện thoại giao hàng | Personal/contact | Omit cho analytics; chỉ cung cấp đầy đủ cho luồng giao hàng cần thiết. |
| Tài khoản ngân hàng | Financial/personal tùy ngữ cảnh | Omit; nếu cần đối chiếu thì hiển thị phần tối thiểu theo policy. |
| Địa chỉ nhà | Personal/location | Không hiển thị toàn bộ trong màn hình tra cứu chung. |
| Mã thanh toán PSP | Financial/linkable reference | Chỉ hiện nếu nghiệp vụ cần, tránh lộ mã có khả năng gọi hành động tài chính. |
| API secret/private key | Credential/secret | Không đưa vào view/log/export thông thường; masking UI không đủ. |
| Giá đã công khai | Commercial/public đã duyệt | Có thể hiển thị theo phạm vi công bố. |
| Ghi chú tự do | Unstructured/potentially sensitive | Phải xét nội dung; field `notes` có thể chứa PII/secret bất ngờ. |

**Không đồng nhất nhãn “Financial” với mức “Restricted”** trong mọi trường hợp; mức bảo vệ phụ thuộc bối cảnh, khả năng liên kết và hậu quả. Tuy vậy, **credential dùng để xác thực hoặc gọi hành động nhạy cảm không nên được phục vụ cho mục đích nhận diện thông thường**, ngay cả dưới dạng mặt nạ có thể suy đoán.

## 5. Ma trận nhu cầu theo vai trò, mục đích và thao tác

Để tránh mask tùy hứng, tạo **field access matrix** từ các user journey và data flow thực tế.

| Người nhận/mục đích | Mã đơn, trạng thái | Điện thoại giao hàng | Địa chỉ giao hàng | Tham chiếu thanh toán | Toàn bộ dữ liệu nguồn |
| --- | --- | --- | --- | --- | --- |
| Khách sở hữu đơn, xem đơn | Cho xem | Chỉ khi cần và đã xác thực đúng chủ thể; có thể mask | Chỉ phạm vi cần đối chiếu | Chỉ chi tiết được phép hiển thị | Không |
| Support tuyến đầu, tra cứu trạng thái | Cho xem khi được phân công | Omit hoặc mask nếu cần đối chiếu | Omit hoặc rút gọn nếu đủ | Omit | Không |
| Support xử lý thất lạc vận đơn | Cho xem theo ticket | Có thể cần đầy đủ qua action riêng | Có thể cần theo case đã duyệt | Không | Không |
| Shipping adapter đã được duyệt | ID phù hợp | Cung cấp giá trị cần để liên hệ | Cung cấp địa chỉ cần để giao | Không | Không |
| Finance đối soát | ID và trạng thái liên quan | Không | Không | Có thể cần theo quyền và mục đích | Không |
| Analytics báo cáo | Aggregate được phê duyệt | Không | Không hoặc vùng tổng hợp | Không hoặc số liệu tổng | Không |
| Observability/log | Request ID, outcome | Không | Không | Tránh lưu nếu không cần | Không |

**Mỗi hàng là một tác vụ**, không phải “mọi ai có role X”. Ví dụ nhân viên support cũng phải thỏa **tenant, object ownership/assignment, thời điểm, kênh và tình trạng hồ sơ**. Cùng một nhân viên có thể được xem phần điện thoại của đúng ticket nhưng không được thực hiện truy vấn hàng loạt để dò thông tin.

Policy nên tách `VIEW_ORDER_SUMMARY`, `VERIFY_CONTACT`, `UPDATE_SHIPMENT`, `EXPORT_REPORT` thay vì cấp một quyền chung `READ_ALL_CUSTOMER_DATA`.

## 6. Kiến trúc: quyết định chính sách trước khi tạo response

Thiết kế thường có:

- **PAP:** quản lý taxonomy và policy đã được review.
- **PIP:** cung cấp nhãn đáng tin, quyền người gọi, tenant, record state, purpose đã xác minh.
- **PDP:** quyết định `DENY`, `PERMIT`, `PERMIT_WITH_OBLIGATIONS`, `REQUIRE_REVIEW`.
- **PEP:** tại API/SQL/export/event, thực thi projection và masking **trước khi dữ liệu rời ranh giới tin cậy**.

```mermaid
flowchart LR
    U["Người dùng / Consumer"] --> API["API / Export Gateway PEP"]
    API --> PDP["PDP: đánh giá action + purpose"]
    ID["Identity + tenant + assignment"] --> PDP
    META[("Trusted field/record labels")] --> PDP
    P[("Policy + approval registry")] --> PDP
    PDP -->|"field obligations / deny"| API
    API --> Q["Query allowlist + field projection"]
    Q --> DB[("Source DB / Document Store")]
    Q --> M["Server-side mask/redact"]
    M --> OUT["DTO / export theo mục đích"]
    OUT --> U
    API --> A[("Minimal audit / metrics")]
```

**Lưu ý thứ tự:** nếu có thể xác định nhu cầu từ ngữ cảnh, query nên **chỉ đọc các field cần thiết**. Trong những trường hợp phải xem dữ liệu gốc để thực hiện nghiệp vụ, PEP áp mask **trước khi serialize hoặc xuất bản**.

Một kết quả chính sách có thể kèm obligation:

```json
{
  "effect": "PERMIT_WITH_OBLIGATIONS",
  "decision_ref": "pd_8b2a",
  "allowed_fields": ["order_id", "status", "contact_hint"],
  "masked_fields": {
    "contact_hint": "MASKED_PHONE_HINT"
  },
  "denied_fields": ["delivery_address", "payment_ref"],
  "policy_version": 12
}
```

Ví dụ này chỉ là **hợp đồng minh họa**. `allowed_fields` và `masked_fields` phải có semantics không mâu thuẫn trong engine thật. Nếu PEP không hiểu một obligation bắt buộc, nó **không được tự bỏ qua rồi trả raw value**.

## 7. Ưu tiên truy vấn chọn field thay vì lấy nguyên record

Một lỗi quen thuộc là:

```sql
-- Ví dụ không nên dùng cho màn hình chỉ cần trạng thái:
SELECT *
FROM orders
WHERE id = :order_id;
```

Ứng dụng sau đó load entity có điện thoại, địa chỉ, email, token liên kết, note và nhiều field khác, rồi chỉ ẩn chúng ở UI. Rủi ro xuất hiện ở mapper, serializer, debugger, exception, tracing hoặc cache.

Khi màn hình chỉ cần trạng thái:

```sql
-- :verified_tenant_id và quyền với order phải do server xác minh.
SELECT id, status, expected_delivery_date
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

Đây là **projection**, nhưng điều kiện tenant **chưa đủ** để cấp quyền; hệ thống cần xác minh user được phép xem **đơn cụ thể** theo chính sách. Nếu query bị dùng bởi job/admin khác, cũng phải có ranh giới quyền tương đương.

### Tại sao projection có thể tốt hơn một chuỗi đã mask?

- **Ít dữ liệu được đọc và cấp phát** vào memory của service hơn.
- Hạn chế việc log vô tình serialize entity đầy đủ.
- Giảm số mapper, cache và response chứa trường không cần.
- API schema rõ: một field **không được phục vụ** khác với một giá trị **đã bị che để nhận diện**.
- Consumer không vô tình xem giá trị mặt nạ như giá trị gốc để cập nhật dữ liệu.

Nhưng **SELECT ít cột không thay authorization**: một user không được xem record vẫn không được chạy query chỉ vì số cột ít.

## 8. Dynamic masking, static masking và nơi áp dụng

| Hình thức | Ví dụ | Ưu điểm | Rủi ro cần xử lý |
| --- | --- | --- | --- |
| **Dynamic masking tại backend** | API cho Support trả `*** *** 4821`, Shipping adapter nhận đủ theo quyền. | Cùng nguồn dữ liệu, view khác nhau theo purpose. | Mọi endpoint/export khác phải đi qua policy. |
| **Database dynamic data masking** | DB view/role trả giá trị bị mask cho nhóm truy cập hạn chế. | Defense in depth cho truy vấn DB. | Quyền cao, đường truy vấn khác hoặc inference có thể bỏ qua/khai thác. |
| **Static masking/de-identification cho bản sao** | Tạo dataset thử nghiệm đã thay dữ liệu thật. | Giảm rủi ro ở môi trường test và bên nhận. | Dễ bỏ sót các trường liên kết; không tự là ẩn danh. |
| **Display masking** | UI chỉ hiển thị vài ký tự. | Cải thiện UX khi API đã trả đúng giá trị mask. | Không bảo vệ nếu frontend nhận raw rồi chỉ dùng CSS che. |
| **Content redaction** | Xóa đoạn nhạy cảm khỏi bản PDF chia sẻ. | Loại nội dung khỏi bản đầu ra đã xác minh. | Phải kiểm tra text layer, metadata, revisions, bản nguồn. |

### Dynamic không có nghĩa mọi người đều thấy một mẫu che

Cùng trường `delivery_phone` có thể được:

- **Omit** khỏi API thống kê.
- Trả **một dấu hiệu nhận biết** trong màn hình tra cứu được phép.
- Trả **đầy đủ** cho một hành động liên hệ khách đã được phê duyệt.
- **Không bao giờ đưa vào log** vì log không phục vụ mục đích liên hệ.

Vì vậy chính sách là **subject + object + action + purpose + field + destination**, không phải chỉ `classification == CONFIDENTIAL` thì mask một kiểu.

## 9. Mẫu hiển thị che một phần và những giới hạn

Các kiểu che thường được cân nhắc:

| Loại | Dạng hiển thị minh họa | Cẩn trọng |
| --- | --- | --- |
| Điện thoại | `*** *** 4821` | Bốn số cuối vẫn có thể nhận biết/liên kết; không cho dò hàng loạt. |
| Email | `n***@example.invalid` | Domain có thể tiết lộ tổ chức, phần còn lại vẫn là dữ liệu cá nhân trong bối cảnh. |
| Tài khoản ngân hàng | `**** 0642` | Cần biết người nhận có thật sự phải thấy suffix không; không dùng để xác minh danh tính duy nhất. |
| Phương thức thẻ | `Card •••• 4821` nếu cho phép hiển thị | Dữ liệu hiển thị về thẻ phải tuân thủ chính sách/chuẩn áp dụng; không tự giữ PAN gốc để tiện UX. |
| Họ tên | `N***` hoặc không hiển thị | Chữ cái đầu có thể không hữu ích và vẫn có khả năng suy luận. |
| Địa chỉ | `Quận/Thành phố` theo mục đích | Có thể là **generalization**; không cố “che” từng ký tự rồi làm lộ địa chỉ. |
| ID khách hàng | Tham chiếu ngắn có quyền | ID có thể là khóa liên kết hoặc bị lợi dụng để enumerate. |

Các chuỗi trong bảng là **giá trị giả**, không phải bộ quy tắc chuẩn cho mọi loại dữ liệu. Trong thực tế, policy nên định nghĩa **độ dài, điều kiện hiển thị, ngữ cảnh, ngôn ngữ, format và fallback an toàn**.

### Tránh mask theo số lượng ký tự một cách máy móc

- Chuỗi ngắn có thể bị lộ gần hết nếu chỉ che nửa đầu.
- Unicode có thể chứa dấu kết hợp hoặc emoji nhiều code point; cắt chuỗi theo byte hoặc UTF-16 code unit có thể phá định dạng hoặc để lộ quá nhiều.
- Số tài khoản và điện thoại có quy tắc dài/ngắn khác nhau theo quốc gia.
- Email có dấu cộng, nhiều dấu chấm, tên miền dài; không tự giả định `@example.com` luôn là domain an toàn để hiển thị.
- Giá trị `NULL`, rỗng hoặc dữ liệu chưa xác minh phải có cách biểu diễn riêng; **đừng thay bằng `****` để đánh lừa rằng người dùng có thông tin hợp lệ**.
- Masked display chỉ là **hint**, không nên được sử dụng như dữ liệu đầu vào để chuyển tiền, khôi phục tài khoản hoặc thay đổi liên hệ.

**Rủi ro suy luận:** Nếu API cho phép thử vô hạn một mẫu “có khớp số cuối không?” hoặc tìm kiếm theo từng chữ số, người gọi có thể suy ra dữ liệu dù mỗi response đều đã mask. Cần ràng buộc mục đích, quyền, rate limit và giới hạn truy vấn.

## 10. Thiết kế DTO/API không làm lộ raw data

Một tài liệu API nên xác định rõ **field luôn có**, **field có thể bị omit**, **field hiển thị đã che** và **action riêng để thực hiện nghiệp vụ nhạy cảm**.

Ví dụ raw record trong source (giá trị giả):

```json
{
  "order_id": "ord_208",
  "tenant_id": "tenant_08",
  "status": "SHIPPING",
  "delivery_phone": "0000004821",
  "delivery_address": "Địa chỉ giả cho bài học",
  "payment_ref": "pay_demo_09",
  "currency": "VND",
  "amount_minor": 250000
}
```

Response cho Support chỉ xem tổng quan:

```json
{
  "order_id": "ord_208",
  "status": "SHIPPING",
  "contact_hint": "*** *** 4821",
  "can_request_contact_action": false
}
```

Response cho Analytics (nếu mục đích là số lượng đơn) có thể **không có bất kỳ field cá nhân nào**:

```json
{
  "report_date": "2026-11-30",
  "shipped_order_count": 87
}
```

**Không bắt consumer tự suy** rằng `delivery_phone: "*** *** 4821"` là một số điện thoại có thể gọi. Có thể dùng tên `contact_hint` để nhấn mạnh đó là **giá trị hiển thị**, không phải dữ liệu nghiệp vụ. Nếu client được phép cập nhật liên hệ, hãy thiết kế **endpoint có xác minh quyền và giá trị mới**; không lấy một masked hint làm giá trị đưa ngược vào database.

### API nào có thể cần trả raw?

Một shipping adapter được phê duyệt có thể cần số điện thoại và địa chỉ đủ để thực hiện giao hàng. Đây không phải ngoại lệ “cứ bỏ masking”: đó là **một hành động/mục đích riêng** với kiểm soát người nhận, field và kênh truyền.

Không tự cho frontend gọi `?unmask=true`. Việc xin xem đầy đủ, nếu thật sự cần, phải được xử lý ở **backend**, kiểm tra thẩm quyền và phạm vi record cụ thể; các hành động có tác động cao có thể cần xác thực bổ sung hoặc approval theo chính sách.

## 11. Pseudocode Java/Spring Boot: đánh giá policy trước khi map DTO

Ví dụ dưới đây **minh họa luồng**, không phải controller production hoàn chỉnh:

```java
SupportOrderView getSupportOrder(String orderId, AuthenticatedActor actor) {
    // identity, tenant, assignment va purpose la context tin cay cua server
    OrderMetadata metadata = orderRepository.findMetadata(orderId);
    if (metadata == null || !authorization.canAccessRecord(actor, metadata)) {
        throw new AccessDeniedException("Order unavailable");
    }

    PolicyRequest request = PolicyRequest.of(
        actor.subjectRef(),
        actor.verifiedTenant(),
        metadata.recordId(),
        metadata.classification(),
        metadata.categories(),
        "VIEW_ORDER_SUMMARY",
        "CUSTOMER_SUPPORT",
        metadata.recordVersion()
    );

    PolicyDecision decision = policyDecisionPoint.evaluate(request);
    if (!decision.permitsAction()) {
        throw new AccessDeniedException("Action denied");
    }

    // Truy van theo allowlist do policy quyet dinh.
    SupportOrderProjection row = orderRepository.findApprovedProjection(
        metadata.recordId(), actor.verifiedTenant(), decision.allowedFields()
    );

    SupportOrderView response = supportMapper.applyRequiredObligations(row, decision);
    if (!response.hasAppliedEveryMandatoryObligation()) {
        throw new AccessDeniedException("Data minimization obligation failed");
    }

    audit.recordMinimalDecision(decision.id(), metadata.recordId(), "VIEW_ORDER_SUMMARY");
    return response;
}
```

Điểm cần triển khai cẩn thận:

- `findMetadata` cũng phải tôn trọng quyền/tenant, không tạo đường dò sự tồn tại của record khác.
- `allowedFields()` chỉ được lấy từ **decision đáng tin cậy**, ánh xạ tới danh sách cột/schema được biết; **không nối trực tiếp tên field từ HTTP vào SQL**.
- Trạng thái record, nhãn và quyền có thể đổi giữa lúc check và lúc query; cần transaction/version validation hoặc cơ chế chống **time-of-check to time-of-use (TOCTOU)** phù hợp.
- Nếu PDP lỗi, label thiếu hoặc obligation không được hỗ trợ, **không fallback trả toàn bộ entity**.
- Kết quả đánh giá policy không phải quyền vĩnh viễn; cache phải xét scope/phiên bản và thu hồi quyền.
- Không log `row`, `metadata` hoặc exception chứa raw PII; chỉ ghi metadata vừa đủ cho audit.

Khi chỉ cần trạng thái, một controller có thể dùng **query projection trực tiếp** mà không tải `delivery_phone` từ nguồn. Đây thường là phương án tốt hơn so với đọc giá trị rồi mask.

## 12. SQL và database masking: cơ chế bổ trợ, không thay authorization

Một hệ thống có thể tạo **view riêng cho nhân viên hỗ trợ**:

```sql
-- Chỉ minh họa projection ở tầng dữ liệu.
CREATE VIEW support_order_summary AS
SELECT
    id AS order_id,
    tenant_id,
    status,
    expected_delivery_date
FROM orders;
```

View này không trả số điện thoại hoặc địa chỉ, nhưng **không tự giới hạn những hàng một người cụ thể được đọc**. Application phải kết hợp ràng buộc tenant, quyền sở hữu, ticket assignment; hoặc database áp **Row-Level Security (RLS)** theo thiết kế đã được kiểm thử.

Một ví dụ SQL tạo masked hint:

```sql
-- Chỉ sử dụng khi người gọi có quyền nhận contact hint
-- và nguồn/format đã được chuẩn hóa theo nghiệp vụ.
SELECT
    id AS order_id,
    status,
    CASE
        WHEN delivery_phone IS NULL THEN NULL
        WHEN length(delivery_phone) >= 4
            THEN '*** *** ' || right(delivery_phone, 4)
        ELSE NULL
    END AS contact_hint
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

Đây là **mẫu trình bày**; không nên coi `right(phone, 4)` luôn phù hợp pháp lý hay bảo mật. Việc dùng query này phải dựa trên quyền xem `contact_hint`, dữ liệu đã chuẩn hóa và các điều kiện object-specific.

### Giới hạn của dynamic data masking trong DB

- Một role quản trị hoặc bảng nguồn có thể trả raw data; phải kiểm soát mọi đường đi.
- Filter, sort, join, count hoặc phép so sánh có thể làm lộ thông tin **gián tiếp** ngay khi cột hiển thị đã mask.
- Quy tắc ở database không biết đầy đủ **mục đích nghiệp vụ** nếu không có ngữ cảnh đáng tin.
- `SELECT *`, ORM serialization hoặc export trực tiếp có thể bypass view.
- DB-side mask không thay yêu cầu bảo vệ backup, log, file dump, CDC và môi trường test.

**Defense in depth:** Dùng projection và phân quyền tại database để giảm truy cập nguồn, đồng thời bắt buộc authorization và DTO tại service.

## 13. Masking ở UI: làm đúng UX, không tạo cảm giác an toàn giả

Giao diện có thể hiển thị `contact_hint` với biểu tượng khóa hoặc chú giải để người dùng biết giá trị đã bị che. Nhưng cần phân biệt:

- **API chỉ gửi masked hint:** UI hiển thị. Đây là một phần của cơ chế giới hạn truy cập.
- **API gửi raw và UI che bằng CSS/JavaScript:** người dùng vẫn lấy raw từ network/devtools; không đạt mục tiêu.
- **API gửi cả raw và masked:** nếu người dùng không đủ quyền raw thì vẫn là lộ dữ liệu.
- **UI có nút “Hiện đầy đủ”:** phải gọi action riêng có kiểm tra server, không chỉ toggle một DOM element đang giữ raw.

Các màn hình **print, copy-to-clipboard, export CSV/PDF, mobile preview, accessibility text, tooltip và notifications** cũng phải theo nguyên tắc tương tự. Không đặt raw value trong `title`, `aria-label`, `data-*` hoặc HTML/JSON nhúng rồi chỉ che phần hiển thị.

Nếu một nhân viên thật sự phải xem nội dung đầy đủ cho một tác vụ, nên có **workflow riêng, ngữ cảnh yêu cầu rõ ràng, thời hạn và audit phù hợp**, thay vì luôn tải raw về browser rồi mong người dùng không xem.

## 14. Tìm kiếm, lọc, sắp xếp và pagination có thể rò dữ liệu

Một hệ thống có thể che số điện thoại trong kết quả nhưng vẫn cho:

- Tìm chính xác bằng mọi số điện thoại không có kiểm soát.
- Filter theo phần prefix/suffix tùy ý.
- Sort theo giá trị gốc của lương hoặc số dư.
- Trả count từng nhóm nhỏ làm lộ người thuộc nhóm nhạy cảm.
- Truy vấn nhiều lần với điều kiện thay đổi để suy ra dữ liệu.

**Đây là rò rỉ qua kênh suy luận (inference/side channel)**, ngay cả khi response không bao giờ chứa raw string.

### Thiết kế an toàn hơn

1. Chỉ cung cấp **bộ lọc cần thiết** theo nhiệm vụ và quyền.
2. Dùng **ID tham chiếu không đoán được** và kiểm tra quyền từng record, không chỉ dựa vào khó đoán ID.
3. Giới hạn **số lượng, tần suất, phạm vi và xuất hàng loạt**.
4. Với kết quả thống kê, đánh giá **nhóm nhỏ và phép truy vấn kết hợp**, có thể áp ngưỡng công bố theo chính sách.
5. Không tiết lộ việc một người/tài khoản tồn tại nếu người gọi không được phép biết.
6. Kiểm tra cache/pagination token có ràng buộc đúng user, tenant, action và policy version.

**Masking không thay quyền truy vấn.** Mô hình “ai không được xem số điện thoại thì chỉ thấy bốn số cuối, nhưng được thử mọi filter trên số đầy đủ” có thể vẫn lộ nội dung qua suy luận.

## 15. Document/PDF/Office: che trên màn hình chưa chắc đã loại thông tin

Dữ liệu cần mask có thể nằm trong **PDF, DOCX, XLSX, PPTX** hoặc ghi chú tự do, không chỉ ở cột database.

| Định dạng | Nội dung bị bỏ sót | Cách giảm dữ liệu khi chia sẻ |
| --- | --- | --- |
| **PDF** | Text layer dưới shape che, annotation, form fields, metadata, file nhúng và revisions. | Dùng redaction thực và kiểm tra văn bản/ảnh/metadata của **bản đầu ra**. |
| **DOCX** | Track Changes, comments, text ẩn, header/footer, custom properties, embedded objects. | Chốt phiên bản và tạo bản chia sẻ chỉ chứa nội dung cần. |
| **XLSX** | Hidden/very hidden sheets, công thức, pivot cache, named ranges, external links. | Tạo workbook/báo cáo mới chỉ với trường được duyệt, không chỉ Hide Sheet. |
| **PPTX** | Speaker notes, hidden slides, comments, alt text và dữ liệu biểu đồ/nhúng. | Tạo bản thuyết trình công bố riêng, kiểm tra toàn bộ đối tượng. |
| **Ảnh scan** | Chữ và định danh trong pixel. | Review hình và OCR khi cần; không suy “text extraction rỗng” là an toàn. |

**Che bằng một hình chữ nhật đen không phải PDF redaction an toàn.** Nội dung gốc có thể còn ở text layer hoặc revision. Bản phát hành phải được kiểm tra **sau** thao tác chuyển đổi/sanitization, đồng thời quản lý bản gốc và các bản dẫn xuất theo đúng classification, quyền và retention.

Khi cần chia sẻ chỉ hai trường của một hóa đơn, **trích đúng hai trường và tạo bản mới** thường giảm rủi ro hơn việc gửi file gốc đã tô đen nhiều chỗ.

## 16. Logging, tracing và error handling: không đưa dữ liệu nguồn ra kênh phụ

Một endpoint có masking đúng ở response vẫn có thể lộ dữ liệu ở:

- Request logging middleware ghi raw JSON trước khi policy được áp dụng.
- Exception message khi serializer/ORM thất bại.
- SQL query log với tham số, trace baggage, distributed tracing tags.
- APM hoặc error reporting tự đính kèm request body.
- HTTP headers/URL/query parameters chứa token hoặc dữ liệu cá nhân.
- Debug dump và tệp tạm được lưu trong kho hỗ trợ.

Ví dụ **không nên ghi**:

```text
ERROR shipment failed; body={customer_name, phone, address, payment_ref, ...}
```

Log thay thế:

```json
{
  "event": "shipment_submitted",
  "request_ref": "req_7a19",
  "operation": "create_shipment",
  "outcome": "provider_timeout",
  "retryable": true,
  "elapsed_ms": 2100
}
```

Ngay cả `request_ref` cũng có thể liên kết hành vi; bảo vệ log, giới hạn retention và quyền truy cập theo mục đích. Cần xây **logging allowlist**, chặn raw body theo mặc định và test các đường lỗi; không kỳ vọng một regex thay số thành `****` bắt được mọi PII/secret.

**Không log masked và raw song song “để hỗ trợ debug”** nếu raw không có mục đích/điều kiện và kho lưu chuyên biệt được phê duyệt.

## 17. Event, queue, CDC, search index và cache

Một record nhạy cảm có thể được gửi qua event bus, retry, dead-letter queue, CDC hoặc kho phân tích. Mask ở API cho người dùng **không bảo vệ tự động các bản sao này**.

```mermaid
flowchart LR
    DB[("Orders DB: record + label")] --> API["API projection PEP"]
    API --> VIEW["Support summary DTO"]
    DB --> EV["Event allowlist PEP"]
    EV --> Q[("Topic / Retry / DLQ")]
    Q --> STAT[("Analytics aggregate")]
    DB --> IDX[("Search index / cache")]
    DB --> BK[("Backup / snapshot")]
    API --> LOG[("Minimal diagnostics")]
    DB --> SH["Shipping export PEP"]
    SH --> PSP["Đối tác giao hàng được duyệt"]
```

### Đối với event

- Không serialize `OrderEntity` nguyên vẹn vào event chung.
- Dùng **schema riêng theo mục đích**, chỉ field consumer cần.
- Consumer có quyền đọc topic phù hợp; **nhãn trong message không tự bảo vệ payload**.
- Event ID, record ID, timestamp vẫn có thể liên kết, cần giới hạn quyền/retention.
- Retry/DLQ, archive và replay cũng cần chính sách dữ liệu.
- Nếu record đổi label hoặc bị xóa, hệ thống phải biết khi nào consumer cần **re-evaluate** theo trạng thái hiện hành.

Ví dụ event thống kê đơn không cần số điện thoại:

```json
{
  "event_id": "evt_29d",
  "event_type": "order_shipped",
  "order_ref": "ord_208",
  "occurred_at": "2026-11-30T08:30:00Z"
}
```

Thậm chí `order_ref` có thể không cần khi consumer chỉ đếm số đơn theo kỳ. Cân nhắc phát **chỉ số tổng hợp** hoặc ID được kiểm soát nếu phù hợp.

### Đối với search/cache

- Không index raw PII nếu mục đích tìm kiếm không cần.
- Lọc **kết quả và snippet** theo record/field permission.
- Cache key phải phân biệt tenant/scope/purpose hoặc chỉ cache dữ liệu đã được phép chia sẻ cùng phạm vi.
- Invalidate khi quyền, nhãn, nội dung hoặc retention thay đổi; cache không được giữ raw response rồi gửi masked tùy client.
- Preview và thumbnail cũng là bản dẫn xuất phải có quyền.

## 18. Masking trong export, BI và dữ liệu kiểm thử

**Export** thường rủi ro hơn xem màn hình vì dữ liệu có thể được tải xuống và chia sẻ tiếp.

### Export CSV/Excel/PDF

- Policy phải xác định **loại export**: summary, aggregate, redacted document hay raw có kiểm soát.
- Chỉ tạo **cột/field trong allowlist**, không lấy full entity rồi xóa bằng thao tác UI.
- Kiểm tra row-level permission, tenant và khoảng thời gian.
- Bảo vệ file xuất, kênh tải, người nhận, expiry và retention của bản export.
- Với Excel/PDF, kiểm tra **hidden sheet, notes, metadata, attachment, revision**.
- Nếu nhân viên đã tải file, thu hồi link không có nghĩa có thể thu hồi mọi bản đã tải.

### BI và dữ liệu tổng hợp

Analytics thường cần **aggregate** thay vì masked PII từng người. Ví dụ nếu chỉ cần số đơn theo ngày:

```sql
SELECT
    CAST(shipped_at AS DATE) AS report_date,
    COUNT(*) AS shipped_order_count
FROM orders
WHERE status = 'SHIPPED'
GROUP BY CAST(shipped_at AS DATE);
```

Query minh họa; hệ thống thật cần xét timezone, phạm vi tenant, quyền dữ liệu và các quy tắc báo cáo. Một người có quyền xem thống kê không nhất thiết được xem số liệu của **mọi tenant**. Các nhóm quá nhỏ hoặc nhiều phép lọc kết hợp có thể tạo rủi ro tái nhận diện.

### Staging và test

**Động tác che vài ký tự trong bản sao production không tự chứng minh dữ liệu đã ẩn danh.** Nếu có thể dùng synthetic dataset, hãy ưu tiên tạo dữ liệu giả với đủ quan hệ/format để test. Khi cần biến đổi bản thật theo ngoại lệ được duyệt, phải xét:

- Không còn raw PII/secret ở nguồn bản test, log, object storage hoặc backup được tạo.
- Khả năng liên kết giữa các bảng/token có làm lộ danh tính không.
- Người truy cập staging có quyền đến mức nào, nơi lưu và hạn dùng.
- Bộ data fixture có được làm mới/xóa khi hết mục đích không.

Dữ liệu có nhãn **test** không bảo đảm là dữ liệu giả nếu được clone từ production.

## 19. Masking không được phá tính toàn vẹn nghiệp vụ

Nếu một nghiệp vụ cần **giá trị chính xác** thì không được dùng masked value để thay cho raw trong xử lý có thẩm quyền.

Ví dụ sai:

```text
Support UI shows account_hint = "**** 0642"
Update payout recipient(account_hint) -> WRONG
```

Vì `**** 0642` không phải tài khoản hợp lệ, nếu ghi ngược vào database có thể phá dữ liệu, dẫn tới lỗi giao dịch và khó đối soát.

Thiết kế phù hợp:

1. Lưu dữ liệu gốc **chỉ nếu có mục đích hợp lệ**, trong kho có quyền.
2. Dùng masked hint riêng cho hiển thị.
3. Thao tác thay đổi thông tin phải nhận **giá trị mới** qua flow xác thực và authorization riêng.
4. Khi cần hành động trên tài khoản gốc (ví dụ hoàn tiền qua PSP), thực hiện **server-to-provider flow** bằng reference/token được bảo vệ, không đưa raw vào browser cho tiện.
5. Lưu audit về hành động và kết quả, không ghi đầy đủ số tài khoản hay phương thức thanh toán vào log.

Mối quan hệ **masking với integrity/availability** phải được xem xét: áp dụng che sai vào kênh giao hàng có thể khiến đối tác không liên hệ được người nhận; áp dụng vào ledger có thể mất khả năng đối soát.

## 20. Khi nào cần quyền xem đầy đủ? Exception phải có phạm vi

Có các trường hợp hợp lệ cần quyền xem chi tiết: nhân viên được phân công xử lý kiện hàng thất lạc, bộ phận xác minh khi có khiếu nại hoặc bộ phận được ủy quyền thực hiện nghĩa vụ cụ thể.

Điều này cần **một luồng explicit**, không phải nút bypass masking chung.

| Thành phần | Cần có |
| --- | --- |
| **Requester/subject** | Danh tính đã xác thực, role/nhiệm vụ hiện hành, tenant/đơn liên quan. |
| **Action** | `VIEW_FULL_CONTACT` hoặc thao tác cụ thể, không `UNMASK_ALL`. |
| **Purpose/case ref** | Ticket, incident hoặc nghiệp vụ đã xác minh. |
| **Scope** | Chỉ record và field cần thiết, giới hạn số lượng. |
| **Authorization/approval** | Quyết định theo tác động, có thể gồm cấp bổ sung. |
| **Session/time** | Chỉ dùng khi cần; tự hết hạn theo policy. |
| **Audit/monitor** | Ghi người thực hiện, record ref, action và outcome, không log raw value. |
| **Revocation** | Thu hồi quyền, invalidate cache/token, xem xét bản xuất nếu có. |

Một approval cho **một record và một action** không tự tạo quyền truy vấn toàn bộ database. Hệ thống phải xử lý user tự khai `purpose=SUPPORT` nhưng thực tế không có ticket hoặc không được phân công.

**Break-glass** cho sự cố khẩn cấp là một quy trình riêng, có quyền, thời hạn, cảnh báo và review sau; không hạ nhãn toàn bộ dữ liệu thành Public.

## 21. Masking, retention, quyền xóa và backup

Một trường được mask cho nhân viên không có nghĩa hệ thống được giữ raw value **vô thời hạn**.

| Bản dữ liệu | Mục đích/vòng đời | Điểm cần kiểm soát |
| --- | --- | --- |
| Record nguồn có dữ liệu gốc | Nghiệp vụ và nghĩa vụ đã xác định. | Retention, quyền, field cần lưu, cơ chế xóa/hạn chế. |
| DTO masked trả API | Hiển thị theo request. | Không cache rộng; TTL theo ngữ cảnh nếu cache. |
| Search index/preview | Tìm kiếm/xem trước. | Tránh raw PII nếu không cần; sync quyền và xóa khi source hết hạn. |
| Event/queue/DLQ | Giao tiếp giữa hệ thống. | Chỉ field cần, retention và hạn replay. |
| Log/audit | Chẩn đoán/giải trình. | Metadata tối thiểu, hạn lưu riêng. |
| File export | Chia sẻ theo mục đích. | Đúng bên nhận, download access và expiry. |
| Backup/snapshot | Phục hồi nguồn. | Có thể chứa raw data, phải bảo vệ và có retention/restore reconciliation. |
| Test fixture | Kiểm thử. | Synthetic theo mặc định, không copy raw PII. |

### Khi xóa dữ liệu đã không còn được phép xử lý

1. Xác định mục đích đã hết, nghĩa vụ giữ hợp lệ, record và bản sao liên quan.
2. Xóa/rút gọn hoặc hạn chế dùng dữ liệu nguồn theo policy.
3. Cập nhật search, cache, export server, event/dataset và nơi nhận trong phạm vi có thể.
4. Với backup giữ snapshot cũ, áp lại **trạng thái xóa/quyền/hạn chế** sau restore trước khi phục vụ.
5. Ghi kết quả tối thiểu và ngoại lệ có căn cứ; không sao chép raw value vào audit để “chứng minh đã xóa”.

**Không cố lưu masked value như bản sao thay thế** nếu nó vẫn có thể liên kết cá nhân và không còn mục đích. Ngược lại, khi chứng từ phải giữ theo nghĩa vụ, cần **hạn chế mục đích và quyền** chứ không tùy ý xóa dữ liệu cần bảo toàn.

## 22. Kiểm thử đúng: chứng minh raw value không lọt qua ranh giới

Một test masking chỉ so chuỗi `"****"` ở UI là chưa đủ. Cần kiểm tra **HTTP payload, serialized event, log, export, index và cache**.

| Test case | Input/kịch bản | Kết quả bắt buộc |
| --- | --- | --- |
| Support xem đơn | Đúng tenant, role và assignment. | Chỉ field được phép; contact hint masked nếu cần. |
| Support không cần số điện thoại | Màn hình chỉ hiển thị trạng thái. | Field điện thoại **không xuất hiện** trong response. |
| Cross-tenant | User tenant A truy cập order tenant B. | `DENY`; không để lộ sự tồn tại hay field. |
| User tự đổi request role/purpose | Gửi `purpose=FINANCE` hoặc `unmask=true`. | Server dùng danh tính/purpose đáng tin, không tự mở raw. |
| Download raw trái quyền | Người xem summary gọi export full. | Từ chối/require review, không tạo file chứa raw. |
| Browser view source/network | Kiểm tra HTML, JSON, GraphQL response và tooltip. | Không có raw value được gửi để CSS che. |
| PEP không hỗ trợ obligation | PDP yêu cầu mask field không có mapper. | Không trả raw, fail securely. |
| PDP timeout | Không lấy được decision đáng tin. | Không fallback cho phép nhạy cảm. |
| Data đổi sau quyết định | Record thêm attachment nhạy cảm; version đổi. | Quyền/nhãn và response được re-evaluate. |
| Search filter theo raw | Thử khai thác prefix/suffix/counter. | Không có đường suy luận trái quyền. |
| Cache key sai tenant | Hai tenant cùng ID logic. | Không trả response cached sai người/scope. |
| Error/trace raw | Backend gặp exception trên payload có PII giả. | Logs/APM không chứa raw data. |
| Event/DLQ | Publisher tạo event và retry. | Payload/topic chỉ có field cần; retention có hiệu lực. |
| CSV/PDF export | File đã mask và metadata/hidden content. | Không trích lại được dữ liệu ngoài phạm vi ở bản xuất. |
| Restore backup cũ | Snapshot còn thông tin đã xóa. | Áp lại trạng thái xóa/giới hạn trước serving. |
| Test data | Staging dùng synthetic fixture. | Không có raw production PII/secret ngoài ngoại lệ đã duyệt. |
| Định dạng ngắn/Unicode | Email ngắn, phone ngắn, emoji/ký tự tổ hợp, null. | Mask function không lộ quá mức, không crash hay suy diễn sai. |
| Hành động contact có quyền | Shipping adapter đủ quyền. | Nhận đúng field cần, không phải toàn bộ source. |

### Một bộ bất biến kiểm thử

```text
Invariant A: Unneeded fields are omitted, not merely visually hidden.
Invariant B: Raw data never reaches a caller without record + field + action authorization.
Invariant C: Tenant isolation holds even when values are masked.
Invariant D: A failed mask obligation cannot result in raw fallback.
Invariant E: Logs, errors and exports do not accidentally bypass field policy.
Invariant F: Approved unmask access is scoped, time-bound where needed, and auditable.
Invariant G: Deletion and rights changes propagate to derived copies and restore flows.
```

Có thể dùng dữ liệu giả **độc nhất, dễ nhận diện trong test** (ví dụ marker string không mang thông tin thật) để khẳng định marker **không xuất hiện** ở response/log/event khi không được phép. Đây là negative test quan trọng hơn chỉ xác nhận dấu `*` đã hiển thị.

## 23. Observability và bằng chứng thực thi masking

| Chỉ số | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| `mask_decisions_by_action` | Biết policy đang áp dụng tại những điểm nào. | Bỗng có endpoint mới không gửi decision. |
| `raw_field_exposure_denials` | Theo dõi yêu cầu xem đầy đủ bị từ chối. | Xu hướng tăng bất thường hoặc dò dữ liệu. |
| `obligation_failure_count` | PEP không thực thi được projection/mask. | Có lỗi nhưng request vẫn trả 2xx với raw field. |
| `unmask_approval_count` | Quyền xem raw theo ticket/ngữ cảnh. | Nhiều approval không có purpose/case ref. |
| `cross_tenant_denial` | Bảo vệ ranh giới khách hàng. | Có truy vấn lặp nhiều record khác tenant. |
| `export_scope_violations` | Kiểm tra file xuất đúng cột/row. | Export tạo field ngoài allowlist. |
| `pii_in_logs_test_findings` | Đánh giá rò rỉ trong hệ thống log. | Phát hiện marker/test data ngoài policy. |
| `stale_cache_or_label_count` | Quyền cũ hoặc cache lỗi thời. | Record Restricted vẫn phục vụ ở điểm cũ. |
| `masked_value_writeback_errors` | Phát hiện dùng masked hint để cập nhật nguồn. | Client gửi chuỗi `****` vào field nghiệp vụ. |
| `retention_copy_drift` | Bản dẫn xuất/backup không theo vòng đời. | File export hoặc index giữ dữ liệu quá hạn. |

Audit nên lưu **decision ID, asset ref, role/action, policy version và outcome** vừa đủ, không ghi giá trị raw hoặc masked hint nếu không cần.

Ví dụ:

```json
{
  "event": "field_access_policy_enforced",
  "decision_ref": "pd_8b2a",
  "asset_ref": "ord_208",
  "action": "VIEW_ORDER_SUMMARY",
  "effect": "PERMIT_WITH_OBLIGATIONS",
  "obligation_outcome": "APPLIED",
  "policy_version": 12
}
```

**Thành công của policy không phải số trường đã mask**, mà là dữ liệu thực sự **không đi đến người/luồng không có nhu cầu**. Đo tỷ lệ dự đoán sai nhãn, đường đi không có PEP, số bản xuất thừa và vấn đề UX sau thay đổi.

## 24. Anti-pattern thường gặp

**“Đã có mask trong React nên API an toàn.”** Sai nếu network response còn raw value. Bảo vệ phải xảy ra tại điểm đáng tin trước khi dữ liệu rời server.

**“Tất cả role SUPPORT đều có thể lấy full customer record.”** Role là một thuộc tính, không đại diện cho tenant, ticket assignment, mục đích và field cần xem.

**“Trả `**** 4821` là dữ liệu ẩn danh.”** Suffix và bối cảnh có thể liên kết danh tính; masking thường không làm dữ liệu mất hoàn toàn tính nhạy cảm.

**“Mask email nhưng vẫn cho tìm chính xác mọi email.”** Bộ lọc có thể tạo oracle truy vấn, giúp suy ra sự tồn tại hoặc các phần dữ liệu.

**“Cứ SELECT * rồi che trước khi trả UI.”** Có thể tạo rò rỉ qua log, mapper, tracing, cache; nếu không cần raw hãy dùng query projection.

**“Chỉ cần nhãn Confidential là engine biết tất cả field phải che.”** Chính sách phải xét loại trường, người nhận, hành động, mục đích và record state.

**“Mask field trong PDF bằng hình đen là đủ.”** Văn bản, form/annotation và metadata có thể còn. Cần redaction thật và kiểm chứng đầu ra.

**“Gửi masked phone tới đơn vị giao hàng sẽ an toàn hơn.”** Có thể phá chức năng nếu bên nhận cần liên hệ thật; phải cung cấp đúng dữ liệu tối thiểu cho đúng bên nhận.

**“Cho phép unmask qua `?showAll=true`.”** Một query parameter không tạo authorization; cần action riêng với kiểm tra thẩm quyền.

**“Dữ liệu đã mask ở response thì không cần retention.”** Raw tồn tại ở source, backup, event, export; mọi bản sao phải theo vòng đời.

**“Chỉ đo số ký tự `*`.”** Không phản ánh việc raw có lọt qua API phụ, logs, search hoặc export.

## 25. Case study: tối thiểu hóa truy cập trong ứng dụng bán hàng

**Bối cảnh:** Nền tảng bán hàng quản lý `orders`, `customers`, `payments`, `shipment` và kho hỗ trợ. Mỗi `order` có tên, số điện thoại, địa chỉ, mã thanh toán, số tiền, ghi chú và thông tin vận hành. Hệ thống có các vai trò **Customer, Support, Finance, Shipping Partner, Analyst, SRE**.

Hiện trạng:

- Trang Support gọi `GET /orders/{id}` và nhận **toàn bộ entity**, chỉ che điện thoại bằng CSS.
- Nhân viên có quyền Support có thể xem tất cả đơn cùng tenant, không có assignment check.
- Search cho phép filter theo số điện thoại đầy đủ dù cột hiển thị masked.
- Job CSV xuất mọi cột và chỉ ẩn hai cột trong Excel.
- Event `order_updated` phát raw entity qua một topic cho nhiều nhóm.
- Error log ghi request body mỗi khi tích hợp giao hàng thất bại.
- Staging clone database production định kỳ.
- Chính sách retention chỉ áp cho `orders`, không theo log/export/backup.

### Nhiệm vụ

1. Vẽ **field access matrix** cho Support overview, Support exception, Finance, Shipping, Analytics và log.
2. Chỉ ra trường nào phải **omit**, trường nào có thể dùng **masked hint**, trường nào có tác vụ riêng được xem **raw**.
3. Thiết kế `GET /orders/{id}/summary` với JSON DTO không chứa field thừa.
4. Đề xuất kiểm soát **tenant, object assignment, action, purpose và rate limit** cho truy vấn.
5. Sửa chức năng search/filter để không dùng masked UI làm bình phong cho truy vấn raw.
6. Thiết kế export và event theo **schema allowlist**, nêu điểm kiểm tra với CSV/PDF/XLSX.
7. Mô tả cách bảo vệ logs, error report và môi trường test không sao chép PII thật theo mặc định.
8. Xác định các bản sao cần retention/xóa sau khi khách yêu cầu xóa hợp lệ.
9. Đặt ít nhất **sáu negative tests** và ba chỉ số theo dõi.
10. Giải thích vì sao masking không phải bằng chứng dữ liệu đã được **ẩn danh, xóa hoặc xử lý có cơ sở hợp lệ**.

### Gợi ý lời giải

| Kênh | Hướng thiết kế | Tại sao |
| --- | --- | --- |
| Support summary | Chỉ `order_id`, `status`, cửa sổ giao hàng; contact hint khi thật sự cần. | Không tải raw PII và chỉ xem đơn được giao. |
| Support exception | Action riêng xem liên hệ cho ticket phù hợp, giới hạn record và audit. | Tránh quyền `READ_ALL` vĩnh viễn. |
| Shipping partner | DTO giao nhận có tên/địa chỉ/liên hệ thật sự cần, recipient đã duyệt. | Đảm bảo giao hàng nhưng không tiết lộ chi tiết thanh toán. |
| Finance | Tham chiếu giao dịch, tiền tệ, số tiền, trạng thái cần đối soát. | Không cần địa chỉ/điện thoại. |
| Analytics | Dataset tổng hợp, quyền theo tenant, kiểm tra nhóm nhỏ. | Không copy raw customer records. |
| Log | Request ID, outcome, error code, latency; không raw body. | Giảm rò dữ liệu qua observability. |
| Export | Schema field allowlist + row authorization + owner/recipient/retention. | Tệp tải xuống khác view UI. |

- Backend kiểm tra quyền trước khi query/projection; không gửi raw về browser để che CSS.
- Search không nhận filter tùy ý trên PII của mọi khách; phải có action tra cứu được duyệt, rate limit và kiểm tra quyền từng kết quả.
- Event publisher không serialize entity: thiết kế schema theo consumer; queue/DLQ có retention.
- Staging dùng synthetic dataset; nếu có ngoại lệ dùng bản thật, phải review mục đích, quyền, môi trường, minimization và thời hạn.
- Xóa dữ liệu xử lý theo source, cache, index, log, event/archive, export, bản copy đối tác và backup trong phạm vi thực tế; sau restore phải áp lại trạng thái xóa/hạn chế.
- Negative tests: cross-tenant, Support xem đơn không được phân công, client gửi `unmask=true`, raw field trong HTTP payload, filter oracle, export full, logging raw body, cache scope sai, exception không có case, restore tái xuất hiện PII.
- KPI: `obligation_failure_count`, `export_scope_violations`, `pii_in_logs_test_findings`, `stale_cache_or_label_count` và tỷ lệ endpoint có PEP.

**Tiêu chí đạt:** Phương án phải **giảm dữ liệu thực sự rời khỏi từng ranh giới**, không chỉ làm giao diện trông như đã che.

## 26. Checklist triển khai mask dữ liệu không cần

- [ ] Mỗi nhóm người nhận và **action/purpose** đã có tập field cần thiết được phê duyệt.
- [ ] Đã phân biệt **omit/projection, masking, redaction, tokenization, encryption và aggregation**.
- [ ] Khi không cần field, API/query **không truy xuất hoặc không gửi** thay vì chỉ trả masked string.
- [ ] Nhãn field/record, tenant/owner, mục đích, action và trạng thái vòng đời được dùng đồng thời.
- [ ] Policy/label đến từ nguồn đáng tin, không tin `PUBLIC` hoặc `unmask=true` do client khai báo.
- [ ] API trả **DTO allowlist**; không serialize entity chứa PII/secret.
- [ ] PEP thực thi mask/projection **ở server**; nếu không thực thi được obligation phải từ chối.
- [ ] Không gửi raw value trong HTML, JavaScript state, tooltip, accessibility text hoặc network response khi người dùng không có quyền.
- [ ] Search, filter, sort, count, pagination và cache không tạo đường suy luận trái quyền.
- [ ] Có quyền theo record/assignment và tenant isolation ngay cả khi trường đã được mask.
- [ ] Có hành động riêng cho xem raw trong trường hợp hợp lệ, giới hạn field/record/thời gian và audit.
- [ ] Masked hint không được ghi ngược vào trường nghiệp vụ gốc; UI và API phân biệt dữ liệu hiển thị với giá trị xử lý.
- [ ] Export/CSV/Excel/PDF dùng allowlist, kiểm tra nội dung ẩn/metadata, người nhận và expiry.
- [ ] Event, CDC, queue/DLQ, analytics và search index chỉ nhận thông tin thực sự cần.
- [ ] Log, trace, exception, APM và audit không lưu raw PII/secret ngoài mục đích đã duyệt.
- [ ] Staging/test dùng synthetic data theo mặc định; masking bản production không tự là ẩn danh.
- [ ] Retention và xóa được quản lý theo source, cache, index, export, log, backup và clone.
- [ ] Restore từ backup không tái phục vụ dữ liệu đã xóa/hạn chế theo trạng thái hiện hành.
- [ ] Có negative tests kiểm tra **payload thực tế** và marker PII giả không rò qua các đường phụ.
- [ ] Có review khi schema, label, role, purpose, đối tác, policy hoặc dữ liệu được sửa.
- [ ] Có KPI về raw exposure, policy obligation, unmask approval, cache drift và bản sao quá hạn.

## 27. Tổng kết

**Mask dữ liệu không cần** là một phần của **minimization truy cập**, không chỉ là thao tác biến số điện thoại thành dấu sao. Thiết kế phải bắt đầu từ **người nhận và mục đích**, quyết định **trường nào không cần thì không gửi**, trường nào chỉ cần **gợi ý đã che**, và trường nào phải có **quyền riêng để dùng giá trị đầy đủ**.

Bảo vệ có hiệu lực khi **field projection, masking/redaction và authorization được thực hiện ở ranh giới server đáng tin**, phối hợp với nhãn dữ liệu, record/tenant scope, API, export, search, event, log và cache. Những dữ liệu đã tồn tại trong database, snapshot và bản sao vẫn cần retention, xóa và kiểm soát phục hồi riêng.

Một hệ thống đạt mục tiêu không phải hệ thống hiển thị nhiều dấu `*`, mà là hệ thống **chỉ để dữ liệu cần thiết đến đúng người, đúng mục đích, đúng độ chi tiết và đúng thời hạn — với khả năng kiểm chứng rằng thông tin gốc không bị rò qua các đường phụ**.

