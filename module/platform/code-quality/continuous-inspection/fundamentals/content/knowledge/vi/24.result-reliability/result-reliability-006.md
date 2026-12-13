# Đường dẫn khác nhau giữa runner, container và máy cá nhân

## 1. Vì sao đường dẫn có thể làm sai kết quả phân tích?

Trong continuous inspection, pipeline thường build mã, chạy test, tạo coverage report rồi gửi dữ liệu cho scanner hoặc máy chủ phân tích. Các bước này có thể chạy ở những môi trường khác nhau: máy lập trình viên, CI runner trên Windows hoặc Linux, container build, container scanner và máy chủ lưu artifact.

Một file có thể được gọi bằng nhiều đường dẫn tùy môi trường:

| Môi trường | Đường dẫn ví dụ |
|---|---|
| Máy lập trình viên Windows | `C:\Users\dev\work\shop\order\src\main\java\OrderService.java` |
| CI runner Windows | `D:\agent\_work\42\s\order\src\main\java\OrderService.java` |
| Container Linux | `/workspace/shop/order/src/main/java/OrderService.java` |
| Máy lập trình viên Linux | `/home/dev/work/shop/order/src/main/java/OrderService.java` |

Các đường dẫn có thể cùng trỏ đến một file trong cùng commit, nhưng scanner không thể tự suy ra điều đó chỉ từ tên file. Nếu report coverage chứa đường dẫn từ container trong khi scanner tìm source trên runner Windows, việc ánh xạ có thể thất bại. Kết quả là coverage bị thiếu, file không được nhận diện, finding không gắn đúng vị trí hoặc analysis bị báo lỗi.

Vì vậy, cần quản lý đường dẫn như một phần của hợp đồng dữ liệu giữa build, test, report và scanner. Mục tiêu là bảo đảm mọi report được liên kết với đúng source snapshot, dù các bước chạy trong những hệ thống file khác nhau.

## 2. Phân biệt đường dẫn logic và đường dẫn vật lý

**Đường dẫn vật lý (physical path)** là vị trí file trong hệ thống file của một môi trường cụ thể, ví dụ `D:\agent\_work\42\s` hoặc `/workspace/shop`.

**Đường dẫn logic (logical path)** là cách dự án nhận diện file trong cấu trúc repository, ví dụ `order/src/main/java/OrderService.java`.

Đường dẫn logic có thể giữ nguyên khi code chạy trên nhiều hệ điều hành. Đường dẫn vật lý thường thay đổi theo máy, runner, container mount hoặc workspace.

Nên dùng đường dẫn logic tương đối với repository root làm định danh trao đổi khi report format và scanner hỗ trợ. Đường dẫn vật lý vẫn cần thiết để mở file trên môi trường hiện tại, nhưng không nên được coi là định danh toàn cục.

Ví dụ:

~~~text
Repository root:
  D:\agent\_work\42\s

Logical path:
  order/src/main/java/OrderService.java

Resolved path on Windows runner:
  D:\agent\_work\42\s\order\src\main\java\OrderService.java

Resolved path in Linux container:
  /workspace/shop/order/src/main/java/OrderService.java
~~~

Khi hai môi trường cùng checkout một commit, logical path là điểm nối để ánh xạ từ root của môi trường tạo report sang root của môi trường chạy scanner.

## 3. Các tình huống thường gây lệch đường dẫn

| Tình huống | Điều gì xảy ra? | Triệu chứng thường gặp |
|---|---|---|
| Build trên Windows, scan trong Linux container | Drive letter không tồn tại trong container | Scanner báo không tìm thấy source |
| Test trong container, scan trên runner | Report ghi `/workspace/...`, runner có `D:\...` | Coverage XML không ánh xạ được |
| Build và scan ở hai workspace khác nhau | Root checkout khác nhau | Source path bị lệch tiền tố |
| Artifact report được tải vào thư mục khác | Report giữ path gốc của job tạo ra nó | Scanner đọc được XML nhưng không tìm thấy file source |
| Multi-module có base directory riêng | Report tương đối với module nhưng scanner dùng root khác | Một số module mất coverage |
| Symlink hoặc junction | Hai path khác nhau nhưng cùng trỏ tới một thư mục | File bị nhận diện trùng hoặc ngoài scope |
| Khác biệt chữ hoa/thường | Windows thường không phân biệt, Linux thường phân biệt | File chạy local nhưng lỗi trên CI |
| Đường dẫn có dấu cách hoặc Unicode | Script xử lý chuỗi hoặc quote không đúng | Lệnh build/scan đọc nhầm đường dẫn |
| Cache chứa report cũ | Report trỏ tới workspace hoặc commit trước | Coverage không khớp source hiện tại |

