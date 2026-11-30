# Phân quyền theo cluster, index, document và field trong Elasticsearch

Một ứng dụng quản lý đơn hàng thường có nhiều loại người dùng: dịch vụ backend cần ghi đơn, dashboard chỉ đọc báo cáo, nhân viên hỗ trợ chỉ được xem đơn thuộc phạm vi phụ trách và nhóm vận hành cần theo dõi trạng thái cluster. Nếu mọi tài khoản đều dùng chung một user có quyền rộng, một lỗi cấu hình hoặc credential bị lộ có thể ảnh hưởng toàn bộ dữ liệu.

Elasticsearch Security cung cấp mô hình role-based access control (RBAC). Quyền được cấp qua **role**, role được gán cho user hoặc API key, và mỗi privilege xác định những hành động được phép ở một phạm vi cụ thể. Có thể phân quyền ở cấp cluster, index, document và field. Document-level security (DLS) giới hạn document mà một principal được đọc; field-level security (FLS) giới hạn field được trả về trong kết quả đọc.

Bài học thuộc chương **Bảo mật** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào thiết kế quyền theo nguyên tắc least privilege, phân biệt phạm vi cluster/index, và áp dụng DLS/FLS cho dữ liệu nhiều tenant.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích RBAC và nguyên tắc least privilege.
2. Phân biệt cluster privilege và index privilege.
3. Thiết kế role theo trách nhiệm của ứng dụng và người dùng.
4. Tạo, đọc và kiểm tra role bằng Security API.
5. Hiểu quyền được cộng gộp khi user có nhiều role.
6. Dùng document-level security để giới hạn document được đọc.
7. Dùng field-level security để giới hạn field được trả về.
8. Hiểu cách DLS/FLS kết hợp khi có nhiều role.
9. Nhận biết giới hạn của DLS/FLS đối với thao tác ghi và metadata.
10. Kiểm tra quyền hiệu lực và kiểm thử truy cập âm tính.
11. Tách quyền của ứng dụng, dashboard và quản trị viên.
12. Tích hợp credential và quyền Elasticsearch an toàn trong Java/Spring.

## 2. RBAC và nguyên tắc least privilege

RBAC là mô hình cấp quyền thông qua role thay vì gán từng hành động trực tiếp cho từng user. Một role mô tả những hành động được phép; user hoặc API key nhận quyền thông qua role được gán.

Luồng phân quyền:

~~~mermaid
flowchart TD
    U["User hoặc API key"] --> R["Một hoặc nhiều role"]
    R --> C["Cluster privileges"]
    R --> I["Index privileges"]
    I --> D["Document-level query"]
    I --> F["Field-level rules"]
    C --> A["Các API cluster được phép"]
    D --> S["Tập document được đọc"]
    F --> O["Các field được trả về"]
    I --> X["Các thao tác trên index"]
~~~

Nguyên tắc least privilege yêu cầu chỉ cấp quyền cần thiết cho nhiệm vụ:

- Dịch vụ ghi đơn hàng không cần quyền quản trị user hoặc cluster settings.
- Dashboard chỉ đọc không cần quyền index, update hoặc delete document.
- Nhân viên hỗ trợ không cần quyền xem field thanh toán nội bộ.
- Tài khoản vận hành cluster cần quyền quản trị phù hợp, nhưng không nên dùng làm credential cho ứng dụng.

Không cấp quyền rộng như all hoặc manage cho ứng dụng chỉ vì muốn tránh lỗi authorization trong quá trình phát triển.

## 3. Các lớp phân quyền

Elasticsearch Security có nhiều phạm vi quyền:

| Phạm vi | Điều khiển | Ví dụ |
|---|---|---|
| Cluster | Hành động áp dụng ở cấp cluster | Xem health, quản lý template, quản lý security |
| Index | Hành động trên index/data stream/alias được chỉ định | Search, index, update, delete |
| Document | Document nào được đọc | Chỉ đọc order có tenant_id = tenant-a |
| Field | Field nào được trả về | Đọc status và amount nhưng không đọc internal_notes |

Cluster privilege và index privilege là hai nhóm riêng. Có quyền monitor cluster không tự động cho phép đọc document trong mọi index; có quyền read trên một index cũng không tự động cho phép thay đổi cluster settings.

