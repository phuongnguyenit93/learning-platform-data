# Allowlist phù hợp với trường có miền giá trị rõ

Trong module `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, input validation là một lớp kiểm soát quan trọng để ngăn dữ liệu không tin cậy thay đổi cách ứng dụng hoạt động. Với những trường có miền giá trị xác định, allowlist là lựa chọn phù hợp: ứng dụng định nghĩa trước các giá trị được chấp nhận rồi từ chối mọi giá trị nằm ngoài tập đó. Cách làm này đặc biệt hữu ích cho các trường điều khiển hành vi hoặc cấu trúc xử lý như loại thao tác, trạng thái, chế độ, tên trường sắp xếp, chiều sắp xếp, định dạng xuất, phương thức và loại tài nguyên.

Allowlist giúp giảm bề mặt tấn công vì dữ liệu chỉ có thể chọn trong những lựa chọn mà ứng dụng chủ động hỗ trợ. Tuy nhiên, allowlist không thay thế xác thực danh tính, authorization, canonicalization, parameterized query hoặc output encoding. Một giá trị nằm trong danh sách hợp lệ về cú pháp vẫn có thể không được phép đối với người dùng hiện tại hoặc không an toàn khi được đưa vào một ngữ cảnh đầu ra không phù hợp.

## 1. Allowlist là gì và khi nào nên dùng

Allowlist (danh sách cho phép) xác định rõ tập giá trị được chấp nhận cho một trường. Tập đó có thể hữu hạn, chẳng hạn `asc` hoặc `desc`, hoặc được định nghĩa bằng một miền có ranh giới rõ, chẳng hạn số nguyên từ 1 đến 100, mã định danh theo định dạng cố định hoặc ngày nằm trong khoảng nghiệp vụ cho phép.

Một trường có miền giá trị rõ thường có một hoặc nhiều đặc điểm:

- Có tập lựa chọn nhỏ, được sản phẩm hoặc giao thức định nghĩa trước, ví dụ `status = pending | approved | rejected`.
- Có kiểu dữ liệu và miền số học cụ thể, ví dụ `page` là số nguyên dương không vượt quá giới hạn.
- Có định dạng chuẩn có thể mô tả rõ, ví dụ UUID, mã quốc gia theo tập hỗ trợ hoặc mã tiền tệ được ứng dụng cấu hình.
- Điều khiển một nhánh nghiệp vụ hoặc lựa chọn cấu trúc, ví dụ `reportType`, `sortField`, `sortDirection`, `exportFormat`.

Allowlist phù hợp khi ứng dụng có thể trả lời câu hỏi: “Những giá trị nào thực sự được hỗ trợ cho trường này?”. Nếu câu trả lời chỉ là một tập nhỏ hoặc một miền được xác định, hãy kiểm tra đúng miền đó thay vì cố tìm và loại bỏ những chuỗi có vẻ nguy hiểm.

| Trường | Miền giá trị nên định nghĩa | Kiểm tra điển hình |
|---|---|---|
| `direction` | `asc`, `desc` | So khớp chính xác với enum |
| `status` | Các trạng thái trong state machine | Enum và kiểm tra chuyển trạng thái nghiệp vụ |
| `sort` | Các tên trường được phép sắp xếp | Ánh xạ từ key công khai sang tên cột cố định |
| `format` | `csv`, `pdf` hoặc định dạng sản phẩm hỗ trợ | Enum; kiểm tra quyền xuất dữ liệu riêng |
| `limit` | Số nguyên từ 1 đến giới hạn hệ thống | Kiểu số nguyên và min/max |
| `countryCode` | Tập mã quốc gia sản phẩm hỗ trợ | Danh sách được duy trì và quy tắc chuẩn hóa |
| `action` | Những thao tác được endpoint hỗ trợ | Enum và authorization trên từng thao tác |

Với văn bản tự do như bình luận, tên hiển thị hoặc nội dung mô tả, một allowlist ký tự quá hẹp thường không phù hợp. Những trường này có thể cần hỗ trợ nhiều ngôn ngữ, dấu câu và ký tự Unicode. Hãy kiểm tra kiểu, độ dài, quy tắc nghiệp vụ và giới hạn tài nguyên; xử lý nội dung theo đúng sink khi xuất. Đừng biến validation thành việc cấm mọi ký tự mà người thiết kế không dự đoán trước.

## 2. Vì sao blocklist thường yếu hơn

Blocklist (danh sách cấm) cố liệt kê các giá trị hoặc mẫu được xem là nguy hiểm rồi loại bỏ chúng. Cách này có thể hữu ích như một lớp phát hiện hoặc chính sách bổ sung, nhưng khó làm hàng rào chính cho một trường điều khiển.

Một blocklist thường thất bại vì:

- Không thể liệt kê hết mọi cách biểu diễn của dữ liệu có hại, đặc biệt khi có encoding, Unicode, dấu phân cách hoặc parser khác nhau.
- Quy tắc lọc có thể chỉ loại bỏ một dạng cú pháp, trong khi bộ tiêu thụ phía sau hiểu một dạng khác.
- Giá trị mới hoặc tính năng mới có thể tạo ra trường hợp chưa được đưa vào danh sách cấm.
- Việc xóa ký tự có thể biến input không hợp lệ thành một giá trị khác mà người dùng không chủ ý gửi.
- Một chuỗi không chứa ký tự bị cấm vẫn có thể gây hại khi được sử dụng sai ngữ cảnh.

Ví dụ, nếu trường `sort` được dùng để quyết định cột SQL, việc cấm dấu chấm phẩy hoặc dấu nháy không bảo đảm giá trị còn lại là tên cột hợp lệ. Ứng dụng nên chỉ chấp nhận những key công khai như `createdAt` và `name`, rồi ánh xạ chúng sang identifier SQL do server định nghĩa.

| Cách tiếp cận | Cách quyết định | Hạn chế hoặc ưu điểm |
|---|---|---|
| Blocklist | Từ chối các mẫu đã biết là không mong muốn | Phải dự đoán và duy trì mọi biến thể; dễ bỏ sót |
| Allowlist | Chỉ chấp nhận miền giá trị được định nghĩa | Rõ ràng, dễ review và phù hợp với trường điều khiển có miền hữu hạn |
| Validation theo cấu trúc | Parse rồi kiểm tra kiểu, schema, độ dài và miền | Phù hợp với object hoặc văn bản có cấu trúc; cần parser đúng và giới hạn tài nguyên |

Không phải lúc nào cũng cần chọn một trong hai. Có thể dùng blocklist để phát hiện hoặc chặn một số mẫu đã biết, nhưng quyết định chấp nhận dữ liệu vẫn nên dựa trên schema, miền giá trị và quy tắc nghiệp vụ.

## 3. Xác định miền giá trị trước khi viết kiểm tra

Một allowlist tốt bắt đầu từ hợp đồng dữ liệu của chức năng, không bắt đầu từ một regex tùy ý. Trước khi triển khai, hãy xác định:

1. **Ý nghĩa của trường:** trường này biểu diễn dữ liệu hay điều khiển hành vi? Có ảnh hưởng tới quyền, truy vấn, định tuyến, định dạng hoặc tài nguyên không?
2. **Kiểu dữ liệu:** string, integer, decimal, boolean, enum, date, UUID hay một object có schema?
3. **Tập hoặc miền hợp lệ:** giá trị chính xác nào được hỗ trợ? Có giới hạn min/max, độ dài, số phần tử hoặc tập lựa chọn không?
4. **Biểu diễn chuẩn:** chữ hoa/thường có phân biệt không? Có cho phép khoảng trắng? Mã hóa và Unicode được xử lý thế nào?
5. **Nguồn sự thật:** tập giá trị đến từ code, cấu hình được quản trị, database có ràng buộc hay danh mục nghiệp vụ? Ai được cập nhật nó?
6. **Hành vi khi sai:** từ chối request, trả lỗi validation, dùng mặc định đã công bố hay bỏ qua trường tùy chọn? Không âm thầm thay đổi giá trị theo cách làm đổi ý nghĩa thao tác.
7. **Kiểm soát bổ sung:** sau validation còn cần authorization, kiểm tra trạng thái, parameterization, encoding hoặc quota nào?

Miền hợp lệ phải phản ánh yêu cầu nghiệp vụ và được quản lý như một phần của hợp đồng API. Không nên đưa các giá trị “có vẻ phổ biến” vào danh sách mà không xác nhận sản phẩm thực sự hỗ trợ chúng.

## 4. Các mẫu allowlist thường gặp

### Enum và lựa chọn hữu hạn

Với enum, so khớp chính xác với các giá trị đã định nghĩa. Không tự động chấp nhận biến thể viết hoa/thường hoặc khoảng trắng nếu hợp đồng không quy định điều đó.

Ví dụ, một endpoint chỉ hỗ trợ trạng thái báo cáo `queued`, `running`, `completed` và `failed`. Request gửi `complete`, `done` hoặc `RUNNING` cần được xử lý theo quy tắc rõ ràng của API. Nếu API quy định trạng thái phân biệt chữ hoa/thường, các biến thể phải bị từ chối; nếu có quy tắc chuẩn hóa, hãy áp dụng đúng một lần trước khi so khớp.

Enum hợp lệ về cú pháp chưa chắc hợp lệ về nghiệp vụ. Một bản ghi ở trạng thái `completed` không được chuyển ngược về `running` chỉ vì cả hai giá trị đều có trong enum. Hãy kiểm tra state transition theo trạng thái hiện tại và quyền của chủ thể.

### Số nguyên và miền số học

Với giá trị số, kiểm tra kiểu, tính hữu hạn, tính nguyên và giới hạn min/max. Không dựa vào chuyển đổi lỏng lẻo như `parseInt` trên chuỗi tùy ý, vì chuỗi có phần đuôi không hợp lệ vẫn có thể bị chuyển thành một số hợp lệ.

Ví dụ, `limit` có thể được định nghĩa là số nguyên từ 1 đến 100. Những giá trị `0`, `-1`, `1.5`, `101`, `NaN`, vô cực hoặc chuỗi không phải số đều không hợp lệ. Nếu dữ liệu đến từ query string, hãy quy định chính xác cú pháp số thập phân được chấp nhận trước khi chuyển thành number.

Với số tiền hoặc đại lượng có độ chính xác thập phân, dùng kiểu decimal/fixed-point thích hợp thay vì dựa vào số thực nhị phân không giới hạn. Xác định rõ đơn vị, số chữ số thập phân và giới hạn nghiệp vụ.

### Định dạng định danh

UUID, mã đơn hàng hoặc mã tham chiếu có thể có định dạng xác định. Hãy parse bằng thư viện hoặc validator phù hợp, kiểm tra độ dài và cấu trúc, rồi dùng giá trị chuẩn trong các bước tiếp theo. Một ID đúng định dạng không chứng minh caller có quyền truy cập tài nguyên; vẫn cần authorization trên đối tượng.

Không tự suy diễn một định danh từ phần đầu hoặc phần cuối chuỗi nếu giao thức không định nghĩa cách đó. Nếu hệ thống không phân biệt chữ hoa/thường trong ID, hãy chuẩn hóa theo một quy tắc duy nhất trước khi lookup; nếu phân biệt, giữ đúng quy tắc đó.

### Ngày giờ và khoảng thời gian

Ngày giờ cần định dạng, múi giờ và miền hợp lệ rõ ràng. Parse bằng thư viện thời gian, từ chối ngày không tồn tại hoặc định dạng mơ hồ, xác định múi giờ theo hợp đồng và kiểm tra khoảng thời gian tối đa. Ví dụ, báo cáo chỉ cho phép khoảng ngày tối đa 90 ngày; giới hạn này giúp cả nghiệp vụ lẫn tài nguyên truy vấn.

Không so sánh ngày bằng chuỗi nếu định dạng không bảo đảm thứ tự từ điển tương đương thứ tự thời gian. Không giả định múi giờ của server là múi giờ mà client mong muốn.

### Boolean và cờ tính năng

Boolean nên có biểu diễn được định nghĩa rõ. Với JSON, yêu cầu giá trị boolean thực sự; chuỗi `"false"` không phải boolean false. Với query string, có thể quy định chỉ nhận `true` và `false` viết thường. Tránh coi mọi giá trị khác `true` là false vì input sai có thể vô tình kích hoạt nhánh mặc định.

Cờ tính năng hoặc quyền đặc biệt không nên được tin từ payload người dùng. Client có thể gửi `isAdmin: true`, nhưng server phải xác định vai trò từ danh tính và nguồn dữ liệu quyền có thẩm quyền.

## 5. Allowlist cho trường điều khiển cấu trúc

Những trường điều khiển cấu trúc thường có rủi ro cao hơn dữ liệu văn bản thuần, vì chúng có thể ảnh hưởng tới câu truy vấn, tên tài nguyên, thao tác hoặc định tuyến.

### Tên trường sắp xếp và SQL identifier

Placeholder của prepared statement thường dành cho giá trị, không dành cho tên bảng, tên cột hoặc từ khóa SQL. Vì vậy, nếu API cho phép sắp xếp theo một số trường, hãy ánh xạ key công khai sang identifier cố định ở server.

```typescript
const sortColumns = {
  createdAt: "created_at",
  name: "display_name",
  status: "status"
} as const;

