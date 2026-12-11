# Điều kiện kết thúc, trang rỗng và giới hạn tổng số trang

Một hệ thống tích hợp cần tải toàn bộ đơn hàng từ API đối tác. Request đầu trả 100 đơn, request thứ hai trả **danh sách rỗng**, nhưng response vẫn có `hasNext: true` và `nextCursor`. Nếu client dừng ngay ở trang rỗng, báo cáo sẽ thiếu dữ liệu. Ngược lại, nếu client chỉ đợi đến khi có trang rỗng mà server cứ trả **cùng một cursor**, vòng lặp có thể gọi HTTP vô hạn, làm cạn connection pool và quota.

Bài thuộc chương **Phân trang và tổng hợp** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, gắn với mục tiêu thiết kế HTTP client tin cậy trên **Java 21**, **JDK HttpClient**, **Spring Framework 6.1/Spring Boot 3.3 RestClient** và **Spring WebClient/Reactor Netty**. Trọng tâm là **khi nào thực sự hết dữ liệu, khi nào trang rỗng vẫn hợp lệ, khi nào phải dừng do guard**, cách báo kết quả hoàn chỉnh/không hoàn chỉnh, và xử lý retry, timeout, response errors, connection pooling, giới hạn bộ nhớ và kiểm thử mạng bất thường.

**Nguyên tắc:** Trang rỗng không mặc nhiên là trang cuối. Trang ngắn hơn page size không mặc nhiên là trang cuối. Chạm `maxPages` không chứng minh đã đọc hết dữ liệu. Chỉ điều kiện dừng theo **hợp đồng phân trang** mới chứng minh EOF; các guard khác chỉ bảo đảm không chạy quá giới hạn.

## 1. Ba câu hỏi phải trả lời trước khi viết vòng lặp

1. **Dấu hiệu còn trang tiếp theo là gì?** `hasNext`, `nextCursor`, `Link: rel="next"`, `totalPages`, `nextOffset` hay một quy tắc dựa trên item count được API cam kết?
2. **Trang rỗng có nghĩa gì?** Trang cuối, trang hợp lệ bị lọc hết records, shard không có item hay metadata không nhất quán?
3. **Điều kiện bảo vệ là gì?** Giới hạn số trang, tổng items, bytes, operation deadline, cursor cycle, số lần retry và cancellation?

### 1.1. Kết thúc tự nhiên khác dừng bởi guard

| Kết thúc | Bằng chứng | Trạng thái báo về |
|---|---|---|
| **COMPLETE** | API contract chứng minh không có trang tiếp | Dữ liệu đầy đủ trong phạm vi snapshot/contract |
| **PAGE_LIMIT** | Đã xử lý số trang tối đa mà vẫn có next | Không hoàn chỉnh |
| **ITEM_LIMIT** | Thêm items sẽ vượt budget | Không hoàn chỉnh |
| **DEADLINE** | Hết thời gian tổng | Không hoàn chỉnh |
| **CURSOR_CYCLE** | Next token trùng current hoặc token từng gặp | Protocol error, không hoàn chỉnh |
| **HTTP_FAILURE** | 429/503/timeout/retry exhausted | Không hoàn chỉnh |
| **CANCELLED** | Caller dừng job | Không hoàn chỉnh |
| **CONTRACT_ERROR** | Metadata thiếu hoặc mâu thuẫn | Không thể kết luận EOF |

Nếu `maxPages=10`, trang thứ 10 vẫn trả `hasNext=true`, **không** được ghi `complete=true`. Hoặc ném typed exception, hoặc trả partial result có `complete=false` và stop reason rõ; không âm thầm trả List như thể đầy đủ.

### 1.2. Số item trong một page có thể khác size được yêu cầu

Một page có thể trả 0, 1, 50 hoặc 100 items dù request `size=100` vì:

- API đặt max page size thấp hơn.
- Bộ lọc quyền truy cập áp sau phân trang.
- Shard/partition hiện không có item.
- Data mutation giữa requests.
- API dùng cursor và next token, không đảm bảo lấp đầy page.
- Server cố tình trả partial page để kiểm soát tải.

**Không suy đoán EOF từ số item nếu contract không bảo đảm.**

## 2. Các mô hình phân trang và điều kiện dừng đúng

| Phương thức | Request | Tín hiệu kết thúc ưu tiên | Bẫy |
|---|---|---|---|
| Page number + totalPages | `?page=0&size=100` | Trang hiện tại là trang cuối theo metadata | Sai 0/1-based, totalPages thay đổi |
| Page number + hasNext | `?page=1&size=100` | `hasNext=false` | Dừng nhầm vì empty/short page |
| Offset + limit | `?offset=100&limit=100` | Next offset / hasMore / totalCount theo contract | Insert/delete làm skip/duplicate |
| Opaque cursor | `?cursor=opaque-token` | Không còn valid cursor hoặc `hasMore=false` | Token trùng/cycle/hết hạn |
| Keyset | `?afterId=id-42` | Không còn next key theo contract | Sort key không duy nhất |
| Link header | `Link: <...>; rel="next"` | Không còn link next theo contract | Link cycle, SSRF, redirect |
| Short page | `?page=N&size=100` | `items.size()<100` **chỉ nếu được cam kết** | Filter/size cap làm short page giữa chừng |
| Empty page | `?offset=N` | `items=[]` **chỉ nếu được cam kết** | Empty nonterminal bị hiểu là EOF |

Một API có thể kết hợp nhiều tín hiệu: `totalPages`, `hasNext`, `nextCursor`. Khi chúng không nhất quán, **không tự chọn tín hiệu tiện nhất** để kết thúc; phải định nghĩa thứ tự ưu tiên theo tài liệu đối tác và báo protocol anomaly nếu contract đòi hỏi chúng khớp nhau.

## 3. Trang rỗng không nhất thiết là trang cuối

### 3.1. Trang rỗng nhưng còn next

```json
{
  "items": [],
  "page": 2,
  "pageSize": 100,
  "totalPages": 5,
  "hasNext": true
}
```

Nếu API xác nhận totalPages/hasNext là điều hướng hợp lệ, client xử lý trang 2 (không có item) rồi **tiếp tục trang 3** nếu còn budget.

Cursor API:

```json
{
  "items": [],
  "nextCursor": "c-103",
  "hasMore": true
}
```

Đây có thể là bước đi qua một shard hoặc filtering window rỗng. Cursor mới là bằng chứng tiến triển của navigation; `itemCount=0` không đủ để dừng.

### 3.2. Trang có item nhưng đã là trang cuối

```json
{
  "items": [{"id":"o-91"},{"id":"o-92"}],
  "nextCursor": null,
  "hasMore": false
}
```

Client phải **đưa hai item vào kết quả rồi hoàn tất**. Không cần gọi thêm một trang rỗng chỉ vì mã mẫu quen lối offset.

### 3.3. Bảng quyết định metadata

| Items | hasMore | nextCursor | Diễn giải với contract đòi nhất quán |
|---:|---|---|---|
| 20 | false | null | Trang cuối, xử lý 20 items |
| 0 | false | null | Trang cuối rỗng |
| 0 | true | token mới | Tiếp tục |
| 50 | true | token mới | Tiếp tục dù short page |
| 0 | true | null | Metadata lỗi hoặc thiếu |
| 20 | false | token mới | Mâu thuẫn nếu contract đòi null tại EOF |
| 20 | true | token hiện tại | Non-progress |
| 20 | true | token từng dùng | Cycle |

**Lưu ý:** Bảng dùng contract minh họa có cả `hasMore` và `nextCursor`. API thật có thể chỉ có một trường; có API trả next token dù flag false. Khi đó tuân theo hợp đồng thực tế, không áp bảng mù quáng.

### 3.4. Thiếu metadata không phải false

```json
{
  "items": [{"id":"o-12"}]
}
```

Nếu `hasMore` là trường bắt buộc, không được deserialize thiếu trường rồi coi primitive `boolean` mặc định false thành EOF. Dùng kiểu nullable/validation để phân biệt **false thật** và **missing**. Nếu API không có hasMore, phải xác định tín hiệu khác được cam kết.

### 3.5. Những dạng trang rỗng

| Dạng | Dấu hiệu | Xử lý |
|---|---|---|
| Empty terminal | `items=[]` và xác nhận EOF | COMPLETE |
| Empty nonterminal | `items=[]`, next hợp lệ | CONTINUE |
| Empty dataset | Initial page rỗng, totalPages=0 | COMPLETE theo contract |
| Filtered empty | Items không thỏa quyền/filter | CONTINUE nếu next tồn tại |
| Shard empty | Partition không chứa dữ liệu | Theo next/snapshot |
| Unexpected empty | Contract cấm empty nonterminal | Contract error |
| HTTP error bị chuyển thành empty | `503` bị catch rồi trả `List.of()` | **Sai**; giữ HTTP error |

## 4. Điều kiện kết thúc cho từng API

### 4.1. Page index bắt đầu từ 0

Với `totalPages=3` nghĩa là **số trang**, không phải index trang cuối:

```text
pageIndex 0 → 1 → 2 → EOF
totalPages=3, last pageIndex=2
```

Sau khi xử lý trang hiện tại:

\[
\text{isLast} \iff \text{pageIndex} + 1 \geq \text{totalPages}
\]

Kiểm tra response `pageIndex` đúng với requested index, `totalPages>=0` và tính nhất quán. Nếu `totalPages=0`, contract phải xác định cách trả empty dataset; không phát vô số requests để tìm trang cuối.

### 4.2. Page number bắt đầu từ 1

Với request `page=1` là trang đầu và `totalPages=3`:

```text
pageNumber 1 → 2 → 3 → EOF
```

Sau khi xử lý trang hiện tại, dừng khi `pageNumber>=totalPages`, với special-case empty dataset theo contract. Không tự chuyển code 0-based sang 1-based mà không sửa request đầu và stop predicate.

### 4.3. Cursor-based pagination

```json
{
  "data": [{"id":"o-20"},{"id":"o-21"}],
  "hasMore": true,
  "nextCursor": "eyJhZnRlciI6Im8tMjEifQ"
}
```

Token là **opaque**: không tự parse/chỉnh sửa/decode trừ khi đối tác quy định. Theo hợp đồng ví dụ:

- `hasMore=false` và next null → EOF.
- `hasMore=true` và next token mới hợp lệ → continue, kể cả `data=[]`.
- `hasMore=true` nhưng next thiếu/blank → contract error.
- Next bằng current/seen token → abort cycle.
- Cursor expired / HTTP 400/410 → lỗi riêng, không gọi là EOF.

