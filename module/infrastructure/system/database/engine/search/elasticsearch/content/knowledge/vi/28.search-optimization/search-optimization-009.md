# Tối ưu phản hồi, nén HTTP và thời gian truyền dữ liệu

Một truy vấn Elasticsearch có thể chạy nhanh ở phía máy chủ nhưng người dùng vẫn phải chờ lâu nếu phản hồi chứa quá nhiều dữ liệu hoặc phải đi qua một đường truyền có độ trễ cao. Ngược lại, bật nén HTTP có thể rút ngắn thời gian tải JSON nhưng không làm truy vấn tìm kiếm hay fetch nhanh hơn. Muốn cải thiện thời gian phản hồi đầu cuối, cần đo riêng thời gian xử lý trong Elasticsearch, kích thước payload, chi phí nén và thời gian truyền qua mạng.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong phạm vi chương **Tối ưu tìm kiếm**, bài này tập trung vào cách Elasticsearch tạo phản hồi REST, cách giảm dữ liệu cần trả về, cách bật nén HTTP và cách xác định độ trễ phát sinh ở đâu.

## 1. Hiểu các thành phần của thời gian phản hồi

Thời gian người dùng quan sát được là tổng của nhiều khoảng thời gian:

1. Client chuẩn bị request, lấy kết nối và thực hiện DNS hoặc TLS handshake nếu cần.
2. Request đi qua mạng, proxy hoặc load balancer tới node Elasticsearch.
3. Elasticsearch điều phối request tới các shard, thực thi query và thu thập kết quả.
4. Elasticsearch chạy fetch phase, dựng nội dung document và serialize phản hồi JSON.
5. Node có thể nén phản hồi, sau đó gửi dữ liệu qua mạng.
6. Client nhận dữ liệu, giải nén, parse JSON và chuyển kết quả cho ứng dụng.

Có thể biểu diễn gần đúng:

\[
T_{\text{end-to-end}} =
T_{\text{client/setup}} +
T_{\text{network/request}} +
T_{\text{server}} +
T_{\text{compression}} +
T_{\text{network/response}} +
T_{\text{client/parse}}
\]

Các thành phần có thể chồng lấp trong một số kiến trúc, vì vậy công thức này dùng để phân loại nguyên nhân chứ không phải phép cộng chính xác cho mọi hệ thống.

Elasticsearch trả trường **took** trong phản hồi search. Giá trị này biểu thị thời gian xử lý request ở phía Elasticsearch, tính bằng mili giây. Nó không đại diện cho toàn bộ thời gian mà ứng dụng quan sát: thời gian DNS, kết nối, truyền dữ liệu qua mạng và parse JSON ở client không nằm trong phép đo này.

Ví dụ, nếu took là 35 ms nhưng ứng dụng mất 420 ms mới hiển thị kết quả, cần điều tra payload, mạng, proxy, kết nối và xử lý ở client. Nếu took đã là 380 ms, trước tiên cần xem query, shard, fetch phase và tải của cluster. Cả hai trường hợp đều có thể đồng thời xảy ra.

Khi đo hiệu năng, nên ghi nhận ít nhất:

- took từ phản hồi Elasticsearch.
- Thời gian từ lúc ứng dụng gửi request đến byte đầu tiên (time to first byte, TTFB).
- Tổng thời gian request ở client.
- Kích thước phản hồi sau khi truyền và kích thước sau giải nén nếu công cụ đo cung cấp cả hai.
- Số document, số bucket aggregation và số trường được trả về.
- Các percentile p50, p95 và p99 dưới tải thực tế, thay vì chỉ nhìn thời gian trung bình.

## 2. Giảm lượng dữ liệu Elasticsearch phải trả về

Giảm payload thường là bước đầu tiên vì nó đồng thời giảm công việc fetch, serialize, nén, truyền và parse ở client. Hãy thiết kế phản hồi theo đúng dữ liệu màn hình hoặc tác vụ đang cần.

### Giới hạn số hit

Tham số **size** quyết định số hit tối đa được trả về. Nếu giao diện chỉ hiển thị một trang 20 sản phẩm, không nên tải hàng nghìn document rồi mới cắt danh sách ở ứng dụng.

~~~json
GET products/_search
{
  "size": 20,
  "query": {
    "match": {
      "description": "wireless keyboard"
    }
  }
}
~~~

