# Cấu hình elasticsearch.yml, biến môi trường và keystore

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch là công cụ lập chỉ mục, tìm kiếm toàn văn và phân tích document: từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search. Để các chức năng đó hoạt động ổn định trong ứng dụng Java/Spring Data Elasticsearch, người quản trị phải hiểu **cấu hình được đọc từ đâu, có hiệu lực khi nào và thông tin nhạy cảm được bảo vệ ra sao**.

Ba công cụ thường gặp là:

1. **`elasticsearch.yml`**: khai báo thiết lập của node và cluster, chẳng hạn tên cluster, đường dẫn dữ liệu, mạng và discovery.
2. **Biến môi trường**: tham số hóa cấu hình khi triển khai nhiều môi trường, đặc biệt với Docker hoặc hệ thống điều phối container.
3. **Elasticsearch keystore**: lưu những giá trị thuộc nhóm **secure settings** mà Elasticsearch hỗ trợ.

Bài học thuộc chương **Môi trường**, đi từ máy thử nghiệm đơn node đến cách tổ chức cấu hình trong cluster nhiều node.

## 1. Các lớp cấu hình của Elasticsearch

Một thiết lập không nhất thiết đến từ một file duy nhất:

~~~mermaid
flowchart TD
    A["elasticsearch.yml: thiết lập của node"] --> E["Elasticsearch khi khởi động"]
    B["Biến môi trường và tùy chọn khởi động"] --> E
    C["Elasticsearch keystore: secure settings"] --> E
    E --> F["Node hoạt động trong cluster"]
    D["Cluster Settings API: cấu hình động"] --> F
~~~

| Cơ chế | Phù hợp cho | Thời điểm có hiệu lực | Lưu ý |
| --- | --- | --- | --- |
| `elasticsearch.yml` | Tên node/cluster, mạng, thư mục lưu dữ liệu, discovery | Đọc khi node khởi động; nhiều thay đổi cần restart | Tránh ghi bí mật trực tiếp |
| Biến môi trường | Giá trị khác nhau theo dev/staging/production; cấu hình container | Khi tiến trình/container khởi động | Không mặc nhiên là nơi giữ bí mật |
| `elasticsearch-keystore` | Setting có thuộc tính `Secure` | Khi khởi động; một số giá trị hỗ trợ reload | Chỉ chấp nhận tên setting được hỗ trợ |
| Cluster Settings API | Setting ở mức cluster có thuộc tính `Dynamic` | Có thể thay đổi khi cluster đang chạy | Có thể ghi đè giá trị cấu hình nền |

**Static** nghĩa là cần khởi động lại để áp dụng; **dynamic** nghĩa là có thể thay đổi trong quá trình chạy; **secure** nghĩa là giá trị được quản lý qua keystore. Những thuộc tính này mô tả khả năng của từng setting, không phải một phân loại tuyệt đối theo tên công cụ. Biến môi trường được đổi sau khi node đã khởi động không tự tạo thay đổi động.

Một số setting chỉ hợp lệ ở phạm vi node, một số ở phạm vi cluster, và các setting của index (ví dụ cấu hình shard hoặc analyzer) thuộc phạm vi quản trị index. Cần đặt chúng đúng nơi thay vì gom mọi giá trị vào `elasticsearch.yml`.

## 2. Xác định vị trí elasticsearch.yml

Thư mục cấu hình điển hình tùy cách cài đặt:

| Cách cài đặt | Thư mục thường gặp |
| --- | --- |
| Gói Debian/RPM | `/etc/elasticsearch/` |
| Bản nén Linux/Windows | `$ES_HOME/config/` |
| Docker image chính thức | `/usr/share/elasticsearch/config/` |

Biến `ES_PATH_CONF` có thể xác định thư mục cấu hình trong cơ chế khởi động phù hợp. Với service do systemd quản lý, thay đổi biến trong terminal riêng thường không ảnh hưởng đến môi trường của service; cần cấu hình đúng cách cho đơn vị dịch vụ.