### 4.4. Link rel=next

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: <https://api.partner.example/v1/orders?cursor=c2>; rel="next"
```

Khi API cam kết không có `rel=next` là hết, đó là stop predicate. Parse theo HTTP Link semantics (RFC 8288), không tách header một cách ngây thơ, vì một response có thể có nhiều link values và quoted parameters.

**Next URL là dữ liệu không tin cậy**: chỉ chấp nhận HTTPS origin/port/path allowlist, chống SSRF, redirects và rò Authorization/Cookie tới host lạ. Nếu link trùng URL đã request thì abort cycle.

### 4.5. Chỉ có short/empty page

Một số legacy API không có metadata. Ví dụ mỗi trang trước trang cuối **được cam kết đầy đủ** 100 items:

```text
page 0 = 100
page 1 = 100
page 2 = 37  → EOF theo contract này
```

Chỉ trường hợp có lời cam kết như vậy mới được dừng khi `items.size()<pageSize`. Nếu server filter sau khi chia trang, trả ít items hơn requested size hay eventual consistency, điều kiện này có thể làm mất dữ liệu.

Với API chỉ cam kết “trang rỗng = hết”, loop có thể dừng ở trang rỗng, **nhưng vẫn áp maxPages/deadline** và xử lý các HTTP errors riêng.

## 5. Không nuốt HTTP error thành empty page

Sai:

```java
try {
    return fetchPage(page);
} catch (Exception ignored) {
    return List.of(); // Sai: tạo EOF giả khi mạng/API thất bại.
}
```

Một trang nhận HTTP 429, 503, timeout, TLS failure, decode error hoặc response sai schema **không phải một trang có items=[]**. Phân loại lỗi, retry có giới hạn khi an toàn hoặc dừng với lỗi có cấu trúc.

### 5.1. Trang rỗng liên tiếp

Giả sử API cho phép:

```text
page 10: items=[] next=11
page 11: items=[] next=12
page 12: items=[] next=13
...
```

Có thể đặt `maxConsecutiveEmptyPages` để phát hiện chuỗi bất thường, nhưng khi chạm guard phải báo **EMPTY_STREAK_ABORT**, không phải COMPLETE. Với API vốn có nhiều trang rỗng hợp lệ, guard này có thể gây false positives; maxPages/deadline là giới hạn an toàn tổng quát hơn.

### 5.2. Không dựa riêng vào số items để phát hiện tiến triển

Cursor có thể thay đổi qua nhiều pages rỗng và đó là một tiến triển điều hướng hợp lệ. Ngược lại, server có thể trả **100 items giống hệt** mỗi lần và nextCursor vẫn thay đổi; muốn chẩn đoán chất lượng còn cần kiểm record IDs/snapshot, nhưng item duplication không tự chứng minh loop vô hạn. Đừng từ chối các records lặp hợp lệ nếu contract cho phép repeated events; theo dõi cycle token và các guards trước.

## 6. Giới hạn tổng số trang là guardrail, không phải EOF

Vòng lặp phân trang phải có ngân sách hữu hạn. Nếu chạm giới hạn mà metadata vẫn nói còn dữ liệu, **không được trả List như thể quét hoàn tất**.

| Guard | Bảo vệ khỏi | Khi chưa có EOF |
|---|---|---|
| `maxPages` | Vòng lặp vô hạn, request amplification | PAGE_LIMIT, không hoàn chỉnh |
| `maxItems` | Aggregate quá lớn, heap pressure | ITEM_LIMIT |
| `maxBytes` | Body/decoded data quá lớn | BYTE_LIMIT |
| `deadline` | Tổng operation vượt thời gian | DEADLINE/cancellation |
| `maxAttemptsPerPage` | Retry storm trên một trang | RETRY_BUDGET |
| `maxConsecutiveEmptyPages` | Chuỗi trang rỗng dị thường | EMPTY_STREAK, không phải EOF |
| `maxCursorLength` | Token độc hại, log/memory amplification | CONTRACT_ERROR |
| `maxInFlightPages` | Pool starvation/fan-out | Bounded concurrency |
| `maxPageSize` | Upstream không chịu page lớn | Validate theo contract |

**Bẫy off-by-one:** với `maxPages=10`, client được xử lý tối đa 10 trang. Nếu trang thứ 10 nói `hasMore=false` thì đó là **COMPLETE**. Nếu trang thứ 10 nói `hasMore=true`, **PAGE_LIMIT**. Không gọi trang 11 chỉ để “xem thử”.

### 6.1. Không âm thầm cắt dữ liệu

Mẫu sai:

```java
for (int page = 0; page < maxPages; page++) {
    all.addAll(fetch(page).items());
}
return all; // Không biết đã tới EOF chưa.
```

Model phù hợp nếu business cho phép partial:

```java
public enum StopReason {
    EOF, PAGE_LIMIT, ITEM_LIMIT, BYTE_LIMIT,
    DEADLINE, CURSOR_CYCLE, CONTRACT_ERROR,
    HTTP_FAILURE, CANCELLED
}

public record ScanResult<T>(
        java.util.List<T> items,
        int pagesFetched,
        boolean complete,
        StopReason reason,
        String checkpointReference) {}
```

Chỉ `reason=EOF` mới được `complete=true` theo contract. Nếu business yêu cầu “toàn bộ danh sách”, nên **ném typed exception** khi chạm guard, không trả partial list dễ bị hiểu nhầm. Checkpoint token/URL có thể nhạy cảm; lưu trong vault/job metadata bảo vệ, không log thô.

### 6.2. Chọn ngân sách theo quota và SLO

Giả sử cần lấy 50.000 items, yêu cầu page size 250. Số trang lý thuyết:

\[
P=\left\lceil\frac{50000}{250}\right\rceil=200
\]

Nhưng page size thực có thể nhỏ hơn, còn empty nonterminal pages có thể xuất hiện. Đặt `maxPages=200` không chứng minh sẽ lấy đủ 50.000 items. Cần tính quota, retry budget, deadline, kích thước item và dữ liệu mutation.

Không tạo sẵn hàng triệu tasks khi upstream báo `totalPages` rất lớn; luôn áp giới hạn an toàn và quyết định có partition work theo snapshot.

## 7. Chống cursor lặp, link vòng và không tiến triển

Ví dụ cycle:

```text
cursor=null -> next=A
cursor=A    -> next=B
cursor=B    -> next=A   (đã thấy)
```

Ví dụ self-loop:

```text
cursor=K -> next=K
```

Nếu chỉ kiểm next khác null, client có thể chạy mãi. Guard cần kiểm:

1. Token hợp lệ, không null/blank khi `hasMore=true`.
2. Độ dài/token encoding trong ngưỡng contract.
3. Next token khác token đang gửi.
4. Next token chưa xuất hiện trong các requests trước đó.
5. `maxPages` và deadline kể cả khi token mỗi lần đều mới.
6. Không decode/chỉnh sửa opaque cursor nếu API không yêu cầu.
7. Không log raw cursor hoặc credentials nằm trong query.
8. Cursor expired (HTTP 400/410 theo API) là lỗi, không tự gọi EOF.

### 7.1. Seen-token set cũng phải bounded

`HashSet<String>` các token đã dùng có bộ nhớ O(số pages), nhưng `maxPages` giới hạn số entry. Thêm max cursor length. Với stream chạy liên tục hàng tháng, cần checkpoint/window detection khác; không dùng một HashSet tăng vô hạn.

### 7.2. Link rel=next là dữ liệu không tin cậy

```http
Link: <https://api.partner.example/v1/orders?cursor=A>; rel="next"
```

Kiểm URL trùng/repeated link để phát hiện cycle. Nếu server trả next URL tới `http://169.254.169.254/latest/meta-data/`, phải từ chối: chỉ cho HTTPS host/port/path allowlist, kiểm redirects/DNS route và không forward Authorization/Cookie sang host ngoài phạm vi. Parse Link header theo RFC 8288, không split/regex ngây thơ.

## 8. Java 21: cursor paginator có EOF, cycle guard và budget

Giả sử hợp đồng mẫu của đối tác:

- Request đầu dùng cursor=null.
- Response có nonnull `items` list, `hasMore` boolean.
- `hasMore=false` đi với `nextCursor=null`.
- `hasMore=true` đi với một token mới nonblank.
- HTTP adapter đảm bảo status/body valid và per-page size bounded.

