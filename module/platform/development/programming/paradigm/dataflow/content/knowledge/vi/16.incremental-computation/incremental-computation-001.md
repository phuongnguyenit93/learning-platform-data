# Tái tính toán toàn bộ và chỉ cập nhật phần chịu ảnh hưởng

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích incremental computation và mối liên hệ giữa dependency graph, cache và kết quả dẫn xuất.
- So sánh tái tính toán toàn bộ (full recomputation) với tái tính toán phần bị ảnh hưởng (incremental recomputation).
- Xác định tập node cần invalidation khi một nguồn dữ liệu thay đổi và sắp xếp chúng theo thứ tự phụ thuộc.
- Phân biệt invalidation-based recomputation với change propagation và cập nhật aggregate bằng delta.
- Ước lượng chi phí theo số node bị ảnh hưởng, chi phí phát hiện thay đổi, lưu state và điều phối.
- Bảo đảm tính đúng đắn khi có dữ liệu bị xóa, dependency động, cập nhật đồng thời, lỗi và retry.
- Nhận diện trường hợp incremental computation không đem lại lợi ích hoặc làm hệ thống phức tạp hơn.
- Hiện thực một dependency graph nhỏ bằng Java 17 và chỉ tính lại các node dẫn xuất chịu ảnh hưởng.

Trong **Dataflow Programming**, kết quả của một task thường phụ thuộc vào dữ liệu do các task khác tạo ra. Khi một đầu vào thay đổi, hệ thống có hai lựa chọn cơ bản: chạy lại toàn bộ đồ thị để tạo kết quả mới, hoặc lần theo quan hệ phụ thuộc để chỉ cập nhật những phần có thể bị ảnh hưởng. Cách thứ hai được gọi là **incremental computation**.

Ví dụ, một bảng tính có hàng nghìn ô công thức. Nếu người dùng chỉ đổi phí vận chuyển, không cần tính lại mọi ô; chỉ những ô phụ thuộc vào phí vận chuyển cần được cập nhật. Cùng nguyên tắc đó xuất hiện trong build system, spreadsheet, database materialized view, reactive UI, cache có dependency và pipeline phân tích dữ liệu.

Incremental computation có thể giảm đáng kể công việc khi thay đổi nhỏ và đồ thị thưa. Đổi lại, runtime phải theo dõi dependency, lưu kết quả trung gian, xác định dữ liệu nào đã lỗi thời và xử lý cập nhật đồng thời. Khi thay đổi lan đến gần như toàn bộ đồ thị, full recomputation đôi khi đơn giản và nhanh hơn.

## 1. Bài toán: đầu vào thay đổi, kết quả dẫn xuất phải cập nhật

Xét một pipeline tính giá đơn hàng. Các giá trị nguồn gồm đơn giá, số lượng, tỷ lệ giảm giá, thuế suất và phí vận chuyển:

```mermaid
flowchart TD
    PRICE["Unit price"] --> SUB["Subtotal"]
    QTY["Quantity"] --> SUB
    SUB --> DISC["Discount"]
    RATE["Discount rate"] --> DISC
    SUB --> TAXABLE["Taxable amount"]
    DISC --> TAXABLE
    TAXABLE --> TAX["Tax"]
    TAXRATE["Tax rate"] --> TAX
    TAXABLE --> TOTAL["Total"]
    TAX --> TOTAL
    SHIP["Shipping fee"] --> TOTAL
```

Các công thức:

\[
Subtotal = UnitPrice \times Quantity
\]

\[
Discount = Subtotal \times DiscountRate
\]

\[
Taxable = Subtotal - Discount
\]

\[
Tax = Taxable \times TaxRate
\]

\[
Total = Taxable + Tax + ShippingFee
\]

Giả sử chỉ **ShippingFee** thay đổi. Kết quả **Total** phải cập nhật, nhưng **Subtotal**, **Discount**, **Taxable** và **Tax** không phụ thuộc phí vận chuyển nên vẫn hợp lệ. Nếu chạy lại toàn bộ, hệ thống làm nhiều phép tính không cần thiết.

### 1.1. Dependency graph

Một dependency graph biểu diễn quan hệ “giá trị này cần giá trị kia”:

- Node nguồn (source node) chứa dữ liệu đầu vào.
- Node dẫn xuất (derived node) chứa kết quả được tính từ node khác.
- Cạnh A → B nghĩa là B phụ thuộc vào A.
- Các node dẫn xuất trong DAG có thể được tính theo thứ tự topo.

Đồ thị ở ví dụ trên là DAG vì không có đường phụ thuộc quay lại node trước. Trong đồ thị có chu trình feedback, cần có semantics lặp/fixpoint riêng; chỉ dùng một lần topo traversal là không đủ.

### 1.2. Giá trị dẫn xuất và cache

Runtime thường lưu kết quả của node đã tính để không phải tính lại mỗi lần có consumer yêu cầu. Giá trị lưu này là một dạng cache, nhưng nó chỉ hợp lệ khi tất cả dependency mà nó dựa vào vẫn ở đúng version.

Nếu Tax được tính từ Taxable version 7 và TaxRate version 3, cache có thể lưu cặp version đó. Khi TaxRate đổi sang version 4, cache cũ không còn hợp lệ dù giá trị Taxable không đổi.

## 2. Tái tính toán toàn bộ (full recomputation)

Full recomputation tính lại mọi node dẫn xuất từ các nguồn hiện tại, thường theo thứ tự topo:

1. Đọc snapshot đầu vào.
2. Bắt đầu từ các source node.
3. Tính lần lượt mọi derived node theo dependency order.
4. Công bố snapshot kết quả mới khi toàn bộ phép tính thành công.

```mermaid
flowchart TD
    CHANGE["Source changed"] --> READ["Read current inputs"]
    READ --> ALL["Recompute every derived node"]
    ALL --> COMMIT["Commit complete result"]
```

### 2.1. Ưu điểm

- **Đơn giản:** không cần xác định chính xác node nào bị ảnh hưởng.
- **Dễ kiểm chứng:** mọi derived value được tạo lại từ cùng snapshot đầu vào.
- **Ít rủi ro cache stale:** không phụ thuộc vào logic invalidation phức tạp.
- **Phù hợp batch:** nếu dữ liệu đầu vào thay đổi nhiều hoặc toàn bộ dataset được nạp lại, chạy lại toàn bộ có thể hợp lý.
- **Dễ phục hồi:** khi dependency metadata bị nghi ngờ sai, có thể dựng lại kết quả từ nguồn chuẩn.

### 2.2. Giới hạn

- Tốn CPU và I/O khi chỉ một phần nhỏ đầu vào thay đổi.
- Có thể làm tăng latency nếu graph lớn hoặc có node tính toán đắt.
- Tốn năng lượng và tài nguyên cho các kết quả không thay đổi.
- Nếu graph được phân tán, full recomputation có thể đọc lại nhiều partition và truyền nhiều dữ liệu qua network.

### 2.3. Chi phí cơ bản

Gọi V là tập node, E là tập cạnh. Với một DAG, traversal và tính lại toàn bộ graph thường có chi phí:

\[
C_{full} \approx O(|V|+|E|)+\sum_{v\in V_d} c(v)
\]

Trong đó Vd là các node dẫn xuất và c(v) là chi phí tính node v. Công thức chỉ mô tả một lượt traversal; chi phí đọc dữ liệu, network, storage và commit snapshot có thể chiếm phần lớn trong hệ thống thật.

## 3. Tái tính toán phần bị ảnh hưởng (incremental recomputation)

Incremental recomputation dùng dependency graph để xác định node dẫn xuất nào có thể bị ảnh hưởng bởi thay đổi. Thay vì chạy toàn bộ graph, hệ thống:

1. Nhận thay đổi ở source node.
2. Đi theo các cạnh phụ thuộc ngược chiều dữ liệu (reverse dependencies) để tìm các descendant.
3. Đánh dấu các node dẫn xuất trong tập đó là dirty/invalid.
4. Tính lại các node dirty theo thứ tự topo.
5. Công bố kết quả mới sau khi các node cần thiết đã được cập nhật.

```mermaid
flowchart TD
    CHANGE["Source changed"] --> FIND["Traverse reverse dependencies"]
    FIND --> DIRTY["Mark affected nodes dirty"]
    DIRTY --> ORDER["Order dirty nodes topologically"]
    ORDER --> RECOMP["Recompute only dirty nodes"]
    RECOMP --> COMMIT["Commit updated result"]
```

### 3.1. Tập bị ảnh hưởng

Với source node thay đổi s, tập node dẫn xuất có thể bị ảnh hưởng là tập các node có đường đi từ s theo chiều dependency:

\[
A(s)=\{v\in V_d\mid s\leadsto v\}
\]

A(s) là tập candidate bị ảnh hưởng. Nếu nhiều source cùng thay đổi trong một transaction, lấy hợp:

\[
A(S)=\bigcup_{s\in S} A(s)
\]

Trong ví dụ tính giá:

| Source thay đổi | Node dẫn xuất cần xem xét lại |
| --- | --- |
| ShippingFee | Total |
| TaxRate | Tax, Total |
| DiscountRate | Discount, Taxable, Tax, Total |
| Quantity | Subtotal, Discount, Taxable, Tax, Total |
| UnitPrice | Subtotal, Discount, Taxable, Tax, Total |

Nếu ShippingFee thay đổi, hệ thống không cần tính lại Subtotal hay Tax. Nếu UnitPrice thay đổi, toàn bộ nhánh tính giá phía sau bị ảnh hưởng.

### 3.2. Invalidation và recomputation

Hai bước thường được tách riêng:

- **Invalidation:** đánh dấu kết quả cache có thể đã lỗi thời.
- **Recomputation:** thực sự tính lại giá trị khi cần.

Một runtime có thể invalidation ngay khi source thay đổi nhưng trì hoãn recomputation đến khi consumer cần kết quả (lazy evaluation). Cách khác là tính lại ngay sau mỗi thay đổi (eager evaluation). Lazy có thể tránh tính các node dirty mà không ai đọc; eager giúp kết quả sẵn sàng nhưng có thể làm nhiều công việc nếu liên tiếp có update.

### 3.3. Vì sao vẫn phải dùng thứ tự topo?

Giả sử UnitPrice thay đổi. Subtotal phải được tính trước Discount và Taxable; Taxable phải được tính trước Tax và Total. Nếu tính Total trước khi Tax cập nhật, kết quả có thể dùng giá trị cũ.

Incremental computation chỉ giảm số node phải tính. Nó **không loại bỏ quan hệ thứ tự** giữa những node bị ảnh hưởng.

## 4. Invalidation, change propagation và delta update

Ba kỹ thuật có liên quan nhưng khác nhau.

### 4.1. Invalidation-based recomputation

Khi một đầu vào thay đổi, đánh dấu tất cả descendant là dirty. Sau đó tính lại các node dirty từ đầu dựa trên giá trị dependency mới.

