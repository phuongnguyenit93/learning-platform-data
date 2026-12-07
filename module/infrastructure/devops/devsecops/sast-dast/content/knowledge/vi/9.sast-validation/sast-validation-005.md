# Kiểm tra điều kiện cấu hình làm thay đổi khả năng khai thác

Một báo cáo SAST chỉ ra dữ liệu chưa tin cậy đi vào một lời gọi nguy hiểm, nhưng developer trả lời: “Đoạn mã đó chỉ chạy khi bật feature flag; production đang tắt.” Nhận định này **có thể thay đổi mức độ phơi nhiễm hiện tại**, song chưa đủ để kết luận cảnh báo sai hoặc lỗ hổng không còn tồn tại. Feature flag có thể khác nhau giữa môi trường, bị ghi đè khi triển khai, bật cho một phần người dùng, hoặc chính nhánh mã khác cũng gọi đến sink.

Ngược lại, một rule SAST có thể cảnh báo với giả định phương thức gọi dữ liệu raw, trong khi cấu hình hoặc implementation thực tế của thư viện luôn tham số hóa truy vấn. Khi ấy, xác minh điều kiện chạy có thể giúp loại bỏ **false positive** có căn cứ. Mục tiêu của bước kiểm chứng là phân biệt **mẫu mã rủi ro**, **đường đi có thể thực thi**, **khả năng tác nhân khai thác**, **biện pháp kiểm soát** và **bằng chứng của đúng phiên bản triển khai**.

Bài thuộc chương **Kiểm chứng SAST** của module **DEVSECOPS_SAST_DAST**. Nội dung hướng dẫn kiểm tra các điều kiện cấu hình làm thay đổi khả năng khai thác, đọc và xác minh kết quả từ **Semgrep/CodeQL**, xử lý cảnh báo sai, sử dụng kiểm thử động **OWASP ZAP** trong môi trường cho phép, và đưa những kiểm chứng này vào **CI/CD**.

**Sau bài học, bạn có thể:**

- Xác định các điều kiện cần để một đường dữ liệu SAST thực sự trở thành lỗi có thể khai thác trong một môi trường cụ thể.
- Lập bản đồ cấu hình hiệu lực (*effective configuration*) từ profile, biến môi trường, feature flag, build option, hạ tầng và kiểm soát mạng.
- Phân biệt “đường mã chưa kích hoạt”, “đã được giảm thiểu”, “đã xác minh không thể khai thác ở môi trường này” và “cảnh báo sai”.
- Thu thập bằng chứng về phiên bản artifact, cấu hình, quyền truy cập, đường thực thi, kiểm soát bù và những yếu tố chưa biết.
- Viết kiểm thử cho các cấu hình bật/tắt, tránh bỏ sót trường hợp khi rollout thay đổi và gắn điều kiện này với quality gate CI/CD.

> **Nguyên tắc:** Điều kiện cấu hình làm thay đổi **khả năng tiếp cận hoặc mức ảnh hưởng** của một lỗ hổng. Sự im lặng của SAST hoặc DAST và một dòng cấu hình trong repository không đủ để chứng minh rằng hệ thống đang chạy là an toàn.

## 1. Phân biệt bốn câu hỏi khi xác minh SAST

Một finding SAST thường chỉ ra vị trí code, rule, loại rủi ro, đôi khi có đường đi từ **source** đến **sink**. Muốn kết luận cần trả lời lần lượt:

| Câu hỏi | Nội dung cần chứng minh | Ví dụ |
|---|---|---|
| **Mã có mẫu lỗi không?** | Luồng dữ liệu nguy hiểm và cách sink xử lý dữ liệu | Ghép `request.getParameter("code")` vào câu SQL |
| **Mã đó có được triển khai/thực thi không?** | Target build, Spring profile, bean, route, feature flag, runtime branch | Controller chỉ được tạo khi bật `features.legacy-report-enabled` |
| **Tác nhân có thể đi tới sink không?** | Điểm vào, network exposure, xác thực, phân quyền, điều kiện nghiệp vụ | Endpoint có thể gọi từ internet với tài khoản buyer? |
| **Có kiểm soát hiệu quả ở điểm nguy hiểm không?** | Parameter binding, allowlist, quyền theo đối tượng, network policy, bản vá thư viện, giới hạn runtime | Driver thực sự bind tham số hoặc API phía server giới hạn lựa chọn dữ liệu |

Một câu trả lời “không” ở câu thứ hai hoặc thứ ba **có thể làm giảm khả năng khai thác trong môi trường đang kiểm tra**, nhưng không tự biến mã nguy hiểm thành an toàn. Cấu hình có thể được thay đổi ở một lần phát hành khác, hoặc có một đường vào khác chưa được xem xét.

### Khả năng khai thác không phải một cờ boolean duy nhất

Sơ đồ phụ thuộc minh họa:

```mermaid
flowchart TD
    A["Finding SAST: source → sink đáng ngờ"] --> B{"Mã nằm trong artifact/target?"}
    B -->|Không| C["Chưa áp dụng trong artifact này; kiểm tra các target khác"]
    B -->|Có| D{"Nhánh/bean/flag được kích hoạt?"}
    D -->|Không| E["Chưa kích hoạt tại snapshot cấu hình"]
    D -->|Có hoặc chưa rõ| F{"Attacker đi tới source và sink?"}
    F -->|Không| G["Hiện chưa thấy đường khai thác; xác minh ranh giới"]
    F -->|Có hoặc chưa rõ| H{"Kiểm soát bảo mật chặn điều kiện lỗi?"}
    H -->|Có bằng chứng| I["Giảm thiểu hoặc false positive theo nguyên nhân"]
    H -->|Không / chưa rõ| J["Tiếp tục xác minh, ưu tiên sửa"]
```

