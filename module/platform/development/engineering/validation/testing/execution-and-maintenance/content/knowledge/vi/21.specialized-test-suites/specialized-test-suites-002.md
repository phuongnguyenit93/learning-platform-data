# Chuẩn bị môi trường riêng cho kiểm thử hiệu năng và benchmark

Kiểm thử hiệu năng và benchmark chỉ có ý nghĩa khi kết quả phản ánh được năng lực của hệ thống trong những điều kiện đã biết. Một lần chạy trên môi trường dùng chung, đang có người khác kiểm thử, dữ liệu thay đổi hoặc tài nguyên bị giới hạn không rõ ràng có thể tạo ra số liệu sai lệch. Vì vậy, cần chuẩn bị một môi trường riêng, kiểm soát được cấu hình, dữ liệu, tải, tài nguyên và khả năng quan sát trước khi đo.

Trong hoạt động tổ chức và vận hành kiểm thử, môi trường hiệu năng phải giúp nhóm trả lời được: hệ thống được đo ở phiên bản nào, trên tài nguyên nào, với dữ liệu và tải ra sao, các dịch vụ phụ thuộc ở trạng thái nào, kết quả được thu thập bằng công cụ gì và có thể lặp lại hay không. Một con số thời gian phản hồi đơn lẻ không đủ để kết luận hệ thống nhanh hay chậm.

## 1. Phân biệt kiểm thử hiệu năng và benchmark

Hai hoạt động này có liên quan nhưng phục vụ các câu hỏi khác nhau.

| Hoạt động | Câu hỏi chính | Ví dụ |
|---|---|---|
| Kiểm thử tải (load test) | Hệ thống hoạt động ra sao ở mức tải dự kiến? | 500 người dùng ảo trong 15 phút, theo dõi p95 và tỷ lệ lỗi |
| Kiểm thử sức chịu đựng (stress test) | Hệ thống suy giảm hoặc phục hồi thế nào khi vượt mức dự kiến? | Tăng dần lưu lượng cho đến khi xuất hiện lỗi hoặc hàng đợi tăng mất kiểm soát |
| Kiểm thử đột biến (spike test) | Hệ thống phản ứng thế nào khi tải tăng hoặc giảm đột ngột? | Lưu lượng tăng nhanh từ mức thấp lên mức cao |
| Kiểm thử độ bền (soak test) | Hệ thống có ổn định trong thời gian dài không? | Duy trì tải nhiều giờ để tìm rò rỉ bộ nhớ hoặc suy giảm theo thời gian |
| Kiểm thử dung lượng (capacity test) | Mức tải tối đa đáp ứng mục tiêu dịch vụ là bao nhiêu? | Tìm mức request/giây tối đa khi p95 vẫn dưới ngưỡng |
| Benchmark | So sánh hiệu năng của một thao tác hoặc phiên bản trong điều kiện chuẩn hóa | So sánh hai phiên bản thuật toán với cùng đầu vào và phần cứng |

Load test thường đánh giá hệ thống như một dịch vụ hoàn chỉnh, bao gồm mạng, ứng dụng, cơ sở dữ liệu và phụ thuộc. Benchmark có thể tập trung vào một hàm, thư viện, truy vấn hoặc cấu hình cụ thể. Benchmark vi mô (microbenchmark) đo một phần rất nhỏ và đặc biệt nhạy với nhiễu từ runtime, bộ nhớ đệm, trình biên dịch và phần cứng.

Không dùng kết quả benchmark vi mô để suy ra trực tiếp năng lực toàn hệ thống. Một hàm nhanh hơn vài phần trăm chưa chắc làm request end-to-end nhanh hơn nếu thời gian chủ yếu nằm ở mạng hoặc cơ sở dữ liệu.

## 2. Xác định mục tiêu và điều kiện đo

Trước khi tạo môi trường, cần xác định mục tiêu đo lường. Mục tiêu phải gắn với hành vi có thể quan sát và điều kiện đạt cụ thể.

Ví dụ mục tiêu:

