# Luồng có gắn nhãn để phân biệt các lần tính toán

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **tagged-token dataflow** (luồng dữ liệu có token gắn nhãn) và lý do một nút cần phân biệt các **lần kích hoạt** khi nhiều bộ dữ liệu cùng đi qua đồ thị.
- Mô tả token dưới dạng cặp **`(tag, value)`**, hiểu cách nút nhiều đầu vào ghép token theo **cùng ngữ cảnh tính toán**.
- Phân biệt nhãn của lần gọi, nhãn vòng lặp, nhãn phần tử và khóa nghiệp vụ; biết khi nào cần ghép theo khóa hoặc cửa sổ thay vì ghép theo thứ tự đến.
- So sánh cách chạy một lượt qua DAG với **dynamic/tagged-token dataflow** có nhiều lượt tính toán đang hoạt động đồng thời và có vòng phản hồi.
- Thiết kế quy tắc sinh, giữ, biến đổi và kết thúc nhãn; nhận diện lỗi ghép nhầm, treo join, dữ liệu trùng và bộ đệm không giới hạn.
- Xây dựng ví dụ Java minh họa nút join theo tag và liên hệ với `CompletableFuture`, Reactive Streams, lập lịch, backpressure và xử lý phân tán.

Trong **Dataflow Programming**, đồ thị biểu diễn quan hệ phụ thuộc: khi các đầu vào cần thiết có mặt, một nút có thể thực hiện phép biến đổi rồi phát kết quả tới các nút tiếp theo. Ở mô hình đơn giản, ta thường hình dung **mỗi cạnh có một giá trị cho một lần tính toán**. Trong hệ thống thực tế, nhiều yêu cầu, nhiều phần tử hoặc nhiều vòng lặp có thể đi qua **cùng một đồ thị** tại cùng thời điểm. Nếu chỉ nhìn giá trị và thời điểm đến, nút kết hợp dễ lấy nhầm kết quả thuộc những lần tính toán khác nhau. **Gắn nhãn cho token** là một cách giải quyết vấn đề nhận diện ngữ cảnh đó.

## 1. Vấn đề: cùng một đồ thị, nhiều lần chạy xen kẽ

Xét phép tính:

\[
z=(a+b)\times(c-d)
\]

Một đồ thị xử lý biểu thức có hai nhánh độc lập: `Cộng` tính `a+b`, `Trừ` tính `c-d`, và `Nhân` cần đủ cả hai kết quả.

```mermaid
flowchart LR
    IN["Đầu vào"] --> SUM["Cộng a+b"]
    IN --> DIFF["Trừ c-d"]
    SUM --> MUL["Nhân"]
    DIFF --> MUL
    MUL --> OUT["Kết quả z"]
```

Với **một** bộ dữ liệu, kết quả `Cộng` và `Trừ` rõ ràng phải được ghép với nhau. Nhưng giả sử có hai yêu cầu gần như đồng thời:

| Lượt tính | `a` | `b` | `c` | `d` | `a+b` | `c-d` | `z` đúng |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `R-101` | 2 | 3 | 10 | 4 | 5 | 6 | 30 |
| `R-102` | 7 | 1 | 20 | 8 | 8 | 12 | 96 |

Do thời gian xử lý và lập lịch khác nhau, token có thể tới nút `Nhân` theo thứ tự:

```text
Từ nhánh Cộng:  5 (R-101), 8 (R-102)
Từ nhánh Trừ:  12 (R-102), 6 (R-101)
```

Nếu `Nhân` ghép phần tử đầu tiên của mỗi nhánh, nó có thể tính **`5 × 12 = 60`** và **`8 × 6 = 48`**, đều sai. Bản thân các phép cộng và trừ vẫn tính đúng; sai sót nằm ở **quy tắc kết hợp kết quả từ các nhánh**.

Một thiết kế có nhãn truyền đi:

```text
Cộng: (R-101, 5),  (R-102, 8)
Trừ:  (R-102, 12), (R-101, 6)

Nhân: ghép những token có cùng tag
       R-101 -> 5 × 6  = 30
       R-102 -> 8 × 12 = 96
```

Thứ tự đến giữa hai lượt có thể khác nhau mà vẫn cho **cùng phép ghép logic**. Đây là động lực cốt lõi của *tagged-token dataflow*.

## 2. Token có nhãn và ngữ nghĩa kích hoạt

Trong mô hình có nhãn, một token có thể được hình dung như:

\[
\operatorname{Token} = (\text{tag},\ \text{value})
\]

`value` là dữ liệu thực tế như số, bản ghi, vector hay kết quả trung gian. `tag` xác định **lần tính toán hoặc ngữ cảnh** mà giá trị thuộc về. Ở một mô hình tổng quát hơn, nơi nhận token còn được xác định bằng **nút và cổng đầu vào** (*input port*); cổng đầu vào là vị trí kết nối, không phải một phần bắt buộc của trường `tag`.

