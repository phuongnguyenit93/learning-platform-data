# Chọn dữ liệu cần đệm và xác định mục tiêu độ trễ với Redis

## 1. Bài toán cần giải quyết

Redis là hệ thống dữ liệu khóa–giá trị trong bộ nhớ, hỗ trợ String, Hash, Set, Sorted Set, Streams và TTL. Trong kiến trúc cache, Redis thường lưu **bản sao có thể tạo lại** từ database, API hoặc phép tính tốn kém để giảm thời gian chờ, giảm tải nguồn và ổn định trải nghiệm khi nhiều người dùng truy cập đồng thời.

Nhưng đặt mọi dữ liệu vào Redis không tự động làm hệ thống nhanh hơn. Một tập dữ liệu ít được đọc lại, thay đổi liên tục, chứa thông tin nhạy cảm hoặc rất lớn có thể làm tăng chi phí bộ nhớ, phát sinh lỗi dữ liệu cũ và giảm hiệu quả eviction. Một endpoint nhanh khi cache hit vẫn có thể vượt ngưỡng p99 nếu chỉ vài phần trăm request bị cache miss.

**Đề bài thiết kế:** chọn đúng dữ liệu nên cache, định nghĩa trạng thái nào được phép cũ trong bao lâu, và đo được liệu Redis giúp đáp ứng **mục tiêu độ trễ của người dùng** hay không.

Bài học thuộc chương **Thiết kế bộ nhớ đệm**, nằm trong phạm vi Redis làm cache và các cấu trúc dữ liệu đi kèm. Các ví dụ dùng một hệ thống thương mại điện tử với PostgreSQL làm nguồn dữ liệu chính và Java làm tầng dịch vụ. Nguyên tắc tương tự áp dụng cho backend khác.

Kết quả cần đạt:

1. Lập danh mục ứng viên cache theo endpoint và mẫu truy cập thực.
2. Đánh giá mức tái sử dụng, chi phí lấy từ nguồn, độ mới bắt buộc, kích thước và phạm vi bảo mật.
3. Lựa chọn kiểu biểu diễn Redis và chiến lược sống của bản sao phù hợp.
4. Định nghĩa SLI/SLO độ trễ có percentile, cửa sổ đo và đường kiểm tra cache hit/miss.
5. Ước lượng hit ratio cần thiết, chi phí bộ nhớ và tải còn lại trên nguồn.
6. Tổ chức thí nghiệm đối chứng, xác nhận lợi ích và quyết định GO/NO-GO bằng số liệu.

## 2. Xác định chính xác Redis đang giữ vai trò gì

**Cache** lưu bản sao hoặc kết quả trung gian mà hệ thống có cách tái tạo sau khi key hết TTL, bị eviction hoặc Redis tạm thời không khả dụng. Nguồn dữ liệu chính vẫn có trách nhiệm lưu trạng thái có thẩm quyền và đáp ứng yêu cầu nhất quán của nghiệp vụ.

Không phải mọi dữ liệu trong Redis đều là cache. Ví dụ:

- Session lưu **chỉ trong Redis** có thể là trạng thái vận hành chính nếu không thể tái tạo sau khi mất key.
- Redis Streams có thể giữ công việc/sự kiện cần tiêu thụ có đảm bảo; mất dữ liệu lúc đó là vấn đề durability, không chỉ là cache miss.
- Khóa phân tán hoặc bộ đếm giới hạn tần suất có yêu cầu nguyên tử, TTL và cách xử lý lỗi riêng.
- Sorted Set bảng xếp hạng có thể là read model được tái tạo từ sự kiện bền vững, hoặc là nguồn duy nhất tùy thiết kế.

Vì vậy, trước khi gọi một key là cache, phải trả lời: **Nếu xóa toàn bộ Redis ngay lúc này, dữ liệu có thể tái tạo không? Bao lâu? Có mất nghĩa vụ nghiệp vụ không?**

Đường đọc kiểu cache-aside cơ bản:

```mermaid
flowchart TD
    U["Request từ client"] --> A["Java API"]
    A --> B{"Redis có bản hợp lệ?"}
    B -->|Hit| C["Trả bản cache"]
    B -->|Miss / lỗi có thể fallback| D["Đọc nguồn dữ liệu"]
    D --> E{"Dữ liệu hợp lệ để cache?"}
    E -->|Có| F["Ghi bản sao với TTL"]
    E -->|Không| G["Không cache hoặc dùng chính sách riêng"]
    F --> H["Trả response"]
    G --> H
    C --> H
```

Một cache miss là **đường hoạt động bình thường**, không mặc định là lỗi hệ thống. Phải thiết kế latency, giới hạn tải và hành vi khi Redis gặp sự cố cho cả hit lẫn miss.

## 3. Điều tra workload trước khi chọn dữ liệu

### 3.1. Đo ở tầng ứng dụng và nguồn

Thu thập trong khoảng đại diện đủ gồm giờ cao điểm, giờ thấp điểm và các đợt khuyến mãi hoặc batch nếu có. Với mỗi endpoint hoặc nhóm truy vấn, cần các chỉ số:

| Chỉ số | Ý nghĩa trong quyết định cache |
|---|---|
| Requests/second và phân phối theo thời gian | Độ lớn của lợi ích, đỉnh tải cần chịu |
| Latency p50, p95, p99 của **endpoint** | Người dùng thực tế chờ bao lâu |
| Latency, CPU, I/O và QPS của nguồn | Cache có thực sự giảm điểm nghẽn không |
| Read/write ratio của dữ liệu | Dữ liệu được dùng lại nhiều hơn bị thay đổi hay không |
| Số key phân biệt và mức tập trung truy cập | Có hot set nhỏ hay hầu hết key chỉ xuất hiện một lần |
| Kích thước bản biểu diễn và cardinality | Ước lượng dung lượng Redis phải dành |
| Freshness requirement và tác động nếu stale | Có thể cache an toàn trong bao lâu |
| Quyền truy cập, tenant và mức nhạy cảm | Cache key và cơ chế cô lập phải theo ai |
| Rate của lỗi, timeout, retry, fallback | Cache có giảm lỗi hay chỉ chuyển lỗi qua nguồn |

