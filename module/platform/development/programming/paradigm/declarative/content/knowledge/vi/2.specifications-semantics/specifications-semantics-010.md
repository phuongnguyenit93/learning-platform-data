# Đặc tả điều kiện đúng khác với bảo đảm thuật toán sẽ kết thúc

Một đặc tả khai báo thường mô tả điều kiện mà kết quả phải thỏa mãn: một truy vấn phải trả về những dòng nào, một lời giải phải đáp ứng những ràng buộc nào, hoặc một dịch vụ phải đạt trạng thái nào. Tuy nhiên, mô tả được một kết quả hợp lệ không đồng nghĩa với việc engine chắc chắn tìm ra kết quả, và cũng không chứng minh rằng quá trình tính toán sẽ kết thúc.

Đây là hai câu hỏi khác nhau:

- **Tính đúng đắn:** nếu chương trình trả về kết quả, kết quả đó có thỏa đặc tả không?
- **Tính kết thúc:** với đầu vào và giả thiết đã nêu, chương trình có hoàn tất sau hữu hạn bước không?

Một chương trình có thể luôn trả lời đúng mỗi khi nó trả lời, nhưng vẫn chạy mãi trên một số đầu vào. Ngược lại, một chương trình có thể kết thúc rất nhanh nhưng trả về kết quả sai. Khi đánh giá chương trình khai báo, cần xác định riêng điều kiện đúng, khả năng tìm lời giải, tính kết thúc và chi phí thực thi.

## 1. Đặc tả kết quả và hành vi thực thi

Giả sử ta cần tìm một tuyến đường từ thành phố `A` đến thành phố `B`. Đặc tả có thể yêu cầu tuyến đường trả về phải:

- Bắt đầu tại `A` và kết thúc tại `B`.
- Chỉ đi qua các cạnh có trong mạng đường.
- Không vượt quá giới hạn chi phí đã cho.
- Có tổng độ dài nhỏ nhất trong các tuyến hợp lệ.

Các điều kiện này xác định thế nào là một kết quả hợp lệ và tốt nhất. Chúng chưa nói engine phải duyệt đồ thị theo chiều sâu hay chiều rộng, dùng hàng đợi ưu tiên hay thuật toán nào, và cũng chưa tự chứng minh rằng quá trình tìm kiếm sẽ kết thúc.

Đặc tả có thể được biểu diễn bằng SQL, quy tắc logic, mô hình ràng buộc hoặc DSL. Engine chịu trách nhiệm diễn giải biểu diễn đó. Để kết luận engine có hoàn thành hay không, ta còn cần biết miền dữ liệu, chiến lược tìm kiếm, cách xử lý chu trình, điều kiện dừng và các giả thiết về tài nguyên.

### 1.1. Bốn câu hỏi cần tách biệt

| Câu hỏi | Nội dung | Ví dụ |
| --- | --- | --- |
| Tồn tại | Có ít nhất một kết quả thỏa đặc tả không? | Có lịch phân công nào không trùng ca không? |
| Đúng đắn | Kết quả được trả về có thỏa các điều kiện không? | Lịch mà solver trả về có đáp ứng mọi ràng buộc không? |
| Kết thúc | Quá trình có dừng sau hữu hạn bước không? | Truy vấn đệ quy có ngừng sinh dòng mới không? |
| Hiệu năng | Quá trình kết thúc với thời gian và bộ nhớ chấp nhận được không? | Tìm lịch có hoàn tất trong thời hạn vận hành không? |

Các câu hỏi có liên quan nhưng không thay thế cho nhau. Bài toán có nghiệm không bảo đảm một chiến lược tìm kiếm cụ thể sẽ tìm thấy nghiệm đó. Thuật toán kết thúc không chứng minh kết quả đúng. Một thuật toán vừa đúng vừa kết thúc về mặt toán học vẫn có thể quá chậm hoặc hết bộ nhớ trong môi trường thật.

