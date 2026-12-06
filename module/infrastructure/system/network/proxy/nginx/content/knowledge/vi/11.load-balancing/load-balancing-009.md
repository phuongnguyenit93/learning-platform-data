# Chia sẻ trạng thái upstream giữa worker bằng zone trong Nginx

## 1. Bài toán: nhiều worker cùng cân bằng tải một nhóm backend

Trong module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, thuật toán cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Khi Nginx chạy **nhiều worker process**, câu hỏi quan trọng không chỉ là “request được đưa đến server nào?”, mà còn là **các worker có cùng nhìn thấy trạng thái của nhóm backend hay không?**

Giả sử Nginx có bốn worker và hai backend:

~~~text
                   Nginx master
                        |
           +------------+------------+------------+
           |            |            |            |
        worker 1     worker 2     worker 3     worker 4
           |            |            |            |
           +------------+------------+------------+
                                |
                          upstream app_pool
                           /          \
                app-1:3001             app-2:3002
~~~

Các worker độc lập xử lý các kết nối và request được giao. Nếu mỗi worker chỉ theo dõi bộ đếm kết nối, kết quả thử backend hoặc trạng thái thất bại trong phần dữ liệu riêng của mình, một worker có thể cho rằng app-1 đang quá tải hoặc lỗi, trong khi worker khác chưa có cùng thông tin.

Chỉ thị **zone** trong khối **upstream** khai báo **một vùng bộ nhớ chia sẻ (shared memory zone)**. Vùng này lưu cấu hình và trạng thái runtime của nhóm upstream có thể dùng chung giữa các worker của **cùng một Nginx instance**.

Ví dụ mở đầu:

~~~nginx
http {
    upstream app_pool {
        zone app_pool 64k;
        least_conn;

        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
~~~

**zone app_pool 64k;** tạo vùng nhớ tên **app_pool** với kích thước cấu hình **64 KiB** cho dữ liệu upstream dùng chung. Số **64k** chỉ mang tính ví dụ; vùng nhớ phải đủ chứa thông tin của tập server và những tính năng đang sử dụng.

**Thông điệp chính:** zone giúp **chia sẻ trạng thái của upstream giữa các worker**, chứ không có nghĩa tất cả dữ liệu, bộ nhớ, kết nối hay phiên người dùng trong Nginx đều được chia sẻ.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao nhiều worker cần trạng thái upstream nhất quán hơn trong một số thuật toán.
2. Dùng đúng cú pháp **zone <tên> <kích-thước>;** trong khối **upstream**.
3. Phân biệt **cấu hình upstream**, **trạng thái runtime**, **kết nối keepalive**, **session ứng dụng** và **cache**.
4. Mô tả tác động của zone tới **least_conn**, **max_conns**, thống kê lỗi thụ động, **max_fails** và **fail_timeout**.
5. Hiểu giới hạn chia sẻ: các worker của một Nginx instance, không tự lan sang máy hoặc container khác.
6. Quan sát backend thực tế qua log, thử tải nhiều kết nối và phân tích hiện tượng phân phối lệch.
7. Thận trọng với reload, thay đổi cấu hình, dynamic DNS, phiên bản Nginx và kế hoạch failover.

## 2. Upstream và worker: cấu hình giống nhau chưa chắc trạng thái giống nhau

### 2.1. Nginx master và worker

Trong mô hình Nginx phổ biến:

- **Master process** đọc cấu hình, quản lý vòng đời worker và việc nạp lại cấu hình.
- **Worker process** sử dụng event loop để xử lý kết nối, request và giao tiếp với upstream.
- Một client không “sở hữu” một worker cố định cho mọi request. Nhiều kết nối và các lần reconnect có thể được các worker khác nhau xử lý.
- Số worker được điều khiển bằng **worker_processes** ở cấp main; giá trị **auto** dựa trên thông tin CPU mà Nginx nhìn thấy.

Ví dụ:

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    upstream app_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location / {
            proxy_pass http://app_pool;
        }
    }
}
~~~

Cả worker 1 và worker 2 đều biết nhóm **app_pool** có hai server, bởi cấu hình được nạp để các worker thực thi. Nhưng việc **biết cùng danh sách server** không đồng nghĩa **cùng sử dụng một bộ đếm thay đổi theo thời gian**.

### 2.2. Cấu hình tĩnh và trạng thái runtime khác nhau

| Loại thông tin | Ví dụ | Tại sao cần phân biệt? |
| --- | --- | --- |
| Cấu hình nhóm | Hai backend **127.0.0.1:3001** và **:3002** | Được mô tả trong file cấu hình; không phải kết quả của request. |
| Thuật toán | **least_conn**, round robin hoặc **ip_hash** | Quy định cách chọn peer. |
| Trọng số cấu hình | **weight=2** | Đầu vào cho thuật toán phân phối. |
| Kết nối đang hoạt động | App-1 đang có 30 request/connection, app-2 có 5 | Thay đổi liên tục; hữu ích với **least_conn** và **max_conns**. |
| Thống kê lỗi/khả dụng thụ động | Số lần kết nối không thành công; peer tạm unavailable | Có thể ảnh hưởng server được chọn cho request tiếp theo. |
| Session người dùng | Dữ liệu đăng nhập trong RAM ứng dụng | **Không** phải trạng thái upstream do zone quản lý. |
| Cache HTTP | Response cache trong vùng/tệp cache Nginx | Thuộc cơ chế cache riêng, không phải zone upstream. |

**zone** giúp các worker dùng chung phần dữ liệu **cấu hình và trạng thái runtime của upstream group** theo khả năng của module/phiên bản. Nó không tạo một cơ sở dữ liệu ứng dụng, không đồng bộ mọi đối tượng trong bộ nhớ worker.

### 2.3. Không có zone: điều gì có thể xảy ra?

Xét **least_conn**: thuật toán ưu tiên backend đang có ít kết nối hoạt động hơn, có xét trọng số. Khi không sử dụng shared zone, các thông số kết nối và tình trạng peer có thể được duy trì trong phạm vi worker. Do đó mỗi worker có thể ra quyết định dựa trên **góc nhìn riêng**, chưa phản ánh đầy đủ kết nối do các worker khác đang giữ.

Giả sử hai worker cùng thấy:

~~~text
Worker A biết:
  app-1: 5 kết nối do A quản lý
  app-2: 2 kết nối do A quản lý

Worker B biết:
  app-1: 0 kết nối do B quản lý
  app-2: 6 kết nối do B quản lý
~~~

Với góc nhìn riêng, worker A có thể chọn app-2 còn worker B chọn app-1. Điều này **không nhất thiết sai** hay khiến Nginx ngừng hoạt động; cân bằng tải mặc định vẫn có thể hoạt động tốt. Nhưng khi cần quyết định dựa vào **tổng số kết nối hoạt động trong cùng Nginx instance**, dữ liệu chia sẻ cho phép các worker có góc nhìn nhất quán hơn.

