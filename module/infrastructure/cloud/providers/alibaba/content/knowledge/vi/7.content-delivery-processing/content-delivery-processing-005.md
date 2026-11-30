# HTTPS, URL signing và kiểm soát truy cập tại edge trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả luồng phân phối nội dung từ trình duyệt qua DNS, điểm hiện diện **POP (Point of Presence)** của Alibaba Cloud CDN, tới origin trên OSS hoặc ứng dụng ECS/ACK.
2. Phân biệt **HTTPS từ client đến edge** với **HTTPS từ edge đến origin**; cấu hình chứng chỉ, chuyển hướng HTTP→HTTPS, chính sách TLS và giám sát vòng đời chứng chỉ.
3. Giải thích **URL signing**: tạo URL trên máy chủ tin cậy, xác thực chữ ký và thời hạn tại POP, từ chối yêu cầu không hợp lệ trước khi trả nội dung đã cache.
4. Phân biệt URL signing của **Alibaba Cloud CDN** với URL có chữ ký truy cập trực tiếp **OSS**, và giải thích lý do CDN cần quyền đọc riêng khi origin là OSS bucket private.
5. Lựa chọn các biện pháp kiểm soát ở edge như **Referer**, IP/User-Agent rule, **remote authentication**, WAF, rate limiting và bot protection theo mục tiêu nghiệp vụ.
6. Thiết kế chính sách cache an toàn, không công khai dữ liệu cá nhân hoặc để URL signing bị vượt qua qua một đường truy cập origin khác.
7. Thực hiện bài lab, kiểm tra các trường hợp thành công/thất bại, đọc log và đo chi phí, hiệu năng của một hệ thống phân phối nội dung.

## 1. Edge là gì và vì sao phải kiểm soát truy cập ở đó?

Trong module **CLOUD_PROVIDERS_ALIBABA**, ứng dụng có thể chạy trên ECS, ACK hoặc Function Compute, dùng ApsaraDB RDS để lưu dữ liệu và OSS để lưu hình ảnh, video, file tải xuống. Người dùng ở nhiều vị trí địa lý truy cập những nội dung đó qua Internet. Nếu mọi request đều đi trực tiếp đến origin, latency và tải lên hạ tầng nguồn có thể tăng, nhất là khi một file được tải nhiều lần.

**Content Delivery Network (CDN)** phân phối nội dung qua mạng các POP nằm gần người truy cập. Nếu tài nguyên đã có trong cache, POP có thể đáp ứng ngay; khi cache miss, POP tìm nội dung từ origin theo cấu hình. Trên Alibaba Cloud, **CDN** phù hợp nhiều kịch bản phân phối tài nguyên tĩnh; **DCDN/Edge Security Acceleration (ESA)** có những khả năng tăng tốc nội dung động và bảo vệ edge tùy sản phẩm, phiên bản, gói và Region. Không giả định tên tính năng hay đường dẫn console giống nhau cho mọi dịch vụ.

Một file tải xuống có thể là:

- Ảnh sản phẩm **công khai**, ai cũng được đọc.
- Video khóa học trả phí, chỉ người đã mua được đọc trong thời gian cho phép.
- PDF hóa đơn chứa thông tin khách hàng, chỉ đúng tài khoản được phép xem.
- Gói cập nhật ứng dụng nội bộ, chỉ IP/đội hoặc ứng dụng được cấp quyền mới được tải.

Các loại dữ liệu này có yêu cầu bảo mật khác nhau. Mặc định, khi CDN đã lấy được một tài nguyên và không có chính sách kiểm soát riêng, **bất kỳ ai biết URL của domain CDN đều có thể yêu cầu tài nguyên**. Việc origin là bucket private không tự tạo kiểm soát quyền với người dùng cuối.

### 1.1. Luồng request tổng quát

~~~mermaid
flowchart LR
    U["Người dùng"] --> DNS["DNS: media.example.com"]
    DNS --> POP["CDN POP tại edge"]
    POP --> TLS["HTTPS + kiểm soát truy cập"]
    TLS --> AUTH{"Chữ ký / policy hợp lệ?"}
    AUTH -- "Không" --> DENY["403 / Block / Challenge"]
    AUTH -- "Có" --> CACHE{"Có cache hợp lệ?"}
    CACHE -- "Có" --> HIT["Trả nội dung từ POP"]
    CACHE -- "Không" --> ORIGIN["Origin fetch"]
    ORIGIN --> OSS["OSS bucket private"]
    ORIGIN --> APP["ECS / ACK / ALB"]
    OSS --> CACHE
    APP --> CACHE
~~~

Sơ đồ là mô hình logic. Thứ tự chính xác của từng cơ chế (WAF, cache, URL authentication, rule engine, remote auth) phụ thuộc sản phẩm/phiên bản. Điểm cần giữ là **yêu cầu phải được xác thực/kiểm soát trước khi trả nội dung bị bảo vệ**, kể cả khi file đã có trên POP.

### 1.2. Bốn ranh giới cần xác định

| Ranh giới | Câu hỏi bảo mật | Công cụ liên quan |
| --- | --- | --- |
| **Client → edge** | Người dùng có được kết nối mã hóa và được yêu cầu nội dung không? | DNS, chứng chỉ TLS, HTTPS redirect, URL signing, WAF/rule |
| **Edge → cache** | POP có thể trả bản cache này cho người dùng hiện tại không? | URL signing, remote auth, rule, cache key và cache policy |
| **Edge → origin** | CDN có quyền lấy file và đường truyền an toàn không? | HTTPS origin, OSS private origin fetch, quyền RAM/STS |
| **Client → origin trực tiếp** | Người dùng có bỏ qua edge để tải file không? | OSS private, origin access control, bảo vệ IP/domain nguồn |

Một hệ thống có **HTTPS** nhưng không có xác thực vẫn có thể công khai tài liệu bí mật. Một hệ thống có **URL signing** nhưng origin mở public vẫn có thể bị truy cập trực tiếp. Cần đánh giá từng ranh giới độc lập.

## 2. HTTPS ở edge: TLS có hai chặng

### 2.1. Chặng client tới POP

Khi người dùng mở **https://media.example.com/videos/intro.mp4**, trình duyệt kết nối TLS với POP của Alibaba Cloud CDN. POP cần chứng chỉ có tên miền phù hợp, chuỗi chứng chỉ hợp lệ và chính sách TLS tương thích với client.

~~~text
Client ── TLS 1.2/1.3 ──> CDN POP ── HTTP hoặc HTTPS ──> Origin
               ^                           ^
         Chứng chỉ CDN               Chính sách origin fetch
~~~

Trên **Alibaba Cloud CDN**, chứng chỉ được cấu hình cho **accelerated domain name** ở mục **HTTPS / HTTPS Certificate**. Có thể chọn chứng chỉ từ **Certificate Management Service** hoặc tải lên chứng chỉ được hỗ trợ. Chứng chỉ origin và chứng chỉ CDN là **hai cấu hình độc lập**; cập nhật chứng chỉ trên ECS/ALB không tự cập nhật chứng chỉ POP.

Các việc cần kiểm tra:

1. Tên miền trên chứng chỉ (SAN/wildcard theo quy tắc) khớp domain dùng ở CDN.
2. Chứng chỉ và intermediate certificate hợp lệ, chưa hết hạn; private key được bảo vệ.
3. Chỉ bật các TLS versions/cipher suites phù hợp nhóm client và chính sách bảo mật tổ chức; ưu tiên TLS hiện đại.
4. Tạo lịch gia hạn và cảnh báo certificate expiration; xác nhận CDN đã nhận chứng chỉ mới trước khi chứng chỉ cũ hết hạn.
5. Kiểm tra HTTPS từ một client thực tế, không chỉ trạng thái cấu hình trong console.

Theo tài liệu Alibaba Cloud CDN cập nhật **02/11/2026**, bật **HTTPS Secure Acceleration** phát sinh phí tính theo **số request HTTPS tĩnh**, ngoài phí truyền dữ liệu CDN. Hãy kiểm tra bảng giá hiện hành tại Region/loại dịch vụ đang dùng.

### 2.2. Chặng POP tới origin

**HTTPS ở edge không đồng nghĩa HTTPS toàn tuyến.** CDN có cấu hình riêng về **Origin Protocol Policy**:

| Origin protocol | Hành vi | Khi nên dùng |
| --- | --- | --- |
| **HTTP** | POP fetch nội dung bằng HTTP tới origin | Chỉ khi chấp nhận kênh không mã hóa ở chặng nguồn |
| **HTTPS** | POP bắt tay TLS với origin; kiểm tra chứng chỉ theo khả năng sản phẩm | Khi cần mã hóa từ edge tới origin |
| **Follow** | POP dùng giao thức tương ứng với request client | Chỉ khi origin hỗ trợ cả hai giao thức và đây là hành vi mong muốn |