Đo số lượng truy cập **theo thực thể**, không chỉ đếm tổng endpoint. Endpoint `GET /products/{id}` có 10.000 request/giây nhưng 9.900 request luôn truy cập sản phẩm khác nhau sẽ ít cơ hội reuse hơn endpoint 2.000 request/giây tập trung vào 100 sản phẩm nổi bật.

Ví dụ dữ liệu quan sát trong 24 giờ (minh họa):

| Nhóm | Read/s | Write/s | Key phân biệt/ngày | Độ trễ nguồn p95 | Tính chất |
|---|---:|---:|---:|---:|---|
| Danh mục sản phẩm công khai | 2.500 | 8 | 30.000 | 90 ms | Nhiều người cùng xem sản phẩm hot |
| Tồn kho theo SKU | 4.000 | 1.800 | 80.000 | 45 ms | Thay đổi rất nhanh, cần độ chính xác cao |
| Trang đề xuất cá nhân | 900 | 60 | 700.000 | 150 ms | Mỗi người ít lặp lại, kết quả tương đối lớn |
| Tỷ giá hiển thị tham khảo | 1.200 | 1 | 20 | 75 ms | Tái sử dụng mạnh, chấp nhận độ trễ cập nhật được quy định |
| Số dư tài khoản để quyết định thanh toán | 3.000 | 1.000 | 200.000 | 30 ms | Không được dùng bản cũ để quyết định giao dịch |

Các con số không tự quyết định lựa chọn. Dù tồn kho có read/s cao, việc phục vụ một số lượng cũ ở bước chốt đơn có thể gây bán vượt hàng. Có thể cache **dữ liệu hiển thị tham khảo**, nhưng trước khi đặt hàng vẫn phải kiểm tra/giữ tồn kho trên nguồn có thẩm quyền.

### 3.2. Tìm tập khóa nóng (hot set)

Trong nhiều hệ thống, một phần nhỏ key nhận phần lớn request. Hãy tính:

- Tỷ lệ request do top 100, top 1.000 hoặc top 1% key tạo ra.
- Độ lặp của cùng key trong khoảng 1 phút, 5 phút, 1 giờ.
- Tần suất đổi giá trị của những key đang hot.
- Sự thay đổi của hot set theo ngày, tenant, phân khúc và chiến dịch.

Ưu tiên dùng telemetry của ứng dụng hoặc truy vết đã **ẩn danh hóa** để tổng hợp tần suất. Không chạy `KEYS *` hay ghi log toàn bộ tên key nhạy cảm trên production. Khi quan sát Redis, `SCAN` giúp duyệt dần keyspace nhưng không thay thế thống kê tần suất truy cập tại ứng dụng.

Ví dụ: 40.000 key sản phẩm nhưng 500 key hot chiếm 70% lượt xem. Một cache ưu tiên nhóm hot, kích thước vừa phải và TTL hợp lý thường có hiệu quả cao hơn nạp đều cả danh mục.

### 3.3. Xác định nguyên nhân chậm

Thời gian endpoint có thể đến từ SQL, network, giải mã JSON, kết nối HTTP bên ngoài, tính toán, GC hoặc tranh chấp connection pool. Nếu database trả 5 ms nhưng serialization tốn 80 ms, cache riêng dòng SQL có thể không giải quyết nguyên nhân chính; cache **bản DTO đã tính toán và mã hóa hợp lý** có thể mang lại kết quả khác.

Cần có trace hoặc đo từng chặng:

```text
Request → auth → business logic → SQL / external API
        → transformation → serialize → network response
```

Đặt Redis tại chỗ loại bỏ được chi phí đáng kể trên đường nóng mà vẫn giữ được dữ liệu đúng.

## 4. Tiêu chí để chọn ứng viên cache

Có thể sử dụng sáu tiêu chí sau như một khung sàng lọc. Không cần mọi mục đều điểm cao, nhưng **yêu cầu về tính đúng đắn và bảo mật là cổng bắt buộc**.

| Tiêu chí | Tín hiệu phù hợp | Tín hiệu cần thận trọng |
|---|---|---|
| Mức tái sử dụng | Nhiều request hỏi cùng key trong thời gian ngắn | Mỗi key chỉ được đọc một lần |
| Chi phí nguồn | Truy vấn/join đắt, gọi API chậm, phép tính nặng | Nguồn đã rất nhanh và ít tải |
| Độ ổn định | Ít thay đổi, có thể chấp nhận TTL | Giá trị thay đổi liên tục, cần đúng tại thời điểm giao dịch |
| Kích thước | Bản biểu diễn nhỏ/gọn, lượng key có giới hạn | Payload lớn, cardinality tăng không kiểm soát |
| Cập nhật/invalidation | Biết ai ghi và có đường làm mới rõ ràng | Nhiều nguồn thay đổi không thể theo dõi |
| Bảo mật/phạm vi | Dữ liệu công khai hoặc phân vùng quyền rõ ràng | Dữ liệu tenant, quyền truy cập thay đổi, secret/token nhạy cảm |

**Cổng quyết định:** nếu một bản stale hoặc rò rỉ giữa người dùng/tenant dẫn đến hậu quả không chấp nhận được, không đặt dữ liệu ấy vào cache phục vụ quyết định quan trọng cho đến khi đã có cơ chế đảm bảo phù hợp. Không dùng một điểm số hiệu năng cao để bù rủi ro này.

### 4.1. Phân loại ứng viên điển hình

