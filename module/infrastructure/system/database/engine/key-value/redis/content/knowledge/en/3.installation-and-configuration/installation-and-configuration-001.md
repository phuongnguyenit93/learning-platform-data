# Lựa chọn phiên bản, bản phân phối và điều kiện sử dụng Redis

## 1. Vì sao phải quyết định trước khi cài đặt?

Trong hệ thống dùng Redis làm cache, nơi lưu session, bộ đếm, hàng đợi, Redis Streams hay kho dữ liệu phục vụ truy vấn thời gian thực, việc chọn đúng phần mềm có ảnh hưởng trực tiếp tới **tập lệnh**, **khả năng nâng cấp**, **vận hành**, **chi phí** và **nghĩa vụ giấy phép**. Cùng được gọi là “Redis”, các gói cài đặt hoặc dịch vụ có thể khác nhau về phiên bản server, tính năng tích hợp, quyền sử dụng và dịch vụ hỗ trợ.

Ví dụ, một ứng dụng Java chỉ dùng `GET`, `SET`, `EXPIRE` và `INCR` có thể chạy trên nhiều thế hệ server tương thích. Nhưng ứng dụng dùng JSON, tìm kiếm toàn văn, vector search hoặc time series phải kiểm tra **các lệnh thực sự có trên bản phân phối**. Một dịch vụ cung cấp Redis cho khách hàng cũng cần đánh giá điều khoản cấp phép kỹ hơn so với một ứng dụng chỉ kết nối tới Redis nội bộ.

Bài học thuộc chương **Cài đặt và cấu hình** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, đặt nền tảng cho những chủ đề tiếp theo: thiết kế key và TTL, persistence, cache, replication, clustering, Java client và chẩn đoán hiệu năng.

Sau bài học, bạn có thể:

1. Phân biệt **phiên bản Redis**, **bản phân phối**, **mô hình triển khai** và **giấy phép sử dụng**.
2. Chọn nhánh phát hành dựa trên vòng đời hỗ trợ, khả năng tương thích và nhu cầu tính năng.
3. Nhận diện sự thay đổi giấy phép giữa Redis 7.2, 7.4 và từ Redis 8 trở đi.
4. Đề xuất kênh cài đặt cho Linux, macOS, Windows, Docker và dịch vụ được quản lý.
5. Lập hồ sơ lựa chọn có thể kiểm tra được trước khi đưa Redis vào hệ thống Java.

## 2. Bốn câu hỏi phải tách riêng

Không nên gộp các quyết định vào câu “dùng Redis phiên bản mấy?”:

| Câu hỏi | Ví dụ câu trả lời | Điều cần kiểm tra |
|---|---|---|
| **Phần mềm/sản phẩm nào?** | Redis Open Source, Redis Cloud, Redis Software, một fork như Valkey | Đơn vị phát hành, phạm vi tính năng, trách nhiệm vận hành |
| **Phiên bản nào?** | Một bản phát hành ổn định thuộc nhánh 8.x, hoặc một nhánh cũ còn hỗ trợ | Phát hành GA, bản vá, EOL, tương thích và thay đổi hành vi |
| **Lấy phần mềm bằng cách nào?** | Docker image, kho APT/RPM, Homebrew, build từ source, dịch vụ cloud | Nguồn tin cậy, CPU/OS, phương án update và cấu hình |
| **Sử dụng theo điều khoản nào?** | BSD-3-Clause, một lựa chọn trong tri-license của Redis 8+, hợp đồng thương mại | Bản license gắn với đúng artifact, cách dùng/phân phối/cung cấp dịch vụ |

Một image Docker **không tự tạo ra một giấy phép khác**. Tương tự, cùng giao thức RESP không có nghĩa hai sản phẩm luôn có cùng tính năng, cam kết hỗ trợ hoặc quyền sử dụng.

## 3. Phân biệt các bản phân phối và sản phẩm

### 3.1. Redis Open Source / Redis Community Edition

Đây là dòng Redis server được Redis Ltd. phát hành để người dùng tự cài đặt và vận hành. Tên gọi và giấy phép đã thay đổi theo lịch sử:

- **Redis 7.2 trở về trước:** các bản Redis tương ứng được phát hành theo giấy phép BSD-3-Clause.
- **Redis Community Edition 7.4 (và các bản thuộc giai đoạn 7.4–7.8):** sử dụng lựa chọn RSALv2 hoặc SSPLv1; đây là các giấy phép *source-available*, không được Open Source Initiative (OSI) công nhận là giấy phép mã nguồn mở.
- **Redis Open Source từ Redis 8:** được phát hành theo lựa chọn một trong **RSALv2, SSPLv1 hoặc AGPLv3**. Trong ba lựa chọn này, AGPLv3 là giấy phép mã nguồn mở được OSI chấp thuận.

