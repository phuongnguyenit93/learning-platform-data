# So sánh tải nhỏ, tải lớn và nhiều yêu cầu ngắn giữa các phiên bản HTTP

Khi chọn HTTP/1.1, HTTP/2 hay HTTP/3, câu hỏi hữu ích không chỉ là “phiên bản nào nhanh hơn?” mà còn là **nhanh hơn với loại tải nào, trên kết nối và mạng ra sao?** Một phản hồi JSON 2 KiB, một tệp 50 MiB và 50 lệnh gọi API trả về vài trăm byte tạo áp lực rất khác nhau lên đường truyền. Bài học thuộc chương **Hiệu năng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, giúp hiểu hành trình request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, rồi vận dụng hiểu biết đó để đánh giá hiệu năng client–server.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chi phí thiết lập kết nối, độ trễ mạng, thời gian xử lý, truyền header và truyền body.
2. Giải thích vì sao HTTP/1.0, HTTP/1.1, HTTP/2 và HTTP/3 có kết quả khác nhau với **một tải nhỏ**, **một tải lớn** và **nhiều request ngắn**.
3. Nhận diện head-of-line blocking (HOL), multiplexing, nén header, giới hạn băng thông và ảnh hưởng của mất gói.
4. Thiết kế phép đo công bằng, đọc kết quả đo và lựa chọn hướng tối ưu phù hợp tình huống.

## 1. Đặt đúng câu hỏi hiệu năng

Một yêu cầu HTTP có thể trải qua các bước: phân giải DNS → tạo hoặc tái sử dụng kết nối → bảo mật kết nối (nếu dùng HTTPS) → gửi request → server xử lý → truyền response → client nhận đủ body. Các bước có thể trùng lặp hoặc diễn ra đồng thời khi nhiều request dùng chung kết nối.

Các đại lượng thường gặp:

| Đại lượng | Ý nghĩa | Khi nào đáng chú ý? |
| --- | --- | --- |
| **RTT** (round-trip time) | Thời gian tín hiệu đi đến bên kia rồi quay lại | Kết nối mới, request có body nhỏ, mạng xa |
| **TTFB** (time to first byte) | Từ lúc bắt đầu đo đến khi nhận byte phản hồi đầu tiên; tùy công cụ có thể gồm DNS, kết nối, TLS | Tải nhỏ và độ trễ xử lý server |
| **Thời gian tải hoàn tất** | Đến khi nhận đủ response body | Tải lớn và nhiều request đồng thời |
| **Thông lượng** | Số byte dữ liệu hữu ích nhận được trên một đơn vị thời gian | Tải lớn |
| **p50/p95** | Phân vị trung vị và phân vị 95 của thời gian đo | Độ ổn định, đặc biệt trên mạng di động hoặc có mất gói |
| **Số kết nối / số request đang chờ** | Mức độ sử dụng và xếp hàng trên client–server | Nhiều request ngắn |

Để suy luận nhanh, có thể dùng mô hình gần đúng:

```text
Thời gian hoàn tất ≈ thời gian thiết lập cần thiết
                    + thời gian chờ request/response (phụ thuộc RTT)
                    + thời gian server xử lý
                    + kích thước dữ liệu / thông lượng hữu ích
                    + chi phí xếp hàng, truyền lại, xử lý giao thức
```

Đây là **mô hình tư duy**, không phải công thức cộng chính xác cho mọi request. Khi tải đồng thời, các bước truyền và xử lý có thể chồng lên nhau; khi mạng nghẽn hoặc mất gói, thông lượng hữu ích cũng thay đổi.

### Tải nhỏ, tải lớn và nhiều yêu cầu ngắn khác nhau thế nào?

