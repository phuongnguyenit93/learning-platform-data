# Mã nguồn, bytecode và metadata cần cho phân tích Java

Phân tích chất lượng mã Java cần nhiều thông tin hơn danh sách file `.java`. Mã nguồn cho biết lập trình viên đã viết gì; bytecode cho biết trình biên dịch đã chuyển mã đó thành lớp và phương thức nào; metadata của dự án cho biết các file thuộc module nào, dùng phiên bản Java nào, phụ thuộc vào thư viện nào và được build với cấu hình ra sao. Khi các nguồn thông tin này đầy đủ và khớp với cùng một phiên bản mã, công cụ phân tích có thể hiểu kiểu dữ liệu, lời gọi phương thức, quan hệ kế thừa và ngữ cảnh biên dịch chính xác hơn.

Nếu thiếu bytecode hoặc classpath, công cụ có thể không phân giải được kiểu và phương thức. Nếu metadata sai, công cụ có thể hiểu nhầm source root, bỏ qua module hoặc phân tích bằng một cấu hình Java khác với cấu hình build thực tế. Kết quả khi đó có thể thiếu cảnh báo, tạo cảnh báo không chính xác hoặc không cung cấp đủ dữ liệu để đánh giá chất lượng. Vì vậy, pipeline cần tạo và chuyển giao đúng mã nguồn, bytecode cùng metadata trước khi chạy bước phân tích.

## Ba nhóm bằng chứng và vai trò của chúng

### Mã nguồn: nơi công cụ xác định vấn đề

Mã nguồn Java thường nằm trong các file `.java`. Đây là đầu vào để công cụ đọc cấu trúc chương trình, vị trí dòng mã, biểu thức, câu lệnh, chú thích và cách lập trình viên tổ chức lớp hoặc phương thức.

Từ mã nguồn, công cụ có thể kiểm tra các vấn đề như:

- Cách đặt tên, định dạng và cấu trúc lớp, phương thức.
- Nhánh điều kiện phức tạp, phương thức quá dài hoặc trách nhiệm không rõ ràng.
- Cách xử lý ngoại lệ, tài nguyên và giá trị null.
- Mẫu sử dụng API có nguy cơ gây lỗi hoặc tạo điểm yếu bảo mật.
- Các đoạn mã lặp lại và những cấu trúc khó bảo trì.

Để đọc mã nguồn đúng cách, công cụ cần biết file nào là mã sản phẩm, file nào là mã kiểm thử, file nào được sinh tự động và thư mục nào thuộc từng module. Cùng một repository có thể chứa mã Java, Kotlin, script build, tài nguyên, test và mã sinh; không thể mặc định mọi file trong repository đều là source của cùng một chương trình.

### Bytecode: kết quả biên dịch để hiểu ngữ nghĩa

Trình biên dịch Java chuyển mã nguồn thành bytecode, thường được lưu trong file `.class`. Bytecode mô tả lớp, trường, phương thức, lời gọi, kiểu dữ liệu và các lệnh mà máy ảo Java (JVM) có thể thực thi. File class còn có constant pool, descriptor và các thuộc tính khác; tùy cách biên dịch, nó có thể chứa thông tin gắn vị trí lệnh với dòng nguồn.

Bytecode giúp bộ phân tích hiểu chương trình sau khi biên dịch. Khi phân tích một lời gọi phương thức, chẳng hạn, công cụ cần biết kiểu thực tế, chữ ký phương thức và lớp định nghĩa phương thức đó. Mã nguồn của một file riêng lẻ có thể chưa đủ để giải quyết những thông tin này, đặc biệt khi dự án có nhiều module, kế thừa, generic, overload hoặc phụ thuộc bên ngoài.

Bytecode thường được tạo trong thư mục đầu ra của build:

| Công cụ build | Bytecode mã sản phẩm thường gặp | Bytecode mã kiểm thử thường gặp |
|---|---|---|
| Maven | `target/classes` | `target/test-classes` |
| Gradle | `build/classes/java/main` | `build/classes/java/test` |

