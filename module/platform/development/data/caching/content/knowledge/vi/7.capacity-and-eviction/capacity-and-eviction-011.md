# Phân bổ dung lượng giữa các nhóm dữ liệu

> **Chương:** Dung lượng và loại bỏ  
> **Module:** `DATA_CACHING`

## 1. Bài toán: không phải dữ liệu nào cũng xứng đáng giữ cache như nhau

Một ứng dụng thương mại điện tử dùng cùng Redis để cache ba nhóm:

- **Danh mục sản phẩm:** được đọc liên tục, kích thước mỗi entry vừa phải, thường xuyên nằm trên đường phản hồi quan trọng.
- **Hồ sơ hiển thị của người dùng:** được đọc lặp lại trong từng phiên, phải phân tách tenant và tài khoản; thông tin nhạy cảm cần được xử lý theo chính sách riêng.
- **Gợi ý sản phẩm:** kết quả cá nhân hóa lớn, số lượng key rất nhiều; phần lớn key có thể chỉ được đọc một lần.

Giả sử cache có dung lượng hữu hạn. Nếu nhóm gợi ý tạo hàng triệu key lớn, nó có thể đẩy các key sản phẩm nóng ra khỏi cache. Tỷ lệ hit ở nhóm danh mục giảm, database phải nhận thêm truy vấn, p95/p99 của API tăng mặc dù tổng bộ nhớ cache không vượt giới hạn. Đây là hiện tượng **tranh chấp dung lượng và ô nhiễm cache (cache pollution)**.

Vấn đề không chỉ là chọn `LRU` hay `LFU`. Ta cần trả lời **nhóm dữ liệu nào cần được bảo vệ, nhóm nào được sử dụng dung lượng còn dư, nhóm nào nên giới hạn hoặc không cache**, và quy tắc đó có thể đo được hay không.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Việc phân bổ bộ nhớ cho các nhóm liên quan chặt chẽ đến thiết kế cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis, Spring Cache và đo hiệu quả vận hành.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân nhóm dữ liệu cache theo hành vi truy cập, yêu cầu độ mới, độ quan trọng và chi phí miss.
2. Ước lượng **working set**, kích thước entry thực tế và ngân sách bộ nhớ có dự phòng.
3. Thiết kế **quota cứng**, **mục tiêu mềm** và **dung lượng có thể dùng chung** giữa các nhóm.
4. Hiểu giới hạn của `maximumWeight` trong Caffeine và `maxmemory` của Redis khi muốn áp quota theo nhóm.
5. Theo dõi ảnh hưởng của tái phân bổ đến hit rate, origin QPS, p95/p99, eviction, độ mới và chi phí.
6. Kiểm chứng cấu hình bằng workload nóng/lạnh, burst, triển khai nhiều instance và fault injection.

## 2. Nhận diện đúng “nhóm dữ liệu”

**Nhóm dữ liệu (cache group)** là một tập entry có đặc tính và chính sách vận hành đủ giống nhau để chia sẻ ngân sách. Không nên chia nhóm chỉ vì các key có chung tiền tố; hai loại kết quả cùng bắt đầu bằng `product:` nhưng có kích thước và yêu cầu cập nhật rất khác nhau có thể cần ngân sách riêng.

| Thuộc tính | Câu hỏi cần thu thập | Ảnh hưởng đến phân bổ |
| --- | --- | --- |
| Tần suất truy cập | Nhóm có bao nhiêu request/giây, có hot key hay không? | Nhóm đọc nhiều có thể đem lại lợi ích lớn khi tăng hit rate |
| Số key khác nhau | Có bao nhiêu key được truy cập lại trong một cửa sổ thời gian? | Quyết định working set cần giữ |
| Kích thước entry | Kích thước resident trung bình, p95/p99, key và metadata bao nhiêu? | Một entry lớn có thể chiếm chỗ của nhiều entry nhỏ |
| Chi phí khi miss | Mỗi miss gọi bao nhiêu truy vấn nguồn, mất bao lâu và tốn tài nguyên gì? | Miss đắt đáng được ưu tiên bảo vệ |
| Tốc độ thay đổi | Nhóm được cập nhật thường xuyên không, invalidation tốn bao nhiêu? | Tác động TTL, refresh, độ mới và lưu lượng ghi |
| Yêu cầu nghiệp vụ | Được phép stale bao lâu, có cần read-your-writes không? | Có thể phải bypass cache hoặc áp chính sách riêng |
| Mức cô lập | Có phân tách tenant/người dùng/quyền hạn không? | Key phải đúng phạm vi; có thể cần quota theo tenant |
| Tác động sự cố | Nếu nhóm bị eviction hàng loạt thì nguồn nào quá tải? | Nhóm gây rủi ro cao có thể cần ngân sách tối thiểu |

### 2.1. Ví dụ phân nhóm theo quyền lợi kinh doanh

| Nhóm | Đặc điểm | Gợi ý chính sách |
| --- | --- | --- |
| `catalog:product:*` | Đọc nhiều, key được tái sử dụng, payload vừa | Bảo vệ working set nóng; invalidation sau cập nhật |
| `profile:public:*` | Truy cập theo phiên/tenant, chỉ cache dữ liệu được phép | Giới hạn theo nhóm và tenant; không chia sẻ dữ liệu sai ngữ cảnh |
| `recommendation:*` | Key cardinality cao, payload lớn, nhiều kết quả chỉ đọc một lần | Admission chọn lọc, TTL ngắn, giới hạn weight và số key |
| `reference:immutable:*` | Dữ liệu bất biến theo version/hash | Có thể TTL dài hoặc không TTL nếu dung lượng và retention được kiểm soát |

Các bảng chỉ là định hướng. Một API quyền truy cập không nên được đưa vào cùng cache dùng chung với nhóm hồ sơ hiển thị nếu việc đọc sai phiên bản có thể gây lỗi bảo mật. Cần xác định **nguồn có thẩm quyền** và hợp đồng đúng đắn trước khi quyết định cache.

