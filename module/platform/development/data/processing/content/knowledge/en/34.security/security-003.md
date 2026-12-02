# Tách dữ liệu theo quyền truy cập và đơn vị thuê

Trong chương **Bảo mật** của module **DATA_PROCESSING**, chúng ta thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API, SQL hoặc các công cụ batch, streaming và phân tán. Một pipeline có thể tính đúng về mặt số học nhưng vẫn gây sự cố nghiêm trọng nếu trộn dữ liệu giữa hai khách hàng doanh nghiệp, trả về bản ghi mà người gọi không có quyền xem, hoặc xuất báo cáo chứa thông tin nhạy cảm ngoài phạm vi được phép.

**Đơn vị thuê (tenant)** là ranh giới sở hữu và cách ly dữ liệu, ví dụ một công ty sử dụng nền tảng SaaS. **Quyền truy cập (authorization)** xác định chủ thể nào được thực hiện thao tác nào trên tài nguyên nào trong tenant đó. Hai cơ chế cần phối hợp: người dùng có quyền xem báo cáo của công ty A không đương nhiên được xem báo cáo công ty B, và ngay trong A, quyền xem báo cáo tổng hợp không nhất thiết cho phép đọc dữ liệu chi tiết hoặc sửa giao dịch.

Mục tiêu của bài là giữ được ranh giới này **xuyên suốt** từ truy vấn nguồn, các bước join/dedup/grouping, hàng đợi và worker bất đồng bộ đến cache, writer, báo cáo và log truy vết. Đây cũng là điều kiện để thực hiện kiểm chứng kết quả mà không để lộ dữ liệu qua các phép thống kê.

Sau bài này, bạn có thể:

- Phân biệt xác thực danh tính, quyền thao tác, phạm vi tenant và quyền truy cập ở mức hàng/cột.
- Thiết kế khóa và điều kiện truy vấn để dữ liệu tenant A không bị ghép, tổng hợp hoặc khử trùng lặp cùng dữ liệu tenant B.
- Viết ví dụ Java 17 lọc theo ngữ cảnh truy cập đáng tin cậy trước khi biến đổi hoặc tổng hợp.
- Hiểu cách dùng phân quyền SQL và PostgreSQL Row-Level Security (RLS) như một lớp bảo vệ bổ sung.
- Bảo vệ tenant context qua batch worker, sự kiện, cache, file xuất và pipeline phân tán.
- Kiểm thử cách ly dữ liệu, phân quyền, thất bại an toàn (*fail closed*) và đối soát theo tenant.

## 1. Làm rõ các khái niệm

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** (xác thực) | Ai đang yêu cầu? | Người dùng đã đăng nhập, service có danh tính đáng tin cậy |
| **Authorization** (phân quyền) | Chủ thể được làm gì? | `orders:read`, `report:read`, `orders:write` |
| **Tenant isolation** (cách ly đơn vị thuê) | Dữ liệu của tổ chức nào được phép tham chiếu? | User thuộc A chỉ được đọc dữ liệu A |
| **Row-level access** | Được xem những bản ghi nào? | Chỉ đơn hàng thuộc chi nhánh mà user phụ trách |
| **Column/field-level access** | Được xem những trường nào? | Được xem tổng doanh thu, không được xem số điện thoại |
| **Data lineage / audit** | Quyết định truy cập và kết quả được tạo ra từ đâu? | `tenantId`, `runId`, nguồn, phiên bản quy tắc, kết quả kiểm tra |

**Xác thực không thay thế phân quyền.** Một người dùng đăng nhập hợp lệ vẫn có thể gửi URL hoặc `orderId` thuộc tenant khác. Dù request có một token hợp lệ, service phải xác minh cả **hành động**, **tenant**, **tài nguyên cụ thể** và những điều kiện nghiệp vụ khác trước khi đọc hoặc sửa.

**Tenant ID không phải một bí mật.** Việc đoán hay biết `tenantId` của công ty khác không được mở ra quyền truy cập. Ngược lại, không được tin `tenantId` từ query parameter, body hoặc tên file chỉ vì giá trị đó có hình thức hợp lệ.

## 2. Mô hình quyền: ai, thao tác gì, trên dữ liệu nào?

Một quyết định truy cập có thể được biểu diễn:

```text
allow(subject, action, resource, context)
  = identity hợp lệ
    AND subject có quyền action
    AND resource thuộc tenant được phép
    AND các điều kiện bổ sung đều thỏa
```

Ví dụ:

- Nhân viên tài chính của A có quyền `report:read` trong tenant A: được xem bảng tổng hợp của A.
- Nhân viên nhập liệu của A chỉ có `orders:write`: được ghi đơn hàng theo phạm vi được giao, chưa chắc được xem báo cáo tài chính.
- Quản trị viên B có vai trò `ADMIN` của tenant B: vẫn **không** được xem dữ liệu A chỉ vì là admin của B.
- Service chạy batch có danh tính riêng, quyền đọc nguồn/ghi đích đúng mục đích; không nên dùng thông tin đăng nhập superuser của database.

Có hai kiểu mô hình thường phối hợp:

**RBAC (Role-Based Access Control)** gắn quyền với vai trò, như `VIEWER`, `ANALYST`, `EDITOR`. **ABAC (Attribute-Based Access Control)** xem thêm thuộc tính: tenant, chi nhánh, phân loại dữ liệu, mức độ nhạy cảm hoặc mục đích xử lý. RBAC dễ vận hành khi vai trò rõ; ABAC giúp biểu đạt ràng buộc tinh hơn.

Ví dụ một vai trò `ANALYST` được xem tổng doanh thu của tenant A, nhưng việc xuất danh sách giao dịch có số điện thoại còn phụ thuộc quyền `pii:export` và mục đích được duyệt. Hãy coi chính sách truy cập là một phần của **hợp đồng pipeline**, không phải một bước trang trí ở giao diện.

### Ngữ cảnh truy cập phải đến từ đâu?

```mermaid
flowchart LR
    U["User / service"] --> I["Xác thực + xác định tenant được phép"]
    I --> P["Kiểm tra quyền thao tác"]
    P --> Q["Truy vấn nguồn theo tenant"]
    Q --> T["Normalize / filter / join / dedup"]
    T --> W["Writer có scope tenant"]
    W --> O["Output / báo cáo được bảo vệ"]
```

