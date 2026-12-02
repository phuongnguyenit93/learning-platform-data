# Hoàn thiện kiểm thử tích hợp, phép đo và hướng dẫn chẩn đoán

Một module MyBatis chưa hoàn tất chỉ vì mapper chạy được ở một lần gọi thủ công. Cần chứng minh tham số và ánh xạ đúng, giao dịch giữ được bất biến khi lỗi, hiệu năng được đo trên workload đại diện và người vận hành có cách điều tra khi hành vi thực tế khác dự kiến.

Bài thuộc chương **Thực hành tổng hợp** của module **MYBATIS**. Mục tiêu là đóng gói ba loại bằng chứng cho một dịch vụ Java/Spring Boot: kiểm thử tích hợp, báo cáo đo và hướng dẫn chẩn đoán. Bài dùng một nghiệp vụ đặt đơn/trừ tồn kho làm ví dụ xuyên suốt; có thể áp dụng cấu trúc tương tự cho module khác.

## 1. Xác định hợp đồng trước khi viết thêm test

Giả định dịch vụ cung cấp:

```java
OrderReceipt placeOrder(long trustedTenantId, PlaceOrderCommand command);
```

Trong đó command chứa danh sách sản phẩm, số lượng và đơn giá đã được nghiệp vụ xác định. Nghiệp vụ:

1. Tạo header đơn hàng và lấy generated id.
2. Trừ tồn kho theo điều kiện còn đủ hàng.
3. Ghi các dòng hàng.
4. Ghi dấu vết tồn kho.
5. Hoàn tất tất cả trong một giao dịch cục bộ do Spring quản lý.

Bảng dữ liệu tương ứng:

| Bảng | Trường chính dùng trong bài |
| --- | --- |
| `inventory` | `tenant_id`, `product_id`, `available` |
| `purchase_order` | `id`, `tenant_id`, `total`, `status` |
| `order_line` | `tenant_id`, `order_id`, `line_no`, `product_id`, `quantity`, `unit_price` |
| `inventory_change` | `tenant_id`, `order_id`, `product_id`, `delta` |

Schema cần có khóa/constraint phù hợp: tồn kho không âm, số lượng dương, quan hệ tenant/order và danh tính dòng. Các migration của project là nguồn định nghĩa schema dùng cho kiểm thử.

Hợp đồng lỗi: nếu một sản phẩm không đủ hàng, service ném `InsufficientStockException` là unchecked exception và toàn bộ giao dịch bị rollback. Mọi thao tác đều giới hạn tenant đáng tin cậy.

Nếu implementation có hợp đồng khác, phải viết rõ rồi kiểm tra theo hợp đồng đó; không sửa kỳ vọng test để che một hành vi chưa được quyết định.

## 2. Ma trận bằng chứng

| Nhóm | Điều cần chứng minh | Bằng chứng phù hợp |
| --- | --- | --- |
| Nạp cấu hình | Đúng mapper, resultMap, plugin, TypeHandler | Khởi tạo context và kiểm tra id trọng yếu |
| Tham số | `@Param` và đường dẫn property nhất quán | Truy vấn với đầu vào đại diện |
| Ánh xạ | Cột, kiểu, null và cấu trúc quan hệ đúng | Đối chiếu DTO với dữ liệu fixture |
| Giao dịch | Nhiều SQL cùng commit/rollback | Đọc database từ phạm vi độc lập |
| SQL động | Các tổ hợp nhánh tạo SQL và kết quả đúng | Ma trận nhánh + kiểm thử database |
| Hiệu năng | Query count, dữ liệu và độ trễ trong ngân sách | Phép đo có manifest và workload |
| Chẩn đoán | Lỗi được nối với thao tác và nguyên nhân | Log/trace mẫu đã xử lý dữ liệu |
| Vận hành | Có thể biết instance đang chạy gì | Tóm tắt cấu hình runtime và smoke test |

Unit test vẫn có ích cho validation, chuẩn hóa hoặc thuật toán ghép DTO. Tuy nhiên, mock mapper không chứng minh XML parse được, SQL đúng dialect hoặc rollback thật có hiệu lực.

