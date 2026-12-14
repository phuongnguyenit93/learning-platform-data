# Chứng minh cổng chất lượng thực sự hoạt động bằng vi phạm có kiểm soát

## Mục tiêu học tập

Một nhóm Java đã cấu hình Checkstyle, PMD, SpotBugs hoặc công cụ SAST; bảng điều khiển CI hiển thị màu xanh và pull request được merge. Nhưng **CI xanh chưa chứng minh cổng chất lượng (*quality gate*) thực sự chặn được lỗi mới**. Có thể analyzer không chạy, rule không được bật, file nằm ngoài phạm vi quét, cảnh báo không làm lệnh build trả mã lỗi, hoặc status check trên pull request không bị bắt buộc.

Cách kiểm tra trực tiếp nhất là **thử một vi phạm có kiểm soát**: cố ý tạo một lỗi nhỏ, vô hại và dễ nhận diện trong môi trường thử nghiệm được cách ly, rồi quan sát hệ thống có phản ứng đúng hay không. Đây là dạng *negative test* hoặc *canary test* cho chính pipeline kiểm tra chất lượng. Sau đó phải xóa vi phạm, chạy lại để chứng minh code hợp lệ vẫn đi qua gate.

Bài thuộc chương **Báo cáo và CI**, học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Chủ đề giúp chuyển hiểu biết về phân tích tĩnh mã nguồn/bytecode, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng và cảnh báo bảo mật thành **bằng chứng vận hành** trong IDE, Maven/Gradle và CI.

Sau bài này, bạn có thể:

- Giải thích vì sao **bật plugin** khác với **rule thực sự chạy và chặn merge**.
- Thiết kế thử nghiệm có **đầu vào sạch** và **đầu vào cố ý vi phạm** nhằm kiểm tra toàn bộ chuỗi detector → report → exit code → CI job → branch protection.
- Tạo canary an toàn bằng Java và Checkstyle `AvoidStarImport`, không cần cài một lỗi bảo mật nguy hiểm vào mã sản phẩm.
- Kiểm chứng cấu hình Maven/Gradle, phạm vi module, mức cảnh báo, baseline, suppression và ngưỡng quality gate.
- Phân biệt thất bại đúng kỳ vọng với lỗi compilation, network, timeout hoặc tool không chạy.
- Kiểm tra rằng job **thực sự là required check** đối với nhánh đích, thay vì chỉ là một job hiển thị màu đỏ.
- Ghi bằng chứng có thể tái lập, khôi phục môi trường sau thử nghiệm và đưa self-test của gate vào quy trình thay đổi policy.

**Giới hạn:** đây là bài thực hành kiểm chứng pipeline, không phải xác nhận một repository cụ thể đã được kiểm tra. Mọi log, tên job, commit và kết quả minh họa phải được thay bằng bằng chứng từ lần chạy thật.

## 1. Cổng chất lượng là gì và nằm ở đâu?

**Quality gate** là chính sách quyết định một thay đổi có đủ điều kiện đi tiếp, được merge hoặc phát hành hay không. Gate có thể dùng kết quả từ nhiều nguồn: compiler warnings, unit tests, static analysis, dependency scanning, coverage, review hoặc các tiêu chí nội bộ.

Trong ngữ cảnh phân tích tĩnh, ta cần phân biệt bốn lớp:

1. **Detector:** công cụ có phân tích đúng file/class và rule đã định không?
2. **Diagnostic/report:** công cụ có ghi nhận vi phạm thành finding nhận diện được không?
3. **Build/CI status:** finding đó có khiến lệnh hoặc job thất bại theo chính sách không?
4. **Repository policy:** check thất bại có thực sự ngăn merge lên nhánh cần bảo vệ không?

```mermaid
flowchart LR
    A["Source + bytecode + cấu hình"] --> B["Analyzer chạy rule"]
    B --> C["Finding được phát hiện"]
    C --> D["Build/gate đánh giá ngưỡng"]
    D --> E["CI job: success/failure"]
    E --> F["Required status check trên PR"]
    F --> G{"Có cho merge?"}
```

Một chuỗi chỉ được xem là đã kiểm chứng nếu **từng mắt xích có bằng chứng**. Nếu rule phát hiện nhưng lệnh luôn trả exit code 0, đó có thể là chế độ báo cáo (*report-only*). Nếu lệnh thất bại nhưng branch protection không yêu cầu job, developer có thể vẫn merge bình thường.

### 1.1. Điều gì không được suy ra từ “build xanh”?

Một build xanh có thể chỉ chứng minh:

- Lệnh đã chạy theo cấu hình hiện tại.
- Không có finding vượt ngưỡng đã cấu hình trong phạm vi được phân tích.
- Job đã kết thúc với trạng thái thành công theo quy tắc runner.

Nó **không tự chứng minh**:

- Mọi module đều được quét.
- Mọi rule bảo mật quan trọng đều bật.
- Analyzer đã chạy hoàn tất mà không timeout.
- Cảnh báo quan trọng không bị baseline/suppression che.
- Một pull request mang lỗi mới chắc chắn bị chặn.
- Ứng dụng không còn NPE, SQL injection hoặc vi phạm nghiệp vụ.

### 1.2. Canary test khác unit test nghiệp vụ

Unit test nghiệp vụ hỏi: “Phương thức tính phí với dữ liệu X có trả Y không?”. Canary test của quality gate hỏi: **“Khi xuất hiện một vi phạm quy tắc xác định, hệ thống kiểm soát chất lượng có phát hiện và chặn đúng không?”**

Canary thường được thực hiện trong **repo sandbox hoặc nhánh thử nghiệm tách biệt**, rồi được loại bỏ. Không duy trì cố ý một lỗ hổng bảo mật trong mã production chỉ để chứng minh scanner còn sống.

## 2. Một quality gate hoạt động đúng phải thỏa những điều kiện nào?

Có thể phát biểu một tiêu chí kiểm chứng theo từng tầng:

| Tầng | Điều phải đúng | Bằng chứng nên lưu |
| --- | --- | --- |
| **Đầu vào** | Fixture vi phạm nằm trong tập source/class được quét | Path, module, commit |
| **Kích hoạt** | Analyzer và rule cụ thể được gọi với config mong muốn | Log plugin, rule ID/config |
| **Phát hiện** | Vi phạm được ghi nhận với location/rule đúng | Report hoặc log chẩn đoán |
| **Ngưỡng** | Finding đạt điều kiện fail theo policy | Severity, threshold, baseline |
| **Lệnh build** | Command quan trọng kết thúc không thành công do vi phạm | Exit code, error message |
| **CI job** | Runner chuyển lỗi command thành job failure | Job conclusion và step log |
| **PR policy** | Nhánh đích yêu cầu đúng check từ nguồn đáng tin | Ruleset/branch protection và PR thử nghiệm |
| **Khôi phục** | Khi loại vi phạm, cùng pipeline hoàn tất bình thường | Lần chạy sạch sau khi revert |

**Không được gộp các bằng chứng thành một chữ “PASS” duy nhất.** Ví dụ, thấy finding trong SARIF nhưng job thành công là bằng chứng rằng **scanner hoạt động**, chưa phải bằng chứng **gate chặn được**.

