# Diễn tập phục hồi với mục tiêu RPO và RTO

Một bản snapshot chỉ có giá trị vận hành khi đội ngũ có thể khôi phục nó trong thời gian đã cam kết và chứng minh dữ liệu sau phục hồi đáp ứng yêu cầu nghiệp vụ. Vì vậy, chiến lược backup Elasticsearch cần được thiết kế cùng mục tiêu RPO (Recovery Point Objective) và RTO (Recovery Time Objective), sau đó được kiểm chứng bằng các buổi diễn tập phục hồi định kỳ.

RPO trả lời câu hỏi **doanh nghiệp chấp nhận mất tối đa bao nhiêu dữ liệu** khi xảy ra sự cố. RTO trả lời câu hỏi **dịch vụ được phép gián đoạn tối đa bao lâu** trước khi phải hoạt động trở lại. Hai mục tiêu này phụ thuộc vào tần suất snapshot, thời gian snapshot hoàn tất, khả năng truy cập repository, năng lực cluster đích, thời gian phục hồi shard, bước kiểm tra dữ liệu và quy trình chuyển ứng dụng sang cluster phục hồi.

Elasticsearch Snapshot and Restore tạo bản sao dữ liệu ở repository bên ngoài cluster. Snapshot có thể được tạo khi cluster vẫn đang hoạt động và được lưu theo cơ chế tăng dần, nhưng nó không thay thế việc kiểm thử restore. Một cluster có hàng nghìn snapshot thành công vẫn có thể không đáp ứng RTO nếu repository không truy cập được, phiên bản không tương thích, thiếu template, thiếu cấu hình node hoặc đội ngũ chưa từng thực hiện cutover.

## 1. RPO và RTO trong hệ thống Elasticsearch

### 1.1. RPO: giới hạn mất dữ liệu

RPO là khoảng thời gian dữ liệu tối đa mà tổ chức chấp nhận bị mất khi khôi phục về một điểm trước sự cố. Ví dụ, RPO 15 phút nghĩa là sau khi phục hồi, dữ liệu có thể thiếu các thay đổi gần nhất nhưng khoảng mất dữ liệu phải nằm trong giới hạn 15 phút theo cách đo đã thống nhất.

RPO không đồng nghĩa với lịch chạy snapshot. Nếu SLM được cấu hình chạy mỗi 15 phút, điều đó không tự động bảo đảm RPO đúng 15 phút. Snapshot có thời gian bắt đầu và kết thúc; mỗi shard được chụp tại một thời điểm trong khoảng đó. Ngoài ra, snapshot có thể thất bại, hoàn tất chậm, bị đánh dấu partial hoặc chưa được xác nhận là có thể phục hồi. Cần đo điểm dữ liệu mới nhất thực sự có trong snapshot thành công gần nhất.

Nếu dữ liệu được ghi đồng thời vào nhiều index có quan hệ nghiệp vụ, thời điểm capture của từng shard có thể khác nhau. Một snapshot không đại diện cho một thời điểm transaction duy nhất trên toàn cluster. Khi cần tính nhất quán xuyên nhiều index, hãy dùng application checkpoint, tạm dừng luồng ghi trong khoảng capture phù hợp hoặc thiết kế cơ chế replay từ event log/outbox sau khi restore.

### 1.2. RTO: giới hạn gián đoạn dịch vụ

RTO là khoảng thời gian tối đa từ mốc bắt đầu sự cố đã thống nhất đến khi dịch vụ đáp ứng lại tiêu chí hoạt động. Với Elasticsearch, không nên coi thời điểm API `_restore` trả về là thời điểm kết thúc RTO.

Một quy trình phục hồi thường bao gồm:

1. Phát hiện sự cố, xác nhận phạm vi và quyết định kích hoạt DR.
2. Cấp phát hoặc xác nhận cluster đích, node, dung lượng và phiên bản.
3. Kết nối repository, kiểm tra snapshot và quyền truy cập.
4. Restore dữ liệu, chờ primary shard recovery và replica allocation.
5. Khôi phục hoặc xác nhận templates, aliases, pipelines, ILM và feature states cần thiết.
6. Kiểm tra dữ liệu, quyền truy cập, query quan trọng và luồng ghi.
7. Chuyển ứng dụng, DNS, load balancer hoặc endpoint sang cluster phục hồi.
8. Theo dõi sau cutover và xác nhận dịch vụ ổn định.

RTO nên kết thúc khi các luồng nghiệp vụ được chọn đã hoạt động, dữ liệu đạt tiêu chí kiểm tra và nhóm vận hành chấp nhận mở lại traffic. Nếu chỉ đo thời gian shard recovery, RTO sẽ thấp hơn thực tế.

### 1.3. Ví dụ về mục tiêu

Giả sử hệ thống đơn hàng đặt mục tiêu RPO 10 phút và RTO 60 phút:

| Chỉ tiêu | Mục tiêu | Cách xác nhận |
| --- | --- | --- |
| RPO | Không mất quá 10 phút dữ liệu | So sánh watermark/event ID mới nhất trong dữ liệu phục hồi với watermark của nguồn ghi tại thời điểm sự cố |
| RTO | Khôi phục dịch vụ trong 60 phút | Đo từ lúc incident được tuyên bố đến khi kiểm tra đọc/ghi và cutover hoàn tất |
| Snapshot | Có snapshot thành công thường xuyên hơn giới hạn RPO | Theo dõi lịch, thời gian capture, trạng thái và watermark; không chỉ kiểm tra policy tồn tại |
| Restore | Hoàn tất trong ngân sách thời gian còn lại | Đo thời gian cấp cluster, restore, recovery, validation và cutover riêng biệt |