- **Một tải nhỏ:** ví dụ `GET /api/profile` trả về JSON 2 KiB. Số byte body ít, nên RTT, handshake, thời gian chờ và xử lý server thường chi phối.
- **Một tải lớn:** ví dụ tải một tệp 50 MiB. Thời gian truyền body, băng thông, kiểm soát tắc nghẽn và mất gói thường quan trọng hơn vài trăm byte header.
- **Nhiều yêu cầu ngắn:** ví dụ trang web cần 40 tài nguyên hoặc 40 API response, mỗi response 1 KiB. Tổng dữ liệu không lớn nhưng cách các request được **xếp hàng hay truyền đồng thời** trở thành yếu tố quyết định.

Không nên gộp “40 request × 1 KiB” thành “một request 40 KiB”: tổng byte gần nhau nhưng cách HTTP tổ chức request trên kết nối khác nhau đáng kể.

## 2. Cơ chế của từng phiên bản HTTP

| Phiên bản | Kết nối và cách xử lý request | Nén header | Giới hạn hiệu năng cần nhớ |
| --- | --- | --- | --- |
| **HTTP/1.0** | Thông thường tạo kết nối TCP mới cho từng request; có triển khai mở rộng `Keep-Alive` | Không có nén header ở tầng HTTP | Nhiều chi phí kết nối khi lặp nhiều request |
| **HTTP/1.1** | Kết nối TCP được giữ lại mặc định; có thể gửi các request tiếp theo trên cùng kết nối | Không có nén header ở tầng HTTP | Thực tế thường mỗi kết nối chỉ có một response đang xử lý theo thứ tự; pipelining có trong đặc tả nhưng ít được client/browser dùng |
| **HTTP/2** | Nhiều **stream** HTTP đồng thời trên cùng kết nối TCP; dùng frame nhị phân | **HPACK** | Mất gói TCP có thể chặn tiến độ của mọi stream trên kết nối (TCP-level HOL) |
| **HTTP/3** | Nhiều stream HTTP trên **QUIC qua UDP**, mỗi stream có thứ tự byte riêng; QUIC tích hợp TLS 1.3 | **QPACK** | Mất gói ở một stream không buộc stream khác chờ byte bị mất, nhưng các stream vẫn chia sẻ băng thông và điều khiển tắc nghẽn |

**HTTP vẫn giữ chung ngữ nghĩa** như `GET`, `POST`, `200`, `404`, cache header và nội dung response. HTTP/2 và HTTP/3 chủ yếu thay cách đóng gói và truyền thông điệp. Chuyển phiên bản giao thức không tự sửa một API chậm do truy vấn cơ sở dữ liệu, cũng không tự làm body nhỏ lại.

### HTTP/1.0 và HTTP/1.1: giảm chi phí mở kết nối

Ở HTTP/1.0 điển hình, client mở TCP, gửi một request, nhận response rồi đóng. Nếu thực hiện nhiều lần, client phải trả thêm chi phí handshake TCP và, với HTTPS, thêm chi phí bảo mật cho kết nối mới. Một số hệ thống HTTP/1.0 dùng tiện ích `Keep-Alive`, vì vậy không nên khẳng định mọi kết nối HTTP/1.0 đều đóng ngay.

HTTP/1.1 mặc định sử dụng **persistent connection**. Nhiều request có thể nối tiếp trên một kết nối đã mở; browser còn có thể mở một nhóm kết nối song song đến cùng origin để giảm thời gian chờ. Tuy nhiên, với cách dùng HTTP/1.1 thông thường, response trên mỗi kết nối vẫn nối tiếp nhau. **Pipelining** cho phép gửi nhiều request trước khi nhận response, nhưng thứ tự response và các vấn đề tương thích khiến nó hiếm được browser triển khai trong thực tế.

### HTTP/2: multiplexing trên một kết nối TCP

HTTP/2 chia request và response thành frame, gắn vào các stream khác nhau. Client có thể gửi nhiều request trước khi response đầu tiên hoàn tất; server có thể xen kẽ frame của nhiều response. Vì thế, một request chậm không nhất thiết cản việc server gửi frame của request khác ở **tầng HTTP**.

```text
HTTP/1.1: một kết nối (minh họa sử dụng tuần tự)
thời gian →  [request A → response A][request B → response B][request C → response C]

HTTP/2: một kết nối TCP, nhiều stream HTTP
thời gian →  [A1][B1][C1][A2][C2][B2][A3]...
             └── A ──┘     └── B ──┘     └── C ──┘
```

