# Phát hiện cấu hình lệch giữa IDE, CI và máy chủ

Một quy tắc phân tích có thể hoạt động khác nhau trên máy developer, trong pipeline CI và trên máy chủ quản lý chất lượng. IDE có thể dùng plugin cũ hoặc profile cục bộ; CI có thể chạy scanner với tham số khác; máy chủ có thể đã cập nhật Quality Profile, Quality Gate hoặc phạm vi phân tích. Khi ba nơi không dùng cùng chính sách, developer có thể thấy mã sạch trong IDE nhưng PR lại thất bại, hoặc IDE cảnh báo một vấn đề mà CI không ghi nhận.

Hiện tượng này gọi là **configuration drift** — cấu hình bị lệch giữa các môi trường hoặc lệch khỏi cấu hình chuẩn đã thống nhất. Drift có thể đến từ thay đổi có chủ đích chưa được đồng bộ, cập nhật phiên bản không đồng đều, thiết lập cục bộ bị ghi đè, biến môi trường khác nhau hoặc cấu hình trên máy chủ thay đổi mà repository không có dấu vết tương ứng.

Để phát hiện và xử lý drift, nhóm cần biết mỗi môi trường đang dùng cấu hình hiệu lực nào, đâu là nguồn chuẩn, yếu tố nào được phép khác nhau và bằng chứng nào chứng minh một lần phân tích tuân thủ chính sách. Mục tiêu là làm cho kết quả ở IDE có thể dự đoán được so với CI và máy chủ, đồng thời giữ quyền điều chỉnh có kiểm soát cho từng môi trường.

## Cấu hình được phân tán ở đâu?

Kiểm tra chất lượng liên tục thường có ít nhất ba lớp cấu hình. Chúng liên quan nhưng không nhất thiết được lưu cùng một nơi.

| Môi trường | Cấu hình thường gặp | Ảnh hưởng đến kết quả |
|---|---|---|
| **IDE của developer** | Plugin/analyzer version, connected mode, rule cache, formatter, lint settings, JDK, build profile, file exclusions và thiết lập cá nhân. | Findings hiển thị khi viết mã, định dạng, phân tích cục bộ và trải nghiệm phản hồi. |
| **CI/build pipeline** | JDK/compiler, build tool/wrapper, scanner version, command-line properties, environment variables, branch/PR metadata, report paths, exclusions và cache. | Snapshot được build/test/analyze, metric được nhập và status check công bố. |
| **Máy chủ chất lượng** | Quality Profiles, active rules, severity/parameters, Quality Gates, new-code definition, project settings, permissions và server-side analyzer version. | Chính sách tập trung, kết quả phân tích cuối cùng, dashboard và quyết định gate. |

Ngoài ba lớp trên, cấu hình có thể đến từ repository: `.editorconfig`, formatter config, lint config, build files, scanner properties, lockfile, shared workflow và file cấu hình theo module. Một số công cụ lấy rule từ máy chủ; một số khác dùng file trong repository; một số kết hợp cả hai. Vì vậy, cần xác định nguồn cấu hình thực tế của từng công cụ thay vì mặc định mọi rule đều nằm trên server.

### Cấu hình chuẩn và cấu hình hiệu lực

**Cấu hình chuẩn** là phiên bản được tổ chức hoặc nhóm dự án phê duyệt làm căn cứ. Nó có thể là file được version control, template pipeline, policy-as-code hoặc cấu hình được quản trị trên máy chủ.

**Cấu hình hiệu lực** là tập thiết lập thực sự được áp dụng trong một lần chạy hoặc một phiên IDE sau khi hợp nhất các nguồn: mặc định của công cụ, cấu hình repository, cấu hình người dùng, tham số dòng lệnh, biến môi trường và cấu hình server-side.

Hai khái niệm này khác nhau. Một file cấu hình chuẩn có thể đúng nhưng không được CI đọc do đường dẫn sai. Ngược lại, CI có thể nhận thêm tham số từ biến môi trường hoặc command line làm kết quả khác với file trong repository. Chỉ xem file cấu hình chưa đủ; cần quan sát hoặc xuất cấu hình hiệu lực khi công cụ hỗ trợ.

## Những dạng cấu hình lệch thường gặp

### Khác phiên bản công cụ hoặc analyzer

IDE có thể dùng plugin mới trong khi CI dùng scanner cũ; hoặc scanner CLI và server-side analyzer không tương thích. Cùng một source có thể được parse khác nhau, hỗ trợ rule khác nhau hoặc tạo findings khác nhau.