Đoạn Java sau chỉ trả **dữ liệu hoàn chỉnh hoặc ném lỗi**, không trả partial như thành công.

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class CursorPager {
    private CursorPager() {}

    public record Page<T>(
            List<T> items, String nextCursor, boolean hasMore) {
        public Page {
            items = List.copyOf(Objects.requireNonNull(items));
        }
    }

    public record Policy(
            int maxPages, int maxItems, Duration deadline) {
        public Policy {
            if (maxPages <= 0 || maxItems <= 0) {
                throw new IllegalArgumentException(
                        "Budgets must be positive");
            }
            Objects.requireNonNull(deadline);
            if (deadline.isNegative() || deadline.isZero()) {
                throw new IllegalArgumentException(
                        "Deadline must be positive");
            }
        }
    }

    @FunctionalInterface
    public interface Fetcher<T> {
        Page<T> fetch(
                String cursor, Duration remainingBudget)
                throws Exception;
    }

    public static <T> List<T> collect(
            Fetcher<T> fetch, Policy policy) throws Exception {

        long startedAt = System.nanoTime();
        long deadlineNanos = policy.deadline().toNanos();

        int pagesFetched = 0;
        String cursor = null;
        Set<String> requestedTokens = new HashSet<>();
        List<T> output = new ArrayList<>();

        while (true) {
            long elapsed = System.nanoTime() - startedAt;

            if (elapsed >= deadlineNanos) {
                throw new ScanException("DEADLINE");
            }
            if (pagesFetched >= policy.maxPages()) {
                throw new ScanException("PAGE_LIMIT");
            }
            if (cursor != null &&
                    !requestedTokens.add(cursor)) {
                throw new ScanException("CURSOR_CYCLE");
            }

            Duration remaining =
                    Duration.ofNanos(deadlineNanos - elapsed);

            Page<T> page = Objects.requireNonNull(
                    fetch.fetch(cursor, remaining));

            pagesFetched++;

            if (page.items().size()
                    > policy.maxItems() - output.size()) {
                throw new ScanException("ITEM_LIMIT");
            }
            output.addAll(page.items());

            if (!page.hasMore()) {
                if (page.nextCursor() != null) {
                    throw new ScanException(
                            "CONFLICTING_END_METADATA");
                }
                return List.copyOf(output); // Natural EOF.
            }

            String next = page.nextCursor();
            if (next == null || next.isBlank()
                    || next.length() > 4096) {
                throw new ScanException("INVALID_NEXT_CURSOR");
            }
            if (next.equals(cursor)
                    || requestedTokens.contains(next)) {
                throw new ScanException("CURSOR_CYCLE");
            }

            cursor = next;
        }
    }

    public static final class ScanException
            extends RuntimeException {
        public ScanException(String reason) {
            super(reason);
        }
    }
}
```

**Các điểm phải hiểu:**

- Empty page có next token hợp lệ vẫn **tiếp tục và tính là một trang đã fetch**.
- Trang cuối có items được cộng vào output trước khi trả.
- Nếu trang cuối chính là trang thứ `maxPages`, kết quả vẫn COMPLETE.
- Nếu trang thứ `maxPages` còn next, vòng kế tiếp dừng **trước khi gửi request thừa**.
- `maxItems` giới hạn số records trong output, **không giới hạn bytes hoặc chi phí memory của mỗi item**. HTTP adapter phải có max response bytes/per-page count.
- `remainingBudget` chỉ có ích nếu fetcher thực sự áp timeout/deadline/cancellation trên HTTP call, retry và decode.
- Ví dụ không có retry. Nếu thêm retry, đặt trong fetcher và không vượt tổng budget.
- Validate config duration có upper bound để tránh `Duration.toNanos()` overflow.
- Contract ví dụ yêu cầu nextCursor=null ở EOF. Nếu API khác quy tắc, sửa validation đúng contract.
- Nếu API thật cần partial results, tạo kiểu trả khác có `complete=false` và checkpoint; không dùng `catch (Exception) return output`.

### 8.1. Ví dụ chuỗi có trang rỗng

```text
Initial:  [A, B], hasMore=true,  next=X
Cursor X: [],     hasMore=true,  next=Y
Cursor Y: [C],    hasMore=false, next=null
```

Kết quả hoàn chỉnh là [A,B,C], đã fetch **3 trang**, không phải 2. Nếu budget maxPages=2, phải báo PAGE_LIMIT chứ không trả [A,B] như thể đủ.

### 8.2. Không ép những records bị lặp thành “cursor không tiến triển”

Một cursor mới có thể lặp một item do API eventual consistency, dedup hoặc event stream. Có thể ghi metric `duplicate_item_count` và dedup theo stable ID nếu domain cho phép, nhưng **cycle guard** nên dựa trên cursor/navigation metadata. Dedupe không khôi phục records bị bỏ sót.

## 9. Page number: totalPages, totalCount và lỗi off-by-one

Với response:

```json
{
  "page": 0,
  "size": 100,
  "totalPages": 3,
  "totalCount": 245,
  "items": [{"id": "order-1"}]
}
```

Với API đánh số từ 0, trang cuối là index 2. Nếu đánh số từ 1, trang cuối có pageNumber=3. Không được nhầm `totalPages` (số trang) với `lastPageIndex` hoặc `totalCount` (số records).

### 9.1. Scanner page-number 0-based có maxPages

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntFunction;

public final class NumberedPager {
    public record Page<T>(
            int index, int totalPages, List<T> items) {}

    public static <T> List<T> collect(
            IntFunction<Page<T>> fetch,
            int maxPages, int maxItems) {

        if (maxPages <= 0 || maxItems <= 0) {
            throw new IllegalArgumentException(
                    "Invalid pagination budgets");
        }

        List<T> output = new ArrayList<>();

        for (int index = 0; index < maxPages; index++) {
            Page<T> page = fetch.apply(index);

            if (page == null || page.items() == null
                    || page.index() != index
                    || page.totalPages() < 0) {
                throw new IllegalStateException(
                        "Invalid page metadata");
            }

            if (page.totalPages() == 0) {
                if (index == 0 && page.items().isEmpty()) {
                    return List.of(); // Empty dataset by contract.
                }
                throw new IllegalStateException(
                        "Conflicting totalPages=0");
            }

            if (index >= page.totalPages()) {
                throw new IllegalStateException(
                        "Page index outside totalPages");
            }

            if (page.items().size()
                    > maxItems - output.size()) {
                throw new IllegalStateException("ITEM_LIMIT");
            }

            output.addAll(page.items());

            if (index + 1 >= page.totalPages()) {
                return List.copyOf(output);
            }
            // Empty/short page is not EOF here.
        }

        throw new IllegalStateException(
                "PAGE_LIMIT: more pages may remain");
    }
}
```

Mẫu trên bảo toàn `items` của trang cuối, không dừng do trang rỗng và không gọi vượt maxPages. Chưa bao gồm request timeout, overall deadline, HTTP failures, total response bytes hoặc snapshot semantics: những phần đó phải nằm ở HTTP adapter và policy.

`IntFunction` không khai báo checked exception; production có thể dùng interface `fetch(index) throws IOException/InterruptedException` hoặc wrapper phù hợp.

### 9.2. Công thức totalPages

Với `totalCount=245` và `effectivePageSize=100`, nếu contract bảo đảm:

\[
\text{totalPages}=\left\lceil\frac{245}{100}\right\rceil=3
\]

Nhưng một API có thể cap page size, filter records sau phân trang, hoặc tính totalCount ở snapshot khác. Không tự suy `totalPages` từ `requestedPageSize` khi không biết kích thước hiệu dụng và hợp đồng.

### 9.3. Metadata thay đổi giữa các request

Nếu trang 0 báo `totalPages=10`, trang 1 báo `totalPages=9` vì data mutation, một loop dựa số mới có thể bỏ sót items. Nếu API cam kết snapshot ổn định, coi thay đổi là contract error; nếu API cung cấp live totals, ghi rõ consistency yếu và áp checkpoint/backfill. Không tạo hàng triệu tasks chỉ vì totalPages metadata lớn.

## 10. Offset pagination dưới dữ liệu thay đổi

Offset dựa vào vị trí trong tập được sắp xếp. Xét:

```text
t0: [D, C, B, A]
GET offset=0&limit=2 -> [D, C]

Chèn E vào đầu danh sách giữa hai lần fetch.

t1: [E, D, C, B, A]
GET offset=2&limit=2 -> [C, B]

C bị đọc lại, A có thể bị bỏ sót theo điều kiện dừng.
```

**Kết thúc đúng về mặt response không có nghĩa toàn dữ liệu nhất quán** nếu tập đang thay đổi. Hướng giảm rủi ro:

- Point-in-time snapshot/consistent snapshot token nếu upstream hỗ trợ.
- Cursor/keyset với sort key ổn định, duy nhất, thêm ID làm tie-breaker cho timestamp trùng.
- Watermark cutoff cố định qua lần quét khi domain phù hợp.
- Dedupe stable IDs giảm duplicates, nhưng **không khôi phục missing items**.
- Checkpoint, reconciliation, backfill vùng dữ liệu có thể bị trượt.
- Không đổi query sort/filter giữa pages.

### 10.1. Guard phép tính offset

\[
\text{offset}=\text{pageIndex}\times\text{pageSize}
\]

Java nên tính bằng long có kiểm tra:

```java
long offset = Math.multiplyExact(
        (long) pageIndex, (long) pageSize);

if (offset > MAX_ALLOWED_OFFSET) {
    throw new IllegalArgumentException(
            "Offset exceeds upstream limit");
}
```

Một API có thể giới hạn offset hoặc xử lý offset lớn rất chậm. Không tăng maxPages vô hạn để vượt giới hạn thiết kế của upstream.

## 11. JDK HttpClient Java 21: fetch đúng một trang qua HTTP

Tầng HTTP adapter nên làm rõ URI encoding, status, TLS, timeout và JSON decode. Tầng pagination quyết định EOF/guards. Ví dụ response:

```json
{
  "items": [
    {"id":"o-1","amount":1000}
  ],
  "hasMore": true,
  "nextCursor": "opaque+token/with=special"
}
```

Ví dụ Java 21 với Jackson:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;

public final class OrderPageHttpAdapter {
    public record OrderDto(String id, long amount) {}

    public record RemotePage(
            List<OrderDto> items,
            Boolean hasMore,
            String nextCursor) {}

    private final HttpClient client;
    private final ObjectMapper mapper;
    private static final String BASE =
            "https://api.partner.example/v1/orders?limit=100";

    public OrderPageHttpAdapter(
            HttpClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    public CursorPager.Page<OrderDto> fetch(
            String cursor, Duration remaining)
            throws IOException, InterruptedException {

        String url = BASE;
        if (cursor != null) {
            // Encode one query value according to partner URI contract.
            url += "&cursor=" + URLEncoder.encode(
                    cursor, StandardCharsets.UTF_8);
        }

        long timeoutMillis = Math.max(1L, remaining.toMillis());

        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofMillis(timeoutMillis))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException(
                    "Partner HTTP " + response.statusCode());
        }

        RemotePage parsed = mapper.readValue(
                response.body(), RemotePage.class);

        if (parsed == null || parsed.items() == null
                || parsed.hasMore() == null) {
            throw new IOException("Missing page metadata");
        }
        if (parsed.items().size() > 100) {
            throw new IOException(
                    "Unexpected page item count");
        }

        return new CursorPager.Page<>(
                parsed.items(),
                parsed.nextCursor(),
                parsed.hasMore());
    }
}
```

Sử dụng:

```java
CursorPager.Policy policy = new CursorPager.Policy(
        200, 50_000, Duration.ofSeconds(30));

List<OrderPageHttpAdapter.OrderDto> orders =
        CursorPager.collect(adapter::fetch, policy);