Điểm còn lại: **TCP phân phối một luồng byte theo thứ tự**. Khi mất một đoạn TCP, dữ liệu đến sau đoạn mất chưa được chuyển lên tầng HTTP, kể cả khi dữ liệu đó thuộc stream khác. Đây là **TCP head-of-line blocking**. HPACK giảm số byte header phải truyền, đặc biệt khi nhiều request có header lặp lại như cookie và tên trường.

### HTTP/3: nhiều stream QUIC độc lập ở mức vận chuyển

HTTP/3 giữ cơ chế stream đồng thời, nhưng chạy trên QUIC thay cho TCP. QUIC có cơ chế phát hiện mất gói, truyền lại và điều khiển tắc nghẽn của riêng nó; byte bị thiếu trong một QUIC stream không tự động chặn các stream còn lại. QPACK được thiết kế để nén header phù hợp với cách truyền nhiều stream của QUIC.

QUIC kết hợp bắt tay bảo mật TLS 1.3 vào quá trình thiết lập kết nối, thường có thể hoàn tất bắt tay ban đầu trong **1 RTT**. Trong các điều kiện được hỗ trợ, kết nối **nối lại** có thể gửi dữ liệu sớm bằng 0-RTT; đây không phải tốc độ mặc định của kết nối lần đầu. Dữ liệu 0-RTT có nguy cơ bị phát lại, nên chỉ phù hợp với hoạt động mà client/server cho phép an toàn.

HTTP/3 thường hữu ích khi có nhiều stream và mạng bị mất gói, nhưng **không bảo đảm luôn nhanh hơn HTTP/2**. Một tệp đơn lẻ vẫn có thể chậm vì mất gói ngay trong stream của nó; các stream vẫn chia sẻ dung lượng đường truyền, giới hạn luồng, CPU và cơ chế tắc nghẽn. Nếu UDP/QUIC bị mạng trung gian chặn hoặc server không hỗ trợ, client cần dùng phiên bản khác.

> **Phân biệt hai kiểu HOL:** HTTP/1.1 có thể phải đợi response trước trên **một kết nối**; HTTP/2 giải quyết việc xếp hàng đó bằng multiplexing, nhưng vẫn chịu HOL ở **tầng TCP khi mất gói**. HTTP/3 giảm HOL giữa các **QUIC stream**; mất gói vẫn làm chậm dữ liệu thuộc chính stream đó.

## 3. So sánh theo loại tải

### 3.1. Một response nhỏ: độ trễ thường quan trọng hơn thông lượng

Giả sử client cần lấy `GET /api/profile` với body 2 KiB.

- **Kết nối mới:** bắt tay TCP/TLS hoặc QUIC có thể lớn hơn nhiều lần thời gian truyền 2 KiB. HTTP/1.0 nếu tạo kết nối mới cho từng request sẽ bất lợi khi gọi lặp lại. HTTP/1.1 và HTTP/2 dùng HTTPS đều cần thiết lập kết nối trước khi gửi dữ liệu ứng dụng; HTTP/3 có thể giảm một số vòng trao đổi trong điều kiện phù hợp.
- **Kết nối đã ấm:** nếu HTTP/1.1, HTTP/2 và HTTP/3 đều có kết nối sẵn, một request nhỏ và đơn lẻ có thể chênh lệch rất ít. Multiplexing không đem lại nhiều lợi ích khi không có request khác đang cạnh tranh.
- **Header lớn so với body:** nén header HPACK/QPACK có thể giảm số byte phải gửi trong nhiều request lặp lại, nhưng không nhất thiết giảm đáng kể thời gian của chỉ một request. Dynamic table cần trạng thái kết nối để phát huy hiệu quả.

Một request 2 KiB vẫn có thể mất 600 ms nếu server xử lý 500 ms. Trước khi đổi giao thức, hãy tách thời gian server xử lý, RTT và thời gian kết nối khỏi TTFB.

