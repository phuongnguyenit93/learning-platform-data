# Đối soát kết quả tăng dần với kết quả tính lại

Một dashboard doanh thu được cập nhật ngay khi có giao dịch mới, không cần đọc lại toàn bộ lịch sử ở mỗi lần nhận sự kiện. Cách đó gọi là **xử lý tăng dần** (*incremental processing*): giữ trạng thái hiện tại và chỉ áp dụng phần thay đổi. Tuy nhiên, nếu một giao dịch bị gửi lại, số tiền được sửa, trạng thái đổi từ `PAID` sang `CANCELLED` hoặc timestamp được hiệu chỉnh sang ngày khác, phép cộng đơn giản rất dễ khiến báo cáo **lệch dần khỏi sự thật**.

Để phát hiện và sửa sai, ta cần một phép kiểm tra độc lập về đường xử lý: **tính lại kết quả từ một tập dữ liệu nguồn đã chốt**, rồi so sánh với kết quả mà pipeline tăng dần đã tích lũy cho **chính tập dữ liệu và phiên bản quy tắc đó**. Đây là **đối soát tăng dần với tính lại** (*incremental-versus-recompute reconciliation*).

Bài thuộc chương **Xử lý tăng dần** của module **DATA_PROCESSING**. Nội dung kết nối chuẩn hóa, lọc, biến đổi, join, group và tổng hợp bằng Java Collections và Stream API với các vấn đề của **batch, streaming, xử lý phân tán, trạng thái, cửa sổ thời gian, backpressure, checkpoint, lỗi và kiểm chứng tính đúng**. Trọng tâm là thiết kế một phép đối soát có phạm vi rõ ràng, biết phân biệt sai lệch thật với dữ liệu chưa đồng bộ và có phương án phục hồi an toàn.

## 1. Hai con đường tạo cùng một kết quả

Giả sử chỉ số cần công bố là **doanh thu đơn hàng đang ở trạng thái `PAID`**, nhóm theo `(businessDay, tenantId, segment)`:

- **Đường tăng dần:** khi nhận một sự kiện, lấy đóng góp cũ của đơn hàng (nếu có), rút nó khỏi nhóm cũ, tính đóng góp mới và thêm vào nhóm mới. Chỉ nhóm bị ảnh hưởng được cập nhật.
- **Đường tính lại:** đọc các thay đổi từ một snapshot nguồn đã chốt, xác định **phiên bản hợp lệ cuối cùng của từng đơn**, rồi dựng lại mọi nhóm và tổng từ đầu.

```mermaid
flowchart TB
    A["Nguồn sự kiện bất biến / snapshot đã chốt"] --> B["Chuẩn hóa và hợp đồng phiên bản"]
    B --> C["Nhánh tăng dần: state + rút/cộng delta"]
    B --> D["Nhánh tính lại: xác định latest state từ đầu"]
    C --> E["Snapshot kết quả tăng dần tại cutoff"]
    D --> F["Kết quả tính lại tại cùng cutoff"]
    E --> G{"So khóa nhóm, count, sum và phiên bản"}
    F --> G
    G -->|"Khớp"| H["Đánh dấu đã đối soát"]
    G -->|"Không khớp"| I["Ghi diff, khoanh vùng, sửa/tính bù"]
```

Không nên hiểu tính lại là gọi một hàm `sum()` khác trên **chính Map đang nghi ngờ**. Nếu state tăng dần đã mất một sự kiện, lấy state đó làm đầu vào “tính lại” sẽ chỉ lặp lại kết quả sai. Đường tham chiếu phải bắt đầu từ **nguồn gốc đáng tin hơn**, chẳng hạn raw log, CDC changelog, snapshot bảng nguồn hoặc sổ cái có phiên bản.

| Tiêu chí | Tăng dần | Tính lại |
| --- | --- | --- |
| Đầu vào mỗi lần xử lý | Phần thay đổi mới và trạng thái trước | Tập dữ liệu nguồn trong phạm vi đã chốt |
| Chi phí xử lý | Thường thấp khi ít khóa bị ảnh hưởng | Cao hơn, có thể phải đọc toàn lịch sử liên quan |
| Khả năng có lỗi tích lũy | Có: bỏ sót, phát lại, rút sai, checkpoint lệch | Có: nguồn hoặc công thức cũng có thể sai |
| Phù hợp | Dashboard cập nhật liên tục, stateful streaming, incremental ETL | Đối soát định kỳ, backfill, kiểm tra sau thay đổi thuật toán |
| Chỉ số cần bảo đảm | Hiệu ứng mỗi thay đổi và độ đúng state | Kết quả trên tập nguồn/version xác định |

**Tính lại không mặc nhiên là “chân lý tuyệt đối”.** Nếu cả hai nhánh cùng dùng khóa join sai, sai quy tắc tiền hoặc cùng đọc nguồn thiếu dữ liệu, chúng có thể khớp nhưng cùng sai. Vì thế còn cần kiểm thử dữ liệu mẫu có đáp án chuẩn, đối chiếu với nguồn độc lập và kiểm tra các bất biến nghiệp vụ.

## 2. Điều kiện bắt buộc: so sánh cùng phạm vi dữ liệu

Sai lầm phổ biến là so một tổng streaming vừa cập nhật tới 10:12 với một batch chỉ đọc dữ liệu tới 10:00, rồi kết luận “lệch 12 phút dữ liệu”. **Một phép đối soát chỉ có ý nghĩa khi hai phía cùng được xác định bởi cùng một đường biên.**

### 2.1. Phạm vi nguồn và cutoff

Với **file hoặc snapshot**, ranh giới có thể là `inputSnapshot=payments@v5`, ngày nghiệp vụ và danh sách file version. Với **log/CDC**, ranh giới thường là **vector offset/LSN** theo nguồn hoặc partition, không chỉ là một timestamp chung:

```text
source = payments-topic
cutoffOffsets = { partition-0: 1050, partition-1: 990 }
snapshotVersion = customer-dimension@v8
ruleVersion = revenue-v3
businessZone = Asia/Ho_Chi_Minh
outputVersion = reconcile-20261129-01
```

Nếu log có nhiều partition, “đọc tới offset 1050” không mô tả đầy đủ các partition khác. Nếu dùng CDC, cần phân biệt snapshot khởi tạo, các thay đổi tiếp theo, transaction boundary và thứ tự mà nguồn cho phép.

Với **event time**, watermark phản ánh tiến độ theo giả định của hệ xử lý; nó **không thay thế** việc chốt chính xác những sự kiện đã được đưa vào phép đối soát. Một sự kiện xảy ra ngày 28 nhưng đến ngày 29 vẫn có thể cần được đưa vào đối soát ngày 28 khi nguồn đã có nó.

### 2.2. Quy tắc và dữ liệu tham chiếu phải đồng nhất

Một bản ghi giao dịch có thể được gán phân khúc `VIP` trong snapshot khách hiện tại nhưng `NEW` trong snapshot lịch sử. Nếu đường tăng dần dùng `customers@v1` còn đường tính lại dùng `customers@v2`, chênh lệch có thể là **do thay đổi quy tắc**, không phải vì thuật toán incremental sai.