Các dấu hiệu:

- IDE hiển thị rule không tồn tại trong CI.
- CI tạo finding mới sau khi scanner/plugin được nâng cấp.
- Một cú pháp ngôn ngữ được IDE hiểu nhưng scanner CI báo lỗi parse.
- Kết quả thay đổi dù commit và file cấu hình repository không đổi.
- Máy developer và runner dùng JDK/compiler hoặc build tool khác nhau.

### Khác Quality Profile hoặc rule parameters

IDE có thể dùng profile mặc định, profile cũ đã cache hoặc chế độ độc lập không đồng bộ rule từ máy chủ. Máy chủ có thể bật/tắt rule, thay severity hoặc đổi tham số nhưng developer chưa nhận cấu hình mới.

Một rule có thể hoạt động ở cả hai nơi nhưng tham số khác nhau, ví dụ ngưỡng độ dài hàm, số nhánh điều kiện hoặc mức độ phức tạp. Khi đó, kết quả không nhất thiết là lỗi của scanner; nguyên nhân có thể là profile khác nhau.

### Khác Quality Gate và điều kiện đánh giá

IDE thường tập trung vào findings tại file hoặc thay đổi đang mở; CI/server đánh giá thêm metrics, phạm vi new code và điều kiện gate. Một finding không xuất hiện trong IDE không có nghĩa Quality Gate sẽ pass.

Drift có thể xuất hiện khi:

- Ngưỡng coverage trên server đã thay đổi.
- CI không upload coverage report hoặc trỏ sai đường dẫn.
- IDE và server hiểu khác nhau về new-code scope.
- Một rule được đánh dấu advisory ở IDE nhưng là điều kiện blocking trong CI.
- CI gửi sai branch/PR metadata nên server đánh giá nhầm baseline.

### Khác phạm vi file được phân tích

Một môi trường có thể loại trừ thư mục generated code, test source hoặc module phụ; môi trường khác lại phân tích toàn repository. Các thiết lập `sonar.sources`, `sonar.tests`, exclusion, path filters, ignore patterns hoặc cấu hình tương đương có thể làm số findings và metrics khác nhau.

Nếu IDE chỉ phân tích file đang mở trong khi CI quét toàn dự án, hai kết quả không thể so sánh trực tiếp. Cần ghi rõ phạm vi của từng loại kiểm tra và chỉ so sánh khi scope tương đương.

### Khác môi trường build và dependency

JDK, compiler flags, Maven/Gradle profile, dependency graph, generated sources, encoding và classpath có thể ảnh hưởng đến analyzer. Ví dụ, scanner Java cần bytecode và classpath phù hợp; nếu IDE dùng output build gần nhất còn CI compile lại với JDK hoặc profile khác, findings có thể khác.

### Cấu hình bị ghi đè hoặc kế thừa ngoài dự kiến

Tham số có thể đến từ nhiều nguồn và có thứ tự ưu tiên khác nhau. Một giá trị trong file có thể bị command-line argument ghi đè; một biến môi trường có thể đổi server URL hoặc project key; một shared workflow có thể thêm exclusion mà repository không khai báo.

Các dấu hiệu thường gặp:

- File cấu hình trông đúng nhưng log scanner cho thấy giá trị khác.
- Một repository có kết quả khác các repository dùng cùng template.
- Chạy local bằng wrapper cho kết quả khác khi gọi build tool toàn cục.
- CI chạy từ thư mục làm việc khác nên không tìm thấy file config.
- Một workflow reusable được cập nhật và ảnh hưởng nhiều repository cùng lúc.

## Thiết lập nguồn chuẩn cho từng loại cấu hình

Không nhất thiết phải đặt toàn bộ cấu hình ở một nơi. Điều quan trọng là mỗi loại thiết lập có nguồn sở hữu rõ ràng và cách đồng bộ được xác định.

Một cách phân chia tham khảo:

| Thành phần | Nguồn chuẩn có thể chọn | Cách đồng bộ |
|---|---|---|
| Format/lint rules | File trong repository như `.editorconfig` hoặc lint config. | IDE và CI đọc cùng file, phiên bản plugin được quản lý. |
| Build tool/JDK/compiler | Wrapper, toolchain config và CI image/tool setup. | Developer và CI dùng phiên bản tương thích đã pin. |
| Scanner command/options | Build file hoặc shared workflow được version control. | CI dùng đúng file/argument đã review; local có lệnh chuẩn. |
| Quality Profile/rule parameters | Máy chủ chất lượng hoặc policy-as-code tùy nền tảng. | Có version/audit và cơ chế đồng bộ IDE connected mode. |
| Quality Gate | Máy chủ hoặc cấu hình quản trị tập trung. | Lưu phiên bản, điều kiện và lịch sử thay đổi. |
| New-code definition | Chính sách dự án được quản lý tập trung. | IDE/PR/CI dùng cùng baseline hoặc tham chiếu tương đương. |
| File scope/exclusions | Repository config hoặc policy trung tâm được công bố rõ. | Kiểm tra hiệu lực trên IDE và CI. |
| Credentials/permissions | Secret store và identity của từng môi trường. | Không đưa bí mật vào file version control; quyền tối thiểu theo job. |

Đây là mô hình tham khảo. Một tổ chức có thể chọn nguồn chuẩn khác, miễn là có owner, version, quy trình thay đổi và cách xác minh cấu hình hiệu lực. Không để hai nguồn cùng có quyền quyết định một tham số mà không quy định rõ nguồn nào thắng.

### Lưu cấu hình dùng chung trong repository

Các cấu hình có thể chia sẻ và review cùng mã nguồn thường phù hợp với version control:

- Formatter và lint rules.
- Build tool wrapper và compiler target.
- Scanner project properties không chứa secret.
- Đường dẫn report và mapping module.
- Shared workflow reference hoặc file pipeline.
- Exclusions có lý do và owner.

Khi cấu hình nằm trong repository, thay đổi được review cùng PR, có lịch sử commit và có thể khôi phục. Tuy nhiên, không nên đưa token, mật khẩu, private key hoặc thông tin nhạy cảm vào các file này. Những giá trị theo môi trường nên được inject từ secret manager hoặc biến môi trường được kiểm soát.

### Quản trị cấu hình trên máy chủ

Một số thiết lập cần quản lý tập trung như Quality Profile, Quality Gate, project permission và new-code definition. Với các thiết lập này, hãy lưu:

- Tên và định danh cấu hình.
- Phiên bản hoặc thời điểm snapshot.
- Danh sách rule và parameters quan trọng.
- Repository/project áp dụng.
- Người phê duyệt và người thay đổi.
- Lý do, ticket hoặc PR liên quan.
- Ngày hiệu lực và phương án rollback.

Nếu nền tảng hỗ trợ export profile/gate qua API hoặc file, hãy lưu bản export có version vào kho cấu hình được quản lý. Nếu không hỗ trợ, duy trì bản ghi thay đổi và ảnh chụp cấu hình hiệu lực theo quy trình nội bộ. Không giả định dashboard hiện tại giữ đầy đủ lịch sử của mọi lần thay đổi.

## Phát hiện drift bằng cách so sánh cấu hình hiệu lực

Phát hiện drift cần có hai thứ: một cấu hình chuẩn có thể xác định và bằng chứng về cấu hình đang chạy. Quy trình tổng quát:

1. Xác định loại cấu hình và nguồn chuẩn.
2. Thu thập phiên bản/giá trị hiệu lực từ IDE, CI và server.
3. Chuẩn hóa dữ liệu để có thể so sánh.
4. So sánh từng tham số và phân loại sai khác.
5. Đánh giá ảnh hưởng tới findings, metrics và Quality Gate.
6. Sửa nguồn gây lệch hoặc ghi nhận ngoại lệ có chủ đích.
7. Chạy lại kiểm tra trên cùng commit để xác nhận.
8. Lưu bằng chứng và cảnh báo nếu drift tái xuất hiện.

### Lập ma trận so sánh

Một ma trận đơn giản giúp nhìn ra môi trường nào khác chuẩn:

| Hạng mục | IDE | CI | Máy chủ | Chuẩn mong đợi |
|---|---|---|---|---|
| Scanner/plugin version |  |  |  |  |
| JDK/compiler |  |  |  |  |
| Build tool/wrapper |  |  |  |  |
| Quality Profile |  |  |  |  |
| Rule parameters |  |  |  |  |
| Quality Gate |  |  |  |  |
| New-code baseline |  |  |  |  |
| Source/test scope |  |  |  |  |
| Exclusions |  |  |  |  |
| Coverage report path |  |  |  |  |
| Encoding/locale |  |  |  |  |

Điền phiên bản hoặc giá trị thực tế, không chỉ ghi “giống” hay “khác”. Nếu một trường không áp dụng ở IDE, đánh dấu `N/A` và giải thích. Ví dụ, Quality Gate có thể chỉ được đánh giá trên server; khi đó IDE không có giá trị tương ứng để so sánh, nhưng vẫn cần xác định profile và rule mà IDE sử dụng.

