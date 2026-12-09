# Ngữ nghĩa mô tả kết quả và cơ chế thao tác để tạo kết quả

Trong **Declarative Programming (lập trình khai báo)**, người viết nêu điều kiện, quy tắc hoặc trạng thái cần đạt. Để hiểu một đặc tả có ý nghĩa gì, ta cần xem xét **ngữ nghĩa (semantics)** của nó: kết quả nào được xem là đúng, các phép toán trong đặc tả có nghĩa gì và những hành vi nào được phép quan sát trong lúc thực thi.

Ngữ nghĩa có thể được nhìn từ hai góc độ liên quan với nhau. Góc độ thứ nhất mô tả **ý nghĩa theo kết quả**: với dữ liệu đầu vào, chương trình xác định kết quả nào thỏa yêu cầu. Góc độ thứ hai mô tả **ý nghĩa thao tác**: các biểu thức và phép toán được đánh giá như thế nào, hoặc hệ thống chuyển từ trạng thái này sang trạng thái khác ra sao. Trong lập trình khai báo, đặc tả thường nhấn mạnh kết quả và các ràng buộc; engine chịu trách nhiệm chọn cơ chế thực thi phù hợp, miễn là vẫn bảo toàn những hành vi mà ngữ nghĩa cam kết.

Điểm phân biệt này giúp ta hiểu vì sao cùng một truy vấn SQL có thể được chạy bằng các kế hoạch khác nhau, vì sao pipeline Java Stream có thể được đánh giá lười hoặc song song, vì sao bộ giải ràng buộc có thể tìm nhiều nghiệm, và vì sao controller trong hệ thống desired state phải liên tục điều chỉnh trạng thái thực tế để tiến gần trạng thái mong muốn.

```mermaid
flowchart TD
    S[Đặc tả khai báo] --> M[Ngữ nghĩa của đặc tả]
    D[Dữ liệu đầu vào] --> M
    M --> R[Điều kiện / tập kết quả hợp lệ]
    M --> O[Quy tắc ý nghĩa của các phép toán]
    O --> E[Engine chọn cơ chế thực thi]
    E --> T[Quá trình thao tác / chuyển trạng thái]
    T --> A[Kết quả quan sát được]
    A --> V[Đối chiếu với ngữ nghĩa]
    R --> V
```

## 1. Ngữ nghĩa là gì?

**Cú pháp (syntax)** quy định cách viết một chương trình hợp lệ. **Ngữ nghĩa (semantics)** giải thích chương trình hợp lệ đó có nghĩa gì. Hai truy vấn có cú pháp khác nhau có thể có cùng ngữ nghĩa; ngược lại, một thay đổi nhỏ trong biểu thức có thể làm thay đổi tập kết quả hoặc hành vi được quan sát.

