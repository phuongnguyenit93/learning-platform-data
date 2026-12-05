# Chọn TTL từ yêu cầu nghiệp vụ và tần suất thay đổi

## 1. Đặt vấn đề: TTL không phải con số chọn theo cảm tính

Trong chương **TTL và hết hạn** của module **DATA_CACHING**, một quyết định ảnh hưởng trực tiếp đến cả hiệu năng lẫn tính đúng đắn là thời gian sống của bản sao cache, thường gọi là **TTL (time to live)**. TTL quá ngắn khiến dữ liệu thường xuyên phải nạp lại, làm tăng độ trễ và tải nguồn. TTL quá dài có thể phục vụ dữ liệu đã lỗi thời sau khi nghiệp vụ thay đổi, đồng thời chiếm nhiều dung lượng.

Giả sử API sản phẩm có hai loại dữ liệu:

- **Mô tả sản phẩm** chỉ thay đổi vài lần mỗi tháng và cho phép người dùng nhìn thấy bản cũ trong vài phút.
- **Giá đang áp dụng** có thể đổi đúng thời điểm bắt đầu khuyến mãi và phải đúng khi xác nhận đơn hàng.

Đặt TTL 30 phút cho cả hai chỉ vì “catalog ít thay đổi” sẽ không đáp ứng yêu cầu về giá. Ngược lại, đặt TTL 1 giây cho mô tả có thể khiến database nhận hàng nghìn truy vấn không cần thiết.

Mục tiêu xuyên suốt của DATA_CACHING là **giảm độ trễ và tải nguồn dữ liệu nhưng kiểm soát tính đúng đắn, độ mới và dung lượng**, đồng thời vận dụng cache key, eviction, invalidation, chống cache stampede, Caffeine, Redis, Spring Cache và đo lường vận hành. **TTL phải là một phần của hợp đồng dữ liệu**, không chỉ là cấu hình kỹ thuật.

Sau bài học này, bạn có thể:

1. Phân biệt TTL, expiration, eviction, refresh, invalidation và tuổi thực tế của dữ liệu.
2. Chuyển yêu cầu nghiệp vụ thành **ngân sách độ cũ (staleness budget)** có thể kiểm chứng.
3. Đo tần suất thay đổi và lượt đọc **theo key hoặc nhóm key**, thay vì suy luận từ trung bình toàn hệ thống.
4. Chọn TTL ban đầu có căn cứ, nêu rõ giả định và điều chỉnh theo dữ liệu vận hành.
5. Phân bổ TTL cho Caffeine, Redis, Spring Cache hoặc CDN mà không vô tình gia hạn tuổi dữ liệu qua nhiều tầng.
6. Kết hợp TTL với invalidation, version, refresh và giới hạn tải khi có sự kiện cập nhật hoặc cache miss đồng thời.

## 2. TTL thực sự giới hạn điều gì?

### 2.1. Phân biệt sáu khái niệm

| Khái niệm | Ý nghĩa | Có bảo đảm dữ liệu đúng với nguồn chân lý? |
| --- | --- | --- |
| **TTL** | Khoảng thời gian bản sao được coi là hợp lệ theo chính sách cache, thường tính từ thời điểm ghi hoặc nạp | Không |
| **Expiration** | Entry hết điều kiện được dùng vì thời gian; một cache có thể dọn vật lý muộn hơn thời điểm hết hạn | Không |
| **Eviction** | Entry bị loại vì giới hạn bộ nhớ hoặc chính sách lựa chọn mục; có thể xảy ra trước TTL | Không |
| **Invalidation** | Chủ động làm mất hiệu lực bản sao khi biết nguồn chân lý đã đổi | Có thể rút ngắn thời gian stale, nhưng vẫn cần xử lý race và event trễ |
| **Refresh** | Nạp lại hoặc thay thế bản sao, chủ động hay sau một lần truy cập | Chỉ đúng khi nguồn đọc và thời điểm publish bảo đảm |
| **Độ cũ thực tế (data age)** | Thời gian kể từ khi phiên bản dữ liệu được quan sát/tạo tại nguồn đến lúc bản đó được trả | Cần đo riêng, không suy từ TTL một cách máy móc |

Ví dụ, cache chứa giá 100.000 VND được nạp lúc 10:00, TTL 5 phút. Giá nguồn đổi thành 90.000 VND lúc 10:01. Từ 10:01 cho đến khi bản cũ không còn được phục vụ, cache có thể trả giá 100.000 VND dù entry vẫn chưa hết TTL. **TTL 5 phút không có nghĩa giá chỉ có thể cũ 0 phút.**

### 2.2. Dòng thời gian: TTL và sự kiện cập nhật

~~~mermaid
sequenceDiagram
    participant C as Cache
    participant D as Database
    participant U as Người dùng
    Note over C,D: 10:00: nạp giá 100.000, TTL=300s
    C->>D: Đọc giá
    D-->>C: 100.000
    Note over D: 10:01: DB commit giá 90.000
    U->>C: Đọc lúc 10:02
    C-->>U: 100.000 (còn hạn nhưng stale)
    Note over C: 10:05: bản cũ hết TTL
    U->>C: Đọc lúc 10:06
    C->>D: Miss, nạp lại
    D-->>C: 90.000
    C-->>U: 90.000
~~~

Biểu đồ giả định một lớp cache, nguồn đọc nhất quán và không có sự kiện invalidation. Nếu có CDN, Redis và Caffeine xếp tầng, dữ liệu cũ có thể được nạp tiếp từ tầng sau ngay trước lúc tầng đó hết hạn. Khi ấy **tuổi bản sao so với lần đọc nguồn đầu tiên có thể dài hơn TTL của từng tầng**.

### 2.3. Hard TTL và điều kiện làm mới

- **Expire-after-write:** hết hạn sau một khoảng kể từ lần ghi, thay thế hoặc nạp giá trị theo semantics của provider. Các lần đọc không kéo dài khoảng này.
- **Expire-after-access / sliding TTL:** thời hạn được gia hạn theo hoạt động đọc/ghi theo semantics của provider. Một key luôn được truy cập có thể tồn tại rất lâu nếu không bị invalidation hoặc eviction. Không thích hợp để tự nó bảo đảm giới hạn tuổi dữ liệu.
- **Refresh-after-write:** sau khoảng thời gian, entry có thể **đủ điều kiện** được nạp lại; điều này không nhất thiết tương đương expiration. Có hệ thống vẫn cho phép đọc bản cũ trong lúc refresh.
- **Absolute expiration:** thời điểm không được phép trả bản sao kể từ mốc đáng tin cậy, ví dụ `sourceReadAt + freshnessBudget`; cần mang metadata đó qua các tầng.
- **Soft TTL và hard TTL:** một thiết kế có thể bắt đầu làm mới ở mốc mềm và bắt buộc bỏ bản cũ ở mốc cứng. Chỉ dùng khi cả luồng tải lại và hành vi khi thất bại được xác định rõ.

