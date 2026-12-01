# Data classification so với data labeling

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **data classification** (phân loại dữ liệu) và **data labeling** (gắn nhãn dữ liệu), đồng thời chỉ ra quan hệ giữa chúng.
2. Xây dựng một bộ mức độ nhạy cảm đơn giản, xác định tiêu chí và người chịu trách nhiệm phân loại.
3. Thiết kế metadata gắn nhãn đủ để hệ thống thực thi chính sách truy cập, masking, chia sẻ, lưu giữ và xóa dữ liệu.
4. Phân tích cách xử lý dữ liệu hỗn hợp, dữ liệu dẫn xuất, log, backup và môi trường kiểm thử khi nhãn thay đổi.
5. Nhận diện lỗi thường gặp: coi nhãn là biện pháp bảo vệ, dùng nhãn tùy tiện, phân loại dựa duy nhất vào tên cột, hoặc thu thập dữ liệu chỉ vì đã có nhãn.

## 1. Vì sao phải phân biệt hai khái niệm?

Trong một tổ chức, cùng một dữ liệu có thể xuất hiện trong cơ sở dữ liệu nghiệp vụ, tệp xuất báo cáo, dịch vụ API, log, kho phân tích, bản sao lưu và bộ dữ liệu kiểm thử. Muốn bảo vệ nhất quán, tổ chức cần biết **dữ liệu có ý nghĩa gì và rủi ro ra sao**, sau đó truyền tải quyết định đó tới các hệ thống có thể thực hiện kiểm soát.

Hai công việc liên quan nhưng khác nhau:

- **Data classification:** quá trình đánh giá dữ liệu dựa trên nội dung, bối cảnh sử dụng, tác động khi lộ lọt/sửa đổi/mất mát và chính sách tổ chức, rồi quyết định dữ liệu thuộc loại hoặc cấp độ bảo vệ nào. Kết quả chính là **quyết định phân loại**.
- **Data labeling:** quá trình **gắn biểu diễn có cấu trúc của quyết định hoặc thuộc tính dữ liệu** vào tài sản dữ liệu, bản ghi metadata, cột, đối tượng lưu trữ hay thông điệp; nhãn có thể được người dùng nhìn thấy hoặc được máy đọc để áp dụng quy tắc. Kết quả chính là **nhãn và vị trí lưu nhãn**.

Một hệ thống phát hiện cột chứa địa chỉ email có thể gợi ý loại dữ liệu **thông tin liên hệ cá nhân**. Người quản trị dữ liệu vẫn phải xét mục đích, phạm vi chia sẻ và hậu quả để quyết định mức **Confidential**. Sau đó công cụ catalog gắn nhãn tương ứng để hệ thống kiểm soát quyền biết rằng cột ấy không được xuất nguyên văn cho mọi người.

> **Phân loại trả lời: “Dữ liệu này cần được xử lý ở mức nào, vì sao?” Gắn nhãn trả lời: “Quyết định và đặc tính đó được biểu diễn ở đâu, dưới dạng nào để hệ thống dùng được?”**

Trong lĩnh vực machine learning, *data labeling* còn có nghĩa là gán nhãn đáp án cho dữ liệu huấn luyện (ví dụ “spam”/“không spam”). Bài này sử dụng nghĩa **security/governance labeling**: metadata phục vụ bảo vệ và quản trị vòng đời dữ liệu. Hai nghĩa không nên trộn lẫn.

## 2. So sánh trực tiếp

| Tiêu chí | Data classification | Data labeling |
|---|---|---|
| Câu hỏi chính | Dữ liệu nhạy cảm, quan trọng hoặc chịu ràng buộc đến mức nào? | Hệ thống ghi nhận và truyền đạt những thuộc tính đó bằng nhãn gì? |
| Bản chất | Quyết định quản trị và đánh giá rủi ro | Biểu diễn/đánh dấu metadata, đôi khi hiển thị trực quan |
| Đầu vào | Kiểm kê dữ liệu, nội dung, nguồn gốc, mục đích, pháp lý, tác động và ngữ cảnh sử dụng | Kết quả phân loại, taxonomy, quy tắc gắn nhãn, định danh tài sản và nguồn bằng chứng |
| Đầu ra | Ví dụ: Public, Internal, Confidential, Restricted; lý do và chủ sở hữu quyết định | Ví dụ: sensitivity=CONFIDENTIAL, data_category=PERSONAL_CONTACT |
| Đơn vị áp dụng | Dataset, hệ thống, tệp, bảng, cột, bản ghi, trường hoặc đối tượng | Metadata catalog, tag cột, thuộc tính tệp, object tag, nhãn tài liệu hoặc thuộc tính sự kiện |
| Người chịu trách nhiệm | Data owner, đơn vị nghiệp vụ và bộ phận quản trị/an toàn thông tin theo chính sách | Chủ tài sản, data steward, nền tảng dữ liệu hoặc công cụ tự động theo quyền được cấp |
| Kiểm soát chất lượng | Quyết định có đúng bối cảnh, nhất quán, giải thích được và được phê duyệt không? | Nhãn có đúng giá trị, đúng vị trí, cập nhật kịp, bảo toàn khi di chuyển và chống sửa trái phép không? |
| Thay đổi | Khi mục đích, nguồn, rủi ro, kết hợp dữ liệu hoặc quy định thay đổi | Khi quyết định đổi, tài sản biến đổi, nhãn hỏng hoặc phải đồng bộ sang hệ thống khác |
| Rủi ro nếu sai | Đánh giá thấp rủi ro hoặc áp đặt kiểm soát không cần thiết | Hệ thống tự động áp chính sách sai, bỏ sót dữ liệu hoặc tạo cảm giác an toàn giả |

