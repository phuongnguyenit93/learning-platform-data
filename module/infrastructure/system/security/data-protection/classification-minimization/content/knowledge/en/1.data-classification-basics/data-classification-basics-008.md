# Phân loại cho dữ liệu có cấu trúc

## 1. Mục tiêu và bối cảnh

**Dữ liệu có cấu trúc** là dữ liệu được tổ chức theo lược đồ có thể xác định: bảng, bản ghi, cột, khóa, kiểu dữ liệu và các quan hệ. Ngoài cơ sở dữ liệu quan hệ, khái niệm này còn bao gồm bảng trong data warehouse, tệp CSV/Parquet có schema, dữ liệu trao đổi qua API với trường cố định và các thuộc tính được định nghĩa rõ trong cơ sở dữ liệu tài liệu.

Trong bài này, **phân loại dữ liệu** là quá trình xác định độ nhạy cảm, loại thông tin, mục đích sử dụng và yêu cầu bảo vệ cho từng tập dữ liệu hoặc thành phần của nó. Phân loại là đầu vào của chính sách *tối thiểu hóa dữ liệu*: chỉ thu thập, xử lý, chia sẻ và lưu giữ những gì cần cho một mục đích hợp lệ.

Sau bài học, người học có thể:

- Phân biệt phân loại ở mức cơ sở dữ liệu, bảng, cột, dòng và giá trị; lựa chọn độ chi tiết phù hợp.
- Gắn nhãn theo **nội dung, khả năng nhận diện, ngữ cảnh sử dụng và tác động khi lộ lọt**, thay vì dựa đơn thuần vào kiểu dữ liệu SQL.
- Xây dựng data dictionary chứa nhãn nhạy cảm, chủ sở hữu, mục đích xử lý, quyền truy cập và quy tắc lưu giữ.
- Chuyển nhãn phân loại thành biện pháp thực thi: phân quyền theo cột/dòng, masking, giới hạn truy vấn, kiểm soát xuất dữ liệu, retention và xóa.
- Xử lý nhãn khi dữ liệu bị sao chép, kết hợp, tổng hợp hoặc đưa sang log, dữ liệu thử nghiệm và hệ thống phân tích.

Ví dụ xuyên suốt là hệ thống thương mại điện tử lưu hồ sơ khách hàng, đơn hàng và dữ liệu phục vụ vận hành. Nguyên tắc cũng áp dụng cho hệ thống ngân hàng, nhân sự, y tế hoặc SaaS nhưng chính sách chi tiết phải được điều chỉnh theo bối cảnh và nghĩa vụ thực tế của tổ chức.

## 2. Phân loại dựa trên ý nghĩa, không dựa vào kiểu cột

Hai cột cùng kiểu `VARCHAR` có thể yêu cầu mức bảo vệ hoàn toàn khác nhau:

| Nguồn và cột | Ý nghĩa | Nhận định ban đầu |
|---|---|---|
| `product_catalog.display_name` | Tên sản phẩm được công bố | Có thể công khai |
| `ops_job_runs.job_name` | Tên tiến trình nội bộ | Nội bộ; có thể tiết lộ cấu trúc hệ thống |
| `customer_profiles.customer_id` | Định danh nội bộ liên kết với người mua | Bí mật kinh doanh/riêng tư theo ngữ cảnh; không xem UUID là ẩn danh |
| `customer_profiles.email` | Định danh trực tiếp của khách hàng | Cần bảo vệ nghiêm ngặt |
| `payment_methods.payment_token` | Mã tham chiếu có thể sử dụng qua hệ thống thanh toán | Rất nhạy cảm khi token có thể được sử dụng hoặc giải mã đối chiếu |
| `security_events.ip_address` | Địa chỉ IP trong bản ghi sự kiện | Có thể liên kết người dùng/thiết bị; nhãn tùy ngữ cảnh và mục đích |

Điều này có ba hệ quả:

1. **Kiểu kỹ thuật không phải nhãn bảo vệ.** `TEXT`, `INTEGER` hay `UUID` không tự nói lên mức nhạy cảm; tên cột cũng có thể đánh lừa.
2. **Cùng một trường có thể thay đổi mức rủi ro theo ngữ cảnh.** Thành phố trong danh mục địa lý khác với thành phố gắn vào một hồ sơ có email và lịch sử mua hàng.
3. **Dữ liệu kết hợp có thể nhạy cảm hơn từng nguồn.** Tuổi gần đúng + mã bưu chính + thời gian giao dịch đôi khi đủ để suy ra danh tính; phép nối bảng hoặc phép lọc nhỏ có thể làm rò rỉ thông tin dù không xuất cột email.

