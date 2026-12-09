# Tối ưu hóa tăng dần khi dữ liệu đầu vào thay đổi

Trong nhiều hệ thống khai báo, kết quả được suy ra từ một tập dữ liệu và một tập quy tắc. Khi dữ liệu thay đổi, cách đơn giản nhất là chạy lại toàn bộ phép tính. Cách đó dễ hiểu và thường đúng, nhưng có thể lãng phí khi chỉ một phần nhỏ đầu vào thay đổi trong khi phần lớn kết quả vẫn còn hợp lệ.

Tối ưu hóa tăng dần (incremental computation/maintenance) tìm cách tính phần thay đổi dựa trên kết quả đã có. Engine theo dõi quan hệ phụ thuộc giữa đầu vào và kết quả, xác định phần nào bị ảnh hưởng, rồi cập nhật phần đó. Một spreadsheet chỉ tính lại những ô phụ thuộc vào ô vừa sửa; build tool chỉ chạy lại task có input thay đổi; database có thể duy trì materialized view bằng các delta thay vì truy vấn lại toàn bộ bảng.

Tư duy này phù hợp với lập trình khai báo vì chương trình mô tả quan hệ hoặc kết quả mong muốn, còn engine quản lý việc cập nhật khi đầu vào đổi. Tuy nhiên, tái sử dụng kết quả chỉ an toàn khi engine biết đầy đủ dependency, semantics của phép tính, phiên bản dữ liệu và tác dụng phụ. Nếu bỏ sót một dependency, hệ thống có thể giữ lại kết quả cũ và trở nên sai mà không báo lỗi.

## 1. Tính lại toàn bộ và tính tăng dần

Giả sử hóa đơn có các dòng hàng. Mỗi dòng có quantity và unitPrice; hóa đơn có subtotal, discount, tax và total.

Một phép tính toàn phần có thể mô tả:

~~~text
subtotal = SUM(line.quantity * line.unitPrice)
discount = discountPolicy(subtotal, customer)
tax = taxPolicy(subtotal - discount, address)
total = subtotal - discount + tax
~~~

Nếu người dùng chỉ đổi quantity của một dòng, cách tính toàn phần sẽ duyệt lại tất cả dòng, tính lại discount, tax và total. Cách tăng dần chỉ cần:

1. Xác định dòng hàng vừa thay đổi.
2. Tính chênh lệch subtotal do dòng đó tạo ra.
3. Cập nhật subtotal.
4. Đánh giá lại discount và tax nếu chúng phụ thuộc subtotal.
5. Cập nhật total.

Kết quả cuối phải giống với phép tính toàn phần trên cùng một snapshot dữ liệu. Tối ưu tăng dần thay đổi lượng công việc cần làm, không được thay đổi ý nghĩa của đặc tả.

## 2. Delta là phần thay đổi của dữ liệu hoặc kết quả

Thay vì chỉ xem một giá trị mới, incremental computation thường biểu diễn thay đổi bằng delta:

- Một bản ghi được thêm.
- Một bản ghi bị xóa.
- Một field được sửa từ giá trị cũ sang giá trị mới.
- Một phần tử được thêm hoặc loại khỏi collection.
- Một tham số cấu hình hoặc quy tắc được thay đổi.

Ví dụ quantity của một dòng hàng đổi từ 2 thành 5, unitPrice là 100.000:

~~~text
oldLineTotal = 2 * 100000 = 200000
newLineTotal = 5 * 100000 = 500000
deltaSubtotal = newLineTotal - oldLineTotal = 300000
~~~

Nếu subtotal trước đó là 1.200.000, subtotal mới là 1.500.000. Engine có thể cập nhật bằng deltaSubtotal thay vì duyệt mọi dòng hàng.

Delta không phải lúc nào cũng là một số. Với collection, delta có thể là tập bản ghi thêm/xóa; với AST, delta có thể là node được thêm hoặc thay thế; với cấu hình, delta có thể là một tập key đổi giá trị.

## 3. Dependency graph cho biết phần nào cần tính lại

Engine có thể biểu diễn phép tính thành đồ thị phụ thuộc:

~~~text
line.quantity ──┐
                ├──> line.total ──┐
line.unitPrice ─┘                 |
                                  v
                             invoice.subtotal
                                  |
                  ┌───────────────┴──────────────┐
                  v                              v
             discount                       taxableBase
                                                 |
                                                 v
                                                tax

