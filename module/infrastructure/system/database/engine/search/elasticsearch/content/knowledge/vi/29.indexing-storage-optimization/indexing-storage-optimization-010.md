# Thử tải bằng Elasticsearch Rally và lập kế hoạch năng lực

Elasticsearch Rally (thường gọi ngắn là Rally) là công cụ benchmark chuyên dụng cho Elasticsearch. Rally tạo tải theo một kịch bản có thể lặp lại, gửi dữ liệu và truy vấn theo lịch, thu thập các chỉ số hiệu năng rồi lưu kết quả của từng lần chạy để so sánh.

Rally giúp trả lời hai câu hỏi liên quan chặt chẽ với nhau: một cấu hình Elasticsearch xử lý được workload thực tế ở mức nào, và cần bao nhiêu tài nguyên để đáp ứng nhu cầu hiện tại cùng mức tăng trưởng dự kiến. Kết quả benchmark chỉ có giá trị khi dữ liệu, mapping, truy vấn, cấu hình shard, replica, phần cứng và cách tạo tải phản ánh môi trường cần triển khai.

Bài này đặt Rally trong phạm vi tối ưu ghi và dung lượng của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Các ví dụ sử dụng Elasticsearch và Rally; khi áp dụng cho search workload, cần bổ sung các truy vấn đại diện như full-text, aggregation, pagination hoặc vector search nếu ứng dụng thực sự dùng chúng.

## 1. Rally đo điều gì?

Rally mô tả benchmark bằng các khái niệm sau:

| Khái niệm | Ý nghĩa |
|---|---|
| Track | Mô tả dataset, index/data stream, thao tác và kịch bản benchmark |
| Challenge | Một kịch bản cụ thể của track, ví dụ ingest toàn bộ dữ liệu hoặc chạy hỗn hợp ingest và search |
| Operation | Một thao tác Elasticsearch như bulk indexing, search, force merge hoặc lấy stats |
| Task | Một operation được đặt vào lịch chạy với số client, warm-up và giới hạn tốc độ |
| Car | Cấu hình Elasticsearch mà Rally dùng khi tự provision cluster |
| Race | Một lần chạy benchmark với track, challenge, car và môi trường cụ thể |
| Tournament | Phép so sánh các race, thường dùng để đo tác động của thay đổi cấu hình hoặc phiên bản |

Một track có thể chứa nhiều operation và challenge. Chẳng hạn, một track cho hệ thống đơn hàng có thể định nghĩa thao tác bulk ghi đơn hàng, truy vấn tìm đơn theo trạng thái, truy vấn chi tiết theo ID và aggregation doanh thu theo ngày. Challenge có thể chạy riêng từng nhóm hoặc phối hợp chúng để mô phỏng tải production.

Rally có thể đo throughput, latency, service time, error rate, kích thước index, segment, merge, refresh, flush, GC và các thông tin tài nguyên khác tùy pipeline cùng telemetry được bật. Nhờ đó, benchmark có thể chỉ ra một cấu hình ghi nhanh hơn nhưng tiêu tốn CPU hoặc làm độ trễ search tăng lên.

## 2. Chuẩn bị môi trường benchmark

### Cài Rally ở máy tạo tải riêng

Rally được phát triển và kiểm thử chủ yếu trên Linux và macOS. Rally có thể benchmark một Elasticsearch cluster chạy trên Windows, nhưng bản thân Rally cần chạy trên máy Unix tương thích. Với cách dùng Rally chỉ làm load generator để kết nối cluster từ xa, không cần cài JDK trên máy Rally; JDK cần thiết khi Rally tự khởi chạy Elasticsearch cục bộ.

Các điều kiện cài đặt được tài liệu Rally 2.13.0 nêu gồm Python 3.10 đến 3.13 và pip. Git cần thiết với một số pipeline hoặc track repository; nếu chỉ dùng pipeline `benchmark-only` và track riêng qua `--track-path`, có thể không cần Git. Máy tạo tải nên dùng SSD vì Rally đọc corpus từ đĩa và nhiều client có thể đọc các phần dữ liệu khác nhau cùng lúc.

Có thể cài Rally trong virtual environment:

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install esrally

esrally --version
esrally configure
~~~

Lệnh `esrally configure` tạo cấu hình Rally lần đầu và hỏi các thông tin cần thiết cho môi trường. Cấu hình thường nằm trong thư mục người dùng tại `~/.rally`. Hãy giữ lại cấu hình, phiên bản Rally, Python và thông tin môi trường cùng với kết quả benchmark để lần chạy sau có thể tái lập.

Nếu benchmark cluster lớn, một máy tạo tải có thể không đủ CPU, băng thông mạng hoặc tốc độ đọc corpus. Khi đó, phân tán load driver qua `--load-driver-hosts` và Rally daemon trên các máy tạo tải. Trước khi tăng số client, hãy xác nhận chính load generator chưa bị bão hòa.

### Chọn cluster thử nghiệm an toàn

Benchmark có thể tạo index, ghi dữ liệu, xóa index, refresh và force merge theo những operation được track định nghĩa. Vì vậy, hãy dùng cluster thử nghiệm riêng hoặc môi trường staging có dữ liệu đã được chuẩn bị và cho phép ghi/xóa. Không chạy một track chưa kiểm tra trên production.

