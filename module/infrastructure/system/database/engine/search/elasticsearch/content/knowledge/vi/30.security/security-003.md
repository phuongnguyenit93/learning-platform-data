# Role, privilege và nguyên tắc cấp quyền tối thiểu

**Chương:** Bảo mật  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Thiết kế authorization trong Elasticsearch bằng role và privilege; phân biệt cluster, index, application và run-as permissions; tạo custom role, user và role mapping; giới hạn dữ liệu bằng document-level security (DLS) và field-level security (FLS); cấp API key theo đúng workload; kiểm tra effective privileges; tích hợp xác thực và phân quyền trong Java/Spring Data Elasticsearch.

## 1. Vì sao phải thiết kế quyền truy cập?

Một cluster Elasticsearch thường phục vụ nhiều nhóm workload:
- API tìm kiếm sản phẩm chỉ cần đọc index catalog.
- Consumer đồng bộ dữ liệu chỉ cần ghi vào một nhóm index.
- Dashboard cần đọc dữ liệu và xem mapping để hiển thị field.
- Nhóm vận hành cần xem health, shard và thống kê cluster.
- Nhóm quản trị bảo mật cần tạo user, role, role mapping và API key.
- Một ứng dụng multi-tenant cần giới hạn document theo tenant và ẩn các field nội bộ.

Nếu mọi workload dùng chung một tài khoản có quyền superuser, một lỗi trong ứng dụng có thể xóa index, thay đổi mapping, đọc dữ liệu ngoài phạm vi hoặc tạo thêm credential. Việc chia sẻ credential cũng khiến khó xác định service nào đã thực hiện thao tác.

Elasticsearch Security sử dụng **role-based access control (RBAC)**. User hoặc API key được gắn với một hay nhiều role; mỗi role chứa các privilege xác định hành động nào được phép trên tài nguyên nào.

**Nguyên tắc cấp quyền tối thiểu (least privilege)** yêu cầu mỗi principal chỉ nhận đúng quyền cần thiết để hoàn thành nhiệm vụ của nó, trong phạm vi tài nguyên và thời gian phù hợp.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt authentication và authorization.
- Giải thích quan hệ giữa user, role, privilege và resource.
- Phân biệt cluster, index, application và run-as privileges.
- Thiết kế custom role theo workload.
- Tạo native user và role mapping cho nhóm xác thực bên ngoài.
- Dùng index pattern, alias và data stream trong role definition.
- Giới hạn document bằng DLS và field bằng FLS khi license hỗ trợ.
- Hiểu cách nhiều role kết hợp quyền và các rủi ro cấp quyền chồng lấn.
- Cấp API key có phạm vi quyền nhỏ hơn quyền của user tạo key.
- Kiểm tra quyền thực tế bằng Security API.
- Tách quyền ứng dụng, vận hành và quản trị bảo mật.
- Tích hợp credential an toàn trong Java/Spring Data Elasticsearch.
- Kiểm thử cả thao tác được phép lẫn thao tác phải bị từ chối.

## 2. Authentication và authorization

Hai khái niệm này giải quyết hai câu hỏi khác nhau:

- **Authentication:** ai đang gửi request?
- **Authorization:** principal đã xác thực được phép làm gì?

~~~mermaid
flowchart TD
    A["HTTP request + credential"] --> B["Authentication realm / API key"]
    B --> C["Principal được xác định"]
    C --> D["Resolve roles"]
    D --> E["Collect cluster/index/application privileges"]
    E --> F{"Request có đủ quyền?"}
    F -->|Có| G["Thực thi operation"]
    F -->|Không| H["403 Forbidden"]
~~~

Elasticsearch có thể xác thực bằng native realm, file realm, LDAP/Active Directory, SAML, OpenID Connect, Kerberos, PKI, API key hoặc service account tùy deployment và cấu hình.

Sau khi xác thực, Elasticsearch lấy role từ user, role mapping hoặc API key role descriptors, rồi kiểm tra privilege tương ứng với request.

### 2.1. Authentication thành công không đồng nghĩa request được phép

Một user hợp lệ có thể đăng nhập thành công nhưng vẫn không được đọc index khác. Ví dụ:
- catalog_reader xác thực thành công.
- User gọi search trên products-* và được phép.
- User gọi DELETE /orders-* và nhận 403 nếu role không cấp quyền xóa.
- User gọi PUT /_security/user/new-user và nhận 403 nếu không có quyền quản trị security.

Không dùng việc API trả 401 hay 403 như cùng một loại lỗi:
- 401 thường biểu thị thiếu hoặc không hợp lệ credential.
- 403 biểu thị đã xác định được principal nhưng quyền không đủ, hoặc request bị từ chối bởi chính sách bảo mật.

### 2.2. Principal, user và API key

Principal là danh tính mà Elasticsearch dùng để đánh giá quyền. Nó có thể là:
- Native user.
- User từ LDAP/SAML/OIDC hoặc realm khác.
- API key.
- Service account.
- Principal đang được giả lập qua run-as.

Không chia sẻ cùng một user cho nhiều service độc lập. Khi mỗi service có principal riêng, có thể thu hồi hoặc giới hạn credential mà không ảnh hưởng workload khác.

## 3. Role và privilege

**Role** là tập hợp các privilege. **Privilege** mô tả hành động được phép trên một loại tài nguyên.

Một role có thể chứa các nhóm quyền:

| Nhóm | Tài nguyên | Ví dụ |
|---|---|---|
| cluster | Cluster-level APIs | monitor, manage, manage_security |
| indices | Index, alias, data stream | read, write, create_index, delete_index |
| applications | Ứng dụng có application privilege | catalog_app:catalog_read |
| run_as | User khác mà principal được phép giả lập | service-* |

Role không tự đại diện cho một user. Một role có thể được gán cho nhiều user; một user có thể nhận nhiều role.

### 3.1. Cluster privileges

Cluster privileges áp dụng cho thao tác cấp cluster, không giới hạn vào một index cụ thể.

Một số quyền thường gặp:

| Privilege | Mục đích điển hình | Ai nên có |
|---|---|---|
| monitor | Đọc thông tin trạng thái và thống kê cluster | Monitoring/operations |
| manage | Quản lý nhiều cấu hình và tài nguyên cluster | Cluster administrator |
| manage_security | Quản lý user, role, role mapping, API key và security settings | Security administrator |
| manage_index_templates | Quản lý index templates | Infrastructure provisioning |
| manage_ilm | Quản lý ILM policies và lifecycle operations | Data platform operator |
| manage_api_key | Quản lý API keys theo phạm vi được phép | Credential administrator |
| manage_own_api_key | Quản lý API key thuộc principal hiện tại | Service/user tự quản lý key của mình |
| all | Toàn bộ cluster privileges | Chỉ quản trị đặc biệt |