```

**Giới hạn cần hiểu:**

- `BodyHandlers.ofString()` buffer cả body trước khi trả; phù hợp JSON page nhỏ nhưng **cần max response bytes** (ví dụ custom bounded stream/BodyHandler) nếu upstream không tin cậy. Max items không bảo vệ khỏi một item rất lớn.
- `URLEncoder` dùng form-style encoding cho query value. Nếu API dùng URI encoding khác, áp đúng URI builder/contract; không nối raw cursor có `+`, `&` hoặc `=` vào URL.
- Host/port trong BASE phải được cấu hình allowlist, không dùng arbitrary next URL để chống SSRF.
- JDK request timeout không thay thế tổng deadline xuyên suốt pages, retries và decode.
- Nếu HTTP 429/503 có Retry-After, retry ở adapter khi safe và còn budget; không biến lỗi thành `items=[]`.
- HTTP 204/404/410 có thể là EOF **chỉ nếu contract nói vậy**, không phải quy tắc chung.
- TLS trust/hostname, proxy auth và user/session credentials phải được xử lý đúng; không dùng credential jar chung giữa người dùng.
- Example không có full-byte counting hoặc business-level cancellation; bổ sung trong production.

## 12. Spring RestClient: DTO trang, HTTP status và cursor có encode

Spring Framework 6.1 `RestClient.retrieve()` theo mặc định báo lỗi HTTP 4xx/5xx bằng exception (nếu không dùng custom handler), còn DNS/TCP/TLS/timeout có thể xuất hiện qua `ResourceAccessException` hoặc cause chain tương ứng. Không biến các lỗi này thành một trang rỗng.

Model metadata dùng `Boolean` thay vì primitive `boolean` để **phát hiện field missing**:

```java
import java.util.List;

public record PartnerPage(
        List<OrderDto> items,
        Boolean hasMore,
        String nextCursor) {}
```

Adapter mẫu:

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class PartnerRestGateway {
    private final RestClient rest;

    public PartnerRestGateway(RestClient rest) {
        this.rest = rest;
    }

    public CursorPager.Page<OrderDto> fetchPage(String cursor) {
        try {
            PartnerPage page = (cursor == null)
                    ? rest.get()
                        .uri("/v1/orders?limit=100")
                        .retrieve()
                        .body(PartnerPage.class)
                    : rest.get()
                        .uri("/v1/orders?limit=100&cursor={c}", cursor)
                        .retrieve()
                        .body(PartnerPage.class);

            if (page == null || page.items() == null
                    || page.hasMore() == null) {
                throw new IllegalStateException(
                        "Invalid pagination response");
            }

            return new CursorPager.Page<>(
                    page.items(),
                    page.nextCursor(),
                    page.hasMore());

        } catch (RestClientResponseException ex) {
            throw new PartnerHttpFailure(
                    ex.getStatusCode().value(), ex);

        } catch (ResourceAccessException ex) {
            throw new PartnerTransportFailure(ex);
        }
    }
}
```

`OrderDto`, `PartnerHttpFailure`, `PartnerTransportFailure` là các class ứng dụng tự định nghĩa; cần import theo dự án và cấu hình `RestClient` với base URL HTTPS đã allowlist.

**Điểm cần bảo đảm khi chuyển thành code production:**

- Các URI variables được encode đúng, tránh gắn raw cursor vào query.
- Client transport có connect/response/pool acquisition timeouts phù hợp, và **overall deadline** cho cả lần quét.
- Có giới hạn body bytes/JSON depth/per-page item count.
- Không tạo RestClient hoặc connection pool mới cho mỗi page.
- Token/cookie trong header đúng service/user/tenant, không reuse global user session.
- Lỗi 429/503 được xử lý có điều kiện, không blanket retry `RestClientResponseException`.
- `exchange(...)` khác `retrieve()`: khi dùng exchange callback, phải tự xử lý status và response lifecycle.
- Validate next cursor và page metadata ở pagination layer ngay sau decode.
- Nếu response Content-Type không phù hợp hoặc body invalid, báo decode/contract error, không EOF.

### 12.1. HTTP statuses không đồng nghĩa điều kiện dừng

| Tình huống | Phân loại chính | Có tự coi EOF? |
|---|---|---|
| `200` + page hợp lệ | Page data | Theo metadata |
| `204 No Content` | Không có response body | **Chỉ nếu contract định nghĩa EOF là 204** |
| `206 Partial Content` | HTTP Range semantics hoặc contract riêng | Không tự suy còn page |
| `304 Not Modified` | Conditional cache response | Không phải trang trống mới |
| `400` cursor malformed | HTTP client/contract | Không |
| `401/403` | Auth/authorization | Không |
| `404` | Not found | Không tự hiểu ngoài range |
| `410 Gone` | Có thể cursor/snapshot expired | Không, phải xử lý contract/restart policy |
| `416` | Range Not Satisfiable | Không phải pagination EOF chung |
| `429` | Rate limit | Retry-After và deadline khi safe |
| `500/502/503/504` | Server/gateway HTTP errors | Retry có điều kiện |
| `HttpTimeoutException` | Local timeout của JDK | Không có HTTP status giả |
| `SSLHandshakeException` | TLS trust/identity/protocol | Không retry rồi coi là trang rỗng |

Lỗi 5xx không phải bằng chứng dataset hết dữ liệu; một 404 khi request quá trang cuối **chỉ là EOF nếu API ghi rõ như vậy**. Đừng chuyển status 504 từ gateway thành local network timeout, hoặc ngược lại.

## 13. WebClient: xử lý chuỗi trang reactive mà không silent truncate

WebClient/Reactor Netty có thể fetch pages qua `Mono<Page>`, rồi phát items qua `Flux<Item>`. Nhưng streaming không tự bảo đảm dừng đúng.

### 13.1. Bẫy expand rồi take(maxPages)

```java
Flux<PartnerPage> pages = fetchPage(null)
        .expand(page -> page.hasMore()
                ? fetchPage(page.nextCursor())
                : Mono.empty())
        .take(100);
```

Mẫu này có vấn đề:

- `take(100)` có thể **complete bình thường** khi đã emit 100 pages dù API còn next.
- Nếu caller gắn `collectList()`, kết quả có vẻ đầy đủ nhưng đã bị cắt.
- Không chống token lặp, URL vòng hoặc invalid metadata.
- Không có maxItems, deadline và max response bytes.
- Tùy operator scheduling, request trang kế tiếp có thể đã được tạo trước lúc guard nhận ra.
- Nếu `hasMore` là nullable, code có thể NPE hoặc bị map sai.

Một pagination runner cần **tự tạo lỗi PAGE_LIMIT khi còn next**, không dùng `take(maxPages)` làm bằng chứng EOF.

### 13.2. Ví dụ walk tuần tự, next fetch lazy

```java
import java.util.HashSet;
import java.util.Set;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveCursorPager {
    private final int maxPages = 100;

    // HTTP adapter thật implement status/timeout/body limits.
    private Mono<PartnerPage> fetchPage(String cursor) {
        throw new UnsupportedOperationException(
                "Implement using WebClient");
    }

    public Flux<OrderDto> items() {
        // State mới trên mỗi subscription.
        return Flux.defer(() ->
                walk(null, 0, new HashSet<>()));
    }

    private Flux<OrderDto> walk(
            String cursor, int pagesFetched,
            Set<String> seenNextTokens) {

        if (pagesFetched >= maxPages) {
            return Flux.error(
                    new IllegalStateException("PAGE_LIMIT"));
        }

        return fetchPage(cursor)
                .flatMapMany(page -> {
                    if (page == null || page.items() == null
                            || page.hasMore() == null) {
                        return Flux.error(
                                new IllegalStateException(
                                        "Invalid page"));
                    }

                    Flux<OrderDto> current =
                            Flux.fromIterable(page.items());

                    if (!page.hasMore()) {
                        if (page.nextCursor() != null) {
                            return Flux.error(
                                    new IllegalStateException(
                                        "Conflicting EOF"));
                        }
                        return current; // EOF.
                    }

                    String next = page.nextCursor();
                    if (next == null || next.isBlank()
                            || next.length() > 4096
                            || next.equals(cursor)
                            || !seenNextTokens.add(next)) {
                        return Flux.error(
                                new IllegalStateException(
                                        "Cursor cycle/malformed"));
                    }

                    return current.concatWith(
                            Flux.defer(() ->
                                    walk(next,
                                            pagesFetched + 1,
                                            seenNextTokens)));
                });
    }
}
```

**Giới hạn và lifecycle của ví dụ:**

- Mỗi page xử lý tuần tự; fetch tiếp theo chỉ bắt đầu khi `current` đã phát xong theo demand downstream.
- Set dùng trong một subscription; `Flux.defer` tránh việc nhiều users chia sẻ một mutable set.
- Empty nonterminal page phát 0 items rồi vẫn chuyển sang request kế tiếp.
- Nếu trang thứ 100 nói còn dữ liệu, hàm `walk(next,100,...)` trả lỗi **trước khi phát request thứ 101**.
- Nếu consumer đã nhận items các trang trước rồi một page lỗi, đó là **partial stream trước onError**. Không commit không thể rollback như thể đã đầy đủ; cần staged sink, transaction/checkpoint/explicit completion.
- Thêm maxItems/bytes, cancellation, auth context, overall deadline, rate limit và retry policy.
- `Flux.timeout(Duration)` có thể mô tả giới hạn khoảng chờ tín hiệu, **không đương nhiên là deadline tổng của toàn job**. Muốn deadline tổng phải quản lý budget tuyệt đối hoặc đặt ở tầng job.
- Nếu muốn concurrency/fan-out, không sửa thành `flatMap(fetchPage, unboundedConcurrency)`; cursor phụ thuộc trang trước, còn budget/rate limits phải giữ.

### 13.3. WebClient adapter cho một trang

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<PartnerPage> fetchPartnerPage(
        WebClient client, String cursor) {

    WebClient.RequestHeadersSpec<?> request =
            (cursor == null)
                    ? client.get().uri("/v1/orders?limit=100")
                    : client.get().uri(
                            "/v1/orders?limit=100&cursor={c}", cursor);

    return request.retrieve()
            .bodyToMono(PartnerPage.class)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException(
                            "Missing page body")));
}
```

`retrieve()` mặc định xử lý nhiều HTTP 4xx/5xx thành `WebClientResponseException`. DNS/TCP/TLS/timeout thường nằm trong request/transport exceptions. Không catch mọi lỗi thành `Mono.just(new PartnerPage(List.of(), false, null))`.

Codec `maxInMemorySize` giới hạn nhiều trường hợp buffering per JSON value; toàn bộ số pages vẫn cần `maxPages/maxItems`. Với response lớn, cân nhắc streaming decoder/`Flux<DataBuffer>` và bounded item sink.

## 14. Retry, timeout và nguyên tắc “không advance trước khi thành công”

Một pagination runner bền vững phải liên kết một HTTP attempt với **request key** đang quét.

```mermaid
sequenceDiagram
    participant C as Paginator
    participant H as HTTP client
    participant P as Partner API
    C->>H: Fetch cursor=C7
    H->>P: GET /orders?cursor=C7
    P--xH: Connection reset / 503
    H-->>C: Typed failure
    Note over C: Giữ C7, không chuyển sang next
    C->>C: Retry policy / backoff / deadline
    C->>H: Retry cursor=C7
    H->>P: GET /orders?cursor=C7
    P-->>H: 200 items + next=C8
    H-->>C: Validated Page
    C->>C: Process/commit page theo policy
    C->>C: Advance cursor=C8
