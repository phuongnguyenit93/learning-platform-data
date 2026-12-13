# Thiết kế vòng kiểm tra liên tục cho một dự án Java nhỏ

Bài thực hành này hướng dẫn xây dựng một vòng kiểm tra chất lượng mã từ commit đến pull request (PR) và CI cho một dự án Java nhỏ. Bạn sẽ tạo một module tính chiết khấu, viết unit test, sinh coverage report, chạy static analysis, cấu hình Quality Profile và Quality Gate, sau đó tích hợp các bước vào pipeline. Mục tiêu là để mỗi thay đổi được kiểm tra bằng cùng một bộ quy tắc, kết quả gắn với đúng commit và PR chỉ được hợp nhất khi các điều kiện bắt buộc đã hoàn tất.

Đây là bài thực hành tổng hợp cho module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**. Các khái niệm được đưa vào một luồng làm việc cụ thể: rule và profile xác định điều gì cần kiểm tra; coverage, duplication và complexity cung cấp bằng chứng định lượng; findings được phân loại và xử lý; Quality Gate đưa ra quyết định; CI công bố kết quả lên PR; lịch sử analysis giúp nhóm giải thích thay đổi theo thời gian.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Tổ chức một dự án Java nhỏ bằng Maven Wrapper và cấu hình JDK rõ ràng.
- Viết unit test cho các nhánh logic quan trọng và tạo JaCoCo XML report.
- Chạy static analysis trên đúng source, bytecode và report của commit.
- Phân biệt bug, vulnerability, security hotspot, code smell và vấn đề metric.
- Chọn Quality Profile phù hợp, bật rule cần thiết và quản lý thay đổi rule có kiểm soát.
- Đặt Quality Gate cho mã mới dựa trên coverage, duplication và findings.
- Tích hợp build, test, scanner và Quality Gate vào CI.
- Hiển thị kết quả trên PR và ngăn merge khi check bắt buộc thất bại hoặc thiếu dữ liệu.
- Theo dõi findings cũ/mới, xử lý ngoại lệ có lý do và lưu bằng chứng.
- Chẩn đoán các tình huống như scanner không chạy, report thiếu, gate pending hoặc kết quả stale.

## 2. Bối cảnh bài toán

Một nhóm phát triển dịch vụ đặt hàng bằng Java. Module đầu tiên tính giá sau chiết khấu dựa trên hạng thành viên, số lượng sản phẩm và giá trị đơn hàng. Nhóm muốn tránh lỗi logic khi thêm điều kiện khuyến mại, đồng thời giữ mã dễ đọc và có thể bảo trì.

Nhóm hiện có các vấn đề:

- Developer chạy test thủ công, nhưng một số nhánh điều kiện chưa được kiểm thử.
- PR có thể được merge dù chưa có coverage report.
- Review code khó phát hiện duplication và hàm có nhiều nhánh.
- Máy developer và CI có thể dùng JDK hoặc rule set khác nhau.
- Dashboard có findings nhưng chưa có quy tắc phân loại và owner xử lý.
- Mã cũ có một số cảnh báo; nếu bật gate cho toàn repository ngay, PR nhỏ cũng có thể bị chặn bởi nợ kỹ thuật trước đó.

Thiết kế mục tiêu:

```mermaid
flowchart TD
    A[Developer sửa mã] --> B[Commit và chạy kiểm tra local]
    B --> C[Push / mở Pull Request]
    C --> D[CI build và unit test]
    D --> E[Coverage report]
    D --> F[Static analysis]
    E --> G[Analysis trên đúng commit]
    F --> G
    G --> H[Quality Gate]
    H --> I[Required check trên PR]
    I --> J{Tất cả điều kiện đạt?}
    J -->|Có| K[Review và merge]
    J -->|Không| L[Phân loại finding và sửa]
    L --> B
    K --> M[Theo dõi chất lượng nhánh chính]
```

Quality Gate là một phần của vòng kiểm tra. Review của con người, test phù hợp và quy trình xử lý finding vẫn cần thiết.

## 3. Chuẩn bị môi trường và cấu trúc repository

Ví dụ sử dụng Java 17, Maven Wrapper, JUnit 5, JaCoCo và một nền tảng phân tích như SonarQube hoặc SonarQube Cloud. Có thể thay bằng công cụ tương đương, nhưng cần giữ nguyên nguyên tắc: phiên bản được quản lý, report đúng định dạng và kết quả gắn với commit.

Trước khi bắt đầu, chuẩn bị:

- JDK 17 đã cài và được chọn rõ ràng.
- Git.
- Maven Wrapper trong repository; không phụ thuộc Maven cài toàn cục.
- Một máy chủ chất lượng hoặc project phân tích đã được tạo.
- Quyền truy cập phù hợp để gửi analysis; không lưu token trong source.
- CI runner có thể chạy build/test và tải dependency.

Kiểm tra JDK:

```bash
java -version
javac -version
```

Khởi tạo project Maven hoặc tạo các file theo cấu trúc sau:

```text
continuous-inspection-demo/
├── .github/
│   └── workflows/
│       └── quality.yml
├── src/
│   ├── main/java/com/example/pricing/
│   │   └── DiscountCalculator.java
│   └── test/java/com/example/pricing/
│       └── DiscountCalculatorTest.java
├── .gitignore
├── pom.xml
└── mvnw
```