- Xác nhận API giữ p95 dưới 400 ms ở 300 request/giây.
- Đo số giao dịch mỗi giây khi cơ sở dữ liệu có 2 triệu bản ghi và chỉ mục như môi trường phát hành.
- So sánh hai phiên bản dịch vụ bằng cùng bộ dữ liệu, cùng tài nguyên và cùng profile tải.
- Xác định mức concurrency tối đa trước khi tỷ lệ lỗi vượt 1%.
- Kiểm tra bộ nhớ có tăng liên tục trong bài soak test hay không.

Mỗi mục tiêu cần nêu rõ:

1. **Đối tượng đo:** endpoint, luồng nghiệp vụ, service, truy vấn hoặc hàm.
2. **Chỉ số:** throughput, latency, p50/p95/p99, tỷ lệ lỗi, CPU, bộ nhớ, GC, I/O hoặc số kết nối.
3. **Tải:** số người dùng ảo, request/giây, concurrency, phân bố request và thời gian duy trì.
4. **Điều kiện môi trường:** phiên bản ứng dụng, cấu hình, phần cứng, dữ liệu, dịch vụ phụ trợ và trạng thái cache.
5. **Tiêu chí đạt:** ngưỡng định lượng, thời gian đo và quy tắc xử lý dữ liệu bất thường.

Không chọn ngưỡng sau khi đã nhìn thấy kết quả chỉ để làm lần chạy có vẻ đạt. Ngưỡng nên được xác định từ SLO, yêu cầu sản phẩm, baseline đã được chấp nhận hoặc mục tiêu của thay đổi.

## 3. Chọn mức độ cô lập của môi trường

Môi trường riêng giúp loại bỏ tải không liên quan và giảm nguy cơ ảnh hưởng tới người dùng hoặc nhóm khác. Mức độ cô lập phụ thuộc vào chi phí và độ trung thực cần thiết.

| Mức cô lập | Mô tả | Khi phù hợp | Giới hạn |
|---|---|---|---|
| Máy hoặc cụm riêng | Runner tạo tải, ứng dụng và dịch vụ phụ trợ có tài nguyên riêng | Benchmark cần độ lặp lại cao; kiểm thử tải lớn | Chi phí hạ tầng cao và cần vận hành riêng |
| Môi trường riêng trên hạ tầng dùng chung | Tách namespace, project, cluster, database hoặc tenant | Kiểm thử tích hợp định kỳ và kiểm thử tải vừa | Nhiễu vẫn có thể đến từ CPU, mạng, storage hoặc control plane dùng chung |
| Container hoặc tiến trình cô lập | Tách dependency và giới hạn tài nguyên bằng container/cgroup | Benchmark thành phần hoặc kiểm thử tự động trong CI | Không loại bỏ hoàn toàn nhiễu từ host và phần cứng dùng chung |
| Môi trường phát triển dùng chung | Nhiều nhóm cùng triển khai và kiểm thử | Chỉ phù hợp cho kiểm tra sơ bộ, không dùng làm baseline đáng tin cậy | Tải, dữ liệu và cấu hình thay đổi khó kiểm soát |

Với phép đo dùng làm tiêu chí phát hành hoặc so sánh phiên bản, nên dùng môi trường được dành riêng cho lần chạy hoặc có lịch sử sử dụng được kiểm soát. Nếu bắt buộc dùng hạ tầng chia sẻ, cần ghi nhận tải nền và có quy tắc loại bỏ lần chạy bị nhiễu.

Không chạy stress test hoặc spike test trên production khi chưa có phê duyệt và kế hoạch kiểm soát tác động. Ưu tiên môi trường tiền sản xuất được cô lập. Nếu một bài kiểm tra production đã được cho phép, phải giới hạn lưu lượng, xác định cửa sổ chạy, người trực, điều kiện dừng và phương án khôi phục.

## 4. Chuẩn hóa tài nguyên tính toán

Hiệu năng phụ thuộc trực tiếp vào phần cứng và cách tài nguyên được cấp phát. Hai lần chạy trên máy có cùng số vCPU vẫn có thể khác nhau do loại CPU, xung nhịp, giới hạn container, tranh chấp host hoặc cấu hình bộ nhớ.

Ghi lại tối thiểu:

- Loại máy, kiến trúc CPU, số core/vCPU, RAM và loại lưu trữ.
- Hệ điều hành, kernel, runtime, phiên bản container engine và base image.
- CPU/memory request và limit, quota, giới hạn file descriptor và số tiến trình.
- Cấu hình garbage collector, heap, thread pool và connection pool.
- Loại ổ đĩa, IOPS hoặc giới hạn throughput nếu storage là thành phần quan trọng.
- Trạng thái autoscaling, số replica và chính sách scale trong lúc đo.

