# Index Lifecycle Management với các pha hot, warm, cold, frozen và delete

**Chương:** Vòng đời dữ liệu  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Thiết kế ILM policy để rollover index, chuyển dữ liệu qua các data tier, tối ưu index ít được ghi, lưu trữ bằng searchable snapshots và xóa theo retention; cấu hình cho data stream hoặc alias rollover; hiểu min_age, điều kiện chuyển phase, SLM, theo dõi và xử lý lỗi; tích hợp qua REST API và Java/Spring Data Elasticsearch.

## 1. Vì sao cần quản lý vòng đời index?

Elasticsearch thường lưu dữ liệu có tốc độ truy cập thay đổi theo thời gian:

- Log và metric mới được ghi liên tục, được truy vấn thường xuyên.
- Dữ liệu vài tuần tuổi ít được cập nhật nhưng vẫn cần tra cứu.
- Dữ liệu vài tháng tuổi chỉ được truy vấn khi điều tra sự cố.
- Dữ liệu cũ cần được giữ vì audit hoặc tuân thủ, nhưng hiếm khi đọc.
- Dữ liệu hết thời hạn lưu trữ phải được xóa theo chính sách.

Nếu mọi index đều nằm trên cùng loại node và cùng cấu hình replica, shard, storage, chi phí có thể tăng nhanh. Nếu xóa index thủ công, nhóm vận hành phải tự theo dõi tuổi dữ liệu, rollover, snapshot, di chuyển shard và retention.

**Index Lifecycle Management (ILM)** tự động thực hiện các hành động trên index theo policy. Một policy mô tả các phase, hành động trong từng phase và thời điểm index đủ điều kiện chuyển phase.

ILM hỗ trợ năm phase:

- **hot:** dữ liệu đang được ghi và truy vấn tích cực.
- **warm:** dữ liệu ít thay đổi, vẫn được truy vấn thường xuyên.
- **cold:** dữ liệu hiếm được truy vấn; có thể chấp nhận độ trễ cao hơn để giảm chi phí.
- **frozen:** dữ liệu gần như lưu trữ dài hạn, rất hiếm truy vấn; có thể chấp nhận tìm kiếm chậm hơn đáng kể.
- **delete:** dữ liệu hết thời hạn lưu trữ và có thể được xóa.

Các phase là mô hình vận hành. Không phải index nào cũng cần đi qua đủ năm phase. Một index nhỏ có thể chỉ cần hot và delete; dữ liệu cần giữ lâu có thể đi qua warm, cold và frozen.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích ILM policy, phase, action và cách ILM theo dõi index.
- Phân biệt hot, warm, cold, frozen và delete.
- Cấu hình rollover theo kích thước shard, tuổi và số document.
- Áp dụng policy cho data stream hoặc alias rollover.
- Hiểu chính xác cách tính min_age.
- Dùng data tiers và searchable snapshots phù hợp.
- Chọn shrink, force merge, replica và priority theo workload.
- Phân biệt ILM với Snapshot Lifecycle Management (SLM) và Data Stream Lifecycle.
- Theo dõi trạng thái bằng Explain API và xử lý action bị lỗi.
- Thiết kế retention, rollback và bảo vệ dữ liệu.
- Tích hợp lifecycle policy trong quy trình Java/Spring Data Elasticsearch.

## 2. ILM hoạt động như thế nào?

Một index được gắn với một ILM policy qua setting `index.lifecycle.name`. ILM định kỳ kiểm tra trạng thái index, xác định phase/action hiện tại và thực thi từng bước.

~~~mermaid
flowchart TD
    A["Index mới / write index"] --> B["HOT: ingest và rollover"]
    B --> C["WARM: ít ghi, tối ưu shard"]
    C --> D["COLD: lưu trữ chi phí thấp"]
    D --> E["FROZEN: searchable snapshot, truy vấn hiếm"]
    E --> F["DELETE: xóa khi hết retention"]
    B -. "phase có thể bỏ qua" .-> D
    C -. "phase có thể bỏ qua" .-> E
~~~

Luồng trên minh họa một policy đầy đủ. Trong thực tế, policy có thể bỏ qua phase không cần thiết. Ví dụ index không cần frozen có thể chuyển từ cold sang delete.

### 2.1. Policy, phase và action

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Policy | Quy tắc vòng đời gắn với index | logs-retention-policy |
| Phase | Giai đoạn dữ liệu | hot, warm, cold, frozen, delete |
| min_age | Tuổi tối thiểu để đủ điều kiện phase | 30d |
| Action | Việc ILM thực hiện trong phase | rollover, shrink, forcemerge, delete |
| Step | Bước nhỏ bên trong một action | chờ shard, cập nhật setting, thực thi thao tác |

Policy được lưu ở cluster và có thể được gắn vào nhiều index. Mỗi index được ILM quản lý sẽ lưu trạng thái thực thi riêng.

### 2.2. ILM không phải cron job chạy đúng từng giây

ILM chạy theo chu kỳ kiểm tra. Khi index đạt điều kiện, action có thể cần nhiều bước và thời gian để hoàn thành. Ví dụ rollover cần tạo index mới, cập nhật alias hoặc data stream và chờ các điều kiện an toàn.

Vì vậy, min_age là thời điểm sớm nhất index đủ điều kiện chuyển phase; không phải cam kết action sẽ hoàn tất đúng thời điểm đó. Thời gian thực tế còn phụ thuộc chu kỳ poll, trạng thái cluster, shard allocation và khối lượng thao tác.

### 2.3. Thứ tự action do Elasticsearch kiểm soát

Trong mỗi phase, Elasticsearch thực thi action theo thứ tự đã định nghĩa cho phase đó. Thứ tự không đơn giản là thứ tự JSON mà người dùng viết. Khi thiết kế policy, hãy kiểm tra danh sách action được hỗ trợ trong từng phase và các điều kiện phụ thuộc.

Khi index vào một phase, ILM lưu phase definition trong metadata của index. Cơ chế này giúp index không bị mắc kẹt khi policy được chỉnh sửa giữa chừng. Một số thay đổi có thể được áp dụng an toàn; một số index tiếp tục dùng phase definition đã cache cho đến khi chuyển phase tiếp theo.

## 3. Năm phase và mục đích sử dụng

### 3.1. Hot phase

Hot tier giữ dữ liệu mới nhất, được ghi và truy vấn thường xuyên. Node hot cần CPU, RAM và storage nhanh; SSD thường phù hợp với workload ingest/search có cường độ cao.

Các hành động thường dùng:

