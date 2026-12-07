# Lọc (filter) theo điều kiện mà không sửa nguồn

Một ứng dụng quản lý đơn hàng cần lấy ra những đơn **đã thanh toán** có tổng tiền từ một ngưỡng nhất định. Cách làm quen thuộc là duyệt danh sách, tìm các phần tử đủ điều kiện rồi loại bỏ những phần tử còn lại. Nhưng **loại bỏ phần tử khỏi danh sách đang được dùng chung** có thể làm thay đổi dữ liệu ở những phần khác của chương trình: màn hình hiển thị mất đơn hàng, báo cáo không còn đủ bản ghi hoặc phép kiểm tra tiếp theo phụ thuộc vào thứ tự đã sửa.

Trong lập trình hàm, chúng ta diễn đạt yêu cầu bằng phép **filter**: nhận một tập hợp và một **predicate** (hàm trả đúng/sai), rồi **tạo kết quả chứa những phần tử thỏa điều kiện mà không sửa tập hợp đầu vào**. Việc lọc trở thành một phép *biến đổi dữ liệu*, không phải hành động phá bỏ phần tử của nguồn.

Bài này thuộc chương **Biến đổi tập hợp** của module **FUNCTIONAL_PROGRAMMING**. Ta liên hệ phép filter với **pure function, immutability, higher-order functions, hợp thành predicate, lazy evaluation và quản lý tác dụng phụ**. Ví dụ chính sử dụng **Java 8+** và **TypeScript/JavaScript** để phân biệt rõ: *nguồn không bị sửa*, *kết quả là một collection mới*, và *bản thân các phần tử có thể vẫn là cùng những object được tham chiếu*.

> **Ý chính:** Filter chọn phần tử, **không biến đổi phần tử**, **không xóa phần tử khỏi nguồn** và **không tự làm bất biến sâu các object**. Muốn đạt được những bảo đảm mạnh hơn, phải thiết kế thêm kiểu dữ liệu, ownership, snapshot và hợp đồng callback.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa filter qua một predicate **T → boolean** và mô tả kết quả theo thứ tự phần tử.
2. Phân biệt **lọc tạo collection mới** với **xóa/sửa trực tiếp** nguồn bằng remove, removeIf, splice hoặc các thao tác tương tự.
3. Viết filter trong Java bằng **Stream.filter(...).collect(Collectors.toList())** và trong TypeScript bằng **Array.filter(...)**.
4. Giải thích vai trò của **hàm bậc cao** và vì sao predicate nên thuần túy, ổn định với cùng đầu vào.
5. Phân biệt **không sửa cấu trúc collection nguồn** với **bất biến của phần tử** và **bản sao sâu**.
6. Hiểu thứ tự, phần tử trùng, kết quả rỗng, trường hợp tất cả thỏa và chi phí duyệt lọc.
7. Giải thích **tính lazy của Java Stream.filter** và sự đánh giá ngay của JavaScript Array.filter.
8. Xây các phép lọc kết hợp **AND/OR/NOT**, giải thích short-circuit và tránh tác dụng phụ không mong muốn.
9. So sánh filter với **find, some, every, anyMatch, allMatch, count**, đồng thời nhận diện nơi cần dừng sớm.
10. Kiểm thử rằng **nguồn không thay đổi**, kết quả đúng, predicate được dùng theo hợp đồng và dữ liệu từ bên ngoài được validate.

## 1. Filter giải quyết vấn đề gì?

### 1.1. Bài toán lọc tập hợp

Cho danh sách các số:

~~~text
Nguồn:   [ -3, 4, 0, 7, -2, 8 ]
Điều kiện: x > 0
Kết quả: [ 4, 7, 8 ]
Nguồn sau lọc: [ -3, 4, 0, 7, -2, 8 ]  (không đổi)
~~~

Ta chỉ **chọn** phần tử 4, 7, 8; không tính một phần tử mới từ từng số, không chèn phần tử khác và không sửa danh sách cũ.

### 1.2. Diễn đạt bằng hàm

Ta có:

\[
\operatorname{filter}(p,[x_1,x_2,\ldots,x_n])
= [\,x_i\mid p(x_i)=\mathrm{true}\,]
\]

Trong đó **p: T → boolean** là predicate; các phần tử được chọn theo thứ tự xuất hiện trong nguồn, với các collection có thứ tự và phép lọc ổn định như Array.filter hoặc Java Stream tuần tự có encounter order.

Điều kiện có thể diễn đạt bằng lời:

> Đối với mỗi phần tử của nguồn, kiểm tra p. Giữ phần tử nếu p đúng; bỏ qua phần tử trong **kết quả** nếu p sai. Không có bước xóa phần tử khỏi **nguồn**.

### 1.3. Ví dụ TypeScript đầu tiên

~~~typescript
const source: ReadonlyArray<number> = [-3, 4, 0, 7, -2, 8];
const positive = (n: number): boolean => n > 0;

const selected = source.filter(positive);

console.log(selected); // [4, 7, 8]
console.log(source);   // [-3, 4, 0, 7, -2, 8]
~~~

**Array.filter** là một *higher-order function (HOF)* vì nó **nhận một hàm** positive như tham số. Nó trả mảng mới chứa những phần tử có predicate trả giá trị truthy. Trong tài liệu này, ta dùng predicate **trả boolean thực sự** để lập luận về điều kiện rõ ràng.

### 1.4. Ví dụ Java 8 đầu tiên

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> source =
    Arrays.asList(-3, 4, 0, 7, -2, 8);

List<Integer> selected = source.stream()
    .filter(n -> n > 0)
    .collect(Collectors.toList());

System.out.println(selected); // [4, 7, 8]
System.out.println(source);   // [-3, 4, 0, 7, -2, 8]
~~~

Ở đây **Stream.filter** định nghĩa một bước lọc; **collect** mới kích hoạt duyệt Stream và tạo List kết quả. Java không gọi selected là một view trực tiếp của source; đó là kết quả collection sau terminal operation.

### 1.5. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
    A["Nguồn: -3, 4, 0, 7, -2, 8"] --> B["Filter: n > 0"]
    B --> C["Kết quả: 4, 7, 8"]
    A --> D["Nguồn giữ nguyên"]
~~~

Đường kết quả và đường nguồn là **hai vai trò khác nhau**. Khi thiết kế API, đừng gộp chúng thành “danh sách đã bị lọc” nếu cách nói đó khiến người đọc hiểu là danh sách ban đầu bị thay đổi.

## 2. Từ vòng lặp có mutation đến phép biến đổi không sửa nguồn

### 2.1. Anti-pattern: sửa nguồn trong lúc xử lý

Ví dụ Java:

~~~java
List<Integer> numbers =
    new java.util.ArrayList<Integer>(
        java.util.Arrays.asList(-3, 4, 0, 7, -2, 8)
    );

numbers.removeIf(n -> n <= 0);
System.out.println(numbers); // [4, 7, 8]
~~~

Kết quả được in ra đúng theo tiêu chí lọc, nhưng **numbers đã bị thay đổi trực tiếp**. Nếu một biến khác giữ cùng tham chiếu tới numbers, nó cũng quan sát nguồn đã thay đổi. removeIf hữu ích khi **chủ sở hữu dữ liệu chủ động muốn sửa một collection mutable**; nó không đáp ứng yêu cầu “giữ nguyên nguồn”.

Trong TypeScript/JavaScript, một cách sửa nguồn:

~~~typescript
const numbers = [-3, 4, 0, 7, -2, 8];
numbers.splice(0, 1); // Xóa phần tử ở chỉ số 0 của nguồn.
console.log(numbers); // [4, 0, 7, -2, 8]
~~~

Ở đây splice là thao tác **mutation**. Lọc đúng theo điều kiện bằng những lần splice trong vòng lặp còn dễ sinh lỗi chỉ số khi phần tử dịch chuyển.

### 2.2. Vòng lặp cũng có thể không sửa nguồn

**Không phải cứ dùng for là sai hoặc có side effect lên input**. Ta có thể duyệt nguồn và xây collection mới:

~~~typescript
function filterPositive(
  source: ReadonlyArray<number>
): number[] {
  const result: number[] = [];
  for (const value of source) {
    if (value > 0) {
      result.push(value);
    }
  }
  return result;
}

const source = [-3, 4, 0, 7, -2, 8];
const result = filterPositive(source);
console.log(result); // [4, 7, 8]
console.log(source); // Không đổi.
~~~

**push** ở đây thay đổi **mảng kết quả mới tạo và chỉ thuộc sở hữu cục bộ của hàm**, không sửa source. Sự hiện diện của mutation cục bộ không nhất thiết làm hàm có **tác dụng phụ quan sát được** nếu nó không làm lộ trạng thái trung gian, không sửa input và kết quả chỉ phụ thuộc vào input.

### 2.3. Phân biệt ba thao tác

| Thao tác | Mục tiêu | Có sửa cấu trúc nguồn? | Kiểu kết quả |
| --- | --- | --- | --- |
| **filter** | Chọn phần tử đạt điều kiện | Không, theo hợp đồng Array.filter và pipeline Stream không can thiệp nguồn | Collection các phần tử được chọn |
| **map** | Biến đổi mỗi phần tử thành giá trị khác | Không, khi callback không mutate | Collection các giá trị sau biến đổi |
| **removeIf/splice** | Xóa phần tử khỏi collection đang có | Có | Thay đổi collection/giá trị trả phụ |

Một predicate chỉ nên **trả câu trả lời “giữ hay bỏ”**, còn quá trình xây dựng collection mới thuộc trách nhiệm thuật toán filter.

### 2.4. Lý do việc không sửa nguồn có ích

Khi đầu vào ổn định, các bước khác có thể dùng lại cùng dữ liệu:

~~~typescript
const orders = [
  { id: "A", paid: true },
  { id: "B", paid: false },
  { id: "C", paid: true }
];

const paid = orders.filter(order => order.paid);
const unpaid = orders.filter(order => !order.paid);

console.log(paid.map(o => o.id));   // ["A", "C"]
console.log(unpaid.map(o => o.id)); // ["B"]
console.log(orders.length);        // 3
~~~

Nếu lọc trả kết quả bằng cách xóa item khỏi orders, việc tính nhóm unpaid sau đó có thể thất bại vì nguồn đã mất dữ liệu.

### 2.5. Không sửa nguồn không đồng nghĩa mọi lời gọi filter đều pure

~~~typescript
let checks = 0;

const selected = [2, 3, 4].filter(n => {
  checks++;     // Side effect quan sát được ngoài callback.
  return n > 2;
});
~~~

Mảng nguồn vẫn không đổi, nhưng số lần kiểm tra tăng biến checks. **Callback có effect** khiến toàn bộ phép xử lý không còn thuần túy theo nghĩa không tác dụng phụ quan sát được. Khi cần tính toán có thể suy luận, nên dùng predicate pure.

## 3. Predicate: điều kiện nhận một phần tử và trả boolean

### 3.1. Ký hiệu và chữ ký

~~~typescript
type Predicate<T> = (value: T) => boolean;

const isEven: Predicate<number> =
  n => n % 2 === 0;
~~~

Trong Java:

~~~java
java.util.function.Predicate<Integer> isEven =
    n -> n % 2 == 0;
~~~

Hai cách viết cùng ý tưởng: **điều kiện là một hàm có kiểu**. Đưa hàm ấy vào filter thay vì nhúng logic kiểm tra cùng một biểu thức lặp đi lặp lại trong nhiều vòng for.

### 3.2. Predicate nên thuần túy, xác định

~~~typescript
type Order = Readonly<{
  id: string;
  amountMinor: number;
  paid: boolean;
}>;

const paid: Predicate<Order> = order => order.paid;
const expensive: Predicate<Order> =
  order => order.amountMinor >= 500;
~~~

Nếu một Order snapshot không thay đổi và predicate chỉ đọc nó, cùng đầu vào sẽ cho cùng kết quả. **Bảo đảm ấy nằm ở hành vi và dữ liệu**, không phải do TypeScript gắn nhãn Predicate.

### 3.3. Kết hợp điều kiện bằng AND, OR và NOT

~~~typescript
const paidAndExpensive: Predicate<Order> = order =>
  paid(order) && expensive(order);

const paidOrExpensive: Predicate<Order> = order =>
  paid(order) || expensive(order);

const unpaid: Predicate<Order> = order =>
  !paid(order);
~~~

Mọi predicate đều có cùng kiểu **Order → boolean**, nên có thể thay nhau cung cấp cho Array.filter. AND/OR dùng **short-circuit**; nếu predicate có side effects thì số lần và thứ tự gọi sẽ ảnh hưởng hành vi.

### 3.4. Java 8: Predicate.and, or, negate

~~~java
java.util.function.Predicate<Integer> positive =
    n -> n > 0;
java.util.function.Predicate<Integer> even =
    n -> n % 2 == 0;

java.util.function.Predicate<Integer> positiveEven =
    positive.and(even);

java.util.function.Predicate<Integer> positiveOrEven =
    positive.or(even);

java.util.function.Predicate<Integer> notPositive =
    positive.negate();
~~~

**Predicate.negate()** có trong Java 8; **Predicate.not(predicate)** là API bổ sung từ Java 11. Khi viết ví dụ Java 8, dùng negate() để giữ khả năng biên dịch.

### 3.5. Tên predicate phải khớp đặc tả

