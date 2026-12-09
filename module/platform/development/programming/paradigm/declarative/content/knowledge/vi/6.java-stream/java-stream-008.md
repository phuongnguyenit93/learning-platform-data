# Hàm hành vi không can thiệp nguồn và tránh trạng thái dùng chung

Java Stream cho phép mô tả một pipeline bằng các phép toán như filter, map, flatMap, sorted, collect và reduce. Cách viết này mang tính khai báo: người viết nêu những phép biến đổi cần áp dụng, còn thư viện Stream tổ chức việc duyệt, đánh giá lười và có thể chia công việc khi chạy song song.

Để thư viện có thể thực hiện pipeline an toàn, các hàm được truyền vào Stream cần tuân thủ hai yêu cầu quan trọng: **không can thiệp vào nguồn dữ liệu trong lúc pipeline đang chạy** (non-interference) và **không phụ thuộc vào trạng thái có thể thay đổi trong lúc đánh giá** (statelessness). Hai yêu cầu này đặc biệt quan trọng với parallel stream, nhưng cũng giúp pipeline tuần tự dễ hiểu, kiểm thử và tối ưu hơn.

Bài này giải thích hai đặc tính trên, cách trạng thái dùng chung làm kết quả khó dự đoán, cách dùng collector và reduction đúng mục đích, cùng quy trình kiểm tra pipeline khi chuyển từ tuần tự sang song song.

## 1. Hai nguyên tắc nền tảng của behavioral parameters

Các phương thức của Stream nhận hàm hoặc đối tượng hành vi (behavioral parameters), chẳng hạn Predicate trong filter, Function trong map, Comparator trong sorted, Consumer trong forEach và accumulator trong reduce/collect.

Thư viện cần các hàm đó có hành vi ổn định trong quá trình đánh giá. Tài liệu Java Stream mô tả hai yêu cầu:

- **Non-interference:** hàm không làm thay đổi nguồn dữ liệu của stream trong khi pipeline đang được thực hiện.
- **Statelessness:** kết quả của hàm không phụ thuộc vào trạng thái có thể thay đổi trong quá trình pipeline được đánh giá.

Hai nguyên tắc này liên quan nhưng khác nhau. Một hàm có thể không sửa collection nguồn nhưng vẫn đọc một biến toàn cục thay đổi liên tục, khiến kết quả phụ thuộc thời điểm chạy. Ngược lại, một hàm có kết quả ổn định theo đầu vào nhưng lại xóa phần tử khỏi collection nguồn trong khi stream đang duyệt, làm vi phạm non-interference.

### 1.1. Non-interference: không sửa nguồn trong lúc xử lý

Nguồn stream có thể là collection, mảng, generator hoặc một nguồn dữ liệu khác. Khi pipeline đang duyệt một collection, không được sửa cấu trúc collection đó từ một hàm hành vi của chính pipeline.

Ví dụ sau là sai thiết kế:

~~~java
List<String> names = new ArrayList<>(
    List.of("An", "", "Binh", "Chi", "Dung")
);

names.stream()
    .filter(name -> {
        if (name.isBlank()) {
            names.remove(name);
        }
        return !name.isBlank();
    })
    .toList();
~~~

Hàm filter vừa đọc phần tử hiện tại vừa sửa collection đang làm nguồn. Với các collection thông thường, việc này có thể gây ConcurrentModificationException, bỏ sót phần tử hoặc hành vi không được bảo đảm. Không nên dựa vào việc một lần chạy tình cờ không phát sinh lỗi.

Nếu mục tiêu là tạo danh sách mới chỉ gồm tên hợp lệ, hãy để pipeline tạo kết quả riêng:

~~~java
List<String> validNames = names.stream()
    .filter(name -> !name.isBlank())
    .toList();
~~~

Nguồn được giữ nguyên; danh sách kết quả được tạo ở cuối pipeline. Nếu thực sự cần cập nhật collection ban đầu, thực hiện sau khi stream đã hoàn tất, hoặc dùng một API có thao tác xóa được thiết kế riêng cho collection đó.

### 1.2. Statelessness: kết quả chỉ phụ thuộc vào đầu vào được truyền vào

