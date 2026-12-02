# Xử lý dữ liệu đến thiếu phía đối ứng hoặc đến sai thứ tự

> **Chương:** Ghép và làm giàu  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Nhận diện và xử lý dữ liệu chưa tìm thấy phía đối ứng khi join, sự kiện và bản ghi tham chiếu đến muộn hoặc sai thứ tự; chọn đúng join key, kiểu join, phiên bản dữ liệu và điều kiện kết thúc; thiết kế phép join có thể kiểm chứng với Java Collections, Stream API, batch, streaming và hệ phân tán.

Một pipeline nhận thanh toán gồm `productId`, số tiền và thời gian giao dịch. Để làm giàu dữ liệu, pipeline cần ghép với danh mục sản phẩm để biết `category`. Nhưng sự kiện thanh toán có thể tới **trước** bản ghi danh mục; bản cập nhật danh mục có thể được gửi đến **sau** nhưng có hiệu lực ở thời điểm **trước đó**; hoặc một sản phẩm thực sự không tồn tại.

Ba tình huống trông giống nhau khi tra cứu Map trả về `null`, nhưng đòi hỏi cách xử lý khác nhau:

1. **Chưa có dữ liệu đối ứng trong trạng thái quan sát hiện tại:** Có thể phải chờ hoặc truy vấn nguồn khác.
2. **Dữ liệu đối ứng đến sai thứ tự/đến muộn:** Cần ghép lại và có thể sửa kết quả đã phát.
3. **Đã xác minh thực sự không có đối ứng trong phạm vi được cam kết:** Có thể gắn `UNMATCHED_FINAL`, đưa side output hoặc áp chính sách kinh doanh.

Mục tiêu không phải làm cho mọi dòng đều có tên sản phẩm bằng một giá trị mặc định. Mục tiêu là **không làm mất giao dịch hợp lệ, không join nhầm phiên bản, không đếm trùng khi retry và không công bố dữ liệu chưa đầy đủ như thể đã chốt**.

## 1. Hai phía của một phép join và những câu hỏi phải xác định

Ví dụ có hai nguồn:

- **Fact stream:** Giao dịch, gồm `eventId`, `productId`, `eventTime`, `amount`. Fact trả lời “đã xảy ra điều gì?”.
- **Reference/dimension stream:** Lịch sử danh mục sản phẩm, gồm `productId`, `version`, `validFrom`, `category`. Dimension trả lời “sản phẩm thuộc danh mục nào tại thời điểm nào?”.

Một phép làm giàu có thể yêu cầu:

\[
\mathrm{EnrichedPayment}(e)
=
\mathrm{Payment}(e)\ \Join_{productId,\ eventTime}\
\mathrm{ProductVersion}(e).
\]

Ký hiệu ở đây nhắc ta rằng phép ghép không chỉ bằng `productId`; nếu nghiệp vụ cần danh mục **tại lúc giao dịch**, còn phải chọn bản ghi tham chiếu có hiệu lực tại `eventTime`.

Trước khi triển khai, cần chốt:

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Khóa ghép là gì? | Tránh ghép nhầm dữ liệu khác tenant, cửa hàng hoặc nguồn |
| Quan hệ bao nhiêu–bao nhiêu? | Một fact ghép nhiều dimension có thể nhân số tiền |
| Cần danh mục hiện tại hay lịch sử? | Danh mục thay đổi làm kết quả báo cáo lịch sử đổi |
| Bên nào có thể đến trước? | Quyết định lưu pending state hay chỉ lookup một lần |
| Chờ trong bao lâu? | Quyết định TTL, timeout, backpressure và độ đầy đủ |
| Khi nào thật sự được xem là “không tìm thấy”? | Đòi bằng chứng completeness/cutoff, không chỉ timeout |
| Kết quả có thể sửa không? | Quyết định upsert, revision, retraction hoặc batch rebuild |
| Một event có thể phát lại không? | Cần dedup và sink idempotent |
| Đầu ra đếm unmatched thế nào? | Tách chưa ghép được khỏi không tồn tại cuối cùng |

**Chủ đề xuyên suốt:** Thiếu đối ứng ở **thời điểm xử lý** không đồng nghĩa thiếu đối ứng theo **sự thật nghiệp vụ**.

## 2. Một bộ dữ liệu nhỏ có đủ ba trường hợp khó

Trong ví dụ, mọi giao dịch có đơn vị **USD**; `eventId` xác định một fact logic duy nhất, còn dimension chứa lịch sử hiệu lực theo `productId`.

### 2.1. Fact thanh toán

| eventId | productId | eventTime (UTC) | amount |
| --- | --- | --- | ---: |
| F01 | P1 | 09:05 | 120.00 |
| F02 | P2 | 09:07 | 50.00 |
| F03 | P1 | 09:12 | 30.00 |
| F04 | P3 | 09:09 | 40.00 |

### 2.2. Các phiên bản danh mục sản phẩm

| productId | version | validFrom (UTC) | category | Ý nghĩa |
| --- | ---: | --- | --- | --- |
| P1 | 1 | 09:00 | OLD | Danh mục cũ |
| P1 | 2 | 09:10 | NEW | Đổi danh mục |
| P1 | 3 | 09:11 | PROMO | Sửa hiệu lực hồi tố |
| P2 | 1 | 09:00 | B | Danh mục sản phẩm P2 |

Nếu nguồn xác nhận các bản version này là lịch sử đầy đủ, khoảng hiệu lực của P1 là:

~~~text
P1 / OLD    [09:00, 09:10)
P1 / NEW    [09:10, 09:11)
P1 / PROMO  [09:11, +∞)
P2 / B      [09:00, +∞)
~~~

Dấu `[start, end)` nghĩa là **lấy start, không lấy end**, giúp một thời điểm ở ranh giới chỉ khớp một phiên bản. Không có dòng lịch sử nào cho P3 trong bộ dữ liệu này, nhưng **chỉ sau khi xác nhận danh mục đầy đủ theo cutoff** mới có thể tuyên bố P3 thật sự không có đối ứng.

### 2.3. Thứ tự tới của các thông điệp

| Thời điểm nhận | Thông điệp | Hệ quả nếu xử lý ngay |
| --- | --- | --- |
| 09:06 | F01, eventTime 09:05 | Chưa có P1: `PENDING` |
| 09:07 | F02, eventTime 09:07 | Chưa có P2: `PENDING` |
| 09:08 | P1 version 2, validFrom 09:10 | **Không** dùng để ghép F01 lúc 09:05 |
| 09:09 | P2 version 1, validFrom 09:00 | F02 được ghép với B |
| 09:11 | P1 version 1, validFrom 09:00 | F01 được ghép với OLD; v1 đến sau v2 |
| 09:14 | F03, eventTime 09:12 | Tạm ghép P1 với NEW theo lịch sử hiện biết |
| 09:15 | F04, eventTime 09:09 | P3 chưa có dimension: `PENDING` |
| 09:16 | F02 được gửi lại y hệt | Dedup, không tạo thêm fact hoặc số tiền |
| 09:17 | P1 version 3, validFrom 09:11 | F03 phải sửa từ NEW → PROMO |

Đây là ví dụ cố ý tạo **hai dạng sai thứ tự**:

- **Version thấp đến sau version cao:** P1 v1 đến sau v2, nhưng F01 thuộc v1. Không thể coi v2 đến trước là bản duy nhất cần lưu.
- **Dimension hồi tố đến sau khi đã xuất bản:** P1 v3 đến muộn với `validFrom=09:11`; F03 lúc 09:12 cần chuyển danh mục từ NEW sang PROMO.

Kết quả theo lịch sử đầy đủ:

| eventId | productId | amount | Category đúng | Tình trạng |
| --- | --- | ---: | --- | --- |
| F01 | P1 | 120.00 | OLD | MATCHED |
| F02 | P2 | 50.00 | B | MATCHED |
| F03 | P1 | 30.00 | PROMO | MATCHED, từng được sửa |
| F04 | P3 | 40.00 | Không có | Chưa chốt hoặc `UNMATCHED_FINAL` sau xác nhận |

