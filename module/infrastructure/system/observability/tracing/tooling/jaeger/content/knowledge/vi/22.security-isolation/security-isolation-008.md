# Cách ly dữ liệu nhiều nhóm bằng cấu hình tenancy và khả năng của backend

Khi nhiều nhóm hoặc nhiều khách hàng cùng sử dụng một nền tảng Jaeger, việc gắn nhãn tenant vào trace chỉ giúp nhận diện dữ liệu; nó không tự tạo ranh giới bảo mật. Cách ly dữ liệu cần được thiết kế xuyên suốt từ lúc ứng dụng gửi OTLP, qua gateway và Jaeger Query, tới storage backend. Mỗi request phải được xác thực, tenant phải được xác định từ danh tính đáng tin cậy, dữ liệu phải được ghi và đọc trong phạm vi được phép, và các đường truy cập trực tiếp phải bị giới hạn.

Jaeger v2 dựa trên OpenTelemetry Collector, dùng YAML để cấu hình receiver, processor, exporter, connector và các extension của Jaeger. Jaeger Query đọc trace từ storage được khai báo trong `jaeger_storage`. Một số release có cơ chế tenancy ở query layer để yêu cầu tenant header và giới hạn danh sách tenant được chấp nhận. Tuy nhiên, tenant header không phải credential, allowlist không thay thế authentication, và việc gửi header không tự bảo đảm backend chỉ trả dữ liệu của tenant đó. Muốn cách ly thực sự, cần kết hợp khả năng của backend với kiến trúc routing, quyền truy cập và cách triển khai phù hợp.

## 1. Tenancy và các mức độ cách ly

Tenancy là cách một hệ thống phục vụ nhiều nhóm người dùng hoặc nhiều khách hàng trong cùng nền tảng, đồng thời kiểm soát dữ liệu và tài nguyên mà mỗi nhóm được phép sử dụng. Trong hệ thống tracing, một tenant có thể là một khách hàng, một đơn vị kinh doanh, một nhóm sản phẩm hoặc một môi trường có yêu cầu phân quyền riêng.

Cần phân biệt ba khái niệm:

- **Nhận diện tenant**: biết trace hoặc request thuộc nhóm nào. Có thể dùng tenant ID, header, Resource attribute hoặc metadata do gateway gắn vào.
- **Phân vùng dữ liệu**: ghi và truy vấn dữ liệu theo phạm vi tenant, ví dụ index, alias, keyspace, database hoặc storage endpoint riêng.
- **Ủy quyền truy cập**: xác minh người gọi có quyền đọc/ghi tenant được yêu cầu hay không.

Một trường `tenant.id` trong span chỉ là metadata. Nếu mọi người dùng đều truy vấn được toàn bộ storage, họ có thể bỏ qua trường này và đọc dữ liệu của nhóm khác. Tương tự, header `x-tenant: team-a` chỉ là một giá trị do client gửi; nếu gateway không xác thực và ràng buộc giá trị đó với danh tính người gọi, client có thể đổi thành `team-b`.

### 1.1. Các mức cách ly

| Mức | Mô hình | Ranh giới chính | Khi phù hợp |
| --- | --- | --- | --- |
| Metadata-only | Gắn tenant ID vào Resource/span attributes | Không có ranh giới bảo mật nếu backend không lọc | Phân tích nội bộ, không dùng cho dữ liệu cần phân quyền |
| Query filtering | Query layer hoặc interceptor lọc theo tenant | API/query service | Khi mọi đường truy vấn đều đi qua lớp lọc đã kiểm chứng |
| Backend logical isolation | Index, alias, keyspace, database hoặc quyền backend tách theo tenant | Storage backend | Nhiều tenant chia sẻ cụm backend nhưng cần giới hạn truy cập |
| Separate Jaeger deployment | Mỗi tenant hoặc nhóm tin cậy có ingest/query và storage riêng | Network, workload, credentials và storage | Tenant có yêu cầu cách ly mạnh hoặc vòng đời độc lập |