const rawSort = request.query.sort ?? "createdAt";

if (typeof rawSort !== "string" || !Object.hasOwn(sortColumns, rawSort)) {
  throw new ValidationError("Unsupported sort field");
}

const column = sortColumns[rawSort as keyof typeof sortColumns];

const rawDirection = request.query.direction ?? "asc";
const direction = rawDirection === "asc"
  ? "ASC"
  : rawDirection === "desc"
    ? "DESC"
    : null;

if (direction === null) {
  throw new ValidationError("Unsupported sort direction");
}

// column và direction chỉ có thể đến từ các hằng số phía server.
// limit và các giá trị dữ liệu vẫn phải truyền qua placeholder.
const rows = await db.query(
  `SELECT id, display_name, status FROM records ORDER BY ${column} ${direction} LIMIT ?`,
  [validatedLimit]
);
```

Trong ví dụ, dữ liệu người dùng chỉ chọn một key trong map; identifier thực tế và chiều sắp xếp được lấy từ hằng số server. Giá trị truy vấn vẫn dùng parameterized query. Không đưa trực tiếp `request.query.sort` hoặc `request.query.direction` vào chuỗi SQL, kể cả khi đã loại bỏ một số ký tự.

### Loại thao tác và handler

Nếu endpoint nhận `action`, hãy định nghĩa tập thao tác hỗ trợ và ánh xạ tới handler cụ thể. Sau khi xác định thao tác, vẫn kiểm tra quyền của caller và trạng thái tài nguyên. Không cho input chọn trực tiếp tên hàm, tên class, module, đường dẫn file hoặc command cần thực thi.

Ví dụ, một endpoint quản lý tài liệu có thể hỗ trợ `preview`, `archive` và `export`. Mỗi action có schema tham số và yêu cầu quyền riêng. Không dùng chuỗi action làm tên method bằng reflection hoặc ghép vào command hệ điều hành.

### Định dạng xuất và Content-Type

Nếu ứng dụng chỉ hỗ trợ `csv` và `pdf`, hãy chấp nhận đúng hai giá trị đó rồi ánh xạ sang generator và Content-Type cố định. Không lấy chuỗi MIME do client gửi làm Content-Type đầu ra. Quyền export, giới hạn dữ liệu và xử lý nội dung theo định dạng đích vẫn cần được kiểm tra riêng.

## 6. Allowlist cho URL, giao thức và đích kết nối

URL có thể đúng cú pháp nhưng trỏ tới giao thức hoặc host không được phép. Khi người dùng cung cấp URL để ứng dụng truy cập, cần parse URL bằng thư viện chuẩn rồi kiểm tra từng thành phần theo chính sách: scheme, host, port, credentials, path và địa chỉ sau phân giải DNS khi phù hợp.

- Chỉ cho phép scheme cần thiết, thường là `https` và đôi khi `http` theo yêu cầu sản phẩm; từ chối scheme thực thi như `javascript:` hoặc giao thức file nếu không được hỗ trợ.
- Nếu chỉ được gọi một số dịch vụ, dùng allowlist host hoặc danh tính dịch vụ; tránh so khớp hậu tố chuỗi một cách ngây thơ.
- Kiểm tra cả kết quả phân giải DNS và địa chỉ đích để giảm nguy cơ SSRF; xử lý redirect theo cùng chính sách và giới hạn số lần redirect.
- Chặn địa chỉ loopback, link-local, private hoặc metadata endpoint khi ứng dụng không có lý do hợp lệ để truy cập chúng.
- Giới hạn port, thời gian kết nối, thời gian đọc và kích thước response.

Với URL nội bộ được chọn từ một tập endpoint cố định, tốt hơn là client gửi một key như `invoiceService` rồi server ánh xạ sang URL đã cấu hình. Đừng để client tự quyết định URL đích nếu nghiệp vụ chỉ cần chọn giữa một vài dịch vụ.

## 7. Allowlist cho tệp và loại nội dung

Khi nhận file upload, allowlist phần mở rộng là một kiểm tra ban đầu hữu ích, nhưng không đủ để chứng minh nội dung thực sự thuộc định dạng đó. Client có thể gửi phần mở rộng và MIME header không đúng với bytes trong file.

Một chính sách file nên kết hợp:

1. Allowlist phần mở rộng theo chức năng, chuẩn hóa tên theo quy tắc rõ ràng và từ chối tên không hợp lệ.
2. Kiểm tra chữ ký định dạng và parse bằng thư viện phù hợp; không chỉ tin `Content-Type` do client gửi.
3. Giới hạn kích thước, số file, thời gian upload, số trang/frame/object và kích thước sau giải nén.
4. Lưu bằng tên do server sinh trong vùng cách ly, ngoài web root và không có quyền thực thi.
5. Kiểm tra quyền truy cập khi tải xuống; đặt Content-Type và Content-Disposition phù hợp; tránh phục vụ nội dung chủ động từ origin có quyền cao.

Allowlist loại file phải gắn với nhu cầu thực tế. Nếu ứng dụng chỉ cần ảnh JPEG và PNG, không cần mở rộng sang mọi định dạng ảnh hoặc tài liệu. Nếu cần hỗ trợ nhiều định dạng, mỗi định dạng phải có parser, giới hạn tài nguyên và chính sách xử lý phù hợp.

## 8. Canonicalization trước khi so khớp allowlist

Giá trị có thể có nhiều cách biểu diễn: khoảng trắng ở đầu/cuối, chữ hoa/thường, Unicode kết hợp, percent-encoding hoặc mã hóa theo giao thức. Nếu một tầng kiểm tra biểu diễn này nhưng tầng khác sử dụng biểu diễn khác, allowlist có thể bị vượt qua.

Quy trình nên được xác định rõ:

1. Parse dữ liệu bằng parser của giao thức.
2. Áp dụng canonicalization cần thiết theo miền dữ liệu, chẳng hạn trim khoảng trắng nếu hợp đồng cho phép hoặc chuẩn hóa Unicode theo chính sách.
3. Kiểm tra kiểu và so khớp allowlist trên biểu diễn chuẩn.
4. Sử dụng chính giá trị đã được kiểm tra hoặc key đã ánh xạ; tránh giải mã/chuẩn hóa lại theo cách khác ở tầng sau.

Không tự động lowercase mọi trường. Với token, mật khẩu, chữ ký, mã phân biệt hoa/thường hoặc định danh có quy tắc riêng, chuyển đổi có thể làm đổi ý nghĩa. Không giải mã URL lặp nhiều lần. Canonicalization phải phù hợp với ngữ nghĩa của trường và được thực hiện nhất quán ở nơi parse/tiêu thụ.

Ví dụ, nếu API quy định `direction` chỉ nhận chính xác `asc` hoặc `desc`, không trim hoặc lowercase tùy tiện rồi chấp nhận mọi biến thể trừ khi đó là hợp đồng đã công bố. Hành vi chuẩn hóa ngầm có thể gây bất ngờ giữa các service và tạo khác biệt trong log, cache key hoặc chữ ký.

## 9. Allowlist không thay thế các lớp bảo mật khác

Một giá trị hợp lệ theo allowlist chỉ trả lời rằng giá trị nằm trong tập được chấp nhận cho trường đó. Nó không trả lời tất cả câu hỏi bảo mật còn lại.

| Kiểm soát | Câu hỏi được giải quyết | Ví dụ |
|---|---|---|
| Allowlist / validation | Giá trị có thuộc miền hỗ trợ không? | `format` chỉ là `csv` hoặc `pdf` |
| Authentication | Ai đang gửi request? | Token hoặc session hợp lệ |
| Authorization | Chủ thể có quyền làm việc này trên tài nguyên này không? | User có quyền export báo cáo thuộc tenant của mình |
| Canonicalization | Các biểu diễn khác nhau có được thống nhất không? | Chuẩn hóa mã theo quy tắc đã công bố trước khi so khớp |
| Parameterization | Giá trị có bị diễn giải thành cú pháp truy vấn không? | Prepared statement cho SQL value |
| Output encoding | Dữ liệu có được giữ ở đúng vai trò trong ngữ cảnh đích không? | HTML text encoding hoặc JSON serializer |
| Resource limits | Thao tác có tiêu thụ tài nguyên trong ngân sách không? | Giới hạn số dòng export và thời gian xử lý |

Ví dụ, `documentId` có thể đúng định dạng UUID nhưng caller vẫn có thể không có quyền đọc tài liệu. `sort = createdAt` có thể nằm trong allowlist nhưng truy vấn vẫn cần tham số hóa các giá trị lọc. `format = csv` hợp lệ nhưng dữ liệu ô CSV vẫn cần xử lý để tránh spreadsheet diễn giải nội dung như công thức. `url` có thể có scheme trong allowlist nhưng host vẫn có thể trỏ tới đích nội bộ bị cấm.

## 10. Xử lý input không hợp lệ

Khi input nằm ngoài miền hợp lệ, hành vi phải nhất quán và dễ dự đoán:

- Trả lỗi validation rõ ràng, chẳng hạn HTTP 400 hoặc 422 theo hợp đồng API, với tên trường và quy tắc chung có thể sửa.
- Không phản chiếu nguyên văn payload nguy hiểm vào HTML hoặc log mà không encode/escape phù hợp.
- Không âm thầm xóa ký tự hoặc biến một giá trị lạ thành giá trị hợp lệ khác, trừ khi chức năng định nghĩa rõ phép chuẩn hóa đó.
- Không dùng mặc định cho trường bắt buộc hoặc trường có ảnh hưởng quyền nếu việc đó có thể làm thay đổi ý nghĩa thao tác.
- Ghi nhận loại lỗi và định danh request cần thiết; tránh ghi secret hoặc toàn bộ dữ liệu người dùng.
- Với trường tùy chọn, dùng giá trị mặc định đã công bố khi trường vắng mặt; phân biệt rõ “không gửi” với “gửi giá trị không hợp lệ”.

Không tiết lộ chi tiết nội bộ như câu SQL, stack trace, tên file hệ thống hoặc cấu hình parser trong phản hồi. Mã lỗi nội bộ có thể phân biệt lý do để vận hành và giám sát.

## 11. Kiểm thử allowlist

Kiểm thử phải chứng minh cả giá trị được chấp nhận và giá trị bị từ chối, đồng thời xác nhận các lớp tiếp theo sử dụng đúng giá trị đã kiểm tra.

- **Positive cases:** mọi giá trị trong enum, biên min/max, định dạng chuẩn và các lựa chọn được tài liệu hóa.
- **Negative cases:** giá trị gần giống, sai chính tả, sai kiểu, ngoài miền, rỗng, quá dài, số âm, số vượt giới hạn, trường lạ và giá trị trùng lặp.
- **Canonicalization cases:** khoảng trắng, chữ hoa/thường, Unicode, encoding và biểu diễn tương đương theo đúng hợp đồng.
- **Authorization cases:** giá trị hợp lệ nhưng caller không có quyền; tài nguyên thuộc tenant khác; trạng thái không cho phép hành động.
- **Sink cases:** key allowlist được ánh xạ sang identifier cố định; giá trị truy vấn dùng placeholder; output được encode theo ngữ cảnh.
- **Regression cases:** khi thêm lựa chọn mới, xác nhận chỉ những endpoint và vai trò được phép mới có thể sử dụng nó.

Ví dụ, với `direction`, cần kiểm tra `asc` và `desc` được chấp nhận; `ASC`, `descending`, chuỗi rỗng, mảng thay vì chuỗi và giá trị tùy ý bị xử lý theo hợp đồng. Với `limit` từ 1 đến 100, kiểm tra 1 và 100, rồi 0, 101, số thập phân, chuỗi có phần đuôi và giá trị quá lớn. Với `sort`, kiểm tra từng key được ánh xạ và xác nhận không có chuỗi từ request được nối trực tiếp vào SQL.

## 12. Checklist thiết kế

- [ ] Trường có miền giá trị rõ và lý do sử dụng allowlist đã được xác định.
- [ ] Kiểu dữ liệu, enum, min/max, độ dài, định dạng và quy tắc biểu diễn được ghi trong hợp đồng.
- [ ] Tập giá trị được duy trì từ nguồn có thẩm quyền và chỉ mở rộng khi nghiệp vụ cho phép.
- [ ] Trường điều khiển cấu trúc được ánh xạ sang hằng số phía server; không dùng trực tiếp input làm SQL identifier, tên hàm, command hoặc URL đích.
- [ ] Canonicalization được quy định rõ và thực hiện nhất quán trước khi so khớp.
- [ ] Giá trị sai bị từ chối với phản hồi nhất quán; không bị xóa hoặc biến đổi ngầm ngoài hợp đồng.
- [ ] Authorization được kiểm tra độc lập với việc giá trị có nằm trong allowlist.
- [ ] SQL value được parameterize; HTML/JavaScript/URL/JSON được xử lý theo đúng ngữ cảnh.
- [ ] File type được xác minh bằng parser/chữ ký phù hợp, giới hạn tài nguyên và lưu trong vùng an toàn.
- [ ] Có kiểm thử positive, negative, biên, canonicalization, quyền và sink; có regression khi thay đổi enum.
- [ ] Log lỗi không làm lộ payload nhạy cảm hoặc phản chiếu nội dung không an toàn.

Allowlist phát huy hiệu quả nhất khi áp dụng cho trường có miền giá trị được định nghĩa rõ và có nguồn sự thật đáng tin cậy. Hãy mô tả chính xác kiểu, tập giá trị hoặc giới hạn; chuẩn hóa theo quy tắc công bố; từ chối giá trị ngoài miền; sau đó tiếp tục kiểm tra quyền và sử dụng API an toàn tại nơi tiêu thụ. Blocklist có thể bổ sung phát hiện mẫu đã biết, nhưng không thể thay thế hợp đồng dữ liệu và kiểm tra allowlist rõ ràng.