Sơ đồ này là **quy trình đánh giá bằng chứng**, không phải thuật toán tự động khẳng định exploitable/không exploitable. Một nhánh chưa rõ phải được ghi là **Unknown / Needs verification**; không được ngầm đổi sang “không”.

## 2. Những lớp cấu hình có thể thay đổi điều kiện khai thác

| Lớp điều kiện | Ví dụ | Ảnh hưởng tới kết quả SAST | Kiểm chứng cần làm |
|---|---|---|---|
| **Build/compile** | Profile Maven/Gradle, macro `#ifdef`, target, generated code | Mã có thể không nằm trong artifact, hoặc câu lệnh được biên dịch khác nhau | Kiểm tra commit, build command, build profile, artifact và source được extract |
| **Khởi tạo ứng dụng** | Spring `@Profile`, `@ConditionalOnProperty`, bean autoconfiguration | Controller/service có thể có hoặc không được tạo khi ứng dụng khởi động | Xác minh profile và thuộc tính **hiệu lực lúc startup**, trạng thái bean, route |
| **Feature flag lúc chạy** | Hệ thống remote flag, tỉ lệ rollout theo user/tenant | Một số người dùng hoặc request đi vào nhánh rủi ro; trạng thái có thể đổi không qua deploy | Ghi phiên bản flag, scope, rollout, quyền thay đổi và lịch sử |
| **Điểm vào / mạng** | Ingress, API gateway, security group, firewall, load balancer | Sink có tồn tại nhưng không nhất thiết bị truy cập từ internet | Kiểm tra topology và policy thực tế của đúng môi trường, đường đi nội bộ |
| **Xác thực / phân quyền** | Spring Security filter chain, method security, role, tenant, ownership | Cùng route nhưng nhóm người dùng có đường đi khác nhau | Test bằng tài khoản với quyền và quan hệ dữ liệu khác nhau |
| **Cấu hình thư viện** | JDBC prepared mode, parser XML, Jackson polymorphism, template escaping | Tên API tương tự nhưng ngữ nghĩa an toàn khác theo cấu hình | Kiểm tra provider, phiên bản, tham số thực tế và test hành vi |
| **Môi trường thực thi** | JDK, framework, dependency versions, sandbox, quyền hệ điều hành | Khác biệt bản vá, classpath, quyền file/network, gadget khả dụng | Đối chiếu SBOM/dependency và quyền của artifact đang chạy |
| **Kiểm soát bên ngoài** | Egress policy, WAF, proxy, CSP, rate limit | Có thể hạn chế đường khai thác hoặc tác động của lỗi | Xác minh cơ chế áp dụng, phạm vi bao phủ, đường bypass và monitoring |
| **Trạng thái nghiệp vụ** | Đơn hàng đã duyệt, chủ sở hữu resource, hạn thanh toán | Lỗi chỉ lộ khi dữ liệu ở trạng thái nhất định | Tạo dữ liệu test và kiểm thử luồng trước/sau chuyển trạng thái |

**Cảnh giác với sự khác biệt theo môi trường:** Staging có thể bật debug hoặc mock authentication, còn production dùng nhiều replica với cấu hình khác nhau. Một lần test trên staging không xác nhận chắc chắn cấu hình production và ngược lại.

### Mã nguồn khác với cấu hình hiệu lực

Một tệp như `application-prod.yml` chỉ là **một nguồn cấu hình được khai báo**. Giá trị cuối cùng có thể còn đến từ:

- Base configuration, profile-specific configuration, biến môi trường, system properties hoặc tham số command line.
- Kubernetes ConfigMap/Secret, Helm values, image environment, deployment manifest và nguồn cấu hình tập trung.
- Hệ thống feature flag thay đổi trong thời gian chạy, kể cả rollout theo tenant, nhóm người dùng hoặc request.
- Startup arguments, default trong code, cấu hình framework/thư viện và tùy chọn được nạp qua bean.
- Những phiên bản pod/instance khác nhau khi đang rolling deployment hoặc blue-green deployment.

**Không ghi đè mặc định trong đầu bằng suy đoán.** Cần tra độ ưu tiên và cách gộp thuộc tính của framework/phiên bản đang dùng, sau đó xác nhận **effective value** tại đúng instance và thời điểm kiểm chứng.

Để không lộ bí mật, chỉ ghi giá trị **không nhạy cảm** của các cờ điều khiển có liên quan. Đừng public endpoint đọc toàn bộ environment; các API chẩn đoán như Spring Actuator phải được bảo vệ, giới hạn truy cập và có cơ chế che secrets.

## 3. Ví dụ Spring: feature flag làm thay đổi đường đi tới SQL sink

Giả sử hệ thống có chức năng báo cáo legacy chỉ được tạo khi cấu hình cho phép:

```java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
@ConditionalOnProperty(
    prefix = "features",
    name = "legacy-report-enabled",
    havingValue = "true",
    matchIfMissing = false
)
class LegacyReportService {
    private final JdbcTemplate jdbc;

    LegacyReportService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // VÍ DỤ KHÔNG AN TOÀN, chỉ để học cách xác minh finding.
    public Object findByCode(String codeFromRequest) {
        String sql =
            "SELECT * FROM reports WHERE code = '" + codeFromRequest + "'";
        return jdbc.queryForList(sql);
    }
}
```

Một controller gọi `findByCode(request.getParameter("code"))` có thể tạo luồng SQL injection. **Semgrep/CodeQL** có thể phát hiện nối chuỗi từ input HTTP tới truy vấn, dù bean này không được tạo trong một cấu hình đang chạy.

Các dữ kiện cần kiểm tra:

1. `@ConditionalOnProperty` được Spring Boot đánh giá khi tạo bean; với ví dụ này, bean chỉ được đăng ký nếu `features.legacy-report-enabled` có giá trị phù hợp `"true"`. `matchIfMissing=false` thể hiện không bật bean khi thuộc tính vắng mặt; **đừng suy ra giá trị thực chỉ từ mặc định trong annotation**.
2. Nếu bean không tồn tại nhưng controller vẫn phụ thuộc bắt buộc vào nó, ứng dụng có thể không startup thành công; điều kiện bean không đủ để suy ra trạng thái **endpoint**. Phải xác minh cấu hình đầy đủ, dependency injection và route thực tế.
3. Nếu bean tồn tại, cần xem **ai có thể gọi** chức năng, đầu vào có do người dùng kiểm soát, và query có thực thi chuỗi SQL raw hay không.
4. Nếu bean bị tắt ở production hôm nay, vẫn cần xem feature flag có thể được bật bởi operator/tenant/remote config không, có deployment nào khác đang bật không, và nhánh lỗi có được sử dụng trong các job nền không.
5. Nếu code vẫn ghép SQL không an toàn, cách sửa gốc là **tham số hóa truy vấn**, không chỉ tắt flag.

Ví dụ thay API database bằng parameter binding:

```java
public Object findByCode(String codeFromRequest) {
    String sql = "SELECT * FROM reports WHERE code = ?";
    return jdbc.queryForList(sql, codeFromRequest);
}
```

Đây là dạng `JdbcTemplate` minh họa; cần dùng đúng overload và driver trong dự án để bảo đảm giá trị được binding. Trường hợp tên bảng/cột động cần **allowlist identifier** riêng, vì placeholder thường chỉ dùng cho **giá trị**, không thay thế cú pháp SQL.

### Giá trị khai báo và các biến thể triển khai

Giả sử có ba cấu hình:

```yaml
# application.yml
features:
  legacy-report-enabled: false
```

```yaml
# application-staging.yml (ví dụ)
features:
  legacy-report-enabled: true
```

```text
# Ví dụ environment override được thiết lập khi startup:
FEATURES_LEGACY_REPORT_ENABLED=true
```

Khi triển khai, **giá trị hiệu lực** phụ thuộc profile đang chạy và thứ tự ưu tiên property source. Vì vậy, đọc `application.yml` thấy `false` **không đủ** để kết luận bean không tồn tại. Ngay cả tên env var được hiển thị cũng chỉ minh họa; cần xác minh cơ chế relaxed binding và effective values của đúng phiên bản Spring Boot, nhất là đối với thuộc tính phức tạp.

Đừng kết luận từ “production profile” mà không kiểm tra profile nào đang active. Ứng dụng có thể kích hoạt nhiều profile, sử dụng include/group hoặc có tùy chọn CLI ghi đè.

## 4. Kiểm chứng feature flag bằng test có điều khiển

Thay vì phỏng đoán, có thể viết test Spring Boot cho **điều kiện đăng ký bean** độc lập với database thật:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import static org.assertj.core.api.Assertions.assertThat;

// Fixture kiểm tra việc bean có được đăng ký bởi config hay không.
class LegacyFlagConditionTest {
    private final ApplicationContextRunner runner =
        new ApplicationContextRunner()
            .withUserConfiguration(FeatureConfiguration.class);

    @Configuration(proxyBeanMethods = false)
    static class FeatureConfiguration {
        @Bean
        @ConditionalOnProperty(
            prefix = "features",
            name = "legacy-report-enabled",
            havingValue = "true",
            matchIfMissing = false
        )
        MarkerService legacyFeatureBean() {
            return new MarkerService();
        }
    }

    static class MarkerService {}

    @Test
    void disabledWhenMissing() {
        runner.run(context ->
            assertThat(context).doesNotHaveBean(MarkerService.class));
    }

    @Test
    void disabledWhenFalse() {
        runner.withPropertyValues("features.legacy-report-enabled=false")
            .run(context ->
                assertThat(context).doesNotHaveBean(MarkerService.class));
    }

    @Test
    void enabledWhenTrue() {
        runner.withPropertyValues("features.legacy-report-enabled=true")
            .run(context ->
                assertThat(context).hasSingleBean(MarkerService.class));
    }
}
```

Test này chứng minh **điều kiện cấu hình cơ bản**, không chứng minh controller của ứng dụng thật đã bị ngăn truy cập, không chứng minh SQL đã được tham số hóa, và không chứng minh production đang ở chế độ `false`. Cần bổ sung integration test dùng **bean/controller thật** với các profile/môi trường liên quan.

### Trường hợp flag thay đổi trong runtime

`@ConditionalOnProperty` thường được đánh giá khi Spring tạo application context; nếu muốn thay đổi hành vi của một endpoint theo remote feature flag **ngay trong thời gian chạy**, ứng dụng có thể dùng điều kiện riêng trong handler/service:

```java
if (!featureClient.isEnabled("legacy-report", currentTenant)) {
    throw new FeatureDisabledException();
}
return legacyReportService.findByCode(input);
```

Cần kiểm chứng flag theo **request/user/tenant**, trạng thái cache, thời gian cập nhật, fallback khi dịch vụ flag lỗi và cách triển khai nhiều instance. Không thể chỉ khẳng định “flag default false” khi hệ thống có rollout 5% tenant hoặc nhóm thử nghiệm được bật.

Với mã rủi ro cao, một flag hạn chế truy cập nên được xem là **kiểm soát bổ sung tạm thời**. Khi có thể, loại bỏ hoặc sửa code nguy hiểm để không phụ thuộc vào trạng thái flag.

## 5. Build profile và mã đã triển khai

Cùng một repository có thể tạo nhiều artifact:

- Mã Java/Kotlin được đưa vào module/service khác nhau theo build target.
- Mã C/C++ được biên dịch theo `#ifdef`, compiler flags hoặc feature của nền tảng.
- Frontend có các nhánh bị loại bỏ bằng tree shaking, nhưng backend endpoint vẫn tồn tại.
- Source generated trong một profile build khác, hoặc một thư viện native chỉ có trong một nền tảng.
- Container image khác version nhưng mang cùng nhãn mutable tag như `latest`.