Tài khoản benchmark cần đúng quyền cho các thao tác của track. Dùng tài khoản riêng, giới hạn phạm vi index và quyền cần thiết. Nếu cluster bật TLS và xác thực, kiểm tra chứng thư, endpoint và thông tin xác thực trước khi chạy. Không đưa mật khẩu thật vào tài liệu, mã nguồn hoặc log chia sẻ; sử dụng cơ chế cấp secret phù hợp với môi trường chạy.

Máy Rally nên đặt đủ gần cluster để đường truyền mạng không trở thành nút thắt ngoài dự kiến. Nếu production đi qua load balancer hoặc proxy, cần quyết định benchmark endpoint trực tiếp hay qua đúng đường đi production. Hai cách này trả lời hai câu hỏi khác nhau: năng lực Elasticsearch thuần và năng lực của toàn bộ tuyến truy cập.

### Ghi lại baseline trước khi chạy

Trước mỗi race, ghi lại các thông tin có thể làm thay đổi kết quả:

- Phiên bản Elasticsearch, plugin, cấu hình node và loại phần cứng.
- Số node theo từng vai trò và data tier.
- Số primary shard, số replica, routing và phân bố shard.
- Mapping, analyzer, ingest pipeline, dynamic mapping và kích thước document.
- `refresh_interval`, translog, merge và các thiết lập index liên quan.
- Heap, RAM, CPU, loại ổ đĩa, IOPS, băng thông lưu trữ và mạng.
- Tải search, ingest, snapshot, ILM, recovery hoặc tác vụ nền đang chạy.
- Dataset, số document, tỷ lệ insert/update/delete và mức độ trùng ID.
- Mục tiêu dịch vụ: throughput, p95/p99, error rate và thời gian dữ liệu xuất hiện sau ghi.

Nếu so sánh hai cấu hình mà thay đồng thời shard, replica, refresh interval, mapping và phần cứng, sẽ khó xác định thay đổi nào tạo ra khác biệt. Hãy thay từng yếu tố trong mỗi vòng thử nghiệm.

## 3. Chọn pipeline phù hợp

Rally có các pipeline chính:

| Pipeline | Cách hoạt động | Trường hợp dùng |
|---|---|---|
| `from-distribution` | Tải bản phân phối Elasticsearch, provision cluster rồi chạy benchmark | Benchmark bản phát hành chính thức trong môi trường do Rally quản lý |
| `from-sources` | Build Elasticsearch từ source revision, provision rồi benchmark | Kiểm tra thay đổi mã nguồn hoặc CI của Elasticsearch |
| `benchmark-only` | Kết nối cluster đã được dựng sẵn và tạo tải lên cluster đó | Benchmark staging hoặc cluster do nhóm vận hành quản lý |

Để benchmark một bản phân phối mà Rally tự quản lý, có thể chạy:

~~~bash
esrally race --distribution-version=8.x.y --track=geonames
~~~

Thay `8.x.y` bằng phiên bản thực tế cần thử. Rally tải distribution, dựng cluster theo pipeline đã chọn và chạy track. Đây là cách thuận tiện để làm quen công cụ hoặc so sánh các phiên bản trong môi trường có thể tái tạo.

Để benchmark cluster đã tồn tại, dùng `benchmark-only`:

~~~bash
esrally race \
  --track=geonames \
  --pipeline=benchmark-only \
  --target-hosts=es01.example.net:9200,es02.example.net:9200
~~~

Với cluster dùng HTTPS và basic authentication, có thể truyền client options:

~~~bash
esrally race \
  --track=geonames \
  --pipeline=benchmark-only \
  --target-hosts=es01.example.net:9243 \
  --client-options="use_ssl:true,verify_certs:true,basic_auth_user:'rally-user',basic_auth_password:'<SECRET>'"
~~~

Đây là cú pháp minh họa; thay host, port, user và secret bằng cấu hình của môi trường. Không tắt xác minh chứng thư trong môi trường thật chỉ để làm cho kết nối benchmark chạy được.

`benchmark-only` không provision cluster nên Rally không thể tự thu thập đầy đủ telemetry cấp host, chẳng hạn CPU usage và disk I/O, theo cách pipeline tự quản lý cluster có thể làm. Hãy kết hợp kết quả Rally với Elasticsearch Monitoring, Node Stats và metric hệ điều hành. Ngoài ra, kết quả sẽ khó tái lập hơn nếu cấu hình cluster mục tiêu không được lưu cùng race.

## 4. Chạy race đầu tiên

Bắt đầu bằng cách xem track có sẵn:

~~~bash
esrally list tracks
~~~

Sau đó xem chi tiết một track và challenge:

~~~bash
esrally info --track=geonames
~~~

Lệnh này cho biết mô tả dataset, số document, dung lượng nén/giải nén và các challenge mà track hỗ trợ. Đọc phần này trước khi chạy vì một challenge có thể xóa hoặc tạo index, thay đổi replica, bulk index, refresh, force merge và chạy truy vấn.

