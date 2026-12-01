# Confidential — mức dữ liệu mật trong hệ thống phân loại

## 1. Confidential là gì?

Trong chính sách **phân loại mức độ nhạy cảm**, `Confidential` (thường dịch là **Mật**) là nhãn dành cho thông tin mà việc truy cập, tiết lộ, sửa đổi hoặc chia sẻ trái phép có thể gây **thiệt hại đáng kể** cho tổ chức, cá nhân hoặc đối tác. Dữ liệu chỉ nên được sử dụng bởi những người và hệ thống **thực sự cần** để thực hiện mục đích đã được phê duyệt.

Ví dụ: một báo cáo doanh thu chi tiết chưa công bố có thể là `Confidential` vì tiết lộ năng lực kinh doanh, chiến lược giá hoặc thông tin hợp đồng. Dữ liệu đơn hàng có mã khách hàng có thể là `Confidential` khi người đọc có khả năng nối mã đó với danh tính hoặc lịch sử giao dịch. Tùy tác động, một số trường cùng bảng như số điện thoại, địa chỉ cụ thể, thông tin xác thực hoặc mã thanh toán có thể phải xếp ở mức **cao hơn**, ví dụ `Restricted`.

**Confidential là nhãn theo chính sách nội bộ**, không phải một phân loại pháp lý tự động áp dụng cho mọi dữ liệu. Một dữ liệu được gắn nhãn `Confidential` vẫn có thể thuộc phạm vi điều chỉnh của quy định bảo vệ dữ liệu cá nhân hoặc nghĩa vụ bảo mật theo hợp đồng.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, mức Confidential liên kết trực tiếp với:

- **Inventory:** biết thông tin mật đang tồn tại ở bảng, kho lưu trữ, log, bản sao hay đối tác nào.
- **Purpose limitation:** xác định mục đích được phép dùng dữ liệu, ai chịu trách nhiệm và trường nào cần cho mục đích đó.
- **Minimization:** hạn chế thu thập, truy vấn, chia sẻ và giữ dữ liệu nhiều hơn mức cần thiết.
- **Technical controls:** áp dụng phân quyền, masking, mã hóa, giám sát và quản lý xuất dữ liệu.
- **Lifecycle:** giới hạn lưu giữ và thực hiện xóa hoặc xử lý phù hợp đến các bản sao, export và môi trường kiểm thử.

Sau bài học, người học có thể xác định khi nào một dataset là Confidential, so sánh mức này với các mức lân cận, viết chính sách sử dụng và chuyển nhãn thành kiểm soát ở database, API, pipeline và nơi chia sẻ.

## 2. Vị trí của Confidential trong thang phân loại

Một hệ thống nội bộ có thể dùng bốn mức theo mức độ nhạy cảm tăng dần:

| Mức | Nội dung điển hình | Tác động khi tiết lộ ngoài phạm vi | Hướng bảo vệ |
|---|---|---|---|
| **Public — Công khai** | Danh mục sản phẩm đã công bố, thông cáo đã phát hành | Thường thấp về tính bí mật; vẫn cần bảo đảm tính đúng đắn | Duyệt trước khi công bố, kiểm soát tính toàn vẹn |
| **Internal — Nội bộ** | Hướng dẫn vận hành chung, lịch công tác nội bộ không nhạy cảm | Ảnh hưởng hạn chế, nhưng không dành cho công chúng | Xác thực, quyền nhân sự, hạn chế công bố |
| **Confidential — Mật** | Giá mua nội bộ, dữ liệu kinh doanh chi tiết, thông tin khách hàng có thể liên kết | Thiệt hại đáng kể về kinh doanh, riêng tư, uy tín hoặc quan hệ đối tác | Quyền tối thiểu, giới hạn mục đích, mã hóa, kiểm soát chia sẻ và audit |
| **Restricted — Hạn chế** | Bí mật xác thực, dữ liệu có tác động rất cao khi lộ, thông tin cá nhân hoặc tài chính đòi bảo vệ đặc biệt theo chính sách | Tác động nghiêm trọng, phạm vi truy cập cần được kiểm soát chặt nhất | Cách ly quyền, kiểm soát theo tác vụ và dữ liệu, quản lý khóa nghiêm ngặt, phê duyệt truy cập đặc biệt |

Bảng chỉ là **mô hình tham khảo**. Trong tổ chức có ba mức hoặc dùng tên khác, hãy xác định Confidential qua **tiêu chí tác động và kiểm soát**; không suy ra rằng hai tổ chức dùng cùng tên nhãn thì có cùng quy tắc.

### 2.1. Ranh giới Internal ↔ Confidential

Một tài liệu nội bộ chưa công bố **chưa chắc** là Confidential. Hãy hỏi: nếu một người ngoài tổ chức nhận được tài liệu, tác động cụ thể là gì?

- Danh sách tên nhóm kỹ thuật và quy trình họp chung có thể ở mức `Internal`.
- Bảng chiết khấu riêng từng khách hàng doanh nghiệp có thể là `Confidential` vì tiết lộ chiến lược giá hoặc điều khoản hợp đồng.
- Chỉ số doanh thu đã được làm tròn và phát hành rộng rãi có thể đủ điều kiện `Public`; báo cáo chi tiết theo khách hàng và vùng chưa công bố có thể vẫn là `Confidential`.

Không xếp mọi dữ liệu không công khai là Confidential theo thói quen, vì điều đó làm cấp nhãn quá rộng, khó thực thi và khó ưu tiên bảo vệ nơi thực sự có nguy cơ cao.

### 2.2. Ranh giới Confidential ↔ Restricted

Cùng một dataset có thể chứa trường ở hai mức khác nhau:

- `orders.order_total` và `orders.customer_id` có thể là Confidential khi gắn với giao dịch và có thể nối danh tính.
- `orders.delivery_address` và `customers.phone` thường cần đánh giá ở mức bảo vệ cao hơn vì trực tiếp liên hệ hoặc định vị con người.
- `payment_token` cần đánh giá khả năng sử dụng hoặc tra ngược. Nếu có thể dùng để thực hiện giao dịch, không được coi là “ít nhạy cảm” chỉ vì không phải số thẻ gốc.
- Mật khẩu, khóa API hoặc khóa mã hóa không nên xử lý như dữ liệu kinh doanh thông thường; nên tuân theo chính sách bảo vệ bí mật riêng và mức cao nhất phù hợp.