Redis 8 tích hợp các khả năng trước đây thường được tiếp cận thông qua Redis Stack, như Redis Search, JSON, time series và cấu trúc dữ liệu xác suất. Dù vậy, **đừng suy ra một lệnh luôn có sẵn chỉ từ nhãn “Redis 8”**: cần kiểm tra đúng artifact, cách đóng gói/khởi chạy, cấu hình nạp tính năng và các giới hạn của môi trường quản lý.

### 3.2. Redis Stack

Redis Stack là tên bản phân phối kết hợp Redis với các thành phần như JSON, Search và một số khả năng xử lý dữ liệu nâng cao. Nó quan trọng khi đọc tài liệu, image hoặc dự án sử dụng Redis Stack thế hệ cũ.

Với **triển khai mới**, hãy so sánh trực tiếp khả năng tích hợp của Redis 8+ với yêu cầu thay vì mặc định phải chọn Redis Stack để dùng JSON hoặc Search. Một Stack image cũ có thể dùng server, module và điều khoản cấp phép khác một Redis Open Source 8 image. Khi duy trì hệ thống cũ, cần kiểm tra phiên bản của **từng thành phần** và hướng dẫn chuyển đổi tương ứng.

### 3.3. Redis Cloud và Redis Software

| Sản phẩm | Đặc điểm | Phù hợp khi |
|---|---|---|
| **Redis Open Source** | Tự cài, tự quản lý patch, backup, HA/Cluster, bảo mật, giám sát | Chủ động hạ tầng; sẵn năng lực vận hành; nhu cầu phù hợp bộ tính năng |
| **Redis Cloud** | Dịch vụ Redis được quản lý; nhà cung cấp quản lý nhiều công việc hạ tầng và vận hành theo gói dịch vụ | Muốn giảm công sức tự vận hành, cần SLA/dịch vụ quản lý theo hợp đồng |
| **Redis Software** | Phần mềm thương mại để tự quản lý trong datacenter hoặc cloud riêng, với khả năng vận hành nâng cao | Cần sản phẩm enterprise tự triển khai, hỗ trợ thương mại và chức năng đi kèm |

Redis Cloud và Redis Software là **sản phẩm thương mại** với điều khoản dịch vụ/hợp đồng riêng. “Có thể dùng Redis Open Source miễn phí” không đồng nghĩa các dịch vụ thương mại có cùng giới hạn, giá, cấu hình hay trách nhiệm hỗ trợ. Dịch vụ Redis được quản lý bởi một nhà cung cấp cloud khác cũng phải được đánh giá **theo tên sản phẩm, phiên bản engine và hợp đồng cụ thể**.

### 3.4. Fork và lựa chọn tương thích Redis

**Valkey** là một dự án riêng, có nguồn gốc từ mã Redis 7.2.4 và sử dụng BSD-3-Clause. Một số lệnh và client có thể tương thích, nhưng Valkey **không phải** một “phiên bản Redis 8” hay một cách chọn giấy phép cho mã Redis 8. Mỗi fork có lịch phát hành, tính năng, điều kiện hỗ trợ và chính sách tương thích riêng.

Nếu yêu cầu tổ chức ưu tiên giấy phép BSD-3-Clause hoặc dịch vụ cung cấp một engine tương thích Redis, hãy so sánh các lựa chọn với test thực tế cho lệnh sử dụng, Lua/Functions, ACL, replication, cluster, module, định dạng dữ liệu và client. Không được suy luận “kết nối được bằng redis-cli” là tương đương đầy đủ.

## 4. Chọn phiên bản Redis như thế nào?

### 4.1. Hiểu số phiên bản và loại phát hành

Redis dùng cấu trúc phiên bản dạng **MAJOR.MINOR.PATCH**:

- **Major** (ví dụ 7 → 8): có thể đưa ra thay đổi lớn về tính năng, cấu hình, cách đóng gói hoặc tương thích.
- **Minor** (ví dụ 8.2 → 8.4): phát hành tính năng/cải tiến trong một dòng major, cần xem release notes.
- **Patch** (ví dụ 8.2.1 → 8.2.2): thường nhằm sửa lỗi và vá bảo mật. Không nên bỏ qua patch mới chỉ vì major/minor không đổi.

Cũng phải phân biệt:

| Loại phát hành | Ý nghĩa | Khuyến nghị |
|---|---|---|
| **GA/stable** | Bản phát hành chính thức cho người dùng | Điểm khởi đầu khi chọn production |
| **RC / beta / preview** | Bản kiểm thử trước phát hành chính thức | Dùng môi trường thử nghiệm để đánh giá tính năng |
| **Unstable / development** | Mã đang phát triển, giao diện hoặc hành vi có thể thay đổi | Không dùng làm mặc định cho hệ thống production |
| **Bản vá bảo trì** | Sửa lỗi/bảo mật cho nhánh được hỗ trợ | Cập nhật theo chính sách kiểm thử và triển khai |

Trang quản lý phiên bản chính thức phân biệt **standard releases** và **extended releases** với thời hạn bảo trì khác nhau; ví dụ Redis 8.2 được liệt kê thuộc loại extended. **Ngày EOL có thể thay đổi và phụ thuộc nhánh**, nên luôn đối chiếu bảng hỗ trợ hiện hành trước khi chốt phiên bản. Một bản cũ có giấy phép thuận tiện chưa chắc đáp ứng yêu cầu bảo mật và vòng đời sử dụng.

> **Nguyên tắc chọn phiên bản:** dùng bản GA còn được bảo trì, ưu tiên patch phù hợp mới nhất của nhánh đã được tổ chức xác nhận; đánh giá thay đổi major/minor qua release notes; lên kế hoạch nâng cấp trước EOL. Không dùng từ khóa `latest` làm “phiên bản đã được phê duyệt” cho production.

### 4.2. Ma trận chọn phiên bản theo nhu cầu

| Yêu cầu | Tiêu chí phiên bản | Ghi chú thực tế |
|---|---|---|
| String, Hash, Set, Sorted Set, TTL, Lists cơ bản | Nhiều nhánh đáp ứng | Chọn nhánh còn bảo trì thay vì chỉ nhìn tập lệnh |
| Streams, consumer groups | Cần các lệnh Streams tương ứng | Kiểm tra các lệnh và thay đổi API theo release |
| ACL theo người dùng | Cần nhánh hỗ trợ ACL và cấu hình phù hợp | Client Java cần hỗ trợ user/password hoặc TLS nếu bật |
| JSON, Search, time series, dữ liệu xác suất | Kiểm tra Redis 8+ hoặc bộ module/phân phối phù hợp | Phải xác nhận lệnh đã khả dụng trên server thực |
| Replication, Sentinel, Cluster | Chọn phiên bản và cấu hình tương thích với kiến trúc | Kiểm tra quy trình failover, backup và rolling upgrade |
| Nhiều dịch vụ Java hiện hữu | Kiểm tra phiên bản Lettuce/Jedis/Spring Data Redis | Driver dùng RESP2/RESP3, TLS, ACL, Cluster tùy cấu hình |
| Triển khai mới lâu dài | Xem support lifecycle, tính năng, giấy phép và đường nâng cấp | Tránh bắt đầu trên nhánh gần EOL nếu không có lý do |

Không thể quyết định theo câu “Redis chạy trong RAM nên phiên bản nào cũng nhanh”. Hiệu năng phụ thuộc dữ liệu, pattern lệnh, I/O, CPU, latency, persistence, eviction, topology và cách client sử dụng.

### 4.3. Quy trình kiểm tra tương thích

1. **Liệt kê lệnh thực sự dùng:** ví dụ `GET`, `SET NX EX`, `XADD`, `XREADGROUP`, `EVAL`, `JSON.SET`; đánh dấu lệnh nâng cao và module cần thiết.
2. **Kiểm tra bản phát hành:** release notes, breaking changes, chính sách hỗ trợ, danh sách phiên bản server được client hỗ trợ.
3. **Chạy thử trên đúng loại server:** Redis tự quản lý, Redis Cloud, một managed service khác hoặc fork; đừng dựa chỉ vào môi trường local.
4. **Kiểm thử hành vi vận hành:** ACL/TLS, kết nối lại, timeout, pooling, backpressure, replication/failover, eviction, RDB/AOF, backup và restore.
5. **Ghi rõ phạm vi hỗ trợ:** phiên bản server, phiên bản Java client, image digest/package revision, kiến trúc CPU, OS, ngày dự kiến nâng cấp.

## 5. Điều kiện sử dụng và giấy phép

Thay đổi giấy phép qua các dòng Redis là yếu tố phải xét ngay từ bước chọn phiên bản. Bảng dưới đây áp dụng cho **dòng Redis do Redis Ltd. phát hành**, không tự động áp dụng cho fork, distro bên thứ ba hay dịch vụ cloud.