Phân biệt hai trục nhãn sau:

- **Loại dữ liệu** trả lời *đây là thông tin gì?* Ví dụ: thông tin nhận dạng trực tiếp, định danh gián tiếp, dữ liệu giao dịch, bí mật truy cập, dữ liệu vận hành.
- **Mức độ nhạy cảm** trả lời *nếu đọc, sửa hoặc chia sẻ sai phạm vi thì tác động thế nào?* Ví dụ: công khai, nội bộ, mật, hạn chế.

Ngoài hai trục trên, bản ghi phân loại cần ghi **mục đích sử dụng**, **chủ thể được phép xử lý**, **nơi được chuyển đến** và **điều kiện kết thúc lưu giữ**. Phân loại dữ liệu không thể thay thế việc đánh giá mục đích và căn cứ xử lý phù hợp.

## 3. Các mức phân loại và phạm vi gắn nhãn

Một hệ thống tham chiếu gồm bốn mức; tên mức là quy ước nội bộ, không phải định nghĩa pháp lý áp dụng cho mọi nơi:

| Mức | Đặc điểm và ví dụ | Hướng kiểm soát |
|---|---|---|
| **Công khai (Public)** | Mô tả sản phẩm, tài liệu đã được duyệt công bố | Có quy trình phê duyệt xuất bản; tránh vô tình ghép với dữ liệu riêng tư |
| **Nội bộ (Internal)** | Tên công việc vận hành, chỉ số tổng quát chưa công bố | Xác thực và giới hạn cho nhân sự/hệ thống cần sử dụng |
| **Mật (Confidential)** | Mã khách hàng có thể truy ngược, lịch sử đơn hàng, dữ liệu kinh doanh chi tiết | Quyền theo vai trò và mục đích; mã hóa, ghi vết truy cập, hạn chế export |
| **Hạn chế (Restricted)** | Email/số điện thoại cá nhân, địa chỉ giao hàng, token thanh toán có giá trị sử dụng, cờ điều tra gian lận | Quyền theo tác vụ, kiểm soát cột và dòng, che dữ liệu ở giao diện, rà soát truy cập/xuất dữ liệu nghiêm ngặt |

Hệ thống có thể dùng ba hoặc năm mức, nhưng phải định nghĩa rõ **ai có quyền quyết định nhãn**, kiểm soát tương ứng, tiêu chí nâng/hạ mức và cách truyền nhãn sang hệ thống khác. Thông tin là dữ liệu cá nhân vẫn cần được xử lý theo mục đích và quy định áp dụng, kể cả khi một phần đã công khai.

### 3.1. Chọn đơn vị phân loại

| Cấp | Khi nào hữu ích | Giới hạn cần lưu ý |
|---|---|---|
| **Kho dữ liệu / database / schema** | Đặt mặc định bảo vệ toàn vùng chứa, ví dụ schema thanh toán | Mức mặc định quá rộng có thể cản trở khai thác các trường ít nhạy cảm |
| **Dataset / bảng** | Đặt chủ sở hữu, retention, quyền truy cập, nguồn và đích xử lý | Bảng thường chứa nhiều cột có độ nhạy cảm khác nhau |
| **Cột / thuộc tính** | Phù hợp nhất để phân biệt `email`, `order_total`, `created_at`, `product_name` | Cần xử lý thêm giá trị đặc biệt và nội dung tự do |
| **Dòng / bản ghi** | Chặn truy cập khác tenant, dữ liệu điều tra, hồ sơ thuộc nhóm có ràng buộc đặc biệt | Không thể chỉ dựa vào nhãn cột; phải gắn chính sách với bản ghi và danh tính người gọi |
| **Giá trị / ô** | Khi một cột chứa giá trị hỗn hợp, ví dụ ghi chú tự do đôi lúc có thông tin cá nhân | Khó tự động phát hiện hoàn toàn; nên hạn chế nhập tự do và kiểm tra nội dung |

**Quy tắc an toàn ban đầu:** nếu một bảng chứa trường `Restricted` thì áp nhãn bảo vệ mặc định cho vùng chứa theo mức cao nhất để tránh đọc tràn. Đồng thời, lưu **nhãn theo cột** để tạo các tập con có mức bảo vệ phù hợp. Việc hạ mức cho một view hoặc bảng phái sinh phải được xem xét dựa trên toàn bộ đầu ra, khả năng nối lại và mục đích chia sẻ; không hạ mức chỉ vì đã bỏ một cột nhạy cảm.

