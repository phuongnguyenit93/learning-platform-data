# Đánh đổi sai số, dung lượng và lựa chọn cấu trúc phù hợp trong Redis

## 1. Bài toán: không phải mọi câu hỏi đều cần dữ liệu chính xác tuyệt đối

Một nền tảng học tập Java có hàng triệu lượt truy cập. Sản phẩm cần trả lời những câu hỏi khác nhau:

- Hôm nay có bao nhiêu **người học duy nhất**?
- Một tài liệu **có thể đã được xem** hay chắc chắn chưa nằm trong tập được ghi nhận?
- Từ khóa nào **xuất hiện nhiều nhất** trong luồng tìm kiếm?
- User A đã truy cập bài X **chính xác bao nhiêu lần**?
- Độ trễ API ở **phân vị p95/p99** gần đây là bao nhiêu?
- Tồn kho, thanh toán hoặc quyền truy cập đã đủ điều kiện **hay chưa**?

Các câu hỏi này có mức chấp nhận sai số khác nhau. Redis cung cấp cả cấu trúc **chính xác** (String counter, Set, Hash, Sorted Set, Streams) và cấu trúc **xác suất/ước lượng** như HyperLogLog, Bloom filter, Cuckoo filter, Count-Min Sketch, Top-K và t-digest.

Một cấu trúc tiết kiệm dung lượng có thể trả lời rất tốt câu hỏi thống kê, nhưng lại **không được dùng làm nguồn quyết định duy nhất** khi ứng dụng cần bảo đảm tài khoản có quyền, tránh cấp trùng lợi ích hoặc trừ tiền chính xác.

Đây là bài học thuộc chương **Dữ liệu chuyên biệt** trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`: hiểu Redis như hệ khóa–giá trị với String, Hash, Set, Sorted Set, Streams, TTL và lưu bền; thực hành thiết kế key, cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kết quả chính xác**, **ước lượng cardinality**, **false positive/false negative**, **ước lượng tần suất**, **heavy hitters** và **ước lượng phân vị**.
2. Tính chi phí byte sơ bộ của Bloom filter, HyperLogLog và Count-Min Sketch.
3. Hiểu các đánh đổi của HyperLogLog, Bloom, Cuckoo, CMS, Top-K, t-digest, Set, Sorted Set và String counters.
4. Chọn cấu trúc dữ liệu từ **hợp đồng sai số nghiệp vụ**, không chỉ từ kích thước RAM.
5. Phân biệt lệnh Redis core với các lệnh phụ thuộc tính năng Redis Bloom/Query Engine theo phiên bản/phân phối.
6. Thiết kế một quy trình Java kết hợp **bộ lọc xác suất** và **nguồn dữ liệu chính** để không biến false positive thành lỗi nghiệp vụ.
7. Đặt tiêu chí benchmark recall, false-positive rate, sai số tương đối/tuyệt đối, memory, p95/p99, TTL và khả năng phục hồi.

## 2. Từ “sai số” phải tách thành các dạng cụ thể

Không có một thông số `accuracy=99%` dùng chung cho tất cả cấu trúc.

| Câu hỏi | Đại lượng đúng cần biết | Kiểu sai số cần kiểm soát |
|---|---|---|
| Đếm người duy nhất | `|unique(userId)|` | Sai số **cardinality estimate** |
| “ID có thuộc tập không?” | True/false chính xác | **False positive**, có thể **false negative** do vận hành/sử dụng sai |
| “ID có bao nhiêu lượt?” | Số lần xuất hiện | Sai số **frequency estimate** |
| “Top 10 ID nhiều lượt nhất?” | Danh sách heavy hitters thực | **Missed heavy hitter**, thành phần top-K sai |
| “p99 latency là bao nhiêu?” | Giá trị tại phân vị 0,99 | Sai số **quantile/value** phụ thuộc phân phối |
| “Được phép cấp quyền không?” | Quyết định nghiệp vụ chính xác | Sai âm/dương **không được suy từ bộ lọc ước lượng** |

### 2.1. False positive và false negative

Giả sử một filter trả lời “có thể thuộc tập”:

| Thực tế | Filter báo “có” | Filter báo “không” |
|---|---|---|
| Item thực sự đã được thêm | True positive | False negative |
| Item chưa từng được thêm | **False positive** | True negative |

Với Bloom filter chuẩn, được xây dựng và sử dụng đúng, không mất trạng thái và không xóa bit, **không có false negative đối với item đã thêm thành công**. Nhưng vẫn có false positive: item chưa được thêm có thể bị báo “có”.

**Cực kỳ quan trọng:** tuyên bố trên chỉ đúng đối với **tập đã ghi vào filter**. Nếu database có user X nhưng sự kiện cập nhật Bloom bị bỏ lỡ, Redis báo “không” dù database thực sự có X. Đó là lỗi **đồng bộ chỉ mục**, không phải hạn chế lý thuyết của Bloom filter. Ở ứng dụng thực, cả hai lớp sai số phải được kiểm soát.

### 2.2. Sai số tuyệt đối, tương đối và xác suất

Nếu số thực là 100.000 nhưng ước lượng là 101.000:

\[
\text{absoluteError}=|101000-100000|=1000
\]

\[
\text{relativeError}=\frac{1000}{100000}=1\%
\]

Một cấu trúc có **standard error** 0,81% không có nghĩa mọi lần ước lượng đều trong ±0,81%. Standard error mô tả sự phân tán của ước lượng theo giả định thuật toán; nó **không phải cận sai số tuyệt đối được bảo đảm 100%**.

Với Count-Min Sketch, một tham số như `error=0.001` thường liên hệ với tổng tần suất `N`, chứ **không** có nghĩa mọi item được đếm chính xác trong ±0,1% số lượt của chính item ấy.

### 2.3. Memory không chỉ là dữ liệu thô

Redis memory cho một key bao gồm:

```text
Payload cấu trúc
  + Redis key/object metadata
  + internal arrays / counters / fingerprints
  + allocator overhead / fragmentation
  + index phụ, nếu có
  + replication / client / persistence buffers ở cấp hệ thống
```

Một công thức bit lý thuyết là **ước tính khởi đầu**, không thay `MEMORY USAGE`, `INFO memory` và benchmark trên workload thực.

## 3. Redis Set: baseline chính xác cho membership và unique count

Trước khi dùng xác suất, cần biết cấu trúc chính xác đáp ứng gì:

```bash
redis-cli SADD lab:spec:users alice bob carol alice
redis-cli SCARD lab:spec:users
redis-cli SISMEMBER lab:spec:users alice
redis-cli SISMEMBER lab:spec:users dave
redis-cli SREM lab:spec:users bob
```

Ý nghĩa:

- `SADD` lưu member duy nhất; thêm `alice` lại không tạo bản sao.
- `SCARD` trả số member **chính xác** tại thời điểm truy vấn.
- `SISMEMBER` kiểm tra membership **chính xác** theo state Redis.
- `SREM` hỗ trợ xóa đúng member.
- `SMEMBERS` có thể liệt kê các ID, nhưng **không nên gọi trên Set cực lớn** nếu chỉ cần đếm.

Đổi lại, bộ nhớ Set thường tăng theo số member và kích thước member (cùng metadata). Nếu có hàng triệu ID dạng UUID/string, lưu chính xác mọi ID có thể tốn nhiều hơn một sketch nhỏ.

| Yêu cầu | Redis Set |
|---|---|
| Đếm unique chính xác | Có |
| Kiểm tra thành viên chính xác | Có |
| Liệt kê các ID | Có, cần tránh response quá lớn |
| Xóa một ID | Có |
| Bộ nhớ gần như cố định theo số unique tăng | Không |
| Sai số do bản thân thuật toán | Không |

**Ghi nhớ:** Redis Set chính xác theo trạng thái **đang có trong Redis**, nhưng vẫn chịu tác động từ TTL, eviction, persistence, failover hoặc lỗi đồng bộ với nguồn dữ liệu khác.

## 4. HyperLogLog: đếm số phần tử khác nhau với ít RAM

HyperLogLog (HLL) trả lời: **“Đã thấy khoảng bao nhiêu giá trị phân biệt?”**, không trả danh sách ID đã thấy.

Các lệnh Redis core:

```text
PFADD key element [element ...]
PFCOUNT key [key ...]
PFMERGE destkey sourcekey [sourcekey ...]
```

Ví dụ:

```bash
redis-cli PFADD lab:spec:hll:today alice bob carol alice
redis-cli PFCOUNT lab:spec:hll:today
redis-cli PFADD lab:spec:hll:today dave
redis-cli PFCOUNT lab:spec:hll:today
```

Với dataset nhỏ, Redis thường có thể trả giá trị trùng số unique thực; **không lấy ví dụ đó làm bằng chứng HLL luôn chính xác**. HLL là thuật toán ước lượng.

### 4.1. Sai số và bộ nhớ

Theo tài liệu Redis, HLL có:

- **Standard error khoảng 0,81%** cho ước lượng cardinality.
- Kích thước tối đa khoảng **12 KiB** cho HLL dense representation; với số phần tử nhỏ có dạng sparse tiết kiệm hơn.
- Bộ nhớ gần như **không tăng tuyến tính theo số lượng user phân biệt** như Set.

Ước lượng trực giác ở cardinality thực `100000`:

\[
0.0081\times100000\approx810
\]

Đây là **quy mô độ lệch chuẩn tham khảo**, không phải lời hứa kết quả luôn nằm trong `[99190,100810]`. Với dashboard marketing, chênh lệch vài trăm ở mức 100.000 unique có thể chấp nhận; với phát thưởng cho đúng 100.000 người, không thể dùng con số HLL làm danh sách đủ điều kiện.

### 4.2. PFADD không báo “ID mới” theo nghĩa chính xác

`PFADD` trả `1` nếu cấu trúc HLL bị thay đổi, `0` nếu không thay đổi. Nó **không phải** kiểm tra `item chưa từng xuất hiện` đáng tin cậy. Một item mới có thể không thay đổi các thanh ghi đã có, và HLL không có lệnh tra chính xác từng member.

**Sai lầm cần tránh:**

```text
if PFADD(hll, userId) == 1:
    issueOneTimeReward(userId)   // SAI: HLL không phải dedup chính xác.
