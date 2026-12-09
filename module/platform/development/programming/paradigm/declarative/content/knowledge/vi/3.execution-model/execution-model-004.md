# Đánh giá sớm, đánh giá lười và thời điểm kích hoạt thực thi

Trong **Declarative Programming (lập trình khai báo)**, người viết mô tả kết quả, quy tắc hoặc trạng thái mong muốn. Một câu hỏi quan trọng tiếp theo là: **khi nào đặc tả thực sự được tính toán và điều gì làm cho việc thực thi bắt đầu?** Có hệ thống tính toán ngay khi nhận biểu thức; có hệ thống chỉ lưu lại mô tả rồi đợi đến khi kết quả được yêu cầu; có hệ thống nhận một trạng thái đích và điều chỉnh môi trường dần dần qua nhiều vòng.

Hai khái niệm thường gặp là **đánh giá sớm (eager evaluation)** và **đánh giá lười (lazy evaluation)**. Đánh giá sớm thực hiện phép tính ngay khi giá trị cần thiết được tạo hoặc biểu thức được gọi. Đánh giá lười trì hoãn phép tính cho đến khi giá trị thực sự cần dùng. Thời điểm bắt đầu đánh giá có thể khác với thời điểm hoàn tất: một truy vấn có thể được gửi đi rồi trả dữ liệu từng phần; một pipeline có thể chỉ chạy khi có thao tác kết thúc; một controller có thể nhận cấu hình nhưng cần nhiều vòng điều chỉnh để hệ thống đạt trạng thái đích.

Phân biệt được các mốc này giúp dự đoán hiệu năng, thời điểm phát sinh lỗi, tác dụng phụ, cách sử dụng bộ nhớ và hành vi của chương trình. Nó cũng giúp hiểu vì sao một đoạn mã trông như đã mô tả phép biến đổi nhưng chưa hề đọc dữ liệu hay gọi thao tác bên ngoài.

```mermaid
flowchart TD
    A[Viết đặc tả / tạo biểu thức] --> B{Cách đánh giá}
    B -->|Sớm| C[Tính toán ngay]
    B -->|Lười| D[Lưu mô tả hoặc kế hoạch]
    D --> E{Có yêu cầu giá trị?}
    E -->|Chưa| D
    E -->|Có| F[Kích hoạt đánh giá]
    C --> G[Kết quả / tác dụng phụ]
    F --> G
    G --> H[Tiêu thụ hoặc quan sát kết quả]
```

## 1. Phân biệt tạo biểu thức, đánh giá và tiêu thụ kết quả

Khi đọc một chương trình, nên tách ít nhất bốn mốc:

1. **Tạo đặc tả hoặc biểu thức:** chương trình xây dựng câu truy vấn, pipeline, luật, biểu thức DSL hoặc cấu hình mong muốn.
2. **Kích hoạt thực thi:** một lời gọi, thao tác kết thúc, yêu cầu truy vấn, truy cập giá trị hoặc sự kiện làm engine bắt đầu công việc.
3. **Đánh giá và tạo kết quả:** engine đọc dữ liệu, tính toán, suy luận hoặc thay đổi trạng thái.
4. **Tiêu thụ kết quả:** chương trình đọc dòng dữ liệu, duyệt collection, lấy nghiệm, kiểm tra trạng thái hoặc gửi kết quả cho bước tiếp theo.

Các mốc này có thể xảy ra gần như cùng lúc trong một chương trình eager. Với lazy evaluation, chúng thường cách nhau rõ rệt. Với hệ thống xử lý luồng hoặc điều khiển trạng thái, việc đánh giá và tiêu thụ có thể diễn ra từng phần hoặc lặp lại.

Ví dụ, tạo một Java Stream bằng `orders.stream().filter(...)` chỉ tạo pipeline. Chưa có thao tác kết thúc thì nguồn chưa được duyệt. Khi gọi `count()` hoặc `collect(...)`, pipeline được kích hoạt. Với SQL, việc tạo một chuỗi chứa câu truy vấn chưa gửi câu lệnh đến cơ sở dữ liệu; lệnh `execute` kích hoạt truy vấn, còn việc fetch cursor có thể tiếp tục lấy dữ liệu sau đó. Với hệ thống desired state, ghi cấu hình mới là gửi yêu cầu; controller có thể bắt đầu reconcile sau khi nhận sự kiện và trạng thái thực tế chỉ đạt mục tiêu sau nhiều bước.

