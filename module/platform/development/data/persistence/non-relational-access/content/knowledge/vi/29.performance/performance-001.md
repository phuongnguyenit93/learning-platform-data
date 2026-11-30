# Đo độ trễ, thông lượng, tỷ lệ lỗi và dung lượng theo mẫu tải thực tế

Trong ứng dụng Java truy cập NoSQL, một truy vấn nhanh khi chạy thủ công chưa chứng minh rằng hệ thống chịu được tải của người dùng thật. Khi số yêu cầu đồng thời tăng, hàng đợi connection pool có thể dài ra, cache bị cạnh tranh, phân vùng dữ liệu trở nên nóng, hoặc việc ghi và đồng bộ dữ liệu khiến độ trễ tăng đột ngột. Để đánh giá hiệu năng có căn cứ, cần đo **độ trễ (latency), thông lượng (throughput), tỷ lệ lỗi (error rate) và khả năng đáp ứng tải (capacity)** trên một mẫu công việc đại diện cho sản xuất.

Bài này áp dụng cho module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, với các trường hợp truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph) từ ứng dụng Java. Mục tiêu là thiết kế phép đo tái lập được, đọc đúng ý nghĩa số liệu và tìm ra giới hạn tải trước khi người dùng chịu ảnh hưởng.

## 1. Xác định ranh giới của phép đo

Hãy mô tả rõ một yêu cầu nghiệp vụ thực hiện những thao tác nào trước khi chọn công cụ benchmark. Ví dụ, thao tác “xem chi tiết sản phẩm” có thể tra Redis trước, đọc MongoDB khi cache miss rồi trả JSON qua HTTP. Một request HTTP không nhất thiết tương ứng với một operation tại cơ sở dữ liệu.

~~~text
Load generator
    │ request /products/{id}
    ▼
Java API ── chờ thread/queue ──► connection pool
    │                                │
    ├─ Redis GET (cache hit)          ├─ chờ lấy kết nối
    └─ cache miss ──► MongoDB find   └─ gửi lệnh qua mạng
                                     │
                                     ▼
                           Database server
                        (CPU, I/O, index, lock,
                         cache, replication...)
~~~

Nên phân biệt ba tầng quan sát:

| Tầng | Thời gian / số lần được đo | Câu hỏi trả lời |
| --- | --- | --- |
| **Nghiệp vụ / API** | Từ lúc client gửi yêu cầu đến lúc nhận kết quả, bao gồm xử lý, retry và chờ đợi | Người dùng đang trải nghiệm gì? |
| **Client / driver NoSQL** | Một lần gọi driver, có thể gồm chờ connection pool, tuần tự hóa và network | Ứng dụng có bị nghẽn khi truy cập dữ liệu không? |
| **Máy chủ cơ sở dữ liệu** | Thời gian thực thi lệnh, tài nguyên, hàng đợi và công việc nền phía server | Bản thân engine đang tốn thời gian ở đâu? |

Không cộng trực tiếp các percentile của từng tầng để suy ra percentile tổng. Phải đo độc lập trên cùng giai đoạn tải và dùng tracing để liên kết khi cần. Phân biệt **logical operation** (ý định nghiệp vụ) với **attempt** (mỗi lần gọi lại driver): một operation được retry ba lần chỉ tạo một kết quả nghiệp vụ nhưng có thể tạo ba thao tác đến database.

## 2. Bốn chỉ số cốt lõi và cách tính

| Chỉ số | Cách đo | Ý nghĩa và lưu ý |
| --- | --- | --- |
| **Độ trễ** | Thời gian từ thời điểm bắt đầu đến lúc hoàn tất/timeout; báo p50, p95, p99 theo loại operation | p95 = 95% mẫu có độ trễ không vượt quá giá trị này. Trung bình thấp vẫn có thể che giấu phần đuôi rất chậm. |
| **Thông lượng** | Số operation hoàn tất mỗi giây, tách thành công/thất bại; đơn vị ops/s hoặc requests/s | Phải phân biệt tải **được gửi vào** với kết quả **xử lý xong**. Tốc độ gửi cao không đảm bảo throughput cao. |
| **Tỷ lệ lỗi** | Số operation thất bại chia cho tổng số operation có kết quả trong cùng cửa sổ đo | Nhóm riêng timeout, pool exhaustion, throttling, network, lỗi server và lỗi nghiệp vụ dự kiến. |
| **Dung lượng phục vụ tải (capacity)** | Mức tải cao nhất có thể duy trì khi toàn bộ SLO và điều kiện tài nguyên còn đạt | Giới hạn phụ thuộc dữ liệu, cấu hình, mix đọc/ghi, consistency, tài nguyên và độ dài phép thử. |