Commit Maven Wrapper scripts và `maven-wrapper.properties` cùng repository. Không commit `target/`, token, file `.env` hoặc report chứa thông tin nhạy cảm.

## 4. Tạo mã nguồn có logic đủ để kiểm tra

Tạo `DiscountCalculator.java`:

```java
package com.example.pricing;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class DiscountCalculator {
    private static final BigDecimal MEMBER_DISCOUNT = new BigDecimal("0.05");
    private static final BigDecimal BULK_DISCOUNT = new BigDecimal("0.03");
    private static final BigDecimal ORDER_DISCOUNT = new BigDecimal("0.02");
    private static final BigDecimal MAX_DISCOUNT = new BigDecimal("0.08");
    private static final BigDecimal ORDER_THRESHOLD = new BigDecimal("100.00");
    private static final int BULK_QUANTITY = 10;

    public BigDecimal calculate(
            BigDecimal subtotal,
            boolean member,
            int quantity) {
        Objects.requireNonNull(subtotal, "subtotal must not be null");

        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        if (quantity < 1) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        BigDecimal discount = BigDecimal.ZERO;
        if (member) {
            discount = discount.add(MEMBER_DISCOUNT);
        }
        if (quantity >= BULK_QUANTITY) {
            discount = discount.add(BULK_DISCOUNT);
        }
        if (subtotal.compareTo(ORDER_THRESHOLD) >= 0) {
            discount = discount.add(ORDER_DISCOUNT);
        }
        if (discount.compareTo(MAX_DISCOUNT) > 0) {
            discount = MAX_DISCOUNT;
        }

        return subtotal
                .multiply(BigDecimal.ONE.subtract(discount))
                .setScale(2, RoundingMode.HALF_UP);
    }
}
```

Lớp này có các nhánh điều kiện có thể kiểm thử riêng: thành viên, số lượng lớn, giá trị đơn đạt ngưỡng và giới hạn chiết khấu tối đa. `BigDecimal` được dùng để tránh sai số nhị phân thường gặp khi tính tiền bằng `double`.

Một số quyết định thiết kế cần được review:

- Hằng số biểu diễn chính sách khuyến mại, không rải số trực tiếp trong thân hàm.
- Đầu vào không hợp lệ bị từ chối sớm.
- Hàm chỉ thực hiện một nhiệm vụ: tính tổng sau chiết khấu.
- Ngưỡng và mức chiết khấu có tên rõ ràng để người review hiểu quy tắc.

Đây là logic minh họa cho bài thực hành, không phải chính sách giá thực tế. Trong ứng dụng thật, quy tắc tiền tệ, thuế, làm tròn và thứ tự áp dụng khuyến mại cần được product owner xác nhận.

## 5. Viết unit test theo nhánh và trường hợp biên

Tạo `DiscountCalculatorTest.java`:

```java
package com.example.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void regularOrderHasNoDiscount() {
        assertEquals(
                new BigDecimal("50.00"),
                calculator.calculate(new BigDecimal("50.00"), false, 1));
    }

    @Test
    void memberReceivesMemberAndOrderDiscount() {
        assertEquals(
                new BigDecimal("93.00"),
                calculator.calculate(new BigDecimal("100.00"), true, 1));
    }

    @Test
    void bulkOrderReceivesBulkAndOrderDiscount() {
        assertEquals(
                new BigDecimal("95.00"),
                calculator.calculate(new BigDecimal("100.00"), false, 10));
    }

    @Test
    void discountIsCappedAtMaximum() {
        assertEquals(
                new BigDecimal("92.00"),
                calculator.calculate(new BigDecimal("100.00"), true, 10));
    }

    @Test
    void zeroSubtotalRemainsZero() {
        assertEquals(
                new BigDecimal("0.00"),
                calculator.calculate(BigDecimal.ZERO, false, 1));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(new BigDecimal("-1.00"), false, 1));
    }

    @Test
    void nonPositiveQuantityIsRejected() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(new BigDecimal("10.00"), false, 0));
    }

    @Test
    void nullSubtotalIsRejected() {
        assertThrows(
                NullPointerException.class,
                () -> calculator.calculate(null, false, 1));
    }
}
```

Các test bao phủ cả nhánh đúng và sai của điều kiện. Hãy kiểm tra lại phép tính: đơn thành viên 100.00 được giảm 5% + 2% = 7%, còn đơn thành viên mua số lượng lớn đạt ngưỡng được giảm tổng 10% nhưng bị giới hạn ở 8%.

Coverage không thay thế chất lượng test. Một test có thể chạy qua dòng lệnh mà không kiểm tra kết quả có ý nghĩa. Hãy ưu tiên assertion phản ánh yêu cầu, kiểm thử ngưỡng ngay dưới/trên ranh giới và xác minh lỗi đầu vào.

## 6. Cấu hình Maven, JUnit và JaCoCo