Ví dụ, trong SQL:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID';
```

Cú pháp cho biết câu lệnh gồm `SELECT`, `FROM` và `WHERE`. Ngữ nghĩa giải thích rằng hệ thống lấy giá trị `customer_id` từ những dòng trong `orders` mà điều kiện `status = 'PAID'` được đánh giá là đúng. Nó còn liên quan đến cách SQL xử lý giá trị `NULL`, dòng trùng và thứ tự kết quả.

Ngữ nghĩa không chỉ là mô tả bằng lời về mục đích của chương trình. Nó phải đủ chính xác để xác định điều gì được chấp nhận và điều gì vi phạm yêu cầu. Nếu đặc tả nói “lấy các đơn đã thanh toán”, ta cần biết trạng thái nào biểu thị đã thanh toán, dữ liệu thiếu được xử lý ra sao và có cần loại bản ghi trùng hay không.

Trong một ngôn ngữ khai báo, đặc tả có thể xác định một kết quả duy nhất, một tập kết quả hợp lệ hoặc một trạng thái đích. Vì thế, không nên mặc định rằng mỗi đặc tả luôn tương ứng với đúng một đầu ra cố định.

## 2. Ngữ nghĩa theo kết quả: xác định điều gì được xem là đúng

Một cách mô tả ngữ nghĩa là xem đặc tả như một quan hệ giữa đầu vào và kết quả. Gọi `S` là đặc tả, `D` là dữ liệu đầu vào và `R` là kết quả. Ta có thể biểu diễn ý nghĩa của đặc tả bằng tập các kết quả được chấp nhận:

Trong lý thuyết ngôn ngữ, cách nhìn này gần với **ngữ nghĩa biểu thị (denotational semantics)**: gán cho một biểu thức một giá trị, một quan hệ hoặc một tập nghiệm để mô tả ý nghĩa của nó.

\[
\llbracket S \rrbracket(D) = \{R \mid P_S(D, R)\}
\]

Trong đó `P_S(D, R)` là điều kiện cho biết kết quả `R` có thỏa đặc tả `S` trên dữ liệu `D` hay không. Ký hiệu hai ngoặc vuông biểu thị “ý nghĩa” của biểu thức hoặc chương trình.

Ví dụ, đặc tả “tìm hai số nguyên dương có tổng bằng 10” có thể được biểu diễn bằng:

\[
P(x,y) \equiv x > 0 \land y > 0 \land x+y=10
\]

Kết quả hợp lệ là mọi cặp `(x, y)` thỏa điều kiện. Nếu miền giá trị là số nguyên, các cặp như `(1,9)`, `(2,8)` và `(5,5)` đều hợp lệ. Bộ giải có thể trả về một nghiệm, nhiều nghiệm hoặc xác nhận rằng không có nghiệm, tùy yêu cầu truy vấn và khả năng của công cụ.

Đặc tả theo kết quả thường có ba dạng:

- **Giá trị hoặc tập dữ liệu:** truy vấn trả về các dòng, một con số tổng hợp hoặc một collection.
- **Tập nghiệm hoặc kết luận:** hệ logic suy ra các sự kiện đúng, còn bộ giải tìm các giá trị thỏa ràng buộc.
- **Trạng thái đích:** cấu hình mô tả trạng thái hệ thống cần đạt, chẳng hạn số bản sao, phiên bản hoặc chính sách truy cập.

Một đặc tả cũng có thể không quy định một số thuộc tính của kết quả. Chẳng hạn, nếu thứ tự dòng không được nêu, nhiều thứ tự có thể đều hợp lệ. Nếu có nhiều nghiệm, bất kỳ nghiệm nào thỏa ràng buộc đều có thể đúng, trừ khi đặc tả thêm tiêu chí chọn nghiệm hoặc tối ưu.

## 3. Ngữ nghĩa thao tác: ý nghĩa của phép toán và quá trình đánh giá

Ngữ nghĩa theo kết quả cho biết điều gì được chấp nhận. **Ngữ nghĩa thao tác (operational semantics)** giải thích chương trình được đánh giá bằng những quy tắc chuyển đổi nào. Nó có thể mô tả cách một biểu thức được tính, cách một luật được áp dụng, hoặc cách trạng thái hệ thống thay đổi qua từng bước.

Ví dụ, với biểu thức `filter(p)` trong Java Stream, ý nghĩa của phép toán là giữ lại phần tử mà hàm điều kiện `p` trả về `true`. Với `map(f)`, mỗi phần tử được biến đổi bằng hàm `f`. Những quy tắc này định nghĩa hành vi của các phép toán trong pipeline. Tuy nhiên, chúng không bắt buộc runtime phải dùng một cấu trúc vòng lặp cụ thể hay lưu mọi collection trung gian.

Ta cần phân biệt hai lớp:

1. **Quy tắc thao tác ở mức ngôn ngữ hoặc API:** định nghĩa một phép toán có ý nghĩa gì, khi nào biểu thức được đánh giá, điều kiện dừng và hành vi nào có thể quan sát.
2. **Cơ chế thực thi vật lý của engine:** cách engine tổ chức bộ nhớ, chọn chỉ mục, phân chia công việc, lập lịch, truyền dữ liệu hoặc gọi thao tác hệ thống.

Hai lớp này có quan hệ nhưng không đồng nhất. Ngữ nghĩa của `GROUP BY` xác định ý nghĩa của việc gom dòng theo khóa. Engine có thể dùng hash aggregation hoặc sort-based aggregation. Miễn là kết quả và hành vi quan sát được phù hợp với ngữ nghĩa SQL, hai kế hoạch đều có thể là cách thực thi hợp lệ.

Vì vậy, câu “ngữ nghĩa mô tả cơ chế thao tác để tạo kết quả” cần được hiểu chính xác: ngữ nghĩa định nghĩa ý nghĩa và các quy tắc cho phép đánh giá đặc tả; nó có thể mô tả các bước trừu tượng hoặc chuyển trạng thái. Còn chi tiết kế hoạch vật lý thường do engine quyết định, trừ khi ngôn ngữ hoặc đặc tả có quy định cụ thể về thứ tự hay cách thực hiện.

## 4. Quan hệ giữa kết quả và cơ chế thực thi

Một engine được xem là thực thi đúng khi kết quả và các hành vi có thể quan sát của nó phù hợp với ngữ nghĩa đã công bố. Có thể hình dung mối quan hệ như sau:

```text
Đặc tả + dữ liệu
       |
       v