Chạy một race với track tiêu chuẩn:

~~~bash
esrally race \
  --track=geonames \
  --pipeline=benchmark-only \
  --target-hosts=es01.example.net:9200 \
  --user-tags="environment:staging"
~~~

`--user-tags` giúp ghi mục đích của lần chạy vào metadata, ví dụ `environment:staging`, `change:refresh-interval-test` hoặc mã ticket. Hãy thêm tag để nhận diện baseline, contender và cấu hình được thử.

Sau khi chạy, Rally in summary report và lưu các metric theo race ID. Có thể liệt kê các race gần đây:

~~~bash
esrally list races
~~~

Ghi lại race ID cùng thông tin cấu hình. Khi so sánh hai lần chạy, dùng:

~~~bash
esrally compare \
  --baseline=<BASELINE_RACE_ID> \
  --contender=<CONTENDER_RACE_ID>
~~~

Báo cáo compare hiển thị mức chênh lệch của các metric giữa baseline và contender. Đọc cả throughput, latency, merge, refresh, GC, index size và error rate. Một thay đổi tăng throughput nhưng làm p99 vượt SLO hoặc tăng lỗi vẫn có thể là thay đổi không chấp nhận được.

## 5. Tạo track đại diện cho workload thực tế

Track tiêu chuẩn như `geonames` hữu ích để kiểm tra Rally và có một mốc tham khảo chung. Nó không thể thay thế workload riêng của ứng dụng. Dataset thực tế có thể khác về kích thước document, phân bố field, tỷ lệ update, mapping, pipeline, truy vấn và độ chọn lọc.

### Tạo track từ index hoặc data stream hiện có

Nếu đã có một cluster chứa dữ liệu thử nghiệm phù hợp, Rally có thể tạo track cơ bản từ index:

~~~bash
esrally create-track \
  --track=orders \
  --target-hosts=127.0.0.1:9200 \
  --indices="orders,customers" \
  --output-path=./rally-tracks
~~~

Với data stream, dùng tùy chọn `--data-streams` và chỉ định pattern tương ứng. Nếu cluster yêu cầu TLS hoặc xác thực, bổ sung `--client-options`.

Lệnh `create-track` có thể lấy mapping, settings và document corpus để tạo track. Hãy chạy trên dữ liệu thử nghiệm đã được làm sạch; không sao chép thông tin nhạy cảm từ production vào corpus benchmark dùng chung. Sau khi tạo track, kiểm tra lại file mapping, số document, định dạng corpus và thao tác được sinh ra.

Chạy track vừa tạo bằng đường dẫn thư mục:

~~~bash
esrally race \
  --track-path=./rally-tracks/orders \
  --pipeline=benchmark-only \
  --target-hosts=es01.example.net:9200
~~~

### Cấu trúc track

Track được định nghĩa bằng JSON. Một track thường có các phần:

- `indices`: index và file cấu hình mapping/settings.
- `corpora`: nguồn document, số lượng và định dạng dữ liệu.
- `operations`: thao tác bulk, search hoặc operation khác.
- `schedule`: số client, warm-up, iterations/time period và lịch chạy.
- `challenges`: các kịch bản benchmark có tên để lựa chọn.

Ví dụ sau là phần minh họa các operation và schedule; track hoàn chỉnh cần bổ sung corpus cùng index definition phù hợp:

~~~json
{
  "operations": [
    {
      "name": "bulk-orders",
      "operation-type": "bulk",
      "bulk-size": 1000
    },
    {
      "name": "search-paid-orders",
      "operation-type": "search",
      "body": {
        "query": {
          "term": {
            "status": "paid"
          }
        }
      }
    }
  ],
  "schedule": [
    {
      "parallel": {
        "tasks": [
          {
            "name": "index-orders",
            "operation": "bulk-orders",
            "clients": 4,
            "warmup-time-period": 60
          },
          {
            "name": "query-paid-orders",
            "operation": "search-paid-orders",
            "clients": 2,
            "warmup-iterations": 50,
            "iterations": 1000,
            "target-throughput": 50
          }
        ]
      }
    }
  ]
}
~~~

Trong ví dụ, bốn client thực hiện bulk indexing và hai client chạy truy vấn trong cùng một khoảng thời gian. Query task được giới hạn ở 50 request/giây tính trên toàn bộ client của task. Bulk operation có thể chạy tối đa theo khả năng của load generator và cluster vì không đặt target throughput. Trong track thật, hãy điều chỉnh corpus, số client, warm-up và thời gian để phù hợp với tải cần mô phỏng.

Rally hỗ trợ schedule tuần tự và song song. Một challenge có thể chạy indexing trước rồi mới chạy search, hoặc chạy đồng thời để kiểm tra tranh chấp CPU, disk, cache và thread pool. Nếu ứng dụng production vừa ingest vừa search, cần có challenge hỗn hợp; kết quả chỉ chạy indexing đơn lẻ sẽ không cho biết tác động khi hai loại tải cùng tồn tại.

### Mô hình hóa bulk và truy vấn

Đối với bulk indexing, các tham số cần thử gồm:

- `bulk-size`: số document trong một Bulk request.
- `clients`: số client chạy đồng thời.
- `ingest-percentage` hoặc `ingest-doc-count`: phần corpus được đưa vào.
- `pipeline`: ingest pipeline đã tồn tại cần áp dụng.
- `conflicts` và `conflict-probability`: mô phỏng thao tác có xung đột ID khi cần.
- `refresh`: hành vi refresh của Bulk API nếu kịch bản cần kiểm tra rõ tùy chọn này.

Không chọn bulk-size chỉ dựa vào số document. Document lớn, nhiều field, nested object hoặc pipeline nặng có thể khiến payload vượt mức phù hợp dù số lượng document trong batch không cao. Hãy thử nhiều batch size và theo dõi throughput, latency, heap, network cùng 429.

Với search, mô tả truy vấn có độ chọn lọc, số hit, kích thước response và concurrency giống ứng dụng. Nếu dùng aggregation, hãy dùng cardinality và bucket count đại diện. Nếu dùng vector search, truy vấn benchmark cần dùng đúng số chiều vector, filter, k, num_candidates và phân bố dữ liệu gần với production.

### Kiểm soát cách phát tải

Nếu không khai báo `target-throughput`, Rally thường chạy operation nhanh nhất có thể để đo throughput tối đa. Khi khai báo, đây là tốc độ mục tiêu tính trên tổng client của task. Ví dụ `target-throughput: 100` với bốn client có nghĩa là toàn task nhắm đến 100 request/giây, trung bình 25 request/giây mỗi client.

Rally có lịch deterministic và Poisson. Deterministic giúp lặp lại lịch phát tải một cách ổn định. Poisson mô phỏng các thời điểm request đến độc lập hơn, phù hợp với một số workload có arrival pattern ngẫu nhiên. Chọn lịch theo cách request thực sự đến hệ thống.

Dùng warm-up để loại bỏ thời gian khởi động khỏi số đo chính. Với thao tác batch, time period thường hữu ích; với truy vấn lặp lại, số iterations thường dễ kiểm soát hơn. Đọc kỹ cách challenge kết thúc khi dùng task song song để tránh dừng sớm một phần workload.

## 6. Đọc summary report và metrics

Rally cung cấp nhiều số liệu. Cần hiểu đúng đơn vị và cách tính trước khi dùng chúng để ra quyết định.

| Metric | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Throughput | Số operation hoặc document hoàn tất trong một đơn vị thời gian, tùy operation | Đo năng lực ingest hoặc query |
| Latency | Thời gian từ lúc submit request đến khi nhận đủ response, có tính thời gian chờ trước khi Elasticsearch phục vụ request | Đánh giá độ trễ mà client quan sát |
| Service time | Thời gian từ khi gửi request đến khi nhận response, không tính phần thời gian chờ nói trên | Tách thời gian phục vụ khỏi wait time |
| Processing time | Thời gian xử lý request cộng overhead phía Rally client | Nhận biết load generator/client có tạo overhead |
| Error rate | Tỷ lệ response lỗi trong tổng response | Phát hiện benchmark không đạt yêu cầu |
| Store size | Dung lượng index theo Index Stats, không gồm translog | Ước lượng dung lượng index; xác nhận scope primary/total trước khi sizing |
| Translog size | Dung lượng translog | Theo dõi chi phí ghi và trạng thái flush |
| Merge time/throttle | Thời gian merge và thời gian merge bị throttle tích lũy | Phát hiện áp lực segment merge |
| Refresh/flush time | Thời gian tích lũy cho refresh và flush | Đánh giá chi phí cập nhật khả năng tìm thấy document và ghi bền vững |
| GC time/count | Thời gian và số lần garbage collection | Phát hiện áp lực heap hoặc allocation |
| Segment count/memory | Số segment và bộ nhớ liên quan đến segment | Theo dõi overhead và trạng thái sau ingest |

### Phân biệt latency, service time và processing time

Trong Rally, `latency` bao gồm thời gian request chờ đến khi có thể được Elasticsearch phục vụ. `service_time` không bao gồm phần wait time đó. `processing_time` còn bao gồm overhead xử lý ở phía load generator của Rally.

Nếu latency tăng trong khi service time tương đối ổn định, hàng đợi hoặc thời điểm cấp phát request có thể đang góp phần vào độ trễ. Nếu processing time cao hơn rõ rệt service time, hãy kiểm tra load generator, CPU, đọc corpus, network và số client. Đừng gộp ba metric này thành một khái niệm latency duy nhất.

### Hiểu các metric tích lũy

Các metric như indexing time, merge time, refresh time và flush time là thời gian tích lũy từ nhiều shard/thread. Nếu nhiều thread chạy song song trong 10 phút, tổng thời gian xử lý tích lũy có thể lớn hơn 10 phút. Không dùng các giá trị này như wall-clock duration của toàn benchmark.

Rally báo cáo throughput theo task; với bulk operation, throughput thường là document/giây. Với search operation, throughput thường là operation/giây. Khi so sánh, kiểm tra unit và operation name để không so document/s với request/s.

### Xem xét overhead khi thu thập chi tiết