Với dữ liệu có giới hạn stale nghiêm ngặt, luôn hỏi: **TTL bắt đầu tính từ lúc nào, ai có thể gia hạn nó, có lớp khác giữ bản cũ không, và điều gì xảy ra khi nguồn không sẵn sàng?**

## 3. Bắt đầu từ hợp đồng độ mới của nghiệp vụ

Trước khi đo tần suất thay đổi, phải mô tả “độ mới cần thiết” dưới dạng kiểm tra được. Một câu như “dữ liệu nên khá mới” không đủ để cấu hình.

### 3.1. Bốn câu hỏi nghiệp vụ

1. **Điểm dùng dữ liệu là gì?** Chỉ hiển thị thông tin tham khảo, điều hướng tìm kiếm, hay xác nhận giao dịch?
2. **Nếu người dùng thấy bản cũ, hậu quả ra sao?** Thông tin giao diện lỗi thời, lệch báo cáo, từ chối đơn hàng, định giá sai hoặc vượt hạn mức?
3. **Được phép cũ tối đa bao lâu và ở phân vị nào?** Ví dụ “95% lượt xem cập nhật trong 30 giây” khác hoàn toàn “không request nào được dùng dữ liệu cũ quá 30 giây”.
4. **Có sự kiện nào buộc cập nhật ngay?** Thu hồi quyền, đổi giá ở thời điểm hiệu lực, sửa chính sách bảo mật, hoặc cập nhật tồn kho?

### 3.2. Ví dụ hợp đồng freshness

| Nhóm dữ liệu | Điểm sử dụng | Yêu cầu minh họa | Hệ quả với TTL |
| --- | --- | --- | --- |
| Ảnh/JS/CSS có content hash | Trình bày giao diện | Nội dung bất biến theo URL | Có thể cache rất lâu và đổi URL khi phát hành |
| Mô tả sản phẩm | Hiển thị catalog | Chấp nhận bản cũ trong khoảng 5 phút | TTL có thể tính bằng phút; evict sớm nếu có event đáng tin |
| Danh mục vùng/loại sản phẩm | Tra cứu tham chiếu | Thay đổi ít, cần đồng bộ theo lần publish | Versioned key hoặc event; TTL dài làm cơ chế dự phòng |
| Giá hiển thị | Xem sản phẩm | Có thể chấp nhận trễ ngắn theo hợp đồng | TTL ngắn và invalidation khi publish giá |
| Giá khi chốt đơn | Giao dịch | Phải dùng giá hợp lệ tại thời điểm xác nhận | Đối chiếu nguồn chân lý/phiên bản giao dịch, không chỉ dựa TTL |
| Quyền truy cập bị thu hồi | Bảo mật | Không chấp nhận người đã bị thu hồi tiếp tục được cấp quyền | Thiết kế kiểm tra quyền nhất quán; TTL một mình thường không đủ |
| Số liệu thống kê dashboard | Quan sát | Cho phép trễ 10–15 phút nếu ghi rõ | TTL dài hơn; có thể refresh theo batch |

**Phân biệt hai chặng:** cùng một sản phẩm có thể dùng giá cache để **hiển thị** nhưng phải kiểm tra lại khi **tính tiền**. Vì yêu cầu khác nhau, chính sách TTL và đường đọc cũng có thể khác nhau.

### 3.3. Bản cam kết nên ghi thành hồ sơ

Ví dụ cho một cache:

~~~yaml
dataClass: product-description
sourceOfTruth: catalog-db
readUse: display-only
freshnessBudget: 300s
changeSignal: product-updated-event
onInvalidationFailure: expire-by-ttl
onCacheMiss: read-db-with-timeout
onSourceFailure: return-error-or-approved-fallback
owners: catalog-team
~~~

Đây là mẫu mô tả **khái niệm**, không phải cấu hình Spring/Redis dùng trực tiếp. Giá trị quan trọng là nhóm nghiệp vụ và kỹ thuật cùng biết **độ cũ tối đa được phép**, đường cập nhật và hành vi khi hỏng.

## 4. Đo tần suất thay đổi: dữ liệu cập nhật khi nào và theo key nào?

Một lần cập nhật bảng có thể tác động một tập con nhỏ của key. Không nên tính “catalog cập nhật 10.000 lần mỗi ngày” rồi kết luận mọi sản phẩm thay đổi liên tục.

### 4.1. Thu thập tín hiệu thay đổi có nghĩa nghiệp vụ

- **Per-key update frequency:** mỗi sản phẩm, cấu hình, tenant, tài khoản hoặc nhóm giá thay đổi bao lần trong khoảng quan sát?
- **Time-between-changes:** phân bố thời gian giữa các lần thay đổi, đặc biệt p10/p50/p90 và khoảng ngắn nhất của nhóm key nóng.
- **Magnitude và tác động:** thay đổi mô tả có thể ít nghiêm trọng hơn đổi giá/thu hồi quyền.
- **Thời điểm có quy luật:** giá đổi lúc mở bán, báo cáo kết sổ mỗi giờ, catalog nhập hàng theo batch.
- **Độ trễ của chuỗi cập nhật:** thời điểm commit DB → sự kiện phát → consumer xử lý → mọi cache cần thiết được evict/refresh.
- **Khả năng truy hồi phiên bản:** có `revision`, `updatedAt`, event sequence hoặc event id để đối chiếu khi dữ liệu thay đổi?

Một key lâu không đổi vẫn có thể đột ngột đổi trong chiến dịch. Vì vậy cần đo trên **mùa vụ, khung giờ cao điểm và các sự kiện bất thường**, không lấy trung bình tuần trước làm chuẩn duy nhất.

### 4.2. Tần suất đọc cũng quan trọng

TTL ảnh hưởng khác nhau với hai key:

- Key A được truy cập **100 lần/giây**: TTL 60 giây có thể tránh rất nhiều lần đọc nguồn, nhưng một miss có thể kéo theo hàng trăm request cùng chờ.
- Key B được truy cập **một lần mỗi giờ**: TTL 60 giây thường hết hạn trước request kế tiếp, khiến cache ít hit; preloading có thể còn lãng phí.

