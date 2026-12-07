# Biểu diễn thêm, cập nhật và xóa dữ liệu

## 1. Vì sao tính toán gia tăng cần biểu diễn thay đổi?

Trong **DATAFLOW_PROGRAMMING**, dữ liệu đi qua đồ thị các tác vụ và tạo ra kết quả trung gian hoặc kết quả cuối. Nếu nguồn chỉ thêm dữ liệu, một số phép tính có thể tiếp tục từ kết quả đã có. Nhưng dữ liệu thực tế còn được cập nhật và xóa: khách hàng đổi địa chỉ, đơn hàng đổi trạng thái, giao dịch bị hủy hoặc bản ghi được sửa sau khi đối soát.

Nếu mỗi thay đổi đều buộc hệ thống đọc lại toàn bộ dữ liệu và tính lại mọi kết quả, chi phí sẽ tăng theo kích thước tập dữ liệu thay vì theo phần dữ liệu thực sự thay đổi. **Tính toán gia tăng (incremental computation)** giải quyết vấn đề bằng cách biểu diễn thay đổi thành các delta và chỉ cập nhật phần trạng thái/kết quả bị ảnh hưởng.

Ví dụ một bảng đơn hàng có ba bản ghi. Tổng doanh thu ban đầu là 1.500.000 đồng. Một đơn hàng tăng giá trị từ 500.000 lên 650.000 đồng. Hệ thống có thể cập nhật tổng bằng cách trừ 500.000 và cộng 650.000, thay vì quét lại toàn bộ bảng.

Ba thao tác dữ liệu cơ bản là:

- **Insert:** thêm một bản ghi mới vào tập dữ liệu.
- **Update:** thay đổi giá trị của một bản ghi hiện có.
- **Delete:** loại một bản ghi khỏi tập dữ liệu hiện tại.

Trong mô hình delta có dấu, thêm thường được biểu diễn bằng trọng số +1, xóa bằng -1; cập nhật được biểu diễn bằng một delta âm cho giá trị cũ và một delta dương cho giá trị mới.

```mermaid
flowchart LR
    S["Snapshot hiện tại"] --> D["Áp dụng delta"]
    C["Insert / Update / Delete"] --> D
    D --> N["Snapshot mới"]
    N --> A["Cập nhật aggregate / join"]
    A --> O["Kết quả gia tăng"]
```

Bài học thuộc chương **Tính toán gia tăng** của module **DATAFLOW_PROGRAMMING**. Sau bài này, bạn có thể:

- Biểu diễn insert, update và delete bằng change event hoặc signed delta.
- Phân biệt snapshot, change log và trạng thái hiện tại.
- Tính cập nhật cho count, sum, group-by và join mà không quét lại toàn bộ dữ liệu.
- Xử lý update bằng cách rút giá trị cũ và thêm giá trị mới.
- Dùng version, event ID, tombstone và transaction boundary để kiểm soát replay, trùng lặp và thứ tự.
- Hiện thực một bộ duy trì trạng thái gia tăng bằng Java.

## 2. Snapshot và change log

**Snapshot** mô tả trạng thái dữ liệu tại một thời điểm. Ví dụ bảng đơn hàng hiện có các dòng O-1, O-2, O-3 cùng giá trị hiện tại của từng dòng.

**Change log** mô tả các thay đổi xảy ra theo thời gian. Một log có thể ghi INSERT O-4, UPDATE O-2 hoặc DELETE O-1. Khi áp dụng lần lượt các thay đổi hợp lệ lên snapshot ban đầu, ta thu được snapshot mới.

| Khái niệm | Nội dung | Câu hỏi được trả lời |
|---|---|---|
| Snapshot | Các bản ghi đang tồn tại | Dữ liệu hiện tại là gì? |
| Change event | Một thao tác hoặc thay đổi | Điều gì vừa thay đổi? |
| Change log | Chuỗi thay đổi có thứ tự | Những thay đổi nào đã xảy ra? |
| Delta batch | Tập thay đổi trong một epoch/transaction | Cần cập nhật gì trong lần tính này? |
| Materialized result | Kết quả được duy trì từ dữ liệu nguồn | Kết quả hiện tại sau các thay đổi là gì? |

Snapshot phù hợp để khởi tạo hoặc khôi phục trạng thái. Change log phù hợp để cập nhật liên tục. Một hệ thống thường kết hợp cả hai: nạp snapshot nhất quán tại một vị trí log, sau đó tiếp tục đọc các thay đổi mới hơn vị trí đó.

### 2.1. Delta là thay đổi, không phải toàn bộ bản ghi

