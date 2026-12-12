# Không tự ép kiểu âm thầm làm thay đổi ý nghĩa

Dữ liệu đi vào ứng dụng thường được biểu diễn dưới dạng chuỗi, JSON, trường biểu mẫu hoặc giá trị do thư viện bên ngoài tạo ra. Khi chuyển dữ liệu sang kiểu nội bộ, một phép ép kiểu tưởng như tiện lợi có thể làm thay đổi ý nghĩa mà người gửi đã cung cấp. Chuỗi rỗng có thể biến thành số 0, chuỗi “false” có thể được hiểu là true, số thập phân có thể bị làm tròn, hoặc mã định danh có số 0 ở đầu có thể bị biến thành một số khác.

Trong ứng dụng bảo mật, những thay đổi âm thầm này có thể ảnh hưởng tới quyền truy cập, giới hạn giao dịch, giá tiền, trạng thái tài khoản, thời hạn và cách chọn tài nguyên. Nguyên tắc quan trọng là phân tích dữ liệu theo hợp đồng rõ ràng, từ chối biểu diễn mơ hồ và chỉ chuyển đổi khi quy tắc của trường cho phép.

Bài học này thuộc phạm vi thiết kế kiểm soát dữ liệu không tin cậy ở đầu vào và đầu ra. Trọng tâm là kiểu dữ liệu, ràng buộc miền giá trị và các bước chuyển đổi tường minh để bảo toàn ý nghĩa của dữ liệu.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích sự khác nhau giữa ép kiểu ngầm định, parse, validation và chuyển đổi tường minh.
- Nhận diện các trường hợp chuỗi rỗng, null, boolean, số, ngày giờ, enum và định danh bị diễn giải sai.
- Thiết kế schema có kiểu dữ liệu và ràng buộc miền giá trị rõ ràng.
- Chuyển đổi dữ liệu bằng parser nghiêm ngặt, kiểm tra toàn bộ đầu vào và từ chối giá trị mơ hồ.
- Bảo vệ các quyết định bảo mật và nghiệp vụ khỏi sai lệch do ép kiểu.
- Kiểm thử các giá trị biên, dữ liệu Unicode, độ chính xác số và khác biệt giữa các tầng hệ thống.

## 1. Ép kiểu không phải là validation

Ba thao tác thường bị nhầm lẫn:

- **Ép kiểu (type coercion):** runtime hoặc thư viện tự chuyển một giá trị sang kiểu khác theo quy tắc của ngôn ngữ. Chuyển đổi có thể xảy ra ngầm định trong phép so sánh, phép cộng, điều kiện hoặc khi gọi hàm.
- **Parse:** đọc một biểu diễn theo một định dạng cụ thể để tạo ra giá trị có cấu trúc. Ví dụ, parse chuỗi JSON hoặc đọc một chuỗi số theo cú pháp đã quy định.
- **Validation:** xác nhận giá trị sau khi parse có đúng kiểu, miền giá trị, ràng buộc và ý nghĩa nghiệp vụ được phép hay không.

Parse thành công không chứng minh dữ liệu hợp lệ. Một chuỗi có thể được parse thành số nhưng số đó nằm ngoài giới hạn; một ngày có thể hợp lệ về cú pháp nhưng không được phép trong quy trình; một boolean có thể parse đúng nhưng người gửi không có quyền bật tính năng đó.

Ví dụ, ứng dụng nhận trường số lượng dưới dạng chuỗi:

~~~ts
const quantity = Number(input.quantity);
~~~

Phép chuyển đổi trên không trả lời được các câu hỏi:

- Trường có bị thiếu hay không?
- Chuỗi rỗng có được phép không?
- Có chấp nhận khoảng trắng ở hai đầu không?
- Có chấp nhận số thập phân hay ký pháp khoa học không?
- Có chấp nhận số âm, vô cực hoặc số vượt quá độ chính xác an toàn không?
- Giá trị có nằm trong giới hạn nghiệp vụ không?

Một phép ép kiểu có thể tạo ra giá trị hợp lệ về mặt runtime nhưng sai về mặt nghiệp vụ. Vì vậy, mỗi trường cần một hợp đồng chuyển đổi và kiểm tra riêng.

## 2. Vì sao ép kiểu âm thầm tạo ra rủi ro

Một số hậu quả thường gặp:

| Trường dữ liệu | Chuyển đổi nguy hiểm | Rủi ro |
|---|---|---|
| Số lượng | Chuỗi rỗng thành 0 | Bỏ qua giới hạn hoặc tính sai số lượng |
| Cờ quyền hạn | Chuỗi “false” thành true | Bật nhầm chức năng hoặc nhánh đặc quyền |
| Số tiền | Làm tròn số thập phân | Sai lệch thanh toán, hoàn tiền hoặc đối soát |
| ID | “00125” thành 125 | Trỏ nhầm bản ghi hoặc làm mất định dạng định danh |
| Ngày giờ | Diễn giải theo múi giờ mặc định | Hết hạn sớm/muộn hoặc vượt cửa sổ thời gian |
| Enum | Giá trị lạ bị đổi thành mặc định | Hành động sai hoặc bỏ qua trạng thái bất thường |
| Danh sách | Giá trị đơn tự đổi thành mảng hoặc ngược lại | Bỏ qua phần tử, kiểm tra thiếu hoặc sai quyền |
| Trường tùy chọn | Thiếu, null và chuỗi rỗng bị gộp | Xóa dữ liệu hoặc ghi đè ngoài ý muốn |

### 2.1 Ảnh hưởng tới quyết định bảo mật

Giả sử hệ thống dùng trường role để quyết định quyền truy cập. Nếu parser chấp nhận một giá trị không hợp lệ rồi thay bằng role mặc định, hoặc nếu một kiểu dữ liệu không mong đợi bị chuyển thành giá trị đặc quyền, logic phân quyền có thể chạy sai.

Tương tự, một trường isAdmin hoặc bypassLimit không được phép lấy từ payload công khai rồi chuyển thành boolean theo quy tắc rộng của ngôn ngữ. Quyền hạn phải được suy ra từ danh tính đã xác thực và chính sách server; dữ liệu đầu vào không được tự cấp quyền cho người gửi.

### 2.2 Ảnh hưởng tới nghiệp vụ và tính toàn vẹn

Ép kiểu sai có thể khiến một đơn hàng bị tính sai, một khoản tiền bị làm tròn, một thời hạn bị thay đổi hoặc một định danh trỏ tới tài nguyên khác. Đây không chỉ là lỗi hiển thị. Khi giá trị đã được lưu hoặc dùng trong quyết định, sai lệch có thể lan sang nhiều hệ thống.

Một quy tắc quan trọng: dữ liệu phải giữ nguyên ý nghĩa qua các tầng tiếp nhận, validation, lưu trữ, tính toán và trả kết quả. Nếu mỗi tầng tự diễn giải lại, cùng một payload có thể tạo ra nhiều kết quả khác nhau.

## 3. Thiết kế hợp đồng kiểu dữ liệu cho từng trường

Trước khi viết code parse, xác định hợp đồng của trường:

1. Trường bắt buộc hay tùy chọn?
2. Giá trị được truyền dưới dạng JSON number, JSON string, boolean, array hay object?
3. Những biểu diễn nào được chấp nhận?
4. Giới hạn độ dài, miền số, số phần tử và độ sâu là bao nhiêu?
5. Có cần chuẩn hóa không? Nếu có, chuẩn hóa theo quy tắc nào?
6. Giá trị có tham gia quyết định quyền, tiền, trạng thái hoặc định danh không?
7. Nếu dữ liệu sai hoặc mơ hồ, hệ thống từ chối, yêu cầu sửa hay áp dụng một giá trị mặc định đã được công bố?

Không để hành vi của thư viện hoặc ngôn ngữ tự trở thành hợp đồng. Hợp đồng cần được ghi trong schema API, tài liệu tích hợp và kiểm tra runtime.

### 3.1 Phân biệt trường thiếu, null, rỗng và giá trị mặc định

Các trạng thái sau không nhất thiết có cùng ý nghĩa:

- **Thiếu trường:** người gửi không cung cấp thuộc tính.
- **null:** người gửi tường minh cho biết không có giá trị.
- **Chuỗi rỗng:** có trường nhưng nội dung là chuỗi có độ dài bằng 0.
- **Chuỗi chỉ có khoảng trắng:** có dữ liệu nhưng có thể không có nội dung hữu ích.
- **Giá trị mặc định:** ứng dụng chủ động chọn khi hợp đồng cho phép.

Ví dụ với API cập nhật hồ sơ:

- Không gửi trường displayName có thể nghĩa là giữ nguyên tên hiện tại.
- Gửi displayName là null có thể nghĩa là xóa tên nếu API cho phép.
- Gửi chuỗi rỗng có thể bị từ chối hoặc được hiểu là xóa, tùy hợp đồng.
- Tự động chuyển mọi trường thiếu hoặc null thành chuỗi rỗng có thể vô tình xóa dữ liệu.

Với PATCH, phải định nghĩa rõ ý nghĩa của việc bỏ qua, đặt null và gửi giá trị mới. Không dùng toán tử fallback chung cho mọi trường nếu điều đó gộp các trạng thái khác nhau.

Ví dụ:

~~~ts
type UpdateProfile = {
  // Không có thuộc tính: giữ nguyên.
  // null: xóa nếu hợp đồng cho phép.
  // string không rỗng: cập nhật tên.
  displayName?: string | null;
};

function applyDisplayName(
  current: string,
  patch: UpdateProfile
): string {
  if (!Object.hasOwn(patch, "displayName")) {
    return current;
  }

  if (patch.displayName === null) {
    return "";
  }

  if (typeof patch.displayName !== "string") {
    throw new Error("Invalid displayName");
  }

  const value = patch.displayName.trim();
  if (value.length === 0 || value.length > 80) {
    throw new Error("Invalid displayName");
  }

  return value;
}
~~~

Đoạn code là ví dụ về cách phân biệt trạng thái. Ứng dụng thực tế cần quyết định rõ có cho phép xóa tên hay không và phải kiểm tra quyền trước khi cập nhật.

### 3.2 Không dùng giá trị mặc định để che lỗi

Các cách viết như “value || defaultValue” hoặc “Number(value) || 0” có thể gộp nhiều trường hợp khác nhau: số 0 hợp lệ, chuỗi rỗng, NaN, null và undefined. Giá trị mặc định chỉ nên được áp dụng khi hợp đồng quy định rõ.

Nếu trường bắt buộc bị thiếu, hãy trả lỗi validation. Nếu trường tùy chọn có mặc định, tài liệu phải nêu rõ mặc định được áp dụng ở server và trong hoàn cảnh nào. Không dùng giá trị mặc định để bỏ qua dữ liệu sai định dạng.

## 4. Chuyển đổi số một cách nghiêm ngặt

Số là nhóm dễ bị thay đổi ý nghĩa do ép kiểu, làm tròn, giới hạn độ chính xác hoặc khác biệt locale.

### 4.1 Kiểm tra toàn bộ biểu diễn

Một số hàm parse chỉ đọc phần đầu chuỗi. Ví dụ, một parser số nguyên có thể đọc “12abc” thành 12. Nếu ứng dụng chỉ kiểm tra kết quả, phần đuôi không hợp lệ có thể bị bỏ qua.

Với trường nhận số nguyên dưới dạng chuỗi, cần:

1. Xác nhận kiểu đầu vào đúng như hợp đồng.
2. Kiểm tra toàn bộ chuỗi khớp định dạng cho phép.
3. Parse bằng API phù hợp.
4. Kiểm tra số hữu hạn và miền giá trị.
5. Kiểm tra độ chính xác an toàn nếu runtime có giới hạn.
6. Chỉ sau đó mới dùng giá trị trong nghiệp vụ.

Ví dụ:

~~~ts
function parseQuantity(raw: unknown): number {
  if (typeof raw !== "string") {
    throw new Error("Quantity must be a string");
  }

  // Chấp nhận số nguyên thập phân không dấu, không khoảng trắng,
  // không ký pháp khoa học và không có ký tự thừa.
  if (!/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new Error("Invalid quantity format");
  }

  const value = Number(raw);

  if (!Number.isSafeInteger(value) || value < 1 || value > 500) {
    throw new Error("Quantity out of range");
  }

  return value;
}
~~~

Định dạng chấp nhận cần phù hợp với hợp đồng thực tế. Nếu API nhận JSON number thay vì string, kiểm tra typeof và Number.isSafeInteger trực tiếp, không tự chuyển kiểu trước.

### 4.2 Không dùng số thực nhị phân cho tiền

Nhiều runtime biểu diễn số thực bằng dấu phẩy động nhị phân. Một số số thập phân quen thuộc không thể biểu diễn chính xác; phép cộng và so sánh có thể tạo sai số.

Đối với tiền:

- Dùng số nguyên theo đơn vị nhỏ nhất khi quy tắc tiền tệ cho phép, ví dụ số xu hoặc đồng.
- Hoặc dùng kiểu decimal chính xác từ thư viện phù hợp.
- Xác định rõ số chữ số thập phân theo từng loại tiền; không mặc định mọi tiền tệ đều có hai chữ số.
- Kiểm tra giới hạn tối đa, tối thiểu và quy tắc làm tròn.
- Không làm tròn âm thầm trước khi kiểm tra. Nếu cần làm tròn, quy định rõ phương pháp và thời điểm.
- Khi truyền qua JSON, thống nhất biểu diễn số nguyên hoặc chuỗi decimal theo hợp đồng để tránh client khác mất độ chính xác.

Ví dụ, một hệ thống có thể nhận amountMinor là số nguyên và currency là enum được hỗ trợ. Server kiểm tra cả hai trước khi tính toán; không nhận chuỗi “1,000” rồi tự đoán dấu phẩy là phân tách hàng nghìn hay dấu thập phân.