| Dòng Redis | Lựa chọn giấy phép tiêu biểu | Điều cần lưu ý |
|---|---|---|
| **Redis 7.2 trở về trước** | BSD-3-Clause | Giấy phép permissive; vẫn phải giữ thông báo bản quyền/điều khoản theo license |
| **Redis Community Edition 7.4–7.8** | RSALv2 **hoặc** SSPLv1 | Source-available, không phải license OSI-approved; có ràng buộc riêng |
| **Redis Open Source 8+** | RSALv2 **hoặc** SSPLv1 **hoặc** AGPLv3 | Có lựa chọn AGPLv3 được OSI-approved; cả ba không có nghĩa có thể bỏ qua nghĩa vụ |
| **Redis Cloud / Redis Software** | Điều khoản dịch vụ hoặc giấy phép thương mại | Kiểm tra quyền sử dụng, giá, hỗ trợ, dữ liệu, SLA và các phụ lục liên quan |
| **Valkey** | BSD-3-Clause theo dự án Valkey | Là sản phẩm khác Redis, phải kiểm tra compatibility và artifact |

Các đặc tính quan trọng của từng giấy phép:

- **BSD-3-Clause:** cho phép nhiều kiểu sử dụng, sửa đổi và phân phối, với các điều kiện liên quan đến thông báo bản quyền/giấy phép và không dùng tên tác giả để quảng bá theo cách bị cấm.
- **RSALv2:** cho phép sử dụng, sửa đổi và phân phối theo điều khoản của nó, nhưng đặt giới hạn đáng chú ý với việc **thương mại hóa phần mềm hoặc cung cấp như một dịch vụ được quản lý** theo mô tả cụ thể của license; yêu cầu giữ thông báo.
- **SSPLv1:** có nghĩa vụ chia sẻ mã nguồn mở rộng khi cung cấp phần mềm như một dịch vụ cho người khác trong những trường hợp mà điều khoản quy định. Cần đọc chính văn bản SSPL khi triển khai mô hình managed database.
- **AGPLv3:** là giấy phép copyleft được công nhận là mã nguồn mở. Có nghĩa vụ liên quan đến phân phối, tác phẩm phái sinh và việc người dùng tương tác qua mạng với **phiên bản đã sửa đổi** trong các điều kiện của AGPL. Không nên diễn giải rằng mọi ứng dụng Java độc lập chỉ kết nối Redis qua giao thức mạng đều đương nhiên phải mở mã nguồn; kết luận phụ thuộc cấu trúc và cách sử dụng cụ thể.

**Phân biệt ba tình huống:**

1. **Ứng dụng nội bộ kết nối một Redis server chưa sửa đổi:** cần ghi nhận artifact, giấy phép đã chọn và cách vận hành; không suy diễn nghĩa vụ như trường hợp tạo một managed Redis service.
2. **Đóng gói, sửa đổi hoặc phân phối Redis cho khách hàng:** phải xét nghĩa vụ theo đúng license lựa chọn, mã nguồn sửa đổi, thông báo, cách cung cấp và thành phần kết hợp.
3. **Bán dịch vụ Redis được quản lý cho bên thứ ba:** cần đánh giá kỹ hạn chế của RSALv2, điều khoản SSPLv1/AGPLv3 hoặc lựa chọn hợp đồng thương mại phù hợp.

Đây là kiến thức kỹ thuật giúp đưa ra quyết định và đặt câu hỏi đúng; việc kết luận nghĩa vụ pháp lý cho một sản phẩm cụ thể phải dựa trên **văn bản giấy phép đi kèm đúng bản phát hành** và bộ phận phụ trách pháp lý của tổ chức.

### 5.1. Checklist rà soát quyền sử dụng

| Câu hỏi cần trả lời | Ví dụ bằng chứng lưu trong hồ sơ lựa chọn |
|---|---|
| Đang dùng sản phẩm và bản phát hành nào? | `redis-server --version`, URL artifact, digest image hoặc package revision |
| Artifact được phân phối theo giấy phép nào? | `LICENSE` đi kèm release, trang giấy phép chính thức theo version |
| Có sửa đổi bản thân Redis hoặc tích hợp source vào sản phẩm khác không? | Danh sách patch, module, build options |
| Chạy nội bộ, phân phối software hay cung cấp dịch vụ Redis cho khách hàng? | Sơ đồ hệ thống, mô tả sản phẩm và hợp đồng |
| Có dùng Redis Stack/module/client/GUI riêng không? | Danh sách thành phần, phiên bản và giấy phép **riêng** |
| Có sử dụng managed service không? | Điều khoản dịch vụ, gói hỗ trợ, SLA, vị trí dữ liệu |
| Ai duyệt trước khi đưa vào production? | Chủ sở hữu sản phẩm, vận hành, bảo mật và pháp lý nếu cần |