Ví dụ: Quantity đổi từ 2 sang 3, node Subtotal bị dirty và được tính lại bằng UnitPrice × 3; các node phụ thuộc phía sau cũng được tính lại.

Ưu điểm là dễ suy luận và thường giữ semantics giống full recomputation nếu dependency graph chính xác. Nhược điểm là một descendant vẫn có thể bị tính lại dù giá trị đầu ra cuối cùng không đổi.

### 4.2. Change propagation

Change propagation truyền thay đổi qua graph theo từng node. Khi một node được tính lại:

1. So sánh giá trị mới với giá trị cũ.
2. Nếu không đổi theo semantics đã định, có thể dừng truyền thay đổi qua nhánh đó.
3. Nếu có đổi, thông báo cho consumer downstream và tiếp tục propagation.

Ví dụ DiscountRate thay đổi, nhưng Subtotal = 0. Giá trị Discount trước và sau vẫn bằng 0. Nếu hệ thống phát hiện Discount không đổi, nó có thể không cần tính lại các node phía sau nhánh discount, miễn các dependency khác cũng không đổi và semantics so sánh là đúng.

Điều này đòi hỏi quy tắc equality rõ ràng. Với floating-point, so sánh bit-for-bit có thể không phản ánh ý nghĩa nghiệp vụ; có thể cần decimal arithmetic, tolerance hoặc version/change token tùy bài toán.

### 4.3. Delta update

Với một số phép toán, không cần tính lại aggregate từ toàn bộ dữ liệu. Có thể cập nhật kết quả bằng phần chênh lệch.

Ví dụ tổng:

\[
Sum_{new}=Sum_{old}+\Delta
\]

Nếu một record đổi từ 10 thành 14:

\[
\Delta=14-10=4
\]

Do đó chỉ cần cộng thêm 4 vào tổng, thay vì đọc và cộng lại mọi record.

Với phép đếm:

- Insert: count tăng 1.
- Delete: count giảm 1.
- Update: nếu bản ghi vẫn thuộc tập, count không đổi; nếu membership thay đổi, áp dụng -1 hoặc +1.

Delta update có thể rất hiệu quả, nhưng phải quản lý duplicate, thứ tự event, delete, replay và state bền vững. Không phải phép toán nào cũng có delta đơn giản; median, exact distinct count hoặc logic có phụ thuộc toàn cục có thể cần cấu trúc dữ liệu chuyên biệt hoặc tính lại nhiều hơn.

### 4.4. So sánh ba cách

| Cách | Việc làm khi đầu vào đổi | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| Full recomputation | Tính lại toàn bộ derived graph | Đơn giản, dễ dựng lại | Tốn tài nguyên khi thay đổi nhỏ |
| Invalidation + recomputation | Dirty descendants rồi tính lại từ đầu | Dễ áp dụng cho DAG, cache | Có thể tính lại node dù output không đổi |
| Change propagation / delta | Truyền thay đổi hoặc delta qua graph | Có thể giảm mạnh công việc | Cần semantics update, state và xử lý delete/replay chính xác |

## 5. Mô hình chi phí và khi nào incremental có lợi

Incremental computation không miễn phí. Nó cần lưu reverse dependency, theo dõi version, invalidation, đồng bộ state và có thể phải xử lý nhiều metadata hơn.

Gọi:

- A là tập node candidate bị ảnh hưởng.
- c(v) là chi phí tính node v.
- C_detect là chi phí xác định thay đổi và tìm affected set.
- C_state là chi phí lưu/đọc cache, version và dependency metadata.
- C_coord là chi phí điều phối, đồng bộ và commit.

Chi phí incremental gần đúng:

\[
C_{inc}=C_{detect}+C_{state}+C_{coord}+\sum_{v\in A}c(v)
\]

Incremental có lợi khi:

\[
C_{inc}<C_{full}
\]

Không thể chỉ so sánh số node. Một node duy nhất có thể thực hiện truy vấn toàn bảng hoặc model inference đắt; nhiều node rẻ có thể vẫn ít tốn hơn. Cần xét cả cost của mỗi node và chi phí quản lý incremental state.

### 5.1. Ví dụ đồ thị lớn nhưng thay đổi nhỏ

Giả sử graph có 10.000 derived nodes. Mỗi lần cập nhật phí vận chuyển chỉ ảnh hưởng một node Total cho một đơn hàng. Nếu tính toàn bộ graph mất 2 giây còn invalidation và tính lại node đó mất 3 ms, incremental giảm đáng kể latency và CPU.

Nhưng nếu một source chung như TaxPolicy thay đổi và ảnh hưởng 9.500 node, incremental vẫn phải tính gần như toàn graph, cộng thêm chi phí tìm affected set. Khi đó batch full recomputation hoặc chia theo partition có thể đơn giản và hiệu quả hơn.

### 5.2. Tỷ lệ affected set

Một chỉ số trực quan:

\[
AffectedRatio=\frac{|A|}{|V_d|}
\]

Tỷ lệ thấp thường là tín hiệu tốt cho incremental, nhưng không phải tiêu chí quyết định duy nhất. Ví dụ AffectedRatio = 0.01 nhưng các node bị ảnh hưởng có chi phí cực cao vẫn có thể tốn đáng kể. Ngược lại, tỷ lệ 0.8 với node rất rẻ đôi khi vẫn chấp nhận được.

### 5.3. Những trường hợp full recomputation có thể tốt hơn