Tạo `pom.xml` với các phiên bản được khai báo tường minh. Các version trong ví dụ là bộ phiên bản minh họa; trước khi áp dụng vào dự án thực tế, xác nhận tính tương thích với JDK, Maven, plugin và chính sách cập nhật của tổ chức.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>continuous-inspection-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.0</junit.version>
        <maven.compiler.plugin.version>3.13.0</maven.compiler.plugin.version>
        <maven.surefire.plugin.version>3.5.2</maven.surefire.plugin.version>
        <jacoco.version>0.8.12</jacoco.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>${maven.compiler.plugin.version}</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>${maven.surefire.plugin.version}</version>
                <configuration>
                    <useModulePath>false</useModulePath>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <version>${jacoco.version}</version>
                <executions>
                    <execution>
                        <goals>
                            <goal>prepare-agent</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>report</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>check</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>check</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <rule>
                                    <element>BUNDLE</element>
                                    <limits>
                                        <limit>
                                            <counter>LINE</counter>
                                            <value>COVEREDRATIO</value>
                                            <minimum>0.70</minimum>
                                        </limit>
                                        <limit>
                                            <counter>BRANCH</counter>
                                            <value>COVEREDRATIO</value>
                                            <minimum>0.60</minimum>
                                        </limit>
                                    </limits>
                                </rule>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

JaCoCo được cấu hình để gắn agent khi test chạy, tạo XML/HTML report trong phase `verify` và kiểm tra ngưỡng coverage ở cấp bundle. Các ngưỡng 70% line và 60% branch là mục tiêu minh họa cho bài thực hành, không phải chuẩn phổ quát. Nhóm cần chọn ngưỡng phù hợp với rủi ro và khả năng của dự án.

Chạy tại máy developer:

```bash
./mvnw -B clean verify
```

Sau khi chạy thành công, kiểm tra:

```text
target/surefire-reports/
target/site/jacoco/jacoco.xml
target/site/jacoco/index.html
```

Nếu `jacoco.xml` không tồn tại, đừng tiếp tục cấu hình scanner như thể coverage đã sẵn sàng. Kiểm tra test có chạy không, JaCoCo agent có được gắn không và `report` goal có thực thi ở phase `verify` không.

### Đọc metric coverage

- **Line coverage:** tỷ lệ dòng lệnh có thể thực thi đã được test chạy.
- **Branch coverage:** tỷ lệ nhánh điều kiện đã được test đi qua.
- **Instruction coverage:** tỷ lệ bytecode instruction được thực thi.
- **Complexity coverage:** tỷ lệ complexity được bao phủ theo cách JaCoCo báo cáo.

Coverage là bằng chứng về phần mã đã được thực thi, không phải bằng chứng rằng mọi kết quả đều được xác minh đúng. Có thể đạt coverage cao bằng test yếu; do đó cần đọc test và assertion cùng với số liệu.

## 7. Chạy static analysis

Static analysis kiểm tra source hoặc bytecode mà không cần thực thi ứng dụng như một luồng sử dụng thật. Tùy analyzer, nó có thể phát hiện bug tiềm ẩn, code smell, vulnerability, hotspot, duplication hoặc vấn đề maintainability.

Với ví dụ dùng SonarScanner for Maven, cấu hình project key và server URL theo môi trường. Không commit token. Token cần được cấp qua secret store hoặc biến môi trường được bảo vệ.

Ví dụ lệnh chạy sau khi build/test:

```bash
./mvnw -B clean verify \
  org.sonarsource.scanner.maven:sonar-maven-plugin:<approved-version>:sonar \
  -Dsonar.projectKey=pricing-service \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml \
  -Dsonar.qualitygate.wait=true
```

`<approved-version>` là placeholder: thay bằng phiên bản scanner đã được kiểm tra và pin trong dự án hoặc quản lý qua plugin configuration. Cách khai báo `sonar.host.url`, project key, token và chế độ chờ gate có thể khác theo sản phẩm/phiên bản. `SONAR_TOKEN` nên được cấp qua cơ chế secret của CI; không đưa giá trị token vào command line hoặc file được commit. Với Maven Scanner, có thể cấu hình plugin trong POM và dùng property tương ứng theo tài liệu của phiên bản đang chạy.

Với một số phiên bản SonarScanner, `sonar.qualitygate.wait=true` yêu cầu scanner chờ kết quả Quality Gate và trả trạng thái phù hợp. Xác minh khả năng hỗ trợ và timeout của phiên bản cụ thể. Nếu nền tảng xử lý bất đồng bộ, pipeline phải đợi analysis task và gate result qua cơ chế tích hợp được hỗ trợ.

### Kiểm tra đầu vào phân tích

Trước khi tin kết quả, xác nhận:

- Scanner phân tích đúng repository và commit SHA.
- Source scope bao gồm `src/main/java`.
- Test scope bao gồm `src/test/java`.
- Java bytecode và classpath có sẵn nếu analyzer cần.
- JaCoCo XML report tồn tại và được đọc đúng đường dẫn.
- Project key, branch/PR metadata và server URL đúng.
- Exclusions không vô tình loại bỏ mã cần kiểm tra.
- Analysis task mới được tạo và xử lý thành công.

Một dòng log “analysis started” chưa đủ. Cần có bằng chứng upload, analysis/task ID, trạng thái xử lý và Quality Gate result gắn với commit hiện tại.

## 8. Thiết kế Quality Profile

Quality Profile tập hợp các rule áp dụng cho ngôn ngữ hoặc project. Profile quyết định loại vấn đề được phát hiện và cách phân loại. Trong bài thực hành, tạo hoặc chọn profile Java dùng cho module pricing.

### Các nhóm rule cần bật