Ngữ nghĩa: điều kiện đúng, kết quả hợp lệ, hành vi được bảo đảm
       |
       v
Engine: lập kế hoạch và chọn cách thực thi
       |
       v
Quá trình chạy: đọc, tính toán, suy luận hoặc thay đổi trạng thái
       |
       v
Kết quả quan sát được
       |
       v
Kiểm tra: có thỏa ngữ nghĩa và yêu cầu hay không?
```

Nếu có nhiều kế hoạch thực thi cùng bảo toàn ngữ nghĩa, engine có thể chọn kế hoạch có chi phí thấp hơn theo dữ liệu và tài nguyên hiện có. Đây là cơ sở của tối ưu hóa truy vấn, đánh giá pipeline và nhiều kỹ thuật tìm kiếm trong bộ giải.

Tuy nhiên, engine chỉ được tự do thay đổi cách thực hiện trong phạm vi những gì ngữ nghĩa cho phép. Nếu thứ tự có ý nghĩa, engine phải bảo toàn thứ tự đó. Nếu thao tác có tác dụng phụ, việc đổi thứ tự có thể làm thay đổi hành vi. Nếu chương trình phụ thuộc thời gian hoặc trạng thái bên ngoài, một tối ưu hóa hợp lệ với biểu thức thuần có thể không còn hợp lệ.

## 5. Ví dụ SQL: cùng ý nghĩa, nhiều kế hoạch truy vấn

Giả sử cần tìm các đơn đã thanh toán có giá trị lớn hơn một triệu:

```sql
SELECT order_id, customer_id, total_amount
FROM orders
WHERE status = 'PAID'
  AND total_amount > 1000000;
```

Ngữ nghĩa theo kết quả là lấy các dòng thỏa đồng thời hai điều kiện. Với mỗi dòng, biểu thức `WHERE` được đánh giá theo logic ba giá trị của SQL: `TRUE`, `FALSE` hoặc `UNKNOWN`. Chỉ những dòng có điều kiện cuối cùng là `TRUE` được giữ lại. Nếu `status` hoặc `total_amount` là `NULL`, phép so sánh có thể cho kết quả `UNKNOWN`, và dòng đó không vượt qua điều kiện `WHERE`.

Hệ quản trị cơ sở dữ liệu có thể chọn nhiều cơ chế:

- Quét toàn bộ bảng rồi kiểm tra điều kiện trên từng dòng.
- Dùng chỉ mục trên `status` hoặc `total_amount` để thu hẹp vùng dữ liệu cần đọc.
- Kết hợp nhiều chỉ mục nếu hệ quản trị và cấu trúc dữ liệu hỗ trợ.
- Đẩy điều kiện xuống gần nguồn dữ liệu hơn trong một kế hoạch có nhiều phép nối hoặc truy vấn con.

Các lựa chọn này là kế hoạch vật lý. Chúng có thể khác nhau theo kích thước bảng, độ chọn lọc của điều kiện, thống kê và chỉ mục. Nếu kết quả quan sát được tuân theo ngữ nghĩa truy vấn, người viết SQL không cần biết engine đã chọn kế hoạch nào để hiểu yêu cầu dữ liệu.

Một số chi tiết vẫn thuộc ngữ nghĩa và không thể tùy tiện bỏ qua:

- SQL thường xử lý kết quả theo ngữ nghĩa đa tập (bag), nên các dòng trùng có thể được giữ lại; `DISTINCT` thay đổi điều đó.
- Không có `ORDER BY` thì thứ tự dòng không được bảo đảm.
- `NULL` không giống một giá trị thông thường và phép so sánh với `NULL` không đơn giản trả về `TRUE` hoặc `FALSE`.
- Các thao tác ghi, mức cô lập giao dịch và khả năng nhìn thấy dữ liệu đồng thời có thể ảnh hưởng hành vi quan sát.

## 6. Ví dụ Java Stream: ý nghĩa pipeline và cách đánh giá

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .distinct()
    .sorted()
    .toList();
```