| Dữ liệu | Hướng xử lý | Lý do |
|---|---|---|
| Thông tin sản phẩm công khai, mô tả, thuộc tính | **Ứng viên tốt** | Truy cập lặp, tương đối ổn định, nguồn có thể tái tạo |
| Danh mục ít đổi, cấu hình công khai, dữ liệu tham chiếu | **Ứng viên tốt** | Reuse cao, số key ít, cho phép làm mới khi đổi phiên bản |
| Kết quả tổng hợp/bảng xếp hạng đọc nhiều | **Ứng viên có điều kiện** | Tính toán đắt; phải xác định độ mới và cách làm mới |
| Hồ sơ/cài đặt người dùng | **Ứng viên có điều kiện** | Phải gắn tenant/user/phiên bản quyền vào key và kiểm soát dữ liệu nhạy cảm |
| Giá khuyến mãi, số lượng tồn hiển thị | **Ứng viên có điều kiện** | Có thể hiển thị tạm, nhưng bước giao dịch phải xác nhận nguồn |
| Search result có hàng triệu bộ lọc khác nhau | **Cần đo lại** | Cardinality lớn, hit ratio có thể thấp |
| Kết quả API ngoại vi chậm | **Ứng viên tốt nếu điều khoản cho phép** | Giảm network và giới hạn rate; freshness phụ thuộc hợp đồng |
| Số dư để quyết định chuyển tiền, hạn mức bắt buộc đúng | **Không dùng bản cache stale để quyết định** | Sai lệch có thể gây lỗi nghiệp vụ nghiêm trọng |
| Mật khẩu, secret, dữ liệu không có đường cô lập hợp lệ | **Không cache theo cách thông thường** | Nguy cơ truy cập trái phép và khó thu hồi |

Đây là phân loại theo **use case**, không phải lệnh cấm hoặc khuyến nghị tuyệt đối theo tên bảng. Ví dụ số dư có thể có bản hiển thị để tham khảo nếu người dùng được báo thời điểm cập nhật, nhưng quyết định ghi nhận giao dịch vẫn phải lấy dữ liệu đã được đồng bộ đúng.

### 4.2. Chọn đơn vị và biểu diễn cache

Phải xác định điều gì được cache: một cột, một bản ghi, một danh sách kết quả, một DTO đã tổng hợp hay toàn bộ response?

- **String:** phù hợp JSON/MessagePack đã serialize, blob nhỏ hoặc kết quả truy vấn đơn giản; đọc theo một key với `GET`.
- **Hash:** phù hợp nhóm field của một thực thể khi thực sự cần đọc/cập nhật từng field; cần cân nhắc độ mới và số thao tác.
- **Set:** phù hợp tập ID không trùng, như nhóm quyền/các tag, với điều kiện phân quyền và invalidation rõ.
- **Sorted Set:** phù hợp bảng xếp hạng hoặc top-N với điểm số và chu kỳ cập nhật.
- **Streams:** dùng khi muốn lưu luồng sự kiện/công việc; đây thường là cơ chế messaging hoặc event log, không tự động là cache đọc có thể loại bỏ.

Tránh tạo một key chứa danh sách vô hạn hoặc JSON cực lớn chỉ để giảm số lượt đọc. Key quá lớn có thể tăng độ trễ serialization, truyền mạng, quản lý bộ nhớ và thao tác cập nhật. Đặt giới hạn kích thước mỗi entry và cân nhắc chia nhỏ theo phân trang hoặc thực thể.

Ví dụ tên key có namespace, phiên bản schema và tenant:

```text
cache:product:v3:public:12345
cache:recommendations:v2:tenant-42:user-98:page-1
cache:ranking:v1:region-south:2026-W48
```

Các key ví dụ chỉ dùng ID đã được xác nhận và chuẩn hóa; không đặt email, token hay dữ liệu nhạy cảm vào tên key. **Không bao giờ dùng cùng một key cho hai response có quyền xem khác nhau.** Nếu kết quả phụ thuộc user, tenant, role, locale, currency hoặc feature flag, các yếu tố liên quan phải tham gia cache key hoặc việc kiểm tra quyền phải diễn ra độc lập trước khi trả dữ liệu.

## 5. Xác định "độ mới" trước khi chọn TTL

Hãy mô tả **freshness contract** bằng ngôn ngữ nghiệp vụ: người dùng chấp nhận dữ liệu cũ tối đa bao lâu, thay đổi nào buộc phải thấy ngay và điều gì xảy ra nếu cache miss?

Ba trường hợp thường gặp:

1. **Cho phép dữ liệu cũ ngắn hạn:** ví dụ thông tin mô tả sản phẩm có thể chậm cập nhật một vài phút. Có thể dùng TTL và invalidation khi cập nhật quan trọng.
2. **Cho phép dữ liệu cũ với dấu thời điểm:** ví dụ tỷ giá tham khảo chỉ dùng để hiển thị, kèm "cập nhật lúc ...". Phải tách khỏi tỷ giá dùng để tính số tiền thanh toán.
3. **Không cho phép stale trong quyết định:** ví dụ xác nhận giá cuối cùng hoặc duyệt giao dịch. Cache có thể phục vụ preview, nhưng bước commit phải xác minh dữ liệu có thẩm quyền.

TTL là **cận thời gian sống của một bản lưu kể từ lúc ghi/cache refresh**, không phải sự đảm bảo tuyệt đối rằng giá trị luôn mới theo nghiệp vụ. Nếu dữ liệu nguồn đổi ngay sau khi cache set, bản cache có thể stale gần hết TTL. Khi Redis chịu áp lực bộ nhớ, key còn TTL cũng có thể bị eviction; ứng dụng phải chấp nhận miss.

Ví dụ chính sách ứng viên (giá trị để thực hành, cần đo và kiểm chứng):

| Dữ liệu | Freshness mục tiêu | Phương án ban đầu |
|---|---|---|
| Mô tả sản phẩm | Chậm vài phút được phép | TTL 5 phút + xóa key khi cập nhật |
| Danh mục quốc gia/tỉnh/thành | Hiếm đổi | TTL dài hoặc versioned key |
| Gợi ý cá nhân | Thay đổi trong vài chục giây được phép | TTL 30–60 giây, key theo user/tenant |
| Bảng top sản phẩm theo giờ | Chậm khoảng 1 phút được phép | Làm mới theo lịch, gắn mốc "as-of" |
| Giá cuối cùng trước thanh toán | Phải đúng theo quy tắc giao dịch | Kiểm tra nguồn chính trong bước commit |

