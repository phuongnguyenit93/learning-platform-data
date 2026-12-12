# Kiểm tra quan hệ giữa nhiều trường

Một request có thể chứa nhiều trường mà giá trị của từng trường đều hợp lệ khi xét riêng, nhưng tổ hợp của chúng lại không hợp lệ hoặc làm sai lệch quy tắc bảo mật. Ví dụ, `startDate` và `endDate` đều là ngày hợp lệ nhưng ngày kết thúc lại đứng trước ngày bắt đầu; `contactMethod` chọn SMS nhưng request không có số điện thoại; `countryCode` là một mã quốc gia hợp lệ nhưng `postalCode` không phù hợp với quốc gia đó; hoặc người dùng gửi `role=admin` cùng một trường hồ sơ hợp lệ để tìm cách tự cấp quyền.

**Kiểm tra quan hệ giữa nhiều trường** (cross-field validation) là bước xác minh các bất biến áp dụng cho một nhóm trường, cho toàn bộ đối tượng hoặc cho mối quan hệ giữa dữ liệu request với trạng thái hiện có. Bước này bổ sung cho kiểm tra từng trường, giúp ứng dụng từ chối tổ hợp mâu thuẫn trước khi thực hiện nghiệp vụ, ghi dữ liệu hoặc gọi hệ thống khác.

Trong bảo mật ứng dụng, cần thực hiện kiểm tra ở phía máy chủ trên dữ liệu đã được parse và chuẩn hóa theo chính sách. Kết quả kiểm tra chỉ chứng minh dữ liệu đáp ứng một hợp đồng; nó không tự chứng minh người gửi có quyền thực hiện hành động được mô tả bởi dữ liệu đó.

## 1. Vì sao kiểm tra từng trường là chưa đủ?

Kiểm tra từng trường thường xác minh kiểu, định dạng, độ dài, miền giá trị và tập giá trị được phép. Những kiểm tra đó không thể diễn đạt đầy đủ mọi quy tắc liên quan đến nhiều trường.

| Các trường | Kiểm tra riêng lẻ có thể đạt | Quy tắc quan hệ cần kiểm tra |
|---|---|---|
| `startDate`, `endDate` | Cả hai đều là ngày theo định dạng hợp lệ | `endDate` phải sau `startDate`; khoảng thời gian không vượt giới hạn nghiệp vụ |
| `contactMethod`, `email`, `phone` | Phương thức thuộc enum; email và số điện thoại có định dạng hợp lệ | Phương thức đã chọn phải có thông tin liên hệ tương ứng; không được có tổ hợp mâu thuẫn |
| `countryCode`, `postalCode` | Mã quốc gia và mã bưu chính đều là chuỗi hợp lệ | Mã bưu chính phải tuân theo quy tắc của quốc gia được chọn |
| `paymentMethod`, `cardToken`, `bankAccount` | Mỗi trường có thể có định dạng hợp lệ | Chỉ thông tin thanh toán phù hợp với phương thức đã chọn mới được chấp nhận |
| `accountType`, `organizationName` | Loại tài khoản là giá trị được hỗ trợ; tên tổ chức không rỗng | Tài khoản doanh nghiệp cần tổ chức; tài khoản cá nhân không được tự khai báo một số trường quản trị |
| `fileName`, `declaredContentType`, nội dung file | Tên, MIME type và dữ liệu đều có thể có dạng hợp lệ | Phần mở rộng, loại nội dung thực và loại file được nghiệp vụ cho phép phải nhất quán |

Nếu ứng dụng chỉ kiểm tra từng trường, các tổ hợp không nhất quán có thể đi vào tầng nghiệp vụ và tạo ra lỗi như bỏ qua bước xác minh, áp dụng nhầm hạn mức, xử lý sai thanh toán, lưu metadata giả hoặc vượt qua kiểm soát truy cập.

## 2. Phân loại quy tắc quan hệ