## 3. Cú pháp zone và vị trí khai báo

### 3.1. Cú pháp chuẩn

~~~nginx
http {
    upstream <ten_nhom> {
        zone <ten_vung_nho> <kich_thuoc>;

        server <dia_chi_backend_1>;
        server <dia_chi_backend_2>;
    }
}
~~~

Một ví dụ thực tế:

~~~nginx
http {
    upstream catalog_nodes {
        zone catalog_state 128k;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name catalog.example.test;

        location /catalog/ {
            proxy_set_header Host $host;
            proxy_pass http://catalog_nodes;
        }
    }
}
~~~

Các thành phần:

| Thành phần | Vai trò |
| --- | --- |
| **upstream catalog_nodes** | Tên logic của nhóm server backend. |
| **zone** | Chỉ thị đăng ký một shared memory zone cho nhóm upstream. |
| **catalog_state** | Tên vùng nhớ chia sẻ; không phải hostname hay đường dẫn file. |
| **128k** | Dung lượng vùng nhớ, tính theo đơn vị kích thước Nginx hỗ trợ. |
| **server 10.20.1.11:8080** | Một backend cụ thể. |
| **proxy_pass http://catalog_nodes;** | Yêu cầu HTTP proxy sử dụng nhóm upstream này. |

Trong ví dụ, **catalog_nodes** và **catalog_state** được đặt khác tên cho dễ phân biệt; đặt chúng cùng tên cũng là cách thường gặp:

~~~nginx
upstream catalog_nodes {
    zone catalog_nodes 128k;
    server 127.0.0.1:3001;
    server 127.0.0.1:3002;
}
~~~

### 3.2. Ngữ cảnh hợp lệ

**zone là chỉ thị trong upstream** của HTTP upstream module. Không thể chuyển nó tùy ý sang server hoặc location:

~~~nginx
http {
    upstream app_pool {
        zone app_pool 64k;  # ĐÚNG
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;

        location / {
            # SAI: không khai báo zone ở location.
            # zone app_pool 64k;
            proxy_pass http://app_pool;
        }
    }
}
~~~

Khối **upstream** thuộc ngữ cảnh **http**. Nếu cấu hình dùng các tệp **include**, ngữ cảnh thực tế phụ thuộc **nơi include được khai báo**, không phụ thuộc tên thư mục trên đĩa.

### 3.3. Một số lưu ý về tên và dung lượng

- Tên shared memory zone là **định danh tài nguyên trong instance Nginx**, không phải cơ chế tự đồng bộ giữa nhiều server vật lý.
- Nên dùng tên có ý nghĩa như **catalog_state** hoặc **payments_upstream_state** để giảm nhầm lẫn khi đọc log và cấu hình.
- Dung lượng phải đủ chứa cấu trúc dữ liệu của nhóm. **64k/128k** là ví dụ minh họa, **không phải kích thước bắt buộc cho mọi dự án**.
- Một số cấu hình cho phép nhiều upstream group sử dụng chung tên vùng nhớ theo quy tắc của module, nhưng không nên làm vậy nếu không có mục đích rõ và chưa kiểm tra dung lượng, tương thích.
- Vùng nhớ này không chứa response body của mọi request; tăng kích thước zone không tự tăng tốc truyền file hay mở rộng số kết nối tới backend.

## 4. Shared memory zone hoạt động ở phạm vi nào?

Một cách hình dung:

~~~mermaid
flowchart TB
    MASTER["Nginx master"]
    Z["Shared memory zone<br/>catalog_state"]
    W1["Worker 1"]
    W2["Worker 2"]
    W3["Worker 3"]
    A["Backend A"]
    B["Backend B"]
    MASTER --> W1
    MASTER --> W2
    MASTER --> W3
    W1 <-->|"Đọc/cập nhật trạng thái"| Z
    W2 <-->|"Đọc/cập nhật trạng thái"| Z
    W3 <-->|"Đọc/cập nhật trạng thái"| Z
    W1 --> A
    W2 --> B
    W3 --> A
~~~

Trong mô hình này:

- **Shared zone** là vùng nhớ mà các worker **cùng một Nginx instance** có thể truy cập.
- Khi thuật toán hoặc logic upstream cập nhật trạng thái được chia sẻ, các worker khác có thể sử dụng dữ liệu đó cho những quyết định sau.
- Nginx sử dụng các cơ chế đồng bộ thích hợp khi cập nhật cấu trúc chia sẻ; người cấu hình không tự tạo mutex hoặc lập trình vùng nhớ.
- Vùng nhớ zone chỉ có kích thước hữu hạn. Nó không phải vùng lưu mọi request, mọi kết nối TCP hay nội dung của toàn bộ các ứng dụng.

### 4.1. Phạm vi chia sẻ không vượt qua một instance

Giả sử hệ thống có hai Nginx pod:

~~~text
                 Load balancer bên ngoài
                     /              \
              Nginx pod A         Nginx pod B
              zone app_state      zone app_state
               /      \            /      \
             app1    app2         app1    app2
~~~

Dù cả hai pod có cùng cấu hình **zone app_state 128k;**, đây vẫn là **hai vùng nhớ riêng** của hai tiến trình Nginx ở hai môi trường chạy khác nhau. Pod A không tự đồng bộ số kết nối, trạng thái lỗi hoặc trọng số đang hiệu lực với pod B thông qua chỉ thị zone.

Điều tương tự đúng với hai VM hoặc hai Nginx master instance riêng biệt trên cùng host. Muốn chia sẻ thông tin toàn cụm cần kiến trúc bên ngoài phù hợp, không chỉ đặt trùng tên zone.

### 4.2. Zone không phải tệp có thể sao chép

Bạn không nhìn thấy một tệp như **/var/cache/nginx/app_state** chứa dữ liệu upstream chỉ vì đã khai báo **zone app_state 128k;**. Đây là **shared memory** do Nginx quản lý. Không thể sao chép vùng nhớ đó sang máy khác như một file JSON để khôi phục trạng thái.

### 4.3. Zone không phải nơi quản lý session ứng dụng

Ví dụ người dùng đăng nhập, backend A lưu:

~~~text
session_id=abc123
user_id=42
expires=...
~~~

Trong RAM của backend A. Nếu Nginx chọn backend B cho request tiếp theo, **zone upstream không tự mang session này sang B**. Cần session store chung, cơ chế ứng dụng stateless hoặc phương án khác để giữ đúng hành vi đăng nhập.

## 5. least_conn: lợi ích khi có số kết nối dùng chung

**least_conn** chọn backend có ít kết nối đang hoạt động hơn theo quy tắc của thuật toán, có xét trọng số. Với nhiều worker, dùng shared zone giúp các worker cùng tham khảo trạng thái kết nối của upstream group thay vì chỉ nhìn phần đang được worker riêng quản lý.