- `rollover`: tạo write index mới khi đạt ngưỡng.
- `set_priority`: đặt recovery priority cao cho dữ liệu mới.
- `readonly`: chặn ghi khi index đã hoàn tất giai đoạn ingest.
- `shrink` và `forcemerge`: có thể dùng khi dữ liệu trong hot phase đã kết thúc ghi, nhưng thường đặt ở warm.
- `downsample`: tổng hợp dữ liệu time series nếu index đáp ứng yêu cầu TSDS và phiên bản hỗ trợ.

Hot phase thường là nơi đặt rollover action. Một write index đang hoạt động không thể được chuyển sang searchable snapshot; phải rollover để tạo write index mới trước, sau đó index cũ mới có thể được xử lý.

### 3.2. Warm phase

Warm tier giữ dữ liệu ít thay đổi nhưng vẫn cần truy cập với độ trễ hợp lý. Có thể dùng node có storage rẻ hơn hot tier.

Các hành động thường gặp:

- `readonly`: ngăn thay đổi document sau khi ingest hoàn tất.
- `shrink`: giảm số primary shard.
- `forcemerge`: giảm số Lucene segments.
- `set_priority`: giảm recovery priority so với hot.
- `migrate`: chuyển index sang data tier tương ứng với phase.

Warm phase phù hợp khi dữ liệu đã ngừng ghi nhưng vẫn có nhu cầu tra cứu đáng kể. Shrink và force merge có thể giảm overhead, nhưng là thao tác tốn tài nguyên; cần tránh kích hoạt đồng loạt trên quá nhiều index.

### 3.3. Cold phase

Cold tier giữ dữ liệu ít được truy vấn. Có thể chọn một trong hai cách:

1. Giữ index thông thường trên cold nodes, vẫn dùng replica để đảm bảo khả năng phục hồi.
2. Dùng searchable snapshot fully mounted để giảm dung lượng local storage. Cách này cần snapshot repository; index mounted là read-only và thường không cần replica như index thông thường.

Cold vẫn là dữ liệu có thể tìm kiếm, nhưng độ trễ cao hơn warm có thể được chấp nhận.

### 3.4. Frozen phase

Frozen tier dành cho dữ liệu rất ít được truy vấn. ILM dùng searchable snapshot để mount index ở dạng partially mounted. Phần dữ liệu cần thiết được đọc từ snapshot repository và cache, nhờ đó giảm lượng dữ liệu phải giữ trên local disk.

Đánh đổi:

- Chi phí local storage thấp hơn.
- Vẫn có thể search dữ liệu cũ.
- Truy vấn có thể chậm đáng kể vì một phần dữ liệu phải được tải từ snapshot repository.
- Snapshot repository và data_frozen tier là yêu cầu quan trọng.
- Dữ liệu trong frozen tier không phù hợp cho workload search tương tác có SLO thấp.

Frozen phase dùng searchable snapshots; không nhầm nó với API freeze index cũ. Freeze action trong ILM hiện đại đã deprecated/no-op ở các phiên bản mới; cách lưu trữ frozen hiện nay dựa trên searchable snapshots.

### 3.5. Delete phase

Delete phase xóa index khi hết retention. Có thể thêm `wait_for_snapshot` để chờ một SLM policy hoàn thành trước khi xóa index.

Cần phân biệt:
- ILM delete action xóa index.
- SLM tạo và quản lý lịch snapshot.
- Searchable snapshot action tạo snapshot phục vụ mount/search.
- Xóa searchable snapshot index có thể đồng thời xóa snapshot liên quan, tùy cấu hình delete action.

Không giả định ILM tự động tạo backup an toàn trước khi xóa mọi index. Hãy thiết kế snapshot/restore policy riêng và kiểm tra khả năng khôi phục.

## 4. Data tiers: nơi index được lưu

Elasticsearch hỗ trợ các data tier với node role tương ứng:

| Tier | Vai trò | Dữ liệu phù hợp |
|---|---|---|
| data_hot | Ingest và search hiệu năng cao | Dữ liệu mới |
| data_warm | Search ít thường xuyên hơn, ít ghi | Dữ liệu gần đây |
| data_cold | Lưu trữ tiết kiệm, vẫn searchable | Dữ liệu cũ, ít truy vấn |
| data_frozen | Search rất hiếm qua partial searchable snapshots | Dữ liệu lưu trữ dài hạn |
| data_content | Dữ liệu nội dung không phải time series | Catalog, bài viết, tài liệu |

Data tier là cách phân loại node theo workload và đặc tính lưu trữ. Không phải mọi index đều phải đi qua hot → warm → cold → frozen. Ví dụ catalog sản phẩm có thể ở content tier trong suốt vòng đời.

### 4.1. Tier preference

Setting `index.routing.allocation.include._tier_preference` xác định tier ưu tiên để đặt shard. Elasticsearch thường cấu hình tier preference tự động khi index được tạo hoặc khi ILM migrate index qua các phase.

Với ILM và data tiers, action migrate thường được tự động chèn vào warm/cold phase. ILM cập nhật tier preference để chuyển shard đến tier tương ứng. Không cần tự viết allocation rules trong mọi policy.

Nếu tắt migrate, cần tự định nghĩa allocation rules phù hợp. Tắt migrate mà không có quy tắc phân bổ thay thế có thể khiến index không chuyển tới tier mong muốn dù ILM đã đi qua phase.

### 4.2. Tier preference có thể có fallback

Tier preference có thể chứa nhiều tier theo thứ tự ưu tiên, ví dụ data_cold,data_warm,data_hot. Nếu tier ưu tiên không có node phù hợp, Elasticsearch có thể thử tier tiếp theo theo cấu hình. Điều này giúp tránh unassigned shard nhưng cũng có nghĩa dữ liệu có thể ở tier đắt hơn dự kiến.

Khi điều tra vị trí shard, kiểm tra index setting và allocation explain thay vì chỉ nhìn tên phase trong ILM.

### 4.3. Không đồng nhất tier với replica count

Chuyển sang cold không tự có nghĩa luôn giảm replica. Nếu giữ regular index, vẫn cần thiết kế replica phù hợp với availability. Fully mounted searchable snapshot có cơ chế phục hồi khác và thường không cần replica như index thường.

Đánh giá đồng thời:
- Số bản sao và khả năng chịu lỗi.
- Snapshot repository và khả năng phục hồi.
- Local disk cần thiết.
- Search latency.
- Chi phí snapshot storage và truy cập dữ liệu.

## 5. Rollover: xoay vòng write index

Rollover tạo index mới khi write index hiện tại đạt một hoặc nhiều điều kiện. Index cũ trở thành index đã rollover và tiếp tục đi qua các phase sau.

Rollover giúp:
- Giới hạn kích thước shard.
- Tránh index tăng vô hạn.
- Phân chia dữ liệu theo thời gian hoặc khối lượng.
- Tạo điểm bắt đầu rõ ràng cho retention.
- Giữ write workload tập trung vào index mới nhất.

