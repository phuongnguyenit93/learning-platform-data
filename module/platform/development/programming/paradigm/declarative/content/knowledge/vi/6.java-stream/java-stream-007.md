# Encounter order và lựa chọn có bảo toàn thứ tự hay không

Java Stream cho phép mô tả một chuỗi phép biến đổi trên dữ liệu: lọc phần tử, ánh xạ giá trị, loại trùng, sắp xếp, giới hạn kết quả hoặc thu thập thành một cấu trúc mới. Khi đọc một pipeline, ta thường chú ý đến điều kiện và phép biến đổi. Nhưng còn một câu hỏi quan trọng: **các phần tử được xử lý và trả về theo thứ tự nào?**

Stream có thể mang một thứ tự gặp phần tử (*encounter order*) được xác định bởi nguồn dữ liệu hoặc bởi một phép toán trong pipeline. Một số thao tác bảo toàn thứ tự đó; một số thao tác tạo ra thứ tự mới; một số thao tác không yêu cầu bảo toàn thứ tự để engine có thêm tự do tối ưu. Trong xử lý song song, thứ tự thực thi thực tế có thể khác thứ tự logic của kết quả.

Hiểu đúng các khái niệm này giúp tránh những lỗi khó phát hiện như chọn nhầm phần tử đầu tiên, tạo danh sách không ổn định, phân trang sai hoặc dựa vào thứ tự tình cờ của một `HashSet`. Đây cũng là một phần của tư duy khai báo: lập trình viên nêu rõ thứ tự nào có ý nghĩa đối với kết quả, còn Stream runtime quyết định cách thực hiện trong giới hạn hợp đồng đó.

## 1. Encounter order là gì?

*Encounter order* là thứ tự mà một Stream xác định để các phần tử được xem là xuất hiện trong pipeline. Thứ tự này thường đến từ nguồn dữ liệu.

Ví dụ với `List`:

```java
List<String> names = List.of("An", "Bình", "Chi");

names.stream()
    .forEachOrdered(System.out::println);
```

Danh sách có encounter order theo vị trí phần tử: `An`, `Bình`, `Chi`. Một Stream tuần tự từ danh sách này thường duyệt theo thứ tự đó; Stream song song vẫn có thể giữ thứ tự logic của kết quả nếu pipeline và thao tác kết thúc yêu cầu bảo toàn nó.

Encounter order không đồng nghĩa với:

- **Thứ tự xử lý thực tế:** thứ tự các worker hoặc thread bắt đầu hay hoàn tất công việc.
- **Thứ tự sắp xếp theo giá trị:** thứ tự được tạo bởi `sorted()` hoặc một comparator.
- **Thứ tự hiển thị cuối cùng:** thứ tự phần tử được in, ghi ra tệp hoặc trả về cho caller.

Ba khái niệm này có thể trùng nhau, nhưng không được mặc định là giống nhau. Ví dụ, một Stream song song có thể xử lý phần tử `Chi` trước `An`, nhưng `toList()` trên Stream có encounter order vẫn có thể trả danh sách theo thứ tự `An`, `Bình`, `Chi`.

## 2. Nguồn dữ liệu có hoặc không có encounter order

Một số nguồn xác định thứ tự rõ ràng; một số nguồn không cam kết thứ tự.

| Nguồn | Đặc điểm thứ tự thường gặp |
|---|---|
| `List` và mảng | Có thứ tự theo vị trí phần tử |
| `LinkedHashSet` | Có thứ tự theo thứ tự chèn |
| `TreeSet` | Có thứ tự theo thứ tự tự nhiên hoặc comparator |
| `Stream.iterate(...)` | Tạo chuỗi phần tử có thứ tự |
| `HashSet` | Không cam kết encounter order |
| `HashMap.keySet()` | Không cam kết thứ tự lặp qua khóa |
| `Stream.generate(...)` | Tạo Stream vô hạn không có encounter order |

Ví dụ, hai cách tạo tập hợp có hợp đồng thứ tự khác nhau:

```java
Set<String> unordered = new HashSet<>();
unordered.add("An");
unordered.add("Bình");
unordered.add("Chi");

Set<String> insertionOrdered = new LinkedHashSet<>();
insertionOrdered.add("An");
insertionOrdered.add("Bình");
insertionOrdered.add("Chi");
```

