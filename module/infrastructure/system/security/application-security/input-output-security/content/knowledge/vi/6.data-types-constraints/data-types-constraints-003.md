# Nullable, default và trường bắt buộc

Một trường dữ liệu có thể bị thiếu, có giá trị `null`, chứa chuỗi rỗng hoặc nhận một giá trị mặc định. Những trạng thái này thường bị gộp thành “không có dữ liệu”, nhưng chúng mang ý nghĩa khác nhau trong API, logic ứng dụng và cơ sở dữ liệu. Nếu hệ thống diễn giải không nhất quán, người dùng có thể vô tình xóa dữ liệu, bỏ qua kiểm tra bắt buộc, ghi đè cấu hình hoặc kích hoạt một mặc định không an toàn.

Trong bảo mật ứng dụng, cần xác định rõ **trường có bắt buộc xuất hiện hay không**, **giá trị `null` có được phép hay không** và **mặc định được áp dụng ở lớp nào**. Ba câu hỏi này độc lập. Một trường có thể bắt buộc xuất hiện nhưng vẫn cho phép `null`; một trường có thể không bắt buộc nhưng không chấp nhận `null` nếu được gửi; và một trường không bắt buộc có thể nhận mặc định do máy chủ kiểm soát.

Bài học này trình bày cách thiết kế các quy tắc đó từ hợp đồng API đến lưu trữ, cập nhật từng phần và phản hồi đầu ra. Mục tiêu là giữ dữ liệu nhất quán, tránh bypass validation và ngăn giá trị mặc định làm suy yếu chính sách bảo mật.

## 1. Phân biệt các trạng thái của một trường

Hãy bắt đầu bằng cách phân biệt bốn trạng thái thường gặp:

| Trạng thái | Ví dụ trong JSON | Ý nghĩa thường gặp |
|---|---|---|
| Bị thiếu (absent) | `{}` | Client không gửi thuộc tính. Máy chủ có thể giữ giá trị hiện tại, áp dụng default hoặc báo lỗi tùy hợp đồng. |
| Có `null` | `{"nickname": null}` | Client gửi rõ ràng rằng giá trị không có hoặc muốn xóa giá trị, nếu API định nghĩa như vậy. |
| Giá trị rỗng | `{"nickname": ""}` hoặc `{"tags": []}` | Thuộc tính có mặt nhưng nội dung rỗng. Có thể hợp lệ hoặc không tùy kiểu và quy tắc nghiệp vụ. |
| Có giá trị | `{"nickname": "Lan"}` | Thuộc tính có mặt với dữ liệu cụ thể cần được kiểm tra theo schema. |

Trong JavaScript, `undefined` thường biểu diễn thuộc tính không được thiết lập hoặc không có kết quả, trong khi `null` là một giá trị được biểu diễn rõ ràng. JSON không có literal `undefined`; thuộc tính có giá trị `undefined` thường bị bỏ qua khi serialize object. Vì vậy, không thể dựa vào một phép kiểm tra truthy/falsy để phân biệt các trạng thái này.

Ví dụ, biểu thức `if (!input.limit)` coi `0`, `null`, `undefined` và chuỗi rỗng là cùng một trường hợp. Nếu `0` là giá trị hợp lệ, hoặc nếu `null` mang ý nghĩa xóa, cách kiểm tra đó sẽ gây lỗi. Cần kiểm tra sự hiện diện của thuộc tính và kiểm tra giá trị theo kiểu riêng.

## 2. Required, nullable và optional là ba khái niệm độc lập

Các thuật ngữ này trả lời những câu hỏi khác nhau:

- **Required (bắt buộc):** thuộc tính có bắt buộc xuất hiện trong payload hoặc bản ghi hay không?
- **Nullable (cho phép null):** nếu thuộc tính xuất hiện, giá trị `null` có được chấp nhận hay không?
- **Optional (tùy chọn):** thuộc tính có thể không xuất hiện trong ngữ cảnh đang xét hay không?

