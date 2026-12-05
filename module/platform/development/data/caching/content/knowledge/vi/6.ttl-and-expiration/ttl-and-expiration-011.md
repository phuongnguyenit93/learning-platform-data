# Đánh giá đánh đổi giữa TTL ngắn, tỷ lệ trúng và tải nguồn

**TTL (Time to Live)** kiểm soát thời gian một mục cache được sử dụng trước khi phải nạp lại hoặc xác nhận lại. Giảm TTL thường khiến hệ thống kiểm tra nguồn dữ liệu thường xuyên hơn, từ đó có cơ hội phản ánh thay đổi nhanh hơn; nhưng cũng làm **tỷ lệ cache hit giảm**, **cache miss tăng** và **tải nguồn dữ liệu tăng**. Tăng TTL thường đem lại xu hướng ngược lại. Không thể chọn TTL chỉ bằng câu “đặt 5 phút cho an toàn” hoặc “đặt 10 giây để dữ liệu luôn mới”.

Bài học thuộc chương **TTL và hết hạn** của module **DATA_CACHING**. Trọng tâm là **đánh giá định lượng** giữa TTL, tỷ lệ trúng, latency, QPS tới nguồn, chi phí tài nguyên và nguy cơ dữ liệu cũ. Ta sẽ dùng mô hình đơn giản để ước lượng, rồi chuyển sang phép đo thực tế với **Caffeine, Redis và Spring Cache**, kết hợp cache key, eviction, invalidation, chống cache stampede và cache phân tán. Mục tiêu cuối cùng là **giảm độ trễ và tải nguồn trong khi vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**.

## 1. Đừng tối ưu TTL theo một chỉ số duy nhất

Hãy xét một API đọc mô tả sản phẩm:

```text
GET /products/p-42

Luồng đọc: App -> Redis -> PostgreSQL
TTL hiện tại: 60 giây
```

Nếu rút TTL từ 60 xuống 5 giây, có thể xảy ra:

- **Tốt:** mô tả được cập nhật ở PostgreSQL có cơ hội xuất hiện trong cache sớm hơn, khi lần đọc sau TTL dùng nguồn đủ mới.
- **Không tốt:** cùng một sản phẩm bị nạp lại nhiều lần hơn; tỷ lệ miss và QPS tới PostgreSQL tăng.
- **Không tốt:** lần đọc ngay sau khi hết hạn phải chờ tải từ nguồn, làm tăng latency đuôi (p95/p99) nếu xảy ra thường xuyên.
- **Rủi ro vận hành:** nhiều key cùng hết hạn có thể tạo **cache stampede**, nhất là giờ cao điểm.
- **Giới hạn:** TTL 5 giây vẫn **không bảo đảm dữ liệu mới tuyệt đối** nếu đọc từ replica trễ, tầng cache khác lưu bản cũ hoặc có cơ chế phục vụ stale.

Kéo TTL từ 60 giây lên 10 phút có thể tăng hit rate, nhưng nếu bất ngờ cần thu hồi một giá trị sai, bản cũ có thể tồn tại lâu hơn khi invalidation không hoạt động.

Vì vậy, TTL là một quyết định **đa mục tiêu**:

| Mục tiêu | TTL ngắn thường tác động ra sao? | TTL dài thường tác động ra sao? |
| --- | --- | --- |
| **Hit rate** | Giảm, nếu các điều kiện khác giữ nguyên | Tăng rồi bão hòa; không thể vượt giới hạn do eviction, lỗi hoặc mẫu truy cập |
| **Miss rate, tải nguồn** | Tăng do cần nạp lại thường xuyên hơn | Giảm nếu các mục được tái sử dụng |
| **Latency trung bình** | Có thể tăng vì nhiều lượt đọc nguồn hơn | Có thể giảm vì nhiều cache hit hơn |
| **Latency p95/p99** | Dễ bị ảnh hưởng bởi miss storm/nguồn chậm | Thường cải thiện khi miss ít hơn, nhưng không bảo đảm |
| **Rủi ro phục vụ bản cũ** | Có thể giảm khoảng chờ tái xác nhận | Có thể tăng nếu nguồn thay đổi trong thời gian mục còn hạn |
| **Bộ nhớ cache** | Có thể ít mục sống đồng thời hơn | Có thể giữ nhiều mục hơn; vẫn có eviction sớm |
| **Chi phí refresh/serialization** | Có thể tăng | Có thể giảm |
| **Khả dụng khi nguồn lỗi** | Các mục dễ hết hạn trong sự cố | Có thể còn nhiều mục chưa hết hạn; sau hạn phải theo chính sách lỗi |

Từ “thường” rất quan trọng: một key không bao giờ được đọc lại sẽ **không tăng hit rate** dù TTL là một giờ; một key cực nóng có thể đạt hit rate cao ngay với TTL vài giây.

## 2. Hiểu chính xác “hit rate” và “tải nguồn”

Các thuật ngữ thường dùng:

- **Cache hit:** yêu cầu tìm được giá trị hợp lệ tại cache và dùng giá trị đó, không cần đọc nguồn cho yêu cầu này.
- **Cache miss:** không có giá trị phù hợp trong cache. Miss có thể do chưa nạp, hết TTL, eviction, invalidation hoặc lỗi deserialize.
- **Hit rate:** số yêu cầu cache hit chia tổng số lượt truy vấn cache trong cùng phạm vi đo.
- **Miss rate:** số yêu cầu cache miss chia tổng số lượt truy vấn cache; với cách phân loại chỉ có hit/miss, \(\text{miss rate}=1-\text{hit rate}\).
- **Source QPS:** số lượt truy vấn thực sự tới nguồn mỗi giây. Một miss có thể dẫn tới **0, 1 hoặc nhiều** truy vấn nguồn tùy cơ chế single-flight, batch, retry, cache nhiều tầng và fallback.
- **Miss penalty:** chênh lệch chi phí/độ trễ giữa một lượt hit và một lượt cần nạp nguồn.

