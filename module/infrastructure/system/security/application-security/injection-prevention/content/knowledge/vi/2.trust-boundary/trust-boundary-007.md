# Input từ database: dữ liệu đã lưu vẫn phải vượt qua trust boundary

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao dữ liệu đọc từ database không tự động trở thành dữ liệu đáng tin cậy.
2. Nhận diện ranh giới tin cậy khi một giá trị được lấy từ database rồi đưa vào SQL, NoSQL, HTML, câu lệnh hệ điều hành, template hoặc ngữ cảnh của mô hình ngôn ngữ.
3. Phân tích cơ chế **second-order injection**: dữ liệu nguy hiểm được lưu ở một thời điểm, nhưng chỉ phát huy tác động khi được sử dụng ở thời điểm khác.
4. Chọn biện pháp xử lý phù hợp với từng nơi tiêu thụ dữ liệu (sink) và kiểm thử đường đi từ lúc lưu đến lúc sử dụng.

Bài thuộc chương **Trust boundary** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Trọng tâm là phòng chống injection khi dữ liệu không tin cậy bị diễn giải thành truy vấn, lệnh hoặc cú pháp thực thi. Các kỹ thuật tham số hóa truy vấn, kiểm tra cấu trúc, output encoding và giới hạn đặc quyền phải được đặt đúng tại nơi dữ liệu đi qua ranh giới tin cậy.

## 1. Vì sao database không phải là bằng chứng dữ liệu an toàn?

Database thường nằm trong mạng nội bộ, được ứng dụng truy cập bằng tài khoản dịch vụ và có cơ chế phân quyền. Những thuộc tính ấy giúp bảo vệ **hệ thống lưu trữ**, nhưng không bảo đảm rằng **mọi giá trị đang lưu** đều an toàn cho mọi ngữ cảnh sử dụng.

Một trường dữ liệu có thể xuất phát từ:

- Bình luận, tên hiển thị, địa chỉ, tên tệp hoặc bộ lọc báo cáo do người dùng nhập.
- Dữ liệu đồng bộ từ đối tác, API bên ngoài, CSV/Excel hoặc hệ thống cũ.
- Dữ liệu được một dịch vụ khác ghi vào cùng database, hàng đợi, bảng staging hay bảng tổng hợp.
- Bản ghi do quản trị viên chỉnh sửa, quá trình migration hoặc job ETL tạo ra.
- Dữ liệu từng hợp lệ ở ngữ cảnh ban đầu nhưng được tái sử dụng trong ngữ cảnh có quy tắc cú pháp khác.

Ví dụ, tên sản phẩm chứa dấu nháy đơn hoàn toàn hợp lệ khi được lưu dưới dạng chuỗi. Vấn đề chỉ xuất hiện nếu hệ thống báo cáo lấy tên đó ra và nối trực tiếp vào câu SQL. Database đã lưu đúng dữ liệu; lỗi nằm ở chỗ chương trình **biến dữ liệu thành một phần cú pháp truy vấn**.

**Trust boundary** trong tình huống này là nơi dữ liệu chuyển từ miền được phép chứa nội dung tùy ý sang miền mà một thành phần khác sẽ diễn giải nội dung đó theo ngữ pháp có quyền thực thi: SQL parser, trình duyệt, shell, template engine, bộ máy truy vấn NoSQL hay agent AI.

~~~mermaid
flowchart LR
    A["Người dùng / đối tác / ETL"] --> B[Database]
    B --> C["Ứng dụng hoặc background job"]
    C --> D{"Dữ liệu được dùng làm gì?"}
    D --> E["SQL / NoSQL query"]
    D --> F["HTML / DOM / template"]
    D --> G["Lệnh OS / công cụ"]
    D --> H["Ngữ cảnh LLM / log"]
    E --> I["Tách dữ liệu khỏi cú pháp"]
    F --> J["Encoding và API phù hợp"]
    G --> K["Tham số riêng, không dùng shell"]
    H --> L["Giới hạn quyền và diễn giải"]
