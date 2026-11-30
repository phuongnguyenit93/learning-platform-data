# Khôi phục index với tên mới hoặc cấu hình phù hợp

Snapshot cho phép khôi phục index Elasticsearch về trạng thái tại thời điểm sao lưu. Trong vận hành, không phải lúc nào cũng nên khôi phục trực tiếp lên tên index cũ. Có thể cần giữ index đang chạy để đối chiếu, khôi phục một bản riêng để điều tra, chuyển dữ liệu sang cluster mới, hoặc điều chỉnh một số cấu hình để phù hợp với tài nguyên của môi trường đích.

Elasticsearch hỗ trợ hai cách xử lý phổ biến:

- **Restore với tên mới:** dùng `rename_pattern` và `rename_replacement` để đổi tên index trong lúc khôi phục. Cách này tránh xung đột tên, cho phép kiểm tra dữ liệu trước khi chuyển alias hoặc đưa index vào sử dụng.
- **Restore với cấu hình được điều chỉnh:** dùng `index_settings` và `ignore_index_settings` để ghi đè hoặc bỏ qua một số index settings từ snapshot. Nếu cần thay đổi mapping, field type hoặc số primary shard, hãy restore rồi reindex sang index được tạo với cấu hình đích.

Quy trình nên giữ snapshot nguồn nguyên vẹn, khôi phục vào tên riêng, kiểm tra dữ liệu và truy vấn, sau đó mới chuyển alias hoặc ứng dụng sang index đã xác minh. Cách làm này tạo một điểm kiểm tra rõ ràng trước khi dữ liệu được đưa trở lại luồng phục vụ.

## 1. Hiểu chính xác thao tác restore

Snapshot là bản sao lưu nhất quán của dữ liệu index và metadata liên quan được Elasticsearch quản lý trong snapshot repository. Khi restore, Elasticsearch tạo lại index từ snapshot và thực hiện shard recovery để đưa các shard vào hoạt động.

Restore không phải thao tác merge document từ snapshot vào index đang tồn tại. Tên index đích phải chưa được sử dụng trong cluster. Nếu index cùng tên đã tồn tại, yêu cầu restore sẽ gặp xung đột; cần chọn tên mới hoặc xử lý index hiện tại theo một kế hoạch có kiểm soát.

Snapshot có thể được khôi phục trên cluster khác nếu cluster đích truy cập được repository và phiên bản Elasticsearch đáp ứng quy tắc tương thích của snapshot. Cần kiểm tra tương thích phiên bản trước khi thực hiện, đặc biệt khi khôi phục qua ranh giới major version. Không nên giả định snapshot tạo bởi phiên bản mới có thể restore ngược về phiên bản cũ.

Khi restore một index, các thành phần quan trọng thường được khôi phục gồm:

- Document và dữ liệu đã commit trong các shard.
- Mapping, analyzer và metadata của index.
- Index settings có trong snapshot, trừ những setting được ghi đè hoặc bỏ qua trong request.
- Alias gắn với index nếu `include_aliases` được bật.

Cluster-wide state là phạm vi riêng. `include_global_state: true` có thể khôi phục metadata cấp cluster như persistent settings, index templates, ingest pipelines, stored scripts và các chính sách liên quan được snapshot hỗ trợ. Khi chỉ cần khôi phục một index vào cluster đang hoạt động, thường nên đặt `include_global_state: false` để tránh tác động không mong muốn đến cấu hình chung.

## 2. Chuẩn bị repository và snapshot

### 2.1. Đảm bảo cluster đích truy cập được repository

Repository là nơi Elasticsearch lưu metadata và các segment snapshot. Cluster đích phải đăng ký repository tương ứng trước khi restore.

Với filesystem repository, đường dẫn phải nằm trong `path.repo` được cấu hình trên tất cả node liên quan. `path.repo` là static node setting; nếu thay đổi cấu hình này, cần thực hiện quy trình cấu hình và restart node theo hướng dẫn vận hành. Các node phải truy cập cùng vùng lưu trữ được chia sẻ.