DLS/FLS bổ sung điều kiện chi tiết bên trong quyền đọc index. Chúng không thay thế việc cấp index privilege cơ bản.

## 4. Cluster privileges

Cluster privilege kiểm soát các API hoạt động trên cluster hoặc metadata toàn cluster. Một số privilege thường gặp:

| Privilege | Mục đích khái quát |
|---|---|
| monitor | Đọc thông tin giám sát cluster và trạng thái |
| manage | Quản lý nhiều tài nguyên/cấu hình cluster |
| manage_security | Quản lý user, role, API key và security settings |
| manage_api_key | Quản lý API key theo phạm vi được phép |
| monitor_enrich | Theo dõi tài nguyên enrich |
| manage_ilm | Quản lý lifecycle policy |
| manage_index_templates | Quản lý index template |

Danh sách privilege và API được bao phủ có thể thay đổi theo phiên bản Elasticsearch. Tra cứu privilege reference của đúng phiên bản đang chạy trước khi thiết kế role quản trị.

### 4.1. Ví dụ role chỉ giám sát cluster

Role sau cho phép xem trạng thái cluster và đọc dữ liệu trong các index orders:

~~~http
PUT /_security/role/orders_observer
{
  "cluster": [
    "monitor"
  ],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ]
}
~~~

Role này không có manage hoặc manage_security. Tài khoản được gán role không thể dựa vào monitor để tạo user, thay đổi role hay cập nhật cluster settings.

### 4.2. Quyền quản trị security

Privilege manage_security rất nhạy cảm vì có thể cho phép thay đổi danh tính và quyền truy cập. Chỉ cấp cho nhóm quản trị được ủy quyền, không cấp cho dashboard hoặc service ghi dữ liệu.

Không dùng cluster privilege để giải quyết một vấn đề chỉ liên quan đến index. Hãy cấp đúng index privilege trên đúng index pattern.

## 5. Index privileges

Index privilege giới hạn hành động trên danh sách index, alias hoặc data stream trong role descriptor.

Một số privilege thường gặp:

| Privilege | Mục đích |
|---|---|
| read | Đọc/search document |
| write | Thực hiện các thao tác ghi phổ biến |
| index | Index document |
| create_doc | Tạo document mới |
| create_index | Tạo index |
| delete | Xóa document |
| delete_index | Xóa index |
| view_index_metadata | Đọc metadata index và mapping |
| manage | Quản lý index và nhiều thao tác quản trị liên quan |
| monitor | Xem thống kê/trạng thái index |

Các privilege có thể bao hàm nhiều action cấp thấp. Ví dụ write rộng hơn một thao tác index đơn lẻ. Khi cần giới hạn chính xác, tham khảo privilege reference thay vì tự suy luận chỉ từ tên.

### 5.1. Role chỉ đọc orders

~~~http
PUT /_security/role/orders_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ]
}
~~~

Role này cho phép đọc các index khớp orders-*. Nó không cấp write, delete hoặc manage.

### 5.2. Role ghi đơn hàng

~~~http
PUT /_security/role/orders_writer
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-write"
      ],
      "privileges": [
        "write"
      ]
    }
  ]
}
~~~

Ví dụ dùng alias orders-write làm đích ghi. Ứng dụng không cần quyền quản trị mọi index orders-* nếu chỉ được phép ghi qua alias đã thiết kế.

### 5.3. Role tạo index

Nếu một service thực sự cần tạo index, cấp create_index trên đúng pattern cần thiết:

~~~http
PUT /_security/role/orders_index_creator
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "create_index",
        "view_index_metadata"
      ]
    }
  ]
}
~~~

Tách quyền tạo index khỏi quyền ghi document giúp kiểm soát schema và lifecycle. Trong nhiều hệ thống, migration/deployment job tạo index/template, còn ứng dụng runtime chỉ ghi vào index hoặc alias đã tồn tại.

## 6. Role descriptor và gán role

Role được tạo bằng Security API hoặc giao diện quản trị phù hợp. Một role descriptor thường có:

- cluster: danh sách cluster privileges.
- indices: danh sách index patterns, privileges và tùy chọn DLS/FLS.
- applications: quyền cho các ứng dụng tích hợp nếu dùng.
- run_as: user mà principal được phép impersonate theo cơ chế run-as.
- metadata: thông tin mô tả phục vụ quản trị.

Ví dụ đọc role:

~~~http
GET /_security/role/orders_reader
~~~

User hoặc API key nhận quyền thông qua role được gán/cấu hình. Việc tạo user và quản lý password nên thực hiện bằng quy trình bảo mật của tổ chức; không ghi password thật vào lesson, source code hoặc log.

### 6.1. Quyền được cộng gộp

Nếu user có nhiều role, quyền hiệu lực thường là hợp của các quyền được cấp. Role hạn chế không làm giảm quyền rộng đã được role khác cấp.

Ví dụ:

- Role A cho read trên orders-2026-*.
- Role B cho write trên orders-*.
- User có cả A và B sẽ có quyền đọc/ghi trên các index giao nhau theo privilege tương ứng.

Không thể tạo một role deny để thu hồi quyền mà role khác đã cấp. Muốn giảm quyền, phải loại bỏ hoặc thu hẹp role rộng.

## 7. Phân quyền theo index pattern, alias và data stream

Index pattern giúp gom quyền theo nhóm dữ liệu:

- orders-read-* cho dữ liệu đọc.
- orders-write cho alias ghi.
- audit-* cho audit events.
- app-logs-* cho log.

Ví dụ:

~~~http
PUT /_security/role/audit_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "audit-*"
      ],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ]
}
~~~

Role chỉ áp dụng cho các resource khớp names. Hãy kiểm tra alias/data stream thực tế mà ứng dụng sử dụng và không cấp pattern rộng hơn dự định.

Nếu ứng dụng ghi qua alias, quyền cần phù hợp với alias và index đích theo hành vi API. Với data stream, cần dùng privilege tương ứng cho thao tác ghi/create và quyền trên data stream/backing indices theo thiết kế. Kiểm thử bằng đúng endpoint mà ứng dụng sẽ gọi.

## 8. Document-level security (DLS)

DLS giới hạn document mà user có thể đọc trên một index. DLS được cấu hình trong role descriptor bằng query dạng JSON được biểu diễn thành chuỗi.

Ví dụ dữ liệu orders có field tenant_id. Nhân viên tenant-a chỉ được đọc document của tenant-a.

### 8.1. Tạo role DLS theo tenant

~~~http
PUT /_security/role/tenant_a_orders_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read"
      ],
      "query": "{\"term\":{\"tenant_id\":\"tenant-a\"}}"
    }
  ]
}
~~~

Query DLS được áp dụng như một điều kiện lọc đối với document mà principal đọc được. Search của tenant-a chỉ nhìn thấy document có tenant_id là tenant-a.

### 8.2. DLS với nhiều điều kiện

Có thể dùng bool query để kết hợp tenant, trạng thái và điều kiện khác:

~~~http
PUT /_security/role/tenant_a_active_orders_reader
{
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read"
      ],
      "query": "{\"bool\":{\"filter\":[{\"term\":{\"tenant_id\":\"tenant-a\"}},{\"term\":{\"status\":\"active\"}}]}}"
    }
  ]
}
~~~

DLS query dùng Query DSL. Hãy bảo đảm field được tham chiếu có mapping và dữ liệu nhất quán trên mọi index khớp pattern.

### 8.3. DLS áp dụng cho đọc

DLS là cơ chế giới hạn document trong các hoạt động đọc/search được hỗ trợ. Không dùng DLS để giới hạn document mà một user có thể index, update hoặc delete. Nếu principal có write privilege, cần kiểm soát write ở privilege, alias, ứng dụng hoặc mô hình index riêng.

Ví dụ role chỉ có read giúp tránh nhầm lẫn: query DLS giới hạn tập document nhìn thấy, còn quyền write không được cấp.

## 9. Field-level security (FLS)

FLS giới hạn field mà user được phép đọc trong kết quả. Có thể dùng grant để chỉ định field được phép và except để loại field khỏi tập grant.

Ví dụ nhân viên hỗ trợ được xem order_id, tenant_id, status và amount, nhưng không được xem internal_notes:

~~~http
PUT /_security/role/orders_support_reader
{
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read"
      ],
      "field_security": {
        "grant": [
          "order_id",
          "tenant_id",
          "status",
          "amount",
          "created_at"
        ],
        "except": [
          "internal_notes"
        ]
      }
    }
  ]
}
~~~

Với grant, chỉ field được liệt kê được trả về theo phạm vi FLS. Có thể dùng wildcard để mô tả nhóm field, nhưng cần kiểm tra kỹ vì field mới được thêm có thể vô tình khớp wildcard.

### 9.1. Grant và except

Ví dụ cho phép hầu hết field nhưng loại dữ liệu bí mật:

~~~json
{
  "grant": [
    "*"
  ],
  "except": [
    "internal_notes",
    "payment.card_number",
    "payment.token"
  ]
}
~~~

Khi dùng except, hãy kiểm tra mapping nested/object và cách đặt tên field. Đừng giả định mọi field mới đều bị ẩn nếu quy tắc grant dùng wildcard.

### 9.2. FLS không phải write validation

FLS kiểm soát field được đọc theo các thao tác được hỗ trợ. Nó không thay thế mapping, validation hoặc quy tắc ghi dữ liệu. Không cấp write privilege cho một user rồi kỳ vọng FLS ngăn user ghi vào field nhạy cảm.

Nếu cần giới hạn field được phép ghi, hãy thiết kế API nghiệp vụ chỉ nhận các field cho phép, dùng role/privilege thích hợp và kiểm tra payload ở tầng ứng dụng. Kiểm thử các API write cụ thể trên phiên bản Elasticsearch đang chạy.

## 10. Kết hợp DLS và FLS

DLS và FLS có thể khai báo trong cùng một index privilege entry:

~~~http
PUT /_security/role/tenant_a_support_reader
{
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read"
      ],
      "query": "{\"term\":{\"tenant_id\":\"tenant-a\"}}",
      "field_security": {
        "grant": [
          "order_id",
          "tenant_id",
          "status",
          "amount",
          "created_at"
        ],
        "except": [
          "internal_notes",
          "payment.*"
        ]
      }
    }
  ]
}
~~~

Role này giới hạn document theo tenant-a và giới hạn field được đọc. Nó phù hợp với một persona chỉ đọc như dashboard hỗ trợ.

### 10.1. DLS/FLS khi có nhiều role

Đây là điểm cần đặc biệt chú ý. Quyền từ nhiều role được kết hợp:

- DLS query của các role trên cùng index được kết hợp theo phép OR.
- FLS grants từ các role được hợp lại; một role cấp quyền đọc rộng hơn có thể làm mất tác dụng của giới hạn field từ role khác.
- Nếu một role cho phép đọc không có DLS restriction trên cùng index, user có thể có quyền đọc document rộng hơn dự kiến.

Ví dụ user có:

- Role tenant-a: chỉ đọc tenant-a.
- Role tenant-b: chỉ đọc tenant-b.

Hai điều kiện DLS có thể cho phép đọc document của tenant-a hoặc tenant-b. Nếu user còn có role read rộng trên orders-*, điều kiện tenant có thể không còn giới hạn như mong muốn.

Không gán nhiều role DLS/FLS cho một user mà không kiểm tra quyền hiệu lực tổng thể.

### 10.2. Tránh role chồng lấn ngoài dự kiến

Tách role theo persona rõ ràng:

- tenant-a-support: DLS tenant-a, FLS cho màn hình hỗ trợ.
- tenant-b-support: DLS tenant-b, FLS cho màn hình hỗ trợ.
- orders-admin-reader: đọc rộng có chủ đích.

Không gán role admin reader cho user tenant chỉ để họ xem thêm một field. Hãy tạo role hẹp đáp ứng đúng nhu cầu.

## 11. Các giới hạn và điểm cần kiểm thử của DLS/FLS

DLS/FLS là lớp kiểm soát đọc mạnh, nhưng không nên xem là thay thế toàn bộ ranh giới bảo mật:

1. DLS không hạn chế thao tác ghi, update hoặc delete.
2. FLS không phải cơ chế validation cho payload ghi.
3. Quyền được cộng gộp; role rộng có thể làm mất tác dụng của role hạn chế.
4. DLS/FLS có thể ảnh hưởng hiệu năng của query, aggregation và cache; cần benchmark workload thật.
5. Một số API hoặc tính năng có thể có giới hạn tương thích theo phiên bản, subscription và loại deployment.
6. Các query DLS phụ thuộc mapping và field có mặt trên index khớp pattern.
7. Metadata index, alias, field mapping hoặc thông tin thống kê có thể cần privilege riêng và không đồng nghĩa với document access.

FLS chủ yếu kiểm soát field được trả về. Không dùng việc ẩn field trong response làm bằng chứng rằng người dùng không thể suy luận thông tin từ query, aggregation, sort, error hoặc các API khác. Với dữ liệu nhạy cảm cao, kiểm thử các đường truy cập phụ và cân nhắc tách index hoặc dịch vụ theo ranh giới bảo mật.

Tính năng DLS/FLS và các giới hạn cụ thể phụ thuộc phiên bản Elasticsearch và subscription/deployment. Xác nhận với tài liệu chính thức của phiên bản đang vận hành trước khi dùng làm ranh giới compliance.

## 12. Kiểm tra quyền hiệu lực

Định nghĩa role đúng chưa đủ; cần kiểm tra quyền cuối cùng của principal sau khi mọi role được kết hợp.

### 12.1. Xem privileges của principal hiện tại

~~~http
GET /_security/user/_privileges
~~~

API trả về quyền hiệu lực của user đang xác thực. Dùng để kiểm tra cluster, index và application privileges.

### 12.2. Kiểm tra một hành động cụ thể

~~~http
POST /_security/user/_has_privileges
{
  "cluster": [
    "monitor"
  ],
  "index": [
    {
      "names": [
        "orders-2026"
      ],
      "privileges": [
        "read",
        "write",
        "delete"
      ]
    }
  ]
}
~~~

Response cho biết principal có từng privilege được yêu cầu hay không. API này kiểm tra privilege, không thay thế việc kiểm thử kết quả DLS/FLS trên dữ liệu mẫu.

### 12.3. Kiểm thử đọc và ghi

Với mỗi persona, kiểm tra cả trường hợp được phép và bị từ chối:

- Search index nằm trong pattern được cấp.
- Search index ngoài pattern.
- Đọc document thuộc tenant được phép.
- Đọc document thuộc tenant khác.
- Đọc field được grant.
- Kiểm tra field bị ẩn.
- Thử index/update/delete khi role chỉ có read.
- Thử cluster API khi role không có cluster privilege.

Một bài kiểm thử chỉ xác nhận request hợp lệ thành công là chưa đủ. Cần kiểm tra request trái phép thực sự bị từ chối hoặc không làm lộ dữ liệu.

## 13. Thiết kế role theo persona

Ví dụ ma trận quyền cho một hệ thống orders:

| Persona | Cluster | Index | DLS/FLS |
|---|---|---|---|
| Order API | Không cần quyền cluster rộng | write trên alias orders-write | Không cần |
| Dashboard | monitor nếu cần health; read trên orders-* | read | Có thể giới hạn theo dashboard |
| Tenant support | Không cần | read trên orders-* | DLS theo tenant, FLS theo field |
| Data migration job | Quyền cần cho migration cụ thể | read/write hoặc create_index trên pattern hẹp | Thường không |
| Security administrator | manage_security theo trách nhiệm | Chỉ cấp thêm khi cần | Quản lý role/policy |
| Cluster operator | monitor/manage theo nhiệm vụ | Index privileges theo tác vụ vận hành | Không dùng credential ứng dụng |

### 13.1. Tách writer và reader

Một service thường cần ghi document nhưng không cần search mọi dữ liệu. Dashboard thường cần đọc nhưng không cần ghi. Dùng hai role riêng giảm hậu quả nếu credential bị lộ.

### 13.2. Tách quyền deploy và runtime

Quy trình deploy có thể cần tạo index template, ILM policy hoặc index. Runtime service thường chỉ cần ghi vào alias hoặc data stream đã tạo. Tách hai credential để tránh cấp quyền quản trị cho tiến trình phục vụ request.

### 13.3. Tenant isolation

