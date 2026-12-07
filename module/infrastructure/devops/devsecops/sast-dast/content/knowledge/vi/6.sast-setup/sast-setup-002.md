# Chọn chế độ phân tích cần build hoặc không cần build

Khi đưa **Static Application Security Testing (SAST)** vào dự án, một trong những quyết định đầu tiên là: **công cụ có thể phân tích mã nguồn ngay sau khi checkout, hay cần chạy quá trình build để thu thập đầy đủ ngữ cảnh?** Chọn sai chế độ có thể làm pipeline chậm, quét thiếu nhánh mã thực sự được triển khai, hoặc tạo ra kết quả trông hợp lệ nhưng độ bao phủ thấp.

Trong chương **Thiết lập SAST** của module **DEVSECOPS_SAST_DAST**, bài học này hướng dẫn chọn chế độ phân tích phù hợp cho mã nguồn và ứng dụng, đặc biệt khi dùng **Semgrep** và **CodeQL**. Sau khi thiết lập, kết quả SAST cần được đọc và xác minh, xử lý cảnh báo sai, rồi kết hợp với DAST (chẳng hạn OWASP ZAP) trong CI/CD để kiểm chứng hành vi thực tế khi ứng dụng chạy.

**Mục tiêu:** Bạn có thể phân biệt *buildless/source-only* với *build-aware/build-required*, xác định yêu cầu theo ngôn ngữ và công cụ, thực hiện một lượt quét thử ở từng chế độ, kiểm tra độ bao phủ, và thiết kế pipeline phản ánh đúng rủi ro của hệ thống.

> **Lưu ý thuật ngữ:** “Không cần build” nghĩa là **bộ phân tích không yêu cầu thực thi bước build ứng dụng để thu thập dữ liệu phân tích**. Nó không có nghĩa là không cần checkout, dependency, cấu hình, runtime, hay bước chuẩn bị môi trường. Một pipeline vẫn có thể build để chạy unit test hoặc đóng gói dù riêng bước SAST dùng chế độ không build.

## 1. Hai chế độ phân tích khác nhau ở đâu?

### Phân tích không cần build (no-build / source-only)

Công cụ đọc những gì có sẵn trong repository: file mã nguồn, cú pháp, cấu trúc chương trình, import, cấu hình và những thông tin khác mà engine có thể suy ra mà **không cần thực hiện lệnh biên dịch dự án**. Tùy ngôn ngữ và engine, phân tích có thể dừng ở pattern matching hoặc tiến tới phân tích ngữ nghĩa và luồng dữ liệu.

Ví dụ, một rule Semgrep có thể phát hiện mẫu nối chuỗi từ input HTTP vào lời gọi truy vấn SQL bằng cách phân tích mã nguồn. Để tìm vị trí đáng ngờ này, Semgrep thường không cần chạy `npm run build`, Maven hay Gradle. Tuy vậy, rule phải hiểu cú pháp ngôn ngữ, mô hình framework và đường đi dữ liệu; không phải mẫu nối chuỗi nào cũng là lỗ hổng thật.

**Điểm mạnh:** dễ khởi chạy trên máy lập trình viên và pull request, phản hồi nhanh, chi phí phụ thuộc môi trường build thấp. **Giới hạn:** các thông tin phát sinh khi biên dịch như macro, biến thể target, mã được generate, type/classpath hoặc một số liên kết thư viện có thể thiếu, tùy ngôn ngữ và công cụ.

### Phân tích có quan sát build (build-aware / build-required)

Bộ phân tích thu thập mã nguồn trong ngữ cảnh của quá trình build: lệnh compiler, include path, macro/preprocessor, dependency, project graph, source được generate hoặc thông tin kiểu dữ liệu. Một số công cụ dùng quá trình này để tạo cơ sở dữ liệu phân tích, ví dụ cơ sở dữ liệu CodeQL.

**Điểm mạnh:** có khả năng phản ánh cấu hình biên dịch thực tế hơn, nhất là trong dự án biên dịch nhiều target hay dùng code generation. **Giới hạn:** phụ thuộc build thành công, toolchain/SDK, cấu hình môi trường và thời gian xử lý; có thể chỉ quan sát những target đã được build.

Không được hiểu rằng “có build” luôn tìm được nhiều lỗi hơn: chất lượng rule/query, mô hình thư viện, đường dữ liệu và mức độ bao phủ của build vẫn quyết định kết quả. Một build chỉ biên dịch module A không bảo đảm quét được module B.