### 4.3 Kiểm tra giới hạn và giá trị đặc biệt

Tùy ngôn ngữ, cần từ chối các giá trị như NaN, Infinity, -Infinity, số vượt miền, số âm khi không được phép và số có phần thập phân ở trường integer.

Không chỉ kiểm tra kiểu “là number”. Hãy kiểm tra:

- Số hữu hạn.
- Số nguyên nếu trường yêu cầu.
- Miền min/max.
- Độ chính xác và số chữ số.
- Quy tắc dấu âm, số 0 và số âm không.
- Tràn số trong phép tính sau khi parse.

Với phép nhân số lượng và đơn giá, kiểm tra cả kết quả trung gian để tránh overflow. Kiểu dữ liệu đầu vào hợp lệ không bảo đảm phép tính sau đó không tràn.

## 5. Chuyển đổi boolean và enum theo allowlist

### 5.1 Boolean phải có biểu diễn được công bố

Không dùng truthiness của ngôn ngữ để diễn giải một chuỗi từ request. Trong JavaScript, chuỗi “false” là truthy; vì vậy Boolean("false") cho kết quả true. Chuỗi “0” cũng là truthy.

Nếu API yêu cầu JSON boolean, chỉ nhận true hoặc false ở đúng kiểu boolean. Nếu biểu mẫu HTML gửi chuỗi, quy định chính xác các giá trị được chấp nhận và từ chối phần còn lại.

~~~ts
function parseBoolean(raw: unknown): boolean {
  if (typeof raw === "boolean") {
    return raw;
  }

  if (raw === "true") return true;
  if (raw === "false") return false;

  throw new Error("Invalid boolean representation");
}
~~~

Không tự chấp nhận thêm "yes", "on", "1", "enabled" nếu hợp đồng chưa quy định. Càng nhiều biểu diễn, càng nhiều khác biệt giữa client, server, log và hệ thống tích hợp.

Với cờ liên quan quyền hoặc bảo mật, tốt nhất không nhận cờ quyết định đặc quyền từ người dùng. Ví dụ, isAdmin phải được xác định từ dữ liệu quyền đã được xác thực ở server, không parse từ request body.

### 5.2 Enum không nên tự rơi về trạng thái mặc định

Nếu trường status chỉ cho phép pending, approved hoặc rejected, hãy dùng allowlist chính xác. Giá trị lạ cần bị từ chối hoặc xử lý theo một nhánh tương thích được thiết kế rõ.

Không tự chuyển mọi trạng thái không biết thành pending nếu việc đó có thể làm thay đổi luồng phê duyệt hoặc cho phép thao tác ngoài dự kiến. Khi mở rộng enum, cần cân nhắc consumer cũ: consumer có thể từ chối giá trị mới, cách ly message hoặc xử lý trường hợp chưa biết một cách an toàn. Không âm thầm coi giá trị lạ là một trạng thái hợp lệ khác.

~~~ts
const allowedStatuses = ["pending", "approved", "rejected"] as const;
type Status = (typeof allowedStatuses)[number];

function parseStatus(raw: unknown): Status {
  if (
    typeof raw !== "string" ||
    !allowedStatuses.includes(raw as Status)
  ) {
    throw new Error("Unsupported status");
  }

  return raw as Status;
}
~~~

## 6. Định danh không phải lúc nào cũng là số

Mã khách hàng, mã đơn hàng, số điện thoại, mã bưu chính, số tài khoản hiển thị và mã tích hợp có thể chỉ gồm chữ số nhưng vẫn là chuỗi định danh.

Nếu chuyển “000731” thành số 731, ứng dụng đã làm mất thông tin. Các hệ thống khác có thể coi hai giá trị đó là hai mã khác nhau. Việc chuyển đổi còn có thể làm sai chữ ký, cache key, đường dẫn hoặc đối chiếu dữ liệu.

Quy tắc:

- Giữ ID dạng chuỗi nếu hợp đồng xác định nó là identifier.
- Kiểm tra độ dài và tập ký tự được phép.
- Không trim, đổi chữ hoa/thường hoặc chuẩn hóa Unicode trừ khi quy tắc định danh quy định.
- Không tự chuyển ID sang số để tiện so sánh.
- Dùng kiểu riêng hoặc wrapper type trong code để phân biệt identifier với quantity.
- Kiểm tra quyền truy cập tài nguyên sau khi parse ID; ID hợp lệ không chứng minh caller có quyền.

Ví dụ:

~~~ts
type CustomerId = string & { readonly __brand: "CustomerId" };