Mức cách ly cần chọn dựa trên độ nhạy dữ liệu, yêu cầu tuân thủ, số tenant, quy mô trace, chi phí vận hành và mức độ tin cậy giữa các nhóm. Không nên gọi một thiết kế là multi-tenant secure chỉ vì trace có tenant tag hoặc API có tenant header.

## 2. Các ranh giới cần bảo vệ trong đường đi của trace

Một trace đi qua nhiều ranh giới. Nếu chỉ bảo vệ Jaeger UI mà để OTLP receiver hoặc storage mở trực tiếp, tenant vẫn có thể ghi dữ liệu vào phạm vi không được phép hoặc truy cập qua một đường khác.

~~~mermaid
flowchart LR
    A[Ứng dụng tenant] -->|OTLP| G[Gateway xác thực danh tính]
    G -->|Tenant context đáng tin cậy| I[Jaeger v2 ingest]
    I -->|Ghi đúng phạm vi| S[(Storage backend)]
    U[Người dùng tenant] -->|SSO / identity| P[Identity-aware proxy]
    P -->|Tenant được phép| Q[Jaeger Query]
    Q -->|Truy vấn có giới hạn| S
    S --> Q
    Q --> UI[Jaeger UI / API]
~~~

Các ranh giới quan trọng:

1. **Ứng dụng → OTLP receiver**: xác thực workload hoặc client; giới hạn endpoint, protocol, TLS và quyền gửi.
2. **Gateway → Jaeger ingest**: xác định tenant từ credential hoặc identity đã xác minh; không tin tenant header do client tự đặt.
3. **Jaeger ingest → storage**: credential ghi chỉ có quyền cần thiết; dữ liệu phải được route vào partition đúng.
4. **Người dùng → Jaeger Query/UI**: xác thực người dùng và ánh xạ identity sang tenant được phép.
5. **Jaeger Query → storage**: giới hạn quyền đọc và bảo đảm query không thể vượt phạm vi tenant.
6. **Đường quản trị và debug**: giới hạn quyền truy cập, vì các endpoint này có thể tiết lộ cấu hình hoặc dữ liệu trace.

Mọi đường đi có thể đọc trace đều phải nằm trong mô hình kiểm soát. Đừng để người dùng bỏ qua proxy bằng cách truy cập trực tiếp Pod IP, NodePort, Query gRPC hoặc storage endpoint.

## 3. Cấu hình tenancy ở Jaeger Query

Một số phiên bản Jaeger v2 cung cấp cấu hình `multi_tenancy` trong `jaeger_query`. Cơ chế này có thể yêu cầu request mang tenant header, mặc định thường là `x-tenant`, và kiểm tra tenant theo allowlist nếu danh sách tenant được cấu hình. Cần kiểm tra đúng schema và phạm vi áp dụng của release đang triển khai; không sao chép cấu hình từ tài liệu Jaeger v1 hoặc từ nhánh development sang image khác phiên bản.

Ví dụ khái niệm:

~~~yaml
extensions:
  jaeger_query:
    multi_tenancy:
      enabled: true
      header: x-tenant
      tenants:
        - team-a
        - team-b

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Đoạn trên minh họa cấu trúc tenant gate; xác nhận tên trường, kiểu danh sách và phạm vi route được hỗ trợ trong cấu hình của Jaeger v2 release thực tế trước khi triển khai. Không coi ví dụ này là bằng chứng rằng mọi endpoint hoặc storage backend tự động lọc dữ liệu theo tenant.

Cần hiểu rõ các giới hạn:

- Tenant header cho biết request đang khai báo tenant nào; nó không chứng minh caller có quyền với tenant đó.
- Allowlist hạn chế các giá trị được chấp nhận. Nếu danh sách rỗng hoặc không được cấu hình, một số triển khai có thể chấp nhận mọi giá trị không rỗng; hãy kiểm tra hành vi chính xác của release.
- Header chỉ có tác dụng ở những endpoint mà component đã tích hợp tenancy guard. Không mặc định mọi API, UI route, gRPC service, MCP endpoint hoặc storage call đều có cùng hành vi.
- Tenant header không tự route OTLP ingest vào index/keyspace tương ứng.
- Nếu Query đọc một backend chứa dữ liệu của mọi tenant mà không có filter hoặc quyền backend tương ứng, header không tự biến backend thành kho dữ liệu đã phân vùng.

