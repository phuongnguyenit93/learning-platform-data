# Phân biệt ILM của Elasticsearch với công cụ chính sách của OpenSearch

## Mục tiêu

Jaeger lưu trace vào các index có thể tăng liên tục theo lưu lượng và thời gian. Nếu không quản lý vòng đời index, cluster sẽ tích lũy dữ liệu cũ, tốn dung lượng, làm tăng chi phí snapshot, recovery và truy vấn. Elasticsearch và OpenSearch đều có cơ chế tự động quản lý index theo tuổi, kích thước hoặc số document, nhưng chúng dùng hai hệ thống chính sách khác nhau:

- **Index Lifecycle Management (ILM)** là cơ chế quản lý vòng đời index của Elasticsearch, dùng các phase chuẩn như `hot`, `warm`, `cold`, `frozen` và `delete`.
- **Index State Management (ISM)** là plugin quản lý vòng đời index của OpenSearch, dùng state, action và transition do người vận hành định nghĩa.

Trong Jaeger v2, cả Elasticsearch và OpenSearch đều là storage backend được hỗ trợ. Tuy nhiên, cách tích hợp lifecycle không nên được xem là một cấu hình có thể sao chép nguyên trạng giữa hai sản phẩm. Jaeger có tài liệu tích hợp rollover với Elasticsearch ILM; OpenSearch ISM là cơ chế riêng ở phía OpenSearch và cần được cấu hình theo index pattern, alias và phiên bản OpenSearch thực tế.

Sau bài học, bạn có thể:

- Phân biệt ILM và ISM về mô hình, API, cách chuyển trạng thái và cấu hình.
- Hiểu rollover, retention, read-only, snapshot và delete ở cấp index.
- Cấu hình ví dụ ILM cho Elasticsearch và policy ISM cho OpenSearch.
- Xác định Jaeger đang tạo index theo ngày hay dùng read/write alias.
- Áp dụng policy cho các index span, service và dependency phù hợp.
- Tránh để Jaeger index cleaner, cron rollover và lifecycle policy cùng quản lý một index.
- Kiểm tra policy execution, alias và lỗi retention mà không làm mất trace ngoài dự kiến.

## Vì sao Jaeger cần quản lý vòng đời index?

Jaeger ghi span vào storage backend để phục vụ truy vấn theo Trace ID, service, operation, thời gian và tags. Với Elasticsearch/OpenSearch, dữ liệu được tổ chức thành các index. Khi ingest liên tục, số document và dung lượng index tăng dần.

Lifecycle policy thường giải quyết ba nhu cầu:

1. **Rollover:** chuyển ghi sang index mới khi index hiện tại đạt ngưỡng tuổi, dung lượng hoặc số document.
2. **Tối ưu index cũ:** chuyển sang trạng thái ít ghi, read-only, giảm replica hoặc force merge khi phù hợp.
3. **Retention:** xóa index sau thời gian lưu trữ được quy định.

Lifecycle policy thao tác ở cấp index. Khi action delete chạy, toàn bộ dữ liệu của index đó bị xóa. Nếu một index chứa span trong một ngày, policy không xóa từng span dựa trên timestamp riêng lẻ; nó xóa cả index khi điều kiện của index được thỏa mãn.

Jaeger thường quản lý nhiều nhóm index như span, service và dependency. Tên prefix, date layout, rollover strategy và alias phụ thuộc cấu hình storage. Vì vậy, phải kiểm tra tên index thực tế trước khi tạo pattern. Không giả định mọi deployment đều dùng cùng prefix hoặc cùng chiến lược index.

## Hai mô hình chính sách khác nhau

### Elasticsearch ILM: phase cố định

ILM quản lý index qua các phase chuẩn:

| Phase | Mục đích thường gặp |
|---|---|
| `hot` | Index đang được ghi và truy vấn thường xuyên; có thể rollover |
| `warm` | Index ít ghi hơn nhưng vẫn cần truy vấn; có thể read-only, giảm shard hoặc force merge |
| `cold` | Dữ liệu ít được truy vấn, có thể chuyển sang phần cứng rẻ hơn |
| `frozen` | Dữ liệu rất ít truy vấn, có thể dùng searchable snapshot theo khả năng deployment |
| `delete` | Xóa index khi hết thời hạn lưu trữ |

Policy ILM khai báo các phase cần dùng, `min_age` và actions trong mỗi phase. Elasticsearch điều phối thứ tự thực thi theo lifecycle engine. Người vận hành không tự đặt tên state tùy ý như trong ISM.

ILM phù hợp khi lifecycle có thể mô tả theo vòng đời dữ liệu chuẩn: ghi nóng, giảm mức truy cập, lưu lạnh và xóa. Các phase/action được Elastic định nghĩa và có giới hạn tương thích theo phiên bản cluster.

### OpenSearch ISM: state machine tùy chỉnh

ISM dùng một state machine do người vận hành định nghĩa. Policy gồm:

- **State:** trạng thái index đang ở, ví dụ `hot`, `warm`, `delete`.
- **Action:** thao tác thực hiện khi index vào state, ví dụ rollover, read-only, snapshot, force merge hoặc delete.
- **Transition:** điều kiện chuyển sang state tiếp theo, ví dụ tuổi index hoặc số document.
- **ISM template:** pattern và priority để tự động gắn policy vào index mới.

Một index chỉ ở một state tại một thời điểm. Các action trong state chạy theo thứ tự khai báo; sau khi hoàn tất, ISM kiểm tra transition để chuyển sang state kế tiếp. Người vận hành có thể đặt tên state và đường chuyển phù hợp với quy trình riêng.

ISM chạy job định kỳ. Theo tài liệu OpenSearch hiện hành, job mặc định chạy mỗi 5 phút; nếu cluster state ở mức red, ISM không chạy job. Vì vậy, một index vừa đạt ngưỡng không nhất thiết rollover hoặc xóa ngay lập tức.

## So sánh ILM và ISM

| Tiêu chí | Elasticsearch ILM | OpenSearch ISM |
|---|---|---|
| Sản phẩm | Elasticsearch | OpenSearch |
| Cơ chế | Lifecycle engine tích hợp | Plugin Index State Management |
| Mô hình | Các phase chuẩn: hot, warm, cold, frozen, delete | State tùy chỉnh do policy định nghĩa |
| Chuyển giai đoạn | `min_age` và thứ tự phase/action | Transition conditions như tuổi, size hoặc document count |
| API policy | `/_ilm/policy/...` | `/_plugins/_ism/policies/...` |
| Gắn policy cho index mới | Index template với lifecycle settings hoặc data stream | `ism_template` trong policy |
| Rollover alias | `index.lifecycle.rollover_alias` khi dùng alias | `plugins.index_state_management.rollover_alias` |
| Kiểm tra tiến trình | `/_ilm/explain/{index}` | `/_plugins/_ism/explain/{index}` |
| Mức tùy biến | Theo phase và actions được ILM hỗ trợ | State/action/transition tùy chỉnh linh hoạt hơn |

Hai cơ chế có thể giải quyết cùng một nhu cầu, nhưng JSON policy, tên setting, API và semantics không tương thích trực tiếp. Không đổi endpoint `/_ilm` thành `/_plugins/_ism` rồi giữ nguyên body policy.

## Rollover và alias là điều kiện quan trọng

Rollover tạo index mới để Jaeger tiếp tục ghi mà không phải ghi mãi vào một index lớn. Với cách dùng alias, có hai alias thường được tổ chức:

- **Write alias:** trỏ tới index đang nhận dữ liệu mới.
- **Read alias:** trỏ tới các index cần được truy vấn.

Tên minh họa cho Jaeger là `jaeger-span-write` và `jaeger-span-read`. Tên thực tế do index initializer/prefix cấu hình quyết định.

Khi rollover thành công:

1. Index cũ trở thành index đã rollover.
2. Write alias được chuyển sang index mới.
3. Read alias tiếp tục bao gồm index cũ và được cập nhật để bao gồm index mới.
4. Query tiếp tục đọc dữ liệu lịch sử qua read alias; ingest tiếp tục ghi qua write alias.

Rollover bằng alias thường yêu cầu index có hậu tố số tăng dần, ví dụ `jaeger-span-000001`, và alias phải xác định đúng write index. Index theo ngày như `jaeger-span-2026-12-08` không tự động đáp ứng quy ước alias rollover dạng `-000001`.

Nếu Jaeger đang dùng index theo ngày/giờ, lifecycle policy có thể quản lý retention theo pattern, nhưng không được tự ý thêm rollover action nếu chiến lược tạo index của Jaeger không dùng alias tương thích. Muốn dùng rollover, cần chuyển Jaeger sang alias-based index strategy và khởi tạo alias/template theo hướng dẫn đúng phiên bản.

## Cấu hình Elasticsearch ILM cho Jaeger

Jaeger v2.23 tài liệu hóa ILM integration cho Elasticsearch. Luồng cấu hình gồm tạo policy tên `jaeger-ilm-policy`, khởi tạo index/alias/template bằng Jaeger rollover initializer ở chế độ ILM, rồi cấu hình Jaeger dùng aliases và ILM.

### Tạo policy ILM

Ví dụ policy sau rollover index đang ghi khi đạt tuổi tối đa một ngày, sau đó xóa index đã rollover khi đạt retention 30 ngày:

```json
PUT _ilm/policy/jaeger-ilm-policy
{
  "policy": {
    "phases": {
      "hot": {
        "min_age": "0ms",
        "actions": {
          "rollover": {
            "max_age": "1d",
            "max_primary_shard_size": "30gb"
          },
          "set_priority": {
            "priority": 100
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

`max_age` và `max_primary_shard_size` là ví dụ để minh họa điều kiện rollover; hãy hiệu chỉnh theo ingest rate, số shard và kích thước index. Với policy có rollover, `min_age` của các phase sau được tính từ thời điểm rollover theo quy tắc ILM, không nhất thiết từ ngày index ban đầu được tạo. Vì vậy, `delete.min_age: 30d` ở ví dụ biểu thị thời gian sau rollover theo semantics của ILM.

### Khởi tạo index và alias theo Jaeger

Tài liệu Jaeger hướng dẫn chạy initializer với `ES_USE_ILM=true` sau khi policy `jaeger-ilm-policy` đã tồn tại:

```bash
docker run --rm --net=host \
  -e ES_USE_ILM=true \
  jaegertracing/jaeger-es-rollover:<jaeger-version> \
  init http://elasticsearch:9200
```

Initializer tạo index templates và index ban đầu cho các nhóm dữ liệu Jaeger, thiết lập read/write aliases, gắn `index.lifecycle.name` và `index.lifecycle.rollover_alias`, đồng thời đánh dấu write alias phù hợp cho rollover. Nếu dùng archive storage, cần khởi tạo theo hướng dẫn riêng cho archive.

Sau khi khởi tạo, cấu hình Elasticsearch storage của Jaeger dùng:

```yaml
elasticsearch:
  use_aliases: true
  use_ilm: true
  create_mappings: false