Ví dụ:

```text
Token tại cổng LEFT  của nút Nhân: (tag=R-101, value=5)
Token tại cổng RIGHT của nút Nhân: (tag=R-101, value=6)
```

Nút `Nhân` có thể **firing** (kích hoạt thực thi) cho `R-101` khi mỗi cổng cần thiết đều có token mang tag `R-101`. Sau khi xử lý, nó phát token `(R-101, 30)` đến nút kế tiếp.

### 2.1. Quy tắc ghép token theo tag

Với nút hai đầu vào `F`, quy tắc cơ bản là:

\[
F((t,x),(t,y)) \longrightarrow (t,f(x,y))
\]

Hai token **cùng tag `t`** có thể được ghép để tính `f(x,y)`. Hai token với tag khác nhau **không được ghép** chỉ vì chúng tới trước hay nằm ở đầu hàng đợi. Với một nút có nhiều cổng, mỗi cổng phải có token phù hợp theo **quy tắc kích hoạt cụ thể của nút**; một số operator chỉ cần một cổng, một số cần tất cả, một số cần cửa sổ hoặc một tập token.

```mermaid
flowchart LR
    LA["LEFT: (R-101, 5)"] --> J["Join theo tag"]
    LB["LEFT: (R-102, 8)"] --> J
    RA["RIGHT: (R-102, 12)"] --> J
    RB["RIGHT: (R-101, 6)"] --> J
    J --> OA["(R-101, 30)"]
    J --> OB["(R-102, 96)"]
```

Đồ thị minh họa hai lượt độc lập **dùng chung một bản thiết kế nút**. Cần hiểu rằng các cạnh trên có thể là những dòng token đi qua cùng một cổng, chứ không bắt buộc là bốn cạnh vật lý riêng.

### 2.2. Nhãn dùng để làm gì?

Nhãn phải mang đủ thông tin để nhận ra **những token nào được phép phối hợp với nhau**:

| Thành phần nhãn có thể có | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `runId` / `requestId` | Phân biệt các lần yêu cầu hoặc công việc | `R-101`, `R-102` |
| `invocationId` | Phân biệt các lời gọi hàm hoặc tác vụ lồng nhau | `call-17` |
| `iteration` / `epoch` | Phân biệt vòng lặp hoặc thế hệ trạng thái | `0`, `1`, `2` |
| `elementIndex` / `sequence` | Phân biệt nhiều phần tử của cùng lượt | `index=42` |
| `scope` / `path` | Phân biệt nhánh của lời gọi đệ quy hoặc tác vụ con | `root/left/3` |

Một tag thường là **khóa tổ hợp**, chẳng hạn:

```text
Tag(runId = "R-101", invocationId = "calc-total",
    iteration = 2, elementIndex = 17)
```

Không phải hệ thống nào cũng cần đủ các trường trên. Cần thiết kế độ chi tiết để **các token cần kết hợp có cùng tag**, trong khi **các token không được phép kết hợp có tag khác nhau**.

**Tag không đồng nghĩa với timestamp, thread ID hay tên máy.** Một lượt tính toán có thể chạy trên nhiều thread/máy khác nhau; thời điểm thực thi không phải danh tính logic của lượt đó. `traceId` hoặc `correlationId` trong observability có thể giúp theo dõi hành trình tương tự, nhưng một ID truy vết chưa chắc đủ để ghép đúng các **vòng lặp, tác vụ con hoặc phần tử**. Khi dùng ID nghiệp vụ như `orderId`, cần xét việc cùng đơn có thể được cập nhật nhiều lần.

## 3. Từ static dataflow đến dynamic/tagged-token dataflow

### 3.1. Cách nhìn tĩnh (*static dataflow*)

Trong mô hình dataflow tĩnh cổ điển, một **instance** của nút thường được coi là sẵn sàng khi mỗi cạnh đầu vào bắt buộc có token. Để tránh nhiều lượt ghi đè hoặc trộn kết quả, runtime có thể giới hạn số token đang hoạt động trên mỗi cạnh hoặc tạo ranh giới hoàn tất giữa các lượt. Mô hình này rất thuận tiện cho DAG hữu hạn và phép tính một lượt.

Tuy nhiên, nếu cùng một cấu trúc được sử dụng cho nhiều lời gọi đang chồng nhau, ta cần cơ chế phân biệt chúng hoặc tạo các bản sao riêng của đồ thị.

### 3.2. Cách nhìn động với token có nhãn

Trong **dynamic/tagged-token dataflow**, nhiều token mang **các tag khác nhau** có thể cùng tồn tại trong một vùng của đồ thị. Operator dùng tag để tìm những token cùng ngữ cảnh. Một nút logic có thể kích hoạt nhiều lần cho những tag khác nhau, thậm chí trước khi toàn bộ đồ thị hoàn thành lượt trước.

