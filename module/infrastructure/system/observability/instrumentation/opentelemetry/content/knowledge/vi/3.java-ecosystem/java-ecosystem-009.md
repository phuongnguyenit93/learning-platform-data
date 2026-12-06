# Phân biệt thành phần ổn định, thử nghiệm và phần mở rộng incubating

Hệ sinh thái OpenTelemetry dành cho Java gồm API, SDK, Java agent, instrumentation libraries, exporter, semantic conventions và các thành phần mở rộng. Những thành phần này không nhất thiết trưởng thành cùng một mức. Một API có thể đã ổn định trong khi một instrumentation cho framework mới vẫn đang thử nghiệm; một exporter có thể ổn định nhưng một tùy chọn cấu hình mới của nó vẫn còn thay đổi.

Vì vậy, khi chọn thư viện cho ứng dụng Java/Spring Boot, cần xác định mức độ ổn định của đúng bề mặt sử dụng và đúng phiên bản phát hành. Nhãn stable, experimental hoặc incubating giúp ước lượng rủi ro thay đổi, lập kế hoạch nâng cấp và quyết định phần nào được phép đi vào đường chạy production.

## Mức độ ổn định áp dụng cho thành phần nào?

OpenTelemetry là một hệ sinh thái gồm nhiều dự án và nhóm phát hành. Một ứng dụng có thể đồng thời dùng:

- API và SDK Java để tạo, xử lý telemetry;
- Java agent hoặc instrumentation libraries để tự động quan sát Spring, HTTP, JDBC và messaging;
- exporter để gửi traces, metrics và logs;
- semantic conventions để thống nhất tên thuộc tính và ý nghĩa dữ liệu;
- Collector cùng các receiver, processor và exporter để tiếp nhận và định tuyến telemetry.

Mỗi lớp có thể có lịch phát hành và chính sách ổn định riêng. Không nên kết luận toàn bộ OpenTelemetry Java là stable chỉ vì `opentelemetry-api` có bề mặt ổn định; cũng không nên kết luận mọi instrumentation đều experimental chỉ vì một module trong cùng repository mang nhãn alpha.

Mức độ ổn định cần được đọc theo ít nhất bốn chiều:

1. **Thành phần**: API, SDK, instrumentation, exporter, semantic convention hay Collector component.
2. **Bề mặt công khai**: kiểu Java, phương thức, cấu hình, tên thuộc tính, schema dữ liệu hay giao thức.
3. **Phiên bản**: nhãn có thể thay đổi giữa các bản phát hành.
4. **Phạm vi sử dụng**: một phần ổn định trong module không tự động làm mọi tính năng của module ổn định.

## Ba mức trưởng thành cần phân biệt

### Stable — ổn định

Stable là mức trưởng thành dành cho bề mặt công khai đã có cam kết tương thích rõ ràng. Người dùng có thể xây dựng ứng dụng dựa trên hợp đồng đó và kỳ vọng thay đổi tương thích được quản lý theo chính sách phiên bản, deprecation và migration của dự án.

Trong thực tế, một thành phần stable thường có các đặc điểm:

- API hoặc cấu hình công khai được tài liệu hóa;
- thay đổi phá vỡ tương thích phải tuân theo chính sách phiên bản của dự án, thường cần quy trình deprecation hoặc thay đổi major phù hợp;
- có hướng dẫn nâng cấp và ghi chú phát hành;
- phù hợp làm nền tảng cho các phụ thuộc cốt lõi của ứng dụng production, sau khi đã đánh giá chất lượng và vận hành.

Stable không có nghĩa là không bao giờ thay đổi, không có lỗi hoặc đã bao phủ mọi nhu cầu. Một tính năng mới vẫn có thể được bổ sung; tên thuộc tính có thể được deprecate theo quy trình; lỗi triển khai vẫn có thể được sửa. Cam kết stable chủ yếu giúp dự đoán tác động của thay đổi đối với người dùng API hoặc cấu hình.

### Experimental — thử nghiệm

Experimental là trạng thái một tính năng hoặc bề mặt công khai vẫn đang được đánh giá. Thiết kế, tên gọi, kiểu dữ liệu, cấu hình hoặc hành vi có thể thay đổi khi dự án thu thập phản hồi và hoàn thiện mô hình.