**Đối soát:** 5 thông điệp fact = 4 fact duy nhất + 1 replay. Sau các bản dimension đã liệt kê, có 3 fact matched (**200.00 USD**) và 1 fact còn pending (**40.00 USD**). Tổng fact hợp lệ là **240.00 USD**; số unmatched không được âm thầm biến mất khỏi đối soát.

## 3. Inner, left, right, full, semi và anti join khác nhau thế nào?

Với hai tập dữ liệu A (fact) và B (dimension), cách chọn join quyết định bản ghi không tìm thấy đối ứng sẽ được giữ hay bị bỏ.

| Loại join | Giữ bản fact không khớp? | Dùng khi | Rủi ro cần nhận diện |
| --- | --- | --- | --- |
| INNER JOIN | Không | Chỉ quan tâm các cặp đã ghép hợp lệ | Fact chưa có dimension có thể biến mất khỏi báo cáo |
| LEFT JOIN | Có, phần B không khớp là NULL | Phải giữ toàn bộ fact, kể cả chưa làm giàu | Cần tách pending với không có đối ứng cuối |
| RIGHT JOIN | Không giữ fact unmatched theo vai trò A/B mặc định; giữ toàn bộ B | Muốn kiểm tra chiều dimension | Dễ nhầm bên nào cần bảo toàn |
| FULL OUTER JOIN | Giữ cả A và B chưa khớp | Đối soát hai nguồn | Nhiều dòng chưa khớp, phải giải thích ý nghĩa |
| LEFT SEMI JOIN | Chỉ giữ fact có ít nhất một đối ứng, không nhân cột B | Kiểm tra tồn tại tham chiếu | Không lấy được trường enrichment |
| LEFT ANTI JOIN | Chỉ giữ fact chưa có đối ứng | Tìm khóa chưa khớp/điều tra | “Chưa khớp” theo snapshot không chứng minh không tồn tại vĩnh viễn |

Trong SQL batch, `LEFT JOIN` với danh mục có thể giữ F04 và cột category = NULL. Nhưng **NULL không mang thông tin về nguyên nhân**: chưa nhận danh mục, sai khóa, metadata có hiệu lực trong tương lai hay sản phẩm thật sự không tồn tại?

Vì vậy, ngoài category, đầu ra nên có một **trạng thái ghép** rõ ràng:

~~~text
MATCHED
PENDING_REFERENCE
UNMATCHED_FINAL
INVALID_JOIN_KEY
REFERENCE_CONFLICT
EXPIRED_WITHOUT_PROOF
~~~

Không gom `PENDING_REFERENCE` với `INVALID_JOIN_KEY`. Một bản ghi có khóa hợp lệ nhưng đang chờ nguồn đối ứng không phải lỗi dữ liệu.

### Lưu ý bẫy LEFT JOIN

Trong SQL, điều kiện trên bảng bên phải đặt vào `WHERE` có thể vô tình biến LEFT JOIN thành hành vi giống INNER JOIN:

~~~sql
-- Có thể làm mất các fact không khớp:
SELECT *
FROM payments p
LEFT JOIN product_history d
  ON p.product_id = d.product_id
WHERE d.category = 'B';
~~~

Nếu muốn giữ fact unmatched, phải thiết kế điều kiện lọc với hiểu biết về NULL và mục đích: đặt điều kiện lọc bên phải vào `ON`, hoặc xử lý riêng những dòng unmatched. Không sửa máy móc mọi WHERE thành ON; sự khác biệt thay đổi **câu hỏi nghiệp vụ được trả lời**.

## 4. Phân loại đúng nguyên nhân “thiếu phía đối ứng”

Một lần lookup không khớp có thể bắt nguồn từ nhiều nguyên nhân:

| Nguyên nhân | Tình huống | Hướng xử lý |
| --- | --- | --- |
| Dimension chưa tới | F01 đến trước P1 v1 | Buffer/pending và thử ghép lại khi dimension tới |
| Bản đang có chưa hiệu lực | Chỉ có P1 v2 validFrom 09:10, F01 lúc 09:05 | Không join v2 cho F01; chờ lịch sử phù hợp |
| Dimension đã bị xóa | CDC DELETE/tombstone có hiệu lực tại eventTime | Xử lý theo lịch sử và delete policy |
| Khóa không chuẩn | `" P1 "` so với `"P1"` | Chuẩn hóa theo hợp đồng, không tự thay đổi nghĩa khóa |
| Sai namespace/tenant | P1 ở tenant T1 nhưng fact thuộc T2 | Thêm phạm vi đúng vào join key |
| Dimension thật sự không có | P3 không xuất hiện trong snapshot **đã được xác nhận đầy đủ** | `UNMATCHED_FINAL` hoặc route nghiệp vụ |
| Nguồn tham chiếu tạm lỗi | Timeout khi gọi API catalog | Retry/backoff; không gán NOT_FOUND |
| Thiếu lịch sử | Chỉ có trạng thái hiện tại P1, thiếu quá khứ | Không khẳng định temporal join chính xác |
| Dimension có nhiều bản mâu thuẫn | Hai category cùng productId/validFrom | `REFERENCE_CONFLICT`, tránh join nhân dòng |
| Đến sai thứ tự | v2 đến trước v1, v3 đến sau fact | Lưu theo effective time/version, cho phép correction |

**Quy tắc vận hành:** Timeout của một API, hết hạn một bộ đệm hoặc watermark vượt mốc nào đó **chưa đủ** để kết luận rằng sản phẩm không tồn tại ở hệ thống nguồn. Muốn `UNMATCHED_FINAL` cần một **bằng chứng về độ đầy đủ** hoặc một hợp đồng quy định kết quả đó chỉ có nghĩa “không ghép được trong phạm vi phục vụ đã cam kết”.

## 5. Join key, cardinality và chuẩn hóa trước khi ghép

Khi một fact có thể ghép với nhiều dimension, cần phân biệt **dữ liệu có nhiều phiên bản theo thời gian** với **dữ liệu trùng hoặc mâu thuẫn**.

Một khóa join có thể là:

~~~text
(tenantId, productId, eventTime)
~~~

Ở đây `eventTime` không phải phần của khóa định danh sản phẩm. Nó dùng để **chọn phiên bản sản phẩm** có hiệu lực đối với fact. Nếu productId chỉ duy nhất trong từng tenant thì không được bỏ tenantId.

### Kiểm tra số bản match

Với nghiệp vụ “mỗi fact phải có tối đa một danh mục tại một thời điểm”:

\[
0 \leq \mathrm{matchCount}(fact) \leq 1.
\]

Nếu `matchCount > 1`, có thể có:

- Nhiều dimension có khoảng hiệu lực chồng lấn.
- JOIN thiếu thành phần khóa, ví dụ tenantId.
- Một danh mục gồm nhiều nhãn thật sự nhưng model đích chỉ cho một nhãn.
- Các dòng duplicate ở dimension chưa được kiểm soát.

Không chọn một dòng bằng `LIMIT 1` hay “first match” khi chưa có chính sách thứ tự/ưu tiên đáng tin. Nếu từ một fact 120.00 phát sinh **hai** dòng sau JOIN, việc `SUM(amount)` có thể biến thành 240.00 dù không có giao dịch mới.

### Chuẩn hóa khóa trước JOIN

Ví dụ hai nguồn biểu diễn `productId` khác nhau do khoảng trắng, chữ hoa, encoding hoặc alias. Chỉ áp dụng các phép canonicalization được **hợp đồng hóa**, vì trong một số hệ thống `"p1"` và `"P1"` là hai mã khác nhau.

Nếu cần join qua bảng ánh xạ alias, version hóa bảng và dùng thời điểm hiệu lực phù hợp. Sai khóa không thể được chữa bằng cách chờ dimension vô hạn.

## 6. Temporal/as-of join: Dùng đúng phiên bản tại thời điểm sự kiện

Một bảng sản phẩm kiểu lịch sử thường chứa:

~~~text
productId  version  validFrom  category
P1         1        09:00      OLD
P1         2        09:10      NEW
P1         3        09:11      PROMO
~~~

Với điều kiện bản mới thay thế bản cũ kể từ `validFrom`, phép temporal lookup có thể chọn:

\[
d^*(e)
=
\arg\max_{d}\bigl\{d.validFrom\mid d.productId=e.productId,\ d.validFrom\leq e.eventTime\bigr\}.
\]

Công thức chọn **mốc hiệu lực gần nhất nhưng không sau eventTime**. Nó chỉ xác định được một kết quả đúng khi lịch sử đầy đủ và không có hai bản có cùng mốc hiệu lực mâu thuẫn. Nếu nguồn dùng `validTo` riêng, cần kiểm tra khoảng `[validFrom, validTo)` và các khoảng trống/chồng lấn.

**Version khác eventTime.** Version có thể dùng để kiểm tra thứ tự phiên bản nghiệp vụ, trong khi `validFrom` cho biết bản ấy áp dụng từ thời điểm nào. Khi phiên bản đến không theo thứ tự, không được chỉ giữ version cao nhất rồi join mọi fact với bản ấy.

### Hai trục thời gian cần phân biệt

| Trường | Câu hỏi | Ví dụ |
| --- | --- | --- |
| `eventTime` của fact | Giao dịch xảy ra khi nào? | F03 lúc 09:12 |
| `validFrom` / `validTo` của dimension | Category có hiệu lực từ khi nào? | PROMO từ 09:11 |
| `ingestedAt` | Pipeline nhận bản ghi khi nào? | v3 nhận 09:17 |
| `recordedAt` / `systemTime` (nếu có) | Khi nào hệ thống biết sự thật ấy? | 09:17 mới biết v3 |
| `processingTime` | Worker đang xử lý lúc nào? | Tùy tải và retry |

Đây là lý do cần phân biệt câu hỏi **“Danh mục hợp lệ vào 09:12 theo lịch sử đã hiệu chỉnh hiện nay”** với **“Danh mục mà hệ thống biết vào 09:12”**. Nếu cần trả lời cả hai, hệ thống có thể cần **bitemporal data** (valid time và system/transaction time), không chỉ một trường validFrom.

## 7. Trạng thái của một phép join chưa hoàn thành

Một join có thể là quá trình thay đổi trạng thái, thay vì một hàm đơn giản trả object hoặc null:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Fact hợp lệ, chưa có đối ứng
    PENDING --> MATCHED: Dimension phù hợp đến
    PENDING --> UNMATCHED_FINAL: Có bằng chứng hoàn tất nguồn tham chiếu
    PENDING --> EXPIRED: Hết thời gian chờ nhưng chưa chứng minh không tồn tại
    MATCHED --> MATCHED: Dimension hồi tố đến, sửa enrichment
    MATCHED --> RETRACTED: Fact bị hủy hoặc bản hiệu lực bị xóa
    EXPIRED --> MATCHED: Reprocess/correction theo hợp đồng
    UNMATCHED_FINAL --> MATCHED: Chỉ nếu có luồng sửa/reopen được phép
~~~

Các tên trạng thái có thể khác nhau tùy hệ thống, nhưng nên giữ được ba phân biệt:

- **Pending:** Chưa đủ thông tin để quyết định final.
- **Matched:** Đã có một đối ứng hợp lệ theo lịch sử hiện biết, có thể provisional.
- **Final unmatched:** Kết quả không ghép được sau một ranh giới đầy đủ được xác nhận hoặc một chính sách finality cụ thể.

### Chọn cách xử lý pending

| Cách xử lý | Khi phù hợp | Rủi ro phải chấp nhận |
| --- | --- | --- |
| Giữ `PENDING` trong state | Muốn chờ fact và dimension đến không theo thứ tự | State tăng, cần TTL và checkpoint |
| LEFT JOIN và publish category NULL provisional | Người dùng cần dữ liệu nhanh, chấp nhận sửa | Consumer phải xử lý upsert/retraction |
| Side output `UNMATCHED_PENDING` | Muốn tách chậm tham chiếu khỏi nhánh chính | Cần cơ chế hồi nhập hoặc bù dữ liệu |
| Retry lookup API có giới hạn | Tham chiếu được phục vụ qua API | Quá tải API, timeout không chứng minh NOT_FOUND |
| Chờ một bounded window | Stream–stream join có giới hạn thời gian rõ | Sự kiện ngoài window phải có policy |
| Batch rebuild khi danh mục được bổ sung | Báo cáo không cần cập nhật tức thời | Freshness thấp hơn |
| Dùng `UNKNOWN` như một category nghiệp vụ | Hợp đồng rõ category chưa xác định | Phải giữ reason và không lẫn UNKNOWN thật với pending |

**Không giữ vô hạn** mọi fact chưa ghép, nhưng cũng không xóa âm thầm khi TTL hết hạn. TTL là giới hạn tài nguyên; quyết định nghiệp vụ sau TTL là một phần của hợp đồng và phải đo được.

## 8. Java 17: Join an toàn với lịch sử dimension đến sai thứ tự

Ví dụ tiếp theo thực hiện một mô phỏng nhỏ trong bộ nhớ:

1. Fact có thể đến trước dimension.
2. Dimension của một product có thể đến không theo thứ tự version.
3. Lookup chọn bản có `validFrom` gần nhất nhưng không sau eventTime.
4. Khi dimension hồi tố đến, kết quả fact liên quan được **tính lại**.
5. Một fact bị gửi lại y hệt không tăng số giao dịch.
6. Chỉ khi **bên ngoài xác nhận snapshot tham chiếu đầy đủ**, hệ thống mới đánh dấu pending còn lại là `UNMATCHED_FINAL`.

