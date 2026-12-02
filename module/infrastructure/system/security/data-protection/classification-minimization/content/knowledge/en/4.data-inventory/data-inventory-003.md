# Data owner: ai chịu trách nhiệm đối với tài sản dữ liệu?

## 1. Data owner là gì?

Trong chương **Inventory dữ liệu**, một danh mục dữ liệu chỉ thực sự hữu ích khi trả lời được cả câu hỏi **“Dữ liệu nằm ở đâu?”** và **“Ai chịu trách nhiệm về cách dữ liệu được sử dụng?”**. Vai trò đảm nhận trách nhiệm thứ hai thường được gọi là **data owner** (chủ sở hữu nghiệp vụ của tài sản dữ liệu).

**Data owner** là người hoặc vai trò được tổ chức giao **trách nhiệm giải trình đối với một tập dữ liệu**: xác định mục đích sử dụng, yêu cầu về chất lượng và bảo vệ, tham gia quyết định phân loại, quyền khai thác, phạm vi chia sẻ và vòng đời trong thẩm quyền được giao. Họ hiểu **giá trị và ngữ cảnh nghiệp vụ** của dữ liệu, dù không trực tiếp quản trị database hay viết mã xử lý.

Ví dụ, nhóm vận hành đơn hàng phù hợp để làm chủ sở hữu nghiệp vụ của dữ liệu giao nhận: họ biết vì sao cần tên, số điện thoại, địa chỉ, ai cần xem để giao hàng và lúc nào mục đích này kết thúc. Đội hạ tầng có thể quản trị database, nhưng quyền kỹ thuật không mặc nhiên tạo ra thẩm quyền dùng dữ liệu vào mục đích mới.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, data owner nối các hoạt động **kiểm kê → gắn nhãn nhạy cảm → xác định mục đích và phạm vi chia sẻ → lựa chọn control → tối thiểu hóa, masking, retention, xóa và bảo vệ log/bản sao/dữ liệu kiểm thử → rà soát**. Thiếu vai trò này, các quyết định dễ bị bỏ trống hoặc chuyển qua lại giữa nghiệp vụ, bảo mật và kỹ thuật.

> **Phân biệt quan trọng:** “owner” ở đây là người hoặc vai trò chịu trách nhiệm quản trị **nội bộ**. Khái niệm này không khẳng định doanh nghiệp có quyền sở hữu pháp lý tuyệt đối đối với thông tin về một cá nhân. Quyền của chủ thể dữ liệu và nghĩa vụ của các bên liên quan phụ thuộc quy định áp dụng.

### Kết quả học tập

Sau bài này, người học có thể xác định owner phù hợp cho tài sản dữ liệu, phân biệt owner với steward/custodian, ghi trách nhiệm vào inventory, liên kết quyết định nghiệp vụ với control kỹ thuật và thiết kế quy trình phê duyệt, rà soát, bàn giao.

## 2. Phân biệt data owner với các vai trò khác

Tên gọi và cơ chế tổ chức có thể khác nhau. Bảng dưới đây là **một cách phân vai minh họa**, không phải quy định cứng cho mọi doanh nghiệp.