Tên privilege cụ thể và phạm vi có thể thay đổi theo phiên bản Elasticsearch. Kiểm tra Security privileges reference của phiên bản cluster trước khi cấp quyền.

Một search service thường không cần cluster privilege. Nếu cần đọc cluster health hoặc node stats, chỉ cân nhắc monitor; không cấp manage chỉ để ứng dụng xem health.

### 3.2. Index privileges

Index privileges áp dụng cho index pattern, alias hoặc data stream được khai báo trong names.

| Privilege | Ý nghĩa thực tế | Ghi chú |
|---|---|---|
| read | Search và đọc document | Quyền phổ biến cho search API |
| view_index_metadata | Đọc mapping, settings và metadata liên quan | Có thể cần cho công cụ khám phá schema |
| write | Ghi, cập nhật và xóa document | Không đồng nghĩa được quản lý index |
| create_doc | Tạo document mới theo create semantics | Hữu ích với append-only workload |
| create | Dùng Index API để ghi document; API có thể ghi đè document cùng ID | Không tương đương create-only |
| index | Index và cập nhật document | Phân biệt với quản lý index |
| auto_configure | Cho phép tự tạo index/data stream và cập nhật mapping động trong giới hạn được hỗ trợ | Chỉ cấp khi producer cần auto-create/auto-mapping |
| create_index | Tạo index | Chỉ cấp nếu ứng dụng thực sự phải tự tạo |
| delete_index | Xóa index | Quyền nguy hiểm, không cấp cho business service |
| manage | Quản lý index và nhiều thao tác vận hành | Không dùng thay cho read/write |
| all | Tất cả index privileges | Tránh dùng cho ứng dụng |

Privilege như read hoặc write là nhóm quyền tiện dụng. Khi cần giới hạn chặt hơn, chọn privilege chuyên biệt theo API thực tế. Đừng suy ra quyền index management từ việc ứng dụng có thể index document.

### 3.3. Application privileges

Application privilege dành cho ứng dụng khai báo namespace và action riêng. Nó thường được dùng để bảo vệ tài nguyên trong ứng dụng tích hợp với Elasticsearch, ví dụ quyền đọc hoặc quản lý tài nguyên trong một ứng dụng nội bộ.

Application privilege không thay thế index privilege. Một request search trên index vẫn cần index-level read permission.

### 3.4. Run-as privileges

run_as cho phép principal giả lập một user khác. Đây là cơ chế nhạy cảm vì request sau đó được đánh giá theo identity được giả lập.

Chỉ cấp run_as khi có một gateway hoặc service thực sự cần hành động thay mặt user. Không cấp run_as cho search service thông thường. Ghi log identity gốc và identity được giả lập để audit rõ ràng.

## 4. Built-in roles và custom roles

Elasticsearch có các built-in roles cho những mục đích phổ biến. Ví dụ:
- superuser: quyền quản trị rất rộng.
- kibana_system: credential nội bộ để Kibana giao tiếp với Elasticsearch.
- monitoring_user: đọc thông tin phục vụ monitoring.
- ingest_admin: quản lý index templates và ingest pipelines; không tự cấp quyền tạo index.
- snapshot_user: tạo snapshot và xem metadata; không cấp quyền restore snapshot hoặc quản lý repository.

Built-in roles giúp triển khai nhanh cho use case đã được xác định. Không dùng một role chỉ vì tên có vẻ gần với nhu cầu; kiểm tra privilege thực tế trước khi gán.

Built-in roles có privilege cố định và không thể chỉnh sửa. Nếu quyền có sẵn rộng hoặc hẹp hơn nhu cầu, tạo custom role thay vì tìm cách sửa built-in role.

### 4.1. Không dùng superuser cho ứng dụng

superuser có thể thực hiện hầu hết thao tác quản trị. Nếu một API key hoặc password của service bị lộ, tác động có thể bao gồm:
- Đọc dữ liệu ngoài phạm vi.
- Xóa hoặc đóng index.
- Thay đổi mapping và template.
- Thay đổi lifecycle policy.
- Tạo user/role hoặc credential khác.
- Can thiệp cấu hình cluster.

Tạo custom role theo đúng index và operation cần thiết. Dùng tài khoản quản trị riêng cho tác vụ provisioning và vận hành.

### 4.2. Custom role dễ audit hơn

Tên role nên thể hiện workload và phạm vi:
- products_search_reader
- products_ingest_writer
- orders_report_reader
- platform_monitor
- security_role_admin

Tránh tên mơ hồ như developer, app_user hoặc admin nếu không có quy ước rõ. Role name không tự tạo quyền; quyền thực tế nằm trong descriptor.

## 5. Thiết kế role theo workload

Bắt đầu từ API mà workload thực sự gọi, sau đó ánh xạ từng API sang privilege.

### 5.1. Search API chỉ đọc catalog

Yêu cầu:
- Search products-*.
- Đọc document.
- Có thể đọc mapping nếu ứng dụng cần khám phá field.
- Không tạo/xóa index.
- Không ghi document.
- Không quản lý user hoặc API key.

Role có thể chỉ cần index privileges:

~~~http
PUT /_security/role/products_search_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "products-*"
      ],
      "privileges": [
        "read"
      ]
    }
  ],
  "applications": [],
  "run_as": []
}
~~~

Nếu ứng dụng cần xem mapping/settings, bổ sung view_index_metadata sau khi kiểm tra endpoint thực tế:

~~~http
PUT /_security/role/products_search_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "products-*"
      ],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ],
  "applications": [],
  "run_as": []
}
~~~

Không cấp view_index_metadata mặc định nếu service không cần. Một số UI hoặc client có thể gọi mapping/field capabilities API khi khởi động; hãy xác minh thay vì cấp manage.

### 5.2. Ingest service chỉ ghi vào index đã provision

Yêu cầu:
- Ghi document vào products-v1-*.
- Không tạo index.
- Không xóa index.
- Không thay đổi template hoặc ILM policy.

~~~http
PUT /_security/role/products_ingest_writer
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "products-v1-*"
      ],
      "privileges": [
        "create_doc"
      ]
    }
  ],
  "applications": [],
  "run_as": []
}
~~~

Role này dành cho producer append-only: chỉ tạo document mới, không ghi đè document đã tồn tại. Request phải dùng create semantics:

~~~http
PUT /products-v1-000001/_doc/SKU-1001?op_type=create
{
  "product_id": "SKU-1001",
  "name": "Wireless Keyboard",
  "price": 1299.5
}
~~~

Infrastructure pipeline tạo index/template trước. Ứng dụng chỉ ghi vào index đã được provision và không cần create_index hoặc manage. Nếu nghiệp vụ phải thay thế/cập nhật document hiện có, cần chọn index hoặc write privilege theo đúng API; write còn cho phép thao tác dynamic mapping update nên phải kiểm soát schema và kiểm thử quyền. Không cấp write chỉ để xử lý lỗi auto-mapping nếu có thể provision mapping hoặc cấp auto_configure theo phạm vi hẹp.

### 5.3. Reporting service đọc orders

~~~http
PUT /_security/role/orders_report_reader
{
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
~~~

Reporting service không cần quyền đọc products hoặc customer-private-* nếu báo cáo không sử dụng các index đó.

### 5.4. Monitoring service

~~~http
PUT /_security/role/platform_monitor
{
  "cluster": [
    "monitor"
  ],
  "indices": [],
  "applications": [],
  "run_as": []
}
~~~

Monitoring role không nên được cấp manage. Nếu dashboard cần đọc document trong index metrics-* thì thêm index read vào đúng pattern; không mở rộng thành read trên mọi index.

### 5.5. Security administrator

Một security administrator có thể cần manage_security để quản lý identity và role. Đây là quyền quản trị, không phải quyền của business service.

Tách credential này khỏi ứng dụng runtime. Chỉ dùng trong automation hoặc quy trình quản trị có kiểm soát, và audit mọi thay đổi role/user/API key.

## 6. Index pattern, alias và data stream

Trường names trong index permission xác định phạm vi tài nguyên. Pattern càng rộng thì quyền càng lớn.

~~~json
{
  "names": [
    "products-v1-*",
    "products-v2-*"
  ],
  "privileges": [
    "read"
  ]
}
~~~

Có thể dùng alias ổn định như products-read hoặc data stream như logs-app-prod nếu workload chỉ truy cập các tên đó.

### 6.1. Hạn chế wildcard quá rộng

Pattern:
- products-v1-* giới hạn theo một nhóm index.
- orders-* giới hạn theo domain orders.
- * có thể mở quyền tới gần như mọi index phù hợp.

Không dùng * chỉ để tránh lỗi 403. Hãy xác định index/alias/data stream mà ứng dụng cần truy cập.

### 6.2. Alias không phải ranh giới bảo mật độc lập nếu pattern mở rộng

Nếu role cho phép products-* thì user có thể truy cập nhiều index phù hợp pattern, kể cả index mới được tạo sau này. Khi tạo index mới, hãy xem lại liệu wildcard hiện tại có vô tình bao phủ dữ liệu nhạy cảm hay không.

Alias có thể là tên truy cập ổn định cho ứng dụng. Tuy nhiên, nếu role cũng cấp quyền trên backing index pattern rộng, alias không tự thu hẹp quyền đó.

### 6.3. Data stream

Data stream có backing indices được tạo theo thời gian. Role nên cấp quyền cho tên data stream hoặc pattern cần thiết theo tài liệu của phiên bản đang dùng. Tránh hardcode backing index nội bộ dạng .ds-... trong ứng dụng.

Nếu cần quyền đọc/ghi data stream, test bằng đúng tên data stream trong request. Kiểm tra quyền tạo backing index và rollover thuộc về infrastructure/ILM, không tự động cấp manage cho producer.

### 6.4. Restricted indices

Một số index nội bộ được đánh dấu restricted. Role descriptor có tùy chọn allow_restricted_indices để kiểm soát việc cấp quyền lên nhóm này.

Không bật allow_restricted_indices cho wildcard rộng. Chỉ cấp quyền tới restricted index khi có use case vận hành được xác định rõ, và chọn tên index cụ thể nhất có thể.

## 7. Tạo native user và gán role

Native realm lưu user trong Elasticsearch security index. Đây là lựa chọn thuận tiện cho lab hoặc hệ thống cần user nội bộ.

### 7.1. Tạo user cho search service

~~~http
PUT /_security/user/catalog_search_svc
{
  "password": "<SET_FROM_SECRET_MANAGER>",
  "roles": [
    "products_search_reader"
  ],
  "full_name": "Catalog Search Service",
  "enabled": true,
  "metadata": {
    "owner": "catalog-platform",
    "environment": "production"
  }
}
~~~

Password placeholder phải được thay bằng secret được tạo và phân phối qua secret manager. Không commit password vào source code, YAML cấu hình, image container hoặc log.

### 7.2. Đọc thông tin user

~~~http
GET /_security/user/catalog_search_svc
~~~

API trả thông tin user và role được gán. Không dùng response này để suy luận đầy đủ effective privileges nếu user nhận thêm role qua role mapping hoặc credential khác.

### 7.3. Disable hoặc xóa user

Disable user:

~~~http
PUT /_security/user/catalog_search_svc/_disable
~~~

Enable lại khi cần:

~~~http
PUT /_security/user/catalog_search_svc/_enable
~~~

Xóa user:

~~~http
DELETE /_security/user/catalog_search_svc
~~~

Disable là lựa chọn phù hợp khi cần tạm dừng credential nhưng muốn giữ record để điều tra. Xóa user là thay đổi quản trị; xác minh không còn workload phụ thuộc trước khi thực hiện.

### 7.4. Không gán role quản trị vào user runtime

Một service user không nên đồng thời có products_search_reader, manage_security và superuser. Gán nhiều role khiến quyền hiệu lực rộng hơn và làm khó audit.

Tách identity theo mục đích:
- catalog-search runtime.
- catalog-ingest runtime.
- deployment provisioning.
- security administration.

## 8. Role mapping cho LDAP, SAML và realm bên ngoài

Với hệ thống doanh nghiệp, user thường được xác thực từ LDAP, Active Directory, SAML hoặc OIDC. Role mapping ánh xạ thuộc tính principal/group từ realm thành role Elasticsearch.

Role mapping không xác thực user. Nó chỉ quyết định role nào được gán sau khi realm đã xác thực principal.

### 8.1. Mapping theo group

Ví dụ nhóm catalog-readers được gán role products_search_reader:

~~~http
PUT /_security/role_mapping/catalog_readers
{
  "enabled": true,
  "roles": [
    "products_search_reader"
  ],
  "rules": {
    "field": {
      "groups": "catalog-readers"
    }
  },
  "metadata": {
    "owner": "catalog-platform"
  }
}
~~~

Tên group phải khớp dữ liệu groups mà realm cung cấp. Với LDAP, SAML hoặc OIDC, kiểm tra principal metadata thực tế trước khi viết rule.

### 8.2. Mapping theo nhiều điều kiện

Có thể kết hợp rule:
- username.
- groups.
- distinguished name (dn).
- realm name/type.
- metadata.
- authentication type.

Ví dụ user thuộc group catalog-operators:

~~~json
{
  "any": [
    {
      "field": {
        "groups": "catalog-operators"
      }
    },
    {
      "field": {
        "username": "catalog-breakglass"
      }
    }
  ]
}
~~~

Rule DSL có thể dùng all, any và except để mô tả điều kiện phức tạp. Giữ rule đơn giản, dễ audit; tránh wildcard username rộng hoặc mapping toàn bộ group vào quyền quản trị.

### 8.3. Đọc và xóa role mapping

~~~http
GET /_security/role_mapping/catalog_readers
~~~

~~~http
DELETE /_security/role_mapping/catalog_readers
~~~

Khi user không nhận role như mong muốn:
1. Kiểm tra realm đã xác thực đúng user chưa.
2. Kiểm tra groups/metadata mà realm cung cấp.
3. Kiểm tra role mapping rule có khớp không.
4. Kiểm tra role descriptor.
5. Kiểm tra các role khác có đang mở rộng quyền không.

### 8.4. Native user roles và role mapping cùng tồn tại

Một user có thể nhận role trực tiếp từ native user record và role mapping. Effective permissions là kết quả kết hợp các role được gán. Không giả định role mapping sẽ ghi đè hoặc thu hẹp role đã gán trực tiếp.

## 9. Document-level security (DLS)

DLS giới hạn document mà user có thể đọc trong một index. Nó hữu ích khi nhiều nhóm hoặc tenant dùng chung index nhưng chỉ được đọc document thuộc phạm vi của mình.

DLS/FLS được thiết kế cho principal chỉ đọc. Không dùng role có DLS/FLS để thực hiện write operations trên cùng index; tách writer identity và read identity nếu workload vừa ghi vừa đọc.

Ví dụ index orders-* có field tenant_id. Tenant A chỉ được xem order có tenant_id = tenant-a.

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
      "query": {
        "term": {
          "tenant_id": "tenant-a"
        }
      }
    }
  ]
}
~~~