Vì vậy, dùng `multi_tenancy` như một lớp kiểm tra request bổ sung khi release hỗ trợ, kết hợp với proxy xác thực và data-plane isolation ở backend. Không dùng nó làm cơ chế duy nhất để bảo vệ dữ liệu nhiều nhóm.

## 4. Xác thực và tạo tenant context tại gateway

Gateway hoặc identity-aware proxy là nơi phù hợp để xác thực người gọi và ánh xạ danh tính sang tenant. Có thể dùng ingress có OIDC, service mesh, API gateway hoặc proxy nội bộ theo nền tảng của tổ chức.

Luồng xử lý đề xuất:

1. Client gửi credential như mTLS identity, OAuth access token hoặc session được quản lý.
2. Gateway xác minh credential với identity provider.
3. Gateway tra quyền của người dùng/workload và xác định tenant được phép.
4. Gateway loại bỏ header tenant do client gửi trước đó.
5. Gateway đặt tenant header đáng tin cậy theo kết quả authorization.
6. Gateway chỉ chuyển tiếp request tới Jaeger endpoint và backend route được phép.
7. Query/storage layer tiếp tục kiểm tra tenant scope; không dựa hoàn toàn vào gateway nếu có đường truy cập khác.

Ví dụ khái niệm:

~~~text
Client request:
  Authorization: Bearer <access-token>
  x-tenant: team-b

Gateway:
  1. Verify access token -> subject=alice
  2. Resolve memberships -> [team-a]
  3. Remove client-supplied x-tenant
  4. Set trusted x-tenant: team-a
  5. Forward to Jaeger Query
~~~

Trong ví dụ, client cố yêu cầu `team-b` nhưng gateway chỉ cho phép `team-a`, nên request được chuyển tiếp với tenant context đã được gateway xác nhận. Nếu người dùng có nhiều tenant, giao diện chọn tenant phải được gateway kiểm tra membership trước khi đặt header.

Không dùng một header plain-text làm identity nếu client có thể truy cập trực tiếp Query port. Nếu Query tin header do proxy gắn, cần giới hạn mạng để chỉ proxy được kết nối; proxy phải xóa header đầu vào cùng tên và ghi đè bằng giá trị đã xác minh. Nếu không thể bảo đảm điều kiện này, dùng token có chữ ký hoặc mTLS identity được kiểm tra ở phía server.

## 5. Đưa tenant context vào đường ingest

Cách ly dữ liệu không chỉ liên quan tới Query. OTLP receiver cũng là một đường ghi. Nếu mọi tenant gửi trace vào cùng một pipeline và exporter ghi tất cả vào cùng partition, một bộ lọc ở UI không tạo được cách ly khi truy vấn trực tiếp hoặc khi có API khác.

Có ba hướng triển khai thường gặp:

### 5.1. Endpoint ingest riêng theo tenant

Tạo endpoint hoặc gateway route riêng cho từng tenant. Gateway xác thực workload identity rồi gửi dữ liệu tới Jaeger ingest deployment hoặc pipeline đã gắn với storage của tenant đó.

~~~mermaid
flowchart TB
    A[Workload team-a] --> GA[OTLP gateway A]
    B[Workload team-b] --> GB[OTLP gateway B]
    GA --> JA[Jaeger ingest A]
    GB --> JB[Jaeger ingest B]
    JA --> SA[(Storage A)]
    JB --> SB[(Storage B)]
~~~

Ưu điểm là routing dễ hiểu và credential storage có thể tách biệt. Nhược điểm là số endpoint, pipeline hoặc deployment tăng theo số tenant; cần tự động hóa cấu hình, rollout và giám sát.

### 5.2. Gateway phân loại rồi chuyển tiếp

Một Collector gateway có thể xác thực workload, lấy tenant từ danh tính đáng tin cậy và route trace tới exporter/backend tương ứng nếu các component và pipeline hỗ trợ. Cần xác minh component routing thực sự có trong distribution, quy tắc giữ nguyên trace context và cách xử lý khi tenant không hợp lệ.