| Yếu tố phải chốt | Ví dụ | Nếu không chốt sẽ ra sao? |
| --- | --- | --- |
| Tập raw/changelog | File version, CDC LSN hoặc offset từng partition | Một phía nhận nhiều sự kiện hơn |
| Cách nhận diện đơn/sự kiện | `(tenantId, orderId)`, revision, eventId | Trùng hoặc gộp nhầm đơn |
| Schema và bộ lọc | `PAID`, quy tắc bản ghi không hợp lệ | Hai phía có tập bản ghi khác nhau |
| Thứ tự/phiên bản sửa đổi | Revision, quy tắc giải quyết conflict | Hai phía chọn trạng thái cuối khác nhau |
| Tham chiếu join | Snapshot khách, effective interval | Giao dịch được gán nhóm khác |
| Thời gian | Event time, múi giờ nghiệp vụ, window | Cùng giao dịch nằm ở ngày/cửa sổ khác |
| Số học | Currency, scale, rounding point/mode | Tổng lệch dù count bằng nhau |
| Phiên bản đầu ra | `metricVersion`, trạng thái tạm/chốt | Trộn kết quả cũ với kết quả mới |

**So sánh cùng cutoff** không chỉ là so thời điểm chạy hai job. Nó là so cùng tập sự kiện/phiên bản mà chúng được phép tính. Một pipeline tăng dần có thể chạy sau batch nhưng đang chậm một partition; nếu không kiểm tra checkpoint, kết quả sẽ không tương đương.

### 2.3. “Đúng bằng nhau” hay “chấp nhận chênh lệch”?

Với tổng tiền dùng `BigDecimal`, cùng đơn vị và hợp đồng làm tròn, thường nên so **giá trị chính xác** bằng `compareTo(...) == 0`. Số lượng bản ghi cần **bằng tuyệt đối**.

Với các chỉ số xấp xỉ như percentile sketch, HyperLogLog hoặc tổng bằng `double` trong xử lý song song, một độ chênh có thể nằm trong sai số đã được phê duyệt. Khi đó phải công bố:

```text
abs(actual - expected) <= absoluteTolerance
hoặc
abs(actual - expected) / max(abs(expected), referenceFloor)
    <= relativeTolerance
```

Không áp đặt một tolerance chung cho mọi chỉ số: chênh **1 VND** trong sổ cái có thể là lỗi bắt buộc sửa, trong khi chênh 0,1% của distinct count **xấp xỉ** có thể hợp lệ. Tolerance phải gắn với loại metric, phương pháp tính và hợp đồng nghiệp vụ, không dùng để che lỗi logic.

## 3. Muốn cập nhật đúng phải biết đóng góp cũ

Một sự kiện sửa đổi không nhất thiết đồng nghĩa “cộng thêm tiền mới”.

Ví dụ một đơn hàng `O1`:

| Thời điểm nhận | Revision | Trạng thái | Tiền VND | Ngày nghiệp vụ | Hành động đúng |
| --- | ---: | --- | ---: | --- | --- |
| Lượt 1 | 1 | PAID | 1.000 | 28/11 | Cộng 1 giao dịch, 1.000 VND |
| Lượt 2 | 2 | PAID | 1.200 | 28/11 | Rút 1.000, cộng 1.200: delta ròng +200 |
| Lượt 3 | 2 (gửi lại) | PAID | 1.200 | 28/11 | Không đổi số liệu |

Nếu đơn `O3` chuyển từ `PAID 500` sang `CANCELLED`, phải **rút đóng góp 500** và **giảm count đi 1**. Nếu sửa timestamp khiến đơn `O2` đổi từ ngày 29 sang 28/11, phải **trừ khỏi nhóm ngày 29** rồi **cộng vào nhóm ngày 28**. Chỉ cộng phần chênh tiền mà không đổi khóa nhóm là sai.

Định nghĩa đóng góp của trạng thái đơn `s` đối với chỉ số:

```text
contribution(s) =
    (groupKey(s), count=1, amount=s.amount)  nếu s.status = PAID
    không có đóng góp                     nếu s.status = CANCELLED
```

Khi thay trạng thái cũ bằng trạng thái mới:

```text
aggregate' =
    aggregate
    - contribution(oldState)
    + contribution(newState)
```

Phép “trừ”/“cộng” ở đây là **thao tác theo khóa nhóm**; không thể trừ tiền mới vào một nhóm khác vì groupKey đổi. Với các phép tính như `min/max`, distinct count, median hay Top-K, chỉ giữ tổng và count là **không đủ** để rút cực trị: cần state thích hợp hoặc tính lại phần bị ảnh hưởng.

### 3.1. Một bản ghi khác với một lần giao hàng

| Đơn vị | Ví dụ | Vai trò |
| --- | --- | --- |
| **Delivery/attempt** | Dòng 8 được gửi lại | Theo dõi số lần nhận, retry và audit |
| **Change/version** | `(T1, O1, revision=2)` | Chỉ ra một lần thay đổi logic |
| **Entity/business key** | `(T1, O1)` | Trạng thái cuối cùng của một đơn |
| **Group key** | `(2026-11-28, T1, VIP)` | Nơi đóng góp vào báo cáo |

Nếu cùng `orderId` nhưng khác tenant, đó có thể là hai đơn khác nhau. Nếu một change được giao lại, nó không được áp thêm lần nữa. Nếu một revision cũ đến sau revision mới, không được ghi đè lùi trạng thái hiện tại khi chính sách chọn revision cao nhất.

### 3.2. Những quyết định cần tách

- `APPLIED`: thay đổi hợp lệ làm cập nhật trạng thái đơn. Kể cả cập nhật từ PAID sang CANCELLED cũng là applied.
- `DUPLICATE`: cùng khóa và revision, nội dung đã chuẩn hóa giống hệt version đã biết; không phát sinh đóng góp mới.
- `STALE`: revision thấp hơn revision hiện hành; không thay trạng thái mới hơn.
- `REJECTED`: thay đổi sai hợp đồng số tiền, thời gian, khóa, schema hoặc không có tham chiếu trong snapshot được xác nhận đầy đủ.
- `CONFLICT`: cùng khóa và revision nhưng nội dung khác; phải có chính sách dừng/cách ly/đối soát, không chọn ngẫu nhiên theo thứ tự đến.
- `PENDING`: dữ liệu hợp lệ về cấu trúc nhưng đang chờ nguồn tham chiếu chưa hoàn tất; không ép thành REJECTED nếu chưa đủ căn cứ.

Trong ví dụ Java, dữ liệu lỗi bị loại khỏi **tập thay đổi hợp lệ** ở cả hai nhánh, nên revision lỗi không ghi đè trạng thái đã chấp nhận trước. Một hệ thống tài chính có thể phải **chặn công bố khi còn bản lỗi**; đó là chính sách phát hành kết quả riêng với khả năng tính được một kết quả kỹ thuật.

## 4. Đối soát ở nhiều tầng, không chỉ so một tổng

