# Cú pháp biểu diễn và ngữ nghĩa xác định ý nghĩa chương trình

Một chương trình có thể được viết bằng SQL, Java Stream, ngôn ngữ logic, ngôn ngữ ràng buộc hoặc một tệp cấu hình. Các hình thức này trông rất khác nhau, nhưng đều cần trả lời hai câu hỏi: **cấu trúc được viết có hợp lệ theo quy tắc của ngôn ngữ không, và cấu trúc đó có ý nghĩa gì khi được thực thi hoặc diễn giải?** Câu hỏi thứ nhất thuộc về cú pháp (*syntax*); câu hỏi thứ hai thuộc về ngữ nghĩa (*semantics*).

Cú pháp quy định cách biểu diễn một yêu cầu bằng từ khóa, biểu thức, cấu trúc dữ liệu và quy tắc kết hợp. Ngữ nghĩa xác định ý nghĩa của biểu diễn ấy: dữ liệu nào được chọn, phép biến đổi nào xảy ra, lời giải nào được chấp nhận hoặc trạng thái hệ thống nào cần đạt tới. Một câu lệnh có thể đúng cú pháp nhưng sai ý nghĩa nghiệp vụ; ngược lại, một ý tưởng đúng về nghiệp vụ vẫn không thể chạy nếu được viết bằng cú pháp không hợp lệ.

Trong lập trình khai báo, phân biệt hai lớp này đặc biệt quan trọng. Người viết mô tả kết quả, quy tắc, quan hệ hoặc trạng thái mong muốn. Để hiểu chương trình, ta phải biết cả cách ngôn ngữ biểu diễn đặc tả lẫn những bảo đảm ngữ nghĩa mà engine cung cấp.

## 1. Cú pháp là hình thức biểu diễn

Cú pháp là tập hợp quy tắc xác định những chuỗi ký hiệu nào được xem là một biểu thức hay chương trình hợp lệ. Các quy tắc đó bao gồm cách viết từ khóa, tên, dấu phân cách, toán tử, cấu trúc lồng nhau và thứ tự các thành phần.

Ví dụ, SQL thường dùng `SELECT`, `FROM` và `WHERE` để biểu diễn một truy vấn:

```sql
SELECT name
FROM customers
WHERE active = TRUE;
```

Nếu bỏ từ khóa `FROM` hoặc đặt dấu chấm phẩy, dấu ngoặc không đúng vị trí theo ngữ pháp của hệ quản trị đang dùng, câu truy vấn có thể bị từ chối ngay ở bước phân tích cú pháp.

Một tệp cấu hình cũng có cú pháp. YAML dùng thụt lề để biểu diễn cấu trúc lồng nhau:

```yaml
service:
  name: catalog
  replicas: 3
```

Nếu thụt lề sai, parser có thể không đọc được cấu trúc dự kiến. Tuy nhiên, việc parser chấp nhận tệp chỉ chứng minh rằng văn bản phù hợp với cú pháp YAML; nó chưa chứng minh `replicas` là trường hợp lệ của ứng dụng hoặc giá trị `3` có ý nghĩa phù hợp với nền tảng.

### 1.1. Từ ký tự đến cấu trúc cú pháp

Một bộ phân tích thường xử lý văn bản qua nhiều lớp khái quát:

1. **Ký tự và token:** nhận diện tên, số, chuỗi, từ khóa, dấu ngoặc và toán tử.
2. **Ngữ pháp:** kiểm tra các token có kết hợp thành biểu thức hợp lệ theo quy tắc của ngôn ngữ hay không.
3. **Cấu trúc cú pháp:** xây dựng biểu diễn có cấu trúc, thường là cây cú pháp trừu tượng (*Abstract Syntax Tree*, AST).
4. **Kiểm tra ngữ cảnh tĩnh:** kiểm tra tên có được khai báo không, kiểu có tương thích không, trường có tồn tại trong schema không và các quy tắc tĩnh khác có được thỏa mãn không.

Ví dụ, biểu thức `price * quantity + shipping` có thể được biểu diễn thành cây trong đó phép cộng ở nút trên cùng, còn phép nhân là một nhánh con:

```text
          (+)
         /   \
       (*)  shipping
      /   \
   price quantity
```