| Tiêu chí | Không cần build | Có quan sát build |
|---|---|---|
| Đầu vào chính | Source/repository và ngữ cảnh engine tự suy ra | Source kết hợp các thao tác, tham số và ngữ cảnh build |
| Phụ thuộc compiler/SDK | Thường thấp hơn | Thường cao hơn |
| Thời gian phản hồi | Thường phù hợp quét nhanh ở PR | Có thể tốn thời gian chuẩn bị và biên dịch |
| Macro, conditional compilation | Có thể nhìn thấy văn bản nhưng khó phản ánh nhánh build thực | Có thể phản ánh macro/target mà compiler đã xử lý |
| Generated sources | Chỉ thấy nếu file đã có hoặc được sinh trước | Có thể thấy mã sinh ra trong quá trình build được ghi nhận |
| Dependency, kiểu dữ liệu, framework | Tùy khả năng suy luận của engine | Có thêm dữ kiện từ build, nhưng không bảo đảm mô hình hoàn chỉnh |
| Khả năng lặp lại | Cần cố định rule, tool, phạm vi source | Cần cố định cả rule, toolchain, dependency và lệnh build |
| Rủi ro bỏ sót | Code chưa có trong source tree, điều kiện build, luồng engine không hỗ trợ | Target/build configuration chưa được chạy, phần source ngoài build graph |
| Dấu hiệu thành công | Quét đủ file mục tiêu, không lỗi parser/rule | Build/extraction thành công, database đủ source và query chạy được |

## 2. Không phải mọi “build” đều có cùng ý nghĩa

Trong thực tế có ít nhất ba việc khác nhau dễ bị gọi chung là “build”:

1. **Cài dependency/phục hồi package:** `npm ci`, `pip install`, `dotnet restore`, tải Gradle dependencies. Công việc này chưa nhất thiết biên dịch mã nguồn.
2. **Biên dịch hoặc dựng artifact:** `mvn package`, `./gradlew classes`, `dotnet build`, `cmake --build build`, transpile TypeScript hoặc compile native code.
3. **Trích xuất cho SAST:** bộ phân tích đọc source độc lập, hoặc quan sát quá trình build để xác định những file, cấu hình và biểu diễn chương trình cần phân tích.

Vì vậy, các câu sau có thể **đồng thời đúng**:

- CI chạy `npm ci` và kiểm thử chức năng; Semgrep vẫn phân tích **không yêu cầu build**.
- Dự án Java có thể build để tạo artifact; một cấu hình CodeQL được hỗ trợ vẫn có thể chọn chế độ **không build** để tạo database từ source.
- Ứng dụng C/C++ build thành công, nhưng CodeQL chỉ được chạy trên target test nên chưa quan sát target production cần đánh giá.
- Một lượt scan chạy thành công ở chế độ không build có thể vẫn **thiếu file sinh tự động** hoặc các nhánh mã tùy cấu hình.

**Nguyên tắc:** chế độ phân tích cần được đánh giá dựa trên **lượng mã và ngữ cảnh được công cụ thực sự quan sát**, không chỉ dựa trên sự hiện diện của một lệnh `build` trong CI.

## 3. Chọn chế độ theo ngôn ngữ, engine và loại lỗ hổng

Khả năng hỗ trợ thay đổi theo **phiên bản công cụ, ngôn ngữ và loại phân tích**. Bảng sau đưa ra định hướng ban đầu để thử nghiệm, không phải danh sách bảo đảm mọi cấu hình đều hỗ trợ.

| Dự án | Lựa chọn khởi đầu | Khi nên xem xét phân tích gắn với build | Điều cần xác minh |
|---|---|---|---|
| JavaScript/TypeScript web, Node.js | Source-only cho SAST nhanh bằng rule phù hợp; có thể dùng CodeQL theo chế độ công cụ hỗ trợ | TypeScript/bundling sinh mã, route hoặc mã server đặc biệt mà scan source chưa thấy | Đã quét đúng `src`, generated code cần thiết, framework và API routes chưa? |
| Python | Source-only thường là điểm khởi đầu hợp lý | Mã được generate, plugin, import động hoặc cấu hình đóng gói làm khác hành vi | Import và luồng runtime có nằm ngoài phạm vi suy luận không? |
| Java/Kotlin | Semgrep source-only; CodeQL dùng chế độ được hỗ trợ: không build, tự build hoặc build thủ công tùy bối cảnh | Annotation processor, generated class, cấu hình Gradle/Maven phức tạp, nhiều source set | Database/query có đủ module, mã Kotlin/Java, classpath và generated sources không? |
| C#/.NET | Quét source sớm; cân nhắc CodeQL với chế độ hỗ trợ theo phiên bản | Multi-project solution, source generator, conditional symbols, target framework khác nhau | Đúng solution, target framework và điều kiện biên dịch không? |
| C/C++ | Ưu tiên phương án cung cấp ngữ cảnh build thực tế cho phân tích chuyên sâu | Macro, header, template, include path, toolchain và nhiều compile target ảnh hưởng mạnh | Build command, cấu hình `-D`, header và target cần bảo vệ đã được ghi nhận chưa? |
| Go và ngôn ngữ biên dịch khác | Bắt đầu từ khả năng của analyzer phiên bản đang dùng | Build tags, generated files, module resolution hoặc mô hình thư viện phức tạp | Phần mã được đóng gói/triển khai có trùng phạm vi phân tích không? |

