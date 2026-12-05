# So sánh chi phí vận hành cache với lợi ích giảm tải nguồn

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xây dựng **bài toán kinh tế của cache** thay vì chỉ đánh giá một hit ratio cao.
- Tính chính xác lượng request đi qua **Caffeine L1 → Redis L2 → nguồn chuẩn**, phân biệt hit ratio tổng và hit ratio có điều kiện ở từng tầng.
- Phân loại **chi phí tránh được ở nguồn** với chi phí cố định vẫn phải trả dù cache hit nhiều.
- Lập ngân sách vận hành cache gồm Redis, bộ nhớ JVM, network, replication, persistence, monitoring, nhân lực và rủi ro sự cố.
- Tính **giá hòa vốn**, lợi ích ròng và độ nhạy theo traffic, tỷ lệ hit, TTL, kích thước value, tần suất cập nhật và độ trễ.
- Đánh giá cache bằng **độ trễ p95/p99, tải nguồn, độ mới, tính đúng, dung lượng và khả năng chịu lỗi**, không tối ưu chi phí bằng cách trả dữ liệu sai.
- Thiết kế benchmark/canary có đối chứng và quyết định khi nào nên bổ sung cache, giữ nguyên một tầng hoặc bỏ tầng không tạo lợi ích.

## 1. Một cache “hit 95%” vẫn có thể tốn hơn lợi ích mang lại

Trong module **DATA_CACHING**, cache được thiết kế để giảm độ trễ và tải nguồn dữ liệu, nhưng vẫn phải kiểm soát **tính đúng đắn, độ mới và dung lượng**. Dùng Caffeine, Redis hay Spring Cache đều có chi phí, chỉ là chi phí ấy nằm ở tài nguyên khác với database ban đầu.

Một báo cáo thường viết:

> “Redis đạt hit ratio 95%, vậy chúng ta đã tiết kiệm 95% tiền database.”

Kết luận này **không hợp lệ** nếu chưa biết:

- 95% là hit ratio của **tất cả request**, hay chỉ của phần request đã miss Caffeine L1?
- Request được cache thay cho truy vấn nguồn có thật sự gây **chi phí biên tránh được** không?
- Cache có phát sinh **refresh, warm-up, đối soát, retry** và các lần truy vấn nguồn ẩn?
- Giá trị nguồn được cache có nằm trong thời hạn/phiên bản hợp lệ hay hit bằng **dữ liệu stale không được phép**?
- Redis phải chạy bao nhiêu node, replica, bao nhiêu RAM, network và người vận hành?
- Cơ sở dữ liệu có thể giảm một cấp máy/cấu hình nhờ cache hay chỉ giảm CPU của một instance vẫn phải trả nguyên giá?

Vì vậy câu hỏi đúng không phải chỉ là **“bao nhiêu request hit cache?”** mà là:

> **Chi phí tăng thêm để sở hữu và vận hành cache có nhỏ hơn lợi ích thực sự tránh được ở nguồn, trong khi vẫn đạt hợp đồng về latency, availability và correctness hay không?**

### Mô hình khái quát

```text
Giá trị kinh tế ròng
  = Chi phí nguồn thực sự tránh được
  + Giá trị cải thiện hiệu năng/khả năng phục vụ được định giá hợp lệ
  - Chi phí tăng thêm của hệ thống cache
  - Chi phí/rủi ro vận hành có thể quy đổi hợp lý

Điều kiện cứng:
  correctness, tenant isolation, freshness, security, durability
  phải đạt theo hợp đồng; không đổi dữ liệu sai lấy tiết kiệm tiền.
```

Đừng trộn **giá trị kinh tế** với **tiền thực sự giảm trên hóa đơn**. Có những lợi ích không hiện thành chi phí tiết kiệm ngay, ví dụ giảm p99 để cải thiện trải nghiệm, tránh phải tăng cấu hình database trong mùa cao điểm, hoặc giữ hệ thống ổn định dưới burst. Các lợi ích ấy cần được đo và mô tả riêng.

## 2. Xác định đúng baseline: so với hệ thống nào?

Một quyết định cache cần ít nhất **hai phương án có thể so sánh**:

| Phương án | Đường đọc | Nguồn chi phí chính |
| --- | --- | --- |
| **A — không dùng cache mới** | API → nguồn, hoặc qua cache đã tồn tại | Database/service nguồn, network và độ trễ |
| **B — thêm Redis L2** | API → Redis → nguồn khi miss | Redis + các request nguồn còn lại + vận hành |
| **C — thêm Caffeine L1 trước Redis** | API → Caffeine → Redis → nguồn | Heap/CPU mỗi instance + Redis + nguồn + đồng bộ nhiều tầng |
| **D — thay đổi cache hiện tại** | Chỉnh TTL, admission, key, eviction, refresh hoặc số shard | Chi phí cấu hình mới và tác động lên tính đúng/latency |

Không nên lấy phương án C so với **database không cache** nếu hệ thống hiện tại đã có Redis L2. Lợi ích **tăng thêm của C** so với B chủ yếu đến từ việc tránh một phần Redis GET, RTT và network, chứ không mặc nhiên là tránh thêm tất cả truy vấn database.

### Phạm vi đo phải giống nhau

Trước khi so sánh, xác định:

1. **Cùng workload**: traffic, mix endpoint, tenant, key hot/lạnh, kích thước value, read/write ratio.
2. **Cùng khoảng thời gian**: giờ bình thường, giờ cao điểm, lúc deploy/scale-out và lúc nguồn lỗi.
3. **Cùng hợp đồng**: quyền truy cập, độ mới cho phép, version, availability và timeout.
4. **Cùng phương thức tính chi phí**: chi phí tăng thêm theo ngày/tháng hoặc chi phí tránh được khi có thể đổi cấu hình nguồn.
5. **Cùng đơn vị**: request/giây, request/ngày, GiB RAM, GiB network, USD/ngày giả định; không cộng chi phí tháng vào lợi ích ngày.

Nếu endpoint cache đáp ứng dữ liệu cũ trong khi baseline đọc nguồn mới, kết quả nhanh và rẻ **không phải phép so công bằng**.

## 3. Mô hình lưu lượng nhiều tầng: tránh cộng trùng hit

Giả sử hệ thống có:

```text
Request
   |
   v
Caffeine L1 (mỗi JVM)
   | miss
   v
Redis L2 (dùng chung)
   | miss
   v
Database / search service / nguồn chuẩn
```

Đặt:

- `R`: tổng lượt đọc đủ điều kiện cache trong kỳ.
- `h1`: tỷ lệ **valid L1 hit** trên toàn bộ lượt đọc đủ điều kiện.
- `h2`: tỷ lệ **valid L2 hit có điều kiện trên L1 miss**.
- `O_miss`: số lần xuống nguồn để phục vụ request khi cả hai tầng miss, *trước khi tính gộp tải nguồn và retry*.

Ta có:

\[
\begin{aligned}
L1_{\mathrm{hit}} &= R h_1,\\
L2_{\mathrm{lookup}} &= R(1-h_1),\\
L2_{\mathrm{hit}} &= R(1-h_1)h_2,\\
O_{\mathrm{miss}} &= R(1-h_1)(1-h_2).
\end{aligned}
\]

**Tỷ lệ hit tổng hợp của đường đọc** trong mô hình đơn giản là:

\[
H_{\mathrm{effective}} = h_1 + (1-h_1)h_2
= 1-(1-h_1)(1-h_2).
\]

Đây là tỷ lệ các lượt đọc được **phục vụ hợp lệ từ cache**. Không tính một entry đã quá hard TTL, sai sourceVersion hoặc không phù hợp quyền truy cập thành valid hit chỉ vì key còn tồn tại trong RAM.