Ví dụ mã C++ chỉ xuất hiện trong một biến thể:

```cpp
void processLegacy(const std::string& input) {
#ifdef ENABLE_LEGACY_HANDLER
    // Minh họa lệnh nguy hiểm nếu input do người ngoài điều khiển.
    std::system(input.c_str());
#else
    safeHandler(input);
#endif
}
```

SAST source-only có thể nhìn thấy chuỗi `std::system` và báo rủi ro tiềm ẩn. Một bộ phân tích phụ thuộc build context có thể chỉ quan sát nhánh tương ứng với macro đã bật trong build đó. Cả hai đều không tự nói được **mọi artifact được tổ chức triển khai** đang dùng nhánh nào.

Khi xác minh:

1. Ghi **commit SHA, artifact/image digest**, không chỉ branch hay mutable tag.
2. Xác định build command, target, profile, compiler/SDK, dependency và macro/feature flags.
3. Kiểm tra mã hoặc symbol có nằm trong artifact tương ứng không khi cần; nếu nguồn và binary khác nhau, phải điều tra.
4. Xác nhận hệ thống chạy **đúng artifact đã kiểm tra**, bao gồm instance, job nền hoặc service phụ.
5. Với nhiều nền tảng/target, ghi rõ phần đã kiểm tra và phần chưa kiểm tra.

Đừng đóng cảnh báo toàn repository chỉ vì **một bản build** không có đoạn mã. Có thể đánh dấu “không áp dụng cho artifact X tại thời điểm Y” khi có bằng chứng, đồng thời giữ việc đánh giá cho các artifact khác hoặc nhánh mã còn được duy trì.

## 6. Mạng, xác thực và phân quyền có làm giảm khả năng khai thác không?

Một endpoint chỉ nghe trên loopback hoặc mạng nội bộ có thể giảm phạm vi tác nhân có thể tiếp cận, nhưng phải trả lời: **ai có quyền vào mạng nội bộ**, proxy/gateway nào forward request, worker nào gọi API đó, và có đường SSRF hoặc service-to-service khác không?

Tương tự, một endpoint yêu cầu đăng nhập vẫn có thể bị khai thác bằng **tài khoản bình thường**. Xác thực có thể thay đổi tập tác nhân, nhưng không làm dữ liệu của một người dùng đáng tin cậy để ghép SQL. Kiểm soát **authorization** cũng phải xét đúng **vai trò, chủ sở hữu, tenant, trạng thái và hành động**.

| Phát hiện SAST | Điều kiện cấu hình đang được viện dẫn | Điều cần xác minh trước khi hạ ưu tiên |
|---|---|---|
| SQL injection ở API báo cáo | Endpoint đòi đăng nhập | Buyer có gọi được không? Input có tới SQL raw không? Có role nội bộ nào dễ bị chiếm đoạt không? |
| SSRF ở chức năng import URL | Egress policy chặn private IP | Chính sách áp dụng đúng pod/host không? DNS, redirect, proxy, IPv6 và đường nội bộ được xử lý thế nào? |
| Path traversal | Service chạy bằng user quyền thấp | Có đọc được file nhạy cảm trong phạm vi quyền hiện có không? Có mount/config/secrets liên quan không? |
| XSS | Có Content Security Policy | Policy thực sự được trình duyệt áp dụng tại response bị ảnh hưởng không? Có `unsafe-inline`/bypass/context nào không? |
| Lộ thông tin từ route debug | Ingress không công khai route | Route còn truy cập từ VPN, worker, mạng nội bộ hay API gateway phụ không? |
| XXE trong XML parser | Không có truy cập internet outbound | Có đọc local file, truy cập metadata/nội bộ hoặc entity expansion gây DoS không? |

**Kiểm soát bù có thể giảm tác động hoặc xác suất**, nhưng không nên được tự động tính như “sửa lỗ hổng tại nguồn”. Ngược lại, nếu một library/API thực sự biến dữ liệu thành tham số tách biệt, cảnh báo về SQL injection có thể là **false positive về ngữ nghĩa**, ngay cả khi endpoint đang bật.

### Kiểm tra phía server, không phụ thuộc UI

Ẩn nút hoặc màn hình bằng flag trên frontend không chứng minh backend đã từ chối request. Khi chức năng bị tắt, kiểm tra trực tiếp API theo cách được phép, gồm mã phản hồi **và tác dụng phụ**. Một API trả `403` nhưng vẫn ghi dữ liệu, publish event hoặc tạo file export vẫn chưa thực thi chính sách đúng.

## 7. Quy trình kiểm chứng một finding theo từng điều kiện

Giả sử CodeQL hoặc Semgrep phát hiện tại `LegacyReportService.findByCode`. Nên ghi **bản đánh giá cho từng artifact/môi trường**, vì kết luận production và staging có thể khác nhau.

### Bước 1 — Lưu bằng chứng SAST ban đầu

Thu thập rule/query ID, CWE hoặc loại lỗi, file và dòng, source, sink, đường dữ liệu, mức độ tin cậy và phiên bản scanner. Đọc vùng mã liên quan và implementation của wrapper; không dựa duy nhất vào dòng được tô sáng.

### Bước 2 — Xác định phiên bản và đường triển khai

Ghi commit, build target, image digest, môi trường, deployment và instance. Phân biệt code chỉ có trong repository với code thực tế nằm trong artifact. Với CodeQL có build mode, xác nhận database đã thu thập các module/target cần thiết.