### 3.2. Một response lớn: băng thông và mất gói thường chi phối

Giả sử client tải một tệp 50 MiB qua cùng đường truyền. Với **băng thông hữu ích lý tưởng 40 Mb/s**, chỉ riêng phần truyền body đã cần xấp xỉ:

```text
50 MiB × 8 / 40 Mb/s
≈ 10,5 giây, chưa gồm handshake, header, xử lý và truyền lại.
```

Tối ưu vài chục mili-giây handshake sẽ ít nổi bật hơn so với giảm dung lượng tệp, nén nội dung phù hợp, cache, dùng CDN gần người dùng hay khắc phục nghẽn băng thông. HTTP/2 và HTTP/3 không tự chia **một response** thành nhiều HTTP stream song song; một lần tải đơn lẻ vẫn có thể bị giới hạn bởi thông lượng trên đường truyền.

Một số khác biệt cần chú ý:

- HTTP/1.1 trên kết nối bền vững đã có thể truyền tuần tự một body lớn hiệu quả.
- HTTP/2 đặt body vào các frame trên một TCP stream; khi truyền cùng lúc với các request khác, TCP-level HOL và việc phân bổ tài nguyên có thể ảnh hưởng các response nhỏ.
- HTTP/3 có thể duy trì tiến độ của **các stream khác** khi stream tải lớn mất gói; bản thân stream tải lớn vẫn phải chờ dữ liệu thiếu trong thứ tự byte của nó.
- Tùy môi trường, TCP hoặc QUIC có thể đạt thông lượng khác nhau vì cấu hình congestion control, CPU, mức độ hỗ trợ từ hệ điều hành/mạng và server. Chỉ benchmark mới kết luận được trường hợp cụ thể.

**Lưu ý về nén:** HPACK/QPACK nén **header**, không nén body 50 MiB. `Content-Encoding: gzip` hoặc `br` (khi phù hợp với loại nội dung) là cơ chế nén body tách biệt và có thể dùng với nhiều phiên bản HTTP. File vốn đã nén như JPEG/MP4 thường không giảm đáng kể khi nén lại.

### 3.3. Nhiều request ngắn: xếp hàng và multiplexing thường quyết định

Giả sử một trang gửi **48 request**, mỗi response 1 KiB, với mạng có **RTT 70 ms**. Chỉ để minh họa riêng chi phí chờ mạng, giả định các response sẵn sàng ngay sau một lượt RTT, không nghẽn băng thông, không mất gói và không tính handshake:

- Với HTTP/1.1, nếu browser dùng 6 kết nối và mỗi kết nối xử lý một request tại một thời điểm, 48 request thành khoảng **8 lượt**. Thành phần chờ theo lượt xấp xỉ `8 × 70 = 560 ms`.
- Với HTTP/2, nếu giới hạn đồng thời của server cho phép 48 stream và server xử lý kịp, nhiều request có thể cùng nằm trong **một lượt** trao đổi ban đầu, thay vì tuần tự qua 8 lượt. HTTP/3 có cơ hội tương tự, và có thể có thêm lợi thế khi mất gói.

Con số trên **không phải dự báo thời gian thực tế**: server có thể xử lý lâu, browser có quy tắc ưu tiên tài nguyên, TCP/QUIC có giới hạn lưu lượng ban đầu, HTTP/2 có `SETTINGS_MAX_CONCURRENT_STREAMS`, còn mạng chia sẻ băng thông. Mục đích của ví dụ là thấy *số lượt chờ* có thể lớn hơn *tổng số byte*.

Một luồng xử lý minh họa:

```mermaid
flowchart LR
    A[48 request nhỏ] --> B{Phiên bản và kết nối}
    B --> C[HTTP/1.1: phân vào các kết nối TCP]
    B --> D[HTTP/2: nhiều stream trên TCP]
    B --> E[HTTP/3: nhiều stream trên QUIC]
    C --> F[Xếp hàng theo từng kết nối]
    D --> G[Xen kẽ frame, có HOL khi TCP mất gói]
    E --> H[Stream độc lập khi mất gói]
```