Do đó phải so sánh **đọc/ghi theo key**, không chỉ chọn TTL bằng cách nhìn tần suất thay đổi. Các giá trị key có cardinality lớn hoặc chứa dữ liệu riêng tư cần được thu thập metrics theo nhóm mà không đưa giá trị nhạy cảm vào label.

### 4.3. Khi nguồn không có sự kiện cập nhật

Nếu không thể nhận update event, TTL trở thành một cơ chế giới hạn việc tái sử dụng bản sao mà ta chưa biết đã cũ hay chưa. Lúc ấy nên:

1. Phân nhóm dữ liệu theo tốc độ thay đổi và mức rủi ro.
2. Ước lượng khoảng thời gian giữa các lần thay đổi bằng lịch sử hoặc các mẫu đối chiếu.
3. Chọn TTL nhỏ hơn **ngân sách độ mới** có biên an toàn cho độ trễ nguồn, mạng và các tầng.
4. Theo dõi stale read bằng cách lấy mẫu so sánh với nguồn chân lý và điều chỉnh.

Một TTL tính từ phân bố cập nhật chỉ cho **xác suất** gặp bản cũ, không bảo đảm đúng tại mọi thời điểm.

## 5. Từ ngân sách độ mới đến TTL ban đầu

### 5.1. Ưu tiên giới hạn nghiệp vụ trước

Giả sử hợp đồng cho phép dữ liệu hiển thị cũ tối đa **120 giây** sau khi nguồn thay đổi. Một tầng cache đọc trực tiếp nguồn, không refresh bằng bản cũ, có thể chọn TTL không vượt 120 giây (thường để biên an toàn). Tuy vậy giả định này phải được kiểm tra: replication lag, giao dịch, truyền event, clock skew và các lớp cache khác có thể ảnh hưởng tuổi dữ liệu.

Khi có nhiều tầng, **không được** đặt mỗi tầng TTL 120 giây rồi mặc nhiên cho rằng tổng độ cũ tối đa cũng là 120 giây. Tầng gần người dùng có thể nạp bản đã gần hết hạn từ tầng phía sau và lại cấp TTL mới.

Một cách tính thiết kế:

~~~text
freshness budget
  >= age already accumulated upstream
   + age permitted in current cache
   + safety allowance for propagation/measurement
~~~

Đây là **ngân sách phân bổ**, không phải đẳng thức chung cho mọi cache. Nếu không xác định được `age already accumulated upstream`, không thể chứng minh tổng độ mới bằng cách nhìn từng TTL độc lập.

### 5.2. Chọn từ ba ràng buộc

| Ràng buộc | Điều kiện | Ảnh hưởng lên TTL |
| --- | --- | --- |
| **Correctness/freshness** | Dữ liệu được phép cũ bao lâu, có sự kiện đổi bắt buộc biết ngay không | Đặt **giới hạn trên** hoặc buộc dùng invalidation/version/source check |
| **Hiệu năng/tải nguồn** | Miss đắt thế nào, key được đọc thường xuyên không, nguồn chịu QPS bao nhiêu | Khuyến khích TTL dài hơn khi vẫn giữ freshness |
| **Dung lượng/vận hành** | Số key, kích thước value, eviction, số tầng cache, chi phí refresh | Giới hạn số mục giữ lại và thời gian hữu ích |

TTL được chọn trong vùng **vừa đạt yêu cầu nghiệp vụ vừa có lợi ích đo được**. Nếu không có vùng giao nhau (ví dụ yêu cầu dữ liệu đúng ngay sau commit nhưng nguồn không chịu được mọi lượt đọc), không thể giải quyết bằng một con số TTL. Cần kiến trúc cập nhật, event, version, hoặc xác thực lại tại điểm quyết định.

### 5.3. Ví dụ chọn TTL sơ bộ

Giả sử hồ sơ cho biết:

- Mô tả một sản phẩm nóng thay đổi trung bình hai lần/ngày.
- Request hiển thị cho phép bản cũ tối đa 3 phút; sau sự kiện cập nhật cần làm mới càng sớm càng tốt.
- Ứng dụng có invalidation sau commit nhưng event đôi khi chậm vài giây.
- Nguồn chịu được miss từ một tập key nóng khi TTL nằm trong khoảng vài chục giây.

Có thể thử TTL **60–120 giây** với evict theo event, rồi đo các chỉ số stale và QPS. **60–120 giây là giả thuyết thử nghiệm trong tình huống này**, không phải quy tắc “thay đổi hai lần/ngày thì TTL một phút”.

Nếu giá chỉ thay đổi mỗi tháng nhưng có thể đổi đột ngột lúc 00:00 và phải phản ánh ngay để chốt đơn, TTL rất dài vẫn không đạt hợp đồng tại thời điểm đổi giá. Tần suất thay đổi thấp không cho phép bỏ qua **độ nghiêm trọng và thời điểm của thay đổi**.

## 6. Một mô hình xác suất để hiểu rủi ro stale

Mô hình toán học có ích khi cần so sánh chính sách trước khi chạy tải. Giả sử một key thay đổi độc lập theo quá trình Poisson với tốc độ trung bình `λ` lần/giây. Đây là **giả định minh họa**, thường không phù hợp với lịch đổi giá cố định, cập nhật theo batch, sự kiện quảng cáo hoặc thay đổi có tương quan.

Nếu snapshot được đọc từ nguồn ở thời điểm 0 và đã tồn tại `a` giây, xác suất **nguồn đã đổi ít nhất một lần** trong khoảng đó là:

\[
P(\text{đã có thay đổi trong }a)=1-e^{-\lambda a}
\]

Nếu trung bình một key đổi một lần mỗi 30 phút, `λ = 1 / 1800` giây⁻¹:

| Tuổi snapshot `a` | Xác suất nguồn đã đổi ít nhất một lần (theo mô hình) |
| ---: | ---: |
| 30 giây | Khoảng 1,65% |
| 60 giây | Khoảng 3,28% |
| 300 giây | Khoảng 15,35% |
| 900 giây | Khoảng 39,35% |

Tính minh họa với `a=300` giây:

\[
1-e^{-300/1800}\approx 0{,}1535=15{,}35\%
\]

**Không diễn giải sai:** xác suất trên là khả năng có **ít nhất một thay đổi nguồn** kể từ lúc nạp, **không trực tiếp bằng tỷ lệ response stale**. Để ước lượng tỷ lệ response stale cần thêm phân bố tuổi bản sao tại thời điểm request, lưu lượng đọc, các lần refresh và invalidation; nguồn có thể thay đổi rồi quay lại giá trị cũ.