### Chuẩn hóa trước khi so sánh

Hai cấu hình có thể khác cách viết nhưng có ý nghĩa giống nhau. Ví dụ, thứ tự thuộc tính trong YAML không làm thay đổi cấu hình; đường dẫn tương đối có thể được resolve thành đường dẫn tuyệt đối khác nhau theo workspace. Trước khi so sánh, cần chuẩn hóa:

- Sắp xếp key/object theo quy tắc nhất quán.
- Chuẩn hóa path separator và xác định working directory.
- Chuẩn hóa version format và alias.
- Phân biệt giá trị mặc định với giá trị được khai báo tường minh.
- Loại bỏ timestamp hoặc trường động không ảnh hưởng hành vi.
- Giữ nguyên các tham số có ý nghĩa như severity, threshold và exclusions.

Có thể tạo hash từ cấu hình đã chuẩn hóa để phát hiện thay đổi nhanh. Tuy nhiên, hash chỉ cho biết nội dung chuẩn hóa thay đổi; nó không giải thích tham số nào khác và không chứng minh cấu hình đó được công cụ áp dụng. Khi phát hiện hash khác, cần xem diff chi tiết và xác minh effective configuration.

## Thu thập bằng chứng từ IDE

IDE là môi trường có nhiều khác biệt theo cá nhân, nên cần tách thiết lập dự án khỏi thiết lập riêng của người dùng.

Kiểm tra các yếu tố:

- Phiên bản IDE và plugin phân tích.
- Chế độ kết nối server (nếu công cụ hỗ trợ) và thời điểm đồng bộ gần nhất.
- Quality Profile hoặc rule set đang được sử dụng.
- Build tool/JDK mà IDE chọn cho project.
- Project SDK, language level và compiler settings.
- Formatter, lint config và file exclusions.
- Workspace-specific settings không được commit.
- Cache rule hoặc analyzer có thể chưa được làm mới.

Nếu IDE hỗ trợ connected mode, kiểm tra project binding, server connection, profile được đồng bộ và trạng thái kết nối. Connected mode có thể đồng bộ một phần cấu hình theo khả năng sản phẩm; không nên giả định nó đồng bộ cả Quality Gate, coverage hoặc toàn bộ scanner properties.

### So sánh bằng lệnh chạy local chuẩn

Để tách lỗi IDE khỏi lỗi build/scanner, cung cấp một lệnh local chuẩn dùng cùng wrapper và cấu hình với CI. Ví dụ:

```bash
./mvnw -B clean verify
```

Đây chỉ là ví dụ cho dự án Maven. Lệnh phân tích cụ thể phụ thuộc scanner và cách tích hợp. Nếu lệnh local chuẩn cho kết quả giống CI nhưng IDE khác, tập trung kiểm tra plugin, profile binding, cache và project SDK. Nếu local và CI khác nhau, kiểm tra JDK, environment, working directory, arguments và report input.

Không yêu cầu developer tự thêm tham số tùy ý để “làm cho IDE xanh”. Hãy dùng script hoặc task được version control để mọi người chạy cùng cấu hình.

## Thu thập bằng chứng từ CI

CI là môi trường thực thi có thể kiểm soát hơn IDE, nhưng vẫn có thể nhận tham số ẩn hoặc phụ thuộc runner. Mỗi lần chạy nên ghi nhận:

- Commit SHA, base SHA, branch/PR ID và run ID.
- Runner image/OS/architecture.
- JDK, compiler, build tool và wrapper version.
- Scanner/plugin version.
- Command line và các tham số không nhạy cảm.
- Đường dẫn config được nạp và working directory.
- Biến môi trường có ảnh hưởng tới cấu hình (chỉ tên/nguồn, không log secret).
- Source/test scope, exclusions và report path.
- Quality Profile/Gate identity hoặc analysis ID từ server.
- Cache hit/miss nếu cache có thể ảnh hưởng output.

Không in token, mật khẩu hoặc giá trị secret vào log. Nếu cần điều tra một biến môi trường, ghi tên biến và nguồn cấp; chỉ hiển thị giá trị đã được redact nếu thực sự cần.

### Dùng effective configuration thay vì chỉ đọc file