Đặt size phù hợp giúp giảm số document trong fetch phase và giảm kích thước JSON. Kích thước trang cần được chọn theo trải nghiệm người dùng và giới hạn tài nguyên của cluster.

### Chỉ lấy các trường cần thiết từ _source

Mặc định, search response thường chứa toàn bộ nội dung _source của mỗi hit. Với document có nhiều trường lớn như mô tả dài, nội dung HTML, lịch sử thay đổi hoặc dữ liệu nhúng, việc trả toàn bộ _source có thể làm payload tăng đáng kể.

Dùng danh sách includes để chỉ lấy những trường ứng dụng cần:

~~~json
GET products/_search
{
  "size": 20,
  "_source": [
    "name",
    "price",
    "thumbnailUrl"
  ],
  "query": {
    "term": {
      "status": "ACTIVE"
    }
  }
}
~~~

Có thể dùng cấu hình đối tượng để kết hợp includes và excludes:

~~~json
GET articles/_search
{
  "_source": {
    "includes": [
      "title",
      "author.name",
      "publishedAt"
    ],
    "excludes": [
      "body",
      "internalNotes"
    ]
  },
  "query": {
    "match": {
      "title": "distributed systems"
    }
  }
}
~~~

Việc lọc _source làm giảm dữ liệu cần trả về. Nó không có nghĩa Elasticsearch bỏ qua mọi chi phí đọc document: fetch phase vẫn phải lấy thông tin cần thiết để tạo kết quả. Hãy đo trên mapping và workload thực tế, đặc biệt khi _source lớn.

### Dùng fields hoặc docvalue_fields cho dữ liệu có kiểu phù hợp

Khi chỉ cần một số trường scalar đã được mapping phù hợp, có thể cân nhắc **fields** hoặc **docvalue_fields**. Doc values là cấu trúc dữ liệu theo cột được Elasticsearch dùng cho các thao tác như sort và aggregation; nhiều kiểu field như keyword, số và ngày có doc values theo mặc định.

Ví dụ:

~~~json
GET orders/_search
{
  "size": 50,
  "_source": false,
  "docvalue_fields": [
    "orderDate",
    "totalAmount"
  ],
  "query": {
    "term": {
      "customerId": "C-1042"
    }
  }
}
~~~

Chỉ dùng cách này khi các trường được hỗ trợ doc values và định dạng giá trị trả về phù hợp với ứng dụng. Với object phức tạp hoặc trường cần nguyên cấu trúc JSON, _source có thể phù hợp hơn. Không nên chuyển toàn bộ truy vấn sang docvalue_fields chỉ vì tên gọi của nó; hãy so sánh thời gian fetch và kích thước phản hồi trên dữ liệu thật.

### Tránh tính tổng hit chính xác khi không cần

Mặc định, Elasticsearch có thể tính tổng số hit phù hợp. Với truy vấn có lượng kết quả lớn, việc tính tổng chính xác có thể tăng chi phí. Nếu giao diện chỉ cần biết còn kết quả để xem tiếp hay không, hãy cân nhắc:

~~~json
GET products/_search
{
  "size": 20,
  "track_total_hits": false,
  "query": {
    "match": {
      "name": "monitor"
    }
  }
}
~~~

Nếu cần tổng số hit nhưng chấp nhận giới hạn, có thể đặt track_total_hits thành một ngưỡng số nguyên. Khi tắt hoặc giới hạn việc đếm, ứng dụng phải chấp nhận rằng total có thể không phải con số chính xác cho toàn bộ tập kết quả.

### Giảm dữ liệu phụ trong hit và aggregation

Các tính năng như highlight, inner_hits, explain và script_fields có thể làm phản hồi lớn hơn hoặc tăng chi phí tạo kết quả. Chỉ bật chúng ở màn hình thực sự cần.

Với truy vấn chỉ phục vụ aggregation, đặt **size: 0** để không trả danh sách hit:

~~~json
GET sales/_search
{
  "size": 0,
  "query": {
    "range": {
      "createdAt": {
        "gte": "2026-01-01",
        "lt": "2027-01-01"
      }
    }
  },
  "aggs": {
    "sales_by_region": {
      "terms": {
        "field": "region.keyword",
        "size": 10
      }
    }
  }
}
~~~

Giới hạn số bucket theo nhu cầu. Aggregation có nhiều bucket, nhiều tầng hoặc nhiều giá trị có thể tạo phản hồi lớn dù không có hit nào được trả về.

## 3. Lọc cấu trúc phản hồi bằng filter_path