Khi user có role này, truy vấn search, aggregation và các thao tác đọc được bảo vệ bởi DLS chỉ thấy document khớp query bảo mật. Query do ứng dụng gửi thêm sẽ được kết hợp với filter DLS; ứng dụng không thể bỏ filter bằng cách bỏ tenant condition khỏi request.

### 9.1. DLS không thay thế tenant authorization ở API

Backend vẫn cần xác thực tenant context và kiểm tra quyền người dùng. DLS là lớp bảo vệ ở Elasticsearch. Không lấy tenant_id tùy ý từ request body rồi tạo role động cho mỗi request.

### 9.2. DLS cần field ổn định và mapping đúng

Field dùng trong DLS nên:
- Có mặt trên mọi document cần bảo vệ.
- Có mapping phù hợp, thường keyword.
- Được gán từ nguồn đáng tin cậy.
- Không cho client sửa thành tenant khác.
- Có test cho document thiếu tenant_id.

Nếu document không có field tenant hoặc field bị mapping sai, kết quả có thể không đúng kỳ vọng. Cần xác minh schema và ingestion pipeline.

### 9.3. DLS khi user có nhiều role

Đây là điểm bảo mật rất quan trọng. Quyền của nhiều role được kết hợp theo hướng cộng dồn, không phải role sau ghi đè role trước.

Đối với DLS, các query restriction từ nhiều role có thể được kết hợp theo OR. Nếu một role cấp read trên cùng index mà không có DLS query, role đó có thể mở quyền đọc toàn bộ document trong index, làm mất hiệu quả giới hạn của role tenant.

Ví dụ:
- Role A chỉ đọc tenant-a.
- Role B chỉ đọc tenant-b.
- User có cả hai role có thể đọc document tenant-a hoặc tenant-b.
- Nếu user có thêm role read không có DLS restriction trên orders-*, quyền đọc có thể trở thành không giới hạn theo document.

Không gán một role unrestricted read lên cùng index cho user cần tenant isolation. Thiết kế và test effective permissions của toàn bộ role set.

## 10. Field-level security (FLS)

FLS giới hạn field mà user được đọc. Ví dụ nhân viên hỗ trợ có thể đọc order_id, status và created_at nhưng không được xem card_token hoặc internal_note.

FLS cũng là cơ chế bảo vệ read path. Không dựa vào FLS để kiểm soát field được ghi; validate payload và phân quyền write riêng.

~~~http
PUT /_security/role/orders_support_reader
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
      "field_security": {
        "grant": [
          "order_id",
          "tenant_id",
          "status",
          "created_at",
          "total"
        ]
      }
    }
  ]
}
~~~

Có thể dùng except để loại field khỏi tập được grant:

~~~json
{
  "field_security": {
    "grant": [
      "*"
    ],
    "except": [
      "payment.card_token",
      "internal.*",
      "customer.personal_id"
    ]
  }
}
~~~

Dùng allowlist grant thường an toàn hơn denylist except vì field mới được thêm vào mapping không tự động trở thành field được đọc.

### 10.1. FLS và nhiều role

FLS permissions từ nhiều role được kết hợp theo hướng cộng dồn. Nếu một role chỉ grant một số field nhưng role khác grant rộng hơn hoặc tất cả field, user có thể nhận tập field rộng hơn mong muốn.

Không dùng FLS như cơ chế “deny override” giữa các role. Hãy thiết kế role set để không có role khác mở lại field nhạy cảm.

### 10.2. FLS không phải mã hóa field

FLS kiểm soát field được trả về qua các thao tác được bảo vệ. Nó không mã hóa dữ liệu trong _source hoặc thay thế encryption at rest. Quản trị viên có quyền rộng hoặc hệ thống backup vẫn có thể truy cập dữ liệu tùy quyền riêng.

Nếu dữ liệu nhạy cảm cần bảo vệ mạnh, cân nhắc:
- Không index field nếu không cần search.
- Tokenization hoặc encryption ở application layer.
- Tách index theo sensitivity boundary.
- Giới hạn snapshot, export và quyền quản trị.
- Audit truy cập dữ liệu.

### 10.3. License và tính năng DLS/FLS