Đừng đánh đồng **Redis server**, thư viện **Jedis/Lettuce**, GUI **Redis Insight** và image hoặc module của bên thứ ba: các thành phần này có thể được cấp phép và phát hành độc lập.

## 6. Chọn kênh cài đặt

### 6.1. Docker/OCI image

**Ưu điểm:** dựng môi trường học và test nhanh, nhất quán giữa máy phát triển và CI, dễ đóng gói với các dịch vụ Java. Phù hợp khi doanh nghiệp có pipeline kiểm soát container image.

**Điểm cần kiểm tra:** nguồn image (ví dụ image Redis chính thức), tag, digest, kiến trúc `amd64`/`arm64`, cấu hình Redis, persistent volume, user chạy container, port mapping, chính sách update và vulnerability scanning.

Ví dụ học tập với một nhánh Redis 8.2; trước khi chạy, kiểm tra tag tương ứng còn được cung cấp:

```bash
docker pull redis:8.2
docker run --rm --name redis-lab -p 127.0.0.1:6379:6379 redis:8.2
```

Trong terminal khác:

```bash
docker exec redis-lab redis-cli PING
docker exec redis-lab redis-cli INFO server
docker exec redis-lab redis-server --version
```

Kết quả `PING` mong đợi là `PONG`. Ví dụ giới hạn port vào loopback để thử nghiệm trên máy cá nhân. Container dùng `--rm` **không kèm volume** chỉ phục vụ thực hành; dữ liệu không được bảo đảm tồn tại sau khi container bị xóa. Redis đang mở cổng trên mạng không tin cậy phải được bảo vệ bằng cấu hình mạng, ACL/xác thực và TLS phù hợp; không sao chép nguyên lệnh demo ra production.

**Chiến lược gắn phiên bản:** `redis:8.2` là nhãn theo nhánh và có thể thay đổi khi có bản vá; `redis:<MAJOR.MINOR.PATCH>` giúp nêu rõ patch mong muốn; **digest** là cách nhận diện chính xác artifact bất biến ở thời điểm pull. Đối với production, ghi nhận digest, nguồn image và quy trình kiểm thử trước khi cập nhật; đừng kéo `redis:latest` tự động mà không đánh giá thay đổi.

### 6.2. Kho gói Linux

Trên Ubuntu/Debian hoặc họ RPM, có thể cài từ **kho Redis chính thức** hoặc kho của bản phân phối Linux. Hai nguồn có thể cung cấp **khác phiên bản**, tần suất patch, tên package, unit systemd và layout cấu hình.

| Nguồn | Lợi ích | Điểm phải kiểm tra |
|---|---|---|
| Kho Redis chính thức | Tiếp cận bản phát hành do vendor cung cấp | Khóa GPG, URL chính thức, hệ điều hành được hỗ trợ, quy trình nâng cấp |
| Kho hệ điều hành | Tích hợp với hệ thống quản lý package của distro | Phiên bản có thể cũ; distro có thể backport security patch mà không tăng major |
| Build từ source | Kiểm soát build flags và môi trường | Compiler/dependency, tính tái lập, bảo trì, license, cập nhật lỗ hổng |

Không tự suy đoán tính an toàn chỉ từ `redis-server --version`: bản package từ hệ điều hành có thể chứa các bản vá backport. Kiểm tra cả thông tin bảo mật và revision của package nhà cung cấp.

### 6.3. macOS và Windows

- **macOS:** Homebrew hoặc Docker thích hợp cho học tập; cần xác định phiên bản package và sự tương thích với kiến trúc Apple Silicon/Intel.
- **Windows:** Docker Desktop với Linux containers hoặc WSL2 chạy Redis bản Linux là những cách dùng phổ biến cho phát triển. Memurai là đối tác Redis cung cấp giải pháp chạy Redis trên Windows; phải kiểm tra edition, phiên bản, license và mức tương thích cụ thể.
- **Không lấy các gói Redis Windows đã ngừng phát triển từ các nguồn không rõ xuất xứ** làm chuẩn cho production chỉ vì cài đặt bằng tệp `.exe` thuận tiện.

Môi trường Windows chạy Docker hoặc WSL2 không nhất thiết có cùng cơ chế khởi động dịch vụ, đường dẫn file và giới hạn tài nguyên như một VM Linux production. Hãy kiểm thử trên loại môi trường đích trước khi chuyển cấu hình.

### 6.4. Dịch vụ được quản lý

Với Redis Cloud hoặc dịch vụ cache được quản lý khác, bạn thường **không chọn image và config file Redis trực tiếp**. Thay vào đó cần xác nhận:

- Engine được hỗ trợ, phiên bản khả dụng, lịch bảo trì và chính sách tự nâng cấp.
- Tập lệnh, RESP2/RESP3, Lua/Functions, module, ACL, TLS, endpoint, private networking.
- Topology, failover, backup/restore, retention, replication, vùng dữ liệu và khả năng mở rộng.
- Giới hạn RAM, throughput, kết nối, kích thước key/response; biểu giá, quota và trách nhiệm hỗ trợ.

Một managed service tương thích giao thức Redis **không mặc nhiên** hỗ trợ mọi câu lệnh, `CONFIG`, `MODULE LOAD` hay chế độ Cluster mà bản Redis tự cài hỗ trợ.

## 7. Điều kiện kỹ thuật của môi trường chạy

Chọn đúng version/distribution chỉ là bước đầu. Trước khi chốt, hãy xác nhận các điều kiện có thể làm thay đổi kiến trúc:

| Nhóm điều kiện | Cần trả lời | Hậu quả nếu bỏ qua |
|---|---|---|
| **CPU/OS** | Linux distro và kiến trúc CPU có được hỗ trợ? | Không có binary phù hợp hoặc hiệu năng sai kỳ vọng |
| **RAM** | Working set, độ phình bộ nhớ, client buffers, fork/COW và giới hạn `maxmemory` ra sao? | OOM, eviction, lỗi ghi hoặc gián đoạn |
| **Dữ liệu** | Redis là cache có thể tái tạo hay nguồn dữ liệu cần giữ? | Chọn sai AOF/RDB, backup và RPO/RTO |
| **Topology** | Single instance, primary/replica + Sentinel hay Redis Cluster? | Sai giả định về HA và tính nguyên tử multi-key |
| **Bảo mật** | Network isolation, ACL, TLS, secrets, audit? | Lộ dữ liệu hoặc bị thao tác trái phép |
| **Khả năng tương thích** | Client Java, RESP, lệnh mới, modules và retry behavior? | Lỗi runtime dù kết nối ban đầu thành công |
| **Giám sát** | Latency, CPU, memory, hit ratio, evictions, replication lag, persistence health? | Không phát hiện hiệu năng giảm hoặc mất dữ liệu |
| **Vận hành** | Quy trình patch, rollback, backup, khôi phục, incident response? | Không có cách nâng cấp/khôi phục an toàn |

Đối với Java, đặc biệt chú ý cách client xử lý **timeout, tự kết nối lại, pool, command retries, TLS, authentication và Cluster redirection**. Kết nối thành công bằng `PING` mới là điều kiện tối thiểu, chưa chứng minh ứng dụng hoạt động đúng khi failover hay tải cao.

## 8. Bốn tình huống lựa chọn điển hình

### Tình huống A — Học Redis và làm bài tập Java

**Bối cảnh:** cần String, Hash, Set, Sorted Set, Streams, TTL, transaction, replication và các lệnh quan sát. Có Docker trên laptop, chưa cần lưu dữ liệu lâu dài.

**Lựa chọn hợp lý:** một image Redis Open Source GA thuộc nhánh được hỗ trợ, như nhánh 8.2 để minh họa, chạy giới hạn cổng `127.0.0.1`. Ghi rõ image tag/digest để có môi trường học tái hiện được. Nếu muốn thử tính năng mới, kiểm tra các lệnh đã được đóng gói/khởi tạo đúng trong image.

**Điều kiện:** RAM/CPU laptop, quyền dùng Docker, port trống, source image, không gửi mật khẩu/dữ liệu thật vào môi trường lab. Có thể bỏ volume trong demo ngắn nhưng cần thêm volume và backup ở bài persistence.

### Tình huống B — Spring Boot sử dụng Redis làm cache ở production

**Bối cảnh:** nhiều instance Java, cần `GET`/`SET`/`EXPIRE`, TTL, độ trễ thấp, giám sát, failover và patch bảo mật. Không dùng các module đặc biệt.

**Lựa chọn hợp lý:** nhánh stable được hỗ trợ có đủ các primitive, được kiểm thử với Lettuce/Jedis/Spring Data Redis; chọn **Redis Open Source tự quản lý** nếu có đội vận hành hoặc **dịch vụ quản lý** nếu muốn giao bớt nhiệm vụ hạ tầng. Version cụ thể phải dựa trên lifecycle và kết quả test.

**Điều kiện:** mạng riêng, ACL/TLS phù hợp, giới hạn bộ nhớ/eviction, đo cache hit và latency, failover/retry, chính sách backup tùy vai trò cache, kế hoạch upgrade. Giấy phép cần đối chiếu phiên bản thực chạy.

