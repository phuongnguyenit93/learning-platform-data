# Thiết kế shard size và tránh quá nhiều shard nhỏ

Kích thước shard ảnh hưởng trực tiếp đến khả năng lập chỉ mục, tìm kiếm, phục hồi và mở rộng Elasticsearch. Quá nhiều shard nhỏ làm tăng chi phí quản lý và khiến một truy vấn phải làm việc với nhiều shard hơn cần thiết. Shard quá lớn lại mất nhiều thời gian phục hồi hoặc di chuyển, có thể tập trung tải lên một vài node và làm giảm tính linh hoạt khi phân phối công việc. Thiết kế tốt bắt đầu từ lượng dữ liệu primary dự kiến, kiểu truy vấn, tốc độ ghi, thời gian lưu trữ và năng lực phần cứng.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Tối ưu ghi và dung lượng**, bài này tập trung vào cách chọn số primary shard, ước lượng kích thước mỗi shard, kiểm soát số shard phát sinh theo thời gian và xử lý index đã được tạo với kích thước chưa phù hợp.

## 1. Hiểu shard và kích thước shard

Một Elasticsearch index được chia thành một hoặc nhiều **primary shard**. Mỗi primary shard là một Lucene index độc lập, chứa một phần document của Elasticsearch index. Khi ghi document, Elasticsearch lấy giá trị routing, băm giá trị đó rồi ánh xạ kết quả vào số primary shard; mặc định giá trị routing chính là **_id**. Primary shard được chọn chịu trách nhiệm xử lý thao tác ghi cho document và các replica tương ứng.

**Replica shard** là bản sao của primary shard. Replica có thể phục vụ truy vấn tìm kiếm và thay thế primary khi node gặp sự cố, tùy tình trạng cluster và việc phân bổ shard. Replica tăng số shard copy và dung lượng đĩa cần dùng; nó không chia nhỏ dữ liệu primary thành nhiều phần hơn.

Cần phân biệt ba khái niệm:

- **Số primary shard**: số phân vùng dữ liệu logic của index. Giá trị này được quyết định khi tạo index.
- **Số replica**: số bản sao bổ sung cho mỗi primary shard. Giá trị có thể thay đổi bằng index settings.
- **Kích thước shard**: lượng dữ liệu mà một shard copy lưu trên đĩa. Khi tính kích thước để thiết kế primary shard, cần xem dung lượng primary, không cộng replica vào tử số.

Ví dụ, một index có 4 primary shard và 1 replica có 8 shard copy. Nếu mỗi primary shard lưu khoảng 25 GB, tổng dung lượng dữ liệu của primary là khoảng 100 GB; các replica làm dung lượng lưu trữ của index tăng lên khoảng 200 GB, chưa tính translog, segment merge tạm thời và khoảng trống vận hành.

Số byte trên đĩa không bằng kích thước JSON đầu vào. Mapping, analyzer, doc values, inverted index, stored fields, compression, số lượng field và đặc điểm dữ liệu đều ảnh hưởng dung lượng. Hãy dùng số liệu của index đại diện sau khi đã nạp dữ liệu và merge ổn định để dự báo.

## 2. Vì sao shard quá nhỏ gây tốn tài nguyên?

Một shard nhỏ vẫn cần được cluster quản lý như một shard độc lập. Khi số shard tăng cao, chi phí quản lý cộng dồn:

- **Bộ nhớ và metadata:** mỗi shard có cấu trúc metadata, trạng thái, mapping và các cấu trúc phục vụ truy vấn. Số shard lớn có thể làm tăng heap và chi phí quản lý cluster state, đặc biệt khi có nhiều index và mapping phức tạp.
- **Segment và file handle:** mỗi shard quản lý các Lucene segment và file tương ứng. Nhiều shard, mỗi shard có nhiều segment, làm tăng số cấu trúc cần theo dõi và thao tác.
- **Fan-out truy vấn:** truy vấn trên nhiều index hoặc toàn bộ cluster có thể phải gửi công việc đến nhiều shard rồi tổng hợp kết quả. Nhiều shard nhỏ làm tăng số lần điều phối, request nội bộ và kết quả trung gian.
- **Indexing và merge:** mỗi shard có buffer, refresh, flush và segment merge riêng. Dữ liệu bị chia thành quá nhiều shard có thể làm tăng công việc nền và phân mảnh tài nguyên.
- **Recovery và relocation:** khi node rời cluster hoặc shard được phân bổ lại, Elasticsearch phải khôi phục hoặc sao chép nhiều shard copy. Một lượng lớn shard nhỏ vẫn tạo ra nhiều tác vụ, metadata và kết nối cần điều phối.
- **Vận hành:** danh sách shard dài làm việc kiểm tra allocation, snapshot, restore, rolling restart và xử lý sự cố phức tạp hơn.

