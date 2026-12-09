# Phân biệt phong cách khai báo, ngôn ngữ khai báo và API có vẻ khai báo

## Mục tiêu

Sau bài này, bạn có thể:

- Phân biệt **phong cách khai báo** (*declarative style*), **ngôn ngữ khai báo** (*declarative language*) và **API mang dáng vẻ khai báo** (*declarative-looking API*).
- Giải thích vì sao một đoạn mã có thể viết theo phong cách khai báo dù ngôn ngữ chủ vẫn là ngôn ngữ đa mô hình.
- Nhận ra khi nào một API thực sự giao việc quyết định cách thực thi cho engine, và khi nào nó chỉ che một chuỗi lệnh tuần tự sau cú pháp đẹp.
- Đánh giá hệ quả đối với tối ưu hóa, thứ tự thực thi, tác dụng phụ, kiểm thử và khả năng bảo trì.

## 1. Ba khái niệm trả lời ba câu hỏi khác nhau

Từ “khai báo” thường được dùng để mô tả nhiều thứ: cách viết một đoạn mã, đặc tính của một ngôn ngữ, hoặc thiết kế của một thư viện. Ba cách dùng này có liên quan, nhưng không đồng nghĩa.

| Khái niệm | Câu hỏi cần trả lời | Phạm vi |
|---|---|---|
| **Phong cách khai báo** | Đoạn mã đang nói rõ kết quả, quy tắc hay điều kiện nào? | Cách diễn đạt trong một đoạn mã |
| **Ngôn ngữ khai báo** | Ngôn ngữ định nghĩa cú pháp và ngữ nghĩa để người viết mô tả vấn đề theo cách nào? | Toàn bộ ngôn ngữ và mô hình thực thi |
| **API có vẻ khai báo** | Giao diện thư viện cho phép người dùng mô tả ý định, hay vẫn yêu cầu điều khiển từng bước? | Hợp đồng của một API trong ngôn ngữ chủ |

Có thể hình dung quan hệ của chúng như sau:

```text
Ngôn ngữ chủ
   |
   +-- Đoạn mã viết theo phong cách khai báo
   |
   +-- API / DSL nhúng có thể mang phong cách khai báo
   |
   +-- Các đoạn mã khác vẫn có thể mang phong cách mệnh lệnh

Ngôn ngữ khai báo
   |
   +-- Có cú pháp và ngữ nghĩa riêng để mô tả truy vấn,
       quan hệ, ràng buộc hoặc trạng thái mong muốn
   |
   +-- Thường giao phần lựa chọn chiến lược thực thi cho engine
```

Đây là các góc nhìn có thể giao nhau. Một ngôn ngữ tổng quát như Java có thể chứa đoạn mã khai báo. Một API được viết bằng Java có thể tạo ra một DSL nhỏ. Một ngôn ngữ khai báo vẫn có thể cung cấp phần mở rộng mang tính thủ tục.

Vì vậy, không nên kết luận “đây là ngôn ngữ khai báo” chỉ vì một đoạn mã có chuỗi lời gọi phương thức dễ đọc; cũng không nên kết luận “đây là mệnh lệnh” chỉ vì nó xuất hiện trong một ngôn ngữ vốn thường được xem là mệnh lệnh.

## 2. Phong cách khai báo: cách diễn đạt một đoạn mã

Phong cách khai báo tập trung vào **điều cần đạt được**, **điều kiện phải thỏa mãn** hoặc **quan hệ giữa các dữ liệu**. Người viết ít mô tả hơn về từng bước máy phải chạy.

Ví dụ, với danh sách người dùng, ta muốn lấy tên của những người đang hoạt động và sắp xếp tên:

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .sorted()
    .toList();
```

Đoạn mã mô tả một pipeline xử lý dữ liệu:

1. Giữ lại người dùng đang hoạt động.
2. Chuyển mỗi người dùng thành tên.
3. Sắp xếp các tên.
4. Thu kết quả thành danh sách.

Người viết không tự quản lý chỉ số vòng lặp, biến tích lũy hay thao tác thêm từng phần tử vào danh sách kết quả. API Stream đảm nhận phần điều phối pipeline.

Có thể viết cùng mục tiêu theo cách mệnh lệnh:

```java
List<String> names = new ArrayList<>();