Đối với benchmark vi mô, cố định càng nhiều biến càng tốt: cùng máy, cùng nguồn điện, cùng chế độ hiệu năng CPU, cùng runtime và cùng phiên bản compiler. Hạn chế tác vụ nền, cập nhật tự động và tiến trình khác dùng CPU hoặc I/O. Trên hạ tầng cloud, instance cùng loại vẫn có thể khác host vật lý; hãy ghi lại định danh máy hoặc loại instance nếu nền tảng cung cấp.

Đối với load test, tài nguyên của máy phát tải cũng quan trọng. Nếu generator hết CPU, băng thông hoặc socket trước hệ thống đích, số liệu throughput và latency không còn phản ánh đúng khả năng của ứng dụng. Đặt generator trên máy riêng khi có thể, theo dõi CPU, RAM, network và số kết nối của chính generator.

Không tự động cấp càng nhiều CPU cho ứng dụng càng tốt. Mục tiêu là dùng cấu hình đã xác định và phù hợp với câu hỏi cần đo. Nếu muốn đánh giá khả năng scale, hãy thiết kế các lần chạy có kiểm soát với số replica hoặc tài nguyên khác nhau, mỗi lần chỉ thay đổi biến cần nghiên cứu.

## 5. Chuẩn hóa phiên bản ứng dụng và dịch vụ phụ trợ

Mọi thành phần có thể ảnh hưởng đến kết quả phải được cố định hoặc ghi lại. Bao gồm:

- Commit SHA, build ID, artifact digest và cấu hình build của ứng dụng.
- Phiên bản database, cache, message broker, proxy, gateway và thư viện runtime.
- Cấu hình connection pool, thread pool, timeout, retry, cache và giới hạn request.
- Số replica, CPU/memory limit, autoscaling policy và service mesh nếu có.
- Cấu hình TLS, DNS, load balancer, network policy và đường đi của request.
- Feature flag, cấu hình logging, tracing và metrics.

Tránh triển khai phiên bản mới vào giữa một lần đo. Nếu có thay đổi cấu hình, phải ghi nhận và xem đó là một biến độc lập. Khi so sánh hai phiên bản, cố gắng giữ nguyên hạ tầng và dependency; nếu không thể, cần nêu rõ khác biệt để không quy kết nhầm thay đổi hiệu năng cho mã nguồn.

Các dịch vụ phụ trợ cần ở trạng thái đại diện cho kịch bản cần kiểm tra. Một API được đo với database trống, cache luôn nóng và queue không có tải có thể cho kết quả khác xa vận hành thật. Ngược lại, nếu mục tiêu là đo riêng logic ứng dụng, có thể dùng stub hoặc service giả lập nhưng phải ghi rõ rằng kết quả không đại diện cho toàn bộ hệ thống.

## 6. Chuẩn bị dữ liệu kiểm thử

Dữ liệu ảnh hưởng đến phân bố truy vấn, cache hit rate, chỉ mục, kích thước response và thời gian xử lý. Một bộ dữ liệu quá nhỏ có thể khiến toàn bộ dữ liệu nằm trong RAM hoặc cache, làm kết quả tốt hơn thực tế. Dữ liệu không đại diện cũng có thể bỏ qua các trường hợp truy vấn tốn kém.

Khi chuẩn bị dữ liệu:

- Chọn kích thước và phân bố dữ liệu phù hợp với mục tiêu, bao gồm cả dữ liệu phổ biến và trường hợp biên.
- Giữ tỷ lệ dữ liệu đọc/ghi, tỷ lệ bản ghi mới/cũ và phân bố khóa gần với kịch bản dự kiến.
- Tạo dữ liệu có thể tái lập bằng seed hoặc snapshot phiên bản hóa.
- Ghi nhận schema, index, statistics, migration và cấu hình database.
- Làm rõ trạng thái cache: lạnh, ấm hoặc nóng; không trộn lẫn các trạng thái trong cùng một phép so sánh.
- Dùng dữ liệu giả lập hoặc đã khử nhận dạng; không sao chép dữ liệu cá nhân hoặc bí mật vào môi trường thử nghiệm nếu chưa có cơ chế bảo vệ phù hợp.
- Cô lập namespace hoặc tenant để nhiều lần chạy không làm nhiễm dữ liệu của nhau.

