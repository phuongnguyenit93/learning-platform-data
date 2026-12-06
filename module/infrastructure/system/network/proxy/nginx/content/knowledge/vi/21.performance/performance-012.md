# Đánh giá kết quả thay đổi bằng phép đo có cùng điều kiện

Khi vận hành Nginx, một thay đổi cấu hình có thể làm hệ thống nhanh hơn trong một tình huống nhưng chậm hơn hoặc kém ổn định trong tình huống khác. Ví dụ, bật cache có thể giảm thời gian phản hồi cho nội dung lặp lại nhưng không giúp ích nhiều với request luôn thay đổi; tăng số kết nối upstream có thể cải thiện khả năng phục vụ đồng thời nhưng cũng làm backend quá tải.

Vì vậy, không nên kết luận một cấu hình tốt hơn chỉ từ cảm giác, một lần tải trang hoặc một con số RPS riêng lẻ. Cần đo trước và sau thay đổi bằng **cùng một kịch bản, cùng điều kiện môi trường và cùng cách thu thập số liệu**. Bài học này trình bày cách thiết kế phép đo có thể lặp lại, đọc các chỉ số của Nginx và đánh giá cả hiệu năng lẫn độ ổn định.

## 1. Mục tiêu của phép đo

Một phép đo tốt phải trả lời được ba câu hỏi:

1. **Thay đổi nào đang được đánh giá?** Ví dụ: bật `proxy_cache`, điều chỉnh `keepalive` cho upstream, thay đổi `proxy_buffering`, bật nén, thay đổi chính sách TLS hoặc giới hạn lưu lượng.
2. **Tác động mong đợi là gì?** Ví dụ: giảm p95 latency, tăng số request thành công mỗi giây, giảm thời gian kết nối tới backend hoặc giảm tải CPU của backend.
3. **Điều kiện nào chứng minh thay đổi có ích mà không làm suy giảm chất lượng?** Ví dụ: p95 giảm ít nhất 10%, tỷ lệ lỗi không tăng, CPU không duy trì ở mức bão hòa và không vi phạm SLO.

Trước khi chạy thử, hãy ghi rõ giả thuyết và tiêu chí chấp nhận. Nếu không xác định tiêu chí từ đầu, người thực hiện rất dễ chỉ chọn những con số có vẻ tốt để kết luận.

### Những chỉ số nên theo dõi

| Nhóm | Chỉ số | Ý nghĩa khi đánh giá |
|---|---|---|
| Thông lượng | Request thành công/giây (successful RPS) | Năng lực xử lý hữu ích, không tính request lỗi như kết quả tốt |
| Độ trễ | p50, p95, p99 latency | Thời gian phản hồi của người dùng; p95/p99 cho thấy nhóm request chậm |
| Lỗi | Tỷ lệ HTTP 5xx, timeout, connection reset | Phát hiện hệ thống tăng tải nhưng không còn phục vụ ổn định |
| Nginx | Active connections, Reading, Writing, Waiting | Quan sát trạng thái kết nối tại Nginx |
| Upstream | Connect time, header time, response time | Phân biệt thời gian thiết lập kết nối với thời gian backend xử lý/trả dữ liệu |
| Tài nguyên | CPU, RAM, network, file descriptors, disk I/O | Phát hiện nút thắt hoặc chi phí tài nguyên tăng |
| Cache | HIT, MISS, BYPASS và tỷ lệ cache hit | Xác định lợi ích thực tế của cache trong đúng loại workload |

Không có một chỉ số đơn lẻ nào mô tả đầy đủ hiệu năng. RPS tăng nhưng p99 tăng mạnh hoặc tỷ lệ 5xx tăng có thể là dấu hiệu hệ thống đang bị đẩy đến giới hạn, chứ không phải cải thiện toàn diện.

## 2. Nguyên tắc so sánh công bằng

### 2.1. Chỉ thay đổi yếu tố đang cần kiểm chứng

Nếu đồng thời bật cache, đổi thuật toán cân bằng tải, tăng worker và thay đổi cấu hình TLS, kết quả tốt hoặc xấu sẽ khó quy về nguyên nhân cụ thể. Trong một lượt thử, nên thay đổi một yếu tố chính; nếu cần kiểm tra nhiều thay đổi, tách thành các lượt hoặc ma trận thử nghiệm riêng.

