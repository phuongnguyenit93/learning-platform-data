# Quản lý retention bằng công cụ Jaeger hoặc cơ chế vòng đời tương ứng backend

Jaeger lưu trace để người vận hành có thể tìm kiếm và điều tra request sau khi chúng kết thúc. Nếu giữ mọi trace vô thời hạn, dung lượng index, chi phí lưu trữ, thời gian phục hồi và chi phí truy vấn sẽ tăng theo thời gian. Nếu xóa quá sớm, trace cần cho việc điều tra sự cố hoặc phân tích hồi cứu có thể đã biến mất.

**Retention** là chính sách xác định dữ liệu trace được giữ trong bao lâu trước khi bị loại bỏ. Với Jaeger v2 dùng Elasticsearch hoặc OpenSearch, retention thường được thực hiện ở cấp index thông qua công cụ quản lý index của Jaeger hoặc lifecycle manager của backend:

- **Jaeger index cleaner** xóa các index cũ theo tuổi.
- **Jaeger rollover tools** tạo index mới, chuyển alias và có thể loại index cũ khỏi phạm vi tìm kiếm.
- **Elasticsearch ILM (Index Lifecycle Management)** tự động rollover, chuyển phase và xóa index theo policy.
- **OpenSearch ISM (Index State Management)** quản lý index bằng state, transition và action, ví dụ rollover, snapshot, read-only hoặc delete.

Jaeger v2 không áp dụng một TTL chung cho mọi storage backend. Retention phụ thuộc loại backend, cách tạo index, cấu hình Jaeger và policy đang được backend thực thi. Cần phân biệt thời điểm index được tạo, thời điểm index được rollover, thời điểm index bị loại khỏi alias tìm kiếm và thời điểm dữ liệu thực sự bị xóa.

## Retention nằm ở đâu trong kiến trúc Jaeger?

Jaeger nhận span qua OTLP, ghi chúng vào storage và phục vụ truy vấn qua Query Extension. Với Elasticsearch hoặc OpenSearch, dữ liệu thường được phân chia thành các index theo thời gian hoặc theo rollover.

~~~mermaid
flowchart TD
    A["Ứng dụng / OpenTelemetry SDK"] --> B["Jaeger v2 Collector pipeline"]
    B --> C["Jaeger storage exporter"]
    C --> D[("Elasticsearch / OpenSearch indices")]
    D --> E["Jaeger Query Extension"]
    E --> F["Jaeger UI / Query API"]
    G["Jaeger rollover / index-cleaner"] --> D
    H["Elasticsearch ILM hoặc OpenSearch ISM"] --> D
~~~

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
| --- | --- |
| Jaeger Collector pipeline | Nhận, xử lý và chuyển span đến storage |
| Jaeger storage exporter | Ghi trace vào backend được cấu hình |
| Elasticsearch/OpenSearch | Lưu document, index và cung cấp API quản lý index |
| Jaeger Query Extension | Đọc trace từ backend để phục vụ tìm kiếm |
| Index cleaner | Xóa index cũ theo ngưỡng tuổi được chỉ định |
| Rollover tool | Tạo index kế tiếp và cập nhật read/write alias |
| Elasticsearch ILM | Tự động quản lý rollover và retention theo phase/action |
| OpenSearch ISM | Tự động chuyển state và chạy action theo điều kiện |

Jaeger Query không tự xóa dữ liệu chỉ vì một trace đã cũ. Khi backend còn index và policy chưa xóa chúng, trace có thể vẫn tồn tại. Ngược lại, khi index bị xóa, Jaeger không thể truy vấn lại các span nằm trong index đó.

## Phân biệt rollover, lookback và deletion

Ba thao tác thường xuất hiện trong quy trình retention:

- **Rollover** tạo index mới để nhận dữ liệu ghi tiếp theo. Index cũ vẫn còn và có thể vẫn được tìm kiếm.
- **Lookback** loại index cũ khỏi read alias, khiến dữ liệu không còn được Jaeger tìm kiếm qua alias đó. Dữ liệu vật lý vẫn có thể còn trong cluster.
- **Deletion** xóa index khỏi backend, giải phóng dung lượng và làm mất khả năng truy vấn dữ liệu trong index.

