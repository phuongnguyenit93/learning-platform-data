# Đặt ranh giới chuyển đổi giữa kiểu lỗi và ngoại lệ

Trong lập trình hàm, một hàm thuần được kỳ vọng thể hiện kết quả qua giá trị trả về, để người đọc có thể suy luận về hành vi mà không phải lần theo trạng thái ẩn. Tuy nhiên, chương trình thực tế vẫn phải gọi thư viện có thể ném ngoại lệ, truy cập hệ thống tệp, đọc JSON, kết nối cơ sở dữ liệu và đáp ứng giao diện của framework. **Đặt ranh giới chuyển đổi giữa kiểu lỗi và ngoại lệ** là kỹ thuật xác định rõ nơi nào dùng `Result`/`Either`, nơi nào xử lý ngoại lệ, và nơi nào chuyển lỗi thành phản hồi cho bên ngoài.

Trong module **`FUNCTIONAL_PROGRAMMING`**, bài này gắn việc xử lý lỗi với tư duy **pure function**, dữ liệu bất biến, hợp thành bằng hàm bậc cao và suy luận về tác dụng phụ. Trọng tâm là thiết kế luồng lỗi có chủ đích ở mức kiến trúc; `Result` không làm mọi ngoại lệ tự biến mất, còn `try/catch` không thay thế được việc mô hình hóa những trường hợp thất bại đã biết.

Sau bài học, bạn có thể:

- Phân biệt **lỗi dự kiến trong nghiệp vụ**, **giá trị thiếu**, **sự cố hạ tầng** và **lỗi lập trình bất ngờ**.
- Chọn vị trí chuyển `throw`/`Promise.reject` thành `Result` hoặc `Either` và chiều ngược lại.
- Viết bộ chuyển đổi tại ranh giới hạ tầng và ranh giới giao tiếp mà không đánh mất nguyên nhân lỗi.
- Thiết kế `Promise<Result<T, E>>` có ngữ nghĩa rõ ràng khi thực hiện I/O bất đồng bộ.
- Tránh các cách bắt lỗi quá rộng, che giấu lỗi lập trình hoặc rò rỉ dữ liệu nhạy cảm.

## 1. Vì sao cần ranh giới?

Giả sử một hệ thống đăng ký tài khoản có ba khả năng phổ biến:

1. Email người dùng nhập sai định dạng: có thể dự đoán và hướng dẫn sửa.
2. Email đã tồn tại trong cơ sở dữ liệu: là xung đột nghiệp vụ có thể xử lý.
3. Bộ lưu trữ mất kết nối: là sự cố vận hành; hệ thống có thể phản hồi lỗi tạm thời hoặc áp dụng chính sách thử lại.

Ngoài ra còn một trường hợp khác: mã nguồn có lỗi, chẳng hạn truy cập sai thuộc tính do bất biến nội bộ bị phá vỡ. Nếu tùy tiện gom cả bốn trường hợp thành thông báo `"Email không hợp lệ"`, ứng dụng sẽ che giấu lỗi cần điều tra, còn người dùng lại nhận hướng dẫn không đúng.

Một kiến trúc thực dụng có thể được hình dung như sau:

```mermaid
flowchart TD
    A["HTTP / CLI / giao diện bên ngoài"] --> B["Ranh giới đầu vào: parse + kiểm tra"]
    B -->|"Result: dữ liệu hợp lệ hoặc lỗi đầu vào"| C["Lớp ứng dụng / nghiệp vụ"]
    C -->|"Lệnh I/O"| D["Adapter: CSDL / API / filesystem"]
    D -->|"Ngoại lệ đã biết → lỗi có kiểu"| C
    D -->|"Ngoại lệ bất ngờ: ném tiếp"| E["Bộ xử lý lỗi ngoài cùng"]
    C -->|"Result<T, AppError>"| F["Ranh giới đầu ra: HTTP / CLI"]
    F --> G["Phản hồi theo giao thức"]
    E --> H["Ghi nhận nội bộ + phản hồi an toàn"]
```