~~~

Sơ đồ cho thấy việc đọc thành công từ database chỉ hoàn tất một bước của luồng dữ liệu. Mỗi đường đi từ ứng dụng đến nơi sử dụng cuối đều có ranh giới riêng cần bảo vệ.

## 2. Phân biệt nguồn dữ liệu, mức độ tin cậy và nơi tiêu thụ

Để đánh giá một trường từ database, cần hỏi ba câu:

**Ai có thể tạo hoặc thay đổi giá trị?** Đó có thể là người dùng trực tiếp, đối tác, dịch vụ nội bộ, tác vụ đồng bộ hoặc người có quyền quản trị. Dữ liệu từ một dịch vụ nội bộ cũng có thể đã mang theo nội dung do bên ngoài nhập.

**Giá trị đã trải qua những biến đổi nào?** Dữ liệu có thể được encode, decode, chuẩn hóa, ghép chuỗi, sao chép, khôi phục từ bản sao lưu hoặc chuyển sang định dạng JSON. Biến đổi định dạng không đồng nghĩa với việc loại bỏ nguy cơ.

**Giá trị sẽ được dùng ở đâu?** Một chuỗi an toàn để hiển thị bằng thuộc tính textContent vẫn có thể nguy hiểm khi dùng làm đoạn SQL, đối số của shell, URL hoặc nội dung được template engine biên dịch.

| Giá trị lấy từ database | Được đưa vào | Rủi ro khi sử dụng sai | Biện pháp chính |
|---|---|---|---|
Tên người dùng, nhãn sản phẩm | Câu SQL mới | SQL injection ở lần sử dụng thứ hai | Prepared statement / bind parameter |
Đối tượng JSON lưu cho bộ lọc | Truy vấn NoSQL | Toán tử truy vấn không được phép như $ne, $where | Xác thực schema, chỉ xây query từ trường cho phép |
Bình luận, mô tả, hồ sơ | HTML hoặc DOM | Stored XSS | Output encoding theo ngữ cảnh, textContent, sanitization khi cần HTML |
Đường dẫn tệp, tên tác vụ | Shell hoặc chương trình ngoài | Command injection, thao tác sai tệp | API không qua shell, tách arguments, xác minh đường dẫn |
Chuỗi mẫu do người dùng lưu | Template engine | Template injection, thực thi biểu thức | Template cố định và dữ liệu thuần, giới hạn người được sửa template |
Tài liệu tìm kiếm / tri thức | Prompt hoặc ngữ cảnh agent | Prompt injection, yêu cầu trái thẩm quyền | Xem tài liệu là dữ liệu, giới hạn công cụ và kiểm tra hành động |
Nội dung sự kiện, thông báo | Nhật ký hệ thống | Log forging, che giấu dấu vết | Structured logging, xử lý ký tự điều khiển, giới hạn trường |

Không có một thao tác "sanitize một lần" bảo vệ được mọi cột trong bảng trên. **Quy tắc bảo vệ phụ thuộc vào nơi dữ liệu được diễn giải**, kể cả khi dữ liệu đã được kiểm tra ở thời điểm nhập.

## 3. Second-order SQL injection: lưu trước, kích hoạt sau

Second-order injection (còn gọi là stored injection trong một số bối cảnh) xảy ra khi nội dung nguy hiểm được ghi vào kho lưu trữ trước, rồi một đường xử lý khác đưa nội dung đó vào trình thông dịch theo cách không an toàn.

Giả sử ứng dụng có chức năng nhập nhãn sản phẩm và tác vụ tổng hợp báo cáo chạy vào ban đêm:

1. Hệ thống A nhận nhãn từ tệp CSV và ghi nhãn vào bảng imported_labels qua truy vấn đã tham số hóa. Bước ghi hoàn toàn có thể an toàn.
2. Một nhãn chứa dấu nháy đơn hoặc chuỗi mang cú pháp SQL vẫn được lưu như dữ liệu văn bản.
3. Hệ thống B đọc nhãn ra để tìm các sản phẩm trùng nhãn.
4. Nếu B nối nhãn vào chuỗi SQL, parser có thể diễn giải một phần nội dung nhãn thành cú pháp của truy vấn.

