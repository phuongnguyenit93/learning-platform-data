# Searchable snapshot và điều kiện sử dụng

Searchable snapshot cho phép Elasticsearch tìm kiếm dữ liệu đã được chụp snapshot mà không cần giữ toàn bộ shard dưới dạng index thông thường trên đĩa local. Elasticsearch mount index từ snapshot repository, sau đó phục vụ truy vấn bằng dữ liệu đã cache trên node hoặc đọc thêm các phần cần thiết từ repository.

Cơ chế này phù hợp với dữ liệu lịch sử, ít được truy vấn và gần như chỉ đọc. Nó giúp giảm dung lượng local bằng cách không cần replica shard trong cấu hình mặc định; ở frozen tier, Elasticsearch chỉ cache phần dữ liệu đang được truy cập. Đổi lại, hiệu năng phụ thuộc nhiều hơn vào snapshot repository, cache hit rate, network và mô hình truy vấn.

**Điều kiện quan trọng trước khi thiết kế:** Searchable snapshots yêu cầu Enterprise license trong Elastic Stack hiện hành. Cần có snapshot repository được hỗ trợ và đáng tin cậy; dữ liệu trong repository là bản đầy đủ duy nhất của searchable snapshot. Không được xóa snapshot nguồn hoặc unregister repository khi index còn đang mount.

Bài học thuộc chương **Vòng đời dữ liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Giải thích searchable snapshot và mối quan hệ giữa index, snapshot, repository và local cache.
2. Phân biệt fully mounted và partially mounted.
3. Chọn cold hoặc frozen tier theo yêu cầu truy vấn, dung lượng và chi phí.
4. Xác định các điều kiện về license, repository, read-only và data stream rollover.
5. Tạo ILM policy chuyển index sang searchable snapshot.
6. Mount thủ công snapshot không do ILM quản lý và kiểm tra kết quả.
7. Theo dõi cache, repository, shard recovery và hiệu năng truy vấn.
8. Đánh giá rủi ro backup/restore, retention và rehydrate về index thông thường.

> Ví dụ REST API trong bài theo tài liệu Elasticsearch 8.19/9.x hiện hành. Khả năng và cú pháp có thể khác theo phiên bản, license, Elastic Cloud hay self-managed deployment; kiểm tra tài liệu đúng môi trường trước khi triển khai.

## 1. Searchable snapshot giải quyết vấn đề gì?

Một index thông thường giữ segment dữ liệu trên local storage của data node. Để tăng khả năng chịu lỗi và throughput đọc, index thường có một hoặc nhiều replica. Với dữ liệu lịch sử ít được truy cập, chi phí giữ nhiều bản sao local có thể lớn hơn giá trị của tốc độ truy vấn mà chúng mang lại.

Searchable snapshot thay đổi cách lưu trữ:

- Snapshot repository giữ bản đầy đủ của shard.
- Elasticsearch mount snapshot thành một index có thể tìm kiếm.
- Node dùng local cache để phục vụ dữ liệu đã có sẵn.
- Khi thiếu dữ liệu local, Elasticsearch đọc phần cần thiết từ repository.
- Nếu node hỏng, shard có thể được phân bổ lại và dữ liệu cần thiết được lấy từ repository.

Từ phía ứng dụng, truy vấn vẫn dùng Search API thông thường. Ứng dụng có thể query index searchable snapshot như các index khác, nhưng index này ở chế độ read-only.

### 1.1. So sánh với index thông thường

| Tiêu chí | Index thông thường | Searchable snapshot |
|---|---|---|
| Nguồn dữ liệu đầy đủ | Primary shard và replica trong cluster | Snapshot repository |
| Local storage | Giữ toàn bộ shard data trên mỗi shard copy | Fully mounted giữ bản local; partially mounted chỉ cache working set |
| Replica | Thường dùng để chịu lỗi và tăng throughput | Mặc định không có replica; repository dùng để khôi phục |
| Update document | Có thể index/update/delete theo quyền và trạng thái index | Read-only; cần restore thành regular index nếu muốn sửa |
| Recovery sau node failure | Copy shard từ replica hoặc peer recovery | Đọc dữ liệu từ snapshot repository |
| Độ trễ truy vấn | Chủ yếu phụ thuộc local disk, CPU, cache và shard layout | Phụ thuộc thêm cache miss, repository latency và network |
| Phù hợp | Dữ liệu nóng, thay đổi thường xuyên, SLA thấp | Dữ liệu cũ, ít truy vấn, lưu trữ dài hạn |

Không nên xem searchable snapshot là bản backup thay thế mọi cơ chế backup khác. Nó là một cách mount snapshot để tìm kiếm. Repository phải được bảo vệ và quản lý như nơi lưu bản dữ liệu gốc.

### 1.2. Điều gì được tiết kiệm?

Regular index có primary và replica. Searchable snapshot mặc định không cần replica để phục hồi shard, vì shard data có thể được dựng lại từ repository. Với fully mounted index trên cold tier, điều này có thể giảm gần một nửa local storage so với index thường có một replica.

Partially mounted index trên frozen tier chỉ giữ cache cục bộ có giới hạn. Dung lượng local có thể thấp hơn nhiều so với toàn bộ index, nhưng các lần đọc cache miss phải truy xuất snapshot repository. Elastic mô tả frozen tier có thể mở rộng dung lượng lưu trữ lên đến khoảng 20 lần so với warm tier trong các cấu hình phù hợp; đây là mục tiêu dung lượng, không phải cam kết về tốc độ hoặc tỷ lệ tiết kiệm cho mọi workload.

Không được suy ra rằng tổng chi phí luôn giảm. Phải tính thêm storage repository, request/read operations, network transfer, cache capacity, frozen nodes, license và chi phí truy vấn.

## 2. Điều kiện tiên quyết trước khi sử dụng

Trước khi đưa searchable snapshots vào kiến trúc, xác nhận tất cả điều kiện sau.

### 2.1. License và phiên bản

Searchable snapshots là tính năng yêu cầu **Enterprise license** trong Elastic Stack hiện hành. Hãy xác minh license đang áp dụng cho cluster và tính năng được hỗ trợ trên phiên bản/deployment cụ thể.

Không nhầm việc snapshot/restore thông thường có sẵn với quyền sử dụng searchable snapshots. Hai khả năng có liên quan nhưng điều kiện license không giống nhau.

ILM searchable snapshot action yêu cầu cluster có data tiers. Nếu cluster chỉ dùng node có role `data` chung và không có tier tương ứng, policy không thể tự allocate mounted index theo cold/frozen phase như ví dụ.

Một số khả năng lifecycle mới cho data stream chỉ có trên các phiên bản Stack mới hơn. Ví dụ, tài liệu hiện hành ghi nhận Data stream lifecycle có thể tự chuyển backing index sang partially mounted searchable snapshot với cấu hình `frozen_after` từ Stack 9.5+. Không áp dụng cấu hình này cho phiên bản cũ hơn nếu chưa kiểm tra hỗ trợ.