Ví dụ một chuỗi index:

~~~text
jaeger-span-000001  -> index cũ
jaeger-span-000002  -> index đang ghi
jaeger-span-000003  -> index mới sau rollover

jaeger-span-read    -> alias đọc nhiều index còn trong lookback
jaeger-span-write   -> alias ghi trỏ đến index hiện hành
~~~

Sau rollover, index `000001` không tự động biến mất. Nếu lookback loại index đó khỏi read alias, Jaeger không còn tìm kiếm nó qua alias đọc. Chỉ khi cleaner hoặc lifecycle policy xóa index, dữ liệu mới thực sự bị loại khỏi backend.

| Thao tác | Có tạo index mới? | Có làm trace cũ không tìm kiếm được? | Có xóa dữ liệu vật lý? |
| --- | --- | --- | --- |
| Rollover | Có | Không nhất thiết | Không |
| Lookback | Không | Có, nếu index bị loại khỏi read alias | Không |
| Index cleaner | Không | Có | Có |
| ILM/ISM delete action | Không | Có | Có |
| Snapshot/archive | Không | Không nhất thiết; phụ thuộc nơi lưu và alias | Không xóa nguồn nếu chưa có policy xóa |

Không nên coi rollover là retention. Một hệ thống có thể rollover thường xuyên nhưng vẫn giữ tất cả index cũ nếu không có bước deletion.

## Các chiến lược index trong Jaeger v2

Tài liệu Jaeger v2 cho Elasticsearch mô tả ba chiến lược quản lý index:

| Chiến lược | Cách tạo index | Rollover | Xóa dữ liệu cũ |
| --- | --- | --- | --- |
| Time-based indices (mặc định) | Jaeger tạo index theo ngày hoặc giờ | Khi sang khoảng thời gian mới | `jaeger-es-index-cleaner` chạy định kỳ |
| Manual rollover | Khởi tạo index đánh số và alias | Job chạy `jaeger-es-rollover rollover` | Lookback tùy chọn và index cleaner |
| Rollover với ILM | Khởi tạo index/alias một lần | Elasticsearch ILM tự động | Elasticsearch ILM tự động |

Tên index mặc định thường có dạng `jaeger-span-YYYY-MM-DD`, nhưng có thể thay đổi theo cấu hình prefix và date layout. Rollover mode thường dùng index đánh số như `jaeger-span-000001` cùng read/write alias.

Jaeger v2 OpenSearch backend sử dụng phần triển khai lưu trữ tương tự Elasticsearch cho nhiều chức năng. Tuy nhiên, Elasticsearch ILM và OpenSearch ISM là hai cơ chế riêng, có API và cấu trúc policy khác nhau. Không dùng cấu hình ILM như thể đó là policy ISM.

## Cách 1: dùng Jaeger index cleaner cho time-based indices

Với chiến lược mặc định, Jaeger tạo index theo ngày hoặc giờ. Một job chạy định kỳ có thể dùng `jaeger-es-index-cleaner` để xóa các index cũ hơn ngưỡng retention.

Ví dụ, nếu muốn giữ khoảng 14 ngày dữ liệu:

~~~bash
docker run --rm \
  --network host \
  jaegertracing/jaeger-es-index-cleaner:<jaeger-version> \
  14 http://elasticsearch:9200
~~~

Thay `<jaeger-version>` bằng phiên bản công cụ tương thích với Jaeger đang triển khai. Endpoint trong ví dụ phải truy cập được từ container. Nếu backend bật TLS hoặc authentication, truyền cấu hình chứng thực và CA theo cách mà phiên bản tool hỗ trợ; không tắt xác minh TLS chỉ để job chạy được.

Trong Kubernetes, có thể chạy cleaner bằng CronJob hoặc một lịch vận hành tương đương. Cần bảo đảm:

- Job chạy đúng phiên bản Jaeger tool tương thích với backend.
- Endpoint trỏ đúng cluster và đúng môi trường.
- Credential chỉ có quyền liệt kê và xóa các index Jaeger cần quản lý.
- Lịch chạy không chồng lấn với một job cleanup khác.
- Log và kết quả xóa được lưu để kiểm tra.