for (User user : users) {
    if (user.isActive()) {
        names.add(user.name());
    }
}

Collections.sort(names);
```

Cách thứ hai trình bày rõ hơn các bước cập nhật trạng thái trung gian: tạo danh sách, duyệt phần tử, kiểm tra điều kiện, thêm dữ liệu rồi sắp xếp.

Hai đoạn mã hướng tới cùng một kết quả nhưng đặt trọng tâm khác nhau:

- Cách khai báo nhấn mạnh **phép biến đổi trên dữ liệu**.
- Cách mệnh lệnh nhấn mạnh **chuỗi thao tác tạo ra kết quả**.

Đây là khác biệt về phong cách diễn đạt của đoạn mã. Nó chưa đủ để phân loại toàn bộ ngôn ngữ Java thành ngôn ngữ khai báo. Java là ngôn ngữ đa mô hình; người viết có thể kết hợp hướng đối tượng, mệnh lệnh, hàm và các API có phong cách khai báo trong cùng một chương trình.

### Phong cách khai báo không có nghĩa là không có thứ tự

Trong pipeline Stream, thứ tự các phép biến đổi có ý nghĩa. Chẳng hạn, lọc trước rồi ánh xạ thường khác với ánh xạ trước rồi lọc nếu điều kiện lọc phụ thuộc vào kiểu dữ liệu hoặc giá trị ở mỗi giai đoạn.

Tương tự, trong SQL, thứ tự từ khóa trong câu truy vấn tuân theo cú pháp và ngữ nghĩa của SQL, nhưng thứ tự viết các mệnh đề không phải là một chỉ thị yêu cầu cơ sở dữ liệu thực hiện đúng từng thao tác vật lý theo thứ tự đó.

Cần phân biệt:

- **Thứ tự ngữ nghĩa**: thứ tự hoặc quan hệ mà hợp đồng của ngôn ngữ/API quy định và có thể ảnh hưởng đến kết quả.
- **Thứ tự thực thi vật lý**: trình tự engine thực sự dùng để đọc dữ liệu, gọi hàm, phân vùng công việc hoặc ghi kết quả.

Một phong cách khai báo thường để engine có quyền lựa chọn nhiều chi tiết vật lý hơn. Nó không xóa bỏ mọi quy tắc về thứ tự.

## 3. Ngôn ngữ khai báo: cú pháp, ngữ nghĩa và engine

Một ngôn ngữ khai báo có một hệ thống cú pháp và ngữ nghĩa cho phép người dùng mô tả truy vấn, quan hệ, ràng buộc, quy tắc hoặc trạng thái mong muốn. Hệ thống thực thi — thường gọi là **engine** — diễn giải mô tả đó và quyết định cách tìm hoặc tạo ra kết quả.

Điểm quan trọng không nằm ở việc ngôn ngữ có ít từ khóa hay câu lệnh trông ngắn gọn. Điểm quan trọng là **hợp đồng ngữ nghĩa**: người dùng được phép giả định điều gì về kết quả, còn engine được quyền tự quyết định những gì về cách thực hiện?

### 3.1. SQL: mô tả tập kết quả cần truy vấn

Ví dụ:

```sql
SELECT customer_id, SUM(amount) AS total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) > 1000000;
```

Câu truy vấn mô tả tập kết quả: tổng giá trị đơn hàng đã thanh toán theo từng khách hàng, chỉ giữ các nhóm có tổng lớn hơn một ngưỡng.

Người viết không chỉ định:

- Đọc bảng bằng quét tuần tự hay dùng chỉ mục.
- Kết hợp dữ liệu bằng hash join hay nested-loop join.
- Phân phối công việc giữa các luồng hoặc máy chủ như thế nào.
- Vật hóa kết quả trung gian vào bộ nhớ hay xử lý theo luồng.

Bộ tối ưu truy vấn của hệ quản trị cơ sở dữ liệu có thể chọn kế hoạch thực thi dựa trên thống kê, chỉ mục, chi phí ước lượng và cấu hình. Cùng một câu truy vấn có thể được thực thi bằng các kế hoạch khác nhau nhưng vẫn phải tuân thủ ngữ nghĩa của SQL.

Có một chi tiết dễ bị bỏ qua: **kết quả truy vấn không có thứ tự được bảo đảm nếu không có ORDER BY**. Việc engine tình cờ trả về các hàng theo cùng một thứ tự trong vài lần chạy không tạo thành cam kết về thứ tự.

SQL là một ngôn ngữ có đặc tính khai báo rõ rệt, nhưng hệ sinh thái SQL cũng có phần mở rộng thủ tục, hàm, trigger và các cấu trúc điều khiển. Một hệ thống có thể kết hợp mô tả khai báo với các đoạn mã mang tính mệnh lệnh.

### 3.2. Logic: mô tả sự kiện và quy tắc suy luận

Trong lập trình logic, người viết khai báo các sự kiện và quy tắc. Engine suy luận câu trả lời bằng cách tìm cách làm cho truy vấn phù hợp với các quy tắc đó.

Ví dụ theo cú pháp Prolog:

```prolog
parent(alice, bob).
parent(bob, carol).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