Không nên viết chương trình giả định `HashSet` luôn trả về theo thứ tự chèn. Một lần chạy có thể tình cờ hiển thị theo một thứ tự quen thuộc, nhưng đó không phải cam kết của kiểu dữ liệu. Nếu thứ tự chèn là yêu cầu, hãy chọn `LinkedHashSet`; nếu cần thứ tự theo khóa, hãy chọn `TreeSet` hoặc sắp xếp tường minh.

Trong Java, đặc tính thứ tự của nguồn thường được biểu diễn qua `Spliterator` characteristic `ORDERED`. Người viết ứng dụng không cần tự kiểm tra characteristic trong mọi pipeline, nhưng hiểu rằng Stream lấy hợp đồng thứ tự từ nguồn và các phép toán là rất hữu ích khi thiết kế API.

## 3. Các phép toán bảo toàn, tạo mới hoặc loại bỏ thứ tự

### 3.1. filter và map bảo toàn encounter order

Với một Stream có thứ tự, `filter` loại bỏ phần tử không thỏa điều kiện nhưng giữ thứ tự tương đối của các phần tử còn lại. `map` thay đổi giá trị phần tử nhưng giữ vị trí logic tương ứng.

```java
List<String> result = List.of("An", "Bình", "Chi", "Dũng").stream()
    .filter(name -> name.length() <= 3)
    .map(String::toUpperCase)
    .toList();
```

Kết quả giữ thứ tự của các phần tử được chọn từ nguồn. Nếu `An`, `Chi` là các phần tử thỏa điều kiện, chúng vẫn xuất hiện theo thứ tự ban đầu.

`flatMap` cũng ghép các phần tử từ Stream con theo thứ tự encounter của Stream ngoài và thứ tự encounter của từng Stream con khi các Stream đó có thứ tự. Điều này cho phép làm phẳng cấu trúc mà vẫn giữ quan hệ thứ tự được xác định.

### 3.2. sorted tạo thứ tự theo tiêu chí

`sorted()` sắp xếp theo thứ tự tự nhiên; `sorted(comparator)` sắp xếp theo comparator được cung cấp:

```java
List<String> sortedNames = names.stream()
    .sorted(Comparator.comparing(String::length)
        .thenComparing(Comparator.naturalOrder()))
    .toList();
```

Sau `sorted`, encounter order của pipeline là thứ tự theo comparator. Với Stream có thứ tự, phép sắp xếp là ổn định (*stable*): các phần tử được xem là bằng nhau theo comparator giữ thứ tự tương đối trước đó. Với Stream không có thứ tự, không có cam kết ổn định theo một thứ tự đầu vào vốn không được xác định.

`sorted` thường là thao tác có trạng thái (*stateful*): engine có thể phải thu thập và sắp xếp nhiều phần tử trước khi phát kết quả. Vì vậy, nó có thể tốn bộ nhớ và làm giảm khả năng xử lý từng phần tử ngay khi đến.

### 3.3. distinct giữ phần tử đầu tiên trong Stream có thứ tự

`distinct()` loại bỏ các phần tử trùng nhau theo `equals()` và `hashCode()`:

```java
List<String> unique = List.of("An", "Bình", "An", "Chi", "Bình")
    .stream()
    .distinct()
    .toList();
```

Với Stream có encounter order, `distinct()` giữ lần xuất hiện đầu tiên của mỗi giá trị và bảo toàn thứ tự tương đối của các giá trị còn lại. Với Stream không có thứ tự, không có bảo đảm phần tử đại diện nào trong nhóm trùng sẽ được giữ.

### 3.4. unordered loại bỏ yêu cầu bảo toàn thứ tự

`unordered()` tạo một Stream tương đương về các phần tử nhưng bỏ ràng buộc encounter order. Nó **không có nghĩa là xáo trộn dữ liệu**. Nó nói với runtime rằng thứ tự không còn là một phần của hợp đồng kết quả.

```java
long count = orders.parallelStream()
    .unordered()
    .filter(Order::isPaid)
    .count();
```