| Nhóm | Mục tiêu | Ví dụ kiểm tra |
|---|---|---|
| Correctness/Bug | Phát hiện hành vi sai hoặc lỗi tiềm ẩn. | Null handling, điều kiện sai, tài nguyên không được đóng. |
| Security | Phát hiện mẫu mã có thể dẫn đến lỗ hổng. | Injection, xử lý dữ liệu đầu vào không an toàn, credential hard-coded. |
| Maintainability | Giữ mã dễ hiểu và sửa đổi. | Hàm quá dài, độ phức tạp cao, nhánh lồng nhau khó đọc. |
| Duplication | Giảm mã lặp khó bảo trì. | Khối logic giống nhau giữa các class hoặc method. |
| Reliability | Giảm lỗi có thể ảnh hưởng hành vi. | Exception bị bỏ qua, so sánh sai, xử lý null thiếu. |

Không bật mọi rule chỉ vì công cụ cung cấp. Chọn rule phù hợp ngôn ngữ, framework và rủi ro. Với mỗi rule quan trọng, xác định:

- Điều kiện kích hoạt và ví dụ vi phạm.
- Severity hoặc priority.
- Phạm vi áp dụng và exclusion hợp lệ.
- Người chịu trách nhiệm triage.
- Hành động khi finding xuất hiện.
- Điều kiện chấp nhận false positive hoặc exception.

### Quy trình thay đổi profile

1. Tạo profile từ profile chuẩn được tổ chức phê duyệt.
2. Bật nhóm rule cần thiết và cấu hình parameters.
3. Chạy trên repository mẫu có code đại diện.
4. Lấy mẫu findings và kiểm tra false positive.
5. Điều chỉnh rule/parameters có lý do.
6. Lưu snapshot/export hoặc audit record của profile.
7. Gán profile cho project và xác nhận server đã áp dụng.
8. Thông báo developer và đồng bộ IDE nếu công cụ hỗ trợ.

Không thay đổi profile trực tiếp giữa lúc một PR đang được đánh giá mà không lưu lại phiên bản và thời điểm. Nếu rule thay đổi, findings của analysis trước và sau có thể không còn so sánh trực tiếp được.

## 9. Thiết kế Quality Gate cho mã mới

Quality Gate là tập điều kiện quyết định kết quả của một analysis. Đối với dự án mới, có thể áp gate cho toàn bộ mã. Với dự án đã có legacy code, thường nên bắt đầu bằng chính sách new code để ngăn nợ kỹ thuật tăng thêm.

Ví dụ gate cho bài thực hành:

| Điều kiện | Ngưỡng minh họa | Mục đích |
|---|---:|---|
| New-code line coverage | Ít nhất 80% | Bảo đảm thay đổi mới có test phù hợp. |
| New-code duplication | Không quá 3% | Hạn chế lặp mã trong phần thay đổi. |
| New blocker/critical bug | 0 | Không đưa lỗi nghiêm trọng mới vào nhánh chính. |
| New critical vulnerability | 0 | Không chấp nhận lỗ hổng nghiêm trọng mới. |
| New-code maintainability rating | Đạt mức đã thống nhất | Kiểm soát chất lượng bảo trì của mã mới. |
| Analysis/report status | Hoàn tất, dữ liệu hợp lệ | Không cho gate pass khi thiếu bằng chứng. |

Các ngưỡng trên chỉ là ví dụ. Chúng cần được điều chỉnh theo khả năng công cụ, mức rủi ro, loại ứng dụng và định nghĩa metric. Một số nền tảng sử dụng rating thay vì số lượng issue; cần hiểu chính xác điều kiện được hỗ trợ.

### New code và overall code

- **Overall code:** toàn bộ phạm vi mã đang được phân tích, bao gồm legacy code.
- **New code:** phần mã được xác định mới theo baseline, khoảng thời gian hoặc tham chiếu đã cấu hình.

Nếu gate áp dụng cho new code, nhóm cần thống nhất baseline. Ví dụ có thể dùng code mới kể từ một ngày, từ phiên bản release trước hoặc từ nhánh target/merge base tùy khả năng nền tảng. Với PR, cần xác nhận server nhận đúng base SHA và head SHA.

Không thay baseline chỉ để làm gate xanh. Thay đổi new-code definition phải có owner, lý do, thời điểm hiệu lực và lịch sử. Nếu baseline thay đổi, ghi nhận để giải thích xu hướng metric.

### Không coi dữ liệu thiếu là đạt

Nếu coverage report không được tạo hoặc scanner không phân tích module, hệ thống không có cơ sở kết luận điều kiện coverage đạt. Phân biệt:

- `PASS`: đã phân tích và điều kiện đạt.
- `FAIL`: đã phân tích và điều kiện không đạt.
- `ERROR`: scanner hoặc server không hoàn tất.
- `MISSING`: report/metric bắt buộc không có.
- `SKIPPED/NOT APPLICABLE`: chỉ hợp lệ khi policy cho phép và có lý do.

`ERROR` hoặc `MISSING` không được chuyển thành `PASS` chỉ để pipeline tiếp tục. Required check nên chờ hoặc thất bại theo policy.

## 10. Tích hợp vòng kiểm tra vào CI

Một pipeline tối thiểu cho PR cần:

1. Checkout đúng commit.
2. Thiết lập JDK đã pin.
3. Khôi phục dependency cache an toàn.
4. Chạy Maven build và unit test.
5. Tạo JaCoCo XML report.
6. Chạy scanner với project/PR metadata chính xác.
7. Đợi server xử lý analysis và Quality Gate nếu tích hợp hỗ trợ.
8. Công bố status check cho đúng commit.