Các công thức thực hành:

~~~text
throughput_hoàn_tất = số_operation_hoàn_tất / thời_gian_đo (giây)
throughput_thành_công = số_operation_thành_công / thời_gian_đo (giây)
error_rate (%)      = 100 × số_operation_thất_bại / số_operation_hoàn_tất
headroom (%)        = 100 × (capacity_đã_kiểm_chứng - tải_dự_báo) /
                            capacity_đã_kiểm_chứng
~~~

**Mẫu số phải nhất quán:** tính timeout là một kết quả thất bại; sau khi ngừng phát tải, cho phép các request còn chạy hoàn thành hoặc đánh dấu chúng bị hủy. Ngoài tỷ lệ lỗi, ghi riêng số yêu cầu chưa nhận kết quả ở cuối phép thử. Các lần retry không được làm sai mẫu số của tỷ lệ lỗi nghiệp vụ.

Đối với độ trễ, phân nhóm ít nhất theo **engine, loại operation, kết quả thành công/thất bại**; nếu cần, tách cache hit và miss, kích cỡ trang kết quả hoặc mức nhất quán. Tính p95/p99 từ histogram hoặc mẫu latency gốc. **Không lấy trung bình các giá trị p95** từ các máy hoặc các khoảng thời gian để tạo p95 chung; phải gộp histogram cùng cấu hình bucket, rồi mới tính lại.

Trong trạng thái ổn định, định luật Little đưa ra kiểm tra chéo: **số công việc đang xử lý trung bình ≈ throughput × latency trung bình** (với đơn vị nhất quán). Ví dụ throughput 1.000 ops/s và thời gian tồn tại trong hệ thống trung bình 0,05 s tương ứng khoảng 50 operation đang chờ hoặc thực thi. Khi hàng đợi tăng liên tục mà throughput không tăng, hệ thống đang bị quá tải.

### “Dung lượng” còn là bộ nhớ và lưu trữ

Ngoài capacity theo ops/s, cần đo **working set**, kích thước dữ liệu và index, dung lượng đĩa, tốc độ tăng dữ liệu, cache hit ratio, số kết nối, heap Java, CPU, RAM, băng thông mạng và IOPS. Chẳng hạn, một tải đọc đạt SLO khi dữ liệu vừa RAM có thể giảm mạnh khi working set vượt cache. Với Cassandra, phải dự trù thêm không gian cho compaction; với Redis, bộ nhớ, eviction và chính sách persistence có thể quyết định giới hạn thực tế. Không định nghĩa capacity chỉ bằng mức CPU 100%.

## 3. Dựng mẫu tải giống hành vi sản xuất

Trước khi thử tải, lấy số liệu quan sát được từ log/tracing/metric của ứng dụng hiện tại (hoặc đưa ra giả định có ghi rõ khi chưa có production data). Một mẫu tải cần trả lời:

1. **Ai và khi nào?** Số session hoạt động, nhịp cao điểm, burst, chu kỳ ngày/tuần, thời gian nghỉ giữa các thao tác.
2. **Làm gì?** Tỷ trọng đọc/ghi/xóa, query theo key, tìm kiếm theo index, phân trang, batch, transaction và traversal.
3. **Dữ liệu như thế nào?** Số bản ghi, kích cỡ document/value/row, số label/edge, độ chọn lọc, working set, TTL, phân bố key nóng/lạnh.
4. **Yêu cầu tính đúng ra sao?** Read/write concern, mức consistency, idempotency, durability và khả năng retry.
5. **Hệ thống thực thi ở đâu?** Số node, replica, topology mạng, pool connection, timeout, JVM/GC, cache và các tác vụ nền.

Ví dụ chiều workload cần kiểm tra riêng cho từng loại kho NoSQL:

| Engine | Các thao tác đại diện | Tác nhân làm kết quả lệch mạnh |
| --- | --- | --- |
| **MongoDB** | find theo khóa hoặc index, aggregate, insert, update; đo cache hit/miss | Chỉ mục và độ chọn lọc, kích cỡ document, read/write concern, trạng thái replica |
| **Redis** | GET, SET/EX, MGET, pipeline, Lua/script nếu đang dùng | Hit ratio, hot key, TTL/eviction, độ dài value, số lệnh mỗi pipeline, persistence |
| **Cassandra** | SELECT theo partition key, INSERT/UPDATE, truy vấn nhiều partition nếu ứng dụng thực sự dùng | Phân bố partition, kích cỡ partition, consistency level, tombstone, compaction và repair |
| **Neo4j** | Tra node bằng index, match cạnh, traversal 1–n hop, ghi cạnh | Độ phân nhánh, mật độ graph, kế hoạch truy vấn, page cache và transaction |

**Không dùng mặc định toàn bộ key ngẫu nhiên đồng đều.** Tải thật thường lệch: một nhóm nhỏ key được truy cập thường xuyên; có khoảng thời gian bùng nổ đọc cùng một đối tượng; nhiều thao tác ghi tập trung vào vài partition. Hãy dựng phân bố key từ mẫu request đã ẩn danh, hoặc mô tả giả định “hot set / cold set” để lần chạy sau có thể tái hiện.

Đồng thời phân biệt **dữ liệu thử nghiệm** và **dữ liệu thực tế**: dữ liệu thử nên có schema, kích cỡ, độ phân bố và cardinality gần với môi trường đích, nhưng dùng dữ liệu tổng hợp/ẩn danh. Seed đủ dữ liệu trước khi đo; bảo đảm mỗi lượt chạy bắt đầu cùng trạng thái hoặc chỉ rõ việc dữ liệu tăng theo thời gian. Không để một lượt test ghi làm méo các lượt test sau.

### Ví dụ định nghĩa workload

Giả sử một API danh mục sản phẩm dùng MongoDB và Redis. Tải dự kiến ở giờ cao điểm là 2.200 request/s, gồm 80% xem chi tiết, 15% tìm kiếm và 5% cập nhật. Trong thao tác xem chi tiết, khoảng 70% đọc được từ Redis, 30% còn lại đi đến MongoDB. Đây chỉ là **giả định minh họa**; phải thay bằng tỷ trọng đo từ ứng dụng thật.

Từ đây, nhóm kiểm thử cần đo riêng request/s ở API, lệnh/s tại Redis và MongoDB, tỷ lệ cache miss, độ trễ của từng đường đi và tổng thời gian phản hồi. Nếu chỉ chạy 2.200 truy vấn MongoDB mỗi giây, phép thử đã thay đổi mix thực tế của ứng dụng.

## 4. Xây môi trường và điều kiện đo tái lập được

Giữ cấu hình test càng gần môi trường cần dự báo càng tốt. Ghi lại cấu hình **Java/JDK, thư viện driver, JVM heap/GC, CPU/RAM, topology database, replication, chỉ mục, consistency, cache, pool, timeout, cấu hình network, dataset và phiên bản công cụ tạo tải**. Dùng cùng cách xác định SLA/SLO giữa các lần chạy.

- **Làm nóng có kiểm soát:** khởi động JVM/JIT, tạo pool, mở kết nối, nạp cache ở mức phù hợp. Sau warm-up, đánh dấu cửa sổ đo chính; đồng thời chạy một lượt cold-cache riêng nếu khởi động lạnh là tình huống quan trọng.
- **Tách máy phát tải:** theo dõi CPU, RAM, network và lỗi của load generator. Nếu bản thân máy tạo tải nghẽn, kết quả không đo đúng sức chịu đựng của ứng dụng.
- **Giữ điều kiện nền rõ ràng:** ghi lúc index build, Redis snapshot/AOF rewrite, MongoDB checkpoint, Cassandra compaction, Neo4j backup/GC hoặc các tác vụ tương tự xảy ra. Nếu chúng thường có trong production, cần một bài soak test bao gồm chúng.
- **Không benchmark đồng thời trên môi trường dùng chung** khi tải từ nhóm khác không thể đo hoặc kiểm soát; nếu bắt buộc, ghi tải nền và mức dao động.
- **Dùng định danh chạy:** một mã run gắn với thời điểm, cấu hình, seed dữ liệu, commit phiên bản ứng dụng, file kịch bản tải và dashboard để truy nguyên kết quả.

