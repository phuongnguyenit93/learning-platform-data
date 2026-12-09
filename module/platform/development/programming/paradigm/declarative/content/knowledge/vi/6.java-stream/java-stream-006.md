# Tính lười, đánh giá ngắn mạch và thời điểm phép tính chạy

Java Stream cho phép mô tả các phép lọc, biến đổi và tổng hợp trên một nguồn dữ liệu. Một đặc điểm quan trọng của Stream là **các phép trung gian thường được đánh giá lười**: khi gọi **filter**, **map** hay **sorted**, chương trình chủ yếu xây dựng pipeline; việc duyệt phần tử thường chỉ bắt đầu khi có thao tác đầu cuối. Một số thao tác đầu cuối và trung gian còn có thể kết thúc sớm khi đã đủ thông tin để xác định kết quả. Cơ chế này được gọi là **đánh giá ngắn mạch** (short-circuit evaluation).

Hiểu thời điểm và phạm vi đánh giá giúp ta dự đoán được pipeline nào thực sự chạy, vì sao một phần tử không được xử lý, tại sao một phép tính không kết thúc với nguồn vô hạn, và vì sao không nên đặt tác dụng phụ vào các hàm lambda của Stream.

Các ví dụ dùng một số API theo phiên bản Java: Stream API có từ Java 8; **List.of** có từ Java 9; **takeWhile** có từ Java 9; **Stream.toList** có từ Java 16. Nếu dùng Java 8, có thể thay **List.of** bằng một nguồn tương thích như **Arrays.asList** và thay **toList()** bằng **collect(Collectors.toList())**. Cần nhập các kiểu và lớp tiện ích tương ứng trong mã thực tế.

## 1. Pipeline Stream gồm những phần nào?

Một pipeline thường có ba phần:

1. **Nguồn dữ liệu** (source): nơi cung cấp phần tử, chẳng hạn **Collection**, mảng, hàm tạo Stream hoặc luồng dữ liệu từ tệp.
2. **Các phép trung gian** (intermediate operations): mô tả cách lọc, chuyển đổi, sắp xếp hoặc giới hạn phần tử.
3. **Thao tác đầu cuối** (terminal operation): yêu cầu kết quả hoặc yêu cầu thực hiện một hành động trên các phần tử.

Ví dụ:

~~~java
List<String> names = people.stream()       // nguồn
    .filter(Person::isActive)               // phép trung gian
    .map(Person::name)                      // phép trung gian
    .map(String::toUpperCase)               // phép trung gian
    .toList();                              // thao tác đầu cuối
~~~

Có thể đọc pipeline như một đặc tả:

- Lấy các phần tử từ people.
- Chỉ giữ người đang hoạt động.
- Chuyển mỗi người thành tên.
- Chuyển tên thành chữ hoa.
- Thu kết quả thành một danh sách.

Người viết mô tả phép biến đổi mong muốn; thư viện Stream điều phối cách duyệt nguồn và chuyển phần tử qua các bước. Với pipeline tuần tự thông thường, các phép biến đổi có thể được kết hợp trong một lần duyệt, thay vì tạo một danh sách trung gian sau mỗi bước.

## 2. Phép trung gian thường được đánh giá lười

Các thao tác như **filter**, **map**, **flatMap**, **distinct**, **sorted**, **limit** và **skip** là phép trung gian. Chúng trả về một Stream mới và có thể được nối tiếp với các thao tác khác.

Ví dụ:

~~~java
Stream<String> pipeline = names.stream()
    .filter(name -> name.length() >= 5)
    .map(String::toUpperCase);
~~~

Ngay sau đoạn mã này, biến pipeline đại diện cho một chuỗi thao tác đã được mô tả. Các tên chưa nhất thiết đã được đọc, kiểm tra độ dài hay chuyển thành chữ hoa.

Khi thêm thao tác đầu cuối:

~~~java
List<String> result = pipeline.toList();
~~~

Stream mới bắt đầu được tiêu thụ để tạo kết quả. Với một pipeline tuần tự, phần tử thường được lấy từ nguồn rồi lần lượt đi qua các phép trung gian. Nếu phần tử không vượt qua filter, nó không đi tiếp đến map.