```

**Bất biến:** chỉ advance cursor sau khi page đã được nhận và validate thành công; nếu dữ liệu cần persist, xác định rõ “commit item/page và checkpoint” là nguyên tử hoặc có cơ chế replay/dedup khi fail giữa chừng.

### 14.1. Retry status theo contract

| Lỗi | Retry GET page? | Lưu ý |
|---|---|---|
| 400 cursor malformed | Không | Sai request/token |
| 401/403 | Không mù | Auth policy; refresh có giới hạn theo đúng identity |
| 404/410 cursor expired | Chỉ theo restart policy | Có thể phải tạo snapshot mới, không gọi EOF |
| 429 | Có thể | Tôn trọng Retry-After, rate quota và deadline |
| 502/503/504 | Có thể | Backoff+jitter, cap attempts, deadline |
| Connect reset/timeout | Có thể | Không advance cursor, retry cùng params |
| TLS PKIX/hostname failure | Không | Sửa security configuration |
| JSON decode/metadata conflict | Thường không | Contract/schema issue |
| Local cancellation | Không | Caller dừng |
| Partial page processing failure | Tùy checkpoint/sink | Không tạo duplicates/side effects |

### 14.2. Retry-After, maxAttempts và deadline

- `maxAttempts` phải nêu rõ có tính attempt đầu hay không.
- Mỗi retry giữ nguyên cursor, filter, sort và snapshot token.
- Respect `Retry-After` trên 429/503, với max backoff và jitter.
- Nếu deadline không đủ để chờ và gọi lại, dừng DEADLINE.
- Có retry budget tổng toàn job, không chỉ per-page: 200 pages × 4 attempts có thể là 800 HTTP calls.
- Không retry user-specific pages bằng cookie/token của user khác.

### 14.3. Timeout nhiều tầng

Một page có thể chờ connection pool, TCP connect, proxy CONNECT/TLS, response headers, body decode. **Per-request timeout** không luôn bao gồm toàn khoảng quét nhiều pages hoặc sink persistence. Dùng deadline tổng từ lúc bắt đầu operation và chuyền remaining budget cho fetcher; khi hết deadline, cancel dứt điểm và báo incomplete.

### 14.4. Nếu response mất sau server đã xử lý

GET thường có semantics an toàn để retry, nhưng không nên giả HTTP exchange chắc chắn không có side effects ngoài contract. Với POST-based search/pagination endpoints hoặc API tạo cursor session, mỗi retry có thể tốn server state; cần idempotency/operation ID theo contract và cleanup snapshot/cursor resources khi kết thúc.

## 15. Bounded aggregation và streaming từng trang

Có hai dạng kết quả:

**A. Aggregate toàn items trong memory** — phù hợp nếu số records nhỏ, có `maxItems` và kích thước mỗi item được giới hạn.

**B. Xử lý từng page/item** — phù hợp dữ liệu lớn, ghi file/DB/queue theo chunks; cần checkpoint và định nghĩa partial effects.

```mermaid
flowchart TD
    A["Fetch page"] --> B{"Response valid?"}
    B -->|"Không"| X["Retry / fail, no advance"]
    B -->|"Có"| C["Process items bounded"]
    C --> D["Persist/commit + checkpoint if required"]
    D --> E{"EOF by metadata?"}
    E -->|"Có"| F["COMPLETE"]
    E -->|"Không"| G{"Pages/items/deadline budget?"}
    G -->|"Exceeded"| H["ABORTED / PARTIAL, never complete"]
    G -->|"Available"| I["Next cursor/page"]
    I --> A
```

### 15.1. Vì sao maxPages không bảo đảm bounded memory?

100 pages × 10.000 items/page = 1 triệu objects, còn mỗi object có thể chứa JSON field nhiều MB. `maxPages` chỉ giới hạn HTTP rounds. Thêm `maxItems`, per-page item count, max serialized/decoded bytes, JSON depth, overall deadline và output storage quota.

Một `Flux<OrderDto>` có thể stream từng item, nhưng `collectList()` lại aggregate; một JDBC batch quá lớn hoặc cache không giới hạn cũng phá memory budget. Streaming end-to-end cần bounded sink, backpressure và lifecycle phù hợp.

### 15.2. Idempotent sink và checkpoint

Giả sử job lưu vào DB:

```text
page C7:
  data A,B,C đã ghi
  process crash trước khi lưu checkpoint C8

Restart:
  fetch lại page C7
  data A,B,C có thể lặp