Các con số trên chỉ là ví dụ. Mục tiêu thực tế phải do chủ sở hữu nghiệp vụ, vận hành và bảo mật thống nhất dựa trên mức độ ảnh hưởng của việc mất dữ liệu hoặc gián đoạn dịch vụ.

## 2. Snapshot không giống replica hay bản sao thư mục dữ liệu

Replica giúp cluster tiếp tục phục vụ khi một shard copy hoặc node gặp lỗi. Tuy nhiên, thao tác xóa nhầm, cập nhật sai, lỗi ứng dụng hoặc dữ liệu bị hỏng có thể được ghi nhận và lan sang replica. Replica phục vụ tính sẵn sàng; snapshot phục vụ phục hồi về một trạng thái dữ liệu trước đó.

Snapshot được lưu trong snapshot repository bên ngoài cluster. Elasticsearch sao chép các Lucene segment cần thiết vào repository và tái sử dụng segment bất biến giữa các snapshot, nhờ đó snapshot tiếp theo thường chỉ phải ghi phần dữ liệu mới. Mỗi snapshot vẫn có thể được quản lý như một bản độc lập về mặt logic; xóa một snapshot bằng API sẽ chỉ loại bỏ dữ liệu không còn được snapshot khác tham chiếu.

Không sao chép trực tiếp thư mục data của một node Elasticsearch đang chạy để thay thế Snapshot and Restore. Cách đó không bảo đảm tính nhất quán của shard, cluster state hoặc repository metadata. Hãy dùng Snapshot API hoặc công cụ Snapshot and Restore được hỗ trợ.

### 2.1. Snapshot chứa những gì?

Một snapshot cluster thông thường có thể chứa các index, data stream và cluster state được chọn. Cluster state có thể gồm persistent cluster settings, index templates, ingest pipelines, ILM policies và stored scripts. Snapshot cũng có thể chứa feature states, ví dụ dữ liệu cấu hình nội bộ của Elasticsearch Security, Kibana, Fleet hoặc Watcher, tùy phiên bản và lựa chọn khi tạo snapshot.

Có những thành phần cần backup riêng vì không nằm trong snapshot:

- File cấu hình node như `elasticsearch.yml`, JVM options, keystore và cấu hình logging.
- File cấu hình bảo mật bên ngoài, ví dụ file realm và các file certificate/key do tổ chức quản lý.
- Thông tin đăng ký snapshot repository trên cluster.
- Transient cluster settings.
- Cấu hình hạ tầng như DNS, load balancer, firewall, service account, secret manager và manifest triển khai.

Vì vậy, DR plan cần backup cả snapshot lẫn cấu hình triển khai dưới dạng Infrastructure as Code hoặc kho cấu hình được bảo vệ. Không giả định restore snapshot sẽ tự dựng lại toàn bộ máy chủ và network.

### 2.2. Feature states và system indices

Với Elasticsearch 8 trở lên, system indices và system data streams được backup/restore thông qua feature states. Không thể tùy ý restore system index như một index nghiệp vụ thông thường. Dùng `GET _features` để xem các feature state mà phiên bản đang chạy hỗ trợ.

Feature state `security` có thể chứa dữ liệu hệ thống dùng cho user, role và cấu hình bảo mật lưu trong Elasticsearch. Restore feature state này có thể ghi đè các system indices xác thực hiện tại và khiến thông tin đăng nhập đang dùng không còn hợp lệ. Trước khi restore, cần có phương án break-glass phù hợp: quyền truy cập quản trị ngoài luồng, file realm user tạm thời trên self-managed cluster hoặc quyền truy cập API Console theo khả năng của môi trường managed.

### 2.3. Snapshot chỉ bao gồm index đang mở

Snapshot chỉ backup các index đang mở. Index đã đóng không được đưa vào snapshot và không thể phục hồi dữ liệu của index đó từ snapshot được tạo trong trạng thái đóng. Trước khi thiết kế phạm vi backup, hãy xác định index nào được đóng bởi ILM hoặc thao tác vận hành và kiểm tra snapshot contents để tránh khoảng trống dữ liệu.

## 3. Thiết kế snapshot repository cho DR

Repository phải nằm ngoài cluster đang được bảo vệ. Có thể dùng object storage như S3, Azure Blob hoặc Google Cloud Storage, hoặc shared filesystem được cấu hình đúng cho tất cả node liên quan. Repository cần đáp ứng tính nhất quán, khả năng truy cập đồng thời, dung lượng, bảo mật và độ bền phù hợp với mục tiêu phục hồi.

### 3.1. Ví dụ repository dùng shared filesystem

Ví dụ self-managed cluster dùng filesystem repository. Đường dẫn cần được mount với cùng nội dung trên các node đủ điều kiện và được khai báo trong `path.repo` trên các node cần truy cập repository:

```yaml
# elasticsearch.yml trên các node liên quan
path.repo:
  - /mnt/es-snapshots
```

Sau khi áp dụng cấu hình node-level theo quy trình triển khai, đăng ký repository:

```http
PUT _snapshot/dr_repository
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/orders-prod",
    "compress": true
  }
}
```

Đường dẫn phải nằm bên dưới một trong các thư mục `path.repo` đã khai báo. Ví dụ này chỉ minh họa shared filesystem; với object storage, cần cài đặt/cấu hình repository plugin phù hợp, cấp quyền truy cập qua secure settings hoặc identity của workload và kiểm tra hướng dẫn của deployment.

### 3.2. Không để nhiều cluster cùng ghi một repository