Ví dụ đăng ký filesystem repository đã được mount tại `/mnt/es-backups`:

```http
PUT /_snapshot/dr_repo
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-backups",
    "compress": true
  }
}
```

Với repository trên S3, Azure, Google Cloud hoặc dịch vụ lưu trữ khác, cần cài plugin tương ứng và cấu hình thông tin xác thực bằng secure settings theo tài liệu của deployment. Không ghi access key, secret hoặc credential trực tiếp vào request mẫu, file mapping hay tài liệu vận hành.

Nếu một repository được cluster nguồn sử dụng để ghi snapshot và cluster đích chỉ cần restore, hãy đăng ký repository trên cluster đích ở chế độ chỉ đọc khi phù hợp. Không để nhiều cluster cùng ghi vào một repository dùng chung. Việc ghi đồng thời từ nhiều cluster có thể làm hỏng metadata repository.

### 2.2. Kiểm tra repository

Sau khi đăng ký, xác minh các node có thể truy cập repository:

```http
POST /_snapshot/dr_repo/_verify
```

Nếu verify lỗi, kiểm tra tên repository, quyền truy cập, mount hoặc bucket, plugin, credential và cấu hình trên từng node. Không bắt đầu restore khi repository chưa được xác minh.

### 2.3. Kiểm tra snapshot cần khôi phục

Đọc metadata snapshot để xác nhận snapshot tồn tại, trạng thái thành công và có chứa index cần dùng:

```http
GET /_snapshot/dr_repo/snap-2026.11.29?verbose=true
```

Kiểm tra các thông tin:

- `state` của snapshot là `SUCCESS`.
- Danh sách `indices` có index cần khôi phục.
- Thời điểm snapshot phù hợp với Recovery Point Objective (RPO) của hệ thống.
- Snapshot được tạo từ phiên bản Elasticsearch tương thích với cluster đích.
- Repository và snapshot không bị xóa hoặc thay đổi trong khi restore.

Không nên dùng snapshot `PARTIAL` cho một lần phục hồi thông thường. Snapshot partial có thể thiếu dữ liệu của một hoặc nhiều primary shard. Chỉ cân nhắc restore partial khi mục tiêu là cứu dữ liệu còn lại và đội vận hành hiểu rõ các shard bị thiếu.

### 2.4. Xác định phạm vi cần restore

Không nhất thiết phải khôi phục toàn bộ snapshot. Có thể chọn một index cụ thể, nhiều index hoặc pattern phù hợp. Với môi trường production, ưu tiên chỉ rõ index cần phục hồi thay vì dùng wildcard rộng.

Ví dụ snapshot chứa:

| Index trong snapshot | Mục đích |
|---|---|
| `orders-2026.11.29` | Dữ liệu đơn hàng cần phục hồi |
| `customers-2026.11.29` | Hồ sơ khách hàng |
| `audit-2026.11.29` | Dữ liệu kiểm toán |

Nếu chỉ cần điều tra đơn hàng, chỉ restore `orders-2026.11.29`. Việc giới hạn phạm vi giảm thời gian recovery, tài nguyên I/O và nguy cơ tác động tới các index khác.

## 3. Restore index với tên mới

### 3.1. Vì sao nên dùng tên mới?

Khôi phục dưới một tên mới hữu ích trong các trường hợp:

- So sánh dữ liệu snapshot với index hiện tại.
- Điều tra sự cố hoặc truy xuất dữ liệu đã bị xóa.
- Thử nghiệm truy vấn và mapping trước khi đưa index trở lại production.
- Khôi phục dữ liệu từ cluster khác vào cluster đang có index cùng tên.
- Chuẩn bị index mới rồi chuyển alias sau khi kiểm tra.

`rename_pattern` là biểu thức chính quy áp dụng cho tên index được restore. `rename_replacement` xác định tên mới. Nếu pattern có capture group, có thể dùng `$1`, `$2`... trong replacement để giữ lại một phần tên cũ.

### 3.2. Ví dụ đổi tên một index

Giả sử snapshot có index `orders-2026.11.29`. Muốn restore thành `restore-orders-2026.11.29`, có thể gọi:

```http
POST /_snapshot/dr_repo/snap-2026.11.29/_restore?wait_for_completion=true
{
  "indices": ["orders-2026.11.29"],
  "ignore_unavailable": false,
  "include_global_state": false,
  "include_aliases": false,
  "rename_pattern": "^orders-(.+)$",
  "rename_replacement": "restore-orders-$1",
  "partial": false
}
```

Trong ví dụ:

- Chỉ index `orders-2026.11.29` được chọn.
- `include_global_state: false` tránh khôi phục cấu hình cấp cluster.
- `include_aliases: false` tránh đưa các alias cũ vào index tạm, giúp chủ động kiểm tra và chuyển alias sau.
- Pattern giữ lại phần ngày ở tên cũ và thêm tiền tố `restore-`.
- `partial: false` yêu cầu khôi phục đầy đủ dữ liệu shard theo snapshot.

`wait_for_completion=true` làm request chờ thao tác restore hoàn tất. Với index lớn hoặc nhiều shard, có thể bỏ tham số này để request trả về sớm rồi theo dõi recovery và trạng thái cluster. Dù chọn cách nào, chỉ tiếp tục bước cutover sau khi xác minh restore hoàn tất.

### 3.3. Đổi tên nhiều index

Nếu cần khôi phục nhiều index với cùng một quy tắc tên, pattern tổng quát có thể thêm tiền tố:

```http
POST /_snapshot/dr_repo/snap-2026.11.29/_restore
{
  "indices": [
    "orders-2026.11.29",
    "customers-2026.11.29"
  ],
  "ignore_unavailable": false,
  "include_global_state": false,
  "include_aliases": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "recovered-$1",
  "partial": false
}
```

Kết quả là `recovered-orders-2026.11.29` và `recovered-customers-2026.11.29`. Trước khi gửi request, hãy kiểm tra các tên đích chưa tồn tại. Nếu một tên đích đã tồn tại, cần chọn tiền tố khác hoặc xử lý xung đột theo kế hoạch riêng.

### 3.4. Trường hợp tên đích đã tồn tại

Elasticsearch không ghi đè index đang tồn tại bằng thao tác restore. Có ba hướng xử lý thường gặp:

1. Chọn tên restore khác để giữ cả index hiện tại và bản phục hồi.
2. Nếu cần khôi phục trực tiếp về tên cũ, xác minh bản hiện tại không còn cần thiết, bảo đảm có snapshot/backup hợp lệ rồi mới xóa index cũ và restore lại.
3. Khôi phục sang tên mới, kiểm tra dữ liệu, rồi chuyển alias để ứng dụng sử dụng index mới.

Hướng thứ ba thường dễ kiểm soát hơn trong hệ thống đang phục vụ traffic. Không xóa index production chỉ để giải quyết lỗi xung đột tên khi chưa có kế hoạch rollback và xác nhận snapshot nguồn có thể restore.

## 4. Điều chỉnh index settings trong lúc restore

Snapshot lưu lại index settings của index nguồn. Cluster đích có thể có số node, tier hoặc tài nguyên khác. Restore API cho phép chỉ định `index_settings` để ghi đè một số setting và `ignore_index_settings` để bỏ qua các setting được liệt kê từ snapshot.

### 4.1. Ví dụ điều chỉnh replica và refresh interval

Giả sử index nguồn có một replica, nhưng môi trường khôi phục chỉ có một node data. Có thể restore với replica bằng 0 và refresh interval dài hơn trong giai đoạn kiểm tra:

```http
POST /_snapshot/dr_repo/snap-2026.11.29/_restore
{
  "indices": ["orders-2026.11.29"],
  "include_global_state": false,
  "include_aliases": false,
  "rename_pattern": "^orders-(.+)$",
  "rename_replacement": "restore-orders-$1",
  "index_settings": {
    "index.number_of_replicas": 0,
    "index.refresh_interval": "30s",
    "index.blocks.write": true
  },
  "partial": false
}
```

Ở đây:

- `index.number_of_replicas: 0` tránh chờ replica trên môi trường một node. Đây là cấu hình phù hợp cho một số môi trường kiểm tra; production cần chọn replica theo yêu cầu availability.
- `index.refresh_interval: 30s` giảm tần suất refresh trong giai đoạn kiểm tra hoặc ingest bổ sung. Hãy đặt lại giá trị vận hành phù hợp trước khi phục vụ truy vấn cần độ mới dữ liệu cao.
- `index.blocks.write: true` khóa ghi vào bản phục hồi trong lúc xác minh để tránh thay đổi dữ liệu ngoài dự kiến.

`index_settings` chỉ điều chỉnh index settings được Elasticsearch cho phép áp dụng trong quá trình restore. Nó không thay đổi mapping hoặc cấu trúc field đã được index trong snapshot.

### 4.2. Bỏ qua setting không phù hợp với cluster đích

Một index có thể mang theo allocation preference từ cluster nguồn. Nếu cluster đích dùng data tier hoặc node attribute khác, có thể bỏ qua setting cũ rồi để cluster đích áp dụng cấu hình allocation phù hợp.

Ví dụ:

```http
POST /_snapshot/dr_repo/snap-2026.11.29/_restore
{
  "indices": ["orders-2026.11.29"],
  "include_global_state": false,
  "rename_pattern": "^orders-(.+)$",
  "rename_replacement": "restore-orders-$1",
  "ignore_index_settings": [
    "index.routing.allocation.include._tier_preference"
  ],
  "partial": false
}
```

`ignore_index_settings` nhận danh sách tên setting cần loại khỏi cấu hình lấy từ snapshot. Hãy dùng đúng tên setting và kiểm tra allocation sau restore. Bỏ qua một setting không tự đảm bảo index sẽ được phân bổ đúng; cluster đích vẫn phải có node, tier và dung lượng phù hợp.

### 4.3. Thay đổi setting sau khi restore

Một số setting động có thể cập nhật sau khi index đã mở. Ví dụ, sau khi kiểm tra xong và chuẩn bị đưa index vào phục vụ:

```http
PUT /restore-orders-2026.11.29/_settings
{
  "index": {
    "blocks": {
      "write": false
    },
    "number_of_replicas": 1,
    "refresh_interval": "1s"
  }
}
```

Ví dụ này gỡ write block, bật một replica và đặt refresh interval về một giây. Chỉ thực hiện khi cluster có đủ node và dung lượng để cấp phát replica. Với hệ thống cần yêu cầu refresh khác, hãy dùng giá trị đã được chuẩn hóa cho workload.

Không phải mọi index setting đều có thể thay đổi sau khi tạo index. Nếu Elasticsearch từ chối thay đổi một setting tĩnh, cần tạo index mới với setting mong muốn rồi reindex dữ liệu sang index đó.

## 5. Khi cần mapping hoặc số primary shard khác

Restore với `index_settings` phù hợp khi chỉ cần điều chỉnh các setting được hỗ trợ. Nếu mục tiêu là thay đổi mapping, analyzer, field type hoặc số primary shard, hãy dùng quy trình restore rồi reindex.

### 5.1. Vì sao phải reindex?

Snapshot chứa dữ liệu đã được index theo mapping và cấu trúc shard ban đầu. Restore không phân tích lại toàn bộ document để tạo inverted index theo mapping mới. Vì vậy:

- Không thể đổi `text` thành `keyword` chỉ bằng `index_settings`.
- Không thể thay analyzer đã dùng để index các term cũ chỉ bằng cách sửa setting.
- Không thể thay số primary shard của index đã tồn tại bằng một setting động.
- Không thể thêm một cấu trúc index mới cho dữ liệu cũ chỉ bằng cách đổi mapping metadata.

Tạo index đích với mapping và settings mong muốn, sau đó dùng `_reindex` để đọc `_source` từ index phục hồi và index lại vào cấu trúc mới.

### 5.2. Ví dụ tạo index mới với số primary shard khác