Tham số **filter_path** cho phép chọn những nhánh cần giữ lại trong JSON response. Ví dụ, một client nội bộ chỉ cần took, tổng hit và một vài trường của từng hit:

~~~http
POST /products/_search?filter_path=took,hits.total,hits.hits._id,hits.hits._source.name,hits.hits._source.price
Content-Type: application/json

{
  "size": 20,
  "_source": ["name", "price"],
  "track_total_hits": false,
  "query": {
    "term": {
      "status": "ACTIVE"
    }
  }
}
~~~

filter_path hữu ích khi API trả nhiều metadata mà client không dùng. Tuy nhiên, nó chủ yếu lọc cấu trúc JSON đầu ra; không nên xem nó như cách thay thế cho việc tối ưu query hoặc giới hạn fetch. Nếu Elasticsearch đã phải tìm và dựng một lượng lớn dữ liệu trước khi lọc, chi phí xử lý chính vẫn còn. Hãy kết hợp filter_path với size, _source filtering và cấu trúc aggregation hợp lý.

## 4. Bật nén HTTP cho REST API

JSON thường có nhiều tên trường lặp lại, dấu ngoặc và chuỗi ký tự. GZIP có thể nén loại dữ liệu này khá hiệu quả, giúp giảm số byte phải truyền qua mạng. Đổi lại, Elasticsearch phải tiêu tốn CPU để nén và client phải giải nén.

Trong cấu hình node Elasticsearch, có thể cấu hình nén HTTP như sau:

~~~yaml
http.compression: true
http.compression_level: 3
~~~

**http.compression** bật nén HTTP. **http.compression_level** điều chỉnh mức nén; mức cao hơn thường giảm kích thước dữ liệu thêm nhưng tiêu tốn CPU nhiều hơn. Giá trị mặc định và phạm vi hợp lệ có thể phụ thuộc phiên bản Elasticsearch, vì vậy hãy kiểm tra tài liệu đúng phiên bản đang triển khai trước khi thay đổi. Đây là cấu hình ở tầng HTTP của node; áp dụng thay đổi theo quy trình cấu hình và khởi động node của môi trường.

Client cần thông báo rằng nó chấp nhận nội dung nén thông qua header **Accept-Encoding**. Khi thương lượng thành công, phản hồi có thể chứa **Content-Encoding: gzip**. Client HTTP phổ biến thường tự giải nén nếu đã bật hỗ trợ compression.

Ví dụ dùng curl để yêu cầu nội dung nén và tự giải nén khi đọc response:

~~~bash
curl --compressed -sS -D - \
  -H 'Content-Type: application/json' \
  -X POST 'https://es.example.com:9200/products/_search' \
  -d '{
    "size": 20,
    "_source": ["name", "price"],
    "track_total_hits": false,
    "query": {
      "term": {
        "status": "ACTIVE"
      }
    }
  }' \
  -w '\nTTFB=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}\n'
~~~

Tùy chọn --compressed khiến curl gửi header Accept-Encoding phù hợp và tự giải nén phản hồi; -D - hiển thị header để kiểm tra Content-Encoding. Khi benchmark, chạy cùng một request có và không có --compressed trong điều kiện tương đương. Không dùng riêng size_download làm số byte trên đường truyền khi client tự giải nén; hãy đối chiếu metric ở tầng mạng hoặc proxy để xác nhận byte thực truyền. Đồng thời ghi nhận thời gian và mức sử dụng CPU của node.

Nén HTTP có lợi nhất khi response lớn và có nhiều nội dung văn bản lặp lại. Với response nhỏ, dữ liệu đã nén hoặc workload bị giới hạn CPU, phần CPU dành cho nén có thể lớn hơn lợi ích tiết kiệm băng thông. Vì vậy, hãy đo p95/p99 và CPU dưới tải thay vì chỉ so sánh tỷ lệ nén của một response riêng lẻ.

Nén HTTP áp dụng cho lưu lượng REST qua HTTP. Nó không phải cơ chế nén dữ liệu lưu trữ trong index và cũng không đồng nghĩa với cấu hình nén của giao thức transport giữa các node Elasticsearch.

## 5. Giảm độ trễ truyền dữ liệu ở client và mạng

Ngay cả khi payload đã nhỏ, mỗi request vẫn có thể mất nhiều thời gian vì phải tạo kết nối hoặc đi qua mạng có độ trễ cao.