```mermaid
flowchart LR
    SOURCE["Nhiều request / vòng lặp"] --> SPLIT["Fan-out (giữ tag)"]
    SPLIT --> A["Nhánh A"]
    SPLIT --> B["Nhánh B"]
    A --> MATCH["Kho ghép token theo tag"]
    B --> MATCH
    MATCH --> OUT["Kết quả từng lượt"]
```

| Đặc điểm | Dataflow tĩnh đơn giản | Tagged-token/dynamic dataflow |
| --- | --- | --- |
| Lượt tính toán đang hoạt động | Thường dễ mô hình hóa một lượt tại một vùng đồ thị | Có thể có nhiều lượt xen kẽ trên cùng nút/cạnh |
| Nhận diện dữ liệu | Vị trí cổng và pha thực thi có thể đã đủ | Thêm tag để xác định ngữ cảnh của token |
| Nút nhiều đầu vào | Ghép token theo trạng thái một lượt | Ghép token có tag tương thích tại các cổng |
| Hỗ trợ vòng lặp/lời gọi lồng | Thường cần điều phối lượt riêng | Tag có thể mang iteration/invocation context |
| Chi phí | Mô hình đơn giản, ít metadata | Phải lưu, so khớp và quản lý vòng đời tag/token |
| Rủi ro | Hạn chế chồng lấn nếu không có cơ chế bổ sung | Tag sai, token thiếu, bộ nhớ chờ join tăng |

Đây là **so sánh mô hình**, không phải luật rằng mọi framework thực tế đều rơi hoàn toàn vào một cột. Một engine DAG có thể phân biệt các lần chạy bằng `runId`; một engine streaming có thể phân vùng theo khóa; một mô hình static dataflow cũng có thể được tái sử dụng cho nhiều đợt xử lý được điều phối bên ngoài.

## 4. Truyền, chuyển đổi và kết thúc nhãn trong đồ thị

Tag là phần của ngữ nghĩa thực thi, nên không thể tùy ý thêm hoặc xóa.

### 4.1. Fan-out thường giữ nguyên tag

Khi cùng một token đi vào hai nhánh độc lập, mỗi nhánh nhận cùng **ngữ cảnh** của dữ liệu đó:

```text
Input: (R-101, Order)

Branch A -> (R-101, PriceResult)
Branch B -> (R-101, RiskResult)

Join    -> (R-101, Decision)
```

Nếu một nhánh làm mất tag, join không còn biết kết quả đó thuộc lượt nào. Nếu một nhánh thay tag theo quy tắc khác với nhánh còn lại, join có thể **chờ vĩnh viễn** vì không nhận được cặp tương thích.

### 4.2. Vòng lặp phải phân biệt iteration

Xét cập nhật trạng thái:

\[
s_{k+1}=f(s_k,e_k)
\]

Trong đó `s_k` là trạng thái vòng `k`, còn `e_k` là đầu vào tương ứng. Một cách gắn tag là `(runId, iteration)`:

```text
(R-101, iteration=0, state=s0)
                  |
                  v
              update(s0,e0)
                  |
                  v
(R-101, iteration=1, state=s1)
                  |
                  v
              update(s1,e1)
                  |
                  v
(R-101, iteration=2, state=s2)
```

Quy tắc quan trọng là **kết quả vòng `k` chỉ trở thành dữ liệu của vòng `k+1` qua một phép chuyển tag có chủ đích**. Nếu cả `s0`, `s1` đều dùng một tag `R-101` và cùng đi đến một cổng, runtime sẽ không tự biết state nào thuộc vòng nào.

```mermaid
flowchart LR
    SEED["Seed: state(0)"] --> UPDATE["Update state(k), event(k)"]
    EVENT["Event cùng runId, iteration=k"] --> UPDATE
    UPDATE --> OUT["Kết quả vòng k"]
    UPDATE --> NEXT["Advance tag: iteration=k+1"]
    NEXT -.->|"Feedback có độ trễ"| UPDATE
```

Sơ đồ này mô tả **quan hệ logic giữa các vòng**. Một runtime thực tế cần nút quản lý trạng thái hoặc delay, token khởi tạo và quy tắc kích hoạt; chỉ thêm mũi tên quay lại không tự bảo đảm vòng lặp bắt đầu hoặc hội tụ.

### 4.3. Lời gọi lồng nhau và đệ quy

Nếu `R-101` gọi hai tác vụ con `left` và `right`, mỗi tác vụ có thể phát nhiều token. Chỉ dùng `runId=R-101` sẽ không phân biệt được kết quả của từng lời gọi con. Có thể dùng tag dạng:

```text
R-101 / left  / iteration=0
R-101 / right / iteration=0
```

Khi cần tổng hợp hai tác vụ con, phải có **quy tắc gom về ngữ cảnh cha**. Điều này thường đòi hỏi node thu thập biết cấu trúc con và có cơ chế báo hoàn tất, thay vì yêu cầu hai tag `left` và `right` bằng nhau.