```

Nếu cần cấp quà đúng một lần, dùng database unique constraint, idempotency ledger hoặc Redis Set/SADD trong phạm vi bảo đảm phù hợp.

### 4.3. Union cardinality

```bash
redis-cli PFADD lab:spec:hll:mon alice bob carol
redis-cli PFADD lab:spec:hll:tue bob dave erin
redis-cli PFCOUNT lab:spec:hll:mon lab:spec:hll:tue
redis-cli PFMERGE lab:spec:hll:two-days lab:spec:hll:mon lab:spec:hll:tue
redis-cli PFCOUNT lab:spec:hll:two-days
```

Đếm union giúp tránh cộng hai số unique của từng ngày (vì `bob` xuất hiện ở cả hai ngày). Tuy nhiên, trong Redis Cluster, các thao tác **nhiều key** phải đáp ứng ràng buộc cùng hash slot hoặc cần kiến trúc tổng hợp thích hợp.

Đọc một `PFCOUNT` đơn key có thể cập nhật cache cardinality trong dữ liệu HLL, nên không nên giả định nó **hoàn toàn read-only ở cấp byte**. Khi dùng replication/ACL/cluster, kiểm tra hành vi của Redis và client cụ thể.

### 4.4. Những gì HLL không làm được

- Không lưu danh sách user để xuất báo cáo audit.
- Không trả `SISMEMBER` đúng/sai cho một ID.
- Không xóa một user đơn lẻ khỏi HLL bằng lệnh hỗ trợ chuẩn.
- Không cho tần suất của một user.
- Không phù hợp làm nguồn thực thi quyền truy cập hoặc tiền thưởng chính xác.

HLL có thể được **rebuild** từ nguồn dữ liệu chính nếu cần xóa sự kiện sai, giải quyết yêu cầu quyền xóa dữ liệu hoặc điều chỉnh ngày/partition. Đặt key theo time window như `hll:unique:2026-11-29` để quản lý vòng đời, tránh tích lũy không kiểm soát vào một HLL vĩnh viễn.

## 5. Bloom filter: membership xác suất và công thức sizing

Bloom filter giải quyết: **“Một item chắc chắn chưa được thêm, hay có thể đã được thêm?”**. Nó sử dụng một vùng bit với nhiều hàm băm để ghi dấu item.

Nguyên tắc:

```text
            Item "alice"
                 |
       hash1, hash2, ..., hashk
         |       |         |
         v       v         v
bits:   0 1 0 1 1 0 ... 1 0 1
         ^   ^           ^

Khi kiểm tra:
- Chỉ cần một bit mục tiêu = 0 -> CHẮC CHẮN CHƯA được thêm.
- Tất cả bit = 1           -> CÓ THỂ đã được thêm.
```

Bloom filter chuẩn **không hỗ trợ xóa chính xác một item**: reset các bit của item có thể làm mất dấu của item khác vì nhiều item cùng dùng bit.

### 5.1. Redis Bloom commands

Các lệnh này cần Redis có tính năng/module Bloom:

```bash
redis-cli BF.RESERVE lab:spec:bloom 0.01 10000
redis-cli BF.ADD lab:spec:bloom alice
redis-cli BF.ADD lab:spec:bloom bob
redis-cli BF.EXISTS lab:spec:bloom alice
redis-cli BF.EXISTS lab:spec:bloom unknown
redis-cli BF.INFO lab:spec:bloom
```

Ý nghĩa:

- `BF.RESERVE key error_rate capacity` tạo filter với false-positive target và số item dự kiến.
- `BF.ADD` ghi dấu item; kết quả không là chứng cứ chính xác rằng item chưa từng có.
- `BF.EXISTS` trả `0` cho **chắc chắn không có trong filter đã xây đúng**; `1` nghĩa là **có thể có**.
- `BF.INFO` cho biết số liệu filter, kích thước và lượng phần tử được ghi nhận theo khả năng phiên bản.

Nếu key filter đã tồn tại, gọi lại `BF.RESERVE` thường báo lỗi; khởi tạo filter là một bước migration/configuration riêng, **không** là thao tác mỗi request.

### 5.2. Công thức chọn memory và số hash functions

Với:

- `n`: số item dự kiến sẽ được thêm.
- `p`: false-positive probability mục tiêu.
- `m`: số bit cần dùng.
- `k`: số hàm băm.

Ước lượng tối ưu:

\[
m \approx -\frac{n\ln p}{(\ln2)^2}
\]

\[
k \approx \frac{m}{n}\ln2
\]

Tài liệu Redis đưa ra các mức:

| FPR mục tiêu | Bits/item gần đúng | Hash functions gần đúng | Bộ nhớ thô với 1.000.000 item |
|---|---:|---:|---:|
| 1% = `0.01` | 9,585 | 7 | ~1,20 MB |
| 0,1% = `0.001` | 14,378 | 10 | ~1,80 MB |
| 0,01% = `0.0001` | 19,170 | 14 | ~2,40 MB |

Đây là **lý thuyết cho một filter được sizing phù hợp**, chưa cộng Redis object, subfilters, phân mảnh bộ nhớ hoặc buffer. Số item thực vượt capacity hoặc scaling thêm subfilter có thể làm độ trễ/chi phí cao hơn.

### 5.3. FPR không phải “1% item đã được thêm bị bỏ sót”

Với `p=0.01` và một triệu query tra các ID **không thực sự nằm trong tập đã ghi**, số false positive **kỳ vọng khoảng 10.000** theo giả định workload/hash phân bố phù hợp. Các query tra ID đã thêm thành công không tự nhiên có 1% false negative.

Nếu dùng Bloom làm cache prefilter cho database:

```text
BF.EXISTS(id) == 0  -> có thể bỏ lookup DB chỉ khi filter đầy đủ và đồng bộ
BF.EXISTS(id) == 1  -> đọc DB để xác nhận tồn tại thật
```

Đặt điều kiện “filter đầy đủ và đồng bộ” rất quan trọng. Khi filter chưa backfill xong hoặc đang được cập nhật bất đồng bộ, trả 404 chỉ dựa vào `0` có thể sai do **false negative ở cấp tích hợp**.

### 5.4. Scaling, NONSCALING và EXPANSION

Redis Bloom filter mặc định có thể tạo thêm **subfilter** khi đầy capacity:

```redis
BF.RESERVE lab:spec:bloom:grow 0.001 10000 EXPANSION 2
BF.RESERVE lab:spec:bloom:fixed 0.001 10000 NONSCALING
```

- `EXPANSION 2`: khi cần, subfilter mới có capacity tăng so với trước; tổng memory/CPU tra cứu có thể tăng do nhiều subfilter.
- `NONSCALING`: không tự tăng capacity; insert có thể báo lỗi khi đầy. Phải xử lý lỗi chứ không tự coi item đã được ghi.
- Nếu đã biết `n` khá chính xác, nên reserve đủ capacity ngay từ đầu thay vì để nhiều subfilter chồng lên nhau.

Không tự giả định cấu hình đặt FPR 1% **mãi mãi cho mọi chu kỳ** khi số phần tử tăng không giới hạn, bản filter scale, dữ liệu bị duplicate nhiều hoặc workload thay đổi. Hãy đo FPR thực nghiệm và `BF.INFO`.

## 6. Cuckoo filter: membership xác suất có hỗ trợ xóa

Cuckoo filter dùng **fingerprint** của item và các bucket. Nó có thể hỗ trợ xóa item theo fingerprint, trong khi Bloom filter chuẩn không hỗ trợ xóa an toàn từng item.

Ví dụ:

```bash
redis-cli CF.RESERVE lab:spec:cuckoo 10000
redis-cli CF.ADD lab:spec:cuckoo alice
redis-cli CF.ADD lab:spec:cuckoo bob
redis-cli CF.EXISTS lab:spec:cuckoo alice
redis-cli CF.DEL lab:spec:cuckoo alice
redis-cli CF.EXISTS lab:spec:cuckoo alice
redis-cli CF.INFO lab:spec:cuckoo
```

**Đừng nhầm “có lệnh DEL” với “Set chính xác”:**

- CF.EXISTS có thể **false positive** vì fingerprint của những item khác có thể trùng.
- CF.ADD có thể thêm **cùng item nhiều lần**, tăng mức lấp đầy; dùng `CF.ADDNX` nếu chỉ muốn bỏ qua trường hợp được filter báo đã có, nhưng ADDNX cũng chịu false positive.
- CF.DEL xóa theo fingerprint. Nếu cố xóa item không thực sự đã thêm nhưng filter báo có do collision, bạn có nguy cơ xóa fingerprint đang đại diện cho item khác và gây **false negative về sau**.
- Trước khi xóa cần biết rõ item từng được thêm, và cần có cơ chế đồng bộ với nguồn dữ liệu chính.

### 6.1. Đánh đổi capacity, bucket size và error

Cú pháp:

```text
CF.RESERVE key capacity
  [BUCKETSIZE bucketSize]
  [MAXITERATIONS maxIterations]
  [EXPANSION expansion]
```

```bash
redis-cli CF.RESERVE lab:spec:cuckoo:tuned 10000 BUCKETSIZE 4 MAXITERATIONS 20 EXPANSION 2
```

Một bucket lớn thường giúp cải thiện **fill rate**, nhưng làm xác suất trùng fingerprint tăng. Tăng số lần relocation có thể giúp chèn thành công khi gần đầy nhưng tốn CPU. Nếu nhiều subfilter được tạo, memory, lookup cost và FPR tổng cũng có thể tăng.

Cuckoo filter có thể báo đầy **trước khi chạm đúng capacity đã khai báo** vì thuật toán đặt fingerprint. Sizing cần để headroom và kiểm tra kết quả của lệnh ghi, không chỉ tin con số dự kiến.

### 6.2. Bloom hay Cuckoo?

| Yêu cầu | Bloom | Cuckoo |
|---|---|---|
| Kiểm tra member gần đúng | Có | Có |
| False positive | Có | Có |
| Xóa item riêng lẻ chuẩn | Không | Có, nhưng phải kiểm soát collision/ownership |
| Dễ sizing theo error_rate mong muốn | Có, `BF.RESERVE error_rate capacity` | Dựa vào bucket/fingerprint/capacity, cần benchmark |
| Duplicate additions | Có thể không phân biệt chính xác | CF.ADD lặp có thể dùng thêm slot |
| Lựa chọn cho cache prefilter read-heavy không cần xóa | Thường đơn giản | Cần cân nhắc thêm |
| Lựa chọn khi xóa/reinsert thường xuyên | Phải rebuild hoặc filter theo window | Cuckoo có cơ chế DEL nhưng không thay dữ liệu chính xác |

Không tuyên bố Cuckoo **luôn** ít bộ nhớ hơn Bloom hay FPR thấp hơn Bloom. Kết quả phụ thuộc tham số và phân bố insert/delete.

## 7. Bảng so sánh exact membership, approximate membership và cardinality

| Hỏi gì? | Set | HyperLogLog | Bloom | Cuckoo |
|---|---|---|---|---|
| “ID X thuộc tập?” | **Chính xác** | Không hỗ trợ | Có thể có / chắc chắn chưa ghi | Có thể có / chắc chắn chưa ghi trong điều kiện đúng |
| “Có bao nhiêu ID phân biệt?” | **Chính xác** với `SCARD` | **Ước lượng** `PFCOUNT` | Không phải chức năng cardinality chính xác | Thống kê item-count không đồng nghĩa unique exact |
| “Liệt kê tất cả ID?” | Có | Không | Không | Không |
| “Xóa ID?” | Có | Không trực tiếp | Không trực tiếp | Có, với rủi ro fingerprint/collision |
| Memory theo số unique | Tăng | Gần cố định | Phụ thuộc capacity/FPR, có thể scale | Phụ thuộc capacity/fingerprint/subfilter |
| Hợp cho idempotency tài chính | Có thể làm thành phần nhưng vẫn cần durability/transaction | **Không** | **Không** | **Không** |

**Nguyên tắc nền:** nếu cần xác thực, quyền, tính đúng từng item, kiểm tra unique constraint hay xuất danh sách đối soát, hãy dùng **nguồn có trạng thái chính xác**. Cấu trúc gần đúng chỉ hỗ trợ bước tối ưu hoặc thống kê khi nghiệp vụ đã chấp nhận sai số.

## 8. Count-Min Sketch: ước lượng số lần xuất hiện của từng item

HyperLogLog trả lời **bao nhiêu giá trị khác nhau**. Count-Min Sketch (CMS) trả lời **một giá trị xuất hiện khoảng bao nhiêu lần** trong luồng sự kiện.

Ví dụ một luồng tìm kiếm:

```text
redis
java
redis
redis
python
java