### 2.2. Tránh nhóm quá rộng và nhóm quá nhỏ

- Nhóm **quá rộng** che giấu sự cạnh tranh: recommendation có thể chiếm hết quota của catalog nếu cùng một bộ nhớ.
- Nhóm **quá nhỏ** làm tăng metadata, metric, cấu hình và khó tận dụng dung lượng còn dư.
- Hãy tách nhóm khi khác biệt về **kích thước, độ nóng, chi phí miss, freshness hoặc mức ưu tiên** dẫn đến chính sách dung lượng khác biệt có ý nghĩa.
- Nếu hệ thống nhiều tenant, phân bổ theo nhóm dữ liệu chưa đủ: một tenant lớn vẫn có thể chiếm toàn bộ ngân sách của nhóm. Cần kiểm tra thêm **fairness theo tenant**.

## 3. Phân biệt ngân sách dung lượng và giới hạn bộ nhớ thực

Trước khi gán “nhóm A = 1 GiB”, phải xác định con số này đo bằng gì.

### 3.1. Các lớp chi phí bộ nhớ

Một entry không chỉ chiếm số byte của JSON value:

```text
Chi phí entry ≈ key + value ở dạng resident + metadata + cấu trúc provider
Chi phí cache ≈ tổng các entry + overhead bộ quản lý + buffer/dự phòng
```

Với Caffeine, giá trị có thể là object graph trên JVM; serialization length không bằng resident heap. Với Redis, key/value có chi phí cấu trúc dữ liệu, allocator, fragmentation, client buffer, replication/persistence và những thành phần không được thể hiện bằng một lần `MEMORY USAGE key`.

**Ba ngân sách cần tách riêng:**

1. **Ngân sách entry của nhóm:** mục tiêu hoặc giới hạn tổng trọng số/kích thước các entry thuộc nhóm đó.
2. **Ngân sách cache provider:** giới hạn cấp Caffeine cache/JVM hoặc Redis instance/shard, cộng chi phí quản lý.
3. **Ngân sách máy/nền tảng:** RAM thực, JVM heap, OS, network, CPU, replication, persistence và headroom.

Không dùng tổng quota entry đúng bằng toàn bộ RAM máy. Khi dùng Redis, `maxmemory` cũng không phải lời hứa rằng tất cả bộ nhớ tiến trình và OS luôn nằm trong `maxmemory`; phải đo tài nguyên còn lại theo cấu hình triển khai.

### 3.2. Công thức lập kế hoạch

Đặt:

- `B_total`: bộ nhớ đã cấp cho phạm vi cache đang phân tích.
- `B_overhead`: overhead của provider, key/metadata không tính trong trọng số, buffers và các thành phần liên quan.
- `B_headroom`: dự phòng cho burst, ước lượng sai và hoạt động vận hành.
- `B_groups`: phần có thể giao cho các nhóm entry.

```text
B_groups ≤ B_total − B_overhead − B_headroom

Tổng ngân sách cố định từng nhóm + phần dùng chung ≤ B_groups
```

Đây là phương trình lập kế hoạch. Nếu mỗi quota dùng **đơn vị trọng số do ứng dụng tự tính** thay vì byte resident, phải hiệu chỉnh hệ số bằng thử nghiệm; không được cộng số weight và suy ra RAM chính xác.

### 3.3. Dự phòng là một yêu cầu vận hành

Phần headroom phải đủ cho các tình huống: một đợt khởi tạo cache lạnh, spike key cardinality, thay đổi kích thước payload, redistributor chạy nền, GC, rebalance, Redis replica backlog hoặc migration. Không có một tỷ lệ dự phòng chung đúng cho mọi workload.

Một nhóm giữ khoảng **20–30% headroom** có thể là giả định xuất phát điểm để đánh giá, nhưng mức thật cần dựa trên biểu đồ sử dụng trong giờ cao điểm và yêu cầu dịch vụ. Với cache server chứa nhiều mục đích, hãy tách cả bộ nhớ mà Redis cần ngoài key space.

## 4. Ước lượng working set cho từng nhóm

**Working set** là tập key được truy cập đủ thường xuyên trong một cửa sổ thời gian liên quan đến TTL, không phải tổng số bản ghi của database.

Ví dụ:

- Database có 10 triệu sản phẩm, nhưng trong 10 phút gần nhất chỉ 200.000 sản phẩm được xem.
- Có 2 triệu tổ hợp recommendation nhưng phần lớn chỉ được gọi một lần.
- Có 300.000 hồ sơ có thể đọc, song ở peak chỉ 80.000 hồ sơ được đọc lặp.

Giữ toàn bộ số key tồn tại trong database thường quá tốn kém. Cần đo **số key khác nhau, phân bố tần suất và kích thước resident** tại cửa sổ TTL dự kiến.

### 4.1. Tính dung lượng sơ bộ

Với nhóm `g`:

```text
Working-set bytes(g) ≈ ∑ residentBytes(entry i) với i thuộc working set g

Nếu kích thước gần nhau:
Working-set bytes(g) ≈ số key nóng(g) × residentBytes trung bình(g)
```

Nếu entry kích thước phân bố lệch mạnh, không chỉ dùng trung bình. Cần quan sát p50/p95/p99, số lượng object lớn bất thường và giới hạn kích thước tối đa của value.

**Đặc biệt:** cardinality tính theo cache key thực tế, bao gồm `tenant`, `locale`, bộ lọc, version và ngữ cảnh quyền nếu chúng làm thay đổi giá trị. Không được loại chiều tenant khỏi key chỉ để cải thiện hit rate, vì có thể gây lộ dữ liệu giữa các tenant.

### 4.2. Phân biệt tỷ lệ tái sử dụng và tốc độ tạo key

Hai nhóm cùng đạt 50.000 request/giây nhưng có nhu cầu cache khác nhau:

- Nhóm A chỉ đọc 2.000 hot key lặp lại: cache nhỏ có thể đạt hit rate rất cao.
- Nhóm B tạo 49.000 key mới mỗi giây và hiếm khi lặp lại: cache entry lớn gần như không mang lại lợi ích, dù cấp bộ nhớ lớn.

Vì vậy phải đo **reuse distance**, số lần một key được truy cập trong TTL và tỷ lệ key chỉ truy cập một lần. Với nhóm one-hit, chiến lược **admission** (chỉ nhận key dự đoán có tái sử dụng) có thể quan trọng hơn tăng quota.

## 5. Ví dụ: phân bổ ngân sách entry 2 GiB

Giả sử sau khi đo provider và để headroom cấp hệ thống, kiến trúc sư dành được **2 GiB ngân sách mục tiêu cho các entry và phần dự phòng phân bổ nhóm**. Đây **không phải toàn bộ RAM máy** và cũng không đồng nghĩa `maxmemory` Redis bằng đúng 2 GiB.

Một phương án ban đầu:

| Khoản | Ngân sách mục tiêu | Kích thước resident/entry giả định | Số entry tối đa sơ bộ theo dung lượng |
| --- | ---: | ---: | ---: |
| Danh mục sản phẩm | 1.024 MiB (50%) | 4 KiB | khoảng 262.144 |
| Hồ sơ hiển thị | 512 MiB (25%) | 2 KiB | khoảng 262.144 |
| Gợi ý sản phẩm | 256 MiB (12,5%) | 16 KiB | khoảng 16.384 |
| Dự phòng/cho mượn có kiểm soát | 256 MiB (12,5%) | Không áp dụng | Không áp dụng |
| **Tổng** | **2.048 MiB = 2 GiB** | | |

**Phép tính:** `1.024 MiB / 4 KiB = 262.144` entry danh mục. Số này chỉ là **capacity theo trung bình giả định**; hệ thống thực có overhead và biến thiên kích thước, không được lấy nó làm ngưỡng chắc chắn đạt được. Những quota trong bảng là mục tiêu **đề xuất**, chưa tự tồn tại trong Redis nếu chỉ chia key bằng prefix.

### 5.1. Đối chiếu với working set thực đo

Giả sử số đo cho thấy:

| Nhóm | Working set cần giữ | Dung lượng resident ước tính | Kết luận ban đầu |
| --- | ---: | ---: | --- |
| Sản phẩm | 240.000 key × 4 KiB | khoảng 938 MiB | Gần quota 1.024 MiB; cần theo dõi headroom |
| Hồ sơ hiển thị | 200.000 key × 2 KiB | khoảng 391 MiB | Có phần dư so với quota 512 MiB |
| Gợi ý | 30.000 key × 16 KiB | khoảng 469 MiB | Vượt quota 256 MiB; sẽ có loại bỏ hoặc cần admission |

Không tự động tăng quota của recommendation lên 469 MiB. Nếu phần lớn key chỉ được đọc một lần, giữ 469 MiB có thể không mang lại nhiều hit. Thay vào đó:

1. Đo tỷ lệ key gợi ý có lần đọc thứ hai và những key nóng thực sự.
2. Đặt giới hạn size/weight cho mỗi entry để một kết quả quá lớn không chiếm quá nhiều ngân sách.
3. Thử TTL và admission ưu tiên key có khả năng tái sử dụng.
4. Sau đó mới cân nhắc chuyển một phần dung lượng đang dư từ nhóm khác, nếu không làm các nhóm ưu tiên vi phạm SLO.

### 5.2. Phân bổ theo hiệu quả biên, không chỉ theo tỷ lệ request

Mục tiêu vận hành là giảm số lần gọi nguồn và độ trễ theo ngân sách, chứ không tối đa hóa số lượng byte đã sử dụng.

Giả sử đo tại peak cho ba nhóm:

| Nhóm | Request RPS | Hit ratio hiện tại | Miss RPS (mỗi miss = một lần đọc nguồn) |
| --- | ---: | ---: | ---: |
| Sản phẩm | 1.200 | 95% | 60 |
| Hồ sơ | 300 | 90% | 30 |
| Gợi ý | 200 | 75% | 50 |
| **Tổng** | **1.700** | Không cộng trực tiếp phần trăm | **140** |

```text
Origin QPS ≈ Σ requestRPS(g) × (1 − hitRatio(g)) × sourceCallsPerMiss(g)
```

Ở đây giả định mọi miss gọi nguồn đúng một lần; thực tế phải cộng refresh nền, retry, fan-out và các đường đọc ngoài cache.

Nhóm vận hành thử **chuyển 128 MiB** từ catalog sang recommendation. Kết quả load test giả định:

- Catalog hit ratio giảm từ 95% xuống 90% ⇒ miss từ 60 lên 120 RPS (**+60**).
- Recommendation hit ratio tăng từ 75% lên 90% ⇒ miss từ 50 xuống 20 RPS (**−30**).
- Hồ sơ giữ 30 miss RPS.

```text
Origin QPS trước = 60 + 30 + 50 = 140
Origin QPS sau  = 120 + 30 + 20 = 170
```

Trong thí nghiệm này, tái phân bổ làm **tăng 30 truy vấn nguồn/giây**, dù recommendation hit tốt hơn. Đây là ví dụ minh họa, **không phải quy luật dung lượng 128 MiB luôn tạo ra các thay đổi hit ratio đó**. Phải đo đường cong hit rate theo capacity trên workload thật.

Nếu mỗi miss catalog gây truy vấn chậm 100 ms còn miss recommendation chỉ tốn 20 ms, đổi chỗ còn có thể gây tác động tail latency lớn hơn. Ngược lại, nếu recommendation miss tạo nhiều lời gọi downstream rất đắt, tính toán có thể đổi chiều. Vì vậy cần quan sát **chi phí miss theo nhóm**, không chỉ tổng miss.

## 6. Chọn quy tắc phân bổ: quota cứng, mục tiêu mềm hay dùng chung?

### 6.1. Quota cứng (hard quota)

