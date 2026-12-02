# Ràng buộc bảo mật, phiên bản và giấy phép khi liên kết cluster

Liên kết nhiều Elasticsearch cluster giúp tìm kiếm dữ liệu ở nhiều vùng, phân phối tải đọc và duy trì bản sao dữ liệu cho thảm họa. Tuy nhiên, một kết nối remote cluster chỉ hoạt động ổn định khi các cluster đáp ứng đồng thời yêu cầu về bảo mật, tương thích phiên bản, subscription và quyền truy cập. Cấu hình mạng thông suốt chưa đủ để kết luận hai cluster có thể sử dụng Cross-Cluster Search (CCS) hoặc Cross-Cluster Replication (CCR).

Bài học này tập trung vào các ràng buộc cần xác minh trước khi kết nối cluster: mô hình xác thực giữa hai đầu, TLS và remote cluster interface, cross-cluster API key, quyền của người dùng, ma trận phiên bản khác nhau giữa CCS và CCR, điều kiện subscription, giới hạn của từng loại triển khai và những dữ liệu bảo mật không được CCR sao chép.

## 1. Phân biệt CCS, CCR và remote cluster

**Remote cluster** là cluster mà một Elasticsearch cluster khác kết nối đến để thực hiện thao tác liên cluster. Cluster khởi tạo kết nối và gửi request được gọi là *local cluster*; cluster nhận request được gọi là *remote cluster*. Một remote cluster có thể phục vụ CCS, CCR hoặc cả hai, tùy phiên bản, license, quyền và loại triển khai.

| Khả năng | Cross-Cluster Search (CCS) | Cross-Cluster Replication (CCR) |
|---|---|---|
| Mục đích | Tìm kiếm trên index ở local và remote cluster trong một request | Sao chép dữ liệu từ leader index sang follower index |
| Hướng dữ liệu | Kết quả truy vấn đi từ remote về coordinating node | Follower chủ động lấy thay đổi từ leader qua kết nối remote |
| Ghi dữ liệu | Không ghi dữ liệu vào remote index | Ghi vào leader; follower là bản sao chỉ đọc khi đang theo dõi |
| Trường hợp dùng | Tìm kiếm log nhiều vùng, báo cáo tập trung, truy vấn dữ liệu phân tán | Disaster recovery, data locality, tách tải đọc khỏi cluster ingest |
| Điều kiện chính | Remote connection, quyền search, phiên bản và subscription tương thích | Remote connection, quyền replication, phiên bản, subscription và index phù hợp |

Một cluster có thể dùng CCS mà không cần CCR. Ngược lại, cấu hình CCR không tự tạo ra một truy vấn hợp nhất trên các cluster. Cả hai dùng remote cluster connection nhưng có quyền, mục tiêu và giới hạn dữ liệu khác nhau.

```mermaid
flowchart TB
    subgraph CCS[Cross-Cluster Search]
        App[Ứng dụng / Kibana] --> Local[Local coordinating cluster]
        Local --> RemoteA[Remote cluster A]
        Local --> RemoteB[Remote cluster B]
        RemoteA --> Results[Kết quả shard]
        RemoteB --> Results
        Results --> Local
        Local --> App
    end
    subgraph CCR[Cross-Cluster Replication]
        Writer[Ứng dụng ghi] --> Leader[Leader index trên cluster nguồn]
        Leader -. Pull changes .-> Follower[Follower index trên cluster đích]
        Reader[Ứng dụng đọc / DR] --> Follower
    end
```

## 2. Những lớp phải tương thích

Trước khi tạo remote connection, kiểm tra các lớp sau:

1. **Elasticsearch version:** quyết định giao thức remote, API, security model và khả năng tương thích CCS/CCR.
2. **Security model:** API key authentication hoặc TLS certificate authentication. Mô hình cũ đã bị deprecated và có phạm vi tin cậy rộng hơn.
3. **TLS và network:** remote cluster interface, certificate authority, DNS, firewall, proxy và node role.
4. **Subscription:** tính năng CCS/CCR và security model cần gói phù hợp; các cluster tham gia cross-cluster operations phải có subscription level tương thích.
5. **Authorization:** cross-cluster API key đặt giới hạn tối đa ở remote; role trên local quyết định người dùng nào được truy cập phần dữ liệu đó.
6. **Deployment type:** Serverless dùng Cross-Project Search (CPS) thay cho remote cluster connection; CCR chưa được hỗ trợ trên Serverless.

Một lỗi kết nối có thể xuất phát từ bất kỳ lớp nào. Ví dụ, TLS handshake thành công không chứng minh API key có đủ quyền; API key hợp lệ cũng không làm một cặp phiên bản không tương thích trở nên tương thích.

