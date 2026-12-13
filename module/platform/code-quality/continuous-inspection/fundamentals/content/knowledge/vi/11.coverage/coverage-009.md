# Giới hạn do bytecode tổng hợp, debug information và mã sinh

Coverage là bằng chứng cho biết những phần nào của chương trình được thực thi trong một lần chạy kiểm thử. Tuy nhiên, với các nền tảng biên dịch mã nguồn thành bytecode hoặc dạng mã trung gian, công cụ đo có thể quan sát một cấu trúc khác với mã mà lập trình viên đọc và chỉnh sửa. Compiler có thể tạo thêm method, nhánh và lớp tổng hợp; thông tin debug có thể bị lược bỏ; mã sinh tự động có thể được đóng gói cùng ứng dụng. Những yếu tố này ảnh hưởng tới việc ánh xạ kết quả coverage về source, cách tính mẫu số và cách diễn giải các chỉ số.

Vì vậy, một báo cáo coverage thấp hoặc có nhiều dòng không được bao phủ chưa chắc có nghĩa là test bỏ sót đúng số dòng mã nghiệp vụ tương ứng. Ngược lại, một tỷ lệ cao cũng không bảo đảm các hành vi quan trọng đã được xác minh. Muốn sử dụng coverage đáng tin cậy trong continuous inspection, nhóm cần hiểu công cụ đang đo bytecode nào, thông tin debug nào được dùng, phần mã sinh nào nằm trong phạm vi và cách report được ghép với source của đúng revision.

## 1. Từ mã nguồn đến bytecode và báo cáo coverage

Trong các hệ sinh thái như Java Virtual Machine (JVM), mã nguồn thường được compiler chuyển thành bytecode trước khi chạy. Runtime thực thi bytecode; coverage tool có thể instrument bytecode hoặc quan sát các điểm thực thi ở mức bytecode để ghi nhận probe. Sau đó, công cụ tổng hợp dữ liệu và cố gắng ánh xạ kết quả về lớp, method, dòng source hoặc nhánh tương ứng.

Luồng khái quát:

~~~text
Mã nguồn
   |
   v
Compiler / code generator
   |
   v
Bytecode và class files
   |
   +---- Debug metadata (tên source, số dòng, ...)
   |
   v
Coverage instrumentation / runtime probes
   |
   v
Chạy unit test và integration test
   |
   v
Execution data
   |
   v
Coverage report + source mapping
   |
   v
CI / continuous inspection
~~~

Có hai lớp cần phân biệt:

- **Thực thi bytecode:** công cụ ghi nhận instruction, method, branch hoặc probe nào đã chạy theo mô hình đo của nó.
- **Diễn giải ở mức source:** công cụ dùng metadata và thông tin project để gắn dữ liệu thực thi với file, dòng, method hoặc nhánh mà lập trình viên có thể đọc.

Một chương trình có thể chạy được dù thiếu một phần debug information. Nhưng khi thiếu metadata cần thiết cho source mapping, báo cáo có thể không hiển thị đúng dòng, không thể gắn coverage vào file nguồn hoặc chỉ cung cấp một phần thông tin. Khả năng và biểu hiện cụ thể phụ thuộc ngôn ngữ, compiler, runtime và coverage tool.

Không phải mọi công cụ coverage đều đo bytecode. Một số công cụ instrument source hoặc AST trước khi biên dịch. Nội dung bài này tập trung vào trường hợp công cụ đo trên bytecode hoặc mã trung gian và phải ánh xạ kết quả trở lại source.

## 2. Bytecode không luôn tương ứng một-một với dòng source

Một dòng source có thể sinh ra nhiều instruction bytecode. Ngược lại, compiler có thể gộp, biến đổi hoặc tạo thêm instruction không có một dòng source độc lập. Vì vậy:

- Một dòng source có thể được đánh dấu covered khi một phần instruction của nó đã chạy, tùy định nghĩa coverage của công cụ.
- Một dòng source có thể tương ứng với nhiều nhánh bytecode hoặc nhiều đường thực thi.
- Compiler có thể tạo method tổng hợp để hỗ trợ lambda, generic bridge, truy cập nội bộ hoặc cấu trúc ngôn ngữ.
- Bytecode có thể chứa kiểm tra null, chuyển đổi kiểu, state machine hoặc lệnh hỗ trợ runtime mà người viết không thấy trực tiếp trong source.

