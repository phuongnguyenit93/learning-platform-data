# Rollover theo kích thước, tuổi và số lượng tài liệu

## 1. Vì sao cần rollover?

Một index Elasticsearch có thể tiếp tục nhận dữ liệu cho đến khi dung lượng và số document tăng rất lớn. Với log, metric, sự kiện ứng dụng và dữ liệu time-series, việc ghi mãi vào một index khiến shard ngày càng lớn, thao tác bảo trì khó kiểm soát và chi phí truy vấn tăng.

**Rollover** là thao tác chuyển write target sang một index mới khi index hiện tại thỏa các điều kiện đã đặt. Index cũ vẫn tồn tại để phục vụ tìm kiếm và được quản lý ở các giai đoạn lifecycle tiếp theo.

Ví dụ, ứng dụng ghi log qua alias `app-events-write`. Ban đầu alias trỏ tới `app-events-000001`. Khi primary shard lớn nhất đạt 40 GB hoặc index đủ 7 ngày tuổi, Elasticsearch tạo `app-events-000002` và chuyển write alias sang index mới. Ứng dụng tiếp tục ghi vào cùng alias mà không cần đổi tên index trong code.

Rollover thường kết hợp với Index Lifecycle Management (ILM). Với dữ liệu append-only như log và metric, data stream là lựa chọn phù hợp cho hệ thống mới; rollover có thể được quản lý tự động qua lifecycle policy.

Bài này tập trung vào ba nhóm điều kiện: kích thước, tuổi index và số lượng document. Điểm quan trọng là hiểu mỗi điều kiện đo trên toàn index hay trên primary shard lớn nhất.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích rollover và lý do cần xoay vòng index.
2. Phân biệt index alias, write index và data stream.
3. Hiểu các điều kiện max_primary_shard_size, max_size, max_age, max_docs và max_primary_shard_docs.
4. Phân biệt số liệu của primary shard với replica.
5. Kết hợp nhiều điều kiện max và min đúng semantics.
6. Tạo ILM policy có rollover action.
7. Bootstrap alias-based index đúng quy tắc đặt tên.
8. Tạo data stream và gắn lifecycle policy.
9. Kiểm tra điều kiện rollover bằng REST API và dry_run.
10. Theo dõi ILM, xử lý lỗi và benchmark ngưỡng rollover.

## 2. Rollover hoạt động như thế nào?

Rollover tạo index backing mới và chuyển write target sang index đó:

```mermaid
flowchart TD
    A["Ứng dụng ghi vào app-events-write"] --> B["app-events-000001<br/>write index"]
    B --> C{"Điều kiện rollover đạt?"}
    C -->|Chưa| B
    C -->|Đạt| D["Tạo app-events-000002"]
    D --> E["Chuyển write alias"]
    E --> F["app-events-000001<br/>index cũ, read/search"]
    E --> G["app-events-000002<br/>write index mới"]
    A --> G
```

Sau khi rollover:

- Index cũ vẫn giữ dữ liệu và có thể tiếp tục được search.
- Index mới trở thành write index.
- Alias hoặc data stream tiếp tục là tên đích mà ứng dụng sử dụng.
- ILM có thể chuyển index cũ sang warm, cold, frozen hoặc delete theo policy.

Rollover không tự xóa dữ liệu cũ. Việc retention và xóa index là hành động lifecycle riêng.

### 2.1. Rollover không đồng nghĩa tạo index theo ngày

Có thể đặt tên index có ngày, nhưng quyết định rollover nên dựa trên mục tiêu vận hành: giới hạn kích thước shard, số document và tuổi dữ liệu. Nếu lưu lượng thay đổi lớn, tạo index mỗi ngày cố định có thể sinh nhiều shard rất nhỏ vào ngày ít dữ liệu.

### 2.2. Rollover không di chuyển document

Rollover tạo write index mới. Document đã nằm trong index cũ vẫn ở đó; Elasticsearch không tự copy toàn bộ document cũ sang index mới. Alias hoặc data stream cho phép truy vấn nhiều backing indices như một logical target.

### 2.3. Rollover có thể xảy ra sau khi vượt ngưỡng

ILM kiểm tra điều kiện theo chu kỳ nền và rollover cần thời gian thực thi. Khi ingest liên tục, index có thể lớn hơn ngưỡng một khoảng trước khi thao tác hoàn tất. Hãy xem ngưỡng là mục tiêu kiểm soát kích thước, không phải hard limit tại từng byte hoặc document.

## 3. Các loại rollover target

Elasticsearch hỗ trợ rollover cho hai target chính:

| Target | Cách hoạt động | Use case |
| --- | --- | --- |
| Index alias | Alias trỏ tới một hoặc nhiều index và chỉ định write index | Hệ thống hiện có, index truyền thống |
| Data stream | Data stream quản lý backing indices và write index | Logs, metrics, events, time-series append-only |

### 3.1. Index alias

Alias là tên logic trỏ tới một hoặc nhiều index. Với rollover, một index được đánh dấu `is_write_index: true` để nhận thao tác ghi.

Ví dụ:

```http
GET /_alias/app-events-write
```

Alias có thể được dùng cho cả đọc và ghi. Khi rollover, index cũ vẫn thuộc alias; write index được chuyển sang index mới.

### 3.2. Data stream

Data stream gom các backing indices dưới một tên logical. Ứng dụng ghi vào tên data stream; Elasticsearch quản lý backing index nhận dữ liệu.

