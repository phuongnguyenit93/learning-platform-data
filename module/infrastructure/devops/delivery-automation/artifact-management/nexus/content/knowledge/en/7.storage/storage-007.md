# Hiểu tác động của độ trễ lưu trữ lên tải lên và tải xuống trong Nexus Repository

## 1. Bối cảnh: vì sao kho artifact có thể chậm dù mạng nhanh?

Trong chuỗi build và phát hành, **Sonatype Nexus Repository** nhận artifact từ CI/CD, lưu chúng vào blob store và phục vụ hàng loạt lượt tải xuống của Maven, npm hoặc Docker. Khi một pipeline deploy thư viện JAR mất vài chục giây, một lượt `npm install` kéo dài bất thường hoặc lệnh `docker pull` bị treo, nhiều người chỉ kiểm tra băng thông mạng. Tuy nhiên, thời gian còn phụ thuộc vào **độ trễ lưu trữ**: mỗi lần Nexus cần ghi, đọc, tìm hoặc xác nhận dữ liệu, hệ thống lưu trữ và metadata đều có thể thêm thời gian chờ.

Một hệ thống đạt tốc độ đọc tuần tự cao vẫn có thể phản hồi kém khi phải xử lý **rất nhiều file nhỏ**. Ngược lại, file Docker image lớn có thể bị giới hạn chủ yếu bởi băng thông và khả năng xử lý streaming, ngay cả khi thời gian bắt đầu đọc từ blob store rất thấp.

Bài thuộc chương **Lưu trữ** của module vận hành Nexus Repository, với trọng tâm là **tác động của độ trễ lưu trữ lên upload và download**. Mục tiêu là giúp người vận hành xác định đúng điểm nghẽn thay vì chỉ tăng CPU, bộ nhớ hoặc đường mạng khi chưa có bằng chứng.

Sau bài học, người học có thể:

1. Phân biệt **latency**, **throughput**, **IOPS**, **queue depth** và **tail latency** trong ngữ cảnh artifact repository.
2. Mô tả các bước khiến upload/download phải chờ blob store, metadata/database, upstream hoặc reverse proxy.
3. Giải thích vì sao Maven/npm với nhiều asset nhỏ có đặc điểm khác Docker layer lớn và vì sao cache hit khác cache miss.
4. Thiết kế phép đo có kiểm soát để xác định điểm chậm nằm ở client, proxy, Nexus, metadata, blob store hay upstream.
5. Lựa chọn biện pháp tối ưu phù hợp, cùng kiểm chứng kết quả bằng p95/p99, thời gian tải và tỷ lệ lỗi.

> Ví dụ URL, tốc độ, độ trễ và số liệu trong bài đều **mang tính minh họa**. Hành vi của Nexus, metadata store, blob store filesystem hoặc object storage có thể thay đổi theo phiên bản, cấu hình và môi trường triển khai. Cần đo trên hệ thống thật trước khi quyết định nâng cấp hoặc thay đổi kiến trúc.

## 2. Những đại lượng quan trọng

### 2.1. Độ trễ (latency) khác tốc độ truyền (throughput)

| Đại lượng | Ý nghĩa | Cách hiểu khi dùng Nexus |
| --- | --- | --- |
| **Latency** | Thời gian một thao tác hoặc request phải chờ hoàn tất, thường đo ms | Mất bao lâu để lấy metadata, mở blob hoặc ghi nhận nội dung |
| **Throughput** | Lượng dữ liệu hoặc số tác vụ xử lý trong một đơn vị thời gian | MiB/s tải gói, request/s, artifact/s |
| **IOPS** | Số thao tác I/O mỗi giây mà hệ thống xử lý | Quan trọng khi có nhiều truy cập nhỏ, metadata hoặc file nhỏ |
| **Queue depth** | Số thao tác đang chờ hoặc đang được lưu trữ xử lý | Hàng đợi lớn khiến latency tăng khi hệ thống bận |
| **p50, p95, p99** | Phân vị thời gian phản hồi; p95 là ngưỡng mà 95% phép đo không vượt quá | Giúp phát hiện nhóm request chậm nhất bị che bởi giá trị trung bình |
| **TTFB** | Time To First Byte: từ lúc bắt đầu request đến byte phản hồi đầu tiên theo cách đo của client | Phân biệt chậm trước khi stream dữ liệu với chậm khi đang stream |
| **Durability** | Mức bảo đảm dữ liệu vẫn tồn tại sau lỗi theo cam kết của backend | Không nên tăng tốc bằng cách đánh đổi khả năng lưu an toàn mà chưa đánh giá |

**Latency thấp không bảo đảm throughput cao**, vì throughput còn phụ thuộc băng thông, kích thước payload, mức song song và giới hạn CPU. Ngược lại, băng thông mạng lớn cũng không xóa được nhiều lượt chờ nối tiếp do metadata hoặc các asset nhỏ.

### 2.2. Một công thức ước lượng có giới hạn

Với một request đơn giản, có thể hình dung:

~~~text
Thời gian client cảm nhận
  ≈ DNS + TCP/TLS + thời gian chờ xử lý
    + thời gian đến byte đầu tiên
    + thời gian truyền phần còn lại
~~~

Không nên cộng TTFB thêm một lần nữa nếu công cụ đo đã tính DNS, TCP/TLS và thời gian server xử lý vào TTFB. Để ước lượng một request theo các **thành phần không chồng lặp**, có thể dùng:

~~~text
T_total ≈ T_connect_and_TLS + T_wait_before_body + T_transfer
~~~

Còn phía Nexus, một request có thể chờ qua nhiều công đoạn:

~~~text
T_service ≈ T_auth + T_metadata + T_blob_IO
            + T_other_processing + T_queue
~~~

Đây chỉ là **mô hình tư duy**. Các công đoạn có thể chạy song song, streaming chồng lấp I/O với network và cache có thể bỏ qua vài bước; vì vậy không được cộng các metric có phần thời gian trùng nhau rồi tuyên bố đó là một phép đo chính xác.

### 2.3. Ví dụ về số lượng thao tác nhỏ

Giả sử một lượt build cần **2.000 asset nhỏ**, mỗi asset tạo thêm trung bình **12 ms chờ lưu trữ nằm trên đường xử lý nối tiếp**:

~~~text
2.000 × 12 ms = 24.000 ms = 24 giây
~~~

Đây là phần thời gian chờ **lý thuyết khi xử lý tuần tự**, chưa tính cache, tải song song hoặc việc nhiều thao tác được gộp lại. Nếu Maven/npm tải nhiều asset song song, tổng thời gian có thể giảm; nếu bị giới hạn concurrency hoặc queue depth, tail latency lại có thể tăng.