Một delta chỉ cần mang đủ thông tin để operator cập nhật trạng thái. Với phép tính tổng, delta có thể chỉ cần phần chênh lệch. Với một join, operator có thể cần khóa và các trường tham gia điều kiện join. Với một bản ghi cần audit, hệ thống có thể cần cả before image và after image.

Ví dụ, nếu giá trị một đơn hàng đổi từ 500.000 sang 650.000:

| Dạng biểu diễn | Nội dung |
|---|---|
| Before/after | before=500000, after=650000 |
| Signed delta | (500000, -1) và (650000, +1) |
| Numeric difference | +150000 |

Numeric difference đủ cho phép cộng tổng, nhưng không đủ để cập nhật mọi cấu trúc khác. Nếu bản ghi tham gia join theo trạng thái hoặc nhóm theo khu vực, operator cần biết giá trị cũ và mới để rút nó khỏi nhóm cũ và thêm vào nhóm mới.

## 3. Biểu diễn delta có dấu

Một mô hình phổ biến xem dữ liệu là **multiset (bag)**: mỗi tuple có thể xuất hiện nhiều lần. Delta là một tập các cặp (tuple, weight), trong đó weight dương biểu thị thêm multiplicity, weight âm biểu thị rút multiplicity.

Ký hiệu:

- S: multiset hiện tại.
- ΔS: delta cần áp dụng.
- ⊎: phép cộng multiset.

Trạng thái mới:

\\[
S'=S\\uplus\\Delta S
\\]

Ví dụ:

| Delta | Ý nghĩa |
|---|---|
| (Order(O-1, 500000), +1) | Thêm một bản ghi đơn hàng |
| (Order(O-1, 500000), -1) | Rút một bản ghi có giá trị đó |
| (Order(O-1, 650000), +1) | Thêm phiên bản mới của đơn hàng |

### 3.1. Update là retract cũ và insert mới

Giả sử quan hệ hiện tại có:

```text
Order(O-1, amount=500000, region=North)
```

Sau cập nhật:

```text
Order(O-1, amount=650000, region=South)
```

Delta tương đương:

```text
- Order(O-1, 500000, North)
+ Order(O-1, 650000, South)
```

Phần tử cũ bị rút khỏi mọi phép tính phụ thuộc; phần tử mới được đưa vào. Cùng một cơ chế delta có thể xử lý cả insert, update và delete:

| Thao tác | Delta |
|---|---|
| Insert x | +x |
| Delete x | -x |
| Update x thành y | -x, +y |

### 3.2. Trọng số và multiplicity

Nếu một tuple xuất hiện hai lần trong multiset, multiplicity của nó là 2. Delta -1 làm multiplicity giảm còn 1; delta -2 loại bỏ cả hai lần xuất hiện. Với một quan hệ có semantics set, multiplicity thường chỉ là 0 hoặc 1. Với SQL và nhiều hệ thống xử lý dữ liệu, semantics bag quan trọng vì bản ghi trùng có thể hợp lệ.

Sau khi áp dụng delta, multiplicity không được âm nếu mô hình không cho phép dữ liệu âm. Một delta âm lớn hơn số bản ghi đang tồn tại thường chỉ ra lỗi thứ tự, replay, duplicate hoặc thiếu snapshot ban đầu.

### 3.3. Delta có timestamp hoặc epoch

Trong hệ thống phân tán, thay đổi có thể được gắn logical timestamp, epoch hoặc transaction ID. Thời điểm logic giúp xác định delta thuộc lần cập nhật nào và đảm bảo các operator xử lý thay đổi theo một quy tắc nhất quán.

Không nên đồng nhất timestamp event time với thứ tự commit. Một event có event time cũ vẫn có thể được commit sau. Nếu mục tiêu là duy trì trạng thái database, commit sequence/LSN hoặc version theo key thường có ý nghĩa hơn để xác định thứ tự áp dụng.

## 4. Biểu diễn insert, update và delete ở tầng ứng dụng

Ở biên API hoặc CDC, thay đổi thường được biểu diễn bằng operation type cùng khóa và dữ liệu liên quan.

Một change event có thể gồm:

| Trường | Vai trò |
|---|---|
| eventId | Định danh duy nhất để nhận diện lần phát thay đổi |
| entityKey | Khóa của bản ghi bị thay đổi |
| operation | INSERT, UPDATE hoặc DELETE |
| before | Ảnh giá trị cũ, nếu nguồn cung cấp |
| after | Ảnh giá trị mới, nếu có |
| version / sequence | Thứ tự thay đổi theo bản ghi hoặc partition |
| transactionId | Nhóm các thay đổi thuộc cùng transaction |
| commitPosition | Vị trí log/LSN/offset của thay đổi |
| eventTime | Thời điểm nghiệp vụ xảy ra, nếu nguồn cung cấp |