### 2.1. Phát biểu kiểm chứng đủ hẹp

Phát biểu phù hợp:

> “Trên revision thử nghiệm, rule `AvoidStarImport` của Checkstyle đã báo dòng import wildcard trong `src/main/java`; Maven goal `checkstyle:check` khiến job `quality-check` thất bại, và required status check cùng tên ngăn merge vào nhánh mục tiêu. Sau khi bỏ wildcard import, cùng pipeline thành công.”

Phát biểu không phù hợp:

> “Đã có canary nên mọi SAST rule đều ngăn được mọi lỗ hổng.”

Một canary **kiểm tra đúng đường của rule và chính sách đã chọn**; các rule/analyzer khác phải có bằng chứng tương ứng, đặc biệt nếu chúng dùng task hoặc ngưỡng riêng.

## 3. Chọn vi phạm có kiểm soát: dễ phát hiện, an toàn, đảo ngược được

Một canary chất lượng có những đặc điểm:

- **Xác định:** biết chính xác rule nào phải phát hiện.
- **Vô hại:** không cần tạo SQL injection, rò bí mật hoặc thay đổi logic nghiệp vụ.
- **Nhỏ:** chỉ thay một file hoặc một dòng trong scope kiểm tra.
- **Phân biệt được:** không gây lỗi cú pháp/compile trước khi analyzer chạy.
- **Đảo ngược được:** có commit/patch riêng và có cách revert rõ ràng.
- **Phạm vi thử nghiệm:** không trộn với thay đổi feature hoặc dữ liệu production.
- **Có control sạch:** bỏ canary đi thì pipeline phải trở lại trạng thái mong đợi.

### 3.1. Ví dụ tốt: wildcard import cho Checkstyle

```java
package com.example.gateprobe;

import java.util.*; // Canary: rule AvoidStarImport phải báo.

public final class GateCanary {
    private GateCanary() {
    }

    public static List<String> values() {
        return List.of("ok");
    }
}
```

File trên **biên dịch được với Java phù hợp** nhưng có import dạng `*`. Rule Checkstyle `AvoidStarImport` được thiết kế để phát hiện kiểu import này khi không có ngoại lệ cho phép.

Ưu điểm: không sửa hành vi quan trọng; chỉ dùng một rule style dễ kiểm chứng; không cần endpoint, database hoặc payload bảo mật.

### 3.2. Vì sao không dùng lỗi syntax?

Nếu chèn:

```java
public class Broken {
    syntax error
}
```

build có thể fail ở `javac` **trước khi analyzer được chạy**. Ta mới chứng minh compiler chặn code Java sai cú pháp, **không chứng minh cổng Checkstyle/SAST hoạt động**.

Tương tự, cố ý làm JUnit test thất bại nhưng chưa nhìn thấy rule static analysis cũng không chứng minh analyzer đã chạy.

### 3.3. Vì sao không dùng lỗi bảo mật khai thác được?

Không nên thêm một truy vấn SQL nguy hiểm, endpoint không kiểm tra quyền hoặc lệnh shell nhận dữ liệu bên ngoài vào repo dùng chung. Một ca canary bảo mật nên được đặt trong **fixture cách ly, không deploy được**, và chỉ sử dụng cách mô phỏng an toàn theo rule cụ thể. Với phép thử vận hành gate đầu tiên, một vi phạm style đơn giản thường là lựa chọn tốt hơn.

**Kết luận cần giữ đúng mức:** canary Checkstyle chỉ chứng minh đường Checkstyle/quality gate đã chọn. Để chứng minh một rule taint security thực sự chạy, cần thêm probe riêng đúng source/sink model trong phạm vi kiểm soát, không suy từ canary style.

## 4. Thiết lập tối thiểu: Checkstyle XML và Maven

Ví dụ sau dùng **Maven Checkstyle Plugin 3.6.0** và rule `AvoidStarImport`. Cần kiểm tra yêu cầu JDK, dependency của dự án và phiên bản được tổ chức cho phép trước khi sao chép vào hệ thống thật.

### 4.1. File `config/checkstyle/checkstyle.xml`

```xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="TreeWalker">
        <module name="AvoidStarImport">
            <property name="severity" value="error"/>
        </module>
    </module>
</module>
```

Điều kiện thử nghiệm:

- `AvoidStarImport` thực sự được bật.
- Không cấu hình `allowClassImports=true` hoặc `excludes` làm miễn trừ `java.util` trong fixture.
- Chọn severity `error` để việc đối chiếu với ngưỡng `violationSeverity` rõ ràng.
- Config được version-control để máy local và CI đọc cùng nội dung.

### 4.2. Phần plugin trong `pom.xml`

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-checkstyle-plugin</artifactId>
            <version>3.6.0</version>
            <configuration>
                <configLocation>config/checkstyle/checkstyle.xml</configLocation>
                <failOnViolation>true</failOnViolation>
                <violationSeverity>error</violationSeverity>
                <consoleOutput>true</consoleOutput>
            </configuration>
            <executions>
                <execution>
                    <id>enforce-checkstyle</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Ý nghĩa:

- `configLocation` trỏ tới file cấu hình rule.
- `failOnViolation=true` yêu cầu Maven goal không thành công khi phát hiện vi phạm được xét.
- `violationSeverity=error` chọn mức severity thấp nhất được coi là vi phạm để xét fail ở cấu hình này.
- `consoleOutput=true` hỗ trợ quan sát các vấn đề trong log.
- Goal `check` được gắn vào phase `verify`, giúp `mvn verify` gọi nó trong dự án áp dụng cấu hình.

**Lưu ý:** goal `checkstyle:check` và các tham số của plugin cần đọc theo **phiên bản thực tế**; không coi đoạn XML là cấu hình chung cho PMD, SpotBugs hoặc SonarQube. Để kiểm tra, tham chiếu tài liệu chính thức ở cuối bài.

### 4.3. Vì sao phải gắn goal vào lifecycle?

Chỉ thêm plugin trong `pom.xml` nhưng **không bind goal cần thiết** vào lifecycle có thể khiến lệnh:

```bash
mvn -B clean verify
```

không thực hiện kiểm tra đang kỳ vọng. Một lệnh chạy độc lập:

```bash
mvn -B checkstyle:check
```

có thể chạy đúng goal nhưng **không chứng minh** pipeline sử dụng `verify` cũng gọi goal ấy. Phải kiểm tra **đúng command mà CI thật sự chạy**.

### 4.4. Vì sao chọn phase `verify` cho ví dụ?

Maven sẽ thực hiện các phase trước `verify` theo lifecycle, thường gồm compile/test theo cấu hình project. Điều này khiến ví dụ dễ nối vào một pipeline đã tồn tại.

Đổi phase có thể thay thời điểm scanner chạy và tập source/class sẵn có; với công cụ cần bytecode như SpotBugs, phải đảm bảo code đã được biên dịch trước bước phân tích. Không sao chép phase của Checkstyle cho mọi loại analyzer.

## 5. Thiết kế phép thử đối chứng: sạch và có vi phạm

Không chỉ tạo một file xấu rồi nhìn CI đỏ. Cần có **đối chứng sạch** để phân biệt lỗi rule với lỗi môi trường.

### 5.1. Trường hợp sạch

