# Xử lý thứ tự collection, filesystem và truy vấn

Test có thể cho kết quả khác nhau giữa hai lần chạy dù dữ liệu nghiệp vụ không đổi, chỉ vì các phần tử được duyệt theo thứ tự khác nhau. Một HashMap có thể trả entry theo thứ tự không được cam kết; filesystem có thể liệt kê file theo thứ tự phụ thuộc hệ điều hành hoặc cách lưu trữ; database có thể trả hàng theo execution plan nếu truy vấn thiếu ORDER BY. Nếu test so sánh trực tiếp chuỗi hoặc danh sách theo vị trí, khác biệt thứ tự tình cờ có thể biến thành flaky test.

Tính xác định không có nghĩa mọi dữ liệu đều phải được sắp xếp. Điều quan trọng là xác định thứ tự có thuộc hợp đồng của chức năng hay không. Nếu có, hệ thống phải định nghĩa quy tắc sắp xếp đầy đủ và ổn định. Nếu không, test nên kiểm tra tập phần tử hoặc số lần xuất hiện mà không phụ thuộc vị trí. Không nên để thứ tự tình cờ của một collection, thư mục hoặc truy vấn trở thành yêu cầu ngầm.

Bài học này tập trung vào ba nguồn thường gặp của thứ tự không xác định: collection trong bộ nhớ, danh sách file từ filesystem và kết quả truy vấn. Các nguyên tắc tương tự cũng áp dụng cho serialization, xử lý song song, báo cáo và pipeline CI.

## Kết quả học tập

Sau bài học, người học có thể:

- Nhận diện collection không cam kết thứ tự duyệt và chọn cấu trúc phù hợp với yêu cầu.
- Thiết kế comparator tạo thứ tự toàn phần, có tie-breaker ổn định.
- Tránh phụ thuộc thứ tự nguồn khi dùng stream, parallel processing và collection đồng thời.
- Chuẩn hóa thứ tự file trước khi xử lý hoặc tạo artifact.
- Xác định các yếu tố filesystem có thể làm kết quả khác nhau giữa máy và hệ điều hành.
- Dùng ORDER BY ở truy vấn cuối cùng và tie-breaker duy nhất khi thứ tự có ý nghĩa.
- Thiết kế pagination ổn định và hiểu ảnh hưởng của dữ liệu thay đổi đồng thời.
- Chọn assertion theo hợp đồng: sequence, set hoặc multiset.
- Tạo fixture và bằng chứng đủ để tái hiện lỗi thứ tự trong CI.

## 1. Tính xác định của thứ tự là gì?

Một thao tác có thứ tự xác định khi cùng đầu vào và cùng quy tắc sẽ tạo ra cùng thứ tự kết quả, trong phạm vi điều kiện đã xác định. Nếu kết quả phụ thuộc vào thứ tự duyệt nội bộ, lịch chạy thread, thứ tự file do hệ điều hành trả về hoặc execution plan của database, thứ tự đó không phải hợp đồng ổn định.

Hãy phân biệt ba tình huống:

1. **Thứ tự là yêu cầu nghiệp vụ:** ví dụ đơn hàng mới nhất trước, mức ưu tiên cao trước hoặc file được xử lý theo thứ tự phụ thuộc.
2. **Thứ tự chỉ là cách trình bày:** người dùng không quan tâm phần tử nào đứng trước, miễn là đủ và đúng dữ liệu.
3. **Thứ tự không được định nghĩa:** implementation vô tình tạo ra một thứ tự mà test đang dựa vào.

Chỉ tình huống thứ nhất cần kiểm tra sequence cụ thể. Tình huống thứ hai nên dùng assertion không phụ thuộc thứ tự. Tình huống thứ ba cần được làm rõ ở hợp đồng trước khi sửa test.

### 1.1. Vì sao thứ tự tình cờ gây flaky test?

Một test có thể chạy ổn nhiều tháng vì dataset nhỏ và môi trường ít thay đổi. Sau đó, test bắt đầu thất bại khi:

- Thêm một phần tử vào collection hoặc thay đổi số lượng dữ liệu.
- Nâng cấp JDK, database, driver hoặc thư viện.
- Chạy trên Windows thay vì Linux, hoặc ngược lại.
- Thay đổi filesystem, index hoặc execution plan.
- Bật parallel test hoặc parallel stream.
- Thêm một thread, worker hoặc tiến trình xử lý.
- Thay đổi locale, timezone hoặc cách chuẩn hóa tên.

Những thay đổi này có thể làm lộ một giả định chưa từng được bảo đảm. Sửa đúng nguyên nhân thường là định nghĩa thứ tự hoặc bỏ phụ thuộc vào thứ tự khi nó không thuộc hợp đồng.

## 2. Thứ tự của collection trong bộ nhớ

Các kiểu collection có đặc tính thứ tự khác nhau. Không nên chọn collection chỉ vì nó tình cờ trả kết quả theo thứ tự mong đợi trong một lần chạy.