Cây này thể hiện cấu trúc và độ ưu tiên của phép toán. Nó giúp compiler hoặc engine xử lý biểu thức mà không cần thao tác trực tiếp trên chuỗi ký tự ban đầu.

### 1.2. Cú pháp cụ thể và cú pháp trừu tượng

Cú pháp cụ thể (*concrete syntax*) là hình thức văn bản mà người dùng nhìn thấy, bao gồm từ khóa, dấu ngoặc, dấu phẩy và cách trình bày. Cú pháp trừu tượng (*abstract syntax*) chỉ giữ cấu trúc có ý nghĩa đối với việc xử lý, bỏ qua nhiều chi tiết trình bày.

Hai câu truy vấn có thể khác cách xuống dòng hoặc khoảng trắng nhưng tạo ra cùng cấu trúc cú pháp. Tương tự, một DSL có thể cho phép nhiều cách viết tương đương rồi chuẩn hóa chúng thành cùng một AST. Vì vậy, không nên đồng nhất ý nghĩa chương trình với hình thức trình bày văn bản.

### 1.3. DSL và cấu hình cũng có ngữ pháp

Ngôn ngữ chuyên biệt (*domain-specific language*, DSL) được thiết kế cho một miền như truy vấn, định tuyến, xây dựng giao diện hoặc mô tả quy trình. DSL có thể là ngôn ngữ độc lập hoặc là một API tạo cấu trúc khai báo bên trong ngôn ngữ tổng quát.

Một DSL tốt thường giới hạn cách biểu diễn để người dùng nói trực tiếp bằng khái niệm của miền. Chẳng hạn, cấu hình triển khai có thể có trường `replicas`, còn DSL truy vấn có thể có phép `filter` hoặc `groupBy`. Các từ và trường đó chỉ có ý nghĩa khi được định nghĩa bởi schema, thư viện hoặc engine tương ứng.

## 2. Ngữ nghĩa xác định chương trình có nghĩa gì

Ngữ nghĩa (*semantics*) mô tả cách diễn giải một cấu trúc chương trình thành hành vi hoặc kết quả. Cùng một cú pháp có thể mang ý nghĩa khác nhau trong hai ngôn ngữ; một cú pháp hợp lệ cũng có thể được diễn giải khác nhau tùy phiên bản, schema hoặc môi trường thực thi.

Có thể hình dung luồng xử lý tổng quát như sau:

```text
Văn bản chương trình / cấu hình
              |
              v
       Phân tích cú pháp
              |
              v
       AST / cấu trúc dữ liệu
              |
              v
 Kiểm tra tên, kiểu, schema, quy tắc
              |
              v
    Diễn giải theo ngữ nghĩa
              |
              v
 Kết quả, lời giải hoặc trạng thái
```

Đây là mô hình khái quát. Một số hệ thống diễn giải trực tiếp cấu trúc, một số biên dịch sang dạng trung gian, còn một số liên tục đối chiếu trạng thái. Điểm chung là cấu trúc cú pháp phải được gắn với một quy tắc diễn giải xác định.

### 2.1. Ngữ nghĩa mô tả kết quả theo nghĩa toán học

Một cách nhìn là ánh xạ biểu thức hoặc chương trình sang giá trị, tập kết quả, quan hệ hay trạng thái. Đây là tinh thần của ngữ nghĩa chỉ định (*denotational semantics*): mô tả ý nghĩa của cấu trúc bằng một đối tượng toán học.

Ví dụ, một truy vấn lọc có thể được hiểu là phép biến đổi từ một quan hệ đầu vào sang quan hệ chỉ chứa các dòng thỏa điều kiện. Một mô hình ràng buộc có thể được hiểu là tập tất cả phép gán biến thỏa mãn các điều kiện. Một cấu hình desired state có thể được hiểu là trạng thái đích mà bộ điều khiển cần hướng tới.

Cách nhìn này phù hợp với tư duy khai báo vì nó tập trung vào điều kiện xác định kết quả. Ta có thể hỏi hai biểu thức có tương đương không bằng cách so sánh ý nghĩa mà chúng biểu đạt, dù cách viết và chiến lược thực thi khác nhau.

### 2.2. Ngữ nghĩa mô tả các bước diễn giải