Đối với benchmark so sánh phiên bản, hai bên phải dùng cùng snapshot dữ liệu hoặc hai bản sao tương đương. Nếu một phiên bản được chạy trên database đã có cache nóng còn phiên bản kia chạy sau khi reset cache, phép so sánh không công bằng.

Một quy trình chuẩn bị dữ liệu có thể gồm tạo snapshot, khôi phục vào môi trường riêng, kiểm tra số bản ghi và phân bố, tạo lại index/statistics khi cần, sau đó xác minh một số truy vấn mẫu trước khi chạy tải. Ghi lại mã snapshot hoặc checksum để có thể truy xuất đúng bộ dữ liệu.

## 7. Chuẩn bị mạng và máy phát tải

Máy phát tải (load generator) tạo request mô phỏng người dùng. Cần đặt generator ở vị trí mạng phù hợp với kịch bản thực tế. Nếu ứng dụng phục vụ người dùng qua gateway hoặc nhiều vùng địa lý, chạy generator ngay cạnh server có thể bỏ qua latency mạng quan trọng.

Kiểm tra trước:

- Băng thông và độ trễ giữa generator với hệ thống đích.
- DNS resolution, TLS handshake, keep-alive và connection reuse.
- Giới hạn socket, ephemeral port, file descriptor và connection tracking.
- NAT, proxy, firewall, rate limit và chính sách mạng.
- CPU, RAM, network throughput và số request thực tế mà generator phát ra.

Tách generator khỏi máy ứng dụng để tránh cạnh tranh tài nguyên. Với tải lớn, có thể cần nhiều generator; khi đó đồng bộ thời gian và cách phân phối lưu lượng giữa chúng phải được kiểm tra. Tổng request được tạo ra cần đối chiếu với số request hệ thống đích thực nhận, vì một phần có thể bị giới hạn hoặc thất thoát trên đường mạng.

Tránh dùng một máy phát tải duy nhất cho một mức lưu lượng vượt khả năng của nó. Hãy tăng generator theo từng bước, đo mức sử dụng tài nguyên và xác nhận generator vẫn còn dư địa trước khi kết luận hệ thống đích đạt giới hạn.

## 8. Thiết lập khả năng quan sát

Chỉ số ở phía client cho biết người dùng nhìn thấy điều gì; chỉ số phía server giúp giải thích nguyên nhân. Nên thu thập cả hai với dấu thời gian đồng bộ.

| Nhóm | Chỉ số nên theo dõi | Ý nghĩa |
|---|---|---|
| Client/generator | Request rate, throughput, p50/p95/p99, timeout, lỗi và số kết nối | Tải thực tế và trải nghiệm quan sát từ phía gọi |
| Ứng dụng | CPU, RAM, thread, queue, GC pause, event loop lag, request đang xử lý | Mức sử dụng tài nguyên và điểm nghẽn trong tiến trình |
| Database | Query latency, connection pool, lock wait, cache hit, I/O và replication lag | Khả năng đáp ứng của tầng dữ liệu |
| Cache/queue | Hit rate, eviction, queue depth, consumer lag và thời gian xử lý | Áp lực lên bộ nhớ đệm và xử lý bất đồng bộ |
| Hạ tầng | CPU steal/throttling, disk I/O, network, pod restart và autoscaling | Nhiễu hoặc giới hạn ở nền tảng chạy |
| Nghiệp vụ | Giao dịch hoàn tất, đơn lỗi, tác vụ bị trễ và dữ liệu sai | Hệ thống có duy trì tính đúng đắn khi tải tăng hay không |

Metrics, log và tracing cũng tiêu thụ tài nguyên. Giữ cấu hình quan sát nhất quán giữa các lần so sánh; nếu tracing lấy mẫu hoặc log debug được bật ở một lần nhưng tắt ở lần khác, kết quả có thể lệch. Có thể chạy một lần đo phụ để đánh giá overhead của telemetry.