DLS/FLS phụ thuộc license/subscription và phiên bản triển khai. Trước khi dùng production, kiểm tra license hiện tại và ma trận tính năng Elastic tương ứng. Nếu license không hỗ trợ, dùng index separation, application authorization và data minimization để đạt ranh giới tương đương.

## 11. Application privileges

Một ứng dụng tích hợp có thể khai báo privilege riêng trong application namespace.

### 11.1. Tạo application privilege

~~~http
PUT /_security/privilege/catalog_app/catalog_read
{
  "actions": [
    "data/read/*"
  ],
  "metadata": {
    "description": "Read catalog resources"
  }
}
~~~

Action string là contract do application định nghĩa; Elasticsearch không tự hiểu nghiệp vụ bên trong application. Ứng dụng phải kiểm tra action phù hợp khi truy cập resource.

### 11.2. Gắn application privilege vào role

~~~http
PUT /_security/role/catalog_app_reader
{
  "cluster": [],
  "indices": [],
  "applications": [
    {
      "application": "catalog_app",
      "privileges": [
        "catalog_read"
      ],
      "resources": [
        "catalog/*"
      ]
    }
  ],
  "run_as": []
}
~~~

Một user cần cả application privilege và index privilege nếu ứng dụng sau đó gọi Elasticsearch index APIs. Application privilege không tự cấp quyền read index.

### 11.3. Khi nào không cần application privilege?

Nếu chỉ dùng Elasticsearch để search index, index privileges thường là đủ. Không tạo application namespace chỉ để thay thế read/write. Dùng application privileges khi có ứng dụng thực sự kiểm tra các action/resource theo mô hình này.

## 12. API key và quyền giới hạn theo workload

API key phù hợp cho service-to-service authentication. Có thể tạo key có role descriptors hẹp hơn quyền của user tạo key.

### 12.1. Tạo API key chỉ đọc catalog

~~~http
POST /_security/api_key
{
  "name": "catalog-search-runtime",
  "expiration": "30d",
  "role_descriptors": {
    "catalog_search_key": {
      "cluster": [],
      "indices": [
        {
          "names": [
            "products-v1-*"
          ],
          "privileges": [
            "read"
          ]
        }
      ]
    }
  },
  "metadata": {
    "owner": "catalog-platform",
    "environment": "production"
  }
}
~~~

Response trả id, name và encoded. encoded là credential để client sử dụng. Chỉ lưu encoded trong secret manager; không ghi vào log hoặc source control.

Nếu bỏ qua role_descriptors hoặc gửi object rỗng, API key kế thừa snapshot quyền của user tạo key. Để cấp quyền tối thiểu, luôn khai báo role_descriptors tường minh cho workload và tạo key bằng một principal có quyền gốc cũng đã được giới hạn.

### 12.2. API key không thể tự nâng quyền vượt creator

Effective privileges của API key bị giới hạn bởi quyền của user tạo key và role descriptors được khai báo khi tạo. Role descriptor của key không thể cấp quyền vượt quá quyền mà creator có tại thời điểm tạo key.

Vì vậy:
- Tạo key bằng user có quyền hẹp.
- Khai báo role descriptors đúng workload.
- Không dùng superuser để tạo key cho mọi service.
- Không coi role descriptor là cách cấp thêm quyền cho creator.
- Kiểm tra effective privileges của key trong môi trường thật.

API key là credential riêng, có vòng đời và trạng thái riêng. Khi role của user thay đổi, không giả định mọi API key cũ tự động thay đổi theo cách bạn mong muốn; quản lý và rotate key rõ ràng sau các thay đổi quyền quan trọng.

Tạo API key cho principal hiện tại thường cần manage_own_api_key; quản trị viên cần quản lý key của principal khác có thể cần manage_api_key. Chỉ cấp quyền quản lý key rộng hơn khi có quy trình credential administration rõ ràng.

### 12.3. Dùng API key trong request

~~~http
GET /products-v1-000001/_search
Authorization: ApiKey <BASE64_ENCODED_API_KEY>
~~~

Client gửi giá trị encoded được trả từ API tạo key. Không tự encode lại id và api_key nếu đã có encoded field.

### 12.4. API key có thời hạn

Đặt expiration theo nhu cầu:
- Credential cho job ngắn hạn có thời hạn ngắn.
- Credential cho service runtime có thời hạn phù hợp rotation policy.
- Không tạo key vô thời hạn nếu tổ chức có thể dùng expiration.
- Có lịch rotate trước khi key hết hạn.

### 12.5. Liệt kê và thu hồi API key

Tìm key theo tên:

~~~http
GET /_security/api_key?name=catalog-search-runtime
~~~

Thu hồi theo ID:

~~~http
DELETE /_security/api_key
{
  "ids": [
    "<API_KEY_ID>"
  ]
}
~~~

Thu hồi theo tên hoặc owner cũng có thể được hỗ trợ bởi API tương ứng. Dùng ID cụ thể để tránh thu hồi nhầm key khác cùng hệ thống.

Sau khi thu hồi, xác minh credential không còn được sử dụng và service đã chuyển sang key mới.

## 13. Kiểm tra effective privileges

Đừng chỉ đọc role JSON rồi kết luận user có quyền như mong đợi. Một principal có thể nhận nhiều role, role mapping và API key descriptor.

### 13.1. Xác định principal hiện tại

~~~http
GET /_security/_authenticate
~~~

API trả thông tin principal, realm và roles của credential hiện tại. Dùng để xác minh ứng dụng đang kết nối bằng identity nào.

### 13.2. Xem effective privileges của user hiện tại

~~~http
GET /_security/user/_privileges
~~~

Kết quả giúp xem cluster, index và application privileges hiệu lực cho principal hiện tại.

### 13.3. Kiểm tra một tập quyền cụ thể

~~~http
POST /_security/user/_has_privileges
{
  "cluster": [
    "monitor"
  ],
  "index": [
    {
      "names": [
        "products-v1-*"
      ],
      "privileges": [
        "read",
        "write",
        "delete_index"
      ]
    }
  ],
  "application": [
    {
      "application": "catalog_app",
      "privileges": [
        "catalog_read"
      ],
      "resources": [
        "catalog/*"
      ]
    }
  ]
}
~~~

API trả boolean theo từng privilege được hỏi. Đây là cách kiểm tra role có đáp ứng workload hay không mà không cần thử thao tác phá hủy.

### 13.4. Kiểm thử positive và negative

Với products_search_reader:

| Thao tác | Kỳ vọng |
|---|---|
| Search products-v1-* | Được phép |
| Get document products-v1-* | Được phép |
| Search orders-* | Bị từ chối |
| Index document products-v1-* | Bị từ chối |
| Delete index products-v1-* | Bị từ chối |
| Tạo user | Bị từ chối |
| Cập nhật ILM policy | Bị từ chối |

