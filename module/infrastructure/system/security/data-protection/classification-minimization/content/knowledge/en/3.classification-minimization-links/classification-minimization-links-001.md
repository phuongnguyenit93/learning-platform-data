# Classification dẫn đến control: từ nhãn dữ liệu đến biện pháp bảo vệ

## 1. Tại sao phân loại phải dẫn đến kiểm soát?

Trong chương **Mối liên hệ**, câu hỏi quan trọng không chỉ là “dữ liệu được phân loại thế nào?” mà là **“nhãn phân loại khiến hệ thống và con người phải hành động khác đi như thế nào?”**. Tổ chức có thể gắn nhãn “mật” cho hàng nghìn trường dữ liệu, nhưng nếu dịch vụ vẫn trả mọi trường qua API, log vẫn ghi địa chỉ đầy đủ và dữ liệu kiểm thử vẫn sao chép từ sản xuất, nhãn đó chưa tạo ra hiệu quả bảo vệ.

**Data classification (phân loại dữ liệu)** là hoạt động nhận diện đặc tính, độ nhạy cảm và mức độ ảnh hưởng của tài sản dữ liệu. **Security/privacy controls (biện pháp kiểm soát an ninh và quyền riêng tư)** là những quy tắc, quy trình hoặc cơ chế kỹ thuật được thiết kế để giảm rủi ro: giới hạn truy cập, mã hóa, masking, giảm thu thập, giới hạn chia sẻ, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, mục tiêu là **liên kết phân loại với tối thiểu hóa và kiểm soát dữ liệu trong toàn bộ vòng đời**. Nhãn cung cấp tín hiệu về mức bảo vệ cần cân nhắc; quyết định cuối cùng còn phụ thuộc mục đích sử dụng, vai trò, ngữ cảnh, nguy cơ ảnh hưởng và nghĩa vụ lưu giữ.

### Kết quả cần đạt

Người học có thể:

- Giải thích chuỗi **kiểm kê → phân loại → xác định mục đích/rủi ro → chọn control → thực thi → kiểm chứng**.
- Ánh xạ một số mức phân loại minh họa thành các yêu cầu xử lý dữ liệu rõ ràng.
- Phân biệt control về bí mật, toàn vẹn, sẵn sàng và tối thiểu hóa dữ liệu.
- Thiết kế control tại điểm thu thập, API, lưu trữ, ghi log, truyền dữ liệu, sao lưu, kiểm thử và xóa.
- Đánh giá chứng cứ thực thi thay vì chỉ tin vào nhãn hoặc tài liệu chính sách.

## 2. Nhãn phân loại là đầu vào của quyết định, không phải control

Một tài sản dữ liệu có thể mang nhiều thuộc tính đồng thời:

| Thuộc tính | Câu hỏi cần trả lời | Vai trò trong lựa chọn control |
| --- | --- | --- |
| **Nhãn nhạy cảm** | Nếu bị lộ, hậu quả có thể nghiêm trọng đến đâu? | Xác định mức bảo vệ thông thường và mức cần phê duyệt khi chia sẻ. |
| **Mục đích xử lý** | Vì sao phải sử dụng dữ liệu ở bước này? | Giới hạn trường, bản ghi, độ chi tiết và người nhận. |
| **Chủ sở hữu dữ liệu** | Ai chịu trách nhiệm cho chính sách và ngoại lệ? | Thiết lập trách nhiệm phê duyệt, rà soát và xử lý sai lệch. |
| **Đối tượng liên quan** | Dữ liệu thuộc về ai hoặc liên quan hệ thống nào? | Xác định quyền truy cập theo khách hàng, nhân viên, đơn hàng hoặc hệ thống. |
| **Ngữ cảnh sử dụng** | Dữ liệu được đọc ở môi trường, thiết bị, vị trí và thời điểm nào? | Áp dụng điều kiện truy cập và giám sát bổ sung khi cần. |
| **Yêu cầu toàn vẹn/sẵn sàng** | Nếu dữ liệu bị sửa hoặc không dùng được thì sao? | Chọn kiểm tra thay đổi, xác thực, backup và khả năng khôi phục. |
| **Retention và nghĩa vụ áp dụng** | Cần giữ dữ liệu đến khi nào, vì lý do gì? | Xác định lịch giữ, xóa, tạm giữ theo nghĩa vụ và phục hồi. |