Ngữ cảnh đáng tin cậy thường do lớp xác thực và cơ chế thành viên tổ chức cung cấp, sau khi đã kiểm tra token/phiên, quan hệ thành viên và quyền. Nếu ứng dụng hỗ trợ người dùng chuyển giữa nhiều tenant, giá trị tenant đang chọn chỉ là **yêu cầu chọn phạm vi**: phải kiểm tra người dùng có quyền với tenant đó trước khi cấp ngữ cảnh.

Với worker nền, không có request HTTP trực tiếp. Worker phải nhận một **ngữ cảnh công việc được cấp quyền rõ ràng**, gồm tenant, mục đích, quyền dịch vụ và phạm vi dữ liệu; khi tin nhắn đến từ hàng đợi không đáng tin cậy, cần xác minh nguồn, chữ ký/ủy quyền hoặc tra cứu lại job đã được cấp quyền. Không lấy tenant từ payload dữ liệu do khách hàng tự khai rồi mặc nhiên tin nó.

## 3. Chọn mô hình lưu trữ đa tenant

| Cách tổ chức | Ưu điểm | Rủi ro và chi phí |
| --- | --- | --- |
| **Bảng dùng chung, có `tenant_id`** | Chi phí thấp, quản lý schema và query tập trung | Phải luôn giới hạn scope; lỗi filter/join có thể làm lộ tenant khác |
| **Schema riêng cho từng tenant** | Phân tách cấu trúc và quyền DB dễ hơn ở một số hệ thống | Migration/schema drift, mapping schema, quản lý quyền phức tạp |
| **Database riêng cho từng tenant** | Ranh giới vận hành, backup và quota rõ hơn | Chi phí connection/metadata/vận hành cao, khó tổng hợp liên tenant |
| **Hệ thống lưu trữ phân vùng theo tenant** | Có thể chia tải, lưu trữ, quyền và retention theo tenant | Cần bảo vệ routing, prefix/object ACL, partition và dữ liệu trung gian |

Không có mô hình duy nhất đúng cho mọi dịch vụ. Với bảng dùng chung, các lớp **application authorization**, **SQL tenant predicate**, **database privileges/RLS** và **kiểm thử cách ly** nên được thiết kế phối hợp. Với database riêng, lỗi chọn sai connection hoặc chọn nhầm kho vẫn có thể gây lộ dữ liệu; cần kiểm tra mapping tenant → nguồn kết nối.

**Định danh và khóa nên thể hiện ranh giới tenant.** Với đơn hàng có mã chỉ duy nhất trong từng tenant, một khóa chính phù hợp có thể là `(tenant_id, order_id)`; khóa ngoại tới khách hàng cũng cần `(tenant_id, customer_id)`. Như vậy DB không cho phép một đơn hàng của A tham chiếu nhầm khách hàng B chỉ vì trùng `customer_id`.

## 4. Dữ liệu mẫu: một lỗi join có thể trộn hai công ty

Giả sử có hai tenant **A** và **B**. Cả hai đều có khách hàng mã `C01` và đơn hàng mã `O-001`:

**Bảng đơn hàng**

| tenant_id | order_id | customer_id | amount_vnd | status |
| --- | --- | --- | ---: | --- |
| A | O-001 | C01 | 120000 | PAID |
| A | O-002 | C02 | 30000 | PAID |
| B | O-001 | C01 | 900000 | PAID |

**Bảng khách hàng**

| tenant_id | customer_id | customer_name | segment |
| --- | --- | --- | --- |
| A | C01 | Khách A1 | RETAIL |
| A | C02 | Khách A2 | VIP |
| B | C01 | Khách B1 | ENTERPRISE |

Yêu cầu của report trong tenant A: **2 đơn, 150.000 VND**, gồm `RETAIL = 120000` và `VIP = 30000`. Tenant B có **1 đơn, 900.000 VND** thuộc `ENTERPRISE`.

Một phép join thiếu điều kiện tenant:

```sql
-- SAI nếu customer_id chỉ duy nhất trong phạm vi một tenant:
SELECT o.tenant_id, o.order_id, c.customer_name, o.amount_vnd
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id;
```

Đơn `A/O-001` sẽ ghép cả `A/C01` và `B/C01`, có thể làm lộ tên khách hàng B và nhân đôi doanh thu A. Nếu query chưa lọc tenant ngay từ đầu, kết quả còn có thể chứa cả đơn B.

Phép join đúng với bảng dùng chung:

```sql
SELECT
    o.tenant_id, o.order_id, c.customer_name,
    o.amount_vnd
FROM orders o
JOIN customers c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
WHERE o.tenant_id = :authorizedTenantId;
```

`:authorizedTenantId` là placeholder của một thư viện hỗ trợ named parameter (ví dụ Spring JDBC). Với JDBC `PreparedStatement` thuần, dùng `?` và bind bằng tham số; **không nối trực tiếp tenant ID từ client vào SQL**. Giá trị phải được lấy từ ngữ cảnh truy cập đã kiểm chứng.

Khi bảng được lưu trong DB, nên **giới hạn dữ liệu ở truy vấn nguồn** thay vì `SELECT *` tất cả tenant rồi mới dùng Java `filter`. Điều đó giảm lượng dữ liệu nhạy cảm đi qua bộ nhớ, mạng, cache hoặc log của những bước không có quyền xem.

## 5. Các phép biến đổi dữ liệu phải giữ ranh giới tenant

### 5.1. Filter và projection

Ở bước đọc, áp dụng tenant predicate và quyền ở mức dòng. Ở bước projection, chỉ chọn những trường cần dùng, ví dụ `order_id`, `amount_vnd`, `segment`; không tự tải `phone`, `address` hoặc dữ liệu nhận dạng vào báo cáo khi không cần.

Khi dùng Java Stream API, đảm bảo các phép biến đổi tiếp theo chỉ nhận **tập đã được cấp quyền**. Với code xử lý nội bộ, kiểm tra `tenantId` cả tại điểm đọc và trước khi ghi kết quả để phát hiện input bị định tuyến nhầm.

### 5.2. Join