| Vai trò | Trách nhiệm điển hình | Không nên mặc định |
| --- | --- | --- |
| **Data owner** | Chịu trách nhiệm về mục đích, phân loại, phạm vi sử dụng/chia sẻ, yêu cầu quyền truy cập và vòng đời trong thẩm quyền. | Không nhất thiết trực tiếp cấu hình database, mã hóa hay backup. |
| **Data steward** | Duy trì metadata, định nghĩa dữ liệu, chất lượng, lineage, hỗ trợ inventory và giải quyết sai lệch. | Không tự quyết định mục đích mới nếu chưa được giao quyền. |
| **Data custodian** | Vận hành lưu trữ, sao lưu, kiểm soát truy cập kỹ thuật, giám sát và thực thi biện pháp bảo vệ. | Có quyền quản trị máy chủ không đồng nghĩa có quyền dùng dữ liệu cho mục đích riêng. |
| **Data consumer** | Truy cập dữ liệu trong phạm vi nhiệm vụ và quyền đã được cấp. | Được xem không mặc nhiên được sao chép, xuất hoặc chia sẻ tiếp. |
| **Security / privacy / legal / compliance** | Thiết lập hoặc tư vấn chuẩn kiểm soát, đánh giá rủi ro, đưa ra phê duyệt theo trách nhiệm được giao. | Không tự thay data owner chịu trách nhiệm nghiệp vụ. |
| **System / product owner** | Chịu trách nhiệm sản phẩm hoặc hệ thống xử lý dữ liệu. | Một hệ thống có thể chứa nhiều tập dữ liệu do các owner khác nhau chịu trách nhiệm. |

Tổ chức có thể giao một người kiêm nhiều vai trò; khi đó vẫn cần ghi rõ từng trách nhiệm. Với dữ liệu cá nhân, các khái niệm pháp lý như **bên kiểm soát dữ liệu** và **bên xử lý dữ liệu** (hoặc thuật ngữ tương ứng của quy định áp dụng) không đồng nhất với chức danh data owner nội bộ. Owner không thể tự cho phép xử lý trái quy định, hợp đồng hay quyền hợp pháp của cá nhân.

### Chọn đúng người chịu trách nhiệm

Hãy xem xét: ai hiểu quy trình tạo ra dữ liệu; ai giải thích được nhu cầu của từng trường; ai có thẩm quyền ra quyết định hoặc trình duyệt phạm vi dùng và chia sẻ; ai chịu trách nhiệm khi dữ liệu sai, quá hạn hoặc không còn cần; và ai có thể kích hoạt thay đổi chính sách khi sản phẩm thay đổi?

**Owner nên gắn với một vai trò nghiệp vụ có đầu mối hiện hành và cơ chế thay thế.** Trường owner để trống hoặc chỉ ghi chung chung “IT” thường không đủ để giải quyết tranh chấp về mục đích và quyền truy cập.

## 3. Trách nhiệm của data owner theo vòng đời

### 3.1. Kiểm kê và xác lập phạm vi

Owner phối hợp với steward và kỹ thuật nhận diện dữ liệu nguồn, ý nghĩa trường, mục đích, nơi lưu và đường đi. Tài sản dữ liệu không chỉ là bảng trong database; có thể là file xuất, event, dashboard, dữ liệu trong cache hoặc hồ sơ chia sẻ đối tác.

Điều cần ghi rõ là **ranh giới sở hữu**: owner của dữ liệu nguồn chịu trách nhiệm gì khi dữ liệu được sao chép, ai chịu trách nhiệm đầu ra dẫn xuất, khi nào cần owner mới và quy trình chuyển giao ra sao. Với tài sản trải rộng nhiều miền, có thể cần nhiều bên phối hợp nhưng vẫn phải có đầu mối quyết định cho từng phạm vi.

### 3.2. Phân loại và đánh giá ảnh hưởng

Owner cung cấp ngữ cảnh nghiệp vụ để đánh giá hậu quả nếu dữ liệu bị đọc trái phép, sửa sai hoặc không sử dụng được. Nhãn nhạy cảm phải được xác định theo quy tắc phân loại thống nhất và có thể cần tham vấn bảo mật/quyền riêng tư.

Ví dụ, địa chỉ giao hàng và số điện thoại gắn với cá nhân có thể cần bảo vệ ở mức cao hơn mô tả sản phẩm đã công bố. Tuy vậy, một mã đơn riêng lẻ cũng có thể trở nên nhạy cảm nếu dùng để truy ngược thông tin khách hàng. Phải xét **ngữ cảnh, khả năng liên kết và quy mô tập dữ liệu**, không quyết định chỉ dựa vào tên cột.