Một repository không nên được nhiều cluster đăng ký với quyền ghi đồng thời. Nếu cluster production và cluster DR cùng cần truy cập một repository, cluster chính được quyền ghi; cluster còn lại đăng ký repository ở chế độ read-only:

```http
PUT _snapshot/dr_repository
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/orders-prod",
    "readonly": true
  }
}
```

Đăng ký lại repository trên cluster DR phải dùng cùng loại và vị trí repository, đồng thời bật `readonly: true`. Điều này tránh nhiều cluster cùng sửa metadata repository và giảm nguy cơ repository bị hỏng.

### 3.3. Xác minh repository

Sau khi đăng ký, Elasticsearch thực hiện kiểm tra repository trên các node liên quan. Có thể chủ động gọi API verify:

```http
POST _snapshot/dr_repository/_verify
```

API này kiểm tra các node có thể truy cập repository. Với storage tương thích S3 API hoặc hệ thống lưu trữ thay thế, cần kiểm tra thêm tính nhất quán và hành vi khi nhiều node truy cập đồng thời. Repository Analysis API có thể thực hiện các thao tác đọc/ghi để đánh giá hành vi và hiệu năng của storage:

```http
POST _snapshot/dr_repository/_analyze
```

Chạy phân tích repository trong môi trường có kế hoạch vì API tạo tải đọc/ghi. Nếu nghi ngờ repository bị hỏng, dừng mọi hoạt động ghi vào repository, chuyển repository sang read-only và làm theo hướng dẫn kiểm tra integrity của phiên bản đang dùng. API `_verify_integrity` có thể đọc lượng lớn metadata/blob và được đánh dấu experimental trong các phiên bản hiện hành; không xem đây là health check nhẹ chạy liên tục.

### 3.4. Bảo vệ repository

- Dùng encryption at rest của storage và TLS khi truyền dữ liệu.
- Cấp quyền tối thiểu cho Elasticsearch nodes để đọc/ghi đúng bucket hoặc path.
- Tách quyền xóa snapshot khỏi quyền tạo snapshot nếu mô hình vận hành cho phép.
- Bật versioning, object lock hoặc immutable retention ở storage khi chính sách yêu cầu chống sửa/xóa.
- Theo dõi dung lượng, lỗi upload, throttling, request rate và thời gian snapshot.
- Không xóa hoặc sửa file blob bên trong repository bằng công cụ filesystem/object storage thông thường.
- Lưu thông tin repository, credential reference và cách khôi phục quyền truy cập trong runbook bảo mật.

## 4. Tự động hóa backup bằng Snapshot Lifecycle Management

Snapshot Lifecycle Management (SLM) tạo snapshot theo lịch và quản lý retention. Policy SLM cần repository đã đăng ký trước. Lịch chạy cần được chọn từ RPO và thời gian snapshot thực tế, còn retention cần đủ để khôi phục cả lỗi được phát hiện muộn.

### 4.1. Tạo policy snapshot dữ liệu thường xuyên

Ví dụ policy tạo snapshot các index đơn hàng và khách hàng mỗi 10 phút, giữ tối đa 7 ngày:

```http
PUT _slm/policy/orders-dr-10m
{
  "schedule": "10m",
  "name": "<orders-dr-{now/d}>",
  "repository": "dr_repository",
  "config": {
    "indices": ["orders-*", "customers-*"],
    "ignore_unavailable": false,
    "include_global_state": false,
    "partial": false
  },
  "retention": {
    "expire_after": "7d",
    "min_count": 4,
    "max_count": 1008
  }
}
```

Với lịch 10 phút, một tuần có tối đa 1008 lần chạy theo lịch nếu không tính lần chạy thủ công. `min_count` giữ lại một số snapshot thành công tối thiểu ngay cả khi chúng đã quá tuổi; `max_count` giới hạn số snapshot thành công được giữ. Đây là ví dụ cho một nhóm dữ liệu, cần điều chỉnh theo dung lượng, chi phí và yêu cầu audit.

`partial: false` yêu cầu snapshot thất bại nếu một hoặc nhiều index được chọn không có đủ primary shard. Cách này giúp tránh coi một snapshot thiếu shard là recovery point hoàn chỉnh. Nếu workload cần tạo partial snapshot để tiếp tục backup phần dữ liệu còn khả dụng, phải ghi nhận rõ trạng thái `PARTIAL` và không đưa nó vào danh sách recovery point đáp ứng RPO cho toàn bộ dữ liệu.

### 4.2. Backup cluster state và feature states

Có thể tạo policy riêng để backup cấu hình nền tảng và các index cần thiết với cluster state:

```http
PUT _slm/policy/platform-state-daily
{
  "schedule": "0 15 1 * * ?",
  "name": "<platform-state-{now/d}>",
  "repository": "dr_repository",
  "config": {
    "indices": "*",
    "ignore_unavailable": false,
    "include_global_state": true,
    "partial": false
  },
  "retention": {
    "expire_after": "90d",
    "min_count": 7,
    "max_count": 90
  }
}
```

Khi `include_global_state` được bật cho snapshot, cluster state và các feature states phù hợp có thể được đưa vào snapshot. Kiểm tra nội dung snapshot và feature states thực tế thay vì chỉ dựa vào cấu hình policy. Nếu tổ chức muốn backup riêng một số feature state, dùng `GET _features` và trường `feature_states` theo tài liệu của phiên bản hiện hành.

### 4.3. Theo dõi SLM

Các API thường dùng để kiểm tra policy và trạng thái SLM:

```http
GET _slm/status
GET _slm/stats
GET _slm/policy/orders-dr-10m
GET _snapshot/dr_repository/*?verbose=false
```

Để chạy policy ngay trong buổi diễn tập:

```http
POST _slm/policy/orders-dr-10m/_execute
```

SLM chạy snapshot ở nền. Sau khi policy được thực thi, kiểm tra snapshot cụ thể, trạng thái `SUCCESS`/`PARTIAL`/`FAILED`, danh sách shard thành công/thất bại và thời gian hoàn tất. Theo dõi SLM history và alert khi policy thất bại liên tiếp hoặc không có snapshot thành công mới trong thời gian vượt ngưỡng.

Retention task chạy theo lịch riêng với lịch tạo snapshot. Đồng bộ thời gian trên các node để tránh retention tính tuổi snapshot sai. Không đặt retention quá ngắn so với thời gian phát hiện sự cố, điều tra và phê duyệt phục hồi.

## 5. Tính RPO từ snapshot và nguồn dữ liệu

### 5.1. Tần suất snapshot chỉ là một thành phần

Để ước lượng RPO, cần xem ít nhất:

- Khoảng cách giữa các lần snapshot theo lịch.
- Thời gian snapshot thực tế từ lúc bắt đầu đến lúc hoàn tất.
- Độ trễ trước khi snapshot được xác nhận `SUCCESS` và có thể truy cập.
- Thời điểm dữ liệu được ghi bền vững vào Elasticsearch.
- Thời điểm capture dữ liệu của từng shard.
- Khả năng replay sự kiện từ CDC, Kafka, transactional outbox hoặc nguồn dữ liệu gốc.

Vì mỗi shard được chụp tại một thời điểm trong khoảng snapshot start/end, không thể dùng thời điểm snapshot hoàn tất làm watermark dữ liệu một cách máy móc. Nếu ứng dụng có event sequence hoặc checkpoint, hãy lưu checkpoint gần nhất mà snapshot đã bao phủ. Đây là cách đo RPO đáng tin cậy hơn chỉ so sánh timestamp file snapshot.

### 5.2. Kết hợp snapshot với event replay

Nếu mục tiêu RPO ngắn hơn mức snapshot có thể đáp ứng, hãy cân nhắc kết hợp snapshot định kỳ với nguồn dữ liệu có thể replay. Ví dụ, snapshot phục hồi index đến checkpoint `orders-offset-890000`, sau đó consumer replay các event tiếp theo từ log bền vững. Cần bảo đảm replay idempotent, có thứ tự hoặc versioning phù hợp và có cách xác định checkpoint chính xác.

Không thể replay an toàn chỉ bằng timestamp nếu event có thể đến trễ, trùng lặp hoặc được xử lý ngoài thứ tự. Nên lưu source offset, event ID hoặc sequence đã commit trong metadata của ứng dụng và đối chiếu với dữ liệu đã restore.

### 5.3. Ví dụ đo RPO

Giả sử snapshot bắt đầu lúc 10:10 và hoàn tất lúc 10:13. Hệ thống gặp sự cố lúc 10:17. Trong buổi diễn tập, đội ngũ xác định watermark cuối cùng có mặt trong dữ liệu phục hồi là 10:12. Khoảng mất dữ liệu đo được là khoảng 5 phút so với thời điểm sự cố.

Nếu mục tiêu RPO là 10 phút, lần diễn tập này đạt mục tiêu. Tuy nhiên, cần lặp lại với tải cao, snapshot chậm, một shard đang recovery và repository có throttling để tìm trường hợp xấu nhất. Một lần đạt RPO không chứng minh mọi lần phục hồi đều đạt.

## 6. Chuẩn bị cluster phục hồi

RTO thường bị đánh giá thấp khi chỉ đo thao tác restore. Một cluster DR có thể cần nhiều thời gian để cấp phát, nhận cấu hình, mount repository và phục hồi replica.

Trước khi diễn tập, chuẩn bị:

- Cluster đích có phiên bản tương thích với snapshot và các index cần restore.
- Đủ dung lượng đĩa, RAM, CPU và network bandwidth cho dữ liệu phục hồi cùng replica.
- Node roles và topology phù hợp; kiểm tra allocation filtering hoặc tier preference có thể chặn shard.
- Repository đã được đăng ký read-only trên cluster DR.
- Credentials, TLS certificates, keystore và cấu hình node được cấp từ nguồn được bảo vệ.
- Index templates cần thiết cho data stream, ingest pipelines, ILM policies, stored scripts và aliases.
- Quyền truy cập của ứng dụng, API key, user và role cần cho luồng kiểm tra.
- Endpoint, DNS, load balancer và quy trình cutover/rollback.
- Nguồn dữ liệu để đối chiếu số lượng document, tổng hợp nghiệp vụ và source checkpoint.

Nếu restore data stream, cluster đích cần có index template phù hợp với data stream. Nếu template không có, data stream có thể không rollover hoặc tạo backing index mới đúng cách.

### 6.1. Kiểm tra tương thích phiên bản

Snapshot chỉ có thể restore khi phiên bản snapshot, cluster đích và phiên bản tạo index tương thích. Không thể restore snapshot vào phiên bản Elasticsearch cũ hơn phiên bản đã tạo snapshot. Khi thiết kế DR cho nâng cấp, phải kiểm tra bảng tương thích chính thức và diễn tập đường phục hồi của chính phiên bản nguồn/đích.

Không giả định snapshot là phương tiện rollback tùy ý sau khi nâng cấp. Nếu cần quay lại phiên bản cũ, phải giữ snapshot phù hợp được tạo trước nâng cấp và cluster đích ở phiên bản tương ứng, đồng thời xác nhận repository vẫn truy cập được.