Một cách nhìn khác mô tả cách một cấu trúc được đánh giá qua các quy tắc chuyển trạng thái. Đây là tinh thần của ngữ nghĩa thao tác (*operational semantics*). Ví dụ, một pipeline Stream được kích hoạt khi có thao tác kết thúc; engine lấy phần tử từ nguồn và áp dụng các phép toán theo ngữ nghĩa của pipeline.

Mô tả thao tác hữu ích để hiểu thời điểm đánh giá, thứ tự xử lý, tính lười, trạng thái trung gian và tác dụng phụ. Dù chương trình được viết theo phong cách khai báo, vẫn cần biết engine thực hiện và quan sát nó như thế nào.

### 2.3. Ngữ nghĩa qua điều kiện đúng và sai

Ngữ nghĩa tiên đề (*axiomatic semantics*) mô tả hành vi bằng các mệnh đề về trạng thái trước và sau khi thực hiện. Một dạng quen thuộc là bộ ba Hoare:

```text
{P}  chương_trình  {Q}
```

Trong đó `P` là điều kiện trước, `Q` là điều kiện sau. Ví dụ, nếu `P` nói số lượng hàng trong kho không âm và thao tác bán chỉ được phép khi còn đủ hàng, `Q` có thể khẳng định số lượng sau giao dịch vẫn không âm. Cách mô tả này giúp kiểm tra chương trình có bảo toàn các bất biến hay không.

Ba cách nhìn trên phục vụ các mục đích khác nhau: ngữ nghĩa chỉ định nhấn mạnh ý nghĩa trừu tượng, ngữ nghĩa thao tác giải thích cách diễn giải diễn ra, còn ngữ nghĩa tiên đề hỗ trợ lập luận về tính đúng đắn. Một hệ thống thực tế có thể cần kết hợp cả ba.

## 3. Cú pháp hợp lệ chưa chắc có ngữ nghĩa đúng

Các lỗi thường xuất hiện ở những lớp khác nhau. Phân biệt chúng giúp xác định nguyên nhân và chọn cách kiểm tra phù hợp.

| Lớp kiểm tra | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| Từ vựng và cú pháp | Các ký hiệu có tạo thành cấu trúc hợp lệ không? | Thiếu dấu ngoặc, sai từ khóa, YAML thụt lề sai. |
| Tên và kiểu | Tên có tồn tại, kiểu dữ liệu có tương thích không? | Dùng cột không có trong bảng, so sánh số với kiểu không được hỗ trợ. |
| Schema và quy tắc miền | Cấu trúc có được hệ thống chấp nhận không? | Tệp YAML hợp lệ nhưng khai báo trường không tồn tại hoặc số bản sao âm. |
| Ngữ nghĩa khi chạy | Chương trình thực sự tạo ra kết quả nào? | Truy vấn lọc sai trạng thái nghiệp vụ hoặc pipeline bỏ sót phần tử. |
| Yêu cầu vận hành | Tác động và hiệu năng có đáp ứng mục tiêu không? | Cấu hình không hội tụ, truy vấn quá chậm hoặc tác vụ gửi thông báo lặp. |

Ví dụ, câu SQL sau có thể đúng cú pháp và đúng kiểu:

```sql
SELECT *
FROM orders
WHERE status = 'PAID';
```

Nhưng nếu nghiệp vụ định nghĩa doanh thu chỉ gồm đơn đã thanh toán và chưa bị hoàn tiền, điều kiện trên chưa đủ. Truy vấn thực thi thành công nhưng không biểu đạt đầy đủ ý định. Đây là vấn đề của đặc tả và ngữ nghĩa nghiệp vụ, không phải lỗi parser.

Tương tự, YAML sau là cấu trúc hợp lệ:

```yaml
service:
  name: catalog
  replicas: -2
```

Parser có thể đọc được số nguyên `-2`. Nhưng schema hoặc quy tắc miền của nền tảng có thể yêu cầu số bản sao không âm. Cú pháp YAML không tự định nghĩa quy tắc đó.

## 4. Ngữ nghĩa trong các mô hình khai báo phổ biến

Mỗi hệ sinh thái có một mô hình ý nghĩa riêng. Hiểu các quy tắc quan trọng giúp tránh suy diễn từ hình thức cú pháp.

### 4.1. SQL: truy vấn có ngữ nghĩa quan hệ và quy tắc riêng của SQL

SQL cho phép mô tả tập dòng cần lấy hoặc biến đổi. Tuy nhiên, ngữ nghĩa thực tế của SQL có một số đặc điểm cần nhớ:

- **Bag semantics:** nhiều phép toán SQL giữ các dòng trùng lặp. `SELECT` không có `DISTINCT` không mặc nhiên loại bản ghi trùng.
- **Thứ tự:** kết quả không có thứ tự được bảo đảm nếu không dùng `ORDER BY`. Kế hoạch truy vấn có thể thay đổi thứ tự tình cờ quan sát được.
- **NULL và logic ba giá trị:** phép so sánh với `NULL` thường cho kết quả `UNKNOWN`, không phải `TRUE` hoặc `FALSE`. Vì vậy, `column = NULL` không phải cách kiểm tra giá trị thiếu; cần dùng `IS NULL`.
- **Nhóm và tổng hợp:** `GROUP BY`, `HAVING` và các hàm tổng hợp có quy tắc riêng về nhóm, giá trị thiếu và dòng đầu vào.
- **Giao dịch và khả năng nhìn thấy dữ liệu:** kết quả còn phụ thuộc vào mức cô lập giao dịch, snapshot và dữ liệu mà câu lệnh được phép quan sát.

Ví dụ:

```sql
SELECT DISTINCT customer_id
FROM orders
WHERE shipped_at IS NULL
ORDER BY customer_id;
```

Ở đây, `DISTINCT` yêu cầu loại giá trị khách hàng trùng trong kết quả, `IS NULL` kiểm tra trường chưa có giá trị, còn `ORDER BY` xác định thứ tự đầu ra. Mỗi từ khóa gắn với một quy tắc ngữ nghĩa cụ thể; chỉ đọc câu lệnh như một câu tiếng Anh sẽ dễ bỏ sót các quy tắc này.

### 4.2. Java Stream: pipeline, đánh giá lười và thứ tự

Java Stream biểu diễn một chuỗi phép toán trên nguồn dữ liệu. Các thao tác trung gian như `filter`, `map` và `distinct` thường không xử lý ngay khi được gọi; chúng tạo pipeline. Thao tác kết thúc như `toList`, `count` hoặc `forEach` kích hoạt việc duyệt nguồn.

```java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .distinct()
    .sorted()
    .toList();
```

Ý nghĩa của pipeline là lấy các đơn đã thanh toán, chuyển thành tên khách hàng, loại tên trùng, sắp xếp rồi thu kết quả thành danh sách. Engine có thể tối ưu cách phối hợp các thao tác trong phạm vi ngữ nghĩa Stream, nhưng không được tùy tiện làm thay đổi kết quả mà chương trình được bảo đảm.

Một số điểm ngữ nghĩa cần chú ý:

- Stream thường được tiêu thụ một lần; không thể tùy ý dùng lại cùng một stream sau thao tác kết thúc.
- Thứ tự gặp (*encounter order*) phụ thuộc nguồn và pipeline. Không phải mọi nguồn đều có thứ tự; các thao tác song song cũng có quy tắc riêng về việc giữ thứ tự.
- Các thao tác như `sorted` và `distinct` có thể cần trạng thái hoặc xử lý nhiều phần tử trước khi phát ra kết quả.
- Lambda có tác dụng phụ hoặc sửa trạng thái dùng chung có thể làm hành vi khó dự đoán, nhất là khi xử lý song song. Nên ưu tiên phép biến đổi không tác dụng phụ và tuân thủ yêu cầu không can thiệp vào nguồn trong lúc xử lý.

Vì vậy, hiểu ngữ nghĩa Stream đòi hỏi biết thời điểm đánh giá, đặc tính của nguồn và bảo đảm của từng phép toán, chứ không chỉ biết tên các method.

### 4.3. Logic: ý nghĩa của sự kiện và quy tắc

Trong lập trình logic, một chương trình thường gồm các sự kiện và quy tắc. Một truy vấn hỏi quan hệ nào có thể được suy ra từ chúng.

```prolog
parent(mai, an).
parent(an, binh).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).

?- grandparent(mai, Who).
```

Về mặt ý nghĩa, các sự kiện khẳng định quan hệ `parent`; quy tắc nói rằng `X` là ông/bà của `Z` nếu tồn tại `Y` sao cho `X` là cha/mẹ của `Y` và `Y` là cha/mẹ của `Z`. Truy vấn tìm các giá trị `Who` làm cho quan hệ đúng.