Một thành phần experimental có thể hoạt động tốt và hữu ích trong môi trường thử nghiệm hoặc một phạm vi production được kiểm soát. Tuy nhiên, người dùng cần chấp nhận khả năng phải sửa mã, cấu hình, dashboard hoặc pipeline khi nâng cấp. Không nên đặt phụ thuộc rộng khắp vào một API experimental nếu chưa có kế hoạch thay thế và kiểm thử.

Experimental không đồng nghĩa với mã lỗi hoặc không thể sử dụng. Nó nói về mức cam kết tương thích, không phải một đánh giá tuyệt đối về chất lượng thực thi. Cần đọc mô tả cụ thể để biết phần nào đang thử nghiệm và những giới hạn đã được công bố.

### Incubating — đang ươm tạo

Incubating thường chỉ phần mở rộng hoặc hướng phát triển còn ở giai đoạn ươm tạo: nhóm phát triển đang thử nghiệm thiết kế, thu thập kinh nghiệm triển khai hoặc đánh giá xem tính năng có nên trở thành một phần được hỗ trợ lâu dài hay không.

Một thành phần incubating có thể được đặt trong module, package, repository hoặc distribution riêng để tách khỏi bề mặt ổn định. Tên gọi và cách tổ chức thay đổi theo dự án; không phải mọi dự án OpenTelemetry đều dùng đúng từ `incubating` như một nhãn phát hành chính thức. Vì vậy, cần đọc chính sách của repository đang dùng thay vì tự quy đổi nhãn này thành một mức bảo đảm tương thích chung.

Khi sử dụng phần incubating, hãy giả định rằng API, cấu hình, cách đóng gói hoặc hướng phát triển có thể thay đổi đáng kể. Chỉ đưa vào ứng dụng khi có mục tiêu đánh giá cụ thể, phạm vi ảnh hưởng nhỏ, người phụ trách rõ ràng và phương án gỡ bỏ hoặc thay thế.

## So sánh tác động đối với ứng dụng Java

| Khía cạnh | Stable | Experimental | Incubating |
|---|---|---|---|
| Mục tiêu | Cung cấp hợp đồng đã trưởng thành | Kiểm chứng và hoàn thiện tính năng | Ươm tạo hướng phát triển hoặc phần mở rộng |
| Cam kết tương thích | Có chính sách tương thích được công bố | Cam kết hạn chế hoặc chưa có cho bề mặt thử nghiệm | Thường rất hạn chế; có thể thay đổi hoặc dừng phát triển |
| Rủi ro khi nâng cấp | Có thể dự đoán và quản lý theo release policy | Cao hơn; cần kiểm tra thay đổi cụ thể | Cao; có thể phải thiết kế lại hoặc thay thế |
| Cách dùng phù hợp | Nền tảng chính của ứng dụng | Thử nghiệm có kiểm soát, có kế hoạch chuyển đổi | Prototype, tích hợp giới hạn hoặc đánh giá khả năng |
| Yêu cầu quản trị | Theo dõi deprecation và phiên bản | Pin phiên bản, kiểm thử hồi quy, giới hạn phạm vi | Cô lập phụ thuộc, có owner và kế hoạch rút lui |

Các từ stable, experimental và incubating không phải lúc nào cũng là ba nhãn phát hành song song trong cùng một dự án. Một repository có thể dùng `alpha`, `beta`, `stable`, hoặc ghi rõ mức ổn định theo từng module. Hãy coi nhãn trong tài liệu của thành phần và phiên bản đang dùng là nguồn quyết định.

## Mức ổn định trong các lớp của OpenTelemetry Java

### API và SDK

API là hợp đồng mà mã ứng dụng và thư viện gọi đến; SDK cung cấp triển khai để xử lý telemetry. Khi thiết kế một thư viện Java, nên phụ thuộc vào bề mặt API đã được công bố ổn định nếu tính năng đó đáp ứng nhu cầu. Việc ứng dụng cài SDK, sampler, processor và exporter nên được kiểm soát ở tầng ứng dụng.