Mô hình này dùng Java Collections/NavigableMap để minh họa logic, rồi Stream API để lọc và tổng hợp kết quả. Nó chưa thay thế state store, watermark hay sink giao dịch của một engine streaming thực.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class LateReferenceJoinDemo {
    enum JoinStatus { PENDING, MATCHED, UNMATCHED_FINAL }

    record Fact(
        String eventId,
        String productId,
        Instant eventTime,
        BigDecimal amount
    ) {
        Fact {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(productId);
            Objects.requireNonNull(eventTime);
            Objects.requireNonNull(amount);
            if (eventId.isBlank() || productId.isBlank()
                    || amount.signum() <= 0) {
                throw new IllegalArgumentException("Invalid fact");
            }
        }
    }

    record ProductVersion(
        String productId,
        long version,
        Instant validFrom,
        String category
    ) {
        ProductVersion {
            Objects.requireNonNull(productId);
            Objects.requireNonNull(validFrom);
            Objects.requireNonNull(category);
            if (productId.isBlank() || category.isBlank()
                    || version < 1) {
                throw new IllegalArgumentException("Invalid dimension");
            }
        }
    }

    record View(
        String eventId,
        String productId,
        BigDecimal amount,
        JoinStatus status,
        String category
    ) {}

    private final Map<String, Fact> facts = new LinkedHashMap<>();

    // Mỗi product có một lịch sử sắp theo thời điểm hiệu lực.
    private final Map<String, NavigableMap<Instant, ProductVersion>>
        history = new HashMap<>();

    // Dùng version để phát hiện bản lặp hoặc xung đột.
    private final Map<String, Map<Long, ProductVersion>>
        versions = new HashMap<>();

    private final Map<String, View> views = new LinkedHashMap<>();

    private int duplicateFacts;
    private boolean referenceSnapshotClosed;

    void onFact(Fact fact) {
        if (referenceSnapshotClosed) {
            throw new IllegalStateException("Snapshot already closed");
        }

        Fact old = facts.putIfAbsent(fact.eventId(), fact);
        if (old != null) {
            if (!old.equals(fact)) {
                throw new IllegalStateException(
                    "Conflicting fact eventId: " + fact.eventId()
                );
            }
            duplicateFacts++;
            return;
        }
        refresh(fact);
    }

    void onProductVersion(ProductVersion dimension) {
        if (referenceSnapshotClosed) {
            throw new IllegalStateException("Snapshot already closed");
        }

        Map<Long, ProductVersion> byVersion =
            versions.computeIfAbsent(
                dimension.productId(), ignored -> new HashMap<>()
            );
        ProductVersion existingVersion =
            byVersion.get(dimension.version());
        if (existingVersion != null) {
            if (!existingVersion.equals(dimension)) {
                throw new IllegalStateException(
                    "Conflicting dimension version"
                );
            }
            return; // Bản lặp của version đã biết.
        }

        NavigableMap<Instant, ProductVersion> byTime =
            history.computeIfAbsent(
                dimension.productId(), ignored -> new TreeMap<>()
            );

        // Một product không được có hai category mâu thuẫn
        // cùng mốc validFrom trong hợp đồng ví dụ.
        if (byTime.containsKey(dimension.validFrom())) {
            throw new IllegalStateException(
                "Conflicting validFrom for product"
            );
        }

        // Version phải tăng theo effective time,
        // dù thứ tự thông điệp tới có thể ngược lại.
        var lower = byTime.lowerEntry(dimension.validFrom());
        var higher = byTime.higherEntry(dimension.validFrom());
        if ((lower != null
                && lower.getValue().version() >= dimension.version())
                || (higher != null
                && higher.getValue().version() <= dimension.version())) {
            throw new IllegalStateException(
                "Inconsistent dimension version timeline"
            );
        }

        byVersion.put(dimension.version(), dimension);
        byTime.put(dimension.validFrom(), dimension);

        // Dễ hiểu cho bài học: quét lại các fact cùng product.
        // Production cần index/state keyed và xử lý theo phạm vi ảnh hưởng.
        facts.values().stream()
            .filter(f -> f.productId().equals(dimension.productId()))
            .forEach(this::refresh);
    }

    private void refresh(Fact fact) {
        NavigableMap<Instant, ProductVersion> byTime =
            history.get(fact.productId());

        Map.Entry<Instant, ProductVersion> match =
            byTime == null
                ? null
                : byTime.floorEntry(fact.eventTime());

        View updated;
        if (match == null) {
            updated = new View(
                fact.eventId(), fact.productId(), fact.amount(),
                JoinStatus.PENDING, null
            );
        } else {
            updated = new View(
                fact.eventId(), fact.productId(), fact.amount(),
                JoinStatus.MATCHED, match.getValue().category()
            );
        }

        View old = views.put(fact.eventId(), updated);
        if (!Objects.equals(old, updated)) {
            String before = old == null
                ? "NEW"
                : old.status() + "/" + old.category();
            String after = updated.status() + "/"
                + updated.category();
            System.out.println(fact.eventId() + ": "
                + before + " -> " + after);
        }
    }

    // Chỉ gọi khi nguồn tham chiếu đã được xác nhận đầy đủ
    // tại phạm vi/cutoff của bài toán. Không dùng thay timeout.
    void closeAfterVerifiedCompleteness() {
        referenceSnapshotClosed = true;
        for (Map.Entry<String, View> entry : views.entrySet()) {
            View v = entry.getValue();
            if (v.status() == JoinStatus.PENDING) {
                entry.setValue(new View(
                    v.eventId(), v.productId(), v.amount(),
                    JoinStatus.UNMATCHED_FINAL, null
                ));
            }
        }
    }

    void printSummary() {
        long matched = views.values().stream()
            .filter(v -> v.status() == JoinStatus.MATCHED)
            .count();
        long pending = views.values().stream()
            .filter(v -> v.status() == JoinStatus.PENDING)
            .count();
        long unmatched = views.values().stream()
            .filter(v -> v.status() == JoinStatus.UNMATCHED_FINAL)
            .count();

        Map<String, BigDecimal> totals = views.values().stream()
            .filter(v -> v.status() == JoinStatus.MATCHED)
            .collect(Collectors.groupingBy(
                View::category,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    View::amount,
                    BigDecimal::add
                )
            ));

        if (matched + pending + unmatched != facts.size()) {
            throw new IllegalStateException("Join accounting mismatch");
        }

        System.out.println("uniqueFacts=" + facts.size()
            + ", duplicateFactMessages=" + duplicateFacts);
        System.out.println("matched=" + matched
            + ", pending=" + pending
            + ", unmatchedFinal=" + unmatched);
        System.out.println("categoryTotals=" + totals);
    }

    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-11-29T" + hhmm + ":00Z"
        );
    }

    static Fact fact(
        String id, String product, String time, String amount
    ) {
        return new Fact(
            id, product, at(time), new BigDecimal(amount)
        );
    }

    static ProductVersion dim(
        String product, long version,
        String validFrom, String category
    ) {
        return new ProductVersion(
            product, version, at(validFrom), category
        );
    }

    public static void main(String[] args) {
        LateReferenceJoinDemo demo = new LateReferenceJoinDemo();

        demo.onFact(fact("F01", "P1", "09:05", "120.00"));
        demo.onFact(fact("F02", "P2", "09:07", "50.00"));

        // P1 v2 đến trước v1, không được ghép nhầm F01.
        demo.onProductVersion(dim("P1", 2, "09:10", "NEW"));
        demo.onProductVersion(dim("P2", 1, "09:00", "B"));
        demo.onProductVersion(dim("P1", 1, "09:00", "OLD"));

        demo.onFact(fact("F03", "P1", "09:12", "30.00"));
        demo.onFact(fact("F04", "P3", "09:09", "40.00"));
        demo.onFact(fact("F02", "P2", "09:07", "50.00"));

        // Dữ liệu hồi tố: F03 NEW -> PROMO.
        demo.onProductVersion(dim("P1", 3, "09:11", "PROMO"));

        demo.printSummary();

        // Minh họa: có bằng chứng snapshot tham chiếu đã đầy đủ.
        // Không được gọi chỉ vì một timer hết hạn.
        demo.closeAfterVerifiedCompleteness();
        demo.printSummary();
    }
}
~~~

Kết quả trọng tâm:

~~~text
F01: NEW -> PENDING/null
F02: NEW -> PENDING/null
F02: PENDING/null -> MATCHED/B
F01: PENDING/null -> MATCHED/OLD
F03: NEW -> MATCHED/NEW
F04: NEW -> PENDING/null
F03: MATCHED/NEW -> MATCHED/PROMO
uniqueFacts=4, duplicateFactMessages=1
matched=3, pending=1, unmatchedFinal=0
categoryTotals={B=50.00, OLD=120.00, PROMO=30.00}
uniqueFacts=4, duplicateFactMessages=1
matched=3, pending=0, unmatchedFinal=1
categoryTotals={B=50.00, OLD=120.00, PROMO=30.00}
~~~

**Giải thích quan trọng:**

- **NavigableMap.floorEntry:** Cho phép tìm `validFrom` gần nhất không sau `eventTime`. Nó khác việc chọn phần tử vừa đến hoặc phần tử có version lớn nhất trên mọi thời điểm.
- **P1 v2 đến trước v1:** Không làm F01 ghép nhầm vào NEW, vì v2 chưa có hiệu lực lúc 09:05.
- **P1 v3 đến hồi tố:** Thay đổi category của F03 từ NEW sang PROMO. Code tính lại View và tính aggregate từ trạng thái View hiện tại, không cộng cả NEW và PROMO.
- **F04 chưa có P3:** Ở lần in đầu được đánh dấu PENDING; sau bước `closeAfterVerifiedCompleteness` mới thành `UNMATCHED_FINAL`.
- **Replay F02:** Không tạo fact thứ năm trong state và không cộng thêm 50.00 vào B.
- **Kiểm tra version/collision:** Phát hiện nhiều bản cùng version hoặc cùng validFrom nhưng nội dung khác.
- **Giới hạn demo:** Mỗi khi có dimension, chương trình quét các fact cùng product; cách này dễ hiểu nhưng tốn chi phí trên luồng lớn. Chưa có TTL, checkpoint, watermark, delete/tombstone, bitemporal update hay sink transaction.

Trong triển khai thật, việc thay một category đã công bố từ NEW sang PROMO cần **retraction hoặc upsert revision** ở nơi nhận. Java demo đơn giản tính lại totals từ các View hiện hành; nó không mô phỏng cập nhật một dashboard đang giữ kết quả cũ.

## 9. Sửa aggregate khi phía đối ứng đến muộn

Giả sử sau F03, báo cáo đang có:

~~~text
category=NEW, total=30.00 USD
~~~

Đến 09:17, dimension P1 v3 có hiệu lực từ 09:11 được bổ sung. Với F03 eventTime 09:12, category đúng là PROMO. Khi đó không được chỉ cộng 30.00 vào PROMO mà để nguyên NEW.

Cần thay đổi:

\[
\Delta \mathrm{NEW} = -30{,}00
\]

\[
\Delta \mathrm{PROMO} = +30{,}00.
\]

Hai tổng cộng lại vẫn 30.00 USD; nhưng phân bổ theo category đã thay đổi. Đây là một phép **retraction + addition**.

| Trước khi v3 tới | Sau khi v3 tới | Điều chỉnh |
| --- | --- | --- |
| NEW = 30.00 | NEW = 0.00 | -30.00 |
| PROMO = 0.00 | PROMO = 30.00 | +30.00 |
| Tổng matched = 200.00 | Tổng matched = 200.00 | 0.00 |

Nếu một dimension mới khiến fact từ **PENDING → MATCHED**, tổng matched sẽ tăng đúng một lần. Nếu một bản tham chiếu bị vô hiệu hóa và fact chuyển **MATCHED → PENDING**, tổng matched phải được rút lại hoặc báo chưa hoàn chỉnh.

### Hai cách công bố sửa đổi

**Upsert toàn trạng thái:** Ghi bản mới theo khóa `(reportWindow, category)` cùng revision. Consumer thay thế kết quả cũ bằng kết quả mới, không thực hiện cộng dồn mỗi lần nhận.

**Changelog/retraction:** Phát các thay đổi `-oldContribution` và `+newContribution` với định danh revision để sink áp đúng một lần. Cần đối soát các revision sau retry.

Với báo cáo không cho phép sửa kết quả đã chốt, phải có **quy trình correction/backfill** được công bố rõ. Không lặng lẽ để category lịch sử sai chỉ vì join được thực hiện quá sớm.

## 10. Batch: Đợi đủ snapshot rồi join khác với streaming

Trong batch, nguồn có ranh giới hữu hạn thường cho phép chuẩn bị đầy đủ hai phía trước khi tính kết quả.

1. Chốt snapshot fact và dimension, schema version và cutoff.
2. Kiểm tra khóa, bản ghi trùng, phiên bản dimension và khoảng hiệu lực.
3. Kiểm tra xem nguồn dimension có đủ lịch sử tới cutoff cần thiết hay không.
4. Thực hiện temporal/as-of join theo cùng hợp đồng.
5. Phân loại matched, unmatched và invalid rõ ràng.
6. Đối soát số fact duy nhất, số match và số lượng bị nhân do join.
7. Ghi kết quả vào bảng staging, kiểm tra chất lượng rồi publish/replace batch an toàn.
8. Khi nguồn bổ sung dimension hồi tố, rebuild hoặc xuất bản revision từ snapshot mới.

### SQL temporal join minh họa

Bảng `payments_clean` chứa event_id, product_id, event_time và amount. Bảng `product_history` chứa product_id, version, valid_from và category. Giả sử đã loại replay/conflict fact và kiểm tra không có hai dimension mâu thuẫn cùng productId/validFrom.

~~~sql
WITH dim_intervals AS (
    SELECT
        product_id,
        version,
        category,
        valid_from,
        LEAD(valid_from) OVER (
            PARTITION BY product_id
            ORDER BY valid_from
        ) AS valid_to
    FROM product_history
),
joined AS (
    SELECT
        f.event_id,
        f.product_id,
        f.event_time,
        f.amount,
        d.category,
        CASE
            WHEN d.product_id IS NULL THEN 'UNMATCHED'
            ELSE 'MATCHED'
        END AS join_status
    FROM payments_clean f
    LEFT JOIN dim_intervals d
      ON f.product_id = d.product_id
     AND f.event_time >= d.valid_from
     AND (
          f.event_time < d.valid_to
          OR d.valid_to IS NULL
     )
)
SELECT *
FROM joined
ORDER BY event_id;
~~~

**Lưu ý:** Đây là SQL khái niệm có thể cần điều chỉnh theo engine. Nếu fact/dimension có tenantId, phải đưa vào `PARTITION BY` và điều kiện join. Nếu dimension có khoảng hiệu lực không liên tiếp, cần dựa trên `validTo` từ nguồn thay vì mặc định các bản liền nhau. Với delete, phải biểu diễn trạng thái xóa đúng; không mặc định bản lịch sử trước vẫn có hiệu lực vô hạn.

Việc gán `UNMATCHED` trong SQL chỉ nói **không tìm thấy trong snapshot đang dùng**. Để gắn `UNMATCHED_FINAL`, phải có bằng chứng snapshot đã đầy đủ theo ranh giới được công bố.

### Cẩn trọng khi dedup trước JOIN

Nếu cùng eventId có hai payload khác nhau, `ROW_NUMBER() ... WHERE rn=1` có thể che xung đột. Nếu dimension có hai hàng cùng mốc validFrom, JOIN có thể nhân fact. Quy trình phải **phát hiện xung đột và kiểm tra cardinality trước khi tổng hợp tiền**.

## 11. Streaming: Join giữa luồng fact và bảng tham chiếu cập nhật liên tục

Với **stream–table join**, fact đến liên tục, bảng dimension thay đổi theo thời gian:

~~~mermaid
flowchart LR
    A["Fact events"] --> B["Normalize + dedup fact"]
    C["Product CDC / history"] --> D["Versioned reference state"]
    B --> E["Temporal lookup"]
    D --> E
    E --> F["MATCHED provisional/final"]
    E --> G["PENDING side state"]
    E --> H["Invalid/conflict"]
    G --> I["Recheck when dimension arrives"]
    I --> E
    F --> J["Upsert + revisions"]
    E --> K["Checkpoint state and offsets"]
~~~

Một thiết kế streaming cần trả lời:

- **State theo khóa nào?** Fact theo eventId, dimension theo productId + effectiveFrom/version, pending theo productId hoặc factId.
- **Khi dimension mới đến, những fact nào cần tính lại?** Với dimension có validFrom=t, tập bị ảnh hưởng thường là fact cùng product có eventTime thuộc khoảng hiệu lực bị thay đổi; không cần quét toàn bộ lịch sử nếu có index thích hợp.
- **Khi nào được xóa pending?** Sau bằng chứng completeness, sau correction được ghi bền vững, hoặc hết hạn theo chính sách đã công bố.
- **Nếu dimension đến sau khi một fact đã được MATCHED thì sao?** Có cần sửa category, join lại hoặc giữ kết quả as-known-at-time?
- **Nếu sink không hỗ trợ update/retraction thì sao?** Cần dùng kết quả provisional ở nơi phù hợp hoặc chuyển sang batch rebuild.

Trong một số hệ streaming, **stream–table join mặc định chỉ dùng phiên bản bảng đang thấy tại thời điểm xử lý**. Điều này có thể khác **event-time temporal join** nếu cần trạng thái tại thời điểm nghiệp vụ. Phải kiểm tra semantics của engine, không suy ra từ tên “join”.

### 11.1. Watermark không tự giải quyết việc thiếu dimension

Watermark là ước lượng tiến độ **event time** của một luồng. Trong join có hai luồng, có thể cần tiến độ và độ trễ của cả hai phía. Nếu nguồn dimension chỉ gửi snapshot hiện tại mà không có lịch sử, watermark của fact không thể tạo lại một category của quá khứ.

Để chốt unmatched có căn cứ, có thể cần:

- Tín hiệu **snapshot-complete** cho bảng tham chiếu theo cutoff.
- Watermark/sequence và ràng buộc thời gian đến muộn có hiệu lực cho **luồng dimension**, không chỉ fact.
- Kiểm tra độ phủ của lịch sử tại eventTime, bao gồm các bản delete và correction.
- Chính sách chấp nhận sự kiện sửa lịch sử đến muộn ngoài thời gian hỗ trợ.

Nếu không có bằng chứng, kết luận đúng có thể chỉ là **EXPIRED_WITHOUT_PROOF**: pipeline đã hết thời hạn giữ pending, nhưng không đủ căn cứ khẳng định productId không tồn tại.