Đường dẫn có thể khác khi dự án tùy chỉnh source set, build directory, module hoặc task. Đây là ví dụ phổ biến, không phải quy ước bắt buộc cho mọi repository.

Bytecode không thay thế mã nguồn. Công cụ thường cần cả hai: mã nguồn để xác định vị trí và nội dung cần đánh giá, bytecode để phân giải ngữ nghĩa dựa trên kết quả biên dịch. Một file `.class` cũ không đại diện cho mã nguồn mới nhất nếu source đã thay đổi sau lần build.

### Metadata: mô tả cách mã được tổ chức và biên dịch

Metadata là thông tin mô tả dự án và môi trường build để công cụ hiểu đúng mối quan hệ giữa source, bytecode và dependency. Metadata thường đến từ các file cấu hình build, cấu hình scanner và kết quả của pipeline.

Những thông tin quan trọng gồm:

- **Cấu trúc module:** module gốc, module con, quan hệ phụ thuộc và thư mục đầu ra của từng module.
- **Phiên bản Java:** JDK dùng để biên dịch, Java language level và phiên bản bytecode mục tiêu, ví dụ cấu hình `--release` hoặc toolchain.
- **Source root và test root:** thư mục mã sản phẩm, thư mục test và thư mục mã được sinh.
- **Classpath hoặc module path:** các file JAR và module cần thiết để giải quyết kiểu, lớp và phương thức được tham chiếu.
- **Cấu hình biên dịch:** annotation processor, compiler plugin, tùy chọn biên dịch và cấu hình sinh mã.
- **Encoding:** cách giải mã nội dung source, thường được thống nhất ở mức UTF-8 trong dự án.
- **Thông tin kiểm thử và coverage:** vị trí test, test report và báo cáo coverage nếu quy trình cần đo các chỉ số này.
- **Thông tin quản lý phiên bản:** commit, nhánh và dữ liệu SCM cần thiết để gắn kết quả phân tích với thay đổi cụ thể.

Metadata giúp công cụ tái tạo bối cảnh build. Chỉ có file `.java` và `.class` nhưng thiếu dependency hoặc thông tin module vẫn có thể khiến phân tích ngữ nghĩa không đầy đủ.

## Bytecode và classpath phối hợp như thế nào?

Classpath là danh sách thư mục và thư viện mà trình biên dịch hoặc công cụ phân tích dùng để tìm lớp cần thiết. Với dự án Java, nó thường gồm bytecode của các module nội bộ và các thư viện phụ thuộc. Với dự án dùng Java module system, module path cũng có thể tham gia quá trình phân giải.

Ví dụ, lớp `OrderService` gọi `TaxCalculator` nằm trong module `billing` và sử dụng `BigDecimal` cùng một thư viện bên ngoài. Để phân tích chính xác, công cụ cần biết:

1. Source của `OrderService` để xác định lời gọi và vị trí trong mã.
2. Bytecode của module chứa `TaxCalculator` để giải quyết kiểu và chữ ký phương thức nội bộ.
3. Thư viện JAR cùng phiên bản phù hợp để giải quyết lớp bên ngoài.
4. Metadata về module và dependency để biết những đầu vào đó thuộc cùng cấu hình build.

Nếu thiếu một dependency, công cụ có thể đánh dấu kiểu không phân giải được. Nếu classpath trỏ đến phiên bản thư viện khác với phiên bản được dùng khi build, kết quả phân tích có thể không phản ánh đúng hành vi của chương trình thực tế.

| Đầu vào | Câu hỏi mà nó giúp trả lời |
|---|---|
| Source `.java` | Lập trình viên viết câu lệnh nào và vấn đề nằm ở dòng nào? |
| Bytecode `.class` của module | Lớp và phương thức nội bộ nào thực sự được biên dịch? |
| Dependency JAR / module path | Kiểu và phương thức bên ngoài được định nghĩa ở đâu? |
| Metadata build | Những file và thư viện trên có thuộc cùng module, phiên bản Java và cấu hình build không? |