Tần suất thực: redis=3, java=2, python=1.
```

CMS duy trì nhiều hàng counter với các hàm băm khác nhau. Khi thêm một item, nó tăng một counter ở mỗi hàng. Khi truy vấn, nó lấy giá trị nhỏ nhất qua các hàng để giảm ảnh hưởng collision.

### 8.1. Lệnh Redis CMS

Các lệnh thuộc tính năng Redis Bloom/Count-Min Sketch:

```bash
redis-cli CMS.INITBYPROB lab:spec:cms:search 0.001 0.01
redis-cli CMS.INCRBY lab:spec:cms:search redis 3 java 2 python 1
redis-cli CMS.QUERY lab:spec:cms:search redis java python unknown
redis-cli CMS.INFO lab:spec:cms:search
```

`CMS.INITBYPROB key error probability`:

- `error` là dung sai ước lượng **theo tổng số sự kiện**, không phải lỗi tương đối cho riêng một item.
- `probability` điều khiển mức xác suất xảy ra ước lượng cao hơn ngưỡng sai số.
- Chọn `error` nhỏ hơn hoặc `probability` nhỏ hơn thường tăng width/depth, từ đó tăng RAM và CPU.

Ngoài ra còn:

```text
CMS.INITBYDIM key width depth
CMS.INCRBY key item increment [item increment ...]
CMS.QUERY key item [item ...]
CMS.INFO key
CMS.MERGE destination numKeys source [source ...]
```

Với dữ liệu rất nhỏ, kết quả thường trùng giá trị thực. Trên dữ liệu lớn có collision, CMS có thể **ước lượng cao hơn** tần suất thật.

### 8.2. Vì sao CMS thường không đếm thiếu?

Với các cập nhật **không âm**, mỗi sự kiện của item X làm tăng các counter dành cho X. Event của item khác có thể va chạm và tăng cùng counter, nhưng không làm giảm giá trị của X. Khi lấy min qua các hàng:

\[
\widehat{f}(x)\ge f(x)
\]

trong mô hình CMS chuẩn, giả định không có counter overflow, xóa sai hoặc mất dữ liệu cập nhật.

Điều này khác Bloom filter:

- CMS không trả một true/false membership đáng tin cậy; nó trả **ước lượng số lần**.
- Estimate > 0 **không chứng minh** item thực sự đã xuất hiện: collision cũng có thể khiến kết quả dương.
- Estimate = 0 là dấu hiệu mạnh item chưa được ghi vào sketch, nhưng nếu pipeline ingest bỏ sót event, không thể khẳng định dataset chính không có.

### 8.3. Công thức error–memory của CMS

Ký hiệu:

- `N`: tổng increment của mọi item.
- `\varepsilon`: tỉ lệ sai số theo tổng N.
- `\delta`: xác suất thuật toán vượt cận sai số (theo giả định hash).

Thiết lập thường dùng:

\[
\text{width}\approx\left\lceil\frac{e}{\varepsilon}\right\rceil
\]

\[
\text{depth}\approx\left\lceil\ln\frac{1}{\delta}\right\rceil
\]

Khi không overflow và hash đủ độc lập, bảo đảm lý thuyết:

\[
P\bigl[\widehat f(x)\le f(x)+\varepsilon N\bigr]
\ge1-\delta
\]

Ví dụ `\varepsilon=0.001`, `\delta=0.01`:

```text
width ≈ ceil(e / 0.001) = 2719
depth ≈ ceil(ln(100)) = 5
counter memory ≈ 2719 × 5 × 4 = 54.380 byte ≈ 53,1 KiB
```

Redis CMS dùng counter kích thước hữu hạn (thường 32-bit trong triển khai Redis Bloom), nên cần kiểm soát overflow/saturation; công thức chỉ mô tả payload counter, chưa có metadata/allocator.

Nếu tổng N=1.000.000, `\varepsilon N=1000`. Một item thực sự có 20 lượt **có thể** được ước lượng cao hơn đáng kể so với chính 20 lượt đó mà vẫn ở trong cận sai số. CMS vì vậy phù hợp tìm **heavy hitters** và số liệu tần suất tương đối, không phù hợp làm ledger chính xác cho mỗi user.

### 8.4. CMS không tự tìm top-K item

`CMS.QUERY key item` yêu cầu bạn **đã biết item** để truy vấn. CMS thường không lưu danh sách đầy đủ mọi item có thể liệt kê ra; nó không tự trả “10 từ khóa phổ biến nhất” trong toàn bộ tập chưa biết.

Để tìm heavy hitters từ luồng vô hạn mà không lưu mọi tên, hãy dùng **Top-K sketch** hoặc một hệ tổng hợp khác. Có thể kết hợp CMS để ước lượng số lần của các candidate Top-K, nhưng cần hiểu hai ước lượng có sai số riêng.

### 8.5. Tránh thao tác âm, xóa hoặc replay

CMS thiên về **luồng insert/increment không âm**. Không coi nó là database counter có thể cộng/trừ bất kỳ rồi đảm bảo cận sai số. Xóa sự kiện sai, rollback hoặc replay có thể đòi hỏi rebuild sketch từ log nguồn đáng tin cậy.

Một event xử lý hai lần sẽ tăng CMS hai lần. **Thuật toán gần đúng không làm retry trở thành idempotent.** Nếu thống kê chỉ nhận một lần mỗi event ID, cần dedup trước hoặc chấp nhận thống kê trên “số lượt xử lý” thay vì “số sự kiện duy nhất”.

## 9. Top-K: những item xuất hiện nhiều nhất, nhưng là ước lượng

Top-K trả lời câu hỏi: **“Các item xuất hiện thường xuyên nhất trong luồng là gì?”**. Khác CMS, Top-K theo dõi **danh sách ứng viên heavy hitters**.

Ví dụ:

```bash
redis-cli TOPK.RESERVE lab:spec:topk:queries 3 100 5 0.9
redis-cli TOPK.ADD lab:spec:topk:queries redis java redis python redis java redis
redis-cli TOPK.LIST lab:spec:topk:queries WITHCOUNT
redis-cli TOPK.INFO lab:spec:topk:queries
```

`TOPK.RESERVE key topk [width depth decay]` khởi tạo một sketch:

- `topk`: số item phổ biến cần giữ.
- `width/depth`: cấu hình các counter phục vụ ước lượng.
- `decay`: thông số điều chỉnh cơ chế thay thế/tập trung heavy hitters.

Kết quả `TOPK.LIST ... WITHCOUNT` là một danh sách **ước lượng**, theo thứ tự tần suất giảm dần; không hứa lúc nào cũng đúng tuyệt đối với một bảng `GROUP BY item ORDER BY count DESC LIMIT K` ở database.

### 9.1. Hai loại lỗi của Top-K

1. **Sai thành phần top-K:** item thuộc top-K thực tế có thể không được giữ, đặc biệt khi tần suất sát nhau hoặc dữ liệu phân phối khó.
2. **Sai tần suất ước lượng:** số lượt kèm theo item có thể không trùng giá trị chính xác.

Trong luồng có phân phối Zipf, vài item vượt trội rất rõ, Top-K có thể cho chất lượng tốt. Nếu hàng nghìn item có tần suất sát nhau, “top 10 tuyệt đối” khó hơn và cần benchmark.

### 9.2. Vì sao không dùng ZSet exact counter luôn?

Có thể dùng Redis Sorted Set:

```redis
ZINCRBY lab:spec:exact-frequencies 1 redis
ZINCRBY lab:spec:exact-frequencies 1 java
ZINCRBY lab:spec:exact-frequencies 1 redis
ZREVRANGE lab:spec:exact-frequencies 0 9 WITHSCORES
```

Đây là **bộ đếm chính xác theo member** trong ZSet, tiện cho top-N theo trạng thái hiện có. Nhưng memory tăng theo số lượng **item phân biệt**. Nếu mỗi request tạo một từ khóa mới (long tail rất lớn), ZSet có thể phình nhanh và thành hot key.

Top-K sketch có ngân sách cố định/tương đối nhỏ hơn và chấp nhận nhầm lẫn về những item rìa bảng xếp hạng.

### 9.3. Top-K thích hợp và không thích hợp

| Trường hợp | Top-K |
|---|---|
| Dashboard “từ khóa hot gần đây” với độ lệch chấp nhận được | Phù hợp |
| Gợi ý xu hướng, telemetry traffic, log categories | Phù hợp |
| Chốt thưởng tài chính đúng 10 người cao điểm nhất | Không phù hợp |
| Xác nhận người đứng thứ 1 có bao nhiêu điểm tuyệt đối | Cần nguồn exact |
| Phân loại rủi ro theo heavy hitters rồi điều tra tiếp | Phù hợp như tín hiệu |

**Không đồng nhất** Top-K là “đúng K phần tử”. Khi chưa có đủ item, kết quả có thể ít hơn K; khi có tie/động lượng cập nhật, ranking của sketch có thể thay đổi theo ước lượng.

## 10. t-digest: ước lượng phân vị (p50, p95, p99)

T-digest trả lời câu hỏi về **phân phối** của dữ liệu số:

- p50: giá trị trung vị xấp xỉ.
- p95: khoảng 95% mẫu có giá trị không lớn hơn mức này, theo định nghĩa quantile cụ thể.
- p99: gần mức đuôi chậm nhất 1% số lượt.
- CDF: tỷ lệ mẫu nằm dưới một ngưỡng.

Với độ trễ API có một số outlier cao, trung bình có thể che giấu trải nghiệm của người dùng cuối. p95/p99 giúp hiểu tail latency.

### 10.1. Lệnh t-digest

```bash
redis-cli TDIGEST.CREATE lab:spec:latency COMPRESSION 100
redis-cli TDIGEST.ADD lab:spec:latency 10 12 13 14 15 20 21 25 120 200
redis-cli TDIGEST.QUANTILE lab:spec:latency 0.5 0.95 0.99
redis-cli TDIGEST.CDF lab:spec:latency 20 100
redis-cli TDIGEST.INFO lab:spec:latency
```

Lệnh `TDIGEST.QUANTILE key quantile [quantile...]` dùng phân số trong **[0,1]**:

| Phân vị | Tham số đúng |
|---|---:|
| p50 | `0.50` |
| p90 | `0.90` |
| p95 | `0.95` |
| p99 | `0.99` |
| p99.9 | `0.999` |

**Không truyền `99` để yêu cầu p99**: lệnh dùng phân số 0 đến 1. Các giá trị trả về là **ước lượng**, đặc biệt với số mẫu ít và phân vị cao; không hardcode số cụ thể như kết quả đảm bảo.

### 10.2. COMPRESSION là tham số đổi memory lấy độ chính xác

`TDIGEST.CREATE key [COMPRESSION compression]` dùng thông số compression. Theo tài liệu Redis, giá trị mặc định thường là `100`; giá trị lớn như `1000` có thể tăng độ chính xác ở một số vùng phân vị, **đổi lấy nhiều memory hơn**.

Thông số này **không phải** “nén gấp 100 lần” hay “sai số tuyệt đối = 1/100”. Cách t-digest gom điểm vào các centroid và lỗi phụ thuộc **phân phối dữ liệu**, đặc biệt phân vị ở đuôi. Muốn biết p99 sai bao nhiêu mili-giây trên hệ thống mình, phải so với percentile **exact từ mẫu nguyên bản**.

### 10.3. T-digest không phải TimeSeries hoặc kho log

Nếu cần tìm từng request có latency 200ms, t-digest không trả raw event ID. Nó cũng không tự cung cấp lịch sử theo timestamp của từng mẫu để xóa đúng một mẫu. Với giám sát:

```text
Raw latency events ---> nguồn lưu/log/metrics có retention
          |
          +----> t-digest cho cửa sổ 1 phút/5 phút
                        |
                        +----> đọc p95/p99 phục vụ dashboard