Giả sử bản phục hồi có một primary shard, nhưng workload đích cần ba primary shard. Tạo index mới trước:

```http
PUT /orders-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "30s"
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "total_amount": {
        "type": "scaled_float",
        "scaling_factor": 100
      }
    }
  }
}
```

Mapping chỉ là ví dụ; index đích phải khai báo đầy đủ các field cần giữ và kiểu dữ liệu tương thích với document nguồn. Nếu cần đổi analyzer hoặc field type, hãy thiết kế mapping đích theo truy vấn thực tế.

### 5.3. Reindex từ index đã phục hồi

Sau khi index đích sẵn sàng:

```http
POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "restore-orders-2026.11.29"
  },
  "dest": {
    "index": "orders-v2"
  }
}
```

Reindex đọc document từ `_source` của index nguồn và index lại vào index đích theo mapping mới. Nếu `_source` bị tắt hoặc đã prune mất field cần thiết, dữ liệu đó không thể được tái tạo đầy đủ bằng `_reindex`; cần lấy lại từ hệ thống nguồn hoặc bản lưu khác.

Với tập dữ liệu lớn, bỏ `wait_for_completion=true` để chạy bất đồng bộ và nhận task ID. Theo dõi task bằng Tasks API, kiểm tra `failures`, `version_conflicts`, số document đã tạo/cập nhật và trạng thái timeout. Reindex có thể tiêu thụ đáng kể CPU, disk I/O và network; điều chỉnh `requests_per_second` hoặc chia batch khi cần giới hạn tải.

### 5.4. Kiểm tra kết quả reindex

Không chỉ kiểm tra task hoàn tất. Hãy so sánh số lượng document, mapping, settings, kết quả truy vấn và các chỉ số nghiệp vụ:

```http
GET /restore-orders-2026.11.29/_count
GET /orders-v2/_count

GET /orders-v2/_mapping
GET /orders-v2/_settings?flat_settings=true

POST /orders-v2/_search
{
  "size": 5,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "created_at": "desc" }
  ]
}
```

Số lượng document bằng nhau là một kiểm tra cần thiết nhưng chưa đủ. Cần kiểm tra các field quan trọng, truy vấn filter, sort, aggregation, phân quyền và dữ liệu ở các khoảng thời gian khác nhau. Nếu reindex có script hoặc transform, cần xác nhận quy tắc chuyển đổi không làm mất dữ liệu.

## 6. Theo dõi quá trình restore và shard recovery

Restore có thể hoàn tất nhanh với index nhỏ nhưng mất nhiều thời gian với index lớn hoặc repository từ xa. Trong lúc restore, theo dõi trạng thái cluster và tiến độ recovery.

Kiểm tra sức khỏe index:

```http
GET /_cluster/health/restore-orders-2026.11.29?pretty
```

Kiểm tra recovery:

```http
GET /_cat/recovery/restore-orders-2026.11.29?v
```

Kiểm tra shard allocation:

```http
GET /_cat/shards/restore-orders-2026.11.29?v
```

Nếu shard chưa được cấp phát, dùng allocation explain để tìm nguyên nhân:

```http
POST /_cluster/allocation/explain
{
  "index": "restore-orders-2026.11.29",
  "shard": 0,
  "primary": true
}
```

Các nguyên nhân thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Repository không truy cập được | Mount, bucket, credential, plugin hoặc quyền truy cập sai | Sửa repository và verify lại |
| Snapshot không có index cần restore | Chọn sai snapshot hoặc index pattern | Đọc metadata snapshot và chọn đúng index |
| Index đích đã tồn tại | Tên restore xung đột | Dùng rename pattern khác hoặc xử lý index hiện tại theo kế hoạch |
| Shard unassigned do thiếu node | Cluster đích thiếu data node hoặc tier phù hợp | Bổ sung node hoặc điều chỉnh allocation phù hợp |
| Shard unassigned do thiếu disk | Watermark ngăn cấp phát shard | Giải phóng hoặc bổ sung dung lượng; không tùy tiện nâng watermark |
| Restore lỗi do version | Phiên bản đích không tương thích với snapshot | Khôi phục qua phiên bản trung gian theo lộ trình hỗ trợ |
| Reindex có failures | Mapping conflict, dữ liệu lỗi hoặc script chuyển đổi | Đọc từng failure, sửa mapping/script rồi chạy lại phần còn thiếu có kiểm soát |
| Cluster yellow | Replica chưa được cấp phát | Kiểm tra số node, replica count và allocation; primary có thể vẫn hoạt động |
| Cluster red | Primary shard chưa hoạt động | Ưu tiên xử lý primary recovery và kiểm tra snapshot/repository |