### 2.1. Vì sao dùng đánh giá lười?

Đánh giá lười có một số lợi ích:

- **Tránh tính toán khi không cần:** nếu pipeline không có thao tác đầu cuối, các phép biến đổi thường không chạy.
- **Giảm dữ liệu trung gian:** các phép lọc và ánh xạ có thể được thực hiện nối tiếp trên từng phần tử.
- **Dừng sớm:** thao tác ngắn mạch có thể yêu cầu dừng khi đã biết kết quả.
- **Tách mô tả khỏi điều phối:** người viết tập trung vào phép biến đổi, còn thư viện quyết định cách duyệt và phối hợp các bước.

Đánh giá lười không có nghĩa mọi thao tác đều miễn phí trước khi chạy. Việc gọi phương thức vẫn có thể kiểm tra đối số, tạo đối tượng pipeline hoặc ném lỗi nếu tham số không hợp lệ. Điểm chính là các phép biến đổi trên từng phần tử thường chưa được thực hiện cho đến khi pipeline được tiêu thụ.

### 2.2. Không có thao tác đầu cuối thì thường không có phép duyệt

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4);

numbers.stream()
    .filter(n -> {
        System.out.println("Kiểm tra " + n);
        return n % 2 == 0;
    })
    .map(n -> n * n);
~~~

Đoạn mã trên tạo pipeline rồi bỏ kết quả. Không có thao tác đầu cuối nên các phần tử thường không được duyệt và dòng println trong filter không được thực hiện.

Nếu muốn thu kết quả, cần thêm thao tác đầu cuối:

~~~java
List<Integer> squares = numbers.stream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * n)
    .toList();
~~~

Kết quả là [4, 16].

## 3. Thao tác đầu cuối kích hoạt pipeline

Thao tác đầu cuối (terminal operation) tiêu thụ Stream để tạo kết quả hoặc thực hiện hành động. Một số thao tác thường gặp:

| Thao tác | Kết quả | Có thể ngắn mạch? |
|---|---|---|
| toList() / collect() | Danh sách hoặc cấu trúc kết quả | Thông thường không |
| forEach() | Thực hiện hành động trên từng phần tử | Không |
| count() | Số phần tử | Không theo định nghĩa chung; runtime có thể tối ưu bỏ duyệt trong một số trường hợp |
| sum() | Tổng giá trị số | Không |
| min() / max() | Giá trị nhỏ nhất/lớn nhất | Không |
| reduce() | Kết quả kết hợp các phần tử | Không |
| anyMatch() | Có ít nhất một phần tử thỏa điều kiện không | Có |
| allMatch() | Mọi phần tử có thỏa điều kiện không | Có |
| noneMatch() | Không có phần tử nào thỏa điều kiện không | Có |
| findFirst() / findAny() | Một phần tử tìm được | Có |

“Không ngắn mạch” ở bảng này nghĩa là thao tác cần xét toàn bộ phần tử để xác định kết quả nói chung. Một runtime vẫn có thể bỏ qua việc duyệt trong trường hợp đặc biệt nếu kết quả suy ra được từ metadata của nguồn và pipeline.

### 3.1. Một pipeline chỉ được tiêu thụ một lần

~~~java
Stream<String> stream = names.stream();

long count = stream.count();
List<String> copy = stream.toList(); // Không hợp lệ
~~~

Sau khi một thao tác đầu cuối đã tiêu thụ Stream, không được dùng lại Stream đó cho một thao tác đầu cuối khác. Việc gọi thao tác đầu cuối thứ hai trên cùng Stream thường gây IllegalStateException.

Nếu cần thực hiện hai phép tính độc lập, hãy tạo Stream mới từ nguồn:

~~~java
long count = names.stream().count();
List<String> copy = names.stream().toList();
~~~

Với nguồn chỉ đọc được một lần hoặc nguồn có trạng thái, cần thiết kế việc cung cấp dữ liệu lại phù hợp thay vì giả định có thể tạo Stream mới từ cùng nguồn.

## 4. Đánh giá theo từng phần tử và pipeline được kết hợp

