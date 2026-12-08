# Lưu trữ archive, sao lưu và khôi phục chỉ mục

Jaeger v2 có thể dùng Elasticsearch hoặc OpenSearch làm backend lưu trace. Khi cần giữ dữ liệu để điều tra sự cố dài hạn, bảo vệ trước lỗi storage hoặc phục hồi sau thao tác xóa nhầm, đội vận hành phải thiết kế cả archive, backup và restore. Ba việc này liên quan nhưng phục vụ mục đích khác nhau: archive tổ chức dữ liệu cũ để lưu hoặc truy cập theo nhu cầu, backup tạo bản sao có thể phục hồi, còn restore đưa dữ liệu và cấu hình cần thiết trở lại một cụm hoạt động.

Một snapshot Elasticsearch/OpenSearch không giống thao tác sao chép thư mục dữ liệu đang chạy. Snapshot được backend tạo thông qua snapshot repository và cơ chế nhất quán của chính nó. Repository có thể nằm trên object storage hoặc filesystem dùng chung. Khi cần phục hồi, phải xác định đúng các index Jaeger cần thiết, metadata như mappings và aliases, phiên bản backend tương thích, cùng cấu hình Jaeger đang truy vấn các index đó.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Nội dung hướng dẫn phân biệt archive với snapshot backup, thiết kế repository, sao lưu index và metadata, khôi phục an toàn, kiểm tra tính toàn vẹn dữ liệu và vận hành quy trình backup/restore trên Kubernetes.

## 1. Archive, backup và restore khác nhau như thế nào?

| Khái niệm | Mục tiêu | Dạng dữ liệu | Cách sử dụng |
|---|---|---|---|
| Archive | Giữ dữ liệu cũ theo thời hạn hoặc nhu cầu điều tra dài hạn | Index cũ, snapshot hoặc lớp lưu trữ lạnh | Truy vấn trực tiếp nếu backend hỗ trợ, hoặc restore khi cần |
| Backup | Tạo bản sao có thể phục hồi sau lỗi, xóa nhầm hoặc sự cố cụm | Snapshot trong repository độc lập | Dùng để phục hồi index, dữ liệu và có thể cả metadata |
| Restore | Đưa bản sao trở lại một cluster hoặc môi trường khác | Index được khôi phục từ snapshot | Xác minh rồi đưa vào query path |
| Retention | Quy định thời gian dữ liệu được giữ | Policy theo index, dữ liệu hoặc snapshot | Xóa/hết hạn theo lịch |
| Replication | Duy trì bản sao dữ liệu giữa node hoặc cluster | Replica shard hoặc cơ chế replication | Tăng tính sẵn sàng, không thay thế backup |

Replica shard không phải backup. Nếu người dùng xóa nhầm index, thao tác xóa được replicate sang các replica. Nếu lỗi cấu hình hoặc sự cố làm hỏng dữ liệu, replication có thể truyền cả trạng thái hỏng. Snapshot repository độc lập tạo một điểm phục hồi khác với cụm đang phục vụ.

Archive cũng không mặc định là backup. Một index được rollover sang tier lạnh vẫn có thể bị xóa bởi thao tác quản trị hoặc lỗi cluster. Một snapshot có thể được dùng làm archive, nhưng cần xác định cách truy cập, thời hạn, quyền và quy trình restore. Nếu yêu cầu là tìm trace cũ ngay trên Jaeger UI, cần biết dữ liệu archive có đang nằm trong query path hay phải restore trước.

### 1.1. Ví dụ vòng đời trace

Một chính sách minh họa:

- Index hot chứa trace mới để phục vụ truy vấn thường xuyên.
- Index warm/cold giữ dữ liệu cũ với chi phí thấp hơn nếu backend hỗ trợ tiering.
- Snapshot hằng ngày được ghi vào repository độc lập.
- Snapshot được giữ theo lịch backup riêng.
- Index hoạt động được xóa theo retention sau khi snapshot/archive đáp ứng chính sách.
- Khi cần điều tra lịch sử, restore snapshot vào cluster hoặc index namespace cô lập.

Không coi các khoảng thời gian minh họa là mặc định của Jaeger. Retention index, thời gian giữ snapshot và yêu cầu truy vấn archive cần được thống nhất với service owner, platform, storage và security.

## 2. Jaeger v2 lưu những gì trong Elasticsearch/OpenSearch?

Jaeger nhận span qua OTLP và ghi dữ liệu thông qua storage extension được cấu hình. Với backend Elasticsearch/OpenSearch, dữ liệu trace thường được tổ chức trong các index theo schema và chiến lược đặt tên của Jaeger storage implementation.

