# Chỉ mục theo thời gian, alias và chiến lược rollover

Jaeger lưu trace vào backend tìm kiếm như Elasticsearch hoặc OpenSearch bằng các index có mapping và cách phân vùng phù hợp với truy vấn trace. Khi dữ liệu tăng liên tục, việc để mọi span trong một index duy nhất khiến index phình lớn, shard khó quản lý và retention khó thực hiện. Chia index theo thời gian hoặc dùng rollover giúp giới hạn kích thước từng index, còn alias cung cấp tên logic ổn định để ứng dụng và người vận hành không phải thay tên index sau mỗi lần xoay vòng.

Ba khái niệm cần phối hợp:

- **Time-based index:** tên index gắn với ngày hoặc khoảng thời gian, giúp phân vùng dữ liệu và quản lý retention theo thời gian.
- **Alias:** tên logic trỏ tới một hoặc nhiều index vật lý; có thể dùng cho đọc, ghi hoặc cả hai tùy cấu hình.
- **Rollover:** tạo index kế tiếp khi index hiện tại đạt ngưỡng tuổi, kích thước hoặc số tài liệu, rồi chuyển write alias sang index mới.

Với Jaeger v2, cần xác minh storage extension và phiên bản backend đang dùng hỗ trợ cách đặt tên index, alias và lifecycle nào. Elasticsearch/OpenSearch có thể quản lý index bằng ILM/ISM, nhưng không nên mặc định plugin Jaeger tự động dùng alias hoặc tự hiểu mọi index template. Storage writer, query service, template và policy phải thống nhất về tên index và cách tìm dữ liệu.

## 1. Vì sao cần chia index?

Trace là dữ liệu phát sinh liên tục. Một hệ thống có thể ingest hàng nghìn hoặc hàng triệu span mỗi phút. Nếu ghi mãi vào một index:

- Số document và dung lượng tăng không giới hạn.
- Shard ngày càng lớn, gây áp lực lên heap, disk và recovery.
- Xóa dữ liệu cũ theo retention trở nên khó khăn nếu không có phân vùng.
- Truy vấn một khoảng thời gian ngắn có thể phải chạm tới nhiều dữ liệu không liên quan.
- Thay đổi mapping hoặc settings ảnh hưởng phạm vi dữ liệu lớn hơn.

Chia index theo thời gian hoặc rollover tạo các đơn vị vận hành nhỏ hơn. Có thể xóa index cũ theo retention, chuyển index ít truy cập sang tier rẻ hơn hoặc phục hồi một phần dữ liệu mà không tác động toàn bộ kho trace.

Không nên tạo index quá nhỏ hoặc quá thường xuyên. Mỗi index có overhead cluster state và mỗi shard tiêu thụ heap, file descriptor, segment metadata cùng tài nguyên nền. Mục tiêu là cân bằng giữa kích thước shard, số shard, tốc độ ghi, truy vấn và retention.

## 2. Các nhóm index trong storage Jaeger

Storage Elasticsearch/OpenSearch của Jaeger có thể sử dụng các nhóm dữ liệu riêng cho span, service và dependency, tùy phiên bản và cấu hình. Một cách đặt tên thường gặp trong các triển khai Jaeger là:

| Nhóm dữ liệu | Vai trò |
|---|---|
| Span index | Lưu span và dữ liệu cần để truy xuất trace |
| Service index | Hỗ trợ danh sách service và một số truy vấn tìm kiếm |
| Dependency index | Lưu dữ liệu quan hệ phụ thuộc nếu pipeline/job tạo dependency data |

Tên index thực tế có thể có prefix, hậu tố ngày hoặc cấu trúc khác. Không giả định mọi Jaeger v2 deployment đều dùng đúng các tên ví dụ hay cùng một schema. Hãy xem cấu hình storage, template đã cài, index thực tế và tài liệu đúng release trước khi tạo alias hoặc lifecycle policy.