Không suy luận mức ổn định của toàn bộ API từ một package hoặc một tín hiệu. Tracing, metrics, logs, context, propagation và các API mở rộng có thể có tiến độ trưởng thành khác nhau ở một phiên bản cụ thể. Đặc biệt, các package có tên như `incubator`, `experimental` hoặc các annotation đánh dấu thử nghiệm cần được kiểm tra theo tài liệu phiên bản tương ứng.

### Java agent và instrumentation libraries

Java agent có thể instrument nhiều framework mà không cần sửa mã ứng dụng. Tuy nhiên, trạng thái hỗ trợ thường được công bố theo từng instrumentation hoặc module. Một instrumentation cho servlet server có thể ổn định trong khi instrumentation cho một thư viện mới vẫn ở mức alpha hoặc experimental.

Với ứng dụng Spring Boot, hãy kiểm tra đúng framework và phiên bản đang chạy, không chỉ nhìn vào nhãn chung của Java agent. Cần xem bảng hỗ trợ và trạng thái của instrumentation cụ thể, bao gồm cả giới hạn về phiên bản framework, cách tạo span và các thuộc tính được phát ra.

Instrumentation libraries thủ công cũng cần được đánh giá riêng. Một thư viện có thể cung cấp API instrumentation ổn định cho người tích hợp nhưng vẫn bổ sung một số tính năng thử nghiệm. Không mở rộng phạm vi sử dụng chỉ dựa vào việc artifact tải xuống thành công hoặc ứng dụng biên dịch được.

### Exporters và giao thức

Exporter là thành phần chuyển telemetry từ SDK sang đích nhận. Mức ổn định của exporter, các tùy chọn cấu hình và giao thức vận chuyển là những vấn đề liên quan nhưng khác nhau. Chẳng hạn, giao thức OTLP có đặc tả riêng; việc một exporter Java cụ thể hỗ trợ giao thức đó không tự chứng minh mọi tính năng của exporter đều có cùng mức ổn định.

Khi chọn exporter, kiểm tra trạng thái của artifact, giao thức, xác thực, TLS, retry, timeout và khả năng tương thích với backend hoặc Collector. Với ứng dụng production, ưu tiên exporter có trạng thái hỗ trợ phù hợp và có hướng dẫn vận hành rõ ràng.

### Semantic conventions

Semantic conventions định nghĩa tên và ý nghĩa của attributes dùng trong traces, metrics và logs. Mức ổn định của convention ảnh hưởng trực tiếp đến truy vấn, dashboard, alert và dữ liệu lịch sử.

Convention stable giúp các dịch vụ dùng chung tên thuộc tính và giảm nguy cơ dashboard bị hỏng khi nâng cấp. Convention experimental có thể đổi tên, kiểu dữ liệu hoặc ý nghĩa trong quá trình hoàn thiện. Khi dùng convention experimental, cần theo dõi hướng dẫn migration và tránh ràng buộc quá nhiều dashboard hoặc hợp đồng dữ liệu bên ngoài vào tên thuộc tính chưa ổn định.

### Collector và các thành phần mở rộng

Collector có nhiều distribution và tập component khác nhau. Receiver, processor hoặc exporter trong bản Collector core có thể có trạng thái khác với component chỉ có trong bản Contrib hoặc một distribution tùy chỉnh. Không thể kết luận toàn bộ Collector Contrib có cùng một mức ổn định.

Hãy kiểm tra trạng thái của từng component trong tài liệu phát hành: component có được khuyến nghị cho production không, cấu hình có thay đổi không, có giới hạn về hiệu năng hoặc bảo mật nào không. Đồng thời, pin phiên bản Collector và kiểm thử cấu hình pipeline trước khi triển khai.

## Cách kiểm tra trạng thái trước khi thêm dependency

Trước khi thêm một thành phần OpenTelemetry vào ứng dụng Java, thực hiện các bước sau:

1. Xác định chính xác artifact, module hoặc Collector component cần dùng.
2. Mở tài liệu của đúng repository và đúng phiên bản phát hành.
3. Tìm nhãn maturity/stability và phạm vi mà nhãn đó áp dụng: API, cấu hình, instrumentation hay semantic convention.
4. Đọc release notes, deprecation notice, migration guide và ma trận tương thích framework.
5. Kiểm tra các phụ thuộc bắc cầu để phát hiện phiên bản API/SDK không đồng nhất.
6. Ghi lại quyết định chấp nhận rủi ro và cách kiểm thử khi nâng cấp.

Không dùng riêng tên artifact làm bằng chứng. Hậu tố như `alpha` là tín hiệu hữu ích khi dự án dùng quy ước đó, nhưng cách đặt tên không thay thế tuyên bố stability chính thức. Tương tự, một artifact không có hậu tố `alpha` cũng không tự động bảo đảm mọi package và tính năng của nó đã stable.

## Quản lý phiên bản trong dự án Maven

Với các artifact Java thuộc cùng bộ phát hành OpenTelemetry, có thể dùng BOM để quản lý phiên bản nhất quán cho các dependency được BOM bao phủ. Ví dụ sau minh họa cách khai báo API và SDK; thay `${otel.version}` bằng phiên bản đã được dự án chọn và kiểm tra:

```xml
<properties>
    <otel.version>YOUR_APPROVED_VERSION</otel.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-sdk</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

BOM chỉ quản lý các artifact nằm trong phạm vi của nó. Java agent, instrumentation modules, contrib artifacts hoặc Collector có thể có cơ chế phát hành và quản lý phiên bản riêng. Không giả định một BOM bao phủ mọi thành phần chỉ vì chúng đều thuộc hệ sinh thái OpenTelemetry.

Trong dự án thực tế:

- Pin phiên bản Java agent độc lập nếu agent được phân phối dưới dạng file hoặc tham số JVM.
- Dùng BOM tương ứng cho nhóm artifact mà BOM quản lý; không tự trộn các phiên bản API/SDK không tương thích.
- Ghi rõ artifact nào experimental hoặc incubating trong dependency review.
- Kiểm tra dependency tree để phát hiện nhiều phiên bản cùng tồn tại hoặc thư viện kéo theo API cũ.
- Nâng cấp theo từng nhóm thay đổi nhỏ để dễ xác định nguyên nhân khi instrumentation hoặc schema thay đổi.

## Cô lập thành phần thử nghiệm trong mã ứng dụng

Nếu một tính năng experimental cần được đánh giá, đặt nó sau một interface nội bộ để mã nghiệp vụ không phụ thuộc trực tiếp vào API có thể thay đổi. Ví dụ, dịch vụ nghiệp vụ chỉ gọi `RequestTelemetry`, còn phần triển khai OpenTelemetry nằm trong một adapter riêng:

```java
public interface RequestTelemetry {
    void recordEnrichment(String source, long elapsedMillis);
}
```

```java
public final class OpenTelemetryRequestTelemetry
        implements RequestTelemetry {

    @Override
    public void recordEnrichment(String source, long elapsedMillis) {
        // Lời gọi OpenTelemetry được đặt trong adapter này.
        // Có thể thay thế implementation nếu API thử nghiệm thay đổi.
    }
}
```

Ví dụ này chỉ minh họa ranh giới phụ thuộc; phần triển khai adapter cần được hoàn thiện theo API và phiên bản thực tế. Cách tổ chức này giúp thay thế một instrumentation hoặc exporter mà không buộc toàn bộ logic nghiệp vụ phải đổi theo.

Với phần incubating, phạm vi cô lập nên chặt hơn: đặt sau module riêng, giới hạn nơi được gọi và tránh đưa kiểu dữ liệu thử nghiệm vào public API của sản phẩm. Nếu tính năng bị đổi hướng hoặc ngừng phát triển, nhóm có thể gỡ module đó mà không phải sửa nhiều thành phần.

## Quy trình nâng cấp an toàn

Khi nâng phiên bản OpenTelemetry Java, không chỉ kiểm tra việc biên dịch thành công. Cần kiểm tra hành vi telemetry và khả năng vận hành:

1. Đọc release notes và migration guide của API, SDK, agent và instrumentation liên quan.
2. Xem các API hoặc cấu hình experimental/incubating đã đổi trạng thái, đổi tên hoặc bị loại bỏ chưa.
3. Chạy kiểm thử instrumentation để xác nhận span name, parent-child relationship, attributes, events và status.
4. Kiểm tra metric instrument, đơn vị, aggregation và cardinality để phát hiện thay đổi chuỗi thời gian.
5. Kiểm tra log correlation, trace context propagation và các header qua ranh giới dịch vụ.
6. Xác thực Collector pipeline nhận đủ traces, metrics và logs; kiểm tra exporter và backend sau khi nâng cấp.
7. Triển khai canary hoặc môi trường staging trước khi cập nhật diện rộng, rồi theo dõi lỗi xuất telemetry và chi phí dữ liệu.

Một thành phần stable vẫn cần kiểm thử hồi quy vì hành vi framework, cấu hình hoặc phụ thuộc khác có thể thay đổi. Thành phần experimental hoặc incubating cần kiểm thử bổ sung cho đường chuyển đổi, fallback và khả năng tắt tính năng.

## Ví dụ quyết định lựa chọn cho một dịch vụ Spring Boot

Giả sử nhóm xây dựng `checkout-api` cần trace HTTP/JDBC, metric độ trễ và một instrumentation mới cho thư viện tính giá:

| Nhu cầu | Lựa chọn | Lý do và cách kiểm soát |
|---|---|---|
| Tạo span thủ công cho logic nghiệp vụ | API tracing đã stable trong phiên bản được chọn | Là hợp đồng cốt lõi; dùng span có tên và attributes theo quy ước. |
| Tự động instrument Spring MVC và JDBC | Java agent/instrumentation có trạng thái hỗ trợ phù hợp với đúng phiên bản framework | Kiểm tra ma trận tương thích; xác nhận span thực tế trong staging. |
| Dùng convention mới cho một thuộc tính tính giá | Nếu convention còn experimental, bọc sau adapter và giới hạn dashboard phụ thuộc | Theo dõi thay đổi tên và migration trước khi chuẩn hóa toàn hệ thống. |
| Thử một extension incubating | Module riêng, bật bằng cấu hình có thể tắt | Chỉ triển khai canary, có owner, tiêu chí đánh giá và phương án gỡ bỏ. |
| Gửi dữ liệu qua Collector | Exporter và Collector components có trạng thái hỗ trợ rõ ràng | Pin phiên bản, kiểm thử OTLP và pipeline cho cả ba tín hiệu. |

Quyết định này không dựa vào nhãn chung của sản phẩm. Nó dựa trên trạng thái của đúng API, instrumentation, convention hoặc component được đưa vào ứng dụng.

## Checklist đánh giá maturity

- [ ] Đã xác định artifact, module hoặc component chính xác cần dùng.
- [ ] Đã đọc trạng thái stable/experimental/incubating của đúng phiên bản.
- [ ] Đã xác định nhãn áp dụng cho API, cấu hình, schema hay instrumentation nào.
- [ ] Đã kiểm tra release notes, deprecation và migration guide.
- [ ] Dependency API, SDK, exporter và instrumentation được quản lý phiên bản nhất quán.
- [ ] Thành phần experimental được pin phiên bản, cô lập và có kiểm thử hồi quy.
- [ ] Thành phần incubating có owner, phạm vi giới hạn và phương án rút lui.
- [ ] Semantic conventions và Collector components được đánh giá riêng.
- [ ] Quy trình nâng cấp xác minh traces, metrics, logs, propagation và backend.

Chọn thành phần theo mức trưởng thành giúp nhóm cân bằng giữa khả năng sử dụng tính năng mới và chi phí thay đổi trong tương lai. Stable phù hợp làm nền tảng lâu dài; experimental hữu ích khi có nhu cầu đánh giá rõ ràng và kiểm soát được thay đổi; incubating nên được giữ trong phạm vi thử nghiệm có thể thay thế. Quan trọng nhất là kiểm tra cam kết của từng thành phần ở đúng phiên bản thay vì gán một nhãn duy nhất cho toàn bộ hệ sinh thái Java.