Nếu có sự kiện cập nhật tin cậy, có thể làm mất hiệu lực key khi nguồn đổi và dùng TTL làm lớp bảo vệ. Nếu cập nhật theo lô, có thể dùng key gắn **version** hoặc mốc phát hành để chuyển dữ liệu đồng bộ. Một TTL duy nhất cho toàn bộ bảng thường không tối ưu vì tốc độ thay đổi khác nhau giữa các thực thể.

Tránh để mọi key hot hết hạn cùng một thời điểm. Có thể thêm **TTL jitter** (ví dụ dao động nhỏ xung quanh TTL chuẩn) hoặc chủ động làm mới. Với đám đông cùng miss một key, cân nhắc **single-flight/request coalescing** để chỉ một tác vụ tải nguồn rồi các tác vụ khác dùng lại, kèm giới hạn chờ và cơ chế fallback. Những biện pháp này bảo vệ đường miss, đặc biệt khi cơ sở dữ liệu đang tải cao.

## 6. Định nghĩa mục tiêu độ trễ có thể kiểm chứng

### 6.1. Phân biệt SLI, SLO và SLA

- **SLI (Service Level Indicator):** phép đo, ví dụ latency của `GET /products/{id}` được ghi tại API gateway hoặc backend, gồm cả cache hit và cache miss.
- **SLO (Service Level Objective):** mục tiêu nội bộ áp vào SLI, ví dụ "trong 7 ngày gần nhất, ít nhất 99% request hợp lệ hoàn thành dưới 120 ms".
- **SLA (Service Level Agreement):** cam kết với bên sử dụng, có thể gắn trách nhiệm thương mại hoặc chính sách xử lý vi phạm.

Ví dụ "Redis `GET` trung bình 1 ms" là phép đo của một thao tác nội bộ. Nó **không chứng minh** endpoint đáp ứng SLO 120 ms vì còn có auth, serialize, network, business logic, miss và request timeout.

Một mục tiêu rõ phải trả lời: đo từ đâu đến đâu, nhóm request nào được tính, percentile hoặc tỷ lệ nào, cửa sổ thời gian bao lâu, môi trường nào, cách xử lý lỗi/timeout ra sao và có tách cold start không.

Ví dụ ba SLO theo nhu cầu khác nhau:

| Luồng | SLI | SLO minh họa |
|---|---|---|
| Đọc chi tiết sản phẩm | Thời gian response ở API cho request hợp lệ | p95 ≤ 80 ms, p99 ≤ 150 ms trong 7 ngày |
| Tải trang danh mục | Thời gian backend phục vụ danh sách sản phẩm | Ít nhất 99% request ≤ 200 ms trong 7 ngày |
| Đọc bảng xếp hạng | Thời gian trả top-N khi cache khỏe | p95 ≤ 50 ms và tỉ lệ lỗi ≤ 0,1% trong 24 giờ |

Các số liệu là **mục tiêu giả định để minh họa**, không phải khả năng Redis bảo đảm. Cần đặt dựa trên nhu cầu trải nghiệm, baseline hệ thống và tài nguyên thực tế. Percentile tính trên phân phối request thuộc đúng phạm vi đo; phải xác định các lỗi và timeout có được tính là thất bại SLO riêng hay không để tránh che vấn đề bằng cách loại request chậm.

### 6.2. Vì sao chỉ tối ưu latency trung bình là sai

Giả sử endpoint chi tiết sản phẩm có:

- 10.000 requests/giây.
- Khi **hit**, thời gian hoàn thành endpoint khoảng **25 ms**.
- Khi **miss**, thời gian hoàn thành khoảng **220 ms**.
- Hit ratio thực tế **97%**.

Theo mô hình đơn giản chỉ có hai mức thời gian:

```text
Latency trung bình ≈ hit_ratio × latency_hit
                  + (1 - hit_ratio) × latency_miss

                  = 0,97 × 25 ms + 0,03 × 220 ms
                  = 30,85 ms
```

Trung bình 30,85 ms có vẻ tốt, nhưng có **3% request bị 220 ms**. Nếu SLO yêu cầu **p99 ≤ 120 ms**, dịch vụ **không đạt** vì ở phần đuôi của phân phối vẫn có nhiều request vượt 120 ms. Để đạt mục tiêu này trong mô hình lý tưởng, tỷ lệ request quá ngưỡng phải nhỏ hơn hoặc bằng mức được SLO cho phép; thực tế ngay cả hit cũng có tail latency nên phải đo bằng histogram/traces, không suy ra p99 chỉ từ công thức trung bình.

Tải còn lại trên nguồn, chưa tính refresh, retry và tác vụ khác:

```text
source_reads_per_second ≈ total_reads_per_second × (1 - hit_ratio)

                           = 10.000 × (1 - 0,97)
                           = 300 reads/giây
```

Nếu hit ratio giảm còn 80% do TTL quá ngắn, evictions hoặc lưu dữ liệu ít được truy cập lại, tải nguồn có thể tăng đến 2.000 reads/giây; đó là biến động phải được chuẩn bị capacity, không chỉ nhìn số liệu bình quân của Redis.

**Giới hạn của công thức:** giả định request đọc độc lập, phân bố hit/miss đơn giản và mỗi miss chỉ tạo một lần đọc nguồn. Cache stampede, retry, negative caching, request coalescing, các thao tác cập nhật hoặc nhiều lớp cache sẽ làm quan hệ thực tế khác đi.

### 6.3. Đặt ngân sách độ trễ theo đường hit/miss

Một endpoint có nhiều thành phần thời gian:

```text
L_end_to_end = L_network_in + L_auth + L_business
             + L_cache_lookup + L_source_if_miss
             + L_serialization + L_network_out
             + L_queueing / contention
```