Ở phần **lõi nghiệp vụ**, lỗi đã biết được thể hiện bằng một nhánh giá trị: `Ok(value)` hoặc `Err(error)`. Ở phần **adapter**, ta tương tác với thư viện có thể ném ngoại lệ. Ở phần **đầu ra**, ta ánh xạ lỗi thành mã HTTP, exit code của CLI hay hành vi giao diện. Mỗi ranh giới có nhiệm vụ và hợp đồng riêng.

## 2. Phân loại thất bại trước khi chọn cơ chế

Không có quy tắc cứng rằng “ngoại lệ luôn xấu” hoặc “mọi lỗi phải nằm trong `Result`”. Việc chọn cơ chế phụ thuộc vào ý nghĩa thất bại và khả năng phục hồi.

| Trường hợp | Ví dụ | Biểu diễn thường phù hợp | Lý do |
| --- | --- | --- | --- |
| Giá trị có thể không tồn tại | Tìm tài khoản bằng ID mà không thấy | `Option<User>` hoặc `User \| null` | Không tìm thấy có thể là trạng thái bình thường, chưa chắc là lỗi |
| Thất bại nghiệp vụ dự kiến | Email sai, email đã đăng ký | `Result<T, DomainError>` | Bên gọi cần phân nhánh rõ ràng và có thể xử lý |
| Sự cố hạ tầng được dự kiến và có chính sách | Lỗi kết nối được thư viện báo bằng mã đã biết | Chuyển thành `Result<T, InfrastructureError>` tại adapter nếu có ích | Tầng ứng dụng có thể thử lại, thông báo tạm thời, hoặc trả lỗi tương ứng |
| Lỗi bất ngờ hoặc bất biến bị phá vỡ | Lỗi lập trình, trạng thái nội bộ không hợp lệ | Ngoại lệ hoặc cơ chế lỗi ngoài cùng | Cần hiển thị/ghi nhận như lỗi hệ thống, không giả làm lỗi nhập liệu |
| Hủy thao tác | Người dùng hủy yêu cầu đang chạy | Tín hiệu hủy theo hợp đồng (`AbortSignal`, lỗi hủy chuyên biệt, v.v.) | Thường cần đường xử lý riêng, tránh biến thành lỗi nghiệp vụ giả |

Điểm phân biệt quan trọng là **“không có giá trị” chưa tự động có nghĩa là “đã xảy ra lỗi”**. Một phép tìm kiếm tùy chọn có thể trả `None`; chỉ khi yêu cầu cụ thể bắt buộc phải có tài khoản, lớp ứng dụng mới chuyển `None` thành `Err({ kind: "UserNotFound" })`.

Ngược lại, việc thư viện ném ngoại lệ cũng **không tự động có nghĩa là lỗi bất ngờ**. Chẳng hạn, một SDK có thể ném ngoại lệ được tài liệu hóa để báo xung đột khóa duy nhất; adapter có thể chuyển riêng trường hợp đó thành lỗi nghiệp vụ có kiểu.

## 3. `Result<T, E>` làm hợp đồng lỗi trở nên tường minh

Ta dùng kiểu hợp (*discriminated union*) để biểu diễn hai khả năng:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

const ok = <T>(value: T): Result<T, never> => ({ ok: true, value });

const err = <E>(error: E): Result<never, E> => ({ ok: false, error });
```

Khi hàm trả `Result<T, E>`, bên gọi có thể kiểm tra `ok` trước khi dùng `value`. Kiểu `E` nói rõ những lỗi **được mô hình hóa trong hợp đồng**. Đối với `Either<E, T>`, ý tưởng tương tự: `Left(E)` thường mang lỗi, `Right(T)` mang thành công.

Một hàm kiểm tra thuần:

```ts
type InvalidEmail = Readonly<{
  kind: "InvalidEmail";
  message: string;
}>;