**Hard quota** đặt giới hạn không thể vượt cho nhóm trong điều kiện được định nghĩa rõ. Ví dụ nhóm recommendation chỉ được dùng tối đa 256 MiB **resident weight đã đo/ước lượng** trong một cache riêng.

Ưu điểm:

- Bảo vệ nhóm quan trọng trước hành vi bùng nổ key của nhóm khác.
- Dễ đặt chủ sở hữu và ngân sách.
- Phù hợp khi cần **isolation** giữa loại dữ liệu hoặc tenant.

Nhược điểm:

- Quota có thể bị bỏ không khi nhóm ít truy cập.
- Nhóm nhiều hot key không dùng được phần dư nếu không có cơ chế cho mượn.
- Hard quota theo **trọng số** chưa chắc là hard limit đúng từng byte RAM hay toàn tiến trình.

### 6.2. Mục tiêu mềm (soft target)

**Soft target** là ngân sách mong muốn, có thể vượt tạm thời theo điều kiện rõ ràng. Ví dụ các nhóm có mức cam kết tối thiểu và phần dung lượng dùng chung. Nếu profile chỉ dùng 350/512 MiB, một phần không sử dụng có thể được nhóm recommendation tận dụng khi không làm profile mất khả năng phục vụ.

Để tránh cache thrashing:

- Đặt **mức tối thiểu được bảo vệ** cho nhóm ưu tiên.
- Đặt **trần vay mượn** và thời gian tối đa được giữ vùng mượn.
- Thu hồi phần mượn theo từng bước, có **hysteresis** để không thay quota liên tục khi metric dao động.
- Chỉ tự động điều chỉnh khi có số đo hit/miss, origin QPS, memory và freshness đủ tin cậy.

Soft target cần cơ chế kiểm soát thật trong ứng dụng hoặc cache provider. Ghi “group A 50%, group B 25%” trong tài liệu nhưng dùng một Redis instance và một eviction policy chung **không tự tạo được** các ngưỡng đó.

### 6.3. Dung lượng dùng chung hoàn toàn

Một pool có eviction chung tận dụng tối đa bộ nhớ còn trống và có thể phù hợp khi các nhóm có mức ưu tiên, chi phí miss và yêu cầu đúng đắn gần nhau. Tuy nhiên, một nhóm có key cardinality quá lớn có thể **lấn át** những nhóm khác.

Giải pháp không nhất thiết là hard quota mọi nhóm; có thể kết hợp **admission chọn lọc**, giới hạn kích thước tối đa của entry, quota theo tenant và ưu tiên policy.

### 6.4. Mô hình đề xuất để bắt đầu

```mermaid
flowchart TD
    A[Ngân sách bộ nhớ thực] --> B[Trừ overhead và headroom]
    B --> C[Ngân sách entry được phép dùng]
    C --> D[Quota tối thiểu cho nhóm ưu tiên]
    C --> E[Trần nhóm tạo key nhiều hoặc miss rẻ]
    C --> F[Dung lượng dùng chung có điều kiện]
    D --> G[Giám sát latency, hit và origin QPS]
    E --> G
    F --> G
    G --> H{Các SLO cùng đạt?}
    H -- Có --> I[Duy trì và kiểm tra định kỳ]
    H -- Không --> J[Điều chỉnh có kiểm thử và rollback]
```

## 7. Eviction, expiration và admission tương tác với ngân sách thế nào?

### 7.1. Eviction không giống TTL

- **Expiration:** entry không còn hợp lệ vì hết hạn theo thời gian.
- **Eviction:** entry bị loại để nhường chỗ theo giới hạn dung lượng/chính sách thay thế.
- **Invalidation:** entry bị xóa hoặc vô hiệu hóa vì thay đổi nguồn hoặc yêu cầu ứng dụng.
- **Admission:** quyết định một giá trị mới có đáng chiếm bộ nhớ cache hay không.

Một key có TTL một giờ vẫn có thể bị eviction ở phút thứ nhất khi cache đầy. Một key không TTL vẫn có thể bị eviction nếu chính sách sức chứa cho phép. Do đó, TTL **không phải cơ chế phân chia byte giữa nhóm**.

### 7.2. Chính sách loại bỏ

| Chính sách/ý tưởng | Phù hợp khi | Điều cần chú ý |
| --- | --- | --- |
| LRU hoặc xấp xỉ LRU | Recency dự báo tốt khả năng đọc lại | Scan tuần tự có thể đẩy key nóng nếu admission kém |
| LFU hoặc xấp xỉ LFU | Hot key được đọc thường xuyên | Dữ liệu từng nổi tiếng có thể ở lâu; cần cơ chế decay |
| Caffeine W-TinyLFU và window/admission | Muốn bảo vệ working set trước các key hiếm dùng | Vẫn phải đặt capacity/weight đúng; không bảo đảm fairness theo nhóm riêng |
| TTL + eviction | Cần cả freshness và giới hạn dung lượng | Expired/evicted keys phải được đo tách riêng |
| Không cache một số kết quả lớn/one-hit | Giá trị hiếm tái sử dụng, chi phí lưu lớn | Cần quan sát tác động origin load và độ trễ |

Không đổi từ LRU sang LFU chỉ vì hit rate thấp. Kiểm tra trước cardinality, key normalization, working set, payload size, TTL và lưu lượng cold start.

### 7.3. Một entry lớn cần được cân trọng số

Nếu mọi entry đều tính là 1, một kết quả recommendation 200 KiB cạnh tranh như một entry sản phẩm 2 KiB, dù chiếm bộ nhớ gấp 100 lần. Vì vậy khi payload biến thiên mạnh, **weight-based capacity** thường phản ánh ngân sách tốt hơn entry-count.

Tuy nhiên `weight` của Caffeine là số do ứng dụng tự tính; việc ước lượng sai overhead, object graph hoặc value mutable vẫn có thể gây heap pressure. Đặt giới hạn kích thước value và cân nhắc không admission các payload quá lớn.