Trước khi viết validator, hãy diễn đạt quy tắc bằng ngôn ngữ nghiệp vụ và xác định các trường tham gia. Những nhóm thường gặp gồm:

### 2.1. Quan hệ thứ tự và khoảng giá trị

Một trường phải lớn hơn, nhỏ hơn hoặc nằm trong khoảng được xác định bởi trường khác. Ví dụ:

- Ngày kết thúc phải sau ngày bắt đầu.
- Số lượng đặt mua phải không vượt số lượng yêu cầu hoặc hạn mức áp dụng.
- `minimumAge` không được lớn hơn `maximumAge`.
- `minPrice` không được lớn hơn `maxPrice`.

Không chỉ kiểm tra hai đầu mút. Nếu nghiệp vụ có giới hạn về độ dài khoảng thời gian, số lượng hoặc tổng giá trị, phải kiểm tra giới hạn đó trên tổ hợp đã được parse thành kiểu dữ liệu phù hợp.

### 2.2. Trường bắt buộc có điều kiện

Sự hiện diện của một trường phụ thuộc vào giá trị của trường khác. Ví dụ:

- Chọn `deliveryMethod=home` thì cần địa chỉ giao hàng.
- Chọn `contactMethod=sms` thì cần số điện thoại.
- Bật `companyAccount=true` thì cần thông tin tổ chức.
- Chọn `paymentMethod=card` thì cần token thanh toán hợp lệ do nhà cung cấp phát hành.

Phải phân biệt trường bị thiếu, `null`, chuỗi rỗng và trường có giá trị. Các trạng thái này có thể mang ý nghĩa khác nhau, đặc biệt trong API cập nhật từng phần.

### 2.3. Quan hệ loại trừ hoặc lựa chọn đúng một

Một số trường không được xuất hiện đồng thời hoặc yêu cầu đúng một lựa chọn. Ví dụ, request chỉ được chọn một trong `personalTaxId` và `businessTaxId`; một cấu hình chỉ được chọn một phương thức xác thực chính; hoặc một trong email và số điện thoại phải được dùng làm kênh liên hệ chính.

Không dùng kiểm tra kiểu “có ít nhất một trường” nếu quy tắc thực tế yêu cầu “có đúng một trường”. Với nhiều lựa chọn, hãy xác định rõ trường hợp cho phép nhiều lựa chọn, trường hợp cấm kết hợp và trường hợp cần đúng một lựa chọn.

### 2.4. Quan hệ phụ thuộc và tổng hợp

Một giá trị được tính từ nhiều trường hoặc phụ thuộc vào trạng thái của cả nhóm. Ví dụ:

- Tổng các dòng hàng phải bằng tổng đơn hàng theo quy tắc làm tròn đã công bố.
- `currency` phải phù hợp với loại tài khoản hoặc thị trường được hỗ trợ.
- Nếu bật TLS thì cấu hình chứng chỉ và khóa phải cùng hiện diện và khớp nhau.
- Nếu bật tính năng xuất dữ liệu thì phải có định dạng xuất nằm trong allowlist.

Với tiền tệ, không cộng hoặc so sánh trực tiếp các số tiền thuộc đơn vị tiền khác nhau. Dùng kiểu decimal hoặc số nguyên theo đơn vị nhỏ nhất, gắn rõ mã tiền tệ và áp dụng quy tắc làm tròn nhất quán.

### 2.5. Quan hệ với danh tính và trạng thái hiện có

Một số quy tắc cần so sánh request với dữ liệu đã lưu hoặc danh tính đã xác thực. Ví dụ:

- Người dùng chỉ được cập nhật địa chỉ thuộc tài khoản của mình.
- `tenantId` trong payload phải tương ứng với tenant lấy từ phiên đăng nhập hoặc token đã xác minh.
- Chỉ chủ sở hữu hoặc người được ủy quyền mới được đổi người nhận của một đơn hàng.
- Chỉ cho phép chuyển trạng thái đơn hàng từ trạng thái hiện tại sang một trạng thái tiếp theo hợp lệ.