### 2.2. Snapshot repository

Cần đăng ký snapshot repository được Elasticsearch hỗ trợ và bảo đảm repository đáp ứng yêu cầu nhất quán, khả năng đọc/ghi đồng thời và độ bền dữ liệu.

Các loại repository thường được hỗ trợ gồm:

- AWS S3.
- Google Cloud Storage.
- Azure Blob Storage.
- HDFS.
- Shared filesystem như NFS.
- HTTP/HTTPS repository chỉ đọc.

Một số hệ thống tương thích giao thức như S3-compatible storage có thể dùng được nếu triển khai đúng đầy đủ semantics mà Elasticsearch yêu cầu. Không chỉ dựa vào lời quảng cáo “S3 compatible”; hãy chạy Repository Analysis API và kiểm tra hiệu năng trong tải gần production.

### 2.3. Dữ liệu phải phù hợp với mô hình read-only

Searchable snapshot index là read-only. Hãy dùng nó khi dữ liệu đã hoàn tất ingestion và không còn yêu cầu update document.

Nếu cần sửa dữ liệu lịch sử, bổ sung field, reindex hoặc thay đổi mapping theo cách cần ghi lại dữ liệu, hãy restore snapshot thành một regular index trước. Sau đó xử lý trên index mới theo quy trình migration phù hợp.

### 2.4. Repository phải luôn được bảo vệ

Snapshot repository giữ bản dữ liệu đầy đủ duy nhất của searchable snapshot. Local cache có thể chứa một phần dữ liệu nhưng không phải bản backup hoàn chỉnh.

Vì vậy:

- Không xóa snapshot đang được searchable snapshot sử dụng.
- Không unregister repository khi còn index mount từ repository đó.
- Không cho cluster khác có quyền ghi xóa snapshot nguồn đang được cluster hiện tại sử dụng.
- Không giả định index vẫn an toàn chỉ vì query gần đây còn chạy được từ cache.
- Bảo đảm repository có durability, monitoring, access control và kế hoạch phục hồi riêng.

Nếu snapshot nguồn bị xóa hoặc repository bị hỏng, dữ liệu có thể mất vĩnh viễn khi cache miss, shard relocation hoặc node restart xảy ra.

## 3. Fully mounted và partially mounted

Searchable snapshots có hai mô hình mount chính. Chọn mô hình theo tần suất truy cập, độ trễ chấp nhận được và dung lượng local có thể dành cho cache.

### 3.1. Fully mounted

Fully mounted index cache toàn bộ shard data của snapshot trên local storage trong cluster.

Đặc điểm:

- Elasticsearch sử dụng local data cho phần lớn truy vấn sau khi recovery hoàn tất.
- Hiệu năng truy vấn thường gần với regular index vì ít phải đọc từ repository.
- Trong lúc mount/recovery, query có thể chậm hơn nếu cần dữ liệu chưa được tải về.
- Dữ liệu đã tải về được giữ trên đĩa qua restart.
- Không cần replica mặc định; snapshot repository được dùng để phục hồi shard.
- ILM dùng mô hình này ở hot/cold phase và tên index do ILM mount thường có tiền tố `restored-`.

Fully mounted phù hợp với dữ liệu vẫn cần truy vấn tương đối thường xuyên nhưng không cần tiếp tục ghi, ví dụ log hoặc báo cáo lịch sử cần SLA tốt hơn frozen tier.

### 3.2. Partially mounted

Partially mounted index chỉ giữ một phần dữ liệu đã truy cập gần đây trong shared cache trên local disk. Cache có dung lượng cố định và được chia sẻ giữa các shard partially mounted trên cùng data node.

Đặc điểm:

- Cache hit có thể trả kết quả mà không cần tải dữ liệu mới từ repository.
- Cache miss khiến Elasticsearch fetch phần dữ liệu cần thiết từ repository.
- Dữ liệu vừa fetch được đưa vào cache để truy vấn tương tự sau đó nhanh hơn.
- Các phần ít dùng có thể bị evict để nhường chỗ.
- Shared cache bị xóa khi node restart.
- ILM dùng mô hình này ở frozen phase; index do ILM mount thường có tiền tố `partial-`.

Partially mounted phù hợp với archive rất lớn, hiếm khi truy vấn, và tổ chức có thể chấp nhận latency biến động theo cache hit/miss.

### 3.3. So sánh lựa chọn

| Thuộc tính | Fully mounted | Partially mounted |
|---|---|---|
| Local data | Toàn bộ shard data | Working set gần đây |
| Cache miss | Ít xảy ra sau recovery đầy đủ | Có thể thường xuyên với truy vấn mới |
| Phụ thuộc repository khi query | Thấp hơn | Cao hơn |
| Local disk | Gần với kích thước shard đã mount | Shared cache giới hạn |
| Restart node | Dữ liệu đã tải vẫn được giữ | Shared cache bị xóa |
| Tier điển hình | Cold | Frozen |
| Use case | Archive còn truy vấn định kỳ | Archive rất cũ, truy vấn hiếm |

Không nên chọn frozen chỉ vì muốn giảm local disk. Nếu người dùng truy vấn nhiều mẫu dữ liệu khác nhau, working set có thể vượt shared cache, gây fetch liên tục và làm cả query latency lẫn repository load tăng.

## 4. Chọn data tier theo vòng đời dữ liệu

Elasticsearch có các data tier để phân bổ dữ liệu theo mức độ truy cập. Với time series data, một luồng phổ biến là hot → warm → cold → frozen.

| Tier | Đặc tính dữ liệu | Storage và truy cập | Searchable snapshot |
|---|---|---|---|
| Hot | Mới nhất, ghi nhiều, truy vấn thường xuyên | SSD/local, CPU và I/O cao | Có thể fully mounted nếu policy chọn searchable snapshot ở hot phase, nhưng ít use case hơn |
| Warm | Ít cập nhật, vẫn truy vấn thường xuyên | Hardware tiết kiệm hơn hot; thường vẫn có replica | Thường giữ regular index trước khi archive sâu hơn |
| Cold | Ít truy cập, không thường xuyên cập nhật | Ưu tiên tiết kiệm storage hơn tốc độ | Fully mounted searchable snapshot |
| Frozen | Rất hiếm truy cập, gần như không thay đổi | Local shared cache, repository-backed | Partially mounted searchable snapshot |

Cold tier cũng có thể lưu regular index với replica thay vì searchable snapshot. Cách này không giảm local disk như searchable snapshot nhưng giữ hành vi index thông thường và phù hợp khi dữ liệu vẫn cần update hoặc repository-backed storage không phù hợp.

### 4.1. Khi nào chọn cold?

Chọn cold searchable snapshot nếu:

- Dữ liệu đã hoàn tất ghi và chỉ cần đọc.
- Vẫn có truy vấn lịch sử đều đặn.
- Cần hiệu năng ổn định hơn mô hình cache-on-demand.
- Có thể dành local disk để giữ fully mounted data.
- Muốn giảm chi phí replica nhưng vẫn giữ phần lớn dữ liệu truy vấn local.

### 4.2. Khi nào chọn frozen?

Chọn frozen searchable snapshot nếu:

- Dữ liệu rất cũ và hiếm khi truy vấn.
- Có thể chấp nhận latency cao hơn hoặc không ổn định ở cache miss.
- Dữ liệu lớn hơn nhiều so với local storage có thể cấp.
- Repository có network throughput và latency phù hợp.
- Có thể triển khai dedicated frozen tier và shared cache.

### 4.3. Khi nào không nên dùng?

Không nên dùng searchable snapshot làm tier chính cho:

- Index còn ingest hoặc update thường xuyên.
- Catalog, profile hoặc dữ liệu ứng dụng cần cập nhật liên tục.
- Workload search có SLA rất thấp và lưu lượng truy vấn cao.
- Truy vấn phải đọc phần lớn shard data thường xuyên khiến cache miss nhiều.
- Repository ở xa cluster hoặc chi phí egress/operation cao.
- Dữ liệu không thể chấp nhận read-only hoặc phụ thuộc repository không sẵn sàng.

Nếu cần dữ liệu lịch sử có thể sửa, restore về regular index khi có yêu cầu thay đổi.

## 5. Luồng hoạt động từ snapshot đến truy vấn

Một searchable snapshot trải qua các bước:

1. Index hoàn tất giai đoạn ghi; thường rollover tạo backing index mới để index cũ không còn là write index.
2. Elasticsearch force-merge index trước khi snapshot theo cấu hình mặc định của searchable snapshot action.
3. ILM tạo snapshot trong repository được cấu hình.
4. Elasticsearch mount snapshot thành fully hoặc partially mounted index theo phase.
5. Shard được allocate vào tier phù hợp.
6. Node khôi phục hoặc fetch dữ liệu từ repository vào local storage/cache.
7. Search API đọc local cache khi có dữ liệu; cache miss sẽ fetch thêm từ repository.
8. Nếu node mất, shard được allocate lại và dữ liệu được phục hồi từ repository.

```mermaid
flowchart TD
    A["Hot index: ingest và search"] --> B["Rollover / ngừng ghi"]
    B --> C["Force merge"]
    C --> D["Snapshot vào repository"]
    D --> E{"Chọn mount model"}
    E -->|Cold| F["Fully mounted"]
    E -->|Frozen| G["Partially mounted"]
    F --> H["Local shard data"]
    G --> I["Shared cache"]
    H --> J["Search API"]
    I --> J
    J --> K{"Cache có block cần đọc?"}
    K -->|Có| L["Đọc local"]
    K -->|Không| M["Fetch từ snapshot repository"]
    M --> I
```

Đây là luồng khái niệm. Thực tế ILM quản lý snapshot, mount, allocation và thay thế index trong data stream. Khi dùng ILM, không tự mount lại cùng snapshot bằng API thủ công.

## 6. Chuẩn bị snapshot repository

Searchable snapshot phụ thuộc trực tiếp vào repository. Một repository có thể hoạt động với snapshot nhỏ nhưng gặp lỗi hoặc hiệu năng kém khi nhiều node đồng thời đọc/ghi. Vì vậy, kiểm tra repository là một phần của thiết kế searchable snapshot, không chỉ là bước cấu hình ban đầu.

### 6.1. Đăng ký repository

Cách đăng ký phụ thuộc backend lưu trữ. Với filesystem repository, đường dẫn phải nằm trong `path.repo` trên tất cả node liên quan; với S3/GCS/Azure, cấu hình credential và quyền truy cập theo cơ chế bảo mật tương ứng. Không ghi access key hoặc secret trực tiếp vào request body hay source control.

Sau khi repository được đăng ký, đọc lại cấu hình:

```http
GET _snapshot/archive_repo
```

Tên `archive_repo` trong ví dụ là tên repository do quản trị viên tạo. Hãy xác nhận type, bucket/container/path, region, credential và quyền đọc/ghi khớp môi trường triển khai.

### 6.2. Phân tích repository

Elasticsearch có Repository Analysis API để kiểm tra các hành vi đọc/ghi đồng thời và đo đặc tính hiệu năng của repository:

```http
POST _snapshot/archive_repo/_analyze?blob_count=10&max_blob_size=1mb&timeout=120s
```

Bắt đầu với tham số nhỏ để phát hiện vấn đề cơ bản. Nếu cần đánh giá khả năng chịu tải production, tăng dần kích thước và số thao tác trên môi trường có quy mô node tương tự cluster thật.

Repository Analysis ghi một lượng dữ liệu đáng kể rồi đọc lại. Nó tiêu thụ network bandwidth, storage I/O và dung lượng repository; không chạy tùy tiện trên storage dùng chung đang phục vụ workload nhạy cảm. API này phục vụ kiểm tra exploratory; response và tham số có thể thay đổi theo phiên bản.

### 6.3. Region và network

Đặt cluster và snapshot repository trong cùng cloud region nếu có thể. Mount snapshot từ region khác có thể phát sinh egress charges và độ trễ mạng đáng kể. Nếu cần tìm kiếm dữ liệu giữa nhiều region, cân nhắc nhiều cluster kết hợp cross-cluster search thay vì mount snapshot xuyên region.

Đánh giá:

- Network latency giữa data nodes và repository.
- Băng thông đọc khi nhiều shard cache miss cùng lúc.
- Chi phí request/read và data transfer của storage provider.
- Giới hạn throughput của repository.
- Cách repository xử lý đồng thời từ nhiều node.
- Khả năng phục hồi khi storage provider gián đoạn.

## 7. Tạo ILM policy dùng searchable snapshot

Trong production, cách được khuyến nghị là để Index Lifecycle Management quản lý snapshot và mount. ILM theo dõi tuổi index, rollover và phase; khi index tới phase được cấu hình, action `searchable_snapshot` tạo snapshot rồi mount nó lên data tier tương ứng.

Trước khi gắn policy, repository phải được đăng ký và kiểm tra. Data stream cũng cần rollover để index cũ không còn là write index.

### 7.1. Policy chuyển index sang cold tier

Ví dụ policy cho log time series:

```http
PUT _ilm/policy/logs-cold-searchable-v1
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "1d"
          }
        }
      },
      "cold": {
        "min_age": "30d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "archive_repo"
          }
        }
      },
      "delete": {
        "min_age": "365d",
        "actions": {
          "delete": {
            "delete_searchable_snapshot": false
          }
        }
      }
    }
  }
}
```

Ý nghĩa:

- Hot phase tiếp tục nhận dữ liệu và rollover theo kích thước shard hoặc tuổi.
- Khi index đã đủ tuổi trong policy, cold phase chụp snapshot vào `archive_repo` và mount thành fully mounted searchable snapshot.
- Delete phase xóa index searchable snapshot sau thời hạn retention.
- `delete_searchable_snapshot: false` giữ snapshot nguồn trong repository khi ILM xóa mounted index. Nếu không đặt, delete action mặc định cũng xóa searchable snapshot được tạo bởi policy.

Giá trị `min_age` của các phase trong policy có rollover được tính theo thời điểm rollover của index, không đơn giản là thời điểm tạo index backing index. Hãy tính retention theo mốc tuổi mà ILM sử dụng và xác minh trong Explain API.

Action `searchable_snapshot` mặc định force-merge index về một segment trên mỗi shard trước khi snapshot. Giữ mặc định này trong phần lớn trường hợp; bỏ qua force-merge có thể làm tăng số lần đọc repository và làm truy vấn trên frozen/cold chậm hơn.

### 7.2. Policy chuyển thẳng sang frozen tier

Nếu dữ liệu rất ít được truy vấn và mục tiêu là tiết kiệm local disk, có thể chọn frozen phase làm nơi mount partially mounted index. Ví dụ dưới đây là một policy độc lập chỉ đặt searchable snapshot ở frozen phase:

```http
PUT _ilm/policy/logs-frozen-searchable-v1
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "1d"
          }
        }
      },
      "frozen": {
        "min_age": "90d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "archive_repo"
          }
        }
      }
    }
  }
}
```

Policy này bỏ qua cold tier và chuyển index cũ trực tiếp sang frozen. Chỉ chọn khi SLA tìm kiếm và pattern truy vấn cho phép. Nếu cần cold rồi frozen, hãy thiết kế phase/action theo tài liệu phiên bản đang chạy; không sao chép cùng action vào cả hot và cold phase vì có thể khiến chuyển tier tự động bị lỗi.

### 7.3. Gắn policy vào index template

Với data stream, gắn ILM policy trong index template để backing index mới kế thừa cấu hình:

```http
PUT _index_template/logs-app-template
{
  "index_patterns": ["logs-app-*"],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "logs-cold-searchable-v1"
    },
    "mappings": {
      "properties": {
        "@timestamp": {"type": "date"},
        "message": {"type": "match_only_text"},
        "service.name": {"type": "keyword"},
        "log.level": {"type": "keyword"}
      }
    }
  },
  "priority": 200
}
```

Tên template, pattern và mapping chỉ là ví dụ. Nếu đã có composable index template, hãy thêm lifecycle setting vào đúng template/component template đang được áp dụng; không tạo template mới có priority gây xung đột với template hiện tại.

### 7.4. Theo dõi ILM execution

Kiểm tra trạng thái policy của index:

```http
GET logs-app-*/_ilm/explain
```

Explain API giúp xem phase, action, step hiện tại và thông tin lỗi nếu ILM bị dừng. Nếu index không chuyển sang cold/frozen, kiểm tra:

- Index đã rollover và không còn là write index hay chưa.
- Repository có tồn tại và truy cập được không.
- Node có data tier tương ứng hay không.
- License có hỗ trợ searchable snapshots không.
- ILM có đang chờ snapshot, force merge hoặc allocation hoàn tất không.
- Có action nào bị cấu hình trùng hoặc không tương thích trong policy không.

### 7.5. Data stream lifecycle cho frozen tier

Từ Stack 9.5+, Data stream lifecycle có thể tự chuyển backing index cũ sang partially mounted searchable snapshot bằng thuộc tính `frozen_after`. Cơ chế này khác với ILM policy: DLM dùng default snapshot repository của cluster và tự thực hiện clone, force merge, snapshot, mount rồi thay backing index trong data stream.

Trước khi bật, xác nhận license phù hợp, default snapshot repository đã được đăng ký và data stream có lifecycle cấu hình `frozen_after`. Không áp dụng ví dụ DLM này cho phiên bản cũ hơn 9.5; với các phiên bản đó, dùng ILM searchable snapshot action nếu được hỗ trợ.

## 8. Những ràng buộc quan trọng của ILM và data stream

### 8.1. Không mount write index của data stream

`searchable_snapshot` action không thể chạy trên write index của data stream. Nếu thử chuyển write index hiện tại, action sẽ thất bại.

Dùng rollover ở hot phase để tạo backing index mới. Backing index cũ không còn là write index và có thể đi qua các phase lifecycle sau đó.

### 8.2. Không đặt action ở cả hot và cold một cách máy móc

Tài liệu Elastic cảnh báo không đặt `searchable_snapshot` ở cả hot và cold phase vì có thể khiến index không tự chuyển sang cold tier như mong đợi. Nếu action chạy ở hot phase, các phase sau cũng không thể có `shrink` hoặc `forcemerge` action.

Thiết kế phase theo mount target mong muốn và kiểm tra thứ tự action trước khi áp dụng lên dữ liệu thật.

### 8.3. Thay backing index trong data stream

Khi data stream backing index được thay bằng mounted searchable snapshot, index mới tiếp tục đại diện cho dữ liệu trong stream. Kiểm tra alias, data stream membership, allocation và ILM state sau chuyển đổi.

Đừng thao tác trực tiếp với backing index theo cách bỏ qua lifecycle policy. Khi cần di chuyển hoặc thay đổi tier, hãy dùng ILM hoặc quy trình restore/rehydrate được tài liệu hóa.

### 8.4. Retention của snapshot khác retention của index

ILM `delete` action mặc định xóa cả searchable snapshot nguồn được tạo bởi searchable snapshot action. Đặt `delete_searchable_snapshot: false` nếu cần giữ snapshot sau khi mounted index bị xóa.

Retention này do ILM policy quản lý, không được điều khiển bởi Snapshot Lifecycle Management (SLM) policy. Hãy xác định rõ:

- Thời hạn index còn searchable trong cluster.
- Thời hạn snapshot nguồn được giữ trong repository.
- Khi nào được phép xóa snapshot.
- Quy trình audit và phê duyệt trước khi xóa archive.

## 9. Mount snapshot thủ công

Manual mount phù hợp khi snapshot không do ILM quản lý và bạn cần biến một index trong snapshot thành index có thể tìm kiếm. Nếu snapshot được tạo và quản lý bởi ILM, hãy để ILM mount tự động; gọi Mount API thủ công có thể can thiệp vào lifecycle và gây lỗi quản lý snapshot.

### 9.1. Tạo snapshot của index đã hoàn tất ghi

Ví dụ tạo snapshot cho một index archive:

```http
PUT _snapshot/archive_repo/manual-logs-2026.01.01?wait_for_completion=true
{
  "indices": "logs-2026.01.01",
  "include_global_state": false
}
```

Index nên được đưa về trạng thái không còn ghi trước khi snapshot. Nếu dữ liệu vẫn thay đổi, hãy phối hợp flush, rollover hoặc quy trình snapshot nhất quán phù hợp với ứng dụng.

