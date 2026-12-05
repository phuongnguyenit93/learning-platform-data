# Xác định giới hạn của cách xóa cache hai lần có trì hoãn

## 1. Bài toán: đã xóa cache nhưng dữ liệu cũ vẫn quay lại

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải của nguồn dữ liệu chuẩn. Đổi lại, ứng dụng phải kiểm soát lúc nào một bản sao không còn hợp lệ. Với **cache-aside**, bên đọc thường tìm key trong Caffeine hoặc Redis; nếu miss thì truy vấn nguồn chuẩn và nạp kết quả vào cache. Bên ghi cập nhật nguồn chuẩn rồi vô hiệu hóa các key liên quan.

Một lỗi tinh vi xuất hiện khi yêu cầu đọc và yêu cầu ghi chạy đồng thời: **một lượt đọc có thể lấy phiên bản cũ từ nguồn chuẩn trước khi ghi, nhưng đặt phiên bản đó vào cache sau khi bên ghi đã xóa key**. Bản sao cũ vì thế sống lại trong cache, dù thứ tự ghi nguồn chuẩn rồi xóa cache có vẻ đúng.

**Xóa cache hai lần có trì hoãn** (*delayed double delete*) là biện pháp giảm xác suất hoặc thời gian tồn tại của bản sao cũ vừa được nạp lại. Thay vì chỉ xóa key một lần, hệ thống xóa thêm lần nữa sau một khoảng chờ **Δ**. Tuy nhiên, lần xóa thứ hai không phải là một giao dịch nguyên tử với nguồn chuẩn, và **không tự bảo đảm nhất quán mạnh**.