Hai tổng toàn cục có thể bằng nhau dù hai nhóm bị tráo tiền hoặc thiếu một giao dịch và nhân đôi giao dịch khác. Vì vậy, cần so sánh từng tầng.

| Tầng đối soát | Đối tượng | Điều kiểm tra |
| --- | --- | --- |
| **0. Nguồn** | Raw snapshot, partition/offset | Tập đầu vào và checksum/version có giống nhau? |
| **1. Quyết định đầu vào** | Received, applied, duplicate, stale, rejected, pending | Mọi lượt nhận có một quyết định? Reason code hợp lệ? |
| **2. Trạng thái thực thể** | Latest revision cho từng business key | Mỗi đơn có đúng trạng thái cuối tại cutoff? |
| **3. Đóng góp** | Bản ghi PAID đủ điều kiện | Có rút/cộng đúng một lần khi revision/status/group đổi? |
| **4. Nhóm** | `GroupKey -> (count,sum,...)` | Có nhóm thiếu, nhóm thừa hoặc count/sum lệch? |
| **5. Toàn cục** | Tổng các nhóm | Tổng số đơn và tổng tiền khớp với các đóng góp? |
| **6. Đầu ra** | Bảng chỉ số đã công bố | Phiên bản, upsert, checkpoint và trạng thái final có khớp? |

### 4.1. So sánh trên hợp các khóa

Phải dùng **hợp các khóa nhóm** của hai bên, không chỉ lặp qua `actual.keySet()` hoặc chỉ so những khóa mà một phía có:

```text
allKeys = keys(incrementalResult) UNION keys(recomputedResult)

for each key in allKeys:
    if key missing on either side -> MISSING_GROUP hoặc EXTRA_GROUP
    if count differs              -> COUNT_MISMATCH
    if amount differs             -> SUM_MISMATCH
    if other metrics differ       -> METRIC_MISMATCH
```

Nếu một nhóm có hai sự kiện +100 và -100 (theo hợp đồng cho phép), `sum=0` nhưng `count=2`. Bỏ nhóm vì tổng bằng 0 có thể làm mất thông tin. Cần quyết định rõ nhóm **rỗng thật sự** (count 0) khác nhóm **có tổng 0**.

Khi so `BigDecimal`, cần phân biệt **giá trị** với **biểu diễn**: `1.0` và `1.00` bằng nhau về giá trị (`compareTo=0`), nhưng có scale khác; nếu output schema quy định scale cố định, kiểm tra schema đó riêng.

### 4.2. Các bất biến của tổng hợp

Với một snapshot và chính sách phân loại loại trừ nhau:

```text
received = applied + duplicate + stale + rejected
              # nếu chưa có pending, retry hoặc conflict riêng

currentEntityCount = số business key có latest valid state
paidEntityCount    = số latest state có status PAID

sum(group.count) = paidEntityCount
sum(group.amount) = sum(amount của các latest PAID states)

for each groupKey:
    incremental.count = recomputed.count
    incremental.sum   = recomputed.sum
```

**Đếm applied không bằng đếm đơn đang PAID.** Một đơn có thể được applied nhiều revision rồi cuối cùng CANCELLED; mỗi change applied là một quyết định xử lý nhưng chỉ trạng thái mới nhất quyết định đóng góp hiện hành.

Nếu metric mang ý nghĩa **dòng bút toán bất biến (ledger)** thay vì current-state order, không dùng quy tắc chọn latest revision để tự xóa doanh thu lịch sử. Khi đó phải đối soát theo **đóng góp của từng bút toán** và những bản sửa là các bút toán bù riêng.

## 5. Bộ dữ liệu mẫu: sửa tiền, hủy đơn, chuyển ngày và gửi lại

Ta có changelog bất biến của đơn hàng, giữ theo thứ tự nhận trong một snapshot nguồn. Khách hàng được gán phân khúc bởi **một bảng tham chiếu chốt sẵn**:

| Khóa khách | Segment |
| --- | --- |
| T1/C1 | VIP |
| T1/C2 | NEW |
| T1/C3 | VIP |
| T2/C1 | TRIAL |

Tất cả số tiền là VND nguyên không âm, thời gian nguồn có offset và ngày báo cáo theo `Asia/Ho_Chi_Minh`. Chỉ `PAID` đóng góp, `CANCELLED` không đóng góp. Mỗi đơn dùng khóa ghép `(tenantId,orderId)`; version cao hơn thay trạng thái cũ.

| Lượt | Đơn | Rev | Trạng thái/tiền | Thay đổi đáng chú ý |
| ---: | --- | ---: | --- | --- |
| 1 | T1/O1 | 1 | PAID 1000 | Ngày 28, nhóm VIP |
| 2 | T1/O2 | 1 | PAID 2000 | Ngày 29, nhóm NEW |
| 3 | T1/O3 | 1 | PAID 500 | Ngày 29, nhóm VIP |
| 4 | T1/O1 | 2 | PAID 1200 | Sửa tiền: rút 1000, cộng 1200 |
| 5 | T1/O3 | 2 | CANCELLED 500 | Rút 500 và giảm count |
| 6 | T1/O4 | 1 | PAID 300 | Ngày 29, VIP |
| 7 | T1/O2 | 2 | PAID 2000 | Sửa event time: chuyển NEW từ ngày 29 sang ngày 28 |
| 8 | T1/O1 | 2 | PAID 1200 | Gửi trùng, offset thời gian khác nhưng cùng Instant |
| 9 | T1/O4 | 2 | PAID 400 | Sửa tiền: rút 300, cộng 400 |
| 10 | T1/O5 | 1 | CANCELLED 700 | Đơn hợp lệ nhưng chưa từng đóng góp |
| 11 | T2/O6 | 1 | PAID 1000 | Ngày 29, nhóm TRIAL |
| 12 | T1/O2 | 1 | PAID 2000 | Revision cũ đến sau rev 2, bỏ qua |
| 13 | T2/O7 | 1 | PAID -50 | Sai hợp đồng tiền không âm, cách ly |

**Hai checkpoint đối soát mẫu**:

| Cutoff theo lượt nhận | Số đơn PAID hiện hành | Tổng tiền hiện hành | Lý do |
| ---: | ---: | ---: | --- |
| 7 | 3 | 3.500 VND | O1=1200, O2=2000, O4=300; O3 đã hủy |
| 13 | 4 | 4.600 VND | O4 thành 400, thêm O6=1000; các lượt trùng/cũ/lỗi không cộng |

Đến cutoff 13, nhóm cuối là:

| Ngày | Tenant | Segment | Count | Sum (VND) |
| --- | --- | --- | ---: | ---: |
| 2026-11-28 | T1 | NEW | 1 | 2.000 |
| 2026-11-28 | T1 | VIP | 1 | 1.200 |
| 2026-11-29 | T1 | VIP | 1 | 400 |
| 2026-11-29 | T2 | TRIAL | 1 | 1.000 |
| **Tổng** | | | **4** | **4.600** |

Không còn nhóm ngày 29/T1/NEW vì O2 đã chuyển ngày, cũng không còn đóng góp O3 do hủy. Nếu đường tăng dần quên rút đóng góp trước khi chuyển nhóm, kết quả vẫn có thể nhìn “đẹp” nhưng sẽ thừa một nhóm và thừa 2.000 VND.