### Bước 3 — Chứng minh cấu hình hiệu lực

Ghi các thuộc tính điều khiển đường đi: Spring active profiles, flag trong deployment, remote flag theo tenant/role, cấu hình servlet/route, thư viện, proxy/ingress và mạng. Sử dụng **nguồn đáng tin, được phép truy cập** như deployment inventory, cấu hình được quản lý, startup diagnostics đã lọc secrets hoặc kiểm tra trạng thái bean trong môi trường thử nghiệm.

Không sao chép trọn `/actuator/env`, environment variables hay ConfigMap/Secret vào báo cáo SAST. Các nguồn đó có thể chứa credentials. Chỉ lưu **giá trị đã chọn liên quan đến điều kiện** và bằng chứng nguồn/quyền xem phù hợp.

### Bước 4 — Kiểm tra reachability và điều kiện nghiệp vụ

Chọn kịch bản được phép chạy trong staging: tài khoản và role phù hợp, tài nguyên hợp lệ, trạng thái nghiệp vụ đúng, request đúng content type. Với endpoint bị tắt, thử test hợp lệ để xác minh API không thực thi tác dụng phụ; với endpoint bật, quan sát request có đi tới controller/handler và sink liên quan không.

Nếu thiếu quyền hoặc không thể vào môi trường, giữ kết luận “chưa xác minh”, không suy diễn từ việc test không chạy được.

### Bước 5 — Kiểm chứng mitigation tại sink

Ví dụ SQL: query sử dụng parameter binding thật hay chỉ có hàm mang tên `sanitize`? XXE: factory thực tế có chặn DTD/external access không? SSRF: allowlist có kiểm soát redirect và kết nối không? Một kiểm soát mạng dù hiệu quả vẫn không tương đương với parameter binding hay validation ở điểm dùng dữ liệu.

### Bước 6 — Kết luận theo phạm vi, lặp lại sau khi sửa

Kết luận nên nêu **môi trường, artifact, role, trạng thái config và ngày kiểm tra**. Gắn ca regression đã chạy và những điều kiện chưa kiểm tra. Nếu khắc phục tại source, chạy lại SAST; nếu phụ thuộc điều kiện runtime, kiểm thử các biến thể bật/tắt và DAST/API với đường đi phù hợp.

Mẫu hồ sơ:

```yaml
finding: SAST-LEGACY-REPORT-01
risk: SQL injection (candidate)
source: HTTP query parameter code
sink: LegacyReportService.findByCode / JdbcTemplate.queryForList
artifact: image digest / commit SHA (điền khi kiểm tra)
environment: staging (điền khi kiểm tra)
conditions:
  build_target: unknown
  feature_flag_effective: unknown
  route_reachable: unknown
  authenticated_roles: unknown
  parameter_binding_at_sink: no
evidence:
  sast: rule ID, file, line, data flow
  config: deployment/profile/flag snapshot được xác minh
  runtime: test case ID và kết quả trên staging
classification: NEEDS_VERIFICATION
owner: nhóm sở hữu dịch vụ
next_action: xác minh flag và quyền, sửa SQL bằng parameter binding
```

Đây là **mẫu ghi chú**, không phải dữ liệu xác nhận từ môi trường thật. Giá trị `unknown` phải được thay bằng bằng chứng trước khi đưa ra kết luận cuối cùng.

## 8. Phân loại đúng: false positive, không áp dụng, giảm thiểu, có lỗi

Không nên dùng duy nhất hai nhãn “true positive/false positive” cho mọi điều kiện cấu hình. Một quy trình triage rõ hơn:

| Trạng thái | Tiêu chí có căn cứ | Cách xử lý |
|---|---|---|
| **Confirmed vulnerability** | Đường dữ liệu nguy hiểm và điều kiện tiếp cận/khai thác liên quan đã được xác minh | Ưu tiên sửa nguyên nhân gốc, viết regression test |
| **Potential/Needs verification** | Có dấu hiệu từ SAST nhưng thiếu bằng chứng về flag, quyền, provider, reachability hoặc sink | Giao owner, xác minh thông tin còn thiếu |
| **Conditionally unreachable** | Có bằng chứng cụ thể mã/route bị tắt hoặc nằm ngoài artifact X ở thời điểm kiểm tra | Ghi phạm vi hiệu lực, theo dõi thay đổi config/target, giữ risk nếu mã còn được duy trì |
| **Mitigated / compensating control** | Lỗi nền tảng còn tồn tại nhưng một kiểm soát khác làm giảm khả năng khai thác/tác động | Ghi kiểm soát, độ tin cậy, người duy trì, residual risk |
| **False positive** | Rule/model SAST sai về luồng dữ liệu hoặc ngữ nghĩa sink; điều kiện lỗi thực chất không tồn tại | Ghi bằng chứng code/driver, chỉnh rule hoặc suppression hẹp |
| **Fixed** | Đã sửa nguyên nhân gốc và regression test xác minh trên artifact mới | Đóng finding sau khi kiểm tra phiên bản đã triển khai |
| **Accepted risk** | Lỗ hổng/rủi ro có thật được chấp nhận theo quy trình, thời hạn và chủ sở hữu rõ | Duy trì ticket/waiver có hạn, không đánh tráo thành false positive |

**Ví dụ khác biệt quan trọng:**

- `features.legacy-report-enabled=false` trong **một deployment**: có thể là *conditionally unreachable*, chưa phải false positive nếu code ghép SQL vẫn có thật.
- `jdbc.queryForList(sql, code)` dùng prepared parameter thực tế và rule nhầm vào tham số giá trị: có thể là *false positive* khi đã xác minh overload và cách driver bind.
- Endpoint có SQL injection nhưng WAF chặn một vài chuỗi ký tự: có thể được ghi là *compensating control*, không tự xem là đã sửa lỗi.
- Build release đã xóa hoàn toàn mã legacy và các artifact liên quan không còn chứa nó: finding không áp dụng cho **bản release đó**; cần cập nhật phạm vi và xem việc loại bỏ code có hoàn tất trong repository không.