Khi gặp lỗi, không nên sửa bằng cách thay mọi dấu gạch chéo hoặc xóa drive letter một cách tùy tiện. Trước hết phải xác định report được tạo ở đâu, scanner đang đọc source từ đâu và công cụ kỳ vọng đường dẫn theo quy tắc nào.

## 4. Xác định repository root làm mốc chung

Mỗi lần build và analysis cần có một root được xác định rõ. Root thường là thư mục chứa repository hoặc project aggregator của Maven/Gradle.

Cần ghi nhận:

- Repository root trong job tạo report.
- Repository root trong job chạy scanner.
- Module base directory nếu dự án nhiều mô-đun.
- Working directory của từng lệnh.
- Commit SHA của source snapshot.
- Đường dẫn report và định dạng report.
- Hệ điều hành và filesystem của runner/container.

Không nên giả định thư mục làm việc hiện tại luôn là repository root. Một lệnh chạy từ thư mục module con có thể tạo report với path tương đối theo module. Một script chạy từ root có thể đọc cùng file theo path khác.

Ví dụ cấu trúc:

~~~text
shop/
  pom.xml
  common/
  order/
  payment/
~~~

Nếu Maven module `order` tạo report tương đối với `shop/order`, còn scanner dùng base directory `shop`, cần cấu hình rõ cách ánh xạ. Đường dẫn `src/main/java/OrderService.java` chỉ có nghĩa khi biết root nào được dùng làm mốc.

## 5. Hiểu các dạng đường dẫn

### 5.1. Absolute path

Absolute path chỉ rõ vị trí theo namespace của một hệ điều hành:

- Windows: `D:\agent\_work\42\s\order\src\main\java\OrderService.java`
- Linux: `/workspace/shop/order/src/main/java/OrderService.java`

Absolute path dễ mở file trong cùng môi trường nhưng thường không portable sang máy khác.

### 5.2. Relative path

Relative path được giải quyết từ một base directory:

- `order/src/main/java/OrderService.java`
- `src/main/java/OrderService.java` khi base directory là module `order`.

Relative path có tính di động hơn, nhưng chỉ có ý nghĩa khi biết base directory và quy tắc resolve. Hai report có cùng chuỗi `src/main/java/Foo.java` có thể chỉ tới hai module khác nhau.

### 5.3. URI và file URL

Một số report hoặc công cụ dùng URI như `file:///workspace/shop/...`. URI có quy tắc encoding riêng; không được xử lý như chuỗi filesystem thuần túy. Ví dụ, dấu cách có thể được mã hóa thành `%20`, còn ký tự Unicode có thể được biểu diễn bằng UTF-8 percent encoding.

Hãy dùng thư viện path/URI của ngôn ngữ hoặc API của công cụ thay vì tự giải mã hoặc nối chuỗi.

### 5.4. Symlink, junction và mount point

Một đường dẫn có thể đi qua symlink trên Linux hoặc junction/reparse point trên Windows. Hai chuỗi path khác nhau có thể trỏ tới cùng một file vật lý. Ngược lại, cùng một chuỗi path trong hai container có thể trỏ tới hai volume khác nhau.

Khi scanner so sánh source root, cần biết công cụ có resolve symlink hay không và quy tắc đó có nhất quán giữa các bước không.

## 6. Khác biệt giữa Windows và Linux

Đường dẫn Windows và Linux khác nhau về cú pháp và hành vi filesystem.