Kiểm tra cả thao tác được phép và bị cấm. Chỉ test search thành công chưa đủ chứng minh role đã tuân theo least privilege.

## 14. Kết hợp nhiều role: quyền được cộng dồn

Một user có thể được gán nhiều role trực tiếp hoặc thông qua mapping. Elasticsearch đánh giá tập quyền tổng hợp; không có khái niệm role “deny” để thu hồi quyền được một role khác cấp.

Ví dụ:
- products_search_reader cấp read trên products-*.
- products_ingest_writer cấp write trên products-v1-*.
- User nhận cả hai role sẽ có quyền đọc và ghi products-v1-*.

Nếu role A cho phép read mọi orders-* và role B cố giới hạn DLS theo tenant, role A có thể mở rộng quyền đọc document ngoài tenant. Tương tự, FLS của một role rộng có thể mở lại field mà role khác cố giới hạn.

### 14.1. Thiết kế role không chồng lấn ngoài ý muốn

- Không gán role admin vào user runtime.
- Không kết hợp role unrestricted read với role tenant-scoped trên cùng index.
- Không gán role FLS hẹp cùng role read toàn field.
- Dùng role theo workload và domain.
- Kiểm tra role mapping của group lồng nhau.
- Kiểm tra cả quyền trực tiếp và quyền nhận từ realm.

### 14.2. Tách user theo môi trường

Không dùng cùng principal cho dev, staging và production. Mỗi môi trường nên có:
- Credential riêng.
- Index pattern riêng.
- Secret store riêng.
- Rotation policy riêng.
- Audit trail riêng.

Điều này ngăn credential dev bị dùng để truy cập dữ liệu production.

## 15. Quản trị và vận hành role an toàn

### 15.1. Version hóa role definition

Role là cấu hình có ảnh hưởng trực tiếp đến bảo mật. Nên quản lý role definition trong infrastructure-as-code hoặc deployment automation:
- Lưu role JSON trong repository được bảo vệ.
- Review thay đổi privilege.
- So sánh role hiện tại với role mong muốn.
- Apply theo môi trường.
- Kiểm thử quyền sau khi cập nhật.
- Có quy trình rollback.

Không sửa role thủ công trên production rồi quên cập nhật nguồn cấu hình.

### 15.2. Thay đổi role có thể mở quyền ngay lập tức

Khi cập nhật role, user được gán role đó có thể nhận quyền mới. Vì vậy:
- Thay đổi wildcard cần review kỹ.
- Không thêm all/manage để sửa nhanh lỗi 403.
- Xem xét tác động lên mọi principal được gán role.
- Test role với user đại diện trước khi rollout.
- Theo dõi audit/security logs sau thay đổi.

### 15.3. Thu hồi quyền và credential

Khi nhân sự rời nhóm hoặc service bị decommission:
1. Disable hoặc xóa user không còn dùng.
2. Thu hồi API key liên quan.
3. Xóa role mapping không còn cần.
4. Xác nhận workload không còn kết nối bằng credential cũ.
5. Kiểm tra role khác không cấp lại quyền tương tự.

Chỉ xóa một role mapping không đủ nếu user còn nhận role trực tiếp hoặc qua group khác.

### 15.4. Audit và observability

Theo dõi:
- Thay đổi user/role/role mapping.
- Tạo, rotate và invalidate API key.
- Request 401/403 tăng bất thường.
- Principal truy cập index ngoài workload dự kiến.
- Thao tác destructive như delete_index hoặc close index.
- Quyền quản trị security được sử dụng.

Audit logging phụ thuộc license và cấu hình deployment. Bảo đảm log được bảo vệ, có retention và không chứa password/API key plaintext.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| User xác thực được nhưng search trả 403 | Thiếu index read privilege hoặc pattern không khớp | Kiểm tra authenticate, role và has_privileges |
| Search được nhưng không xem mapping | Thiếu view_index_metadata | Chỉ bổ sung nếu ứng dụng thực sự cần |
| Writer không tạo được index | Role chỉ có write document, thiếu create_index | Provision index trước hoặc cấp quyền tạo index có giới hạn |
| Service xóa được index ngoài dự kiến | Role có manage/delete_index hoặc wildcard rộng | Thu hẹp index names và privilege |
| User tenant A đọc được tenant B | Role khác cấp read unrestricted hoặc DLS query sai | Kiểm tra toàn bộ role set và DLS composition |
| Field nhạy cảm xuất hiện | Role khác mở rộng FLS hoặc field pattern quá rộng | Dùng grant allowlist và audit effective roles |
| Role mapping không gán role | Realm không cung cấp groups/metadata như rule mong đợi | Kiểm tra authenticate và principal metadata |
| API key không có quyền như dự kiến | Creator không có quyền hoặc role descriptor sai | Tạo key bằng principal phù hợp và test has_privileges |
| API key quá rộng | Role descriptor chứa wildcard hoặc quyền manage | Thu hồi và tạo key mới theo workload |
| Ứng dụng dùng nhầm superuser | Credential được chia sẻ hoặc cấu hình fallback | Tách service identity và secret |
| Ứng dụng gọi Security API bị 403 | Runtime role không có manage_security | Chuyển thao tác provisioning sang admin workflow |
| Quyền cũ vẫn tồn tại | User nhận role từ nhiều mapping | Kiểm tra mọi nguồn gán role |
| DLS không hoạt động theo tenant | Document thiếu tenant_id hoặc mapping sai | Validate ingest và kiểm tra DLS query |
| API key cũ tiếp tục hoạt động | Chưa invalidate key | Thu hồi theo ID và xác minh |
| FLS không thay thế data protection | Field vẫn tồn tại trong source/backup | Data minimization, encryption và index separation |

## 17. Tích hợp Java và Spring Data Elasticsearch

### 17.1. Dùng API key credential

Java API Client có thể xác thực bằng API key. Giá trị encoded được lấy từ response tạo API key và lưu trong secret manager.

~~~java
// PSEUDOCODE: builder cụ thể phụ thuộc Elasticsearch Java API Client version.
BasicCredentialsProvider credentialsProvider =
    new BasicCredentialsProvider();

credentialsProvider.setCredentials(
    AuthScope.ANY,
    new UsernamePasswordCredentials(
        "ApiKey",
        apiKeyEncoded
    )
);

RestClient restClient = RestClient.builder(
    new HttpHost("elasticsearch.internal", 9200, "https")
).setHttpClientConfigCallback(httpClientBuilder ->
    httpClientBuilder.setDefaultCredentialsProvider(credentialsProvider)
).build();
~~~