Trước khi sửa, hãy xác nhận phiên bản Elasticsearch, đường dẫn mà tiến trình thực sự đang đọc, quyền truy cập file, vị trí data/log và các mục bảo mật sẵn có. Một số bản cài hiện đại có quy trình **tự cấu hình bảo mật**, tạo chứng chỉ và thêm các mục `xpack.security.*`; không nên thay thế toàn bộ file bằng ví dụ tối giản rồi làm mất các thiết lập đó.

## 3. Viết cấu hình cơ bản trong elasticsearch.yml

Ví dụ sau dành cho **môi trường thực hành một node** trên Linux cài bằng gói. Đường dẫn dữ liệu và log cần điều chỉnh nếu dùng Docker hoặc bản nén.

~~~yaml
# elasticsearch.yml - ví dụ cho một máy học tập
cluster.name: lab-search
node.name: es-lab-01

# Chỉ dành cho cluster thực sự có một node
discovery.type: single-node

# Chỉ nghe trên loopback máy chủ
network.host: 127.0.0.1
http.port: 9200

# Đường dẫn minh họa cho bản cài Debian/RPM
path.data: /var/lib/elasticsearch
path.logs: /var/log/elasticsearch
~~~

- **`cluster.name`**: tên logic của cluster.
- **`node.name`**: tên giúp xác định node trong log, công cụ quản trị và cấu hình bootstrap.
- **`discovery.type: single-node`**: đơn giản hóa discovery cho môi trường một node; không dùng khi muốn các node khác tham gia cluster.
- **`network.host`**: thiết lập mạng của node. Loopback phù hợp với thực hành cục bộ.
- **`http.port`**: cổng dành cho HTTP(S) REST API.
- **`path.data`** và **`path.logs`**: nơi lưu dữ liệu và log; phải có quyền, dung lượng và cơ chế lưu trữ phù hợp.

YAML cần thụt lề nhất quán, dùng khoảng trắng, khai báo đúng tên setting và tránh key trùng nhau. Chẳng hạn:

~~~yaml
# Đúng
cluster.name: lab-search
node.name: "es-lab-01"

# Không được khai báo trùng cluster.name trong cùng file:
# cluster.name: lab-search
# cluster.name: other-cluster
~~~

Không đặt `network.host: 0.0.0.0` chỉ để “kết nối được từ mọi nơi” khi chưa có thiết kế bảo mật. Lắng nghe trên nhiều giao diện mạng phải đi cùng phân đoạn mạng, firewall, HTTPS/TLS, xác thực và phân quyền thích hợp.

## 4. Sử dụng biến môi trường trong elasticsearch.yml

Elasticsearch có thể thay thế **placeholder** trong file cấu hình bằng giá trị biến môi trường:

~~~yaml
# elasticsearch.yml
cluster.name: ${ES_CLUSTER_NAME}
node.name: ${ES_NODE_NAME}
path.data: ${ES_DATA_PATH}
~~~

Ví dụ trên hệ thống có shell tương thích Bash:

~~~bash
export ES_CLUSTER_NAME="search-staging"
export ES_NODE_NAME="es-staging-01"
export ES_DATA_PATH="/srv/elasticsearch/data"
~~~

Khi tiến trình được khởi động trong môi trường này, Elasticsearch lấy giá trị của các biến để phân giải placeholder. Nếu một biến cần thiết chưa được đặt, tiến trình có thể báo lỗi không phân giải được giá trị. Với trường hợp phù hợp, có thể dùng cú pháp đặt mặc định như `${VAR_NAME:default_value}`.

Phân biệt: chỉ `export ES_CLUSTER_NAME=...` **không tự làm `cluster.name` đổi theo** trong mọi bản cài. File cấu hình phải tham chiếu `${ES_CLUSTER_NAME}` hoặc cơ chế khởi động phải hỗ trợ ánh xạ setting trực tiếp như Docker.

Không đưa secret vào file mẫu, ví dụ:

~~~yaml
# Không lưu giá trị bí mật dạng rõ:
# some.password: "mat-khau-that"
~~~

Setting nhạy cảm của Elasticsearch cần dùng **tên secure setting được hỗ trợ** và cấp qua keystore; một biến môi trường chứa mật khẩu cũng có thể bị lộ qua cấu hình triển khai, tiến trình hay quyền quản trị host.