## 8. Caffeine: phân bổ theo cache riêng của từng nhóm

Caffeine quản lý cache **trong từng JVM**. Dùng các cache khác nhau cho sản phẩm, hồ sơ và gợi ý giúp mỗi nhóm có chính sách capacity, TTL và thống kê riêng.

### 8.1. Ví dụ đặt giới hạn theo weight

Đoạn mã Java dưới đây minh họa hai cache độc lập. `ProductView`, `RecommendationView` và các hàm `estimate...Weight` là kiểu/hàm của ứng dụng; số weight được giả định đã hiệu chỉnh theo kích thước entry gần đúng:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> productCache = Caffeine.newBuilder()
    .maximumWeight(256L * 1024 * 1024)
    .weigher((String key, ProductView value) ->
        estimateProductWeight(key, value))
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

Cache<String, RecommendationView> recommendationCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, RecommendationView value) ->
        estimateRecommendationWeight(key, value))
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
```

Trong ví dụ, giới hạn 256 MiB và 64 MiB là **weight budget minh họa**, không phải con số đo chính xác RAM. `weigher` trả `int` không âm cho mỗi entry; phải giới hạn/tránh overflow, dùng đơn vị thống nhất và không để giá trị mutable thay đổi kích thước âm thầm sau khi insert. Trọng số được tính khi tạo/cập nhật entry, không tự tính lại liên tục khi object bị sửa tại chỗ.

**Quan trọng:** hai giới hạn trên áp dụng **cho mỗi JVM có hai cache đó**. Nếu bốn instance đều giữ cùng working set, ngân sách weight logic toàn cụm có thể tới `4 × (256 + 64) MiB = 1.280 MiB`, chưa tính overhead JVM/GC và các cache khác. Không cộng RAM các JVM rồi dùng như một pool chung có thể vay mượn tự động.

### 8.2. Nếu nhóm dùng `maximumSize` thay cho `maximumWeight`

`maximumSize(10_000)` giới hạn số entry, không giới hạn byte. Nó có thể phù hợp khi entry tương đối đồng đều; nếu kích thước chênh nhiều, nên đo footprint và cân nhắc weight.

Không đặt cả `maximumSize` và `maximumWeight` cho cùng một cache Caffeine; chọn một cách giới hạn phù hợp. TTL được thêm riêng để đáp ứng độ mới.

### 8.3. Khi dùng Spring Cache trên Caffeine

`@Cacheable(cacheNames = "products")` và `@Cacheable(cacheNames = "recommendations")` tách tên cache, nhưng **không tự cấp quota khác nhau** nếu CacheManager áp dụng cùng một builder mặc định cho mọi tên. Muốn giới hạn và TTL khác nhau, phải tạo cache theo từng tên với cấu hình riêng rồi đăng ký vào CacheManager, hoặc dùng các CacheManager phù hợp.

```java
@Cacheable(cacheNames = "products", key = "#id")
public ProductView loadProduct(String id) {
    return repository.readProduct(id);
}

@Cacheable(cacheNames = "recommendations", key = "#userKey")
public RecommendationView loadRecommendations(String userKey) {
    return recommendationService.compute(userKey);
}
```

Các phương thức chỉ minh họa đường đọc; giới hạn weight/size **không nằm trong annotation**. Trong chế độ proxy thông thường, lời gọi self-invocation trong cùng object có thể bỏ qua `@Cacheable`, khiến phép đo hit/miss và ngân sách không như dự kiến.

## 9. Redis: tiền tố key không phải quota cứng

Redis thường áp dụng `maxmemory` và `maxmemory-policy` **ở phạm vi Redis instance**, không tự có quota byte độc lập cho mỗi tiền tố như `products:*` hay `recommendations:*` trong cùng instance. Phân nhóm bằng prefix giúp quản trị và đo lường, nhưng **không bảo đảm nhóm recommendation không thể đẩy key catalog ra** khi dùng eviction chung.

### 9.1. Kiểm tra chính sách cấp instance

Trong môi trường được phép kiểm tra:

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
```

- `maxmemory` là giới hạn bộ nhớ Redis dùng cho cơ chế memory limit/eviction theo cấu hình, không phải quota per prefix.
- `maxmemory-policy` quyết định đối tượng đủ điều kiện và cách eviction (ví dụ `allkeys-lru`, `allkeys-lfu`, `volatile-lru` hoặc `noeviction`).
- `volatile-*` chỉ xem key có expiration là ứng viên eviction; nhóm key không TTL có thể **không nằm trong tập ứng viên**.
- `noeviction` không tự loại key để nhường chỗ; khi chạm giới hạn, các thao tác làm tăng bộ nhớ có thể thất bại.

Không thay `CONFIG SET` trực tiếp trên production chỉ để thử phân bổ. Tác động của eviction policy lên mọi nhóm phải được thử trên workload đại diện.

### 9.2. Ba cách kiểm soát nhóm trên Redis

| Cách | Độ cô lập | Chi phí/giới hạn |
| --- | --- | --- |
| **Một Redis instance chung + key prefix + thống kê** | Thấp: eviction dùng chung | Đơn giản nhưng không có hard quota tự động theo prefix |
| **Một instance chung + admission/quota ở ứng dụng** | Trung bình nếu mọi writer tuân thủ | Phải điều phối atomic counter/size và xử lý nhiều writer, timeout, key expire; dễ drift |
| **Instance/cluster hoặc cache service riêng theo nhóm quan trọng** | Cao hơn: giới hạn và policy độc lập theo phạm vi hạ tầng | Tốn tài nguyên, vận hành, connection, giám sát; phải sizing từng nhóm |

**Quota ở ứng dụng** khó trở thành hard limit nếu chỉ `GET counter` rồi `SET`: nhiều writer có thể qua ngưỡng cùng lúc; key expiration/eviction và kích thước value thay đổi làm sai số đếm. Muốn chặt hơn cần giao thức cập nhật nguyên tử và đối soát, nhưng vẫn phải đo memory thật. Nếu cần cô lập nghiêm ngặt về tài nguyên và blast radius, **tách hạ tầng cache** thường rõ ràng hơn.

