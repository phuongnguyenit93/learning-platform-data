# Chỉ đưa các thuộc tính cần thiết qua từng công đoạn

## 1. Tại sao một pipeline đúng kết quả vẫn có thể không an toàn?

Trong module **DATA_PROCESSING**, một pipeline thường thực hiện **chuẩn hóa → lọc → biến đổi → join → gom nhóm → tổng hợp**, kết hợp Java Collections và Stream API. Dữ liệu đầu vào có thể chứa tên khách hàng, email, số điện thoại, địa chỉ giao hàng, mã tài khoản và thông tin giao dịch. Tuy nhiên, báo cáo cuối chỉ cần **số đơn và tổng doanh thu theo khu vực**.

Nếu chuyển nguyên đối tượng `CustomerOrder` qua mọi bước, các công đoạn không cần email hoặc địa chỉ vẫn có thể:

- Ghi chúng ra log khi xảy ra exception.
- Giữ chúng trong queue, cache, checkpoint hoặc file tạm.
- Chuyển chúng qua mạng trong phép join, shuffle hoặc repartition.
- Vô tình serialize toàn bộ object vào topic, API response hay kho báo cáo.
- Mở rộng phạm vi những thành phần và nhân sự có quyền tiếp xúc với dữ liệu nhạy cảm.

**Nguyên tắc cốt lõi:** *mỗi công đoạn chỉ nhận, giữ và xuất những thuộc tính cần thiết cho nhiệm vụ đã xác định*. Nguyên tắc này thường được gọi là **data minimization** (tối thiểu hóa dữ liệu), **field-level projection** (chiếu/chọn cột) và **least privilege** ở cấp quyền truy cập. Nó không thay thế mã hóa, phân quyền hoặc kiểm soát lưu giữ dữ liệu, nhưng làm giảm phạm vi hậu quả nếu một thành phần gặp lỗi hoặc bị lộ.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định trường nào thực sự cần ở từng bước chuẩn hóa, lọc, join, deduplicate và tổng hợp.
2. Thiết kế DTO hoặc schema riêng cho mỗi ranh giới thay vì truyền nguyên bản ghi nhiều trường.
3. Dùng Java Stream API để **chiếu dữ liệu sớm** và loại bỏ trường không cần thiết trước khi nhóm, lưu state hoặc công bố kết quả.
4. Phân biệt **ẩn trường trong giao diện**, **bỏ trường khỏi dữ liệu**, **mã hóa**, **tokenization** và **pseudonymization**.
5. Kiểm thử việc không lộ thuộc tính vào log, cache, topic, dữ liệu trung gian, lineage và output.
6. Áp dụng nguyên tắc này trong pipeline **batch, streaming và phân tán** mà vẫn bảo toàn tính đúng đắn.

## 2. Những thuật ngữ cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Data minimization** | Chỉ thu thập và xử lý dữ liệu cần cho mục đích cụ thể | Báo cáo doanh thu chỉ dùng khu vực và tiền |
| **Projection** | Chọn các trường của bản ghi để đưa sang bước tiếp theo | `OrderRaw → RegionAmount` |
| **Least privilege** | Một vai trò/dịch vụ chỉ được truy cập tài nguyên và trường dữ liệu cần cho nhiệm vụ | Job tổng hợp không được đọc địa chỉ giao hàng |
| **Schema allowlist** | Chỉ những tên trường cho phép mới được serialize/công bố | API báo cáo chỉ có `region`, `count`, `totalVnd` |
| **Pseudonymization** | Thay định danh trực tiếp bằng giá trị thay thế vẫn có thể liên kết trong điều kiện nhất định | Token khách hàng dùng cho join |
| **Anonymization** | Giảm khả năng nhận diện một cá nhân theo yêu cầu và bối cảnh cụ thể | Báo cáo tổng hợp đủ thô, có đánh giá nguy cơ tái nhận diện |
| **Encryption** | Bảo vệ tính bí mật của dữ liệu bằng khóa mã hóa | Mã hóa file lưu trữ và kết nối mạng |
| **Retention** | Quy định giữ dữ liệu bao lâu, khi nào xóa | Bản ghi thô giữ theo chính sách; báo cáo tổng hợp giữ riêng |

**Không nhầm lẫn:** đặt `email = null` trước khi trả API chỉ xử lý **một bản sao của dữ liệu**; bản ghi đầy đủ vẫn có thể tồn tại trong heap, queue và log ở những bước trước. Tương tự, mã hóa dữ liệu không có nghĩa công đoạn không cần dữ liệu đó được quyền đọc nó.

Một dữ liệu được **băm (hash)** hoặc thay bằng token vẫn có thể là dữ liệu liên quan tới cá nhân nếu còn có thể liên kết hoặc nhận diện gián tiếp. Không được tự kết luận rằng chỉ cần `SHA-256(email)` là dữ liệu đã ẩn danh: email có miền giá trị dễ đoán, có thể bị thử lại theo từ điển. Nếu thật sự cần định danh ổn định để đối sánh, phải thiết kế tokenization hoặc HMAC với khóa được quản lý an toàn, phạm vi sử dụng và thời gian lưu giữ phù hợp.

## 3. Bắt đầu từ câu hỏi: công đoạn này cần biết điều gì?