Data stream phù hợp với dữ liệu append-only có timestamp, ví dụ application logs, infrastructure metrics, audit events, security events và IoT telemetry.

Nếu cần update hoặc delete document cụ thể, có thể thao tác trực tiếp trên backing index theo quy tắc của data stream. Hãy xác nhận use case có phù hợp mô hình append-only trước khi chọn.

### 3.3. Nên chọn cách nào?

Với dự án mới lưu logs/metrics, ưu tiên xem xét data stream và index template. Với hệ thống alias-based đang chạy ổn định hoặc cần quản lý index theo mô hình cũ, tiếp tục dùng alias rollover là lựa chọn hợp lệ.

Elasticsearch Serverless không hỗ trợ ILM; data streams trong Serverless dùng Data Stream Lifecycle (DLM). Hãy kiểm tra loại deployment trước khi thiết kế policy.

## 4. Hiểu từng điều kiện rollover

Rollover action có thể dùng các điều kiện max và min. Một policy phải có ít nhất một điều kiện max.

| Điều kiện | Đo lường | Phạm vi |
| --- | --- | --- |
| max_primary_shard_size | Kích thước primary shard lớn nhất | Một primary shard lớn nhất |
| max_size | Tổng dung lượng các primary shard | Toàn index, deprecated từ Elasticsearch 9.3 |
| max_age | Thời gian từ lúc tạo index | Tuổi index |
| max_docs | Số document trong tất cả primary shard | Toàn index |
| max_primary_shard_docs | Số document ở primary shard có nhiều document nhất | Một primary shard lớn nhất |

Replica shard không được tính vào các điều kiện size và docs này.

### 4.1. Điều kiện max kết hợp theo OR

Nếu khai báo nhiều điều kiện max, chỉ cần **một điều kiện max đạt** là rollover có thể được kích hoạt, miễn mọi điều kiện min cũng đạt.

Ví dụ:

- Primary shard lớn nhất đạt 40 GB; hoặc
- Index đạt 7 ngày; hoặc
- Tổng document trên primary shards đạt 50 triệu.

Một trong ba điều kiện max đạt là đủ nếu không bị min condition chặn.

### 4.2. Điều kiện min kết hợp theo AND

Nếu khai báo nhiều điều kiện min, **tất cả điều kiện min phải đạt** trước khi rollover diễn ra.

Ví dụ có `min_docs: 1000` thì index phải có ít nhất 1.000 document, dù đã đạt `max_age` hoặc `max_primary_shard_size`.

### 4.3. Công thức logic

\[
Rollover =
(\text{ít nhất một max condition đạt})
\land
(\text{mọi min condition đạt})
\]

Nếu không có min condition, chỉ cần một max condition đạt, cùng các điều kiện hợp lệ khác của target.

## 5. Rollover theo kích thước

Kích thước là điều kiện phổ biến nhất khi mục tiêu là giữ primary shard ở mức có thể quản lý.

### 5.1. max_primary_shard_size

max_primary_shard_size kích hoạt rollover khi primary shard lớn nhất đạt ngưỡng.

Ví dụ:

```json
{
  "rollover": {
    "max_primary_shard_size": "40gb"
  }
}
```

Giả sử index có ba primary shards:

| Primary shard | Store size |
| --- | ---: |
| shard 0 | 22 GB |
| shard 1 | 39 GB |
| shard 2 | 18 GB |

Với ngưỡng 40 GB, index chưa đạt điều kiện. Khi shard 1 đạt hoặc vượt ngưỡng, điều kiện được thỏa.

Đây thường là điều kiện phù hợp hơn khi muốn kiểm soát kích thước shard, bởi một shard lớn có thể gây áp lực memory, recovery và search dù các shard còn lại nhỏ.

### 5.2. max_size

max_size tính tổng dung lượng của tất cả primary shards trong index. Ví dụ index có ba primary shard lần lượt 20 GB, 18 GB và 15 GB thì tổng primary size là 53 GB.

Tuy nhiên, max_size đã deprecated từ Elasticsearch 9.3. Với cấu hình mới, dùng max_primary_shard_size để kiểm soát shard lớn nhất. Với cluster cũ, kiểm tra tài liệu đúng phiên bản trước khi thay đổi policy.

### 5.3. Replica không được cộng vào điều kiện size

Nếu mỗi primary có một replica, tổng store size hiển thị trên cluster có thể gần gấp đôi phần primary. Rollover size conditions bỏ qua replica.

Ví dụ:

- Primary shard: 40 GB.
- Replica shard: 40 GB.
- Tổng disk của hai bản sao: khoảng 80 GB.
- max_primary_shard_size 40gb đã đạt ở primary.

Không dùng tổng disk có replica để tự suy ra trạng thái điều kiện rollover.

### 5.4. Vì sao nên theo dõi shard lớn nhất?

Các primary shard có thể không cân bằng hoàn toàn vì routing, dữ liệu và phân bố document. Theo dõi trung bình dung lượng có thể che khuất một shard quá lớn.

Với mục tiêu giữ shard trong vùng vận hành phù hợp, hãy xem kích thước từng primary shard và cấu hình ngưỡng dựa trên shard lớn nhất.

## 6. Rollover theo tuổi index

max_age kích hoạt rollover khi index đạt tuổi tối đa tính từ thời điểm tạo index.