## 5. Truyền setting bằng Docker Compose

Image Docker chính thức hỗ trợ đặt nhiều Elasticsearch settings qua biến môi trường ngay trong khai báo container. Ví dụ sau dùng một node và lưu dữ liệu trong volume:

~~~yaml
services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:${ELASTIC_VERSION}
    environment:
      - cluster.name=lab-search
      - node.name=es-lab-01
      - discovery.type=single-node
    ports:
      - "127.0.0.1:9200:9200"
    volumes:
      - es-data:/usr/share/elasticsearch/data

volumes:
  es-data:
~~~

Trong ví dụ này:

1. `${ELASTIC_VERSION}` do **Docker Compose** nội suy từ biến môi trường hoặc cấu hình chạy Compose; cần cung cấp một tag image tồn tại và kiểm soát phiên bản.
2. `cluster.name=lab-search` và các dòng tương tự được Docker entrypoint của Elasticsearch chuyển thành setting tương ứng.
3. Cổng HTTP chỉ được xuất trên loopback của host; volume `es-data` giúp dữ liệu tồn tại sau khi container được tạo lại, nhưng **không thay thế snapshot**.
4. Đoạn Compose **chưa phải triển khai production**; cần xử lý bootstrap security, credential, TLS, tài nguyên, backup và monitoring theo phiên bản thực tế.

Nếu nền tảng triển khai không chấp nhận tên biến chứa dấu chấm, có thể dùng dạng **`ES_SETTING_`**:

~~~yaml
environment:
  ES_SETTING_CLUSTER_NAME: lab-search
  ES_SETTING_NODE_NAME: es-lab-01
  ES_SETTING_DISCOVERY_TYPE: single-node
~~~

Quy tắc: thêm tiền tố `ES_SETTING_`, viết hoa, thay dấu chấm bằng dấu gạch dưới và **nhân đôi dấu gạch dưới vốn có trong tên setting**. Ví dụ:

~~~text
bootstrap.memory_lock
  -> ES_SETTING_BOOTSTRAP_MEMORY__LOCK
~~~

Đây là phép chuyển tên biến, không có nghĩa được bật `bootstrap.memory_lock` mà không cấu hình quyền khóa bộ nhớ của host/container. Tránh khai báo cùng một setting ở nhiều nguồn với giá trị xung đột; xác định nơi quản lý và cách kiểm tra hiệu lực rõ ràng.

## 6. Elasticsearch keystore và secure settings

**Elasticsearch keystore** quản lý giá trị bí mật mà Elasticsearch cần cho một số tính năng. Ví dụ, khi tích hợp kho snapshot S3 bằng access key tĩnh, các setting được hỗ trợ có thể gồm:

| Setting | Cơ chế khuyến nghị | Mục đích |
| --- | --- | --- |
| `s3.client.default.access_key` | Keystore | Định danh truy cập S3 |
| `s3.client.default.secret_key` | Keystore | Khóa bí mật truy cập S3 |
| `cluster.name` | YAML hoặc nguồn cấu hình startup phù hợp | Định danh cluster, không phải bí mật |
| `node.name` | YAML hoặc nguồn cấu hình startup phù hợp | Định danh node, không phải bí mật |

Keystore **không phải kho key–value tùy ý**: không thể thêm bất kỳ chuỗi tên mật khẩu nào rồi mong Elasticsearch tự sử dụng. Chỉ thêm setting được phiên bản và tính năng tương ứng công nhận là `Secure`. Setting không hợp lệ có thể khiến node không khởi động.

### 6.1. Các lệnh cơ bản

Ví dụ sử dụng binary ở thư mục cài đặt bản nén. Với Debian/RPM và Docker, điều chỉnh đường dẫn binary, `ES_PATH_CONF` và tài khoản thực thi theo môi trường:

~~~bash
# Xem các TÊN setting đang có (không in ra secret)
bin/elasticsearch-keystore list

# Chỉ tạo nếu keystore chưa tồn tại
bin/elasticsearch-keystore create

# Nhập giá trị tương tác; ví dụ cho kho snapshot S3
bin/elasticsearch-keystore add s3.client.default.access_key
bin/elasticsearch-keystore add s3.client.default.secret_key

