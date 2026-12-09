# Khi nào vòng lặp tường minh diễn đạt yêu cầu rõ ràng hơn?

Java Stream giúp mô tả các phép biến đổi dữ liệu như lọc, ánh xạ, loại trùng, sắp xếp và tổng hợp. Tuy nhiên, không phải mọi thuật toán xử lý một tập phần tử đều phù hợp với pipeline. Có những trường hợp vòng lặp `for`, `while` hoặc `do-while` diễn đạt ý định trực tiếp hơn vì bài toán phụ thuộc vào trạng thái thay đổi, thứ tự thao tác, điều kiện dừng động hoặc nhiều bước điều khiển phối hợp.

Điểm cần quyết định không phải là “Stream hiện đại hơn hay vòng lặp truyền thống hơn”, mà là **cấu trúc nào làm cho quy tắc nghiệp vụ và luồng xử lý dễ đọc, dễ kiểm chứng nhất**. Nếu yêu cầu chủ yếu là biến đổi một tập dữ liệu, pipeline thường rõ. Nếu yêu cầu chủ yếu là điều khiển một quá trình qua nhiều trạng thái, vòng lặp tường minh thường dễ hiểu hơn.

## 1. Hai cách diễn đạt phục vụ hai kiểu bài toán

Stream tập trung vào việc mô tả chuỗi phép toán trên dữ liệu. Người đọc thường quan tâm phần tử nào được giữ, mỗi phần tử được biến đổi ra sao và kết quả cuối cùng có hình dạng gì.

```java
List<String> activeNames = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .toList();
```

Đoạn mã nói rõ yêu cầu: chỉ lấy người dùng đang hoạt động, chuyển mỗi người thành tên và thu kết quả thành danh sách.

Vòng lặp tường minh thể hiện trực tiếp cách chương trình tiến qua dữ liệu và thay đổi trạng thái:

```java
List<String> activeNames = new ArrayList<>();

for (User user : users) {
    if (user.isActive()) {
        activeNames.add(user.name());
    }
}
```

Với ví dụ đơn giản này, cả hai cách đều hợp lý. Stream làm nổi bật phép biến đổi; vòng lặp làm lộ rõ thao tác thêm phần tử vào danh sách. Khi quy tắc phức tạp hơn, sự khác biệt về mức độ rõ ràng trở nên quan trọng.

Có thể dùng câu hỏi sau để định hướng:

- Nếu mô tả tự nhiên của yêu cầu là “lọc, chuyển đổi, nhóm, sắp xếp, tổng hợp”, hãy thử Stream trước.
- Nếu mô tả tự nhiên là “lặp cho đến khi..., cập nhật trạng thái..., nếu gặp trường hợp này thì thoát..., ở bước tiếp theo dùng kết quả của bước trước”, hãy cân nhắc vòng lặp.

Đây là định hướng, không phải quy tắc tuyệt đối. Stream có các thao tác ngắn mạch và phép tổng hợp trạng thái; vòng lặp cũng có thể làm một phép lọc đơn giản. Hãy chọn cách diễn đạt ít che khuất ý định hơn.

## 2. Khi thuật toán là một quá trình có trạng thái

Vòng lặp thường rõ hơn khi mỗi bước phụ thuộc vào trạng thái đã tích lũy từ các bước trước, và trạng thái đó quyết định bước tiếp theo.

Ví dụ, xử lý các sự kiện tài khoản theo thứ tự thời gian. Sau mỗi sự kiện, chương trình cập nhật số dư, lưu lại trạng thái và dừng tại sự kiện đầu tiên làm số dư âm:

```java
BigDecimal balance = initialBalance;
List<BalanceSnapshot> snapshots = new ArrayList<>();

for (Event event : events) {
    balance = apply(balance, event);
    snapshots.add(new BalanceSnapshot(event.id(), balance));

    if (balance.signum() < 0) {
        break;
    }
}
```

Vòng lặp cho thấy trình tự nghiệp vụ theo đúng thứ tự: áp dụng sự kiện, ghi nhận số dư mới, rồi kiểm tra điều kiện dừng. Mỗi vòng lặp là một bước chuyển trạng thái.