| Hợp đồng | Bị thiếu | `null` | Giá trị hợp lệ |
|---|---|---|---|
| Required, non-nullable | Từ chối | Từ chối | Chấp nhận sau validation |
| Required, nullable | Từ chối | Chấp nhận | Chấp nhận sau validation |
| Optional, non-nullable | Chấp nhận theo quy tắc API | Từ chối nếu được gửi | Chấp nhận sau validation |
| Optional, nullable | Chấp nhận | Chấp nhận | Chấp nhận sau validation |

Ví dụ, `middleName` có thể optional và nullable vì người dùng có thể không khai báo hoặc chủ động để trống theo chính sách. `createdAt` thường required và non-nullable trong bản ghi đã lưu, nhưng client không được phép gửi trường này khi tạo tài khoản vì máy chủ tự sinh giá trị. `marketingConsent` có thể bắt buộc phải có trong request để ghi nhận lựa chọn rõ ràng, nhưng không được tự suy ra sự đồng ý từ việc thiếu trường.

Do đó, “required” trong giao diện, “required” trong schema request, “NOT NULL” trong cơ sở dữ liệu và “máy chủ tự tạo” là các quy tắc ở những lớp khác nhau. Không nên coi chúng là từ đồng nghĩa.

## 3. Giá trị mặc định (default) được áp dụng ở đâu?

Default là giá trị hệ thống chọn khi dữ liệu không được cung cấp theo một điều kiện đã định. Default có thể được áp dụng ở:

1. **Giao diện:** điền sẵn giá trị để hỗ trợ người dùng. Client vẫn có thể thay đổi hoặc bỏ trường, nên đây không phải kiểm soát bảo mật.
2. **Ứng dụng/API:** máy chủ áp dụng giá trị mặc định khi thuộc tính bị thiếu, theo hợp đồng endpoint.
3. **Cơ sở dữ liệu:** cột có `DEFAULT` được gán giá trị khi câu lệnh insert bỏ qua cột hoặc yêu cầu `DEFAULT`.
4. **Cấu hình triển khai:** ứng dụng chọn giá trị mặc định cho cấu hình vận hành khi biến môi trường hoặc file cấu hình tùy chọn không cung cấp giá trị.

Phải xác định rõ lớp chịu trách nhiệm áp dụng default. Nếu client, API và database cùng có các mặc định khác nhau, kết quả có thể phụ thuộc vào đường đi của request. Ví dụ, giao diện hiển thị `timezone=Asia/Ho_Chi_Minh`, API mặc định UTC, còn database có default khác. Dữ liệu được tạo từ giao diện và từ một integration có thể mang ý nghĩa khác nhau.

### 3.1. Default không thay thế validation

Một giá trị mặc định cũng phải đáp ứng schema, quy tắc nghiệp vụ và chính sách bảo mật. Không nên dùng default để che giấu dữ liệu bắt buộc bị thiếu. Nếu trường cần được người dùng xác nhận, tự điền mặc định có thể tạo ra sự đồng ý giả. Nếu trường quyết định quyền hạn, tenant, chủ sở hữu hoặc danh tính, để client chọn hoặc vô tình nhận default có thể dẫn đến phân quyền sai.

Những trường như `role`, `isAdmin`, `tenantId`, `ownerId`, `approved`, `mfaEnabled` hoặc chính sách mã hóa cần nguồn có thẩm quyền ở phía máy chủ. Một default an toàn không có nghĩa là client được phép gửi trường đó. Ví dụ, ứng dụng có thể gán role ban đầu theo chính sách đăng ký, nhưng phải tự xác định role dựa trên luồng tạo tài khoản và không bind trực tiếp giá trị `role` từ request.