| Thuộc tính | Windows | Linux |
|---|---|---|
| Root | Drive letter như `C:\` hoặc UNC | `/` |
| Separator phổ biến | `\` | `/` |
| Case sensitivity | Thường không phân biệt hoa/thường trên NTFS mặc định | Thường phân biệt |
| Network share | `\\server\share\...` | Thường qua mount point |
| Path separator trong danh sách | Thường `;` | Thường `:` |
| Quyền truy cập | ACL và quyền Windows | Unix permissions, owner/group, ACL |
| Ký tự đặc biệt | Có tập ký tự bị cấm trong tên file | Quy tắc khác, nhưng `/` và NUL bị cấm |

Không nên tự thay dấu `\` bằng `/` rồi cho rằng đã chuyển đổi hoàn chỉnh. Drive letter, UNC, case sensitivity, URI encoding và base directory vẫn cần được xử lý.

### 6.1. Chữ hoa/thường

Trên Windows, `OrderService.java` và `orderservice.java` thường được xem là cùng tên file trên filesystem mặc định. Trên Linux, chúng có thể là hai tên khác nhau.

Một lỗi có thể không xuất hiện trên máy developer Windows nhưng xảy ra trong container Linux nếu import trong Java hoặc cấu hình build sai chữ hoa/thường. Nên giữ tên file và package nhất quán với source control, đồng thời chạy kiểm tra trên môi trường Linux nếu pipeline triển khai ở Linux.

### 6.2. Drive letter và UNC path

Đường dẫn `D:\agent\_work\42\s` không có ý nghĩa trong Linux container trừ khi thư mục đó được mount và ánh xạ. Tương tự, `/workspace/shop` không phải đường dẫn trên host Windows.

Với UNC path như `\\buildshare\repo`, cần xác minh runner identity có quyền truy cập share và container runtime có hỗ trợ mount nguồn đó. Không nên dựa vào một network drive được map trong phiên đăng nhập người dùng nếu service runner không nhìn thấy drive mapping đó.

## 7. Workspace của CI runner có thể thay đổi giữa các lần chạy

CI runner thường tạo workspace riêng theo job, agent hoặc pipeline run. Ví dụ:

~~~text
D:\agent\_work\41\s
D:\agent\_work\42\s
D:\agent\_work\43\s
~~~

Cùng một repository nhưng root thay đổi giữa các lần chạy. Nếu report lưu absolute path của run trước và được dùng lại qua cache, scanner của run mới có thể không tìm thấy source.

Cách tổ chức phù hợp:

- Mỗi job xác định root bằng biến môi trường hoặc API CI provider.
- Tạo report trong workspace hiện tại.
- Gắn report với run ID và commit SHA.
- Không tái sử dụng report có absolute path từ workspace cũ nếu chưa remap và xác minh.
- Truyền source root rõ ràng cho scanner.
- Lưu artifact theo run thay vì một path dùng chung bị ghi đè.

Không hardcode đường dẫn như `D:\agent\_work\1\s` trong script. Dùng biến workspace của CI provider hoặc xác định root từ vị trí repository đã checkout.

## 8. Đường dẫn trong container là một namespace riêng

Container có filesystem namespace riêng. Host path chỉ xuất hiện bên trong container khi được bind mount hoặc gắn volume.

Ví dụ, host checkout ở:

~~~text
D:\agent\_work\42\s
~~~

Container được khởi chạy với mount:

~~~text
D:\agent\_work\42\s  ->  /workspace/shop
~~~

Bên trong container, build tool thấy `/workspace/shop`, không thấy `D:\agent\_work\42\s`.

Nếu scanner chạy trong một container khác, nó cần được mount cùng source snapshot vào một path mà scanner có thể đọc. Việc hai container cùng dùng chuỗi `/workspace/shop` không tự động chứng minh chúng nhìn cùng dữ liệu; cần kiểm tra mount source và commit.

### 8.1. Giữ mount path nhất quán khi có thể

Một lựa chọn dễ vận hành là mount repository vào cùng container path cho build và scanner:

~~~text
Host checkout
  D:\agent\_work\42\s
       |
       +---- build container: /workspace/shop
       |
       +---- scanner container: /workspace/shop
~~~

Cách này giúp report chứa `/workspace/shop/...` có thể được scanner nhận diện nếu scanner đọc cùng mount và report format dùng path đó.

Nếu build và scanner cần chạy ở các container khác nhau, hãy kiểm tra cả source mount và report mount. Không chỉ mount report XML; scanner còn cần đọc source files và đôi khi bytecode/class files.

### 8.2. Container image không tự mang source của host vào

Một image có thư mục `/workspace/shop` không có nghĩa source đã tồn tại ở đó. Cần COPY source vào image hoặc bind mount workspace. Với CI, bind mount thường phù hợp khi cần scanner đọc đúng checkout hiện tại; COPY vào image phù hợp với build image độc lập nhưng cần bảo đảm scanner nhận đúng image/artifact đã tạo.

## 9. Khi build, test và scan chạy ở các container khác nhau

Một pipeline có thể chia thành:

1. Container build compile Java và chạy test.
2. Container test tạo JUnit XML và coverage report.
3. Container scanner đọc source, bytecode và report.
4. Máy chủ phân tích xử lý kết quả.

Các container có thể có working directory khác nhau. Cần thống nhất một trong hai chiến lược:

### Chiến lược A: Cùng mount path

Mount cùng source snapshot vào cùng một absolute path bên trong các container liên quan. Report tạo từ `/workspace/shop` và scanner cũng đọc source ở `/workspace/shop`.

Ưu điểm là ít cần path remapping. Nhược điểm là cần điều phối volume và quyền truy cập phù hợp.

### Chiến lược B: Ánh xạ từ root tạo report sang root scanner

Nếu hai môi trường dùng path khác nhau, xác định mapping rõ ràng:

~~~text
Build source root:
  /workspace/shop

Scanner source root:
  /scan/src

Logical file:
  order/src/main/java/OrderService.java

Mapped scanner path:
  /scan/src/order/src/main/java/OrderService.java
~~~

Chỉ remap các trường thực sự chứa filesystem path theo schema report. Không thay mọi chuỗi trong XML/JSON vì một chuỗi có thể là package name, class name, URI hoặc metadata không phải path.

### 9.1. Không để report tách rời source snapshot

Dù path đã được remap, scanner vẫn phải đọc đúng nội dung source mà test đã chạy. Hãy kiểm tra commit SHA hoặc artifact digest ở cả bước build và scan. Path mapping giải quyết vị trí file, không giải quyết khác biệt nội dung file.

## 10. Đường dẫn trong coverage report

Coverage report có thể biểu diễn source theo những cách khác nhau tùy công cụ và định dạng.

Ví dụ, một định dạng có thể lưu filename tương đối:

~~~xml
<coverage>
  <sources>
    <source>/workspace/shop</source>
  </sources>
  <packages>
    <package name="com/example/order">
      <classes>
        <class filename="order/src/main/java/com/example/order/OrderService.java">
          <!-- line coverage data -->
        </class>
      </classes>
    </package>
  </packages>
</coverage>
~~~

Định dạng khác có thể lưu package và source file tách biệt, hoặc chỉ lưu tên file tương đối với source root. JaCoCo XML thường mô tả package/class/sourcefile theo cấu trúc của report; cách scanner ánh xạ về source phụ thuộc integration và base directory được cấu hình.

Vì vậy, cần đọc schema của report thực tế và tài liệu scanner. Không giả định mọi coverage XML đều có trường `filename` hoặc trường `source`.

### 10.1. Kiểm tra nguồn và file path trong report

Trước khi upload, kiểm tra:

- Report được tạo ở commit nào.
- Source root nào được ghi trong report.
- Các file được nhắc tới có tồn tại trong workspace scanner không.
- Module/package có bị thiếu không.
- Report có đường dẫn tuyệt đối từ runner/container cũ không.
- XML có parse được và đúng định dạng mà scanner hỗ trợ không.

Nếu report không có path tuyệt đối, scanner vẫn có thể cần source root hoặc module base directory để resolve tên package/sourcefile.

### 10.2. Không nhầm đường dẫn report với đường dẫn source

Có hai loại path độc lập:

- Đường dẫn tới chính report, ví dụ `build/reports/jacoco/test/jacocoTestReport.xml`.
- Đường dẫn tới source được mô tả bên trong report, ví dụ `order/src/main/java/.../OrderService.java`.

Scanner có thể đọc được report file nhưng không map được source bên trong. Vì thế, lỗi “coverage report found” chưa chứng minh coverage đã được import đúng.

## 11. Maven và Gradle: giữ base directory nhất quán

Maven và Gradle quản lý module base directory và output directory riêng.

### 11.1. Maven

Maven module có thể có thuộc tính project.basedir và output trong `target`. Khi scanner chạy ở root hoặc module con, cần xác định report path tương đối với project nào.

Ví dụ cấu trúc:

~~~text
repo/
  pom.xml
  order/
    pom.xml
    src/main/java/
    target/
      classes/
      site/jacoco/jacoco.xml
  payment/
    pom.xml
    src/main/java/
    target/
      classes/
      site/jacoco/jacoco.xml
~~~

Nếu scanner chạy ở root, cấu hình phải chỉ rõ report của các module hoặc report aggregate theo khả năng công cụ. Nếu scanner chạy trong module `order`, path `target/site/jacoco/jacoco.xml` có nghĩa tương đối với module đó.

Không nên copy report vào root rồi bỏ metadata module nếu việc đó làm mất khả năng ánh xạ source.

### 11.2. Gradle

Gradle project/subproject có project directory và build directory riêng. Một subproject có thể tạo report ở `module/build/reports/...`; root aggregate task có thể tạo report ở root `build/reports/...`.

Khi scanner chạy trong container hoặc workspace khác, cần truyền đúng report location và source root. Xác nhận task report đã chạy trong cùng build và không dùng output từ subproject hoặc build run cũ.

### 11.3. Scanner chạy ngoài build tool

Một số integration chạy scanner trong Maven/Gradle lifecycle để nhận metadata module và classpath. Nếu tách scanner thành job độc lập, cần truyền đầy đủ metadata mà plugin trước đó tự thu thập, chẳng hạn module directories, bytecode locations, test scope và coverage report paths.

Chỉ copy source folder sang job scanner có thể chưa đủ để phân tích Java chính xác nếu scanner cần bytecode hoặc build metadata.

## 12. Ví dụ cấu hình source root cho scanner

Tên property phụ thuộc scanner. Với các công cụ có cấu hình project base directory, source roots, binary directories và coverage report paths, hãy đặt các giá trị theo workspace thật của job đang chạy.

Ví dụ minh họa cho một scanner có các thuộc tính tương tự:

~~~properties
projectBaseDir=/workspace/shop
sources=common/src/main/java,order/src/main/java,payment/src/main/java
tests=common/src/test/java,order/src/test/java,payment/src/test/java
javaBinaries=common/target/classes,order/target/classes,payment/target/classes
coverageReportPaths=order/target/site/jacoco/jacoco.xml,payment/target/site/jacoco/jacoco.xml
~~~

Đây là ví dụ khái niệm, không phải tên property chung cho mọi scanner. Nếu dùng SonarScanner, hãy đối chiếu đúng tên property và phiên bản scanner/plugin đang dùng, ví dụ project base directory, source/test scope, Java binaries và JaCoCo XML report paths.

Đừng copy nguyên đường dẫn từ máy cá nhân vào pipeline. Dùng relative path dưới base directory hoặc biến môi trường của runner để tạo cấu hình theo workspace hiện tại.

## 13. Chuẩn hóa đường dẫn một cách an toàn

Path normalization là bước chuyển đường dẫn về dạng nhất quán theo quy tắc của môi trường đích. Nó cần được thực hiện bằng thư viện filesystem, không nên dùng replace chuỗi đơn giản.

Một quy trình khái niệm:

1. Xác định path field theo schema report.
2. Xác định source root của môi trường tạo report.
3. Resolve path tương đối theo đúng base directory.
4. Chuẩn hóa separator và các segment `.`/`..` theo quy tắc filesystem.
5. Xác nhận file nằm trong repository root được phép.
6. Tính relative path từ build root.
7. Resolve relative path dưới scanner root.
8. Xác nhận file đích tồn tại và thuộc đúng commit.
9. Ghi nhận mapping hoặc lỗi nếu không thể resolve.

Pseudo-code:

~~~text
build_file = resolve(build_root, report_source_path)
assert is_within(build_file, build_root)

logical_path = relative_to(build_file, build_root)
scanner_file = resolve(scanner_root, logical_path)

assert is_within(scanner_file, scanner_root)
assert exists(scanner_file)
~~~

Tên hàm là minh họa. Dùng API path chuẩn của ngôn ngữ đang triển khai.

### 13.1. Kiểm tra path không thoát khỏi root

Một report không tin cậy có thể chứa `../../outside/file`. Không được resolve path rồi đọc bất kỳ file nào bên ngoài workspace. Sau khi normalize, kiểm tra path vẫn nằm bên trong root được phép.

Cần xử lý cả symlink: một path nhìn có vẻ nằm trong root có thể trỏ ra ngoài qua symlink. Với dữ liệu đến từ PR chưa tin cậy, không nên dùng report path để đọc file tùy ý trên runner.

### 13.2. Không đổi case một cách mù quáng

Không nên tự lowercase toàn bộ path để “chuẩn hóa”. Trên Linux, chữ hoa/thường có thể là một phần tên file thật. Chỉ áp dụng quy tắc case-insensitive khi filesystem đích và công cụ thực sự dùng quy tắc đó.

### 13.3. Không thay thế mọi separator trong mọi chuỗi

Trong XML/JSON, ký tự `/` hoặc `\` có thể nằm trong regex, package, URL hoặc chuỗi thông thường. Chỉ thay đổi trường được định nghĩa là path và dùng parser phù hợp.

## 14. Xử lý symlink, junction và workspace mapping

Symlink có thể được dùng để tạo đường dẫn ngắn, chia sẻ source hoặc mount dependency. Tuy nhiên, scanner và build tool có thể xử lý symlink khác nhau.

Cần xác minh:

- Scanner có theo symlink khi quét source không?
- Symlink được resolve thành real path hay giữ logical path?
- Source có xuất hiện hai lần qua hai đường dẫn không?
- Container mount có giữ symlink target hợp lệ không?
- Symlink có trỏ ra ngoài repository không?
- Windows junction có được container runtime ánh xạ như mong đợi không?

Nếu cùng một file xuất hiện qua nhiều path, có thể gây duplicate analysis hoặc finding mapping không ổn định. Chọn một quy ước source root và tránh đưa cả đường dẫn symlink lẫn đường dẫn thật vào scope nếu công cụ không hỗ trợ deduplicate.

## 15. Đường dẫn trong dự án nhiều mô-đun

Với Maven reactor hoặc Gradle multi-project, mỗi module có thể có base directory riêng. Một report tổng hợp có thể chứa file của nhiều module.

Ví dụ:

~~~text
repo/
  common/src/main/java/...
  order/src/main/java/...
  payment/src/main/java/...
~~~

Nếu scanner dùng `repo` làm root, logical path nên giữ tiền tố module:

- `common/src/main/java/...`
- `order/src/main/java/...`
- `payment/src/main/java/...`

Nếu mỗi module được phân tích như một project riêng, base directory có thể là thư mục module và path tương đối bắt đầu từ `src/main/java/...`.

Không trộn hai mô hình. Một report được tạo với root module nhưng được scanner resolve như root repository có thể dẫn tới path sai hoặc source không tìm thấy.

### 15.1. Module report và aggregate report

Với aggregate coverage, kiểm tra report đang dùng root nào. Nếu mỗi module có report riêng, cấu hình scanner cần ánh xạ đúng module base directory cho từng report. Nếu có report aggregate, xác nhận nó chứa source references phù hợp với project base directory của scanner.

Không suy luận rằng report aggregate luôn tự biết workspace của scanner. Cần kiểm tra nội dung XML và kết quả import.

## 16. Bảo toàn cấu trúc khi chuyển artifact giữa job

Khi build/test và scan chạy ở hai job khác nhau, report thường được upload rồi download qua artifact store. Cần giữ cấu trúc thư mục có ý nghĩa.

Ví dụ artifact:

~~~text
analysis-input/
  manifest.yml
  reports/
    order/jacoco.xml
    payment/jacoco.xml
    tests/order-junit.xml
  classes/
    order/...
    payment/...
~~~

Manifest có thể ghi:

~~~yaml
source:
  commit: 8f2c123...
  logical_root: .
build:
  os: linux
  source_root: /workspace/shop
  toolchain: jdk-21
scanner:
  expected_source_root: /scan/src
reports:
  coverage:
    - reports/order/jacoco.xml
    - reports/payment/jacoco.xml
~~~

Đây là cấu trúc tham khảo. Artifact cần chứa đúng report, bytecode hoặc metadata mà scanner yêu cầu. Không nhất thiết phải upload toàn bộ source nếu scanner job checkout lại đúng commit; nhưng phải bảo đảm source checkout và report cùng commit.

### 16.1. Không dùng đường dẫn tạm thời làm hợp đồng artifact

Không nên phụ thuộc vào `C:\Users\runner\AppData\Local\Temp\...` hoặc `/tmp/job-123/...` sau khi job kết thúc. Hãy dùng artifact-relative path hoặc metadata có thể resolve trong job tiêu thụ.

Khi tải artifact, kiểm tra file thực sự tồn tại và có kích thước hợp lý trước khi chạy scanner. Một đường dẫn report được cấu hình đúng nhưng artifact không được tải xuống vẫn dẫn tới lỗi.

## 17. Hỗ trợ chạy local và CI bằng cùng một cấu hình logic

Developer cần có khả năng chạy kiểm tra local để điều tra lỗi. Tuy nhiên, đường dẫn local khác runner là điều bình thường.

Nên tổ chức script để nhận root từ tham số hoặc biến môi trường, thay vì hardcode:

~~~text
REPOSITORY_ROOT=<được xác định tại runtime>
REPORT_DIR=<đường dẫn report dưới workspace>
SCANNER_SOURCE_ROOT=<source root scanner nhìn thấy>
~~~

Script có thể xác định repository root từ vị trí build file hoặc gọi API của build tool, sau đó resolve report path tương đối. Local và CI dùng cùng logic nhưng cung cấp root khác nhau.

Ví dụ:

~~~text
Local:
  REPOSITORY_ROOT = C:\Users\dev\work\shop

CI:
  REPOSITORY_ROOT = D:\agent\_work\42\s

Container:
  REPOSITORY_ROOT = /workspace/shop
~~~

Không yêu cầu developer tạo một thư mục cố định giống CI trên máy cá nhân. Điều cần giống nhau là logical repository structure, commit và cấu hình phân tích.

## 18. Chẩn đoán lỗi ánh xạ đường dẫn

Khi scanner không tìm thấy source hoặc không nhập được coverage, hãy kiểm tra theo thứ tự:

1. **Xác nhận report:** report có tồn tại, parse được và đúng định dạng không?
2. **Xác nhận source snapshot:** report và scanner có cùng commit SHA không?
3. **Xác nhận source root:** root nào được dùng khi tạo report và khi scan?
4. **Xác nhận path semantics:** path là absolute, relative hay URI?
5. **Resolve path:** khi áp dụng base directory, file đích có tồn tại không?
6. **Kiểm tra case và separator:** tên file có đúng chữ hoa/thường không?
7. **Kiểm tra container mount:** scanner có nhìn thấy cùng source volume không?
8. **Kiểm tra module root:** report có thuộc module khác không?
9. **Kiểm tra symlink/permissions:** file có nằm ngoài root hoặc không đọc được không?
10. **Kiểm tra cache/artifact:** report có đến từ run cũ không?

Ghi log các root và relative path đã resolve, nhưng tránh ghi thông tin nhạy cảm của máy cá nhân nếu log được chia sẻ rộng. Với log công khai, có thể dùng logical path thay cho full username hoặc home directory.

## 19. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Scanner báo file không tồn tại | Absolute path thuộc môi trường khác | Remap từ build root sang scanner root |
| Coverage report được tìm thấy nhưng coverage bằng 0 hoặc thiếu | Source path bên trong report không map được | Kiểm tra XML source references và base directory |
| Chỉ một số module có coverage | Module base directory hoặc report path sai | Kiểm tra từng module và aggregate input |
| Local chạy được, CI Linux thất bại | Case sensitivity hoặc separator | Kiểm tra tên file/import và path |
| Container scan không thấy source | Source chưa được mount vào container | Bind mount đúng workspace/commit |
| Report trỏ tới `/tmp` đã bị xóa | Report được tạo ở workspace tạm | Lưu artifact và chuyển report-relative path |
| Path có dấu cách bị tách thành nhiều argument | Thiếu quote trong script | Dùng argument array hoặc quote theo shell |
| Path Unicode lỗi | Encoding hoặc URI escaping không đúng | Dùng UTF-8 và thư viện URI/path |
| File xuất hiện hai lần | Symlink và real path cùng nằm trong scope | Chuẩn hóa root và loại trùng theo cấu hình |
| Report cũ map được nhưng source hiện tại khác | Cache hoặc artifact sai commit | Gắn run ID/SHA và tạo report mới |
| Scanner đọc report nhưng không đọc bytecode | Chỉ chuyển XML, thiếu class output | Chuyển đúng binary/classes hoặc build metadata |
| Windows runner không truy cập UNC | Service identity không có quyền share | Kiểm tra identity và quyền filesystem |

## 20. Bảo mật khi xử lý path từ report

Đường dẫn trong report có thể đến từ mã do contributor kiểm soát hoặc từ tool chạy trên dữ liệu không tin cậy. Không nên coi mọi path là an toàn.

Các nguyên tắc:

- Chỉ đọc file trong source root hoặc artifact directory được phép.
- Sau khi normalize, kiểm tra path không thoát khỏi root.
- Xử lý symlink để tránh truy cập ngoài workspace.
- Không dùng path report để xóa hoặc ghi file tùy ý.
- Không chạy shell command bằng cách nối path chưa kiểm tra.
- Quote/escape path theo đúng shell hoặc dùng API truyền argument array.
- Hạn chế log full absolute path chứa username hoặc tên máy.
- Xác minh artifact đến từ pipeline run đáng tin cậy.

Nếu report chứa đường dẫn tuyệt đối của máy build nội bộ, có thể tiết lộ tên user, host, thư mục dự án hoặc cấu trúc hạ tầng. Khi không cần thiết, lưu logical path trong báo cáo chia sẻ và giữ full path trong log có quyền truy cập phù hợp.

## 21. Ví dụ hoàn chỉnh: build trên Windows, scan trong Linux container

Giả sử CI checkout repository tại:

~~~text
D:\agent\_work\42\s
~~~

Build/test chạy trên Windows và tạo report. Scanner chạy trong Linux container với source mount tại:

~~~text
/scan/src
~~~

Một quy trình an toàn:

1. Build job xác nhận commit SHA là `8f2c123...`.
2. Test tạo coverage report và lưu artifact cùng commit SHA.
3. Report source path được xác định theo schema, ví dụ absolute path dưới `D:\agent\_work\42\s` hoặc relative path dưới repository root.
4. Artifact job lưu report và manifest, không chỉ lưu file XML riêng lẻ.
5. Scanner job checkout đúng SHA `8f2c123...` vào `/scan/src`.
6. Scanner job tải report và resolve các path theo mapping đã cấu hình.
7. Mỗi logical path được tính tương đối với build root, ví dụ `order/src/main/java/...`.
8. Path được resolve dưới `/scan/src` và kiểm tra file tồn tại.
9. Scanner nhập coverage và source; log xác nhận module/file được map.
10. Analysis result được gắn với commit SHA và pipeline run.

Mapping minh họa:

~~~text
D:\agent\_work\42\s\order\src\main\java\...
                 |
                 | relative to build root
                 v
order/src/main/java/...
                 |
                 | resolve under scanner root
                 v
/scan/src/order/src/main/java/...
~~~

Nếu report format không cho phép remap trực tiếp, hãy dùng tính năng source root/path mapping của scanner hoặc tạo report phù hợp theo tài liệu tool. Không sửa XML bằng thay thế chuỗi chung nếu chưa hiểu schema và encoding.

## 22. Checklist thiết kế đường dẫn portable

### Source và workspace

- [ ] Mỗi job xác định repository root tại runtime.
- [ ] Report và scanner dùng cùng commit SHA.
- [ ] Module base directory được ghi rõ.
- [ ] Không hardcode workspace path của máy cá nhân hoặc runner.
- [ ] Logical path tương đối với root được ưu tiên khi định dạng hỗ trợ.

### Container và artifact

- [ ] Source được mount/copy vào scanner container đúng cách.
- [ ] Build và scanner có source snapshot giống nhau.
- [ ] Report và source đều có mặt trong job tiêu thụ.
- [ ] Artifact giữ cấu trúc thư mục và metadata cần thiết.
- [ ] Không phụ thuộc thư mục tạm của job đã kết thúc.

### Path mapping

- [ ] Biết report dùng absolute path, relative path hay URI.
- [ ] Mapping có build root và scanner root rõ ràng.
- [ ] Chỉ remap trường được định nghĩa là filesystem path.
- [ ] Path sau normalize nằm trong root được phép.
- [ ] Case, symlink, separator, space và Unicode được kiểm tra.
- [ ] Report không lấy từ commit hoặc workspace cũ.

### Scanner và báo cáo

- [ ] Scanner nhận đúng source roots và module roots.
- [ ] Java binaries/class files được cung cấp nếu cần.
- [ ] Coverage XML đúng định dạng và được parse.
- [ ] Có thể drill down từ measure đến source file.
- [ ] Log ghi logical path và nguyên nhân mapping failure.
- [ ] Absolute path nhạy cảm không bị phát tán không cần thiết.

## 23. Nguyên tắc vận hành lâu dài

Đường dẫn vật lý thay đổi theo máy, runner và container; cấu trúc logic của repository mới là điểm nối ổn định giữa các môi trường. Hãy xác định repository root, module base directory và commit snapshot cho từng job. Khi report được tạo ở môi trường khác scanner, cần có mapping rõ ràng hoặc dùng chung mount path.

Dùng thư viện filesystem để resolve và normalize, kiểm tra path nằm trong root được phép, bảo toàn metadata khi chuyển artifact và xác minh scanner thực sự đọc được source. Với multi-module, giữ module prefix hoặc project boundary nhất quán. Khi lỗi xảy ra, so sánh report path, source root, scanner root, commit và mount trước khi thay đổi cấu hình.

## 24. Kết luận

Khác biệt đường dẫn giữa runner, container và máy cá nhân là vấn đề về namespace và base directory. Một đường dẫn tuyệt đối chỉ có ý nghĩa trong môi trường đã tạo ra nó; đường dẫn tương đối chỉ có ý nghĩa khi biết root dùng để resolve. Report coverage và scanner cần thống nhất cách nhận diện source, module và commit để kết quả không bị thiếu hoặc gắn nhầm file.

Khi dùng logical path làm mốc, xác định source root rõ ràng, giữ source snapshot nhất quán, quản lý container mount và artifact có metadata, đồng thời normalize path bằng API an toàn, continuous inspection có thể chạy ổn định trên nhiều môi trường mà vẫn truy xuất đúng bằng chứng cho từng file và từng commit.