Ví dụ ngân sách thô của **đường hit** cho endpoint mục tiêu 120 ms:

| Chặng | Ngân sách thiết kế minh họa |
|---|---:|
| Gateway/network và auth | 20 ms |
| Business logic và xử lý key | 10 ms |
| Redis round trip | 5 ms |
| Deserialize, response serialization | 15 ms |
| Đệm cho contention/biến động | 30 ms |
| **Tổng budget tham chiếu** | **80 ms** |

Các budget theo chặng là công cụ thiết kế, **không được cộng p99 riêng từng chặng rồi gọi tổng đó là p99 endpoint**. Percentile không cộng tuyến tính theo cách ấy. Phải đo phân phối end-to-end bằng tracing hoặc histogram thật, tách request hit/miss/cold và đối chiếu lại với mục tiêu tổng thể.

Đường miss có thêm database/API, ghi cache và khả năng khóa đồng bộ. Nếu vượt budget, có thể giảm chi phí nguồn, tối ưu query, cải thiện vị trí đặt Redis, chủ động làm nóng key hoặc điều chỉnh mục tiêu đã được thống nhất. Không sửa mục tiêu SLO sau khi đo chỉ để tuyên bố thành công.

## 7. Ước lượng mức tái sử dụng và hit ratio

**Cache hit ratio** theo tầng cache thường được tính:

```text
hit_ratio = cache_hit / (cache_hit + cache_miss)
```

Cần định nghĩa nhất quán một **lookup** là gì. Một request có thể đọc ba key, trong đó hai hit và một miss. Hit ratio theo lookup (2/3) không đồng nghĩa 2/3 request đạt đường hit hoàn toàn. Vì vậy nên đo thêm **request-level full-hit ratio** và **endpoint latency theo kết quả hit/miss**.

Một cách ước lượng cơ hội tái sử dụng với giả định lượt truy cập mỗi key tuân theo quá trình Poisson có tốc độ `λ` (request/giây):

```text
P(có ít nhất một lượt đọc key trong khoảng T)
  = 1 - exp(-λ × T)
```

Ví dụ một key có trung bình 1 lượt đọc/phút, với `T = 5 phút`, xác suất có ít nhất một lượt đọc trong 5 phút khoảng `1 - e^-5 ≈ 99,3%`. Đây chỉ cho thấy **khả năng có truy cập lại**, chưa phải hit ratio vì còn lần fill đầu tiên, chu kỳ expiry, thay đổi key, eviction, tải không đều và phụ thuộc giữa request. Dữ liệu production thường có burst, seasonality và phân phối lệch nên cần xác nhận bằng replay hoặc thử nghiệm.

Một key có `λ` thấp nhưng `cost_miss` cao vẫn có thể đáng cache nếu nó tái sử dụng đúng trong khoảng chi phí lớn. Ngược lại, key được đọc thường xuyên nhưng nguồn trả quá nhanh và payload quá lớn có thể không có lợi.

### 7.1. Các phép đo phân biệt nguyên nhân miss

Không nên gom tất cả miss thành một loại:

| Loại miss | Ý nghĩa | Hướng điều tra |
|---|---|---|
| Cold miss | Key chưa từng được cache | Xem cần warm-up key hot không |
| TTL miss | Bản lưu đã hết hạn | Đối chiếu TTL với freshness và lượt truy cập |
| Eviction miss | Key bị đẩy khỏi Redis vì áp lực bộ nhớ | Kiểm tra `evicted_keys`, memory và policy |
| Invalidation miss | Key bị xóa khi dữ liệu đổi | Xem churn và độ chính xác của sự kiện update |
| Key mismatch | Key có dimension sai, version thay đổi hoặc cache key phân mảnh | Rà soát thiết kế key và cardinality |
| Redis error/timeout | Không thể sử dụng cache | Quan sát retry, circuit breaker và nguồn fallback |

Redis `INFO stats` có `keyspace_hits` và `keyspace_misses` (số đếm cộng dồn ở cấp server), nhưng không cho biết trực tiếp hit ratio của **một endpoint**; số liệu này cũng có thể chịu tác động của các workload khác. Đo ở Java service theo route/feature, tránh label chứa raw key hoặc user ID gây cardinality nổ.

## 8. Bài toán dung lượng và ngân sách chi phí

Redis giữ dữ liệu trong RAM; chi phí thực tế gồm payload, tên key, metadata expiration, cấu trúc dữ liệu, allocator fragmentation, connection/client buffers và khoảng dự phòng cho cao điểm. Sao chép dữ liệu sang replica, persistence và triển khai đa vùng tạo thêm chi phí hạ tầng.

Công thức ước lượng sơ bộ:

```text
M_payload ≈ Σ (số entry loại i × bytes/key và value loại i)

M_instance_required ≈ M_payload
                    + chi phí cấu trúc/metadata
                    + phân mảnh và bộ đệm
                    + dung lượng dự phòng

M_fleet ≈ tổng RAM của primary + replicas + các shard
```

Ví dụ có 500.000 bản cache với **giá trị trung bình 2 KiB**: chỉ riêng value đã gần 1 GiB, chưa kể key, overhead và dự phòng. Không thiết kế Redis với `maxmemory = số bytes JSON dự tính` rồi coi là đủ. Đo mẫu bằng `MEMORY USAGE <key>` trên dataset đại diện, `INFO memory` và tải ở mức cần chịu.

`maxmemory` và `maxmemory-policy` ảnh hưởng hiệu quả cache. Các policy thông dụng gồm:

- `allkeys-lru`: chọn key để đẩy ra theo ước lượng least-recently-used; phù hợp nhiều cache có local reuse.
- `allkeys-lfu`: chọn dựa trên ước lượng tần suất truy cập; có thể giúp khi hot set ổn định.
- `volatile-ttl` hoặc họ `volatile-*`: chỉ xét key có expiration; cần hiểu hệ quả nếu nhiều key không đặt TTL.
- `noeviction`: khi hết giới hạn, thao tác thêm dữ liệu có thể trả lỗi; thường không thích hợp cho cache có thể loại bỏ tự do.