Giả sử đầu vào là các sự kiện đơn hàng gồm:

```text
orderId, customerId, customerName, email, phone,
shippingAddress, region, productId, amountVnd,
paymentStatus, createdAt, sourceSystem
```

Nhiệm vụ: tạo báo cáo **số đơn và tổng tiền đã thanh toán theo khu vực**, không công bố thông tin khách hàng.

| Công đoạn | Thuộc tính tối thiểu cho ví dụ | Thuộc tính không cần chuyển tiếp |
| --- | --- | --- |
| Nhận dữ liệu và xác thực schema | Trường cần kiểm tra theo hợp đồng nguồn; có thể phải đọc bản ghi gốc trong vùng được bảo vệ | Không gửi nguyên bản ghi sang log hoặc hệ giám sát |
| Chuẩn hóa vùng, tiền, trạng thái | `orderId`, `region`, `amountVnd`, `paymentStatus` | Tên, email, điện thoại, địa chỉ, trường sản phẩm nếu báo cáo không dùng |
| Khử trùng theo đơn hàng | `orderId` và các trường cần giải quyết xung đột bản ghi | Thông tin liên hệ, địa chỉ; chỉ giữ ID tới khi khử trùng xong |
| Lọc đơn đã thanh toán | `paymentStatus`, khu vực và số tiền | ID đơn hàng sau khi đã hoàn tất deduplicate |
| Gom nhóm và cộng tổng | `region`, `amountVnd` | ID đơn, ID khách, trạng thái thanh toán và mọi trường khác |
| Công bố kết quả | `region`, `count`, `totalVnd` | Dữ liệu từng đơn, thông tin khách hàng, bản ghi lỗi gốc |

Bảng này là **thiết kế cho mục tiêu báo cáo đã nêu**, không phải cấu trúc bắt buộc với mọi nghiệp vụ. Nếu cần lọc theo `createdAt`, hãy giữ timestamp tới sau bước gán cửa sổ. Nếu phải join với danh mục sản phẩm, giữ `productId` tới đúng phép join rồi loại bỏ khi không còn cần.

Một số trường không phải định danh trực tiếp vẫn có thể nhạy cảm khi kết hợp với nhau. Chẳng hạn **khu vực rất nhỏ + thời gian chính xác + một giao dịch hiếm** có thể giúp suy đoán cá nhân. “Chỉ còn ba trường” chưa đủ để khẳng định đầu ra an toàn cho công bố công khai.

## 4. Thiết kế ranh giới dữ liệu bằng schema và DTO

Thay vì có **một đối tượng lớn dùng xuyên suốt**, hãy định nghĩa các kiểu đầu vào/đầu ra riêng cho từng giai đoạn:

```mermaid
flowchart LR
    A["RawOrder<br/>PII + thông tin đơn"] --> B["Validation / projection<br/>vùng tin cậy hạn chế"]
    B --> C["ProcessingOrder<br/>orderId, region, amount, status"]
    C --> D["Deduplicate theo orderId"]
    D --> E["PaidRegionAmount<br/>region, amount"]
    E --> F["Group + aggregate"]
    F --> G["RegionSummary<br/>region, count, total"]
    G --> H["Output schema allowlist"]
    B -. "Lỗi kiểm tra" .-> I["Quarantine hạn chế truy cập"]
```

**Lưu ý về ranh giới tin cậy:** phép projection không bảo vệ dữ liệu thô **trước khi** projection diễn ra. Thành phần nhận dữ liệu gốc vẫn cần quyền truy cập, mã hóa, kiểm soát log, bộ nhớ và cơ chế xử lý lỗi phù hợp. Mục tiêu là **ngăn dữ liệu không cần thiết tiếp tục lan sang các thành phần sau**.

### Vì sao DTO cho từng stage có lợi?

- **Rõ hợp đồng:** một kiểu `RegionAmount` không có trường `email`, nên code sử dụng nó không thể vô tình đọc email bằng getter.
- **Kiểm tra lúc biên dịch:** thay đổi trường buộc các nơi sử dụng hợp đồng phải được xem xét.
- **Giảm bề mặt serialization:** thư viện JSON/Avro/Protobuf chỉ nhìn thấy trường được định nghĩa trong DTO/schema đầu ra.
- **Dễ kiểm chứng:** test có thể khẳng định danh sách trường của output schema thay vì cố gắng dò trường bí mật trong object lớn.
- **Giảm dữ liệu trung gian:** giữ những phần cần thiết cho collector, state store hoặc queue có thể giảm heap, kích thước network payload và chi phí I/O.

**Nhưng không nên coi kiểu dữ liệu là cơ chế phân quyền tuyệt đối.** Code vẫn có thể truy cập các biến khác, nguồn thô vẫn tồn tại trước bước biến đổi và một DTO có thể bị serialize sai cấu hình. Duy trì kiểm soát truy cập và kiểm thử đầu ra ở từng ranh giới.

## 5. Ví dụ Java 11: giảm thuộc tính theo từng công đoạn

Chương trình sau là ví dụ **Java 11+** tự chứa, dùng Java Collections và Stream API. Mục tiêu báo cáo chỉ là đếm đơn đã thanh toán và cộng số tiền theo khu vực. Dữ liệu `email` và `shippingAddress` xuất hiện **chỉ trong `RawOrder`**; không được đưa vào các DTO xử lý tiếp theo.