Mô hình giúp thấy rủi ro tăng theo cả TTL và tốc độ thay đổi, nhưng **không chứng minh** hệ thống đáp ứng giới hạn freshness cứng. Khi nghiệp vụ có sự kiện thay đổi theo lịch, hãy mô phỏng trực tiếp kịch bản đó thay vì dùng Poisson.

### 6.1. Nếu lấy mẫu tuổi bản sao đồng đều trong một TTL

Chỉ trong một mô hình bổ sung, giả sử tuổi bản sao `a` được lấy mẫu đồng đều trên `[0,T]`, xác suất trung bình đã có thay đổi là:

\[
P_{\text{change,avg}}=1-\frac{1-e^{-\lambda T}}{\lambda T}
\]

Công thức này có giá trị để **so sánh định tính** các TTL dưới những giả định cụ thể; thực tế tuổi snapshot ở các request không nhất thiết phân bố đều. Không dùng nó như một báo cáo “tỷ lệ stale production” khi chưa kiểm định giả định bằng số liệu.

## 7. Tần suất đọc quyết định cache hit và tải nguồn như thế nào?

Giả sử một key được request theo Poisson với tốc độ `r` lượt/giây, mỗi lần miss nạp lại vào cache; TTL `T` giây theo **expire-after-write**, không eviction, không refresh nền, load rất nhanh so với `T`, một loader mỗi miss và các request độc lập. Khi đó:

- Mỗi chu kỳ bắt đầu bằng một lần load, tồn tại `T` giây, rồi chờ trung bình `1/r` giây để có request tiếp theo gây miss.
- Số lần load trung bình mỗi giây xấp xỉ:

\[
\text{source loads/s}\approx\frac{r}{1+rT}
\]

- Tỷ lệ cache hit xấp xỉ:

\[
\text{hit ratio}\approx\frac{rT}{1+rT}
\]

Ví dụ với một key:

| Tốc độ đọc `r` | TTL `T` | Hit ratio mô hình | Nạp nguồn/giây mô hình |
| --- | ---: | ---: | ---: |
| 10 request/giây | 60 giây | Khoảng 99,83% | Khoảng 0,0166 |
| 0,01 request/giây | 60 giây | 37,5% | 0,00625 |
| 0,01 request/giây | 300 giây | 75% | 0,0025 |

Đối với key nóng, tăng TTL có thể giảm rất nhiều lần load từ nguồn, nhưng tăng TTL quá mức có thể vi phạm freshness budget. Đối với key hiếm, TTL dài hơn nhiều cũng chưa chắc đáng giữ vì chi phí bộ nhớ của hàng triệu key và eviction.

**Không lấy các công thức này làm cấu hình sản xuất trực tiếp.** Hệ thống thật có phân bố traffic theo giờ, nhiều instance, cache nhiều tầng, bất đồng bộ, network timeout, hot-key burst, negative caching và refresh. Hãy đo QPS nguồn, p95/p99, tỷ lệ hit/miss và memory thật.

## 8. Phân nhóm TTL theo vòng đời nghiệp vụ

Không nhất thiết có một TTL chung cho cả ứng dụng. Một policy dễ quản lý thường gắn với **nhóm dữ liệu có cùng hợp đồng**, thay vì cố tính TTL riêng cho từng request không có lý do rõ ràng.

| Nhóm | TTL khởi điểm để **thử nghiệm**, không phải chuẩn chung | Điều kiện kèm theo |
| --- | --- | --- |
| Static asset có content hash | Giờ đến nhiều tháng tùy chính sách HTTP/CDN | URL bất biến; phát hành URL mới khi nội dung đổi |
| Danh mục tham chiếu, ít đổi | Phút đến giờ | Invalidation hoặc version khi publish; chú ý rollback |
| Mô tả sản phẩm | Vài chục giây đến vài phút | Đo tần suất sửa và freshness budget |
| Giá hiển thị | Giây đến vài chục giây, nếu nghiệp vụ cho phép | Sự kiện cập nhật giá và phân vùng cache theo scope |
| Kết quả tìm kiếm | Giây đến phút tùy biến động và tổ hợp query | Chuẩn hóa key, giới hạn cardinality, nhớ sort/filter/tenant |
| Trang dashboard tổng hợp | Chục giây đến nhiều phút | Hiển thị thời điểm “last updated”, có thể precompute/refresh |
| Không tìm thấy (negative cache) | Thường rất ngắn | Không cache timeout/5xx hoặc “không có quyền” như “không tồn tại” |
| Quản lý quyền, số dư, tồn kho tại điểm ra quyết định | Có thể **không dùng cache** | Transaction/version/source check; TTL không tự bảo đảm tính đúng |

Những khoảng trên chỉ có ý nghĩa khi gắn với **yêu cầu cụ thể**. Ví dụ “giá hiển thị TTL 30 giây” không kéo theo “giá xác nhận đơn hàng TTL 30 giây”. Bất cứ thay đổi nào có hậu quả nghiêm trọng cần điểm kiểm tra chính xác hơn TTL.

### 8.1. TTL theo từng key khi độ biến động không đồng đều

Trong cùng catalog, nhóm “sản phẩm giảm giá theo phút” và nhóm “linh kiện lưu kho một năm” có thể cần policy khác nhau. Có thể dùng:

- **Một số cache/namespace theo lớp dữ liệu**, mỗi nơi có TTL cố định dễ hiểu.
- **TTL tùy key** theo policy và metadata được kiểm chứng; phải bảo đảm giới hạn trên và tránh để mọi caller tùy ý chọn TTL.
- **TTL theo revision/version** kết hợp invalidation sau sự kiện publish.
- **TTL theo khung hiệu lực**: nếu giá có thời điểm kết thúc lúc 12:00, không được cache bản giá đó vượt qua 12:00 dù default TTL còn dài.

Không dựa vào `updatedAt` tự khai báo của client để cấp TTL dài hơn. Thời điểm, version và nguồn của metadata phải đáng tin cậy.

## 9. TTL trong hệ nhiều tầng: Caffeine, Redis và HTTP/CDN

### 9.1. Hai tầng không có cùng đồng hồ freshness

Ví dụ:

~~~text
Client -> API
       -> Caffeine L1: expireAfterWrite = 15s
       -> Redis L2: key TTL = 120s
       -> Database (nguồn chân lý)
~~~