LRU/LFU của Redis là **thuật toán xấp xỉ**; không suy diễn rằng nó giữ chính xác N key được truy cập gần nhất hoặc nhiều nhất. Chọn eviction policy qua số liệu hit ratio, miss cost và mức biến động traffic, đồng thời tách dữ liệu cache có thể mất khỏi trạng thái Redis quan trọng không được phép eviction.

Tải chèn cache khi cold start có thể tạo pressure lên nguồn, mạng và Redis. Đặt giới hạn số lượng entry, payload, TTL, tốc độ warm-up và timeout fallback. Nếu cache bị lấp bởi những key ít giá trị, việc bổ sung key mới có thể làm mất key hot và phá hỏng hiệu quả ban đầu.

## 9. Thiết kế đo lường ở Java và Redis

### 9.1. Gắn chỉ số với luồng nghiệp vụ

Tối thiểu cần:

- Latency histogram **end-to-end** cho route, status, cache outcome (`HIT`/`MISS`/`BYPASS`/`ERROR`); báo cáo p50/p95/p99 theo cửa sổ SLO.
- Cache lookup count, hit/miss ratio theo key family và theo request.
- Cache access duration, serialization/deserialization duration, DB/source duration.
- Tải nguồn: queries/sec, connection pool saturation, CPU, IO, error/timeout.
- Redis: `used_memory`, `maxmemory`, `evicted_keys`, `expired_keys`, `keyspace_hits`, `keyspace_misses`, ops/sec, latency của client và số lỗi kết nối.
- Freshness violations, số lần invalidation, tỷ lệ dữ liệu stale được phục vụ (nếu có cơ chế stale) và số request fail-closed.

**Tránh nhãn metric theo key thô, user ID hay product ID**, vì số chuỗi thời gian có thể tăng không giới hạn và vô tình làm lộ thông tin. Dùng route đã chuẩn hóa và key family như `product_detail`, `category_list`, `ranking_hourly`.

### 9.2. Phác thảo cache-aside bằng Java

Đoạn dưới đây minh họa vị trí đặt cache và tín hiệu cần đo trong một ứng dụng dùng Spring Data Redis. `repository`, `serialize`, `deserialize` và `metrics` là các thành phần thuộc ứng dụng; đây là **phác thảo**, cần triển khai error handling, serialization, permission và tests theo dự án thực tế.

```java
public ProductView getPublicProduct(String productId) {
    // Chỉ cache bản công khai đã được xác minh, tránh lẫn dữ liệu theo user.
    String cacheKey = "cache:product:v3:public:" + productId;
    long startedAt = System.nanoTime();

    try {
        String cachedJson = redisTemplate.opsForValue().get(cacheKey);
        if (cachedJson != null) {
            metrics.cacheLookup("product_detail", "HIT");
            return deserialize(cachedJson);
        }
        metrics.cacheLookup("product_detail", "MISS");
    } catch (RedisConnectionFailureException ex) {
        metrics.cacheLookup("product_detail", "ERROR");
        // Có thể fallback nếu nguồn đủ năng lực và nghiệp vụ cho phép.
        // Không lặp vô hạn khi Redis lỗi.
    }

    ProductView product = repository.findPublicView(productId);

    // Chỉ đưa vào cache khi dữ liệu an toàn để phục vụ chung.
    if (product != null && product.isCacheable()) {
        try {
            redisTemplate.opsForValue().set(
                cacheKey, serialize(product), Duration.ofMinutes(5));
        } catch (RedisConnectionFailureException ex) {
            metrics.cacheWriteFailure("product_detail");
            // Trả dữ liệu từ nguồn; log/metric lỗi cache tại đây.
        }
    }

    metrics.recordSourcePathDuration(
        "product_detail", System.nanoTime() - startedAt);
    return product;
}
```

Các điểm phải bổ sung trong code production:

- Xác thực và phân quyền trước khi dùng response phụ thuộc người dùng; tuyệt đối không lấy key công khai cho dữ liệu cá nhân.
- Bảo vệ cache stampede: nếu nhiều request miss cùng một key, giới hạn cùng lúc tải nguồn; có thể dùng single-flight hoặc lock có timeout.
- Bổ sung deadline, circuit breaker và giới hạn fallback; nếu nguồn không chịu nổi, không để sự cố Redis biến thành thác lũ request xuống database.
- Quy định xử lý dữ liệu không tồn tại (negative caching) với TTL ngắn nếu phù hợp để tránh lặp query 404; phân biệt 404 thật với lỗi nguồn.
- Ghi histogram latency end-to-end trong interceptor/filter độc lập, để các response hit và miss đều được quan sát.
- Nếu ghi cache không thành công nhưng đọc nguồn thành công, API có thể vẫn trả kết quả hợp lệ; việc chấp nhận fallback phụ thuộc nghiệp vụ và tải nguồn.
- Không bao giờ dùng bản cache không rõ độ mới cho quyết định phải nhất quán tuyệt đối.

Redis client Java như Lettuce hoặc Jedis cũng cần cấu hình timeout, pool/concurrency và kết nối phù hợp. Để giảm round trip, có thể cân nhắc `MGET`, pipelining hoặc gom request theo lô khi thực sự độc lập và có lợi; đo cả serialization và queueing ở phía ứng dụng vì server xử lý lệnh nhanh chưa bảo đảm endpoint nhanh.

### 9.3. Công cụ Redis để giải thích độ trễ

Ví dụ lệnh đọc thông tin (chạy vào đúng môi trường Redis được phép kiểm tra):

```bash
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli INFO keyspace

# Khi latency monitor của Redis đã được bật và có mẫu phù hợp:
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR

# Dùng trong sandbox hoặc môi trường kiểm thử được phép:
redis-cli MEMORY USAGE 'cache:product:v3:public:12345'
```