**isPaid** nên chỉ diễn đạt trạng thái đã thanh toán, không tự gửi yêu cầu thu tiền. **isMember** nên kiểm tra thông tin thành viên đã được lấy từ nguồn đáng tin, không âm thầm ghi quyền thành viên vào database. Một callback đặt tên như predicate nhưng làm I/O sẽ khiến phép filter khó dự đoán, nhất là khi được lặp lại hoặc chạy song song.

### 3.6. Chú ý điều kiện trên dữ liệu chưa hợp lệ

~~~typescript
function isEligibleAmount(amountMinor: number): boolean {
  return Number.isSafeInteger(amountMinor) &&
    amountMinor >= 500;
}
~~~

Đây là phép kiểm tra giới hạn số cho ví dụ, không phải một hệ thống tiền tệ hoàn chỉnh. Với dữ liệu không đáng tin từ JSON, cần **decode/validate kiểu và miền dữ liệu trước** khi tạo Order có kiểu tin cậy; filter không tự chuyển chuỗi "false" thành boolean false hay đảm bảo số tiền không tràn.

## 4. JavaScript/TypeScript Array.filter: kết quả và hợp đồng

### 4.1. Cú pháp phổ biến

~~~typescript
const source: ReadonlyArray<number> = [1, 2, 3, 4, 5];
const result = source.filter(n => n % 2 === 1);

console.log(result); // [1, 3, 5]
console.log(source); // [1, 2, 3, 4, 5]
~~~

Array.filter được gọi trên source, thực thi đồng bộ theo các vị trí phần tử có mặt của mảng và tạo mảng kết quả mới. Nó **không xóa phần tử** khỏi source.

### 4.2. Callback của Array.filter nhận thêm tham số

Chữ ký ý niệm:

~~~typescript
array.filter((value, index, array) => boolean)
~~~

Trong đó **value** là phần tử hiện tại, **index** là chỉ số trong nguồn, **array** là mảng được gọi filter. Hầu hết predicate miền nên chỉ cần **value**:

~~~typescript
const names = ["Lan", "Mai", "Bình"];

const longerThanThree = names.filter(
  (name, index) => name.length > 3 && index >= 0
);

console.log(longerThanThree); // ["Bình"]
~~~

Điều kiện index >= 0 ở đây dư thừa, chỉ để minh họa callback signature. Nếu cần cùng một predicate dùng cho nhiều API, nên viết hàm chỉ nhận đúng **dữ liệu cần thiết** thay vì phụ thuộc chỉ số mảng.

### 4.3. Filter tạo mảng mới, kể cả khi mọi phần tử phù hợp

~~~typescript
const source = [2, 4, 6];
const result = source.filter(n => n > 0);

console.log(result);          // [2, 4, 6]
console.log(result === source); // false
~~~

Mảng kết quả có thể chứa **cùng các giá trị phần tử**, nhưng là một **mảng khác**. Sự khác nhau về danh tính collection là điều cần phân biệt với tính bằng nhau của nội dung.

### 4.4. Trường hợp không phần tử nào phù hợp

~~~typescript
const selected = [1, 3, 5].filter(n => n % 2 === 0);
console.log(selected);        // []
console.log(selected.length); // 0
~~~

Không tìm thấy kết quả là trường hợp bình thường, không nhất thiết là lỗi. API nên quy định dùng **mảng rỗng**, một kiểu Option/Result hay một thông báo nghiệp vụ tùy mục đích; bản thân filter trả collection kết quả có thể rỗng.

### 4.5. Array.filter không hỗ trợ async predicate theo nghĩa await

~~~typescript
const source = [1, 2, 3];

const wrong = source.filter(async n => n > 1);
// KHÔNG lọc đúng: mỗi callback trả Promise (object truthy).

console.log(wrong); // [1, 2, 3] trong trường hợp này.
~~~

**Array.filter không await Promise**. Nếu cần lọc theo tác vụ bất đồng bộ, phải xác định cách đánh giá, lỗi và concurrency:

~~~typescript
async function filterAsync<T>(
  values: ReadonlyArray<T>,
  accepted: (value: T) => Promise<boolean>
): Promise<T[]> {
  const flags = await Promise.all(
    values.map(value => accepted(value))
  );
  return values.filter((_, index) => flags[index]);
}
~~~

**filterAsync** ở trên khởi động các lời gọi và chờ toàn bộ kết quả, rồi lọc theo index để bảo toàn thứ tự. Nó **không short-circuit**, không giới hạn concurrency và không tự hủy tác vụ khi một Promise reject. Với I/O quy mô lớn cần giải pháp có **rate limit, timeout, cancellation và retry** rõ ràng.

### 4.6. Tránh predicate sửa mảng nguồn

~~~typescript
const data = [1, 2, 3, 4];

// Không nên viết:
// const result = data.filter(value => {
//   data.pop();
//   return value % 2 === 0;
// });
~~~

Mặc dù filter tự nó tạo mảng kết quả, callback lại có quyền tham chiếu tới data và sửa nó. Việc sửa nguồn trong lúc duyệt làm kết quả khó suy luận. **Không mutate mảng được dùng làm source bên trong callback**.

### 4.7. Mảng có sparse holes và hành vi lọc

Trong JavaScript, Array.filter **không gọi callback cho các chỉ số không có phần tử thực sự** (holes) và kết quả có các phần tử được chọn ở những chỉ số liên tục:

~~~javascript
const sparse = [];
sparse[2] = "C";

const selected = sparse.filter(() => true);
console.log(selected); // ["C"]
~~~

Khi xử lý dữ liệu nghiệp vụ, nên ưu tiên mảng thông thường không có holes; ví dụ này nhắc rằng **“mảng có length 3” không nhất thiết chứa ba giá trị**.

## 5. Java 8 Stream.filter: mô tả xử lý rồi mới thực thi

### 5.1. Cú pháp cốt lõi

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> names =
    Arrays.asList("Lan", "Mai", "Binh", "Hoa");

List<String> longNames = names.stream()
    .filter(name -> name.length() >= 4)
    .collect(Collectors.toList());

System.out.println(longNames); // [Binh]
System.out.println(names);     // [Lan, Mai, Binh, Hoa]
~~~

Java Stream cho phép biểu diễn một **pipeline**: stream() tạo nguồn, filter mô tả bước trung gian, còn collect là **terminal operation** kích hoạt đánh giá. Đây là một cách thể hiện **lazy evaluation** ở mức Stream pipeline.

### 5.2. Lọc trên Stream khác với loại bỏ khỏi List

~~~java
List<Integer> original = new java.util.ArrayList<Integer>(
    Arrays.asList(1, 2, 3, 4, 5)
);

List<Integer> even = original.stream()
    .filter(value -> value % 2 == 0)
    .collect(Collectors.toList());

System.out.println(even);     // [2, 4]
System.out.println(original); // [1, 2, 3, 4, 5]
~~~

Sự thay đổi nằm ở **giá trị result**, không ở original. Trái lại:

~~~java
original.removeIf(value -> value % 2 != 0);
System.out.println(original); // [2, 4] — nguồn đã đổi.
~~~

**removeIf** có chỗ dùng hợp lý khi ứng dụng **chủ động sở hữu và muốn sửa List**. Nó không phải lựa chọn thay thế tương đương cho yêu cầu giữ nguyên source.

### 5.3. Java Stream.filter là lazy intermediate operation

~~~java
java.util.stream.Stream<Integer> positive =
    Arrays.asList(-2, 1, 3).stream()
        .filter(value -> {
            System.out.println("checking " + value);
            return value > 0;
        });

System.out.println("pipeline created");

List<Integer> result = positive
    .collect(Collectors.toList());
// Các dòng "checking" chỉ được in khi terminal operation chạy.
~~~

Đoạn này dùng in console để **quan sát tính lazy**, không phải phong cách callback nên dùng trong nghiệp vụ thuần túy. Định nghĩa filter chưa đủ để đánh giá; terminal operation mới kéo dữ liệu qua pipeline.

### 5.4. Pipeline với findFirst hoặc anyMatch có thể dừng sớm

~~~java
java.util.Optional<Integer> firstEven =
    Arrays.asList(1, 3, 4, 6, 8).stream()
        .filter(n -> n % 2 == 0)
        .findFirst();

System.out.println(firstEven.get()); // 4
~~~

Vì **findFirst** chỉ cần phần tử đầu phù hợp trong ordered sequential stream, nó không cần quét toàn bộ nguồn sau khi đã thấy 4. Cần phân biệt điều đó với **collect toàn bộ phần tử**: một phép lọc tạo danh sách đầy đủ thường phải xem mọi phần tử nguồn để quyết định giữ/bỏ.

### 5.5. Một Stream không phải List có thể tái dùng tùy ý

~~~java
java.util.stream.Stream<Integer> stream =
    Arrays.asList(1, 2, 3).stream().filter(n -> n > 1);

System.out.println(stream.count()); // 2

// Không hợp lệ về lifecycle:
// System.out.println(stream.count());
// Stream đã được consume/đóng sau terminal operation.
~~~

Không xây API trả về một Stream rồi ngầm hứa caller có thể dùng nhiều lần như List. Nếu cần chạy nhiều phép lọc độc lập trên cùng List, tạo **mỗi lần một Stream mới từ List nguồn ổn định**.

### 5.6. Collectors.toList và tính mutable

Trong Java 8:

~~~java
List<Integer> result = Arrays.asList(1, 2, 3).stream()
    .filter(n -> n > 1)
    .collect(Collectors.toList());
~~~

**Collectors.toList() không đưa ra bảo đảm đặc thù về loại List, tính mutable, serializability hoặc thread-safety của kết quả**. Trên những implementation thường gặp nó trả ArrayList, nhưng **không nên viết logic phụ thuộc vào điều đó**.

Nếu cần danh sách kết quả mutable có loại collection rõ:

~~~java
List<Integer> mutableResult = Arrays.asList(1, 2, 3).stream()
    .filter(n -> n > 1)
    .collect(Collectors.toCollection(
        java.util.ArrayList::new
    ));
~~~

Nếu cần List không cho sửa cấu trúc:

~~~java
List<Integer> immutableView = java.util.Collections.unmodifiableList(
    new java.util.ArrayList<Integer>(mutableResult)
);
~~~

Đây là **bản sao List** được bọc bằng unmodifiable view: caller không được thêm/xóa qua wrapper, nhưng **object phần tử bên trong có thể vẫn mutable**. **Stream.toList()** là API được thêm ở Java 16 và **không tồn tại trong Java 8**, nên không dùng cho bài demo mục tiêu Java 8.

### 5.7. Stream non-interference

Theo hợp đồng sử dụng Java Streams, các behavioral parameters như predicate nên **non-interfering**: không thay đổi nguồn stream trong khi đang duyệt. Với nguồn mutable không concurrent, việc can thiệp có thể dẫn tới **ConcurrentModificationException**, kết quả không ổn định hoặc hành vi không được bảo đảm.

~~~java
List<Integer> source = new java.util.ArrayList<Integer>(
    Arrays.asList(1, 2, 3, 4)
);

// Không nên:
// List<Integer> result = source.stream()
//     .filter(n -> {
//         source.remove(n);  // Sửa nguồn trong lúc duyệt.
//         return n > 2;
//     })
//     .collect(Collectors.toList());
~~~

**Non-interference** và **stateless predicates** giúp runtime và người đọc suy luận phép filter không phụ thuộc vào những thay đổi xen ngang.

### 5.8. Thứ tự phần tử của Stream

Một **ordered sequential Stream** từ List thường giữ encounter order khi filter, nên [5,2,5,3] lọc số lẻ thành [5,5,3]. Với nguồn **unordered** hoặc khi dùng các phép thay đổi order, không được khẳng định kết quả luôn giống thứ tự một List cụ thể. Đặc biệt, parallel streams có các ràng buộc thứ tự và hiệu năng riêng.

## 6. Không sửa collection chưa đủ: phần tử có thể là cùng object

### 6.1. Filter thường là sao chép nông ở mức phần tử

~~~typescript
type Item = { id: string; quantity: number };

const original: Item[] = [
  { id: "A", quantity: 2 },
  { id: "B", quantity: 0 }
];

const selected = original.filter(item => item.quantity > 0);

console.log(selected !== original);       // true
console.log(selected[0] === original[0]); // true
~~~

**Mảng kết quả khác mảng nguồn**, nhưng phần tử được chọn **vẫn là cùng object**. Đây không phải bản sao sâu. Nếu một nơi sửa object được chọn, cả hai collection quan sát trạng thái object đã bị sửa.

### 6.2. Ví dụ alias gây hiểu nhầm

~~~typescript
const source = [{ id: "A", quantity: 2 }];
const filtered = source.filter(item => item.quantity > 0);

filtered[0].quantity = 99;

console.log(source[0].quantity); // 99
~~~

Điều này **không chứng minh Array.filter đã sửa source**; mutation nằm ở lệnh **filtered[0].quantity = 99**. Nhưng nó chứng minh rằng **không sửa cấu trúc source** yếu hơn yêu cầu “dữ liệu nguồn bất biến ở mọi cấp”.

### 6.3. Java cũng chia sẻ tham chiếu phần tử

~~~java
final class MutableItem {
    String id;
    int quantity;
    MutableItem(String id, int quantity) {
        this.id = id;
        this.quantity = quantity;
    }
}