- Hầu hết nguồn thay đổi trong một đợt.
- Dependency graph nhỏ và mỗi node tính rất rẻ.
- Phần lớn node bị ảnh hưởng sau mỗi update.
- Dependency metadata khó lưu hoặc thay đổi liên tục.
- Cần rebuild từ dữ liệu chuẩn sau khi nghi ngờ cache/state không nhất quán.
- Full computation có thể vectorize hoặc tận dụng bulk I/O tốt hơn từng update nhỏ.

Một hệ thống thực tế có thể chọn chiến lược theo kích thước affected set: incremental khi thay đổi nhỏ, full recompute khi vượt một ngưỡng được đo bằng benchmark.

## 6. Cập nhật nhiều nguồn và gom thay đổi

Nếu nhiều source thay đổi gần nhau, tính lại sau từng thay đổi có thể lặp lại cùng công việc.

Ví dụ:

```text
Update 1: UnitPrice changes -> dirty Subtotal, Discount, Taxable, Tax, Total
Update 2: Quantity changes  -> dirty Subtotal, Discount, Taxable, Tax, Total
Update 3: TaxRate changes   -> dirty Tax, Total
```

Nếu recompute ngay sau mỗi update, các node phía sau có thể chạy ba lần. Nếu gom ba update vào cùng một transaction/batch, ta lấy hợp affected set và tính mỗi node tối đa một lần theo snapshot cuối:

\[
A(S)=A(UnitPrice)\cup A(Quantity)\cup A(TaxRate)
\]

### 6.1. Coalesce updates

Coalescing gom nhiều thay đổi cho cùng source/key trước khi recompute. Ví dụ một người dùng kéo slider liên tục tạo 50 giá trị trong 200 ms; UI chỉ cần tính lại theo giá trị cuối sau debounce hoặc animation frame, thay vì tính 50 lần.

Coalescing phù hợp khi:

- Chỉ trạng thái mới nhất có ý nghĩa.
- Intermediate states không cần phát ra downstream.
- Có thể giới hạn thời gian chờ để không làm tăng latency quá mức.

Không phù hợp khi mọi event trung gian đều có ý nghĩa nghiệp vụ, ví dụ ledger giao dịch hoặc kiểm toán cần lưu từng thay đổi.

### 6.2. Transaction boundary và snapshot consistency

Nếu một lần cập nhật sửa nhiều source liên quan, downstream không nên quan sát trạng thái nửa cũ nửa mới. Có thể dùng transaction/version:

1. Nhận nhóm source updates với inputVersion = n+1.
2. Tính affected set cho toàn nhóm.
3. Tính derived nodes dựa trên snapshot version n+1.
4. Chỉ commit kết quả khi mọi node cần thiết hoàn tất.
5. Công bố một snapshot version mới.

Điều này tránh Total được tính từ UnitPrice mới nhưng TaxRate cũ nếu hai giá trị thuộc cùng một thay đổi nghiệp vụ.

## 7. Dependency động và invalidation chính xác

Không phải mọi dependency graph đều cố định. Một node có thể phụ thuộc vào những node khác tùy dữ liệu hoặc điều kiện runtime.

Ví dụ:

```text
if customerType == "BUSINESS":
    tax = businessTaxPolicy(region)
else:
    tax = consumerTaxPolicy(region)
```

Khi customerType đổi từ BUSINESS sang CONSUMER, dependency của tax cũng đổi. Runtime phải cập nhật reverse dependency:

- Gỡ cạnh tới businessTaxPolicy nếu không còn được dùng.
- Thêm cạnh tới consumerTaxPolicy.
- Invalidate tax và descendants.

Nếu chỉ giữ dependency cũ, một thay đổi ở business policy có thể làm invalidation thừa; tệ hơn, thay đổi ở consumer policy có thể không làm tax được tính lại vì cạnh cần thiết chưa được đăng ký.

### 7.1. Dynamic dependency tracking

Một cách phổ biến là ghi nhận những node được đọc trong lúc tính derived node. Khi node tax chạy, runtime thu thập dependency thực tế của lần chạy đó rồi thay thế tập dependency cũ bằng tập mới sau khi computation thành công.

Phải cập nhật dependency metadata một cách nguyên tử hoặc theo version để consumer không quan sát một graph ở trạng thái nửa cũ nửa mới.

### 7.2. Dependency ẩn

Một hàm dẫn xuất có thể đọc biến môi trường, thời gian hiện tại, file ngoài, cấu hình hoặc dịch vụ mà không khai báo trong graph. Khi nguồn ẩn thay đổi, runtime không biết cần invalidation node nào.

Ví dụ hàm calculateTax(amount) đọc currentTaxRate từ global singleton. Nếu tax rate thay đổi nhưng không có source node hoặc version dependency tương ứng, cache có thể stale.

Để incremental computation đúng, mọi yếu tố ảnh hưởng kết quả cần được biểu diễn như dependency hoặc được đưa vào key/version của computation.

## 8. Insert, update và delete trong incremental computation

Incremental không chỉ xử lý giá trị mới. Dữ liệu có thể được thêm, sửa hoặc xóa.

### 8.1. Insert

Khi thêm một record, xác định những aggregate/view mà record mới thuộc về rồi áp dụng delta. Ví dụ tổng doanh thu theo cửa hàng tăng thêm số tiền của record.

### 8.2. Update

Nếu record đổi từ giá trị cũ sang mới, delta thường là:

\[
\Delta = NewValue - OldValue
\]

Với aggregate có điều kiện, cần đánh giá membership trước và sau update. Nếu record chuyển từ cửa hàng A sang B, phải trừ khỏi aggregate A và cộng vào aggregate B.