```

Nên dùng key phân theo cửa sổ:

```text
td:latency:{api-a}:2026-11-29T08:00
td:latency:{api-a}:2026-11-29T08:05
```

Với t-digest, **TTL là cấp key của cửa sổ**, không phải từng mẫu. Nếu ghi mọi latency vào một key tồn tại mãi, p99 sẽ đại diện cho **toàn bộ lịch sử được ghi**, không tự là “p99 trong 5 phút gần nhất”.

### 10.4. Sự khác biệt giữa p99 và SLO

Nếu SLO quy định “99% request có latency nhỏ hơn 150ms”, ước lượng p99 bằng t-digest có thể dùng **giám sát gần thời gian thực**, nhưng quyết định hợp đồng/penalty cần xem cách đo, kích thước mẫu, timestamp, sampling, lượng sai số và tính toàn vẹn dữ liệu. Một percentile estimate không chứng minh từng request đúng SLO.

Trong dashboard, có thể hiển thị p99 kèm sample count, window và độ trễ dữ liệu, tránh gây hiểu nhầm rằng một kết quả đơn lẻ là tuyệt đối chính xác.

## 11. Các cấu trúc chính xác khác: Bitmap, String counter, Hash và Sorted Set

Không phải cứ muốn tiết kiệm memory là phải dùng probabilistic structure. Có những dữ liệu **miền giá trị giới hạn**, phù hợp kiểu exact gọn:

### 11.1. Bitmap cho ID số nguyên nằm trong miền dày

Nếu các ID là số nguyên liên tiếp từ 0 đến 999.999, một bitmap chỉ cần:

\[
\frac{1000000}{8}=125000\ \text{byte}
\]

cho **payload bit** (khoảng 122,1 KiB), chưa tính key/Redis memory overhead. Ví dụ:

```bash
redis-cli SETBIT lab:spec:seen:bitmap 12 1
redis-cli SETBIT lab:spec:seen:bitmap 13 1
redis-cli GETBIT lab:spec:seen:bitmap 12
redis-cli BITCOUNT lab:spec:seen:bitmap
```

Bitmap cho membership **chính xác ở từng offset**, không false positive. Nó rất hiệu quả nếu ID có mapping ổn định và miền max offset vừa phải.

**Bẫy:** nếu user ID là 900.000.000.000 rồi đưa trực tiếp làm bit offset, Redis có thể cần mở rộng String khổng lồ hoặc trả lỗi giới hạn kích thước. Bitmap dành cho **miền ID số nguyên có cận rõ ràng**, không dành cho UUID lớn hoặc ID thưa không kiểm soát.

### 11.2. String/Hash counter chính xác

```redis
INCR lab:spec:visits:course-1
HINCRBY lab:spec:visits:per-course course-2 1
```

Các thao tác tăng Redis String/Hash là nguyên tử theo từng command và **chính xác theo giá trị đang lưu** trong miền số nguyên được hỗ trợ. Khi cần số lượt đúng cho từng đối tượng, chọn chúng thay CMS.

Tuy nhiên, exact counter trong Redis vẫn không giải quyết **event dedup** qua mạng hoặc giao dịch phân tán; cùng một sự kiện bị replay có thể tăng hai lần. Cần một cơ chế idempotency riêng nếu mỗi event chỉ được tính một lần.

### 11.3. Sorted Set cho thứ hạng chính xác

```redis
ZINCRBY lab:spec:exact:topcourses 1 course-1
ZINCRBY lab:spec:exact:topcourses 1 course-2
ZRANGE lab:spec:exact:topcourses 0 9 REV WITHSCORES
```

ZSet lưu score của từng member và có thể trả top-10 theo score, nhưng memory tăng theo số lượng member. Cần phân biệt **top-K theo số lượt** với **top-K theo điểm chất lượng**: nếu score có nhiều nghĩa, nên dùng các key khác nhau.

### 11.4. Streams/TimeSeries để giữ dữ liệu gốc

Nếu cần tái tính sketch sau lỗi hoặc phục vụ audit, nên lưu dữ liệu nguồn với retention phù hợp:

- Streams giúp lưu event theo thứ tự, có ID và khả năng consumer processing.
- Một hệ metrics/time-series phù hợp giúp lưu các observation theo timestamp.
- Database lưu source of truth và ràng buộc nghiệp vụ.

Probabilistic sketches là **derived state**; chúng không thay thế toàn bộ dữ liệu nguồn cho những use case cần tra sự kiện cụ thể.

## 12. Bảng lựa chọn theo loại truy vấn

| Câu hỏi nghiệp vụ | Cấu trúc nên cân nhắc | Độ chính xác | Cảnh báo |
|---|---|---|---|
| Unique visitors trên dashboard | **HyperLogLog** | Cardinality gần đúng | 0,81% là standard error, không phải hard bound |
| Unique user IDs để export/audit | **Set** hoặc database | Chính xác | Memory tăng theo unique |
| Một UID có thuộc tập ID liên tiếp? | **Bitmap** | Chính xác | Max offset quyết định bộ nhớ |
| Item có thể tồn tại trong DB? | **Bloom** trước, DB xác nhận | Có false positive | Không dùng filter làm nguồn quyền |
| Membership có nhu cầu xóa | **Cuckoo** + nguồn exact | Có false positive | Không CF.DEL dựa vào positive chưa xác minh |
| Tần suất query X xấp xỉ | **Count-Min Sketch** | Thường overestimate | Sai số theo tổng N |
| Tần suất user X phải đúng | **String/Hash counter**, database | Chính xác theo state | Cần idempotency và durability |
| Xu hướng “top 10 từ khóa” | **Top-K sketch** | Heavy hitters gần đúng | Có thể sai thành phần khi tần suất sát nhau |
| Top 10 tài khoản nhận giải | **Sorted Set/database** | Chính xác theo score | Cần tie-break và snapshot/transaction |
| p95/p99 latency | **t-digest** | Quantile gần đúng | Window, compression, sample size |
| p99 chính xác để đối soát | **Raw events** + tính exact | Chính xác theo tập mẫu | Tốn lưu trữ/CPU; phải định nghĩa sample |
| Queue tác vụ/ACK | **Streams/List** + cơ chế ACK | Không phải phép thống kê | Không thay bằng Top-K/CMS |
| Vector nearest neighbor | **Vector Search/Sets** | Exact/ANN theo index | Distance, recall khác loại sai số ở đây |

Quyết định **không chỉ** phụ thuộc sai số chấp nhận. Phải xem volume, cardinality, tỷ lệ update/delete, timestamp, khả năng rebuild, cache consistency và quyền/ACL của từng request.

## 13. Ví dụ tính dung lượng cho một hệ thống thật

Giả sử một ngày có:

- 1.000.000 user IDs phân biệt.
- 50.000.000 lượt event.
- 100.000 từ khóa tìm kiếm phân biệt.
- 2.000.000 mẫu latency.

Mục tiêu: báo cáo số unique, phát hiện từ khóa phổ biến và ước lượng p99.

### 13.1. Unique users

**Exact Set:** phải lưu 1 triệu member strings + overhead; bộ nhớ tăng theo unique count. Ví dụ chỉ riêng ID dài 16 byte đã có payload ký tự khoảng 16 MB, chưa tính Redis metadata và bảng băm.

**HLL:** tối đa cỡ 12 KiB cho một sketch dense, standard error ~0,81%, không lưu ID. Khoảng cách memory rất lớn; đối với **dashboard thống kê** HLL có thể phù hợp, nhưng với **đối soát từng người** phải giữ Set/database.

### 13.2. Bloom prefilter

Để xem một user ID có thể nằm trong tập 1 triệu user, chọn Bloom `p=1%`:

\[
m\approx 9.585\times1000000
=9{,}585{,}000\ \text{bit}
\approx1.20\ \text{MB}
\]

Nếu chạy 100.000 query cho những ID chắc chắn chưa tồn tại, **kỳ vọng** khoảng 1.000 query false positive vẫn cần truy vấn DB; phần còn lại có thể bị loại nhanh nếu filter đã đồng bộ và hệ thống chấp nhận bỏ tra DB khi negative.

Bloom **không tự cho số unique** và không lưu danh sách ID; không dùng nó thay HLL hoặc Set cho câu hỏi khác.

### 13.3. CMS tần suất search

Chọn `error=0.001`, `probability=0.01`, payload counter tối thiểu tính gần 54 KiB theo công thức phần 8. Khi N=50.000.000 event, biên sai số cho một item từ mô hình lý thuyết là:

\[
\varepsilon N=0.001\times50000000=50000
\]

Sai số cộng thêm **có thể tới hàng chục nghìn lượt** ở cận xác suất cho từng item, nên không đủ tốt cho tần suất exact của các query chỉ có vài chục lượt. Nếu muốn sai số tuyệt đối dưới 50, phải giảm epsilon rất mạnh, kéo theo tăng width/memory.

Đây là ví dụ vì sao **memory nhỏ không mặc nhiên nghĩa là câu trả lời đủ tốt**. Với 100.000 query khác nhau và yêu cầu đếm exact, một Hash/ZSet có thể hợp lý hơn nếu đủ RAM và cần số liệu chính xác.

### 13.4. Top-K và t-digest

Top-K giữ ứng viên từ khóa heavy hitters mà không cần duy trì một score field cho toàn bộ long tail, phù hợp một dashboard “hot queries”. T-digest giữ mô hình phân phối latency nén để trả p50/p95/p99. Cả hai phải benchmark với số liệu **exact lấy từ một mẫu event có retention**.

Nếu p99 là thước đo SLO, cần báo cả số mẫu và window. Một p99 từ dữ liệu 2 triệu event/ngày **không thể** dùng để suy ra p99 trong năm phút gần nhất nếu không chia key theo thời gian.

## 14. Quy trình ra quyết định theo hợp đồng nghiệp vụ

Trước khi chọn cấu trúc Redis, đặt các câu hỏi theo thứ tự:

```mermaid
flowchart TD
    A["Cần trả lời điều gì?"] --> B{"Một kết quả sai có gây lỗi quyền, tiền, tồn kho, audit?"}
    B -- "Có" --> C["Nguồn exact: DB / Set / Hash / ZSet"]
    B -- "Không" --> D{"Loại phép hỏi?"}
    D -- "Đếm unique" --> E["HyperLogLog"]
    D -- "Kiểm tra thành viên" --> F{"Cần xóa thường xuyên?"}
    F -- "Không" --> G["Bloom + nguồn exact"]
    F -- "Có" --> H["Cuckoo + nguồn exact / rebuild"]
    D -- "Tần suất item đã biết" --> I["Count-Min Sketch"]
    D -- "Top items phổ biến" --> J["Top-K sketch"]
    D -- "Phân vị độ trễ/giá trị" --> K["t-digest"]
    C --> L["Đặt SLO memory, accuracy, latency, durability"]
    E --> L
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L
    L --> M["Benchmark + kiểm thử lỗi + kế hoạch rebuild"]