Redis Cluster có cơ chế phân bố key/shard theo hash slot, nhưng **hash slot không phải quota theo nhóm dữ liệu**. Một nhóm hot hoặc có entry lớn vẫn có thể làm lệch tải theo shard; phải quan sát memory và QPS từng node.

### 9.3. TTL và chính sách eviction theo nhóm

TTL khác nhau giữa nhóm có thể giảm thời gian tồn tại của nhóm ít quan trọng, nhưng không tạo quota cứng và có thể làm burst miss. Một nhóm recommendation TTL 30 giây vẫn có thể tạo key nhanh hơn tốc độ hết hạn và chiếm nhiều dung lượng trong một thời điểm.

Nếu Redis chạy policy `volatile-*`, có thể phát sinh tình trạng nhóm không TTL giữ phần lớn memory và không có đủ ứng viên để eviction. Vì vậy thiết kế capacity phải xét **tỷ lệ key có expiration**, không chỉ số byte hiện tại.

### 9.4. Redis replication và bộ nhớ toàn cụm

Đừng tính tổng memory của Redis bằng số byte trên node chính. Replica lưu bản sao dataset; replication/persistence và network buffer làm tăng tài nguyên hệ thống. Nếu một nhóm có quota mục tiêu 1 GiB trên primary, cần dự trù bản sao và những chi phí khác theo kiến trúc. `used_memory` và RSS có thể chênh vì allocator/fragmentation; không suy ra đã giải phóng RAM chỉ từ số key hết hạn.

## 10. Phân bổ khi có cache nhiều tầng L1 Caffeine + L2 Redis

```text
Request
  ↓
L1: Caffeine trên từng JVM (nhóm có quota per instance)
  ↓ L1 miss
L2: Redis dùng chung (budget per node/instance)
  ↓ L2 miss
Nguồn dữ liệu
```

Hai tầng nên được đánh giá riêng:

- **L1:** giữ key cực nóng để giảm network round trip, nhưng bộ nhớ nhân theo số JVM. TTL L1 thường cần tính đến khả năng invalidation liên instance.
- **L2:** giữ working set rộng hơn được nhiều instance dùng chung. Tải network, số connection, Redis memory và eviction policy là giới hạn riêng.
- **Nguồn:** số lượt đọc còn lại sau cả hai tầng, cần đo từ database/API nguồn chứ không suy ra từ tỷ lệ hit một tầng.

Nếu có 1.000 request:

```text
L1 hit 70%             = 700 request
L1 miss                = 300 request → kiểm tra L2
Trong 300 L1 miss:
    L2 hit 80%         = 240 request
    L2 miss 20%        =  60 request → đọc nguồn
Origin miss ratio tổng = 60 / 1.000 = 6%
```

**80% L2 hit** trong ví dụ được tính **trên các lượt L1 miss**, không phải 80% mọi request. Nhầm denominator sẽ dẫn đến dự toán sai về tải nguồn và ngân sách cache.

Nếu tăng L1 quá lớn, GC của ứng dụng có thể tăng và gây p99 cao, dù L2 load giảm. Nếu quá ít L1, Redis nhận nhiều lượt hit và có thể trở thành bottleneck network. Cần đồng thời đo p99, heap/GC, L1/L2 hit, Redis throughput và nguồn QPS để chọn size.

## 11. Bảo đảm fairness giữa tenant và nhóm nghiệp vụ

Phân bổ theo `products` và `recommendations` chưa đảm bảo fairness giữa các tenant. Một tenant có 100 lần lưu lượng của tenant khác có thể tạo phần lớn key và đẩy working set của tenant nhỏ ra.

Các lựa chọn:

1. **Quota theo tenant:** giới hạn weight/count của từng tenant trong nhóm, hoặc tách cache nếu yêu cầu cô lập cao.
2. **Admission theo độ nóng:** không nạp tất cả query một lần dùng của tenant lớn.
3. **Bảo vệ dung lượng tối thiểu:** đảm bảo tenant nhỏ còn khả năng phục vụ workload quan trọng.
4. **Điều chỉnh theo hợp đồng dịch vụ:** tenant trả phí và nghiệp vụ có thể có SLO khác nhau, nhưng phải rõ ràng và được đo.
5. **Giới hạn key/vai trò đúng ngữ cảnh:** không bỏ `tenantId` hoặc yếu tố quyền khỏi key chỉ để giảm cardinality.

**Cảnh báo bảo mật:** cache key và quota không thay thế kiểm tra phân quyền. Không cho phép nhóm có dữ liệu nhạy cảm chia sẻ một key chỉ vì các request trông giống nhau.

## 12. Điều chỉnh ngân sách theo vòng phản hồi

### 12.1. Không đổi quota chỉ theo một biểu đồ

Ví dụ recommendation tăng eviction. Có thể do quota quá nhỏ, nhưng cũng có thể do key cardinality tăng gấp mười, payload phình to hoặc cache ghi những kết quả không hề được đọc lại.

Trước khi tăng quota, cần kiểm tra:

- `distinctKeys` theo nhóm và tỷ lệ one-hit.
- Phân bố kích thước entry và tổng memory/weight.
- Miss ratio, eviction rate, expiration rate **theo nhóm**.
- Origin QPS, chi phí mỗi miss, p95/p99, lỗi/timeout.
- Tỷ lệ version cũ và invalidation delay.
- L1 và L2 có cùng triệu chứng không; Redis đang thiếu memory hay JVM đang GC nhiều.

### 12.2. Quy trình thay quota an toàn

