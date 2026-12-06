# Tác động của phản hồi lớn đến đĩa tạm và bộ nhớ trong Nginx

Trong chương **Truyền dữ liệu** của module **NETWORK_PROXY_NGINX**, Nginx không chỉ nhận request và chuyển tiếp tới backend. Khi backend trả một phản hồi lớn — ví dụ báo cáo CSV, file ZIP, ảnh, video, JSON dung lượng cao hoặc kết quả truy vấn xuất dữ liệu — Nginx còn phải quyết định **đọc phản hồi nhanh đến đâu, giữ bao nhiêu byte trong RAM và có ghi phần dữ liệu tạm xuống đĩa hay không**.

Lựa chọn này ảnh hưởng trực tiếp đến độ trễ, thông lượng, bộ nhớ worker, dung lượng đĩa tạm và thời gian một kết nối upstream bị giữ. Nó đặc biệt rõ khi **backend gửi nhanh nhưng client tải chậm**. Trong hệ thống web server và reverse proxy có virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS, hiểu cơ chế này giúp vận hành ổn định các endpoint tải file, API lớn, cache, Server-Sent Events (SSE), WebSocket hoặc luồng dữ liệu dài; đồng thời hỗ trợ phân tích lỗi 502/504, giới hạn tài nguyên và logging.

**Mục tiêu học tập:**

- Giải thích cơ chế response buffering và streaming của HTTP proxy.
- Phân biệt vùng nhớ proxy buffer, file tạm của phản hồi, bộ nhớ ứng dụng backend và cache bền vững.
- Hiểu tác dụng của `proxy_buffering`, `proxy_buffer_size`, `proxy_buffers`, `proxy_busy_buffers_size`, `proxy_temp_path`, `proxy_max_temp_file_size` và `proxy_temp_file_write_size`.
- Nhận ra khi nào phản hồi lớn gây ghi đĩa tạm, khi nào không, và tại sao client chậm tạo **backpressure**.
- Ước lượng nhu cầu RAM/đĩa khi nhiều response đang hoạt động, hiểu giới hạn của ước lượng.
- Thiết kế cấu hình cho tải file lớn và luồng thời gian thực, kiểm thử bằng `curl` và quan sát log, socket, RAM và đĩa.
- Phân biệt lỗi do response buffering với lỗi upload body, lỗi cache, upstream timeout và thiếu dung lượng lưu trữ.

## 1. Dòng dữ liệu đi qua Nginx

Ví dụ người dùng tải một file 64 MiB từ ứng dụng phía sau Nginx:

```text
Client → HTTPS → Nginx → HTTP → Backend
                         ← 64 MiB response
Client ← HTTPS ← Nginx
```

Backend có thể tạo dữ liệu nhanh hơn khả năng client nhận. Nginx phải điều hòa hai tốc độ:

- **Tốc độ upstream:** backend có thể gửi bao nhiêu byte mỗi giây đến Nginx.
- **Tốc độ downstream:** Nginx có thể gửi bao nhiêu byte mỗi giây tới client.

```mermaid
flowchart LR
    A["Backend trả response lớn"] --> S["Socket upstream"]
    S --> B["Bộ đệm RAM của Nginx"]
    B --> C["Socket tới client"]
    B -. "Khi bật buffering và cần spill" .-> T["File tạm trên đĩa"]
    T -. "Đọc lại để gửi" .-> C
    C --> D["Client nhanh hoặc chậm"]
```

**Không phải mọi response lớn đều tạo file tạm.** Nếu client nhận đủ nhanh để Nginx giải phóng buffer liên tục, Nginx có thể không cần ghi xuống đĩa. Nguy cơ spill tăng khi upstream gửi nhanh, client nhận chậm, response đủ lớn và response buffering được bật.

Cũng không nên hiểu rằng Nginx phải giữ toàn bộ 64 MiB trong RAM. Với cơ chế buffering, Nginx dùng các vùng nhớ có giới hạn cấu hình và có thể dùng đĩa tạm; nếu nguồn lực đó bị giới hạn, việc đọc upstream có thể bị điều tiết.

### 1.1. Tác động đến độ tin cậy

Một phản hồi lớn có thể gây các hiện tượng sau:

| Quan sát | Cơ chế có thể liên quan |
|---|---|
| RAM worker tăng khi nhiều download hoạt động | Bộ đệm phản hồi và metadata theo kết nối |
| Đĩa tạm có file lớn xuất hiện rồi biến mất | Nginx spill response đang gửi tới client |
| Đĩa có nhiều I/O ghi/đọc | Response buffering sử dụng file tạm |
| Backend kết thúc nhanh nhưng client tải lâu | Nginx đã nhận nhiều dữ liệu từ upstream và đang gửi dần |
| Backend bị giữ kết nối lâu khi client chậm | Backpressure, nhất là khi response buffering tắt |
| File tạm không xuất hiện dù tải lớn | Client đủ nhanh, buffering tắt, hoặc response được xử lý theo đường khác |
| HTTP 500/502 hoặc log lỗi hệ thống file | Quyền truy cập, lỗi filesystem, thiếu dung lượng hoặc vấn đề khác cần kiểm tra |

Một triệu chứng chưa chứng minh được nguyên nhân. Cần đối chiếu cả Nginx config, tốc độ client/upstream, hệ thống lưu trữ và log.

## 2. Hai mô hình: buffering bật và tắt

### 2.1. `proxy_buffering on` — đọc trước và điều hòa tốc độ

Với HTTP `proxy_pass`, `proxy_buffering` mặc định thường **`on`**:

```nginx
location /download/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_buffering on;
}
```

Khi bật buffering, Nginx cố gắng nhận response từ upstream sớm nhất có thể trong giới hạn bộ đệm và cơ chế I/O, thay vì buộc upstream đi đúng theo tốc độ của client.

Dữ liệu được đặt vào:

1. Buffer nhận phần đầu response từ upstream.
2. Những proxy buffer phục vụ phần còn lại của response.
3. File tạm, **khi cần và được cho phép**, nếu dữ liệu chưa gửi hết không còn nằm vừa trong vùng RAM có thể dùng.

Lợi ích thường thấy:

- Backend có cơ hội kết thúc việc gửi response sớm, giải phóng tài nguyên.
- Client chậm được Nginx phục vụ độc lập hơn với tốc độ backend.
- Nginx có thể điều hòa chênh lệch tốc độ upstream/downstream.

Chi phí:

- Tốn RAM theo số request/response hoạt động và kích thước buffer.
- Có thể tốn dung lượng và I/O của đĩa tạm.
- Dữ liệu có thể bị giữ một thời gian trước khi được chuyển cho client, không phù hợp với một số luồng sự kiện cần flush ngay.

