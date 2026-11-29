# Diễn giải sự kiện thêm, sửa và xóa

## 1. Vì sao xử lý tăng dần phải hiểu đúng ý nghĩa của sự kiện?

Trong module **DATA_PROCESSING**, pipeline đọc dữ liệu từ collection, tệp, truy vấn hoặc nguồn sự kiện; sau đó chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc hệ thống batch/streaming phân tán. Với dữ liệu liên tục thay đổi, việc chạy lại toàn bộ lịch sử sau mỗi lần thêm, sửa hay xóa thường tốn thời gian và tài nguyên. **Xử lý tăng dần** (*incremental processing*) thay đổi kết quả dựa trên **phần dữ liệu thay đổi** thay vì tính lại toàn bộ từ đầu.

Tuy nhiên, các sự kiện thay đổi không có cùng ngữ nghĩa:

- **Thêm — INSERT/CREATE:** một thực thể hoặc bản ghi mới xuất hiện.
- **Sửa — UPDATE:** trạng thái hiện tại của một thực thể chuyển từ giá trị trước sang giá trị sau.
- **Xóa — DELETE:** thực thể không còn thuộc tập dữ liệu đang hoạt động hoặc có một dấu xóa cần duy trì theo hợp đồng.

Nếu tổng doanh thu đang có 10.00 USD cho đơn hàng A, rồi nguồn gửi `UPDATE amount = 15.00`, kết quả mới là **15.00 USD**, không phải `10.00 + 15.00 = 25.00`. Nếu sau đó có `DELETE`, phần đóng góp của đơn hàng A phải được **rút khỏi** tổng hiện hành. Nếu sự kiện xóa bị phát lại, không được trừ thêm lần nữa.

Bài học tập trung vào cách **diễn giải chính xác các sự kiện thêm, sửa, xóa**, phân biệt sự kiện nghiệp vụ với CDC (*Change Data Capture*), duy trì trạng thái, cập nhật aggregate tăng dần và kiểm chứng tính đúng đắn khi xử lý lại dữ liệu.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **snapshot hiện hành**, **event log**, **CDC changelog**, **upsert stream** và **append-only stream**.
2. Mô tả hợp đồng sự kiện gồm khóa thực thể, thao tác, phiên bản, `before`, `after`, vị trí nguồn và thời điểm.
3. Tính kết quả tăng dần cho INSERT, UPDATE, DELETE bằng quy tắc **retract giá trị cũ rồi apply giá trị mới**.
4. Dùng Java 17 `record`, `Map`, `BigDecimal`, Collections và Stream API để dựng một materialized view có kiểm tra phiên bản.
5. Xử lý duplicate, sự kiện đến muộn, mất thứ tự, tombstone, conflict và khoảng trống lịch sử.
6. Thiết kế chuyển tiếp nhất quán từ snapshot ban đầu sang log thay đổi, checkpoint, retry và sink idempotent.
7. Đối soát kết quả incremental với phép tính lại toàn phần (*full recomputation*) trong batch và streaming phân tán.

## 2. Phân biệt event log, CDC và trạng thái hiện hành

Các từ “sự kiện” và “thay đổi” thường được sử dụng gần nhau, nhưng có thể mô tả những dữ liệu rất khác nhau.

| Nguồn/mô hình | Ý nghĩa bản ghi | Ví dụ | Cách dùng |
| --- | --- | --- | --- |
| **Append-only event log** | Một sự kiện nghiệp vụ đã xảy ra; không nhất thiết thay thế sự kiện trước | `PaymentCaptured`, `PaymentRefunded` | Tái dựng trạng thái theo luật nghiệp vụ, phục vụ audit |
| **CDC changelog** | Một thay đổi trên hàng dữ liệu của nguồn | `INSERT`, `UPDATE`, `DELETE` trên bảng `orders` | Đồng bộ projection, index, cache, materialized view |
| **Snapshot** | Tập trạng thái tại một thời điểm/phiên bản xác định | Tất cả đơn hàng đang hoạt động lúc mốc LSN | Khởi tạo state và đối soát |
| **Upsert stream** | Giá trị mới thay thế giá trị cũ của cùng khóa | `orderId=o-1, amount=15` | Dựng bảng hiện hành; có thể cần giữ old value |
| **Changelog có retraction** | Cặp thao tác rút đóng góp cũ và thêm đóng góp mới | `UPDATE_BEFORE(10)` + `UPDATE_AFTER(15)` | Cập nhật aggregate chính xác |
| **Tombstone stream** | Thông điệp báo khóa không còn giá trị hoặc cần compact | `key=o-1, value=null` trong một loại topic | Xóa materialized state nếu hợp đồng nguồn quy định |

**Không biến mọi sự kiện nghiệp vụ thành UPDATE/DELETE một cách máy móc.** Ví dụ `PaymentCaptured(100)` và `PaymentRefunded(20)` là hai sự kiện nghiệp vụ; projection số dư có thể cộng 100 và trừ 20 theo hợp đồng. Nhưng `OrderUpdated(amount=120)` thường là trạng thái mới thay thế giá trị cũ, không phải cộng thêm 120.

### 2.1. Trạng thái hiện hành là kết quả của diễn giải sự kiện

Gọi `S_t` là trạng thái sau khi áp dụng các thay đổi được chấp nhận đến thời điểm logic `t`:

\[
S_{t+1}=\operatorname{apply}(S_t,e_{t+1},policyVersion).
\]

Trong đó `e` có thể là INSERT, UPDATE hoặc DELETE; `policyVersion` xác định hợp đồng diễn giải. Công thức chỉ đơn giản về mặt hình thức: tính đúng đắn đòi hỏi có **định danh khóa**, **thứ tự/phiên bản**, **luật trùng lặp** và **ranh giới commit**.

Nếu `S_t` đang được lưu trong một `HashMap` Java, nó là state trong bộ nhớ. Nếu được ghi vào database hoặc state store qua checkpoint có thể phục hồi, nó là **materialized state** ở phạm vi bền vững tương ứng. Cần phân biệt điều này với snapshot nguồn và với trạng thái thực thi của job.

## 3. Hợp đồng cho một sự kiện thay đổi

Một envelope có cấu trúc rõ ràng giúp consumer diễn giải cùng một thay đổi nhất quán giữa batch và streaming.

~~~json
{
  "changeId": "chg-o-17-v3",
  "entityType": "ORDER",
  "entityId": "o-17",
  "operation": "UPDATE",
  "revision": 3,
  "before": {
    "customerId": "c-A",
    "currency": "USD",
    "amount": "10.00"
  },
  "after": {
    "customerId": "c-A",
    "currency": "USD",
    "amount": "15.00"
  },
  "source": {
    "system": "order-db",
    "partition": "orders-2",
    "position": "LSN-1042",
    "transactionId": "tx-81"
  },
  "eventTime": "2026-11-29T09:05:00Z",
  "schemaVersion": "order-change-v2",
  "policyVersion": "incremental-v1"
}
~~~

Đây là **hợp đồng minh họa**. Các hệ CDC cụ thể có thể dùng tên thao tác hoặc cấu trúc khác. Việc có `before` đầy đủ, `after` đầy đủ, thứ tự log, metadata transaction hay schema version tùy cấu hình nguồn.

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| `changeId` | Định danh một thay đổi logic để nhận diện retry | Không dùng lại cho hai thay đổi khác nội dung |
| `entityId` | Khóa hàng/thực thể có state hiện hành | Có thể cần namespace `(tenant,table,primaryKey)` |
| `operation` | INSERT, UPDATE, DELETE | Phải thống nhất ý nghĩa với nguồn |
| `revision` | Phiên bản trạng thái của thực thể | Chỉ được so nếu nguồn bảo đảm tính đơn điệu |
| `before` | Nội dung trước khi sửa/xóa | Có thể thiếu ở một số CDC/upsert stream |
| `after` | Nội dung sau khi thêm/sửa | Thường không còn ở DELETE |
| `sourcePosition` | Vị trí trong log/cursor, phục vụ resume/audit | Chỉ so giữa các vị trí có cùng miền thứ tự |
| `transactionId` | Liên kết thay đổi cùng giao dịch nguồn | Có ích khi cần tính nhất quán đa bảng |
| `eventTime` | Thời gian nghiệp vụ hoặc thời gian ghi nhận sự kiện | Không mặc nhiên phản ánh thứ tự commit |
| `schemaVersion` | Cách giải mã và diễn giải payload | Có thể đổi qua thời gian |
| `policyVersion` | Quy tắc cập nhật state và aggregate | Cần khi replay/backfill |