Có thể cố gắng biểu diễn một phần việc bằng `map` và `takeWhile`, nhưng nếu việc tính số dư cần trạng thái tích lũy, ghi nhận kết quả trung gian và dừng theo kết quả vừa tính, pipeline có thể phải dùng một đối tượng mutable bên ngoài hoặc một bộ tích lũy tự định nghĩa. Khi đó, cấu trúc Stream có nguy cơ che khuất chính thuật toán mà người đọc cần hiểu.

Vòng lặp đặc biệt phù hợp với:

- Máy trạng thái (*state machine*): trạng thái hiện tại quyết định chuyển trạng thái tiếp theo.
- Thuật toán tích lũy nhiều biến: mỗi bước cập nhật nhiều bộ đếm hoặc cấu trúc dữ liệu có quan hệ với nhau.
- Phân tích chuỗi sự kiện: kết quả ở vị trí hiện tại phụ thuộc lịch sử đã xử lý.
- Quy trình thử lại: mỗi lần thử có thể thay đổi thời gian chờ, trạng thái lỗi hoặc chiến lược tiếp theo.

Nếu có thể đặt tên cho trạng thái và bước chuyển một cách rõ ràng, vòng lặp giúp người đọc theo dõi bất biến của thuật toán dễ hơn.

## 3. Khi điều kiện dừng phụ thuộc vào nhiều bước xử lý

Stream hỗ trợ một số thao tác ngắn mạch (*short-circuiting*) như `findFirst`, `findAny`, `anyMatch`, `allMatch` và `noneMatch`. `limit` cũng giới hạn số phần tử; `takeWhile` có từ Java 9 cho Stream có thứ tự.

Với điều kiện đơn giản, nên tận dụng các thao tác này:

```java
Optional<User> firstAdmin = users.stream()
    .filter(User::isAdmin)
    .findFirst();
```

Nhưng khi điều kiện dừng chỉ có thể xác định sau nhiều hành động phối hợp, vòng lặp có thể rõ hơn:

```java
int attempts = 0;
Result result = null;

while (attempts < maxAttempts) {
    attempts++;
    result = callService();

    if (result.isSuccessful()) {
        break;
    }

    if (!result.isRetryable()) {
        break;
    }

    waitBeforeRetry(attempts);
}
```

Yêu cầu ở đây là một quy trình thử lại: gọi dịch vụ, phân loại kết quả, quyết định có thử lại không và điều chỉnh thời gian chờ. Mỗi vòng lặp chứa một đơn vị quy trình có điều kiện. Chuyển nó thành Stream thường đòi hỏi mô hình hóa trạng thái và tác dụng phụ qua các abstraction khác, khiến luồng điều khiển khó nhìn thấy hơn.

Vòng lặp cũng thích hợp khi cần:

- `break` để thoát khỏi vòng lặp ngay khi một điều kiện nghiệp vụ xuất hiện.
- `continue` để bỏ qua phần còn lại của một lượt xử lý theo nhiều nhánh.
- `return` để kết thúc trực tiếp phương thức khi đã xác định được kết quả.
- Vòng lặp lồng nhau có điều kiện thoát hoặc chuyển hướng phụ thuộc nhiều cấp.

Tuy nhiên, không nên kết luận rằng Stream không thể dừng sớm. Nếu chỉ cần tìm phần tử đầu tiên, kiểm tra có phần tử thỏa điều kiện hay lấy một số lượng giới hạn, các terminal/intermediate operation tương ứng thường ngắn gọn và rõ hơn vòng lặp tự viết.

## 4. Khi thuật toán cần chỉ số hoặc quan hệ giữa các vị trí

Stream làm việc tự nhiên với từng phần tử. Khi yêu cầu phụ thuộc trực tiếp vào chỉ số, vị trí trước/sau hoặc nhiều dãy cần duyệt đồng bộ, vòng lặp thường diễn đạt cấu trúc dữ liệu rõ ràng hơn.

### 4.1. So sánh phần tử liền kề

Giả sử cần tìm vị trí đầu tiên mà dãy số giảm so với phần tử đứng trước:

```java
int firstDrop = -1;

for (int i = 1; i < values.length; i++) {
    if (values[i] < values[i - 1]) {
        firstDrop = i;
        break;
    }
}
```