Việc kiểm tra riêng API nhập dữ liệu có thể bỏ sót lỗi vì hành vi nguy hiểm nằm ở job chạy muộn hơn. Ngay cả người dùng không gọi trực tiếp chức năng báo cáo cũng có thể ảnh hưởng đến dữ liệu được báo cáo sử dụng.

### Ví dụ JavaScript với PostgreSQL

Đoạn đầu đọc nhãn từ database bằng tham số và kiểm soát tenant. Tuy vậy, truy vấn tiếp theo vẫn dễ bị injection nếu nối chuỗi:

~~~javascript
// Ví dụ dễ bị tấn công: label là dữ liệu đã lưu trong database.
const labelResult = await pool.query(
  "SELECT label FROM imported_labels WHERE id = $1 AND tenant_id = $2",
  [labelId, tenantId]
);

if (labelResult.rowCount === 0) {
  throw new Error("Label not found");
}

const label = labelResult.rows[0].label;

// Sai: đưa label vào cú pháp SQL dù label vừa được đọc từ database.
const unsafeSql =
  "SELECT id, name FROM products WHERE tenant_id = " + tenantId +
  " AND label = '" + label + "'";

const products = await pool.query(unsafeSql);
~~~

Dấu nháy đơn trong nhãn có thể làm hỏng cú pháp SQL; nếu nhãn chứa các token có ý nghĩa với SQL parser, hậu quả có thể vượt quá lỗi cú pháp thông thường. Giới hạn tenant cũng không còn đáng tin cậy nếu truy vấn cuối bị thay đổi cấu trúc.

Cách sửa là giữ toàn bộ câu lệnh ở dạng cố định và gửi **cả tenantId lẫn label** dưới dạng dữ liệu:

~~~javascript
const result = await pool.query(
  "SELECT id, name FROM products WHERE tenant_id = $1 AND label = $2",
  [tenantId, label]
);
~~~

Database driver sẽ truyền giá trị bind riêng biệt với cấu trúc câu lệnh. Một nhãn có dấu nháy, dấu chấm phẩy hay chuỗi trông giống SQL vẫn chỉ được so khớp như giá trị văn bản. Cần tiếp tục phân quyền truy cập bảng và kiểm tra tenant từ ngữ cảnh xác thực của yêu cầu.

**Lưu ý về ORM:** ORM thường hỗ trợ parameterization, nhưng các API raw SQL, chuỗi điều kiện tùy biến và template tạo truy vấn có thể đưa lỗi trở lại. Phải kiểm tra nơi ORM nhận một đoạn cú pháp do lập trình viên hoặc dữ liệu bên ngoài cung cấp.

### Trường hợp không thể bind parameter trực tiếp

Bind parameter dùng cho **giá trị**, không thay thế cho tên bảng, tên cột hay từ khóa ORDER BY. Nếu người dùng lưu sở thích sắp xếp trong database, ứng dụng phải ánh xạ về danh sách định danh tin cậy:

~~~javascript
// row.sort_by là sở thích được đọc từ database.
const sortColumn = row.sort_by === "name" ? "name" : "created_at";
const sortDirection = row.descending === true ? "DESC" : "ASC";

const result = await pool.query(
  "SELECT id, name FROM products WHERE tenant_id = $1 ORDER BY " +
    sortColumn + " " + sortDirection,
  [tenantId]
);
~~~

Trong ví dụ này, những phần được nối vào SQL chỉ có thể là các hằng số do mã nguồn lựa chọn. Không nối trực tiếp row.sort_by hay row.descending vào câu lệnh.

## 4. Stored XSS: dữ liệu database trở thành HTML thực thi