Đây là nơi cần tách biệt **validation** với **authorization**. Kiểm tra rằng `tenantId` có định dạng hợp lệ không chứng minh người gửi thuộc tenant đó. Với trường định danh hoặc quyền hạn, ứng dụng nên lấy giá trị có thẩm quyền từ ngữ cảnh đã xác thực, kiểm tra quyền trên tài nguyên và không tin giá trị do client tự khai báo.

## 3. Quy trình kiểm tra an toàn

Một quy trình rõ ràng giúp mọi lớp của ứng dụng áp dụng cùng cách diễn giải dữ liệu:

```mermaid
flowchart TD
    A[Request không tin cậy] --> B[Giới hạn kích thước và parse cấu trúc]
    B --> C[Validate kiểu và từng trường]
    C --> D[Canonicalize theo chính sách]
    D --> E[Kiểm tra quan hệ giữa các trường]
    E --> F[Kiểm tra trạng thái và quyền trên tài nguyên]
    F --> G[Áp dụng bất biến trong transaction]
    G --> H[Encode dữ liệu tại output sink]
```

Thứ tự cụ thể giữa parse, chuẩn hóa và kiểm tra trường phụ thuộc vào loại dữ liệu. Quy tắc chung là phép kiểm tra quan hệ phải dùng các giá trị đã có một cách diễn giải duy nhất. Nếu phép so sánh phụ thuộc vào dạng chuẩn, hãy canonicalize trước rồi mới so sánh. Không kiểm tra một biểu diễn rồi để tầng sau decode, chuẩn hóa hoặc diễn giải lại theo cách khác.

Các bước có thể triển khai như sau:

1. **Giới hạn và parse:** giới hạn kích thước request, số trường, độ sâu object và số phần tử mảng. Parse bằng parser an toàn, từ chối cấu trúc sai và xử lý rõ khóa trùng.
2. **Validate từng trường:** kiểm tra kiểu, định dạng, độ dài, miền giá trị và enum. Từ chối trường không được khai báo nếu hợp đồng API yêu cầu schema nghiêm ngặt.
3. **Canonicalize:** chuẩn hóa các giá trị cần có biểu diễn thống nhất, chẳng hạn mã quốc gia, định dạng ngày hoặc đường dẫn. Không tự ý biến đổi dữ liệu mà nghiệp vụ cần giữ nguyên, như mật khẩu.
4. **Validate quan hệ:** áp dụng các bất biến giữa trường với trường và giữa các nhóm trường. Tập trung quy tắc tại một lớp/domain validator để các endpoint không tự viết những phiên bản khác nhau.
5. **Kiểm tra quyền và trạng thái:** đối chiếu tài nguyên với danh tính đã xác thực, tenant, trạng thái hiện tại và chính sách phân quyền.
6. **Bảo vệ tính nhất quán khi ghi:** dùng transaction, constraint hoặc cơ chế đồng bộ thích hợp cho các quy tắc phụ thuộc vào trạng thái có thể thay đổi đồng thời.
7. **Bảo vệ dữ liệu đầu ra:** nếu dữ liệu đã kiểm tra được đưa vào HTML, JavaScript, URL, JSON, SQL, shell hoặc log, vẫn phải dùng cơ chế encoding, serialization hoặc parameterization đúng ngữ cảnh tại điểm sử dụng.

## 4. Ví dụ triển khai

### 4.1. Kiểm tra ngày bắt đầu và ngày kết thúc

Giả sử API nhận một khoảng thời gian đặt lịch. Hai ngày phải hợp lệ theo định dạng `YYYY-MM-DD`, ngày kết thúc phải sau ngày bắt đầu và khoảng thời gian không vượt quá giới hạn đã định.