Hai cơ chế phát tải phổ biến có ý nghĩa khác nhau. **Closed-loop** giữ số client đồng thời; request sau thường chờ request trước xong nên tốc độ phát có thể tự giảm khi server chậm. **Open-loop / arrival-rate** cố phát request theo tốc độ mục tiêu, phù hợp hơn khi lưu lượng đến từ bên ngoài không tự giảm ngay khi dịch vụ nghẽn. Với arrival-rate, phải báo số request bị bỏ qua, queue đợi trong generator và giới hạn VU/thread; nếu bỏ sót, số đo có thể bị đánh lạc hướng (*coordinated omission*).

## 5. Chạy các pha tải theo mục tiêu

Một phép thử có ý nghĩa hơn khi tăng tải từng nấc và giữ đủ lâu để nhìn thấy cơ chế nền của database:

| Pha | Ví dụ minh họa | Cần quan sát |
| --- | --- | --- |
| **Warm-up** | 5 phút ở mức tải thấp | Pool/JIT/cache ổn định, không dùng số liệu làm SLO chính |
| **Baseline** | 10 phút ở 1.200 ops/s | Đường chuẩn latency, error rate và tài nguyên |
| **Step-load** | 10–15 phút mỗi nấc 2.400, 3.000, 3.600 ops/s | Điểm bắt đầu suy giảm p95/p99, hàng đợi và throughput |
| **Burst / spike** | 2 phút tăng lên 150% tải cao điểm | Khả năng hút tải, backpressure, timeout và thời gian hồi phục |
| **Soak** | 60–120 phút ở mức cao nhưng đạt SLO | Rò rỉ bộ nhớ/kết nối, GC, compaction, tích lũy tombstone, độ trễ nền |
| **Recovery** | Hạ về baseline và giữ thêm 10 phút | Queue có xả hết không, latency có về mức ban đầu không |

Các mức 1.200–3.600 ops/s và thời lượng trên chỉ là **ví dụ**, không phải thông số chuẩn cho mọi hệ thống. Nếu workload có phân phối đỉnh theo phút, phải đưa các burst ấy vào kịch bản, không chỉ lấy trung bình cả ngày. Nên chạy ít nhất vài lượt độc lập với cùng điều kiện để biết sự dao động; ghi lại cả trường hợp tốt và xấu, không chọn duy nhất lượt “đẹp”.

Với mọi pha tải, thu cùng bộ dữ liệu: **offered rate, achieved rate, successful rate, p50/p95/p99, timeout/error theo loại, concurrent requests, queue/pool wait, CPU, heap/GC, memory/cache, network, disk I/O và chỉ số engine**. Dùng dashboard theo thời gian thay vì chỉ số tổng kết cuối lượt: một khoảng 30 giây lỗi nặng có thể bị mức trung bình 15 phút che khuất.

## 6. Đo trong ứng dụng Java

Ở phía Java, có thể dùng Micrometer để đo quanh một lần gọi driver. Ví dụ wrapper tối giản dưới đây ghi thời gian cho cả thao tác thành công và thao tác ném exception; tag chỉ nhận giá trị có tập hữu hạn để tránh bùng nổ số chuỗi metric:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

public final class NoSqlProbe {
    private final MeterRegistry registry;

    public NoSqlProbe(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(String engine, String operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex; // Bảo toàn xử lý lỗi của ứng dụng.
        } finally {
            sample.stop(registry.timer(
                "nosql.client.duration",
                "engine", engine,
                "operation", operation,
                "outcome", outcome
            ));
        }
    }
}
~~~

Ví dụ áp dụng tại repository MongoDB:

~~~java
Document product = probe.measure(
    "mongodb",
    "findById",
    () -> collection.find(Filters.eq("_id", productId)).first()
);
~~~