# Chỉ xóa khi không còn cần mục này
bin/elasticsearch-keystore remove s3.client.default.access_key
~~~

Các lệnh là **ví dụ thao tác độc lập**, không phải một script cần chạy từ trên xuống: không tạo keystore lần nữa nếu đã có và không xóa key vừa thêm khi vẫn sử dụng. Công cụ `add` hỏi giá trị ở chế độ tương tác, giúp tránh việc gõ secret trực tiếp vào dòng lệnh có thể lưu trong shell history.

Nếu nền tảng cloud hỗ trợ gán danh tính/role cho workload thay vì cấp khóa tĩnh, hãy cân nhắc cơ chế đó trước khi tạo access key dài hạn.

### 6.2. Vì sao keystore phải được quản lý trên từng node?

Keystore thuộc về **mỗi node**, không phải một bảng secret tự đồng bộ qua cluster. Nếu nhiều node cùng cần một secure setting, quy trình triển khai phải cấp giá trị phù hợp cho từng node. Quyền file và quyền truy cập host vẫn quan trọng; keystore không thay thế secret manager, quản lý tài khoản hệ điều hành hay kế hoạch xoay vòng khóa.

Sau khi sửa:

- Với secure setting hỗ trợ **reload**, có thể gọi `POST /_nodes/reload_secure_settings` theo cách mà phiên bản và việc bảo vệ keystore bằng mật khẩu yêu cầu.
- Với secure setting **không reload được**, cần restart những node liên quan.
- Nếu keystore được bảo vệ bằng mật khẩu, quy trình khởi động/reload phải cung cấp mật khẩu theo cơ chế phù hợp và bảo vệ nó khỏi log/lịch sử lệnh.

Không giả định mọi secure setting đều reload được. Trong Docker, file keystore nằm trong filesystem tạm có thể mất khi container được tạo lại; cần thiết kế mount hoặc cấp lại qua pipeline triển khai an toàn. Khi mount nguyên thư mục cấu hình, phải bảo đảm không che mất các file/cert đã được thiết lập.

## 7. Keystore khác với xác thực và TLS

Ba khái niệm dễ nhầm:

- **Keystore** cung cấp secure settings, ví dụ credential phục vụ tích hợp snapshot.
- **User, role, API key và privilege** kiểm soát ai được gọi Elasticsearch và có quyền nào.
- **TLS/HTTPS** bảo vệ kết nối; cluster nhiều node cũng cần bảo vệ giao tiếp transport theo cấu hình và yêu cầu của triển khai.

Nếu Elasticsearch đã được cấu hình HTTPS, có thể kiểm tra API bằng curl, sử dụng CA và tài khoản đã cấp:

~~~bash
# curl hỏi mật khẩu tương tác, tránh ghi mật khẩu vào câu lệnh
curl --cacert /path/to/http_ca.crt -u elastic https://localhost:9200
~~~

Đường dẫn CA, username và endpoint thay đổi theo môi trường. Không dựa vào `--insecure` như cách xử lý lỗi chứng chỉ mặc định; kiểm tra CA, hostname và quyền truy cập thực sự.

## 8. Thiết lập nào cần restart và thiết lập nào thay đổi động?

| Nhóm | Ví dụ | Cách áp dụng điển hình |
| --- | --- | --- |
| Node setting tĩnh | `node.name`, `network.host`, `path.data` | Chỉnh file/biến startup rồi restart node |
| Discovery/khởi tạo cluster | `discovery.seed_hosts`, tham số bootstrap | Kiểm tra topology; áp dụng theo quy trình startup |
| Dynamic cluster setting | Một số giới hạn recovery hoặc phân bổ shard | Dùng Cluster Settings API, nếu setting cho phép |
| Secure setting reloadable | Một số credential tích hợp | Cập nhật keystore và gọi API reload |
| Secure setting khác | Tùy tính năng và phiên bản | Cập nhật keystore, restart phù hợp |

Các REST API giúp đối soát trạng thái:

~~~http
# Thông tin node và tên cluster
GET /