### 3.1. Không nhầm ba loại định danh

- **`entityId`** xác định thực thể được sửa; nhiều UPDATE hợp lệ có cùng entity ID.
- **`changeId`** xác định một lần thay đổi logic; bản tin được phát lại cần giữ cùng change ID khi hợp đồng cho phép.
- **`sourcePosition`** xác định nơi phát hiện thay đổi trong log; cùng thay đổi có thể được xuất sang một topic mới ở offset khác.

Ví dụ `orderId=o-1` có ba revision 1, 2, 3. Nếu khử trùng theo `orderId` đơn thuần, hệ thống sẽ **loại nhầm hai cập nhật hợp lệ**. Nếu khử trùng theo `changeId` nhưng không kiểm tra revision, sự kiện cũ đến muộn vẫn có thể ghi đè trạng thái mới.

### 3.2. Phải xác định ý nghĩa của null

Giá trị `null` có thể mang nhiều ý nghĩa:

- Một trường trong `after` thực sự đổi thành SQL NULL.
- Trường không được bao gồm vì payload chỉ là **partial update/patch**.
- Toàn `after=null` báo DELETE trong một loại changelog.
- Một thông điệp tombstone của broker có `value=null` để xóa key trên log compacted.

Các ý nghĩa này **không thể gộp chung**. Nếu một bản cập nhật chỉ gửi trường `status`, không được tự xem những trường không xuất hiện là null hoặc xóa chúng. Cần hợp đồng về **full-row image**, **partial patch** và cơ chế phân biệt *missing* với *explicit null*.

## 4. Diễn giải INSERT, UPDATE và DELETE

### 4.1. INSERT: thêm một thực thể vào state

Với mô hình snapshot hiện hành, INSERT hợp lệ khi khóa chưa tồn tại hoặc thỏa quy tắc tái tạo sau xóa (*recreate*) được công bố.

~~~text
Trước: state["o-1"] = absent
Sự kiện: INSERT o-1, revision=1, amount=10.00
Sau:   state["o-1"] = {revision=1, amount=10.00}
~~~

Ảnh hưởng lên aggregate doanh thu hiện hành:

\[
Total' = Total + 10.00.
\]

Nếu cùng INSERT được phát lại, consumer phải nhận diện trùng và **không cộng thêm lần nữa**.

Khi INSERT đến nhưng cùng khóa đã có state đang hoạt động, đó có thể là duplicate, xung đột khóa hoặc quy tắc upsert của nguồn. **Không tự chọn hành vi** chỉ theo tên thao tác; cần dựa vào phiên bản, payload và hợp đồng.

### 4.2. UPDATE: thay thế trạng thái, không cộng chồng

~~~text
Trước: state["o-1"] = {revision=1, amount=10.00}
Sự kiện: UPDATE o-1, revision=2, before=10.00, after=15.00
Sau:   state["o-1"] = {revision=2, amount=15.00}
~~~

Ảnh hưởng lên tổng:

\[
Total' = Total - 10.00 + 15.00 = Total + 5.00.
\]

**`before`** có thể lấy từ payload CDC đầy đủ hoặc từ bản trạng thái đã được lưu. Với partial update, cần ghép thay đổi vào bản ghi hiện hành đã xác nhận để tạo một `after` đầy đủ trước khi tính các nhóm/aggregate liên quan.

Nếu UPDATE đổi `customerId` từ A sang B, hệ thống không chỉ sửa amount: nó còn phải **rút đóng góp khỏi nhóm A và thêm đóng góp vào nhóm B**. Nếu UPDATE đổi currency hoặc ngày kinh doanh, cũng cần chuyển nhóm tương ứng.

### 4.3. DELETE: rút đóng góp, giữ chứng cứ xóa

~~~text
Trước: state["o-1"] = {revision=2, amount=15.00}
Sự kiện: DELETE o-1, revision=3, before=15.00
Sau:   state["o-1"] = tombstone(revision=3)
~~~

Ảnh hưởng lên tổng hiện hành:

\[
Total' = Total - 15.00.
\]

Việc DELETE xóa giá trị **đang hoạt động** khỏi projection không đồng nghĩa cần xóa mọi dấu vết. Nếu xóa luôn cả revision/tombstone, một UPDATE revision 2 đến muộn có thể được hiểu nhầm là bản ghi mới và làm dữ liệu “hồi sinh”.

Tombstone giữ phiên bản hoặc vị trí nguồn giúp từ chối stale event. Tuy nhiên, giữ mãi tombstone cũng tốn state; cần retention và quy tắc chống replay quá thời hạn, có thể kết hợp unique/version state bền vững.

### 4.4. Soft delete và hard delete

- **Hard delete:** bản ghi không còn hiện diện trong bảng nguồn; CDC thường phát sự kiện xóa.
- **Soft delete:** bảng vẫn giữ hàng nhưng đổi `deleted=true`, `isActive=false` hoặc `deletedAt`; về mặt CDC có thể là **UPDATE**, không phải DELETE.

Nếu báo cáo chỉ tính đơn hàng đang hoạt động, một UPDATE chuyển `deleted=false` thành `deleted=true` có thể phải **rút đóng góp** tương tự DELETE. Bộ diễn giải phải dựa trên **trạng thái nghiệp vụ sau cập nhật**, không chỉ nhãn thao tác của database.

## 5. Công thức cập nhật aggregate tăng dần

Với một bản ghi `r`, gọi `g(r)` là khóa nhóm, `v(r)` là đóng góp của bản ghi vào tổng. Một sự kiện được chấp nhận chuyển trạng thái từ `before` sang `after`.

Quy tắc tổng quát:

\[
Aggregate' =
Aggregate
- Contribution(before)
+ Contribution(after).
\]

Trong đó:

- INSERT: `before = absent`, chỉ thêm đóng góp `after`.
- UPDATE: rút `before` rồi thêm `after`, kể cả khi hai bên thuộc hai nhóm khác nhau.
- DELETE: chỉ rút đóng góp `before`.

Với phép `COUNT` của tập bản ghi đang hoạt động:

\[
count'_g = count_g
- \mathbf{1}[g(before)=g]
+ \mathbf{1}[g(after)=g].
\]

Với `SUM(amount)`:

\[
sum'_g = sum_g
- \mathbf{1}[g(before)=g]\cdot amount(before)
+ \mathbf{1}[g(after)=g]\cdot amount(after).
\]

Các công thức trên đúng khi **mỗi entity hiện hành đóng góp đúng một lần**, các thay đổi được áp dụng theo hợp đồng, và dữ liệu phản ánh snapshot/changelog phù hợp. Chúng không tự giải quyết trùng lặp, late event, xung đột thứ tự hay transaction.

### 5.1. Ví dụ chuyển nhóm

Ban đầu:

| Entity | Customer | Amount (USD) |
| --- | --- | ---: |
| `o-1` | A | 10.00 |
| `o-2` | A | 5.00 |

Aggregate: nhóm A có `count=2`, `sum=15.00`.

Nếu `o-1` UPDATE thành 12.00, A thành 17.00. Sau đó `o-2` UPDATE chuyển `customerId` từ A sang B, amount vẫn 5.00:

| Bước | A count/sum | B count/sum |
| --- | --- | --- |
| Hai INSERT | 2 / 15.00 | Không có |
| UPDATE `o-1` 10 → 12 | 2 / 17.00 | Không có |
| UPDATE `o-2` A → B | 1 / 12.00 | 1 / 5.00 |
| DELETE `o-1` | Không còn nhóm A | 1 / 5.00 |

Nếu consumer chỉ cập nhật nhóm B mà quên rút khỏi A, tổng doanh thu cuối cùng sẽ sai.

### 5.2. Không phải phép aggregate nào cũng có phép nghịch đảo đơn giản

| Aggregate | Khi thêm bản ghi | Khi sửa/xóa bản ghi |
| --- | --- | --- |
| `COUNT` | +1 | −1 nếu bản ghi cũ từng được tính |
| `SUM` | +amount | −oldAmount, +newAmount |
| `AVG` | Cập nhật `sum` và `count` | Rút old sum/count rồi thêm new; chia ở cuối |
| `MIN/MAX` | So với ứng viên hiện hành | Nếu bản ghi bị xóa là min/max, có thể cần tìm ứng viên thay thế |
| `DISTINCT COUNT` | Thêm giá trị mới nếu chưa có | Cần theo dõi multiplicity/reference count hoặc cấu trúc phù hợp |
| `MEDIAN` / percentile chính xác | Cần cấu trúc thứ tự thống kê | Xóa/sửa có thể cần cấu trúc hỗ trợ delete hoặc tính lại |
| `TOP-K` | Có thể cập nhật thứ hạng | Khi ứng viên trong top bị xóa, phải tìm ứng viên dự phòng |

`SUM` và `COUNT` dễ hỗ trợ retraction vì có thể trừ đóng góp cũ. `MIN/MAX` không thể chỉ giữ **một giá trị min** rồi suy ra min mới khi chính giá trị đó bị xóa. Với phép không có inverse thuận tiện, cần state bổ sung, index có thứ tự, multiset hoặc recompute phạm vi ảnh hưởng.

## 6. Phiên bản, thứ tự và dữ liệu đến muộn

Một nguồn có thể phát các thay đổi của cùng entity theo thứ tự 1, 2, 3, nhưng consumer quan sát chúng theo thứ tự 1, 3, 2 do transport, retry hoặc phân tán. Nếu áp dụng UPDATE revision 2 sau DELETE revision 3, dữ liệu đã xóa có thể sống lại.

### 6.1. Revision và source position

**Revision** đáng tin khi nguồn bảo đảm:

- Tăng đơn điệu theo **đúng entity key**.
- Không có hai nội dung khác nhau cùng revision mà không bị coi là conflict.
- Có quy tắc khi reset/recreate entity.
- Có cách xử lý các revision thiếu hoặc đến không theo thứ tự.

**Source position** như LSN, binlog offset hay Kafka offset có thể xác định thứ tự log trong **phạm vi của nguồn/partition**. Không được so hai offset thuộc hai partition rồi suy ra thứ tự tuyệt đối của sự kiện nghiệp vụ.

`eventTime` mô tả thời điểm nghiệp vụ; không phải lúc nào cũng là thứ tự commit của thay đổi trạng thái. Một bản ghi có event time cũ vẫn có thể được nguồn commit sau để hiệu chỉnh dữ liệu. Vì vậy, việc chọn “state hiện hành” nên ưu tiên **quy tắc version/commit order có thẩm quyền**, không mặc định `max(eventTime)`.

### 6.2. Chính sách khi nhận sự kiện trùng, cũ, mới hoặc thiếu lịch sử

| Tình huống | Hành động tham khảo |
| --- | --- |
| Cùng revision, cùng changeId và nội dung | **DUPLICATE**, không apply lại |
| Cùng revision nhưng payload mâu thuẫn | **CONFLICT**, cách ly/cảnh báo |
| Revision thấp hơn state hiện hành | **STALE**, không ghi đè; lưu audit nếu cần |
| Revision cao hơn đúng một đơn vị | Apply sau khi kiểm tra before/after |
| Revision nhảy cóc, thiếu sự kiện giữa | Buffer có hạn, truy hồi/snapshot lại hoặc quarantine tùy hợp đồng |
| State đã tombstone, nhận UPDATE cũ | Không hồi sinh |
| State đã tombstone, nhận INSERT mới có revision hợp lệ | Chỉ cho phép khi quy tắc recreate công bố |
| Không có revision đáng tin | Dùng thứ tự log, transaction sequence hoặc chiến lược reconcile phù hợp |

**Không có một chính sách “bỏ qua revision thiếu” đúng cho mọi hệ CDC.** Một số nguồn có revision không liên tiếp hoặc không có revision. Trong trường hợp đó, cần diễn giải theo thứ tự nguồn và khả năng tái dựng state, không ép giả định `revision+1`.

### 6.3. Có nên dùng last-write-wins theo timestamp?

Chỉ dùng nếu nguồn xác nhận timestamp là tiêu chí quyết định và đã có tie-breaker. Đồng hồ hệ thống có thể lệch; hai update có thể cùng timestamp; một sửa lỗi được commit muộn nhưng mang event time cũ. “Nhận sau cùng” trong worker không phải bằng chứng “mới nhất” về nghiệp vụ.

## 7. Java 17: mô hình trạng thái và phép cập nhật tăng dần

Ví dụ sau **độc lập, có thể chạy bằng Java 17+** và mô phỏng materialized state trong RAM. Nó cố tình chọn hợp đồng đơn giản để người học kiểm tra kết quả:

- Mỗi entity `orderId` có revision bắt đầu từ 1 và **tăng liên tiếp từng đơn vị**.
- INSERT chỉ được dùng khi chưa có entity hoặc khi tái tạo sau tombstone theo phiên bản mới.
- UPDATE/DELETE bắt buộc có `before` đầy đủ khớp với state hiện hành.
- INSERT/UPDATE có `after` đầy đủ; DELETE có `after=null`.
- `amount` là USD, không âm và có scale 2.
- Một entity đang hoạt động đóng góp một lần vào nhóm `(customerId,currency)`.
- Cùng revision và cùng toàn bộ nội dung sự kiện là replay trùng; cùng revision khác payload là conflict.
- `revision` thấp hơn state hiện hành bị bỏ qua như stale, không sửa state.