## 12. Stream–stream join: Thiếu đối ứng theo cửa sổ thời gian

Một kiểu khác là ghép **hai luồng sự kiện**, ví dụ `OrderPlaced` và `PaymentConfirmed`. Không có bảng dimension chứa trạng thái đầy đủ. Đối ứng có thể tới trước hoặc sau:

~~~text
OrderPlaced  O-01 eventTime=09:02, arrival=09:03
Payment     O-01 eventTime=09:04, arrival=09:08

Payment     O-02 eventTime=09:10, arrival=09:11
OrderPlaced O-02 eventTime=09:09, arrival=09:15
~~~

Nếu hợp đồng ghép theo orderId và cho phép payment xảy ra trong vòng **10 phút sau khi đặt đơn**, cả O-01 và O-02 có thể ghép thành công dù **thứ tự nhận** đảo nhau.

Điều kiện ghép có thể là:

\[
payment.orderId = order.orderId
\]

và

\[
0 \leq payment.eventTime - order.eventTime \leq 10\ \text{phút}.
\]

Phạm vi thời gian là **điều kiện nghiệp vụ**, không đồng nhất với số phút cho phép dữ liệu tới muộn. Một payment có eventTime 09:04 nhưng arrival 10:00 vẫn có thể thuộc cửa sổ nghiệp vụ, song việc có được xử lý hay không còn phụ thuộc allowed lateness và retention của pipeline.

### Cần state từ cả hai phía

Để ghép bất kể phía nào đến trước, processor có thể giữ:

~~~text
ordersById:  orderId -> các OrderPlaced còn chờ ghép
paymentsById: orderId -> các PaymentConfirmed còn chờ ghép

on OrderPlaced:
    tìm payment chờ có thời gian phù hợp
    nếu không thấy, lưu order đang chờ

on PaymentConfirmed:
    tìm order chờ có thời gian phù hợp
    nếu không thấy, lưu payment đang chờ
~~~

Với khóa có nhiều order/payment hợp lệ, phải định nghĩa cardinality (1–1, 1–n, n–n), khóa transaction và quy tắc chọn match. Không thể tùy tiện lấy bản tới đầu tiên.

### Outer join và unmatched đầu ra

Một `LEFT OUTER JOIN` trên luồng có thể phát kết quả `order + null payment` khi tin rằng không còn payment phù hợp tới đúng hạn. Nếu sau đó vẫn cho phép late payment, engine có thể phát **bản sửa/retraction** hoặc một kết quả mới theo policy. Có engine chỉ công bố unmatched khi watermark/giới hạn thời gian xác nhận cửa sổ đã khép; có engine có kiểu phát sớm rồi cập nhật. Phải hiểu rõ semantics của runtime và sink thay vì suy đoán.

## 13. Đến muộn, sai thứ tự và duplicate là ba trục độc lập

Một fact có thể:

- Đến **muộn so với eventTime**, nhưng chưa hề được xử lý.
- Đến **sai thứ tự so với các phiên bản cùng thực thể**, nhưng vẫn là một event mới.
- Đến **trùng**, nghĩa là cùng event logic được gửi lại.

Ba tình huống cần ba loại kiểm tra:

| Khía cạnh | Khóa/công cụ | Câu hỏi |
| --- | --- | --- |
| Dedup | eventId hoặc operationId trong phạm vi duy nhất | Sự kiện logic này đã được xử lý chưa? |
| Thứ tự/version | entityId + version/sequence | Bản thay đổi nào áp dụng trước/sau? |
| Timeliness | eventTime, watermark, allowed lateness | Sự kiện còn thuộc phạm vi xử lý/correction không? |
| Ghép đối ứng | join key + effective time/window | Có bản đối ứng phù hợp về danh tính và thời gian không? |

Một bản gửi lại F02 đến sau không được làm tăng tiền hay số fact. Một dimension v1 đến sau v2 vẫn cần được ghi vào lịch sử để phục vụ fact quá khứ. Một dimension v3 đến sau fact F03 có thể là **correction hợp lệ** chứ không phải bản trùng.

Không dùng `processingTime` hoặc thứ tự nhận thay cho version/effective time đáng tin nếu nghiệp vụ yêu cầu lịch sử chính xác.

## 14. CDC, patch, delete và nguồn lịch sử không đầy đủ

Một bảng tham chiếu có thể được cập nhật bằng CDC. Payload có nhiều dạng:

| Dạng | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Full after-image | Product P1 category=PROMO ở version 3 | Có đủ trường để dựng state không? |
| Partial patch | Chỉ đổi category | Phải giữ trường cũ theo đúng semantics patch |
| Delta | Tăng một giá trị thêm 2 | Phải áp đúng thứ tự, không chỉ lấy bản mới nhất |
| Delete/tombstone | Xóa P1 tại version 4 | Phải biết hiệu lực xóa và chặn hồi sinh dữ liệu cũ |
| Correction hồi tố | validFrom được sửa về 09:11 | Phải re-evaluate fact lịch sử liên quan |

**Coi mọi thông điệp là một full after-image** có thể làm mất các trường không được gửi trong patch. **Coi mọi event version thấp là bản trùng** có thể làm mất lịch sử cần cho temporal join.

Nếu dimension bị DELETE có hiệu lực từ 09:20:

- Fact P1 lúc 09:12 vẫn có thể ghép PROMO theo lịch sử.
- Fact P1 lúc 09:25 có thể không còn một dimension đang hiệu lực.
- Hệ thống cần một biểu diễn tombstone/khoảng `validTo` phù hợp để tránh dùng vô hạn bản PROMO cũ.
- Nếu sau này có UPSERT version cũ đến muộn, không được làm P1 sống lại ngoài hợp đồng.

Nếu nguồn chỉ lưu **bản hiện tại** và không giữ lịch sử, không thể khẳng định rằng một temporal join theo quá khứ chính xác. Cần dữ liệu lịch sử, snapshot/correction hoặc sửa lại yêu cầu báo cáo.

## 15. Chọn thời hạn chờ, TTL và xử lý quá tải

Không phải mọi pending fact đều có thể được giữ mãi. Chi phí bộ nhớ thường tăng theo **lưu lượng fact chưa ghép × thời gian giữ**.

Ví dụ:

- 100.000 fact/giờ có thể chưa ghép ngay.
- Thời hạn giữ pending 12 giờ.
- Trong tình huống xấu, state có thể chứa tới xấp xỉ **1,2 triệu fact đang chờ**, chưa kể dimension history, dedup state và metadata.

Đây là phép ước lượng tải, không phải dự báo chắc chắn. Cần đo tỷ lệ unmatched thật, độ trễ nguồn tham chiếu, phân phối hot key và kích thước payload.

### Các phương án kiểm soát tài nguyên

| Biện pháp | Tác dụng | Điều kiện |
| --- | --- | --- |
| Buffer có giới hạn | Chặn RAM tăng vô hạn | Có side output/retry khi đầy |
| TTL theo hợp đồng | Loại state quá thời gian hỗ trợ | Không gán NOT_FOUND sai nghĩa |
| Backpressure | Giảm nhịp đọc khi downstream quá tải | Theo dõi lag và timeout |
| State store bền vững | Khôi phục pending sau crash | Checkpoint/compaction/TTL đúng |
| Index theo productId và khoảng thời gian | Chỉ cập nhật fact bị ảnh hưởng khi dimension đến | Cần kiểm soát state size |
| Batch backfill | Xử lý các fact bị bỏ lỡ khi reference đến | Có source snapshot và khóa idempotent |
| Retry API có backoff | Chịu lỗi tạm thời của lookup | Có giới hạn, circuit breaker và quota |
| Circuit breaker/side output | Tránh làm sập pipeline do nguồn phụ | Theo dõi backlog và phục hồi |

**Một nhánh chậm cũng có thể gây nghẽn toàn hệ thống.** Nếu `PENDING` hoặc quarantine không ghi được, không nên chỉ nhìn throughput của nhánh MATCHED mà tuyên bố pipeline đã xử lý toàn bộ dữ liệu.