invoice.subtotal ─────┐
discount ─────────────┼──> invoice.total
tax ─────────────────┘
~~~

Khi line.quantity thay đổi, engine đi theo các cạnh phụ thuộc để tìm node downstream bị ảnh hưởng. Node không nằm trên đường phụ thuộc có thể giữ nguyên kết quả.

Đồ thị có thể được tạo tĩnh từ expression, query plan hoặc build configuration; cũng có thể được cập nhật động khi engine quan sát các dependency thực tế trong lúc chạy. Dù theo cách nào, dependency graph phải phản ánh mọi dữ liệu có thể ảnh hưởng kết quả.

## 4. Dirty marking và recomputation

Một chiến lược phổ biến là đánh dấu node bị ảnh hưởng là dirty:

1. Nhận thay đổi đầu vào.
2. Tìm node trực tiếp phụ thuộc đầu vào đó.
3. Đánh dấu các node downstream là dirty.
4. Khi cần kết quả, đánh giá lại các node dirty theo thứ tự phụ thuộc.
5. Lưu output mới và đánh dấu node là clean.

Nếu một node có nhiều dependency, node chỉ có thể được tính lại khi các dependency cần thiết đã có phiên bản phù hợp. Engine không nên tính node bằng cách trộn output mới với input cũ ngoài ý muốn.

Dirty marking có thể thực hiện ngay khi input đổi hoặc trì hoãn tới lúc kết quả được yêu cầu. Lazy recomputation giúp gộp nhiều thay đổi; eager recomputation giúp kết quả luôn sẵn sàng nhưng có thể làm nhiều công việc không cần thiết.

## 5. Invalidation và recomputation là hai việc khác nhau

Invalidation trả lời: kết quả đã lưu còn hợp lệ không? Recompute trả lời: nếu không còn hợp lệ thì tính kết quả mới bằng cách nào?

Một cache có thể invalidate entry khi dependency đổi, nhưng không biết cách cập nhật delta. Khi entry bị invalidate, lần đọc tiếp theo phải tính lại toàn bộ.

Một incremental engine giữ cả dependency graph và thuật toán delta có thể cập nhật cục bộ. Vì vậy:

- Cache invalidation là điều kiện cần để tránh dùng kết quả cũ.
- Incremental recomputation là kỹ thuật giảm công việc sau khi biết kết quả bị ảnh hưởng.
- Không có invalidation đúng thì incremental algorithm có thể trả kết quả stale.

TTL hoặc thời gian hết hạn không thay thế dependency tracking. TTL chỉ giới hạn tuổi cache; nó không chứng minh dữ liệu còn đúng trong khoảng thời gian đó.

## 6. Tái sử dụng kết quả đòi hỏi dependency đầy đủ

Một computation có thể phụ thuộc vào nhiều thứ hơn những tham số nhìn thấy trong lời gọi:

- Nội dung file hoặc record.
- Phiên bản schema.
- Phiên bản function/plugin.
- Cấu hình và feature flag.
- Locale, timezone hoặc clock.
- Principal/tenant và quyền truy cập.
- Environment variable hoặc hệ điều hành.
- Backend dialect và capability.

Nếu một dependency bị bỏ sót, cache key hoặc invalidation graph sẽ không phản ánh đầy đủ điều kiện tạo kết quả. Ví dụ, query plan được cache theo query text nhưng không theo schema version có thể trở nên không hợp lệ sau migration.

Nguyên tắc: chỉ tái sử dụng computation khi tất cả input ảnh hưởng semantics đã được nhận diện, định danh và kiểm tra phiên bản.

## 7. Snapshot và version giúp kết quả có tính nhất quán

Giả sử một query đọc hai bảng A và B. Trong lúc query đang chạy, một transaction khác cập nhật B. Nếu engine lấy dữ liệu A ở phiên bản cũ và B ở phiên bản mới mà không có snapshot nhất quán, kết quả có thể không tương ứng với bất kỳ trạng thái database hợp lệ nào.

Incremental maintenance cần biết delta thuộc phiên bản nào:

~~~text
Snapshot version 40
  A@40, B@40 -> View@40

Changes:
  A@41, B@41

Apply delta 40 -> 41
  View@41
~~~

Delta chỉ nên được áp dụng đúng thứ tự và đúng base version. Nếu bỏ lỡ một delta hoặc nhận delta lặp, engine cần phát hiện gap/duplicate và khôi phục từ snapshot hoặc checkpoint phù hợp.

