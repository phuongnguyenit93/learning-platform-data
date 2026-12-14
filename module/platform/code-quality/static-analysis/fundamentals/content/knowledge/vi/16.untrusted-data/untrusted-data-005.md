# Vai trò của mô hình thư viện trong nhận diện luồng dữ liệu

## 1. Vì sao đọc mã ứng dụng vẫn có thể bỏ sót luồng dữ liệu nguy hiểm?

Giả sử một dịch vụ Java nhận tên người dùng từ HTTP, chuẩn hóa chuỗi qua thư viện tiện ích rồi gửi tới cơ sở dữ liệu. Mã nghiệp vụ có thể chỉ có vài dòng:

```java
String name = request.getParameter("name");
String normalized = TextUtils.normalize(name);
repository.searchByName(normalized);
```

Để quyết định có nguy cơ **SQL injection** hay không, công cụ phân tích tĩnh phải trả lời nhiều câu hỏi vượt khỏi ba dòng này: `request.getParameter` có lấy dữ liệu từ nguồn không đáng tin không? `TextUtils.normalize` có giữ nguyên khả năng dữ liệu bị kiểm soát hay đã xử lý nó bằng biện pháp an toàn thích hợp? `repository.searchByName` xây một câu SQL nối chuỗi hay dùng `PreparedStatement` với tham số hóa? Nếu mã thư viện thiếu trong phạm vi phân tích, chỉ lần theo cú pháp lời gọi sẽ không đủ.

**Mô hình thư viện (library model)** là cách bộ phân tích mô tả **ngữ nghĩa cần thiết của một API** mà không bắt buộc duyệt đầy đủ thân thực thi mỗi lần. Trong phân tích dữ liệu không tin cậy (*taint analysis*), mô hình có thể cho biết API là **nguồn dữ liệu (source)**, **đích nguy hiểm (sink)**, **bước truyền taint (propagator)**, **phép xử lý an toàn (sanitizer)** hoặc **điều kiện xác thực (validator/guard)**. Một số công cụ dùng summary, rule, metadata hoặc mô hình framework để diễn đạt những điều này.

Bài học thuộc chương **Dữ liệu không tin cậy** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trọng tâm là hiểu nguyên lý phân tích tĩnh **mã nguồn và bytecode Java**, liên hệ CFG, luồng dữ liệu, diễn giải trừu tượng và phân tích liên phương thức với việc đọc cảnh báo bảo mật, nhận diện false positive và tích hợp công cụ vào IDE, build, CI.

**Mục tiêu sau bài học:** bạn có thể giải thích vai trò của từng loại mô hình thư viện, theo dấu một giá trị qua nhiều API Java, nhận ra rủi ro khi thiếu hoặc sai model, phân biệt validator với sanitizer theo **ngữ cảnh sử dụng**, và đề xuất quy trình xác minh cảnh báo thay vì tin tuyệt đối vào kết quả quét.

> Các đoạn mã sử dụng servlet, JDBC hoặc thư viện ứng dụng là **ví dụ học thuật**; khi cần chạy, hãy cung cấp dependency và môi trường tương ứng. Các rule và summary minh họa trong bài không mặc nhiên là cú pháp cấu hình của một sản phẩm cụ thể.

## 2. Trước hết phải hiểu "tainted" có nghĩa gì

Trong **taint analysis**, công cụ gắn cho dữ liệu một trạng thái mô tả **mức độ được tin cậy đối với một loại sử dụng**. Ví dụ, giá trị nhận từ biểu mẫu HTTP có thể chịu sự kiểm soát của bên ngoài; nếu nó được nối trực tiếp vào văn bản SQL rồi thực thi, mã có thể tạo ra nguy cơ injection.

Taint **không đồng nghĩa dữ liệu chắc chắn độc hại**. Một tên người dùng bình thường cũng được đánh dấu tainted nếu có thể đến từ người dùng. Ý nghĩa của taint là: "Bộ phân tích chưa có bằng chứng đủ mạnh để coi dữ liệu an toàn cho sink đang xét".

### 2.1. Source, propagation và sink

Một luồng đơn giản:

```text
HTTP request parameter                  Source: Untrusted
      |
      v
String.trim() / String.toLowerCase()     Propagator: vẫn Untrusted
      |
      v
StringBuilder.append()                   Propagator: kết quả phụ thuộc input
      |
      v
Statement.executeQuery(sql)              Sink: cú pháp SQL động
```

Khi đường source → sink **khả thi** và không có phép bảo vệ thích hợp cho sink, công cụ có thể phát cảnh báo. Nhiều analyzer còn xét **path condition**, context gọi, giá trị tham số và hiệu ứng của các lời gọi dọc đường để giảm cảnh báo sai.

### 2.2. Trạng thái trừu tượng: một mô hình tối giản

Để học, ta có thể dùng tập nhãn đơn giản:

| Nhãn | Diễn giải | Điều cần nhớ |
| --- | --- | --- |
| `Untrusted` | Dữ liệu có thể bị bên ngoài kiểm soát hoặc phụ thuộc dữ liệu như vậy. | Không phải bằng chứng đã bị khai thác. |
| `CleanFor(SQL_VALUE)` | Dữ liệu đã được xử lý bằng cơ chế phù hợp **khi dùng làm giá trị SQL**. | Không mặc nhiên an toàn cho HTML, shell, URL hoặc đường dẫn tệp. |
| `Unknown` | Không đủ thông tin về nguồn, hiệu ứng thư viện hoặc nhánh. | Cách xử lý tùy chính sách bảo thủ của analyzer. |

Trong thực tế, miền trừu tượng có thể lưu **tập taint kind**, nguồn gốc, đường lan truyền, sanitizer áp dụng, điều kiện nhánh và mức độ chắc chắn. Không nên hiểu một nhãn toàn cục `Clean` là đủ cho mọi sink. Ví dụ **HTML escaping** và **SQL parameterization** giải quyết những vấn đề ngữ cảnh hoàn toàn khác nhau.

### 2.3. Luồng dữ liệu khác luồng điều khiển

CFG cho biết chương trình **có thể đi theo những cạnh nào**; data-flow cho biết **thông tin của giá trị nào chảy đến đâu**. Hai đường có thể liên quan đến cùng một sink nhưng chỉ một đường mang dữ liệu từ source:

```java
static String chooseName(boolean useInput, String userInput) {
    return useInput ? userInput : "anonymous";
}
```

Trong phân tích path-sensitive, đường `useInput == false` trả hằng `"anonymous"`, còn đường `useInput == true` trả giá trị phụ thuộc `userInput`. Sau phép join, một phân tích đơn giản có thể đánh dấu **kết quả có thể tainted**, phù hợp với mục tiêu "có tồn tại đường mang input không đáng tin?". Muốn chứng minh một cảnh báo ở sink, còn phải xét xem **đường đó có thể cùng lúc đạt tới sink** hay không.

## 3. Một library model thực sự cung cấp những thông tin gì?

| Vai trò mô hình | API/kiểu tình huống điển hình | Thông tin analyzer cần | Rủi ro nếu thiếu hoặc sai |
| --- | --- | --- | --- |
| **Source** | Tham số HTTP, nội dung message, dữ liệu từ nguồn ngoài | Giá trị nào bắt đầu bị đánh dấu không tin cậy? | Không đánh dấu source → bỏ sót luồng nguy hiểm. |
| **Propagator** | `String.trim`, `StringBuilder.append`, `Map.put/get` | Taint đi từ đối số/trường nào sang return/heap nào? | Mất dấu taint hoặc lan truyền quá rộng. |
| **Sink** | SQL động, lệnh shell, HTML output, truy cập tệp nhạy cảm | Vị trí/tham số nào nhạy cảm với loại dữ liệu gì? | Thiếu sink → không phát hiện; sink quá rộng → báo sai. |
| **Sanitizer/neutralizer** | Tham số hóa SQL, encoding phù hợp ngữ cảnh xuất | Một **loại nguy cơ cụ thể** được vô hiệu hóa bằng cách nào? | Tin sanitizer sai → bỏ sót; không hiểu bảo vệ đúng → báo thừa. |
| **Validator/guard** | Kiểm tra allowlist, giá trị enum, ràng buộc miền | Nhánh/điều kiện nào thu hẹp tập đầu vào? | Bỏ guard hợp lệ → false positive; tin guard quá mức → false negative. |
| **Effects/summary** | Thư viện native, hàm sửa `Map`, callback, parsing | Đọc/ghi heap, alias, ngoại lệ, return, callback | Mô hình lời gọi như no-op có thể bỏ sót luồng thật. |

Tên phân loại có thể khác giữa các công cụ. Một API đôi khi vừa **truyền taint**, vừa **sinh dữ liệu mới**, hoặc là **sink cho nhiều nhóm nguy cơ**. Mô hình tốt phải cụ thể **đối số nào, kiểu dữ liệu nào, điều kiện nào và kết quả nào** thay vì gắn nhãn toàn bộ phương thức một cách mơ hồ.

### 3.1. Cùng một API có thể có vai trò khác nhau tùy mục tiêu