Nếu chỉ cần đếm số đơn đã thanh toán, thứ tự không ảnh hưởng đến kết quả. Bỏ ràng buộc thứ tự có thể giúp một số pipeline song song thực hiện `distinct`, `limit` hoặc các thao tác khác hiệu quả hơn. Tuy nhiên, nếu caller cần danh sách theo thứ tự ban đầu, không được loại bỏ ràng buộc đó.

Sau `unordered()`, một phép `sorted()` vẫn có thể tạo thứ tự mới theo comparator. Khi đó thứ tự được định nghĩa bởi `sorted`, không phải bởi nguồn ban đầu.

## 4. Thứ tự của thao tác kết thúc

Một pipeline có thể bảo toàn encounter order ở các bước trung gian, nhưng thao tác kết thúc quyết định cách kết quả được quan sát.

### 4.1. forEach và forEachOrdered

`forEach` thực hiện hành động trên các phần tử. Với xử lý song song, thứ tự hành động không được bảo đảm theo encounter order:

```java
orders.parallelStream()
    .forEach(order -> System.out.println(order.id()));
```

Các thread có thể xử lý và in kết quả theo thứ tự khác nhau. Nếu cần thực hiện hành động theo encounter order, dùng `forEachOrdered`:

```java
orders.parallelStream()
    .forEachOrdered(order -> System.out.println(order.id()));
```

`forEachOrdered` bảo đảm thứ tự hành động theo encounter order nếu Stream có thứ tự. Hành động cho một phần tử xảy ra trước hành động của phần tử tiếp theo trong thứ tự đó. Runtime vẫn có thể chọn thread thực hiện từng hành động; không nên giả định toàn bộ callback chạy trên một thread duy nhất.

`forEachOrdered` có thể giảm mức song song hữu ích vì các hành động phải được quan sát theo thứ tự. Chỉ dùng khi thứ tự của tác dụng phụ là yêu cầu thật sự. Nếu chỉ cần tính kết quả, hãy ưu tiên phép biến đổi và collector phù hợp thay vì ghi trạng thái dùng chung trong `forEach`.

### 4.2. findFirst và findAny

`findFirst()` trả về phần tử đầu tiên theo encounter order nếu Stream có thứ tự:

```java
Optional<Order> firstPaid = orders.stream()
    .filter(Order::isPaid)
    .findFirst();
```

Nếu nguồn là danh sách có thứ tự, kết quả là đơn đã thanh toán đầu tiên trong danh sách. Nếu Stream không có encounter order, `findFirst()` có thể trả về bất kỳ phần tử nào.

`findAny()` được thiết kế để trả về một phần tử bất kỳ phù hợp:

```java
Optional<Order> anyPaid = orders.parallelStream()
    .filter(Order::isPaid)
    .findAny();
```

`findAny()` có tính không xác định có chủ đích (*nondeterministic*): runtime được tự do chọn phần tử có thể tìm thấy thuận tiện, đặc biệt trong xử lý song song. Nếu nghiệp vụ yêu cầu phần tử đầu tiên, không thay `findFirst()` bằng `findAny()` chỉ vì muốn tăng tốc.

### 4.3. limit và skip

Với Stream có thứ tự:

- `limit(n)` giữ tối đa n phần tử đầu tiên.
- `skip(n)` bỏ qua n phần tử đầu tiên rồi phát phần còn lại.

```java
List<Order> firstTen = orders.stream()
    .filter(Order::isPaid)
    .limit(10)
    .toList();
```

Nếu Stream đã được `unordered()`, runtime có thể chọn bất kỳ n phần tử để giữ hoặc bỏ. Điều này có thể cải thiện hiệu năng song song nhưng không phù hợp với phân trang yêu cầu ổn định.

Trong pipeline song song có thứ tự, `limit` và `skip` có thể tốn kém vì runtime phải xác định chính xác phần tử nào thuộc prefix của toàn bộ Stream. Nếu thứ tự không quan trọng, `unordered()` trước các thao tác này có thể giúp runtime có thêm lựa chọn.

### 4.4. takeWhile và dropWhile

Với Stream có thứ tự, `takeWhile(predicate)` giữ phần prefix dài nhất mà mọi phần tử đều thỏa điều kiện; `dropWhile(predicate)` bỏ phần prefix đó và giữ phần còn lại.

```java
List<Integer> prefix = Stream.of(2, 4, 6, 7, 8, 10)
    .takeWhile(n -> n % 2 == 0)
    .toList();
// [2, 4, 6]
```