const validateEmail = (input: unknown): Result<string, InvalidEmail> => {
  if (typeof input !== "string") {
    return err({ kind: "InvalidEmail", message: "Email phải là chuỗi." });
  }

  const email = input.trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return err({ kind: "InvalidEmail", message: "Email sai định dạng." });
  }

  return ok(email);
};
```

Ở đây `validateEmail` không cần `try/catch` vì việc kiểm tra kiểu và mẫu biểu thức chính quy được chủ động kiểm soát. Mẫu email chỉ là **kiểm tra cú pháp minh họa**; ứng dụng thật cần quy tắc cụ thể và bước xác minh địa chỉ nếu phù hợp.

`Result` tạo lợi thế lớn cho hợp thành hàm thuần: kết quả `Ok` có thể truyền sang bước tiếp theo qua `map`/`flatMap`, còn `Err` giữ thông tin lỗi để bên gọi quyết định. Nhưng TypeScript không có cơ chế checked exceptions: một hàm khai báo `Promise<Result<T, E>>` vẫn có thể ném ngoại lệ bất ngờ. Vì vậy, kiểu trả về mô tả **những thất bại được xử lý thành dữ liệu**, không phải lời cam kết rằng chương trình tuyệt đối không bao giờ `throw`.

## 4. Chuyển ngoại lệ thành kiểu lỗi tại adapter

Giả sử một thư viện lưu trữ ném `EmailConflictException` khi email đã tồn tại và `StorageUnavailableException` khi kho lưu trữ tạm mất kết nối. Hai lớp ngoại lệ sau được đặt tên **minh họa cho hợp đồng của adapter**; trong dự án thật, phải dùng đúng loại lỗi/mã lỗi do thư viện cung cấp.

```ts
class EmailConflictException extends Error {}
class StorageUnavailableException extends Error {}

type User = Readonly<{ id: string; email: string }>;

interface UserRepository {
  create(email: string): Promise<User>;
}

type RegisterError =
  | InvalidEmail
  | Readonly<{ kind: "EmailTaken" }>
  | Readonly<{ kind: "StorageUnavailable" }>;

const registerUser = async (
  repo: UserRepository,
  rawEmail: unknown,
): Promise<Result<User, RegisterError>> => {
  const validated = validateEmail(rawEmail);
  if (!validated.ok) return err(validated.error);

  try {
    const user = await repo.create(validated.value);
    return ok(user);
  } catch (cause: unknown) {
    if (cause instanceof EmailConflictException) {
      return err({ kind: "EmailTaken" });
    }

    if (cause instanceof StorageUnavailableException) {
      return err({ kind: "StorageUnavailable" });
    }

    // Lỗi không thuộc hợp đồng mà adapter hiểu được.
    throw cause;
  }
};
```

Ví dụ này tiếp tục dùng `Result`, `ok`, `err`, `InvalidEmail` và `validateEmail` ở phần 3. Nó minh họa một ranh giới có kiểm soát:

- Dữ liệu nhập được kiểm tra bằng hàm thuần, trả `Err` khi sai.
- SDK/repository có thể ném lỗi; `try/catch` chỉ bao quanh lời gọi I/O có rủi ro.
- Hai ngoại lệ **đã biết** được ánh xạ thành các biến thể của `RegisterError`.
- Ngoại lệ **không nhận diện được** được ném tiếp để bộ xử lý lỗi ngoài cùng quan sát và xử lý.

Việc giữ lại ngoại lệ bất ngờ rất quan trọng. Một `catch` kiểu `return err({ kind: "InvalidEmail" })` cho mọi lỗi sẽ khiến lỗi `TypeError` do bug trong adapter bị báo sai thành lỗi người dùng nhập. Nếu cần ghi thêm bối cảnh khi ném lại, có thể tạo `Error` mới với `cause` (trong môi trường hỗ trợ) nhưng phải giữ nguyên thông tin gốc và tránh đưa dữ liệu nhạy cảm vào thông báo.

Khi lỗi thư viện được nhận diện qua mã chuỗi thay vì `instanceof`, adapter nên có bộ kiểm tra kiểu chặt chẽ và sử dụng mã lỗi theo tài liệu thư viện. Không nên dựa vào việc so khớp văn bản tự do của `error.message`, vì thông báo có thể thay đổi hoặc được địa phương hóa.

## 5. `Promise<Result<T, E>>` và hai kênh thất bại

Với hàm bất đồng bộ:

```text
Promise<Result<User, RegisterError>>
```

ta có **hai tầng ngữ nghĩa**:

1. Promise *fulfilled* với `Ok(user)` hoặc `Err(registerError)`: thao tác đã hoàn tất ở mức kỹ thuật và đưa ra kết quả có kiểu cho những trường hợp dự kiến.
2. Promise *rejected* do ngoại lệ không được chuyển đổi: có thất bại nằm ngoài hợp đồng `RegisterError`, thường cần xử lý tại ranh giới ngoài hoặc chính sách lỗi hệ thống.

Ví dụ:

```ts
// Đây là mã minh họa cách sử dụng registerUser ở phần 4.
const outcome = await registerUser(repo, "sample@example.com");