### Ví dụ 40 triệu lượt đọc/ngày

Giả sử:

- `R = 40.000.000` lượt đọc/ngày.
- `h1 = 65%`.
- `h2 = 80%` **trên các lượt L1 miss**.

| Điểm đến | Công thức | Số lượt/ngày |
| --- | --- | ---: |
| Caffeine L1 hit | `40.000.000 × 0,65` | **26.000.000** |
| Redis L2 được truy vấn | `40.000.000 × 0,35` | **14.000.000** |
| Redis L2 hit | `14.000.000 × 0,80` | **11.200.000** |
| Nguồn do miss đường đọc | `14.000.000 × 0,20` | **2.800.000** |
| Tổng valid cache hit | `26.000.000 + 11.200.000` | **37.200.000** |

\[
H_{\mathrm{effective}}=0.65 + 0.35\times 0.80 = 0.93 = 93\%.
\]

**Không cộng 65% + 80% = 145%.** Hai tỷ lệ có mẫu số khác nhau. Nếu công cụ monitoring báo Redis hit ratio trên **tất cả request Redis nhận**, phải giữ chính định nghĩa đó khi đưa vào công thức.

### Khi nào công thức không đủ?

Số lần **thực sự truy vấn nguồn** có thể cao hoặc thấp hơn `O_miss` vì:

- **Refresh-ahead/SWR** tải nguồn dù request đang hit cache.
- **Warm-up** nạp trước những key chưa có request.
- **Reconciliation** đối chiếu version để phát hiện cache cũ.
- **Retry** khi tải nguồn timeout, failover hoặc lỗi tạm thời.
- **Single-flight/batch load** có thể gộp nhiều miss thành một request nguồn hoặc một batch.
- Một request có thể cần **nhiều key** và nhiều truy vấn nguồn, thay vì mô hình một key/request.

Vì vậy, khi quyết định tiền, **đo trực tiếp source QPS/query CPU và truy vấn nền**. Chỉ dùng công thức hit ratio để hiểu đường đi, không dùng nó thay số liệu thanh toán.

## 4. Tổng số truy vấn nguồn phải tính cả làm mới và sửa lệch

Một mô hình kế toán đơn giản cho kỳ đo:

\[
O_{\mathrm{cache}} =
O_{\mathrm{miss}}+
O_{\mathrm{refresh}}+
O_{\mathrm{warmup}}+
O_{\mathrm{reconcile}}+
O_{\mathrm{extraRetry}}
-O_{\mathrm{coalesced}}.
\]

Trong đó `O_coalesced` là phần truy vấn có thể đã được tính trong các nhóm khác nhưng **không thực sự phát sinh** vì gộp/tải theo lô; cần định nghĩa đo lường để không trừ hai lần. Cách an toàn nhất là sử dụng **số request/query nguồn thực tế** của hệ thống và gắn nhãn lý do nguồn bị gọi.

Ví dụ tiếp nối:

| Lý do gọi nguồn | Lượt/ngày |
| --- | ---: |
| Request đã miss L1 và L2 | 2.800.000 |
| Refresh nền hợp lệ | 600.000 |
| Warm-up/đối soát | 100.000 |
| Retry dư sau khi đã áp dụng chính sách | 200.000 |
| **Tổng lượt gọi nguồn thực đo theo giả định** | **3.700.000** |

Nếu baseline không cache phải gọi nguồn **40.000.000** lượt/ngày cho cùng công việc, số lượt tránh được theo ví dụ là:

\[
O_{\mathrm{avoided}} =
40\,000\,000-3\,700\,000
=\boxed{36\,300\,000\ \text{lượt/ngày}}.
\]

Con số tránh được **36,3 triệu**, không phải 37,2 triệu cache hit, vì cache vẫn phát sinh 0,9 triệu lượt gọi nguồn cho refresh, warm-up, đối soát và retry.

**Cẩn thận với nguồn đã có cache riêng:** một truy vấn SQL có thể hit database buffer pool, trong khi một truy vấn khác quét chỉ mục/tính toán nặng. Hai lần “tránh gọi nguồn” chưa chắc tiết kiệm cùng CPU hoặc I/O. Cần đo **truy vấn, chi phí biên và tài nguyên có thể giảm** theo từng loại.

## 5. Chi phí vận hành cache phải tính những khoản nào?

Cache không chỉ là tiền thuê Redis node. Một bảng **total cost of ownership (TCO)** nên bao gồm:

| Nhóm chi phí | Thành phần | Cách đo hoặc phân bổ |
| --- | --- | --- |
| **Hạ tầng Redis** | Node/instance, RAM, CPU, vùng sẵn sàng, shard, replica | Hóa đơn/cấu hình và phân bổ theo workload |
| **Persistence & durability** | AOF/RDB, backup, snapshot, I/O, restore test | Dung lượng đĩa, thời gian backup, mức bền cần thiết |
| **Network** | API ↔ Redis, Redis ↔ replica, cross-AZ/cross-region, egress | Byte/request × QPS, vị trí mạng, đơn giá theo hợp đồng |
| **JVM near cache** | Heap Caffeine, object overhead, CPU hash/serialize, GC | Heap/RSS, GC pause, số instance và chi phí tăng cấu hình |
| **Chi phí nguồn còn lại** | Cache miss, refresh, warm-up, đối soát, retry | Số request thực tế, CPU/IO/read units tương ứng |
| **Giám sát** | Logs, tracing, metric cardinality, dashboard, alert | Dữ liệu thu thập và lưu trữ, chi phí dịch vụ monitoring |
| **Vận hành** | On-call, nâng cấp, thay đổi schema, capacity planning, incident response | Giờ nhân sự có phân bổ và công việc lặp |
| **Phát triển & duy trì** | Thiết kế key, invalidation, test race, migration, rollback | Chi phí một lần được khấu hao và chi phí duy trì |
| **Rủi ro** | Sự cố cache, cache stampede, stale dữ liệu trái hợp đồng, mất doanh thu | Ước lượng riêng với giả định minh bạch; không bịa số chính xác |

Những khoản có thể đã được tính trong giá thuê dịch vụ (ví dụ replication/backup đi kèm gói quản lý) cần **tránh cộng trùng**. Nếu tính giá managed Redis đã bao gồm replica, đừng nhân đôi tiền replica lần nữa.

### Chi phí không đổi theo request

Một Redis cluster phải chạy hai hoặc nhiều node để đáp ứng availability ngay cả khi traffic thấp. Database cũng vậy: nếu đã mua hoặc thuê capacity cố định, giảm 10 triệu lượt đọc có thể **không làm hóa đơn giảm ngay**.

Vì thế cần chia rõ:

- **Chi phí cố định/đã cam kết**: node, reserved capacity, nhân sự on-call hoặc license vẫn trả khi tải giảm.
- **Chi phí thay đổi theo sử dụng**: request units, vCPU có thể autoscale, I/O, network, write amplification, log ingestion.
- **Chi phí thay đổi theo bậc**: khi tải giảm đủ để bỏ bớt shard, giảm cấu hình instance hoặc trì hoãn một đợt mở rộng.

Không nên nói “tiết kiệm 1.000 USD database/ngày” nếu hóa đơn thực tế vẫn giữ nguyên một cụm database không thể scale-down.

## 6. Chi phí nguồn **tránh được** khác chi phí trung bình

Một truy vấn không chạy có thể giúp nguồn:

- Giảm CPU, IOPS, read capacity units hoặc phí request tính theo số lượng.
- Tránh vượt giới hạn connection/worker khiến p99 tăng.
- Trì hoãn nhu cầu nâng cấp database, mở shard hoặc read replica.
- Giữ headroom cho request bắt buộc phải đi nguồn.