Xét pipeline:

~~~java
List<Integer> result = List.of(1, 2, 3, 4, 5, 6).stream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * n)
    .toList();
~~~

Một cách hình dung quá trình tuần tự:

| Phần tử nguồn | Qua filter? | Giá trị sau map |
|---:|---|---:|
| 1 | Không | Không có |
| 2 | Có | 4 |
| 3 | Không | Không có |
| 4 | Có | 16 |
| 5 | Không | Không có |
| 6 | Có | 36 |

Kết quả là [4, 16, 36].

Thư viện không bắt buộc phải tạo một danh sách chứa tất cả số chẵn rồi mới tạo danh sách bình phương. Trong một pipeline tuần tự, mỗi phần tử có thể đi qua filter rồi map trước khi phần tử kế tiếp được xử lý. Cách thực thi này thường được gọi là xử lý theo luồng (streaming) hoặc kết hợp các phép trung gian (pipeline fusion).

Đây là mô hình giúp hiểu hành vi, không phải cam kết rằng mọi pipeline hay mọi implementation đều dùng đúng một lịch thực thi. Các phép trung gian có trạng thái, xử lý song song hoặc tối ưu của runtime có thể thay đổi thứ tự và lượng công việc thực tế.

## 5. Đánh giá ngắn mạch là gì?

Một thao tác ngắn mạch có thể đưa ra kết quả cuối cùng mà không cần xử lý hết nguồn dữ liệu.

Ví dụ, để trả lời “có số chẵn nào không?”, chỉ cần tìm thấy một số chẵn:

~~~java
boolean hasEven = numbers.stream()
    .anyMatch(n -> n % 2 == 0);
~~~

Nếu phần tử đầu tiên đã là số chẵn, kết quả true đã được xác định. Không cần kiểm tra các phần tử còn lại trong trường hợp tuần tự.

Ngược lại, nếu không có số chẵn, anyMatch phải đi hết nguồn hữu hạn mới có thể trả về false.

Đặc điểm này phụ thuộc vào kết quả tìm được:

- Có thể dừng sớm nếu đã đủ bằng chứng.
- Có thể phải duyệt hết nguồn nếu chưa đủ bằng chứng.
- Với nguồn vô hạn, thao tác chỉ kết thúc nếu điều kiện cho phép tìm thấy kết quả dừng trong thời gian hữu hạn.

### 5.1. Ba phép kiểm tra logic

| Thao tác | Có thể dừng khi | Kết quả cần duyệt hết khi |
|---|---|---|
| anyMatch(P) | Tìm thấy phần tử P đúng | Không có phần tử P đúng |
| allMatch(P) | Tìm thấy phần tử P sai | Mọi phần tử đều P đúng |
| noneMatch(P) | Tìm thấy phần tử P đúng | Không có phần tử P đúng |

Với nguồn rỗng, các kết quả theo logic của Java là:

- anyMatch trả false.
- allMatch trả true.
- noneMatch trả true.

Đây là hệ quả của lượng từ logic: không tồn tại phản ví dụ trong tập rỗng, nên mệnh đề “mọi phần tử đều đúng” và “không có phần tử nào sai điều kiện” đều đúng theo nghĩa rỗng (vacuous truth).

### 5.2. Ví dụ với nguồn vô hạn

~~~java
boolean found = Stream.iterate(1, n -> n + 1)
    .anyMatch(n -> n % 17 == 0);
~~~

Nguồn iterate tạo các số nguyên dương liên tiếp. anyMatch sẽ tìm thấy một bội số của 17 và có thể kết thúc sau hữu hạn phần tử.

Ngược lại:

~~~java
boolean allPositive = Stream.iterate(1, n -> n + 1)
    .allMatch(n -> n > 0);
~~~

Pipeline này không thể kết luận true bằng cách duyệt hết vì nguồn không có điểm kết thúc. Điều kiện luôn đúng không cung cấp phản ví dụ để allMatch dừng sớm.

Nếu chỉ cần mười phần tử đầu tiên của nguồn vô hạn:

~~~java
List<Integer> firstTen = Stream.iterate(1, n -> n + 1)
    .limit(10)
    .toList();
~~~

limit(10) giới hạn số phần tử được chuyển tiếp, nhờ đó thao tác đầu cuối có thể hoàn tất.

## 6. Các thao tác ngắn mạch

### 6.1. findFirst() và findAny()

Hai thao tác tìm kiếm trả về Optional<T>:

~~~java
Optional<String> firstLongName = names.stream()
    .filter(name -> name.length() > 10)
    .findFirst();
~~~

findFirst() trả phần tử đầu tiên theo encounter order nếu nguồn có thứ tự. Nếu không có phần tử phù hợp, kết quả là Optional.empty().

findAny() cho phép trả về một phần tử bất kỳ trong số các phần tử có mặt:

~~~java
Optional<String> anyLongName = names.parallelStream()
    .filter(name -> name.length() > 10)
    .findAny();
~~~

Với Stream song song, findAny() có thể linh hoạt hơn vì không cần chờ xác định phần tử đầu tiên theo thứ tự gặp. Nếu nghiệp vụ yêu cầu đúng phần tử đầu tiên, dùng findFirst(). Nếu chỉ cần một phần tử bất kỳ thỏa điều kiện, findAny() diễn đạt yêu cầu chính xác hơn.

Không nên gọi get() mà không kiểm tra Optional. Có thể dùng:

~~~java
String value = firstLongName.orElse("Không tìm thấy");
~~~

### 6.2. limit()

limit(n) chỉ cho phép tối đa n phần tử đầu tiên đi tiếp:

~~~java
List<String> firstFive = names.stream()
    .limit(5)
    .toList();
~~~

Đây là phép trung gian có trạng thái và có tính ngắn mạch. Nó hữu ích khi lấy một phần đầu của nguồn hoặc giới hạn kết quả từ nguồn vô hạn.

Với Stream có encounter order chạy song song, việc xác định chính xác năm phần tử đầu có thể đòi hỏi phối hợp giữa các nhánh xử lý và làm giảm hiệu năng. Nếu thứ tự không quan trọng, việc nới lỏng ràng buộc thứ tự có thể mở ra lựa chọn thực thi khác, nhưng chỉ nên làm khi hợp đồng cho phép.

### 6.3. takeWhile()

Từ Java 9, takeWhile(predicate) lấy phần đầu liên tiếp của Stream khi điều kiện còn đúng. Với Stream có thứ tự:

~~~java
List<Integer> prefix = List.of(2, 4, 6, 7, 8, 10).stream()
    .takeWhile(n -> n % 2 == 0)
    .toList();
~~~

Kết quả là [2, 4, 6]. Khi gặp 7, điều kiện sai và các phần tử phía sau không thuộc phần đầu liên tiếp thỏa điều kiện, nên không được chuyển tiếp.

takeWhile khác filter:

- filter kiểm tra mọi phần tử và giữ tất cả phần tử thỏa điều kiện.
- takeWhile dừng phần đầu tại phần tử đầu tiên không thỏa điều kiện trong Stream có thứ tự.

Với dữ liệu [2, 4, 6, 7, 8, 10], filter trả [2, 4, 6, 8, 10], còn takeWhile trả [2, 4, 6].

## 7. Thao tác có trạng thái và rào cản đánh giá

Không phải mọi phép trung gian đều có thể xử lý độc lập từng phần tử. Một số thao tác cần nhớ dữ liệu đã thấy hoặc cần quan sát nhiều phần tử trước khi phát ra kết quả.

| Thao tác | Đặc điểm | Hệ quả |
|---|---|---|
| filter | Không trạng thái | Có thể quyết định cho từng phần tử |
| map | Không trạng thái | Biến đổi từng phần tử độc lập |
| distinct | Có trạng thái | Cần nhớ các giá trị đã xuất hiện |
| sorted | Có trạng thái | Thường cần thu nhận đủ dữ liệu hữu hạn trước khi phát kết quả đã sắp xếp |
| limit | Có trạng thái, ngắn mạch | Theo dõi số phần tử đã chuyển tiếp |
| skip | Có trạng thái | Bỏ qua một số phần tử đầu |
| takeWhile | Có trạng thái, ngắn mạch | Theo dõi phần đầu còn thỏa điều kiện |