### 5.1. Điều kiện rollover

Các điều kiện thường dùng:

| Điều kiện | Ý nghĩa |
|---|---|
| max_primary_shard_size | Kích thước primary shard tối đa |
| max_age | Tuổi index tối đa |
| max_docs | Số document tối đa |
| max_primary_shard_docs | Số document tối đa trên primary shard |
| min_* | Điều kiện tối thiểu để rollover được phép, tùy action hỗ trợ |

Nếu cấu hình nhiều điều kiện max, rollover thường xảy ra khi một trong các điều kiện đạt ngưỡng. Kích thước primary shard là tín hiệu hữu ích vì tổng index size có thể che giấu shard lớn nhất.

Ví dụ:
- max_primary_shard_size = 50gb.
- max_age = 30d.

Index rollover khi một trong các điều kiện đạt ngưỡng, miễn là write index có document. Rollover cho write index rỗng thường bị bỏ qua dù max_age đã đạt, trừ khi cấu hình min_docs: 0 hoặc thay đổi cluster setting tương ứng.

Trong Elasticsearch mới, ưu tiên `max_primary_shard_size` thay cho `max_size` đã deprecated ở các phiên bản mới.

### 5.2. Data stream hay alias rollover?

Có hai mô hình phổ biến:

| Mô hình | Phù hợp | Cách ghi |
|---|---|---|
| Data stream | Log, metric, event append-only | Ghi vào tên data stream |
| Write alias | Hệ thống legacy hoặc cần alias tùy chỉnh | Ghi vào alias trỏ tới write index |

Với time-series data mới, data stream thường đơn giản hơn. Alias rollover vẫn hữu ích cho hệ thống cũ hoặc trường hợp cần kiểm soát index naming và alias riêng.

### 5.3. Data stream rollover

Data stream quản lý backing indices và write index. Producer ghi vào tên data stream; khi rollover, Elasticsearch tạo backing index mới và chuyển write target.

ILM policy được gắn qua index template áp dụng cho backing indices. Không cần cấu hình rollover alias cho data stream.

### 5.4. Alias-based rollover

Với alias, cần:
- Một alias ghi như orders-write.
- Index đầu tiên có suffix số, ví dụ orders-000001.
- Alias phải có is_write_index: true trên index hiện tại.
- Setting index.lifecycle.rollover_alias trỏ đến alias ghi.
- Policy được gắn qua index.lifecycle.name.

Nếu thiếu write alias hoặc tên index không phù hợp quy tắc rollover, ILM có thể báo lỗi và không thực hiện rollover.

## 6. Ví dụ policy đầy đủ cho log time series

Ví dụ policy này minh họa một vòng đời từ hot đến delete:

- Hot: rollover khi primary shard đạt 50 GB hoặc index 30 ngày.
- Warm: sau 7 ngày kể từ rollover, đặt read-only, shrink còn một primary shard và force merge.
- Cold: sau 30 ngày, tạo fully mounted searchable snapshot trên cold tier.
- Frozen: sau 90 ngày, mount partial searchable snapshot trên frozen tier.
- Delete: sau 365 ngày, xóa index.

~~~http
PUT _ilm/policy/logs-retention-policy
{
  "policy": {
    "phases": {
      "hot": {
        "min_age": "0ms",
        "actions": {
          "set_priority": {
            "priority": 100
          },
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "30d"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "set_priority": {
            "priority": 50
          },
          "readonly": {},
          "shrink": {
            "number_of_shards": 1
          },
          "forcemerge": {
            "max_num_segments": 1
          }
        }
      },
      "cold": {
        "min_age": "30d",
        "actions": {
          "set_priority": {
            "priority": 0
          },
          "searchable_snapshot": {
            "snapshot_repository": "logs-snapshots"
          }
        }
      },
      "frozen": {
        "min_age": "90d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "logs-snapshots"
          }
        }
      },
      "delete": {
        "min_age": "365d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
~~~

Trước khi dùng policy:
- Repository logs-snapshots phải được đăng ký và hoạt động.
- Cluster phải có các data tier phù hợp.
- Index template phải gắn policy.
- Số primary shard ban đầu phải tương thích với shrink target.
- Cần test trên staging với dữ liệu và shard topology gần production.

Ví dụ chỉ minh họa policy. Giá trị 50 GB, 7 ngày, 30 ngày, 90 ngày và 365 ngày không phải mặc định phù hợp cho mọi workload.

### 6.1. Tại sao warm phase dùng shrink và force merge?

Rollover index thường có nhiều primary shard để phục vụ ingest. Khi index đã read-only, có thể shrink để giảm số shard và giảm overhead quản lý.

Shrink target phải là số shard hợp lệ theo số primary shard nguồn. Ví dụ index có 4 primary shard có thể shrink về 2 hoặc 1; không thể shrink về 3.

Force merge giảm số Lucene segments. Nó có thể cải thiện hiệu quả đọc và chuẩn bị cho searchable snapshot, nhưng tiêu tốn CPU và I/O. Force merge xuống một segment không phải thao tác nên chạy liên tục trên index đang ghi.

### 6.2. Searchable snapshot ở cold và frozen

Searchable snapshot action cần snapshot repository đã đăng ký:
- Trong cold phase, index được mount fully mounted; dữ liệu index có bản thể local trên cold tier.
- Trong frozen phase, index được mount partially mounted; Elasticsearch đọc phần dữ liệu cần thiết từ snapshot repository và cache.

Không đặt searchable_snapshot action ở cả hot và cold trong cùng policy vì có thể gây lỗi migration. Ví dụ trên dùng cold và frozen, phù hợp với chuỗi phase được hỗ trợ.

### 6.3. Delete searchable snapshot

Khi delete action chạy trên searchable snapshot index, snapshot do searchable snapshot action tạo thường được xóa cùng index theo mặc định. Nếu cần giữ snapshot sau khi xóa mounted index, cấu hình delete action với delete_searchable_snapshot: false theo yêu cầu phiên bản.

Không nhầm snapshot phục vụ searchable snapshot với SLM backup policy của tổ chức. Xác định rõ snapshot nào được giữ, ai sở hữu và thời hạn retention nào áp dụng.

## 7. Gắn ILM policy vào data stream

Đối với log/metric/event mới, data stream thường là lựa chọn đơn giản.

### 7.1. Tạo index template

~~~http
PUT _index_template/logs-app-template
{
  "index_patterns": [
    "logs-app-*"
  ],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "logs-retention-policy",
      "number_of_shards": 4
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "service": {
          "type": "keyword"
        },
        "level": {
          "type": "keyword"
        },
        "message": {
          "type": "match_only_text"
        }
      }
    }
  }
}
~~~