**Với Semgrep:** quy trình thông dụng là phân tích source với bộ rule; không cần build dự án cho việc so khớp mẫu cơ bản. Một số khả năng phân tích sâu hoặc liên file phụ thuộc engine/gói và ngôn ngữ đang sử dụng. Không coi một lượt `semgrep scan` là bằng chứng mọi luồng dữ liệu liên file đã được phân tích.

**Với CodeQL:** công cụ xây dựng **database** cho từng ngôn ngữ, sau đó chạy query. Tùy ngôn ngữ/phiên bản, bước tạo database có thể hỗ trợ các chế độ như `none` (không build), `autobuild` (công cụ tự chọn lệnh) hoặc `manual` (người dùng cung cấp lệnh). Không nên áp đặt một chế độ cho mọi ngôn ngữ. Trước khi cấu hình CI, đối chiếu bảng hỗ trợ của đúng phiên bản CodeQL CLI hoặc CodeQL Action và chạy thử trên repository thực tế.

**Với OWASP ZAP:** đây là DAST, cần ứng dụng/API đang chạy để quan sát request/response. Việc SAST có hoặc không cần build **không loại bỏ** bước triển khai môi trường kiểm thử DAST.

## 4. Cây quyết định cho dự án thực tế

```mermaid
flowchart TD
    A[Chọn repository và mục tiêu phát hiện] --> B{Analyzer có hỗ trợ ngôn ngữ?}
    B -->|Không| X[Chọn công cụ hoặc kỹ thuật bổ sung]
    B -->|Có| C{Có yêu cầu build/extraction bắt buộc?}
    C -->|Có| D[Thiết lập build-aware với target thực]
    C -->|Không| E{Ngữ cảnh compile hoặc code generation có trọng yếu?}
    E -->|Có| F[Thử hai chế độ nếu được hỗ trợ]
    E -->|Không| G[Khởi đầu bằng no-build]
    D --> H[Kiểm tra source coverage và query/rule]
    F --> H
    G --> H
    H --> I{Đã bao phủ mã và rủi ro mục tiêu?}
    I -->|Chưa| J[Chỉnh build, rules, scope hoặc bổ sung kiểm thử]
    J --> H
    I -->|Rồi| K[Đưa vào CI/CD và kiểm chứng định kỳ]
```

Một quy trình lựa chọn hiệu quả có thể đi theo sáu câu hỏi:

1. **Ngôn ngữ/framework và loại lỗi là gì?** Ví dụ: injection do dữ liệu chưa tin cậy, hardcoded secret, cấu hình không an toàn, use-after-free trong C++, thiếu phân quyền nghiệp vụ.
2. **Engine có hỗ trợ phân tích này ở no-build không?** Cần xác minh rule/query và phiên bản. Với rule cú pháp đơn giản, build có thể không thêm giá trị tương xứng.
3. **Build tạo thêm điều gì mà scan source chưa có?** Include path, macro, generated code, type metadata, project references, dependency models?
4. **Dự án có thể build tin cậy trong CI không?** Toolchain, private registry, network, bản quyền SDK, các service phụ trợ, khả năng tái lập và thời gian chạy?
5. **Mức rủi ro của mã nào khiến tăng chi phí phân tích là hợp lý?** Thư viện xử lý quyền, dữ liệu thanh toán, mã native, các thay đổi chạm source/sink nhạy cảm thường xứng đáng quét sâu.
6. **Đo độ bao phủ như thế nào?** Số file hợp lệ được phân tích, module/target build, số file bị bỏ qua, cảnh báo parser/extractor, kết quả query và những ca lỗ hổng đã biết trong bộ kiểm thử.

Không có một chế độ thắng trong mọi trường hợp. Cấu hình tối ưu thường là **quét nhanh không build trên mỗi PR** và **quét sâu có ngữ cảnh build** ở thời điểm phù hợp, nếu ngôn ngữ/công cụ hỗ trợ và có lợi ích kiểm chứng được.

## 5. Ví dụ: vì sao build configuration làm thay đổi phạm vi C/C++

Xét ví dụ đơn giản sau:

```cpp
#include <cstdlib>
#include <string>

void processImport(const std::string& input) {
#ifdef ENABLE_LEGACY_IMPORT
    // Ví dụ nguy hiểm, chỉ để minh họa cách lựa chọn nhánh biên dịch.
    std::system(input.c_str());
#else
    // Xử lý bằng API không gọi shell.
    safeImport(input);
#endif
}
```

Với target production được biên dịch bằng `-DENABLE_LEGACY_IMPORT`, nhánh gọi `std::system` là đối tượng kiểm tra quan trọng. Nếu job tạo database SAST chỉ build target test **không bật macro**, bộ phân tích phụ thuộc nhánh compiler được quan sát có thể không có cùng biểu diễn mã với bản production. Một rule scan source không build có thể thấy lời gọi `std::system` trong văn bản, nhưng không chắc biết nhánh đó được biên dịch ở target nào.