## 3. Hai mô hình bảo mật giữa các cluster

Elasticsearch có hai mô hình xác thực remote cluster. Với các triển khai mới, nên dùng **API key authentication**. Mô hình TLS certificate-based cũ đã bị deprecated từ Elastic Stack 9.0.0.

### 3.1. API key authentication

Local cluster xác thực với remote cluster bằng một **cross-cluster API key** được quản trị viên tạo trên remote cluster. Local cluster gửi key trong các request liên cluster; remote cluster kiểm tra key và chỉ cấp quyền được khai báo trong phạm vi `access` của key.

Mô hình này phân quyền theo hai lớp:

- Remote cluster giới hạn tối đa những index và thao tác mà local cluster được phép thực hiện bằng cross-cluster API key.
- Local cluster tiếp tục giới hạn người dùng cụ thể bằng role có remote privileges.

Quyền hiệu lực của người dùng là phần giao giữa role local và quyền của cross-cluster API key. Một superuser ở local cũng không thể mở rộng quyền vượt quá phạm vi API key trên remote. Cách này cho phép quản trị viên remote kiểm soát dữ liệu rời khỏi cluster của mình.

Cross-cluster API key không phải REST API key thông thường. Nó có loại `cross_cluster`, không dùng để xác thực trực tiếp vào REST endpoint. Quyền của key được xác định bởi trường `access`, không tự động kế thừa toàn bộ quyền của user tạo key.

### 3.2. TLS certificate authentication

Mô hình cũ sử dụng mutual TLS trên transport interface. Các cluster phải tin cậy lẫn nhau qua CA/certificate. User được xác thực ở local; tên role của user được chuyển sang remote và remote kiểm tra role cùng tên trong cấu hình của mình.

Mô hình này có các rủi ro và chi phí vận hành:

- Phải duy trì mutual trust và certificate trên các node liên quan của tất cả cluster.
- Phải tạo role cùng tên trên local và remote, dù định nghĩa quyền của mỗi bên có thể khác.
- Superuser ở local có thể có quyền đọc rộng trên remote do cơ chế chuyển tiếp role; mô hình này chỉ phù hợp với các cluster thuộc cùng security domain.
- Certificate-based remote cluster authentication đã deprecated từ Elastic Stack 9.0.0. Nên lập kế hoạch chuyển sang API key authentication.

Không trộn lẫn mô hình quyền của hai cách xác thực. Khi dùng API key, tạo remote privileges trên local và cross-cluster API key trên remote. Khi dùng certificate-based authentication, role names phải được cấu hình nhất quán ở cả hai phía.

### 3.3. So sánh nhanh

| Tiêu chí | API key-based | TLS certificate-based |
|---|---|---|
| Trạng thái | Được khuyến nghị | Deprecated từ 9.0.0 |
| Phiên bản tối thiểu | Elastic Stack 8.14 ở cả hai cluster | Phụ thuộc ma trận tương thích CCS/CCR của phiên bản |
| Kênh kết nối | Remote cluster interface, mặc định port 9443 | Transport interface, thường dùng transport port 9300 |
| Trust TLS | Local tin CA của remote; mutual TLS không bắt buộc | Mutual TLS và trust hai chiều |
| Authorization | Cross-cluster API key giới hạn quyền tối đa; local role thu hẹp tiếp | Forward tên role từ local; remote có role cùng tên |
| Phạm vi tin cậy | Phân quyền chi tiết theo index và thao tác | Thích hợp hơn với các cluster cùng security domain |
| Vận hành credential | Lưu encoded key trong Elasticsearch keystore của local | Quản lý CA, certificate, trust và role trên cả hai cluster |

## 4. TLS, remote cluster interface và chế độ kết nối

### 4.1. Remote cluster interface

API key-based model dùng remote cluster interface chuyên dụng, mặc định port `9443`. Remote cluster phải mở và bảo vệ interface này; local cluster phải tin cậy CA ký server certificate của remote. TLS xác minh danh tính server và mã hóa dữ liệu trên đường truyền. Mutual TLS không bắt buộc trong mô hình API key-based; có thể bổ sung strong identity verification khi phiên bản hỗ trợ.

Với self-managed remote cluster, cần bật remote cluster server trên các node phù hợp, cấu hình bind/publish address và TLS certificate cho interface. Trên Elastic Cloud Hosted, remote cluster server được bật mặc định và dùng certificate công khai do platform proxy cung cấp, nên một số bước tự cấu hình CA không cần thực hiện.