Template gắn ILM policy vào backing indices được tạo cho data stream. Mapping timestamp nên phù hợp với dữ liệu time series.

### 7.2. Tạo data stream

~~~http
PUT _data_stream/logs-app-prod
~~~

Tên data stream phải khớp index_patterns trong template. Elasticsearch tạo backing index đầu tiên và cấu hình write target.

### 7.3. Ghi document

~~~http
POST logs-app-prod/_doc
{
  "@timestamp": "2026-11-29T08:00:00Z",
  "service": "checkout",
  "level": "INFO",
  "message": "Order accepted"
}
~~~

Producer ghi vào tên data stream. Không cần tự chọn backing index cụ thể.

### 7.4. Kiểm tra backing indices

~~~http
GET _data_stream/logs-app-prod
GET logs-app-prod/_ilm/explain
~~~

Data stream API cho biết backing indices; Explain API cho biết trạng thái ILM của các index tương ứng.

Lưu ý: thay đổi index template thường ảnh hưởng backing indices được tạo sau đó. Nếu data stream đã tồn tại, cần kiểm tra và cập nhật setting của backing indices cũ theo kế hoạch riêng.

## 8. Gắn ILM policy bằng write alias

Alias-based rollover phù hợp khi hệ thống hiện tại đã ghi qua alias hoặc cần naming riêng.

### 8.1. Tạo policy đơn giản