Ngược lại, nếu build production luôn tắt macro, cảnh báo source-only về lời gọi ở nhánh legacy có thể cần đánh giá như rủi ro mã tiềm ẩn, không được tự động kết luận nhánh đang khai thác được ở runtime. Tắt macro hôm nay không bảo đảm nhánh sẽ không được bật trong release tương lai.

Các điểm cần kiểm tra khi phân tích C/C++:

- **Target:** binary/library nào thực sự được đóng gói và triển khai? Build có chạy đúng target đó không?
- **Compiler flags:** `-D`, `-I`, profile debug/release, platform architecture và feature flags có khớp bản cần kiểm tra không?
- **Header/template:** các file và biểu diễn được dùng qua include/generic expansion có được thu thập không?
- **Generated code:** file sinh trong quá trình configure/build có được đưa vào phạm vi phân tích không?
- **Đa cấu hình:** nếu sản phẩm hỗ trợ Windows và Linux với nhánh code khác nhau, một database từ Linux không tự chứng minh đã phủ Windows.

**Bài học:** cần build không chỉ để “có file thực thi”, mà để công cụ nhìn thấy **đúng chương trình được biên dịch**. Lưu lệnh build, target và các tùy chọn quan trọng cùng báo cáo SAST.

## 6. Thực hành A: quét nhanh không build với Semgrep

Giả sử repository chứa một API Node.js/Express. Bạn muốn tìm sớm mẫu SQL query ghép chuỗi, hardcoded secret hoặc cách dùng API nguy hiểm trước khi tạo pull request.

### Chuẩn bị và chạy

Trong môi trường đã cài Semgrep, đứng tại **root repository**:

```bash
# Chạy từ thư mục nguồn ứng dụng đã checkout.
semgrep scan --config auto --json --output semgrep-results.json .
```

Đây là ví dụ cho chế độ scan source thông dụng; `--config auto` có thể dùng rule được lựa chọn tự động và có yêu cầu truy cập cấu hình/rule qua mạng tùy cài đặt. Với pipeline cần tái lập và hoạt động offline, nên dùng rule/configuration đã được quản lý phiên bản và sẵn có trong repository hoặc một nguồn nội bộ được cố định.

Điều cần thu thập sau lượt quét:

1. **Bộ rule thực tế:** config nào được dùng, các rule phù hợp ngôn ngữ nào đã chạy, phiên bản Semgrep/engine?
2. **Tập file:** đường dẫn được scan, file bị bỏ qua bởi ignore, file không hỗ trợ cú pháp hoặc lỗi parser.
3. **Kết quả:** rule ID, đường dẫn, dòng mã, severity, metadata CWE nếu có, thông điệp và evidence.
4. **Chỉ số hoàn tất:** command có kết thúc bình thường, report JSON tồn tại/đọc được, có lỗi scan hay không.

**Một lượt Semgrep chạy xong với 0 finding không có nghĩa 0 lỗ hổng.** Có thể rule không bao phủ framework, file bị ignore, lỗi nằm trong logic nghiệp vụ, hoặc yêu cầu truy vết vượt quá khả năng phân tích hiện dùng.

### Ví dụ đối chiếu một phát hiện

```javascript
// Ví dụ CÓ NGUY CƠ SQL injection, chỉ dùng trong bài học.
app.get('/search', async (req, res) => {
  const keyword = req.query.q;
  const sql = "SELECT id, name FROM products WHERE name = '" + keyword + "'";
  const rows = await db.query(sql);
  res.json(rows);
});
```

Rule có thể cảnh báo về dữ liệu `req.query.q` được nối vào câu SQL. Người triage phải xác minh:

- `req.query.q` có thể do client điều khiển hay đã bị giới hạn bởi cơ chế tin cậy?
- Thư viện `db.query` có thực thi trực tiếp chuỗi SQL đó không?
- Có bước tham số hóa/sanitization nào thực sự thay đổi cách SQL được diễn giải không?
- Endpoint, middleware và config runtime có khiến đường đi này truy cập được không?

Cách sửa cần ưu tiên **parameter binding** theo API của driver/ORM, thay vì cố escape chuỗi bằng tay:

```javascript
app.get('/search', async (req, res) => {
  const keyword = req.query.q;
  const rows = await db.query(
    'SELECT id, name FROM products WHERE name = ?',
    [keyword]
  );
  res.json(rows);
});
```

Cú pháp `?` chỉ minh họa, tùy driver có thể dùng dạng khác. Sau sửa, chạy lại Semgrep và kiểm thử ứng dụng để xác minh hành vi. DAST với ZAP có thể giúp quan sát lỗi ở endpoint đang chạy, nhưng một lần quét không ra alert không phủ định được phát hiện SAST.

### Quy tắc khi dùng trong pull request

Đừng mặc định lệnh scan JSON sẽ khiến CI thất bại khi có finding: **mã thoát phụ thuộc tùy chọn, chế độ và lỗi thực thi**. Một pipeline muốn chặn thay đổi phải khai báo quality gate rõ ràng, ví dụ dùng chế độ trả mã lỗi khi có phát hiện hoặc một bước đánh giá report theo mức nghiêm trọng, độ tin cậy và baseline.