Vì vậy, classpath không chỉ là danh sách thư viện để build thành công. Nó còn là một phần ngữ cảnh ngữ nghĩa của phân tích Java.

## Phân biệt đầu vào của mã sản phẩm và mã kiểm thử

Nhiều dự án có ít nhất hai nhóm source: mã sản phẩm và mã kiểm thử. Chúng có mục tiêu phân tích khác nhau và thường được biên dịch vào các thư mục khác nhau.

| Nhóm | Ví dụ source root | Đầu ra thường gặp | Mục đích |
|---|---|---|---|
| Mã sản phẩm | `src/main/java` | `target/classes` hoặc `build/classes/java/main` | Phân tích logic được triển khai và đo chất lượng mã sản phẩm |
| Mã kiểm thử | `src/test/java` | `target/test-classes` hoặc `build/classes/java/test` | Phân tích chất lượng test, nhận diện test và liên kết test với mã sản phẩm |
| Mã được sinh | Thư mục do generator hoặc annotation processor tạo | Tùy build tool và cấu hình source set | Xác định riêng để tránh nhầm mã đầu ra với mã được duy trì thủ công |

Không nên gộp mọi source root vào một nhóm nếu công cụ cần phân biệt source và test. Nếu test bị nhận diện như mã sản phẩm, coverage và các chỉ số theo mã mới có thể bị diễn giải sai. Nếu test không được nhận diện, công cụ cũng có thể không áp dụng đúng rule hoặc phép đo dành cho test.

Bytecode của test cũng có thể cần thiết để phân tích các tham chiếu và cấu trúc trong test. Nếu dự án có test source nhưng chưa chạy bước biên dịch test, thư mục test binaries có thể chưa tồn tại. Pipeline cần thể hiện rõ việc test chưa được build thay vì giả định đã có đủ đầu vào.

## Metadata phiên bản Java và cấu hình compiler

Một dự án có thể chạy scanner bằng một JDK nhưng biên dịch source với một Java language level khác. Hai phiên bản này có vai trò khác nhau:

- **JDK dùng để chạy công cụ:** môi trường thực thi scanner hoặc analyzer; cần đáp ứng phiên bản được công cụ hỗ trợ.
- **JDK hoặc toolchain dùng để build:** trình biên dịch tạo bytecode cho dự án.
- **Language level / release:** phiên bản cú pháp và API mà source được phép sử dụng.
- **Target bytecode:** phiên bản định dạng class mà compiler tạo ra.

Ví dụ, máy CI có thể chạy một JDK mới nhưng dự án vẫn biên dịch với `--release` của phiên bản Java thấp hơn để tương thích môi trường triển khai. Công cụ phân tích cần hiểu đúng cấu hình release đó, không suy luận chỉ từ JDK đang chạy scanner.

Nếu metadata không khớp, có thể xảy ra các vấn đề như:

- Analyzer không đọc được class do phiên bản bytecode không được hỗ trợ.
- Một API bị coi là hợp lệ dù không có trong phiên bản Java mục tiêu.
- Cú pháp mới bị hiểu sai vì language level cấu hình thấp.
- Kết quả phân tích không nhất quán giữa máy lập trình viên và CI.

Nên khai báo Java toolchain, source compatibility hoặc release rõ ràng trong build script. Không dựa vào JDK mặc định của máy chạy vì môi trường của từng developer và runner có thể khác nhau.

## Annotation processor và mã sinh tự động

Java có thể tạo mã trong quá trình biên dịch thông qua annotation processor hoặc generator. Ví dụ, một thư viện xử lý annotation có thể sinh lớp builder, mapper hoặc metadata để compiler sử dụng. Các file được sinh có thể nằm trong thư mục build riêng và chỉ xuất hiện sau khi chạy task tương ứng.