Trong trang web thực tế, browser có thể dùng cache, gộp hoặc trì hoãn request, thay đổi độ ưu tiên ảnh, CSS và JavaScript. Vì thế, phép so sánh cần ghi rõ có cache hay không, và đo cả tốc độ hoàn thành nhóm request lẫn các chỉ số trải nghiệm như LCP khi liên quan.

### Bảng dự đoán định tính

| Tải / điều kiện | HTTP/1.0 | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- | --- |
| **Một tải nhỏ, kết nối mới** | Bất lợi nếu phải mở kết nối nhiều lần | Chi phí TCP + TLS khi dùng HTTPS | Chi phí TCP + TLS; multiplexing chưa phát huy nhiều | Có thể cải thiện kết nối, tùy QUIC, trạng thái nối lại và đường mạng |
| **Một tải nhỏ, kết nối sẵn** | Phụ thuộc việc triển khai keep-alive | Thường cạnh tranh tốt | Thường tốt; header có thể nhỏ hơn | Thường tốt; không chắc vượt HTTP/2 |
| **Một body lớn** | Có thể đạt băng thông tốt trên một kết nối | Có thể đạt băng thông tốt | Thường tương đương khi đường truyền quyết định | Có thể tốt hoặc kém hơn tùy QUIC, CPU, mạng |
| **Nhiều request ngắn, mạng ổn định** | Tốn chi phí kết nối nếu đóng liên tục | Bị giới hạn bởi số kết nối và xếp hàng | Thường thuận lợi nhờ multiplexing và HPACK | Thường thuận lợi nhờ multiplexing và QPACK |
| **Nhiều request đồng thời, có mất gói** | Tùy số kết nối và cách mở lại | Mỗi kết nối TCP có thể bị chặn riêng | Các stream chung TCP dễ bị TCP HOL | Thường giữ được tiến độ giữa các stream tốt hơn |

Các ô “thường” và “có thể” là **kỳ vọng theo cơ chế**, không phải bảng xếp hạng tuyệt đối. Kết quả phụ thuộc cùng origin, hạ tầng server/CDN, mạng, kết nối mới hay tái sử dụng và cấu hình client.

## 4. Những biến số dễ làm so sánh sai

### 4.1. Kết nối lạnh và kết nối ấm

Lần truy cập đầu có thể bao gồm DNS, bắt tay mạng, TLS, chọn HTTP qua ALPN và việc phát hiện hỗ trợ HTTP/3 (chẳng hạn thông qua `Alt-Svc`). Lần truy cập tiếp theo có thể tái sử dụng kết nối, thông tin DNS, session và trạng thái nén header. Hãy đo **hai nhóm riêng**: cold connection và warm connection. Đừng lấy một lượt HTTP/1.1 cold so với HTTP/3 warm rồi quy toàn bộ khác biệt cho phiên bản.

HTTP/3 hỗ trợ 0-RTT trong trường hợp nối lại thỏa điều kiện; 0-RTT không bảo đảm luôn được dùng, và cần lưu ý tính an toàn trước replay với thao tác thay đổi trạng thái.

### 4.2. Mất gói, RTT và giới hạn cửa sổ truyền

Mạng cáp quang gần server với RTT 5 ms và ít mất gói khác mạng di động RTT 100 ms có mất gói. Multiplexing tiết kiệm lượt chờ hơn khi RTT cao; sự khác biệt TCP HOL và QUIC stream rõ hơn khi nhiều stream có mất gói. Với một tệp rất lớn, congestion window, giới hạn lưu lượng và băng thông lại chi phối.

### 4.3. Cache, nén, redirect và nội dung phản hồi

`200 OK` với body 50 MiB khác `304 Not Modified` không có body. `301/302/307/308` có thể tạo thêm vòng request; `Content-Encoding`, `Accept-Encoding`, `Range` và `206 Partial Content` làm lượng byte khác nhau. Cache browser, reverse proxy và CDN cũng thay đổi TTFB. Cần kiểm tra **status code, Content-Length/bytes thực nhận, Content-Encoding, cache hit/miss và redirect chain** trước khi so sánh các con số.