Nhãn có giá trị khi dẫn đến các control: quyền xem/sửa/xuất, mã hóa phù hợp, masking, hạn chế log, kiểm soát bản sao, backup và môi trường kiểm thử. **Gắn nhãn không phải bằng chứng control đã hoạt động.**

### 3.3. Xác định mục đích và tối thiểu hóa

Khi tính năng muốn thu thập hoặc dùng thêm dữ liệu, owner cần xác nhận nhu cầu, phạm vi và thẩm quyền xử lý; nếu có câu hỏi pháp lý hoặc quyền riêng tư, phải phối hợp bên chuyên trách theo quy trình.

Các câu hỏi chính:

- Dữ liệu phục vụ mục đích cụ thể nào; trường nào thực sự cần thiết?
- Có thể dùng ít trường, ít bản ghi hoặc độ chi tiết thấp hơn không?
- Chỉ cần các đơn đang xử lý hay toàn bộ lịch sử khách hàng?
- Có thể dùng dữ liệu tổng hợp hoặc đã che, thay cho giá trị định danh đầy đủ không?
- Dữ liệu sẽ bị sao chép sang API, log, báo cáo, môi trường test và đối tác nào?

Chẳng hạn, báo cáo doanh thu theo tỉnh không cần sao chép mọi tên, số điện thoại, địa chỉ đầy đủ nếu chỉ tính số liệu tổng hợp. Owner có thể yêu cầu phép chiếu trường và tổng hợp tại nguồn hoặc vùng xử lý được kiểm soát, đồng thời đánh giá khả năng suy ra người từ các nhóm quá nhỏ.

### 3.4. Quyền truy cập và chia sẻ

Owner xác định **ai cần dùng dữ liệu nào, của đối tượng nào, để làm gì, trong điều kiện gì**. Đội kỹ thuật dùng yêu cầu đó để thực thi kiểm soát tại tầng tin cậy. Chỉ ẩn nút giao diện không phải kiểm soát quyền truy cập dữ liệu.

Ví dụ, nhân viên giao hàng chỉ cần chi tiết các đơn được phân công; nhân viên hỗ trợ chỉ cần xem dữ liệu của yêu cầu đang xử lý; nhóm phân tích thường chỉ cần thống kê tổng hợp. Điều kiện truy cập phải đủ cụ thể để kiểm tra bằng các tài khoản có quyền khác nhau.

Khi chia sẻ ra ngoài, owner phải làm rõ bên nhận, trường và bản ghi, mục đích được chấp thuận, điều kiện chia sẻ tiếp, thời gian giữ và các nghĩa vụ hợp đồng/pháp lý. Việc phê duyệt phải theo đúng thẩm quyền của tổ chức. **Một lần được cấp quyền không tạo ra quyền khai thác cho mọi mục đích hoặc mọi thời điểm.**

### 3.5. Retention, xóa và bảo vệ bản sao

Owner phối hợp xác định **khi nào dữ liệu còn cần thiết** và chính sách xử lý khi mục đích kết thúc. Retention dựa trên nhu cầu vận hành, nghĩa vụ áp dụng và chính sách được phê duyệt; không suy ra một số ngày cố định chỉ từ nhãn “confidential”.

Các yêu cầu thường gồm xác định mốc bắt đầu giữ, điều kiện tiếp tục giữ, hành động khi hết hạn, phạm vi dữ liệu và bản sao phải xử lý, cùng cơ chế ghi bằng chứng. Phải xem xét database, cache, search index, file xuất, log, kho phân tích, bản sao lưu và dữ liệu kiểm thử. Với backup không thể xóa tức thì từng bản ghi, cần quy trình xử lý theo chu kỳ lưu và kiểm soát khi khôi phục.

Data custodian có thể triển khai job xóa và bảo vệ backup; data owner chịu trách nhiệm nêu nhu cầu, phối hợp quyết định retention và theo dõi kết quả theo cơ chế trách nhiệm đã thiết lập. Ngoại lệ giữ dữ liệu theo nghĩa vụ hợp lệ phải có người phê duyệt và lịch xem lại.