Nếu snapshot chứa nhiều index nhưng chỉ cần mount một index, Elastic khuyến nghị tạo clone snapshot chỉ chứa index cần tìm kiếm rồi mount clone đó. Việc này giúp quản lý vòng đời snapshot backup độc lập với searchable snapshot. ILM tự xử lý bước clone cần thiết cho snapshot do policy quản lý.

### 9.2. Mount thành searchable snapshot

Mount snapshot bằng Searchable Snapshots API:

```http
POST _snapshot/archive_repo/manual-logs-2026.01.01/_mount?wait_for_completion=true&storage=shared_cache
{
  "index": "logs-2026.01.01",
  "renamed_index": "logs-archive-2026.01.01",
  "index_settings": {
    "index.number_of_replicas": 0
  }
}
```

Tham số **storage** có hai giá trị phổ biến:

- **full_copy**: fully mounted; cache toàn bộ shard data trên local storage.
- **shared_cache**: partially mounted; dùng shared cache và fetch phần thiếu từ repository.

API hỗ trợ **wait_for_completion=true** để chờ thao tác mount hoàn tất. Nếu bỏ tham số này, request có thể trả về trước khi toàn bộ công việc hoàn thành; hãy kiểm tra trạng thái index sau đó.

Mount API yêu cầu index privilege `manage` và cluster privilege `manage`. Không dùng API này để mount snapshot do ILM quản lý.

### 9.3. Xác minh index đã mount

Kiểm tra settings và trạng thái:

```http
GET logs-archive-2026.01.01/_settings?filter_path=*.settings.index.store.snapshot,*.settings.index.number_of_replicas

GET _cat/indices/logs-archive-2026.01.01?v=true

GET logs-archive-2026.01.01/_search
{
  "size": 5,
  "query": {
    "match_all": {}
  }
}
```

Kiểm tra:

- Index tồn tại với tên mong muốn.
- Shard được allocate lên tier/node đúng mount model.
- Search API trả dữ liệu mong đợi.
- Index ở trạng thái read-only.
- Snapshot source và repository vẫn tồn tại, có thể truy cập.

Không thử ghi document để “kiểm tra nhanh” trên index này; searchable snapshot là read-only. Dùng query để xác minh khả năng đọc.

## 10. Shared cache và frozen tier

Partially mounted index cần shared cache trên node có thể nhận shard frozen. Nếu không có dedicated frozen tier, phải cấu hình shared cache rõ ràng trên node phù hợp.

### 10.1. Cấu hình shared cache

Setting chính là **xpack.searchable.snapshot.shared_cache.size**. Setting này là static, cần cấu hình khi khởi động node. Ví dụ:

```yaml
xpack.searchable.snapshot.shared_cache.size: 3TB
```

Một số quy tắc:

- Chỉ cấu hình shared cache trên node có role **data_frozen**.
- Node có shared cache chỉ được dùng một data path.
- Dedicated frozen node không có data role khác được cấu hình mặc định dùng khoảng 90% dung lượng disk cho cache, giữ lại headroom tối đa 100GB.
- Trên node không phải dedicated frozen tier, mặc định shared cache là **0b**; cần đặt giá trị rõ ràng nếu muốn partially mounted index được allocate.
- Dung lượng cache phải được sizing theo working set, không chỉ theo tổng kích thước archive.

Đặt cache quá nhỏ làm cache eviction và repository fetch tăng. Đặt cache quá lớn có thể lấy mất dung lượng cần cho temporary files, recovery và hoạt động khác của node. Theo dõi disk watermark và cache health sau khi triển khai.

### 10.2. Cache behavior

Giả sử một shard có 2 TB dữ liệu nhưng working set của người dùng chỉ thường xuyên đọc khoảng 100 GB. Partially mounted index có thể giữ phần được truy cập gần đây trong shared cache. Khi truy vấn đòi hỏi block chưa có, Elasticsearch tải block từ repository và đưa vào cache. Nếu cache đầy, phần ít dùng bị evict.

Vì vậy, hiệu năng phụ thuộc vào tính lặp lại của truy vấn:

- Truy vấn lặp lại cùng khoảng thời gian có cơ hội cache hit cao.
- Truy vấn ngẫu nhiên trên toàn bộ lịch sử dễ gây cache miss.
- Dashboard chạy đồng thời nhiều khoảng thời gian có thể tạo repository load lớn.
- Node restart làm shared cache mất; thời gian đầu sau restart có thể cần warm cache lại.

Đừng xem cache là bản sao bền vững của snapshot. Repository vẫn là nguồn dữ liệu đầy đủ.

### 10.3. Blob cache và recovery

Elasticsearch còn sử dụng system index **.snapshot-blob-cache** để tăng tốc quá trình khởi động/recovery shard searchable snapshot. Đây là lớp cache bổ sung được Elasticsearch quản lý. Không sửa hoặc xóa index hệ thống này thủ công.

## 11. Truy vấn và ứng dụng đọc searchable snapshot

Từ góc nhìn Search API, truy vấn searchable snapshot gần giống truy vấn regular index:

```http
GET logs-archive-2026.01.01/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "range": {
            "@timestamp": {
              "gte": "2026-01-01T00:00:00Z",
              "lt": "2026-01-02T00:00:00Z"
            }
          }
        },
        {
          "term": {
            "service.name": "checkout"
          }
        }
      ]
    }
  },
  "sort": [
    {"@timestamp": "desc"}
  ]
}
```

Ứng dụng vẫn dùng Query DSL, aggregation, sort, alias và data stream như cách làm việc với index thông thường, tùy theo những khả năng được hỗ trợ cho loại index và phiên bản cụ thể. Tuy nhiên, không được index/update/delete document trên searchable snapshot.

### 11.1. Chọn truy vấn phù hợp với archive

- Luôn giới hạn time range nếu use case cho phép.
- Dùng filter trên field có mapping phù hợp.
- Chỉ trả source fields cần thiết.
- Tránh quét toàn bộ archive cho dashboard chạy liên tục.
- Chia truy vấn lớn thành các khoảng thời gian có thể kiểm soát.
- Dùng Async Search cho truy vấn lịch sử phức tạp hoặc chạy lâu.
- Đo cache hit/miss và repository fetch thay vì chỉ đo query latency tổng.

Một query có thể chạy nhanh khi cache đã warm và chậm hơn nhiều ở lần đầu. Benchmark phải bao gồm cold-cache behavior và truy vấn sau khi node restart.

### 11.2. Index không còn nhận ghi

Searchable snapshot được thiết kế cho dữ liệu read-only. Nếu ứng dụng gửi Index API, Update API hoặc Delete API vào index này, thao tác sẽ thất bại vì index bị khóa ghi.