Tùy phiên bản Jaeger, storage plugin và cấu hình, các index có thể bao gồm dữ liệu span, service/operation metadata, dependency data hoặc các loại metadata khác. Không giả định tên index hoặc pattern của một phiên bản cũ luôn đúng với deployment hiện tại. Hãy kiểm tra index thực tế trên cluster và tài liệu storage của đúng Jaeger release.

Trước khi backup, xác định:

- Index pattern chứa span.
- Index hoặc metadata cần cho truy vấn service và operation.
- Dependency data nếu được lưu riêng.
- Aliases và data streams nếu deployment sử dụng.
- Index templates và component templates.
- Mappings, analyzers và settings.
- Lifecycle policy như ILM hoặc ISM.
- Cấu hình Jaeger storage/query, index prefix và version.
- Security roles, repository credentials và cấu hình plugin cần thiết.

Snapshot index thường mang theo dữ liệu và metadata index cần thiết như mappings/settings/aliases của index được snapshot. Tuy nhiên, không nên dựa vào snapshot index đơn lẻ để thay thế quản lý cấu hình cluster. Template, lifecycle policy, security configuration, plugin và cấu hình Jaeger cần được quản lý/backup riêng hoặc được đưa vào snapshot cluster state một cách có chủ đích.

### 2.1. Xác định index thực tế

Có thể xem danh sách index bằng API cat indices:

~~~bash
curl -u "$ES_USER:$ES_PASSWORD" \
  "https://es.example.internal:9200/_cat/indices?v&s=index"
~~~

Với OpenSearch, API tương tự:

~~~bash
curl -u "$OS_USER:$OS_PASSWORD" \
  "https://opensearch.example.internal:9200/_cat/indices?v&s=index"
~~~

Trong production, dùng cơ chế xác thực an toàn và TLS verification. Không đưa mật khẩu trực tiếp vào shell history hoặc lưu trong script. Lệnh dùng biến môi trường chỉ minh họa cách gọi API; ưu tiên Secret manager hoặc credential provider của nền tảng.

Để tìm index của Jaeger, lọc theo prefix thực tế do deployment sử dụng. Sau đó đối chiếu với cấu hình Jaeger và các index alias/template. Không xóa hoặc snapshot theo wildcard rộng trước khi xác minh pattern có thể bao gồm index của ứng dụng khác.

### 2.2. Kiểm tra mappings và aliases

Xem mapping:

~~~http
GET /<jaeger-index-pattern>/_mapping
~~~

Xem aliases:

~~~http
GET /_cat/aliases?v
~~~

Xem settings:

~~~http
GET /<jaeger-index-pattern>/_settings
~~~

Các lệnh này giúp xác nhận cấu trúc index và quan hệ alias. Khi phục hồi, mapping và alias phải tương thích với Jaeger storage implementation. Không tự tạo mapping dựa trên một mẫu cũ; schema có thể thay đổi giữa các release.

## 3. Thiết kế snapshot repository

Snapshot là cơ chế backup native của Elasticsearch/OpenSearch. Snapshot repository là nơi backend ghi metadata và các segment snapshot. Backend quản lý tính nhất quán và khả năng incremental; người vận hành không được tự sửa hoặc xóa file bên trong repository.

Các kiểu repository phổ biến tùy sản phẩm và plugin:

- Filesystem repository trên đường dẫn dùng chung được mount tới mọi node cần truy cập.
- S3 hoặc object storage tương thích, khi plugin và quyền truy cập được cấu hình.
- Các repository provider khác được backend và phiên bản triển khai hỗ trợ.

### 3.1. Filesystem repository

Với filesystem repository, đường dẫn phải được cho phép trong cấu hình node và cùng trỏ tới vùng lưu trữ dùng chung. Mọi node có thể tham gia snapshot/restore cần truy cập được repository theo đúng đường dẫn.

Ví dụ cấu hình node:

~~~yaml
path:
  repo:
    - /mnt/es-snapshots
~~~

Sau khi cập nhật cấu hình node theo quy trình cluster, đăng ký repository:

~~~http
PUT /_snapshot/jaeger-backup
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/jaeger",
    "compress": true
  }
}
~~~

Đường dẫn repository phải nằm trong path.repo được cho phép. Với Kubernetes, mount cùng PVC hoặc shared filesystem vào các node theo cách backend hỗ trợ; không dùng filesystem cục bộ của một pod làm repository dùng chung cho nhiều node.

### 3.2. S3/object storage repository

Repository object storage cần plugin tương ứng được cài trên các node, credentials được cung cấp qua cơ chế bảo mật của backend và quyền bucket tối thiểu cần thiết.

Các điểm cần xác nhận:

- Plugin repository đúng sản phẩm và phiên bản.
- Plugin được cài trên tất cả node cần tham gia snapshot/restore.
- Bucket, region, endpoint và encryption settings chính xác.
- Service account/role chỉ có quyền cần thiết.
- TLS và certificate validation được bật.
- Repository có chính sách versioning hoặc immutability nếu yêu cầu.
- Lifecycle của object storage không xóa segment còn được snapshot metadata tham chiếu.

Ví dụ đăng ký repository có thể khác nhau giữa Elasticsearch và OpenSearch, cũng như giữa plugin/provider. Không sao chép cấu hình S3 của một sản phẩm sang sản phẩm kia mà không kiểm tra tài liệu đúng version.

### 3.3. Kiểm tra repository

Sau khi đăng ký:

~~~http
GET /_snapshot/jaeger-backup
POST /_snapshot/jaeger-backup/_verify
~~~

API verify giúp kiểm tra node có thể truy cập repository. Nếu verify thất bại, kiểm tra quyền filesystem, mount, bucket policy, plugin, DNS, TLS và credentials trước khi tạo lịch backup.

Không coi repository đã đăng ký là bằng chứng backup có thể restore. Cần tạo snapshot thử, kiểm tra trạng thái thành công và thực hiện restore test định kỳ.

## 4. Tạo snapshot cho dữ liệu Jaeger

Snapshot có thể chọn index cụ thể hoặc pattern đã xác minh. Một snapshot nên bao gồm toàn bộ index cần để Jaeger query hoạt động nhất quán.

Ví dụ tạo snapshot:

~~~http
PUT /_snapshot/jaeger-backup/jaeger-2026-12-08?wait_for_completion=true
{
  "indices": "jaeger-span-*,jaeger-service-*",
  "ignore_unavailable": false,
  "include_global_state": false
}
~~~

Tên index trong ví dụ chỉ minh họa. Thay bằng pattern thực tế của deployment sau khi kiểm tra danh sách index. Nếu Jaeger lưu dependency hoặc metadata trong index riêng, phải quyết định có đưa chúng vào cùng snapshot hay backup riêng. Không để ignore_unavailable=true che giấu việc một index quan trọng bị thiếu trong lúc backup.

Thuộc tính **include_global_state** điều khiển việc đưa cluster state vào snapshot theo hỗ trợ của backend. Đặt false giúp tránh vô tình khôi phục toàn bộ cluster state vào một cluster đang hoạt động; nhưng khi đó templates, persistent settings và lifecycle policies cần được quản lý riêng. Nếu cần snapshot global state, hiểu rõ tác động restore và chỉ khôi phục cluster state trong kế hoạch được kiểm soát.

### 4.1. Kiểm tra snapshot

Xem snapshot:

~~~http
GET /_snapshot/jaeger-backup/jaeger-2026-12-08
~~~

Xem tất cả snapshot:

~~~http
GET /_snapshot/jaeger-backup/_all
~~~

Kiểm tra trạng thái và shard:

~~~http
GET /_snapshot/jaeger-backup/jaeger-2026-12-08/_status
~~~

Một snapshot hoàn tất cần có trạng thái phù hợp và không có shard failed ngoài dự kiến. Đối chiếu danh sách index trong snapshot với inventory backup. Nếu snapshot thiếu index metadata hoặc dependency cần thiết, ghi nhận đây là backup không đầy đủ cho mục đích phục hồi Jaeger.

### 4.2. Snapshot incremental và repository integrity

Snapshot Elasticsearch/OpenSearch thường tái sử dụng các segment đã có trong repository và chỉ ghi dữ liệu mới hoặc thay đổi cần thiết. Không hiểu incremental là có thể xóa file cũ để tiết kiệm dung lượng. Các snapshot có thể tham chiếu chung dữ liệu trong repository.

Chỉ dùng API quản lý snapshot để xóa snapshot cũ. Không xóa thủ công file segment, metadata hoặc thư mục repository bằng filesystem/object storage console. Xóa file trực tiếp có thể làm hỏng nhiều snapshot còn lại.

### 4.3. Snapshot trong lúc ingest đang hoạt động

Snapshot native được thiết kế để tạo bản sao nhất quán theo cơ chế backend trong khi cluster vẫn phục vụ. Tuy nhiên, snapshot nhiều index không nhất thiết là một transaction nghiệp vụ duy nhất giữa mọi index. Nếu ứng dụng yêu cầu một điểm đồng bộ đặc biệt giữa các loại dữ liệu, cần đánh giá thời điểm snapshot, tạm dừng ghi hoặc chấp nhận sai lệch thời gian nhỏ theo yêu cầu.

Với Jaeger, một trace có thể được ghi vào các index khác nhau theo cấu trúc storage. Khi cần phục hồi điều tra chính xác, backup các index liên quan trong cùng một đợt snapshot và ghi lại timestamp, cluster UUID, Jaeger version cùng index inventory.