### 3.6. Rà soát và xử lý thay đổi

Owner cần được mời đánh giá khi thêm trường, đối tác, mục đích, hệ thống tiêu thụ hoặc thay đổi lịch lưu. Khi có sự cố hoặc kiểm toán, owner giúp xác định loại dữ liệu, phạm vi ảnh hưởng và hành động khắc phục; đội ứng cứu và các bên chuyên môn vẫn thực hiện nhiệm vụ theo quy trình tổ chức.

**Inventory phải được cập nhật liên tục**: khi đổi người phụ trách, đổi schema, ghép dữ liệu hoặc sinh bản sao mới, cần có người chịu trách nhiệm xem lại metadata và control.

## 4. Ghi data owner vào inventory

Một bản ghi inventory hữu ích giúp người khác xác định được chủ sở hữu, mục đích và nơi có dữ liệu mà không phải tra hỏi nhiều nhóm.

| Metadata | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **asset_id / asset_name** | Định danh và tên tài sản. | order.shipping_contacts / thông tin giao hàng. |
| **business_domain** | Miền nghiệp vụ. | Vận hành đơn hàng. |
| **data_owner_role / owner_contact** | Vai trò chịu trách nhiệm và đầu mối hiện hành. | Trưởng nhóm vận hành đơn; kênh yêu cầu quản trị dữ liệu. |
| **steward / custodian** | Người duy trì metadata và nhóm vận hành kỹ thuật. | Steward đơn hàng / nhóm nền tảng dữ liệu. |
| **purpose** | Mục đích sử dụng được xác định. | Giao các đơn được phân công. |
| **classification / rationale** | Nhãn và lý do. | Confidential; chứa thông tin liên hệ và vị trí giao. |
| **source / storage / downstream** | Nguồn, nơi lưu và các bản sao/đích nhận. | Order DB; API giao vận; backup; giao diện hỗ trợ. |
| **access_policy / sharing_policy** | Điều kiện truy cập và chia sẻ. | Chỉ dịch vụ và người xử lý đơn được giao. |
| **retention_policy_ref** | Tham chiếu đến lịch lưu/xóa đã duyệt. | Lịch retention dữ liệu đơn hàng. |
| **last_reviewed_at / review_triggers** | Lần rà soát gần nhất và thay đổi buộc xem lại. | Tích hợp đối tác mới hoặc bổ sung trường nhạy cảm. |

Các trường trên là **đề xuất cho mục đích quản trị**, không phải định dạng bắt buộc. Với tài sản nhạy cảm, thiếu owner, mục đích, nhãn hoặc vị trí bản sao cần được đánh dấu để ưu tiên bổ sung.

### Ví dụ bản ghi inventory bằng YAML

~~~yaml
# Minh họa metadata; không tự tạo quyền hay control khi lưu file này.
asset_id: order.shipping_contacts
asset_name: Thong tin lien he giao hang
business_domain: order_operations
data_owner:
  role: order_operations_lead
  contact: order_data_governance_group
data_steward: order_data_steward
technical_custodian: platform_data_team
purpose:
  - fulfill_assigned_orders
  - resolve_delivery_support_cases
classification:
  label: confidential
  rationale: personal_contact_and_delivery_location
data_fields:
  - recipient_name
  - delivery_phone
  - delivery_address
locations:
  primary: order_database
  derived:
    - delivery_provider_payload
    - encrypted_backup
    - controlled_support_view
access_policy: authorized_service_and_assigned_personnel_only
sharing_policy: approved_delivery_provider_for_assigned_orders
retention_policy_ref: approved_order_data_schedule
review_triggers:
  - new_purpose
  - new_recipient
  - added_personal_data_field
  - ownership_transfer
~~~