Khóa join trong môi trường dùng chung thường là **(tenantId, businessKey)**, không chỉ `businessKey`. Nếu tạo `Map<String, Customer>` theo `customerId` trên tập gồm nhiều tenant, một bản ghi có thể ghi đè bản ghi của tenant khác. Hãy dùng khóa phức hợp hoặc bảo đảm tập dữ liệu đã được cách ly trước khi xây map.

```java
record CustomerKey(String tenantId, String customerId) {}

Map<CustomerKey, Customer> customersByKey = new HashMap<>();
// Khi xây map, xác minh không có key trùng trái hợp đồng.
```

Đoạn ngắn này minh họa kiểu khóa; `Customer` giả định là model nghiệp vụ đã có. Nếu quan hệ khách hàng là một-nhiều theo lịch sử, phải thêm phiên bản/khoảng hiệu lực vào quy tắc join; không ép `put` rồi âm thầm mất dữ liệu.

### 5.3. Dedup

Khử trùng lặp chỉ theo `orderId` trên nhiều tenant có thể **xóa nhầm đơn hàng hợp lệ** vì cả A và B đều có `O-001`. Khóa dedup phải chứa tenant và tiêu chí chọn phiên bản có thứ tự ổn định:

```sql
ROW_NUMBER() OVER (
    PARTITION BY tenant_id, order_id
    ORDER BY version_no DESC, ingest_seq DESC
)
```

`ingest_seq` là khóa phân giải hòa nếu nó thực sự ổn định và duy nhất. Khi quy tắc xử lý sử dụng event time hoặc sequence từ nguồn, phải định nghĩa tính ưu tiên tương ứng; "đến sau" không nhất thiết có nghĩa "phiên bản mới hơn".

### 5.4. Grouping và aggregation

Khi kết quả được xử lý cho nhiều tenant trong cùng một job được cấp phép, phải gộp theo `tenantId` **trước** rồi mới đến nhóm nghiệp vụ:

```sql
SELECT tenant_id, segment,
       COUNT(*) AS order_count,
       SUM(amount_vnd) AS revenue_vnd
FROM authorized_report_rows
GROUP BY tenant_id, segment;
```

`authorized_report_rows` ở đây là tập dữ liệu đã kiểm tra phạm vi truy cập theo job (ví dụ bảng staging hoặc view được bảo vệ). Không được hiểu việc đưa `tenant_id` vào `GROUP BY` là đã tự cấp quyền đọc mọi tenant. Nếu API chỉ trả báo cáo tenant A, nguồn phải được lọc/kiểm soát cho A và chỉ trả các nhóm của A.

**Rò rỉ qua số liệu tổng hợp:** Một báo cáo chỉ có tổng cũng có thể tiết lộ thông tin nhạy cảm nếu người dùng không có quyền xem nhóm đó, hoặc nhóm chỉ gồm một người. Có thể cần chính sách tối thiểu kích thước nhóm, ẩn trường, làm tròn hoặc hạn chế drill-down theo yêu cầu nghiệp vụ và quyền dữ liệu.

## 6. Ví dụ Java 17 chạy độc lập: giữ tenant khi dedup và tổng hợp