Ví dụ:

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;
        least_conn;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
        server 10.20.1.13:8080;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
~~~

Giả sử tại một thời điểm, toàn Nginx có các kết nối hoạt động:

| Backend | Worker 1 | Worker 2 | Worker 3 | Tổng |
| --- | ---: | ---: | ---: | ---: |
| app-1 | 6 | 7 | 5 | **18** |
| app-2 | 4 | 1 | 3 | **8** |
| app-3 | 2 | 2 | 2 | **6** |

Nếu các backend có trọng số ngang nhau và vẫn khỏe, một lựa chọn theo **ít kết nối** sẽ ưu tiên nhóm có ít active connections hơn, ví dụ app-3. Bảng chỉ mô tả trạng thái tại một thời điểm; trong hệ thống thật, các giá trị thay đổi đồng thời và thuật toán còn có xử lý hòa, giới hạn peer và điều kiện khác.

Không nên suy ra rằng **mỗi lần chọn đều phải chọn chính xác backend có số request tồn đọng ít nhất** theo nghĩa ứng dụng: Nginx chủ yếu thấy **connection ở tầng proxy**, không biết CPU, số truy vấn database hoặc độ phức tạp nghiệp vụ của từng request.

### 5.1. Trường hợp request ngắn và request dài

Hai backend nhận cùng số request trong một phút có thể có số kết nối hoạt động rất khác nhau:

~~~text
Backend A:
  100 request rất ngắn, phản hồi nhanh
Backend B:
  100 request streaming hoặc giữ kết nối dài
~~~

**least_conn** có thể hữu ích khi thời gian giữ kết nối không đều. Shared zone làm trạng thái active connection có tính toàn cục hơn **trong phạm vi một Nginx instance**. Tuy nhiên với HTTP/2 và gRPC, cần phân biệt số connection và số stream/RPC: **một kết nối HTTP/2 có thể chuyên chở nhiều RPC**. Thuật toán không tự cung cấp bộ lập lịch theo CPU hay độ tốn kém của từng RPC.

### 5.2. Có bắt buộc kết hợp zone với least_conn không?

Không phải mọi cấu hình **least_conn** đều bắt buộc phải có zone để chạy. Nhưng khi nhiều worker cần thống kê kết nối nhất quán hơn, khai báo zone là một lựa chọn có ích. Quyết định cuối cùng nên dựa vào phiên bản Nginx, yêu cầu vận hành và kiểm thử dưới tải.

## 6. max_conns: khác biệt lớn giữa giới hạn theo worker và theo nhóm

**max_conns** của một dòng **server** trong upstream có thể giới hạn số kết nối **đang hoạt động** tới backend đó. Đây là trường hợp dễ thấy tác dụng của shared zone.

### 6.1. Không có zone

~~~nginx
http {
    upstream app_pool {
        server 127.0.0.1:3001 max_conns=20;
        server 127.0.0.1:3002 max_conns=20;
    }
}
~~~

Nếu không có shared memory zone cho upstream, giới hạn active connections theo **max_conns** được áp dụng **riêng trong từng worker**. Khi có bốn worker, việc đặt **max_conns=20** không đồng nghĩa toàn Nginx chỉ tạo tối đa 20 active connections đến backend 3001. Mỗi worker có thể có giới hạn của riêng nó.

Minh họa đơn giản, chỉ xét active connections được mỗi worker quản lý:

| Worker | Mức active tới backend 3001 có thể được tính theo cấu hình |
| --- | ---: |
| Worker 1 | Tối đa 20 |
| Worker 2 | Tối đa 20 |
| Worker 3 | Tối đa 20 |
| Worker 4 | Tối đa 20 |
| **Tổng lý thuyết trên bốn worker** | **Có thể tới 80 active connections** |

Con số này là **minh họa giới hạn theo worker**, không phải dự đoán chính xác tổng số TCP socket trong mọi thời điểm. Phân phối request, retry, keepalive và các điều kiện runtime cũng ảnh hưởng số lượng kết nối.

### 6.2. Có zone

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;

        server 127.0.0.1:3001 max_conns=20;
        server 127.0.0.1:3002 max_conns=20;
    }
}
~~~

Khi trạng thái upstream nằm trong shared zone, giới hạn **active connections** của server tương ứng có thể được áp dụng cho **toàn bộ nhóm worker trong cùng Nginx instance**, thay vì nhân lên theo từng worker.

| Điều kiện | Cách hiểu giới hạn max_conns=20 |
| --- | --- |
| Không có zone | Giới hạn active connections tới backend thường tính **trên từng worker**. |
| Có zone | Giới hạn active connections được phối hợp **giữa các worker trong instance**. |
| Có upstream keepalive | Tổng số TCP socket thực tế có thể **lớn hơn max_conns** vì còn idle keepalive connections. |
| Có nhiều Nginx instance | Mỗi instance có zone và giới hạn riêng; không có giới hạn tập trung xuyên cụm. |

**Điểm cực kỳ quan trọng:** **max_conns không phải hạn mức cứng cho tổng tất cả TCP socket**. Theo hành vi của HTTP upstream module, khi có idle keepalive connections ở nhiều worker hoặc thêm nhiều Nginx instance, tổng số kết nối tới backend vẫn có thể vượt con số **max_conns**. Muốn bảo vệ backend, cần phối hợp giới hạn kết nối của backend, tài nguyên và capacity planning.

### 6.3. Một ví dụ bảo vệ backend có tài nguyên hạn chế

~~~nginx
http {
    upstream report_service {
        zone report_service 128k;
        least_conn;

        server 10.20.1.11:8080 max_conns=50;
        server 10.20.1.12:8080 max_conns=50;
    }

    server {
        listen 8080;

        location /reports/ {
            proxy_connect_timeout 3s;
            proxy_read_timeout 60s;
            proxy_pass http://report_service;
        }
    }
}
~~~

Mục tiêu là tránh để từng worker riêng lẻ nghĩ rằng nó có thể tạo tối đa 50 active connections đến cùng một backend mà không xét các worker khác. Tuy nhiên, khi cả hai backend đạt ngưỡng hoặc không khả dụng, request có thể bị lỗi hoặc cần cơ chế hàng đợi phù hợp; zone không tự tạo hàng đợi vô hạn.

**Rate limiting** theo số request/giây bằng **limit_req** là một bài toán khác. **max_conns** của upstream không thay thế cho giới hạn request từ client và quota ứng dụng.

## 7. Trạng thái lỗi thụ động: max_fails và fail_timeout

Nginx có cơ chế ghi nhận những lần giao tiếp upstream không thành công và tạm coi một backend không khả dụng theo quy tắc của module.

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;

        server 10.20.1.11:8080 max_fails=2 fail_timeout=10s;
        server 10.20.1.12:8080 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_next_upstream error timeout;
            proxy_pass http://app_pool;
        }
    }
}
~~~