## 5. Archive: lưu dữ liệu cũ và cách truy cập

Archive có thể được triển khai theo nhiều cách. Lựa chọn phụ thuộc việc dữ liệu cũ cần truy vấn thường xuyên hay chỉ cần giữ để phục hồi khi có yêu cầu.

### 5.1. Giữ index cũ ở tier chi phí thấp

Nếu backend hỗ trợ data tiers hoặc index lifecycle, có thể chuyển index cũ sang warm/cold tier, giảm replica hoặc tối ưu storage theo khả năng của sản phẩm. Jaeger query vẫn có thể truy cập nếu index còn được mở và backend hỗ trợ tier đó.

Cần kiểm tra:

- Tier có hỗ trợ workload truy vấn Jaeger không.
- Latency truy vấn tăng bao nhiêu.
- Snapshot/restore có cần thiết trước khi chuyển tier.
- Index alias và lifecycle policy có tiếp tục đúng.
- Tài nguyên query có đủ khi nhiều người truy vấn trace cũ.

Không giả định Elasticsearch và OpenSearch có cùng tier feature, license hoặc cấu hình. Kiểm tra tài liệu versioned và tính năng được bật trong cluster.

### 5.2. Snapshot archive

Có thể tạo snapshot theo tháng hoặc theo đợt release, sau đó xóa index khỏi hot cluster theo retention. Snapshot vẫn nằm trong repository để phục hồi khi cần.

Ưu điểm là chi phí vận hành hot cluster thấp hơn và snapshot có thể giữ lâu hơn primary index. Nhược điểm là trace không còn truy vấn trực tiếp trong Jaeger UI cho tới khi restore vào một cluster mà Query service có thể đọc.

Snapshot archive cần metadata đi kèm: thời gian dữ liệu, index pattern, Jaeger version, backend version, schema/mapping, snapshot ID và quy trình restore. Nếu không biết snapshot nào chứa khoảng thời gian cần tìm, việc phục hồi sẽ chậm.

### 5.3. Searchable snapshot hoặc searchable archive

Một số sản phẩm/backend cung cấp khả năng truy vấn snapshot hoặc dữ liệu ở cold tier mà không restore toàn bộ về hot storage. Khả năng này phụ thuộc edition, plugin, backend version và cấu hình cluster. Không giả định mọi OpenSearch hoặc Elasticsearch deployment đều có cùng chức năng.

Nếu chọn searchable archive, kiểm tra chi phí truy vấn, latency, concurrency, cache, license và hành vi khi repository không sẵn sàng. Thử tìm trace thực tế bằng Jaeger Query trước khi coi đây là đường truy cập archive đã hoàn chỉnh.

### 5.4. Archive phải có retention riêng

Snapshot archive cũng chiếm dung lượng và có thể chứa dữ liệu nhạy cảm. Định nghĩa thời gian giữ, quyền truy cập, encryption, immutability và quy trình xóa riêng. Xóa index trong hot cluster không đồng nghĩa dữ liệu đã được xóa khỏi snapshot repository.

## 6. Restore snapshot an toàn

Restore là thao tác có thể tạo hoặc ghi đè index. Trước khi thực hiện, xác định cluster đích, index đang tồn tại, aliases, templates, version compatibility và ảnh hưởng tới Jaeger query.

Quy trình an toàn thường là:

1. Chọn snapshot và xác minh trạng thái thành công.
2. Kiểm tra snapshot chứa các index cần thiết.
3. Kiểm tra tương thích phiên bản source/target.
4. Restore vào cluster hoặc index namespace cô lập nếu có thể.
5. Xác minh mappings, settings, document counts và aliases.
6. Kiểm tra Jaeger Query đọc được dữ liệu.
7. Chuyển traffic hoặc alias theo kế hoạch.
8. Theo dõi lỗi query và hiệu năng sau phục hồi.

Không restore trực tiếp lên index đang có dữ liệu mà chưa hiểu overwrite/collision behavior. Nếu index cùng tên đang mở, backend có thể từ chối restore. Không đóng/xóa index đang phục vụ để xử lý lỗi một cách vội vàng.

### 6.1. Restore vào index tên mới

Có thể đổi tên index trong lúc restore để kiểm tra dữ liệu mà không đụng vào index hiện tại:

~~~http
POST /_snapshot/jaeger-backup/jaeger-2026-12-08/_restore
{
  "indices": "jaeger-span-*,jaeger-service-*",
  "include_global_state": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "restored_$1"
}
~~~

Ví dụ trên là minh họa. Cần thay pattern theo index inventory và xác nhận backend version hỗ trợ rename. Index được đổi tên có thể không được Jaeger tự động truy vấn nếu storage configuration đang tìm tên hoặc alias gốc. Dùng chúng để kiểm tra restore, đối chiếu dữ liệu hoặc chuẩn bị cutover có kiểm soát.