Chỉ số `i` và `i - 1` là một phần trực tiếp của quy tắc. Vòng lặp biểu đạt rõ phạm vi duyệt và điều kiện dừng. Có thể dùng `IntStream.range`, nhưng khi thuật toán cần truy cập nhiều vị trí lân cận và thoát tại điểm đầu tiên, vòng lặp thường dễ đọc hơn.

### 4.2. Duyệt đồng thời nhiều dãy

Giả sử cần ghép phần tử cùng vị trí từ hai danh sách cho đến khi một danh sách hết:

```java
int size = Math.min(left.size(), right.size());
List<Pair<String, Integer>> pairs = new ArrayList<>();

for (int i = 0; i < size; i++) {
    pairs.add(new Pair<>(left.get(i), right.get(i)));
}
```

Vòng lặp thể hiện trực tiếp rằng hai phần tử được ghép theo cùng chỉ số và số cặp bằng độ dài ngắn hơn. Java Stream API chuẩn không có một thao tác `zip` tổng quát tương đương trong mọi trường hợp; tự xây dựng pipeline chỉ để mô phỏng chỉ số có thể làm ý định khó nhận ra.

### 4.3. Cập nhật mảng tại chỗ

Nếu yêu cầu là sửa trực tiếp từng phần tử của một mảng hiện có, vòng lặp theo chỉ số rất thẳng:

```java
for (int i = 0; i < values.length; i++) {
    values[i] = normalize(values[i]);
}
```

Stream thường được dùng để tạo một kết quả biến đổi mới, thay vì làm thay đổi nguồn. Có thể dùng `IntStream.range` để cập nhật mảng, nhưng khi mục tiêu chính là ghi vào từng vị trí của mảng, vòng lặp thường thể hiện ý định tốt hơn và tránh biến `map` thành nơi chứa tác dụng phụ.

## 5. Khi mỗi lượt có nhiều nhánh điều khiển

Pipeline dễ đọc khi các phép toán có cấu trúc tương đối tuyến tính. Nếu mỗi phần tử phải đi qua nhiều nhánh có hành vi khác nhau, vòng lặp có thể cho thấy toàn bộ quy trình trong một khối mã.

```java
List<Receipt> receipts = new ArrayList<>();
List<RejectedRecord> rejected = new ArrayList<>();

for (RawRecord record : records) {
    if (record.isBlank()) {
        continue;
    }

    ParsedRecord parsed;
    try {
        parsed = parse(record);
    } catch (ParseException ex) {
        rejected.add(new RejectedRecord(record, ex.getMessage()));
        continue;
    }

    if (!parsed.isSupported()) {
        rejected.add(new RejectedRecord(record, "Unsupported record type"));
        continue;
    }

    receipts.add(toReceipt(parsed));
}
```

Mỗi bản ghi có thể bị bỏ qua, bị từ chối do lỗi phân tích, bị từ chối do loại không hỗ trợ hoặc chuyển thành biên nhận. `continue` làm rõ rằng một nhánh đã hoàn tất xử lý bản ghi hiện tại và chuyển sang bản ghi tiếp theo.

Có thể viết một số pipeline riêng để phân loại, nhưng nếu việc phân loại và xử lý cần chia sẻ lỗi, thứ tự, hoặc nhiều đầu ra liên quan, vòng lặp thường giúp tránh phải duyệt nguồn nhiều lần hoặc xây dựng nhiều Collector tùy chỉnh.

## 6. Khi xử lý lỗi và ngoại lệ checked là một phần của luồng chính

Các hàm truyền vào Stream thường có kiểu hàm không khai báo ngoại lệ checked. Vì vậy, khi một thao tác như đọc hoặc phân tích có thể ném `IOException` hay một checked exception khác, việc dùng Stream có thể cần bắt ngoại lệ rồi bọc thành unchecked exception hoặc tạo abstraction riêng.

Với vòng lặp, xử lý lỗi tại đúng bước thường tự nhiên hơn:

```java
List<ParsedRecord> parsedRecords = new ArrayList<>();

try (BufferedReader reader = Files.newBufferedReader(path)) {
    String line;

    while ((line = reader.readLine()) != null) {
        ParsedRecord record = parseLine(line); // có thể ném IOException
        parsedRecords.add(record);
    }
}
```

Ở đây, đọc từng dòng và phân tích dòng là một quy trình tuần tự có ngoại lệ checked. `try-with-resources` quản lý vòng đời của reader, còn `while` làm rõ điều kiện dừng khi hết tệp.