Không phải nguồn nào cũng cung cấp đủ mọi trường. Ví dụ một CDC connector có thể phát before image cho update/delete; một API webhook có thể chỉ phát after image. Nếu chỉ có after image, consumer muốn duy trì aggregate cần đọc giá trị cũ từ state hiện tại trước khi thay thế.

### 4.1. Insert

Insert thêm một key mới. Với bảng có khóa duy nhất, insert vào key đã tồn tại thường là xung đột hoặc phải được định nghĩa như upsert. Không nên âm thầm coi mọi insert trùng key là update nếu nguồn không cam kết semantics đó.

### 4.2. Update

Update thay thế giá trị hiện tại của key. Với delta có dấu, operator cần rút đóng góp cũ trước khi thêm đóng góp mới. Nếu chỉ có after image, state operator phải giữ giá trị cũ để tính phần bị rút.

### 4.3. Delete

Delete loại key khỏi snapshot hiện tại. Với delta có dấu, nó rút bản ghi đang tồn tại. Với change log, sự kiện delete thường cần key và version ngay cả khi payload cũ không còn.

### 4.4. Soft delete và physical delete

Soft delete giữ bản ghi nhưng đánh dấu deleted=true hoặc trạng thái tương đương. Physical delete loại bản ghi khỏi snapshot. Trong cả hai trường hợp, semantics downstream cần rõ ràng: bản ghi đã bị xóa có còn tham gia aggregate, join hoặc truy vấn hiện tại không?

Soft delete hữu ích cho audit và phục hồi, nhưng operator cần lọc theo cờ xóa khi tạo view nghiệp vụ. Nếu không, dữ liệu đã đánh dấu xóa vẫn có thể bị tính vào tổng.

## 5. Tombstone: ghi nhận việc xóa

Trong log hoặc hệ thống key-value có replication/compaction, một thao tác xóa có thể được biểu diễn bằng **tombstone**. Tombstone là marker cho biết key đã bị xóa tại một version hoặc vị trí log nhất định.

Tombstone quan trọng khi dữ liệu được sao chép bất đồng bộ. Nếu chỉ xóa key khỏi bộ nhớ cục bộ mà không phát dấu xóa, một replica chậm có thể gửi lại phiên bản cũ và làm bản ghi xuất hiện trở lại.

```mermaid
sequenceDiagram
    participant A as Replica A
    participant L as Change log
    participant B as Replica B
    A->>L: Upsert key K, version 4
    L-->>B: Upsert K, version 4
    A->>L: Tombstone K, version 5
    L-->>B: Tombstone K, version 5
    B->>B: Remove value, retain delete version
    L-->>B: Delayed upsert K, version 4
    B->>B: Ignore stale version 4
```

### 5.1. Giữ version của key đã xóa

Nếu xóa cả giá trị lẫn version, consumer có thể không biết một upsert cũ đến muộn là stale. Vì vậy, state có thể giữ tombstone cùng version cao nhất đã quan sát. Khi nhận một thay đổi có version nhỏ hơn hoặc bằng version hiện tại, consumer bỏ qua theo quy tắc version của nguồn.

Tombstone không nhất thiết phải được giữ mãi. Có thể dọn sau khi mọi replica/consumer đã vượt qua vị trí log an toàn hoặc sau một retention period được chứng minh đủ dài. Dọn quá sớm có thể làm dữ liệu cũ sống lại khi replica phục hồi muộn.

### 5.2. Delete không phải là một giá trị null

Null có thể có nhiều nghĩa: trường không được gửi, giá trị trường thực sự rỗng, chưa biết, hoặc bản ghi bị xóa. Dùng null để biểu diễn delete thường gây mơ hồ. Nên có operation type hoặc tombstone rõ ràng.

## 6. Áp dụng delta lên các phép tính đơn giản

Lợi ích của delta là cập nhật kết quả từ phần thay đổi. Nếu f là phép tính trên tập dữ liệu, ta tìm delta đầu ra δf sao cho:

\\[
f(S\\uplus\\Delta S)=f(S)\\oplus\\delta f(S,\\Delta S)
\\]

Phép kết hợp ⊕ phụ thuộc kiểu kết quả: với quan hệ đầu ra dạng multiset, đó có thể là phép cộng multiset; với aggregate số học, đó là cộng/trừ. Delta đầu ra có thể phụ thuộc cả trạng thái hiện tại S, không chỉ riêng ΔS.