Nhưng nếu database đã có một khoản phí tháng cố định và không thể giảm capacity, **tiền tránh được ngắn hạn có thể rất thấp** dù CPU giảm đáng kể.

Định nghĩa:

- `c_source_avoidable`: **chi phí biên thực sự tránh được** tính trên một lượt nguồn tương đương, hoặc chi phí bậc đã chứng minh có thể loại bỏ.
- `O_avoided`: lượt nguồn giảm **sau khi trừ các truy vấn nền phát sinh bởi cache**.
- `C_cache_incremental`: toàn bộ chi phí **tăng thêm** để vận hành phương án cache so với baseline.

Phần lợi ích trực tiếp có thể được ước lượng:

\[
S_{\mathrm{direct}}=
O_{\mathrm{avoided}}\times c_{\mathrm{source\_avoidable}}.
\]

Và:

\[
\operatorname{NetBenefit}_{\mathrm{direct}}=
S_{\mathrm{direct}}-C_{\mathrm{cache\_incremental}}.
\]

**Đừng nhân số request tránh được với “giá trung bình trên mỗi query” nếu giá ấy chỉ là chi phí cố định chia cho tổng QPS.** Một phép chia có thể là chỉ số kế toán hữu ích, nhưng chưa chứng minh giảm một query sẽ giảm hóa đơn.

### Khi nguồn có nhiều loại truy vấn

Một query nguồn đơn giản và một query tổng hợp lớn không nên được tính cùng đơn giá. Hãy phân tầng:

\[
S_{\mathrm{direct}}=
\sum_{i=1}^{n}
O_{\mathrm{avoided},i}\,c_{\mathrm{avoidable},i}.
\]

Ví dụ `i` có thể là đọc product detail, tìm kiếm full-text, truy vấn giá với nhiều join, hoặc load dashboard. Nếu cache chủ yếu hit những query rẻ nhưng miss ở query đắt, hit ratio cao **chưa chắc giảm được bao nhiêu tải thực tế**.

## 7. Ví dụ tài chính đầy đủ: hit tốt nhưng lợi nhuận ròng không lớn

Tiếp tục ví dụ **40 triệu lượt đọc/ngày** ở trên. Đây là **toàn bộ số liệu giả định để minh họa**, không phải báo giá Redis, cloud, nhân sự hay database hiện tại.

Giả định nguồn thật sự có **chi phí tránh được** bình quân:

\[
c_{\mathrm{source\_avoidable}}=
\$0.000008\ /\text{lượt nguồn tương đương}.
\]

Tiết kiệm trực tiếp:

\[
36\,300\,000\times \$0.000008
=\boxed{\$290.40/\text{ngày}}.
\]

Giả sử **chi phí tăng thêm mỗi ngày** của phương án cache là:

| Khoản | USD/ngày (giả định) | Ghi chú |
| --- | ---: | --- |
| Redis cluster, replica, dung lượng | 130 | Sau khi phân bổ đúng phần tăng thêm |
| Thêm RAM/CPU JVM cho Caffeine L1 | 25 | Chỉ tính cấu hình tăng thêm |
| Network và serialization | 15 | Không cộng trùng với phí node |
| Monitoring, bảo trì và công sức vận hành phân bổ | 55 | Bao gồm chi phí duy trì thường kỳ |
| Dự phòng chi phí sự cố có phương pháp ước lượng | 20 | Giả định minh họa, cần tách khỏi hóa đơn nếu không định giá được |
| **Tổng chi phí cache tăng thêm** | **245** | USD/ngày |

\[
\operatorname{NetBenefit}
= \$290.40-\$245.00
=\boxed{\$45.40/\text{ngày}}.
\]

Với phép quy đổi 30 ngày:

\[
\$45.40\times 30=\$1\,362.
\]

**Diễn giải đúng:** theo giả định cụ thể, tiền tiết kiệm nguồn **lớn hơn** chi phí vận hành cache khoảng 45,40 USD/ngày; đó là chênh lệch tương đối nhỏ. Kết luận có thể đảo chiều nếu chi phí nguồn thực sự tránh được thấp hơn, Redis cần thêm node, traffic giảm, tỷ lệ refresh tăng hoặc chi phí vận hành đã ước lượng thiếu.

Không xem dòng “dự phòng chi phí sự cố” như một hóa đơn có thể xác minh nếu chưa có dữ liệu lịch sử. Nên báo riêng các kịch bản **có/không có khoản rủi ro ước lượng** để quyết định minh bạch.

## 8. Tính ngưỡng hòa vốn trước khi mua thêm cache

Khi `O_avoided > 0`, chi phí biên nguồn cần đạt để cache hòa vốn là:

\[
c_{\mathrm{break-even}}=
\frac{C_{\mathrm{cache\_incremental}}}{O_{\mathrm{avoided}}}.
\]

Trong ví dụ:

\[
c_{\mathrm{break-even}}=
\frac{\$245}{36\,300\,000}
\approx \$0.00000675/\text{lượt}.
\]

Nếu chi phí nguồn thực sự tránh được thấp hơn ngưỡng này thì **tính riêng tiền trực tiếp** cache đang lỗ, trừ khi có lợi ích hiệu năng/khả năng phục vụ khác được lượng hóa hợp lệ.

### Phân tích độ nhạy

Giữ `O_avoided=36,3 triệu` lượt/ngày và `C_cache=245 USD/ngày`:

| Chi phí nguồn tránh được / lượt (USD giả định) | Tiết kiệm/ngày | Lợi ích ròng/ngày |
| ---: | ---: | ---: |
| 0,000002 | 72,60 USD | **−172,40 USD** |
| 0,000004 | 145,20 USD | **−99,80 USD** |
| 0,00000675 | 245,03 USD (xấp xỉ) | **≈ 0 USD** |
| 0,000008 | 290,40 USD | **+45,40 USD** |
| 0,000012 | 435,60 USD | **+190,60 USD** |

Với mức `0,00000675` làm tròn, sai lệch vài cent không có ý nghĩa quyết định. Điều quan trọng là **độ nhạy lớn của kết quả với “chi phí nguồn tránh được”**.

### Nếu database chưa thể giảm cấu hình?

Giả sử phần thực sự có thể tránh ngay chỉ là `0,000002` USD/lượt do cấu hình database vẫn cố định. Khi đó tiết kiệm trực tiếp chỉ **72,60 USD/ngày** và cache tốn thêm **245 USD/ngày**. Có thể vẫn giữ cache nếu nó bảo vệ p99, chịu burst hoặc giúp **tránh nâng cấp nguồn sau này**, nhưng phải ghi đây là **lý do hiệu năng/giảm rủi ro**, không trình bày như tiết kiệm hóa đơn đã xảy ra.

## 9. So riêng lợi ích khi thêm Caffeine L1 vào Redis L2

Giả sử hệ thống **đã có Redis**, và đang cân nhắc thêm near cache Caffeine.

Với 40 triệu lượt đọc/ngày và `h1=65%`, L1 tránh được khoảng:

\[
40\,000\,000 \times 0.65
=26\,000\,000\ \text{Redis lookups/ngày}.
\]

Nhưng đây **không phải 26 triệu truy vấn database tránh được**. Lợi ích tăng thêm của L1 có thể là:

- Tránh Redis GET/network/serialization của 26 triệu lượt đọc.
- Giảm tải một Redis shard nóng, có thể trì hoãn tăng số node.
- Cải thiện latency đường đọc và giảm sensitivity với Redis RTT.