Ví dụ `System.getenv("CONFIG_PATH")` cung cấp dữ liệu từ **môi trường tiến trình**; với một số threat model, giá trị này có thể bị thay đổi bởi bên ngoài và cần coi là tainted. Với môi trường triển khai được kiểm soát chặt, một analyzer có thể đặt giả định khác. Việc `System.getenv` có phải **source** không phải một chân lý bất biến của API; nó phụ thuộc **ranh giới tin cậy** được định nghĩa cho ứng dụng và loại lỗ hổng đang kiểm tra.

Tương tự, `Connection.prepareStatement(sql)` có thể giúp **tham số hóa giá trị** khi SQL dùng placeholder, nhưng đối số `sql` của nó vẫn chứa **cấu trúc câu SQL**. Nếu cấu trúc ấy đã được nối trực tiếp từ đầu vào không tin cậy, chỉ việc gọi `prepareStatement` **không tự biến câu SQL thành an toàn**.

### 3.2. Mô hình là một hợp đồng về hành vi, không phải chính thư viện

Một summary có thể nói "giá trị trả về của `trim()` phụ thuộc dữ liệu của receiver" hoặc "tham số thứ nhất của `executeQuery(String)` được hiểu là văn bản SQL". Bộ phân tích áp dụng summary ở call site, kể cả khi không có source của thư viện. Điều này tiết kiệm thời gian và giúp xử lý API native hoặc quá phức tạp để phân tích đầy đủ.

Tuy nhiên, nếu signature, overload, API contract hoặc hành vi implementation thay đổi, **summary cũ có thể sai**. An toàn của kết luận phụ thuộc **tính phù hợp của model với phiên bản thư viện**, không chỉ việc model tồn tại.

## 4. Tại sao không cứ đọc bytecode của thư viện là đủ?

Một analyzer có thể đọc cả source ứng dụng lẫn classfile của các JAR trên classpath. Điều này hữu ích, nhưng không loại bỏ nhu cầu mô hình thư viện:

1. **Độ phức tạp:** một phương thức nhỏ của ứng dụng có thể gọi hàng trăm phương thức thư viện; phân tích tất cả chi tiết làm tăng CFG, call graph và chi phí solver.
2. **Thiếu thân Java:** JNI/native, code ngoại hoặc API gọi hệ thống có thể chỉ lộ chữ ký phương thức.
3. **Framework điều khiển ngược:** code callback/controller có thể được gọi qua reflection, proxy hoặc container thay vì có cạnh gọi trực tiếp trong source.
4. **Ngữ nghĩa bên ngoài:** một API truy vấn database, mạng hoặc filesystem nhận/trả dữ liệu từ một hệ thống khác mà bytecode Java không tự mô tả đủ.
5. **Đặc thù bảo mật:** đọc thân `StringBuilder.append` có thể cho biết cách nối chuỗi, nhưng để gọi `executeQuery` là *SQL injection sink* cần **tri thức bảo mật** về cú pháp SQL và dữ liệu không tin cậy.

```mermaid
flowchart TD
    A["Mã Java ứng dụng"] --> B["Phân tích luồng dữ liệu"]
    L["Model API thư viện + framework"] --> B
    C["Classpath, bytecode, call graph"] --> B
    B --> D["Taint từ source qua return/heap"]
    D --> E{"Sink có nhận dữ liệu nguy hiểm?"}
    E -- "Có, đường khả thi" --> F["Cảnh báo cần xác minh"]
    E -- "Không/đã được bảo vệ" --> G["Không cảnh báo cho đường ấy"]
    E -- "Không đủ thông tin" --> H["UNKNOWN hoặc phân tích bảo thủ"]
```

Mô hình **không được phép thay thế bằng giả định thuận tiện thiếu cơ sở** như "mọi method thư viện đều trả chuỗi sạch". Nó cần phản ánh hành vi thực hoặc ghi nhận phần chưa biết.

## 5. Propagator: vì sao dữ liệu không tin cậy vẫn còn sau khi biến đổi?

Một lỗi phổ biến khi mới học taint analysis là coi mọi hàm "chuẩn hóa" hoặc "encode" là sanitizer. Trong thực tế, nhiều API chỉ **biến đổi cách biểu diễn** dữ liệu; người dùng vẫn có thể quyết định phần lớn nội dung sau biến đổi.

### 5.1. Chuỗi bất biến và các phép biến đổi thông thường

```java
import java.util.Locale;

static String normalize(String raw) {
    if (raw == null) return "";
    return raw.trim().toLowerCase(Locale.ROOT);
}
```

Nếu `raw` là nguồn không tin cậy, kết quả của `trim()` và `toLowerCase(...)` vẫn **phụ thuộc vào dữ liệu `raw`**. Chúng không tự bảo đảm kết quả an toàn khi ghép thành SQL, shell command, HTML hay đường dẫn. Một model thích hợp có thể diễn đạt:

```text
taint(receiver của String.trim) -> taint(return)
taint(receiver của String.toLowerCase) -> taint(return)
```

Điều này không có nghĩa hai phép biến đổi vô dụng: chúng có thể phục vụ chuẩn hóa nghiệp vụ. Nhưng **chuẩn hóa** khác **vô hiệu hóa nguy cơ cho một sink cụ thể**.

### 5.2. Ghép chuỗi và `StringBuilder` cần mô hình hiệu ứng lên object

```java
static String buildSqlFragment(String userName) {
    StringBuilder builder = new StringBuilder();
    builder.append("name = '");
    builder.append(userName);
    builder.append("'");
    return builder.toString();
}
```

Nếu `userName = Untrusted`, thao tác `builder.append(userName)` làm **nội dung object `builder`** phụ thuộc dữ liệu không tin cậy. `toString()` trả một chuỗi phụ thuộc nội dung đó. Taint model cần theo **luồng qua trạng thái heap**:

```text
userName : Untrusted
append(userName) : taint phần nội dung của builder
builder.toString() : return nhận taint từ builder
```

Nếu model chỉ tìm quan hệ trực tiếp từ tham số tới **return của chính `append`** mà không cập nhật trạng thái của builder, analyzer có thể mất dấu. Ngược lại, nếu đánh dấu mọi `StringBuilder` trong chương trình là tainted sau một lời gọi không liên quan, nó sẽ tạo cảnh báo quá mức. Trong Java, `append` thường trả lại chính builder để có thể gọi nối tiếp (*fluent API*), vì thế model cần xét cả **receiver, return alias và dữ liệu chứa bên trong object**.

### 5.3. `Map`, `List` và cấu trúc dữ liệu chứa taint

```java
import java.util.HashMap;
import java.util.Map;

static String throughMap(String userInput) {
    Map<String, String> values = new HashMap<>();
    values.put("user", userInput);
    return values.get("user");
}
```

Luồng thực tế đi từ `userInput` qua **giá trị được lưu trong `Map`** rồi đến kết quả `get`. Một model cần hiểu `put` sửa nội dung cấu trúc dữ liệu và `get` đọc dữ liệu. Với key hằng `"user"`, phân tích đủ chính xác có thể nối đúng cặp `put/get`.

Trong các framework, data cũng thường đi qua DTO, JSON tree, `Optional`, collection, `Stream` hoặc wrapper tự viết. Chỉ nhìn lệnh gán local không phát hiện đầy đủ luồng qua **field, mảng, callback và collection**. Một model đơn giản có thể gán taint cho **toàn bộ container** nếu một phần tử bị tainted; cách này thường bảo thủ nhưng có nguy cơ báo sai khi đọc một key/element không liên quan.

Ví dụ minh họa sự mất độ chính xác:

```java
Map<String, String> values = new HashMap<>();
values.put("name", userInput);         // có thể tainted
values.put("role", "viewer");          // hằng đáng tin trong ví dụ
String role = values.get("role");      // thực tế là "viewer"
```

Một model **key-insensitive** đánh dấu cả `Map` sau thao tác `put("name", userInput)` có thể cho rằng `role` cũng tainted. Một model biết quan hệ theo **key** có thể tránh cảnh báo giả cho đúng trường hợp này. Đây là đánh đổi giữa **precision** và chi phí phân tích.

### 5.4. Đầu ra của parser có thể vẫn phụ thuộc đầu vào

```java
static int parseNumber(String userInput) {
    return Integer.parseInt(userInput);
}
```

`Integer.parseInt` kiểm tra một định dạng số theo quy tắc parse; nếu trả bình thường, kết quả thuộc kiểu `int`. Điều đó có thể **loại một số kiểu injection dựa trên ký tự SQL khi dùng như giá trị số đúng cách**, nhưng không chứng minh giá trị nằm trong phạm vi nghiệp vụ cho phép (chẳng hạn `1 <= id <= 1000`) hoặc có quyền truy cập tài nguyên được chỉ định.

Một analyzer có thể có model **theo loại nguy cơ**: sau parse thành số nguyên, không còn các ký tự SQL của chuỗi gốc trong `int`; nhưng giá trị số vẫn là **đầu vào do bên ngoài quyết định**. Với kiểm tra *authorization* hoặc logic nghiệp vụ, trạng thái "untrusted origin" có thể vẫn hữu ích. Không nên dùng một nhãn `Clean` chung để xóa mọi loại taint.

## 6. Source: API nào đưa dữ liệu từ ngoài vào chương trình?

**Source model** đánh dấu điểm mà dữ liệu chưa được tin cậy **bắt đầu** trong phạm vi code được phân tích. Một số nhóm thường gặp:

| Nguồn có thể có | Java API / tình huống | Lưu ý về giả định |
| --- | --- | --- |
| HTTP query/form/header | `HttpServletRequest.getParameter`, `getHeader` | Servlet API là dependency/framework, không phải JDK core. |
| Thân HTTP hoặc JSON | Parser đọc `InputStream`, DTO do framework bind | Parser biến đổi cấu trúc nhưng không tự xác nhận tính tin cậy của field. |
| Message queue / event | Callback nhận payload từ broker | Phải cấu hình entry point và source trong handler. |
| Socket/network | `Socket.getInputStream`, API HTTP client | Bytes chỉ là dữ liệu ngoài; ý nghĩa tin cậy phụ thuộc endpoint và mô hình đe dọa. |
| File | `Files.readString`, `Files.readAllBytes` | Không phải mọi file đều do đối thủ kiểm soát. |
| Môi trường và tham số CLI | `System.getenv`, `main(String[] args)` | Mức độ tin cậy phụ thuộc deployment và cách truyền tham số. |
| Database | Trường lấy từ `ResultSet` | Dữ liệu được lưu trữ có thể xuất phát từ người dùng trước đó (*second-order injection*). |

### 6.1. Model framework cần hiểu entry point và parameter binding

Ví dụ theo giao diện Jakarta Servlet (cần dependency phù hợp):

```java
import jakarta.servlet.http.HttpServletRequest;

static String readName(HttpServletRequest request) {
    return request.getParameter("name");
}
```

Nếu threat model coi tham số HTTP do client kiểm soát, model đánh dấu **return của `getParameter`** là source. Khi một framework tự động gán request body vào DTO, source có thể nằm ở **các field của đối tượng được bind**, không có lời gọi `getParameter` rõ ràng trong controller. Analyzer phải hiểu *framework lifecycle* hoặc được cung cấp cấu hình phù hợp để đặt source đúng chỗ.

**Không được suy ra** mọi đối tượng `String` đều untrusted hoặc mọi `request.getParameter` luôn mang dữ liệu độc hại. Ta đang nhận diện những đường dữ liệu **có thể bị tác động từ bên ngoài**, không dự đoán ý định người dùng của từng request.

### 6.2. Nguồn gián tiếp: lưu trước, dùng sau

```text
HTTP input (ngày thứ nhất)
  -> lưu vào database
  -> hôm sau service đọc ResultSet
  -> xây SQL động / HTML / lệnh hệ thống
```

Nếu chỉ đánh dấu source tại HTTP controller hiện tại, analyzer có thể bỏ sót **dữ liệu không tin cậy đã được lưu lại**. Một rule có thể gắn source cho những trường database cụ thể, hoặc mô hình đường lưu trữ giữa các tiến trình khi có đủ thông tin. Tuy nhiên, đánh dấu toàn bộ dữ liệu database là nguy hiểm với mọi sink có thể sinh nhiều false positive. Cần quyết định theo **ranh giới tin cậy, nguồn gốc dữ liệu và yêu cầu bảo mật**.

## 7. Sink: tại sao mô hình phải biết *tham số nào* là nguy hiểm?

**Sink** là điểm sử dụng mà **dữ liệu không tin cậy có thể gây hậu quả** nếu không được xử lý đúng cách. Mô hình sink cần nêu rõ **API, overload, vị trí tham số và nhóm lỗ hổng**, không chỉ dựa trên tên method.

| Nhóm nguy cơ | Điểm sử dụng ví dụ | Cơ chế nguy hiểm cần đánh giá |
| --- | --- | --- |
| SQL injection | `Statement.executeQuery(String sql)` | Chuỗi SQL xây từ dữ liệu chưa tin cậy thay đổi cú pháp truy vấn. |
| Command injection | Chuỗi lệnh truyền qua shell như `sh -c` hoặc `cmd /c` | Input đi vào **ngôn ngữ lệnh của shell**. |
| Path traversal | Đường dẫn tệp tạo từ input và truyền cho API file | Input có thể làm truy cập ngoài phạm vi cho phép. |
| XSS | Giá trị user chèn vào HTML/JavaScript trong response | Output có thể được trình duyệt diễn giải là mã. |
| SSRF | Đích URL/host do input quyết định, rồi gửi request từ server | Server có thể kết nối tài nguyên không được phép. |
| Log injection | Nội dung ngoại lai đưa vào log không có kiểm soát định dạng | Có thể giả mạo dòng hoặc làm sai định dạng log tùy hệ thống. |

Không phải mọi API trong bảng đều **luôn** nguy hiểm. `Files.readString(path)` có thể hoàn toàn hợp lệ với một path an toàn; `HttpClient.send` có thể an toàn với URL cố định; `Statement.executeQuery` không có nguy cơ injection nếu query là hằng đáng tin. Cảnh báo cần **source–propagation–sink path**, điều kiện khả thi và ngữ cảnh ứng dụng.

### 7.1. Phân biệt overload và vị trí đối số

Một model mô tả `java.sql.Statement.executeQuery(String sql)` phải đánh dấu **đối số `sql`** là văn bản SQL cần kiểm tra, trong khi `PreparedStatement.executeQuery()` thực thi câu đã được chuẩn bị và không nhận chuỗi SQL tại call site. Nếu model coi mọi `executeQuery` giống hệt nhau theo tên ngắn, dễ gây nhầm lẫn.

Tương tự, `ProcessBuilder` nhận danh sách **các đối số tiến trình**, khác với việc đưa một chuỗi cho **shell diễn giải**. Không nên kết luận mọi cách dùng `ProcessBuilder` chứa dữ liệu ngoài đều là command injection kiểu shell; cần xét có `sh -c`/`cmd /c`, command thực tế và các tham số được chọn như thế nào. Dữ liệu điều khiển **tên executable** vẫn có thể gây rủi ro khác nếu người dùng được quyền chọn chương trình chạy.

### 7.2. Dòng lệnh an toàn cho một thuộc tính chưa chắc an toàn cho thuộc tính khác

```java
String original = request.getParameter("name");
String encoded = java.net.URLEncoder.encode(original, java.nio.charset.StandardCharsets.UTF_8);
```

`URLEncoder` mã hóa dữ liệu theo quy ước biểu mẫu URL (`application/x-www-form-urlencoded`), **không phải SQL sanitizer**. Nếu lấy `encoded` ghép thành SQL, không thể dựa vào tên "encode" để tuyên bố bảo vệ SQL injection. Tương tự, Base64, JSON serialization hoặc chữ ký/hash **không tự là phép xử lý an toàn cho mọi sink**.

Trong ví dụ trên, `request` đại diện một đối tượng servlet đã được cung cấp bởi môi trường; riêng đoạn code không khai báo lớp/method bao ngoài và cần đặt vào một ngữ cảnh Java hợp lệ khi chạy thử.

## 8. Ví dụ trọng tâm: mô hình JDBC quyết định cảnh báo SQL injection

### 8.1. Sink nhận chuỗi SQL được nối trực tiếp

```java
import java.sql.SQLException;
import java.sql.Statement;

static void unsafeFind(Statement statement, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    statement.executeQuery(sql);
}
```

Giả sử `userInput` là source không tin cậy và `statement` khác `null`. Đường truyền:

```text
userInput [Untrusted]
   -> String concatenation [propagates]
   -> sql [Untrusted SQL text]
   -> Statement.executeQuery(sql) [SQL sink]
```

Vì người dùng có thể tác động **cấu trúc văn bản SQL** được thực thi, model nên phát hiện nguy cơ SQL injection khi đường này có thể chạy. Công cụ không cần biết một payload khai thác cụ thể để đưa ra **cảnh báo khả năng**; để gọi là đã xác minh lỗ hổng thực tế, còn cần xét ngữ nghĩa driver, môi trường và chứng cứ phù hợp.