Đây là **quyết định được mô tả**, chưa phải điều khiển được thực thi. Quyền phải được áp dụng trong API/database, dữ liệu log phải được lọc thật, các bản sao phải có lịch xử lý và thay đổi metadata cần dẫn tới rà soát cấu hình liên quan.

## 5. Từ trách nhiệm owner đến control vận hành

Giả sử một hệ thống bán hàng chứa địa chỉ giao hàng được phân loại **Confidential**. Nhóm hỗ trợ yêu cầu “xem tất cả địa chỉ để tiện tra cứu”. Một data owner có trách nhiệm sẽ chuyển đề nghị này thành những câu hỏi kiểm chứng được:

| Câu hỏi nghiệp vụ | Quyết định owner cần làm rõ | Control kỹ thuật tương ứng |
| --- | --- | --- |
| Ai thật sự cần địa chỉ đầy đủ? | Chỉ vai trò xử lý giao hàng/hỗ trợ phù hợp. | Kiểm tra quyền ở API, chỉ hiện chi tiết theo điều kiện. |
| Nhân viên cần xem đơn nào? | Chỉ đơn được phân công hoặc thuộc yêu cầu hỗ trợ đang xử lý. | Lọc theo đối tượng và ngữ cảnh xác thực. |
| Có cần tải cả danh sách không? | Hạn chế truy xuất hàng loạt, thiết lập điều kiện phê duyệt. | Quyền export riêng, giới hạn payload và giám sát. |
| Đối tác cần trường gì? | Chỉ thông tin giao nhận cho đơn liên quan. | DTO chuyên biệt, loại bỏ lịch sử mua và dữ liệu khác. |
| Log được chứa gì? | Mã sự kiện/trạng thái cần thiết, không ghi địa chỉ/token. | Allowlist và lọc trước khi ghi log. |
| Dùng dữ liệu gì để test? | Dữ liệu tổng hợp nhân tạo hoặc được khử định danh phù hợp. | Pipeline test có kiểm tra dữ liệu và thời hạn giữ. |
| Khi nào xóa? | Lịch đã phê duyệt theo mục đích và nghĩa vụ. | Job retention, kiểm soát bản sao và bằng chứng chạy. |

Data owner không nhất thiết lựa chọn thuật toán mã hóa hoặc công cụ backup. Họ phải cung cấp **yêu cầu nghiệp vụ có thể kiểm chứng** để đội kỹ thuật và bảo mật triển khai giải pháp phù hợp.

## 6. Quy trình phân công, phê duyệt và bàn giao owner

~~~mermaid
flowchart TD
    A["Phát hiện hoặc tạo tài sản dữ liệu"] --> B["Kiểm kê nguồn, mục đích, luồng dữ liệu"]
    B --> C{"Đã xác nhận data owner?"}
    C -- "Chưa" --> D["Bộ phận quản trị phân công và xác nhận"]
    D --> C
    C -- "Rồi" --> E["Owner xác nhận mục đích, nhãn, nhu cầu"]
    E --> F["Tham vấn security / privacy / legal khi cần"]
    F --> G["Phê duyệt theo đúng thẩm quyền"]
    G --> H["Đội kỹ thuật thực thi control"]
    H --> I["Steward cập nhật inventory và bằng chứng"]
    I --> J{"Thay đổi mục đích, người nhận, schema, owner?"}
    J -- "Có" --> E
    J -- "Không" --> K["Rà soát định kỳ"]
    K --> J
~~~

Khi owner đổi vai trò hoặc nghỉ việc, cần bàn giao **phạm vi tài sản, nhãn, mục đích, các bên nhận, quyết định truy cập còn hiệu lực, retention, ngoại lệ và vấn đề chưa xử lý**. Metadata phải phản ánh owner mới, đồng thời rà soát quyền truy cập của người cũ để tránh duy trì quyền không cần thiết.

Đối với yêu cầu dùng dữ liệu cho mục đích mới, quy trình có thể gồm:

1. Ghi dữ liệu được yêu cầu, bản ghi, người nhận, lý do, thời hạn và mục đích.
2. Tra inventory để xác định owner dữ liệu nguồn và owner dữ liệu dẫn xuất nếu có.
3. Owner kiểm tra tính cần thiết, đề xuất ít trường hơn hoặc tổng hợp nếu đủ.
4. Bộ phận chuyên trách đánh giá yêu cầu pháp lý, quyền riêng tư, hợp đồng và bảo mật theo thẩm quyền.
5. Quyết định có ghi dấu: cho phép có điều kiện, yêu cầu chỉnh sửa hoặc từ chối.
6. Đội kỹ thuật thực thi quyền, giới hạn payload, log và retention; steward cập nhật inventory.
7. Rà soát thực tế và thu hồi quyền hoặc xử lý bản sao khi điều kiện kết thúc xuất hiện.

Không có owner được xác nhận là tín hiệu cần phân công trách nhiệm trước khi mở rộng quyền, trừ khi tổ chức có cơ chế xử lý đặc biệt đã được phê duyệt. Chữ ký owner không thể hợp thức hóa yêu cầu vượt quy định.

### RACI tham khảo

RACI gồm **R – Responsible** (trực tiếp thực hiện), **A – Accountable** (chịu trách nhiệm cuối trong thẩm quyền), **C – Consulted** (được tham vấn), **I – Informed** (được thông báo). Bảng dưới đây chỉ là ví dụ và phải sửa theo mô hình thực tế.

| Công việc | Data owner | Steward | Custodian / engineering | Security / privacy |
| --- | :---: | :---: | :---: | :---: |
| Xác nhận mục đích và trường cần dùng | A | R | C | C |
| Cập nhật metadata inventory | A | R | C | C |
| Đề xuất phân loại từ ngữ cảnh nghiệp vụ | A | R | C | C |
| Triển khai control kỹ thuật theo chính sách | C | I | A/R | C |
| Xác nhận nhu cầu truy cập/chia sẻ | A | R | C | C |
| Đề xuất retention theo nhu cầu nghiệp vụ | A | R | C | C |
| Triển khai và theo dõi job retention | C | I | A/R | C |
| Rà soát và bàn giao owner | A | R | I | I |

Trong một số tổ chức, người phê duyệt retention cuối cùng có thể thuộc pháp chế hoặc hội đồng quản trị dữ liệu; khi đó cần chỉnh RACI theo đúng cơ chế phê duyệt. Chủ sở hữu dữ liệu phải phối hợp với trách nhiệm pháp lý và quản trị chung.

## 7. Owner phải theo dữ liệu qua các bản sao

Một nguồn dữ liệu có thể được gửi qua queue, xuất file, đưa vào kho phân tích, log hoặc backup. Mỗi đích cần có **trách nhiệm bảo vệ được xác định**:

~~~mermaid
flowchart LR
    O["Owner nghiệp vụ đơn hàng"] --> S["Order DB"]
    S --> P["Payload đối tác giao vận"]
    S --> A["Kho phân tích"]
    S --> B["Backup"]
    S --> L["Log và tracing"]
    A --> R["Báo cáo tổng hợp"]
~~~

- Bản sao chứa thông tin liên hệ gốc cần bảo vệ tương ứng; chuyển định dạng không tự làm giảm độ nhạy cảm.
- Dữ liệu được tổng hợp có thể ít chi tiết hơn nhưng vẫn phải đánh giá nguy cơ tái nhận diện khi nhóm quá nhỏ.
- Kết hợp dữ liệu từ nhiều nguồn có thể làm tăng độ nhạy cảm; cần owner cho tài sản dẫn xuất và cơ chế tham vấn owner nguồn.
- Dữ liệu kiểm thử cần giới hạn nguồn, trường, quyền và thời gian lưu; ưu tiên dữ liệu sinh nhân tạo, tránh bí mật thật.
- Đối tác phải có giới hạn mục đích và chia sẻ tiếp; không thể mặc nhiên tái dùng dữ liệu giao nhận cho marketing.
- Với backup, owner và custodian phải có quy tắc về thời gian giữ và việc xử lý dữ liệu sau khi khôi phục.