**Quan hệ:** phân loại cung cấp ý nghĩa cho nhãn; nhãn làm cho kết quả phân loại có thể tìm kiếm, truyền tải và tự động áp dụng. Phát hiện mẫu dữ liệu và gắn nhãn sơ bộ có thể diễn ra **trước** bước phê duyệt phân loại; vì thế quy trình thực tế là một vòng lặp, không phải một đường thẳng bất biến.

**Nhãn không tự mã hóa, che giấu hoặc xóa dữ liệu.** Chỉ khi policy engine, lớp ứng dụng, kho lưu trữ và các công cụ vận hành sử dụng nhãn để thực thi quyền, masking, retention... thì nhãn mới hỗ trợ bảo vệ trên thực tế.

## 3. Cần phân loại theo những chiều nào?

### 3.1. Mức độ nhạy cảm/bảo vệ

Một tổ chức có thể dùng bộ mức minh họa sau. Tên mức và cách xử lý thực tế phải được ban hành trong chính sách nội bộ; đây **không phải** bảng phân hạng bắt buộc của một tiêu chuẩn hay luật cụ thể.

| Mức minh họa | Cách hiểu | Ví dụ theo bối cảnh | Kiểm soát gợi ý |
|---|---|---|---|
| **PUBLIC** | Được phép công khai theo quy trình | Tài liệu hướng dẫn đã phê duyệt đăng website | Quản lý toàn vẹn, phê duyệt phát hành, tránh lộ dữ liệu đính kèm |
| **INTERNAL** | Phục vụ hoạt động nội bộ, chưa duyệt công khai | Thống kê vận hành không chứa dữ liệu nhận diện | Xác thực, giới hạn người trong tổ chức, kiểm soát xuất dữ liệu |
| **CONFIDENTIAL** | Lộ lọt/sử dụng sai có thể gây thiệt hại đáng kể | Email khách hàng, danh sách đơn hàng kèm thông tin giao nhận | Quyền theo vai trò và mục đích, mã hóa, masking, audit |
| **RESTRICTED** | Cần bảo vệ chặt do hậu quả cao hoặc yêu cầu đặc thù | Bí mật xác thực, bản xuất chứa dữ liệu định danh rất nhạy cảm | Chỉ truy cập khi thật cần, giám sát, xử lý bí mật chuyên dụng, giới hạn bản sao |

Không thể kết luận rằng mọi email hoặc mọi số định danh đều có cùng mức trong mọi hoàn cảnh: dữ liệu thử đã tổng hợp, dữ liệu khách hàng thật, dữ liệu đã công khai hợp pháp và dữ liệu ghép với thông tin khác có bối cảnh rủi ro khác nhau. Ngược lại, một tập hợp các trường ít nhạy cảm có thể trở nên nhạy cảm khi ghép để tái nhận diện.

### 3.2. Loại dữ liệu và ràng buộc sử dụng

**Loại dữ liệu** khác **mức độ nhạy cảm**. Một asset có thể đồng thời có nhiều thuộc tính:

| Chiều metadata | Ví dụ giá trị | Câu hỏi hỗ trợ |
|---|---|---|
| sensitivity | CONFIDENTIAL | Cần mức bảo vệ nào? |
| data_category | PERSONAL_CONTACT, TRANSACTION | Nó chứa thông tin gì? |
| business_purpose | ORDER_FULFILLMENT | Được xử lý để làm gì? |
| owner | Định danh bộ phận/chủ sở hữu | Ai phê duyệt cách dùng? |
| access_scope | SUPPORT_ORDER_ASSIGNED | Ai được xem và trong điều kiện nào? |
| retention_policy_id | RET_ORDER_CONTACT_V1 | Giữ bao lâu, dựa trên chính sách nào? |
| sharing_rule | NO_EXTERNAL_EXPORT | Được truyền cho bên nào và với giới hạn gì? |
| location/lineage | Định danh nguồn và luồng biến đổi | Dữ liệu đến từ đâu, đã đi đâu? |
| review_state | PROPOSED, APPROVED, EXPIRED | Nhãn đã được xác nhận chưa? |