Default nên được lựa chọn có chủ đích, tài liệu hóa, kiểm thử và có thể quan sát khi vận hành. Với quyết định bảo mật quan trọng, ưu tiên fail closed khi thiếu dữ liệu cấu hình thay vì tự chọn một giá trị làm giảm mức bảo vệ.

### 3.2. Phân biệt thiếu trường với `null` khi áp dụng default

Hợp đồng API phải trả lời default áp dụng khi nào. Một quy tắc phổ biến là:

- Thuộc tính bị thiếu: áp dụng default nếu trường đó được phép tùy chọn.
- Thuộc tính có `null`: chấp nhận, từ chối hoặc diễn giải là xóa theo định nghĩa của trường.
- Thuộc tính có chuỗi rỗng hoặc mảng rỗng: kiểm tra theo quy tắc nội dung; không tự động coi là thiếu.

Trong JavaScript, toán tử `??` thay thế cả `null` và `undefined`; nó phù hợp khi hai trạng thái được thiết kế có cùng nghĩa. Toán tử `||` còn thay thế `0`, `false` và `''`, nên thường không phù hợp để áp dụng default cho dữ liệu có thể nhận các giá trị đó.

```ts
// Nếu limit = 0 là hợp lệ, không dùng: const limit = input.limit || 20;
const limit = input.limit ?? 20;
```

Nếu cần phân biệt `null` với thuộc tính bị thiếu, hãy kiểm tra sự hiện diện trước khi áp dụng default:

```ts
type PreferencesInput = {
  pageSize?: number | null;
};

function resolvePageSize(input: PreferencesInput): number {
  if (!Object.hasOwn(input, 'pageSize')) {
    return 20; // Bị thiếu: dùng default do máy chủ quy định.
  }

  if (input.pageSize === null) {
    throw new Error('pageSize cannot be null');
  }

  const value = input.pageSize;
  if (typeof value !== 'number' || !Number.isInteger(value) || value < 1 || value > 100) {
    throw new Error('pageSize is outside the allowed range');
  }
  return value;
}
```

Ví dụ giả định schema đã bảo đảm giá trị được gửi là số hoặc `null`. Trong mã thực tế, phải parse dữ liệu chưa tin cậy trước khi gọi hàm này và không đưa nguyên payload vào thông báo lỗi hoặc log.

## 4. Required và nullable trong hợp đồng API

Với JSON Schema, danh sách `required` xác định thuộc tính nào phải xuất hiện. Kiểu dữ liệu của thuộc tính xác định `null` có được phép hay không. Hai quy tắc này được khai báo riêng.

Ví dụ dưới đây yêu cầu `email` và `displayName` xuất hiện, nhưng chỉ `displayName` cho phép `null`:

```json
{
  "type": "object",
  "required": ["email", "displayName"],
  "properties": {
    "email": {
      "type": "string",
      "format": "email",
      "maxLength": 254
    },
    "displayName": {
      "type": ["string", "null"],
      "maxLength": 80
    }
  },
  "additionalProperties": false
}
```

Trong ví dụ này, bỏ `displayName` là lỗi vì trường nằm trong `required`; gửi `displayName: null` lại hợp lệ vì kiểu cho phép `null`. `email` vừa phải xuất hiện vừa phải là chuỗi email hợp lệ. Cần bảo đảm validator được cấu hình thực thi `format: email`, vì một số implementation chỉ coi `format` là chú giải. Schema cần được triển khai bằng validator thực sự ở máy chủ; khai báo trong tài liệu API hoặc kiểm tra ở giao diện không ngăn được request giả mạo.

Với OpenAPI, cần dùng đúng phiên bản schema và cú pháp tương ứng để mô tả nullability. Đừng sao chép khai báo `nullable` giữa các phiên bản mà không xác minh cách công cụ sinh client, validator và gateway diễn giải nó. Hãy kiểm tra schema được sinh ra và viết contract test cho các trường hợp thiếu, `null`, rỗng và có giá trị.