```

Đây là phần cấu hình storage backend; vị trí lồng chính xác phụ thuộc cấu trúc component config Jaeger v2 đang sử dụng. `create_mappings: false` quan trọng trong chế độ này vì initializer đã tạo template và mappings. Không để Jaeger startup ghi đè template lifecycle đã được quản lý.

Khi ILM quản lý rollover và retention, không chạy đồng thời cron rollover, lookback và index-cleaner cho cùng các index. Jaeger documentation nêu ILM thay thế workflow rollover/lookback/index-cleaner thủ công.

## Cấu hình OpenSearch ISM cho index Jaeger

OpenSearch ISM là plugin policy độc lập. Jaeger v2 hỗ trợ OpenSearch storage backend, nhưng tài liệu Jaeger v2.23 mô tả rõ `use_ilm` cho Elasticsearch; trang OpenSearch không công bố một tùy chọn Jaeger `use_ism` tương đương. Do đó, với OpenSearch, hãy xem ISM là lifecycle policy được cấu hình ở phía OpenSearch và xác minh khả năng tương thích với index/alias strategy mà Jaeger đang dùng.

### Tạo ISM policy

Ví dụ policy có state `hot`, `warm` và `delete`:

```json
PUT _plugins/_ism/policies/jaeger-span-retention
{
  "policy": {
    "description": "Rollover and retain Jaeger span indices",
    "default_state": "hot",
    "states": [
      {
        "name": "hot",
        "actions": [
          {
            "rollover": {
              "min_size": "30gb",
              "min_index_age": "1d"
            }
          }
        ],
        "transitions": [
          {
            "state_name": "warm",
            "conditions": {
              "min_index_age": "7d"
            }
          }
        ]
      },
      {
        "name": "warm",
        "actions": [
          {
            "read_only": {}
          }
        ],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "30d"
            }
          }
        ]
      },
      {
        "name": "delete",
        "actions": [
          {
            "delete": {}
          }
        ],
        "transitions": []
      }
    ],
    "ism_template": {
      "index_patterns": ["jaeger-span-*"],
      "priority": 100
    }
  }
}
```

Đây là policy mẫu; thời gian và kích thước phải phù hợp với retention, tốc độ ingest và capacity. `ism_template` tự gắn policy cho index mới khớp pattern. Nó không tự gắn policy cho các index đã tồn tại trước khi template được tạo.

### Cấu hình rollover alias

Nếu ISM policy có action rollover, index cần alias rollover hợp lệ và tên index phải theo dạng có hậu tố số, ví dụ `jaeger-span-000001`. OpenSearch dùng setting `plugins.index_state_management.rollover_alias` để xác định alias cần rollover.

Ví dụ index template bổ sung setting và read alias:

```json
PUT _index_template/jaeger-span-lifecycle
{
  "index_patterns": ["jaeger-span-*"] ,
  "template": {
    "settings": {
      "plugins.index_state_management.rollover_alias": "jaeger-span-write"
    },
    "aliases": {
      "jaeger-span-read": {}
    }
  }
}
```

Index khởi tạo đầu tiên cần có write alias được đánh dấu `is_write_index: true`:

```json
PUT jaeger-span-000001
{
  "aliases": {
    "jaeger-span-write": {
      "is_write_index": true
    },
    "jaeger-span-read": {}
  }
}
```

Trong triển khai Jaeger thực tế, alias và index template cần khớp với tên prefix/alias mà Jaeger dùng cho cả ghi và truy vấn. Không tạo template trùng hoặc xung đột với mapping do Jaeger cung cấp. Nếu Jaeger đã có initializer tạo alias/template, kiểm tra và mở rộng chúng theo cách được hỗ trợ thay vì tạo cấu hình cạnh tranh.

### Gắn policy cho index đã tồn tại

`ism_template` chỉ áp dụng cho index mới. Để quản lý index cũ, dùng API add policy hoặc giao diện Index Management:

```json
POST _plugins/_ism/add/jaeger-span-000001
{
  "policy_id": "jaeger-span-retention"
}
```

Kiểm tra policy đã gắn và trạng thái của index trước khi áp dụng hàng loạt. Index cũ có thể thiếu alias hoặc rollover setting cần thiết; nếu policy chuyển tới state có rollover action, action có thể thất bại.

## Những điểm đặc biệt khi dùng Jaeger với OpenSearch

### Không nhầm tương thích API với tương thích lifecycle

Jaeger dùng implementation storage tương tự giữa Elasticsearch và OpenSearch, và OpenSearch duy trì mức tương thích API chủ yếu với Elasticsearch 7.10.2. Điều này giúp Jaeger dùng mappings và REST API phù hợp, nhưng không biến ILM thành ISM. `_ilm/policy` là API của Elasticsearch; OpenSearch dùng `_plugins/_ism`.

Không giả định cấu hình Jaeger `use_ilm: true` sẽ tự động điều khiển OpenSearch ISM. ISM cần policy, index template và alias theo cú pháp OpenSearch. Kiểm tra tài liệu của đúng Jaeger/OpenSearch release và thử trên staging trước khi áp dụng.

### Index theo ngày và alias rollover

Jaeger có thể tạo index theo ngày/giờ, ví dụ `jaeger-span-2026-12-08`, hoặc dùng index được đánh số khi rollover qua alias, ví dụ `jaeger-span-000001`. Hai chiến lược có cách quản lý khác nhau:

| Chiến lược | Ví dụ tên index | Cách quản lý phù hợp |
|---|---|---|
| Time-based | `jaeger-span-2026-12-08` | ISM/ILM quản lý retention theo pattern; không thêm rollover alias nếu Jaeger không ghi qua alias |
| Alias-based rollover | `jaeger-span-000001` | Rollover policy dùng write alias và read alias |

Nếu index hiện tại theo ngày, policy ISM có thể chuyển index sang read-only hoặc delete theo tuổi mà không nhất thiết dùng rollover. Nếu muốn ISM tự rollover, cần chuyển sang alias-based naming và bảo đảm Jaeger Query/ingester sử dụng đúng aliases.

### Áp dụng cho từng nhóm index

Jaeger storage có thể tạo nhiều nhóm index, ví dụ:

- Span indices: chứa dữ liệu span chi tiết và thường tăng nhanh nhất.
- Service indices: phục vụ danh sách service/operation.
- Dependency indices hoặc dữ liệu dependency được tạo từ job riêng, tùy kiến trúc.
- Archive indices nếu cấu hình archive storage.

Không chỉ gắn policy cho `jaeger-span-*` rồi cho rằng toàn bộ storage đã có retention. Xác định chính xác prefix thực tế của từng nhóm và quyết định retention riêng. Dữ liệu service/dependency có thể cần vòng đời khác với span; xóa quá sớm có thể làm một số góc nhìn hoặc truy vấn không còn dữ liệu tương ứng.

## Chọn retention và rollover threshold

Rollover threshold nên dựa trên kích thước primary shard, ingest rate, query pattern và số shard. Không chọn một ngưỡng chỉ vì ví dụ tài liệu dùng 30 GB. Với trace, cần xem cả số span, kích thước attributes/events, số service và shard overhead.

Retention cần dựa trên:

- SLO điều tra sự cố: nhóm vận hành cần truy cập trace trong bao lâu?
- Quy định bảo mật và lưu trữ dữ liệu của tổ chức.
- Chi phí storage, snapshot và replica.
- Độ trễ truy vấn khi index quá lớn hoặc có quá nhiều shard nhỏ.
- Khả năng lưu trace quan trọng vào archive storage nếu cần giữ lâu hơn primary retention.

Một policy có thể dùng hot để ingest, warm để read-only/force merge, rồi delete khi hết hạn. Snapshot là một cơ chế backup riêng; delete action của ILM/ISM không tự động bảo đảm có bản sao lưu. Nếu cần giữ dữ liệu phục vụ audit hoặc điều tra dài hạn, thiết kế snapshot repository và restore test độc lập.

Với Jaeger, thời gian retention hiệu dụng còn phụ thuộc index rollover frequency. Nếu mỗi ngày tạo một index, retention 14 ngày có độ hạt gần theo ngày. Nếu rollover theo kích thước, tuổi index có thể khác nhau; policy sẽ xóa theo tuổi của index chứ không xóa chính xác từng span theo timestamp.

## Kiểm tra và vận hành policy

### Kiểm tra Elasticsearch ILM

```bash
curl -s http://elasticsearch:9200/_ilm/policy/jaeger-ilm-policy
curl -s 'http://elasticsearch:9200/_ilm/explain/jaeger-span-000001?human'
curl -s 'http://elasticsearch:9200/_cat/aliases/jaeger-span-*?v'
curl -s 'http://elasticsearch:9200/_cat/indices/jaeger-span-*?v'
```

`_ilm/explain` cho biết index đang được quản lý bởi policy nào, ở phase/step nào và có lỗi hay không. Kiểm tra aliases để xác nhận write alias trỏ tới đúng một write index và read alias bao gồm các index cần truy vấn.

### Kiểm tra OpenSearch ISM

```bash
curl -s http://opensearch:9200/_plugins/_ism/policies/jaeger-span-retention
curl -s 'http://opensearch:9200/_plugins/_ism/explain/jaeger-span-000001?show_policy=true'
curl -s 'http://opensearch:9200/_cat/aliases/jaeger-span-*?v'
curl -s 'http://opensearch:9200/_cat/indices/jaeger-span-*?v'
```

ISM explain cho biết index có được quản lý hay không, policy, state, action hiện tại và lỗi gần nhất. Nếu policy không chạy, kiểm tra cluster health; ISM scheduler không thực hiện job khi cluster ở trạng thái red. Cũng kiểm tra policy template priority và thời điểm index được tạo.

### Theo dõi tác động tới Jaeger

Sau khi bật lifecycle policy, kiểm tra cả ingest lẫn query:

1. Gửi trace thử nghiệm qua OTLP.
2. Xác nhận span được ghi vào index đang là write index.
3. Tìm trace trong Jaeger Query qua read alias.
4. Thực hiện rollover trong staging và xác nhận Jaeger tiếp tục ghi vào index mới.
5. Xác nhận trace cũ vẫn tìm được qua read alias.
6. Thử policy delete bằng dữ liệu test và xác nhận index bị xóa đúng theo retention.
7. Kiểm tra service/operation search và dependency view nếu backend sử dụng các index riêng.

Không thử delete policy trên index production chỉ để xem kết quả. Dùng index thử nghiệm và snapshot/restore plan trước khi áp dụng retention thật.

## Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Elasticsearch báo không tìm thấy ILM policy | Policy `jaeger-ilm-policy` chưa được tạo hoặc sai tên | Kiểm tra `GET _ilm/policy/jaeger-ilm-policy` |
| ILM rollover không xảy ra | Thiếu write alias, alias không có write index hoặc index name không đúng quy ước | Kiểm tra `index.lifecycle.rollover_alias` và `_cat/aliases` |
| Jaeger ghi vào index ngày trong khi policy đợi alias | Jaeger vẫn dùng time-based index strategy | Kiểm tra `use_aliases`, index naming và cấu hình storage |
| OpenSearch ISM không quản lý index mới | `ism_template` pattern không khớp hoặc policy tạo sau index | Kiểm tra policy template và tạo index test mới |
| ISM rollover báo missing alias | Thiếu `plugins.index_state_management.rollover_alias` hoặc write alias sai | Kiểm tra index settings và alias write index |
| ISM policy không chạy | Cluster red, scheduler/job lỗi hoặc action thất bại | Kiểm tra cluster health, ISM explain và job history |
| Jaeger Query không tìm thấy trace sau rollover | Read alias không bao gồm index mới hoặc Query không đọc alias | Kiểm tra alias read và storage config |
| Index bị xóa sớm | `min_age`, rollover timestamp hoặc retention policy không đúng | Kiểm tra policy, phase/state age và index creation/rollover time |
| Index cũ không bị xóa | Policy không gắn, transition chưa đạt hoặc delete action lỗi | Kiểm tra explain và action error |
| Mapping Jaeger bị mất sau khi tự tạo template | Template lifecycle ghi đè hoặc xung đột với Jaeger mappings | So sánh template priority, mappings và initializer config |
| Một số nhóm dữ liệu còn tồn tại lâu hơn span | Chỉ policy span index được áp dụng | Kiểm tra prefix service/dependency/archive và policy riêng |
| Trace biến mất sau delete | Lifecycle action đã xóa toàn bộ index | Kiểm tra retention, snapshot và audit trước khi thay đổi policy |

Quy trình khoanh vùng:

1. Liệt kê index thực tế, prefix, alias và tuổi của từng index.
2. Xác định Jaeger đang dùng time-based hay alias-based index management.
3. Kiểm tra policy đã gắn đúng vào index mới và index cũ chưa.
4. Kiểm tra write alias, read alias và index template.
5. Dùng ILM explain hoặc ISM explain để tìm phase/state/action đang chạy hoặc lỗi.
6. Kiểm tra cluster health, scheduler, permission và snapshot repository.
7. Xác nhận Jaeger tiếp tục ingest và query trace sau rollover.

## Checklist triển khai

- [ ] Đã xác định storage là Elasticsearch hay OpenSearch và đúng phiên bản.
- [ ] Đã chọn ILM cho Elasticsearch hoặc ISM cho OpenSearch.
- [ ] Không sao chép policy body/API giữa hai hệ thống.
- [ ] Đã xác định index prefix thực tế của spans, services, dependencies và archive.
- [ ] Đã xác định Jaeger dùng index theo ngày/giờ hay alias-based rollover.
- [ ] Nếu dùng rollover, index name và write alias đáp ứng yêu cầu của backend.
- [ ] Read alias tiếp tục bao gồm các index cần truy vấn.
- [ ] Index template lifecycle không ghi đè Jaeger mappings.
- [ ] Policy được gắn cho index mới và index cũ theo kế hoạch.
- [ ] Retention được tính theo rollover/index age đúng semantics.
- [ ] Không chạy đồng thời nhiều công cụ rollover/delete trên cùng index.
- [ ] Snapshot/backup và restore đã được kiểm chứng nếu cần lưu lâu dài.
- [ ] Đã kiểm tra ILM explain hoặc ISM explain sau khi áp dụng.
- [ ] Đã xác minh Jaeger ingest, Search, Trace ID lookup và dependency data sau rollover.

## Nguyên tắc ghi nhớ

Elasticsearch ILM dùng các phase chuẩn để tự động rollover, tối ưu và xóa index; OpenSearch ISM dùng state, action và transition do người vận hành định nghĩa. Hai cơ chế có API, settings và policy schema riêng. Với Jaeger, phải kiểm tra index strategy trước: index theo ngày phù hợp với retention theo pattern, còn rollover policy cần alias và naming phù hợp. Jaeger v2 tài liệu hóa ILM integration cho Elasticsearch; OpenSearch ISM cần được cấu hình và kiểm chứng ở phía OpenSearch, không giả định có công tắc `use_ism` tương đương. Luôn bảo vệ mappings, read/write aliases, retention và backup trước khi áp dụng delete policy.

## Tài liệu tham khảo

- [Jaeger v2 Elasticsearch Storage](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/) — index management strategies, alias rollover và ILM integration.
- [Jaeger v2 OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/) — OpenSearch compatibility và cấu hình storage backend.
- [Elasticsearch Index Lifecycle Management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management) — ILM phases, actions, data streams và policy management.
- [Elasticsearch ILM Policy Configuration](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/configure-lifecycle-policy) — tạo policy, rollover và gắn policy qua index template.
- [OpenSearch Index State Management](https://docs.opensearch.org/latest/im-plugin/ism/index/) — ISM state machine, scheduler và ism_template.
- [OpenSearch ISM Policies](https://docs.opensearch.org/latest/im-plugin/ism/policies/) — cấu trúc policy, states, actions và transitions.
- [OpenSearch ISM Rollover Examples](https://docs.opensearch.org/latest/im-plugin/ism/policies/policies-examples/) — rollover alias, index template và policy mẫu.