```java
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class MinimizeFieldsDemo {
    // Chỉ công đoạn nhận và kiểm tra dữ liệu nguồn được dùng kiểu này.
    static final class RawOrder {
        final String orderId;
        final String customerEmail;
        final String shippingAddress;
        final String region;
        final String paymentStatus;
        final long amountVnd;

        RawOrder(String orderId, String customerEmail,
                 String shippingAddress, String region,
                 String paymentStatus, long amountVnd) {
            this.orderId = orderId;
            this.customerEmail = customerEmail;
            this.shippingAddress = shippingAddress;
            this.region = region;
            this.paymentStatus = paymentStatus;
            this.amountVnd = amountVnd;
        }
    }

    // Giữ orderId đúng tới công đoạn khử trùng.
    static final class ProcessingOrder {
        final String orderId;
        final String region;
        final String status;
        final long amountVnd;

        ProcessingOrder(String orderId, String region,
                        String status, long amountVnd) {
            this.orderId = orderId;
            this.region = region;
            this.status = status;
            this.amountVnd = amountVnd;
        }
    }

    // Không còn định danh đơn hàng hay trạng thái thanh toán.
    static final class RegionAmount {
        final String region;
        final long amountVnd;

        RegionAmount(String region, long amountVnd) {
            this.region = region;
            this.amountVnd = amountVnd;
        }
    }

    // Kiểu đầu ra chỉ có các thuộc tính báo cáo.
    static final class RegionSummary {
        final long count;
        final long totalVnd;

        RegionSummary(long count, long totalVnd) {
            this.count = count;
            this.totalVnd = totalVnd;
        }

        @Override
        public String toString() {
            return "count=" + count + ", totalVnd=" + totalVnd;
        }
    }

    // Bộ tích lũy nội bộ, không chứa dữ liệu từng khách/đơn.
    static final class MutableSummary {
        long count;
        long totalVnd;

        void add(long amount) {
            count = Math.addExact(count, 1L);
            totalVnd = Math.addExact(totalVnd, amount);
        }

        MutableSummary merge(MutableSummary other) {
            count = Math.addExact(count, other.count);
            totalVnd = Math.addExact(totalVnd, other.totalVnd);
            return this;
        }
    }

    static ProcessingOrder validateAndProject(RawOrder raw) {
        // Không đưa raw hoặc giá trị email/địa chỉ vào thông báo lỗi.
        if (raw == null || raw.orderId == null
                || raw.orderId.trim().isEmpty()
                || raw.region == null || raw.region.trim().isEmpty()
                || raw.paymentStatus == null || raw.amountVnd < 0) {
            throw new IllegalArgumentException(
                    "Order không đạt hợp đồng dữ liệu");
        }

        String status = raw.paymentStatus.trim()
                .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID")
                && !status.equals("PENDING")
                && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException(
                    "Payment status không hợp lệ");
        }

        return new ProcessingOrder(
                raw.orderId.trim(),
                raw.region.trim().toUpperCase(Locale.ROOT),
                status,
                raw.amountVnd);
    }

    static Map<String, RegionSummary> summarize(List<RawOrder> raw) {
        // Bước 1: cắt bỏ email và địa chỉ trước khi tạo dữ liệu trung gian.
        List<ProcessingOrder> validated = raw.stream()
                .map(MinimizeFieldsDemo::validateAndProject)
                .collect(Collectors.toList());

        // Bước 2: khử trùng bằng ID, sau đó không cần mang ID đi nữa.
        Map<String, ProcessingOrder> uniqueByOrderId =
                validated.stream().collect(Collectors.toMap(
                        o -> o.orderId,
                        Function.identity(),
                        (left, right) -> {
                            throw new IllegalArgumentException(
                                    "Phát hiện mã đơn trùng");
                        },
                        LinkedHashMap::new));

        // Bước 3: lọc và chỉ chuyển hai trường cần cho tổng hợp.
        List<RegionAmount> paid = uniqueByOrderId.values().stream()
                .filter(o -> o.status.equals("PAID"))
                .map(o -> new RegionAmount(o.region, o.amountVnd))
                .collect(Collectors.toList());

        // Bước 4: gom nhóm, không giữ List<RawOrder> theo khu vực.
        Map<String, MutableSummary> grouped = paid.stream()
                .collect(Collectors.groupingBy(
                        o -> o.region,
                        TreeMap::new,
                        Collector.of(
                                MutableSummary::new,
                                (acc, o) -> acc.add(o.amountVnd),
                                MutableSummary::merge)));

        // Bước 5: tạo bản kết quả nhỏ chỉ chứa count và sum.
        Map<String, RegionSummary> result = new TreeMap<>();
        grouped.forEach((region, stats) -> result.put(
                region, new RegionSummary(stats.count, stats.totalVnd)));
        return result;
    }

    public static void main(String[] args) {
        List<RawOrder> raw = Arrays.asList(
                new RawOrder("O101", "a@example.invalid",
                        "Địa chỉ mẫu A", " hn ", "PAID", 120_000),
                new RawOrder("O102", "b@example.invalid",
                        "Địa chỉ mẫu B", "HCM", "PAID", 80_000),
                new RawOrder("O103", "c@example.invalid",
                        "Địa chỉ mẫu C", "HN", "PAID", 30_000),
                new RawOrder("O104", "d@example.invalid",
                        "Địa chỉ mẫu D", "DN", "PENDING", 45_000),
                new RawOrder("O105", "e@example.invalid",
                        "Địa chỉ mẫu E", "HCM", "CANCELLED", 50_000)
        );

        Map<String, RegionSummary> report = summarize(raw);
        report.forEach((region, stats) ->
                System.out.println(region + ": " + stats));
        // HCM: count=1, totalVnd=80000
        // HN: count=2, totalVnd=150000
    }
}
```