if (outcome.ok) {
  // Lấy User đã tạo.
  useUser(outcome.value);
} else {
  // Xử lý các lỗi đã được phân loại trong RegisterError.
  showExpectedError(outcome.error);
}
```

Đoạn này giả định `repo`, `useUser` và `showExpectedError` đã được cung cấp bởi ứng dụng. Nếu `registerUser` ném ngoại lệ không nhận diện, chương trình sẽ không đi vào nhánh `else` mà việc `await` sẽ ném. Vì thế **không được nhầm `Err` với Promise rejection**.

Đối với một API thuần túy kiểu `TaskEither` hoặc một lớp adapter cam kết biến mọi lỗi *có thể dự đoán* thành `Left`, chính sách phải được triển khai nhất quán. Dù vậy, lỗi lập trình bất ngờ, hủy tác vụ và sự cố không thuộc hợp đồng vẫn cần đường xử lý phù hợp. Tránh viết `.catch(() => ({ ok: false, error: "Unknown" }))` trên toàn bộ chương trình chỉ để ép mọi thứ vào một kiểu.

## 6. Chuyển ngoại lệ parser thành `Result` ngay ở đầu vào

`JSON.parse` là ví dụ điển hình của API ném ngoại lệ khi nhận dữ liệu sai. Nếu một endpoint chấp nhận chuỗi JSON do người dùng gửi, lỗi cú pháp JSON là **thất bại đầu vào dự kiến** và nên được chuyển thành lỗi có kiểu tại ranh giới đọc request.

```ts
type ParseError = Readonly<{ kind: "MalformedJson" }>;

const parseJsonBody = (raw: string): Result<unknown, ParseError> => {
  try {
    return ok(JSON.parse(raw) as unknown);
  } catch (cause: unknown) {
    if (cause instanceof SyntaxError) {
      return err({ kind: "MalformedJson" });
    }
    throw cause;
  }
};
```

Hàm này bắt `SyntaxError` **ngay quanh phép parse**; nó không bao lấy cả quy trình đăng ký. Điều đó làm rõ nguồn gốc lỗi và giới hạn phạm vi ngoại lệ được chuyển đổi. Đầu ra `unknown` là có chủ đích: JSON hợp cú pháp có thể là `null`, mảng, chuỗi hoặc đối tượng sai cấu trúc. Cần kiểm tra cấu trúc và quy tắc nghiệp vụ trước khi tin dùng dữ liệu.

Không nên chỉ dùng `JSON.parse` trong một `try/catch` khổng lồ chứa cả tính toán nghiệp vụ và truy cập dữ liệu. Một lỗi lập trình `SyntaxError` phát sinh ở chỗ khác khi đó có thể bị nhầm thành JSON đầu vào sai.

## 7. Chuyển kiểu lỗi thành phản hồi HTTP ở ranh giới đầu ra

Lớp nghiệp vụ không cần biết HTTP là gì. Endpoint là nơi ánh xạ `RegisterError` sang mã trạng thái và nội dung phản hồi cho bên ngoài. Sau đây là phần tiếp theo của ví dụ đã xây dựng:

```ts
type HttpResponse = Readonly<{ status: number; body: unknown }>;