Ví dụ sau cố tình chứa bản ghi của hai tenant và mã đơn hàng giống nhau, nhằm kiểm tra rằng việc dùng Stream API tuần tự hoặc song song **không thay đổi phạm vi được phép**. Trong hệ thống thật, nên bảo vệ ngay tầng đọc; tập hỗn hợp trong ví dụ chỉ phục vụ kiểm thử mô hình.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.UUID;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class TenantScopedPipelineExample {
    record AccessContext(UUID tenantId, Set<String> permissions) {}

    record Payment(
        UUID tenantId,
        String orderId,
        String region,
        long amountVnd,
        long versionNo,
        long ingestSeq
    ) {}

    record PaymentKey(UUID tenantId, String orderId) {}

    private static final String REPORT_READ = "report:read";

    static Map<String, Long> revenueByRegion(
            AccessContext actor,
            List<Payment> source,
            boolean parallel) {

        Objects.requireNonNull(actor, "actor");
        Objects.requireNonNull(actor.tenantId(), "tenantId");
        Objects.requireNonNull(actor.permissions(), "permissions");
        Objects.requireNonNull(source, "source");

        // Quyền phải được kiểm tra trước khi thực hiện truy vấn/báo cáo.
        if (!actor.permissions().contains(REPORT_READ)) {
            throw new SecurityException("Thiếu quyền xem báo cáo");
        }

        Comparator<Payment> byVersion = Comparator
            .comparingLong(Payment::versionNo)
            .thenComparingLong(Payment::ingestSeq);

        Stream<Payment> stream =
            parallel ? source.parallelStream() : source.stream();

        // Đầu tiên giới hạn theo tenant đã được xác thực/ủy quyền.
        // Sau đó dedup bằng khóa ghép (tenantId, orderId).
        Map<PaymentKey, Payment> latest = stream
            .filter(p -> actor.tenantId().equals(p.tenantId()))
            .peek(p -> {
                if (p.orderId() == null || p.orderId().isBlank()
                        || p.region() == null || p.region().isBlank()
                        || p.amountVnd() < 0L) {
                    throw new IllegalArgumentException(
                        "Bản ghi thanh toán không hợp lệ"
                    );
                }
            })
            .collect(Collectors.toMap(
                p -> new PaymentKey(p.tenantId(), p.orderId()),
                p -> p,
                (a, b) -> {
                    int compared = byVersion.compare(a, b);
                    if (compared == 0 && !a.equals(b)) {
                        throw new IllegalStateException(
                            "Hai phiên bản không có thứ tự phân giải"
                        );
                    }
                    return compared >= 0 ? a : b;
                }
            ));

        // Với dữ liệu chỉ có các giá trị không âm trong miền long,
        // Math.addExact phát hiện tràn số khi cộng tổng.
        return latest.values().stream()
            .collect(Collectors.groupingBy(
                Payment::region,
                TreeMap::new,
                Collectors.reducing(
                    0L,
                    Payment::amountVnd,
                    Math::addExact
                )
            ));
    }

    static void requireEqual(Object expected, Object actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Expected=" + expected + ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        UUID tenantA = UUID.fromString(
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");
        UUID tenantB = UUID.fromString(
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb");

        List<Payment> payments = List.of(
            new Payment(tenantA, "O-001", "HN", 100_000, 1, 1),
            new Payment(tenantA, "O-001", "HN", 120_000, 2, 2),
            new Payment(tenantA, "O-002", "HN",  30_000, 1, 3),
            new Payment(tenantB, "O-001", "HCM", 900_000, 1, 4)
        );

        AccessContext analystA = new AccessContext(
            tenantA, Set.of(REPORT_READ));
        AccessContext analystB = new AccessContext(
            tenantB, Set.of(REPORT_READ));

        requireEqual(Map.of("HN", 150_000L),
            revenueByRegion(analystA, payments, false));
        requireEqual(Map.of("HN", 150_000L),
            revenueByRegion(analystA, payments, true));

        requireEqual(Map.of("HCM", 900_000L),
            revenueByRegion(analystB, payments, false));
        requireEqual(Map.of("HCM", 900_000L),
            revenueByRegion(analystB, payments, true));

        try {
            revenueByRegion(
                new AccessContext(tenantA, Set.of()),
                payments,
                false
            );
            throw new AssertionError("Phải từ chối người thiếu quyền");
        } catch (SecurityException expected) {
            System.out.println("PASS: từ chối thiếu quyền");
        }

        System.out.println("PASS: cách ly tenant khi chạy tuần tự/song song");
    }
}
```

Kết quả kỳ vọng:

```text
PASS: từ chối thiếu quyền
PASS: cách ly tenant khi chạy tuần tự/song song
```

Giải thích:

1. `AccessContext` trong ví dụ đóng vai ngữ cảnh **đã được cấp quyền**. Khi đưa vào ứng dụng, lớp xác thực/ủy quyền phải tạo context này; **không** cho người gọi tự dựng một tenant ID bất kỳ rồi coi đó là bằng chứng được truy cập.
2. `PaymentKey` gồm `tenantId` và `orderId`. Vì vậy `A/O-001` và `B/O-001` là hai đơn khác nhau dù có cùng business ID.
3. `Collectors.toMap` có phép gộp theo thứ tự phiên bản, tránh dựa vào thời điểm worker hoàn thành. Nếu hai bản ghi có cùng độ ưu tiên nhưng nội dung mâu thuẫn, ví dụ chủ động báo lỗi.
4. `parallelStream()` cho phép tổ chức phép biến đổi khác nhau theo thời gian, nhưng chính sách lọc theo tenant và chọn phiên bản thắng phải cho kết quả nhất quán.
5. `TreeMap` giữ thứ tự vùng ở đầu ra để dễ đọc; việc so `Map.equals` không phụ thuộc thứ tự duyệt. `Math.addExact` ngăn một phép cộng vượt miền `long` mà không được phát hiện.
6. Việc lọc đầu vào hỗn hợp trong bộ nhớ **không thay thế bảo vệ nguồn DB/API**. Đối với request thực, hãy kiểm tra quyền rồi truy vấn đúng tenant, hạn chế các bản ghi không được phép xuất hiện trong service.

Đây là ví dụ về **lọc và tổng hợp**; nó không tự cung cấp transaction, policy database, xác minh token hay quyền trên tài nguyên cụ thể. Những điều đó phải được kiểm soát tại tầng gọi và tầng lưu trữ.

## 7. PostgreSQL Row-Level Security: lớp bảo vệ ở database

Với mô hình nhiều tenant dùng chung bảng PostgreSQL, **Row-Level Security (RLS)** có thể giới hạn những hàng mà một database role được đọc/ghi. RLS là **phòng thủ nhiều lớp** cùng với phân quyền ở ứng dụng và ràng buộc schema; không thể thay thế việc xác minh danh tính và tenant.

### 7.1. Dùng khóa phức hợp để ngăn tham chiếu xuyên tenant

```sql
CREATE TABLE customers (
    tenant_id   UUID NOT NULL,
    customer_id UUID NOT NULL,
    display_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE orders (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    amount_vnd NUMERIC(18, 0) NOT NULL CHECK (amount_vnd >= 0),
    status TEXT NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);
```

Composite foreign key bảo đảm đơn hàng cùng `tenant_id` với khách hàng được tham chiếu. Nếu chỉ dùng khóa ngoại `customer_id`, quy tắc schema có thể không chặn nhầm tenant khi ID được tái sử dụng.

### 7.2. Thiết lập policy cho runtime role

Giả sử database đã tạo role ứng dụng `app_runtime` với quyền tối thiểu và role tạo schema/migration được tách riêng:

```sql
ALTER TABLE customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE customers FORCE ROW LEVEL SECURITY;
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY customers_tenant_policy
ON customers
FOR ALL
TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

CREATE POLICY orders_tenant_policy
ON orders
FOR ALL
TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);

GRANT SELECT ON customers TO app_runtime;
GRANT SELECT, INSERT, UPDATE ON orders TO app_runtime;
```

**Các điều kiện quan trọng:**

- `current_setting('app.tenant_id', true)` lấy tenant context mà ứng dụng phải thiết lập từ **ngữ cảnh đã được xác thực**. Nếu thiếu giá trị, biểu thức so sánh với `NULL` không cho phép hàng nào đi qua policy; UUID không hợp lệ gây lỗi thay vì tự chọn tenant khác.
- `USING` kiểm soát những hàng nhìn thấy/được sửa trong thao tác phù hợp; `WITH CHECK` kiểm tra hàng mới hoặc hàng sau cập nhật, giúp chặn ghi sang tenant khác.
- `ENABLE ROW LEVEL SECURITY` kích hoạt RLS; `FORCE ROW LEVEL SECURITY` còn áp dụng RLS cho **table owner** thông thường. **Superuser** hoặc role có `BYPASSRLS` vẫn có thể bỏ qua policy; runtime role không được có các đặc quyền đó.
- Policy chỉ hữu ích khi quyền cơ sở và `GRANT` được cấu hình đúng. Ví dụ trên không cấp quyền `DELETE` cho runtime role; một policy `FOR ALL` không tự cấp quyền truy cập bảng.
- View, function (đặc biệt `SECURITY DEFINER`), owner role, connection pooling và logic nâng quyền có thể ảnh hưởng cách policy được thực thi. Cần rà soát các đường đi này theo kiến trúc thực tế.

**Giới hạn tin cậy:** Giá trị cấu hình tùy biến `app.tenant_id` có thể được gán bởi các câu SQL có đủ khả năng thực thi dưới cùng DB role. Nếu cho khách hàng tùy ý gửi SQL trực tiếp bằng `app_runtime`, họ có thể tự đổi tenant context; RLS kiểu này **không** phải ranh giới hoàn chỉnh trước khách hàng có khả năng điều khiển SQL. Ứng dụng phải giữ quyền thiết lập context, chống SQL injection, chỉ cho phép truy vấn có kiểm soát; khi cần ranh giới mạnh hơn, cân nhắc thông tin đăng nhập và quyền DB tách biệt theo tenant hoặc thiết kế gateway tin cậy.

### 7.3. Thiết lập ngữ cảnh theo transaction với JDBC

Khi ứng dụng dùng connection pool, **không** gán tenant theo session rồi quên xóa: connection có thể được tái sử dụng cho request khác. Một cách phù hợp trong PostgreSQL là gán tenant context **cục bộ cho transaction** bằng `set_config(..., true)`, rồi chạy truy vấn trước khi commit/rollback.

Ví dụ Java 17, giả định đã có `DataSource` và một `AccessContext` do tầng xác thực/ủy quyền cấp:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import javax.sql.DataSource;

public class TenantOrderRepository {
    public record AccessContext(
        UUID authorizedTenantId,
        Set<String> permissions
    ) {}

    public record OrderSummary(UUID orderId, BigDecimal amountVnd) {}

    private final DataSource dataSource;

    public TenantOrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<OrderSummary> listPaidOrders(AccessContext actor)
            throws SQLException {

        Objects.requireNonNull(actor, "actor");
        UUID tenantId = Objects.requireNonNull(
            actor.authorizedTenantId(), "tenantId");

        if (actor.permissions() == null
                || !actor.permissions().contains("orders:read")) {
            throw new SecurityException("Không có quyền xem đơn hàng");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean oldAutoCommit = connection.getAutoCommit();
            connection.setAutoCommit(false);
            try {
                // Chỉ có hiệu lực trong transaction hiện tại.
                try (PreparedStatement setContext =
                        connection.prepareStatement(
                            "SELECT set_config('app.tenant_id', ?, true)"
                        )) {
                    setContext.setString(1, tenantId.toString());
                    try (ResultSet rs = setContext.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                "Không đặt được tenant context"
                            );
                        }
                    }
                }

                List<OrderSummary> result = new ArrayList<>();
                try (PreparedStatement query =
                        connection.prepareStatement("""
                            SELECT order_id, amount_vnd
                            FROM orders
                            WHERE tenant_id = ?
                              AND status = 'PAID'
                            ORDER BY order_id
                            """)) {
                    query.setObject(1, tenantId);
                    try (ResultSet rs = query.executeQuery()) {
                        while (rs.next()) {
                            result.add(new OrderSummary(
                                rs.getObject("order_id", UUID.class),
                                rs.getBigDecimal("amount_vnd")
                            ));
                        }
                    }
                }

                connection.commit();
                return List.copyOf(result);
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                connection.setAutoCommit(oldAutoCommit);
            }
        }
    }
}
```

Trong ví dụ này:

1. Lớp gọi đã xác minh rằng actor có quyền đối với tenant tương ứng. `tenantId` được lấy từ context đó; không bind tùy ý từ body/query parameter của request.
2. `setAutoCommit(false)` bắt đầu chế độ transaction tường minh; `set_config('app.tenant_id', ?, true)` đặt cấu hình **cục bộ cho transaction**. Câu `SELECT` sau đó hoạt động trong cùng transaction và connection.
3. Query vẫn có `WHERE tenant_id = ?` như một lớp giới hạn tường minh, bên cạnh RLS. Câu lệnh sử dụng binding để tránh ghép giá trị trực tiếp vào SQL.
4. `commit` hoặc `rollback` kết thúc transaction; thiết lập local không nên tồn tại sang transaction khác. `finally` khôi phục chế độ auto-commit cũ cho connection trước khi trả về pool.
5. Quy tắc khôi phục trạng thái connection và transaction còn phụ thuộc pooling/framework; trong Spring, nên dùng transaction manager và cơ chế gắn tenant context tương thích với vòng đời transaction, không tự chuyển auto-commit trên connection đang được framework quản lý.

**Thận trọng với tối ưu hóa:** Không gửi từng lệnh chọn tenant và query trên hai connection khác nhau. Không dùng `SET app.tenant_id` ở phạm vi session nếu không có cơ chế reset đáng tin cậy. Nếu ứng dụng dùng nhiều connection hoặc reader/writer khác nhau trong cùng pipeline, mỗi transaction phải được cấp scope phù hợp.

## 8. Batch, streaming và công việc bất đồng bộ

### 8.1. Worker chạy nền phải mang tenant context tường minh

Một job không luôn được thực thi trên thread đã nhận request. `CompletableFuture`, `ExecutorService` và consumer xử lý sự kiện có thể chạy trên thread khác, nơi `ThreadLocal`, MDC hoặc biến request scope ban đầu không được truyền tự động.

Ví dụ một lệnh công việc rõ ràng:

```java
record ProcessCommand(
    UUID tenantId,
    UUID jobId,
    String sourceSnapshot,
    String ruleVersion
) {}
```

`ProcessCommand` chỉ là dữ liệu mô tả công việc; trước khi chạy, worker phải xác minh job đã được cấp quyền cho tenant, nguồn, đích và thao tác tương ứng. Không dùng chuỗi tenant từ event payload làm bằng chứng authorization. Với hệ thống có nhiều thành phần, có thể gắn danh tính service và scope của job theo một cơ chế ủy quyền có thể kiểm tra.

Điều kiện kiểm tra tại các ranh giới:

- **Đọc:** job chỉ đọc nguồn, snapshot, prefix hoặc partition của tenant được cấp quyền.
- **Xử lý:** dedup/join/aggregation dùng khóa chứa tenant; các dữ liệu tham chiếu phải cùng phạm vi.
- **Ghi:** writer ghi đúng tenant và resource được cấp, kiểm tra lại tenant trên từng batch.
- **Retry/restart:** context gốc được giữ nguyên hoặc được xác thực lại; không dùng tenant context còn sót từ tác vụ trước.
- **Kiểm chứng:** đếm số input/output theo tenant, phát hiện item có `tenantId` khác context; chặn publish nếu có lệch.

### 8.2. Đừng dùng chung trạng thái nhầm tenant

Các thành phần có thể chia sẻ giữa nhiều worker gồm thread pool, connection pool, bộ nhớ đệm, bảng tra cứu và retry queue. **Chia sẻ tài nguyên tính toán** không có nghĩa được chia sẻ **phạm vi dữ liệu**.

Một cache key cần đủ chiều để định danh kết quả theo quyền và tenant, ví dụ:

```text
tenant_id + resource_type + resource_id + policy_version
```

Nếu response còn phụ thuộc người dùng, chi nhánh hoặc mức quyền, cache key và invalidation phải phản ánh những yếu tố đó; chỉ có tenant ID vẫn có thể làm lộ dữ liệu giữa hai vai trò trong cùng tenant. Trong nhiều hệ thống, cách an toàn nhất là lưu dữ liệu thô đã tách quyền và chỉ cache kết quả sau khi đã phân loại rõ phạm vi.

### 8.3. Một topic sự kiện có thể chứa nhiều tenant

Nếu message broker chứa event của nhiều tenant:

- Dùng `tenantId` từ metadata đã xác thực/kiểm chứng hoặc từ job đã cấp quyền; không tin payload tự khai.
- Khi partition, quyết định dùng khóa `(tenantId, businessKey)` nếu cần giữ thứ tự theo thực thể trong phạm vi tenant.
- Consumer phải xác minh quyền thực hiện bước xử lý, scope sink và chính sách giữ/lưu trữ.
- Dead-letter queue và retry queue cũng chứa dữ liệu cần bảo vệ; không cho operator không liên quan đọc payload tùy ý.
- Khi dùng stateful window/aggregation, khóa state nên bao gồm tenant trước khi thêm group/window key.

Đối với streaming, sự kiện đến trễ, replay và checkpoint có thể làm cập nhật lại kết quả; không cho dữ liệu của tenant khác trở thành một phần cùng state/window chỉ vì business key giống nhau.

## 9. Giới hạn tài nguyên để tenant không ảnh hưởng nhau

Cách ly dữ liệu còn liên quan đến **khả năng phục vụ**. Một tenant phát sinh quá nhiều batch hoặc API call có thể chiếm hết worker thread, connection, bộ nhớ hoặc quota của tenant khác (*noisy neighbor*).

| Tài nguyên | Rủi ro | Hướng kiểm soát |
| --- | --- | --- |
| Executor queue | Một tenant đưa vào quá nhiều task | Queue/nhóm worker theo tenant hoặc scheduler có quota công bằng |
| DB connection | Một batch chiếm hết pool | Limit theo tenant và tổng pool, timeout khi lấy connection |
| HTTP API quota | Tenant A tiêu hết request quota toàn hệ thống | Rate/concurrency limit theo tenant và giới hạn toàn cụm |
| Bộ nhớ/cache | Cache của tenant lớn đẩy hết dữ liệu tenant khác | Quota/eviction/namespace riêng, thống kê sử dụng |
| Lưu trữ/exports | Tenant giữ file lớn hoặc xuất quá nhiều | Quota storage, retention và hạn mức thao tác |
| Phân tán nhiều worker | Một tenant có partition rất lớn làm lệch tải | Theo dõi skew, phân bổ worker và quota theo tenant |

Hệ thống có thể cần **hai tầng giới hạn**: ngân sách riêng cho mỗi tenant và ngân sách tổng của tài nguyên chung. Ví dụ mỗi tenant tối đa 3 lời gọi DB đồng thời, nhưng toàn bộ dịch vụ không quá 20 lời gọi; chỉ có một trong hai giới hạn là chưa đủ.

Đo `queue_wait`, latency p95/p99, rejection, số connection đang dùng và throughput **theo tenant hoặc theo nhóm tenant** với mức phân quyền phù hợp. Metric cho vận hành cần tránh nhãn chứa ID bản ghi/cá nhân gây cardinality cao; người dùng tenant A cũng không được xem số liệu nội bộ nhạy cảm của B qua endpoint metrics.

## 10. Bảo vệ dữ liệu ở cache, file, log và kết quả trung gian

Một pipeline được bảo vệ tại DB vẫn có thể lộ thông tin ở bước sau. Hãy kiểm tra toàn bộ đường đi dữ liệu:

```mermaid
flowchart TD
    DB["DB / object storage có scope tenant"] --> J["Reader / job"]
    J --> C["Cache / bảng staging"]
    J --> L["Log / tracing / audit"]
    C --> W["Writer / export"]
    W --> D["Download / API / dashboard"]
    J -. "Tenant + quyền" .-> C
    C -. "Tenant + quyền" .-> W
    W -. "Kiểm tra khi truy cập" .-> D
```

**Cache và bảng staging:** dùng khóa/partition có tenant; đặt retention; chỉ người hoặc service có quyền mới đọc được. Tên bảng tạm, file tạm và object key cũng cần được chọn theo namespace an toàn.

**File xuất báo cáo:** đường dẫn tải về không tự động bảo vệ dữ liệu. Kiểm tra quyền tại thời điểm tạo export và khi tải; dùng URL ký có thời hạn nếu phù hợp, scope theo tenant và kiểm tra hạn sử dụng/thu hồi quyền. Không coi tên file `tenant-a.csv` là một ACL.

**Log và trace:** log sự kiện ra quyết định, mã lỗi và tham chiếu `runId`/`tenantId` khi cần điều tra. Hạn chế ghi trực tiếp toàn bộ payload, token, mật khẩu, số định danh cá nhân hoặc dữ liệu tài chính chi tiết; cấu hình phân quyền truy cập log, thời gian giữ và cơ chế che/mã hóa nhạy cảm.

**Bản sao và backup:** chính sách tenant phải áp dụng với snapshot, read replica, data lake, môi trường kiểm thử và công cụ phục hồi. Khi tải dữ liệu thật sang môi trường thử nghiệm, cần masking/anonymization theo chính sách thay vì dựa vào việc ứng dụng production có bộ lọc tenant.

**Mã hóa:** TLS bảo vệ khi truyền; mã hóa lưu trữ và quản lý khóa giảm tác động khi mất quyền kiểm soát media. Mã hóa không thay thế phân quyền: một service có khóa giải mã vẫn cần được kiểm soát những bản ghi mà nó được phép truy cập.

## 11. Quyền xuyên tenant phải là ngoại lệ có kiểm soát

Một số tác vụ như tính phí nền tảng, vận hành hỗ trợ hoặc kiểm toán có thể cần xử lý dữ liệu của nhiều tenant. Không nên xử lý bằng cách bỏ tenant predicate vô điều kiện trong endpoint thông thường.

Một quy trình nâng quyền hợp lý cần:

1. Danh tính service hoặc vai trò đặc biệt được cấp quyền riêng cho tác vụ.
2. Mục đích và phạm vi được ghi rõ: chỉ các tenant/cột/cửa sổ thời gian cần thiết.
3. Phê duyệt hoặc quy tắc kiểm soát theo loại dữ liệu, đặc biệt dữ liệu cá nhân và tài chính.
4. Thao tác có thời hạn, ghi audit đầy đủ và có thể truy nguyên ai chạy.
5. Kết quả tổng hợp vẫn được kiểm tra trước khi chia sẻ; loại bỏ dữ liệu chi tiết không cần thiết.

Nếu cần tổng hợp toàn nền tảng, cân nhắc một pipeline hệ thống riêng, đọc dữ liệu đã được giảm định danh hoặc các số liệu được cho phép, kèm quality gate và quản trị quyền. Tránh cho request API thông thường tùy ý thêm tham số `includeAllTenants=true`.

## 12. Kiểm thử bảo mật và đối soát dữ liệu

Các kiểm thử sau nên chạy với ít nhất hai tenant có **ID nghiệp vụ trùng nhau**, nhiều quyền và bản ghi nhạy cảm:

| Trường hợp | Kỳ vọng |
| --- | --- |
| User A có `report:read` xem A | Chỉ có báo cáo A, không xuất hàng/nhóm B |
| User A thử truy cập URL/ID thuộc B | Từ chối hoặc trả kết quả không tiết lộ sự tồn tại tài nguyên theo chính sách |
| User A gửi `tenantId=B` trong request | Không cấp quyền B; luôn xác minh membership/scope |
| User A không có quyền báo cáo | Từ chối **trước** khi truy vấn hoặc tạo export |
| Hai tenant dùng chung `orderId` | Dedup giữ hai thực thể độc lập |
| Hai tenant dùng chung `customerId` | Join không ghép chéo hoặc nhân dòng |
| Worker tái sử dụng thread/connection | Tenant context không rò sang job tiếp theo |
| RLS thiếu `app.tenant_id` | Không đọc/ghi được dòng nào trong scope policy |
| Ghi/update sang tenant khác | Bị chặn bởi kiểm tra ứng dụng, RLS/constraint hoặc cả hai |
| Cache có cùng resource ID giữa A và B | Không trả response của tenant khác |
| Job retry/restart giữa các tenant | Scope không đổi, output không bị ghép/trùng |
| Export/download thuộc tenant B | User A không tải được ngay cả khi biết URL |
| Bảng tổng hợp cho một tenant | Count/sum không chứa dữ liệu ngoài tenant |
| Quyền truy cập bị thu hồi | Cơ chế token/session/cache/job áp dụng chính sách thu hồi đã định |

### 12.1. Đối soát dữ liệu sau các bước xử lý

Với dữ liệu mẫu ở mục 4, bất biến cho báo cáo tenant A là:

```text
tenant=A:
    source_paid_orders = 2
    revenue_vnd        = 150000
    joined_orders      = 2
    output_segments    = {RETAIL: 120000, VIP: 30000}

tenant=B:
    source_paid_orders = 1
    revenue_vnd        = 900000
    output_segments    = {ENTERPRISE: 900000}
```

Sau join, dedup hoặc aggregation cần kiểm tra:

- **Không có bản ghi ngoại tenant:** mọi output có `tenantId` giống scope của job; nếu job xử lý nhiều tenant hợp lệ thì từng nhóm output phải được kiểm tra theo tenant tương ứng.
- **Count/sum theo tenant:** tổng mỗi tenant sau biến đổi bằng đầu vào được phép, sau khi giải thích rõ filtered/rejected/superseded/unmatched.
- **Uniqueness:** không có khóa trùng theo `(tenantId, businessId)` nếu hợp đồng yêu cầu một bản ghi trên khóa.
- **Lineage:** mỗi record hoặc aggregate đầu ra có thể truy về nguồn cùng tenant, snapshot và phiên bản quy tắc.
- **Publish gate:** nếu phát hiện kết quả lẫn tenant, chặn xuất bản toàn phần liên quan và báo lỗi để điều tra; không tự sửa bằng cách ẩn cột tenant trên output sai.

### 12.2. Thử lỗi theo lớp bảo vệ

Với database RLS, dùng tài khoản runtime thực tế (không phải superuser hay owner bypass) và thử:

1. Không đặt tenant context: truy vấn không nhìn thấy hàng theo policy; insert/update không hợp lệ bị chặn.
2. Đặt tenant A trong transaction, truy vấn: chỉ thấy A.
3. Kết thúc transaction rồi dùng lại connection cho tenant B: context cũ không còn; thiết lập B phải cho kết quả B.
4. Thử insert bản ghi có `tenant_id=B` khi context là A: `WITH CHECK` phải từ chối.
5. Kiểm tra view, procedure, reporting user, export và connection pool không có đường bypass ngoài ý muốn.

Lưu ý: các bước trên chỉ xác nhận **cấu hình policy và quy trình ứng dụng** với vai trò đã chọn. Để có ranh giới bảo mật trước client có thể gửi SQL tùy ý, cần thiết kế quyền DB độc lập phù hợp, không chỉ dựa vào biến phiên `app.tenant_id`.

### 12.3. Kiểm thử song song và phân tán

Tạo hai job A và B chạy đồng thời, cho cùng `orderId`, cùng `customerId` và khác số tiền. Thay thứ tự hoàn tất, số worker, kích thước chunk và thời điểm retry; kết quả từng tenant phải **không đổi**. Với hệ thống nhiều node, kiểm tra partition key chứa tenant, tính nhất quán của cache phân tán và quota toàn cụm.

Không nên chỉ kiểm thử tổng doanh thu nền tảng vì lỗi rò hai tenant có thể không làm thay đổi tổng. Hãy so số lượng, tập ID và giá trị theo từng tenant, rồi đối chiếu cả quyền truy cập thực tế của caller.

## 13. Những sai lầm thường gặp

1. **Tin `tenantId` do client gửi:** Một user có thể tự đổi tham số để xem dữ liệu khác. Luôn đối chiếu với danh tính và quan hệ được cấp quyền.
2. **Chỉ kiểm tra quyền ở giao diện:** API, batch worker, export hoặc truy vấn nội bộ có thể bị gọi trực tiếp.
3. **Join chỉ theo `customerId`:** Có thể ghép người dùng của tenant khác nếu ID tái sử dụng; thêm tenant vào join key.
4. **Dedup chỉ theo `orderId`:** Có thể làm mất bản ghi hợp lệ của tenant khác; chọn khóa ghép.
5. **Group theo `region` nhưng quên tenant:** Có thể cộng chéo dữ liệu nhiều công ty vào một nhóm.
6. **Cache chỉ theo business ID:** Dễ trả kết quả của tenant hoặc vai trò khác; scope cache phải phản ánh quyền.
7. **Không reset transaction/session context khi tái dùng connection:** Có thể khiến request B hoạt động dưới context A.
8. **Cho batch dùng superuser DB:** Có thể vô hiệu hóa chính sách RLS; dùng runtime role có quyền tối thiểu.
9. **Tin RLS GUC khi client được chạy SQL tùy ý:** Client có thể đổi cấu hình tenant nếu có khả năng thực thi SQL; cần ranh giới tin cậy mạnh hơn.
10. **Log payload nhạy cảm khi báo lỗi:** Làm lộ dữ liệu qua hệ thống observability dù API được bảo vệ.
11. **Xuất CSV rồi coi URL là bí mật đủ mạnh:** Quyền tải cần được kiểm tra và URL có thể bị chia sẻ/rò rỉ.
12. **Đếm chung toàn cluster để xác nhận cách ly:** Tổng chung có thể đúng trong khi một tenant bị thiếu và tenant khác bị dư.
13. **Bỏ qua retry/quarantine/DLQ:** Dữ liệu nằm trong queue lỗi vẫn cần quyền truy cập, retention và kiểm soát tenant.
14. **Lạm dụng tài khoản đa tenant cho mọi job:** Tăng phạm vi ảnh hưởng nếu một bước xử lý gặp lỗi hoặc bị khai thác.

## 14. Bài tập tự thực hành

**Bài 1 — Bảo vệ join:** Tạo dữ liệu hai tenant cùng `customerId=C01`. Chạy `JOIN` chỉ theo customer ID và ghi lại số dòng dư/giá trị rò. Sửa bằng điều kiện `tenant_id`, kiểm tra count và sum của từng tenant.

**Bài 2 — Kiểm thử Stream API:** Chạy `TenantScopedPipelineExample`, thêm một đơn ở tenant B có cùng `orderId=O-002` và số tiền lớn. Khẳng định kết quả A không đổi ở cả tuần tự lẫn song song. Sau đó thử actor thiếu `report:read`.

**Bài 3 — PostgreSQL RLS:** Trong môi trường thực hành, tạo schema/role và policy ở mục 7. Thử query thiếu context, context A/B, insert sai tenant và tái dùng connection qua hai transaction. Ghi lại hành vi khi role là table owner và khi bật `FORCE ROW LEVEL SECURITY`.

**Bài 4 — Cache theo quyền:** Thiết kế cache cho `GET /reports/{reportId}` với hai vai trò `REPORT_VIEWER` và `PII_VIEWER` trong cùng tenant. Mô tả cache key, kiểm tra tại thời điểm đọc, thời hạn và invalidation khi quyền bị thu hồi.

**Bài 5 — Batch đa tenant:** Có 1 triệu giao dịch từ 50 tenant, thực hiện chuẩn hóa, dedup, join và tổng hợp theo ngày. Chọn khóa partition, khóa dedup, snapshot, giới hạn tài nguyên theo tenant và chính sách kiểm chứng trước publish. Giải thích cách một worker không thể ghi kết quả sang tenant khác.

**Bài 6 — Streaming và retry:** Sự kiện của A và B có cùng `eventId`, cùng `orderId` nhưng khác số tiền. Thiết kế keyed state, window và sink upsert theo tenant. Kiểm tra event bị gửi lại, đến trễ và job restart không trộn state.

**Bài 7 — Audit và truy vết:** Định nghĩa mẫu audit theo `runId`, `actorId`, `tenantId`, `action`, `decision`, `sourceSnapshot`, `ruleVersion` và số bản ghi đã xử lý. Chỉ rõ trường nào phải che khỏi log chung, đồng thời xây dựng phép đối soát count/sum theo tenant.

## Ghi nhớ

**Tách dữ liệu theo đơn vị thuê** là giữ ranh giới sở hữu từ khóa dữ liệu, truy vấn, join, dedup, grouping đến output, cache, log và tài nguyên xử lý. **Phân quyền** bổ sung câu hỏi ai được đọc hoặc thay đổi những dữ liệu đó, ở độ chi tiết nào và với mục đích gì. Trong Java, cần kiểm tra quyền từ ngữ cảnh đáng tin cậy và giữ tenant trong khóa nghiệp vụ; trong SQL, dùng điều kiện tenant, khóa ngoại ghép, quyền tối thiểu và RLS khi phù hợp.

Với module **DATA_PROCESSING**, bảo mật phải đồng hành cùng chuẩn hóa, lọc, tổng hợp, điều tiết tải, phục hồi và kiểm chứng kết quả. Một pipeline chỉ đáng tin cậy khi nó vừa tạo đúng kết quả **vừa chứng minh được rằng không có dữ liệu hay quyền truy cập của tenant khác xuất hiện ngoài phạm vi được phép**.