Không dùng trạng thái “false positive” chỉ để giảm số alert hoặc cho pipeline xanh.

## 9. Thực hành: lập ma trận cấu hình và bằng chứng

Một ma trận kiểm chứng nên dùng giá trị **True / False / Unknown** cho từng điều kiện. Không gán “False” chỉ vì người kiểm tra chưa tìm thấy bằng chứng “True”.

Ví dụ với endpoint báo cáo legacy:

| Cấu hình/kịch bản | Legacy flag | Endpoint trong artifact | Đường mạng tới endpoint | Dữ liệu vào SQL raw | Kết luận cần làm |
|---|---|---|---|---|---|
| Development local | True | Có | Local developer | Có | Sửa lỗi; giữ test phát hiện |
| Staging dùng cho security test | True | Có | Tester được cấp quyền | Có | Kiểm chứng có kiểm soát và ghi bằng chứng |
| Production snapshot A | False (đã xác minh) | Có | Có route | Không kích hoạt từ route đó | Không khai thác qua route này ở snapshot A; vẫn giữ latent risk |
| Production snapshot B | True cho một nhóm tenant | Có | Có route | Chưa biết | Ưu tiên xác minh đúng nhóm rollout |
| Release build không chứa module legacy | Không áp dụng | Không | Không | Không | Không áp dụng cho artifact đã kiểm tra; đánh giá các artifact khác |
| Chỉ đọc `application.yml` | False (chỉ giá trị khai báo) | Chưa biết | Chưa biết | Chưa biết | **Needs verification** vì chưa biết effective config |

Bảng sử dụng **tình huống giả định**. Với hệ thống thật, không thể khẳng định “Production snapshot A” nếu chưa có bằng chứng liên kết đúng image digest, instance và thời điểm.

### Kiểm tra biến thể bằng bảng điều kiện

Thay vì viết một test duy nhất cho cấu hình mặc định, tối thiểu kiểm tra:

1. Thuộc tính vắng mặt và `matchIfMissing` tương ứng.
2. Thuộc tính tường minh `false`.
3. Thuộc tính tường minh `true`.
4. Profile khác nhau và ghi đè bằng nguồn cấu hình ưu tiên cao.
5. Runtime flag thay đổi cho nhóm user/tenant được rollout.
6. Khi flag tắt, request không tạo side effect; khi flag bật, policy truy cập và input validation vẫn phải đúng.
7. Nếu config service lỗi, fallback là gì; một lỗi mạng có vô tình **bật tính năng rủi ro** không?

Dùng test config thuần cho câu hỏi bean có được đăng ký, integration test cho việc route có thể gọi và dữ liệu có đổi không, còn DAST/API test cho hành vi trên artifact triển khai. Mỗi lớp test trả lời câu hỏi khác nhau.

## 10. Dùng Semgrep, CodeQL và ZAP để đối chiếu điều kiện

### Vai trò của SAST

**Semgrep** có thể tìm mẫu mã nguy hiểm, vị trí dùng API và các quy tắc tùy biến liên quan đến annotation/config. **CodeQL** có thể cung cấp code flow source → sink trong nhiều trường hợp khi query, model và language hỗ trợ. Nhưng scanner đọc code không luôn biết **effective runtime flag, role người gọi hoặc chính sách ingress** của môi trường đang chạy.

Ví dụ lệnh quét nguồn (cần cài công cụ và rule phù hợp):

```bash
semgrep scan --config auto --json --output semgrep-results.json .
```

Khi review kết quả Semgrep, ghi rule ID, path, line, code snippet, dữ liệu đầu vào và kiểm tra wrapper/annotation. Với CodeQL, xem call path, bước truyền dữ liệu, database source coverage và sự liên hệ với file cấu hình. Nếu cùng CWE xuất hiện ở hai công cụ, **không tự kết luận đó là một lỗi duy nhất** cho đến khi thấy cùng đường dữ liệu/nguyên nhân.

Có thể bổ sung **config scanning/IaC scanning** để kiểm tra khai báo ở manifest, Helm, Kubernetes policy hoặc Spring configuration. Tuy nhiên, file cấu hình được quét **không thay thế** bằng chứng runtime. Ngay cả một rule Semgrep tìm thấy `@ConditionalOnProperty` cũng chỉ cho biết ràng buộc trong code; nó không biết flag đang bật trên từng instance.

### Vai trò của DAST

**OWASP ZAP** kiểm tra ứng dụng/API đang chạy, nên có thể xác nhận request nào truy cập được, phản hồi HTTP, header, cookie, và một phần hành vi của endpoint đã được đưa vào phạm vi. Với kiểm thử của chủ đề này:

- Chuẩn bị staging có **cấu hình tương đương bản cần đánh giá**, tài khoản/role và dữ liệu giả.
- Xác định route/endpoint đã được scanner truy cập thực sự; kiểm tra session, authentication, authorization và API inventory.
- Đối với endpoint đang tắt, xác nhận request bị chặn và không tạo thay đổi dữ liệu; đối với endpoint đang bật, kiểm chứng input và sink bằng ca kiểm thử an toàn.
- Kết hợp ZAP với integration test hoặc script để kiểm tra flag, quyền theo đối tượng, trạng thái nghiệp vụ và side effect.

**DAST âm tính không chứng minh feature bị tắt hoặc SQL an toàn.** Scanner có thể không có quyền, không đến đúng route, thiếu loại request hoặc không kích hoạt được điều kiện trong nhánh xử lý.