| Cấu trúc | Đặc tính thứ tự | Khi phù hợp |
|---|---|---|
| Array/List | Giữ thứ tự phần tử được thêm hoặc gán | Cần sequence rõ ràng |
| LinkedHashMap | Duyệt theo thứ tự insertion mặc định | Cần map giữ thứ tự thêm vào |
| LinkedHashSet | Giữ thứ tự insertion và loại phần tử trùng | Cần tập duy nhất nhưng giữ thứ tự thêm |
| TreeMap | Duyệt theo thứ tự comparator của key | Cần map được sắp xếp theo key |
| TreeSet | Duyệt theo comparator của phần tử | Cần tập được sắp xếp |
| HashMap | Không cam kết thứ tự iteration | Tra cứu theo key, không dựa vào thứ tự |
| HashSet | Không cam kết thứ tự iteration | Kiểm tra membership, không dựa vào thứ tự |
| ConcurrentHashMap | Không cam kết thứ tự iteration; quan sát có thể thay đổi khi cập nhật đồng thời | Truy cập đồng thời theo key |

### 2.1. HashMap và HashSet

HashMap và HashSet tối ưu cho tra cứu và thao tác theo hash. Thứ tự iteration không phải hợp đồng. Không nên giả định key được duyệt theo thứ tự thêm, thứ tự số học hoặc thứ tự alphabet.

Ví dụ Java:

~~~java
Map<String, Integer> counts = new HashMap<>();
counts.put("pear", 2);
counts.put("apple", 5);
counts.put("orange", 3);