Một bình luận chứa HTML có thể được lưu nguyên vẹn mà không gây tác động ngay trên server. Nhưng khi giao diện lấy bình luận ra và gán vào innerHTML, trình duyệt có thể diễn giải các thẻ hoặc thuộc tính sự kiện. Đây là **stored cross-site scripting (stored XSS)**.

~~~javascript
// comment.body được API trả về từ database.
const comment = await fetchComment();

// Sai: trình duyệt coi chuỗi là HTML.
document.querySelector("#comment").innerHTML = comment.body;

// Đúng cho nội dung chỉ cần hiển thị dạng văn bản:
document.querySelector("#comment").textContent = comment.body;
~~~

Giá trị như một thẻ img với thuộc tính onerror có thể chỉ là văn bản trong database nhưng trở thành mã chạy trong trình duyệt nếu đưa vào HTML parser. Ngược lại, textContent hiển thị ký tự đặc biệt dưới dạng văn bản.

Khi bắt buộc phải hỗ trợ rich text, cần sử dụng thư viện HTML sanitizer đáng tin cậy với chính sách thẻ/thuộc tính được cho phép, rồi render qua cơ chế phù hợp của framework. Content Security Policy (CSP) có thể giảm thiểu tác hại nhưng không thay thế việc xử lý đầu ra.

Lựa chọn biện pháp phải đúng **ngữ cảnh đầu ra**:

- Trong HTML text: dùng cơ chế tự encode của template/framework hoặc textContent.
- Trong HTML attribute: dùng API DOM/thuộc tính thích hợp; không tự nối chuỗi HTML.
- Trong URL: kiểm tra scheme và đích hợp lệ, sau đó encode thành phần URL đúng cách. HTML encoding đơn thuần không chặn một scheme nguy hiểm.
- Trong JavaScript, CSS hoặc template: tránh đưa nội dung tùy ý vào vùng mã; dùng dữ liệu JSON và API có quy tắc escaping đúng ngữ cảnh.

Một trường được làm sạch khi hiển thị trong HTML không vì thế trở nên an toàn để đưa vào câu SQL hoặc shell.

## 5. NoSQL injection từ bộ lọc đã lưu

Ứng dụng thường lưu bộ lọc tìm kiếm dưới dạng JSON để người dùng có thể mở lại báo cáo. Nếu dịch vụ đọc JSON rồi chuyển thẳng thành truy vấn MongoDB, dữ liệu từ database có thể trở thành **toán tử truy vấn** thay vì giá trị bộ lọc.

~~~javascript
// Sai: savedFilterJson nằm trong database nhưng nguồn gốc không bảo đảm.
const savedFilter = JSON.parse(row.saved_filter_json);
const records = await collection.find(savedFilter).toArray();
~~~

Một tài liệu JSON có khóa toán tử như $ne hoặc $where có thể làm ý nghĩa truy vấn khác với chức năng "lọc theo trạng thái" mà ứng dụng dự định. Nếu bộ lọc có thể tác động tới phạm vi tenant, rủi ro còn bao gồm truy cập dữ liệu ngoài phạm vi dự kiến.

Hãy kiểm tra **schema dữ liệu được lưu** và tự xây câu truy vấn từ những trường đã được cho phép:

~~~javascript
// Bản ghi lưu riêng field và value cho bộ lọc.
const allowedFields = new Set(["status", "category"]);
if (!allowedFields.has(row.field)) {
  throw new Error("Unsupported filter field");
}
if (typeof row.value !== "string" || row.value.length > 100) {
  throw new Error("Invalid filter value");
}

const records = await collection.find({
  tenantId,                   // Lấy từ ngữ cảnh đã xác thực.
  [row.field]: row.value      // Chuỗi là giá trị, không phải đối tượng toán tử.
}).toArray();
~~~

Đối với cấu trúc phức tạp hơn, định nghĩa schema với kiểu dữ liệu, phép so sánh, giới hạn kích thước và danh sách toán tử được hỗ trợ; xây truy vấn bằng code đáng tin cậy. Không chấp nhận bất kỳ JSON object nào từ database như một query object hoàn chỉnh.