Hệ thống thực cần điều chỉnh các quy tắc này nếu CDC không có `before`, revision có khoảng trống hoặc đơn hàng có nhiều dòng và nhiều loại tiền.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class IncrementalChangesExample {

    enum Operation { INSERT, UPDATE, DELETE }
    enum Outcome { APPLIED, DUPLICATE, STALE }

    record OrderData(
        String customerId, String currency, BigDecimal amount
    ) {}

    record Change(
        String changeId,
        String orderId,
        long revision,
        Operation operation,
        OrderData before,
        OrderData after
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal sum) {}

    // Giữ cả revision cuối và sự kiện cuối dù entity đã bị xóa.
    record Applied(long revision, Change lastChange, OrderData value) {}

    record State(
        Map<String, Applied> orders,
        Map<GroupKey, Summary> totals
    ) {
        static State empty() {
            return new State(Map.of(), Map.of());
        }
    }

    record Result(State state, Outcome outcome) {}

    static String required(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Blank " + field);
        }
        return value;
    }

    static void validateData(OrderData data) {
        Objects.requireNonNull(data, "order data");
        required(data.customerId(), "customerId");
        if (!"USD".equals(data.currency())) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        Objects.requireNonNull(data.amount(), "amount");
        if (data.amount().signum() < 0
                || data.amount().scale() != 2) {
            throw new IllegalArgumentException("Invalid amount");
        }
    }

    static void validateShape(Change c) {
        Objects.requireNonNull(c, "change");
        required(c.changeId(), "changeId");
        required(c.orderId(), "orderId");
        Objects.requireNonNull(c.operation(), "operation");
        if (c.revision() < 1) {
            throw new IllegalArgumentException("Invalid revision");
        }

        switch (c.operation()) {
            case INSERT -> {
                if (c.before() != null || c.after() == null) {
                    throw new IllegalArgumentException("Invalid INSERT");
                }
            }
            case UPDATE -> {
                if (c.before() == null || c.after() == null) {
                    throw new IllegalArgumentException("Invalid UPDATE");
                }
            }
            case DELETE -> {
                if (c.before() == null || c.after() != null) {
                    throw new IllegalArgumentException("Invalid DELETE");
                }
            }
        }
        if (c.before() != null) validateData(c.before());
        if (c.after() != null) validateData(c.after());
    }

    static void adjust(
            Map<GroupKey, Summary> totals,
            OrderData value, int direction) {
        GroupKey key = new GroupKey(
            value.customerId(), value.currency());
        Summary previous = totals.getOrDefault(
            key, new Summary(0L, new BigDecimal("0.00")));

        long nextCount = Math.addExact(
            previous.count(), direction);
        BigDecimal delta = value.amount()
            .multiply(BigDecimal.valueOf(direction));
        BigDecimal nextSum = previous.sum().add(delta);

        if (nextCount < 0) {
            throw new IllegalStateException("Negative group count");
        }
        if (nextCount == 0) {
            if (nextSum.signum() != 0) {
                throw new IllegalStateException(
                    "Non-zero sum for empty group");
            }
            totals.remove(key);
        } else {
            totals.put(key, new Summary(nextCount, nextSum));
        }
    }

    static Result apply(State original, Change change) {
        Objects.requireNonNull(original, "original state");
        validateShape(change);

        Applied previous = original.orders().get(change.orderId());
        if (previous != null) {
            if (change.revision() == previous.revision()) {
                if (change.equals(previous.lastChange())) {
                    return new Result(original, Outcome.DUPLICATE);
                }
                throw new IllegalStateException(
                    "Conflicting change at same revision");
            }
            if (change.revision() < previous.revision()) {
                return new Result(original, Outcome.STALE);
            }
            long expected = Math.addExact(previous.revision(), 1L);
            if (change.revision() != expected) {
                throw new IllegalStateException(
                    "Revision gap: need " + expected);
            }
        } else if (change.revision() != 1L) {
            throw new IllegalStateException(
                "Missing initial INSERT/revision");
        }

        if (previous == null || previous.value() == null) {
            if (change.operation() != Operation.INSERT) {
                throw new IllegalStateException(
                    "Expected INSERT for absent/deleted entity");
            }
        } else {
            if (change.operation() == Operation.INSERT) {
                throw new IllegalStateException(
                    "INSERT on active entity");
            }
            if (!previous.value().equals(change.before())) {
                throw new IllegalStateException(
                    "Before image does not match current state");
            }
        }

        // Tạo candidate state; chỉ trả về khi toàn bộ phép toán hợp lệ.
        Map<String, Applied> nextOrders =
            new HashMap<>(original.orders());
        Map<GroupKey, Summary> nextTotals =
            new HashMap<>(original.totals());

        if (previous != null && previous.value() != null) {
            adjust(nextTotals, previous.value(), -1);
        }
        if (change.after() != null) {
            adjust(nextTotals, change.after(), +1);
        }

        // DELETE giữ value=null nhưng vẫn có revision và lastChange.
        nextOrders.put(change.orderId(),
            new Applied(change.revision(), change, change.after()));

        State next = new State(
            Map.copyOf(nextOrders), Map.copyOf(nextTotals));
        return new Result(next, Outcome.APPLIED);
    }

    public static void main(String[] args) {
        OrderData a10 = new OrderData(
            "A", "USD", new BigDecimal("10.00"));
        OrderData a12 = new OrderData(
            "A", "USD", new BigDecimal("12.00"));
        OrderData a5 = new OrderData(
            "A", "USD", new BigDecimal("5.00"));
        OrderData b5 = new OrderData(
            "B", "USD", new BigDecimal("5.00"));

        Change insert1 = new Change(
            "chg-1", "o-1", 1, Operation.INSERT, null, a10);
        Change insert2 = new Change(
            "chg-2", "o-2", 1, Operation.INSERT, null, a5);
        Change update1 = new Change(
            "chg-3", "o-1", 2, Operation.UPDATE, a10, a12);
        Change move2 = new Change(
            "chg-4", "o-2", 2, Operation.UPDATE, a5, b5);
        Change delete1 = new Change(
            "chg-5", "o-1", 3, Operation.DELETE, a12, null);

        List<Change> changes = List.of(
            insert1, insert2, update1, move2, delete1,
            delete1, // Replay cùng revision và nội dung: DUPLICATE.
            update1  // Revision 2 đến sau DELETE revision 3: STALE.
        );

        State state = State.empty();
        EnumMap<Outcome, Integer> counts =
            new EnumMap<>(Outcome.class);

        for (Change change : changes) {
            Result result = apply(state, change);
            state = result.state();
            counts.merge(result.outcome(), 1, Integer::sum);
        }

        System.out.println(counts);
        // APPLIED=5, DUPLICATE=1, STALE=1

        System.out.println(state.totals().size()); // 1
        System.out.println(state.totals().get(
            new GroupKey("B", "USD")));
        // Summary[count=1, sum=5.00]

        System.out.println(
            state.orders().get("o-1").value() == null); // true
        System.out.println(
            state.orders().get("o-1").revision()); // 3

        BigDecimal total = state.totals().values().stream()
            .map(Summary::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println(total); // 5.00
    }
}
~~~

### 7.1. Tại sao ví dụ giữ tombstone thay vì xóa map entry?

Sau `DELETE o-1 rev3`, state có:

~~~text
orders["o-1"] = {revision=3, value=null, lastChange=DELETE rev3}
totals = { (B,USD) -> (count=1, sum=5.00) }
~~~

Khi `UPDATE o-1 rev2` đến muộn, bộ xử lý biết đó là revision cũ và bỏ qua. Nếu gọi `orders.remove("o-1")` mà không giữ version ở nơi khác, sự kiện cũ có thể bị hiểu nhầm là đầu vào của thực thể chưa tồn tại. Đối với ứng dụng phải xóa dấu vết sau retention, cần thiết kế **ranh giới replay, unique/version store và purge policy** riêng.

### 7.2. Vì sao cập nhật aggregate phải trừ trước, cộng sau?

Với `o-2` chuyển từ A sang B nhưng giữ amount 5.00:

1. Rút `(A,USD)` một bản ghi và 5.00 USD.
2. Thêm `(B,USD)` một bản ghi và 5.00 USD.
3. Cập nhật state hiện hành `orders["o-2"]` với `revision=2`.

Nếu chỉ cộng vào B, doanh thu A còn thừa 5.00. Nếu chỉ sửa order state mà không cập nhật aggregate, view theo khách hàng bị **stale**.

### 7.3. Giới hạn của mã mô phỏng

Đoạn mã dùng **copy-on-write trong bộ nhớ** để minh họa một lần apply không trả về state nửa chừng khi validation thất bại. Nó **không** tạo transaction bền vững, không đồng bộ nhiều JVM và không xử lý concurrency tự động. Sao chép toàn bộ map ở mỗi sự kiện có chi phí lớn, không phù hợp cho state hàng triệu khóa.

Trong production, có thể dùng state store/checkpoint, transaction, atomic compare-and-swap, log-backed materialized view hoặc database có unique constraint. Mục tiêu là giữ **cùng ngữ nghĩa chuyển state và chống trùng**, không sao chép nguyên mẫu hiệu năng của ví dụ.