Nếu có nhu cầu chỉnh sửa một phần archive, không thay đổi trực tiếp snapshot. Hãy restore thành regular index, thực hiện thay đổi và quyết định cách thay thế alias/data stream sau khi xác minh.

## 12. Theo dõi cache, shard và repository

Không nên chỉ dựa vào cluster health. Một cluster có thể vẫn green nhưng frozen search đang chậm do cache miss và repository fetch cao.

### 12.1. Cache statistics

Lấy thống kê shared cache trên các node:

```http
GET _searchable_snapshots/cache/stats
```

API này cung cấp số liệu về cache sử dụng, hit/miss và eviction tùy phiên bản. Dùng để xác định working set có phù hợp dung lượng cache không.

### 12.2. Thống kê theo index

Kiểm tra thống kê searchable snapshot của index:

```http
GET logs-archive-2026.01.01/_searchable_snapshots/stats
```

Kết hợp với node stats, shard allocation, recovery và log để hiểu:

- Bao nhiêu dữ liệu đang được cache local.
- Repository fetch tăng khi nào.
- Cache eviction có tăng liên tục hay không.
- Shard đang recovery/relocation ở node nào.
- Search latency thay đổi ra sao sau mount hoặc restart.

### 12.3. Kiểm tra shard allocation và recovery

Dùng các API quản trị thông thường:

```http
GET _cat/shards/logs-archive-2026.01.01?v=true

GET _cluster/health/logs-archive-2026.01.01

GET logs-archive-2026.01.01/_recovery?active_only=true

GET _cluster/allocation/explain
{
  "index": "logs-archive-2026.01.01",
  "shard": 0,
  "primary": true
}
```

Sau node failure, searchable snapshot shard có thể cần thời gian để allocate lại và khôi phục dữ liệu từ repository. Trong khoảng thời gian đó, cluster health có thể chưa green; một số truy vấn chạm shard đang unavailable có thể lỗi hoặc trả partial results. Đây là hành vi cần đưa vào SLA và runbook.

## 13. Hiệu năng và tổng chi phí

Searchable snapshot giảm một số loại chi phí nhưng thêm phụ thuộc vào repository. Cần đánh giá tổng chi phí và SLA thay vì chỉ so sánh số GB local.

### 13.1. Force merge trước snapshot

Elastic khuyến nghị force-merge index về một segment trên mỗi shard trước khi tạo searchable snapshot. Ít segment hơn giúp giảm số lần đọc metadata và segment từ repository, đặc biệt quan trọng với frozen tier.

ILM searchable snapshot action mặc định thực hiện force merge. Nếu tắt bước này, hãy force-merge index sau khi mọi write đã kết thúc và trước khi snapshot được tạo.

Khi force merge được bật, action mặc định có thể tạo clone không replica rồi force-merge clone trước khi snapshot. Cách này tránh force-merge lặp lại trên replica shards; tùy chọn `force_merge_on_clone` điều khiển bước clone này. Giữ mặc định trừ khi đã đo và hiểu rõ chi phí của phương án khác.

Force merge tốn CPU, I/O và dung lượng tạm. Không chạy hàng loạt force merge trên nhiều index cùng lúc nếu cluster đang chịu tải cao. Hãy theo dõi merge thread pool, disk utilization và thời gian chuyển phase.

### 13.2. Replica và throughput đọc

Searchable snapshot index mặc định có 0 replica. Điều này giúp giảm local storage và vẫn có thể khôi phục shard từ snapshot repository.

Nếu cần throughput đọc cao hơn, có thể tăng replica. Tuy nhiên, replica của searchable snapshot cũng được phục hồi bằng cách copy dữ liệu từ repository, không phải từ primary như regular index. Việc tăng replica làm tăng local storage, repository reads và recovery traffic.

Trong ILM, tùy chọn **replicate_for** có thể tạo một replica trong khoảng thời gian được chỉ định rồi tự bỏ replica. Tùy chọn này chỉ được phép trên searchable snapshot action đầu tiên của policy. Chỉ dùng khi cần tăng khả năng phục vụ query trong giai đoạn đầu sau mount; đánh giá chi phí trước khi bật.

### 13.3. Các yếu tố chi phí cần tính

| Thành phần | Regular index | Searchable snapshot |
|---|---|---|
| Local primary data | Có | Fully mounted: có; partially mounted: working set |
| Local replica data | Thường có | Mặc định không có |
| Snapshot repository storage | Có thể dùng cho backup | Bắt buộc, giữ bản đầy đủ |
| Repository read requests | Chủ yếu lúc snapshot/restore | Có thể phát sinh khi mount, relocation và cache miss |
| Network transfer | Chủ yếu node-to-node | Node-to-repository, đặc biệt ở frozen |
| Cache capacity | Page cache và filesystem cache | Thêm shared cache cho partially mounted |
| License | Theo deployment | Cần Enterprise license |
| Vận hành | Cluster disk/replica/recovery | Thêm repository health, cache hit/miss và snapshot retention |

Searchable snapshots thường tiết kiệm khi dữ liệu rất lớn, query thưa và repository có chi phí đọc hợp lý. Nếu repository có phí request/egress cao hoặc workload truy vấn liên tục cache miss, regular index có thể rẻ hơn.

### 13.4. Benchmark đúng điều kiện

Benchmark ít nhất các kịch bản:

1. Query lần đầu sau mount, khi cache chưa warm.
2. Query lặp lại cùng time range.
3. Query trên time range khác chưa được cache.
4. Query có aggregation hoặc trả nhiều document.
5. Nhiều người dùng truy vấn đồng thời.
6. Node restart rồi chạy lại truy vấn.
7. Shard relocation hoặc recovery trong lúc có query.

Ghi nhận p50/p95/p99 latency, repository throughput, cache hit/miss, eviction, disk utilization, recovery time và chi phí storage/network. Dùng workload giống người dùng thực tế; một truy vấn match_all đơn giản không đại diện cho toàn bộ archive workload.

## 14. Restore searchable snapshot về regular index

Searchable snapshot là read-only. Khi cần update/delete document, chuyển dữ liệu về regular index bằng snapshot restore. Restore tạo index mới; nó không biến đổi mounted index tại chỗ.

### 14.1. Kiểm tra metadata nguồn

Lấy thông tin snapshot nguồn từ mounted index:

```http
GET logs-archive-2026.01.01/_settings?filter_path=**.index.store.snapshot.index_name,**.index.store.snapshot.snapshot_name,**.index.store.snapshot.repository_name,**.index.lifecycle.name,**.index.lifecycle.rollover_alias&expand_wildcards=all
```

Ghi lại:

- Repository name.
- Snapshot name.
- Tên index thực sự nằm trong snapshot, lấy từ **index.store.snapshot.index_name**.
- ILM policy và rollover alias nếu có.
- Alias hiện tại hoặc data stream mà mounted index đang tham gia.