Đoạn code đo thời gian toàn bộ lời gọi đồng bộ đã bọc, bao gồm thời gian chờ bên client (nếu có). Với driver reactive/asynchronous, kết thúc phép đo khi completion signal/future hoàn thành, **không** dừng timer ngay sau khi trả về publisher. Timer ở đây không tự phân loại timeout: ngoài outcome tổng quát, nên gắn phân loại lỗi ổn định ở lớp xử lý lỗi; đồng thời đo riêng thời gian chờ pool và số retry nếu driver hỗ trợ metric tương ứng.

Để hệ thống giám sát có thể tính percentile **tổng hợp qua nhiều instance**, cấu hình phân phối histogram cho metric này. Ví dụ với Spring Boot + Micrometer:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        nosql.client.duration: true
      slo:
        nosql.client.duration: 20ms,50ms,100ms,250ms,1s
~~~

Tùy backend giám sát và phiên bản thư viện, cách đặt tên metric xuất ra có thể khác. Với Prometheus exporter chuẩn của Micrometer, một số truy vấn tham khảo:

~~~promql
# p95 độ trễ client theo engine và operation, gộp các instance.
histogram_quantile(
  0.95,
  sum by (le, engine, operation) (
    rate(nosql_client_duration_seconds_bucket[5m])
  )
)

# Thông lượng operation thành công trên giây.
sum by (engine, operation) (
  rate(nosql_client_duration_seconds_count{outcome="success"}[5m])
)

# Tỷ lệ thất bại, tính dưới dạng số từ 0 đến 1.
sum by (engine, operation) (
  rate(nosql_client_duration_seconds_count{outcome="failure"}[5m])
)
/
sum by (engine, operation) (
  rate(nosql_client_duration_seconds_count[5m])
)
~~~

Gắn tag **engine / operation / outcome** bằng tập giá trị đã quy định; không gắn product ID, user ID, câu query tùy ý, request ID hay key vào metric vì sẽ gây cardinality rất lớn. Dùng trace/log có kiểm soát để tìm các request cụ thể.

### Ví dụ tạo tải HTTP ở tốc độ đến xác định

Kịch bản k6 sau kiểm tra đường đi từ API đến kho dữ liệu, với 80% đọc và 20% cập nhật. Chuẩn bị trước 100.000 item trong môi trường kiểm thử, cấu hình biến môi trường BASE_URL, và sửa cách chọn key cho đúng phân bố nóng/lạnh của hệ thống thật.

~~~javascript
import http from "k6/http";

export const options = {
  scenarios: {
    productMix: {
      executor: "ramping-arrival-rate",
      startRate: 100,
      timeUnit: "1s",
      preAllocatedVUs: 150,
      maxVUs: 500,
      stages: [
        { target: 100, duration: "2m" },
        { target: 300, duration: "5m" },
        { target: 300, duration: "10m" },
        { target: 500, duration: "5m" },
        { target: 500, duration: "10m" },
      ],
    },
  },
  thresholds: {
    http_req_duration: ["p(95)<250"], // SLO HTTP minh họa: 250 ms.
    http_req_failed: ["rate<0.005"],  // < 0,5% request thất bại.
  },
};

export default function () {
  const key = 1 + Math.floor(Math.random() * 100000);
  const base = __ENV.BASE_URL;

  if (Math.random() < 0.8) {
    http.get(base + "/products/" + key);
  } else {
    http.put(
      base + "/products/" + key,
      JSON.stringify({ stock: 10 }),
      { headers: { "Content-Type": "application/json" } }
    );
  }
}
~~~

Trong hệ thống thật, cần thêm xác thực, payload đa dạng, logic xác nhận dữ liệu và cách định nghĩa HTTP status mong đợi; 404 có thể là kết quả nghiệp vụ hợp lệ trong một loại truy vấn nhưng là lỗi trong loại khác. **Metric HTTP của k6 khác metric lời gọi NoSQL của Java**: phải giữ cả hai để phân biệt thời gian HTTP, logic ứng dụng và database. Theo dõi k6 dropped iterations; nếu vượt giới hạn VU hoặc máy tạo tải, kết quả không còn thể hiện đúng arrival rate đặt ra.

## 7. Đọc kết quả để xác định capacity

Giả sử nhóm đặt SLO mẫu cho một thao tác quan trọng: **p95 ≤ 100 ms, p99 ≤ 250 ms, error rate < 0,5%**. Đo ở cùng dataset, tỷ trọng operation và cấu hình như sau:

| Tải đến (ops/s) | Thông lượng hoàn tất (ops/s) | p95 | p99 | Lỗi | CPU DB | Nhận xét |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1.200 | 1.200 | 24 ms | 85 ms | 0,03% | 48% | Đạt |
| 2.400 | 2.400 | 36 ms | 115 ms | 0,05% | 65% | Đạt |
| 3.000 | 3.000 | 72 ms | 210 ms | 0,10% | 78% | Đạt |
| 3.600 | 3.420 | 145 ms | 460 ms | 0,90% | 92% | Không đạt |

Các con số trên **chỉ minh họa cách đọc bảng**, không phải benchmark của MongoDB, Redis, Cassandra hay Neo4j. Trong điều kiện thử nghiệm đã nêu, **3.000 ops/s là mức cao nhất đã được chứng minh duy trì đủ SLO**; điểm giới hạn thực có thể nằm giữa 3.000 và 3.600 ops/s, cần đo thêm nếu muốn xác định sát hơn. Ở 3.600, thông lượng hoàn tất thấp hơn tải đến, lỗi và tail latency tăng: hệ thống có dấu hiệu bão hòa.

Nếu dự báo giờ cao điểm là 2.200 ops/s, headroom theo capacity đã kiểm chứng là:

~~~text
(3.000 - 2.200) / 3.000 × 100% ≈ 26,7%
~~~

Đây là **dự phòng theo khả năng xử lý workload**, không đồng nghĩa còn 26,7% RAM hay đĩa. Khi nhu cầu tăng, chỉ mục thay đổi hoặc tỷ trọng truy vấn phức tạp hơn, phải đo lại. Capacity của một API phụ thuộc cả upstream/downstream, số operation trên mỗi request và khả năng mở rộng của từng bottleneck.

## 8. Liên hệ triệu chứng với nguyên nhân

| Triệu chứng | Hướng điều tra đầu tiên | Ví dụ hành động phù hợp |
| --- | --- | --- |
| p95 tăng, pool wait dài nhưng CPU DB còn thấp | Pool quá nhỏ, kết nối không trả lại, thread bị chặn, network | Kiểm tra thời gian chờ và active/idle pool; đối chiếu concurrency thực |
| p99 tăng theo chu kỳ, p50 gần như không đổi | GC, checkpoint, compaction, snapshot, background I/O, hot partition | Chồng biểu đồ p99 với GC/I/O và tác vụ nền |
| Throughput không tăng khi tăng offered rate | Bão hòa CPU/IOPS/network, lock, queue, giới hạn connection | Tìm tài nguyên cạn trước; áp dụng backpressure phù hợp |
| Lỗi timeout và retry tăng cùng lúc | Quá tải kéo dài, retry khuếch đại tải, timeout không hợp lý | Đặt retry budget, exponential backoff với jitter; đo attempts và logical errors riêng |
| Cache hit giảm, latency DB tăng | Working set thay đổi, TTL/eviction, hot key mất cân bằng | Đo hit/miss theo workload, eviction, phân bố key |
| Cassandra chậm ở một số partition | Partition nóng, tombstone, compaction, consistency | Xem partition size/key, tombstone và latency theo coordinator |
| Neo4j traversal chậm khi graph lớn hơn | Fan-out lớn, index thiếu, query plan thay đổi | So sánh execution plan, số node/relationship được duyệt |

Ví dụ: nếu MongoDB báo thời gian thực thi lệnh thấp nhưng thời gian Java chờ connection pool cao, tối ưu index có thể không giải quyết phần chậm chủ đạo. Ngược lại, nếu driver không phải chờ pool nhưng DB read I/O tăng mạnh sau khi working set vượt RAM, tăng thread Java thường khiến tình hình xấu hơn. Luôn dùng số liệu theo cùng mốc thời gian để kiểm tra giả thuyết.

## 9. Những lỗi đo lường thường gặp