for (var entry : counts.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
~~~

Đoạn code không quy định entry nào được in trước. Nếu kết quả cần ổn định theo key, hãy sắp xếp rõ ràng:

~~~java
counts.entrySet().stream()
    .sorted(Map.Entry.comparingByKey())
    .forEach(entry ->
        System.out.println(entry.getKey() + "=" + entry.getValue())
    );
~~~

Nếu thứ tự không quan trọng, đừng viết test yêu cầu chuỗi đầu ra phải theo alphabet chỉ vì một lần chạy hiện tại tình cờ như vậy. Có thể so sánh map hoặc tập cặp key-value.

### 2.2. LinkedHashMap và thứ tự insertion

LinkedHashMap duy trì thứ tự insertion theo cấu hình mặc định. Điều này hữu ích khi thứ tự thêm vào đã có ý nghĩa và nguồn thêm vào cũng xác định.

Tuy nhiên, LinkedHashMap không làm cho một nguồn không xác định trở nên xác định. Nếu các entry được thêm bằng cách duyệt HashMap, thứ tự insertion của LinkedHashMap sẽ phản ánh thứ tự tình cờ từ HashMap.

Ví dụ:

~~~java
Map<String, Integer> source = new HashMap<>();
Map<String, Integer> ordered = new LinkedHashMap<>();

source.forEach(ordered::put);
~~~

Map đích giữ lại thứ tự đã quan sát từ source trong lần chuyển đổi đó; nó không tạo ra thứ tự nghiệp vụ. Nếu cần alphabet, hãy sắp xếp source trước khi thêm.

### 2.3. TreeMap và TreeSet

TreeMap và TreeSet duy trì thứ tự theo comparator hoặc thứ tự tự nhiên. Chúng phù hợp khi thứ tự theo key là một phần của yêu cầu.

~~~java
Map<String, Integer> counts = new TreeMap<>();
counts.put("pear", 2);
counts.put("apple", 5);
counts.put("orange", 3);
~~~

Khi duyệt map, key được trả theo thứ tự tự nhiên. Tuy nhiên, comparator phải phù hợp với yêu cầu và nhất quán với equality của domain.

Với TreeSet, hai phần tử mà comparator trả về 0 được xem là tương đương đối với cấu trúc sắp xếp và một phần tử có thể không được thêm. Nếu comparator chỉ so sánh tên nhưng domain cho phép hai bản ghi khác ID có cùng tên, TreeSet có thể làm mất một bản ghi. Hãy thêm tie-breaker:

~~~java
Comparator<Customer> byNameThenId =
    Comparator.comparing(Customer::getName)
        .thenComparing(Customer::getId);

Set<Customer> customers = new TreeSet<>(byNameThenId);
~~~

### 2.4. Python và các ngôn ngữ khác

Không nên khái quát đặc tính của một ngôn ngữ cho ngôn ngữ khác:

- Python dict giữ thứ tự insertion theo đặc tả ngôn ngữ từ Python 3.7; nhưng thứ tự thêm vào vẫn có thể đến từ một nguồn không xác định.
- Python set không cam kết thứ tự iteration và có thể thay đổi theo hash seed hoặc môi trường.
- JavaScript object có quy tắc enumeration riêng theo loại key; không nên dùng nó như một hợp đồng sort nghiệp vụ.
- Các collection đồng thời thường ưu tiên khả năng truy cập an toàn và hiệu năng hơn một thứ tự duyệt cố định.

Hãy đọc semantics của collection trong ngôn ngữ và phiên bản dự án đang dùng. Đặc tính được bảo đảm bởi đặc tả có thể dùng làm hợp đồng; hành vi quan sát được nhưng không được tài liệu cam kết thì không nên dùng trong test.

## 3. Comparator phải tạo thứ tự đầy đủ

Sắp xếp không tự động tạo kết quả duy nhất. Nếu comparator chỉ so sánh một trường có thể trùng, các phần tử bằng nhau theo comparator vẫn có thể giữ thứ tự nguồn. Nếu nguồn là HashSet hoặc một truy vấn không có ORDER BY, kết quả giữa những phần tử bằng nhau vẫn có thể khác nhau.

Ví dụ comparator chưa đủ:

~~~java
Comparator<Order> byCreatedAt =
    Comparator.comparing(Order::getCreatedAt);
~~~

Nếu nhiều đơn có cùng createdAt, comparator không phân biệt chúng. Thêm khóa duy nhất làm tie-breaker:

~~~java
Comparator<Order> byCreatedAtThenId =
    Comparator.comparing(Order::getCreatedAt)
        .thenComparing(Order::getId);
~~~

### 3.1. Thứ tự toàn phần

Một comparator dùng để tạo thứ tự ổn định nên:

- So sánh theo trường nghiệp vụ chính.
- Quy định hướng tăng hoặc giảm cho từng trường.
- Xử lý null theo quy tắc rõ ràng.
- Thêm tie-breaker duy nhất cho các trường hợp bằng nhau.
- Dùng quy tắc so sánh chuỗi và số nhất quán giữa môi trường.

Nếu hai phần tử khác nhau nhưng comparator luôn trả về 0, cấu trúc như TreeSet có thể coi chúng là cùng phần tử. Nếu comparator trả kết quả không nhất quán hoặc vi phạm tính bắc cầu, việc sắp xếp có thể cho kết quả khó dự đoán hoặc phát sinh lỗi.

### 3.2. Null và giá trị thiếu

Không để thứ tự null phụ thuộc vào mặc định khác nhau giữa các thư viện. Trong Java có thể định nghĩa rõ:

~~~java
Comparator<Task> byDueDate =
    Comparator.comparing(
        Task::getDueDate,
        Comparator.nullsLast(Comparator.naturalOrder())
    ).thenComparing(Task::getId);
~~~

Ví dụ này đưa task không có due date xuống cuối, sau đó dùng ID để phân xử. Nếu nghiệp vụ yêu cầu task chưa có hạn lên đầu, hãy dùng nullsFirst thay cho nullsLast.

### 3.3. Chuỗi, locale và Unicode

Thứ tự chuỗi có thể phụ thuộc locale, collation, phân biệt hoa/thường và dấu. Nếu test chạy trên nhiều máy hoặc container với locale khác nhau, thứ tự tên có thể khác.

Đối với thứ tự kỹ thuật như tên file hoặc mã định danh, cân nhắc quy tắc so sánh độc lập locale, chẳng hạn so sánh chuỗi chuẩn hóa theo một quy ước cố định. Đối với tên hiển thị cho người dùng, dùng collation phù hợp ngôn ngữ sản phẩm và cấu hình locale rõ ràng.

Unicode có thể biểu diễn ký tự nhìn giống nhau bằng chuỗi code point khác nhau. Nếu dữ liệu đến từ nhiều nguồn, hãy xác định có cần chuẩn hóa NFC/NFD trước khi so sánh hay không. Không chuẩn hóa tùy tiện nếu chuỗi gốc có ý nghĩa cần giữ nguyên.

### 3.4. Sắp xếp ổn định không thay thế tie-breaker

Một thuật toán stable sort giữ nguyên thứ tự tương đối của phần tử có comparator bằng nhau. Điều này chỉ hữu ích khi thứ tự nguồn đã xác định. Nếu nguồn là HashMap, HashSet hoặc kết quả query không có thứ tự, stable sort có thể giữ nguyên một thứ tự nguồn vốn không ổn định.

Khi cần kết quả lặp lại, hãy dùng comparator đủ phân biệt các phần tử hoặc xác định rõ rằng thứ tự giữa các phần tử bằng nhau không thuộc hợp đồng.

## 4. Stream và xử lý song song

Stream tuần tự thường xử lý theo encounter order nếu nguồn có thứ tự. Stream song song có thể chạy các phần tử đồng thời; thứ tự thực hiện side effect không nhất thiết trùng với thứ tự đầu vào.

Ví dụ:

~~~java
items.parallelStream()
    .forEach(item -> writeResult(item));
~~~

forEach không bảo đảm thứ tự xử lý. Nếu thứ tự đầu ra cần theo encounter order, có thể dùng forEachOrdered hoặc thu thập rồi sắp xếp theo comparator. Tuy nhiên, forEachOrdered có thể hạn chế khả năng song song và không sửa được nguồn vốn không có thứ tự.

~~~java
items.parallelStream()
    .sorted(Comparator.comparing(Item::getId))
    .forEachOrdered(this::writeResult);
~~~

### 4.1. Không ghi side effect vào collection dùng chung tùy tiện

Ví dụ không an toàn:

~~~java
List<Result> results = new ArrayList<>();

items.parallelStream().forEach(item ->
    results.add(process(item))
);
~~~

ArrayList không hỗ trợ ghi đồng thời an toàn. Ngoài vấn đề race condition, thứ tự append cũng phụ thuộc lịch chạy thread.

Ưu tiên phép biến đổi và collector:

~~~java
List<Result> results = items.parallelStream()
    .map(this::process)
    .sorted(Comparator.comparing(Result::getId))
    .toList();
~~~

Nếu thứ tự không thuộc hợp đồng, có thể thu thập kết quả và so sánh không thứ tự trong test. Nếu thứ tự thuộc hợp đồng, sắp xếp theo comparator toàn phần sau khi xử lý.

### 4.2. Concurrent collection

ConcurrentHashMap và các collection đồng thời giúp thao tác an toàn khi nhiều thread cùng truy cập theo semantics của chúng. Chúng không tự cung cấp một thứ tự iteration ổn định trong lúc dữ liệu đang thay đổi.

Nếu cần snapshot xác định, hãy tạo snapshot sau khi đồng bộ hóa hoặc sau khi các worker hoàn tất, rồi chuẩn hóa thứ tự bằng comparator. Không duyệt collection đang được cập nhật và coi thứ tự quan sát được là kết quả cuối cùng.

## 5. Thứ tự liệt kê file từ filesystem

Các API liệt kê thư mục thường không cam kết trả về file theo alphabet, thời gian tạo hoặc thứ tự ghi. Thứ tự có thể khác theo:

- Hệ điều hành và filesystem.
- Cách directory entry được lưu trữ.
- Công cụ tạo hoặc giải nén file.
- Thời điểm file được thêm/xóa.
- Case sensitivity của đường dẫn.
- Symlink và cách traversal xử lý liên kết.
- Thư mục được mount từ ổ đĩa hoặc network share khác.

Không nên xử lý file theo thứ tự iterator trả về nếu thứ tự đó ảnh hưởng đến kết quả, tên artifact, checksum tổng hợp hoặc báo cáo.

### 5.1. Liệt kê rồi sắp xếp theo đường dẫn tương đối

Ví dụ Java NIO:

~~~java
Path root = Path.of("fixtures");

List<Path> files;
try (Stream<Path> paths = Files.walk(root)) {
    files = paths
        .filter(Files::isRegularFile)
        .map(root::relativize)
        .sorted(Comparator.comparing(
            path -> path.toString().replace('\\', '/')
        ))
        .toList();
}
~~~

Ví dụ này tạo danh sách đường dẫn tương đối rồi sắp xếp theo chuỗi đã chuẩn hóa dấu phân cách. Trong dự án đa nền tảng, cần quyết định rõ cách so sánh chữ hoa/chữ thường và Unicode; chỉ đổi dấu phân cách chưa giải quyết hết khác biệt giữa filesystem.

Nếu file được xử lý theo thứ tự nghiệp vụ, hãy dùng metadata hoặc manifest có quy tắc rõ thay vì alphabet của đường dẫn.

### 5.2. Không dùng timestamp file làm thứ tự duy nhất

Thời gian tạo hoặc sửa file có thể:

- Có độ phân giải khác nhau giữa filesystem.
- Bị thay đổi khi giải nén hoặc checkout.
- Bị giữ lại khi copy hoặc restore backup.
- Bằng nhau với nhiều file được tạo gần nhau.
- Khác múi giờ hoặc cách hiển thị.

Nếu cần sort theo thời gian, thêm tie-breaker bằng đường dẫn tương đối hoặc ID ổn định. Nếu timestamp không phải dữ liệu nghiệp vụ, cân nhắc không dùng nó để quyết định thứ tự test.

### 5.3. Quyết định xử lý symlink

Files.walk và các API traversal có quy tắc riêng về việc theo hoặc không theo symbolic link. Nếu test chạy trên máy có symlink nhưng CI không có, tập file được tìm thấy có thể khác.

Hãy xác định:

- Có theo symlink hay không?
- Có bỏ qua link trỏ ra ngoài root không?
- Có tránh vòng lặp symlink không?
- Đường dẫn được so sánh theo target hay theo link?

Không để mặc định khác nhau giữa môi trường trở thành hành vi không được kiểm soát.

### 5.4. Đường dẫn và case sensitivity

Windows thường dùng filesystem không phân biệt hoa/thường theo mặc định, trong khi nhiều filesystem trên Linux phân biệt hoa/thường. Hai file có tên khác nhau chỉ ở chữ hoa/chữ thường có thể cùng tồn tại trên một môi trường nhưng xung đột ở môi trường khác.

Đường dẫn cũng có dấu phân cách khác nhau. Khi tạo snapshot hoặc so sánh kết quả test, dùng đường dẫn tương đối đã chuẩn hóa theo một quy ước thống nhất, không so sánh chuỗi đường dẫn tuyệt đối của từng máy.

## 6. Chuẩn hóa danh sách file trước khi xử lý

Một pipeline xử lý nhiều file nên tách rõ bước discovery và bước ordering:

1. Xác định root directory.
2. Duyệt file theo chính sách symlink đã chọn.
3. Lọc đúng loại file và phạm vi cần xử lý.
4. Chuyển thành đường dẫn tương đối.
5. Chuẩn hóa separator và quy tắc tên.
6. Sắp xếp theo comparator xác định.
7. Xử lý theo danh sách đã chuẩn hóa.
8. Ghi manifest hoặc log theo cùng thứ tự.

Không nên để mỗi bước tự duyệt filesystem lại một lần. Nếu thư mục thay đổi giữa hai lần duyệt, tập file có thể khác. Hãy tạo một snapshot danh sách đầu vào cho một lần chạy và dùng nó xuyên suốt.

### 6.1. Ví dụ tạo manifest

~~~java
List<String> manifest = files.stream()
    .map(path -> root.relativize(path).toString()
        .replace('\\', '/'))
    .sorted()
    .toList();

Files.write(
    output.resolve("manifest.txt"),
    manifest,
    StandardCharsets.UTF_8
);
~~~

Manifest giúp truy vết tập file đã được chọn và thứ tự xử lý. Nếu thứ tự file không ảnh hưởng kết quả nghiệp vụ, manifest vẫn hữu ích để tái hiện chính xác lần chạy.

Nếu sort theo chuỗi đường dẫn có thể phụ thuộc locale, hãy dùng quy tắc so sánh rõ ràng và cố định. Với tên file có Unicode, cân nhắc chuẩn hóa trước khi so sánh nhưng giữ nguyên đường dẫn thực tế để mở file.

### 6.2. Không tạo output phụ thuộc thứ tự duyệt

Ví dụ tạo một file archive bằng cách thêm file theo thứ tự iterator có thể tạo ra artifact khác nhau giữa các máy, dù nội dung file không đổi. Để artifact tái lập:

- Sắp xếp entry trước khi ghi archive.
- Chuẩn hóa đường dẫn bên trong archive.
- Kiểm soát timestamp metadata nếu công cụ hỗ trợ.
- Kiểm soát quyền file và thuộc tính bổ sung nếu chúng được đóng gói.
- Dùng encoding và compression settings cố định.

Thứ tự file chỉ là một trong nhiều nguồn gây khác biệt artifact; cần kiểm soát metadata khi yêu cầu reproducible build.

## 7. Thứ tự kết quả truy vấn database

SQL không cam kết thứ tự hàng nếu truy vấn ngoài cùng không có ORDER BY. Database có thể đổi execution plan, index scan hoặc cách chạy song song mà vẫn trả về đúng dữ liệu.

Ví dụ không xác định:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = 42;
~~~

Nếu thứ tự không quan trọng, test nên so sánh ID theo kiểu không thứ tự và vẫn kiểm tra số lần xuất hiện. Nếu cần đơn mới nhất trước:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC;
~~~

created_at quy định thứ tự nghiệp vụ; order_id duy nhất phân xử các hàng có cùng timestamp.

### 7.1. ORDER BY cần tie-breaker

ORDER BY trên trường có thể trùng vẫn chưa tạo thứ tự toàn phần:

~~~sql
ORDER BY created_at DESC
~~~

Nếu hai đơn có cùng created_at, database có thể trả chúng theo thứ tự khác nhau. Hãy thêm khóa duy nhất:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

Tie-breaker nên là khóa duy nhất hoặc tổ hợp trường duy nhất trong tập kết quả. Không giả định ID tăng dần phản ánh thời điểm commit hoặc thứ tự nghiệp vụ nếu domain không quy định như vậy.

### 7.2. ORDER BY ở truy vấn ngoài cùng

ORDER BY trong CTE, view hoặc subquery không thay thế ORDER BY ở kết quả ngoài cùng. Nếu caller cần thứ tự, truy vấn trả kết quả cuối cùng phải khai báo thứ tự đó.

~~~sql
WITH recent_orders AS (
    SELECT order_id, created_at
    FROM orders
    WHERE customer_id = 42
)
SELECT order_id, created_at
FROM recent_orders
ORDER BY created_at DESC, order_id DESC;
~~~

GROUP BY, DISTINCT, JOIN, UNION và window function cũng không tự sắp xếp kết quả cuối. ORDER BY bên trong OVER chỉ quy định thứ tự tính window function.

### 7.3. LIMIT và pagination

LIMIT hoặc OFFSET không xác định hàng nào được chọn nếu thiếu ORDER BY đầy đủ. Với pagination, thiếu tie-breaker có thể làm một hàng xuất hiện ở hai trang hoặc bị bỏ qua.

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = :customerId
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20;
~~~

Thứ tự đầy đủ giúp phân trang nhất quán hơn, nhưng OFFSET vẫn có thể dịch chuyển khi có insert hoặc delete giữa các lần lấy trang. Với tập dữ liệu lớn hoặc thay đổi liên tục, cân nhắc keyset pagination và xác định rõ có cần snapshot consistency hay không.

### 7.4. NULL, collation và thời gian

Thứ tự NULL và chuỗi có thể khác theo hệ quản trị hoặc collation. Nếu kết quả cần ổn định giữa môi trường:

- Chỉ rõ NULLS FIRST/LAST nếu database hỗ trợ, hoặc dùng biểu thức CASE.
- Dùng collation phù hợp với hợp đồng ngôn ngữ.
- Chuẩn hóa timestamp và timezone.
- Thêm tie-breaker duy nhất khi timestamp có thể trùng.

Đừng dựa vào mặc định của database nếu ứng dụng chạy nhiều engine hoặc môi trường khác nhau.

## 8. ORM và collection được trả về

ORM có thể trả query result trong List, Set hoặc collection của entity. Kiểu collection không tự tạo thứ tự database.

Ví dụ repository:

~~~java
List<Order> findAllByCustomerId(Long customerId);
~~~

Nếu query không khai báo sort, không nên giả định List có thứ tự ổn định. Nếu cần đơn mới nhất trước:

~~~java
List<Order> findAllByCustomerIdOrderByCreatedAtDescIdDesc(
    Long customerId
);
~~~

Hoặc truyền Sort rõ ràng:

~~~java
repository.findAllByCustomerId(
    customerId,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);
~~~

Với collection association, phải phân biệt:

- @OrderBy: truy vấn collection theo thuộc tính.
- @OrderColumn: lưu vị trí của phần tử trong danh sách.

Hai cơ chế có semantics khác nhau. Chỉ dùng mapping thứ tự khi thứ tự là một phần dữ liệu hoặc hợp đồng của ứng dụng.

## 9. Chọn assertion đúng với hợp đồng

Test nên phản ánh liệu thứ tự có ý nghĩa hay không.

| Assertion | Phù hợp khi | Phát hiện phần tử trùng |
|---|---|---|
| So sánh List theo vị trí | Thứ tự là hợp đồng | Có |
| So sánh Set | Chỉ cần membership của phần tử duy nhất | Không giữ số lần xuất hiện |
| So sánh multiset/frequency map | Không quan tâm thứ tự nhưng số lần xuất hiện quan trọng | Có |
| Sort hai phía rồi so sánh | Thứ tự không thuộc hợp đồng và comparator xác định | Có |
| containsExactlyInAnyOrder | Cần đúng phần tử và số lần xuất hiện, không cần thứ tự | Có |

### 9.1. Thứ tự không quan trọng

Ví dụ với AssertJ:

~~~java
assertThat(actual)
    .extracting(Order::getId)
    .containsExactlyInAnyOrder(101L, 102L, 103L);
~~~

Assertion này vẫn phát hiện thiếu hoặc thừa ID và số lần xuất hiện khác nhau. Không nên chuyển sang Set nếu duplicate là lỗi cần phát hiện, chẳng hạn JOIN làm nhân đôi hàng.

### 9.2. Thứ tự quan trọng

Nếu chức năng cam kết sắp xếp theo ngày tạo giảm dần rồi ID giảm dần, test phải so sánh sequence theo quy tắc đó:

~~~java
assertThat(actual)
    .extracting(Order::getId)
    .containsExactly(103L, 102L, 101L);
~~~

Fixture phải có dữ liệu tạo được trường hợp tie ở createdAt để chứng minh tie-breaker thực sự được dùng. Nếu tất cả timestamp khác nhau, test có thể không phát hiện việc thiếu order_id.

### 9.3. Không sort để che lỗi cần phát hiện

Nếu sản phẩm phải trả về kết quả đã sắp xếp, không nên sort actual trong test rồi so sánh với expected. Làm vậy sẽ che một lỗi sort ở sản phẩm.

Chỉ chuẩn hóa thứ tự trong test khi thứ tự không thuộc hợp đồng. Nếu thứ tự là hợp đồng, kiểm tra chính sequence mà caller nhận được.

## 10. Tạo fixture xác định

Fixture nên tạo dữ liệu đủ để kiểm tra quy tắc, không dựa vào thời gian thực hoặc thứ tự insert tình cờ.

Ví dụ fixture SQL:

~~~sql
INSERT INTO orders(order_id, customer_id, created_at, status)
VALUES
    (101, 42, TIMESTAMP '2026-04-01 10:00:00', 'pending'),
    (102, 42, TIMESTAMP '2026-04-01 10:00:00', 'paid'),
    (103, 42, TIMESTAMP '2026-03-31 09:00:00', 'cancelled');
~~~

Hai hàng đầu có cùng timestamp, vì vậy test sort theo ngày phải xác minh tie-breaker order_id.

Với filesystem, tạo thư mục fixture trong thư mục tạm riêng cho test. Tạo tên file theo dữ liệu cố định, không phụ thuộc thứ tự tạo. Nếu test yêu cầu alphabet, assertion phải kiểm tra kết quả đã sắp xếp theo alphabet; nếu không yêu cầu, so sánh tập đường dẫn và số lượng file.

### 10.1. Không dùng sleep để tạo thứ tự

Không dùng sleep giữa các lần insert file hoặc bản ghi để hy vọng timestamp khác nhau. Sleep làm test chậm và không bảo đảm độ phân giải đồng hồ. Hãy gán timestamp cố định hoặc dùng clock giả lập.

### 10.2. Dữ liệu riêng cho mỗi worker

Khi CI chạy song song, test không nên dùng chung thư mục hoặc khóa dữ liệu cố định có thể xung đột. Dùng temp directory riêng, namespace riêng hoặc ID có nguồn tạo xác định cho mỗi test/worker. Nếu ID ngẫu nhiên, ghi lại seed hoặc ID để có thể tái hiện.

## 11. Ví dụ kiểm thử collection và filesystem

### 11.1. Kiểm tra collection không thứ tự

~~~java
Map<String, Integer> actual = service.countByCategory();

assertThat(actual).containsExactlyInAnyOrderEntriesOf(
    Map.of(
        "books", 4,
        "games", 2,
        "music", 3
    )
);
~~~

Ví dụ dùng assertion map theo entry; API assertion cụ thể tùy phiên bản AssertJ. Mục tiêu là kiểm tra các cặp key-value mà không phụ thuộc iteration order.

### 11.2. Kiểm tra output có thứ tự

~~~java
List<String> actual = service.listCategoryNamesSorted();

assertThat(actual).containsExactly(
    "books",
    "games",
    "music"
);
~~~

Ở đây tên phương thức và hợp đồng nói rõ kết quả được sắp xếp. Assertion theo sequence là phù hợp.

### 11.3. Kiểm tra danh sách file

~~~java
List<String> actual = fileService.listRelativePaths(root);

assertThat(actual).containsExactly(
    "a/config.yml",
    "b/data.json",
    "c/input.txt"
);
~~~

Test này chỉ phù hợp nếu fileService cam kết trả danh sách theo thứ tự đã định. Nếu phương thức chỉ liệt kê file mà không cam kết sort, hãy dùng containsExactlyInAnyOrder và kiểm tra số lượng/duplicate riêng.

## 12. Serialization và output tái lập

Thứ tự collection có thể ảnh hưởng đến JSON, YAML, CSV, log, checksum và artifact. Nếu output được so sánh byte-for-byte hoặc dùng làm cache key, thứ tự cần được chuẩn hóa.

Ví dụ hai JSON object có thể mang cùng ý nghĩa dù thứ tự field khác nhau theo semantics của định dạng. Nhưng nếu test so sánh chuỗi JSON thô, khác thứ tự field có thể làm test fail. Hãy parse rồi so sánh cấu trúc khi thứ tự field không phải hợp đồng.

Ngược lại, JSON array có thứ tự có ý nghĩa. Nếu API trả array theo thứ tự nghiệp vụ, phải kiểm tra sequence và định nghĩa sort ở server.

Đối với CSV, mỗi dòng thường biểu diễn bản ghi theo một sequence. Nếu thứ tự dòng không phải hợp đồng, test nên parse thành record và so sánh theo khóa; nếu file là báo cáo cần sắp xếp, hãy định nghĩa sort trước khi xuất.

Đối với checksum tổng hợp từ nhiều file, phải xác định thứ tự file và cách chuẩn hóa nội dung trước khi tính. Nếu không, cùng tập file có thể tạo checksum khác nhau chỉ vì thứ tự nối byte.

## 13. Điều tra lỗi thứ tự trong CI

Khi test chỉ thất bại trên một máy, một hệ điều hành hoặc khi chạy song song, hãy kiểm tra thứ tự của tất cả nguồn dữ liệu.

Quy trình điều tra:

1. Ghi lại đầu vào, seed, danh sách ID và môi trường.
2. Xác định assertion đang so sánh sequence hay chỉ cần membership.
3. Kiểm tra collection nguồn và semantics iteration của nó.
4. Kiểm tra comparator có tie-breaker và xử lý null không.
5. Kiểm tra filesystem traversal, symlink và case sensitivity.
6. Ghi lại danh sách đường dẫn tương đối trước khi xử lý.
7. Lấy SQL thực tế và kiểm tra ORDER BY ở query ngoài cùng.
8. Kiểm tra LIMIT/OFFSET, pagination và dữ liệu thay đổi đồng thời.
9. Kiểm tra locale, timezone, Unicode và phiên bản runtime/database.
10. Chạy lại với cùng fixture và seed để xác nhận có thể tái hiện.

Không nên chỉ retry test cho đến khi pass. Retry có thể làm lỗi biến mất tạm thời mà không loại bỏ giả định thứ tự sai.

### 13.1. Bằng chứng nên lưu

Tùy nguồn gây lỗi, lưu:

- Danh sách collection theo dạng key/value hoặc ID, không chỉ log vị trí.
- Comparator hoặc tiêu chí sort được sử dụng.
- Danh sách đường dẫn tương đối và metadata file cần thiết.
- SQL, tham số và query plan khi cần.
- Database engine/version và filesystem/OS.
- Locale, timezone, encoding và runtime version.
- Seed và fixture ID.
- Worker ID, thread ID và thứ tự hoàn tất nếu có xử lý song song.

Bằng chứng nên đủ để tái hiện nhưng không chứa secret hoặc dữ liệu cá nhân không cần thiết.

## 14. Những sai lầm thường gặp

- **Dựa vào HashMap hoặc HashSet iteration:** thứ tự không được cam kết.
- **Chuyển HashMap sang LinkedHashMap rồi cho rằng đã sort:** thứ tự nguồn có thể vẫn không xác định.
- **Dùng comparator không có tie-breaker:** các phần tử bằng nhau vẫn giữ thứ tự nguồn.
- **Dùng TreeSet với comparator không phân biệt đủ phần tử:** có thể làm mất phần tử được xem là tương đương.
- **Cho rằng stable sort luôn tạo kết quả xác định:** stable sort giữ thứ tự nguồn khi comparator bằng nhau.
- **Dùng parallel forEach khi output cần thứ tự:** thứ tự side effect không được bảo đảm.
- **Duyệt filesystem rồi xử lý ngay:** thứ tự file có thể khác giữa môi trường.
- **Dùng timestamp file làm tiêu chí duy nhất:** độ phân giải và metadata khác nhau.
- **Bỏ qua symlink và case sensitivity:** tập file có thể khác giữa OS.
- **Dùng SELECT không ORDER BY:** database không cam kết thứ tự hàng.
- **ORDER BY trên trường không duy nhất:** kết quả vẫn có tie chưa được phân xử.
- **Dùng LIMIT/OFFSET thiếu thứ tự đầy đủ:** trang có thể lặp hoặc bỏ sót hàng.
- **Sort actual trong test dù sản phẩm phải sort:** assertion che lỗi chức năng.
- **Dùng Set để so sánh khi duplicate là lỗi cần phát hiện:** test có thể bỏ sót hàng trùng.
- **Dùng sleep để tạo thứ tự thời gian:** test chậm và không tái lập chắc chắn.
- **Chỉ retry flaky test:** lỗi thứ tự gốc vẫn còn.

## Checklist bảo đảm thứ tự xác định

- [ ] Xác định thứ tự có thuộc hợp đồng của chức năng hay không.
- [ ] Chọn collection phù hợp với semantics cần có.
- [ ] Không dựa vào iteration order của HashMap, HashSet hoặc collection đồng thời.
- [ ] Comparator có quy tắc null, locale và tie-breaker duy nhất khi cần.
- [ ] Không nhầm stable sort với thứ tự toàn phần.
- [ ] Parallel processing không tạo side effect phụ thuộc lịch chạy thread.
- [ ] Filesystem traversal có chính sách symlink và root rõ ràng.
- [ ] Danh sách file được chuẩn hóa thành relative path và sort khi thứ tự cần thiết.
- [ ] Không dùng timestamp file làm tie-breaker duy nhất.
- [ ] Query có ORDER BY ở cấp kết quả cuối cùng khi cần sequence.
- [ ] ORDER BY có tie-breaker duy nhất.
- [ ] Pagination dùng thứ tự đầy đủ và semantics phù hợp với concurrent changes.
- [ ] ORM repository và association khai báo sort nếu thứ tự là hợp đồng.
- [ ] Assertion phân biệt sequence, set và multiset.
- [ ] Fixture có trường hợp tie để kiểm tra tie-breaker.
- [ ] Test chạy được trên OS/runtime/database mục tiêu.
- [ ] CI lưu seed, danh sách ID/path và SQL để truy vết.
- [ ] Không dùng retry hoặc sleep để che thứ tự không xác định.

## Kết luận

Collection, filesystem và database có thể trả phần tử theo thứ tự khác nhau nếu hợp đồng không quy định thứ tự. Khi thứ tự có ý nghĩa, hãy chọn cấu trúc collection phù hợp, dùng comparator toàn phần, chuẩn hóa danh sách file và khai báo ORDER BY ở truy vấn cuối cùng với tie-breaker duy nhất. Khi thứ tự không quan trọng, test nên so sánh membership hoặc multiset để vẫn phát hiện thiếu và trùng mà không phụ thuộc vị trí. Fixture xác định, chính sách môi trường rõ ràng và bằng chứng đủ chi tiết giúp kết quả kiểm thử tái lập qua máy phát triển, CI và các lần nâng cấp nền tảng.