Với snapshot do ILM quản lý, index trong snapshot có thể là bản clone có tiền tố như **fm-clone-** hoặc **dlm-clone-**. Dùng chính xác tên trả về trong settings; đừng đoán từ tên mounted index.

### 14.2. Restore thành regular index mới

Ví dụ sau dùng giá trị minh họa. Thay repository, snapshot, source index và destination name bằng giá trị đã đọc từ settings:

```http
POST /_snapshot/archive_repo/manual-logs-2026.01.01/_restore
{
  "indices": "logs-2026.01.01",
  "rename_pattern": "(.+)",
  "rename_replacement": "rehydrated-logs-2026.01.01",
  "include_aliases": false,
  "index_settings": {
    "index.routing.allocation.include._tier_preference": "data_cold,data_warm,data_hot",
    "index.number_of_replicas": 1,
    "index.lifecycle.name": null,
    "index.lifecycle.rollover_alias": null
  }
}
```

Một số điểm cần nhớ:

- Destination index phải có tên chưa được dùng bởi index, alias hoặc data stream khác.
- Destination tier phải có đủ local storage cho toàn bộ regular index và replicas.
- Không restore regular index lên frozen tier, vì frozen tier dành cho partially mounted searchable snapshots.
- Restore không tự áp dụng index template hiện tại; index metadata được lấy từ snapshot rồi mới áp dụng override trong request.
- Không restore alias cũ một cách mù quáng; kiểm tra alias đang trỏ tới mounted index và chuyển alias sau khi verify.
- Nếu không dùng data tiers, cần xóa tier preference được kế thừa bằng cách đặt setting tương ứng về null.

### 14.3. Xác minh regular index

Chờ recovery hoàn tất và kiểm tra:

```http
GET rehydrated-logs-2026.01.01/_recovery?active_only=true

GET _cat/indices/rehydrated-logs-2026.01.01?v=true

GET rehydrated-logs-2026.01.01/_settings?filter_path=**.index.store.snapshot
```

Xác nhận index mới có shard allocation ổn định, document count và store size đúng mong đợi, không còn setting **index.store.snapshot**. Khi đó index đã trở thành regular index và có thể được quản lý theo mapping/lifecycle mới.

### 14.4. Chuyển traffic và dọn mounted index

Trước khi xóa mounted index:

1. Kiểm tra query và document count trên regular index.
2. Chuyển alias sang regular index trong một thao tác aliases atomic nếu ứng dụng dùng alias.
3. Nếu index là backing index của data stream, dùng Modify Data Stream API để thay backing index theo đúng trình tự.
4. Kiểm tra client và dashboard đã truy cập index mới.
5. Chỉ sau khi xác nhận, xóa mounted index.
6. Giữ snapshot nguồn cho tới khi regular index đã được xác minh và có backup phù hợp.

Nếu index trước đó do ILM quản lý, restore request nên loại bỏ lifecycle settings để index không tự chạy lại policy cũ ngoài dự kiến. Sau đó quyết định gắn policy mới hoặc để index unmanaged.

## 15. Backup, restore và độ bền dữ liệu

### 15.1. Snapshot của searchable snapshot không chứa bản dữ liệu đầy đủ

Khi snapshot một cluster có searchable snapshot index, snapshot mới chỉ lưu metadata tham chiếu tới snapshot nguồn. Nó không copy lại toàn bộ dữ liệu gốc của searchable snapshot.

Khi restore cluster snapshot có searchable snapshot index:

- Phải đăng ký lại repository chứa snapshot nguồn.
- Snapshot nguồn phải còn tồn tại và truy cập được.
- Searchable snapshot được mount lại dựa trên repository gốc.
- Nếu snapshot nguồn không còn, searchable snapshot index không thể được restore đầy đủ.

Không dùng source-only repository để backup searchable snapshot index, vì loại repository đó không chứa dữ liệu index gốc mà chỉ có metadata tham chiếu.

### 15.2. Quy tắc bảo vệ snapshot nguồn

Snapshot nguồn là bản đầy đủ duy nhất. Không:

- Xóa snapshot nguồn khi bất kỳ mounted index nào còn phụ thuộc vào nó.
- Unregister repository đang được mounted index sử dụng.
- Cho cluster khác tự động xóa snapshot dùng chung.
- Coi local cache là backup có thể phục hồi.
- Xóa snapshot chỉ vì một thời gian dài không có cache miss.

Nếu repository mất dữ liệu hoặc không thể đọc lại snapshot, cache có thể giúp query hiện tại tiếp tục chạy tạm thời; nhưng lỗi sẽ xuất hiện khi shard cần đọc phần chưa cache, node restart hoặc shard relocate.

### 15.3. Tách repository backup và searchable snapshot

Có thể dùng repository riêng cho snapshot backup thông thường và repository phục vụ searchable snapshots. Dù dùng một hay nhiều repository, phải lưu metadata và quy trình để xác định searchable snapshot index phụ thuộc vào repository/snapshot nào.

Xác định rõ RPO, RTO, retention, quyền xóa snapshot và người chịu trách nhiệm. Test restore định kỳ; việc snapshot thành công không chứng minh rằng quy trình khôi phục hoàn chỉnh đã được kiểm chứng.

## 16. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| ILM action báo không thể mount searchable snapshot | License không hỗ trợ hoặc thiếu data tier | Xác minh Enterprise license và tier phù hợp |
| Index không chuyển sang cold | Index vẫn là write index hoặc rollover chưa xảy ra | Kiểm tra rollover và ILM explain |
| Mount API báo repository/snapshot không tồn tại | Sai repository, snapshot name hoặc repository chưa register | Đọc repository và snapshot metadata |
| Searchable snapshot không allocate | Không có node đúng tier hoặc frozen node chưa có shared cache | Kiểm tra node roles, tier preference và cache setting |
| Frozen search chậm | Cache miss cao, cache nhỏ hoặc repository chậm | Kiểm tra cache stats, tăng cache/throughput và giảm truy vấn quét rộng |
| Repository fetch tăng đột biến | Truy vấn mới trên working set lớn, relocation hoặc recovery | Xem cache eviction, repository throughput và shard recovery |
| Cluster không green sau node failure | Shard đang được phục hồi từ repository | Theo dõi allocation/recovery và repository availability |
| Không thể update/delete document | Searchable snapshot là read-only | Restore về regular index trước khi thay đổi |
| Snapshot nguồn bị xóa nhưng index còn chạy | Local cache vẫn chứa một phần dữ liệu | Khôi phục snapshot/repository ngay; không dựa vào cache như bản đầy đủ |
| Manual mount làm ILM hoạt động bất thường | Snapshot vốn do ILM quản lý | Để ILM quản lý mount; không mount thủ công snapshot ILM |
| Restore regular index không allocate | Tier preference, allocation filters hoặc replicas không phù hợp | Kiểm tra restore overrides và allocation explain |
| Snapshot cluster restore thiếu searchable snapshot | Repository nguồn chưa đăng ký hoặc snapshot nguồn không còn | Register repository nguồn và xác nhận snapshot tồn tại |