Không có công thức cố định “PII luôn là Restricted” hoặc “mã khách hàng luôn là Confidential”. Nhãn phụ thuộc khả năng nhận diện, rủi ro sử dụng sai, hậu quả và biện pháp bảo vệ hiện hữu. Một mã định danh có thể trở thành rất nhạy cảm khi tồn tại công cụ tra cứu hoặc bảng nối dễ truy cập.

## 3. Tiêu chí quyết định nhãn Confidential

Phân loại phải dựa vào **ý nghĩa và bối cảnh sử dụng**. Kiểu SQL như `VARCHAR`, `INTEGER` hoặc `UUID` không quyết định độ nhạy cảm.

### 3.1. Các chiều tác động cần xem xét

| Chiều đánh giá | Câu hỏi thực tế | Ví dụ dấu hiệu Confidential |
|---|---|---|
| **Tác động kinh doanh** | Lộ dữ liệu có gây bất lợi cạnh tranh, thương lượng hoặc tài chính? | Giá nhập, lợi nhuận theo đối tác, kế hoạch chưa công bố |
| **Riêng tư và liên kết** | Có nhận diện trực tiếp/gián tiếp hoặc suy ra hành vi một cá nhân? | Mã khách hàng gắn với lịch sử mua hàng |
| **Cam kết với đối tác** | Hợp đồng có yêu cầu giới hạn người nhận và mục đích không? | Bảng điều khoản thương mại không dành công khai |
| **Rủi ro lạm dụng** | Ai đó có thể lợi dụng dữ liệu để thao túng, lừa đảo hoặc suy luận? | Trạng thái giao dịch chi tiết kèm định danh |
| **Độ nhạy cảm theo ngữ cảnh** | Kết hợp với nguồn khác có tăng rủi ro? | Mã định danh + vị trí + thời điểm mua |
| **Tính toàn vẹn** | Sửa dữ liệu trái phép có gây quyết định sai quan trọng? | Bảng giá ưu đãi, hạn mức áp dụng |
| **Nghĩa vụ lưu giữ/chia sẻ** | Có giới hạn sử dụng hoặc người nhận theo chính sách/hợp đồng? | Dữ liệu chỉ được dùng để thực hiện đơn hàng |

Việc xét tác động tới **tính bí mật, toàn vẹn và sẵn sàng** có ích cho lựa chọn kiểm soát, nhưng nhãn Confidential thường tập trung vào **mức độ cần hạn chế tiếp cận nội dung**. Một dataset `Public` vẫn có thể yêu cầu tính sẵn sàng rất cao; không tự nâng thành Confidential chỉ vì downtime gây tổn thất.

### 3.2. Quy tắc ra quyết định thực hành

1. Xác định **dataset hoặc trường** và mô tả ý nghĩa nghiệp vụ.
2. Liệt kê đối tượng có thể bị ảnh hưởng: khách hàng, đối tác, tổ chức.
3. Xác định **những người có thể đọc/nối/khai thác**, không chỉ người sở hữu database.
4. Mô tả tác động hợp lý khi dữ liệu bị đọc sai, chia sẻ sai hoặc thay đổi.
5. Đối chiếu tiêu chí của các mức `Internal`, `Confidential` và `Restricted` trong chính sách tổ chức.
6. Ghi **lý do**, chủ sở hữu và ngày xác minh nhãn.
7. Khi chưa xác định được hoặc thấy khả năng tác động cao hơn, áp kiểm soát thận trọng và yêu cầu đánh giá chuyên môn trước khi hạ nhãn.

Nếu kết quả phân loại phụ thuộc vào việc dữ liệu đã được che, làm tròn hoặc tổng hợp, phải ghi **phép biến đổi và giới hạn sử dụng**. Không chỉ ghi “Confidential” rồi bỏ qua khả năng tái nhận dạng từ các bảng khác.

## 4. Ví dụ phân loại theo bảng, cột và dữ liệu phái sinh

Giả sử hệ thống bán hàng có các bảng:

~~~text
customers(
    customer_id, full_name, email, phone, city
)
orders(
    order_id, customer_id, order_total, status, placed_at, delivery_address
)
commercial_terms(
    partner_id, product_id, negotiated_discount, contract_end
)
product_catalog(
    product_id, display_name, published_price
)
~~~

Một ma trận **minh họa**:

| Đối tượng | Loại thông tin | Nhãn đề xuất | Cơ sở quyết định |
|---|---|---|---|
| `product_catalog.display_name` | Tên sản phẩm đã công bố | Public | Nội dung được duyệt xuất bản |
| `product_catalog.published_price` | Giá niêm yết công khai | Public | Thông tin công bố cho người mua |
| `commercial_terms.negotiated_discount` | Chiết khấu riêng của đối tác | Confidential | Tiết lộ điều khoản thương mại |
| `commercial_terms.contract_end` | Điều kiện hợp đồng chưa công bố | Confidential | Ảnh hưởng quan hệ thương mại |
| `customers.customer_id` | Định danh gián tiếp | Confidential, tùy khả năng liên kết | Có thể nối với hồ sơ, giao dịch |
| `orders.order_total` kèm `customer_id` | Giá trị giao dịch gắn cá nhân | Confidential hoặc cao hơn theo rủi ro | Tiết lộ lịch sử chi tiêu |
| `orders.status` kèm `customer_id` | Trạng thái đơn hàng liên kết | Confidential | Suy ra hoạt động mua bán |
| `customers.city` trong hồ sơ khách hàng | Vùng địa lý có thể nối cá nhân | Confidential hoặc theo chính sách cụ thể | Kết hợp với dữ liệu khác làm tăng độ nhạy cảm |
| `customers.email`, `customers.phone` | Liên hệ trực tiếp | Restricted trong ví dụ chính sách | Có khả năng nhận diện và liên hệ |
| `orders.delivery_address` | Địa chỉ giao nhận cụ thể | Restricted trong ví dụ chính sách | Có thể xác định nơi ở hoặc nơi nhận |
| Báo cáo `monthly_revenue_by_region` đã tổng hợp | Chỉ số theo tháng/vùng | Internal hoặc Confidential tùy nội dung | Vẫn có thể nhạy cảm về kinh doanh hoặc nhóm quá nhỏ |