### Giải thích điểm cắt dữ liệu

1. `validateAndProject` loại `customerEmail` và `shippingAddress` **khỏi kiểu dữ liệu chuyển tiếp**. Bước xử lý tiếp không nhận đối tượng `RawOrder`.
2. `ProcessingOrder` còn `orderId` **vì khử trùng theo mã đơn cần nó**. Nếu xóa quá sớm, pipeline không thể phát hiện hai bản ghi cùng ID hoặc giải quyết cập nhật.
3. Sau `uniqueByOrderId`, `RegionAmount` chỉ giữ `region` và `amountVnd`. Bộ tổng hợp không thể đọc ID đơn từ DTO này.
4. `MutableSummary` chỉ chứa bộ đếm và tổng, thay vì giữ cả danh sách đơn hàng trong mỗi nhóm. Bước tạo `RegionSummary` xác định hợp đồng đầu ra.
5. Kết quả trên console không chứa email, địa chỉ hay mã đơn. Ví dụ không ghi log những đối tượng dữ liệu gốc, kể cả khi kiểm tra không hợp lệ.

**Giới hạn được nêu rõ:** các biến `raw`, `validated` và `uniqueByOrderId` vẫn có thể còn tồn tại trong heap trong lúc chạy. Projection **giảm việc lan truyền dữ liệu** nhưng không bảo đảm xóa sạch ký tự nhạy cảm khỏi bộ nhớ ngay lập tức. Java GC không cung cấp hợp đồng xóa an toàn các `String` sau khi không còn tham chiếu. Với dữ liệu bí mật có yêu cầu đặc biệt, phải áp dụng cơ chế quản lý vòng đời/bộ nhớ phù hợp và hạn chế tạo bản sao không cần thiết.

Để tập trung vào bảo mật cấp trường, ví dụ **từ chối toàn bộ batch** khi phát hiện dòng sai hoặc ID trùng. Hệ thống thực tế có thể chọn quarantine; khi đó vùng cách ly cần hạn chế quyền truy cập, mã hóa, thời hạn lưu giữ và chỉ cho phép nhân sự có trách nhiệm truy cập.

## 6. Projection trong Java Stream: đặt càng sớm càng tốt, nhưng không quá sớm

Với dữ liệu đã được xác thực, một pipeline có thể chiếu trực tiếp thành giá trị nhỏ trước khi tổng hợp:

```java
Map<String, Long> paidTotalByRegion = validatedOrders.stream()
        .filter(o -> o.status.equals("PAID"))
        .map(o -> new RegionAmount(o.region, o.amountVnd))
        .collect(Collectors.groupingBy(
                a -> a.region,
                Collectors.reducing(
                        0L, a -> a.amountVnd, Math::addExact)));
```

Trong đoạn trên, `validatedOrders` là danh sách `ProcessingOrder` đã được tạo và khử trùng khi cần. Công đoạn nhóm chỉ thấy `RegionAmount`; `Collectors.reducing` cũng không giữ các trường còn lại.

### Vì sao phải chú ý thứ tự các phép toán?

Thứ tự **validate → deduplicate → filter → project → aggregate** có ý nghĩa:

- Nếu bỏ `orderId` trước deduplication, ta không còn đủ thông tin để kiểm soát bản ghi trùng.
- Nếu bỏ `paymentStatus` trước bước lọc, không thể biết bản ghi nào đã thanh toán.
- Nếu bỏ `createdAt` trước khi gán cửa sổ theo event time, không thể phân nhóm đúng theo thời gian nghiệp vụ.
- Nếu bỏ `productId` trước khi join vào danh mục sản phẩm, không thể bổ sung thông tin nhóm sản phẩm.

**Quy tắc:** loại một trường **ngay sau công đoạn cuối cùng còn cần nó**. Với trường nhạy cảm không được phép dùng trong mục đích đang xử lý, hãy loại ngay tại ranh giới nhận dữ liệu có kiểm soát, thay vì giữ “phòng khi sau này cần”.

### Cẩn trọng với lambda giữ tham chiếu dữ liệu gốc

Ngay cả khi kết quả cuối chỉ có hai trường, một callback có thể đóng trên đối tượng `RawOrder` hoặc một `Map<String,Object>` chứa toàn bộ bản ghi. Tương tự, thu thập `List<RawOrder>` theo nhóm rồi mới lấy tổng sẽ giữ toàn bộ đối tượng gốc trong bước tổng hợp. Ưu tiên chuyển qua **DTO nhỏ** và downstream collector chỉ giữ trạng thái cần thiết.

## 7. Join và enrichment: giữ khóa cần dùng, tránh sao chép mọi trường