**Tái sử dụng kết nối HTTP.** Dùng HTTP keep-alive và connection pool của client Elasticsearch để tái sử dụng kết nối. Tạo kết nối TCP và TLS mới cho từng truy vấn làm tăng chi phí handshake và số lượng socket. Cấu hình pool đủ cho mức đồng thời của ứng dụng, đồng thời đặt timeout phù hợp.

**Đặt ứng dụng gần cluster.** Nếu ứng dụng chạy ở một vùng địa lý khác với Elasticsearch, độ trễ mạng có thể chiếm phần đáng kể của thời gian phản hồi. Ưu tiên kết nối qua mạng riêng hoặc tuyến mạng ổn định được kiến trúc triển khai hỗ trợ. Đo riêng thời gian tới load balancer và node để phát hiện proxy hoặc gateway gây chậm.

**Giới hạn số request nhỏ liên tiếp.** Nếu ứng dụng cần nhiều truy vấn độc lập, nhiều round trip có thể cộng dồn độ trễ. Với các trường hợp phù hợp, API multi-search có thể gom nhiều truy vấn vào một request HTTP. Việc gom request giảm số lần đi qua mạng nhưng không làm tổng công việc tìm kiếm biến mất; cần giới hạn số truy vấn trong mỗi batch để tránh tạo request quá lớn hoặc dồn tải đột ngột.

**Phân trang có kiểm soát.** Không tải một lượng lớn hit trong một response chỉ để người dùng cuộn qua nhiều trang. Với phân trang sâu, dùng search_after kết hợp point in time (PIT) khi cần duy trì một góc nhìn ổn định trên tập dữ liệu. Cách này tránh việc tăng from lên rất lớn và giảm nhu cầu truyền một response khổng lồ. Mỗi trang vẫn nên có kích thước vừa phải.

**Kiểm tra proxy và load balancer.** Một tầng trung gian có thể giới hạn kích thước response, thay đổi header, kết thúc TLS hoặc thêm thời gian buffering. So sánh phép đo gọi trực tiếp endpoint được phép truy cập với phép đo qua đường đi thực tế của ứng dụng. Chỉ thay đổi tuyến mạng khi phù hợp với kiến trúc và chính sách bảo mật của hệ thống.

## 6. Đo và chẩn đoán theo từng lớp

Dùng cùng một truy vấn và cùng điều kiện dữ liệu để so sánh trước và sau tối ưu. Không thay đổi đồng thời query, kích thước trang, cấu hình nén và vị trí client, vì khi đó khó xác định yếu tố nào tạo ra cải thiện.

Có thể bắt đầu bằng cách ghi lại took và đo thời gian ở client:

~~~bash
curl -sS -D - \
  -H 'Content-Type: application/json' \
  -X POST 'https://es.example.com:9200/products/_search?filter_path=took,hits.total,hits.hits._id' \
  -d '{"size":20,"track_total_hits":false,"query":{"term":{"status":"ACTIVE"}}}' \
  -w '\nTTFB=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}\n'
~~~

Sau đó lặp lại với --compressed và cùng request. Ghi nhận cả header phản hồi, đặc biệt là Content-Encoding. Công cụ đo ở tầng ứng dụng nên bổ sung thời gian lấy kết nối, TLS handshake, đọc body, giải nén và parse JSON nếu cần phân tích sâu.

Bảng sau giúp khoanh vùng nguyên nhân:

| Dấu hiệu quan sát | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| took cao, payload nhỏ | Query, shard, aggregation hoặc fetch chậm | Profile query khi cần, kiểm tra shard và workload |
| took thấp, tổng thời gian client cao | Mạng, TLS, proxy, tải body hoặc parse JSON | Đo TTFB, thời gian tải, kết nối và client parsing |
| took thấp, payload lớn | size, _source, fields, highlight hoặc aggregation quá rộng | Giảm trường, hit và bucket được trả về |
| Bật gzip giảm byte nhưng p95 tăng | Chi phí nén/giải nén hoặc CPU bị bão hòa | So sánh CPU node và client, thử mức nén thấp hơn |
| Request đầu chậm, các request sau nhanh | DNS, TCP/TLS handshake hoặc cache khởi tạo | Kiểm tra connection pooling và keep-alive |
| Chỉ chậm qua gateway | Buffering, TLS termination hoặc giới hạn ở tầng trung gian | Đo từng chặng trên đường đi của request |