Trong ví dụ:

- **max_fails=2**: số lần thử thất bại được tính trong khoảng do **fail_timeout** quy định trước khi peer có thể bị coi là unavailable.
- **fail_timeout=10s**: vừa là cửa sổ xem xét số thất bại, vừa là khoảng thời gian peer có thể bị tạm loại sau khi đạt ngưỡng.
- **proxy_next_upstream error timeout**: nêu một số điều kiện cho phép thử upstream khác; các loại lỗi được tính là “unsuccessful attempt” phụ thuộc quy tắc của module.
- **zone**: cho phép thông tin trạng thái runtime của nhóm, gồm những trạng thái phục vụ cơ chế thất bại thụ động, được chia sẻ giữa worker theo hỗ trợ của upstream module.

### 7.1. Không có zone: góc nhìn thất bại có thể lệch

Giả sử app-1 ngắt kết nối khi worker A thử. Worker A ghi nhận lỗi. Nếu trạng thái peer và bộ đếm lỗi chưa được chia sẻ, worker B có thể chưa biết về sự kiện đó và vẫn thử app-1.

Khi có shared zone, các worker có thể phối hợp qua cùng trạng thái nhóm. Điều này giúp quyết định loại tạm thời và thử lại backend nhất quán hơn. **Nhưng zone không khiến Nginx phát hiện lỗi trước khi request thật gặp lỗi**.

### 7.2. Passive failure không phải active health check

~~~text
Passive:
  Có request thật -> Nginx thử backend -> xảy ra lỗi -> ghi nhận
  -> có thể tạm loại backend nếu đạt điều kiện

Active:
  Một bộ health-check chủ động gửi probe định kỳ tới /health
  -> phân tích kết quả -> cập nhật tình trạng backend
~~~

**zone không tự bật active health check**. Một số giải pháp/phiên bản Nginx cung cấp thêm health-check chủ động hoặc API quản lý upstream theo tính năng được hỗ trợ; điều đó không đồng nghĩa Nginx Open Source mặc định có tất cả những chức năng đó.

### 7.3. HTTP 404 và 500 có bị tính là backend lỗi không?

Không phải mọi status HTTP từ backend đều khiến peer bị coi là không khỏe:

- Lỗi kết nối, timeout và các lỗi giao tiếp nhất định thường được tính là unsuccessful attempt theo quy tắc của **proxy_next_upstream**.
- Một số status như HTTP 500 có thể được tính tùy cấu hình điều kiện **proxy_next_upstream**.
- Những phản hồi ứng dụng như **404** không phải bằng chứng backend đã chết và thường không được tính làm lỗi peer kiểu này.

Vì vậy, nếu backend trả HTTP 200 nhưng payload JSON sai, hoặc trả 404 do route không tồn tại, **zone không phát hiện “sai nghiệp vụ”**. Cần application monitoring/health assessment độc lập.

### 7.4. Giới hạn với nhóm chỉ có một server

Các thông số **max_fails** và **fail_timeout** có hành vi đặc biệt khi nhóm upstream chỉ có một server: Nginx không thể cứ tạm loại server duy nhất rồi chuyển sang server khác. Đừng dùng lab một backend để kết luận chính xác cách loại peer trong một cụm có nhiều backend.

## 8. zone không phải keepalive pool dùng chung

Nginx có thể duy trì các kết nối upstream nhàn rỗi để tái sử dụng, giảm chi phí mở TCP connection mới. Tuy nhiên, **upstream keepalive cache** được quản lý ở phạm vi worker; không tự trở thành một pool connection toàn instance chỉ vì có zone.

Ví dụ:

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;

        keepalive 32;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_pass http://app_pool;
        }
    }
}
~~~

Trong ví dụ, **keepalive 32** là tham số cho số kết nối upstream **nhàn rỗi được giữ lại trong cache của mỗi worker** theo cấu hình module; nó **không có nghĩa toàn bộ bốn worker cùng sở hữu duy nhất 32 idle TCP connections**.

| Tài nguyên | Chia sẻ bằng upstream zone? |
| --- | --- |
| Cấu hình và trạng thái runtime của upstream group theo module hỗ trợ | **Có** |
| Thông tin active connection dùng trong lựa chọn/giới hạn peer | **Có**, theo cơ chế shared zone |
| Trạng thái thất bại thụ động của peer | **Có thể dùng chung**, theo module/phiên bản |
| Idle upstream keepalive cache của từng worker | **Không** |
| Kết nối TCP client đang gắn với worker | **Không** |
| Kết nối WebSocket đã nâng cấp và đang hoạt động | **Không** |
| Session ứng dụng nằm trong RAM backend | **Không** |
| Response cache của **proxy_cache** | **Không thuộc vùng nhớ upstream này** |

Nginx có những **shared memory zone của các module khác**, ví dụ bộ nhớ metadata cache hoặc vùng giới hạn request, nhưng không nên nhầm chúng với upstream zone.

## 9. Zone liên quan thế nào đến round robin, ip_hash và hash consistent?

### 9.1. Round robin

Round robin là cơ chế chọn backend mặc định trong HTTP upstream. Có hay không có zone, Nginx vẫn có thể phân phối request. Zone không tự đổi round robin thành thuật toán “cân bằng theo CPU” hoặc “ít request nhất”.

~~~nginx
upstream web_nodes {
    zone web_nodes 128k;

    server 10.20.1.11:8080 weight=2;
    server 10.20.1.12:8080 weight=1;
}
~~~

Giá trị **weight** ảnh hưởng cơ hội phân phối theo thuật toán; không đảm bảo đúng tỷ lệ request bất kỳ trong khoảng rất ngắn hoặc khi backend không khỏe.

### 9.2. ip_hash

~~~nginx
upstream sticky_nodes {
    zone sticky_nodes 128k;
    ip_hash;

    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
}
~~~

**ip_hash** chọn backend theo khóa địa chỉ IP client: với IPv4 thường dùng ba octet đầu; với IPv6 dùng toàn bộ địa chỉ. Zone có thể giúp phối hợp trạng thái peer giữa worker, nhưng **không biến ip_hash thành session store chung**, không bảo đảm khách hàng luôn có cùng IP, cũng không duy trì session khi backend bị mất.

Đặc biệt nếu Nginx đứng sau load balancer, **$remote_addr** có thể là IP load balancer. Muốn ip_hash dựa trên client IP hiệu lực cần xác định **RealIP/trusted proxies** đúng. Việc chia sẻ trạng thái upstream **không xác thực được X-Forwarded-For**.

### 9.3. hash ... consistent

~~~nginx
upstream key_nodes {
    zone key_nodes 128k;
    hash $request_uri consistent;

    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
}
~~~