Khi gặp `7`, prefix kết thúc; các số chẵn phía sau không được lấy lại. Trên Stream không có thứ tự, khái niệm prefix không còn ý nghĩa. Kết quả của `takeWhile` và `dropWhile` có thể là một tập con phù hợp với hợp đồng của Stream không thứ tự, không phải một đoạn liên tục theo nguồn ban đầu.

## 5. Thứ tự trong Stream tuần tự và song song

Một Stream tuần tự thường thực hiện các phần tử theo encounter order của nguồn nếu các phép toán và thao tác kết thúc có ý nghĩa thứ tự. Một Stream song song chia dữ liệu thành các phần để nhiều thread xử lý đồng thời.

Điểm cần phân biệt:

| Khái niệm | Stream tuần tự | Stream song song |
|---|---|---|
| Thứ tự nguồn | Có thể được xác định bởi nguồn | Vẫn có thể được xác định bởi nguồn |
| Thứ tự xử lý | Thường theo trình tự pipeline | Các phần có thể chạy đồng thời và hoàn tất khác thứ tự |
| Kết quả của thao tác có thứ tự | Theo hợp đồng encounter order | Vẫn phải tuân thủ encounter order nếu thao tác yêu cầu |
| `forEach` | Không nên dùng làm hợp đồng thứ tự | Không bảo đảm encounter order |
| `forEachOrdered` | Theo encounter order nếu có | Theo encounter order nếu có, có thể giảm song song |

Ví dụ, `map` trên một Stream song song có thể được gọi trên các phần tử theo thứ tự thời gian không giống nguồn. Nhưng khi thu kết quả của một Stream có thứ tự bằng `toList()`, danh sách kết quả vẫn theo encounter order.

```java
List<Integer> doubled = IntStream.range(0, 8)
    .parallel()
    .map(n -> n * 2)
    .boxed()
    .toList();

// Danh sách giữ thứ tự logic: 0, 2, 4, 6, 8, 10, 12, 14
```

Không nên suy ra thứ tự thực thi từ thứ tự kết quả. Nếu callback ghi log, cập nhật bộ đếm hoặc gọi dịch vụ bên ngoài, thứ tự những tác dụng phụ đó có thể khác với thứ tự danh sách cuối cùng.

## 6. Collector và thứ tự của cấu trúc kết quả

Collector quyết định cách các phần tử được tích lũy thành kết quả. Không phải mọi collector đều có cùng hợp đồng thứ tự.

### 6.1. List và Set

`Collectors.toList()` thu thập phần tử thành `List` theo encounter order của Stream. Nó không cam kết loại List cụ thể, khả năng sửa đổi hay tính an toàn luồng.

`Stream.toList()` (từ Java 16) cũng giữ encounter order nếu Stream có thứ tự, nhưng trả về danh sách không thể sửa đổi. Cần phân biệt hai API này khi caller cần thêm, xóa hoặc thay thế phần tử.

`Collectors.toSet()` không bảo đảm loại Set hoặc thứ tự lặp. Nếu cần giữ thứ tự encounter, có thể chỉ định cấu trúc đích:

```java
LinkedHashSet<String> names = stream
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

`LinkedHashSet` giữ thứ tự chèn của các phần tử được thêm vào. Với Stream có encounter order và collector được dùng tuần tự hoặc được kết hợp đúng theo hợp đồng, kết quả giữ thứ tự phần tử được thu thập.

### 6.2. Map và thứ tự khóa

Các collector như `toMap` và `groupingBy` không cam kết một loại Map cụ thể nếu không chỉ định supplier. Do đó, không nên giả định thứ tự lặp qua key của Map kết quả.

Nếu cần giữ thứ tự khóa theo lần xuất hiện đầu tiên, có thể dùng `LinkedHashMap`:

```java
Map<String, List<Order>> byCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

Nếu cần khóa được sắp xếp, dùng `TreeMap`:

```java
Map<String, List<Order>> byCustomerSorted = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        TreeMap::new,
        Collectors.toList()
    ));
```