const registerEndpoint = async (
  repo: UserRepository,
  rawBody: string,
): Promise<HttpResponse> => {
  const parsed = parseJsonBody(rawBody);
  if (!parsed.ok) {
    return { status: 400, body: { code: "MALFORMED_JSON" } };
  }

  const payload = parsed.value;
  const rawEmail =
    typeof payload === "object" &&
    payload !== null &&
    !Array.isArray(payload) &&
    "email" in payload
      ? payload.email
      : undefined;

  const outcome = await registerUser(repo, rawEmail);

  if (outcome.ok) {
    return {
      status: 201,
      body: { id: outcome.value.id, email: outcome.value.email },
    };
  }

  switch (outcome.error.kind) {
    case "InvalidEmail":
      return {
        status: 422,
        body: { code: "INVALID_EMAIL", message: outcome.error.message },
      };
    case "EmailTaken":
      return { status: 409, body: { code: "EMAIL_TAKEN" } };
    case "StorageUnavailable":
      return { status: 503, body: { code: "SERVICE_UNAVAILABLE" } };
  }

  const exhaustive: never = outcome.error;
  return exhaustive;
};
```

Các mã HTTP được chọn cho **hợp đồng minh họa**: `400` cho JSON sai cú pháp; `422` cho dữ liệu có cú pháp hợp lệ nhưng vi phạm quy tắc kiểm tra; `409` cho xung đột email; `503` cho hạ tầng tạm thời không sẵn sàng. API thật có thể chọn mã khác tùy chính sách và chuẩn giao tiếp, miễn là nhất quán, có tài liệu và không tiết lộ thông tin nhạy cảm.

`switch` dùng phân biệt theo `kind` và có kiểm tra `never` để hỗ trợ phát hiện khi bổ sung một biến thể lỗi mới mà quên cập nhật chuyển đổi. Các mã như `EMAIL_TAKEN` thuộc hợp đồng API; tên lớp ngoại lệ và chi tiết SDK nằm bên trong adapter. Nhờ đó, thay thư viện lưu trữ không bắt buộc làm thay đổi hợp đồng với client.

Nếu `registerUser` ném lỗi bất ngờ, `registerEndpoint` cũng bị reject. Ở một ứng dụng HTTP, **error handler ngoài cùng** của framework hoặc tầng bao endpoint sẽ ghi nhận nguyên nhân nội bộ và phát phản hồi `500` an toàn; không trả thẳng `stack trace`, chuỗi kết nối hoặc dữ liệu người dùng ra response.

```ts
// Ví dụ độc lập về ranh giới ngoài cùng cho một hệ thống HTTP.
const safelyHandleRegistration = async (
  repo: UserRepository,
  rawBody: string,
): Promise<HttpResponse> => {
  try {
    return await registerEndpoint(repo, rawBody);
  } catch (cause: unknown) {
    // console là tác dụng phụ có chủ đích ở ranh giới ngoài cùng.
    // Khi chạy thực tế, dùng bộ ghi nhận lỗi có chính sách bảo mật phù hợp.
    console.error("Unexpected registration failure", cause);
    return { status: 500, body: { code: "INTERNAL_ERROR" } };
  }
};
```

Trong hệ thống có yêu cầu hủy request, bộ xử lý ngoài cùng có thể cần nhận diện hủy để dừng hoặc chuyển tiếp đúng chính sách thay vì mặc định đáp `500`. Cũng cần giới hạn kích thước request và thời gian chờ ở tầng hạ tầng; `Result` không tự giải quyết các vấn đề vận hành này.

## 8. Chiều ngược lại: từ `Result` sang ngoại lệ

Không phải mọi giao diện đều chấp nhận `Result`. Một callback của framework hoặc một API tương thích thư viện bên ngoài có thể yêu cầu **ném ngoại lệ** khi thao tác thất bại. Khi đó, hãy chuyển đổi **ngay tại adapter hướng ra giao diện ấy**, thay vì thay đổi toàn bộ các hàm nghiệp vụ sang kiểu `throw`.

Ví dụ một adapter cung cấp API `registerOrThrow`:

```ts
type RegisterFailureCode =
  | "INVALID_EMAIL"
  | "EMAIL_TAKEN"
  | "STORAGE_UNAVAILABLE";

class RegistrationException extends Error {
  constructor(readonly code: RegisterFailureCode) {
    super(code);
    this.name = "RegistrationException";
  }
}