Không dùng span attribute do ứng dụng tự gửi làm căn cứ duy nhất để route dữ liệu. Nếu client có thể tự đặt `tenant.id=team-b`, client có thể ghi dữ liệu sang partition khác. Tenant cần được xác định ở ranh giới tin cậy, sau đó gateway mới gắn metadata hoặc chọn pipeline.

### 5.3. Một Jaeger ingest dùng chung với storage routing tùy chỉnh

Có thể xây dựng custom component hoặc remote storage service để route theo tenant. Cách này giảm số Jaeger deployment nhưng tăng độ phức tạp của code, schema và kiểm thử. Cần bảo đảm tenant context được truyền an toàn từ receiver tới storage writer và không thể bị thay đổi bởi span payload.

Jaeger v2 hỗ trợ Remote Storage API để tích hợp backend ngoài. Remote storage service có thể thực hiện tenant-aware routing, nhưng logic authorization và partition vẫn là trách nhiệm của dịch vụ đó. Chỉ triển khai hướng này khi đã xác định rõ hợp đồng tenant, identity propagation, quyền backend và cách vận hành custom service.

## 6. Cách ly tại storage backend

Backend là nơi dữ liệu trace được lưu lâu dài. Khả năng cách ly phụ thuộc loại storage, cấu hình bảo mật, cách Jaeger truy cập và cách tenant được route vào backend.

| Backend | Các cách phân vùng có thể cân nhắc | Điểm cần xác minh |
| --- | --- | --- |
| Elasticsearch | Index hoặc alias riêng theo tenant; role/index privileges; document-level security nếu license và cấu hình hỗ trợ | Jaeger exporter/query có thực sự chọn đúng index theo tenant không; alias và template có đồng bộ không |
| OpenSearch | Index riêng, role-based index permissions và document-level security theo plugin/cấu hình | Security plugin, tenant context, quyền đọc/ghi và query filter |
| Cassandra | Keyspace hoặc cluster riêng; role và permission theo keyspace | Jaeger schema, replication, TTL, quyền tạo/đọc/ghi và cấu hình keyspace |
| ClickHouse | Database/table riêng và quyền truy cập theo user/role | Tình trạng hỗ trợ của Jaeger release; backend có thể ở trạng thái experimental |
| Memory/Badger | Instance hoặc volume riêng | Memory là tạm thời; Badger gắn với tiến trình/đĩa, không mặc định phù hợp cho nhiều replica |
| Remote Storage | Service tự triển khai phân vùng theo tenant | AuthN/AuthZ, tenant propagation, routing, backup và kiểm thử cách ly |

Không phải mọi backend đều hỗ trợ cùng một cơ chế phân quyền. Cần kiểm tra phiên bản backend, plugin bảo mật, Jaeger storage driver và cách index/schema được tạo trong release đang chạy.

### 6.1. Elasticsearch và OpenSearch

Có thể dùng index hoặc alias riêng cho từng tenant, ví dụ:

~~~text
traces-team-a-*
traces-team-b-*
~~~

Tạo role chỉ có quyền đọc/ghi index thuộc tenant tương ứng. Nếu backend hỗ trợ document-level security, có thể áp dụng filter theo trường tenant, nhưng phải xác minh tính năng, license, hiệu năng và cách Jaeger query tạo truy vấn.

Điểm quan trọng là Jaeger storage exporter và query extension phải thực sự dùng đúng phạm vi. Nếu Jaeger chỉ được cấu hình với một index prefix chung và cùng credential có quyền trên mọi index, việc thêm `tenant.id` vào span không hạn chế người dùng đọc dữ liệu. Index naming convention chỉ là tổ chức dữ liệu; quyền backend mới là một phần của ranh giới bảo mật.

### 6.2. Cassandra

Keyspace riêng có thể cung cấp ranh giới dữ liệu rõ hơn khi mỗi tenant có schema và credential riêng. Tuy nhiên, cần xác nhận Jaeger storage config có thể trỏ tới keyspace tương ứng và query service dùng đúng keyspace. Kiểm tra replication strategy, TTL, migration và quyền CQL. Nếu nhiều tenant dùng chung một Jaeger process, cần cơ chế chọn keyspace theo tenant đã được triển khai và kiểm thử; một cấu hình keyspace tĩnh không tự chuyển đổi theo header request.