Một số operation cho phép `detailed-results`. Tùy operation, chế độ này có thể phân tích response chi tiết hơn và làm tăng overhead phía client. Bật khi cần điều tra lỗi từng bulk item hoặc lấy metadata bổ sung; khi so sánh hiệu năng chính thức, giữ chế độ giống nhau giữa các lần chạy và cân nhắc overhead đó.

Nếu dùng `benchmark-only`, lấy thêm số liệu từ cluster và hệ điều hành trong cùng cửa sổ thời gian:

~~~http
GET /_cluster/health
GET /_nodes/stats/os,process,jvm,fs,thread_pool,indices
GET /_cat/allocation?v
GET /_cat/shards?v
GET /_cat/recovery?v
~~~

Đối chiếu CPU, heap, GC, filesystem cache, disk latency, disk throughput, network, queue, rejected, indexing pressure, merge và phân bố shard. Một con số throughput cao không đủ chứng minh cluster còn headroom.

## 7. Quy trình benchmark có thể lặp lại

Một quy trình thực tế có thể chia thành các giai đoạn sau:

1. **Smoke test:** chạy track nhỏ hoặc challenge ngắn để xác nhận Rally kết nối được, corpus đọc được, quyền đủ và thao tác đúng index.
2. **Baseline:** chạy workload đại diện với cấu hình cluster hiện tại. Ghi race ID, thông tin cluster và mục tiêu SLO.
3. **Warm-up:** cho JVM, cache, filesystem cache và connection pool ổn định. Không gộp mẫu warm-up vào kết quả chính.
4. **Load ramp:** tăng dần clients hoặc target throughput để tìm vùng tải mà latency bắt đầu tăng nhanh.
5. **Steady state:** giữ tải ở mức cần đánh giá đủ lâu để quan sát indexing, refresh, merge, GC và query cùng lúc.
6. **Soak test:** chạy kéo dài để phát hiện tăng trưởng queue, disk, segment, translog, heap hoặc lỗi theo thời gian.
7. **Cooldown:** ngừng gửi tải và theo dõi queue, merge, refresh, recovery cùng dung lượng sau khi dữ liệu ổn định.
8. **Compare:** chạy lại cùng track và cấu hình sau mỗi thay đổi; so sánh baseline với contender.
9. **Failure scenario:** nếu yêu cầu sẵn sàng cao, kiểm tra năng lực khi mất một node hoặc một failure domain theo kế hoạch thử nghiệm đã chuẩn bị.

Mỗi phép đo nên lặp lại nhiều lần. So sánh median và độ phân tán thay vì chỉ chọn race tốt nhất. Giữ nguyên corpus, mapping, track, challenge, phiên bản Rally, phiên bản Elasticsearch, số client và cấu hình phần cứng khi so sánh một thay đổi đơn lẻ.

Không benchmark quá ngắn rồi kết luận năng lực dài hạn. Merge, refresh, GC, cache warm-up và tải nền có thể khiến kết quả thay đổi theo thời gian. Một lần chạy chỉ số ingest tốt nhưng disk tăng nhanh hoặc merge backlog kéo dài chưa chắc đáp ứng được workload liên tục.

## 8. Lập kế hoạch năng lực từ kết quả Rally

Capacity planning cần kết hợp nhu cầu nghiệp vụ, kết quả benchmark và giới hạn vận hành. Không có một công thức duy nhất chuyển số document thành số node; Rally cung cấp dữ liệu thực nghiệm để hiệu chỉnh mô hình.

### Bước 1: Ước lượng tải nghiệp vụ

Thu thập các số liệu theo ngày và theo giờ:

- Document mới mỗi ngày và số byte source trung bình.
- Tỷ lệ update, delete, retry và ingest pipeline.
- Peak factor giữa giờ cao điểm và trung bình ngày.
- QPS search theo loại truy vấn, concurrency và kích thước response.
- Tỷ lệ ingest và search diễn ra đồng thời.
- Retention, rollover, ILM và thời gian giữ dữ liệu ở từng tier.
- Tăng trưởng dữ liệu theo tháng/quý và các đợt tăng tải dự kiến.

Tính tốc độ ingest trung bình:

~~~text
Q_average = documents_per_day / 86,400
Q_peak = Q_average × peak_factor
~~~

Ví dụ, hệ thống nhận 50 triệu document mỗi ngày:

~~~text
Q_average = 50,000,000 / 86,400
          ≈ 579 documents/second
~~~

Nếu giờ cao điểm gấp năm lần trung bình:

~~~text
Q_peak = 579 × 5
       ≈ 2,895 documents/second
~~~

Đây là tải document logic. Nếu có update hoặc retry, cần tính thêm số thao tác ghi thực tế mà cluster phải xử lý. Tải search phải được mô hình hóa riêng theo QPS và phân bố truy vấn, sau đó kiểm tra ở challenge hỗn hợp.

### Bước 2: Xác định năng lực ghi đáp ứng SLO

Dùng Rally để tăng tải từng bước. Với mỗi mức, ghi throughput, p95/p99, error rate, 429, CPU, disk, heap/GC, merge và queue.

Định nghĩa `Q_slo` là throughput cao nhất của cấu hình cluster đã thử mà vẫn đáp ứng các điều kiện dịch vụ, ví dụ:

- p95/p99 không vượt ngưỡng đã thống nhất.
- Error rate và rejection nằm trong ngưỡng cho phép.
- Queue không tăng liên tục qua các cửa sổ steady state.
- CPU, heap, disk và network còn headroom.
- Search latency vẫn đáp ứng SLO khi ingest chạy đồng thời.

Không lấy throughput cực đại tại thời điểm hệ thống bắt đầu bão hòa làm năng lực vận hành bình thường. Chọn mức sử dụng mục tiêu `U` để dành headroom cho burst, merge, recovery và biến động tải:

~~~text
Q_planned = Q_slo × U
~~~

`U` là chính sách thiết kế của hệ thống, không phải một hằng số Elasticsearch. Ví dụ có thể chọn 0.7 để lập kế hoạch sơ bộ:

~~~text
Q_slo = 4,000 docs/s
U = 0.70

Q_planned = 4,000 × 0.70
          = 2,800 docs/s
~~~

Nếu peak demand là 2.895 docs/s thì cấu hình này chưa đủ headroom theo giả định trên. Cần tối ưu workload hoặc benchmark một cấu hình khác. Không suy luận rằng thêm một node chắc chắn tăng throughput theo tỷ lệ tuyến tính; hãy đo lại trên topology mới.

### Bước 3: Ước lượng dung lượng primary và replica

Dung lượng đầu vào không bằng dung lượng index trên đĩa. Mapping, analyzer, inverted index, doc values, stored fields, nén, translog và segment merge ảnh hưởng đến tỷ lệ này. Hãy lấy tỷ lệ từ dữ liệu đại diện sau khi index ổn định.

Định nghĩa:

~~~text
alpha = primary_store_size / source_payload_size

primary_storage =
    source_bytes_per_day × retention_days × alpha

all_shard_copies =
    primary_storage × (1 + replica_count)
~~~

Dùng `primaries.store.size_in_bytes` để ước lượng dung lượng primary; dùng số liệu tổng có replica khi tính toàn bộ bản sao trên cluster. Không nhân replica hai lần nếu số đo đầu vào đã bao gồm primary và replica.

Ví dụ một hệ thống nhận 200 GB source mỗi ngày, retention 30 ngày. Benchmark cho thấy primary store sau khi dữ liệu ổn định bằng 45% dung lượng source, và index có một replica:

~~~text
alpha = 0.45

primary_storage = 200 GB/day × 30 days × 0.45
                = 2,700 GB

all_shard_copies = 2,700 GB × (1 + 1)
                 = 5,400 GB
~~~

Nếu chính sách nội bộ đặt mục tiêu sử dụng tối đa 70% dung lượng filesystem, dung lượng đĩa thô tối thiểu theo phép tính đơn giản là:

~~~text
disk_capacity = 5,400 GB / 0.70
              ≈ 7,715 GB
              ≈ 7.7 TB
~~~

70% ở đây là ví dụ về headroom vận hành, không phải watermark mặc định của Elasticsearch. Kết quả 7.7 TB mới là ước lượng nền. Cần cộng thêm dung lượng cho translog, segment merge, snapshot/restore staging nếu lưu cùng filesystem, tăng trưởng, node mất kết nối, phân bố shard không đều và giới hạn watermark. Snapshot repository thường được thiết kế và tính dung lượng riêng.

Không chia tổng dung lượng cho số node rồi mặc định mọi node sẽ có cùng mức sử dụng. Kiểm tra shard allocation theo data tier, replica placement, node capacity và kịch bản mất một node. Node có dung lượng trống thấp nhất thường là node cần quan tâm khi cluster tiến gần watermark.

### Bước 4: Ước lượng số primary shard

Số shard ảnh hưởng đến song song hóa indexing/search, overhead heap, metadata, segment và thời gian recovery. Elasticsearch có thể hoạt động kém khi có quá nhiều shard nhỏ; shard quá lớn cũng làm recovery và một số thao tác chậm hơn.

Một hướng dẫn tổng quát của Elastic là nhắm shard khoảng 10–50 GB và giữ số document mỗi shard dưới 200 triệu. Đây là điểm khởi đầu để thiết kế, không phải giới hạn cứng hoặc công thức thay thế benchmark. Dataset, workload, phần cứng và thời gian recovery mục tiêu có thể dẫn đến lựa chọn khác.

Ước lượng sơ bộ:

~~~text
primary_shard_count ≈
    ceil(primary_storage / target_primary_shard_size)
~~~

Với 2.7 TB primary storage và mục tiêu khoảng 30 GB mỗi primary shard:

~~~text
2,700 GB / 30 GB ≈ 90 primary shards
~~~

Nếu dùng index theo ngày trong ví dụ 30 ngày, 90 primary shard tương đương khoảng 3 primary shard cho mỗi daily index. Kiểm tra lại dung lượng và document count từng shard sau benchmark; kích thước phân bố thực tế có thể không đồng đều.

