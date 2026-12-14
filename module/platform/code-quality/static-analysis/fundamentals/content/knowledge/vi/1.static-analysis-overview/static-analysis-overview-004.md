# Từ đoạn mã đến mô hình, luật kiểm tra và kết quả chẩn đoán

Một công cụ phân tích tĩnh không cần chạy ứng dụng để tìm một số vấn đề trong mã nguồn. Công cụ đọc mã nguồn Java hoặc bytecode, xây dựng các mô hình đủ để suy luận, áp dụng các luật kiểm tra rồi trả về **kết quả chẩn đoán** (diagnostic/finding). Hiểu được chuỗi xử lý này giúp lập trình viên giải thích vì sao có cảnh báo, đánh giá độ tin cậy và sửa đúng nguyên nhân.

Bài học thuộc phần **Tổng quan** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Trọng tâm là cách thông tin đi từ mã Java sang mô hình cú pháp, luồng điều khiển, luồng dữ liệu, luật phát hiện lỗi và cảnh báo. Đây là nền tảng để học sâu hơn về diễn giải trừu tượng, nhận diện nguy cơ bảo mật, false positive và tích hợp công cụ phân tích vào IDE, build, CI.

## 1. Bức tranh tổng thể: công cụ thực sự làm gì?

~~~mermaid
flowchart TD
    A["Mã nguồn Java (.java)"] --> B["Phân tích cú pháp, tên, kiểu"]
    X["Bytecode Java (.class/.jar)"] --> Y["Đọc lệnh và metadata bytecode"]
    B --> M["Biểu diễn nội bộ: AST/IR, ký hiệu, lời gọi"]
    Y --> M
    M --> C["Mô hình luồng điều khiển (CFG)"]
    C --> D["Phân tích luồng dữ liệu / diễn giải trừu tượng"]
    M --> R["Bộ luật kiểm tra"]
    D --> R
    R --> E["Finding: vị trí, quy tắc, bằng chứng, mức độ"]
    E --> F["IDE / báo cáo build / CI / bảng điều khiển"]
~~~

> Đây là **sơ đồ khái niệm**. Mỗi công cụ chọn một tập mô hình và luật khác nhau; không phải công cụ nào cũng xây dựng đầy đủ mọi mô hình, và không phải mọi luật đều cần phân tích luồng dữ liệu.

| Giai đoạn | Đầu ra hoặc thông tin chính | Câu hỏi công cụ có thể trả lời |
| --- | --- | --- |
| Đọc mã và phân tích cú pháp | Token, cây cú pháp trừu tượng (AST) | Có câu `if`, lời gọi phương thức hoặc phép gán nào? |
| Phân giải tên và kiểu | Biến, phạm vi, kiểu, phương thức được tham chiếu | `name.trim()` gọi phương thức của đối tượng nào? |
| Mô hình hóa điều khiển | Đồ thị luồng điều khiển (CFG), cạnh rẽ nhánh và kết thúc | Có đường đi nào đến lời gọi này khi `name == null`? |
| Mô hình hóa giá trị | Trạng thái trừu tượng ở từng điểm, quan hệ nguồn–đích dữ liệu | Biến có thể `null`? Dữ liệu ngoài có thể đến truy vấn SQL? |
| Áp dụng luật | Điều kiện của luật được thỏa hoặc có nguy cơ bị vi phạm | Có thể phát sinh `NullPointerException` hoặc SQL injection? |
| Tạo chẩn đoán | Vị trí, mã luật, thông điệp, mức độ, đôi khi đường đi và cách sửa | Lập trình viên cần kiểm chứng và thay đổi đoạn mã nào? |

**Mô hình** là dạng thông tin đã được tổ chức để suy luận; **luật** định nghĩa mẫu hoặc điều kiện đáng nghi; **chẩn đoán** là nhận xét cụ thể khi luật áp dụng vào một vị trí mã. Ba khái niệm này liên quan nhưng không đồng nghĩa.

## 2. Một ví dụ Java đi qua toàn bộ chuỗi

Xét phương thức sau. Nó có vẻ đã kiểm tra `null`, nhưng nhánh `null` chỉ ghi log rồi tiếp tục.