### Cách đọc kết quả mâu thuẫn

| Quan sát | Diễn giải hợp lý |
|---|---|
| SAST có finding, staging DAST không thấy | Có thể do flag tắt, route thiếu trong scan, session sai, hoặc finding chưa khai thác được; cần kiểm chứng điều kiện |
| SAST có finding, staging tái hiện hành vi sai | Có bằng chứng mạnh để xử lý; gắn đúng commit/artifact và source-to-sink |
| SAST không có finding, DAST thấy dữ liệu vượt quyền | Có thể là lỗi logic/authorization hoặc SAST bỏ sót model; thêm regression test theo role/owner/tenant |
| SAST có finding ở code chưa deploy | Cần đánh giá bản release nào có chứa mã, không gắn lỗi sang artifact khác |
| SAST và DAST đều không báo | Chỉ kết luận chưa phát hiện trong phạm vi đã quét, không phải chứng nhận an toàn |

## 11. Đưa việc kiểm chứng cấu hình vào CI/CD

Với mỗi thay đổi có ảnh hưởng đến flag, profile, quyền, ingress hoặc config thư viện, cần kiểm tra cả **mã** và **cấu hình áp dụng lên mã**.

```mermaid
flowchart LR
    A["Pull request / thay đổi config"] --> B["SAST + review finding"]
    B --> C["Build artifact, ghi commit/digest"]
    C --> D["Test config true/false + role"]
    D --> E["Deploy staging theo cấu hình mục tiêu"]
    E --> F["Xác minh effective config + route"]
    F --> G["ZAP / API regression"]
    G --> H{"Quality gate đạt?"}
    H -->|Không| I["Sửa code, config hoặc test"]
    I --> B
    H -->|Có| J["Phê duyệt promote / release"]
```

**Trong pull request:** chạy SAST nhanh, review những vị trí có sink nguy hiểm, test điều kiện cấu hình bật/tắt khi có thay đổi. Nếu PR chỉ sửa Helm values mà không thay Java source, vẫn có thể **thay đổi đáng kể khả năng khai thác**; cần kích hoạt các bài test liên quan.

**Ở build:** ghi version của mã, dependency, profile, target và artifact digest; không xem thành công của scanner là bằng chứng tất cả module đã được quét. Khi sử dụng CodeQL build-aware, cần xác nhận database bao phủ đúng target.

**Sau deploy staging:** xác minh effective values **không nhạy cảm**, route/controller và network access của các cấu hình cần test. Nếu production có rolling rollout/remote flags, lưu thêm phạm vi tác động và kế hoạch kiểm tra sau khi thay đổi.

**Trước promote:** không chỉ chặn dựa trên severity thô. Xem finding mới đã xác minh, điều kiện khai thác thực tế, mức tác động, cấu hình có thể bật lại, và ngoại lệ có thời hạn. Với lỗi scanner/coverage, coi là **scan incomplete**, không phải “0 finding”.

### Quality gate mẫu

| Tình huống | Quy tắc gợi ý |
|---|---|
| SQL injection đã xác minh ở đường production có thể truy cập | Chặn phát hành cho tới khi sửa hoặc có ngoại lệ được phê duyệt theo chính sách |
| Flag tắt ở production nhưng code injection vẫn còn | Ghi latent risk, owner và điều kiện bật; ưu tiên sửa; kiểm tra rollout và phân quyền thay flag |
| Không xác minh được giá trị hiệu lực | Không chuyển thành false positive; giữ trạng thái cần xác minh và xử lý theo mức rủi ro |
| Parser/driver cấu hình khác bản đã test | Chạy lại kiểm thử trên đúng provider/version hoặc giảm độ tin cậy của kết luận |
| Test `enabled=false` đạt, test `enabled=true` lỗi | Pipeline chưa chứng minh đường bật an toàn; đánh giá theo khả năng rollout |
| Scanner lỗi / database thiếu module | Fail hoặc đánh dấu thiếu coverage; không coi là báo cáo sạch |
| Sửa nguyên nhân gốc, test hồi quy đạt trên artifact mới | Có thể đóng finding sau khi xác minh bản fix đã được triển khai |

**Không biến flag thành cơ chế né quality gate.** Quy trình nên phát hiện khi flag bị đổi sang chế độ mở rộng phạm vi tấn công, dù thay đổi đến từ config repo, hệ thống remote flag hay deployment pipeline.

## 12. Bài thực hành: xác minh ba điều kiện cấu hình

**Bối cảnh:** Bạn nhận ba finding SAST trong dịch vụ Spring. Repo có nguồn Java và cấu hình triển khai; staging có tài khoản test và dữ liệu giả. Không có quyền thay đổi production. Mục tiêu là xác định **bằng chứng cần có** và kết luận đúng phạm vi.

### Ca A — SQL injection ẩn sau feature flag

Code sử dụng `LegacyReportService.findByCode`. Cờ `features.legacy-report-enabled` có giá trị `false` trong source config mặc định, còn một deployment staging bật `true`.

**Yêu cầu:** xác minh giá trị hiệu lực ở từng instance và role có thể gọi endpoint, tạo test `false/true`; đánh giá SQL raw, đề xuất parameter binding; ghi trạng thái của production là **Unknown** nếu chưa có bằng chứng runtime. Không đóng finding chỉ dựa trên `application.yml`.

### Ca B — SSRF và chính sách egress

API nhận URL và gửi request bằng HTTP client. Nhóm vận hành nói rằng “egress không cho phép truy cập nội bộ”.