## 2. Đánh giá sớm (eager evaluation)

**Đánh giá sớm** là cách tính toán ngay khi biểu thức hoặc giá trị được yêu cầu theo quy tắc của ngôn ngữ. Ví dụ, khi tạo một danh sách mới bằng cách lọc danh sách cũ, các phần tử thường được kiểm tra ngay và danh sách kết quả được tạo trước khi biểu thức trả về.

```java
List<Order> paidOrders = orders.stream()
    .filter(Order::isPaid)
    .toList();

// Sau dòng trên, việc lọc đã hoàn tất và paidOrders đã được tạo.
int numberOfPaidOrders = paidOrders.size();
```

Ở đây, thao tác kết thúc `toList()` làm pipeline Stream chạy. Kết quả là một danh sách đã được vật chất hóa (materialized). Khi đọc `paidOrders.size()`, chương trình chỉ đọc kích thước của danh sách có sẵn; nó không lọc lại nguồn `orders`.

Đánh giá sớm có một số đặc điểm:

- Công việc và lỗi thường xuất hiện gần vị trí gọi phép tính.
- Kết quả được lưu lại để sử dụng nhiều lần mà không cần tính lại, nếu cấu trúc kết quả không bị thay đổi ngoài ý muốn.
- Có thể cần bộ nhớ để giữ toàn bộ kết quả trung gian hoặc kết quả cuối.
- Những phép tính không cần đến cuối cùng vẫn có thể đã được thực hiện.

Eager evaluation hữu ích khi dữ liệu vừa phải, kết quả cần được dùng nhiều lần, cần phát hiện lỗi sớm hoặc cần một snapshot ổn định tại một thời điểm. Tuy nhiên, với dữ liệu rất lớn, việc tạo toàn bộ kết quả trước có thể tốn bộ nhớ và làm tăng độ trễ trước khi phần tử đầu tiên được sử dụng.

## 3. Đánh giá lười (lazy evaluation)

**Đánh giá lười** trì hoãn việc tính toán cho đến khi kết quả hoặc một phần kết quả thực sự được yêu cầu. Thay vì lập tức tạo dữ liệu đầu ra, chương trình có thể giữ một biểu thức, pipeline, iterator, query plan hoặc thunk (một phép tính được đóng gói để chạy sau).

Ví dụ Java Stream:

```java
Stream<Order> paidOrderStream = orders.stream()
    .filter(Order::isPaid)
    .map(order -> enrich(order));

// Chưa có phần tử nào được xử lý chỉ vì pipeline được tạo.
List<Order> paidOrders = paidOrderStream.toList();
long count = paidOrders.size();
```

Các thao tác trung gian như `filter` và `map` là lazy. Pipeline chỉ được đánh giá khi có thao tác kết thúc như `count`, `collect`, `forEach`, `reduce` hoặc `toList`. Khi đó, Stream duyệt nguồn và áp dụng các bước cần thiết.

Đánh giá lười thường mang lại những lợi ích sau:

- Trì hoãn hoặc tránh phép tính nếu kết quả không bao giờ được yêu cầu.
- Có thể xử lý dữ liệu lớn theo từng phần tử thay vì giữ toàn bộ kết quả trung gian.
- Có thể dừng sớm khi đã tìm đủ kết quả, ví dụ `findFirst`, `findAny` hoặc `anyMatch`.
- Cho phép engine phối hợp nhiều bước trong pipeline và tối ưu thứ tự hoặc cách truyền dữ liệu khi ngữ nghĩa cho phép.

Đánh giá lười cũng tạo ra những hệ quả cần lưu ý:

- Lỗi có thể xuất hiện muộn, tại thời điểm tiêu thụ kết quả.
- Tác dụng phụ trong hàm xử lý chỉ xảy ra khi pipeline được chạy; nếu pipeline không có thao tác kết thúc thì tác dụng phụ đó có thể không xảy ra.
- Một nguồn dữ liệu có thể thay đổi giữa lúc tạo pipeline và lúc tiêu thụ, tùy đặc tính nguồn và hợp đồng của API.
- Duyệt lại có thể thực hiện lại phép tính hoặc không được phép, tùy loại nguồn và abstraction. Java Stream là one-shot: một stream đã được vận hành hoặc đóng không thể dùng lại như một stream mới.

Lazy không có nghĩa là không thực thi. Nó có nghĩa là **thực thi được trì hoãn đến một điểm kích hoạt**. Nếu không bao giờ có nhu cầu lấy kết quả, phép tính có thể không diễn ra.

## 4. Thời điểm kích hoạt là một phần của cách sử dụng API

Một abstraction lazy thường có một hoặc nhiều thao tác kích hoạt. Tùy hệ thống, thao tác này có thể là:

- Gọi terminal operation của Java Stream.
- Đọc phần tử tiếp theo từ iterator hoặc cursor.
- Yêu cầu một giá trị từ future, promise hoặc lazy property.
- Gọi `execute` trên câu truy vấn đã chuẩn bị.
- Gọi `solve`, `label` hoặc yêu cầu nghiệm từ bộ giải ràng buộc.
- Gửi sự kiện hoặc cập nhật tài nguyên làm controller bắt đầu reconcile.

Không nên suy luận rằng mọi API đều có cùng quy tắc kích hoạt. Có API chạy toàn bộ công việc tại lời gọi đầu tiên; có API chỉ chạy đủ để trả một phần kết quả; có API khởi chạy tác vụ nền và trả về handle để theo dõi sau.

| Mốc | Câu hỏi cần trả lời |
|---|---|
| Tạo đặc tả | Lúc này chỉ tạo cấu trúc mô tả hay đã đọc dữ liệu? |
| Gọi API | Lời gọi có thực hiện tính toán hay chỉ trả về một đối tượng đại diện cho công việc? |
| Kích hoạt | Chính xác thao tác nào bắt đầu đánh giá? |
| Lấy kết quả | Kết quả được tạo toàn bộ hay từng phần? |
| Hoàn tất | API báo hoàn tất đồng bộ, trả future hay yêu cầu chờ trạng thái? |

Khi thiết kế API, nên làm rõ những mốc này trong tên hàm, tài liệu và kiểu trả về. Một hàm tên `buildQuery` thường gợi ý rằng nó tạo mô tả; một hàm `executeQuery` gợi ý rằng nó bắt đầu thực thi. Nếu một lời gọi khởi chạy tác vụ nền, kiểu trả về như `Future`, `Promise` hoặc handle tác vụ giúp người dùng nhận biết rằng kết quả chưa sẵn sàng.

## 5. Java Stream: pipeline lazy và terminal operation

Java Stream là ví dụ điển hình của lazy evaluation. Các thao tác trung gian như `filter`, `map`, `flatMap`, `distinct` và `sorted` xây dựng pipeline. Thao tác kết thúc như `collect`, `reduce`, `count`, `forEach` hoặc `findFirst` kích hoạt việc duyệt nguồn.

```java
Optional<Order> firstLargePaidOrder = orders.stream()
    .filter(Order::isPaid)
    .filter(order -> order.totalAmount() > 1_000_000)
    .findFirst();
```

Khi gọi `findFirst()`, Stream bắt đầu duyệt và dừng khi tìm được phần tử phù hợp đầu tiên theo encounter order. Nó không cần xử lý tất cả đơn hàng nếu đã tìm thấy kết quả. Đây là ví dụ về **short-circuiting** (đánh giá có thể dừng sớm).

Một số terminal operation không short-circuit như `toList()` thường phải duyệt hết nguồn để tạo kết quả đầy đủ. `anyMatch()` có thể dừng ngay khi tìm thấy một phần tử đúng; `allMatch()` có thể dừng khi tìm thấy phần tử sai; `noneMatch()` có thể dừng khi tìm thấy phần tử đúng.