Không nên bật mọi rule rồi chặn mọi cảnh báo ngay lập tức nếu repository có nhiều finding cũ chưa được triage. Cách vận hành khả thi là ưu tiên **lỗi mới** có mức độ nghiêm trọng cao, giữ tồn đọng có người phụ trách, và không gắn nhãn false positive khi chưa có bằng chứng.

## 7. Thực hành B: phân tích có build với CodeQL

Với Java/Kotlin dùng Gradle, giả sử nhóm muốn theo dõi luồng dữ liệu qua nhiều lớp và source được sinh trong quá trình build. Có thể chọn xây database CodeQL bằng một **lệnh build thủ công** đã kiểm chứng. Dưới đây là minh họa trên runner Linux/Bash đã cài CodeQL CLI, JDK, Gradle wrapper và dependency phù hợp.

```bash
# Tại root repository; build sẽ được CodeQL quan sát.
codeql database create codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command='./gradlew --no-daemon clean classes'

# Phân tích database bằng query pack đã sẵn sàng trong môi trường.
codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

**Điểm quan trọng:** lệnh `--command` chạy **bên trong bước trích xuất của CodeQL**. Không nên chỉ chạy Gradle trước rồi tạo database rỗng với kỳ vọng CodeQL tự đọc lại mọi hoạt động compiler đã kết thúc. Nếu cần chạy test hoặc package, bảo đảm lệnh được CodeQL quan sát thực sự biên dịch các module/source mà báo cáo cần bao phủ.

Các chi tiết như bộ query, tên pack, chế độ manual hay cú pháp của CLI/Action cần khớp phiên bản đã cài. Ví dụ dùng pack `codeql/java-queries` khi pack đó hiện diện; nếu môi trường chưa cài pack hoặc build cần cấu hình riêng, phải hoàn tất setup trước khi mong đợi báo cáo SARIF. Mã thoát thành công của lệnh phân tích chỉ chứng minh quá trình chạy hoàn tất, **không chứng minh mọi file đều được thu thập**.

### Khi CodeQL có lựa chọn không build

Với **ngôn ngữ và phiên bản CodeQL hỗ trợ**, chế độ `none` có thể tạo database từ source mà không chạy command biên dịch. Ví dụ minh họa ý tưởng sử dụng CLI:

```bash
# Chỉ sử dụng khi cặp CodeQL version + language thực sự hỗ trợ none.
codeql database create codeql-db-nobuild \
  --language=java-kotlin \
  --source-root=. \
  --build-mode=none