Ví dụ, **số điện thoại người nhận hàng** có thể thuộc nhóm dữ liệu nhạy cảm trong chính sách nội bộ. Dịch vụ giao hàng được quyền dùng số này để liên hệ theo đơn được phân công; bộ phận phân tích tỷ lệ giao thành công không cần số điện thoại. Vì vậy **cùng nhãn nhưng control khác nhau theo mục đích**: một luồng được truy cập hạn chế, luồng kia loại bỏ trường ngay trước khi tạo dữ liệu phân tích.

Phân loại có thể là theo bộ dữ liệu, bảng, cột, đối tượng hoặc file. Phải hiểu phạm vi hiệu lực của nhãn. Một bản CSV kết hợp tên, địa chỉ và lịch sử mua hàng có thể cần mức bảo vệ cao hơn một báo cáo tổng hợp, kể cả khi một cột riêng lẻ trông có vẻ ít nhạy cảm. Không tự động hạ nhãn sau khi xuất file, băm định danh hay ghép dữ liệu.

## 3. Quy trình chuyển classification thành control

~~~mermaid
flowchart TD
    A["Kiểm kê tài sản và luồng dữ liệu"] --> B["Nhận diện chủ sở hữu, dữ liệu nhạy cảm, tác động"]
    B --> C["Gắn nhãn và ghi nhận lý do"]
    C --> D["Xác định mục đích, người dùng, điều kiện và retention"]
    D --> E["Chọn control theo rủi ro và giai đoạn vòng đời"]
    E --> F["Thực thi tại API, DB, log, backup, pipeline, đối tác"]
    F --> G["Kiểm tra, giám sát và lưu bằng chứng"]
    G --> H{"Dữ liệu hoặc mục đích thay đổi?"}
    H -- "Có" --> B
    H -- "Không" --> G
~~~

**Bước 1 — Kiểm kê.** Xác định nguồn dữ liệu và toàn bộ đường đi: biểu mẫu, API, database, cache, hàng đợi, báo cáo, object storage, backup, log, dữ liệu kiểm thử, file xuất và hệ thống đối tác.

**Bước 2 — Đánh giá tác động.** Xem xét hệ quả của việc đọc trái phép, sửa trái phép hoặc mất khả năng sử dụng dữ liệu. Cân nhắc tổ hợp dữ liệu có thể nhận diện lại người hoặc làm lộ bí mật kỹ thuật.

**Bước 3 — Gắn nhãn.** Ghi rõ nhãn, lý do phân loại, tài sản/trường được áp dụng, chủ sở hữu và thời điểm rà soát. Nhãn phải đủ nhất quán để nhiều đội áp dụng chung.

**Bước 4 — Xác nhận nhu cầu.** Ghi mục đích cụ thể, trường/bản ghi thật sự cần, người dùng hợp lệ, đối tác được nhận, thời hạn giữ và nghĩa vụ liên quan. Đây là bước kết nối classification với **data minimization**.

**Bước 5 — Chọn control.** Chuyển yêu cầu thành quy tắc cụ thể cho truy cập, truy vấn, xuất dữ liệu, mã hóa, masking, log, bản sao, môi trường thử nghiệm và xóa. Cân đối khả năng thực thi, tác động nghiệp vụ và rủi ro còn lại.

**Bước 6 — Thực thi và chứng minh.** Đưa quy tắc vào các điểm kiểm soát thực tế. Kiểm tra bằng tài khoản được phép và không được phép, thử luồng xuất file, kiểm tra mẫu log và xác minh job xóa. Ghi bằng chứng để đánh giá lại khi thay đổi mục đích hoặc kiến trúc.

## 4. Bảng ánh xạ nhãn sang nhóm control

Không có một bộ nhãn hoặc bộ control mặc định đúng cho mọi tổ chức. Bảng sau **chỉ minh họa** một chính sách bốn mức; việc đặt ngưỡng và yêu cầu cụ thể phải được người chịu trách nhiệm phê duyệt theo bối cảnh.