Ví dụ, một request miss ở Caffeine L1 nhưng hit ở Redis L2 **không** làm PostgreSQL chịu tải. Vì vậy, cần phân biệt hit/miss **theo từng tầng** và tải thực sự tại kho chính.

```mermaid
flowchart LR
    U[Request] --> L1{Caffeine L1}
    L1 -->|Hit| R[Trả kết quả]
    L1 -->|Miss| L2{Redis L2}
    L2 -->|Hit| F[Nạp L1 rồi trả]
    L2 -->|Miss| DB[(PostgreSQL)]
    DB --> P[Nạp Redis và Caffeine]
    P --> R
    F --> R
```

Một hit rate 95% tại Redis không nói được gì về số request bypass Redis để đọc thẳng database; tương tự, hit rate cao không chứng minh dữ liệu đúng. Hãy luôn ghi rõ **mẫu đo và ranh giới đo**.

## 3. Mô hình định lượng đơn giản cho một key

Để xây trực giác, giả định:

1. Chỉ xét **một cache và một key**, không có tầng cache khác.
2. Lượt đọc tới key là quá trình Poisson với tần suất trung bình \(\lambda\) request/giây.
3. Cache dùng **expire-after-write** với TTL cố định \(T\) giây.
4. Một miss đọc nguồn ngay và nạp cache thành công, bắt đầu một chu kỳ TTL mới.
5. Không có invalidation, eviction, lỗi, request đồng thời tại ranh giới hết hạn hoặc phục vụ stale sau TTL.

Trong mỗi chu kỳ, một miss nạp cache, sau đó các lượt đọc trong \(T\) giây là hit. Khi hết hạn, cache chờ tới **lượt đọc đầu tiên tiếp theo** để nạp lại. Với giả định Poisson:

\[
\text{Số hit kỳ vọng trong một chu kỳ}=\lambda T
\]

\[
\boxed{H(T)=\frac{\lambda T}{1+\lambda T}}
\]

\[
\boxed{M(T)=1-H(T)=\frac{1}{1+\lambda T}}
\]

\[
\boxed{Q_{\text{source}}(T)=\lambda M(T)=\frac{\lambda}{1+\lambda T}}
\]

Trong đó \(H\) là **tỷ lệ hit theo request**, \(M\) là tỷ lệ miss và \(Q_{\text{source}}\) là số lần nạp nguồn trung bình/giây cho key này. Các công thức là **ước lượng mô hình**, không phải quy luật áp dụng nguyên xi cho production.

### Ví dụ: một key được đọc 0,2 lần/giây

Giả định mỗi 5 giây có trung bình một lượt đọc, tức \(\lambda=0{,}2\) request/giây, không có invalidation hoặc eviction.

| TTL \(T\) | \(\lambda T\) | Hit rate mô hình | Miss rate | Truy vấn nguồn/giờ (xấp xỉ) |
| --- | ---: | ---: | ---: | ---: |
| **5 giây** | 1 | 50,0% | 50,0% | **360** |
| **10 giây** | 2 | 66,7% | 33,3% | **240** |
| **30 giây** | 6 | 85,7% | 14,3% | **103** |
| **60 giây** | 12 | 92,3% | 7,7% | **55** |
| **120 giây** | 24 | 96,0% | 4,0% | **29** |

Ví dụ, \(T=30\) giây:

\[
H=\frac{0{,}2\times30}{1+0{,}2\times30}
=\frac{6}{7}\approx85{,}7\%
\]

\[
Q_{\text{source}}=\frac{0{,}2}{7}\approx0{,}0286
\text{ lượt/giây}\approx103\text{ lượt/giờ}
\]

**Diễn giải:** tăng TTL từ 5 lên 30 giây giúp giảm tải nguồn mô hình khoảng 360 xuống 103 lượt/giờ cho key này; nhưng tăng từ 60 lên 120 giây chỉ giảm tiếp từ khoảng 55 xuống 29 lượt/giờ. Hiệu quả biên có xu hướng giảm dần khi TTL lớn.

### Vì sao mức lợi ích không tuyến tính?

Đạo hàm theo TTL của tỷ lệ hit trong mô hình:

\[
\frac{dH}{dT}=\frac{\lambda}{(1+\lambda T)^2}
\]

Đạo hàm dương nhưng **giảm dần** khi \(T\) tăng. Điều này giúp giải thích vì sao kéo TTL thêm 10 giây ở key có TTL 1 giây có thể tạo khác biệt lớn, nhưng kéo từ 1 giờ lên 1 giờ 10 phút ở cùng lưu lượng có thể rất ít lợi ích.

## 4. Tham số quan trọng hơn TTL: độ nóng của key

Cùng TTL, hai khóa có tần suất đọc khác nhau sẽ có hit rate rất khác.

Với \(T=30\) giây:

| Tần suất đọc \(\lambda\) | Tương đương | Hit rate mô hình |
| --- | --- | ---: |
| 0,001 req/s | Khoảng 1 lượt mỗi 1.000 giây | ~2,9% |
| 0,01 req/s | Khoảng 1 lượt mỗi 100 giây | ~23,1% |
| 0,1 req/s | Khoảng 1 lượt mỗi 10 giây | 75,0% |
| 1 req/s | Khoảng 1 lượt mỗi giây | ~96,8% |
| 10 req/s | Khoảng 10 lượt mỗi giây | ~99,7% |