function parseCustomerId(raw: unknown): CustomerId {
  if (
    typeof raw !== "string" ||
    !/^[0-9]{6,12}$/.test(raw)
  ) {
    throw new Error("Invalid customer identifier");
  }

  return raw as CustomerId;
}
~~~

Kiểu branded trong TypeScript hỗ trợ phân biệt ở thời điểm biên dịch; nó không tự xác thực dữ liệu runtime. Hàm parse mới là nơi thực hiện kiểm tra đầu vào.

## 7. Ngày giờ, múi giờ và thời hạn

Ngày giờ dễ bị diễn giải khác nhau giữa trình duyệt, server, database và dịch vụ tích hợp.

Một chuỗi như 04/05/2026 có thể được hiểu là ngày 4 tháng 5 hoặc ngày 5 tháng 4 tùy locale. Một timestamp không có offset có thể bị diễn giải theo múi giờ mặc định của môi trường. Những khác biệt này ảnh hưởng tới hạn thanh toán, phiên đăng nhập, thời hạn token, lịch hẹn và cửa sổ replay.

### 7.1 Quy định định dạng rõ ràng

- Dùng định dạng có cấu trúc và được công bố, thường là ISO 8601/RFC 3339 cho timestamp có offset.
- Nếu trường chỉ là ngày lịch, dùng kiểu date-only và không tự chuyển thành timestamp UTC nếu nghiệp vụ không yêu cầu.
- Nếu trường là một thời điểm tuyệt đối, yêu cầu offset hoặc quy định rõ cách diễn giải múi giờ.
- Parse bằng thư viện có hỗ trợ định dạng nghiêm ngặt; không dựa vào parser phụ thuộc locale.
- Kiểm tra ngày có tồn tại, miền thời gian, độ chính xác và các giới hạn nghiệp vụ.
- Quy định cách xử lý thời điểm không tồn tại hoặc lặp lại khi chuyển giờ mùa hè ở các múi giờ có DST.

### 7.2 Không dùng múi giờ mặc định của máy chủ

Cùng một chuỗi thời gian có thể được hiểu khác nếu một server chạy UTC còn server khác chạy múi giờ địa phương. Hãy lưu thời điểm tuyệt đối theo quy ước thống nhất và giữ thông tin múi giờ riêng khi nghiệp vụ cần tái hiện giờ địa phương.

Với hạn dùng token hoặc webhook timestamp, so sánh thời điểm đã parse theo cùng một chuẩn thời gian. Không dùng chuỗi ngày chưa được kiểm tra trực tiếp trong phép so sánh.

## 8. Unicode, khoảng trắng và chuẩn hóa chuỗi

Chuỗi không chỉ gồm các ký tự ASCII. Unicode cho phép một số ký tự có nhiều biểu diễn tương đương; ký tự nhìn giống nhau có thể có mã khác nhau. Khoảng trắng cũng có nhiều loại và không phải trường nào cũng được phép trim giống nhau.

- Xác định có chuẩn hóa Unicode hay không, và dùng cùng một dạng ở nơi so sánh, tìm kiếm và kiểm tra uniqueness.
- Không tự loại bỏ mọi ký tự không phải ASCII. Điều đó có thể làm hỏng tên người, địa chỉ hoặc nội dung đa ngôn ngữ.
- Với username hoặc identifier, quy định rõ chữ hoa/thường, normalization form và tập ký tự được phép.
- Với mật khẩu, không tự trim hoặc đổi hoa/thường; thay đổi như vậy làm đổi bí mật người dùng đã nhập.
- Với dữ liệu văn bản, có thể trim khoảng trắng ở hai đầu nếu hợp đồng cho phép; không tự gộp khoảng trắng bên trong nếu điều đó làm thay đổi nội dung.
- Giới hạn độ dài theo đơn vị được định nghĩa. Byte, code point và grapheme cluster không giống nhau.

Canonicalization phải nhất quán giữa kiểm tra và sử dụng. Nếu validator chuẩn hóa một cách nhưng database collation hoặc hệ thống downstream chuẩn hóa cách khác, có thể phát sinh trùng định danh hoặc bypass kiểm tra.

## 9. Array, object và cấu trúc lồng nhau

Một API có thể nhận mảng, object hoặc trường lặp. Không tự chuyển một giá trị đơn thành mảng hoặc ngược lại nếu hợp đồng không cho phép.

Ví dụ, một endpoint mong đợi danh sách recipient nhưng nhận một chuỗi. Nếu middleware tự bọc chuỗi thành mảng, client có thể vô tình gửi dữ liệu sai mà server vẫn thực hiện thao tác. Ngược lại, nếu chỉ lấy phần tử đầu tiên của mảng, phần tử còn lại có thể bị bỏ qua mà không có cảnh báo.

Với object:

- Kiểm tra kiểu object thực tế, từ chối null và array nếu schema yêu cầu object.
- Kiểm tra field bắt buộc, kiểu từng field, độ sâu và số lượng phần tử.
- Xác định chính sách cho thuộc tính không biết: từ chối, bỏ qua có kiểm soát hoặc giữ lại trong vùng dữ liệu mở rộng. Không dùng object tùy ý để cập nhật model.
- Tránh merge object không tin cậy vào object cấu hình hoặc object quyền. Các key đặc biệt có thể gây prototype pollution hoặc thay đổi thuộc tính ngoài dự kiến trong một số runtime.
- Chỉ ánh xạ field được phép vào model nội bộ; tránh mass assignment toàn bộ request body.
- Với danh sách có ý nghĩa tập hợp, xác định có cho phép phần tử trùng lặp hay không. Không tự loại bỏ trùng nếu thứ tự hoặc số lần xuất hiện mang ý nghĩa.

Ví dụ, thay vì gán toàn bộ payload vào đối tượng người dùng, hãy tạo một object chỉ gồm các trường được phép cập nhật sau khi kiểm tra từng trường.

## 10. Schema validation và ràng buộc ở database

Schema giúp biến hợp đồng kiểu dữ liệu thành quy tắc có thể kiểm tra tự động. Một schema tốt có thể quy định:

- Kiểu dữ liệu và trường bắt buộc.
- Giá trị null có được phép hay không.
- minLength, maxLength, minimum, maximum và pattern.
- Enum và số lượng phần tử.
- Độ sâu hoặc giới hạn kích thước thông qua cấu hình parser hoặc lớp bao quanh.
- Chính sách thuộc tính không biết, ví dụ additionalProperties false nếu API cần từ chối field ngoài hợp đồng.
- Phiên bản schema và quy tắc tương thích.

Lưu ý rằng một số validator coi format như email hoặc date-time là annotation nếu chưa bật kiểm tra format. Cần cấu hình và kiểm thử thư viện; không giả định khai báo format tự động xác thực mọi trường hợp.

Validation ở tầng API không thay thế ràng buộc database. Database nên có các ràng buộc phù hợp như NOT NULL, CHECK, UNIQUE, foreign key và kiểu cột chính xác để bảo vệ tính toàn vẹn khi có nhiều đường ghi dữ liệu.

Tuy nhiên, không nên chỉ dựa vào database để tạo thông báo cho người dùng. Hãy kiểm tra sớm ở tầng ứng dụng để trả lỗi có ý nghĩa, rồi dùng constraint ở database như lớp bảo vệ cuối cùng chống race condition hoặc đường ghi bị bỏ sót.

## 11. Chuyển đổi dữ liệu giữa các hệ thống

Dữ liệu có thể đi qua API gateway, ứng dụng, message broker, ETL, database và dịch vụ đối tác. Mỗi tầng có thể có quy tắc kiểu khác nhau.

- Giữ schema version và content type rõ ràng.
- Tránh serialize số lớn thành number nếu client JavaScript có thể mất độ chính xác; dùng chuỗi theo hợp đồng khi cần.
- Không để một hệ thống chuyển null thành chuỗi "null" hoặc chuỗi rỗng mà không có quy tắc.
- Xác định encoding ký tự, timezone và decimal scale ở ranh giới tích hợp.
- Khi nâng schema, có kế hoạch cho consumer cũ và message đến trễ.
- Từ chối hoặc cách ly message có kiểu không tương thích; không tự đổi sang kiểu gần nhất.
- Khi import CSV hoặc spreadsheet, không suy đoán kiểu chỉ từ một vài dòng đầu. Cột mã định danh, số điện thoại hoặc mã bưu chính thường cần giữ dạng chuỗi.
- Khi export CSV, xử lý riêng rủi ro formula injection nếu dữ liệu có thể được mở bằng ứng dụng bảng tính.

Không nên cho phép hệ thống downstream tự đoán kiểu dựa trên cách hiển thị. Một giá trị đã được định nghĩa là identifier phải tiếp tục là identifier ở mọi tầng.

## 12. Không nhầm kiểu dữ liệu với quyền hạn

Kiểu dữ liệu hợp lệ chỉ trả lời giá trị có đúng dạng hay không. Nó không trả lời người gửi có quyền đặt giá trị đó hay không.

Ví dụ:

- userId là chuỗi đúng định dạng nhưng có thể thuộc người khác.
- tenantId là UUID hợp lệ nhưng không được lấy từ payload làm tenant hiện hành.
- role là enum hợp lệ nhưng caller không được tự thay đổi role.
- amount là số nguyên hợp lệ nhưng vẫn phải kiểm tra giới hạn giao dịch, sở hữu tài khoản và quy tắc phê duyệt.
- isVerified là boolean hợp lệ nhưng chỉ server hoặc quy trình xác minh mới được quyết định.