DLS có thể hỗ trợ tenant isolation khi nhiều tenant dùng chung index. Tenant identifier phải được ghi đáng tin cậy và không cho client tự sửa thành tenant khác. Nếu tenant_id do client gửi trực tiếp mà không được xác thực ở backend, DLS không thể sửa lỗi trust boundary đó.

Với yêu cầu cách ly mạnh, cân nhắc index riêng, cluster riêng hoặc service boundary riêng. Chọn mô hình dựa trên mức độ nhạy cảm, chi phí và yêu cầu vận hành.

## 14. Quản lý role an toàn

Các thao tác quản lý role:

~~~http
GET /_security/role
GET /_security/role/orders_reader
~~~

Tạo hoặc cập nhật role bằng PUT:

~~~http
PUT /_security/role/orders_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-*"
      ],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ],
  "metadata": {
    "owner": "orders-platform",
    "purpose": "Read-only access for order dashboards"
  }
}
~~~

Xóa role khi không còn được sử dụng:

~~~http
DELETE /_security/role/orders_reader
~~~

Trước khi xóa hoặc sửa role, kiểm tra user/API key phụ thuộc và đánh giá tác động. Quản lý role bằng source-controlled configuration hoặc quy trình triển khai có review để tránh thay đổi thủ công không truy vết.

## 15. API key và quyền tối thiểu cho ứng dụng

API key có thể được dùng làm credential cho service-to-service. Khi tạo API key, role descriptor giới hạn quyền mà key được cấp theo quy tắc API key; quyền hiệu lực bị giới hạn bởi quyền của principal tạo key và role descriptors được chỉ định.

Ví dụ minh họa tạo key chỉ đọc:

~~~http
POST /_security/api_key
{
  "name": "orders-dashboard",
  "role_descriptors": {
    "orders_dashboard_reader": {
      "cluster": [],
      "indices": [
        {
          "names": [
            "orders-*"
          ],
          "privileges": [
            "read"
          ]
        }
      ]
    }
  }
}
~~~

Response chứa API key secret. Chỉ hiển thị/lưu secret theo cơ chế secret management an toàn; không đưa secret vào source control, log, ticket hoặc tài liệu học tập. Thu hồi key khi service không còn cần hoặc khi nghi ngờ bị lộ.

API key không tự động là cách để mở rộng quyền vượt quá principal tạo key. Hãy xác nhận effective privileges và thử các API thực tế bằng key mới tạo.

## 16. Tích hợp Java API Client và Spring Data Elasticsearch

Java API Client hỗ trợ xác thực bằng API key hoặc cơ chế authentication được triển khai trong cluster. Ví dụ tạo transport với API key:

Response tạo API key có trường encoded chứa giá trị đã mã hóa Base64 của cặp ID và secret. Nếu truyền trường encoded vào factory, không mã hóa Base64 lần thứ hai.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.Header;
import org.apache.http.message.BasicHeader;
import org.elasticsearch.client.RestClient;
import org.apache.http.HttpHost;

public class ElasticsearchClientFactory {
    public static ElasticsearchClient create(
            String endpoint,
            String encodedApiKey) {
        Header authorization = new BasicHeader(
                "Authorization",
                "ApiKey " + encodedApiKey);

        RestClient restClient = RestClient.builder(
                        HttpHost.create(endpoint))
                .setDefaultHeaders(new Header[]{authorization})
                .build();

        ElasticsearchTransport transport = new RestClientTransport(
                restClient,
                new JacksonJsonpMapper());

        return new ElasticsearchClient(transport);
    }
}
~~~

Ví dụ minh họa header ApiKey và cần điều chỉnh theo phiên bản Java API Client/low-level REST client trong dự án. Trong production, lấy API key từ secret manager hoặc biến môi trường được quản lý an toàn; không hardcode key vào source.

Với Spring Data Elasticsearch, cấu hình client dùng credential của service. Repository và ElasticsearchOperations thực hiện thao tác theo quyền của credential đó. Không dùng tài khoản admin trong application.yml. Tách credential theo service hoặc workload để mỗi thành phần chỉ có quyền cần thiết.

## 17. TLS, credential và quản lý bí mật

Phân quyền đúng không đủ nếu credential truyền qua mạng không được bảo vệ.