Phép `join` thường là nơi dữ liệu nhạy cảm lan sang hệ thống khác vì kết quả ghép mang cả hai phía.

Giả sử báo cáo cần tổng doanh thu theo **loại sản phẩm**:

```text
orders:  orderId, productId, amountVnd, customerEmail, shippingAddress, ...
catalog: productId, category, productDescription, internalCost, supplierContact, ...
report:  category, orderCount, totalVnd
```

Để thực hiện đúng và giảm thuộc tính:

1. Tại nguồn đơn hàng, chiếu thành `(orderId nếu cần dedup, productId, amountVnd, trạng thái cần lọc)`.
2. Tại danh mục, chiếu thành `(productId, category)`; không chuyển `supplierContact` hoặc `internalCost` nếu chúng không tham gia phép tính.
3. Join theo `productId` trong môi trường được phép truy cập cả hai nguồn.
4. Ngay sau join, chiếu thành `(category, amountVnd)`.
5. Aggregate thành `(category, count, totalVnd)` để xuất báo cáo.

Ví dụ mô hình:

```mermaid
flowchart LR
    O["Orders: productId, amount"] --> J["Join productId"]
    C["Catalog: productId, category"] --> J
    J --> P["Projection: category, amount"]
    P --> A["Aggregate: category, count, total"]
    A --> S["Sink báo cáo"]
```

Không dùng phép kiểu `SELECT *` từ hai bảng rồi cắt bớt khi ghi báo cáo nếu có thể **chiếu ngay tại truy vấn nguồn**. Với database hoặc query engine hỗ trợ pushdown, chọn cột tại source giúp giảm dữ liệu đi qua network và bộ nhớ. Tuy nhiên quyền truy cập trường tại DB vẫn cần được hạn chế: projection do ứng dụng thực hiện không thay thế kiểm soát của hệ quản trị dữ liệu.

### Chú ý cardinality của join

Một phép join một-nhiều có thể nhân bản nhiều dòng, làm tăng cả **số bản sao dữ liệu nhạy cảm** lẫn tổng tiền nếu tính toán sai. Hãy xác định khóa duy nhất và quy tắc join trước khi xử lý. Việc giảm trường **không thay thế** kiểm chứng cardinality: `count`, `sum`, số `unmatched` và số khóa trùng cần được đối soát theo hợp đồng.

## 8. Bề mặt rò rỉ ngoài luồng xử lý chính

Data minimization phải được áp dụng ở **mọi nơi bản ghi có thể được nhân bản hoặc tồn tại lâu hơn dự kiến**, không chỉ ở `map()`.

| Ranh giới | Nguy cơ | Biện pháp thực hành |
| --- | --- | --- |
| **Log và exception** | Ghi nguyên request hoặc `RawOrder.toString()` có PII | Log mã lỗi, giai đoạn, số lượng; cấm xuất payload/secret; mask có kiểm soát khi thật cần |
| **Tracing/APM** | Span attributes chứa email, token, ID nhạy cảm | Allowlist trường telemetry, giới hạn cardinality, tắt capture payload nếu không cần |
| **Queue / message broker** | Serialize nguyên DTO đầu vào sang topic downstream | Schema riêng, projection trước publish, ACL topic, retention |
| **Cache / state store** | Lưu `RawOrder` thay vì key và aggregate nhỏ | Lưu trạng thái tối thiểu; TTL/cleanup phù hợp; phân quyền và mã hóa |
| **Checkpoint / snapshot** | Khôi phục trạng thái có thể chứa PII đã qua các bước khác | Kiểm soát schema state, nơi lưu, mã hóa, backup và thời hạn |
| **File tạm / spill** | Engine shuffle, external sort hoặc join ghi dữ liệu thô ra đĩa | Projection sớm, mã hóa storage, quản lý vòng đời và quyền đọc |
| **Dead-letter/quarantine** | Bản ghi hỏng mang đầy đủ thông tin khách hàng | Chỉ lưu tối thiểu phục vụ điều tra hoặc vùng hạn chế; xóa theo retention |
| **Analytics/report** | Nhóm ít người hoặc nhóm hiếm cho phép suy đoán cá nhân | Giảm độ chi tiết, ngưỡng số lượng, đánh giá nguy cơ tái nhận diện |
| **Data lineage** | Metadata truy vết lưu thẳng giá trị email, địa chỉ | Lưu tên trường, phiên bản schema, mã tham chiếu có kiểm soát thay vì payload |

**Không ghi lỗi theo cách sau:**

```java
// Không nên: dễ lộ email/địa chỉ nếu toString() thay đổi.
logger.error("Failed to process raw order: {}", rawOrder, exception);
```

**Nên ghi thông tin vận hành tối thiểu:**

```java
// Logger là thành phần của hạ tầng logging dự án.
// Không có raw payload, email hay địa chỉ trong thông điệp.
logger.warn("Validation failed: stage={}, reason={}, batch={}",
        "normalize-order", "INVALID_INPUT", batchReference);
```

Hai đoạn trên là ví dụ cách dùng API logger có placeholder (như SLF4J) trong ứng dụng đã cấu hình logger và `batchReference`; chúng không thuộc chương trình JDK thuần ở mục 5. **Batch reference** cũng phải được lựa chọn sao cho không trực tiếp chứa thông tin cá nhân. Nếu cần truy vết một bản ghi cụ thể, dùng định danh có quyền truy cập và vòng đời rõ ràng; tránh chuyển raw value vào hệ giám sát dùng chung.