Đây không phải nhãn bắt buộc. Ví dụ `order_total` trong báo cáo đã công bố giá bán sản phẩm không đồng nhất với `order_total` gắn với đơn hàng cá nhân.

### 4.1. Phân loại ở nhiều cấp

| Cấp | Mục đích áp nhãn | Chú ý với Confidential |
|---|---|---|
| **Database/schema** | Chính sách bảo vệ mặc định cho vùng chứa | Có thể chứa nhiều bảng và mức dữ liệu khác nhau |
| **Dataset/bảng** | Owner, retention, quyền, phân vùng | Bảng có cột Restricted không nên được xử lý toàn bộ như chỉ Confidential |
| **Cột/thuộc tính** | Chọn dữ liệu được trả hoặc che | Phù hợp để tách `order_total` khỏi `delivery_address` |
| **Dòng/bản ghi** | Phạm vi tenant, chủ đơn, hợp đồng hoặc vụ việc | Hai vai trò xem cùng cột nhưng khác bản ghi |
| **Tổ hợp/kết quả JOIN** | Đánh giá thông tin tạo ra sau khi nối | Dữ liệu có thể nhạy cảm hơn từng nguồn riêng |
| **Báo cáo/export** | Quyết định mức bảo vệ của bản sao đầu ra | Phải kiểm tra nhóm nhỏ, liên kết và quyền người nhận |

**Quy tắc thực thi thận trọng:** nếu vùng chứa có dữ liệu ở mức cao hơn, chính sách mặc định của vùng đó phải bảo vệ các trường nhạy cảm nhất. Có thể tạo một view hoặc dataset phái sinh chỉ gồm trường được phép và đánh giá lại mức bảo vệ **dựa trên nội dung thực tế của đầu ra**. Việc cắt bỏ email không đương nhiên hạ được nhãn nếu vẫn có mã người dùng và giao dịch chi tiết.

### 4.2. Cấp nhãn theo ngữ cảnh

Một bảng dữ liệu giao dịch có thể Confidential khi chỉ một số nhân viên được xem. Khi chia sẻ ra ngoài, cùng tập dữ liệu đó cần được đánh giá lại vì:

- Người nhận có thêm dữ liệu nguồn khác để nối định danh.
- Tập dữ liệu có chứa một nhóm rất nhỏ, làm lộ thuộc tính cá nhân.
- Bên nhận có thể dùng dữ liệu cho mục đích khác mục đích ban đầu.
- Vị trí lưu hoặc hệ thống xử lý của bên nhận có quyền và retention khác nguồn.

Phân loại là một phần của quản trị dữ liệu đang vận động; không phải thao tác một lần khi tạo bảng.

## 5. Hồ sơ nhãn Confidential trong data inventory

Mỗi dataset Confidential nên có một bản ghi metadata đủ để **biến nhãn thành hành động**. Mẫu sau chỉ minh họa cấu trúc, không phải cấu hình chuẩn của một công cụ:

~~~yaml
dataset_id: commerce.partner_terms
owner: commercial_operations
classification: confidential
description: Dieu khoan thuong mai chua cong bo voi doi tac
source_location: loc-commerce-db
data_fields:
  - name: partner_id
    classification: confidential
    category: indirect_business_identifier
  - name: negotiated_discount
    classification: confidential
    category: commercial_terms
  - name: contract_end
    classification: confidential
    category: agreement_metadata
purposes:
  - contract_execution
  - approved_financial_reporting
approved_readers:
  - contract_service
  - commercial_analyst
controls:
  authentication: required
  access_model: least_privilege
  export_policy: approval_required
  encryption_in_transit: required
  encryption_at_rest: required
  audit: metadata_only
retention:
  policy_ref: policies/commercial-terms
  trigger: contract_and_obligation_review
  exceptions: documented_and_time_bounded
downstream:
  - dataset_id: analytics.partner_margin
    purpose: approved_financial_reporting
    classification_review: required
governance:
  review_owner: commercial_data_steward
  review_on:
    - purpose_change
    - new_recipient
    - schema_change
    - exposure_or_incident
~~~

Các tên `policies/...` chỉ là tham chiếu mẫu. Metadata không chứng minh kiểm soát đã thực thi; cần kiểm tra thực tế ở DB, API, các pipeline và kho xuất.

Bản ghi nên phân biệt **trạng thái khai báo** với **trạng thái đã xác minh** (ví dụ `declared`, `observed`, `confirmed`, `needs_review`). Nếu chưa biết dữ liệu đã được export sang đâu, không đánh dấu inventory đầy đủ chỉ vì bảng chính đã được gắn nhãn.

## 6. Chính sách truy cập dành cho Confidential

**Nguyên tắc cần biết để làm việc (need to know)** và **quyền tối thiểu (least privilege)** nên thể hiện bằng các quyền cụ thể, không phải lời cam kết chung “chỉ người nội bộ xem”.

### 6.1. Các yếu tố của quyết định cấp quyền

Đánh giá đồng thời:

- **Ai:** nhân viên, service account, vai trò, tenant hoặc đối tác.
- **Làm gì:** đọc một bản ghi, sửa, tổng hợp, tải xuống hay xuất hàng loạt.
- **Dữ liệu nào:** dataset, cột, dòng, bản ghi và mức nhạy cảm.
- **Vì sao:** purpose ID hoặc nhiệm vụ đã được chấp thuận.
- **Trong thời gian nào:** thời hạn công việc, quyền tạm thời hoặc quyền dịch vụ.
- **Qua đâu:** API, database, BI, export, file share hoặc nhà cung cấp.
- **Kiểm toán ra sao:** log sự kiện truy cập và từ chối, không ghi lộ giá trị bí mật.

Ví dụ:

| Vai trò | Nhu cầu | Quyền đề xuất |
|---|---|---|
| `order_service` | Xử lý đơn đang hoạt động | Đọc/ghi đúng đơn và trường cần; không `SELECT *` toàn bộ hồ sơ khách hàng |
| `finance_analyst` | Tính doanh thu theo kỳ | Đọc báo cáo/vùng dữ liệu được duyệt, không mặc định xem địa chỉ/điện thoại |
| `commercial_manager` | Quản lý hợp đồng đối tác được phân công | Đọc điều khoản riêng của đối tác thuộc phạm vi phụ trách |
| `support_agent` | Giải quyết tình trạng một đơn | Xem trạng thái đơn, gợi ý xác minh đã che, chỉ theo quyền nghiệp vụ |
| `external_partner` | Nhận dữ liệu phục vụ hợp đồng | Dataset/field đã duyệt, truy cập có hạn, kiểm soát onward transfer |
| `developer` | Kiểm thử tính năng | Ưu tiên dữ liệu giả lập/tổng hợp; không có quyền mặc định với bản thật |

Không tự động cấp quyền `Confidential` cho mọi người chỉ vì họ là nhân viên. Nhãn xác định mức bảo vệ, **chính sách nhiệm vụ và chủ sở hữu** quyết định ai được xem.

### 6.2. RBAC và ABAC

- **RBAC (Role-Based Access Control):** cấp quyền theo vai trò; đơn giản cho quyền cơ bản như `finance_analyst`.
- **ABAC (Attribute-Based Access Control):** bổ sung thuộc tính như phòng ban, tenant, mục đích, nhãn, trạng thái bản ghi, giờ làm và vị trí xử lý khi phù hợp.

Một chính sách thực tế thường kết hợp: vai trò được phép gọi endpoint, nhưng chỉ xem **đúng đơn của tenant và nghiệp vụ được giao**, với mục đích đã được chấp thuận. Cấm dùng client tự khai một `purpose_id` hoặc `customer_id` như bằng chứng được phép.

### 6.3. Ví dụ SQL projection theo tác vụ

Giả sử báo cáo chỉ cần tháng, vùng và tổng tiền; một view có thể giảm cột:

~~~sql
CREATE VIEW finance_monthly_revenue AS
SELECT
    DATE_TRUNC('month', placed_at) AS report_month,
    delivery_region,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue_total
FROM authorized_orders_for_reporting
GROUP BY DATE_TRUNC('month', placed_at), delivery_region;

-- Vai trò này phải tồn tại và quyền đọc bảng nguồn được cấu hình riêng.
GRANT SELECT ON finance_monthly_revenue TO finance_reader;
~~~

`authorized_orders_for_reporting` là một **nguồn/vùng dữ liệu đã được cấp phép trước**, không phải bảng được PostgreSQL tạo sẵn. Việc tạo view và `GRANT` **chưa đủ** nếu `finance_reader` vẫn có quyền trên bảng nguồn, nếu view vượt qua chính sách dòng ngoài ý muốn, hoặc nếu báo cáo nhóm nhỏ gây suy luận. Cần kiểm tra quyền hiệu lực, chính sách row-level security, thuộc tính bảo mật của view và phiên bản hệ quản trị sử dụng.

Một truy vấn API dành cho một khách hàng cần kiểm tra quyền sở hữu theo danh tính phiên:

~~~sql
SELECT order_id, order_total, status, placed_at
FROM orders
WHERE order_id = :order_id
  AND customer_id = :authenticated_customer_id;
~~~

`authenticated_customer_id` phải được lấy từ ngữ cảnh đăng nhập đã xác thực. Trong hệ thống đa tenant, thêm kiểm tra tenant ở mọi đường truy cập và kiểm thử với các trường hợp vượt quyền.

## 7. Encryption, masking và quản lý khóa

Dữ liệu Confidential thường cần được **bảo vệ khi truyền và khi lưu**, nhưng việc chọn lớp mã hóa phụ thuộc mô hình đe dọa:

| Biện pháp | Bảo vệ tốt trước | Giới hạn cần hiểu |
|---|---|---|
| **TLS** | Nghe lén trên đường truyền có TLS đúng cấu hình | Dữ liệu có thể ở dạng rõ tại điểm kết thúc kết nối hoặc trong log |
| **Mã hóa ổ đĩa/TDE** | Truy cập trái phép vào file/đĩa/snapshot không qua đường xử lý hợp lệ | Truy vấn SQL được cấp quyền có thể vẫn nhận bản rõ |
| **Mã hóa trường ở ứng dụng** | Một số rủi ro khi database/storage bị đọc trực tiếp | Dịch vụ có quyền giải mã vẫn có thể lạm dụng; khó truy vấn/search |
| **Masking hoặc projection** | Tiết lộ trường không cần ở API, UI, báo cáo | Nếu thực hiện quá muộn, dữ liệu đã rò qua response hoặc log |
| **KMS và kiểm soát khóa** | Giảm nguy cơ lộ khóa, hỗ trợ giới hạn quyền giải mã | Cần thiết kế quyền, vòng đời, backup và luân chuyển khóa |
| **Phân quyền theo tác vụ** | Đọc hoặc xuất dữ liệu trái mục đích | Phải kiểm tra tại mọi đường truy cập, không chỉ UI |

Không gọi dữ liệu đã mã hóa là “Public” chỉ vì người không có khóa không đọc được. **Nội dung, rủi ro và phạm vi sử dụng** vẫn xác định nhãn.

Đối với cột Confidential không có yêu cầu tách quản trị viên database khỏi bản rõ, TLS + mã hóa nền tảng + phân quyền chặt có thể là một thiết kế phù hợp. Nếu mô hình đe dọa bao gồm tài khoản DB bị xâm phạm, xem xét mã hóa ở tầng ứng dụng và quản lý khóa độc lập. Không bắt buộc mọi trường Confidential phải dùng mã hóa cấp cột với một thuật toán cố định.

### 7.1. Masking trong ứng dụng

Giả sử nhân viên hỗ trợ chỉ cần xác minh số cuối của một tham chiếu giao dịch. API nên trả **đầu ra tối thiểu**, ví dụ:

~~~json
{
  "orderId": "ORD-12345",
  "status": "SHIPPED",
  "transactionReferenceHint": "***8421"
}
~~~