Tách rõ dữ liệu mô tả yêu cầu của client khỏi dữ liệu ngữ cảnh bảo mật do server xác định. Dùng danh tính từ session/token đã xác thực và kiểm tra quyền trên tài nguyên cụ thể trước khi thực hiện side effect.

## 13. Một luồng xử lý tường minh

Một pipeline xử lý đầu vào có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Raw request"] --> B["Giới hạn kích thước và content type"]
    B --> C["Parse theo định dạng đã công bố"]
    C --> D["Kiểm tra kiểu runtime"]
    D --> E["Canonicalize theo từng trường"]
    E --> F["Validate miền giá trị và schema"]
    F --> G["Kiểm tra nghiệp vụ và quyền"]
    G --> H["Tạo model nội bộ có kiểu rõ ràng"]
    H --> I["Thực hiện transaction và lưu trữ"]
    I --> J["Serialize đầu ra theo hợp đồng"]
~~~

Ví dụ:

~~~ts
type CreateTransfer = {
  sourceAccountId: string;
  destinationAccountId: string;
  amountMinor: number;
  currency: "VND" | "USD";
};

function parseTransfer(input: unknown): CreateTransfer {
  if (
    input === null ||
    typeof input !== "object" ||
    Array.isArray(input)
  ) {
    throw new Error("Invalid request object");
  }

  const value = input as Record<string, unknown>;

  const allowedKeys = new Set([
    "sourceAccountId",
    "destinationAccountId",
    "amountMinor",
    "currency"
  ]);

  for (const key of Object.keys(value)) {
    if (!allowedKeys.has(key)) {
      throw new Error("Unknown field");
    }
  }

  if (
    typeof value.sourceAccountId !== "string" ||
    !/^[A-Z0-9]{8,20}$/.test(value.sourceAccountId)
  ) {
    throw new Error("Invalid source account identifier");
  }

  if (
    typeof value.destinationAccountId !== "string" ||
    !/^[A-Z0-9]{8,20}$/.test(value.destinationAccountId)
  ) {
    throw new Error("Invalid destination account identifier");
  }

  if (
    typeof value.amountMinor !== "number" ||
    !Number.isSafeInteger(value.amountMinor) ||
    value.amountMinor <= 0
  ) {
    throw new Error("Invalid amount");
  }

  if (value.currency !== "VND" && value.currency !== "USD") {
    throw new Error("Unsupported currency");
  }

  return {
    sourceAccountId: value.sourceAccountId,
    destinationAccountId: value.destinationAccountId,
    amountMinor: value.amountMinor,
    currency: value.currency
  };
}
~~~

Đây là ví dụ minh họa cho việc không tự chuyển kiểu. Trong hệ thống thực tế, cần kiểm tra quyền sở hữu source account, quyền chuyển tới destination account, giới hạn giao dịch, số dư, chống gửi lặp và transaction trước khi thực hiện chuyển tiền. Việc parse thành công không cấp quyền thực hiện giao dịch.

## 14. Kiểm thử để phát hiện ép kiểu ngoài ý muốn

Không chỉ kiểm thử giá trị hợp lệ thông thường. Hãy xây dựng bộ test theo từng trường với các nhóm sau:

| Nhóm đầu vào | Ví dụ cần thử | Kết quả mong đợi |
|---|---|---|
| Thiếu và null | Không có field, null | Xử lý đúng hợp đồng từng trường |
| Rỗng và khoảng trắng | "", " ", tab, newline | Từ chối hoặc chuẩn hóa theo quy tắc công bố |
| Số | 0, -1, 1.5, 1e3, NaN, Infinity, số rất lớn | Chỉ nhận biểu diễn và miền giá trị được phép |
| Boolean | true, false, "true", "false", "0", "yes" | Chỉ nhận kiểu hoặc biểu diễn đã công bố |
| Enum | Giá trị đúng, sai chữ hoa/thường, giá trị tương lai | Không tự rơi về enum khác |
| Identifier | "000123", ký tự lạ, quá dài | Giữ nguyên chuỗi và kiểm tra định dạng |
| Date/time | Không offset, ngày không tồn tại, DST, timestamp cũ | Parse theo chuẩn và kiểm tra miền thời gian |
| Unicode | Ký tự tổ hợp, ký tự tương tự, khoảng trắng đặc biệt | Áp dụng canonicalization đúng trường |
| Object/array | Array thay object, field lạ, lồng sâu, phần tử trùng | Từ chối hoặc xử lý theo schema |
| Số tiền | Decimal dài, số vượt miền, currency không hỗ trợ | Không mất độ chính xác hoặc làm tròn âm thầm |