Khi chọn **HTTPS origin fetch**, origin phải thực sự nghe HTTPS ở cổng tương ứng, có chứng chỉ hợp lệ và được cấu hình **Origin Host/SNI** phù hợp. Nếu chọn HTTPS trong CDN nhưng origin chỉ nghe HTTP hoặc có chứng chỉ hết hạn, origin fetch có thể lỗi TLS/502 hoặc 5xx.

Ví dụ hai lớp TLS:

~~~text
Trình duyệt
  │ HTTPS :443, cert cho media.example.com
  ▼
Alibaba Cloud CDN POP
  │ HTTPS :443, cert cho origin.example.internal hoặc domain origin hợp lệ
  ▼
Origin: ALB / ECS / ACK / OSS
~~~

Không dùng tên miền **.internal** giả định làm chứng chỉ public khi thực tế PKI không hỗ trợ; cấu hình endpoint/SNI phải khớp chứng chỉ và phương thức kết nối thật. Với OSS bucket origin, thực hiện theo hướng dẫn OSS/CDN, không áp đặt cùng cách TLS/certificate như máy chủ tự quản.

### 2.3. Bật chứng chỉ khác với bắt buộc HTTPS

Bật HTTPS giúp domain **có thể** được truy cập qua HTTPS, nhưng không tự buộc mọi request HTTP chuyển sang HTTPS. Trong CDN, **protocol redirect / force HTTPS** là một cấu hình riêng; thường sử dụng 301/302 tùy sản phẩm và yêu cầu:

~~~text
GET http://media.example.com/image/product.jpg
→ HTTP 301/302 Location: https://media.example.com/image/product.jpg
→ Client kết nối lại bằng HTTPS
~~~

Cấu hình đúng cần tránh vòng lặp redirect giữa CDN và origin, đặc biệt nếu origin tự redirect HTTP→HTTPS nhưng CDN lại fetch theo giao thức không phù hợp.

**HSTS (HTTP Strict Transport Security)** có thể yêu cầu trình duyệt ưu tiên HTTPS cho các lần truy cập sau. Chỉ bật **includeSubDomains** hoặc **preload** khi mọi subdomain liên quan đã đáp ứng HTTPS lâu dài, vì việc quay lại HTTP sẽ khó khăn.

### 2.4. Kiểm tra HTTPS từ bên ngoài

~~~bash
# Kiểm tra chứng chỉ, trạng thái và response headers
curl -Iv https://media.example.com/health.txt

# Kiểm tra chuyển hướng HTTP sang HTTPS
curl -I http://media.example.com/health.txt

# Chỉ minh họa cách xem TLS certificate chain cho domain
openssl s_client -connect media.example.com:443 \
  -servername media.example.com -showcerts
~~~

Các ví dụ dùng **tên miền minh họa**, chỉ chạy sau khi thay bằng domain mà bạn sở hữu hoặc được phép kiểm tra. **Không dùng curl -k** để che lỗi chứng chỉ trong bước xác minh production; kết nối mã hóa nhưng không xác thực origin vẫn có rủi ro.

## 3. URL signing: xác thực quyền đọc tài nguyên ngay tại POP

### 3.1. Vấn đề mà signed URL giải quyết

Giả sử cửa hàng bán khóa học có file **/courses/java/lesson-01.mp4** trên OSS. Nếu đặt trực tiếp URL public lên website, người mua có thể chia sẻ đường dẫn cho người khác; hotlinking làm tăng chi phí CDN và OSS.

Với **URL signing** của Alibaba Cloud CDN:

1. Backend ứng dụng xác thực người dùng và kiểm tra quyền mua/thuê nội dung.
2. Backend tạo **signed URL** chứa thông tin thời gian và chữ ký tính bằng secret key đã cấu hình cho CDN.
3. Client truy cập signed URL qua CDN.
4. POP xác minh timestamp và chữ ký trước khi trả file từ cache hoặc fetch origin.
5. Nếu không có chữ ký, sai chữ ký hoặc URL hết hạn, POP thường từ chối bằng **HTTP 403**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as API cấp quyền
    participant POP as CDN POP
    participant OSS as OSS origin private
    C->>API: Đăng nhập và yêu cầu video
    API->>API: Kiểm tra quyền sở hữu khóa học
    API-->>C: Signed URL có thời hạn
    C->>POP: GET /courses/java/lesson-01.mp4?auth_key=...
    POP->>POP: Kiểm tra timestamp và chữ ký
    alt Không hợp lệ hoặc hết hạn
        POP-->>C: 403
    else Hợp lệ và cache hit
        POP-->>C: 200/206 và video đã cache
    else Hợp lệ, cache miss
        POP->>OSS: Origin fetch có quyền CDN
        OSS-->>POP: Video
        POP-->>C: 200/206 và video
    end
~~~

**Điểm cốt lõi:** Chữ ký được **cấp bởi máy chủ tin cậy** và **kiểm tra tại edge**. Không bao giờ đưa secret key của CDN vào JavaScript phía trình duyệt, ứng dụng mobile hoặc một repo public.

### 3.2. Signed URL là quyền truy cập mang theo URL

URL ký hợp lệ hoạt động như một **bearer capability**: ai có đường dẫn và truy cập trong thời hạn thường có thể tải tài nguyên. Signed URL không tự chứng minh người truy cập là tài khoản ban đầu, không tự giới hạn số lần tải, không tự ngăn việc chia sẻ URL và không tự thu hồi từng URL trước hạn.

Vì vậy:

- Chọn **TTL ngắn** phù hợp nghiệp vụ, lưu ý download/video dài có thể có nhiều HTTP Range request và mỗi request mới cần được kiểm tra thời hạn.
- Cấp URL chỉ sau khi backend đã kiểm tra quyền; không để client tự tạo chữ ký.
- Tránh ghi URL có signature đầy đủ vào hệ thống analytics, log ứng dụng hoặc nội dung có thể bị chia sẻ rộng.
- Dùng **Referrer-Policy** phù hợp để giảm rò rỉ URL ký qua Referer header khi điều hướng sang site khác.
- Nếu cần thu hồi theo từng tài khoản ngay, kiểm soát số lần tải hoặc điều kiện nghiệp vụ động, cân nhắc **remote authentication** hay cơ chế phiên/token phù hợp ở tầng ứng dụng.

### 3.3. URL signing của CDN khác URL ký của OSS

| Đặc điểm | **CDN URL signing** | **OSS presigned URL** |
| --- | --- | --- |
| Kiểm tra bởi | POP của Alibaba Cloud CDN | API/endpoint của OSS |
| Khóa/cơ chế | Khóa và signing type thiết lập cho CDN | Cơ chế chữ ký OSS theo danh tính được cấp quyền |
| Điểm truy cập | Domain accelerated như media.example.com | Endpoint/domain OSS |
| Điều khiển cache CDN | POP xác thực trước khi trả cache, theo cấu hình URL signing | Không tự bảo đảm POP kiểm tra được chữ ký OSS |
| Phù hợp | Phân phối nội dung qua CDN có điều kiện đọc | Truy cập trực tiếp OSS hoặc một luồng OSS theo yêu cầu |

Khi bật **private bucket origin fetch**, CDN có thể ký yêu cầu tới OSS ở **Authorization header**. Nếu đồng thời truyền tham số chữ ký OSS trong URL origin fetch, OSS có thể từ chối vì một yêu cầu có chữ ký ở cả header và query. Thiết kế chuẩn cho ví dụ này: **client → CDN URL ký theo CDN**, sau đó **CDN → OSS private qua quyền origin fetch**.

## 4. Các phương thức URL signing của Alibaba Cloud CDN

Theo tài liệu CDN cập nhật **10/10/2026**, CDN hỗ trợ **bốn kiểu** xác thực URL: **A, B, C và F**. Chúng khác nhau về cấu trúc URL, cách dựng chuỗi ký, định dạng timestamp và vị trí signature. **Chữ ký của kiểu này không tương thích trực tiếp với kiểu khác.**

| Signing type | Dạng URL minh họa | Đặc điểm |
| --- | --- | --- |
| **A** | /path/file.mp4?auth_key=timestamp-rand-uid-md5 | Chữ ký và timestamp trong một query parameter |
| **B** | /YYYYmmddHHMM/hash/path/file.mp4 | Thông tin xác thực nằm trong path |
| **C** | /hash/hex-timestamp/path/file.mp4 | Hash và timestamp trong path; có định dạng khác theo cấu hình |
| **F** | /path/file.mp4?sign=hash&time=timestamp | Hai query parameters riêng, có khả năng tùy chỉnh tên theo cấu hình |

Các chuỗi trong bảng là **định dạng giản lược**, không dùng làm signed URL hợp lệ. Mỗi type có quy tắc cụ thể về canonical URI, cách nối secret và thời điểm hết hạn. Trước khi triển khai, chọn một type rồi đối chiếu chính xác tài liệu riêng của type đó và công cụ **Signed URL Generator** trong CDN console.

### 4.1. Type A: giải thích cấu trúc

Trong **Type A** của Alibaba Cloud CDN:

~~~text
https://media.example.com/courses/java/lesson-01.mp4
  ?auth_key=<timestamp>-<rand>-0-<md5hash>

timestamp : Unix seconds lúc ký
rand      : random/UUID không dấu nối
uid       : 0 (theo đặc tả type A, trường này không dùng)
md5hash   : MD5 của chuỗi theo quy tắc CDN
~~~

Chuỗi cần băm theo hướng dẫn Type A:

~~~text
signed_string = URI + "-" + timestamp + "-" + rand + "-" + uid + "-" + PrivateKey
md5hash      = MD5(signed_string)
~~~

Trong đó **URI** là đường dẫn tương đối bắt đầu bằng dấu slash, không chứa query. Timestamp và **TTL cấu hình ở CDN** xác định hạn dùng; ví dụ:

\[
\text{ExpiresAt} = \text{Timestamp} + \text{TTL}
\]

Với timestamp đại diện **10:00 UTC** và TTL **300 giây**, URL chỉ hợp lệ về thời gian đến khoảng **10:05 UTC**, còn tùy chênh lệch đồng hồ và kiểm tra cụ thể của sản phẩm. TTL là **thời hạn được cấu hình ở CDN**, không phải trường hợp nào cũng gửi số TTL trong URL.

### 4.2. Ví dụ phát sinh Type A trên máy chủ tin cậy

Đoạn Python sau là **ví dụ học thuật** dựng URL Type A theo công thức tài liệu CDN, không gọi API Alibaba Cloud và không ghi secret ra tệp. Chạy trên máy chủ, dùng secret từ hệ thống quản lý bí mật hoặc biến môi trường được bảo vệ:

~~~python
from hashlib import md5
from os import environ
from time import time
from uuid import uuid4


def sign_cdn_type_a(path: str) -> str:
    # Mẫu tối giản: chỉ dùng ASCII, path đã mã hóa đúng.
    # URI phải bắt đầu bằng "/", không chứa "?" hay "#".
    if not path.startswith("/") or "?" in path or "#" in path:
        raise ValueError("Invalid canonical URI")

    secret = environ["CDN_TYPE_A_KEY"]
    timestamp = str(int(time()))
    rand = uuid4().hex
    uid = "0"

    message = f"{path}-{timestamp}-{rand}-{uid}-{secret}"
    signature = md5(message.encode("utf-8")).hexdigest()
    auth_key = f"{timestamp}-{rand}-{uid}-{signature}"
    return f"https://media.example.com{path}?auth_key={auth_key}"


print(sign_cdn_type_a("/courses/java/lesson-01.mp4"))
~~~

**Giới hạn của mẫu:** Chưa xử lý Unicode, chuẩn hóa percent-encoding, query parameters nghiệp vụ, key rotation, audit, kiểm tra quyền người dùng hoặc hạn mức tải. Trong hệ thống thật, bảo đảm đường dẫn được canonicalize **giống hệt** cả phía ký và CDN. Type A sử dụng **MD5 có secret theo giao thức do Alibaba Cloud quy định**; không lấy ví dụ này làm gợi ý tự thiết kế giao thức xác thực mới bằng MD5. Khi cần thuật toán bảo mật khác cho ứng dụng riêng, sử dụng giao thức và thư viện được chuẩn hóa.

### 4.3. Tại sao cấu hình CDN và backend phải khớp tuyệt đối?

Backend và CDN phải dùng cùng:

1. **Signing type** (A/B/C/F) và định dạng URL.
2. **Private key** tương ứng; quản lý primary/secondary key theo tính năng.
3. **TTL/định dạng thời gian** và đồng hồ máy ký ổn định (NTP).
4. Quy tắc encode URI, chữ hoa/chữ thường, dấu slash và cách xử lý ký tự Unicode.
5. Cách xử lý **business query parameters** như tham số biến đổi ảnh.

Ví dụ: backend ký path **/videos/a%20b.mp4**, nhưng client đổi thành **/videos/a+b.mp4**. Hai chuỗi có thể được xử lý khác nhau khi tạo chữ ký, dẫn tới 403. Backend ký nội dung URL đã chuẩn hóa, và client không được tùy ý biến đổi đường dẫn đã ký.

### 4.4. Xoay vòng secret key

CDN cho phép cấu hình **Primary Key** và **Secondary Key** cho những signing type phù hợp. Một quy trình:

1. Lưu secret trong hệ thống quản lý bí mật, chỉ cho backend cấp URL và người quản trị CDN được phép truy cập.
2. Thêm khóa mới làm secondary hoặc primary theo khả năng CDN; xác nhận CDN chấp nhận cả khóa mới và cũ.
3. Chuyển backend sang ký bằng khóa mới.
4. Chờ các URL cũ hết TTL; theo dõi 403 và tỷ lệ lỗi ký.
5. Thu hồi khóa cũ khỏi CDN và nơi lưu secret theo quy trình.

Không đưa khóa thật vào tài liệu, script học tập, query URL hoặc log. Nếu key bị lộ, đánh giá và xoay khóa theo quy trình ứng phó; việc thu hồi một khóa có thể khiến nhiều signed URL chưa hết hạn mất hiệu lực.

## 5. URL signing và cache: hiểu đúng để không lộ nội dung

### 5.1. Chữ ký được xác thực trước khi dùng cache

Theo tài liệu Alibaba Cloud CDN, sau khi signed URL hợp lệ, POP **loại bỏ các tham số xác thực** để khôi phục URL gốc dùng cho **cache key** và **origin fetch** theo loại signing. Ví dụ:

~~~text
Client A:
  /courses/java/lesson-01.mp4?auth_key=1710000000-a-0-<hashA>

Client B:
  /courses/java/lesson-01.mp4?auth_key=1710000010-b-0-<hashB>

Sau xác thực (dạng minh họa):
  Cache key = /courses/java/lesson-01.mp4

Hai URL hợp lệ có thể dùng chung một object đã cache.
URL thiếu/sai/hết hạn: bị từ chối trước khi trả object.
~~~

**Lợi ích:** Không tạo một bản cache riêng cho mỗi timestamp/chữ ký; giảm cache miss và traffic về OSS. **Rủi ro cần quản lý:** Nếu cùng một path nhưng nội dung khác theo từng người dùng, dùng chung cache key có thể dẫn đến trả dữ liệu không đúng chủ thể. Không dùng CDN cache công khai cho HTML hồ sơ, hóa đơn cá nhân hoặc phản hồi có dữ liệu riêng theo user nếu chưa thiết kế chính xác cơ chế cache segmentation/authorization.

### 5.2. CDN cache expiration khác URL expiration

| Khái niệm | Quy định | Điều gì xảy ra khi hết hạn? |
| --- | --- | --- |
| **Signed URL TTL** | Quyền truy cập của request chứa chữ ký | Request mới bị từ chối (thường 403), dù cache vẫn còn |
| **CDN cache TTL** | Bao lâu POP giữ object hợp lệ trong cache | POP cần revalidate/fetch origin theo cache policy |
| **OSS object lifecycle** | Bao lâu dữ liệu tồn tại ở origin | Object có thể bị xóa/chuyển lớp lưu trữ theo quy tắc |
| **Client/browser cache** | Trình duyệt có thể giữ bản sao cục bộ | Thu hồi link trên edge không xóa nội dung đã được tải trước đó |

Ví dụ video cache ở edge **24 giờ**, signed URL chỉ có hiệu lực **5 phút**. Sau 5 phút, request mới bằng URL hết hạn sẽ không vượt qua xác thực, nhưng file vẫn có thể tồn tại trong cache trong thời gian cache TTL. Không coi URL expiration là lệnh xóa file hoặc purge cache.

### 5.3. Cache-Control và dữ liệu nhạy cảm

| Loại response | Gợi ý kiểm soát | Lý do |
| --- | --- | --- |
| Ảnh sản phẩm công khai, versioned URL | Cache dài, ví dụ **public, max-age** phù hợp | Tăng cache hit |
| Video dùng chung cho mọi người mua, bảo vệ bằng URL signing | Cache theo object, kiểm tra signed URL trước mỗi request | Nội dung giống nhau cho mọi người có quyền |
| Hóa đơn PDF chứa dữ liệu cá nhân | Thông thường **Cache-Control: private, no-store** hoặc bypass CDN cache | Tránh cache chung giữa các tài khoản |
| Response API theo cookie/session | Bypass cache hoặc thiết kế cache key/authorization riêng | Tránh trộn dữ liệu người dùng |
| Ảnh được biến đổi theo tham số | Cache key gồm tham số ảnh cần thiết | Tránh trả sai kích thước/chất lượng |

Không trông chờ một response header đơn lẻ có thể ghi đè mọi **rule cache** đã cấu hình ở CDN. Cần kiểm tra **effective cache policy** và response thực tế, đặc biệt nếu console bật cache override. Với tài nguyên riêng theo tài khoản, nên cân nhắc truyền trực tiếp qua API có authorization, dùng OSS presigned URL riêng hoặc cơ chế edge có kiểm tra người dùng theo từng request.