Với database, transaction isolation, commit log hoặc change data capture có thể cung cấp ranh giới nhất quán. Với build system, fingerprint input và output thay thế vai trò snapshot dữ liệu.

## 8. Ví dụ incremental computation trong Java

Một phép tính tổng đơn giản có thể cập nhật bằng delta:

~~~java
final class RunningTotal {
    private BigDecimal total;

    RunningTotal(BigDecimal initialTotal) {
        this.total = initialTotal;
    }

    void replace(BigDecimal oldValue, BigDecimal newValue) {
        total = total.subtract(oldValue).add(newValue);
    }

    BigDecimal value() {
        return total;
    }
}
~~~

Nếu một dòng hàng đổi từ 200.000 thành 500.000, gọi replace với hai giá trị đó sẽ cập nhật tổng bằng chênh lệch. Đoạn code minh họa một accumulator có trạng thái; nó giả định oldValue chính xác là phần đóng góp trước đó và sự kiện thay đổi chỉ được áp dụng một lần.

Trong ứng dụng thực tế, cần quản lý event ID/version để tránh áp dụng delta trùng, xử lý đồng thời và đảm bảo thay đổi dữ liệu gốc cùng accumulator được commit nhất quán. Nếu không có các bảo đảm đó, phép tính tăng dần có thể lệch khỏi phép tính toàn phần.

## 9. Idempotency và thứ tự áp dụng delta

Một delta thường không idempotent:

~~~text
total = total + 300000
~~~

Áp dụng hai lần sẽ tăng tổng thêm 600.000. Vì vậy, engine cần một trong các cách:

- Mỗi change có ID duy nhất và được deduplicate.
- Delta mang version sequence và chỉ áp dụng nếu version trước khớp.
- Ghi delta cùng trạng thái đã áp dụng trong một transaction.
- Dùng event log có offset/checkpoint để xác định tiến độ.

Nếu nhận delta version 42 trước version 41, engine phải buffer, từ chối hoặc rebuild theo policy. Không áp dụng tùy tiện vì phép cộng có thể giao hoán nhưng nhiều phép cập nhật khác không có tính chất đó.

## 10. Incremental build: chỉ chạy lại task có input thay đổi

Build tool là một ví dụ quen thuộc của incremental computation. Mỗi task khai báo input và output:

~~~text
source files + compiler options
              |
              v
          compileJava
              |
              v
          class files
              |
              v
             jar
~~~

Nếu chỉ một file Java thay đổi, build engine có thể xác định task compile bị ảnh hưởng và chỉ biên dịch phần cần thiết theo khả năng của compiler. Task đóng gói phụ thuộc output compile nên có thể phải chạy lại; task độc lập như kiểm tra license không nhất thiết bị ảnh hưởng.

Để làm được điều đó, task cần khai báo đầy đủ:

- Input files và nội dung liên quan.
- Properties/options ảnh hưởng output.
- Toolchain và plugin version.
- Output files/directories.
- Các dependency task hoặc project.

Nếu task đọc thêm file cấu hình mà không khai báo input, build tool có thể đánh dấu task up-to-date dù output thực tế phải thay đổi. Đây là lỗi correctness do dependency thiếu, không đơn thuần là vấn đề hiệu năng.

## 11. Up-to-date checking khác với build cache

Hai cơ chế thường đi cùng nhưng khác nhau:

- **Up-to-date checking:** so sánh input/output snapshot của task trong workspace hiện tại để quyết định có cần chạy lại không.
- **Build cache:** tìm output đã được tạo bởi một lần thực thi tương đương với cùng input fingerprint, có thể ở workspace hoặc máy khác.

Một task có thể up-to-date mà không cần lấy output từ remote cache. Ngược lại, task có thể không up-to-date tại workspace hiện tại nhưng có thể khôi phục output tương ứng từ build cache.

Cache chỉ an toàn khi task deterministic trong phạm vi input đã khai báo, output được quản lý và không có side effect ẩn. Task deploy hoặc gửi email không nên được xem như task thuần có thể cache và bỏ qua tùy ý.

## 12. Memoization ở cấp expression

Memoization lưu kết quả của một phép tính theo input:

~~~text
f(x) -> result
cache[x] = result
~~~