**Yêu cầu:** xác nhận network policy trên đúng workload, proxy, redirect/DNS và phiên bản triển khai; kiểm tra ứng dụng có allowlist URL/host, giới hạn scheme, kiểm tra địa chỉ đích sau resolve và khi redirect hay không. Chỉ dùng endpoint thử nghiệm trong môi trường được cấp phép. Một egress policy có hiệu quả có thể giảm rủi ro nhưng vẫn cần xem việc kiểm soát URL tại nguồn.

### Ca C — XML parser phụ thuộc provider

SAST tìm thấy `DocumentBuilderFactory`; developer cho rằng “JDK mới đã an toàn mặc định”.

**Yêu cầu:** xác định parser provider và version, cấu hình DTD/external entity/external access ở instance được dùng, cùng test XML có DOCTYPE nhỏ vô hại để xác nhận chính sách. Không coi “JDK mới” hay việc chỉ bật `FEATURE_SECURE_PROCESSING` là đủ nếu không có bằng chứng parser từ chối các cơ chế bên ngoài cần chặn.

### Phiếu kết quả nên điền

| Trường | Hướng dẫn |
|---|---|
| Finding ID | Rule/query ID + vị trí source/sink |
| Artifact | Commit SHA + image/artifact digest |
| Môi trường | Staging/production và instance/phạm vi rollout |
| Điều kiện build | Target/profile/phiên bản thư viện, mã có trong artifact không? |
| Điều kiện runtime | Effective flag/profile/bean, đường route, role, mạng |
| Kiểm soát tại sink | Parameter binding, URL allowlist, parser settings, v.v. |
| Bằng chứng | Config snapshot đã lọc secrets, test ID, log hợp lệ, report SAST/DAST |
| Kết luận | Confirmed / Needs verification / Conditionally unreachable / Mitigated / False positive / Fixed |
| Giới hạn kết luận | Chưa kiểm tra tenant, instance, phiên bản hoặc điều kiện nào? |
| Việc tiếp theo | Sửa code, cập nhật config, thêm regression, giám sát flag |

### Câu hỏi tự kiểm tra

1. **Finding có thật trong source, flag đang tắt trên production. Đây là false positive?** Chưa chắc. Có thể là nhánh chưa kích hoạt ở snapshot cụ thể; cần xem khả năng bật lại và các deployment khác.
2. **File `application-prod.yml` ghi `false`. Đã chứng minh flag ở production tắt chưa?** Chưa. Cần đối chiếu active profiles và các property sources có độ ưu tiên cao hơn, remote flags và instance đang chạy.
3. **Endpoint đã yêu cầu đăng nhập. SQL injection đã được khắc phục?** Không. Người dùng hợp lệ vẫn có thể điều khiển input; cần sửa tại sink và đánh giá quyền truy cập.
4. **DAST không phát hiện lỗi trên staging. Có thể hạ severity của SAST?** Chỉ khi có bằng chứng cụ thể về phạm vi quét, cấu hình, reachability và biện pháp bảo vệ; không dựa vào sự vắng mặt của alert.
5. **Một nhánh C++ bị tắt trong build Linux nhưng bật trong Windows build. Có thể đóng finding toàn repo?** Không. Kết luận phải theo đúng target/artifact đã kiểm tra.
6. **Khi đổi feature flag từ false sang true mà code không đổi, có cần kiểm thử lại?** Có. Khả năng khai thác có thể thay đổi dù commit source không đổi.
7. **Lỗi SQL đã sửa bằng parameter binding, nhưng WAF vẫn đang bật. Trạng thái nào phù hợp?** Nếu bản sửa thực sự được triển khai và hồi quy đạt, có thể đánh dấu Fixed; WAF chỉ là kiểm soát bổ sung.

## 13. Checklist trước khi kết luận khả năng khai thác

- [ ] Xác minh finding có source, sink và luồng dữ liệu cụ thể; không quyết định chỉ theo severity.
- [ ] Gắn kết luận với đúng **commit, artifact digest, môi trường, instance và thời điểm**.
- [ ] Kiểm tra build target, profile, feature flags và các nguồn cấu hình có thể ghi đè giá trị mặc định.
- [ ] Xác nhận mã/bean/route tồn tại và đường đi người gọi có thể chạm được trong điều kiện kiểm tra.
- [ ] Xét quyền theo role, owner, tenant và trạng thái nghiệp vụ, không coi authentication là sanitization.
- [ ] Đánh giá biện pháp chặn tại sink riêng với kiểm soát bù ở mạng/WAF/UI.
- [ ] Mọi giá trị chưa rõ được đánh dấu **Unknown**, không tự điền “false”.
- [ ] Có test cả cấu hình bật và tắt, test route và side effect khi bị từ chối.
- [ ] DAST/ZAP và integration tests diễn ra trên môi trường cho phép; không suy kết luận âm tính từ độ bao phủ chưa rõ.
- [ ] Mỗi suppression/accepted risk có lý do, owner, phạm vi, ngày hết hạn và điều kiện kiểm tra lại.
- [ ] Pipeline coi scan lỗi hoặc thiếu coverage là trạng thái riêng, không phải 0 finding.
- [ ] Thay đổi config/flag có thể kích hoạt kiểm tra lại dù không có thay đổi source code.

**Kết luận:** Kiểm chứng SAST phải đi xa hơn việc đọc một dòng mã nguy hiểm và một giá trị cấu hình trong repository. Điều cần xác minh là **cấu hình hiệu lực của đúng artifact**, nhánh mã có được thực thi hay không, tác nhân có tiếp cận được không và kiểm soát nào thật sự ngăn tác động tại sink. Khi ghi nhận các điều kiện cùng bằng chứng và giới hạn của kết luận, nhóm DevSecOps có thể giảm cảnh báo sai, nhận diện nguy cơ chỉ xuất hiện ở một số cấu hình và thiết kế CI/CD phát hiện rủi ro ngay khi feature flag, profile hoặc triển khai thay đổi.