~~~java
public final class GreetingService {
    public String greet(String name) {
        if (name == null) {
            System.out.println("Thiếu tên");
        }
        return "Xin chào, " + name.trim();
    }
}
~~~

### Bước 1: từ văn bản đến cấu trúc cú pháp

Trình phân tích cú pháp nhận ra một khai báo lớp, một phương thức trả về `String`, một câu `if` với điều kiện so sánh `name == null`, một lời gọi `println` và một câu `return` chứa lời gọi `name.trim()`. AST giúp luật truy cập đúng các thành phần này mà không phải tìm chuỗi ký tự thuần túy.

Phân giải kiểu cho biết `name` là tham số kiểu `String`, `trim()` là phương thức của `String` và lời gọi có đối tượng nhận (receiver) là `name`. Điều này quan trọng vì kiểm tra `null` áp dụng cho đối tượng nhận lời gọi, không đơn thuần cho sự xuất hiện của từ `trim`.

### Bước 2: dựng các đường thực thi có thể xảy ra

Đồ thị luồng điều khiển (control-flow graph, **CFG**) biểu diễn các khối lệnh và cạnh chuyển giữa chúng:

~~~mermaid
flowchart TD
    A["Vào greet(name)"] --> B{"name == null?"}
    B -->|Đúng| C["println: Thiếu tên"]
    B -->|Sai| D["Không ghi log"]
    C --> E["Nối hai nhánh"]
    D --> E
    E --> F["name.trim()"]
    F --> G["return"]
~~~

Với `name == null`, chương trình **vẫn có đường đi** qua `println` tới `name.trim()`. Một câu kiểm tra chỉ làm thay đổi hành vi nếu nhánh đó có hành động thích hợp, chẳng hạn `return` hoặc `throw`, hoặc gán giá trị an toàn cho biến trước khi sử dụng.

### Bước 3: theo dõi trạng thái trừu tượng của biến

Thay vì thử mọi giá trị `String` có thể có, bộ phân tích luồng dữ liệu có thể dùng miền trừu tượng nhỏ:

- **NULL**: chắc chắn là `null` trên đường đang xét.
- **NON_NULL**: chắc chắn khác `null`.
- **MAYBE_NULL**: có thể là `null` hoặc khác `null`.

Đây là một cách đơn giản hóa để học; miền trạng thái và ý nghĩa chi tiết thay đổi theo công cụ.

| Điểm trong chương trình | Trạng thái của `name` | Lý do |
| --- | --- | --- |
| Đầu phương thức | MAYBE_NULL | Chưa có hợp đồng hay kiểm tra bảo đảm khác `null`. |
| Nhánh `name == null` đúng | NULL | Điều kiện nhánh đã thu hẹp khả năng. |
| Nhánh `name == null` sai | NON_NULL | Nhánh sai loại trừ `null`. |
| Sau khi hai nhánh nhập lại | MAYBE_NULL | Cả hai đường đi đều tới đây và không đổi `name`. |
| Lúc gọi `name.trim()` | MAYBE_NULL | Có đường đi khiến receiver bằng `null`. |

Việc kết hợp thông tin tại điểm nhập nhánh thường gọi là **join/merge**. Bộ phân tích thực tế còn tính trạng thái qua vòng lặp, ngoại lệ và lời gọi phương thức; có thể dùng diễn giải trừu tượng (abstract interpretation) để lặp đến khi trạng thái ổn định. Phân tích vẫn có giới hạn về độ chính xác và chi phí tính toán.

### Bước 4: áp dụng luật kiểm tra

Một luật minh họa, đặt mã giả `NULL_DEREFERENCE`, có thể được diễn đạt:

~~~text
Tại một lời gọi receiver.method(...):
    lấy trạng thái null của receiver tại điểm gọi
    nếu trạng thái chứa khả năng NULL:
        phát cảnh báo nguy cơ dereference null
        kèm vị trí lời gọi và đường đi liên quan (nếu tính được)
~~~

Đây là **mã luật minh họa**, không phải mã định danh hoặc thuật toán của một sản phẩm cụ thể. Luật này cần kết quả phân tích giá trị; trái lại, một luật định dạng hoặc đặt tên biến có thể chỉ cần AST và thông tin cú pháp.

### Bước 5: tạo chẩn đoán cho người viết mã

Ví dụ báo cáo được chuẩn hóa để dễ đọc:

~~~text
GreetingService.java:6  warning  NULL_DEREFERENCE
Có thể gọi name.trim() khi name == null.
Đường đi khả thi: name == null -> println(...) -> name.trim().
Gợi ý: kết thúc nhánh null hoặc tạo giá trị không null trước khi gọi trim().
~~~

Một finding thường có **vị trí** (file, dòng, đôi khi cột), **quy tắc/mã cảnh báo**, **thông điệp** và **mức độ**. Tùy công cụ, kết quả còn có dấu vết đường đi (path/trace), dữ liệu liên quan, mức tin cậy hoặc gợi ý khắc phục. Tên mức độ và mã luật phụ thuộc bộ quy tắc, không nên xem ví dụ trên là đầu ra nguyên văn của công cụ cụ thể.

Sửa nguyên nhân bằng cách bảo đảm không thể đi tiếp với `name == null`:

~~~java
public final class GreetingService {
    public String greet(String name) {
        if (name == null) {
            throw new IllegalArgumentException("name không được null");
        }
        return "Xin chào, " + name.trim();
    }
}
~~~

Sau `throw`, đường đi có `name == null` đã kết thúc; tại `name.trim()`, `name` chắc chắn khác `null` theo luồng điều khiển bình thường. Đây là thay đổi hành vi thực sự, chứ không chỉ làm im cảnh báo.

## 3. Mỗi loại mô hình có thế mạnh riêng

### AST và thông tin ngữ nghĩa

AST biểu diễn cấu trúc biểu thức và câu lệnh; bảng ký hiệu/kiểu giúp biết một tên đang trỏ đến khai báo nào. Nhờ đó công cụ có thể tìm mẫu mã đáng nghi, API không nên dùng hoặc quy tắc định dạng. Tuy nhiên, chỉ quan sát AST chưa chắc xác định được một biến có giá trị gì tại **từng đường đi**.

### CFG và luồng điều khiển

CFG làm rõ thứ tự thực thi khả dĩ, rẽ nhánh, vòng lặp, `return`, `throw` và các cạnh ngoại lệ mà công cụ có hỗ trợ. CFG giúp phát hiện mã không thể tới, kiểm tra trước khi dùng và các điều kiện khiến lỗi xuất hiện. Một CFG chỉ cho biết đường đi, còn trạng thái biến trên từng đường thường cần phân tích luồng dữ liệu.

### Luồng dữ liệu, lời gọi và taint

Phân tích luồng dữ liệu theo dõi thông tin như `nullness`, biến đã khởi tạo hay chưa, giá trị hằng hoặc tài nguyên đã đóng. Đồ thị lời gọi (call graph) giúp theo dõi tác động qua phương thức; chất lượng phụ thuộc khả năng giải quyết gọi động và thư viện ngoài.

**Taint analysis** là một dạng theo dõi dòng dữ liệu đáng tin cậy/chưa tin cậy:

- **Source**: nơi nhận dữ liệu cần coi là không tin cậy, ví dụ tham số HTTP.
- **Propagation**: phép gán, nối chuỗi, truyền tham số làm dữ liệu tiếp tục mang trạng thái `tainted`.
- **Sink**: thao tác nhạy cảm như thực thi SQL, lệnh hệ điều hành hoặc dựng HTML.
- **Sanitizer/biện pháp bảo vệ**: thao tác được bộ phân tích nhận biết là làm cho kiểu sử dụng ở sink trở nên an toàn.

Ví dụ, giả sử `username` đến từ một yêu cầu HTTP:

~~~java
String findName(Connection conn, String username) throws SQLException {
    String sql = "SELECT name FROM users WHERE username = '" + username + "'";
    try (Statement stmt = conn.createStatement();
         ResultSet rs = stmt.executeQuery(sql)) {
        return rs.next() ? rs.getString("name") : null;
    }
}
~~~

Ở đây, dữ liệu đầu vào được nối trực tiếp vào câu SQL rồi chuyển tới `executeQuery`. Nếu công cụ được cấu hình để nhận diện nguồn dữ liệu ngoài và sink tương ứng, nó có thể tạo finding về **nguy cơ SQL injection**. Bản thân việc nhận một tham số phương thức chưa đủ để mọi công cụ tự khẳng định tham số đó đến từ HTTP.