### 8.3. Delete

Delete cần thông tin về đóng góp cũ của record. Nếu chỉ nhận một tombstone chứa ID nhưng không có giá trị cũ, hệ thống cần lookup state/index để biết phải trừ bao nhiêu khỏi aggregate.

Với sum:

\[
Sum_{new}=Sum_{old}-DeletedValue
\]

Với count, giảm 1. Với min/max, xóa phần tử hiện là cực trị có thể buộc tìm cực trị mới từ các phần tử còn lại; delta update không phải lúc nào cũng O(1).

### 8.4. Duplicate và replay

Nếu một delta insert được áp dụng hai lần, tổng có thể tăng gấp đôi. Nếu consumer retry sau khi đã commit nhưng chưa ack, hệ thống cần idempotency key, event ID, offset hoặc transaction để tránh áp dụng delta trùng.

Với nguồn có thể replay, nên lưu checkpoint/version và bảo đảm mỗi change được áp dụng đúng một lần về mặt logic, hoặc thiết kế operation idempotent/commutative phù hợp.

## 9. Incremental aggregation và materialized view

Incremental computation đặc biệt hữu ích khi duy trì kết quả tổng hợp từ dữ liệu thay đổi liên tục.

Ví dụ bảng orders và materialized view tổng doanh thu theo storeId:

```sql
SELECT store_id, SUM(amount)
FROM orders
GROUP BY store_id;
```

Nếu có một đơn mới, không nhất thiết chạy lại truy vấn trên toàn bảng. Có thể cập nhật view:

```text
store-1 total = old total + new order amount
```

Nếu một đơn đổi cửa hàng hoặc số tiền, áp dụng delta âm cho giá trị cũ và delta dương cho giá trị mới.

### 9.1. Change log và change data capture

Database hoặc event source có thể phát change log gồm insert/update/delete. Consumer dùng các thay đổi đó để cập nhật materialized state.

Một change record hữu ích thường có:

- Entity/key bị thay đổi.
- Operation type: insert, update hoặc delete.
- Giá trị trước/sau hoặc delta cần thiết.
- Source version/sequence/offset.
- Event timestamp hoặc commit timestamp.

Nếu chỉ có after-image, một số phép tính vẫn có thể cập nhật, nhưng update/delete có thể cần đọc giá trị cũ từ state hiện tại.

### 9.2. Khi phép tổng hợp không dễ đảo ngược

SUM và COUNT có delta đơn giản. MIN/MAX khi xóa cực trị cần tìm lại phần tử kế tiếp. Exact distinct count cần cấu trúc theo dõi membership và reference count. Median cần cấu trúc thứ tự hoặc có thể phải tính lại một phần lớn dữ liệu.

Do đó, “incremental” không đồng nghĩa “mỗi thay đổi chỉ tốn O(1)”. Chi phí phụ thuộc phép toán, cấu trúc state và loại thay đổi.

## 10. Tính đúng đắn, version và đồng thời

Incremental computation phải tạo kết quả tương đương với việc tính lại từ cùng một snapshot nguồn. Đây là tiêu chuẩn kiểm chứng quan trọng:

\[
Result_{incremental}(S)=Result_{full}(S)
\]

với cùng snapshot S, cùng semantics và cùng cấu hình.

### 10.1. Snapshot/version

Mỗi source update có thể tăng version. Derived node lưu version dependency mà nó đã dùng. Cache chỉ hợp lệ nếu các version hiện tại khớp với version được ghi nhận.

```text
Subtotal computed from UnitPrice@v8 and Quantity@v4
Tax computed from Taxable@v12 and TaxRate@v2
```

Nếu TaxRate chuyển sang v3, Tax phải dirty dù Taxable không đổi.

### 10.2. Concurrent updates

Hai source có thể thay đổi đồng thời và cùng ảnh hưởng một derived node. Nếu hai worker recompute cùng node từ snapshot khác nhau rồi commit không có kiểm soát, kết quả cũ có thể ghi đè kết quả mới.

Các chiến lược thường gặp:

- Serialize updates theo key/partition.
- Dùng version và compare-and-set khi commit.
- Tính trên immutable snapshot rồi atomically publish snapshot mới.
- Dùng transaction hoặc barrier cho nhóm update cần nhất quán.
- Hủy hoặc bỏ kết quả computation có version cũ hơn version hiện hành.

### 10.3. Purity và side effect

Derived computation lý tưởng là hàm thuần: cùng input tạo cùng output và không tạo side effect. Khi invalidation/retry, runtime có thể chạy node nhiều lần. Nếu node gửi email, trừ tiền hoặc ghi dữ liệu ngoài, việc tính lại có thể lặp side effect.

Nên tách:

- **Computation:** tính giá trị dẫn xuất, có thể chạy lại an toàn.
- **Commit/effect:** thực hiện side effect sau khi kết quả được xác nhận, có idempotency hoặc transaction.

Nếu kết quả phụ thuộc thời gian, random, trạng thái dịch vụ hoặc cấu hình bên ngoài, các yếu tố đó phải được đưa vào input/version hoặc xử lý bằng một ranh giới snapshot rõ ràng.

## 11. Java 17: dependency graph và recompute node bị ảnh hưởng

Ví dụ dưới đây triển khai dependency graph cố định cho phép tính đơn hàng. Khi ShippingFee đổi, chỉ Total được tính lại. Khi UnitPrice đổi, các node downstream trong nhánh tính giá được đánh dấu dirty và tính theo thứ tự topo.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.List;