Một hàm stateless cho cùng kết quả khi nhận cùng đầu vào, trong cùng ngữ cảnh liên quan. Kết quả của nó không phụ thuộc vào một biến thay đổi qua các lần gọi hoặc trạng thái dùng chung bị tác động bởi luồng khác.

Ví dụ:

~~~java
Predicate<Integer> isPositive = number -> number > 0;
~~~

Kết quả chỉ phụ thuộc vào number.

Ngược lại, predicate dưới đây phụ thuộc vào trạng thái bên ngoài:

~~~java
Set<Integer> seen = new HashSet<>();

Predicate<Integer> firstTime = number -> seen.add(number);
~~~

Mỗi lần gọi làm thay đổi seen. Kết quả cho một số phụ thuộc vào việc số đó đã được xử lý trước đó hay chưa. Khi chạy tuần tự, hành vi có thể phụ thuộc encounter order; khi chạy song song, nhiều luồng có thể cùng truy cập HashSet và gây race condition.

Nếu mục tiêu là loại bỏ phần tử trùng, dùng phép toán có sẵn:

~~~java
List<Integer> uniqueNumbers = numbers.stream()
    .distinct()
    .toList();
~~~

distinct diễn đạt trực tiếp ý định loại trùng theo quy tắc bằng nhau của phần tử. Với stream có encounter order, distinct giữ phần tử xuất hiện đầu tiên theo thứ tự đó. Nếu cần một quy tắc nhận diện khác, hãy mô hình hóa khóa rõ ràng và dùng collector phù hợp.

## 2. Nguồn dữ liệu và trạng thái của phần tử là hai chuyện khác nhau

Không can thiệp nguồn không chỉ là tránh gọi remove hoặc add trên collection. Cần xác định phần nào được xem là nguồn, phần nào là đối tượng nằm trong nguồn và đối tượng đó có được chia sẻ với nơi khác hay không.

Ví dụ, một danh sách có thể không bị thay đổi cấu trúc nhưng các đối tượng Customer bên trong vẫn bị sửa:

~~~java
customers.stream()
    .map(customer -> {
        customer.setStatus("ACTIVE");
        return customer;
    })
    .toList();
~~~

Nếu các Customer còn được tham chiếu từ nơi khác, việc sửa status là một tác dụng phụ có thể quan sát. Nó có thể làm một thành phần khác thấy dữ liệu đổi giữa lúc đang đọc, khiến kết quả phụ thuộc vào thứ tự và thời điểm xử lý. Đây không nhất thiết là sửa cấu trúc collection nguồn, nhưng vẫn tạo trạng thái dùng chung và làm pipeline khó suy luận.

Thay vào đó, nếu mục tiêu là tạo biểu diễn mới, hãy ánh xạ sang một giá trị mới:

~~~java
List<CustomerView> views = customers.stream()
    .map(customer -> new CustomerView(
        customer.id(),
        customer.name(),
        "ACTIVE"
    ))
    .toList();
~~~

Ví dụ này giả định CustomerView là kiểu dữ liệu bất biến hoặc được dùng như một giá trị riêng. Nếu cần cập nhật Customer trong hệ thống, hãy thực hiện một bước ghi có chủ đích, với quy tắc giao dịch và đồng bộ phù hợp.

Một bản sao nông (shallow copy) chỉ tách collection bên ngoài; các đối tượng phần tử vẫn có thể được chia sẻ. Ví dụ, List.copyOf(customers) tạo danh sách không thể sửa cấu trúc qua tham chiếu đó, nhưng không làm các Customer bên trong trở thành bất biến. Nếu cần snapshot thực sự cho phép xử lý độc lập, có thể cần sao chép sâu hoặc ánh xạ sang các đối tượng giá trị bất biến.

## 3. Trạng thái dùng chung làm pipeline khó dự đoán

Trạng thái dùng chung là dữ liệu có thể được nhiều lần gọi hàm hoặc nhiều luồng truy cập. Nó có thể là biến instance, biến static, collection mutable, bộ đếm, cache tự quản lý, đối tượng nghiệp vụ hoặc tài nguyên bên ngoài.