**Buffering bật không đồng nghĩa Nginx đọc nguyên response vào RAM**, cũng không đồng nghĩa chắc chắn có ghi file tạm.

### 2.2. `proxy_buffering off` — chuyển tiếp theo nhịp nhận/gửi

```nginx
location /events/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_buffering off;
}
```

Khi tắt response buffering, Nginx chuyển dữ liệu từ upstream về client theo cách đồng bộ hơn với tốc độ nhận và gửi, không cố đọc trước toàn bộ response. Mỗi lần nhận vẫn sử dụng một vùng đệm (liên quan đến `proxy_buffer_size`); không có nghĩa đường đi **không dùng RAM**.

Lợi ích có thể có:

- Tránh file tạm do cơ chế buffering HTTP proxy đối với response này.
- Giảm nguy cơ giữ nhiều byte response trong bộ nhớ.
- Hữu ích với SSE hoặc response ứng dụng cần client nhận các phần dữ liệu sớm.

Đánh đổi:

- Khi client chậm, Nginx có thể giảm tốc đọc upstream, tạo **backpressure**.
- Kết nối và tài nguyên ở backend có thể bị giữ lâu hơn.
- Nếu nhiều client chậm, tổng số upstream connection hoặc request đang hoạt động có thể tăng.

**Tắt buffering không phải giải pháp tốt nhất cho mọi file lớn.** Ví dụ một dịch vụ tạo báo cáo bằng tác vụ nặng có thể muốn gửi xong tới Nginx nhanh, thay vì giữ backend bận trong suốt thời gian client tải chậm.

### 2.3. Bảng đối chiếu

| Khía cạnh | `proxy_buffering on` | `proxy_buffering off` |
|---|---|---|
| Đọc upstream | Có thể đọc trước tốc độ client | Theo nhịp dữ liệu đang được gửi |
| RAM response | Dùng các buffer cấu hình | Vẫn dùng buffer, thường ít read-ahead hơn |
| File tạm proxy response | Có thể xuất hiện khi cần spill | Không dùng theo cơ chế buffering thông thường |
| Client nhận dữ liệu sớm | Có thể bị ảnh hưởng bởi buffering và flush | Phù hợp hơn cho streaming khi các lớp khác cũng flush |
| Backend gặp client chậm | Có thể giải phóng sớm hơn | Dễ chịu backpressure lâu hơn |
| Phù hợp điển hình | Download, API phản hồi lớn, backend trả nhanh | SSE, response cần phát từng phần |
| Nguy cơ chính | RAM, disk I/O và dung lượng temp | Backend/socket bị giữ, latency khi client chậm |

Không một lựa chọn nào đảm bảo độ trễ hoặc throughput tốt nhất nếu chưa đo dưới tải thực tế.

## 3. Những directive ảnh hưởng trực tiếp đến RAM

### 3.1. `proxy_buffer_size`

```nginx
proxy_buffer_size 16k;
```

Directive này đặt kích thước buffer dùng để nhận **phần đầu tiên của response** từ upstream, thường gồm response header. Giá trị mặc định hay gặp là **một trang bộ nhớ hệ thống**, thường 4 KiB hoặc 8 KiB tùy nền tảng.

Nếu backend gửi header quá lớn so với khả năng nhận, có thể xuất hiện lỗi:

```text
upstream sent too big header while reading response header from upstream
```

Trường hợp đó cần kiểm tra kích thước response header (đặc biệt `Set-Cookie` quá dài hoặc nhiều cookie) và `proxy_buffer_size`. Tăng `proxy_buffers` không phải là cách thay thế trực tiếp cho buffer chứa phần đầu response header.

### 3.2. `proxy_buffers`

```nginx
proxy_buffers 8 16k;
```

Cấu hình trên cho phép dùng **8 buffer, mỗi buffer 16 KiB** cho việc đọc response qua HTTP proxy. Tổng dung lượng lý thuyết của nhóm buffer này là:

```text
8 × 16 KiB = 128 KiB
```

Mặc định thường là 8 buffer với kích thước 4 KiB hoặc 8 KiB tùy nền tảng. Buffer được sử dụng theo nhu cầu xử lý, không nên giả định mỗi idle connection luôn cấp phát đủ tất cả buffer ngay lập tức.

### 3.3. `proxy_busy_buffers_size`

```nginx
proxy_busy_buffers_size 32k;
```

Khi buffering được bật, directive này giới hạn phần buffer có thể bận gửi dữ liệu tới client trong lúc Nginx tiếp tục nhận upstream. Nó là một **giới hạn đối với các buffer đang có**, **không phải một nhóm RAM bổ sung** phải cộng lên trên `proxy_buffers`.

Ví dụ không nên tính:

```text
proxy_buffer_size + proxy_buffers + proxy_busy_buffers_size
```

như ba vùng nhớ độc lập. Cách cộng đó có thể **đếm trùng** vùng buffer busy.

Thông thường `proxy_busy_buffers_size` phải được đặt tương thích với kích thước và số lượng `proxy_buffers`; cấu hình không hợp lệ có thể bị `nginx -t` từ chối.

### 3.4. Bảng các directive bộ đệm

| Directive | Ví dụ | Ý nghĩa |
|---|---|---|
| `proxy_buffering` | `on` | Bật/tắt response buffering |
| `proxy_buffer_size` | `16k` | Buffer phần đầu response/header |
| `proxy_buffers` | `8 16k` | Số lượng và kích thước nhóm proxy buffers |
| `proxy_busy_buffers_size` | `32k` | Giới hạn buffer đang bận gửi client |
| `proxy_temp_file_write_size` | `64k` | Kích thước dữ liệu tối đa trong một lần ghi vào file tạm |
| `proxy_max_temp_file_size` | `256m` | Giới hạn kích thước file tạm buffering response theo quy tắc directive |
| `proxy_temp_path` | `/var/tmp/nginx-proxy 1 2` | Thư mục gốc và cách chia thư mục file tạm |

Các directive proxy buffering được dùng ở `http`, HTTP `server` hoặc `location` theo danh sách context tương ứng trong tài liệu. Nên chọn nơi khai báo rõ ràng để không vô tình áp dụng chính sách download cho các endpoint SSE hoặc API khác.

## 4. Đĩa tạm: khi nào Nginx ghi response ra file?

Khi buffering bật và tốc độ nhận từ backend vượt tốc độ gửi cho client, các buffer có thể dần đầy. Nginx có thể sử dụng một **temporary file** để chứa những byte chưa thể chuyển cho client.

### 4.1. `proxy_temp_path`

```nginx
http {
    proxy_temp_path /var/tmp/nginx-proxy 1 2;
}
```

Ý nghĩa:

- `/var/tmp/nginx-proxy` là đường dẫn gốc chứa temporary files của HTTP proxy.
- `1 2` là các mức thư mục con dùng phân phối file theo tên được Nginx tạo ra, không phải kích thước file.
- Thư mục gốc và filesystem phải tồn tại, có đủ quyền ghi/đọc/xóa cho quá trình worker và đủ dung lượng/inode.

Nếu không chỉ định, Nginx có giá trị mặc định dựa trên prefix/build; không nên đoán rằng mọi bản cài đặt đều dùng `/var/cache/nginx`. Hãy đọc cấu hình thực tế và đường dẫn build.

**Không tự động đặt temp vào một ổ đĩa chậm hoặc đầy.** File tạm có thể được ghi và đọc trong thời gian client tải; disk I/O này có thể cạnh tranh với log, cache, container overlay hoặc dữ liệu ứng dụng.

### 4.2. `proxy_max_temp_file_size` không phải giới hạn kích thước download

```nginx
proxy_max_temp_file_size 256m;
```

Directive giới hạn kích thước temporary file dùng để buffering **một response HTTP proxy** theo cách xử lý thông thường. Mặc định hay gặp là `1024m`. Giá trị:

```nginx
proxy_max_temp_file_size 0;
```

ngăn buffering response vào file tạm của cơ chế này.

Cần phân biệt:

- `256m` **không có nghĩa** backend không thể gửi response 300 MiB hoặc 2 GiB.
- Khi giới hạn file tạm đạt ngưỡng, Nginx có thể phải điều tiết đọc upstream theo khả năng gửi client, thay vì từ chối response chỉ vì response lớn hơn ngưỡng.
- Giá trị `0` không tắt toàn bộ buffer RAM: `proxy_buffering` vẫn có thể là `on` và dùng các buffer.
- Giới hạn này không áp dụng theo cùng cách cho response **được cache hoặc store trên đĩa**; các cơ chế `proxy_cache` và `proxy_store` có quy tắc riêng.

Vì vậy, không dùng `proxy_max_temp_file_size` như biện pháp giới hạn size payload cho client. Nếu cần hạn chế download theo chính sách sản phẩm, phải kiểm soát ở backend hoặc một cơ chế phù hợp khác.

### 4.3. `proxy_temp_file_write_size`

```nginx
proxy_temp_file_write_size 64k;
```

Directive này đặt lượng dữ liệu tối đa Nginx ghi vào temporary file trong **một lần ghi** theo cơ chế proxy buffering. Nó ảnh hưởng cách thực hiện I/O, nhưng không phải tổng dung lượng file tạm, cũng không phải dung lượng RAM tối đa của response.

Không cố chọn một giá trị rất lớn chỉ vì file download lớn. Cần xem kích thước buffer, đặc tính disk và phép đo I/O; thay đổi cấu hình có thể không cải thiện throughput trong tình huống client bị giới hạn băng thông.

### 4.4. File tạm có bị giữ mãi không?

Temporary file dùng để buffering response thường có vòng đời gắn với request; khi không còn cần thiết, Nginx sẽ đóng/xóa theo cơ chế tương ứng. Chúng không phải kho lưu trữ lâu dài.

Tuy nhiên, khi rất nhiều client tải chậm hoặc một request bị giữ lâu, số file tạm và dung lượng sử dụng đồng thời có thể tăng mạnh. Nếu gặp sự cố process hoặc filesystem, cần kiểm tra file còn sót, nhưng **không xóa bừa các file mà Nginx đang sử dụng** trên hệ thống production.

## 5. Phản hồi lớn không đồng nghĩa luôn dùng hết RAM

Giả sử HTTP proxy dùng:

```nginx
proxy_buffer_size 16k;
proxy_buffers 8 16k;
proxy_busy_buffers_size 32k;
```

Một **ước lượng thô** về dung lượng vùng buffer liên quan đến response đang được buffering là:

```text
16 KiB + (8 × 16 KiB) = 144 KiB
```

Nếu có 3.000 response đang hoạt động đồng thời và mỗi response dùng gần mức buffer cấu hình:

```text
3.000 × 144 KiB = 432.000 KiB ≈ 422 MiB
```

Đây **không phải** dự báo RSS chính xác của Nginx. Vì sao?

- Nginx cấp phát/quản lý buffer theo nhu cầu; không phải mọi request ở trạng thái như nhau.
- Ngoài proxy buffer còn có bộ nhớ kết nối, request header, TLS, cấu trúc Nginx, allocator và module khác.
- Một worker có thể giữ nhiều connection, nhưng không phải connection nào cũng đang buffer response.
- Một response có thể dùng file tạm, nhưng metadata/file descriptors và những buffer vẫn tiêu thụ RAM.
- Kernel có page cache, socket buffers và tác động bộ nhớ ngoài RSS trực tiếp của worker.
- Nếu bật cache, compression, các module lọc hoặc ứng dụng xử lý khác, mô hình tài nguyên phức tạp hơn.

### 5.1. Không cộng nhầm `proxy_busy_buffers_size`

Với ví dụ trên, **32 KiB busy buffers không phải 32 KiB được cấp phát thêm**. Nó giới hạn phần buffer đang bận; việc cộng thêm vào 144 KiB là sai về ý nghĩa của directive.

### 5.2. Dung lượng file response không tỷ lệ trực tiếp với RAM mỗi request

Một file 2 GiB không buộc Nginx giữ 2 GiB trong RAM. Với buffering bật, Nginx có thể dùng buffer RAM giới hạn và temporary file. Với buffering tắt, Nginx chuyển dữ liệu theo nhịp nhận/gửi và có thể giữ upstream bận lâu.

Điều cần tính là **số request lớn đang đồng thời hoạt động** và **mức chênh lệch tốc độ upstream/client**, không chỉ kích thước từng file.

### 5.3. Ước lượng áp lực đĩa

Ví dụ có 250 client chậm, mỗi response đang có thể dùng tạm tới 256 MiB:

```text
250 × 256 MiB = 64.000 MiB ≈ 62,5 GiB
```

Đây chỉ là **kịch bản sức chứa đồng thời theo giả định cực đoan**, không có nghĩa Nginx sẽ cấp phát toàn bộ dung lượng đó hay mọi request đạt giới hạn. Trong thực tế file tạm được tạo và tăng theo dữ liệu, có thể xóa khi request kết thúc hoặc bị dừng đọc upstream vì backpressure.

Dù vậy, kịch bản giúp thấy vì sao filesystem temp có dung lượng nhỏ có thể gặp áp lực ngay khi mỗi response chỉ giữ một phần của file.

## 6. Backpressure: client chậm ảnh hưởng backend ra sao?

**Backpressure** xảy ra khi thành phần nhận không thể tiêu thụ dữ liệu nhanh như thành phần gửi. Trong mô hình:

```text
Backend nhanh → Nginx → Client chậm
```

Nginx phải quyết định lưu tạm dữ liệu hoặc làm chậm tốc độ đọc từ backend.

### 6.1. Khi buffering bật

- Nginx đọc upstream tương đối nhanh cho tới giới hạn RAM/đĩa/tài nguyên.
- Khi cần, Nginx ghi dữ liệu chưa gửi vào file tạm.
- Backend có thể kết thúc request sớm hơn, còn Nginx tiếp tục phục vụ client chậm.
- Khi temp buffer đạt giới hạn hoặc I/O bị nghẽn, việc đọc upstream cũng có thể bị điều tiết.

### 6.2. Khi buffering tắt

- Nginx cố chuyển byte cho client theo nhịp nhận.
- Khi socket client không nhận nhanh, Nginx giảm tốc đọc upstream.
- TCP flow control có thể truyền áp lực ngược tới backend.
- Một request xuất dữ liệu có thể giữ backend và upstream connection lâu hơn.

### 6.3. Không có một kiểu buffering tối ưu cho mọi endpoint

| Loại endpoint | Gợi ý ban đầu | Cần kiểm tra thêm |
|---|---|---|
| Download file lớn từ backend trả nhanh | `proxy_buffering on` | RAM, temp path, throughput, client chậm |
| Báo cáo sinh động trong backend | Tùy chi phí giữ backend request | Tải đồng thời, thời gian backend tạo dữ liệu, quota temp |
| SSE (text/event-stream) | Thường `proxy_buffering off` | Backend flush, proxy/CDN, timeout, compression |
| Response dạng newline-delimited JSON streaming | Thường thử `off` | Client xử lý từng dòng, latency, backend connection |
| API JSON nhỏ | Mặc định `on` thường hợp lý | Header size, tải đồng thời |
| WebSocket sau HTTP Upgrade | Theo cơ chế tunnel tương ứng | `Upgrade`/`Connection`, timeout, không xem như download body thông thường |
| gRPC streaming qua `grpc_pass` | Dùng cấu hình chuyên biệt của gRPC | HTTP/2, module và các directive riêng |

## 7. Phân biệt response buffering với request buffering

Một nhầm lẫn phổ biến là dùng sai directive khi ứng dụng tải lên hoặc tải xuống.

| Hướng dữ liệu | Directive liên quan | Ví dụ |
|---|---|---|
| **Backend → Nginx → client** | `proxy_buffering`, `proxy_buffers`, `proxy_temp_path` | Download ZIP, JSON lớn |
| **Client → Nginx → backend** | `proxy_request_buffering`, `client_body_buffer_size`, `client_body_temp_path` | Upload file, gửi POST body |
| **Static file do Nginx phục vụ** | `sendfile`, `aio`, `directio` và các cơ chế file I/O tùy nền tảng | Nginx đọc file trực tiếp |
| **HTTP proxy cache** | `proxy_cache_path`, `proxy_cache`, cache key, TTL | Lưu response để tái sử dụng |

Ví dụ:

```nginx
location /upload/ {
    proxy_request_buffering off;
    proxy_pass http://127.0.0.1:9000;
}
```

Dòng này liên quan đến **request body upload**, không trực tiếp quyết định buffering của **response lớn** mà backend trả về. Không dùng nó để “sửa” lỗi đĩa tạm phát sinh khi download.

Tương tự, `client_max_body_size` giới hạn request body **đi vào Nginx**, không phải kích thước response download.

## 8. Response buffering và cache là hai cơ chế khác nhau

**Temporary file của response buffering** giúp Nginx phục vụ một request khi client chậm. **Proxy cache** lưu response theo chính sách, key và TTL để có thể phục vụ các request khác.