## 3. Môi trường tích hợp cần giống điều gì?

Dùng database cùng hệ quản trị, schema/migration và driver tương ứng đường chạy dự kiến. Một database nhúng có cú pháp hoặc semantics khác có thể không kiểm tra đúng identity, kiểu thời gian, khóa và update count.

Có thể dùng container database hoặc môi trường thử được cấp riêng. Cách cấp phát cụ thể tùy project, nhưng cần ghi lại:

- Phiên bản database và JDBC driver.
- Phiên bản MyBatis/MyBatis-Spring và Java.
- Migration version.
- Datasource, transaction manager và executor type.
- Tập mapper XML và TypeHandler/plugin liên quan.
- Dataset/seed dùng cho test.

Không để profile integration âm thầm trỏ vào database thật. Xác minh đối tượng datasource/factory hiệu lực và nhãn đích trước khi chạy các test ghi.

Dữ liệu test nên tổng hợp, cô lập theo lượt/test và có cách dọn. Các task nền, email, thanh toán hoặc webhook phải đi vào môi trường/sink phù hợp nếu chúng tồn tại trong ứng dụng.

## 4. Kiểm thử giao dịch phải nhìn từ ngoài phạm vi ghi

Một test có `@Transactional` ở ngoài có thể làm service tham gia giao dịch test và trì hoãn commit thật tới sau khi method trả về. Rollback cuối test còn có thể che sai lệch của ranh giới production.

Đối với kiểm tra commit/rollback của service:

```text
chuẩn bị fixture trong phạm vi riêng
  -> gọi bean service thật qua Spring
  -> chờ lời gọi trả về hoặc ném lỗi
  -> đọc lại bằng phạm vi độc lập
  -> khẳng định bất biến
```

Không dùng object đang được mapper giữ, cache cục bộ hoặc một id khác null làm bằng chứng commit. Cần quan sát trạng thái database sau ranh giới mà service chịu trách nhiệm.

Nếu test chủ động dùng `TransactionTemplate`, cần chỉ rõ phạm vi chuẩn bị, phạm vi nghiệp vụ và phạm vi xác minh, tránh để chúng vô tình là một giao dịch duy nhất.

## 5. Ví dụ test tích hợp thành công và rollback

Ví dụ dùng JUnit 5, AssertJ, Spring Boot Test và `JdbcTemplate`. Các kiểu `OrderService`, `PlaceOrderCommand`, `OrderItem`, `OrderReceipt`, `InsufficientStockException` là API nghiệp vụ đã triển khai theo hợp đồng ở đầu bài. Command có constructor nhận `List<OrderItem>`; item nhận product id, quantity, `BigDecimal` unit price.

Test không có annotation giao dịch bao ngoài:

```java
@SpringBootTest
@ActiveProfiles("integration")
class OrderServiceIntegrationTest {
    private static final AtomicLong TENANTS = new AtomicLong(100_000L);

    @Autowired
    private OrderService orderService;

    @Autowired
    private JdbcTemplate jdbc;

    private long tenantId;

    @BeforeEach
    void allocateTenant() {
        tenantId = TENANTS.incrementAndGet();
    }

    @AfterEach
    void cleanTenant() {
        jdbc.update("DELETE FROM inventory_change WHERE tenant_id = ?", tenantId);
        jdbc.update("DELETE FROM order_line WHERE tenant_id = ?", tenantId);
        jdbc.update("DELETE FROM purchase_order WHERE tenant_id = ?", tenantId);
        jdbc.update("DELETE FROM inventory WHERE tenant_id = ?", tenantId);
    }

    @Test
    void commitsAllEffects() {
        seedInventory(101L, 10);
        seedInventory(202L, 8);

        OrderReceipt receipt = orderService.placeOrder(
            tenantId, commandForTwoProducts()
        );

        assertThat(receipt.orderId()).isPositive();
        assertThat(receipt.total()).isEqualByComparingTo("80.00");
        assertThat(available(101L)).isEqualTo(8);
        assertThat(available(202L)).isEqualTo(5);

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_order WHERE tenant_id = ?",
            Long.class, tenantId
        );
        Long lineCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM order_line WHERE tenant_id = ?",
            Long.class, tenantId
        );
        Long changeCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM inventory_change WHERE tenant_id = ?",
            Long.class, tenantId
        );
        assertThat(orderCount).isEqualTo(1L);
        assertThat(lineCount).isEqualTo(2L);
        assertThat(changeCount).isEqualTo(2L);
    }

    @Test
    void rollsBackEarlierEffectsWhenSecondProductHasInsufficientStock() {
        seedInventory(101L, 10);
        seedInventory(202L, 1);

        assertThatThrownBy(() -> orderService.placeOrder(
            tenantId, commandForTwoProducts()
        )).isInstanceOf(InsufficientStockException.class);

        assertThat(available(101L)).isEqualTo(10);
        assertThat(available(202L)).isEqualTo(1);
        assertThat(jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_order WHERE tenant_id = ?",
            Long.class, tenantId
        )).isZero();
        assertThat(jdbc.queryForObject(
            "SELECT COUNT(*) FROM order_line WHERE tenant_id = ?",
            Long.class, tenantId
        )).isZero();
        assertThat(jdbc.queryForObject(
            "SELECT COUNT(*) FROM inventory_change WHERE tenant_id = ?",
            Long.class, tenantId
        )).isZero();
    }

    private void seedInventory(long productId, int available) {
        jdbc.update(
            "INSERT INTO inventory (tenant_id, product_id, available) "
                + "VALUES (?, ?, ?)",
            tenantId, productId, available
        );
    }

    private int available(long productId) {
        return jdbc.queryForObject(
            "SELECT available FROM inventory "
                + "WHERE tenant_id = ? AND product_id = ?",
            Integer.class, tenantId, productId
        );
    }

    private PlaceOrderCommand commandForTwoProducts() {
        return new PlaceOrderCommand(List.of(
            new OrderItem(101L, 2, new BigDecimal("10.00")),
            new OrderItem(202L, 3, new BigDecimal("20.00"))
        ));
    }
}
```

Các import tương ứng gồm `AtomicLong`, `List`, `BigDecimal`, annotation JUnit/Spring, `JdbcTemplate` và static assertion AssertJ. Ví dụ giả định database test riêng cho một lượt chạy; bộ cấp tenant bằng `AtomicLong` chỉ cô lập trong cùng JVM, không phải cơ chế cấp định danh phân tán giữa nhiều job CI dùng chung database.

Service cần xử lý sản phẩm theo thứ tự xác định để ca lỗi thứ hai thực sự xảy ra sau một phần thao tác đầu. Nếu contract không bảo đảm thứ tự đó, thiết kế một điểm gây lỗi muộn có kiểm soát trong fixture/test để chứng minh rollback sau khi đã ghi.

Các assertion đếm là bước đầu. Bổ sung đối chiếu từng line, delta, total, status và order id để không bỏ sót dữ liệu ghi nhầm nhưng vẫn đúng số hàng.

## 6. Bổ sung test mapper và kiểu dữ liệu

Ngoài nghiệp vụ trên, kiểm tra các hợp đồng MyBatis quan trọng:

### Tham số và resultMap

- Một bean, nhiều `@Param` và đường dẫn lồng nhau nếu mapper có dùng.
- Tên cột có underscore được gán đúng property theo result map.
- Null hợp lệ, giá trị 0 và chuỗi rỗng không bị nhầm ý nghĩa.
- Enum/JSON/thời gian có TypeHandler được kiểm tra bằng giá trị đại diện.
- Generated key khớp đúng bản ghi, không chỉ khác null.

### SQL động

- Không có điều kiện tùy chọn, chỉ nhánh đầu, chỉ nhánh sau và tổ hợp nhánh.
- Collection null/rỗng/một/nhiều phần tử theo hợp đồng.
- UPDATE không có trường thay đổi nếu API hỗ trợ cập nhật từng phần.
- Các nơi dùng include có alias, dấu phẩy và điểm nối đúng.
- Thứ tự và phân trang không cắt collection khi JOIN.