Với lời gọi đệ quy, tag có thể bao gồm đường dẫn lời gọi hoặc ID instance để kết quả của hai nhánh có cùng độ sâu không bị trộn. Một tag chỉ chứa **độ sâu đệ quy** thường chưa đủ, vì hai lời gọi ở cùng độ sâu có thể độc lập.

### 4.4. Khi nào xóa hoặc hợp nhất tag?

Sau khi kết thúc một lượt, runtime phải giải phóng token đang đợi và trạng thái ghép tương ứng. Việc bỏ trường `iteration` hoặc `elementIndex` chỉ an toàn tại ranh giới **gom kết quả đã xác định rõ**: ví dụ khi đã nhận tất cả phần tử thuộc một batch hoặc khi đã có tín hiệu hoàn tất phiên bản. Bỏ tag quá sớm có thể dẫn đến kết quả các lượt bị gộp nhầm.

## 5. Phân biệt join theo tag, merge và xử lý nhánh điều kiện

Các operator này có ý nghĩa khác nhau dù sơ đồ có thể đều gồm nhiều cạnh hướng vào một nút:

| Operator | Khi nào có thể phát kết quả? | Ví dụ |
| --- | --- | --- |
| **Join hai cổng cùng tag** | Khi đủ các đầu vào được yêu cầu mang tag tương thích | Ghép `Price(R-101)` với `Risk(R-101)` |
| **Merge/union** | Khi có phần tử từ một trong các nguồn; không nhất thiết đợi nguồn còn lại | Gộp sự kiện lỗi từ hai dịch vụ |
| **Conditional switch** | Khi điều kiện quyết định nhánh nhận token | Đơn hợp lệ đi tiếp, đơn sai đi sang luồng lỗi |
| **Conditional merge** | Nhận kết quả từ **một nhánh đã được chọn**; biết nhánh nào sẽ phát | Hợp nhất kết quả xử lý theo loại thanh toán |
| **Reduce/aggregate** | Khi đủ phần tử theo quy tắc nhóm/cửa sổ/hoàn tất | Tổng doanh số của một batch |

Điểm dễ sai nhất là **join chờ tất cả cổng sau một rẽ nhánh điều kiện**:

```mermaid
flowchart LR
    INPUT["Yêu cầu"] --> CHOICE{"Hợp lệ?"}
    CHOICE -->|Có| OK["Xử lý chính"]
    CHOICE -->|Không| ERR["Xử lý lỗi"]
    OK --> MERGE["Merge theo nhánh đã chọn"]
    ERR --> MERGE
    MERGE --> SINK["Kết quả"]
```

Mỗi yêu cầu chỉ chạy **một** nhánh. Nếu dùng một join hai cổng yêu cầu đồng thời `OK(tag)` và `ERR(tag)`, nút sẽ chờ token ở nhánh **không bao giờ được chạy**. Cần chọn toán tử `merge` đúng ngữ nghĩa hoặc gửi thêm thông tin điều khiển để báo nhánh không được chọn.

Với dữ liệu streaming, **join theo khóa nghiệp vụ** có thể khác join theo tag lượt tính. Ví dụ `Stock(orderId=R-101, version=3)` và `Risk(orderId=R-101, version=2)` có cùng `orderId` nhưng khác phiên bản; ghép chỉ theo `orderId` có thể tạo quyết định không nhất quán. Ngược lại, một phép tổng hợp có thể **cố ý** ghép dữ liệu từ nhiều `runId` theo `customerId` và cửa sổ thời gian. Do đó, phải xác định **điều kiện tương thích** chứ không mặc nhiên coi mọi phép join là so sánh một trường ID.

## 6. Java 17: hiện thực một nút join theo tag

Ví dụ sau cài đặt một nút `MultiplyJoin` có hai cổng `LEFT`, `RIGHT`. Mỗi token chứa `Tag(runId, iteration)` và một số nguyên. Nút lưu những token đến trước; khi hai cổng có token **cùng tag**, nó tính tích và phát kết quả gắn đúng tag đó.