Đặc điểm cần lưu ý:

- Một **mức bảo vệ chính** giúp đưa ra quy tắc mặc định; các **nhãn bổ sung** mô tả loại dữ liệu, mục đích và điều kiện xử lý. Không dùng một danh sách tag tự do để thay thế quyết định có chủ sở hữu.
- “Có dữ liệu cá nhân”, “có bí mật đăng nhập”, “thuộc hợp đồng” hoặc “liên quan quy định” có thể là các cờ phục vụ đánh giá; bản thân một cờ chưa xác định đầy đủ mức bảo vệ và nghĩa vụ.
- Nhãn phải dựa trên từ điển có quản lý: định nghĩa, giá trị hợp lệ, thứ tự ưu tiên, phiên bản, chủ sở hữu, thời hạn rà soát. Tránh một nơi dùng **secret**, nơi khác dùng **sensitive**, nơi khác dùng **high** mà không có ánh xạ rõ ràng.

### 3.3. Phạm vi phân loại

Phân loại ở **mức bảng** nhanh nhưng dễ quá rộng; ở **mức cột** phù hợp để masking từng trường; ở **mức bản ghi** hữu ích khi cùng một bảng chứa các đối tượng với quyền truy cập khác nhau. Việc chọn mức chi tiết phải cân bằng rủi ro, năng lực công cụ và khả năng duy trì.

Ví dụ: bảng **customer_profiles** có trường định danh nội bộ và trường email cá nhân. Bảng có thể mang mức **CONFIDENTIAL** để kiểm soát xuất toàn bộ, trong khi trường email mang thêm nhãn **PERSONAL_CONTACT** để API che bớt khi hiển thị. Quyền xem một bản ghi cụ thể còn phụ thuộc nhân viên có được giao xử lý khách hàng đó hay không.

Khi một tệp chứa nhiều mức dữ liệu, áp dụng mặc định mức bảo vệ tương ứng với phần nhạy cảm nhất **hoặc** tách thành các phần được kiểm soát riêng nếu công cụ hỗ trợ an toàn. Không tự động hạ mức chỉ vì phần nhạy cảm có số lượng nhỏ.

## 4. Quy trình đi từ phân loại tới thực thi chính sách

~~~mermaid
flowchart TD
    A["Kiểm kê tài sản và luồng dữ liệu"] --> B["Phát hiện loại dữ liệu, nguồn và mục đích"]
    B --> C["Đánh giá tác động, rủi ro và quy định"]
    C --> D["Quyết định mức phân loại và phê duyệt"]
    D --> E["Gắn nhãn metadata có cấu trúc"]
    E --> F["Áp dụng quyền, masking, lưu giữ và chia sẻ"]
    F --> G["Giám sát, kiểm tra hiệu lực và audit"]
    G --> H{"Nguồn, mục đích hay rủi ro đổi?"}
    H -- "Có" --> B
    H -- "Không" --> G
    B -. "Phát hiện tự động gợi ý nhãn" .-> E
~~~

**Bước 1 — Kiểm kê.** Xác định asset ID, vị trí chính, dữ liệu đầu vào/đầu ra, người sở hữu, người xử lý, hệ thống tiêu thụ, bản sao, báo cáo và luồng chuyển ra ngoài.

**Bước 2 — Phát hiện.** Dùng schema, mô tả nghiệp vụ, kiểm tra mẫu có kiểm soát hoặc DLP/data discovery để tìm dữ liệu liên hệ, dữ liệu giao dịch, bí mật và thông tin được điều chỉnh. Công cụ phát hiện chỉ đưa ra tín hiệu; từ khóa tên cột không đủ để kết luận.

**Bước 3 — Ra quyết định phân loại.** Ghi lại mục đích xử lý, người có thể truy cập, hậu quả nếu dữ liệu bị lộ/sửa/mất, khả năng tái nhận diện và nghĩa vụ có liên quan. Data owner phê duyệt hoặc phân quyền phê duyệt theo chính sách.

**Bước 4 — Gắn nhãn.** Ghi mã phân loại, loại dữ liệu, mục đích, chính sách retention, chủ sở hữu, nguồn bằng chứng và thời điểm xác nhận ở nơi hệ thống kiểm soát đọc được. Sử dụng một mã định danh tài sản ổn định để tránh nhãn bị “mồ côi”.