Chi phí tăng thêm của L1 gồm:

- RAM cho Caffeine ở **mọi JVM** và ảnh hưởng đến heap/GC.
- CPU hashing/lookup và object allocation.
- Cơ chế invalidation L1, version/generation và xử lý mất event.
- Tăng tính phức tạp vận hành và rủi ro giữ cache cũ che Redis mới.

### Phân tích biên cho L1

Giả định phần giá trị tiền **thực sự tránh được** trên mỗi Redis lookup là `0,000001 USD`:

\[
S_{L1}=26\,000\,000 \times \$0.000001
=\$26/\text{ngày}.
\]

Nếu **chỉ** phần RAM/CPU L1 tăng thêm là 25 USD/ngày **và các khoản vận hành bổ sung khác bằng 0**, lợi ích trực tiếp khoảng **+1 USD/ngày**. Nhưng nếu thêm 10 USD/ngày cho monitoring/đồng bộ/failure cost, chênh lệch chuyển thành **−9 USD/ngày**. Các số liệu ở đây chỉ minh họa độ nhạy, không phải đơn giá thật.

Nếu Redis đang thuê cụm cố định không thể giảm node và network marginal rất nhỏ, khoản “26 USD tiết kiệm” có thể **không xuất hiện trên hóa đơn**. Khi đó lợi ích thật có thể là p99/khả năng chịu tải, cần được đánh giá bằng load test, không gọi là tiết kiệm tiền ngay.

## 10. TTL và tần suất cập nhật thay đổi cả hai vế

TTL ngắn:

- Giảm thời gian value tồn tại ở cache khi **không có invalidation**.
- Tăng miss/refresh/source QPS khi key được đọc thường xuyên.
- Có thể làm tăng CPU/network/connection pool của Redis và nguồn nếu nhiều key cùng hết hạn.

TTL dài:

- Tăng khả năng hit và giảm lượt đọc nguồn.
- Giữ nhiều entry lâu hơn, sử dụng RAM nhiều hơn và có thể gây eviction cho hot set khác.
- Tăng rủi ro dữ liệu cũ **nếu invalidation không bảo đảm**, đặc biệt khi có nhiều L1.

### Ước lượng tải làm mới một hot key

Một hot key liên tục được đọc, thời gian tải nhỏ so với TTL, không có invalidation và mỗi kỳ TTL dẫn tới một lần tải lại. Với `N` key nóng tương tự và TTL `T` giây:

\[
\text{Refresh load QPS xấp xỉ}\approx\frac{N}{T}.
\]

Nếu 12.000 hot key có TTL 120 giây, tải nạp lại lý tưởng có thể khoảng:

\[
12\,000/120=100\ \text{lần/giây}.
\]

Đây là ước lượng trong điều kiện **key đều hot, deadline phân bố đều và có coalescing phù hợp**. Nếu tất cả key được warm-up cùng lúc hoặc namespace generation chuyển đồng loạt, hàng nghìn key có thể miss/refresh cùng lúc. Mô hình `N/T` không mô tả đỉnh tải.

**Không tối ưu TTL chỉ bằng hit ratio.** Với giá chốt đơn, quyền truy cập hay tồn kho, tăng TTL để giảm tiền nhưng phục vụ bản đã mất hiệu lực là sai yêu cầu. Cần phân biệt TTL bản sao với **business validity**, sourceVersion và sự kiện invalidation.

## 11. Tỷ lệ ghi và invalidation có thể làm cache “không kịp ấm”

Một namespace thường xuyên bị cập nhật có thể không đáng cache:

1. Key được nạp vào L1/L2.
2. Source commit phiên bản mới, invalidator xóa key.
3. Request kế tiếp phải đọc nguồn và nạp lại.
4. Một update khác đến rất nhanh, làm key lại miss.

Trong trường hợp đó, cache có thể chỉ thêm:

- Một network lookup trước mọi truy vấn nguồn.
- Serialize/deserialize và put/evict liên tục.
- Event traffic/outbox/consumer.
- RAM và CPU cho entry sống ngắn.

Các metric cần đo:

| Metric | Ý nghĩa |
| --- | --- |
| `updates_per_key_per_minute` theo nhóm key | Mức độ biến động, không gắn từng key vào label |
| `valid_reads_per_write` | Có bao nhiêu lần đọc hợp lệ có thể tái sử dụng sau một cập nhật |
| `cache_entry_lifetime_ms` | Entry tồn tại đủ lâu để thu hồi chi phí ghi không? |
| `cache_evictions_by_reason` | TTL, capacity và invalidation có làm churn không? |
| `fill_to_first_hit_ms` | Entry đã tốn công fill nhưng có được sử dụng lại? |
| `one_hit_wonder_rate` | Tỷ lệ entry chỉ được đọc một lần trước eviction/invalidation |

Nếu một key đổi liên tục, nên cân nhắc **không cache, cache kết quả tổng hợp ít đổi hơn, TTL rất ngắn theo hợp đồng**, hoặc bỏ một tầng. Admission policy có thể ngăn các key không có khả năng tái sử dụng tiêu tốn RAM.

## 12. Kích thước value và bản sao: nhớ tính replication và heap

Một giá trị lớn khiến cache tốn:

- RAM để giữ **key + value + metadata**.
- Network khi fill/get/replication/refresh.
- CPU serializer/deserializer, compression và GC nếu ở Java heap.
- Disk/backup/AOF nếu Redis dùng persistence.

### Ví dụ sizing Redis L2

Giả sử:

- `200.000` entry cùng tồn tại.
- Payload đo trung bình `1,5 KiB`.
- Hệ số **ước lượng** cho key, allocator, metadata là `1,8` lần payload.
- Hai bản vật lý dữ liệu (ví dụ primary + một replica cho mỗi phần dữ liệu), **chưa tính headroom**.

\[
\begin{aligned}
\text{Payload logic} &=
200\,000\times1.5\ \text{KiB}
\approx292.97\ \text{MiB},\\
\text{Ước lượng một bản có overhead} &=
292.97\times1.8
\approx527.34\ \text{MiB},\\
\text{Hai bản vật lý} &\approx1\,054.69\ \text{MiB}.
\end{aligned}
\]

Đây là **mô hình giả định để lập ngân sách**, không phải số đo Redis thực tế. Memory của replica, fragmentation, replication buffer, client output buffer, headroom khi fork/backup và policy `maxmemory` có thể làm sizing khác đáng kể. Hãy quan sát memory theo **node**, không chỉ cộng tổng cluster.

### Ví dụ sizing Caffeine L1

Nếu 8 instance đều giữ 20.000 entry, mỗi entry đo trung bình `2,5 KiB` gồm object/key/overhead:

\[
8\times20\,000\times2.5\ \text{KiB}
=400\,000\ \text{KiB}
\approx390.63\ \text{MiB}.
\]

Đây là tổng RAM ước lượng cho **các bản local có thể trùng nhau**. Không nên so 390 MiB Caffeine với 1.055 MiB Redis rồi kết luận L1 rẻ hơn nếu RAM Java buộc phải nâng cấu hình compute instance để tránh GC/OOM. `maximumSize` của Caffeine giới hạn **số entry**, không phải byte; khi value chênh lệch lớn cần cân nhắc `maximumWeight` với weigher phù hợp và đo heap thực tế.

## 13. Network/replication có thể thay đổi điểm hòa vốn

Một cache thêm network hop khi miss và tạo lưu lượng khác:

```text
API → Redis: GET
Redis → API: serialized value
API → nguồn: cache miss / refresh
API → Redis: SET new value
Redis primary → replica: replication
Redis → backup/storage: persistence (theo cấu hình)
```