Tên tool có tiền tố `es` xuất phát từ lịch sử tích hợp Elasticsearch. OpenSearch backend dùng chung nhiều phần triển khai storage với Elasticsearch, nhưng cần xác nhận tool/version tương thích với OpenSearch cluster đang chạy trước khi đưa lịch xóa vào production.

### Khi nào dùng index cleaner?

Index cleaner phù hợp khi:

- Dùng index theo ngày/giờ mặc định.
- Muốn một retention đơn giản theo tuổi index.
- Chưa cần rollover theo size hoặc document count.
- Có thể vận hành một job định kỳ và giám sát kết quả.

Cleaner xóa index theo tuổi index, không xóa từng span dựa trên timestamp riêng của span. Nếu index chứa dữ liệu thuộc nhiều thời điểm hoặc span đến muộn, tất cả document trong index có thể bị xóa cùng nhau.

## Cách 2: manual rollover với Jaeger tools

Manual rollover hữu ích khi index theo ngày không phù hợp với lưu lượng. Một service có thể tạo index rất lớn trong vài giờ, trong khi service khác tạo index nhỏ trong cả ngày. Rollover theo tuổi, số document hoặc kích thước giúp kiểm soát kích thước index tốt hơn.

Quy trình gồm ba giai đoạn:

1. Chạy `jaeger-es-rollover init` để tạo index đầu tiên, index template và read/write aliases.
2. Định kỳ chạy `jaeger-es-rollover rollover` để tạo index mới khi đạt điều kiện.
3. Có thể chạy `lookback` để loại index cũ khỏi read alias, sau đó chạy `jaeger-es-index-cleaner` để xóa index đã hết hạn.

Ví dụ khởi tạo:

~~~bash
docker run --rm --network host \
  jaegertracing/jaeger-es-rollover:<jaeger-version> \
  init http://elasticsearch:9200
~~~

Rollover theo tuổi index:

~~~bash
docker run --rm --network host \
  -e CONDITIONS='{"max_age":"2d"}' \
  jaegertracing/jaeger-es-rollover:<jaeger-version> \
  rollover http://elasticsearch:9200
~~~

Điều kiện rollover có thể dựa trên:

- `max_age`: tuổi tối đa của index, ví dụ `2d` hoặc `12h`.
- `max_docs`: số document tối đa.
- `max_size`: kích thước ước lượng của primary shards.

Sau rollover, có thể giới hạn phạm vi tìm kiếm bằng lookback. Ví dụ giữ các index gần đây trong read alias:

~~~bash
docker run --rm --network host \
  -e UNIT=days \
  -e UNIT_COUNT=7 \
  jaegertracing/jaeger-es-rollover:<jaeger-version> \
  lookback http://elasticsearch:9200
~~~

Lệnh lookback trong ví dụ loại index cũ hơn ngưỡng khỏi read alias. Dữ liệu vẫn tồn tại vật lý cho đến khi cleaner xóa chúng. Ví dụ cleanup index trong rollover mode:

~~~bash
docker run --rm --network host \
  -e ROLLOVER=true \
  jaegertracing/jaeger-es-index-cleaner:<jaeger-version> \
  14 http://elasticsearch:9200
~~~

Đây là các ví dụ minh họa theo tài liệu Jaeger; cần điều chỉnh endpoint, phiên bản image, chứng thực và lịch chạy theo môi trường. Không chạy lệnh cleanup trên cluster production trước khi xác minh index pattern và phạm vi xóa.

### Cấu hình Jaeger dùng alias

Sau khi khởi tạo index và alias, storage backend cần bật alias mode. Với Elasticsearch, các thuộc tính liên quan gồm:

~~~yaml
elasticsearch:
  use_aliases: true
~~~

Đoạn trên chỉ minh họa thuộc tính của Elasticsearch storage backend; đặt nó trong backend tương ứng của `jaeger_storage` theo cấu trúc cấu hình Jaeger v2 đang dùng. Khi `use_aliases` bật, Jaeger ghi qua write alias và truy vấn qua read alias được rollover tool tạo ra.