public class IncrementalRecomputeDemo {
    enum Node {
        UNIT_PRICE, QUANTITY, DISCOUNT_RATE, TAX_RATE, SHIPPING_FEE,
        SUBTOTAL, DISCOUNT, TAXABLE, TAX, TOTAL
    }

    private static final EnumSet<Node> SOURCES = EnumSet.of(
        Node.UNIT_PRICE, Node.QUANTITY, Node.DISCOUNT_RATE,
        Node.TAX_RATE, Node.SHIPPING_FEE
    );

    private static final List<Node> TOPOLOGICAL_ORDER = List.of(
        Node.SUBTOTAL, Node.DISCOUNT, Node.TAXABLE, Node.TAX, Node.TOTAL
    );

    private final EnumMap<Node, Double> values = new EnumMap<>(Node.class);
    private final EnumMap<Node, EnumSet<Node>> dependents =
        new EnumMap<>(Node.class);
    private final EnumSet<Node> dirty = EnumSet.noneOf(Node.class);
    private final List<Node> lastRecomputed = new ArrayList<>();

    public IncrementalRecomputeDemo() {
        for (Node node : Node.values()) {
            dependents.put(node, EnumSet.noneOf(Node.class));
        }

        // Edges point from a dependency to the derived node that reads it.
        addEdge(Node.UNIT_PRICE, Node.SUBTOTAL);
        addEdge(Node.QUANTITY, Node.SUBTOTAL);
        addEdge(Node.SUBTOTAL, Node.DISCOUNT);
        addEdge(Node.DISCOUNT_RATE, Node.DISCOUNT);
        addEdge(Node.SUBTOTAL, Node.TAXABLE);
        addEdge(Node.DISCOUNT, Node.TAXABLE);
        addEdge(Node.TAXABLE, Node.TAX);
        addEdge(Node.TAX_RATE, Node.TAX);
        addEdge(Node.TAXABLE, Node.TOTAL);
        addEdge(Node.TAX, Node.TOTAL);
        addEdge(Node.SHIPPING_FEE, Node.TOTAL);
    }

    private void addEdge(Node dependency, Node derived) {
        dependents.get(dependency).add(derived);
    }

    public void setSource(Node node, double value) {
        if (!SOURCES.contains(node)) {
            throw new IllegalArgumentException("Not a source node: " + node);
        }
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException("Source must be finite");
        }