## 2. Tính đúng đắn từng phần và tính đúng đắn toàn phần

Trong lý thuyết chương trình, ta thường phân biệt *partial correctness* và *total correctness*.

Cho:

- `P`: điều kiện trước (*precondition*) mà đầu vào phải thỏa.
- `C`: chương trình hoặc phép tính cần xét.
- `Q`: điều kiện sau (*postcondition*) mô tả kết quả hợp lệ.

Bộ ba Hoare được viết:

```text
{P} C {Q}
```

### 2.1. Tính đúng đắn từng phần

Tính đúng đắn từng phần nói rằng: với mọi trạng thái đầu vào thỏa `P`, **nếu** `C` kết thúc bình thường thì trạng thái kết quả thỏa `Q`.

Điểm quan trọng nằm ở chữ “nếu”. Mệnh đề này không khẳng định `C` sẽ kết thúc. Một vòng lặp vô hạn không tạo ra phản ví dụ cho điều kiện sau theo cách hiểu của tính đúng đắn từng phần, vì không có trạng thái kết thúc để kiểm tra `Q`.

Ví dụ, giả sử chương trình chỉ trả về `n` khi `n` là số nguyên không âm. Nếu chương trình trả về, kết quả có thể luôn đúng theo đặc tả; nhưng một nhánh xử lý vẫn có thể lặp vô hạn với một số đầu vào.

### 2.2. Tính đúng đắn toàn phần

Tính đúng đắn toàn phần (*total correctness*) bao gồm cả hai yêu cầu:

1. Nếu đầu vào thỏa `P`, chương trình phải kết thúc.
2. Khi kết thúc, kết quả phải thỏa `Q`.

Vì vậy, chứng minh tính đúng đắn toàn phần cần chứng minh cả tính đúng đắn từng phần lẫn tính kết thúc trên miền đầu vào đã cam kết.

Ví dụ:

```text
Yêu cầu:
  P: n là số nguyên không âm
  C: while n > 0: n = n - 1
  Q: n = 0
```

Mỗi vòng lặp giảm `n` đi một đơn vị. Vì `n` bắt đầu là số nguyên không âm và không thể giảm mãi mà vẫn lớn hơn 0, vòng lặp kết thúc tại `n = 0`. Ta có thể chứng minh cả kết quả lẫn việc kết thúc.

Nếu bỏ điều kiện trước `n >= 0`, chương trình có thể không thỏa bảo đảm đã nêu. Chẳng hạn, với số âm, vòng lặp không chạy và kết quả không phải `0`. Một chứng minh luôn cần ghi rõ miền đầu vào mà nó áp dụng.

### 2.3. Bảng phân biệt

| Tính đúng đắn từng phần | Tính kết thúc | Kết luận |
| --- | --- | --- |
| Có | Có | Đúng đắn toàn phần trên miền đầu vào đã xét. |
| Có | Chưa chứng minh hoặc không | Kết quả đúng nếu chương trình kết thúc; có thể vẫn chạy vô hạn. |
| Không | Có | Chương trình dừng nhưng có thể trả kết quả sai. |
| Không | Không | Không có bảo đảm về kết quả hoặc việc hoàn tất. |

Trong thực tế, một hệ thống có thể chỉ yêu cầu tính đúng đắn từng phần cho một số thao tác dài hạn hoặc tiến trình chạy nền. Nhưng nếu API hứa trả lời trong một lần gọi, thời hạn và hành vi khi không thể hoàn tất cần được đặc tả rõ.

## 3. Vì sao đặc tả khai báo không tự bảo đảm kết thúc?

Đặc tả khai báo thường xác định tập kết quả được chấp nhận. Nó không nhất thiết xác định thứ tự mà engine khám phá các khả năng. Nếu miền tìm kiếm vô hạn, có chu trình hoặc chứa phép tính không bảo đảm tiến triển, engine có thể tiếp tục xử lý mà không tạo ra kết quả cuối cùng.