### 6.2. Kiểm tra index sau restore

~~~http
GET /_cat/indices/restored_*?v
GET /restored_*/_mapping
GET /_cat/aliases?v
~~~

Đối chiếu:

- Số index được khôi phục.
- Mappings và settings.
- Số document hoặc thống kê shard.
- Timestamp span cũ/mới nhất.
- Alias và index template cần thiết.
- Index không bị read-only hoặc block ngoài dự kiến.

Document count có thể khác nếu snapshot chứa index đang được ghi trong lúc snapshot diễn ra hoặc dữ liệu được xử lý theo cách khác nhau. Hãy so sánh theo snapshot metadata và kỳ vọng của backend thay vì chỉ dựa vào một con số tổng.

### 6.3. Restore với tên gốc

Nếu cần đưa index về query path Jaeger, có thể restore với tên gốc trong cluster cô lập hoặc sau khi index xung đột đã được xử lý theo kế hoạch. Không xóa index đang hoạt động chỉ để tạo chỗ trống nếu chưa có backup và xác nhận owner.

Nếu dùng alias, cần xác minh Jaeger storage implementation truy vấn qua alias nào và index naming convention ra sao. Chỉ chuyển alias sau khi dữ liệu mới đã được xác minh và có kế hoạch rollback.

### 6.4. Restore global state có kiểm soát

Snapshot có thể chứa global state nếu được tạo với tùy chọn tương ứng. Restore global state có thể ảnh hưởng templates, persistent settings hoặc cấu hình cluster khác tùy backend và phiên bản.

Không khôi phục global state từ một cluster cũ vào cluster production đang chứa workload khác mà không review. Trong nhiều trường hợp, khôi phục index data và quản lý templates/policies bằng infrastructure-as-code sẽ an toàn hơn. Nếu cần global state, restore vào cluster mới hoặc thực hiện theo quy trình migration riêng.

## 7. Tương thích phiên bản và schema Jaeger

Backup có giá trị khi có thể restore bằng một backend tương thích và Jaeger có thể đọc schema được phục hồi. Cần quản lý đồng thời:

- Jaeger version và storage extension.
- Elasticsearch hoặc OpenSearch version.
- Index mappings và templates.
- Plugin/repository version.
- Index naming/prefix.
- Alias và lifecycle policy.
- Query configuration và storage credentials.

### 7.1. Không nâng cấp backend tùy tiện

Không giả định snapshot được tạo bởi một phiên bản Elasticsearch có thể restore vào mọi phiên bản khác, hoặc snapshot OpenSearch có thể dùng trực tiếp với Elasticsearch. Hai sản phẩm có nguồn gốc chung nhưng không tương thích snapshot format một cách tổng quát.

Kiểm tra upgrade/restore compatibility matrix của đúng sản phẩm và phiên bản. Thực hiện thử restore vào cluster cô lập trước khi nâng cấp production.

### 7.2. Jaeger schema và index templates

Jaeger storage schema có thể thay đổi giữa release. Khi nâng cấp Jaeger, storage initialization hoặc migration có thể yêu cầu templates/mappings mới. Một snapshot dữ liệu cũ không tự cập nhật schema sang phiên bản Jaeger mới.

Trước khi restore snapshot cũ:

1. Ghi nhận Jaeger version tạo dữ liệu.
2. Xác định backend version và schema/index template tại thời điểm snapshot.
3. Đọc migration guide của Jaeger target version.
4. Restore vào cluster thử nghiệm.
5. Áp dụng migration hoặc template theo tài liệu.
6. Chạy Jaeger Query và kiểm tra trace cũ.
7. Chỉ cutover sau khi xác minh.

Không sửa mapping thủ công trên index đã có dữ liệu nếu chưa hiểu yêu cầu migration và khả năng reindex. Thay đổi mapping sai có thể làm query thất bại hoặc không thể đảo ngược dễ dàng.

### 7.3. Reindex không thay thế restore

Reindex có thể chuyển document từ index này sang index khác, đổi tên hoặc chuẩn hóa dữ liệu. Nhưng nó không tự mang theo toàn bộ snapshot metadata, template, alias, lifecycle policy hoặc cấu hình Jaeger.

Dùng reindex khi có kế hoạch chuyển đổi schema hoặc index, sau khi đã restore dữ liệu vào nguồn. Kiểm tra field type, analyzer, timestamp và số document. Nếu cần chuyển giữa Elasticsearch và OpenSearch, sử dụng quy trình migration được sản phẩm hỗ trợ thay vì coi snapshot repository là định dạng trao đổi chung.

## 8. Backup repository và bảo mật