Một key rất ít được đọc lại có thể không đáng cache, bất kể TTL dài. Trong khi đó, một key nóng đạt hit rate rất cao ngay cả với TTL tương đối ngắn.

### Phân bố truy cập lệch và hiệu ứng “long tail”

Trong hệ thống thật, truy cập thường không phân bố đều: một số sản phẩm, tài khoản hoặc cấu hình được đọc rất nhiều; phần lớn key được đọc rất ít. Hãy phân tích:

- **Top N khóa nóng:** đóng góp bao nhiêu phần trăm tổng lượt đọc và tải nguồn?
- **Khóa ít truy cập:** được đọc lại bao nhiêu lần trong cửa sổ TTL?
- **Số lượng key khác nhau mỗi phút:** có biến động rất lớn do bot, import hoặc người dùng mới?
- **Tỷ lệ miss theo loại tài nguyên:** hồ sơ người dùng, sản phẩm, bảng cấu hình và danh sách tổng hợp có hành vi khác nhau không?

**TTL theo loại dữ liệu hoặc nhóm key** thường có ý nghĩa hơn một TTL toàn hệ thống. Tuy nhiên, đừng gắn TTL riêng cho từng ID bằng các quy tắc phức tạp nếu chưa có phép đo chứng minh lợi ích.

### Phân biệt hai kiểu TTL khi dùng mô hình

Công thức ở mục trước áp dụng cho **expire-after-write** với request Poisson và miss-triggered reload. Nếu dùng **expire-after-access** và TTL được gia hạn trên mỗi lượt đọc, xác suất một lượt đọc đến sau khoảng cách lớn hơn \(T\) trong Poisson là \(e^{-\lambda T}\). Khi điều kiện giả định phù hợp:

\[
H_{\text{expire-after-access}}\approx1-e^{-\lambda T}
\]

Hai công thức khác nhau vì **ngữ nghĩa TTL khác nhau**. Expire-after-access có thể giữ key nóng tồn tại rất lâu, nhưng **không áp đặt giới hạn tuổi kể từ lần xác nhận nguồn**. Không nên chọn expire-after-access chỉ để cải thiện hit rate khi yêu cầu dữ liệu phải được xác nhận lại định kỳ.

## 5. TTL dài làm tăng nguy cơ stale như thế nào?

Để phân tích độ mới, bổ sung giả định rằng thay đổi dữ liệu nguồn xảy ra độc lập theo một quá trình Poisson với tần suất trung bình \(\mu\) thay đổi/giây. Không có invalidation; trong thời gian mục còn hạn, có thể đã có thay đổi nguồn nhưng cache chưa biết.

Giả định thêm mỗi lần nạp cache nhận được **phiên bản nguồn mới nhất** và không có lỗi hay race. Với **expire-after-write** và lưu lượng đọc Poisson độc lập, tuổi của mục tại một lượt **cache hit** có phân bố đều trên khoảng từ 0 tới \(T\) trong mô hình ổn định. Xác suất đã có ít nhất một thay đổi nguồn khi tuổi mục là \(a\) là:

\[
P(\text{nguồn đã đổi}\mid\text{age}=a)=1-e^{-\mu a}
\]

Trung bình trên các lượt hit:

\[
\boxed{
P(\text{stale}\mid\text{cache hit})
\approx1-\frac{1-e^{-\mu T}}{\mu T}
}
\]

Với \(\mu=0\), xác suất bằng 0; với \(\mu T>0\) nhỏ, công thức xấp xỉ \(\mu T/2\).

### Ví dụ giá tham khảo thay đổi trung bình mỗi 120 giây

Giả định \(\mu=1/120\) thay đổi/giây, độc lập với lượt đọc, và nạp từ nguồn chính:

| TTL | Tỷ lệ cache hit mô hình khi \(\lambda=0{,}2\) req/s | Xác suất đã có thay đổi nguồn tại một hit (xấp xỉ) |
| --- | ---: | ---: |
| 5 giây | 50,0% | **2,1%** |
| 30 giây | 85,7% | **11,5%** |
| 60 giây | 92,3% | **21,3%** |

Đây là **xác suất hit đang giữ một phiên bản trước thay đổi**, không phải toàn bộ request và không phải tỷ lệ lỗi giao dịch. Chỉ số thực sẽ khác nếu có invalidation, phân bố truy cập không Poisson, nguồn đọc bị trễ, dữ liệu thay đổi theo giờ hoặc TTL bị reset do refresh.

Bảng cho thấy một đánh đổi cụ thể: **tăng TTL từ 30 lên 60 giây** giúp hit rate tăng khoảng **6,6 điểm phần trăm** trong mô hình nhưng tăng khả năng hit đang mang giá trị trước thay đổi. Quyết định có đáng hay không phải dựa vào hậu quả nghiệp vụ của bản cũ.

### TTL không được quyết định bằng xác suất nếu cần giới hạn cứng

Nếu nghiệp vụ yêu cầu “một thay đổi trạng thái thanh toán phải được phản ánh ngay trước khi quyết định cuối cùng”, một xác suất stale thấp vẫn **không đủ**. Đường giao dịch cần xác minh tại hệ thống có thẩm quyền, đồng bộ phiên bản hoặc một cơ chế cưỡng chế tương đương; hit rate không thể thay thế tính đúng đắn.

## 6. Tổng latency phụ thuộc hit, miss và độ trễ nguồn

Ở mức mô hình trung bình đơn giản, giả sử:

- \(L_h\): latency một lượt cache hit.
- \(L_m\): latency của một lượt miss, bao gồm đọc nguồn và nạp lại cache.
- \(H\): tỷ lệ hit.

Khi không có nhánh khác:

\[
E[L]\approx H\,L_h+(1-H)\,L_m
\]

Ví dụ, \(L_h=2\text{ ms}\), \(L_m=80\text{ ms}\):

| TTL theo bảng ở mục 3 | Hit rate | Latency trung bình mô hình |
| --- | ---: | ---: |
| 5 giây | 50,0% | **41,0 ms** |
| 30 giây | 85,7% | **13,1 ms** |
| 60 giây | 92,3% | **8,0 ms** |

**Cảnh báo:** công thức kỳ vọng chỉ nói về **giá trị trung bình** khi \(L_h,L_m\) được coi cố định. Nó **không** cho phép lấy trung bình cộng p95/p99 hit và p95/p99 miss để suy ra p95/p99 toàn hệ thống. Phân vị phụ thuộc phân phối độ trễ, tần suất miss và mức độ tranh chấp tài nguyên.

Ngoài ra, nếu TTL quá ngắn làm tăng QPS nguồn vượt khả năng đáp ứng, \(L_m\) có thể **tăng mạnh** do queue, lock, CPU hoặc I/O; lúc đó mô hình với \(L_m=80\text{ ms}\) cố định **không còn đúng**.

### Bài toán tải nguồn và khả năng chịu tải

Giả sử tổng lưu lượng đọc là 10.000 req/s. Với hit rate 95% tại tầng cuối trước database và không có retry/coalescing, tải dự kiến tới nguồn khoảng:

\[
10.000\times(1-0{,}95)=500\text{ QPS}
\]

Nếu hit rate giảm xuống 80%, tải nguồn có thể thành:

\[
10.000\times(1-0{,}80)=2.000\text{ QPS}
\]

Chỉ giảm hit rate **15 điểm phần trăm** đã khiến **số miss tăng bốn lần**. Nếu database chỉ chịu được 1.000 QPS an toàn, một đợt giảm hit rate có thể tạo quá tải nghiêm trọng.

**Lưu ý:** không phải mọi cache miss đều là một SQL query. Để dùng phép tính này, cần biết cache đang đo là tầng nào, truy vấn nguồn có được batch/coalescing không, có retry không và bao nhiêu SQL được phát cho mỗi miss.

## 7. Khi TTL ngắn tạo cache stampede

TTL ngắn không chỉ tăng số lần miss trung bình. Nó còn làm nhiều key có khả năng hết hạn cùng lúc hoặc nhiều request cùng tranh nhau nạp một key nóng.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Redis
    participant D as Database
    A->>C: GET key -> expired
    B->>C: GET key -> miss
    A->>D: SELECT key
    B->>D: SELECT key
    D-->>A: Value
    D-->>B: Value
    A->>C: SET value EX 15
    B->>C: SET value EX 15
    Note over D: Hai lần truy vấn nguồn cho cùng một key
```

Với 1.000 lượt đọc/giây cho một key, khi key hết hạn, chỉ cần nhiều request đồng thời cùng thấy miss trước khi lần load đầu hoàn tất là nguồn đã chịu tải đột biến.

### Các biện pháp chống bùng nổ tải

1. **Single-flight theo key:** gộp các request đồng thời thành một lần load trong cùng tiến trình.
2. **Distributed coordination nếu cần:** khi nhiều instance chia Redis, lock có TTL hoặc cơ chế cấp quyền nạp cache cần tính đến crash, fencing token và request cũ ghi đè.
3. **Refresh trước hạn cho key nóng:** nạp sớm có kiểm soát khi vẫn còn được phép phục vụ giá trị cũ.
4. **Giới hạn tải nguồn:** semaphore, pool, queue hữu hạn, timeout, retry/backoff; không để miss vô hạn làm database nghẽn.
5. **TTL jitter:** phân tán thời điểm hết hạn khi nhiều key được nạp cùng lúc, nhưng không vượt giới hạn tuổi cứng của nghiệp vụ.
6. **Prewarm có chọn lọc:** chỉ nạp trước key có xác suất đọc cao, thay vì toàn bộ dữ liệu.

Ví dụ nếu TTL danh nghĩa tối đa 30 giây và nghiệp vụ **không cho phép vượt 30 giây**, jitter có thể chọn **24–30 giây**, không phải **30–36 giây**. Khi đặt jitter, cần xác định phân bố mới, tỷ lệ miss và độ mới, không chỉ nhìn biểu đồ tải mượt hơn.

### Stale-while-revalidate không miễn phí

Phục vụ bản cũ trong lúc nạp lại có thể tránh cho nhiều request phải chờ nguồn. Nhưng nếu yêu cầu có **hard freshness deadline**, sau mốc này không được phục vụ bản cũ, kể cả khi refresh chưa xong. Lỗi refresh không được âm thầm gia hạn deadline vô hạn.

## 8. TTL ngắn có thể gây phản tác dụng ở cache nhiều tầng

Xét:

```text
Caffeine L1: TTL 10 giây
Redis L2:    TTL 30 giây
PostgreSQL:  nguồn chính
```

Giảm TTL của L1 từ 30 xuống 10 giây **không đồng nghĩa** PostgreSQL chịu tải gấp ba: nếu Redis L2 vẫn hit, lượt miss ở L1 chỉ làm tăng tải Redis, không tăng tải PostgreSQL. Nhưng điều này cũng không chứng minh độ mới của dữ liệu tăng, vì L1 có thể **nạp lại bản cũ từ Redis**.

Ví dụ:

```text
T=0s    L1 và L2 chứa phiên bản v1
T=1s    DB commit phiên bản v2
T=10s   L1 hết hạn, lại lấy v1 từ L2; tuổi L1 reset
T=20s   L1 hết hạn, lại lấy v1 từ L2; tuổi L1 reset
T=30s   L2 hết hạn; một số bản v1 ở L1 có thể vẫn sống gần T=40s
```

Trong mô hình này, **độ trễ phản ánh dữ liệu mới lớn hơn TTL của Redis** vì L1 được nạp lại từ L2 ngay trước khi L2 hết hạn. Không được lấy `min(TTL_L1, TTL_L2)` làm giới hạn độ cũ.

Một thiết kế tốt cần xác định:

- Từng TTL bắt đầu từ **khi nào**: lúc tải từ nguồn hay lúc copy từ tầng dưới?
- Có metadata về lần **xác nhận với nguồn có thẩm quyền** không?
- Invalidation sau commit có lan tới cả L1 và L2 không?
- Nếu Redis L2 đọc từ replica trễ, việc reset TTL có được giới hạn không?
- Khi L2 lỗi, API có phục vụ stale từ L1? Có hard deadline không?

Với nhiều tầng, nên **đo miss/hit theo từng lớp** và **QPS thực tới database**, không suy luận chỉ từ TTL cấu hình.

## 9. Kết hợp TTL với invalidation thay vì chọn một trong hai

Một câu hỏi thường gặp: nếu có sự kiện `ProductChanged` thì có cần TTL không?

**Thường vẫn có.** Invalidation chủ động giúp giảm thời gian phản ánh thay đổi, còn TTL là đường dự phòng khi sự kiện bị chậm, mất hoặc consumer không xử lý được. Ngược lại, TTL không thay thế invalidation khi cần phản ánh thay đổi nhanh hơn thời hạn cache.

```mermaid
flowchart LR
    A[Thay đổi commit tại nguồn] --> B[Thông báo thay đổi]
    B --> C[Invalidate các cache key phụ thuộc]
    C --> D[Request sau đó nạp bản mới]
    A --> E[TTL dự phòng khi thông báo bị mất]
    E --> D