Ví dụ:

```json
{
  "rollover": {
    "max_age": "7d"
  }
}
```

Nếu index được tạo vào ngày 1 và chưa rollover sau 7 ngày, điều kiện tuổi đạt. Trong ILM, max_age được tính từ creation time của index, kể cả khi index có origination date tùy chỉnh.

### 6.1. max_age không phải tuổi document

Document có thể chứa timestamp từ nhiều ngày trước hoặc timestamp đến muộn. max_age không đo timestamp của từng document; nó đo tuổi index.

Với dữ liệu event-time, timestamp của document và thời gian tạo backing index là hai khái niệm khác nhau.

### 6.2. max_age giúp giới hạn index ít dữ liệu

Một hệ thống ingest thấp có thể không bao giờ đạt ngưỡng size. max_age đóng vai trò giới hạn tuổi để index cũ vẫn được chuyển sang lifecycle tiếp theo.

Ví dụ, kết hợp size và age:

```json
{
  "rollover": {
    "max_primary_shard_size": "40gb",
    "max_age": "7d"
  }
}
```

Index rollover khi shard lớn nhất đạt 40 GB hoặc index đạt 7 ngày tuổi.

### 6.3. Không nhầm max_age với min_age của phase sau

Sau rollover, thời điểm rollover được lưu lại và dùng làm mốc tính min_age cho các phase ILM tiếp theo. Ví dụ delete phase có min_age 90d nghĩa là index cũ có thể được xóa sau 90 ngày kể từ lần rollover, không nhất thiết 90 ngày từ creation date ban đầu.

Trong khi đó, max_age của rollover action được tính từ thời điểm tạo index hiện tại.

## 7. Rollover theo số lượng document

Có hai cách đo số document, phục vụ hai mục tiêu khác nhau.

### 7.1. max_docs — tổng document của index

max_docs đếm document trên tất cả primary shards của index.

Ví dụ:

```json
{
  "rollover": {
    "max_docs": 50000000
  }
}
```

Nếu index có ba primary shards và tổng số document trên các primary đạt 50 triệu, điều kiện đạt.

Document trong replica không được cộng thêm. Document được thêm từ lần refresh gần nhất chưa được tính vào document count của điều kiện này.

### 7.2. max_primary_shard_docs — số document ở shard lớn nhất

max_primary_shard_docs kích hoạt rollover khi primary shard có nhiều document nhất đạt ngưỡng.

Ví dụ:

```json
{
  "rollover": {
    "max_primary_shard_docs": 20000000
  }
}
```

Giả sử ba primary shards có:

| Shard | Document count |
| --- | ---: |
| shard 0 | 12 triệu |
| shard 1 | 20 triệu |
| shard 2 | 11 triệu |

Điều kiện đã đạt vì shard 1 có 20 triệu document.

### 7.3. Vì sao cần hai điều kiện docs?

max_docs kiểm soát tổng số document trên index. max_primary_shard_docs kiểm soát shard có nhiều document nhất, hữu ích khi phân bố không đồng đều hoặc muốn tránh một shard chứa quá nhiều document.

Nếu mục tiêu là bảo vệ shard, điều kiện per-primary thường sát mục tiêu hơn.

### 7.4. Ngưỡng tích hợp 200 triệu document trên một shard

Elasticsearch có ngưỡng rollover tích hợp nếu bất kỳ shard nào chứa từ 200.000.000 document trở lên. Đây là giới hạn bảo vệ; đặt max_primary_shard_docs cao hơn 200 triệu không làm tăng giới hạn hiệu quả.

Một shard thường đạt giới hạn dung lượng trước ngưỡng document này, nhưng dữ liệu có thể rất nhỏ và nén tốt nên cần theo dõi cả hai chỉ số.

## 8. Những lưu ý quan trọng về document count

### 8.1. Document chưa refresh chưa được tính vào max_docs

Elasticsearch là near-real-time. Document mới ghi vào nhưng chưa được refresh có thể chưa xuất hiện trong số đếm mà rollover action sử dụng.

Nếu ingest tốc độ cao, số document thực tế có thể vượt ngưỡng một khoảng trước khi điều kiện được đánh giá.

### 8.2. Không tính replica

Điều kiện docs chỉ dùng số liệu primary. Không cộng document count của replica khi tính ngưỡng.

### 8.3. Document count không phải số event nghiệp vụ

Một document có thể được update nhiều lần, hoặc một event có thể tạo nhiều document. Rollover đo document trong index, không hiểu ý nghĩa event của ứng dụng.

Nếu muốn giới hạn số event nghiệp vụ, cần xác định cách ứng dụng biểu diễn event thành document và chọn threshold tương ứng.

### 8.4. Deleted documents và thống kê Lucene

Các API thống kê document có thể hiển thị thêm deleted docs hoặc chỉ số live docs theo từng endpoint. Khi đối chiếu số liệu, cần biết field đang đọc có tính deleted docs không. Không dùng một con số từ dashboard rồi mặc định nó giống chính xác điều kiện rollover.

## 9. Chọn ngưỡng rollover

Ngưỡng phù hợp phụ thuộc kích thước document, số primary shards, tốc độ ingest, retention và khả năng của node.

Một số hướng dẫn thực hành:

- Theo dõi primary shard lớn nhất, không chỉ tổng index size.
- Dùng size làm ngưỡng chính nếu cần giữ shard trong giới hạn dung lượng.
- Dùng age làm giới hạn trên cho index ít dữ liệu.
- Dùng document count nếu kích thước document nhỏ nhưng số lượng document lớn.
- Tránh quá nhiều primary shards nhỏ.
- Dành headroom cho thời gian ILM kiểm tra và rollover hoàn tất.

Elastic thường đưa ra khoảng 10–50 GB như vùng kích thước shard được khuyến nghị trong nhiều workload, nhưng đây không phải một ngưỡng bắt buộc cho mọi cluster. Search workload, hardware, document size, replica và recovery objective đều ảnh hưởng.

### 9.1. Ví dụ theo tốc độ ingest

Giả sử ứng dụng tạo 5 GB primary data mỗi ngày và muốn mỗi shard gần 35 GB. Có thể bắt đầu benchmark với:

- max_primary_shard_size 35gb.
- max_age 14d.
- max_primary_shard_docs theo số document/shard dự kiến.

Nếu lưu lượng giảm, max_age giúp index không tồn tại quá lâu. Nếu lưu lượng tăng, size condition rollover sớm hơn.

### 9.2. Chọn số primary shards trước khi chọn ngưỡng

Rollover không tự sửa thiết kế shard count. Nếu một index có quá nhiều primary shards, nó có thể rollover thường xuyên và tạo nhiều shard nhỏ. Nếu có quá ít shard, mỗi primary có thể quá lớn.

Ước tính tổng ingest trong vòng đời write index và chia theo số primary shards dự kiến. Sau đó kiểm tra bằng dữ liệu thật và điều chỉnh.

### 9.3. Tránh tạo index nhỏ liên tục

Với workload ít dữ liệu, chỉ dùng max_age có thể tạo backing indices nhỏ. Có thể dùng min_docs hoặc min_primary_shard_size để ngăn rollover khi chưa đủ dữ liệu.

Nhưng min condition cũng có thể làm index tồn tại lâu hơn mong muốn. Chọn nó theo retention, yêu cầu time-series và chi phí shard.

## 10. Cấu hình ILM policy cho rollover

ILM policy mô tả hành động lifecycle của index. Rollover action chỉ được cấu hình trong hot phase.

Ví dụ policy kết hợp size, age, document count và min_docs:

```http
PUT /_ilm/policy/app-events-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "40gb",
            "max_age": "7d",
            "max_docs": 50000000,
            "max_primary_shard_docs": 20000000,
            "min_docs": 1000
          }
        }
      }
    }
  }
}
```

Diễn giải:

- Rollover nếu primary shard lớn nhất đạt 40 GB; hoặc index đạt 7 ngày; hoặc tổng primary documents đạt 50 triệu; hoặc primary shard nhiều document nhất đạt 20 triệu.
- Nhưng index phải có ít nhất 1.000 document.
- Replica không ảnh hưởng các điều kiện size/docs.

### 10.1. Điều kiện min_docs

min_docs giúp tránh rollover index rất ít dữ liệu chỉ vì tuổi index đã đạt. Nếu muốn rollover cả index rỗng, policy có thể đặt min_docs 0. Hành vi mặc định là không rollover index rỗng.

### 10.2. Policy chỉ chứa hot phase

Ví dụ trên chỉ minh họa rollover. Một policy production có thể thêm warm, cold, frozen và delete phase theo retention, storage tier và yêu cầu truy vấn.

Không thêm delete phase nếu chưa xác định thời hạn lưu trữ và yêu cầu pháp lý/nghiệp vụ của dữ liệu.

### 10.3. Kiểm tra policy

```http
GET /_ilm/policy/app-events-policy
```

Xác minh policy được lưu đúng và có ít nhất một max condition.

## 11. Alias-based rollover: điều kiện bắt buộc

Nếu dùng index alias, cần thỏa ba điều kiện:

1. Tên index có suffix số, ví dụ `app-events-000001`.
2. Index setting `index.lifecycle.rollover_alias` trỏ tới alias cần rollover.
3. Alias đánh dấu index hiện tại là write index bằng `is_write_index: true`.

Ví dụ cấu hình index ban đầu:

```http
PUT /app-events-000001
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "index.lifecycle.name": "app-events-policy",
    "index.lifecycle.rollover_alias": "app-events-write"
  },
  "mappings": {
    "properties": {
      "@timestamp": {
        "type": "date"
      },
      "event_id": {
        "type": "keyword"
      },
      "message": {
        "type": "text"
      }
    }
  },
  "aliases": {
    "app-events-write": {
      "is_write_index": true
    }
  }
}
```

Tên index có hậu tố -000001, setting rollover alias khớp alias và alias trỏ write index.

### 11.1. Vì sao cần write index?

Nếu alias trỏ tới nhiều index, Elasticsearch cần biết index nào nhận document mới. Nếu không có write index rõ ràng, thao tác ghi qua alias có thể thất bại hoặc không có semantics như ứng dụng mong đợi.

### 11.2. Tên index phải tăng được

Với alias rollover, tên write index cần có phần số ở cuối để Elasticsearch tạo tên kế tiếp, ví dụ:

- `app-events-000001`
- `app-events-000002`
- `app-events-000003`

Không đặt tên index bootstrap tùy ý như `app-events-current` nếu muốn dùng cơ chế tự tăng suffix.

## 12. Dùng index template cho alias rollover