```java
package com.example.gateprobe;

import java.util.List;

public final class GateCanary {
    private GateCanary() {
    }

    public static List<String> values() {
        return List.of("ok");
    }
}
```

Với cấu hình chỉ bật `AvoidStarImport` như ví dụ, file này không chứa wildcard import. Nếu build vẫn fail, phải tìm nguyên nhân khác; **không được nói canary chứng minh gate chặn lỗi**.

### 5.2. Trường hợp xấu

Chỉ thay dòng import:

```diff
-import java.util.List;
+import java.util.*;
```

Cả hai phiên bản đều là Java hợp lệ. Rule `AvoidStarImport` phải có khác biệt rõ giữa hai phiên bản, miễn là file được quét và không bị suppression/exclusion.

### 5.3. Kỳ vọng tối thiểu

| Biến thể | Java compile | Finding `AvoidStarImport` | Maven gate | Ý nghĩa |
| --- | --- | --- | --- | --- |
| Sạch | Thành công nếu môi trường hợp lệ | Không có do canary này | Không fail vì canary | Đối chứng dương cho luồng hợp lệ |
| Wildcard import | Thành công nếu môi trường hợp lệ | Có | Fail do rule | Kiểm tra detector + threshold + exit |
| Wildcard import nhưng file bị exclude | Có thể thành công | Không có | Có thể pass | Phát hiện lỗ hổng coverage |
| Wildcard import nhưng goal không chạy | Có thể thành công | Không có | Có thể pass | Phát hiện pipeline thiếu analyzer |
| Wildcard import, tool lỗi trước lúc quét | Có thể không tới bước phân tích | Chưa xác định | Tùy policy | Không được tính là canary pass |

Thử nghiệm tốt không chỉ chứng minh “đỏ khi xấu” mà còn biết **đỏ vì sao**.

## 6. Quy trình chạy canary an toàn theo từng bước

### Bước 1 — Chọn môi trường và revision

- Dùng repo sandbox, fork test, hoặc một **nhánh tạm thời không dùng để phát hành**.
- Không chạy thử nghiệm có thể ảnh hưởng production hay khách hàng.
- Ghi commit nền, module Maven, JDK, plugin version và đường dẫn rule config.
- Đảm bảo nhánh thử nghiệm không lẫn thay đổi thật chưa được lưu lại.
- Chọn nơi đặt canary thuộc source set thực sự được policy quét.

### Bước 2 — Chạy bản sạch

Ví dụ command:

```bash
mvn -B -ntp clean verify
```

Chỉ đánh dấu **clean control PASS** khi command thực sự hoàn tất theo kỳ vọng. Lưu log và trạng thái runner. Nếu project có lỗi nền, phải xử lý hoặc ghi rõ trước khi thử canary.

### Bước 3 — Chèn vi phạm nhỏ

Trong bản sao/nhánh thử, đổi `java.util.List` thành `java.util.*` trong một file được phép kiểm tra. Không thay đồng thời rule, version, source set hoặc gate policy — nếu thay nhiều yếu tố, sẽ khó biết điều gì gây ra kết quả.

### Bước 4 — Chạy lại **cùng command**

```bash
mvn -B -ntp clean verify
```

Kỳ vọng có chẩn đoán về `AvoidStarImport` tại file canary và Maven thất bại **vì Checkstyle**.

Nếu build thất bại do test khác hoặc dependency download, đó **chưa phải bằng chứng** rule đã chặn import wildcard.

### Bước 5 — Kiểm tra kết quả tại đúng CI job

Nếu mục tiêu là kiểm chứng CI, cần chạy nhánh thử qua **đúng workflow, runner và cấu hình** của hệ thống, không chỉ trên máy local. Kiểm tra job conclusion, step log và artifact. Với required check, phải xác nhận PR không thể merge bình thường khi job ấy ở trạng thái thất bại.

### Bước 6 — Hoàn nguyên canary

Trả import về `java.util.List`, giữ nguyên config và chạy lại. Nếu gate sạch trở lại, có bằng chứng đối chứng trước–sau.

### Bước 7 — Lưu kết luận có giới hạn

Báo cáo phải nêu: rule gì, file nào, command nào, exit thế nào, CI job/check nào, branch policy nào và chưa kiểm tra gì.

**Không để canary bị merge vào nhánh sản phẩm.** Nếu thử trực tiếp trên PR sandbox, hãy xóa commit hoặc revert sau khi ghi bằng chứng.

## 7. Không chỉ nhìn mã thoát: xác nhận lỗi đúng nguyên nhân

Giả sử log hiện:

```text
[ERROR] ... AvoidStarImport ...
[ERROR] Failed to execute goal ... maven-checkstyle-plugin:...:check ...
[INFO] BUILD FAILURE
```

Đây là **minh họa dạng log**, không phải output thật từ repo này. Khi chạy trong môi trường cụ thể, phải kiểm tra:

1. Có tên rule hoặc thông điệp tương ứng `AvoidStarImport` không?
2. Đường dẫn/chỗ báo có đúng file canary không?
3. Có thông tin goal `checkstyle:check` và version đang chạy không?
4. Lệnh Maven trả **exit status khác 0** do violation hay do vấn đề khác?
5. Runner có nhận đúng exit status của lệnh Maven không?
6. Khi bỏ canary, cùng command có về trạng thái mong đợi không?

### 7.1. Phân biệt ba kiểu thất bại

| Trạng thái | Dấu hiệu | Có chứng minh gate bắt vi phạm? |
| --- | --- | --- |
| **Rule failure** | Finding đúng rule/file, Maven goal fail vì violation | Có, cho phần detector → build |
| **Infrastructure failure** | Dependency không tải, JDK sai, runner lỗi mạng | Không; chỉ biết pipeline thất bại |
| **Compilation/test failure** | Code không biên dịch hoặc unit test khác fail trước scanner | Không; chưa chứng minh analyzer thực thi |
| **Analyzer incomplete** | Timeout, crash, thiếu classpath/missing module | Không; cần sửa phân tích hoặc trạng thái incomplete |
| **Gate bypass** | Finding có nhưng exit code 0 hoặc CI vẫn success | Không; detector chạy nhưng gate chưa enforce |

### 7.2. Một phép thử thất bại vì đúng lý do mới có giá trị

Đừng xây self-test kiểu:

```text
run build
assert exit_code != 0
```

mà không kiểm tra **loại lỗi**. Nếu Maven fail do repository server không truy cập được, phép thử như vậy vẫn xanh giả. Cần yêu cầu cả **diagnostic tương ứng** và **trạng thái fail**.

Tương tự, log có `AvoidStarImport` nhưng process kết thúc 0 chỉ chứng minh rule được report; kiểm tra gate chưa đạt.

## 8. Bẫy khiến CI luôn xanh dù có finding

Có nhiều cấu hình cho phép analyzer xuất cảnh báo mà không chặn build.

### 8.1. `failOnViolation=false`

Ví dụ trong Maven Checkstyle Plugin:

```xml
<failOnViolation>false</failOnViolation>
```

Đây có thể là chế độ quan sát có chủ đích, nhưng **không phải gate chặn vi phạm**. Nếu policy yêu cầu chặn, phải đổi cấu hình hoặc có một bước gate khác đánh giá report và trả failure.