### Ví dụ về giá trị trung gian không cần thiết

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .toList();
```

Pipeline không bắt buộc tạo một danh sách sau `filter` rồi một danh sách khác sau `map`. Runtime có thể phối hợp các thao tác khi duyệt từng phần tử và chỉ tạo cấu trúc kết quả cuối cùng cần thiết. Đây là một lý do pipeline lazy có thể giảm cấp phát trung gian.

### Không nhầm lazy với bỏ qua tác dụng phụ tùy ý

```java
Stream<Order> pipeline = orders.stream()
    .peek(order -> audit(order));

// Nếu không có terminal operation, pipeline chưa được tiêu thụ.
```

Không nên dựa vào `peek` hoặc các hàm trung gian để thực hiện tác dụng phụ bắt buộc. Một terminal operation có thể tối ưu và không cần đánh giá mọi bước nếu kết quả không phụ thuộc bước đó. Hãy dùng các API có mục đích rõ ràng cho thao tác ghi, gửi thông điệp hoặc gọi dịch vụ.

Ngoài Stream, Java còn có ví dụ đánh giá đối số sớm và trì hoãn qua supplier:

```java
String value1 = optional.orElse(expensiveDefault());
String value2 = optional.orElseGet(() -> expensiveDefault());
```

`orElse` nhận đối số đã được đánh giá trước khi lời gọi diễn ra, vì vậy `expensiveDefault()` được gọi ngay cả khi Optional có giá trị. `orElseGet` nhận một `Supplier`; supplier chỉ được gọi khi Optional rỗng. Khác biệt này có thể ảnh hưởng đáng kể đến hiệu năng và tác dụng phụ.

## 6. SQL: thời điểm gửi truy vấn và thời điểm lấy dòng

SQL là ngôn ngữ khai báo vì truy vấn mô tả tập dữ liệu cần lấy hoặc thay đổi. Tuy nhiên, không nên gắn SQL với một mô hình lazy duy nhất. Trong một ứng dụng dùng JDBC, thường có các mốc sau:

```java
PreparedStatement statement = connection.prepareStatement(
    "SELECT id, name FROM customers WHERE active = ?"
);
statement.setBoolean(1, true);