Snapshot repository có thể chứa toàn bộ trace, bao gồm service metadata, exception và attributes. Nếu instrumentation thu thập dữ liệu nhạy cảm, snapshot cũng mang dữ liệu đó.

Các yêu cầu nên áp dụng:

- Mã hóa kết nối giữa backend và repository.
- Mã hóa object hoặc volume theo khả năng storage.
- Dùng role/service account riêng cho snapshot.
- Cấp quyền tối thiểu cho create/list/restore/delete snapshot theo trách nhiệm.
- Tách quyền xóa repository khỏi quyền tạo snapshot nếu nền tảng hỗ trợ.
- Bật versioning hoặc immutability cho backup quan trọng.
- Giới hạn truy cập repository theo network và identity.
- Không ghi credentials vào Git, Helm values công khai hoặc command history.
- Ghi audit log cho snapshot, restore và deletion.
- Kiểm tra retention của backup và bản sao ở region khác.

Một repository không nên được mount writable cho người dùng hoặc workload không liên quan. Nếu kẻ tấn công có thể xóa cả cluster và repository, backup không còn là lớp bảo vệ độc lập. Cân nhắc tài khoản lưu trữ riêng, quyền write-only/append theo khả năng sản phẩm và bản sao immutable.

## 9. Lịch backup, retention snapshot và RPO/RTO

Backup schedule cần dựa trên mức mất dữ liệu có thể chấp nhận và thời gian phục hồi mong muốn.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để dịch vụ hoặc khả năng truy vấn được phục hồi.

Ví dụ, snapshot mỗi 6 giờ có thể tạo RPO lý thuyết gần 6 giờ nếu snapshot cuối thành công; RPO thực tế còn phụ thuộc ingest, snapshot duration và sự cố. Restore 2 TB index có thể mất nhiều giờ; cần đo để biết RTO thay vì suy ra từ tốc độ mạng danh nghĩa.

Một lịch minh họa:

| Loại backup | Tần suất | Thời gian giữ minh họa |
|---|---|---|
| Snapshot ngắn hạn | Mỗi 6 giờ | 7 ngày |
| Snapshot hằng ngày | 1 lần/ngày | 30 ngày |
| Snapshot theo tháng | 1 lần/tháng | Theo policy archive |
| Restore test | Hằng tháng hoặc theo release | Lưu kết quả kiểm chứng |

Đây chỉ là ví dụ thiết kế. Chọn tần suất theo tốc độ ingest, chi phí repository, thời gian điều tra và khả năng phục hồi. Không đặt lịch dày hơn năng lực snapshot/restore hoặc khiến repository tăng vô hạn.

### 9.1. Snapshot lifecycle

Elasticsearch và OpenSearch có cơ chế quản lý vòng đời snapshot tùy sản phẩm/version, chẳng hạn snapshot lifecycle management hoặc snapshot management policies. Dùng API/cơ chế được hỗ trợ để tạo và xóa snapshot theo lịch.

Kiểm tra:

- Policy có chạy đúng lịch.
- Snapshot trước đó đã hoàn tất trước khi tạo bản tiếp theo nếu có giới hạn.
- Snapshot failure được cảnh báo.
- Snapshot retention không xóa bản duy nhất còn có thể restore.
- Repository có đủ dung lượng và không bị object lifecycle xóa segment còn được tham chiếu.
- Snapshot được kiểm tra và restore test định kỳ.

Không dùng lifecycle của object storage để xóa ngẫu nhiên object trong snapshot repository. Backend phải quản lý snapshot deletion để cập nhật metadata và tham chiếu segment đúng cách.

## 10. Backup và restore trên Kubernetes

Khi Jaeger và Elasticsearch/OpenSearch chạy trong Kubernetes, backup repository cần tồn tại độc lập với vòng đời pod.

### 10.1. Cấu hình repository credentials

Với object storage, đặt credentials trong Secret hoặc tích hợp workload identity/service account. Không đưa access key vào ConfigMap hoặc manifest được commit vào repository mã nguồn. Nếu backend hỗ trợ secure settings, dùng cơ chế secure settings và rollout theo tài liệu của sản phẩm.

Với filesystem repository, mount shared storage tới mọi node cần tham gia. Xác nhận quyền UID/GID, mount path nhất quán và volume không bị xóa khi pod restart.

### 10.2. Không sao chép trực tiếp data directory

Không dùng kubectl cp hoặc copy filesystem data directory của node đang chạy như cách backup Elasticsearch/OpenSearch thông thường. Backend quản lý shard, translog, segment và metadata; bản sao file sống có thể không nhất quán.

Dùng snapshot API. Nếu cần backup volume-level, thực hiện theo cơ chế snapshot được database/backend hỗ trợ và kiểm tra yêu cầu consistency, freeze/quiesce, restore order.