### 8.2. Ngưỡng severity cao hơn finding

Ví dụ rule báo severity `warning` nhưng `violationSeverity=error`, finding ở mức `warning` có thể không thuộc tập vi phạm dùng để fail theo ngưỡng plugin.

Khi canary không chặn, phải xem cả **severity mà rule phát ra** và **threshold mà goal áp dụng**, không chỉ việc log có warning.

### 8.3. Analyzer bị skip hoặc không bind

Các khả năng cần kiểm tra:

- Plugin cấu hình dưới `pluginManagement` nhưng không được áp dụng/thực thi như dự kiến.
- Goal có trong POM nhưng không bind vào lifecycle mà CI chạy.
- Profile chứa plugin không được kích hoạt.
- Command CI truyền cờ skip tương ứng.
- Job chỉ chạy `test` trong khi goal kiểm tra gắn vào `verify`.
- Một module con không kế thừa/có kích hoạt cấu hình tương đương.
- Task Gradle có điều kiện `onlyIf` hoặc bị exclude.

Không nên đoán. Xem effective POM hoặc cấu hình đã resolve, task graph và log thực tế khi điều tra.

### 8.4. Shell che exit code

Các mẫu nguy hiểm khi mong muốn chặn build:

```bash
mvn -B -ntp clean verify || true
```

hoặc pipeline dùng một script có đoạn:

```bash
mvn -B -ntp clean verify
echo "done"
```

Nếu shell/script không truyền đúng exit code của Maven, job có thể kết thúc thành công dù bước analyzer thất bại. Cách xử lý phụ thuộc shell và runner: cần dùng lỗi để **kết thúc script/job không thành công**, không mặc định mọi môi trường tự propagate.

### 8.5. CI step được phép thất bại

Một số CI cho phép khai báo **continue on error**, **allow failure** hoặc tương tự. Đây có thể là chế độ report-only, nhưng khi dùng cho gate bắt buộc, job có thể thành công dù scanner đỏ.

**Không nên coi status của một step là status bắt buộc của toàn pipeline** nếu runner có cơ chế bỏ qua thất bại.

## 9. Kiểm tra đúng phạm vi: file, module, bytecode, nhánh

Một canary được đặt sai vị trí có thể không bao giờ được quét.

### 9.1. File thuộc source set nào?

Với Maven, thử nghiệm Checkstyle ví dụ nên đặt trong:

```text
src/main/java/com/example/gateprobe/GateCanary.java
```

Nếu chỉ quét production source mà lại đặt trong `src/test/java`, report có thể không xuất hiện. Cần kiểm tra `includeTestSourceDirectory`, excludes hoặc cấu hình tương đương của phiên bản plugin đang dùng.

### 9.2. Multi-module Maven

```text
root
├── api
├── core
└── billing
```

Một plugin chạy ở module `api` không tự chứng minh `billing` được kiểm tra. Với reactor build, cần xem những module nào thực thi goal và module nào bị skip. Một fixture trong module được quét **phải** tạo finding.

### 9.3. Source analyzer và bytecode analyzer khác nhau

Checkstyle kiểm tra cấu trúc mã nguồn. SpotBugs thường cần các class file đã biên dịch. Một phép thử cho SpotBugs phải:

- Đặt code trong module thực sự được compile.
- Bảo đảm analyzer đọc đúng artifact.
- Chọn một bug pattern được tool/rule phiên bản đó hỗ trợ.
- Tránh lỗi compile khiến bytecode không tồn tại.
- Không suy từ Checkstyle canary rằng SpotBugs cũng được kích hoạt.

### 9.4. Phạm vi “new code” và baseline

Nếu gate chỉ chặn finding **mới** nhưng canary đã có trong baseline, pipeline có thể pass theo thiết kế. Để thử đúng chính sách, canary phải là finding mới, không bị baseline, suppression hoặc allowlist che.

Một baseline không chứng minh finding cũ là an toàn; nó chỉ là **mốc so sánh**. Việc chứng minh gate bắt **một finding mới** khác với việc chứng minh nó xử lý **nợ tồn đọng** theo chính sách riêng.

## 10. Kiểm tra severity, threshold và quyết định của gate

Một lỗi hiển thị trong report chưa chắc vượt ngưỡng gate.

| Cấu hình | Quan sát | Kết luận |
| --- | --- | --- |
| Rule enabled, error, gate fail on error | Finding xuất hiện và command fail | Đường fail có thể hoạt động |
| Rule enabled, warning, gate chỉ fail error | Finding xuất hiện, command pass | Chính sách cho warning đi qua |
| Rule disabled | Không finding, command pass | Không chứng minh loại vi phạm được kiểm tra |
| File excluded | Không finding, command pass | Không bao phủ fixture |
| Finding suppressed | Không hiện hoặc không tính gate | Cần xem suppression có hợp lệ không |
| Finding trong baseline | Không được tính là mới | Cần biết gate bảo vệ new code hay tất cả |
| Analyzer timeout | Không đầy đủ dữ liệu | Phải theo policy incomplete, không coi là an toàn |

### 10.1. “Gate không chặn warning” có phải lỗi không?

Chưa chắc. Nếu chính sách đã phê duyệt nói warning style chỉ cần hiển thị, kết quả ấy **đúng theo policy**, không phải bug của plugin.

Nhưng nếu đội ngũ tuyên bố “mọi warning mới đều chặn merge”, canary `warning` pass là **bằng chứng gate không đáp ứng tuyên bố**.

Trước khi thử, phải viết **kỳ vọng cụ thể**. Không thay kỳ vọng sau khi thấy kết quả để diễn giải thành công.

### 10.2. Đừng chỉ kiểm tra số lượng finding

Một gate dựa trên `numberOfIssues > 0` có thể bị nhiễu bởi lỗi style nhỏ; còn gate chỉ dựa `severity=critical` có thể bỏ sót bug nghiêm trọng bị gắn nhãn thấp. Khi thiết kế phép thử, chọn **rule, severity, source scope và điều kiện chặn** sát tiêu chí thật.

Nếu gate của dự án yêu cầu **0 issue bảo mật mới mức high**, phải dùng một probe phù hợp với nhóm security/rule đó trong môi trường an toàn; wildcard import không chứng minh security gate.

## 11. Từ CI job thất bại tới PR bị chặn: một bước riêng

Nhiều nhóm kiểm tra được Maven trả exit code 1 nhưng **chưa bao giờ kiểm chứng nhánh chính có yêu cầu check đó**. CI đỏ chỉ giúp ngăn merge nếu repository policy thực sự áp đặt nó, hoặc nhóm tự có quy trình kiểm soát bắt buộc tương đương.

### 11.1. Ví dụ workflow GitHub Actions

Đây là ví dụ một workflow chạy Maven; tên action/version cần đối chiếu và pin theo chính sách bảo mật của tổ chức khi áp dụng thật:

```yaml
name: Static quality gate

on:
  pull_request:
  push:
    branches: [main]

jobs:
  quality-check:
    name: quality-check
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven
      - name: Maven verify
        run: mvn -B -ntp clean verify
```