| Mức phân loại minh họa | Dữ liệu điển hình | Control thường cân nhắc |
| --- | --- | --- |
| **Public (công khai)** | Mô tả sản phẩm đã duyệt đăng, hướng dẫn công khai. | Quy trình phê duyệt nội dung; kiểm soát quyền sửa và tính toàn vẹn; lưu vết thay đổi quan trọng. |
| **Internal (nội bộ)** | Hướng dẫn vận hành chưa công bố, quy trình nội bộ. | Đăng nhập, phân quyền theo vai trò, giới hạn chia sẻ ra ngoài, nhật ký truy cập phù hợp. |
| **Confidential (mật)** | Thông tin liên hệ khách hàng, địa chỉ giao nhận, hợp đồng chưa công bố. | Phân quyền theo mục đích và đối tượng, giới hạn truy vấn/xuất dữ liệu, mã hóa phù hợp, masking, kiểm soát retention, tránh thông tin nhạy cảm trong log và test. |
| **Restricted (hạn chế nghiêm ngặt)** | Khóa bí mật còn hiệu lực, token, tập dữ liệu có tác động rất cao nếu lộ. | Quyền cấp chặt, cơ chế quản lý bí mật, giám sát và ghi dấu truy cập phù hợp, kiểm soát chia sẻ nghiêm ngặt, luân chuyển/thu hồi khi cần, không đưa bí mật vào log hoặc dữ liệu kiểm thử. |

**Không diễn giải bảng như một checklist máy móc.** Mã hóa khi truyền có thể cần áp dụng cho cả dữ liệu nội bộ; quyền chỉnh sửa nội dung công khai vẫn phải bảo vệ mạnh; khóa bí mật thường không nên được hiển thị nguyên văn ngay cả với quản trị viên. Ngược lại, một tập dữ liệu được gắn “confidential” không đồng nghĩa phải lưu vĩnh viễn hoặc luôn cấp quyền cho một nhóm cố định.

### Từ nhãn đến quy tắc có thể kiểm chứng

Ví dụ một quy tắc quá mơ hồ: “Khách hàng là dữ liệu mật, cần bảo vệ kỹ”.

Một quy tắc đủ để triển khai phải trả lời cụ thể hơn:

> Dịch vụ giao hàng chỉ đọc tên, số điện thoại và địa chỉ của **đơn đã phân công**; dịch vụ phân tích không nhận các trường nhận diện; log không ghi tên, số điện thoại, địa chỉ; dữ liệu xuất cho bên giao vận chỉ phục vụ giao hàng; bản xuất phải tuân thủ thời hạn lưu giữ được phê duyệt.

Quy tắc thứ hai thể hiện **ai**, **dữ liệu nào**, **bản ghi nào**, **mục đích gì**, **ở kênh nào**. Đây mới là cơ sở xác định điểm thực thi và cách kiểm tra.

## 5. Các nhóm control quan trọng trong vòng đời dữ liệu

### 5.1. Giới hạn thu thập và xử lý (minimization)

Trước khi bảo vệ một trường dữ liệu, phải hỏi có thật sự cần trường đó không. Nếu một biểu mẫu đăng ký nhận bản tin chỉ cần email, việc bỏ ngày sinh và số điện thoại khỏi schema là control mạnh hơn việc thu thập chúng rồi mã hóa và hạn chế quyền.

Các quyết định thường gồm:

- Chỉ chấp nhận trường đã được khai báo trong hợp đồng dữ liệu; kiểm tra đầu vào ở máy chủ.
- Truy vấn đúng trường, đúng bản ghi và đúng khoảng thời gian phục vụ chức năng.
- Thay giá trị chi tiết bằng tổng hợp hoặc thông tin ít nhạy cảm hơn khi nhu cầu cho phép.
- Hạn chế payload gửi sang hàng đợi, hệ thống phân tích và đối tác.

**Lưu ý:** loại bỏ trường dư không phải là lý do làm mất dữ liệu cần cho tính toàn vẹn giao dịch hoặc nghĩa vụ lưu giữ. Mục đích và nhu cầu phải được xác định trước, có người chịu trách nhiệm phê duyệt.

### 5.2. Kiểm soát truy cập: vai trò, đối tượng, mục đích

Quyền truy cập cần được cưỡng chế tại tầng đáng tin cậy, ví dụ dịch vụ nghiệp vụ, gateway có khả năng thực thi phù hợp hoặc database. Chỉ ẩn nút trên giao diện không ngăn được lời gọi API trực tiếp.

**RBAC** (kiểm soát theo vai trò) giới hạn hành động của từng nhóm người dùng. **ABAC** (kiểm soát theo thuộc tính) có thể xét thêm thuộc tính của người dùng, dữ liệu và ngữ cảnh, chẳng hạn nhân viên giao vận chỉ được đọc đơn do mình phụ trách và đang trong trạng thái cần giao. Trong trường hợp dữ liệu gắn với từng đối tượng, chỉ kiểm tra vai trò “delivery_operator” thường chưa đủ.

Một quyết định cho phép truy cập có thể được mô tả bằng điều kiện:

~~~text
ALLOW khi:
  actor.role == "delivery_operator"
  VÀ order.assigned_operator_id == actor.id
  VÀ action == "read_delivery_details"
  VÀ purpose == "fulfill_assigned_order"
  VÀ order.status thuộc trạng thái được phép xử lý

Nếu không thỏa điều kiện: DENY
~~~

Đây là **mã giả để trao đổi chính sách**, không phải engine phân quyền có thể chạy trực tiếp. Trong thực tế, danh tính, thuộc tính phân công và trạng thái phải lấy từ nguồn tin cậy; không chấp nhận giá trị do client tự khai là bằng chứng đủ để cấp quyền.

### 5.3. Mã hóa, quản lý khóa và bảo vệ tính toàn vẹn

Mã hóa khi truyền và khi lưu giúp giảm rủi ro lộ dữ liệu trong các tình huống nhất định; mức áp dụng phụ thuộc kiến trúc, nhãn và mô hình đe dọa. Khóa, secret và token phải có cơ chế quản lý riêng, hạn chế truy cập và quy trình thu hồi/luân chuyển thích hợp. Không đưa chúng vào kho mã nguồn, log hoặc dữ liệu kiểm thử.

**Mã hóa không quyết định ai được phép dùng dữ liệu sau khi giải mã.** Cần kết hợp với kiểm soát truy cập và giới hạn mục đích. Với dữ liệu cần độ toàn vẹn cao, có thể cần thêm kiểm tra đầu vào, phân quyền sửa, lưu dấu thay đổi, đối soát và cơ chế khôi phục phù hợp.

### 5.4. Masking, bút danh hóa và tổng hợp

Khi người dùng chỉ cần xác minh một phần thông tin, giao diện có thể che phần còn lại. Ví dụ màn hình hỗ trợ hiển thị số điện thoại dạng che bớt ký tự; việc xem đầy đủ cần quyền và lý do riêng.

**Masking** giới hạn phơi lộ trong một kênh; **bút danh hóa** thay định danh trực tiếp bằng mã tham chiếu nhưng vẫn có khả năng liên kết nếu có thông tin bổ sung; **ẩn danh hóa** đòi hỏi đánh giá khả năng tái nhận diện trong bối cảnh sử dụng. Không mặc nhiên coi dữ liệu băm hoặc đã che là dữ liệu công khai.

Khi đầu ra chỉ cần tổng số theo vùng, nên tổng hợp trước khi đưa vào kho phân tích. Tuy nhiên nhóm có quá ít cá thể có thể làm lộ thông tin khi kết hợp với nguồn khác; cần đánh giá mức chi tiết và phạm vi chia sẻ đầu ra.

### 5.5. Kiểm soát chia sẻ và chuyển dữ liệu

Phân loại cần tiếp tục có hiệu lực khi dữ liệu rời database gốc. Đối tác có thể được nhận địa chỉ để giao một đơn hàng, nhưng không vì thế được nhận toàn bộ lịch sử mua hàng hoặc tái sử dụng thông tin cho mục đích khác.

Control nên xét **dữ liệu được gửi, đối tượng áp dụng, bên nhận, mục đích, điều kiện chia sẻ tiếp, phương thức truyền và thời gian giữ**. Cần có quy tắc phê duyệt và chứng cứ phù hợp đối với bản xuất, API tích hợp và truyền file. Nếu hệ thống chỉ lưu nhãn nội bộ mà không truyền metadata, phía nhận vẫn cần chính sách xử lý được ràng buộc và thực thi độc lập.

### 5.6. Log, tracing và dữ liệu chẩn đoán

Log phải đủ để điều tra nhưng không tự động trở thành bản sao hồ sơ nhạy cảm. Tránh ghi toàn bộ request/response body, header chứa thông tin xác thực, mã truy cập, địa chỉ hoặc số điện thoại khi không cần.

Ví dụ log chỉ ghi loại sự kiện, mã lỗi, mã tham chiếu và trace ID đã được đánh giá:

~~~json
{
  "event": "shipping_label_failed",
  "order_reference": "EXAMPLE-ORDER-108",
  "error_code": "PROVIDER_TIMEOUT",
  "trace_id": "example-trace-21"
}
~~~

Mã tham chiếu vẫn có thể liên kết với khách hàng qua hệ thống khác nên phải xem xét quyền truy cập và thời hạn lưu của log. Control có thể gồm allowlist trường log, che dữ liệu trước khi ghi, giới hạn quyền đọc và cơ chế chẩn đoán bổ sung có thời hạn khi xảy ra sự cố.

### 5.7. Backup, bản sao và dữ liệu kiểm thử