Khi f được gọi lại với cùng x, engine có thể dùng kết quả đã lưu. Nếu f là pure và deterministic, đây là tối ưu thường an toàn.

Nhưng key phải bao gồm mọi dependency. Nếu f(x) còn đọc locale, schema version hoặc principal, chỉ dùng x làm cache key là thiếu. Kết quả có thể bị dùng sai giữa hai context.

Memoization cũng khác incremental computation:

- Memoization tái sử dụng kết quả cho cùng input.
- Incremental computation cập nhật kết quả cũ khi input thay đổi, thường bằng delta hoặc recompute một phần.

Hai kỹ thuật có thể kết hợp: memoize node không đổi và incrementally recompute node phụ thuộc input vừa thay đổi.

## 13. Incremental view maintenance trong database

Materialized view lưu trước kết quả của một query để đọc nhanh. Khi bảng nguồn thay đổi, database có thể cập nhật view bằng delta thay vì chạy lại toàn bộ query.

Ví dụ:

~~~sql
CREATE MATERIALIZED VIEW customer_totals AS
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
GROUP BY customer_id;
~~~

Nếu một order mới được thêm, view cần tăng total_amount của customer tương ứng. Nếu amount đổi từ 100 lên 150, delta là +50. Nếu order bị xóa, delta là -amount cũ.

Với một aggregate SUM, việc duy trì tăng dần khá trực tiếp nếu engine biết giá trị cũ/mới và group key. COUNT cũng có thể tăng/giảm theo số bản ghi thêm/xóa.

Không phải mọi database materialized view đều tự động được refresh incremental cho mọi query. Hỗ trợ phụ thuộc hệ quản trị, loại view và cấu trúc query; một số hệ thống chỉ hỗ trợ refresh toàn phần hoặc yêu cầu log/feature riêng.

## 14. Delta cho phép join được kết hợp như thế nào?

Với quan hệ A và B, view là phép join A ⋈ B. Nếu chỉ A thay đổi, delta của kết quả đến từ các hàng mới/xóa của A kết hợp với B hiện tại. Nếu cả A và B thay đổi trong cùng một batch, còn có phần giao giữa hai delta.

Với phép join và bag semantics, một cách biểu diễn delta khi hai phía cùng thay đổi là:

~~~text
Δ(A ⋈ B) =
    (ΔA ⋈ B)
  + (A ⋈ ΔB)
  + (ΔA ⋈ ΔB)
~~~

Trong đó phép cộng biểu diễn việc kết hợp các đóng góp theo mô hình delta; xóa có thể được biểu diễn bằng trọng số âm trong hệ thống hỗ trợ signed multiset. Công thức cụ thể phụ thuộc cách định nghĩa snapshot cũ/mới và batch update, nhưng điểm quan trọng là thay đổi ở một phía phải được kết hợp với trạng thái đúng của phía còn lại.

Nếu bỏ phần ΔA ⋈ ΔB khi cả hai phía thay đổi cùng lúc, kết quả có thể thiếu các cặp hàng được tạo ra bởi hai bản ghi mới trong cùng batch.

## 15. COUNT, SUM, AVG, MIN và MAX có chi phí duy trì khác nhau

| Aggregate | Thêm hàng | Xóa hàng |
|---|---|---|
| COUNT | Tăng 1 | Giảm 1 |
| SUM | Cộng giá trị | Trừ giá trị |
| AVG | Cập nhật sum và count | Cập nhật sum và count |
| MIN | So sánh với min hiện tại | Có thể phải tìm min mới nếu xóa min |
| MAX | So sánh với max hiện tại | Có thể phải tìm max mới nếu xóa max |

Để duy trì AVG, không nên chỉ lưu giá trị trung bình. Cần giữ tổng và số lượng:

~~~text
avg = sum / count
~~~

Khi thêm/xóa, cập nhật sum và count rồi tính lại avg; nếu count về 0, group phải được loại bỏ hoặc avg trở thành trạng thái không có giá trị theo hợp đồng view. Với MIN/MAX, nếu xóa phần tử đang giữ cực trị, engine cần cấu trúc dữ liệu phụ như ordered index hoặc multiset để tìm giá trị tiếp theo.

Các aggregate như COUNT DISTINCT hoặc percentile có thể cần state lớn hơn và thuật toán chuyên biệt. Tính tăng dần không tự động rẻ; phải xét chi phí lưu state và cập nhật.