Nếu API và Redis ở **khác vùng hoặc khác khu vực tính phí**, chi phí byte truyền có thể đáng kể. Nếu API nhận value lớn rồi deserialize để lấy một trường nhỏ, near cache hoặc cache projection nhỏ hơn có thể giảm CPU/network.

Một công thức gần đúng để sizing byte, với `Q` request và `V_i` byte trả về:

\[
B_{\mathrm{read}}\approx
\sum_{i}\text{lookups}_{i}\times
(\text{bytes request}_{i}+\text{bytes response}_{i}).
\]

Nhưng băng thông trên dây còn có protocol framing, TLS, connection pooling, compression, key, header và traffic replication/write. Cần đo trực tiếp byte in/out, cross-AZ/cross-region traffic và network pricing **theo hạ tầng thực tế**, không dùng một đơn giá lấy ngẫu nhiên.

### Cache nhiều vùng

Cache vùng A có thể giảm latency người dùng ở A nhưng việc đồng bộ dữ liệu tới vùng B, invalidation xuyên vùng và replica lag tăng chi phí mạng và nhất quán. Nếu dữ liệu liên quan quyền hoặc giao dịch không được phép stale, chuyển sang local cache theo vùng có thể làm chi phí correctness lớn hơn lợi ích RTT; khi ấy cần chiến lược đọc nguồn có thẩm quyền.

## 14. Độ trễ: không lấy trung bình thay cho p99

Gọi:

- `p1`: tỷ lệ request hit L1.
- `p2`: tỷ lệ request đi qua L2 hit, tính trên **toàn bộ request**.
- `pO`: tỷ lệ request phải xuống nguồn; `p1+p2+pO=1`.
- `L1, L2, LO`: **thời gian end-to-end của từng đường**, không phải chỉ thời gian lookup riêng.

Khi đó, gần đúng cho trung bình:

\[
E[L]\approx p_1E[L_1]+p_2E[L_2]+p_OE[L_O].
\]

Ví dụ:

| Đường | Tỷ lệ | Thời gian trung bình minh họa |
| --- | ---: | ---: |
| L1 hit | 65% | 0,2 ms |
| L2 hit | 28% | 2,0 ms |
| Nguồn | 7% | 60,0 ms |

\[
E[L]\approx0.65(0.2)+0.28(2)+0.07(60)
=4.89\ \text{ms}.
\]

Nhưng **p99 của tổng phân bố không tính bằng cách lấy trung bình trọng số p99 từng đường**. Với 7% request phải xuống nguồn, percentile cao rất có thể bị chi phối bởi tail latency nguồn, timeout và queueing. Cần đo histogram của **request end-to-end** tại tải thực.

### Lợi ích latency không tự bằng tiết kiệm chi phí

Cache có thể giúp:

- Giảm p99 từ mức khó chấp nhận xuống đạt SLO.
- Tránh nguồn vượt CPU/connections và giảm nguy cơ cascading failure.
- Đáp ứng thêm request với cùng cấu hình nguồn.

Ngay cả khi không giảm ngay hóa đơn, đây vẫn có thể là lý do hợp lý để giữ cache. Nhưng hãy phát biểu **“đáp ứng SLO/tăng headroom”** thay vì tự chuyển thành một khoản tiết kiệm USD chưa chứng minh.

## 15. Correctness và staleness phải là ràng buộc, không phải giá mua bán

Một cache có thể “rất kinh tế” nếu trả một bản stale vô hạn và không bao giờ đọc nguồn. Nhưng cách làm đó thường vô giá trị vì dữ liệu sai.

| Dữ liệu | Đường đọc có thể cache | Ranh giới không được vượt |
| --- | --- | --- |
| Product description | Có thể dùng TTL/SWR theo chính sách | Nội dung đã xóa/hết hiệu lực hoặc sai tenant không được trả |
| Giá hiển thị tham khảo | Có điều kiện, có version/độ mới | Giá chốt thanh toán phải xác minh Pricing chuẩn |
| Search ranking | Có thể cache theo generation | Thay thuật toán/index mới cần version/readiness phù hợp |
| Inventory hiển thị | Có thể chấp nhận trễ có giải thích | Giữ chỗ/trừ kho phải dùng transaction nguồn |
| Số dư tài khoản | Chỉ dùng nếu hợp đồng cho phép ở màn hình | Không quyết định chuyển tiền bằng stale balance |
| Authorization/permission | Chỉ theo chính sách bảo mật rất rõ | Không dùng bản cũ để bỏ qua thu hồi quyền |

### Các chi phí correctness ít lộ trong hóa đơn

- Công phát triển invalidation sau commit, outbox/CDC, version guard và thử lỗi.
- Cần giữ nhiều thế hệ cache trong rollout/rollback.
- Tốn source QPS để đối soát và sửa cache lệch version.
- Sự cố khi Redis đã xóa nhưng Caffeine instance khác vẫn trả hit cũ.
- Cache stampede sau failover hoặc namespace generation bump.
- Chi phí xử lý quyền/tenant isolation và dữ liệu nhạy cảm.

Đôi khi cách rẻ nhất về tổng thể là **không cache một thao tác nhỏ nhưng quan trọng**, thay vì thêm lớp giao thức phức tạp để chứng minh correctness của nó.

## 16. Failure cost và khả năng hoạt động khi cache lỗi

Một Redis cluster có thể giúp nguồn bớt tải khi khỏe mạnh, nhưng chính nó cũng trở thành dependency cho API.

### Sự cố cache biến thành tải nguồn

Với `40 triệu request/ngày`, trung bình theo ngày:

\[
40\,000\,000/86\,400
\approx463\ \text{request/giây}.
\]

Đây là mức **trung bình**, không đại diện giờ cao điểm. Khi Redis L2 lỗi, các request không hit L1 có thể lập tức rơi về nguồn. Trong ví dụ `h1=65%`, tải nguồn trong trường hợp bypass Redis có thể xấp xỉ:

\[
463\times(1-0.65)\approx162\ \text{request/giây},
\]

**chưa** tính background refresh, request nhiều key hoặc concurrency burst. Khi L1 cũng lạnh do deploy, nguồn có thể nhận gần toàn bộ lưu lượng, cao hơn nhiều so với 2,8 triệu miss/ngày ở trạng thái khỏe mạnh.

Phải kiểm thử:

- Nguồn có đủ headroom khi Redis timeout/failover không?
- Circuit breaker có khiến tất cả request chuyển xuống nguồn cùng lúc không?
- Có **bulkhead/semaphore**, giới hạn queue và timeout phù hợp không?
- Có single-flight, backoff/jitter để tránh retry storm không?
- API có thể trả fallback/stale **chỉ khi hợp đồng cho phép** không?
- Khi cache trở lại, warm-up có tạo đỉnh tải thứ hai không?

Đừng giả định “cache lỗi thì đọc DB là xong” nếu DB đã được giảm cấu hình mạnh nhờ cache. Số tiền tiết kiệm được có thể đi kèm **rủi ro chịu đỉnh tải thấp hơn**, cần đánh giá như một phần của quyết định capacity.

### Định giá rủi ro một cách có trách nhiệm

Nếu muốn quy đổi incident cost, dùng **dữ liệu đã quan sát** (tần suất, thời lượng, ảnh hưởng lên người dùng, chi phí xử lý) và trình bày khoảng bất định. Không tạo một giá trị “thiệt hại một lần Redis downtime” thiếu cơ sở rồi đưa vào công thức như thể là số chính xác.

Trong nhiều tổ chức, tốt hơn là đặt **availability/error budget** làm điều kiện cứng, còn TCO chỉ dùng để chọn trong các kiến trúc đã đáp ứng điều kiện ấy.