Không coi request restore trả về thành công là bằng chứng dữ liệu đã sẵn sàng phục vụ. Cần xác nhận primary shard đã active, trạng thái cluster phù hợp với mục tiêu và các kiểm tra dữ liệu đã đạt.

## 7. Xác minh index phục hồi trước khi chuyển traffic

Sau khi restore hoàn tất, kiểm tra theo một checklist nhất quán.

### 7.1. Kiểm tra metadata

```http
GET /_cat/indices/restore-orders-2026.11.29?v&expand_wildcards=all
GET /restore-orders-2026.11.29/_mapping
GET /restore-orders-2026.11.29/_settings?flat_settings=true
GET /restore-orders-2026.11.29/_alias
```

Xác nhận tên index, số primary shard, replica, mapping, analyzer, alias và các setting liên quan. Nếu đã đặt `include_aliases: false`, kết quả alias trống là điều dự kiến; alias sẽ được gắn sau khi kiểm tra.

### 7.2. Kiểm tra số lượng và nội dung

```http
GET /restore-orders-2026.11.29/_count

POST /restore-orders-2026.11.29/_search
{
  "size": 5,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "_id": "asc" }
  ]
}
```

So sánh document count với số liệu tại thời điểm snapshot hoặc báo cáo backup. Lấy mẫu các document quan trọng và kiểm tra những field thiết yếu. Với index chứa dữ liệu nhạy cảm, xác nhận quyền truy cập và chính sách masking ở ứng dụng trước khi cho phép người dùng truy vấn.

### 7.3. Kiểm tra hành vi tìm kiếm

Chạy một tập truy vấn đại diện cho ứng dụng:

- Exact match theo ID hoặc trạng thái.
- Full-text query theo các cụm từ nghiệp vụ.
- Range query theo thời gian hoặc số tiền.
- Sort và aggregation quan trọng.
- Truy vấn theo tenant hoặc quyền truy cập.
- Get document theo ID và các API cần `_source`.

Nếu index được restore vào môi trường có analyzer, plugin hoặc cấu hình khác, kết quả có thể khác kỳ vọng. Kiểm tra các dependency cần thiết và so sánh kết quả với baseline đã lưu.

## 8. Chuyển alias sang index đã khôi phục

Sau khi xác minh, có thể chuyển alias để ứng dụng dùng index mới. Alias cho phép đổi đích truy cập bằng một thao tác atomic mà không cần thay đổi tên index trong code ứng dụng.