Để dễ học, ví dụ **giả định mỗi cổng gửi tối đa một token cho một tag đang chờ** và các lời gọi gửi token không đồng thời (nếu có đồng thời, phương thức đã dùng `synchronized` để bảo vệ hai map). Nó minh họa quy tắc ghép, chưa giải quyết đầy đủ dedup, timeout và lưu bền trong sản xuất.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public class TaggedJoinDemo {
    record Tag(String runId, int iteration) {}
    record Token(Tag tag, int value) {}

    static final class MultiplyJoin {
        private final Map<Tag, Integer> left = new HashMap<>();
        private final Map<Tag, Integer> right = new HashMap<>();

        public synchronized Optional<Token> onLeft(Token token) {
            if (left.containsKey(token.tag())) {
                throw new IllegalArgumentException("LEFT duplicate pending tag");
            }
            left.put(token.tag(), token.value());
            return emitIfReady(token.tag());
        }

        public synchronized Optional<Token> onRight(Token token) {
            if (right.containsKey(token.tag())) {
                throw new IllegalArgumentException("RIGHT duplicate pending tag");
            }
            right.put(token.tag(), token.value());
            return emitIfReady(token.tag());
        }

        private Optional<Token> emitIfReady(Tag tag) {
            if (!left.containsKey(tag) || !right.containsKey(tag)) {
                return Optional.empty();
            }
            int product = Math.multiplyExact(left.get(tag), right.get(tag));
            left.remove(tag);
            right.remove(tag);
            return Optional.of(new Token(tag, product));
        }
    }

    public static void main(String[] args) {
        MultiplyJoin join = new MultiplyJoin();
        Tag a = new Tag("R-101", 0);
        Tag b = new Tag("R-102", 0);

        System.out.println(join.onLeft(new Token(a, 5)));
        System.out.println(join.onRight(new Token(b, 12)));
        System.out.println(join.onRight(new Token(a, 6)));
        System.out.println(join.onLeft(new Token(b, 8)));
    }
}
```

Chạy với Java 17 trở lên:

```bash
javac TaggedJoinDemo.java
java TaggedJoinDemo
```

Đầu ra minh họa:

```text
Optional.empty
Optional.empty
Optional[Token[tag=Tag[runId=R-101, iteration=0], value=30]]
Optional[Token[tag=Tag[runId=R-102, iteration=0], value=96]]
```

Thử thay `new Tag("R-101", 0)` bằng `new Tag("R-101", 1)` ở đầu vào `RIGHT`: kết quả vòng `0` sẽ **chưa phát**, vì hai token khác `iteration` không được ghép. Điều đó đúng theo ngữ nghĩa: nếu chúng thuộc hai vòng khác nhau thì phải chờ dữ liệu tương ứng, thay vì ghép nhầm.

### 6.1. Tại sao ví dụ chưa đủ dùng trong production?

`Map<Tag, Integer>` minh họa một **matching store** nhưng còn giới hạn:

1. **Token trùng sau khi đã phát:** khi hai giá trị được lấy ra khỏi map, cùng tag có thể được gửi lại. Ví dụ không ghi nhớ tag đã hoàn tất, nên các bản sao có thể ghép thành kết quả thứ hai. Muốn chặn, cần trạng thái completed/dedup có giới hạn vòng đời hoặc cơ chế idempotent ở sink.
2. **Thiếu một phía:** token còn lại nằm trong map không thời hạn. Cần deadline, cancellation, thông điệp hoàn tất, TTL hoặc một quy tắc đóng vòng cụ thể.
3. **Nhiều phần tử cùng tag và cổng:** map một giá trị không biểu diễn đúng trường hợp có nhiều token hợp lệ cho một tag. Có thể bổ sung `elementIndex`, hàng đợi theo tag với quy tắc ghép cụ thể, hoặc cơ chế cửa sổ.
4. **Quy mô và bộ nhớ:** map giữ dữ liệu trên heap một tiến trình. Khi phân tán cần partition, checkpoint/khôi phục và điều phối tag phù hợp.
5. **Lỗi tính toán:** phép nhân kiểm tra tràn bằng `multiplyExact` có thể ném ngoại lệ; phải có nhánh lỗi và quyết định xử lý token chờ.
6. **Tác dụng phụ:** demo chỉ trả kết quả. Việc phát tin nhắn hoặc lưu database sau đó cần idempotency và đảm bảo giao nhận riêng.

Một runtime hoàn chỉnh cần thiết kế **chính sách xử lý token thiếu, trùng, đến trễ, đổi phiên bản, cũng như giới hạn số tag đang mở**. `synchronized` chỉ bảo vệ bộ nhớ trong một JVM và không thay thế tính nhất quán phân tán.

### 6.2. Kết hợp với `CompletableFuture`

Khi xử lý một request riêng, `CompletableFuture` đã giữ được liên kết giữa hai nhánh nhờ các đối tượng future được ghép trực tiếp:

```java
// Trong phạm vi một yêu cầu, a và b là kết quả của cùng lượt tính.
CompletableFuture<Integer> a = CompletableFuture.supplyAsync(() -> 5);
CompletableFuture<Integer> b = CompletableFuture.supplyAsync(() -> 6);
CompletableFuture<Integer> result = a.thenCombine(b, Math::multiplyExact);
System.out.println(result.join()); // 30
```

Ta không nhất thiết phải tự tạo tag cho DAG **một lượt** như vậy. Nhưng khi nhiều request sinh token vào **cùng operator có trạng thái**, hoặc khi kết quả được gửi qua hàng đợi/broker và quay trở lại sau, cần cách định danh ngữ cảnh tương đương với tag. Một `CompletableFuture` không tự cung cấp matching store cho nhiều thông điệp rời rạc và cũng không có backpressure theo luồng vô hạn.

## 7. Tagged dataflow trong pipeline và hệ thống phân tán

Ví dụ hệ thống xử lý đơn hàng nhận nhiều sự kiện và chạy hai nhánh có thể minh họa như sau:

```mermaid
flowchart LR
    SOURCE["Order source"] --> ASSIGN["Gắn tag (orderId, version)"]
    ASSIGN --> PRICE["Tính giá"]
    ASSIGN --> RISK["Chấm điểm"]
    PRICE --> MATCH["Join theo tag"]
    RISK --> MATCH
    MATCH --> SAVE["Lưu quyết định có idempotency key"]