- **Chỉ xem average latency:** bỏ sót p95/p99, trong khi timeout và tail latency gây ra phần lớn trải nghiệm xấu ở giờ cao điểm.
- **Báo mỗi throughput đã hoàn tất:** bỏ qua offered rate, pending requests và dropped iterations khiến tưởng hệ thống “ổn” dù đang từ chối tải.
- **Benchmark key có sẵn trong cache:** đo nhầm hiệu năng “hot cache” thành năng lực với working set thật.
- **Lấy một query làm đại diện:** bỏ qua mix đọc/ghi, batch size, traversal depth, write concern và query phức tạp.
- **Đếm attempt như request thành công:** một retry có thể làm số operations/s của DB tăng, trong khi số giao dịch người dùng thành công không tăng.
- **Đo khi không ổn định:** warm-up, dữ liệu tăng không kiểm soát, autoscale, compaction hoặc các tác vụ nền làm lệch kết quả mà không được ghi nhận.
- **So sánh percentile sai cách:** trung bình p95 nhiều instance, so sánh các phép đo khác thời gian/cấu hình hoặc bỏ latency của request timeout.
- **Tối ưu chỉ dựa vào CPU:** capacity có thể bị giới hạn bởi latency SLO, p99, IOPS, số kết nối, memory eviction hoặc replication lag trước khi CPU đầy.

## 10. Bài thực hành có thể kiểm chứng

**Bối cảnh:** một dịch vụ Java dùng Redis làm cache và MongoDB lưu dữ liệu chính. Hãy xây phép thử có 80% yêu cầu đọc, 20% yêu cầu cập nhật, tối thiểu hai nhóm key nóng/lạnh và hai trạng thái cache warm/cold. Dùng k6 hoặc công cụ tương đương tạo tải; dùng Micrometer hoặc tracing để đo operation phía Java; thu metric server từ Redis và MongoDB.

**Các bước thực hiện:**

1. Viết định nghĩa operation (API request, Redis GET, MongoDB find/update) và SLO minh họa cho từng loại; xác định timeout, retry và mã lỗi được tính vào error rate.
2. Tạo dataset lặp lại được; ghi kích thước document, số bản ghi, index và mức cache hit. Cố định cấu hình pool/connection, consistency và phiên bản ứng dụng.
3. Chạy warm-up, baseline, ít nhất ba nấc tăng tải, giữ ổn định mỗi nấc và một lần recovery. Ghi offered/completed/successful rate, p50/p95/p99, lỗi và metric tài nguyên theo từng phút.
4. Xác định **nấc cao nhất đạt mọi SLO**, tính headroom so với tải dự báo. Chỉ ra bottleneck có bằng chứng (pool wait, CPU, I/O, cache miss, replication hay retry).
5. Thay một tham số có lý do rõ ràng, chẳng hạn index, pool size hoặc cache TTL; chạy lại đúng workload để so sánh trước/sau. Ghi cả tác dụng phụ lên ghi dữ liệu, bộ nhớ và tail latency.

**Đầu ra mong đợi:** một bảng kết quả cho mỗi nấc tải, biểu đồ thời gian gồm arrival rate–throughput–p95/p99–error rate–tài nguyên, một kết luận capacity kèm điều kiện đo, và một nhận định nguyên nhân được kiểm tra bằng metric. Nếu máy phát tải bão hòa hoặc dữ liệu thử quá nhỏ, phải đánh dấu kết luận là chưa đủ chứng cứ.

### Câu hỏi tự kiểm tra

1. Vì sao cùng 2.000 HTTP request/s nhưng số lệnh Redis và MongoDB mỗi giây có thể rất khác nhau?
2. Vì sao hệ thống có average latency 20 ms nhưng vẫn không đạt SLO p99 200 ms?
3. Khi offered rate tăng còn completed rate dừng tăng, cần thu thêm những chỉ số nào để phân biệt nghẽn ở load generator, Java pool và database?
4. Vì sao retry tự động có thể làm tăng tổng số lệnh/s đồng thời làm giảm throughput thành công?
5. Những điều kiện nào phải giữ nguyên để kết luận một thay đổi index giúp tăng capacity?

Khi báo cáo hiệu năng truy cập NoSQL, hãy luôn gắn con số với **loại thao tác, dataset, mẫu tải, cấu hình, cửa sổ thời gian và SLO**. Chỉ như vậy, phép đo mới hỗ trợ lựa chọn driver, thiết kế đọc/ghi, tối ưu chỉ mục và kế hoạch mở rộng trên cơ sở kiểm chứng được.