```nginx
http {
    proxy_cache_path /var/cache/nginx
        levels=1:2 keys_zone=downloads:10m max_size=2g inactive=30m;

    server {
        listen 8080;

        location /public/ {
            proxy_cache downloads;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Trong cấu hình này, `proxy_cache_path` là nơi lưu cache. Temporary file có thể được dùng trong quá trình cache fill, nhưng **không được đánh đồng**:

- `proxy_max_temp_file_size 0` không phải lệnh vô hiệu hóa mọi hoạt động ghi đĩa liên quan đến proxy cache hoặc `proxy_store`.
- `proxy_cache_path` có thể cấu hình `use_temp_path=off` để ghi file tạm cho cache trực tiếp tại filesystem cache theo quy tắc của cache module.
- Cache có vòng đời, eviction và policy riêng; buffer file tạm của một request thường không được dùng lại giữa những request độc lập.

**Lưu ý bảo mật:** Response có cookie, token hoặc dữ liệu cá nhân không nên được cache chung một cách tùy tiện. Trước khi bật cache cho API có xác thực, phải xem cache key, header `Cache-Control`, `Set-Cookie`, `proxy_cache_bypass` và `proxy_no_cache`.

## 9. Kiểm soát buffering theo từng location hoặc response

### 9.1. Tải file bình thường

```nginx
location /downloads/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_buffering on;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
    proxy_busy_buffers_size 32k;

    proxy_temp_file_write_size 64k;
    proxy_max_temp_file_size 256m;
}
```

Mẫu này có chủ đích:

1. Cho phép read-ahead từ upstream.
2. Dùng bộ đệm RAM với kích thước rõ ràng.
3. Cho phép file tạm tới mức được cấu hình cho trường hợp phản hồi không có cache/store.
4. Đòi hỏi theo dõi RAM, đĩa và tốc độ thực tế để điều chỉnh.

Không sao chép những con số này như cấu hình tối ưu cho mọi máy. Dung lượng RAM, lưu lượng và I/O khác nhau giữa các môi trường.

### 9.2. SSE: ưu tiên truyền sự kiện sớm

```nginx
location /events/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_buffering off;
    proxy_read_timeout 1h;

    proxy_set_header Host $host;
}
```

Khi backend gửi `Content-Type: text/event-stream` và flush từng sự kiện, tắt proxy response buffering giúp các sự kiện ít bị giữ lại tại Nginx hơn.

Tuy nhiên:

- Backend framework có thể tự buffer trước khi flush.
- Compression như gzip hoặc một tầng CDN/proxy khác có thể buffer.
- TCP, TLS và HTTP/2 vẫn có cơ chế đệm/flow control.
- `proxy_read_timeout` là timeout **giữa các lần đọc từ upstream**, không phải giới hạn tổng thời lượng response. Nếu backend im lặng lâu hơn timeout, kết nối có thể bị đóng; heartbeat SSE cần phù hợp.

Nên kiểm tra latency của từng sự kiện từ backend đến client, không chỉ xem `nginx -t`.

### 9.3. Backend điều khiển bằng `X-Accel-Buffering`

Backend HTTP có thể phát header:

```http
X-Accel-Buffering: no
```

Khi được Nginx tôn trọng, header này có thể tắt response buffering **cho response đó** dù cấu hình mặc định đang bật. Giá trị `yes` có thể bật buffering theo cơ chế tương ứng.

Cần lưu ý:

- `X-Accel-Buffering` là tín hiệu do upstream gửi để Nginx quyết định xử lý response; không phải header response thường cần hiển thị tới trình duyệt.
- Nếu có `proxy_ignore_headers X-Accel-Buffering;`, Nginx không xử lý header này theo cách thông thường.
- Chỉ cho backend đáng tin điều khiển những hành vi ảnh hưởng tài nguyên và độ trễ; kiểm tra config thực tế khi kết quả khác mong muốn.

**Đừng nhầm** việc Nginx tự thêm header `X-Accel-Buffering` vào response sau khi đã nhận/upstream processing với việc backend phát header cho Nginx trong lúc xử lý.

## 10. Một response lớn đi vào bộ nhớ và đĩa như thế nào?

Giả sử backend gửi file 256 MiB, client chỉ nhận chậm và cấu hình là:

```nginx
proxy_buffering on;
proxy_buffer_size 16k;
proxy_buffers 8 16k;
proxy_busy_buffers_size 32k;
proxy_temp_file_write_size 64k;
proxy_max_temp_file_size 256m;
```

Dòng sự kiện ở mức khái niệm:

1. Nginx nhận response header và bắt đầu đọc body.
2. Dữ liệu đi vào các proxy buffer còn chỗ.
3. Client tiêu thụ dữ liệu chậm; một số buffer chưa được giải phóng.
4. Khi áp lực tăng và đủ điều kiện, Nginx ghi các phần response chưa gửi vào file tạm.
5. Nginx tiếp tục gửi body từ buffer hoặc file tạm cho client.
6. Nếu bộ đệm/file tạm hoặc tốc độ I/O không theo kịp, Nginx giảm tốc đọc upstream.
7. Khi request kết thúc hoặc bị hủy, dữ liệu tạm được dọn theo cơ chế tương ứng.

Sơ đồ này không hứa rằng response đi qua từng bước chính xác theo một lịch cố định. Nginx có thể điều phối nhiều buffer, socket và file bất đồng bộ; thứ tự chi tiết phụ thuộc tốc độ kết nối, kernel và trạng thái worker.

### 10.1. Vì sao có log cảnh báo về file tạm?

Bạn có thể gặp thông báo dạng:

```text
an upstream response is buffered to a temporary file ... while reading upstream
```

Thông báo này **không mặc định đồng nghĩa request thất bại**. Nó cho biết Nginx đã phải sử dụng temporary file vì vùng buffer RAM không đủ để chứa phần dữ liệu chưa gửi theo tình huống đó.

Nếu xảy ra thường xuyên với số lượng lớn, cần kiểm tra tải, dung lượng temp, throughput disk và profile tốc độ client thay vì chỉ tăng buffer cho đến khi hết cảnh báo.

### 10.2. Khi temp hết chỗ

Nếu filesystem chứa temporary file không còn dung lượng hoặc inode, Nginx có thể ghi lỗi I/O trong error log và request có thể bị ảnh hưởng. Triệu chứng cụ thể tùy trạng thái response đã gửi đến client và cơ chế xử lý.

Các bước kiểm tra ban đầu trên Linux:

```bash
df -h /var/tmp/nginx-proxy
df -i /var/tmp/nginx-proxy
du -sh /var/tmp/nginx-proxy
```

`df -h` kiểm tra dung lượng filesystem; `df -i` kiểm tra inode; `du -sh` quan sát dung lượng dưới thư mục hiện có. Với một số file đã bị unlink nhưng vẫn mở, `du` có thể không phản ánh toàn bộ dung lượng đĩa đang bị giữ; phải kết hợp quan sát process và filesystem.

## 11. Lab độc lập: quan sát file tạm của response

Mục tiêu lab: dựng **backend trả file lớn nhanh** và **Nginx reverse proxy** ở hai cổng loopback, sau đó dùng client tải chậm để quan sát bộ nhớ, temporary file và thời gian response.

Chạy trong môi trường Linux thử nghiệm và dùng đúng một instance Nginx chuyên cho lab. Mẫu dưới đây không yêu cầu Internet hay một ứng dụng backend khác; Nginx đóng vai cả HTTP static backend và reverse proxy.

### 11.1. Chuẩn bị dữ liệu kiểm thử

Ví dụ tạo thư mục và một file 32 MiB trong phạm vi lab:

```bash
mkdir -p /tmp/nginx-stream-lab/data
mkdir -p /tmp/nginx-stream-lab/logs
mkdir -p /tmp/nginx-stream-lab/proxy_temp

dd if=/dev/zero of=/tmp/nginx-stream-lab/data/large.bin bs=1M count=32
```

Đây là dữ liệu giả lập. **Không** tạo file tạm lớn trên filesystem production đang thiếu dung lượng. Thư mục `proxy_temp` phải có quyền phù hợp với Nginx worker trong môi trường chạy.

### 11.2. Cấu hình Nginx thử nghiệm

Lưu file `/tmp/nginx-stream-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-stream-lab/nginx.pid;
error_log /tmp/nginx-stream-lab/logs/error.log warn;

events {
    worker_connections 1024;
}