Giả sử ứng dụng đang truy cập alias `orders`, hiện trỏ tới index `orders-current`. Bản phục hồi có tên `restore-orders-2026.11.29`. Chuyển alias bằng một request:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "orders-current",
        "alias": "orders"
      }
    },
    {
      "add": {
        "index": "restore-orders-2026.11.29",
        "alias": "orders",
        "is_write_index": true
      }
    }
  ]
}
```

Thao tác alias được thực hiện như một cập nhật cluster state nguyên tử. Ứng dụng nhìn thấy alias trỏ tới index cũ hoặc mới, tránh trạng thái trung gian do hai request rời rạc. Nếu alias cũ có filter, search routing, index routing hoặc các thuộc tính khác, hãy bảo toàn những thuộc tính đó trong action `add`.

Trước khi chuyển alias:

1. Xác nhận index đích đã active và các kiểm tra dữ liệu đã đạt.
2. Chuẩn bị thời điểm cutover và kiểm soát ghi để tránh cập nhật mới chỉ xuất hiện ở index cũ.
3. Nếu index restore đang có `index.blocks.write: true`, gỡ write block khi đã sẵn sàng nhận ghi.
4. Chuyển alias đọc/ghi trong một request atomic; nếu ứng dụng dùng alias đọc và alias ghi riêng, cập nhật cả hai theo cùng một kế hoạch.
5. Kiểm tra alias và thực hiện smoke test qua đúng endpoint mà ứng dụng sử dụng.

Snapshot chỉ phản ánh dữ liệu tại thời điểm tạo. Nếu index cũ tiếp tục nhận ghi sau thời điểm snapshot, những thay đổi đó không tự xuất hiện trong index phục hồi. Cần tạm dừng ghi, replay sự kiện hoặc đồng bộ phần chênh lệch trước khi cutover để tránh mất dữ liệu mới.

Giữ index cũ trong khoảng thời gian rollback theo chính sách. Không xóa index cũ ngay sau khi alias đổi; theo dõi lỗi ứng dụng và kết quả nghiệp vụ trước khi quyết định dọn dẹp.

## 9. Ví dụ quy trình phục hồi hoàn chỉnh

Giả sử cần khôi phục `orders-2026.11.29` từ repository `dr_repo` trên cluster phục hồi. Index hiện tại đang phục vụ ứng dụng qua alias `orders`.

```mermaid
flowchart TD
    A[Đăng ký repository trên cluster đích] --> B[Verify repository]
    B --> C[Kiểm tra snapshot và index]
    C --> D[Restore với tên restore-orders-*]
    D --> E[Theo dõi shard recovery]
    E --> F[Kiểm tra mapping, settings và document]
    F --> G{Có cần đổi mapping hoặc primary shard?}
    G -->|Có| H[Tạo index đích và reindex]
    G -->|Không| I[Chuẩn bị cutover]
    H --> J[Kiểm tra index sau reindex]
    J --> I
    I --> K[Đồng bộ phần ghi sau snapshot]
    K --> L[Chuyển alias atomic]
    L --> M[Smoke test và theo dõi]
```

Trình tự API tối giản cho trường hợp chỉ đổi tên và kiểm tra:

```http
POST /_snapshot/dr_repo/_verify

GET /_snapshot/dr_repo/snap-2026.11.29?verbose=true

POST /_snapshot/dr_repo/snap-2026.11.29/_restore
{
  "indices": ["orders-2026.11.29"],
  "include_global_state": false,
  "include_aliases": false,
  "rename_pattern": "^orders-(.+)$",
  "rename_replacement": "restore-orders-$1",
  "partial": false
}