Nếu scanner chạy trước bước generate-sources hoặc compile, nó có thể không tìm thấy các kiểu mà source đang tham chiếu. Kết quả có thể xuất hiện lỗi phân giải symbol hoặc phân tích thiếu một phần chương trình.

Khi cấu hình pipeline, cần xác định:

- Task nào tạo mã nguồn sinh tự động?
- Mã sinh nằm ở thư mục nào và được đăng ký vào source set nào?
- Generator và annotation processor dùng phiên bản nào?
- Bytecode của mã sinh được đặt ở output directory nào?
- Mã sinh có cần phân tích tĩnh, coverage hoặc duplication hay được xử lý theo chính sách riêng?

Không nên loại trừ toàn bộ thư mục generated chỉ vì tên thư mục có chữ `generated`. Một số dự án đặt mã nguồn được duy trì thủ công trong thư mục đó. Cần kiểm tra cấu trúc thực tế và phân biệt file đầu ra với template hoặc generator do nhóm quản lý.

## Các bằng chứng bổ sung ngoài source và bytecode

Source, bytecode và metadata build là nền tảng cho phân tích Java. Một quy trình kiểm tra chất lượng có thể cần thêm bằng chứng để tính toán các chỉ số và gắn kết kết quả với thay đổi.

### Báo cáo coverage

Coverage report thường được tạo bởi công cụ đo coverage sau khi chạy test, ví dụ định dạng XML từ JaCoCo. Báo cáo cho biết các dòng hoặc nhánh mã được thực thi trong những test đã chạy. Nó là dữ liệu bổ sung cho phép đo coverage, không thay thế bytecode hay source.

Để kết quả có ý nghĩa, báo cáo coverage phải được tạo từ đúng phiên bản mã, khớp với source và class đã biên dịch, và nằm ở đường dẫn scanner có thể đọc. Nếu test thất bại trước khi xuất báo cáo, hoặc report được tạo từ commit cũ, số liệu không thể dùng để xác nhận thay đổi hiện tại.

### Test execution report

Test report cho biết test nào đã chạy, test nào thành công, thất bại hoặc bị bỏ qua. Nó giúp nhóm phân biệt coverage thấp vì thiếu test với coverage thấp do test không thực thi được. Test report và coverage report có mục đích khác nhau; một báo cáo test thành công không tự cho biết mức độ bao phủ mã.

### Dữ liệu SCM

Thông tin commit và lịch sử thay đổi giúp gắn cảnh báo với dòng mã, tác giả thay đổi và khái niệm mã mới theo cấu hình dự án. Nếu CI checkout repository ở chế độ shallow hoặc thiếu metadata SCM, một số thông tin blame hoặc phân tích theo thay đổi có thể không đầy đủ.

### Thông tin dependency

Danh sách dependency và phiên bản đã giải quyết giúp tái tạo classpath và kiểm soát thành phần bên ngoài. Với đánh giá bảo mật chuỗi cung ứng, nhóm có thể cần thêm dependency graph hoặc kết quả quét thành phần. Các dữ liệu này bổ sung cho phân tích source và bytecode, không nên coi là cùng một loại bằng chứng.

## Trình tự build và phân tích trong CI

Phân tích Java nên chạy sau khi pipeline đã tạo các đầu vào cần thiết. Một luồng điển hình như sau:

```mermaid
flowchart TD
    A[Checkout đúng commit] --> B[Đọc cấu hình module và dependency]
    B --> C[Generate sources nếu có]
    C --> D[Compile mã sản phẩm]
    D --> E[Compile và chạy test]
    E --> F[Tạo bytecode và báo cáo kiểm thử]
    F --> G[Thu thập source, class, classpath và metadata]
    G --> H[Chạy phân tích Java]
    H --> I[Đọc issue, coverage và quality gate]
    I --> J[Gắn kết quả với commit hoặc PR]
```