Replica là bản sao của primary shard. Tăng replica làm tăng dung lượng và chi phí ghi vì mỗi thao tác cần được chuyển tới các bản sao, đồng thời có thể cải thiện khả năng chịu lỗi và năng lực phục vụ search. Replica không thay thế việc chọn số primary phù hợp. Hãy thử số replica theo yêu cầu availability và tải search, rồi đo lại throughput ingest.

### Bước 5: Ước lượng số node và failure headroom

Số node phải đáp ứng đồng thời compute, disk, network, shard placement và khả năng chịu lỗi. Có thể mô hình hóa như sau:

~~~text
N_design = max(
    N_compute,
    N_storage,
    N_failure_domains,
    N_operational_minimum
)
~~~

Trong đó:

- `N_compute`: số node cần để đáp ứng throughput và query concurrency theo benchmark topology.
- `N_storage`: số node cần để phân phối shard copies trong giới hạn dung lượng sử dụng mục tiêu.
- `N_failure_domains`: số node/failure domain cần để đặt primary và replica theo yêu cầu chịu lỗi.
- `N_operational_minimum`: số node tối thiểu theo kiến trúc và vai trò cluster đã chọn.

Để xác định `N_compute`, benchmark lần lượt các topology ứng viên và chọn số node nhỏ nhất thỏa `Q_slo(n) × U >= Q_peak`. `Q_slo(n)` phải là kết quả đo trên topology có `n` node với cùng workload và SLO; không tính bằng cách nhân throughput của một node với số node. Với `N_storage`, kiểm tra shard copies thực tế được phân bổ trên từng node và bảo đảm node nóng nhất vẫn nằm trong mục tiêu disk usage sau khi tính kịch bản node failure.

Đánh giá kịch bản mất một node hoặc một failure domain. Với yêu cầu chịu lỗi, năng lực còn lại sau sự cố phải đủ để phục vụ peak load trong thời gian vận hành dự kiến. Cách đáng tin cậy là chạy benchmark trên topology bình thường và topology đã mất node trong môi trường thử nghiệm. Không dùng phép chia throughput cho số node để suy ra chính xác năng lực N-1.

### Bước 6: Kiểm tra các giới hạn ngoài CPU

Một cluster có CPU còn trống vẫn có thể bị giới hạn bởi:

- **Disk throughput/latency:** indexing, translog, merge và recovery đều tạo I/O.
- **Filesystem cache:** search phụ thuộc nhiều vào cache của hệ điều hành; cấp heap quá lớn có thể làm giảm RAM dành cho cache.
- **Network:** bulk payload, replication, search response, snapshot và recovery cùng dùng băng thông.
- **Heap và GC:** mapping lớn, nhiều shard, field và aggregation có thể tăng áp lực bộ nhớ.
- **Shard distribution:** một node hoặc shard nóng có thể bão hòa trước các node khác.
- **Ingest pipeline:** processor nặng hoặc gọi dịch vụ ngoài làm giảm tốc độ xử lý.
- **Concurrent search:** search có thể tranh CPU, disk và cache với ingest.

Dùng Rally để mô phỏng tải hỗn hợp và hệ thống monitoring để quan sát các giới hạn này cùng lúc. Khi thay đổi shard count, replica, pipeline hoặc refresh policy, chạy lại cùng track để đo tác động.

## 9. Ví dụ kết hợp throughput và dung lượng

Giả sử hệ thống có các yêu cầu sau:

| Đầu vào | Giá trị |
|---|---:|
| Document/ngày | 50 triệu |
| Peak factor | 5 |
| Source payload/ngày | 200 GB |
| Retention | 30 ngày |
| Primary store/source ratio đo được | 0.45 |
| Replica | 1 |
| Mục tiêu sử dụng disk trong ví dụ | 70% |
| SLO search | p95 dưới ngưỡng do ứng dụng quy định |

Từ số document, peak ingest demand xấp xỉ 2.895 docs/s. Rally benchmark một topology ba data node và đo được 4.000 docs/s trong khi p95/p99, error rate và resource headroom vẫn nằm trong ngưỡng đã chọn.

Nếu dùng mục tiêu utilization 70%, throughput được phép lập kế hoạch là 2.800 docs/s. Cấu hình ba node chưa đạt peak demand 2.895 docs/s theo giả định này. Nhóm vận hành có thể tối ưu mapping, pipeline, batch, shard hoặc thử topology khác. Sau khi thay đổi, phải chạy lại cả ingest-only và mixed workload để xác nhận.

Từ source payload và tỷ lệ primary store, primary storage ước lượng là 2.7 TB. Một replica làm tổng shard copies khoảng 5.4 TB. Với mục tiêu sử dụng disk 70%, phép chia đơn giản cho ra khoảng 7.7 TB disk capacity trước khi bổ sung headroom cho translog, merge, node failure và phân bố shard.

Hai kết quả này phải được kiểm tra trên từng node và từng data tier. Nếu một node chứa nhiều shard hơn hoặc shard lớn hơn dự kiến, cluster có thể chạm watermark dù tổng dung lượng toàn cluster vẫn còn trống. Nếu một node hỏng, các shard còn lại có thể được di chuyển và tạo tải disk/network bổ sung.

## 10. Từ benchmark đến kế hoạch vận hành