```

Trước khi áp dụng, chạy `codeql database create --help` và kiểm tra tài liệu hỗ trợ ngôn ngữ của **phiên bản đang dùng**. Nếu CLI trả lỗi chế độ không được hỗ trợ thì phải chọn một phương án hợp lệ, không bỏ qua bước tạo database hay coi đó là báo cáo âm tính.

Để quyết định giữa `none` và `manual` trong một dự án cụ thể, chạy thử **cùng commit, cùng bộ query**, ghi số file/source set được thu thập, lỗi extraction, thời gian, số finding và những finding đã được xác minh. Một database lớn hơn cũng không tự đồng nghĩa tốt hơn: cần đối chiếu với source/target quan trọng và các trường hợp test chuẩn.

### Kiểm tra chất lượng database trước khi tin kết quả

Các dấu hiệu cần theo dõi:

- **Build/extraction thành công:** log không có exception hoặc thông báo module bị skip ngoài dự kiến.
- **Đúng source root:** thư mục làm việc, branch và commit khớp bản cần quét.
- **Đủ module:** ứng dụng web, thư viện chung, mã backend nhạy cảm và mã sinh cần thiết có mặt theo phạm vi đề ra.
- **Đúng build profile:** classpath, SDK/JDK, Gradle/Maven task, generated code và biến môi trường được ghi lại.
- **Query chạy hoàn tất:** report SARIF có thể đọc, không có lỗi pack/query; những finding cần xác minh được map về file và code flow.

Nếu build thất bại do thiếu secret hay private dependency, job phải báo **scan không hoàn tất**. Không được đổi trạng thái thành “không có lỗ hổng” chỉ vì chưa có finding.

## 8. Chọn giữa no-build, autobuild và manual build

Khi công cụ hỗ trợ nhiều chế độ, có thể áp dụng tiêu chí:

| Chế độ | Phù hợp khi | Rủi ro vận hành | Cách xác minh |
|---|---|---|---|
| `none` / source-only | Cần feedback PR nhanh; ngôn ngữ/công cụ hỗ trợ; code đủ trong source | Thiếu ngữ cảnh compile hoặc mã được generate; sai coverage kỳ vọng | Đếm file được phân tích, so source quan trọng, kiểm tra rule/query |
| `autobuild` | Repository theo cấu trúc phổ biến, lệnh build mặc định có thể tự suy ra | Chọn nhầm module/target, fail do thiếu SDK, không dùng profile production | Xem command thực tế đã chạy và module đã extract |
| `manual` | Monorepo, multi-module, target/profile riêng, generated code, native build | Cấu hình lâu hơn, dependency nhiều, chậm hoặc thiếu quyền | Cố định build command, so target/profile với artifact sản xuất và log extraction |

**Không đồng nhất no-build với “ít chính xác” trong mọi tình huống.** Với rule quét string hardcode trong source, chạy build có thể không mang lại dữ liệu hữu ích; với C/C++ phụ thuộc macro, build context có thể là điều kiện then chốt. Giá trị thực tế phải được đánh giá theo **rủi ro cụ thể và khả năng của engine**.

### Khi nào nên chạy cả hai?

Với hệ thống có mã động và mã native, hoặc pipeline có cả quét PR và quét trước release, có thể giữ hai lớp:

- **Quét nhanh:** Semgrep source-only, chạy tại PR trên tập code thay đổi hoặc toàn repository tùy chính sách; phản hồi dễ hiểu để sửa sớm.
- **Quét sâu:** CodeQL hoặc công cụ chuyên dụng dùng database/build context khi cần; chạy trên commit/artifact chuẩn bị release hoặc theo lịch, có thời gian và môi trường phù hợp.

Cả hai có thể phát hiện cùng một nguyên nhân gốc. Cần **deduplicate theo bằng chứng** chứ không theo mỗi CWE; lưu đường đi mã và rule/query gốc để không mất thông tin. Chỉ số tổng số cảnh báo từ hai công cụ không thể hiện trực tiếp mức độ an toàn.

## 9. Thiết kế CI/CD để kết quả đáng tin cậy

Ví dụ chuỗi xử lý:

```mermaid
flowchart LR
    A[Developer tạo PR] --> B[No-build SAST: rule nhanh]
    B --> C[Review findings và baseline]
    C --> D[Build + unit tests]
    D --> E[Build-aware SAST nếu cần]
    E --> F[Đối chiếu coverage và báo cáo]
    F --> G[Deploy staging]
    G --> H[DAST: ZAP + kiểm thử nghiệp vụ]
    H --> I{Đạt quality gate?}
    I -->|Không| J[Sửa, triage hoặc điều chỉnh phạm vi]
    J --> B
    I -->|Có| K[Promote theo quy trình]
```

Một pipeline thực tế nên tách rõ **trạng thái của scan** và **trạng thái phát hiện**:

| Trạng thái | Diễn giải | Xử lý |
|---|---|---|
| `SCAN_SUCCEEDED_NO_FINDINGS` | Analyzer chạy đủ phạm vi cấu hình; chưa có finding | Không suy diễn hệ thống an toàn tuyệt đối; lưu coverage và tiếp tục các lớp test khác |
| `SCAN_SUCCEEDED_WITH_FINDINGS` | Analyzer hoàn tất, có finding | Triage theo mức rủi ro; áp dụng quality gate đã thống nhất |
| `SCAN_PARTIAL` | Chỉ một phần module/target/file được kiểm tra | Ghi rõ phần thiếu; sửa coverage hoặc chấp nhận có điều kiện theo quy trình |
| `SCAN_FAILED` | Build, database, query, rule hoặc môi trường gây lỗi | Fail bước scan/quality gate theo chính sách; không tính là 0 finding |
| `NOT_APPLICABLE` | Công cụ không hỗ trợ ngôn ngữ/phân tích mục tiêu | Dùng công cụ khác hoặc biện pháp kiểm thử bổ sung |

Đây là **phân loại vận hành gợi ý**, không phải mã trạng thái mặc định của Semgrep hay CodeQL.

Một khung lệnh minh họa ở hai job độc lập (có thể cấu hình trong GitHub Actions, GitLab CI hoặc Jenkins):

```bash
# JOB 1: PR / fast feedback
semgrep scan --config auto --json --output semgrep-results.json .

# JOB 2: trên commit cần phát hành, sau khi chuẩn bị JDK/Gradle
codeql database create codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command='./gradlew --no-daemon clean classes'

codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

Trong production pipeline, nên **cố định phiên bản** công cụ, rule, query pack và dependency; dùng cache có khóa đủ phân biệt phiên bản; giới hạn quyền ghi và truy cập secret cho runner. Build code từ pull request không tin cậy có thể thực thi script của repository, vì vậy dùng runner cách ly, token tối thiểu, không đưa production secrets vào môi trường quét.

Báo cáo SARIF/JSON có thể chứa đoạn code, đường dẫn nội bộ hoặc dữ liệu có tính nhạy cảm. Giới hạn quyền xem, đặt thời hạn lưu và tránh ghi token vào log. Các ngoại lệ/false positive cần có bằng chứng, chủ sở hữu và hạn xem xét lại.

### So sánh trước/sau khi đổi chế độ