List<MutableItem> source = Arrays.asList(
    new MutableItem("A", 2),
    new MutableItem("B", 0)
);

List<MutableItem> selected = source.stream()
    .filter(item -> item.quantity > 0)
    .collect(Collectors.toList());

selected.get(0).quantity = 99;
System.out.println(source.get(0).quantity); // 99
~~~

**Các object MutableItem không được copy** qua Stream.filter. Khi xây hệ thống cần snapshot, phải quyết định **phần tử immutable, deep copy hay chuyển sang DTO bất biến** ở một bước có hợp đồng riêng.

### 6.4. Readonly type không tự đóng băng runtime

~~~typescript
type Product = Readonly<{
  id: string;
  amountMinor: number;
}>;

function paidProducts(
  products: ReadonlyArray<Product>
): Product[] {
  return products.filter(p => p.amountMinor > 0);
}
~~~

**ReadonlyArray<Product>** ngăn thao tác push/splice trên tham số products trong phạm vi type-checking; **Readonly<Product>** ngăn gán trực tiếp các field ở compile time. Tuy nhiên nếu object đã có **mutable alias khác**, alias ấy có thể sửa dữ liệu runtime. Với DTO lồng nhau, cần phân biệt readonly bề mặt với deep immutability.

### 6.5. Object.freeze và phạm vi bảo vệ

~~~typescript
const raw = { id: "A", amountMinor: 500 };
const snapshot = Object.freeze({ ...raw });
const chosen = [snapshot].filter(p => p.amountMinor >= 500);

console.log(Object.isFrozen(chosen[0])); // true
~~~

**Object.freeze** chỉ làm bất biến nông object được freeze, không freeze các object lồng nhau. Đối với các field chỉ là primitive như ví dụ, nó đủ để ngăn mutation trực tiếp ở mức field; nhưng quy tắc sử dụng immutable snapshots vẫn cần thiết ở hệ thống thực.

### 6.6. Kết quả filtered có thể bị sửa cấu trúc riêng

~~~typescript
const source = [1, 2, 3];
const selected = source.filter(n => n > 1);
selected.push(10);

console.log(source);   // [1, 2, 3]
console.log(selected); // [2, 3, 10]
~~~

Filter tạo collection mới, nên mutation cấu trúc của result không ảnh hưởng trực tiếp cấu trúc source. Nếu API không muốn caller chỉnh result, trả một **readonly view/type** hoặc tạo collection có hợp đồng unmodifiable; điều đó **không thay đổi sự chia sẻ object** nếu phần tử mutable.

## 7. Những tính chất quan trọng khi predicate thuần túy

Để suy luận thuận tiện, giả sử:

- Nguồn có thứ tự, không bị thay đổi trong lúc duyệt.
- Predicate là **total** trên miền dữ liệu: với đầu vào hợp lệ luôn trả Boolean, không throw.
- Predicate **pure** và không phụ thuộc state bên ngoài thay đổi.
- Không có race hoặc cơ chế duyệt đặc biệt thay đổi encounter order.

Trong những giả định này, ta có các tính chất hữu ích.

### 7.1. Filter luôn lấy một subsequence

Kết quả chỉ gồm các phần tử đã có trong nguồn, theo đúng thứ tự tương đối. Không có phần tử mới được tạo bởi filter:

~~~text
source  = [A, B, A, C]
filter: isA
result  = [A, A]
~~~

Phần tử trùng **không bị loại bỏ tự động**. Nếu muốn distinct/unique, đó là phép biến đổi khác và phải định nghĩa equality phù hợp.

### 7.2. Cardinality không tăng

Với nguồn hữu hạn:

\[
0\leq |\operatorname{filter}(p,xs)|\leq|xs|
\]

Filter không thể trả nhiều phần tử hơn nguồn khi mỗi phần tử được xét rồi giữ hoặc bỏ qua một lần.

### 7.3. Lọc mọi phần tử

Nếu predicate luôn true:

\[
\operatorname{filter}(\mathrm{true},xs)=xs
\]

Đẳng thức này nói về **nội dung/thứ tự phần tử**, không có nghĩa collection kết quả có cùng identity với source. JavaScript Array.filter vẫn tạo mảng mới, Java Stream.collect tạo collection kết quả theo hợp đồng collector.

### 7.4. Lọc không phần tử nào

\[
\operatorname{filter}(\mathrm{false},xs)=[]
\]

Kết quả là collection rỗng; nguồn không đổi.

### 7.5. Lọc hai lần cùng predicate (idempotence theo nội dung)

\[
\operatorname{filter}(p,\operatorname{filter}(p,xs))
=\operatorname{filter}(p,xs)
\]

Mỗi phần tử vượt qua p ở lần đầu cũng vượt qua p ở lần hai nếu p pure/ổn định. **Danh tính collection mới vẫn có thể khác**. Nếu p gọi clock hoặc thay state, luật không còn được bảo đảm về kết quả.

### 7.6. Hai lượt filter tương đương AND

\[
\operatorname{filter}(q,\operatorname{filter}(p,xs))
=\operatorname{filter}(x\mapsto p(x)\land q(x),xs)
\]

Với predicate pure, cả hai giữ những phần tử thỏa **cả p và q**. Thứ tự gọi p/q và short-circuit cần xét nếu có effect hoặc exception:

~~~typescript
const source = [1, 2, 3, 4, 5, 6];
const positive = (n: number) => n > 0;
const even = (n: number) => n % 2 === 0;

const separate = source.filter(positive).filter(even);
const combined = source.filter(n => positive(n) && even(n));

console.log(separate); // [2, 4, 6]
console.log(combined); // [2, 4, 6]
~~~

### 7.7. Phân phối qua nối danh sách

\[
\operatorname{filter}(p,xs \mathbin{+\!\!+} ys)
=\operatorname{filter}(p,xs)
\mathbin{+\!\!+}\operatorname{filter}(p,ys)
\]

Với phép nối danh sách giữ thứ tự và predicate pure, lọc sau khi nối tương đương lọc từng đoạn rồi nối kết quả. Điều này hữu ích khi xử lý dữ liệu theo chunk; nhưng nếu kết quả cần **thứ tự toàn cục, chính sách rate limit, hoặc snapshot nhất quán**, phải kiểm tra thêm hợp đồng xử lý.

### 7.8. Sắp xếp/đổi thứ tự không tự được phép

Filter **không sắp xếp**; muốn sort cần phép riêng. Một filter giữ phần tử theo thứ tự input không cho phép tự thay đổi thứ tự các phép nghiệp vụ vì kết quả/hiệu ứng có thể khác.

### 7.9. Kiểm thử tính chất không sửa nguồn

Một test mạnh hơn việc so kết quả:

~~~typescript
const source = [1, 2, 3, 4];
const before = [...source];
const output = source.filter(n => n % 2 === 0);

if (source.length !== before.length ||
    source.some((v, i) => v !== before[i])) {
  throw new Error("Nguồn đã thay đổi");
}
if (output.join(",") !== "2,4") {
  throw new Error("Kết quả filter sai");
}
~~~

Đây là test cấu trúc cho mảng primitive. Với object mutable, cần snapshot sâu hoặc kiểm tra những field bất biến đã cam kết; so cùng tham chiếu không thể phát hiện mọi mutation nội dung.

## 8. Filter và các phép chọn/tổng hợp khác

### 8.1. Filter và map

**Filter** chọn một phần tử hoặc không chọn. **Map** luôn tạo một giá trị kết quả tương ứng với từng đầu vào trong một collection hữu hạn bình thường:

~~~typescript
const products = [
  { id: "P1", price: 100 },
  { id: "P2", price: 0 },
  { id: "P3", price: 200 }
];

const positivePrices = products.filter(p => p.price > 0);
const ids = positivePrices.map(p => p.id);

console.log(ids); // ["P1", "P3"]
~~~

Ở đây filter làm giảm số phần tử; map chuyển **Product → string**. Nếu muốn tạo object mới với thuộc tính đã chuẩn hóa, đó là công việc của map chứ không phải của predicate filter.

### 8.2. Filter và find/findFirst

~~~typescript
const values = [1, 3, 4, 6];

const allEven = values.filter(n => n % 2 === 0);
const firstEven = values.find(n => n % 2 === 0);

console.log(allEven);  // [4, 6]
console.log(firstEven); // 4
~~~

**filter** chọn toàn bộ kết quả; **find** chỉ cần phần tử phù hợp đầu tiên và có thể dừng sớm. Nếu không có phần tử phù hợp, **find trả undefined**, còn filter trả mảng rỗng.

Trong Java:

~~~java
java.util.Optional<Integer> firstEven =
    java.util.Arrays.asList(1, 3, 4, 6).stream()
        .filter(n -> n % 2 == 0)
        .findFirst();
~~~

### 8.3. Filter và some/anyMatch

Nếu câu hỏi chỉ là “**có ít nhất một phần tử phù hợp không?**”, tạo mảng kết quả có thể không cần thiết:

~~~typescript
const values = [1, 3, 4, 6];
const anyEven = values.some(n => n % 2 === 0);
console.log(anyEven); // true
~~~

Java tương ứng:

~~~java
boolean anyEven = java.util.Arrays.asList(1, 3, 4, 6)
    .stream()
    .anyMatch(n -> n % 2 == 0);
~~~

**some/anyMatch** có thể dừng ngay khi thấy một phần tử hợp lệ; điều này khác với tạo toàn bộ danh sách bằng filter.

### 8.4. Filter và every/allMatch

~~~typescript
const values = [2, 4, 6];
console.log(values.every(n => n > 0)); // true
~~~

**every/allMatch** kiểm tra mọi phần tử, trả Boolean. Với collection rỗng, chúng trả true theo logic “không có phần tử nào vi phạm”; nếu nghiệp vụ đòi danh sách không rỗng, phải kiểm tra thêm.

### 8.5. Filter và count

Nếu chỉ cần số lượng phù hợp:

~~~java
long count = java.util.Arrays.asList(-1, 2, 4, 5)
    .stream()
    .filter(n -> n > 0)
    .count();

System.out.println(count); // 3
~~~

Trong TypeScript, **source.filter(p).length** thường đúng nhưng tạo mảng trung gian; một vòng for đếm hoặc reduce có thể tránh allocation nếu đó là bottleneck thực sự. Luôn chọn API theo **giá trị đầu ra cần thiết**, không mặc định filter cho mọi câu hỏi.

### 8.6. Filter không làm deduplication

~~~typescript
const source = [2, 2, 3, 2];
const filtered = source.filter(n => n % 2 === 0);
console.log(filtered); // [2, 2, 2]
~~~

Nếu cần distinct, phải dùng một bước riêng:

~~~typescript
const unique = [...new Set(filtered)];
console.log(unique); // [2]
~~~

Với object, equality theo danh tính reference của Set có thể khác equality nghiệp vụ; cần định nghĩa key hoặc comparator phù hợp.

### 8.7. Filter và groupBy/partition

**Filter** chỉ trả nhóm thỏa điều kiện; nếu cần cả nhóm thỏa và không thỏa, có thể lọc hai lần hoặc dùng một vòng lặp partition:

~~~typescript
function partition<T>(
  source: ReadonlyArray<T>,
  predicate: (value: T) => boolean
): { matching: T[]; other: T[] } {
  const matching: T[] = [];
  const other: T[] = [];
  for (const value of source) {
    (predicate(value) ? matching : other).push(value);
  }
  return { matching, other };
}
~~~

Đây là một HOF không sửa nguồn, gọi predicate **mỗi phần tử một lần** trong thực thi thông thường. Nếu predicate pure, phân chia là nhất quán. Nếu predicate có side effects hoặc đọc state thay đổi, lọc hai lần có thể không tạo hai nhóm bổ sung chính xác.

### 8.8. Filter và lazy iterator

Array.filter tạo mảng ngay; Java Stream.filter là intermediate lazy. Nếu cần dữ liệu cực lớn hoặc vô hạn, **không nên ép tạo một List chứa vô hạn phần tử**. Một iterator/generator có thể chỉ phát phần tử được yêu cầu:

~~~javascript
function* filterIterable(source, predicate) {
  for (const value of source) {
    if (predicate(value)) {
      yield value;
    }
  }
}

const values = filterIterable([1, 2, 3, 4], n => n > 2);
console.log([...values]); // [3, 4]
~~~

**Generator** là minh họa một cách triển khai lọc lazy; việc chuyển thành mảng bằng spread vẫn tiêu thụ toàn bộ iterator hữu hạn. Với nguồn lớn/vô hạn, caller phải điều khiển giới hạn lấy kết quả và vòng đời nguồn.

## 9. Dữ liệu thực tế: chọn đơn hàng theo điều kiện

### 9.1. Định nghĩa đầu vào dạng snapshot

~~~typescript
type Order = Readonly<{
  id: string;
  paid: boolean;
  amountMinor: number;
  currency: string;
}>;

const orders: ReadonlyArray<Order> = [
  { id: "A", paid: true, amountMinor: 800, currency: "VND" },
  { id: "B", paid: false, amountMinor: 900, currency: "VND" },
  { id: "C", paid: true, amountMinor: 300, currency: "VND" },
  { id: "D", paid: true, amountMinor: 1200, currency: "VND" }
];
~~~