`INFO stats` và `INFO memory` giúp đánh giá xu hướng, nhưng `keyspace_hits`/`misses` cộng dồn qua nhiều client nên không thay thế instrumentation ứng dụng. `LATENCY DOCTOR` chỉ có ý nghĩa khi Redis latency monitor đã được cấu hình ghi nhận các sự kiện vượt ngưỡng. Redis server-side latency không bao gồm toàn bộ thời gian kết nối, network, queue ở Java, hay xử lý API.

Không chạy `MONITOR` liên tục hoặc những lệnh quét tốn kém trên production chỉ để có metric đẹp. Với vấn đề latency, kết hợp tracing của ứng dụng, metric Redis và kiểm tra kết nối mạng; xem cả slow commands và các sự kiện như fork RDB/AOF nếu liên quan.

## 10. Quy trình ra quyết định từ dữ liệu đến triển khai

Một chu trình thực tế nên kết thúc bằng quyết định có điều kiện PASS/FAIL, thay vì dựa vào cảm giác Redis "nhanh".

### Bước 1. Chọn endpoint có vấn đề được quan sát

Ví dụ: `GET /products/{id}` p99 = 240 ms tại giờ cao điểm, CPU PostgreSQL lên cao, 60% request đọc top 200 sản phẩm. Xác định nguồn chậm chính là query + JSON aggregation và có thể cache DTO sản phẩm công khai.

### Bước 2. Định nghĩa mục tiêu và giới hạn chính xác

Ví dụ (giả định): trong bảy ngày, ít nhất 99% request hợp lệ dưới 150 ms; không phục vụ dữ liệu vượt 5 phút kể từ cập nhật đã được ghi nhận; tỉ lệ lỗi không được tăng; không dùng cache sai tenant.

### Bước 3. Chọn cache key, TTL và đường miss

Dùng `cache:product:v3:public:<id>`; ban đầu TTL 5 phút, invalidation khi thay đổi thông tin quan trọng, có single-flight cho sản phẩm cực hot. Dữ liệu giá cuối cùng hoặc tồn kho trong giao dịch vẫn được xác minh trên nguồn.

### Bước 4. Ước lượng lợi ích và tài nguyên

Xác định số key hot, payload, dự phòng và memory ceiling. Từ trace baseline ước lượng hit ratio; dùng hit/miss latency để thấy liệu p99 có thể đạt. Tính tải DB khi hạ tầng cache cold, khi Redis lỗi, và khi chiến dịch làm hot set đổi đột ngột.

### Bước 5. Thử nghiệm có đối chứng

Chạy một cohort nhỏ hoặc replay workload trên môi trường phù hợp. So sánh với baseline trước khi bật cache, kiểm tra cùng khung giờ và mức tải. Đo riêng warm cache, cold cache, burst và lúc Redis timeout. Ghi nhận cả tính đúng đắn và nguồn fallback.

### Bước 6. Quyết định và theo dõi sau triển khai

Chỉ mở rộng nếu đồng thời đạt SLO, không làm tăng vi phạm freshness/bảo mật, nguồn còn headroom và Redis có dung lượng dự phòng. Nếu hiệu quả không đạt, điều chỉnh đơn vị dữ liệu, TTL, invalidation, cache key hoặc chọn ứng viên khác dựa trên metric. Sau khi triển khai, giám sát liên tục vì traffic và hot set có thể đổi.

```mermaid
flowchart TD
    A["Chọn endpoint chậm / nguồn quá tải"] --> B["Đo workload theo key, giá trị và tenant"]
    B --> C{"Dữ liệu có thể tái tạo và cho phép stale?"}
    C -->|Không| D["Tối ưu nguồn hoặc thiết kế nhất quán khác"]
    C -->|Có điều kiện| E["Định nghĩa freshness, quyền và key"]
    E --> F{"Reuse và lợi ích đủ so với RAM/chi phí?"}
    F -->|Không| D
    F -->|Có| G["Định nghĩa latency/error SLO"]
    G --> H["Thử cache, đo hit/miss/cold/fallback"]
    H --> I{"Đạt SLO và đúng dữ liệu?"}
    I -->|Không| J["Điều chỉnh / chọn ứng viên khác"]
    J --> E
    I -->|Có| K["Triển khai từng phần, giám sát"]
```

## 11. Một mẫu bảng quyết định có thể dùng cho review

Dùng bảng này cho mỗi nhóm dữ liệu, điền số liệu thực thay vì tính từ giả định:

| Trường | Ví dụ: chi tiết sản phẩm |
|---|---|
| Đường đọc | `GET /products/{id}` |
| Nguồn có thẩm quyền | PostgreSQL products + publish event |
| Tính tái tạo | Có, lấy lại được bằng query |
| Dữ liệu cache | Public ProductView đã tổng hợp |
| Key và phân vùng | `cache:product:v3:public:<product-id>` |
| Hot set và tần suất | Top 200 id, 60% read requests |
| Cỡ payload / số key | Đo theo mẫu, giới hạn per-entry |
| Mức stale tối đa | 5 phút đối với mô tả; giá/tồn kho giao dịch tách riêng |
| Cách làm mới | TTL 5 phút, invalidation sau update |
| Kiểm tra phân quyền | Chỉ trả các thuộc tính công khai |
| Latency SLO | ≥99% request dưới 150 ms / 7 ngày |
| Baseline | p99 240 ms, error rate theo quan sát |
| Kỳ vọng và kiểm chứng | Hit/miss ratio, end-to-end p99, DB QPS, memory |
| Redis lỗi | Fallback có timeout/rate limit theo capacity |
| Rollback | Tắt cache bằng feature flag, duy trì đường nguồn |
| Người phê duyệt | Owner dữ liệu, owner service, vận hành |

Cột **mức stale** cần do người sở hữu dữ liệu/luồng nghiệp vụ chấp nhận. Kỹ sư hạ tầng không nên tự quyết định rằng mọi thay đổi đều chậm 5 phút cũng được.