Đây chỉ là ví dụ băm theo URI, **không phải thiết kế session affinity theo người dùng**. Cơ chế consistent hashing có thể giảm số khóa bị chuyển backend khi thêm/bớt node so với một số kiểu băm thông thường, nhưng **vẫn có remapping** và zone cũng không làm dữ liệu ứng dụng tự di chuyển.

Nếu cần session persistence thật, nên tách quyết định route khỏi lưu trữ session, cân nhắc kho trạng thái chung hoặc token được xác thực.

## 10. Dynamic DNS và khả năng thay đổi upstream ở runtime

Một số hệ thống không gắn backend với IP cố định mà dùng **DNS/service discovery**. Chẳng hạn tên **api.internal.example** có thể thay IP khi pod được tạo hoặc thay thế.

Nên phân biệt hai cơ chế:

| Cơ chế | Cách thường hoạt động | Vai trò của zone |
| --- | --- | --- |
| Tên backend tĩnh trong cấu hình | Hostname thường được phân giải khi Nginx nạp cấu hình | Zone có thể chia sẻ trạng thái upstream, nhưng **không tự làm DNS refresh**. |
| Cập nhật thành viên upstream bằng cơ chế runtime được hỗ trợ | Nginx phải lưu/cập nhật cấu hình backend ở trạng thái runtime | Các tính năng cập nhật động nhất định yêu cầu hoặc sử dụng shared zone. |
| **proxy_pass** chứa biến và **resolver** | Nginx có thể phân giải hostname lúc runtime theo cơ chế resolver | Đây là cách chọn đích có ngữ nghĩa riêng; không đồng nghĩa chỉ cần **zone** là đủ. |

Một số phiên bản/edition Nginx hỗ trợ khai báo **resolve** trên server upstream cùng **resolver** và shared zone để cập nhật địa chỉ. Phạm vi hỗ trợ đã thay đổi theo phiên bản và gói phân phối, nên trước khi dùng cần đối chiếu tài liệu **của đúng phiên bản đang chạy**.

Điều không thay đổi là:

- **zone không phải một DNS resolver**;
- **zone không phải hệ thống phát hiện backend tự động**;
- không thể đảm bảo hot reload hay cập nhật membership chỉ bằng khai báo vùng nhớ.

Nếu khi backend đổi IP mà vẫn thấy lỗi 502, phải kiểm tra cách phân giải hostname, thời điểm Nginx nạp/cập nhật địa chỉ, trạng thái backend và log, không mặc định tăng zone size để sửa.

## 11. Thay đổi cấu hình, reload và vòng đời shared state

Khi chỉnh upstream, quy trình thông thường:

~~~bash
# Kiểm tra cú pháp và điều kiện tải cấu hình.
sudo nginx -t

# Xem cấu hình thực tế sau các lệnh include.
sudo nginx -T

# Chỉ reload nếu kiểm tra thành công.
sudo nginx -s reload
~~~

Reload hợp lệ tạo một thế hệ worker mới để xử lý cấu hình mới trong khi worker cũ kết thúc những kết nối đang có theo cơ chế graceful reload. Ở giai đoạn chuyển đổi, các thế hệ worker có thể cùng tồn tại trong thời gian ngắn.

### 11.1. Điều gì xảy ra với zone khi reload?

Các vùng shared memory có tên và cấu hình tương thích **có thể được tái sử dụng hoặc quản lý qua quá trình reload theo cơ chế Nginx**. Tuy nhiên, không nên coi **zone** là kho trạng thái bền vững được cam kết lưu tất cả bộ đếm qua mọi lần thay đổi, nâng cấp binary hoặc restart.

- **Restart hoàn toàn:** các bộ đếm runtime trong vùng nhớ của instance cũ không phải dữ liệu lưu trữ bền vững cho instance mới.
- **Reload:** Nginx có cơ chế quản lý shared zones giữa các chu kỳ cấu hình, nhưng tương thích tên/kích thước/cấu trúc và thay đổi upstream có thể ảnh hưởng khả năng duy trì trạng thái.
- **Thay membership/weight:** dù vùng nhớ được giữ, kết quả chọn backend và trạng thái cân bằng vẫn có thể thay đổi.
- **Nhiều instance/pod:** restart pod A không chuyển vùng nhớ của A sang pod B.

Nếu nghiệp vụ yêu cầu không mất session, không đếm sai giao dịch hoặc có lịch sử sức khỏe backend nhiều ngày, phải lưu các trạng thái đó ở hệ thống phù hợp chứ không dựa vào zone.

### 11.2. Rollout cẩn thận

Một quy trình thay đổi an toàn:

1. Xác nhận version Nginx, danh sách server backend và ngữ cảnh cấu hình.
2. Dùng **nginx -t** kiểm tra cú pháp, tên zone và kích thước.
3. Chỉ thực hiện reload sau khi đã có cơ chế rollback nếu backend hoặc route thay đổi.
4. Quan sát response status, **$upstream_addr**, kết nối backend và lỗi upstream sau reload.
5. Với các kết nối dài (WebSocket/streaming), kiểm tra hành vi chuyển đổi worker và đóng kết nối khi hết thời gian.
6. Không kết luận một vài request thành công nghĩa là state đã được giữ nguyên ở mọi worker.

## 12. Sizing vùng nhớ và ảnh hưởng hiệu năng

Zone nằm trong shared memory, vì vậy kích thước là một phần của kế hoạch tài nguyên Nginx. Nhưng không có một con số **64k** hay **128k** đúng cho tất cả số backend, mọi phiên bản và mọi tính năng.

### 12.1. Vùng nhớ chứa gì?

Ở cấp khái niệm, shared upstream zone cần chỗ cho dữ liệu biểu diễn nhóm server và trạng thái runtime liên quan. Nhu cầu có thể thay đổi theo:

- Số lượng server và địa chỉ peer được khai báo hoặc phân giải.
- Số nhóm upstream cùng dùng tài nguyên.
- Các trường trạng thái và thuật toán đang sử dụng.
- Tính năng runtime/dynamic được hỗ trợ bởi phiên bản Nginx.
- Các thay đổi membership hoặc việc triển khai cấu hình khác.

Zone **không phải** buffer toàn bộ request/response body. Không dự toán dung lượng zone bằng cách nhân tổng kích thước file upload với số kết nối.

### 12.2. Dấu hiệu zone quá nhỏ

Nếu dung lượng không đủ, **nginx -t**, lần khởi động/reload hoặc hoạt động của một tính năng động có thể báo lỗi liên quan tới vùng shared memory/không thể phân bổ bộ nhớ. Cần đọc thông báo cụ thể, xác nhận số peer và tính năng yêu cầu vùng nhớ, rồi tăng dung lượng hợp lý và kiểm thử lại.