### 3.1. Miền tìm kiếm có thể vô hạn

Nếu biến có miền giá trị là tất cả số nguyên, có vô số ứng viên. Điều kiện `x > 100` mô tả một tập vô hạn các giá trị thỏa mãn. Một bộ giải có thể tìm được một giá trị rất nhanh nếu chiến lược phù hợp, nhưng không thể suy ra rằng mọi chiến lược đều sẽ tìm thấy nghiệm hoặc liệt kê hết tất cả nghiệm.

Nếu yêu cầu là liệt kê mọi nghiệm của một tập vô hạn, quá trình liệt kê không thể kết thúc sau hữu hạn bước. Muốn có kết quả hữu hạn, đặc tả cần giới hạn miền, giới hạn số nghiệm, hoặc định nghĩa một dạng kết quả hữu hạn khác.

### 3.2. Quy tắc đệ quy có thể sinh chu trình

Một quy tắc đệ quy có thể áp dụng lại chính nó mà không tiến gần đến điều kiện dừng. Ví dụ về quan hệ đường đi:

```prolog
reachable(X, Y) :- reachable(X, Z), edge(Z, Y).
reachable(X, Y) :- edge(X, Y).
```

Quy tắc đầu tiên mở rộng một quan hệ `reachable` bằng cách gọi lại `reachable`. Trong một engine Prolog dùng tìm kiếm theo chiều sâu và thứ tự mục tiêu như thường gặp, truy vấn có thể đi vào nhánh đệ quy trước khi thử quy tắc cơ sở. Nếu đồ thị có chu trình hoặc thứ tự tìm kiếm không thuận lợi, truy vấn có thể không trả lời dù quan hệ cần tìm có tồn tại.

Đây là ví dụ về sự khác nhau giữa ý nghĩa logic của quan hệ và hành vi của một chiến lược thực thi cụ thể. Một cách viết quy tắc tương đương về ý nghĩa có thể có hành vi tìm kiếm khác trong engine có thứ tự thực thi.

### 3.3. Điều kiện dừng có thể không bao giờ xuất hiện

Một phép tính có thể chờ một sự kiện, điều kiện dữ liệu hoặc phản hồi từ hệ thống bên ngoài. Nếu sự kiện không xảy ra, chương trình không kết thúc. Đặc tả cần phân biệt rõ chờ vô thời hạn, chờ đến hạn rồi timeout, và hủy khi điều kiện không còn đúng.

### 3.4. Engine có thể cần chứng minh không còn kết quả

Tìm được một nghiệm hợp lệ có thể dễ hơn chứng minh không tồn tại nghiệm nào khác hoặc không có nghiệm nào cả. Một số thuật toán phải khám phá hết miền tìm kiếm mới kết luận được rằng không có lời giải. Nếu miền vô hạn hoặc việc tìm kiếm không có chiến lược đầy đủ, kết luận này có thể không đến.

## 4. Cách lập luận về tính kết thúc

Muốn chứng minh một phép tính luôn kết thúc, cần chỉ ra vì sao nó không thể tiếp tục mãi. Có nhiều kỹ thuật tùy cấu trúc chương trình và miền dữ liệu.

### 4.1. Biến đo giảm trên một tập có thứ tự tốt

Một kỹ thuật phổ biến là xây dựng hàm xếp hạng (*ranking function*) hoặc biến thể (*loop variant*). Hàm này ánh xạ trạng thái chương trình vào tập số tự nhiên hoặc một tập có thứ tự tốt, rồi chứng minh rằng mỗi bước lặp đều làm giá trị giảm nghiêm ngặt.

Ví dụ:

```text
while remaining > 0:
    process_one_item()
    remaining = remaining - 1
```

Chọn biến thể `V = remaining`. Ta chứng minh:

- `V` luôn là số nguyên không âm khi vòng lặp còn chạy.
- Mỗi vòng lặp làm `V` giảm ít nhất một đơn vị.
- Không có chuỗi giảm vô hạn trong tập số nguyên không âm.