Backup và replica thường chứa dữ liệu cùng mức nhạy cảm với nguồn; phải xem xét phân quyền, bảo vệ lưu trữ, chu kỳ retention và thao tác khôi phục. Khi dữ liệu hết hạn hoặc phải xóa ở hệ thống hoạt động, cần kế hoạch xử lý bản sao lưu phù hợp khả năng kỹ thuật và chính sách, kể cả tình huống dữ liệu cũ xuất hiện trở lại sau khôi phục.

Môi trường kiểm thử ưu tiên dữ liệu tổng hợp nhân tạo; nếu dùng dữ liệu thật đã khử định danh thì cần đánh giá nguy cơ tái nhận diện, kiểm soát người truy cập và thời hạn giữ. Không sao chép token/secret sản xuất sang môi trường thử nghiệm.

### 5.8. Retention và xóa

Phân loại ảnh hưởng đến mức bảo vệ dữ liệu trong thời gian lưu, **nhưng nhãn không tự xác định số ngày phải giữ**. Thời hạn phải dựa vào mục đích xử lý, nghĩa vụ áp dụng và chính sách đã được phê duyệt.

Control vòng đời có thể gồm gắn thời điểm hết hạn, job xóa/ẩn danh, xử lý file xuất, cache và index, theo dõi lỗi xóa, cùng quy trình xử lý dữ liệu được phục hồi từ backup. Những trường hợp cần tạm giữ theo yêu cầu hợp lệ phải được quản lý bằng ngoại lệ có trách nhiệm và thời hạn rà soát.

## 6. Ví dụ tích hợp: từ “địa chỉ giao hàng” đến policy có thể thực thi

Giả định một hệ thống bán hàng có các tài sản:

| Tài sản | Nhãn minh họa | Mục đích chính | Control trực tiếp |
| --- | --- | --- | --- |
| Mô tả sản phẩm đã duyệt | Public | Hiển thị sản phẩm | Quyền sửa hạn chế, kiểm soát tính toàn vẹn. |
| Tài liệu quy trình kho | Internal | Hướng dẫn nhân viên | Truy cập sau xác thực, giới hạn chia sẻ ngoài tổ chức. |
| Tên, điện thoại, địa chỉ giao hàng | Confidential | Giao đơn được phân công | Truy cập theo đơn, payload tối thiểu, hạn chế export, masking và hạn chế log. |
| Token truy cập dịch vụ vận chuyển | Restricted | Xác thực tích hợp | Quản lý secret, giới hạn danh tính dịch vụ sử dụng, không ghi log, thu hồi khi cần. |
| Số đơn đã giao theo tỉnh | Đánh giá lại theo đầu ra | Phân tích vận hành | Tổng hợp và kiểm tra nguy cơ suy ra cá nhân trước khi mở rộng chia sẻ. |

### 6.1. Biểu diễn quyết định bằng policy mẫu

~~~yaml
# Minh họa ý định chính sách; không phải cấu hình có thể tự cưỡng chế.
asset: shipping_addresses
classification: confidential
owner: order_operations
purpose: fulfill_assigned_orders
access:
  actions:
    - read_delivery_details
  allowed_roles:
    - order_service
    - assigned_delivery_operator
  row_scope: assigned_orders_only
  fields:
    - recipient_name
    - delivery_phone
    - delivery_address
sharing:
  recipients:
    - contracted_delivery_provider
  permitted_purpose: deliver_assigned_order
logging:
  allowed_fields:
    - event_type
    - order_reference
    - outcome
  prohibited_fields:
    - recipient_name
    - delivery_phone
    - delivery_address
testing:
  data_source: synthetic_or_approved_deidentified_data
retention:
  schedule: approved_order_data_retention_schedule
  review_on: purpose_or_recipient_change
~~~

Nội dung cho thấy **từ nhãn đến control**: nhãn “confidential” dẫn tới yêu cầu kiểm soát; mục đích “fulfill_assigned_orders” giới hạn chức năng; điều kiện “assigned_orders_only” thu hẹp bản ghi; chính sách logging và testing kiểm soát các bản sao dễ bị bỏ sót.

Tuy nhiên, file YAML trên chỉ là **mô tả dự kiến**. Để có hiệu lực, cần các thành phần thực thi cụ thể:

1. **API và tầng nghiệp vụ** kiểm tra quyền, quan hệ phân công, mục đích và danh sách trường được trả.
2. **Tầng lưu trữ** áp dụng quyền dịch vụ phù hợp, bảo vệ dữ liệu và ghi vết sửa đổi/truy cập khi cần.
3. **Tầng tích hợp** biến đổi payload sang đúng trường được gửi; quản lý danh tính đối tác và điều kiện truyền.
4. **Tầng ghi log** thực sự lọc hoặc che các trường bị cấm trước khi log được ghi.
5. **Vận hành dữ liệu** kiểm soát backup, dữ liệu kiểm thử, retention và thao tác xóa theo lịch đã phê duyệt.

### 6.2. Tối thiểu hóa ngay từ truy vấn và DTO

Thay vì truy vấn toàn bộ hồ sơ khách hàng rồi lọc ở giao diện, có thể chọn các trường cần thiết và ràng buộc theo đơn được phân công:

~~~sql
-- Minh họa, cần kết hợp xác thực/ủy quyền ở tầng tin cậy.
SELECT
    o.order_reference,
    o.recipient_name,
    o.delivery_phone,
    o.delivery_address
FROM delivery_orders AS o
WHERE o.assigned_operator_id = :authenticated_operator_id
  AND o.status = 'READY_FOR_DELIVERY';
~~~

Tên người vận hành trong điều kiện truy vấn phải đến từ thông tin xác thực đã được kiểm chứng. Không tin một tham số mà client tự cung cấp. Tùy kiến trúc, việc cưỡng chế còn có thể đặt ở chính sách truy cập hàng/cột của cơ sở dữ liệu, lớp dịch vụ hoặc công cụ thực thi policy.

Đối với API báo cáo, có thể xuất:

~~~json
{
  "province": "Tinh A",
  "period": "2026-11",
  "delivered_orders": 830,
  "total_orders": 900
}
~~~

Đầu ra này phục vụ tổng hợp và không mang tên, điện thoại hay địa chỉ chi tiết. Trước khi chia sẻ rộng hơn, vẫn cần kiểm tra khả năng liên kết/suy ra thông tin đối với nhóm dữ liệu nhỏ và quy định áp dụng.

## 7. Control phải bám theo đường đi của dữ liệu

Giả sử dịch vụ đơn hàng lưu thông tin giao hàng trong database, phát sự kiện sang queue, chuyển một phần sang đơn vị vận chuyển, lưu log và gửi bản sao tới kho dữ liệu. Chỉ bảo vệ database chính là chưa đủ.

~~~mermaid
flowchart LR
    F["Biểu mẫu / API"] --> S["Order service"]
    S --> D[("Database")]
    S --> Q["Queue / event"]
    S --> L["Log / tracing"]
    D --> B["Backup / restore"]
    Q --> P["Đối tác giao vận"]
    D --> A["Kho phân tích"]
    T["Test data"] --> X["Môi trường kiểm thử"]
~~~

Với mỗi cạnh truyền và mỗi điểm lưu, phải biết:

- **Nguồn có nhãn gì?** Nhãn có áp dụng cho cả tập dữ liệu hay từng trường?
- **Đích cần gì?** Có thể bỏ trường, lọc bản ghi hoặc tổng hợp trước khi gửi không?
- **Đích được làm gì?** Quyền sử dụng và chia sẻ tiếp có được giới hạn không?
- **Giữ bao lâu?** Có lịch xóa, dọn cache và xử lý các bản sao không?
- **Kiểm chứng thế nào?** Có mẫu payload, kiểm tra quyền, bằng chứng xóa và kiểm tra log phù hợp không?

Khi tạo dữ liệu dẫn xuất, cần **đánh giá lại đầu ra**, vì phép ghép có thể tăng độ nhạy cảm; tổng hợp có thể giảm độ chi tiết nhưng chưa chắc loại hết khả năng tái nhận diện. Nhãn nguồn nên được lưu làm metadata hỗ trợ đánh giá, song không tự động quy định mọi đầu ra luôn cùng mức.

## 8. Kiểm chứng: từ control đã định nghĩa đến control đang hoạt động

Một chính sách được xem là có thể đánh giá khi xác định được **điều kiện, hành vi kỳ vọng, điểm thực thi và bằng chứng**.