```

Quy trình:

1. Source cấp một tag được xác định rõ cho sự kiện/tác vụ; ví dụ `(O-101, version=7)`.
2. Mỗi nhánh nhận cùng tag, thực hiện xử lý riêng và gửi `(tag, result)`.
3. Join ghép đúng kết quả của cùng phiên bản đơn hàng. Nếu một nhánh trễ, nó giữ kết quả nhánh còn lại theo chính sách bộ đệm.
4. Sau khi hoàn tất, join phát `(tag, Decision)` và giải phóng dữ liệu chờ.
5. Sink dùng khóa hoạt động ổn định, ví dụ `(orderId, version, decisionType)`, để xử lý retry theo yêu cầu nghiệp vụ.

**Tag giải quyết nhận diện lượt tính, không tự cung cấp exactly-once hay idempotency.** Một sự kiện có thể được giao lại với cùng tag; nếu sink xử lý lại mà không kiểm soát, tác dụng phụ vẫn có thể trùng.

### 7.1. Phân vùng và khả năng mở rộng

Một runtime có thể **partition theo tag hoặc một phần tag** để các token cần ghép đến cùng worker. Chẳng hạn, `hash(runId)` giúp hai nhánh mang cùng `runId` đi tới một nơi lưu matching state, miễn là cả hai áp dụng cùng quy tắc partition và nhận diện chính xác các phiên bản/iteration.

Nếu chọn `hash(tag)` nhưng dữ liệu bị đổi tag tùy nhánh, hai nửa kết quả có thể tới hai worker khác nhau. Nếu chọn `hash(customerId)` thay cho `orderId`, nhiều đơn của cùng khách hàng tập trung về một partition, có thể gây điểm nóng. Khi cân bằng lại partition, state chờ ghép cần được chuyển hoặc khôi phục theo cơ chế của engine.

### 7.2. Tag và event time là hai khái niệm khác nhau

Trong streaming, `eventTime` ghi thời điểm sự kiện xảy ra; **watermark** mô tả tiến độ thời gian sự kiện theo quy ước của hệ thống để quyết định khi nào cửa sổ có thể kết thúc. Tag mô tả **danh tính lượt tính toán**. Một token có thể mang cả hai:

```text
tag = (orderId=O-101, version=7)
eventTime = 2026-12-01T10:00:02Z
value = RiskScore(0.12)
```

Nếu join theo `orderId/version`, việc hết hạn kết quả thiếu có thể dựa vào **processing-time timeout** hoặc **event-time window** tùy hợp đồng. Watermark không tự thay thế tag, và một tag không tự cho biết khi nào sẽ không còn phần tử đến trễ. Một runtime cần quy tắc rõ ràng cho dữ liệu đến sau khi đã đóng tag/window.

### 7.3. Trạng thái, checkpoint và replay

Matching store là **trạng thái đang chờ**. Nếu một worker chết sau khi đã nhận phía `LEFT` nhưng trước khi nhận `RIGHT`, việc khôi phục chỉ đúng khi runtime có thể tái tạo phía `LEFT` từ checkpoint/replay, hoặc giữ nó trong kho lưu bền. Khi replay, hai phía có thể nhận lại các bản sao. Do đó cần chính sách xử lý trùng và giao nhận tường minh.

Trạng thái thường có vòng đời gắn với `runId`, `iteration`, `window` hoặc `epoch`. Không nên giữ vô thời hạn những tag đã hoàn tất. Nhưng xóa quá sớm cũng có thể khiến một token đến trễ bị ghép thành lượt mới sai ngữ nghĩa.

## 8. Bài toán lưu bộ đệm và backpressure

Khi token ở một cổng đến nhanh hơn token tương ứng ở cổng kia, matching store sẽ tăng. Ví dụ một nhánh nhận **800 token/giây** và nhánh đối ứng chỉ hoàn thành ghép được **500 tag/giây**. Trong điều kiện tốc độ ổn định, không mất token và không có cơ chế điều tiết, số tag chưa ghép có thể tăng trung bình **300 tag/giây**, tức khoảng **18.000 tag sau 60 giây**.

Đây là số **tag chưa ghép**, không phải công thức tổng quát cho mọi loại hàng đợi: trong thực tế có thể có nhiều token trên mỗi tag, dữ liệu đến trễ hoặc token bị loại theo chính sách.

Những biện pháp thiết kế thường dùng:

- **Giới hạn số tag in-flight:** chỉ nhận thêm khi đủ năng lực xử lý, hoặc dùng hàng đợi có giới hạn trước join.
- **Backpressure:** dùng demand của downstream để giảm lượng phát; trong Reactive Streams, `Subscription.request(n)` là cơ chế yêu cầu lượng phần tử, nhưng operator join vẫn phải điều tiết số phần tử đang giữ.
- **Timeout/TTL:** đóng các tag thiếu kết quả sau hạn được xác định, ghi lỗi hoặc chuyển sang quy trình phục hồi thay vì giữ vĩnh viễn.
- **Bounded concurrency:** giới hạn số tác vụ gọi API đang chờ và thời gian chờ; bảo vệ dịch vụ phụ thuộc trước fan-out.
- **Phân vùng và phân tải:** đảm bảo worker đủ năng lực xử lý đồng thời nhưng tránh tạo hotspot cho một khóa.
- **Theo dõi độ trễ ghép:** đo tuổi token chờ, số tag đang mở, tỷ lệ unmatched, timeout, duplicate và tốc độ phát hoàn tất.

Một đánh đổi không thể bỏ qua: nếu nguồn tiếp tục phát nhanh hơn năng lực join trong thời gian dài, hệ thống phải **giảm tốc nhận, lưu bền, giảm tải hoặc tăng năng lực**; chỉ tăng buffer trong RAM không giải quyết vấn đề bền vững.

### 8.1. Rủi ro của tag có cardinality quá cao

Nhiều tag đang hoạt động đồng nghĩa với nhiều entry trạng thái. Đây là điều kiện bình thường nếu hàng nghìn request đồng thời, nhưng nó làm tăng nhu cầu bộ nhớ, quản lý TTL và khối lượng checkpoint. Không nên gắn **`runId` riêng biệt làm nhãn metric Prometheus** cho mọi request: số lượng chuỗi thời gian có thể bùng nổ. Nên xuất metric đã tổng hợp theo operator/loại lỗi/partition, còn ID cụ thể đưa vào log hoặc trace có thời hạn lưu phù hợp.

Nhãn cũng không nên chứa bí mật hoặc dữ liệu cá nhân thô khi không cần; ID ổn định, không nhạy cảm và có phạm vi rõ ràng sẽ dễ quản lý hơn.

## 9. Những lỗi thiết kế thường gặp

| Lỗi | Triệu chứng | Cách khắc phục |
| --- | --- | --- |
| Ghép theo thứ tự đến giữa hai nguồn | Sai cặp khi một nhánh chậm | Ghép theo tag đầy đủ hoặc quy tắc correlation rõ |
| Tag không chứa `iteration` | Trộn kết quả vòng `k` và `k+1` | Định danh vòng/epoch khi cần |
| Chỉ dùng `requestId` cho nhiều phần tử | Token cùng request đè lên nhau | Bổ sung `sequence`/`elementIndex`, hoặc cơ chế queue có ngữ nghĩa |
| Một nhánh làm mất hoặc đổi tag sai | Join chờ mãi | Truyền tag nhất quán, kiểm tra hợp đồng mỗi operator |
| Join đợi cả hai nhánh điều kiện | Không bao giờ đủ hai token | Dùng conditional merge hoặc tín hiệu điều khiển phù hợp |
| Không xử lý token thiếu | Tăng matching state vô hạn | Timeout/TTL, close signal, error path |
| Retry phát token trùng | Kết quả hoặc side effect trùng | Dedupe, epoch/version và sink idempotent |
| Chỉ dùng tag làm khóa partition mà không xét tải | Hotspot, worker quá tải | Chọn khóa phân vùng, giới hạn concurrency, cân bằng tải |
| Bỏ tag trước khi hoàn tất aggregation | Trộn dữ liệu khác lượt | Chỉ tái khóa/gom nhóm tại ranh giới có hợp đồng rõ |

### Phân biệt bốn câu hỏi khi thiết kế

1. **Nút nào nhận token?** Cấu trúc đồ thị và cổng đầu vào trả lời.
2. **Token thuộc lượt tính toán nào?** Tag hoặc khóa tương quan trả lời.
3. **Khi nào đủ dữ liệu để kích hoạt?** Ngữ nghĩa của `join`, `merge`, `window`, `reduce` hoặc `switch` trả lời.
4. **Khi nào dữ liệu chờ có thể được giải phóng?** Quy tắc hoàn tất, timeout, watermark/checkpoint và chính sách lỗi trả lời.

Nếu chỉ trả lời câu 2 mà bỏ qua câu 3 và 4, tagged dataflow vẫn có thể ghép sai hoặc rò rỉ bộ nhớ.

## 10. Bài thực hành

### Bài 1: ghép đúng token

Một nút `Join` cần token từ `LEFT` và `RIGHT` có cùng tag `(runId, iteration)`:

| Thứ tự đến | Cổng | Tag | Giá trị |
| ---: | --- | --- | ---: |
| 1 | LEFT | `(A,0)` | 2 |
| 2 | LEFT | `(B,0)` | 3 |
| 3 | RIGHT | `(B,0)` | 10 |
| 4 | RIGHT | `(A,1)` | 20 |
| 5 | RIGHT | `(A,0)` | 5 |

Giả sử join tính phép cộng `LEFT + RIGHT`. Hãy xác định kết quả được phát theo thứ tự đến và những token còn chờ sau sự kiện thứ 5. Nếu token `LEFT(A,1)` đến tiếp, kết quả mới sẽ là bao nhiêu?

### Bài 2: sửa thiết kế tag

Hệ thống chạy hai request `R-1`, `R-2`. Trong mỗi request có ba phần tử `itemIndex=0,1,2`, mỗi phần tử được xử lý qua hai nhánh và cần join kết quả.

1. Chỉ dùng `runId` có đủ không? Giải thích.
2. Đề xuất một tag cho từng phần tử.
3. Nếu mỗi request có hai vòng xử lý lại trên cùng phần tử, tag cần thêm gì?

### Bài 3: thiết kế bộ đệm

Nguồn phát 600 token/giây ở cổng `LEFT`. Cổng `RIGHT` chỉ cung cấp đủ dữ liệu cho 420 tag/giây. Giả sử mỗi tag chỉ cần một cặp, tốc độ ổn định và không mất token:

1. Sau 30 giây, lượng tag chưa ghép tăng khoảng bao nhiêu nếu không điều tiết?
2. Nếu cần giới hạn bộ nhớ, hãy nêu ít nhất ba biện pháp.
3. Khi một tag quá hạn mà chỉ có `LEFT`, ta nên xóa âm thầm hay thông báo lỗi/cơ chế bù trừ? Điều gì quyết định lựa chọn?

### Bài 4: nhận diện trường hợp không nên dùng join đủ hai cổng

Một nút lọc gửi đơn hợp lệ sang nhánh `APPROVE`, đơn không hợp lệ sang nhánh `REJECT`. Vì sao không thể dùng join bắt buộc có cả kết quả `APPROVE(tag)` và `REJECT(tag)`? Hãy đề xuất một operator đúng ngữ nghĩa hơn.

### Đáp án tham khảo

- **Bài 1:** Khi token thứ 3 đến, phát `(B,0,13)`. Token thứ 4 chưa ghép được vì thiếu `LEFT(A,1)`. Khi token thứ 5 đến, phát `(A,0,7)`. Sau đó còn `RIGHT(A,1)=20`; khi `LEFT(A,1)` đến, phát `(A,1, LEFT_VALUE + 20)` theo giá trị thực tế của token mới.
- **Bài 2:** `runId` không đủ vì ba phần tử của cùng request có thể chạy xen kẽ. Có thể dùng `(runId, itemIndex)`, ví dụ `(R-1,2)`; khi lặp lại, mở rộng thành `(runId, itemIndex, iteration)` để phân biệt các vòng.
- **Bài 3:** Tăng khoảng `(600 - 420) × 30 = 5.400` tag. Có thể dùng backpressure, giới hạn concurrent requests, timeout/TTL, tăng năng lực nhánh chậm hoặc lưu bền backlog. Cách xử lý quá hạn phụ thuộc cam kết mất dữ liệu, yêu cầu nghiệp vụ, SLA và cơ chế phát lại; không mặc định xóa âm thầm.
- **Bài 4:** Một request chỉ đi qua một trong hai nhánh, nên join cần đồng thời hai kết quả sẽ chờ token không xuất hiện. Dùng conditional merge/union có điều kiện hoặc tín hiệu báo nhánh được chọn.

## Tổng kết

**Tagged-token dataflow** cho phép nhiều lần tính toán dùng chung một đồ thị mà vẫn giữ đúng mối quan hệ giữa các kết quả. Mỗi token mang **giá trị và nhãn ngữ cảnh**; nút nhiều đầu vào dùng nhãn để ghép chính xác các kết quả có liên quan. Khi có vòng lặp, lời gọi lồng nhau hay luồng sự kiện, tag có thể cần thêm iteration, invocation hoặc sequence, cùng quy tắc chuyển tag và kết thúc trạng thái chờ. Tính đúng đắn còn phụ thuộc vào ngữ nghĩa của join/merge, xử lý dữ liệu thiếu hoặc trùng, lập lịch, backpressure và khôi phục khi phân tán. Những nguyên tắc này giúp triển khai pipeline bất đồng bộ bằng `CompletableFuture`, Reactive Streams hoặc runtime dataflow mà không nhầm lẫn các lượt xử lý đang xen kẽ.