Một file 500 MiB trên đường truyền hiệu dụng 100 MiB/s cần tối thiểu khoảng:

~~~text
500 MiB / 100 MiB/s = 5 giây truyền dữ liệu
~~~

Thêm 20 ms độ trễ mở blob không nhất thiết làm tổng thời gian tăng nhiều. Nhưng nếu throughput của blob store chỉ còn 20 MiB/s, riêng phần đọc có thể chiếm khoảng 25 giây. Điều quan trọng là **xác định bước nào đang chiếm tỷ trọng lớn nhất**.

## 3. Nexus truy cập dữ liệu ở đâu?

Nexus quản lý metadata về repository/component/asset và nội dung thực của artifact. Đường đi khái quát:

~~~mermaid
flowchart LR
  C["CI / Maven / npm / Docker"] -->|"HTTPS"| P["Reverse proxy / ingress"]
  P --> N["Nexus Repository"]
  N <-->|"Tra cứu, cập nhật"| M["Metadata / database"]
  N <-->|"Đọc và ghi nội dung"| B["Blob store"]
  N <-->|"Cache miss qua proxy repo"| U["Upstream registry"]
  N -->|"Response"| P
~~~

Các bước thực hiện cụ thể tùy định dạng, loại repository, chính sách cache và phiên bản Nexus. Không giả định một request sẽ luôn đi qua tất cả nhánh trên, cũng không suy ra thứ tự ghi metadata/blob trong mọi trường hợp.

### 3.1. Vai trò của metadata/database

Metadata giúp Nexus biết component thuộc repository nào, version gì, asset nằm ở đâu, chính sách và trạng thái tham chiếu của nó. Truy vấn và cập nhật metadata có thể tạo nhiều I/O nhỏ hoặc truy vấn database.

Nếu database có độ trễ cao, hàng đợi lớn hoặc thiếu tài nguyên, hiện tượng thường thấy là **nhiều request đều chậm ngay từ bước tìm kiếm/xác định asset**, kể cả khi đọc từng blob lớn vẫn đạt tốc độ tốt trong phép thử độc lập.

Vì vậy, cần tách **độ trễ metadata/database** với **độ trễ blob store** khi chẩn đoán. Hai hệ thống có thể nằm cùng hoặc khác hạ tầng và có chỉ số giám sát riêng.

### 3.2. Vai trò của blob store

**Blob store** là nơi Nexus quản lý nội dung file/package: Maven JAR/POM, npm tarball hoặc các nội dung Docker image. Tùy bản triển khai có thể sử dụng backend lưu file hoặc object storage được hỗ trợ. Các tính năng và tùy chọn cụ thể cần kiểm tra trong tài liệu của phiên bản đang sử dụng.

Đặc tính lưu trữ quan trọng gồm:

- **Độ trễ mỗi thao tác đọc/ghi**, đặc biệt với nhiều object nhỏ.
- **Throughput tuần tự** cho artifact lớn hoặc nhiều luồng song song.
- **IOPS và concurrency** khi nhiều pipeline publish/resolve đồng thời.
- **Giới hạn, throttling hoặc retry** của backend lưu trữ từ xa.
- **Khả năng lưu bền vững** và phương pháp backup/restore nhất quán cùng metadata.

Không nên xem blob store như một thư mục tự do có thể sao chép, đổi tên, dọn dẹp bằng tay. Nội dung blob và metadata do Nexus quản lý phải được giữ nhất quán.

### 3.3. Loại repository có làm thay đổi đường I/O không?

| Repository type | Đường đọc phổ biến | Tác động độ trễ đáng chú ý |
| --- | --- | --- |
| **Hosted** | Tra cứu asset rồi đọc blob nội bộ | Blob store và metadata ở đường đọc; nếu không có cache phù hợp, mỗi tải có thể tác động backend |
| **Proxy: cache hit** | Phục vụ nội dung đã cache | Không cần tải toàn bộ từ upstream ở lượt này; vẫn có thể cần kiểm tra cache/metadata |
| **Proxy: cache miss** | Liên hệ upstream, tải nội dung, cập nhật cache rồi phục vụ client | Có thêm RTT và throughput upstream, xử lý cache và I/O blob |
| **Group** | Chọn repository thành viên phù hợp để đáp ứng request | Có thể phát sinh logic tìm kiếm qua các thành viên; nội dung nằm ở hosted/proxy thành viên |

Nexus không tự biến mọi download qua group thành bản sao của artifact trong group. Với proxy, việc một gói có trên upstream không chứng minh nó đã được cache. Một response chậm lần đầu rồi nhanh hơn ở lần kế tiếp có thể do **cold cache → warm cache**, nhưng cũng có thể do OS page cache, DNS/TLS reuse hoặc tải nền thay đổi; phải kiểm tra thêm.

## 4. Đường upload: độ trễ lưu trữ phát sinh ở những bước nào?

Giả sử pipeline CI phát hành `com.example.platform:billing-client:1.4.0` vào Maven hosted `maven-releases`:

~~~mermaid
sequenceDiagram
  participant CI as CI/Maven
  participant RP as Reverse proxy
  participant NX as Nexus
  participant DB as Metadata
  participant BS as Blob store
  CI->>RP: HTTP request upload
  RP->>NX: Chuyển request và dữ liệu
  NX->>NX: Kiểm tra xác thực, quyền, repository policy
  NX->>BS: Ghi nội dung asset
  BS-->>NX: Kết quả I/O
  NX->>DB: Cập nhật metadata liên quan
  DB-->>NX: Kết quả cập nhật
  NX-->>RP: Response upload
  RP-->>CI: Kết quả publish
~~~

Sơ đồ là **diễn giải logic để phân tích**, không mô tả thứ tự commit, cơ chế buffering hoặc transaction bắt buộc ở mọi bản Nexus. Ở thực tế, một số bước có thể chồng lấp, lặp lại hoặc cần thao tác bổ sung.

### 4.1. Tác động với file nhỏ và file lớn

**Với Maven:** Một phiên bản có thể có POM, JAR, sources, Javadoc, metadata và checksum. Khi quá trình publish thực hiện nhiều request, **độ trễ cố định trên từng request** sẽ tích lũy đáng kể. Nếu mỗi request phải chờ metadata và blob store, số asset nhiều có thể khiến tổng thời gian deploy dài dù kích thước payload nhỏ.

**Với npm:** Một gói npm thường có package metadata và tarball. Thời gian publish chịu ảnh hưởng bởi kích thước package, xác thực, metadata, streaming và trạng thái backend. Không nên giả định số lần thao tác giống Maven.

