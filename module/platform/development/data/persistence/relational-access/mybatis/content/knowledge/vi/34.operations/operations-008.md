# Xác minh cấu hình đang chạy sau triển khai

Một bản triển khai có thể sử dụng đúng artifact nhưng sai datasource, thiếu mapper XML, nhận profile ngoài dự kiến hoặc chạy với executor và timeout khác cấu hình đã review. Việc tệp YAML trong repository đúng không chứng minh cấu hình hiệu lực trong tiến trình đang chạy cũng đúng.

Bài học thuộc chương **Vận hành** của module **MYBATIS**. Mục tiêu là xác minh cấu hình từ artifact và đối tượng runtime đến hành vi truy cập database, theo từng instance và từng `SqlSessionFactory`. Phạm vi bao gồm Mapper, ánh xạ, TypeHandler, giao dịch, cache, batch và tích hợp Spring Boot.

## 1. Bốn lớp bằng chứng cần đối chiếu

| Lớp | Cần biết | Ví dụ |
| --- | --- | --- |
| Phiên bản triển khai | Tiến trình đang chạy mã nào? | Build id, commit, image/artifact digest |
| Đầu vào cấu hình | Tiến trình nhận nguồn nào? | Profile, biến môi trường, cấu hình ngoài, phiên bản secret |
| Cấu hình hiệu lực | Đối tượng đã khởi tạo dùng giá trị nào? | Executor type, timeout, factory, pool |
| Hành vi thực tế | Luồng mapper kết nối và ánh xạ đúng không? | Smoke test đọc dữ liệu kiểm chứng |

Không lớp nào tự thay thế hoàn toàn lớp khác. Một biến môi trường có giá trị đúng nhưng không được bind vào datasource tự tạo vẫn không có tác dụng. Ngược lại, một smoke test quá đơn giản có thể thành công dù các mapper nghiệp vụ vẫn thiếu.

Quy trình tốt là nối các bằng chứng bằng cùng deployment id, instance id và factory/datasource tương ứng.

## 2. Xác định đúng phiên bản và phạm vi đang kiểm tra

Trước khi đọc cấu hình, xác nhận:

- Build/image/artifact của instance đúng bản được triển khai.
- Thời điểm khởi động và deployment revision phù hợp.
- Replica nào đã cập nhật, replica nào còn bản cũ trong rollout.
- Worker, scheduler hoặc ứng dụng phụ có triển khai riêng hay không.

Một phản hồi API thành công qua load balancer có thể đến từ một replica cũ. Cần kiểm tra theo instance hoặc có cách gắn phiên bản vào telemetry để biết lần kiểm tra đã đi qua đâu.

Không chỉ so tên tag như `latest` hoặc tên tệp JAR. Định danh bất biến như artifact digest/build id giúp xác minh chắc chắn hơn.

Sau rollout, sự khác nhau giữa replica có thể là bình thường trong khoảng chuyển tiếp nhưng phải phù hợp kế hoạch. Nếu trạng thái đó kéo dài ngoài dự kiến, cần phát hiện trước khi kết luận “triển khai xong”.

## 3. Phân biệt cấu hình dự định và cấu hình hiệu lực

Trong Spring Boot, cấu hình có thể đến từ tệp đi kèm, profile, cấu hình ngoài, biến môi trường, tham số khởi động hoặc code tự tạo bean. Thứ tự áp dụng và cơ chế binding cần được hiểu theo project và phiên bản đang dùng.

Ví dụ repository có:

```yaml
mybatis:
  configuration:
    default-executor-type: SIMPLE
    default-statement-timeout: 3
```

Nhưng một `SqlSessionTemplate` được tạo riêng với executor BATCH có thể khiến mapper gắn vào template đó thực thi khác với suy luận chỉ từ giá trị mặc định của `Configuration`.

Tương tự, project tự tạo nhiều datasource/factory có thể không dùng cấu hình `spring.datasource` hoặc `mybatis.configuration` cho tất cả bean. Phải xác minh đối tượng thực tế, không chỉ in tệp properties rồi coi đó là trạng thái cuối.