## 16. Phân tán: Chọn partition theo khóa và quản lý revision

Với xử lý phân tán, mỗi worker có thể thấy một phần fact và dimension. Nếu một bản tham chiếu đến worker A nhưng fact tương ứng nằm ở worker B, join có thể mãi pending nếu không có **chuyển tiếp hoặc state chia sẻ** thích hợp.

Các lựa chọn:

- **Repartition theo join key:** Đưa fact và dimension của cùng `(tenantId, productId)` về nơi xử lý nhất quán.
- **Broadcast dimension:** Phù hợp khi dimension đủ nhỏ và có cơ chế version/snapshot nhất quán ở mọi worker.
- **Tra cứu dimension từ external store:** Tránh lưu cả dimension tại worker, nhưng phải xét latency, cache staleness và availability.
- **Temporal index/state store phân tán:** Phục vụ truy vấn version tại eventTime, cần checkpoint và quy trình cập nhật hồi tố.
- **Tách pending queue keyed:** Kể cả khi dimension đến sai thứ tự, có thể tìm lại đúng các fact đang chờ theo productId.

### Trường hợp nhiều worker dùng snapshot khác nhau

Worker A nhìn P1 v2, worker B đã nhận v3. Cùng fact F03 có thể được ghép khác nhau trong một khoảng thời gian. Nếu kết quả được publish như **final**, đó là lỗi nhất quán.

Giải pháp có thể là pin **reference snapshot/version** cho một batch, dùng watermark/epoch đồng bộ hoặc ghi revision cho kết quả streaming. Thiết kế phải chỉ ra liệu kết quả là **as-known-now provisional** hay **as-of-reference-version final**.

### Crash giữa ghi kết quả và xác nhận offset

Nếu worker đã ghi F03 category NEW rồi crash, khi khởi động lại có thể gửi lại sự kiện. Nếu không có idempotent key, sink nhận hai dòng. Nếu sau đó dimension v3 đến, sinh thêm PROMO mà không rút NEW, tổng theo category sai.

Một giao thức đầu ra có thể dùng khóa:

~~~text
(enriched_fact_eventId, ruleVersion, referenceSnapshotVersion)
~~~

hoặc dùng `eventId` làm khóa logic của **current enriched view** và tăng `revision` mỗi khi nội dung thay đổi. Mục tiêu là mỗi thay đổi được áp đúng một lần, và bản mới thay thế được bản cũ khi cần.

**Exactly-once effect** là cam kết kết hợp nguồn, state, checkpoint/offset và sink. Chỉ có phép join đúng trong RAM không đủ để bảo đảm kết quả sau restart.

## 17. Phân loại lỗi và theo dõi số liệu

Một pipeline làm giàu có thể cần các nhánh:

| Nhánh | Khi nào xuất hiện | Được cộng vào tổng enriched đã chốt? |
| --- | --- | --- |
| MATCHED | Đúng một dimension có hiệu lực | Có, theo hợp đồng |
| PENDING_REFERENCE | Khóa hợp lệ nhưng chưa tìm thấy lịch sử phù hợp | Chưa; giữ để đối soát |
| UNMATCHED_FINAL | Đã xác minh không có đối ứng trong phạm vi | Tùy chính sách: unknown bucket hoặc loại có reason |
| EXPIRED_WITHOUT_PROOF | Hết hạn chờ nhưng thiếu bằng chứng | Không gọi là NOT_FOUND; cần xử lý riêng |
| INVALID_FACT | Thiếu khóa, amount/time không hợp lệ | Không |
| REFERENCE_CONFLICT | Nhiều dimension mâu thuẫn cho cùng khóa/thời điểm | Không publish như đã ghép đúng |
| DUPLICATE_REPLAY | Fact/dimension được gửi lại y hệt | Không tăng logical count |
| CORRECTED | Enrichment trước đây bị sửa theo version mới | Update/retract theo revision |

Ví dụ metrics có nhãn hữu hạn:

~~~text
join_facts_received_total
join_unique_facts_total
join_pending_current
join_matched_current
join_unmatched_final_total
join_reference_conflicts_total
join_corrections_total
join_delivery_retries_total
join_pending_age_seconds
join_reference_lag_seconds
join_checkpoint_failures_total
~~~

**Tách counter với gauge:** Một fact chuyển từ PENDING sang MATCHED không làm tổng số fact nhận tăng thêm; gauge `join_pending_current` giảm và `join_matched_current` tăng. Counter `join_corrections_total` có thể tăng do revision, nhưng không được dùng counter đó để tính số giao dịch logic.

Tránh nhãn metric chứa `eventId`, `productId` có cardinality rất cao hoặc payload lỗi. Dữ liệu chi tiết theo event nên nằm trong log/quarantine có quyền truy cập và retention riêng.

### Cảnh báo chất lượng

Chỉ số cần theo dõi:

1. Tỷ lệ pending theo tuổi: chưa ghép sau 1 phút, 10 phút, 1 giờ.
2. Tỷ lệ `UNMATCHED_FINAL` theo source/schema/ruleVersion.
3. Mức độ trễ của dimension update so với fact, không chỉ ingest lag.
4. Số correction/retraction của kết quả đã phát.
5. Số join fan-out bất thường khi một fact khớp hơn một dimension.
6. Kích thước pending state và tình trạng backpressure.
7. Tình trạng checkpoint, replay, duplicate event và sink delivery.

Một tỷ lệ MATCHED cao không chứng minh mọi thứ đúng nếu pipeline đang **lọc mất fact chưa ghép** trước khi tính mẫu số.

## 18. Kiểm chứng bằng bất biến của hai phía

### 18.1. Bảo toàn fact

Trên fixture, có 5 thông điệp fact đến nơi xử lý, trong đó 1 bản replay. Số fact logic duy nhất là 4:

\[
N_{\mathrm{factMessages}}=N_{\mathrm{uniqueFacts}}+N_{\mathrm{replay}}
=4+1=5.
\]

Nếu mọi unique fact có đúng một trạng thái hiện hành:

\[
N_{\mathrm{uniqueFacts}}
=
N_{\mathrm{matched}}
+
N_{\mathrm{pending}}
+
N_{\mathrm{unmatchedFinal}}
+
N_{\mathrm{otherTerminal}}.
\]

Trong demo trước khi đóng snapshot: **4 = 3 + 1 + 0 + 0**. Sau khi có bằng chứng hoàn tất: **4 = 3 + 0 + 1 + 0**.

### 18.2. Bảo toàn tiền và không nhân bản do JOIN

Fact logic có tổng tiền **240.00 USD**. Tổng matched là **200.00 USD**, trong đó 120.00 OLD, 50.00 B, 30.00 PROMO. Pending hoặc final unmatched có số tiền **40.00 USD**.

\[
240{,}00 = 120{,}00 + 50{,}00 + 30{,}00 + 40{,}00.
\]

Không cộng 40.00 vào category nào nếu chưa có chính sách unknown bucket; đồng thời **không xóa 40.00 khỏi đối soát tổng fact**.

Khi F03 chuyển NEW → PROMO, tổng matched vẫn 200.00. Nếu tổng matched tăng lên 230.00, hệ thống có thể đã **cộng kết quả mới mà không rút kết quả cũ**.

### 18.3. Kiểm thử các trường hợp điển hình