### 3.2. Ví dụ bản đồ dữ liệu

Giả sử có các bảng:

~~~
customer_profiles(
  customer_id, full_name, email, phone, city,
  birth_date, marketing_opt_in, created_at
)
purchase_orders(
  order_id, customer_id, order_total, order_status,
  delivery_address, placed_at
)
payment_methods(
  payment_method_id, customer_id, payment_token
)
product_catalog(
  product_id, display_name, published_price
)
~~~

| Trường | Loại thông tin | Nhãn đề xuất | Mục đích ví dụ |
|---|---|---|---|
| `product_catalog.display_name` | Danh mục công bố | Công khai | Hiển thị sản phẩm |
| `product_catalog.published_price` | Giá đã công bố | Công khai | Hiển thị sản phẩm |
| `customer_profiles.customer_id` | Định danh liên kết | Mật | Tìm và nối hồ sơ/đơn hàng |
| `customer_profiles.full_name` | Nhận dạng trực tiếp | Hạn chế | Giao hàng, hỗ trợ cần xác minh |
| `customer_profiles.email` | Nhận dạng và liên hệ trực tiếp | Hạn chế | Đăng nhập, thông báo giao dịch |
| `customer_profiles.phone` | Liên hệ trực tiếp | Hạn chế | Giao hàng, hỗ trợ |
| `customer_profiles.birth_date` | Thuộc tính cá nhân | Hạn chế | Chỉ khi có chức năng thật sự cần ngày sinh |
| `customer_profiles.city` | Vị trí khái quát liên kết cá nhân | Mật | Điều phối giao vận |
| `customer_profiles.marketing_opt_in` | Lựa chọn của cá nhân | Mật | Kiểm soát điều kiện liên hệ quảng cáo |
| `purchase_orders.order_total` | Giao dịch gắn với người dùng | Mật | Thanh toán, xử lý đơn |
| `purchase_orders.delivery_address` | Địa chỉ cụ thể | Hạn chế | Thực hiện giao hàng |
| `payment_methods.payment_token` | Tham chiếu tài chính có thể sử dụng | Hạn chế | Giao dịch qua nhà cung cấp thanh toán |

Đây là **ví dụ phân loại để thảo luận**, không phải chính sách bắt buộc cho mọi hệ thống. Một `customer_id` bị lộ cùng công cụ tra cứu có thể cần nâng từ `Mật` lên `Hạn chế`. Nếu chỉ cần xác nhận khách hàng đạt độ tuổi tối thiểu, cột `birth_date` có thể được bỏ hẳn và thay bằng thuộc tính `age_eligible` phù hợp, miễn là cách thu thập và xác minh vẫn hợp lệ.

## 4. Quy trình phân loại từ kiểm kê đến chính sách

### Bước 1: Kiểm kê các nguồn có cấu trúc

Lập danh mục cho cơ sở dữ liệu hoạt động, bảng staging, bảng tạm, warehouse, bản sao đọc, snapshot, bản backup, tệp export và tập dữ liệu kiểm thử. Mỗi mục tối thiểu có:

- Mã dataset, hệ thống nguồn và môi trường lưu trữ.
- Người sở hữu nghiệp vụ và người quản trị kỹ thuật.
- Schema, mô tả trường, khóa liên kết, dữ liệu mẫu đã được làm sạch.
- Luồng dữ liệu đi/đến, đối tác nhận, báo cáo và ứng dụng phụ thuộc.
- Mục đích xử lý, đối tượng sử dụng, thời điểm tạo và sự kiện kết thúc lưu giữ.

**Lưu ý:** chỉ đọc schema hoặc dùng công cụ quét từ điển dữ liệu có thể bỏ sót thông tin cá nhân nằm trong `note`, `metadata JSONB`, đường dẫn tệp, event payload hoặc cột đặt tên không rõ nghĩa. Khi kiểm kê phải kiểm tra luồng phát sinh và ví dụ dữ liệu trong môi trường được phép.

### Bước 2: Xác định ngữ nghĩa và khả năng liên kết

Với từng cột, đặt các câu hỏi:

1. Giá trị có trực tiếp nhận diện người, tài khoản, thiết bị hay tổ chức không?
2. Có thể liên kết qua khóa chính/khóa ngoại, bảng mapping, log hoặc nguồn bên ngoài để nhận diện không?
3. Giá trị có cho phép hành động nhạy cảm như đăng nhập, thanh toán, đặt lại mật khẩu hay phê duyệt không?
4. Nếu lộ lọt, bị sửa hoặc bị sử dụng sai mục đích, hậu quả cụ thể là gì?
5. Khi kết hợp các cột, có tăng nguy cơ tái nhận dạng, suy luận hành vi hoặc tiết lộ bí mật không?

Trường `customer_id` thường là **định danh gián tiếp**, chứ không mặc nhiên là dữ liệu ẩn danh. Hash email có thể vẫn bị đoán hoặc nối lại nếu giá trị gốc dễ liệt kê; mã hóa hoặc token hóa có thể ngăn đọc trực tiếp nhưng không tự biến dữ liệu thành dữ liệu vô danh.

### Bước 3: Áp nhãn có căn cứ và gắn chủ sở hữu

Áp nhãn tối thiểu ở mức bảng và cột. Bổ sung nhãn mức dòng khi chính sách liên quan tenant, nhóm hồ sơ hoặc trạng thái vụ việc. Ghi lý do phân loại ngắn gọn, người phê duyệt, phiên bản và ngày cần rà soát. Dữ liệu không được nhận diện hoặc chưa có chủ sở hữu nên bị áp chính sách mặc định thận trọng cho đến khi được xử lý.

Ví dụ data dictionary dạng YAML bên dưới chỉ là **metadata minh họa nằm trong tài liệu**, không phải file cấu hình cần tạo:

~~~yaml
dataset: commerce.customer_profiles
owner: customer_operations
default_classification: restricted
schema_version: 3
fields:
  - name: customer_id
    category: indirect_identifier
    classification: confidential
    purposes: [order_fulfillment, customer_support]
    access_roles: [order_service, support_service]
  - name: email
    category: direct_identifier
    classification: restricted
    purposes: [account_login, transaction_notice]
    access_roles: [identity_service, notification_service]
    export: denied_by_default
  - name: birth_date
    category: personal_attribute
    classification: restricted
    purposes: [age_verification_only_if_required]
    access_roles: [eligibility_service]
    minimization_review: replace_with_age_eligible_when_possible
retention:
  trigger: account_closure
  rule_ref: policies/customer-records
  legal_hold_exception: reviewed_and_time_bounded
review:
  owner_approval: required
  recheck_on: [schema_change, purpose_change, new_data_recipient]
~~~

Nhãn `default_classification` ở dataset tạo hàng rào bảo vệ chung; `classification` tại từng field phục vụ cấp phép chọn lọc. Chính sách `retention.rule_ref` cần trỏ đến một quy tắc có thời hạn, sự kiện khởi phát và ngoại lệ được phê duyệt; không suy ra một thời hạn lưu giữ chung cho tất cả dữ liệu khách hàng.

### Bước 4: Gắn mục đích và điều kiện truy cập

Với mỗi mục đích, xác định **trường tối thiểu cần thiết**, vai trò được phép xem, hành động được phép làm, phạm vi tenant/bản ghi và kênh chuyển dữ liệu. Quy tắc thực thi nên kiểm tra đồng thời danh tính/vai trò, mục đích, tài nguyên, phạm vi và thời hạn.

| Tác vụ | Dữ liệu thực sự cần | Dữ liệu không cần đưa vào tác vụ |
|---|---|---|
| Gửi thông báo đơn hàng | Địa chỉ liên hệ phù hợp, mã đơn, trạng thái | Ngày sinh, token thanh toán, lịch sử đơn khác |
| Nhân viên tra cứu trạng thái đơn | Mã đơn, trạng thái, gợi ý xác minh đã che | Toàn bộ số điện thoại, ngày sinh, token thanh toán |
| Báo cáo doanh thu theo vùng | Tháng, vùng đủ rộng, số đơn, tổng doanh thu | Tên, email, địa chỉ giao hàng chi tiết |
| Kiểm thử chức năng tạo đơn | Tài khoản giả lập, sản phẩm giả lập, dữ liệu giao vận giả | Bản sao khách hàng thật và log chứa thông tin thật |

Nếu một trường có nhiều mục đích hợp lệ, mô tả từng mục đích riêng. Không hợp thức hóa việc thu thập quá mức chỉ bằng nhãn “nội bộ”.