**Với Docker:** Push image gồm tương tác API Registry V2, manifest và các layer; những layer đã tồn tại có thể không cần upload lại theo hành vi client/registry. Layer lớn làm nổi bật throughput và khả năng xử lý request dài; nhiều layer nhỏ hoặc đồng thời có thể đẩy IOPS, hàng đợi và concurrency lên cao.

### 4.2. Một bảng quan sát upload

| Biểu hiện | Giả thuyết có thể | Bằng chứng cần tìm |
| --- | --- | --- |
| Mỗi file Maven nhỏ upload chậm tương tự nhau | Latency cố định ở metadata/blob hoặc proxy/network RTT | Thời gian từng request, latency database/storage, RTT |
| Upload nhỏ nhanh, upload Docker layer lớn rất chậm | Throughput mạng, blob store hoặc giới hạn proxy | Tốc độ MiB/s, CPU, disk/network throughput, timeout |
| Upload nhanh khi ít job, chậm khi CI chạy đồng loạt | Hàng đợi I/O, giới hạn concurrency/connection pool | p95/p99, queue depth, disk await, throttling |
| CI báo thành công sau thời gian xử lý cuối request kéo dài | Chờ backend hoàn tất công đoạn ghi/xác nhận/metadata | Server-side timing, log, metric blob/DB |
| Upload hay bị HTTP 413 hoặc 504 | Giới hạn request body/timeout hoặc gateway không kết nối được | Reverse proxy error log và cấu hình tải lên |
| Trả 401/403 ngay lập tức | Credential hoặc privilege, không nhất thiết là storage | Auth log và quyền của tài khoản publish |

HTTP `400`, `405` hay `409` cũng có thể xuất phát từ loại repository, deployment policy hoặc version đã tồn tại. Đừng đưa chúng vào nhóm “ổ đĩa chậm” chỉ vì xảy ra trong lúc upload.

### 4.3. Chậm khi commit khác chậm khi truyền

Hãy phân biệt hai kịch bản:

1. **Trong suốt quá trình upload, tốc độ truyền thấp:** cần kiểm tra mạng client-proxy-Nexus, việc backend ghi song song, giới hạn throughput và tác động của backpressure.
2. **Dữ liệu gần như gửi xong nhưng response trả về muộn:** có thể có thao tác xử lý, ghi nhận metadata, xác nhận lưu trữ, checksum hoặc hàng đợi phía server.

Không thể suy ra chắc chắn chỉ từ thanh tiến trình của công cụ CLI. Cần đối chiếu timestamp phía client và server, độ trễ I/O, truy vấn metadata và log reverse proxy để biết lúc nào request bắt đầu, dữ liệu được nhận và lúc nào response kết thúc.

## 5. Đường download: tại sao TTFB và tốc độ truyền cùng quan trọng?

Một consumer Maven yêu cầu file JAR có sẵn trong hosted:

~~~mermaid
sequenceDiagram
  participant C as Consumer
  participant P as Reverse proxy
  participant N as Nexus
  participant M as Metadata
  participant B as Blob store
  C->>P: GET asset
  P->>N: GET asset
  N->>M: Xác định asset / quyền
  M-->>N: Thông tin asset
  N->>B: Đọc blob
  B-->>N: Dữ liệu
  N-->>P: Stream response
  P-->>C: Stream dữ liệu
~~~

Trong trường hợp này có thể phân tích:

- **TTFB cao:** client chờ lâu trước khi nhận byte đầu, có thể do DNS/TLS, xác thực, metadata, chờ mở blob, hàng đợi hoặc upstream.
- **TTFB thấp nhưng tốc độ sau đó thấp:** khả năng đọc tuần tự từ backend, băng thông, backpressure, CPU/TLS hoặc giới hạn client có thể là nguyên nhân.
- **Tốc độ tốt ban đầu rồi giảm:** xem xét cache nóng/lạnh, contention, giới hạn băng thông, throttling hoặc độ trễ theo tải.
- **Có response 404:** cần kiểm tra tọa độ/version, URL repository, group member và proxy cache; không mặc định quy cho I/O chậm.

### 5.1. Download qua proxy: thêm phụ thuộc upstream

Với proxy repository, ví dụ `maven-central`, request có thể đi theo hai đường:

~~~text
Cache hit:
Client → Nexus group/proxy → metadata/cache/blob → Client

Cache miss:
Client → Nexus group/proxy → upstream registry
       → nhận nội dung → ghi/cache theo cơ chế Nexus → Client
~~~

Lần cache miss có thể phải chịu RTT, timeout hoặc throughput của upstream, thêm công việc cache, đồng thời chịu tài nguyên của Nexus. Một cache hit vẫn có thể chậm nếu đọc blob store nội bộ chậm hoặc metadata có vấn đề.

**Không nên** diễn giải “cache hit ratio cao” là bằng chứng download luôn nhanh. Nếu p99 của blob store tăng, ngay cả các request cache hit cũng có thể chậm.

### 5.2. Maven/npm: nhiều asset nhỏ

Một lượt build Maven có thể tải POM, metadata, JAR, plugin và nhiều dependency bắc cầu. npm có thể cần metadata/tarball của nhiều package, đặc biệt với cache client chưa có dữ liệu. Mỗi request có chi phí khởi tạo, tra cứu và nhận byte đầu.

Nếu lưu trữ hoặc metadata mất thêm vài mili giây cho mỗi request, tổng thời gian có thể tăng rất mạnh khi nhiều request **nằm trên đường phụ thuộc tuần tự**. Client có tải song song hay không, dùng keep-alive, connection pooling hay cache cục bộ còn quyết định tác động thực tế.

### 5.3. Docker: layer lớn và độ song song

Image có thể gồm nhiều layer và manifest. Một số layer đã có ở client hoặc registry nên không cần truyền lại. Để phân tích `docker pull`, cần biết:

- Có bao nhiêu layer thực sự phải tải mới?
- Layer nào lớn, layer nào nhỏ?
- Client và Nexus đang truyền bao nhiêu luồng đồng thời?
- Tốc độ đọc blob store có giảm khi các luồng song song không?
- Tốc độ qua reverse proxy/TLS và mạng có tương ứng với throughput backend không?
- Cache/upstream có tham gia vào đường tải không?

Chỉ nhìn **tổng kích thước image** hoặc tổng thời gian `docker pull` là chưa đủ. Một lần pull trên máy đã có hầu hết layer sẽ không so sánh trực tiếp được với lần pull trên runner mới.

## 6. Storage backend và ảnh hưởng tới độ trễ