Một index có hàng trăm shard chỉ vài trăm MB thường là dấu hiệu cần xem lại cách chia index, rollover hoặc số primary shard. Tuy nhiên, không có một con số shard duy nhất phù hợp cho mọi cluster: chi phí thực tế còn phụ thuộc mapping, số segment, số field, cache, workload và cấu hình node.

## 3. Vì sao shard quá lớn cũng không tốt?

Shard lớn giảm số lượng shard cần quản lý, nhưng có những đánh đổi:

- **Thời gian phục hồi dài:** node mới hoặc shard replica cần sao chép nhiều dữ liệu hơn. Trong thời gian phục hồi, cluster có thể thiếu replica và chịu thêm tải mạng, đĩa, CPU.
- **Di chuyển và cân bằng chậm:** relocation một shard lớn tiêu tốn băng thông và I/O lâu hơn. Khi node mất cân bằng, việc đưa cluster về trạng thái ổn định có thể kéo dài.
- **Ít lựa chọn phân phối:** nếu index chỉ có một hoặc hai primary shard, số đơn vị công việc có thể phân bổ độc lập bị giới hạn. Một shard nóng có thể trở thành điểm nghẽn.
- **Khó điều chỉnh tăng trưởng:** một index có primary shard quá lớn có thể cần reindex hoặc split để tăng số phân vùng; cả hai đều tiêu tốn tài nguyên và cần kế hoạch chuyển đổi.
- **Phạm vi ảnh hưởng lớn hơn:** khi một shard lớn bị phục hồi, merge hoặc chịu truy vấn nặng, thời gian và tài nguyên cần thiết thường đáng kể hơn một shard nhỏ.

Mục tiêu là cân bằng giữa chi phí quản lý, khả năng song song, tốc độ phục hồi và yêu cầu tìm kiếm. Không nên chọn số shard chỉ dựa trên tổng số node hoặc mong muốn có một shard trên mỗi node.

## 4. Chọn kích thước mục tiêu

Với nhiều workload Elasticsearch thông dụng, **10–50 GB cho mỗi primary shard** là khoảng khởi đầu thường được dùng để thiết kế và benchmark. Đây là kinh nghiệm tham khảo, không phải giới hạn cứng. Một shard 8 GB có thể hợp lý cho index nhỏ hoặc dữ liệu có yêu cầu phục hồi rất nhanh; một shard lớn hơn có thể phù hợp với workload tuần tự, ít truy vấn hoặc dung lượng lưu trữ đặc thù nếu thời gian recovery được chấp nhận.

Khi chọn điểm mục tiêu trong khoảng này, hãy xét:

- **Tốc độ ghi:** workload ingest cao có thể cần nhiều primary shard để phân phối indexing và merge. Số shard tăng cũng làm tăng chi phí điều phối, nên cần load test.
- **Độ trễ tìm kiếm:** truy vấn trên nhiều shard có thêm chi phí fan-out và reduce. Nếu ứng dụng thường truy vấn một index nhỏ hoặc một tập dữ liệu giới hạn, số shard thấp có thể hiệu quả hơn.
- **Kích thước document và mapping:** số document không đủ để dự đoán dung lượng. Document có nhiều field, nested object, text dài hoặc vector có thể chiếm dung lượng rất khác nhau.
- **Thời gian recovery:** shard phải được khôi phục trong khoảng thời gian vận hành chấp nhận được. Shard càng lớn, việc copy và dựng lại dữ liệu thường càng lâu.
- **Phần cứng:** tốc độ đĩa, IOPS, throughput mạng, CPU, heap và số node data ảnh hưởng giới hạn thực tế.
- **Tính chất dữ liệu:** dữ liệu time-series thường tăng theo thời gian và có retention; dữ liệu giao dịch lâu dài có thể cần index ổn định hoặc rollover theo dung lượng.
- **Số shard trên mỗi node:** cần tính cả primary và replica của tất cả index đang hoạt động, không chỉ một index riêng lẻ.