```ts
type DateRangeInput = {
  startDate: string;
  endDate: string;
};

type ValidationIssue = {
  path: string;
  code: string;
};

function parseDateOnly(value: string): Date | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;

  const parsed = new Date(`${value}T00:00:00.000Z`);
  if (Number.isNaN(parsed.valueOf())) return null;
  if (parsed.toISOString().slice(0, 10) !== value) return null;
  return parsed;
}

function validateDateRange(input: DateRangeInput): ValidationIssue[] {
  const issues: ValidationIssue[] = [];
  const start = parseDateOnly(input.startDate);
  const end = parseDateOnly(input.endDate);

  if (!start) issues.push({ path: 'startDate', code: 'invalid_date' });
  if (!end) issues.push({ path: 'endDate', code: 'invalid_date' });

  if (start && end) {
    if (end.getTime() <= start.getTime()) {
      issues.push({ path: 'endDate', code: 'must_be_after_start_date' });
    }

    const days = (end.getTime() - start.getTime()) / 86_400_000;
    if (days > 90) {
      issues.push({ path: 'endDate', code: 'range_exceeds_limit' });
    }
  }

  return issues;
}
```

Trong ví dụ này, hàm quan hệ chỉ so sánh hai giá trị sau khi mỗi ngày đã được parse và kiểm tra. Vì đầu vào là ngày lịch, ví dụ dùng biểu diễn UTC ở nửa đêm để tránh so sánh hai chuỗi ngày theo múi giờ máy chủ. Với lịch hẹn theo thời điểm thực, cần parse timestamp có offset hoặc chuyển đổi qua múi giờ IANA đã được xác thực; không tự giả định múi giờ của máy chủ là múi giờ của người dùng. Trong hệ thống thực tế, có thể dùng kiểu `PlainDate` hoặc thư viện ngày giờ có hỗ trợ ngày lịch để tránh tự xử lý các trường hợp đặc biệt.

### 4.2. Trường bắt buộc theo phương thức liên hệ

Giả sử người dùng chọn email hoặc SMS làm kênh liên hệ chính. Quy tắc yêu cầu đúng một thông tin tương ứng với phương thức đã chọn.

```ts
type ContactInput = {
  contactMethod: 'email' | 'sms';
  email?: string;
  phone?: string;
};

function validateContact(input: ContactInput): ValidationIssue[] {
  const issues: ValidationIssue[] = [];
  const hasEmail = Boolean(input.email);
  const hasPhone = Boolean(input.phone);

  if (input.contactMethod === 'email') {
    if (!hasEmail) {
      issues.push({ path: 'email', code: 'required_for_contact_method' });
    }
    if (hasPhone) {
      issues.push({ path: 'phone', code: 'not_allowed_for_contact_method' });
    }
  }

  if (input.contactMethod === 'sms') {
    if (!hasPhone) {
      issues.push({ path: 'phone', code: 'required_for_contact_method' });
    }
    if (hasEmail) {
      issues.push({ path: 'email', code: 'not_allowed_for_contact_method' });
    }
  }

  return issues;
}
```

Đoạn code giả định các trường đã được kiểm tra kiểu, độ dài và định dạng trước đó. Nếu sản phẩm cho phép lưu cả email và số điện thoại nhưng chỉ chọn một kênh gửi, hãy mô tả quy tắc khác: trường liên hệ phụ được phép lưu, còn `contactMethod` chỉ quyết định kênh được sử dụng. Validator phải phản ánh hợp đồng thật của API, không tự suy diễn rằng trường phụ luôn bị cấm.

### 4.3. Quan hệ giữa loại thanh toán và dữ liệu thanh toán

Nếu `paymentMethod` là `card`, request cần một payment token hợp lệ; nếu là `bank_transfer`, request có thể cần một mã tham chiếu theo quy trình của nhà cung cấp. Không chấp nhận mọi trường cùng lúc rồi để tầng thanh toán tự đoán trường nào có hiệu lực.

Một thiết kế tốt là biểu diễn lựa chọn bằng cấu trúc phân biệt rõ ràng:

```ts
type PaymentDetails =
  | { method: 'card'; paymentToken: string }
  | { method: 'bank_transfer'; transferReference: string };
```

Schema parser cần từ chối trường không phù hợp với nhánh đã chọn và kiểm tra định dạng token/reference. Máy chủ vẫn phải xác minh token với nhà cung cấp thanh toán, số tiền, tiền tệ và trạng thái giao dịch. Một token có định dạng đúng không chứng minh rằng giao dịch đã được thanh toán.

## 5. Canonicalization trước khi so sánh

Hai trường có thể biểu diễn cùng một giá trị theo nhiều cách. Nếu kiểm tra quan hệ trên các biểu diễn khác nhau, ứng dụng có thể đưa ra quyết định sai hoặc để các tầng diễn giải không nhất quán.

Ví dụ:

- Chuẩn hóa mã quốc gia và mã tiền tệ thành dạng chuẩn theo danh sách được hỗ trợ trước khi tra cứu quy tắc tương ứng.
- Parse ngày và timestamp thành kiểu ngày/giờ có ngữ nghĩa rõ ràng trước khi so sánh.
- Chuẩn hóa đường dẫn theo quy tắc hệ điều hành trước khi xác minh hai đường dẫn có trùng nhau hoặc nằm trong cùng thư mục cho phép.
- Chuẩn hóa Unicode theo chính sách của trường dữ liệu trước khi kiểm tra trùng lặp hoặc so sánh định danh.

Canonicalization không phải là xóa ký tự đáng ngờ cho đến khi chuỗi có vẻ hợp lệ. Không được áp dụng một phép biến đổi chung cho mọi trường: tên hiển thị, email, mật khẩu, mã định danh và đường dẫn có yêu cầu khác nhau. Với mật khẩu, thông thường phải so sánh đúng giá trị người dùng nhập sau khi giải mã request theo giao thức; tự ý trim, đổi chữ hoa/thường hoặc normalize có thể làm thay đổi bí mật mà người dùng muốn đặt.

Sau khi chuẩn hóa, hãy dùng cùng một giá trị chuẩn cho validation, tra cứu và lưu trữ. Nếu tầng validation kiểm tra một giá trị nhưng tầng truy cập dữ liệu dùng giá trị chưa chuẩn hóa, có thể xuất hiện lỗi bypass do hai cách diễn giải khác nhau.

## 6. Kiểm tra quan hệ với trạng thái hiện có và quyền truy cập

Kiểm tra nhiều trường trong request thường chưa đủ khi quy tắc phụ thuộc vào dữ liệu đã lưu. Ví dụ, request có `orderId`, `tenantId` và `newOwnerId`; cả ba đều có định dạng hợp lệ nhưng người gửi có thể không sở hữu đơn hàng hoặc không có quyền chuyển quyền sở hữu.

Áp dụng các nguyên tắc sau:

- Lấy danh tính người dùng và tenant từ phiên hoặc token đã xác minh; không dùng giá trị trong payload làm nguồn xác thực.
- Tải tài nguyên theo phạm vi mà người dùng được phép truy cập, ví dụ truy vấn đơn hàng trong tenant hiện tại thay vì tải toàn cục rồi tin `tenantId` từ client.
- Kiểm tra quyền trên hành động cụ thể và trạng thái hiện tại của tài nguyên.
- Chỉ nhận các trường có thể thay đổi theo hợp đồng endpoint. Không bind toàn bộ request vào entity có chứa `ownerId`, `role`, `isAdmin`, `tenantId` hoặc trạng thái nội bộ.
- Khi quy tắc phụ thuộc vào nhiều bản ghi, dùng transaction hoặc cơ chế nhất quán phù hợp để kiểm tra và cập nhật cùng một trạng thái logic.