        Double oldValue = values.put(node, value);
        if (oldValue == null || Double.compare(oldValue, value) != 0) {
            markDescendantsDirty(node);
        }
    }

    private void markDescendantsDirty(Node source) {
        var queue = new ArrayDeque<Node>();
        var visited = EnumSet.noneOf(Node.class);
        queue.add(source);

        while (!queue.isEmpty()) {
            Node current = queue.removeFirst();
            if (!visited.add(current)) {
                continue;
            }
            for (Node dependent : dependents.get(current)) {
                dirty.add(dependent);
                queue.addLast(dependent);
            }
        }
    }

    public void recompute() {
        lastRecomputed.clear();
        for (Node node : TOPOLOGICAL_ORDER) {
            if (dirty.remove(node)) {
                values.put(node, calculate(node));
                lastRecomputed.add(node);
            }
        }
    }

    private double calculate(Node node) {
        return switch (node) {
            case SUBTOTAL -> values.get(Node.UNIT_PRICE) * values.get(Node.QUANTITY);
            case DISCOUNT -> values.get(Node.SUBTOTAL) * values.get(Node.DISCOUNT_RATE);
            case TAXABLE -> values.get(Node.SUBTOTAL) - values.get(Node.DISCOUNT);
            case TAX -> values.get(Node.TAXABLE) * values.get(Node.TAX_RATE);
            case TOTAL -> values.get(Node.TAXABLE) + values.get(Node.TAX)
                    + values.get(Node.SHIPPING_FEE);
            default -> throw new IllegalArgumentException("Cannot derive source: " + node);
        };
    }

    public double value(Node node) {
        Double value = values.get(node);
        if (value == null) {
            throw new IllegalStateException("Node has not been computed: " + node);
        }
        return value;
    }

    public List<Node> lastRecomputed() {
        return List.copyOf(lastRecomputed);
    }

    public static void main(String[] args) {
        var graph = new IncrementalRecomputeDemo();
        graph.setSource(Node.UNIT_PRICE, 100.0);
        graph.setSource(Node.QUANTITY, 2.0);
        graph.setSource(Node.DISCOUNT_RATE, 0.10);
        graph.setSource(Node.TAX_RATE, 0.10);
        graph.setSource(Node.SHIPPING_FEE, 5.0);
        graph.recompute();
        System.out.println("Initial total = " + graph.value(Node.TOTAL));
        System.out.println("Computed = " + graph.lastRecomputed());

        graph.setSource(Node.SHIPPING_FEE, 8.0);
        graph.recompute();
        System.out.println("After shipping update = " + graph.value(Node.TOTAL));
        System.out.println("Recomputed = " + graph.lastRecomputed());

        graph.setSource(Node.UNIT_PRICE, 120.0);
        graph.recompute();
        System.out.println("After price update = " + graph.value(Node.TOTAL));
        System.out.println("Recomputed = " + graph.lastRecomputed());
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac IncrementalRecomputeDemo.java
java IncrementalRecomputeDemo
```

Kết quả chính cần quan sát:

```text
Initial total = 203.0
Computed = [SUBTOTAL, DISCOUNT, TAXABLE, TAX, TOTAL]
After shipping update = 206.0
Recomputed = [TOTAL]
After price update = 245.6
Recomputed = [SUBTOTAL, DISCOUNT, TAXABLE, TAX, TOTAL]
```

Ví dụ dùng invalidation-based recomputation: markDescendantsDirty đi qua reverse dependencies; recompute chỉ chạy node dirty theo thứ tự topo. Nếu source được gán lại cùng giá trị, graph không invalidation. Nó chưa triển khai dynamic dependencies, concurrency, snapshot version hoặc delta aggregation.

## 12. Kiểm chứng incremental với full recomputation

Một cách kiểm thử mạnh là dùng full recomputation làm oracle tham chiếu. Với cùng snapshot đầu vào:

1. Tính kết quả bằng đường full recomputation.
2. Áp dụng một chuỗi source updates lên runtime incremental.
3. So sánh tất cả derived outputs mà hệ thống công bố.
4. Lặp với insert, update, delete, nhiều source thay đổi cùng lúc và thứ tự event khác nhau.

Nếu kết quả khác nhau, kiểm tra:

- Thiếu cạnh reverse dependency.
- Dependency động chưa được cập nhật.
- Invalidation bỏ sót node downstream.
- Recompute sai thứ tự topo.
- Cache dùng version cũ.
- Delete không trừ đúng đóng góp cũ.
- Delta bị áp dụng trùng hoặc sai thứ tự.
- Kết quả được tính từ nhiều snapshot không nhất quán.

### 12.1. Property-based và randomized testing

Có thể tạo ngẫu nhiên graph DAG nhỏ, source values và chuỗi update. Sau mỗi batch update, so sánh incremental result với kết quả tính lại toàn bộ. Cách này giúp phát hiện trường hợp nhiều source cùng ảnh hưởng một node hoặc graph có nhiều nhánh hội tụ.

Với floating-point, cần quy định tolerance so sánh. Với tiền tệ hoặc dữ liệu cần chính xác thập phân, dùng kiểu decimal/fixed-point phù hợp thay vì so sánh double.

## 13. Quan sát và tối ưu vận hành

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| source_changes_total | Số lần source update |
| affected_nodes_per_update | Số node bị đánh dấu dirty trung bình/mỗi update |
| affected_ratio | Tỷ lệ node bị ảnh hưởng trên tổng derived nodes |
| recomputed_nodes_total | Số node thực sự được tính lại |
| recompute_duration_seconds | Thời gian recompute theo update/batch |
| invalidation_duration_seconds | Thời gian tìm và đánh dấu affected set |
| cache_hit_ratio | Tỷ lệ kết quả có thể tái sử dụng |
| stale_cache_rejected_total | Số cache bị từ chối do version không khớp |
| full_rebuild_total | Số lần fallback sang full recomputation |
| incremental_fallback_total | Số lần incremental không thể tiếp tục an toàn |

Đây là tên metric gợi ý. Không dùng entityId hoặc nodeId duy nhất làm label có cardinality không giới hạn; dùng log/trace để điều tra một update cụ thể.

### 13.1. Các kịch bản benchmark

- Một source thay đổi và chỉ ảnh hưởng một leaf.
- Một source gốc ảnh hưởng gần toàn bộ graph.
- Nhiều source thay đổi cùng transaction.
- Một node có chi phí rất cao nhưng affected set nhỏ.
- Một đợt update lớn làm affected set vượt ngưỡng.
- Dependency động thay đổi thường xuyên.
- Delete làm mất giá trị cực trị hoặc membership của aggregate.
- Concurrent updates cùng key và khác key.
- Restart sau khi invalidation đã ghi nhưng trước khi recompute commit.

Đo riêng thời gian phát hiện affected set, tính lại node, commit và thời gian chờ. Nếu chỉ đo tổng thời gian, khó biết incremental đang tốn ở dependency traversal, computation hay coordination.

## 14. Quy trình lựa chọn chiến lược

1. **Mô hình hóa dependency:** xác định source, derived node, cạnh và dependency ẩn.
2. **Đánh giá tần suất thay đổi:** mỗi lần thay đổi ảnh hưởng một phần nhỏ hay phần lớn graph?
3. **Ước lượng cost:** chi phí node, traversal, cache/state, network và commit.
4. **Chọn phương pháp:** full recomputation, invalidation/recompute, change propagation hoặc delta update.
5. **Chọn eager/lazy:** tính ngay khi source đổi hay chờ consumer yêu cầu.
6. **Định nghĩa version/snapshot:** bảo đảm các derived values dùng cùng một phiên bản input.
7. **Xử lý insert/update/delete:** xác định cách áp dụng delta và phục hồi khi replay.
8. **Đặt ngưỡng fallback:** chuyển sang full recomputation khi affected set hoặc chi phí incremental quá lớn.
9. **Kiểm chứng bằng oracle:** so sánh incremental output với full output trên cùng snapshot.
10. **Theo dõi vận hành:** affected ratio, recompute duration, cache stale, backlog và fallback.

## 15. Bài tập thực hành

### Bài 1: xác định affected set

Cho graph:

```text
A -> C -> E
B -> C
B -> D -> F
C -> F
```

1. Nếu A thay đổi, node dẫn xuất nào bị ảnh hưởng?
2. Nếu B thay đổi, node nào bị ảnh hưởng?
3. Nếu cả A và B thay đổi trong cùng transaction, vì sao nên hợp affected set trước khi recompute?

### Bài 2: so sánh chi phí

Một graph có 5.000 derived nodes. Full recomputation mất 400 ms. Một update thường ảnh hưởng 20 node; invalidation traversal và commit mất 4 ms, còn 20 node đó tính hết 12 ms.

1. Ước lượng tổng incremental cost.
2. So sánh với full recomputation.
3. Nếu một update khác ảnh hưởng 4.800 node và chi phí mỗi node tương tự, có nên mặc định dùng incremental không?

### Bài 3: change propagation

Discount = Subtotal × DiscountRate. Subtotal = 0. Discount rate đổi từ 10% sang 20%.

1. Giá trị Discount có đổi không?
2. Nếu runtime so sánh output và thấy không đổi, có thể dừng propagation qua nhánh này không?
3. Điều kiện nào phải đúng để việc dừng đó an toàn?

### Bài 4: delta update với delete

Materialized view lưu tổng doanh thu theo cửa hàng. Một record ở store A có amount 500 bị xóa.

1. Delta áp dụng cho aggregate của store A là bao nhiêu?
2. Nếu chỉ nhận tombstone chứa orderId, hệ thống cần thông tin nào để cập nhật đúng?
3. Vì sao áp dụng cùng delete event hai lần có thể làm aggregate sai?

### Bài 5: dependency động

Một node Tax phụ thuộc vào BusinessPolicy khi khách hàng là doanh nghiệp, và ConsumerPolicy khi khách hàng cá nhân. Khách hàng đổi loại.

1. Vì sao chỉ invalidation descendants theo graph cũ có thể không đủ?
2. Runtime cần cập nhật metadata nào?
3. Khi nào nên commit dependency set mới?

### Bài 6: version và concurrency

Worker 1 tính Total từ source version 10 nhưng hoàn tất chậm. Worker 2 đã tính và commit Total từ source version 11.

1. Vì sao không được để Worker 1 ghi đè kết quả version 11?
2. Nêu hai cách ngăn stale commit.
3. Vì sao snapshot consistency quan trọng khi nhiều source cùng đổi?

### Bài 7: chọn full hay incremental

Đề xuất chiến lược cho từng tình huống:

1. Một bảng nhỏ có 50 dòng, mọi dòng thường thay đổi cùng lúc.
2. Một graph 1 triệu node, mỗi update thường chỉ ảnh hưởng 3 node.
3. Một chính sách thuế toàn quốc thay đổi và ảnh hưởng hầu hết đơn hàng.
4. Một dashboard aggregate nhận hàng nghìn insert/update/delete mỗi giây.

### Đáp án tham khảo

- **Bài 1:** A ảnh hưởng C, rồi E và F; B ảnh hưởng C, D, rồi E qua C và F qua cả C/D; hợp hai affected set để mỗi node chỉ được đánh dấu/tính một lần trong transaction.
- **Bài 2:** Incremental khoảng 4 + 12 = 16 ms, nhanh hơn đáng kể so với 400 ms. Với 4.800 node, phần computation đã gần full cost và còn overhead traversal/commit; cần benchmark và có thể chuyển sang full recomputation.
- **Bài 3:** Discount vẫn bằng 0. Có thể dừng propagation nếu output equality đúng theo semantics, các dependency khác không đổi và downstream chỉ phụ thuộc giá trị Discount chứ không phụ thuộc việc version/rate đã đổi. Nếu downstream cần audit/version của rate, vẫn phải truyền thay đổi metadata.
- **Bài 4:** Delta là -500. Cần old amount và storeId cũ (hoặc state lookup theo orderId). Áp dụng delete hai lần trừ 1.000 nếu không có event ID/version hoặc cơ chế idempotency.
- **Bài 5:** Graph cũ có thể còn cạnh tới policy cũ và thiếu cạnh tới policy mới. Cần cập nhật forward/reverse dependency theo nhánh thực tế, invalidate Tax và descendants, rồi commit dependency set mới nguyên tử sau khi computation mới thành công.
- **Bài 6:** Worker 1 có snapshot cũ và có thể ghi đè kết quả mới. Dùng version check/compare-and-set hoặc atomically publish snapshot chỉ nếu version vẫn hiện hành; serialize updates theo key cũng là một lựa chọn. Nhiều source cần cùng snapshot để tránh kết quả pha trộn giá trị cũ/mới.
- **Bài 7:** (1) Full recomputation đơn giản; (2) Incremental recomputation phù hợp; (3) Có thể batch full recompute theo partition vì affected set gần toàn bộ; (4) Delta update/materialized view maintenance phù hợp nếu phép aggregate hỗ trợ delta, kèm dedup, ordering và checkpoint.

## Tổng kết

Full recomputation tính lại mọi node dẫn xuất và phù hợp khi graph nhỏ, thay đổi lan rộng hoặc cần rebuild từ nguồn chuẩn. Incremental computation theo dependency graph để invalidation và chỉ tính lại phần có thể bị ảnh hưởng; change propagation có thể dừng khi output không đổi, còn delta update áp dụng trực tiếp phần chênh lệch cho các phép toán phù hợp. Lợi ích phụ thuộc kích thước affected set và chi phí node, nhưng phải tính cả overhead dependency, cache, version và coordination. Để giữ đúng kết quả, mọi dependency ảnh hưởng phải được khai báo, các update phải dùng snapshot nhất quán, delete/replay phải có semantics rõ và stale computation không được commit đè lên version mới. Một hệ thống tốt có thể kết hợp incremental cho thay đổi nhỏ với full recomputation khi thay đổi quá rộng hoặc cần phục hồi.