### 6.1. File blob store trên ổ đĩa

Backend kiểu file chịu tác động của filesystem, tầng block storage và hệ điều hành. Tùy triển khai, có thể thấy khác biệt giữa:

- SSD/NVMe cục bộ có độ trễ thấp;
- network-attached block storage hoặc ổ ảo có giới hạn IOPS/throughput;
- storage dùng chung có nhiều workload cạnh tranh;
- tầng cache RAM/page cache của OS.

Trong hệ thống chịu nhiều request nhỏ, **IOPS và latency đuôi** có thể quan trọng hơn chỉ số đọc tuần tự tối đa từ bảng thông số của ổ đĩa.

Khi đo, phân biệt cổng mạng ra client với kết nối nội bộ tới storage, đồng thời quan sát disk utilization, độ trễ I/O và hàng đợi dưới tải thực tế. Nếu ổ đĩa liên tục chờ lâu, tăng bandwidth WAN cho client có thể không giúp gì.

### 6.2. Object storage hoặc backend từ xa

Khi bản Nexus và kiến trúc hỗ trợ blob store trên object storage, thao tác có thể đi qua mạng tới dịch vụ lưu trữ từ xa. Mỗi request/object operation có **network RTT**, khả năng retry, giới hạn API, throttling và đặc tính throughput riêng. Với rất nhiều asset nhỏ, độ trễ mỗi thao tác có thể ảnh hưởng đáng kể; với blob lớn, throughput hoặc cơ chế stream/transfer mới là yếu tố chính.

Không nên khẳng định mọi object store luôn chậm hơn local SSD hoặc mọi file backend luôn nhanh hơn object storage. Hiệu quả phụ thuộc kích thước, mức song song, khoảng cách mạng, cache, chi phí và backend thực tế. Cũng không nên tự thay đổi số luồng hoặc cấu hình retry mà chưa đo p95/p99 và tỷ lệ lỗi.

### 6.3. Đừng bỏ quên metadata

Có thể gặp tình huống blob store đọc 500 MiB rất nhanh nhưng thao tác tải một asset nhỏ lại chậm bất thường. Khi đó hãy xem metadata/database latency, connection pool, lock/contention và CPU/GC của Nexus.

Ngược lại, metadata tra cứu nhanh nhưng dữ liệu truyền chậm cần chú ý blob throughput, reverse proxy, network và khả năng stream. **Đo tách từng lớp** giúp tránh đầu tư sai thành phần.

| Dấu hiệu | Nghi ngờ ưu tiên | Phép đo hỗ trợ |
| --- | --- | --- |
| Nhiều GET nhỏ có TTFB cao, ổ đọc chưa bận | Metadata, authentication hoặc CPU/GC | Timing phía server, DB latency, CPU/GC |
| TTFB hợp lý, stream file lớn chậm | Blob throughput hoặc mạng | MiB/s backend, NIC, client transfer speed |
| Chỉ cache miss chậm | Upstream hoặc việc ghi cache | Thời gian upstream, cache status, proxy log |
| Chỉ giờ cao điểm chậm | Queue/concurrency/throttling | p95/p99 theo thời gian, active requests, queue depth |
| Mọi endpoint chậm, kể cả giao diện | Nexus/proxy/database/host tổng thể | CPU, memory/GC, connection pool, proxy timing |

## 7. Phân tích latency với công thức và ví dụ

### 7.1. Định lượng phần chi phí trên mỗi asset

Giả sử một build có **800 asset** mà các lượt đọc hữu hiệu lần lượt phải chờ **8 ms** ở một bước I/O không được chồng lấp:

~~~text
Chi phí chờ ở kịch bản tuần tự:
800 × 8 ms = 6,4 giây
~~~

Nếu độ trễ tăng lên **30 ms**:

~~~text
800 × 30 ms = 24 giây

Tăng thêm trong kịch bản tuần tự:
24 - 6,4 = 17,6 giây
~~~

Đây là ước lượng minh họa để thấy **latency tăng nhỏ × số request lớn** có thể làm build chậm rõ rệt. Không được áp dụng trực tiếp phép nhân này cho workload có tải song song, cache hoặc I/O chồng lấp; phải đo thời gian thực và mức concurrency.

### 7.2. Định lượng stream file lớn

Giả sử CI tải một artifact kích thước **1 GiB** (1.024 MiB). Thời gian truyền tối thiểu theo throughput hiệu dụng:

| Throughput hiệu dụng | Thời gian truyền lý thuyết |
| --- | --- |
| 200 MiB/s | Khoảng 5,1 giây |
| 100 MiB/s | Khoảng 10,2 giây |
| 40 MiB/s | Khoảng 25,6 giây |
| 20 MiB/s | Khoảng 51,2 giây |

Các giá trị bỏ qua handshake, kiểm tra, xử lý metadata, congestion, retry và scheduling. Khi đo từ client chỉ đạt 20 MiB/s, cần so với thông số thực ở các chặng Nexus→blob store và Nexus→client trước khi kết luận backend lưu trữ là nguyên nhân.

### 7.3. Độ song song giúp đến đâu?

Nếu một request chờ I/O 20 ms, chạy tuần tự 100 request có thể mất ít nhất khoảng 2 giây ở phần chờ. Một mức concurrency hợp lý có thể chồng lấp nhiều thao tác và giảm thời gian tổng. Nhưng nếu backend chỉ chịu được ít IOPS hoặc có giới hạn connection pool, tăng concurrency quá mức làm hàng đợi dài và p99 xấu hơn.

Nguyên tắc:

~~~text
Concurrency thấp  → Có thể chưa khai thác hết khả năng backend
Concurrency vừa   → Có thể cải thiện throughput
Concurrency quá cao → Hàng đợi, timeout, throttling, tail latency tăng
~~~

Đây không phải quy tắc về một giá trị thread cụ thể. Cần đo throughput và latency theo từng mức tải rồi chọn điểm ổn định, tránh tối ưu bằng cách đặt mọi ngưỡng lên mức tối đa.

## 8. Thiết kế phép đo đáng tin cậy

Chỉ đo “một lần `mvn deploy` mất bao nhiêu phút” không đủ để xác định storage latency. Cần đo **từ client, phía Nexus và từ backend** trong cùng khoảng thời gian.

### 8.1. Xác định câu hỏi và đường đi

Trước khi đo, ghi lại:

- **Repository**: hosted, proxy hay group; format Maven/npm/Docker.
- **Hành động**: upload, download, cache hit hoặc cache miss.
- **Artifact**: tọa độ, version, kích thước, số asset hoặc số layer.
- **Client**: runner CI tại vùng mạng nào, có cache local hay không.
- **Tải hiện tại**: số job build, số kết nối đồng thời, giờ cao điểm/thấp điểm.
- **Thay đổi gần đây**: storage tier, backup task, cleanup, reverse proxy, DB hoặc cấu hình Nexus.

Có thể chọn một phép đo **small asset** và một phép đo **large artifact** để so sánh. Sử dụng asset thật sự tồn tại; không lấy request vào thư mục gốc rồi coi HTTP 404 là benchmark đọc blob.

### 8.2. Đo download bằng curl

Ví dụ một Maven POM đã tồn tại trong group, với URL minh họa:

~~~bash
curl --fail --location --silent --show-error \
  --output /dev/null \
  --write-out 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s size=%{size_download}B speed=%{speed_download}Bps\n' \
  'https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
~~~

**Lưu ý khi đọc các trường curl:** các thời điểm `time_namelookup`, `time_connect`, `time_appconnect` và `time_starttransfer` là mốc thời gian tích lũy tính từ đầu request, không phải các khoảng độc lập để cộng. Khoảng gần đúng từ hoàn tất TLS tới byte đầu có thể ước lượng bằng hiệu của hai mốc khi kết nối thực sự trải qua TLS mới. `time_total - time_starttransfer` gần với thời gian nhận phần còn lại, nhưng còn chịu buffering/client behavior.

Ví dụ không có redirect, kết quả:

~~~text
dns=0.002s connect=0.006s tls=0.018s
ttfb=0.120s total=0.155s size=... speed=...
~~~

Không được kết luận 120 ms đều là storage latency. TTFB đã gồm thời gian kết nối và xử lý các tầng trước khi client nhận byte, cần log/metric phía Nexus để phân rã tiếp.

Với kho yêu cầu xác thực, sử dụng cơ chế credential an toàn của môi trường (ví dụ cấu hình riêng với quyền hạn chế), tránh đưa token thẳng vào command shell history hoặc log. Với Windows PowerShell, dùng `curl.exe` để tránh khác biệt của alias shell; đường dẫn loại bỏ dữ liệu đầu ra sẽ cần chuyển thành `NUL` hoặc cơ chế tương đương thay `/dev/null`.

### 8.3. Đo upload trong môi trường thử nghiệm

Để đo upload chính xác, dùng **client của đúng định dạng** vào một hosted repository thử nghiệm được cấp quyền:

| Format | Kịch bản đo | Quan sát |
| --- | --- | --- |
| Maven | `mvn deploy` của thư viện mẫu với version thử nghiệm mới | Tổng thời gian, số asset, HTTP/CI logs, policy release/snapshot |
| npm | `npm publish` package mẫu vào npm-hosted thử nghiệm | Tarball size, thời gian response, lỗi xác thực hoặc policy |
| Docker | `docker push` image thử nghiệm vào Docker hosted | Layer mới thực sự được upload, thời gian mỗi layer, tốc độ và retry |

Nên tạo **version/tag mới** cho mỗi lượt đo phù hợp policy; không cố ghi đè release bất biến để “đo nhiều lần”. Không đưa dữ liệu thử vào kho production khi chưa có quy trình phù hợp. Sau phép đo, dọn artifact mẫu theo retention/owner được ủy quyền, tránh xóa bằng tay khỏi blob store.

Thực hiện nhiều lần trong cùng điều kiện, ghi **median/p95** và biến động, không báo cáo một con số đơn lẻ như một SLO.

### 8.4. So sánh warm cache và cold cache

Thực hành hữu ích là so sánh:

1. Lần tải **đã có nội dung trong proxy cache Nexus**.
2. Lần tải **chưa có trong proxy cache** qua upstream, nếu có môi trường thử nghiệm phù hợp.
3. Lần tải **client đã có trong cache local** và lần client cần tải thật sự.

Để thử cache miss, dùng một package/version chưa được cache theo kịch bản được kiểm soát. **Không xóa toàn bộ proxy cache của môi trường production** chỉ để tái tạo cold cache. Khi so sánh, ghi rõ trạng thái DNS/TLS reuse, OS page cache và mức tải để tránh đánh đồng mọi phần khác biệt với blob store.

### 8.5. Ma trận phép đo tối thiểu

| Kịch bản | Kích thước | Nguồn | Mục tiêu |
| --- | --- | --- | --- |
| Maven POM/JAR nhỏ | KiB tới vài MiB | Hosted hoặc group | Latency cố định, metadata, nhiều request |
| Maven JAR lớn | Hàng chục/hàng trăm MiB | Hosted | Throughput đọc/ghi blob |
| npm package | Metadata + tarball | Group và hosted | Sự khác nhau giữa resolve và publish |
| Docker image | Nhiều layer, có layer lớn | Hosted/group | Streaming và concurrency |
| Proxy warm | Gói đã cache | Proxy/group | Khả năng phục vụ từ Nexus |
| Proxy cold | Gói chưa cache | Proxy/group | Chi phí upstream + cache write |
| Đồng thời nhiều runner | Cùng loại workload | Cùng Nexus | Queue depth, p95/p99 và giới hạn tải |

Thực hiện phép đo ở ít nhất một khung giờ ít tải và một khung giờ đại diện tải thực tế. Không kiểm tra tải cực lớn trên production nếu chưa có mức tải và cửa sổ vận hành được chấp thuận.

## 9. Quan sát từng lớp: phải thu những metric nào?

### 9.1. Phía client và reverse proxy

Ghi log có timestamp cho từng request hoặc pipeline step, bao gồm URL/repository, method, status, response time và bytes transferred. Kết hợp với:

- DNS/connect/TLS/TTFB/total time từ client.
- Tốc độ MiB/s và số request/layer.
- Thời gian nhận request, upstream response time, status 413/502/504 từ proxy.
- Dấu hiệu retry, timeout, reset connection và số kết nối đồng thời.

Nếu proxy chờ backend lâu nhưng client kết nối/TLS nhanh, tiếp tục kiểm tra Nexus và storage. Nếu backend phản hồi nhanh nhưng client nhận chậm, ưu tiên xem mạng cuối, giới hạn băng thông hoặc buffering proxy.

### 9.2. Phía Nexus

Tùy phiên bản và hệ thống giám sát, thu thập các nhóm chỉ số:

| Nhóm | Điều cần quan sát |
| --- | --- |
| Request | Rate, latency p50/p95/p99, HTTP 4xx/5xx, endpoint/repository chịu tải |
| Runtime | CPU, memory, GC pauses, thread pool, connection pool, queue |
| Metadata/database | Query latency, connections, disk I/O, lock/contention nếu có |
| Blob store | Read/write latency, request count, throughput, lỗi I/O/retry/throttling |
| Repository proxy | Upstream latency/error, cache hit/miss theo khả năng đo |
| Scheduled tasks | Cleanup, compaction, backup, integrity check hoặc job nền liên quan |

Một số metric không được Nexus công bố trực tiếp trên mọi bản cài; khi thiếu, có thể dùng log, exporter phù hợp hoặc số liệu từ hạ tầng/monitoring. Không suy đoán một tên metric cụ thể là có sẵn nếu chưa xác minh cấu hình.

### 9.3. Phía hệ điều hành và storage

Với Linux host có công cụ tương ứng, lệnh đọc quan sát ví dụ:

~~~bash
# Xem mức sử dụng, thời gian chờ và hàng đợi thiết bị theo chu kỳ.
iostat -xz 1 10

# Xem dung lượng filesystem; không phải phép đo latency.
df -h
~~~

`iostat` phụ thuộc gói tiện ích và kiểu backend; các trường như `await`, `aqu-sz`, `%util` cần được diễn giải theo thiết bị, loại lưu trữ và workload. Với object storage, số liệu disk của máy Nexus **không phản ánh trực tiếp** độ trễ dịch vụ lưu trữ từ xa; xem API latency, throughput, request throttling và network telemetry của backend.

Đồng thời theo dõi I/O trên database, không chỉ trên phân vùng blob store. Nếu lưu trữ hoặc metadata nằm trên dịch vụ ngoài, cần có telemetry từ dịch vụ đó.

### 9.4. Ghép dữ liệu theo cùng cửa sổ thời gian

Ví dụ trong lúc p95 download tăng từ 150 ms lên 1,8 giây:

~~~text
09:00 - 09:05  Client p95 GET asset: tăng cao
09:00 - 09:05  Reverse proxy upstream time: tăng tương ứng
09:00 - 09:05  Nexus CPU: bình thường
09:00 - 09:05  Blob read latency p95: tăng mạnh
09:00 - 09:05  Storage queue depth: cao
~~~

Khi các chỉ số biến động đồng thời, giả thuyết blob store contention có căn cứ hơn. Tuy nhiên, **tương quan chưa đủ chứng minh nguyên nhân**: cần tìm workload cạnh tranh, kiểm tra một thay đổi phù hợp, rồi đo lại.

## 10. Các tình huống chẩn đoán thường gặp

### Tình huống A — Maven mất nhiều thời gian với hàng nghìn asset nhỏ

**Hiện tượng:** một runner sạch mất nhiều phút để resolve dependencies, trong khi tổng kích thước tải không quá lớn. TTFB của nhiều asset tăng đồng đều trong giờ cao điểm.

**Giả thuyết:** chi phí metadata/blob per-request, mức song song, thiếu cache local, hàng đợi storage hoặc upstream chậm.

**Thử nghiệm:** so sánh asset đã cache và chưa cache; so sánh p95 TTFB từ cùng client; kiểm tra độ trễ DB và blob read, cùng số request thực tế. Nếu độ trễ blob tăng đồng thời với queue depth, xem xét IOPS và workload cạnh tranh. Nếu chỉ cache miss chậm, phân tích upstream trước khi đổi ổ đĩa.

**Kết luận có điều kiện:** tối ưu loại storage/metadata phù hợp với nhiều I/O nhỏ, giảm thao tác thừa, dùng proxy/cache hợp lý và giữ dependency version ổn định khi có yêu cầu tái lập build.

### Tình huống B — Docker push layer lớn chậm, Maven POM bình thường

**Hiện tượng:** Maven POM/JAR nhỏ upload nhanh, nhưng Docker layer hàng trăm MiB mất lâu; TTFB không cao đáng kể.

**Giả thuyết:** throughput mạng hoặc blob write thấp, proxy buffering, giới hạn request body, backend throttling hoặc các upload đồng thời gây contention.

**Thử nghiệm:** đo tốc độ MiB/s từ runner, reverse proxy và backend; kiểm tra timeout/413/504 và log ghi blob. Thử với một mức concurrency hợp lý trong lab, so tốc độ trên đường đọc và ghi. Không kết luận do metadata nếu thời gian chủ yếu nằm trong streaming layer.

### Tình huống C — Proxy cache miss chậm, lần tải sau nhanh

**Hiện tượng:** `npm install` lần đầu với package chưa tải kéo dài; lần lặp lại nhanh hơn nhiều.

**Giả thuyết:** thời gian đến upstream và tạo cache; hoặc cache của chính npm client/OS.

**Thử nghiệm:** kiểm soát cache local của client, xác nhận package có/không trong Nexus cache theo cách hỗ trợ; đối chiếu upstream latency và request count. Không xóa cache production để tạo tình huống thử nghiệm.

### Tình huống D — Sau khi chuyển blob store sang backend từ xa, p99 tăng

**Hiện tượng:** p50 gần giống trước nhưng p99 download nhiều asset nhỏ tăng; tổng throughput file lớn vẫn tốt.

**Giả thuyết:** tail latency của object operations, network RTT/retry, throttling hoặc mức concurrency chưa phù hợp.

**Thử nghiệm:** đo latency theo kích thước object và percentile; đồng thời kiểm tra API errors, retry và network. Nếu đúng là tail latency backend, đánh giá kiến trúc lưu trữ, vị trí kết nối, cache, giới hạn và khả năng mở rộng. Không vội di chuyển dữ liệu hay tăng concurrency mà thiếu phép thử phục hồi và tính nhất quán.

### Tình huống E — Cả Browse/Search và download đều chậm

**Hiện tượng:** mở giao diện duyệt component và API metadata cũng chậm, trong khi kiểm tra lưu trữ tuần tự vẫn tốt.

**Giả thuyết:** metadata/database, CPU/GC hoặc ứng dụng Nexus bị quá tải hơn là throughput blob.

**Thử nghiệm:** đo query latency, connection pool, CPU/GC, request queue và phản hồi API; so với p95 của chỉ số blob read. Nếu DB chậm, giải quyết nghẽn DB trước khi chi tiền tăng tốc blob storage.

## 11. Quy trình khoanh vùng theo quyết định