Do đó, vòng lặp phải dừng. Chỉ nói “biến giảm” là chưa đủ; cần chứng minh nó bị chặn dưới và giảm nghiêm ngặt trên mọi nhánh tiếp tục.

### 4.2. Đệ quy cấu trúc trên dữ liệu hữu hạn

Với đệ quy trên cây hoặc danh sách hữu hạn, có thể chứng minh mỗi lời gọi xử lý một cấu trúc nhỏ hơn. Ví dụ, hàm đếm phần tử của danh sách gọi lại trên phần đuôi ngắn hơn. Khi cấu trúc rỗng, quy tắc cơ sở được áp dụng.

Chứng minh cần xác định rõ rằng mỗi lời gọi đệ quy tiến đến trường hợp cơ sở và không tạo ra nhánh mới vô hạn. Nếu dữ liệu có chu trình hoặc cấu trúc được tạo lười, lập luận “dữ liệu nhỏ dần” có thể không còn đúng.

### 4.3. Miền hữu hạn và tìm kiếm hữu hạn

Nếu số biến hữu hạn, mỗi biến có miền hữu hạn, và thuật toán không lặp lại trạng thái vô hạn, việc duyệt hết các phép gán có thể kết thúc về mặt toán học. Tuy nhiên, số tổ hợp có thể tăng rất nhanh. Kết thúc trong lý thuyết không có nghĩa là hoàn tất trong thời hạn thực tế.

### 4.4. Phát hiện chu trình và ghi nhớ trạng thái

Trong duyệt đồ thị hoặc suy luận trạng thái, có thể lưu các nút đã thăm để tránh xử lý lại một trạng thái. Kỹ thuật này giúp ngăn một số vòng lặp do chu trình. Tuy nhiên, nó chỉ bảo đảm kết thúc khi không gian trạng thái hữu hạn và cách nhận diện trạng thái tương đương là đúng. Nếu mỗi vòng lặp tạo ra trạng thái mới vô hạn, tập đã thăm vẫn tiếp tục tăng.

### 4.5. Chặn tài nguyên và đặt giới hạn rõ ràng

Giới hạn số bước, độ sâu đệ quy, thời gian, bộ nhớ hoặc số kết quả có thể biến một thao tác không bảo đảm kết thúc thành thao tác có giới hạn vận hành. Nhưng timeout hoặc giới hạn bước không chứng minh rằng bài toán đã được giải xong. Kết quả khi chạm giới hạn cần có trạng thái riêng như `TIMEOUT`, `CANCELLED`, `INCOMPLETE` hoặc `UNKNOWN`, tùy API.

## 5. Tính kết thúc trong các hệ thống khai báo

Các hệ sinh thái khác nhau có cách biểu diễn và thực thi riêng. Cần đọc hợp đồng của từng engine để biết điều gì được bảo đảm.

### 5.1. SQL và truy vấn đệ quy

Với truy vấn quan hệ trên dữ liệu hữu hạn, các phép toán thông thường như lọc, chiếu, kết hợp và nhóm có đầu vào hữu hạn. Tuy vậy, một truy vấn có thể tốn thời gian lớn, bị chặn bởi khóa hoặc tài nguyên, hoặc gọi hàm do người dùng định nghĩa có hành vi không kết thúc.

Truy vấn đệ quy như recursive CTE cần được xem xét kỹ hơn. Nếu mỗi vòng sinh thêm dòng mới mãi mãi, truy vấn có thể không kết thúc. Ví dụ, truy vấn duyệt đồ thị cần có cách xử lý chu trình hoặc giới hạn độ sâu phù hợp. Dùng `UNION` để loại dòng trùng có thể giúp trong một số mô hình hữu hạn, nhưng không đủ nếu mỗi vòng tạo ra dòng khác nhau, chẳng hạn kèm độ sâu hoặc toàn bộ đường đi.

Ví dụ minh họa về giới hạn độ sâu:

```sql
WITH RECURSIVE walk(node, depth) AS (
    SELECT 'A', 0
    UNION ALL
    SELECT edge.target, walk.depth + 1
    FROM walk
    JOIN edge ON edge.source = walk.node
    WHERE walk.depth < 20
)
SELECT node, depth
FROM walk;
```

Điều kiện `depth < 20` giới hạn độ sâu sinh tiếp trong ví dụ. Nó không tự chứng minh rằng kết quả có ý nghĩa nghiệp vụ mong muốn, cũng không bảo đảm truy vấn chạy nhanh. Cú pháp recursive CTE và quy tắc giới hạn đệ quy khác nhau giữa các hệ quản trị; cần kiểm tra tài liệu của dialect đang dùng.

### 5.2. Java Stream và nguồn dữ liệu vô hạn

Java Stream có thể làm việc với nguồn hữu hạn hoặc vô hạn. Các thao tác trung gian thường được đánh giá lười; thao tác kết thúc quyết định khi nào pipeline được tiêu thụ.

```java
long firstPositive = Stream.iterate(0, n -> n + 1)
    .filter(n -> n > 0)
    .findFirst()
    .orElseThrow();
```

Nguồn `iterate` có thể sinh vô hạn phần tử, nhưng `findFirst` tìm được phần tử dương đầu tiên sau hữu hạn bước. Đây là ví dụ một thao tác kết thúc ngắn mạch (*short-circuit*) có thể hoàn tất trên nguồn vô hạn khi điều kiện được thỏa mãn sau hữu hạn phần tử.

Ngược lại:

```java
Stream.generate(() -> 1)
    .filter(n -> n < 0)
    .findFirst();
```

Nguồn này tạo ra vô hạn giá trị `1`, nên điều kiện không bao giờ đúng và pipeline tiếp tục tìm kiếm mà không có kết quả cuối cùng. Tương tự, các thao tác cần xem toàn bộ đầu vào như sắp xếp một nguồn vô hạn không thể tạo ra danh sách đã sắp xếp hoàn chỉnh.

Vì vậy, khi dùng Stream, cần xét nguồn có hữu hạn không, điều kiện dừng có thể đạt được không, thao tác kết thúc có ngắn mạch không và các phép toán trung gian có cần tiêu thụ toàn bộ nguồn không.

### 5.3. Logic, Prolog và Datalog

Ý nghĩa khai báo của một chương trình logic thường được mô tả bằng các sự kiện, quy tắc và quan hệ có thể suy ra. Nhưng cách engine tìm lời giải có thể phụ thuộc thứ tự quy tắc, thứ tự mục tiêu và chiến lược tìm kiếm.

Trong Prolog, tìm kiếm theo chiều sâu có thể đi mãi vào một nhánh đệ quy dù một nhánh khác chứa lời giải. Việc đổi thứ tự mục tiêu hoặc quy tắc có thể làm truy vấn kết thúc trong một số trường hợp, nhưng cần tránh coi mẹo sắp xếp là chứng minh tổng quát.

Với Datalog cơ bản, không có hàm sinh hằng mới và miền hằng hữu hạn, tập sự kiện có thể có là hữu hạn. Cơ chế tính điểm bất động (*fixed-point evaluation*) thêm các sự kiện suy ra cho đến khi không còn sự kiện mới; quá trình này kết thúc sau hữu hạn lần thêm. Bảo đảm đó dựa trên các giả thiết của Datalog hữu hạn. Khi thêm số học sinh giá trị mới, hàm tạo cấu trúc hoặc mở rộng ngôn ngữ, cần phân tích lại tính kết thúc.

### 5.4. Constraint solver và tối ưu hóa

Với bài toán thỏa mãn ràng buộc có miền hữu hạn, một solver đầy đủ có thể duyệt hoặc suy luận trên không gian hữu hạn để tìm nghiệm hay chứng minh không có nghiệm. Nhưng không gian tìm kiếm lớn có thể khiến thời gian giải vượt quá giới hạn thực tế.