### 5.4. Ký URL và tham số biến đổi ảnh

Với OSS image processing, URL có thể chứa **x-oss-process** trong query. Cần kiểm tra:

- Tham số nào là **signing parameters** và bị POP xóa sau xác thực.
- Tham số nào là **business parameters** phải giữ trong origin request và cache key.
- Thứ tự và cách percent-encode query parameters trong URL đã ký.
- Tùy chọn **ignore query parameters** của CDN có làm các biến thể ảnh dùng chung một cache key hay không.
- Cách dùng URL khi **purge/prefetch**: CDN console có thể yêu cầu URL đã chuẩn hóa theo cache key, không tự xóa signature.

Tài liệu CDN cập nhật 10/10/2026 có hướng dẫn riêng về loại bỏ signature và percent-encode slash trong các tham số business giữ lại. Không tự khẳng định mọi kiểu ký hoặc sản phẩm có quy tắc encode giống nhau; kiểm thử trên domain và phương thức đang cấu hình.

## 6. Phòng chống hotlinking và truy cập không mong muốn tại edge

Ngoài URL signing, Alibaba Cloud CDN có các lớp access control. Chúng giải quyết **những loại vấn đề khác nhau**; chọn theo threat model và độ tin cậy của tín hiệu.

| Cơ chế | Điều kiện quyết định | Phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **Referer allowlist/denylist** | HTTP Referer header | Giảm website khác nhúng ảnh/video trái phép | Header có thể thiếu, bị giả mạo; không xác thực người dùng |
| **URL signing** | Secret-based signature + timestamp | File/video có quyền truy cập có thời hạn | URL là bearer token, có thể bị chia sẻ trong TTL |
| **IP allowlist/denylist** | Địa chỉ IP client theo thông tin edge | Website nội bộ, dải IP đối tác | Người dùng mobile/NAT thay IP, proxy và mạng chia sẻ |
| **User-Agent rule** | Header User-Agent | Chặn client tự động đơn giản | Header dễ giả mạo |
| **Remote authentication** | Edge gửi thông tin yêu cầu đến auth server | Quyền động, entitlement theo tài khoản/phiên | Tăng độ trễ, tải và phụ thuộc vào auth server |
| **WAF/custom rules** | Path, header, IP, ASN, geo, hành vi, attack signatures | Bảo vệ HTTP API trước tấn công ứng dụng | Phụ thuộc sản phẩm/tier, không thay authorization nghiệp vụ |
| **Rate limiting / bot management** | Tốc độ, hành vi, bot signals | Giảm scraping, credential stuffing, abuse | Cần cân bằng false positive và hiệu quả |
| **Origin access control** | Quyền CDN truy cập OSS/ECS origin | Ngăn bypass CDN | Phải cấu hình riêng ở origin; không thay kiểm tra quyền client |

### 6.1. Referer hotlink protection

Referer thường cho biết trang web nơi người dùng bấm liên kết hoặc nội dung được nhúng. Có thể đặt allowlist cho **www.example.com** và **learn.example.com** để hạn chế website khác hotlink.

Tuy nhiên:

- Referer có thể rỗng do browser/privacy policy, direct download hoặc ứng dụng mobile.
- Client tự viết HTTP request có thể tự đặt Referer.
- Một rule chặn Referer sai **không chứng minh** client có tài khoản hoặc quyền học khóa học.
- Nếu cho phép **empty Referer**, người dùng có thể thử tải trực tiếp từ URL. Nếu chặn empty Referer, các client hợp lệ có thể bị chặn.

Do đó dùng Referer như **lớp bổ sung chống hotlinking**, không thay cho URL signing đối với file trả phí hoặc quyền tài khoản.

### 6.2. IP và User-Agent control

IP allowlist có thể phù hợp khi CDN chỉ phục vụ một nhóm đối tác dùng IP tĩnh. Nhưng với người dùng toàn cầu, ISP/mobile NAT và proxy có thể khiến IP thay đổi hoặc dùng chung. **User-Agent** dễ tự thay, vì vậy chỉ hữu ích cho lọc ban đầu; không bảo vệ tài nguyên có giá trị riêng.

Luôn kiểm tra thứ tự precedence giữa allowlist/denylist, rule của CDN, WAF và exception. Thử cả client hợp lệ lẫn client phải bị từ chối.

### 6.3. Remote authentication

**Remote authentication** cho phép POP gọi một authentication server do bạn vận hành để quyết định request có được phép không. Có thể dùng khi:

- Quyền truy cập thay đổi thường xuyên theo đăng ký hoặc hợp đồng.
- Cần chặn người dùng ngay cả khi link từng được cấp.
- Cần xác thực session/token mà URL signing tĩnh không diễn đạt được.

Nhưng mỗi lần xác thực từ edge đến auth server có thể thêm latency/tải hoặc phụ thuộc khả dụng của dịch vụ xác thực. Thiết kế phải xem xét timeout, lỗi, retry, hành vi khi auth server không phản hồi, cache kết quả auth và sự an toàn của các header được truyền.

**Chọn URL signing khi** chỉ cần token ngắn hạn xác thực ngay tại POP. **Chọn remote auth khi** chính sách truy cập phụ thuộc trạng thái người dùng và cần quyết định trực tuyến. Có thể kết hợp với WAF/rate limiting khi product hỗ trợ, nhưng phải kiểm tra tương tác rule và tác động hiệu năng.

### 6.4. WAF và bảo vệ API tại edge

Với **Edge Security Acceleration (ESA)** hoặc dịch vụ edge có WAF, có thể cấu hình:

- **Managed rules** chống một số mẫu tấn công web phổ biến.
- **Custom rules** theo path, IP, header, ASN, quốc gia hoặc đặc điểm request được hỗ trợ.
- **Rate limiting** giới hạn số request phù hợp với endpoint (ví dụ endpoint cấp signed URL).
- **Bot management / scan protection** khi phải chống scraping hoặc scan tự động.
- **Whitelist/exception** để giảm false positive cho crawler hoặc hệ thống nội bộ hợp lệ.

Không coi WAF là cơ chế xác định người dùng đã trả tiền. WAF xử lý hành vi và điều kiện request, trong khi **entitlement** là quy tắc nghiệp vụ. Hãy tách API cấp URL (có login và rate limit) khỏi domain phát nội dung (có signed URL).

## 7. Bảo vệ origin: OSS private và ECS/ACK

### 7.1. CDN lấy được file private không có nghĩa client được phép

Ví dụ **OSS bucket private** có đối tượng **/premium/lesson.mp4**:

1. Một client gửi yêu cầu trực tiếp tới OSS endpoint mà không có quyền → **403 AccessDenied**.
2. Bạn cấp cho CDN quyền **origin fetch từ private OSS bucket** qua chức năng riêng.
3. CDN dùng credential/STS/role được ủy quyền để fetch object private.
4. Nếu **không cấu hình access control ở edge**, người biết domain CDN có thể yêu cầu file đó, ngay cả khi không thể đọc trực tiếp từ OSS.

Theo tài liệu Alibaba Cloud CDN cập nhật **23/10/2026**, tính năng origin fetch cho OSS private tự thêm **Authorization header** khi CDN gửi request tới OSS. Với bucket cùng account, khuyến nghị dùng **STS temporary token** theo lựa chọn tương ứng. Phạm vi CDN được cấp quyền có thể bao trùm các object trong bucket; để có phân cấp dữ liệu, tách bucket/nguồn hoặc thiết kế chính sách edge phù hợp.

### 7.2. Thiết kế khuyến nghị cho tài nguyên trả phí

~~~mermaid
flowchart TD
    C["Client có tài khoản"] --> API["API ECS/ACK: kiểm tra quyền mua"]
    API --> SIGN["Server tạo CDN signed URL ngắn hạn"]
    SIGN --> C
    C --> EDGE["CDN POP: HTTPS + URL signing"]
    EDGE -- "Hợp lệ" --> CACHE["Cache theo object"]
    EDGE -- "Sai/hết hạn" --> NO["403"]
    CACHE -- "Miss" --> OSS["OSS private"]
    IAM["RAM/STS origin fetch role"] -. "Read objects" .-> OSS
    OSS --> CACHE
~~~

Hệ thống này tách rõ ba quyền:

- **Quyền nghiệp vụ:** API quyết định người dùng có quyền xem khóa học không.
- **Quyền yêu cầu tại edge:** Signed URL ngắn hạn cho phép POP chuyển/đáp ứng request tương ứng.
- **Quyền đọc origin:** CDN dùng cấu hình riêng để đọc từ OSS private.

**Không dùng OSS bucket public-read chỉ vì origin fetch trả 403.** Kiểm tra role, bucket policy, signature conflict và cấu hình private OSS origin fetch trước. Cũng không gửi đồng thời chữ ký OSS trong query và signature origin fetch header.