Ví dụ GitHub Actions cho nhánh chính và PR cùng repository:

```yaml
name: Java continuous inspection

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  quality:
    # Ví dụ này chỉ chạy scanner có token với PR cùng repository và push main.
    # PR từ fork cần luồng phân tích an toàn riêng hoặc tích hợp SCM được hỗ trợ.
    if: >-
      github.event_name == 'push' ||
      github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Set up JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Build and test with coverage
        run: ./mvnw -B clean verify

      - name: Analyze and wait for Quality Gate
        env:
          SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
          SONAR_HOST_URL: ${{ vars.SONAR_HOST_URL }}
        run: >-
          ./mvnw -B
          org.sonarsource.scanner.maven:sonar-maven-plugin:<approved-version>:sonar
          -Dsonar.projectKey=pricing-service
          -Dsonar.host.url="$SONAR_HOST_URL"
          -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
          -Dsonar.qualitygate.wait=true
```

Đây là mẫu cấu trúc cần hoàn thiện cho repository thực tế:

- Thay `<approved-version>` bằng phiên bản scanner đã kiểm tra và pin.
- Thay project key và host URL theo môi trường.
- Cấu hình token theo tài liệu của scanner; một số tích hợp đọc `SONAR_TOKEN` trực tiếp, một số cần truyền property theo cách được hỗ trợ.
- Pin các action theo full commit SHA nếu chính sách yêu cầu bất biến; tag `@v4` trong ví dụ để dễ đọc.
- Đảm bảo `fetch-depth: 0` hoặc cấu hình SCM tương đương nếu analyzer cần lịch sử Git để xác định blame/new code.
- PR từ fork thường không nhận secret của repository. Không dùng `pull_request_target` để checkout và thực thi mã fork trong job có secret. Hãy dùng tích hợp PR an toàn của nền tảng, chạy validation không có secret và có policy rõ cho check bị giới hạn.
- Vì job scanner bị skip cho PR fork trong ví dụ, không được coi việc skip đó là một Quality Gate pass. Branch protection cần yêu cầu một check tổng hợp có quy tắc rõ cho trường hợp fork, hoặc tổ chức cần một cơ chế phân tích PR từ fork được nền tảng hỗ trợ.
- Không đưa token vào log, artifact, cache hoặc command line có thể bị lộ.

### Vì sao phải dùng đúng SHA?

PR có thể nhận commit mới trong khi CI cũ đang chạy. Nếu report của run cũ được gắn vào head mới, reviewer có thể thấy gate pass không thuộc mã đang xem. Lưu source SHA, base SHA, run ID và analysis ID. Khi head thay đổi, run cũ phải được coi là stale/superseded; required check chỉ phản ánh kết quả của head hiện tại.

## 11. Đưa kiểm tra về gần developer

CI là nơi thực thi chính sách bắt buộc, nhưng developer cần phản hồi sớm trong IDE hoặc trước khi push.

Thiết lập:

- Cùng formatter/lint config trong repository.
- Cùng JDK và Maven Wrapper với CI.
- IDE plugin/connected mode nếu nền tảng hỗ trợ đồng bộ profile.
- Lệnh local chuẩn để chạy test và analysis.
- Pre-commit hook cho kiểm tra nhanh, không thay thế CI.

Lệnh kiểm tra local cơ bản:

```bash
./mvnw -B clean verify
```

Lệnh phân tích local phụ thuộc scanner và quyền truy cập. Không phải mọi Quality Gate hoặc PR decoration đều có thể tái hiện đầy đủ trong IDE. Hãy mô tả rõ kiểm tra nào chỉ có trên server/CI.

## 12. Phân loại và xử lý findings

Khi scanner trả findings, không sửa tất cả theo cùng một cách. Trước tiên xác định loại, severity, khả năng khai thác, phạm vi ảnh hưởng và bằng chứng.

| Loại finding | Ý nghĩa | Hành động ban đầu |
|---|---|---|
| Bug | Mẫu mã có khả năng gây hành vi sai. | Xác minh đường thực thi, điều kiện tái hiện và tác động. |
| Vulnerability | Mẫu mã có thể tạo lỗ hổng bảo mật. | Ưu tiên theo severity, exploitability, exposure và dữ liệu bị ảnh hưởng. |
| Security hotspot | Vùng mã cần người có chuyên môn xem xét ngữ cảnh. | Review cách dùng, ranh giới tin cậy và biện pháp bảo vệ. |
| Code smell | Vấn đề maintainability hoặc thiết kế. | Đánh giá chi phí sửa, độ phức tạp và rủi ro thay đổi. |
| Duplication | Khối mã lặp có thể làm tăng chi phí sửa đổi. | Xem xét trích xuất abstraction khi logic thực sự giống nhau. |
| Complexity | Hàm/module có nhiều nhánh hoặc luồng điều khiển khó hiểu. | Chia nhỏ theo trách nhiệm, giảm nhánh và bổ sung test. |

Severity do công cụ gán chỉ là tín hiệu ban đầu. Nhóm cần xem ngữ cảnh sản phẩm, đường gọi, dữ liệu đầu vào và mức phơi bày. Không hạ severity chỉ để gate pass.

### Quy trình triage