Ví dụ này **tạo và chạy một CI job**. Để thực sự ngăn merge, còn cần cấu hình **branch protection/ruleset** yêu cầu status check `quality-check` ở nhánh đích. Workflow YAML tự nó **không bật required status checks**.

### 11.2. Cách thử required check

Trong repo hoặc tổ chức được phép kiểm thử:

1. Thiết lập nhánh đích được bảo vệ bằng rule yêu cầu đúng check.
2. Dùng một PR sandbox chứa canary, không có dữ liệu hay mã nguy hiểm.
3. Xem job `quality-check` **thực sự kết luận failure** vì rule đã chọn.
4. Xem UI/API policy có **ngăn merge theo đường bình thường** hay không.
5. Kiểm tra liệu có đặc quyền bypass hoặc cơ chế merge khác làm mất bảo đảm.
6. Revert canary, đợi job chạy lại trên commit mới và xác nhận trạng thái hợp lệ.
7. Lưu evidence về quy tắc bảo vệ và kết quả hai lần chạy.

Không cần thực sự merge vi phạm. Chỉ cần xác minh merge bị chặn trong môi trường thử nghiệm rồi dọn canary.

### 11.3. Đặc biệt lưu ý trạng thái skipped/neutral

Trên GitHub, **required status checks** có những ngữ nghĩa chấp nhận trạng thái không đơn giản là “chỉ success”; tài liệu GitHub nêu `successful`, `skipped` hoặc `neutral` có thể được coi là đáp ứng yêu cầu trong những trường hợp tương ứng.

Vì vậy, nếu một **job kiểm tra bắt buộc** có thể tự bị skip mà vẫn thỏa điều kiện, hãy rà soát biểu thức `if`, path filters, trigger và thiết kế ruleset để tránh đường bypass. Ngược lại, một **workflow hoàn toàn không chạy** do filter có thể để required check ở trạng thái pending; không được đánh đồng mọi loại skip với một kết quả duy nhất.

### 11.4. Check name và nguồn check

Tên check phải ổn định, đủ phân biệt. Nếu hai workflow dùng cùng tên job, required check có thể trở nên mơ hồ. Một số nền tảng cho phép ràng buộc check với ứng dụng/nguồn tin cậy; nên cân nhắc khi threat model có nguy cơ giả mạo status.

Không được coi việc một user có quyền bypass branch protection là bằng chứng gate lỗi; nhưng **tuyên bố bảo đảm phải ghi rõ những vai trò hoặc đường có quyền bypass**.

## 12. Thiết kế phép thử theo “fail closed” cho analyzer không hoàn tất

Một lỗi tiềm ẩn khác: công cụ phân tích bị timeout, mất classpath hoặc crash nhưng CI vẫn pass vì không xuất ra finding nào.

### 12.1. Ba trạng thái độc lập

```text
ANALYSIS_EXECUTION:
  COMPLETE / INCOMPLETE / ERROR

FINDING_EVALUATION:
  NO_VIOLATION / VIOLATION / NOT_EVALUABLE

GATE_DECISION:
  PASS / FAIL / NEEDS_APPROVAL
```

Ví dụ:

```text
Analyzer: INCOMPLETE
Finding evaluation: NOT_EVALUABLE
Gate: FAIL (nếu phân tích này là yêu cầu bắt buộc)
```

Không chuyển:

```text
Analyzer: ERROR
Findings: 0
Gate: PASS
```

chỉ vì report không sinh. Một **kết quả phân tích lỗi** khác với **kết quả phân tích hoàn tất và không thấy vi phạm**.

### 12.2. Thử lỗi công cụ một cách có kiểm soát

Trong sandbox có thể tạo **một cấu hình không hợp lệ có chủ đích** hoặc dùng cách mock/simulate trạng thái scanner error, rồi xác nhận pipeline xử lý đúng theo policy.

Nhưng không nên làm test phá hủy môi trường (xóa credential, làm rớt service chung) hoặc giả mạo lỗi mạng của production. Lưu config diff và đảm bảo lỗi được khôi phục.

### 12.3. Tại sao không đủ nếu chỉ kiểm tra exit code?

Một tool có thể trả exit code 0 dù chỉ hoàn thành một phần hoặc xuất cảnh báo incomplete trong log/artifact. Cần đọc hợp đồng exit code và status của **đúng tool/version**, không áp một quy tắc duy nhất cho mọi analyzer.

Với tool có metadata coverage, gate nên kiểm tra đủ những module, rule set và trạng thái hoàn tất đã cam kết.

## 13. Ma trận phép thử tối thiểu cho một gate

Một **ma trận kiểm chứng** giúp tránh kết luận từ một thử nghiệm đơn lẻ:

| Mã test | Trường hợp | Kỳ vọng | Điều được chứng minh nếu đúng |
| --- | --- | --- | --- |
| G0 | Code sạch, scanner hoạt động | PASS | Đối chứng sạch |
| G1 | Canary có rule match | Finding + build FAIL | Rule và ngưỡng build |
| G2 | G1 trên PR được bảo vệ | CI failure + merge bị chặn | Required check thực sự áp dụng |
| G3 | Revert canary, không đổi config | PASS | Canary là nguyên nhân khác biệt |
| G4 | Scanner không chạy/không hoàn tất trong sandbox | FAIL hoặc NEEDS_APPROVAL theo policy | Không pass giả khi incomplete |
| G5 | Finding severity thấp hơn ngưỡng chặn | Theo policy đã ghi | Threshold hoạt động như thiết kế |
| G6 | Finding mới trong module khác cần bảo vệ | Theo policy đã ghi | Coverage multi-module |
| G7 | Finding đã có baseline | Theo policy baseline | Phân biệt new/existing |
| G8 | Rule bị suppress hợp lệ trong scope hẹp | Theo policy suppression | Exemption không mở rộng quá mức |
| G9 | Một rule bảo mật quan trọng có probe riêng | Theo policy security | Không suy rộng từ canary style |

Không nhất thiết chạy G0–G9 trong mọi PR. Thường nên chạy **G0/G1/G3 khi cấu hình thay đổi**, và G2, G4–G9 ở các đợt kiểm chứng policy hoặc workflow quan trọng. Lịch chạy do nhóm quyết định theo chi phí và mức rủi ro.

### 13.1. Kiểm thử canary định kỳ có giá trị gì?

Plugin, runner, branch policy hoặc template CI có thể thay đổi mà không làm code nguồn thay đổi. Một self-test có lịch/trigger phù hợp giúp phát hiện **drift cấu hình**. Tuy nhiên, không nên tự động chèn mã vi phạm vào nhánh sản phẩm; hãy chạy trong sandbox hoặc fixture/test repository chuyên dụng.

## 14. Cách viết bằng chứng: không chỉ dán screenshot đỏ/xanh

Một hồ sơ tốt cần cho người khác **tái chạy hoặc độc lập kiểm tra kết quả**.

```text
QUALITY_GATE_PROBE_ID:
DATE_AND_OWNER:
REPOSITORY_OR_SANDBOX:
BASELINE_REVISION:
CANARY_REVISION:
CLEAN_REVISION:
MODULE_AND_SOURCE_PATH:
RULE_AND_ANALYZER_VERSION:
RULE_CONFIGURATION:
EXPECTED_SEVERITY_AND_THRESHOLD:
BUILD_COMMAND:
ANALYSIS_COMPLETION:
DETECTED_FINDING:
BUILD_EXIT_STATUS:
CI_JOB_NAME_AND_CONCLUSION:
REQUIRED_CHECK_RULE:
PR_MERGE_OUTCOME:
REVERT_AND_CLEAN_RERUN:
EVIDENCE_ARTIFACTS:
LIMITATIONS:
```