Ở đây **amountMinor** là một số nguyên minh họa đơn vị nhỏ nhất của một loại tiền trong mô hình; hệ thống thật phải có mô hình tiền tệ/currency/rounding chính xác. Dữ liệu ví dụ đã được giả định validate trước khi đưa vào core.

### 9.2. Predicate có tên

~~~typescript
const isPaid = (order: Order): boolean => order.paid;
const atLeast500 = (order: Order): boolean =>
  order.amountMinor >= 500;

const isEligible = (order: Order): boolean =>
  isPaid(order) && atLeast500(order);
~~~

Đặt tên giúp người đọc phân biệt **điều kiện nghiệp vụ** với **cách duyệt dữ liệu**.

### 9.3. Kết quả mà không sửa nguồn

~~~typescript
const accepted = orders.filter(isEligible);
const acceptedIds = accepted.map(order => order.id);

console.log(acceptedIds); // ["A", "D"]
console.log(orders.length); // 4, không đổi.
~~~

Nguồn vẫn giữ cả đơn B/C để báo cáo hoặc phục vụ những quy tắc khác.

### 9.4. Kết hợp filter trước khi map

~~~typescript
const names = orders
  .filter(isEligible)
  .map(order => order.id);
~~~

Ngược lại, nếu map ngay sang string id rồi mới muốn filter theo paid/amountMinor, các field nghiệp vụ đã không còn trên kết quả map. **Thứ tự pipeline cần bảo toàn thông tin mà các bước sau sử dụng**.

### 9.5. Ranh giới an toàn: nguồn “đã thanh toán” phải đáng tin

Một trường **paid: true** trong request do client gửi không tự chứng minh giao dịch đã thanh toán. Tầng shell phải lấy thông tin từ nguồn đáng tin và validate, trước khi pure core lọc snapshot theo thuộc tính paid.

**HOF nhận predicate** cho phép tái sử dụng logic chọn, nhưng không thay thế authentication, authorization hoặc kiểm tra tính mới của trạng thái giao dịch.

### 9.6. Lọc với cấu hình động

~~~typescript
type Policy = Readonly<{
  minimumMinor: number;
  requiredCurrency: string;
}>;

function makeEligible(
  policy: Policy
): (order: Order) => boolean {
  const minimum = policy.minimumMinor;
  const currency = policy.requiredCurrency;
  return order =>
    order.paid &&
    order.amountMinor >= minimum &&
    order.currency === currency;
}

const policySnapshot: Policy = {
  minimumMinor: 500,
  requiredCurrency: "VND"
};
const currentEligible = orders.filter(
  makeEligible(policySnapshot)
);
~~~

**makeEligible** trả một closure giữ các giá trị cấu hình primitive đã chốt. Nếu policy được lấy và kiểm tra tại ranh giới, phần filter có thể thuần túy, không cần query remote config cho từng order.

### 9.7. Không tự thay thế cấu hình trong lúc duyệt

Đọc lại policy cho từng phần tử khiến cùng một batch có thể được đánh giá với **nhiều ngưỡng khác nhau** nếu cấu hình thay đổi giữa chừng. Khi tính nhất quán quan trọng, cần xác định **policy version/snapshot** và phạm vi hiệu lực, thay vì chỉ dựa vào việc filter “không sửa danh sách”.

## 10. Chi phí thời gian, bộ nhớ và khi nào cần tối ưu

### 10.1. Chi phí trên collection hữu hạn

Với n phần tử, một filter phải **kiểm tra tối đa n phần tử** để tạo đầy đủ danh sách kết quả trong mô hình duyệt tuyến tính. Nếu mỗi predicate tốn chi phí trung bình C, thời gian thường gần:

\[
O(n\cdot C)
\]

Nếu k phần tử được giữ lại, việc tạo mảng/List kết quả thường cần không gian **O(k)** cho các slot/reference, chưa tính chi phí phụ của runtime/collector. Với object references, filter **không tự nhân bản sâu mỗi object**.

### 10.2. Chi phí callback không luôn là nút thắt cổ chai

Trong ứng dụng thật, chi phí lớn có thể nằm ở **database query, network, decoding, allocation, sort hoặc BigDecimal calculations**. Đừng kết luận một vòng for luôn nhanh hơn Stream.filter, hay Array.filter luôn nhanh hơn vòng lặp. Với Java, JIT có thể inline lambda; với JavaScript, engine có tối ưu riêng.

Đo trên workload đại diện, warm-up hợp lý và xác định bottleneck trước khi thay đổi API cho khó đọc hơn.

### 10.3. Tạo mảng trung gian

~~~typescript
const labels = orders
  .filter(isEligible)          // Tạo mảng Order được chọn.
  .map(order => order.id);     // Tạo mảng string.
~~~

Trong JavaScript, hai bước trên tạo các mảng trung gian theo mô hình Array methods. Với dữ liệu rất lớn và memory pressure thực tế, một vòng lặp xây trực tiếp labels có thể giảm allocation:

~~~typescript
const labels: string[] = [];
for (const order of orders) {
  if (isEligible(order)) {
    labels.push(order.id);
  }
}
~~~

Cả hai đều có thể giữ nguồn nguyên vẹn. Một optimization chỉ đáng triển khai khi **giữ đúng nghiệp vụ và được benchmark chứng minh**.

### 10.4. Java Stream có thể fuse intermediate operations

~~~java
List<String> ids = orders.stream()
    .filter(order -> order.isPaid())
    .map(order -> order.getId())
    .collect(java.util.stream.Collectors.toList());
~~~

Đây là **phác thảo Java** nếu ứng dụng có kiểu Order với isPaid()/getId(). Các intermediate operations stateless trong Java Stream thường **lazy** và được thực hiện như một pipeline trong lúc terminal operation kéo dữ liệu, không nhất thiết tạo List trung gian sau filter.

### 10.5. Parallel filter không luôn nhanh hơn

Parallel Stream/worker pipelines có thể cải thiện throughput khi phép tính đủ lớn và độc lập, nhưng cũng có chi phí chia dữ liệu, scheduling và thu thập kết quả. Predicate phải **non-interfering/stateless** theo hợp đồng; dữ liệu nguồn không nên bị mutation đồng thời. Với danh sách nhỏ, parallel overhead có thể lớn hơn lợi ích.

### 10.6. Nếu chỉ cần một kết quả, dùng phép dừng sớm

Nếu bài toán chỉ cần xác nhận một đơn thỏa chính sách, **some/anyMatch** thường diễn đạt đúng mục đích hơn filter rồi length/size. Giảm lượng kết quả phải lưu và có thể tránh duyệt phần còn lại.

### 10.7. Lọc ở database hay lọc trong bộ nhớ?

Với tập dữ liệu lớn đang nằm trong database, việc chuyển toàn bộ bản ghi về RAM rồi filter có thể lãng phí I/O. Nếu điều kiện có thể biểu đạt đúng trong query, **lọc ở nguồn dữ liệu** sẽ giảm dữ liệu truyền. Nhưng cần xét:

- SQL NULL và semantics ba giá trị có khác predicate trong code không?
- Collation/timezone/currency ảnh hưởng phép so sánh không?
- Dữ liệu có snapshot/transaction consistency không?
- Query có index, phân quyền và giới hạn result phù hợp không?

Không nên đẩy một pure predicate sang SQL nếu việc chuyển ngữ nghĩa làm thay đổi chính sách mà không được kiểm chứng.

## 11. Chương trình TypeScript hoàn chỉnh: lọc snapshot mà không sửa nguồn

Chương trình dưới đây có thể đặt vào file **FilterWithoutMutationDemo.ts** của một project TypeScript hỗ trợ ES2015+ và bật strict. Nó dùng **runtime decoder**, dữ liệu đã chốt, predicate có tên, Array.filter và những phép tự kiểm chứng. Toàn bộ mã chỉ nằm trong bài Markdown; không tạo file thực hành ngoài phạm vi được giao.

~~~typescript
type Order = Readonly<{
  id: string;
  paid: boolean;
  amountMinor: number;
  currency: string;
}>;

type Policy = Readonly<{
  minimumMinor: number;
  currency: string;
}>;

type Predicate<T> = (value: T) => boolean;

function decodeOrder(raw: unknown): Order {
  if (raw === null || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new Error("Order phải là một object");
  }
  const value = raw as Record<string, unknown>;
  if (typeof value.id !== "string" ||
      value.id.trim().length === 0 ||
      typeof value.paid !== "boolean" ||
      typeof value.amountMinor !== "number" ||
      !Number.isSafeInteger(value.amountMinor) ||
      value.amountMinor < 0 ||
      typeof value.currency !== "string" ||
      value.currency.trim().length === 0) {
    throw new Error("Order thiếu trường hoặc sai kiểu");
  }
  return Object.freeze({
    id: value.id,
    paid: value.paid,
    amountMinor: value.amountMinor,
    currency: value.currency
  });
}

function makeEligible(policy: Policy): Predicate<Order> {
  if (!Number.isSafeInteger(policy.minimumMinor) ||
      policy.minimumMinor < 0 ||
      policy.currency.trim().length === 0) {
    throw new Error("Policy không hợp lệ");
  }
  // Chốt các giá trị primitive theo một policy snapshot.
  const minimum = policy.minimumMinor;
  const currency = policy.currency;
  return order =>
    order.paid &&
    order.amountMinor >= minimum &&
    order.currency === currency;
}

function select<T>(
  source: ReadonlyArray<T>,
  accepted: Predicate<T>
): T[] {
  // Mảng kết quả mới; source không bị sửa bởi hàm này.
  return source.filter(accepted);
}

function assertEqual<T>(
  label: string,
  actual: T,
  expected: T
): void {
  if (actual !== expected) {
    throw new Error(
      label + ": expected " +
      String(expected) + ", got " + String(actual)
    );
  }
}

function ids(orders: ReadonlyArray<Order>): string {
  return orders.map(order => order.id).join(",");
}

function main(): void {
  const source: ReadonlyArray<Order> = Object.freeze([
    decodeOrder({
      id: "A", paid: true,
      amountMinor: 700, currency: "VND"
    }),
    decodeOrder({
      id: "B", paid: false,
      amountMinor: 900, currency: "VND"
    }),
    decodeOrder({
      id: "C", paid: true,
      amountMinor: 300, currency: "VND"
    }),
    decodeOrder({
      id: "D", paid: true,
      amountMinor: 1200, currency: "VND"
    })
  ]);
  const policy: Policy = Object.freeze({
    minimumMinor: 500,
    currency: "VND"
  });

  const before = [...source];
  const eligible = makeEligible(policy);

  // 1. Tạo mảng kết quả mới.
  const accepted = select(source, eligible);
  assertEqual("Accepted IDs", ids(accepted), "A,D");
  assertEqual("Original IDs", ids(source), "A,B,C,D");
  assertEqual("Original length", source.length, 4);
  assertEqual("New result array",
    accepted === source, false);

  // 2. Phần tử được chọn vẫn là cùng object.
  assertEqual("Selected element identity",
    accepted[0] === source[0], true);

  // 3. Sửa cấu trúc mảng kết quả không sửa nguồn.
  accepted.push(
    decodeOrder({
      id: "X", paid: true,
      amountMinor: 500, currency: "VND"
    })
  );
  assertEqual("Result can grow", accepted.length, 3);
  assertEqual("Original stays length 4", source.length, 4);

  // 4. Nguồn vẫn chứa cùng phần tử ở cùng vị trí.
  before.forEach((item, index) => {
    assertEqual(
      "Source item " + index,
      source[index] === item,
      true
    );
  });

  // 5. Lọc rỗng, tất cả, phần tử trùng.
  assertEqual("Empty", select(source, () => false).length, 0);
  assertEqual("All", select(source, () => true).length, 4);
  const repeated = [source[0], source[0], source[1]];
  assertEqual(
    "Duplicates preserved",
    select(repeated, eligible).length,
    2
  );

  // 6. Hợp thành hai bộ lọc thuần túy.
  const paid = (order: Order) => order.paid;
  const meetsMinimum = (order: Order) =>
    order.amountMinor >= 500;
  const separate = source.filter(paid).filter(meetsMinimum);
  const combined = source.filter(order =>
    paid(order) && meetsMinimum(order)
  );
  assertEqual("Separate vs combined",
    ids(separate), ids(combined));

  // 7. Không tìm thấy thông qua find: undefined.
  const missing = source.find(order => order.id === "Z");
  assertEqual("Find missing", missing, undefined);

  console.log("PASS: TypeScript filter without source mutation");
  console.log(ids(source)); // A,B,C,D
  console.log(ids(source.filter(eligible))); // A,D
}

main();
~~~

### 11.1. Những hợp đồng được kiểm chứng

**source.filter** giữ nguyên cấu trúc nguồn, tạo một mảng mới và giữ thứ tự tương đối của item được chọn. Chương trình còn kiểm tra **mỗi phần tử result là cùng object được chọn**, tránh ngộ nhận có deep copy.

### 11.2. Vì sao dùng Object.freeze trong demo?

Các Order chỉ gồm các thuộc tính primitive nên **freeze ở mức object** giúp kiểm thử không có mutation field ngoài ý muốn. Trong production nếu Order chứa các nested arrays/objects, cần thiết kế deep immutability hoặc quyền sở hữu rõ. **Freeze không biến một dữ liệu JSON chưa kiểm tra thành dữ liệu đáng tin**; hàm decodeOrder mới kiểm tra shape cơ bản.