Stream vẫn có thể phù hợp với I/O:

```java
try (Stream<String> lines = Files.lines(path)) {
    List<ParsedRecord> parsedRecords = lines
        .map(this::parseUnchecked)
        .toList();
}
```

Nhưng nếu `parseUnchecked` phải bọc ngoại lệ, cần xem xét cách truyền lỗi, giữ nguyên nguyên nhân và xử lý từng dòng lỗi. Khi logic lỗi là một phần quan trọng của nghiệp vụ, vòng lặp có thể làm rõ hơn cách phân loại và phục hồi.

Không nên hiểu rằng Stream không quản lý được tài nguyên. Stream từ `Files.lines` phải được đóng, thường bằng `try-with-resources`, giống như các tài nguyên I/O khác.

## 7. Khi tác dụng phụ và thứ tự thực hiện phải được nhìn thấy

Stream được thiết kế thuận lợi cho các phép biến đổi không trạng thái và không can thiệp vào nguồn. Nếu pipeline có nhiều tác dụng phụ, đặc biệt khi xử lý song song, việc đọc và chứng minh hành vi có thể khó hơn.

Ví dụ, gửi thông báo theo thứ tự ưu tiên và dừng khi gặp lỗi nghiêm trọng:

```java
for (Notification notification : notifications) {
    SendResult result = sender.send(notification);

    if (result.isPermanentFailure()) {
        recordFailure(notification, result);
        break;
    }

    if (result.isRetryableFailure()) {
        scheduleRetry(notification, result);
    }
}
```

Vòng lặp cho thấy rõ thứ tự gửi, hành động khi lỗi tạm thời và điểm dừng khi lỗi vĩnh viễn. Nếu dùng `parallelStream().forEach(...)`, các hành động có thể chạy đồng thời và không theo thứ tự nguồn. Điều đó có thể vi phạm yêu cầu nghiệp vụ.

Tuy nhiên, vòng lặp không tự động làm cho tác dụng phụ an toàn. Vẫn cần xác định hành động có thể được gọi lại không, lỗi có làm dừng quy trình không, có cần giao dịch hoặc cơ chế chống lặp không và trạng thái dùng chung có được bảo vệ không.

## 8. Khi cần quan sát và gỡ lỗi từng bước

Vòng lặp tường minh có thể dễ gỡ lỗi khi người phát triển cần dừng tại một phần tử, xem chỉ số, kiểm tra biến tích lũy hoặc theo dõi trạng thái qua từng lượt.

```java
int total = 0;

for (int value : values) {
    int normalized = normalize(value);
    total += normalized;

    if (total > threshold) {
        break;
    }
}
```

Debugger có thể dừng ở từng vòng lặp và quan sát `value`, `normalized`, `total` cùng điều kiện thoát. Điều này hữu ích khi chính quá trình chuyển trạng thái là đối tượng cần điều tra.

Stream vẫn có thể gỡ lỗi bằng cách đặt breakpoint trong method được tham chiếu, đặt tên cho predicate/mapper, hoặc tạm thời dùng `peek` để quan sát. Nhưng không nên biến `peek` thành cơ chế ghi nhận nghiệp vụ vì pipeline có thể được tối ưu và không bảo đảm mọi lời gọi quan sát xảy ra như một vòng lặp thủ công.

Nếu pipeline dài và khó đọc, trước tiên hãy thử tách các quy tắc thành method có tên rõ ràng. Nếu sau khi tách mà luồng vẫn khó theo dõi vì nhiều trạng thái và nhánh điều khiển, chuyển sang vòng lặp là lựa chọn hợp lý.

## 9. Hiệu năng không phải lý do duy nhất để chọn vòng lặp

Không thể kết luận vòng lặp luôn nhanh hơn Stream hoặc ngược lại. JIT compiler có thể tối ưu cả hai cách. Hiệu năng phụ thuộc vào nguồn, số lượng phần tử, boxing, cấp phát đối tượng, thao tác có trạng thái, cách chia nhỏ dữ liệu, chi phí đồng bộ và hành vi của lambda.

Vòng lặp có thể phù hợp khi:

- Cần cập nhật mảng hoặc cấu trúc dữ liệu tại chỗ.
- Cần tránh tạo nhiều đối tượng trung gian trong một đoạn xử lý nóng đã được đo đạc.
- Cần thoát ngay theo điều kiện phức tạp hoặc kiểm soát chính xác số bước.
- Cần tối ưu một thuật toán tuần tự có trạng thái rõ ràng.

Stream có thể phù hợp khi:

- Các phép biến đổi độc lập và dễ chia nhỏ.
- Pipeline diễn đạt rõ hơn mục tiêu xử lý.
- Các thao tác chuẩn như `filter`, `map`, `reduce` hoặc `collect` phù hợp trực tiếp với bài toán.
- Có thể tận dụng xử lý song song an toàn và hiệu quả.

Hãy đo bằng benchmark phù hợp, với dữ liệu đại diện và cách chạy ổn định. Không nên hy sinh khả năng đọc chỉ vì giả định rằng một phong cách chắc chắn nhanh hơn.

## 10. Những trường hợp Stream vẫn rõ hơn vòng lặp

Để tránh lạm dụng vòng lặp, cần nhận diện các bài toán mà Stream diễn đạt rất tốt.

### 10.1. Lọc rồi chuyển đổi

```java
List<String> emails = users.stream()
    .filter(User::isActive)
    .map(User::email)
    .filter(Objects::nonNull)
    .toList();
```

Các phép biến đổi tuyến tính, độc lập trên từng phần tử thường rất dễ đọc dưới dạng pipeline.

### 10.2. Tổng hợp theo phép toán chuẩn

```java
BigDecimal total = invoices.stream()
    .map(Invoice::amount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

Khi phép tổng hợp có identity và phép kết hợp rõ ràng, `reduce` thể hiện mục tiêu trực tiếp.

### 10.3. Tìm kiếm hoặc kiểm tra điều kiện

```java
boolean hasInvalidRecord = records.stream()
    .anyMatch(record -> !record.isValid());
```

`anyMatch` nói thẳng rằng chỉ cần biết có ít nhất một phần tử không hợp lệ. Viết vòng lặp với cờ boolean và `break` cũng đúng, nhưng dài hơn mà không tăng độ rõ ràng.

### 10.4. Nhóm và lập chỉ mục kết quả

```java
Map<String, List<Order>> ordersByCustomer = orders.stream()
    .collect(Collectors.groupingBy(Order::customerId));