Do đó, không nên giả định số instruction, số method hay số branch trong bytecode bằng số câu lệnh hoặc nhánh mà lập trình viên nhìn thấy trong IDE. Cần xem định nghĩa metric của coverage tool và loại báo cáo đang dùng.

### Ví dụ đơn giản

~~~java
if (account != null && account.isActive()) {
    process(account);
}
~~~

Compiler có thể tạo nhiều lệnh nhảy có điều kiện để thực hiện short-circuit. Với điều kiện kết hợp bằng AND, vế thứ hai chỉ được đánh giá khi vế thứ nhất đúng. Vì vậy, một ca kiểm thử có thể chạy dòng điều kiện nhưng chưa kiểm tra tất cả kết quả nhánh. Line coverage và branch coverage trả lời hai câu hỏi khác nhau.

Line coverage có thể cho biết dòng điều kiện đã được thực thi; branch coverage cho biết các nhánh mà công cụ nhận diện đã được đi qua. Cách công cụ ánh xạ branch bytecode về biểu thức source phụ thuộc compiler và coverage engine.

## 3. Debug information và giới hạn ánh xạ về source

Debug information là metadata được compiler đưa vào artifact để hỗ trợ debug, stack trace, profiling hoặc các công cụ phân tích. Trong bytecode JVM, các metadata thường liên quan tới source mapping gồm:

- **SourceFile:** tên tệp nguồn gắn với class, nếu compiler ghi metadata này.
- **LineNumberTable:** ánh xạ một số vị trí bytecode tới số dòng source.
- **LocalVariableTable:** thông tin về biến cục bộ, tên và phạm vi sống nếu được phát sinh.
- **Generic signature và các metadata khác:** hỗ trợ công cụ hiểu thêm kiểu và cấu trúc, tùy trường hợp.

Không phải mọi phép đo coverage đều cần tất cả các loại metadata này. Với line coverage, thông tin tên source và ánh xạ số dòng thường đặc biệt quan trọng. Local variable metadata có thể hữu ích cho debugger hoặc một số phân tích khác nhưng không phải lúc nào cũng cần để tính line coverage. Cần kiểm tra yêu cầu cụ thể của công cụ.

### 3.1. Khi thiếu thông tin dòng

Nếu bytecode không chứa line mapping cần thiết, coverage engine có thể vẫn nhận diện class hoặc method nhưng không gắn execution data vào các dòng source như mong đợi. Tùy tool, biểu hiện có thể là:

- File nguồn không xuất hiện trong báo cáo.
- Class được nhận diện nhưng dòng coverage không có hoặc không xác định.
- Report có dữ liệu thực thi nhưng không thể hiển thị màu covered/uncovered trong source view.
- Một số metrics ở mức class/method vẫn có, trong khi line coverage không đầy đủ.
- Scanner không ghép được report với source path hoặc báo warning về class/source mapping.

Thiếu line mapping không có nghĩa mọi test đều không chạy. Đó có thể là giới hạn quan sát hoặc ánh xạ. Cần phân biệt “không được thực thi”, “không có dữ liệu coverage” và “đã chạy nhưng không thể ánh xạ về source”.

### 3.2. Compiler flags và cấu hình build

Compiler thường có tùy chọn kiểm soát debug metadata. Với Java compiler, tùy chọn như **-g** có thể yêu cầu ghi debug information; các toolchain khác có tùy chọn tương ứng. Tên flag, mặc định và loại metadata được ghi phụ thuộc compiler và cấu hình build.

Ví dụ khái niệm:

~~~text
Compile source
  + bật metadata cần thiết cho source/line mapping
  + tạo class files cho revision hiện tại
  + giữ lại artifact được dùng để chạy test và phân tích
~~~

Không nên sao chép một flag chung cho mọi ngôn ngữ hoặc mọi build system. Hãy xem tài liệu compiler, cấu hình Maven/Gradle hoặc build tool tương ứng và xác minh nội dung class files sau khi build.

### 3.3. Khác biệt giữa debug và release artifact

Một số pipeline tạo artifact debug có đầy đủ metadata và artifact release đã lược bỏ một phần metadata để giảm kích thước hoặc hạn chế thông tin triển khai. Nếu test chạy trên một artifact nhưng scanner phân tích artifact khác, source mapping có thể không khớp.