Một danh mục dự kiến nên mô tả các giá trị quan trọng và nơi chúng phải xuất hiện, chẳng hạn:

```text
UserMapper -> userSqlSessionFactory -> userDataSource -> primary
ReportMapper -> reportSqlSessionFactory -> reportDataSource -> reporting
```

Tên bean chỉ là nhãn. Cần kiểm tra quan hệ gắn thật giữa mapper, factory, datasource và transaction manager.

## 4. Kiểm tra tài nguyên mapper trong artifact

Mapper XML phải có trong artifact runtime và được tập `mapperLocations` hoặc cấu hình MyBatis tương ứng thu thập.

Các lỗi thường chỉ lộ sau đóng gói:

- XML không được copy vào output/JAR.
- Pattern đường dẫn phù hợp local nhưng không phù hợp cấu trúc đóng gói.
- Bản mapper cũ còn trong dependency hoặc artifact khác.
- Hai module cung cấp trùng namespace và statement id.
- Interface đúng phiên bản nhưng XML thuộc phiên bản khác.

Kiểm tra artifact được triển khai, không chỉ thư mục mã nguồn. Sau đó xác minh những statement quan trọng đã được đăng ký trong factory đúng.

Không chỉ đếm tổng số tên statement rồi so với một số mong đợi. MyBatis có thể quản lý cả định danh đầy đủ và tên rút gọn; các API liệt kê còn có thể kích hoạt phân giải khai báo đang chờ. Một con số tổng không chứng minh mỗi mapper cần thiết đã sẵn sàng.

Danh sách id đầy đủ cho các statement trọng yếu là bằng chứng rõ hơn, ví dụ:

```text
com.example.user.UserMapper.findById
com.example.user.UserMapper.insert
com.example.order.OrderMapper.findPage
```

## 5. Thu bản tóm tắt Configuration từ runtime

Ví dụ Java dưới đây tạo bản tóm tắt giá trị MyBatis mà không đọc credential hoặc in connection URL:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;

public final class MyBatisRuntimeSummary {
    private MyBatisRuntimeSummary() {
    }