### 10.3. Phục hồi sau mất cluster

Một quy trình phục hồi có thể gồm:

1. Dựng cluster Elasticsearch/OpenSearch tương thích.
2. Cài plugin cần thiết và cấu hình repository credentials.
3. Đăng ký repository snapshot.
4. Liệt kê snapshot và chọn bản cuối cùng đã xác minh.
5. Restore index Jaeger và metadata cần thiết.
6. Khôi phục templates, aliases, lifecycle policies và security configuration theo kế hoạch.
7. Cấu hình Jaeger v2 trỏ tới cluster đã phục hồi.
8. Kiểm tra query, trace và service metadata.
9. Mở traffic hoặc chuyển endpoint.
10. Theo dõi lỗi query, latency và ingest sau cutover.

Không cho Jaeger ghi dữ liệu production vào cluster phục hồi trước khi hoàn tất kiểm tra mappings, alias và schema. Nếu cần test restore, giữ cluster ở chế độ cô lập.

## 11. Kiểm chứng backup và restore

Một snapshot có trạng thái SUCCESS không đủ chứng minh toàn bộ quy trình phục hồi hoạt động. Cần thực hiện restore test có lịch.

### 11.1. Kiểm tra trước snapshot

- Repository verify thành công.
- Index inventory đã được lưu.
- Mọi index quan trọng được đưa vào snapshot.
- Không có shard failure ngoài dự kiến.
- Snapshot metadata có thời gian và cluster identity.
- Cấu hình Jaeger/backend tương ứng được version control hoặc lưu an toàn.
- Repository còn dung lượng.

### 11.2. Kiểm tra sau restore

- Index được khôi phục đầy đủ.
- Mappings và settings đúng.
- Aliases và templates phù hợp.
- Jaeger Query đọc được trace.
- Tìm được trace theo TraceId đã biết.
- Service/operation metadata hiển thị đúng.
- Time range cũ được truy vấn đúng.
- Không có lỗi mapping hoặc backend version.
- Thời gian restore đạt RTO mục tiêu.
- Backup repository vẫn còn các snapshot khác có thể dùng.

### 11.3. Đối chiếu dữ liệu

Chọn một số TraceId test có thời điểm khác nhau, gồm trace mới và trace cũ. So sánh:

- Trace có xuất hiện trong cluster nguồn trước snapshot không.
- Trace có xuất hiện sau restore không.
- Span count và service identity có hợp lý không.
- Timestamp và attributes quan trọng có được giữ không.
- Query theo service/operation có hoạt động không.

Nếu chỉ kiểm tra số document, có thể bỏ sót vấn đề mappings hoặc alias khiến Jaeger không truy vấn được. Phải kiểm tra từ Jaeger Query/UI chứ không chỉ từ Elasticsearch/OpenSearch API.

## 12. Troubleshooting archive và snapshot

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Snapshot không tạo được | Repository không truy cập được, plugin thiếu hoặc quyền sai | Kiểm tra verify, plugin, credentials, TLS và mount |
| Snapshot có shard failed | Shard unavailable hoặc node lỗi | Xem snapshot status, cluster health và shard allocation |
| Snapshot quá chậm | Ingest cao, repository chậm, shard lớn hoặc node quá tải | Kiểm tra throughput, shard size, repository và tải cluster |
| Restore báo index đã tồn tại | Tên index xung đột với dữ liệu đang hoạt động | Restore vào tên mới hoặc cluster cô lập |
| Restore thành công nhưng Jaeger không thấy trace | Alias, index prefix, mapping hoặc query config không khớp | Kiểm tra Jaeger storage config, aliases và mappings |
| Trace cũ thiếu sau restore | Snapshot không chứa index liên quan hoặc backup không cùng đợt | Đối chiếu index inventory và snapshot contents |
| Restore khác phiên bản thất bại | Snapshot format hoặc schema không tương thích | Kiểm tra compatibility matrix, dùng cluster trung gian |
| Repository báo corrupt/missing blobs | File bị xóa/sửa ngoài API hoặc storage lỗi | Ngừng thao tác ghi, kiểm tra repository và bản sao khác |
| Snapshot tự biến mất | Lifecycle policy hoặc object lifecycle xóa dữ liệu | Kiểm tra snapshot policy và bucket lifecycle |
| Archive không tìm thấy qua UI | Index đã rời query path hoặc chưa restore | Khôi phục index vào cluster/query path phù hợp |
| Dung lượng repository tăng mãi | Snapshot retention không xóa qua API hoặc policy không chạy | Kiểm tra snapshot lifecycle và trạng thái deletion |
| Jaeger query lỗi sau migration | Template/mapping hoặc Jaeger schema chưa tương thích | Restore thử, áp dụng migration theo tài liệu đúng release |