**Bước 5 — Thực thi.** Kết hợp nhãn với danh tính, vai trò, thuộc tính người dùng, mục đích truy cập, môi trường và thao tác để cấp/chặn quyền; đồng thời cấu hình masking, sao chép, xuất dữ liệu, retention và xóa.

**Bước 6 — Rà soát.** Đối chiếu metadata với dữ liệu thực tế, kiểm tra luồng mới, thay đổi schema, phê duyệt nhãn mới và lưu dấu ai đã thay đổi quyết định, vào lúc nào, theo bằng chứng nào.

## 5. Ví dụ xuyên suốt: hệ thống bán hàng

Giả sử nền tảng thương mại điện tử xử lý đặt hàng, giao hàng và hỗ trợ khách hàng. Các quyết định dưới đây là **ví dụ chính sách**, có thể điều chỉnh khi biết mục đích và yêu cầu thực tế.

| Tài sản/trường | Đặc tính và mục đích | Classification đề xuất | Label có thể gắn | Hành vi cần thực thi |
|---|---|---|---|---|
| Trang hướng dẫn đổi trả đã duyệt | Nội dung phát hành công khai | PUBLIC | content_type=APPROVED_PUBLIC | Cho đọc công khai, bảo vệ quyền sửa |
| Tổng số đơn theo ngày, không thể truy ngược cá nhân | Báo cáo vận hành | INTERNAL | data_category=AGGREGATE; purpose=OPERATIONS | Chỉ người nội bộ phù hợp |
| orders.customer_email | Liên lạc để xử lý đơn | CONFIDENTIAL | data_category=PERSONAL_CONTACT; purpose=ORDER_FULFILLMENT | Nhân viên được phân công xem theo nhu cầu, che một phần ở giao diện chung |
| orders.shipping_address | Giao hàng cho đơn cụ thể | CONFIDENTIAL | data_category=PERSONAL_LOCATION; purpose=DELIVERY | Chỉ dịch vụ giao hàng và nhân sự liên quan, hạn chế xuất hàng loạt |
| secrets.payment_provider_key | Bí mật ứng dụng | RESTRICTED | data_category=SECRET; purpose=PAYMENT_INTEGRATION | Lưu trong secret manager; không đưa vào log, bản xuất hay dữ liệu kiểm thử |
| orders.order_id | Định danh tham chiếu đơn | INTERNAL hoặc cao hơn khi ghép dữ liệu | data_category=BUSINESS_IDENTIFIER | Không mặc định coi là vô hại khi có thể tra cứu hồ sơ cá nhân |

Cần phân biệt hai hoạt động:

- **Phân loại:** kết luận **orders.customer_email** có độ nhạy **CONFIDENTIAL** vì liên hệ một cá nhân và có rủi ro sử dụng sai; quyết định có người phê duyệt.
- **Gắn nhãn:** đặt **sensitivity=CONFIDENTIAL**, **data_category=PERSONAL_CONTACT**, **purpose=ORDER_FULFILLMENT** lên metadata của cột này hoặc định danh tương ứng trong catalog; hệ thống policy dùng các nhãn để ra quyết định.

Ví dụ về bản ghi metadata **không chứa email thực của khách hàng**:

~~~json
{
  "asset_id": "sales.orders.customer_email",
  "asset_type": "COLUMN",
  "classification": {
    "sensitivity": "CONFIDENTIAL",
    "decision_status": "APPROVED",
    "reason_code": "IDENTIFIABLE_CUSTOMER_CONTACT"
  },
  "labels": {
    "data_categories": ["PERSONAL_CONTACT"],
    "approved_purposes": ["ORDER_FULFILLMENT", "ASSIGNED_ORDER_SUPPORT"],
    "retention_policy_id": "RET_ORDER_CONTACT_V1",
    "sharing_policy_id": "SHARE_ORDER_CONTACT_V1"
  },
  "governance": {
    "owner_id": "data-owner-orders",
    "policy_version": "1.0",
    "reviewed_at": "2026-11-30"
  }
}
~~~

Đây là **metadata minh họa**, không phải chuẩn JSON bắt buộc. Tên khóa và giá trị phải thống nhất với hệ thống sử dụng. **retention_policy_id** là tham chiếu tới quy tắc được phê duyệt; bản thân chuỗi này chưa nói dữ liệu được lưu bao nhiêu ngày.

### 5.1. Từ nhãn tới hành động: ví dụ policy