Không nên cho API trả toàn bộ dữ liệu Confidential/Restricted rồi chỉ che trên trình duyệt, vì payload bản rõ có thể đã đi qua network, log hoặc hệ thống giám sát. Cần đánh giá lại mức nhạy cảm của phần đã che: bốn chữ số cuối vẫn có thể tiết lộ hoặc cho phép đối chiếu trong một số ngữ cảnh.

### 7.2. Quản lý khóa, secret và audit

- Không để khóa giải mã hoặc secret trong source code, dữ liệu mẫu, file log hay metadata của inventory.
- Chỉ dịch vụ/nhân sự cần thiết được dùng khóa, tách quyền quản trị DB khỏi quyền giải mã khi rủi ro yêu cầu.
- Theo dõi truy cập và luân chuyển khóa có chính sách, không coi việc xoay khóa KEK là đã mã hóa lại toàn bộ DEK.
- Audit những gì cần cho truy vết: thời điểm, actor, purpose, resource, kết quả và thao tác; tránh ghi plaintext Confidential vào audit log.

## 8. Giới hạn thu thập và dùng Confidential theo mục đích

**Confidential không có nghĩa dữ liệu mặc định được thu thập** miễn là có quyền bảo vệ. Nguyên tắc tối thiểu hóa bắt đầu trước khi lưu:

1. Xác định mục đích cụ thể và căn cứ/chính sách liên quan.
2. Với từng trường, xác định vì sao nó cần thiết.
3. Nếu có thể, thay dữ liệu định danh bằng kết quả điều kiện, phân nhóm hoặc thống kê.
4. Chỉ đưa dữ liệu tới dịch vụ/bên nhận cần nó.
5. Giới hạn khoảng thời gian lịch sử và số bản ghi được sử dụng.
6. Khi mục đích kết thúc, kiểm tra nhu cầu giữ lại và xóa hoặc hạn chế theo quy tắc áp dụng.

Ví dụ nhóm phân tích chỉ cần tính **doanh thu theo vùng**, không cần bản ghi có `customer_id` hoặc `delivery_address` ở đầu ra. Nếu quá trình ETL phải dùng ID để loại giao dịch trùng, hãy giới hạn quyền và thời gian tồn tại của tập trung gian, sau đó chỉ xuất dữ liệu tổng hợp phù hợp.

### 8.1. Mẫu data contract theo mục đích

~~~yaml
contract_id: monthly-sales-report
purpose: approved_revenue_reporting
source_dataset: commerce.orders
recipient: finance_analytics
allowed_output_fields:
  - report_month
  - delivery_region
  - order_count
  - revenue_total
prohibited_output_fields:
  - customer_id
  - full_name
  - email
  - phone
  - delivery_address
  - payment_token
controls:
  minimum_group_risk_review: required
  access_role: finance_aggregate_reader
  bulk_export: approved_reports_only
  source_schema_change: require_review
  logging: metadata_only
retention:
  policy_ref: policies/reporting-retention
~~~

Đây là schema **minh họa**, không phải cấu hình sẵn dùng. Không bảo đảm “ẩn danh” chỉ bằng cách bỏ các trường được liệt kê: nhóm quá nhỏ, vị trí cụ thể, thời gian chính xác hoặc nhiều truy vấn chồng lấp vẫn có thể làm lộ thông tin.

### 8.2. Purpose change review

Nếu dữ liệu Confidential được thu thập cho xử lý đơn và sau đó được đề xuất dùng cho marketing, đánh giá rủi ro hay huấn luyện AI, cần một **purpose change review** trước khi mở luồng mới:

- So sánh mục đích cũ và mới, bối cảnh và kỳ vọng của chủ thể.
- Xác định điều kiện/căn cứ xử lý và trách nhiệm áp dụng.
- Đánh giá tác động khi nối dữ liệu hoặc tạo hồ sơ suy luận.
- Giảm cột và bản ghi; xem xét dữ liệu tổng hợp hoặc giả lập.
- Xác định bên nhận, onward transfer, vùng xử lý, retention và xóa.
- Ghi quyết định và điều kiện trước triển khai; kiểm tra enforcement.

Việc bên nhận đã có quyền đọc Confidential cho một nhiệm vụ **không cho phép** họ dùng dữ liệu cho mục đích khác.

## 9. Chia sẻ Confidential và bảo vệ dữ liệu phái sinh

Bất kỳ luồng nào đưa dữ liệu Confidential tới hệ thống khác cần ghi **source, recipient, purpose, fields, location, controls, retention** và trách nhiệm xác minh.

~~~mermaid
flowchart LR
    A["Nguồn Confidential<br/>data inventory"] --> B{"Kiểm tra quyền<br/>và purpose"}
    B -->|"Được phép"| C["Giảm trường / masking<br/>theo data contract"]
    B -->|"Từ chối"| X["Không xuất dữ liệu<br/>ghi audit metadata"]
    C --> D["Dịch vụ nội bộ<br/>phạm vi đúng tác vụ"]
    C --> E["Bên nhận bên ngoài<br/>đã duyệt"]
    C --> F["Warehouse/BI<br/>dữ liệu tổng hợp"]
    D --> G["Quản lý retention<br/>và xóa tại đích"]
    E --> G
    F --> G
~~~

Ví dụ ma trận chia sẻ:

| Bên nhận | Mục đích | Dữ liệu được phép | Điều phải rà soát |
|---|---|---|---|
| Tài chính nội bộ | Báo cáo doanh thu | Chỉ số tổng hợp hoặc giao dịch chi tiết trong phạm vi được phân quyền | Nhóm nhỏ, quyền BI, export |
| Quản lý hợp đồng | Thương lượng với đối tác được phân công | Điều khoản của đối tác tương ứng | Khả năng xem hợp đồng của bên khác |
| Đơn vị giao nhận | Giao hàng | Trường giao nhận tối thiểu; có thể thuộc Restricted | Trách nhiệm, vị trí xử lý, onward transfer |
| Nhà cung cấp phân tích | Chạy báo cáo được duyệt | Tập dữ liệu đã giảm nhạy cảm theo mục đích | Điều kiện hợp đồng, bảo vệ ở bên nhận và xóa |
| Nhóm phát triển | Kiểm thử | Dữ liệu giả lập hoặc tổng hợp | Không sao chép sản xuất theo mặc định |