### Tình huống C — Ứng dụng cần Redis JSON và tìm kiếm

**Bối cảnh:** ứng dụng cần `JSON.SET`, tìm kiếm toàn văn hoặc vector, có yêu cầu index và tài nguyên CPU/RAM lớn hơn cache đơn giản.

**Lựa chọn hợp lý:** đánh giá Redis 8+ với các tính năng tích hợp, hoặc một dịch vụ được quản lý hỗ trợ chính xác tập lệnh cần thiết. Với hệ thống Redis Stack cũ, rà soát đường migration và phiên bản module.

**Điều kiện:** xác nhận `COMMAND INFO JSON.SET` và các lệnh tương ứng trả kết quả hợp lệ trong môi trường thực; kiểm tra compatibility của client, chính sách index, persist/backup, giới hạn bộ nhớ và quyền truy cập module.

### Tình huống D — Công ty cung cấp Redis dưới dạng dịch vụ cho khách hàng

**Bối cảnh:** sản phẩm bán endpoint Redis đa tenant/managed service cho bên thứ ba.

**Lựa chọn hợp lý:** đưa điều khoản license và hợp đồng lên thành tiêu chí kiến trúc ngay từ đầu. Đối chiếu RSALv2, SSPLv1, AGPLv3 hoặc hợp đồng Redis thương mại; cân nhắc sản phẩm/fork khác nếu yêu cầu giấy phép khác.

**Điều kiện:** pháp lý cần xác nhận mô hình cung cấp dịch vụ, phát hành bản sửa đổi, nghĩa vụ công bố mã nguồn và điều khoản đi kèm. Không thể quyết định chỉ bằng benchmark hoặc tính năng Redis.

## 9. Thực hành: xác nhận đúng phiên bản, tính năng và phạm vi triển khai

Sau khi dựng Redis trên môi trường thử nghiệm, chạy các lệnh **đọc thông tin** dưới đây bằng `redis-cli` hoặc trong container:

```bash
redis-cli PING
redis-cli INFO server
redis-cli INFO persistence
redis-cli INFO replication
redis-cli COMMAND INFO XREADGROUP
redis-cli COMMAND INFO JSON.SET
redis-cli MODULE LIST
```

**Cách đọc kết quả:**

- `PING` trả `PONG` chứng minh kết nối hoạt động, **không** chứng minh cấu hình đã an toàn.
- `INFO server` chứa `redis_version` và thông tin môi trường runtime. So sánh với phiên bản đã được phê duyệt.
- `INFO persistence` và `INFO replication` giúp quan sát cơ chế lưu bền và vai trò trong topology.
- `COMMAND INFO <name>` giúp xem một lệnh được server hỗ trợ hay không; `JSON.SET` có thể không khả dụng nếu thành phần JSON chưa được nạp trong cách đóng gói hiện tại.
- `MODULE LIST` cung cấp thông tin module trên các hệ thống cho phép thực hiện lệnh; ở một số managed service quyền truy vấn có thể bị hạn chế, và các tính năng tích hợp có thể không được trình bày giống module độc lập.

Trước lúc phát hành, bổ sung các kiểm thử thực thi lệnh từ **chính ứng dụng Java**, bao gồm kết nối TLS và ACL, thao tác nhiều key, stream consumer, timeout, reconnect và kịch bản lỗi. Không thử các lệnh tạo tải lớn hay thay đổi cấu hình trên hệ thống đang phục vụ khách hàng.

### 9.1. Mẫu hồ sơ ra quyết định

Mỗi dự án nên lưu một bản ghi ngắn, ví dụ:

```yaml
service: java-order-service
use_cases:
  - cache-with-ttl
  - streams-consumer-group
product: Redis Open Source
deployment: self-managed-container
server_version: "<phien-ban-GA-da-chon>"
artifact: "<image-registry>/<image>:<tag>"
image_digest: "<sha256-thuc-te>"
license_option: "<giay-phep-da-chon-cho-phien-ban>"
java_client: "<lettuce-hoac-jedis-va-phien-ban>"
compatibility_test: "<link-ket-qua-test>"
support_eol_checked_on: "<ngay-kiem-tra>"
upgrade_owner: "<nhom-chiu-trach-nhiem>"
rollback_plan: "<link-runbook>"
```

Các chuỗi trong dấu ngoặc góc (`<...>`) là **placeholder**, phải được thay bằng bằng chứng thực tế; đây là mẫu minh họa chứ không phải cấu hình Redis có thể nạp trực tiếp.

## 10. Sai lầm thường gặp