Không dùng một quy tắc cứng kiểu “mỗi GB heap luôn chứa được N shard” để thay thế đo đạc. Số shard an toàn còn tùy mapping, segment, query cache, field data, số index và workload. Theo dõi heap, CPU, số file, segment count, thời gian GC và cluster state trong tải thực tế.

## 5. Tính số primary shard từ dung lượng dữ liệu

Ước lượng bằng dung lượng **primary data** dự kiến và kích thước mục tiêu mỗi primary shard:

\[
N_{\text{primary}} =
\left\lceil
\frac{D_{\text{primary}}}{S_{\text{target}}}
\right\rceil
\]

Trong đó:

- \(D_{\text{primary}}\) là dung lượng primary dự kiến của index sau khi nạp dữ liệu đại diện.
- \(S_{\text{target}}\) là kích thước mục tiêu của một primary shard.
- Hàm làm tròn lên bảo đảm không vượt quá mục tiêu chỉ vì phần dư.

Ví dụ, một index dự kiến có 180 GB primary data và mục tiêu là 30 GB mỗi primary shard:

\[
N_{\text{primary}} = \lceil 180 / 30 \rceil = 6
\]

Bắt đầu với 6 primary shard, sau đó benchmark để xem indexing throughput, search latency, recovery và phân bố shard có đáp ứng yêu cầu không.

Đối với dữ liệu tăng theo ngày, có thể tính trên lượng primary data của mỗi backing index:

\[
N_{\text{primary/index}} =
\left\lceil
\frac{D_{\text{primary/day}}}{S_{\text{target}}}
\right\rceil
\]

Ví dụ, nếu một ngày tạo ra khoảng 90 GB primary data và mục tiêu là 30 GB mỗi shard, một index theo ngày có thể bắt đầu với 3 primary shard. Nếu dữ liệu tăng gấp đôi theo mùa hoặc chiến dịch, hãy kiểm tra khả năng rollover sớm và dự báo tăng trưởng.

### Dùng số liệu nào để ước lượng?

Với index đang chạy, xem **pri.store.size** để lấy tổng dung lượng primary và **store.size** để xem dung lượng cả primary lẫn replica. Không dùng **store.size** để tính số primary shard vì nó đã bao gồm replica.

~~~http
GET _cat/indices?v&h=health,status,index,pri,rep,docs.count,pri.store.size,store.size&s=index
~~~

Xem kích thước từng shard để phát hiện phân bố lệch:

~~~http
GET _cat/shards?v&h=index,shard,prirep,state,docs,store,node&s=index,shard
~~~

Nếu shard có kích thước chênh lệch lớn, không nên chỉ lấy tổng dung lượng chia đều cho số shard rồi kết luận. Kiểm tra custom routing, phân bố document, tốc độ ghi và các shard nóng. Một shard lớn bất thường có thể khiến rollover theo dung lượng kích hoạt sớm hoặc tạo điểm nóng.

Với index mới, hãy tạo một index thử nghiệm có mapping, analyzer và cấu hình tương tự production, nạp tập dữ liệu đại diện rồi đo **pri.store.size**. Nếu mới chỉ có JSON thô, hãy nạp thử để đo tỷ lệ giữa dung lượng nguồn và dung lượng index thực tế. Đừng dự báo bằng kích thước file JSON hoặc kích thước request bulk đơn thuần.

## 6. Tính tổng shard copy và dung lượng lưu trữ

Mỗi primary shard có thể có nhiều replica. Nếu một index có \(P\) primary shard và \(R\) replica cho mỗi primary, tổng số shard copy là:

\[
N_{\text{copies}} = P \times (1 + R)
\]

Nếu có nhiều index hoặc backing index:

\[
N_{\text{cluster}} =
\sum_{i=1}^{n} P_i \times (1 + R_i)
\]

Ví dụ, một index có 6 primary và 1 replica sẽ có 12 shard copy. Nếu có 30 backing index cùng cấu hình, chúng tạo ra 360 shard copy trên cluster.

Replica không làm giảm kích thước primary shard. Replica chủ yếu tăng tính sẵn sàng và khả năng phục vụ search; mỗi replica vẫn cần dung lượng đĩa và tài nguyên để indexing, refresh, merge và recovery.

Ước lượng dung lượng dữ liệu trên đĩa:

\[
D_{\text{copies}} \approx
D_{\text{primary}} \times (1 + R)
\]

Đây là ước lượng dung lượng shard copy, chưa phải dung lượng đĩa cần cấp phát cuối cùng. Hệ thống còn cần khoảng trống cho translog, segment merge, recovery, snapshot hoạt động, biến động tăng trưởng và disk watermark. Cần duy trì headroom đủ để node tiếp tục hoạt động khi một shard được di chuyển hoặc phục hồi.

Ví dụ: một ngày tạo 90 GB primary data, retention 30 ngày và 1 replica:

- Primary data đang lưu khoảng \(90 \times 30 = 2.700\) GB.
- Tổng shard copy cần lưu khoảng \(2.700 \times 2 = 5.400\) GB.
- Nếu mỗi backing index có 3 primary shard, 30 backing index tạo \(3 \times 30 \times 2 = 180\) shard copy.

Dung lượng thực tế cần lớn hơn 5.400 GB để có khoảng trống vận hành. Không nên cấp đĩa đúng bằng tổng shard copy rồi chờ disk watermark mới mở rộng.

## 7. Thiết kế số shard cho dữ liệu time-series

Log, metric và event thường tăng đều theo thời gian, được truy vấn theo khoảng thời gian và có chính sách retention. Nếu tạo một index mới cho mỗi giờ hoặc mỗi ngày với quá nhiều primary shard, cluster có thể tích lũy hàng nghìn shard nhỏ.

**Data stream** kết hợp backing index và rollover là một cách phù hợp cho nhiều workload append-only có trường timestamp. Một data stream có write index hiện tại; khi rollover, Elasticsearch tạo backing index mới và chuyển thao tác ghi sang index mới. Các backing index cũ tiếp tục phục vụ truy vấn cho đến khi bị xóa theo lifecycle policy.

Chọn số primary shard trong index template dựa trên dung lượng dữ liệu dự kiến của mỗi backing index. Dùng điều kiện rollover để giới hạn kích thước của primary shard lớn nhất, đồng thời dùng điều kiện tuổi hoặc số document để tránh backing index tồn tại quá lâu khi lưu lượng thấp.

Ví dụ policy dưới đây rollover khi primary shard lớn nhất đạt 30 GB hoặc index đạt một ngày tuổi; điều kiện nào đến trước sẽ kích hoạt rollover. Sau 30 ngày, index đủ tuổi sẽ bị xóa theo delete phase:

~~~json
PUT _ilm/policy/logs-rollover-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "30gb",
            "max_age": "1d"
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

Tạo composable index template cho data stream:

~~~json
PUT _index_template/logs-template
{
  "index_patterns": ["logs-*"],
  "data_stream": {},
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1,
      "index.lifecycle.name": "logs-rollover-policy"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "service.name": {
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

Tạo data stream:

~~~http
PUT _data_stream/logs-app
~~~

Ghi document có timestamp:

~~~http
POST logs-app/_doc
{
  "@timestamp": "2026-11-29T10:15:00Z",
  "service.name": "checkout",
  "message": "Payment request completed"
}
~~~

Trong ví dụ, template đặt 3 primary shard cho mỗi backing index. Điều kiện **max_primary_shard_size** theo dõi shard primary lớn nhất, không phải tổng dung lượng toàn index. Nếu mỗi primary shard đạt khoảng 30 GB, tổng primary data của backing index có thể vào khoảng 90 GB. Số liệu thực tế có thể thấp hơn hoặc lệch giữa các shard.

Rollover conditions là ngưỡng kích hoạt, không phải lịch đóng index chính xác đến từng giây. ILM kiểm tra và thực hiện hành động theo chu kỳ của nó; backing index có thể vượt ngưỡng một khoảng trước khi rollover hoàn tất. Điều kiện tuổi giúp kiểm soát index có lưu lượng thấp, còn điều kiện kích thước bảo vệ index có lưu lượng cao.

Với workload dùng index alias truyền thống, có thể cấu hình ILM rollover alias và đặt write index. Với data stream, không cần tự quản lý write alias. Hãy chọn một mô hình ghi nhất quán và kiểm tra template thực sự được áp dụng cho index mới.

## 8. Chọn replica và phân bổ trên node

Số replica cần được chọn theo yêu cầu sẵn sàng, topology và tải search. Một replica giúp có bản sao shard trên node khác và có thể tăng năng lực phục vụ tìm kiếm. Tuy nhiên, tăng replica làm tăng dung lượng, số shard copy, lưu lượng indexing tới các bản sao và công việc recovery.

Một số nguyên tắc:

- Bảo đảm primary và replica của cùng shard không nằm trên cùng node. Elasticsearch allocation awareness và shard allocation decider hỗ trợ phân phối theo node hoặc attribute.
- Với cluster nhiều zone, dùng awareness theo zone để tránh đặt mọi bản sao trong một vùng lỗi.
- Không đặt replica bằng số node chỉ để “tận dụng” cluster. Số replica cần theo mục tiêu availability và search throughput.
- Đánh giá số shard copy trên từng node sau khi tính tất cả index đang hoạt động, bao gồm index cũ còn trong retention.
- Đừng kỳ vọng replica giải quyết một primary shard quá lớn hoặc routing skew. Replica có cùng dữ liệu và kích thước logic với primary.

Nếu một cluster có quá ít node data so với số shard copy, một node có thể nhận quá nhiều shard và trở thành điểm nóng. Nếu có nhiều node nhưng index chỉ có một primary shard, khả năng phân phối indexing của index đó vẫn bị giới hạn. Cần thiết kế primary count và replica count cùng với topology thực tế.

## 9. Routing và phân bố dữ liệu

Mặc định, Elasticsearch dùng **_id** làm routing value rồi băm giá trị đó để chọn primary shard theo số shard hiện có. Cách này thường phân bố document khá đều khi ID có tính phân tán tốt. Custom routing cho phép đưa các document liên quan về cùng shard, ví dụ theo **tenant_id** hoặc **customer_id**, giúp một số truy vấn chỉ cần đọc một phần index.

Custom routing có thể giảm fan-out nhưng làm tăng nguy cơ shard skew. Nếu một tenant hoặc một khóa có lưu lượng lớn, nhiều document có thể dồn vào một shard, khiến shard đó lớn hơn và nóng hơn các shard còn lại. Kích thước trung bình của index khi đó che giấu vấn đề phân bố không đều.

Khi cân nhắc routing:

- Đo số document và dung lượng trên từng primary shard, không chỉ tổng index.
- Xác định phân phối tần suất theo routing key và các tenant lớn bất thường.
- Kiểm tra truy vấn có luôn gửi đúng routing value hay vẫn broadcast đến mọi shard.
- Tránh dùng một routing key có cardinality thấp nếu dữ liệu hoặc lưu lượng không cân bằng.
- Kiểm tra **routing_partition_size** nếu thiết kế cần phân tán một routing key qua một nhóm shard; đây là quyết định mapping/index-time và cần đánh giá trước khi tạo index.

Không chọn số primary shard chỉ bằng cách chia đều dung lượng nếu custom routing khiến phân bố không đồng đều. Hãy benchmark với phân phối dữ liệu gần production.

## 10. Điều chỉnh index đã tồn tại

Số primary shard là thuộc tính tĩnh của index. Không thể đổi trực tiếp **index.number_of_shards** của một index đã tạo bằng update settings như cách thay đổi **number_of_replicas**. Khi số shard hiện tại không còn phù hợp, cần tạo index khác bằng một trong các cách sau.

### Reindex sang index mới

Reindex phù hợp khi cần thay đổi số primary shard, mapping, analyzer hoặc chuẩn hóa dữ liệu. Tạo index đích với settings và mapping mong muốn, sau đó copy document từ index nguồn:

~~~json
PUT products-v2
{
  "settings": {
    "number_of_shards": 4,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text"
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
~~~

~~~json
POST _reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

Sau khi kiểm tra document count, mapping, truy vấn và ứng dụng, có thể chuyển alias đọc/ghi sang index mới. Với hệ thống vẫn đang ghi, cần kế hoạch đồng bộ các thay đổi phát sinh trong thời gian reindex: tạm dừng ghi, dual-write có kiểm soát hoặc dùng cơ chế bắt kịp thay đổi. Chỉ cutover sau khi xác nhận dữ liệu đã đầy đủ và nhất quán.

### Shrink khi muốn giảm số shard

Shrink tạo index mới với số primary shard ít hơn index nguồn. Thao tác này có điều kiện về allocation: index nguồn phải ở trạng thái phù hợp, các shard primary cần được đưa về cùng một node theo yêu cầu của thao tác, và index thường phải được đặt read-only trong quá trình shrink. Số shard đích phải phù hợp với số shard nguồn và ràng buộc của Elasticsearch.

Shrink hữu ích khi index cũ đã hoàn tất ghi, có nhiều shard nhỏ và muốn giảm overhead lưu trữ hoặc truy vấn. Việc đưa tất cả shard nguồn về một node có thể tốn dung lượng tạm thời và thời gian; cần kiểm tra điều kiện, dung lượng và tài liệu đúng phiên bản trước khi chạy.

### Split khi muốn tăng số shard

Split tạo index mới với số primary shard lớn hơn index nguồn. Số shard đích phải là bội số hợp lệ của số shard nguồn và cấu hình routing shard của index phải hỗ trợ phép chia đó. Index nguồn cần được đặt read-only trong quá trình thao tác.

Split có thể hữu ích khi index đã tăng dung lượng hoặc cần nhiều phân vùng hơn để tăng khả năng phân phối. Tuy nhiên, split không thay thế việc lập kế hoạch ban đầu; hãy xem xét routing shard và các ràng buộc ở thời điểm tạo index.

### Chọn phương án

| Tình trạng | Hướng xử lý thường phù hợp |
|---|---|
| Index mới, cần số shard khác | Tạo index với settings đúng ngay từ đầu |
| Index đang ghi, primary shard quá lớn hoặc quá ít | Reindex hoặc split theo điều kiện phù hợp |
| Index đã ngừng ghi, nhiều shard nhỏ | Shrink để giảm số primary shard |
| Dữ liệu time-series sẽ tiếp tục tăng | Điều chỉnh template và rollover cho backing index tiếp theo |
| Shard không đều do custom routing | Xem lại routing key và phân bố dữ liệu; có thể cần reindex với chiến lược routing mới |

Không xóa index nguồn ngay sau khi tạo index đích. Giữ đường lui trong thời gian xác minh, theo retention và quy trình sao lưu của hệ thống.

## 11. Giám sát shard size và số shard trong cluster

Theo dõi xu hướng thay vì chỉ kiểm tra một lần. Những chỉ số hữu ích gồm:

- Tổng số primary shard và replica shard copy.
- Kích thước primary theo từng index và từng shard.
- Số document trên mỗi shard.
- Phân bố shard copy trên từng data node.
- Heap, CPU, disk I/O, network throughput và thời gian GC.
- Segment count, merge time, indexing pressure và search latency.
- Recovery duration, relocation, unassigned shard và trạng thái cluster health.
- Tốc độ tăng dung lượng theo ngày và thời gian còn lại trước khi rollover.

Các API sau giúp kiểm tra nhanh:

~~~http
GET _cluster/health
~~~

~~~http
GET _cat/indices?v&h=health,status,index,pri,rep,docs.count,pri.store.size,store.size&s=index
~~~

~~~http
GET _cat/shards?v&h=index,shard,prirep,state,docs,store,node&s=index,shard
~~~

~~~http
GET _cat/allocation?v
~~~

~~~http
GET logs-app/_stats/store,docs,indexing,search,segments
~~~

Đọc kết quả cùng nhau. Ví dụ, một index có **pri.store.size** lớn nhưng mỗi primary shard có kích thước đều có thể là thiết kế hợp lý. Một index có tổng dung lượng nhỏ nhưng hàng trăm primary shard lại có thể tạo overhead không cần thiết. Một node có nhiều shard hơn các node khác có thể phản ánh allocation constraints, disk watermark, awareness hoặc shard size không đồng đều.

Khi có shard unassigned hoặc relocation kéo dài, kiểm tra allocation explain và recovery API để biết nguyên nhân. Không giảm số shard hoặc thay đổi replica một cách mù quáng chỉ để làm dashboard xanh; thao tác đó có thể giảm availability hoặc làm tăng tải trong lúc cluster đang phục hồi.

## 12. Quy trình thiết kế và benchmark

Áp dụng quy trình sau trước khi tạo index production:

1. **Đo dữ liệu đại diện:** lấy mẫu có mapping, analyzer và document size giống production. Nạp thử rồi ghi nhận primary store size.
2. **Dự báo tăng trưởng:** ước lượng dung lượng primary mỗi ngày, retention, tăng trưởng theo mùa và lượng dữ liệu cần giữ đồng thời.
3. **Chọn kích thước mục tiêu:** dùng 10–50 GB làm khoảng tham khảo ban đầu, rồi chọn theo recovery time, throughput và latency yêu cầu.
4. **Tính số primary:** chia dung lượng primary dự kiến cho mục tiêu mỗi shard và làm tròn lên.
5. **Tính shard copy:** nhân số primary với \(1 + R\), rồi nhân số backing index hoặc index đang hoạt động.
6. **Đối chiếu topology:** kiểm tra số data node, disk, heap, zone awareness và khả năng phân phối shard.
7. **Tạo template và lifecycle:** cấu hình primary count, replica, mapping và rollover để index mới được tạo đúng chuẩn.
8. **Load test:** chạy indexing và search đồng thời, đo p50/p95/p99, CPU, heap, merge, recovery và phân bố shard.
9. **Kiểm tra sau tăng trưởng:** xác nhận shard size thực tế, rollover và tổng shard copy theo retention.
10. **Lập kế hoạch thay đổi:** nếu index cũ không phù hợp, chọn reindex, split hoặc shrink và chuẩn bị cutover có thể khôi phục.

Benchmark phải dùng dữ liệu và query gần với production. Một bài test chỉ bulk insert rồi dừng không phản ánh chi phí refresh, merge, search đồng thời, replica và recovery. Hãy đo trong điều kiện cluster có số node, replica và retention gần với môi trường triển khai.

## 13. Ví dụ thiết kế hoàn chỉnh

Một hệ thống thu thập event có các đặc điểm:

- Primary data sau khi index khoảng 120 GB mỗi ngày.
- Dữ liệu được giữ trong 30 ngày.
- Mục tiêu ban đầu là khoảng 30 GB cho mỗi primary shard.
- Mỗi primary có 1 replica.
- Cluster có 6 data node, được phân bổ qua các zone.

Tính số primary shard cho một backing index theo ngày:

\[
P = \lceil 120 / 30 \rceil = 4
\]

Tổng shard copy cho một backing index:

\[
C = 4 \times (1 + 1) = 8
\]

Với 30 backing index đang được giữ:

\[
C_{\text{total}} = 8 \times 30 = 240
\]

Nếu phân phối tương đối đều trên 6 data node, trung bình khoảng 40 shard copy mỗi node. Đây chỉ là phép ước lượng ban đầu; allocation thực tế còn phụ thuộc shard awareness, disk usage, node capacity và các index khác trong cluster.

Dung lượng primary trong retention window:

\[
D_{\text{primary}} = 120 \times 30 = 3.600\ \text{GB}
\]

Dung lượng shard copy với 1 replica:

\[
D_{\text{copies}} \approx 3.600 \times 2 = 7.200\ \text{GB}
\]

Cluster cần dung lượng đĩa cao hơn 7.200 GB để có headroom cho merge, recovery, translog, tăng trưởng và disk watermark. Trước khi chốt cấu hình, cần đo **pri.store.size** của dữ liệu đại diện, kiểm tra phân bố từng shard và chạy load test.

Nếu lưu lượng có thể tăng gấp đôi trong một đợt cao điểm, rollover theo **max_primary_shard_size** giúp backing index không tiếp tục tăng vô hạn. Nếu số backing index tăng nhanh hơn dự kiến, cần xem lại thời gian rollover, retention và tổng shard copy, vì mỗi backing index mới đều tạo thêm primary và replica shard.

## 14. Những lỗi thiết kế thường gặp

- **Tạo nhiều primary shard theo thói quen:** số shard mặc định hoặc cấu hình từ một workload khác có thể không phù hợp với dữ liệu hiện tại.
- **Tạo index rất nhỏ theo giờ:** nhiều index nhỏ tích lũy thành lượng lớn shard nhỏ, tăng overhead và fan-out.
- **Dùng store.size để tính primary shard:** giá trị này bao gồm replica; dùng pri.store.size để ước lượng dữ liệu primary.
- **Tăng replica để giảm kích thước shard:** replica tạo bản sao dữ liệu, không chia nhỏ primary shard.
- **Chỉ tính tổng dung lượng, bỏ qua shard skew:** custom routing có thể làm một primary shard lớn hoặc nóng bất thường.
- **Đặt số shard bằng số node:** một node có thể chứa nhiều shard copy và một index có thể cần nhiều primary hơn số node để phân phối throughput.
- **Dùng một con số shard trên mỗi GB heap như định luật:** heap và overhead phụ thuộc mapping, segment, field, cache và workload.
- **Không đặt rollover cho dữ liệu tăng liên tục:** backing index có thể lớn dần ngoài dự báo.
- **Tưởng có thể sửa index.number_of_shards bằng update settings:** primary count là thuộc tính tĩnh; cần reindex, split hoặc shrink.
- **Reindex rồi xóa nguồn ngay:** có thể mất đường lui nếu dữ liệu, mapping hoặc ứng dụng chưa được xác minh.
- **Benchmark chỉ bằng indexing:** bỏ qua search, merge, replica, recovery và thời gian GC sẽ tạo kết luận thiếu chính xác.

## 15. Checklist trước khi tạo index production

- [ ] Đã đo primary store size bằng dữ liệu và mapping đại diện.
- [ ] Số primary shard được tính từ dung lượng primary và kích thước mục tiêu.
- [ ] Kích thước shard đã được đối chiếu với tốc độ ghi, search latency và recovery time.
- [ ] Đã tính tổng shard copy của tất cả index và backing index trong retention.
- [ ] Replica được chọn theo availability và search throughput.
- [ ] Đã xem xét phân bố shard trên node và zone awareness.
- [ ] Routing key không tạo shard nóng hoặc shard lớn bất thường.
- [ ] Index template đặt đúng primary count cho index mới.
- [ ] Data stream hoặc write alias có rollover phù hợp với tốc độ tăng trưởng.
- [ ] Retention policy giới hạn số backing index và shard tích lũy.
- [ ] Cluster còn đủ disk headroom cho merge và recovery.
- [ ] Load test đã kiểm tra indexing, search, merge và recovery dưới tải đại diện.
- [ ] Có kế hoạch reindex, split hoặc shrink nếu thiết kế cần thay đổi.

Thiết kế shard là quyết định ảnh hưởng lâu dài đến chi phí và khả năng vận hành của Elasticsearch. Hãy lấy dung lượng primary thực tế làm cơ sở, chọn kích thước shard theo workload và recovery, tính cả replica cùng retention, rồi xác nhận bằng benchmark. Rollover và template giúp kiểm soát tăng trưởng về sau; theo dõi kích thước từng shard giúp phát hiện sớm shard nhỏ dư thừa, shard quá lớn hoặc phân bố dữ liệu mất cân bằng.