Trong production, nên quản lý settings và mappings qua index template để index mới tạo ra khi rollover nhận cùng cấu hình.

Ví dụ:

```http
PUT /_index_template/app-events-template
{
  "index_patterns": [
    "app-events-*"
  ],
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1,
      "index.lifecycle.name": "app-events-policy",
      "index.lifecycle.rollover_alias": "app-events-write"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "event_id": {
          "type": "keyword"
        },
        "message": {
          "type": "text"
        }
      }
    }
  },
  "priority": 100
}
```

Tạo index bootstrap sau khi policy và template đã có:

```http
PUT /app-events-000001
{
  "aliases": {
    "app-events-write": {
      "is_write_index": true
    }
  }
}
```

Index đầu tiên nhận alias write. Khi rollover, index mới khớp template nên có mapping/settings cần thiết.

### 12.1. Thứ tự triển khai

1. Tạo ILM policy.
2. Tạo index template chứa lifecycle settings.
3. Tạo index bootstrap có alias write.
4. Ghi dữ liệu qua alias.
5. Kiểm tra ILM explain và rollover conditions.

### 12.2. Ứng dụng luôn ghi vào alias

Ví dụ ghi document:

```http
POST /app-events-write/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "event_id": "evt-001",
  "message": "User signed in"
}
```

Ứng dụng không cần biết backing index hiện tại là app-events-000001 hay app-events-000002.

## 13. Data stream và rollover

Với data stream, không cần tự tạo write alias. Data stream giữ write backing index và rollover sẽ tạo backing index kế tiếp.

Ví dụ policy:

```http
PUT /_ilm/policy/app-logs-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "40gb",
            "max_age": "1d"
          }
        }
      }
    }
  }
}
```

Tạo index template:

```http
PUT /_index_template/app-logs-template
{
  "index_patterns": [
    "app-logs-prod"
  ],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "app-logs-policy"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "service": {
          "type": "keyword"
        },
        "message": {
          "type": "text"
        }
      }
    }
  }
}
```

Tạo data stream:

```http
PUT /_data_stream/app-logs-prod
```

Ghi document qua tên data stream:

```http
POST /app-logs-prod/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "service": "checkout",
  "message": "Payment request accepted"
}
```

Data stream được thiết kế cho dữ liệu append-only. Với Elastic Stack deployment có ILM, lifecycle policy quản lý rollover. Với Serverless, dùng data stream lifecycle theo khả năng của deployment.

## 14. Rollover thủ công bằng API

Rollover API hữu ích để kiểm tra điều kiện hoặc thực hiện một thao tác được kiểm soát. Trong vận hành thường xuyên, để ILM quản lý tự động khi policy đã cấu hình.

Kiểm tra điều kiện bằng dry run:

```http
POST /app-events-write/_rollover?dry_run=true
{
  "conditions": {
    "max_primary_shard_size": "40gb",
    "max_age": "7d",
    "max_docs": 50000000
  }
}
```

dry_run=true kiểm tra điều kiện nhưng không tạo index mới. Response có trạng thái từng condition, tên old/new index dự kiến và cờ rolled_over.

Thực hiện rollover có điều kiện:

```http
POST /app-events-write/_rollover
{
  "conditions": {
    "max_primary_shard_size": "40gb",
    "max_age": "7d",
    "max_docs": 50000000
  }
}
```

API chỉ rollover nếu điều kiện được thỏa. Nếu bỏ conditions, API có thể thực hiện rollover vô điều kiện; hãy thận trọng khi dùng.

### 14.1. Khi nào dùng API và khi nào dùng ILM?

| Cách | Mục đích |
| --- | --- |
| ILM policy | Rollover tự động, nhất quán theo lifecycle |
| Rollover API với conditions | Kiểm thử hoặc thao tác thủ công có điều kiện |
| Rollover API với dry_run | Xác minh điều kiện mà không thay đổi index |

Không để script cron và ILM cùng điều khiển rollover của một target nếu không có thiết kế phối hợp rõ ràng.

## 15. Kiểm tra size và docs trước rollover

Dùng Cat APIs để quan sát số liệu.

### 15.1. Tổng size primary của index

```http
GET /_cat/indices/app-events-*?v&h=index,docs.count,pri,rep,pri.store.size,store.size
```

- pri.store.size: tổng dung lượng primary shards.
- store.size: dung lượng gồm primary và replica.
- docs.count: số document được hiển thị cho index.
- pri và rep: số primary và replica shard.

### 15.2. Kích thước từng shard

```http
GET /_cat/shards/app-events-*?v&h=index,shard,prirep,docs,store,node
```

Dùng prirep để phân biệt primary (p) và replica (r). Với max_primary_shard_size, tập trung vào các dòng primary và tìm shard có store size lớn nhất.

### 15.3. Đếm document theo primary shard

Cột docs trong Cat Shards giúp quan sát số document từng shard. Chỉ so sánh primary shards khi phân tích điều kiện rollover; replica là bản sao, không cộng thêm.

### 15.4. Đọc số liệu đúng thời điểm

Các API thống kê phản ánh trạng thái index tại thời điểm gọi. Document mới chưa refresh, merge đang chạy và indexing traffic có thể làm số liệu thay đổi. Hãy ghi thời điểm lấy mẫu khi benchmark.

## 16. Theo dõi ILM và rollover

### 16.1. Explain lifecycle