Biện pháp sửa thích hợp là dùng truy vấn có tham số, tách dữ liệu khỏi cú pháp SQL:

~~~java
String findName(Connection conn, String username) throws SQLException {
    String sql = "SELECT name FROM users WHERE username = ?";
    try (PreparedStatement stmt = conn.prepareStatement(sql)) {
        stmt.setString(1, username);
        try (ResultSet rs = stmt.executeQuery()) {
            return rs.next() ? rs.getString("name") : null;
        }
    }
}
~~~

Khi đọc cảnh báo bảo mật, hãy truy lại **source → propagation → sink** và kiểm tra biện pháp bảo vệ thực tế. Không nên mặc định mọi phép kiểm tra chuỗi đều là sanitizer: việc an toàn còn phụ thuộc sink, loại dữ liệu và cách xử lý.

### Phân tích trên bytecode

Một số công cụ Java đọc bytecode `.class` hoặc `.jar` thay vì phân tích trực tiếp `.java`. Bytecode chứa lệnh, thông tin kiểu và tham chiếu cần thiết cho nhiều phân tích, nên vẫn có thể phát hiện các hành vi đáng nghi. Nhưng một số chi tiết về biểu thức nguồn, chú thích, tên biến cục bộ hay vị trí dòng có thể thiếu hoặc thay đổi theo tùy chọn biên dịch và metadata đi kèm. Vì vậy một cảnh báo bytecode có thể ánh xạ ngược về mã nguồn ở mức độ chính xác khác nhau.

## 4. Từ luật kiểm tra đến một finding có ích

Một luật thực tế thường kết hợp các thành phần sau:

| Thành phần | Câu hỏi cần đặt ra |
| --- | --- |
| Đối tượng kiểm tra | Luật áp dụng vào biểu thức, phương thức, kiểu hay dòng dữ liệu nào? |
| Tiền điều kiện | Phải có kiểu dữ liệu, API, annotation hoặc bối cảnh nào? |
| Điều kiện kích hoạt | Mẫu cú pháp hay trạng thái phân tích nào là đáng nghi? |
| Bằng chứng | Dòng nào, nhánh nào, nguồn/sink nào giải thích kết luận? |
| Mức độ và thông điệp | Mức ảnh hưởng là gì, người đọc cần hiểu vấn đề nào? |
| Cách xử lý | Thay đổi nào loại bỏ nguyên nhân, và kiểm chứng lại ra sao? |

Các luật có độ phức tạp khác nhau:

1. **Dựa vào mẫu cú pháp**: ví dụ phát hiện một dạng câu lệnh/API cần rà soát.
2. **Dựa vào ký hiệu và kiểu**: phân biệt các phương thức cùng tên nhưng thuộc kiểu khác nhau.
3. **Dựa vào CFG/trạng thái**: ví dụ dereference một tham chiếu có thể `null`.
4. **Dựa vào dòng dữ liệu liên phương thức**: ví dụ dữ liệu ngoài đi qua nhiều hàm đến một sink nguy hiểm.

Càng cần nhiều bối cảnh, luật càng có khả năng phát hiện vấn đề phức tạp nhưng chi phí phân tích cũng có thể cao hơn. Công cụ thường giới hạn độ sâu phân tích, sử dụng mô hình thư viện hoặc đưa ra xấp xỉ.

## 5. Đọc cảnh báo đúng cách: từ báo cáo về lại đường đi

Không nên chỉ dựa vào nhãn `warning`, `error` hoặc con số mức độ. Một finding là **giả thuyết có bằng chứng do công cụ cung cấp**, cần đối chiếu với mã và điều kiện thực thi:

1. **Xác định vị trí và luật:** đọc dòng bị đánh dấu, mã luật, mô tả đầy đủ. Dòng báo lỗi có thể là **sink/nơi phát tác**, còn nguồn gốc nằm trước đó.
2. **Dựng lại đường đi:** tìm nhánh, phép gán, lời gọi có thể đưa trạng thái nguy hiểm đến vị trí báo cáo.
3. **Kiểm tra hợp đồng:** tham số có được bảo đảm non-null? Dữ liệu có thực sự đến từ đầu vào ngoài? Công cụ có biết annotation, framework và các hàm bảo vệ đang dùng không?
4. **Đánh giá tác động:** một NPE khả thi trong đường đi thường gặp khác với một đường đi chỉ xảy ra dưới giả định rất hiếm; mức độ ưu tiên còn phụ thuộc môi trường vận hành.
5. **Sửa và chạy lại:** thay đổi hành vi để loại bỏ đường gây lỗi, bổ sung kiểm thử khi thích hợp; xem finding đã hết và có phát sinh vấn đề khác không.