1. Xác nhận finding thuộc đúng commit và file.
2. Đọc rule description và vị trí được báo.
3. Tái hiện hoặc kiểm tra đường thực thi.
4. Phân loại bug/vulnerability/hotspot/smell/metric.
5. Xác định owner và mức ưu tiên.
6. Chọn cách xử lý: fix, refactor, accept risk có thời hạn, hoặc false positive có bằng chứng.
7. Tạo PR sửa và test hồi quy.
8. Chạy lại analysis để xác minh finding đã đóng hoặc trạng thái thay đổi hợp lý.

### Ví dụ triage

Giả sử analyzer báo complexity cao ở `DiscountCalculator.calculate`. Nhóm xem xét:

- Hàm có bao nhiêu điều kiện độc lập?
- Có thể tách phần validate input và tính discount mà không làm logic khó theo dõi hơn không?
- Các ngưỡng có được đặt tên và test riêng không?
- Refactor có giữ nguyên kết quả ở các trường hợp biên không?

Nếu finding là security hotspot, không tự động đánh dấu false positive chỉ vì không có lỗ hổng rõ ràng. Cần ghi cách dữ liệu đi vào, cách sử dụng và lý do xác minh an toàn.

## 13. Theo dõi mã mới và legacy code

Một repository nhỏ mới tạo có thể áp gate cho toàn bộ code. Khi module phát triển lâu hơn, sẽ có findings cũ và mới. Để tránh mọi PR bị chặn bởi backlog legacy, dùng baseline và gate cho new code.

Ví dụ chính sách:

- Không thêm bug/vulnerability mới ở mức blocking.
- Coverage mã mới đạt ngưỡng nhóm thống nhất.
- Duplication mã mới nằm trong giới hạn.
- Complexity mới cần được review nếu vượt ngưỡng.
- Findings legacy được quản lý trong backlog riêng theo owner và ưu tiên.

Không dùng baseline để che finding mới. Khi một đoạn mã cũ được sửa, phần thay đổi có thể thuộc new-code scope tùy định nghĩa nền tảng. Kiểm tra chính xác cách công cụ tính new code và cách PR diff được gửi.

### Lập backlog legacy

Mỗi finding legacy nên có:

- Rule/finding key và vị trí hiện tại.
- Severity/priority và tác động.
- Module/owner.
- Trạng thái và lý do chưa sửa.
- Kế hoạch hoặc điều kiện xử lý.
- Liên kết ticket/PR nếu có.

Không cần sửa toàn bộ legacy trong một lần. Có thể ưu tiên vulnerability nghiêm trọng, bug có khả năng ảnh hưởng người dùng và code smell nằm trên đường thay đổi thường xuyên. Theo dõi xu hướng để bảo đảm backlog không tăng nhanh hơn khả năng xử lý.

## 14. Duplication và complexity trong thực hành

### Duplication

Duplication có thể xuất hiện khi nhiều module copy cùng logic tính chiết khấu, validation hoặc rounding. Trước khi refactor, xác định:

- Các đoạn code có cùng ý nghĩa nghiệp vụ hay chỉ giống cú pháp?
- Chúng có thay đổi cùng nhau không?
- Abstraction dùng chung có tạo coupling không cần thiết không?
- Có test chứng minh hành vi trước/sau tương đương không?

Không nên trích xuất một helper chung chỉ để giảm metric nếu hai đoạn code có ý nghĩa khác nhau hoặc thay đổi theo quy tắc riêng. Metric là tín hiệu để review, không phải mục tiêu tối ưu độc lập.

### Complexity

Complexity tăng khi hàm có nhiều điều kiện, vòng lặp, nhánh lồng nhau hoặc đường đi khác nhau. Cách xử lý:

1. Xác định nhánh nghiệp vụ và điều kiện biên.
2. Đặt tên cho điều kiện phức tạp.
3. Tách validation hoặc quyết định nghiệp vụ thành hàm nhỏ nếu giúp rõ trách nhiệm.
4. Dùng guard clause khi giảm nesting mà vẫn dễ đọc.
5. Viết test trước/sau cho mọi nhánh quan trọng.
6. Chạy lại analyzer và so sánh metric trên đúng commit.

Không tối ưu complexity bằng cách chuyển logic sang nhiều hàm nhỏ khó hiểu hoặc gom nhiều điều kiện vào biểu thức boolean dài. Mục tiêu là làm luồng điều khiển dễ đọc và dễ kiểm thử.

## 15. Xử lý ngoại lệ và false positive

Có trường hợp finding không áp dụng hoặc rule nhận diện sai do thiếu ngữ cảnh. Ngoại lệ cần có bằng chứng và phạm vi hẹp.

Một bản ghi exception nên nêu:

- Finding/rule cụ thể.
- File/module và phạm vi ảnh hưởng.
- Lý do kỹ thuật.
- Bằng chứng review hoặc test.
- Người phê duyệt và owner.
- Ngày tạo, ngày hết hạn hoặc điều kiện xem xét lại.
- Liên kết ticket/PR.

Không tắt rule toàn project chỉ để bỏ một finding. Không đánh dấu accepted risk vô thời hạn nếu rủi ro có thể thay đổi. Khi mã thay đổi đáng kể, cần đánh giá lại exception.