### 7.3. Trường hợp origin là ECS hoặc ACK

Nếu origin là API hoặc web server trên **ALB/ECS/ACK**:

- Cấu hình **Origin Host** trỏ đúng virtual host và **origin protocol HTTPS** nếu yêu cầu mã hóa.
- Hạn chế truy cập trực tiếp origin từ Internet theo cơ chế và IP range được sản phẩm hỗ trợ, hoặc dùng xác thực ở origin khi cần.
- Bảo vệ origin bằng RAM, security group, WAF/firewall, credential quản lý riêng và rate limiting.
- Không để domain origin dùng để debug trở thành đường truy cập public bỏ qua signed URL.
- Tách nội dung cacheable chung khỏi API trả dữ liệu theo session/cookie.

**Bảo vệ bằng CDN không thay mọi chính sách trên origin.** Nếu ECS origin vẫn công khai trực tiếp, kẻ xấu có thể gửi request thẳng đến origin mà không đi qua POP để vượt URL signing.

## 8. Thiết kế end-to-end cho thư viện video khóa học

Giả sử ứng dụng có các thành phần:

| Thành phần | Giá trị minh họa | Trách nhiệm |
| --- | --- | --- |
| **Ứng dụng học** | learn.example.com | Xác thực người dùng và UI |
| **API cấp quyền** | api.example.com trên ALB/ECS/ACK | Kiểm tra subscription/purchase |
| **Domain CDN** | media.example.com | Serve hình/video qua POP |
| **CDN HTTPS certificate** | Chứng chỉ cho media.example.com | Bảo vệ client→edge |
| **URL signing** | Type A, TTL 300 giây | Giới hạn thời gian truy cập file |
| **OSS private bucket** | course-media-private | Lưu file gốc, không public-read |
| **CDN OSS origin fetch** | STS/role đọc bucket theo hỗ trợ | Đưa file private tới edge khi cache miss |
| **Access control bổ sung** | Referer/rate limit/WAF theo yêu cầu | Giảm abuse và hotlink |
| **Giám sát** | CDN logs, OSS access logs, CloudMonitor/SLS | Theo dõi 403/5xx, traffic, cache hit |
| **Tag/cost center** | project=learning, owner=team-learning | Phân bổ chi phí và đầu mối vận hành |

### 8.1. Chuỗi tương tác đề xuất

1. Người dùng đăng nhập vào ứng dụng và chọn bài học.
2. API xác minh quyền nội dung (không nhận file path tùy ý rồi ký ngay).
3. API ánh xạ resource ID tới một **path nội bộ được cho phép**, sau đó tạo signed URL.
4. Client yêu cầu URL qua **HTTPS** với tên miền CDN.
5. POP kiểm tra chữ ký/thời gian và rule liên quan; nếu hợp lệ, trả cache hoặc lấy từ OSS private bằng quyền riêng.
6. Client có thể gửi các Range requests để tua video; TTL phải phù hợp hành vi streaming và cơ chế xin URL mới.
7. Khi URL hết hạn, ứng dụng có thể gọi API để xin signed URL mới sau khi kiểm tra quyền lại.
8. Log, metric và cảnh báo theo dõi request lỗi, hit ratio, origin load và chi phí.

### 8.2. Chọn TTL hợp lý

| Loại nội dung | Khoảng TTL minh họa | Đánh đổi |
| --- | --- | --- |
| Ảnh thumbnail chỉ cho thành viên | 1–5 phút | Đỡ lộ dài nhưng phải cấp URL thường xuyên |
| PDF tải một lần | 1–10 phút | Download chậm hoặc retry có thể cần URL mới |
| Video segment streaming | 5–15 phút tùy cách phát | Cần cân bằng số Range/segment requests và khả năng refresh |
| File public không có quyền truy cập | Có thể không cần ký | Giảm phức tạp nếu nội dung thực sự công khai |

Các giá trị trên là **ví dụ**, không phải mặc định bắt buộc. TTL quá ngắn có thể làm tải file lớn bị 403 khi retry/Range; TTL quá dài làm link bị lộ còn dùng được lâu. Hãy đo hành vi client thực và chính sách thu hồi quyền để lựa chọn.

### 8.3. Kiểm soát lỗi chung

Nếu API cấp URL bị lỗi nhưng nội dung đã cache tại POP, client không nhận được URL mới. Vì vậy:

- Chạy API cấp quyền có HA theo mô hình ECS/ACK/ALB phù hợp.
- Dùng time synchronization cho máy ký và giám sát NTP.
- Có kế hoạch rotate secret và backup cấu hình signing type/TTL.
- Đảm bảo cache key không gắn với user nếu đối tượng có thể dùng chung.
- Chọn thời gian giữ object OSS và chính sách versioning/backup theo nghiệp vụ.
- Chuẩn bị rollback nếu cấu hình signing ở edge thay đổi trước khi tất cả backend ký theo type mới.

## 9. Quy trình cấu hình bằng Alibaba Cloud console

Các tên menu dưới đây theo **Alibaba Cloud CDN**; DCDN/ESA có UI và khả năng khác. Thao tác trên tài nguyên học tập được phép, không dùng khóa thật trong ví dụ công khai.

### Bước 1 – Chuẩn bị origin và domain

1. Tạo OSS bucket **private** và upload một file thử (ví dụ **demo/hello.txt**) hoặc chuẩn bị origin ECS/ALB.
2. Tạo accelerated domain **media.example.com** trong CDN console; cấu hình origin là OSS bucket đúng loại.
3. Xác minh quyền quản lý domain/DNS và tạo **CNAME** từ media.example.com tới DNS name CDN do console cung cấp.
4. Kiểm tra trạng thái domain Active và sự phân giải DNS.

### Bước 2 – Bật HTTPS cho edge

1. Vào **CDN → Domain Names → Manage → HTTPS**.
2. Bật HTTPS Secure Acceleration và chọn chứng chỉ cho media.example.com.
3. Cấu hình TLS versions/cipher policy và HTTP→HTTPS redirect phù hợp.
4. Nếu origin là web server HTTPS, bật **Origin Protocol Policy = HTTPS** và xác minh TLS/certificate ở origin.
5. Kiểm tra bằng curl trên domain thật và giám sát hạn chứng chỉ.

### Bước 3 – Cho CDN fetch OSS private

1. Mở **Origin Fetch**, tìm chức năng **Alibaba Cloud OSS Private Bucket Access**.
2. Kiểm tra hoặc tạo authorization của CDN qua RAM/STS theo hướng dẫn và quyền tối thiểu.
3. Bật private bucket origin fetch cho domain được chọn, xác nhận loại bucket/account.
4. Kiểm thử fetch từ CDN; khi chưa bật URL signing, nội dung **có thể công khai tại domain CDN** nên chỉ thử với file không nhạy cảm.
5. Không đổi bucket thành public-read để khắc phục một lỗi origin permission.

### Bước 4 – Cấu hình URL signing ở edge

1. Trong **CDN → Domain Names → Manage → Access Control → URL Signing**, bật signing.
2. Chọn **Type A** nếu backend triển khai Type A; hai phía phải cùng kiểu.
3. Đặt **Primary Key/Secondary Key** an toàn và TTL, ví dụ **300 giây** cho lab.
4. Cấu hình backend cấp URL với cùng key và cách dựng chuỗi.
5. Dùng **Signed URL Generator** trong console để đối chiếu mẫu tạo bởi backend.
6. Xác minh **thiếu chữ ký → 403**, **sai chữ ký → 403**, **hết hạn → 403** và **URL hợp lệ → 200/206** nếu object tồn tại.

**Không bật URL signing trên domain đang phục vụ hàng triệu link chưa ký mà chưa có kế hoạch chuyển đổi.** Sau bật, các request chưa có tham số hợp lệ sẽ bị từ chối, dễ gây sự cố toàn hệ thống.

### Bước 5 – Thêm rule chống abuse

Tùy nhu cầu:

- Bật **Referer allowlist** nếu muốn hạn chế hotlinking từ trang khác và đã kiểm tra client thiếu Referer.
- Dùng IP/UA rules nếu có dải đối tác hoặc loại client rõ ràng.
- Dùng WAF/rate limit/bot protection trên sản phẩm edge có hỗ trợ.
- Dùng remote auth nếu yêu cầu kiểm tra quyền theo session/entitlement thay đổi theo thời gian.

Mỗi rule mới phải có bộ test **allow/deny**, kết quả log và kế hoạch rollback khi false positive.

### Bước 6 – Theo dõi, xác minh và vận hành

Xem CDN access logs, Origin Fetch logs/OSS access logs, cache hit ratio, data transfer, 403 theo nguyên nhân, 4xx/5xx và chi phí HTTPS requests. Kiểm tra retention và masking/redaction của signed URL trong log, tránh để secret hoặc bearer URL lộ ở nơi nhiều người đọc.

## 10. Kiểm thử URL signing và edge access control

Một ma trận test tối thiểu trước khi đưa production:

| Thử nghiệm | Request mẫu | Kỳ vọng |
| --- | --- | --- |
| URL hợp lệ, còn hạn | GET file qua CDN có auth_key hợp lệ | 200 hoặc 206 nếu Range |
| Không có signature | GET cùng file không có auth_key | 403 ở edge |
| Signature bị sửa một ký tự | Thay chữ trong md5hash | 403 |
| Timestamp hết hạn | Dùng URL đã quá TTL | 403 |
| Đổi path sau khi ký | Dùng chữ ký file A để tải file B | 403 |
| Client tự đổi encoding | Thay percent-encoding path | Thông thường 403 nếu canonical path thay đổi |
| Direct OSS anonymous | GET object từ endpoint OSS bucket private | 403 |
| HTTPS edge | GET bằng https://media.example.com | TLS hợp lệ, nội dung đúng |
| HTTP redirect | GET bằng http://media.example.com | 301/302 tới HTTPS nếu đã bật |
| Auth đúng nhưng origin bị chặn | Dùng URL hợp lệ trong khi CDN không có quyền OSS | Lỗi origin permission/403 hoặc 5xx tùy trường hợp |
| Referer không được phép | Request từ domain ngoài allowlist | Bị chặn khi rule áp dụng |
| Đường vào trực tiếp ECS origin | Truy cập origin không qua CDN | Bị hạn chế theo chính sách origin |
| Cache hit với hai URL ký khác nhau | Hai signed URLs hợp lệ cho cùng object | Tài nguyên cache dùng chung theo cache key xác nhận |

Ví dụ kiểm thử bằng curl sau khi đã tạo URL ký ở backend hoặc console:

~~~bash
# URL đã ký thực tế; không ghi vào log công khai
curl -I "https://media.example.com/demo/hello.txt?auth_key=REPLACE_WITH_VALID_VALUE"

# URL không có chữ ký: kỳ vọng edge từ chối nếu signing bật
curl -i "https://media.example.com/demo/hello.txt"

# Kiểm thử Range request cho file media
curl -i -H "Range: bytes=0-1023" \
  "https://media.example.com/videos/demo.mp4?auth_key=REPLACE_WITH_VALID_VALUE"

# Chuyển hướng HTTP
curl -I "http://media.example.com/demo/hello.txt"
~~~

Lưu ý một số CDN trả mã khác cho **HEAD** và **GET** tùy origin, rule và policy. Với test quyền truy cập, nên kiểm tra cả request GET thật. Dữ liệu giả định **REPLACE_WITH_VALID_VALUE** không phải chữ ký hợp lệ; phải thay bằng URL được cấp từ hệ thống lab.

### 10.1. Kiểm thử đồng hồ và hết hạn

1. Đồng bộ giờ UTC/NTP của server ký.
2. Tạo signed URL ngắn hạn, ghi timestamp phát hành (không ghi secret).
3. Gửi request trước khi hết hạn → mong đợi thành công.
4. Sau khi quá timestamp+TTL, gửi **một request mới** → mong đợi 403.
5. Tạo URL mới cho cùng file → lại thành công nếu người dùng vẫn có quyền.

URL đã được dùng để download trước khi hết hạn không có nghĩa hệ thống thu hồi được những byte client đã nhận hoặc bản sao local. Đối với video Range/segment, mỗi request phát sinh sau thời điểm hết hạn có thể cần URL mới.

### 10.2. Kiểm thử rotation

Trong lab, thử quy trình thay khóa:

- Key A ký và POP chấp nhận.
- Bật Key B trong CDN mà vẫn chấp nhận A theo cơ chế primary/secondary.
- Backend chuyển sang B; các URL mới hợp lệ.
- Sau thời gian TTL của URL A, bỏ A; xác nhận URL cũ bị từ chối và B vẫn chạy.

Nếu rotation ngay lập tức làm 403 trên lượng lớn request, cần có rollback về bộ key tương thích và đánh giá tình huống key bị lộ trước khi bật lại.

## 11. Chẩn đoán 403, TLS và cache miss

### 11.1. 403 ở edge hay 403 ở origin?

Cùng một mã HTTP 403 nhưng có thể đến từ nhiều nơi:

| Triệu chứng | Giả thuyết | Bằng chứng cần tìm |
| --- | --- | --- |
| Không có auth_key, CDN trả 403 | URL signing đang bật | CDN Access Control, header/log auth |
| auth_key có nhưng 403 | Sai key, type, URI, timestamp, TTL | Signed URL Generator, log thời gian, đường dẫn |
| Thông tin lỗi **denied by req auth** | CDN URL authentication từ chối | Response header **X-Tengine-Error** khi có, log CDN |
| Chỉ file OSS private trả 403 | CDN chưa được cấp quyền origin fetch | RAM/STS, bucket policy, OSS AccessDenied |
| 403 sau khi bật private OSS origin fetch | Xung đột chữ ký OSS query với Authorization header | Query ở origin fetch và cấu hình private bucket access |
| 403 sau bật Referer policy | Referer thiếu hoặc không trong allowlist | Referer header, rule và thứ tự |
| 403 do WAF | Custom/managed rule chặn | WAF event log và rule ID |
| URL hợp lệ lúc đầu, sau bị 403 | Timestamp đã hết hạn, key bị rotate | Giờ server/CDN, TTL, key đang dùng |
| Origin trả 200 nhưng client không tải được | Edge policy, TLS hoặc cache/rule | Log tại POP, so sánh với origin |

Tài liệu CDN có hướng dẫn đọc header **X-Tengine-Error: denied by req auth** để phân biệt thiếu auth_key, sai md5hash hoặc timestamp hết hạn. Header phụ thuộc sản phẩm và đường xử lý, nên không xem thiếu header là bằng chứng chắc chắn rằng CDN không chặn request.

### 11.2. TLS errors

Nếu trình duyệt báo chứng chỉ không tin cậy hoặc hostname mismatch:

1. Kiểm tra chứng chỉ của **domain CDN** (SAN, chain, ngày hết hạn).
2. Kiểm tra CNAME DNS đang trỏ đúng domain accelerated và không còn record sai.
3. Kiểm tra TLS versions/cipher đã bật có hỗ trợ client đang dùng.
4. Nếu lỗi là **origin fetch 502/5xx**, kiểm tra riêng HTTPS origin policy, SNI/Host, certificate origin, cổng và firewall.
5. Kiểm tra redirect loop do edge/origin cùng redirect với quy tắc không tương thích.

### 11.3. Cache hit thấp hoặc phí origin tăng

Một vài nguyên nhân:

- Edge và backend không đồng bộ signing type/key khiến nhiều request 403.
- Tùy chọn cache key giữ query authentication hoặc query ảnh không chuẩn, tạo nhiều biến thể cache.
- Backend gắn query khác nhau cho cùng object trong URL gốc mà CDN không normalize theo ý muốn.
- Cache TTL ngắn hoặc rule bypass cache đang áp dụng.
- Bật/tắt URL signing không đồng bộ backend; theo tài liệu CDN, **tắt signing ở CDN nhưng client vẫn gửi tham số ký** có thể khiến CDN không xóa tham số và chuyển nhiều request về origin, làm tăng cache miss và chi phí.
- Lưu lượng chuyển qua HTTPS và WAF/bot challenge làm tăng hạng mục request processing.

Khi purge hoặc prefetch, sử dụng URL **khớp effective cache key**. Không đưa signed URL mới bất kỳ vào purge nếu tính năng purge không tự loại signature. Ghi nhận rõ cách canonicalize/query filter của domain để vận hành nhất quán.

## 12. Tính sẵn sàng, bảo mật và chi phí

### 12.1. Chỉ số cần quan sát

| Metric/log | Diễn giải | Hành động |
| --- | --- | --- |
| **Edge 403 theo nguyên nhân** | Chữ ký sai, hết hạn, Referer/IP/WAF chặn | Phân biệt abuse và lỗi backend ký URL |
| **4xx/5xx từ origin** | OSS/ALB/ECS trả lỗi | Kiểm tra quyền origin, TLS, backend và kết nối |
| **Cache hit ratio/byte hit ratio** | Tỷ lệ request/byte phục vụ từ POP | Điều chỉnh cache TTL và cache key |
| **Origin fetch traffic và request** | Tải và chi phí về origin | Tối ưu cache, xử lý cache stampede |
| **HTTPS request count** | Số request TLS ở CDN | Ước tính chi phí HTTPS |
| **Bandwidth/data transfer** | Lưu lượng truyền ra Internet và tới origin | Dự toán, theo dõi burst và abuse |
| **WAF/rate limit events** | Request bị block/challenge | Điều chỉnh rule để giảm false positive |
| **Certificate expiration** | Chứng chỉ sắp hết hạn | Cảnh báo và gia hạn trước hạn |
| **Signed URL issue/validation failures** | Lỗi đồng bộ key, clock, encoding | Kiểm tra server ký và console |
| **Latency và origin error rate** | Chất lượng thực tế | Điều tra mạng/ứng dụng/cache |