```

Các lưu ý:

- **Sau commit:** đừng xóa cache trước khi giao dịch nguồn commit rồi để reader nạp lại phiên bản cũ.
- **Race stale-fill:** một reader đã đọc bản cũ có thể ghi vào cache sau khi sự kiện xóa xảy ra. TTL ngắn hạn chế hậu quả, nhưng cam kết mạnh hơn cần kiểm tra version/generation hoặc cơ chế đồng bộ phù hợp.
- **Khóa dẫn xuất:** thay đổi giá có thể ảnh hưởng key chi tiết, kết quả tìm kiếm, danh sách phân trang và tổng hợp; TTL riêng của mỗi vùng phải được thiết kế cùng bản đồ invalidation.
- **Sự kiện tin cậy:** khi không được phép bỏ sót, cân nhắc transactional outbox, retry/idempotency và xử lý sai thứ tự.
- **Read replica:** xóa đúng key nhưng nạp từ replica chưa theo kịp primary vẫn tạo giá trị cũ.

Nhờ invalidation đáng tin cậy, một TTL **dài hơn** có thể giảm miss mà vẫn đáp ứng yêu cầu độ mới thường ngày. Nhưng cần đo **trường hợp sự kiện mất** để xem TTL dự phòng dài bao nhiêu còn chấp nhận được.

## 10. Redis: đo TTL và kiểm tra việc ghi đè thời hạn

Ví dụ đặt TTL khi ghi:

```redis
SET catalog:product:p-42 "{\"id\":\"p-42\",\"price\":250000}" EX 30
TTL catalog:product:p-42
PTTL catalog:product:p-42
```

Ý nghĩa:

- `EX 30` đặt thời hạn 30 giây từ thao tác `SET`.
- `TTL` trả thời gian còn lại theo **giây**, `PTTL` theo **mili giây**.
- Kết quả `TTL = -2` nghĩa là key không tồn tại; `-1` nghĩa là key tồn tại nhưng **không có thời hạn**.
- `GET` thông thường không gia hạn TTL.
- `EXPIRE` có thể đặt/thay TTL; `PERSIST` loại bỏ thời hạn.
- Một lệnh `SET key value` không có tùy chọn TTL thường **xóa hạn cũ**, trừ khi dùng tùy chọn phù hợp như `KEEPTTL`.

Trong lúc thử TTL, hãy kiểm tra một số key còn thời hạn thật chứ không chỉ cấu hình ban đầu. Một nhánh ghi quên `EX` có thể khiến một số key không bao giờ tự hết hạn, làm sai phân tích hit rate và rủi ro stale.

### Đọc các chỉ số Redis đúng cách

- **Hit/miss:** xem `keyspace_hits` và `keyspace_misses` ở cấp Redis instance cùng với số liệu ứng dụng; các lệnh Redis khác cũng có thể ảnh hưởng số liệu tổng.
- **Expired vs evicted:** `expired_keys` liên quan quá hạn; `evicted_keys` liên quan loại do chính sách bộ nhớ. Không trộn hai nguyên nhân.
- **Memory/CPU:** TTL ngắn có thể giảm số mục còn sống nhưng tăng số lần `SET`, serialization và lượng truy cập từ ứng dụng.
- **Latency/QPS:** đo thời gian GET/SET và QPS đến Redis, nhưng **database QPS** mới thể hiện tải nguồn cuối cùng.

Redis có thể dọn key hết hạn theo cơ chế thụ động khi truy cập và chủ động nền; việc bộ nhớ chưa giảm ngay khi tới TTL **không có nghĩa** request sẽ đọc được giá trị quá hạn.

## 11. Caffeine: đo lựa chọn TTL trên một tiến trình

Ví dụ dùng `expireAfterWrite`, giới hạn kích thước và ghi thống kê:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(100_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
```