Các trường `REVISION`, `BUILD_EXIT_STATUS`, `JOB_NAME` phải được lấy từ **chạy thật**; không điền dữ liệu giả rồi báo đã xác minh.

### 14.1. Một báo cáo minh họa đầy đủ

```text
Probe: GATE-CANARY-001                  [ví dụ minh họa]
Scope: module example-service, src/main/java
Rule: Checkstyle AvoidStarImport
Tool: maven-checkstyle-plugin 3.6.0
Policy: failOnViolation=true, violationSeverity=error
Canary: GateCanary.java uses import java.util.*
Expected: violation -> Maven failure -> required check failure

Clean run:
  Finding: none from this canary
  Exit: expected success

Canary run:
  Finding: AvoidStarImport at import statement
  Exit: expected non-zero due to checkstyle:check

PR:
  Job: quality-check
  Policy: required status check
  Merge: expected blocked when failed

After revert:
  Finding disappears
  Same workflow returns expected clean outcome

Limitations:
  Does not test PMD, SpotBugs, taint analysis or every module.
  All statuses above require actual run evidence before claiming PASS.
```

Ví dụ trên **không phải kết quả đo tại repository nào**. Chỉ khi điền actual run IDs, log/artifact và kiểm chứng merge block mới có thể gọi là phép thử đã hoàn tất.

### 14.2. Đừng dùng URL/tên artifact không tồn tại

Liên kết tới report, CI run và revision phải là link thật. Nếu report không được giữ, ghi **không có artifact**; nếu log đã bị retention xóa, không nên tự tạo đường dẫn dựa trên tên job.

### 14.3. Cần giữ thông tin của một lần chạy

| Thông tin | Tại sao cần? |
| --- | --- |
| Commit hash và working tree | Đúng snapshot source và config |
| Tool/plugin/JDK version | Rule và hành vi có thể đổi qua version |
| Rule XML, threshold, excludes | Giải thích vì sao finding được tính |
| Module/path của fixture | Chứng minh file thuộc scope |
| Command/goal/task | Chứng minh analyzer thực sự được gọi |
| Full exit status | Phân biệt warning và hard failure |
| CI workflow/job/check name | Nối build vào policy repository |
| Ruleset/branch protection snapshot | Chứng minh check là bắt buộc |
| Revert run | Xác nhận không có lỗi nền gây false red |

## 15. Báo cáo SARIF và quality gate: hai vai trò khác nhau

**SARIF** giúp biểu diễn kết quả phân tích theo định dạng JSON thống nhất. Nó có thể chứa tên rule, message, file/region, code flow và fingerprint tùy tool.