Mỗi nhóm dữ liệu có workload khác nhau. Span index thường có write volume cao; service index thường nhỏ hơn; dependency index phụ thuộc cách và tần suất tạo dependency data. Có thể cần policy retention khác nhau cho từng nhóm. Không gắn cùng một lifecycle policy chỉ vì các index có chung prefix.

## 3. Index theo thời gian

Time-based index đưa mốc thời gian vào tên index. Ví dụ minh họa:

~~~text
jaeger-span-2026-12-06
jaeger-span-2026-12-07
jaeger-span-2026-12-08

jaeger-service-2026-12-06
jaeger-service-2026-12-07
jaeger-service-2026-12-08
~~~

Mỗi index chứa dữ liệu thuộc một ngày hoặc cửa sổ thời gian. Khi truy vấn khoảng 08/12, query service có thể giới hạn phạm vi index tương ứng thay vì quét toàn bộ lịch sử. Index cũ cũng có thể được xóa hoặc chuyển tier theo tuổi.

### Chọn độ hạt thời gian

| Chu kỳ index | Phù hợp khi | Điểm cần cân nhắc |
|---|---|---|
| Theo giờ | Ingest rất lớn hoặc cần retention/xóa dữ liệu chi tiết | Tạo nhiều index và shard hơn |
| Theo ngày | Workload ổn định, cần quản lý retention đơn giản | Index có thể quá lớn nếu traffic rất cao |
| Theo tuần/tháng | Dữ liệu ít, truy vấn thường rộng | Xóa dữ liệu cũ kém linh hoạt và index có thể lớn |

Không chọn chu kỳ chỉ dựa trên số ngày retention. Hãy ước lượng dung lượng mỗi ngày, số primary shard, kích thước shard, query latency và overhead cluster. Một ngày có traffic đột biến có thể tạo index lớn hơn nhiều so với ngày bình thường.

### Event time và ingest time

Một điểm quan trọng là thời điểm dùng để chọn index:

- **Event time:** thời điểm span được tạo hoặc bắt đầu theo timestamp trong telemetry.
- **Ingest time:** thời điểm backend nhận và ghi span.

Nếu index được chọn theo event time, span đến muộn có thể được ghi vào index của ngày trước. Điều này xảy ra khi SDK queue, Collector batch, Kafka backlog hoặc exporter retry kéo dài. Nếu index cũ đã bị xóa theo retention, dữ liệu đến muộn có thể không được lưu như mong muốn.

Nếu dùng ingest time, dữ liệu đến muộn được ghi vào index đang hoạt động, nhưng việc tìm kiếm theo event time vẫn cần query service biết cách tìm trong các index phù hợp. Không tự đổi quy tắc timestamp của Jaeger storage plugin; kiểm tra behavior của release và thử nghiệm với span đến muộn.

## 4. Alias: tên logic cho index vật lý

Alias là tên tham chiếu tới một hoặc nhiều index. Ứng dụng có thể dùng alias thay cho tên index cụ thể. Khi index thay đổi, alias được cập nhật để tiếp tục trỏ tới tập dữ liệu phù hợp.

Có hai vai trò phổ biến:

- **Read alias:** trỏ tới nhiều index để truy vấn trên toàn bộ cửa sổ dữ liệu còn hiệu lực.
- **Write alias:** trỏ tới một index đang nhận ghi; index đó được đánh dấu là write index.

Ví dụ:

~~~text
jaeger-span-read
    |--------------------|--------------------|
    v                    v                    v
jaeger-span-000041   jaeger-span-000042   jaeger-span-000043
                                           ^
                                           |
jaeger-span-write -------------------------+
~~~

Trong sơ đồ, read alias nhìn thấy nhiều index; write alias chỉ định index hiện tại. Đây là cách tổ chức minh họa. Jaeger storage backend phải được cấu hình hoặc hỗ trợ để ghi qua write alias và tìm kiếm qua read alias. Nếu plugin tự tạo index theo tên ngày, việc tạo alias ở backend không tự động làm plugin chuyển sang alias.

### Write index