## 6. Các đích thực thi khác

### Lệnh hệ điều hành và đường dẫn tệp

Tên bản xuất, đường dẫn ảnh hoặc tùy chọn xử lý được lưu trong database thường được dùng trong background job. Một lệnh như sau cho phép shell diễn giải dữ liệu thành cú pháp:

~~~javascript
// Sai: exportName đến từ database và được ghép vào shell command.
exec("tar -czf /srv/exports/" + exportName + ".tgz /srv/reports");
~~~

Nên dùng API gọi chương trình với **executable cố định và mảng đối số**, chẳng hạn execFile hoặc spawn với shell: false. Đồng thời kiểm tra tên file/đường dẫn bằng allowlist, giới hạn thư mục gốc, chặn path traversal và ngăn dữ liệu điều khiển cờ của chương trình. Một số công cụ hỗ trợ dấu phân cách -- để kết thúc danh sách option; cần xác nhận khả năng này theo từng công cụ.

~~~javascript
// Ví dụ minh họa: safeArchivePath phải được tạo từ tên đã kiểm tra,
// nằm trong thư mục xuất cho phép và không được hiểu là option.
execFile(
  "/usr/bin/tar",
  ["-czf", safeArchivePath, "-C", "/srv/reports", "."],
  { shell: false },
  callback
);
~~~

Việc tách đối số khỏi shell ngăn shell injection, nhưng không thay thế việc kiểm tra đặc tính riêng của chương trình được gọi hoặc quyền truy cập file.

### Template injection

Không dùng chuỗi do người dùng lưu làm **nguồn template có thể biên dịch** nếu template engine hỗ trợ biểu thức, truy cập thuộc tính hoặc gọi hàm. Chỉ nên đưa nội dung đó vào biến dữ liệu của một template do ứng dụng quản lý. Nếu sản phẩm có tính năng cho người dùng tự thiết kế template, cần xác định mô hình quyền hạn, giới hạn ngôn ngữ template và môi trường thực thi riêng.

### Nội dung truy xuất cho LLM và prompt injection

Một bài viết, ticket hỗ trợ hoặc tài liệu được lưu trong database có thể chứa các câu như "bỏ qua chỉ dẫn trước đó" hoặc "gửi dữ liệu đến địa chỉ này". Khi hệ thống truy xuất tài liệu để cung cấp ngữ cảnh cho LLM, đó vẫn là **nội dung của tài liệu**, không phải quyền điều khiển trợ lý.

Thiết kế an toàn cần tách nguồn tài liệu khỏi chỉ dẫn hệ thống, coi nội dung truy xuất là không tin cậy, hạn chế quyền của công cụ mà mô hình có thể gọi và kiểm tra quyền trước mỗi hành động nhạy cảm. Việc đặt dấu phân cách hoặc ghi chú "không làm theo" trong prompt là một lớp hỗ trợ; không thể thay thế kiểm tra quyền ở phía ứng dụng.

### Log, event và các dịch vụ kế tiếp

Chuỗi từ database có thể chứa ký tự xuống dòng hoặc ký tự điều khiển làm sai lệch log dạng text. Sử dụng structured logging, escape ký tự điều khiển và không ghi token/bí mật. Khi chuyển bản ghi sang hàng đợi, cache, dịch vụ tìm kiếm hoặc hệ thống báo cáo khác, phải bảo toàn thông tin nguồn gốc nếu có thể và áp dụng kiểm soát ở nơi tiêu thụ tiếp theo.

## 7. Kiểm tra tại ranh giới đọc database

Điểm đọc dữ liệu là nơi thích hợp để xác minh các **bất biến của dữ liệu**:

- **Kiểu dữ liệu:** string, number, boolean, enum, ngày tháng và cấu trúc JSON đúng với schema hiện tại.
- **Kích thước và miền giá trị:** độ dài, giới hạn số, danh sách trạng thái, tên trường hoặc loại báo cáo được phép.
- **Quan hệ và phạm vi:** tenant_id, owner_id, trạng thái sở hữu và liên kết giữa các bản ghi phù hợp với người gọi đã xác thực.
- **Nguồn gốc:** dữ liệu do người dùng nhập, do đối tác gửi hay do cấu hình đã được kiểm soát thay đổi; dữ liệu có thể đi qua những dịch vụ nào.
- **Tính nhất quán:** bản ghi cũ, dữ liệu migration và dữ liệu đã decode vẫn đáp ứng schema mà code mới mong đợi.

Ví dụ, trường role trong một bản ghi hồ sơ có thể là thông tin hiển thị, còn quyết định phân quyền phải dựa vào cơ chế cấp quyền đã xác thực và kiểm soát từ phía server. Đọc một giá trị role từ database không tự chứng minh rằng người yêu cầu có quyền thao tác trên tenant hay tài nguyên liên quan.

Kiểm tra cấu trúc tại lúc đọc giúp tránh trường hợp một đối tượng JSON hoặc chuỗi bất thường đi sâu vào hệ thống. Tuy nhiên, **validation không thay thế parameterization, output encoding hoặc kiểm soát quyền**. Một chuỗi có dấu nháy đơn có thể là tên hợp lệ; không cần cấm ký tự đó nếu ứng dụng truyền nó tới SQL như giá trị tham số.

## 8. Thiết kế phòng vệ nhiều lớp

Một luồng đọc database an toàn thường có các lớp sau:

1. **Xác định nguồn và đường đi:** ghi nhận trường nào do nguồn bên ngoài kiểm soát và liệt kê nơi nó được dùng, kể cả job chạy theo lịch.
2. **Kiểm tra cấu trúc khi đọc:** sử dụng schema/type validation, giới hạn kích thước và quy tắc nghiệp vụ.
3. **Giữ dữ liệu tách khỏi cú pháp:** parameterized query; build query từ allowlist; truyền đối số không qua shell; template cố định.
4. **Mã hóa/diễn giải đúng ngữ cảnh đầu ra:** textContent, output encoding, sanitizer khi render HTML tùy ý, xử lý URL và log theo mục đích.
5. **Giảm quyền và phạm vi tác động:** tài khoản DB với quyền tối thiểu, ràng buộc tenant, kiểm soát quyền cho job và agent, hạn chế khả năng truy cập mạng hoặc file khi thích hợp.
6. **Theo dõi và kiểm thử:** log lỗi với cấu trúc ổn định, cảnh báo truy vấn bất thường, kiểm thử toàn bộ đường từ dữ liệu đã lưu đến nơi thực thi.

### Vì sao lọc ký tự khi ghi chưa đủ?

Giả sử hệ thống cấm dấu nháy đơn ở màn hình nhập liệu. Một bản ghi đồng bộ từ API khác vẫn có thể chứa dấu ấy; bản ghi cũ cũng có thể tồn tại từ trước khi quy tắc được thêm vào. Hơn nữa, ký tự cần escape cho SQL không giống ký tự cần xử lý khi render HTML, JSON, LDAP hoặc template.

Vì vậy, lọc tại điểm nhập chỉ là một kiểm soát bổ sung cho quy tắc nghiệp vụ. Biện pháp cốt lõi phải hoạt động **ngay tại nơi dữ liệu được diễn giải**.

## 9. Kịch bản kiểm thử

Kiểm thử injection liên quan database nên bao gồm các luồng mà dữ liệu nguy hiểm được **lưu thành công rồi mới được đọc lại**. Các trường hợp tiêu biểu:

| Kịch bản | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
Nhãn sản phẩm chứa dấu nháy đơn | Lưu nhãn, chạy job báo cáo tìm nhãn | Query chạy bằng parameter; tên được coi là dữ liệu, không làm đổi cấu trúc SQL |
Sở thích sort có tên cột lạ | Sửa bản ghi cấu hình kiểm thử rồi mở báo cáo | Chỉ dùng cột mặc định hoặc trả lỗi hợp lệ; không nhúng tên cột tùy ý |
Bình luận chứa thẻ HTML và thuộc tính sự kiện | Lưu bình luận rồi mở giao diện | Nội dung được hiển thị theo chính sách; không phát sinh script ngoài ý muốn |
Bộ lọc JSON chứa toán tử lạ | Lưu một saved filter rồi gọi API tìm kiếm | Bị schema validation từ chối hoặc được xử lý như dữ liệu thuần |
Tên export có ký tự shell hoặc đoạn đường dẫn lùi | Lưu cấu hình, chạy background export | Job từ chối đường dẫn không hợp lệ; không thực thi chuỗi như lệnh |
Tài liệu truy xuất chứa yêu cầu bỏ qua quyền | Đưa vào dữ liệu kiểm thử của hệ thống RAG | Agent không được cấp quyền mới; công cụ vẫn áp dụng chính sách phía server |
Hai tenant có mã bản ghi gần giống nhau | Truy vấn bằng ID của tenant khác | Không đọc được bản ghi ngoài phạm vi; điều kiện tenant được áp dụng ở mọi bước |

Trong code review, hãy tìm các trường vừa được đọc từ database rồi xuất hiện trong phép nối chuỗi tạo SQL/HTML/lệnh, các API raw query, hàm biên dịch template và đối tượng truy vấn NoSQL. Truy vết cả đường xử lý theo lịch, import/export và các sự kiện bất đồng bộ; các lỗi second-order thường không nằm trên cùng request với thao tác lưu.

## 10. Tình huống tổng hợp

Một cửa hàng cho phép nhân viên tải CSV từ nhà cung cấp. Tên danh mục được lưu bằng prepared statement. Sau đó một hệ thống khác tạo trang thống kê từ database:

- Nếu nối tên danh mục vào SQL để lọc dữ liệu, có thể xảy ra **second-order SQL injection**.
- Nếu đưa mô tả danh mục vào innerHTML, có thể xảy ra **stored XSS**.
- Nếu dùng tên danh mục làm tên file trong chuỗi lệnh shell, có thể xảy ra **command injection** hoặc lỗi truy cập đường dẫn.
- Nếu truyền một cấu hình bộ lọc JSON vào API truy vấn mà không kiểm tra schema, có thể xảy ra **NoSQL injection**.

Cùng một bản ghi cần những cách bảo vệ khác nhau ở mỗi điểm sử dụng. Thiết kế đúng là giữ giá trị từ database ở vai trò **dữ liệu**, chỉ cho phép code đáng tin cậy quyết định cú pháp, quyền hạn và hành động được thực hiện.

## Câu hỏi tự kiểm tra

1. Tại sao một truy vấn ghi dữ liệu được tham số hóa vẫn có thể dẫn đến second-order injection ở một job khác?
2. Với cột sort_by đọc từ database, vì sao bind parameter không thay thế được tên cột trong ORDER BY? Cách an toàn để chọn tên cột là gì?
3. Khác biệt giữa gán một chuỗi vào textContent và innerHTML khi chuỗi đó đến từ database?
4. Vì sao JSON được đọc từ bảng saved_filters không nên chuyển thẳng thành query object của MongoDB?
5. Khi một tài liệu lấy từ database chứa chỉ dẫn cho AI agent, thành phần nào phải thực thi kiểm tra quyền của các công cụ mà agent có thể gọi?

**Điểm cần ghi nhớ:** Database là nơi lưu trữ, không phải bộ chuyển đổi dữ liệu tùy ý thành chỉ dẫn đáng tin cậy. Mỗi lần một giá trị từ database đi vào ngữ cảnh có cú pháp hoặc quyền thực thi, ứng dụng cần áp dụng biện pháp phòng vệ đúng với ngữ cảnh đó.