Đo thống kê của cache này:

```java
var stats = cache.stats();
double hitRate = stats.hitRate();
double missRate = stats.missRate();
long evictionCount = stats.evictionCount();
```

`cache.stats()` đo những gì Caffeine ghi nhận **ở instance đó**; không tự nói được tải PostgreSQL toàn hệ thống, và số đếm còn phụ thuộc cách ứng dụng truy cập cache. Dùng metrics cùng QPS nguồn và latency API.

Đừng chuyển sang `expireAfterAccess` chỉ để tăng hit rate khi nghiệp vụ yêu cầu tuổi tối đa từ lần nạp. Với truy cập liên tục, expire-after-access có thể giữ một mục rất lâu. `refreshAfterWrite` có thể giúp tải lại dữ liệu phổ biến, nhưng phải kiểm tra loader và giới hạn phục vụ stale: refresh không phải một bảo đảm cập nhật đúng thời điểm.

### Single-flight trong Caffeine

`cache.get(key, mappingFunction)` có thể hợp nhất việc tính giá trị cho cùng key trong **một cache instance**; điều này giảm số request đồng thời tới nguồn ở chính instance đó. Nó **không** đồng bộ tất cả instance trong cụm, và không thay thế kiểm tra version/invalidation khi có writer đồng thời.

Nếu nguồn trả lỗi, đừng chuyển timeout thành `null`/`NOT_FOUND` rồi cache như vắng mặt thật; chính sách lỗi phải độc lập với TTL của giá trị hợp lệ.

## 12. Spring Cache: TTL do CacheManager quyết định

Spring `@Cacheable` mô tả luồng nạp khi miss, nhưng annotation này **không có thuộc tính TTL chuẩn áp dụng trực tiếp cho từng lời gọi**.

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    // Phân quyền theo actor cần diễn ra trước lời gọi cache này.
    @Cacheable(
        cacheNames = "productViewV2",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductView read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductView::from)
            .orElse(null);
    }
}
```

Đây là khung minh họa; cần import, constructor và DTO/repository thực tế. Key gồm `tenantId` để tránh lẫn dữ liệu giữa tenant. Khi cache hit, phần thân phương thức có thể **không chạy**, nên kiểm tra quyền phải nằm ở ranh giới thực sự chạy cho mọi yêu cầu.

Với Spring Data Redis, có thể cấu hình TTL của vùng cache:

```java
RedisCacheConfiguration productConfig =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(30))
        .disableCachingNullValues();