```

Giải pháp:

- Upsert/dedup theo stable key và snapshot/version.
- Transaction gắn data commit với checkpoint nếu cùng DB và contract cho phép.
- Outbox/at-least-once processing khi đi qua queue.
- Không tăng cursor trong store trước khi ghi items thành công.
- Checkpoint có scope tenant/filter/snapshot và expiry.
- Với cursor hết hạn, cần restart/backfill policy, không tự resume bằng token cũ vô hạn.

Chỉ lưu checkpoint sau khi page đã validate và sink đã chấp nhận dữ liệu. Nếu dùng partial result, cung cấp trạng thái rõ ràng cho caller.

## 16. Tính đầy đủ trong một lần quét: snapshot, sort và bộ lọc

Một job gọi đủ pages theo metadata vẫn có thể thiếu hoặc lặp records nếu upstream thay đổi giữa requests. Cần phân biệt:

- **Pagination completeness:** đã đến EOF theo navigation metadata.
- **Snapshot consistency:** các pages thuộc cùng một phiên bản/tập dữ liệu hợp lý.
- **Business completeness:** tất cả items thuộc phạm vi nghiệp vụ đã được xử lý/commit.
- **Transport success:** mỗi request thực sự hoàn tất và response đã được decode.

Chỉ một trong các điều trên chưa đủ bảo đảm ba điều còn lại.

### 16.1. Bất biến của query giữa pages

Cần giữ ổn định:

- Tenant/user identity và authorization scope.
- Bộ lọc như `createdAfter`, `status`, `region`.
- Sort order, tie-breaker và page size nếu contract yêu cầu.
- Snapshot/cutoff time, currency/timezone/locale nếu ảnh hưởng items.
- Upstream hostname và API version.
- HTTP headers có tác động tới representation, ví dụ `Accept`, language.
- Client session/cookie nếu API phân trang theo phiên.
- Request correlation/job ID và snapshot token khi có.

Nếu `page 0` lấy orders `status=PAID` nhưng `page 1` vô tình đổi sang `status=ALL`, ngay cả next cursor hợp lệ cũng không bảo đảm tập dữ liệu cần thiết.

### 16.2. totalCount là quan sát, không phải luôn “chân lý”

Một API có thể trả:

```json
{
  "items": [{"id":"o-1"}],
  "totalCount": 12000,
  "totalCountApproximate": true,
  "nextCursor": "opaque-next"
}
```

Có thể `totalCount` là ước lượng hoặc live count. Không dừng chỉ vì `aggregatedItems.size()==totalCount` trừ khi contract cho phép; dedup, filtering, deletion và mutation có thể khiến count không còn chính xác.

Nếu tổng record cần audit, ghi `reportedTotal`, `observedCount`, `uniqueCount` và snapshot/cutoff version **thành các con số riêng**, không ép chúng phải bằng nhau trong mọi mô hình.

### 16.3. Sort key không duy nhất

Keyset pagination trên `createdAt` có thể bỏ sót những records cùng timestamp nếu filter tiếp theo chỉ dùng `createdAt > lastCreatedAt`. Cần sort key đủ duy nhất như cặp `(createdAt,id)` và so sánh tuple theo ordering đã cam kết. Không tự thiết kế token dựa trên một key nếu upstream trả opaque cursor chứa logic riêng.

### 16.4. Live feed khác snapshot export

Một event feed có thể không bao giờ có EOF. Nếu API là **long-running stream**, đừng tái dùng logic “fetch tới trang rỗng thì complete” cho một job subscription. Thay vào đó dùng bounded polling window, watermark hoặc batch cutoffs, với trạng thái “window processed” thay vì “all data forever”.

## 17. Bảo mật URI, cursor, auth và cache của pages

Pagination parameters và next links thường được xem như dữ liệu vô hại, nhưng chúng có thể chứa:

- Cursor ký số có scope tenant/session.
- Snapshot token hoặc continuation secret.
- Resource identifier/PII trong query.
- URL tới host khác (kênh SSRF).
- Tham số `limit` cực lớn gây DoS.
- Filters cho phép đọc dữ liệu tenant khác nếu thiếu authorization.

### 17.1. Next link cần allowlist

Với response:

```http
Link: <https://api.partner.example/v1/orders?cursor=A>; rel="next"
```

Validator phải yêu cầu hostname và port được phép, HTTPS, path thuộc endpoint, không userinfo, đúng tenant/snapshot scope nếu token có khai báo, không bất ngờ đổi query filters. Nếu có redirect, kiểm từng Location. Không forward Authorization hoặc Cookie qua origin không được phép.

### 17.2. Không log raw cursor

Một cursor opaque có thể chứa trạng thái truy vấn hoặc chữ ký, đôi khi tương đương capability token. Trong logs/metrics, thay bằng:

- `cursor.present=true/false`.
- `cursor.length` nếu được phép.
- HMAC/opaque fingerprint đã được phê duyệt để correlating, không thể dùng lại token.
- `page_index`, `next_present`, `stop_reason`.

Không đưa raw cursor/URI query/Authorization vào metric label, trace baggage hoặc error message. Nếu cần checkpoint để resume, lưu trong storage có quyền truy cập theo tenant/job/expiry.

### 17.3. Auth/cookie context phải cố định

Backend multi-user dùng một shared HTTP transport là được nếu thread-safe; **không dùng chung CookieManager user sessions**. Một pagination job Alice phải tiếp tục bằng credentials/cookies của Alice ở mọi pages và retries. Nếu session hết hạn giữa job, không fallback sang service admin cookie hoặc Bob session.

### 17.4. Cache pages phải key theo identity và query

Một application cache key chỉ có `page=0` hoặc `cursor=null` có thể trả items của Alice cho Bob. Nếu cache personalized pages, key phải phản ánh tenant, principal, authorization scope, filters, sort, snapshot, cursor và API version; TTL/invalidation theo contract. Với dữ liệu nhạy cảm, **không cache** có thể an toàn hơn. HTTP `Cache-Control` không tự điều khiển custom Redis/Caffeine/Spring Cache.

### 17.5. Response body bảo vệ memory

Ngay cả với `maxPages=5`, server độc hại có thể gửi JSON page 10 GB. Giới hạn:

- Per-request Content-Length nếu có, nhưng không tin duy nhất header.
- Bytes thực đọc và decoded bytes.
- JSON depth/field count/string size phù hợp.
- Items per page và tổng items.
- Error body preview, không log toàn body.
- Stream/file sink với quota nếu dữ liệu lớn.

TLS certificate/hostname verification vẫn phải bật; không bỏ xác minh TLS để retry pagination.

## 18. Observability: biết vì sao dừng và bao nhiêu dữ liệu đã đọc

Một lần quét có thể phải trả lời:

1. Request đã bắt đầu từ trang/cursor nào?
2. Bao nhiêu pages đã fetch (kể cả empty)?
3. Bao nhiêu items nhận được, bao nhiêu items unique?
4. Tại sao dừng: EOF, budget, cursor cycle, HTTP 5xx hay deadline?
5. Có stream hoặc request nào chưa được đóng/cancel?
6. Bao nhiêu retries và thời gian per-page/toàn scan?
7. Snapshot và tenant scope nào được dùng, ở dạng metadata an toàn?

### 18.1. Metrics/tracing gợi ý

| Field/metric | Ví dụ | Ý nghĩa |
|---|---|---|
| `pagination.operation` | orders-sync | Tên logical, cardinality thấp |
| `downstream.service` | partner-orders | Upstream |
| `pagination.scheme` | cursor / offset / page | Debug policy |
| `pagination.pages_fetched` | 17 | Bao gồm empty pages |
| `pagination.empty_pages` | 2 | Theo dõi bất thường |
| `pagination.items_received` | 1650 | Tổng items trước dedup |
| `pagination.items_unique` | 1648 | Mức duplicate |
| `pagination.has_next` | true/false | Metadata trang cuối quan sát |
| `pagination.stop_reason` | EOF/PAGE_LIMIT/CYCLE | Đánh giá completeness |
| `pagination.complete` | true/false | Không nhập nhằng |
| `pagination.retry_attempts` | 3 | Retry amplification |
| `pagination.http_status` | 200/429/503 | Status thực |
| `pagination.duration_ms` | 2100 | Tổng operation |
| `pagination.page_latency_ms` | 110 | Per request |
| `pagination.cursor_invalid_count` | 0 | Contract anomalies |
| `pagination.snapshot_ref` | opaque safe reference | Consistency |
| `http.client.pool.pending` | 2 | Connection acquire pressure |

Tên fields mang tính gợi ý, không mặc định JDK/Spring/Micrometer tự phát ra y nguyên. Dùng **tên service, operation, scheme và stop reason có cardinality thấp**. Không dùng raw cursor, user ID, URL đầy đủ hoặc tenant secrets làm metric labels.

### 18.2. Cảnh báo vận hành

- Tỷ lệ PAGE_LIMIT tăng đột biến: page size thay đổi, dataset lớn hơn hoặc server trả next vô hạn.
- CURSOR_CYCLE xuất hiện: upstream bug, proxy cache sai hoặc request query không đổi.
- EMPTY_STREAK tăng: filter logic/server shard bất thường; không đồng nghĩa kết thúc.
- 429/503 nhiều: cần rate limit/backoff, không tăng concurrency bừa.
- Thời gian job dài nhưng số items rất thấp: nhiều empty pages hoặc slow pages.
- Pool pending tăng: too many pagination jobs, response stream bị giữ.
- Tỷ lệ complete giảm sau deploy: regression trong stop predicate/DTO deserialization.

### 18.3. Mẫu event chẩn đoán an toàn

```text
operation=partnerOrders.scan
scheme=cursor
requested_page_index=27
items_in_page=0
next_present=true
stop_reason=CONTINUE
total_pages_fetched=28
elapsed_ms=4200
http_status=200
retry_attempts=0
cursor_value=[REDACTED]
```

Khi job dừng vì maxPages:

```text
operation=partnerOrders.scan
pages_fetched=100
last_has_more=true
complete=false
stop_reason=PAGE_LIMIT
cursor_value=[REDACTED]
```

Không ghi `complete=true` hoặc status code giả để làm dashboard “đẹp”.

## 19. Ma trận kiểm thử điều kiện dừng và trang rỗng

Các test phải dùng **mock HTTP server hoặc fake page fetcher có kiểm soát**, không chỉ assert số lượng List cuối cùng.

| Test | Sequence/response | Expected |
|---|---|---|
| Dataset rỗng | Page đầu items=[], EOF=true | COMPLETE, 1 page nếu contract như vậy |
| Trang cuối có items | [A,B], hasMore=false | COMPLETE, giữ A và B |
| Empty nonterminal | [A], next=X; [], next=Y; [B], EOF | COMPLETE, A+B, 3 pages |
| Short nonterminal | Page 20/100 items, next còn | CONTINUE |
| Page 0/1-based | API đánh số tương ứng | Không skip trang đầu/cuối |
| totalPages=0 | Initial empty theo contract | COMPLETE, không vòng lặp |
| Metadata missing | hasMore null | CONTRACT_ERROR, không false |
| Metadata mâu thuẫn | hasMore=true, next=null | CONTRACT_ERROR |
| Metadata mâu thuẫn ở EOF | hasMore=false, next=token | CONTRACT_ERROR theo contract mẫu |
| Cursor self-loop | A→A | CURSOR_CYCLE |
| Cursor cycle | A→B→A | CURSOR_CYCLE |
| Cursor rất dài | >maxCursorLength | CONTRACT_ERROR trước request |
| Opaque token có ký tự đặc biệt | plus/slash/equals | URI query encode đúng |
| maxPages=1, EOF ở page 1 | Một request, no next | COMPLETE |
| maxPages=1, còn next | Một request, next vẫn có | PAGE_LIMIT, không request thứ 2 |
| maxPages=N chính xác | EOF tại trang N | COMPLETE |
| maxItems bằng item count | Vừa đủ items, EOF | COMPLETE |
| maxItems nhỏ hơn page data | Trang vượt budget | ITEM_LIMIT |
| maxItems bằng count nhưng còn next | Trang sau có thêm item | ITEM_LIMIT/limit policy, không COMPLETE |
| Deadline hết trước fetch | Zero remaining | DEADLINE, không request |
| Deadline hết giữa page | Slow server | Cancel/stop incomplete |
| 429 + Retry-After | 429 rồi 200 cùng cursor | Retry bounded, không skip |
| 503 giữa chuỗi | 503 rồi 200 cùng cursor | Không advance trước success |
| TLS handshake failure | Invalid test cert | TLS error, không fake EOF |
| Proxy 407 | CONNECT auth failure | Proxy error, không EOF |
| HTTP 204 | No body | EOF **chỉ theo contract** |
| HTTP 404 | Unknown page | Không mặc định EOF |
| HTTP 410 | Cursor expired | Recovery policy, không mặc định EOF |
| JSON body invalid | Malformed metadata | Decode/contract error |
| Offset concurrent insert | Data thêm giữa pages | Phát hiện duplicate/consistency warning |
| Offset concurrent delete | Data bị xóa | Có thể missing, cần snapshot/backfill |
| Repeated items, token mới | Legit duplicate events | Không gọi cursor cycle |
| Link next sang host khác | Malicious next URL | SSRF protection |
| Link next lặp | Same normalized URL | Cycle error |
| Redirect kèm Authorization | Host thay đổi | Không leak credentials |
| User session đổi giữa pages | Token của user khác | Reject/context isolation |
| Custom cache key chỉ page index | Hai tenants/users | Không cross-user response |
| Cancel giữa quét | Consumer dispose | Dừng request, cleanup resources |
| Large response dù maxPages nhỏ | 1 page >byte limit | BYTE_LIMIT, không OOM |
| Empty pages liên tục | 20 pages rỗng, next thay | Guard theo contract, không báo EOF |
| HTTP/2 multiplexing | Nhiều jobs đồng thời | Pool/stream/concurrency bounded |

### 19.1. Đo cả HTTP request count

Với `maxPages=5`, một test chỉ check exception PAGE_LIMIT chưa đủ. Mock server phải assert **không có request thứ 6**. Với cursor cycle A→B→A, số HTTP calls nên dừng trước khi request token A lần hai nếu có thể phát hiện từ response.

### 19.2. Test không phụ thuộc Thread.sleep

Dùng fake fetcher/clock, `CountDownLatch` hoặc mock server điều khiển response để tạo:

- Empty nonterminal page.
- 503 rồi retry thành công.
- Response chậm vượt deadline.
- Data mutation giữa page 0 và page 1.
- Cancellation khi đang chờ body.
- Upstream trả cùng cursor liên tiếp.

Không dùng `Thread.sleep(100)` để “hy vọng” race xuất hiện; kiểm thử deterministic giúp regression đáng tin hơn.

## 20. Unit tests Java 21 cho điều kiện kết thúc và giới hạn số trang

Có thể kiểm tra phần lớn logic của `CursorPager` **không cần gọi mạng**, bằng fake fetcher trả lần lượt các `Page<T>`. Unit tests nên xác minh cả **nội dung kết quả** và **số lần fetch thực**.

### 20.1. Trang giữa rỗng vẫn phải tiếp tục

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class CursorPagerTest {
    private static CursorPager.Policy policy(
            int pages, int items) {
        return new CursorPager.Policy(
                pages, items, Duration.ofSeconds(5));
    }

    @Test
    void emptyNonterminalPageDoesNotStop() throws Exception {
        AtomicInteger requests = new AtomicInteger();

        List<String> collected = CursorPager.collect(
                (cursor, remaining) -> {
                    requests.incrementAndGet();

                    if (cursor == null) {
                        return new CursorPager.Page<>(
                                List.of("A"), "X", true);
                    }
                    if (cursor.equals("X")) {
                        return new CursorPager.Page<>(
                                List.of(), "Y", true);
                    }
                    if (cursor.equals("Y")) {
                        return new CursorPager.Page<>(
                                List.of("B"), null, false);
                    }
                    throw new AssertionError("Unexpected cursor");
                },
                policy(5, 10));

        assertEquals(List.of("A", "B"), collected);
        assertEquals(3, requests.get());
    }

    @Test
    void lastPageAtExactBudgetIsComplete() throws Exception {
        AtomicInteger requests = new AtomicInteger();

        List<String> collected = CursorPager.collect(
                (cursor, remaining) -> {
                    requests.incrementAndGet();
                    return cursor == null
                            ? new CursorPager.Page<>(
                                    List.of("A"), "X", true)
                            : new CursorPager.Page<>(
                                    List.of("B"), null, false);
                },
                policy(2, 10));

        assertEquals(List.of("A", "B"), collected);
        assertEquals(2, requests.get());
    }

    @Test
    void pageLimitStopsBeforeExtraHttpCall() {
        AtomicInteger requests = new AtomicInteger();

        CursorPager.ScanException error = assertThrows(
                CursorPager.ScanException.class,
                () -> CursorPager.collect(
                        (cursor, remaining) -> {
                            int n = requests.incrementAndGet();
                            return new CursorPager.Page<>(
                                    List.of("item-" + n),
                                    "next-" + n, true);
                        },
                        policy(2, 10)));

        assertEquals("PAGE_LIMIT", error.getMessage());
        assertEquals(2, requests.get());
    }

    @Test
    void repeatedCursorFailsWithoutInfiniteLoop() {
        AtomicInteger requests = new AtomicInteger();

        CursorPager.ScanException error = assertThrows(
                CursorPager.ScanException.class,
                () -> CursorPager.collect(
                        (cursor, remaining) -> {
                            requests.incrementAndGet();
                            return new CursorPager.Page<>(
                                    List.of(),
                                    "X", true);
                        },
                        policy(10, 10)));

        assertEquals("CURSOR_CYCLE", error.getMessage());
        assertEquals(2, requests.get());
    }

    @Test
    void metadataConflictIsNotTreatedAsEof() {
        CursorPager.ScanException error = assertThrows(
                CursorPager.ScanException.class,
                () -> CursorPager.collect(
                        (cursor, remaining) ->
                                new CursorPager.Page<>(
                                        List.of("A"),
                                        "unexpected",
                                        false),
                        policy(3, 10)));

        assertEquals(
                "CONFLICTING_END_METADATA",
                error.getMessage());
    }

    @Test
    void itemBudgetIsCheckedBeforeAppending() {
        CursorPager.ScanException error = assertThrows(
                CursorPager.ScanException.class,
                () -> CursorPager.collect(
                        (cursor, remaining) ->
                                new CursorPager.Page<>(
                                        List.of(1, 2, 3),
                                        null, false),
                        policy(3, 2)));

        assertEquals("ITEM_LIMIT", error.getMessage());
    }
}
```