Kết quả Rally nên chuyển thành các quyết định có thể kiểm tra:

| Kết quả benchmark | Quyết định năng lực |
|---|---|
| Throughput ổn định dưới peak demand | Tối ưu hoặc tăng năng lực compute; benchmark lại |
| p95/p99 tăng nhanh khi tăng clients | Xác định điểm bão hòa; dành headroom dưới điểm đó |
| Disk tăng nhanh hơn dự báo | Cập nhật expansion ratio, retention và dung lượng tier |
| Merge throttle hoặc disk latency tăng | Kiểm tra storage, segment merge, refresh và indexing pressure |
| Search chậm khi ingest đồng thời | Giảm cạnh tranh tài nguyên hoặc tăng năng lực theo workload hỗn hợp |
| Node nóng hoặc shard mất cân bằng | Kiểm tra routing, primary shard count và allocation |
| Topology N-1 không đạt peak | Tăng headroom hoặc điều chỉnh yêu cầu availability/capacity |
| Corpus nhỏ cho kết quả tốt nhưng corpus đầy đủ suy giảm | Kiểm tra cache, segment, cardinality và thời gian chạy dài |

Lập lịch benchmark định kỳ khi thay đổi phiên bản Elasticsearch, mapping, analyzer, ingest pipeline, số shard, replica, loại storage hoặc workload ứng dụng. Lưu race ID, track revision, corpus checksum, cấu hình cluster, dashboard snapshot và ghi chú thay đổi. Những thông tin này tạo thành lịch sử hiệu năng để phát hiện regression và điều chỉnh capacity plan.

## 11. Sai lầm thường gặp

- Dùng track tiêu chuẩn làm bằng chứng duy nhất cho năng lực production.
- Chạy Rally trên cùng máy với Elasticsearch rồi cho rằng CPU và disk đo được đại diện cho cluster.
- Dùng corpus quá nhỏ, lặp ID không giống production hoặc thiếu ingest pipeline.
- Chỉ benchmark ingest mà không chạy search đồng thời dù production có cả hai.
- So sánh hai race với phiên bản, mapping, shard, replica, dataset hoặc refresh policy khác nhau mà không ghi nhận.
- Đọc throughput mà bỏ qua p95/p99, error rate, merge throttle và disk.
- Nhầm latency với service time hoặc nhầm metric tích lũy với wall-clock time.
- Bật detailed results ở một race nhưng tắt ở race khác rồi so sánh trực tiếp.
- Ngoại suy tuyến tính số node mà không benchmark topology mới.
- Dùng tổng dung lượng cluster để bỏ qua node nóng, tier allocation và kịch bản node failure.
- Không tính translog, merge headroom, retention, replica và snapshot storage.
- Chạy một race duy nhất rồi dùng kết quả làm sizing cuối cùng.

## 12. Checklist thực hành

- [ ] Cài Rally trên máy Linux/macOS riêng và xác nhận load generator đủ CPU, SSD, RAM và network.
- [ ] Xác định pipeline phù hợp: cluster do Rally quản lý hay cluster đã dựng sẵn.
- [ ] Chuẩn bị cluster thử nghiệm và tài khoản benchmark có quyền phù hợp.
- [ ] Chọn track/challenge và kiểm tra operation có thể tạo, ghi hoặc xóa index.
- [ ] Dùng dataset, mapping, pipeline và truy vấn đại diện; loại bỏ dữ liệu nhạy cảm.
- [ ] Chạy smoke test trước khi tăng tải.
- [ ] Ghi race ID, user tags, phiên bản, track revision và cấu hình cluster.
- [ ] Chạy warm-up, load ramp, steady state, soak và cooldown theo mục tiêu thử nghiệm.
- [ ] Thu thập throughput, latency, service time, error rate, disk, heap/GC, merge và shard distribution.
- [ ] Chạy mixed workload nếu production vừa ingest vừa search.
- [ ] Lặp lại benchmark và dùng compare để kiểm tra thay đổi.
- [ ] Tính primary storage, replica copies, disk headroom, shard count và failure capacity từ dữ liệu đo.
- [ ] Xác nhận topology N-1 trong môi trường thử nghiệm trước khi chốt năng lực vận hành.

## Tài liệu tham khảo

- [Rally Quickstart](https://esrally.readthedocs.io/en/stable/quickstart.html)
- [Rally Installation](https://esrally.readthedocs.io/en/stable/install.html)
- [Rally Pipelines](https://esrally.readthedocs.io/en/stable/pipelines.html)
- [Rally Command Line Reference](https://esrally.readthedocs.io/en/stable/command_line_reference.html)
- [Rally Track Reference](https://github.com/elastic/rally/blob/master/docs/track.rst)
- [Define Custom Workloads: Tracks](https://esrally.readthedocs.io/en/stable/adding_tracks.html)
- [Rally Metrics](https://esrally.readthedocs.io/en/stable/metrics.html)
- [Rally Summary Report](https://esrally.readthedocs.io/en/stable/summary_report.html)
- [Compare Results: Tournaments](https://esrally.readthedocs.io/en/stable/tournament.html)
- [Elastic: Size your Elasticsearch shards](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/size-shards)