Có thể kiểm tra `BoundSql` để xem cấu trúc, nhưng nó chưa thực thi JDBC và chưa xác nhận dialect/schema/TypeHandler đầy đủ. Cần các ca tích hợp chọn lọc trên database tương ứng.

Không viết assertion phụ thuộc mọi khoảng trắng của SQL nếu điều cần bảo vệ là điều kiện, số placeholder hoặc kết quả. Test quá bám định dạng làm việc refactor khó hơn mà chưa tăng độ tin cậy.

## 7. Test lỗi và tài nguyên theo cơ chế thực tế

| Cơ chế | Ca cần có |
| --- | --- |
| Giao dịch | Lỗi sau một số SQL thành công, checked/unchecked theo quy tắc rollback |
| Batch | Lỗi giữa nhóm, flush khác commit, generated key sau flush |
| Cursor | Đọc đủ, dừng sớm, consumer lỗi và đóng tài nguyên |
| Lazy loading | Query phát sinh lúc nào, DTO ngoài service có còn truy vấn không |
| Cache | Cache lạnh/ấm, invalidation và dữ liệu đọc sau ghi theo hợp đồng |
| Nhiều datasource | Mapper dùng đúng factory và transaction manager |
| Cạnh tranh | Cập nhật đồng thời, khóa, version hoặc điều kiện bảo vệ |

Không cố kiểm thử mọi tổ hợp framework nếu project không dùng chúng. Chọn các cơ chế thực sự tham gia use case và những rủi ro đã có bằng chứng hoặc tác động rõ.

Một lỗi commit mất phản hồi cần được phân biệt với rollback đã xác nhận. Nếu hệ thống có retry tác vụ ghi, kiểm thử khóa idempotency/đối soát thay vì chỉ kiểm tra “retry gọi lại method”.

## 8. Tạo manifest cho phép đo hiệu năng

Một báo cáo đo cần đủ dữ liệu để người khác chạy lại:

```text
Build: định danh artifact bất biến
Runtime: Java, MyBatis, driver, database
Configuration: executor, pool, timeout, plugin liên quan
Dataset: generator/version/seed, quy mô và phân bố
Workload: use case, tỷ lệ đọc/ghi, concurrency/tốc độ
Boundary: thời gian bắt đầu/kết thúc mỗi phép đo
Warm-up/cache: cách chuẩn bị và trạng thái cần xét
Samples: số mẫu, thời lượng, lỗi và dữ liệu thô đã tổng hợp
```

Dữ liệu tổng hợp phải giữ các đặc tính quan trọng như tenant lệch, tỷ lệ trạng thái, collection lớn và độ rộng hàng. Chỉ cùng số hàng chưa đủ để kế hoạch và ánh xạ có chi phí tương đương.

Không dùng dữ liệu thật chỉ để tiện có khối lượng. Nếu có nhu cầu dữ liệu nguồn thật, giảm thiểu/biến đổi theo mục đích và kiểm soát cả log, dump, trace, artifact đầu ra.

## 9. Đo đúng toàn bộ công việc

Các phép đo tối thiểu theo use case:

| Đối tượng | Cần đo |
| --- | --- |
| API/tác vụ | Độ trễ hoàn tất, throughput, tỷ lệ lỗi |
| Mapper/JDBC | Số lần thực thi, thời gian, hình dạng SQL |
| Pool | Chờ lấy connection, active/pending, thời gian giữ |
| Kết quả | Hàng/cột, số đối tượng và kích thước phản hồi |
| Java | Allocation/GC hoặc CPU profile khi cần giải thích |
| Database | Kế hoạch, số hàng, I/O/lock/wait khi liên quan |

Phải hiểu ranh giới:

- Timer mapper có thể chứa cả chờ pool, execute và mapping.
- JDBC execute chưa chắc đã fetch hết dữ liệu.
- Cursor cần đo quá trình tiêu thụ, không chỉ lúc trả cursor.
- Batch cần tính flush và commit, không chỉ vòng enqueue.
- Lazy loading có thể chạy lúc serialize sau service.
- Cache hit không tương ứng một SQL thực thi ở database.