### Bước 5: Thiết lập kiểm soát kỹ thuật

Áp chính sách tại những nơi dữ liệu thực sự được truy cập: hệ quản trị CSDL, API, dịch vụ nền, quy trình ETL, công cụ BI, kho xuất dữ liệu. Kết hợp phân quyền theo vai trò (`RBAC`), thuộc tính ngữ cảnh (`ABAC`), kiểm soát cấp dòng (`row-level security`), cấp cột, view hạn chế và masking theo trường hợp sử dụng.

### Bước 6: Kiểm thử và giám sát

Kiểm tra cả kết quả được phép lẫn kết quả phải bị từ chối: truy cập vượt tenant, `SELECT *` qua vai trò BI, lọt cột mới vào export, log ghi dữ liệu nhạy cảm, khôi phục backup đưa dữ liệu đã xóa trở lại. Việc phát hiện nhãn bằng quy tắc/từ khóa chỉ hỗ trợ gợi ý; cần người hiểu nghiệp vụ xác nhận các trường hợp mơ hồ.

### Bước 7: Duy trì nhãn khi hệ thống thay đổi

Chạy lại đánh giá khi thêm cột, thay mục đích xử lý, nối nguồn mới, mở API/đối tác, đưa dữ liệu vào pipeline AI, tạo mô hình dự báo hoặc thay quy trình lưu giữ. Quy định ai được phê duyệt giảm mức nhãn và ghi lý do phục vụ kiểm toán.

## 5. Thực thi phân loại qua SQL và lớp truy cập

Nhãn chỉ có giá trị khi được biến thành kiểm soát thực tế. Ví dụ PostgreSQL sau giả định `purchase_orders` có `order_id`, `customer_id`, `order_status` và `customer_profiles` có `customer_id`, `phone`.

Một view dành cho nhân viên hỗ trợ chỉ cấp mã đơn, trạng thái và **gợi ý số điện thoại đã che**:

~~~sql
CREATE VIEW support_order_lookup AS
SELECT
    o.order_id,
    o.order_status,
    CASE
        WHEN c.phone IS NULL THEN NULL
        ELSE CONCAT('***', RIGHT(c.phone, 4))
    END AS phone_hint
FROM purchase_orders AS o
JOIN customer_profiles AS c
  ON c.customer_id = o.customer_id;

-- Vai trò được tạo và quản lý riêng trong hệ thống quyền.
REVOKE SELECT ON customer_profiles FROM support_reader;
GRANT SELECT ON support_order_lookup TO support_reader;
~~~

Đây là **minh họa giảm tiết lộ ở cấp cột**, chưa phải chính sách truy cập hoàn chỉnh. Cần bảo đảm `support_reader` không có quyền đọc bảng gốc thông qua vai trò khác, quyền sở hữu hoặc đường truy cập gián tiếp. View này cũng chưa giới hạn nhân viên nào được thấy **dòng nào**; ứng dụng hoặc CSDL phải kiểm tra phạm vi khách hàng, đơn hàng, tenant và quyền tác nghiệp. Bốn chữ số cuối vẫn có thể là thông tin nhạy cảm trong ngữ cảnh cụ thể, nên phải đánh giá mức nhãn cho đầu ra.

Với truy vấn của khách hàng đã đăng nhập, điều kiện sở hữu đơn hàng có thể được áp như sau:

~~~sql
SELECT o.order_id, o.order_status, o.placed_at
FROM purchase_orders AS o
WHERE o.order_id = :requested_order_id
  AND o.customer_id = :customer_id_from_authenticated_session;
~~~

`:customer_id_from_authenticated_session` phải lấy từ phiên đăng nhập đã xác thực, **không** tin trực tiếp vào `customer_id` do người gọi gửi. Trong hệ thống đa tenant, phải kiểm tra tenant ở mọi đường truy cập; có thể bổ sung chính sách row-level security và kiểm thử với nhiều vai trò.

Trong hệ thống BI, thay vì đưa toàn bộ `purchase_orders` cho nhà phân tích, hãy tạo bảng chiếu chỉ chứa các trường cần cho báo cáo, chẳng hạn `order_analytics_minimized(month, region, customer_id_for_count, order_total)`. Khi chia sẻ số liệu, chỉ cho xuất kết quả tổng hợp đạt ngưỡng nhóm phù hợp:

~~~sql
SELECT
    month,
    region,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue
FROM order_analytics_minimized
GROUP BY month, region
HAVING COUNT(DISTINCT customer_id_for_count) >= 20;
~~~

Ngưỡng `20` chỉ là giá trị minh họa cho một kiểm soát giảm rủi ro, **không chứng minh dữ liệu đã ẩn danh**. Chênh lệch giữa nhiều báo cáo, các nhóm quá nhỏ hoặc dữ liệu bên ngoài vẫn có thể giúp suy ra một cá nhân. Nhà phân tích nên được cấp quyền xem bảng tổng hợp hoặc endpoint có kiểm soát, không mặc nhiên xem bảng trung gian chứa mã khách hàng.

## 6. Truyền nhãn qua join, transform, export và bản sao

Khi dữ liệu chuyển dạng, nhãn phải đi theo dòng dữ liệu (*data lineage*):

~~~mermaid
flowchart LR
    A["CSDL nghiệp vụ<br/>Bảng và cột có nhãn"] --> B["ETL / tạo view<br/>Giữ lineage và mục đích"]
    B --> C["Bảng phân tích giới hạn trường"]
    B --> D["API / ứng dụng<br/>Kiểm soát cột và dòng"]
    C --> E["Báo cáo / export<br/>Rà soát đầu ra"]
    A --> F["Backup / môi trường thử nghiệm<br/>Retention, che hoặc tổng hợp"]
    D --> G["Log vận hành<br/>Loại bỏ payload nhạy cảm"]
~~~

| Phép biến đổi | Cách xem xét nhãn |
|---|---|
| `SELECT` một số cột | Tính lại nhãn cho các cột được lấy và khả năng suy luận từ tổ hợp đầu ra |
| `JOIN` hồ sơ với giao dịch | Có thể nâng mức nhạy cảm vì hình thành lịch sử hành vi gắn với cá nhân |
| `GROUP BY` / tổng hợp | Kiểm tra số phần tử nhóm, nguy cơ suy ra cá nhân và khả năng so sánh nhiều báo cáo |
| Hash `email` hoặc đổi thành UUID | Vẫn có thể liên kết hoặc nhận diện qua bảng ánh xạ; thường là dữ liệu được giả danh (*pseudonymized*) |
| Token hóa thông tin thanh toán | Token vẫn phải bảo vệ theo khả năng sử dụng, tra ngược và phạm vi quyền của kho token |
| Sao chép database sang staging | Bản sao mang mức bảo vệ và retention phù hợp; phải ưu tiên dữ liệu tổng hợp hoặc giả lập |
| Ghi dữ liệu vào log, trace, queue | Dữ liệu không tự trở nên “nội bộ” chỉ vì nằm trong hệ thống vận hành |

Đối với cột kiểu `JSON`/`JSONB`, mảng, cấu trúc lồng nhau và chuỗi ghi chú tự do, cần phân loại **cả đường dẫn trường con** và trường bao ngoài. Ví dụ `shipping_contact.phone` trong payload JSON vẫn là số điện thoại; một trường `debug_context` có thể vô tình chứa toàn bộ địa chỉ giao hàng. Nếu chưa kiểm soát được nội dung, áp nhãn ở mức bảo vệ cao hơn hoặc thay đổi schema để loại bỏ trường nhập tự do.

## 7. Kết nối phân loại với tối thiểu hóa dữ liệu trong vòng đời

Phân loại phải dẫn đến một quyết định thực tế ở từng giai đoạn:

| Giai đoạn | Quyết định dựa trên phân loại | Ví dụ |
|---|---|---|
| **Thu thập** | Chỉ yêu cầu dữ liệu cần cho mục đích hiện tại | Không xin ngày sinh đầy đủ khi chỉ cần kết quả đủ tuổi |
| **Lưu trữ** | Phân vùng dữ liệu, giới hạn quyền, mã hóa phù hợp và kiểm soát khóa | Token thanh toán tách khỏi bảng phục vụ báo cáo |
| **Xử lý** | Chỉ truy vấn trường và dòng cần thiết | API trả về mã đơn + trạng thái thay vì toàn bộ hồ sơ khách hàng |
| **Chia sẻ** | Giới hạn mục đích, phạm vi, thời hạn, người nhận và khả năng xuất tiếp | Đối tác vận chuyển chỉ nhận thông tin giao hàng cần thiết |
| **Log / giám sát** | Ẩn hoặc loại bỏ thông tin nhạy cảm trước khi ghi | Ghi mã lỗi và ID tương quan thay vì request body chứa số điện thoại |
| **Kiểm thử / phát triển** | Dùng dữ liệu tổng hợp hoặc dữ liệu giả; nếu phải dùng bản sao, có kiểm soát và làm sạch phù hợp | Bộ khách hàng và địa chỉ tổng hợp theo quy tắc thử nghiệm |
| **Retention** | Xác định sự kiện bắt đầu đếm, thời hạn, ngoại lệ và vị trí lưu | Hết mục đích liên hệ thì xóa thuộc tính liên hệ nếu không còn căn cứ khác |
| **Xóa / kết thúc** | Xóa hoặc làm mất khả năng liên kết ở các hệ thống liên quan theo chính sách | Theo dõi đến cache, search index, warehouse, bản sao và quy trình phục hồi |