Đồng bộ thời gian giữa generator, ứng dụng và dịch vụ phụ trợ để liên kết sự kiện. Gắn run ID hoặc correlation ID phù hợp vào dữ liệu đo, đồng thời tránh tạo quá nhiều nhãn metric có cardinality cao như request ID riêng lẻ.

## 9. Thiết kế profile tải và thời gian đo

Một kịch bản tải cần mô tả cách người dùng hoặc hệ thống tạo request, không chỉ ghi một con số VU. Xác định:

- Tỷ trọng các loại request hoặc luồng nghiệp vụ.
- Phân bố thời gian giữa các request và thời gian suy nghĩ của người dùng nếu mô phỏng phiên.
- Tốc độ tăng tải, thời gian warm-up, thời gian đo ổn định và thời gian giảm tải.
- Mức concurrency hoặc arrival rate mục tiêu.
- Tỷ lệ đọc/ghi, kích thước payload và phân bố dữ liệu.
- Ngưỡng dừng khi lỗi, latency hoặc tài nguyên vượt giới hạn an toàn.

Phân biệt mô hình concurrency với mô hình arrival rate. Với số người dùng ảo cố định, tốc độ request có thể giảm khi server chậm vì mỗi người dùng hoàn thành ít vòng lặp hơn. Với arrival rate cố định, generator cố gắng tạo số request theo lịch ngay cả khi hệ thống chậm, vì vậy cần đủ VU và tài nguyên generator để duy trì tốc độ đó.

Warm-up cho phép runtime, JIT, connection pool và cache đi vào trạng thái ổn định trước khi lấy số liệu. Không tính thời gian khởi động vào kết quả benchmark steady-state trừ khi chính thời gian khởi động là mục tiêu đo. Với kiểm thử cache lạnh, phải chủ động reset hoặc tạo trạng thái cache lạnh trước mỗi lần chạy và xác nhận trạng thái đó.

Ví dụ kịch bản k6 đơn giản:

```javascript
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = __ENV.BASE_URL;

export const options = {
  scenarios: {
    steady_load: {
      executor: 'constant-vus',
      vus: 30,
      duration: '5m',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<400'],
  },
};

export default function () {
  const response = http.get(`${baseUrl}/api/catalog`);
  check(response, {
    'status is 200': (res) => res.status === 200,
  });
}
```

Chạy ví dụ bằng cách truyền URL môi trường thử nghiệm:

```bash
BASE_URL=https://performance.test.example k6 run catalog-load.js
```

Trong môi trường Windows PowerShell, cú pháp đặt biến môi trường cho một lệnh khác với shell POSIX; hãy cấu hình `$env:BASE_URL` trước khi chạy k6. Ví dụ trên chỉ là kịch bản minh họa cho tải ổn định; cần thay endpoint, dữ liệu, xác thực, phân bố request và ngưỡng theo yêu cầu thực tế. Không dùng cùng một endpoint đọc đơn giản để đại diện cho toàn bộ lưu lượng nghiệp vụ nếu hệ thống có nhiều luồng khác nhau.

## 10. Quy trình chạy benchmark có thể tái lập

Benchmark dễ bị ảnh hưởng bởi thứ tự chạy và trạng thái máy. Một quy trình có kiểm soát nên thực hiện:

1. **Ghi nhận cấu hình:** lưu commit, artifact, runtime, máy chạy, tài nguyên, dữ liệu, cấu hình và công cụ đo.
2. **Kiểm tra sẵn sàng:** xác nhận dịch vụ khỏe, generator hoạt động, kết nối và telemetry có dữ liệu.
3. **Khởi tạo trạng thái:** reset hoặc làm nóng cache theo đúng mục tiêu; khôi phục dữ liệu và trạng thái dịch vụ.
4. **Warm-up:** chạy tải hoặc vòng lặp ban đầu để loại bỏ ảnh hưởng khởi động khi đo steady-state.
5. **Đo:** chạy đúng profile và thời lượng đã định; không thay cấu hình giữa chừng.
6. **Lặp lại:** thực hiện nhiều lần độc lập, ghi lại mọi lần chạy thay vì chỉ giữ kết quả tốt nhất.
7. **Tổng hợp:** dùng median, phân vị và độ phân tán phù hợp; kiểm tra outlier và nguyên nhân trước khi loại bỏ.
8. **Lưu bằng chứng:** giữ raw data, báo cáo, log, metrics và manifest môi trường.