| Quy tắc | Kiểm tra đại diện | Dấu hiệu đạt |
| --- | --- | --- |
| Chỉ nhân sự được phân công đọc thông tin giao hàng. | Gọi API bằng tài khoản được phân công và không được phân công. | Tài khoản không có quyền không đọc được dữ liệu; truy cập hợp lệ chỉ trả trường cho phép. |
| API phân tích không nhận dữ liệu nhận diện. | Kiểm tra hợp đồng response và payload trong các luồng thành công/lỗi. | Không có trường tên, điện thoại, địa chỉ chi tiết ngoài nhu cầu đã duyệt. |
| Log không chứa dữ liệu giao nhận và secret. | Tạo request kiểm thử với dữ liệu giả có thể nhận biết; kiểm tra log và tracing. | Giá trị nhạy cảm không xuất hiện ở thông điệp hoặc metadata ngoài phạm vi cho phép. |
| Chỉ dữ liệu tối thiểu được chuyển sang đối tác. | Kiểm tra message và bản xuất thực tế so với danh sách trường cho phép. | Không có trường/bản ghi vượt mục đích và quyền của bên nhận. |
| Môi trường test không chứa dữ liệu sản xuất thô. | Kiểm tra nguồn seed, bản dump và pipeline tạo dữ liệu. | Dữ liệu dùng thử đáp ứng chính sách khử định danh hoặc dữ liệu tổng hợp. |
| Dữ liệu hết hạn được xử lý. | Kiểm tra kết quả job retention, ngoại lệ, cache/index và quy trình restore. | Bản ghi quá hạn được xử lý hoặc có lý do giữ hợp lệ, ghi dấu rõ. |

Chỉ số vận hành có thể gồm số trường chưa gắn mục đích, số lần truy cập bị từ chối đúng chính sách, số bản xuất thiếu chủ sở hữu, tỷ lệ dữ liệu quá hạn chưa xử lý và số phát hiện thông tin nhạy cảm trong log. **Đừng đánh giá bằng số nhãn đã gắn**; hãy xem control có thực thi và giảm được rủi ro hay không.

### Thay đổi và ngoại lệ

Khi thêm trường vào API, tích hợp đối tác mới hoặc thay mục đích xử lý, nhóm phát triển cần rà soát lại nhãn, phạm vi dữ liệu và control. Ngoại lệ — chẳng hạn cấp quyền xem chi tiết trong một vụ hỗ trợ khó — nên có lý do, phạm vi, người phê duyệt, thời hạn và dấu vết phù hợp. Ngoại lệ không được biến thành quyền rộng vĩnh viễn.

## 9. Sai lầm thường gặp khi liên kết classification với control

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Gắn nhãn nhưng không chỉ ra hành vi phải thay đổi. | Nhãn có trong tài liệu nhưng API và log vẫn làm lộ dữ liệu. | Mỗi nhãn phải dẫn đến quy tắc xử lý và điểm cưỡng chế cụ thể. |
| Áp cùng một control cho mọi dữ liệu cùng nhãn. | Có chức năng thiếu dữ liệu cần thiết, chức năng khác lại được nhận thừa. | Kết hợp nhãn với mục đích, đối tượng, ngữ cảnh và rủi ro. |
| Dùng masking trên UI thay cho phân quyền API. | Client vẫn có thể lấy dữ liệu gốc. | Cưỡng chế quyền và phép chiếu dữ liệu ở tầng tin cậy. |
| Mã hóa toàn bộ rồi cho rằng đã tối thiểu hóa. | Dữ liệu không cần thiết vẫn bị thu thập và lưu giữ. | Loại dữ liệu dư trước; sau đó áp dụng các control bảo vệ dữ liệu cần thiết. |
| Tin rằng nhãn chỉ có hiệu lực ở database. | Dữ liệu lộ qua message, file export, log, backup và môi trường thử nghiệm. | Kiểm kê và kiểm tra toàn bộ đường đi, bản sao và nơi nhận. |
| Coi dữ liệu băm hoặc tổng hợp luôn là công khai. | Có thể tái nhận diện hoặc suy ra cá nhân khi kết hợp dữ liệu. | Đánh giá lại đầu ra và bối cảnh sử dụng trước khi thay đổi mức chia sẻ. |
| Suy retention trực tiếp từ nhãn. | Giữ quá lâu hoặc xóa khi còn nghĩa vụ hợp lệ. | Xây lịch lưu/xóa theo mục đích, nghĩa vụ áp dụng và chính sách đã duyệt. |
| Chỉ kiểm tra policy trên giấy. | Không phát hiện hệ thống thực thi sai hoặc thiếu. | Kiểm tra hành vi thật, kiểm toán quyền và lưu bằng chứng vận hành. |

## 10. Bài tập: lập control matrix cho một luồng phân tích