Một số dự án có thể chạy phân tích trước hoặc sau test tùy công cụ và cách thu thập report. Tuy nhiên, trước khi analyzer cần bytecode, task biên dịch tương ứng phải hoàn tất; trước khi nhập coverage, report phải được tạo thành công.

### Ví dụ với Maven

Với cấu trúc Maven thông dụng, mã sản phẩm được biên dịch vào `target/classes`, còn test được biên dịch vào `target/test-classes`. File `pom.xml` mô tả module, dependency, compiler plugin, Java release và các plugin build.

Có thể tách quy trình thành build và phân tích:

```bash
./mvnw -B clean verify
./mvnw -B sonar:sonar
```

Lệnh đầu tiên làm sạch đầu ra cũ, biên dịch và chạy các bước kiểm thử trong lifecycle đến `verify`. Lệnh tiếp theo chạy phân tích trên kết quả build vừa tạo. Cách gọi thực tế phụ thuộc plugin đã cài đặt, cấu hình CI và phiên bản công cụ.

### Ví dụ với Gradle

Với Java plugin mặc định, Gradle thường đặt bytecode mã sản phẩm tại `build/classes/java/main` và bytecode test tại `build/classes/java/test`. `build.gradle` hoặc `build.gradle.kts` mô tả source set, dependency, Java toolchain, compiler options và các task.

Ví dụ quy trình:

```bash
./gradlew clean test
./gradlew sonar
```

Lệnh build đầu tiên tạo class và chạy test. Bước phân tích sau đó sử dụng đầu ra trong cùng workspace. Nếu dự án dùng source set hoặc task tùy chỉnh, cần bảo đảm task tạo bytecode và report đã chạy trước task phân tích theo đúng thứ tự.

### Ví dụ cấu hình scanner dùng đường dẫn bytecode

Khi dùng scanner độc lập thay vì tích hợp trực tiếp với Maven hoặc Gradle, nhóm có thể phải khai báo rõ source, test và output directory. Với cấu hình Java theo kiểu SonarScanner, một dự án đơn module có thể có các thuộc tính thường gặp như sau:

```properties
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=target/classes
sonar.java.test.binaries=target/test-classes
```

Nếu analyzer cần thư viện ngoài mà scanner không tự lấy được từ build tool, cần cung cấp classpath hoặc danh sách thư viện tương ứng theo cú pháp của phiên bản scanner đang dùng. Dự án nhiều module phải khai báo hoặc để integration plugin thu thập đúng output directory của từng module. Không sao chép nguyên đường dẫn Maven vào dự án Gradle hoặc dự án có cấu trúc khác.

Khi dùng plugin Maven hoặc Gradle, plugin thường có thể lấy nhiều thông tin từ model build. Ưu tiên để integration plugin thu thập cấu hình nếu nó đã hỗ trợ; chỉ bổ sung thuộc tính thủ công khi log cho thấy thông tin còn thiếu và đã xác định chính xác đường dẫn.

## Những lỗi thường gặp khi thiếu bằng chứng

| Dấu hiệu | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Không tìm thấy bytecode hoặc thiếu compiled classes | Chưa chạy compile, cấu hình output directory sai hoặc module chưa build | Kiểm tra task compile, thư mục output và log của scanner |
| Không phân giải được kiểu hoặc phương thức | Thiếu dependency, classpath không đầy đủ hoặc phiên bản JAR không khớp | Đối chiếu dependency graph và classpath của build với cấu hình analyzer |
| Phân tích thành công nhưng thiếu module | Module không được build, source root không được nhận diện hoặc cấu hình phạm vi sai | Đối chiếu danh sách module và số file được phân tích với repository |
| Kết quả thay đổi bất thường sau khi build | Scanner dùng bytecode cũ hoặc output còn sót từ lần build trước | Chạy clean build và xác minh timestamp/commit của class files |
| Không nhận diện đúng cú pháp Java | Language level hoặc release metadata sai | Kiểm tra compiler options, toolchain và cấu hình scanner |
| Cảnh báo xuất hiện ở mã sinh | Source set hoặc chính sách generated code chưa rõ | Xác định generator, thư mục đầu ra và phạm vi phân tích dự kiến |
| Coverage không có dữ liệu | Test chưa chạy, report chưa tạo hoặc đường dẫn report sai | Kiểm tra task test, report XML và log nhập report |
| Kết quả mã mới thiếu thông tin SCM | Checkout nông hoặc metadata repository không đầy đủ | Kiểm tra lịch sử commit và cách CI checkout mã |