Nếu build tool hoặc scanner có lệnh xuất cấu hình hiệu lực, dùng nó trong job chẩn đoán. Với Maven, có thể dùng effective POM để hiểu plugin management, profile và property sau khi kế thừa. Với Gradle, dùng task/configuration report phù hợp để xem dependency và task graph. Với scanner, dùng log verbose có kiểm soát hoặc API để xác định tham số thực sự được áp dụng.

Không phải công cụ nào cũng có một lệnh xuất toàn bộ cấu hình hiệu lực. Trong trường hợp đó, kết hợp log, metadata của analysis task, file config đã resolve và snapshot server-side. Ghi lại giới hạn của bằng chứng thay vì khẳng định đã so sánh toàn bộ cấu hình.

## Thu thập bằng chứng từ máy chủ chất lượng

Máy chủ có thể thay đổi độc lập với repository. Cần theo dõi:

- Quality Profile gán cho project và ngôn ngữ.
- Rule active/inactive, severity và parameters.
- Quality Gate và ngưỡng metric.
- New-code definition/baseline.
- Project-level settings, exclusions và branch configuration.
- Phiên bản server/analyzer engine.
- Permission và group mapping ảnh hưởng ai có thể xem hoặc thay đổi.
- Lịch sử thay đổi cấu hình và người thực hiện.

Nếu có nhiều project, kiểm tra việc kế thừa profile mặc định và override riêng. Một project có thể không dùng profile mà nhóm nghĩ nó đang dùng vì administrator đã gán profile khác hoặc một thay đổi chưa được truyền tới project.

### Kiểm tra Quality Profile và Gate theo thời điểm

Khi so sánh report lịch sử, phải biết profile/gate nào có hiệu lực tại thời điểm analysis. Cấu hình hiện tại không nhất thiết là cấu hình đã dùng cho report cũ. Lưu version/snapshot hoặc audit history giúp xác định chính xác điều kiện.

Nếu nền tảng không lưu phiên bản gate rõ ràng, lưu bản export hoặc snapshot có thời điểm và liên kết với analysis ID. Không thay đổi gate giữa quá trình điều tra rồi dùng cấu hình mới để giải thích kết quả cũ.

## Phân loại drift theo mức độ ảnh hưởng

Không phải mọi sai khác đều cần chặn pipeline. Có thể phân loại:

| Mức | Ví dụ | Cách xử lý |
|---|---|---|
| **Critical** | CI dùng Quality Gate khác chuẩn; scanner bỏ qua module quan trọng; token/quyền không đúng; report gắn sai commit. | Dừng quyết định merge/release cho tới khi xác minh và sửa. |
| **High** | IDE và CI dùng profile/rule parameters khác; JDK hoặc scanner không tương thích; coverage path thiếu. | Tạo cảnh báo ưu tiên cao, sửa trước khi mở rộng hoặc phát hành. |
| **Medium** | Plugin IDE chậm cập nhật; formatter khác cấu hình dự án; một nhóm file có exclusion chưa được giải thích. | Giao owner và thời hạn đồng bộ; theo dõi ảnh hưởng. |
| **Low/Informational** | Khác biệt hiển thị, theme, local shortcut hoặc thiết lập cá nhân không ảnh hưởng kết quả. | Ghi nhận nếu cần; không chặn pipeline. |

Severity cần dựa trên tác động tới chất lượng và quyết định, không chỉ dựa vào việc hai chuỗi cấu hình khác nhau. Một IDE có theme khác không phải drift chất lượng; một CI bỏ qua coverage report là drift có thể làm gate đưa ra quyết định sai.

## Phân biệt drift có chủ đích và drift ngoài kiểm soát

Một số khác biệt là hợp lệ:

- IDE có thể bật thêm rule advisory để developer nhận phản hồi sớm.
- CI có thể chạy thêm integration test hoặc full scan không cần chạy mỗi lần trong IDE.
- Máy chủ có thể đánh giá Quality Gate và quản lý quyền tập trung.
- Developer có thể dùng thiết lập giao diện hoặc shortcut riêng.
- CI có thể dùng cache hoặc runner riêng miễn kết quả cuối cùng tương đương và có thể truy vết.

Điều quan trọng là ghi rõ sai khác nào được phép, vì sao, ai phê duyệt và ảnh hưởng của nó. Một ngoại lệ hợp lệ cần có owner, phạm vi và thời hạn nếu có thể. Drift ngoài kiểm soát là sai khác không có lý do hoặc không có người chịu trách nhiệm.

### Mẫu đăng ký ngoại lệ