Ngữ nghĩa của pipeline này là lấy tên của người dùng đang hoạt động, loại tên trùng và sắp xếp kết quả. Các phép toán có ý nghĩa riêng:

- `filter`: giữ phần tử thỏa điều kiện.
- `map`: chuyển mỗi phần tử thành giá trị khác.
- `distinct`: loại bỏ phần tử trùng theo quy tắc bằng nhau của phần tử.
- `sorted`: sắp xếp theo thứ tự được xác định bởi comparator hoặc thứ tự tự nhiên.
- `toList`: thực hiện thao tác kết thúc và thu kết quả thành danh sách.

Các thao tác trung gian được đánh giá lười. Khi chưa có thao tác kết thúc, pipeline chưa cần duyệt nguồn. Runtime có thể phối hợp các bước trong một lần duyệt thay vì tạo danh sách trung gian sau từng phép toán. Nếu dùng `parallelStream()`, engine có thể chia công việc thành nhiều phần và kết hợp kết quả, nhưng chỉ khi các điều kiện về thứ tự, hàm xử lý và thao tác kết thúc cho phép.

Ngữ nghĩa của pipeline cũng đặt ra giới hạn cho tối ưu. Một hàm ánh xạ thuần có thể dễ dàng được tính độc lập trên từng phần tử. Một hàm cập nhật biến bên ngoài hoặc gọi dịch vụ có tác dụng phụ khiến việc đổi thứ tự hay chạy song song có thể thay đổi kết quả. Vì thế, cần hiểu cả ý nghĩa của phép toán lẫn hợp đồng về trạng thái và thứ tự khi thiết kế pipeline.

## 7. Ví dụ logic và constraint: kết quả có thể là nhiều nghiệm

Xét hệ ràng buộc:

\[
x + y = 10, \quad x > 0, \quad y > 0, \quad x,y \in \mathbb{Z}
\]

Ngữ nghĩa của đặc tả là tập các cặp số nguyên dương thỏa tất cả điều kiện. Nếu không thêm mục tiêu tối ưu hoặc quy tắc chọn nghiệm, đặc tả không nói rằng phải chọn `(5,5)` thay vì `(2,8)`.

Bộ giải có thể sử dụng lan truyền ràng buộc, tìm kiếm quay lui, phân nhánh hoặc kết hợp nhiều kỹ thuật. Những kỹ thuật đó là cơ chế tìm nghiệm. Một bộ giải đúng phải chỉ trả về nghiệm thỏa điều kiện; nếu tuyên bố bài toán vô nghiệm hoặc đã tìm đủ mọi nghiệm, nó còn phải đáp ứng bảo đảm tương ứng về tính đầy đủ.

Trong lập trình logic, các sự kiện và luật xác định những kết luận có thể suy ra. Ví dụ:

```prolog
reachable(X, Y) :- edge(X, Y).
reachable(X, Y) :- edge(X, Z), reachable(Z, Y).
```

Ý nghĩa của các luật là quan hệ `reachable` đúng khi có cạnh trực tiếp hoặc có một đường đi qua nút trung gian. Engine có thể dùng chiến lược tìm kiếm và thứ tự áp dụng luật cụ thể. Chiến lược đó ảnh hưởng đến hiệu năng và thứ tự tìm thấy câu trả lời; với một số hệ logic, nó còn ảnh hưởng khả năng kết thúc. Vì vậy, cần phân biệt ý nghĩa logic của chương trình với hành vi vận hành của một implementation cụ thể.

## 8. Ví dụ desired state: ngữ nghĩa của trạng thái đích và vòng điều chỉnh

Một cấu hình có thể yêu cầu dịch vụ duy trì ba bản sao:

```yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: api
          image: example/api:2.0
```