## 8. Đánh giá owner có hoạt động hiệu quả hay không

| Câu hỏi kiểm tra | Bằng chứng |
| --- | --- |
| Tài sản quan trọng có owner hiện hành? | Inventory có vai trò, đầu mối, ngày xác nhận và người thay thế. |
| Owner biết dữ liệu được dùng vào mục đích nào? | Danh sách mục đích, người nhận và quyết định chia sẻ. |
| Quyền truy cập phản ánh phạm vi được duyệt? | Kiểm tra API/DB theo người dùng, bản ghi, hành động. |
| Dữ liệu nhạy cảm có lọt vào log hoặc test? | Kiểm tra payload, mẫu log với dữ liệu giả, nguồn dữ liệu seed. |
| Dữ liệu hết hạn có được xử lý? | Lịch retention, kết quả job, lỗi tồn đọng và ngoại lệ đã duyệt. |
| Owner thay đổi có bàn giao? | Biên bản bàn giao, thay đổi metadata và rà soát quyền. |
| Có đánh giá lại khi thêm trường/đối tác? | Yêu cầu thay đổi, quyết định phê duyệt và bản đồ luồng cập nhật. |

Chỉ số có thể theo dõi là **tỷ lệ tài sản nhạy cảm có owner được xác nhận**, **tỷ lệ tài sản có mục đích và retention**, **số yêu cầu truy cập chưa được quyết định đúng hạn** và **số bản sao chưa rõ trách nhiệm**. Các số liệu này phát hiện khoảng trống; chỉ có tên owner trên giấy chưa chứng minh control đã được thực thi.

### Những sai lầm phổ biến

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Ghi “IT” làm owner của mọi dữ liệu. | Người vận hành hạ tầng không có thẩm quyền nghiệp vụ. | Phân owner theo miền dữ liệu và trách nhiệm quyết định. |
| Ghi tên cá nhân nhưng không xác định vai trò kế nhiệm. | Nghỉ việc hoặc chuyển nhóm làm mất đầu mối. | Gắn owner với vai trò/đơn vị và quy trình bàn giao. |
| Owner chỉ xuất hiện khi có sự cố. | Thu thập thừa và phân quyền rộng hình thành từ thiết kế. | Đưa owner vào quy trình thêm trường, luồng xử lý và chia sẻ. |
| Owner có thể “phê duyệt mọi thứ”. | Quyết định vượt thẩm quyền, chính sách hoặc pháp luật. | Quy định ngưỡng phê duyệt và tham vấn bắt buộc. |
| Chỉ quản lý bảng nguồn. | Log, backup, file xuất và kho phân tích thiếu trách nhiệm. | Ghi lineage, owner của bản sao và dữ liệu dẫn xuất. |
| Chỉ gắn nhãn mà không kiểm tra control. | Nhãn không ngăn truy cập sai hay ghi log quá mức. | Gắn quyết định với người thực thi và bằng chứng. |

## 9. Bài tập thực hành: chọn owner cho hệ thống bán hàng

**Bối cảnh.** Một hệ thống có năm tài sản:

1. **customer_profiles:** email, số điện thoại và hồ sơ tài khoản.
2. **shipping_addresses:** người nhận, số liên lạc và địa chỉ giao hàng.
3. **payment_transactions:** mã giao dịch, trạng thái thanh toán, dữ liệu đối soát.
4. **delivery_metrics:** số đơn giao thành công theo tỉnh, ngày và nhà vận chuyển.
5. **application_logs:** sự kiện từ nhiều dịch vụ, đôi khi chứa mã đơn.