### 4.1. Không dùng default của schema như một thao tác ghi dữ liệu

Trong JSON Schema, từ khóa `default` thường mang tính chú giải về giá trị gợi ý. Không phải validator nào cũng tự chèn giá trị đó vào object đầu vào. Ứng dụng phải chủ động quyết định có áp dụng default hay không, tại thời điểm nào và trên bản dữ liệu nào. Nếu một thư viện tự mutate object, hãy hiểu rõ hành vi đó và kiểm thử để tránh khác biệt giữa các môi trường.

Không để default trong tài liệu API tạo cảm giác rằng server chắc chắn đã gán giá trị. Nếu ứng dụng thực sự áp dụng default, hãy thể hiện điều đó trong logic máy chủ, response hoặc tài liệu hợp đồng một cách nhất quán.

## 5. Null trong cơ sở dữ liệu

Trong SQL, `NULL` biểu thị giá trị chưa biết hoặc không có theo ngữ nghĩa của cột; nó không giống số `0`, chuỗi rỗng hay `false`. Các phép so sánh thông thường với `NULL` không cho kết quả true/false theo cách trực giác mà tạo ra giá trị unknown. Vì vậy, phải dùng `IS NULL` hoặc `IS NOT NULL` để kiểm tra.

```sql
-- Không đúng để tìm giá trị NULL:
SELECT id FROM users WHERE phone = NULL;

-- Dùng phép kiểm tra NULL:
SELECT id FROM users WHERE phone IS NULL;
```

SQL sử dụng logic ba giá trị (true, false, unknown). Điều này ảnh hưởng đến `WHERE`, `JOIN`, biểu thức `CASE` và constraint. Chẳng hạn, một `CHECK` constraint thường chỉ loại hàng khi biểu thức là false; biểu thức cho kết quả unknown do có `NULL` có thể vẫn được chấp nhận. Nếu cột bắt buộc phải có giá trị, hãy khai báo `NOT NULL` riêng, thay vì trông chờ `CHECK` tự loại trường hợp null.

### 5.1. DEFAULT không có nghĩa là tự thay thế NULL

Ví dụ:

```sql
CREATE TABLE user_preferences (
  user_id BIGINT PRIMARY KEY,
  page_size INTEGER NOT NULL DEFAULT 20,
  marketing_consent BOOLEAN NOT NULL
);

-- Bỏ page_size: database áp dụng DEFAULT 20.
INSERT INTO user_preferences (user_id, marketing_consent)
VALUES (101, FALSE);

-- Gửi NULL rõ ràng: vi phạm NOT NULL, không tự thay bằng 20.
INSERT INTO user_preferences (user_id, page_size, marketing_consent)
VALUES (102, NULL, FALSE);
```

Trong SQL thông dụng, default được áp dụng khi cột bị bỏ khỏi danh sách insert hoặc được chỉ định bằng từ khóa `DEFAULT`. Nếu truyền `NULL` tường minh, cột nhận `NULL` và constraint `NOT NULL` sẽ quyết định có từ chối hay không. Chi tiết cú pháp có thể khác giữa các hệ quản trị, nên cần xác minh trên database đang dùng.

### 5.2. Bảo vệ bất biến ở tầng lưu trữ

Validation tại API giúp trả lỗi thân thiện, nhưng dữ liệu có thể được ghi qua batch job, migration, integration hoặc một service khác. Các bất biến quan trọng nên được bảo vệ thêm ở database bằng `NOT NULL`, `CHECK`, `UNIQUE`, foreign key và transaction phù hợp.

Ví dụ, nếu cả hai ngày bắt buộc và ngày kết thúc phải sau ngày bắt đầu:

```sql
CREATE TABLE reservations (
  id BIGINT PRIMARY KEY,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  CONSTRAINT reservations_valid_range
    CHECK (end_date > start_date)
);
```