Giả sử Redis nạp bản từ database lúc 10:00:00. Nếu Caffeine miss lúc 10:01:59 và nạp bản cũ từ Redis ngay trước khi Redis hết hạn, L1 có thể tiếp tục phục vụ bản cũ tới khoảng 10:02:14. **Bản gốc lúc này đã tồn tại khoảng 134 giây**, dài hơn TTL 120 giây của Redis và 15 giây của Caffeine khi xét riêng.

Với những giả định đơn giản, độ tuổi bản sao có thể cộng dồn **gần bằng tổng thời gian cho phép ở các tầng nối tiếp**. CDN, reverse proxy và client cache có thể cộng thêm thời gian nữa, đặc biệt khi cho phép stale-while-revalidate.

### 9.2. Cách bảo vệ ngân sách độ mới xuyên tầng

Một snapshot có thể mang metadata:

~~~json
{
  "schemaVersion": 4,
  "sourceRevision": 1028,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "data": {
    "productId": "123",
    "description": "Ổ SSD"
  }
}
~~~

Khi L1 nạp từ L2, nó tính **remaining TTL** dựa trên deadline đáng tin cậy:

~~~text
remaining = freshUntil - now
ttlL1 = min(configuredL1Ttl, remaining)
if remaining <= 0:
    treat as stale/miss; follow source or revalidation policy
~~~

Đừng tự cấp lại TTL 15 giây đầy đủ khi snapshot đã hết hạn tuyệt đối. Cần xử lý lệch đồng hồ, provenance của `freshUntil`, replication lag và thứ tự revision; deadline chỉ hữu ích nếu metadata là đáng tin. Một cấu trúc hỗ trợ so sánh version sẽ càng hữu ích khi có race invalidation.

### 9.3. HTTP cache là một tầng thật

Với response công khai:

~~~http
Cache-Control: public, max-age=30, s-maxage=90
ETag: "catalog-rev-1028"
Vary: Accept-Language
~~~

`max-age` và `s-maxage` điều khiển freshness cho cache HTTP (riêng tư và shared theo semantics tương ứng), còn `ETag` hỗ trợ revalidation. Một API đã đặt Redis TTL 60 giây nhưng CDN vẫn được phép giữ response theo thời hạn dài hơn có thể khiến người dùng không thấy dữ liệu mới khi Redis bị evict.

Với response chứa dữ liệu riêng, phải có chính sách phù hợp như `private` hoặc `no-store` theo yêu cầu bảo mật; chỉ thêm user ID vào Redis key **không** bảo vệ bản sao đã được cache ở CDN. Nếu response dùng `stale-while-revalidate`, thời gian phục vụ stale có thể kéo dài theo cửa sổ được cho phép; cần tính nó vào hợp đồng nghiệp vụ.

## 10. Thiết lập TTL bằng Caffeine

Caffeine là cache cục bộ trong tiến trình Java. Nó rất nhanh nhưng mỗi JVM giữ bản sao riêng, và TTL của JVM này không đồng bộ với JVM khác.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> descriptionCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats()
    .build();

ProductSnapshot value = descriptionCache.get(
    "catalog:v4:tenant:42:product:123",
    key -> loadImmutableSnapshotFromSource(key)
);
~~~

Đây là ví dụ rút gọn: `ProductSnapshot` và `loadImmutableSnapshotFromSource` là các thành phần ứng dụng cần định nghĩa. `recordStats` cung cấp hit/miss và eviction để quan sát, nhưng metrics phải được xuất ra hệ thống giám sát phù hợp.

Lưu ý:

- `expireAfterWrite(Duration)` không kéo dài TTL khi chỉ đọc. Một entry hết hạn sẽ không được dùng như hit hợp lệ; **dọn vật lý** có thể diễn ra sau đó khi Caffeine thực hiện maintenance.
- `expireAfterAccess(Duration)` mang ngữ nghĩa **sliding inactivity**, thích hợp với một số cache muốn giữ key đang hoạt động, nhưng không phải hard freshness bound của dữ liệu nguồn.
- `refreshAfterWrite(Duration)` cho phép entry đủ điều kiện refresh sau một khoảng; việc refresh thường được kích hoạt khi key được truy cập và có thể trả bản cũ trong khi làm mới. Nó **không tự định kỳ** refresh mọi key đang nằm trong cache.
- Muốn TTL thay đổi theo entry, Caffeine hỗ trợ cơ chế expiry tùy chỉnh trong một số API; phải kiểm thử semantics với loader và thời điểm cập nhật, không đơn giản ép một `expireAfterWrite` toàn cache thành policy per key.
- `maximumSize` và eviction giải quyết sức chứa. Mục bị evict trước TTL có thể dẫn tới load lại; TTL dài không bảo đảm cache luôn hit.

Nếu API dùng Caffeine làm L1 trước Redis, loader cần đọc metadata freshness từ Redis và không nạp bản đã hết hạn nghiệp vụ vào L1.

## 11. Thiết lập TTL bằng Redis

Redis là cache dùng chung qua mạng, thường dùng với các key có TTL khi dữ liệu có thể nạp lại. Ví dụ:

~~~redis
SET catalog:v4:tenant:42:product:123 "{...serialized snapshot...}" EX 120
GET catalog:v4:tenant:42:product:123
TTL catalog:v4:tenant:42:product:123
PTTL catalog:v4:tenant:42:product:123
DEL catalog:v4:tenant:42:product:123
~~~

- `EX 120` đặt hạn 120 giây cùng lệnh `SET`; có thể dùng `PX` khi cần TTL theo millisecond. Đây là TTL của **key Redis**, không phải timestamp nguồn dữ liệu.
- `TTL` trả số giây còn lại; `PTTL` trả millisecond. Với key tồn tại nhưng không có expiration, hai lệnh có thể trả `-1`; key không tồn tại trả `-2`.
- `SET key value` không có tùy chọn giữ TTL sẽ thay giá trị và **xóa hạn trước đó**. Nếu cập nhật key có thời hạn, dùng `SET ... EX/PX` hoặc một chính sách giữ/hạn mới được xác định; tránh vô tình tạo key tồn tại không hạn.
- Hết TTL là điều kiện key không còn hợp lệ; Redis có các cơ chế hết hạn khi truy cập và chủ động dọn. Không nên suy từ thời điểm sự kiện xóa vật lý để tính freshness.
- `maxmemory` và eviction policy ảnh hưởng key có thể bị loại sớm. Việc đặt TTL không tự bảo đảm RAM đủ và không thay thế sizing.

### 11.1. Jitter để tránh nhiều key hết hạn đồng loạt

Nếu 10.000 sản phẩm đều được nạp lúc deploy với TTL đúng 120 giây, nhiều key có thể miss cùng lúc. Có thể phân tán TTL:

~~~text
freshnessBudget = 120s
jitter = random integer from 0..20s
effectiveTTL = 120s - jitter   # Nằm trong [100s, 120s]
~~~

**Vì sao trừ jitter?** Nếu TTL 120 giây là **giới hạn tối đa** đã được ngân sách freshness cho phép, cộng ngẫu nhiên 20 giây có thể vi phạm giới hạn đó. Với policy chỉ có TTL mục tiêu thông thường, khoảng jitter có thể khác, nhưng phải luôn tôn trọng freshness budget và các lớp phía sau.

Jitter giảm đồng bộ thời điểm expire **giữa các key**; nó không ngăn hàng nghìn request **cùng một hot key** miss đồng thời. Với hot key cần single-flight, điều phối loader và giới hạn tải.

### 11.2. TTL Redis và độ mới nghiệp vụ

Một Redis key có `TTL=100` giây chỉ có nghĩa còn 100 giây đến hạn Redis đang giữ. Nó **không nói** giá trị ấy được lấy từ database khi nào, đã trải qua CDN/L1 nào hoặc có update event chưa. Nếu quan trọng, value cần có revision/`sourceReadAt`/`freshUntil` đáng tin cậy.

Không dùng Redis TTL làm cơ chế xác nhận số dư, quyền truy cập hay giá giao dịch khi nghiệp vụ yêu cầu nhất quán mạnh.

## 12. Spring Cache: tách thời hạn theo từng cache nghiệp vụ

Spring Cache là **abstraction**, không phải một loại kho lưu dữ liệu. TTL thực tế nằm ở provider (ví dụ Redis hoặc Caffeine) và cấu hình `CacheManager`. Hai annotation `@Cacheable` giống nhau có thể có semantics khác nhau khi đổi provider.

Ví dụ Spring Boot/Spring Data Redis:

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;

@Configuration
@EnableCaching
class CachePolicyConfiguration {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(30))
                .disableCachingNullValues();

        Map<String, RedisCacheConfiguration> policies = Map.of(
            "productDescriptions",
            defaults.entryTtl(Duration.ofMinutes(2)),
            "searchResults",
            defaults.entryTtl(Duration.ofSeconds(20)),
            "referenceCatalog",
            defaults.entryTtl(Duration.ofMinutes(30))
        );

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(policies)
            .build();
    }
}
~~~

Đây là cấu hình TTL theo **cache name** để minh họa; ứng dụng thực cần thiết lập connection, serializer/schema value, timeout, error handling và giới hạn tải. Không sử dụng serializer mặc định cho dữ liệu nhạy cảm mà chưa xác nhận tính an toàn, tương thích và định dạng vận hành.

~~~java
@Service
class CatalogQueryService {
    @Cacheable(
        cacheNames = "productDescriptions",
        key = "'v4:tenant:' + #p0 + ':product:' + #p1"
    )
    public ProductSnapshot describe(String tenantId, String productId) {
        return repository.loadDescriptionSnapshot(tenantId, productId);
    }
}
~~~

Trong ví dụ, `repository` và `ProductSnapshot` là các thành phần đã được ứng dụng định nghĩa. Khi Spring gọi method **qua proxy**, cache hit bỏ qua body method; miss mới đọc nguồn. Lời gọi trực tiếp cùng bean (*self-invocation*) thường không đi qua interceptor, vì vậy không có hành vi cache như kỳ vọng.

### 12.1. Bốn điều cần kiểm tra

1. **Provider nào đang hoạt động?** Nếu chọn CaffeineCacheManager thay RedisCacheManager, các config TTL Redis ở trên không tác động tới Caffeine.
2. **Key có đủ scope không?** Tenant, locale, segment, quyền hoặc phiên bản logic phải xuất hiện nếu ảnh hưởng kết quả; TTL ngắn không cứu được lỗi rò dữ liệu giữa người dùng.
3. **Đường ghi có invalidation sau commit không?** `@CacheEvict` là API yêu cầu xóa cache; không tự chứng minh mọi race giữa transaction và loader đã hết.
4. **Nhóm cache nào phải có TTL khác?** Giá, mô tả, kết quả tìm kiếm, bảng mã tham chiếu cần chính sách theo nghiệp vụ thay vì một giá trị toàn cục.

Nếu dùng Caffeine L1 và Redis L2, cấu hình hai cache managers không tự tạo chuỗi đọc L1 → L2; cần kiểm chứng một thành phần multi-tier thực sự phối hợp TTL, remaining age, invalidation và fallback.

## 13. TTL kết hợp invalidation và version: vì sao phải dùng cả hai?

TTL xử lý trường hợp **không biết hoặc không thể truyền mọi cập nhật**, còn invalidation xử lý khi **biết rõ dữ liệu đã thay đổi**. Version có thể giúp ngăn bản cũ được publish trở lại.

### 13.1. Race giữa loader và writer

~~~mermaid
sequenceDiagram
    participant R as Request A
    participant D as Database
    participant W as Writer B
    participant C as Cache
    R->>D: Đọc sản phẩm revision 10
    W->>D: Commit revision 11
    W->>C: DEL key (invalidation)
    D-->>R: Bản đọc revision 10
    R->>C: SET revision 10 + TTL
    Note over C: Bản cũ được đưa lại vào cache!
~~~

Nếu request A đã đọc dữ liệu cũ trước commit nhưng điền cache **sau** khi writer xóa entry, TTL mới có thể khiến bản cũ sống thêm cả một chu kỳ. Đặt TTL 5 giây chỉ giảm cửa sổ stale trong điều kiện đơn giản, không làm race biến mất.

Các chiến lược bổ sung tùy mức độ đúng đắn:

- Sau commit, phát event invalidation từ cơ chế đáng tin cậy (ví dụ transactional outbox).
- Giữ **revision** trong snapshot và áp dụng quy tắc không cho một phiên bản cũ đè phiên bản mới tại bước publish, nếu có metadata đáng tin và thao tác nguyên tử cần thiết.
- Dùng **versioned key**, khi thay đổi phiên bản, request mới không tra lại key cũ. Vẫn đặt TTL/cleanup cho các key cũ.
- Với quyết định bắt buộc chính xác, kiểm tra nguồn chân lý/transaction ngay tại điểm quyết định.

**Event-driven invalidation không tự mang bảo đảm mạnh**: event có thể trễ, lặp, mất hoặc tới sai thứ tự. Tính đúng đắn đến từ cả vòng đời transaction, version và đường đọc, không chỉ từ một lệnh `DEL`.