## 17. Các bước ra quyết định: thêm cache, tối ưu hay bỏ cache?

```mermaid
flowchart TD
    A[Chọn endpoint và nguồn chuẩn] --> B{Nghiệp vụ cho phép cache?}
    B -->|Không| X[Đọc/ghi nguồn có thẩm quyền]
    B -->|Có| C[Đo workload và baseline]
    C --> D[Ước lượng valid hit, origin QPS, refresh]
    D --> E[Ước lượng chi phí tránh được và cache TCO]
    E --> F{Đáp ứng correctness/freshness/SLO?}
    F -->|Không| G[Sửa chính sách hoặc không cache]
    F -->|Có| H{Lợi ích đủ lớn so với chi phí/rủi ro?}
    H -->|Có| I[Canary, đo và rollout có giới hạn]
    H -->|Không| J[Đơn giản hóa hoặc giữ cấu hình hiện tại]
    I --> K[Theo dõi tải nguồn, latency, stale và chi phí]
```

### Quy trình thực hành

1. **Chọn một workload rõ:** ví dụ truy vấn danh mục sản phẩm theo tenant/locale.
2. **Vẽ đường đọc hiện tại:** có CDN, L1, L2, database buffer pool hoặc cache service khác không?
3. **Đo traffic và tái sử dụng:** request/key, phân bố hot set, read/write ratio, value size và burst.
4. **Đặt hợp đồng:** quyền, hard TTL, invalidation, consistency, sourceVersion và availability.
5. **Đo baseline:** nguồn QPS/query CPU/I/O, p95/p99 API, network, resource allocation.
6. **Thử chính sách cache nhỏ:** TTL, max size, admission, cache key chuẩn, negative cache có kiểm soát.
7. **Đo sau canary:** valid hit, source load thực, refresh, Redis RTT, JVM heap/GC, version mismatch.
8. **Lập mô hình TCO:** phần hạ tầng/nhân lực **tăng thêm**, chi phí nguồn **thực sự tránh được**.
9. **Phân tích độ nhạy:** hit giảm, nguồn rẻ hơn giả định, traffic lệch, write rate tăng, Redis lỗi.
10. **Quyết định:** mở rộng, giữ, giảm TTL, bỏ key lạnh hoặc xóa bớt một tầng; chuẩn bị rollback.

## 18. Mã tính nhanh hiệu quả kinh tế bằng Java

Đoạn Java 17 sau là một **calculator minh họa**, không kết nối Redis hay database. Nó tính lưu lượng qua hai tầng với một key/request, không gộp miss và giả định chi phí nguồn trung bình tránh được được nhập đúng từ số liệu tài chính.

```java
public class CacheCostEstimator {
    public record Assumptions(
        long readsPerDay,
        double validL1HitRatio,
        double validL2HitGivenL1Miss,
        long additionalOriginCallsPerDay,
        double avoidableOriginCostUsdPerCall,
        double incrementalCacheTcoUsdPerDay
    ) {}

    public record Result(
        double l1Hits,
        double redisLookups,
        double l2Hits,
        double demandOriginCalls,
        double totalOriginCalls,
        double avoidedOriginCalls,
        double savingsUsdPerDay,
        double netBenefitUsdPerDay,
        double breakEvenCostUsdPerCall
    ) {}

    public static Result estimate(Assumptions a) {
        if (a.readsPerDay() < 0 ||
            a.additionalOriginCallsPerDay() < 0 ||
            a.validL1HitRatio() < 0 || a.validL1HitRatio() > 1 ||
            a.validL2HitGivenL1Miss() < 0 ||
            a.validL2HitGivenL1Miss() > 1 ||
            a.avoidableOriginCostUsdPerCall() < 0 ||
            a.incrementalCacheTcoUsdPerDay() < 0) {
            throw new IllegalArgumentException("Invalid assumptions");
        }

        double reads = a.readsPerDay();
        double l1 = reads * a.validL1HitRatio();
        double redis = reads - l1;
        double l2 = redis * a.validL2HitGivenL1Miss();
        double originDemand = redis - l2;
        double originTotal =
            originDemand + a.additionalOriginCallsPerDay();

        // Baseline giả định: cùng workload sẽ gọi nguồn một lần/đọc.
        double avoided = reads - originTotal;
        double savings =
            avoided * a.avoidableOriginCostUsdPerCall();
        double net = savings - a.incrementalCacheTcoUsdPerDay();
        double breakEven = avoided > 0
            ? a.incrementalCacheTcoUsdPerDay() / avoided
            : Double.POSITIVE_INFINITY;

        return new Result(l1, redis, l2, originDemand,
            originTotal, avoided, savings, net, breakEven);
    }

    public static void main(String[] args) {
        Assumptions a = new Assumptions(
            40_000_000L, 0.65, 0.80, 900_000L, 0.000008, 245.0
        );
        Result r = estimate(a);
        System.out.printf("Origin calls/day: %.0f%n", r.totalOriginCalls());
        System.out.printf("Avoided calls/day: %.0f%n", r.avoidedOriginCalls());
        System.out.printf("Net USD/day: %.2f%n", r.netBenefitUsdPerDay());
        System.out.printf("Break-even USD/call: %.8f%n",
                          r.breakEvenCostUsdPerCall());
    }
}
```

Kết quả kỳ vọng theo dữ liệu nhập:

```text
Origin calls/day: 3700000
Avoided calls/day: 36300000
Net USD/day: 45.40
Break-even USD/call: 0.00000675
```

**Những giới hạn phải giữ nguyên trong báo cáo:**

- `additionalOriginCallsPerDay` gồm refresh/warm-up/retry/đối soát **đã tránh tính trùng**; nếu có single-flight/batch, hãy dùng số lệnh nguồn thực đo.
- `readsPerDay` là baseline một lần đọc nguồn trên mỗi read; hệ thống thực tế có thể khác.
- `avoidableOriginCostUsdPerCall` cần ước lượng **chi phí có thể cắt giảm**, không phải hóa đơn DB chia cho request.
- `incrementalCacheTcoUsdPerDay` phải tính tương đối với phương án đang so, không cộng toàn bộ Redis hiện có nếu chỉ thêm L1.
- Máy tính dùng `double` cho phân tích gần đúng; không dùng làm sổ quyết toán hoặc thay cho số liệu billing chính thức.
- Nếu `avoided <= 0`, phương án không tránh được lượt nguồn và công thức break-even theo đơn vị lượt nguồn không còn hữu ích; cần xem lại baseline.

## 19. Thực nghiệm: đo trước và sau mà không tự đánh lừa mình

Một A/B hoặc canary cache chỉ có giá trị nếu khác biệt đo được **do chính sách cache**, không do traffic hoặc deployment không tương đồng.

### Thiết kế đo tối thiểu

| Giai đoạn | Làm gì | Mục đích |
| --- | --- | --- |
| **Baseline** | Đo nhiều ngày, giờ thường và peak | Hiểu nguồn, traffic, độ trễ và chi phí trước thay đổi |
| **Canary** | Bật cache cho một phần instance/traffic, kiểm soát tenant/loại request | So sánh có đối chứng, tránh tác động toàn bộ |
| **Warm phase** | Ghi rõ cache cold hay warm, số lần eviction | Không báo hit ratio lúc vừa warm như mức ổn định |
| **Steady state** | Đo đủ chu kỳ TTL, update và invalidation | Phản ánh chi phí refresh và source load thực |
| **Failure drill** | Giả lập Redis timeout, shard failover, cache cold | Biết nguồn có chịu fallback hay không |
| **Rollout** | Mở rộng từng bước, chuẩn bị bypass L1/L2 | Giảm rủi ro và có dữ liệu để dừng |