`NOT NULL` bảo đảm hai trường có giá trị; `CHECK` bảo đảm quan hệ giữa chúng. Hai lớp bảo vệ có mục đích riêng. Nếu trường được phép nullable, hãy mô tả rõ ý nghĩa của tổ hợp null và viết constraint tương ứng, thay vì vô tình dựa vào hành vi unknown của SQL.

## 6. Xử lý khi tạo mới, thay thế và cập nhật từng phần

Ý nghĩa của absent, `null` và default còn phụ thuộc thao tác API. Một hợp đồng tốt xác định riêng hành vi cho từng loại request.

| Thao tác | Trường bị thiếu | Trường có `null` |
|---|---|---|
| Tạo mới (POST) | Từ chối nếu required; áp dụng default nếu optional và có quy tắc default | Chấp nhận hoặc từ chối theo nullability |
| Thay thế toàn bộ (PUT) | Thường được hiểu là không cung cấp thuộc tính trong representation mới; xử lý theo hợp đồng thay thế | Có thể đặt giá trị thành null nếu nullable |
| Cập nhật từng phần (PATCH) | Thường có nghĩa giữ nguyên giá trị hiện tại | Có thể có nghĩa xóa giá trị hoặc đặt null; phải định nghĩa rõ |

Đối với PATCH, một quy tắc phổ biến là: absent = không thay đổi; `null` = xóa giá trị nếu trường nullable; giá trị cụ thể = cập nhật sau validation. Tuy nhiên, một số định dạng patch hoặc API có quy tắc riêng. Không suy diễn hành vi chỉ từ tên HTTP method; phải tuân theo media type và hợp đồng API được công bố.

### 6.1. Tạo đối tượng PATCH mà không làm mất ý nghĩa

```ts
type Profile = {
  displayName: string | null;
  phone: string | null;
};

type ProfilePatch = {
  displayName?: string | null;
  phone?: string | null;
};

function applyProfilePatch(current: Profile, patch: ProfilePatch): Profile {
  const next = { ...current };

  if (Object.hasOwn(patch, 'displayName')) {
    next.displayName = patch.displayName ?? null;
  }

  if (Object.hasOwn(patch, 'phone')) {
    next.phone = patch.phone ?? null;
  }

  return next;
}
```

Đoạn ví dụ định nghĩa `null` và `undefined` khi thuộc tính có mặt đều có nghĩa đặt giá trị thành `null`; một API thực tế có thể từ chối `undefined` hoặc chỉ nhận JSON nên không có `undefined` từ wire. Sau khi áp dụng patch, phải validate toàn bộ đối tượng kết quả, kiểm tra quyền thay đổi từng trường và ghi trong transaction hoặc với optimistic locking để tránh ghi đè cập nhật đồng thời.

Không merge payload trực tiếp vào entity lưu trữ. Cách làm đó có thể cho phép client gửi các trường nội bộ như `role`, `tenantId`, `ownerId`, `createdAt` hoặc `isVerified`. Hãy dùng DTO/schema riêng cho từng thao tác và allowlist trường được phép cập nhật.

## 7. Những lỗi bảo mật thường gặp

### 7.1. Thiếu trường bị hiểu thành đồng ý

Nếu `marketingConsent` hoặc một lựa chọn liên quan đến quyền riêng tư bị thiếu, hệ thống không nên tự đặt thành `true`. Cần lưu trạng thái rõ ràng theo chính sách: chưa có lựa chọn, từ chối hoặc đồng ý. Không dùng default để suy diễn sự đồng ý của người dùng.

### 7.2. Default quyền hạn hoặc tenant không an toàn

Nếu API nhận `role` hoặc `tenantId` tùy chọn rồi áp dụng một giá trị mặc định dựa trên payload hay thứ tự bản ghi, người gọi có thể tạo dữ liệu trong phạm vi không được phép. Máy chủ phải xác định tenant từ danh tính đã xác thực và gán role theo luồng cấp quyền có thẩm quyền. Default không phải cơ chế phân quyền.