Hai quy tắc định nghĩa quan hệ tổ tiên:

- Một người là tổ tiên trực tiếp nếu họ là cha hoặc mẹ của người kia.
- Một người là tổ tiên gián tiếp nếu họ là cha hoặc mẹ của một người là tổ tiên của người kia.

Truy vấn:

```prolog
?- ancestor(alice, Who).
```

yêu cầu engine tìm các giá trị phù hợp cho Who. Người viết mô tả quan hệ; engine thực hiện unification, tìm kiếm và quay lui theo cơ chế của hệ thống.

Tuy vậy, không nên suy ra rằng thứ tự quy tắc hay thứ tự mục tiêu luôn vô nghĩa. Trong Prolog, thứ tự có thể ảnh hưởng đến hiệu năng và hành vi tìm kiếm; các cấu trúc như cut còn có thể giới hạn quá trình quay lui. Đặc tính khai báo của mô hình logic không làm mọi chi tiết điều khiển biến mất.

### 3.3. Constraint: mô tả miền giá trị và điều kiện hợp lệ

Với bài toán ràng buộc, người viết khai báo biến, miền giá trị và các điều kiện mà lời giải phải thỏa mãn.

Ví dụ, tìm hai số nguyên x và y sao cho:

```text
0 <= x <= 10
0 <= y <= 10
x + y = 10
x < y
```

Người viết không cần tự viết vòng lặp thử mọi cặp giá trị, kiểm tra từng điều kiện rồi dừng khi tìm được nghiệm. Constraint solver nhận mô hình và tìm một hoặc nhiều phép gán thỏa mãn các ràng buộc.

Nếu có nhiều nghiệm, kết quả cụ thể có thể phụ thuộc chiến lược tìm kiếm, mục tiêu tối ưu, seed hoặc cấu hình solver. Nếu không có nghiệm, solver có thể báo mô hình không thỏa mãn. Vì vậy, cần hiểu rõ API solver bảo đảm điều gì về tính đầy đủ, tính tối ưu và giới hạn thời gian.

### 3.4. Desired state: mô tả trạng thái cần có