**Chi phí cần mô hình hóa**: CDN data transfer, HTTPS static requests, origin fetch, lưu trữ/GET ở OSS, chứng chỉ, WAF/ESA/rate limiting tùy gói, log retention, remote authentication server và các kết nối khác. **URL signing bản thân không có phí riêng** theo tài liệu CDN 2026, nhưng request bị từ chối vẫn có thể tạo lưu lượng/HTTPS processing được tính phí.

### 12.2. Công thức minh họa ước tính tài nguyên

Giả sử trong một ngày:

- Có **1.000.000 request** tới domain CDN.
- **90% cache hit ratio** theo số request.
- File trung bình 200 KB và giả định phân bố kích thước tương đồng giữa hit/miss.

Khi đó:

\[
\text{Origin fetch requests} \approx 1.000.000 \times (1-0,9) = 100.000
\]

Theo giả định đơn giản, khoảng **20 GB** dữ liệu phải fetch từ origin nếu mỗi cache miss tải 200 KB, so với khoảng **200 GB** client data transfer trước overhead. Đây là bài toán **ước lượng**, vì byte hit ratio có thể khác request hit ratio, compression, HTTP Range, cache invalidation và lỗi sẽ thay đổi số liệu thực.

Không tính USD từ các số này khi chưa có **đơn giá hiện hành** và vùng phân phối; ưu tiên theo dõi billing thật và đặt budget/cảnh báo theo project/costcenter.

### 12.3. Checklist bảo mật tối thiểu

1. Origin OSS **private**, CDN chỉ được quyền đọc theo mô hình phù hợp.
2. Domain CDN bật **HTTPS** với cert hợp lệ; redirect HTTP→HTTPS nếu chính sách yêu cầu.
3. Origin fetch **HTTPS** khi cần mã hóa toàn tuyến, certificate origin được kiểm tra.
4. Nội dung private tại CDN có **URL signing** hoặc cơ chế authorization tương xứng.
5. Secret key nằm ở backend tin cậy, có rotation và access control.
6. API cấp URL xác thực người dùng, kiểm tra quyền và chống lạm dụng.
7. Tài nguyên riêng theo user không bị cache dùng chung ngoài ý muốn.
8. Origin ECS/ALB không có đường public bypass nếu không có bảo vệ tương đương.
9. Có log và cảnh báo cho 403/5xx, TLS, traffic và chi phí.
10. Có kiểm thử no-sign, wrong-sign, expired, direct-origin, cache hit và key rotation.

## 13. Bài thực hành: phân phối video có quyền truy cập trên Alibaba Cloud

**Bối cảnh:** Nền tảng học trực tuyến sử dụng ứng dụng Spring Boot trên ECS hoặc ACK để cấp quyền khóa học. Video lưu trong **OSS bucket private**, được tăng tốc bằng Alibaba Cloud CDN. Người dùng đã mua khóa học được cấp signed URL **5 phút**, người chưa mua không được xem.

### Nhiệm vụ A – Thiết kế kiến trúc

Vẽ sơ đồ có đủ:

- Client, DNS CNAME tới domain accelerated **media.example.com**.
- CDN POP, HTTPS certificate, URL signing và cache.
- Spring Boot API kiểm tra login/entitlement rồi phát signed URL.
- OSS private origin và quyền origin fetch của CDN.
- Monitoring/alert và chính sách bảo vệ direct-origin.

Lập bảng ai chịu trách nhiệm cho từng lớp: quyền ứng dụng, khóa ký, quyền RAM/OSS, chứng chỉ edge, chứng chỉ origin, cache TTL, URL TTL và ngân sách.

### Nhiệm vụ B – Chọn thông số và giải thích

| Thông số | Giá trị lab tham khảo | Câu hỏi cần trả lời |
| --- | --- | --- |
| HTTPS edge | Bật, cert đúng domain | Có redirect HTTP không? |
| Origin | OSS private | CDN có STS/role đọc bucket không? |
| Signing type | **A** | Backend và CDN dùng đúng cùng type/key chứ? |
| URL TTL | 300 giây | Có đủ cho download/video segment không? |
| Cache TTL | Ví dụ 1 giờ cho video chung | Cache key có loại signature không? |
| Referer rule | Có thể bật bổ sung | Client thiếu Referer có bị chặn nhầm không? |
| Rate limit | Theo API cấp URL và edge khả dụng | Đặt ngưỡng ra sao để giảm abuse? |
| Logging | Bật theo nhu cầu | Có cần che signature và giới hạn retention không? |

Từng lựa chọn phải đi kèm lý do, ví dụ cache TTL **khác** URL TTL và tại sao URL signing không tự hạn chế người dùng chia sẻ link trong 300 giây.

### Nhiệm vụ C – Kiểm tra chức năng

Trong môi trường học tập được phép:

1. Xác nhận OSS bucket private, direct anonymous GET bị từ chối.
2. Bật CDN origin fetch private, kiểm tra CDN được phép lấy file test.
3. Bật HTTPS, xác nhận chứng chỉ, redirect và TLS theo policy.
4. Bật Type A signing với khóa thử nghiệm được bảo vệ trên backend.
5. Dùng Signed URL Generator để so sánh URL ký với backend.
6. Gửi request hợp lệ, không có chữ ký, sai chữ ký, path bị sửa và hết hạn.
7. Dùng hai URL ký hợp lệ cho cùng object để đối chiếu cache key/hit.
8. Thử đổi key theo quy trình rotation; ghi nhận cách rollback.
9. Rà soát access log, 403, 5xx, origin fetch, cache hit và chi phí.

Chỉ tạo/xóa tài nguyên trong môi trường lab được giao và thu hồi theo quy trình. Nếu không có tài khoản hoặc ngân sách, hoàn thành bảng kiểm tra bằng cấu hình/sơ đồ và dự đoán kết quả theo tài liệu; không cần phát sinh phí thật.

### Nhiệm vụ D – Phân tích tình huống lỗi

| Tình huống | Nguyên nhân có thể | Cách điều tra/khắc phục |
| --- | --- | --- |
| Link hợp lệ từ API nhưng CDN trả 403 | Sai key, type, timestamp, canonical URI | So sánh Signing Generator, log và đồng hồ |
| Mọi client bị 403 sau khi bật signing | Frontend còn dùng URL không ký | Chuyển frontend/backend theo kế hoạch, rollback nếu cần |
| URL CDN đọc được nhưng OSS trực tiếp trả 403 | OSS private origin được CDN ủy quyền | Đây là mục tiêu mong muốn nếu edge được bảo vệ |
| Có thể tải file không cần ký qua CDN | URL signing chưa bật ở domain/rule đúng | Kiểm tra toàn bộ accelerated domains/paths |
| Chỉ một số file bị 403 từ OSS | Quyền, object key, signature conflict | Đọc OSS AccessDenied, origin host/path và role |
| Tải video bị 403 khi tua sau 5 phút | Range request mới dùng URL hết hạn | Cấp lại signed URL sau kiểm tra quyền, điều chỉnh TTL nếu phù hợp |
| 403 tăng bất thường sau đổi key | Không đồng bộ primary/secondary | Kiểm tra hai phía và thực hiện rotation có giai đoạn chuyển |
| CDN trả nội dung hồ sơ của người khác | Cache key không phân biệt user, response private bị cache | Tắt cache nội dung cá nhân, sửa policy và đánh giá dữ liệu lộ |
| Phí origin tăng đột biến sau khi tắt signing | Tham số ký vẫn có trong request, cache miss | Đồng bộ tắt signing ở backend/client và CDN |

### Tiêu chí hoàn thành

Người học hoàn thành khi mô tả đúng **hai chặng HTTPS**, **ba lớp quyền (ứng dụng/edge/origin)**, tạo và kiểm chứng được quy trình ký URL, phân biệt URL TTL với cache TTL, bảo vệ OSS private, hiểu vì sao Referer không đủ cho tài nguyên trả phí và có ma trận log/giám sát/chi phí.