// Ví dụ ý tưởng:
// RedisCacheManager.builder(redisConnectionFactory)
//     .withInitialCacheConfigurations(Map.of("productViewV2", productConfig))
//     .build();
```

Với Spring Cache + Caffeine, cấu hình TTL nằm trong builder của Caffeine hoặc `CaffeineCacheManager`. Nếu có nhiều loại dữ liệu, dùng **cache name riêng** với TTL riêng thường rõ ràng hơn một TTL chung.

Một lần đổi TTL từ 60 sang 15 giây trên cache manager không nhất thiết làm **mọi mục đã tồn tại** đổi hạn theo ý muốn, nhất là trong Redis và lúc nhiều phiên bản ứng dụng chạy song song. Cần xác minh cách provider áp dụng thời hạn và liệu có các writer khác cùng key đang đặt TTL khác nhau.

**Không dùng `@CacheEvict` hoặc `@CachePut` như phép thay thế tùy tiện cho TTL:** eviction phụ thuộc sự kiện, put có thể đặt lại mốc thời gian, và thứ tự commit/invalidation vẫn phải được kiểm soát.

## 13. Thiết kế phép thử TTL có thể tin cậy

Để chọn TTL thực tế, cần thử nghiệm có kiểm soát thay vì chỉ so một hit-rate trước/sau từ những ngày có lưu lượng khác nhau.

### Chuẩn bị

1. **Chọn nhóm dữ liệu:** ví dụ trang sản phẩm phổ biến hoặc cấu hình tenant; không trộn với endpoint có yêu cầu nhất quán khác.
2. **Xác định SLO nghiệp vụ:** dữ liệu được phép stale bao lâu; p95/p99 API latency mục tiêu là gì; QPS an toàn của nguồn là bao nhiêu.
3. **Ghi lại baseline:** 1–2 chu kỳ lưu lượng đại diện, gồm giờ cao điểm, thời điểm thay đổi dữ liệu và tải nền.
4. **Phân tầng chỉ số:** cache hit/miss, expired, evicted, load time và QPS nguồn theo vùng cache; không chỉ thu thập một tỷ lệ tổng.
5. **Chuẩn bị phương án dừng:** nếu database QPS, p99 latency hoặc tỷ lệ stale vượt ngưỡng, quay về cấu hình an toàn.

### Chạy thử ba mức TTL

Ví dụ giả định: 10, 30 và 60 giây. Có thể triển khai canary theo tỷ lệ instance, theo tenant thử nghiệm hoặc dùng môi trường replay traffic đã khử dữ liệu nhạy cảm. **Giữ các yếu tố khác tương đương**: chính sách invalidation, cache size, key schema, nguồn đọc và mức tải.

| Thước đo | TTL 10 giây | TTL 30 giây | TTL 60 giây |
| --- | --- | --- | --- |
| Hit rate | Đo thực | Đo thực | Đo thực |
| Cache miss QPS và DB QPS | Đo thực | Đo thực | Đo thực |
| p50/p95/p99 API latency | Đo thực | Đo thực | Đo thực |
| Tỷ lệ đọc bản stale | Đối chiếu version/mẫu | Đối chiếu version/mẫu | Đối chiếu version/mẫu |
| Event-to-visible lag | Từ commit tới khi thấy version mới | Như bên trái | Như bên trái |
| Memory và eviction | Đo thực | Đo thực | Đo thực |
| Lỗi refresh và stampede | Đo thực | Đo thực | Đo thực |
| Chi phí nguồn và Redis | Ước tính từ QPS/CPU/IO | Như bên trái | Như bên trái |

Tốt nhất nên đo **độ cũ so với nguồn có thẩm quyền** bằng version/revision hoặc phép đối chiếu có kiểm soát, chứ không chỉ đo `age` từ lần cache fill. Một cache entry vừa nạp từ replica trễ có age nhỏ nhưng vẫn chứa nội dung cũ.

### Tránh nhiễu khi thử nghiệm

- **Cold cache:** ngay sau khi đổi cache name/schema, hit rate ban đầu thấp hơn ổn định; không kết luận chỉ từ vài phút đầu.
- **Canary tranh chấp cùng cache Redis:** nếu nhiều nhóm thử TTL trên **cùng key**, nhóm TTL 10 giây và 60 giây có thể ghi đè thời hạn của nhau. Cần tách namespace/region hoặc thiết kế phép đo phù hợp.
- **Thay đổi traffic mix:** số request nhiều từ bot hoặc một chiến dịch có thể làm hit rate khác dù TTL không đổi.
- **Eviction:** hit rate thấp có thể do `maxmemory` chứ không phải TTL.
- **Refresh/background load:** một hệ thống refresh trước hạn có thể tăng hit rate nhưng gây QPS nguồn không hiển thị trong số cache miss.
- **Báo cáo theo phân vị:** so sánh p95/p99 ở cùng tập request; không suy ra P99 từ latency trung bình.

## 14. Quy tắc ra quyết định: TTL nào là hợp lý?

Một cách chọn thực dụng là xác định **vùng TTL thỏa điều kiện**, rồi tìm mức cho hiệu quả ròng tốt nhất trong vùng đó.

### Ràng buộc bắt buộc

1. **Freshness:** độ trễ nhìn thấy thay đổi nguồn không vượt cam kết nghiệp vụ; với giới hạn cứng, đường đọc phải cưỡng chế giới hạn.
2. **Source capacity:** database hoặc dịch vụ nguồn chịu được QPS bình thường **và** đột biến khi Redis lỗi/eviction/miss storm.
3. **Latency:** p95/p99 API và thời gian timeout nằm trong SLO.
4. **Availability:** khi không thể nạp lại, phải có fallback/trả lỗi phù hợp với loại dữ liệu.
5. **Capacity:** memory, số key, eviction và chi phí xử lý trong giới hạn.

### Tối ưu sau khi đã thỏa ràng buộc

| Kết quả đo | Hướng điều chỉnh |
| --- | --- |
| Hit rate đã cao, tăng TTL thêm chỉ cải thiện rất ít | Không tự kéo dài TTL; ưu tiên giới hạn độ mới và đơn giản vận hành |
| DB QPS cao do nhiều key hết hạn | Tăng TTL **nếu** freshness cho phép; hoặc thêm refresh chủ động/single-flight và tối ưu query |
| Bản cũ xuất hiện quá lâu | Giảm TTL, nhưng cũng xem invalidation, read replica và nhiều tầng |
| Một số key cực nóng tạo load spike lúc expire | Refresh trước hạn, single-flight, đồng bộ có kiểm soát; không nhất thiết giảm TTL |
| Bộ nhớ Redis thường xuyên bị eviction | Giảm cache pollution, TTL cho key ít dùng, giới hạn cardinality hoặc tăng capacity |
| Cache hit cao nhưng latency vẫn cao | Kiểm tra serialization, network, payload lớn, lock, retry và tầng ứng dụng |
| DB quá tải chỉ khi Redis lỗi | Thiết kế degrade mode, rate limit, dự phòng năng lực và kế hoạch khôi phục |

**Không có một giá trị TTL tối ưu cho mọi dữ liệu.** Kết quả có thể dẫn tới TTL 15 giây cho giá tham khảo, 10 phút cho mô tả và hoàn toàn không dùng cache cho quyết định giữ hàng. TTL là một tham số của **hợp đồng dữ liệu**, không chỉ là tham số hiệu năng.

## 15. Những hiểu lầm thường gặp

1. **“TTL càng ngắn thì dữ liệu luôn đúng.”** Không: replica lag, race, nhiều tầng và stale fallback vẫn làm dữ liệu cũ.
2. **“TTL dài luôn tiết kiệm database.”** Không: key không được đọc lại không tạo hit; eviction hoặc invalidation liên tục vẫn có thể buộc nạp lại.
3. **“Hit rate cao nghĩa là tốt.”** Không: 99% hit cho giá sai có thể tệ hơn 90% hit cho dữ liệu đáp ứng hợp đồng.
4. **“Miss rate nhân traffic luôn bằng QPS database.”** Không: cache nhiều tầng, single-flight, batch, retry và refresh làm quan hệ khác đi.
5. **“Giảm TTL một nửa làm miss gấp đôi.”** Không: quan hệ phụ thuộc \(\lambda\), mẫu truy cập, cache policy và điều kiện vận hành.
6. **“Giá trị hết hạn chắc chắn đã được giải phóng ngay khỏi RAM.”** Không: cơ chế dọn hết hạn vật lý có thể diễn ra nền; eviction lại là một nguyên nhân khác.
7. **“Chỉ cần đo p99 trước và sau.”** Không: phải kiểm tra tải nguồn, cold cache, stale rate và tính đại diện của traffic.
8. **“Jitter luôn làm TTL dài hơn một chút.”** Không: khi có hard deadline, jitter không được vượt giới hạn đó.
9. **“TTL từng tầng càng ngắn thì toàn hệ thống càng mới.”** Không: L1 có thể nạp lại bản cũ từ L2 và reset tuổi cục bộ.
10. **“Có invalidation thì không cần TTL.”** Không hẳn: TTL thường cần làm đường dự phòng nếu event trễ hoặc mất.

## 16. Bài tập thực hành: chọn TTL cho một API

Một dịch vụ catalog có:

```text
GET /products/{id}