- Dùng HTTPS/TLS cho kết nối client tới Elasticsearch.
- Xác minh certificate và hostname; không tắt kiểm tra TLS trong production.
- Lưu password/API key trong secret manager hoặc cơ chế secret injection.
- Luân chuyển credential và thu hồi credential không còn dùng.
- Không ghi Authorization header hoặc API key vào log.
- Dùng tài khoản riêng cho từng ứng dụng, job và dashboard.
- Theo dõi audit/security logs theo chính sách của cluster.

Không chia sẻ một admin credential cho mọi service. Khi một service bị xâm nhập, quyền giới hạn giúp giảm phạm vi ảnh hưởng.

## 18. Audit và theo dõi truy cập

Tùy phiên bản, subscription và deployment, Elasticsearch có thể cung cấp audit logging cho sự kiện security. Audit log hỗ trợ điều tra:

- Ai đã xác thực.
- Request bị từ chối vì quyền nào.
- Thay đổi user/role/API key.
- Truy cập tài nguyên nhạy cảm.

Audit logging có thể tạo thêm dữ liệu và chi phí vận hành. Chọn event phù hợp, bảo vệ log và xác định retention. Không lưu credential hoặc nội dung nhạy cảm không cần thiết trong audit pipeline.

## 19. Quy trình thiết kế và kiểm thử quyền

Một quy trình thực tế:

1. Liệt kê persona: service writer, dashboard reader, support, operator và security admin.
2. Liệt kê API mà từng persona cần gọi.
3. Xác định index/alias/data stream đích.
4. Chọn cluster và index privileges tối thiểu.
5. Xác định có cần DLS/FLS không.
6. Thiết kế DLS query dựa trên field tenant đáng tin cậy.
7. Thiết kế FLS theo field thực sự cần hiển thị.
8. Kiểm tra role chồng lấn và quyền được cộng gộp.
9. Tạo role trên môi trường thử nghiệm.
10. Gán role/API key cho principal thử nghiệm.
11. Kiểm tra effective privileges.
12. Chạy positive tests và negative tests.
13. Kiểm tra query, aggregation, sort và API metadata liên quan.
14. Benchmark DLS/FLS trên dữ liệu gần production.
15. Đưa role definition vào quy trình version control/review.
16. Theo dõi, rà soát và thu hồi quyền không còn cần thiết.

## 20. Những lỗi thường gặp

**Lỗi 1 — Dùng một admin user cho mọi ứng dụng.** Credential bị lộ có thể cho phép thay đổi security và cluster.

**Lỗi 2 — Nghĩ role hẹp có thể phủ định role rộng.** Quyền thường được cộng gộp; phải loại role cấp quyền quá rộng.

**Lỗi 3 — Chỉ giới hạn index nhưng quên document.** User có thể đọc mọi tenant trong index nếu không có DLS hoặc ranh giới dữ liệu khác.

**Lỗi 4 — Nghĩ DLS chặn cả ghi.** DLS giới hạn document được đọc; write cần privilege và kiểm soát riêng.

**Lỗi 5 — Nghĩ FLS là validation cho field ghi.** FLS không thay thế kiểm tra payload và write authorization.

**Lỗi 6 — Gán thêm role read rộng cho user DLS.** Role rộng có thể làm DLS không còn giới hạn như dự kiến.

**Lỗi 7 — Dùng wildcard FLS thiếu kiểm tra.** Field mới có thể vô tình được grant.

**Lỗi 8 — Tenant ID do client tự quyết định.** DLS chỉ đáng tin khi tenant identity được xác thực và gắn bởi thành phần tin cậy.

**Lỗi 9 — Không kiểm thử negative cases.** Cần chứng minh user không đọc được index/document/field ngoài phạm vi.

**Lỗi 10 — Coi has_privileges là kiểm thử đầy đủ DLS/FLS.** API kiểm tra privilege; cần query thực tế để xác nhận document và field output.

**Lỗi 11 — Cấp manage để ứng dụng tạo index cho tiện.** Tách deploy privilege khỏi runtime privilege.

**Lỗi 12 — Hardcode API key.** Secret cần được quản lý, luân chuyển và thu hồi.

## 21. Bài tập thực hành

### Bài 1 — Role chỉ đọc