Những tests trên kiểm logic stop/guards, không chứng minh HTTP status decoding, URI encoding hay TLS/proxy ổn. Cần integration test riêng với HTTP mock server cho các trạng thái 429, 503, timeout, malformed JSON, Link header độc hại, response rỗng, cursor vòng và connection reset.

### 20.2. Test với fake clock thay vì sleep

Để test deadline deterministic, production runner nên tiêm abstraction `Clock/Ticker` dùng thời gian đơn điệu, hoặc dùng test scheduler tương ứng với Reactor. Không tạo test phụ thuộc `Thread.sleep(100)` vì dễ flaky và phụ thuộc tải máy.

### 20.3. Test trường hợp mới nhưng items lặp

Một fake fetcher trả:

```text
cursor=null -> items=[A, B] next=X
cursor=X    -> items=[B, C] next=null
```

Scanner có thể trả [A,B,B,C]. Nếu domain yêu cầu unique order IDs, sink dedup để ra [A,B,C], đồng thời đo duplicates. **Không coi duplicate item B là cursor cycle**. Ngược lại, cursor cycle có thể xảy ra dù items mỗi trang khác nhau, nên test hai trường hợp riêng.

## 21. Quy trình review và xử lý sự cố phân trang

Khi một job đồng bộ thiếu dữ liệu hoặc chạy mãi:

1. **Xác định hợp đồng pagination:** page/offset/cursor/Link, index origin và stop predicate.
2. **Đọc response trang cuối đã quan sát:** item count, `hasMore`, `nextCursor`, `totalPages` và HTTP status.
3. **Tách EOF khỏi budget:** stop reason và `complete` có được ghi chính xác không?
4. **Xem empty pages:** có empty nonterminal hợp lệ không? Logic có dừng sai ở `items=[]`?
5. **Xem request count:** có lỡ request thứ `maxPages+1` hoặc gọi đi gọi lại cùng token không?
6. **Kiểm metadata anomalies:** thiếu hasMore, totalPages đổi, next link trùng, cursor blank.
7. **Kiểm API errors:** có code nào catch 429/503/timeout rồi trả empty list không?
8. **Xem consistency:** dataset mutate, sort key không ổn định, thiếu snapshot/cutoff.
9. **Kiểm identity/cache:** token/cookie/tenant có thay đổi giữa pages hoặc cache page khác user không?
10. **Kiểm resilience:** retry có giữ đúng cursor, deadline và Retry-After không?
11. **Kiểm tài nguyên:** có response stream chưa close, pool pending tăng hoặc JSON body vượt limit không?
12. **Tái hiện bằng test:** fake sequence/HTTP mock cho empty, cycle, maxPages, 503, cancellation.
13. **Chỉ đánh dấu COMPLETE sau EOF hợp lệ:** nếu phải abort, lưu partial/checkpoint theo contract.
14. **Quan sát sau sửa:** tỷ lệ complete, total pages, empty rate, retries, latency và duplicate count.

### 21.1. Mẫu incident report

```text
Job: partnerOrders.export
Pagination: cursor, snapshot=2026-12-11T02:00Z
Pages fetched: 100
Items received: 9,460
Last page: items=[], hasMore=true, nextCursor present
Stop reason: PAGE_LIMIT
Complete: false
HTTP status of last page: 200
Retry attempts: 4 total
Hypothesis: unexpected empty pages + page size below expectation
Action: inspect upstream metadata contract, snapshot and quotas
Do not: mark export complete or hide PAGE_LIMIT
```

Đây là mẫu dữ liệu minh họa, không phải sự kiện thực. Cursor phải được redacted; phân biệt số liệu quan sát và giả thuyết.

## 22. Tình huống tổng hợp: OrderSync quét nhiều trang qua đối tác

Giả sử một Spring Boot 3.3 service trên Java 21 đồng bộ Orders từ partner qua HTTPS:

- Endpoint dùng opaque cursor và `hasMore`.
- Page size 100, token có hạn sử dụng 15 phút.
- Job có overall deadline 60 giây.
- Policy: maxPages=200, maxItems=18.000, maxAttemptsPerPage=3.
- Có retry 429/503 với backoff và Retry-After, không retry lỗi PKIX.
- Storage cần đảm bảo không tạo order trùng nếu job restart.
- Partner cũng phục vụ nhiều tenants, nên token/cookie và cache phải tách đúng tenant.

Sequence giả lập:

```text
Page 1  cursor=null: [100 items], next=A
Page 2  cursor=A:    []         , next=B
Page 3  cursor=B:    [80 items] , next=C
Page 4  cursor=C:    HTTP 503   , no page parsed
Retry   cursor=C:    [20 items] , next=null
```

**Kết quả đúng:**

- Tổng số pages **thành công**: 4; số HTTP attempts: 5 (vì có một retry).
- Items đã nhận: 200.
- Empty pages: 1.
- Không nhảy từ C tới next khác khi trang C trả 503.
- Kết thúc vì trang 4 có `next=null` và cờ kết thúc hợp lệ.
- `complete=true` nếu trang dữ liệu đã được xử lý/commit theo contract.

### 22.1. Biến thể A — Cursor cycle

```text
Page 1 -> next=A
Page 2 cursor=A -> next=B
Page 3 cursor=B -> next=A
```

**Kết quả:** abort CURSOR_CYCLE, không request cursor A lần hai, không đánh dấu job complete. Giữ checkpoint đến trang đã commit an toàn trước đó, phục vụ reconciliation.

### 22.2. Biến thể B — Đến đúng giới hạn trang

```text
maxPages=3
Page 1 next=A
Page 2 next=B
Page 3 next=C
```

**Kết quả:** dừng PAGE_LIMIT khi vẫn có next; không gọi page 4 và không trả List đầy đủ giả. Có thể tạo partial export với nhãn “chưa hoàn chỉnh” nếu business chấp thuận.

### 22.3. Biến thể C — Data mutation

Trong khi quét offset, một order mới được insert và một order cũ bị xóa. Dù toàn bộ pages trả 200 và loop tới EOF, count có thể thiếu/lặp. Chuyển sang cursor/snapshot hoặc dùng watermark/backfill, không coi EOF đơn lẻ là bảo đảm toàn vẹn tập dữ liệu thay đổi.

### 22.4. Biến thể D — Hai tenants

Tenant T1 và T2 dùng chung Java HttpClient pool nhưng có cookies hoặc access tokens khác. Pagination job T1 phải mang context T1 trong **mọi request, retry và checkpoint**. Không chia sẻ cookie jar hoặc cached page key chỉ theo cursor. Next link sang host không được allowlist phải bị chặn.

### 22.5. Kiến trúc tổng hợp

```mermaid
flowchart TB
    S["OrderSync job with tenant/snapshot context"] --> P["Pagination runner"]
    P --> G["HTTP page gateway: JDK/RestClient/WebClient"]
    G --> H["Shared connection pool, request-local auth"]
    H --> API["Partner Orders API"]
    G --> C["Validate status/body/page metadata"]
    C --> P
    P --> B["Bounded sink: upsert + checkpoint"]
    B --> DB["Orders database"]
    P -.-> M["maxPages, maxItems, bytes, deadline"]
    P -.-> R["retry budget, 429/503 backoff"]
    P -.-> O["complete/partial + stop_reason metrics"]
```

Bảo vệ **toàn pipeline**, không chỉ while loop: URI/headers, TLS/auth, HTTP status, codec, page metadata, checkpoint, connection pool và output store.

## 23. Checklist thiết kế điều kiện kết thúc