Đối với coverage trong CI, cần thống nhất artifact nào được instrument và chạy test, đồng thời bảo đảm scanner nhận class files và source files tương ứng. Nếu release artifact được tối ưu hoặc obfuscate, không nên dùng nó thay thế một cách tùy tiện cho artifact coverage đã được tạo từ build khác.

## 4. Bytecode tổng hợp do compiler tạo ra

Compiler có thể tạo thêm cấu trúc để triển khai tính năng của ngôn ngữ. Những thành phần này thường được gọi là synthetic hoặc compiler-generated. Chúng có thể xuất hiện trong class files và ảnh hưởng tới số method, instruction hoặc branch mà coverage tool nhìn thấy.

Một số ví dụ:

| Cấu trúc tổng hợp | Vì sao compiler tạo ra | Tác động có thể thấy trong coverage |
| --- | --- | --- |
| Bridge method | Hỗ trợ overriding và generic type erasure trong JVM. | Thêm method bytecode không được viết trực tiếp trong source. |
| Lambda implementation method | Triển khai biểu thức lambda hoặc method reference. | Có thể xuất hiện method hoặc nhánh riêng tùy compiler và engine. |
| Synthetic accessor | Hỗ trợ truy cập thành viên theo quy tắc của ngôn ngữ/runtime. | Tạo method phụ không có dòng source tương ứng rõ ràng. |
| Default argument/helper method | Hỗ trợ tham số mặc định hoặc cơ chế gọi của ngôn ngữ. | Thêm method phục vụ runtime hoặc call site. |
| Coroutine/state machine | Biến hàm bất đồng bộ thành trạng thái có thể tiếp tục sau suspension. | Tạo nhánh và trạng thái thực thi ngoài cấu trúc source ban đầu. |
| Switch mapping/helper | Hỗ trợ một số dạng switch hoặc enum mapping. | Tạo lớp hoặc cấu trúc phụ trợ. |
| Constructor và initialization code | Thực hiện khởi tạo trường, block khởi tạo hoặc logic do compiler chèn. | Coverage có thể gắn nhiều instruction vào một dòng hoặc method khởi tạo. |

Các ví dụ trên phụ thuộc ngôn ngữ và compiler. Không phải mọi compiler đều tạo cùng cấu trúc, và coverage tool có thể lọc hoặc ánh xạ chúng theo cách riêng.

### 4.1. Vì sao synthetic code làm số liệu khó đọc?

Nếu engine tính một số method hoặc instruction tổng hợp vào mẫu số, số lượng phần tử cần thực thi có thể lớn hơn điều mà nhóm dự đoán từ source. Nếu các method đó không được kích hoạt trong test hoặc không ánh xạ về source, tỷ lệ có thể giảm hoặc report xuất hiện các mục khó hiểu.

Ngược lại, engine có thể tự nhận diện và loại một số synthetic constructs khỏi metrics hiển thị. Vì vậy, hai coverage tool hoặc hai phiên bản engine có thể cho ra tỷ lệ khác nhau trên cùng class files.

Khi thấy method không có dòng source rõ ràng hoặc một class tổng hợp xuất hiện trong report, hãy kiểm tra:

1. Class/method đó được compiler hay generator tạo ra hay do nhóm viết?
2. Tool có đánh dấu synthetic/generated metadata không?
3. Tool có bộ lọc hoặc quy tắc loại thành phần đó không?
4. Method đó có thực hiện hành vi sản phẩm cần kiểm thử không?
5. Có thể ánh xạ nó về source hoặc test phù hợp không?

Không nên loại mọi method tổng hợp một cách tự động. Một số cấu trúc được sinh ra có thể thực hiện logic ảnh hưởng tới hành vi sản phẩm; cách loại trừ cần dựa trên hiểu biết về compiler và tool.

## 5. Mã sinh tự động và mã được biến đổi

Ngoài bytecode do compiler tạo từ source viết tay, dự án có thể chứa mã được sinh từ schema, model hoặc định nghĩa API. Mã sinh có thể xuất hiện dưới dạng source code trước khi biên dịch hoặc bytecode/class files được tạo trong build.

Ví dụ mã sinh tự động:

- Protobuf hoặc gRPC stub được sinh từ file schema.
- Client/server API được sinh từ OpenAPI.
- ORM entity hoặc metamodel được sinh từ cấu hình database.
- Parser, serializer hoặc binding code được tạo bởi annotation processor.
- Proxy, mock hoặc adapter được tạo khi build/test.
- Class được tạo động bởi framework hoặc runtime.

### 5.1. Phân biệt generated source và generated bytecode

**Generated source** là tệp mã nguồn được tạo trước bước compile. Nó có thể nằm trong thư mục build output, thư mục generated hoặc được commit vào repository. Nếu scanner nhận diện nó là source, các dòng trong đó có thể tham gia coverage, duplication và issue metrics.

**Generated bytecode** là class hoặc mã trung gian được tạo trực tiếp trong build/runtime mà không có source tương ứng được quản lý như tệp thông thường. Source mapping có thể không tồn tại hoặc chỉ trỏ tới một template, schema hay tệp generator.

Hai trường hợp cần cách xử lý khác nhau. Với generated source, nhóm có thể quyết định phân tích hoặc loại khỏi một số metrics, đồng thời kiểm tra schema và generator. Với generated bytecode không có source mapping, cần xác định liệu nó có thuộc artifact sản phẩm và có cách kiểm tra hành vi thay thế hay không.

### 5.2. Nên đưa mã sinh vào coverage không?

Không có câu trả lời chung cho mọi dự án. Hãy xem ai chịu trách nhiệm bảo trì mã, mã có chứa logic nghiệp vụ không, generator có được kiểm thử không và tool có thể đo chính xác không.

| Tình huống | Cách xem xét |
| --- | --- |
| Mã sinh thuần dữ liệu hoặc boilerplate, generator đáng tin cậy | Có thể loại khỏi source-level coverage để tránh làm sai lệch đánh giá test viết tay; vẫn kiểm tra generator và schema. |
| Mã sinh có logic chuyển đổi hoặc validation quan trọng | Xem xét kiểm thử hành vi qua API công khai hoặc kiểm thử integration; cân nhắc đưa vào phạm vi nếu có thể đo ổn định. |
| Mã sinh được commit và nhóm chỉnh sửa trực tiếp | Không mặc định loại trừ; xác định trách nhiệm bảo trì và quy ước review. |
| Bytecode được tạo động hoặc proxy runtime | Dùng test hành vi và công cụ phù hợp; xác minh coverage engine có hỗ trợ instrumentation loại class này không. |
| Mã từ dependency/vendor | Thường tách khỏi coverage mã do nhóm sở hữu; đánh giá dependency bằng kiểm tra riêng. |

Nếu loại generated code khỏi coverage, hãy ghi rõ phạm vi exclusion và lý do. Không nên dùng exclusion để che các nhánh nghiệp vụ khó kiểm thử. Đối với logic được sinh, có thể kiểm thử generator bằng input/output mẫu và kiểm thử artifact sinh ra qua hành vi quan sát được.

## 6. Tác động của các bước biến đổi bytecode

Một số build pipeline không chỉ biên dịch source mà còn biến đổi bytecode sau compile. Ví dụ:

- Instrumentation để đo coverage hoặc profiling.
- Weaving cho aspect-oriented programming.
- Enhancement của ORM hoặc framework.
- Shading/relocation để đóng gói dependency.
- Obfuscation và tối ưu hóa khi tạo artifact release.
- Transform class cho tương thích runtime hoặc nền tảng.

Các bước này có thể đổi tên class, method, thêm hoặc xóa instruction, tạo class mới hoặc làm thay đổi metadata. Nếu report được tạo từ một tập class files nhưng scanner đọc tập class files khác, mapping và metrics có thể sai.

Hãy xác định thứ tự các bước trong build:

1. Compile source.
2. Tạo generated source và compile phần mã sinh nếu có.
3. Áp dụng enhancement hoặc bytecode transformation cần thiết.
4. Instrument class files theo cơ chế coverage tool.
5. Chạy test trên đúng artifact được instrument.
6. Thu thập execution data.
7. Tạo report bằng class files và source files tương ứng với lần chạy đó.

Thứ tự thực tế phụ thuộc plugin và coverage engine. Một số công cụ instrument khi class được nạp; một số công cụ offline instrument class files trước khi chạy. Hãy tuân theo tài liệu của tool và tránh tự sắp xếp lại pipeline mà không kiểm tra.