Kiểm tra trạng thái lifecycle của index:

```http
GET /app-events-*/_ilm/explain
```

Response cho biết index có đang được ILM quản lý, phase, action, step và lỗi nếu có. Dùng API này khi index chưa rollover dù số liệu có vẻ đã đạt ngưỡng.

### 16.2. Kiểm tra ILM service

```http
GET /_ilm/status
```

Nếu ILM bị dừng hoặc không hoạt động, policy có thể không thực thi các bước rollover. Kiểm tra cluster health và trạng thái ILM trước khi thay đổi policy.

### 16.3. Kiểm tra alias

```http
GET /_alias/app-events-write
```

Xác minh write index và alias mapping. Với alias rollover, index phải có setting index.lifecycle.rollover_alias trùng tên alias.

### 16.4. Kiểm tra policy đã gắn

```http
GET /_ilm/policy/app-events-policy
```

Kiểm tra tên policy, rollover conditions và các phase. Một policy tồn tại trong cluster chưa có nghĩa index đã được gắn policy.

## 17. ILM phase sau rollover

Rollover thường là bước đầu của lifecycle cho dữ liệu time-series.

Một policy đầy đủ có thể:

- Hot: nhận dữ liệu và rollover.
- Warm: tối ưu lưu trữ, có thể giảm replica hoặc force merge theo workload.
- Cold: lưu trữ ít truy cập hơn.
- Frozen: dùng searchable snapshot trong kiến trúc hỗ trợ.
- Delete: xóa index khi hết retention.

Ví dụ minh họa hot và delete:

```http
PUT /_ilm/policy/app-events-retention
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "40gb",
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
```

min_age 90d của delete phase được tính từ rollover time của index đã rollover. Policy này minh họa retention 90 ngày sau rollover; hãy kiểm tra yêu cầu lưu trữ thực tế trước khi áp dụng.

## 18. Ảnh hưởng của rollover đến truy vấn

Khi ứng dụng tìm kiếm qua alias hoặc data stream, query có thể đi qua nhiều backing indices. Số lượng backing indices tăng theo thời gian, vì vậy cần kết hợp rollover với retention và lifecycle.

### 18.1. Alias đọc qua nhiều index

Alias có thể trỏ tới index cũ và index write mới. Truy vấn qua alias sẽ tìm trên các index mà alias bao phủ, tùy filter/routing của alias.

### 18.2. Data stream truy vấn qua backing indices

Ứng dụng dùng tên data stream. Elasticsearch xử lý truy vấn qua các backing indices thuộc stream.

### 18.3. Rollover không thay thế retention

Nếu không có policy xóa hoặc lưu trữ, index cũ vẫn tiếp tục tồn tại. Sau nhiều tháng, số backing indices và disk usage vẫn tăng. Cần có chiến lược retention rõ ràng.

## 19. Tối ưu shard size và số lượng shard

Rollover thường giúp giữ shard size ổn định, nhưng ngưỡng không thể chọn tách rời số primary shards.

Ví dụ index có ba primary shards và mỗi shard khoảng 40 GB. Tổng primary store có thể gần 120 GB. Khi primary shard lớn nhất đạt 40 GB, rollover tạo index mới.

Nếu tăng primary shard count lên sáu mà ingest volume giữ nguyên, mỗi shard có thể nhỏ hơn nhiều và index rollover có thể diễn ra thường xuyên hơn theo điều kiện per-primary.

### 19.1. Cân bằng giữa quá lớn và quá nhỏ

Shard quá lớn có thể làm recovery, relocation và merge nặng. Quá nhiều shard nhỏ tăng overhead cluster và search fan-out.

### 19.2. Chọn ngưỡng dựa trên recovery objective

Một shard cần được phục hồi trong thời gian chấp nhận được. Kích thước shard nên phù hợp network, disk throughput, CPU và thời gian recovery mà hệ thống yêu cầu.

### 19.3. Dùng document count khi document nhỏ

Với document rất nhỏ, shard có thể chứa rất nhiều document trước khi đạt size threshold. max_primary_shard_docs giúp kiểm soát số document trên shard trong tình huống này.

## 20. Troubleshooting: vì sao chưa rollover?

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Đã đủ tuổi nhưng không rollover | Index rỗng hoặc min_docs chưa đạt | ILM explain, policy conditions |
| Tổng store size lớn nhưng chưa rollover | Replica được cộng vào store.size hoặc max_primary_shard_size chưa đạt | Cat shards, chỉ xem primary |
| Tổng docs đạt nhưng chưa rollover | max_primary_shard_docs khác ngưỡng hoặc document chưa refresh | Cat shards và refresh state |
| Alias không rollover | Alias thiếu write index hoặc setting sai | Get alias và index settings |
| Index không được ILM quản lý | Policy chưa gắn hoặc template không áp dụng | ILM explain và get settings |
| Tên index không hợp lệ | Không có suffix số phù hợp alias rollover | Kiểm tra index naming |
| ILM có error step | Lỗi quyền, allocation hoặc action | ILM explain |
| Rollover chậm hơn ngưỡng | ILM chạy nền, ingest tiếp tục trong lúc chờ | Theo dõi ILM và tốc độ ingest |

### 20.1. Kiểm tra index settings

```http
GET /app-events-000001/_settings?filter_path=*.settings.index.lifecycle
```

Xác minh index.lifecycle.name và index.lifecycle.rollover_alias.