```

### 14.1. Xác định hậu quả của một kết quả sai

| Quyết định | Hậu quả false positive/estimate sai | Mức chấp nhận |
|---|---|---|
| Trả lời “đã xem gợi ý này” | Gợi ý bị bỏ qua không đáng kể | Có thể chấp nhận |
| Báo cáo “khoảng 1 triệu người xem” | Dashboard chênh lệch vài nghìn | Có thể chấp nhận nếu công bố là ước lượng |
| Trừ quota giao dịch của user | Từ chối sai quyền hợp lệ | Thường không chấp nhận |
| Cho phép truy cập tài liệu bí mật | Lộ thông tin | **Không** dùng filter gần đúng làm nguồn quyền |
| Gửi voucher một lần | Cấp trùng hoặc bỏ sót khách | Cần idempotency/exact ledger |
| Báo động “p99 latency cao” | Báo động sớm hoặc trễ | Đánh giá theo mục tiêu SLO |
| Top từ khóa đề xuất | Một từ khóa hiếm chen vào top | Thường chấp nhận khi có cơ chế kiểm tra |

Sai số phải được thương lượng bằng tiêu chí đo **cụ thể**, không chỉ chấp nhận bằng câu “xác suất thấp”.

### 14.2. Xác định pattern dữ liệu

Trước khi sizing:

- **N:** tổng lượt cập nhật/số item thêm mỗi window.
- **U:** số item phân biệt.
- **QPS đọc/ghi:** số command trên một key, có hot key không.
- **Growth:** số item có tăng không giới hạn, bao lâu reset.
- **Delete/update:** cần xóa từng item hay chỉ cộng?
- **Time window:** thống kê tích lũy hay sliding window?
- **Data ownership:** Redis là nguồn chính hay derived index có thể tái dựng?
- **Cluster:** một key lớn sẽ nằm trên một shard; có cần chia theo tenant/time/bucket?
- **SLA:** giới hạn memory/p95 latency, độ mới và độ bền dữ liệu.

Thiếu những thông số này, chọn `error_rate=0.01` hoặc `capacity=1000000` chỉ là phỏng đoán.

### 14.3. Xác định câu trả lời có phải exact hay statistical

Một API nên biểu đạt rõ:

```json
{
  "metric": "daily_unique_learners",
  "window": "2026-11-29",
  "value": 100850,
  "estimate": true,
  "algorithm": "hyperloglog",
  "standardErrorApprox": 0.0081
}
```

*Giá trị 100850 ở đây chỉ để minh họa response, không phải kết quả truy vấn thực.* Đừng viết API như trả số đếm exact nhưng thực ra âm thầm dùng HyperLogLog. Phía frontend/BI cần phân biệt số ước lượng và số kiểm toán.

## 15. Java: Bloom là bộ lọc phụ, database mới quyết định

Một kiểu tích hợp hữu ích là **cache penetration protection**: khi một request hỏi một ID gần như chắc chắn không tồn tại, Bloom có thể bỏ qua một lượt lookup database. Khi Bloom nói “có thể tồn tại”, vẫn phải tra database.

Tuy nhiên, bỏ database lookup khi Bloom âm chỉ an toàn nếu hệ thống chứng minh **filter đã được backfill đầy đủ và không bỏ lỡ cập nhật**. Nếu không, phải fallback database kể cả khi Bloom âm.

### 15.1. Java interfaces minh họa

```java
import java.util.Optional;

interface BloomMembershipPort {
    // true nghĩa là "có thể đã được thêm";
    // false nghĩa là "không có trong filter ở trạng thái hiện tại".
    boolean mightContain(String key, String id);
}

interface SourceOfTruthPort<T> {
    Optional<T> findById(String id);
}

interface FilterCoveragePort {
    // Chỉ true khi build/reconcile đầy đủ cho domain/key đang truy vấn.
    boolean canTrustNegatives(String key);
}
```

Các interface trên **do ứng dụng tự định nghĩa** để bọc Redis Bloom + database; chúng **không** phải tên phương thức chuẩn của Lettuce.

### 15.2. Service có fallback khi filter không đáng tin

```java
import java.util.Optional;

public final class BloomPrefilteredLookup<T> {
    private final BloomMembershipPort bloom;
    private final SourceOfTruthPort<T> source;
    private final FilterCoveragePort coverage;

    public BloomPrefilteredLookup(
            BloomMembershipPort bloom,
            SourceOfTruthPort<T> source,
            FilterCoveragePort coverage) {
        this.bloom = bloom;
        this.source = source;
        this.coverage = coverage;
    }

    public Optional<T> find(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid id");
        }
        String bloomKey = "bf:learners:version-3";

        if (!coverage.canTrustNegatives(bloomKey)) {
            // Filter chưa backfill hoặc trạng thái đồng bộ chưa rõ.
            return source.findById(id);
        }

        final boolean maybePresent;
        try {
            maybePresent = bloom.mightContain(bloomKey, id);
        } catch (RuntimeException redisUnavailable) {
            // Redis không sẵn sàng: không được biến thành NOT_FOUND.
            return source.findById(id);
        }

        if (!maybePresent) {
            return Optional.empty();
        }
        // Positive có thể là false positive; phải xác minh ở nguồn exact.
        return source.findById(id);
    }
}
```

**Chỗ cần bổ sung trong production:**

1. Quyền truy cập/tenant phải được áp dụng trong `SourceOfTruthPort`; Bloom positive không cấp quyền.
2. `canTrustNegatives` là trạng thái coverage có **ngữ nghĩa theo version/epoch**, không chỉ một boolean hardcoded; dữ liệu phải được cập nhật trước khi cho phép dùng negative shortcut.
3. Redis filter key phải version hóa, backfill đầy đủ và cutover nguyên tử về namespace.
4. Khi database thêm ID mới, cần định nghĩa thứ tự giao dịch và cập nhật filter. Nếu ghi DB trước rồi Bloom cập nhật bất đồng bộ, trong khoảng trễ **negative shortcut là không an toàn**.
5. Có circuit breaker, timeout, rate limit và metrics để tránh Redis lỗi làm DB bị quá tải vì tất cả request fallback.
6. Nếu lookup có tác động nghiệp vụ (ví dụ cấp quyền), ngay cả kết quả source cũng phải kiểm tra transaction/time-of-check-versus-time-of-use.

Lưu ý: `String.isBlank()` cần Java 11+. Nếu dự án chạy Java 8, thay bằng kiểm tra trim phù hợp.

### 15.3. Java sizing Bloom không phụ thuộc Redis client

```java
public final class BloomSizing {
    private BloomSizing() {}

    public record Plan(long bits, long bytes, int hashFunctions) {}

    public static Plan estimate(long capacity, double falsePositiveRate) {
        if (capacity <= 0 ||
                !Double.isFinite(falsePositiveRate) ||
                falsePositiveRate <= 0.0 ||
                falsePositiveRate >= 1.0) {
            throw new IllegalArgumentException("Invalid capacity or FPR");
        }
        double ln2 = Math.log(2.0);
        double bits = -capacity * Math.log(falsePositiveRate)
                / (ln2 * ln2);
        if (!Double.isFinite(bits) || bits > Long.MAX_VALUE - 8.0) {
            throw new IllegalArgumentException("Capacity too large");
        }
        long m = (long) Math.ceil(bits);
        int k = (int) Math.max(1,
                Math.ceil(((double) m / capacity) * ln2));
        long bytes = (m + 7L) / 8L;
        return new Plan(m, bytes, k);
    }