## 7. Tác động tới từng loại coverage

Bytecode tổng hợp, debug metadata và generated code có thể ảnh hưởng khác nhau tới các metric.

### 7.1. Line coverage

Line coverage cần ánh xạ vị trí bytecode tới dòng source. Nếu line metadata thiếu hoặc source path không khớp, công cụ có thể không hiển thị được dòng tương ứng. Nhiều instruction có thể cùng ánh xạ tới một dòng; một dòng có thể chứa nhiều biểu thức hoặc nhánh.

Vì vậy, line coverage không phải là tỷ lệ số dòng văn bản đã được đọc hay số dòng source có ký tự. Mẫu số thường chỉ gồm những dòng được công cụ coi là executable theo định nghĩa của nó.

### 7.2. Branch coverage

Branch coverage dựa trên các nhánh điều khiển mà engine nhận diện. Bytecode có thể chứa nhánh do compiler tạo thêm hoặc cách triển khai một biểu thức có thể khác với hình dung ở source. Một dòng điều kiện được chạy không đồng nghĩa mọi kết quả nhánh đã được kiểm tra.

Khi branch coverage thấp, hãy xem các nhánh thực tế được công cụ ghi nhận và liên hệ chúng với điều kiện nghiệp vụ. Với coroutine, lambda hoặc switch tổng hợp, cần xác định nhánh đó có tương ứng với hành vi cần test hay chỉ là chi tiết triển khai compiler.

### 7.3. Method và instruction coverage

Method coverage hoặc instruction coverage có thể phản ánh cấu trúc bytecode gần hơn source-level metrics. Chúng hữu ích trong chẩn đoán, nhưng người đọc cần hiểu method/instruction tổng hợp có được tính hay không. Một method tổng hợp được gọi không nhất thiết chứng minh test đã xác minh đúng kết quả nghiệp vụ.

### 7.4. Coverage trên mã mới

Khi quality gate đánh giá coverage của mã mới, source mapping và baseline phải chính xác. Generated source mới có thể làm tăng mẫu số; bytecode được tạo từ compiler khác có thể làm thay đổi số nhánh; thiếu line metadata có thể khiến report thiếu dữ liệu. Nếu không xác minh, gate có thể chặn hoặc cho qua pull request vì lý do không liên quan tới chất lượng test.

## 8. Cấu hình build và scanner để có dữ liệu đáng tin cậy

Một quy trình thiết lập có thể thực hiện theo các bước sau.

### Bước 1: Xác định compiler và loại artifact

Ghi lại ngôn ngữ, compiler, runtime, phiên bản, target bytecode và các bước transform. Xác định class files nào được dùng trong test và class files nào được scanner phân tích.

### Bước 2: Bật metadata cần cho source mapping

Kiểm tra compiler có phát sinh tên source và line mapping cần thiết không. Với JVM, kiểm tra metadata trong class files theo cách phù hợp với toolchain. Không giả định mọi metadata debug đều bắt buộc cho coverage; chỉ bật và giữ những loại cần thiết theo yêu cầu của compiler, debugger và coverage tool.

### Bước 3: Đồng nhất source và class files

Bảo đảm source files và bytecode thuộc cùng commit, cùng cấu hình build và đúng phiên bản dependency. Tránh ghép report từ lần build cũ với class files mới. Nếu dùng incremental build, kiểm tra output cũ có bị giữ lại và làm lẫn dữ liệu không.

### Bước 4: Xác định generated-code policy

Liệt kê thư mục generated source, class files tạo động, vendor và build output. Quyết định phần nào tham gia source analysis, coverage và duplication. Lưu exclusion rõ ràng, có chủ sở hữu và lý do.

### Bước 5: Chạy test và tạo report

Chạy test trên đúng artifact đã instrument. Lưu execution data, report và log. Nếu test thất bại hoặc report không được tạo, biểu diễn trạng thái dữ liệu là failed/missing thay vì tự coi là coverage 0%.

### Bước 6: Đọc cảnh báo mapping

Kiểm tra warning về class không khớp, source file không tìm thấy, line information thiếu, class bị bỏ qua hoặc execution data không tương thích. Không chỉ xem phần trăm cuối cùng; cần xác minh các class quan trọng đều được đưa vào report.