### 4.4. Số kết nối và giới hạn phía server

HTTP/2 và HTTP/3 có nhiều stream đồng thời nhưng không có nghĩa là không giới hạn. Cấu hình số stream tối đa, flow control, giới hạn CPU, thread pool, database pool và mức độ ưu tiên tài nguyên đều có thể làm request đợi. HTTP/1.1 có thể sử dụng nhiều TCP connection nên không phải lúc nào cũng thua một kết nối HTTP/2 đang bị nghẽn.

### 4.5. Phiên bản thực sự đã thương lượng

Yêu cầu HTTP/2 hoặc HTTP/3 từ công cụ không bảo đảm server sẽ chấp nhận. Browser thường chọn phiên bản dựa trên TLS/ALPN, thông tin hỗ trợ HTTP/3, chính sách mạng và cơ chế fallback. Luôn **xác minh protocol thực tế**, thay vì tin vào flag cấu hình. Ở triển khai web phổ biến, HTTP/2 thường chạy qua TLS; HTTP/3 sử dụng QUIC với TLS 1.3. Không nên nhầm tên `h2`, `h3` và `http/1.1` trong công cụ quan sát.

## 5. Thực hành đo và so sánh

### Bước 1: Tạo ba workload kiểm soát được

Trên cùng một server/origin hỗ trợ các phiên bản muốn đo, chuẩn bị:

| Workload | Ví dụ endpoint thử nghiệm | Kiểm soát |
| --- | --- | --- |
| Một tải nhỏ | `GET /bench/small` | Body JSON cố định khoảng 2 KiB |
| Một tải lớn | `GET /bench/large` | Tệp cố định khoảng 20–50 MiB; biết rõ có nén hay không |
| Nhiều request ngắn | `GET /bench/item/{id}` với 40–50 `id` | Mỗi response khoảng 1 KiB; server xử lý tương đương |

Các URL là **ví dụ cần tự triển khai**, không phải endpoint công khai có sẵn. Tốt nhất dùng cùng máy chủ, chứng chỉ, định tuyến, vị trí địa lý và logic xử lý. Nếu dùng CDN, xác minh các phiên bản thật sự đi tới cùng điểm phục vụ và cùng trạng thái cache.

### Bước 2: Kiểm tra phiên bản và timing bằng curl

Trên Linux/macOS, thay URL bằng endpoint thử nghiệm của bạn:

```bash
curl -V  # kiểm tra bản curl và các giao thức được hỗ trợ

curl --http1.1 -sS -o /dev/null \
  -w 'protocol=%{http_version} ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://your-test-host.example/bench/small'

curl --http2 -sS -o /dev/null \
  -w 'protocol=%{http_version} ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://your-test-host.example/bench/small'

curl --http3-only -sS -o /dev/null \
  -w 'protocol=%{http_version} ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://your-test-host.example/bench/small'
```

Trên Windows PowerShell, gọi `curl.exe` và thay `/dev/null` bằng `NUL`. Tính năng HTTP/2, HTTP/3 tùy bản build của curl; nếu `--http3-only` lỗi, hãy kiểm tra client, server và đường UDP/QUIC. `--http2` có thể thương lượng xuống HTTP/1.1 nếu server không hỗ trợ; cột `protocol` mới là kết quả thực tế. `time_starttransfer` và `time_total` được tính từ đầu phép đo, vì vậy không được xem `time_starttransfer` là riêng thời gian xử lý server.

Lặp lại với tệp lớn; thử cả **kết nối mới** và **tái sử dụng kết nối**, thực hiện nhiều lần và ghi p50/p95. Mỗi lần chạy chương trình `curl` mới thường không tái sử dụng kết nối của lần chạy trước; nếu muốn đo warm connection, cần công cụ/bài test giữ client và connection pool sống xuyên suốt các request.