ResultSet resultSet = statement.executeQuery(); // Gửi và thực thi truy vấn
while (resultSet.next()) {                       // Đọc từng dòng kết quả
    System.out.println(resultSet.getString("name"));
}
```

`prepareStatement` tạo câu lệnh đã chuẩn bị và có thể cho phép hệ quản trị phân tích hoặc chuẩn bị một phần công việc. `executeQuery` kích hoạt truy vấn. `ResultSet.next()` yêu cầu dòng tiếp theo. Tùy driver, giao thức và cấu hình fetch, dữ liệu có thể được truyền theo lô hoặc được buffer nhiều hơn trong bộ nhớ. Do đó, việc gọi `executeQuery` không nhất thiết đồng nghĩa toàn bộ kết quả đã được tải về phía ứng dụng.

Ở phía hệ quản trị, optimizer có thể tạo kế hoạch trước khi chạy; một số phép toán có thể cần đọc hoặc sắp xếp nhiều dữ liệu trước khi trả dòng đầu tiên, trong khi các phép toán khác có thể trả dòng theo luồng. Ví dụ, phép lọc và một số phép chiếu có thể xử lý từng dòng; `ORDER BY` hoặc một phép tổng hợp toàn cục có thể cần xử lý nhiều hoặc toàn bộ đầu vào trước khi có kết quả hoàn chỉnh.

Điểm cần nhớ là **ngôn ngữ khai báo không tự quyết định toàn bộ thời điểm vật chất hóa kết quả**. Thời điểm đó còn phụ thuộc engine, driver, cursor, kiểu truy vấn và cách ứng dụng tiêu thụ dữ liệu.

## 7. Logic và constraint: suy luận theo nhu cầu, lan truyền và tìm nghiệm

Trong lập trình logic, các sự kiện và luật có thể được nạp hoặc biên dịch trước, nhưng câu trả lời thường chỉ được tìm khi có truy vấn. Với một hệ Prolog, câu hỏi:

```prolog
?- reachable(a, X).
```

là yêu cầu kích hoạt suy luận để tìm các giá trị `X` thỏa quan hệ `reachable(a, X)`. Engine có thể tìm một câu trả lời rồi chờ người dùng yêu cầu câu tiếp theo (backtracking). Tùy engine, chiến lược tìm kiếm có thể là demand-driven: chỉ mở rộng những nhánh liên quan đến truy vấn hiện tại.

Với bài toán constraint, cần phân biệt **đăng ràng buộc**, **lan truyền ràng buộc** và **tìm kiếm nghiệm**:

1. Khi đăng ràng buộc, mô hình được bổ sung điều kiện như `x + y = 10`.
2. Bộ giải có thể lan truyền ngay để thu hẹp miền giá trị và phát hiện mâu thuẫn sớm.
3. Khi cần một nghiệm cụ thể hoặc toàn bộ nghiệm, bộ giải thực hiện tìm kiếm hoặc gán giá trị (labeling/search).

Một số hệ thống thực hiện propagation ngay sau khi đăng ràng buộc; một số hệ trì hoãn một phần công việc đến lệnh solve hoặc labeling. Vì vậy, “đánh giá lười” không đồng nghĩa với “không có tính toán cho đến cuối”: bộ giải có thể đánh giá sớm một phần để thu hẹp miền, rồi trì hoãn tìm kiếm tổ hợp cho đến khi được yêu cầu.

Ví dụ, với `x + y = 10`, `x` thuộc miền `1..9` và `y` thuộc miền `8..9`, bộ giải có thể suy ra `x` chỉ còn miền `1..2` trước khi chọn giá trị cụ thể. Khi gọi thủ tục tìm nghiệm, nó mới thử các lựa chọn theo chiến lược tìm kiếm. Nếu miền rỗng xuất hiện trong quá trình propagation, hệ thống có thể báo mâu thuẫn mà không cần thử mọi tổ hợp.

## 8. DSL: phân biệt xây dựng mô tả và diễn giải mô tả

Một DSL có thể cung cấp API hoặc cú pháp để người dùng xây dựng một biểu thức khai báo. Ví dụ, một query builder có thể tạo cây cú pháp trừu tượng (AST):

```java
Query query = query()
    .from("orders")
    .where(eq("status", "PAID"))
    .select("customer_id", "total_amount");

// Đến đây có thể mới chỉ là AST mô tả truy vấn.
Result result = engine.execute(query);
```

Các lời gọi `from`, `where`, `select` có thể chỉ tạo hoặc mở rộng AST. `execute` mới yêu cầu engine kiểm tra, biên dịch hoặc diễn giải AST và lấy kết quả. Một DSL khác có thể đánh giá ngay mỗi lời gọi. Cần đọc hợp đồng của DSL để biết API đang xây dựng mô tả hay thực hiện hành động.

DSL cũng có thể trộn eager và lazy. Ví dụ, parser có thể phân tích cú pháp ngay (eager), nhưng chỉ tạo kế hoạch truy vấn; việc đọc dữ liệu vẫn chờ đến `execute` (lazy). Một template engine có thể phân tích template trước, nhưng chỉ tính giá trị của một số trường khi render. Vì vậy, nên xem từng giai đoạn của DSL thay vì gắn nhãn toàn bộ hệ thống bằng một từ duy nhất.

## 9. Desired state: gửi yêu cầu và kích hoạt vòng reconcile

Trong hệ thống desired state, cấu hình khai báo trạng thái cần đạt. Khi người dùng cập nhật cấu hình, hệ thống lưu trạng thái mong muốn. Controller nhận sự kiện thay đổi, lịch reconcile hoặc tín hiệu khác rồi so sánh trạng thái hiện tại với trạng thái đích.

```mermaid
flowchart TD
    A[Người dùng gửi cấu hình mong muốn] --> B[Lưu desired state]
    B --> C[Sự kiện / lịch kích hoạt controller]
    C --> D[Đọc trạng thái hiện tại]
    D --> E{Đã thỏa trạng thái đích?}
    E -->|Có| F[Chờ thay đổi tiếp theo]
    E -->|Chưa| G[Thực hiện thao tác điều chỉnh]
    G --> H[Quan sát kết quả]
    H --> D