### 6.3. ClickHouse và backend mở rộng

Nếu dùng ClickHouse, xác nhận mức hỗ trợ của Jaeger release vì một số phiên bản có thể đánh dấu backend là experimental. Database/table riêng và quyền theo user có thể giúp phân vùng, nhưng phải kiểm tra đường truy vấn, schema, migration và khả năng mở rộng.

Remote Storage API cho phép triển khai backend qua gRPC. Đây là điểm mở rộng để thực hiện tenant routing riêng, không phải tính năng tự động phân vùng của Jaeger. Dịch vụ remote storage phải kiểm tra tenant, xác thực caller và chỉ trả dữ liệu thuộc partition đã được cấp quyền.

## 7. Mô hình triển khai tham khảo

### 7.1. Một Jaeger deployment cho mỗi tenant

Mỗi tenant có receiver, query service, storage credential và backend riêng. Có thể dùng cùng image Jaeger v2 nhưng triển khai bằng ConfigMap/Secret và namespace riêng.

~~~mermaid
flowchart TB
    subgraph TenantA[Namespace team-a]
      IA[Jaeger ingest A]
      QA[Jaeger query A]
      SA[(Storage A)]
      IA --> SA
      QA --> SA
    end
    subgraph TenantB[Namespace team-b]
      IB[Jaeger ingest B]
      QB[Jaeger query B]
      SB[(Storage B)]
      IB --> SB
      QB --> SB
    end
    GA[Gateway identity-aware] --> IA
    GB[Gateway identity-aware] --> IB
    UA[Users team-a] --> QA
    UB[Users team-b] --> QB
~~~

Ưu điểm:

- Ranh giới network, ServiceAccount, Secret và storage credential rõ ràng.
- Có thể áp dụng retention, sampling, quota và lịch nâng cấp riêng.
- Một tenant gặp sự cố không nhất thiết ảnh hưởng trực tiếp tới Query của tenant khác.

Nhược điểm:

- Tốn tài nguyên và tăng số workload phải vận hành.
- Cần tự động hóa namespace, storage, backup, certificate và upgrade.
- Phải tránh chia sẻ credential quản trị hoặc endpoint storage giữa các tenant.

Mô hình này phù hợp khi yêu cầu cách ly cao hoặc khách hàng có vòng đời vận hành riêng.

### 7.2. Ingest và Query tách biệt, storage dùng chung có phân vùng

Một cụm Jaeger có thể tách vai trò collector và query. Storage backend dùng index/keyspace/database riêng theo tenant; gateway và custom routing bảo đảm mỗi request ghi/đọc đúng phạm vi.

Mô hình này tiết kiệm tài nguyên hơn, nhưng ranh giới bảo mật phức tạp hơn. Phải chứng minh rằng cả ingest lẫn query đều áp dụng cùng tenant mapping, và không có query path nào dùng credential rộng hơn phạm vi cần thiết.

### 7.3. Dùng chung backend và chỉ lọc ở UI

Đây là mô hình yếu nhất. Nếu chỉ thêm biến tenant vào dashboard hoặc ẩn trace trong giao diện, người dùng có thể gọi API trực tiếp hoặc truy cập storage nếu có credential. Không dùng UI filter như ranh giới bảo mật.

## 8. Cấu hình mẫu và các điểm cần ràng buộc

Một cấu hình Jaeger Query có thể bật tenancy gate và dùng storage backend đã định nghĩa. Ví dụ khái niệm:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      team_a:
        elasticsearch:
          # Endpoint và index/alias được quản lý riêng cho team-a
          server_urls:
            - https://es-team-a.example.internal:9200
      team_b:
        elasticsearch:
          # Endpoint và index/alias được quản lý riêng cho team-b
          server_urls:
            - https://es-team-b.example.internal:9200

  jaeger_query:
    storage:
      traces: team_a
    multi_tenancy:
      enabled: true
      header: x-tenant
      tenants: [team-a]

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Cấu hình trên minh họa một Query instance gắn với backend `team_a` và chỉ chấp nhận tenant header `team-a` nếu release hỗ trợ các trường tenancy tương ứng. Nó không phải ví dụ về một Query instance tự động chuyển giữa `team_a` và `team_b`. Muốn phục vụ cả hai, phải có routing/selection logic đã được triển khai và xác minh, hoặc chạy Query instance riêng cho mỗi tenant. Không thêm `team_b` vào allowlist trong khi Query vẫn đọc backend `team_a` rồi cho rằng đã có cách ly hai chiều.