Không cộng timer cha với các timer con hoặc cộng các percentile để suy ra percentile toàn yêu cầu. Giữ trace đại diện để giải thích đường thực thi và metric tổng hợp để xem xu hướng.

## 10. Đặt tiêu chí hiệu năng trước khi xem kết quả

Tiêu chí cần gắn workload, chẳng hạn:

```text
Với dataset và mức tải đã định nghĩa:
- query count không tăng tuyến tính theo phần tử của trang nếu thiết kế yêu cầu gom;
- độ trễ và tỷ lệ lỗi nằm trong mục tiêu use case;
- không có xu hướng pool pending tăng kéo dài;
- bộ nhớ nằm trong ngân sách và không tăng do giữ kết quả qua các lượt;
- kết quả dữ liệu vẫn đúng.
```

Ngưỡng số cụ thể do project chọn từ yêu cầu và năng lực hệ thống, không lấy một con số chung làm chuẩn cho mọi MyBatis mapper.

So sánh trước/sau trên cùng dữ liệu, đầu vào, tải, log và ranh giới giao dịch. Đổi executor, SQL, commit size và driver cùng lúc sẽ khó kết luận nguyên nhân cải thiện.

Nếu kết quả chỉ đo một máy, một dataset hoặc một mức tải, nêu giới hạn đó. Không biến một benchmark local thành cam kết production mà chưa có bước kiểm chứng phù hợp.

## 11. Mẫu báo cáo ngắn nhưng có bằng chứng

Một báo cáo có thể theo cấu trúc:

```text
Vấn đề:
  Use case nào, tác động và điều kiện xuất hiện.

Hợp đồng:
  Kết quả cần giữ, phạm vi tenant, giao dịch và phân trang.

Phương pháp:
  Manifest, workload, điểm đo và các giới hạn.

Kết quả:
  Số mẫu, p50/p95, throughput, lỗi, query count, dữ liệu/bộ nhớ đã đo.

Giải thích:
  Trace/kế hoạch/profile hỗ trợ kết luận nào.

Quyết định:
  Thay đổi được chọn, trade-off và phạm vi áp dụng.
```

Không điền số giả để bảng có vẻ hoàn chỉnh. Nếu chưa đo byte truyền hoặc retained heap, nêu chưa đo và không rút kết luận dựa trên đại lượng đó.

Bảng kết quả nên phân biệt dữ liệu quan sát và giả thuyết giải thích. Ví dụ “JDBC execution count giảm” là quan sát; “mạng là nút thắt chính” cần thêm bằng chứng thời gian/đường truyền.

## 12. Viết hướng dẫn chẩn đoán theo triệu chứng

Runbook nên dẫn tới hành động kiểm tra cụ thể:

| Triệu chứng | Bằng chứng cần lấy | Kiểm tra đầu tiên |
| --- | --- | --- |
| Không tìm thấy statement | Id đầy đủ, factory, tài nguyên artifact | Namespace/id, mapperLocations, scan |
| Getter/parameter không tồn tại | Property, class thực tế, chữ ký method | `@Param`, đường dẫn bean và nhánh SQL |
| Không ánh xạ được giá trị | Cột/property/type/cause | ResultMap, setter/constructor, TypeHandler |
| SQL chỉ lỗi với vài đầu vào | SQL cuối, trạng thái nhánh | WHERE/SET/IN, include, alias, dialect |
| Query lặp theo số phần tử | Count theo trace và kích thước trang | Nested select, vòng lặp mapper, lazy loading |
| Chờ connection | Pool wait, active/pending, thời gian giữ | Giao dịch dài, server capacity, rò rỉ |
| Lỗi ở flush/commit | Phase, batch group, JDBC cause | Count/next exception, kết quả giao dịch |
| Khác giữa replica | Build và tóm tắt runtime | Nguồn cấu hình, artifact, datasource binding |

Mỗi mục nên nói rõ ai/cơ chế nào có thể lấy bằng chứng, nơi xem và điều gì chưa thể kết luận. Không chỉ ghi “xem log” hoặc “restart thử”.

Restart có thể làm mất trạng thái cần điều tra hoặc giảm triệu chứng tạm thời mà không giải thích nguyên nhân. Nếu có bước khôi phục theo quy trình hệ thống, cần giữ bằng chứng tối thiểu trước và xác minh sau.