1. **Xác lập baseline:** đo cùng workload về RPS, hit/miss, p95/p99, origin QPS và bộ nhớ.
2. **Đề xuất thay đổi nhỏ:** ví dụ chuyển 64 MiB phần dùng chung sang nhóm gợi ý; bảo vệ floor của catalog.
3. **Chạy thử peak và burst:** gồm hot key, nhiều key mới, cold start và ghi dữ liệu cùng lúc.
4. **Quan sát tác động chéo:** nhóm được tăng quota có giảm miss không, nhóm khác có tăng DB QPS không?
5. **Kiểm tra freshness:** thay TTL/admission có khiến bản cũ tồn tại quá giới hạn không?
6. **So với SLO:** chỉ áp dụng nếu nhiều mục tiêu cùng đạt; giữ khả năng rollback.
7. **Cập nhật ngân sách và cảnh báo:** ghi rõ chủ sở hữu, ngày đo, giả định và threshold.

Không thay quota quá thường xuyên theo nhiễu ngắn hạn. Dùng cửa sổ đo đủ dài, ngưỡng hysteresis và giới hạn tốc độ thay đổi để tránh hệ thống tự đẩy các nhóm qua lại.

### 12.3. Bảng cảnh báo nên có

| Chỉ số | Dấu hiệu rủi ro | Hành động điều tra |
| --- | --- | --- |
| Memory/weight theo nhóm tăng nhanh | Cardinality hoặc payload tăng | Xem key mới, kích thước value, admission và retention |
| Eviction nhóm A tăng cùng origin QPS A | Working set của A không còn được giữ | Kiểm tra nhóm khác chiếm chỗ, quota, policy và access distribution |
| Hit rate tổng đẹp nhưng API p99 xấu | Một nhóm miss đắt bị che bởi nhóm hit nhiều | Đo hit/miss và tail latency theo endpoint/nhóm |
| Redis `evicted_keys` tăng | Thiếu memory hoặc chính sách eviction không phù hợp | Đối chiếu `maxmemory`, `used_memory`, policy và TTL |
| Caffeine heap/GC pause cao | Cache local hoặc object graph quá lớn | Kiểm tra weight, live heap, số bản sao JVM và max value |
| Origin QPS vọt khi cache lạnh | Prewarm không đủ, stampede hoặc quota giảm | Single-flight, rate limit, rollout theo đợt và kiểm tra TTL jitter |
| Stale version cao | TTL/invalidation chưa đáp ứng hợp đồng | Đối chiếu version, event lag và cách nạp lại |

Nên có dashboard theo nhóm **và** toàn hệ thống. Nếu chỉ xem Redis memory tổng, không thấy nhóm nào dùng phần lớn dung lượng. Nếu chỉ xem từng nhóm, có thể bỏ lỡ áp lực memory/CPU tổng và chi phí replication.

## 13. Bài thực hành: ba nhóm, một giới hạn nguồn

**Bối cảnh:** API sản phẩm (1.200 RPS), hồ sơ hiển thị (300 RPS), recommendation (200 RPS); ngân sách entry 2 GiB với ba mục tiêu 1.024/512/256 MiB và 256 MiB dự phòng như bảng trên. DB/API downstream cho phép tối đa **180 lần đọc nguồn/giây** từ ba luồng trong điều kiện được kiểm thử.

### 13.1. Chuẩn bị

- Tạo workload sinh key với phân bố khác nhau: catalog hot, profile theo phiên và recommendation có tỷ lệ key một lần dùng cao.
- Đo kích thước entry gần đúng của từng nhóm (với Caffeine, không chỉ đo byte JSON; với Redis đo thêm memory server).
- Tạo load test phân biệt **warm**, **cold**, **peak** và **burst**.
- Gắn metric theo nhóm: hit/miss, eviction, size/weight, loader duration, origin QPS và dữ liệu bị stale.

### 13.2. Tiến hành

1. Chạy trực tiếp nguồn để có baseline độ trễ và QPS.
2. Chạy cache chung eviction một pool, không admission theo nhóm; đo xem recommendation có gây pollution không.
3. Chạy các cache nhóm riêng Caffeine với giới hạn size/weight; đo mọi chỉ số của từng JVM.
4. Nếu dùng Redis chung, **không giả định key prefix tự thành quota**: dùng bộ nạp có admission/throttle hoặc tách môi trường cache để thử mức cô lập cần thiết.
5. Đổi 64 hoặc 128 MiB giữa các nhóm theo giả thuyết; so sánh origin QPS và p99, không chỉ hit ratio.
6. Tạo burst recommendation 10 lần bình thường trong thời gian ngắn, rồi tạo đồng thời nhiều request vào một catalog hot key vừa bị evict.
7. Giảm bộ nhớ khả dụng trong môi trường test; xem eviction, loader concurrency, DB connection pool và lỗi từ cache.
8. Lặp với L1 Caffeine + L2 Redis nếu kiến trúc thực tế sử dụng hai tầng.

### 13.3. Tiêu chí nghiệm thu

| Tiêu chí | Cách kiểm chứng |
| --- | --- |
| Không vượt ngân sách tài nguyên đã duyệt | Đo resident memory, heap/GC, Redis RSS và quota/weight theo nhóm |
| Tải nguồn nằm trong giới hạn 180 QPS ở workload nghiệm thu | Đo từ nguồn; cộng refresh/retry/fan-out |
| API quan trọng đạt p95/p99 đặt trước | Đo request đầu cuối, tách nhóm hit/miss và cold/warm |
| Nhóm gợi ý không đẩy dữ liệu catalog nóng một cách mất kiểm soát | Quan sát eviction và hit ratio catalog khi có burst gợi ý |
| Freshness/consistency đáp ứng nghiệp vụ | So `servedVersion` với `sourceVersion` sau cập nhật nguồn |
| Trạng thái lỗi có đường fallback an toàn | Thử cache timeout, DB slow, rate limit và bảo vệ connection pool |

Nếu ngân sách không đủ để đạt tất cả tiêu chí, hãy ghi rõ **trade-off**: giảm kích thước payload, thay đổi admission, mở rộng cache, giảm mức cache một số query, điều chỉnh SLO có thẩm quyền hoặc tối ưu nguồn. Không âm thầm nới TTL quá giới hạn độ mới để đạt hit rate.