Trong hệ thống điều phối như Kubernetes, một manifest có thể mô tả rằng một ứng dụng cần có ba bản sao:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:1.0
```

Người vận hành mô tả trạng thái mong muốn. Controller quan sát trạng thái hiện tại, so sánh với trạng thái mong muốn và thực hiện các thay đổi cần thiết để đưa hệ thống tiến gần đến mục tiêu. Quá trình đối chiếu và điều chỉnh này thường được gọi là **reconciliation**.

Ở đây cần tách ba lớp:

1. **YAML** là định dạng biểu diễn dữ liệu.
2. **Kubernetes API** xác định cấu trúc và ý nghĩa của đối tượng được gửi lên hệ thống.
3. **Controller** thực hiện vòng lặp điều phối để đưa trạng thái thực tế về gần trạng thái mong muốn.

Bản thân YAML không tự tạo ra tính khai báo. Một file YAML có thể chỉ là dữ liệu cấu hình thông thường; tính khai báo đến từ mô hình API và cách engine/controller diễn giải dữ liệu đó.

Cách tiếp cận desired state cũng không có nghĩa mọi thay đổi xảy ra ngay lập tức. Trạng thái thực tế có thể hội tụ dần, phụ thuộc tài nguyên, lỗi, quyền truy cập và hoạt động của controller.

## 4. API có vẻ khai báo: nhìn vào hợp đồng, không chỉ nhìn cú pháp

API là giao diện mà thư viện hoặc dịch vụ cung cấp cho chương trình khác sử dụng. Một API có thể được thiết kế để người gọi mô tả điều muốn đạt được, rồi thư viện tự chọn cách thực thi. API đó có thể hỗ trợ phong cách khai báo.

Tuy nhiên, nhiều API chỉ **trông có vẻ khai báo** vì dùng chuỗi lời gọi phương thức, builder, lambda hoặc cấu hình dạng object. Cú pháp dễ đọc không tự chứng minh rằng người dùng đang khai báo kết quả thay vì điều khiển các bước.

### 4.1. Chuỗi phương thức không tự động là khai báo

Ví dụ:

```java
client.request()
    .header("Authorization", token)
    .timeout(Duration.ofSeconds(3))
    .send();
```

Đoạn mã ngắn gọn và dễ đọc, nhưng người gọi vẫn đang cấu hình một đối tượng theo trình tự rồi yêu cầu gửi. Các thao tác header, timeout và send là lời gọi API; thứ tự gọi và tác dụng phụ của chúng có thể là một phần quan trọng của hợp đồng.

Đây là một **fluent API** — API cho phép nối lời gọi để biểu đạt tự nhiên hơn. Fluent API là đặc điểm thiết kế cú pháp; nó không đồng nghĩa với declarative API.

Một API có thể dùng cú pháp fluent nhưng vẫn mang tính mệnh lệnh. Ngược lại, API không cần chuỗi phương thức mới có thể cho phép khai báo.

### 4.2. API truy vấn: người gọi mô tả phép biến đổi

Ví dụ Java Stream:

```java
List<Order> result = orders.stream()
    .filter(order -> order.total() > 1_000_000)
    .map(Order::toSummary)
    .toList();
```

Người gọi mô tả các phép biến đổi trên tập dữ liệu. Stream API quản lý cách duyệt phần tử và áp dụng các phép biến đổi theo ngữ nghĩa đã định nghĩa.

Các thao tác trung gian như filter và map tạo pipeline; thao tác kết thúc như toList kích hoạt việc xử lý. Đây là API hỗ trợ phong cách khai báo trong một ngôn ngữ chủ đa mô hình.

Dù vậy, Stream API vẫn có quy tắc cụ thể về thứ tự, trạng thái, xử lý song song và tác dụng phụ. Ví dụ, không nên dựa vào tác dụng phụ trong một phép biến đổi trung gian để cập nhật trạng thái bên ngoài, bởi một số tối ưu hóa có thể khiến hành vi phụ đó không được thực hiện như người viết kỳ vọng. Hãy ưu tiên các phép biến đổi thuần và dùng thao tác kết thúc phù hợp cho tác dụng phụ có chủ đích.

### 4.3. API giao diện người dùng: mô tả giao diện mong muốn

Trong React, component thường mô tả giao diện dựa trên props và state:

```jsx
function Greeting({ user }) {
  return <h1>Hello, {user.name}</h1>;
}
```

Component mô tả cây giao diện cần hiển thị tại thời điểm đó. React quản lý việc cập nhật DOM khi dữ liệu thay đổi.

Đoạn JSX không chỉ là cú pháp ngắn hơn cho một chuỗi lệnh DOM. Nó nằm trong một mô hình lập trình: UI được xem như kết quả của props và state, còn framework quản lý quá trình cập nhật.

Tuy nhiên, không phải mọi lời gọi trong một ứng dụng React đều khai báo. Các event handler, thao tác với API bên ngoài và quản lý tài nguyên vẫn có thể chứa các bước mệnh lệnh. Một ứng dụng thường kết hợp nhiều phong cách.

### 4.4. DSL nhúng không nhất thiết là ngôn ngữ độc lập

Một số API tạo ra **DSL nhúng** (*embedded domain-specific language*): một ngôn ngữ nhỏ dành cho một miền nghiệp vụ, được biểu diễn bằng cú pháp của ngôn ngữ chủ.

Ví dụ, một query builder có thể cho phép viết:

```java
query.from("orders")
    .where("status").is("PAID")
    .groupBy("customer_id")
    .select(sum("amount"));