Giả sử ứng dụng cần trả về email cho hai tình huống: nhân viên phụ trách đơn đang xử lý yêu cầu hỗ trợ và nhân viên xem báo cáo tổng hợp.

~~~text
function readCustomerEmail(actor, order, operation):
    asset = catalog.lookup("sales.orders.customer_email")
    if asset.classification.decision_status != "APPROVED":
        return DENY_AND_REVIEW

    if not actor.isAuthenticated:
        return DENY

    if operation == "EXPORT_BULK":
        return DENY_UNLESS_EXPLICITLY_APPROVED

    if actor.hasRole("ORDER_SUPPORT")
       and actor.isAssignedTo(order)
       and actor.purpose == "ASSIGNED_ORDER_SUPPORT":
        return ALLOW_WITH_AUDIT

    if actor.hasRole("REPORT_VIEWER"):
        return MASKED_VALUE_ONLY

    return DENY
~~~

Policy này chỉ minh họa ý tưởng: nhãn giúp xác định luật áp dụng, còn quyết định cuối cùng còn dựa vào người dùng, hành động, phạm vi đơn hàng và mục đích. Trong triển khai thật, kiểm tra quyền phải ở phía máy chủ và tại các điểm truy cập liên quan; không coi masking giao diện là cơ chế bảo vệ duy nhất.

## 6. Phân loại và gắn nhãn hỗ trợ data minimization như thế nào?

**Data minimization (tối thiểu hóa dữ liệu)** là chỉ thu thập, sử dụng, chia sẻ và giữ dữ liệu cần thiết cho mục đích đã xác định. Nó đặt câu hỏi khác với phân loại:

- **Có cần trường này không?** Nếu mục đích giao hàng chỉ cần tên người nhận, số liên lạc và địa chỉ giao, không tự động yêu cầu ngày sinh.
- **Có cần toàn bộ giá trị không?** Giao diện xác nhận có thể chỉ cần email đã che một phần, không cần bản rõ.
- **Có cần mọi người đều được xem không?** Hỗ trợ đơn hàng cụ thể chỉ nên đọc các bản ghi họ thực sự cần.
- **Có cần lưu mãi không?** Thời hạn và điều kiện xóa phải xuất phát từ mục đích, nghĩa vụ và chính sách retention, chứ không suy ra từ mức **CONFIDENTIAL**.
- **Có cần chuyển tới mọi hệ thống không?** Không nhân bản toàn bộ hồ sơ khách hàng sang công cụ phân tích hoặc log nếu chỉ cần thống kê.

Phân loại giúp nhận biết trường nào gây rủi ro; nhãn **purpose**, **data_category** và **retention_policy_id** giúp máy móc kiểm tra các ràng buộc đã quyết định. Tuy nhiên, việc gắn nhãn “PERSONAL_CONTACT” không tự động hợp thức hóa thu thập email, và xóa nhãn cũng không xóa dữ liệu gốc.

Ví dụ, khi tạo báo cáo số đơn theo khu vực: nếu chỉ cần số lượng đơn, hệ thống nên tổng hợp tại nguồn, loại bỏ email và địa chỉ chi tiết trước khi chuyển sang kho phân tích. Bộ dữ liệu mới cần được **đánh giá lại mức phân loại** trên cơ sở nguy cơ tái nhận diện, kích thước nhóm và khả năng kết hợp nguồn khác; không tự động đặt PUBLIC chỉ vì tên trường cá nhân đã bị loại bỏ.

## 7. Gắn nhãn ở đâu và nhãn đi theo dữ liệu ra sao?

Một nhãn hữu ích phải đi đến được nơi dữ liệu được sử dụng:

| Nơi lưu | Cách gắn nhãn thường gặp | Điểm cần kiểm tra |
|---|---|---|
| Data catalog | Metadata ở dataset/table/column | Asset ID, người phê duyệt, đồng bộ schema |
| CSDL | Phân loại cột, chính sách truy cập, catalog ngoài | Kiểm soát ở truy vấn, view, API; không dựa riêng vào chú thích |
| Object storage/tệp | Object tag, file label hoặc metadata cạnh tệp | Nhãn có được sao chép cùng object, đổi khi nội dung thay đổi? |
| API/sự kiện | Contract/schema và metadata theo trường | Người nhận có hiểu nhãn, có chặn xuất ngoài phạm vi? |
| BI/kho phân tích | Nhãn cột và dataset dẫn xuất | Có đường đi dữ liệu, masking và rà soát tái nhận diện? |
| Log/backup/test | Phân loại theo nguồn, nhãn kho lưu trữ, quy tắc sinh dữ liệu | Có lọt bản rõ, nhãn thất lạc hoặc kéo dài retention không? |

Một số nguyên tắc vận hành:

1. **Sao chép:** bản sao có thể thừa hưởng mức bảo vệ tối thiểu của nguồn cho tới khi được đánh giá lại; không mặc nhiên bỏ nhãn khi xuất CSV hoặc chuyển bucket.
2. **Kết hợp:** tập dữ liệu ghép có thể nhạy cảm hơn từng nguồn. Chạy đánh giá phân loại trên tập kết quả, có xét khả năng liên kết danh tính.
3. **Biến đổi:** masking, mã hóa, tokenization và tổng hợp có tác động khác nhau đến nguy cơ lộ dữ liệu. Không tự hạ mức chỉ vì có mã hóa: người giữ khóa giải mã vẫn có thể khôi phục bản rõ.
4. **Tách:** một phần dữ liệu đã loại bỏ thông tin nhạy cảm có thể được phân loại lại, nhưng phải dựa trên đánh giá và người có thẩm quyền, có lưu bằng chứng.
5. **Schema thay đổi:** cột mới, tên cột mới, pipeline mới hoặc mục đích mới phải kích hoạt rà soát; dùng nhãn cũ cho tài sản có nội dung đã đổi có thể gây cấp quyền sai.
6. **Nhãn vắng mặt/hết hạn:** đưa tài sản vào trạng thái cần phân loại hoặc áp dụng chế độ hạn chế an toàn theo chính sách. Không coi việc thiếu nhãn đồng nghĩa với **PUBLIC**.
7. **Bảo vệ metadata:** hạn chế quyền sửa nhãn, ghi audit, kiểm soát phiên bản và nguồn gốc nhãn. Nếu bất kỳ người dùng nào cũng có thể đổi **RESTRICTED** thành **PUBLIC**, toàn bộ hệ thống thực thi tự động có thể bị vô hiệu.

Ở các hệ thống không hỗ trợ mang nhãn trực tiếp cùng payload, cần cơ chế nối đáng tin cậy từ **định danh tài sản/field** sang catalog hoặc policy registry. Việc truyền nhãn qua nhiều nền tảng cũng cần quy tắc ánh xạ và xử lý nhãn không nhận diện được.

## 8. Các lớp dữ liệu dễ bị bỏ quên

### 8.1. Log và telemetry

Log là dữ liệu mới được tạo ra từ hoạt động của hệ thống; không được mặc định là **INTERNAL** chỉ vì đó là log. Nếu chứa token, địa chỉ giao hàng, nội dung yêu cầu hoặc email, log có thể mang mức bảo vệ tương đương hoặc cao hơn nguồn. Cách phòng ngừa tốt nhất là **không ghi các trường không cần thiết**; sau đó mới xét redaction/masking, giới hạn người đọc, retention ngắn phù hợp và kiểm soát xuất log.

Không đưa giá trị bí mật vào label hoặc tên tag (ví dụ **token=giá_trị_thật**). Nhãn nên mô tả **loại SECRET** và tham chiếu tới asset, tránh biến metadata thành kênh rò rỉ mới.

### 8.2. Backup và bản chụp

Bản sao lưu vẫn chứa dữ liệu được phân loại dù catalog của hệ thống nguồn đã thay đổi. Cần kiểm soát quyền truy cập, mã hóa, vị trí lưu, retention và phục hồi. Khi dữ liệu gốc bị xóa theo chính sách, phải có quy trình xử lý đối với bản sao lưu và bản phục hồi phù hợp yêu cầu kỹ thuật/pháp lý; không khẳng định xóa ở cơ sở dữ liệu chính đồng nghĩa toàn bộ bản sao đã biến mất ngay lập tức.

### 8.3. Dữ liệu thử và phát triển

Dùng dữ liệu tổng hợp hoặc đã loại bỏ thông tin nhận diện một cách được kiểm chứng khi có thể. Việc đổi tên khách hàng hoặc che một vài ký tự đơn lẻ không bảo đảm không thể tái nhận diện. Nếu môi trường kiểm thử buộc phải dùng dữ liệu thật, cần phân loại, phê duyệt, giới hạn truy cập và kế hoạch xóa tương ứng.

## 9. Tự động hóa hợp lý và kiểm soát chất lượng

Tự động hóa hữu ích nhất ở quy mô lớn: phát hiện kiểu dữ liệu, gợi ý nhãn, đánh dấu trường mới, lan truyền thông tin nguồn gốc, phát hiện asset thiếu nhãn và so sánh kết quả với chính sách. Dù vậy, quyết định có hậu quả cao cần cơ chế rà soát và phê duyệt phù hợp.

Có thể dùng một pipeline theo các trạng thái:

~~~text
DISCOVERED
    -> SUGGESTED      (công cụ phát hiện đưa ra loại dữ liệu và mức đề xuất)
    -> UNDER_REVIEW   (data steward/owner kiểm tra bối cảnh)
    -> APPROVED       (quyết định hợp lệ; policy có thể sử dụng)
    -> STALE          (schema, mục đích, nguồn hoặc thời hạn rà soát đổi)
    -> UNDER_REVIEW   (đánh giá lại)
~~~

Không để **SUGGESTED** được hiểu là **APPROVED** ở các đường cấp quyền nhạy cảm. Nếu hệ thống chưa có mức phân loại xác thực, cần áp dụng chính sách mặc định an toàn theo mức rủi ro và báo cho chủ sở hữu.

Các chỉ số đánh giá nên bao gồm:

- **Coverage:** tỷ lệ asset trọng yếu có phân loại đã duyệt và nhãn đọc được bởi hệ thống thực thi.
- **Freshness:** tỷ lệ nhãn còn hiệu lực sau khi schema, pipeline hoặc mục đích thay đổi.
- **Precision/recall của công cụ phát hiện:** mức cảnh báo nhầm và bỏ sót khi so với mẫu được xác nhận; đặc biệt chú ý **false negative** với dữ liệu nhạy cảm.
- **Propagation:** tỷ lệ bản sao/dữ liệu dẫn xuất có nhãn và lineage phù hợp.
- **Policy enforcement:** tỷ lệ kiểm soát thử nghiệm hoạt động đúng trong các kịch bản được cấp quyền, bị từ chối, xuất hàng loạt và masking.
- **Review/audit:** tỷ lệ quyết định có owner, lý do, chính sách/phiên bản, thời điểm phê duyệt và khả năng truy vết.

Ví dụ: “100% cột đã có tag” không chứng minh chương trình phân loại tốt nếu tag sai hoặc mọi truy cập vẫn được phép.

## 10. Các sai lầm cần tránh

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Đồng nhất data classification với data labeling | Gắn tag xong nhưng chưa có đánh giá rủi ro và người chịu trách nhiệm | Quy định rõ quyết định phân loại, người phê duyệt và metadata biểu diễn |
| Gọi mọi dữ liệu cá nhân là một mức duy nhất | Bỏ qua bối cảnh, mục đích, độ nhạy khác nhau và khả năng ghép | Đánh giá mức nhạy cảm cùng loại dữ liệu và điều kiện sử dụng |
| Dựa vào tên cột như **email**, **id** để kết luận | Nhầm dữ liệu mẫu, bỏ sót trường có tên khó nhận diện | Kết hợp schema, phát hiện có kiểm soát, nguồn, tác động và xác nhận nghiệp vụ |
| Dùng tag tự do, trùng nghĩa | Policy engine không hiểu hoặc ánh xạ sai | Dùng taxonomy, tên chuẩn, phiên bản và giá trị hợp lệ |
| Coi nhãn là biện pháp bảo mật đầy đủ | Dữ liệu vẫn lộ qua SQL, API, export, backup hoặc log | Áp dụng kiểm soát tại các điểm truy cập và sao chép thực tế |
| Cho phép tự ý sửa/hạ mức | Có thể “rửa nhãn” để né kiểm soát | Chỉ cho thay đổi khi có quyền, lý do, phê duyệt và audit |
| Mặc định dữ liệu không nhãn là PUBLIC | Asset mới hoặc pipeline mới bị lộ ngay | Đánh dấu cần xem xét, áp dụng kiểm soát mặc định an toàn |
| Giữ dữ liệu vô thời hạn vì đã phân loại | Vi phạm nguyên tắc tối thiểu hóa và tăng rủi ro | Gắn mục đích, retention policy, trách nhiệm xóa và xử lý bản sao |
| Hạ mức tự động sau masking/tổng hợp | Vẫn có thể tái nhận diện hoặc truy ngược | Đánh giá hiệu quả biến đổi và dữ liệu còn liên kết được |

## 11. Thực hành: quyết định rồi mới gắn nhãn

**Bài tập.** Hệ thống bán hàng chuẩn bị tạo ba tài sản:

- **A:** bảng xuất gồm email, địa chỉ nhận hàng và thời điểm mua từng đơn để một đối tác phân tích tần suất đặt hàng.
- **B:** báo cáo tổng số đơn theo tháng, không có định danh cá nhân, nhưng chỉ dùng trong buổi họp vận hành.
- **C:** tệp cấu hình chứa khóa API thanh toán phục vụ dịch vụ backend.

Với mỗi tài sản, hãy ghi: **(1)** có thực sự cần tất cả trường cho mục đích không, **(2)** mức phân loại đề xuất và lý do, **(3)** các nhãn tối thiểu cần thiết, **(4)** kiểm soát tương ứng.