## 16. Deletion khó hơn insertion trong một số phép tính

Nhiều phép tính có tính đơn điệu khi chỉ thêm dữ liệu: kết quả có thể mở rộng mà không cần thu hồi kết luận cũ. Xóa dữ liệu làm một số kết quả trước đây không còn đúng.

Ví dụ:

- COUNT và SUM có thể giảm khi xóa.
- MIN có thể phải tìm lại phần tử kế tiếp.
- NOT EXISTS có thể trở thành true khi bản ghi cuối cùng bị xóa.
- DISTINCT có thể phải giữ reference count để biết một giá trị còn xuất hiện ở nơi khác không.
- Top-N có thể phải tìm phần tử tiếp theo sau khi xóa một phần tử đang đứng đầu.

Một engine chỉ tối ưu cho insertion có thể không xử lý đúng deletion. Hợp đồng delta phải mô tả cả insert, delete và update (thường được biểu diễn thành delete cũ + insert mới). Nếu update làm đổi group key hoặc join key, engine phải rút đóng góp khỏi group/quan hệ cũ và thêm vào group/quan hệ mới.

## 17. Non-monotonic query cần state và invalidation cẩn thận

Một query như:

~~~sql
SELECT customer_id
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.id
);
~~~

Khi thêm một order, customer tương ứng phải bị loại khỏi view. Khi xóa order cuối cùng của customer, customer phải xuất hiện trở lại. Đây là thay đổi có thể làm kết luận đảo chiều.

Engine cần theo dõi quan hệ tồn tại hoặc đếm số hàng phù hợp theo customer. Nếu chỉ ghi nhớ “customer hiện không có order” mà không theo dõi thay đổi ở orders, view sẽ stale.

Với logic rules, negation và aggregate thường đòi hỏi stratification, dependency layer hoặc một chiến lược recomputation rõ. Không phải mọi rule đều có thể cập nhật bằng cách chỉ thêm kết luận mới.

## 18. Reactive systems và spreadsheets

Spreadsheet là ví dụ trực quan:

~~~text
A1 = 10
B1 = 20
C1 = A1 + B1
D1 = C1 * 2
~~~

Khi A1 đổi từ 10 thành 15, engine đánh dấu C1 và D1 dirty, tính lại chúng theo dependency graph. Một ô không phụ thuộc A1 không cần tính lại.

Reactive system dùng ý tưởng tương tự với signal, observable hoặc derived state. Khi source signal thay đổi, subscriber hoặc derived computation được thông báo.

Điểm cần chú ý:

- Subscription phải được hủy khi không còn dùng.
- Dependency động cần cập nhật khi nhánh điều kiện thay đổi.
- Nhiều thay đổi liên tiếp có thể được batch/coalesce.
- Thứ tự thông báo và consistency model phải rõ.
- Side effect không nên đặt trong derived computation có thể chạy lại.

## 19. Dependency động và nhánh điều kiện

Một computation có thể chỉ phụ thuộc vào một trong hai nguồn tùy điều kiện:

~~~text
result =
  if mode == "A"
  then sourceA.value
  else sourceB.value
~~~

Khi mode là A, dependency thực tế gồm mode và sourceA.value. Nếu mode đổi sang B, engine phải:

1. Gỡ dependency không còn dùng tới sourceA.value.
2. Thêm dependency sourceB.value.
3. Tính lại result.

Nếu engine chỉ giữ dependency đã thấy ở lần chạy đầu, thay đổi sourceB sau đó có thể không kích hoạt result. Ngược lại, nếu giữ mọi dependency từng thấy mà không gỡ bỏ, engine có thể tính lại quá nhiều.

Dependency động cần được thu thập trong quá trình evaluation hoặc được mô tả rõ trong AST. Khi dependency set đổi, cache entry phải được cập nhật cùng output.

## 20. Batch và coalesce nhiều thay đổi

Nếu một người dùng sửa liên tiếp 10 field, engine không nhất thiết phải recompute sau từng thao tác. Có thể gom các delta trong một transaction hoặc event loop tick:

~~~text
Changes:
  quantity: 2 -> 3
  unitPrice: 100 -> 120
  discountRate: 5% -> 10%

Coalesce changes
       |
       v
Compute affected subgraph once
       |
       v
Publish consistent result
~~~