Tất cả node local có thể thực hiện cross-cluster communication phải có khả năng xác minh certificate remote và truy cập endpoint. Chỉ mở port trên một coordinating node không đủ nếu các node khác có thể được chọn để thực hiện cross-cluster request.

### 4.2. Sniff mode và proxy mode

Hai connection mode độc lập với security model:

- **Sniff mode:** local cluster kết nối seed nodes rồi khám phá các gateway/coordinating node remote. Network policy phải cho phép local node đến các địa chỉ mà remote cluster công bố.
- **Proxy mode:** local cluster kết nối một `proxy_address`; proxy phải định tuyến được đến gateway/coordinating node của remote. Cách này phù hợp khi chỉ có một endpoint được phép đi qua firewall hoặc load balancer.

Trong cả hai mode, local coordinating node cần có node role `remote_cluster_client`. Với sniff mode, kiểm tra publish address và DNS của remote node. Với proxy mode, kiểm tra proxy routing, health check, idle connection timeout và khả năng giữ kết nối TCP lâu dài.

### 4.3. Cấu hình tùy chọn remote cluster

Ví dụ cấu hình alias `remote_prod` bằng sniff mode trên local cluster:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.remote_prod.mode": "sniff",
    "cluster.remote.remote_prod.seeds": [
      "remote-gateway-1.example.net:9443",
      "remote-gateway-2.example.net:9443"
    ],
    "cluster.remote.remote_prod.skip_unavailable": false
  }
}
```

Với proxy mode, thay `mode` và `seeds` bằng `mode: "proxy"` cùng `proxy_address` theo endpoint proxy được cung cấp. Tên alias là tên dùng trong role `remote_indices` và trong biểu thức truy vấn CCS.

`skip_unavailable` cần được đặt tường minh. Từ Elasticsearch 8.15, giá trị mặc định đổi từ `false` sang `true`. Nếu đặt `true`, truy vấn có thể trả HTTP 200 nhưng bỏ qua cluster remote đang unavailable hoặc có lỗi; kết quả khi đó có thể là dữ liệu một phần. Với báo cáo tài chính hoặc truy vấn cần đủ dữ liệu, đặt `false` để request thất bại khi remote bắt buộc không truy cập được. Với dashboard chấp nhận thiếu một nguồn log tùy chọn, `true` có thể phù hợp, nhưng ứng dụng phải đọc trường `_clusters` trong response.

## 5. Tạo cross-cluster API key và phân quyền

### 5.1. Tạo key trên remote cluster

Quản trị viên remote tạo key bằng user có `manage_security`. Phải dùng credential của user hoặc cơ chế xác thực được hỗ trợ; không thể dùng một API key thông thường để tạo cross-cluster API key, kể cả khi key đó có quyền tương ứng.

Ví dụ key chỉ cho phép tìm kiếm index `logs-*`:

```http
POST _security/cross_cluster/api_key
{
  "name": "local-prod-search-logs",
  "expiration": "30d",
  "access": {
    "search": [
      {
        "names": [ "logs-*" ]
      }
    ]
  }
}
```

Ví dụ key chỉ cho phép CCR từ các leader index `orders-*`:

```http
POST _security/cross_cluster/api_key
{
  "name": "dr-cluster-replicate-orders",
  "expiration": "30d",
  "access": {
    "replication": [
      {
        "names": [ "orders-*" ]
      }
    ]
  }
}
```

Có thể cấp cả `search` và `replication` trong cùng `access` nếu kiến trúc thực sự cần cả hai. Hãy tạo key riêng cho từng mục đích và giới hạn index pattern. Không cấp `*` chỉ để tránh phải quản lý nhiều key.

Cross-cluster API key mặc định không hết hạn nếu không chỉ định expiration. Nên đặt thời hạn, lưu ID/key owner, theo dõi ngày hết hạn và lên lịch rotation trước khi key hết hạn.

### 5.2. Lưu key trong Elasticsearch keystore của local

Response tạo key có trường `encoded`. Lưu giá trị này vào secure setting trên mọi node local:

```shell
bin/elasticsearch-keystore add cluster.remote.remote_prod.credentials
```

Tên alias trong secure setting phải khớp với remote cluster alias. Không đặt encoded key trong `elasticsearch.yml`, cluster settings API, Git, shell script, log hoặc source code. Secure setting này là reloadable; sau khi cập nhật keystore trên các node, dùng Nodes reload secure settings API để nạp credential mới. Bảo đảm mọi node có thể xử lý cross-cluster request đều nhận cùng một key hợp lệ.

Ví dụ nạp lại secure settings khi keystore có password:

```http
POST _nodes/reload_secure_settings
{
  "secure_settings_password": "<keystore-password>"
}
```

Không ghi password thật vào shell history hoặc tài liệu. Những kết nối đang chạy có thể tiếp tục dùng credential cũ; kiểm tra remote connection sau khi reload hoàn tất.

### 5.3. Role local cho CCS

Cross-cluster API key giới hạn tối đa index remote mà local có thể đọc. Trên local cluster, tạo role để cấp quyền cho người dùng cụ thể:

```http
POST _security/role/remote-logs-reader
{
  "cluster": [ "monitor" ],
  "remote_indices": [
    {
      "clusters": [ "remote_prod" ],
      "names": [ "logs-*" ],
      "privileges": [
        "read",
        "read_cross_cluster",
        "view_index_metadata"
      ]
    }
  ]
}
```

`monitor` trên local hữu ích cho async search và một số chức năng Kibana như Discover/Dashboards. Nếu chỉ gọi synchronous `_search` trực tiếp và không cần các tính năng đó, có thể bỏ `monitor`. `view_index_metadata` hỗ trợ các thao tác cần metadata index. Quyền remote hiệu lực vẫn bị giới hạn bởi cross-cluster API key trên remote.

### 5.4. Role local cho CCR

Để một user local tạo follower index từ leader index ở remote, role local cần `manage_ccr` và `cross_cluster_replication` trên remote index được phép:

```http
POST _security/role/remote-orders-replicator
{
  "cluster": [ "manage_ccr" ],
  "remote_indices": [
    {
      "clusters": [ "remote_prod" ],
      "names": [ "orders-*" ],
      "privileges": [ "cross_cluster_replication" ]
    }
  ]
}
```

User và role này được tạo trên local cluster. Cross-cluster API key ở remote phải có replication access bao phủ các leader index cần follow. Không cần tạo cùng user trên remote trong API key model.

## 6. Strong identity verification

Từ Elastic Stack 9.3, API key-based model hỗ trợ strong identity verification. Cross-cluster API key trên remote có thể gắn `certificate_identity` pattern. Local cluster ký request bằng private key và gửi certificate identity; remote kiểm tra API key, CA trust, subject Distinguished Name (DN), chữ ký và thời hạn certificate.

Ví dụ tạo key giới hạn cho một certificate identity cụ thể:

```http
POST _security/cross_cluster/api_key
{
  "name": "local-prod-search-logs",
  "expiration": "30d",
  "access": {
    "search": [
      { "names": [ "logs-*" ] }
    ]
  },
  "certificate_identity": "CN=local-prod.example.net,O=Example Corp,C=VN"
}
```

Pattern DN có thể dùng regular expression. Không dùng pattern quá rộng như `CN=.*` trong production nếu không có lý do được đánh giá rủi ro. Mỗi remote alias có thể có signing configuration riêng. Strong identity verification bổ sung kiểm tra danh tính cluster gọi, không thay thế TLS trust hoặc phạm vi quyền của API key.

## 7. Tương thích phiên bản cho CCS

CCS có ma trận tương thích riêng. Theo tài liệu Elastic hiện hành:

- Local cluster có thể tìm trên remote cluster chạy phiên bản minor liền trước, cùng phiên bản hoặc minor mới hơn trong cùng major version.
- Local cluster ở minor cuối cùng của một major có thể tìm trên các minor thuộc major kế tiếp. Ví dụ local 8.19 có thể tìm trên remote 9.x; local 8.18 chỉ tương thích với remote 9.0 trong nhánh 9.x.
- Không suy luận rằng một cluster local ở major mới luôn tìm được cluster remote ở major cũ. Ví dụ local 9.0 không hỗ trợ tìm trên remote 8.17 hoặc 7.17.
- Chỉ dùng tính năng tồn tại trên tất cả cluster được truy vấn. Query dùng tính năng mà remote không hỗ trợ có thể có hành vi không xác định.

Ví dụ theo các phiên bản hiện hành:

| Local cluster | Remote cluster | Kết quả theo ma trận CCS |
|---|---|---|
| 8.19 | 8.18 hoặc 8.19 | Hỗ trợ |
| 8.19 | 9.0, 9.1 hoặc các minor 9.x mới hơn | Hỗ trợ |
| 8.18 | 9.0 | Hỗ trợ |
| 8.18 | 9.1 trở lên | Không hỗ trợ |
| 9.0 | 8.17 hoặc 7.17 | Không hỗ trợ |
| 9.3 | 9.2, 9.3 hoặc minor mới hơn trong 9.x | Hỗ trợ |

Đây là ví dụ từ ma trận ở thời điểm biên soạn, không phải bảng thay thế versioned documentation. Khi nâng cấp, kiểm tra cả local coordinating node và remote gateway node. Nếu dùng EQL trên các phiên bản cũ hơn 7.17.7 hoặc 8.5.1, hai cluster cần cùng version theo điều kiện riêng của EQL.

## 8. Tương thích phiên bản cho CCR

CCR có quy tắc khác CCS. Trong cấu hình một chiều, cluster chứa follower index (local cluster) phải chạy cùng hoặc mới hơn cluster chứa leader index (remote cluster), bao gồm cả patch version.

Các quy tắc chính trong ma trận hiện hành:

- Trong cùng major version, các minor version tương thích theo ma trận CCR.
- Local 8.x có thể follow remote 7.17 trở lên.
- Local 9.0 có thể follow remote 8.18 trở lên.
- Local 9.1 trở lên có thể follow remote 8.19 trở lên.
- Patch version của local phải bằng hoặc mới hơn patch version remote. Ví dụ remote 9.4.3 yêu cầu local ít nhất 9.4.3; local 9.4.1 không đáp ứng.

| Follower local | Leader remote tối thiểu khi qua major version |
|---|---|
| 8.x | 7.17 |
| 9.0 | 8.18 |
| 9.1 trở lên | 8.19 |

Không áp dụng quy tắc CCS cho CCR. Trước khi nâng cấp leader hoặc follower, kiểm tra ma trận CCR và lập thứ tự nâng cấp phù hợp. Nếu cần nâng cấp cả hai cluster, phải bảo đảm follower không bị tụt dưới phiên bản tương thích trong quá trình chuyển đổi.

## 9. Subscription và license

Cross-cluster operations phụ thuộc subscription. Ma trận Elastic hiện hành phân biệt legacy CCS, advanced CCS và CCR:

| Tính năng | Basic | Platinum | Enterprise |
|---|---|---|---|
| CCS bằng certificate-based security model, chỉ `_search` | Có | Có | Có |
| CCS bằng advanced API-key security model, gồm ES|QL | Không | Không | Có |
| CCR | Không | Có | Có |

Các điều kiện cần nhớ:

- Cross-cluster API key cần Enterprise license; API tạo/cập nhật key cũng yêu cầu `manage_security`.
- Tính năng CCR được liệt kê ở Platinum và Enterprise. Tuy nhiên, nếu chọn mô hình xác thực API key được khuyến nghị, việc tạo cross-cluster API key vẫn yêu cầu Enterprise license. Vì vậy, không suy ra rằng CCR dùng API key có thể triển khai trên Platinum chỉ từ hàng CCR trong subscription matrix.
- Các cluster tham gia cross-cluster operations phải ở cùng subscription level. Không chỉ kiểm tra local cluster hoặc remote cluster riêng lẻ.
- Gold là tier đã ngừng cung cấp; Platinum hiện chỉ dành cho khách hàng hiện hữu theo ma trận công khai. Tên tier và quyền lợi có thể thay đổi theo hợp đồng hoặc thời điểm mua.
- Với Elastic Cloud, cần xác minh plan/subscription thực tế của từng deployment. Một trial hoặc subscription ở organization không tự động chứng minh tất cả deployment được cấu hình theo cùng tier.

Legacy certificate-based CCS có giới hạn tính năng so với advanced API-key-based CCS. Vì vậy, nếu cần ES|QL hoặc các chức năng cross-cluster mới, cần kiểm tra Enterprise subscription và API key model thay vì chỉ thấy CCS `_search` chạy được trên Basic.

## 10. Ràng buộc theo loại triển khai

| Loại triển khai | CCS | CCR | Lưu ý |
|---|---|---|---|
| Self-managed | Có | Có | Tự cấu hình remote interface, TLS, certificate, keystore, firewall và nâng cấp |
| ECK | Có | Có | Dùng Custom Resource, Secret và certificate do operator quản lý; kiểm tra ECK/Elasticsearch compatibility |
| Elastic Cloud Enterprise (ECE) | Có | Có | Xác minh remote endpoint, network policy, subscription và cấu hình orchestrator |
| Elastic Cloud Hosted (ECH) | Có | Có | Remote cluster server được bật mặc định ở phía ECH; kiểm tra proxy/private connection và data transfer cost |
| Elastic Cloud Serverless | Dùng Cross-Project Search (CPS) | Chưa hỗ trợ | Không có remote cluster connection; CPS yêu cầu project linking trong cùng organization |

### 10.1. Cross-Project Search trên Serverless

Serverless không cung cấp remote cluster connection. Để tìm kiếm qua nhiều Serverless project, dùng Cross-Project Search (CPS). CPS có cú pháp, phạm vi mặc định và cách cấu hình khác CCS:

- CPS yêu cầu liên kết project trong Elastic Cloud UI; không cần cấu hình transport remote interface.
- CPS chỉ liên kết project trong cùng Elastic Cloud organization.
- CPS tìm trên origin project và các project được liên kết theo phạm vi mặc định; CCS thường chỉ tìm local cluster nếu không chỉ rõ remote alias.
- Dùng project alias trong biểu thức CPS, thay vì remote cluster alias.
- CCR hiện được ghi nhận là chưa có trên Serverless; không thiết kế DR replication bằng CCR giữa các Serverless project.

Không dùng hướng dẫn `cluster.remote.*`, `remote_cluster_server` hoặc cross-cluster API key cho Serverless project. Hãy dùng CPS và các cơ chế HA/DR do dịch vụ Serverless cung cấp.

## 11. Dữ liệu bảo mật không được CCR sao chép

CCR tập trung vào user-generated indices. Nó không sao chép đầy đủ cấu hình cluster và dữ liệu hệ thống. Những thành phần sau cần được quản lý riêng:

- System indices và system data streams.
- Machine learning jobs.
- Index templates.
- ILM và SLM policies.
- User permissions, roles và role mappings.
- Snapshot repository settings.
- Cluster settings.
- Searchable snapshot data.

Điều này đặc biệt quan trọng với disaster recovery. Khi follower cluster được promote để phục vụ ứng dụng, không thể giả định user, role, API key, SSO realm, role mapping, audit settings, ILM hay repository configuration đã được đồng bộ từ leader. Cần triển khai cấu hình bảo mật độc lập trên mỗi cluster và dùng snapshot để bảo vệ Security feature state khi cần.

Một runbook failover nên bao gồm kiểm tra danh tính và quyền trên cluster DR, endpoint ứng dụng, network policy, alias, templates, lifecycle policies, secrets, certificate và các integration. Dữ liệu index được replicate chỉ là một phần của khả năng khôi phục dịch vụ.

## 12. Vận hành key, certificate và quyền truy cập

### 12.1. Rotation cross-cluster API key

Cross-cluster API key có thể có expiration. Theo dõi thời hạn và chủ sở hữu của key; không để một key duy nhất không hết hạn phục vụ nhiều môi trường.

- Tạo key mới với phạm vi `access` tương đương hoặc hẹp hơn.
- Cập nhật secure setting `cluster.remote.<alias>.credentials` trên tất cả local node.
- Reload secure settings và kiểm tra remote connection.
- Xác nhận CCS/CCR hoạt động với key mới.
- Sau khi xác nhận, vô hiệu hóa key cũ theo quy trình quản lý key.

Cross-cluster API key có API cập nhật riêng: `PUT _security/cross_cluster/api_key/{id}`. Không dùng API update REST API key thông thường để sửa key loại `cross_cluster`. Không thể cập nhật key đã hết hạn hoặc đã bị invalidated; khi đó cần tạo key mới.

### 12.2. Certificate và CA rotation

Khi CA hoặc server certificate remote thay đổi, local cluster phải tin cậy CA mới trước khi certificate cũ bị loại bỏ. Với API key model, đây là trust một chiều từ local đến remote server certificate. Với certificate-based model cũ, cần phối hợp trust hai chiều và certificate của node trên tất cả cluster.

Thực hiện rotation theo giai đoạn:

1. Phát hành CA/certificate mới và kiểm tra subject/SAN, thời hạn, key usage.
2. Cập nhật trust bundle trên local node.
3. Reload hoặc restart theo yêu cầu của setting ở phiên bản đang chạy.
4. Xác minh remote connection và kiểm tra log TLS.
5. Sau khi tất cả node đã dùng trust mới, mới thu hồi CA/certificate cũ.

### 12.3. Least privilege

- Tạo cross-cluster API key riêng cho CCS và CCR nếu hai tác vụ có chủ sở hữu hoặc retention khác nhau.
- Giới hạn index pattern; tránh `*` trên remote cluster.
- Tách role local cho nhóm đọc log, nhóm vận hành CCR và nhóm quản trị remote connection.
- Không dùng superuser để chạy ứng dụng hoặc job định kỳ.
- Định kỳ rà soát API key, expiration, key owner, remote privileges và role assignment.
- Audit các thay đổi remote connection, certificate, API key và role khi deployment hỗ trợ audit logging.

## 13. Giám sát và xử lý sự cố

### 13.1. API giám sát

Kiểm tra trạng thái remote connection:

```http
GET _remote/info
```

Response cho biết remote alias, mode, địa chỉ kết nối và trạng thái kết nối. Đối chiếu với DNS, firewall, TLS, port và node role nếu alias không connected.

Với CCR, kiểm tra thống kê replication:

```http
GET _ccr/stats
```

Ngoài ra, kiểm tra follower index, auto-follow pattern và task đang chạy bằng các CCR APIs tương ứng. Theo dõi replication lag, read/write exception, follower state, shard task và thời gian lấy checkpoint. Không coi trạng thái follower `active` là đủ nếu checkpoint không tiến triển.

### 13.2. Triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Remote alias không connected | DNS, firewall, port, remote interface chưa bật hoặc proxy không route được | `GET _remote/info`, kiểm tra TCP đến port 9443 hoặc transport port theo security model |
| TLS handshake/certificate error | Local không trust CA remote, SAN/hostname không khớp hoặc certificate hết hạn | Kiểm tra CA bundle, server certificate, TLS logs và thời hạn |
| `security_exception` khi search | Cross-cluster API key không có `search` access hoặc local role thiếu remote privileges | Kiểm tra key scope, alias trong role, index pattern và `read`/`view_index_metadata` |
| API key creation bị từ chối | Thiếu `manage_security`, license không phù hợp hoặc dùng API key thường để gọi API | Kiểm tra principal, license và loại credential gọi API |
| `remote_cluster` API key hết hạn | Key đã hết hạn, bị invalidate hoặc secure setting không đồng bộ | Tạo key mới, cập nhật keystore mọi node và reload secure settings |
| CCS trả HTTP 200 nhưng thiếu dữ liệu | `skip_unavailable: true`, remote cluster skipped hoặc một phần shard lỗi | Kiểm tra `_clusters` và `failures`, đặt `skip_unavailable` phù hợp |
| CCS query lỗi do feature không tồn tại | Local/remote version khác nhau hoặc query dùng API chưa được hỗ trợ ở remote | Đối chiếu version matrix và tính năng dùng trong request |
| CCR không tạo được follower | Thiếu `manage_ccr`, thiếu remote replication scope, sai leader index hoặc version không tương thích | Kiểm tra local role, API key `replication`, leader index và CCR version matrix |
| CCR lag tăng | Network chậm, leader tải cao, follower thiếu tài nguyên hoặc task lỗi | Xem `_ccr/stats`, node stats, task, network và follower exception |
| Failover DR nhưng user không đăng nhập được | CCR không replicate user, role mapping, Security feature state | Triển khai security config độc lập hoặc restore snapshot Security theo runbook |

### 13.3. Trình tự xử lý lỗi

1. Ghi lại local/remote alias, phiên bản, deployment type, subscription và thời điểm phát sinh.
2. Chạy `GET _remote/info`; xác định lỗi kết nối hay lỗi authorization.
3. Nếu lỗi kết nối, kiểm tra remote interface, mode sniff/proxy, DNS, firewall, port và TLS trust.
4. Nếu lỗi quyền, kiểm tra remote API key scope, local role và principal đang thực hiện request.
5. Nếu CCS thiếu kết quả, kiểm tra `_clusters`, `skip_unavailable` và shard failures.
6. Nếu CCR lag, kiểm tra follower state, checkpoint, replication stats, network và tài nguyên hai cluster.
7. Nếu có thay đổi version hoặc license, đối chiếu lại ma trận chính thức của CCS/CCR và subscription của tất cả cluster.
8. Sau khi khắc phục, kiểm tra bằng một query/follower index thử và theo dõi đủ lâu để xác nhận kết nối ổn định.

## 14. Ví dụ thiết kế: CCS và CCR cho hai vùng

Giả sử hệ thống có cluster `region_a` nhận log và cluster `region_b` phục vụ người dùng ở khu vực khác. Yêu cầu là tìm kiếm log từ cả hai vùng và duy trì bản sao index đơn hàng tại vùng B để phục hồi khi vùng A gặp sự cố.

**CCS cho log:** quản trị viên `region_a` tạo cross-cluster API key với search access chỉ cho `logs-*`. `region_b` lưu encoded key trong keystore và khai báo remote alias `region_a`. Role trên `region_b` chỉ cấp remote search cho nhóm SRE; role này không cấp quyền truy cập các index khác của `region_a`.

**CCR cho đơn hàng:** `region_a` là leader, `region_b` là follower. Remote API key trên `region_a` chỉ có replication access cho `orders-*`. User trên `region_b` được cấp `manage_ccr` và `cross_cluster_replication` cho alias `region_a`. Follower được kiểm tra checkpoint và replication lag liên tục.

**Disaster recovery:** runbook DR triển khai role, user, API key, SSO, templates, ILM, cluster settings và endpoint ứng dụng độc lập trên `region_b`. CCR chỉ bảo đảm dữ liệu user-generated index được replicate; nó không mang toàn bộ security configuration sang vùng B. Nếu cần phục hồi Security feature state cũ, dùng snapshot/restore theo quy trình riêng và có tài khoản quản trị dự phòng.

Trước khi triển khai, hai cluster phải dùng cùng subscription tier phù hợp, đáp ứng phiên bản CCS/CCR tương ứng, và network/TLS phải được kiểm thử từ các node thực sự tham gia kết nối.

## 15. Checklist trước khi liên kết cluster

**Phiên bản và subscription**

- [ ] Đã xác định rõ mục đích là CCS, CCR hay cả hai.
- [ ] Đã ghi phiên bản đầy đủ của local và remote cluster, gồm patch version.
- [ ] Đã kiểm tra ma trận tương thích CCS hoặc CCR riêng biệt.
- [ ] Đã xác nhận các cluster có cùng subscription tier và tính năng cần dùng được cấp phép.
- [ ] Đã xác định deployment là self-managed, ECK, ECE, ECH hay Serverless.
- [ ] Nếu là Serverless, đã dùng CPS và không cấu hình remote cluster/CCR.

**Bảo mật và kết nối**

- [ ] Security được bật trên các cluster và node liên quan.
- [ ] Đã chọn API key-based model cho kết nối mới.
- [ ] Đã xác nhận remote cluster interface và TLS CA trust.
- [ ] Đã mở port, DNS và proxy route theo sniff/proxy mode.
- [ ] Local coordinating node có role `remote_cluster_client`.
- [ ] Cross-cluster API key có scope hẹp và expiration phù hợp.
- [ ] Encoded key được lưu trong secure settings trên mọi local node.
- [ ] Local role chỉ cấp quyền remote cần thiết.
- [ ] Đã đặt `skip_unavailable` tường minh theo yêu cầu đầy đủ dữ liệu.

**Vận hành và DR**

- [ ] Có lịch rotation key/certificate và người chịu trách nhiệm.
- [ ] Có monitoring cho remote connection, CCS partial results và CCR lag.
- [ ] Đã kiểm tra Security feature state, role, user, SSO và policy cần triển khai độc lập trên DR cluster.
- [ ] Đã diễn tập failover/failback và xác nhận ứng dụng truy cập được follower sau khi promote.
- [ ] Có runbook rollback khi kết nối hoặc phân quyền gây ảnh hưởng production.

## 16. Kết luận

Liên kết cluster là một ranh giới bảo mật và tương thích giữa hai hệ thống. API key-based authentication cung cấp phạm vi quyền rõ ràng, cho phép remote cluster giới hạn index và thao tác tối đa; local role tiếp tục thu hẹp quyền theo người dùng. TLS trên remote cluster interface vẫn cần được xác minh, dù API key model không yêu cầu mutual TLS. Certificate-based authentication đã deprecated từ 9.0 và nên được thay thế theo lộ trình có kiểm thử.

CCS và CCR có ma trận phiên bản và subscription khác nhau. CCS hỗ trợ truy vấn phân tán; CCR sao chép user-generated index và không đồng bộ security configuration. Serverless dùng Cross-Project Search thay cho remote cluster connection và hiện chưa hỗ trợ CCR. Trước khi triển khai, hãy xác minh version, subscription, deployment, TLS, key scope, local privileges và quy trình DR; sau khi kết nối, theo dõi trạng thái remote, kết quả CCS và replication lag liên tục.

## Tài liệu tham khảo chính thức

- [Remote clusters](https://www.elastic.co/docs/deploy-manage/remote-clusters)
- [Remote cluster security models](https://www.elastic.co/docs/deploy-manage/remote-clusters/security-models)
- [Add remote clusters using API key authentication](https://www.elastic.co/docs/deploy-manage/remote-clusters/remote-clusters-api-key)
- [Cross-cluster search](https://www.elastic.co/docs/explore-analyze/cross-cluster-search)
- [Cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication)
- [Configure privileges for cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/_configure_privileges_for_cross_cluster_replication_2)
- [Create a cross-cluster API key](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-create-cross-cluster-api-key)
- [Elastic Stack subscriptions](https://www.elastic.co/subscriptions)
- [Detailed deployment comparison](https://www.elastic.co/docs/deploy-manage/deploy/deployment-comparison)
- [Compare Cross-Project Search and Cross-Cluster Search](https://www.elastic.co/docs/explore-analyze/cross-project-search/cps-compared-to-ccs)