## 14. Sai lầm phổ biến và cách phòng tránh

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ bật HTTPS mà coi file đã private | Ai biết URL vẫn đọc được | Bổ sung URL signing/auth tại edge |
| Bật HTTPS ở CDN nhưng origin dùng HTTP | Chặng POP→origin không mã hóa | Cấu hình origin HTTPS theo nhu cầu |
| Chứng chỉ origin hết hạn, edge cert vẫn tốt | Origin fetch lỗi TLS/5xx | Quản lý chứng chỉ hai chặng riêng |
| Bật cert nhưng quên HTTP redirect | Client vẫn có thể truy cập bằng HTTP | Cấu hình force HTTPS/HSTS phù hợp |
| Ghi secret URL signing trong frontend | Người khác có thể tự ký URL | Chỉ ký trong backend tin cậy |
| Dùng một URL ký quá lâu | Link bị chia sẻ và dùng lại trong TTL | Chọn TTL ngắn phù hợp, rotation/remote auth |
| Dùng OSS presigned URL như CDN auth_key | POP không thể kiểm tra theo luật CDN | Dùng CDN URL signing riêng, quyền origin fetch riêng |
| Chuyển OSS bucket thành public để sửa 403 | Origin có thể bị truy cập bỏ qua edge | Bật private bucket origin fetch và phân quyền đúng |
| Cho CDN fetch OSS private rồi không bật edge auth | Nội dung private có thể public qua CDN domain | Bật URL signing hoặc authorization thích hợp |
| Coi Referer là danh tính không thể giả mạo | Hotlinking/đọc file vẫn có thể xảy ra | Dùng signed URL hoặc remote auth |
| URL signing và cache dùng chung cho hóa đơn từng user | Rò rỉ dữ liệu cá nhân giữa user | Bypass cache, no-store, kiểm tra entitlement |
| Ký path chưa canonicalize | URL có dấu cách/Unicode trả 403 | Chuẩn hóa percent-encoding ở hai phía |
| Quên cache query ảnh | CDN trả nhầm kích thước/biến thể | Giữ business query params cần thiết trong cache key |
| Ngắt key cũ trước khi URL hết TTL | Người dùng hợp lệ gặp 403 | Rotation theo giai đoạn primary/secondary |
| Bật signing trên domain production ngay | Toàn bộ link cũ 403 | Deploy sign URL cho client/backend trước, thử canary |
| Tắt signing chỉ ở CDN | Tham số ký gây cache miss và tăng origin traffic | Đồng bộ thay đổi ứng dụng và CDN |
| Không theo dõi blocked traffic | 403/HTTPS request vẫn có chi phí | Bật log, đặt cảnh báo và budget |
| Mặc định CDN kiểm soát origin direct access | Bỏ qua edge bằng domain/IP origin | Áp dụng origin access control riêng |

## 15. Câu hỏi tự kiểm tra

**1. HTTPS trên CDN bảo vệ những chặng nào?**

Chứng chỉ HTTPS của domain accelerated bảo vệ **client→POP**. Muốn mã hóa cả **POP→origin**, phải cấu hình origin protocol HTTPS và kiểm tra TLS/certificate ở origin.

**2. Nếu OSS bucket private và CDN được quyền origin fetch, ai biết CDN URL có đọc được file không?**

Có thể đọc nếu **không bật access control tại edge**, vì CDN được ủy quyền lấy file. Cần URL signing hoặc authorization tương ứng cho tài nguyên private.

**3. Vì sao chỉ dùng Referer allowlist chưa đủ bảo vệ video trả phí?**

Referer có thể thiếu hoặc giả mạo, không chứng minh danh tính/entitlement. Signed URL hoặc xác thực nghiệp vụ mới kiểm soát được quyền truy cập.

**4. CDN URL signing khác OSS presigned URL ở đâu?**

CDN POP kiểm tra URL theo secret/type đã cấu hình cho CDN; OSS presigned URL được OSS endpoint kiểm tra. Chữ ký ở hai cơ chế khác nhau và không được tráo đổi.

**5. Type A có những thành phần nào?**

Type A mang **timestamp-rand-uid-md5hash** trong **auth_key**. Hash được tính từ URI, timestamp, rand, uid và PrivateKey theo thứ tự tài liệu Type A.

**6. TTL của signed URL = 5 phút, TTL cache = 1 giờ. Sau 10 phút nội dung vẫn còn cache thì link cũ có được tải không?**

Request mới bằng signed URL cũ phải bị từ chối nếu đã hết hạn, dù object vẫn còn trong POP cache.

**7. Vì sao cùng file với hai signed URLs khác nhau vẫn có thể cache hit?**

Sau khi URL hợp lệ, CDN loại bỏ tham số auth để xây dựng cache key theo URL gốc; các request đã được cấp quyền có thể dùng chung object.

**8. Tại sao URL signing không đủ để thu hồi ngay quyền của người dùng trong thời gian TTL?**

Signed URL hợp lệ là bearer capability. Nếu cần quyền thay đổi tức thời, phải rút ngắn TTL hoặc dùng cơ chế auth trực tuyến phù hợp.

**9. Tại sao tải video sau vài phút có thể gặp 403 khi tua?**

Client có thể phát sinh HTTP Range/segment request mới dùng URL đã hết hạn. Cần cơ chế xin URL mới hoặc TTL được thiết kế theo hành vi streaming.

**10. Khi thấy 403, làm sao xác định do CDN hay OSS?**

Kiểm tra edge access log, header lỗi URL auth, trạng thái signing/Referer/WAF; nếu request vượt POP mà origin từ chối, kiểm tra OSS access log, bucket policy và quyền private origin fetch.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Edge / POP** | Điểm hiện diện CDN phục vụ nội dung gần người dùng |
| **Origin** | Nguồn nội dung, ví dụ OSS bucket hoặc ECS/ALB/ACK |
| **Accelerated domain** | Tên miền được cấu hình phục vụ qua Alibaba Cloud CDN |
| **TLS termination** | POP kết thúc và giải mã TLS ở chặng client |
| **HTTPS origin fetch** | CDN dùng TLS để lấy dữ liệu từ origin |
| **Signed URL** | URL chứa chữ ký và thông tin thời gian để POP kiểm tra |
| **TTL (signed URL)** | Thời hạn chấp nhận request mới bằng URL ký |
| **Cache TTL** | Thời gian POP giữ object trong cache |
| **Cache key** | Khóa dùng xác định object nào tương ứng với request |
| **Auth key** | Tham số xác thực Type A trên Alibaba Cloud CDN |
| **Private OSS origin fetch** | CDN có quyền riêng để đọc bucket OSS private |
| **Referer hotlink protection** | Lọc request dựa trên nguồn trang theo Referer |
| **Remote authentication** | POP hỏi auth server để quyết định cấp quyền |
| **WAF** | Web Application Firewall bảo vệ ứng dụng HTTP ở edge |
| **Rate limiting** | Hạn chế tốc độ request theo điều kiện |
| **Cache hit ratio** | Tỷ lệ request được đáp ứng từ POP cache |
| **Origin fetch** | POP lấy nội dung từ nguồn khi cần |
| **HSTS** | HTTP Strict Transport Security, chính sách trình duyệt ưu tiên HTTPS |
| **STS** | Security Token Service, cung cấp thông tin xác thực tạm thời |

## Tài liệu tham khảo chính thức

Các trang dưới đây được kiểm tra theo tài liệu Alibaba Cloud cập nhật trong **năm 2026**. Khi triển khai, cần đối chiếu phiên bản CDN/DCDN/ESA, Region, gói dịch vụ và điều kiện tính phí thực tế.

1. [Alibaba Cloud CDN – Configure an HTTPS certificate](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-an-ssl-certificate).
2. [Alibaba Cloud CDN – Configure the origin protocol policy](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-the-origin-protocol-policy).
3. [Alibaba Cloud CDN – HTTPS troubleshooting guide](https://www.alibabacloud.com/help/en/cdn/user-guide/https-troubleshooting-guide).
4. [Alibaba Cloud CDN – Configure URL signing](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-url-signing).
5. [Alibaba Cloud CDN – Type A signing](https://www.alibabacloud.com/help/en/cdn/user-guide/type-a-signing).
6. [Alibaba Cloud CDN – URL signing examples](https://www.alibabacloud.com/help/en/cdn/user-guide/url-signing-examples).
7. [Alibaba Cloud CDN – Access control overview](https://www.alibabacloud.com/help/en/cdn/user-guide/access-control-overview).
8. [Alibaba Cloud CDN – Referer hotlink protection](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-a-referer-whitelist-or-blacklist-to-enable-hotlink-protection).
9. [Alibaba Cloud CDN – Configure remote authentication](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-remote-authentication).
10. [Alibaba Cloud CDN – Origin fetch from a private OSS bucket](https://www.alibabacloud.com/help/en/cdn/user-guide/grant-alibaba-cloud-cdn-access-permissions-on-private-oss-buckets).
11. [Alibaba Cloud CDN – Access control troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/access-control-troubleshooting-guide).
12. [Alibaba Cloud CDN – Back-to-origin troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/back-to-origin-troubleshooting).
13. [Alibaba Cloud OSS – CDN acceleration](https://www.alibabacloud.com/help/en/oss/user-guide/cdn-acceleration).
14. [Alibaba Cloud ESA – WAF overview](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/user-guide/waf-overview/).

**Ghi nhớ:** HTTPS mã hóa đường truyền, URL signing kiểm tra quyền truy cập có thời hạn tại edge, còn quyền **origin fetch** cho phép CDN đọc dữ liệu nguồn. Một thiết kế an toàn phải kiểm chứng **đúng ba lớp này**, ngăn đường truy cập vòng qua edge, đặt cache policy tương ứng mức nhạy cảm dữ liệu và giám sát cả bảo mật lẫn chi phí.