- [ ] Biết API dùng page number, offset, cursor hay Link rel=next.
- [ ] Đã xác minh page index bắt đầu từ 0 hay 1.
- [ ] Đã phân biệt totalCount, totalPages, lastPageIndex và effective pageSize.
- [ ] Có một stop predicate **được API contract bảo đảm**.
- [ ] Không mặc nhiên coi trang rỗng hoặc short page là EOF.
- [ ] Dùng hasMore/nextCursor đúng semantics và phân biệt missing/null/false.
- [ ] Nếu metadata mâu thuẫn, có contract error policy rõ.
- [ ] Không chuyển HTTP 429/503/timeout/decode failure thành items=[].
- [ ] Có maxPages hữu hạn, kiểm trước khi phát request tiếp.
- [ ] Chạm maxPages mà còn next **không** trả COMPLETE.
- [ ] Có maxItems và per-page bytes/decoded-byte budgets.
- [ ] Có overall deadline, rate limit và bounded retries.
- [ ] Có cycle guard cho self-loop và cursor/link từng dùng.
- [ ] Token length/format được validate nhưng không chỉnh opaque token tùy tiện.
- [ ] Next URL có HTTPS origin/port/path allowlist, redirect kiểm soát.
- [ ] Cursors, Authorization, Cookie và user identifiers không vào logs/metrics.
- [ ] Auth/tenant/snapshot/filter/sort không đổi giữa pages.
- [ ] Không chia sẻ user session CookieManager khi chạy nhiều jobs.
- [ ] Phân biệt pagination EOF với snapshot consistency.
- [ ] Có stable sorting/snapshot/watermark/backfill khi dữ liệu thay đổi.
- [ ] Retry một page giữ nguyên cursor cho tới khi page hợp lệ.
- [ ] Checkpoint chỉ được advance sau khi sink chấp nhận page đúng policy.
- [ ] Không silently truncate Flux bằng `take(maxPages)`.
- [ ] Không fan-out cursor pages nếu next phụ thuộc response trước.
- [ ] Đã test empty nonterminal, EOF có items, page limit off-by-one.
- [ ] Đã test missing metadata, token cycle, malformed next link, retry.
- [ ] Đã test cancellation, body size, server 503 và network reset.
- [ ] Có complete=false + stop reason cho aborted/partial jobs.
- [ ] Có metrics pages/empty/items/retries/duration/pool pressure.
- [ ] Chỉ phát hành báo cáo “đầy đủ” sau khi EOF và commit kiểm tra xong.

## 24. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Sửa đúng |
|---|---|---|
| Dừng khi `items.isEmpty()` mọi API | Thiếu dữ liệu sau empty nonterminal | Ưu tiên metadata/contract |
| Dừng khi `items.size()<limit` mọi API | Bỏ lỡ trang sau short page | Chỉ dùng nếu contract cam kết |
| `hasMore` missing bị decode thành false | EOF giả | Nullable field + validation |
| Dùng totalCount thay totalPages | Sai stop và page count | Phân biệt semantics |
| Nhầm page 0 và page 1 | Bỏ trang đầu/cuối | Xác minh index origin |
| Loop `while (next!=null)` không guard | Infinite cursor cycle | Seen tokens + maxPages/deadline |
| Không giới hạn cursor length | Memory/log abuse | Validate token bounded |
| Chạm maxPages rồi return List | Silent truncation | Exception hoặc partial explicit |
| Gửi request maxPages+1 | Vượt quota | Kiểm guard trước next fetch |
| Dừng chỉ vì nhiều empty pages | Có thể cắt hợp lệ | Empty streak là anomaly guard, không EOF |
| Catch 503 rồi trả empty list | Mất dữ liệu và che lỗi upstream | Typed HTTP failure/retry |
| Retry với cursor mới trước success | Skip page | Retry cùng cursor |
| Xử lý status 404/410 thành EOF mặc định | Bỏ qua invalid/expired cursor | Theo API contract |
| HTTP 504 coi như trang rỗng | Sai phân loại và thiếu data | HTTP gateway error |
| Bỏ qua TLS/hostname verify khi retry | Rủi ro credential leak | Sửa trust/cert, fail closed |
| Dùng next URL bất kỳ | SSRF/token exfiltration | URI origin allowlist |
| Log cursor raw | Rò continuation token | Redact/fingerprint phù hợp |
| Cache page theo cursor null | Cross-user/tenant response | Identity-aware key hoặc no-cache |
| Dùng cursor của tenant khác | Dữ liệu sai scope | Context cố định per job |
| Aggregate vô hạn | OOM | Max items/bytes hoặc streaming sink |
| Dedupe rồi cho rằng không còn missing | False completeness | Snapshot/backfill |
| Offset trên dữ liệu mutate | Skip/duplicate | Cursor/keyset/snapshot |
| Snapshot token hết hạn mà tiếp tục | Contract violation | Restart/reconcile policy |
| Reactive `expand().take(100)` | Có thể complete như đủ | Explicit PAGE_LIMIT error |
| `Flux.timeout` coi là total deadline | Slow stream có thể kéo dài | Deadline tổng riêng |
| Checkpoint trước DB commit | Mất records khi crash | Atomic commit/checkpoint |
| Không đóng response giữa retries | Pool starvation | Consume/close/cancel |
| Chỉ test HTTP 200 | Không bắt empty/cycle/off-by-one | Fault injection + fake fetcher |

## 25. Câu hỏi tự kiểm tra

1. Vì sao trang rỗng không luôn là trang cuối?
2. Khi nào được dùng `items.size()<pageSize` để dừng?
3. `totalPages` khác `totalCount` và `lastPageIndex` thế nào?
4. Với index từ 0 và totalPages=3, trang cuối là index mấy?
5. Với page number từ 1 và totalPages=3, request đầu là gì?
6. Vì sao một response có items vẫn có thể là trang cuối?
7. Nếu `hasMore=true` và `nextCursor=null`, nên xử lý thế nào?
8. Nếu `hasMore` thiếu nhưng DTO dùng primitive boolean, rủi ro gì?
9. Empty dataset có thể được biểu diễn bằng totalPages=0 như thế nào?
10. Tại sao không nên nuốt HTTP 503 rồi trả List.of()?
11. `maxPages` khác stop predicate EOF ở đâu?
12. Nếu trang thứ maxPages có hasMore=false, có được complete không?
13. Nếu trang thứ maxPages có hasMore=true, có được request trang tiếp không?
14. Vì sao item cap không thay thế byte size cap?
15. Cursor self-loop và cycle A→B→A phát hiện như thế nào?
16. Vì sao opaque cursor không nên tự parse hoặc chỉnh sửa?
17. Tại sao cần max token length và seen set?
18. Link rel=next cần kiểm tra an toàn gì trước khi gọi?
19. Có thể có SSRF từ một next URL trong response không?
20. Vì sao không đưa cursor raw vào logs/metric labels?
21. Dữ liệu mới được insert có thể làm offset pagination lặp hoặc bỏ sót record như thế nào?
22. Dedupe by ID có chữa được missing items không?
23. Stable sort key vì sao cần tie-breaker ID?
24. Snapshot consistency khác pagination EOF ra sao?
25. Nếu totalPages thay đổi giữa pages, nên xử lý thế nào?
26. Nếu API dùng page size hiệu dụng thấp hơn requested, short-page rule có đáng tin không?
27. Vì sao HttpRequest.timeout không thay thế overall scan deadline?
28. Lỗi 429/503 nên retry như thế nào mà không skip cursor?
29. Cursor expired HTTP 410 có tự nghĩa EOF không?
30. Vì sao 206 Partial Content không mặc nhiên là pagination next?
31. Với RestClient, exception HTTP status khác ResourceAccessException ra sao?
32. Tại sao WebClient `expand().take(100)` có thể silent truncate?
33. Reactive Flux có thể phát partial items trước khi onError không?
34. Khi lưu DB, checkpoint nên ghi trước hay sau khi commit page?
35. Nếu job crash sau ghi items nhưng trước checkpoint, làm sao tránh duplicate effects?
36. Tổng request attempts có thể lớn hơn pages fetched như thế nào?
37. Test nào chứng minh maxPages=2 không gửi request thứ ba?
38. Test nào phát hiện empty nonterminal mà không cắt dữ liệu?
39. Tại sao retry phải giữ auth/tenant/snapshot/query context?
40. Để báo cáo export hoàn chỉnh, phải xác minh những điều kiện nào?

## 26. Tài liệu kỹ thuật tham khảo

- **RFC 8288 — Web Linking:** [RFC 8288](https://www.rfc-editor.org/rfc/rfc8288), syntax và relation types của HTTP Link, trong đó có điều hướng `rel=next`.
- **RFC 9110 — HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110), method semantics, HTTP status, Retry-After và request/response behavior.
- **RFC 9111 — HTTP Caching:** [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111), lưu ý personalized pages và cache keys.
- **Java SE 21:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html), [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html).
- **Spring Framework 6.1:** [REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) về RestClient/WebClient, status handling, URI templates và message converters.
- **Spring Framework 6.1:** [WebClient](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/reactive/function/client/WebClient.html), [RestClient](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/client/RestClient.html).
- **Project Reactor:** [Flux](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html), liên quan `expand`, `concatWith`, `defer`, `timeout`, backpressure và cancellation.
- **Spring Data:** Phân trang và sorting abstractions như `Page`/`Slice` khi áp dụng ở tầng persistence; lưu ý API của Spring Data không tự xác định hợp đồng phân trang bên ngoài.

Các ví dụ trong bài dùng bối cảnh **Java 21, Spring Framework 6.1, Spring Boot 3.3** và hợp đồng API minh họa. Phải xác minh page index, stop metadata, cursor format, snapshot semantics, URI encoding và timeout/retry policy **trên upstream thực tế** trước khi triển khai. Hoàn tất ghi tệp STEP 4 không đồng nghĩa đã chạy vòng Content QA của STEP 6.

**Ghi nhớ:** **Chỉ kết thúc tự nhiên khi hợp đồng API xác nhận EOF.** Trang rỗng hay trang thiếu items có thể là bước tiếp hợp lệ. Dựa vào `hasNext/hasMore`, `nextCursor`, `totalPages` hoặc `Link rel=next` **đúng contract**; phát hiện token/link lặp, metadata thiếu/mâu thuẫn, và luôn đặt `maxPages`, `maxItems`, byte budget, deadline cùng retry budget. Khi chạm giới hạn, **không báo COMPLETE**. Giữ auth/tenant/snapshot/query nhất quán, chỉ advance cursor sau khi page đã thành công, bảo vệ checkpoint/sink trước partial effects, và kiểm thử empty nonterminal, off-by-one, cycles, 429/503, timeout, cancellation cùng dữ liệu thay đổi. Một HTTP client phân trang tin cậy không chỉ biết đi tới trang tiếp theo mà còn biết **chứng minh vì sao đã dừng**.