Ở ví dụ thứ nhất, thứ tự key là thứ tự chèn theo lần đầu gặp khách hàng. Ở ví dụ thứ hai, key được sắp xếp theo thứ tự tự nhiên. Thứ tự phần tử bên trong mỗi danh sách là vấn đề riêng; `Collectors.toList()` giữ encounter order của các phần tử thuộc nhóm trong Stream có thứ tự.

### 6.3. Collector UNORDERED và CONCURRENT

Một collector có characteristic `UNORDERED` cho phép kết quả không phụ thuộc encounter order. `CONCURRENT` cho phép accumulator được gọi đồng thời trên cùng một container kết quả trong các điều kiện được collector và runtime hỗ trợ.

`groupingByConcurrent` là collector đồng thời và không bảo đảm thứ tự các phần tử trong nhóm. Nó có thể phù hợp khi thứ tự không quan trọng và cần gom nhóm song song. Nếu thứ tự là yêu cầu nghiệp vụ, hãy chọn collector có hợp đồng phù hợp hoặc sắp xếp kết quả sau khi thu thập.

Không nên nhầm việc một Map có thứ tự key với thứ tự của các giá trị trong từng nhóm. Cần xác định cả hai nếu caller phụ thuộc vào chúng.

## 7. Reduce, tính kết hợp và kết quả trong xử lý song song

`reduce` kết hợp các phần tử thành một giá trị. Với xử lý song song, runtime có thể chia Stream thành các phần, tính kết quả trung gian rồi kết hợp lại. Vì thế, hàm tích lũy phải có tính kết hợp (*associative*) và identity phải đúng với phép toán.

Ví dụ tổng số tiền:

```java
long total = amounts.parallelStream()
    .reduce(0L, Long::sum);
```

Phép cộng có tính kết hợp trong miền số nguyên không tràn theo mô hình toán học; trong Java, tràn `long` vẫn cần được xem xét nếu giá trị có thể vượt phạm vi. Với số thực dấu phẩy động, sai khác làm tròn có thể khiến kết quả thay đổi nhẹ khi thứ tự kết hợp thay đổi.

Không nên dùng `reduce` với accumulator có tác dụng phụ hoặc dựa vào biến mutable dùng chung. Nếu cần tích lũy vào container mutable, dùng `collect` với Collector phù hợp.

Thứ tự encounter và thứ tự nhóm phép toán là hai vấn đề khác nhau. Một phép toán có tính kết hợp cho phép thay đổi cách đặt dấu ngoặc khi kết hợp từng phần; nếu phép toán không kết hợp, kết quả có thể thay đổi khi pipeline chạy song song. Hãy chọn phép toán đúng với hợp đồng toán học, không cố dựa vào thứ tự gọi callback.

## 8. unordered có thể giúp tối ưu khi nào?

Giữ encounter order có chi phí. Trong một số pipeline song song, runtime phải phối hợp các phần xử lý để bảo đảm prefix, loại trùng ổn định hoặc phát kết quả theo thứ tự. Nếu thứ tự không có ý nghĩa nghiệp vụ, bỏ ràng buộc có thể giúp giảm chi phí phối hợp.

Ví dụ, nếu chỉ cần lấy một mẫu bất kỳ gồm tối đa 100 mã sản phẩm khác nhau:

```java
Set<String> sample = productIds.parallelStream()
    .unordered()
    .distinct()
    .limit(100)
    .collect(Collectors.toSet());
```

Kết quả là một tập gồm tối đa 100 mã khác nhau. Không có cam kết rằng đây là 100 mã xuất hiện đầu tiên, cũng không có thứ tự hiển thị. Đây là điều chấp nhận được nếu mục tiêu là lấy một mẫu bất kỳ.

Nếu yêu cầu là 100 sản phẩm đầu tiên theo danh sách nhập vào, không được bỏ encounter order:

```java
List<String> firstHundred = productIds.stream()
    .distinct()
    .limit(100)
    .toList();
```

`unordered()` không phải một nút tăng tốc mặc định. Trước khi dùng, hãy hỏi: thứ tự có phải một phần của kết quả mà caller nhìn thấy hoặc nghiệp vụ dựa vào không? Nếu có, bỏ thứ tự sẽ làm thay đổi hợp đồng.

## 9. Tính xác định và các nguồn gây kết quả không ổn định