Redis cache-aside -> PostgreSQL
Tổng traffic: 3.000 req/s
TTL hiện tại: 10 giây
Hit rate thực đo: 80%
Latency hit trung bình: 3 ms
Latency miss trung bình: 90 ms
DB đọc an toàn tối đa: 1.000 QPS
SLO độ mới: 99% thay đổi sản phẩm phải thấy trong 30 giây
```

Trong thử nghiệm canary, nhóm TTL 30 giây có hit rate 92%, nhưng một số thay đổi cập nhật giá vẫn mất 45 giây mới xuất hiện do ứng dụng đọc từ read replica đang trễ.

**Hãy phân tích:**

1. Với TTL 10 giây, có thể **ước tính** khoảng bao nhiêu miss QPS nếu mọi miss đều đi DB và không có retry/coalescing?
2. Với hit rate 92%, số miss QPS ước tính là bao nhiêu? Có nằm trong ngưỡng 1.000 QPS không?
3. Latency trung bình lý tưởng của từng trường hợp là bao nhiêu khi giả định độ trễ hit/miss cố định?
4. TTL 30 giây có đáp ứng SLO độ mới đã nêu không? Vì sao chỉ nhìn hit rate không đủ?
5. Nên kiểm tra điều gì trước khi giảm TTL thêm: replica lag, invalidation, stampede hay chiến lược nạp dữ liệu?
6. Nếu 1.000 key nóng cùng hết hạn sau một đợt prewarm, bạn sẽ thêm những biện pháp nào để bảo vệ DB?
7. Khi Redis lỗi và toàn bộ 3.000 req/s có thể đi DB, hệ thống cần degraded mode hay giới hạn tải thế nào?

**Gợi ý tính toán:**

- TTL 10 giây: \(3.000\times(1-0{,}80)=600\) miss QPS, latency trung bình lý tưởng \(0{,}8\times3+0{,}2\times90=20{,}4\text{ ms}\).
- TTL 30 giây: \(3.000\times(1-0{,}92)=240\) miss QPS, latency trung bình lý tưởng \(0{,}92\times3+0{,}08\times90=9{,}96\text{ ms}\).
- Dù 240 QPS và latency trông tốt hơn, **45 giây mới thấy bản cập nhật** có thể vi phạm SLO freshness; cần xét tỷ lệ sự kiện thực sự vượt 30 giây và xử lý độ trễ từ replica/invalidation.
- Trong sự cố Redis, **3.000 QPS > 1.000 QPS** của database theo giả định nên phải có chính sách giới hạn tải, queue/fallback phù hợp, không thể chỉ “để miss tự xuống DB”.

### Checklist áp dụng vào hệ thống của bạn

- [ ] Đã định nghĩa freshness/SLO cho từng loại dữ liệu và hành động.
- [ ] Biết TTL bắt đầu và reset lúc nào; đã phân biệt expire-after-write với expire-after-access.
- [ ] Có số liệu hit/miss theo **từng tầng**, QPS nguồn và latency.
- [ ] Đã đo cache entry age **và** stale-read/event-to-visible lag, không đánh đồng hai đại lượng.
- [ ] Đã thử các mức TTL dưới traffic đại diện, xét cold cache và eviction.
- [ ] Đã kiểm tra invalidation sau commit, race ghi lại giá trị cũ, read replica lag.
- [ ] Có phương án chống stampede, giới hạn QPS nguồn và fallback khi cache hoặc nguồn lỗi.
- [ ] Đã đánh giá memory, serialization, chi phí vận hành và giới hạn dung lượng.
- [ ] Có tiêu chí rollback rõ khi freshness, latency hoặc tải nguồn vượt ngưỡng.

## Kết luận

**TTL ngắn thường giảm thời gian tái sử dụng dữ liệu chưa được xác nhận lại, nhưng làm tăng miss và tải nguồn; TTL dài thường cải thiện hit rate, nhưng tăng nguy cơ giữ dữ liệu cũ và chiếm dụng cache.** Mối quan hệ này không tuyến tính, phụ thuộc độ nóng của key, tần suất thay đổi nguồn, loại TTL, invalidation, nhiều tầng cache và khả năng chịu tải của hệ thống. Hãy dùng mô hình để hiểu xu hướng, rồi **đo trên hệ thống thật** với các chỉ số hit/miss, DB QPS, p95/p99 latency, memory/eviction và độ trễ phản ánh thay đổi. Chỉ chọn TTL từ các phương án **đạt yêu cầu tính đúng đắn và độ mới**, sau đó mới tối ưu chi phí và tốc độ.