Một pipeline dễ gặp rủi ro khi hàm trung gian đọc hoặc sửa trạng thái như vậy:

~~~java
List<Integer> results = numbers.stream()
    .map(number -> number + offset)
    .toList();
~~~

Nếu offset không thay đổi trong suốt quá trình chạy, ví dụ này có thể hoạt động ổn định. Nhưng nếu một luồng khác thay đổi offset giữa lúc pipeline đang đánh giá, các phần tử có thể được tính với những giá trị offset khác nhau. Kết quả khi đó không còn là một phép biến đổi thống nhất trên cùng đầu vào.

Có thể chụp giá trị cấu hình trước khi tạo pipeline:

~~~java
int offsetForThisRun = configuration.getOffset();

List<Integer> results = numbers.stream()
    .map(number -> number + offsetForThisRun)
    .toList();
~~~

Biến cục bộ này không bị thay đổi sau khi gán, nên pipeline dùng cùng một giá trị trong suốt lần chạy. Nếu configuration là một cấu trúc phức tạp, cần tạo snapshot hoặc đối tượng cấu hình bất biến, thay vì chỉ giữ tham chiếu đến một đối tượng vẫn có thể bị sửa.

### 3.1. Bộ đếm dùng chung trong map hoặc filter

Ví dụ sau thường được viết để đếm số phần tử đã đi qua pipeline:

~~~java
int[] count = {0};

List<Integer> positive = numbers.stream()
    .filter(number -> {
        count[0]++;
        return number > 0;
    })
    .toList();
~~~

Ngay cả khi stream chạy tuần tự, count đã trở thành tác dụng phụ của filter. Việc đếm không còn là một phần của kết quả lọc mà bị giấu trong hàm hành vi. Nếu đổi sang parallel stream, nhiều luồng có thể cùng cập nhật count và làm mất lần tăng.

Dùng bộ đếm nguyên tử có thể tránh mất cập nhật:

~~~java
AtomicInteger count = new AtomicInteger();

List<Integer> positive = numbers.parallelStream()
    .filter(number -> {
        count.incrementAndGet();
        return number > 0;
    })
    .toList();
~~~

Tuy vậy, AtomicInteger chỉ bảo vệ phép tăng khỏi race condition; nó không làm filter trở thành hàm stateless. Tác dụng phụ vẫn nằm trong một bước trung gian, và thứ tự cập nhật không được bảo đảm khi chạy song song. Đồng bộ hóa bộ đếm cũng không làm các bước khác trong pipeline trở nên thuần.

Nếu cần số phần tử dương, hãy biểu diễn phép đếm như một kết quả riêng:

~~~java
long positiveCount = numbers.stream()
    .filter(number -> number > 0)
    .count();
~~~

Nếu cần cả danh sách và số lượng, có thể tính bằng hai pipeline trên một nguồn ổn định, hoặc dùng collector tùy chỉnh để thu thập cả hai trong một lần duyệt. Không nên dùng side effect trong filter chỉ để lấy thêm một con số.

### 3.2. Ghi log trong hàm trung gian

peek thường được dùng để quan sát các phần tử khi gỡ lỗi:

~~~java
List<String> normalized = names.stream()
    .peek(name -> logger.debug("Input: {}", name))
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .toList();
~~~

peek có thể hữu ích trong quá trình chẩn đoán, nhưng không nên trở thành cơ chế nghiệp vụ để bảo đảm audit, gửi thông điệp hoặc cập nhật trạng thái. Các phép toán trung gian được đánh giá lười và một số pipeline có thể được tối ưu để tránh thực hiện bước không ảnh hưởng kết quả. Thao tác kết thúc ngắn mạch cũng có thể dừng trước khi tiêu thụ hết nguồn.

Nếu việc ghi audit là bắt buộc, hãy đặt nó trong bước điều phối rõ ràng sau khi xác định tập phần tử cần ghi nhận, hoặc thiết kế một pipeline sự kiện riêng có hợp đồng về số lần, thứ tự, lỗi và retry. Đừng dựa vào peek để bảo đảm một tác dụng phụ quan trọng đã xảy ra.