## 6. Java 17: đối soát incremental state với full rebuild

Chương trình sau là **một ví dụ tự chứa**, dùng `record`, `Map`, `TreeMap`, `BigDecimal`, Java Time và `Collectors.groupingBy`. Nó thực hiện **hai đường tính khác nhau**:

1. `Incremental` duyệt changelog theo thứ tự nhận, giữ latest state theo đơn, rút đóng góp cũ/cộng đóng góp mới vào `Map<GroupKey,Totals>`.
2. `recompute` đọc lại **toàn bộ prefix từ nguồn**, chọn revision cao nhất của mỗi đơn rồi `groupingBy` để dựng kết quả, **không đọc Map nhóm của Incremental**.
3. `diff` so sánh **hợp tất cả các khóa nhóm**, cả count và tiền. Ví dụ còn tiêm một lỗi giả vào bản sao Map để chứng minh phép so sánh phát hiện nhóm thừa.

Cả hai cùng dùng một định nghĩa schema và cùng snapshot phân khúc để bảo đảm so sánh đúng phạm vi. Trong production, nên bổ sung một phép đối chiếu **độc lập triển khai** (ví dụ truy vấn SQL từ snapshot nguồn và các golden tests) vì dùng chung hàm chuẩn hóa vẫn có thể che lỗi chung.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class IncrementalReconciliationDemo {
    record CustomerKey(String tenant, String customer) {}
    record OrderKey(String tenant, String orderId) {}

    record RawChange(String sourceRef, String tenant, String orderId,
                     long revision, String customer, String status,
                     String amountVnd, String eventTime) {}

    record OrderState(OrderKey key, long revision, String customer,
                      String segment, String status, BigDecimal amountVnd,
                      Instant eventTime) {}

    record GroupKey(LocalDate day, String tenant, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            if (d != 0) return d;
            int t = tenant.compareTo(other.tenant);
            return t != 0 ? t : segment.compareTo(other.segment);
        }
    }

    record Totals(long count, BigDecimal amount) {
        static Totals zero() {
            return new Totals(0, BigDecimal.ZERO);
        }
        Totals plus(Totals other) {
            return new Totals(count + other.count,
                              amount.add(other.amount));
        }
    }

    record Reference(Map<OrderKey, OrderState> latest,
                     Map<GroupKey, Totals> groups) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }

    static final ZoneId REPORT_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    // Validation thống nhất cho hai đường tính, không đọc state incremental.
    static OrderState normalize(
            RawChange raw, Map<CustomerKey, String> segments) {
        String tenant = required(raw.tenant(), "MISSING_TENANT");
        String orderId = required(raw.orderId(), "MISSING_ORDER_ID");
        String customer = required(raw.customer(), "MISSING_CUSTOMER");
        if (raw.revision() <= 0) {
            throw new DataProblem("INVALID_REVISION");
        }
        String status = required(raw.status(), "MISSING_STATUS")
                .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }
        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        String segment = segments.get(new CustomerKey(tenant, customer));
        if (segment == null) {
            throw new DataProblem("UNKNOWN_CUSTOMER");
        }
        return new OrderState(new OrderKey(tenant, orderId),
                              raw.revision(), customer, segment,
                              status, amount, time);
    }

    static GroupKey groupOf(OrderState state) {
        return new GroupKey(
            state.eventTime().atZone(REPORT_ZONE).toLocalDate(),
            state.key().tenant(), state.segment());
    }

    // State bị hủy/CANCELLED không còn đóng góp vào doanh thu.
    static void adjust(Map<GroupKey, Totals> groups,
                       OrderState state, int direction) {
        if (state == null || !state.status().equals("PAID")) return;
        if (direction != 1 && direction != -1) {
            throw new IllegalArgumentException("INVALID_DIRECTION");
        }
        GroupKey key = groupOf(state);
        Totals before = groups.getOrDefault(key, Totals.zero());
        Totals after = before.plus(new Totals(
            direction, state.amountVnd()
                            .multiply(BigDecimal.valueOf(direction))));

        if (after.count() < 0) {
            throw new IllegalStateException("NEGATIVE_GROUP_COUNT");
        }
        if (after.count() == 0) {
            if (after.amount().compareTo(BigDecimal.ZERO) != 0) {
                throw new IllegalStateException("NONZERO_EMPTY_GROUP");
            }
            groups.remove(key);
        } else {
            groups.put(key, after);
        }
    }

    static final class Incremental {
        final Map<OrderKey, OrderState> latest = new HashMap<>();
        final Map<GroupKey, Totals> groups = new TreeMap<>();
        final Map<CustomerKey, String> segments;
        long received, applied, duplicate, stale, rejected;

        Incremental(Map<CustomerKey, String> segments) {
            this.segments = segments;
        }

        void accept(RawChange raw) {
            received++;
            OrderState next;
            try {
                next = normalize(raw, segments);
            } catch (DataProblem ex) {
                // Bản lỗi không thay trạng thái đơn đã chấp nhận.
                // Production phải ghi sourceRef + reason vào audit/quarantine.
                rejected++;
                return;
            }

            OrderState previous = latest.get(next.key());
            if (previous != null) {
                if (next.revision() < previous.revision()) {
                    stale++;
                    return;
                }
                if (next.revision() == previous.revision()) {
                    if (next.equals(previous)) {
                        duplicate++;
                        return;
                    }
                    // Conflict cùng revision không được tự chọn theo arrival.
                    throw new IllegalStateException(
                        "CONFLICTING_REVISION at " + raw.sourceRef());
                }
            }

            // Delta: rút giá trị cũ ở nhóm cũ, rồi áp giá trị mới.
            adjust(groups, previous, -1);
            adjust(groups, next, 1);
            latest.put(next.key(), next);
            applied++;
        }
    }

    // Đường tham chiếu: quét lại raw từ đầu, chọn revision hợp lệ lớn nhất.
    static Reference recompute(
            List<RawChange> rawSnapshot,
            Map<CustomerKey, String> segments) {
        Map<OrderKey, OrderState> selected = new LinkedHashMap<>();
        for (RawChange raw : rawSnapshot) {
            OrderState state;
            try {
                state = normalize(raw, segments);
            } catch (DataProblem ex) {
                continue; // Cùng chính sách quarantine như đường incremental.
            }
            OrderState old = selected.get(state.key());
            if (old == null || state.revision() > old.revision()) {
                selected.put(state.key(), state);
            } else if (state.revision() == old.revision()
                    && !state.equals(old)) {
                throw new IllegalStateException(
                    "REFERENCE_REVISION_CONFLICT at " + raw.sourceRef());
            }
        }

        Map<GroupKey, Totals> recomputed = selected.values().stream()
            .filter(state -> state.status().equals("PAID"))
            .collect(Collectors.groupingBy(
                IncrementalReconciliationDemo::groupOf,
                TreeMap::new,
                Collectors.reducing(
                    Totals.zero(),
                    state -> new Totals(1, state.amountVnd()),
                    Totals::plus
                )
            ));
        return new Reference(selected, recomputed);
    }

    // So đủ cả khóa chỉ tồn tại ở một trong hai bên.
    static List<String> differences(
            Map<GroupKey, Totals> actual,
            Map<GroupKey, Totals> expected) {
        Set<GroupKey> allKeys = new TreeSet<>();
        allKeys.addAll(actual.keySet());
        allKeys.addAll(expected.keySet());
        List<String> result = new ArrayList<>();
        for (GroupKey key : allKeys) {
            Totals a = actual.get(key);
            Totals e = expected.get(key);
            if (a == null || e == null || a.count() != e.count()
                    || a.amount().compareTo(e.amount()) != 0) {
                result.add(key + " incremental=" + a
                           + " recomputed=" + e);
            }
        }
        return result;
    }

    static long paidCount(Map<GroupKey, Totals> groups) {
        return groups.values().stream().mapToLong(Totals::count).sum();
    }

    static BigDecimal totalAmount(Map<GroupKey, Totals> groups) {
        return groups.values().stream().map(Totals::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static void reconcileAt(
            List<RawChange> history, int cutoff,
            Map<CustomerKey, String> segments) {
        Incremental incremental = new Incremental(segments);
        for (int index = 0; index < cutoff; index++) {
            incremental.accept(history.get(index));
        }
        Reference full = recompute(history.subList(0, cutoff), segments);
        List<String> diffs = differences(incremental.groups, full.groups());

        if (incremental.received != incremental.applied
                + incremental.duplicate + incremental.stale
                + incremental.rejected
                || !incremental.latest.equals(full.latest())
                || !diffs.isEmpty()
                || paidCount(incremental.groups)
                    != paidCount(full.groups())
                || totalAmount(incremental.groups).compareTo(
                       totalAmount(full.groups())) != 0) {
            throw new IllegalStateException(
                "RECONCILIATION_FAILED: " + diffs);
        }

        System.out.printf(
            "cutoff=%d applied=%d duplicate=%d stale=%d rejected=%d "
            + "paid=%d total=%s differences=%d%n",
            cutoff, incremental.applied, incremental.duplicate,
            incremental.stale, incremental.rejected,
            paidCount(incremental.groups),
            totalAmount(incremental.groups).toPlainString(),
            diffs.size()
        );

        if (cutoff == history.size()) {
            incremental.groups.forEach((key, value) ->
                System.out.printf(
                    "%s | %s | %s | count=%d sum=%s VND%n",
                    key.day(), key.tenant(), key.segment(),
                    value.count(), value.amount().toPlainString()
                ));

            // Chỉ tiêm lỗi trên bản sao, không sửa kết quả chính thức.
            Map<GroupKey, Totals> simulatedWrong =
                new TreeMap<>(incremental.groups);
            simulatedWrong.put(
                new GroupKey(LocalDate.parse("2026-11-29"), "T1", "NEW"),
                new Totals(1, new BigDecimal("2000"))
            );
            System.out.println("injectedDifferenceKeys="
                + differences(simulatedWrong, full.groups()).size());
        }
    }

    public static void main(String[] args) {
        Map<CustomerKey, String> segments = Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T1", "C3"), "VIP",
            new CustomerKey("T2", "C1"), "TRIAL"
        );

        List<RawChange> history = List.of(
            new RawChange("changes#1", "T1", "O1", 1, "C1", "PAID",
                "1000", "2026-11-28T15:30:00Z"),
            new RawChange("changes#2", "T1", "O2", 1, "C2", "PAID",
                "2000", "2026-11-28T17:10:00Z"),
            new RawChange("changes#3", "T1", "O3", 1, "C3", "PAID",
                "500", "2026-11-28T17:20:00Z"),
            new RawChange("changes#4", "T1", "O1", 2, "C1", "PAID",
                "1200", "2026-11-28T15:30:00Z"),
            new RawChange("changes#5", "T1", "O3", 2, "C3", "CANCELLED",
                "500", "2026-11-28T17:20:00Z"),
            new RawChange("changes#6", "T1", "O4", 1, "C1", "PAID",
                "300", "2026-11-28T18:00:00Z"),
            new RawChange("changes#7", "T1", "O2", 2, "C2", "PAID",
                "2000", "2026-11-28T16:55:00Z"),
            new RawChange("changes#8", "T1", "O1", 2, "C1", " paid ",
                "1200", "2026-11-28T22:30:00+07:00"),
            new RawChange("changes#9", "T1", "O4", 2, "C1", "PAID",
                "400", "2026-11-28T18:00:00Z"),
            new RawChange("changes#10", "T1", "O5", 1, "C2", "CANCELLED",
                "700", "2026-11-28T19:00:00Z"),
            new RawChange("changes#11", "T2", "O6", 1, "C1", "PAID",
                "1000", "2026-11-28T18:30:00Z"),
            new RawChange("changes#12", "T1", "O2", 1, "C2", "PAID",
                "2000", "2026-11-28T17:10:00Z"),
            new RawChange("changes#13", "T2", "O7", 1, "C1", "PAID",
                "-50", "2026-11-28T18:00:00Z")
        );

        reconcileAt(history, 7, segments);
        reconcileAt(history, history.size(), segments);
    }
}
```

Biên dịch và chạy khi tự thực hành bằng Java 17:

```text
javac IncrementalReconciliationDemo.java
java IncrementalReconciliationDemo
```

**Kết quả dự kiến** (thứ tự khóa nhóm do `TreeMap` quy định):

```text
cutoff=7 applied=7 duplicate=0 stale=0 rejected=0 paid=3 total=3500 differences=0
cutoff=13 applied=10 duplicate=1 stale=1 rejected=1 paid=4 total=4600 differences=0
2026-11-28 | T1 | NEW | count=1 sum=2000 VND
2026-11-28 | T1 | VIP | count=1 sum=1200 VND
2026-11-29 | T1 | VIP | count=1 sum=400 VND
2026-11-29 | T2 | TRIAL | count=1 sum=1000 VND
injectedDifferenceKeys=1
```

**Giải thích:** Sau 7 lượt, O3 đã bị hủy, O1 được sửa lên 1.200 và O2 chuyển từ ngày 29 sang ngày 28. Sau 13 lượt, O4 tăng từ 300 lên 400, O6 thêm 1.000; một lần gửi lại O1 rev 2 không làm thay đổi state, revision O2 cũ không ghi đè revision mới và bản ghi tiền âm bị cách ly. Tập đơn hiện hành gồm **6 business key**, trong đó **4 PAID, 2 CANCELLED**. Kết quả của hai phương pháp khớp cả nhóm, count và tiền.

Phần `injectedDifferenceKeys=1` chứng minh nếu **quên rút đóng góp cũ của O2 khỏi nhóm ngày 29/T1/NEW**, phép đối soát trên hợp khóa sẽ phát hiện **một nhóm thừa**, dù mọi nhóm còn lại đều chính xác. Bản sao sai lệch chỉ được tạo sau khi kiểm chứng và không đụng vào state gốc.

### 6.1. Các giới hạn cố ý của ví dụ

- `List<RawChange>` trong RAM là **nguồn demo**, không phải cơ chế lưu log bền vững. Production cần immutable raw log/CDC snapshot, offset hoặc LSN, manifest và quyền truy cập phù hợp.
- Bộ xử lý tăng dần giữ latest order state và group state trong `HashMap/TreeMap`, **không có checkpoint transaction**. Một lần crash sau khi ghi sink nhưng trước khi commit offset có thể tạo hiệu ứng lặp nếu không có idempotency.
- Hai nhánh dùng **chung chuẩn hóa và lookup snapshot**. Điều đó giữ nghĩa so sánh thống nhất nhưng có thể che **lỗi logic dùng chung**; cần reference SQL/query độc lập hoặc golden data cho hệ quan trọng.
- Chính sách revision là **cao hơn thay thấp hơn**; version bằng nhau và nội dung khác làm chương trình dừng. Hệ có bản sửa hồi tố, event bù, soft-delete hoặc mốc hiệu lực khác cần hợp đồng riêng.
- Trạng thái lỗi được **đếm** trong demo nhưng chưa lưu quarantine/audit vào nơi bền vững. Trước khi công bố tài chính, cần xác nhận phạm vi bản ghi lỗi và xử lý theo tiêu chí hoàn chỉnh.
- `Map` trong RAM không có giới hạn số khóa. Với triệu đơn, cần state store có khả năng spill, partitioning, cache bounded và chính sách lưu giữ.
- Ví dụ không dùng parallel stream để thay thế một engine phân tán; Collections/Stream API ở đây chỉ mô tả lõi tính toán trên tập hữu hạn.

## 7. Làm sao để đường tính lại thực sự đáng tin?

**Độc lập về nguồn và độc lập về triển khai** không hoàn toàn giống nhau. Nếu incremental và recompute cùng đọc chung bảng kết quả sai, phép so sánh vô ích. Nếu cùng đọc raw nhưng dùng cùng một hàm phân nhóm sai, chúng có thể đồng ý với nhau mà vẫn sai nghiệp vụ.

Một thiết kế đối soát nhiều lớp có thể sử dụng:

| Kiểm chứng | Nguồn tham chiếu | Phát hiện tốt |
| --- | --- | --- |
| **Replay từ immutable changelog** | Snapshot log có offset/LSN | Bỏ sót một update, áp sai thứ tự, duplicate |
| **Rebuild từ current-state source** | Snapshot bảng đơn hàng đáng tin | Sai trạng thái cuối của thực thể |
| **Tổng hợp độc lập bằng SQL** | Cùng snapshot nguồn nhưng logic khác triển khai | Bug collector/delta/group map |
| **Golden dataset có đáp án biết trước** | Bộ mẫu thủ công có revision, late và conflict | Sai cả hai nhánh do hiểu sai hợp đồng |
| **Đối soát sổ cái/nguồn ngoài** | Chỉ số độc lập về nghiệp vụ | Thiếu nguồn, nhầm định nghĩa doanh thu |

Khi rebuild từ bảng current state, có thể không cần đọc toàn bộ log, nhưng phải chắc chắn bảng đó đã phản ánh **đúng cutoff**. Một bảng current state tại thời điểm mới hơn không phải ảnh chụp tại offset cũ; cũng không thể khôi phục mọi trạng thái lịch sử từ bảng current state hiện tại nếu không lưu version.

### 7.1. Thế nào là deterministic replay?

Để cùng raw tạo cùng kết quả, cần cố định:

- **Phiên bản quy tắc:** mã chuẩn hóa, lọc, join, định nghĩa metric, rounding;
- **Tham chiếu:** snapshot dimension, tỷ giá, timezone và quy tắc chọn effective version;
- **Phân xử phiên bản:** revision order, conflict policy, duplicate semantics;
- **Thứ tự khi cần:** một số phép “giữ bản ghi đầu tiên” đòi hỏi thứ tự nguồn ổn định; nếu nguồn không bảo đảm thứ tự, cần quy tắc chọn tất định;
- **Output semantics:** full snapshot, upsert theo khóa hay changelog delta; không cộng các snapshot như event độc lập.

Với `BigDecimal`, cộng các giá trị nguyên VND cho kết quả tái lập dễ hơn so với `double`. Nếu có phép chia hoặc làm tròn, chốt **cấp và thời điểm làm tròn** trước khi so. Với phép đo xấp xỉ, sai số/tolerance phải nằm trong hợp đồng.

## 8. Phát hiện drift và lên kế hoạch sửa

**Drift** là độ lệch giữa kết quả hiện hành và một kết quả tham chiếu tại cùng phạm vi. Có thể phân loại theo dấu hiệu để tránh khắc phục nhầm:

| Dấu hiệu | Nguyên nhân cần kiểm tra trước |
| --- | --- |
| Incremental thiếu một nhóm có trong recompute | Quên tạo state, bỏ event, TTL quá sớm, rút sai nhóm |
| Incremental có nhóm thừa | Quên rút đóng góp cũ khi đổi ngày/segment hoặc khi hủy |
| Count lệch, sum vẫn bằng | Một bản ghi mất và một bản khác được cộng nhầm giá trị cân bằng; duplicate có amount=0 |
| Count khớp, sum lệch | Cập nhật tiền sai, sai tỷ giá, rounding point/scale |
| Tổng toàn cục khớp, từng nhóm lệch | Khóa nhóm, timezone, join dimension phiên bản khác |
| Chênh đúng một lượng liên quan retry | Sink ghi trùng, partial spill được áp hai lần, checkpoint chưa phối hợp |
| Sai lệch chỉ xuất hiện sau backfill | Dùng quy tắc/snapshot khác, overlap giữa snapshot và CDC |
| Lệch tạm thời rồi tự hết | Hai nhánh chưa cùng cutoff hoặc late data chưa hoàn tất |

Một bản ghi đối soát nên mang:

```text
reconciliationRunId
sourceSnapshot / offsetVector
ruleVersion / referenceSnapshot
groupKey
incrementalCount, recomputedCount
incrementalSum, recomputedSum
countDelta, sumDelta
status: MATCH / MISMATCH / NOT_COMPARABLE / PENDING
diagnosticSourceRefs (nếu được phép)
createdAt, resolvedAt, repairVersion
```

**NOT_COMPARABLE** khác **MISMATCH**: nếu hai phía chưa cùng snapshot hoặc một bên còn pending, phải báo chưa đủ điều kiện so sánh, không tự ghi một lỗi nghiệp vụ giả.

### 8.1. Các bước phục hồi có kiểm soát

1. **Khoanh vùng:** xác định cutoff, nhóm, ngày, tenant, partition, rule/reference version và mức độ ảnh hưởng.
2. **Dừng công bố hoặc đánh dấu kết quả sơ bộ** nếu tiêu chí chất lượng bắt buộc chưa đạt. Không xóa lịch sử kết quả đã dùng khi chưa có chính sách điều chỉnh.
3. **Xác định nguồn chuẩn:** đối chiếu raw/snapshot/ledger và phân biệt sự kiện lỗi, gửi lại, sửa đổi hay chậm.
4. **Tạo kết quả tham chiếu mới:** full rebuild hoặc backfill đúng phạm vi; lưu output staging với `repairRunId`.
5. **Kiểm tra lại count, sum, khóa và lineage**; chỉ dùng dữ liệu mới sau khi mọi điều kiện qua kiểm tra.
6. **Công bố có version:** upsert/thay thế snapshot nhóm, hoặc phát changelog bù trừ nếu sink/consumer yêu cầu. Không để consumer cộng cả kết quả cũ lẫn mới.
7. **Bắt kịp phần thay đổi sau cutoff:** nếu hệ thống còn chạy liên tục, phát lại phần log từ ranh giới chốt theo giao thức nhất quán để tránh “lỗ hổng” giữa rebuild và live updates.
8. **Xác minh hậu sửa và ghi nguyên nhân gốc:** thêm test chống tái phát, metric/alert và lưu vết ai/cái gì đã sửa.

Không nên “sửa chênh lệch” bằng cách cộng tay một delta không có nguồn vào bảng kết quả chính rồi kết thúc điều tra. Một delta sửa chữa chỉ an toàn khi có **định danh, nguồn, phiên bản và cơ chế chống áp trùng**.

## 9. Batch, streaming và phân tán đối soát khác nhau thế nào?

### 9.1. Batch incremental

Với batch hằng ngày hoặc micro-batch, có thể giữ:

```text
lastProcessedSnapshot = batch-2026-11-28
newBatch = batch-2026-11-29
incrementalStateVersion = 42
recomputeSourceSnapshot = source@42
```

Mỗi batch xử lý những change mới. Sau khi hoàn tất, chạy **rebuild theo một snapshot định kỳ**, ví dụ mỗi ngày hoặc sau mỗi N batch, để so sánh. Ranh giới batch phải rõ nếu input đến muộn hoặc bản sửa của ngày cũ; “chỉ xử lý dữ liệu có ngày hôm nay” có thể bỏ lỡ correction của lịch sử.

Một full rebuild lớn có thể dùng partition/chunk và external aggregation. Không bắt buộc đọc mọi raw vào RAM; có thể đọc theo dòng, dùng `groupingBy` ở phạm vi bounded, spill ra disk hoặc hệ phân tán. Khi hai nhánh cùng công bố đầu ra, cần phân biệt **snapshot kết quả** với **delta cập nhật** để không nhân đôi.

### 9.2. Streaming: checkpoint, watermark và kết quả cập nhật muộn

Trong stream liên tục, đối soát thường theo **checkpoint/offset vector** hoặc theo **cửa sổ event-time** có trạng thái công bố:

```text
windowKey = (tenant, segment, [10:00,10:05))
status = PRELIMINARY | FINAL | CORRECTED
sourceOffsets = {p0:..., p1:...}
stateCheckpoint = checkpoint-108
outputVersion = 4
```

Sự kiện `eventTime=10:03` đến lúc `processingTime=10:12` vẫn thuộc cửa sổ `[10:00,10:05)` nếu chỉ số dựa trên event time. Nếu cửa sổ đã có kết quả tạm, event đến muộn có thể tạo **upsert**/retraction thay vì một nhóm doanh thu mới. Watermark cho biết tiến độ event time theo giả định của engine, **không chứng minh tuyệt đối rằng không còn sự kiện cũ**; chính sách allowed lateness và backfill sau khi dọn state phải rõ.

Đối soát “window FINAL” với “window PRELIMINARY” sẽ tạo chênh lệch kỳ vọng; cần chốt cùng trạng thái và cùng phạm vi cập nhật. Khi có revision hồi tố làm đổi khóa ngày, phải rút đóng góp khỏi cửa sổ cũ ngay cả khi cửa sổ đó đã công bố, bằng cơ chế bù đã thiết kế.

### 9.3. Checkpoint và exactly-once effect

Một worker có thể **ghi kết quả** rồi crash **trước khi commit offset**. Sau restart, cùng change được phát lại. Nếu state không nhận ra revision đã áp, hoặc sink thêm hàng thay vì upsert theo khóa, kết quả có thể bị tính hai lần.

Kiểm chứng cần đi cùng cơ chế:

- **State bền vững:** latest revision theo order, group aggregates, dedup metadata và checkpoint.
- **Source progress:** offset/LSN đi cùng state đã chốt, không commit sớm hơn hiệu ứng bền vững.
- **Sink semantics:** idempotent upsert hoặc transaction được hỗ trợ, tránh cộng bản sao output sau retry.
- **Replay policy:** TTL chống trùng phải đáp ứng khoảng replay; không dùng `HashSet` trong RAM làm bằng chứng exactly-once qua restart.

Đối soát định kỳ có thể **phát hiện** double count nhưng không tự **ngăn** nó. Phải thiết kế ghi/checkpoint phù hợp ngay từ đầu.

### 9.4. Xử lý phân tán: chọn phạm vi và tránh false mismatch

Trong hệ nhiều worker, một khóa `(tenant, orderId)` có thể được phân phối theo partition. Để sửa revision đúng, các bản cập nhật của cùng khóa phải gặp **cùng state logic**, hoặc có cơ chế nhất quán khi chuyển partition. Nếu thay đổi partitioning/rescale, migration state phải được kiểm chứng để tránh hai worker cùng ghi đóng góp cho một order.

Chiến lược đối soát thực tế:

1. So **count/sum/checksum** theo partition hoặc hash bucket ở cùng cutoff.
2. Khoanh vùng các bucket lệch, rồi đối soát **theo business key và group key** chi tiết.
3. Nếu hot key hoặc số nhóm lớn, dùng partial aggregation và external merge; không gom mọi dữ liệu về một Map trên một worker.
4. Chỉ coi các **task attempt đã commit** là nguồn của kết quả chính thức; bỏ output tạm hoặc thất bại theo giao thức.
5. Ghi rõ tham chiếu snapshot/offset từng partition; một partition chậm không thể bị coi là mất sự kiện khi đầu vào đang còn backlog.

Backpressure, queue giới hạn và slow sink có thể khiến hai nhánh ở **các mốc xử lý khác nhau** dù cùng thời gian đồng hồ. Điều này cần phân biệt với drift thật. Nếu tốc độ nguồn lớn hơn tốc độ xử lý kéo dài, cần mở rộng tài nguyên hoặc tối ưu pipeline; chỉ tăng ngưỡng tolerance đối soát không giải quyết backlog.

## 10. Các kiểm thử giúp tin được kết quả đối soát

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Nạp một sự kiện PAID mới | Count và sum đúng một đơn mới ở đúng nhóm |
| Gửi lại cùng revision và payload khác biểu diễn offset | Bị nhận là DUPLICATE sau chuẩn hóa, không nhân đôi |
| Revision cũ đến sau revision cao hơn | Đánh dấu STALE, không ghi đè trạng thái cuối |
| Cùng revision nhưng khác tiền | CONFLICT và không công bố ngẫu nhiên kết quả |
| Sửa tiền cùng nhóm | Rút tiền cũ và cộng tiền mới; count giữ nguyên |
| Sửa timestamp làm đổi businessDay | Xóa/giảm nhóm cũ và thêm nhóm mới |
| Đổi PAID thành CANCELLED | Rút cả count và sum, có thể xóa nhóm rỗng |
| Đổi CANCELLED thành PAID | Thêm một đóng góp, có thể tạo nhóm mới |
| Xóa/cập nhật bản ghi có amount=0 | Không được chỉ so sum; count vẫn phải chính xác |
| Một nhóm thừa, một nhóm thiếu nhưng tổng chung bằng | Diff theo hợp khóa phát hiện cả hai |
| Source snapshot/ruleVersion khác | Kết quả NOT_COMPARABLE, không kết luận MISMATCH |
| Join reference thay đổi | Dùng đúng phiên bản/as-of hoặc xử lý reclassification có bù |
| Stream nhận late event sau cửa sổ đã phát | Upsert/retraction hoặc quarantine đúng lateness policy |
| Crash sau sink write trước offset commit | Sau replay không cộng thêm hiệu ứng hoặc ghi snapshot trùng |
| Một task phân tán được chạy hai lần | Chỉ output của attempt chính thức được tính |
| Trạng thái có hàng triệu order/group | Có spill/partition/state backend, không dùng Map RAM vô hạn |

### 10.1. Các metric cần giám sát

| Metric | Ý nghĩa |
| --- | --- |
| `last_reconciled_offset/lsn` | Đối soát đã phủ tới đâu trong nguồn |
| `reconciliation_lag_seconds` | Độ trễ giữa live state và lần đối soát gần nhất |
| `mismatch_group_count` | Có bao nhiêu khóa nhóm lệch |
| `mismatch_count_total` / `mismatch_amount_total` | Tổng chênh lệch số lượng/tiền theo đơn vị và chiều quy định |
| `missing_group_count` / `extra_group_count` | Thiếu hoặc thừa nhóm giữa hai phía |
| `duplicate_delivery_count` / `stale_revision_count` | Hoạt động replay và thứ tự phiên bản |
| `rejected_change_count{reason}` | Bản sửa lỗi có đang làm thiếu tính đầy đủ không |
| `correction_retraction_count` | Số lần nhóm bị rút/điều chỉnh |
| `pending_reference_count` / `late_event_count` | Phạm vi chưa thể so sánh dứt điểm |
| `state_bytes` / `checkpoint_duration` / `backpressure_lag` | Nguy cơ state hoặc tiến độ khiến phép đối soát stale |

Cần phân biệt **mismatch count** (bao nhiêu nhóm lệch) và **sum of signed deltas** (tổng delta có thể tự triệt tiêu). Ví dụ hai nhóm lệch `+500` và `-500` có signed total delta bằng 0 nhưng vẫn là hai lỗi đáng điều tra. Vì vậy, thường theo dõi thêm **tổng trị tuyệt đối chênh lệch** và phân bố theo source/tenant/ngày.

## 11. Bài tập vận dụng

**Bài 1 — Revision và delta.** Một đơn `A` có rev 1: `PAID 100` ở ngày 28; rev 2: `PAID 130` ở ngày 29; rev 2 được gửi lại và rev 1 đến muộn. Hãy liệt kê các thao tác rút/cộng, count và sum cuối của hai nhóm.

**Bài 2 — Chênh lệch toàn cục bằng 0.** Nhóm VIP ngày 28 tăng thừa 200, nhóm NEW ngày 29 thiếu 200. Nếu chỉ so tổng doanh thu toàn cục, kết quả thế nào? Hãy viết phép so theo hợp khóa để phát hiện vấn đề.

**Bài 3 — Cutoff.** Một nguồn có hai Kafka partition. Incremental đã xử lý tới `p0=120, p1=90`; full rebuild dùng `p0=120, p1=95`. Có thể kết luận hai tổng khác nhau là bug không? Phải làm gì trước khi so?

**Bài 4 — Full rebuild.** Từ các lượt 1–13 trong ví dụ, hãy xác định revision cuối của O1–O6, những đơn PAID, những đơn CANCELLED, bảng doanh thu theo ngày/segment, và giải thích vì sao O7 không được tính theo hợp đồng mẫu.

**Bài 5 — Streaming correction.** Cửa sổ event time `[10:00,10:05)` đã phát 1.000 VND. Một sửa đổi làm đơn 300 VND của cửa sổ đó chuyển sang cửa sổ `[10:05,10:10)`. Hãy mô tả cách cập nhật hai nhóm, version output và trạng thái watermark/lateness.

**Bài 6 — Đối soát độc lập.** Nếu cả đường incremental và full recompute cùng dùng sai timezone UTC thay vì `Asia/Ho_Chi_Minh`, chúng có thể khớp nhau không? Hãy đề xuất một cách kiểm thử độc lập để phát hiện.

**Bài 7 — Sửa sai sau sự cố.** Khi chạy lại một partition, hệ thống ghi partial aggregation hai lần. Hãy mô tả làm sao phát hiện và sửa bằng checkpoint/source offset/partial ID/commit status mà không cộng tiền trùng lần thứ ba.

**Gợi ý đối chiếu:** Bài 1 rút `100` ở nhóm ngày 28, cộng `130` vào ngày 29; trùng và stale không làm thay đổi. Bài 2 tổng delta toàn cục bằng 0 nhưng **hai nhóm lệch**. Bài 3 phải đưa hai nhánh về cùng vector cutoff. Bài 4 PAID cuối: O1=1200, O2=2000, O4=400, O6=1000, tổng 4.600 VND; O3/O5 CANCELLED, O7 bị loại do tiền âm. Bài 5 phải rút 300 khỏi cửa sổ cũ và thêm 300 vào cửa sổ mới, không chỉ cập nhật một bên. Bài 6 cần golden data có thời điểm sát nửa đêm ở Việt Nam hoặc oracle tính ngày độc lập. Bài 7 chỉ áp những partial/attempt đã commit một lần, rồi đối chiếu lại từ nguồn.

### Ghi nhớ

- **Incremental processing** tiết kiệm công xử lý bằng state và delta; **full recompute** dựng lại kết quả từ nguồn đã chốt. So sánh hai đường giúp phát hiện sai lệch tích lũy nhưng không thay thế oracle nghiệp vụ độc lập.
- Chỉ đối soát khi có **cùng tập dữ liệu/cutoff, cùng snapshot tham chiếu, cùng ruleVersion, cách hiểu revision, timezone và rounding**. Chênh lệch do hai phía chưa đồng bộ không mặc nhiên là lỗi logic.
- Khi sửa hoặc hủy, phải **rút đóng góp cũ theo khóa nhóm cũ** rồi **thêm đóng góp mới theo khóa nhóm mới**; chỉ cộng thêm số tiền mới là không đủ.
- So sánh cả **latest state, hợp khóa nhóm, count, sum và trạng thái công bố**. Tổng toàn cục bằng nhau không bảo đảm các nhóm đúng.
- Trong batch, streaming và phân tán, cần thiết kế **checkpoint, watermark, allowed lateness, state backend, idempotency, backpressure, retry và repair có version** để kết quả tăng dần vẫn đúng sau correction, replay và sự cố.