### 6.2. Cluster state và cấu hình node

Khi restore vào một cluster đang tồn tại, hãy quyết định rõ có restore cluster state hay không. `include_global_state: true` có thể thay thế persistent cluster settings, index templates không phải legacy, ingest pipelines và ILM policies trên cluster đích; legacy templates có quy tắc merge riêng. Điều này có thể làm thay đổi cấu hình của cluster DR đang hoạt động.

Đối với bài diễn tập phục hồi dữ liệu nghiệp vụ trên cluster DR đã được chuẩn bị, thường nên dùng `include_global_state: false`, restore đúng index cần thiết và áp dụng cấu hình qua quy trình IaC. Chỉ restore global state khi kịch bản yêu cầu và đội ngũ hiểu rõ tác động lên cấu hình hiện tại.

## 7. Quy trình restore an toàn

### 7.1. Liệt kê snapshot và xác nhận recovery point

Trên cluster phục hồi, xác nhận repository đã đăng ký và đọc được snapshot:

```http
GET _snapshot
GET _snapshot/dr_repository/*?verbose=true
```

Kiểm tra snapshot name, trạng thái, thời điểm bắt đầu/kết thúc, index/data stream được chứa, shard failures, feature states và metadata checkpoint. Chọn snapshot `SUCCESS` gần nhất đáp ứng phạm vi dữ liệu cần phục hồi. Nếu snapshot là `PARTIAL`, xác định chính xác shard thiếu và quyết định có nguồn phục hồi thay thế hay không.

### 7.2. Restore sang tên mới để kiểm thử

Trong buổi diễn tập, ưu tiên restore sang tên mới để giữ nguyên dữ liệu hiện có trên cluster đích. Ví dụ:

```http
POST _snapshot/dr_repository/orders-dr-snapshot/_restore?wait_for_completion=true
{
  "indices": "orders-*,customers-*",
  "ignore_unavailable": false,
  "include_global_state": false,
  "include_aliases": false,
  "partial": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "drill-$1"
}
```

Request này minh họa restore các index được chọn với prefix `drill-`. Nếu snapshot chứa data stream, rename data stream cũng đổi tên backing indices. Kiểm tra tên đích để tránh xung đột; nếu nhiều tên sau rename bị trùng, restore sẽ thất bại. Với data stream được đổi tên, cần có index template khớp pattern tên mới để data stream tiếp tục rollover và tạo backing index. Vì `include_aliases` đang là `false`, alias trong snapshot không được restore; hãy tạo lại alias cần thiết sau khi kiểm tra index đích.

### 7.3. Restore tại chỗ khi có sự cố thật

Restore trực tiếp về tên index đang tồn tại cần được kiểm soát chặt. Elasticsearch không restore đè một index đang mở. Có thể phải đóng index hiện tại và bảo đảm số primary shard của index đích trùng với index trong snapshot; trong một số tình huống phải xóa index đích trước khi restore.

Nếu xóa index, tạm dừng các luồng ghi có thể tự tạo lại index trong lúc restore. Chỉ nhắm đến tên index đã xác định; tránh lệnh wildcard có khả năng xóa system indices hoặc dữ liệu ngoài phạm vi. Với data stream, cần xử lý đúng data stream và backing indices.

### 7.4. Restore feature state

System indices không được restore như index nghiệp vụ thông thường. Dùng `feature_states` theo API. Ví dụ khôi phục một feature state cụ thể mà không restore cluster state:

```http
POST _snapshot/dr_repository/platform-snapshot/_restore
{
  "indices": "-*",
  "include_global_state": false,
  "feature_states": ["kibana"]
}
```

Ví dụ chỉ minh họa cú pháp và cần điều chỉnh theo feature state được hỗ trợ trong phiên bản thực tế. Với `security`, chuẩn bị quyền truy cập break-glass trước vì dữ liệu xác thực hiện tại có thể bị ghi đè.

## 8. Theo dõi quá trình phục hồi

Restore sử dụng shard recovery. Sau khi primary shards được phục hồi, replica được tạo và phân bổ trên các node đủ điều kiện. Cluster có thể ở trạng thái `yellow` trong lúc replica chưa hoàn tất; trạng thái cuối cùng cần được đánh giá theo topology và tiêu chí sẵn sàng của hệ thống.

Các API hữu ích:

```http
GET _cluster/health?pretty
GET _cat/recovery?v&active_only=true
GET _cat/shards?v
GET _cluster/pending_tasks
GET _nodes/stats/fs,process,jvm
```

Theo dõi:

- Số primary/replica shard đang initializing, recovering, started hoặc unassigned.
- Tỷ lệ recovery hoàn tất và tốc độ truyền dữ liệu.
- Disk free, I/O latency, CPU, heap/GC và network throughput.
- Lỗi allocation, shard failure và pending cluster tasks.
- Node restart, repository throttling hoặc lỗi xác thực storage.

Nếu shard không được phân bổ, dùng allocation explain để tìm nguyên nhân:

```http
POST _cluster/allocation/explain
{
  "index": "drill-orders-2026.11",
  "shard": 0,
  "primary": true
}
```

Ví dụ index/shard phải được thay bằng shard thực tế đang unassigned. Nguyên nhân có thể là thiếu dung lượng, allocation filtering, tier preference, shard limit, node không đủ role hoặc snapshot recovery thất bại.

API restore hoàn tất không có nghĩa dịch vụ đã sẵn sàng. Kiểm tra số shard failed trong response, cluster health, alias, template, quyền truy cập và query nghiệp vụ trước khi cutover.