### 8.2. Dùng `PreparedStatement` để tham số hóa *giá trị*

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeFind(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement query = connection.prepareStatement(sql)) {
        query.setString(1, userInput);
        try (ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Ở đây cấu trúc SQL được cố định trong hằng `sql`, còn `userInput` được đặt **vào vị trí giá trị tham số** qua `setString(1, userInput)`. Đối với nguy cơ **SQL injection qua giá trị ấy**, JDBC parameterization là cơ chế thích hợp. Một model SQL-aware không nên cảnh báo chỉ vì `setString` nhận dữ liệu tainted; đó là luồng **được xử lý trong ngữ cảnh tham số hóa**, không phải nối vào cú pháp SQL.

**Phân biệt hai đối số quan trọng:**

```text
connection.prepareStatement(sqlText)  // sqlText: cấu trúc SQL
query.setString(1, userInput)         // userInput: giá trị tham số
query.executeQuery()                  // dùng SQL đã chuẩn bị
```

Mô hình gắn `setString` là "SQL injection sink" cho mọi dữ liệu ngoài sẽ tạo **false positive**. Mô hình gắn `prepareStatement` là "sanitizer cho mọi chuỗi đầu vào" cũng sai: cấu trúc `sqlText` vẫn có thể do người dùng kiểm soát.

### 8.3. `PreparedStatement` không bảo vệ đoạn SQL được ghép trước đó

```java
static void unsafeOrder(Connection connection, String requestedColumn)
        throws SQLException {
    String sql = "SELECT id, name FROM users ORDER BY " + requestedColumn;
    try (PreparedStatement query = connection.prepareStatement(sql);
         ResultSet rows = query.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getString("name"));
        }
    }
}
```

Trong ví dụ, `requestedColumn` được nối **trực tiếp vào cấu trúc SQL** trước `prepareStatement`. Placeholder `?` thông thường dùng cho **giá trị** chứ không thay thế trực tiếp các **tên cột hoặc từ khóa SQL**. Với danh sách cột hữu hạn, một biện pháp là ánh xạ input sang **các định danh hằng được cho phép**:

```java
static String allowedSortColumn(String requested) {
    if ("name".equals(requested)) return "name";
    if ("id".equals(requested)) return "id";
    throw new IllegalArgumentException("Unsupported sort column");
}

static void safeOrder(Connection connection, String requestedColumn)
        throws SQLException {
    String column = allowedSortColumn(requestedColumn);
    String sql = "SELECT id, name FROM users ORDER BY " + column;
    try (PreparedStatement query = connection.prepareStatement(sql);
         ResultSet rows = query.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getString("name"));
        }
    }
}
```

Ở đường trả bình thường của `allowedSortColumn`, `column` chỉ có thể là một trong hai **hằng nội bộ**, không phải chuỗi tùy ý do người dùng cung cấp. Một analyzer path-sensitive hiểu guard/allowlist có thể xác minh điều này. Không nên thay bằng một regex quá rộng chấp nhận mọi chuỗi "có dạng tên cột" rồi mặc định an toàn, nếu không chứng minh được nó giới hạn đúng những định danh ứng dụng cho phép.

## 9. Sanitizer không phải một dấu `Clean` chung cho mọi mục đích

Từ **sanitizer** thường dùng cho một phép xử lý làm giảm hoặc loại một loại nguy cơ khi dữ liệu đi đến **đúng ngữ cảnh đích**. Cần phân biệt:

- **Neutralization/encoding theo ngữ cảnh:** biến dữ liệu thành biểu diễn mà ngữ cảnh đích hiểu như **dữ liệu**, không như cú pháp điều khiển.
- **Parameterization:** tách cấu trúc câu lệnh và giá trị dữ liệu, chẳng hạn `PreparedStatement`.
- **Validation bằng allowlist:** chỉ chấp nhận những giá trị hoặc cấu trúc nằm trong tập cho phép, có thể đổi thành hằng nội bộ.
- **Normalization:** chuẩn hóa định dạng; có thể hữu ích để kiểm tra nhất quán nhưng **không tự là sanitizer**.

| Biện pháp | Có thể có giá trị đối với | Không được suy ra |
| --- | --- | --- |
| JDBC parameterization | SQL injection qua **giá trị tham số**. | SQL text được nối trước đó, quyền truy cập hay logic nghiệp vụ đều an toàn. |
| HTML escaping phù hợp ngữ cảnh text HTML | Tránh dữ liệu được diễn giải thành markup tại **vị trí HTML text**. | Tự phù hợp cho JavaScript string, CSS, URL hoặc HTML attribute nếu không có mô hình đúng cho ngữ cảnh đó. |
| URL form encoding | Biểu diễn dữ liệu trong `application/x-www-form-urlencoded`. | Khử SQL injection, SSRF hoặc mọi đường dẫn độc hại. |
| `Integer.parseInt` | Chuyển chuỗi thành số nguyên hoặc ném lỗi nếu sai định dạng. | Số nguyên nằm trong phạm vi quyền/trạng thái nghiệp vụ cho phép. |
| Allowlist ánh xạ sang hằng | Tập giá trị đầu ra nhỏ, do ứng dụng xác định. | Mọi bước tiếp theo đều an toàn nếu sử dụng hằng ở ngữ cảnh khác. |
| `Path.normalize()` | Chuẩn hóa các thành phần đường dẫn cú pháp như `.` và `..`. | Một mình nó chứng minh đường không thoát thư mục gốc, nhất là khi có symbolic link hoặc race. |

### 9.1. Vì sao `trim`, `replace` hay Base64 không được coi là sanitizer chung?

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

static String encode(String input) {
    return Base64.getEncoder().encodeToString(
            input.getBytes(StandardCharsets.UTF_8));
}
```

`encode` chỉ đổi cách biểu diễn dữ liệu. Nếu ứng dụng hoặc thư viện khác **giải mã** chuỗi rồi đưa kết quả vào một sink nhạy cảm, ảnh hưởng của đầu vào có thể xuất hiện trở lại. Tương tự, `String.replace` một vài ký tự không tạo được một bộ khử nguy cơ **tổng quát** khi mỗi ngữ cảnh có cách diễn giải cú pháp khác nhau.

Đặc biệt, không nên đề xuất thay thế ký tự dấu nháy bằng tay như một giải pháp phổ quát cho SQL; các cơ chế escaping thủ công phụ thuộc database, driver, charset và cú pháp, dễ sai hơn **parameterization** khi truyền giá trị.

### 9.2. Validation cần gắn với đường thành công, không chỉ tên hàm

```java
static String limitedRole(String input) {
    if ("viewer".equals(input)) return "viewer";
    if ("editor".equals(input)) return "editor";
    throw new IllegalArgumentException("Unknown role");
}
```

Với mọi **đường trả bình thường**, kết quả chỉ là `"viewer"` hoặc `"editor"`. Một model có thể mô tả hậu điều kiện ấy; nó không cần nói rằng toàn bộ `input` luôn đáng tin. Khi `input` không hợp lệ, hàm ném ngoại lệ — đây là nhánh thất bại cần có trong CFG.

So sánh:

```java
static String passThrough(String input) {
    if (input == null) throw new IllegalArgumentException("missing");
    return input;
}
```

`passThrough` bảo đảm **khác `null`** ở đường trả bình thường, nhưng không vô hiệu hóa SQL injection, XSS hay SSRF. Một taint model nào coi `Objects.requireNonNull` hoặc một guard `input != null` là *generic sanitizer* có thể bỏ sót nguy cơ bảo mật.

### 9.3. Path traversal: normalization chưa đủ

Một bộ dò path traversal thường quan tâm đến **tệp nào có thể được mở** từ input. `Path.normalize()` chỉ xử lý thành phần cú pháp; **không tự ngăn** input tuyệt đối, traversal sau khi resolve hoặc việc đi qua symbolic link.

```java
import java.nio.file.Path;

static Path candidate(Path base, String requested) {
    return base.resolve(requested).normalize();
}
```

Đoạn trên **không phải** một phép chứng minh rằng kết quả nằm trong `base`. Một thiết kế an toàn cần kiểm tra điều kiện phù hợp trên **đường dẫn đã resolve/canonicalize theo threat model**, quyền truy cập, symbolic link và khả năng đường dẫn bị thay đổi giữa lúc kiểm tra và lúc mở tệp. Cách phòng vệ cụ thể phụ thuộc hệ điều hành và chính sách truy cập; vì vậy không thể gắn `normalize()` là sanitizer đầy đủ chỉ bằng tên API.

## 10. Library summary cần mô tả luồng từ đâu đến đâu

Một **summary chính xác** cho taint không chỉ là cờ `thisMethodIsTainted`. Nó nên mô tả các **vị trí dữ liệu (*access paths*)** liên quan: receiver, tham số, return, phần tử collection, trường heap hoặc những đối tượng có thể bị sửa.

### 10.1. Một ngôn ngữ summary khái niệm

```text
# PSEUDO-MODEL; KHÔNG phải cấu hình thực của sản phẩm cụ thể.

model java.lang.String.trim():
    return.taint <- receiver.taint

model java.lang.StringBuilder.append(java.lang.String value):
    receiver.content.taint <- receiver.content.taint UNION value.taint
    return.alias <- receiver

model java.lang.StringBuilder.toString():
    return.taint <- receiver.content.taint

model java.util.Map.put(key, value):
    receiver.entries[key].taint <- value.taint

model java.util.Map.get(key):
    return.taint <- receiver.entries[key].taint

model java.sql.Statement.executeQuery(java.lang.String sql):
    sink(category = SQL_INJECTION, argument = sql)
```

Các đường `entries[key]` là **khái niệm phân tích**, không phải trường Java public của `Map`. Analyzer thực tế có thể dùng heap abstraction key-sensitive hoặc gộp các phần tử nếu không đủ thông tin. Từ `UNION` tượng trưng cho phép **join của nhãn taint**; không nhất thiết tương ứng cú pháp hay phép toán runtime.

### 10.2. Phân biệt return, receiver và tham số truyền qua tham chiếu

Java truyền **giá trị của tham chiếu đối tượng** vào phương thức (*pass-by-value*), nhưng method có thể sửa trạng thái của object nhận hoặc của object được truyền. Ví dụ `builder.append(input)` **không cần trả chuỗi mới** để truyền taint; nó có thể sửa nội dung của builder. Một model chỉ theo dõi `return` sẽ bỏ sót kiểu lan truyền qua **side effects**.

Ngược lại, một API như `String.trim()` trả `String` và không sửa nội dung đối tượng `String` ban đầu, bởi `String` là bất biến. Mô hình hai API như cùng sửa receiver sẽ làm thiếu độ chính xác.

### 10.3. Truyền dữ liệu qua nhiều cấp object và alias

```java
class Payload {
    String value;
}

static void update(Payload target, String input) {
    target.value = input;
}

static String later(Payload target) {
    return target.value;
}
```

Khi gọi `update(payload, userInput)` và sau đó `later(payload)`, dữ liệu chảy qua **trường `value` của object**. Nếu có hai tham chiếu trỏ đến cùng `Payload`, phải xét **aliasing**. Một model hoặc summary thiếu trường bị sửa có thể mất dấu source; một model giả định mọi trường bị sửa có thể tạo cảnh báo sai ở các trường hoàn toàn không liên quan.

### 10.4. Exceptional control flow và tính điều kiện của summary

Một parser có thể **trả giá trị** trên đường thành công hoặc **ném ngoại lệ** trên đường thất bại. Ví dụ `Integer.parseInt` có thể ném `NumberFormatException` nếu chuỗi không phải số hợp lệ. Một mô hình "đầu ra luôn là số nguyên hợp lệ" chỉ đúng **nếu lời gọi hoàn tất bình thường**; nó không cho phép công cụ bỏ qua `catch` hoặc tự giả định input đã được validated trước khi parse.

Summary có thể phải nêu **tiền điều kiện, hậu điều kiện, ngoại lệ, heap effects, callbacks và taint kinds**. Với native và thư viện thiếu thân, việc ghi nhận **unknown effect** thường an toàn hơn việc tự tạo giả định `no side effects`.

## 11. Theo dõi luồng xuyên nhiều thư viện và phương thức

Trong dự án thực tế, source và sink có thể cách nhau nhiều tầng: controller nhận request, service chuẩn hóa, repository xây truy vấn, driver thực thi. Mỗi lần đi qua một API, analyzer cần **một cạnh luồng dữ liệu hợp lệ**. Chỉ cần thiếu một cạnh quan trọng, đường taint có thể biến mất khỏi báo cáo.

### 11.1. Ví dụ Java dùng chuỗi wrapper

```java
import java.sql.SQLException;
import java.sql.Statement;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

class UserSearch {
    static String normalizeName(String name) {
        return name.trim().toLowerCase(Locale.ROOT);
    }

    static String passThroughMap(String input) {
        Map<String, String> values = new HashMap<>();
        values.put("searchName", normalizeName(input));
        return values.get("searchName");
    }

    static void find(Statement statement, String userInput)
            throws SQLException {
        String normalized = passThroughMap(userInput);
        StringBuilder sql = new StringBuilder(
                "SELECT id FROM users WHERE name = '");
        sql.append(normalized).append("'");
        statement.executeQuery(sql.toString());
    }
}
```

Giả sử `userInput` được truyền từ một nguồn bên ngoài. Đường taint:

```mermaid
flowchart TD
    A["userInput: Untrusted source"] --> B["normalizeName: trim + lowerCase"]
    B --> C["Map.put(searchName, value)"]
    C --> D["Map.get(searchName)"]
    D --> E["StringBuilder.append(normalized)"]
    E --> F["StringBuilder.toString(): SQL text"]
    F --> G["Statement.executeQuery: SQL sink"]
```

Để tìm nguy cơ SQL injection này, công cụ phải hiểu ít nhất:

- `trim()` và `toLowerCase()` **giữ phụ thuộc dữ liệu** từ receiver đến return.
- `Map.put`/`get` truyền giá trị qua nội dung container và key liên quan.
- `StringBuilder.append` sửa builder, `toString` lấy nội dung mới.
- Lời gọi liên phương thức `find` → `passThroughMap` → `normalizeName` truyền tham số/return phù hợp.
- `Statement.executeQuery(String)` tiêu thụ **văn bản SQL có thể bị dữ liệu ngoài ảnh hưởng**.

Thiếu bất kỳ mô hình then chốt nào có thể làm **đường source–sink không còn nối được**. Nếu công cụ chỉ có taint tracking cơ bản cho phép gán biến local, nó có thể bỏ qua nhiều bước ẩn trong thư viện, dù luồng runtime thật vẫn tồn tại.

### 11.2. Tóm tắt liên phương thức và call graph

Một analyzer có thể phân tích thân `normalizeName` rồi tạo summary kiểu:

```text
normalizeName(name): return phụ thuộc taint(name)
passThroughMap(input): return phụ thuộc taint(input)
find(statement, userInput): có thể chuyển taint(userInput) tới SQL sink
```

Khi `find` được gọi từ controller, analyzer có thể áp dụng summary thay vì mở từng method và mọi thao tác trong `HashMap` nhiều lần. Với **đệ quy, interface dispatch, callback, reflection hoặc class loading động**, sự chính xác còn phụ thuộc **call graph có đủ đích thực tế hay không**.

### 11.3. Reflection và native có thể tạo đoạn đường bị mất

```java
Class<?> type = Class.forName(handlerClassName);
Object handler = type.getDeclaredConstructor().newInstance();
type.getMethod("handle", String.class).invoke(handler, userInput);
```

Ở đây lời gọi `Method.invoke` nằm trong Java, nhưng thân `handle` được chọn **ở runtime**. Nếu analyzer chỉ thấy `java.lang.reflect.Method.invoke` mà không biết target, nó không thể tự xác định sink trong một plugin cụ thể. Tương tự, một native method nhận `String` và gọi lại Java có thể tạo đường taint chưa được mô tả trong bytecode Java.

**Không nên xử lý "unknown target" như "không có target".** Công cụ phải dùng model/scope phù hợp hoặc công khai giới hạn. Khẳng định "không có cảnh báo" mà bỏ qua các lời gọi chưa phân giải là kết luận yếu hơn rất nhiều so với **đã chứng minh không có source–sink path**.

## 12. Vì sao mô hình thư viện sai gây false negative hoặc false positive?

### 12.1. False negative: mất dấu qua propagator

Giả sử một analyzer biết `userInput` là source và `executeQuery` là sink, nhưng **chưa có model cho `StringBuilder`** và không phân tích thân JDK đủ sâu. Nó có thể thấy:

```text
userInput [Untrusted] --X--> sql.toString() [coi như Unknown/Clean]
```

Nếu công cụ **tự xem kết quả chưa biết là sạch**, đường taint bị cắt và lỗi SQL injection có thể bị **bỏ sót**. Đây không phải bằng chứng mã an toàn; đó là **false negative có thể đến từ mô hình thiếu hoặc chính sách xử lý unknown sai**.

### 12.2. False positive: mô hình container quá thô

```java
Map<String, String> map = new HashMap<>();
map.put("comment", userComment);
map.put("sortColumn", "name");
String selected = map.get("sortColumn");
```

Nếu model đánh dấu **mọi lần `get` từ map** là tainted vì `userComment` đã vào map, `selected` bị gắn taint dù thực tế nó là hằng `"name"` trong ví dụ. Một báo cáo tiếp theo tại SQL sink có thể là **false positive** vì thiếu khả năng phân biệt key, nếu không có hiệu ứng nào khác làm map thay đổi.

### 12.3. False negative: gắn nhầm sanitizer cho API không liên quan

```java
String filtered = java.util.Objects.requireNonNull(userInput).trim();
String sql = "SELECT id FROM users WHERE name = '" + filtered + "'";
statement.executeQuery(sql);
```

`requireNonNull` bảo đảm khác `null` **trên đường trả bình thường**; `trim` bỏ khoảng trắng đầu/cuối. Hai phép này **không tham số hóa SQL**. Nếu một model coi `requireNonNull` hoặc `trim` là "sanitize all taint", nó có thể bỏ qua nguy cơ injection thực sự.

### 12.4. False positive: không mô hình hóa `PreparedStatement` đúng ngữ nghĩa

Nếu công cụ gắn nhãn "bất kỳ giá trị tainted nào truyền vào `PreparedStatement.setString` là nguy hiểm", một query với **SQL hằng và placeholder đúng vị trí** cũng bị báo. Đối với SQL injection qua giá trị tham số, đó có thể là **false positive do model sink không phân biệt API**.

Tuy nhiên, **không nên ẩn mọi cảnh báo liên quan `PreparedStatement`**: chuỗi SQL truyền vào `prepareStatement` vẫn có thể được xây từ input không tin cậy (như `ORDER BY` động ở phần 8). Một model tốt phải phân biệt **SQL text** với **parameter value**.

### 12.5. Sai khác vì path sensitivity hoặc side effects

```java
static void maybeExecute(Statement statement, String input, int role)
        throws SQLException {
    if (role <= 0) return;
    if (role < 0) {
        statement.executeQuery(
                "SELECT id FROM users WHERE name = '" + input + "'");
    }
}
```

Đường tới sink có điều kiện `role > 0 ∧ role < 0`, nên **không khả thi**. Một công cụ tìm source và sink nhưng không xét path condition có thể báo SQL injection sai ở dòng này. **Đây là giới hạn path sensitivity**, không phải bằng chứng model API `executeQuery` sai. Khi điều tra, phải phân biệt **mô hình API** với **lập luận tính khả thi của đường**.

Ngược lại, nếu một lời gọi thư viện **có tác dụng phụ** làm đổi `role`, hoặc tham số/biến được đọc lại từ một nguồn mutable giữa hai điều kiện, không được áp dụng logic mâu thuẫn trên **một giá trị bất biến** cho hai giá trị khác nhau. Mô hình đúng cả data-flow lẫn CFG mới cho kết luận đúng.

### 12.6. Bảng chẩn đoán nguyên nhân

| Triệu chứng | Nghi ngờ kỹ thuật đầu tiên | Hướng kiểm tra |
| --- | --- | --- |
| Source và sink rõ nhưng không có đường | Thiếu propagator/model collection/field | Kiểm tra return/receiver/heap taint từng bước. |
| Cảnh báo dù dùng SQL placeholder đúng | Mô hình sai `setString` hoặc thiếu nhận diện parameterization | Đối chiếu **SQL text** và **giá trị tham số**. |
| Một key an toàn trong map bị đánh dấu tainted | Model key-insensitive hoặc object-insensitive | Xem dữ liệu gắn với key/field nào. |
| Cảnh báo ở đường nhánh mâu thuẫn | Thiếu path/condition refinement | Viết PC và thử chứng minh `UNSAT`. |
| Không thấy sink trong plugin | Call graph thiếu reflective/dynamic target | Cung cấp classpath, plugin artifact, framework model. |
| Tài liệu hóa sanitizer nhưng vẫn có cảnh báo | Checker không nhận diện hoặc sanitizer sai ngữ cảnh | Xác định rule/kind và điều kiện áp dụng model. |
| Đột nhiên có nhiều cảnh báo sau nâng cấp thư viện | Signature, overload hoặc summary thay đổi | So sánh API và cấu hình model theo phiên bản. |

## 13. Thiết kế và kiểm thử một library model đáng tin cậy

Việc thêm một model không chỉ là **đặt tên một phương thức vào danh sách**. Một workflow đáng tin cậy gồm các bước:

1. **Xác định threat model và loại sink:** SQL value, SQL structure, HTML output, command argument, filesystem path hay SSRF URL?
2. **Xác định chính xác signature:** class/package, kiểu tham số, overload, static/instance method và phiên bản dependency.
3. **Kiểm tra hành vi thật:** API trả dữ liệu mới, giữ alias, sửa receiver, sửa tham số object, ném ngoại lệ hay callback?
4. **Viết summary theo access path:** receiver/argument → return hoặc field/collection content; đánh dấu source và sink đúng đối số.
5. **Định nghĩa điều kiện của sanitizer/validator:** áp dụng cho đúng **taint kind, vị trí dữ liệu và đường thành công**; không mở rộng thành "all clean".
6. **Tạo ví dụ đối chứng:** ít nhất một đường nguy hiểm phải được phát hiện và một đường an toàn tương đương không bị báo.
7. **Thử trên cấu trúc khó hơn:** dữ liệu qua `Map`, `StringBuilder`, alias, generic, exception, callback và thư viện ngoài.
8. **Ghi nhận giới hạn và bảo trì:** phiên bản JDK, thư viện, framework, native summary, rule set, các giả định chưa chứng minh.

### 13.1. Một bộ kiểm thử nhỏ cần cả ca dương và âm

| Ca thử | Kỳ vọng về SQL injection | Điều model cần hiểu |
| --- | --- | --- |
| `userInput` nối vào `Statement.executeQuery(sql)` | **Cảnh báo** nếu đường khả thi. | Source + concatenation + SQL sink. |
| `userInput` qua `trim` rồi nối vào SQL | **Cảnh báo**. | `trim` bảo toàn taint cho loại nguy cơ này. |
| `userInput` qua `StringBuilder` rồi nối SQL | **Cảnh báo**. | Heap/receiver propagation. |
| `userInput` qua `Map.put/get` rồi nối SQL | **Cảnh báo**. | Collection flow. |
| SQL hằng có `?`, `setString(1, userInput)` | **Không cảnh báo SQL injection qua giá trị này**. | JDBC parameterization. |
| `ORDER BY` nối input trước `prepareStatement` | **Cảnh báo** khi input chưa hạn chế. | Cấu trúc SQL vẫn bị kiểm soát. |
| `ORDER BY` chọn từ hai hằng qua allowlist | **Không cảnh báo cho luồng cấu trúc này** nếu logic được chứng minh. | Guard/hậu điều kiện. |
| Sink nằm trên đường `x > 0 && x < 0` | **Không cảnh báo đường không khả thi** nếu solver chứng minh được. | Path sensitivity/feasibility. |

**Không nhầm kiểm thử model với chạy thử ứng dụng**: một ca mô hình có thể kiểm tra liệu **analyzer phát cảnh báo theo kỳ vọng**, chưa chứng minh ứng dụng kết nối database thật hoặc tất cả thư viện hoạt động an toàn. Với ca SQL placeholder, cần giữ rõ rằng kết luận chỉ nói về **nguy cơ injection qua giá trị đã tham số hóa**.

### 13.2. Model có phải lúc nào cũng nên cố loại mọi cảnh báo không?

Không. Một model quá lạc quan như "API chưa biết không có side effects, trả dữ liệu clean" có thể làm kết quả đẹp hơn nhưng **không còn phản ánh đường dữ liệu thật**. Khi thiếu thông tin, mô hình bảo thủ có thể gán `Unknown` hoặc `MayTainted`, tạo thêm cảnh báo cần kiểm tra. Chi phí cảnh báo thừa nên được giảm bằng **mô hình chính xác hơn** thay vì **xóa nhãn taint vô điều kiện**.

Tính soundness luôn có phạm vi: một model được viết cho phiên bản thư viện cụ thể và một nhóm sink có thể không đúng khi dùng với implementation khác, plugin runtime hoặc lời gọi native chưa được phân tích.

## 14. Thí nghiệm Java độc lập: dữ liệu qua thư viện vẫn giữ nguồn gốc

Ví dụ sau **chỉ dùng JDK** và không cần kết nối database. Nó giúp quan sát một giá trị đầu vào đi qua `trim`, `toLowerCase`, `HashMap`, `StringBuilder`, sau đó trở thành **văn bản SQL nối chuỗi**. Chương trình **không thực thi SQL**; dòng in ra là dữ liệu minh họa để tự vẽ taint-flow graph.

```java
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

public class LibraryTaintDemo {
    static String normalize(String raw) {
        return raw.trim().toLowerCase(Locale.ROOT);
    }

    static String throughMap(String input) {
        Map<String, String> map = new HashMap<>();
        map.put("name", normalize(input));
        return map.get("name");
    }

    static String unsafeSqlText(String input) {
        StringBuilder sql = new StringBuilder(
                "SELECT id FROM users WHERE name = '");
        sql.append(throughMap(input));
        sql.append("'");
        return sql.toString();
    }

    static String allowedSort(String requested) {
        if ("id".equals(requested)) return "id";
        if ("name".equals(requested)) return "name";
        throw new IllegalArgumentException("invalid column");
    }

    public static void main(String[] args) {
        String userInput = args.length > 0 ? args[0] : "O'Reilly";
        String normalized = throughMap(userInput);

        System.out.println("Input: " + userInput);
        System.out.println("Normalized: " + normalized);
        System.out.println("Unsafe SQL text: " + unsafeSqlText(userInput));

        // Mô phỏng sự khác biệt giữa mẫu SQL và giá trị tham số.
        System.out.println("Prepared SQL template: "
                + "SELECT id FROM users WHERE name = ?");
        System.out.println("Bound value: " + normalized);

        // Một allowlist hữu hạn trả về hằng nội bộ.
        System.out.println("ORDER BY " + allowedSort("name"));
    }
}
```

Lưu thành `LibraryTaintDemo.java` trong thư mục học tập, sau đó chạy với JDK:

```bash
javac LibraryTaintDemo.java
java LibraryTaintDemo
```

Kết quả dự kiến với đầu vào mặc định:

```text
Input: O'Reilly
Normalized: o'reilly
Unsafe SQL text: SELECT id FROM users WHERE name = 'o'reilly'
Prepared SQL template: SELECT id FROM users WHERE name = ?
Bound value: o'reilly
ORDER BY name
```

Ký tự dấu nháy trong `O'Reilly` minh họa việc **ghép dữ liệu vào văn bản SQL có thể làm thay đổi cú pháp**. Không cần sử dụng payload độc hại để nhìn thấy khác biệt giữa "SQL text" và "tham số giá trị". **Lưu ý:** hai dòng `Prepared SQL template` và `Bound value` chỉ in một **mô phỏng**, không hề gọi JDBC; bảo đảm SQL injection trong ứng dụng thật phải đến từ việc sử dụng `PreparedStatement` đúng cách như phần 8.

### 14.1. Tự gắn nhãn cho từng bước

| Giá trị trong demo | Kết quả | Taint đối với SQL injection nếu input do bên ngoài kiểm soát |
| --- | --- | --- |
| `userInput` | Chuỗi ban đầu | `Untrusted` theo giả định bài tập. |
| `normalize(userInput)` | Chuỗi đã bỏ khoảng trắng/chuyển chữ thường | Vẫn `Untrusted` cho SQL text. |
| Giá trị trong `Map` key `name` | `normalized` | Vẫn phụ thuộc `userInput`. |
| `StringBuilder` sau `append` | Văn bản SQL có nội dung input | Có thể tạo nguy cơ tại SQL sink. |
| Hằng có `?` | SQL template | Cấu trúc cố định, dữ liệu input tách riêng. |
| `allowedSort("name")` | Hằng `"name"` | Được giới hạn bởi allowlist trong ví dụ. |

Nếu analyzer được cấu hình cho SQL injection, nó **nên** nhận diện nguy cơ tại một **lời gọi JDBC sink thực sự** nhận `unsafeSqlText(userInput)` từ source không tin cậy; demo chỉ in chuỗi nên việc một analyzer **không báo SQL injection ở `println`** không phải false negative của rule JDBC. Việc phân biệt **đường data-flow đến string** với **đường thực thi đến sink nguy hiểm** là điểm cần ghi nhớ.

## 15. Đọc và xử lý cảnh báo trong IDE, build và CI

Giả sử một công cụ đưa ra cảnh báo khái niệm:

```text
Rule: POTENTIAL_SQL_INJECTION
Source: WebRequest.getParameter("name")
Propagation: String.trim -> Map.put/get -> StringBuilder.append
Sink: Statement.executeQuery(sql)
Call path: Controller.handle -> Service.search -> Repository.find
Confidence: POTENTIAL
```

Đây là **log minh họa tự đặt**, không phải định dạng đầu ra của một sản phẩm cụ thể. Một triage có trách nhiệm phải xem liệu đường báo cáo tương ứng hành vi thật và **mô hình thư viện nào đã được dùng**.

### 15.1. Quy trình điều tra có thể lặp lại

| Bước | Câu hỏi | Bằng chứng cần tìm |
| --- | --- | --- |
| 1. Xác định source | Giá trị có thực sự đến từ phía không tin cậy theo threat model không? | Điểm vào HTTP, message, file, database, env. |
| 2. Kiểm tra propagation | Taint đi qua return, receiver, field hay collection? | Data-flow trace, summary của từng API. |
| 3. Xác định sink | API và **đối số/overload** nào đang bị báo? | Chữ ký `Statement`/`PreparedStatement`, vị trí SQL text. |
| 4. Đánh giá bảo vệ | Có parameterization, allowlist hoặc encoding phù hợp sink không? | Code guard, API binding, hợp đồng sanitizer đúng ngữ cảnh. |
| 5. Kiểm tra tính khả thi | Source và sink có đồng thời nằm trên một đường thực thi được không? | CFG, điều kiện nhánh, exception, witness. |
| 6. Kiểm tra độ phủ mô hình | Có lời gọi chưa phân giải, thư viện thiếu thân, native, reflection, timeout? | Classpath, model diagnostics, incomplete status. |
| 7. Kết luận | Lỗi cần sửa, false positive có chứng cứ hay vùng chưa kiểm tra? | Lý do rõ, bản build và phiên bản dependency. |

### 15.2. Dấu hiệu cho thấy cần sửa model trước khi sửa code

Nếu một cảnh báo SQL injection xuất hiện với **SQL template hằng và `PreparedStatement.setString` chuẩn**, hãy kiểm tra liệu analyzer có gán nhầm `setString` thành sink hay không. Không nên sửa code đã parameterized thành nối chuỗi chỉ để làm một rule im lặng.

Nếu nguy cơ rõ ràng từ `StringBuilder` đến `Statement.executeQuery` nhưng analyzer **không tìm thấy luồng**, hãy kiểm tra model propagation của builder và những method trung gian. Khi một class nằm trong JAR thiếu trong classpath hoặc plugin được nạp động, cần bổ sung **artifact, call graph model hoặc summary** trước khi suy ra code an toàn.

### 15.3. Đánh giá cùng một rule giữa IDE, build và CI

| Môi trường | Điều nên kiểm tra | Lý do |
| --- | --- | --- |
| **IDE** | Rule có được bật, analyzer có classpath đúng và hiểu wrapper mới viết không? | Phản hồi nhanh có thể chỉ chạy một phần các rule hoặc context. |
| **Build cục bộ** | Bộ phân tích dùng cùng dependency và thư viện mô hình hóa nào? | Phiên bản JAR khác có thể có signature/hiệu ứng khác. |
| **CI / pull request** | Rule version, taint configuration, summary tùy chỉnh, exit policy, baseline | Tránh "CI xanh" vì rule không chạy hoặc vùng phân tích bị cắt. |
| **Quét chuyên sâu** | Các đường qua plugin, reflection, native và thời gian xử lý | Phát hiện những luồng ngoài phạm vi quét nhanh. |

Một số công cụ hỗ trợ **custom taint model**, một số chỉ hỗ trợ danh sách source/sink, một số có sẵn model framework. **Không có định dạng cấu hình chung** cho mọi sản phẩm; khi triển khai phải đọc hướng dẫn đúng phiên bản tool. Thí nghiệm xác nhận bằng **ca an toàn và ca nguy hiểm** thường có giá trị hơn suy luận từ tên một tùy chọn.

### 15.4. Kết quả chưa hoàn tất khác chứng minh an toàn

```text
Analysis: INCOMPLETE
Unresolved library targets: 3
Unknown native summaries: 1
Truncated interprocedural paths: 12
Findings: 0
```

Một báo cáo như trên (minh họa) chỉ nói **chưa báo được finding trong phạm vi đã thực hiện**. Nó không chứng minh không tồn tại source–sink path trong các method chưa phân giải. Nếu kết quả được dùng làm điều kiện merge/deploy, chính sách CI nên **phân biệt** finding được xác nhận, cảnh báo cần xem và phân tích **incomplete/unknown**, thay vì coi mọi lượt `0 findings` đều là bằng chứng an toàn.

## 16. Các sai lầm thường gặp khi đọc library models

| Sai lầm | Vì sao sai | Nguyên tắc đúng |
| --- | --- | --- |
| "Dữ liệu đã `trim` nên không còn tainted." | `trim` chỉ đổi biểu diễn chuỗi. | Giữ nguồn gốc tới khi có bảo vệ phù hợp sink. |
| "Mọi `encode` đều là sanitizer." | Encoding khác nhau theo ngữ cảnh, nhiều loại có thể được giải mã lại. | Xác định kind và ngữ cảnh đích. |
| "Có `PreparedStatement` thì mọi SQL đều an toàn." | SQL text có thể đã nối input trước khi chuẩn bị. | Phân biệt SQL structure và bound parameters. |
| "Đã `requireNonNull` nên an toàn bảo mật." | Nullness không quyết định injection, quyền truy cập hay SSRF. | Phân tích đúng thuộc tính cần bảo đảm. |
| "Không có source model thì input được tin cậy." | Đó có thể chỉ là thiếu cấu hình. | Đối chiếu threat model và entry point. |
| "Không có source→sink trace thì không có lỗ hổng." | Có thể thiếu propagation, call graph hoặc dữ liệu qua native. | Xem log về unresolved calls/model coverage. |
| "Báo một luồng tainted đồng nghĩa đã có exploit." | Một đường theo xấp xỉ có thể không khả thi. | Xét PC, API cụ thể và bằng chứng. |
| "Chỉ cần model return, không cần heap." | `StringBuilder`, collection và mutable object truyền dữ liệu qua side effect. | Mô hình receiver/field/alias. |
| "Tên method trùng là cùng sink." | Overload, receiver và tham số có ngữ nghĩa khác nhau. | Match signature, parameter position và API contract. |
| "Model viết một lần dùng mọi phiên bản." | API và implementation/framework có thể thay đổi. | Versioning và regression tests. |

## 17. Bài tập tự kiểm tra về mô hình thư viện

Hãy thử xác định **source, các bước propagation, sink, tính khả thi của đường và biện pháp bảo vệ** trước khi mở đáp án. Các đoạn Java độc lập có thể cần đặt trong một class và thêm `import`/dependency thích hợp nếu thực hành bằng compiler.

### Bài 1 — Nhận diện source theo threat model

Một controller nhận `String input` từ tham số HTTP, còn một module khác đọc `System.getenv("APP_MODE")`. Có thể khẳng định mọi kết quả từ hai nguồn đều là dữ liệu độc hại không? Khi viết source model, thông tin về **ranh giới tin cậy** nào cần xác định?

### Bài 2 — Chuẩn hóa có làm mất nguồn gốc?

```java
String userInput = request.getParameter("name");
String normalized = userInput.trim().toLowerCase(Locale.ROOT);
String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";
statement.executeQuery(sql);
```

Giả sử `userInput` là source không tin cậy và đường thực thi đến sink. Những API nào là propagator? Có sanitizer phù hợp SQL injection chưa?

### Bài 3 — Dữ liệu đi qua `StringBuilder`

```java
StringBuilder out = new StringBuilder("WHERE name = '");
out.append(input).append("'");
String sql = "SELECT * FROM users " + out.toString();
```

Một analyzer chỉ truyền taint từ tham số vào **return của những hàm trả `String`** có đủ để nhận ra luồng qua builder không? Cần model những vị trí dữ liệu nào?

### Bài 4 — Phân tích collection theo key

```java
Map<String, String> map = new HashMap<>();
map.put("comment", userComment);
map.put("role", "viewer");
String role = map.get("role");
```

Nếu `userComment` là source, `role` có thực sự tainted trong ví dụ không? Vì sao một model gán taint cho cả container có thể báo sai?

### Bài 5 — JDBC và tham số hóa

```java
String sql = "SELECT id FROM users WHERE name = ?";
PreparedStatement query = connection.prepareStatement(sql);
query.setString(1, userInput);
ResultSet rows = query.executeQuery();
```

Với `userInput` không tin cậy, có nên cảnh báo SQL injection **chỉ vì** nó được truyền vào `setString` không? Điều kiện nào khiến kết luận thay đổi?

### Bài 6 — Ghép cấu trúc SQL trước `prepareStatement`

```java
String sql = "SELECT id FROM users ORDER BY " + userSort;
PreparedStatement query = connection.prepareStatement(sql);
```

Nếu `userSort` do client kiểm soát, vì sao `PreparedStatement` chưa đủ bảo vệ? Nêu một phương pháp xử lý phù hợp với tập tên cột hữu hạn.

### Bài 7 — Phân biệt sanitizer và validator

```java
static String check(String input) {
    if (input == null) throw new IllegalArgumentException();
    return input.trim();
}
```

Hợp đồng của hàm bảo đảm điều gì khi trả về bình thường? Nó có khử nguy cơ SQL injection nếu kết quả được nối vào câu SQL không?

### Bài 8 — URL form encoding có giúp SQL không?

```java
String encoded = URLEncoder.encode(input, StandardCharsets.UTF_8);
```

Có thể gắn `encoded` là `CleanFor(SQL_VALUE)` chỉ nhờ lời gọi trên không? Vì sao một sanitizer cần **ngữ cảnh sink cụ thể**?

### Bài 9 — Missing model khác đường không khả thi

Một analyzer không tìm thấy thân `Plugin.process(input)` và do đó không thấy `Statement.executeQuery` nằm trong plugin. Kết quả "0 SQL injection findings" có chứng minh ứng dụng an toàn không? Cần kiểm tra yếu tố nào trước khi tin kết quả?

### Bài 10 — Điều kiện đường đi mâu thuẫn

```java
static void run(Statement statement, String input, int access)
        throws SQLException {
    if (access <= 0) return;
    if (access < 0) {
        statement.executeQuery("SELECT * FROM users WHERE name = '" + input + "'");
    }
}
```

Giả sử `input` là source; model JDBC nhận diện sink đúng. Có nên khẳng định **đường đó thực sự tới sink** không? Viết path condition.

### Bài 11 — Dữ liệu không tin cậy lưu trong database

Một ứng dụng ghi nội dung nhận từ người dùng vào cơ sở dữ liệu; một job khác đọc field đó từ `ResultSet` rồi chèn vào HTML output. Nếu model chỉ đánh dấu tham số HTTP ở service thứ nhất, chuyện gì có thể xảy ra? Cần suy nghĩ gì về **second-order taint flow**?

### Bài 12 — Kiểm thử mô hình sau khi thêm custom wrapper

```java
static String wrap(String userInput) {
    return "prefix:" + userInput;
}
```

Một thư viện ứng dụng có `wrap()` và kết quả được truyền đến sink. Hãy đề xuất **một ca nguy hiểm và một ca an toàn** để kiểm tra model về việc `wrap` bảo toàn taint. Vì sao chỉ kiểm tra ca nguy hiểm là chưa đủ?

### Bài 13 — Khi analyzer trả `UNKNOWN`

Một lượt quét có `0 findings`, nhưng log cho biết ba reflective targets chưa phân giải, hai phương thức native thiếu summary và một số đường bị timeout. Có thể coi đây là chứng minh không có data-flow vulnerability không? Nên mô tả kết quả thế nào?

### Bài 14 — Taint kind và khả năng bảo vệ từng thuộc tính

Một `String` đã được kiểm tra không `null`, có độ dài tối đa 32 và được URL-form-encode. Nó được dùng làm **giá trị của một SQL query nối chuỗi**. Những bước bảo vệ đã có kiểm tra những thuộc tính gì? Cần làm gì để xử lý SQL injection qua giá trị ấy?

<details>
<summary>Đáp án và diễn giải</summary>

1. Không. "Untrusted" nghĩa là dữ liệu **có thể bị tác động từ ngoài theo threat model**, không phải luôn độc hại. Cần biết client nào kiểm soát HTTP, ai sửa biến môi trường, môi trường deploy và loại sink đang xét.
2. `trim()`, `toLowerCase()` và phép nối chuỗi là các propagator; `executeQuery(sql)` là SQL sink. Không có tham số hóa hay cơ chế SQL-specific phù hợp nên vẫn có nguy cơ nếu đường tới sink khả thi.
3. Không đủ. Cần model `append` **sửa trạng thái nội dung của receiver**, return của `append` có thể alias receiver, và `toString()` lấy taint từ nội dung builder sang `String` kết quả.
4. Theo những thao tác đã hiển thị và không có alias/side effect khác, `role` bằng hằng `"viewer"` và không phụ thuộc `userComment`. Model key-insensitive gộp taint toàn Map có thể gây false positive.
5. Không. Với SQL template hằng và placeholder dùng đúng cho **giá trị tham số**, `setString` là cơ chế truyền giá trị an toàn đối với SQL injection qua vị trí ấy. Nếu SQL text được nối từ input ở vị trí khác hoặc dùng API sai ngữ nghĩa, cần phân tích phần đó riêng.
6. `userSort` đã ảnh hưởng **cấu trúc SQL** trước khi chuẩn bị statement; `?` không thay trực tiếp tên cột/keyword. Dùng allowlist ánh xạ input sang những **tên cột hằng** được ứng dụng cho phép.
7. Hàm bảo đảm `input != null` khi trả bình thường và trả chuỗi đã `trim`. Nó **không** tạo SQL sanitizer; kết quả vẫn phụ thuộc dữ liệu từ input và cần parameterization cho giá trị SQL.
8. Không. URL-form-encoding chỉ áp dụng cho cách biểu diễn dữ liệu của biểu mẫu URL, không bảo đảm SQL syntax an toàn. Sanitizer phải phù hợp **loại nguy cơ, vị trí và cách dữ liệu được diễn giải** tại sink.
9. Không. Cần xác minh plugin class/JAR có trong classpath, mô hình reflective call có biết đích không, summary plugin và đường thực thi có tới SQL sink không. `unknown target` không phải `UNSAT`.
10. Không. Đường tới sink cần `access > 0 ∧ access < 0`, là mâu thuẫn trên cùng giá trị `int`, nên không khả thi trong mã đã cho. Một cảnh báo nếu có cần xem lại path sensitivity/feasibility, không nhất thiết model JDBC sai.
11. Có thể bỏ sót dữ liệu nguồn ở job thứ hai vì source ở HTTP request không còn hiển thị. Cần mô hình hóa nguồn gốc dữ liệu lưu trữ, field/taint trong database hoặc coi những field đã cho phép bên ngoài ghi là source theo threat model của job đọc.
12. Ca nguy hiểm: source tainted → `wrap(userInput)` → nối SQL → `Statement.executeQuery`, kỳ vọng cảnh báo. Ca an toàn: `wrap("constant")` hoặc giá trị output được đưa vào SQL **qua placeholder**, kỳ vọng không cảnh báo cho nguy cơ giá trị SQL. Cần cả hai để phát hiện model **bỏ sót** và model **lan truyền/báo quá rộng**.
13. Không. Phải ghi `INCOMPLETE/UNKNOWN`: chưa báo finding ở những đường đã xét, còn reflective/native calls và những đường chưa phân tích. Cần bổ sung artifact/model hoặc quét thêm trước khi kết luận mạnh hơn.
14. Đã kiểm tra nullness, độ dài và biến đổi cách biểu diễn theo URL form. Chưa chứng minh an toàn SQL injection khi nối vào SQL text. Cần dùng `PreparedStatement` với placeholder và setter phù hợp để truyền **giá trị**, không ghép nó vào cấu trúc SQL.

</details>

## 18. Tổng kết: hiểu API đúng mới theo dõi dữ liệu đúng

**Library model** là cầu nối giữa **call graph/CFG của Java** và **ngữ nghĩa dữ liệu đi qua API**. Với taint analysis, nó phải chỉ đúng **đâu là source, sink, propagator, sanitizer, validator**, đồng thời mô tả luồng qua **return, receiver, heap, collection, alias và callback**. Mô hình thiếu có thể làm mất đường source–sink; mô hình quá rộng có thể báo sai; mô hình sanitizer sai ngữ cảnh có thể tạo false negative nguy hiểm.

Khi đánh giá một cảnh báo, đừng chỉ hỏi "dữ liệu đã được lọc hay chưa?". Hãy hỏi **dữ liệu do ai kiểm soát, đi qua những API nào, các API thực sự bảo đảm điều gì, và sink sẽ diễn giải dữ liệu trong ngữ cảnh nào?** `String.trim`, `URLEncoder`, kiểm tra `null`, SQL parameterization và allowlist đều giải quyết những thuộc tính khác nhau. Không có một nhãn `Clean` tổng quát thay thế được suy luận theo loại nguy cơ.

Trong IDE, build và CI, kết luận đáng tin phụ thuộc **model đúng phiên bản thư viện, classpath đầy đủ, đường gọi khả thi và thông tin về các vùng chưa kiểm tra**. Khi thấy false positive, hãy kiểm tra model container, sanitizer và path condition; khi không thấy lỗi ở một luồng nguy hiểm, hãy kiểm tra source, propagation, sink, callback và unknown target. **Không phát hiện cảnh báo** không tự chứng minh không có lỗ hổng nếu mô hình thư viện còn khoảng trống.