### 7.1. distinct()

~~~java
List<String> uniqueNames = names.stream()
    .distinct()
    .toList();
~~~

distinct() giữ lần xuất hiện đầu tiên của mỗi phần tử phân biệt theo equals() và hashCode() của đối tượng. Với Stream có encounter order, nó giữ lần xuất hiện đầu tiên theo thứ tự đó.

Vì phải nhớ các giá trị đã thấy, thao tác này dùng trạng thái và có thể cần bộ nhớ tăng theo số giá trị phân biệt. Với Stream song song có thứ tự, bảo đảm giữ phần tử đầu tiên có thể đòi hỏi phối hợp nhiều hơn.

### 7.2. sorted()

~~~java
List<String> sortedNames = names.stream()
    .sorted()
    .toList();
~~~

Để biết phần tử nào đứng đầu sau sắp xếp, runtime thường phải quan sát toàn bộ nguồn hữu hạn trước khi phát kết quả đã sắp thứ tự. Vì vậy, sorted() không phù hợp để tạo đầu ra tăng dần từ một nguồn vô hạn không có giới hạn.

Nếu chỉ cần một số phần tử nhỏ nhất, hãy cân nhắc thuật toán hoặc cấu trúc dữ liệu phù hợp với yêu cầu thay vì mặc định sắp xếp toàn bộ nguồn rồi lấy một phần.

### 7.3. Thứ tự thao tác có thể ảnh hưởng lượng công việc

Ví dụ:

~~~java
List<Integer> result = numbers.stream()
    .filter(n -> n % 2 == 0)
    .map(n -> expensiveTransform(n))
    .limit(10)
    .toList();
~~~

Pipeline chỉ cần biến đổi các phần tử chẵn cho đến khi thu được tối đa mười phần tử. Nếu đưa một phép biến đổi tốn kém lên trước bộ lọc, nó có thể chạy trên nhiều phần tử hơn:

~~~java
List<Integer> result = numbers.stream()
    .map(n -> expensiveTransform(n))
    .filter(n -> isAccepted(n))
    .limit(10)
    .toList();
~~~

Giả sử điều kiện **isAccepted(expensiveTransform(n))** tương đương với điều kiện **n % 2 == 0** ở pipeline đầu, hai pipeline có thể cho cùng kết quả. Tuy nhiên, pipeline thứ hai phải gọi phép biến đổi tốn kém trên cả những phần tử sau đó bị loại. Không thể tự ý đổi thứ tự khi phép biến đổi ảnh hưởng đến điều kiện lọc hoặc có tác dụng phụ.

Khi các phép toán thuần và độc lập, đặt bộ lọc rẻ và chọn lọc cao trước một phép biến đổi đắt tiền thường giảm số lần tính toán. Đây là quyết định tối ưu dựa trên ngữ nghĩa và chi phí, không phải quy tắc máy móc áp dụng cho mọi pipeline.

## 8. Ví dụ quan sát thời điểm đánh giá

Đoạn mã sau minh họa pipeline tuần tự và thao tác ngắn mạch:

~~~java
List<Integer> values = List.of(1, 2, 3, 4, 5);

Optional<Integer> firstSquareOfEven = values.stream()
    .peek(n -> System.out.println("Nguồn: " + n))
    .filter(n -> {
        System.out.println("Lọc: " + n);
        return n % 2 == 0;
    })
    .map(n -> {
        System.out.println("Bình phương: " + n);
        return n * n;
    })
    .findFirst();
~~~

Trong cách thực thi tuần tự điển hình, quá trình dừng sau khi phần tử 2 tạo ra kết quả đầu tiên:

~~~text
Nguồn: 1
Lọc: 1
Nguồn: 2
Lọc: 2
Bình phương: 2
~~~

Các phần tử 3, 4 và 5 không cần được xử lý. Ví dụ này dùng peek và println để quan sát, không phải mẫu thiết kế tác dụng phụ nên dùng trong ứng dụng. Thứ tự và số lần gọi các hàm hành vi không nên được dùng làm hợp đồng nghiệp vụ, đặc biệt khi chuyển sang Stream song song.