```

Chuỗi lời gọi này giống một ngôn ngữ truy vấn nhỏ. Nhưng để phân loại chính xác, cần xem:

- Query builder tạo ra một mô tả truy vấn để engine thực thi sau đó, hay mỗi lời gọi lập tức gây tác dụng phụ?
- Các phép biến đổi có ngữ nghĩa ổn định hay phụ thuộc trạng thái nội bộ của builder?
- Engine có quyền tối ưu, sắp xếp lại hoặc chọn kế hoạch thực thi không?
- Thứ tự gọi nào được bảo đảm bởi hợp đồng API?

DSL là ngôn ngữ chuyên biệt theo miền. **DSL không mặc nhiên là khai báo**: DSL có thể mô tả kết quả, hoặc có thể là một chuỗi lệnh chuyên biệt.

## 5. Đối chiếu ba khái niệm qua ví dụ

| Ví dụ | Phong cách của đoạn mã | Có phải ngôn ngữ khai báo? | Vai trò của API/engine |
|---|---|---|---|
| Câu SELECT trong SQL | Khai báo | SQL có ngữ nghĩa khai báo cho truy vấn | DBMS phân tích, tối ưu và thực thi truy vấn |
| Pipeline Java Stream | Thường mang phong cách khai báo | Java là ngôn ngữ đa mô hình | Stream API điều phối pipeline theo hợp đồng của nó |
| Quy tắc Prolog | Khai báo theo mô hình logic | Prolog là ngôn ngữ lập trình logic | Engine suy luận, unification và tìm kiếm |
| Mô hình constraint | Khai báo ràng buộc | Ngôn ngữ/API tùy hệ solver | Solver tìm phép gán thỏa điều kiện |
| Kubernetes manifest | Khai báo trạng thái mong muốn | YAML tự nó không phải ngôn ngữ desired-state | API server và controller diễn giải, điều phối trạng thái |
| Chuỗi builder cấu hình request | Có thể chỉ là fluent/mệnh lệnh | Ngôn ngữ chủ quyết định | API có thể thực hiện tuần tự các thao tác cấu hình |
| React component | Thường mang phong cách khai báo UI | JavaScript/TypeScript vẫn là ngôn ngữ đa mô hình | React quản lý quá trình cập nhật giao diện |

Bảng này cho thấy cần phân loại ở đúng cấp độ. Ví dụ Java Stream có thể là phong cách khai báo và API hỗ trợ khai báo, nhưng điều đó không biến Java thành một ngôn ngữ khai báo thuần túy. Kubernetes manifest có thể là mô tả desired state, nhưng không nên gọi YAML là engine hoặc ngôn ngữ khai báo chỉ dựa trên phần mở rộng file.

## 6. Cách kiểm tra một API có thực sự khai báo hay chỉ trông giống khai báo

Khi đánh giá API, hãy đọc hợp đồng và quan sát hành vi thực thi. Có thể dùng các câu hỏi sau:

### 6.1. Người gọi mô tả điều gì?

- Người gọi cung cấp **kết quả, điều kiện, quy tắc hoặc trạng thái mong muốn**?
- Hay người gọi gọi lần lượt các thao tác để thay đổi trạng thái và tiến trình thực thi?

Nếu phải tự quản lý từng bước, API nghiêng về mệnh lệnh. Nếu có thể mô tả mục tiêu và để engine chọn cách đạt mục tiêu, API có đặc tính khai báo mạnh hơn.

### 6.2. Ai quyết định chiến lược thực thi?

Hãy tìm xem thư viện hoặc engine có thể:

- Chọn kế hoạch truy vấn.
- Tối ưu hoặc gộp các phép biến đổi.
- Chạy công việc song song khi ngữ nghĩa cho phép.
- Tự đối chiếu trạng thái hiện tại với trạng thái mong muốn.
- Tìm nghiệm bằng chiến lược tìm kiếm riêng.

Nếu người gọi phải tự viết thuật toán và kiểm soát thứ tự từng bước, API đang trao ít quyền quyết định cho engine hơn.

### 6.3. Thứ tự nào được bảo đảm?

Đọc tài liệu để biết thứ tự lời gọi, thứ tự kết quả và thứ tự tác dụng phụ có được bảo đảm hay không. Không được suy luận từ thứ tự tình cờ quan sát được trong một lần chạy.

Ví dụ:

- SQL cần ORDER BY khi thứ tự hàng là yêu cầu của nghiệp vụ.
- Stream có các quy tắc encounter order và các thao tác có hoặc không giữ thứ tự.
- Một builder có thể yêu cầu gọi build trước send.
- Controller desired-state có thể hội tụ qua nhiều vòng lặp thay vì hoàn thành trong một thao tác đồng bộ.

### 6.4. Tác dụng phụ có thể bị lặp, bỏ qua hoặc đổi thứ tự không?

Đây là câu hỏi quan trọng khi engine có quyền tối ưu hoặc chạy song song.

Nếu callback ghi file, gửi email, cập nhật biến toàn cục hoặc gọi dịch vụ bên ngoài, hãy xác định rõ API bảo đảm callback được gọi bao nhiêu lần và trong điều kiện nào. Một phép biến đổi dữ liệu thuần thường dễ tối ưu và kiểm thử hơn thao tác có tác dụng phụ ẩn.

Trong hệ thống reconciliation, cùng một trạng thái mong muốn có thể được xử lý nhiều lần. Vì vậy, thao tác điều chỉnh thường cần an toàn khi lặp lại (*idempotent*) hoặc có cơ chế kiểm soát tác dụng phụ.

### 6.5. Ngữ nghĩa đến từ đâu?

Một file cấu hình, một DSL nhúng và một API builder đều có thể trông giống phần mô tả. Hãy xác định thành phần thực sự định nghĩa ý nghĩa:

- Ngữ pháp và đặc tả của ngôn ngữ.
- Hợp đồng API của thư viện.
- Schema của tài nguyên.
- Engine, solver hoặc controller diễn giải mô tả.
- Quy ước do ứng dụng tự xây dựng.

Nếu không biết ai định nghĩa ngữ nghĩa, ta chưa thể kết luận chính xác mức độ khai báo.

## 7. Những hiểu lầm thường gặp

**“Có chuỗi method chain thì là khai báo.”** Không đúng. Chuỗi phương thức chỉ nói về hình thức gọi API. Các lời gọi vẫn có thể lần lượt thay đổi trạng thái và tạo tác dụng phụ.

**“Viết ít bước hơn thì là khai báo.”** Không đúng. Một hàm tiện ích có thể che giấu nhiều bước mệnh lệnh bên trong. Điều cần xem là người dùng mô tả mục tiêu hay điều khiển quy trình.

**“Khai báo nghĩa là không có thứ tự.”** Không đúng. Ngữ nghĩa vẫn có thể quy định thứ tự. Điều thường được giảm bớt là việc người dùng phải chỉ định thứ tự thực thi vật lý.

**“Engine muốn thực thi thế nào cũng được.”** Không đúng. Engine chỉ được tự do trong phạm vi ngữ nghĩa và hợp đồng cho phép. Nó không được thay đổi kết quả quan sát được theo cách vi phạm đặc tả.

**“Khai báo luôn nhanh hơn hoặc tự động song song.”** Không đúng. Engine có thêm cơ hội tối ưu, nhưng chất lượng kế hoạch phụ thuộc dữ liệu, thống kê, cấu hình, thuật toán và giới hạn tài nguyên.

**“Khai báo thì không có tác dụng phụ.”** Không đúng. SQL có thể thay đổi dữ liệu; controller có thể tạo hoặc xóa tài nguyên; API khai báo có thể kích hoạt hoạt động bên ngoài. Tính khai báo không tự loại bỏ tác dụng phụ.

**“YAML hoặc JSON là ngôn ngữ khai báo.”** Không thể kết luận như vậy chỉ từ định dạng. YAML và JSON chủ yếu biểu diễn cấu trúc dữ liệu. Ý nghĩa khai báo phụ thuộc schema, API và engine sử dụng dữ liệu đó.

**“Một ngôn ngữ chỉ có thể thuộc một mô hình.”** Không đúng. Ngôn ngữ hiện đại thường hỗ trợ nhiều phong cách. Một chương trình có thể kết hợp mô tả truy vấn, biến đổi hàm, vòng lặp mệnh lệnh và thao tác hướng đối tượng.

## 8. Hệ quả khi thiết kế, tối ưu và kiểm thử

Phân biệt đúng ba khái niệm giúp ta biết nên kiểm tra điều gì và không nên dựa vào giả định nào.

### 8.1. Khi thiết kế API

Một API muốn hỗ trợ phong cách khai báo nên làm rõ mô hình miền và cho phép người dùng diễn đạt mục tiêu bằng dữ liệu hoặc biểu thức có ngữ nghĩa ổn định.

Một số nguyên tắc hữu ích:

- **Tách mô tả khỏi thực thi**: xây dựng truy vấn hoặc cấu hình trước, thực thi ở bước rõ ràng.
- **Làm rõ hợp đồng thứ tự**: quy định thao tác nào có thể đổi thứ tự, thao tác nào phải giữ thứ tự.
- **Hạn chế tác dụng phụ ẩn**: giữ phép biến đổi dữ liệu thuần khi có thể; đặt tác dụng phụ ở ranh giới dễ nhận biết.
- **Định nghĩa rõ mặc định và xung đột**: tránh để cùng một mô tả tạo ra kết quả khó đoán vì giá trị mặc định ngầm.
- **Có bước kiểm tra hoặc xem trước**: validation, explain plan hoặc dry-run giúp phát hiện vấn đề trước khi thực thi thật.
- **Trả lỗi theo miền vấn đề**: chỉ ra điều kiện không thỏa, cấu hình xung đột hoặc tài nguyên không hợp lệ.

Không cần biến mọi API thành khai báo. Với quy trình có thứ tự nghiệp vụ bắt buộc, API mệnh lệnh có thể dễ hiểu và chính xác hơn.

### 8.2. Khi tối ưu

Tính khai báo có thể mở thêm không gian tối ưu vì engine hiểu mục tiêu hoặc quan hệ giữa các phép biến đổi. Tuy nhiên, quyền tối ưu luôn bị giới hạn bởi ngữ nghĩa.

- Với SQL, kiểm tra chỉ mục, thống kê và kế hoạch truy vấn; đừng dựa vào một kế hoạch vật lý cố định nếu DBMS không cam kết điều đó.
- Với Stream, xem xét số lần duyệt, thao tác trung gian có trạng thái, chi phí cấp phát và điều kiện chạy song song.
- Với constraint solver, chọn mô hình và miền biến phù hợp; đo thời gian tìm nghiệm và hiểu giới hạn của solver.
- Với desired state, theo dõi độ lệch giữa trạng thái thực tế và mong muốn, thời gian hội tụ, lỗi controller và khả năng lặp an toàn.

Một mô tả ngắn không bảo đảm hệ thống thực thi hiệu quả. Cần đo trên dữ liệu và môi trường đại diện.

### 8.3. Khi kiểm thử

Kiểm thử nên bám vào hợp đồng quan sát được:

| Hệ thống | Nên kiểm tra | Cần tránh giả định |
|---|---|---|
| SQL | Tập hàng, giá trị, ràng buộc và thứ tự khi có ORDER BY | Thứ tự hàng mặc định hoặc kế hoạch thực thi luôn cố định |
| Stream | Kết quả của pipeline, trường hợp rỗng, dữ liệu biên và hành vi song song được cam kết | Callback trung gian luôn chạy đúng một lần |
| Logic/constraint | Nghiệm hợp lệ, trường hợp vô nghiệm, tính đúng của quy tắc và mục tiêu tối ưu | Solver luôn chọn cùng một nghiệm nếu hợp đồng không bảo đảm |
| Desired state | Validation, trạng thái sau reconciliation, khả năng lặp lại và xử lý drift | Một lần gửi cấu hình đồng nghĩa trạng thái đã hội tụ |
| API builder | Trạng thái cuối, lỗi hợp lệ, thứ tự thao tác được tài liệu bảo đảm | Hình thức fluent đồng nghĩa thao tác không có tác dụng phụ |

Đối với API có thể tối ưu hoặc chạy song song, hãy ưu tiên kiểm thử kết quả và bất biến thay vì kiểm tra chi tiết nội bộ không nằm trong hợp đồng. Khi thứ tự hoặc số lần gọi là yêu cầu nghiệp vụ, hãy kiểm thử chúng trực tiếp và xác nhận API thực sự bảo đảm điều đó.

## 9. Quy trình phân loại nhanh trong công việc

Khi gặp một công nghệ hoặc đoạn mã mới, có thể đi qua quy trình sau:

1. **Xác định đối tượng đang phân loại**: một đoạn mã, toàn bộ ngôn ngữ, hay một API?
2. **Đọc điều người dùng phải cung cấp**: mục tiêu, quy tắc, ràng buộc hay từng bước thao tác?
3. **Tìm thành phần thực thi**: thư viện, query planner, interpreter, solver hay controller?
4. **Đọc hợp đồng về thứ tự và tác dụng phụ**: engine được tối ưu những gì, và phải giữ nguyên những gì?
5. **Kiểm tra cách lỗi và kết quả được biểu diễn**: lỗi cú pháp, lỗi ràng buộc, không có nghiệm, xung đột trạng thái hay lỗi khi thực thi?
6. **Đưa ra kết luận theo đúng cấp độ**: ví dụ “đây là đoạn mã mang phong cách khai báo trong Java, dùng API Stream”, thay vì nói “Java là ngôn ngữ khai báo”.

Cách diễn đạt theo cấp độ giúp trao đổi kỹ thuật chính xác hơn và tránh tranh luận chỉ dựa trên tên gọi.

## Kết luận

Ba khái niệm khác nhau ở cấp độ phân tích:

- **Phong cách khai báo** mô tả cách một đoạn mã diễn đạt kết quả hoặc quy tắc.
- **Ngôn ngữ khai báo** có cú pháp và ngữ nghĩa được thiết kế để mô tả truy vấn, quan hệ, ràng buộc hoặc trạng thái; engine diễn giải mô tả đó.
- **API có vẻ khai báo** là giao diện thư viện có thể giúp người dùng diễn đạt ý định theo cách khai báo, nhưng phải xem hợp đồng thực thi mới biết mức độ khai báo thực sự.

Khi đánh giá, hãy hỏi người viết đang mô tả điều gì, ai chọn cách thực thi, thứ tự nào được bảo đảm và tác dụng phụ được quản lý ra sao. Những câu hỏi này hữu ích hơn việc chỉ nhìn vào cú pháp hoặc tên công nghệ.