### 6.1. Count

Nếu mỗi bản ghi có trọng số w, count thay đổi theo tổng trọng số:

\\[
count'=count+\\sum_i w_i
\\]

Insert một bản ghi làm count tăng 1; delete làm count giảm 1. Update rút một bản ghi và thêm một bản ghi nên count tổng có thể không đổi, dù các nhóm hoặc thuộc tính khác thay đổi.

### 6.2. Sum

Với giá trị số x và trọng số w:

\\[
sum'=sum+\\sum_i w_i x_i
\\]

Ví dụ tổng doanh thu đang là 1.500.000 đồng. Một đơn 500.000 đồng đổi thành 650.000 đồng:

\\[
sum'=1.500.000-500.000+650.000=1.650.000
\\]

### 6.3. Group-by

Với group key g, cần duy trì aggregate riêng cho từng nhóm:

\\[
count_g'=count_g+\\sum_{i:key_i=g}w_i
\\]

Khi một bản ghi đổi từ nhóm North sang South, phải giảm aggregate của North và tăng aggregate của South. Nếu chỉ cộng vào nhóm mới mà không rút khỏi nhóm cũ, kết quả sẽ bị đếm đôi.

### 6.4. Average

Không nên duy trì average bằng cách cộng trực tiếp các average mới. Hãy giữ sum và count:

\\[
avg'=\\frac{sum'}{count'}
\\]

Khi count bằng 0, average không xác định theo phép chia thông thường; operator cần biểu diễn trạng thái rỗng hoặc Optional.

### 6.5. Min và max

Min/max không thể luôn cập nhật bằng một phép cộng delta đơn giản. Nếu giá trị nhỏ nhất bị xóa, chỉ biết min cũ và giá trị bị xóa là không đủ để tìm min mới. Operator cần cấu trúc phụ như ordered multiset, heap có lazy deletion, index hoặc phải quét lại phần nhóm liên quan.

Đây là khác biệt quan trọng: một số aggregate có thể duy trì bằng state nhỏ và phép toán thuận nghịch; một số aggregate cần giữ thêm thông tin về các giá trị ứng viên.

## 7. Delta đi qua các phép biến đổi

Các operator trong đồ thị phải truyền thay đổi theo semantics của phép tính.

### 7.1. Map

Nếu operator map mỗi bản ghi x thành f(x), delta có trọng số được chuyển thành:

\\[
(x,w)\\mapsto(f(x),w)
\\]

Trọng số không đổi; giá trị tuple được biến đổi.

### 7.2. Filter

Với predicate P, delta chỉ được chuyển nếu giá trị thỏa điều kiện. Nếu một bản ghi update từ không thỏa sang thỏa, delta đầu ra là insert. Nếu update từ thỏa sang không thỏa, delta đầu ra là delete. Nếu cả hai đều thỏa, operator rút bản ghi cũ và thêm bản ghi mới.

| Trước | Sau | Delta đầu ra |
|---|---|---|
| Không thỏa | Không thỏa | Không có |
| Không thỏa | Thỏa | +new |
| Thỏa | Không thỏa | -old |
| Thỏa | Thỏa | -old, +new |

### 7.3. Projection

Projection chỉ giữ một số trường. Khi update thay đổi trường không được chiếu, output delta có thể không cần phát nếu giá trị chiếu không đổi. Nếu khóa hoặc trường được chiếu thay đổi, cần rút tuple cũ và thêm tuple mới.

### 7.4. Join

Join gia tăng phức tạp hơn vì thay đổi ở một phía có thể tạo hoặc loại nhiều cặp kết quả. Với hai quan hệ R và S, cùng một epoch có thay đổi ΔR và ΔS, delta join theo bag semantics có thể viết:

\\[
\\Delta(R\\Join S)=
(\\Delta R\\Join S)
\\uplus(R\\Join\\Delta S)
\\uplus(\\Delta R\\Join\\Delta S)
\\]

Hạng tử cuối tính các cặp được tạo bởi những thay đổi đồng thời ở cả hai phía. Nếu xử lý thay đổi tuần tự, runtime có thể dùng state đã cập nhật ở bước trước và biểu diễn tương đương theo thứ tự đó.

Ví dụ Orders join Customers theo customerId. Nếu địa chỉ khách hàng thay đổi, các dòng kết quả chứa địa chỉ cũ phải được rút và dòng kết quả với địa chỉ mới phải được thêm. Nếu một khách hàng bị xóa, các kết quả join phụ thuộc vào khách hàng đó cũng phải được rút.

## 8. Lan truyền retraction qua đồ thị

