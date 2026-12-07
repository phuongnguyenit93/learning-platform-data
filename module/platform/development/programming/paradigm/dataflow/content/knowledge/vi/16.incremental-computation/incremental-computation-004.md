# Truyền phần chênh lệch (delta) qua các nút

Trong một đồ thị dataflow, khi đầu vào thay đổi, hệ thống có thể tính phần chênh lệch thay vì chạy lại toàn bộ phép tính. Bài học này trình bày cách biểu diễn và truyền delta qua các nút phụ thuộc.

Ví dụ, một pipeline đã xử lý một triệu giao dịch để tính doanh thu theo khu vực. Khi có một giao dịch mới, việc quét lại toàn bộ dữ liệu chỉ để cộng thêm một khoản tiền là lãng phí. Nếu pipeline duy trì state phù hợp, nó chỉ cần truyền phần đóng góp mới qua các nút liên quan. Khi giao dịch bị hủy hoặc sửa, pipeline có thể truyền delta âm để rút lại đóng góp cũ rồi truyền delta dương cho giá trị mới.

Đó là **incremental computation**. Trong module **DATAFLOW_PROGRAMMING**, kỹ thuật này gắn với đồ thị phụ thuộc, stateful operator, stream composition, xử lý phân tán và khả năng phục hồi. Bài học tập trung vào cách biểu diễn delta và truyền nó qua từng nút sao cho kết quả gia tăng tương đương với kết quả tính lại từ toàn bộ dữ liệu.

## 1. Từ tính lại toàn bộ đến tính phần thay đổi

Giả sử tập dữ liệu hiện tại là R và kết quả cần tính là hàm F(R). Khi đầu vào thay đổi từ R sang R', cách tính trực tiếp là:

\[
Result_{\text{new}} = F(R')
\]

Incremental computation tìm phần thay đổi ΔR và phép cập nhật kết quả sao cho:

\[
F(R') = F(R) \oplus \Delta F
\]

Trong đó R là dữ liệu trước thay đổi, R' là dữ liệu sau thay đổi, ΔR mô tả phần thêm/xóa/điều chỉnh, ΔF là phần thay đổi ở đầu ra và \(\oplus\) là phép kết hợp delta với kết quả hiện tại.

```mermaid
flowchart LR
    A["Input trước R"] --> F["Tính F(R)"]
    B["Delta đầu vào"] --> D["Tính delta operator"]
    F --> O["Kết quả hiện tại"]
    D --> O
    O --> N["Kết quả mới"]
```

| Cách tính | Công việc khi có thay đổi | Chi phí thường gặp |
| --- | --- | --- |
| Full recomputation | Tính lại F trên toàn bộ R' | Tăng theo kích thước dữ liệu đầu vào |
| Incremental computation | Tính ΔF từ ΔR và state cần thiết | Thường tăng theo kích thước delta và phần state bị ảnh hưởng |

Incremental computation hữu ích khi dữ liệu lớn, mỗi lần chỉ thay đổi một phần nhỏ, kết quả cần cập nhật liên tục hoặc việc tính lại toàn bộ rất tốn kém. Nó có thể không có lợi nếu mỗi lần thay đổi ảnh hưởng gần như toàn bộ dữ liệu hoặc chi phí duy trì state lớn hơn chi phí tính lại.

## 2. Biểu diễn delta bằng trọng số có dấu

Một cách biểu diễn tổng quát là coi dữ liệu như một **multiset** (đa tập), trong đó mỗi phần tử có trọng số. Delta là các phần tử kèm trọng số thay đổi:

- Trọng số dương: thêm số lần xuất hiện của phần tử.
- Trọng số âm: rút lại số lần xuất hiện của phần tử.
- Trọng số bằng 0: không tạo ra thay đổi.

Ví dụ:

```text
Delta:
  (+1, Sale("north", 100))
  (+1, Sale("south", 250))
  (-1, Sale("north", 100))
```

Delta trên có nghĩa là thêm một giao dịch 100 ở khu vực north, thêm một giao dịch 250 ở south, rồi rút lại một lần xuất hiện của giao dịch 100 ở north. Nếu cùng một bản ghi xuất hiện hai lần, trọng số có thể là +2 hoặc -2 thay vì phải liệt kê hai dòng giống nhau.

### Insert, delete và update

| Thay đổi nghiệp vụ | Delta |
| --- | --- |
| Thêm bản ghi x | +x |
| Xóa bản ghi x | -x |
| Sửa x thành y | -x rồi +y |
| Không đổi | Không phát delta |

Ví dụ, một giao dịch đổi số tiền từ 100 thành 130:

```text
-1 * Sale("north", 100)
+1 * Sale("north", 130)
```

Operator phía sau không cần biết đây là câu lệnh UPDATE trong database. Nó nhận hai thay đổi có dấu: rút đóng góp cũ và thêm đóng góp mới.

Nếu chỉ truyền phần tử mới mà không rút lại giá trị cũ, aggregate sẽ giữ cả hai đóng góp. Sau khi sửa giao dịch 100 thành 130, tổng sẽ tăng thêm 130 thay vì chỉ tăng 30. Delta âm cho phép sửa kết quả đã tích lũy mà không phải tính lại toàn bộ dữ liệu.

Muốn rút lại một phần tử, operator phải nhận diện được phần tử hoặc đóng góp cũ. Identity có thể là event ID, primary key, tuple đầy đủ hoặc handle do source cấp. Nếu nội dung bản ghi đã bị ghi đè mà không lưu giá trị cũ, hệ thống có thể không tạo được retraction chính xác.

## 3. Truyền delta qua đồ thị phụ thuộc

Mỗi nút trong đồ thị có thể có hai phép: tính kết quả ban đầu từ input và state; sau đó nhận delta đầu vào, đọc state cần thiết, phát delta đầu ra và cập nhật state.

Đồ thị ví dụ tính doanh thu theo khu vực:

```mermaid
flowchart LR
    S["Transaction source"] --> M["Map: region, amount"]
    M --> F["Filter: amount > 0"]
    F --> A["Aggregate: sum theo region"]
    A --> O["Revenue output"]
```

Khi source phát một delta giao dịch:

1. Source phát giao dịch mới hoặc retraction.
2. Map chuyển delta giao dịch thành delta contribution.
3. Filter quyết định delta có thỏa điều kiện hay không.
4. Aggregate cộng hoặc trừ đóng góp khỏi state theo region.
5. Output phát phần thay đổi của tổng doanh thu.

### Nút stateless và stateful

**Nút stateless** có thể biến đổi delta độc lập theo từng phần tử. Ví dụ map một giao dịch sang một contribution:

\[
\Delta Map(R) = Map(\Delta R)
\]

**Nút stateful** cần state để tính delta chính xác. Ví dụ aggregate phải biết tổng hiện tại của từng region:

\[
total'_{region} = total_{region} + \Delta total_{region}
\]

Một số operator như join, distinct, top-k hoặc min/max cần giữ nhiều thông tin hơn một scalar để biết cách xử lý khi có phần tử bị rút lại.

### Delta lan truyền theo cạnh

Nếu một nút có nhiều downstream consumer, delta có thể được gửi tới tất cả cạnh phụ thuộc. Mỗi consumer có state và quy tắc cập nhật riêng. Hệ thống cần gắn epoch/transaction ID hoặc sequence để xác định delta nào thuộc cùng một lần cập nhật logic, đặc biệt khi nhiều nhánh phải phối hợp.

Không nên hiểu delta propagation là thông điệp được phát đúng một lần tự động. Mạng có thể retry, worker có thể restart và một cạnh có thể truyền lại dữ liệu. Cơ chế định danh, checkpoint và idempotency vẫn cần thiết.

## 4. Delta qua các phép biến đổi cơ bản

### Map

Map áp dụng hàm biến đổi cho từng phần tử. Nếu input delta chứa phần tử x với trọng số w, output delta chứa f(x) với cùng trọng số:

\[
\Delta Map = \{(f(x),w)\mid(x,w)\in\Delta R\}
\]

Ví dụ:

```text
+1 * Sale("north", 100)
        |
        v
+1 * RevenueContribution("north", 100)
```

Nếu map không đơn ánh (nhiều input tạo cùng output), trọng số đầu ra phải được cộng gộp. Hai giao dịch khác nhau cùng tạo contribution (north, 100) sẽ tạo multiplicity +2.

Map dùng để truyền delta cần ổn định và xác định: cùng một input phiên bản phải cho cùng output. Nếu phép biến đổi phụ thuộc cấu hình hoặc dữ liệu tra cứu có thể đổi, operator cần version hóa lookup hoặc lưu output cũ để tạo retraction chính xác khi input bị sửa/xóa.

### Filter

Filter chỉ chuyển delta của phần tử thỏa predicate:

\[
\Delta Filter_p(R) = Filter_p(\Delta R)
\]

Nếu phần tử bị filter loại khi insert, nó không tạo output. Nếu sau đó phần tử được sửa để thỏa điều kiện, phiên bản mới được insert vào output. Nếu phần tử đã từng được chuyển qua filter bị xóa hoặc sửa để không còn thỏa, filter phải phát retraction tương ứng.

```text
Input:  +1 * Sale("north", -10)
Rule:   amount > 0
Output: empty

Input:  +1 * Sale("north", 100)
Rule:   amount > 0
Output: +1 * Sale("north", 100)

Later delete:
Input:  -1 * Sale("north", 100)
Output: -1 * Sale("north", 100)
```

### Union, projection và distinct

Union của hai multiset có trọng số nhận delta từ cả hai nhánh và cộng trọng số của phần tử giống nhau:

\[
\Delta Union(A,B)=\Delta A+\Delta B
\]

Nếu một phần tử bị rút khỏi một nhánh nhưng vẫn tồn tại ở nhánh kia, multiplicity tổng có thể vẫn dương. Downstream phải làm việc với trọng số tổng, không suy luận rằng retraction ở một input đồng nghĩa phần tử biến mất hoàn toàn.

Projection chọn một số trường từ tuple. Nó giống map nhưng có thể làm nhiều tuple khác nhau trở thành cùng tuple đầu ra; cần cộng trọng số đúng cách.

Distinct phức tạp hơn filter thông thường. Nó chỉ phát một phần tử khi multiplicity chuyển từ 0 sang dương và phát retraction khi multiplicity chuyển từ dương về 0. Nếu multiplicity giảm từ 3 xuống 2, phần tử vẫn còn trong tập distinct nên không phát thay đổi.

## 5. Delta qua join

Join là phép quan trọng vì đầu ra phụ thuộc vào cả hai input. Giả sử hai quan hệ R và S được join theo khóa. Sau khi cả hai cùng thay đổi:

\[
R'=R+\Delta R,\qquad S'=S+\Delta S
\]

Kết quả mới:

\[
R'\Join S' =
(R+\Delta R)\Join(S+\Delta S)
\]

Khai triển:

\[
R'\Join S' =
R\Join S
+\Delta R\Join S
+R\Join\Delta S
+\Delta R\Join\Delta S
\]

Do đó, delta đầu ra chính xác là:

\[
\boxed{
\Delta(R\Join S)=
\Delta R\Join S+
R\Join\Delta S+
\Delta R\Join\Delta S
}
\]

Ba thành phần có ý nghĩa:

- Delta ở R ghép với state hiện tại của S;
- State hiện tại của R ghép với delta ở S;
- Delta mới ở R ghép với delta mới ở S.

Thành phần cuối cần thiết khi cả hai input thay đổi trong cùng epoch/transaction và các delta được tính dựa trên snapshot cũ. Nếu hệ thống áp dụng tuần tự từng delta và cập nhật state đối diện sau mỗi bước, cross-term có thể được tính thông qua lần cập nhật tiếp theo; giao thức xử lý phải bảo đảm không bỏ sót hoặc đếm hai lần.

### Ví dụ join khách hàng và đơn hàng

Quan hệ R là khách hàng, S là đơn hàng:

```text
Customers:
  (C1, "An")

Orders:
  (O1, C1, 500)

Join result:
  (C1, "An", O1, 500)
```

Nếu thêm đơn hàng O2 cho C1, delta đơn hàng join với state khách hàng sẽ tạo một tuple đầu ra. Nếu tên khách hàng C1 đổi từ An sang Bình, hệ thống phải rút lại tuple join cũ và phát tuple join mới cho mọi đơn hàng hiện thuộc C1. Điều đó đòi hỏi join giữ hoặc truy vấn được các đơn hàng liên quan đến khóa C1.

Nếu xóa khách hàng C1, các tuple join tương ứng phải được rút lại. Không thể chỉ xóa một dòng ở bảng khách hàng rồi bỏ qua các output join đã phát trước đó.

### Join state và index

Để tránh quét toàn bộ input ở mỗi delta, join thường giữ state có index theo join key:

- R[key] chứa các tuple phía R có khóa đó;
- S[key] chứa các tuple phía S có khóa đó;
- Khi nhận delta ở R, chỉ tìm các tuple tương ứng trong S[key];
- Khi nhận delta ở S, chỉ tìm các tuple tương ứng trong R[key].

Nếu key có cardinality lớn, state/index có thể tốn bộ nhớ. Nếu một key rất nóng, một partition có thể trở thành bottleneck. Cần có TTL hoặc cleanup nếu semantics cho phép, và cần checkpoint state cùng với tiến độ input.

## 6. Delta qua aggregate

Aggregate thường có thể cập nhật nhanh nếu phép tổng hợp có một trạng thái đủ để kết hợp các delta.

### Count và sum

Với count, mỗi phần tử có trọng số w đóng góp w:

\[
count' = count + \sum_i w_i
\]

Với sum, nếu phần tử mang giá trị v:

\[
sum' = sum + \sum_i w_i v_i
\]

Ví dụ tổng doanh thu theo khu vực:

```text
State trước:
  north -> 1000

Delta:
  +1 * Sale("north", 200)
  -1 * Sale("north", 50)

State sau:
  north -> 1000 + 200 - 50 = 1150
```

Không cần quét lại toàn bộ giao dịch của north; aggregate chỉ áp dụng các đóng góp thay đổi.

### Average

Average không thể cập nhật đúng chỉ bằng cách cộng delta vào giá trị trung bình hiện tại. Cần giữ ít nhất tổng và số lượng:

\[
avg = \frac{sum}{count}
\]

Khi nhận delta:

\[
sum' = sum + \sum_i w_i v_i
\]

\[
count' = count + \sum_i w_i
\]

Sau đó tính lại average từ sum' và count'. Nếu count' bằng 0, phải định nghĩa output là empty/null hoặc trạng thái không có dữ liệu.

### Min, max và distinct count

Min/max khó hơn sum. Nếu phần tử lớn nhất bị xóa, chỉ lưu giá trị max hiện tại là không đủ để biết giá trị kế tiếp. Operator cần giữ multiset có tần suất, ordered index, heap có hỗ trợ xóa hoặc một cấu trúc tương đương.

Distinct count cũng cần theo dõi multiplicity của từng giá trị. Khi nhận -1 cho một giá trị, chỉ giảm distinct count nếu multiplicity của giá trị đó chuyển từ 1 xuống 0.

| Aggregate | State tối thiểu thường cần | Delta có thể áp dụng |
| --- | --- | --- |
| Count | Count | Cộng tổng trọng số |
| Sum | Tổng hiện tại | Cộng trọng số nhân giá trị |
| Average | Sum và count | Cập nhật cả hai rồi chia |
| Min/Max | Tần suất hoặc cấu trúc có thứ tự | Chỉ đổi kết quả khi phần tử biên bị thêm/xóa |
| Distinct count | Multiplicity theo giá trị | Đếm chuyển tiếp 0↔dương |

## 7. Delta có dấu trong một operator Java

Một kiểu dữ liệu đơn giản có thể biểu diễn thay đổi bằng payload và trọng số:

```java
public record Delta<T>(T value, long weight) {
    public Delta {
        if (weight == 0) {
            throw new IllegalArgumentException("Zero weight is not a change");
        }
    }
}

record Sale(String region, long amount) {}

record RevenueContribution(String region, long amount) {}
```

Các khối Java là những snippet độc lập; khi đưa vào project, đặt mỗi public top-level type trong file tương ứng hoặc bỏ public nếu ghép chung một file.

Operator map giữ nguyên trọng số:

```java
import java.util.function.Function;

public final class DeltaMap {
    public static <A, B> Delta<B> map(
        Delta<A> input,
        Function<A, B> mapper
    ) {
        return new Delta<>(mapper.apply(input.value()), input.weight());
    }
}
```

Filter chỉ phát delta nếu payload thỏa predicate:

```java
import java.util.Optional;
import java.util.function.Predicate;

public final class DeltaFilter {
    public static <T> Optional<Delta<T>> filter(
        Delta<T> input,
        Predicate<T> predicate
    ) {
        return predicate.test(input.value())
            ? Optional.of(input)
            : Optional.empty();
    }
}
```

Aggregate sum theo region:

```java
import java.util.HashMap;
import java.util.Map;

public final class RevenueByRegion {
    private final Map<String, Long> totalByRegion = new HashMap<>();

    // Giả định operator serialize các lần gọi apply.
    public void apply(Delta<RevenueContribution> delta) {
        RevenueContribution contribution = delta.value();
        long signedAmount = Math.multiplyExact(
            delta.weight(), contribution.amount()
        );
        totalByRegion.merge(
            contribution.region(), signedAmount, Math::addExact
        );
    }

    public long total(String region) {
        return totalByRegion.getOrDefault(region, 0L);
    }
}
```

Ví dụ ghép các operator:

```java
RevenueByRegion revenueState = new RevenueByRegion();
Sale sale = new Sale("north", 200);
Delta<Sale> sourceDelta = new Delta<>(sale, 1);

Delta<RevenueContribution> mapped = DeltaMap.map(
    sourceDelta,
    value -> new RevenueContribution(value.region(), value.amount())
);

DeltaFilter.filter(mapped, value -> value.amount() > 0)
    .ifPresent(revenueState::apply);
```

Nếu giao dịch bị hủy, source phát cùng payload với weight -1. Nếu giao dịch được sửa từ 200 thành 250, source phát hai delta: -1 cho Sale cũ và +1 cho Sale mới. Filter phải áp dụng predicate nhất quán cho cả insert và retraction của cùng phiên bản dữ liệu.

Đoạn code là ví dụ chạy trong một tiến trình với lời gọi tuần tự. Nó chưa có checkpoint, deduplication, epoch coordination hay phân phối state; các thành phần đó phải được bổ sung trong runtime thực.

## 8. Retraction và cập nhật khi điều kiện thay đổi

Retraction là delta âm dùng để rút lại đóng góp đã được phát trước đó. Nó xuất hiện khi bản ghi bị xóa hoặc sửa, khi điều kiện join/filter không còn đúng, hoặc khi kết quả tạm thời được thay bằng kết quả mới.

### Retraction phải đi theo đường phụ thuộc đã tạo output

Giả sử filter chỉ chuyển giao dịch có amount dương. Giao dịch A có amount 100 đã đi qua filter và đóng góp vào tổng. Sau đó giao dịch được sửa thành -10:

```text
Old value: Sale("north", 100)  -> đã được chuyển tiếp
New value: Sale("north", -10)  -> không thỏa filter

Delta đầu vào:
  -1 * Sale("north", 100)
  +1 * Sale("north", -10)

Delta đầu ra của filter:
  -1 * Sale("north", 100)
```

Filter chỉ phát retraction của giá trị cũ vì giá trị mới không thỏa điều kiện. Nếu operator chỉ nhìn giá trị mới và quên retraction cũ, tổng doanh thu sẽ vẫn chứa 100.

### Retraction và update theo khóa

Với bảng có primary key, một update thường cần biết phiên bản trước. Có thể biểu diễn:

```text
Before:
  key=O-10, status=PENDING, amount=100

After:
  key=O-10, status=PAID, amount=120

Delta:
  -1 * (O-10, PENDING, 100)
  +1 * (O-10, PAID, 120)
```

Nếu downstream chỉ cần trạng thái mới nhất, có thể dùng upsert theo key và version thay vì giữ multiset đầy đủ. Nhưng nếu downstream tính tổng, join hoặc lịch sử, retraction của phiên bản cũ thường cần thiết để duy trì kết quả.

### Không phải output nào cũng hỗ trợ retract

Một số sink chỉ hỗ trợ append-only. Khi kết quả đã phát, sink không thể xóa hoặc sửa dòng cũ. Có thể phát bản ghi correction có khóa/version, phát delta có dấu, ghi output vào bảng upsert theo primary key hoặc chuyển late correction sang quy trình reconciliation riêng.

Hợp đồng sink phải nói rõ output là snapshot thay thế, delta có dấu hay event điều chỉnh. Nếu không, consumer có thể cộng nhầm snapshot như một delta hoặc coi delta âm là bản ghi nghiệp vụ mới.

## 9. Epoch, thứ tự và tính nhất quán của delta

Trong một đồ thị có nhiều nhánh, các delta liên quan có thể đến ở thời điểm khác nhau. Ví dụ một giao dịch đồng thời cập nhật quan hệ khách hàng, quan hệ đơn hàng và tổng doanh thu. Nếu một operator phát output giữa chừng, downstream có thể tạm thời nhìn thấy trạng thái chưa nhất quán.

Một cách tổ chức là gom các thay đổi thuộc cùng một lần cập nhật logic vào **epoch** hoặc transaction:

```mermaid
flowchart TD
    E["Epoch e: source changes"] --> A["Operator A"]
    E --> B["Operator B"]
    A --> C["Join / aggregate"]
    B --> C
    C --> D["Commit output for epoch e"]
```

Epoch xác định tập delta nào phải được xử lý cùng nhau. Một operator có thể nhận các delta của epoch e trên các input, cập nhật state theo giao thức nhất quán, tính đủ đóng góp từ các nhánh, phát output gắn với epoch e rồi commit hoặc checkpoint tiến độ. Framework có thể dùng transaction ID, batch ID, checkpoint barrier hoặc logical timestamp thay cho tên epoch.

### Thứ tự áp dụng delta

Với aggregate sum, cộng các delta thường có tính kết hợp nên thứ tự áp dụng không ảnh hưởng kết quả cuối, miễn là không bỏ sót hoặc áp dụng trùng. Với state máy trạng thái như đơn hàng, thứ tự có thể quan trọng:

```text
PENDING -> PAID -> SHIPPED
```

Nếu nhận trạng thái SHIPPED trước PAID, operator có thể từ chối hoặc giữ lại sự kiện để xử lý sau. Không thể chỉ cộng các trạng thái như số học; cần sequence/version và quy tắc chuyển trạng thái.

### Delta có thể đến không đúng thứ tự

Mỗi delta nên có metadata đủ để kiểm tra thứ tự và nguồn gốc: event ID/change ID, entity key, source partition và offset/sequence, epoch/transaction ID, version trước/sau và timestamp nghiệp vụ nếu thứ tự dựa trên event time.

Nếu delta version 8 đến trước version 7, operator cần biết có thể áp dụng version 8 ngay hay phải chờ/đối soát version 7. Chính sách phụ thuộc vào việc delta là phép cộng độc lập hay cập nhật trạng thái thay thế.

## 10. Incremental computation và differential dataflow

Incremental computation là ý tưởng rộng: duy trì kết quả bằng cách cập nhật theo thay đổi đầu vào. **Differential dataflow** là một họ kỹ thuật/mô hình cụ thể dùng collection có trọng số, delta và logical timestamp để truyền thay đổi qua đồ thị, kể cả trong các phép tính lặp.

Các ý tưởng thường gặp:

- Dữ liệu được biểu diễn như collection với multiplicity hoặc weight;
- Thay đổi được biểu diễn thành các difference có dấu;
- Operator duy trì state cần thiết để cập nhật output;
- Logical timestamp/epoch xác định tiến độ của thay đổi;
- Frontier hoặc tín hiệu tiến độ giúp biết khi nào một tập thay đổi đã đủ điều kiện hoàn tất;
- Feedback/iteration có thể tính lặp đến khi không còn delta mới.

### Vì sao timestamp logic hữu ích?

Trong một phép tính lặp, cùng một key có thể thay đổi qua nhiều vòng. Logical timestamp có thể biểu diễn:

```text
(epoch=12, iteration=0)
(epoch=12, iteration=1)
(epoch=12, iteration=2)
```

Đây là cách mô tả khái niệm; định dạng timestamp thực tế phụ thuộc framework. Nó cho phép runtime phân biệt thay đổi thuộc vòng lặp nào và xác định khi nào một frontier đã tiến qua các công việc cần thiết.

### Khi nào cần incremental loop?

Một bài toán graph reachability có thể bắt đầu từ tập đỉnh nguồn, sau đó lặp:

1. Từ các đỉnh đã biết, tìm cạnh đi ra;
2. Phát các đỉnh mới chưa có trong tập kết quả;
3. Dùng các đỉnh mới làm input cho vòng tiếp theo;
4. Dừng khi vòng lặp không tạo thêm delta.

Nếu mỗi vòng quét lại toàn bộ đồ thị, chi phí có thể rất lớn. Nếu chỉ truyền frontier/delta mới, mỗi vòng tập trung vào phần vừa được khám phá. Cần state visited để loại trùng và điều kiện kết thúc khi delta rỗng.

Không phải mọi vòng lặp đều hội tụ. Nếu phép biến đổi liên tục tạo thay đổi mới hoặc có chu kỳ không được kiểm soát, cần giới hạn vòng lặp, phát hiện chu kỳ hoặc chứng minh điều kiện hội tụ.
## 11. Ví dụ end-to-end: cập nhật doanh thu theo vùng

Giả sử source phát sự kiện giao dịch có ID, vùng và số tiền. Pipeline cần duy trì tổng doanh thu theo vùng và chỉ phát phần thay đổi:

```mermaid
flowchart LR
    S["CDC / transaction events"] --> V["Validate + normalize"]
    V --> F["Filter eligible sales"]
    F --> G["Delta aggregate by region"]
    G --> O["Upsert / delta sink"]
```

Ban đầu:

```text
State:
  north = 1000
  south = 500
```

Source nhận giao dịch mới:

```text
Delta input:
  +1 * Sale(id=TX-9, region=north, amount=200)

Delta aggregate:
  +200 for north

New state:
  north = 1200
  south = 500
```

Sau đó giao dịch TX-9 được sửa từ 200 thành 250:

```text
Delta input:
  -1 * Sale(id=TX-9, region=north, amount=200)
  +1 * Sale(id=TX-9, region=north, amount=250)

Delta aggregate:
  -200 + 250 = +50 for north

New state:
  north = 1250
  south = 500
```

Nếu giao dịch bị hủy:

```text
Delta input:
  -1 * Sale(id=TX-9, region=north, amount=250)

Delta aggregate:
  -250 for north

New state:
  north = 1000
  south = 500
```

Pipeline chỉ cập nhật phần bị ảnh hưởng. Để kết quả chính xác, source phải phát đủ before-image cho retraction hoặc cung cấp change record có cả giá trị cũ và mới; aggregate phải giữ state theo region; sink phải hỗ trợ upsert hoặc delta có dấu; và event ID/offset phải được quản lý để retry không cộng trùng.

## 12. State, checkpoint và phục hồi

Delta operator thường cần state để tính thay đổi tiếp theo. Nếu worker lỗi sau khi cập nhật state nhưng trước khi gửi output, hoặc gửi output xong nhưng chưa checkpoint, hệ thống có thể rơi vào trạng thái không rõ delta đã được áp dụng hay chưa.

Một checkpoint nhất quán cần phối hợp:

- State hiện tại của từng operator;
- Offset hoặc sequence đã tiêu thụ từ source;
- Delta đang chờ xử lý hoặc dữ liệu trên các cạnh nếu runtime yêu cầu;
- Epoch/transaction đang mở;
- Tiến độ commit của sink hoặc transaction tương ứng.

```mermaid
flowchart TD
    A["Source offset"] --> C["Consistent checkpoint"]
    B["Operator delta state"] --> C
    D["Pending epoch / channel state"] --> C
    C --> P["Durable snapshot"]
    P --> R["Restore and replay"]
```

Nếu chỉ khôi phục aggregate state mà source phát lại delta đã áp dụng, tổng có thể bị cộng trùng. Nếu source offset tiến quá xa so với state, một số delta có thể bị bỏ sót. Cần checkpoint barrier, transactional sink, idempotent writes hoặc giao thức commit tương đương để phối hợp state và output.

### Replay và idempotency

Một cách chống áp dụng trùng là ghi nhận event ID hoặc sequence đã xử lý. Có thể lưu watermark/offset của source partition cùng checkpoint state. Với sink hỗ trợ upsert, dùng khóa ổn định và version để một lần retry không tạo thêm dòng mới.

Không nên chỉ dựa vào timestamp để deduplicate nếu hai sự kiện hợp lệ có thể cùng timestamp. Identity phải phản ánh duy nhất sự kiện theo hợp đồng source.

## 13. Khi nào delta propagation không có lợi?

Incremental computation có chi phí riêng:

- Phải giữ state, index hoặc lịch sử đóng góp;
- Phải phát retraction khi dữ liệu cũ bị thay đổi;
- Join có thể tạo delta output lớn hơn nhiều so với delta input;
- Một thay đổi có thể lan truyền tới nhiều nút downstream;
- Checkpoint và migration phải lưu state lớn;
- Debugging khó hơn vì output hiện tại phụ thuộc vào chuỗi delta trước đó.

Full recomputation có thể phù hợp hơn khi dataset nhỏ, thay đổi thường ảnh hưởng phần lớn dữ liệu, phép tính khó cập nhật gia tăng, hoặc chi phí lưu state và xử lý retraction cao hơn chi phí quét lại.

Một chiến lược thực tế là incremental update thường xuyên, kết hợp periodic full recomputation để đối soát hoặc sửa sai tích lũy. Hai kết quả cần được so sánh theo cùng snapshot/epoch để tránh so sánh các trạng thái khác thời điểm.

## 14. Kiểm thử tính đúng đắn của delta

Một kiểm thử quan trọng là so sánh incremental result với full recomputation:

\[
Incremental(F,R,\Delta R)
\stackrel{?}{=}F(R+\Delta R)
\]

Với mỗi kịch bản, tạo dữ liệu ban đầu R, tính kết quả, áp dụng một chuỗi delta để nhận R', rồi so sánh state/output incremental với kết quả tính lại từ R'.

| Ca kiểm thử | Điều cần xác minh |
| --- | --- |
| Insert một phần tử | Delta dương làm tăng đúng output |
| Delete một phần tử | Delta âm rút đúng đóng góp cũ |
| Update một bản ghi | Retraction cũ và insertion mới tạo kết quả chính xác |
| Filter predicate đổi từ false sang true | Output được thêm khi phiên bản mới thỏa điều kiện |
| Filter predicate đổi từ true sang false | Output cũ được rút lại |
| Join thay đổi một phía | Ghép delta với state phía còn lại |
| Join thay đổi cả hai phía cùng epoch | Cross-term không bị bỏ sót hoặc đếm hai lần |
| Distinct multiplicity 2 xuống 1 | Phần tử vẫn tồn tại trong output distinct |
| Distinct multiplicity 1 xuống 0 | Output distinct phát retraction |
| Duplicate delta/replay | State không bị áp dụng trùng |
| Delta đến sai thứ tự | Version/sequence policy xử lý đúng |
| Worker restart | Checkpoint và replay tạo lại đúng kết quả |
| Overflow trọng số/tổng | Lỗi được phát hiện hoặc dùng kiểu số phù hợp |

Property-based testing có thể sinh chuỗi insert/update/delete ngẫu nhiên rồi so sánh kết quả incremental với phép tính tham chiếu. Đây là cách tốt để phát hiện lỗi retraction, multiplicity và thứ tự mà ví dụ cố định có thể bỏ sót.

## 15. Quan sát và vận hành

Các chỉ số cần theo dõi:

- Số delta vào/ra theo operator và cạnh;
- Tỷ lệ delta dương/âm;
- Kích thước delta so với kích thước input hiện tại;
- Fan-out của một delta và số output tuple được tạo;
- State size, index size và số key đang hoạt động;
- Epoch processing latency và thời gian chờ đủ input;
- Retraction không khớp, multiplicity âm hoặc version gap;
- Retry, duplicate, replay và checkpoint duration;
- Sink commit latency và số correction/revision được phát.

Nếu một delta nhỏ tạo ra hàng triệu output tuple, join hoặc fan-out có thể là bottleneck. Nếu số delta âm tăng đột biến, cần kiểm tra source correction, duplicate retraction hoặc logic update. Nếu state tăng liên tục dù dữ liệu đã hết vòng đời, cần TTL/compaction hoặc cleanup.

## 16. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ phát giá trị mới khi update | Aggregate giữ cả đóng góp cũ | Phát retraction cũ và insertion mới |
| Không giữ identity/old value | Không thể rút lại output đã phát | Lưu before-image, event ID hoặc index theo key |
| Join bỏ cross-term khi hai input đổi cùng epoch | Thiếu tuple kết hợp từ hai delta mới | Dùng công thức delta join đầy đủ hoặc xử lý tuần tự đúng giao thức |
| Min/max chỉ lưu scalar hiện tại | Không tìm được giá trị kế tiếp khi xóa cực trị | Giữ multiset/frequency hoặc ordered index |
| Distinct coi mọi retraction là xóa output | Mất phần tử vẫn còn multiplicity dương | Theo dõi multiplicity |
| Retry delta không idempotent | Cộng/trừ state nhiều lần | Event ID, sequence, checkpoint và dedup |
| Sink không hiểu retraction | Kết quả cũ không được sửa hoặc bị cộng trùng | Định nghĩa output là delta, upsert hay revision |
| Không đồng bộ epoch giữa nhiều input | Downstream thấy trạng thái trung gian sai | Transaction/epoch barrier và commit rõ ràng |
| Giữ state không giới hạn | Memory/checkpoint tăng | TTL, compaction và cleanup theo semantics |
| Dùng incremental cho thay đổi toàn cục | Delta lan truyền quá rộng, overhead lớn | Đo chi phí và cân nhắc full recomputation |

## 17. Bài tập tự kiểm tra

**Câu 1.** Một bản ghi có giá trị 100 được sửa thành 130. Delta có dấu cần phát là gì?

*Đáp án:* -1 cho phiên bản cũ 100 và +1 cho phiên bản mới 130. Aggregate sum chỉ tăng ròng 30.

**Câu 2.** Vì sao filter cần phát retraction khi một phần tử đã thỏa predicate bị sửa thành phần tử không thỏa?

*Đáp án:* Vì output cũ đã được chuyển tiếp trước đó. Nếu không rút lại, downstream vẫn giữ đóng góp cũ.

**Câu 3.** Hai input R và S cùng thay đổi trong một epoch. Vì sao delta join có thành phần ΔR join ΔS?

*Đáp án:* Vì tuple mới có thể hình thành từ một tuple mới của R và một tuple mới của S; bỏ cross-term sẽ bỏ sót các kết quả đó khi delta cùng được tính từ snapshot cũ.

**Câu 4.** Aggregate average cần giữ state nào để cập nhật chính xác?

*Đáp án:* Sum và count. Average được tính lại bằng sum/count sau khi áp dụng delta.

**Câu 5.** Một giá trị có multiplicity 3 trong distinct operator nhận delta -1. Có cần phát retraction không?

*Đáp án:* Không. Multiplicity còn 2, nên phần tử vẫn tồn tại trong kết quả distinct.

**Câu 6.** Worker đã cập nhật aggregate state nhưng chưa commit output rồi bị lỗi. Cần cơ chế gì để tránh mất hoặc áp dụng trùng delta?

*Đáp án:* Checkpoint nhất quán giữa operator state và source progress, kết hợp transactional/idempotent sink hoặc replay protocol có event ID/sequence.

## Ghi nhớ

**Delta propagation** truyền phần thay đổi qua đồ thị thay vì tính lại toàn bộ. Trọng số dương biểu diễn insert, trọng số âm biểu diễn retraction; update thường là rút phiên bản cũ rồi thêm phiên bản mới. Map và filter có thể biến đổi delta trực tiếp, còn join, distinct, min/max và aggregate cần state để tính đúng phần thay đổi.

Muốn pipeline gia tăng đáng tin cậy, hãy giữ identity và before-image cần thiết, xử lý cross-term của join, đồng bộ các delta cùng epoch, định nghĩa rõ output/retraction ở sink và phối hợp checkpoint với source progress. Kiểm thử bằng cách so sánh kết quả incremental với full recomputation trên cùng snapshot. Incremental computation chỉ thực sự hiệu quả khi chi phí delta và state nhỏ hơn lợi ích tránh tính lại toàn bộ.