## 14. Những sai lầm thường gặp

**Sai lầm 1: “Nhóm nào nhiều request nhất thì được nhiều RAM nhất.”** Cần tính key reuse, kích thước entry, chi phí miss, yêu cầu đúng đắn và khả năng giải phóng working set.

**Sai lầm 2: “Đặt prefix Redis khác nhau đã tạo quota riêng.”** Prefix không tự cô lập eviction. Redis `maxmemory` và `maxmemory-policy` thông thường có phạm vi instance.

**Sai lầm 3: “`maximumSize(10000)` nghĩa là tối đa 10 MiB.”** Nó giới hạn số entry; muốn gần giới hạn byte phải đo và dùng weight phù hợp, nhưng trọng số vẫn là ước lượng.

**Sai lầm 4: “Tăng quota cho nhóm có miss nhiều luôn làm giảm tải DB tổng.”** Có thể khiến nhóm khác bị eviction nhiều hơn; hãy đo lợi ích biên và origin QPS tổng.

**Sai lầm 5: “TTL đủ để bảo vệ bộ nhớ và phân chia cache.”** TTL không là quota cứng; một lượng key khổng lồ vẫn có thể được tạo trong một cửa sổ TTL.

**Sai lầm 6: “Cache nhiều tầng dùng một ngân sách bộ nhớ duy nhất.”** Caffeine L1 nhân theo JVM; Redis L2 có ngân sách và overhead/replica riêng.

**Sai lầm 7: “Tỷ lệ hit tổng đẹp nghĩa mọi endpoint đều nhanh.”** Một nhóm miss ít nhưng rất đắt có thể quyết định p99 và làm nguồn quá tải.

**Sai lầm 8: “Eviction nhiều thì cứ tăng memory.”** Có thể là cache pollution, value quá lớn, key sai, TTL/admission không phù hợp hoặc traffic đột biến.

**Sai lầm 9: “Ước lượng byte entry từ JSON là chính xác.”** Object graph/metadata/allocator/GC và replication có thêm overhead phải đo trên provider thật.

**Sai lầm 10: “Giảm cardinality bằng cách bỏ tenant khỏi cache key.”** Đây có thể là lỗi rò rỉ dữ liệu; tối ưu memory không được đánh đổi an toàn.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Hai nhóm cùng 1.000 RPS. Nhóm A đọc lại 1.000 hot key, nhóm B tạo gần 1.000 key mới mỗi giây. Có nên cho hai nhóm quota bằng nhau chỉ dựa trên RPS?

*Gợi ý:* Không. Cần working set và tỷ lệ tái sử dụng; nhóm B có thể không đáng cache toàn bộ.

**Câu 2.** Một ứng dụng gắn prefix `products:` và `recommendations:` trong Redis, cấu hình `allkeys-lru`. Điều gì ngăn recommendation đẩy sản phẩm nóng ra?

*Gợi ý:* Prefix tự nó không áp hard quota; cần admission/quota thật, cache riêng hoặc cơ chế cô lập được kiểm chứng.

**Câu 3.** Ngân sách sản phẩm 1.024 MiB, entry resident trung bình 4 KiB. Theo giả định không overhead bổ sung, số entry sơ bộ là bao nhiêu?

*Gợi ý:* `1.024 × 1.024 / 4 = 262.144` entry. Đây không phải số đảm bảo khi kích thước biến thiên.

**Câu 4.** Sau khi chuyển quota, catalog miss tăng thêm 60 RPS còn recommendation miss giảm 30 RPS, mỗi miss gọi nguồn một lần. Origin QPS tổng đổi thế nào?

*Gợi ý:* Tăng 30 QPS, chưa tính cost khác nhau của miss.

**Câu 5.** Vì sao `maximumWeight` của Caffeine không phải giới hạn byte RAM tuyệt đối?

*Gợi ý:* Trọng số do `weigher` tính theo ước lượng, không tự bao phủ toàn bộ object graph, GC và JVM heap. Giới hạn áp trên mỗi cache instance.

**Câu 6.** Nếu L1 hit 70% tổng request, L2 hit 80% **trong số L1 miss**, bao nhiêu phần trăm request phải đọc nguồn theo mô hình đơn giản?

*Gợi ý:* `(1 − 0,70) × (1 − 0,80) = 0,06`, tức 6%.

**Câu 7.** Tại sao dùng `volatile-lru` trên Redis chứa nhiều key không TTL có thể tạo lỗi ghi dù vẫn còn các key ít được dùng?

*Gợi ý:* Key không TTL không thuộc tập ứng viên eviction của policy `volatile-*`.

**Câu 8.** Một tenant lớn chiếm hầu hết recommendation cache khiến tenant nhỏ liên tục miss. Biện pháp nào không gây nguy cơ lẫn dữ liệu giữa tenant?

*Gợi ý:* Quota/admission theo tenant, bảo vệ floor hoặc tách hạ tầng; **không** bỏ tenant khỏi cache key.

## Ghi nhớ

**Phân bổ dung lượng cache là bài toán tối ưu tài nguyên có ràng buộc về độ trễ, tải nguồn, độ mới và tính đúng đắn.** Bắt đầu từ nhóm dữ liệu, key reuse, working set, kích thước entry và chi phí miss; trừ overhead/headroom trước khi cấp ngân sách; chọn quota cứng, mục tiêu mềm hoặc dung lượng dùng chung theo mức cô lập thực sự cần có. Caffeine cho phép cache riêng với `maximumSize`/`maximumWeight` trên **mỗi JVM**, trong khi Redis `maxmemory`/eviction policy thường áp ở **cấp instance**, không tạo quota per prefix. Spring Cache chỉ là abstraction, cần cấu hình provider theo từng cache. Cuối cùng, hãy kiểm chứng bằng **hit/miss theo nhóm, origin QPS, p95/p99, eviction, heap/Redis memory và freshness**, rồi điều chỉnh có đo đạc và khả năng rollback.