```

Collector chuẩn đã diễn đạt rõ ý định nhóm phần tử theo khóa. Tự viết vòng lặp và quản lý `Map` thường không đem lại lợi ích nếu không có quy tắc bổ sung đặc biệt.

## 11. Bảng quyết định: chọn Stream hay vòng lặp

| Dấu hiệu của yêu cầu | Cách thường rõ hơn | Lý do |
| --- | --- | --- |
| Lọc, ánh xạ, loại trùng, sắp xếp | Stream | Các phép biến đổi được biểu đạt trực tiếp. |
| Tính tổng, đếm, tìm min/max | Stream hoặc primitive stream | Có thao tác tổng hợp chuẩn. |
| Tìm phần tử đầu tiên hoặc kiểm tra có/không | Stream | `findFirst`, `anyMatch`, `noneMatch` hỗ trợ dừng sớm. |
| Cập nhật trạng thái sau từng bước | Vòng lặp | Trạng thái và thứ tự chuyển đổi được nhìn thấy. |
| Dừng theo kết quả vừa tính hoặc nhiều điều kiện | Vòng lặp | `break`, `continue` thể hiện luồng điều khiển trực tiếp. |
| Cần chỉ số, so sánh vị trí kề nhau hoặc ghép nhiều dãy | Vòng lặp | Quan hệ giữa vị trí là phần trung tâm của thuật toán. |
| Nhiều nhánh lỗi và phục hồi khác nhau | Vòng lặp | Mỗi nhánh xử lý có thể được trình bày tại nơi xảy ra. |
| Pipeline tuyến tính, không tác dụng phụ | Stream | Mục tiêu biến đổi nổi bật hơn chi tiết điều khiển. |
| Xử lý song song các phần tử độc lập | Stream có thể phù hợp | API hỗ trợ phân tách và kết hợp, nếu các hàm an toàn. |
| Thao tác I/O tuần tự với checked exception và trạng thái | Vòng lặp thường rõ | Cách đọc, xử lý lỗi và đóng tài nguyên hiện rõ trong luồng mã. |

Không có cột nào là luật bắt buộc. Đây là các dấu hiệu để cân nhắc, sau đó cần kiểm tra hợp đồng và yêu cầu thực tế.

## 12. Cách chuyển đổi mà không làm mất ý nghĩa

Khi refactor vòng lặp thành Stream hoặc ngược lại, hãy bảo toàn các đặc tính quan sát được của chương trình.

1. **Xác định kết quả và tác dụng phụ:** phương thức trả về gì, có sửa dữ liệu hay gọi dịch vụ bên ngoài không?
2. **Xác định thứ tự:** kết quả có phụ thuộc thứ tự nguồn hoặc thứ tự tác động không?
3. **Xác định điều kiện dừng:** vòng lặp có `break`, `continue`, `return` hay dừng do trạng thái tích lũy không?
4. **Xác định trạng thái:** biến nào được cập nhật giữa các lượt và bất biến nào phải luôn đúng?
5. **Xác định lỗi:** ngoại lệ được ném, bắt, ghi nhận hay dùng để bỏ qua phần tử như thế nào?
6. **Xác định tài nguyên:** nguồn có cần đóng hoặc giải phóng sau khi xử lý không?
7. **Kiểm thử tương đương:** dùng đầu vào rỗng, dữ liệu biên, phần tử trùng, lỗi và trường hợp dừng sớm để so sánh hành vi.

Đặc biệt, khi chuyển vòng lặp sang Stream, đừng đưa biến mutable bên ngoài vào lambda chỉ để tái tạo từng câu lệnh. Cách đó thường làm mất lợi ích khai báo và có thể gây lỗi khi pipeline chạy song song.

Khi chuyển Stream sang vòng lặp, hãy giữ nguyên ngữ nghĩa của thao tác. Ví dụ, `findFirst` yêu cầu phần tử đầu tiên theo encounter order nếu nguồn có thứ tự; một vòng lặp trên nguồn không có thứ tự không thể tự tạo ra bảo đảm đó.

## 13. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Stream luôn tốt hơn vòng lặp vì ngắn hơn. | Mã ngắn nhưng che khuất trạng thái hoặc nhánh điều khiển sẽ khó hiểu hơn. |
| Vòng lặp luôn nhanh hơn. | Cả hai đều có thể được JIT tối ưu; cần đo trên workload thực tế. |
| Stream không hỗ trợ dừng sớm. | Có `findFirst`, `anyMatch`, `limit`, `takeWhile` và các thao tác ngắn mạch khác. |
| Dùng `forEach` là cách thay thế mọi vòng lặp. | `forEach` không thể hiện tốt `break`, `continue`, nhiều trạng thái và quy trình phục hồi. |
| Vòng lặp có tác dụng phụ thì luôn dễ hiểu và an toàn. | Vẫn phải quản lý thứ tự, lỗi, đồng bộ và khả năng chạy lặp. |
| Pipeline dài luôn nên đổi thành vòng lặp. | Có thể tách predicate và mapper thành method có tên trước; chỉ đổi cấu trúc khi luồng điều khiển thực sự phù hợp hơn. |
| Chuyển sang Stream không làm thay đổi hành vi. | Thứ tự, ngoại lệ, số lần gọi hàm và tác dụng phụ có thể thay đổi nếu không bảo toàn hợp đồng. |

## Kết luận

Vòng lặp tường minh thường diễn đạt rõ hơn khi thuật toán xoay quanh trạng thái thay đổi, điều kiện dừng động, chỉ số, nhiều nhánh điều khiển, xử lý lỗi tuần tự hoặc tác dụng phụ có thứ tự. Java Stream thường rõ hơn khi yêu cầu là chuỗi phép biến đổi dữ liệu độc lập như lọc, ánh xạ, loại trùng, sắp xếp, tìm kiếm và tổng hợp.

Hãy chọn cấu trúc làm lộ rõ nhất ý định của bài toán. Một chương trình Java tốt có thể kết hợp Stream ở phần biến đổi dữ liệu và vòng lặp ở phần điều phối quy trình. Mục tiêu là giữ cho quy tắc nghiệp vụ, trạng thái và hành vi quan sát được dễ đọc, dễ kiểm thử và dễ bảo trì.