Đội hạ tầng vận hành toàn bộ database và đề xuất làm owner duy nhất. Nhóm marketing muốn lấy **shipping_addresses** để triển khai mục đích mới; nhóm kiểm thử muốn sao chép dữ liệu sản xuất nguyên dạng.

**Yêu cầu:** phân công owner phù hợp, mô tả vai trò steward/custodian; xác định nơi nhiều bên phải phối hợp; đề xuất biện pháp tối thiểu hóa, kiểm soát chia sẻ/test, retention và một phép kiểm tra quyền truy cập.

**Hướng giải tham khảo:**

| Tài sản | Ứng viên owner nghiệp vụ | Lý do xem xét |
| --- | --- | --- |
| customer_profiles | Chủ quy trình quản lý khách hàng/tài khoản. | Hiểu mục đích định danh, đăng nhập và liên hệ. |
| shipping_addresses | Chủ quy trình vận hành đơn/giao nhận. | Quyết định thông tin nào cần để giao đúng đơn. |
| payment_transactions | Chủ quy trình tài chính/thanh toán. | Hiểu đối soát, tính toàn vẹn và nghĩa vụ lưu giữ. |
| delivery_metrics | Chủ báo cáo hoặc vận hành giao nhận. | Định nghĩa chỉ số, mức chi tiết và phạm vi xem. |
| application_logs | Chủ quy trình vận hành/quan sát ứng dụng phối hợp owner nguồn. | Quy định nhu cầu chẩn đoán, hạn lưu và lọc thông tin nhạy cảm. |

Đây là gợi ý theo giả định, cần xác nhận quyền quyết định thực tế. Đội hạ tầng có thể làm **custodian** cho nhiều tài sản. Với đề xuất marketing, cần đánh giá mục đích mới, tính cần thiết, thẩm quyền và căn cứ xử lý phù hợp trước khi cấp dữ liệu; cân nhắc dữ liệu tổng hợp hoặc ít định danh. Với test, ưu tiên dữ liệu sinh nhân tạo hoặc dữ liệu đã khử định danh được kiểm tra, kèm giới hạn quyền và thời gian lưu. Một kiểm tra cụ thể: dùng tài khoản không được phân công yêu cầu lấy toàn bộ địa chỉ qua API; hệ thống phải từ chối và log không được chứa địa chỉ hoặc token thật.

## 10. Checklist khi thêm tài sản vào inventory

1. **Data owner là ai?** Có vai trò, đầu mối và người thay thế đã xác nhận không?
2. **Ai là steward và custodian?** Đã biết ai duy trì metadata, ai thực thi control chưa?
3. **Dữ liệu chứa gì và ở đâu?** Đã tính cả API, queue, log, bản sao, backup và test chưa?
4. **Mục đích và nhãn là gì?** Đã ghi lý do, người nhận và phạm vi bảo vệ chưa?
5. **Ai được đọc, sửa, xuất, chia sẻ?** Điều kiện có thể cưỡng chế và kiểm tra không?
6. **Có dữ liệu thừa không?** Có thể bỏ trường, lọc bản ghi, giảm chi tiết hoặc masking không?
7. **Retention và xóa ra sao?** Đã có lịch duyệt, chủ trách nhiệm, bằng chứng và ngoại lệ chưa?
8. **Khi thay đổi owner, mục đích hoặc schema thì sao?** Có quy trình rà soát và bàn giao không?

**Data owner là điểm neo trách nhiệm của data inventory.** Khi chủ sở hữu nghiệp vụ được xác định đúng, ghi rõ thẩm quyền và gắn với quy trình phê duyệt, tổ chức có thể biến danh mục dữ liệu thành những quyết định bảo vệ kiểm chứng được: vì sao dữ liệu được thu thập, cần giới hạn đến mức nào, ai có thể sử dụng hoặc chia sẻ, những bản sao nào phải bảo vệ và khi nào dữ liệu cần được xử lý theo chính sách vòng đời.