Một pipeline có encounter order vẫn có thể chứa hành vi không xác định nếu logic ứng dụng dựa vào trạng thái dùng chung, thời gian hiện tại, số ngẫu nhiên hoặc dữ liệu bên ngoài thay đổi.

### 9.1. Tác dụng phụ trong map/filter/peek

Không nên sửa trạng thái dùng chung trong các hàm trung gian:

```java
List<Integer> results = new ArrayList<>();

numbers.parallelStream()
    .map(n -> {
        results.add(n * 2); // Không an toàn khi nhiều thread cùng ghi
        return n * 2;
    })
    .toList();
```

Đoạn mã có nguy cơ race condition vì nhiều thread sửa cùng `ArrayList`. Ngay cả khi thay bằng collection thread-safe, việc dựa vào thứ tự tác dụng phụ vẫn không phù hợp với mô hình xử lý song song.

Hãy biểu diễn phép biến đổi bằng giá trị trả về và để collector tích lũy kết quả:

```java
List<Integer> results = numbers.parallelStream()
    .map(n -> n * 2)
    .toList();
```

`peek` hữu ích cho gỡ lỗi và quan sát pipeline, nhưng không nên dùng để thực hiện tác dụng phụ nghiệp vụ. Một số pipeline có thể tối ưu bỏ qua việc đánh giá một số phần tử nếu điều đó không ảnh hưởng kết quả cuối; vì thế không được dựa vào `peek` để bảo đảm một hành động được thực hiện.

### 9.2. Dữ liệu nguồn không có thứ tự

Nếu nguồn là `HashSet`, không có thứ tự đầu vào được cam kết. Gọi `findFirst()` không tạo ra một quy tắc chọn ổn định theo thứ tự chèn. Nếu cần lựa chọn xác định, hãy sắp xếp theo khóa hoặc dùng nguồn có thứ tự phù hợp.

### 9.3. Comparator không tạo thứ tự đủ phân biệt

Nếu comparator trả về 0 cho nhiều phần tử, các phần tử đó được xem là ngang nhau theo tiêu chí sắp xếp. Trên Stream có thứ tự, `sorted` ổn định và giữ thứ tự tương đối ban đầu của các phần tử ngang nhau. Nếu nguồn không có thứ tự hoặc thứ tự ban đầu không được xác định, kết quả giữa các phần tử ngang nhau cũng không có cơ sở ổn định.

Khi nghiệp vụ cần kết quả lặp lại, thêm tiêu chí phụ duy nhất:

```java
orders.stream()
    .sorted(Comparator.comparing(Order::createdAt)
        .thenComparing(Order::id))
    .toList();
```

Nếu `id` duy nhất, comparator tạo thứ tự toàn phần cho các đơn hàng, giả sử các giá trị được so sánh hợp lệ.

## 10. Chọn cách viết theo hợp đồng thứ tự

| Nhu cầu | Cách viết gợi ý | Bảo đảm cần hiểu |
|---|---|---|
| Giữ thứ tự nguồn sau khi lọc | `filter(...).toList()` trên Stream có thứ tự | Phần tử còn lại giữ thứ tự tương đối |
| Sắp xếp theo tiêu chí | `sorted(comparator)` | Thứ tự theo comparator; ổn định với Stream có thứ tự |
| Lấy phần tử đầu tiên | `findFirst()` | Đầu tiên theo encounter order nếu có |
| Lấy bất kỳ phần tử phù hợp | `findAny()` | Không cam kết phần tử được chọn ổn định |
| Thực hiện tác dụng phụ theo thứ tự | `forEachOrdered()` | Hành động theo encounter order nếu có |
| Chỉ cần đếm hoặc kiểm tra tồn tại | `count()`, `anyMatch()` | Không cần tạo thứ tự đầu ra |
| Lấy tối đa n phần tử bất kỳ | `unordered().limit(n)` | Không bảo đảm prefix ban đầu |
| Giữ thứ tự chèn trong Set | `toCollection(LinkedHashSet::new)` | Cấu trúc đích giữ thứ tự chèn |
| Giữ thứ tự key trong Map | Chỉ định `LinkedHashMap` hoặc `TreeMap` | Thứ tự theo chèn hoặc theo khóa |