Khi alias trỏ tới nhiều index, backend cần biết index nào nhận ghi. Trong Elasticsearch, alias có thể đánh dấu một index bằng is_write_index: true. Nếu alias có nhiều index nhưng không xác định write index trong trường hợp cần thiết, thao tác ghi có thể lỗi hoặc không có đích rõ ràng.

Không gán write alias tới nhiều index cùng lúc. Sau rollover, phải bảo đảm alias chuyển sang index mới theo một thao tác cập nhật nhất quán. Nếu writer tiếp tục ghi vào index cũ trong khi query service tìm qua alias khác, dữ liệu mới có thể không xuất hiện ở kết quả truy vấn.

### Read alias

Read alias có thể trỏ tới nhiều index vật lý. Nó giúp query client dùng một tên ổn định khi index mới được tạo và index cũ còn trong retention. Tuy nhiên, Jaeger Query không nhất thiết tự dùng một alias chung. Query service có thể tự tạo danh sách index dựa trên time range và storage configuration. Cần xác minh hành vi thực tế thay vì chỉ tạo alias rồi giả định Jaeger đã sử dụng nó.

## 5. Rollover khác gì index theo ngày?

Rollover tạo index mới khi index hiện tại đạt điều kiện, ví dụ:

- Đạt độ tuổi tối đa.
- Đạt kích thước primary shard hoặc kích thước index.
- Đạt số document.

Ví dụ chuỗi index:

~~~text
jaeger-span-000041  ->  jaeger-span-000042  ->  jaeger-span-000043
       write alias chuyển theo từng lần rollover
~~~

Time-based index xoay theo mốc lịch, chẳng hạn mỗi ngày. Rollover xoay khi điều kiện đạt, nên index có thể thay đổi vào bất kỳ thời điểm nào. Rollover hữu ích khi traffic dao động lớn: index ít traffic có thể tồn tại lâu hơn, còn index nhiều traffic được xoay sớm khi đạt kích thước.

Rollover không tự động xóa index cũ. Việc xóa, chuyển tier hoặc giữ lại phải được thực hiện bởi lifecycle policy hoặc quy trình retention riêng. Nếu chỉ rollover mà không có delete policy, số index vẫn tăng mãi.

## 6. Thiết kế ngưỡng rollover

Ngưỡng nên dựa trên kích thước shard và workload, không chỉ kích thước tổng index. Một số tiêu chí:

| Điều kiện | Ý nghĩa | Khi sử dụng |
|---|---|---|
| max_age | Tuổi tối đa của index | Giới hạn thời gian dữ liệu nằm trong write index |
| max_primary_shard_size | Kích thước primary shard lớn nhất | Tránh một primary shard quá lớn |
| max_size | Tổng kích thước index theo semantics của backend | Kiểm soát dung lượng index |
| max_docs | Số document | Hữu ích khi kích thước document tương đối ổn định |

Tên điều kiện và semantics khác nhau giữa Elasticsearch ILM và OpenSearch ISM cũng như phiên bản backend. Đọc tài liệu release trước khi cấu hình.

Nếu rollover quá sớm:

- Số index và shard tăng nhanh.
- Cluster state lớn hơn.
- Search phải mở nhiều shard hơn.
- Snapshot và lifecycle quản lý nhiều đối tượng hơn.

Nếu rollover quá muộn:

- Shard lớn, recovery lâu.
- Merge/compaction tốn tài nguyên.
- Query latency có thể tăng.
- Một shard mất nhiều thời gian để di chuyển hoặc phục hồi.

Không có một ngưỡng GB phù hợp cho mọi cluster. Benchmark với kích thước span, mapping, replica, heap, disk và query thực tế. Đặt cảnh báo trước khi shard đạt ngưỡng vận hành và theo dõi thời gian rollover.

## 7. Elasticsearch ILM: rollover và retention

Elasticsearch Index Lifecycle Management (ILM) có thể tự động chuyển index qua các phase, rollover và xóa index khi hết retention. Với alias-based rollover, write alias được khai báo trong index template và index đầu tiên phải được tạo với alias write được đánh dấu đúng.