**Bối cảnh.** Đội phân tích muốn tính tỷ lệ giao hàng thành công theo tỉnh trong 30 ngày. Hệ thống nguồn có mã đơn, tên người nhận, số điện thoại, địa chỉ đầy đủ, tỉnh, mốc thời gian giao và trạng thái đơn. Đội phát triển đề xuất sao chép nguyên bảng mỗi đêm, ghi log payload để debug và giữ bản sao vô thời hạn.

Hãy trả lời:

1. Nhãn phân loại minh họa nào phù hợp với dữ liệu cá nhân nguồn và những điểm nào cần đánh giá riêng cho đầu ra tổng hợp?
2. Dữ liệu tối thiểu nào đủ để tính tỷ lệ thành công theo tỉnh? Có cần lưu từng đơn ở kho đích không?
3. Control nào phải áp dụng ở lúc truy vấn, truyền payload, đọc báo cáo, ghi log, lưu bản sao và khi hết hạn?
4. Đề xuất một phép kiểm tra cụ thể cho từng control, bao gồm trường hợp truy cập không được phép.
5. Nếu cần điều tra một đơn giao sai, cách cấp quyền truy cập bổ sung nào giữ được tính hữu ích mà vẫn hạn chế phạm vi?

**Hướng giải tham khảo.** Phân loại các trường nhận diện trong nguồn là dữ liệu cần bảo vệ theo chính sách; xác định mục đích chỉ cần tỉnh, thời gian, trạng thái và các thông tin thiết yếu cho cách tính đã thống nhất. Ưu tiên lọc 30 ngày và tổng hợp ở nguồn/tầng xử lý kiểm soát trước khi chuyển báo cáo; không gửi tên, điện thoại hoặc địa chỉ đầy đủ nếu không phục vụ chỉ số. Rà soát nhóm quá nhỏ và nguy cơ suy ra cá nhân trước khi chia sẻ. Giới hạn quyền vào báo cáo, loại payload nhạy cảm khỏi log, có lịch xử lý dữ liệu trung gian, kiểm soát bản sao lưu và ghi nhận ngoại lệ khi cần truy cập một đơn cụ thể. Kiểm tra bằng payload mẫu, tài khoản nhiều vai trò, log test và kết quả job retention.

### Mẫu bảng kiểm tra đầu ra

| Tài sản / luồng | Nhãn và lý do | Mục đích | Control | Bằng chứng kiểm tra |
| --- | --- | --- | --- | --- |
| Bảng đơn hàng nguồn | Đánh giá nhạy cảm theo trường và tổ hợp. | Vận hành/giao đơn. | Phân quyền theo đơn, chỉ đọc trường cần. | Kiểm tra truy vấn và quyền theo đối tượng. |
| Pipeline tính chỉ số | Dữ liệu trung gian có thể vẫn nhạy cảm. | Tổng hợp theo tỉnh và kỳ. | Lọc bản ghi, bỏ định danh, giới hạn nơi lưu. | Kiểm tra schema và bản ghi mẫu. |
| Báo cáo tổng hợp | Đánh giá lại khả năng suy ra người. | Phân tích vận hành. | Giới hạn mức chi tiết và người xem. | Kiểm tra nhóm nhỏ và quyền tải báo cáo. |
| Log và backup | Theo mức rủi ro dữ liệu thực tế chứa bên trong. | Chẩn đoán và phục hồi. | Loại dữ liệu thừa, giới hạn truy cập, retention. | Soát log và quy trình khôi phục/xóa theo chính sách. |

**Câu hỏi tự kiểm tra:** Nếu một người hỏi “Tại sao dữ liệu này có nhãn confidential?”, câu trả lời mới chỉ giải thích **mối nguy**. Nếu hỏi tiếp “Control nào hạn chế tác động ở đúng luồng dữ liệu này, và bằng chứng ở đâu?”, câu trả lời phải chỉ ra **một hành vi hệ thống có thể quan sát**.

## 11. Ghi nhớ

**Classification dẫn đến control** khi nhãn phân loại được nối với mục đích, đối tượng, ngữ cảnh và rủi ro để tạo ra **quy tắc xử lý cụ thể**; những quy tắc đó được triển khai tại đúng điểm dữ liệu đi qua và được kiểm chứng thường xuyên. Tối thiểu hóa giúp loại bỏ dữ liệu không cần; truy cập và mã hóa bảo vệ phần phải giữ; masking giới hạn phơi lộ; chính sách chia sẻ giới hạn bên nhận; retention và xóa kết thúc vòng đời phù hợp; log, bản sao, backup và dữ liệu kiểm thử không trở thành đường vòng làm vô hiệu các control ở nguồn.