~~~http
PUT _ilm/policy/orders-retention-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "30gb",
            "max_age": "7d"
          }
        }
      },
      "delete": {
        "min_age": "90d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
~~~

### 8.2. Tạo index template

~~~http
PUT _index_template/orders-template
{
  "index_patterns": [
    "orders-*"
  ],
  "template": {
    "settings": {
      "index.lifecycle.name": "orders-retention-policy",
      "index.lifecycle.rollover_alias": "orders-write"
    },
    "aliases": {
      "orders-write": {},
      "orders-read": {}
    },
    "mappings": {
      "properties": {
        "order_id": {
          "type": "keyword"
        },
        "created_at": {
          "type": "date"
        },
        "status": {
          "type": "keyword"
        }
      }
    }
  }
}
~~~

### 8.3. Bootstrap write index đầu tiên

~~~http
PUT orders-000001
{
  "aliases": {
    "orders-write": {
      "is_write_index": true
    },
    "orders-read": {}
  }
}
~~~

Index đầu tiên có suffix số và alias orders-write được đánh dấu write index. Setting index.lifecycle.rollover_alias được lấy từ template.

### 8.4. Ghi qua alias

~~~http
POST orders-write/_doc
{
  "order_id": "ORD-10001",
  "created_at": "2026-11-29T08:00:00Z",
  "status": "accepted"
}
~~~

Sau khi đạt điều kiện rollover, ILM tạo index mới và chuyển write alias sang index mới. Index cũ tiếp tục đi qua phase theo policy.

Không ghi trực tiếp vào orders-000001 sau khi rollover; producer nên ghi qua alias để không phụ thuộc index vật lý hiện tại.

## 9. min_age: hiểu đúng thời điểm chuyển phase

min_age là một trong những điểm dễ cấu hình sai nhất trong ILM.

### 9.1. Index có rollover

Nếu index đã rollover, min_age của phase sau được tính từ thời điểm rollover, không phải thời điểm index được tạo.

Ví dụ:
- Index được tạo ngày 1.
- Rollover xảy ra ngày 10.
- Warm min_age = 7d.
- Index đủ điều kiện vào warm từ ngày 17, sau khi các action hot đã hoàn tất.

Không tính 7 ngày từ ngày 1 trong trường hợp này.

### 9.2. Index không rollover

Nếu index chưa từng rollover, tuổi index thường được tính từ thời điểm tạo index. Với index cũ được gắn policy sau này, min_age có thể đã đạt ngay và ILM có thể đi qua nhiều phase liên tiếp.

Khi migrate index cũ sang ILM:
- Đánh giá creation date.
- Dùng min_age phù hợp cho dữ liệu cũ.
- Có thể kiểm soát tuổi bằng index.lifecycle.origination_date nếu use case yêu cầu.
- Tránh áp dụng hàng loạt policy có force merge/shrink khiến nhiều index cùng chạy tác vụ nặng.

### 9.3. min_age của các phase phải tăng hợp lý

Warm, cold, frozen và delete cần có min_age theo thứ tự tăng dần. Ví dụ:
- warm: 7d
- cold: 30d
- frozen: 90d
- delete: 365d

Index chỉ chuyển phase khi action của phase hiện tại hoàn tất và tuổi index đạt min_age của phase kế tiếp.

### 9.4. min_age không phải retention tính từ ngày dữ liệu event

Nếu event được ingest trễ nhiều ngày, tuổi ILM vẫn dựa trên index lifecycle age, thường gắn với rollover time khi có rollover. Nó không tự hiểu timestamp @timestamp trong document là thời điểm bắt đầu retention.

Nếu retention phải tính theo thời gian event nghiệp vụ, cần thiết kế index partitioning/rollover và policy phù hợp, hoặc quy trình xóa theo thời gian event riêng. Không giả định ILM đọc từng document để tính retention theo field timestamp.

## 10. Các action quan trọng trong ILM

### 10.1. Rollover

Rollover chỉ được cấu hình trong hot phase. Nó tạo index mới khi điều kiện đạt ngưỡng. Với data stream, ILM rollover backing index. Với alias, cần rollover alias hợp lệ.

### 10.2. Read-only

Read-only ngăn ghi thêm document. Đây là điều kiện hữu ích trước shrink/force merge và khi index đã rời hot phase.

### 10.3. Shrink

Shrink tạo index mới với ít primary shard hơn. Điều kiện cơ bản:
- Index nguồn phải ở trạng thái phù hợp và được block ghi.
- Target primary shard count phải hợp lệ so với source.
- Shard allocation phải đáp ứng yêu cầu của shrink action.
- ILM sẽ điều phối các bước cần thiết khi action được cấu hình đúng.

Shrink làm giảm số shard nhưng không làm giảm số document. Nó có thể giảm overhead cluster khi dữ liệu đã ổn định.

### 10.4. Force merge

Force merge gộp Lucene segments xuống số lượng tối đa được chỉ định. Ví dụ max_num_segments = 1.

Lưu ý:
- Force merge tốn CPU và I/O.
- Nên chạy khi index không còn ghi.
- Nhiều force merge cùng lúc có thể gây áp lực cluster.
- Thao tác best-effort; shard đang relocate có thể không được merge trong lượt đó.
- Force merge không thay thế snapshot/backup.

### 10.5. Set priority

set_priority đặt index priority cho quá trình recovery sau node restart. Index hot thường có priority cao hơn warm/cold. Đây là tín hiệu recovery ordering, không phải query priority hoặc search ranking.

### 10.6. Allocate và migrate

Allocate cho phép chỉ định node allocation và replica count theo yêu cầu. Migrate chuyển index đến data tier tương ứng.

Với data tiers, ILM thường tự động thêm migrate action vào warm/cold phase. Chỉ cấu hình allocation thủ công khi có lý do rõ và hiểu tương tác với tier preference. Không tắt migrate nếu chưa có allocation rules thay thế.

### 10.7. Searchable snapshot

Searchable snapshot tạo snapshot và mount lại thành index có thể search. Action được hỗ trợ ở hot, cold và frozen phase theo phiên bản hiện hành; frozen mount partial, các phase khác mount fully.

Cần repository hợp lệ, tier phù hợp và hiểu chi phí đọc dữ liệu từ snapshot storage.

### 10.8. Wait for snapshot và delete

wait_for_snapshot chờ một SLM policy được thực thi trước khi xóa index. Sau đó delete action xóa index.

Nếu snapshot policy không chạy hoặc snapshot thất bại, delete action có thể phải chờ. Theo dõi SLM riêng biệt để tránh index tồn tại lâu hơn dự kiến.

## 11. ILM và SLM: hai nhiệm vụ khác nhau

| Tiêu chí | ILM | SLM |
|---|---|---|
| Mục đích | Quản lý vòng đời index | Lập lịch snapshot |
| Tác vụ | Rollover, shrink, tier migration, delete | Tạo, giữ và xóa snapshot |
| Đơn vị quản lý | Index/data stream backing index | Snapshot repository và snapshot |
| Khôi phục dữ liệu | Không phải mục tiêu chính | Cung cấp nguồn restore |
| Kết hợp | Có thể chờ SLM snapshot trước delete | Có thể bảo vệ dữ liệu trước retention |

Một chiến lược dữ liệu an toàn cần cả retention lẫn backup:
- ILM xác định index còn cần searchable bao lâu.
- SLM xác định snapshot được tạo và giữ bao lâu.
- Restore test xác minh backup thực sự dùng được.

Không xóa index quan trọng chỉ dựa vào giả định rằng snapshot đã tồn tại. Kiểm tra snapshot state, repository và khả năng restore.

### 11.1. Searchable snapshot không giống SLM backup thông thường

Searchable snapshot action tạo snapshot để mount index và tiếp tục query. Snapshot này gắn chặt với lifecycle của searchable snapshot index. Khi delete action xóa mounted index, snapshot liên quan có thể cũng bị xóa theo mặc định.

Nếu tổ chức cần giữ snapshot độc lập lâu hơn mounted index, cấu hình delete_searchable_snapshot phù hợp và phối hợp với SLM retention. Không xem snapshot searchable là bản backup độc lập được giữ vô thời hạn.

### 11.2. Chờ SLM snapshot trước khi xóa regular index

Nếu muốn bảo đảm một SLM policy đã chạy trước khi ILM xóa regular index, có thể thêm wait_for_snapshot vào delete phase:

~~~json
{
  "delete": {
    "min_age": "90d",
    "actions": {
      "wait_for_snapshot": {
        "policy": "daily-snapshots"
      },
      "delete": {}
    }
  }
}
~~~

Policy daily-snapshots phải được tạo trong SLM và cấu hình để snapshot các index cần bảo vệ. Nếu SLM policy không chạy hoặc snapshot chưa hoàn tất, ILM sẽ chờ trước khi thực hiện delete. Hãy giám sát cả SLM và ILM; wait_for_snapshot không thay thế việc kiểm tra snapshot có thể restore được.

## 12. ILM và Data Stream Lifecycle

ILM và Data Stream Lifecycle đều giúp quản lý dữ liệu theo thời gian nhưng có phạm vi triển khai khác nhau.

| Tiêu chí | ILM | Data Stream Lifecycle |
|---|---|---|
| Đơn vị | Index và backing indices | Data stream |
| Điều khiển | Policy với phase/action | Chính sách lifecycle đơn giản hơn cho data stream |
| Tier transition | Có hot/warm/cold/frozen | Có cơ chế lifecycle riêng theo phiên bản/deployment |
| Phù hợp | Stack deployments, index lifecycle tùy biến | Time-series data stream với retention đơn giản |
| Elasticsearch Serverless | Không hỗ trợ ILM | Dùng data lifecycle phù hợp môi trường Serverless |

Với time-series data mới, data stream thường là điểm bắt đầu tốt. ILM phù hợp khi cần kiểm soát rõ rollover, phase, tier, searchable snapshots và các action theo index. Trong Elasticsearch Serverless, ILM không khả dụng; cần dùng Data Stream Lifecycle theo khả năng của deployment.

## 13. Kiểm tra và giám sát lifecycle

Không nên chỉ kiểm tra policy JSON rồi cho rằng mọi index đang đi đúng phase. Cần quan sát trạng thái thực tế.

### 13.1. Xem trạng thái ILM của cluster

~~~http
GET _ilm/status
~~~

API cho biết trạng thái ILM của cluster, ví dụ ILM có đang chạy hay bị stop.

### 13.2. Xem trạng thái index cụ thể

~~~http
GET logs-app-prod/_ilm/explain
~~~

Explain API cho biết:
- Index có được ILM quản lý không.
- Policy name và version.
- Phase hiện tại.
- Action và step hiện tại.
- Thời gian ở phase/action.
- Lỗi hoặc thông tin chờ nếu có.

Đây là API đầu tiên nên dùng khi một index không chuyển phase như dự kiến.

### 13.3. Xem policy

~~~http
GET _ilm/policy/logs-retention-policy
~~~

Kiểm tra policy đã lưu trên cluster có đúng version và actions mong muốn.

### 13.4. Xem data stream và backing indices

~~~http
GET _data_stream/logs-app-prod
~~~

Đối chiếu backing indices với kết quả Explain API. Write backing index không thể được searchable snapshot action xử lý cho đến khi rollover tạo write index mới.

### 13.5. Xem shard allocation

~~~http
GET _cat/shards?v
GET _cluster/health
~~~

Nếu index bị chờ migrate hoặc allocation, kiểm tra node role, tier preference, disk watermark và shard allocation explain.

### 13.6. Retry action thất bại

Sau khi sửa nguyên nhân lỗi, có thể yêu cầu ILM retry action:

~~~http
POST .ds-logs-app-prod-2026.11.29-000001/_ilm/retry
~~~

Thay tên ví dụ bằng backing index thực tế lấy từ Data Stream API. Chỉ retry khi đã hiểu và xử lý nguyên nhân. Retry không tự sửa mapping, repository, thiếu tier node hoặc allocation constraint.

### 13.7. Kiểm tra snapshot repository

~~~http
GET _snapshot/logs-snapshots
GET _snapshot/logs-snapshots/_all
~~~

Xác minh repository tồn tại, snapshot hoàn tất và trạng thái phù hợp trước khi phụ thuộc vào searchable snapshot hoặc retention workflow.

## 14. Xử lý lỗi và tình huống vận hành

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Rollover không chạy | Thiếu alias, alias không có write index, điều kiện chưa đạt | Kiểm tra template, alias và Explain API |
| Write index rỗng không rollover | Rollover bỏ qua empty index theo mặc định | Xem xét min_docs: 0 nếu nghiệp vụ cần |
| Index không vào warm | Action hot chưa xong hoặc min_age chưa đạt | Kiểm tra Explain API và thời điểm rollover |
| min_age có vẻ trễ | Đang tính từ rollover time, không phải creation time | Đối chiếu rollover date |
| Shrink thất bại | Target shard count không hợp lệ hoặc shard allocation chưa đáp ứng | Kiểm tra source/target shard và cluster health |
| Force merge kéo dài | Index lớn, shard relocate hoặc cluster thiếu tài nguyên | Giảm số tác vụ đồng thời, theo dõi merge và I/O |
| Index không chuyển cold | Thiếu data_cold node hoặc tier allocation không khả dụng | Kiểm tra node roles và tier preference |
| Searchable snapshot thất bại | Repository sai, quyền repository hoặc snapshot storage lỗi | Kiểm tra repository và snapshot state |
| Frozen search chậm | Partial mount cần đọc từ snapshot repository | Đánh giá cache, repository và kỳ vọng latency |
| Index unassigned sau migrate | Không có node phù hợp hoặc disk watermark | Dùng allocation explain và sửa capacity/role |
| Delete không chạy | Phase trước chưa hoàn tất hoặc wait_for_snapshot đang chờ | Kiểm tra Explain API và SLM policy |
| Policy update không tác động ngay | Index đang dùng phase definition cache | Kiểm tra phase hiện tại và cached definition |
| Nhiều index force merge cùng lúc | Policy được áp dụng hàng loạt hoặc min_age đã đạt | Stagger migration và điều chỉnh lịch |
| Snapshot biến mất sau delete | delete searchable snapshot mặc định xóa snapshot liên quan | Cấu hình delete_searchable_snapshot nếu cần giữ |
| ILM không chạy trên Serverless | ILM không được hỗ trợ ở deployment này | Dùng Data Stream Lifecycle |

### 14.1. Policy đã gắn nhưng index không được quản lý

Kiểm tra:
- index.lifecycle.name có đúng không.
- Policy có tồn tại không.
- Index có đang bị skip hoặc unmanaged không.
- Security role của user cập nhật policy có đủ quyền để ILM thực thi các action không.
- Cluster version có đồng nhất và hỗ trợ action đã cấu hình không.

ILM thực thi các operation theo quyền của user cập nhật policy gần nhất trong môi trường có security. Khi quyền user đó thay đổi hoặc bị thu hồi, lifecycle action có thể gặp lỗi quyền.

### 14.2. Policy update không phải lúc nào cũng áp dụng ngay

Khi index đã vào phase, ILM cache phase definition trong metadata. Nếu thay đổi policy không thể áp dụng an toàn ở phase đang chạy, index tiếp tục dùng định nghĩa đã cache. Hãy xem Explain API để biết index thực sự đang chạy action/step nào.

### 14.3. Áp dụng ILM cho index cũ

Khi gắn policy cho index đã tồn tại:
- Index có thể đã đủ tuổi cho nhiều phase.
- Các action nặng có thể bắt đầu gần như ngay lập tức.
- Nếu có nhiều index cũ, chúng có thể đồng loạt shrink/force merge.
- Dùng origination_date hoặc min_age khác nhau nếu cần kiểm soát lịch migration.
- Chạy thử một nhóm nhỏ trước khi áp dụng toàn bộ.

Có thể gắn policy vào một index hiện có bằng setting:

~~~http
PUT old-logs-000123/_settings
{
  "index.lifecycle.name": "logs-retention-policy"
}
~~~

Nếu policy có rollover action, index cần được cấu hình rollover alias tương ứng hoặc thuộc data stream phù hợp. Với index lịch sử không còn write target, hãy dùng policy riêng bỏ rollover action để tránh một action không thể thực hiện.

## 15. Thiết kế retention và dung lượng

### 15.1. Bắt đầu từ yêu cầu sản phẩm

Trước khi viết policy, xác định:
- Dữ liệu phải searchable trong bao lâu?
- Dữ liệu cần query nhanh trong khoảng thời gian nào?
- Có yêu cầu audit/compliance không?
- Khi nào được chuyển sang searchable snapshot?
- Khi nào được xóa?
- Snapshot phải giữ lâu hơn index không?
- RPO/RTO yêu cầu bao nhiêu?
- Chi phí storage và truy vấn được phân bổ ra sao?

Không chọn 30/90/365 ngày chỉ vì đó là ví dụ phổ biến. Retention phải đến từ yêu cầu dữ liệu và nghiệp vụ.

### 15.2. Rollover theo kích thước thay vì chỉ theo lịch

Rollover theo ngày có thể tạo nhiều index nhỏ khi ingest thấp. Rollover theo primary shard size giúp giới hạn shard size ổn định hơn. Có thể dùng max_age làm giới hạn tối đa để tránh index tồn tại quá lâu khi traffic thấp.

Kích thước shard mục tiêu phụ thuộc workload, hardware, mapping và query. Dải 10–50 GB thường được dùng làm điểm tham khảo, không phải ngưỡng bắt buộc.

### 15.3. Tính dung lượng theo retention

Một ước lượng sơ bộ:

`Dung lượng local ≈ ingest mỗi ngày × số ngày ở các tier local × hệ số replica/overhead`

Cần cộng thêm:
- Replica count.
- Lucene segments và merge overhead.
- Snapshot repository storage.
- Searchable snapshot cache.
- Tăng trưởng ingest.
- Dung lượng phục hồi/recovery.
- Temporary space khi shrink, force merge hoặc snapshot.

Không coi searchable snapshot làm dung lượng snapshot bằng 0; snapshot repository vẫn lưu dữ liệu và có chi phí lưu trữ/đọc.

### 15.4. Đặt replica theo availability

Hot/warm regular indices thường cần replica để chịu lỗi node. Cold regular index cũng có thể cần replica tùy SLO. Fully mounted searchable snapshots có khả năng phục hồi từ repository và thường không cần replica như index thường.

Giảm replica để tiết kiệm dung lượng phải đi kèm đánh giá availability, recovery và snapshot repository. Không xóa replica chỉ vì index đã cũ.

## 16. Quy trình rollout một ILM policy

Một quy trình triển khai có thể lặp lại:

1. Xác định retention và SLO search theo từng nhóm dữ liệu.
2. Chọn data stream hoặc alias rollover.
3. Thiết kế index template và mapping.
4. Tạo snapshot repository/SLM policy nếu dùng snapshot.
5. Tạo ILM policy với phase/actions tối thiểu cần thiết.
6. Áp dụng policy cho index template hoặc index.
7. Tạo data stream/write index đầu tiên.
8. Ghi dữ liệu thử và xác minh rollover.
9. Kiểm tra Explain API sau từng phase.
10. Thử snapshot restore, searchable snapshot và delete trong staging.
11. Rollout theo nhóm index nhỏ.
12. Theo dõi cluster health, allocation, ingest/search latency và storage.
13. Điều chỉnh policy bằng version/change review.
14. Giữ phương án rollback và snapshot recovery.

### 16.1. Không chỉnh policy production chỉ để ép phase chạy ngay

Nếu cần thử phase, tạo index lab hoặc policy lab có min_age ngắn và dữ liệu nhỏ. Không giảm min_age hàng loạt trên production chỉ để xác minh action; có thể kích hoạt force merge, shrink hoặc delete sớm ngoài dự kiến.

### 16.2. Xóa policy có chủ đích

Trước khi xóa policy:
- Liệt kê index/data stream đang tham chiếu.
- Chuyển index sang policy khác nếu cần.
- Xác nhận template không còn gắn policy cũ.
- Xác nhận không có action đang chạy.
- Không xóa policy chỉ vì muốn dừng một action lỗi; trước hết hiểu lifecycle state.

## 17. Tích hợp Java và Spring Data Elasticsearch

ILM thường được quản lý bằng API quản trị hoặc deployment automation. Ứng dụng Java không nên tự tạo/sửa policy mỗi lần khởi động.

### 17.1. Tách lifecycle provisioning khỏi business indexing

Một kiến trúc phù hợp:

- Infrastructure provisioning tạo snapshot repository, ILM policy và index template.
- Ứng dụng chỉ ghi vào data stream hoặc write alias đã được cấu hình.
- Ứng dụng không chọn backing index trực tiếp.
- Monitoring job theo dõi lifecycle và cảnh báo khi index stuck.
- Quy trình release thay đổi policy có version và rollback.

### 17.2. Ghi document vào data stream bằng Java API Client

Ví dụ khái niệm với Java API Client:

~~~java
// PSEUDOCODE: generated builder phụ thuộc Elasticsearch Java API Client version.
IndexRequest<LogDocument> request = IndexRequest.of(i -> i
    .index("logs-app-prod")
    .document(logDocument)
);

IndexResponse response = elasticsearchClient.index(request);
~~~

Producer ghi vào tên data stream. ILM quản lý backing indices phía sau. Ứng dụng không cần biết index backing hiện tại là .ds-logs-app-prod-....

### 17.3. Ghi qua write alias

~~~java
// PSEUDOCODE: generated builder phụ thuộc client version.
IndexRequest<OrderDocument> request = IndexRequest.of(i -> i
    .index("orders-write")
    .document(orderDocument)
);

IndexResponse response = elasticsearchClient.index(request);
~~~

Producer ghi qua alias. Rollover sẽ chuyển write alias sang index mới mà không cần sửa code caller.

### 17.4. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp repository và ElasticsearchOperations để lưu/search document. Với ILM:
- Mapping và index template có thể được provisioning trước bằng API quản trị.
- Repository nên trỏ tới tên data stream hoặc alias phù hợp với phiên bản và mapping.
- Không hardcode backing index dạng .ds-* hoặc orders-000001 trong entity/service.
- Nếu cần quản lý policy, dùng Java API Client hoặc deployment tooling riêng.
- Kiểm tra khả năng hỗ trợ data stream và alias trong version Spring Data đang dùng.

Pseudocode service:

~~~java
@Service
public class LogIngestionService {
    private final ElasticsearchOperations operations;

    public LogIngestionService(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public void ingest(LogDocument document) {
        // Index name được cấu hình là data stream/alias ổn định.
        operations.save(document, IndexCoordinates.of("logs-app-prod"));
    }
}
~~~

Đoạn code minh họa ý tưởng; xác minh mapping, IndexCoordinates và cách Spring Data tạo request theo phiên bản dependency thực tế.

### 17.5. Không để ứng dụng business tự chọn lifecycle policy

Policy là cấu hình vận hành ảnh hưởng nhiều index và có thể xóa dữ liệu. Không nhận policy name, phase, min_age hoặc backing index từ người dùng cuối. Thay đổi lifecycle phải đi qua deployment/operations workflow có review và quyền riêng.

## 18. Lab thực hành: lifecycle từ hot đến delete

**Môi trường:** Elasticsearch development/staging có ILM và các data tier phù hợp. Nếu lab dùng searchable snapshots, snapshot repository phải được đăng ký trước và có quyền đọc/ghi.

### Bước 1 — Tạo policy lab ngắn

Để kiểm tra rollover, có thể dùng ngưỡng nhỏ trong index lab:

~~~http
PUT _ilm/policy/lifecycle-lab-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "1gb",
            "max_age": "1d"
          }
        }
      },
      "delete": {
        "min_age": "3d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
~~~

Trong môi trường lab nhỏ, có thể dùng min_docs/điều kiện phù hợp để quan sát rollover. Không cần đợi dữ liệu thật đạt 1 GB nếu chỉ đang kiểm tra API.

### Bước 2 — Tạo template và data stream

~~~http
PUT _index_template/lifecycle-lab-template
{
  "index_patterns": [
    "lifecycle-lab-*"
  ],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "lifecycle-lab-policy"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        }
      }
    }
  }
}
~~~