Ví dụ cũng giả định revision **liên tiếp** theo từng đơn hàng và ảnh trước đầy đủ; nhiều CDC connector chỉ cung cấp source position không liên tiếp hoặc chỉ after image. Khi đó phải thay phần điều kiện revision và cách dựng `before` theo hợp đồng nguồn thực tế.

### 7.4. Vì sao không dùng `parallelStream().forEach` để apply state?

`apply(state,event)` phụ thuộc trạng thái trước của **cùng orderId**. Nếu nhiều thread cùng cập nhật map mà không có trật tự/đồng bộ, có thể xảy ra lost update, xung đột revision hoặc tổng bị sai.

Java Stream API rất hữu ích cho các phép biến đổi thuần:

~~~java
List<OrderData> activeOrders = state.orders().values().stream()
    .map(Applied::value)
    .filter(Objects::nonNull)
    .toList();
~~~

Đoạn này đặt trong phạm vi lớp `IncrementalChangesExample` với `State`, `Applied` đã được định nghĩa. Để cập nhật tăng dần, cần **xử lý có thứ tự theo key** hoặc một state store hỗ trợ tính nguyên tử và phiên bản. `parallelStream` không tự tạo checkpoint hoặc delivery guarantee.

## 8. Khi nguồn chỉ gửi after image hoặc partial update

Không phải mọi hệ CDC gửi đầy đủ `before` và `after`.

### 8.1. Full after image nhưng không có before

Nếu UPDATE chỉ có giá trị mới:

~~~json
{
  "entityId": "o-1",
  "operation": "UPDATE",
  "revision": 2,
  "after": {"customerId": "A", "currency": "USD", "amount": "15.00"}
}
~~~

Consumer phải tra **state hiện hành phiên bản 1** để tìm giá trị trước (10.00). Sau đó tính:

~~~text
retract old(A,USD,10.00)
apply new(A,USD,15.00)
~~~

Nếu state bị thiếu do checkpoint lỗi hoặc consumer bắt đầu giữa log, **không thể** tự biết giá trị cũ để retract chính xác. Cần khởi tạo snapshot, truy hồi lịch sử đủ hoặc tính lại nhóm bị ảnh hưởng từ nguồn đáng tin.

### 8.2. Partial patch không phải full after image

Payload:

~~~json
{
  "entityId": "o-1",
  "operation": "UPDATE",
  "patch": {"amount": "15.00"}
}
~~~

có nghĩa chỉ đổi amount **nếu hợp đồng patch nói vậy**. Những trường khác được kế thừa từ state hiện hành. Nếu patch ghi `"customerId": null`, cần phân biệt “đặt null” với “không truyền trường”. Có thể dùng cấu trúc có `presentFields`, JSON Patch, hoặc kiểu dữ liệu hỗ trợ `Missing`/ `Null` rõ ràng.

Trong pipeline chuẩn hóa, nên chuyển patch thành **full after image** hoặc thành danh sách thay đổi có ngữ nghĩa rõ trước khi tính những projection phụ thuộc.

### 8.3. Khi không thể dựng before an toàn

Một consumer vừa mất state cũ vừa nhận DELETE không có before thì không biết phải trừ amount bao nhiêu. Những lựa chọn có kiểm soát:

- Phục hồi state từ checkpoint/changelog.
- Đọc lại snapshot và CDC theo ranh giới nhất quán.
- Truy vấn dữ liệu nguồn có thẩm quyền nếu còn lịch sử, với chính sách về trạng thái/timestamp.
- Đánh dấu nhóm bị ảnh hưởng cần **recompute** thay vì ghi số tiền अनुमान.
- Chuyển bản ghi sang nhánh kiểm tra hoặc tạm dừng khi thiếu tiền điều kiện.

Không mặc định `beforeAmount=0` để “chạy cho xong”; điều đó làm aggregate sai mà khó điều tra.

## 9. Khởi tạo từ snapshot rồi chuyển sang CDC liên tục

Một bài toán phổ biến là đồng bộ dữ liệu của bảng lớn lần đầu và sau đó nhận thay đổi tăng dần. Nếu chỉ đọc snapshot rồi mới bắt đầu lắng nghe CDC, các giao dịch xảy ra giữa hai thời điểm có thể bị **bỏ sót**. Nếu lắng nghe trước rồi áp dụng không có ranh giới, một số thay đổi có thể được **tính hai lần**.

### 9.1. Ranh giới snapshot/log

~~~mermaid
flowchart TD
    A["Xác định snapshot + mốc log L"] --> B["Đọc snapshot nhất quán"]
    B --> C["Dựng materialized state"]
    C --> D["Đối soát snapshot"]
    D --> E["Phát lại CDC từ ranh giới hợp lệ"]
    E --> F["Kiểm soát duplicate / thứ tự / transaction"]
    F --> G["Apply INSERT / UPDATE / DELETE"]
    G --> H["Checkpoint tiến độ và sink"]
~~~

Một số hệ CDC cung cấp cơ chế snapshot đồng thời với log streaming và thuật toán high-watermark/low-watermark riêng. Không tự giả định chỉ cần gọi một truy vấn SELECT rồi ghi lại `now()` là sẽ có một ranh giới chính xác. Cần tuân theo khả năng snapshot isolation, log position và transaction ordering của nguồn.

### 9.2. Các lỗi chuyển tiếp thường gặp

| Lỗi | Hệ quả |
| --- | --- |
| Snapshot ở thời điểm A, CDC bắt đầu từ sau thời điểm B | Mất thay đổi xảy ra trong khoảng A–B |
| Snapshot đã chứa UPDATE nhưng CDC phát lại UPDATE đó | Dễ cộng/chuyển trạng thái lần thứ hai |
| Snapshot và CDC giải mã khác schema | Before/after không đối chiếu được |
| Snapshot đọc nhiều bảng không cùng transaction/snapshot | Join materialized view ban đầu không nhất quán |
| CDC bắt đầu giữa transaction nhiều hàng | Projection có thể nhìn thấy trạng thái trung gian sai |
| Thay normalization policy giữa snapshot và log | Cùng thực thể sinh hai khóa khác nhau |

Đối với snapshot gồm nhiều bảng có quan hệ, có thể cần checkpoint transaction/order hoặc xử lý event theo ranh giới commit, tùy yêu cầu tính nhất quán của projection.

### 9.3. Backfill khác với việc đưa một sự kiện mới

Khi backfill sửa lịch sử, input không nhất thiết là sự kiện mới để cộng trực tiếp. Có thể là một **replacement snapshot** hoặc một tập `UPSERT` kèm version. Cần xác định:

- Phạm vi dữ liệu lịch sử được thay.
- Cách vô hiệu hóa/retire aggregate cũ.
- Cách liên kết source snapshot/version với kết quả mới.
- Cách tránh publish hai bản báo cáo cùng lúc.
- Cách tiếp tục CDC sau backfill mà không bỏ sót hoặc tính trùng.

## 10. Batch incremental: chỉ đọc phần thay đổi

Không phải xử lý tăng dần nào cũng là streaming. Một batch chạy mỗi giờ có thể đọc các hàng thay đổi kể từ watermark/CDC position đã commit, áp dụng vào state, ghi kết quả rồi cập nhật progress.

### 10.1. Phân biệt watermark kỹ thuật và watermark event time

- **Source/change watermark:** mốc thay đổi trong nguồn, chẳng hạn transaction sequence, LSN hoặc snapshot version, giúp biết **đã đọc thay đổi nào**.
- **Event-time watermark:** khái niệm tiến độ thời gian sự kiện trong stream processing, giúp quyết định cửa sổ nào có thể đóng theo chính sách late data.

Chúng không thay thế nhau. `MAX(updated_at)` không phải lúc nào cũng là watermark nguồn an toàn: nhiều hàng có cùng timestamp, update đến trễ hoặc clock lệch; nếu truy vấn `WHERE updated_at > lastMax`, có thể bỏ sót hàng có đúng timestamp biên.