Với miền vô hạn hoặc các ràng buộc biểu đạt bài toán khó hơn, tính quyết định và tính kết thúc phụ thuộc vào lớp bài toán cùng solver. Một solver tối ưu có thể tìm thấy nghiệm tốt rồi tiếp tục tìm cách chứng minh không có nghiệm tốt hơn. Nếu bị dừng do timeout, nghiệm tốt nhất hiện có không đồng nghĩa với tối ưu toàn cục đã được chứng minh.

Khi đọc kết quả solver, cần phân biệt các trạng thái như:

- `SAT` hoặc `FEASIBLE`: đã tìm thấy một nghiệm hợp lệ.
- `UNSAT` hoặc `INFEASIBLE`: đã chứng minh không có nghiệm trong mô hình đã xét.
- `OPTIMAL`: đã chứng minh nghiệm đạt mục tiêu tối ưu theo tiêu chí được nêu.
- `UNKNOWN`, timeout hoặc giới hạn tài nguyên: chưa có kết luận đầy đủ.

Tên trạng thái cụ thể phụ thuộc thư viện. Ý nghĩa quan trọng là không gộp “chưa tìm thấy nghiệm” với “đã chứng minh không có nghiệm”.

### 5.5. Desired state và vòng lặp đối chiếu

Một bộ điều khiển desired state thường chạy liên tục: quan sát trạng thái thực tế, so sánh với trạng thái mong muốn, thực hiện thay đổi rồi quan sát lại. Khi đạt trạng thái đích, bộ điều khiển vẫn có thể tiếp tục chạy để phát hiện sai lệch mới.

Do đó, cần phân biệt **vòng lặp điều khiển kết thúc** với **hệ thống hội tụ về trạng thái mong muốn**. Controller có thể không bao giờ kết thúc theo thiết kế, trong khi tài nguyên đã đạt trạng thái yêu cầu. Ngược lại, vòng lặp có thể chạy mãi mà không hội tụ nếu thiếu tài nguyên, quyền truy cập sai, cấu hình mâu thuẫn hoặc một thành phần liên tục làm thay đổi trạng thái.

Một đặc tả vận hành tốt có thể nêu:

- Điều kiện nào được xem là đã hội tụ.
- Những giả thiết môi trường nào cần đúng, chẳng hạn đủ tài nguyên và API sẵn sàng.
- Controller thử lại với chiến lược nào và khi nào chuyển sang trạng thái lỗi.
- Hệ thống có phát cảnh báo, ghi nhận nguyên nhân hoặc yêu cầu can thiệp khi không thể hội tụ không.

Không nên dùng việc tiến trình controller còn chạy làm bằng chứng rằng trạng thái đích chưa đạt, cũng không nên coi một lần áp dụng cấu hình thành công là bằng chứng mọi tài nguyên đã sẵn sàng.

## 6. Tính sống và tiến triển trong đặc tả

Điều kiện đúng thường là một thuộc tính an toàn (*safety*): một điều xấu không được xảy ra, chẳng hạn số lượng tồn kho không âm hoặc hai ca làm không trùng nhau. Tính kết thúc và tiến triển thường liên quan đến thuộc tính sống (*liveness*): một điều tốt cuối cùng phải xảy ra, chẳng hạn yêu cầu được xử lý hoặc dịch vụ cuối cùng đạt trạng thái sẵn sàng.

Ví dụ về cách diễn đạt yêu cầu sống:

```text
Nếu một yêu cầu được chấp nhận,
thì cuối cùng yêu cầu phải được xử lý thành công
hoặc được trả về một trạng thái lỗi có thể quan sát.
```

Mệnh đề “cuối cùng” là yêu cầu theo thời gian. Nó không chỉ mô tả trạng thái của một kết quả riêng lẻ. Để bảo đảm nó, hệ thống có thể cần giả thiết về tính công bằng (*fairness*), khả năng truy cập tài nguyên, dịch vụ phụ thuộc và chính sách thử lại.