## 12. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Cache mọi query chậm | RAM phình, hit ratio thấp, invalidation phức tạp | Xếp hạng theo reuse, miss cost và freshness |
| Chỉ xem p50 hoặc average | Tail latency của miss làm p99 thất bại | Đo percentile end-to-end và phân tách hit/miss |
| Dùng hit ratio toàn Redis để đánh giá API | Thành công ảo do workload khác có hit cao | Metric cache outcome ngay trong route ứng dụng |
| Dùng TTL để thay thế chính sách nhất quán | Stale được phục vụ tại bước nghiệp vụ nhạy cảm | Xác định freshness contract, kiểm tra nguồn khi commit |
| Cache key thiếu tenant/role/locale | Trả sai nội dung hoặc rò rỉ dữ liệu | Key đầy đủ dimension, kiểm tra quyền trước khi trả |
| Cache payload quá lớn | Network/serialization chậm, eviction nhiều | Giới hạn entry, chia nhỏ và kiểm tra `MEMORY USAGE` |
| Không tính cold start và cache failure | Cache miss dồn xuống DB gây sập nguồn | Giới hạn concurrency, timeout, warm-up và fallback |
| TTL bằng nhau cho hàng loạt key | Hết hạn đồng thời, tải nguồn tăng vọt | TTL jitter, pre-refresh hoặc single-flight |
| Đánh giá thành công khi RAM Redis đã đầy | Eviction làm giảm hiệu quả sau khi rollout | Theo dõi memory, evicted keys và headroom |
| Không định nghĩa cách rollback | Sự cố cache ảnh hưởng người dùng kéo dài | Feature flag và đường truy cập nguồn đã kiểm thử |

## 13. Bài tập thực hành

### Bài tập A — Chọn ứng viên từ workload

Bạn có ba nhóm dữ liệu trong cùng một ứng dụng:

| Nhóm | Read/s | Write/s | Số key/ngày | Miss latency | Chấp nhận stale |
|---|---:|---:|---:|---:|---|
| A: danh mục công khai | 1.500 | 2 | 800 | 90 ms | 10 phút |
| B: kết quả search tự do | 1.800 | 200 | 1.600.000 | 170 ms | 2 phút |
| C: số dư cho giao dịch | 2.500 | 1.000 | 300.000 | 40 ms | 0 ms |

Hãy chọn **một nhóm** để làm proof of concept Redis cache trước. Trình bày rõ dữ liệu cần lưu, cách đặt key, TTL/invalidation, yêu cầu phân quyền, target hit ratio, dung lượng cần đo, đường miss và hai lý do không ưu tiên các nhóm còn lại. Không được dùng riêng read/s để đưa ra quyết định.

### Bài tập B — Tính latency và tải còn lại

Giả sử endpoint có 5.000 read/s, hit path 20 ms, miss path 180 ms và hit ratio 92%:

1. Tính latency trung bình theo mô hình hai đường.
2. Ước lượng nguồn còn phải xử lý bao nhiêu read/s, chưa tính retry/refresh.
3. Với SLO yêu cầu p99 ≤ 100 ms, giải thích tại sao tỷ lệ hit 92% không đủ trong mô hình này.
4. Nếu hit ratio tăng lên 99,5% nhưng 1% request hit thỉnh thoảng bị 160 ms do network, bạn cần thêm những phép đo nào trước khi kết luận đạt SLO?

**Gợi ý tính kiểm tra:** latency trung bình = `0,92 × 20 + 0,08 × 180 = 32,8 ms`; tải nguồn khoảng `5.000 × 0,08 = 400 read/s`. Hai con số không mô tả đầy đủ p99.

### Bài tập C — Viết quyết định cache có thể review

Chọn một endpoint trong dự án Java của bạn. Thu thập baseline và điền mẫu tại mục 11; đề xuất cách thực hiện thử nghiệm có đối chứng trong 24–72 giờ. Đặt điều kiện GO/NO-GO gồm latency SLO, error rate, database QPS, lượng key, Redis memory, mức freshness và hành vi khi Redis không khả dụng.

## 14. Câu hỏi tự kiểm tra

1. Tại sao một endpoint được gọi nhiều lần vẫn có thể là ứng viên cache kém?
2. Vì sao "Redis `GET` 1 ms" không đồng nghĩa API đáp ứng p99 100 ms?
3. Phân biệt hit ratio theo lookup và tỷ lệ request chỉ đi qua đường hit.
4. Khi nào nên cache DTO tổng hợp thay vì từng hàng database?
5. Redis key phụ thuộc quyền xem của người dùng cần có điều kiện gì?
6. Vì sao TTL không thể thay thế kiểm tra dữ liệu có thẩm quyền ở bước commit?
7. Khi nào dữ liệu Redis là cache có thể bị eviction, khi nào là trạng thái quan trọng cần khả năng lưu bền?
8. Một cache có hit ratio 95% có thể giúp p50 nhưng không đạt p99 như thế nào?
9. Vì sao cần thử cold start và lỗi Redis trước khi cho phép rollout rộng?
10. Làm sao phân biệt key mất vì TTL với key mất vì eviction?

## Tài liệu tham khảo

- Redis documentation, *Key eviction*: https://redis.io/docs/latest/develop/reference/eviction/
- Redis documentation, *Diagnosing latency issues*: https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/
- Redis documentation, *Redis latency monitoring*: https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/
- Redis documentation, *EXPIRE*: https://redis.io/docs/latest/commands/expire/
- Redis documentation, *INFO*: https://redis.io/docs/latest/commands/info/
- Redis documentation, *MEMORY USAGE*: https://redis.io/docs/latest/commands/memory-usage/

> **Thông điệp cốt lõi:** Cache dữ liệu được truy cập lại đủ nhiều, có nguồn tái tạo, độ mới có thể quản lý và giá trị giảm chi phí nguồn lớn hơn chi phí bộ nhớ. Đặt SLO theo **toàn bộ request** và kiểm tra cả cache hit, miss, cold start, lỗi Redis; một cache hit nhanh không tự đảm bảo p99 của hệ thống.