```

Đây là mô hình **điều phối bất đồng bộ và hội tụ**, có nét giống trì hoãn vì việc áp dụng đầy đủ trạng thái đích xảy ra sau khi nhận yêu cầu. Tuy nhiên, nó không hoàn toàn đồng nhất với lazy evaluation của biểu thức. Controller thực sự thực hiện các thao tác bên ngoài, có thể thử lại, nhận sự kiện mới và chạy định kỳ ngay cả khi không có lời gọi lấy giá trị cụ thể.

Một số mốc quan trọng:

- **Accepted:** hệ thống đã nhận hoặc lưu cấu hình.
- **Reconcile started:** controller bắt đầu xử lý yêu cầu.
- **Progressing:** các tài nguyên đang được tạo hoặc cập nhật.
- **Ready/Converged:** các điều kiện trạng thái đích đã được đáp ứng.
- **Failed/Degraded:** có lỗi hoặc hệ thống không thể tiến tới trạng thái mong muốn trong điều kiện hiện tại.

API hoặc giao diện quản trị nên phân biệt “đã nhận yêu cầu” với “đã đạt trạng thái”. Nếu chỉ trả về thành công khi lưu cấu hình, người dùng vẫn cần cơ chế quan sát trạng thái hội tụ.

## 10. So sánh thời điểm đánh giá trong các mô hình

| Mô hình | Khi tạo đặc tả | Điểm kích hoạt chính | Cách tạo kết quả |
|---|---|---|---|
| Tính toán eager trên collection | Thường tính ngay khi gọi phép biến đổi | Lời gọi tạo collection | Tạo kết quả đầy đủ trước khi trả về |
| Java Stream | Tạo pipeline lazy | Terminal operation | Duyệt nguồn, có thể dừng sớm hoặc xử lý song song |
| SQL/JDBC | Chuẩn bị câu lệnh hoặc query plan | `executeQuery`/`executeUpdate`; sau đó fetch | Engine chạy kế hoạch, driver nhận kết quả theo cách cấu hình |
| Logic | Nạp facts/rules hoặc biên dịch | Truy vấn một mục tiêu | Tìm câu trả lời, có thể trả từng nghiệm và backtrack |
| Constraint | Tạo biến và đăng ràng buộc | Propagation có thể diễn ra ngay; solve/labeling kích hoạt tìm kiếm | Thu hẹp miền rồi tìm một hoặc nhiều nghiệm |
| DSL/query builder | Xây dựng biểu thức hoặc AST | `compile`, `evaluate`, `execute` hoặc `render` | Diễn giải hoặc biên dịch mô tả thành kết quả |
| Desired state | Gửi và lưu trạng thái đích | Event, lịch hoặc vòng reconcile | Controller điều chỉnh dần đến trạng thái hội tụ |

Bảng cho thấy eager/lazy là một trục phân loại hữu ích, nhưng chưa đủ để mô tả mọi hệ thống. Cần hỏi thêm liệu công việc đồng bộ hay bất đồng bộ, trả kết quả toàn bộ hay từng phần, chạy một lần hay lặp lại, và có tạo tác dụng phụ hay không.

## 11. Tác động đến hiệu năng, lỗi và tác dụng phụ

### Bộ nhớ và độ trễ

Eager evaluation thường dễ dự đoán thời điểm hoàn tất nhưng có thể cần bộ nhớ cho toàn bộ kết quả. Lazy evaluation có thể giảm bộ nhớ và cho phần tử đầu tiên sớm hơn, nhưng không phải lúc nào cũng nhanh hơn. Một thao tác như `sorted()` cần xem xét toàn bộ phần tử để xác định thứ tự; vì vậy pipeline có lazy intermediate operations vẫn có thể cần vật chất hóa hoặc buffer đáng kể ở một bước cụ thể.

### Thời điểm phát sinh lỗi

Với eager, lỗi tính toán thường xuất hiện tại lời gọi tạo kết quả. Với lazy, lỗi có thể xuất hiện khi phần tử được yêu cầu hoặc khi terminal operation chạy. Với xử lý bất đồng bộ, lỗi có thể được chuyển qua future, promise, callback hoặc trạng thái tác vụ. Người gọi cần biết nơi nhận lỗi và cách giải phóng tài nguyên khi lỗi xảy ra.

### Tác dụng phụ

Nếu một biểu thức lazy chứa hàm gửi email, ghi dữ liệu hoặc gọi dịch vụ, tác dụng phụ chỉ phát sinh khi biểu thức được đánh giá. Nếu biểu thức được đánh giá nhiều lần, tác dụng phụ có thể lặp lại. Nếu engine short-circuit, một số phần tử hoặc bước có thể không được xử lý. Vì vậy, tránh đặt hành động bắt buộc vào những phép biến đổi có thể trì hoãn, bỏ qua hoặc đánh giá lại.

### Dữ liệu thay đổi theo thời gian

Giữa lúc tạo mô tả và lúc kích hoạt, dữ liệu nguồn có thể thay đổi. Một truy vấn chạy sau có thể nhìn thấy trạng thái khác; một iterator có thể phản ánh thay đổi tùy collection; một controller luôn quan sát trạng thái mới nhất theo cơ chế đồng bộ của hệ thống. Nếu cần snapshot nhất quán, phải dùng transaction, snapshot isolation, immutable data hoặc cơ chế tương ứng của nền tảng.

## 12. Cách chọn mô hình phù hợp

Không có lựa chọn eager hoặc lazy tốt trong mọi trường hợp. Có thể dùng các tiêu chí sau:

| Nhu cầu | Hướng cân nhắc |
|---|---|
| Kết quả nhỏ, dùng nhiều lần | Eager và lưu kết quả có thể đơn giản, tránh tính lại. |
| Nguồn lớn hoặc vô hạn | Lazy/streaming giúp xử lý từng phần và giới hạn bộ nhớ. |
| Có thể dừng khi tìm thấy kết quả | Dùng API short-circuit như `findFirst`, `anyMatch` hoặc truy vấn có giới hạn phù hợp. |
| Cần phát hiện lỗi càng sớm càng tốt | Eager validation hoặc kiểm tra cấu trúc trước khi trì hoãn công việc. |
| Tác vụ tốn thời gian hoặc I/O | Xem xét API bất đồng bộ, cancellation, timeout và cách nhận lỗi. |
| Trạng thái hệ thống cần được duy trì liên tục | Dùng mô hình reconcile/desired state và cung cấp trạng thái tiến độ, sẵn sàng, lỗi. |
| Cần lặp lại kết quả ổn định | Xác định snapshot, caching, memoization hoặc quy tắc tính lại rõ ràng. |

Một thiết kế tốt thường kết hợp nhiều cách. Ví dụ, parser có thể eager để báo lỗi cú pháp ngay, query plan được xây dựng trước, việc đọc dữ liệu lazy theo cursor và phần tổng hợp cuối cùng chỉ được hoàn tất khi ứng dụng tiêu thụ hết kết quả.

## 13. Kiểm thử thời điểm thực thi

Kiểm thử không chỉ nên xác nhận giá trị cuối. Cần xác định cả thời điểm các hành động được thực hiện:

1. **Đếm số lần gọi:** dùng hàm có bộ đếm để xác nhận pipeline lazy chưa chạy trước terminal operation và chạy đúng số lần khi được tiêu thụ.
2. **Kiểm tra short-circuit:** xác nhận `anyMatch` hoặc `findFirst` không cần xử lý phần tử sau khi đã đủ kết quả.
3. **Kiểm tra lỗi trì hoãn:** tạo một phần tử gây lỗi và xác định lỗi xuất hiện khi tạo pipeline hay khi tiêu thụ phần tử đó.
4. **Kiểm tra nguồn thay đổi:** thay đổi nguồn giữa lúc tạo mô tả và lúc chạy để hiểu API dùng snapshot hay đọc trạng thái mới.
5. **Kiểm tra tiêu thụ nhiều lần:** xác định abstraction có thể duyệt lại, tính lại hoặc chỉ chạy một lần.
6. **Kiểm tra tác dụng phụ:** xác nhận thao tác ghi hoặc gọi dịch vụ không bị lặp, bỏ qua hay chạy sai thứ tự ngoài dự kiến.
7. **Kiểm tra bất đồng bộ:** phân biệt lúc yêu cầu được nhận, lúc tác vụ bắt đầu, lúc hoàn tất và lúc lỗi được công bố.

Với Java Stream, có thể dùng `AtomicInteger` trong một ví dụ kiểm thử để quan sát số lần hàm được gọi, nhưng không dùng các side effect này làm logic nghiệp vụ của pipeline. Với SQL, theo dõi thời gian `execute`, thời gian fetch dòng đầu và tổng thời gian đọc hết. Với desired state, quan sát timestamp và điều kiện trạng thái qua các vòng reconcile.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Tạo Stream nghĩa là dữ liệu đã được xử lý | Các thao tác trung gian chỉ xây dựng pipeline; terminal operation mới kích hoạt đánh giá. |
| Lazy nghĩa là không thực thi | Lazy chỉ trì hoãn thực thi cho đến khi có nhu cầu hoặc tín hiệu kích hoạt. |
| Eager luôn nhanh hơn vì tính một lần | Eager có thể tính cả phần không dùng và giữ nhiều dữ liệu trong bộ nhớ. |
| Lazy luôn tiết kiệm bộ nhớ | Một số bước như sort hoặc group có thể cần buffer lớn dù pipeline được đánh giá lười. |
| Gửi cấu hình thành công nghĩa là desired state đã đạt | Gửi cấu hình và hội tụ là hai mốc khác nhau; cần quan sát controller và trạng thái thực tế. |
| Mọi API trả iterator hoặc future đều có cùng thời điểm chạy | Từng API quy định khác nhau về lúc bắt đầu, cách lấy dữ liệu, caching và hoàn tất. |
| Có thể đặt mọi tác dụng phụ vào pipeline lazy | Short-circuit, không tiêu thụ hoặc đánh giá lại có thể làm tác dụng phụ bị bỏ qua hoặc lặp lại. |

## 15. Câu hỏi tự kiểm tra

Giả sử có pipeline:

```java
Stream<String> names = users.stream()
    .filter(User::isActive)
    .map(user -> loadDisplayName(user));