Ngữ nghĩa ở mức khai báo là trạng thái đích cần được duy trì: dịch vụ có ba bản sao theo mẫu cấu hình đã nêu. Trạng thái hiện tại của cụm là dữ liệu mà controller quan sát. Controller so sánh trạng thái hiện tại với trạng thái mong muốn, rồi thực hiện thao tác tạo, xóa hoặc cập nhật tài nguyên để giảm chênh lệch.

Quá trình này có tính lặp. Một lần áp dụng cấu hình không nhất thiết làm trạng thái đích xuất hiện ngay lập tức. Controller có thể cần nhiều vòng điều chỉnh; tài nguyên có thể chưa sẵn sàng, thao tác có thể thất bại hoặc một tác nhân khác có thể thay đổi trạng thái hiện tại. Vì vậy, ngữ nghĩa vận hành của hệ thống cần được hiểu cùng các khái niệm như:

- **Hội tụ (convergence):** trạng thái thực tế tiến đến trạng thái thỏa đặc tả khi các điều kiện cần thiết được đáp ứng.
- **Tính lặp an toàn (idempotency):** việc áp dụng lại cùng yêu cầu không tạo ra thay đổi ngoài ý muốn sau khi hệ thống đã đạt trạng thái đích.
- **Tính sẵn sàng và thời gian:** tài nguyên được yêu cầu có thể tồn tại nhưng chưa sẵn sàng phục vụ.
- **Tác dụng phụ:** tạo, xóa, khởi động lại hoặc thay đổi tài nguyên là các hành động có ảnh hưởng bên ngoài.

Trong trường hợp này, kết quả đúng không chỉ là một cấu trúc YAML hợp lệ. Ta cần quan sát trạng thái của hệ thống và xác định tiêu chí nào chứng minh trạng thái đích đã được đạt.

## 9. Khi nào engine được phép tối ưu hoặc thay đổi thứ tự?

Engine có thể tối ưu khi phép biến đổi giữ nguyên ngữ nghĩa mà người dùng có quyền quan sát. Một số nguyên tắc quan trọng:

| Tình huống | Khả năng thay đổi cách thực thi |
|---|---|
| Biểu thức thuần, không phụ thuộc trạng thái bên ngoài | Thường có nhiều cơ hội đổi thứ tự, kết hợp hoặc tính song song. |
| Phép lọc và phép chiếu trong truy vấn quan hệ | Có thể được đẩy xuống hoặc sắp xếp lại nếu điều kiện tương đương và quy tắc `NULL`, kiểu dữ liệu, lỗi vẫn được bảo toàn. |
| Kết quả có yêu cầu thứ tự rõ ràng | Engine phải bảo toàn thứ tự đã cam kết, dù vẫn có thể tối ưu nội bộ. |
| Hàm có tác dụng phụ hoặc đọc trạng thái thay đổi | Đổi thứ tự, bỏ lần gọi hoặc chạy song song có thể làm thay đổi hành vi; cần tuân thủ hợp đồng của API. |
| Bộ giải trả một nghiệm bất kỳ | Có thể thay đổi chiến lược tìm kiếm nếu nghiệm trả về vẫn hợp lệ và không có yêu cầu chọn nghiệm cụ thể. |
| Bộ điều khiển trạng thái mong muốn | Có thể chia nhỏ hoặc thử lại thao tác, nhưng phải duy trì các bất biến và bảo đảm hội tụ đã công bố. |

Không phải mọi thay đổi cho kết quả giống nhau trên một ví dụ đều là tối ưu hóa đúng. Cần xem xét mọi đầu vào hợp lệ, trường hợp biên, lỗi, thứ tự, giao dịch và tác dụng phụ. Hai cách thực thi có thể cho cùng dữ liệu ở trường hợp thông thường nhưng khác nhau khi có `NULL`, lỗi chuyển kiểu, bản ghi trùng hoặc trạng thái đồng thời.

## 10. Kiểm thử ngữ nghĩa thay vì chỉ kiểm tra chương trình có chạy

Để xác minh một đặc tả và engine, cần kiểm tra cả kết quả lẫn hành vi có ý nghĩa:

1. **Kiểm thử theo ví dụ:** tạo đầu vào nhỏ và xác định trước kết quả hợp lệ. Bao gồm dữ liệu rỗng, bản ghi trùng, giá trị thiếu và giá trị đúng ngưỡng.
2. **Kiểm thử thuộc tính:** kiểm tra bất biến phải luôn đúng, chẳng hạn mọi dòng trả về đều có `status = 'PAID'`, hoặc mọi nghiệm đều thỏa các ràng buộc.
3. **Kiểm thử nhiều cách thực thi:** nếu có thể chạy cùng đặc tả trên nhiều engine hoặc kế hoạch, so sánh kết quả theo đúng quy tắc ngữ nghĩa, kể cả cách xử lý thứ tự và dòng trùng.
4. **Kiểm thử trường hợp không có kết quả:** xác nhận engine phân biệt đúng giữa tập kết quả rỗng, không tìm thấy nghiệm, lỗi thực thi và trạng thái chưa hội tụ.
5. **Kiểm thử tác dụng phụ:** theo dõi thao tác ghi, gọi mạng, tạo/xóa tài nguyên và hành vi khi thử lại.
6. **Đo hiệu năng riêng với tính đúng:** dùng dữ liệu đại diện để đo thời gian, bộ nhớ, số lần truy cập và chi phí tài nguyên. Một kế hoạch nhanh chỉ có giá trị khi vẫn giữ đúng ngữ nghĩa.

Với SQL, có thể so sánh kết quả của các kế hoạch hoặc truy vấn tương đương trên dữ liệu có `NULL` và dòng trùng. Với Java Stream, cần kiểm tra pipeline tuần tự và song song, đặc biệt khi có yêu cầu thứ tự hoặc collector. Với constraint, kiểm tra mọi nghiệm trả về và tính đầy đủ khi yêu cầu liệt kê toàn bộ nghiệm. Với desired state, kiểm tra cả trạng thái sau hội tụ lẫn hành vi khi áp dụng lại cấu hình.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Ngữ nghĩa chỉ là kết quả cuối cùng | Ngữ nghĩa còn định nghĩa ý nghĩa phép toán, thứ tự được bảo đảm, lỗi và tác dụng phụ có thể quan sát. |
| Ngữ nghĩa khai báo quy định chính xác engine phải chạy từng bước nào | Đặc tả thường xác định kết quả và hành vi được bảo đảm; engine chọn kế hoạch vật lý trong giới hạn đó. |
| Hai chương trình trả cùng kết quả trên một bộ dữ liệu là tương đương | Cần xét mọi đầu vào hợp lệ và cả thứ tự, lỗi, dòng trùng, thời điểm, trạng thái và tác dụng phụ. |
| Có nhiều nghiệm nghĩa là engine làm sai | Nếu đặc tả chỉ nêu ràng buộc, nhiều nghiệm có thể đều hợp lệ. |
| Tối ưu hóa chỉ cần làm chương trình chạy nhanh hơn | Tối ưu hóa phải bảo toàn ngữ nghĩa trước khi xét hiệu năng. |
| Cấu hình desired state đúng cú pháp nghĩa là hệ thống đã đạt trạng thái đích | Cần quan sát controller và trạng thái thực tế để xác nhận quá trình hội tụ. |

## 12. Câu hỏi tự kiểm tra

Hãy xét yêu cầu: “Trả về tên các khách hàng có tổng giá trị đơn đã thanh toán lớn hơn một triệu, sắp xếp giảm dần theo tổng giá trị.”

- Phần nào của yêu cầu xác định **tập kết quả hợp lệ**?
- Vì sao thứ tự giảm dần là một phần của ngữ nghĩa cần được bảo toàn?
- Engine cơ sở dữ liệu có thể thay đổi những bước vật lý nào khi thực thi truy vấn?
- Nếu có hai khách hàng cùng tổng giá trị, đặc tả đã xác định thứ tự giữa họ chưa?
- Nếu dữ liệu có `NULL` hoặc đơn trùng, cần bổ sung hoặc kiểm tra điều gì?

Tiếp tục xét một pipeline Stream có hàm `map` gọi dịch vụ bên ngoài. Vì sao việc chạy pipeline song song hoặc bỏ một lần gọi có thể làm thay đổi hành vi quan sát được, dù danh sách giá trị cuối cùng có vẻ giống nhau?

Khi trả lời được các câu hỏi này, ta có thể phân biệt rõ ý nghĩa mà đặc tả cam kết với cách engine tổ chức việc thực thi. Đó là nền tảng để đọc, thiết kế, tối ưu và kiểm thử chương trình khai báo một cách có căn cứ.