Ví dụ, kiểm tra `availableSeats >= requestedSeats` rồi sau đó mới cập nhật số chỗ có thể bị race condition nếu hai request chạy đồng thời. Cả hai request có thể cùng thấy đủ chỗ và cùng được chấp nhận. Hãy thực hiện cập nhật có điều kiện trong transaction, dùng khóa phù hợp hoặc constraint ở cơ sở dữ liệu để bảo đảm số chỗ không âm và không vượt hạn mức.

Các bất biến đơn giản giữa cột có thể được bảo vệ thêm bằng constraint của cơ sở dữ liệu, chẳng hạn `end_date > start_date`. Với quy tắc liên quan đến nhiều bản ghi hoặc trạng thái thay đổi liên tục, cần thiết kế transaction/isolation hoặc thao tác nguyên tử; một lần validation trước khi ghi không đủ để bảo đảm trạng thái không đổi.

## 7. API cập nhật từng phần và dữ liệu thiếu

API `PATCH` có một vấn đề riêng: request thường chỉ gửi các trường muốn thay đổi. Không thể mặc định rằng trường bị thiếu đồng nghĩa với `null`, chuỗi rỗng hoặc giá trị cũ.

Ví dụ, một tài nguyên đang có `startDate` và `endDate`. Client chỉ gửi `endDate` mới. Validator phải kiểm tra `endDate` mới với `startDate` hiện tại trong tài nguyên sau khi áp dụng bản cập nhật, đồng thời xác minh người dùng có quyền thay đổi trường đó.

Một quy trình an toàn cho `PATCH`:

1. Parse payload theo schema cho phép cập nhật; phân biệt rõ field bị thiếu, `null` và giá trị cụ thể.
2. Tải trạng thái hiện tại trong phạm vi người dùng được phép truy cập.
3. Tạo đối tượng kết quả bằng cách áp dụng đúng các trường được phép cập nhật; không merge mù quáng payload vào toàn bộ entity.
4. Validate từng trường và tất cả quan hệ trên đối tượng kết quả hoàn chỉnh.
5. Kiểm tra lại quyền, trạng thái và các bất biến động.
6. Ghi thay đổi trong transaction hoặc với điều kiện phiên bản để tránh ghi đè cập nhật đồng thời.

Không cho phép client bỏ qua một trường quan trọng để tránh kiểm tra quan hệ. Với quy tắc phụ thuộc vào dữ liệu cũ, phải dùng trạng thái hiện tại đã được máy chủ đọc và xác minh.

## 8. Xử lý lỗi và bảo vệ đầu ra

Khi một quan hệ không hợp lệ, phản hồi nên chỉ rõ trường hoặc nhóm trường liên quan bằng mã lỗi ổn định, ví dụ `endDate: must_be_after_start_date`. Điều này giúp client hiển thị lỗi đúng vị trí và giúp hệ thống kiểm thử dễ dàng.

Không cần trả lại nguyên giá trị người dùng gửi, nội dung bí mật, token, đường dẫn nội bộ hoặc toàn bộ object đã parse. Không ghi nguyên payload chứa mật khẩu, thông tin thanh toán hay dữ liệu cá nhân vào log. Có thể ghi mã lỗi, endpoint, correlation ID và tên trường đã phân loại; nếu cần lưu dữ liệu để điều tra, phải có chính sách truy cập và lưu giữ riêng.

Thông báo lỗi cũng là dữ liệu đầu ra. Nếu hiển thị tên trường, giá trị hoặc nội dung lỗi trong giao diện web, hãy dùng template có HTML auto-escaping. Khi trả JSON, dùng serializer chuẩn. Khi ghi log, dùng structured logging và xử lý ký tự điều khiển. Việc dữ liệu đã vượt qua cross-field validation không làm cho nó an toàn trong HTML, JavaScript, URL, JSON, shell hoặc log.

## 9. Kiểm thử các tổ hợp trường

Kiểm thử quan hệ cần bao phủ các tổ hợp, không chỉ danh sách giá trị hợp lệ của từng trường.