GET /_cluster/health/restore-orders-2026.11.29?wait_for_status=yellow&timeout=10m
GET /_cat/recovery/restore-orders-2026.11.29?v
GET /restore-orders-2026.11.29/_count
GET /restore-orders-2026.11.29/_mapping
GET /restore-orders-2026.11.29/_settings?flat_settings=true
```

Các lệnh trong ví dụ được thực hiện tuần tự; chỉ gọi restore sau khi verify và metadata snapshot hợp lệ. Chỉ chuyển alias sau khi recovery, dữ liệu và smoke test đạt yêu cầu.

## 10. Những sai lầm cần tránh

- **Restore thẳng lên tên đang tồn tại:** Elasticsearch không ghi đè index hiện tại; dùng tên mới hoặc xử lý xung đột theo kế hoạch.
- **Khôi phục global state không cần thiết:** có thể ảnh hưởng templates, persistent settings, ingest pipelines hoặc cấu hình cluster khác.
- **Giữ alias cũ ngoài ý muốn:** alias trong snapshot có thể trùng với alias hiện có; dùng `include_aliases: false` khi muốn kiểm soát cutover thủ công.
- **Dùng `index_settings` để đổi mapping:** setting không thay đổi cấu trúc field hoặc analyzer đã index; cần reindex.
- **Cố đổi số primary shard sau restore:** số primary shard không phải setting có thể thay đổi tùy ý sau khi index đã tạo; tạo index mới và reindex.
- **Bỏ qua snapshot partial hoặc sai phiên bản:** có thể dẫn đến thiếu shard hoặc không tương thích.
- **Cắt traffic ngay khi request restore trả về:** shard recovery có thể vẫn đang diễn ra; cần theo dõi cluster health và recovery.
- **Không đồng bộ ghi sau thời điểm snapshot:** dữ liệu phát sinh sau snapshot có thể mất khi chuyển alias sang bản phục hồi.
- **Cho phép ghi vào index tạm trong khi xác minh:** dữ liệu kiểm thử có thể làm bản phục hồi khác snapshot; cân nhắc write block cho giai đoạn kiểm tra.
- **Dùng chung repository để nhiều cluster cùng ghi:** có thể làm hỏng metadata repository; cluster phục hồi nên dùng repository read-only khi phù hợp.
- **Xóa index cũ quá sớm:** làm mất điểm rollback trước khi xác nhận ứng dụng hoạt động ổn định.

## 11. Bài thực hành

Một ứng dụng đơn hàng có index `orders-v1` và alias `orders`. Snapshot `orders-snap-2026-11-29` được lưu trong repository `dr_repo`. Cluster phục hồi chỉ có hai data node; index nguồn có ba primary shard và hai replica. Nhóm vận hành muốn khôi phục để điều tra trước, sau đó có thể đưa dữ liệu trở lại ứng dụng.

Hãy thực hiện các nhiệm vụ sau trên môi trường lab:

1. Đăng ký repository và chạy verify. Ghi nhận lỗi nếu một node không truy cập được repository.
2. Kiểm tra metadata snapshot, phiên bản tạo snapshot, trạng thái và danh sách index.
3. Restore `orders-v1` thành `restore-orders-v1`, tắt khôi phục alias và global state.
4. Điều chỉnh replica count về mức phù hợp với cluster lab. Đặt write block trong giai đoạn xác minh.
5. Theo dõi cluster health, recovery và allocation explain nếu shard chưa active.
6. So sánh document count, mapping, settings và một số truy vấn nghiệp vụ với dữ liệu kỳ vọng.
7. Tạo `orders-v2` với mapping hoặc số primary shard khác, sau đó reindex từ index phục hồi.
8. Xác minh số document, failures, sort, filter và aggregation của index mới.
9. Chuẩn bị đồng bộ các thay đổi sau snapshot, sau đó chuyển alias `orders` sang index đã xác minh.
10. Thực hiện smoke test và lập kế hoạch rollback về index cũ.

**Câu hỏi tự kiểm tra**

1. Vì sao restore không thể merge dữ liệu snapshot vào index đang tồn tại?
2. `rename_pattern` và `rename_replacement` giải quyết xung đột tên như thế nào?
3. Khi nào nên đặt `include_global_state: false` và `include_aliases: false`?
4. Những setting nào có thể điều chỉnh trong restore request, và vì sao mapping cần quy trình reindex riêng?
5. Vì sao không thể đổi primary shard count của index chỉ bằng cách sửa setting sau restore?
6. Điều gì xảy ra nếu index cũ tiếp tục nhận ghi sau thời điểm snapshot nhưng ứng dụng chuyển sang index phục hồi?
7. Vì sao cần kiểm tra shard recovery thay vì chỉ nhìn phản hồi của API restore?
8. Những điều kiện nào cần đạt trước khi chuyển alias production?

## 12. Tài liệu tham khảo

- [Elasticsearch snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore) — khái niệm repository, snapshot, restore và các lưu ý vận hành.
- [Restore a snapshot API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-restore) — `rename_pattern`, `rename_replacement`, `index_settings`, `ignore_index_settings`, alias và global state.
- [Register snapshot repository](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-create-repository) — đăng ký repository và cấu hình repository.
- [Reindex documents](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices) — tạo index đích và chuyển document theo mapping mới.
- [Cluster health API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health) — theo dõi trạng thái shard và cluster.
- [Cluster allocation explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain) — phân tích nguyên nhân shard chưa được cấp phát.