Không nên xử lý mọi lỗi bằng cách loại trừ file hoặc tắt rule. Trước hết cần xác định loại bằng chứng đang thiếu: source, bytecode, dependency, metadata build, test report, coverage report hay SCM.

## Quy tắc giữ cho các đầu vào nhất quán

Để tránh kết quả sai lệch, nhóm nên áp dụng một số nguyên tắc vận hành:

1. **Cùng một commit:** source, bytecode, test report và coverage report phải được tạo từ cùng phiên bản mã được phân tích.
2. **Build trước, phân tích sau:** bảo đảm các task generate và compile hoàn tất trước khi analyzer cần đọc bytecode.
3. **Không dùng output cũ:** dùng clean build khi cần loại bỏ class files tồn dư; không tái sử dụng artifact không rõ commit nguồn.
4. **Classpath đầy đủ và đúng phiên bản:** dependency phải khớp với cấu hình build thực tế, gồm cả quan hệ module khi cần.
5. **Khai báo Java version rõ ràng:** thống nhất toolchain, language level và target bytecode giữa môi trường phát triển và CI.
6. **Phân biệt source và test:** cấu hình đúng source root, test root và output directory cho từng nhóm.
7. **Theo dõi mã sinh:** chạy generator đúng thời điểm và xác định rõ đầu vào nào được phân tích.
8. **Kiểm tra log và phạm vi:** không coi lần chạy thành công là đầy đủ nếu scanner báo thiếu class, dependency hoặc module.
9. **Lưu bằng chứng:** giữ log build, commit, cấu hình và báo cáo cần thiết để có thể giải thích hoặc tái hiện kết quả.

## Checklist trước khi chạy phân tích Java

- [ ] Scanner đang phân tích đúng commit và nhánh.
- [ ] Build tool và JDK/toolchain được cấu hình rõ ràng.
- [ ] Java language level và target bytecode khớp với cấu hình dự án.
- [ ] Tất cả module cần phân tích đã được build thành công.
- [ ] Bytecode mã sản phẩm có mặt ở output directory đã cấu hình.
- [ ] Bytecode test có mặt nếu quy trình phân tích cần test binaries.
- [ ] Classpath hoặc module path chứa đúng dependency đã giải quyết.
- [ ] Source root, test root và generated source được nhận diện đúng.
- [ ] Test report và coverage report đã được tạo nếu cần các chỉ số tương ứng.
- [ ] Log analyzer không có lỗi phân giải kiểu hoặc thiếu phạm vi chưa được xử lý.
- [ ] Kết quả được liên kết với commit/PR để người review có thể truy vết.

## Kết luận

Phân tích Java đáng tin cậy cần kết hợp mã nguồn, bytecode và metadata build. Source cho biết nội dung và vị trí mã; bytecode cung cấp kết quả biên dịch để phân giải lớp, kiểu và phương thức; metadata mô tả module, Java version, source set, classpath, dependency và cấu hình compiler. Test report, coverage report và SCM bổ sung bằng chứng cho các chỉ số và thay đổi. Khi CI tạo tất cả đầu vào từ cùng một commit, chạy analyzer sau build và xác minh phạm vi thực tế, nhóm có thể giảm lỗi phân tích, tránh kết quả thiếu dữ liệu và đưa ra quyết định chất lượng dựa trên bằng chứng phù hợp.