### Bước 3: Quan sát 40–50 request ngắn trong browser

Mở Developer Tools → **Network**, bật cột **Protocol**, xem Waterfall và **Timing**. Dùng cùng một origin và tắt cache khi muốn đo đường truyền thuần túy. Có thể chạy ví dụ sau trong Console với trang chứa endpoint thử nghiệm tương ứng:

```javascript
const urls = Array.from({ length: 40 }, (_, i) => `/bench/item/${i}`);
const started = performance.now();

await Promise.all(urls.map(async (url) => {
  const response = await fetch(url, { cache: 'no-store' });
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  await response.arrayBuffer(); // đợi nhận đủ body
}));

console.log(`Hoàn tất 40 request: ${(performance.now() - started).toFixed(1)} ms`);
```

Tổng thời gian trên bao gồm cả chi phí chạy JavaScript và xếp lịch của browser; dùng nó để bổ sung cho Waterfall, không thay thế phân tích Timing từng request. `Promise.all` tạo cơ hội chạy đồng thời nhưng không ép browser dùng HTTP/2 hoặc HTTP/3. Khi thực hành nhiều phiên bản, hãy cấu hình server/địa chỉ thử nghiệm tương ứng rồi **kiểm tra Protocol trên từng request**.

### Bước 4: Lập bảng đo có kiểm soát

Ghi tối thiểu các cột sau cho mỗi workload và phiên bản:

| Cột ghi nhận | Ví dụ/ý nghĩa |
| --- | --- |
| `workload`, `protocol` | `40-small`, `h2` thực tế |
| `RTT`, `loss`, `bandwidth` | Điều kiện mạng hoặc profile giới hạn mạng |
| `cold/warm`, `connection count` | Trạng thái và số kết nối quan sát được |
| `status`, `body bytes`, `encoding`, `cache` | Đảm bảo các response tương đương |
| `TTFB p50/p95` | Độ trễ đến byte đầu |
| `total p50/p95`, `throughput` | Độ trễ hoàn tất và thông lượng |
| `server processing time` (nếu có) | Tách bottleneck của ứng dụng khỏi mạng |

Chạy nhiều lượt và giữ nhất quán: cùng thiết bị, server, payload, tải nền, điều kiện cache. Thử ít nhất hai profile mạng (RTT thấp/ít mất gói và RTT cao/có mất gói). Kết luận từ phân phối kết quả thay vì từ một lần đo nhanh nhất.

## 6. Ví dụ phân tích kết quả

Giả sử bạn đo một ứng dụng bán hàng và thấy tình huống sau (các giá trị chỉ **minh họa**, không phải benchmark chuẩn):

| Phép thử | HTTP/1.1 | HTTP/2 | HTTP/3 | Cách đọc |
| --- | ---: | ---: | ---: | --- |
| JSON 2 KiB, kết nối ấm, p50 | 85 ms | 82 ms | 84 ms | Khác biệt nhỏ; xem RTT và xử lý server |
| Tệp 50 MiB, kết nối ấm | 11,2 s | 11,0 s | 11,3 s | Băng thông chi phối; không có người thắng tuyệt đối |
| 48 JSON 1 KiB, hoàn tất toàn nhóm | 780 ms | 230 ms | 220 ms | Multiplexing giảm xếp hàng đáng kể |
| 48 JSON 1 KiB, mạng có mất gói, p95 | 1.400 ms | 1.000 ms | 650 ms | QUIC stream isolation có thể giúp ở mạng này |

Trong ví dụ, việc chuyển sang HTTP/2 hoặc HTTP/3 đáng thử cho giao diện gửi nhiều request. Tuy vậy, nếu chính 48 request là do thiết kế API quá vụn, **batching hợp lý** hoặc bỏ request không cần thiết có thể hiệu quả hơn nữa. Nếu vấn đề nằm ở body lớn, ưu tiên giảm byte, cache/CDN và tối ưu ảnh/video. Nếu một request nhỏ có TTFB cao, cần kiểm tra server và độ xa mạng trước.