### 7.3. Null làm bỏ qua kiểm tra

Một đoạn logic như `if (user.mfaEnabled !== false)` có thể coi `null` hoặc giá trị thiếu là đã bật MFA. Ngược lại, `if (!user.mfaEnabled)` có thể gộp false, null và absent. Với cờ bảo mật, định nghĩa kiểu và trạng thái rõ ràng, migration dữ liệu cũ có kiểm soát, và fail closed khi trạng thái không xác định.

### 7.4. Default che giấu lỗi cấu hình

Nếu thiếu `ENCRYPTION_KEY`, ứng dụng tự dùng một key cố định hoặc một giá trị yếu để tiếp tục chạy, dữ liệu có thể bị mã hóa bằng bí mật dùng chung hoặc đã biết. Với cấu hình bảo mật bắt buộc, ứng dụng nên từ chối khởi động hoặc vô hiệu hóa chức năng theo chính sách an toàn và phát cảnh báo vận hành; không tạo default bí mật trong mã nguồn.

### 7.5. NULL và rỗng gây sai lệch nghiệp vụ

Nếu database dùng `NULL` để biểu diễn “chưa xác minh”, nhưng ứng dụng chuyển `NULL` thành chuỗi rỗng hoặc false khi đọc, tầng nghiệp vụ có thể đưa ra quyết định khác với tầng lưu trữ. Cần một mô hình trạng thái nhất quán và chuyển đổi rõ ràng ở biên hệ thống.

## 8. Default trong cấu hình và biến môi trường

Environment variable thường là chuỗi và có thể không tồn tại. Hãy phân biệt biến không được đặt, được đặt thành chuỗi rỗng và được đặt thành chuỗi biểu diễn giá trị. Với cấu hình tùy chọn như `LOG_LEVEL`, ứng dụng có thể áp dụng default allowlist như `info`. Với cấu hình bắt buộc như khóa ký token, database credential hoặc secret mã hóa, thiếu giá trị phải được xử lý như lỗi cấu hình.

Ví dụ:

```ts
function readLogLevel(raw: string | undefined): 'error' | 'warn' | 'info' {
  if (raw === undefined) return 'info';

  const allowed = new Set(['error', 'warn', 'info']);
  if (!allowed.has(raw)) {
    throw new Error('LOG_LEVEL is invalid');
  }
  return raw as 'error' | 'warn' | 'info';
}

function requireSigningKey(raw: string | undefined): string {
  if (raw === undefined || raw.length === 0) {
    throw new Error('SIGNING_KEY is required');
  }
  return raw;
}
```

Không ghi giá trị bí mật vào lỗi, log hoặc trang diagnostics. Không dùng một chuỗi rỗng như một cách biểu diễn thay thế cho secret thiếu. Khi cấu hình được hợp nhất từ nhiều nguồn, phải định nghĩa thứ tự ưu tiên và ngăn nguồn ít tin cậy ghi đè các trường bảo mật.

## 9. Serialization và output: nên bỏ trường hay trả null?

Ở chiều trả dữ liệu, việc bỏ một trường và trả trường với `null` cũng có ý nghĩa khác nhau. Client có thể hiểu absent là chưa được cung cấp hoặc không nằm trong representation, trong khi `null` có thể biểu thị rõ rằng không có giá trị. Một số API dùng việc bỏ trường để che thông tin mà caller không có quyền xem.

Hãy định nghĩa response schema và áp dụng allowlist theo quyền truy cập. Không serialize toàn bộ entity nội bộ rồi hy vọng các trường nhạy cảm sẽ tự biến mất. Các trường như password hash, reset token, access token, internal note, secret cấu hình và metadata nhạy cảm phải được loại bỏ ở lớp tạo response. Nếu một trường nullable được trả về, bảo đảm giá trị null không tiết lộ trạng thái nội bộ mà caller không được biết.