Ngoài unit test cho parser, cần có integration test qua toàn bộ đường đi từ HTTP/message tới database và response. Cùng một giá trị phải được diễn giải nhất quán ở mọi tầng. Kiểm thử thêm các trường hợp nhiều service dùng ngôn ngữ khác nhau để phát hiện khác biệt về số, boolean, timezone và Unicode.

Nên dùng property-based testing hoặc fuzzing cho parser quan trọng: sinh nhiều biểu diễn bất thường, kiểm tra parser luôn từ chối dữ liệu ngoài hợp đồng và không crash hoặc tiêu tốn tài nguyên không giới hạn.

## 15. Các lỗi triển khai thường gặp

- **Dùng Number hoặc parseInt mà không kiểm tra toàn chuỗi:** chấp nhận phần đầu và bỏ qua phần dữ liệu thừa.
- **Dùng truthiness để parse boolean:** chuỗi “false” có thể thành true.
- **Dùng fallback chung cho mọi giá trị:** gộp số 0, chuỗi rỗng, null và giá trị thiếu.
- **Ép ID thành số:** làm mất số 0 đầu hoặc độ chính xác.
- **Dùng float cho tiền:** tạo sai số khi tính toán và đối soát.
- **Dùng parser ngày phụ thuộc locale:** cùng một chuỗi có thể thành ngày khác nhau.
- **Tự đổi enum không biết thành mặc định:** che giấu schema mismatch và thay đổi luồng nghiệp vụ.
- **Merge trực tiếp object request:** cho phép mass assignment hoặc thuộc tính ngoài ý muốn.
- **Chỉ dựa vào type của TypeScript:** kiểu tĩnh bị xóa khi chạy và không xác thực dữ liệu mạng.
- **Chỉ kiểm tra ở database:** lỗi khó hiểu với người dùng và có thể bỏ qua kiểm tra quyền/nghiệp vụ ở ứng dụng.
- **Cho rằng parse thành công đồng nghĩa được phép:** kiểu đúng không chứng minh quyền hoặc tính hợp lệ nghiệp vụ.

## 16. Checklist trước khi phát hành

- [ ] Mỗi trường có hợp đồng kiểu dữ liệu, định dạng và miền giá trị rõ ràng.
- [ ] Thiếu, null, chuỗi rỗng và giá trị mặc định được phân biệt.
- [ ] Không dùng ép kiểu ngầm định để xử lý dữ liệu không tin cậy.
- [ ] Parser kiểm tra toàn bộ biểu diễn và từ chối ký tự thừa.
- [ ] Số được kiểm tra finite, integer, safe range, precision và overflow.
- [ ] Tiền dùng integer minor units hoặc decimal chính xác theo quy tắc tiền tệ.
- [ ] Boolean và enum chỉ nhận biểu diễn trong allowlist.
- [ ] Identifier được giữ dạng chuỗi nếu hợp đồng định nghĩa là chuỗi.
- [ ] Ngày giờ có định dạng, offset, timezone và quy tắc DST rõ ràng.
- [ ] Unicode và khoảng trắng được chuẩn hóa theo từng trường, không áp dụng đại trà.
- [ ] Object/array có schema, giới hạn kích thước và chính sách field không biết.
- [ ] Không mass assign payload vào model hoặc đối tượng quyền.
- [ ] Runtime validation có mặt; không dựa vào type tĩnh.
- [ ] Database có constraint phù hợp như NOT NULL, CHECK, UNIQUE và foreign key.
- [ ] Kiểm tra nghiệp vụ và quyền diễn ra sau parse, trước side effect.
- [ ] Serializer và consumer downstream giữ nguyên kiểu, độ chính xác và ý nghĩa.
- [ ] Có test cho giá trị biên, dữ liệu mơ hồ, Unicode, số lớn và khác biệt giữa các runtime.

## Kết luận

Ép kiểu âm thầm có thể biến một đầu vào sai thành giá trị runtime hợp lệ nhưng mang ý nghĩa khác với điều người gửi cung cấp. Hãy xác định hợp đồng kiểu cho từng trường, phân biệt thiếu/null/rỗng, parse nghiêm ngặt, kiểm tra miền giá trị và từ chối biểu diễn mơ hồ. Giữ identifier dưới dạng identifier, xử lý tiền và thời gian theo quy tắc chính xác, dùng allowlist cho boolean và enum, đồng thời kiểm tra quyền độc lập với kiểu dữ liệu. Khi dữ liệu đi qua API, database và hệ thống tích hợp, mọi tầng cần giữ nguyên ý nghĩa của giá trị đã được xác thực.