## 9. Tokenization và bảo vệ định danh khi buộc phải giữ để join

Có tình huống cần đối sánh khách hàng qua nhiều nguồn. Nếu không thể dùng định danh nội bộ ít nhạy cảm và bắt buộc phải liên kết, có thể thiết kế **token ổn định có kiểm soát**.

| Lựa chọn | Khi nào xem xét | Giới hạn |
| --- | --- | --- |
| ID nội bộ không lộ trực tiếp thông tin | Đã có khóa do hệ thống cấp và được phân quyền phù hợp | Vẫn có thể liên kết hoạt động của một người; cần kiểm soát truy cập |
| Token ngẫu nhiên + bảng ánh xạ bảo vệ | Cần đối sánh mà không đưa định danh trực tiếp sang processor | Phải bảo vệ dịch vụ/bảng ánh xạ và chính sách thu hồi |
| HMAC với khóa bí mật quản lý an toàn | Cần đối sánh ổn định từ giá trị nguồn theo phạm vi xác định | Quản lý khóa, luân chuyển khóa, phân tách mục đích và nguy cơ linkability |
| Mã hóa | Cần khôi phục dữ liệu gốc bởi bên có quyền | Nếu bên xử lý có khóa giải mã thì dữ liệu vẫn có thể lộ |
| Hash không khóa của email/điện thoại | **Không nên coi là ẩn danh** | Giá trị đoán được có thể bị tấn công bằng từ điển |

Không dùng một token ổn định chung cho mọi miền dữ liệu nếu không có nhu cầu chính đáng: khả năng **liên kết xuyên hệ thống** có thể tạo thêm rủi ro riêng tư. Một hệ thống nên tách khóa/phạm vi token theo mục đích khi phù hợp và có cơ chế quản lý bí mật thay vì hardcode khóa trong source code.

**Ví dụ nghiệp vụ:** nếu nhóm doanh thu chỉ cần `region`, không tạo HMAC cho email làm gì; giải pháp an toàn nhất ở đây là **không đưa email tới bước tổng hợp**.

## 10. Batch, streaming và xử lý phân tán: dữ liệu đi qua đâu?

### Batch với Java Collections và Stream API

Với một batch hữu hạn, dữ liệu thường đi qua `List`, `Map` và các collector. Tránh:

- Dùng `groupingBy(Order::getRegion)` mặc định để tạo `Map<String,List<RawOrder>>` khi chỉ cần tổng doanh thu.
- Truyền nguyên DTO nhiều trường sang luồng ghi file hoặc báo cáo.
- Lưu một bản copy “để debug sau” mà không có mục đích và hạn lưu rõ ràng.
- Dùng `peek(System.out::println)` trên Stream đang chứa đối tượng nhạy cảm.

Ưu tiên `map` sang DTO nhỏ rồi `groupingBy(..., downstream)` như `counting`, `summingLong` hoặc collector tùy chỉnh. Với tiền, kiểm soát tràn số và kiểu số phù hợp để tránh sai lệch khi tổng hợp.

### Streaming có state và cửa sổ

Trong pipeline Kafka Streams/Flink/Spark Structured Streaming, một thuộc tính có thể tồn tại ở nhiều nơi hơn bản ghi ban đầu:

- **Input topic** và retention.
- **Repartition/changelog topic** hoặc đường shuffle tùy engine.
- **State store**, window state, checkpoint và backup.
- **Output topic/sink**, dead-letter queue và log.

Nếu phép group theo `region` chỉ cần `(region, amountVnd, eventTime)`, hãy projection trước khi dữ liệu đi vào các bước **repartition, keyBy/groupBy, window và state**, trừ các trường thật sự cần cho deduplication hoặc join. Sau khi xác định cửa sổ, có thể loại event ID/timestamp khỏi aggregate nếu chúng không còn phục vụ tính toán, khôi phục và kiểm chứng.

**Cẩn trọng:** với streaming phải nêu rõ cách xử lý sự kiện đến trễ, cập nhật/hủy, idempotency và chính sách lưu state. Đừng xóa `eventId` trước khi kiểm tra chống trùng nếu đầu ra cần tránh đếm trùng. **Giảm thuộc tính quá sớm có thể làm sai kết quả**, nên cần cân bằng theo hợp đồng dữ liệu và vòng đời từng trường.

### Xử lý phân tán

Trong Spark hoặc hệ thống nhiều node, dữ liệu có thể được serialize và truyền qua mạng trong `shuffle`, `join`, `groupBy`; dữ liệu lớn có thể spill xuống đĩa. Projection sớm:

1. Giảm kích thước mỗi bản ghi truyền đi.
2. Hạn chế trường nhạy cảm xuất hiện ở nhiều worker hơn mức cần thiết.
3. Có thể giảm CPU serialization, I/O, RAM và băng thông.

Tuy nhiên, **độ đúng và hiệu năng phải được đo**: một phép join cần khóa gì, có thể pushdown projection xuống source không, có caching hay không, và output có lộ trường qua đường khác không. Nếu đã phân tán dữ liệu thô cho mọi executor **trước** khi projection, ranh giới bảo vệ đầu tiên vẫn quá rộng.