    public static void main(String[] args) {
        Plan plan = estimate(1_000_000L, 0.01);
        System.out.println(plan.bits());          // ~9.6 million bits
        System.out.println(plan.bytes());         // ~1.2 MB
        System.out.println(plan.hashFunctions()); // ~7
    }
}
```

Ví dụ dùng **Java record (Java 16+)** và chỉ tính ước lượng lý thuyết, không phản ánh chính xác bộ nhớ Redis server. Muốn Java 11, thay record bằng class dữ liệu thông thường. Bộ mã thực thi `BF.RESERVE` của client cần được kiểm tra với phiên bản Lettuce/Jedis đang dùng.

### 15.4. Adapter Java cho các sketch

Pseudocode:

```java
// Các method dưới đây là interface của dự án, không phải Lettuce API chuẩn.
sketchPort.addUniqueVisitor("hll:visitors:2026-11-29", userId);
long visitorsEstimate = sketchPort.uniqueEstimate("hll:visitors:2026-11-29");

sketchPort.recordSearchTerm("cms:queries:2026-11-29", query, 1);
long queryCountEstimate = sketchPort.frequencyEstimate("cms:queries:2026-11-29", query);

sketchPort.recordLatency("td:latency:api-a:5min", latencyMs);
double p99Estimate = sketchPort.quantile("td:latency:api-a:5min", 0.99);
```

Không gộp `visitorsEstimate`, `queryCountEstimate` và `p99Estimate` thành một loại “estimatedCount” chung. Chúng có **đơn vị, sai số và semantics hoàn toàn khác nhau**. API/metrics phải mô tả rõ thuật toán và window.

## 16. Benchmark sai số và bộ nhớ đúng cách

Không đánh giá chỉ bằng một ví dụ có ba ID. Hãy lập một tập dữ liệu có phân bố thật hoặc mô phỏng giống production:

```text
Dataset A: uniform IDs, ít trùng
Dataset B: Zipf / long-tail, vài item cực phổ biến
Dataset C: IDs có độ dài thay đổi, nhiều trùng
Dataset D: insert/delete/retry/late events
Dataset E: latency có outlier, burst và ngày/đêm khác nhau
```

### 16.1. Benchmark HyperLogLog

1. Tạo ground truth exact bằng Set hoặc SQL `COUNT(DISTINCT id)` trên cùng sample.
2. Ghi những ID đó vào HLL.
3. So sánh `PFCOUNT` và số exact.
4. Lặp trên nhiều sample/hash distributions và nhiều mức cardinality.
5. Báo mean/median relative error, spread và các trường hợp lệch lớn.
6. Đo `MEMORY USAGE`, throughput cập nhật và thời gian query.

Không kết luận “HLL luôn chính xác” nếu một lần `PFCOUNT` vô tình bằng exact.

### 16.2. Benchmark Bloom/Cuckoo

Cần phân biệt:

- **Positive test:** danh sách ID chắc chắn đã được insert thành công.
- **Negative test:** danh sách ID chắc chắn chưa từng được insert.
- **FPR quan sát:** `falsePositives / testedNegatives`.
- **FNR quan sát:** `falseNegatives / testedPositives`, phải bằng 0 với Bloom chuẩn đã ingest đúng (nếu không có lỗi vận hành).

Với Bloom 1% target, chạy 100 kiểm tra âm không đủ để xác nhận FPR ổn định: kết quả có thể ngẫu nhiên 0, 1 hay vài false positive. Cần số sample đủ lớn và khoảng tin cậy/biến thiên thống kê.

Đối với Cuckoo, test thêm:

- Duplicate adds và số slot bị chiếm.
- Xóa item đã có.
- Thử hành vi nếu xóa item không có (chỉ trên lab).
- Fill ratio/capacity và mở rộng subfilter.
- FPR sau khi insert/delete nhiều vòng.

### 16.3. Benchmark CMS và Top-K

Lưu exact counts bằng Hash/ZSet trong dataset kiểm thử. Sau đó:

```text
Mỗi item:
  exact = number of input occurrences
  cms   = CMS.QUERY
  error = cms - exact

Metrics:
  max absolute error
  error distribution
  overestimate frequency
  heavy-hitter recall@K
  top-K Jaccard / overlap với exact top-K
  memory, p95 query/update latency
```

Với CMS, phải ghi lại **tổng số event N**, vì error bound theo `\varepsilon N`. Với Top-K, đo riêng **top-K inclusion** và **count estimate error**.

### 16.4. Benchmark t-digest

1. Lấy raw latency có timestamp, đơn vị ms, không trộn microseconds.
2. Dựng exact quantile theo cùng định nghĩa percentile và sample.
3. Ghi vào t-digest theo các COMPRESSION khác nhau.
4. So sánh sai số ở p50/p90/p95/p99/p99.9 và ở nhiều sample sizes.
5. Kiểm tra riêng tail outliers, biến động theo thời gian, cửa sổ ít mẫu.
6. Đo memory, thời gian ingest, thời gian truy vấn và độ ổn định dưới tải.

Nếu p99 chỉ dựa trên 20 mẫu, một sự kiện outlier có thể khiến percentile biến động mạnh ngay cả khi thuật toán tính exact. **Sai số do sampling/thiếu dữ liệu** khác **sai số do t-digest**; phải tách khi báo kết quả.

### 16.5. Bảng metric vận hành

| Cấu trúc | Metric cần đo |
|---|---|
| HLL | Unique exact vs estimate, relative error, memory, cardinality/window |
| Bloom | FPR/FNR quan sát, fill/capacity, số subfilter, query bypass rate |
| Cuckoo | FPR, delete/insert failures, load factor, duplicate operations |
| CMS | N, error tuyệt đối vs exact, overflow, update/query QPS |
| Top-K | Recall@K, count deviation, thay đổi heavy hitters, memory |
| t-digest | Error p95/p99, sample count, compression, window age |
| Tất cả | p50/p95/p99 Redis latency, CPU, network, memory fragmentation, replication lag |

**Quy tắc:** benchmark trong điều kiện **cùng cấu hình, dataset và workload**, không chỉ lấy memory lý thuyết từ README.

## 17. TTL, sliding windows, replication và Redis Cluster

### 17.1. TTL thường áp dụng cho cả key sketch

```redis
EXPIRE hll:visitors:2026-11-29 86400
```

Lệnh này đặt hạn cho **toàn bộ HLL**, không xóa “một user” bên trong HLL. Cũng tương tự với Bloom/Cuckoo/CMS/Top-K/t-digest: TTL key không tự thực hiện cơ chế một entry riêng hết hạn đúng thời điểm.

Nếu muốn thống kê theo giờ:

```text
hll:visitors:2026-11-29:08
cms:queries:2026-11-29:08
topk:keywords:2026-11-29:08
td:latency:api-a:2026-11-29:08
```

Quản lý cửa sổ theo key giúp kiểm soát retention. Tuy nhiên, **sliding window liên tục** khó hơn: không phải sketch nào cũng hỗ trợ trừ/xóa mẫu cũ khỏi một sketch đã gộp. Có thể cần chia bucket nhỏ rồi query/merge trong phạm vi cần thiết, hoặc rebuild từ stream/time-series.

### 17.2. HyperLogLog merge không đồng nghĩa phép trừ

HLL có `PFMERGE` để hợp nhất tập unique của nhiều key; nhưng không có phép `PFUNMERGE` chuẩn để trừ người chỉ xuất hiện ở ngày trước. Nếu một dashboard cần rolling 7 ngày, có thể merge các HLL ngày phù hợp vào một key tạm rồi bỏ khi cửa sổ dịch chuyển. Redis Cluster phải kiểm soát **same-slot** cho các lệnh merge nhiều key; không đặt mọi key toàn hệ vào cùng tag nếu dẫn đến hot shard.

### 17.3. CMS/Top-K/t-digest và dữ liệu đến muộn

Nếu sự kiện 07:59 đến vào lúc 08:05, ứng dụng cần xác định ghi vào sketch bucket **thời gian event** hay bucket **thời gian xử lý**. Hai định nghĩa cho báo cáo khác nhau. Với at-least-once delivery, duplicate event sẽ làm sai frequency/percentile nếu không dedup từ trước.

Nếu có **retraction** (“event cũ hóa ra sai”), nhiều cấu trúc probabilistic không thể xóa/giảm đúng một item tùy ý. Phải có source log và kế hoạch rebuild/replay có version.

### 17.4. Một key thuộc một primary

Trong Redis Cluster, một sketch key nằm trên một hash slot/primary, không được tự trải các counter/bit của chính key đó qua nhiều primary. Một sketch toàn cục có update QPS rất cao có thể thành **hot key** dù memory nhỏ.

Giải pháp:

- Chia sketch theo tenant/region/bucket/time.
- Gộp kết quả ở tầng báo cáo nếu thuật toán hỗ trợ đúng phép merge.
- Tránh nhét nhiều cấu trúc cùng hash tag quá rộng khiến mọi key vào một slot.
- Lưu ý một số phép merge nhiều key yêu cầu same-slot hoặc dùng tổng hợp ở ứng dụng.
- Đo CPU, latency và replication lag của primary chịu tải, không chỉ `MEMORY USAGE`.

### 17.5. Atomicity không phải durability

Một lệnh `PFADD`, `BF.ADD` hay `CMS.INCRBY` được xử lý theo lịch command trên Redis, nhưng write đã ACK không mặc định chứng minh **đã fsync hoặc đã được replica khác lưu bền vững**. Nếu failover làm mất một số cập nhật, sketch có thể thấp hơn thực tế hoặc filter thiếu item, gây lỗi đáng kể cho logic negative shortcut.

Với thống kê có thể tái tính, thường nên có nguồn event bền vững để rebuild. Với logic không thể chịu mất trạng thái, phải đánh giá AOF/RDB, replication/failover, backup, idempotency, recovery và nguồn dữ liệu chính; không dựa trên “xác suất sai rất nhỏ” để giải quyết bài toán durability.

## 18. Lỗi triển khai thường gặp

| Triệu chứng | Sai lầm | Cách xử lý |
|---|---|---|
| `BF.RESERVE` báo unknown command | Server không có tính năng Bloom/ACL | Kiểm tra version/module và quyền lệnh |
| Unique report sai vài % | Dùng HLL nhưng hiểu là exact | Báo estimate, đo error vs ground truth |
| Cấp voucher cho cùng user hai lần | Dùng `PFADD` trả 1 làm dedup | Dùng ledger/unique constraint |
| Từ chối user hợp lệ | Dựa vào Bloom negative khi chưa backfill | Fallback DB cho đến khi filter coverage PASS |
| Coi Bloom positive là tồn tại thật | Bỏ qua false positive | Lookup DB để xác minh |
| Cuckoo bị false negative sau delete | Xóa theo fingerprint chưa xác thực item | Chỉ xóa item đã xác nhận, kiểm soát nguồn exact |
| Filter insert chậm sau vài tháng | Capacity quá nhỏ, nhiều subfilters | Reserve theo n, version/migration/rebuild |
| CMS dự đoán item ít lượt sai lớn | Error theo **N tổng**, không theo item | Giảm epsilon hoặc dùng exact counter |
| CMS count tăng gấp đôi | Event replay/duplicate | Dedup hoặc chấp nhận semantics số lượt xử lý |
| TOPK.LIST thiếu một item thật trong top | Approximate heavy hitters | So sánh exact, tăng quality parameters |
| p99 dashboard không khớp log | t-digest approx, khác sample/window | Cố định window và exact baseline |
| t-digest báo p99 của cả năm | Dùng một key không chia window | Phân key theo thời gian, retention/merge |
| Memory cao hơn công thức | Object/allocator/subfilters/index overhead | `MEMORY USAGE` và `INFO memory` |
| Một primary nóng | Sketch update toàn cục trên một key | Chia shard/time/tenant |
| Số liệu giảm sau failover | Write chưa replica/fsync | Review durability/RPO, rebuild from log |
| Sai quyền truy cập | Dùng bộ lọc xác suất làm authorization | Nguồn exact có ACL/domain logic |

### 18.1. Lệnh preflight và quan sát

```bash
redis-cli COMMAND INFO PFADD
redis-cli COMMAND INFO BF.RESERVE
redis-cli COMMAND INFO CF.RESERVE
redis-cli COMMAND INFO CMS.INITBYPROB
redis-cli COMMAND INFO TOPK.RESERVE
redis-cli COMMAND INFO TDIGEST.CREATE