# Cấu hình đang áp dụng tại các node
GET /_nodes/settings

# Cluster settings và các giá trị mặc định nếu yêu cầu
GET /_cluster/settings?include_defaults=true
~~~

API `/_nodes/settings` hữu ích khi kiểm tra các node có nhận cùng cấu hình. `/_cluster/settings` cho biết giá trị cluster settings, gồm các giá trị đặt qua API khi có. Những API này không phải nơi đọc plaintext keystore; lệnh `elasticsearch-keystore list` cũng chỉ in tên setting.

Giá trị được thay qua Cluster Settings API có thể ưu tiên hơn giá trị nền của `elasticsearch.yml` đối với setting tương ứng. Vì vậy, sau khi sửa file nhưng không thấy kết quả mong muốn, cần kiểm tra cả thiết lập cluster đã ghi trước đó.

## 9. Discovery và cấu hình ban đầu cho nhiều node

Khi có nhiều node, không giữ `discovery.type: single-node`. Ví dụ sau chỉ minh họa phần discovery của node `es-01` trong **một cluster hoàn toàn mới**:

~~~yaml
cluster.name: prod-search
node.name: es-01
network.host: 10.0.10.11

discovery.seed_hosts:
  - 10.0.10.11
  - 10.0.10.12
  - 10.0.10.13

# Chỉ dùng trong bước bootstrap cluster hoàn toàn mới
cluster.initial_master_nodes:
  - es-01
  - es-02
  - es-03
~~~

`cluster.initial_master_nodes` phải khớp tên của các node master-eligible được chọn để bootstrap và **chỉ áp dụng khi khởi tạo cluster mới**. Sau khi cluster hình thành, loại setting này khỏi cấu hình theo hướng dẫn bootstrap. Không đặt lại tùy tiện trong một cluster đã tồn tại hoặc khi khởi động lại node vì có nguy cơ tạo thành cluster mới ngoài ý muốn.

Đây chưa phải cấu hình production hoàn chỉnh. Cần thiết kế TLS transport, phân quyền, phân bổ vai trò node, shard/replica, khả năng chịu lỗi, dung lượng, backup/snapshot và giám sát. Không sao chép nguyên `node.name` và IP sang tất cả node.

## 10. Chiến lược theo môi trường triển khai

| Hạng mục | Local / lab | Staging | Production |
| --- | --- | --- | --- |
| Số node | Thường một node | Gần production khi có thể | Theo yêu cầu HA và tải thực tế |
| Tên cluster | `lab-search` | `staging-search` | `prod-search` |
| Mạng | Loopback | Mạng nội bộ có kiểm soát | TLS, firewall, private network |
| Dữ liệu | Dữ liệu giả lập | Dữ liệu kiểm thử | Dữ liệu nghiệp vụ được quản trị |
| Secure settings | Không commit bí mật | Cấp qua keystore | Keystore và quy trình quản lý secret |
| Lưu trữ | Tối giản | Có diễn tập restore | Snapshot, retention, theo dõi đĩa |

Quy trình quản lý cấu hình nên đi theo thứ tự:

1. Đưa **mẫu cấu hình không có bí mật** vào hệ thống version control theo quy định.
2. Cấp giá trị riêng theo môi trường bằng biến môi trường hoặc công cụ quản lý cấu hình.
3. Cấp secure settings qua keystore và nguồn secret phù hợp; quản lý quyền truy cập.
4. Khởi động/restart hoặc reload đúng theo thuộc tính setting; xem log startup và kiểm tra API.
5. Đối chiếu khác biệt giữa các node, lưu dấu thay đổi và chuẩn bị rollback.

Các bản Elasticsearch có thể thay đổi tên, mặc định hoặc mức hỗ trợ của setting. Hãy dùng tài liệu **đúng phiên bản đang vận hành**, nhất là trước khi nâng cấp hoặc sao chép cấu hình cũ.

## 11. Chẩn đoán sự cố cấu hình