Để đánh giá liệu chuyển `none` sang `manual` có ích hay không, đừng chỉ so “5 finding” với “15 finding”. Ghi cùng một tập dữ liệu:

| Thuộc tính cần ghi | Lý do |
|---|---|
| Commit SHA, branch, source root | Cùng phiên bản mã mới so sánh được |
| Ngôn ngữ, tool/engine version, rule/query version | Tránh chênh lệch do rule hoặc engine đổi |
| Build command/profile/target, SDK | Giải thích khác biệt do ngữ cảnh compile |
| File/module quan trọng được phân tích | Đánh giá coverage thực tế |
| Lỗi parser, extractor, query | Phân biệt quét đủ với quét một phần |
| Finding đã xác minh / false positive / needs verification | Đánh giá chất lượng phát hiện, không chỉ đếm số |
| Runtime, độ ổn định, chi phí runner | Quyết định tần suất có thể duy trì |

Nếu build-aware tốn nhiều chi phí nhưng không tăng coverage hoặc độ chính xác trên rủi ro mục tiêu, có thể giảm tần suất hoặc giữ source-only cho một phần repo. Nếu no-build bỏ sót mã sinh ra hoặc nhánh release, cần khắc phục bằng đúng build configuration, thay vì tăng số rule một cách ngẫu nhiên.

## 10. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Semgrep chạy xong nhưng không có kết quả | Rule không phù hợp, thư mục sai, file bị ignore, dữ liệu không đi vào mẫu rule | Xem config, file list, parser messages; thử rule trên fixture có lỗi đã biết |
| CodeQL không tạo được database | Thiếu toolchain, dependency, command sai, ngôn ngữ/chế độ không hỗ trợ | Kiểm tra log, SDK và lệnh build; xác nhận khả năng hỗ trợ theo phiên bản |
| CodeQL tạo database nhưng ít file | Chỉ build một module, sai source root, target không bao phủ, code generated chưa sinh | Đối chiếu module/target, mở rộng build command và kiểm tra extracted files |
| Quét có nhiều false positive | Mã bị disabled bởi macro/feature flag, sanitization không được model, rule quá rộng | Review runtime/build profile, thêm model/tuning đúng phạm vi và triage có bằng chứng |
| Quét source-only không thấy lỗi đã biết | File không có trong checkout, bỏ qua generated code, engine/query không phủ luồng dữ liệu | Kiểm tra scan scope, chạy build-aware nếu phù hợp, viết regression test |
| CI báo xanh dù scanner gặp lỗi | Pipeline nuốt exit code, bỏ qua log hoặc đặt `continue-on-error` thiếu kiểm soát | Tách lỗi công cụ khỏi finding; kiểm tra report, exit code và trạng thái coverage |
| Kết quả PR khác kết quả nightly | Rule/engine khác phiên bản, build profile khác, dependency cập nhật, phạm vi quét khác | Gắn mọi báo cáo với commit, rule/engine version và build fingerprint |
| Pipeline quá chậm | Full build nhiều target, trùng bước compile, phân tích sâu ở mọi PR | Phân tầng quét nhanh và quét sâu; dùng cache an toàn, chạy sâu theo lịch/phát hành |

Nếu kết quả SAST đã xác minh nhưng DAST không tái hiện được, kiểm tra endpoint, role, input, cấu hình và khả năng tiếp cận của DAST. Không đánh dấu false positive chỉ vì công cụ thứ hai im lặng; ngược lại, DAST phát hiện lỗi cấu hình/authorization runtime không tự chứng minh SAST đã thiếu rule trong source.

## 11. Bài thực hành: chọn chế độ cho hai repository giả định

**Tình huống A — API Node.js:** nguồn chứa Express controller, không có generated route, build chỉ bundling client. Nhóm cần feedback trong vài phút cho mỗi PR về mẫu injection và API nguy hiểm.

- **Đề xuất ban đầu:** quét Semgrep source-only với rule phù hợp JavaScript; lưu JSON, xác nhận các controller được scan.
- **Kiểm chứng:** tạo fixture có mẫu dữ liệu từ `req.query` đến SQL sink, đọc code flow thủ công và kiểm tra rule có tìm đúng. Nếu sử dụng phân tích sâu CodeQL, chọn chế độ được hỗ trợ cho JavaScript và so coverage; không tự thêm build vì dự án có script `npm run build`.
- **Giới hạn:** quyền theo đối tượng BOLA/IDOR cần ma trận role/owner và test API đa tài khoản; không phụ thuộc riêng vào pattern SAST.

**Tình huống B — Dịch vụ Java/Kotlin nhiều module:** backend dùng Gradle, annotation processor, mã sinh từ schema, các module `web`, `core`, `payments`; pipeline có cả build test và build release.