http {
    gzip off;

    log_format streaming
        '$remote_addr "$request" $status '
        'request_time=$request_time '
        'upstream_time=$upstream_response_time '
        'upstream_len=$upstream_response_length '
        'body_sent=$body_bytes_sent';

    access_log /tmp/nginx-stream-lab/logs/access.log streaming;

    proxy_temp_path /tmp/nginx-stream-lab/proxy_temp 1 2;

    # Backend mô phỏng, chỉ nghe loopback.
    server {
        listen 127.0.0.1:19081;
        server_name backend.test;
        root /tmp/nginx-stream-lab/data;

        location = /large.bin {
            try_files $uri =404;
        }
    }

    # Reverse proxy mô phỏng, chỉ nghe loopback.
    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location = /large.bin {
            proxy_pass http://127.0.0.1:19081/large.bin;

            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 8 16k;
            proxy_busy_buffers_size 32k;
            proxy_temp_file_write_size 64k;
            proxy_max_temp_file_size 256m;
        }
    }
}
```

**Điều kiện để chạy:** các cổng `18080`/`19081` chưa bị chiếm, đường dẫn file và log tồn tại, process có quyền đọc/ghi phù hợp. Cấu hình này dùng file PID riêng nhưng vẫn cần kiểm tra các tham số khởi động để tránh tác động một instance Nginx khác.

### 11.3. Kiểm tra cấu hình và khởi động lab

```bash
nginx -t -c /tmp/nginx-stream-lab/nginx.conf -p /tmp/nginx-stream-lab/
```

`nginx -t` chỉ kiểm tra cấu hình, **không khởi động** service. Nếu kết quả thành công và không có instance lab đang chạy, có thể khởi động instance riêng trong môi trường đã chuẩn bị:

```bash
nginx -c /tmp/nginx-stream-lab/nginx.conf -p /tmp/nginx-stream-lab/
```

Không dùng lại lệnh khởi động một cách máy móc nếu Nginx lab đã chạy; cần quản lý vòng đời bằng đúng PID/prefix cấu hình và kiểm tra listener trước.

Xác nhận backend và proxy:

```bash
curl -I http://127.0.0.1:19081/large.bin
curl -I http://127.0.0.1:18080/large.bin
```

Nếu hai lệnh trả status phù hợp, đó là bước xác nhận routing ban đầu; chưa chứng minh file tạm đã được sử dụng.

### 11.4. Tạo client tải chậm

Tại một terminal:

```bash
curl --limit-rate 512k -o /dev/null \
    http://127.0.0.1:18080/large.bin
```

Tùy tốc độ CPU/đĩa/mạng, cơ chế buffering và điều kiện lab, bạn **có thể** thấy file tạm xuất hiện. Dùng một terminal khác để quan sát:

```bash
du -sh /tmp/nginx-stream-lab/proxy_temp
df -h /tmp/nginx-stream-lab/proxy_temp
tail -n 30 /tmp/nginx-stream-lab/logs/error.log
```

Đừng coi việc `du` đang là 0 tại một thời điểm là bằng chứng buffering không hoạt động: file có thể đã được xóa, response chưa đủ tạo áp lực, client không chậm đáng kể hoặc Nginx chưa spill. Có thể thay đổi tốc độ client hoặc kích thước file **trong phạm vi lab** để kiểm tra.

### 11.5. So sánh khi tắt buffering

Trong block `location = /large.bin` của proxy, đổi:

```nginx
proxy_buffering on;
```

thành:

```nginx
proxy_buffering off;
```

Sau đó kiểm tra `nginx -t`, reload đúng instance thử nghiệm và chạy lại phép tải chậm. Quan sát:

- File tạm response proxy có còn xuất hiện không?
- `$request_time` và `$upstream_response_time` thay đổi ra sao?
- Kết nối upstream tồn tại bao lâu so với lúc buffering bật?
- Bộ nhớ/CPU Nginx và backend bị ảnh hưởng thế nào khi có nhiều download?

Trong lab, backend và proxy là hai HTTP server cùng một Nginx instance, nên kết quả **không tách biệt tài nguyên ứng dụng backend như hệ thống thật**. Lab chỉ chứng minh cơ chế và cách quan sát; để chọn cấu hình production cần thử với ứng dụng/traffic thực tế.

### 11.6. Giải phóng lab an toàn

Khi kết thúc, dừng **đúng instance thử nghiệm** qua thông số PID/config/prefix đã chỉ định, rồi mới dọn các đường dẫn do lab tạo:

```bash
nginx -s quit -c /tmp/nginx-stream-lab/nginx.conf -p /tmp/nginx-stream-lab/
```

Chỉ dọn thư mục `/tmp/nginx-stream-lab` sau khi xác nhận instance đã dừng và không còn sử dụng file. Không áp dụng lệnh dọn dẹp này cho thư mục temp/cache production.

## 12. Đọc log để hiểu thời gian upstream và client

Có thể log:

```nginx
log_format timing
    '$remote_addr "$request" $status '
    'request_time=$request_time '
    'upstream_response_time=$upstream_response_time '
    'upstream_response_length=$upstream_response_length '
    'body_bytes_sent=$body_bytes_sent';