~~~http
PUT _data_stream/lifecycle-lab-events
~~~

### Bước 3 — Nạp dữ liệu

~~~http
POST lifecycle-lab-events/_doc
{
  "@timestamp": "2026-11-29T08:00:00Z",
  "message": "Lifecycle lab event one"
}
~~~

Ghi thêm document để kiểm tra index và mapping.

### Bước 4 — Kiểm tra ILM

~~~http
GET lifecycle-lab-events/_ilm/explain
GET _ilm/status
GET _data_stream/lifecycle-lab-events
~~~

Quan sát policy name, phase, action và backing index.

### Bước 5 — Thử alias rollover riêng

Nếu cần học alias-based rollover, tạo policy/alias lab riêng như mục 8. Không dùng chung alias hoặc index production.

### Bước 6 — Quan sát các phase

Với policy đầy đủ, theo dõi:
- Hot: write index nhận document và rollover khi đạt ngưỡng.
- Warm: index cũ read-only, shrink/force merge nếu cấu hình.
- Cold: searchable snapshot fully mounted hoặc regular index chuyển cold.
- Frozen: partial searchable snapshot.
- Delete: index bị xóa khi đủ tuổi.

Không nên đợi đủ nhiều tháng chỉ để hoàn thành lab. Dùng policy lab với min_age ngắn và data tier/repository thử nghiệm phù hợp; không sửa retention policy production.