Đừng tăng mọi zone lên mức rất lớn “cho chắc” nếu không có nhu cầu: shared memory là tài nguyên hệ thống và việc sửa cấu hình vùng nhớ có thể ảnh hưởng reload/triển khai.

### 12.3. Zone có làm mọi request nhanh hơn không?

Không có bảo đảm như vậy. Shared memory giảm sự khác biệt góc nhìn trạng thái giữa các worker trong một số tình huống, nhưng truy cập trạng thái dùng chung cũng có chi phí đồng bộ. Lợi ích thực tế phụ thuộc:

- Số lượng worker.
- Số kết nối tới upstream và độ lệch thời gian xử lý request.
- Thuật toán (least_conn, round robin, ip_hash...).
- Tần suất backend lỗi/thay đổi.
- Cách đo hiệu năng và phân bố lưu lượng.

Cần quan sát **latency p95/p99**, lỗi 5xx, số active connections trên từng backend, CPU Nginx/backend và tải thực; không nên chỉ đo throughput một phép thử rồi kết luận zone tốt hay xấu.

## 13. Lab: so sánh nhóm upstream có zone và không có zone

Lab này dựng **một Nginx instance** có nhiều worker, hai backend echo HTTP và **hai upstream group** trỏ đến cùng cặp backend. Một nhóm có zone, một nhóm không có zone. Mục đích là quan sát cấu hình, routing và log trước khi chạy bài thử nhiều kết nối.

Giả định các cổng **8080**, **9001**, **9002** chưa bị chiếm; các đường dẫn log được Nginx cho phép ghi. Ví dụ này chỉ dùng trong môi trường lab, **không triển khai trực tiếp vào production**.

### 13.1. Cấu hình hoàn chỉnh

~~~nginx
worker_processes 4;

events {
    worker_connections 2048;
}

http {
    log_format upstream_lab
        'remote=$remote_addr request="$request" '
        'status=$status upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect_time="$upstream_connect_time" '
        'response_time="$upstream_response_time" '
        'request_time=$request_time';

    # Nhóm 1: sử dụng shared zone.
    upstream shared_nodes {
        zone shared_nodes 128k;
        least_conn;

        server 127.0.0.1:9001 max_conns=10
               max_fails=2 fail_timeout=10s;
        server 127.0.0.1:9002 max_conns=10
               max_fails=2 fail_timeout=10s;
    }

    # Nhóm 2: không khai báo zone, để đối chiếu.
    upstream local_nodes {
        least_conn;

        server 127.0.0.1:9001 max_conns=10
               max_fails=2 fail_timeout=10s;
        server 127.0.0.1:9002 max_conns=10
               max_fails=2 fail_timeout=10s;
    }

    server {
        listen 127.0.0.1:8080;
        server_name balancing.lab.test;
        access_log /var/log/nginx/upstream-lab.log upstream_lab;

        location = /health {
            default_type text/plain;
            return 200 "proxy-ok";
        }

        # Với proxy_pass có URI "/", prefix /shared/ bị bỏ.
        location /shared/ {
            proxy_set_header Host $host;
            proxy_pass http://shared_nodes/;
        }

        # Tương tự, prefix /local/ bị bỏ.
        location /local/ {
            proxy_set_header Host $host;
            proxy_pass http://local_nodes/;
        }
    }

    # Backend giả lập 1 bằng Nginx.
    server {
        listen 127.0.0.1:9001;
        server_name backend-one.lab.test;

        location = /whoami {
            default_type text/plain;
            return 200 "backend=app-1\n";
        }
    }

    # Backend giả lập 2 bằng Nginx.
    server {
        listen 127.0.0.1:9002;
        server_name backend-two.lab.test;

        location = /whoami {
            default_type text/plain;
            return 200 "backend=app-2\n";
        }
    }
}
~~~

Giải thích:

- **worker_processes 4** cố tình đặt bốn worker để làm nổi bật phạm vi chia sẻ. Máy lab phải đủ tài nguyên; đây không phải khuyến nghị đặt bốn worker cho mọi máy.
- **shared_nodes** dùng **zone shared_nodes 128k**.
- **local_nodes** không dùng zone.
- Cả hai nhóm cùng dùng **least_conn** và **max_conns=10** để có cơ sở so sánh.
- **/shared/whoami** và **/local/whoami** đều chuyển tới backend theo URI **/whoami**, do **proxy_pass .../** bỏ prefix ngoài.
- Hai backend được mô phỏng bằng hai server trả định danh khác nhau. Vì chạy trên cùng máy và cùng instance Nginx, lab minh họa nguyên lý; nó không mô phỏng đầy đủ lỗi phần cứng hoặc tải CPU của backend độc lập.

### 13.2. Kiểm tra các bước cơ bản

~~~bash
# Kiểm tra cú pháp trước khi reload.
sudo nginx -t

# Kiểm tra file cấu hình hiệu lực, bao gồm include.
sudo nginx -T

# Chỉ reload sau khi kiểm tra thành công.
sudo nginx -s reload

# Nginx tự trả health.
curl -i -H 'Host: balancing.lab.test' \
  http://127.0.0.1:8080/health

# Truy cập qua nhóm có zone.
curl -i -H 'Host: balancing.lab.test' \
  http://127.0.0.1:8080/shared/whoami

# Truy cập qua nhóm không zone.
curl -i -H 'Host: balancing.lab.test' \
  http://127.0.0.1:8080/local/whoami
~~~

Cả hai nhánh có thể trả nội dung **backend=app-1** hoặc **backend=app-2**. **Không thể chỉ nhìn một response mà biết vùng trạng thái có được chia sẻ hay không.** Điều cần xác nhận đầu tiên là cả hai nhóm được khai báo đúng, Nginx tải cấu hình thành công và log ghi rõ địa chỉ upstream.

### 13.3. Thử nhiều request và đọc log

~~~bash
# Lặp request để quan sát lựa chọn backend (không phải benchmark).
for i in 1 2 3 4 5 6 7 8; do
  curl -sS -H 'Host: balancing.lab.test' \
    http://127.0.0.1:8080/shared/whoami
  echo
done

# So sánh với nhóm không zone.
for i in 1 2 3 4 5 6 7 8; do
  curl -sS -H 'Host: balancing.lab.test' \
    http://127.0.0.1:8080/local/whoami
  echo
done

# Đọc các upstream thực sự được chọn.
sudo tail -f /var/log/nginx/upstream-lab.log
~~~

**Kết quả của các lệnh tuần tự trên không thể chứng minh khác biệt max_conns giữa các worker**: mỗi request echo hoàn thành quá nhanh, các worker có thể không giữ nhiều active connections cùng lúc. Đừng kết luận rằng zone vô tác dụng chỉ vì số request chọn app-1 và app-2 trông tương tự nhau.

### 13.4. Thử có tải đồng thời

Để đo ý nghĩa **least_conn/max_conns**, cần một backend thật có endpoint giữ request đủ lâu hoặc có workload xử lý chậm. Sau đó:

1. Đưa traffic đồng thời qua **/shared/** và **/local/** trong hai lượt tách biệt để không làm hai upstream group ảnh hưởng lẫn nhau.
2. Đo active upstream connections ở backend và request rate/error theo node.
3. Dùng cùng số worker, cùng số kết nối đồng thời, cùng cỡ request.
4. So số connection/thời điểm vượt ngưỡng **max_conns** theo worker và tổng instance, lưu ý idle keepalive có thể vượt giới hạn active.
5. So tỷ lệ lỗi/retry và latency để nhận biết chi phí hoặc lợi ích của shared state.

Nếu dùng công cụ load test, chỉ gửi tải vào hệ thống lab có quyền kiểm soát, tăng dần để không gây cạn tài nguyên host. Không nên mô phỏng lỗi backend bằng cách giết tiến trình quan trọng trên máy đang phục vụ người dùng.

### 13.5. Mô phỏng backend lỗi một cách an toàn

Với một backend test độc lập, có thể chủ động dừng hoặc đưa vào trạng thái unavailable theo phương án đã chuẩn bị. Quan sát **$upstream_addr**, **$upstream_status** và error log để thấy Nginx thử backend còn lại ra sao.

Trong lab echo trên cùng instance như cấu hình trên, **dừng cả Nginx sẽ dừng luôn proxy và cả hai backend giả lập**, không phải phép thử failover có ý nghĩa. Muốn kiểm tra lỗi từng backend, hãy dùng hai backend độc lập hoặc một môi trường container lab tách biệt và được kiểm soát.

## 14. Quan sát trạng thái upstream và giới hạn của logging

Một log format hỗ trợ kiểm tra cơ chế phân phối:

~~~nginx
http {
    log_format upstream_observe
        'client=$remote_addr '
        'request="$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_header="$upstream_header_time" '
        'upstream_response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/upstream-observe.log upstream_observe;
}
~~~

Các biến:

| Biến | Dùng để làm gì? |
| --- | --- |
| **$upstream_addr** | Biết backend nào đã được thử hoặc chọn; có thể gồm nhiều địa chỉ khi retry. |
| **$upstream_status** | HTTP status nhận từ upstream, có thể có nhiều giá trị. |
| **$upstream_connect_time** | Thời gian thiết lập kết nối đến upstream theo cách Nginx đo. |
| **$upstream_header_time** | Thời gian liên quan tới nhận response header từ upstream. |
| **$upstream_response_time** | Thời gian liên quan tới nhận response upstream. |
| **$request_time** | Thời gian xử lý request tổng thể tại Nginx. |
| **$remote_addr** | Địa chỉ client Nginx đang sử dụng, có thể chịu ảnh hưởng của RealIP. |
| **$status** | Status cuối Nginx trả về client. |

Những biến trên giúp **suy ra hành vi**, nhưng log access **không phải giao diện liệt kê đầy đủ mọi trường trong shared zone**. Ví dụ **$upstream_addr** có thể cho biết server được thử, song không đọc trực tiếp được tổng biến đếm active connections mọi thời điểm.

**stub_status** (nếu module được bật/cấu hình) cung cấp số liệu tổng quan về kết nối của Nginx, không nên nhầm với API hiển thị health/connection count chi tiết của từng upstream peer. Một số phiên bản/edition và giải pháp quan sát bổ sung có khả năng hiển thị thống kê upstream khác nhau.

Để kết luận zone có giúp giảm lệch trạng thái hay không, cần kết hợp **access log, error log, số liệu backend, concurrency và test methodology**, không chỉ một dòng log của Nginx.

### 14.1. Ghi log có chọn lọc

Không bật log nhạy cảm toàn bộ header Authorization, cookie hoặc request body khi kiểm thử. Địa chỉ IP có thể là dữ liệu cá nhân. Hãy đặt thời gian lưu, phạm vi truy cập và cơ chế ẩn thông tin phù hợp với chính sách của hệ thống.

## 15. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| **"zone" directive is not allowed here** | Đặt zone ngoài khối upstream hoặc sai module/ngữ cảnh | Đưa zone vào upstream thuộc http, chạy **nginx -t**. |
| Nginx báo lỗi cấp phát shared memory | Vùng zone nhỏ, thiếu tài nguyên hoặc cấu hình không tương thích | Xem thông báo chính xác, số peer/tính năng và kích thước zone. |
| Thêm zone nhưng phân phối vẫn lệch | Thuật toán không cân bằng theo tải, backend không đồng đều, NAT, request dài | Đo request/connection theo node và cách chọn upstream. |
| **max_conns** tưởng 20 nhưng thấy nhiều TCP socket hơn 20 | Idle keepalive connections, nhiều instance hoặc hiểu nhầm active vs total | Đếm active/idle theo worker và instance; đối chiếu log và backend. |
| Không có zone, giới hạn kết nối bị nhân theo worker | max_conns được tính riêng trong từng worker | Kiểm tra số worker, active connections và cấu hình upstream. |
| Backend lỗi nhưng một số request vẫn thử node lỗi | Passive failure chưa đạt ngưỡng, không có shared state, thời điểm lỗi khác nhau | Xem **max_fails**, **fail_timeout**, **proxy_next_upstream**, upstream log. |
| Thêm zone nhưng không có health-check HTTP định kỳ | Zone không tự bật active health check | Xác định tính năng/edition health-check được hỗ trợ, thiết kế monitoring. |
| Tăng zone size không giúp DNS cập nhật IP | Zone không phải DNS resolver | Kiểm tra cách phân giải hostname và hỗ trợ **resolve/resolver** theo phiên bản. |
| Hai Nginx pod có zone cùng tên nhưng chọn peer khác nhau | Shared zone chỉ trong một instance | So sánh trạng thái/log của từng pod; không giả định đồng bộ cluster. |
| Sau restart, đếm lỗi/kết nối khác trước | Vùng nhớ runtime không phải persistent store | Kiểm tra thời điểm restart/reload và dựa vào monitoring ngoài Nginx. |
| Session người dùng mất khi node thay đổi | Zone không đồng bộ session backend | Xây dựng session store chung hoặc thiết kế stateless. |
| WebSocket/RPC dài khiến tải lệch | Đếm connection không phản ánh đầy đủ số RPC hay CPU | Đo active connections, stream/RPC, CPU và workload ở backend. |
| **nginx -t** qua nhưng proxy 502/504 | Cú pháp hợp lệ, backend lại không sẵn sàng, DNS hoặc timeout | Xem error log, kiểm tra backend trực tiếp và trạng thái upstream. |

Quy trình gỡ lỗi có thứ tự:

1. **Xác định Nginx instance nào** phục vụ request: pod/VM, listener, virtual host và location.
2. **Xem cấu hình thực tế** qua **nginx -T**; xác nhận zone đúng khối upstream mà proxy_pass đang gọi.
3. **Xác định số worker** và thuật toán đang dùng.
4. **Kiểm tra peer/backends**: địa chỉ, quyền kết nối, timeout và health.
5. **Đọc access/error log**: backend nào được chọn, status, retry và lỗi kết nối.
6. **Đo đồng thời**: active connections theo backend, số request và CPU/tải thực.
7. **Phân biệt phạm vi**: shared giữa worker một instance hay đang có nhiều instance độc lập.
8. **Thử thay đổi có kiểm soát**, quan sát trước/sau và giữ phương án rollback.

## 16. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Nhận diện thông tin nào chia sẻ

Hệ thống có bốn Nginx worker, một upstream group dùng **zone app_pool 128k**, hai backend A/B và các request WebSocket.

Hãy phân loại những thông tin sau thành **chia sẻ bởi upstream zone**, **chỉ thuộc worker/kết nối**, hoặc **thuộc ứng dụng/cơ chế khác**:

- Số active connections dùng để chọn peer/giới hạn.
- Một idle TCP keepalive connection cụ thể đã mở.
- Thống kê lỗi thụ động của peer.
- Session người dùng trong RAM backend A.
- HTTP response body trong proxy cache.
- WebSocket connection đã nâng cấp đang do worker 2 giữ.
- Cấu hình weight và danh sách backend của upstream group.

Giải thích tại sao không thể dùng upstream zone để chuyển một WebSocket đang mở từ worker 2 sang worker 3.

### Bài 2. Tính ý nghĩa của max_conns

Cho cấu hình:

~~~nginx
worker_processes 4;

events {
    worker_connections 1024;
}

http {
    upstream app_pool {
        server 127.0.0.1:3001 max_conns=15;
        server 127.0.0.1:3002 max_conns=15;
    }
}
~~~

1. Nếu không có zone, **max_conns=15** áp dụng theo phạm vi nào?
2. Nếu thêm **zone app_pool 128k;**, phạm vi của giới hạn active connections thay đổi ra sao?
3. Vì sao tổng số TCP socket ở backend vẫn có thể vượt 15 nếu dùng upstream keepalive?
4. Khi có hai Nginx instance độc lập, con số 15 có tự trở thành giới hạn toàn cụm không?

### Bài 3. Quan sát least_conn

Ba worker quản lý các active connections:

| Backend | Worker A | Worker B | Worker C |
| --- | ---: | ---: | ---: |
| app-1 | 7 | 2 | 1 |
| app-2 | 1 | 5 | 2 |

1. Tính tổng kết nối tới app-1 và app-2.
2. Nếu mỗi worker chỉ thấy kết nối của mình, lựa chọn của A/B/C có thể khác nhau như thế nào?
3. Khi có shared zone và hai backend cùng weight, xu hướng chọn backend nào?
4. Vì sao không thể dùng con số connection để suy ra backend nào chắc chắn có CPU thấp hơn?

### Bài 4. Khác nhau giữa passive và active health

Backend A đã ngừng lắng nghe cổng TCP, B vẫn khỏe.

- Với **max_fails=2 fail_timeout=10s**, khi nào Nginx có thể coi A là unavailable?
- Zone giúp các worker dùng chung loại thông tin nào?
- Zone có tự gửi GET /health định kỳ không?
- Vì sao HTTP 404 do ứng dụng trả không đồng nghĩa peer bị đánh dấu failed?
- Khi A quay lại, vì sao vẫn cần quan sát response và dữ liệu nghiệp vụ?

### Bài 5. Nhiều pod và thay backend

Có hai pod Nginx cùng khai báo **zone app_pool 128k** và trỏ đến các backend giống nhau. Khi app-1 bị lỗi, pod A ghi nhận lỗi trước, pod B chưa có request nào thất bại.

1. Vì sao zone của pod A không cập nhật trực tiếp zone của pod B?
2. Cần cơ chế gì để đo health toàn hệ thống?
3. Nếu ứng dụng dùng session trong RAM backend, zone có giải quyết việc mất session khi failover không?
4. Khi rolling update hai pod, cần kiểm tra những số liệu nào trước khi kết luận hệ thống ổn định?

### Câu hỏi kiểm tra nhanh

1. Chỉ thị **zone** được đặt ở đâu trong cấu hình HTTP Nginx?
2. **zone app_pool 128k;** có yêu cầu tên zone trùng tên upstream không?
3. Zone dùng để buffer toàn bộ response/request body hay để lưu trạng thái upstream?
4. Không có zone, **max_conns** thường được tính theo mỗi worker hay toàn instance?
5. Có zone, **max_conns** có giới hạn tất cả idle keepalive sockets không?
6. **least_conn** có tự đo CPU của backend không?
7. **max_fails/fail_timeout** là passive health tracking hay active health check?
8. Zone có tự refresh DNS khi bản ghi backend đổi không?
9. Hai Nginx container có cùng tên zone có tự chia sẻ trạng thái qua mạng không?
10. Session người dùng có tồn tại trong upstream zone không?
11. Vì sao access log **$upstream_addr** chưa đủ để khẳng định mọi worker chia sẻ chính xác bộ đếm?
12. Vì sao phải chạy **nginx -t** trước reload và giám sát lỗi sau thay đổi?

## 17. Kiến thức cần ghi nhớ

- **zone** được khai báo trong **upstream** để tạo vùng bộ nhớ chia sẻ cho **cấu hình và trạng thái runtime của nhóm backend** giữa các worker của **một Nginx instance**.
- Với **least_conn** và các bộ đếm/giới hạn upstream, shared zone có thể giúp quyết định dựa trên trạng thái chung thay vì chỉ góc nhìn từng worker.
- **max_conns** khi không có zone thường giới hạn **active connections theo từng worker**; có zone thì trạng thái active connections được phối hợp giữa worker. **Idle keepalive connections** và nhiều instance vẫn có thể khiến tổng TCP socket vượt con số này.
- **max_fails/fail_timeout** liên quan đến lỗi thụ động khi phục vụ request. **Zone không tự thực hiện active health check**, không bảo đảm mọi lỗi nghiệp vụ được phát hiện.
- Zone **không chia sẻ session ứng dụng, kết nối keepalive cụ thể, WebSocket đang mở, response cache**, cũng không tự đồng bộ giữa các Nginx pod/VM khác nhau.
- **Reload/restart, đổi backend, DNS runtime và chính sách retry** phải được xem như những vấn đề vận hành riêng. Shared memory upstream không phải cơ sở dữ liệu bền vững.
- Đánh giá cấu hình bằng **nginx -t, nginx -T, access/error log, active connections theo backend, latency và tỷ lệ lỗi**; chỉ đưa ra kết luận sau khi thử tải đồng thời phù hợp.