### 13.2. Khi dữ liệu thay đổi theo lịch

Giá khuyến mãi có hiệu lực từ 12:00 đến 12:30. Nếu nạp giá lúc 11:59 với TTL 10 phút, người dùng có thể thấy giá ngoài khung thời gian.

Cách thiết kế tốt hơn là **không để deadline cache vượt qua thời điểm hiệu lực gần nhất**:

~~~text
ttl = min(policyTTL, nextBusinessTransition - now - safetyAllowance)
~~~

Nếu `ttl <= 0`, cần làm mới hoặc chuyển phiên bản dữ liệu trước khi phục vụ. Cần xác minh nguồn thời gian, timezone, dữ liệu chuyển tiếp được publish đúng và cách đồng bộ nhiều instance. Với giao dịch đặt hàng, vẫn phải kiểm tra giá đang hiệu lực tại điểm commit nghiệp vụ.

## 14. TTL và cache stampede: hết hạn tập trung có thể phá SLO

TTL rất ngắn có thể khiến dữ liệu mới hơn nhưng khiến nhiều request **đồng thời miss**, đặc biệt với key nóng. TTL dài hơn giảm số lần miss trung bình nhưng có thể tạo một đợt lớn khi key hết hạn.

Các biện pháp:

| Rủi ro | Giải pháp phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Nhiều request cùng miss một key | Single-flight/load coalescing theo key; hạn chế concurrency | Caffeine phối hợp trong một JVM, không tự phối hợp toàn cụm |
| Nhiều key hết TTL cùng lúc | Jitter có giới hạn, tránh batch warmup đồng thời | Không vượt freshness deadline |
| Loader chậm hoặc database lỗi | Timeout, backpressure, circuit breaker, retry có backoff | Không retry đồng thời vô hạn; cần fallback đã được phê duyệt |
| Key nóng phải giữ latency thấp | Refresh-ahead hoặc prewarm có kiểm soát | Chỉ phục vụ bản cũ nếu nghiệp vụ cho phép |
| Key không tồn tại bị hỏi liên tục | Negative cache với TTL ngắn và scope đúng | Không biến lỗi tạm thời thành “không tồn tại” |
| Redis tạm thời không truy cập được | Chính sách fallback đến nguồn với tải giới hạn | Fallback không được làm database sập vì quá tải |

### TTL, refresh và stale-while-revalidate không giống nhau

- **TTL / expire:** sau deadline, cache không dùng entry như một hit tươi.
- **Refresh:** lấy bản mới; có thể xảy ra trước khi entry expire.
- **Stale-while-revalidate:** cho phép trả bản cũ trong một cửa sổ đã xác định trong khi refresh nếu hệ thống hỗ trợ và nghiệp vụ cho phép.

Không dùng stale-while-revalidate cho đường kiểm tra số dư, tồn kho hoặc phân quyền nếu việc trả dữ liệu cũ có thể phá bất biến. Với dữ liệu hiển thị có thể chấp nhận stale, phải tính **cửa sổ stale bổ sung** vào ngân sách tổng.

## 15. Đo TTL trong sản xuất và điều chỉnh theo từng nhóm

Một cấu hình TTL chỉ trở thành quyết định có căn cứ khi có **baseline và metrics** trước/sau thay đổi.

| Chỉ số | Cần đo / đặt câu hỏi |
| --- | --- |
| **p50/p95/p99 latency** | TTL tăng có giảm miss và tail latency không, hay chỉ cải thiện trung bình? |
| **Cache hit/miss ratio theo tầng** | L1 hit, L2 hit và DB miss thế nào; có bị gộp nhầm tỉ lệ không? |
| **DB/nguồn QPS, CPU, I/O** | Độ dài TTL có thực sự giảm tải nguồn trong giờ cao điểm? |
| **Data age khi trả** | Snapshot đã được nạp từ nguồn bao lâu, có vượt freshness budget không? |
| **Stale read theo revision** | Có bao nhiêu response khác phiên bản nguồn khi lấy mẫu đối chiếu phù hợp? |
| **Invalidation propagation latency** | Sau commit, mỗi tầng hết phục vụ bản cũ sau bao lâu? |
| **Eviction, cache size, Redis memory, JVM heap/GC** | TTL dài có làm working set lớn và đẩy key nóng ra trước hạn không? |
| **Load duration, retries, failures, stampede events** | TTL ngắn có làm tải nạp tăng đột biến hay lan truyền sự cố không? |
| **Key cardinality và serialized value size** | Có cần sửa key, chọn nhóm, đặt quota thay vì chỉ chỉnh TTL? |
| **Rolling deployment / cold-start latency** | Thay TTL/schema có làm khởi động chậm và tăng miss không? |

Đừng coi **hit ratio cao là bằng chứng correctness**. Một giá trị cũ được trả 100.000 lần có thể tạo hit ratio tốt dù sai cả một ngày. Đồng thời, hit ratio thấp ở key hiếm chưa chắc là vấn đề nếu giá trị nhỏ, việc đọc nguồn nhanh và cache được giới hạn hợp lý.

### 15.1. Quy trình điều chỉnh TTL có kiểm soát

1. **Ghi hợp đồng:** dữ liệu nào, freshness budget, phạm vi tenant/quyền, nguồn chân lý, event cập nhật và hậu quả nếu stale.
2. **Đo baseline:** số request/key, cập nhật/key, source QPS, latency phân vị, data age, memory và eviction.
3. **Đặt giả thuyết TTL:** nêu thời hạn, giả định workload, số tầng, biên an toàn và mức tiết kiệm nguồn kỳ vọng.
4. **Áp dụng trên canary hoặc một nhóm cache:** thay TTL với một thay đổi nhỏ, tránh đổi nhiều policy cùng lúc.
5. **Thử kịch bản cập nhật:** giá đổi giữa TTL, event bị chậm, loader cũ ghi đè, L1 và L2 lệch version, nguồn lỗi và hết hạn đồng loạt.
6. **So sánh số liệu và quyết định:** nếu p99 tốt hơn nhưng stale vượt budget, phải rút TTL hoặc cải thiện invalidation/version. Nếu không giảm DB QPS, kiểm tra key cardinality, lượt đọc và eviction.
7. **Ghi policy cùng chủ sở hữu:** cập nhật danh mục TTL, tiêu chí rollback, dashboard và cảnh báo freshness. Lặp lại khi workload hoặc nghiệp vụ đổi.

### 15.2. Quy tắc thay đổi theo triệu chứng