### Retention và xóa dữ liệu

Thay vì đặt một TTL chung cho bảng `customer_profiles`, hãy lập ma trận theo **loại dữ liệu × mục đích × nghĩa vụ lưu giữ**. Ví dụ dữ liệu cần để xử lý một đơn hàng có thời điểm kết thúc mục đích khác với dữ liệu chọn nhận quảng cáo hoặc log phát hiện gian lận. Quy tắc cần nói rõ:

- **Sự kiện khởi phát:** đơn hoàn tất, tài khoản đóng, hợp đồng kết thúc, yêu cầu xóa hợp lệ.
- **Thời hạn và căn cứ:** theo chính sách được phê duyệt, có xét nghĩa vụ pháp lý/hợp đồng áp dụng; các con số trong ví dụ kỹ thuật không thay thế chính sách thực tế.
- **Địa điểm cần xử lý:** bảng chính, replica, cache, index tìm kiếm, warehouse, tệp export, môi trường thử nghiệm, log và backup.
- **Ngoại lệ:** legal hold hoặc tranh chấp phải có chủ sở hữu, lý do, phạm vi và điểm rà soát; tránh giữ vô thời hạn.
- **Xác minh:** chứng cứ job chạy, số bản ghi xử lý, hệ thống chưa đồng bộ và kiểm tra hành vi sau phục hồi backup.

Backup có thể không cho xóa từng bản ghi tức thời. Chính sách cần quy định vòng đời bản backup, hạn chế khôi phục sai mục đích và cơ chế tái áp yêu cầu xóa khi dữ liệu phục hồi quay lại môi trường hoạt động. Không tuyên bố dữ liệu “đã xóa mọi nơi” nếu chỉ xóa trên bảng chính.

## 8. Sai lầm thường gặp

| Sai lầm | Rủi ro | Cách khắc phục |
|---|---|---|
| “UUID là vô danh” | Có thể nối UUID với tài khoản qua bảng khác | Gắn nhãn định danh gián tiếp, quản lý đường nối |
| “Đã mã hóa nên có thể chia sẻ” | Người nhận có khóa hoặc API giải mã vẫn xem được | Kiểm tra mục đích và quyền trước khi cung cấp dữ liệu |
| “Đã che vài ký tự là an toàn tuyệt đối” | Phần còn lại, bối cảnh và nguồn ngoài vẫn có thể nhận diện | Đánh giá đầu ra sau masking; hạn chế truy cập và số lần truy vấn |
| Chỉ gắn nhãn ở cấp bảng | Hoặc cấp quá nhiều quyền, hoặc ngăn cả truy cập hợp lệ | Bổ sung nhãn cột/dòng và các view theo tác vụ |
| Chỉ phân loại production | Snapshot, log, staging, test và export dễ trở thành đường rò rỉ | Kiểm kê và truyền nhãn xuyên toàn bộ vòng đời |
| Không cập nhật nhãn sau thay đổi schema | Cột mới có thể tự xuất hiện trong `SELECT *` hoặc pipeline | Kiểm tra schema diff, contract dữ liệu và mặc định từ chối trường chưa duyệt |
| Coi dữ liệu tổng hợp là luôn vô danh | Nhóm nhỏ hoặc truy vấn chênh lệch cho phép suy luận | Đánh giá tái nhận dạng, giới hạn bộ lọc và quyền truy vấn |
| Chỉ đặt nhãn mà không thi hành chính sách | Nhãn trong catalog không chặn được truy cập | Ánh xạ nhãn sang quyền DB/API, xuất dữ liệu, giám sát và retention |

## 9. Tình huống thực hành

Một nhóm sản phẩm muốn xuất hai bảng:

~~~
customers(user_id, email, phone, birth_date, district, marketing_opt_in)
orders(order_id, user_id, paid_amount, paid_at, status)
~~~

Nhóm vận hành cần xem trạng thái của **một đơn**; nhóm phân tích cần doanh thu theo quận và tháng; đối tác marketing chỉ được liên hệ các khách hàng đủ điều kiện theo mục đích đã thống nhất.

**Yêu cầu thực hành:**

1. Đề xuất nhãn cho từng cột và xác định cột nào là định danh trực tiếp/gián tiếp.
2. Xác định cột tối thiểu mỗi nhóm cần; chỉ ra cột nên bỏ hoặc thay thế ở thời điểm thu thập.
3. Đề xuất cách xuất dữ liệu cho nhóm phân tích mà không gửi `email`/`phone`, đồng thời xem xét nguy cơ nhóm nhỏ.
4. Nêu chính sách kiểm soát truy cập, ghi log, lưu giữ và xóa đối với ba luồng.
5. Giải thích nhãn thay đổi thế nào khi nối `customers` với `orders`.

**Gợi ý đáp án và tiêu chí đánh giá:**

- `email`, `phone` là định danh trực tiếp; `user_id` là định danh gián tiếp; `birth_date` là thuộc tính cá nhân, còn `district` và lịch sử mua hàng có thể hỗ trợ tái nhận dạng khi kết hợp. Các trường giao dịch gắn người dùng cần được bảo vệ phù hợp.
- Vận hành chỉ cần `order_id`, `status` và thuộc tính xác minh đã được che khi thực sự cần, cùng ràng buộc quyền trên đơn. Bộ phận phân tích cần tháng/quận đủ rộng và chỉ số tổng hợp, kèm kiểm soát nhóm nhỏ. Marketing cần được kiểm soát điều kiện sử dụng `marketing_opt_in` và mục đích liên hệ; đối tác chỉ nhận thông tin liên hệ trong phạm vi thật sự được phê duyệt.
- Nếu chức năng chỉ cần điều kiện “trên độ tuổi yêu cầu”, xem xét thay `birth_date` bằng `age_eligible`. Không đưa cột dư thừa vào tập dữ liệu được chia sẻ chỉ vì có sẵn trong bảng nguồn.
- Khi nối hai bảng qua `user_id`, dữ liệu doanh thu trở thành lịch sử giao dịch của cá nhân. Phải đánh giá nhãn cho **bảng kết quả**, ngay cả khi thao tác JOIN không tạo thêm cột định danh mới.
- Bài làm đạt yêu cầu khi chỉ ra được **cả nhãn, mục đích, người nhận, biện pháp thực thi và điểm kết thúc lưu giữ**; một bảng liệt kê “PII/không PII” đơn thuần là chưa đủ.

## 10. Tự kiểm tra trước khi đưa vào vận hành

- [ ] Mọi bảng/dataset quan trọng có chủ sở hữu, mục đích và nhãn mặc định.
- [ ] Mọi trường nhạy cảm có nhãn chi tiết, kể cả trường trong JSON hoặc ghi chú tự do.
- [ ] Đã kiểm tra khóa nối, điều kiện tenant và khả năng suy luận từ các tập dữ liệu kết hợp.
- [ ] Các API, view, job và báo cáo chỉ đưa ra các trường cần cho tác vụ.
- [ ] Vai trò truy cập được kiểm thử với cả trường hợp hợp lệ và trường hợp phải bị từ chối.
- [ ] Log, queue, export, bản sao và dữ liệu kiểm thử được quản lý theo nhãn tương ứng.
- [ ] Retention có quy tắc khởi phát, thời hạn, ngoại lệ, nơi xóa và bằng chứng thực thi.
- [ ] Việc thêm cột, đổi mục đích hoặc mở đích chia sẻ kích hoạt đánh giá lại nhãn.

**Điểm cần ghi nhớ:** phân loại dữ liệu có cấu trúc là việc gắn **ngữ nghĩa và chính sách** vào bảng, cột, dòng và các sản phẩm dữ liệu phát sinh. Thành công được đo bằng khả năng mỗi hệ thống chỉ thu thập, truy cập, chia sẻ và lưu giữ **đúng phần dữ liệu cần thiết trong đúng thời gian cần thiết**, đồng thời bảo vệ các bản sao và đường dẫn sử dụng ngoài cơ sở dữ liệu gốc.