Một batch incremental cần ranh giới đúng, ví dụ khóa phân trang gồm `(updatedAt, primaryKey)` **khi nguồn bảo đảm thứ tự và có snapshot nhất quán**, hoặc ưu tiên CDC log position có thẩm quyền. Với bản ghi DELETE đã bị xóa khỏi bảng, chỉ quét `updated_at` trên các hàng đang tồn tại **không phát hiện được xóa vật lý** nếu nguồn không có log/tombstone.

### 10.2. Job run và commit

Một lần chạy batch có thể có trạng thái:

~~~text
runId: orders-incremental-2026-11-29-10
sourceStart: LSN-1000
sourceEnd: LSN-1099
inputChangeEvents: 25000
applied: 24800
duplicates: 150
conflicts: 50
outputVersion: v42
status: READY_TO_COMMIT
~~~

Chỉ chuyển `COMPLETED` khi đầu ra và nhánh kiểm tra cần thiết đã được ghi bền vững, đối soát và source progress được commit theo hợp đồng. Nếu ghi projection xong nhưng lỗi trước khi commit position, lần sau có thể đọc lại; sink/state phải idempotent.

### 10.3. Phân vùng lại có thể thay đổi thứ tự quan sát

Nếu batch chia thay đổi thành nhiều phần để xử lý song song, mọi thay đổi của cùng `entityId` cần được áp dụng theo version hợp lệ. Không dùng `parallelStream().forEach(change -> updateHashMap(change))` làm giải pháp thứ tự; có thể phân theo key và xử lý tuần tự trong partition, hoặc dùng thao tác compare-and-swap/transaction theo version.

## 11. Streaming: checkpoint, retry và exactly-once end-to-end

Trong streaming, consumer có thể đọc lại bản ghi sau restart/rebalance. Độ chính xác của phép toán số học không bảo vệ được aggregate khỏi **cùng thay đổi được apply hai lần**.

### 11.1. Quy trình xử lý tham khảo

1. Đọc thay đổi cùng `topic/partition/offset` hoặc source position.
2. Parse schema, validate operation, chuẩn hóa entity key.
3. Kiểm tra change ID/revision, phát hiện duplicate, stale, conflict.
4. Dựng before/after phù hợp và tính delta aggregate.
5. Apply entity state và aggregate state theo phạm vi atomicity đã chọn.
6. Ghi projection, audit/quarantine và side output cần thiết bền vững.
7. Commit checkpoint/offset sau khi bảo đảm đúng giao thức recovery.

Nếu broker cung cấp transaction, nó không mặc nhiên bao phủ **database bên ngoài hoặc HTTP side effect**. Cần nêu rõ phạm vi exactly-once, có thể dùng transaction cùng DB, outbox, idempotent upsert, optimistic locking hoặc checkpoint kết hợp sink hỗ trợ commit.

### 11.2. Retry cùng change ID

Giả sử:

~~~text
t0: Đọc UPDATE o-1 revision=2
t1: Apply delta -10.00 +15.00, ghi sink
t2: Worker crash trước commit offset
t3: Broker phát lại UPDATE o-1 revision=2
~~~

Nếu lưu **applied revision/last change** trong state bền vững được đồng bộ với sink, ở t3 consumer nhận diện `DUPLICATE` và không cộng delta lần nữa. Nếu chỉ giữ revision trong RAM chưa checkpoint nhưng sink đã cộng bằng phép `total=total+5`, trạng thái có thể bị cập nhật lặp.

Một sink upsert **giá trị projection hiện hành** với version, chẳng hạn `total=15.00`, thường dễ làm idempotent hơn sink chỉ nhận `INCREMENT total BY 5` không có khóa thao tác. Tuy nhiên, điều này còn tùy concurrency, transaction và cách cập nhật nhiều nhóm khi entity chuyển key.

### 11.3. Atomicity giữa entity state và aggregate state

Nếu chuyển khách hàng từ A sang B, một lần apply phải làm ba thay đổi logic:

1. Entity `o-2` nhận revision mới và customerId B.
2. Aggregate A rút một đơn và 5.00 USD.
3. Aggregate B cộng một đơn và 5.00 USD.

Nếu crash sau bước 2 nhưng trước bước 3, hệ thống tạm thời thiếu tiền, hoặc có thể mất tiền vĩnh viễn nếu checkpoint sai. Giải pháp phụ thuộc kiến trúc: transaction chung, changelog kết hợp phục hồi toàn operator, event-sourced projection có idempotent updates hoặc staged output được publish nguyên khối.

### 11.4. Backpressure và state lớn

Mỗi entity hiện hành cần state; mỗi key-group/window cũng có thể cần state. Với hàng triệu orderId, việc giữ toàn bộ order state trong `HashMap` không phù hợp. Cần cân nhắc:

- State store ngoài heap/disk-backed.
- Giới hạn kích thước schema/payload, độ dài khóa, số update inflight.
- TTL cho tombstone/dedup theo replay horizon và retention.
- Checkpoint interval, bytes checkpoint, restore duration.
- Phân vùng theo entity key và kiểm soát hot key/skew.
- Backpressure khi sink/transaction ghi chậm; không commit nguồn khi còn update chưa bền vững.

**TTL quá ngắn có thể làm dữ liệu đã xóa sống lại.** Điều này không phải lỗi làm tròn hay sai comparator mà là lỗi hợp đồng lưu state.

## 12. Thời gian sự kiện, cửa sổ và kết quả đã công bố

Khi tổng hợp theo ngày hoặc cửa sổ thời gian, UPDATE/DELETE có thể tác động tới **cửa sổ đã đóng**.

### 12.1. Ví dụ đổi ngày kinh doanh

Đơn hàng `o-1` ban đầu thuộc ngày 2026-11-29, số tiền 10.00 USD. Một bản cập nhật hợp lệ sửa `eventTime` khiến nó thuộc ngày 2026-11-30, số tiền vẫn 10.00 USD.

Nếu aggregate theo `(customerId,currency,businessDate)`, cần:

~~~text
retract (A, USD, 2026-11-29): count -1, sum -10.00
apply   (A, USD, 2026-11-30): count +1, sum +10.00
~~~

Không chỉ tăng ngày mới mà bỏ quên ngày cũ. Ngày kinh doanh phải được xác định bằng `Instant + ZoneId` đã công bố, không dùng timezone mặc định của từng worker.

### 12.2. Watermark và late correction

Watermark thường cho biết tiến độ của **event time** và điều kiện đóng cửa sổ theo framework. Nhưng bản cập nhật CDC có thể đến sau khi cửa sổ cũ được công bố:

- Nếu sink hỗ trợ `upsert/retraction`, có thể sửa kết quả đã công bố.
- Nếu báo cáo là bất biến, cần tạo **phiên bản báo cáo mới** và công bố sự điều chỉnh.
- Nếu chính sách giới hạn thời gian chỉnh sửa, đưa thay đổi ngoài ngưỡng vào side output/quarantine và nêu rõ báo cáo chưa bao gồm chúng.
- Với financial reporting, cần xác định kỳ kế toán, ngày ghi nhận điều chỉnh và quyền sửa dữ liệu đã khóa sổ.

**Allowed lateness** của một framework không tự quyết định được chính sách sửa số liệu nghiệp vụ. Đặc biệt, một DELETE đến muộn có thể mang timestamp cũ nhưng được commit sau; cần cả **thứ tự thay đổi** và **quy tắc thời gian báo cáo**.

### 12.3. Hopping và session windows

Khi một record được gán vào nhiều hopping windows, UPDATE phải rút các đóng góp cũ ở **mọi cửa sổ trước đó**, rồi thêm các đóng góp mới ở mọi cửa sổ sau cập nhật. Với session window, cập nhật/xóa có thể làm thay đổi ranh giới session và đòi tái tổ chức state lớn hơn một bản ghi.