## 4. Side effect ở terminal operation: có thể dùng, nhưng phải có chủ đích

Không phải mọi tác dụng phụ đều bị cấm trong Stream. Các terminal operation như forEach và forEachOrdered được thiết kế để thực hiện hành động trên phần tử. Vấn đề là phải hiểu thứ tự, mức song song, số lần và cách xử lý lỗi.

### 4.1. forEach trong parallel stream không bảo đảm thứ tự encounter

~~~java
numbers.parallelStream()
    .forEach(number -> process(number));
~~~

Các hành động có thể chạy trên nhiều luồng và thứ tự thực hiện không nhất thiết giống thứ tự nguồn. Nếu process ghi vào hệ thống ngoài, các request có thể đến theo thứ tự khác. Nếu các thao tác phụ thuộc lẫn nhau, kết quả có thể sai.

Nếu mỗi phần tử được xử lý độc lập và thao tác an toàn khi chạy đồng thời, parallel forEach có thể phù hợp. Nếu cần thứ tự encounter, có thể dùng forEachOrdered:

~~~java
numbers.parallelStream()
    .forEachOrdered(number -> processInOrder(number));
~~~

forEachOrdered bảo đảm hành động được thực hiện theo encounter order khi stream có thứ tự. Điều này có thể hạn chế khả năng song song và không tự biến các tác dụng phụ thành giao dịch nguyên tử. Nếu thao tác có thể thất bại giữa chừng, cần chính sách xử lý lỗi và phục hồi riêng.

### 4.2. Đồng bộ hóa không tự tạo ra tính thuần

Có thể bảo vệ một thao tác ghi bằng synchronized hoặc lock để tránh hai luồng sửa cùng trạng thái cùng lúc. Nhưng khóa chỉ giải quyết một phần vấn đề đồng thời:

- Kết quả vẫn có thể phụ thuộc thứ tự luồng giành khóa.
- Các tác dụng phụ vẫn xảy ra và vẫn cần được kiểm thử.
- Mức tranh chấp có thể làm mất lợi ích song song.
- Việc retry hoặc lỗi giữa chừng vẫn có thể tạo trạng thái không mong muốn.

Nếu có thể diễn đạt công việc thành phép biến đổi thuần rồi thu thập kết quả, thường dễ kiểm soát hơn việc dùng khóa quanh một biến mutable dùng chung.

## 5. Dùng collect thay cho việc tự quản lý collection dùng chung

Một nhu cầu phổ biến là lọc hoặc biến đổi phần tử rồi gom chúng vào danh sách, map hoặc nhóm. Stream cung cấp Collector để quản lý quá trình tích lũy và kết hợp kết quả.

### 5.1. Tạo danh sách kết quả

Không nên tự tạo ArrayList bên ngoài rồi thêm phần tử từ forEach:

~~~java
List<Integer> output = new ArrayList<>();

numbers.parallelStream()
    .forEach(number -> output.add(number * 2));
~~~

ArrayList không an toàn khi nhiều luồng cùng thêm phần tử. Hãy dùng collect:

~~~java
List<Integer> output = numbers.parallelStream()
    .map(number -> number * 2)
    .collect(Collectors.toList());
~~~

Collector cung cấp cơ chế tạo container, tích lũy từng phần và kết hợp các container cục bộ. Stream framework điều phối việc này theo hợp đồng của collector, giúp tránh một collection mutable duy nhất bị nhiều luồng cập nhật tùy tiện.

Từ Java 16, Stream.toList() cũng có thể dùng để thu kết quả:

~~~java
List<Integer> output = numbers.stream()
    .map(number -> number * 2)
    .toList();
~~~

Danh sách do Stream.toList() trả về không thể sửa đổi. Nếu cần danh sách mutable, có thể dùng Collectors.toCollection(ArrayList::new). Không nên giả định Collectors.toList() luôn trả về một loại danh sách cụ thể hoặc luôn có thể sửa đổi; hợp đồng của collector không cam kết các chi tiết đó.

### 5.2. Nhóm dữ liệu bằng groupingBy

Ví dụ nhóm đơn hàng theo trạng thái:

~~~java
Map<OrderStatus, List<Order>> ordersByStatus =
    orders.stream()
        .collect(Collectors.groupingBy(Order::status));
~~~

Collector quản lý map và các danh sách nhóm. Người viết mô tả khóa nhóm bằng Order::status, còn collector tổ chức việc tích lũy.

Nếu muốn đếm số đơn theo trạng thái:

~~~java
Map<OrderStatus, Long> countByStatus =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::status,
            Collectors.counting()
        ));
~~~

Không cần tạo map mutable dùng chung rồi cập nhật trong forEach. Cách khai báo bằng collector giúp ý định nhóm và phép tổng hợp nằm ngay trong pipeline.

### 5.3. Tạo map và xử lý khóa trùng rõ ràng

~~~java
Map<Long, Order> orderById = orders.stream()
    .collect(Collectors.toMap(
        Order::id,
        Function.identity()
    ));
~~~

Nếu có hai đơn cùng id, collector sẽ báo lỗi thay vì tự chọn một bản ghi. Đây là hành vi hữu ích khi id được kỳ vọng duy nhất.

Nếu nghiệp vụ cho phép trùng và có quy tắc chọn bản ghi, hãy khai báo merger:

~~~java
Map<Long, Order> latestOrderById = orders.stream()
    .collect(Collectors.toMap(
        Order::id,
        Function.identity(),
        (first, second) ->
            first.updatedAt().isAfter(second.updatedAt())
                ? first
                : second
    ));
~~~

Ví dụ giả định updatedAt luôn có giá trị và quy tắc chọn bản ghi mới hơn đã được nghiệp vụ xác định. Nếu hai bản ghi có cùng thời điểm, cần quy tắc phá hòa ổn định; nếu không, kết quả có thể phụ thuộc cách kết hợp các phần kết quả khi chạy song song.

Hàm merger được dùng trong quá trình tích lũy và kết hợp. Với parallel stream, nó nên có tính kết hợp (associative) để cách phân chia công việc không làm thay đổi kết quả cuối. Một quy tắc chọn bản ghi dựa vào thứ tự gặp đầu tiên hoặc cuối cùng có thể cần stream có encounter order và collector phù hợp; không nên mặc định mọi merger đều an toàn khi song song.

## 6. reduce và collect giải quyết hai loại tích lũy khác nhau

reduce phù hợp với việc kết hợp các giá trị thành một kết quả duy nhất. collect phù hợp với việc tích lũy vào một container mutable, có supplier, accumulator và combiner.

### 6.1. reduce với phép kết hợp có tính kết hợp

Ví dụ tính tổng số nguyên:

~~~java
int total = numbers.stream()
    .reduce(0, Integer::sum);
~~~

Phép cộng số nguyên trong miền không tràn có tính kết hợp và 0 là phần tử đơn vị. Các phần tử có thể được chia thành nhóm, tính tổng riêng rồi kết hợp các tổng đó.

Với parallel stream, accumulator cần thỏa điều kiện kết hợp và identity đúng. Nếu phép toán không kết hợp, việc chia nhóm có thể làm thay đổi kết quả. Ví dụ, số thực dấu phẩy động có sai số làm tròn, nên (a + b) + c có thể khác a + (b + c) ở mức bit. Vì vậy, tổng số thực song song có thể khác đôi chút so với tuần tự dù cùng biểu thức.

### 6.2. Không dùng reduce để sửa một container mutable dùng chung

Một cách viết sai thường gặp:

~~~java
List<Integer> result = numbers.parallelStream()
    .reduce(
        new ArrayList<>(),
        (list, number) -> {
            list.add(number * 2);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

reduce được thiết kế cho phép kết hợp giá trị theo hợp đồng identity/associativity. Dùng cùng một identity mutable và sửa nó trong accumulator có thể khiến nhiều nhánh xử lý dùng chung đối tượng, làm hỏng tính đúng đắn khi chạy song song.

Hãy dùng collect để container được tạo riêng theo cơ chế của collector:

~~~java
List<Integer> result = numbers.parallelStream()
    .map(number -> number * 2)
    .collect(Collectors.toCollection(ArrayList::new));
~~~

Collector mô tả cách tạo container, thêm phần tử và kết hợp container. Đây là cơ chế phù hợp cho mutable reduction.

### 6.3. Collector tùy chỉnh cần có hợp đồng nhất quán

Một Collector có bốn phần cốt lõi:

- **Supplier:** tạo container tích lũy mới.
- **Accumulator:** thêm một phần tử vào container.
- **Combiner:** kết hợp hai container độc lập.
- **Finisher:** chuyển container trung gian thành kết quả cuối, nếu cần.

Ví dụ dùng API collector để thu thập tổng và số lượng:

~~~java
record Summary(long count, long total) {}

Collector<Integer, long[], Summary> summaryCollector =
    Collector.of(
        () -> new long[2],
        (state, value) -> {
            state[0]++;
            state[1] += value;
        },
        (left, right) -> {
            left[0] += right[0];
            left[1] += right[1];
            return left;
        },
        state -> new Summary(state[0], state[1])
    );

Summary summary = numbers.parallelStream()
    .collect(summaryCollector);
~~~

Mỗi container được tạo từ supplier và có thể được tích lũy riêng. Combiner cộng các phần kết quả. Ví dụ minh họa cấu trúc collector; trong ứng dụng thực tế, cần chọn kiểu số đủ miền giá trị và kiểm tra tràn nếu tổng có thể lớn.

Không tự khai báo đặc tính CONCURRENT hoặc UNORDERED nếu collector không thực sự đáp ứng điều kiện tương ứng. Đặc tính collector là lời cam kết với framework về cách tích lũy và thứ tự, không phải cờ bật hiệu năng tùy ý.

## 7. Parallel stream và các nguồn dữ liệu có thể thay đổi

Parallel stream chia công việc thành nhiều phần. Việc này hiệu quả khi phép toán độc lập, chi phí tính toán đủ lớn và nguồn dữ liệu có thể chia tốt. Nó cũng làm các giả định về trạng thái dùng chung và thứ tự dễ bị lộ hơn.

### 7.1. Nguồn phải ổn định trong lúc pipeline chạy

Với một ArrayList thông thường, không sửa cấu trúc danh sách trong khi stream đang xử lý. Nếu cần pipeline đọc một snapshot, có thể tạo bản sao trước:

~~~java
List<Order> snapshot = List.copyOf(orders);

List<OrderView> views = snapshot.parallelStream()
    .map(OrderView::from)
    .toList();
~~~

List.copyOf tạo danh sách không thể sửa cấu trúc qua tham chiếu snapshot. Tuy nhiên, các đối tượng Order bên trong vẫn có thể mutable. Nếu luồng khác sửa các Order trong lúc pipeline đọc, snapshot nông chưa đủ để cô lập dữ liệu; cần dùng đối tượng bất biến, snapshot sâu hoặc cơ chế đồng bộ thích hợp.

### 7.2. Concurrent collection không đồng nghĩa với snapshot nhất quán

Một số collection như ConcurrentHashMap được thiết kế để cho phép truy cập đồng thời. Stream lấy từ các nguồn này có thể có đặc tính weakly consistent: việc duyệt có thể phản ánh một số cập nhật đồng thời theo hợp đồng của collection, nhưng không nhất thiết là ảnh chụp toàn bộ trạng thái tại một thời điểm duy nhất.

Nếu nghiệp vụ cần một snapshot nhất quán, hãy tạo snapshot theo cơ chế đồng bộ hoặc transaction của nguồn dữ liệu. Chỉ dùng concurrent collection không tự bảo đảm mọi phần tử được nhìn thấy như cùng một phiên bản dữ liệu.

### 7.3. Tránh side effect phụ thuộc thứ tự hoàn thành

Trong parallel stream, phần tử được xử lý có thể hoàn thành theo thứ tự khác encounter order. Nếu mỗi phần tử cập nhật cùng một đối tượng, gửi request theo chuỗi phụ thuộc hoặc ghi vào file theo thứ tự, cần xác định rõ thứ tự có phải một phần của kết quả không.

Nếu cần xử lý tuần tự, stream tuần tự thường đơn giản và dễ dự đoán hơn. Nếu cần thứ tự khi thực hiện terminal action, forEachOrdered có thể đáp ứng encounter order nhưng vẫn có chi phí điều phối. Nếu các thao tác độc lập và có thể chạy đồng thời, hãy bảo đảm mỗi thao tác an toàn khi thực hiện song song và không phụ thuộc thứ tự.

## 8. Cách thiết kế pipeline không can thiệp và ít trạng thái

Một pipeline tốt thường có cấu trúc: đọc nguồn ổn định, biến đổi bằng hàm thuần, thu thập kết quả bằng collector, rồi thực hiện tác dụng phụ ở ranh giới được xác định rõ nếu nghiệp vụ cần.

Ví dụ, thay vì sửa từng đơn hàng để tính giá trị sau thuế:

~~~java
orders.parallelStream()
    .forEach(order ->
        order.setTotal(order.subtotal() * taxRate)
    );
~~~

có thể tạo kết quả tính toán riêng:

~~~java
BigDecimal rateForThisRun = taxRate;

List<OrderTotal> totals = orders.parallelStream()
    .map(order -> new OrderTotal(
        order.id(),
        order.subtotal().multiply(rateForThisRun)
    ))
    .toList();
~~~

Ở đây, rateForThisRun được chụp trước pipeline; mỗi lần map tạo một giá trị kết quả riêng. Giả định Order không bị thay đổi đồng thời trong lúc đọc vẫn cần được bảo đảm. Nếu muốn lưu totals trở lại cơ sở dữ liệu, hãy dùng một bước ghi tách biệt với transaction và chính sách lỗi phù hợp.

Có thể dùng các mẫu sau:

| Nhu cầu | Mẫu nên dùng | Điều cần bảo đảm |
|---|---|---|
| Lọc phần tử | filter với Predicate thuần | Predicate không sửa nguồn hoặc trạng thái dùng chung |
| Biến đổi phần tử | map tạo giá trị mới | Không sửa đối tượng đang được chia sẻ ngoài pipeline |
| Loại trùng | distinct hoặc map theo khóa với merger rõ ràng | Quy tắc bằng nhau/khóa và xử lý xung đột phải rõ |
| Gom vào danh sách | collect hoặc toList | Chọn loại kết quả và khả năng sửa đổi phù hợp |
| Nhóm hoặc đếm | groupingBy, counting, summing | Collector và phép gộp phải phù hợp với song song |
| Tính một giá trị | reduce với identity và phép kết hợp đúng | Phép toán có tính kết hợp; identity hợp lệ |
| Ghi dữ liệu hoặc gọi dịch vụ | Bước điều phối rõ ràng hoặc terminal action có chủ đích | Xác định thứ tự, lỗi, retry, idempotency và đồng bộ |

## 9. Kiểm thử non-interference và statelessness

Một pipeline chạy đúng trên một bộ dữ liệu nhỏ không chứng minh rằng nó an toàn khi chạy song song hoặc khi nguồn dữ liệu thay đổi. Cần kiểm tra các đặc tính liên quan.

### 9.1. Kiểm tra nguồn không bị thay đổi

Chụp lại cấu trúc nguồn trước khi chạy và so sánh sau pipeline. Nếu các phần tử mutable, chỉ so sánh kích thước hoặc danh sách tham chiếu là chưa đủ; cần kiểm tra cả các trường có thể bị sửa.

### 9.2. Kiểm tra hàm không phụ thuộc trạng thái thay đổi

Với cùng một đầu vào, gọi hàm trong những lần độc lập và kiểm tra kết quả. Tìm các tham chiếu đến biến mutable, biến instance, cache, đồng hồ hệ thống, số ngẫu nhiên hoặc dịch vụ bên ngoài. Những phụ thuộc này có thể làm pipeline không còn stateless hoặc deterministic.

### 9.3. So sánh tuần tự và song song khi cả hai đều được hỗ trợ

~~~java
List<Result> sequential = source.stream()
    .map(this::transform)
    .toList();

List<Result> parallel = source.parallelStream()
    .map(this::transform)
    .toList();

assertEquals(sequential, parallel);
~~~

So sánh này có ý nghĩa khi transform thuần, nguồn ổn định, encounter order và hợp đồng kết quả được xác định. Nếu kết quả là tập không thứ tự, cần chuẩn hóa hoặc so sánh theo ngữ nghĩa tập thay vì mặc định thứ tự danh sách phải giống nhau.

Đừng chỉ chạy một lần. Với logic đồng thời, nên lặp lại kiểm thử với dữ liệu đủ lớn và trường hợp biên, nhưng vẫn nhớ rằng kiểm thử không thể chứng minh mọi lịch chạy đều an toàn. Thiết kế không dùng trạng thái chia sẻ mutable là cách giảm rủi ro ngay từ đầu.

### 9.4. Kiểm tra collector và phép reduction

Với collector tùy chỉnh hoặc reduce, hãy kiểm tra:

- Kết quả khi chạy tuần tự và song song có tương đương theo hợp đồng không?
- Supplier có tạo container mới cho mỗi phần tích lũy cần thiết không?
- Combiner có kết hợp đúng hai kết quả độc lập không?
- Phép toán có tính kết hợp và identity có hợp lệ không?
- Có trường hợp khóa trùng, dữ liệu rỗng hoặc giá trị biên không?
- Có tác dụng phụ bị thực hiện nhiều lần hoặc theo thứ tự khác không?

## 10. Những lỗi thường gặp

- **Sửa collection nguồn trong filter hoặc map:** vi phạm non-interference, có thể gây lỗi duyệt hoặc kết quả không được bảo đảm.
- **Dùng biến mutable trong lambda:** làm kết quả phụ thuộc vào lịch gọi hàm và trạng thái thay đổi.
- **Dùng HashSet hoặc ArrayList dùng chung trong parallel stream:** cấu trúc không an toàn cho cập nhật đồng thời.
- **Cho rằng AtomicInteger làm pipeline stateless:** thao tác tăng an toàn hơn nhưng side effect vẫn còn.
- **Dùng peek cho audit hoặc nghiệp vụ:** đánh giá lười và short-circuit có thể khiến hành động không chạy trên mọi phần tử.
- **Dùng reduce để tích lũy vào collection mutable:** vi phạm kỳ vọng về identity và cách kết hợp, nhất là khi song song.
- **Giả định forEach giữ thứ tự:** parallel forEach không bảo đảm encounter order.
- **Cho rằng snapshot nông làm đối tượng bất biến:** các phần tử vẫn có thể bị sửa từ nơi khác.
- **Gắn CONCURRENT hoặc UNORDERED tùy tiện cho Collector:** khai báo đặc tính sai có thể khiến framework kết hợp dữ liệu theo cách không phù hợp.
- **Chuyển sang parallel chỉ vì dữ liệu lớn:** chi phí chia việc, đồng bộ, nguồn khó chia hoặc side effect có thể làm hiệu năng kém hơn.

## 11. Nguyên tắc ghi nhớ

Non-interference bảo vệ nguồn dữ liệu khỏi bị sửa trong lúc pipeline đang xử lý. Statelessness bảo đảm kết quả của hàm không phụ thuộc vào trạng thái thay đổi giữa các lần gọi. Tránh trạng thái mutable dùng chung giúp cả stream tuần tự và song song dễ suy luận hơn.

Hãy viết filter và map như các phép biến đổi trên giá trị đầu vào, dùng distinct và collector cho các nhu cầu loại trùng hoặc tích lũy, dùng reduce cho phép kết hợp có identity và tính kết hợp phù hợp. Nếu cần tác dụng phụ, hãy đặt nó ở bước có chủ đích và xác định rõ thứ tự, lỗi, retry và tính lặp an toàn. Khi dùng parallel stream, kiểm tra cả đặc tính của nguồn, đối tượng phần tử, collector và mọi trạng thái bên ngoài.

**Pipeline càng ít can thiệp nguồn và ít phụ thuộc trạng thái dùng chung, engine càng có nhiều tự do để đánh giá, chia việc và kết hợp kết quả mà vẫn giữ đúng ý nghĩa chương trình.**