Khi dùng Profile API để phân tích query, hãy nhớ rằng profiling có overhead và kết quả không đại diện chính xác cho latency thông thường. Chỉ bật trong lúc điều tra có mục tiêu, sau đó đo lại bằng request bình thường.

## 7. Quy trình tối ưu thực tế

Có thể áp dụng quy trình sau cho một endpoint search đang chậm:

1. **Thiết lập baseline:** lưu query, kích thước response, took, TTFB, tổng thời gian và p95/p99 dưới tải đại diện.
2. **Xem payload:** xác định hit, trường _source, highlight, inner_hits và aggregation nào chiếm nhiều dữ liệu.
3. **Thu gọn response:** chỉnh size, chọn _source fields, tắt total hit chính xác khi không cần và giới hạn bucket.
4. **Đánh giá phân trang:** thay việc tải nhiều hit bằng các trang nhỏ; dùng search_after và PIT khi phân trang sâu.
5. **Bật và đo nén HTTP:** xác nhận Accept-Encoding và Content-Encoding, so sánh byte truyền, latency và CPU.
6. **Kiểm tra đường truyền:** tái sử dụng kết nối, xem vị trí client, TLS, proxy và load balancer.
7. **Chạy lại benchmark:** giữ nguyên dữ liệu và tải, so sánh p50/p95/p99, took, byte truyền và CPU. Giữ cấu hình mới khi cải thiện có ý nghĩa mà không làm suy giảm các chỉ số khác.

Một thay đổi chỉ được xem là có ích khi nó cải thiện trải nghiệm đầu cuối trong tải thực tế. Ví dụ, gzip có thể giảm đáng kể byte truyền nhưng nếu CPU node đã gần bão hòa thì p99 có thể xấu đi. Tương tự, giảm size giúp response nhỏ hơn nhưng có thể buộc giao diện gọi nhiều trang hơn. Cần đánh giá cả hành vi ứng dụng và tải cluster.

## 8. Những lỗi thường gặp

- **Chỉ nhìn took để kết luận API nhanh:** took không bao gồm toàn bộ thời gian mạng và xử lý ở client.
- **Bật mức nén cao nhất ngay lập tức:** tỷ lệ nén tốt hơn có thể đổi lấy CPU và latency cao hơn.
- **Trả toàn bộ _source cho mọi màn hình:** nhiều endpoint chỉ cần vài trường ngắn.
- **Dùng filter_path thay cho tối ưu truy vấn:** lọc JSON đầu ra không loại bỏ chi phí tìm kiếm và fetch đã phát sinh.
- **Tắt track_total_hits nhưng vẫn hiển thị tổng chính xác:** giao diện và hợp đồng API phải phản ánh đúng độ chính xác của total.
- **Tạo kết nối mới cho mỗi request:** handshake lặp lại làm tăng độ trễ và tải hệ thống.
- **Benchmark bằng một request đơn lẻ:** kết quả không phản ánh cache, tải đồng thời hay p95/p99 trong vận hành.
- **Bật profiling liên tục:** dữ liệu profiling hữu ích để điều tra nhưng bản thân thao tác này có overhead.

## 9. Checklist trước khi đưa vào vận hành

- [ ] Response chỉ chứa số hit, trường và bucket cần thiết.
- [ ] Endpoint aggregation-only sử dụng size: 0.
- [ ] track_total_hits được chọn theo yêu cầu chính xác của giao diện.
- [ ] Phân trang sâu dùng chiến lược phù hợp như search_after và PIT.
- [ ] Client tái sử dụng kết nối HTTP và có timeout rõ ràng.
- [ ] Nén HTTP được kiểm chứng bằng header Content-Encoding.
- [ ] Mức nén được đánh giá cùng CPU, byte truyền và p95/p99.
- [ ] Đã đo riêng took, TTFB và tổng thời gian phía client.
- [ ] Benchmark dùng cùng request, dữ liệu và mức tải đại diện.
- [ ] Log và metric không làm lộ nội dung document hoặc dữ liệu nhạy cảm.

Khi kết hợp response gọn, nén HTTP có kiểm soát và kết nối mạng được tái sử dụng, ứng dụng có thể giảm đáng kể thời gian chờ mà người dùng cảm nhận. Hiệu quả cuối cùng phụ thuộc vào kích thước dữ liệu, đặc điểm query, CPU của node, chất lượng mạng và cách client tiêu thụ phản hồi; vì vậy mọi điều chỉnh cần được xác nhận bằng số liệu ở cả phía Elasticsearch lẫn ứng dụng.