Tạo orders_reader với read và view_index_metadata trên orders-*.

**Kết quả mong đợi:** search thành công, index/update/delete bị từ chối.

### Bài 2 — Role writer

Tạo orders_writer chỉ có write trên alias orders-write. Thử ghi qua alias và thử quản trị index ngoài phạm vi.

**Kết quả mong đợi:** service chỉ ghi được tài nguyên đã cấp.

### Bài 3 — Cluster monitor

Tạo role có monitor và đọc cluster health. Thử gọi Security API hoặc cluster settings để xác nhận không có quyền quản trị.

**Kết quả mong đợi:** phân biệt monitor với manage/manage_security.

### Bài 4 — DLS theo tenant

Tạo dữ liệu tenant-a và tenant-b. Gán DLS role cho tenant-a rồi chạy search.

**Kết quả mong đợi:** chỉ document tenant-a xuất hiện.

### Bài 5 — FLS cho support

Tạo role chỉ grant order_id, status, amount và loại internal_notes. Kiểm tra response document.

**Kết quả mong đợi:** field ngoài phạm vi không được trả về.

### Bài 6 — DLS và FLS kết hợp

Tạo role có cả query tenant và field_security. Kiểm tra document và field.

**Kết quả mong đợi:** áp dụng đồng thời hai lớp giới hạn đọc.

### Bài 7 — Role chồng lấn

Gán tenant-a role và một role read rộng cho cùng user. Kiểm tra lại kết quả.

**Kết quả mong đợi:** nhận biết quyền rộng có thể làm mất giới hạn DLS/FLS.

### Bài 8 — Kiểm tra quyền hiệu lực

Dùng _security/user/_privileges và _security/user/_has_privileges, sau đó thực hiện search/write thực tế.

**Kết quả mong đợi:** phân biệt kiểm tra privilege với kiểm tra kết quả DLS/FLS.

### Bài 9 — API key

Tạo API key cho dashboard với role descriptor chỉ đọc. Dùng key để gọi search rồi thu hồi key trong lab.

**Kết quả mong đợi:** credential ứng dụng có quyền giới hạn và có thể thu hồi.

## 22. Câu hỏi tự kiểm tra

1. RBAC là gì?
2. Least privilege giúp giảm rủi ro nào?
3. Cluster privilege và index privilege khác nhau thế nào?
4. monitor khác manage_security ra sao?
5. read và write được dùng cho loại thao tác nào?
6. Vì sao nên tách deploy credential và runtime credential?
7. Quyền của nhiều role được kết hợp như thế nào?
8. DLS giới hạn loại truy cập nào?
9. Query DLS được khai báo ở đâu trong role descriptor?
10. Vì sao tenant_id phải được gắn bởi thành phần tin cậy?
11. FLS grant và except khác nhau thế nào?
12. DLS và FLS có thể khai báo cùng nhau không?
13. DLS của nhiều role trên cùng index được kết hợp ra sao?
14. Một role read rộng có thể ảnh hưởng DLS/FLS thế nào?
15. Vì sao DLS không thay thế write authorization?
16. Vì sao FLS không phải write validation?
17. _has_privileges kiểm tra điều gì?
18. Vì sao cần negative tests?
19. API key role descriptor bị giới hạn bởi quyền của ai?
20. Vì sao không nên hardcode credential trong ứng dụng?

## 23. Ghi nhớ

Elasticsearch RBAC cấp quyền qua role. Cluster privileges điều khiển API cấp cluster; index privileges điều khiển thao tác trên index, alias hoặc data stream. Quyền từ nhiều role được cộng gộp, vì vậy một role rộng có thể làm mất tác dụng của role hạn chế.

DLS giới hạn document được đọc bằng Query DSL; FLS giới hạn field được trả về. Chúng không thay thế write authorization, validation hoặc ranh giới bảo mật ở tầng ứng dụng. Hãy thiết kế role theo persona, dùng index pattern hẹp, kiểm tra DLS/FLS khi nhiều role chồng lấn, xác minh quyền hiệu lực và luôn chạy cả positive lẫn negative tests. Bảo vệ credential bằng TLS và secret management, tách tài khoản ứng dụng khỏi tài khoản quản trị.