Trong triển khai thật, cần thêm:

- Authenticator hoặc proxy xác thực người dùng/workload.
- TLS/mTLS cho các kết nối qua ranh giới tin cậy.
- Credential storage có quyền tối thiểu.
- NetworkPolicy ngăn truy cập trực tiếp Query/storage ngoài đường được phép.
- Cấu hình retention, backup, index/keyspace và quota riêng theo nhu cầu.
- Kiểm thử cross-tenant bằng cả UI, REST API, gRPC và các endpoint phụ trợ có thể truy cập.

## 9. Phân quyền đọc và ghi độc lập

Một thiết kế tenancy tốt không dùng chung một credential quản trị cho tất cả thành phần.

| Thành phần | Quyền tối thiểu đề xuất |
| --- | --- |
| OTLP gateway của tenant | Gửi dữ liệu tới ingest route được cấp; không có quyền query |
| Jaeger ingest | Ghi vào partition của tenant; không cần quyền đọc toàn bộ tenant khác |
| Jaeger Query | Đọc partition được phép; không có quyền quản trị storage |
| Backup job | Đọc hoặc snapshot theo phạm vi được phê duyệt; không phục vụ query |
| Người dùng tenant | Chỉ gọi Query route/endpoint đã được gateway cấp quyền |
| Operator nền tảng | Quyền quản trị theo vai trò; thao tác được audit ở lớp nền tảng |

Nếu backend không hỗ trợ tách quyền đọc/ghi theo index hoặc keyspace, cân nhắc credential hoặc cluster riêng. Không cấp quyền admin cho Jaeger chỉ để đơn giản hóa triển khai. Credential storage phải được cấp qua Secret/secret manager và không xuất hiện trong span, log hoặc manifest công khai.

## 10. Kiểm thử cách ly tenant

Kiểm thử phải chứng minh tenant A không thể đọc hoặc ghi vào dữ liệu của tenant B, kể cả khi cố ý thay header hoặc gọi endpoint trực tiếp.

### 10.1. Bộ dữ liệu kiểm thử

Tạo hai tenant với trace có dấu hiệu nhận diện không nhạy cảm:

- Tenant A gửi trace có thuộc tính `test.case=tenant-a`.
- Tenant B gửi trace có thuộc tính `test.case=tenant-b`.
- Mỗi trace có Trace ID riêng và service name theo quy ước tenant.
- Không dùng dữ liệu production hoặc thông tin cá nhân.

### 10.2. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Workload A gửi trace qua endpoint A | Trace được ghi vào storage partition A |
| Workload B gửi trace qua endpoint B | Trace được ghi vào storage partition B |
| Người dùng A truy vấn trace A | Thành công |
| Người dùng A truy vấn Trace ID của B | Không trả dữ liệu B |
| Người dùng A đổi header thành tenant B | Gateway từ chối hoặc ghi đè về tenant A |
| Request thiếu tenant header khi tenancy gate bật | Bị từ chối theo hành vi release |
| Request dùng tenant ngoài allowlist | Bị từ chối theo cấu hình |
| Client gọi trực tiếp Query Pod/NodePort | Bị chặn bởi network policy hoặc yêu cầu auth tương đương |
| Credential ingest A thử ghi vào partition B | Backend từ chối |
| Query credential A thử đọc partition B | Backend từ chối hoặc query layer trả kết quả rỗng theo thiết kế |
| Người dùng A gọi API khác thay vì UI | Vẫn giữ nguyên tenant scope |
| Backup/restore tenant A | Không làm lộ hoặc trộn dữ liệu tenant B |