### 20.2. Xem ILM explain

```http
GET /app-events-000001/_ilm/explain
```

Đọc phase, action, step, failed_step và step_info nếu có. Sửa nguyên nhân gốc rồi mới retry failed step theo hướng dẫn của phiên bản.

### 20.3. Kiểm tra allocation và cluster health

Rollover cần tạo index mới và allocate shard. Nếu cluster thiếu disk, shard không allocate được hoặc cluster đang có vấn đề, hành động có thể chậm hoặc thất bại.

```http
GET /_cluster/health
GET /_cat/allocation?v
GET /_cat/shards/app-events-*?v
```

## 21. Benchmark ngưỡng rollover

Không chọn ngưỡng chỉ theo ví dụ 50 GB. Hãy thu thập tốc độ ingest và kích thước thực tế.

Một benchmark nên ghi:

- Document ingest mỗi giây.
- Bytes primary data tăng mỗi giờ/ngày.
- Kích thước primary shard lớn nhất.
- Documents trên primary shard lớn nhất.
- Thời gian ILM phát hiện điều kiện và hoàn tất rollover.
- Thời gian tạo/allocate shard mới.
- Search latency trước và sau rollover.
- Disk headroom trong lúc rollover.
- Recovery time và merge activity.

### 21.1. Tính tốc độ tăng dung lượng

Nếu primary data tăng trung bình `r` GB/ngày và muốn rollover gần `S` GB, thời gian dự kiến để đạt ngưỡng size:

\[
T \approx \frac{S}{r}
\]

Ví dụ tăng 5 GB/ngày và mục tiêu 40 GB thì khoảng 8 ngày. Dùng max_age để giới hạn tuổi trong giai đoạn ingest thấp.

### 21.2. Ước lượng document count

Nếu trung bình `q` document/ngày và muốn shard có tối đa `D` document:

\[
T_{\text{docs}} \approx \frac{D}{q}
\]

Đây là ước lượng. Document update/delete, refresh và phân phối routing có thể làm số liệu thực khác.

### 21.3. Dùng dữ liệu production-like

Benchmark với document size, mapping, routing, replica, ingest concurrency và query pattern tương tự production. Dữ liệu giả có kích thước đồng nhất có thể không phản ánh phân bố thực.

## 22. Lab thực hành

Lab dùng alias `app-events-lab-write` và policy rollover theo size, age, docs.

### Bài A — Tạo policy nhỏ cho lab

```http
PUT /_ilm/policy/app-events-lab-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "5mb",
            "max_age": "1d",
            "max_docs": 1000
          }
        }
      }
    }
  }
}
```

Ngưỡng nhỏ chỉ dùng lab. Không sao chép vào production.

### Bài B — Tạo template

```http
PUT /_index_template/app-events-lab-template
{
  "index_patterns": [
    "app-events-lab-*"
  ],
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "index.lifecycle.name": "app-events-lab-policy",
      "index.lifecycle.rollover_alias": "app-events-lab-write"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "text"
        }
      }
    }
  }
}
```

### Bài C — Bootstrap index

```http
PUT /app-events-lab-000001
{
  "aliases": {
    "app-events-lab-write": {
      "is_write_index": true
    }
  }
}
```

### Bài D — Index document

```http
POST /app-events-lab-write/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "message": "Rollover lab event 1"
}
```

Gửi thêm document để đạt ngưỡng docs hoặc size trong lab. max_age cần thời gian thực để đạt nếu không chỉnh điều kiện.

### Bài E — Kiểm tra điều kiện

```http
POST /app-events-lab-write/_rollover?dry_run=true
{
  "conditions": {
    "max_primary_shard_size": "5mb",
    "max_age": "1d",
    "max_docs": 1000
  }
}
```

Ghi lại condition nào trả true/false. Không dự đoán kết quả trước khi gọi cluster.

### Bài F — Thực hiện rollover có điều kiện

Nếu dry run cho thấy điều kiện đã đạt, có thể thực hiện request rollover có điều kiện hoặc chờ ILM xử lý. Kiểm tra alias sau thao tác:

```http
GET /_alias/app-events-lab-write
GET /_cat/indices/app-events-lab-*?v
```

### Bài G — Kiểm tra ILM

```http
GET /app-events-lab-*/_ilm/explain
```

Xác minh index cũ được quản lý và index mới nhận lifecycle settings.

### Bài H — Ghi kết quả

| Thử nghiệm | Giá trị quan sát |
| --- | --- |
| Primary shard size trước rollover | … |
| Primary shard docs trước rollover | … |
| Index age | … |
| max condition đạt | … |
| min condition đạt | … |
| Tên index cũ | … |
| Tên index mới | … |
| Write alias sau rollover | … |
| ILM phase/action/step | … |

Ghi response thực tế của cluster.