| Trường | Nội dung cần ghi |
|---|---|
| Hạng mục | Rule, tool version, exclusion, gate hoặc setting bị lệch. |
| Môi trường | IDE, CI, server hoặc một nhóm repository cụ thể. |
| Giá trị chuẩn | Cấu hình đã được phê duyệt. |
| Giá trị ngoại lệ | Cấu hình đang được phép khác. |
| Lý do | Ràng buộc kỹ thuật hoặc nhu cầu vận hành. |
| Ảnh hưởng | Kết quả nào có thể khác và rủi ro còn lại. |
| Người phê duyệt/owner | Vai trò chịu trách nhiệm. |
| Thời hạn/điều kiện kết thúc | Khi nào cần đồng bộ lại. |
| Bằng chứng | PR, ticket, log hoặc snapshot cấu hình. |

Không dùng ngoại lệ để che lỗi cấu hình không giải thích được. Nếu sai khác ảnh hưởng tới điều kiện gate bắt buộc, cần có quyết định rõ ràng của người có thẩm quyền trước khi cho phép tiếp tục.

## Tự động phát hiện drift trong CI

Có thể thêm bước kiểm tra cấu hình vào pipeline để so sánh phiên bản và giá trị quan trọng với chuẩn đã phê duyệt.

Một workflow tổng quát:

```text
Checkout commit
      |
      v
Đọc manifest cấu hình chuẩn
      |
      v
Thu thập toolchain và scanner version
      |
      v
Lấy profile/gate metadata từ server
      |
      v
Chuẩn hóa và so sánh
      |
      +---- Không lệch ----> Tiếp tục build/test/analysis
      |
      +---- Có lệch -------> Phân loại severity và báo cáo
                                  |
                                  v
                          Block hoặc cảnh báo theo policy
```

Ví dụ pseudocode mô tả manifest chuẩn:

```yaml
quality_configuration_baseline:
  toolchain:
    jdk: "17"
    build_tool: "maven-wrapper"
  analysis:
    scanner_version: "pinned-version"
    quality_profile: "java-team-standard"
    quality_gate: "new-code-policy"
  scope:
    source_roots:
      - "src/main"
    test_roots:
      - "src/test"
    exclusions:
      - "build/generated/**"
```

Đây là manifest minh họa do tổ chức tự định nghĩa, không phải file cấu hình trực tiếp của một scanner cụ thể. Các giá trị cần được thay bằng phiên bản, profile và đường dẫn thực tế đã được phê duyệt. Không ghi credential hoặc secret vào manifest.

### So sánh bằng hash và diff

Một job có thể tạo canonical representation từ các giá trị không nhạy cảm rồi tính hash. Nếu hash thay đổi, job xuất diff để reviewer thấy tham số nào khác. Cần tránh hash cả trường động như timestamp, runner ID hoặc token vì sẽ tạo drift giả.

Ví dụ logic:

```text
expected = normalize(approved_configuration)
actual   = normalize(effective_configuration)

if expected == actual:
    report("configuration aligned")
else:
    diff = compare(expected, actual)
    classify(diff)
    publish_drift_report(diff)
```

So sánh cần có danh sách allowlist cho sai khác hợp lệ. Không nên bỏ qua toàn bộ một nhóm tham số chỉ vì một vài trường là khác nhau theo môi trường.

### Kiểm tra định kỳ ngoài PR

Không phải mọi drift đều xuất hiện khi có commit. Máy chủ có thể được administrator thay đổi; IDE plugin có thể tự cập nhật; CI image có thể được nâng cấp. Vì vậy, có thể chạy audit định kỳ để:

- Đối chiếu project profile/gate trên server với catalog chuẩn.
- Kiểm tra phiên bản runner, scanner và build image.
- Phát hiện repository không còn dùng shared workflow được phê duyệt.
- Tìm exclusion hoặc tham số không có owner.
- Kiểm tra report import và new-code definition.
- Gửi báo cáo cho owner theo repository/module.

Lịch kiểm tra cần phù hợp với tốc độ thay đổi cấu hình. Một số kiểm tra nên chạy mỗi PR; kiểm tra catalog toàn tổ chức có thể chạy hằng ngày hoặc theo lịch quản trị.

## Quy trình điều tra khi IDE, CI và server cho kết quả khác nhau

Khi developer báo “IDE xanh nhưng CI đỏ” hoặc “CI pass nhưng server hiển thị findings khác”, hãy điều tra theo trình tự để tránh thay đổi nhiều biến cùng lúc.