Thử cả API truy vấn trace theo ID, tìm kiếm theo service/operation, gRPC nếu bật, MCP endpoint nếu triển khai và đường truy cập storage trực tiếp. Chỉ kiểm tra UI là chưa đủ.

### 10.3. Kiểm thử âm và kiểm thử thay đổi quyền

Thực hiện các tình huống:

1. Gửi tenant header giả mạo từ client.
2. Gửi request không có tenant header.
3. Gửi tenant không tồn tại.
4. Dùng token hợp lệ của tenant A nhưng yêu cầu tenant B.
5. Thử truy vấn trace B bằng Trace ID đã biết.
6. Thử dùng credential storage của A với index/keyspace B.
7. Thu hồi membership của user rồi thử lại session cũ.
8. Thử đường truy cập trực tiếp tới Pod hoặc backend.

Kết quả phải được ghi lại dưới dạng status, audit event và bằng chứng rằng không có span ngoài phạm vi được trả về. Khi thay đổi proxy, query interceptor hoặc backend policy, chạy lại toàn bộ ma trận.

## 11. Giám sát và vận hành nhiều tenant

Cách ly dữ liệu cũng cần được vận hành. Theo dõi theo tenant giúp phát hiện tenant gửi quá nhiều span, storage gần hết dung lượng hoặc query có hành vi bất thường.

Các tín hiệu nên theo dõi:

- Số span nhận và ghi thành công theo tenant.
- Export failures, queue pressure, retry và rejected spans.
- Storage usage, index/keyspace growth và retention.
- Query latency, số truy vấn và lỗi authorization theo tenant.
- Tỷ lệ sampling, số trace bị loại và độ trễ ingest-to-query.
- Thay đổi membership, policy, credential và cấu hình tenant.
- Số lần truy cập bị từ chối hoặc cố truy vấn cross-tenant.

Không gắn Trace ID, Span ID hoặc user ID làm metric label vì cardinality cao. Tenant ID có thể là dimension nếu số tenant có giới hạn và đã đánh giá cardinality; nếu tenant rất nhiều, dùng log/audit hoặc hệ thống billing chuyên biệt để phân tích chi tiết.

Retention và quota có thể khác theo tenant, nhưng phải được thực hiện ở backend hoặc pipeline có khả năng áp dụng chính sách riêng. Một giá trị Resource attribute không tự tạo quota hoặc TTL độc lập.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao không đủ an toàn | Cách khắc phục |
| --- | --- | --- |
| Chỉ thêm `tenant.id` vào span | Metadata không phải access control | Route và filter tại trusted gateway/query/storage |
| Tin `x-tenant` do client gửi | Client có thể giả mạo tenant khác | Xác thực identity, xóa header đầu vào và ghi đè tại proxy |
| Allowlist tenant được coi là authentication | Allowlist chỉ kiểm tra tên tenant | Kết hợp SSO/OIDC, mTLS hoặc authenticator |
| Một Query credential đọc toàn bộ index | Lỗi query filter có thể lộ toàn bộ dữ liệu | Backend role/index permission hoặc deployment riêng |
| Dùng UI filter làm ranh giới | REST/gRPC API có thể bỏ qua UI | Áp dụng kiểm soát ở mọi query path |
| Cho phép truy cập trực tiếp Pod/storage | Bỏ qua gateway và tenant mapping | NetworkPolicy, private Service, mTLS và RBAC |
| Chỉ cách ly ingest | Query vẫn có thể đọc dữ liệu của tenant khác | Bảo vệ cả write path và read path |
| Dùng backend memory/Badger chung cho nhiều replica | Khó mở rộng và có thể thiếu ranh giới truy cập | Backend phân tán có auth hoặc storage riêng |
| Chia sẻ credential quản trị | Một workload bị lộ có thể ảnh hưởng mọi tenant | Credential riêng, quyền tối thiểu và rotation |
| Không kiểm thử API phụ | Có thể còn đường truy cập bỏ sót | Kiểm thử UI, REST, gRPC, MCP và storage |

## 13. Quy trình thiết kế và triển khai