## 7. Quy tắc lựa chọn trong thực tế

1. **Nhiều request ngắn cùng origin:** ưu tiên kiểm tra HTTP/2 hoặc HTTP/3 để tận dụng multiplexing và nén header; đo lại trên mạng thực tế của người dùng.
2. **Nhiều stream trên mạng mất gói:** thử HTTP/3 vì QUIC có thể giảm ảnh hưởng mất gói giữa các stream; đồng thời xác minh UDP/QUIC không bị cản trở và cơ chế fallback hoạt động.
3. **Một tệp rất lớn:** tập trung vào kích thước body, tốc độ đường truyền, cache, CDN, streaming/range khi phù hợp; so sánh thông lượng thực tế giữa các transport.
4. **Một request nhỏ hoặc API server chậm:** phân tách DNS, handshake, RTT, xử lý server và phản hồi; tái sử dụng kết nối thường quan trọng hơn chạy theo phiên bản mới nhất.
5. **Bất kỳ phép so sánh nào:** xác minh protocol thực, giữ payload/cache/đường mạng nhất quán và quan sát p95 thay vì chỉ kết quả tốt nhất.

**Đừng quên ngữ nghĩa HTTP:** cache đúng qua `Cache-Control`/`ETag`, redirect hợp lý, `Content-Encoding` phù hợp, chọn đúng status code và tránh request thừa là các tối ưu bổ sung cho lựa chọn phiên bản. HTTP/3 không thay thế thiết kế request–response hiệu quả.

## 8. Tự kiểm tra

**Câu 1.** Một client đã có kết nối HTTP/1.1 và HTTP/2 đều ấm, chỉ cần lấy một JSON 500 byte từ server đang phản hồi trong 400 ms. Có thể khẳng định HTTP/2 nhanh hơn nhiều không?

*Gợi ý đáp án:* Không. Khi chỉ có một request và xử lý server chiếm 400 ms, multiplexing ít phát huy tác dụng. Cần đo riêng thời gian xử lý, RTT và header mới kết luận.

**Câu 2.** Trên mạng có mất gói, 30 response nhỏ dùng chung kết nối HTTP/2 đột nhiên chậm ở p95; vì sao HTTP/3 có thể cải thiện?

*Gợi ý đáp án:* HTTP/2 có thể chịu TCP HOL: mất đoạn byte TCP làm nhiều stream HTTP không tiến được. QUIC của HTTP/3 có stream độc lập về thứ tự byte, nên việc thiếu dữ liệu của stream này không tự động chặn stream khác. Cả hai vẫn chịu giới hạn băng thông và tài nguyên chung.

**Câu 3.** Tải một video 100 MiB chậm, nhưng thay HTTP/1.1 bằng HTTP/3 gần như không đổi. Việc gì nên kiểm tra tiếp?

*Gợi ý đáp án:* Thông lượng đường truyền, vị trí CDN, kích thước/định dạng video, cache, congestion/loss, CPU client/server và khả năng phát dần hoặc HTTP Range. Header compression hay multiplexing ít tạo khác biệt với một body đơn lẻ lớn.

**Câu 4.** Chạy `curl --http2` báo tổng thời gian 300 ms, chạy `curl --http3-only` báo 200 ms. Đủ chứng minh HTTP/3 hơn 33% chưa?

*Gợi ý đáp án:* Chưa. Cần kiểm tra protocol thực tế, kết nối mới/ấm, DNS, cache, status/bytes, máy chủ/CDN, biến động mạng và số lần lặp. `curl` mới mỗi lần cũng không bảo đảm điều kiện reuse giống browser.

---

**Ghi nhớ:** Với *tải nhỏ*, hãy nhìn RTT và chi phí kết nối; với *tải lớn*, hãy nhìn byte và thông lượng; với *nhiều request ngắn*, hãy nhìn xếp hàng, multiplexing và mất gói. Phiên bản HTTP phù hợp là phiên bản có kết quả tốt trên **workload và môi trường được đo thực tế**.