Manual rollover cần job định kỳ và người vận hành theo dõi. Nếu job rollover dừng, index ghi có thể lớn hơn dự kiến. Nếu lookback hoặc cleaner không chạy, dữ liệu cũ tiếp tục chiếm dung lượng.

## Cách 3: Elasticsearch ILM

Elasticsearch ILM quản lý vòng đời index tự động bằng các phase và action. Một policy có thể:

- Giữ index ở hot phase khi dữ liệu đang được ghi và truy vấn thường xuyên.
- Rollover khi index đạt tuổi hoặc kích thước quy định.
- Chuyển index sang warm/cold hoặc thay đổi replica theo nhu cầu.
- Xóa index khi hết thời hạn retention.

ILM là lựa chọn được tài liệu Jaeger khuyến nghị cho rollover tự động trên Elasticsearch. Khi dùng ILM, không cần chạy thủ công các job rollover, lookback và index cleaner của quy trình manual.

### Ví dụ ILM policy

Policy sau rollover index khi đạt tuổi 7 ngày, rồi giữ index thêm 30 ngày kể từ lúc rollover trước khi xóa:

~~~json
{
  "policy": {
    "phases": {
      "hot": {
        "min_age": "0ms",
        "actions": {
          "rollover": {
            "max_age": "7d"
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
~~~

Tạo policy có tên mà Jaeger initializer mong đợi:

~~~bash
curl -X PUT \
  "http://elasticsearch:9200/_ilm/policy/jaeger-ilm-policy" \
  -H "Content-Type: application/json" \
  --data-binary @jaeger-ilm-policy.json
~~~

Tên `jaeger-ilm-policy` cần khớp với quy ước mà Jaeger rollover initializer sử dụng. Ví dụ trên là policy minh họa; thời gian 7 và 30 ngày không phải mặc định bắt buộc. Hãy thay chúng bằng yêu cầu retention đã được phê duyệt.

### Khởi tạo Jaeger với ILM

Trước khi bật ILM:

1. Tạo policy trong Elasticsearch.
2. Chạy initializer của Jaeger với chế độ ILM.
3. Kiểm tra initializer tạo index template, seed index và alias.
4. Cấu hình storage backend Jaeger dùng alias và ILM.
5. Xác nhận index mới được gắn policy.

Ví dụ initializer:

~~~bash
docker run --rm --network host \
  -e ES_USE_ILM=true \
  jaegertracing/jaeger-es-rollover:<jaeger-version> \
  init http://elasticsearch:9200
~~~

Các thuộc tính Jaeger cần lưu ý:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `use_aliases: true` | Dùng read/write aliases và bật rollover mode |
| `use_ilm: true` | Ủy quyền rollover và retention cho Elasticsearch ILM |
| `create_mappings: false` | Không để Jaeger tự tạo mapping khi initializer đã tạo template cho ILM |

Đặt các thuộc tính này trong cấu hình Elasticsearch backend dưới `jaeger_storage.backends` của Jaeger v2. Khi dùng ILM, `create_mappings` phải là `false` theo quy trình Jaeger được tài liệu hóa. Không chạy thêm manual rollover, lookback hoặc index cleaner cho cùng tập index đang do ILM quản lý, vì hai bộ điều khiển có thể xung đột.

### Xác minh ILM đang quản lý index

Có thể kiểm tra policy và trạng thái index bằng API Elasticsearch:

~~~bash
curl "http://elasticsearch:9200/_ilm/policy/jaeger-ilm-policy"
curl "http://elasticsearch:9200/jaeger-span-*/_ilm/explain"
curl "http://elasticsearch:9200/_cat/aliases/jaeger-span-*?v"
~~~

Kiểm tra:

- Policy tồn tại và đúng thời gian rollover/delete.
- Index được gắn `index.lifecycle.name`.
- Write alias trỏ đến đúng write index.
- Index cũ chuyển phase theo thời gian.
- Không có action failed hoặc policy bị dừng.

Nếu policy tồn tại nhưng index không được quản lý, kiểm tra template, alias, `create_mappings` và bước initializer. Một policy không tự động quản lý các index cũ nếu chúng không được gắn policy.

## Cách 4: OpenSearch ISM

OpenSearch sử dụng **Index State Management (ISM)** thay cho Elasticsearch ILM. ISM mô tả vòng đời index bằng:

- **State**: trạng thái như `hot`, `warm`, `read_only` hoặc `delete`.
- **Action**: thao tác chạy khi index vào state, ví dụ rollover, snapshot hoặc delete.
- **Transition**: điều kiện chuyển từ state này sang state khác, thường dựa trên tuổi, số document hoặc kích thước.
- **ISM template**: quy tắc tự gắn policy vào index mới khớp với pattern.

Với Jaeger dùng index theo ngày, có thể áp dụng policy ISM để xóa index span cũ sau một khoảng thời gian. Ví dụ dưới đây giữ index span khoảng 14 ngày:

~~~json
{
  "policy": {
    "description": "Retention for Jaeger span indices",
    "default_state": "active",
    "states": [
      {
        "name": "active",
        "actions": [],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "14d"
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
      "index_patterns": [
        "jaeger-span-*"
      ],
      "priority": 100
    }
  }
}
~~~

Tạo policy qua ISM API:

~~~http
PUT _plugins/_ism/policies/jaeger-span-retention
Content-Type: application/json

{
  "policy": {
    "description": "Retention for Jaeger span indices",
    "default_state": "active",
    "states": [
      {
        "name": "active",
        "actions": [],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "14d"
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
~~~

Đây là policy minh họa cho index span theo ngày. Nếu Jaeger dùng prefix khác, index alias hoặc rollover naming, hãy điều chỉnh `index_patterns` và cấu hình template cho đúng. Policy template chỉ tự áp dụng cho index mới; index đã tồn tại cần được gắn policy bằng ISM API hoặc qua OpenSearch Dashboards.

### Mở rộng policy cho các loại index Jaeger

Ngoài span index, Jaeger có thể tạo index cho service và dependency tùy cấu hình và phiên bản. Nếu muốn quản lý chúng bằng ISM:

1. Liệt kê chính xác index pattern thực tế trong cluster.
2. Xác định dữ liệu nào cần retention giống span và dữ liệu nào có vòng đời khác.
3. Thêm pattern cụ thể cho service/dependency index vào template hoặc tạo policy riêng.
4. Kiểm tra policy đã gắn vào index mới và các index cũ.
5. Đảm bảo policy không khớp index hệ thống hoặc dữ liệu của ứng dụng khác.

Không dùng pattern rộng như `*` hoặc `jaeger-*` nếu cluster chứa nhiều loại index với vòng đời khác nhau. Một policy delete áp dụng sai pattern có thể xóa dữ liệu không thuộc Jaeger hoặc xóa index cần giữ.

### ISM và rollover

ISM có thể kết hợp rollover và delete. Với rollover alias, index cần có tên dạng đánh số, write alias và setting rollover alias phù hợp. Một policy có thể rollover khi đạt `min_index_age`, `min_size` hoặc `min_doc_count`, sau đó chuyển index cũ sang state warm hoặc delete khi hết hạn.

Ví dụ về ý tưởng:

~~~text
hot
  rollover khi index đạt 7 ngày hoặc 50 GB
      |
      v
warm
  giữ để truy vấn trong thời gian cần thiết
      |
      v
delete
  xóa khi index đạt 30 ngày
~~~

Đây là mô hình state, không phải policy hoàn chỉnh. Khi triển khai cần kiểm tra điều kiện rollover, alias, write index, lịch chạy ISM và hành vi của Jaeger storage. Không áp dụng ISM rollover lên index time-based mà không có alias và naming phù hợp.

## Chọn retention cho trace và archive storage

Không phải trace nào cũng cần giữ lâu như nhau. Một cách tổ chức thường dùng là:

- **Primary storage** giữ toàn bộ trace đã qua sampling trong thời hạn ngắn, ví dụ 7–14 ngày, để điều tra vận hành thường ngày.
- **Archive storage** giữ những trace được chọn thủ công lâu hơn, chẳng hạn trace gắn với incident hoặc điều tra hiệu năng.

Jaeger hỗ trợ hai vai trò storage: primary và archive. Archive không tự động sao chép mọi trace; thao tác lưu archive được người dùng chủ động thực hiện từ Jaeger UI. Backend archive có thể có retention dài hơn primary.

Ví dụ tham chiếu hai backend:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch-primary:9200
      archive_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch-archive:9200

  jaeger_query:
    storage:
      traces: primary_store
      traces_archive: archive_store
~~~

Đây là ví dụ rút gọn để minh họa hai backend. Bổ sung cấu hình bảo mật, index, shard/replica và lifecycle theo môi trường. Primary và archive có thể dùng hai loại backend khác nhau. Việc lưu archive cần được chủ động thực hiện; chỉ cấu hình `traces_archive` không tự chuyển trace cũ sang archive.

## Xác định thời hạn retention phù hợp

Retention cần dựa trên mục đích vận hành và giới hạn tài nguyên, không chỉ chọn một con số thuận tiện.

| Yếu tố | Câu hỏi cần trả lời |
| --- | --- |
| Thời gian điều tra sự cố | Đội vận hành thường cần truy lại trace trong bao nhiêu ngày? |
| Sampling | Tỷ lệ trace được lưu và các policy ưu tiên lỗi/chậm ảnh hưởng dung lượng thế nào? |
| Ingest rate | Mỗi ngày có bao nhiêu span được ghi? |
| Trace size | Attributes, events và số span trung bình của trace là bao nhiêu? |
| Index overhead | Có bao nhiêu shard, replica và loại index? |
| Compliance | Có quy định pháp lý hoặc nội bộ về thời hạn giữ/xóa dữ liệu không? |
| Archive | Có cần giữ một số trace liên quan incident lâu hơn primary không? |
| Snapshot/backup | Có cần khôi phục dữ liệu sau lỗi cluster hoặc xóa nhầm không? |

Ước lượng dung lượng sơ bộ:

\[
\text{Dung lượng primary} \approx
\text{GB ingest mỗi ngày} \times
\text{số ngày retention} \times
\text{hệ số replica/overhead}
\]

Đây chỉ là ước lượng capacity ban đầu. Dung lượng thực tế còn phụ thuộc compression, mapping, shard overhead, replica, index metadata và mức tăng trưởng. Hãy đo dung lượng index trong một giai đoạn đại diện trước khi chốt retention.

Ví dụ, nếu dữ liệu span chiếm 20 GB/ngày và mục tiêu giữ 14 ngày, dung lượng primary cơ bản là khoảng 280 GB trước khi tính replica và overhead. Nếu có một replica, phần dung lượng lưu trên cluster sẽ tăng tương ứng với số bản sao; cần kiểm tra cách tính dung lượng của backend và hạ tầng.

### Retention theo tuổi index không phải TTL từng span

Index lifecycle thường đánh giá tuổi của index, không kiểm tra timestamp của từng span để xóa từng document. Do đó:

- Index theo ngày có thể chứa span từ các thời điểm khác nhau trong ngày.
- Span đến muộn có thể được ghi vào index hiện hành dù timestamp sự kiện cũ.
- Xóa index sẽ xóa toàn bộ document trong index.
- Thời gian dữ liệu thực sự được giữ có thể lệch so với retention mục tiêu do ranh giới ngày, rollover và chu kỳ chạy policy.

Nếu yêu cầu là xóa từng span chính xác theo timestamp hoặc theo tenant, cần kiểm tra backend và mô hình index có hỗ trợ cách quản lý đó không. Không giả định ILM/ISM cung cấp TTL per-span.

## Tác động của retention lên truy vấn và điều tra

Retention quá ngắn có thể làm trace biến mất trước khi người dùng báo lỗi hoặc đội vận hành bắt đầu điều tra. Retention quá dài làm tăng chi phí lưu trữ, shard, index management, snapshot và thời gian phục hồi.

Khi index bị loại khỏi read alias nhưng chưa bị xóa, Jaeger có thể không tìm thấy trace qua alias mặc dù dữ liệu vẫn còn trong cluster. Khi index đã bị xóa, việc mở rộng time range hoặc tìm theo trace ID không thể khôi phục dữ liệu.

Hãy ghi rõ cho đội vận hành:

- Thời hạn tìm kiếm trực tiếp trong primary.
- Thời hạn trace được giữ trong archive.
- Thời điểm index bị loại khỏi alias.
- Thời điểm index bị xóa vật lý.
- Thời hạn snapshot và quy trình khôi phục.

Không dùng snapshot như thể đó là retention tìm kiếm. Snapshot là bản sao phục hồi; trace trong snapshot không tự xuất hiện trong Jaeger UI nếu chưa restore vào backend có thể truy vấn.

## Vận hành policy an toàn

Xóa index là thao tác không thể hoàn tác nếu không có snapshot hoặc bản sao khác. Trước khi bật policy tự động:

1. Liệt kê index hiện tại và xác minh naming pattern.
2. Xác nhận index mới có được tạo đúng prefix/date layout/alias không.
3. Thử policy với index test có tuổi ngắn hoặc môi trường staging.
4. Kiểm tra policy gắn vào đúng index; không chỉ kiểm tra policy tồn tại.
5. Kiểm tra trạng thái execution và action failure.
6. Đối chiếu thời gian delete với mục tiêu retention.
7. Bảo đảm snapshot/backup đáp ứng yêu cầu khôi phục nếu cần.
8. Dùng tài khoản quản trị riêng cho lifecycle job và giới hạn quyền xóa.

### Elasticsearch: các điểm cần theo dõi

- Policy ILM có tồn tại và được gắn vào template không.
- Write alias có trỏ đến đúng index hiện hành không.
- Index có nằm trong phase mong đợi không.
- Có action failed hoặc policy bị dừng không.
- Index cũ có bị xóa đúng thời hạn không.

### OpenSearch: các điểm cần theo dõi

- ISM policy có gắn với index mới và index cũ không.
- `ism_template` có khớp chính xác index pattern không.
- Index Explain API cho thấy state và action nào đang chạy.
- Có action failed, retry hoặc notification lỗi không.
- Delete action có nhắm đúng index và tránh write index hiện hành không.

ISM chạy theo chu kỳ quản lý, không phải bộ hẹn giờ chính xác đến từng giây. Khi index đạt ngưỡng tuổi, thao tác có thể xảy ra ở lần đánh giá policy kế tiếp.

## Chẩn đoán khi retention không hoạt động

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Index cũ không bị xóa | Cleaner không chạy hoặc ILM/ISM policy không gắn | Kiểm tra lịch job, policy attachment và log |
| Trace biến mất sớm hơn dự kiến | Lookback loại index khỏi read alias hoặc retention policy quá ngắn | Kiểm tra read alias, ILM/ISM state và index age |
| Dung lượng không giảm sau lookback | Index chỉ bị loại khỏi alias, chưa bị delete | Kiểm tra `_cat/indices` và job cleaner |
| Index tăng mãi dù bật ILM | `use_ilm`, alias hoặc initializer chưa đúng | Kiểm tra index template, lifecycle settings và ILM explain |
| OpenSearch index không được quản lý | ISM template không khớp hoặc policy chỉ gắn index mới | Kiểm tra index pattern và gắn policy cho index cũ |
| Rollover không tạo index mới | Thiếu write alias, điều kiện chưa đạt hoặc action lỗi | Kiểm tra alias, index settings và trạng thái policy |
| Trace mới không tìm thấy sau rollover | Query alias không chứa index mới hoặc read alias cập nhật lỗi | Kiểm tra read/write alias và index template |
| Archive không có trace | Chưa thực hiện thao tác lưu archive từ UI | Kiểm tra cấu hình `traces_archive` và thao tác của người dùng |
| Index bị xóa nhầm | Pattern quá rộng hoặc policy gắn sai index | Dừng policy, kiểm tra audit và khôi phục snapshot nếu có |

Các API thường dùng:

~~~bash
# Elasticsearch: xem index và alias
curl "http://elasticsearch:9200/_cat/indices?v"
curl "http://elasticsearch:9200/_cat/aliases?v"

# Elasticsearch: kiểm tra ILM
curl "http://elasticsearch:9200/_ilm/policy/jaeger-ilm-policy"
curl "http://elasticsearch:9200/jaeger-span-*/_ilm/explain"

# OpenSearch: kiểm tra policy và trạng thái quản lý
curl "http://opensearch:9200/_plugins/_ism/policies/jaeger-span-retention"
curl "http://opensearch:9200/_plugins/_ism/explain/jaeger-span-*"
~~~

Thêm authentication, TLS và CA phù hợp với cluster. API và quyền truy cập có thể khác theo phiên bản Elasticsearch/OpenSearch; không đưa credential trực tiếp vào shell history hoặc tài liệu.

## Ví dụ thiết kế retention cho một hệ thống production

Giả sử một nền tảng thương mại điện tử cần:

- Tìm kiếm trace thông thường trong 14 ngày.
- Giữ một số trace liên quan incident trong 90 ngày.
- Rollover index khi đạt ngưỡng tuổi hoặc kích thước.
- Có thể khôi phục dữ liệu nếu policy xóa nhầm.

Một thiết kế có thể là:

1. Jaeger primary storage ghi vào Elasticsearch/OpenSearch với index theo ngày hoặc alias rollover.
2. ILM trên Elasticsearch hoặc ISM trên OpenSearch quản lý rollover và xóa primary sau thời hạn 14 ngày.
3. Người vận hành chọn trace cần điều tra dài hạn và lưu thủ công vào archive storage.
4. Archive backend có policy retention riêng, ví dụ 90 ngày.
5. Snapshot backend theo lịch phù hợp với mục tiêu phục hồi.
6. Metrics cảnh báo index tăng bất thường, policy action failed, dung lượng gần đầy và cleanup job không chạy.

Không nên lưu mọi trace vào archive tự động nếu mục tiêu archive chỉ dành cho incident. Điều đó làm mất lợi ích phân tầng và khiến archive trở thành bản sao toàn bộ primary.

## Thực hành tốt

- Xác định rõ retention mục tiêu cho primary, archive và snapshot.
- Phân biệt rollover, lookback và deletion; chúng không thay thế cho nhau.
- Với time-based indices, lên lịch index cleaner và giám sát kết quả.
- Với manual rollover, vận hành đầy đủ init, rollover, lookback và cleanup.
- Với Elasticsearch, ưu tiên ILM khi muốn backend tự quản lý rollover và retention.
- Với OpenSearch, dùng ISM policy phù hợp; không dùng Elasticsearch ILM syntax hoặc `use_ilm` như thể đó là ISM.
- Dùng index pattern cụ thể và kiểm tra policy attachment trước khi bật delete action.
- Không áp dụng policy xóa lên wildcard toàn cluster.
- Tính dung lượng theo ingest rate, retention, trace size, shard và replica.
- Kiểm tra index age và thời điểm thực thi policy; retention theo index không phải TTL từng span.
- Duy trì snapshot/backup nếu cần khả năng phục hồi sau khi xóa.
- Dùng archive storage cho trace được chọn thủ công và cần giữ lâu hơn primary.
- Theo dõi policy failure, index growth, alias, snapshot và dung lượng backend.
- Tách quyền đọc, ghi và xóa index; giới hạn quyền cho cleaner hoặc lifecycle automation.

## Tài liệu tham khảo

- [Jaeger v2 – Elasticsearch storage](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/)
- [Jaeger v2 – OpenSearch storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/)
- [Jaeger v2 – Storage backends and archive storage](https://www.jaegertracing.io/docs/2.23/storage/)
- [Elasticsearch – Index Lifecycle Management](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html)
- [OpenSearch – Index State Management](https://docs.opensearch.org/latest/im-plugin/ism/index/)
- [OpenSearch – ISM policies](https://docs.opensearch.org/latest/im-plugin/ism/policies/)
- [OpenSearch – ISM API](https://docs.opensearch.org/latest/im-plugin/ism/api/)