    public static Map<String, Object> summarize(
            SqlSessionFactory factory,
            List<String> requiredStatements) {
        Configuration config = factory.getConfiguration();
        Map<String, Object> result = new LinkedHashMap<>();

        result.put("defaultExecutorType", config.getDefaultExecutorType());
        result.put("defaultStatementTimeoutSeconds",
            config.getDefaultStatementTimeout());
        result.put("defaultFetchSize", config.getDefaultFetchSize());
        result.put("mapUnderscoreToCamelCase",
            config.isMapUnderscoreToCamelCase());
        result.put("cacheEnabled", config.isCacheEnabled());
        result.put("localCacheScope", config.getLocalCacheScope());
        result.put("databaseId", config.getDatabaseId());
        result.put("configuredLogImpl",
            config.getLogImpl() == null
                ? "auto"
                : config.getLogImpl().getName());
        result.put("interceptors", config.getInterceptors().stream()
            .map(plugin -> plugin.getClass().getName())
            .toList());

        Map<String, Boolean> statements = new LinkedHashMap<>();
        for (String statementId : requiredStatements) {
            statements.put(statementId, config.hasStatement(statementId));
        }
        result.put("requiredStatements", statements);
        return result;
    }
}
```

Ví dụ dùng Java hỗ trợ `Stream.toList()`. Trong project Java cũ hơn, dùng cách thu thập danh sách tương ứng.

`hasStatement(statementId)` có thể làm MyBatis hoàn tất phân giải các khai báo còn chờ, nên lỗi cấu hình có thể được ném ra thay vì chỉ trả false. Với bước kiểm chứng sau khởi tạo, điều đó cũng là tín hiệu cần xử lý. Không nuốt lỗi rồi báo trạng thái tổng là thành công.

Các giới hạn của bản tóm tắt:

- Giá trị mặc định không phản ánh mọi override ở từng statement/template/session.
- `logImpl` chưa cấu hình rõ có thể là auto-detection; null không có nghĩa là logging bị tắt.
- Có statement chưa chứng minh SQL chạy đúng trên schema hiện tại.
- Danh sách interceptor cho biết lớp đã gắn, chưa xác nhận mọi thuộc tính bên trong plugin.
- Thông tin không tự chứng minh mapper dùng factory mà bạn đang kiểm tra.

Vì vậy, bản tóm tắt cần gắn với tên factory và bước kiểm tra quan hệ bean/hành vi.

## 6. Kiểm tra override ở statement và session

Một số cấu hình có nhiều mức:

| Nội dung | Cần kiểm tra thêm ngoài mặc định |
| --- | --- |
| Timeout | Thuộc tính trên mapped statement, transaction timeout và driver |
| Fetch size | Thuộc tính từng SELECT và khả năng driver |
| Executor type | Template hoặc session được mở với lựa chọn riêng |
| Cache | Cache namespace, `useCache`, `flushCache`, giao dịch và provider |
| Lazy loading | `fetchType` ở association/collection và các trigger liên quan |
| TypeHandler | Handler cho loại Java/JDBC và mapping cụ thể |
| Database-specific SQL | `databaseIdProvider` và statement được chọn |

Ví dụ mặc định SIMPLE không chứng minh tác vụ batch không dùng `openSession(ExecutorType.BATCH)` hoặc template batch riêng. Mặc định timeout 3 giây cũng không phải deadline chắc chắn của toàn yêu cầu.

Với statement trọng yếu, có thể kiểm tra metadata của `MappedStatement` tương ứng, rồi chạy smoke test cho nhánh SQL cần thiết. Với TypeHandler tùy chỉnh, kiểm chứng một giá trị đại diện thường rõ hơn việc chỉ biết class handler có trong registry.

Không dùng bản dump toàn bộ đối tượng cấu hình làm giải pháp mặc định. Nó dễ chứa thông tin không cần thiết, khó đọc và có thể làm lộ dữ liệu kết nối qua các đối tượng tham chiếu.

## 7. Xác minh datasource và database thực tế

Tên cấu hình `primary` không bảo đảm connection đang tới đúng server/schema. Cần bằng chứng từ kết nối thực tế hoặc truy vấn kiểm chứng phù hợp hệ quản trị.

Ví dụ PostgreSQL cho một tài khoản được phép chạy:

```sql
SELECT current_database(),
       current_schema(),
       current_user,
       pg_is_in_recovery();