## 23. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng max_size cho cấu hình mới | Dùng field đã deprecated trong Elasticsearch 9.3 | Ưu tiên max_primary_shard_size |
| Nhầm max_size với shard lớn nhất | Dự đoán sai thời điểm rollover | Phân biệt tổng primary size và largest primary |
| Cộng replica vào size condition | Tính ngưỡng sai | Chỉ dùng primary shard metrics |
| Dùng max_docs như số docs của shard lớn nhất | Không kiểm soát được shard skew | Dùng max_primary_shard_docs nếu cần |
| Nghĩ max_age dựa trên timestamp | Rollover sai kỳ vọng | Hiểu age theo creation time |
| Quên min_docs | Rollover bị chặn | Kiểm tra tất cả min conditions |
| Mong index rỗng rollover theo age | Index không rollover theo mặc định | Dùng min_docs: 0 nếu thật sự cần |
| Alias thiếu write index | Ghi hoặc rollover thất bại | Đánh dấu is_write_index |
| Tên bootstrap không có số cuối | Không thể tự tăng tên index theo quy tắc alias rollover | Dùng suffix số, ví dụ 000001 |
| Thiếu rollover_alias setting | ILM không biết alias cần rollover | Gắn index.lifecycle.rollover_alias |
| Ghi trực tiếp vào backing index | Ứng dụng phụ thuộc tên index cụ thể | Ghi qua alias hoặc data stream |
| Chỉ rollover mà không retention | Index cũ tích lũy mãi | Thiết kế warm/cold/delete |
| Cron và ILM cùng rollover | Tạo thao tác cạnh tranh | Chọn một cơ chế điều khiển |
| Chọn ngưỡng quá thấp | Nhiều shard nhỏ | Benchmark ingest và shard size |

## 24. Checklist trước khi triển khai

- [ ] Chọn alias hay data stream theo use case.
- [ ] Xác định dữ liệu có append-only không.
- [ ] Ước tính ingest bytes/ngày và docs/ngày.
- [ ] Chọn số primary shards hợp lý.
- [ ] Xác định ngưỡng max_primary_shard_size.
- [ ] Xác định max_age cho workload ingest thấp.
- [ ] Chọn max_docs hoặc max_primary_shard_docs khi cần.
- [ ] Hiểu replica không được tính vào rollover size/docs.
- [ ] Kiểm tra max_size nếu cluster còn phiên bản cũ; ưu tiên field mới.
- [ ] Kiểm tra điều kiện min_* có chặn rollover không.
- [ ] Kiểm tra hành vi index rỗng.
- [ ] Gắn ILM policy vào template/index.
- [ ] Với alias, cấu hình rollover_alias và write index.
- [ ] Bootstrap index có suffix số.
- [ ] Dùng dry_run trước khi thao tác thủ công.
- [ ] Theo dõi Cat Indices, Cat Shards và ILM Explain.
- [ ] Dành disk headroom cho index mới, merge và recovery.
- [ ] Có retention policy cho index cũ.
- [ ] Benchmark với dữ liệu và traffic gần production.
- [ ] Ghi lại version Elasticsearch và API/condition đang dùng.

## 25. Câu hỏi tự kiểm tra

1. Rollover là gì và giải quyết vấn đề nào?
2. Index alias khác data stream ra sao?
3. Vì sao alias rollover cần write index?
4. Tên index bootstrap cần đáp ứng quy tắc nào?
5. max_primary_shard_size đo kích thước nào?
6. max_size khác max_primary_shard_size ở điểm nào?
7. Vì sao không cộng replica vào rollover size?
8. max_age được tính từ thời điểm nào?
9. max_docs khác max_primary_shard_docs ra sao?
10. Document chưa refresh ảnh hưởng max_docs thế nào?
11. Vì sao Elasticsearch có ngưỡng 200 triệu docs/shard?
12. Khi có nhiều max conditions, điều kiện kết hợp theo logic nào?
13. Nhiều min conditions kết hợp theo logic nào?
14. Vì sao index rỗng không rollover theo mặc định?
15. min_docs: 0 thay đổi hành vi gì?
16. Khi nào nên dùng max_age cùng max_primary_shard_size?
17. Vì sao time-based rollover có thể tạo shard nhỏ?
18. ILM rollover action được đặt trong phase nào?
19. Index template hỗ trợ rollover như thế nào?
20. Data stream có lợi thế gì cho logs và metrics?
21. dry_run của rollover API có tác dụng gì?
22. Dùng API nào để xem kích thước từng primary shard?
23. Dùng API nào để xem ILM step và lỗi?
24. Vì sao rollover cần đi cùng retention policy?
25. Những số liệu nào cần đo trước khi chọn ngưỡng production?

**Ghi nhớ:** Rollover tạo write index mới khi điều kiện đạt. Với điều kiện size, max_primary_shard_size đo primary shard lớn nhất, còn max_size đo tổng primary size và đã deprecated từ Elasticsearch 9.3. max_age đo tuổi index từ creation time; max_docs đo tổng document trên primary shards, còn max_primary_shard_docs đo shard có nhiều document nhất. Nhiều điều kiện max kết hợp OR, mọi điều kiện min phải đạt. Dùng ILM hoặc data stream lifecycle để tự động hóa, kiểm tra bằng dry run và theo dõi trạng thái thực tế trước khi chọn ngưỡng production.

## Tài liệu tham khảo

- [ILM Rollover action — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/index-lifecycle-actions/ilm-rollover)
- [Index rollover and routing allocation — Elastic Docs](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/rollover)
- [Rollover API — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-rollover)
- [Manage time-series data with data streams — Elastic Docs](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/tutorial-time-series-with-data-streams)
- [Data stream lifecycle settings — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/data-stream-lifecycle-settings)

Tên field, điều kiện tương thích và khả năng lifecycle có thể thay đổi theo phiên bản hoặc loại deployment. Luôn xác nhận tài liệu đúng với cluster đang chạy.