1. **Chốt snapshot:** ghi repository, PR, source SHA, base SHA và analysis ID.
2. **Thu thập kết quả:** lưu finding key/rule, metric, gate status và thời điểm ở từng môi trường.
3. **So sánh phạm vi:** file/module/source/test scope, exclusions và new-code baseline.
4. **So sánh toolchain:** IDE/plugin, JDK/compiler, build tool, scanner và analyzer version.
5. **So sánh rule/policy:** Quality Profile, parameters, severity, Quality Gate và gate thresholds.
6. **Kiểm tra input report:** test execution, coverage path, bytecode, classpath và generated sources.
7. **Kiểm tra tham số ghi đè:** command line, environment variables, project settings và reusable workflow.
8. **Kiểm tra cache:** rule cache, build cache, scanner cache và artifact có thuộc đúng commit không.
9. **Chạy lại có kiểm soát:** dùng lệnh chuẩn, cùng SHA và cấu hình đã ghi nhận.
10. **Ghi nhận nguyên nhân:** phân loại drift, sửa nguồn chuẩn hoặc tạo ngoại lệ có owner.
11. **Xác minh sau sửa:** chạy lại IDE/CI/server và lưu bằng chứng cho thấy kết quả đã đồng bộ.

Không nên bắt đầu bằng cách xóa mọi cache hoặc nâng tất cả plugin. Việc đó có thể thay đổi nhiều biến và làm mất bằng chứng. Trước tiên hãy chụp lại phiên bản, tham số và kết quả của lần chạy gây lỗi.

## Ví dụ: IDE không thấy finding nhưng CI Quality Gate thất bại

Một developer mở file Java trong IDE và không thấy cảnh báo về độ phức tạp. PR được tạo, CI chạy scanner và Quality Gate thất bại vì rule complexity mới được kích hoạt.

Nhóm điều tra và phát hiện:

1. CI dùng Quality Profile `java-team-standard` trên server.
2. IDE đang chạy plugin ở chế độ độc lập với profile mặc định, không đồng bộ profile dự án.
3. Rule complexity đã được bật trên server trong một thay đổi quản trị trước đó.
4. Source SHA và phạm vi file của IDE/CI là tương đương; khác biệt nằm ở profile.

Nhóm xử lý bằng cách cấu hình IDE kết nối đúng project/profile theo khả năng công cụ, hướng dẫn developer đồng bộ rule và thêm thông tin profile/version vào log CI. Nhóm cũng giữ một bản ghi thay đổi profile để những PR cũ có thể được giải thích theo policy tại thời điểm phân tích.

Nếu IDE không hỗ trợ đồng bộ rule đó, nhóm ghi rõ giới hạn và coi CI/server là nơi quyết định. Không được tuyên bố IDE đã kiểm tra đầy đủ mọi điều kiện của Quality Gate.

## Ví dụ: coverage khác nhau giữa CI và máy chủ

CI báo coverage 84%, nhưng dashboard server chỉ hiển thị 71%. Có thể do:

- CI tạo report cho một module nhưng scanner chỉ nhập module khác.
- Đường dẫn report được cấu hình tương đối theo working directory khác.
- Server nhận report cũ từ artifact của run trước.
- Scanner phân loại source/test hoặc exclusions khác với build.
- CI báo tổng coverage, dashboard đang hiển thị coverage của new code.
- Một module bị bỏ khỏi analysis scope.

Để xác định nguyên nhân, kiểm tra report file, timestamp, commit SHA, module mapping, source roots, test roots và metric definition. So sánh cùng một loại metric và cùng phạm vi trước khi kết luận có drift. Sau khi sửa, xác nhận server nhận report mới với analysis ID của đúng PR.

## Ngăn drift tái diễn

Phát hiện một lần chưa đủ. Cần đưa kiểm soát vào quy trình thay đổi cấu hình.

### Quản lý phiên bản và cập nhật

- Pin tool/plugin/build versions trong wrapper, build file hoặc CI image.
- Cập nhật IDE plugin theo khuyến nghị và lịch đã công bố.
- Quản lý Quality Profile/Gate như policy có owner và lịch sử.
- Thử rule/analyzer update trên repository đại diện trước khi áp dụng rộng.
- Ghi nhận tác động của update tới findings, metrics và thời gian pipeline.
- Tránh dùng `latest` hoặc alias di động cho công cụ ảnh hưởng quyết định.

### Review thay đổi cấu hình

Các thay đổi sau nên có review phù hợp:

- Scanner command, project properties và exclusions.
- JDK, compiler flags, build tool và plugin.
- Shared workflow, reusable action và runner image.
- Quality Profile, rule parameters và severity.
- Quality Gate, new-code definition và metric thresholds.
- Source/test mapping và coverage report path.
- Quyền truy cập, project binding và server integration.

Với thay đổi ảnh hưởng nhiều repository, cần thông báo owner, có kế hoạch rollout và rollback. Một profile mới có thể tạo hàng loạt findings; hãy đo tác động và chuẩn bị quy trình triage trước khi bật gate blocking.

### Kiểm tra tính tương đương định kỳ

Chọn một repository chuẩn với các ví dụ đã biết. Chạy phân tích trong IDE, CI và server trên cùng commit, rồi so sánh:

- Tool/analyzer version.
- Rule IDs và parameters được áp dụng.
- Findings và vị trí.
- Source/test scope và exclusions.
- Coverage/duplication/complexity metrics.
- New-code baseline và Quality Gate result.

Không kỳ vọng IDE luôn tạo toàn bộ metric hoặc gate result giống server. Hãy xác định phần nào cần tương đương và phần nào thuộc riêng từng môi trường. Mục tiêu là không có khác biệt không giải thích được trong các điều kiện quyết định chất lượng.

## Chỉ số theo dõi configuration drift

Có thể theo dõi:

- Tỷ lệ repository dùng toolchain và scanner version được phê duyệt.
- Tỷ lệ IDE/project được bind tới profile chuẩn nếu công cụ hỗ trợ.
- Số project có Quality Profile/Gate khác catalog chuẩn.
- Số exclusions hoặc override không có owner/lý do.
- Số PR thất bại do khác cấu hình hoặc thiếu report.
- Số lần CI/server tạo kết quả khác nhau trên cùng commit và scope.
- Thời gian trung bình từ lúc phát hiện drift đến lúc khắc phục.
- Số ngoại lệ còn hiệu lực và số ngoại lệ quá hạn.
- Số thay đổi cấu hình không có PR/ticket/audit record tương ứng.

Không tối ưu bằng cách ép mọi môi trường có cấu hình giống hệt từng chi tiết. Một số khác biệt là cần thiết. Chỉ số cần tập trung vào drift ảnh hưởng tới kết quả, quyền, khả năng truy vết hoặc quyết định gate.

## Checklist phát hiện và xử lý cấu hình lệch

- [ ] Đã xác định nguồn chuẩn cho formatter/lint, build, scanner, profile, gate và scope.
- [ ] Đã phân biệt cấu hình chuẩn với cấu hình hiệu lực.
- [ ] Đã ghi nhận IDE/plugin, JDK/compiler, build tool và scanner version.
- [ ] Đã kiểm tra IDE connected mode/project binding nếu công cụ hỗ trợ.
- [ ] Đã xác định Quality Profile, rule parameters và Quality Gate thực tế trên server.
- [ ] Đã so sánh source/test scope, exclusions và new-code baseline.
- [ ] Đã xác nhận coverage/test report thuộc đúng commit và analysis run.
- [ ] Đã kiểm tra command-line arguments, environment variables và shared workflow override.
- [ ] Đã xem cache và artifact có thể làm kết quả cũ được tái sử dụng không.
- [ ] Đã phân loại drift theo tác động và phân biệt ngoại lệ có chủ đích.
- [ ] Có owner, lý do, thời hạn và bằng chứng cho mỗi ngoại lệ.
- [ ] Có kiểm tra tự động hoặc định kỳ để phát hiện drift tái diễn.
- [ ] Thay đổi cấu hình được review, version và có phương án rollback.
- [ ] Đã chạy lại cùng commit sau khi sửa và xác nhận kết quả đồng bộ.
- [ ] Không ghi secret hoặc giá trị nhạy cảm vào log cấu hình.

Phát hiện cấu hình lệch giữa IDE, CI và máy chủ đòi hỏi so sánh cấu hình hiệu lực trên cùng một snapshot mã. Hãy xác định nguồn chuẩn, ghi nhận toolchain, rule/profile, gate, scope và report input, sau đó phân loại sai khác theo ảnh hưởng. Những khác biệt có chủ đích cần được ghi nhận và có owner; drift không giải thích được phải được sửa và xác minh bằng lần chạy mới. Khi cấu hình được quản lý có phiên bản, có lịch sử và được kiểm tra định kỳ, developer có thể tin hơn vào phản hồi từ IDE, còn CI và máy chủ đưa ra quyết định chất lượng nhất quán và có thể truy vết.