| Kiểm thử | Đầu vào/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Fact tới trước dimension | F01 trước P1 v1 | PENDING rồi MATCHED OLD |
| Future-effective dimension | Chỉ P1 v2 09:10, F01 09:05 | Không ghép NEW |
| Version đảo thứ tự | P1 v2 tới trước v1 | Lookup lịch sử vẫn đúng |
| Dimension hồi tố | P1 v3 validFrom 09:11 tới sau F03 | NEW → PROMO, aggregate có retraction |
| Dimension không có trong snapshot | F04/P3 | PENDING; chỉ final khi có completeness proof |
| Fact replay | F02 gửi lại y hệt | Chỉ một fact logic |
| EventId trùng payload khác | F02 cùng ID, amount khác | Báo conflict |
| Cùng productId khác tenant | P1 ở T1/T2 | Không join chéo tenant |
| Hai dimension cùng validFrom | P1 có category mâu thuẫn | REFERENCE_CONFLICT, không nhân fact |
| Fact ở ranh giới validFrom | F03 tại đúng 09:11 | Chọn bản bắt đầu tại 09:11 |
| Delete dimension | P1 bị xóa hiệu lực 09:20 | Fact 09:12 vẫn có lịch sử; fact 09:25 theo delete policy |
| Reference API timeout | Lookup không phản hồi | RETRY/UNAVAILABLE, không NOT_FOUND |
| TTL pending hết | Chưa xác minh đầy đủ | EXPIRED_WITHOUT_PROOF, side output |
| Snapshot thiếu lịch sử | Chỉ bảng danh mục hiện tại | Không tuyên bố as-of join lịch sử chính xác |
| Stream–stream đến ngược thứ tự | Payment tới trước OrderPlaced | Có state hai phía và ghép theo window |
| Late after outer result | Payment tới sau khi phát null | Correction/reopen theo policy |
| Restart sau ghi sink | Fact/revision gửi lại | Idempotent, không nhân số tiền |
| Phân tán nhiều worker | Repartition theo key | Kết quả giống một worker trên cùng snapshot/cutoff |
| Nhánh pending chậm | Queue/backpressure | Không mất fact, lag và lỗi được đo |

### 18.4. Kiểm tra tính xác định theo thứ tự

Hoán vị thứ tự **nhận** các product versions P1 v1, v2 và v3 trong fixture. Khi đã nhận đủ lịch sử và chưa áp rule chốt sai, kết quả cuối phải vẫn là:

~~~text
F01 -> OLD
F02 -> B
F03 -> PROMO
F04 -> UNMATCHED_FINAL (nếu đã chứng minh không có đối ứng)
matchedTotal = 200.00 USD
totalUniqueFacts = 4
~~~

Bài test này chứng minh **đầu ra cuối không phụ thuộc thứ tự nhận** khi version và validFrom đáng tin. Nó không có nghĩa mọi snapshot trung gian đều giống nhau: trước khi nhận v3, F03 có thể tạm là NEW.

## 19. Bài thực hành từ batch đến streaming có phục hồi

### Bài 1 — Phân biệt thiếu và chậm

Với bảng thời gian ở phần 2, liệt kê trạng thái của F01, F02, F03 và F04 sau mỗi thông điệp. Chỉ ra trường hợp nào **chưa có đối ứng**, trường hợp nào **có đối ứng nhưng chưa hiệu lực**, và trường hợp nào **đã ghép rồi phải sửa**.

**Đạt khi:** Không gán F01 vào NEW ở 09:08, không kết luận P3 NOT_FOUND khi chưa có tín hiệu hoàn tất.

### Bài 2 — Chọn đúng kiểu join

Tạo báo cáo cần bảo toàn toàn bộ fact thanh toán, kể cả chưa có danh mục. So kết quả INNER JOIN, LEFT JOIN và LEFT ANTI JOIN trên snapshot chỉ có P1 v2 và P2 v1.

**Đạt khi:** Chỉ ra fact nào bị mất ở INNER JOIN và giải thích vì sao left-unmatched chưa phải final missing.

### Bài 3 — Cài temporal join bằng Java

Chạy ví dụ Java 17 ở phần 8. Thêm một fact P1 lúc 09:10:30 và một dimension v4 validFrom 09:12:30. Đổi thứ tự nạp các bản dimension và kiểm tra `floorEntry`.

**Đạt khi:** Cùng lịch sử cuối cho cùng kết quả as-of, các revision được ghi rõ, không cộng lại fact trùng.

### Bài 4 — SQL/SCD Type 2

Tạo bảng ProductHistory có validFrom và validTo, bảo đảm khoảng hiệu lực không chồng lấn. Viết LEFT temporal join giữ fact unmatched. Cố tình tạo hai dimension trùng validFrom rồi kiểm tra số dòng sau join.

**Đạt khi:** Một fact khớp tối đa một dimension; xung đột không bị che bằng LIMIT 1.

### Bài 5 — Stream–stream join hai phía

Mô phỏng OrderPlaced/PaymentConfirmed trong cửa sổ nghiệp vụ 10 phút; đảo thứ tự arrival của hai luồng và thêm event đến muộn sau watermark. Thiết kế pending queues và finality policy.

**Đạt khi:** Có quy tắc rõ để lưu hai phía, chốt unmatched, phát correction hoặc đưa side output.

### Bài 6 — Retraction và upsert

Tính tổng theo category trước và sau khi P1 v3 tới. Phát dòng `-30.00 NEW` và `+30.00 PROMO`, hoặc công bố toàn trạng thái với revision mới.

**Đạt khi:** Tổng matched không đổi ở 200.00 USD và category NEW không còn giữ sai 30.00.

### Bài 7 — Phân tán, TTL và restart

Partition theo productId, thêm nhiều pending facts, gây chậm dimension stream và làm worker crash sau khi ghi sink nhưng trước khi xác nhận offset. Kiểm chứng state checkpoint, dedup, pending TTL và idempotent sink.

**Đạt khi:** Sau khôi phục, mỗi fact logic có đúng một trạng thái hiện hành; không mất fact vì pending hết hạn và không nhân tổng khi replay.

## 20. Checklist trước khi triển khai join làm giàu dữ liệu

- [ ] Xác định fact và dimension, khóa join, phạm vi tenant và cardinality.
- [ ] Phân biệt join tại thời điểm hiện tại với temporal/as-of join.
- [ ] Có hợp đồng về eventTime, validFrom/validTo, version và thứ tự nguồn.
- [ ] Không lấy version vừa tới hoặc version cao nhất để ghép mọi thời điểm lịch sử.
- [ ] Có trạng thái PENDING, MATCHED, UNMATCHED_FINAL và lý do lỗi riêng.
- [ ] Không suy ra NOT_FOUND chỉ từ timeout, TTL hay lookup trả null.
- [ ] Kiểm tra schema, khóa chuẩn hóa và reference conflict trước JOIN.
- [ ] Có chính sách khi dimension chỉ hiệu lực trong tương lai hoặc bị xóa.
- [ ] Có tín hiệu nguồn tham chiếu hoàn tất hoặc định nghĩa phạm vi finality rõ ràng.
- [ ] Nếu xuất provisional, sink/consumer hỗ trợ revision hoặc retraction.
- [ ] Giữ fact chưa ghép đủ để đối soát, không âm thầm làm rơi khỏi metric.
- [ ] Fact replay và dimension replay được dedup theo khóa/phạm vi thích hợp.
- [ ] Batch có snapshot/cutoff và khả năng rebuild khi tham chiếu sửa lịch sử.
- [ ] Streaming có state, watermark, allowed lateness và TTL theo hợp đồng.
- [ ] Stream–stream join giữ được đối ứng đến trước ở cả hai phía khi cần.
- [ ] Phân tán có partition/broadcast/reference store nhất quán theo khóa.
- [ ] Pending và quarantine có backpressure, giới hạn bộ nhớ và side output.
- [ ] Checkpoint/offset và sink phối hợp để retry không tạo nhiều kết quả logic.
- [ ] Theo dõi pending age, matched rate, corrections, fan-out, lag và lỗi sink.
- [ ] Bộ test có sai thứ tự, đến muộn, thiếu thật, xung đột, delete và restart.

**Điểm cốt lõi:** Trong phép ghép và làm giàu dữ liệu, **chưa tìm thấy đối ứng** là một **trạng thái cần quản lý**, không phải luôn là lỗi và cũng không phải luôn là kết luận cuối cùng. Chọn đúng khóa, temporal semantics, phạm vi chờ và chính sách correction giúp pipeline DATA_PROCESSING giữ được dữ liệu khi fact hoặc dimension đến thiếu, đến muộn hoặc sai thứ tự. Java Collections/Stream API có thể minh họa phép tra cứu và tính lại; khi triển khai batch, streaming hoặc phân tán, còn phải bổ sung state bền vững, watermark, backpressure, checkpoint, sink idempotent và các bất biến đối soát để kết quả **đúng, đầy đủ và kiểm chứng được**.