## 9. Vì sao không nên dựa vào tác dụng phụ trong pipeline?

Các hàm truyền vào filter, map, peek, reduce hoặc collect được gọi là behavioral parameters. Stream API khuyến khích chúng không can thiệp vào nguồn dữ liệu và tránh trạng thái dùng chung có thể thay đổi kết quả.

Ví dụ không an toàn:

~~~java
List<Integer> accepted = new ArrayList<>();

numbers.parallelStream()
    .filter(n -> {
        if (n > 10) {
            accepted.add(n);
            return true;
        }
        return false;
    })
    .toList();
~~~

Nhiều luồng có thể cùng sửa ArrayList, gây race condition hoặc dữ liệu sai. Kết quả của pipeline cũng phụ thuộc vào một tác dụng phụ không được thiết kế để phối hợp an toàn.

Hãy biểu đạt kết quả qua thao tác thu thập:

~~~java
List<Integer> accepted = numbers.parallelStream()
    .filter(n -> n > 10)
    .toList();
~~~

Tương tự, không nên dùng peek() để ghi dữ liệu nghiệp vụ, cập nhật bộ đếm quan trọng hoặc gửi thông báo. peek() chủ yếu hữu ích cho quan sát và gỡ lỗi; runtime có thể không gọi nó cho mọi phần tử nếu tối ưu hóa cho phép.

## 10. Tối ưu hóa có thể bỏ qua một số bước pipeline

Đánh giá lười cho phép runtime lựa chọn cách tính hiệu quả hơn, miễn là giữ đúng kết quả theo hợp đồng. Vì vậy, không được giả định mỗi phép trung gian luôn được gọi đúng một lần cho từng phần tử.

Ví dụ:

~~~java
long count = names.stream()
    .map(name -> {
        System.out.println("Đang ánh xạ " + name);
        return name.toUpperCase();
    })
    .count();
~~~

Nếu nguồn có kích thước đã biết và các phép trung gian không làm thay đổi số phần tử, implementation có thể suy ra kết quả count() trực tiếp từ kích thước nguồn mà không cần duyệt các phần tử. Khi đó, hàm trong map có thể không được gọi.

Điều này không vi phạm hợp đồng của Stream: map được dùng để biến đổi giá trị, còn kết quả count() không phụ thuộc vào giá trị đã biến đổi. Tác dụng phụ trong lambda không được bảo đảm sẽ xảy ra.

Nếu cần một hành động trên từng phần tử, hãy dùng thao tác đầu cuối có ý nghĩa phù hợp, chẳng hạn forEach hoặc forEachOrdered, và bảo đảm hành động đó an toàn với chế độ tuần tự hay song song đã chọn. Không nên dùng một phép biến đổi chỉ để giấu tác dụng phụ.

## 11. Đánh giá ngắn mạch trong Stream song song

Với parallelStream(), nguồn có thể được chia thành nhiều phần để xử lý đồng thời. Điều này thay đổi cách hiểu về “dừng sớm”.

Ví dụ:

~~~java
boolean found = values.parallelStream()
    .anyMatch(this::isTarget);
~~~

Khi một nhánh tìm thấy phần tử thỏa điều kiện, kết quả cuối cùng đã có thể là true. Tuy nhiên, những nhánh khác có thể đã bắt đầu xử lý hoặc tiếp tục một phần công việc trước khi tín hiệu dừng được truyền đến. Do đó:

- Không bảo đảm chỉ đúng một phần tử được kiểm tra sau khi tìm thấy kết quả.
- Không bảo đảm thứ tự gọi predicate.
- Không nên dựa vào số lần gọi predicate hoặc tác dụng phụ để suy ra kết quả.
- Việc dừng sớm có thể tiết kiệm công việc nhưng không nhất thiết dừng tức thời mọi luồng.

### 11.1. findFirst() và findAny() trong xử lý song song

findFirst() phải tôn trọng encounter order nếu Stream có thứ tự. Runtime có thể cần phối hợp kết quả giữa các nhánh để chắc chắn không có phần tử phù hợp nào đứng trước kết quả được chọn.