**Bên nhận** có thể là một nhóm nội bộ, dịch vụ nội bộ hoặc tổ chức độc lập. Cùng một nhà cung cấp có thể có nhiều luồng với mục đích khác nhau; cần ghi rõ từng luồng và điều kiện chia sẻ.

### 9.1. Những vấn đề cần xử lý khi xuất dữ liệu

- Tập trường mới thêm vào schema nguồn có tự đi sang API/export không?
- Người nhận có thể truy cập bản rõ hoặc tải hàng loạt hay chỉ xem báo cáo được duyệt?
- Đầu ra có chứa khóa nối giúp tái nhận diện dữ liệu khác không?
- Kênh truyền và bên nhận được xác thực, phân quyền và ghi vết như thế nào?
- Dữ liệu đi tới địa điểm, cloud account hoặc nhà cung cấp nào?
- Bên nhận có thể chuyển tiếp, sao chép, dùng để xây mô hình hay sử dụng cho mục đích khác không?
- Khi hết mục đích, ai gửi yêu cầu xóa và ai xác nhận đã xử lý?

Không được coi TLS là bằng chứng dữ liệu có thể chia sẻ tự do: TLS chỉ bảo vệ kết nối, không chứng minh mục đích hoặc bên nhận hợp lệ.

## 10. Confidential xuyên vòng đời: storage, log, backup, test

Một dataset Confidential có thể để lại bản sao ở nhiều vị trí ngoài database chính. Kiểm kê và thực thi chính sách phải bao phủ cả các vị trí đó.

| Giai đoạn/vị trí | Rủi ro | Biện pháp cần xem xét |
|---|---|---|
| **Thu thập/API input** | Lấy nhiều trường hơn mục đích yêu cầu | Giới hạn schema và validation, không chấp nhận payload dư |
| **Database vận hành** | Quyền truy vấn quá rộng, lưu bản ghi lâu | RBAC/ABAC, kiểm soát dòng/cột, mã hóa và retention |
| **Cache/session** | Bản sao còn sau khi tác vụ kết thúc | Chỉ cache giá trị cần, TTL và invalidation |
| **Message queue/DLQ** | Payload chứa dữ liệu Confidential bị giữ trong queue lỗi | Giảm payload, kiểm soát consumer, TTL và chính sách DLQ |
| **Log/APM/trace** | Ghi request body, query parameter hoặc stack trace có bí mật | Redact/omit tại nguồn, audit metadata, giới hạn retention |
| **Warehouse/staging** | ETL lấy nguyên bảng và tạo dữ liệu có thể nối danh tính | Projection, mục đích/retention riêng, giới hạn dataset trung gian |
| **CSV/export** | File rời khỏi chính sách bảo vệ của nguồn | Phê duyệt, trường tối thiểu, mã hóa và hạn xóa tại đích |
| **Backup/replica** | Bản sao có nhãn nhưng ít người theo dõi | Phân quyền restore, mã hóa, vòng đời và kiểm chứng khi phục hồi |
| **Test/development** | Sao chép dữ liệu thật ra môi trường có nhiều người truy cập | Dữ liệu giả lập/tổng hợp, kiểm soát nghiêm khi cần dữ liệu thật |
| **Đối tác/SaaS** | Mục đích riêng, nhà thầu phụ hoặc retention khác nguồn | Data contract/thỏa thuận phù hợp, kiểm soát bên nhận và xóa |

**Nhãn Confidential đi theo dữ liệu**, ngay cả khi dữ liệu được chuyển sang test, log hoặc backup. Nếu một phần được biến đổi đủ để giảm mức nhạy cảm, phải đánh giá **đầu ra** và khả năng nối lại chứ không tự hạ nhãn theo tên môi trường.

### 10.1. Ví dụ lỗi phổ biến trong log

Không nên ghi:

~~~text
ERROR partner_terms_update_failed
payload = { partner_id: 845, negotiated_discount: 23.5, contract_end: "2027-09-01" }
~~~

Một sự kiện vận hành có thể chỉ cần:

~~~text
ERROR partner_terms_update_failed
resource_ref = opaque-correlation-id
operation = update_partner_terms
error_code = VALIDATION_CONFLICT
outcome = rejected
~~~

ID tương quan cũng có thể là thông tin nhạy cảm nếu cho phép nối về một hồ sơ có quyền đọc; vẫn phải quản lý phạm vi truy cập log. Ghi đúng metadata giúp xử lý lỗi mà không sao chép giá trị hợp đồng.

## 11. Retention, deletion và hạ mức phân loại

Confidential không có một “số ngày lưu giữ chuẩn” cho mọi hệ thống. Thời hạn phải dựa vào **mục đích, nghĩa vụ áp dụng và chính sách được phê duyệt**, đồng thời ghi rõ sự kiện bắt đầu tính thời hạn, ngoại lệ và vị trí lưu.

Ví dụ:

| Dataset | Mục đích | Điều kiện kết thúc cần xét | Điểm cần xóa/đối soát |
|---|---|---|---|
| Hợp đồng và chiết khấu đối tác | Thực hiện/đối chiếu hợp đồng | Kết thúc hợp đồng và các nghĩa vụ liên quan | Hệ thống hợp đồng, file export, backup |
| Giao dịch khách hàng | Xử lý đơn/báo cáo hợp lệ | Hoàn tất mục đích và thời hạn theo chính sách | DB, replica, warehouse, index, queue |
| Hồ sơ phân tích trung gian | Tổng hợp báo cáo | Job hoàn thành và hết nhu cầu kỹ thuật | Staging, cache, file tạm, log |
| Dữ liệu QA từ sản xuất (nếu có phê duyệt) | Kiểm thử nhiệm vụ xác định | Kết thúc đợt kiểm thử | QA database, backup riêng, file test |

Quy trình:

1. Xác định dataset/bản ghi và các mục đích còn hiệu lực.
2. Tra inventory và data map để tìm primary, replica, cache, ETL, backup, export và bên nhận.
3. Xử lý xóa, hạn chế dùng hoặc tiếp tục lưu theo quy tắc và ngoại lệ được phê duyệt.
4. Kiểm chứng ở từng vị trí bằng kết quả thực thi và trạng thái của bên nhận.
5. Với backup không cho xóa từng bản ghi ngay, kiểm soát vòng đời, quyền restore và **tái áp quy tắc xóa sau khi phục hồi**.
6. Cập nhật hồ sơ xử lý, owner, ngày và những điểm còn chờ xác minh.