Một lựa chọn tốt bắt đầu từ hợp đồng đầu ra. Nếu caller cần danh sách theo thứ tự nguồn, hãy giữ Stream có thứ tự và dùng thao tác kết thúc phù hợp. Nếu chỉ cần một tập kết quả, một số đếm hoặc một phần tử bất kỳ, không cần trả chi phí cho thứ tự không được sử dụng.

## 11. Kiểm thử encounter order

Kiểm thử chỉ xác nhận các phần tử có mặt là chưa đủ nếu thứ tự cũng là yêu cầu. Ví dụ, hai danh sách `[A, B, C]` và `[C, A, B]` có cùng tập phần tử nhưng khác thứ tự.

Một số cách kiểm thử:

1. **Kiểm tra danh sách theo thứ tự:** so sánh trực tiếp List mong đợi và List thực tế khi encounter order là hợp đồng.
2. **Kiểm tra tập hợp không thứ tự:** so sánh Set hoặc tần suất phần tử thay vì vị trí.
3. **So sánh tuần tự và song song:** với pipeline có thứ tự, xác minh kết quả thu thập tuân thủ cùng encounter order; không so sánh thứ tự callback của `forEach`.
4. **Kiểm tra tie:** tạo nhiều phần tử bằng nhau theo comparator và xác minh quy tắc phụ hoặc tính ổn định cần thiết.
5. **Kiểm tra nguồn không thứ tự:** không viết test yêu cầu một thứ tự cụ thể từ `HashSet` hoặc `HashMap`.
6. **Kiểm tra tác dụng phụ:** xác minh pipeline không dựa vào thứ tự thread hoặc sửa trạng thái dùng chung.

Ví dụ kiểm tra kết quả tuần tự và song song:

```java
List<Integer> input = IntStream.range(0, 10_000)
    .boxed()
    .toList();

List<Integer> sequential = input.stream()
    .filter(n -> n % 3 == 0)
    .map(n -> n * 2)
    .toList();

List<Integer> parallel = input.parallelStream()
    .filter(n -> n % 3 == 0)
    .map(n -> n * 2)
    .toList();

assert sequential.equals(parallel);
```

Vì nguồn List có thứ tự và các thao tác lọc/ánh xạ bảo toàn encounter order, hai danh sách phải bằng nhau theo cả phần tử lẫn thứ tự. Nếu thêm `unordered()` hoặc dùng nguồn không có thứ tự, không nên giữ kỳ vọng đó trừ khi một thao tác sau như `sorted()` thiết lập lại thứ tự.

## 12. Checklist khi thiết kế Stream có yêu cầu thứ tự

1. Nguồn dữ liệu có encounter order được cam kết không?
2. Thứ tự nguồn có ý nghĩa nghiệp vụ hay chỉ là chi tiết triển khai?
3. Các phép toán trung gian có bảo toàn thứ tự, tạo thứ tự mới hay loại bỏ ràng buộc?
4. `sorted()` có comparator đủ phân biệt các phần tử cần sắp xếp không?
5. Có dùng `distinct`, `limit`, `skip`, `takeWhile` hoặc `dropWhile` mà phụ thuộc thứ tự không?
6. Terminal operation là `forEach`, `forEachOrdered`, `findFirst` hay `findAny`? Hợp đồng nào phù hợp?
7. Collector có bảo đảm thứ tự List, Set hoặc Map mà caller cần không?
8. Khi chạy song song, có đang nhầm thứ tự xử lý với thứ tự kết quả không?
9. Có thể dùng `unordered()` mà không thay đổi ý nghĩa kết quả không?
10. Có tác dụng phụ hoặc trạng thái dùng chung khiến kết quả phụ thuộc lịch chạy thread không?
11. Kiểm thử đã xác minh cả nội dung lẫn thứ tự theo đúng hợp đồng chưa?

Encounter order là một phần của ngữ nghĩa Stream khi nguồn hoặc pipeline xác định thứ tự. Một số thao tác giữ thứ tự đó, một số thao tác như `sorted` tạo thứ tự mới, và `unordered` cho runtime quyền bỏ ràng buộc. Trong xử lý song song, thứ tự tính toán có thể thay đổi mà kết quả logic vẫn giữ thứ tự yêu cầu. Khi xác định rõ caller cần thứ tự nào, ta có thể chọn đúng thao tác Stream, collector và mức song song mà không dựa vào hành vi tình cờ.