## 13. Đọc chuỗi nguyên nhân trong runbook

Một ngoại lệ có thể đi qua Spring, MyBatis và JDBC. Hướng dẫn cần nhắc:

- Đọc wrapper ngoài để biết nghiệp vụ/statement.
- Theo `getCause()` để tìm cơ chế thất bại.
- Kiểm tra `SQLException.getNextException()` khi có JDBC/batch.
- Xem suppressed exception để biết lỗi đóng/rollback nhưng không mặc định đó là lỗi chính.
- Lấy SQLState/vendor code khi có, không chỉ tên exception ngoài cùng.

Thông báo lỗi có thể chứa dữ liệu thật. Runbook phải hướng dẫn thu bản ghi có phạm vi phù hợp, giữ trace id và mã lỗi mà không sao chép payload tùy tiện.

Khi bọc ngoại lệ trong ứng dụng, giữ `cause`. Khi logging, không chỉ ghi `getMessage()` rồi làm mất stack trace và quan hệ nguyên nhân cần thiết.

## 14. Xác minh sau triển khai

Bộ bàn giao nên có smoke test nhỏ:

1. Xác nhận build/artifact của các instance mục tiêu.
2. Kiểm tra factory, datasource, template và transaction manager trọng yếu.
3. Xác nhận các statement/result map/handler/plugin cần thiết.
4. Xác minh database/schema/migration tương thích.
5. Chạy truy vấn canary đại diện cho tham số và mapping.
6. Theo dõi độ trễ, lỗi, pool và truy vấn trong cửa sổ sau deploy.

`SELECT 1` chỉ chứng minh một đường thực thi đơn giản. Nó chưa xác nhận XML nghiệp vụ, quyền bảng hay TypeHandler.

Không thử ghi trên dữ liệu thật rồi coi rollback là bảo đảm mọi tác dụng phụ đều biến mất. Nếu cần canary ghi, nó phải là quy trình riêng với dữ liệu, quyền, phạm vi và đối soát đã thiết kế.

## 15. Bộ đầu ra để người khác tiếp tục được

Hoàn thiện các nội dung trong cấu trúc dự án hiện có:

- Test tích hợp và fixture/generator có thể chạy lại.
- Manifest môi trường/dữ liệu/phép đo.
- Báo cáo kết quả có số liệu thật và giới hạn.
- Runbook theo triệu chứng, kèm ví dụ log/trace đã xử lý dữ liệu.
- Danh mục cấu hình runtime và smoke test sau deploy.

Không cần tạo nhiều tài liệu rời nếu repository đã có vị trí chuẩn. Mục tiêu là người khác tìm được, tái hiện được và hiểu phạm vi bằng chứng.

Bảo đảm artifact kiểm thử, dump và log không giữ dữ liệu ngoài chính sách. Dọn tài nguyên/tác vụ thử cũng là một phần của việc hoàn tất.

## 16. Checklist hoàn thành module thực hành

1. Test đi qua mapper và database thật của môi trường thử, không chỉ mock.
2. Hợp đồng tham số, result map, kiểu dữ liệu và SQL động có ca đại diện.
3. Commit/rollback được xác minh ngoài phạm vi ghi và cả đường lỗi muộn.
4. Các cơ chế thực sự dùng như batch/cursor/cache có kiểm thử vòng đời phù hợp.
5. Phép đo ghi rõ workload, cache/warm-up, ranh giới và số mẫu.
6. Kết luận hiệu năng nối được số query, dữ liệu và thời gian toàn yêu cầu.
7. Runbook dẫn từ triệu chứng tới bằng chứng và bước kiểm tra cụ thể.
8. Sau deploy có cách xác minh cấu hình hiệu lực và hành vi canary.

Một phần truy cập dữ liệu MyBatis hoàn thiện không chỉ chứa SQL đúng. Nó còn có bằng chứng về tính đúng, số đo giải thích được và hướng dẫn đủ cụ thể để điều tra khi môi trường, dữ liệu hoặc tải thay đổi.