**Lời giải tham khảo:**

| Tài sản | Phân loại và giảm dữ liệu | Nhãn gợi ý | Kiểm soát |
|---|---|---|---|
| A | Dữ liệu nhận diện từng đơn có thể là **CONFIDENTIAL**; mục đích phân tích tần suất chưa chứng minh cần email/địa chỉ. Nên tạo số liệu tổng hợp hoặc dữ liệu giảm nhận diện theo tiêu chí đã duyệt, rồi đánh giá lại tập mới. | PERSONAL_CONTACT, TRANSACTION, ANALYTICS_PURPOSE, sharing_policy_id | Hạn chế xuất bản thô, phê duyệt đối tác và mục đích, ghi audit; chỉ chia sẻ phần cần thiết |
| B | Có thể là **INTERNAL**, nếu kiểm tra không thể truy ngược cá nhân và không có yếu tố kinh doanh bí mật làm tăng mức. | AGGREGATE, OPERATIONS | Xem theo quyền nội bộ, bảo vệ tính toàn vẹn |
| C | **RESTRICTED** vì là bí mật có thể cấp quyền vào hệ thống thanh toán. | SECRET, PAYMENT_INTEGRATION | Chuyển vào secret manager, quản lý vòng đời/luân chuyển khóa, không đưa vào repository/log, giới hạn quyền |

Lời giải không thay thế quyết định của data owner: quy tắc pháp lý, hợp đồng, loại khách hàng, mức độ kết hợp dữ liệu và môi trường vận hành có thể dẫn đến mức xử lý khác.

**Câu hỏi tự kiểm tra:**

1. Một cột có nhãn **PERSONAL_CONTACT** nhưng **classification** chưa duyệt. Có nên tự động cho phép mọi nhân viên đọc không? **Không**; loại dữ liệu không thay cho quyết định truy cập và việc thiếu phê duyệt cần xử lý an toàn.
2. Một dataset đã mã hóa và có nhãn **RESTRICTED** có cần giới hạn quyền nữa không? **Có**; người nắm khóa, bản giải mã và dữ liệu xuất ra vẫn có rủi ro.
3. Một tệp tổng hợp từ dữ liệu khách hàng có thể được hạ từ **CONFIDENTIAL** xuống **INTERNAL** không? **Có thể**, nhưng chỉ sau khi xác minh khả năng tái nhận diện, mục đích, khả năng ghép nguồn và được phê duyệt.
4. Gắn nhãn retention đã hoàn tất nghĩa vụ xóa chưa? **Chưa**; cần tiến trình xóa, xử lý bản sao, giám sát lỗi và bằng chứng thực thi.

## 12. Checklist triển khai cho một module bảo vệ dữ liệu

Trước khi đưa cơ chế phân loại và gắn nhãn vào môi trường thật, nhóm triển khai nên xác nhận:

- [ ] Có danh mục tài sản dữ liệu, owner, nguồn, luồng di chuyển và bản sao quan trọng.
- [ ] Có taxonomy mức nhạy cảm, loại dữ liệu, mục đích sử dụng và trạng thái phê duyệt được định nghĩa nhất quán.
- [ ] Có quy tắc xác định phân loại và trách nhiệm đánh giá/rà soát, kể cả khi dữ liệu kết hợp hoặc mục đích thay đổi.
- [ ] Nhãn được lưu ở dạng có cấu trúc, truy xuất được bằng định danh ổn định và được bảo vệ khỏi sửa trái phép.
- [ ] Policy engine hoặc lớp kiểm soát thực sự sử dụng nhãn cùng ngữ cảnh người dùng/hành động để hạn chế truy cập, masking và xuất dữ liệu.
- [ ] Thiết kế thu thập chỉ lấy dữ liệu cần cho mục đích; retention và xóa có chính sách rõ ràng.
- [ ] Log, backup, bản sao, dữ liệu dẫn xuất và dữ liệu kiểm thử được đưa vào phạm vi quản trị.
- [ ] Có cơ chế kiểm tra nhãn thiếu/hết hạn, cập nhật theo lineage và đo lường hiệu quả thực thi.

Khi kết hợp đúng, **classification** tạo ra quyết định bảo vệ có căn cứ, **labeling** biến quyết định ấy thành metadata có thể áp dụng xuyên hệ thống, và **minimization** giảm lượng dữ liệu cùng thời gian tồn tại cần bảo vệ. Ba hoạt động hỗ trợ lẫn nhau nhưng mỗi hoạt động có mục đích và bằng chứng hoàn thành riêng.