Ví dụ policy minh họa:

~~~json
PUT _ilm/policy/jaeger-span-lifecycle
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
      },
      "delete": {
        "min_age": "14d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
~~~

Ví dụ này cho thấy policy rollover theo kích thước hoặc tuổi và xóa dữ liệu sau thời gian quy định. Nó không phải cấu hình Jaeger hoàn chỉnh. Trường min_age trong phase sau được tính theo vòng đời index theo semantics ILM; cần xác minh chính xác mốc thời gian và phase transition của Elasticsearch version đang dùng.

Index template cần gắn policy và write alias:

~~~json
PUT _index_template/jaeger-span-template
{
  "index_patterns": ["jaeger-span-*"],
  "template": {
    "settings": {
      "index.lifecycle.name": "jaeger-span-lifecycle",
      "index.lifecycle.rollover_alias": "jaeger-span-write",
      "number_of_shards": 3,
      "number_of_replicas": 1
    },
    "aliases": {
      "jaeger-span-read": {}
    }
  },
  "priority": 200
}
~~~

Khi tạo index khởi đầu, cần gắn write alias và chỉ định write index. Ví dụ:

~~~json
PUT jaeger-span-000001
{
  "aliases": {
    "jaeger-span-write": {
      "is_write_index": true
    },
    "jaeger-span-read": {}
  }
}
~~~

Đây là ví dụ quản trị index Elasticsearch tổng quát. Chỉ áp dụng nếu Jaeger storage writer và query path được cấu hình tương thích với các alias này. Nếu Jaeger tự quản lý tên index theo ngày hoặc yêu cầu schema/template riêng, hãy dùng cơ chế được Jaeger hỗ trợ và tránh tạo index song song ngoài luồng.

## 8. OpenSearch ISM: policy và rollover

OpenSearch dùng Index State Management (ISM) để chuyển index qua các state và chạy action như rollover, read-only hoặc delete. Ý tưởng tương tự ILM nhưng API, setting và policy schema khác nhau.

Một policy ISM thường có:

- State hot: index đang nhận ghi và được truy vấn thường xuyên.
- Action rollover: tạo index kế tiếp khi đạt ngưỡng.
- State warm hoặc cold nếu cluster có tier phù hợp.
- Transition dựa trên tuổi hoặc điều kiện.
- State delete: xóa index khi hết retention.

Ví dụ cấu trúc policy minh họa:

~~~json
PUT _plugins/_ism/policies/jaeger-span-policy
{
  "policy": {
    "description": "Rollover and expire Jaeger span indices",
    "default_state": "hot",
    "states": [
      {
        "name": "hot",
        "actions": [
          {
            "rollover": {
              "min_index_age": "1d",
              "min_size": "40gb"
            }
          }
        ],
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
    ]
  }
}
~~~

Policy trên minh họa state và action, không phải cấu hình có thể áp dụng nguyên trạng cho mọi bản OpenSearch. Cú pháp rollover, cách gắn policy vào index/template, alias setting và cách tính min_index_age cần được xác minh theo phiên bản ISM. Một số bản dùng plugin endpoint có prefix hoặc schema khác.

Không dùng ILM API của Elasticsearch trên OpenSearch hoặc ISM API của OpenSearch trên Elasticsearch. Cùng khái niệm lifecycle nhưng implementation không đồng nhất. Chọn đúng policy engine theo backend đang vận hành.

## 9. Template và mapping phải được quản lý cùng index lifecycle

Index template xác định settings, mappings và aliases cho index mới khớp pattern. Với Jaeger, template cần tương thích schema span, tag, service và các trường mà query service mong đợi.

Khi thiết kế template:

- Dùng template/schema do Jaeger release hỗ trợ làm nền.
- Đặt số primary shard và replica theo dung lượng, node count và yêu cầu sẵn sàng.
- Cấu hình lifecycle policy đúng index pattern.
- Khai báo alias nếu storage plugin sử dụng alias.
- Tránh dynamic mapping mở rộng không kiểm soát từ tag tùy ý.
- Kiểm tra field type cho timestamp, duration, service name và tag.
- Đặt template priority để tránh template khác ghi đè ngoài dự kiến.

Nếu mapping xung đột giữa index cũ và index mới, query qua read alias có thể lỗi hoặc trả kết quả không nhất quán. Ví dụ, một field từng là keyword nhưng index mới lại tạo thành object sẽ gây mapping conflict. Không sửa mapping của Jaeger bằng cách áp template tùy tiện; cần so sánh schema đúng release và xác định index nào đã được tạo với mapping sai.

## 10. Alias, rollover và Jaeger v2 phải thống nhất

Một hệ thống có thể có ba bên cùng quyết định tên index:

1. Jaeger storage writer chọn index hoặc write alias để ghi span.
2. Jaeger Query chọn index hoặc read alias để tìm trace.
3. Elasticsearch ILM/OpenSearch ISM tạo index mới, chuyển alias và xóa index cũ.

Nếu ba bên không thống nhất, có thể gặp các tình huống:

- Writer ghi vào alias cũ trong khi lifecycle đã chuyển write alias.
- Query tìm theo date pattern nhưng writer ghi vào rollover index không có ngày.
- Query dùng read alias nhưng alias không chứa index mới.
- Lifecycle xóa index mà Query vẫn đưa vào danh sách tìm kiếm.
- Index mới được tạo nhưng thiếu Jaeger mapping/template.

Trước khi bật rollover, xác nhận storage extension hỗ trợ alias theo đúng cách triển khai. Kiểm tra tên write target, read target, pattern index, template, policy và cách Query tạo danh sách index. Nếu plugin không hỗ trợ write alias hoặc rollover-managed index, dùng cơ chế index lifecycle được Jaeger hỗ trợ thay vì tự áp rollover ngoài luồng.

## 11. Retention và xóa index an toàn

Retention là chính sách thời gian dữ liệu được giữ lại. Rollover chỉ tạo index mới; lifecycle delete mới thực hiện xóa index cũ. Cần xác định retention theo nhu cầu điều tra, chi phí, quy định lưu trữ và khả năng phục hồi.

Ví dụ:

| Nhóm dữ liệu | Retention minh họa | Lý do |
|---|---:|---|
| Span index | 7–14 ngày | Dữ liệu chi tiết, tăng trưởng nhanh |
| Service index | Theo schema và chức năng tìm kiếm | Cần đồng bộ với thời gian span có thể tìm |
| Dependency index | Theo chu kỳ tạo và nhu cầu phân tích | Dùng cho topology theo khoảng thời gian |

Các con số chỉ là ví dụ. Cần xác nhận schema và cách Jaeger dùng từng nhóm index. Nếu service/dependency data hết hạn sớm hơn span, UI có thể thiếu service hoặc topology; nếu index phụ tồn tại lâu hơn span, nó có thể trỏ tới trace không còn.

Trước khi xóa index:

1. Xác nhận index thuộc đúng môi trường và prefix.
2. Kiểm tra tuổi, document count và retention policy.
3. Xác nhận index không còn là write index.
4. Kiểm tra read alias và query time range.
5. Xác nhận backup/snapshot theo chính sách.
6. Theo dõi lifecycle execution và lỗi delete.

Không xóa thủ công index đang được writer hoặc query sử dụng. Xóa index là thao tác mất dữ liệu; cần có backup và quy trình phê duyệt vận hành theo chính sách tổ chức.

## 12. Rollover và shard sizing

Một index thường có một hoặc nhiều primary shard cùng replica shard. Shard quá nhỏ làm tăng overhead quản lý; shard quá lớn làm tăng thời gian recovery, relocation và áp lực heap/disk. Kích thước phù hợp phụ thuộc backend version, hardware, document size, query pattern và số node.

Khi lập kế hoạch:

- Ước lượng bytes/span sau mapping và compression.
- Ước lượng span/day và tốc độ ingest peak.
- Chọn số primary shard để phân bố ghi và đọc hợp lý.
- Đặt rollover theo kích thước primary shard nếu backend hỗ trợ.
- Chừa dung lượng cho replica, merge/compaction và recovery.
- Kiểm tra tổng số shard trên mỗi node và cluster.

Không tăng primary shard của index hiện có bằng cách sửa setting sau khi tạo. Muốn đổi shard count thường cần reindex hoặc tạo index mới theo schema phù hợp. Thay đổi shard count trong template chỉ ảnh hưởng index được tạo sau đó.

Rollover theo max_primary_shard_size có thể giúp giới hạn kích thước từng primary shard, nhưng phải kiểm tra index có nhiều primary shard không và policy engine dùng điều kiện nào. Một index đạt tổng size lớn không đồng nghĩa mỗi primary shard đã đạt cùng kích thước.

## 13. Truy vấn qua nhiều index

Jaeger Query có thể cần tìm trace qua nhiều index theo time range. Nếu dùng time-based indices, query service cần xác định các index liên quan. Nếu dùng alias, alias có thể gom nhiều index còn retention. Nếu index pattern quá rộng, backend phải tìm qua nhiều shard hơn và query latency tăng.

Tối ưu truy vấn:

- Chọn time range đủ hẹp cho sự cố.
- Lọc service và operation khi đã biết.
- Hạn chế tag cardinality cao hoặc truy vấn tag không được index phù hợp.
- Giữ mapping nhất quán qua các index.
- Theo dõi số shard được query và search thread pool queue.
- Tránh một read alias chứa vô hạn index cũ.

Nếu truy vấn theo trace ID chậm nhưng service search nhanh, kiểm tra mapping và index path tương ứng. Nếu service search chậm, kiểm tra index phụ, tag dimensions, query range và số shard. Không chỉ tăng timeout; cần xem query profile, shard size và backend health.

## 14. Kiểm tra rollover và alias

Với Elasticsearch, có thể kiểm tra alias và index bằng các API quản trị như:

~~~text
GET _cat/indices/jaeger-span-*?v
GET _cat/aliases/jaeger-span-*?v
GET jaeger-span-write/_settings
GET _ilm/explain/jaeger-span-000001
~~~

Với OpenSearch, dùng API tương ứng:

~~~text
GET _cat/indices/jaeger-span-*?v
GET _cat/aliases/jaeger-span-*?v
GET _plugins/_ism/explain/jaeger-span-000001
~~~

Các endpoint có thể yêu cầu quyền quản trị và khác nhau theo phiên bản. Chỉ dùng lệnh GET để kiểm tra trước; thao tác rollover, policy update hoặc delete cần được thực hiện theo runbook.

Sau một lần rollover, xác minh:

1. Index mới đã được tạo với đúng template và mapping.
2. Write alias trỏ đúng một index mới với write flag.
3. Read alias chứa cả index cũ còn retention và index mới.
4. Lifecycle policy quản lý index mới.
5. Jaeger writer ghi được span mới.
6. Jaeger Query tìm được trace vừa ghi và trace cũ trong retention.

## 15. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Write alias không có write index | Index đầu tiên không gắn is_write_index hoặc rollover lỗi | Kiểm tra alias metadata và tạo/đặt write index đúng quy trình |
| Rollover không tạo index mới | Điều kiện chưa đạt, policy không gắn hoặc alias sai | Kiểm tra ILM/ISM explain và policy execution |
| Jaeger ghi vào index ngày nhưng lifecycle không rollover | Writer đang dùng date-based naming thay vì write alias | Xác minh storage configuration và cách plugin chọn index |
| Trace mới ghi không tìm thấy | Read alias/query index pattern không chứa index mới | Kiểm tra alias và Query index selection |
| Index mới có mapping khác | Template không áp dụng hoặc priority sai | Kiểm tra template simulation và mapping |
| Index tăng không giới hạn | Chưa có delete phase/state hoặc policy không quản lý index | Kiểm tra retention policy và lifecycle status |
| Quá nhiều shard | Rollover quá sớm, shard count quá lớn hoặc index quá nhỏ | Đánh giá lại shard sizing và chu kỳ rollover |
| Query chậm sau nhiều lần rollover | Alias quá rộng hoặc quá nhiều shard được tìm | Thu hẹp time range, kiểm tra alias và shard fan-out |
| Dữ liệu đến muộn bị mất | Index theo event time đã bị xóa hoặc không còn nhận ghi | Kiểm tra late spans, retention và index selection |
| Index read-only sau disk watermark | Backend đặt block do disk vượt ngưỡng | Giải phóng/mở rộng disk và xử lý block theo runbook |

## 16. Quy trình triển khai từng bước

1. Xác định backend là Elasticsearch hay OpenSearch và phiên bản cụ thể.
2. Xác định Jaeger v2 storage extension, schema và cách đặt tên index đang sử dụng.
3. Kiểm tra writer/query có hỗ trợ alias hay không.
4. Chọn time-based indices hoặc rollover alias theo khả năng được hỗ trợ.
5. Tạo template đúng mapping Jaeger, shard, replica và lifecycle settings.
6. Tạo policy ILM hoặc ISM tương ứng backend.
7. Tạo index khởi đầu và alias với write index chính xác nếu dùng alias.
8. Thử ghi span mẫu và tìm trace qua Jaeger Query.
9. Thử rollover trong môi trường staging bằng ngưỡng nhỏ.
10. Xác minh writer, read alias, template và policy sau rollover.
11. Kiểm thử retention/delete với dữ liệu thử nghiệm.
12. Triển khai production theo từng nhóm index, theo dõi lỗi và có phương án rollback.

Không bật policy trên toàn bộ index bằng wildcard rộng trước khi xác nhận pattern. Một policy áp nhầm vào index khác có thể rollover hoặc xóa dữ liệu không thuộc Jaeger. Dùng prefix riêng theo môi trường và nhóm dữ liệu.

## 17. Checklist vận hành

Trước khi đưa time-based indices hoặc rollover vào production:

- Đã xác định rõ tên index thực tế mà Jaeger writer tạo.
- Đã xác nhận Jaeger Query tìm kiếm theo pattern hay alias nào.
- Span, service và dependency index có retention phù hợp riêng.
- Event time và ingest time được hiểu đúng, kể cả span đến muộn.
- Template Jaeger đúng release được cài trước khi tạo index.
- Mapping nhất quán qua các index.
- Write alias chỉ có một write index.
- Read alias chứa mọi index cần truy vấn trong retention.
- ILM chỉ dùng với Elasticsearch; ISM chỉ dùng với OpenSearch.
- Rollover thresholds dựa trên shard size và workload đã đo.
- Delete phase/state được kiểm tra với index thử nghiệm.
- Cluster có đủ dung lượng cho replica, merge/compaction và recovery.
- Dashboard theo dõi index count, shard count, rollover failures và lifecycle status.
- Có runbook cho alias sai, rollover lỗi, mapping conflict, disk watermark và late spans.

## 18. Kết luận

Index theo thời gian chia dữ liệu trace thành các đơn vị gắn với cửa sổ thời gian. Alias cung cấp tên logic ổn định cho đọc hoặc ghi. Rollover tạo index mới khi đạt ngưỡng tuổi, kích thước hoặc document count; ILM của Elasticsearch và ISM của OpenSearch có thể quản lý rollover, chuyển tier và xóa index theo retention.

Trong Jaeger v2, các cơ chế này chỉ hoạt động đúng khi storage writer, Query service, index template, alias và lifecycle policy thống nhất về tên và cách truy cập index. Hãy xác minh behavior của đúng Jaeger/backend release, thử nghiệm với trace đến muộn và kiểm tra cả ghi lẫn truy vấn sau rollover. Quản lý index có kỷ luật giúp giữ hiệu năng và retention ổn định mà không làm mất khả năng tìm trace trong Jaeger.