Không tuyên bố “đã xóa toàn bộ” chỉ từ việc xóa bảng chính. Cũng không hạ mức Confidential xuống Internal đơn thuần vì dữ liệu đã cũ: hợp đồng cũ vẫn có thể chứa giá nhạy cảm hoặc nghĩa vụ bảo mật chưa kết thúc.

### 11.1. Khi nào có thể hạ nhãn?

Hạ nhãn (*declassification*) cần được phê duyệt và có bằng chứng. Một số trường hợp có thể xem xét:

- Thông tin đã được công bố hợp lệ và không còn tiết lộ dữ liệu liên quan chưa công bố.
- Báo cáo đã được tổng hợp, làm tròn và kiểm tra rủi ro tiết lộ từ nhóm nhỏ.
- Dữ liệu phái sinh đã loại bỏ khả năng liên kết ở mức phù hợp với mô hình rủi ro và người nhận.
- Nghĩa vụ bảo mật đã kết thúc và chủ sở hữu xác nhận không còn tác động đáng kể khi công bố.

Ngược lại, mã hóa, thay tên trường, chuyển CSV sang Parquet hoặc tạo UUID mới **không tự làm giảm mức Confidential**.

## 12. Quản trị nhãn Confidential và giám sát liên tục

### 12.1. Chủ sở hữu và vai trò

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Quyết định mục đích, nhóm nhận, yêu cầu lưu giữ, nhãn và xem xét ngoại lệ |
| **Data steward** | Duy trì data dictionary, quy tắc gắn nhãn, nguồn bằng chứng và lineage |
| **Security/privacy** | Đánh giá rủi ro, kiểm soát phân quyền, nghĩa vụ dữ liệu cá nhân, sự cố |
| **Platform/DB team** | Triển khai mã hóa, quyền CSDL, backup, logging, lifecycle |
| **Product/service owner** | Giới hạn dữ liệu trong API, job, màn hình và chính sách theo tác vụ |
| **Recipient/vendor owner** | Quản lý quyền bên nhận, phạm vi xử lý, chia sẻ tiếp và xác nhận xóa |

Nhãn phải có **owner và ngày rà soát**, đặc biệt khi schema, business use case, bên nhận hoặc hệ thống lưu trữ thay đổi.

### 12.2. Kiểm thử quan trọng

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Vai trò Internal thông thường truy cập bảng Confidential | Bị từ chối khi không có quyền theo tác vụ |
| Nhân viên kinh doanh xem hợp đồng đối tác khác phạm vi | Bị từ chối do kiểm tra record scope |
| Endpoint trả dữ liệu Confidential | Chỉ chứa trường được duyệt, đúng bản ghi và tenant |
| Schema thêm cột Confidential mới | Không tự xuất sang report/API đang dùng allowlist |
| Export lớn từ tài khoản người dùng | Bị hạn chế/phê duyệt theo chính sách, có audit |
| Job BI dùng `SELECT *` từ nguồn Confidential | Bị từ chối hoặc chỉ có quyền đọc view được giảm trường |
| Log ngoại lệ có dữ liệu hợp đồng | Bị phát hiện, chặn/ẩn trước khi ghi |
| Bản sao QA hoặc backup | Có kiểm soát quyền/retention, không dùng dữ liệu thật ngoài phạm vi |
| Xóa một tập dữ liệu đã hết mục đích | Theo dõi xóa qua bản sao, index, export và cơ chế restore |
| Mục đích/bên nhận mới | Kích hoạt review và cập nhật nhãn/luồng trước khi chia sẻ |

Không cần xây test mô phỏng nguyên xi mọi dòng chính sách. Chọn test có khả năng bắt **sai quyền, sai trường, sai phạm vi và rò rỉ qua đường phụ**.

## 13. Sai lầm thường gặp với Confidential

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Gắn Confidential cho mọi tài liệu nội bộ | Mất khả năng ưu tiên bảo vệ | Phân loại theo tác động cụ thể |
| Coi Confidential là mức cao nhất cho mọi dữ liệu | Bỏ sót trường có rủi ro nghiêm trọng cần Restricted | Đánh giá theo trường, mục đích và độ nhạy cảm |
| Gắn nhãn chỉ ở bảng | Một view hoặc API vẫn xuất trường Restricted | Dùng nhãn cột, dòng và projection |
| Xem mã khách hàng là dữ liệu vô danh | Có thể tra ngược, nối lịch sử giao dịch | Gắn nhãn định danh gián tiếp, kiểm soát khóa nối |
| Chỉ bật TDE rồi cho SQL account đọc mọi thứ | Tài khoản có quyền vẫn đọc bản rõ | Phân quyền và xem xét tách khóa khi cần |
| Chỉ che dữ liệu trên giao diện | Response/log đã có plaintext | Giới hạn field trước khi serialize |
| Tự hạ nhãn sau hash/mã hóa | Dữ liệu vẫn có thể sử dụng hoặc tái liên kết | Đánh giá bối cảnh và khả năng tái nhận dạng |
| Copy production sang test vì tiện | Nhân bản dữ liệu nhạy cảm, tăng người xem | Dữ liệu giả lập/tổng hợp và kiểm soát ngoại lệ |
| Dùng dữ liệu Confidential cho use case mới không duyệt | Vượt mục đích ban đầu | Purpose change review và data contract |
| Không tính tới nhà thầu phụ/bên nhận tiếp | Dữ liệu lan ra ngoài phạm vi kiểm soát | Onward transfer review và trách nhiệm xóa |
| Xóa nguồn rồi đóng ticket | Backup/warehouse/export còn dữ liệu | Data map và xác minh xóa theo vị trí |
| Coi nhãn metadata là enforcement | Không có cơ chế thực tế ngăn rò rỉ | Kiểm thử quyền DB, API, ETL, logging và export |

## 14. Tình huống thực hành: phân loại và bảo vệ dữ liệu thương mại

Một nền tảng bán hàng có các nguồn:

~~~text
commercial_terms(
    partner_id, product_id, negotiated_discount, contract_start, contract_end
)
orders(
    order_id, customer_id, amount, status, placed_at, delivery_region
)
customers(
    customer_id, email, phone, full_name
)
analytics_exports(
    report_id, generated_at, report_type, file_location
)
~~~

Có bốn đề xuất:

1. Nhóm tài chính muốn báo cáo tổng doanh thu theo tháng, khu vực và tỷ lệ chiết khấu bình quân.
2. Nhân viên kinh doanh muốn mở màn hình xem điều khoản của **đối tác mình phụ trách**.
3. Nhóm QA đề nghị chụp toàn bộ production DB để kiểm thử tính năng báo cáo.
4. Một nhà cung cấp phân tích đề nghị nhận file CSV gồm `customer_id`, `email`, `amount` và `negotiated_discount` để “tối ưu hiệu quả kinh doanh”.

### Yêu cầu thực hành

- Gán nhãn đề xuất cho từng cột, nêu lý do và xác định trường cần cân nhắc ở mức Restricted.
- Xác định tập trường tối thiểu cho từng yêu cầu, bao gồm bản ghi và khoảng thời gian.
- Đề xuất cơ chế phân quyền cho nhân viên kinh doanh khi xem đối tác được phân công.
- Thiết kế một contract cho báo cáo tháng không có email/phone, kèm rủi ro nhóm nhỏ.
- Đánh giá yêu cầu clone production sang QA và đề xuất cách tạo dữ liệu thử nghiệm an toàn hơn.
- Xác định điều kiện, người phê duyệt, nơi nhận, mục đích, retention và onward transfer trước khi chia sẻ ra bên ngoài.
- Nêu cách kiểm chứng rằng thay đổi schema không làm lộ cột mới qua export.
- Mô tả những nơi dữ liệu cần được kiểm tra khi hết mục đích hoặc có yêu cầu xóa hợp lệ.

### Gợi ý đáp án

**Nhãn:** `negotiated_discount`, `contract_end` và `partner_id` gắn với điều khoản chưa công bố có thể Confidential. `amount`, `customer_id` và `placed_at` khi liên kết cá nhân thường là Confidential hoặc cao hơn theo bối cảnh; `email`, `phone` và `full_name` có thể thuộc Restricted theo chính sách minh họa. `report_id` và `file_location` không mặc nhiên công khai vì đường dẫn có thể tiết lộ nơi lưu báo cáo mật.

**Báo cáo:** tạo chỉ số theo tháng, khu vực đủ rộng và các số tổng hợp được duyệt. Không mang `email`, `phone` hay địa chỉ cụ thể sang BI nếu không cần. Cần đánh giá xem `negotiated_discount` theo từng đối tác có thể bị suy ra qua nhóm nhỏ hay không.

**Quyền đối tác:** chỉ nhân viên được phân công xem dòng hợp đồng tương ứng; kiểm tra danh tính, nhiệm vụ và phạm vi ngay tại API/DB. Quyền đọc `commercial_terms` không tự bao gồm quyền xuất toàn bảng.

**Kiểm thử:** ưu tiên dữ liệu tổng hợp/giả lập cho trường hợp giảm giá, hợp đồng và đơn hàng; nếu thật sự cần dữ liệu sản xuất, phải có phê duyệt riêng, giảm trường, kiểm soát môi trường, retention và xóa.

**Chia sẻ ngoài:** không chấp thuận chỉ vì bên nhận có HTTPS. Cần review mục đích cụ thể, căn cứ/điều kiện xử lý, tập trường thực sự cần, hợp đồng, quyền người nhận, dữ liệu phái sinh, vùng xử lý, retention và xóa. Nếu chỉ cần tối ưu chỉ số kinh doanh, cân nhắc báo cáo tổng hợp thay vì CSV chi tiết gắn email.

Bài đạt yêu cầu khi nêu được **nhãn có lý do**, cấp quyền theo nhiệm vụ, cách giảm trường, rủi ro dữ liệu nối, biện pháp bảo vệ và vòng đời xử lý bản sao.

## 15. Checklist khi áp dụng Confidential

- [ ] Tiêu chí nhãn Confidential được định nghĩa theo tác động, không chỉ theo tên dữ liệu.
- [ ] Đã so sánh với Internal và Restricted để tránh phân loại quá cao hoặc quá thấp.
- [ ] Mỗi dataset/cột Confidential có owner, mục đích và lý do gắn nhãn.
- [ ] Các bảng và dữ liệu phái sinh có nhãn phù hợp, đặc biệt sau JOIN và tổng hợp.
- [ ] Mọi vai trò được giới hạn trường, dòng, tenant, hành động và mục đích.
- [ ] API, view, báo cáo và export chỉ xuất dữ liệu thực sự cần cho tác vụ.
- [ ] Mã hóa khi truyền và lưu theo chính sách; biện pháp mã hóa trường được đánh giá theo rủi ro.
- [ ] Masking được áp trước khi dữ liệu rời ranh giới tin cậy; audit không ghi plaintext.
- [ ] Log, cache, queue, ETL, warehouse, backup, test và đối tác nằm trong inventory/data map.
- [ ] Bên nhận mới hoặc mục đích mới được đánh giá và phê duyệt trước khi mở luồng.
- [ ] Retention và xóa theo mục đích được áp cho nguồn và bản sao; có cơ chế khi restore.
- [ ] Trường hợp hạ mức được xem xét dựa trên nội dung đầu ra và được owner phê duyệt.
- [ ] Quyền và data contracts được kiểm thử khi schema, người nhận hoặc ứng dụng thay đổi.

**Điểm cần ghi nhớ:** Confidential là mức phân loại để **giới hạn có chủ đích việc truy cập và tiết lộ dữ liệu có tác động đáng kể**, đồng thời xác định các kiểm soát tương ứng. Giá trị của nhãn không nằm ở việc gắn chữ “Mật” vào bảng; nó nằm ở khả năng chỉ **đúng người, đúng nhiệm vụ, đúng trường, đúng thời hạn** được xử lý dữ liệu, còn mọi bản sao và đường chia sẻ đều được kiểm soát đến cuối vòng đời.