| Quan sát | Điều tra trước khi đổi TTL |
| --- | --- |
| Hit ratio thấp, DB QPS cao | Key chuẩn hóa chưa? Key lặp thường xuyên hay chỉ đọc một lần? Eviction trước TTL? |
| Hit cao nhưng người dùng báo dữ liệu cũ | Event invalidation, deadline xuyên tầng, key version và source revision |
| P99 tăng đúng lúc expire | Hot-key stampede, single-flight, refresh, jitter và DB concurrency |
| Redis memory đầy | Kích thước value, số key, eviction policy, TTL và tenant/cardinality |
| Vừa deploy là API chậm | L1/L2 cold start, namespace version, kế hoạch warmup |
| Lúc DB lỗi thì hệ thống tăng retry | Timeout, circuit breaker, fallback policy và loader retry budget |
| Giá sai đúng giờ chạy chiến dịch | Business transition time, timezone, event sau commit, hạn cache vượt giờ hiệu lực |

## 16. Bài thực hành: chọn TTL cho hệ thống thương mại điện tử

Giả sử ứng dụng có:

- **Caffeine L1** trên 8 API instances, mỗi JVM giới hạn 20.000 mục.
- **Redis L2** chia sẻ cho toàn cụm; database là nguồn chân lý.
- Mô tả sản phẩm được đọc 50 lần/giây ở nhóm key nóng, đổi 2 lần/ngày.
- Giá hiển thị đổi theo chiến dịch lúc 09:00 và 18:00; giá khi đặt hàng phải chính xác tại thời điểm chốt.
- Kết quả tìm kiếm theo bộ lọc được đọc lặp lại nhưng không gian key rất lớn.
- Business yêu cầu mô tả hiển thị **cũ không quá 180 giây** theo giả định có thể kiểm soát, giá hiển thị **không quá 30 giây** trong trường hợp chậm invalidation.

### Nhiệm vụ 1: viết hợp đồng và phân nhóm

Lập bảng cho bốn nhóm: mô tả, giá hiển thị, giá chốt đơn và kết quả tìm kiếm. Mỗi hàng cần:

| Cột cần điền | Câu hỏi |
| --- | --- |
| Nguồn chân lý | Dữ liệu chính nằm ở đâu và cập nhật theo cơ chế nào? |
| Staleness budget | Cứng hay theo phân vị? Có thời điểm chuyển đổi bắt buộc không? |
| Cache key | Tenant, locale, filter, segment và version nào ảnh hưởng kết quả? |
| TTL L1 / L2 | Bản sao có được gia hạn khi đi qua tầng khác không? |
| Invalidation | Sau commit, ai gửi event hoặc đổi revision? |
| Fallback | Khi Redis/DB lỗi, được phép trả bản cũ không? |
| Metrics | Đo freshness, hit ratio, QPS, latency và memory thế nào? |

### Nhiệm vụ 2: đề xuất chính sách đầu tiên

Ví dụ **để khởi đầu kiểm thử**, có thể xem xét:

- Mô tả: Redis TTL 120 giây và Caffeine TTL 10 giây, **kèm deadline tuyệt đối** từ thời điểm nạp nguồn, event invalidation và biên an toàn trong budget 180 giây.
- Giá hiển thị: Redis TTL không quá 20 giây, L1 không quá 5 giây **và** deadline 30 giây tính từ snapshot nguồn; event/phiên bản phải làm mới khi giá chiến dịch đổi.
- Giá chốt đơn: không dựa vào cache để xác nhận giá; đọc/kiểm tra nguồn chân lý và quy tắc giá giao dịch.
- Tìm kiếm: phân nhóm query phổ biến, cân nhắc TTL ngắn theo độ biến động và giới hạn cardinality/size; không cache mọi bộ lọc vô điều kiện.

Đây là **đề xuất cần kiểm chứng**. Tổng TTL được chọn chưa tự chứng minh độ mới vì loader, replication, CDN, rollout và event có thể kéo dài tuổi dữ liệu. Cần logic deadline/revision và kiểm thử đường cập nhật.

### Nhiệm vụ 3: dựng các thử nghiệm có thể làm chính sách thất bại

1. Nạp mô tả từ database vào Redis, chờ gần hết TTL rồi để một instance Caffeine nạp nó: kiểm tra không vượt deadline 180 giây.
2. Đổi giá lúc 09:00 sau khi Redis vừa nạp giá cũ: đo thời gian đến khi không tầng nào còn phục vụ giá cũ.
3. Cho một loader chậm đọc revision cũ, sau đó writer commit revision mới và evict: kiểm tra loader cũ không ghi đè snapshot mới theo policy.
4. Cho 1.000 request cùng một hot key sau khi expire: đo số lần truy vấn database, latency p99 và hiệu quả single-flight.
5. Rút Redis TTL từ 120 xuống 30 giây trong canary: quan sát source QPS, hit ratio, dữ liệu stale và số lần eviction.
6. Tăng số lượng tổ hợp bộ lọc tìm kiếm gấp 10 lần: đánh giá liệu TTL dài có làm Redis đầy mà hit ratio không cải thiện.

### Câu hỏi tự kiểm tra

1. Vì sao “mỗi key chỉ đổi một lần/ngày” **không đủ** để chọn TTL 1 ngày?
2. TTL 60 giây ở Redis và 10 giây ở Caffeine có bảo đảm dữ liệu cũ không quá 60 giây không? Vì sao?
3. Trong Caffeine, `expireAfterAccess` và `expireAfterWrite` khác nhau thế nào đối với key cực nóng?
4. Điều gì xảy ra với Redis TTL nếu gọi `SET key value` mà không chỉ định expiration hoặc `KEEPTTL`?
5. Tại sao thêm jitter bằng cách **cộng** 30 giây vào một hard TTL 120 giây có thể vi phạm hợp đồng?
6. Nếu cache hit ratio đạt 99% nhưng vẫn trả giá sai đúng lúc 09:00, metric và luồng cập nhật nào cần được điều tra?
7. Khi nào nên loại cache khỏi điểm ra quyết định thay vì tiếp tục giảm TTL?

**Tiêu chí hoàn thành:** bạn chọn TTL từ **yêu cầu nghiệp vụ và tần suất thay đổi thực tế**, nêu rõ giả định về đọc/ghi, tài nguyên, nhiều tầng và đồng hồ freshness; kết hợp TTL với invalidation/version khi cần; kiểm chứng bằng data age, revision, hit ratio, p95/p99, DB QPS và memory. Khi đó TTL mới trở thành một công cụ giảm độ trễ và tải nguồn trong **DATA_CACHING** mà không hy sinh tính đúng đắn.