1. **Chọn `latest` và xem như đã cố định phiên bản.** Tag động có thể thay đổi khi CI hoặc máy chủ pull lại image. Khóa phiên bản, lưu digest, kiểm thử bản vá định kỳ.
2. **Tưởng mọi phiên bản Redis đều dùng giấy phép BSD.** Chính sách đã đổi ở Redis 7.4 và 8; xem đúng điều khoản theo nhánh.
3. **Gọi RSALv2 hoặc SSPLv1 là giấy phép open source được OSI duyệt.** Hai giấy phép này thuộc nhóm source-available; Redis 8 bổ sung lựa chọn AGPLv3.
4. **Cho rằng mọi tính năng Redis Stack đều tự xuất hiện trong mọi image và managed service.** Phải kiểm tra phiên bản, thành phần được nạp và tập lệnh khả dụng.
5. **Tin rằng “tương thích Redis” nghĩa là có cùng chế độ Cluster, persistence và module.** Cần test đúng hành vi cần dùng.
6. **Cài bản cũ chỉ vì tài liệu demo chạy được.** Xem patch bảo mật, EOL, OS và client compatibility.
7. **Mở Redis ra Internet sau khi chạy Docker demo.** Giới hạn mạng, bật phương thức xác thực/bảo vệ tương ứng, tách môi trường dev và production.
8. **Nhầm license của Redis server với license của GUI, thư viện Java hoặc dịch vụ cloud.** Kiểm tra từng artifact và hợp đồng riêng.

## 11. Câu hỏi ôn tập và bài tập áp dụng

**Câu hỏi:**

1. “Redis 8.2”, “Docker image Redis” và “Redis Cloud” là ba khái niệm khác nhau như thế nào?
2. Vì sao một image ghi `redis:latest` không đáp ứng yêu cầu tái lập môi trường production?
3. Redis 7.2, Redis 7.4 và Redis 8+ khác nhau về lựa chọn giấy phép gì?
4. Ứng dụng dùng `XREADGROUP` và `JSON.SET` cần kiểm tra điều gì ngoài việc kết nối Redis thành công?
5. Khi so sánh tự quản lý với managed service, trách nhiệm nào cần được ghi rõ cho backup, failover và nâng cấp?
6. Tại sao tương thích RESP không đủ để bảo đảm một ứng dụng Java hoạt động giống nhau trên Redis và một fork?

**Bài tập:** nhóm bạn phát triển ứng dụng Java quản lý giỏ hàng với cache TTL và Streams. Hãy lập **hai phương án**: Redis Open Source trên Docker/Kubernetes và một dịch vụ Redis managed. Mỗi phương án phải có phiên bản stable/patch, nguồn artifact hoặc thông tin engine, tình trạng hỗ trợ, giấy phép/hợp đồng, khả năng đáp ứng lệnh, biện pháp bảo mật, phương án persistence/backup, chi phí vận hành và kế hoạch nâng cấp. Chỉ chọn phương án sau khi cả hai có bằng chứng kiểm tra được.

## 12. Tài liệu chính thức để đối chiếu

Các đường dẫn dưới đây nên được kiểm tra lại tại thời điểm lựa chọn, vì bảng phát hành, mức hỗ trợ và điều khoản dịch vụ có thể được cập nhật:

- [Redis — Licenses](https://redis.io/legal/licenses/): bảng giấy phép theo phiên bản và thành phần.
- [Redis Open Source — Version management](https://redis.io/docs/latest/operate/oss_and_stack/install/version-mgmt/): cách đặt số phiên bản, standard/extended release và EOL.
- [Redis — Install Redis Open Source](https://redis.io/docs/latest/install/): nền tảng và phương thức cài đặt được hỗ trợ.
- [Redis — Downloads](https://redis.io/downloads/): điểm bắt đầu tìm phiên bản và artifact chính thức.
- [Redis — Redis Open Source 8.0 release notes](https://redis.io/docs/latest/operate/oss_and_stack/stack-with-enterprise/release-notes/redisce/redisos-8.0-release-notes/): thay đổi tính năng và license khi lên Redis 8.
- [Redis — Redis products](https://redis.io/docs/latest/operate/): đối chiếu Redis Open Source, Redis Cloud và Redis Software.
- [Valkey project](https://valkey.io/): xem license, vòng đời và tài liệu tương thích của Valkey.

**Nguyên tắc cuối cùng:** chọn phiên bản theo **tính năng + khả năng tương thích + vòng đời hỗ trợ**, chọn bản phân phối theo **môi trường và trách nhiệm vận hành**, và xác nhận điều kiện sử dụng theo **giấy phép của artifact cụ thể**. Lưu lại bằng chứng để việc nâng cấp, kiểm toán và khắc phục sự cố sau này có cơ sở rõ ràng.