Một thay đổi âm không dừng ở operator đầu tiên. Nó phải được truyền qua mọi phép tính downstream chịu ảnh hưởng. Đây thường được gọi là **retraction** hoặc negative update.

```mermaid
flowchart LR
    S["Orders"] --> J["Join Customers"]
    C["Customers"] --> J
    J --> G["Group by region"]
    G --> A["Revenue by region"]
```

Nếu một đơn hàng chuyển từ North sang South:

1. Join rút dòng kết quả gắn với North.
2. Join thêm dòng kết quả gắn với South.
3. Group-by giảm tổng/count của North.
4. Group-by tăng tổng/count của South.
5. Materialized aggregate phát delta tương ứng tới sink.

Nếu một operator chỉ hỗ trợ insert mà không hỗ trợ retraction, kết quả downstream có thể tích lũy dữ liệu cũ. Khi thiết kế graph, cần xác định operator nào hỗ trợ negative weights, operator nào phải giữ state bổ sung và nơi nào cần recompute.

### 8.1. Retraction và correction

Trong một số hệ thống, kết quả đã phát không bị sửa tại chỗ. Thay vào đó, hệ thống phát correction event có version hoặc phát cặp rút kết quả cũ/thêm kết quả mới. Sink phải hiểu semantics này để không hiển thị cả hai phiên bản như hai kết quả độc lập.

## 9. Change Data Capture (CDC)

**Change Data Capture** ghi nhận thay đổi ở database và chuyển chúng thành stream. Một CDC event thường chứa operation, khóa, before/after image và metadata về transaction hoặc log position.

| Operation | Before image | After image | Cách hiểu |
|---|---|---|---|
| Insert | Không có | Bản ghi mới | Thêm bản ghi |
| Update | Giá trị cũ | Giá trị mới | Rút cũ, thêm mới |
| Delete | Bản ghi cũ (nếu nguồn cung cấp) | Không có | Rút bản ghi |

Không phải connector nào cũng phát before image đầy đủ. Nếu không có before image, consumer cần lưu state theo key hoặc truy vấn nguồn để lấy giá trị cũ trước khi áp dụng update/delete. Cần tính chi phí và khả năng nhất quán của việc lookup đó.

### 9.1. Transaction boundary

Một transaction có thể cập nhật nhiều bảng. Nếu downstream xử lý từng row change ngay khi nhận mà không giữ transaction boundary, nó có thể tạm thời nhìn thấy trạng thái không nhất quán. Ví dụ transaction chuyển tiền cập nhật số dư hai tài khoản; chỉ nhận một phía chưa đủ để coi giao dịch đã hoàn tất.

Nếu nghiệp vụ cần tính nguyên tử, CDC consumer cần nhận biết transaction ID, commit marker hoặc cơ chế tương đương để áp dụng nhóm thay đổi theo đúng ranh giới. Một số connector chỉ phát row event kèm metadata; semantics transaction phải được xác minh theo connector cụ thể.

### 9.2. Log position và thứ tự

LSN, binlog position hoặc offset giúp xác định thứ tự commit trong log. Sequence theo key giúp phát hiện update cũ tới muộn. Event time mô tả thời điểm nghiệp vụ, không thay thế commit position nếu mục tiêu là dựng lại trạng thái database.

## 10. Idempotency, duplicate và thay đổi đến sai thứ tự

Trong hệ thống phân tán, một change event có thể được giao lại sau timeout hoặc restart. Nếu áp dụng cùng một delta hai lần, tổng có thể bị cộng hai lần hoặc xóa quá nhiều. Vì vậy, cần idempotency.

Các cơ chế thường dùng:

- eventId duy nhất để nhận diện event đã xử lý;
- version/sequence tăng theo key để bỏ qua thay đổi cũ;
- transaction ID và commit position để replay có kiểm soát;
- checkpoint kết hợp offset để khôi phục trạng thái nhất quán;
- dedup store có retention phù hợp với thời gian replay tối đa.

### 10.1. Version theo key

Giả sử key O-1 có version 5. Event version 4 đến muộn phải bị bỏ qua. Nếu key đã bị xóa ở version 6, một upsert version 5 đến sau cũng phải bị bỏ qua. Vì vậy, state của key đã xóa có thể cần giữ tombstone/version 6.

Không nên so sánh version giữa hai key khác nhau nếu version chỉ có phạm vi per-key. Với nhiều partition, offset của partition này cũng không tự tạo thứ tự toàn cục với offset của partition khác.

### 10.2. Exactly-once và idempotent apply