## 9. Xác minh dữ liệu sau restore

Một buổi diễn tập đạt yêu cầu phải chứng minh dữ liệu phục hồi đúng và ứng dụng có thể dùng được. Không chỉ kiểm tra số lượng shard đã started.

### 9.1. Kiểm tra cấu trúc index

Kiểm tra index, mapping, settings, aliases và data streams:

```http
GET _cat/indices/drill-*?v
GET drill-orders-*/_mapping
GET drill-orders-*/_settings
GET _alias
GET _data_stream/*
```

Đối chiếu các trường quan trọng, analyzer, normalizer, routing, shard count, replica setting, index lifecycle và alias write index. Với data stream, kiểm tra backing indices và template dùng cho rollover. Nếu restore bằng `include_aliases: false`, xác nhận alias đã được tạo lại và trỏ đúng index hoặc data stream trước khi chuyển ứng dụng.

### 9.2. Kiểm tra tính toàn vẹn nghiệp vụ

Chọn các phép kiểm tra có thể lặp lại:

- So sánh document count theo ngày, tenant hoặc trạng thái với nguồn dữ liệu gốc.
- Kiểm tra min/max timestamp và source offset/watermark mới nhất.
- So sánh tổng tiền, số đơn hàng, số khách hàng hoặc các aggregate quan trọng.
- Đọc một tập ID đã biết, xác nhận field bắt buộc và version/sequence hợp lệ.
- Kiểm tra document đã xóa hoặc cập nhật trong giai đoạn gần snapshot có đúng trạng thái không.
- Chạy các query quan trọng có filter, sort, aggregation và pagination giống ứng dụng.

Không dùng `_count` đơn lẻ để kết luận toàn bộ dữ liệu đúng. Hai index có cùng document count vẫn có thể khác nội dung hoặc thiếu những document quan trọng. Cần kiểm tra nhiều chiều và có tập dữ liệu tham chiếu độc lập.

### 9.3. Kiểm tra quyền và luồng ứng dụng

Thực hiện smoke test bằng service account tương đương ứng dụng:

1. Đọc index được cấp quyền.
2. Xác nhận truy cập index ngoài phạm vi bị từ chối.
3. Chạy query nghiệp vụ và kiểm tra response shape.
4. Thực hiện ghi thử vào index kiểm thử hoặc một namespace riêng.
5. Kiểm tra ingest pipeline, alias write target và refresh/read-after-write theo yêu cầu.
6. Xác nhận dashboard, alert, monitoring và log shipper hoạt động.

Không dùng user superuser để chứng minh quyền của ứng dụng đã được khôi phục đúng. Kiểm tra cả positive case và negative case để phát hiện quyền quá rộng.

## 10. Thiết kế buổi diễn tập RPO/RTO

Một buổi diễn tập nên có kịch bản, người điều phối, tiêu chí pass/fail và bằng chứng. Không nên chỉ chạy một lệnh restore rồi ghi nhận thành công.

### 10.1. Kịch bản diễn tập

| Kịch bản | Mục tiêu | Tiêu chí thành công |
| --- | --- | --- |
| Xóa nhầm một index | Khôi phục dữ liệu cụ thể | Restore đúng index, xác minh dữ liệu và alias, đạt RPO/RTO |
| Ghi đè dữ liệu sai | Quay lại trạng thái trước thao tác lỗi | Chọn đúng snapshot, đối chiếu document và xác định phần event cần replay |
| Mất một node hoặc shard copy | Phân biệt HA với DR | Cluster tự phục hồi bằng replica; không restore snapshot nếu còn shard copy hợp lệ |
| Mất toàn bộ cluster | Khôi phục sang cluster mới | Provision, đăng ký repository, restore dữ liệu/feature state và cutover trong RTO |
| Repository không truy cập được | Kiểm tra phụ thuộc storage | Phát hiện lỗi, alert đúng, có phương án repository/credential dự phòng |
| Snapshot partial hoặc thất bại | Kiểm tra recovery point | Không đánh dấu snapshot thiếu shard là backup đầy đủ; chọn recovery point khác hoặc nguồn replay |
| Nâng cấp không thành công | Kiểm tra đường quay lui | Khôi phục snapshot tương thích với phiên bản cluster đích và cấu hình trước nâng cấp |

### 10.2. Chuẩn bị trước buổi diễn tập

- Chọn môi trường cô lập có dung lượng gần với cluster cần bảo vệ.
- Chốt RPO, RTO, phạm vi index, feature states và tiêu chí dữ liệu.
- Chọn snapshot cụ thể và ghi lại trạng thái, thời gian, watermark.
- Xác nhận repository read-only, quyền truy cập và phiên bản tương thích.
- Chuẩn bị template, secret, certificate, endpoint và manifest triển khai.
- Tạo tập ID và aggregate tham chiếu từ nguồn độc lập.
- Phân công người điều phối, người thực hiện, người xác minh nghiệp vụ và người ghi thời gian.
- Chuẩn bị phương án dừng diễn tập nếu thao tác có thể ảnh hưởng production.

### 10.3. Đo thời gian từng giai đoạn

Ghi lại timestamp bắt đầu/kết thúc cho từng bước:

| Giai đoạn | Thời điểm cần ghi |
| --- | --- |
| Detection/declare | Sự cố được xác nhận và DR được kích hoạt |
| Provisioning | Cluster đích sẵn sàng nhận restore |
| Repository access | Repository được đăng ký và snapshot được liệt kê |
| Restore | Restore request bắt đầu và primary shard recovery hoàn tất |
| Replica recovery | Cluster đạt trạng thái shard theo tiêu chí đã chọn |
| Validation | Kiểm tra cấu trúc, dữ liệu, quyền và query hoàn tất |
| Cutover | Ứng dụng chuyển endpoint và smoke test production-like thành công |
| Stable | Hệ thống qua cửa sổ theo dõi ổn định sau cutover |

Tổng RTO là thời gian từ mốc incident đã thống nhất đến mốc service restored. Ghi riêng từng giai đoạn để biết nút thắt nằm ở provisioning, repository, shard recovery, validation hay cutover.

### 10.4. Ví dụ báo cáo kết quả

Giả sử buổi diễn tập đo được:

| Giai đoạn | Thời gian |
| --- | ---: |
| Xác nhận sự cố và quyết định DR | 4 phút |
| Provision cluster đích | 9 phút |
| Kết nối repository và chọn snapshot | 3 phút |
| Restore primary shards | 18 phút |
| Replica recovery | 5 phút |
| Validation và smoke test | 6 phút |
| Cutover và xác nhận ổn định | 4 phút |
| **Tổng** | **49 phút** |

Nếu mục tiêu RTO là 60 phút, lần diễn tập này đạt với biên dự phòng 11 phút. Tuy nhiên, cần lặp lại dưới điều kiện tải và dung lượng khác nhau; không nên dùng một kết quả tốt nhất làm cam kết cho mọi tình huống.

## 11. Runbook phục hồi mẫu

Runbook nên có đủ lệnh, người chịu trách nhiệm, tiêu chí dừng và đường lui. Trình tự dưới đây minh họa phục hồi dữ liệu đơn hàng vào cluster DR.

### Bước 1: Xác nhận sự cố và phạm vi

Ghi lại thời điểm incident, index/data stream bị ảnh hưởng, nguồn ghi, mức độ mất dữ liệu chấp nhận được và người phê duyệt DR. Xác định đây là lỗi shard/node còn có replica hay là sự cố cần snapshot restore.

### Bước 2: Chọn recovery point

Kiểm tra SLM, snapshot status, phạm vi index, feature states, thời điểm capture và watermark. Không chọn snapshot `PARTIAL` nếu shard bị thiếu nằm trong phạm vi bắt buộc mà chưa có phương án bù dữ liệu.

### Bước 3: Chuẩn bị cluster đích

Xác nhận phiên bản tương thích, node roles, disk capacity, network, security, template và endpoint. Nếu khôi phục sang cluster mới, triển khai cấu hình node từ nguồn IaC đã được phê duyệt.

### Bước 4: Đăng ký repository read-only

Đăng ký repository trên cluster DR với `readonly: true`, sau đó gọi `_verify`. Không cho cluster DR ghi vào repository production đang được cluster chính sử dụng.

### Bước 5: Restore dữ liệu

Ưu tiên restore sang prefix riêng trong lần diễn tập. Với sự cố thật, chọn restore tại chỗ hoặc restore sang index mới theo kế hoạch cutover đã được phê duyệt. Luôn chỉ định rõ index/data stream cần phục hồi.

### Bước 6: Theo dõi recovery

Kiểm tra restore response, shard failures, `_cat/recovery`, `_cat/shards`, cluster health và allocation explain. Ghi lại thời gian primary recovery và replica recovery riêng.

### Bước 7: Khôi phục cấu hình ứng dụng

Áp dụng template, pipeline, ILM, alias, credential và role mapping cần thiết. Nếu restore global state hoặc security feature state, tuân thủ quy trình riêng để tránh ghi đè cấu hình hiện hành hoặc mất quyền truy cập.

### Bước 8: Kiểm tra dữ liệu và quyền

Chạy count, aggregate, kiểm tra ID, watermark, query nghiệp vụ, positive/negative authorization test và ghi thử vào namespace kiểm thử.

### Bước 9: Replay dữ liệu sau snapshot

Nếu nguồn event log cho phép, replay các event từ checkpoint đã lưu. Bảo đảm thao tác idempotent, kiểm tra duplicate và xác nhận watermark mới nhất sau replay.

### Bước 10: Cutover

Chuyển endpoint ứng dụng, DNS hoặc load balancer theo quy trình. Theo dõi lỗi kết nối, rejected requests, latency, shard state và log bảo mật. Giữ phương án quay lại endpoint cũ nếu điều kiện cho phép.

### Bước 11: Xác nhận và đóng sự cố

Chủ sở hữu nghiệp vụ xác nhận dữ liệu, vận hành xác nhận cluster ổn định, bảo mật xác nhận quyền truy cập. Ghi RPO/RTO thực tế, snapshot được sử dụng, các sai lệch và hành động tiếp theo.

## 12. Những lỗi phục hồi thường gặp

### Repository không được truy cập trên cluster DR

Kiểm tra quyền storage, network, TLS, credential, `path.repo` đối với filesystem repository và trạng thái read-only. Với shared repository, xác nhận cluster DR không đăng ký quyền ghi cùng cluster production.

### Restore báo index đã tồn tại

Index đang mở có cùng tên sẽ ngăn restore. Trong diễn tập, dùng `rename_pattern`/`rename_replacement`. Trong sự cố thật, dừng luồng ghi liên quan và chỉ đóng/xóa index cụ thể sau khi đã xác nhận kế hoạch phục hồi.

### Data stream không hoạt động sau restore

Kiểm tra index template có `data_stream` phù hợp, backing indices đã được restore và alias/data stream name đúng. Restore một backing index riêng lẻ không tự động thêm nó vào data stream hiện có.