~~~mermaid
flowchart TD
  A["Upload/download chậm"] --> B{"Lỗi HTTP rõ ràng?"}
  B -->|"401/403/404/409"| C["Kiểm tra quyền, endpoint, version và policy"]
  B -->|"413/502/504"| D["Kiểm tra proxy, timeout, kích thước và backend"]
  B -->|"Không"| E{"TTFB cao?"}
  E -->|"Có"| F{"Chỉ proxy cache miss chậm?"}
  F -->|"Có"| G["Upstream / DNS / proxy cache"]
  F -->|"Không"| H["Metadata, auth, CPU/GC, blob-open latency"]
  E -->|"Không"| I{"Throughput dữ liệu thấp?"}
  I -->|"Có"| J["Network, blob throughput, throttling, backpressure"]
  I -->|"Không"| K["Xem số request, concurrency, retry và thời gian tổng"]
  H --> L["Đối chiếu metric cùng khoảng thời gian"]
  J --> L
  G --> L
  K --> L
  L --> M["Thay đổi một biến trong lab và đo lại"]
~~~

Lưu ý: HTTP 404 có thể là gói không tồn tại hoặc proxy trả lỗi; trong một số trường hợp backend timeout có thể biểu hiện qua mã lỗi khác. Sơ đồ chỉ là **thứ tự kiểm tra**, không phải phân loại nguyên nhân chắc chắn dựa vào một HTTP status.

Một bản điều tra nên có đủ năm phần:

1. **Triệu chứng:** job, command, artifact, phiên bản và thời điểm.
2. **Phạm vi:** chỉ upload hay download, hosted/proxy/group nào, định dạng nào, một hay nhiều runner.
3. **Bằng chứng:** latency phân vị, throughput, HTTP status, backend metrics.
4. **Giả thuyết và phép thử:** có thể bác bỏ, thay đổi ít biến và đo có đối chứng.
5. **Kết quả:** cải thiện được bao nhiêu, rủi ro còn lại và người phụ trách.

## 12. Giảm tác động độ trễ một cách có kiểm chứng

### 12.1. Ưu tiên tối ưu đúng chỗ

| Phát hiện từ phép đo | Hướng xử lý phù hợp | Cách chứng minh |
| --- | --- | --- |
| Nhiều I/O nhỏ, latency cao trên block storage | Xem xét tier lưu trữ có IOPS/latency phù hợp, giảm contention | p95 asset nhỏ, queue depth, request/s |
| Chậm chủ yếu ở metadata/database | Tối ưu tài nguyên/connection/storage DB theo hỗ trợ phiên bản | DB query latency và TTFB |
| Cache miss proxy chậm | Kiểm tra upstream, route network, cache policy và khả năng truy cập | Cold/warm comparison, upstream timing |
| Blob streaming lớn chậm | Kiểm tra bandwidth, giới hạn backend, proxy/ingress và contention | MiB/s theo client và storage |
| Đồng thời quá nhiều upload | Điều chỉnh concurrency, phân phối lịch CI và năng lực backend | Throughput cao hơn mà p95/p99 và lỗi ổn định |
| Client lặp lại tải dependency không đổi | Dùng cache client/CI hợp lệ và lockfile/version cố định | Network request count, thời gian build sạch/lặp lại |
| Proxy/TLS tạo overhead lớn | Kiểm tra keep-alive, routing, timeout và cấu hình theo khả năng hỗ trợ | Timing ở từng chặng, không chỉ total time |

Không phải mọi hướng tối ưu đều áp dụng được như một checkbox trong UI Nexus. Nhiều việc thuộc storage, database, CI, network và reverse proxy.

### 12.2. Trade-off giữa latency, chi phí, tính an toàn

Một số tối ưu có rủi ro nếu thực hiện thiếu kiểm soát:

- **Tăng cache/giữ artifact lâu hơn** giảm phụ thuộc upstream nhưng tăng dung lượng và chi phí.
- **Tăng concurrency** có thể cải thiện throughput tới một điểm, rồi làm tail latency và timeout tệ đi.
- **Chọn storage nhanh hơn** có thể tốn chi phí, nhưng thường tốt hơn tăng CPU nếu bằng chứng cho thấy I/O là nút thắt.
- **Rút ngắn thời gian commit/đẩy bộ đệm** có thể ảnh hưởng durability nếu thay đổi cơ chế lưu trữ; cần tuân theo cấu hình được Nexus và backend hỗ trợ.
- **Dọn cleanup không đúng** có thể mất release cần rollback và làm tăng cache miss sau đó.
- **Chuyển backend lưu trữ** cần kế hoạch migration, backup/restore và kiểm thử nhất quán metadata với blob store.

Không tối ưu bằng cách sửa trực tiếp file trong blob store hoặc xóa thủ công metadata. Những hành động này có thể làm Nexus không còn ánh xạ đúng asset.

### 12.3. Chọn chỉ tiêu vận hành

Ví dụ đặt mục tiêu nội bộ cho một workload đã định nghĩa:

~~~text
Workload: GET Maven JAR 10 MiB, hosted, cache client trống
Client: CI runner trong cùng vùng mạng
Concurrency: 10 requests
SLO minh họa: p95 total download < 2 s
Điều kiện: HTTP 200, checksum đúng, không có retry
~~~

Con số `2 s` là **ví dụ thiết lập**, không phải khuyến nghị chung hay cam kết của Nexus. Phải đo baseline trước, lựa chọn mục tiêu phù hợp nhu cầu build/phát hành và theo dõi cảnh báo khi lệch đáng kể.

Chỉ tiêu khác có thể là p95 upload Maven release, throughput Docker layer lớn, thời gian `npm install` trên runner sạch, tỷ lệ lỗi 5xx và mức tăng dung lượng blob store. Luôn định nghĩa rõ **định dạng, kích thước, trạng thái cache, concurrency, vị trí client** để các phép đo có thể so sánh.

## 13. Kết nối storage latency với retention, backup và CI/CD

Độ trễ lưu trữ không chỉ là câu chuyện về phần cứng:

**CI/CD:** Những khoảng publish/pull đồng thời lúc bắt đầu ca làm việc hoặc đợt deploy có thể tạo đỉnh I/O. Sắp xếp lịch CI và hiểu mức tải giúp tránh hàng đợi kéo dài mà không cần giảm chất lượng kiểm thử.

**Cleanup và retention:** SNAPSHOT, npm package thử nghiệm và Docker image cũ có thể khiến blob store lớn dần. Cleanup policy cần xét artifact đang dùng và khả năng rollback. Tác vụ dọn dữ liệu/compact hoặc các công việc bảo trì có thể tiêu thụ I/O, nên ghi thời điểm chạy để đối chiếu p95/p99.

**Backup:** Sao lưu dữ liệu lớn có thể cạnh tranh I/O với upload/download trên một số hạ tầng. Backup đúng cần tính nhất quán giữa blob store và metadata/database theo hướng dẫn triển khai; không được bỏ qua backup chỉ để tăng tốc tạm thời.