Exactly-once là bảo đảm end-to-end đòi hỏi phối hợp nguồn, checkpoint/state và sink. Chỉ deduplicate theo event ID không tự bảo đảm sink không ghi trùng nếu side effect đã xảy ra nhưng checkpoint chưa commit. Một thiết kế thường dùng là sink idempotent theo key/version hoặc transaction bao gồm state và output.

Nếu không có transaction xuyên suốt, cần thiết kế replay an toàn: áp dụng cùng event nhiều lần không làm thay đổi kết quả sau lần đầu, hoặc có thể phát hiện và loại event đã xử lý.

## 11. Java 17: duy trì tổng đơn hàng bằng upsert và delete

Ví dụ sau duy trì snapshot đơn hàng theo key và tổng giá trị bằng cents. Mỗi change có event ID và version theo order ID. Update được xử lý bằng cách trừ giá trị cũ rồi cộng giá trị mới; delete trừ giá trị hiện tại và giữ tombstone version để bỏ qua upsert cũ tới muộn.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class IncrementalOrderTotal {
    enum Operation { UPSERT, DELETE }

    record Change(
            String eventId,
            String orderId,
            long version,
            Operation operation,
            long amountCents) {}

    record Current(long version, long amountCents, boolean deleted) {}

    private final Map<String, Current> currentByOrder = new HashMap<>();
    private final Set<String> seenEventIds = new HashSet<>();
    private long totalCents;

    public synchronized boolean apply(Change change) {
        if (seenEventIds.contains(change.eventId())) {
            return false;
        }

        Current current = currentByOrder.get(change.orderId());
        if (current != null && change.version() <= current.version()) {
            seenEventIds.add(change.eventId());
            return false;
        }

        long nextTotal = totalCents;
        if (current != null && !current.deleted()) {
            nextTotal = Math.subtractExact(nextTotal, current.amountCents());
        }

        if (change.operation() == Operation.UPSERT) {
            if (change.amountCents() < 0) {
                throw new IllegalArgumentException("amount must be non-negative");
            }
            nextTotal = Math.addExact(nextTotal, change.amountCents());
            currentByOrder.put(change.orderId(),
                    new Current(change.version(), change.amountCents(), false));
        } else {
            currentByOrder.put(change.orderId(),
                    new Current(change.version(), 0, true));
        }

        totalCents = nextTotal;
        seenEventIds.add(change.eventId());
        return true;
    }

    public synchronized long totalCents() {
        return totalCents;
    }

    public synchronized Current current(String orderId) {
        return currentByOrder.get(orderId);
    }

    public static void main(String[] args) {
        var state = new IncrementalOrderTotal();

        state.apply(new Change("evt-1", "O-1", 1, Operation.UPSERT, 50_000));
        state.apply(new Change("evt-2", "O-2", 1, Operation.UPSERT, 70_000));
        System.out.println(state.totalCents()); // 120000

        state.apply(new Change("evt-3", "O-1", 2, Operation.UPSERT, 65_000));
        System.out.println(state.totalCents()); // 135000

        state.apply(new Change("evt-3", "O-1", 2, Operation.UPSERT, 65_000));
        System.out.println(state.totalCents()); // 135000: duplicate ignored

        state.apply(new Change("evt-4", "O-1", 3, Operation.DELETE, 0));
        System.out.println(state.totalCents()); // 70000

        state.apply(new Change("evt-5", "O-1", 2, Operation.UPSERT, 65_000));
        System.out.println(state.totalCents()); // 70000: stale upsert ignored
    }
}
```

Lưu thành IncrementalOrderTotal.java, biên dịch và chạy bằng JDK 17:

```bash
javac IncrementalOrderTotal.java
java IncrementalOrderTotal
```

Kết quả tổng lần lượt là 120000, 135000, 135000, 70000 và 70000 cents. Ví dụ dùng một operator đồng bộ để minh họa state transition. Trong ứng dụng thực tế:

- Version phải tăng theo từng order ID và có nguồn cấp đáng tin cậy.
- Event ID phải duy nhất, ổn định khi retry.
- seenEventIds không thể tăng vô hạn; production cần dedup state có checkpoint/retention hoặc dựa vào version/log position.
- Tombstone cần được giữ đủ lâu để chặn event cũ sau replay/replication.
- Nếu state và output phải nguyên tử, cần transaction hoặc sink idempotent.
- synchronized chỉ bảo vệ instance trong một tiến trình, không tạo đồng bộ phân tán giữa nhiều replica.

## 12. Khởi tạo từ snapshot và tiếp tục bằng change log

Một pipeline incremental thường cần khởi tạo state từ dữ liệu đã có. Nếu vừa đọc snapshot vừa đọc change log mà không có ranh giới nhất quán, có thể bỏ sót hoặc áp dụng trùng thay đổi.

Một quy trình phổ biến:

1. Chọn một snapshot nhất quán tại vị trí log L.
2. Nạp snapshot vào state của operator.
3. Bắt đầu áp dụng change event sau L.
4. Commit state và vị trí log theo checkpoint nhất quán.
5. Khi restart, khôi phục state cùng vị trí log rồi replay phần tiếp theo.

Nếu nguồn hỗ trợ snapshot và CDC đồng bộ, connector có thể cung cấp ranh giới snapshot/offset. Nếu không, cần cơ chế khóa, watermark nguồn hoặc giao thức khác để tránh khoảng trống giữa snapshot và log.

### 12.1. Replay

Replay là phát lại các thay đổi đã ghi nhận. Replay cần deterministic hoặc idempotent để state cuối không phụ thuộc số lần chạy lại. Các phép toán delta cộng/trừ có thể không idempotent nếu cùng event bị áp dụng hai lần; do đó cần dedup hoặc version.

### 12.2. Compaction

Một log có thể được compact để giữ trạng thái mới nhất theo key thay vì mọi phiên bản lịch sử. Tombstone và retention quyết định khi nào key đã xóa có thể được loại khỏi log. Compaction giúp tiết kiệm lưu trữ nhưng làm mất lịch sử chi tiết; nếu cần audit đầy đủ, phải giữ log lịch sử ở nơi phù hợp.

## 13. Các giới hạn khi duy trì trạng thái gia tăng

Incremental computation giảm công việc lặp lại nhưng cần giữ state và xử lý đúng mọi loại delta.

| Thách thức | Tác động | Hướng xử lý |
|---|---|---|
| Delete/update không có before image | Không biết đóng góp cũ cần rút | Giữ state theo key hoặc lấy before image từ nguồn |
| Duplicate event | Cộng/trừ lặp, aggregate sai | Event ID, version, idempotent sink |
| Out-of-order update | Giá trị cũ ghi đè giá trị mới | Sequence/version theo key |
| Tombstone bị dọn sớm | Bản ghi cũ sống lại | Retention dựa trên replay/replica horizon |
| Aggregate không thuận nghịch | Không thể tính kết quả mới từ state nhỏ | Giữ multiset/index hoặc recompute nhóm liên quan |
| Join fan-out lớn | Một thay đổi tạo rất nhiều delta | Index theo key, giới hạn state và theo dõi cardinality |
| Transaction nhiều bảng | Downstream thấy trạng thái trung gian | Giữ transaction boundary hoặc commit marker |
| Snapshot không nhất quán với log | Mất hoặc trùng thay đổi | Snapshot offset nhất quán |
| State tăng không giới hạn | Tăng RAM và thời gian checkpoint | TTL hợp lệ, compaction, partitioning và storage ngoài |

### 13.1. Khi nào recompute đơn giản hơn?

Không phải phép tính nào cũng đáng duy trì incremental. Nếu thay đổi hiếm, dữ liệu nhỏ, phép tính phức tạp hoặc delta lan truyền rộng hơn việc tính lại, recompute có thể dễ kiểm chứng và rẻ hơn. Có thể dùng incremental cho phần aggregate phổ biến và định kỳ đối chiếu với full recomputation để phát hiện drift.

## 14. Kiểm thử thay đổi dữ liệu

Một bộ kiểm thử cần bao phủ:

1. Insert một key mới làm state và aggregate tăng đúng.
2. Update chỉ thay đổi một trường không liên quan tới aggregate.
3. Update trường aggregate làm rút giá trị cũ và thêm giá trị mới.
4. Update chuyển bản ghi giữa hai group hoặc join key.
5. Delete bản ghi đang tồn tại làm rút đúng đóng góp.
6. Delete key không tồn tại theo đúng policy.
7. Duplicate event không thay đổi state lần thứ hai.
8. Event cũ đến sau event mới bị bỏ qua theo version.
9. Tombstone chặn upsert stale sau delete.
10. Transaction nhiều row không để lộ trạng thái trung gian nếu yêu cầu atomic.
11. Snapshot cộng change log tạo ra state giống snapshot mới nhất của nguồn.
12. Replay cùng log tạo ra cùng kết quả cuối.
13. Aggregate có giá trị trùng được xử lý đúng multiplicity.
14. Delete giá trị min/max cập nhật đúng cấu trúc phụ.
15. Overflow số học hoặc delta âm bất hợp lệ được phát hiện.

Một phép kiểm thử đối chiếu hữu ích là chạy hai đường:

- Đường A: áp dụng toàn bộ change log bằng incremental operator.
- Đường B: dựng snapshot cuối rồi tính lại từ đầu.

So sánh kết quả cuối theo key, multiplicity và aggregate. Nếu hai kết quả khác nhau, cần kiểm tra duplicate, thứ tự, before image, transaction boundary và semantics delete.

## 15. Bài tập tự thực hành

**Bài 1 — Delta của update.** Một bản ghi đổi từ (id=7, region=North, amount=100) sang (id=7, region=South, amount=140). Hãy biểu diễn update bằng signed delta.

**Bài 2 — Aggregate.** Tổng doanh thu hiện tại là 1.000. Một bản ghi 120 bị xóa và bản ghi khác được thêm với giá trị 180. Tính tổng mới. Nếu bản ghi thêm bị phát hai lần do retry thì cần cơ chế nào để kết quả không bị cộng trùng?

**Bài 3 — Group-by.** Nhóm North có count 4, sum 900. Một bản ghi amount 150 chuyển từ North sang South. Hãy tính count và sum mới của North, đồng thời nêu thay đổi ở South.

**Bài 4 — Tombstone.** Key K có upsert version 4, delete version 6, rồi một upsert version 5 đến muộn. Vì sao consumer phải giữ version của tombstone và xử lý event version 5 thế nào?

**Bài 5 — Join delta.** Quan hệ Orders có một dòng mới và Customers có một dòng mới trong cùng epoch. Vì sao công thức delta join cần hạng tử ΔOrders join ΔCustomers ngoài hai hạng tử thay đổi một phía?

**Bài 6 — CDC và transaction.** Một transaction chuyển tiền cập nhật số dư hai tài khoản. Nếu downstream xử lý và phát kết quả sau khi chỉ nhận row change đầu tiên, rủi ro là gì? Cần metadata hoặc cơ chế nào?

**Bài 7 — Snapshot bootstrap.** Vì sao cần một vị trí log nhất quán khi nạp snapshot rồi tiếp tục đọc CDC? Điều gì có thể xảy ra nếu snapshot và log có một khoảng trống?

### Gợi ý đáp án

- **Bài 1:** -(7, North, 100) và +(7, South, 140).
- **Bài 2:** Tổng mới là 1.000 - 120 + 180 = 1.060. Dùng event ID dedup, version hoặc idempotent apply để retry không cộng lặp.
- **Bài 3:** North còn count 3, sum 750. South tăng count 1 và sum thêm 150.
- **Bài 4:** Tombstone version 6 cho biết key đã bị xóa ở version mới hơn. Upsert version 5 là stale và phải bị bỏ qua, tránh làm key sống lại.
- **Bài 5:** Hạng tử này biểu diễn cặp kết quả mà cả hai tuple mới cùng tham gia tạo ra; nếu bỏ nó, kết quả join của hai bản ghi cùng epoch sẽ thiếu.
- **Bài 6:** Downstream có thể tạm thấy số dư một tài khoản đã giảm nhưng tài khoản kia chưa tăng. Cần transaction ID/commit marker và chỉ công bố nhóm thay đổi sau khi transaction hoàn tất nếu nghiệp vụ yêu cầu atomicity.
- **Bài 7:** Ranh giới snapshot/offset bảo đảm mọi thay đổi hoặc nằm trong snapshot hoặc được phát sau offset. Nếu có khoảng trống, thay đổi xảy ra giữa hai nguồn dữ liệu có thể bị mất; nếu overlap mà không dedup, thay đổi có thể bị áp dụng hai lần.

## 16. Tổng kết

Trong tính toán gia tăng, insert, update và delete được biểu diễn thành các delta. Với signed multiset, insert là trọng số dương, delete là trọng số âm, còn update là rút tuple cũ và thêm tuple mới. Operator duy trì aggregate, filter, group-by và join bằng cách lan truyền delta tới phần trạng thái bị ảnh hưởng. Những phép tính không thuận nghịch như min/max cần giữ thêm state hoặc recompute phần liên quan.

Trong **DATAFLOW_PROGRAMMING**, change event cần có khóa, operation, version/sequence và định danh để xử lý đúng khi replay hoặc đến sai thứ tự. Tombstone ngăn dữ liệu cũ sống lại sau delete; transaction boundary giữ tính nhất quán của nhiều thay đổi; snapshot phải đồng bộ với vị trí change log. Hãy kiểm thử incremental result bằng cách đối chiếu với full recomputation và chọn incremental maintenance khi chi phí duy trì state thấp hơn lợi ích tiết kiệm tính toán.