## 16. Chẩn đoán khi pipeline không cho kết quả như mong đợi

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| Build pass nhưng không có analysis mới | Workflow graph, scanner task/command và log upload. | Gọi đúng task scanner; không giả định build tự chạy analysis. |
| Coverage bằng 0 hoặc report thiếu | Test execution, JaCoCo agent, report path và source mapping. | Tạo XML report trước scanner và xác minh file tồn tại. |
| Scanner chạy nhưng server không có snapshot | Project key, URL, token, upload response và analysis task ID. | Sửa cấu hình kết nối/quyền và chạy lại trên cùng SHA. |
| Gate vẫn pending | Server-side processing và cơ chế wait/callback. | Đợi analysis task hoàn tất hoặc cấu hình tích hợp gate phù hợp. |
| IDE và CI báo findings khác nhau | Plugin version, profile, JDK, scope và cache. | Đồng bộ nguồn chuẩn và so sánh cấu hình hiệu lực. |
| PR mới dùng gate result cũ | Head SHA, run ID và analysis ID. | Đánh dấu run cũ stale; chỉ dùng kết quả đúng head hiện tại. |
| Gate fail vì legacy code | New-code definition và baseline. | Thiết lập chính sách new code có lịch sử và owner. |
| Gate pass dù scanner lỗi | `continue-on-error`, `|| true`, skipped job và aggregate check. | Làm lỗi bắt buộc truyền lên required status check. |

Không kết luận từ một biểu tượng xanh trên CI. Cần kiểm tra từng mắt xích: trigger, job, scanner, report, upload, server task, Quality Gate và status check.

## 17. Kịch bản thực hành theo từng chặng

Thực hiện lần lượt và lưu bằng chứng cho từng chặng.

### Chặng A — Build và test local

1. Tạo repository theo cấu trúc đã nêu.
2. Thêm `DiscountCalculator` và unit test.
3. Cấu hình Maven Compiler, Surefire và JaCoCo.
4. Chạy `./mvnw -B clean verify`.
5. Xác nhận test report, JaCoCo XML và HTML report tồn tại.
6. Nếu JaCoCo check fail, đọc report để xác định nhánh chưa được test thay vì hạ ngưỡng ngay.

**Bằng chứng cần lưu:** JDK/Maven version, log build, test count, JaCoCo XML và kết quả coverage check.

### Chặng B — Thiết lập analyzer và profile

1. Tạo project phân tích cho repository.
2. Chọn hoặc tạo Quality Profile Java.
3. Bật nhóm rule correctness, security và maintainability cần thiết.
4. Xác nhận rule parameters và severity.
5. Cấu hình scanner project key, server URL và coverage report path.
6. Cấp token qua secret store.
7. Chạy scanner trên cùng commit vừa test.
8. Ghi analysis ID và xác nhận server đã xử lý xong.

**Bằng chứng cần lưu:** scanner version, profile identity, source SHA, command (đã loại secret), upload response và analysis task status.

### Chặng C — Tạo Quality Gate

1. Tạo gate theo các ngưỡng minh họa của bài.
2. Đặt phạm vi new code rõ ràng.
3. Bảo đảm coverage report được nhập trước khi đánh giá.
4. Kiểm tra gate pass với trạng thái hiện tại.
5. Tạo một thay đổi test thiếu để thử tình huống coverage không đạt.
6. Thử một finding blocking trong môi trường thực hành.
7. Xác nhận gate fail và PR status check nhận đúng kết quả.

**Bằng chứng cần lưu:** gate conditions, metric values, pass/fail result và analysis ID.

### Chặng D — Tích hợp PR/CI

1. Thêm workflow CI với JDK đã pin.
2. Chạy build/test/coverage.
3. Chạy scanner và đợi gate theo khả năng tích hợp.
4. Gắn check với PR/head SHA.
5. Cấu hình branch protection/ruleset yêu cầu check tổng hợp.
6. Thử PR thay đổi source, PR chỉ thay đổi tài liệu và PR có finding.
7. Thử scanner lỗi hoặc report thiếu để chắc chắn pipeline không pass giả.
8. Kiểm tra PR từ fork theo chính sách bảo mật.

**Bằng chứng cần lưu:** workflow run ID, job status, source SHA, analysis ID, Quality Gate result và PR check context.

### Chặng E — Triage và cải tiến

1. Lấy ít nhất ba findings thuộc các nhóm khác nhau.
2. Phân loại bug, security hotspot/vulnerability và maintainability/complexity.
3. Gán owner và ưu tiên.
4. Sửa ít nhất một finding và bổ sung test hồi quy.
5. Chạy lại analysis trên commit mới.
6. Xác nhận finding được đóng hoặc trạng thái được cập nhật đúng.
7. Ghi nhận một exception nếu có finding thực sự không áp dụng, kèm lý do và thời hạn.

**Bằng chứng cần lưu:** finding key, trạng thái trước/sau, PR sửa, test và người xác nhận.

## 18. Bài kiểm tra tình huống

Sử dụng các tình huống sau để tự kiểm tra thiết kế.