const registerOrThrow = async (
  repo: UserRepository,
  rawEmail: unknown,
): Promise<User> => {
  const result = await registerUser(repo, rawEmail);
  if (result.ok) return result.value;

  switch (result.error.kind) {
    case "InvalidEmail":
      throw new RegistrationException("INVALID_EMAIL");
    case "EmailTaken":
      throw new RegistrationException("EMAIL_TAKEN");
    case "StorageUnavailable":
      throw new RegistrationException("STORAGE_UNAVAILABLE");
  }

  const exhaustive: never = result.error;
  return exhaustive;
};
```

Tại đây, những lỗi đã biết được cố ý chuyển thành `RegistrationException`. Lời gọi `registerOrThrow` phải tuân theo hợp đồng của API ném ngoại lệ. Còn `registerUser` vẫn giữ hợp đồng `Promise<Result<User, RegisterError>>` phục vụ các thành phần ưu tiên xử lý lỗi như dữ liệu.

Để tránh “chuyển qua chuyển lại” không cần thiết, mỗi ranh giới nên có **một hướng chuyển đổi rõ ràng**. Không nên bắt ngoại lệ, đổi sang `Result`, ném lại, rồi lại bắt thành `Result` qua nhiều tầng mà không bổ sung thông tin hay thay đổi hợp đồng thực sự.

## 9. Khi nào giá trị thiếu trở thành lỗi?

Trong chương **Lỗi và giá trị thiếu**, ranh giới chuyển đổi còn áp dụng cho `Option`/`Maybe`. Xét một phép tìm tài khoản:

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const requireUser = (
  found: Option<User>,
): Result<User, Readonly<{ kind: "UserNotFound" }>> =>
  found.kind === "some"
    ? ok(found.value)
    : err({ kind: "UserNotFound" });
```

Ở thao tác *tìm kiếm tùy chọn*, `none` có thể là kết quả hoàn toàn hợp lệ. Ở thao tác *cập nhật một tài khoản bắt buộc tồn tại*, cùng `none` ấy trở thành `Err(UserNotFound)`. Nếu thao tác được đưa ra qua HTTP, ranh giới đầu ra có thể ánh xạ nó sang `404`. Việc chuyển đổi diễn ra khi **ngữ nghĩa yêu cầu thay đổi**, không đơn thuần vì một giá trị là `null`/`undefined`.

Không nên ném ngoại lệ cho mỗi `None` theo phản xạ. Trước tiên hãy xác định việc vắng mặt có được dự kiến trong luồng xử lý hay không. Ngược lại, cũng không nên thay tất cả `null` bằng `Ok(null)` nếu việc thiếu giá trị là vi phạm hợp đồng.

## 10. Sai lầm thường gặp và các nguyên tắc thiết kế

**Bắt tất cả rồi trả lỗi nghiệp vụ chung.** `catch (e) { return err({ kind: "InvalidInput" }) }` quanh toàn bộ quy trình có thể che bug. Hãy bắt gần nguồn và chỉ chuyển những loại ngoại lệ có ý nghĩa đã biết; giữ đường đi cho lỗi bất ngờ.

**Bắt lỗi mà không chờ Promise.** `try { return repo.create(email); } catch { ... }` không bắt được việc Promise trả về rồi mới reject. Với thao tác bất đồng bộ cần chuyển lỗi, dùng `return await repo.create(email)` trong `try` hoặc gắn `.catch` có phân loại tương đương.

**Dùng `Error.message` làm hợp đồng công khai.** Chuỗi thông báo của SDK có thể thay đổi, mang dữ liệu nhạy cảm hoặc không được địa phương hóa. Hãy ánh xạ sang `kind`/`code` ổn định, dùng thông báo công khai được kiểm soát và giữ nguyên nhân nội bộ tại nơi ghi log.

**Đưa mã HTTP vào domain.** `Err({ status: 409 })` trong lõi nghiệp vụ buộc mô hình phụ thuộc giao thức. Một kiểu `EmailTaken` có thể được ánh xạ sang `409` ở HTTP, exit code tương ứng ở CLI hoặc thông báo trên giao diện mà không đổi domain.

**Biến mọi ngoại lệ hạ tầng thành lỗi có thể thử lại.** Lỗi xác thực cơ sở dữ liệu, lỗi cấu hình, truy vấn sai và nghẽn kết nối không có cùng ý nghĩa. Chỉ gắn nhãn `StorageUnavailable` cho các loại lỗi thật sự được xác định theo hợp đồng adapter; chính sách retry cần thêm giới hạn, backoff và nhận thức về tính idempotent của thao tác.