findAny() không cần bảo đảm phần tử đầu tiên theo encounter order, vì vậy có thể linh hoạt hơn khi chạy song song. Nếu bất kỳ phần tử phù hợp nào đều đáp ứng nghiệp vụ, findAny() có thể là lựa chọn phù hợp.

### 11.2. Encounter order và unordered()

Một số nguồn có thứ tự gặp, chẳng hạn List. Các thao tác như findFirst, limit và forEachOrdered có thể phụ thuộc vào thứ tự đó.

Gọi unordered() cho biết pipeline không yêu cầu giữ encounter order:

~~~java
List<Integer> sample = values.parallelStream()
    .unordered()
    .filter(n -> n > 10)
    .limit(5)
    .toList();
~~~

Điều này có thể cho runtime thêm tự do, nhưng cũng làm thay đổi ý nghĩa nếu yêu cầu ban đầu là “năm phần tử đầu tiên theo thứ tự nguồn”. Chỉ dùng khi bất kỳ năm phần tử phù hợp nào cũng chấp nhận được.

## 12. Vòng đời của Stream và nguồn có tài nguyên

Stream từ một Collection thường không yêu cầu đóng tài nguyên. Tuy nhiên, một số nguồn như Files.lines() giữ tài nguyên I/O và cần được đóng:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    long errorCount = lines
        .filter(line -> line.contains("ERROR"))
        .count();
}
~~~

try-with-resources bảo đảm Stream được đóng khi khối kết thúc, kể cả khi xảy ra ngoại lệ. Thao tác đầu cuối tiêu thụ Stream nhưng không thay thế quy trình đóng tài nguyên.

Một Stream chỉ nên được dùng theo một vòng đời rõ ràng: tạo từ nguồn, xây dựng pipeline, tiêu thụ bằng một thao tác đầu cuối và đóng nếu nguồn yêu cầu. Không giữ Stream đã tiêu thụ để dùng lại.

## 13. Ngoại lệ xuất hiện ở thời điểm nào?

Do các phép trung gian thường được đánh giá lười, ngoại lệ phát sinh bên trong lambda thường chỉ xuất hiện khi thao tác đầu cuối khiến phần tử tương ứng được xử lý.

~~~java
Stream<Integer> parsed = rawValues.stream()
    .map(Integer::parseInt);

// Lỗi chuyển đổi có thể chỉ xuất hiện khi tiêu thụ:
List<Integer> numbers = parsed.toList();
~~~

Tuy nhiên, không phải mọi lỗi đều bị trì hoãn. Kiểm tra tham số null hoặc đối số không hợp lệ có thể xảy ra ngay lúc gọi phương thức. Cần phân biệt lỗi cấu hình pipeline với lỗi phát sinh khi xử lý một phần tử.

Nếu một pipeline có thể gặp dữ liệu sai, hãy xác định chính sách: dừng và báo lỗi, bỏ qua bản ghi không hợp lệ, hoặc thu thập lỗi cùng dữ liệu hợp lệ. Không nên nuốt ngoại lệ trong lambda mà không có quy tắc nghiệp vụ rõ ràng.

## 14. So sánh các cách đánh giá

| Cách đánh giá | Khi chạy | Có thể dừng sớm? | Ví dụ |
|---|---|---|---|
| Phép trung gian thông thường | Khi pipeline được tiêu thụ | Tùy thao tác đầu cuối | filter, map |
| Phép trung gian có trạng thái | Khi pipeline được tiêu thụ; có thể cần giữ trạng thái hoặc đợi thêm dữ liệu | Tùy thao tác | distinct, sorted |
| Phép trung gian ngắn mạch | Khi pipeline được tiêu thụ | Có | limit, takeWhile |
| Thao tác đầu cuối ngắn mạch | Khi được gọi | Có | anyMatch, findFirst |
| Thao tác đầu cuối cần kết quả toàn cục | Khi được gọi | Thông thường không | sum, min, max, collect |