1. **Phân loại dữ liệu và tenant**: xác định nhóm, dữ liệu nhạy cảm, retention, yêu cầu tuân thủ và mức cách ly.
2. **Chọn mô hình**: metadata-only cho phân tích không nhạy cảm; backend partition hoặc deployment riêng khi cần ranh giới bảo mật.
3. **Xác minh khả năng Jaeger release**: kiểm tra cấu hình `multi_tenancy`, endpoint được bảo vệ và giới hạn của query layer.
4. **Chọn backend**: xác nhận index/keyspace/database isolation, quyền đọc/ghi, schema, retention và migration.
5. **Thiết kế identity mapping**: xác thực workload/user và ánh xạ identity sang tenant.
6. **Bảo vệ ingest**: route OTLP qua gateway tin cậy; không cho client tự chọn partition.
7. **Bảo vệ query**: đặt proxy/authenticator trước UI/API, áp dụng tenant scope cho mọi endpoint.
8. **Giới hạn storage access**: credential theo tenant hoặc theo vai trò, network private và TLS.
9. **Kiểm thử âm**: thử truy cập chéo tenant qua UI, API, gRPC và backend.
10. **Triển khai canary**: bắt đầu với một tenant thử nghiệm, quan sát lỗi và hiệu năng.
11. **Mở rộng có kiểm soát**: tự động hóa tenant onboarding, key rotation, quota, backup và retention.
12. **Rà soát định kỳ**: kiểm tra policy drift, quyền thừa, tenant đã ngừng hoạt động và các đường truy cập mới.

## 14. Checklist đánh giá cách ly

- [ ] Tenant được xác định từ identity đã xác thực, không tin trực tiếp span attribute hoặc header do client gửi.
- [ ] Gateway xóa và ghi đè tenant header đầu vào theo membership đã kiểm tra.
- [ ] Phạm vi `multi_tenancy` của Jaeger release đã được xác minh; không nhầm request gate với backend row-level isolation.
- [ ] Query UI, REST, gRPC và endpoint phụ được bảo vệ nhất quán.
- [ ] OTLP ingest chỉ nhận từ workload/gateway được cấp quyền.
- [ ] Storage backend có partition hoặc policy đọc/ghi theo tenant phù hợp.
- [ ] Jaeger Query và exporter trỏ đúng backend/partition.
- [ ] Không có đường truy cập trực tiếp bỏ qua proxy hoặc policy.
- [ ] Credential được tách theo vai trò/tenant và có quy trình rotation.
- [ ] TLS/mTLS, RBAC và NetworkPolicy được bật theo ranh giới tin cậy.
- [ ] Retention, backup, quota và audit được xác định rõ.
- [ ] Ma trận kiểm thử chứng minh tenant A không đọc/ghi dữ liệu tenant B.
- [ ] Các thay đổi về backend, query interceptor, proxy hoặc Jaeger version đều chạy lại kiểm thử cách ly.

## 15. Nguồn tham khảo

- [Jaeger v2 Security — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — các kết nối giữa SDK, Collector, storage, Query và các cơ chế TLS/authentication; xem kỹ phạm vi tenant header của release.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình YAML, `jaeger_storage`, `jaeger_query` và storage exporter.
- [Jaeger v2 Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/) — backend được hỗ trợ và Remote Storage API.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — vai trò collector, query, ingester và các kiểu triển khai.
- [Jaeger Security Threat Model](https://github.com/jaegertracing/jaeger/blob/main/docs/security/threat-model.md) — các trust boundary và giới hạn của cơ chế bảo vệ trong binary v2; đối chiếu source revision với release đang dùng.
- Tài liệu bảo mật chính thức của Elasticsearch, OpenSearch hoặc Cassandra đang triển khai — xác minh index/row/keyspace permissions, TLS, authentication và các tính năng document-level security.

Cách ly nhiều nhóm trong Jaeger v2 phải được xem là một thuộc tính của toàn hệ thống, không phải một nhãn gắn vào trace. Khi tenant identity được xác thực, đường ingest và query được giới hạn, backend thực thi phân vùng dữ liệu và kiểm thử cross-tenant đạt yêu cầu, nền tảng mới có cơ sở để phục vụ nhiều nhóm trên cùng hạ tầng một cách an toàn.