redis-cli INFO memory
redis-cli INFO commandstats
redis-cli INFO replication
redis-cli SLOWLOG GET 10
```

Một lệnh `COMMAND INFO` không có thông tin về command có thể biểu thị chưa được hỗ trợ; đừng tự động tạo sketch nếu tính năng chưa có hoặc ACL không cho phép. Việc bộ lọc hỗ trợ trong Redis 8/Open Source, Redis Bloom module hoặc managed service phụ thuộc phiên bản và cấu hình deployment.

### 18.2. Memory trực tiếp cho từng key

```bash
redis-cli MEMORY USAGE lab:spec:users
redis-cli MEMORY USAGE lab:spec:hll:today
redis-cli MEMORY USAGE lab:spec:bloom
redis-cli MEMORY USAGE lab:spec:cuckoo
redis-cli MEMORY USAGE lab:spec:cms:search
redis-cli MEMORY USAGE lab:spec:topk:queries
redis-cli MEMORY USAGE lab:spec:latency
```

Trên một số bản/phân phối, cách module khai báo thống kê memory có thể khác, nên nếu `MEMORY USAGE` không cho đủ số liệu cần xem lệnh `BF.INFO`, `CF.INFO`, `CMS.INFO`, `TOPK.INFO`, `TDIGEST.INFO` và số liệu allocator tổng thể.

## 19. Bài thực hành có lời giải định hướng

Các bài dùng namespace `lab:spec:` và chỉ chạy trên **Redis phục vụ học tập**. Bài dùng `PF*` có thể chạy trên Redis core hỗ trợ HyperLogLog; các bài `BF.*`, `CF.*`, `CMS.*`, `TOPK.*`, `TDIGEST.*` yêu cầu server có tính năng tương ứng. Không chạy `FLUSHALL` hoặc xóa key không được giao trong production.

### Bài 1 — Set exact và HyperLogLog

```bash
redis-cli DEL lab:spec:ex1:set lab:spec:ex1:hll
redis-cli SADD lab:spec:ex1:set a b c a b
redis-cli PFADD lab:spec:ex1:hll a b c a b
redis-cli SCARD lab:spec:ex1:set
redis-cli PFCOUNT lab:spec:ex1:hll
redis-cli SISMEMBER lab:spec:ex1:set b
```

**Yêu cầu:** chọn cách đếm exact, cách đếm estimate và giải thích vì sao không thể dùng `PFCOUNT` để liệt kê ba ID hay xác nhận ID b có trong tập.

**Đáp án:** Set có cardinality **chính xác bằng 3**. HLL trả ước lượng, thường gần/trùng 3 với dữ liệu nhỏ nhưng không có bảo đảm exact cho mọi dataset; không có member enumeration/membership exact. Dùng `SISMEMBER` hoặc database nếu cần quyết định chính xác.

### Bài 2 — Sizing Bloom cho một triệu ID

Cho `n=1.000.000`, `p=0.01`. Tính số bit, byte và số hàm băm gần đúng, rồi giảm FPR xuống `p=0.001`.

```text
n = 1_000_000
p1 = 0.01
p2 = 0.001
m = -n * ln(p) / (ln(2)^2)
k = ceil(-ln(p) / ln(2))
```

**Đáp án:** p1 cần khoảng 9,585 triệu bit (~1,20 MB) và khoảng 7 hash functions. p2 cần khoảng 14,378 triệu bit (~1,80 MB) và khoảng 10 hash functions. Memory thô tăng xấp xỉ 50%, **không** phải tăng 10 lần khi giảm FPR từ 1% xuống 0,1%.

Thử trên server:

```redis
BF.RESERVE lab:spec:ex2:bf 0.001 1000000
BF.INFO lab:spec:ex2:bf
```

So sánh số liệu BF.INFO với tính toán lý thuyết và giải thích overhead.

### Bài 3 — False positive không phải false negative

```bash
redis-cli BF.RESERVE lab:spec:ex3:bf 0.01 1000
redis-cli BF.ADD lab:spec:ex3:bf alice
redis-cli BF.ADD lab:spec:ex3:bf bob
redis-cli BF.EXISTS lab:spec:ex3:bf alice
redis-cli BF.EXISTS lab:spec:ex3:bf never-added
```

**Yêu cầu:** nếu `BF.EXISTS never-added` trả 1 thì có nghĩa gì? Nếu trả 0 thì có thể kết luận gì? Nếu database có `carol` nhưng event thêm carol vào Bloom chưa chạy, `BF.EXISTS carol=0` có cho phép API trả 404 không?

**Đáp án:** positive chỉ nghĩa “có thể có”, phải kiểm tra nguồn exact; negative nghĩa item không ở filter đã được ghi đúng. Khi DB/filter chưa đồng bộ, không thể trả 404 chỉ bằng negative. Không giả định lab sẽ tạo false positive trong vài phép thử.

### Bài 4 — Cuckoo: insert lặp và xóa

```bash
redis-cli CF.RESERVE lab:spec:ex4:cf 100
redis-cli CF.ADD lab:spec:ex4:cf alice
redis-cli CF.ADD lab:spec:ex4:cf alice
redis-cli CF.COUNT lab:spec:ex4:cf alice
redis-cli CF.DEL lab:spec:ex4:cf alice
redis-cli CF.COUNT lab:spec:ex4:cf alice
```

**Yêu cầu:** giải thích vì sao CF.ADD lặp có thể tạo nhiều dấu vết fingerprint, và tại sao không nên gọi `CF.DEL unknown` chỉ vì một lần CF.EXISTS trả 1.

**Đáp án:** Cuckoo có thể giữ dấu vết của insert lặp, chịu collision; CF.COUNT có tính xác suất. Xóa một fingerprint không xác minh ở nguồn chính có thể vô tình ảnh hưởng item khác. Kiểm tra duplicate và quy trình delete từ nguồn exact trước khi dùng trong nghiệp vụ.

### Bài 5 — CMS và sai số theo tổng N

```bash
redis-cli CMS.INITBYPROB lab:spec:ex5:cms 0.001 0.01
redis-cli CMS.INCRBY lab:spec:ex5:cms redis 7 java 3 python 1
redis-cli CMS.QUERY lab:spec:ex5:cms redis java python unknown
redis-cli CMS.INFO lab:spec:ex5:cms
```

**Yêu cầu:** nếu N thực tế tăng lên 10 triệu, sai số cộng thêm theo epsilon=0.001 có thể ở cỡ bao nhiêu? Item chỉ có 10 lượt có thể bị estimate 50 hay 200 mà vẫn trong biên xác suất không?

**Đáp án:** `epsilon*N = 10000`, nên các sai lệch nêu ra có thể nằm trong cận lý thuyết cho từng item, tùy collision. CMS phù hợp thống kê item phổ biến hơn là bill/ledger chính xác theo user. Với dữ liệu nhỏ thường không có collision đáng kể; không suy từ lab rằng CMS luôn exact.

### Bài 6 — Top-K sketch và ZSet exact

```bash
redis-cli TOPK.RESERVE lab:spec:ex6:topk 3 100 5 0.9
redis-cli TOPK.ADD lab:spec:ex6:topk red blue red green red blue yellow red
redis-cli TOPK.LIST lab:spec:ex6:topk WITHCOUNT