Bảng này mô tả đặc điểm khái quát. Nguồn dữ liệu, encounter order, chế độ song song và tối ưu hóa của implementation có thể ảnh hưởng đến lượng công việc thực tế.

## 15. Cách thiết kế pipeline dễ dự đoán

Khi xây dựng một pipeline, có thể áp dụng các nguyên tắc sau:

1. Xác định rõ nguồn có hữu hạn hay vô hạn và có encounter order hay không.
2. Đặt điều kiện lọc gần nguồn khi việc đổi thứ tự không làm thay đổi ngữ nghĩa.
3. Dùng anyMatch, allMatch, noneMatch, findFirst hoặc findAny khi câu hỏi chỉ cần một kết luận hoặc một phần tử.
4. Dùng limit hoặc takeWhile để giới hạn phần dữ liệu cần xử lý khi phù hợp với yêu cầu.
5. Nhận diện thao tác có trạng thái như distinct và sorted, vì chúng có thể cần bộ nhớ hoặc rào cản xử lý.
6. Giữ lambda thuần, không sửa nguồn và tránh trạng thái dùng chung.
7. Không dựa vào peek hoặc số lần gọi lambda để thực hiện logic nghiệp vụ.
8. Chỉ chuyển sang xử lý song song khi phép tính phù hợp, có đủ khối lượng công việc và không phụ thuộc thứ tự không cần thiết.
9. Đóng Stream khi nguồn sở hữu tài nguyên cần giải phóng.
10. Kiểm thử cả trường hợp nguồn rỗng, nguồn lớn, không có phần tử phù hợp và nguồn có thể không kết thúc.

## 16. Những nhầm lẫn thường gặp

**Cho rằng gọi filter() là đã lọc xong dữ liệu.** filter() chỉ thêm một phép trung gian vào pipeline. Việc duyệt thường bắt đầu khi có thao tác đầu cuối.

**Cho rằng mọi phần tử luôn đi qua mọi bước.** filter loại phần tử khỏi các bước sau; thao tác ngắn mạch có thể dừng trước khi nguồn được duyệt hết.

**Cho rằng sorted() có thể phát phần tử đầu tiên ngay lập tức.** Để sắp xếp toàn bộ nguồn hữu hạn, runtime thường phải quan sát đủ dữ liệu trước khi xác định thứ tự.

**Cho rằng anyMatch() luôn kiểm tra mọi phần tử.** Nó có thể dừng ngay khi tìm thấy một phần tử thỏa điều kiện.

**Cho rằng findAny() tương đương findFirst().** findAny() không bảo đảm encounter order; findFirst() có bảo đảm phần tử đầu tiên khi nguồn có thứ tự.

**Cho rằng Stream song song dừng mọi luồng ngay khi có kết quả.** Các nhánh khác có thể đã xử lý thêm phần tử trước khi nhận tín hiệu dừng.

**Dùng tác dụng phụ trong map, filter hoặc peek.** Runtime có thể tối ưu, bỏ qua một số bước hoặc chạy các nhánh theo thứ tự khác. Hãy biểu đạt kết quả bằng các thao tác Stream phù hợp.

**Dùng lại Stream sau thao tác đầu cuối.** Stream đã tiêu thụ không thể dùng lại; cần tạo pipeline mới từ nguồn phù hợp.

## 17. Kết luận

Java Stream tách việc mô tả phép biến đổi khỏi thời điểm và cách thức duyệt dữ liệu. Các phép trung gian thường được đánh giá lười; thao tác đầu cuối kích hoạt pipeline. Những thao tác ngắn mạch như anyMatch, findFirst, findAny, limit và takeWhile có thể dừng khi đã đủ thông tin, trong khi sorted và distinct cần trạng thái để xử lý dữ liệu.

Thời điểm đánh giá còn chịu ảnh hưởng của tối ưu hóa và xử lý song song. Vì vậy, lambda nên mô tả phép tính thuần và không dựa vào tác dụng phụ hoặc số lần gọi cụ thể. Khi xác định rõ nguồn, encounter order, thao tác đầu cuối và điều kiện dừng, pipeline sẽ dễ dự đoán, kiểm thử và tối ưu hơn.