## 11. Kiểm thử an toàn trường dữ liệu và đúng đắn nghiệp vụ

### 11.1. Test schema theo allowlist

Thiết kế kiểm thử cho từng điểm xuất dữ liệu:

| Điểm xuất | Trường cho phép | Trường cần cấm |
| --- | --- | --- |
| `ProcessingOrder` sau validate | `orderId,region,status,amountVnd` | `email,phone,address` |
| `RegionAmount` sau dedup và filter | `region,amountVnd` | `orderId,customerId,email,address,status` |
| `RegionSummary` đến sink | `region,count,totalVnd` | ID bản ghi, trường liên hệ, dữ liệu từng đơn |
| Metrics và tracing | Mã stage, loại lỗi, số bản ghi, latency | PII trong label/span, raw payload |

Tốt nhất kiểm tra **schema/serialization cuối cùng**, không chỉ trường có trong class: một framework có thể tự thêm metadata hoặc mở rộng nested object. Với API JSON, có thể parse output rồi so sánh tập tên trường với allowlist; với Kafka/Avro/Protobuf, so schema và payload được serialize. Nếu có sự thay đổi hợp đồng, review các trường mới trước khi phát hành.

### 11.2. Kiểm thử không rò rỉ bằng dữ liệu mồi

Trong môi trường test có thể đưa **giá trị giả dễ nhận diện**:

```text
email:   leak-check-9f6c@example.invalid
address: TEST-PRIVATE-ADDRESS-9F6C
```

Sau khi chạy pipeline, kiểm tra rằng các chuỗi mồi **không xuất hiện** trong output, message trung gian, log và các file test có thể truy cập, tại những nơi kiểm thử được. Không dùng PII thật làm dữ liệu mồi. Đừng kết luận an toàn tuyệt đối chỉ vì tìm chuỗi không thấy: dữ liệu có thể bị encode, mã hóa, đổi định dạng, cắt ngắn hoặc xuất sang nơi chưa được kiểm tra.

### 11.3. Kiểm thử tính đúng đắn khi loại trường

Giảm thuộc tính không được làm sai kết quả. Các bất biến có thể kiểm tra:

- **Bảo toàn số dòng hợp lệ:** trước/sau projection một-một, số bản ghi giữ nguyên trừ những bản ghi bị loại có chủ đích.
- **Đối chiếu tổng:** tổng tiền đã thanh toán theo vùng bằng tổng các đơn hợp lệ đã thanh toán sau dedup, không tính đơn pending/cancelled.
- **Không mất khóa cần thiết:** việc chuyển từ `RawOrder` sang `ProcessingOrder` vẫn giữ `orderId` cho bước dedup.
- **Không nhân bản khi join:** với catalog có khóa duy nhất, left join không nhân bản đơn; xác minh count/sum trước/sau đúng giả thiết.
- **Không lộ thông tin:** output không có email, address, orderId hoặc định danh khác ngoài allowlist đã phê duyệt.
- **Đúng khi chạy lại:** nếu pipeline có retry, replay hoặc checkpoint, không cộng trùng vào tổng do thiếu ID/idempotency.

### 11.4. Ví dụ kiểm tra chương trình ở mục 5

```java
// Đoạn này đặt trong cùng lớp hoặc test cùng package,
// dùng lại RawOrder, RegionSummary và summarize(...) ở mục 5.
Map<String, RegionSummary> report = summarize(Arrays.asList(
        new RawOrder("O1", "private-a@example.invalid",
                "TEST-SECRET-A", "HN", "PAID", 100),
        new RawOrder("O2", "private-b@example.invalid",
                "TEST-SECRET-B", "HN", "PAID", 50),
        new RawOrder("O3", "private-c@example.invalid",
                "TEST-SECRET-C", "DN", "PENDING", 999)
));

if (report.size() != 1
        || report.get("HN").count != 2L
        || report.get("HN").totalVnd != 150L) {
    throw new AssertionError("Tổng hợp sai");
}

String output = report.toString();
if (output.contains("private-a@example.invalid")
        || output.contains("TEST-SECRET-A")
        || output.contains("O1")) {
    throw new AssertionError("Output chứa trường cấm");
}
```

Đoạn kiểm tra cuối cùng chỉ minh họa phát hiện rò rỉ ở **chuỗi báo cáo**. Test thật phải inspect **payload sau serialization**, schema đầu ra, các topic/queue liên quan, log của các stage và quyền truy cập; kiểm tra chỉ ba chuỗi không thể thay thế rà soát toàn bộ dữ liệu.

## 12. Data lineage và audit: truy vết mà không lộ payload

Pipeline cần khả năng trả lời: *“Báo cáo này đến từ nguồn nào và được tạo qua những phép biến đổi nào?”* Nhưng metadata lineage không bắt buộc phải lưu nguyên bản ghi.

Một event truy vết an toàn hơn có thể mang:

```json
{
  "runId": "report-2026-11-29-01",
  "source": "orders-events",
  "sourceSchemaVersion": "orders-v4",
  "stage": "aggregate-by-region",
  "transformVersion": "revenue-v2",
  "fieldsConsumed": ["region", "amountVnd"],
  "fieldsProduced": ["region", "count", "totalVnd"],
  "acceptedRecords": 10000,
  "rejectedRecords": 12,
  "recordIds": "omitted",
  "rawPayload": "omitted"
}
```