### 11.3. HOF generic select dùng lại cho nhiều kiểu

~~~typescript
const values = [1, -1, 2, 0];
const positive = select(values, value => value > 0);
console.log(positive); // [1, 2]
~~~

**select<T>** không cần biết T có field nào: caller cung cấp predicate. Đây là tính tổng quát có giới hạn hợp lý — thuật toán duyệt tổng quát, điều kiện lựa chọn do caller quyết định.

### 11.4. Những gì chương trình chưa chứng minh

Chương trình tự kiểm tra cấu trúc và kết quả trên một tập ca cụ thể, không tự chứng minh an toàn phân quyền hoặc nhất quán giao dịch. Dữ liệu **paid** trong thực tế phải lấy từ hệ thống thanh toán đáng tin, còn policy từ cấu hình đã được xác thực và kiểm soát phiên bản.

## 12. Chương trình Java 8 hoàn chỉnh: Stream.filter và nguồn bất biến

Đặt mã dưới đây vào một file thực hành **FilterWithoutMutationJavaDemo.java** của project Java 8+. Chương trình dùng JDK chuẩn, không cần database, có kiểm tra bằng AssertionError và giải thích nguồn được bảo toàn như thế nào.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public final class FilterWithoutMutationJavaDemo {
    private FilterWithoutMutationJavaDemo() { }

    static final class Order {
        final String id;
        final boolean paid;
        final long amountMinor;
        final String currency;

        Order(
                String id,
                boolean paid,
                long amountMinor,
                String currency) {
            if (id == null || id.trim().isEmpty() ||
                amountMinor < 0L ||
                currency == null ||
                currency.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Order snapshot không hợp lệ"
                );
            }
            this.id = id;
            this.paid = paid;
            this.amountMinor = amountMinor;
            this.currency = currency;
        }
    }

    static final class Policy {
        final long minimumMinor;
        final String currency;

        Policy(long minimumMinor, String currency) {
            if (minimumMinor < 0L ||
                currency == null ||
                currency.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Policy không hợp lệ"
                );
            }
            this.minimumMinor = minimumMinor;
            this.currency = currency;
        }
    }

    static Predicate<Order> eligible(Policy policy) {
        Objects.requireNonNull(policy, "policy");
        return order ->
            order.paid &&
            order.amountMinor >= policy.minimumMinor &&
            policy.currency.equals(order.currency);
    }

    static <T> List<T> select(
            List<T> source,
            Predicate<? super T> predicate) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(predicate, "predicate");
        return source.stream()
            .filter(predicate)
            .collect(Collectors.toCollection(ArrayList::new));
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static String ids(List<Order> orders) {
        return orders.stream()
            .map(order -> order.id)
            .collect(Collectors.joining(","));
    }

    public static void main(String[] args) {
        List<Order> source = Collections.unmodifiableList(
            Arrays.asList(
                new Order("A", true, 700L, "VND"),
                new Order("B", false, 900L, "VND"),
                new Order("C", true, 300L, "VND"),
                new Order("D", true, 1200L, "VND")
            )
        );
        List<Order> before = new ArrayList<Order>(source);
        Policy policy = new Policy(500L, "VND");

        Predicate<Order> accepted = eligible(policy);
        List<Order> result = select(source, accepted);

        // 1. Chọn đúng, không sửa List nguồn.
        require("A,D".equals(ids(result)), "Sai filter");
        require("A,B,C,D".equals(ids(source)), "Đã sửa nguồn");
        require(source.size() == 4, "Sai kích thước nguồn");
        require(result != source, "Không tạo List kết quả");

        // 2. Không clone object phần tử.
        require(result.get(0) == source.get(0),
                "Đã thay identity phần tử");

        // 3. Thay đổi List kết quả không đổi List nguồn.
        result.add(new Order("X", true, 500L, "VND"));
        require(result.size() == 3, "Result không thể thêm");
        require(source.size() == 4, "Source đổi kích thước");
        for (int i = 0; i < source.size(); i++) {
            require(before.get(i) == source.get(i),
                    "Source bị thay vị trí");
        }

        // 4. Empty/all và duplicate.
        require(select(source, order -> false).isEmpty(),
                "Filter false không rỗng");
        require(select(source, order -> true).size() == 4,
                "Filter true bị thiếu");
        List<Order> repeated = Arrays.asList(
            source.get(0), source.get(0), source.get(1)
        );
        require(select(repeated, accepted).size() == 2,
                "Filter đã loại trùng");

        // 5. Kết hợp predicate không làm đổi kết quả.
        Predicate<Order> paid = order -> order.paid;
        Predicate<Order> enough =
            order -> order.amountMinor >= 500L;

        List<Order> separate = source.stream()
            .filter(paid)
            .filter(enough)
            .collect(Collectors.toList());
        List<Order> combined = source.stream()
            .filter(paid.and(enough))
            .collect(Collectors.toList());

        require(ids(separate).equals(ids(combined)),
                "Điều kiện hợp thành không tương đương");

        // 6. Không thấy: Optional.empty().
        Optional<Order> missing = source.stream()
            .filter(order -> "Z".equals(order.id))
            .findFirst();
        require(!missing.isPresent(), "Sai findFirst");

        // 7. Lazy + short-circuit qua findFirst.
        final int[] visits = {0};
        Optional<Order> firstPaid = source.stream()
            .filter(order -> {
                visits[0]++;
                return order.paid;
            })
            .findFirst();
        require(firstPaid.isPresent() &&
                "A".equals(firstPaid.get().id),
                "Sai phần tử đầu");
        require(visits[0] == 1, "Không dừng sớm");

        System.out.println(
            "PASS: Java 8 filter without source mutation"
        );
        System.out.println(ids(source)); // A,B,C,D
        System.out.println(ids(select(source, accepted))); // A,D
    }
}
~~~

### 12.1. Java dùng Predicate<? super T> để nhận điều kiện linh hoạt

**Predicate<? super T>** là chữ ký phù hợp vì select sẽ **đưa một giá trị T vào predicate**. Nếu T là Dog, predicate nhận Animal (supertype của Dog) vẫn kiểm tra được; đây là ứng dụng quy tắc **Consumer Super (PECS)** vào HOF.

### 12.2. Vì sao List kết quả xác định là ArrayList?

Phương thức select dùng **Collectors.toCollection(ArrayList::new)**: người đọc biết collection thực tế là ArrayList có thể thêm/xóa. Nếu API muốn kết quả bất biến cấu trúc, có thể wrap một **bản sao** bằng Collections.unmodifiableList. Không dùng **Stream.toList()** trong demo Java 8 vì chỉ có từ Java 16.

### 12.3. Chia sẻ phần tử an toàn trong demo

Order và Policy đều là các class với field final, chứa dữ liệu primitive/string và validate đầu vào tại constructor. Filter giữ **cùng reference Order**, nhưng demo không có đường sửa field Order. Điều đó phù hợp cho bài toán chọn dữ liệu đọc.

### 12.4. Short-circuit chỉ được kiểm tra ở nơi phù hợp

Đoạn visits được đặt trong **test riêng** để chứng minh findFirst có thể dừng ngay khi tìm thấy A. Trong nghiệp vụ thật, predicate nhận vào Stream nên **stateless/non-interfering**; đừng dùng biến đếm mutable làm nguồn logic.

### 12.5. Không ép người học dùng Stream bằng mọi giá

Một vòng for xây ArrayList mới có thể thực hiện cùng phép lọc và vẫn giữ nguồn nguyên vẹn. Mục tiêu là **không sửa input và có hợp đồng quyết định rõ**, chứ không phải mọi bài toán phải dùng cú pháp chuỗi Stream.

## 13. Kiểm thử filter từ kết quả đến bất biến

### 13.1. Đừng chỉ test “có đúng số phần tử không?”

Nếu một kết quả lọc có đúng hai phần tử nhưng thứ tự, giá trị hoặc phần tử được chọn sai, test chỉ kiểm tra length sẽ không phát hiện. Một bộ test tốt nên kiểm tra:

- **Giá trị và thứ tự các phần tử được giữ**.
- **Nguồn trước/sau** không thay đổi theo phạm vi hợp đồng.
- **Danh tính collection** kết quả độc lập với nguồn khi API hứa tạo collection mới.
- **Phần tử lặp** được giữ nếu thỏa điều kiện.
- **Nguồn rỗng**, không phần tử nào thỏa, mọi phần tử đều thỏa.
- **Điều kiện biên** ở ngưỡng, ví dụ amount=499,500,501.
- **Null/missing/invalid input** theo policy đã định.
- **Predicate lỗi/throw** được xử lý đúng hợp đồng.

### 13.2. Test ba vùng điều kiện ngưỡng

~~~typescript
const amounts = [499, 500, 501];
const selected = amounts.filter(n => n >= 500);

if (selected.join(",") !== "500,501") {
  throw new Error("Lọc ngưỡng sai");
}
~~~

Đây là ca biên quan trọng: thay **>=** thành **>** có thể loại nhầm một phần tử nằm đúng ngưỡng.

### 13.3. Test nguồn bất biến về nội dung

~~~typescript
const input = [3, 1, 4, 1, 5];
const snapshot = input.slice();
const filtered = input.filter(n => n > 2);

if (JSON.stringify(input) !== JSON.stringify(snapshot)) {
  throw new Error("Nguồn đã thay đổi");
}
if (filtered.join(",") !== "3,4,5") {
  throw new Error("Kết quả không đúng");
}
~~~

Với mảng số nguyên đơn giản, test snapshot đủ quan sát thay đổi cấu trúc/giá trị. **JSON.stringify không phải cơ chế so sánh sâu tổng quát**, vì nó có giới hạn với undefined, NaN, circular references, function properties và kiểu dữ liệu đặc biệt.

### 13.4. Test nguồn không đổi dù kết quả có sửa

~~~typescript
const original = [1, 2, 3];
const result = original.filter(n => n > 1);
result.push(100);

if (original.join(",") !== "1,2,3") {
  throw new Error("Nguồn phụ thuộc mảng kết quả");
}
~~~

Test này xác nhận **hai array containers khác nhau**, không nói gì về object element references. Test alias ở mục tiếp theo.

### 13.5. Test shallow-copy semantics

~~~typescript
const item = { id: "A" };
const source = [item];
const result = source.filter(() => true);

if (result === source || result[0] !== source[0]) {
  throw new Error("Hiểu sai identity");
}
~~~

Một API không cam kết clone object sẽ giữ cùng reference cho phần tử được chọn. Nếu yêu cầu thật là deep copy, test phải phản ánh **hợp đồng copy riêng** chứ không mong filter tự làm.

### 13.6. Test tính chất toán học với predicate pure

~~~typescript
const values = [1, 2, 3, 4, 5, 6];
const positive = (n: number) => n > 0;
const even = (n: number) => n % 2 === 0;

const twice = values
  .filter(positive)
  .filter(positive);
const once = values.filter(positive);

if (twice.join(",") !== once.join(",")) {
  throw new Error("Idempotence sai");
}

const andCombined = values.filter(
  n => positive(n) && even(n)
);
const twoFilters = values.filter(positive).filter(even);

if (andCombined.join(",") !== twoFilters.join(",")) {
  throw new Error("Hợp thành điều kiện sai");
}
~~~

Hai property trên đúng trong giả định predicate **pure, stable, total** và nguồn không bị mutate. Nếu p gọi random hoặc đọc clock, test có thể thất bại dù implementation filter không có lỗi.

### 13.7. Test lỗi callback không tự thành “false”

~~~typescript
const source = [1, 2, 3];

let caughtExpectedError = false;
try {
  source.filter(n => {
    if (n === 2) throw new Error("Bad data");
    return true;
  });
} catch (error) {
  caughtExpectedError = error instanceof Error &&
    error.message === "Bad data";
}
if (!caughtExpectedError) {
  throw new Error("Filter không truyền lỗi như mong đợi");
}
~~~

**Array.filter không tự chuyển exception thành false**; lỗi callback lan ra caller. Test phân biệt thông điệp lỗi mong đợi với lỗi kiểm tra tự sinh, tránh tình huống vô tình bắt một lỗi khác rồi báo thành công.

### 13.8. Kiểm thử lỗi khi dùng Java Stream

~~~java
List<Integer> source = java.util.Arrays.asList(1, 2, 3);

try {
    source.stream()
        .filter(n -> {
            if (n == 2) {
                throw new IllegalArgumentException("Bad data");
            }
            return true;
        })
        .collect(java.util.stream.Collectors.toList());
    throw new AssertionError("Phải có lỗi");
} catch (IllegalArgumentException expected) {
    // Lỗi được mong đợi. Nguồn không bị sửa trong ví dụ.
}
~~~

Tương tự, Java Stream.filter không coi exception như một phần tử “không được chọn”. Nếu lỗi dữ liệu là trường hợp bình thường, cần thiết kế **decoder/Result/validation** trước hoặc một bước xử lý lỗi có hợp đồng riêng.

### 13.9. Property-based testing

Sinh nhiều mảng nhỏ và predicate thuần túy để kiểm tra:

1. **Result length không lớn hơn source length**.
2. **Mọi phần tử result đều tồn tại ở nguồn theo đúng thứ tự**, kể cả duplicates.
3. **Mọi phần tử result thỏa predicate**.
4. **Các phần tử nguồn không thỏa predicate không có trong result tương ứng**.
5. **source giữ nguyên nội dung cấu trúc**.
6. **Filter theo true/false** cho các kết quả cơ sở.
7. **Idempotence theo nội dung**.
8. **Hai filter tương đương predicate AND**.
9. **Filter nối hai mảng** tương đương nối hai filter riêng khi giữ order.
10. **Số lần gọi callback** theo hợp đồng của một implementation cụ thể, nếu cần quan sát, nhưng không dựa vào nó để xây logic nghiệp vụ có tác dụng phụ.

Property tests là công cụ bổ sung, không thay việc xác định **nghĩa của dữ liệu, nguồn tin cậy và quyền truy cập**.

### 13.10. Kiểm thử mutation bằng công cụ phù hợp

Một kỹ thuật kiểm tra tốt là cố tình thay predicate **>= thành >**, **&& thành ||**, hoặc vô tình dùng **removeIf thay cho filter** trong môi trường test. Nếu bộ test không phát hiện, hãy bổ sung ca biên và kiểm tra nguồn trước/sau. Không thử “mutation testing” bằng cách sửa trực tiếp code production.

## 14. Những lỗi thiết kế cần tránh

### 14.1. Dùng removeIf rồi nói “filter không sửa nguồn”

~~~java
source.removeIf(item -> !condition.test(item));
~~~

Đây là mutation có chủ đích. Nếu yêu cầu giữ nguyên input, phải tạo **List mới** hoặc collection kết quả riêng.

### 14.2. Dùng splice trong vòng lặp và nhảy phần tử

Khi xóa phần tử ở index i, phần tử sau dịch lên vị trí i. Nếu vòng for tăng i ngay, một phần tử có thể bị bỏ qua. Dùng Array.filter hoặc một vòng lặp tạo result mới sẽ rõ hơn và không đụng nguồn.

### 14.3. Sửa object trong predicate

~~~typescript
const result = orders.filter(order => {
  // Không nên sửa order.amountMinor hoặc order.paid ở đây.
  return order.paid;
});
~~~

Mảng nguồn có thể còn nguyên chiều dài nhưng object bên trong đã bị đổi. Kiểm soát purity ở mức callback chứ không chỉ tên API.

### 14.4. Tưởng filter deep copy object

Result container mới thường giữ **reference tới object cũ**. Nếu downstream cần sửa object mà source vẫn phải bất biến, hãy dùng **map tạo DTO mới**, copy theo schema hoặc thiết kế immutable objects.

### 14.5. Đặt I/O trong predicate

~~~java
// Không nên:
// source.stream().filter(order -> gateway.isPaid(order.id))
~~~

Điều này có thể tạo **N+1 network/database calls**, timeout và kết quả không nhất quán. Khi cần, tải các fact theo batch ở shell, validate rồi filter theo snapshot trong core.

### 14.6. Dùng predicate có biến mutable ngoài

~~~typescript
let limit = 500;
const eligible = (o: Order) => o.amountMinor >= limit;
limit = 1000;
~~~

Nếu limit bị thay đổi giữa hai lượt lọc, kết quả khác nhau với cùng input. Chốt policy value vào closure hoặc truyền policy snapshot rõ để phép tính nhất quán trong một request.

### 14.7. Ghi log/audit trong callback rồi trông cậy số lần chạy

Java Stream có lazy evaluation và một số terminal operation dừng sớm. Trong cả JavaScript lẫn Java, nếu code thay đổi pipeline/short-circuit, số lần callback có thể khác. Audit bắt buộc nên nằm ở **lớp điều phối riêng**, không dựa vào filter predicate.

### 14.8. Tưởng Java Stream.filter chạy ngay

~~~java
Stream<Integer> selected =
    source.stream().filter(n -> n > 0);
~~~

Chỉ tạo pipeline chưa tạo List kết quả và chưa bảo đảm mọi phần tử đã được kiểm tra. Cần terminal operation như collect, count hoặc findFirst để kích hoạt pipeline; mỗi terminal có thể có chiến lược tiêu thụ khác nhau.

### 14.9. Cố dùng một Stream hai lần

Sau terminal operation, một Stream không thể dùng lại tùy ý. Muốn hai kết quả từ cùng List, hãy tạo **hai Stream** hoặc chọn partition khi cần cả hai nhóm.

### 14.10. Tin Collectors.toList luôn mutable

Java 8 **Collectors.toList** không cam kết loại List và mutability. Khi cần ArrayList mutable, dùng **Collectors.toCollection(ArrayList::new)**; khi cần không sửa cấu trúc, tạo collection có hợp đồng unmodifiable/immutable đúng môi trường.

### 14.11. Dùng Stream.toList cho project Java 8

**Stream.toList()** xuất hiện từ Java 16. Code nhắm Java 8 phải dùng collector có sẵn trong phiên bản mục tiêu; không tự áp tài liệu API mới vào JDK cũ.

### 14.12. Đánh đồng lọc rỗng với lỗi

Một kết quả [] có thể hợp lệ: không đơn nào đủ điều kiện. Nhưng nếu nguồn bị đọc thiếu vì lỗi service, **không nên che lỗi thành collection rỗng** rồi báo “không có đơn”.

### 14.13. Không xử lý null

~~~java
List<String> names = java.util.Arrays.asList(
    "Lan", null, "Binh"
);

List<String> safe = names.stream()
    .filter(java.util.Objects::nonNull)
    .filter(s -> s.length() >= 4)
    .collect(java.util.stream.Collectors.toList());
~~~

**Objects::nonNull** đặt trước các thao tác dereference. Nếu null là dữ liệu không hợp lệ trong domain, tốt hơn validate/đưa vào kiểu Result ngay boundary thay vì im lặng loại bỏ.

### 14.14. Lọc theo Boolean được cung cấp từ client

Client gửi paid=true không chứng minh giao dịch đã hoàn tất. Pure filter chỉ đúng trên các **facts đã được xác thực**. Không để collection filtering thay thế kiểm tra quyền và độ tin cậy của dữ liệu.

### 14.15. Lọc theo trạng thái thời gian động

~~~typescript
// Không lý tưởng nếu mỗi lần gọi Date.now() khác:
// const active = entries.filter(e => e.expiresAt > Date.now());
~~~

Muốn đánh giá cả batch theo cùng một thời điểm, chốt **const now = clock()** tại shell rồi truyền now vào một predicate:

~~~typescript
const now = 1_700_000_000_000; // Ví dụ timestamp đã chốt.
const active = entries.filter(e => e.expiresAt > now);
~~~

Ở đây entries là danh sách giả định có field expiresAt, minh họa thiết kế chứ không phải đoạn độc lập. **Predicate chỉ phụ thuộc now đã chốt** có thể dễ suy luận hơn việc mỗi phần tử đọc clock.

### 14.16. Kết hợp filter/map sai thứ tự

Nếu map sang ID string trước, không thể tiếp tục filter theo paid/amountMinor khi chỉ còn ID. Đặt bước filter lúc dữ liệu cần cho predicate vẫn tồn tại, hoặc biểu diễn một bước chuyển rõ ràng với type phù hợp.

### 14.17. Dùng filter để tìm đúng một phần tử

Nếu chỉ cần phần tử đầu tiên phù hợp, find/findFirst nói đúng mục đích và có thể dừng sớm. Filter toàn bộ rồi lấy result[0] thường tạo collection không cần thiết.

### 14.18. Dùng filter để đếm tồn tại

Nếu chỉ cần Boolean “có không?”, dùng some/anyMatch. Nếu chỉ cần count, dùng phương án đếm trực tiếp/Stream.count theo yêu cầu. Không dựng mảng result lớn khi mục tiêu không cần nó.

### 14.19. Coi parallel Stream luôn tối ưu

Parallel cần tính độc lập và nguồn không bị interfere. Workload nhỏ, callback nhẹ hoặc chi phí chia/ghép cao có thể chạy chậm hơn; hãy đo và kiểm tra thứ tự, độ ổn định cùng thread safety trước khi chọn.

### 14.20. Không xác định nghĩa của item trùng

Filter giữ các bản ghi trùng nếu thỏa điều kiện. Nếu nghiệp vụ cần **duy nhất theo ID**, phải định nghĩa rõ deduplication; dùng Set theo object reference có thể không đủ.

### 14.21. Lọc dữ liệu ở sai tầng

Đưa toàn bộ dữ liệu nhạy cảm từ DB về client rồi mới filter theo quyền là không an toàn. Truy vấn và enforcement phải giới hạn dữ liệu theo chính sách tại nơi có quyền, còn filter trong client chỉ phục vụ **hiển thị dữ liệu đã được phép**.

### 14.22. Ngầm tự sửa nguồn bằng helper tên filter

Một helper tên filterInPlace nhưng trả lại same List có mutation là API khác với pure filter. Đặt tên và tài liệu **rõ side effect**, tránh code review hiểu lầm vì “filter” xuất hiện trong tên.

### 14.23. Tự cho rằng mọi collection có encounter order

List và mảng có thứ tự, nhưng Set/map entries/parallel/unordered streams có đặc tính thứ tự khác nhau. Không kiểm thử kết quả filter trên nguồn không có order theo một thứ tự cụ thể trừ khi đặc tả nguồn bảo đảm.

### 14.24. Dùng kết quả lọc như một snapshot nguyên tử

Filter tạo collection mới nhưng **không khóa nguồn**, không bảo đảm dữ liệu từ nhiều service được đọc cùng một transaction và không làm immutable object phần tử. Nếu cần snapshot nhất quán, phải thiết kế transaction/version/ownership thích hợp.

## 15. Bài tập thực hành

Mỗi bài nên trả lời ít nhất ba câu hỏi: **Điều kiện lọc là gì? Kết quả gồm những phần tử nào? Nguồn có bị thay đổi không?** Với bài có object, hãy bổ sung câu hỏi về **identity/tham chiếu của phần tử**. Khi cần code, dùng TypeScript hoặc Java 8 theo chỉ dẫn; không cần thư viện ngoài.

### Bài 1 — Định nghĩa filter

Hãy giải thích khái niệm filter bằng ký hiệu predicate **T → boolean**. So sánh nó với map. Vì sao filter được xem là một hàm bậc cao khi nhận callback?

### Bài 2 — Tính kết quả và nguồn

Cho nguồn **[-3, 4, 0, 7, -2, 8]**, lọc với điều kiện **n > 0**. Kết quả là gì? Nếu dùng filter chuẩn không mutation, nguồn sau lời gọi là gì?

### Bài 3 — Mảng rỗng

Với source=[] và predicate luôn true, Array.filter trả gì? Có ném lỗi không? Kết quả có phải cùng object mảng ban đầu không?

### Bài 4 — Không phần tử nào thỏa

Với **[1,3,5]**, lọc số chẵn. Hãy mô tả kết quả, kiểu trả về và sự khác biệt với Array.find trên cùng điều kiện.

### Bài 5 — Lọc mọi phần tử

Cho **[2,4,6]**, lọc với predicate luôn true. Tại sao nội dung kết quả bằng nguồn nhưng **result === source** trong JavaScript là false?

### Bài 6 — Lọc trùng

Với **[2,2,3,2]**, lọc số chẵn. Kết quả có giữ ba số 2 không? Nếu yêu cầu unique numbers, cần thêm bước nào?

### Bài 7 — Tạo result bằng vòng for

Viết một hàm TypeScript nhận ReadonlyArray<number>, trả mảng mới chứa số dương bằng vòng for và push vào result. Hàm có sửa nguồn không? Mutation cục bộ có nhất thiết là side effect quan sát được không?

### Bài 8 — Phân biệt removeIf

Trong Java, **source.removeIf(n -> n <= 0)** và **source.stream().filter(n -> n > 0).collect(...)** có cùng kết quả phần tử có thể nhìn thấy, nhưng khác nhau thế nào đối với source và các tham chiếu dùng chung?

### Bài 9 — Thứ tự lọc

Với nguồn **[5,2,5,3]**, lọc các số lẻ. Trình tự kết quả ra sao trong Array.filter và Java ordered sequential Stream.filter?

### Bài 10 — Shallow copy

~~~typescript
const x = { id: "A", quantity: 2 };
const source = [x];
const result = source.filter(item => item.quantity > 0);
~~~

Hai so sánh **result === source** và **result[0] === source[0]** cho kết quả gì? Nếu gọi result[0].quantity = 99, source[0].quantity thành bao nhiêu?

### Bài 11 — Readonly có đủ chưa?

Vì sao **ReadonlyArray<Readonly<Product>>** không tự bảo đảm deep immutability ở runtime? Hãy nêu hai giải pháp khi yêu cầu dữ liệu nguồn bất biến thật sự trong quá trình xử lý.

### Bài 12 — HOF generic

Viết kiểu TypeScript cho một hàm **select<T>** nhận **ReadonlyArray<T>** và predicate **(value:T)=>boolean**, trả **T[]**. Hàm ấy có thể dùng chung cho number và Order không?

### Bài 13 — Java Predicate<? super T>

Trong Java 8, vì sao một hàm lọc generic có thể nhận **Predicate<? super T>** thay vì Predicate<T>? Nếu T là Dog, Predicate<Animal> có hợp lệ không?

### Bài 14 — Đánh giá lazy Java Stream

Cho:

~~~java
Stream<Integer> stream = numbers.stream()
    .filter(n -> {
        System.out.println(n);
        return n > 0;
    });