Ví dụ xuyên suốt: sản phẩm **42** trong tenant **t7** có giá **100.000 đồng** ở phiên bản **v1**. Người quản trị sửa thành **120.000 đồng**, phiên bản **v2**. Cache dùng key \`product:t7:42\`, TTL 120 giây. Một yêu cầu đọc diễn ra đồng thời với thao tác cập nhật.

| Thành phần | Vai trò trong ví dụ |
| --- | --- |
| Bên đọc R | Trả giá sản phẩm cho người dùng; khi cache miss thì tải từ DB |
| Bên ghi W | Cập nhật giá trong giao dịch của nguồn chuẩn |
| Cache C | Lưu bản sao sản phẩm; có thể là Redis hoặc Caffeine |
| Nguồn chuẩn D | Database hoặc dịch vụ sở hữu giá sản phẩm |
| Độ trễ Δ | Khoảng thời gian từ lần xóa đầu đến lúc cố gắng xóa lại |

Mục tiêu của bài là **xác định chính xác kỹ thuật hai lần xóa có ích ở đâu, thất bại ở đâu, và khi nào phải chọn cơ chế nhất quán khác**.

## 2. Hiểu đúng hai biến thể thường được gọi là double delete

Tài liệu và các hệ thống thực tế có thể dùng tên “double delete” cho **hai thứ tự khác nhau**. Không nên bỏ qua thứ tự vì chúng bảo vệ các khoảng đua khác nhau.

### 2.1. Xóa trước ghi, rồi xóa lần nữa

~~~text
DEL cache[key]               // D1: xóa trước
BEGIN TRANSACTION
UPDATE nguồn chuẩn thành v2
COMMIT
chờ Δ
DEL cache[key]               // D2: xóa bù
~~~

Sau **D1**, bên đọc có thể miss, đọc **v1** khi giao dịch ghi chưa commit và nạp **v1** trở lại cache. Lần xóa **D2** nhằm dọn bản sao đó sau khi đã đủ thời gian cho các lượt đọc cũ kết thúc.

Nhược điểm: xóa trước commit tạo thêm cửa sổ miss có thể nạp dữ liệu cũ; nếu giao dịch thất bại, lần xóa trước đã làm mất cache hợp lệ mà không có thay đổi nguồn chuẩn.

### 2.2. Commit nguồn chuẩn trước, xóa ngay, rồi xóa lần nữa

~~~text
BEGIN TRANSACTION
UPDATE nguồn chuẩn thành v2
COMMIT
DEL cache[key]               // D1: xóa ngay sau commit
chờ Δ
DEL cache[key]               // D2: xóa bù
~~~

Đây là cách thường được cân nhắc khi ứng dụng đã áp dụng **ghi nguồn chuẩn trước rồi vô hiệu hóa cache**. Lần **D1** loại bản sao cũ đang tồn tại; **D2** cố gắng loại bản sao mà một lượt đọc đang chạy đã đặt lại sau D1.

**Lưu ý về tên gọi:** thứ tự “xóa → ghi → xóa” và “ghi → xóa → xóa” không hoàn toàn tương đương; luôn ghi rõ thứ tự trong thiết kế, log và bài đánh giá. Các phần sau dùng **biến thể commit → D1 → D2** làm ví dụ chính, đồng thời chỉ ra những giới hạn cũng áp dụng cho biến thể còn lại.

### 2.3. Điều không nên làm

Không nên hiểu “trì hoãn” là **giữ request HTTP của người ghi chờ ngủ Δ giây**, rồi mới trả phản hồi. Cách đó tiêu tốn thread/kết nối, làm tăng độ trễ cập nhật và vẫn không đảm bảo lần xóa cuối sẽ xảy ra nếu tiến trình bị hủy. Trong thiết kế thực tế, lần xóa D2 cần được điều phối bằng tác vụ có thời hạn và cơ chế xử lý lỗi phù hợp; với yêu cầu đáng tin cậy, dùng lịch thực thi **bền vững**.

## 3. Race cơ bản: một lần xóa sau commit vẫn không đủ

Giả sử lúc đầu cache miss; bên đọc R đang lấy v1. Trong lúc đó W ghi v2 và xóa cache.

~~~mermaid
sequenceDiagram
    autonumber
    participant R as Bên đọc R
    participant C as Cache C
    participant D as Nguồn chuẩn D
    participant W as Bên ghi W
    R->>C: GET product:t7:42
    C-->>R: MISS
    R->>D: SELECT sản phẩm 42
    D-->>R: v1
    Note over R: R đang xử lý v1, chưa SET cache
    W->>D: UPDATE giá thành v2
    D-->>W: COMMIT v2
    W->>C: DEL key (D1)
    C-->>W: Đã xóa/không có key
    R->>C: SET key = v1, TTL = 120 giây
    Note over C: Cache chứa v1 dù nguồn chuẩn đã là v2
~~~

Mấu chốt là **thứ tự hoàn tất**, không chỉ thứ tự bắt đầu:

| Mốc | Hành động | Nguồn chuẩn | Cache |
| --- | --- | --- | --- |
| T1 | R gặp MISS, đọc và nhận v1 | v1 | Không có |
| T2 | W ghi và COMMIT v2 | **v2** | Không có |
| T3 | W thực hiện DEL D1 | v2 | Không có |
| T4 | R chậm hoàn thành rồi SET v1 | v2 | **v1 (sai thời điểm)** |
| T5 | Request khác đọc cache | v2 | HIT v1 |

Đây là **stale cache resurrection**: bản sao cũ được “hồi sinh” **sau invalidation**. TTL 120 giây không thể giúp lần đọc tại T5 nhận v2 ngay; nó chỉ tạo cơ chế hết hạn dự phòng tính từ lúc R ghi lại v1.

Đừng nhầm với trường hợp “DB commit v2 nhưng key cache v1 vốn đã tồn tại cho tới khi D1 chạy”. Đó là cửa sổ nhất quán tạm thời giữa commit và xóa. Race đang xét nguy hiểm hơn vì **sau khi xóa thành công, key cũ vẫn có thể được nạp lại**.

## 4. Lần xóa thứ hai có thể giải quyết phần nào?

Giả sử W xóa D1 tại T3, lên lịch xóa lại D2 tại **T3 + Δ**. Nếu R ghi v1 vào cache **sau D1 nhưng trước D2**, và D2 thực thi thành công trên đúng cache/key, D2 sẽ xóa bản sao cũ đó.

~~~mermaid
sequenceDiagram
    autonumber
    participant R as Bên đọc R
    participant C as Cache C
    participant D as Nguồn chuẩn D
    participant W as Bên ghi W
    R->>D: Đọc dữ liệu trước ghi
    D-->>R: v1
    W->>D: Cập nhật và COMMIT v2
    D-->>W: Thành công
    W->>C: DEL key (D1)
    Note over W: Lên lịch D2 sau Δ
    R->>C: SET key = v1
    Note over C: Tạm thời có bản sao cũ
    W->>C: DEL key (D2)
    Note over C: Key v1 vừa được nạp lại bị xóa
    C-->>W: Hoàn tất D2
~~~

Trong diễn tiến này, D2 **giảm thời gian v1 tiếp tục tồn tại**. Các request đến giữa lúc R SET v1 và lúc D2 hoàn tất vẫn có thể HIT v1. Sau D2, request mới sẽ miss và có cơ hội đọc v2 nếu nguồn đọc đang cung cấp phiên bản mới.

Tức là double delete có thể **thu hẹp cửa sổ trả dữ liệu cũ** trong một số kịch bản, nhưng không xóa bỏ hoàn toàn cửa sổ đó.

### D2 không kiểm tra phiên bản dữ liệu

Lệnh xóa theo key thông thường không biết cache đang chứa **v1** hay **v2**. Nếu một request khác đã nạp **v2** trước D2, lệnh D2 vẫn xóa **v2 hợp lệ**. Đây thường là vấn đề **hit rate và tải nguồn tăng**, không trực tiếp là lỗi dữ liệu cũ, nhưng rất quan trọng khi key nóng hoặc nhiều thao tác ghi xảy ra liên tục.

## 5. Phản ví dụ quyết định: R ghi bản cũ sau cả lần xóa thứ hai

Không có gì bảo đảm mọi lượt đọc cũ hoàn tất trong khoảng Δ. Một request có thể bị chậm do database, hàng đợi thread, GC pause, mạng hoặc việc serialize dữ liệu. Dù D1 và D2 thành công, R vẫn có thể SET v1 **sau D2**.

~~~text
Thời gian  Bên đọc R                          Bên ghi W / Cache
---------  ---------------------------------  -------------------------------
T1         Cache MISS; bắt đầu tải v1
T2         Nguồn trả v1; R tạm dừng
T3                                            COMMIT v2
T4                                            DEL key lần 1: thành công
T5                                            Chờ Δ
T6                                            DEL key lần 2: thành công
T7         R tiếp tục, SET key = v1
T8         Request khác GET và HIT v1
~~~

Ở T7, cache lại chứa v1 và không còn một lần xóa nào trong thuật toán này. Nếu không có cập nhật tiếp, bản sao có thể tồn tại cho đến khi **TTL hết hạn, eviction hoặc một invalidation khác**. Vì vậy:

**Double delete có trì hoãn không bảo đảm “sau D2 mọi lượt đọc đều nhận phiên bản mới”.** Phản ví dụ này vẫn đúng khi Δ khá dài, nếu tải nguồn hoặc tiến trình đọc có độ trễ vượt dự kiến.

### Phân tích điều kiện thời gian

Ký hiệu:

- \(t_1\): thời điểm xóa D1 có hiệu lực.
- \(t_2\): thời điểm xóa D2 có hiệu lực.
- \(t_{\mathrm{read}}\): thời điểm một lượt đọc đã lấy dữ liệu cũ.
- \(t_{\mathrm{put}}\): thời điểm lượt đọc đó **thực sự đặt** dữ liệu cũ vào cache.
- \(\Delta_{\mathrm{effective}} = t_2 - t_1\): khoảng cách **thực tế** giữa hai lần xóa, không chỉ thời gian ngủ đã yêu cầu.

D2 chỉ dọn được một bản sao cũ được nạp lại trong cửa sổ:

\[
t_1 < t_{\mathrm{put}} < t_2.
\]

Nếu \(t_{\mathrm{put}} > t_2\), bản sao cũ sống lại sau lần xóa cuối. Còn nếu \(\,t_{\mathrm{put}} < t_1\,\), D1 đã có thể xóa bản sao đó. Biên \(t_{\mathrm{put}} = t_1\) hoặc \(= t_2\) phụ thuộc thứ tự nguyên tử của các lệnh SET/DEL thực tế.

Muốn chứng minh D2 bắt được **mọi** lượt đọc cũ, cần một **giới hạn trên thực sự được bảo đảm** cho thời gian các lượt đọc có thể giữ và SET dữ liệu cũ, và phải bảo đảm D2 chạy **sau giới hạn đó**. Hệ thống phân tán thông thường không có bảo đảm cứng như vậy nếu chưa kiểm soát timeouts, hàng đợi, retry, nguồn đọc và tiến trình có thể bị tạm dừng.

Do đó **chọn Δ theo p95 hoặc p99 latency không tạo ra tính nhất quán tuyệt đối**: vẫn tồn tại tail latency chậm hơn phân vị đó.

## 6. Biến thể xóa trước ghi có khoảng đua riêng

Với thứ tự **D1 → UPDATE/COMMIT → D2**, khoảng từ D1 tới khi commit còn cho phép các lượt đọc mới gặp miss và lấy **v1** một cách hợp lệ tại thời điểm đọc DB. Nếu R đã lấy v1 nhưng SET sau commit, cache tiếp tục chứa v1.

~~~mermaid
sequenceDiagram
    participant W as Bên ghi W
    participant C as Cache
    participant R as Bên đọc R
    participant D as Nguồn chuẩn
    W->>C: DEL key (D1, trước ghi)
    R->>C: GET key
    C-->>R: MISS
    R->>D: SELECT
    D-->>R: v1 (W chưa COMMIT)
    W->>D: UPDATE và COMMIT v2
    R->>C: SET v1
    W->>C: DEL key sau Δ (D2)
~~~

Nếu D2 đến sau R SET thì bản sao cũ bị dọn; nếu đến trước R SET thì vẫn bị hồi sinh. Biến thể này **cố tình tạo một lần cache miss trước khi nguồn chuẩn thay đổi**, do đó có thể tăng số lượt tải v1 không cần thiết trong giai đoạn ghi.

Một vấn đề khác là **giao dịch ghi có thể rollback**. Khi đó D1 đã xóa cache dù dữ liệu nguồn không đổi. Xóa một bản sao đúng không làm sai kết quả, nhưng làm tăng truy vấn nguồn và có thể gây tải lớn nếu thao tác ghi thất bại hàng loạt.

Trong hệ thống thông thường, **commit → invalidation** là điểm khởi đầu dễ kiểm soát hơn cho đường ghi cache-aside. Chỉ thêm lần xóa bù khi có số liệu và yêu cầu cho thấy cần xử lý race nạp lại; đừng mặc định hai lần xóa trước/sau ghi tương đương một giao dịch.

## 7. Chọn khoảng trì hoãn Δ: đánh đổi, không có con số thần kỳ

Giả sử độ trễ đọc nguồn chuẩn thường vào khoảng **20–50 ms**, đôi khi tăng lên **500 ms** và có lúc hàng giây khi hệ thống quá tải. Một số bài viết chọn chờ vài trăm mili giây theo kinh nghiệm. Nhưng Δ phù hợp cho một ứng dụng phụ thuộc vào **đường đọc thực tế**, không chỉ độ trễ trung bình của một câu SQL.

| Độ trễ chọn | Lợi ích có thể có | Giới hạn |
| --- | --- | --- |
| **Δ rất ngắn** | Dọn nhanh những bản sao cũ xuất hiện sớm; ít tác động tới dữ liệu mới | Bỏ sót loader chậm đặt giá trị cũ sau D2 |
| **Δ dài hơn** | Bắt được nhiều lượt đọc cũ còn đang chạy | Bản sao cũ có thể được phục vụ lâu hơn trước D2; tăng khả năng xóa cả bản sao mới |
| **Δ rất dài** | Có thể bắt một số trường hợp đuôi đặc biệt dài | Không loại bỏ được outlier vô hạn/replica lag; lịch xóa nhiều và churn |
| **Không có D2** | Ít thao tác và lịch thực thi hơn | Không dọn được bản sao cũ nạp lại sau D1 |

Để hiệu chỉnh Δ, cần quan sát:

1. **Thời gian hoàn tất lượt tải cache miss:** từ khi đọc nguồn tới khi hoàn tất SET, gồm queue, network, decode, xử lý ứng dụng và các bước ghi cache; không chỉ thời gian truy vấn DB.
2. **Thời điểm commit và xóa thực tế:** D1/D2 có chạy sau commit không, có chậm do scheduler, queue hoặc retry không?
3. **Nguồn đọc có nhất quán tới mức nào:** nếu đọc từ replica, lần đọc *bắt đầu sau commit* vẫn có thể nhận dữ liệu cũ do replication lag.
4. **Mức cũ được nghiệp vụ chấp nhận:** một cache giá tham khảo khác với giá quyết định thanh toán hoặc quyền truy cập bị thu hồi.
5. **Số key chịu ảnh hưởng và tải đồng thời:** nhiều D2 cùng đến hạn có thể tạo đỉnh lệnh DEL và đỉnh miss/làm mới sau đó.

Đặt \(\Delta\) lớn hơn latency p99 chỉ là **chiến lược xác suất**; các trường hợp lớn hơn p99 vẫn tồn tại. Độ trễ scheduler cũng không nhất thiết chính xác bằng Δ: trong triển khai thực tế nên ghi **delay dự kiến và delay hiệu lực**.

### Độ cũ có được chặn trên bởi Δ không?

**Không.** Nếu giá trị cũ được SET sau D2, TTL tính từ lần SET đó có thể kéo dài lâu hơn Δ kể từ commit. Nếu D2 thất bại, độ cũ cũng không được chặn bởi Δ. Một replica chậm hoặc lượt đọc khác có thể tiếp tục tạo bản sao cũ sau các lần xóa.

Khi dữ liệu ổn định về sau, không còn loader cũ và cache luôn có TTL hữu hạn, TTL giúp hạn chế thời gian của **mỗi bản sao cụ thể**. Nhưng đó không phải chứng minh về giới hạn tuổi dữ liệu tuyệt đối so với lần cập nhật nguồn chuẩn.

## 8. Giới hạn từ lỗi hệ thống và thực thi phân tán

Double delete có hai thao tác xóa và một cơ chế đợi/lập lịch; mỗi thành phần đều có thể thất bại.

| Tình huống | Hệ quả | Cách phòng vệ cần cân nhắc |
| --- | --- | --- |
| DB commit v2 thành công nhưng D1 lỗi | Cache có thể tiếp tục trả v1 ngay từ đầu | Retry có kiểm soát, metric, outbox/sự kiện invalidation bền vững |
| D1 thành công nhưng tiến trình chết trước khi lên lịch D2 | Bản sao cũ nạp lại sau D1 không được dọn | Lưu tác vụ D2 bền vững, không chỉ dựa vào timer RAM |
| Timer D2 được tạo nhưng worker/scheduler dừng | D2 chạy muộn hoặc bị mất | Queue bền, retry và phát hiện tác vụ quá hạn |
| D2 chạy nhưng Redis timeout; không rõ DEL đã có hiệu lực chưa | Không thể tự khẳng định key đã được xóa | Retry idempotent, quan sát lỗi, cơ chế xác nhận phù hợp |
| D2 xóa đúng key nhưng Caffeine L1 ở node khác còn v1 | Một số caller vẫn đọc giá trị cũ | Invalidation cho mọi tầng/node hoặc TTL/phiên bản phù hợp |
| Key chi tiết đã xóa nhưng danh sách/tổng hợp còn chứa giá cũ | Người dùng vẫn thấy v1 trên endpoint khác | Xác định mọi biểu diễn dữ liệu chịu ảnh hưởng |
| Cache bị eviction/hết TTL trước D2 | D2 có thể không tìm thấy key | Trường hợp bình thường; vẫn phải xử lý lịch xóa an toàn |
| Nhiều D2 cùng đến hạn | Tăng lệnh cache, gây miss trở lại | Giới hạn tải, gom việc theo key khi an toàn, đo peak |

Lệnh **DEL** trên một key là idempotent theo nghĩa xóa lặp lại không cần làm hỏng dữ liệu; điều đó giúp retry. Tuy nhiên, **xóa đi một key đã được nạp phiên bản mới vẫn làm giảm hit rate**. Có thể cần biết lần invalidation đang nhắm tới thế hệ dữ liệu nào khi số lượt ghi lớn.

Không nên coi việc gọi API xóa mà không nhận exception là chứng minh dữ liệu đã không còn ở **mọi** tầng cache, mọi cluster hoặc mọi vùng địa lý. Mỗi tầng và đường replication/invalidation có thời điểm hiệu lực riêng.

## 9. Replica lag: ngay cả lượt đọc bắt đầu sau commit cũng có thể cũ

Giả sử đường ghi dùng database **primary**, nhưng cache miss đọc từ **read replica**. Primary đã commit v2; replica vẫn đang ở v1 trong một khoảng.

~~~text
Primary: COMMIT v2 ----------- (v2)
Replica:       (v1) ---- lag ----> nhận v2
Cache:   D1 -------- D2
Reader:                    SELECT replica -> v1 -> SET cache v1
~~~

Trong kịch bản này, R không cần bắt đầu trước khi W commit. R có thể đến **sau D1**, đọc v1 từ replica và nạp nó vào cache. Nếu replication lag kéo dài quá D2, việc nạp v1 có thể xảy ra **sau lần xóa cuối**.

Giải pháp phụ thuộc mục tiêu độ mới:

- Đọc từ primary hoặc nguồn bảo đảm mức nhất quán phù hợp khi làm mới key nhạy cảm.
- Nếu hạ tầng hỗ trợ, dùng cơ chế **read-your-writes/session consistency** hoặc chờ replica đạt một mốc phiên bản/LSN phù hợp trước khi dùng dữ liệu để populate cache.
- Ghi **phiên bản/generation** vào cache và hạn chế chấp nhận lần nạp đã biết là cũ, với điều kiện nguồn phiên bản hiện hành cũng đáng tin cậy.
- Với dữ liệu có thể cũ, chấp nhận độ trễ bản sao nhưng đặt TTL, quan sát replication lag và nêu rõ giới hạn cam kết.

Chỉ tăng Δ không bảo đảm giải quyết replica lag khi độ trễ replication không có ngưỡng cứng hoặc source reader có thể tiếp tục đọc từ bản sao chậm.

## 10. Nhiều instance, nhiều tầng và các key dẫn xuất

Với Spring Boot chạy nhiều instance, đường đọc có thể là **Caffeine L1 → Redis L2 → nguồn chuẩn**:

~~~mermaid
flowchart LR
    A["Caller"] --> B["Service A"]
    A2["Caller khác"] --> B2["Service B"]
    B --> C["Caffeine L1 A"]
    B2 --> C2["Caffeine L1 B"]
    C --> R["Redis L2"]
    C2 --> R
    R --> D["Nguồn chuẩn"]
~~~

Nếu D1 và D2 chỉ thực hiện \`DEL\` trên Redis, Caffeine L1 ở instance B vẫn có thể giữ v1 và tiếp tục HIT. Ngay cả khi Redis đang chứa v2, luồng đọc có thể chưa xuống Redis. **Phạm vi của lần xóa phải khớp với phạm vi mà bên gọi có thể lấy giá trị cũ.**

Một số phương án:

- Xóa các L1 liên quan qua sự kiện invalidation tới các instance; dùng TTL ngắn hơn làm lớp dự phòng.
- Chỉ sử dụng Redis cho loại dữ liệu cần một điểm invalidation chia sẻ, nếu chi phí mạng chấp nhận được.
- Dùng key version hoặc generation để bản sao cũ không còn được tra cứu; tính nhất quán phụ thuộc cách cập nhật/đọc phiên bản đó.
- Xác định các key tổng hợp như \`productList:t7:category-a\`, kết quả tìm kiếm và đề xuất có chứa dữ liệu vừa sửa. Xóa \`product:t7:42\` hai lần **không** xóa bản sao ở key danh sách.

Ở hệ thống đa vùng, độ trễ lan truyền sự kiện, nhân bản cache và lựa chọn nơi đọc làm bài toán khó hơn. Không thể dùng một Δ cho Redis ở vùng A rồi suy ra mọi vùng đã cập nhật đúng thời điểm.

## 11. Nhiều yêu cầu ghi liên tiếp làm lần xóa bù khó đoán hơn

Giả sử W1 cập nhật **v1 → v2**, lên lịch D2(W1) sau 500 ms. Chỉ 200 ms sau, W2 cập nhật **v2 → v3** và xóa cache.

Một dòng thời gian có thể xảy ra:

~~~text
T0  W1 COMMIT v2
T1  W1 DEL D1
T2  R đọc nguồn và SET cache v2
T3  W2 COMMIT v3
T4  W2 DEL D1
T5  R2 đọc nguồn và SET cache v3
T6  D2 của W1 chạy và DEL key hiện chứa v3
T7  R3 MISS, phải nạp lại v3 từ nguồn
T8  D2 của W2 tiếp tục DEL, có thể lại xóa v3
~~~

Trong ví dụ này, D2(W1) không làm dữ liệu **sai hơn**, nhưng xóa bản sao **v3 đúng** và gây thêm miss. Với key được ghi liên tục, các lần xóa trì hoãn chồng nhau có thể khiến cache khó đạt hit rate tốt, tăng DB QPS và kích hoạt tải lại hàng loạt.

Điều quan trọng hơn: **các giao dịch ghi song song và các lượt đọc lâu có thể giao nhau theo nhiều thứ tự**, khiến lần xóa bất kỳ không đủ để suy ra phiên bản cuối cùng trong cache. Nếu cần đảm bảo phiên bản mới nhất, dùng cơ chế điều phối phiên bản, serialization hợp lý theo key, hoặc bỏ cache khỏi đường quyết định quan trọng.

### “Xóa nếu phiên bản cache cũ” có đơn giản không?

Có thể đặt \`version\` cùng giá trị trong cache và cân nhắc thao tác có điều kiện. Tuy vậy, việc so sánh với **phiên bản nào** là vấn đề cốt lõi: nếu một loader cũ tới sau và thực hiện \`SET\` vô điều kiện, nó vẫn có thể thay thế phiên bản mới. Muốn chặn phải kiểm soát **cả đường SET lẫn đường invalidation**, thường cần check-and-set nguyên tử ở cache và một nguồn generation/phiên bản không thể bị lùi.

Ví dụ: đọc phiên bản hiện tại từ một nguồn có thẩm quyền trước khi commit cache; hoặc dùng fencing token cùng thao tác ghi cache có điều kiện. Nếu token/phiên bản được truyền trễ hoặc nguồn kiểm tra phiên bản cũng stale, race vẫn có thể xuất hiện. Versioning là một thiết kế phối hợp, không phải chỉ thêm chuỗi \`v2\` vào cache key.

## 12. Đảm bảo nào thực sự đạt được?

| Cam kết mong muốn | Delayed double delete có tự bảo đảm? | Lý do |
| --- | --- | --- |
| Xóa bản sao hiện có ở thời điểm D1 | **Có điều kiện** | D1 phải chạy thành công trên đúng key/tầng |
| Dọn bản sao cũ được SET giữa D1 và D2 | **Có điều kiện** | D2 phải chạy thành công và không có bản sao cũ khác nạp sau D2 |
| Sau khi W trả thành công, mọi GET đều thấy v2 | **Không** | Có khoảng trễ của D1, D2 và race read/write |
| Sau D2, cache chắc chắn không có v1 | **Không** | Loader chậm hoặc replica lag có thể SET v1 sau D2 |
| Không bao giờ đọc cũ sau commit | **Không** | Cache-aside và invalidation bất đồng bộ không tạo giao dịch nguyên tử |
| Không làm tăng tải nguồn so với một lần xóa | **Không** | D2 có thể xóa cả giá trị hợp lệ và gây miss thêm |
| Luôn chạy đủ hai lần xóa sau khi tiến trình chết | **Không** | Cần lịch bền, retry và cơ chế phục hồi |
| Các tầng Caffeine/Redis đều được đồng bộ | **Không** | Phải thiết kế invalidation riêng cho từng tầng |
| Giảm khả năng bản sao cũ sống lâu sau race | **Thường có thể** | Nếu loader cũ kết thúc trước D2 và D2 có hiệu lực |

Phân loại phù hợp cho nhiều ứng dụng là **best-effort invalidation nhằm cải thiện tính nhất quán cuối cùng** trong điều kiện TTL hữu hạn và có cơ chế làm mới. Không nên gọi kỹ thuật này là “strong consistency”, “linearizability” hay chứng minh read-your-writes chỉ bằng hai lệnh DEL.

Nếu dữ liệu **giá hiển thị tham khảo** chấp nhận một khoảng cũ ngắn, kỹ thuật có thể đủ trong một số thiết kế. Nếu là **giá chốt đơn, số dư, hạn mức, quyền truy cập bị thu hồi hoặc tồn kho để xác nhận giao dịch**, bản sao cache không nên là nguồn quyết định duy nhất.

## 13. Triển khai tránh block và tăng độ tin cậy

Một triển khai đơn giản nhưng dễ mất tác vụ:

~~~java
// PHẢN VÍ DỤ: không dùng cách này trong request ghi production.
repository.updatePrice(productId, newPrice);
cache.evict(key);             // D1
Thread.sleep(500);            // Giữ request/thread và vẫn không bền
cache.evict(key);             // D2
~~~

Vấn đề gồm: \`updatePrice\` có thể chưa commit nếu giao dịch nằm ở proxy khác; \`sleep\` chiếm thread; tiến trình chết thì D2 mất; nếu \`cache.evict\` lỗi không có retry; yêu cầu ghi bị kéo dài; không có bảo đảm khác về các tầng Caffeine và Redis.

### 13.1. Sau commit, tách D2 khỏi request

Đối với ứng dụng Spring, một mô hình **minh họa** có thể phát sự kiện sau commit:

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository products;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            ProductRepository products, ApplicationEventPublisher events) {
        this.products = products;
        this.events = events;
    }

    @Transactional
    public void changePrice(String tenantId, long productId, long newPrice) {
        products.updatePrice(tenantId, productId, newPrice);
        events.publishEvent(new ProductChanged(tenantId, productId));
    }
}

record ProductChanged(String tenantId, long productId) {}
~~~

~~~java
@Component
public class CacheInvalidationListener {
    private final StringRedisTemplate redis;
    private final TaskScheduler scheduler;

    public CacheInvalidationListener(
            StringRedisTemplate redis, TaskScheduler scheduler) {
        this.redis = redis;
        this.scheduler = scheduler;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(ProductChanged event) {
        String key = "product:" + event.tenantId()
                + ":" + event.productId();
        redis.delete(key); // D1: sau commit trong listener
        scheduler.schedule(
                () -> redis.delete(key),
                Instant.now().plusMillis(500) // D2 theo lịch
        );
    }
}
~~~

Các đoạn code giả định có import và bean \`TaskScheduler\` phù hợp. Đường đọc phải dùng **đúng key** và cùng Redis namespace. Annotation **@TransactionalEventListener(AFTER_COMMIT)** giúp listener nhận sự kiện sau commit thành công của giao dịch tương ứng; nếu không có giao dịch được quản lý phù hợp thì hành vi phát sự kiện cần được thiết kế và kiểm tra riêng.

**Giới hạn của ví dụ:** sự kiện trong tiến trình và task scheduler trong bộ nhớ **không bền qua restart**; lỗi D1 hoặc D2 cần xử lý riêng; một exception trong after-commit callback không đảo ngược transaction đã commit. Đoạn code chỉ giải thích thứ tự và cách không dùng \`Thread.sleep\`, không được xem là giải pháp production có giao nhận đáng tin cậy.

### 13.2. Khi không thể mất invalidation: outbox và job bền vững

Một thiết kế đáng tin cậy hơn cần lưu ý định vô hiệu hóa **cùng giao dịch với cập nhật nguồn chuẩn**:

~~~text
Transaction ghi:
    BEGIN
    UPDATE source_of_truth -> v2
    INSERT outbox_event(type=ProductChanged,
                        key=product:t7:42, version=v2)
    COMMIT

Worker xử lý outbox (có retry):
    DEL key trên các cache cần invalidation          // D1
    LƯU BỀN nhiệm vụ xóa lại với due_at = now + Δ     // D2 dự kiến
    Chỉ ACK outbox sau khi việc lên lịch bền hoàn tất

Worker xử lý nhiệm vụ đến hạn (có retry):
    DEL key trên các cache cần invalidation          // D2
    Ghi nhận kết quả, retry nếu cần
~~~

Cần xử lý **crash giữa D1 và lúc lưu D2**: outbox chưa được ACK thì phải được xử lý lại, lệnh DEL có thể lặp; việc lên lịch nhiệm vụ nên idempotent theo ID sự kiện. Nếu worker nhận lại cùng một event sau restart, phải biết cách tránh tạo vô hạn job trùng hoặc ít nhất hạn chế ảnh hưởng vận hành.

Outbox giúp **không dễ mất sự kiện sau commit** và retry các thao tác lỗi; nó **không khiến DB và cache cập nhật nguyên tử**, cũng không tự ngăn loader v1 SET sau D2. Hệ thống vẫn cần giới hạn độ cũ, versioning/kiểm soát đọc phù hợp khi yêu cầu cao hơn.

### 13.3. Lưu ý với @CacheEvict

Với Spring Cache:

~~~java
@CacheEvict(cacheNames = "productById", key = "#tenantId + ':' + #id")
public void updateCachedProduct(String tenantId, long id) {
    // ...
}
~~~

\`@CacheEvict\` thường xóa sau khi phương thức hoàn tất bình thường (trừ khi dùng \`beforeInvocation=true\`). **Thời điểm hoàn tất phương thức không mặc nhiên là thời điểm transaction DB commit**, vì thứ tự AOP advice và ranh giới transaction có thể khác nhau. Nếu yêu cầu xóa sau commit, hãy thiết kế rõ hook after-commit hoặc cache manager có hành vi nhận biết giao dịch, rồi xác minh bằng kiểm thử thực tế.

Thêm một lời gọi \`@CacheEvict\` có delay mà không giải quyết lỗi commit, key dẫn xuất hoặc L1 phân tán sẽ chỉ tăng số thao tác xóa, không đảm bảo đúng dữ liệu.

## 14. Kiểm thử race có chủ đích, không dựa vào may mắn

Một bài kiểm thử đọc rồi ghi tuần tự sẽ không phát hiện lỗi hồi sinh cache. Cần **chủ động điều khiển thứ tự** của các tác vụ đồng thời bằng latch/barrier hoặc một fake cache/source có hooks.

### Kịch bản A: D2 dọn bản sao cũ được SET giữa hai lần xóa

1. Khởi tạo nguồn **v1** và cache trống.
2. R bắt đầu miss và đọc **v1**; tạm dừng R **trước lệnh SET**.
3. W commit **v2**, thực hiện D1 và lên lịch D2.
4. Cho R SET v1 **trước D2**. Xác minh cache có thể tạm chứa v1.
5. Cho D2 chạy. Xác minh key bị xóa.
6. Lần đọc tiếp theo phải tải v2 từ nguồn mới trong giả định nguồn đọc nhất quán.

### Kịch bản B: phản ví dụ R SET sau D2

1. R đọc v1 rồi tạm dừng trước SET.
2. W commit v2; cho D1 rồi D2 hoàn tất.
3. **Sau D2**, thả R để SET v1.
4. Đọc cache và xác nhận **có thể HIT v1**.

Nếu kịch bản B tạo ra v1, đó không phải lỗi triển khai test: nó xác nhận giới hạn của double delete. Không nên chỉnh test thành “chỉ cần ngủ lâu hơn” rồi kết luận đã có nhất quán mạnh.

### Kịch bản C: read replica chậm và nhiều lần ghi

- Primary đã v2, nhưng replica còn v1 sau D2; yêu cầu đọc trên replica và populate cache để kiểm tra khả năng stale resurrection.
- W1 commit v2 rồi W2 commit v3 khi D2(W1) còn pending; kiểm tra D2(W1) có thể xóa cache v3 và tạo thêm miss.
- Tắt worker sau D1, khởi động lại và xác minh outbox/job bền thực thi D2 hoặc báo rõ tác vụ lỗi.
- Nếu có Caffeine L1 + Redis L2, chủ động giữ v1 ở L1 node B rồi chỉ xóa Redis; xác minh endpoint ở B có thể vẫn thấy v1.

Các phép kiểm thử race nên kiểm tra **kết quả nhìn thấy bởi bên gọi**, nội dung từng tầng và các sự kiện DEL/SET, không chỉ một flag “task đã chạy”.

## 15. Quan sát được gì trong production?

Một hệ thống áp dụng double delete cần bằng chứng rằng nó **giảm lỗi cũ với chi phí chấp nhận được**. Không nên chỉ đếm số lệnh DEL.

| Nhóm số liệu | Chỉ số nên theo dõi | Câu hỏi |
| --- | --- | --- |
| Invalidation | Tỷ lệ thành công D1/D2, retry, job quá hạn, outbox lag | Hai lần xóa có thật sự chạy đúng trên các tầng? |
| Thời gian | Delay cấu hình, delay hiệu lực, thời gian từ DB commit tới D1 và D2 | Cửa sổ nhìn thấy dữ liệu cũ có thể dài tới đâu? |
| Read loader | p95, p99 và tail của thời gian từ cache miss đến SET | Có loader nào vẫn SET sau D2? |
| Độ mới | Version trong response/cache, stale-read count, tuổi bản sao | Người dùng còn thấy v1 sau khi DB đã v2 không? |
| Tải cache | Hit/miss, DEL/SET mỗi giây, eviction, số key nóng bị xóa lại | D2 có tạo churn quá mức? |
| Tải nguồn | DB/API source QPS, latency, connection pool, timeout | Miss do D2 có làm nguồn quá tải? |
| Phân tán | Invalidation lag từng L1/L2/node/vùng, replica lag | Vùng hoặc tầng nào còn trả bản sao cũ? |

Khuyến nghị gắn **version** của dữ liệu vào bản ghi phục vụ quan sát khi có thể, nhưng không đưa token, thông tin khách hàng hoặc toàn bộ dữ liệu nhạy cảm vào log và nhãn metric. Các metric có cardinality cao nên được tổng hợp theo cache name, loại kết quả và nhóm đường đọc.

### Đọc đúng dấu hiệu cải thiện

Ví dụ hệ thống trước đây có những lần stale cache tồn tại tới khi TTL 120 giây hết hạn. Sau khi thêm D2 ở 500 ms, nhiều lần stale cache chỉ còn tồn tại vài trăm mili giây. Đây là **cải thiện quan sát được**, nếu đo trên cùng loại workload và không phát sinh lỗi mới.

Nhưng chỉ số “99% lần ghi không thấy stale sau 500 ms” **không đồng nghĩa** bảo đảm mọi lần ghi đều đúng trong 500 ms. Phần 1% còn lại có thể chứa yêu cầu quan trọng hoặc có độ trễ hàng giây; đánh giá phải dựa trên mức độ cũ cho phép và hậu quả nghiệp vụ.

## 16. Khi nào dùng, khi nào cần thay thế?

| Bối cảnh | Cách tiếp cận nên cân nhắc |
| --- | --- |
| Dữ liệu tham khảo, ít cập nhật, chấp nhận nhất quán cuối cùng | Cache-aside + invalidation sau commit + TTL; cân nhắc D2 khi đo được race nạp lại |
| Nhiều key nóng và cập nhật liên tục | Cân nhắc versioning/generation, tránh nhiều D2 chồng nhau; đo churn và nguồn QPS |
| Hệ thống có read replica lag đáng kể | Kiểm soát nguồn đọc khi refresh, version/LSN, quan sát replication lag |
| Nhiều node dùng Caffeine L1 và Redis L2 | Thiết kế invalidation cho từng tầng hoặc giảm số tầng khi độ mới là ưu tiên |
| Không được phép mất thông điệp vô hiệu hóa | Transactional outbox/queue bền, retry và giám sát |
| Cần read-your-writes | Chỉ dẫn đọc từ nguồn đủ mới, phiên bản tối thiểu hoặc đường đọc đặc biệt sau ghi |
| Cần quyết định mạnh về tiền, tồn kho hoặc quyền | Kiểm tra/ghi ở nguồn có thẩm quyền theo giao dịch hoặc cơ chế đồng bộ phù hợp |
| Chỉ một key rất nóng miss hàng loạt | Single-flight/khóa/refresh-ahead để chống stampede; D2 không giải quyết nạp trùng |

Đặc biệt, **versioned keys hoặc generation fencing** có thể mạnh hơn xóa bù nếu thiết kế đúng:

1. Nguồn chuẩn ghi **version tăng đơn điệu** cho mỗi lần thay đổi.
2. Bên đọc gắn phiên bản vào dữ liệu hoặc cache key, tránh một loader cũ ghi đè lên phiên bản mới được công nhận.
3. Đường invalidation và đường nạp cache kiểm tra thế hệ/phiên bản bằng thao tác đủ nguyên tử, có nguồn thế hệ đáng tin cậy.
4. Vẫn xác định TTL, eviction, xử lý lỗi và cách dọn các key cũ để không làm phình dung lượng.

Không phải hệ thống nào cũng cần độ phức tạp này. Nếu chỉ cần giảm tải cho danh mục ít thay đổi, TTL và invalidation đúng thứ tự có thể là lựa chọn đơn giản, dễ đo và vận hành hơn.

## 17. Tình huống thiết kế: cập nhật giá trong dịch vụ nhiều instance

Giả sử hệ thống bán hàng có **4 instance Spring Boot**, **Caffeine L1** tại từng JVM và **Redis L2** dùng chung. Product API có p99 cache-miss load khoảng **180 ms** khi bình thường, nhưng lúc tải cao có các lượt trên **1 giây**. Giao dịch cập nhật giá thành v2 commit trên primary; read replica đôi lúc chậm theo primary.

Đội kỹ thuật đề xuất **DEL Redis ngay sau commit**, thêm **DEL sau 300 ms**. Đánh giá trước khi áp dụng:

1. **Race còn sót:** loader trên 1 giây có thể SET v1 sau D2; replica còn v1 tại 300 ms cũng có thể tạo lượt đọc cũ mới.
2. **Scope chưa đủ:** hai lần DEL Redis không xóa Caffeine của bốn instance; request có thể HIT v1 trong L1.
3. **Đường ghi:** cần xác định các key \`product:t7:42\`, danh sách có giá hiển thị và dữ liệu tổng hợp khác có chịu ảnh hưởng không.
4. **Độ tin cậy:** nếu scheduler chỉ trong JVM, deploy/restart có thể làm mất D2; cần job bền nếu lỗi đó không chấp nhận được.
5. **Tải vận hành:** hai lần xóa mỗi cập nhật làm tăng miss; nhiều lần cập nhật liên tiếp có thể xóa dữ liệu v2/v3 mới được nạp.
6. **Đúng nghiệp vụ:** giá được hiển thị có thể là giá tham khảo; giá chốt đơn phải được xác nhận tại nguồn có thẩm quyền khi giao dịch thực hiện.

Nếu vẫn thử D2, hãy triển khai thí điểm với **metric version, stale-read count và p99**; kiểm thử kịch bản loader chậm vượt 300 ms. Đồng thời cân nhắc cải thiện trực tiếp nguồn đọc, invalidation L1, kiểm soát generation và phương án đọc primary cho các endpoint có yêu cầu độ mới cao. Không nên coi con số 300 ms là cam kết nhất quán.

### Một hợp đồng thiết kế tối thiểu

~~~yaml
# Minh họa thông số kiến trúc, không phải cấu hình Spring chạy trực tiếp
cache: product-by-id
sourceOfTruth: primary-product-database
keyDimensions: [tenantId, productId, schemaVersion]
consistency: eventual-with-explicit-staleness-budget
writeOrder: source-commit-then-invalidate
invalidation:
  firstDelete: after-commit
  secondDelete: scheduled-retryable
  delayMillis: 300
  scope: [redis-L2, all-relevant-caffeine-L1]
  derivedKeys: explicitly-enumerated
  delivery: durable-outbox-and-retry-if-required
readPolicy:
  loaderSource: freshness-aware
  staleReadAllowed: business-dependent
  ttlSeconds: 120
observe: [stale-read-rate, cache-load-tail, invalidation-lag, source-qps]
~~~

**Cấu hình trên chỉ là mô tả để rà soát thiết kế.** Nếu nghiệp vụ có yêu cầu mạnh hơn, cần xác định rõ một cơ chế bảo đảm khác; \`delayMillis\` không phải bằng chứng rằng hệ thống không bao giờ trả dữ liệu cũ quá 300 ms.

## 18. Câu hỏi tự kiểm tra và nguyên tắc ghi nhớ

1. Tại sao “COMMIT DB → DEL cache” vẫn có thể kết thúc bằng một cache chứa bản sao cũ?
2. Trong thứ tự **D1 → COMMIT → D2**, yêu cầu đọc mới nào có thể khiến v1 được nạp lại?
3. Nếu một reader có thể bị GC pause 2 giây, D2 sau 500 ms có dọn chắc được bản sao reader sẽ SET không?
4. Tại sao tăng Δ lên 5 giây có thể tạo thêm miss mà vẫn không bảo đảm mọi GET luôn mới?
5. Vì sao read replica lag làm một yêu cầu bắt đầu **sau** commit vẫn có thể nạp giá trị cũ?
6. Khi có Caffeine L1 + Redis L2, cần quan sát hoặc xóa những bản sao nào?
7. Một worker chết ngay sau D1 sẽ làm gì với D2 nếu dùng scheduler trong bộ nhớ? Outbox giải quyết được phần nào?
8. D2 của W1 xóa phiên bản v3 mới nạp sau W2: đây là lỗi đúng đắn hay chi phí hiệu năng? Khi nào nó gây nguy cơ khác?
9. Nếu không thể chấp nhận stale read sau khi thu hồi quyền, tại sao D2 + TTL chưa đủ và điểm đọc cần thay đổi thế nào?
10. Hãy thiết kế một bài kiểm thử cho R đọc v1 **trước** commit nhưng SET v1 **sau** cả D1 và D2.

**Xóa cache hai lần có trì hoãn là một biện pháp giảm thiểu race, không phải giao thức bảo đảm nhất quán.** Nó có thể dọn bản sao cũ nạp lại **giữa** hai lần xóa, nhưng không ngăn bản sao cũ được nạp **sau** lần xóa cuối, không xử lý được mọi lỗi giao nhận sự kiện, replica lag hay cache nhiều tầng, và có thể tăng tải nguồn vì xóa cả dữ liệu mới.

Trong thực hành **DATA_CACHING**, hãy bắt đầu từ việc xác định nguồn chuẩn, ranh giới giao dịch và mức độ cũ mà nghiệp vụ chấp nhận; sau đó mới quyết định có dùng double delete, TTL, outbox, versioning, single-flight, Redis, Caffeine và Spring Cache ra sao. Một thiết kế đúng cần được chứng minh bằng **timeline cạnh tranh, kiểm thử điều phối race và số liệu vận hành**, thay vì dựa trên một khoảng delay “có vẻ đủ dài”.