Đoạn code minh họa ý tưởng dùng HTTP Basic credentials với username ApiKey và encoded API key làm password. Với client version mới, có thể có cách cấu hình API key auth riêng; ưu tiên API chính thức của dependency đang dùng.

Kết nối production phải dùng HTTPS với CA/certificate được tin cậy và xác minh hostname. Không tắt certificate validation để xử lý lỗi TLS.

### 17.2. Không hardcode credential

Lấy API key từ:
- Secret manager của cloud.
- Kubernetes Secret được mã hóa và phân quyền.
- Vault hoặc hệ thống secrets nội bộ.
- Environment injection từ deployment platform.

Không:
- Commit API key vào Git.
- In credential vào log.
- Trả credential trong API response của business service.
- Dùng cùng key cho nhiều workload không liên quan.

### 17.3. Spring Data Elasticsearch

Spring Data Elasticsearch dùng Elasticsearch client bên dưới để thực hiện repository/operations. Role được cấu hình ở Elasticsearch; Spring Data không tự tạo authorization boundary.

Một cấu hình minh họa:

~~~java
// PSEUDOCODE: cách tạo client bean thay đổi theo Spring Boot/Spring Data version.
@Configuration
public class ElasticsearchClientConfiguration {

    @Bean
    public ElasticsearchClient elasticsearchClient(
            @Value("${app.elasticsearch.url}") String url,
            @Value("${APP_ELASTICSEARCH_API_KEY}") String apiKey) {

        // Tạo RestClient/transport với HTTPS và API key authentication.
        // apiKey được inject từ secret manager, không lưu trong application.yml.
        return createAuthenticatedClient(url, apiKey);
    }
}
~~~

Sau khi client xác thực bằng key, mọi repository và ElasticsearchOperations dùng client đó chịu cùng giới hạn role của key.

### 17.4. Tách provisioning khỏi business runtime

Ứng dụng runtime không nên tạo role/user/API key của chính nó. Tách hai luồng:
- Provisioning identity: tạo role, user, mapping, index template và policy.
- Runtime identity: chỉ đọc/ghi các index cần thiết.

Nếu service cần tự xoay API key, thiết kế một credential management component riêng với quyền phù hợp và audit; không cấp manage_security cho mọi business service.

### 17.5. Kiểm thử authorization trong integration test

Test với principal thật hoặc API key có role giới hạn:
- Search index được phép.
- Search index ngoài phạm vi.
- Ghi khi chỉ có read.
- Xóa index khi không có delete_index.
- Truy cập field bị FLS hạn chế.
- Đọc document ngoài tenant với DLS.
- Kiểm tra API key sau rotation/revocation.

Không chỉ dùng superuser trong mọi test vì nó che giấu lỗi phân quyền.

## 18. Lab 1 — Tạo reader và writer role

**Mục tiêu:** Tạo hai workload độc lập, xác minh reader chỉ đọc và writer chỉ thao tác trong index được chỉ định.

### Bước 1 — Tạo index lab

~~~http
PUT /products-security-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "price": {
        "type": "double"
      }
    }
  }
}
~~~

### Bước 2 — Tạo reader role

~~~http
PUT /_security/role/lab_products_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "products-security-lab"
      ],
      "privileges": [
        "read"
      ]
    }
  ]
}
~~~

### Bước 3 — Tạo writer role

~~~http
PUT /_security/role/lab_products_writer
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "products-security-lab"
      ],
      "privileges": [
        "create_doc"
      ]
    }
  ]
}
~~~

### Bước 4 — Tạo user lab

~~~http
PUT /_security/user/lab_reader
{
  "password": "<LAB_SECRET>",
  "roles": [
    "lab_products_reader"
  ],
  "enabled": true
}
~~~

Tạo lab_writer tương tự với lab_products_writer. Dùng password tạm trong môi trường lab và không tái sử dụng credential production.

### Bước 5 — Kiểm tra quyền

Với lab_reader:
- Search products-security-lab: thành công.
- Index document: bị từ chối.
- Delete index: bị từ chối.

Với lab_writer:
- Index document với op_type=create hoặc endpoint _create: thành công.
- Ghi đè document cùng ID: bị từ chối.
- Search document: bị từ chối nếu role chỉ có create_doc.
- Delete index: bị từ chối.

Nếu writer cần đọc lại document để xác minh, bổ sung read có chủ đích và kiểm thử lại.

## 19. Lab 2 — DLS/FLS cho tenant

**Yêu cầu:** Tenant A chỉ đọc order của tenant-a và không thấy internal_note.

### Bước 1 — Tạo index lab

~~~http
PUT /orders-security-lab
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "total": {
        "type": "double"
      },
      "internal_note": {
        "type": "text"
      }
    }
  }
}
~~~

### Bước 2 — Nạp dữ liệu hai tenant

~~~http
POST /orders-security-lab/_bulk?refresh=true
{"index":{"_id":"order-a-1"}}
{"order_id":"order-a-1","tenant_id":"tenant-a","status":"paid","total":100,"internal_note":"Fraud review"}
{"index":{"_id":"order-b-1"}}
{"order_id":"order-b-1","tenant_id":"tenant-b","status":"paid","total":200,"internal_note":"VIP customer"}
~~~

### Bước 3 — Tạo role DLS/FLS

~~~http
PUT /_security/role/lab_tenant_a_orders_reader
{
  "cluster": [],
  "indices": [
    {
      "names": [
        "orders-security-lab"
      ],
      "privileges": [
        "read"
      ],
      "field_security": {
        "grant": [
          "order_id",
          "tenant_id",
          "status",
          "total"
        ]
      },
      "query": {
        "term": {
          "tenant_id": "tenant-a"
        }
      }
    }
  ]
}
~~~

### Bước 4 — Tạo user và kiểm tra

Gán role vào lab_tenant_a_user. Search toàn bộ orders-security-lab bằng user này:
- Chỉ thấy order-a-1.
- Không thấy order-b-1.
- Không thấy internal_note trong _source.

Nếu license không hỗ trợ DLS/FLS, không coi lab thất bại là lỗi JSON; hãy kiểm tra feature availability và dùng index riêng theo tenant trong lab thay thế.

### Bước 5 — Thử cấp thêm role unrestricted

Tạo role thứ hai chỉ có read trên orders-security-lab và gán vào cùng user. Chạy lại query. Quan sát vì sao một role không có DLS restriction có thể mở rộng tập document đọc được.