Ví dụ trên là **mẫu cấu trúc metadata**, không phải log thực tế. Nên lưu tên schema, phiên bản phép biến đổi, nguồn, cửa sổ/partition và thống kê kiểm chứng; không lưu email hay địa chỉ vào trace. Nếu cần truy vết từng bản ghi, dùng tham chiếu có quyền truy cập tách biệt và retention phù hợp, thay vì để ID nhạy cảm xuất hiện trong dashboard công khai.

**Rủi ro của metric và lineage:** nhãn như `user_email` hoặc `order_id` tạo cardinality rất lớn, vừa tăng chi phí vận hành vừa lộ dữ liệu. Ghi số lượng theo nhóm an toàn thay vì đưa dữ liệu từng cá nhân vào nhãn.

## 13. Quy trình ra quyết định và checklist khi review pipeline

Một kỹ sư có thể dùng quy trình sau cho từng stage:

1. **Xác định mục đích:** bước này cần tạo ra kết quả gì? Có nhu cầu nghiệp vụ hợp lệ để dùng từng trường không?
2. **Liệt kê thuộc tính bắt buộc:** gồm khóa join/dedup, điều kiện filter, trường tính toán, timestamp cửa sổ và metadata cần để kiểm chứng.
3. **Phân loại độ nhạy và quyền truy cập:** xác định PII, bí mật, định danh có thể liên kết, trường nội bộ; phân quyền theo dịch vụ và người vận hành.
4. **Chiếu tại ranh giới sớm nhất phù hợp:** tạo DTO/schema nhỏ; tránh đọc hoặc chuyển trường không cần từ source khi có thể pushdown.
5. **Kiểm soát nơi phát sinh bản sao:** queue, cache, log, trace, shuffle, checkpoint, DLQ, file tạm, báo cáo và backup.
6. **Định nghĩa vòng đời:** ai giữ dữ liệu, bao lâu, dữ liệu nào phải xóa hoặc hết hạn, chính sách replay sau khi nguồn hết retention.
7. **Rà soát phép join/aggregate:** giữ đủ khóa cho correctness nhưng bỏ sau bước sử dụng cuối; không cho dữ liệu thô lan vào nhóm/tổng hợp.
8. **Test schema allowlist và phép tính:** so số dòng/tổng trước-sau, kiểm tra trường cấm ở payload thực, thử dữ liệu mồi và trường hợp exception/retry.
9. **Theo dõi drift của schema:** trường mới từ source **không mặc nhiên được phép** xuất hiện trong DTO, sink hoặc telemetry.
10. **Đánh giá đầu ra tổng hợp:** nhóm nhỏ, khóa hiếm và thời gian quá chính xác có thể cho phép suy đoán thông tin cá nhân ngay cả khi đã loại định danh trực tiếp.

### Những sai lầm thường gặp

| Sai lầm | Tại sao nguy hiểm | Hướng khắc phục |
| --- | --- | --- |
| Truyền `RawOrder` qua mọi bước | Mọi stage đều nhận dư trường nhạy cảm | DTO/schema riêng và projection sớm |
| Chỉ xóa trường tại API cuối | Queue, log, checkpoint trước đó đã giữ dữ liệu | Cắt ở ranh giới sớm, kiểm tra mọi nơi xuất |
| Xóa `orderId` trước dedup | Khó kiểm soát bản ghi trùng, replay | Giữ tới đúng bước cần rồi bỏ |
| Dùng `SELECT *` / serialization tự động | Mang cả trường mới ngoài mục đích | Allowlist cột và output schema |
| Băm không khóa rồi gọi là ẩn danh | Vẫn có thể khôi phục/liên kết danh tính | Đánh giá tokenization/HMAC và phạm vi sử dụng |
| Nhóm doanh thu theo vùng rất nhỏ và công bố công khai | Có thể suy đoán giao dịch cá nhân | Giảm độ chi tiết, xét ngưỡng và nguy cơ tái nhận diện |
| Log nguyên bản ghi khi parse lỗi | PII xuất sang hạ tầng giám sát rộng | Mã lỗi và metadata tối thiểu; quarantine bảo vệ |
| Đọc theo hàng loạt rồi `collect()` toàn bộ bản ghi thô | Giữ nhiều bản sao nhạy cảm trong bộ nhớ | Chiếu/sàng lọc sớm, xử lý theo khối và giới hạn tải |
| Nghĩ mã hóa là đủ | Thành phần không cần vẫn có thể giải mã/đọc | Phân quyền và giảm dữ liệu kết hợp mã hóa |

**Ghi nhớ:** bảo mật của pipeline không chỉ là bảo vệ dữ liệu ở **nguồn và đích**. Mỗi công đoạn, hàng đợi, phép join, collector, topic, state store và file tạm đều là ranh giới dữ liệu. **Giữ đúng thuộc tính cần thiết trong đúng thời gian cần thiết**, rồi loại bỏ khỏi luồng chuyển tiếp, giúp giảm lộ lọt, giảm chi phí và vẫn duy trì khả năng kiểm chứng kết quả DATA_PROCESSING.