Ghi lại cấu hình trước và sau, phiên bản Nginx, các module được biên dịch, phiên bản backend và những thay đổi liên quan. Lệnh `nginx -t` xác nhận cú pháp cấu hình hợp lệ, không chứng minh cấu hình có hiệu năng tốt hơn.

### 2.2. Giữ cố định các điều kiện có ảnh hưởng

| Điều kiện | Cần giữ giống nhau giữa các lần đo |
|---|---|
| Máy chủ | CPU, RAM, giới hạn container/cgroup, hệ điều hành, kernel và trạng thái tải nền |
| Nginx | Phiên bản, module, số worker và cấu hình không thuộc phạm vi đang thử |
| Backend | Phiên bản ứng dụng, dữ liệu, số instance, tài nguyên và trạng thái tải |
| Mạng | Máy tạo tải, đường truyền, độ trễ mạng và vị trí client |
| Request | URL, method, header, payload, kích thước response và tỷ lệ từng loại request |
| Kết nối | HTTP version, keepalive, số kết nối đồng thời và hành vi tái sử dụng kết nối |
| Bảo mật | TLS version, cipher policy và cách tái sử dụng TLS session nếu đang đo HTTPS |
| Cache | Chính sách cache và trạng thái cache ban đầu: cold-cache hoặc warm-cache |
| Thời gian | Thời gian warm-up, thời gian đo và khoảng nghỉ giữa các lượt thử |
| Đo lường | Công cụ, phiên bản công cụ, tham số chạy và cách tính chỉ số |

Không nhất thiết mọi phép thử đều phải dùng cùng một giá trị cho tất cả điều kiện; điều quan trọng là điều kiện đó phải **giống nhau giữa các phương án đang so sánh**. Nếu đang đánh giá chính sách TLS hoặc cache, chính sách đó là biến thử nghiệm; các yếu tố khác vẫn cần được kiểm soát.

### 2.3. Phân biệt cold-cache và warm-cache

Với `proxy_cache`, kết quả phụ thuộc lớn vào trạng thái cache:

- **Cold-cache:** cache chưa có nội dung cần kiểm tra; request thường phải đi tới upstream để lấy dữ liệu.
- **Warm-cache:** nội dung đã được lưu; request có thể được Nginx trả trực tiếp từ cache.

Không so sánh một lượt cold-cache với một lượt warm-cache rồi quy toàn bộ chênh lệch cho cấu hình. Hãy đo riêng hai kịch bản, hoặc bảo đảm cả hai phương án bắt đầu với trạng thái cache tương đương. Cũng cần giữ giống nhau thời gian warm-up và tập URL được truy cập.

### 2.4. Giữ giống tải đầu vào

Cùng một file lệnh chạy chưa chắc đã tạo ra tải giống nhau nếu môi trường client hoặc cách phát request khác nhau. Cần ghi rõ:

- Số luồng tạo tải và số kết nối đồng thời.
- Tốc độ request mục tiêu, nếu công cụ hỗ trợ giới hạn tốc độ.
- Phân bố endpoint, method, payload và tỷ lệ request cacheable.
- Thời gian chạy và khoảng warm-up.
- Tỷ lệ request thành công, request bị giới hạn và request lỗi.

Một điểm dễ nhầm: công cụ tạo tải theo mô hình **closed-loop** với số kết nối cố định thường gửi request mới sau khi request trước hoàn tất. Khi latency giảm, tốc độ gửi thực tế có thể tăng. Vì vậy, cùng số kết nối không đồng nghĩa với cùng tốc độ request đầu vào. Nếu mục tiêu là so sánh latency tại một mức tải cố định, hãy dùng công cụ có chế độ **rate-controlled/open-loop** và đặt cùng tốc độ request mục tiêu cho cả hai phương án. Nếu mục tiêu là tìm năng lực tối đa, hãy chạy một dải mức đồng thời giống nhau và so sánh throughput, latency, lỗi ở từng mức.