**Tránh shadow traffic vô ý làm gấp đôi tải nguồn.** Nếu một canary vừa chạy đường cache mới vừa đọc nguồn để so toàn bộ response, benchmark sẽ làm tăng chính chi phí đang cố đo. Có thể dùng sampling, dữ liệu test hoặc giới hạn tỷ lệ đối soát; phải ghi nhận số request phát sinh thêm trong phân tích.

### Mẫu log/metric cho từng request

```text
cache_layer_served = L1 | L2 | ORIGIN | FALLBACK
cache_valid_hit = true | false
origin_call_reason = MISS | REFRESH | WARMUP | RECONCILE | RETRY
source_version = <version nếu có>
cache_version = <version nếu có>
cache_age_ms = <age theo lần tải thành công>
latency_ms = <end-to-end>
payload_bytes = <kích thước đo>
```

Các trường ở đây là **mô hình quan sát**, không phải tên metric chuẩn. Không gắn cache key, userId, productId hoặc sessionId vào label metric không giới hạn; chọn namespace, endpoint, tầng, nhóm tenant và lý do miss có cardinality thấp. Khi cần tra một key, dùng trace/log lấy mẫu, bảo vệ dữ liệu nhạy cảm.

## 20. Metric vận hành để so chi phí với lợi ích

| Metric / dữ liệu | Câu hỏi nó trả lời |
| --- | --- |
| `eligible_reads_total` theo endpoint/cache name | Có bao nhiêu request có thể tận dụng cache? |
| `l1_valid_hit_ratio` | Bao nhiêu request thật sự được Caffeine L1 phục vụ hợp lệ? |
| `l2_hit_ratio_given_l1_miss` | Redis còn hiệu quả trên phần miss L1 không? |
| `origin_calls_by_reason` | Bao nhiêu lần đi nguồn vì miss/refresh/retry/đối soát? |
| `source_cpu/io/connection_pool` | Giảm query có thực sự giải phóng tài nguyên nguồn? |
| `api_latency_p50/p95/p99` | Cache có cải thiện tail latency của người dùng? |
| `redis_latency_p95/p99`, `redis_qps_by_node` | Redis có shard nóng/network delay không? |
| `redis_memory_used/fragmentation/evictions` | Dung lượng L2 có bị thiếu hay lãng phí? |
| `caffeine_size/estimated_weight` | Working set và RAM L1 trên mỗi instance |
| `jvm_heap_used/gc_pause_p99` | Near cache có gây áp lực heap/GC không? |
| `value_serialized_bytes` | Value/key có lớn bất thường không? |
| `refresh_success/fail/retry` | Tiền và tải phát sinh để giữ dữ liệu mới |
| `invalidation_lag_p95/p99` | Commit tới lúc bản cũ rời đường đọc mất bao lâu? |
| `stale_response_rate/version_mismatch` | Cache có giảm tiền bằng cách trả phiên bản không hợp lệ không? |
| `cache_unavailable/fallback_origin_qps` | Khi Redis lỗi, nguồn có bị dồn tải? |
| `infrastructure_cost_by_service` | Chi phí thật của Redis, JVM, network và monitoring |
| `avoidable_origin_cost` | Chi phí nguồn nào đã có bằng chứng giảm hoặc tránh phải tăng? |

Một dashboard “Redis hit 99%” thiếu **origin load, stale rate, p99 và cost baseline** sẽ khó hỗ trợ quyết định tài chính. Tương tự, “DB CPU giảm 50%” cần liên hệ với cấu hình có thể thu nhỏ, headroom và thay đổi traffic.

## 21. Các sai lầm định giá cache thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Lấy **hit ratio × tiền DB** | Không phân biệt request rẻ/đắt, chi phí cố định/biên | Đo truy vấn nguồn tránh được và chi phí có thể giảm |
| Cộng hit ratio L1 và L2 trực tiếp | Mẫu số khác nhau | Dùng `h1 + (1−h1)h2` |
| Bỏ qua refresh/warm-up | Cache vẫn đọc nguồn ngoài đường miss | Đo `origin_calls_by_reason` |
| Chỉ tính tiền Redis primary | Bỏ RAM replica, backup, network, on-call | Lập TCO theo toàn cụm/provider |
| Bỏ qua Caffeine RAM | Tưởng L1 miễn phí vì “đã có JVM” | Đo heap/GC và chi phí nâng instance |
| Tăng TTL để tăng hit bất chấp stale | Lợi ích kỹ thuật dựa trên dữ liệu không hợp lệ | Đặt correctness/freshness làm constraint cứng |
| Đo trung bình rồi suy ra p99 | Percentile không cộng tuyến tính | Đo histogram end-to-end tại workload thật |
| Đo lúc warm nhưng bỏ cold start | Sau deploy/failover có burst miss | Thử warm-up, failure và scale-out |
| Bỏ qua giá trị key lạnh | Key một lần chiếm RAM/CPU | Admission, limit size, segment hot set |
| Quên Redis multi-AZ/network | Replication/network có thể đắt | Đo byte, topology và cấu hình thực tế |
| Giảm database quá mức | Cache lỗi gây bão truy vấn nguồn | Xác định degraded-mode capacity |
| Tuyên bố tiết kiệm nguồn cố định | Không thể giảm hóa đơn ngay | Ghi nhận headroom/capacity deferral riêng |
| Thử nghiệm sinh traffic đối soát không kiểm soát | Phép đo tự tăng tải nguồn | Sampling, giới hạn concurrency, ghi rõ overhead |
| Bỏ qua lỗi phân quyền hoặc lost invalidation | Một hit sai có thể đắt hơn nhiều hit đúng | Version, source validation, fault tests |

## 22. Kiểm thử hiệu năng và chi phí dưới các tình huống xấu

Một load test chỉ trên đường cache hit nóng thường cho kết quả quá đẹp. Bộ kiểm thử cần có:

1. **Baseline không cache mới:** đo nguồn QPS/CPU/p95/p99, số connection, network và chi phí thực.
2. **L1 warm, L2 warm:** xác nhận đường L1 hit không gọi Redis, đường L2 hit không gọi nguồn.
3. **Cold start:** xóa L1, sau đó xóa cả L1/L2; xem nguồn QPS, tail latency và thời gian warm-up.
4. **TTL đồng loạt:** nhiều key đủ tuổi cùng lúc; đo refresh concurrency, single-flight và retry.
5. **Write-heavy/invalidation:** cập nhật cùng một nhóm key thường xuyên; đo fill-to-first-hit và churn.
6. **Redis shard nóng:** dùng key phân bố lệch/tenant lớn; kiểm tra p99, CPU theo shard và hash-tag policy.
7. **Redis timeout/failover:** xác minh giới hạn fallback origin QPS và khả năng trả stale hợp lệ.
8. **Caffeine GC pressure:** tăng L1 size/weight, đo heap/RSS và GC pause p99.
9. **Stale refill race:** reader load v7, writer commit v8 và invalidate, reader put trễ; guard không được để bản sai quay lại.
10. **Replica lag:** nguồn phụ trả v7 trong khi primary v8; không tính refresh v7 là dữ liệu đủ mới nếu cần v8.
11. **Canary rollback:** tắt L1 → Redis QPS tăng; tắt Redis → DB QPS tăng; đo capacity của tầng sau.
12. **Tenant isolation:** cùng ID ở tenant khác phải trả đúng value; không cắt chi phí bằng key thiếu ngữ cảnh.
13. **Negative caching:** nhiều request vào ID không tồn tại, rồi nguồn tạo record; không giữ NOT_FOUND sai.
14. **Cache quá nhỏ:** tăng eviction, hit giảm; đo xem giảm tiền RAM có làm tải nguồn đắt hơn.
15. **Khả năng vận hành:** bơm lỗi consumer outbox/invalidation, đo backlog, commit-to-invalidation lag và source load bổ sung.