- **Đề xuất ban đầu:** Semgrep source-only ở PR để phản hồi sớm. Thử CodeQL `none` nếu phiên bản/ngôn ngữ hỗ trợ, sau đó so với CodeQL `manual` quan sát build đủ các module liên quan.
- **Kiểm chứng:** so source/module coverage, code generated, log Gradle, query errors và những finding đã xác minh. Nếu `manual` đem lại ngữ cảnh cần thiết, đưa nó vào job quét sâu và bảo đảm command dùng đúng profile của artifact phát hành.
- **Giới hạn:** quét sâu thành công vẫn cần DAST trên staging và kiểm thử logic/ủy quyền theo nghiệp vụ để đánh giá hành vi thực.

### Phiếu quyết định nên điền trước khi cấu hình CI

| Mục | Tình huống A | Tình huống B |
|---|---|---|
| Mục tiêu rủi ro | Injection, API usage | Injection đa lớp, generated code, authorization |
| Ngôn ngữ và công cụ | JavaScript + Semgrep | Java/Kotlin + Semgrep, CodeQL |
| Chế độ khởi đầu | No-build | No-build nhanh; so sánh CodeQL no-build/manual |
| Bằng chứng cần thu | File đã scan, rule phù hợp | Modules/source sets, logs, database coverage |
| Quyết định bổ sung | DAST và test API quyền | Build-aware nếu tăng coverage thực, DAST và test nghiệp vụ |
| Chỉ số sau triển khai | Finding mới đã xác minh, lỗi parser, thời gian chạy | Coverage module, extraction lỗi, findings đã xác minh, thời gian build |

### Câu hỏi tự kiểm tra

1. **Repository có `pom.xml` nghĩa là SAST bắt buộc phải chạy Maven?** Không. Điều đó chỉ cho biết dự án dùng Maven; analyzer và loại phân tích mới quyết định có cần build hay không.
2. **CodeQL tạo database thành công nhưng chỉ build module API, chưa build thư viện payments. Có thể tuyên bố quét toàn hệ thống?** Không. Cần kiểm tra và bổ sung phạm vi build/extraction, hoặc nêu rõ phần chưa quét.
3. **Semgrep báo lỗi ở nhánh macro C++ chưa bật trên production. Có thể xóa cảnh báo ngay?** Không tự động. Cần xác minh cấu hình build hiện hành, nguy cơ từ các biến thể khác và chính sách đối với mã nguy hiểm chưa chạy.
4. **Quét không build luôn nhanh và chính xác hơn có build?** Không. Tốc độ và độ chính xác phụ thuộc ngôn ngữ, engine, codebase, rule/query và coverage.
5. **SAST không thấy vấn đề, ZAP trên staging tìm được route rò rỉ dữ liệu theo tenant. Chọn chế độ build để giải quyết là đủ?** Không. Cần sửa authorization, thêm test theo ma trận quyền; sau đó cân nhắc rule SAST phù hợp để ngăn tái phát.
6. **Pipeline có 0 finding nhưng CodeQL build thất bại. Kết quả có đạt?** Không. Đây là scan thất bại, không phải scan sạch.

## 12. Checklist trước khi chốt cấu hình

- [ ] Xác nhận analyzer hỗ trợ ngôn ngữ, phiên bản, engine và **chế độ build/no-build** dự định sử dụng.
- [ ] Xác định risk mục tiêu và nơi chứa mã quan trọng: module, target, source set, generated files.
- [ ] Chạy thử trên cùng commit và lưu danh sách file/module được quét, lỗi phân tích, rule/query version.
- [ ] Nếu dùng build-aware, ghi lại lệnh build, SDK/toolchain, dependency, target, macro và profile.
- [ ] Với no-build, kiểm tra các giới hạn liên file, kiểu dữ liệu, mã sinh tự động và file bị ignore.
- [ ] Coi lỗi build/extraction hoặc coverage thiếu là trạng thái **không hoàn tất**, không phải 0 finding.
- [ ] Tách quét nhanh PR và quét sâu theo mức rủi ro; áp dụng quality gate dựa trên finding đã được triage và chính sách có thể giải trình.
- [ ] Giữ bước DAST trên ứng dụng chạy và kiểm thử phân quyền/logic nghiệp vụ phù hợp; báo cáo phải có dấu vết commit/artifact.
- [ ] Cố định và rà soát định kỳ phiên bản công cụ, rule và query; kiểm chứng lại chế độ khi build system thay đổi.

**Kết luận:** Chọn SAST **cần build hay không cần build** là một quyết định về **ngữ cảnh và độ bao phủ phân tích**. Với nhiều quy tắc rà quét mã nguồn, Semgrep source-only đem lại phản hồi nhanh; với các chương trình phụ thuộc mạnh vào quá trình biên dịch hoặc khi phân tích chuyên sâu cần thêm ngữ cảnh, CodeQL/build-aware có thể phù hợp hơn nếu phiên bản hỗ trợ. Quyết định đúng là quyết định được kiểm chứng bằng file/module đã quét, build profile, lỗi phân tích và những phát hiện đã xác minh — rồi được duy trì nhất quán trong CI/CD cùng DAST và các phép kiểm thử nghiệp vụ.