~~~

Việc tạo stream đã in các giá trị chưa? Khi nào code filter thực sự chạy?

### Bài 15 — Không dùng lại Stream

Vì sao không được gọi **stream.count()** hai lần trên cùng một Stream Java sau khi đã tiêu thụ? Nếu muốn có hai kết quả khác nhau từ cùng List, cần làm gì?

### Bài 16 — Java Collectors và API version

Trong Java 8, nên dùng gì để tạo một **ArrayList kết quả mutable** với loại collection được đảm bảo rõ? **Stream.toList()** có sẵn trong Java 8 không? Collectors.toList có cam kết mutable không?

### Bài 17 — Composition hai predicate

Cho **p(n) = n > 0** và **q(n) = n % 2 == 0**. Lọc [1,-2,3,4,6] theo p rồi q, so với lọc theo p AND q. Kết quả có tương đương không? Điều kiện nào để luật đúng?

### Bài 18 — Idempotence

Phát biểu luật lọc hai lần với cùng p. Vì sao luật này có thể không đúng khi p phụ thuộc vào thời gian hoặc thay đổi counter?

### Bài 19 — Filter và find

Với [1,3,4,6], so sánh kết quả **filter(even)** và **find(even)**. Nếu chỉ cần phần tử đầu tiên, nên chọn thao tác nào và vì sao?

### Bài 20 — Filter và anyMatch

Ứng dụng chỉ cần biết có đơn hàng nào đủ ngưỡng hay không. Hãy đề xuất API TypeScript và Java tương ứng để trả boolean mà không phải dựng toàn bộ danh sách phù hợp.

### Bài 21 — Async predicate

Vì sao **[1,2,3].filter(async n => n > 1)** không trả [2,3]? Phác thảo một cách lọc theo asynchronous predicate có kiểm soát lỗi và concurrency, nêu giới hạn của Promise.all.

### Bài 22 — Điều kiện biên

Chọn các order có **amountMinor >= 500**. Hãy nêu ít nhất năm ca kiểm thử cho ngưỡng, số âm, null hoặc dữ liệu sai kiểu từ JSON, và nguồn không đổi.

### Bài 23 — Phân đôi dữ liệu

Cho danh sách số nguyên, cần cả nhóm chẵn và nhóm lẻ. Lọc hai lần có những đánh đổi gì? Hãy viết một hàm partition duyệt một lượt nhưng không sửa nguồn.

### Bài 24 — Lọc theo thời điểm

Vì sao đặt Date.now() trực tiếp trong predicate có thể làm kết quả khác nhau trong cùng batch? Làm thế nào chốt thời điểm và giữ pure core?

### Bài 25 — Property-based test

Liệt kê ít nhất sáu thuộc tính có thể kiểm tra cho filter khi predicate thuần túy và nguồn ổn định. Chỉ ra sự khác biệt giữa **đẳng thức nội dung** và **danh tính collection**.

### Bài 26 — Thiết kế mini pipeline nghiệp vụ

Một dịch vụ nhận danh sách đơn hàng từ JSON, cần chọn các đơn **đã thanh toán**, **số tiền hợp lệ từ 500**, **currency phù hợp policy snapshot**, rồi trả danh sách ID:

- Không sửa collection nguồn và phần tử nguồn.
- Chính sách được lấy một lần cho mỗi request, không truy vấn trong predicate.
- Input sai kiểu hoặc thiếu field không bị im lặng lọc như dữ liệu hợp lệ.
- Khi không có đơn phù hợp, trả danh sách rỗng; khi đọc dữ liệu thất bại, trả lỗi rõ ràng.
- Có thể viết cả phiên bản TypeScript Array.filter và Java 8 Stream.filter.

Hãy đề xuất kiến trúc shell/core, chữ ký hàm, các bước pipeline và tối thiểu tám test, gồm trường hợp **alias/immutability**.

## 16. Gợi ý đáp án và cách lập luận

### Bài 1 — Filter và map

Predicate có kiểu **T → boolean**. Filter dùng predicate để **chọn phần tử T từ nguồn**; map dùng **T → R** để tạo giá trị kết quả R từ mỗi T. Filter là một HOF vì **nhận hàm predicate làm đối số**. Trong cả hai trường hợp, callback có thể thuần túy hoặc có side effects; tên API không chứng minh purity.

### Bài 2 — Kết quả và nguồn

Với n>0 trên **[-3,4,0,7,-2,8]**, kết quả là **[4,7,8]**. Nguồn sau Array.filter hoặc Java Stream.filter có terminal collect (với callback không mutate) vẫn là **[-3,4,0,7,-2,8]**.

### Bài 3 — Mảng rỗng

~~~typescript
const source: number[] = [];
const result = source.filter(() => true);
console.log(result);           // []
console.log(result === source); // false
~~~

Không lỗi; callback không được gọi vì không có phần tử. Kết quả là **mảng mới rỗng**, không phải mảng nguồn.

### Bài 4 — Không phần tử nào thỏa

~~~typescript
const source = [1, 3, 5];
console.log(source.filter(n => n % 2 === 0)); // []
console.log(source.find(n => n % 2 === 0));   // undefined
~~~

Array.filter trả **mảng số có thể rỗng**, còn find trả **number | undefined** trong cách khai báo kiểu TypeScript phù hợp.

### Bài 5 — Filter giữ mọi phần tử

Mọi phần tử đều được chọn, nên nội dung result bằng source về thứ tự và số lượng. Nhưng **Array.filter trả một array object mới**; vì vậy **result === source là false**. Đây là phân biệt giữa **bằng nhau về nội dung** và **cùng identity**.

### Bài 6 — Filter giữ duplicates

Filter số chẵn trên **[2,2,3,2]** cho **[2,2,2]**. Nó không tự loại trùng. Có thể dùng **new Set(...)** cho các primitive numbers hoặc một bước distinct-by-key có hợp đồng equality phù hợp với object/domain.

### Bài 7 — Vòng lặp không sửa nguồn

~~~typescript
function filterPositive(
  source: ReadonlyArray<number>
): number[] {
  const result: number[] = [];
  for (const n of source) {
    if (n > 0) {
      result.push(n);
    }
  }
  return result;
}
~~~

Hàm chỉ push vào **result mới tạo**, không đổi source. Mutation cục bộ của result chưa được chia sẻ không nhất thiết là **side effect quan sát được từ bên ngoài**; hành vi có thể được suy luận như một phép biến đổi thuần túy khi input ổn định và không có I/O.

### Bài 8 — removeIf so với Stream.filter

**removeIf** thay đổi chính **List nguồn**; mọi alias giữ List đó có thể quan sát cấu trúc sau khi xóa. **Stream.filter(...).collect(...)** tạo một collection kết quả và không yêu cầu xóa phần tử khỏi source. Chọn removeIf khi thật sự được phép mutation theo ownership, không chọn khi yêu cầu “không sửa nguồn”.

### Bài 9 — Thứ tự

Với **[5,2,5,3]**, lọc số lẻ cho **[5,5,3]**. Array.filter bảo toàn thứ tự các phần tử được xét; Java Stream tuần tự có encounter order từ List cũng giữ thứ tự tương ứng. Hai số 5 không bị gộp thành một.

### Bài 10 — Shallow copy

- **result === source** là false.
- **result[0] === source[0]** là true.
- Sau **result[0].quantity = 99**, giá trị **source[0].quantity cũng là 99** vì hai collection cùng trỏ đến object x.

Array.filter tạo mảng mới nhưng **không clone object phần tử**. Nếu không muốn mutation lan qua alias, cần dùng object immutable hoặc tạo bản copy có chủ đích ở một bước khác.

### Bài 11 — Readonly và deep immutability

**ReadonlyArray** và **Readonly<Product>** là kiểm tra kiểu tĩnh trong TypeScript. Chúng không xóa alias mutable và không bảo vệ các field lồng nhau ở runtime. Hai hướng:

1. Dựng **immutable domain objects** với ownership rõ; có thể dùng Object.freeze với dữ liệu chỉ có field primitive, hoặc freeze/copy sâu theo schema cần thiết.
2. Tạo **snapshot riêng** bằng phép biến đổi/copy phù hợp, tránh chia sẻ object mutable giữa nguồn và downstream.

Nếu dữ liệu được đọc trong một môi trường concurrent/distributed, còn phải kiểm soát **phiên bản/transaction** ngoài tính readonly.

### Bài 12 — Generic select

~~~typescript
type Predicate<T> = (value: T) => boolean;

function select<T>(
  source: ReadonlyArray<T>,
  predicate: Predicate<T>
): T[] {
  return source.filter(predicate);
}
~~~

Hàm dùng được cho number, Order hoặc kiểu T khác vì thuật toán không cần biết field riêng của T: **caller cung cấp predicate** phù hợp. Source không bị mutate bởi implementation này khi callback cũng không sửa nó.

### Bài 13 — Java Predicate<? super T>

**Predicate<? super T>** cho phép một predicate **nhận T hoặc supertype của T**. Nếu T=Dog, **Predicate<Animal>** phù hợp vì một hàm kiểm tra Animal cũng kiểm tra được mọi Dog. Đây là quy tắc **Consumer Super**, áp dụng cho callback nhận phần tử được filter gửi vào.

### Bài 14 — Lazy Stream.filter

Chỉ gọi **numbers.stream().filter(...)** chưa in giá trị từ lambda, vì filter là **intermediate operation lazy**. Khi một terminal operation như **collect, count hoặc findFirst** tiêu thụ pipeline, callback mới được đánh giá theo chiến lược của terminal. Không tự cho rằng mọi terminal sẽ gọi predicate cho **mọi phần tử**, vì có short-circuit và tối ưu hợp lệ.

### Bài 15 — Stream có vòng đời tiêu thụ

Một Java Stream thường chỉ có thể **traversed/consumed một lần**. Sau khi gọi stream.count(), không được gọi lại stream.count() trên cùng instance. Nếu muốn đếm và lấy danh sách từ nguồn List ổn định, có thể:

~~~java
long count = source.stream()
    .filter(n -> n > 0)
    .count();

List<Integer> selected = source.stream()
    .filter(n -> n > 0)
    .collect(java.util.stream.Collectors.toList());
~~~

Đây là hai Stream mới, mỗi Stream dùng một lần. Trong ứng dụng cần tránh quét nguồn hai lần nếu rất tốn kém; có thể collect một lần rồi dùng size hoặc chọn phép tổng hợp phù hợp.

### Bài 16 — Java Collector và API level

Để bảo đảm result là ArrayList mutable với Java 8:

~~~java
List<Integer> result = source.stream()
    .filter(n -> n > 0)
    .collect(java.util.stream.Collectors.toCollection(
        java.util.ArrayList::new
    ));
~~~

**Collectors.toList()** không cam kết collection là mutable hoặc loại cụ thể. **Stream.toList()** chỉ có từ Java 16, không khả dụng trên Java 8. Cần đọc hợp đồng API thay vì dựa vào một implementation thường gặp.

### Bài 17 — Hai filter và AND

Với **[1,-2,3,4,6]**:

~~~typescript
const values = [1, -2, 3, 4, 6];
const p = (n: number) => n > 0;
const q = (n: number) => n % 2 === 0;

console.log(values.filter(p).filter(q)); // [4, 6]
console.log(values.filter(n => p(n) && q(n))); // [4, 6]
~~~

Hai kết quả bằng nhau về nội dung nếu p và q **pure, ổn định và total trên input**, nguồn không đổi. Với callback có side effects, dấu vết số lần gọi/thứ tự có thể khác giữa hai phương án (đặc biệt khi dữ liệu hoặc state bị thay đổi).

### Bài 18 — Idempotence

\[
\operatorname{filter}(p,\operatorname{filter}(p,xs))
=\operatorname{filter}(p,xs)
\]

Đẳng thức nói về nội dung khi p **thuần túy và xác định**. Nếu p dựa vào Date.now, random hoặc counter, một phần tử được giữ ở lần một có thể không được giữ ở lần hai. Vì vậy type **(T)=>boolean** chưa đủ để bảo đảm luật idempotence.

### Bài 19 — Filter và find

~~~typescript
const values = [1, 3, 4, 6];
const even = (n: number) => n % 2 === 0;

console.log(values.filter(even)); // [4, 6]
console.log(values.find(even));   // 4
~~~

Nếu chỉ cần phần tử đầu phù hợp, dùng **find/findFirst** để thể hiện đúng output và có thể dừng sớm, tránh tạo collection đầy đủ không cần thiết.

### Bài 20 — Kiểm tra tồn tại

TypeScript:

~~~typescript
const hasEligible = orders.some(
  order => order.amountMinor >= 500
);
~~~

Java 8, giả sử Order có method getAmountMinor():

~~~java
boolean hasEligible = orders.stream().anyMatch(
    order -> order.getAmountMinor() >= 500L
);
~~~

Cả hai trả Boolean. Đây là **phác thảo theo một kiểu Order ứng dụng cung cấp**, không phải đoạn chạy độc lập; với nguồn cần xác thực, phải kiểm tra dữ liệu và quyền trước khi quyết định.

### Bài 21 — Async predicate

**Array.filter** kiểm tra kết quả trả về từ callback ngay, không await. Một **Promise<boolean>** là object truthy, nên ngay cả Promise resolve false vẫn được hiểu là “giữ” phần tử:

~~~typescript
async function asyncFilter<T>(
  source: ReadonlyArray<T>,
  predicate: (value: T) => Promise<boolean>
): Promise<T[]> {
  const decisions = await Promise.all(
    source.map(value => predicate(value))
  );
  return source.filter((_, index) => decisions[index]);
}
~~~

Ví dụ này giữ thứ tự và không sửa cấu trúc source, nhưng **khởi chạy tác vụ cho mọi item**, không short-circuit và không giới hạn concurrency. Nếu callback gọi I/O với hàng chục nghìn phần tử, nên dùng scheduler có **concurrency cap, timeout/cancellation và retry**; nếu một Promise reject, Promise.all reject nhưng không tự hủy các công việc đã bắt đầu.

### Bài 22 — Ca biên và validation

Tối thiểu cần kiểm tra:

1. amountMinor=499 → không được chọn.
2. amountMinor=500 → được chọn khi điều kiện là >=.
3. amountMinor=501 → được chọn.
4. amountMinor âm → **decoder/constructor từ chối** nếu miền dữ liệu không cho phép.
5. amountMinor là chuỗi "500" → **không coi là number hợp lệ** nếu schema yêu cầu number.
6. amountMinor=null/undefined → lỗi dữ liệu hoặc nhánh xử lý riêng, không im lặng chấp nhận.
7. Array source trước/sau filter có cùng số phần tử/nội dung.
8. Nếu không có item phù hợp → result=[] trong khi source không đổi.
9. Object phần tử được chia sẻ nếu API không hứa deep clone.

### Bài 23 — Partition

Lọc hai lần có thể tạo **hai mảng** và gọi predicate **hai lần cho nhiều phần tử**; với dữ liệu nhỏ và predicate pure, nó thường đơn giản và dễ đọc. Một partition một lượt:

~~~typescript
function partition<T>(
  source: ReadonlyArray<T>,
  predicate: (item: T) => boolean
): { yes: T[]; no: T[] } {
  const yes: T[] = [];
  const no: T[] = [];

  for (const value of source) {
    if (predicate(value)) {
      yes.push(value);
    } else {
      no.push(value);
    }
  }
  return { yes, no };
}

const result = partition(
  [1, 2, 3, 4],
  n => n % 2 === 0
);
console.log(result.yes); // [2, 4]
console.log(result.no);  // [1, 3]
~~~

Hai mảng kết quả giữ **cùng object references** nếu T là object. Không sửa source. Predicate cần ổn định để ý nghĩa “yes/no” nhất quán với chính sách.

### Bài 24 — Chốt thời điểm

Date.now() được gọi lại với từng phần tử có thể cho các thời điểm khác nhau, nhất là khi xử lý kéo dài qua một ranh giới thời gian. Nên chốt:

~~~typescript
type Entry = Readonly<{ id: string; expiresAt: number }>;

function activeAt(now: number) {
  return (entry: Entry): boolean => entry.expiresAt > now;
}

const now = Date.now(); // Shell lấy đúng một lần.
const entries: ReadonlyArray<Entry> = [
  { id: "A", expiresAt: now + 1000 },
  { id: "B", expiresAt: now - 1000 }
];

const active = entries.filter(activeAt(now));
console.log(active.map(e => e.id)); // ["A"]
~~~

**Date.now() tại shell** là effect, còn **activeAt(now)** là predicate có thể thuần túy với input ổn định. Một hệ thống có yêu cầu deadline chính xác vẫn cần quy định timezone, clock source và phạm vi snapshot.

### Bài 25 — Property-based tests

Với predicate pure/total, nguồn ổn định và collection có thứ tự:

1. **0 <= result.length <= source.length**.
2. Mọi phần tử result thỏa predicate.
3. Result là subsequence của source, giữ encounter order.
4. Duplicates thỏa điều kiện không bị loại tự động.
5. Source không bị sửa về cấu trúc/nội dung đã cam kết.
6. filter(alwaysTrue,source) bằng source về **nội dung**.
7. filter(alwaysFalse,source) là [].
8. Filter hai lần cùng p bằng filter một lần p **về nội dung**.
9. filter(p).filter(q) bằng filter(p AND q) khi đúng giả định.
10. Filter sau khi nối hai mảng bằng nối kết quả lọc riêng tương ứng.

Ngay khi mọi phần tử được giữ, **result !== source** vẫn có thể đúng về danh tính collection. Không được viết assert kiểm tra cùng identity như một luật của filter.

### Bài 26 — Thiết kế mini pipeline nghiệp vụ

Một thiết kế tách **Application Shell** và **Pure Core**:

~~~text
Shell
  authenticate / authorize request
  load raw orders và policy version từ nguồn đáng tin
  decode + validate dữ liệu theo schema/domain
  tạo immutable snapshots
      |
      v
Core
  chọn bằng paid AND amount>=minimum AND currency matches
  map Order -> Order ID
  trả danh sách ID mới
      |
      v
Shell
  gửi kết quả hoặc lỗi riêng, audit theo chính sách
~~~

Ví dụ TypeScript cho phần core:

~~~typescript
type Order = Readonly<{
  id: string;
  paid: boolean;
  amountMinor: number;
  currency: string;
}>;

type Policy = Readonly<{
  minimumMinor: number;
  currency: string;
}>;

function selectOrderIds(
  source: ReadonlyArray<Order>,
  policy: Policy
): string[] {
  const minimum = policy.minimumMinor;
  const currency = policy.currency;

  return source
    .filter(order =>
      order.paid &&
      order.amountMinor >= minimum &&
      order.currency === currency
    )
    .map(order => order.id);
}
~~~

Ví dụ Java 8 nếu Order và Policy immutable có các getter tương ứng:

~~~java
static List<String> selectOrderIds(
        List<Order> source, Policy policy) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(policy, "policy");

    return source.stream()
        .filter(order -> order.isPaid())
        .filter(order ->
            order.getAmountMinor() >= policy.getMinimumMinor()
        )
        .filter(order ->
            policy.getCurrency().equals(order.getCurrency())
        )
        .map(order -> order.getId())
        .collect(Collectors.toList());
}
~~~

Đây là **một chữ ký/implementation phác thảo**, không phải chương trình độc lập; cần import và các type domain tương ứng. Shell có trách nhiệm trả lỗi khi việc nạp JSON/policy/authorization thất bại. Core không nên biến các lỗi ấy thành “danh sách không có order phù hợp”.

Tối thiểu tám test quan trọng:

1. Paid + đủ tiền + đúng currency → ID được chọn.
2. Unpaid → không chọn dù amount cao.
3. Paid nhưng amount=499 → không chọn.
4. Paid, amount=500, đúng currency → chọn.
5. Paid, đủ tiền nhưng currency khác → không chọn.
6. Nguồn rỗng → ID list rỗng, không lỗi.
7. Nguồn không bị sửa, thứ tự ID được chọn giữ theo thứ tự nguồn.
8. JSON thiếu field/sai kiểu → decoder từ chối; **không lặng lẽ lọc**.
9. Source item identity/immutability được kiểm tra đúng hợp đồng.
10. Policy tải thất bại → có lỗi phân biệt, không giả làm policy trống.
11. Policy version và ngưỡng được chốt cho cả batch.
12. Duplicates nếu có phải được giữ hoặc loại theo một bước quy định rõ.

**Cốt lõi:** Filter không sửa nguồn khi callback cũng không can thiệp, nhưng nó **không thay thế dữ liệu bất biến, kiểm tra nguồn, phân quyền hay tính nhất quán của giao dịch**.

## 17. Tổng kết: lọc là chọn, không phải xóa nguồn

### 17.1. Bản đồ tư duy

~~~mermaid
flowchart TD
    A["Nguồn T[] / List T"] --> B["Filter với Predicate T → boolean"]
    B --> C["Kết quả: các phần tử đạt điều kiện"]
    A --> D["Cấu trúc nguồn không đổi"]
    C --> E["Thứ tự tương đối & duplicates được giữ"]
    C --> F["Reference phần tử có thể được chia sẻ"]
    B --> G["Predicate nên pure & stable"]
    G --> H["Dễ test, suy luận và hợp thành"]
    F --> I["Cần immutability/ownership khi dùng object"]
    H --> J["Pipeline filter → map → reduce"]
~~~

### 17.2. Bảng ghi nhớ nhanh

| Câu hỏi | Java 8+ | TypeScript/JavaScript |
| --- | --- | --- |
| Lọc không sửa List/mảng nguồn? | stream().filter(p).collect(...) | source.filter(p) |
| Lọc rồi làm biến đổi phần tử? | filter(...).map(...) | filter(...).map(...) |
| Có phần tử phù hợp nào? | anyMatch(p) | some(p) |
| Phần tử phù hợp đầu tiên? | filter(p).findFirst() | find(p) |
| Mọi phần tử đều phù hợp? | allMatch(p) | every(p) |
| Đếm số phần tử phù hợp? | filter(p).count() | filter(p).length hoặc đếm riêng |
| Sửa trực tiếp nguồn? | removeIf(...) — khác filter | splice(...), mutate — khác filter |
| Thời điểm thực thi lọc? | Stream.filter lazy; terminal kéo dữ liệu | Array.filter eager, synchronous |
| Nếu nguồn không có item phù hợp? | collect trả List rỗng | filter trả [] |
| Phần tử object có được clone sâu? | Không tự động | Không tự động |
| Danh sách kết quả có bảo đảm immutable? | Phụ thuộc collector/wrapper | Mảng kết quả mutable trừ khi bảo vệ thêm |

### 17.3. Checklist khi review code

1. **Yêu cầu:** Cần toàn bộ phần tử phù hợp hay chỉ một kết quả/một câu trả lời Boolean?
2. **Nguồn:** Có ai còn giữ cùng tham chiếu source? API có được phép mutation không?
3. **Predicate:** Có thực sự trả đúng/sai theo một quy tắc miền? Có đọc clock, network hoặc sửa state?
4. **Input:** Có field null/undefined/sai kiểu hoặc JSON chưa được validate không?
5. **Kết quả:** Thứ tự, duplicates và empty behavior có đúng kỳ vọng không?
6. **Identity:** Item được chọn có còn là cùng object không? Downstream có sửa object đó không?
7. **Immutability:** Readonly type, unmodifiable List và deep immutable data đã được phân biệt chưa?
8. **Java Stream:** Terminal nào kích hoạt pipeline? Có dùng lại Stream sau terminal không?
9. **Short-circuit:** Có cần findFirst/anyMatch thay vì collect toàn bộ không?
10. **Performance:** Có cấp phát mảng trung gian, gọi database trong callback hoặc tải nhiều dữ liệu không cần thiết không?
11. **Đồng thời:** Nguồn có bị thay đổi trong lúc duyệt/parallel execution không?
12. **Bảo mật:** Lọc ở client có vô tình để lộ dữ liệu không được phép không?
13. **Đo lường:** Có benchmark/monitoring đại diện trước khi tối ưu hay không?
14. **Kiểm thử:** Đã có test dữ liệu biên, bất biến nguồn, shallow references, lỗi và trường hợp rỗng chưa?

### 17.4. Sáu nguyên tắc cốt lõi

**Một:** Filter trả collection phần tử được chọn; nó **không thay đổi collection nguồn** theo hợp đồng chuẩn khi callback không can thiệp.

**Hai:** Filter là **hàm bậc cao** vì nhận predicate, và predicate nên thuần túy để việc lọc dễ suy luận cũng như hợp thành.

**Ba:** Một phép filter có thể **không sửa cấu trúc nguồn** mà kết quả vẫn chia sẻ tham chiếu với phần tử mutable. Muốn dữ liệu bất biến sâu phải có thiết kế riêng.

**Bốn:** Trong **Java 8**, Stream.filter là bước trung gian lazy, terminal như collect kích hoạt đánh giá; trong **JavaScript**, Array.filter là phép xử lý đồng bộ tạo mảng kết quả ngay.

**Năm:** Chọn API theo **đúng câu hỏi**: cần tất cả thì filter; cần một thì find; cần có/không thì some/anyMatch; cần đếm thì count. Không tạo kết quả không cần thiết.

**Sáu:** Type checking, filtering và immutability không thay thế **runtime validation, policy snapshots, transaction consistency hoặc authorization enforcement**.

### 17.5. Kết luận

**Lọc (filter) theo điều kiện mà không sửa nguồn** là một phép biến đổi cơ bản của **FUNCTIONAL_PROGRAMMING**: giữ những phần tử thỏa predicate và trả chúng trong một collection kết quả độc lập, qua đó bảo toàn dữ liệu nguồn để tái sử dụng và kiểm thử. Nhờ predicate được truyền như một function value, cùng thuật toán duyệt có thể áp dụng cho nhiều chính sách mà không phải sao chép vòng lặp.

Giá trị của filter không nằm ở việc cú pháp ngắn hơn for, mà ở **hợp đồng rõ ràng**: phần tử nào được giữ, thứ tự thế nào, nguồn và kết quả thuộc quyền sở hữu của ai, và callback có tác dụng phụ hay không. Hiểu cả **shallow aliasing, lazy/eager evaluation, những quy tắc đại số chỉ đúng với predicate thuần túy và giới hạn dữ liệu runtime** giúp áp dụng filter đúng cách trong các pipeline phần mềm thực tế.