### Bước 7 — Dọn lab

~~~http
DELETE _data_stream/lifecycle-lab-events
DELETE _index_template/lifecycle-lab-template
DELETE _ilm/policy/lifecycle-lab-policy
~~~

Chỉ xóa tài nguyên do bạn tạo trong lab sau khi xác nhận không còn dữ liệu cần giữ.

## 19. Checklist trước khi đưa vào production

- [ ] Đã xác định retention theo yêu cầu nghiệp vụ/compliance.
- [ ] Đã chọn data stream hoặc alias rollover.
- [ ] Policy được gắn qua template hoặc index setting đúng.
- [ ] Rollover alias có write index hợp lệ nếu dùng alias.
- [ ] Rollover dùng ngưỡng shard size phù hợp.
- [ ] max_age được dùng như backstop nếu cần.
- [ ] min_age được hiểu theo rollover time khi index đã rollover.
- [ ] Phase min_age tăng theo thứ tự hợp lệ.
- [ ] Action của mỗi phase được hỗ trợ trên phiên bản cluster.
- [ ] Data tier node roles và capacity đã sẵn sàng.
- [ ] Shrink target hợp lệ với source shard count.
- [ ] Force merge chỉ chạy khi index đã ổn định và có capacity.
- [ ] Searchable snapshot repository đã đăng ký và kiểm thử.
- [ ] Frozen tier có node và cache phù hợp.
- [ ] Snapshot/SLM policy được thiết kế riêng.
- [ ] Delete action và delete_searchable_snapshot được hiểu rõ.
- [ ] Đã kiểm tra Explain API và retry procedure.
- [ ] Đã test index cũ và policy update trong staging.
- [ ] Đã đo storage, recovery, search latency và allocation.
- [ ] Ứng dụng ghi qua data stream/alias ổn định.
- [ ] Có owner, alerting, rollback và restore test.