### Bảng tiêu chí PASS/FAIL

| Phương diện | Điều kiện PASS |
| --- | --- |
| Correctness | Không phục vụ entry đã bị từ chối bởi quyền, hard deadline hoặc version floor theo hợp đồng |
| Latency | p95/p99 API đạt SLO tại traffic bình thường **và** peak |
| Origin protection | Source QPS/CPU giảm như dự kiến; không bị bão miss khi lỗi |
| Capacity | Redis/heap/GC nằm trong ngân sách có headroom |
| Economics | Chi phí tăng thêm và chi phí nguồn thực sự tránh được được đo theo cùng kỳ |
| Reliability | Có thể failover/bypass/rollback mà không mất bất biến nghiệp vụ |
| Operational clarity | Có dashboard và nguyên nhân miss/invalidation/refresh truy vết được |

## 23. Bài tập thực hành: có nên mua thêm Redis và Caffeine?

Một nền tảng thương mại điện tử có 10 API instance. Đường đọc sản phẩm và danh mục nhận **40 triệu lượt/ngày**. Hệ thống hiện tại đọc database trực tiếp ở các endpoint này; đội ngũ đang cân nhắc Redis L2 và Caffeine L1.

Những giả định phục vụ bài tập:

| Thông số | Giá trị giả định |
| --- | ---: |
| Lượt đọc đủ điều kiện/ngày | 40.000.000 |
| Valid Caffeine L1 hit ratio | 65% |
| Valid Redis L2 hit ratio trên L1 miss | 80% |
| Source calls cho refresh/warm-up/retry/đối soát | 900.000/ngày |
| Chi phí nguồn thực sự tránh được | 0,000008 USD/lượt |
| Tổng Redis + L1 + network + ops + risk tính tăng thêm | 245 USD/ngày |
| L1 entry mục tiêu / instance | 20.000 |
| Kích thước ước lượng một L1 entry | 2,5 KiB |

**Yêu cầu:**

1. Tính **Caffeine L1 hit**, **Redis GET**, **Redis hit** và **origin miss**; giải thích vì sao không cộng 65% với 80%.
2. Tính tổng origin calls sau khi thêm cache, bao gồm 900.000 lượt nền, rồi tính lượt nguồn tránh được.
3. Tính chi phí nguồn tránh được/ngày, TCO tăng thêm và lợi ích ròng/ngày.
4. Tính `c_break-even`; thay chi phí nguồn tránh được bằng `0,000004` USD/lượt và đánh giá kết luận có đảo chiều không.
5. Nếu database hiện là một cluster cố định **không thể giảm cấu hình**, khoản “tiết kiệm truy vấn” có tự thành tiền tiết kiệm trên hóa đơn không?
6. Tính RAM L1 lý thuyết cho 10 instance theo kích thước đề bài; nêu overhead/GC/headroom cần đo thêm.
7. Nếu Redis L2 lỗi, L1 vẫn hit 65%, nguồn phải gánh thêm bao nhiêu lượt đọc/ngày theo mô hình đơn giản? Tại peak có rủi ro gì?
8. Tại sao kết quả p99 của hệ thống không thể tính bằng trung bình p99 ba tầng? Cần đo histogram nào?
9. Nếu Catalog cập nhật mô tả 10.000 sản phẩm cùng lúc, invalidation có thể làm chi phí tăng như thế nào? Nêu biện pháp single-flight/warm-up.
10. Thiết kế một canary một tuần, gồm traffic peak/cold start/failure drill và các metric tài chính, độ mới, QPS, memory, GC.
11. Nếu thêm L1 làm giảm Redis GET nhưng tăng GC p99 và không thể bỏ shard Redis, có nên giữ L1 chỉ vì hit ratio cao? Đề xuất tiêu chí quyết định.
12. Với Checkout, vì sao không chốt giá trực tiếp từ bản cached chỉ để tránh truy vấn Pricing?

**Gợi ý:** L1 hit 26 triệu, Redis GET 14 triệu, Redis hit 11,2 triệu, demand origin miss 2,8 triệu. Tổng origin calls có thêm 0,9 triệu nền là 3,7 triệu; tránh được 36,3 triệu. Với `0,000008` USD/lượt, lợi ích nguồn `290,40` USD/ngày và lợi ích ròng `45,40` USD/ngày theo giả định. Khi nguồn chưa thể giảm capacity, phải tách **tiền hóa đơn thực giảm** khỏi **headroom/latency được cải thiện**.

## 24. Checklist ra quyết định

- [ ] Baseline là hệ thống thực tế đang chạy, không so với một phương án tưởng tượng không còn phù hợp.
- [ ] Đã xác định nguồn chuẩn, endpoint đủ điều kiện cache và ranh giới dữ liệu không được stale.
- [ ] Hit ratio L1/L2 có mẫu số đúng, chỉ tính **valid hit**.
- [ ] Source QPS tính cả miss, refresh, warm-up, đối soát, retry và hiệu quả single-flight.
- [ ] Truy vấn nguồn được chia theo loại/độ đắt, không dùng một giá trung bình vô căn cứ.
- [ ] Đã chứng minh phần **chi phí nguồn tránh được**, không chỉ CPU giảm trên cluster cố định.
- [ ] Cache TCO có Redis, replica, RAM/GC JVM, network, monitoring, maintenance và rủi ro.
- [ ] Không cộng trùng chi phí provider đã bao gồm trong node/managed service.
- [ ] Đã tính break-even và độ nhạy theo traffic, hit, TTL, source cost, source freshness và invalidation rate.
- [ ] Đã size RAM theo node/instance và payload + overhead + replication + headroom.
- [ ] Có thử nghiệm p95/p99 end-to-end, không suy percentile bằng trung bình.
- [ ] Có kiểm soát stale refill, nguồn replica trễ, invalidation hậu commit và lỗi nhiều instance.
- [ ] Cache failure không làm nguồn sập vì fallback không giới hạn.
- [ ] Canary có đối chứng, cold/warm phase, burst và lỗi thật/simulated theo an toàn.
- [ ] Đã đo version mismatch, stale response, invalidation lag và tenant isolation.
- [ ] Có quyết định giữ, tinh chỉnh hoặc bỏ cache dựa trên **giá trị ròng + ràng buộc đúng đắn/SLO**, không chỉ hit ratio.
- [ ] Có kế hoạch rollback/bypass L1 hoặc L2 và dự toán tải của tầng sau khi tắt cache.

## Kết luận

**Cache chỉ tạo giá trị vận hành khi lợi ích tránh tải nguồn và cải thiện chất lượng phục vụ lớn hơn chi phí sở hữu bản sao.** Một tỷ lệ hit cao không tự đồng nghĩa giảm tiền: phải tính đúng các tầng Caffeine/Redis, lượng nguồn còn bị gọi bởi refresh và retry, chi phí nguồn thực sự có thể cắt giảm, bộ nhớ/replication/network, GC và công vận hành. Công thức break-even cho điểm khởi đầu, còn canary, thử lỗi và quan sát latency/source QPS mới chứng minh hiệu quả trong thực tế. Quan trọng hơn, không được mua hiệu năng bằng dữ liệu sai: TTL, invalidation, version, phân quyền và quyết định ở nguồn chuẩn phải tiếp tục đáp ứng hợp đồng nghiệp vụ.