**Bỏ quên đường hủy và lỗi không thể phục hồi.** Hủy theo `AbortSignal` hoặc ngắt tác vụ có thể là một kết quả điều khiển luồng riêng. Không nên biến nó thành “email sai” hoặc tự động retry khi người dùng đã hủy. Với lỗi bất ngờ, để ranh giới hệ thống xử lý và quan sát đúng mức.

**Cho rằng có `Result` là hết tác dụng phụ.** `Result` là dữ liệu; hàm bất đồng bộ vẫn có thể truy cập mạng, ghi tệp hoặc thay đổi cơ sở dữ liệu. Lợi ích nằm ở việc **biểu diễn và hợp thành thất bại đã dự kiến rõ ràng**, còn I/O phải được đặt và kiểm soát ở các ranh giới thích hợp.

## 11. Bài tập vận dụng

**Bài 1 — Phân loại lỗi.** Một API cập nhật hồ sơ gặp các trường hợp: JSON sai cú pháp, người dùng không tồn tại, thư viện báo mất kết nối, dữ liệu thành công nhưng một hàm nội bộ truy cập nhầm thuộc tính, và client hủy request. Hãy chỉ ra trường hợp nào nên được mô hình hóa thành `Result`/`Option`, trường hợp nào nên đi qua bộ xử lý lỗi ngoài cùng và trường hợp nào cần tín hiệu hủy riêng. Giải thích dựa trên khả năng dự kiến và phục hồi.

**Bài 2 — Xây adapter.** Viết một hàm `loadConfig(path): Promise<Result<Config, ConfigLoadError>>` gọi API đọc tệp có thể ném ngoại lệ. Hãy phân biệt lỗi `FileNotFound` (có thể là `Err(MissingConfig)` nếu ứng dụng bắt buộc có tệp), lỗi `PermissionDenied` và ngoại lệ không biết loại. Không đặt `try/catch` quanh logic cấu hình thuần phía sau.

**Bài 3 — Thiết kế giao thức.** Với `Result<Order, OrderError>` có các biến thể `InvalidQuantity`, `OutOfStock` và `DependencyUnavailable`, hãy đề xuất phản hồi HTTP phù hợp và một adapter CLI cho cùng kiểu lỗi. Giải thích vì sao không thêm `httpStatus` vào `OrderError`.

**Bài 4 — Kiểm tra ranh giới `await`.** So sánh:

```ts
// Phương án A: Promise được trả ra trước khi reject.
try {
  return repo.create(email);
} catch (e) {
  return handle(e);
}

// Phương án B: rejection đi vào catch hiện tại.
try {
  return await repo.create(email);
} catch (e) {
  return handle(e);
}
```

Giả sử `repo.create` luôn trả Promise và có thể reject bất đồng bộ. **Đáp án:** phương án B cho phép `catch` bắt rejection để phân loại tại ranh giới; phương án A chỉ bắt lỗi bị ném đồng bộ trước khi trả Promise. Đoạn này minh họa nguyên tắc; `handle` phải được định nghĩa trong chương trình thật và chỉ ánh xạ những lỗi đã biết.

**Câu hỏi tự kiểm tra:** Khi nào một `Result` nên chuyển thành ngoại lệ? Khi API nhận bên ngoài yêu cầu cơ chế `throw`/rejection và việc chuyển đổi diễn ra có chủ đích tại adapter. Khi nào ngoại lệ nên chuyển thành `Result`? Khi nó là một thất bại dự kiến, được nhận diện tin cậy tại ranh giới I/O/parse và bên gọi có chính sách xử lý theo kiểu lỗi.

Thiết kế ranh giới tốt giúp luồng nghiệp vụ nói rõ những điều *có thể thất bại theo dự kiến*, còn các ngoại lệ bất ngờ được giữ lại để hệ thống xử lý và điều tra. Nhờ tách chuyển đổi lỗi ở adapter và giao thức, ta có thể hợp thành các hàm theo phong cách hàm, kiểm thử các nhánh lỗi như dữ liệu thông thường và vẫn vận hành an toàn trong môi trường có I/O cùng framework sử dụng ngoại lệ.