Batching giảm công việc lặp và tránh công bố trạng thái trung gian. Nhưng nó làm tăng độ trễ trước khi kết quả mới xuất hiện. Engine cần chọn consistency/latency trade-off phù hợp với use case.

Với database transaction, các thay đổi đã commit có thể được gom theo commit boundary. Với UI reactive, có thể coalesce trong một event loop tick. Với streaming data, có thể dùng micro-batch theo thời gian hoặc số event.

## 21. Khi nào nên recompute toàn phần?

Incremental maintenance có overhead:

- Theo dõi dependency và version.
- Lưu state trung gian.
- Xử lý delta và deduplication.
- Quản lý invalidation.
- Đồng bộ nhiều writer.
- Khôi phục sau khi mất event hoặc cache.

Nếu phần lớn input thay đổi, chi phí incremental có thể lớn hơn tính lại toàn bộ. Một engine thực tế có thể chọn:

- Incremental khi delta nhỏ và state còn đáng tin.
- Recompute một partition khi thay đổi tập trung trong partition đó.
- Full recompute khi delta lớn, dependency thiếu hoặc checkpoint không hợp lệ.

Có thể dùng change ratio:

~~~text
changeRatio = affectedInputSize / totalInputSize
~~~

Ngưỡng chuyển chiến lược phải dựa trên đo đạc và cost model, không chọn một tỷ lệ cố định cho mọi workload.

Quan trọng: full recompute là fallback correctness hữu ích. Khi engine không chứng minh được state incremental còn hợp lệ, tính lại từ snapshot đáng tin cậy thường an toàn hơn tiếp tục cập nhật trên state không rõ nguồn gốc.

## 22. Query plan reuse khác với incremental result maintenance

Database query optimizer có thể cache hoặc tái sử dụng execution plan khi query shape và metadata phù hợp. Điều đó không có nghĩa kết quả query được duy trì tăng dần.

Phân biệt:

- **Plan reuse:** tái sử dụng kế hoạch thực thi cho query tương đương.
- **Result cache:** tái sử dụng kết quả đã tính nếu cache key và invalidation còn hợp lệ.
- **Incremental view maintenance:** cập nhật kết quả đã lưu theo delta của dữ liệu nguồn.
- **Adaptive optimization:** điều chỉnh lựa chọn thực thi dựa trên quan sát runtime như cardinality thực tế.

Một query có thể dùng lại plan nhưng vẫn đọc lại toàn bộ dữ liệu cần thiết. Một materialized view có thể được cập nhật incremental dù query plan dùng để đọc view không thay đổi.

## 23. Statistics thay đổi có thể làm plan cũ kém hiệu quả

Ngay cả khi query text và schema không đổi, phân bố dữ liệu có thể thay đổi. Ví dụ status PAID trước đây chỉ chiếm 1% số hàng nhưng sau một đợt migration tăng lên 90%. Plan cũ dùng index lookup có thể không còn tối ưu.

Optimizer cần xem xét:

- Statistics freshness.
- Cardinality và selectivity.
- Index và partition changes.
- Parameter values hoặc parameter sensitivity.
- Backend version và configuration.

Plan cache cần chính sách invalidation hoặc revalidation khi metadata quan trọng thay đổi. Tái sử dụng plan cũ vẫn có thể đúng về kết quả nhưng chậm hơn nhiều; trong một số trường hợp schema/capability đổi, plan cũ không còn hợp lệ và phải bị loại bỏ.

## 24. Incremental optimization trong desired-state reconciliation

Controller desired-state đọc trạng thái mong muốn và trạng thái quan sát được, rồi tính phần chênh lệch:

~~~text
Desired:
  replicas = 4
  image = v2

Observed:
  replicas = 4
  image = v1

Diff:
  update image to v2
~~~

Controller chỉ cần thực hiện thay đổi image nếu replica count đã đúng. Sau khi cập nhật, vòng reconcile tiếp theo so sánh lại desired và observed state.

Reconciliation cần idempotent: nếu observed đã bằng desired, lần chạy tiếp theo không tạo thêm thay đổi. Dependency giữa resource cần được giữ rõ; ví dụ secret/config phải sẵn sàng trước khi workload dùng chúng.

Khi desired state thay đổi trong lúc reconcile đang chạy, controller cần version hoặc generation để biết kết quả đang áp dụng thuộc revision nào. Không nên đánh dấu generation mới là đã hoàn tất nếu chỉ reconcile generation cũ.