Với microbenchmark, thực hiện nhiều iteration trong cùng tiến trình khi công cụ hỗ trợ, nhưng tách warm-up khỏi phép đo. Ví dụ dùng Python `timeit`:

```python
import statistics
import timeit

values = list(range(10_000))
samples = timeit.repeat(
    "sum(values)",
    globals={"values": values},
    number=1_000,
    repeat=7,
)

median_seconds_per_call = statistics.median(samples) / 1_000
print(f"Median: {median_seconds_per_call:.8f} seconds/call")
```

Đoạn mã này minh họa cách lấy nhiều mẫu và dùng median; nó không tự kiểm soát CPU, JIT, GC, cache hoặc nhiễu của host. Với benchmark Java, cân nhắc công cụ chuyên dụng như JMH để quản lý warm-up, fork và đo lường. Với các runtime khác, dùng framework benchmark tương ứng thay vì tự viết vòng lặp đơn giản nếu kết quả sẽ dùng để ra quyết định kỹ thuật.

## 11. Phân tích số liệu và so sánh baseline

Không chỉ nhìn vào average. Trung bình có thể che giấu các request chậm ở đuôi phân phối. Nên xem p50, p90, p95, p99, throughput, tỷ lệ lỗi và số lượng mẫu cùng lúc.

| Chỉ số | Cách đọc | Cảnh báo |
|---|---|---|
| Throughput | Số request hoặc giao dịch hoàn tất trong một đơn vị thời gian | Throughput tăng nhưng lỗi cũng tăng có thể không phải cải thiện |
| p50 | Thời gian của phân vị giữa | Không mô tả được các request chậm |
| p95/p99 | Độ trễ ở đuôi phân phối | Nhạy với tải nền, hàng đợi và số lượng mẫu |
| Error rate | Tỷ lệ request hoặc giao dịch thất bại | Cần phân biệt lỗi ứng dụng, timeout và lỗi generator |
| CPU/memory | Mức tiêu thụ tài nguyên | Cần xem throttling, GC, memory growth và giới hạn container |
| Queue depth/lag | Công việc chờ xử lý | Có thể tăng dần dù API phía trước vẫn trả phản hồi nhanh |

Khi so sánh hai phiên bản, chạy trong cùng điều kiện hoặc luân phiên thứ tự chạy để giảm ảnh hưởng drift theo thời gian. Nếu phiên bản A luôn chạy trước B, trạng thái cache, nhiệt độ máy hoặc tải nền có thể tạo thiên lệch. Có thể dùng thiết kế A-B-B-A hoặc nhiều cặp chạy độc lập khi việc triển khai cho phép.

Đặt ngưỡng chấp nhận cho mức cải thiện có ý nghĩa. Một khác biệt 1% có thể chỉ là nhiễu nếu độ biến động giữa các lần chạy là 3%. Ghi lại median và khoảng biến thiên hoặc khoảng tin cậy phù hợp; không loại bỏ outlier chỉ vì nó làm kết quả xấu đi. Nếu có outlier, kiểm tra log, host contention, autoscaling, GC hoặc sự kiện mạng để quyết định đó là lỗi môi trường hay một phần của hành vi thực tế.

Baseline phải gắn với môi trường, dữ liệu, công cụ và cấu hình cụ thể. Không so sánh trực tiếp số liệu lấy từ runner nhỏ với runner lớn hoặc từ vùng mạng khác mà không hiệu chỉnh và nêu rõ giới hạn.

## 12. Điều kiện dừng và an toàn vận hành

Trước khi phát tải, đặt giới hạn để tránh làm hỏng môi trường hoặc dịch vụ phụ trợ:

- Mức request/giây, concurrency và tổng thời gian tối đa.
- Ngưỡng dừng khi tỷ lệ lỗi, p99, CPU, bộ nhớ hoặc queue vượt giới hạn.
- Giới hạn chi phí cloud, số máy phát tải và số replica được phép tạo.
- Danh sách endpoint và tài khoản được phép sử dụng.
- Người chịu trách nhiệm theo dõi và kênh liên lạc khi có sự cố.
- Quy trình dừng generator, thu hồi tài nguyên và khôi phục dữ liệu.