Với một số ngôn ngữ logic kiểu Datalog hoặc tập quy tắc Horn xác định, có thể diễn giải chương trình qua mô hình nhỏ nhất thỏa các sự kiện và quy tắc. Tuy nhiên, các hệ Prolog thực tế còn có thứ tự mệnh đề, thứ tự mục tiêu, chiến lược tìm kiếm và các tính năng thủ tục. Do đó, không nên suy ra rằng mọi chương trình logic đều có hành vi thực thi không phụ thuộc thứ tự.

### 4.4. Constraint: ngữ nghĩa là tập nghiệm thỏa ràng buộc

Một mô hình ràng buộc xác định biến, miền giá trị và các điều kiện mà phép gán phải thỏa mãn. Ngữ nghĩa của mô hình có thể xem là tập tất cả phép gán hợp lệ.

Ví dụ:

```text
x, y là số nguyên trong [0, 9]
x + y = 10
x < y
```

Các nghiệm là những cặp giá trị thỏa mãn cả ba điều kiện. Nếu thêm hàm mục tiêu, chẳng hạn tối thiểu hóa `x + 2*y`, bài toán chuyển từ tìm một nghiệm khả thi sang tìm nghiệm tối ưu theo tiêu chí đó. Cần phân biệt rõ:

- **Khả thi:** có ít nhất một phép gán thỏa mãn ràng buộc.
- **Không khả thi:** không có phép gán nào thỏa mãn tất cả điều kiện.
- **Tối ưu:** tìm phép gán khả thi tốt nhất theo hàm mục tiêu đã nêu.

Một solver có thể tìm một nghiệm, tất cả nghiệm hoặc chứng minh không có nghiệm, tùy API và yêu cầu. Cú pháp khai báo không tự quyết định kết quả nào được trả về; hợp đồng ngữ nghĩa của solver và lời gọi cụ thể mới xác định điều đó.

### 4.5. Desired state: cấu hình được hiểu qua trạng thái và vòng lặp đối chiếu

Trong mô hình desired state, tệp cấu hình mô tả trạng thái mà người dùng muốn hệ thống đạt tới. Bộ điều khiển quan sát trạng thái hiện tại, so sánh với trạng thái mong muốn rồi thực hiện thay đổi để giảm sai lệch.

```yaml
deployment:
  name: catalog
  image: example/catalog:v3
  replicas: 3
```

Ý nghĩa của cấu hình phụ thuộc vào schema và bộ điều khiển hiểu nó. `replicas: 3` có thể yêu cầu duy trì ba bản sao sẵn sàng theo định nghĩa của nền tảng; nó không có nghĩa là parser YAML tự tạo ba tiến trình.

Ngữ nghĩa ở đây thường mang tính hội tụ theo thời gian. Sau khi áp dụng cấu hình, trạng thái thực tế có thể chưa khớp ngay vì tài nguyên cần được tạo, tải ảnh hoặc chờ kiểm tra sức khỏe. Bộ điều khiển tiếp tục đối chiếu. Nếu cấu hình bị xóa, tài nguyên được sửa thủ công hoặc một lần triển khai thất bại, vòng lặp có thể tiếp tục sửa sai lệch hoặc báo lỗi theo chính sách của hệ thống.

Các chi tiết như giá trị mặc định, trường bị bỏ qua, trường có giá trị `null`, phiên bản API và chính sách cập nhật đều có thể làm thay đổi ý nghĩa cấu hình. Cần đọc schema và hợp đồng của controller thay vì chỉ dựa vào tên trường.

## 5. Ngữ nghĩa phụ thuộc vào ngữ cảnh thực thi

Ý nghĩa chương trình không phải lúc nào cũng chỉ phụ thuộc vào văn bản nguồn. Nhiều yếu tố môi trường tham gia vào việc diễn giải:

- **Schema và dữ liệu:** tên cột, kiểu, ràng buộc, dữ liệu hiện tại và quyền truy cập.
- **Phiên bản ngôn ngữ hoặc thư viện:** cú pháp mới, quy tắc mặc định hoặc hành vi API có thể thay đổi giữa phiên bản.
- **Thiết lập runtime:** múi giờ, locale, collation, encoding, chế độ số học và cấu hình engine.
- **Mức nhất quán:** snapshot dữ liệu, isolation level, thứ tự sự kiện và thời điểm quan sát.
- **Schema cấu hình và controller:** phiên bản API, giá trị mặc định, chính sách rollout và bộ điều khiển đang quản lý tài nguyên.