```

Directive `log_format` thuộc `http`. Những biến quan trọng:

| Biến | Ý nghĩa thực hành |
|---|---|
| `$request_time` | Thời gian xử lý request tính tới thời điểm ghi log sau khi gửi response |
| `$upstream_response_time` | Thời gian Nginx nhận response từ upstream theo cơ chế đo lường của upstream module |
| `$upstream_response_length` | Lượng dữ liệu nhận từ upstream trong lần xử lý tương ứng |
| `$body_bytes_sent` | Byte body đã gửi đến client, không gồm HTTP header |
| `$status` | HTTP status cuối cùng của request |

Một mẫu quan sát:

```text
request_time=35.000 upstream_response_time=0.120
```

Có thể gợi ý backend trả xong nhanh, nhưng Nginx còn phục vụ client chậm. **Không thể từ một dòng log mà kết luận chắc chắn đã ghi file tạm**; cần kiểm tra error log/temp path và trạng thái hệ thống.

Nếu buffering tắt, thời gian upstream có thể kéo dài gần tốc độ client trong trường hợp upstream gửi theo backpressure; nhưng còn chịu ảnh hưởng backend, các tầng proxy khác, keepalive và cách đo của Nginx.

### 12.1. Không xem một con số là bằng chứng duy nhất

Để kết luận đủ tin cậy, đối chiếu:

1. Cấu hình `proxy_buffering` có hiệu lực tại location cuối.
2. Response có header `X-Accel-Buffering` không.
3. Tốc độ upstream và downstream thực tế.
4. Error log có thông báo file tạm.
5. Dung lượng/inode filesystem chứa temp.
6. Worker RSS, socket và số request đồng thời.
7. Tình trạng cache, compression và backend.

## 13. Giới hạn timeout khi truyền phản hồi lớn

Một response lớn có thể kéo dài lâu nhưng không nhất thiết timeout nếu dữ liệu vẫn được truyền đều. Cần phân biệt:

| Directive | Phạm vi cơ bản | Điều dễ nhầm |
|---|---|---|
| `proxy_connect_timeout` | Thời gian thiết lập kết nối upstream | Không phải tổng thời gian tải file |
| `proxy_read_timeout` | Khoảng giữa hai lần đọc thành công từ upstream | Không phải tổng thời gian toàn response |
| `send_timeout` | Khoảng giữa hai thao tác gửi dữ liệu tới client | Không phải giới hạn tổng thời lượng download |
| `proxy_send_timeout` | Khoảng giữa các lần gửi request tới upstream | Chủ yếu liên quan chiều request |
| `client_body_timeout` | Nhận request body từ client | Không giải quyết download response |

Ví dụ một backend tạo dữ liệu trong thời gian dài mà **không gửi byte nào** có thể vướng `proxy_read_timeout`, dù kích thước cuối rất lớn hay rất nhỏ.

Một client tải chậm nhưng vẫn nhận dữ liệu đều có thể không vướng `send_timeout`. Ngược lại, client ngừng đọc hoàn toàn có thể khiến Nginx đóng kết nối theo timeout hoặc cơ chế mạng.

Không tăng tất cả timeout lên một giá trị rất lớn theo phản xạ. Trước hết cần xác định đoạn truyền bị dừng, backend có đang flush hay không và client có còn nhận dữ liệu.

## 14. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng | Bước kiểm tra |
|---|---|---|
| Log cảnh báo response buffered to temporary file | RAM buffer không đủ cho tốc độ upstream/client hiện tại | Client speed, temp size, disk I/O, buffering policy |
| Disk temp đầy hoặc báo No space left on device | Đồng thời nhiều response, filesystem/inode giới hạn | `df -h`, `df -i`, `du`, error log |
| Worker RSS tăng mạnh | Nhiều active buffers, TLS, module/filter khác | Số request đồng thời, RSS, cấu hình buffer |
| Backend bận lâu khi client tải chậm | Backpressure và/hoặc `proxy_buffering off` | So sánh upstream time/request time, socket |
| SSE nhận sự kiện theo từng cụm | Buffering ở Nginx/backend/CDN/compression | `proxy_buffering off`, backend flush, từng tầng |
| JSON lớn tải lâu dù backend xử lý nhanh | Client/network chậm, TLS hoặc file temp I/O | Thời gian upstream và request, throughput |
| Upstream sent too big header | Header upstream vượt buffer nhận phần đầu | `proxy_buffer_size`, header và Set-Cookie |
| 502/504 khi tải lớn | Upstream đóng kết nối, timeout, lỗi mạng/backend | Error log, proxy_read_timeout và backend logs |
| Tắt file temp bằng `proxy_max_temp_file_size 0` nhưng RAM vẫn dùng | RAM buffer vẫn bật, không có “zero-memory mode” | `proxy_buffering`, `proxy_buffers`, active connections |
| Đổi `proxy_buffering` không thay hành vi | Header `X-Accel-Buffering` hoặc location khác | Nginx -T, upstream headers, actual routing |
| Tưởng temp response nhưng thực ra upload | Request body temp path và buffering riêng | `client_body_temp_path`, `proxy_request_buffering` |
| Có file lớn trong cache dù max_temp_file_size=0 | Proxy cache/store có cơ chế riêng | `proxy_cache_path`, `proxy_store`, cache headers |
| Tải file static nhanh hơn proxy | Đường file I/O/static/sendfile khác proxy upstream | So sánh đúng mô hình, không kết luận từ size file |

### 14.1. Chẩn đoán thiếu dung lượng đĩa

Đọc error log để biết đường dẫn file bị ảnh hưởng. Nếu đó là `proxy_temp_path`:

- Kiểm tra filesystem đầy byte hay inode.
- Xác định số request download lớn đang hoạt động và tốc độ client.
- Xem file temp có chung volume với cache/log/ứng dụng không.
- Cân nhắc chuyển temp sang filesystem đủ khả năng, giới hạn tải hoặc thay đổi buffering theo endpoint sau khi đo.
- Tránh xóa file đang mở hoặc tắt cơ chế temp một cách bừa bãi khi backend không chịu được client chậm.

### 14.2. Chẩn đoán tăng RAM

Kiểm tra:

- Số active requests có response lớn.
- Giá trị `proxy_buffer_size` và `proxy_buffers` tại location thực tế.
- Có tăng buffer quá lớn sau khi gặp cảnh báo temp không.
- Bộ nhớ kernel page cache, TCP socket, TLS và module khác.
- Có luồng response/chunk nhỏ nhưng số lượng kết nối rất nhiều không.

Chỉ tăng buffer để giảm ghi đĩa có thể chuyển áp lực **từ disk sang RAM**, làm tăng nguy cơ OOM trong container hoặc trên máy nhỏ.

### 14.3. Chẩn đoán 502/504

Trước hết xác nhận có error log loại nào:

- Backend bị đóng kết nối giữa chừng?
- Nginx không kết nối được upstream?
- Backend gửi response chậm hoặc im lặng vượt khoảng `proxy_read_timeout`?
- Filesystem/temp file báo lỗi I/O?
- Backend có đủ worker/connections để chịu slow clients khi buffering tắt?

Không suy từ status 504 rằng thiếu buffer, hoặc từ cảnh báo file tạm rằng backend hỏng.

## 15. Tác động của TLS, HTTP/2 và các giao thức streaming

### 15.1. TLS/HTTPS

TLS mang thêm công việc mã hóa/giải mã và bộ nhớ cho kết nối, nhưng không thay đổi nguyên tắc cốt lõi: Nginx cần điều hòa tốc độ upstream và client. Nếu nhiều kết nối HTTPS tải file lớn đồng thời, tài nguyên TLS và socket có thể góp phần vào RAM/CPU bên cạnh proxy buffers.

### 15.2. HTTP/2 và HTTP/3

HTTP/2 cho phép nhiều stream trên một kết nối TCP; HTTP/3 sử dụng QUIC. Không nên suy rằng một kết nối client tương ứng đúng một response hoặc một upstream request.

Việc flow control và multiplexing ảnh hưởng đến cách dữ liệu được phân phối tới client. Khi đánh giá tài nguyên, nên xem **số stream/response đồng thời**, không chỉ số TCP connections.

Các cấu hình HTTP/3 cụ thể còn phụ thuộc phiên bản/build Nginx, QUIC/TLS và listener; không dùng các directive HTTP proxy buffering như một sự thay thế cho cấu hình giao thức.

### 15.3. SSE, WebSocket và gRPC streaming

- **SSE:** response HTTP liên tục, thích hợp kiểm tra `proxy_buffering off`, backend flush và heartbeat.
- **WebSocket:** sau handshake Upgrade, Nginx hoạt động theo cơ chế tunnel; cần `proxy_http_version` phù hợp, header `Upgrade`/`Connection` và timeout. Không áp dụng suy luận file tạm của HTTP download cho mọi frame WebSocket.
- **gRPC streaming:** Nginx dùng `grpc_pass` và các directive/module tương ứng; `proxy_buffering` thuộc HTTP proxy module và không mặc nhiên điều khiển gRPC response như `proxy_pass`.

Trong cả ba trường hợp, **latency của từng phần dữ liệu** và **số kết nối lâu dài** quan trọng hơn việc chỉ nhìn Content-Length.

## 16. Bài tập và đáp án

### Bài 1. Có chắc response lớn sinh file tạm không?

Một endpoint trả 100 MiB, `proxy_buffering on`, client ở mạng LAN rất nhanh.

**Đáp án:** Không chắc. Nếu client nhận nhanh và buffer được giải phóng liên tục, Nginx có thể không cần spill response xuống file tạm. Cần quan sát temp path và log.

### Bài 2. Tính vùng buffer tham khảo

Có `proxy_buffer_size 16k;`, `proxy_buffers 8 16k;`, `proxy_busy_buffers_size 32k;`. Hỏi ước lượng tổng dung lượng nhóm buffer khi được dùng gần hết?

**Đáp án:** Khoảng `16 + 8 × 16 = 144 KiB` cho các vùng nêu trên. Không cộng thêm 32 KiB busy vì đó là giới hạn trên buffer đang có. Đây không phải RSS chính xác của mỗi request.

### Bài 3. File 2 GiB, max temp 256 MiB

```nginx
proxy_max_temp_file_size 256m;
```

**Câu hỏi:** Nginx luôn từ chối một download 2 GiB?

**Đáp án:** Không. Directive giới hạn file tạm dùng cho buffering theo phạm vi của nó, không đặt giới hạn tổng Content-Length của response. Nginx có thể tiếp tục truyền đồng thời điều tiết đọc upstream.

### Bài 4. SSE đến client chậm theo từng cụm

**Câu hỏi:** Nên kiểm tra gì trước khi tăng timeout?

**Đáp án:** Kiểm tra `proxy_buffering`, header `X-Accel-Buffering`, backend flush, compression và các proxy/CDN trung gian. Timeout chủ yếu xử lý khoảng không có I/O, không tự bắt Nginx flush sự kiện sớm.

### Bài 5. Tắt buffering là không dùng RAM?

**Đáp án:** Sai. Nginx vẫn dùng buffer socket và buffer nhận response, cùng bộ nhớ connection/TLS/module. `proxy_buffering off` chủ yếu giảm read-ahead và tránh cơ chế tempfile response buffering thông thường.

### Bài 6. Vì sao backend giữ request lâu khi client chậm?

**Đáp án:** Khi response buffering tắt hoặc tài nguyên buffer/temp đã tới giới hạn, Nginx có thể không đọc upstream nhanh; backpressure làm backend tiếp tục giữ kết nối và gửi dữ liệu theo nhịp client.

### Bài 7. Log file tạm và lỗi 502 có đồng nghĩa không?

**Đáp án:** Không. Cảnh báo buffer vào file tạm có thể xuất hiện khi request vẫn hoàn thành; 502 cần xem lỗi kết nối/giao thức upstream hoặc lỗi khác trong error log.

### Bài 8. Upload 500 MiB gây file tạm

**Câu hỏi:** Có nên chỉnh `proxy_max_temp_file_size` trước?

**Đáp án:** Không nếu file tạm xuất hiện do **request body upload**. Cần xem `client_body_temp_path`, `client_body_buffer_size` và `proxy_request_buffering`; đó là chiều dữ liệu khác.

### Bài 9. Vì sao chỉnh buffer lớn hơn có thể gây OOM?

**Đáp án:** RAM buffer tiềm năng tăng theo số response active. Nếu mỗi request có vùng buffer lớn hơn và tải đồng thời cao, tổng RAM có thể tăng đáng kể dù file tạm giảm. Cần đo cả RAM, disk và số request.

### Bài 10. Cache có giống file tạm của response?

**Đáp án:** Không. Cache có chính sách lưu và tái sử dụng giữa request; file tạm proxy buffering dùng để điều hòa việc gửi response hiện tại. `proxy_max_temp_file_size 0` không tự tắt mọi ghi đĩa do cache/store.

## 17. Checklist cấu hình trước khi triển khai

- [ ] Xác định loại endpoint: tải file, API JSON lớn, SSE, WebSocket hay gRPC.
- [ ] Biết mức response size và **số response lớn đồng thời**, không chỉ dung lượng file lớn nhất.
- [ ] Đã thử client chậm, client nhanh và client ngắt kết nối.
- [ ] Đã xác nhận `proxy_buffering` và header `X-Accel-Buffering` hiệu lực.
- [ ] Đã ghi rõ `proxy_buffer_size`, `proxy_buffers` và hiểu `proxy_busy_buffers_size` không phải bộ nhớ cộng thêm.
- [ ] Có chỗ chứa temp với đủ dung lượng/inode/quyền và không gây áp lực lên volume quan trọng.
- [ ] Đã hiểu `proxy_max_temp_file_size` không phải giới hạn response body.
- [ ] Đã phân biệt response temp với request body temp và proxy cache.
- [ ] Đã đo RAM/RSS, disk I/O, latency, request time và upstream time trong tải tương tự production.
- [ ] Đã kiểm tra lỗi header quá lớn, timeout, đầy đĩa và upstream đóng kết nối.
- [ ] Với SSE, đã kiểm tra sự kiện đến client theo thời gian thực qua mọi tầng proxy.
- [ ] Với TLS/HTTP2, đã tính số request/stream active và tài nguyên phụ trợ.
- [ ] Đã thử `nginx -t` và nạp đúng instance trước khi đối chiếu kết quả.
- [ ] Có kế hoạch theo dõi và cảnh báo dung lượng temp, memory và lỗi upstream sau triển khai.

## 18. Tổng kết

**Phản hồi lớn tạo áp lực tài nguyên chủ yếu khi tốc độ backend và client chênh lệch, đặc biệt với nhiều client chậm đồng thời.** Với `proxy_buffering on`, Nginx có thể đọc trước từ backend, giữ dữ liệu trong buffer RAM rồi spill xuống temporary file nếu cần. Với `proxy_buffering off`, Nginx chuyển tiếp theo nhịp client hơn, giảm áp lực file tạm nhưng có thể giữ upstream và backend bận lâu hơn.

Các directive `proxy_buffers`, `proxy_buffer_size`, `proxy_busy_buffers_size`, `proxy_temp_path`, `proxy_max_temp_file_size` và `proxy_temp_file_write_size` điều chỉnh những giới hạn khác nhau; **chúng không thay thế nhau**. Hãy lựa chọn dựa trên phép đo RAM, đĩa, I/O, timeout và số request đồng thời, không chỉ dựa vào kích thước một response.

## Tài liệu tham khảo

- [NGINX — ngx_http_proxy_module: proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)
- [NGINX — ngx_http_proxy_module: proxy_buffers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffers)
- [NGINX — ngx_http_proxy_module: proxy_max_temp_file_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_max_temp_file_size)
- [NGINX — ngx_http_proxy_module: proxy_temp_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_temp_path)
- [NGINX — ngx_http_proxy_module: proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [NGINX — ngx_http_core_module: client_body_temp_path](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_body_temp_path)
- [NGINX — ngx_http_proxy_module: proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path)