Ví dụ cực ngắn minh họa:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "rules": [
            {
              "id": "EXAMPLE_RULE"
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "EXAMPLE_RULE",
          "message": {
            "text": "Controlled violation found"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/example/gateprobe/GateCanary.java"
                },
                "region": {
                  "startLine": 3
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

Đây là **mẫu dữ liệu**, không phải output của Checkstyle `check` trong ví dụ hay từ một lần quét thực tế.

Điểm cần phân biệt:

- **Analyzer report:** “Có finding `EXAMPLE_RULE` tại vị trí X”.
- **Gate:** “Theo policy P, finding này có khiến pipeline/merge không đạt không?”.
- **Branch protection:** “Tình trạng job/check ấy có bị buộc phải đạt trước merge không?”.

Một file SARIF có finding **không đảm bảo** rằng CI job trả failure hoặc nhánh được bảo vệ. Ngược lại, job failure vì lỗi hạ tầng có thể xảy ra dù SARIF rỗng.

### 15.1. Severity và ngữ nghĩa trạng thái

`level` hoặc severity của report không tự quyết định cách Maven/CI fail; phải biết mapping rule → threshold → job status. Một nền tảng có thể hiển thị finding high nhưng vẫn cho merge nếu required gate không bật.

### 15.2. Baseline và fingerprint

Fingerprint giúp đối chiếu finding giữa các lần quét, nhưng có thể thay đổi khi rename/refactor. Canary dùng để thử **new code policy** cần bảo đảm finding thực sự được coi là mới; nếu baseline đã chứa fingerprint tương ứng, kết quả có thể không vượt gate dù rule vẫn phát hiện.

## 16. Bẫy của branch protection và workflow

Một số vấn đề không nằm trong analyzer:

### 16.1. Check thất bại nhưng không được yêu cầu

Workflow báo đỏ, nhưng repository ruleset không yêu cầu job đó. Người có quyền có thể vẫn merge bình thường. Giải pháp: thiết lập required check đúng tên và thử với PR sandbox.

### 16.2. Required check sai tên

Workflow đổi `quality-check` thành `quality-verify`, nhưng ruleset vẫn yêu cầu tên cũ. Kết quả có thể là check pending hoặc policy không hoạt động như mong muốn. Cần kiểm tra status context thực mà nền tảng ghi nhận.

### 16.3. Trigger không chạy trên PR mục tiêu

Workflow chỉ chạy `push` vào `main`, không chạy khi mở PR. Khi đó gate có thể phát hiện vấn đề **sau khi merge**, quá muộn để chặn PR. Cấu hình trigger phải khớp policy.

### 16.4. Job được skip theo điều kiện

Một `if` hay path filter có thể bỏ qua job khi thay đổi chỉ chạm một loại file. Nếu những file ấy có thể ảnh hưởng mã được phân tích hoặc cấu hình scanner, đây là đường bypass cần xem.

### 16.5. CI runner trả thành công sai

Lệnh scan chạy trong background rồi job kết thúc trước khi lấy kết quả, hoặc script luôn trả 0. Cần chờ tool hoàn thành và propagate trạng thái đúng. Không báo `PASS` chỉ vì không có exception hiển thị trong job log.

### 16.6. Đặc quyền bypass hợp lệ

Admin, bot hoặc merge queue có thể có đường xử lý riêng tùy repository policy. Kết luận kiểm chứng phải nêu **đối tượng và phương thức merge** đã thử. Một phép thử bằng user thường không chứng minh rằng mọi vai trò đều không thể bypass.

## 17. Cổng chất lượng cho code mới, code cũ và rủi ro bảo mật

Không phải mọi finding đều phải chặn merge cùng cách. Nhưng mỗi chính sách phải **kiểm chứng được**.

### 17.1. New-code gate

Ví dụ chính sách:

```text
Không chấp nhận finding correctness/security mới
ở nhóm rule bắt buộc.
```

Thử bằng **canary mới** trên PR sandbox. Nếu chỉ dùng một finding đã ở baseline, phép thử không kiểm chứng chính sách này.

### 17.2. Existing-code debt

Nợ cũ có thể được theo dõi riêng, nhưng không được dùng baseline làm bằng chứng lỗi đã hết nguy cơ. Nếu code mới chạm phần cũ và phát sinh finding, phải biết hệ thống xác định `new` thế nào.

### 17.3. Accepted risk

Một finding thật có thể được chấp nhận tạm theo thẩm quyền. Điều đó khác false positive. Cần owner, lý do, kiểm soát bù đắp, thời hạn và điều kiện review lại.

### 17.4. Suppression và excludes

Nếu phải suppress một rule để giảm false positive, thử lại một fixture tương đương **ngoài vùng được phép suppress**. Điều này giúp phát hiện suppression quá rộng đang khiến rule mất tác dụng trên cả module.

### 17.5. Security rule cần phép thử riêng

Một checkstyle canary kiểm tra rule style và đường build/PR chung; nó **không xác thực** source/sink model, taint propagation hoặc path feasibility của SAST. Nếu tổ chức có SAST gate bắt buộc, thực hiện thêm phép thử trong fixture không deploy được, với rule/source/sink và cấu hình đã được phê duyệt.

Không nên tạo payload tấn công production hoặc dùng dữ liệu nhạy cảm chỉ để thử gate.

## 18. Khi nào phải kiểm thử gate lại?

Kiểm tra lại sau những thay đổi làm biến động đường kiểm tra, chẳng hạn:

- Nâng cấp plugin/analyzer hoặc quy tắc phát hiện.
- Đổi JDK, Maven/Gradle hoặc cấu hình dependency.
- Đổi rule profile, ngưỡng severity, baseline/suppression.
- Đổi source set, package, module hoặc generated code.
- Đổi đường dẫn workflow, trigger, job name hoặc runner image.
- Đổi branch protection, repository ruleset hoặc merge queue.
- Đổi script wrapper làm ảnh hưởng exit-code propagation.
- Phát hiện job bị skip, scanner timeout hoặc báo cáo CI thiếu artifact.

### 18.1. Không cần thêm canary vào mọi commit mã sản phẩm

Đặt canary trong mã sản phẩm lâu dài tạo noise và có thể khiến build luôn thất bại. Thay vào đó:

- Chạy test cấu hình trong một **repo/nhánh thử nghiệm** khi policy thay đổi.
- Dùng fixture chuyên dụng được gọi qua task **self-test** không tham gia artifact phát hành.
- Định kỳ kiểm tra job/branch protection với một PR sandbox nếu tổ chức cho phép.
- Giữ log của lần thử và mốc thay đổi cấu hình tương ứng.

### 18.2. Nếu hệ thống chỉ có quyền truy cập hạn chế

Không tự thử merge, không thay ruleset, không cài canary lên repository thật nếu người thực hiện không có quyền. Có thể viết bộ fixture và kế hoạch kiểm tra để chủ sở hữu CI áp dụng trong môi trường được phê duyệt.

## 19. Một quy trình xử lý khi canary không bị chặn

Giả sử canary `import java.util.*;` nằm đúng `src/main/java`, nhưng job vẫn xanh. Điều tra theo thứ tự:

1. **File có nằm trong build checkout?** So sánh commit của job với commit canary.
2. **Module có được chọn?** Xem reactor/module list và source scope.
3. **Plugin có chạy không?** Tìm goal `checkstyle:check` trong log.
4. **Config nào được tải?** Xem `configLocation`, effective POM/profile và rule `AvoidStarImport`.
5. **Rule có bỏ qua star imports không?** Kiểm tra property `allowClassImports`/`excludes`/suppression.
6. **Finding được ghi nhận không?** Đối chiếu path/rule/severity.
7. **Ngưỡng có coi finding là violation không?** Xem `violationSeverity` và `failOnViolation`.
8. **Build command có thất bại không?** Xem exit code thật và wrapper script.
9. **CI job có ghi failure không?** Xem `continue-on-error` hoặc cơ chế tương đương.
10. **PR có required check không?** Xem branch protection/ruleset, tên check và trigger.
11. **Có quyền bypass không?** Xác định đường merge và vai trò thử nghiệm.
12. **Sau sửa, chạy lại hai đối chứng** để chứng minh nguyên nhân.

Đây là một chuỗi kiểm tra từ **đầu vào tới quyết định**. Dừng ở mắt xích bị lỗi, sửa đúng vị trí rồi xác minh lại.

## 20. Bài tập thực hành có lời giải

### Bài 1 — Tại sao compile error không phải canary Checkstyle tốt?

Một developer cố ý để dấu ngoặc Java không đóng, chạy `mvn verify` và thấy BUILD FAILURE. Người đó nói “Checkstyle gate đã hoạt động”.

**Đáp án:** không đủ bằng chứng. Maven có thể thất bại ở `javac` trước khi chạy Checkstyle. Dùng một vi phạm **biên dịch hợp lệ** như wildcard import và xác nhận log rule + goal fail + CI job failure.

### Bài 2 — Có finding nhưng build vẫn xanh

Log chứa `AvoidStarImport`, còn Maven exit code bằng 0. Cấu hình có `failOnViolation=false`.

**Đáp án:** detector có thể đã chạy, nhưng Maven goal đang ở chế độ không fail trên violation. Nếu policy yêu cầu chặn, cấu hình fail phù hợp và thử lại; nếu chỉ yêu cầu report-only, đó là hành vi đúng theo policy nhưng không phải blocking gate.

### Bài 3 — Severity không vượt ngưỡng

Rule gắn finding `warning`; plugin chỉ tính `error` cho quality gate.

**Đáp án:** finding vẫn có thể hiện trong report nhưng không làm job fail. Muốn thử gate bắt warning, cần cấu hình ngưỡng và kỳ vọng tương ứng; không nhầm detector với gate decision.

### Bài 4 — Canary ở nhầm module

Workspace có module `api` và `billing`. CI chỉ chạy Checkstyle trên `api`; canary nằm trong `billing`.

**Đáp án:** không tìm thấy canary không có nghĩa rule hỏng; **phạm vi quét** không bao gồm fixture. Nếu policy đòi kiểm tra cả hai module, đây là lỗi coverage cần sửa rồi thử ở cả hai.

### Bài 5 — Thất bại sai nguyên nhân

Canary run đỏ vì Maven không tải được dependency. Không có diagnostic `AvoidStarImport`.

**Đáp án:** đây là infrastructure failure, không phải bằng chứng chất lượng gate phát hiện canary. Cần khôi phục môi trường hoặc dùng cache/repository hợp lệ rồi chạy lại.

### Bài 6 — Job đỏ nhưng merge vẫn được

`quality-check` trong CI kết luận failure, nhưng branch protection không yêu cầu check này.

**Đáp án:** chỉ kiểm chứng được detector/build/CI. Cổng **bảo vệ nhánh** chưa được xác nhận; thiết lập required status check theo chính sách và thử một PR sandbox, không merge canary.

### Bài 7 — Job skipped có thể là điểm yếu

Workflow có `if` bỏ qua `quality-check` khi chỉ đổi `pom.xml`. Trong khi `pom.xml` có thể thay plugin hoặc rule configuration.

**Đáp án:** thay đổi cấu hình analyzer cũng có thể làm gate mất hiệu lực; skip như vậy có thể tạo đường bypass. Cần điều chỉnh trigger/if và thử PR chỉ thay cấu hình.

### Bài 8 — Canary trong baseline

Gate chỉ chặn **finding mới**. Tập baseline đã chứa `AvoidStarImport` ở cùng location.

**Đáp án:** canary có thể không vượt ngưỡng new-code gate. Dùng một fixture/fingerprint thật sự mới và xác nhận baseline hiện tại, không gọi kết quả này là gate lỗi khi nó đúng chính sách.

### Bài 9 — Một canary có kiểm tra mọi rule không?

Nhóm thử `AvoidStarImport` thành công rồi nói “SQL injection analyzer chắc chắn chặn mọi query nguy hiểm”.

**Đáp án:** không. Canary style chỉ chứng minh rule/đường gate tương ứng. Taint analyzer có thể chưa bật, thiếu source/sink model hoặc chạy trong job khác. Cần phép thử riêng đúng công cụ/rule và scope.

### Bài 10 — Scanner incomplete nhưng report rỗng

SAST timeout ở module thứ ba, xuất 0 finding và job trả success.

**Đáp án:** đây là nguy cơ **false green**. Cần phân biệt complete/incomplete, xác định exit/status semantics của tool và áp dụng chính sách fail/approval đối với phân tích bắt buộc chưa hoàn tất.

### Bài 11 — Lệnh shell che exit code

Workflow chạy:

```bash
mvn -B -ntp clean verify || true
```

**Đáp án:** đoạn `|| true` có thể khiến script kết thúc thành công ngay cả khi Maven fail. Bỏ cơ chế nuốt lỗi hoặc truyền trạng thái thất bại theo chính sách; sau đó thử canary và kiểm tra CI job conclusion.

### Bài 12 — Chưa hoàn nguyên canary

Một người đã chứng minh PR bị chặn, sau đó để wildcard import trong nhánh tính năng và gộp với các thay đổi khác.

**Đáp án:** phép thử chưa được hoàn tất an toàn. Cần loại bỏ canary, kiểm tra diff và chạy lại đúng pipeline trên code sạch. Bằng chứng cuối nên có cả failure vì canary và success sau revert.

### Bài 13 — Finding biến mất sau khi đổi plugin

Nhóm nâng phiên bản analyzer; canary không còn được báo. Build vẫn xanh.

**Đáp án:** phải kiểm tra thay đổi rule/config/scope, plugin thực sự chạy và cách phân loại finding ở version mới. Không coi “không còn báo” là cải thiện code vì canary vẫn nằm đó. Nếu kiểm chứng thất bại, chặn rollout cấu hình mới theo chính sách.

### Bài 14 — Test nào là bằng chứng mạnh nhất?

Có bốn quan sát: (A) IDE báo lỗi; (B) Maven xuất finding; (C) CI job fail; (D) PR bị required check ngăn merge.

**Đáp án:** mỗi quan sát chứng minh một mắt xích khác nhau. Để khẳng định **toàn bộ blocking quality gate**, cần chuỗi bằng chứng **detection → build failure → CI failure → merge block**, cộng đối chứng sạch sau revert. Chỉ một bước riêng lẻ không đủ.

## 21. Checklist bàn giao một phép kiểm chứng gate

- [ ] Xác định thuộc tính/rule mà policy muốn bắt.
- [ ] Chọn fixture **an toàn, nhỏ, biên dịch hợp lệ**.
- [ ] Ghi source revision, module, file và cấu hình analyzer.
- [ ] Đảm bảo canary nằm trong source/class scope được kiểm tra.
- [ ] Chạy đối chứng sạch và lưu trạng thái thật.
- [ ] Chèn một vi phạm có kiểm soát, không đổi đồng thời nhiều biến.
- [ ] Chạy **đúng command và workflow** dùng trong CI.
- [ ] Xác nhận diagnostic đúng rule và location.
- [ ] Xác nhận build fail **vì finding**, không phải lỗi mạng/compile/test khác.
- [ ] Xác nhận CI job propagates failure thay vì `continue-on-error`.
- [ ] Kiểm tra ngưỡng severity, exclusion, suppression, baseline.
- [ ] Nếu có policy chặn merge, xác nhận check là **required** với nhánh và đối tượng thử nghiệm.
- [ ] Rà soát `skipped`, trigger, path filter và bypass.
- [ ] Kiểm tra scanner incomplete/error không trở thành false green.
- [ ] Revert canary rồi chạy đối chứng sạch.
- [ ] Lưu log, artifact, job, commit và policy snapshot có thể kiểm tra lại.
- [ ] Phát biểu giới hạn: canary không chứng minh các rule khác.
- [ ] Không để canary hoặc thay đổi chính sách thử nghiệm lọt vào artifact phát hành.

## 22. Tổng kết

1. **Cổng chất lượng không được chứng minh chỉ bằng việc có plugin hoặc dashboard xanh.** Nó phải phát hiện một vi phạm kiểm soát được và **ngăn hành động theo policy**.
2. Một phép thử gate đầy đủ theo dõi **input → detector → finding → threshold → build exit → CI job → required status/merge**.
3. Dùng **vi phạm nhỏ, vô hại và hợp lệ về cú pháp** như `AvoidStarImport` để tránh nhầm lỗi compiler hoặc gây rủi ro production.
4. Phải có **đối chứng sạch trước và sau**, không chỉ kết quả thất bại; đồng thời kiểm tra lỗi xảy ra **vì rule mong muốn**.
5. Rule bật nhưng không nằm trong scope, không vượt severity threshold, bị suppress/baseline hoặc không bind vào lifecycle đều có thể tạo **false green**.
6. CI job thất bại **chưa chắc ngăn merge** nếu check không bắt buộc; trigger, job name, trạng thái skipped/neutral và quyền bypass là phần của chính sách.
7. **Incomplete analysis khác với không có finding.** Pipeline phải xử lý timeout, thiếu dependency và scanner error theo policy rõ ràng.
8. **Một canary không chứng minh mọi analyzer hoặc mọi lỗ hổng đã được bao phủ.** Các rule/security gate quan trọng cần kiểm tra riêng trong môi trường an toàn.
9. Báo cáo cần có **revision, rule/config/version, path, command, exit status, CI job, branch policy và kết quả sau revert** để người khác độc lập xác minh.
10. Khi đổi plugin, JDK, rule, threshold, baseline, workflow hoặc branch protection, hãy **kiểm tra lại gate**, đừng mặc định cơ chế cũ vẫn còn hiệu lực.

Tài liệu tham khảo chính thức:

- [Maven Checkstyle Plugin — check goal](https://maven.apache.org/plugins/maven-checkstyle-plugin/check-mojo.html).
- [Checkstyle — AvoidStarImport](https://checkstyle.org/checks/imports/avoidstarimport.html).
- [GitHub Docs — About protected branches and required status checks](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

**Kết luận thực hành:** câu hỏi không phải “CI có xanh không?”, mà là **“Khi tôi đưa vào một vi phạm đúng rule, đúng phạm vi và đúng mức chặn, hệ thống có phát hiện, trả failure và thực sự ngăn merge không — rồi có trở lại bình thường sau khi bỏ vi phạm không?”**. Trả lời được bằng log và PR thử nghiệm cụ thể mới là bằng chứng cổng chất lượng thực sự đang bảo vệ quy trình phát triển Java.