```

Thông tin này có thể giúp xác định database, schema, role và trạng thái recovery của server. Nó không thay thế mọi kiểm tra topology; proxy, failover và routing có thể làm đường kết nối thay đổi theo thời điểm.

Không xuất nguyên connection URL nếu nó có thể chứa credential hoặc tham số nhạy cảm. Có thể công bố một nhãn đích đã được chuẩn hóa và xác minh, còn chi tiết hạ tầng nằm trong kênh quản trị được phép.

Nếu dùng datasource routing theo tenant/luồng hoặc read/write splitting, cần kiểm tra các đường thực thi đại diện, không chỉ một connection lấy trực tiếp từ bean gốc. Query kiểm chứng nên đi qua cấu hình mà mapper thực sự sử dụng.

Với nhiều datasource, xác minh cả transaction manager tương ứng. Mapper đọc đúng database nhưng giao dịch quản lý nhầm datasource vẫn có thể tạo lỗi commit/rollback hoặc tính nguyên tử không như dự kiến.

## 8. Pool và timeout cần đọc từ đối tượng đang chạy

Các giá trị quan trọng gồm:

- Loại datasource/pool thực tế.
- Trần connection và chính sách connection rỗi.
- Thời gian chờ lấy connection.
- Các giới hạn vòng đời và kiểm tra connection nếu project sử dụng.
- Số pool/replica đang cùng chia một ngân sách database.

Cấu hình dự kiến phải khớp trạng thái runtime. Nếu pool có cơ chế cập nhật động, cần biết giá trị tại thời điểm kiểm tra và nguồn thay đổi đó.

Đừng nhầm:

```text
timeout lấy connection
≠ statement timeout
≠ transaction timeout
≠ socket timeout
≠ deadline toàn request
```

Đơn vị cũng có thể khác giữa cấu hình: một số thuộc tính pool dùng mili giây, trong khi timeout statement MyBatis dùng giây. Bản tóm tắt nên ghi rõ đơn vị để tránh đọc nhầm.

Sau khi tăng replica hoặc rollout có phần chồng lấn old/new, tổng connection tối đa có thể tăng dù pool mỗi instance không đổi. Xác minh cấu hình sau deploy cần xét cả topology, không chỉ một JVM.

## 9. Logging, plugin và TypeHandler phải có hiệu lực thật

Sau triển khai, kiểm tra:

- Log đang đi qua adapter/backend dự kiến.
- Logger mapper có đúng level và không bị bật DEBUG/TRACE ngoài phạm vi.
- Trace id được gắn đúng và không bị mất khi chuyển luồng.
- Plugin phân trang, tracing hoặc kiểm tra tenant được gắn đúng factory và thứ tự cần thiết.
- TypeHandler tùy chỉnh đọc/ghi đúng dữ liệu đại diện.

Một plugin có trong dependency chưa chắc đã được đăng ký. Một TypeHandler có annotation cũng chưa chắc được scan bởi factory tự tạo. Cần kiểm tra cấu hình hiệu lực và hành vi cụ thể.

Nếu có nhiều plugin cùng sửa SQL, smoke test nên bao phủ đường kết hợp cần dùng, chẳng hạn phân trang cùng điều kiện tenant. Từng plugin hoạt động độc lập không chứng minh tổ hợp có cùng kết quả.

Không bật log toàn bộ tham số để xác minh routing hoặc handler nếu có cách kiểm chứng ít dữ liệu hơn. Dùng dữ liệu canary đã định nghĩa và sự kiện chẩn đoán có phạm vi phù hợp.

## 10. Smoke test phải đại diện hơn SELECT 1

`SELECT 1` có thể chứng minh một đường kết nối và thực thi đơn giản hoạt động. Nó chưa xác nhận mapper nghiệp vụ, schema, quyền truy cập bảng, TypeHandler hoặc result map.

Một bộ smoke test có thể gồm:

| Bài kiểm tra | Bằng chứng nhận được |
| --- | --- |
| Statement trọng yếu được đăng ký | Mapper XML/annotation đã được nạp vào factory |
| Đọc bản ghi canary hoặc truy vấn nhỏ được thiết kế | Schema, quyền đọc và mapping đại diện |
| Một nhánh SQL động có tham số | Hợp đồng `@Param`, tạo SQL và bind |
| Chuyển kiểu đặc thù | TypeHandler/resultMap liên quan |
| Đường read/write hoặc tenant đại diện | Routing và factory binding |
| Kiểm tra migration version | Mức schema tương thích bản ứng dụng |

Không tự thử ghi rồi rollback trên dữ liệu thật như thể mọi tác dụng phụ đều được đảo lại. Sequence, trigger, hệ ngoài và semantics database có thể tạo hiệu ứng khác. Nếu cần kiểm chứng ghi, dùng quy trình canary đã thiết kế với dữ liệu/phạm vi được phép và điều kiện dọn dẹp rõ ràng.

Smoke test cần nhẹ và có giới hạn; không biến mỗi lần deploy thành quét toàn bảng hoặc chạy báo cáo nặng. Nó cũng không thay bộ kiểm thử đầy đủ trước triển khai.

## 11. Dùng fingerprint cấu hình đã được chuẩn hóa

Với nhiều replica, có thể tạo bản tóm tắt an toàn rồi tính fingerprint để phát hiện lệch cấu hình.

Ví dụ các trường được chọn:

```json
{
  "buildId": "build-example",
  "factoryRole": "primary",
  "defaultExecutorType": "SIMPLE",
  "statementTimeoutSeconds": 3,
  "localCacheScope": "SESSION",
  "requiredMapperSetVersion": "mapper-set-example",
  "databaseTargetLabel": "orders-primary"
}
```

Trước khi hash, cần chuẩn hóa thứ tự trường và biểu diễn giá trị để cùng cấu hình cho cùng kết quả. Chỉ so fingerprint trong cùng định nghĩa/schema bản tóm tắt.

Không đưa password/token vào fingerprint rồi coi hash là một cách công bố credential an toàn. Nếu cần xác minh secret đã xoay đúng, dùng secret version/reference phù hợp cơ chế quản lý, không in hay băm giá trị để lan truyền qua log.

Fingerprint phát hiện khác biệt trong những trường đã chọn. Nó không chứng minh cấu hình còn lại đúng và không thay smoke test. Một giá trị bị bỏ khỏi bản tóm tắt sẽ không được phát hiện bằng hash đó.

## 12. Trình tự kiểm tra sau rollout

1. Xác nhận phiên bản bất biến của mọi nhóm instance cần phục vụ.
2. Ghi nhận profile/cấu hình ngoài và phiên bản tham chiếu cần thiết.
3. Thu tóm tắt runtime theo từng factory, datasource và template liên quan.
4. Kiểm tra statement/result map/handler/plugin trọng yếu theo danh mục dự kiến.
5. Xác minh database/schema/role và phiên bản migration bằng đường truy cập phù hợp.
6. Chạy smoke test canary với phạm vi nhỏ.
7. Quan sát error rate, độ trễ, pool, query và giao dịch trong cửa sổ sau deploy.
8. So sánh giữa replica và với tiêu chí chấp nhận, rồi ghi kết luận.

Một bước không kết luận được phải được ghi rõ. Không biến “không tìm thấy dữ liệu kiểm chứng” thành PASS chỉ vì tiến trình vẫn sống.

Readiness/liveness và kiểm tra sau deploy có vai trò khác nhau. Một readiness check nên phù hợp mục tiêu nhận traffic và giới hạn chi phí; không nhét mọi kiểm tra nặng hoặc phá hủy vào health endpoint được gọi thường xuyên.

## 13. Khi phát hiện cấu hình lệch

Ví dụ một replica có executor hoặc datasource ngoài dự kiến:

- Giữ bằng chứng: instance, build id, tóm tắt runtime, nguồn cấu hình và mốc thời gian.
- Xác định phạm vi ảnh hưởng: một bean, một replica hay toàn bộ deployment.
- Đối chiếu override, cấu hình tự tạo bean và artifact thực tế.
- Chọn sửa cấu hình, thay artifact hoặc rollback theo quy trình triển khai của hệ thống.
- Sau thay đổi, chạy lại các bước kiểm chứng liên quan và quan sát dữ liệu/giao dịch nếu có ảnh hưởng.

Không sửa nóng một giá trị rồi quên cập nhật nguồn quản lý cấu hình. Lần restart hoặc deploy sau có thể đưa sai lệch quay lại.

Nếu replica đã ghi vào sai đích hoặc dùng schema không tương thích, việc khôi phục cấu hình chưa đủ kết thúc sự cố. Cần đánh giá dữ liệu đã bị tác động và quy trình đối soát phù hợp.

## 14. Checklist kết luận triển khai

- Đúng artifact và đúng tập replica mục tiêu.
- Nguồn cấu hình, profile và phiên bản tham chiếu được xác nhận.
- Mapper/factory/datasource/transaction manager gắn đúng.
- Cấu hình runtime quan trọng khớp dự kiến, gồm các override.
- Mapper resource, plugin và TypeHandler cần thiết hoạt động.
- Đích database/schema/role và migration tương thích.
- Smoke test đại diện thành công trong phạm vi được thiết kế.
- Metric/log/trace sau deploy không cho thấy lệch hành vi.

Xác minh cấu hình sau triển khai là so sánh điều dự định với đối tượng và hành vi thật của tiến trình. Với MyBatis, đi từ artifact tới factory, mapper rồi tới database giúp phát hiện các lỗi mà một tệp cấu hình đúng hoặc một health check đơn giản chưa thể chứng minh.