Không giả định một phép `sum -= oldValue` ở một nhóm là đủ cho mọi loại cửa sổ.

## 13. Delete, tombstone, quyền xóa dữ liệu và retention

### 13.1. Hai tầng khác nhau: xóa nghiệp vụ và xóa vật lý

Một sự kiện `DELETE` có thể có nghĩa thực thể không còn hoạt động trong projection. Nhưng một yêu cầu **xóa dữ liệu cá nhân** có thể yêu cầu xóa thêm payload, index, cache, bản sao và lưu trữ theo chính sách pháp lý/retention.

Giữ tombstone chứa `revision` để chống hồi sinh **không có nghĩa được phép giữ toàn bộ thông tin cá nhân vô hạn**. Có thể cần tombstone tối thiểu hoặc bản ghi định danh được bảo vệ, cùng cơ chế chống replay mà không giữ payload nhạy cảm.

### 13.2. Tombstone trong log compacted

Trong một số broker, `key=orderId, value=null` là tombstone dùng cho log compaction. Điều này khác với một **sự kiện nghiệp vụ dạng JSON** có `"operation":"DELETE"`. Một số connector CDC có thể phát cả delete envelope lẫn tombstone; consumer phải biết một thao tác xóa có thể tạo **nhiều thông điệp vận chuyển** với ý nghĩa khác nhau.

Nếu xử lý cả hai như hai DELETE nghiệp vụ riêng rồi trừ aggregate hai lần, kết quả sai. Cần hợp đồng nguồn và bảo vệ idempotency.

### 13.3. Xóa rồi tạo lại cùng khóa

Một `orderId` có thể được dùng lại hoặc không, tùy nghiệp vụ. Nếu cho phép, INSERT sau tombstone phải có **revision/epoch** mới rõ ràng, không được nhầm với replay INSERT cũ.

Nếu nguồn reset revision khi recreate, chỉ so một số revision toàn cục có thể không đủ; có thể cần `entityGenerationId` hoặc khóa `(entityId,generation)`, cùng chính sách lifecycle. Bài toán này phải được thiết kế trước khi quyết định thời hạn giữ tombstone.

## 14. Kiểm chứng incremental với full recomputation

Một trong các cách mạnh nhất để kiểm tra phép xử lý tăng dần là **so sánh materialized view** với việc tính lại toàn phần từ trạng thái hiện hành có thẩm quyền, trên cùng ranh giới dữ liệu.

### 14.1. Bất biến của entity state

Với một snapshot đã áp dụng mọi thay đổi tới mốc log L:

- Mỗi `entityId` có **tối đa một trạng thái hiện hành**.
- Bản ghi có tombstone không được tính vào tập active.
- Phiên bản của mỗi entity không đi lùi do stale event.
- Duplicate change không đổi projection.
- Cùng revision nhưng payload mâu thuẫn phải có đường conflict, không tự chọn bừa.

### 14.2. Bất biến aggregate

Nếu mỗi đơn hàng đang hoạt động thuộc đúng một nhóm và amount hợp lệ cùng currency:

\[
\sum_{g} count(g)
= |\{entity \mid active(entity)\}|.
\]

\[
\sum_{g} sum(g)
= \sum_{entity\ active} amount(entity).
\]

Với chuỗi sự kiện Java ở mục 7, sau các UPDATE/DELETE:

- `o-1` có tombstone revision 3, không đóng góp doanh thu.
- `o-2` còn hoạt động, thuộc nhóm B/USD và có amount 5.00.
- Nhóm A không còn trong summary.
- Tổng count của mọi nhóm là **1**, tổng tiền là **5.00 USD**.
- Hai lần xuất hiện thêm ở cuối là **1 duplicate** và **1 stale**; tổng không thay đổi.

Nếu có nhiều currency, đối soát sum **theo từng currency**. Nếu có hoàn tiền/thuế, cần chính sách dấu và các ràng buộc nghiệp vụ cụ thể.

### 14.3. Đối soát số sự kiện

Với một tập input thay đổi đã parse thành công và đã được phân loại loại trừ nhau:

\[
N_{\mathrm{input}}
= N_{\mathrm{applied}}
+ N_{\mathrm{duplicate}}
+ N_{\mathrm{stale}}
+ N_{\mathrm{conflict}}
+ N_{\mathrm{rejected}}.
\]

Trong đó `conflict` và `rejected` có thể đi vào quarantine; `pending` do lỗi hạ tầng phải được đếm riêng nếu vẫn còn chưa phân loại. Không dùng số lần thử xử lý (*attempts*) thay cho số message được xử lý logic khi retry xảy ra.

### 14.4. SQL kiểm tra kết quả

Với bảng `orders_current` chỉ chứa các đơn đang hoạt động, có `customer_id`, `currency`, `amount`:

~~~sql
SELECT customer_id, currency,
       COUNT(*) AS active_orders,
       SUM(amount) AS total_amount
FROM orders_current
GROUP BY customer_id, currency;
~~~

Kết quả truy vấn này phải khớp aggregate incremental **tại cùng một snapshot/LSN và cùng quy tắc lọc**. Nếu CDC mới hơn snapshot SQL hoặc bảng đang có thay đổi trong lúc query, so sánh có thể lệch dù code đúng; cần ranh giới nhất quán.

## 15. Ma trận kiểm thử cho sự kiện thêm, sửa và xóa

| Ca | Đầu vào / tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | INSERT mới `o-1 rev1 A 10.00` | Tạo entity; nhóm A count+1, sum+10.00 |
| T02 | Replay đúng INSERT rev1 | DUPLICATE, không tăng count/sum |
| T03 | INSERT cùng revision nhưng payload khác | CONFLICT, không chọn âm thầm |
| T04 | INSERT trên entity đang hoạt động | Từ chối theo hợp đồng mẫu |
| T05 | UPDATE `10 → 15` cùng group | Tổng tăng đúng 5, count không đổi |
| T06 | UPDATE đổi customer A → B | Retract A và apply B, không đếm đôi |
| T07 | UPDATE đổi currency USD → EUR | Chuyển nhóm theo currency, không cộng lẫn |
| T08 | UPDATE thiếu before khi hợp đồng yêu cầu full image | Báo lỗi hoặc dựng before từ state theo hợp đồng khác |
| T09 | Before image không khớp state hiện hành | Conflict/nhánh kiểm tra, không apply bừa |
| T10 | DELETE entity đang tồn tại | Rút đóng góp, để tombstone/version |
| T11 | Replay cùng DELETE | Không trừ hai lần |
| T12 | UPDATE cũ đến sau DELETE mới | STALE, không hồi sinh entity |
| T13 | Revision nhảy từ 1 lên 3 trong hợp đồng liên tiếp | Nhận diện gap; buffer/recovery/quarantine |
| T14 | Revision không liên tiếp theo nguồn khác | Dùng source order phù hợp, không ép +1 |
| T15 | INSERT tái tạo sau tombstone | Chỉ cho phép khi generation/revision thỏa chính sách |
| T16 | Soft delete bằng UPDATE `isActive=false` | Rút đóng góp khỏi projection active theo quy tắc |
| T17 | CDC phát delete envelope và broker tombstone | Không áp dụng hai lần cùng xóa |
| T18 | Snapshot và CDC trùng mốc | Chỉ apply phần thực sự chưa có trong state |
| T19 | CDC bắt đầu sau khoảng hở snapshot | Phát hiện thiếu thay đổi, không công bố đầy đủ |
| T20 | Ghi sink thành công, commit offset thất bại | Replay không làm double count |
| T21 | Crash giữa retract nhóm A và apply nhóm B | Atomicity/recovery bảo đảm state cuối nhất quán |
| T22 | Partial patch thiếu trường | Không tự xem trường vắng mặt là null |
| T23 | UPDATE sửa eventTime sang ngày khác | Rút đóng góp cửa sổ cũ, thêm cửa sổ mới |
| T24 | Late correction sau watermark | Hành vi theo chính sách sửa/side output |
| T25 | State tombstone hết hạn trước replay horizon | Cảnh báo nguy cơ hồi sinh, cần bảo vệ bổ sung |
| T26 | Cùng entity xuất hiện ở nhiều partition | Có thứ tự/phiên bản và concurrency control |
| T27 | Thay policy tạo khóa nhóm | State migration/backfill và đối soát |
| T28 | Mẫu Java mục 7 | APPLIED=5, DUPLICATE=1, STALE=1; chỉ B/USD tổng 5.00 |
| T29 | Full recomputation ở mốc L | Cùng entity state và aggregate với incremental |
| T30 | Batch/stream xử lý lại với cùng rule | Kết quả không đổi, audit retry phù hợp |