Ví dụ, một hàng đợi có thể bảo đảm không mất thông điệp nhưng vẫn để một thông điệp chờ mãi nếu bộ lập lịch không bao giờ chọn nó. Muốn bảo đảm tiến triển, cần thêm giả thiết rằng mọi thông điệp đủ điều kiện cuối cùng sẽ được xử lý hoặc bị chuyển sang trạng thái lỗi theo hạn định.

## 7. Timeout, hủy và kết quả chưa hoàn tất

Trong hệ thống thực tế, không phải phép tính nào cũng có thể được chứng minh là kết thúc trong thời gian dự kiến. API cần định nghĩa hành vi khi chạm giới hạn.

Các lựa chọn thường gặp:

- **Timeout:** dừng chờ hoặc yêu cầu engine ngừng tính sau một khoảng thời gian.
- **Cancellation:** cho phép người gọi hủy phép tính đang chạy; engine cần xác định điểm có thể hủy và cách giải phóng tài nguyên.
- **Giới hạn độ sâu hoặc số bước:** ngăn tìm kiếm mở rộng quá mức.
- **Kết quả từng phần:** trả về những kết quả đã tìm được cùng trạng thái cho biết kết quả còn thiếu.
- **Trạng thái chưa xác định:** báo rằng engine chưa thể kết luận có nghiệm, không có nghiệm hay đã tối ưu.

Timeout là giới hạn vận hành, không phải chứng minh thuật toán vốn dĩ không kết thúc. Ngược lại, không gặp timeout trong một lần chạy cũng không chứng minh rằng mọi đầu vào đều kết thúc. Khi trả kết quả từng phần, API cần nói rõ người gọi có được xem kết quả đó là hoàn chỉnh hay không.

## 8. Kiểm thử tính đúng đắn và tính kết thúc

Hai mục tiêu cần chiến lược kiểm tra khác nhau.

### 8.1. Kiểm tra điều kiện đúng

- Đưa vào các trường hợp đại diện và xác nhận đầu ra thỏa điều kiện sau.
- Kiểm tra bất biến trên mọi kết quả, chẳng hạn lịch không có ca trùng hoặc mọi dòng truy vấn đều đáp ứng bộ lọc.
- Kiểm tra trường hợp không có nghiệm, nhiều nghiệm và dữ liệu biên.
- So sánh hai cách biểu diễn được cho là tương đương trên nhiều bộ dữ liệu.

### 8.2. Kiểm tra khả năng kết thúc

- Tìm đầu vào có thể tạo chu trình, đệ quy sâu hoặc miền tìm kiếm lớn.
- Kiểm tra nhánh điều kiện dừng có thể đạt được hay không.
- Đặt timeout trong kiểm thử tích hợp để phát hiện trường hợp treo; xem timeout là tín hiệu cần điều tra, không phải chứng minh hình thức.
- Kiểm tra bộ đếm bước, độ sâu, bộ nhớ và khả năng hủy.
- Với vòng lặp hoặc đệ quy quan trọng, lập luận về biến thể giảm hoặc cấu trúc dữ liệu hữu hạn.

### 8.3. Kiểm tra tiến triển của hệ thống dài hạn

Với worker, hàng đợi và controller, theo dõi tuổi của công việc đang chờ, số lần thử lại, trạng thái cuối, thời gian hội tụ và nguyên nhân thất bại. Một hệ thống có thể duy trì bất biến an toàn nhưng vẫn không xử lý được yêu cầu mới; cần đo cả tính sống.

Kiểm thử hữu hạn chỉ quan sát một số lần chạy. Muốn có bảo đảm mạnh hơn, cần chứng minh trên mô hình hoặc dùng công cụ kiểm tra mô hình phù hợp với hệ thống. Những kỹ thuật này không thay thế việc đo hiệu năng và kiểm tra dưới tải thật.