### Bước 7: Đưa vào CI và quality gate

Sau khi xác nhận mapping và scope ổn định, mới dùng metrics làm điều kiện bắt buộc. Lưu compiler version, scanner version, report path, source scope và baseline cùng analysis để có thể truy vết.

## 9. Ví dụ chẩn đoán một báo cáo coverage bất thường

Giả sử một dịch vụ JVM có coverage giảm từ 82% xuống 64% ngay sau khi nâng compiler và bật một plugin sinh mã. CI vẫn build và test thành công.

Nhóm không nên vội kết luận test đã suy giảm. Hãy kiểm tra:

1. **Revision:** source, class files và report có cùng commit không?
2. **Compiler:** phiên bản mới có thay đổi bytecode hoặc cách sinh synthetic method không?
3. **Debug metadata:** class files có source file và line mapping cần thiết không?
4. **Generated source:** plugin có thêm thư mục generated vào source scope không?
5. **Coverage engine:** phiên bản engine có tương thích compiler và class file version mới không?
6. **Instrumentation:** có class nào bị bỏ qua hoặc không được instrument không?
7. **Report mapping:** source root và đường dẫn file có khớp workspace scanner không?
8. **Test evidence:** test selection và số test có thay đổi không?

Giả sử điều tra cho thấy plugin thêm một lượng lớn source được sinh từ schema vào mẫu số, trong khi nhóm chưa định nghĩa cách đo phần này. Một số class cũng thiếu line mapping vì cấu hình compiler khác với build trước. Nhóm có thể:

- Quyết định rõ generated source nào cần tính coverage và kiểm thử generator ở đâu.
- Bổ sung cấu hình debug metadata phù hợp cho build dùng trong coverage.
- Làm sạch output build để loại class cũ.
- Đồng bộ class files, source files và report.
- Chạy lại test và scanner trên cùng revision.
- Đánh dấu điểm thay đổi scope/tool trong lịch sử metrics nếu hai cách đo không thể so sánh trực tiếp.

Sau khi cấu hình ổn định, nhóm mới đánh giá phần coverage còn thiếu và bổ sung test cho các nhánh nghiệp vụ quan trọng.

## 10. Phân biệt coverage thấp, dữ liệu thiếu và lỗi ánh xạ

Ba trạng thái này cần được phân biệt trong báo cáo:

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| Coverage thấp | Report hợp lệ, source mapping phù hợp, nhưng nhiều dòng/nhánh executable chưa được thực thi. | Xem phần chưa được bao phủ và bổ sung test có assertion cho hành vi quan trọng. |
| Thiếu dữ liệu | Test chưa chạy, report không được tạo, artifact không được chuyển hoặc execution data không có. | Sửa pipeline và tạo lại bằng chứng; không diễn giải thành tỷ lệ thực tế. |
| Lỗi ánh xạ | Execution data có nhưng class/source/line mapping không khớp hoặc không đủ. | Kiểm tra debug metadata, compiler output, source root và revision. |

Một báo cáo trống có thể do test không chạy, do instrumentation bị tắt, do class files không được nạp hoặc do report không đọc được. Hãy dùng log và trạng thái job để xác định nguyên nhân. Không tự chuyển tất cả các trường hợp thành 0% coverage vì như vậy sẽ làm sai dashboard và quality gate.

## 11. Những lưu ý khi loại trừ mã sinh hoặc mã tổng hợp

Exclusion có thể giúp coverage phản ánh đúng phần mã nhóm trực tiếp bảo trì, nhưng cũng có thể che khuất hành vi quan trọng. Trước khi loại trừ, hãy trả lời:

- Thành phần được sinh bởi công cụ nào và từ nguồn đầu vào nào?
- Nhóm có sửa trực tiếp mã sinh hay chỉ sửa schema/template/generator?
- Mã có chứa logic nghiệp vụ, validation hoặc kiểm soát bảo mật không?
- Có thể kiểm thử hành vi qua API hoặc thành phần bao quanh không?
- Công cụ coverage có hỗ trợ nhận diện generated/synthetic metadata không?
- Việc loại trừ ảnh hưởng tới line coverage, branch coverage hay chỉ source view?
- Có thể áp dụng exclusion hẹp theo annotation, pattern hoặc thư mục cụ thể không?