| Tình huống | Kết quả mong đợi |
|---|---|
| Developer commit code nhưng quên test | Hook hoặc CI cung cấp phản hồi; CI vẫn là kiểm soát bắt buộc. |
| Build pass nhưng scanner task không được gọi | Required check không được pass; pipeline báo thiếu analysis. |
| JaCoCo XML không tồn tại | Gate không được coi coverage là đạt; job báo report missing. |
| Coverage giảm do thêm nhánh mới không có test | Gate new-code fail hoặc cảnh báo theo policy. |
| Scanner upload thành công nhưng server còn pending | Check tiếp tục chờ hoặc fail khi timeout; không pass sớm. |
| PR head đổi trong khi run cũ chạy | Run cũ stale/superseded; kết quả mới gắn với head SHA mới. |
| Finding là security hotspot | Chuyển người review có chuyên môn; không tự động đóng như false positive. |
| Finding legacy ngoài new-code scope | Ghi backlog và owner; không để nó làm gate PR mới sai lệch. |
| Rule profile được thay đổi | Lưu audit/version và đánh giá ảnh hưởng trước khi rollout. |
| PR từ fork không có secret | Dùng luồng phân tích an toàn; không cấp secret bằng trigger đặc quyền để chạy mã fork. |

## 19. Tiêu chí nghiệm thu bài thực hành

Bài thực hành được xem là hoàn thành khi có thể chứng minh các điều kiện sau:

- [ ] Repository có cấu trúc rõ và Maven Wrapper được commit.
- [ ] JDK/compiler version được khai báo và kiểm tra trong CI.
- [ ] `DiscountCalculator` có logic đủ để kiểm thử các nhánh.
- [ ] Unit test kiểm tra kết quả, trường hợp biên và đầu vào không hợp lệ.
- [ ] `./mvnw clean verify` chạy được trong môi trường sạch.
- [ ] JaCoCo XML/HTML report được tạo và có thể đọc.
- [ ] Static analyzer chạy trên đúng source/bytecode và commit SHA.
- [ ] Quality Profile có rule/parameters đã được review.
- [ ] Quality Gate có điều kiện coverage, duplication và findings cho mã mới.
- [ ] CI chờ kết quả analysis/gate hoặc kiểm tra trạng thái server qua cơ chế được hỗ trợ.
- [ ] PR hiển thị required status check gắn với đúng head SHA.
- [ ] Analysis bị skip, error hoặc thiếu report không thể tạo trạng thái pass giả.
- [ ] Findings được phân loại, gán owner và xử lý có bằng chứng.
- [ ] Legacy findings có baseline/backlog riêng nếu dự án cần.
- [ ] Tool/profile/gate version và lịch sử thay đổi có thể truy vết.
- [ ] Không có token hoặc secret trong source, log, artifact hay cache.

## 20. Hồ sơ bằng chứng nên bàn giao

Để người khác có thể review và tái lập, lưu một gói bằng chứng tối thiểu:

| Bằng chứng | Nội dung |
|---|---|
| Repository commit | URL repository nội bộ, commit SHA và nhánh. |
| Toolchain | JDK, Maven Wrapper, plugin và scanner versions. |
| Build/test | Log hoặc CI run ID, test summary và kết quả verify. |
| Coverage | JaCoCo XML/HTML report và metric line/branch. |
| Analysis | Analysis ID, source scope, scanner status và findings. |
| Profile | Quality Profile, rule IDs/parameters quan trọng và version/snapshot. |
| Gate | Conditions, threshold, metric values và pass/fail result. |
| PR | PR ID, head/base SHA và required check context. |
| Triage | Finding key, phân loại, owner, trạng thái và PR sửa. |
| Exception | Lý do, bằng chứng, người phê duyệt và ngày xem xét lại. |

Không đưa secret vào gói bằng chứng. Nếu report chứa source snippet hoặc thông tin bảo mật, lưu trong hệ thống có phân quyền và retention phù hợp.

## 21. Mở rộng sau bài thực hành

Sau khi vòng kiểm tra hoạt động ổn định trên dự án nhỏ, có thể mở rộng:

- Thêm module và kiểm tra dependency graph.
- Bổ sung SAST, dependency scanning và secret scanning.
- Tạo profile riêng cho từng ngôn ngữ nhưng giữ policy chung.
- Chạy test theo module hoặc shard nếu thời gian pipeline tăng.
- Dùng cache dependency có key phù hợp; không cache report/gate sai snapshot.
- Theo dõi trend coverage, duplication, complexity và remediation time.
- Thiết lập retention cho analysis history, CI logs và release evidence.
- Kiểm tra drift giữa IDE, CI và máy chủ.
- Tách PR validation khỏi workflow publish/deploy có quyền cao.
- Định kỳ rà soát rule/profile/gate để giảm false positive và tránh policy lỗi thời.

Không mở rộng mọi tính năng cùng lúc. Hãy chọn thay đổi theo dữ liệu vận hành: thời gian pipeline, loại finding thường gặp, tỷ lệ report thiếu, mức độ false positive và khả năng xử lý của nhóm.

## Kết luận

Vòng kiểm tra liên tục cho một dự án Java nhỏ cần kết nối mã nguồn, test, coverage, static analysis, Quality Profile, Quality Gate và CI thành một quy trình có thể truy vết. Developer nhận phản hồi sớm khi commit; PR nhận kết quả trên đúng head SHA; CI không cho qua khi analysis bị bỏ qua hoặc thiếu report; nhóm phân loại findings và cải thiện mã mới theo bằng chứng. Khi các rule, metric, gate và lịch sử được quản lý rõ ràng, chất lượng mã trở thành một phần của quy trình phát triển hằng ngày thay vì một đợt kiểm tra rời rạc trước khi phát hành.