### 15.1. Những metric nên theo dõi

- `change_events_read`, `changes_applied`, `duplicate_changes`, `stale_changes`.
- `revision_gap_count`, `conflict_count`, `invalid_change_count`.
- `insert_count`, `update_count`, `delete_count` sau dedup.
- `active_entity_count`, `tombstone_count`, `state_store_bytes`.
- `aggregate_retractions`, `aggregate_additions`, `group_key_moves`.
- `snapshot_lsn`, `last_applied_lsn`, `source_lag`, `checkpoint_age`.
- `transaction_apply_latency`, `checkpoint_failure_count`, `sink_write_failures`.
- `late_corrections`, `recomputed_groups`, `reconciliation_mismatches`.
- `schemaVersion`, `stateSchemaVersion`, `incrementalPolicyVersion`.

Metric có cardinality cao như raw `orderId` không nên được dùng làm label cho mọi thực thể trong hệ monitoring; có thể dùng bucket hoặc truy vấn điều tra riêng có kiểm soát quyền.

## 16. Bài tập vận dụng: materialized view của đơn hàng

Một nền tảng thương mại điện tử có:

- Snapshot bảng `orders` tại mốc CDC L0.
- Topic CDC tiếp tục phát INSERT, UPDATE, DELETE theo `orderId`.
- Bảng aggregate `daily_revenue(customerId,currency,businessDate)`.
- Hệ thống nhận sự kiện đến muộn, có retry và có trường hợp nguồn gửi partial patch.

**Yêu cầu thiết kế:**

1. Vẽ envelope của một change event, có `entityId`, `changeId`, `revision`, `operation`, `before`, `after`, `sourcePosition`, `transactionId` và phiên bản schema.
2. Xác định khóa để giữ order state, dedup state, aggregate state và checkpoint. Chỉ rõ phạm vi unique của từng khóa.
3. Mô tả ba phép chuyển `INSERT`, `UPDATE`, `DELETE`, gồm cách xử lý `before=null` hoặc `after=null` theo từng kiểu sự kiện.
4. Chứng minh với ví dụ A/B rằng UPDATE chuyển khách hàng phải rút nhóm cũ và cộng nhóm mới.
5. Đề xuất cách xử lý revision gap, stale event sau DELETE và conflict cùng revision.
6. Thiết kế cách snapshot và log CDC ghép vào nhau để không mất/nhân đôi thay đổi.
7. Xác định điểm commit/checkpoint và cách khôi phục khi ghi aggregate thành công nhưng chưa commit source offset.
8. Mô tả cách sửa doanh thu của cửa sổ đã công bố khi DELETE hoặc UPDATE đến muộn.
9. So sánh kết quả incremental với full recomputation tại mốc nguồn L1.
10. Đề xuất test, metric, chính sách TTL tombstone và kế hoạch khi đổi schema/policy.

**Gợi ý lời giải:**

- Dùng keyed state theo `orderId` và lưu revision/tombstone; dedup change theo `changeId` hoặc vị trí nguồn được hợp đồng xác nhận.
- Dựng `before` từ CDC hoặc state nhất quán, `after` từ full-row image hoặc áp dụng patch có quy tắc.
- Cập nhật aggregate với `-Contribution(before) + Contribution(after)`.
- Áp dụng version guard trước khi sửa state và không dùng event time thay thế thứ tự commit khi chúng khác nhau.
- Đảm bảo state/sink/checkpoint nhất quán bằng transaction, idempotent upsert hoặc outbox phù hợp.
- Với event time window, phải có correction/retraction hoặc phiên bản báo cáo mới khi dữ liệu đến muộn.
- Đối soát số active entity, số key, count/sum theo currency, số conflict và khoảng trống source position.

### 16.1. Bài tập nhỏ từ mã Java

Sử dụng `IncrementalChangesExample`:

1. Thêm `INSERT o-3 rev1`, khách B, amount 2.50 USD. Kết quả cuối phải có B count 2, sum 7.50.
2. Thử `UPDATE o-2 rev3` đổi amount từ 5.00 sang 6.25 USD; B count không đổi, sum tăng 1.25.
3. Phát lại đúng UPDATE rev3: kết quả không đổi.
4. Thử UPDATE rev3 với `after.amount=9.00`: phải báo conflict cùng revision.
5. Gửi `DELETE o-2 rev4` rồi sự kiện revision 2 đến muộn; không được khôi phục state cũ.
6. Đưa vào một DELETE không có `before`; giải thích phải phục hồi state hay thay hợp đồng trước khi retract.
7. Thử `currency=EUR` và kiểm chứng parser/validator từ chối theo hợp đồng chỉ USD của ví dụ.

## 17. Checklist trước khi đưa xử lý tăng dần vào vận hành

- [ ] Đã phân biệt event log, CDC changelog, snapshot, upsert stream và tombstone.
- [ ] Hợp đồng nêu rõ khóa entity, change identity, operation, revision/order, before/after, transaction và schema version.
- [ ] Có chính sách rõ cho partial update, missing vs null, soft delete và hard delete.
- [ ] INSERT/UPDATE/DELETE được diễn giải theo trạng thái hiện hành, không cộng UPDATE như INSERT mới.
- [ ] Aggregate có quy tắc retract old/add new, kể cả khi đổi group key hoặc cửa sổ.
- [ ] Các phép MIN/MAX, DISTINCT, TOP-K hoặc median có state đủ để xử lý xóa/sửa chính xác.
- [ ] Có version guard, idempotency, conflict detection và xử lý revision gap/stale event.
- [ ] Tombstone có retention và phạm vi replay phù hợp, không làm sống lại dữ liệu đã xóa.
- [ ] Snapshot và CDC dùng ranh giới nguồn nhất quán; đã kiểm thử chuyển tiếp không mất dữ liệu.
- [ ] Source/state/sink/checkpoint có cơ chế giao dịch hoặc idempotent recovery rõ ràng.
- [ ] Có chính sách event time, watermark, late correction và báo cáo đã công bố.
- [ ] Đã kiểm soát cardinality, state store, backpressure, hot key và chi phí replay.
- [ ] Đã đối soát incremental với full recomputation ở cùng ranh giới dữ liệu.
- [ ] Có metric, audit/quarantine và chính sách schema/state migration khi đổi phiên bản.

**Kết luận:** Diễn giải đúng sự kiện thêm, sửa và xóa là nền tảng của **xử lý tăng dần** trong DATA_PROCESSING. INSERT tạo đóng góp mới; UPDATE phải thay trạng thái và rút đóng góp cũ trước khi thêm mới; DELETE rút đóng góp nhưng thường cần giữ thông tin phiên bản để ngăn sự kiện cũ hồi sinh dữ liệu. Khi kết hợp hợp đồng before/after, version và thứ tự nguồn với Java Collections, Stream API, checkpoint, idempotency, window và đối soát, pipeline batch/streaming phân tán có thể cập nhật kết quả hiệu quả mà vẫn kiểm chứng được tính đúng đắn.