Sau test, bỏ role unrestricted và xác minh tenant restriction hoạt động lại.

## 20. Lab 3 — API key có quyền tối thiểu

### Bước 1 — Tạo API key

~~~http
POST /_security/api_key
{
  "name": "lab-products-reader",
  "expiration": "1d",
  "role_descriptors": {
    "lab_reader": {
      "cluster": [],
      "indices": [
        {
          "names": [
            "products-security-lab"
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

Lưu encoded vào biến môi trường hoặc secret store lab. Không đưa giá trị thực vào tài liệu hoặc terminal transcript.

### Bước 2 — Dùng key

Gửi request search với Authorization: ApiKey và encoded credential. Xác minh search thành công.

### Bước 3 — Thử thao tác bị cấm

Dùng cùng key để:
- Index document.
- Delete index.
- Tạo user.

Các thao tác này phải bị từ chối nếu role descriptor chỉ cấp read và creator không làm rộng hơn.

### Bước 4 — Thu hồi key

~~~http
DELETE /_security/api_key
{
  "ids": [
    "<API_KEY_ID>"
  ]
}
~~~

Thử lại request bằng key đã thu hồi. Xác minh credential không còn được chấp nhận.

## 21. Checklist trước khi đưa vào production

- [ ] Mỗi workload có principal riêng.
- [ ] Authentication realm và identity source đã được xác định.
- [ ] Role được thiết kế theo nhiệm vụ, không theo chức danh mơ hồ.
- [ ] Cluster privileges chỉ được cấp khi cần.
- [ ] Index names giới hạn bằng pattern hẹp.
- [ ] Runtime service không có superuser/manage_security.
- [ ] Quyền create_index/delete_index tách khỏi quyền ghi document.
- [ ] Data stream/alias được kiểm tra theo đúng tên truy cập.
- [ ] Restricted indices không bị mở qua wildcard.
- [ ] Role mapping chỉ nhận group/metadata đáng tin cậy.
- [ ] Kiểm tra quyền trực tiếp và quyền từ mọi role mapping.
- [ ] DLS/FLS được kiểm tra license và effective role composition.
- [ ] DLS không bị role unrestricted khác mở rộng.
- [ ] FLS dùng allowlist khi có thể.
- [ ] API key có role descriptor tối thiểu và expiration.
- [ ] API key được lưu trong secret manager và có rotation.
- [ ] Credential cũ được invalidate khi decommission.
- [ ] Có test positive và negative cho từng role.
- [ ] Có audit/security logging phù hợp.
- [ ] Role definitions được quản lý như cấu hình có version.
- [ ] Java/Spring runtime dùng credential riêng theo môi trường.

## 22. Câu hỏi tự kiểm tra

1. Authentication và authorization khác nhau thế nào?
2. Role, privilege và principal có quan hệ ra sao?
3. Cluster privilege khác index privilege như thế nào?
4. Khi nào search service cần view_index_metadata?
5. Vì sao write không đồng nghĩa manage index?
6. Vì sao không nên cấp superuser cho business service?
7. Index pattern wildcard có thể gây rủi ro gì?
8. Alias và data stream được dùng trong names như thế nào?
9. Role mapping khác user authentication ở điểm nào?
10. Native user có thể nhận role từ những nguồn nào?
11. DLS giới hạn dữ liệu theo document như thế nào?
12. FLS giới hạn field được trả về như thế nào?
13. Vì sao role unrestricted read có thể phá tenant isolation?
14. FLS permissions được kết hợp ra sao khi user có nhiều role?
15. FLS có phải mã hóa dữ liệu không?
16. API key role descriptors bị giới hạn bởi quyền nào?
17. Vì sao API key cần expiration và rotation?
18. run_as có rủi ro gì?
19. _has_privileges giúp kiểm tra điều gì?
20. Vì sao phải test cả thao tác được phép và bị cấm?
21. Vì sao runtime identity nên tách khỏi provisioning identity?
22. Khi thu hồi một role mapping, vì sao cần kiểm tra các nguồn gán role khác?

### Bài tập tình huống

Một nền tảng thương mại điện tử có các workload:
- Catalog Search API chỉ đọc products.
- Product Ingestion Worker ghi products-v1-*.
- Order Reporting API chỉ đọc orders-*.
- Monitoring Agent đọc cluster health và node stats.
- Security Automation tạo user, role và API key.
- Tenant Support Portal chỉ được đọc order thuộc tenant được phân công và không được xem internal_note.

Hãy thiết kế:

1. Principal riêng cho từng workload.
2. Role cluster/index privileges tối thiểu.
3. Quyền create index tách khỏi quyền ghi document.
4. Index pattern và alias/data stream phù hợp.
5. Role mapping từ group cho nhân viên support.
6. DLS theo tenant và FLS allowlist.
7. Kiểm tra nguy cơ nhiều role làm mở rộng DLS/FLS.
8. API key có expiration cho từng service.
9. Quyền provisioning và runtime tách biệt.
10. Positive/negative authorization tests.
11. Rotation, invalidation và audit workflow.
12. Java/Spring configuration dùng secret manager.

Giải thích vì sao không thể dùng một role chung cho mọi workload, và vì sao DLS/FLS không thay thế việc thiết kế index boundary, identity và data minimization.

## 23. Tài liệu tham khảo

- [Role management APIs](https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-security) — tạo, đọc, cập nhật và xóa role, user, role mapping và API key.
- [Built-in roles](https://www.elastic.co/docs/reference/elasticsearch/roles) — danh sách built-in roles và phạm vi quyền.
- [Defining roles](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/defining-roles) — cluster, index, application và run-as privileges.
- [Users and roles](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth) — quản lý user, realm và role.
- [Role mappings](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/role-mapping) — ánh xạ group và principal thành role.
- [Document and field-level security](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level) — giới hạn document/field, read-only scope và cách nhiều role kết hợp quyền.
- [API keys](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/api-keys) — tạo, giới hạn, xem và thu hồi API key.
- [Has privileges API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-has-privileges) — kiểm tra quyền hiệu lực.
- [Authenticate API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-authenticate) — xác định principal của request hiện tại.

**Tiêu chí hoàn thành:** Người học thiết kế được custom role theo workload; phân biệt cluster/index/application/run-as privileges; tạo user và role mapping; giới hạn quyền theo index pattern; hiểu DLS/FLS và cách nhiều role kết hợp quyền; tạo và thu hồi API key có expiration; kiểm tra effective privileges; đồng thời triển khai Java/Spring service bằng identity riêng, credential an toàn và authorization tests có cả trường hợp được phép lẫn bị từ chối.