## 3. Thu thập số liệu từ Nginx

### 3.1. Ghi thời gian xử lý request và thời gian upstream

Nginx có thể ghi các biến thời gian vào access log. Ví dụ sau đặt trong khối `http`:

```nginx
log_format perf
    '$time_iso8601 '
    'status=$status '
    'rt=$request_time '
    'uct=$upstream_connect_time '
    'uht=$upstream_header_time '
    'urt=$upstream_response_time '
    'cache=$upstream_cache_status';

access_log /var/log/nginx/perf_access.log perf;
```

Các biến quan trọng:

- `$request_time`: thời gian từ khi Nginx đọc byte đầu tiên của request từ client đến khi ghi log sau khi gửi xong response cho client. Chỉ số này có thể bao gồm thời gian client nhận dữ liệu.
- `$upstream_connect_time`: thời gian thiết lập kết nối tới upstream.
- `$upstream_header_time`: thời gian nhận header phản hồi từ upstream.
- `$upstream_response_time`: thời gian nhận response từ upstream.
- `$upstream_cache_status`: trạng thái cache, hữu ích khi cấu hình proxy cache.

Các biến upstream có thể chứa nhiều giá trị khi một request thử nhiều upstream hoặc có nhiều lần chuyển tiếp. Không nên mặc định mọi dòng log chỉ có một giá trị. Dấu `-` cũng có thể xuất hiện khi request không đi qua upstream hoặc biến không có giá trị trong tình huống đó.

Cách đọc nhanh:

- `request_time` cao nhưng các thời gian upstream thấp: kiểm tra kích thước response, tốc độ nhận dữ liệu của client, buffering và đường truyền giữa Nginx với client.
- `upstream_connect_time` cao: kiểm tra kết nối mạng, khả năng nhận kết nối của backend, giới hạn socket và tình trạng upstream.
- `upstream_header_time` cao: backend mất nhiều thời gian trước khi trả header; cần xem hàng đợi, xử lý ứng dụng và truy vấn phụ thuộc.
- `upstream_response_time` cao: kiểm tra thời gian backend truyền toàn bộ response, kích thước dữ liệu và tốc độ truyền giữa upstream với Nginx.

Đây là các dấu hiệu để khoanh vùng, không phải bằng chứng kết luận nguyên nhân. Hãy đối chiếu với log/metrics của backend và số liệu tài nguyên trên các máy liên quan.

### 3.2. Theo dõi kết nối bằng stub_status

Nếu Nginx được biên dịch với module `http_stub_status`, có thể bật endpoint trạng thái nội bộ:

```nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

Sau khi kiểm tra cấu hình và reload, truy cập endpoint từ máy chủ:

```bash
curl -s http://127.0.0.1:8081/nginx_status
```

Các trường thường gặp:

- **Active connections:** tổng kết nối client đang hoạt động.
- **accepts:** tổng kết nối client đã được chấp nhận kể từ khi worker khởi động.
- **handled:** tổng kết nối đã xử lý.
- **requests:** tổng request client đã phục vụ.
- **Reading:** Nginx đang đọc header request.
- **Writing:** Nginx đang gửi response.
- **Waiting:** kết nối keepalive đang chờ request tiếp theo.

Đây là các bộ đếm/trạng thái tổng quan, không thay thế access log hay metrics theo upstream. Nếu `accepts` tăng nhanh hơn `handled`, đó là dấu hiệu đáng kiểm tra về giới hạn tài nguyên/kết nối; cần đối chiếu log lỗi và cấu hình thực tế trước khi kết luận. Không công khai endpoint trạng thái này ra Internet.

### 3.3. Đo tài nguyên ở cả proxy và backend

Trong mỗi lượt đo, ghi nhận tối thiểu CPU và RAM của Nginx, backend và máy tạo tải. Khi cần chẩn đoán sâu hơn, theo dõi thêm network throughput, số file descriptor, số kết nối, disk I/O, context switch và giới hạn container.

Không nên chỉ đo CPU của Nginx: một thay đổi proxy có thể làm giảm tải ở Nginx nhưng chuyển nút thắt sang backend, hoặc ngược lại. Máy tạo tải cũng có thể đạt giới hạn CPU/network trước máy chủ; khi đó RPS đo được không phản ánh năng lực thật của Nginx.

## 4. Quy trình đo trước và sau thay đổi

Thực hiện theo trình tự nhất quán để có thể lặp lại:

1. **Xác định câu hỏi và tiêu chí.** Ghi rõ cấu hình cần thử, chỉ số chính, chỉ số bảo vệ và ngưỡng chấp nhận.
2. **Chụp trạng thái ban đầu.** Ghi phiên bản Nginx, backend, cấu hình liên quan, tài nguyên máy và trạng thái cache. Có thể dùng `nginx -V` để ghi thông tin build; lưu cấu hình hiệu lực từ `nginx -T` ở nơi an toàn nếu cần đối chiếu, vì output có thể chứa thông tin nhạy cảm.
3. **Chuẩn bị workload cố định.** Dùng cùng danh sách endpoint, dữ liệu, request mix, số kết nối hoặc tốc độ request mục tiêu và máy tạo tải.
4. **Warm-up.** Chạy một khoảng thời gian giống nhau để hệ thống ổn định. Với cache warm, phải làm nóng bằng cùng tập request.
5. **Đo baseline.** Chạy nhiều lượt có cùng tham số; ghi RPS, p50/p95/p99, lỗi, thời gian upstream và tài nguyên.
6. **Áp dụng đúng thay đổi cần thử.** Kiểm tra cú pháp bằng `nginx -t`; chỉ reload khi cấu hình hợp lệ. Xác nhận Nginx đã nạp cấu hình dự kiến.
7. **Lặp lại warm-up và phép đo.** Dùng lại chính workload, thời lượng, công cụ và cách thu thập số liệu của baseline.
8. **Lặp nhiều lần.** Nên có ít nhất 3–5 lượt đo khi điều kiện cho phép. So sánh median và độ phân tán; nếu các lượt dao động lớn, cần tìm nguyên nhân trước khi kết luận. Có thể xen kẽ baseline/candidate/baseline để phát hiện tải nền hoặc môi trường thay đổi theo thời gian.
9. **Đánh giá tất cả chỉ số.** Không chấp nhận mức tăng throughput nếu lỗi, p95/p99 hoặc tài nguyên vượt ngưỡng đã đặt.
10. **Lưu bằng chứng và quyết định.** Lưu tham số chạy, thời điểm, cấu hình, log, metrics và kết luận. Chỉ giữ thay đổi khi lợi ích lặp lại được và không vi phạm tiêu chí bảo vệ.

Không chạy benchmark gây tải lớn trên production nếu chưa có kế hoạch và giới hạn an toàn. Ưu tiên môi trường staging có cấu hình gần production; nếu phải đo production, dùng tải kiểm soát, thời gian đã thống nhất và theo dõi khả năng ảnh hưởng người dùng.

### Ví dụ lệnh đo

Một phép đo nhanh bằng `curl` có thể giúp kiểm tra một request cụ thể:

```bash
curl -sS -o /dev/null \
  -w 'code=%{http_code} connect=%{time_connect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  http://127.0.0.1:8080/