Ví dụ, so sánh chuỗi có thể cho kết quả khác khi collation khác nhau; diễn giải thời điểm có thể lệch khi múi giờ không được xác định; cùng một tệp cấu hình có thể được chấp nhận hoặc từ chối tùy phiên bản schema. Khi cần tái lập kết quả, nên ghi nhận các yếu tố môi trường có ảnh hưởng.

## 6. Tương đương ngữ nghĩa và tối ưu hóa

Hai biểu thức có thể khác cú pháp nhưng mang cùng ý nghĩa. Ngược lại, hai biểu thức trông gần giống nhau có thể khác kết quả vì một chi tiết ngữ nghĩa nhỏ.

Ví dụ, trong SQL:

```sql
SELECT customer_id FROM orders;
```

và

```sql
SELECT DISTINCT customer_id FROM orders;
```

không tương đương khi có nhiều đơn hàng của cùng một khách hàng. Truy vấn thứ hai loại các giá trị trùng; truy vấn thứ nhất giữ chúng.

Trong tối ưu hóa, engine có thể đổi kế hoạch thực thi nếu sự thay đổi bảo toàn ngữ nghĩa được quy định. Ví dụ, hệ quản trị cơ sở dữ liệu có thể đổi thứ tự join hoặc chọn chỉ mục khác. Với Java Stream, runtime có thể phối hợp phép toán nhưng vẫn phải tôn trọng các bảo đảm về kết quả và thứ tự theo đặc tả. Một phép tối ưu không hợp lệ nếu nó loại bỏ tác dụng phụ có thể quan sát hoặc thay đổi kết quả mà hợp đồng ngôn ngữ yêu cầu giữ nguyên.

Khi đánh giá hai cách viết có tương đương không, cần xét toàn bộ điều kiện liên quan: giá trị trùng, `NULL`, thứ tự, lỗi, tác dụng phụ, tính xác định và trạng thái bên ngoài. Chỉ so sánh vài đầu vào mẫu có thể bỏ sót khác biệt.

## 7. Kiểm thử và kiểm chứng ngữ nghĩa

Kiểm tra cú pháp là bước đầu. Để xác nhận ý nghĩa, cần kiểm tra hành vi theo các quy tắc mà đặc tả yêu cầu.

### 7.1. Kiểm thử ví dụ và trường hợp biên

Chọn dữ liệu đại diện, dữ liệu rỗng, dữ liệu trùng, giá trị `NULL`, giá trị biên và trường hợp không có nghiệm. Xác định trước kết quả kỳ vọng dựa trên ngữ nghĩa, rồi so sánh kết quả engine trả về.

### 7.2. Kiểm thử thuộc tính và bất biến

Thay vì chỉ kiểm tra một đầu ra cố định, có thể kiểm tra thuộc tính phải luôn đúng. Ví dụ, kết quả của truy vấn có `DISTINCT` không chứa khóa trùng; mọi lịch phân công đều không có ca chồng lấn; số bản sao mong muốn không âm; mọi lời giải của solver đều thỏa tất cả ràng buộc.

### 7.3. Kiểm thử tương đương và vi sai

Nếu có hai cách viết được cho là tương đương, chạy chúng trên nhiều bộ dữ liệu và so sánh kết quả theo đúng hợp đồng. Với SQL, phải so sánh cả số lần xuất hiện của dòng nếu bag semantics có liên quan, không chỉ so sánh tập giá trị. Với pipeline, cần kiểm tra thứ tự nếu thứ tự là một phần của yêu cầu.

### 7.4. Kiểm thử tác dụng phụ và hành vi vận hành

Kiểm tra chương trình có thay đổi đúng tài nguyên được phép, giao dịch có giữ bất biến khi lỗi, thao tác chạy lại có tạo tác động trùng hay không và controller có hội tụ khi trạng thái thực tế bị lệch hay không. Đo hiệu năng trên dữ liệu gần với thực tế để nhận ra chi phí của kế hoạch thực thi.

### 7.5. Dùng công cụ quan sát phù hợp

Tùy hệ sinh thái, công cụ hữu ích có thể là:

- Parser, formatter, type checker hoặc schema validator để kiểm tra hình thức và tính hợp lệ tĩnh.
- `EXPLAIN` hoặc công cụ tương đương để xem kế hoạch truy vấn SQL.
- Unit test, property-based test và log để quan sát pipeline hoặc hàm biến đổi.
- Solver status, nghiệm trả về và chứng nhận khả thi/không khả thi để kiểm tra mô hình ràng buộc.
- Trạng thái tài nguyên, sự kiện và log controller để hiểu quá trình reconciliation.

Không có một công cụ duy nhất chứng minh mọi khía cạnh của chương trình. Cần ghép công cụ với câu hỏi ngữ nghĩa đang cần xác nhận.

## 8. Quy trình đọc một đặc tả khai báo

Khi gặp một truy vấn, pipeline, mô hình logic hoặc tệp cấu hình, hãy lần lượt làm rõ:

1. **Xác định ngôn ngữ và phiên bản:** đây là SQL của hệ quản trị nào, API Stream nào, dialect logic nào hay schema cấu hình phiên bản nào?
2. **Đọc cấu trúc cú pháp:** nhận diện biểu thức, thành phần, phạm vi lồng nhau và thứ tự kết hợp.
3. **Kiểm tra tên, kiểu và schema:** mọi bảng, cột, biến, method và trường cấu hình có hợp lệ không?
4. **Diễn giải ý nghĩa:** đầu vào nào được xét, điều kiện nào phải đúng, kết quả hoặc tập nghiệm có hình dạng gì?
5. **Xác định bảo đảm:** thứ tự, tính duy nhất, giá trị thiếu, tính nhất quán, lỗi và tác dụng phụ được quy định ra sao?
6. **Xem xét môi trường:** dữ liệu, cấu hình runtime, quyền truy cập và phiên bản engine có ảnh hưởng không?
7. **Kiểm chứng:** chọn ví dụ, bất biến, công cụ quan sát và phép đo phù hợp với các yêu cầu đó.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hiểu đúng |
| --- | --- |
| Parser chấp nhận nghĩa là chương trình đúng. | Parser chỉ xác nhận một phần tính hợp lệ; kiểu, schema, quy tắc nghiệp vụ và hành vi chạy còn phải được kiểm tra. |
| YAML hoặc JSON tự định nghĩa ý nghĩa của trường. | Chúng định nghĩa cú pháp dữ liệu; schema và ứng dụng quyết định ý nghĩa của các trường. |
| Hai truy vấn nhìn gần giống nhau thì tương đương. | `DISTINCT`, `NULL`, thứ tự và nhiều quy tắc khác có thể làm kết quả khác nhau. |
| SQL luôn trả về cùng thứ tự dòng. | Chỉ có thứ tự được bảo đảm khi truy vấn yêu cầu `ORDER BY` phù hợp. |
| Java Stream luôn chạy ngay khi gọi `filter` hoặc `map`. | Các thao tác trung gian thường tạo pipeline; thao tác kết thúc mới kích hoạt xử lý. |
| Mô hình ràng buộc luôn trả về nghiệm tốt nhất. | Solver có thể chỉ tìm nghiệm khả thi; tối ưu cần hàm mục tiêu và yêu cầu giải tối ưu. |
| Desired state được áp dụng tức thì. | Controller thường cần nhiều vòng đối chiếu để đạt trạng thái mong muốn. |

## Kết luận

Cú pháp cho biết một đặc tả được biểu diễn bằng cấu trúc nào; ngữ nghĩa cho biết cấu trúc ấy có ý nghĩa gì và những hành vi nào được bảo đảm. Với lập trình khai báo, ta cần hiểu cách ngôn ngữ biểu diễn điều kiện, quan hệ, tập nghiệm hoặc trạng thái đích, đồng thời nắm các quy tắc diễn giải của engine.

Khi phân biệt được cú pháp, kiểm tra tĩnh, ngữ nghĩa và ngữ cảnh thực thi, ta sẽ đọc chính xác hơn các truy vấn SQL, pipeline Java Stream, quy tắc logic, mô hình constraint và cấu hình desired state. Ta cũng có cơ sở để đánh giá một phép tối ưu có bảo toàn ý nghĩa hay không và thiết kế kiểm thử đúng vào những bảo đảm mà chương trình cần có.