| Nhóm kiểm thử | Ví dụ |
|---|---|
| Trường hợp hợp lệ | Ngày kết thúc sau ngày bắt đầu; phương thức liên hệ có dữ liệu tương ứng |
| Biên | Hai ngày bằng nhau; khoảng thời gian đúng bằng giới hạn; số lượng bằng hạn mức |
| Mâu thuẫn | Chọn SMS nhưng chỉ gửi email; chọn thẻ nhưng gửi dữ liệu chuyển khoản |
| Thiếu có điều kiện | Bật giao hàng tận nhà nhưng không có địa chỉ; bật TLS nhưng thiếu chứng chỉ |
| Loại trừ | Gửi đồng thời hai mã định danh mà hợp đồng yêu cầu đúng một |
| Chuẩn hóa | Mã quốc gia khác kiểu chữ; Unicode tương đương; timestamp có offset khác nhau |
| Giả mạo quyền | Thay `tenantId`, `ownerId`, `role` hoặc trạng thái trong payload |
| Cập nhật từng phần | Chỉ đổi `endDate`; gửi `null`; bỏ trường bắt buộc khỏi payload PATCH |
| Đồng thời | Hai request cùng đặt chỗ cuối cùng hoặc cùng thay đổi một trạng thái |
| Đầu ra và log | Lỗi không phản chiếu secret; ký tự điều khiển không tạo log giả; response giữ đúng JSON |

Với nhiều trường và nhiều nhánh điều kiện, hãy viết decision table hoặc kiểm thử theo từng quy tắc để không bỏ sót tổ hợp. Property-based testing có thể tạo nhiều giá trị và xác minh bất biến luôn đúng, ví dụ mọi khoảng ngày được chấp nhận đều có `endDate > startDate`. Kiểm thử tích hợp cần xác nhận constraint và transaction bảo vệ được dữ liệu khi có request đồng thời.

## 10. Checklist triển khai

- [ ] Mỗi quy tắc quan hệ được mô tả rõ bằng điều kiện có thể kiểm thử.
- [ ] Schema giới hạn kiểu, kích thước, độ sâu, trường được phép và cách xử lý khóa trùng.
- [ ] Các trường được parse và canonicalize theo chính sách trước khi so sánh.
- [ ] Kiểm tra quan hệ bao gồm thứ tự, khoảng, phụ thuộc, loại trừ và tổng hợp khi phù hợp.
- [ ] Phân biệt trường thiếu, `null`, rỗng và trường không được phép xuất hiện.
- [ ] Validation chạy ở phía máy chủ; kiểm tra giao diện phía client chỉ hỗ trợ trải nghiệm.
- [ ] Giá trị định danh, tenant, role và trạng thái có thẩm quyền lấy từ nguồn máy chủ đã xác minh.
- [ ] Quy tắc liên quan đến trạng thái hiện có được kiểm tra cùng transaction hoặc cơ chế nguyên tử thích hợp.
- [ ] API `PATCH` kiểm tra đối tượng sau khi áp dụng thay đổi lên trạng thái hiện tại.
- [ ] Lỗi không làm lộ dữ liệu nhạy cảm; mọi output vẫn được encode hoặc serialize theo đúng ngữ cảnh.
- [ ] Có kiểm thử tổ hợp hợp lệ, không hợp lệ, biên, giả mạo, cập nhật từng phần và cạnh tranh đồng thời.

Kiểm tra quan hệ giữa nhiều trường biến hợp đồng nghiệp vụ thành các bất biến được thực thi ở phía máy chủ. Hãy xác định rõ các trường phụ thuộc nhau, so sánh những giá trị đã được parse và chuẩn hóa nhất quán, rồi kiểm tra quyền và trạng thái trước khi ghi hoặc thực hiện hành động. Nhờ vậy, một tập trường có vẻ hợp lệ riêng lẻ cũng không thể tạo thành một yêu cầu mâu thuẫn hoặc vượt qua ranh giới bảo mật.