Nếu mã sinh chứa logic quan trọng, hãy kiểm thử generator và kết quả sinh. Nếu mã tổng hợp chỉ là chi tiết triển khai compiler, có thể dùng cơ chế lọc được tool hỗ trợ sau khi xác minh. Tránh loại cả package hoặc module chỉ vì một vài class tổng hợp gây nhiễu.

Mọi exclusion nên được review cùng cấu hình scanner, có lý do và được kiểm tra sau khi nâng compiler hoặc plugin. Một pattern quá rộng có thể vô tình loại cả mã viết tay.

## 12. Những lỗi thường gặp

**Cho rằng mỗi dòng source tương ứng một instruction:** compiler có thể sinh nhiều instruction hoặc biến đổi biểu thức. Hãy hiểu metric và mapping mà tool sử dụng.

**Cho rằng thiếu debug information đồng nghĩa test không chạy:** thiếu line mapping có thể làm report không gắn được với source. Hãy phân biệt execution data với source mapping.

**Bật mọi loại debug metadata mà không xem nhu cầu:** một số metadata không cần cho coverage và có thể ảnh hưởng kích thước artifact. Hãy bật đúng loại compiler/tool yêu cầu.

**Ghép report với class files của lần build khác:** kết quả có thể thiếu hoặc sai vị trí. Hãy gắn report, class files và source với cùng revision.

**Coi synthetic method luôn là mã không quan trọng:** một số method tổng hợp tham gia hành vi sản phẩm. Hãy xác định chức năng trước khi loại trừ.

**Đưa toàn bộ generated source vào mẫu số mà không có chính sách:** tỷ lệ có thể phản ánh boilerplate thay vì chất lượng test của logic nhóm viết. Hãy phân loại và ghi rõ scope.

**Loại mọi generated code để tăng coverage:** logic được sinh có thể chứa hành vi quan trọng. Kiểm thử generator và các đường gọi công khai.

**Dùng class files đã obfuscate cho source-level coverage:** tên và cấu trúc có thể không còn khớp source. Dùng artifact phù hợp cho coverage hoặc cấu hình mapping chính thức.

**Coi report thiếu là coverage bằng không:** pipeline lỗi và test không chạy khác với report hợp lệ nhưng không có dòng nào được bao phủ. Dùng trạng thái missing/invalid riêng.

**Không kiểm tra warning của scanner:** tỷ lệ tổng có thể trông hợp lệ dù nhiều class quan trọng bị bỏ qua. Đọc log và danh sách class/file được phân tích.

## 13. Checklist xác minh coverage trên bytecode

- [ ] Đã xác định coverage tool đo source, bytecode hay mã trung gian.
- [ ] Compiler, runtime và target bytecode version được ghi nhận.
- [ ] Class files và source files thuộc cùng commit và cùng cấu hình build.
- [ ] Metadata source/line mapping cần thiết được phát sinh.
- [ ] Không nhầm local-variable debug metadata với yêu cầu bắt buộc của line coverage.
- [ ] Các synthetic methods và compiler-generated constructs được hiểu theo hành vi của compiler/tool.
- [ ] Generated source, generated bytecode, vendor và build output được phân loại rõ.
- [ ] Exclusion có phạm vi hẹp, lý do và người chịu trách nhiệm.
- [ ] Bytecode transformation và instrumentation chạy theo thứ tự được tool hỗ trợ.
- [ ] Test chạy trên đúng artifact đã instrument.
- [ ] Execution data, coverage report và source mapping cùng revision.
- [ ] Warning về class/source/line mapping được kiểm tra và xử lý.
- [ ] Coverage thấp được phân biệt với missing data và mapping failure.
- [ ] Quality gate chỉ dùng report hợp lệ, đủ phạm vi và có thể truy vết.

Coverage trên nền tảng bytecode là một phép đo có giá trị khi nhóm hiểu mối quan hệ giữa source, compiler output, debug metadata và các thành phần được sinh tự động. Khi cấu hình build và scanner nhất quán, báo cáo có thể chỉ ra những phần hành vi còn thiếu kiểm thử. Khi có giới hạn ánh xạ hoặc phạm vi, nhóm cần công khai giới hạn đó và dùng test hành vi, kiểm tra generator cùng các bằng chứng khác để đánh giá chất lượng đầy đủ hơn.