redis-cli ZINCRBY lab:spec:ex6:exact 4 red
redis-cli ZINCRBY lab:spec:ex6:exact 2 blue
redis-cli ZINCRBY lab:spec:ex6:exact 1 green
redis-cli ZINCRBY lab:spec:ex6:exact 1 yellow
redis-cli ZRANGE lab:spec:ex6:exact 0 2 REV WITHSCORES
```

**Yêu cầu:** so sánh thành phần top-3, counts và memory. Nếu green/yellow cùng tần suất, tiêu chí nào quyết định “hạng 3” ở bản exact? Có nên coi thứ tự của TOPK.LIST là kết quả kiểm toán không?

**Đáp án:** red có 4, blue có 2, green/yellow có 1 theo dữ liệu exact. ZSet có quy tắc tie-break theo member khi score bằng nhau; sketch Top-K là approximate, không bảo đảm luôn giống exact trong mọi luồng.

### Bài 7 — t-digest và phân vị

```bash
redis-cli TDIGEST.CREATE lab:spec:ex7:td COMPRESSION 100
redis-cli TDIGEST.ADD lab:spec:ex7:td 10 12 13 14 15 20 21 25 120 200
redis-cli TDIGEST.QUANTILE lab:spec:ex7:td 0.5 0.95 0.99
redis-cli TDIGEST.CDF lab:spec:ex7:td 20
redis-cli TDIGEST.INFO lab:spec:ex7:td
```

**Yêu cầu:** phân biệt p99 và max; giải thích tại sao với 10 mẫu kết quả percentile rất nhạy với 120/200, và vì sao không thể dùng kết quả này làm p99 của “5 phút gần nhất” nếu key giữ cả năm.

**Đáp án:** p99 là phân vị cao, còn max là giá trị lớn nhất; chúng có thể gần nhau khi mẫu rất ít, nhưng không đồng nhất. Phân vị 0,99 trên t-digest là ước lượng từ các mẫu đã ghi vào key; muốn window cần chia key/retention đúng.

### Bài 8 — Lựa chọn cho hệ thống chống cache penetration

Một bảng sản phẩm có 10 triệu ID. Mỗi giây có nhiều request tìm ID không tồn tại. Business yêu cầu:

- Không được trả 404 nhầm cho ID đã tồn tại.
- Có thể chấp nhận một tỷ lệ nhỏ request không tồn tại vẫn truy vấn DB.
- Hệ thống có quy trình backfill và CDC đồng bộ.

**Yêu cầu:** chọn Set hay Bloom, phân loại false positive và đề xuất quy trình cutover.

**Đáp án định hướng:** Bloom là prefilter tốt nếu false positive chỉ gây thêm DB lookup. Trước khi backfill/CDC bắt kịp, không dùng negative shortcut; dùng nguồn chính. Khi filter đủ coverage và cutover có version, negative có thể bỏ qua DB theo contract; positive luôn xác minh. Có cơ chế fallback nếu Redis unavailable/coverage không chắc.

### Bài 9 — Top 10 có được dùng để thưởng tiền?

Sản phẩm muốn tặng voucher 500.000 đồng cho đúng 10 người hoạt động tích cực nhất. Dữ liệu event có replay và một số user sát ranh giới hạng 10/11.

**Yêu cầu:** Top-K sketch có thể quyết định danh sách chốt thưởng không? Cần mô hình nào?

**Đáp án:** không nên dùng Top-K approximate làm nguồn cuối. Dùng event nguồn có idempotency, exact counters/ZSet hoặc database, quy tắc tie-break rõ ràng và snapshot thời điểm chốt; Top-K có thể phát hiện candidate ban đầu, nhưng phải xác minh exact cả những người có khả năng ở quanh ranh giới.

### Bài 10 — Chọn thiết kế theo window và Cluster

Một hệ thống thu thập 50 triệu event/ngày trên 20 tenant, dashboard cần unique visitors mỗi giờ, hot search terms mỗi 5 phút và p99 latency theo API mỗi 1 phút.

**Yêu cầu:** thiết kế key naming, TTL, phân vùng, nguồn rebuild và dashboard metadata.

**Đáp án định hướng:**

```text
hll:unique:{tenant-001}:2026-11-29:08
topk:query:{tenant-001}:2026-11-29:08:00
td:latency:{tenant-001}:api-a:2026-11-29:08:00
```

*Lưu ý:* cùng hash tag `{tenant-001}` đưa các key của tenant đó về cùng slot; chỉ dùng khi thật cần same-slot operations. Nếu tenant lớn/hot, chọn hash tag có phân vùng tốt hơn hoặc bỏ tag để phân bố slot. Đặt TTL theo retention, hỗ trợ late events, rebuild từ nguồn event và công bố window/sample count/error semantics.

## 20. Câu hỏi tự kiểm tra

1. Sai số cardinality của HLL khác false-positive rate của Bloom thế nào?
2. 0,81% standard error của HLL có phải mọi kết quả đều nằm trong ±0,81% không?
3. Vì sao `PFADD` trả 1 không chứng minh item là ID mới?
4. Một HLL có thể liệt kê chính xác danh sách người đã truy cập không?
5. `SCARD` và `PFCOUNT` khác nhau ra sao?
6. Bloom trả 1 có nghĩa item chắc chắn tồn tại trong database không?
7. Vì sao Bloom chuẩn không hỗ trợ xóa một item bằng cách reset bit?
8. Bloom 1% FPR với một triệu **negative lookups** dự kiến có bao nhiêu false positive?
9. Vì sao `capacity` và `error_rate` ảnh hưởng trực tiếp tới memory Bloom?
10. Nếu Bloom đã backfill nhưng consumer CDC lỗi, negative shortcut có còn an toàn không?
11. CF.ADD lặp và CF.DEL có những nguy cơ gì so với Redis Set?
12. CMS có báo chính xác tần suất của item xuất hiện 10 lần trong luồng 50 triệu event không?
13. Vì sao CMS thường overestimate thay vì underestimate khi increments không âm?
14. Tham số `probability` trong CMS.INITBYPROB có vai trò gì?
15. CMS.QUERY có tự tìm ra các item chưa biết thuộc top 10 không?
16. TOPK.LIST WITHCOUNT khác ZREVRANGE trên exact counter ZSet như thế nào?
17. Tại sao hai item sát nhau ở ranh giới top-K làm bài toán sketch khó?
18. p99 latency là gì và vì sao không bằng max latency?
19. Tham số COMPRESSION của t-digest có phải sai số bằng 1/COMPRESSION không?
20. Tại sao không thể dùng một t-digest tồn tại cả năm cho SLO 5 phút?
21. Bitmap chính xác có thể tiết kiệm hơn Set trong tình huống nào?
22. Tại sao bit offset lớn tùy tiện có thể làm Redis String phình to?
23. Tất cả sketch có thể xóa riêng một event cũ để tạo sliding window chính xác không?
24. Khi nào cần duy trì nguồn event log để rebuild sketch?
25. Vì sao một sketch vài KB vẫn có thể trở thành hot key trong Redis Cluster?
26. Tại sao phải tách “Redis command atomic” khỏi “write được lưu bền qua failover”?
27. Những error metrics nào bạn sẽ dùng để so sánh HLL, Bloom, CMS, Top-K và t-digest?
28. Sai số nào không được chấp nhận nếu quyết định cấp quyền truy cập tài liệu riêng tư?

## 21. Checklist triển khai và tổng kết

| Hạng mục | Điều cần xác nhận |
|---|---|
| **Câu hỏi dữ liệu** | Unique? Membership? Frequency? Top-K? Percentile? Hay exact ledger? |
| **Tác động sai số** | Được phép false positive/estimate lệch mức nào, trong thời gian bao lâu? |
| **Cấu trúc** | Set/Bitmap/Hash/ZSet exact hay HLL/Bloom/Cuckoo/CMS/Top-K/t-digest? |
| **Version** | Server có đúng lệnh/tính năng và ACL? |
| **Capacity** | N, U, FPR, epsilon, delta, compression, rate update/delete |
| **Dữ liệu nguồn** | Có thể rebuild sau mất dữ liệu/đổi tham số/migration? |
| **Window** | Theo event-time hay processing-time, retention và late events? |
| **Memory** | Payload lý thuyết, MEMORY USAGE, allocator/index/subfilters |
| **Latency** | p50/p95/p99 command & API, CPU, network, hot shard |
| **Cluster** | Key/slot, multi-key merge, hashing, partition theo tenant/time |
| **Consistency** | Filter có ingest đủ, CDC/backfill chưa trễ, replay/idempotency? |
| **Durability** | AOF/RDB, replication, failover, backup/RPO/RTO |
| **Bảo mật** | ACL/TLS, quyền tenant, không dùng sketch làm authorization |
| **Đánh giá** | Ground truth exact, FPR/relative error/recall@K/quantile error |
| **Báo cáo** | Có ghi rõ approximate, algorithm, window, sample count? |

### Bảng ghi nhớ nhanh

| Cấu trúc | Trả lời tốt nhất | Nhược điểm cốt lõi |
|---|---|---|
| Redis **Set** | Thành viên/unique exact | Memory tăng theo số member |
| **Bitmap** | Membership exact của ID số có miền dày | Offset cao gây cấp phát lớn |
| **HyperLogLog** | Số unique gần đúng | Không có member listing; standard error ~0,81% |
| **Bloom filter** | “Chắc chắn chưa ghi hay có thể đã ghi?” | False positive; không xóa item chuẩn |
| **Cuckoo filter** | Membership gần đúng có thao tác delete | Fingerprint collision, sizing/insert/delete phức tạp |
| **Count-Min Sketch** | Tần suất của một item đã biết | Overestimate; error theo tổng N |
| **Top-K** | Các item xuất hiện phổ biến | Có thể miss heavy hitter/tie hoặc sai count |
| **t-digest** | p50/p95/p99/CDF của dòng số | Approximate quantile, không giữ event |
| **String/Hash counter** | Số đếm exact theo key/field | Cần nguồn idempotency cho replay |
| **Sorted Set** | Top-N exact theo score | Memory tăng theo cardinality |

**Kết luận:** lựa chọn dữ liệu chuyên biệt trong Redis không phải cuộc thi “cấu trúc nào ít byte nhất”. Câu hỏi đúng là: **một kết quả sai có hậu quả gì, sai kiểu nào, được lệch bao nhiêu, trong cửa sổ nào và có thể phục hồi thế nào?** Khi sai số phục vụ dashboard/gợi ý, cấu trúc probabilistic có thể giảm memory và chi phí đáng kể. Khi kết quả điều khiển quyền truy cập, tiền, tồn kho hoặc đối soát, phải có nguồn dữ liệu **chính xác và bền vững**, dùng sketch như lớp tối ưu phụ trợ nếu phù hợp.

### Tài liệu Redis chính thức

- [Probabilistic data types](https://redis.io/docs/latest/develop/data-types/probabilistic/) — nhóm các cấu trúc ước lượng.
- [Redis HyperLogLog](https://redis.io/docs/latest/develop/data-types/probabilistic/hyperloglogs/) — cardinality, 12 KiB, standard error.
- [PFADD](https://redis.io/docs/latest/commands/pfadd/), [PFCOUNT](https://redis.io/docs/latest/commands/pfcount/) và [PFMERGE](https://redis.io/docs/latest/commands/pfmerge/) — thao tác HLL.
- [Bloom filter](https://redis.io/docs/latest/develop/data-types/probabilistic/bloom-filter/) và [BF.RESERVE](https://redis.io/docs/latest/commands/bf.reserve/) — FPR, capacity, memory và scaling.
- [Cuckoo filter](https://redis.io/docs/latest/develop/data-types/probabilistic/cuckoo-filter/) và [CF.RESERVE](https://redis.io/docs/latest/commands/cf.reserve/) — membership gần đúng có delete.
- [Count-Min Sketch](https://redis.io/docs/latest/develop/data-types/probabilistic/count-min-sketch/) và [CMS.INITBYPROB](https://redis.io/docs/latest/commands/cms.initbyprob/) — ước lượng tần suất.
- [Top-K](https://redis.io/docs/latest/develop/data-types/probabilistic/top-k/) và [TOPK.RESERVE](https://redis.io/docs/latest/commands/topk.reserve/) — heavy hitters.
- [t-digest](https://redis.io/docs/latest/develop/data-types/probabilistic/t-digest/) và [TDIGEST.QUANTILE](https://redis.io/docs/latest/commands/tdigest.quantile/) — ước lượng phân vị.
- [Redis Sets](https://redis.io/docs/latest/develop/data-types/sets/), [Bitmaps](https://redis.io/docs/latest/develop/data-types/bitmaps/) và [Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/) — các lựa chọn exact để so sánh.