### Snapshot hoặc shard bị thiếu

Kiểm tra snapshot state và shard failures. Nếu snapshot là partial, các shard không có trong snapshot không thể được tái tạo dữ liệu chỉ bằng thao tác restore; chúng có thể được tạo rỗng trong quy trình partial restore. Tìm snapshot khác, replica/source system hoặc event replay để bù.

### Không tương thích phiên bản

Đối chiếu phiên bản snapshot, cluster đích và index creation version. Không restore snapshot vào phiên bản Elasticsearch cũ hơn phiên bản đã tạo snapshot. Chuẩn bị cluster đích đúng phiên bản hoặc thực hiện quy trình nâng cấp/migration được hỗ trợ.

### Restore security feature state làm mất quyền truy cập

Security feature state có thể ghi đè system indices xác thực. Dùng break-glass access đã chuẩn bị, làm theo hướng dẫn restore feature state của phiên bản và xác nhận tài khoản/role sau khi restore. Không thực hiện thử nghiệm này lần đầu trên production.

### RTO vượt mục tiêu dù snapshot thành công

Phân tích từng giai đoạn: provisioning, storage throughput, shard recovery, replica allocation, validation và cutover. Tăng snapshot frequency không giải quyết được RTO nếu bottleneck nằm ở cluster đích thiếu tài nguyên hoặc runbook thủ công quá lâu.

## 13. Cải thiện sau mỗi lần diễn tập

Sau buổi diễn tập, lập báo cáo chênh lệch giữa mục tiêu và kết quả thực tế. Với RPO, xem thời gian snapshot, watermark, độ trễ indexing và khả năng replay. Với RTO, xem thời gian provision, restore, recovery, validation và cutover.

Ưu tiên các cải thiện có tác động đo được:

- Tăng tần suất snapshot hoặc bổ sung event replay nếu RPO chưa đạt.
- Tăng throughput repository/network hoặc chuẩn bị cluster DR nóng hơn nếu restore quá lâu.
- Chuẩn bị trước template, pipeline, role, certificate và endpoint để giảm thao tác thủ công.
- Giảm số shard không cần thiết và thiết kế shard size phù hợp để recovery hiệu quả.
- Tự động hóa kiểm tra dữ liệu, smoke test và đo thời gian từng giai đoạn.
- Cảnh báo snapshot không thành công, SLM policy ngừng chạy, repository không truy cập được và thiếu recovery point mới.
- Tách quyền tạo/xóa snapshot và lưu bản sao immutable để chống hành vi phá hoại.
- Cập nhật runbook sau thay đổi lớn về phiên bản, topology, mapping, data stream hoặc storage.

Diễn tập nên được thực hiện theo chu kỳ do mức độ rủi ro và chính sách tổ chức quyết định, đồng thời lặp lại sau các thay đổi có ảnh hưởng đến backup/restore. Một bài diễn tập chỉ được xem là hoàn tất khi có bằng chứng dữ liệu đúng, dịch vụ hoạt động, RPO/RTO đo được và các vấn đề phát hiện đã có người chịu trách nhiệm xử lý.

## 14. Checklist triển khai và diễn tập

- [ ] RPO và RTO được chủ sở hữu nghiệp vụ phê duyệt và có cách đo cụ thể.
- [ ] Snapshot repository nằm ngoài cluster, có độ bền, dung lượng và quyền truy cập phù hợp.
- [ ] Repository được verify trên các node cần thiết; storage tương thích được kiểm tra định kỳ.
- [ ] Chỉ một cluster có quyền ghi vào repository dùng chung; cluster DR đăng ký read-only.
- [ ] SLM policy có lịch, retention, phạm vi index và xử lý partial rõ ràng.
- [ ] Có snapshot thành công mới nhất trong giới hạn RPO và có alert khi policy thất bại.
- [ ] Snapshot bao gồm index/data stream, cluster state và feature states cần thiết.
- [ ] File cấu hình node, security files, certificates, secrets và hạ tầng được backup riêng.
- [ ] Có cluster DR tương thích phiên bản, đủ disk/CPU/RAM và network throughput.
- [ ] Runbook xác định rõ restore theo prefix, restore tại chỗ, data stream và security feature state.
- [ ] Có source checkpoint/event replay nếu snapshot không đáp ứng RPO yêu cầu.
- [ ] Có kiểm tra dữ liệu nghiệp vụ, quyền truy cập, alias, template, pipeline và luồng ghi.
- [ ] Đã diễn tập ít nhất một kịch bản mất index và một kịch bản mất cluster theo mức độ rủi ro.
- [ ] Đã đo thời gian provision, restore, shard recovery, validation và cutover.
- [ ] Kết quả diễn tập được so sánh với RPO/RTO, có bằng chứng và action owner.

## Tài liệu tham khảo

- [Elastic Docs: Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Elastic Docs: Create, monitor and delete snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/create-snapshots)
- [Elastic Docs: Restore a snapshot](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot)
- [Elastic Docs: Register a snapshot repository](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/register-repository)
- [Elastic API: Snapshot repository verification](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-verify-repository)
- [Elastic API: Snapshot repository analysis](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-repository-analyze)

Một chiến lược DR chỉ đáng tin khi snapshot có thể đọc được, dữ liệu sau restore được xác minh và toàn bộ dịch vụ quay lại hoạt động trong giới hạn đã cam kết. Hãy dùng RPO/RTO làm tiêu chí đo lường cho từng buổi diễn tập, sau đó cải thiện lịch snapshot, repository, năng lực cluster đích và runbook dựa trên kết quả thực tế.