### 16.1. Checklist trước khi bật production

- [ ] License và phiên bản hỗ trợ searchable snapshots.
- [ ] Repository được đăng ký trên mọi node liên quan và vượt qua Repository Analysis.
- [ ] Repository và cluster đặt region phù hợp, có network budget rõ ràng.
- [ ] Index đã rollover, không còn là write index.
- [ ] Mapping, force merge và policy đã được kiểm thử.
- [ ] Cold/frozen tier có đủ node, disk và shared cache.
- [ ] Query SLA đã được benchmark với cache lạnh và cache ấm.
- [ ] Snapshot retention không xóa dữ liệu đang được mount.
- [ ] Runbook xử lý repository outage, node failure và restore đã được thử.
- [ ] Có cảnh báo cache miss/eviction, repository throughput và recovery.

## 17. Nguyên tắc chọn searchable snapshot

Dùng searchable snapshot khi dữ liệu đã ổn định, cần lưu lâu dài, chỉ đọc và không cần query với tần suất cao. Chọn fully mounted cold nếu cần hiệu năng đọc tốt hơn và có thể cấp local disk; chọn partially mounted frozen nếu dữ liệu rất lớn, truy vấn hiếm và repository có thể đáp ứng cache miss.

Trước khi quyết định, so sánh chi phí của regular index có replica với chi phí repository, cache, network transfer, license và vận hành. Nếu truy vấn liên tục phải đọc dữ liệu chưa cache hoặc yêu cầu latency thấp, regular index có thể là lựa chọn phù hợp hơn.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Searchable snapshot là gì?  
*Đáp án:* Index được mount từ snapshot repository để có thể tìm kiếm mà không cần giữ toàn bộ dữ liệu theo mô hình regular index.

**Câu 2.** Searchable snapshots phù hợp nhất với dữ liệu nào?  
*Đáp án:* Dữ liệu lịch sử, ít truy vấn, gần như read-only và cần lưu giữ lâu dài.

**Câu 3.** Searchable snapshots yêu cầu license nào trong Elastic Stack hiện hành?  
*Đáp án:* Enterprise license.

**Câu 4.** Fully mounted khác partially mounted thế nào?  
*Đáp án:* Fully mounted cache toàn bộ shard data trên local storage; partially mounted chỉ cache phần dữ liệu truy cập gần đây và fetch cache miss từ repository.

**Câu 5.** Cold tier thường dùng mount model nào?  
*Đáp án:* Fully mounted searchable snapshot.

**Câu 6.** Frozen tier thường dùng mount model nào?  
*Đáp án:* Partially mounted searchable snapshot với shared cache.

**Câu 7.** Vì sao searchable snapshot mặc định không cần replica?  
*Đáp án:* Snapshot repository giữ bản dữ liệu đầy đủ và Elasticsearch có thể phục hồi shard từ repository khi node hỏng.

**Câu 8.** Cache của partially mounted index có bị xóa khi node restart không?  
*Đáp án:* Có. Shared cache được xây dựng lại từ snapshot repository sau restart.

**Câu 9.** Vì sao nên force-merge về một segment trên mỗi shard trước khi snapshot?  
*Đáp án:* Giảm số segment cần đọc từ repository, giúp recovery và search hiệu quả hơn, đặc biệt ở frozen tier.

**Câu 10.** Có thể dùng searchable snapshot cho write index của data stream không?  
*Đáp án:* Không. Cần rollover để backing index cũ không còn là write index trước khi chuyển.

**Câu 11.** Có nên mount thủ công snapshot do ILM quản lý không?  
*Đáp án:* Không. Manual mount có thể can thiệp vào lifecycle và quản lý snapshot tự động của ILM.

**Câu 12.** **delete_searchable_snapshot: false** có tác dụng gì?  
*Đáp án:* Giữ snapshot nguồn trong repository khi ILM xóa mounted searchable snapshot index.

**Câu 13.** Điều gì xảy ra nếu xóa snapshot nguồn trong khi mounted index còn sử dụng?  
*Đáp án:* Dữ liệu đầy đủ có thể mất vĩnh viễn khi cache miss, shard relocation hoặc node restart.

**Câu 14.** Làm thế nào để sửa document trong searchable snapshot?  
*Đáp án:* Restore snapshot thành regular index, xác minh index mới, rồi chuyển alias hoặc data stream sang index mới trước khi xóa mounted index.

**Câu 15.** Vì sao cần benchmark cả cold cache và warm cache?  
*Đáp án:* Cache miss phải đọc repository nên latency và chi phí khác đáng kể so với truy vấn lặp lại đã có dữ liệu trong cache.

## 19. Tài liệu tham khảo chính thức

1. [Searchable snapshots — kiến trúc, license, mount model, chi phí và độ bền](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/searchable-snapshots).
2. [ILM searchable snapshot action — cold/frozen phase, force merge và snapshot retention](https://www.elastic.co/docs/reference/elasticsearch/index-lifecycle-actions/ilm-searchable-snapshot).
3. [Data tiers — hot, warm, cold và frozen](https://www.elastic.co/docs/manage-data/lifecycle/data-tiers).
4. [Mount a snapshot API — full_copy và shared_cache](https://www.elastic.co/docs/api/elasticsearch/operation/operation-searchable-snapshots-mount).
5. [Analyze a snapshot repository API — kiểm tra tương thích và hiệu năng repository](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-repository-analyze).
6. [Restore searchable snapshot data to a regular index — rehydrate, alias và data stream replacement](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-searchable-snapshot-to-regular-index).
7. [Searchable snapshots for data streams — frozen_after và Data stream lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/dlm-searchable-snapshots).
8. [Searchable snapshots API group — cache statistics và index statistics](https://www.elastic.co/docs/api/elasticsearch/group/endpoint-searchable_snapshots).

Đối chiếu tài liệu theo đúng phiên bản Elasticsearch, license và loại deployment. Đặc biệt kiểm tra sự khác nhau giữa ILM, Data stream lifecycle, manual mount và các API quản lý snapshot.

## 20. Dọn dữ liệu lab

Nếu đã tạo index mounted thủ công trong lab và không còn cần dùng, có thể xóa mounted index:

```http
DELETE /logs-archive-2026.01.01
```

Xóa mounted index không tự xóa snapshot nguồn. Chỉ xóa snapshot nguồn sau khi xác nhận không còn mounted index nào phụ thuộc vào nó và không cần giữ snapshot cho backup:

```http
DELETE _snapshot/archive_repo/manual-logs-2026.01.01
```

Không xóa snapshot do ILM đang quản lý bằng thao tác thủ công. Không unregister repository đang được searchable snapshot sử dụng. Chỉ chạy lệnh dọn dẹp trên dữ liệu lab do bạn tạo và sau khi đã xác minh không còn consumer phụ thuộc.