## 9. Quy trình đánh giá một đặc tả khai báo

Khi đọc một truy vấn, pipeline, chương trình logic, mô hình constraint hoặc cấu hình, hãy lần lượt hỏi:

1. **Điều kiện trước là gì?** Đầu vào nào được bảo đảm và miền giá trị có hữu hạn không?
2. **Kết quả hợp lệ là gì?** Điều kiện sau, bất biến và mục tiêu tối ưu được diễn đạt thế nào?
3. **Có nghiệm hay không?** Đặc tả có thể vô nghiệm, có nhiều nghiệm hoặc có vô hạn nghiệm không?
4. **Engine tìm kiếm ra sao?** Nó dùng đánh giá lười, tìm kiếm theo chiều sâu, tính điểm bất động, duyệt hữu hạn hay vòng lặp đối chiếu?
5. **Điều kiện dừng ở đâu?** Có trường hợp cơ sở, giới hạn độ sâu, điều kiện ngắn mạch hoặc trạng thái hội tụ không?
6. **Có chứng minh kết thúc không?** Có thể xây dựng biến thể giảm, chứng minh miền hữu hạn hoặc chỉ có timeout thực nghiệm?
7. **Nếu không hoàn tất thì sao?** API trả `UNKNOWN`, timeout, kết quả từng phần, lỗi hay tiếp tục thử lại?
8. **Bảo đảm tiến triển phụ thuộc điều gì?** Có cần công bằng, tài nguyên, quyền truy cập hoặc dịch vụ bên ngoài không?

## 10. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Đặc tả nêu kết quả đúng thì chương trình chắc chắn kết thúc. | Điều kiện kết quả và tính kết thúc là hai nghĩa vụ riêng. |
| Không có kết quả nghĩa là bài toán vô nghiệm. | Engine có thể chưa tìm thấy nghiệm, bị timeout hoặc chưa chứng minh được tính vô nghiệm. |
| Có nghiệm thì solver chắc chắn tìm được. | Khả năng tìm thấy phụ thuộc miền tìm kiếm, chiến lược, tính đầy đủ và giả thiết kết thúc. |
| Vòng lặp chạy mãi luôn là lỗi. | Controller desired state có thể được thiết kế chạy liên tục; điều cần bảo đảm là trạng thái hội tụ và tiến triển. |
| Timeout chứng minh thuật toán không kết thúc. | Timeout chỉ cho biết lần chạy vượt giới hạn đã đặt trong môi trường đó. |
| Dùng miền hữu hạn là chắc chắn chạy nhanh. | Miền hữu hạn có thể rất lớn; kết thúc về lý thuyết không đồng nghĩa hiệu năng chấp nhận được. |
| Tìm được một nghiệm nghĩa là đã tìm được nghiệm tối ưu. | Nghiệm khả thi và chứng minh tối ưu là hai trạng thái khác nhau. |

## Kết luận

Đặc tả điều kiện đúng xác định kết quả nào được chấp nhận. Bảo đảm kết thúc xác định phép tính có hoàn tất trên miền đầu vào đã cam kết hay không. Tính đúng đắn từng phần chỉ ràng buộc kết quả nếu chương trình dừng; tính đúng đắn toàn phần còn yêu cầu chứng minh chương trình dừng.

Trong SQL đệ quy, Java Stream trên nguồn vô hạn, tìm kiếm logic, constraint solver và controller desired state, việc kết thúc phụ thuộc vào miền dữ liệu, chiến lược engine, điều kiện dừng và môi trường. Vì vậy, một đặc tả tốt cần nói rõ kết quả hợp lệ, giả thiết đầu vào, yêu cầu tiến triển, giới hạn tài nguyên và cách biểu đạt trạng thái chưa hoàn tất. Chỉ khi tách các nghĩa vụ này, ta mới đánh giá đúng một chương trình vừa về ngữ nghĩa vừa về hành vi vận hành.