```

Lệnh này hữu ích để kiểm tra kết nối, thời gian nhận byte đầu tiên và tổng thời gian của một request. Nó **không phải benchmark tải**: một request đơn lẻ dễ bị ảnh hưởng bởi cache, scheduler, mạng và trạng thái tức thời.

Có thể dùng `wrk` cho bài thử HTTP tải đồng thời:

```bash
wrk -t4 -c100 -d60s --latency http://127.0.0.1:8080/
```

Trong ví dụ, `-t4` dùng 4 thread tạo tải, `-c100` giữ 100 kết nối đồng thời và `-d60s` chạy trong 60 giây. `--latency` hiển thị phân bố latency. Khi so sánh, giữ nguyên phiên bản công cụ và toàn bộ tham số. Nên đặt máy tạo tải tách khỏi máy Nginx; nếu chạy cùng máy, CPU của hai bên có thể cạnh tranh và làm sai lệch kết quả.

Với HTTPS, WebSocket hoặc gRPC, phải dùng workload phản ánh đúng giao thức và vòng đời kết nối. Một bài thử HTTP ngắn bằng `wrk` không đại diện đầy đủ cho handshake TLS, kết nối WebSocket dài hạn hay luồng gRPC. Với TLS, phân biệt bài thử nhiều kết nối mới với bài thử tái sử dụng keepalive/session; với WebSocket/gRPC, đo thêm thời gian thiết lập, số kết nối sống, độ trễ message và tỷ lệ ngắt kết nối.

## 5. Phân tích kết quả

### 5.1. Tính mức thay đổi

Với chỉ số dạng “càng cao càng tốt”, như successful RPS:

```text
Mức thay đổi (%) = (Sau - Trước) / Trước × 100
```

Với latency, giá trị giảm thường là tốt. Có thể tính tỷ lệ giảm:

```text
Mức giảm latency (%) = (Trước - Sau) / Trước × 100
```

Đối với tỷ lệ lỗi, nên báo cả tỷ lệ trước/sau và chênh lệch theo **điểm phần trăm**. Ví dụ, tăng từ 0,2% lên 1,2% là tăng 1 điểm phần trăm, không phải tăng 1%.

### 5.2. Ví dụ đọc một kết quả benchmark

Giả sử hai phương án được đo bằng cùng workload và cùng môi trường:

| Chỉ số | Baseline | Sau thay đổi | Nhận xét |
|---|---:|---:|---|
| Successful RPS | 1.800 | 2.100 | Tăng khoảng 16,7% |
| p95 latency | 240 ms | 190 ms | Giảm khoảng 20,8% |
| HTTP 5xx | 0,1% | 1,4% | Tăng 1,3 điểm phần trăm |
| CPU Nginx | 68% | 94% | Gần mức bão hòa hơn |

Không thể kết luận phương án mới tốt hơn chỉ vì RPS tăng và p95 giảm. Tỷ lệ 5xx đã tăng đáng kể, trong khi CPU Nginx gần bão hòa. Cần phân tích log, thời gian upstream và tài nguyên backend để tìm nguyên nhân. Nếu tiêu chí ban đầu yêu cầu không tăng lỗi, phương án này chưa đạt.

### 5.3. Đọc các mẫu kết quả thường gặp

- **RPS tăng, p95/p99 ổn định hoặc giảm, lỗi không tăng:** dấu hiệu tích cực; vẫn cần xác nhận qua nhiều lượt và kiểm tra tài nguyên.
- **RPS tăng nhưng p99 và 5xx tăng:** có thể hệ thống đang bị quá tải hoặc một nhóm request bị chậm; không xem đây là cải thiện an toàn.
- **p50 giảm nhưng p95/p99 không đổi:** request thông thường có thể nhanh hơn, nhưng nhóm request chậm vẫn còn; cần xem phân bố endpoint và upstream.
- **Nginx nhanh hơn nhưng upstream chậm hơn:** proxy có thể đã giảm thời gian xử lý của mình nhưng backend trở thành nút thắt.
- **CPU thấp hơn nhưng latency tăng:** kiểm tra việc giới hạn tốc độ, chờ I/O, network, backend hoặc workload có bị thay đổi không.
- **Cache hit tăng nhưng latency không giảm:** kiểm tra response size, cache key, disk I/O, thời gian client nhận dữ liệu và liệu request có thực sự được trả từ cache hay không.
- **Kết quả giữa các lượt dao động lớn:** phép đo chưa đủ ổn định; kiểm tra tải nền, cache state, máy tạo tải, mạng và backend trước khi kết luận.

## 6. Các lỗi thường làm phép đo mất giá trị

1. **So sánh khác tải:** một lượt có ít kết nối hoặc request nhẹ hơn sẽ dễ cho kết quả đẹp hơn.
2. **Không warm-up đồng nhất:** lần đầu có chi phí khởi tạo, cache miss hoặc thiết lập TLS khác các lần sau.
3. **Chỉ báo cáo average:** trung bình có thể che khuất p95/p99 rất xấu.
4. **Bỏ qua lỗi:** request thất bại nhanh có thể làm latency trung bình trông thấp hơn dù trải nghiệm thực tế tệ hơn.
5. **Đo từ máy tạo tải đã bão hòa:** CPU hoặc mạng client đạt giới hạn khiến kết quả không còn phản ánh máy chủ.
6. **Thay đổi nhiều cấu hình cùng lúc:** không xác định được thay đổi nào tạo ra khác biệt.
7. **Chỉ đo Nginx:** bỏ qua backend, mạng và tài nguyên hệ thống.
8. **Đọc một lần rồi kết luận:** biến động ngẫu nhiên có thể lớn hơn mức cải thiện thực tế.
9. **Để log/metrics thay đổi giữa các lượt:** cách ghi log, sampling hoặc hệ thống giám sát cũng tiêu thụ tài nguyên; cần giữ nhất quán và ghi nhận rõ nếu chính việc đo thay đổi.
10. **Nhầm kiểm tra cú pháp với kiểm tra hiệu năng:** `nginx -t` chỉ xác nhận cấu hình hợp lệ về cú pháp/ngữ cảnh, không thay thế benchmark.

## 7. Bài thực hành: đánh giá một thay đổi reverse proxy

**Tình huống:** Nginx chuyển tiếp request đến một backend HTTP. Nhóm vận hành muốn đánh giá việc bật upstream keepalive có giúp giảm thời gian xử lý khi có nhiều request hay không.

**Thực hiện:**

1. Chuẩn bị một endpoint backend ổn định, có response và dữ liệu giống nhau trong suốt bài thử.
2. Ghi lại cấu hình Nginx, phiên bản, số worker, tài nguyên máy và tình trạng backend.
3. Tạo workload có tỷ lệ request giống thực tế; cố định số thread, kết nối, thời gian chạy và chế độ HTTP.
4. Đo baseline khi chưa bật upstream keepalive. Ghi successful RPS, p50/p95/p99, 5xx, `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`, CPU và số kết nối backend.
5. Bật keepalive theo cấu hình dự kiến, kiểm tra `nginx -t`, reload và xác nhận cấu hình đã được nạp.
6. Warm-up và chạy lại đúng workload. Lặp nhiều lượt; không đổi backend hoặc tham số máy tạo tải.
7. So sánh median và độ phân tán của các lượt. Kiểm tra xem thời gian kết nối upstream có giảm không, nhưng đồng thời theo dõi số kết nối tồn tại, CPU, latency đuôi và tỷ lệ lỗi.
8. Viết kết luận theo tiêu chí đã đặt: có cải thiện hay không, chỉ số nào thay đổi, có đánh đổi nào và dữ liệu nào hỗ trợ kết luận.

**Câu hỏi tự kiểm tra:**

- Vì sao phải giữ cùng trạng thái cache khi so sánh hai cấu hình proxy cache?
- Nếu RPS tăng nhưng p99 và tỷ lệ 5xx cùng tăng, có thể kết luận thay đổi thành công không? Vì sao?
- `$upstream_connect_time` và `$upstream_header_time` giúp phân biệt những giai đoạn nào?
- Vì sao một bài đo bằng một request `curl` không thể thay thế bài benchmark tải?
- Nếu cùng số kết nối đồng thời nhưng latency thay đổi, tốc độ request đầu vào của công cụ closed-loop có nhất thiết giống nhau không?

## 8. Kết luận

Đánh giá hiệu năng Nginx là một phép so sánh có kiểm soát, không phải cuộc thi tìm một con số RPS cao nhất. Hãy xác định giả thuyết, giữ ổn định workload và môi trường, thu thập đồng thời latency, throughput, lỗi, thời gian upstream và tài nguyên, rồi lặp lại phép đo. Chỉ coi một thay đổi là cải thiện khi kết quả có thể tái lập và đáp ứng các tiêu chí chất lượng đã đặt ra.

Nguyên tắc cốt lõi: **cùng điều kiện, cùng cách đo, nhiều lần lặp và đánh giá nhiều chỉ số**. Khi làm được điều đó, quyết định tinh chỉnh Nginx sẽ dựa trên bằng chứng thay vì phỏng đoán.