## 25. Consistency khi nhiều nguồn cập nhật đồng thời

Giả sử hai worker cùng cập nhật subtotal:

~~~text
Initial subtotal = 100
Worker A delta = +20
Worker B delta = +30
~~~

Nếu cả hai đọc 100 rồi ghi 120 và 130, một update có thể bị mất. Kết quả đúng phải là 150.

Các cách xử lý:

- Serialize update qua một writer.
- Dùng atomic increment ở storage.
- Dùng optimistic locking/version và retry transaction.
- Partition state theo key để một partition có thứ tự event rõ.
- Dùng append-only event log rồi materialize theo offset.

Incremental computation không tự giải quyết concurrency. Cần một consistency model và cơ chế chống lost update, duplicate delta, out-of-order event.

## 26. Side effect không nên bị chạy lại như derived value

Derived computation có thể được đánh giá nhiều lần khi dependency thay đổi. Nếu đặt side effect bên trong:

~~~text
derivedResult = computeTotal(order)
  and sendEmail("total changed")
~~~

engine có thể gửi email lại mỗi lần recompute, kể cả khi output không đổi hoặc computation bị retry.

Nên tách:

1. Pure computation tạo derived value.
2. So sánh output mới với output cũ.
3. Tạo domain event nếu có chuyển trạng thái thực sự.
4. Ghi event/outbox trong transaction phù hợp.
5. Publisher gửi side effect với idempotency/deduplication.

Incremental engine có thể đánh giá lại node nhưng không nên coi mỗi lần đánh giá là một business event. Side effect cần được gắn với transition có ý nghĩa và có cơ chế chống lặp.

## 27. Error propagation và recovery của incremental state

Nếu một node bị lỗi khi recompute, các node downstream không được tiếp tục dùng output mới một phần hoặc trộn output cũ/mới mà không có semantics rõ.

Một số chính sách:

- Giữ output cũ nhưng đánh dấu stale/error để caller không nhầm là current.
- Đánh dấu toàn bộ downstream dirty/error.
- Retry nếu lỗi transient và operation thuần.
- Recompute từ checkpoint hoặc snapshot nếu delta gap.
- Chuyển full recompute khi incremental state không thể tin cậy.

Nếu một delta bị mất, không thể chỉ chờ delta tiếp theo rồi tiếp tục như bình thường. Engine cần phát hiện sequence gap bằng version/offset và rebuild hoặc replay từ nguồn sự thật.

## 28. Kiểm thử incremental bằng phép tính toàn phần làm oracle

Một cách kiểm thử mạnh là so sánh kết quả incremental với kết quả tính lại toàn phần:

~~~text
Initial input
    |
    +--> Full compute --------> Expected result
    |
    +--> Incremental engine
             |
             v
        Apply sequence of deltas
             |
             v
          Actual result

Assert Expected == Actual
~~~

Với mỗi chuỗi thay đổi, kiểm tra hai kết quả trên cùng snapshot. Đây là differential testing: full computation đóng vai trò oracle tham chiếu.

Các ca cần có:

- Insert, delete và update.
- Thay đổi key/group/join field.
- Thay đổi field không liên quan.
- Nhiều delta trong cùng batch.
- Delta trùng, thiếu hoặc sai thứ tự.
- Dependency động đổi nhánh.
- Schema/function version thay đổi.
- Node recompute thất bại giữa chừng.
- Concurrent writers và retry.
- Cache invalidation sau restart.

## 29. Property-based testing cho delta rules

Có thể kiểm tra các tính chất:

- Áp dụng một chuỗi delta rồi full recompute phải cho cùng kết quả.
- Gộp hai batch delta tương đương áp dụng tuần tự nếu semantics cho phép.
- Thay đổi input không nằm trong dependency không làm output đổi.
- Áp dụng cùng event ID hai lần không làm state tăng gấp đôi nếu contract yêu cầu deduplication.
- Sau khi rebuild từ snapshot, state incremental phải bằng state trước rebuild.
- Reconcile lặp lại khi desired state không đổi không tạo side effect mới.

Không phải mọi phép delta đều giao hoán hoặc kết hợp. Property test cần phản ánh đúng semantics của operation, không áp dụng luật đại số tùy tiện.

## 30. Benchmark phải đo cả chi phí theo dõi

So sánh incremental với full recompute cần đo:

- Thời gian nhận và chuẩn hóa delta.
- Chi phí duy trì dependency graph.
- Số node bị invalidate/recompute.
- Memory cho cache/state trung gian.
- Throughput khi nhiều thay đổi liên tục.
- Độ trễ từ input change đến output mới.
- Chi phí checkpoint, replay và recovery.
- Chi phí full recompute fallback.

Incremental thường tốt khi thay đổi nhỏ, dependency ổn định và output có thể cập nhật cục bộ. Full recompute có thể tốt hơn khi dữ liệu nhỏ, thay đổi rộng hoặc dependency tracking đắt.

Không chỉ benchmark một delta nhỏ trên dữ liệu lớn. Cần thử nhiều change ratio, workload burst, deletion, skew và concurrency.

## 31. Quan sát incremental engine trong production

Metrics hữu ích:

- Số input change và delta được áp dụng.
- Số node dirty, recompute và cache hit.
- Số lần invalidation và full recompute fallback.
- Delta lag hoặc event offset lag.
- Version gap, duplicate event và replay count.
- Thời gian propagation từ source tới derived output.
- Memory của dependency graph và materialized state.
- Số lỗi recompute và recovery.
- Output stale duration.

Log/trace nên chứa snapshot/version, computation ID, node ID và trace ID. Tránh đưa raw payload hoặc dữ liệu nhạy cảm vào metric label có cardinality cao.

Một hệ thống cần phân biệt output current, stale, partial và failed. Nếu dashboard chỉ hiển thị giá trị cũ mà không thể hiện trạng thái stale, người vận hành có thể tin nhầm dữ liệu.

## 32. Những lỗi thiết kế thường gặp

- Chỉ cache kết quả mà không theo dõi dependency đầy đủ.
- Coi TTL là cơ chế bảo đảm correctness.
- Không phân biệt plan reuse với incremental result maintenance.
- Bỏ qua delete hoặc update khi chỉ thiết kế delta cho insert.
- Không version hóa delta và snapshot.
- Áp dụng event trùng hoặc sai thứ tự.
- Không cập nhật dependency động khi nhánh điều kiện đổi.
- Giữ output cũ nhưng không đánh dấu stale khi recompute lỗi.
- Tái sử dụng plan sau schema/capability change.
- Đặt side effect trong derived computation có thể chạy lại.
- Không có fallback full recompute khi state incremental mất độ tin cậy.
- Không kiểm tra consistency khi nhiều writer cập nhật đồng thời.
- Benchmark chỉ trường hợp delta nhỏ mà bỏ qua workload thay đổi rộng.

## 33. Checklist thiết kế tối ưu hóa tăng dần

Trước khi triển khai incremental computation, hãy xác nhận:

1. Kết quả nào được tính từ những input và context nào?
2. Dependency graph có đầy đủ và có version không?
3. Delta biểu diễn insert, delete, update và config/schema change ra sao?
4. Có xử lý duplicate, out-of-order và missing delta không?
5. Snapshot/checkpoint nào là nguồn sự thật?
6. Node nào có thể cập nhật bằng delta và node nào cần recompute?
7. Aggregate, join, NOT EXISTS, DISTINCT và top-N có semantics incremental đúng không?
8. Dependency động có được thêm/gỡ khi branch thay đổi không?
9. Output cũ được đánh dấu stale/error thế nào khi recompute thất bại?
10. Nhiều writer được serialize, version hoặc deduplicate ra sao?
11. Side effect có được tách khỏi derived computation không?
12. Khi nào chuyển sang full recompute?
13. Cache key có bao gồm schema, function, policy và backend version không?
14. Có differential/property tests so với full recompute không?
15. Có benchmark nhiều change ratio, deletion, burst và concurrency không?
16. Metrics có theo dõi lag, invalidation, recompute và fallback không?

Tối ưu hóa tăng dần giúp engine chỉ cập nhật phần kết quả chịu ảnh hưởng khi dữ liệu thay đổi. Để làm đúng, hệ thống phải biết đầy đủ dependency, quản lý delta theo version, duy trì semantics của insert/delete/update và đồng bộ các lần recompute. Cache, memoization, incremental build, materialized view và desired-state reconciliation dùng chung ý tưởng tái sử dụng công việc, nhưng có hợp đồng khác nhau. Khi state incremental không còn đáng tin hoặc chi phí cập nhật cục bộ vượt lợi ích, full recompute là đường lui cần thiết để giữ tính đúng đắn.