// Một đoạn xử lý khác ở đây...
List<String> result = names.limit(10).toList();
```

Hãy tự trả lời:

- `filter` và `map` được đánh giá ở thời điểm nào?
- `limit(10)` có thể làm giảm số phần tử phải xử lý ra sao?
- Nếu `loadDisplayName` gọi dịch vụ bên ngoài, tác dụng phụ và lỗi xuất hiện ở đâu?
- Nếu không gọi `toList()` hoặc terminal operation khác, chuyện gì xảy ra?
- Nếu cần dùng kết quả nhiều lần, nên giữ pipeline hay vật chất hóa kết quả thành collection?

Tiếp tục so sánh với truy vấn SQL qua JDBC: khi nào câu lệnh được gửi đến cơ sở dữ liệu, khi nào ứng dụng lấy dòng đầu tiên và yếu tố nào quyết định dữ liệu được buffer hay truyền theo lô? Cuối cùng, với desired state, vì sao trạng thái “đã nhận cấu hình” chưa chứng minh hệ thống đã sẵn sàng?

Khi xác định rõ lúc đặc tả được tạo, lúc engine được kích hoạt, cách kết quả được sinh ra và thời điểm kết quả được tiêu thụ, ta có thể dự đoán chính xác hơn chi phí, lỗi và tác dụng phụ của một chương trình khai báo. Đây là kỹ năng cần thiết khi làm việc với SQL, Java Stream, logic/constraint, DSL và các hệ thống điều khiển trạng thái mong muốn.