Đối với bài soak test, cần kiểm tra dung lượng log, metrics, storage và dữ liệu tích lũy để tránh chính hệ thống quan sát làm đầy tài nguyên. Với bài stress test, xác định trước cách khôi phục dịch vụ sau khi vượt ngưỡng. Không tiếp tục tăng tải chỉ để tìm điểm sập nếu mục tiêu đo đã đạt hoặc điều kiện dừng đã bị kích hoạt.

## 13. Tích hợp vào CI/CD và lưu manifest môi trường

Không phải benchmark nào cũng nên chạy ở mọi pull request. Benchmark dài hoặc nhạy với nhiễu thường phù hợp với runner chuyên dụng, lịch định kỳ hoặc pipeline phát hành. PR có thể chạy microbenchmark nhanh để phát hiện thay đổi lớn, nhưng chỉ chặn merge khi môi trường và mức biến động đủ ổn định.

Một manifest môi trường tối thiểu có thể lưu dưới dạng YAML:

```yaml
run_id: perf-2026-12-11-001
commit: 4f2a9c1
artifact_digest: sha256:replace-with-real-digest
test_profile: catalog-steady-load-v2
duration: 5m
warmup: 2m
load_generator:
  tool: k6
  version: recorded-version
  instance_type: load-runner-medium
target:
  environment: isolated-performance
  replicas: 3
  cpu_per_replica: 2
  memory_per_replica: 4Gi
dataset:
  snapshot: catalog-data-v5
  checksum: recorded-checksum
observability:
  metrics_config: perf-metrics-v3
  tracing_sample_rate: 0.05
```

Các giá trị như digest, phiên bản công cụ, checksum và cấu hình tài nguyên phải lấy từ lần chạy thật; không dùng chuỗi minh họa làm bằng chứng. Có thể bổ sung vùng triển khai, phiên bản database, cache state, network profile, seed, ngưỡng và liên kết artifact.

Trong pipeline, nên có các bước chuẩn bị, xác minh sẵn sàng, chạy tải, thu thập báo cáo và dọn dẹp. Bước thu thập bằng chứng cần chạy ngay cả khi test thất bại. Bước teardown phải có timeout và xử lý tài nguyên còn sót lại khi job bị hủy. Kết quả cần phân biệt lỗi sản phẩm, lỗi hạ tầng, generator quá tải và lần chạy bị nhiễu.

## 14. Checklist chuẩn bị môi trường hiệu năng

- [ ] Mục tiêu, chỉ số, profile tải và tiêu chí đạt đã được xác định trước.
- [ ] Môi trường được cô lập ở mức phù hợp và có cấu hình đại diện cho mục tiêu đo.
- [ ] Generator tách biệt với hệ thống đích và còn đủ CPU, RAM, network, socket.
- [ ] Phần cứng, runtime, container, resource limit và autoscaling được ghi lại.
- [ ] Commit, artifact, dependency, cấu hình ứng dụng và dịch vụ phụ trợ được cố định.
- [ ] Dữ liệu có kích thước, phân bố và snapshot rõ ràng; cache state được xác định.
- [ ] Mạng, DNS, TLS, proxy và đường đi request đã được kiểm tra.
- [ ] Metrics, logs, tracing và đồng hồ giữa các thành phần đã được chuẩn bị.
- [ ] Warm-up, thời gian đo, số lần lặp và thứ tự benchmark được quy định.
- [ ] Có ngưỡng dừng, giới hạn tải, người trực và phương án khôi phục.
- [ ] Lưu raw data, báo cáo, manifest và bằng chứng cho từng lần chạy.
- [ ] Kết quả được so sánh với baseline trong điều kiện tương đương.

## Kết luận

Môi trường riêng là điều kiện nền tảng để kiểm thử hiệu năng và benchmark tạo ra số liệu đáng tin cậy. Cần kiểm soát tài nguyên, phiên bản, dữ liệu, mạng, tải và khả năng quan sát; đồng thời tách máy phát tải khỏi hệ thống đích và xác định trạng thái warm-up/cache trước khi đo. Một quy trình có mục tiêu rõ, lặp lại nhiều lần, lưu manifest và raw data sẽ giúp nhóm phân biệt cải thiện thực sự với nhiễu môi trường, điều tra hồi quy và truy vết kết quả qua các lần phát hành.