**Disaster recovery:** Sau khôi phục, phải xác minh metadata và blob store khớp nhau, repository đúng và client Maven/npm/Docker tải được artifact bằng checksum/digest. Một môi trường restore có storage tier, vùng mạng hoặc cache khác có thể có latency khác production; kiểm chứng hiệu năng đại diện sau restore là cần thiết.

**Access control:** 401/403 thường xuất phát từ auth/privilege; không nên xử lý bằng tối ưu I/O. Dùng tài khoản CI có quyền tối thiểu và secret manager. Khi đo một endpoint private, xác nhận credential hợp lệ để tránh ghi nhầm lỗi auth thành latency storage.

## 14. Bài thực hành: tìm nguyên nhân Nexus download chậm

### 14.1. Kịch bản

Một công ty dùng Nexus với:

- Maven hosted `maven-releases`, Maven group `maven-public`.
- npm group `npm-public` kết hợp hosted và proxy.
- Docker hosted `docker-hosted` để publish image từ CI.
- Nexus chạy sau HTTPS reverse proxy, blob store nằm trên storage được cấp cho dịch vụ.

Nhóm Java báo một lượt resolve 600 asset mất lâu; nhóm Docker nói push layer 800 MiB cũng chậm. Bạn được giao xác định hai vấn đề có cùng nguyên nhân không.

### 14.2. Bộ số liệu giả lập

| Chỉ số | Trước giờ cao điểm | Trong giờ cao điểm |
| --- | ---: | ---: |
| Maven asset GET p95 TTFB | 90 ms | 780 ms |
| Maven total download p95, asset nhỏ | 120 ms | 850 ms |
| Docker push throughput hiệu dụng | 80 MiB/s | 25 MiB/s |
| Blob storage read p95 | 18 ms | 260 ms |
| Blob storage write p95 | 25 ms | 310 ms |
| Database query p95 | 20 ms | 24 ms |
| Storage queue depth trung bình | 2 | 48 |
| Nexus CPU | 35% | 39% |
| Reverse proxy 5xx | Gần 0 | Tăng khi tải đồng thời |

Bảng số liệu là **dữ liệu giả lập phục vụ suy luận**, không phải benchmark Nexus.

**Câu hỏi:**

1. Chỉ số nào cho thấy độ trễ **blob storage** có thể là yếu tố chung?
2. Vì sao database query p95 gần như ổn định giúp giảm ưu tiên giả thuyết “DB là nút thắt”, nhưng chưa loại trừ DB hoàn toàn?
3. Tại sao Docker push throughput giảm có thể do blob write hoặc mạng? Cần lấy số liệu nào để phân biệt?
4. Bạn sẽ chọn một phép thử **ít thay đổi nhất** như thế nào để xác nhận contention?
5. Nên báo cáo p95, p99, throughput và lỗi ở khung thời gian nào để thể hiện hiệu quả khắc phục?

### 14.3. Hướng giải và tiêu chí kiểm chứng

Một hướng phân tích hợp lý:

- Độ trễ read/write của blob store tăng mạnh cùng queue depth trong giờ cao điểm, trong khi CPU và database query p95 tương đối ổn định. Điều này **ủng hộ giả thuyết storage contention**.
- Vẫn cần kiểm tra số byte/s thực ở storage, NIC, HTTP proxy timing và p95/p99 theo endpoint để biết Docker đang bị giới hạn đọc/ghi blob hay đường truyền.
- Tìm workload cạnh tranh đúng thời điểm: CI publish đồng loạt, backup, cleanup, object-storage throttling hoặc storage dùng chung với tác vụ khác.
- Chọn một can thiệp có thể đảo ngược trong lab hoặc cửa sổ phù hợp, ví dụ giảm số job publish chạy đồng thời, rồi đo lại p95 GET, upload MiB/s, storage queue depth và HTTP 5xx.
- Chỉ khuyến nghị thay loại storage hoặc đổi kiến trúc sau khi so sánh được baseline và kết quả thử nghiệm, tính cả chi phí, durability, backup/restore và ảnh hưởng người dùng.

### 14.4. Checklist nghiệm thu

| Hạng mục | Bằng chứng phải thu |
| --- | --- |
| Phân biệt latency và throughput | Biết đơn vị ms, IOPS, MiB/s, p95/p99 |
| Có bản đồ upload/download | Xác định client, proxy, Nexus, metadata, blob, upstream |
| Dữ liệu đo rõ điều kiện | Artifact size, concurrency, cache, thời điểm, địa điểm runner |
| TTFB và total time được hiểu đúng | Không cộng chồng các mốc đo tích lũy |
| Thử được hosted, proxy cache hit/miss | Không dùng kết quả cache local làm proxy cache hit giả |
| Tách lỗi auth/policy khỏi hiệu năng | HTTP 401/403/404/409 được điều tra đúng lớp |
| Xác định I/O bottleneck bằng nhiều chỉ số | Client, proxy, Nexus, database, blob và network |
| Có phép thử đối chứng | Một thay đổi rõ ràng, đo lại cùng điều kiện |
| Có phương án vận hành bền vững | Retention, backup, monitoring, ownership và rollback |

### Câu hỏi tự đánh giá

1. Vì sao một hệ thống lưu trữ đọc tuần tự rất nhanh vẫn có thể làm Maven resolve nhiều asset nhỏ chậm?
2. TTFB cao có luôn chứng minh blob store chậm không? Những thành phần nào khác có thể tác động?
3. Sự khác nhau giữa download từ hosted, proxy cache hit và proxy cache miss là gì?
4. Tại sao tăng concurrency có lúc giúp throughput nhưng cũng có thể làm p99 tăng mạnh?
5. Khi Docker layer lớn tải chậm, bạn cần đo thêm gì ngoài thời gian tổng của `docker pull`?
6. Những tín hiệu nào cho phép nghi ngờ database/metadata hơn blob store?
7. Vì sao không nên xóa proxy cache production để “kiểm tra cold cache”?
8. Làm thế nào chứng minh cải thiện storage latency thực sự làm CI nhanh hơn mà không phá tính toàn vẹn artifact?

**Tiêu chí hoàn thành:** người học có thể giải thích bằng số liệu và sơ đồ vì sao storage latency ảnh hưởng upload/download của Nexus; đo được TTFB, total time, throughput và latency backend; phân biệt bottleneck của metadata, blob store, network, upstream; đồng thời đề xuất một thay đổi được kiểm chứng phù hợp với độ an toàn của dịch vụ artifact dùng chung.