Khi tạo JSON, dùng serializer chuẩn. Khi hiển thị giá trị trong HTML, JavaScript hoặc URL, vẫn phải encode theo ngữ cảnh đích. `null`, chuỗi rỗng và default đều là dữ liệu có thể được đưa ra output; validation không thay thế output encoding.

## 10. Kiểm thử và vận hành

Với mỗi trường, hãy kiểm thử ít nhất các trường hợp sau:

1. Bị thiếu hoàn toàn.
2. Có giá trị `null`.
3. Chuỗi rỗng, mảng rỗng hoặc object rỗng nếu kiểu cho phép.
4. Giá trị mặc định được áp dụng và giá trị do client gửi trùng với default.
5. Giá trị sai kiểu, ngoài miền, quá dài hoặc chứa ký tự bất thường.
6. Client cố gửi trường chỉ máy chủ được phép quản lý.
7. PATCH bỏ trường, gửi null và gửi giá trị mới.
8. Database insert bỏ cột, gửi `DEFAULT`, gửi `NULL` và vi phạm constraint.
9. Serialization trả absent/null theo đúng hợp đồng và không lộ trường nhạy cảm.

Kiểm thử tích hợp cần xác minh rằng API validator và database constraints thống nhất. Kiểm thử migration cần xem xét các hàng cũ có `NULL`, chuỗi rỗng hoặc giá trị mặc định được thêm sau này; không tự chuyển đổi dữ liệu lịch sử nếu chưa xác định ý nghĩa nghiệp vụ. Khi thay đổi nullability hoặc default của cột, triển khai migration theo thứ tự tương thích với các phiên bản ứng dụng đang chạy.

Theo dõi lỗi validation và lỗi constraint bằng mã lỗi, tên trường đã phân loại và endpoint. Tránh ghi nguyên payload, password, token hoặc dữ liệu cá nhân vào log. Nếu thay đổi default có thể ảnh hưởng hành vi hoặc quyền truy cập, ghi nhận phiên bản cấu hình và người/tiến trình thực hiện thay đổi để hỗ trợ audit.

## 11. Checklist thiết kế

- [ ] Mỗi trường có quy định riêng về required, nullable, optional và empty.
- [ ] Phân biệt absent, `null`, chuỗi rỗng, false, zero và mảng rỗng.
- [ ] Default có một lớp chịu trách nhiệm rõ ràng và được áp dụng theo điều kiện đã công bố.
- [ ] Default không thay thế validation hoặc tạo ra sự đồng ý, danh tính, tenant hay quyền hạn.
- [ ] Schema API phân biệt danh sách `required` với kiểu có cho phép `null` hay không.
- [ ] Validator máy chủ thực thi schema; không dựa vào giao diện hoặc tài liệu API.
- [ ] Logic JavaScript không dùng truthy/falsy để gộp các trạng thái khác nghĩa.
- [ ] SQL `DEFAULT`, `NOT NULL` và `CHECK` được hiểu và dùng đúng mục đích.
- [ ] PATCH phân biệt bỏ trường, đặt null và cập nhật giá trị; validate đối tượng kết quả.
- [ ] DTO và response schema ngăn client sửa hoặc đọc trường nội bộ.
- [ ] Cấu hình bảo mật bắt buộc fail closed khi thiếu; secret không có default yếu hoặc cố định.
- [ ] Kiểm thử bao phủ absent, null, empty, default, giá trị sai, database constraints và serialization.

Nullable, default và required mô tả ba khía cạnh riêng của hợp đồng dữ liệu. Khi định nghĩa rõ từng khía cạnh ở API, logic ứng dụng và database, hệ thống có thể xử lý việc thiếu dữ liệu một cách nhất quán, bảo vệ các trường có thẩm quyền và tránh để giá trị mặc định hoặc `null` vô tình làm thay đổi quyết định bảo mật.