**False positive** xảy ra khi công cụ cảnh báo nhưng trong bối cảnh thực tế không có lỗi. Ví dụ, hợp đồng của một thư viện bảo đảm `name` luôn khác `null`, nhưng bộ phân tích không biết hợp đồng đó nên vẫn xem `name` có thể `null`. Ngược lại, **false negative** là lỗi thật nhưng công cụ bỏ sót, chẳng hạn không theo dõi được đường dữ liệu đi qua lời gọi phản chiếu (reflection) hoặc thư viện chưa được mô hình hóa.

Giảm false positive bằng cách làm rõ hợp đồng, cấu hình đúng model nguồn/sink, cung cấp annotation phù hợp hoặc chỉnh phạm vi luật nếu có cơ sở. Chỉ bỏ qua cảnh báo (suppress) khi đã kiểm chứng và ghi rõ lý do; bỏ qua hàng loạt có thể che khuất lỗi thật. Cũng không nên hiểu việc **không có finding** là chương trình chắc chắn an toàn.

## 6. Kết quả phân tích đi đâu trong quy trình Java?

Cùng một finding có thể xuất hiện dưới gạch chân trong **IDE**, trong báo cáo của **build** hoặc trên **CI**. Đội phát triển cần thống nhất cách xuất báo cáo, mức độ nào khiến build thất bại, cách phân loại finding mới và người chịu trách nhiệm xử lý. Công cụ thiên về quy tắc cú pháp, công cụ phân tích bytecode và công cụ có phân tích bảo mật có thể cho ra các tập finding khác nhau trên cùng một dự án.

Một luồng xử lý thực tế là: **viết mã → chạy phân tích cục bộ → xem bằng chứng và sửa → chạy lại build/CI → theo dõi finding còn tồn đọng**. Tích hợp vào quy trình giúp cảnh báo được nhìn thấy đúng lúc; việc chọn ngưỡng chặn build và ngoại lệ cần dựa trên độ tin cậy của luật cùng mức độ rủi ro của hệ thống.

## 7. Tự kiểm tra hiểu biết

**Tình huống A.** Một phương thức có `if (value == null) { log.warn("missing"); }` rồi gọi `value.length()`. Câu `if` đã bảo đảm an toàn chưa? **Chưa**: cả nhánh ghi log lẫn nhánh không ghi log đều đến được lời gọi; ở điểm nhập nhánh, `value` vẫn có thể `null`.

**Tình huống B.** Một luật thấy chuỗi người dùng đến `Statement.executeQuery` bằng phép nối chuỗi. Nên xem gì trước khi quyết định? **Nguồn dữ liệu**, cách truyền qua các phép gán/hàm, sink thực tế và cơ chế tham số hóa hoặc bảo vệ đang dùng; thông điệp cuối chỉ là điểm bắt đầu để lần theo bằng chứng.

**Tình huống C.** Công cụ không báo lỗi trên một đoạn code sử dụng reflection. Có thể kết luận code an toàn không? **Không**: độ bao phủ của phân tích phụ thuộc mô hình và khả năng theo dõi lời gọi động.

**Tình huống D.** Cảnh báo xuất hiện ở file `.java` nhưng công cụ phân tích `.class`. Điều đó có mâu thuẫn không? **Không**: công cụ có thể dùng metadata của bytecode để ánh xạ kết quả về vị trí nguồn, dù độ chi tiết phụ thuộc thông tin biên dịch.

**Điểm cần nhớ:** Mã nguồn/bytecode cung cấp dữ liệu đầu vào; AST, CFG và trạng thái luồng dữ liệu cung cấp cơ sở suy luận; luật xác định vấn đề cần tìm; finding trình bày kết luận cùng bằng chứng để người viết mã có thể kiểm chứng và khắc phục.