Khi repository có dấu hiệu lỗi, không tự xóa blob hoặc metadata để “dọn sạch”. Ngừng các thao tác có thể làm thay đổi repository, thu thập log và kiểm tra bản sao độc lập. Việc sửa repository cần theo hướng dẫn backend hoặc hỗ trợ vận hành phù hợp.

## 13. Quy trình thực hành: backup và restore một tập index Jaeger

Thực hiện trong staging hoặc cluster cô lập, dùng dữ liệu thử.

### Bước 1: Ghi lại phiên bản và index inventory

Ghi Jaeger version, Elasticsearch/OpenSearch version, index prefix, danh sách index, mappings, aliases và lifecycle policies.

### Bước 2: Tạo repository

Đăng ký repository filesystem hoặc object storage theo tài liệu backend. Chạy verify và xác nhận tất cả node cần thiết có thể truy cập.

### Bước 3: Tạo snapshot

Chọn tất cả index Jaeger cần cho trace query và metadata. Dùng ignore_unavailable=false để snapshot báo lỗi nếu index dự kiến không tồn tại. Ghi lại snapshot name và timestamp.

### Bước 4: Kiểm tra snapshot

Xem snapshot metadata, index list, shard status và failure count. Chỉ đánh dấu backup hợp lệ khi mọi index cần thiết được snapshot thành công.

### Bước 5: Restore vào cluster cô lập

Dựng backend có phiên bản tương thích, đăng ký cùng repository theo cơ chế được hỗ trợ và restore index với prefix mới để không ghi đè dữ liệu.

### Bước 6: Khôi phục cấu hình cần thiết

Áp dụng template, alias, lifecycle policy, security và Jaeger storage configuration theo kế hoạch. Không restore global state toàn cụm nếu chưa review tác động.

### Bước 7: Kiểm tra bằng Jaeger

Cấu hình Jaeger test query tới cluster phục hồi. Tìm TraceId đã ghi trước snapshot, mở trace và kiểm tra span, service, operation, timestamp.

### Bước 8: Đo thời gian và ghi kết quả

Ghi thời gian snapshot, dung lượng repository, thời gian restore, lỗi phát sinh và kết quả query. So sánh RPO/RTO thực tế với mục tiêu.

### Bước 9: Kiểm tra lifecycle snapshot

Xác minh snapshot vẫn tồn tại theo retention policy và thao tác xóa snapshot cũ qua API quản lý, không xóa file repository thủ công.

## 14. Checklist vận hành

- [ ] Phân biệt archive, backup, restore, retention và replication.
- [ ] Xác định index pattern thực tế mà Jaeger v2 đang sử dụng.
- [ ] Liệt kê span, service, dependency và metadata index cần backup.
- [ ] Ghi lại Jaeger, Elasticsearch/OpenSearch và plugin versions.
- [ ] Có repository snapshot độc lập với cluster nguồn.
- [ ] Repository verify thành công trên các node cần thiết.
- [ ] Credentials được quản lý an toàn và quyền truy cập tối thiểu.
- [ ] Snapshot không bỏ qua index quan trọng ngoài dự kiến.
- [ ] Snapshot status và shard failures được kiểm tra.
- [ ] Không chỉnh sửa repository files trực tiếp.
- [ ] Snapshot retention được quản lý bằng API/cơ chế backend.
- [ ] Backup templates, aliases, lifecycle policies và Jaeger config.
- [ ] Có kế hoạch restore vào cluster cô lập hoặc index namespace mới.
- [ ] Đã kiểm tra mappings, settings, aliases và schema sau restore.
- [ ] Jaeger Query đọc được trace sau khi phục hồi.
- [ ] Có lịch restore test và kết quả được ghi nhận.
- [ ] RPO/RTO được đo bằng thực nghiệm.
- [ ] Archive có đường truy cập và retention riêng.
- [ ] Backup immutable hoặc có bản sao độc lập khi yêu cầu.
- [ ] Có quy trình xử lý repository corruption và rollback.

## Tài liệu tham khảo

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Storage Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Elasticsearch — Snapshot and restore](https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshot-restore.html)
- [Elasticsearch — Register a snapshot repository](https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshots-register-repository.html)
- [Elasticsearch — Snapshot lifecycle management](https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshot-lifecycle-management.html)
- [OpenSearch — Snapshot and restore](https://opensearch.org/docs/latest/tuning-your-cluster/availability-and-recovery/snapshots/)
- [OpenSearch — Snapshot management](https://opensearch.org/docs/latest/tuning-your-cluster/availability-and-recovery/snapshot-restore/)
- [OpenSearch — Index State Management](https://opensearch.org/docs/latest/im-plugin/ism/index/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