## 20. Câu hỏi tự kiểm tra

1. ILM policy, phase và action khác nhau thế nào?
2. Vì sao ILM không phải cron job chạy đúng một thời điểm tuyệt đối?
3. Hot phase thường chứa action nào?
4. Warm phase phù hợp với workload nào?
5. Cold tier có thể lưu regular index hay searchable snapshot?
6. Frozen tier dùng partially mounted hay fully mounted searchable snapshot?
7. Data tiers khác gì phase của ILM?
8. Khi nào nên dùng data stream thay cho alias rollover?
9. Vì sao alias rollover cần is_write_index?
10. max_primary_shard_size khác max_age ở mục đích nào?
11. Vì sao rollover index rỗng thường bị bỏ qua?
12. min_age của index đã rollover được tính từ thời điểm nào?
13. Nếu gắn policy cho index cũ, điều gì có thể xảy ra?
14. Vì sao shrink target shard count phải tương thích source?
15. Force merge có thể gây áp lực tài nguyên như thế nào?
16. Migrate action liên hệ với tier preference ra sao?
17. Searchable snapshot action cần thành phần hạ tầng nào?
18. ILM và SLM khác nhau thế nào?
19. Explain API giúp chẩn đoán những trạng thái nào?
20. Vì sao ứng dụng không nên ghi trực tiếp vào backing index?
21. Khi nào nên dùng Data Stream Lifecycle thay ILM?
22. Làm thế nào giữ snapshot sau khi searchable snapshot index bị xóa?

### Bài tập tình huống

Một hệ thống observability ingest 300 GB log mỗi ngày, có 8 primary shard cho mỗi backing index. Log cần search nhanh trong 7 ngày, search chậm hơn trong 30 ngày tiếp theo, sau đó chỉ cần giữ để điều tra hiếm khi. Tổng retention là 365 ngày. Tổ chức có hot, warm, cold và frozen nodes cùng snapshot repository.

Hãy thiết kế:

1. Data stream và index template gắn ILM policy.
2. Rollover theo max_primary_shard_size và max_age.
3. Hot phase priority và write behavior.
4. Warm phase read-only, shrink và force merge.
5. Cold phase regular index hoặc fully mounted searchable snapshot.
6. Frozen phase partial searchable snapshot.
7. Delete phase sau 365 ngày.
8. SLM snapshot policy và yêu cầu restore.
9. min_age timeline tính từ rollover.
10. Explain API, alerting và retry khi migrate/searchable snapshot thất bại.
11. Dự tính local storage, snapshot storage, replica và cache.
12. Kiểm tra producer ghi qua data stream, không phụ thuộc backing index.

Giải thích vì sao policy phải cân bằng search latency, storage cost, availability và khả năng phục hồi dữ liệu.

## 21. Tài liệu tham khảo

- [Index lifecycle management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management) — tổng quan ILM và cách gắn policy vào index/data stream.
- [Index lifecycle phases and actions](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/index-lifecycle) — các phase, action và điều kiện chuyển phase.
- [Rollover](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/rollover) — điều kiện rollover và cách hoạt động với ILM.
- [Data tiers](https://www.elastic.co/docs/manage-data/lifecycle/data-tiers) — hot, warm, cold, frozen và content tier.
- [Searchable snapshot action](https://www.elastic.co/docs/reference/elasticsearch/index-lifecycle-actions/ilm-searchable-snapshot) — fully/partially mounted searchable snapshots.
- [Force merge action](https://www.elastic.co/docs/reference/elasticsearch/index-lifecycle-actions/ilm-forcemerge) — force merge và tác động hiệu năng.
- [Create or update lifecycle policy API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ilm-put-lifecycle) — tạo và cập nhật policy.
- [Explain lifecycle API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ilm-explain-lifecycle) — xem trạng thái ILM của index.
- [Manage time series data streams with ILM](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/tutorial-time-series-with-data-streams) — ví dụ data stream kết hợp ILM.
- [Data stream lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream) — lifecycle cho data stream và deployment hỗ trợ.

**Tiêu chí hoàn thành:** Người học thiết kế được ILM policy với các phase hot, warm, cold, frozen và delete; cấu hình rollover cho data stream hoặc alias; tính đúng min_age theo rollover time; chọn được shrink, force merge, data tier và searchable snapshot theo workload; phân biệt ILM với SLM/Data Stream Lifecycle; giám sát và xử lý lỗi bằng Explain API; đồng thời triển khai producer Java/Spring ghi qua data stream hoặc alias ổn định với retention, snapshot và rollback được kiểm soát.