| Triệu chứng | Kiểm tra khả năng | Hành động |
| --- | --- | --- |
| Startup báo `unknown setting` | Key sai/đã bỏ, dùng secure setting sai nơi | Xem log và tài liệu phiên bản, sửa đúng vị trí |
| Lỗi không phân giải `${...}` | Biến môi trường chưa được cấp cho tiến trình | Kiểm tra `ES_PATH_CONF`, startup environment và placeholder |
| Sửa YAML nhưng không thay đổi | Chưa restart, sửa nhầm file hoặc có thiết lập API | Kiểm tra thư mục cấu hình thật và API settings |
| Thêm keystore ở node A nhưng node B lỗi | Keystore không tự đồng bộ | Cấp đúng secure setting trên mỗi node, reload/restart |
| Tạo lại container làm mất bí mật | Keystore nằm trong filesystem tạm | Mount hoặc cấp lại keystore an toàn |
| Không truy cập được REST API | Bind IP/port, HTTPS, firewall, chứng chỉ, credential | Phân biệt lỗi mạng, TLS và xác thực |
| Node không tham gia cluster | Tên cluster, discovery, TLS transport, bootstrap sai | Đọc log từng node và kiểm tra topology |
| Không thể ghi dữ liệu | Quyền `path.data`, `path.logs`, dung lượng đĩa | Kiểm tra user chạy Elasticsearch và storage |

Quy trình chẩn đoán thực tế: **log startup → đúng đường dẫn cấu hình → giá trị môi trường → trạng thái keystore → API settings → mạng, TLS và quyền hệ thống**. Khi chia sẻ log, phải loại bỏ thông tin nhạy cảm.

## 12. Bài thực hành tự kiểm tra

**Tình huống A — Hai môi trường từ cùng một cấu hình.** Hãy viết một `elasticsearch.yml` dùng `${ES_CLUSTER_NAME}` và `${ES_NODE_NAME}`. Giải thích các bước đặt biến trước khi khởi động và cách kiểm tra kết quả bằng `GET /` cùng `GET /_nodes/settings`. Vì sao đổi biến trong terminal khác không làm node đang chạy đổi tên?

**Tình huống B — Docker.** So sánh `cluster.name=lab-search` ở mục `environment` trong Compose với `cluster.name: ${ES_CLUSTER_NAME}` trong `elasticsearch.yml`. Chuyển tên `bootstrap.memory_lock` sang biến kiểu `ES_SETTING_` và nêu điều kiện phải đáp ứng ở host/container khi bật khóa bộ nhớ.

**Tình huống C — Snapshot S3.** Nhóm vận hành chuẩn bị dùng access key cho S3. Hãy chỉ ra nơi lưu `s3.client.default.secret_key`, cách cập nhật ở nhiều node và điều kiện để reload mà không cần restart. Nếu nền tảng hỗ trợ workload identity/role, hãy đánh giá lựa chọn thay cho khóa tĩnh.

**Tình huống D — Bootstrap.** Một kỹ sư để `cluster.initial_master_nodes` trong mọi file cấu hình rồi sao chép sang ba node mới. Hãy giải thích vì sao thao tác này không phù hợp với cluster đang tồn tại và nêu thời điểm setting này thực sự cần thiết.

## 13. Ghi nhớ

- **`elasticsearch.yml`** là nguồn cấu hình nền của node; cần xác minh file được nạp, phiên bản đang chạy và các thiết lập bảo mật hiện hữu.
- **Biến môi trường** giúp triển khai cùng mẫu cấu hình sang nhiều môi trường; Docker có cơ chế ánh xạ setting riêng.
- **Keystore** chỉ dành cho **secure settings được hỗ trợ**, được quản lý theo node; cập nhật có thể cần reload hoặc restart.
- **Dynamic cluster settings** có cơ chế áp dụng qua API và cần kiểm tra khi cấu hình thực tế khác YAML.
- **TLS, phân quyền, snapshot và theo dõi tài nguyên** là phần thiết yếu khi chuyển từ bài lab sang cluster dùng dữ liệu thật.

Hiểu rõ các cơ chế này giúp xây dựng nền tảng vận hành vững chắc trước khi thực hành mapping, analyzer, Query DSL, aggregation, vector search, tối ưu shard, bảo mật, sao lưu và kết nối ứng dụng Java/Spring Data Elasticsearch.
