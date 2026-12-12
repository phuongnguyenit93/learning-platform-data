# Đồng nhất validation giữa API và domain model

Trong module `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, input validation cần được thực hiện nhất quán từ ranh giới tiếp nhận request đến nơi nghiệp vụ thực sự thay đổi trạng thái. API có thể kiểm tra cấu trúc HTTP/JSON, kiểu dữ liệu và hợp đồng endpoint; domain model phải bảo vệ các bất biến nghiệp vụ của chính nó. Nếu hai lớp áp dụng quy tắc khác nhau, ứng dụng có thể từ chối nhầm dữ liệu hợp lệ, chấp nhận dữ liệu mà nghiệp vụ không cho phép hoặc để một luồng nội bộ bỏ qua kiểm soát chỉ vì nó không đi qua HTTP.

Đồng nhất validation không có nghĩa là đặt mọi quy tắc vào một middleware hoặc sao chép cùng một bộ kiểm tra ở mọi nơi. Cần xác định rõ quyền sở hữu của từng quy tắc: API chịu trách nhiệm về giao thức và hình dạng request; domain model chịu trách nhiệm về ý nghĩa, trạng thái và bất biến nghiệp vụ; database củng cố các ràng buộc cần được bảo vệ ở tầng lưu trữ và giao dịch. Các lớp phối hợp với nhau qua kiểu dữ liệu và hợp đồng rõ ràng.

## 1. Vì sao validation bị lệch giữa API và domain model

Một ứng dụng thường có nhiều đường vào cùng một nghiệp vụ: REST/GraphQL API, message queue, tác vụ định kỳ, import, giao diện quản trị hoặc lời gọi service-to-service. Nếu quy tắc chỉ nằm ở controller, những đường vào khác có thể tạo ra trạng thái không hợp lệ. Ngược lại, nếu API tự định nghĩa lại toàn bộ quy tắc nghiệp vụ, các endpoint có thể dần khác nhau khi yêu cầu thay đổi.

Các tình huống thường gặp:

- API A cho phép `quantity` từ 1 đến 100, API B cho phép đến 500 vì dùng một validator cũ.
- Controller kiểm tra `startDate` trước `endDate`, nhưng một worker cập nhật hai trường trực tiếp mà không kiểm tra quan hệ giữa chúng.
- DTO có trường `status` và được bind thẳng vào entity, cho phép client chuyển bản ghi sang trạng thái chỉ dành cho workflow nội bộ.
- API kiểm tra số dư trước khi gọi service, nhưng domain không kiểm tra lại trong transaction; hai request đồng thời có thể cùng sử dụng một số dư.
- Một quy tắc được sao chép trong nhiều annotation hoặc regex, nhưng một nơi được cập nhật còn những nơi khác không đổi.
- Database chỉ nhận dữ liệu mà không có constraint phù hợp; dữ liệu cũ hoặc luồng import có thể tạo bản ghi vi phạm bất biến.

Hậu quả không chỉ là lỗi chất lượng dữ liệu. Dữ liệu sai có thể làm sai quyết định authorization, vượt giới hạn tài chính, truy cập chéo tenant, kích hoạt injection ở sink phía sau hoặc làm hệ thống xử lý tài nguyên không dự kiến.

## 2. Phân chia trách nhiệm theo lớp

| Lớp | Trách nhiệm validation | Ví dụ |
|---|---|---|
| Transport/API | Parse giao thức; kiểm tra Content-Type, schema request, trường bắt buộc, kiểu, kích thước và giới hạn request | JSON phải có `amountMinor` là số nguyên an toàn; body không vượt giới hạn |
| Application/use case | Điều phối các bước, xác định actor và ngữ cảnh, gọi domain và authorization phù hợp | Xác định người dùng hiện tại; tải aggregate; thực hiện lệnh chuyển tiền trong transaction |
| Domain model | Bảo vệ bất biến, quy tắc nghiệp vụ, chuyển trạng thái và tính nhất quán của đối tượng | Số tiền phải dương; tài khoản nguồn khác tài khoản đích; không chuyển từ trạng thái đã đóng |
| Persistence/database | Củng cố ràng buộc lưu trữ, tính duy nhất, quan hệ và điều kiện giao dịch | `NOT NULL`, `CHECK`, unique constraint, foreign key và transaction |
| Output/API response | Chỉ trả trường được phép; serialize và encode theo định dạng/ngữ cảnh đích | Response DTO không chứa secret; JSON được tạo bằng serializer |

API validation trả lời: “Request có tuân theo hợp đồng endpoint không?”. Domain validation trả lời: “Thao tác này có tạo ra trạng thái nghiệp vụ hợp lệ không?”. Hai câu hỏi liên quan nhưng không giống nhau.

Ví dụ, JSON có thể hợp lệ về cấu trúc với `status: "approved"`, nhưng người dùng hiện tại không có quyền phê duyệt. API parser có thể nhận diện giá trị enum, nhưng authorization phải xác định người gọi có quyền hay không và domain workflow phải xác nhận trạng thái hiện tại cho phép chuyển sang `approved`.

## 3. Xác định nguồn sự thật cho từng quy tắc

Trước khi viết validator, hãy phân loại quy tắc:

- **Quy tắc giao thức:** kích thước HTTP body, Content-Type, encoding, cú pháp JSON và giới hạn header thuộc lớp transport hoặc gateway.
- **Quy tắc hợp đồng API:** trường bắt buộc, tên trường công khai, định dạng biểu diễn, kiểu dữ liệu trên wire và cách trả lỗi thuộc API version/schema.
- **Quy tắc giá trị miền:** số tiền dương, mã tiền tệ hỗ trợ, khoảng thời gian hợp lệ, định dạng định danh nghiệp vụ và giới hạn sản phẩm thuộc domain/value object hoặc chính sách nghiệp vụ có thẩm quyền.
- **Bất biến aggregate:** quan hệ giữa nhiều trường, trạng thái chuyển đổi, quyền sở hữu và điều kiện thay đổi một đối tượng thuộc domain model/domain service.
- **Ràng buộc lưu trữ:** duy nhất, khóa ngoại, không null và các điều kiện có thể bảo vệ bằng transaction/constraint thuộc database, đồng thời phải được phản ánh trong mô hình nghiệp vụ.
- **Quyền truy cập:** actor có thể thực hiện hành động trên resource nào là authorization; không được thay bằng validation kiểu hoặc enum.

Mỗi quy tắc nên có một chủ sở hữu có thẩm quyền. Những lớp khác có thể kiểm tra sớm để phản hồi nhanh, nhưng kết quả kiểm tra sớm không miễn trách nhiệm cho lớp sở hữu quy tắc. Ví dụ, API có thể kiểm tra sơ bộ số tiền để trả lỗi thân thiện; domain value object vẫn phải từ chối số tiền ngoài miền hợp lệ vì nó có thể được tạo từ queue hoặc batch job.

## 4. Đưa bất biến vào domain model

Domain model nên bảo vệ trạng thái hợp lệ qua constructor, factory method, value object hoặc phương thức thay đổi trạng thái. Không nên để bất kỳ caller nào có thể tạo object tùy ý rồi gắn một cờ `validated = true` để bỏ qua kiểm tra.

Một value object đại diện cho khái niệm nghiệp vụ có thể sở hữu các điều kiện bất biến của khái niệm đó. Ví dụ dưới đây minh họa số tiền chuyển khoản được lưu theo đơn vị nhỏ nhất của tiền tệ:

```typescript
type CurrencyCode = "VND" | "USD" | "EUR";

type Result<T> =
  | { ok: true; value: T }
  | { ok: false; code: string; message: string };

function isCurrencyCode(value: unknown): value is CurrencyCode {
  return value === "VND" || value === "USD" || value === "EUR";
}

class TransferAmount {
  private constructor(
    readonly minorUnits: number,
    readonly currency: CurrencyCode
  ) {}

  static create(minorUnits: unknown, currency: unknown): Result<TransferAmount> {
    if (typeof minorUnits !== "number" || !Number.isSafeInteger(minorUnits)) {
      return { ok: false, code: "AMOUNT_NOT_INTEGER", message: "Amount must be a safe integer" };
    }

    if (!isCurrencyCode(currency)) {
      return { ok: false, code: "CURRENCY_UNSUPPORTED", message: "Currency is not supported" };
    }

    if (minorUnits <= 0 || minorUnits > transferPolicy.maxMinorUnits(currency)) {
      return { ok: false, code: "AMOUNT_OUT_OF_RANGE", message: "Amount is outside the allowed range" };
    }

    return {
      ok: true,
      value: new TransferAmount(minorUnits, currency)
    };
  }
}
```

Trong thiết kế này, `TransferAmount.create` là nơi tạo ra một giá trị tiền có ý nghĩa trong domain. Nó kiểm tra số nguyên an toàn, tiền tệ được hỗ trợ và giới hạn nghiệp vụ. `transferPolicy` là chính sách có thẩm quyền của domain, được cung cấp từ cấu hình hoặc dịch vụ chính sách đã được kiểm soát. API không tự tạo một con số giới hạn riêng rồi coi đó là quyết định cuối cùng.

Domain aggregate cũng cần bảo vệ các bất biến liên quan nhiều trường:

```typescript
class Transfer {
  private constructor(
    readonly sourceAccountId: string,
    readonly destinationAccountId: string,
    readonly amount: TransferAmount
  ) {}

  static create(
    sourceAccountId: string,
    destinationAccountId: string,
    amount: TransferAmount
  ): Result<Transfer> {
    if (sourceAccountId === destinationAccountId) {
      return {
        ok: false,
        code: "SAME_SOURCE_AND_DESTINATION",
        message: "Source and destination must differ"
      };
    }

    return {
      ok: true,
      value: new Transfer(sourceAccountId, destinationAccountId, amount)
    };
  }
}
```

Các kiểm tra này không thay thế authorization hoặc kiểm tra số dư. Use case cần xác định actor có quyền chuyển tiền từ tài khoản nguồn, tài khoản đích có thể nhận tiền và số dư hiện tại đủ hay không. Những kiểm tra phụ thuộc trạng thái hiện tại cần được thực hiện trong transaction hoặc cơ chế đồng bộ phù hợp để tránh race condition.

## 5. API nên parse hợp đồng và chuyển thành command có kiểu

API adapter chịu trách nhiệm chuyển dữ liệu bên ngoài thành kiểu nội bộ. Nó nên từ chối payload sai cú pháp, trường sai kiểu, trường không hỗ trợ hoặc vượt giới hạn giao thức trước khi gọi nghiệp vụ. Sau đó, API tạo command/value object theo domain contract và chuyển lỗi thành mã HTTP phù hợp.

Luồng tổng quát:

```mermaid
flowchart TD
    A[HTTP request] --> B[Parse JSON và kiểm tra schema API]
    B -->|Sai hợp đồng| C[400 hoặc 422]
    B -->|Hợp lệ về cấu trúc| D[Canonicalize và tạo domain value objects]
    D -->|Giá trị miền không hợp lệ| E[Ánh xạ domain error sang API error]
    D -->|Tạo command thành công| F[Application use case]
    F --> G[Authentication và authorization]
    G -->|Không có quyền| H[403 hoặc 404 theo chính sách]
    G -->|Được phép| I[Domain aggregate và invariants]
    I -->|Không hợp lệ| J[Domain error]
    I -->|Hợp lệ| K[Transaction và persistence constraints]
    K --> L[Response DTO và JSON serializer]
```

Ví dụ adapter có thể kiểm tra cấu trúc request trước khi dùng factory của domain:

```typescript
type CreateTransferRequest = {
  sourceAccountId: string;
  destinationAccountId: string;
  amountMinor: number;
  currency: string;
};

async function createTransferEndpoint(request: HttpRequest) {
  const body = parseJsonObject(request.body);
  if (!body) {
    return httpError(400, "INVALID_JSON");
  }

  if (
    typeof body.sourceAccountId !== "string" ||
    typeof body.destinationAccountId !== "string" ||
    typeof body.amountMinor !== "number" ||
    typeof body.currency !== "string"
  ) {
    return httpError(422, "INVALID_REQUEST_FIELDS");
  }

  const amount = TransferAmount.create(body.amountMinor, body.currency);
  if (!amount.ok) {
    return mapDomainValidationError(amount);
  }

  const command = {
    sourceAccountId: body.sourceAccountId,
    destinationAccountId: body.destinationAccountId,
    amount: amount.value
  };

  const result = await transferUseCase.execute(command, request.actor);
  return mapUseCaseResultToResponse(result);
}
```

Ví dụ được rút gọn để minh họa ranh giới trách nhiệm; `parseJsonObject`, `httpError` và các hàm ánh xạ là thành phần của framework/ứng dụng. Trong code thực tế, cần kiểm tra thêm độ dài và định dạng account ID, trường không được hỗ trợ theo hợp đồng API, Content-Type, kích thước body và authorization trên từng tài khoản. Domain value object vẫn phải được tạo từ mọi đường vào, không chỉ endpoint này.

## 6. Dùng cùng domain rules cho mọi đường vào

Một domain operation có thể được gọi bởi HTTP API, worker, import hoặc tác vụ quản trị. Tất cả đường vào cần hội tụ về cùng application use case/domain API để bảo vệ các bất biến giống nhau.

| Đường vào | Kiểm tra riêng của adapter | Kiểm tra chung cần đi qua |
|---|---|---|
| REST API | HTTP, JSON schema, trường và kích thước request | Domain value object, aggregate invariants, authorization và transaction |
| GraphQL | Schema GraphQL, argument và giới hạn query/depth | Domain value object, aggregate invariants, authorization và transaction |
| Queue worker | Message schema/version, nguồn gửi, replay và idempotency | Domain value object, aggregate invariants, trạng thái hiện tại và authorization theo ngữ cảnh |
| Import/batch | Định dạng file, số dòng, encoding và giới hạn tài nguyên | Domain factory/use case; lỗi theo từng bản ghi và chính sách transaction |
| Admin tool | Authentication mạnh, quyền quản trị và schema thao tác | Domain invariant; audit; quy trình phê duyệt nếu cần |
| Service-to-service | Token/audience/scope, request schema và caller identity | Domain invariant, authorization trên resource và kiểm tra trạng thái |

Không nên để worker ghi trực tiếp vào bảng nghiệp vụ hoặc dùng repository để bỏ qua domain method chỉ vì message đã được service nguồn validate. Producer và consumer có thể cùng kiểm tra, nhưng consumer phải bảo vệ hành động mà nó thực hiện.

## 7. Tránh trùng lặp quy tắc và drift

Sao chép cùng một giới hạn vào controller, GraphQL resolver, worker và domain service tạo ra nhiều nguồn sự thật. Sau một lần thay đổi, các bản sao có thể không còn đồng nhất.

Các nguyên tắc giảm drift:

- Đặt bất biến nghiệp vụ trong domain model hoặc domain policy có chủ sở hữu rõ ràng.
- Dùng value object/factory chung cho kiểu miền như tiền tệ, khoảng thời gian, mã định danh hoặc trạng thái nếu các adapter cần cùng quy tắc.
- Sinh hoặc chia sẻ API schema từ hợp đồng được quản lý khi phù hợp, nhưng không để framework API trở thành dependency bắt buộc của domain layer.
- Giữ DTO/API request riêng với entity/domain aggregate; ánh xạ trường công khai một cách tường minh.
- Dùng constant hoặc policy object có phiên bản thay vì lặp literal ở nhiều nơi.
- Với danh mục động, lấy từ nguồn sự thật có thẩm quyền và xác định cache/refresh policy; không tạo một danh sách tĩnh khác trong từng service.
- Có contract test để chứng minh các adapter chấp nhận/từ chối đúng theo API contract và domain contract.

Không phải mọi kiểm tra đều nên dùng chung một hàm. API cần kiểm tra cú pháp HTTP và kích thước request; domain cần kiểm tra trạng thái và bất biến. Chia sẻ một validator quá tổng quát có thể làm domain phụ thuộc transport hoặc khiến API không thể đưa ra lỗi phù hợp. Hãy chia sẻ đúng phần quy tắc miền, giữ phần quy tắc giao thức ở adapter.

## 8. Canonicalization và chuyển đổi kiểu ở đúng ranh giới

API thường nhận chuỗi trong query string hoặc JSON rồi chuyển thành kiểu miền. Quá trình chuyển đổi cần có quy tắc rõ ràng và chỉ thực hiện một lần theo ngữ nghĩa của trường.

- Parse số nghiêm ngặt; từ chối chuỗi có phần đuôi, số không hữu hạn, số vượt độ chính xác hoặc sai đơn vị.
- Parse ngày giờ theo định dạng và múi giờ đã công bố; không dùng múi giờ mặc định của máy chủ làm giả định ngầm.
- Chuẩn hóa Unicode hoặc chữ hoa/thường chỉ khi định danh nghiệp vụ cho phép; không thay đổi token, chữ ký hoặc ID phân biệt hoa/thường.
- Trim khoảng trắng chỉ khi hợp đồng trường quy định; không âm thầm sửa một giá trị điều khiển để nó trở thành lựa chọn khác.
- Giải mã URL theo đúng tầng chịu trách nhiệm; tránh decode lặp giữa proxy, framework và domain.
- Giữ đơn vị rõ ràng, ví dụ `amountMinor` thay vì một số tiền không nói rõ đơn vị và độ chính xác.

Domain nên nhận kiểu đã được parse hoặc value object, không nhận một chuỗi mơ hồ rồi tự đoán cách diễn giải. Tuy nhiên, domain factory vẫn cần bảo vệ bất biến của kiểu miền để caller nội bộ không thể tạo trạng thái không hợp lệ.

## 9. Cập nhật một phần và bất biến liên trường

Validation của PATCH hoặc update một phần thường bị sai khi chỉ kiểm tra các trường được gửi. Một trường mới có thể hợp lệ riêng lẻ nhưng không còn hợp lệ khi kết hợp với trạng thái hiện tại của aggregate.

Ví dụ, một lịch đặt chỗ có `startAt` và `endAt`. Request PATCH chỉ thay `startAt`; kiểm tra rằng thời điểm mới là ngày hợp lệ chưa đủ. Domain phải áp dụng thay đổi lên trạng thái hiện tại rồi kiểm tra `startAt < endAt`, giới hạn thời lượng và trạng thái lịch có cho phép chỉnh sửa hay không.

Quy trình an toàn:

1. Parse và validate hình dạng patch theo hợp đồng API.
2. Tải aggregate hiện tại sau khi xác thực caller và kiểm tra quyền truy cập.
3. Áp dụng các thay đổi được phép qua domain method; không bind trực tiếp patch vào entity.
4. Domain kiểm tra bất biến trên trạng thái kết quả đầy đủ.
5. Lưu bằng transaction và optimistic locking/version check nếu có cập nhật đồng thời.
6. Trả response từ trạng thái đã lưu, không chỉ echo lại patch do client gửi.

Không cho phép client thay đổi trực tiếp trường nội bộ như `ownerId`, `approvedBy`, `balance`, `role` hoặc `version` nếu đó không phải một thao tác được hỗ trợ và được authorization riêng. Đây là cách tránh mass assignment và sửa trạng thái ngoài workflow.

## 10. Database là lớp bảo vệ bổ sung

Domain model là nơi thể hiện quy tắc nghiệp vụ, nhưng database constraints rất quan trọng để bảo vệ dữ liệu trước race condition, lỗi code hoặc các luồng ghi khác. Ví dụ:

- `NOT NULL` cho trường bắt buộc.
- `CHECK` cho miền số học đơn giản như số lượng lớn hơn 0.
- Unique constraint cho mã định danh hoặc khóa nghiệp vụ cần duy nhất.
- Foreign key để bảo vệ quan hệ tham chiếu.
- Transaction để bảo đảm nhiều thay đổi liên quan cùng thành công hoặc cùng thất bại.
- Optimistic locking hoặc điều kiện cập nhật theo version để ngăn ghi đè trạng thái đã thay đổi.

Constraint database thường không thay thế được toàn bộ domain policy, đặc biệt với quy tắc phụ thuộc nhiều aggregate hoặc dịch vụ bên ngoài. Nhưng nếu một invariant có thể được củng cố ở database, việc đó giúp bảo vệ dữ liệu trước những đường ghi không dự kiến. Khi constraint bị vi phạm, application layer cần ánh xạ lỗi phù hợp và không trả chi tiết SQL cho client.

## 11. Ánh xạ lỗi validation nhất quán

Domain error và API error phục vụ hai mục đích khác nhau. Domain nên biểu diễn lỗi bằng mã ổn định có ý nghĩa nghiệp vụ; API adapter ánh xạ mã đó thành status code và response theo hợp đồng endpoint.

| Loại lỗi | Ví dụ | Cách phản hồi API thường dùng |
|---|---|---|
| Parse/transport | JSON sai cú pháp, Content-Type không hỗ trợ | 400 hoặc 415 |
| Request schema | Thiếu trường, sai kiểu, trường không được hỗ trợ | 400 hoặc 422 theo hợp đồng |
| Domain invariant | Số tiền ngoài giới hạn, chuyển trạng thái không hợp lệ | 422 hoặc 409 tùy ngữ nghĩa |
| Authorization | Caller không có quyền trên tài khoản | 403 hoặc 404 theo chính sách chống dò tài nguyên |
| Concurrency/state conflict | Version đã đổi, trạng thái bị cập nhật đồng thời | 409 hoặc cơ chế retry an toàn |
| Infrastructure | Database hoặc dependency không khả dụng | 5xx với mã lỗi chung và request ID |

Không đưa stack trace, câu SQL, cấu hình nội bộ hoặc dữ liệu nhạy cảm vào response. Thông báo cho người dùng nên nêu trường hoặc quy tắc có thể sửa; log nội bộ có thể chứa domain error code và correlation ID nhưng phải tránh lưu raw payload không cần thiết.

## 12. Thay đổi quy tắc và tương thích phiên bản

Khi quy tắc nghiệp vụ thay đổi, cần xác định tác động đến API, worker, dữ liệu đã lưu và các client cũ.

- Nếu API version mới thay đổi tên trường hoặc biểu diễn, adapter mới ánh xạ về cùng command/domain concept nếu ý nghĩa nghiệp vụ không đổi.
- Nếu giới hạn nghiệp vụ thay đổi, cập nhật domain policy có thẩm quyền và xác định cách xử lý request, message và dữ liệu cũ.
- Nếu enum có trạng thái mới, kiểm tra mọi consumer, serializer, switch statement, database constraint và client có thể gặp giá trị đó.
- Với message queue, version schema và định nghĩa rõ cách xử lý message cũ; không để worker diễn giải một field theo ý nghĩa mới mà producer cũ không biết.
- Với dữ liệu lịch sử, migration và audit cần xác định bản ghi nào phải sửa, từ chối, cách ly hoặc được grandfather theo chính sách rõ ràng.
- Triển khai theo thứ tự tương thích: hỗ trợ schema mới trước khi producer phát message mới; theo dõi consumer cũ trước khi loại bỏ schema cũ.

Không nới domain invariant chỉ để một client cũ tiếp tục gửi dữ liệu sai. Nếu cần tương thích, xử lý chuyển đổi ở adapter/version boundary và giữ quy tắc miền hiện hành.

## 13. Kiểm thử tính nhất quán giữa API và domain

Kiểm thử cần chứng minh cả hai lớp thực hiện đúng trách nhiệm và mọi đường vào đều hội tụ về cùng bất biến.

**Domain unit tests:**

- Tạo value object với giá trị hợp lệ, sai kiểu, ngoài min/max và biên chính xác.
- Kiểm tra aggregate invariants, quan hệ liên trường và chuyển trạng thái.
- Kiểm tra domain method không thể tạo trạng thái sai qua setter hoặc constructor công khai.
- Kiểm tra lỗi domain có mã ổn định và không phụ thuộc HTTP/framework.

**API contract/integration tests:**

- Request đúng schema được parse thành command có kiểu.
- JSON sai cú pháp, trường sai kiểu, trường lạ hoặc payload quá lớn bị từ chối theo hợp đồng.
- Giá trị đúng schema nhưng vi phạm domain invariant được ánh xạ thành response phù hợp.
- Domain error không làm lộ stack trace, SQL hoặc dữ liệu nội bộ.
- API response chỉ chứa trường cho phép và được serialize đúng định dạng.

**Cross-entry tests:**

- Cùng một dữ liệu đi qua REST, queue, import và admin tool phải chịu cùng domain invariant.
- Không có đường ghi nào bỏ qua domain factory/use case.
- Kiểm tra quyền và tenant ownership độc lập với validation kiểu/enum.
- Kiểm tra hai request đồng thời, stale version, retry và idempotency.

**Boundary/property tests:**

- Thử min, max, ngay dưới và ngay trên giới hạn.
- Thử Unicode, khoảng trắng, encoding, số lớn và đơn vị sai theo hợp đồng.
- Thử PATCH với từng trường và tổ hợp trường ảnh hưởng bất biến.
- Khi policy hoặc schema thay đổi, chạy regression suite cho mọi adapter liên quan.

## 14. Ví dụ tổng hợp: cập nhật lịch đặt chỗ

Giả sử sản phẩm cho phép tạo và cập nhật lịch đặt chỗ với `startAt`, `endAt` và `participantCount`.

**API boundary:** parse timestamp theo định dạng ISO 8601 được công bố, yêu cầu số người tham gia là số nguyên, giới hạn request và từ chối trường không được hỗ trợ. Đây là kiểm tra giao thức và hình dạng request.

**Domain value objects:** tạo `TimeRange` và `ParticipantCount`. `TimeRange` xác nhận thời điểm bắt đầu trước kết thúc và thời lượng không vượt chính sách; `ParticipantCount` xác nhận số người nằm trong miền sản phẩm hỗ trợ. Các factory này được dùng cả từ API và worker import.

**Domain aggregate:** kiểm tra lịch đang ở trạng thái cho phép sửa, địa điểm có đủ sức chứa, người tạo có quyền thay đổi và tổ hợp thời gian/số người không vi phạm quy tắc đặt chỗ. Nếu có xung đột lịch, kiểm tra trong transaction hoặc cơ chế khóa phù hợp.

**Persistence:** lưu bằng transaction, dùng constraint cho những điều kiện có thể biểu diễn ở database và version check để tránh hai cập nhật ghi đè nhau.

**Output:** tạo response DTO từ trạng thái đã lưu; serialize bằng JSON serializer và chỉ trả các trường được phép.

Nếu một tác vụ import tạo lịch mà không đi qua API, nó vẫn phải gọi cùng factory và use case. Nếu một PATCH chỉ thay `participantCount`, domain vẫn kiểm tra sức chứa và trạng thái trên aggregate đầy đủ. Như vậy, mọi adapter giữ hợp đồng riêng của mình nhưng không thể tạo ra một lịch vi phạm bất biến nghiệp vụ.

## 15. Checklist thiết kế

- [ ] Đã phân loại quy tắc thuộc transport/API, application, domain hay persistence.
- [ ] Mỗi bất biến nghiệp vụ có một nguồn sự thật và chủ sở hữu rõ ràng.
- [ ] API kiểm tra giao thức, schema, kiểu, kích thước và trường được hỗ trợ trước khi gọi use case.
- [ ] Domain factory/value object/aggregate bảo vệ bất biến dù caller đến từ HTTP, queue, import hay admin tool.
- [ ] DTO không được bind trực tiếp vào entity; trường đặc quyền không thể bị mass assignment.
- [ ] Canonicalization và chuyển đổi kiểu có quy tắc, chỉ thực hiện theo ngữ nghĩa của trường.
- [ ] Authorization được kiểm tra riêng với validation và tại thời điểm phù hợp với hành động.
- [ ] PATCH/update một phần kiểm tra trạng thái aggregate sau khi áp dụng thay đổi.
- [ ] Transaction, version check và database constraints bảo vệ các invariant cần tính nguyên tử.
- [ ] Domain error được ánh xạ nhất quán sang API response mà không lộ chi tiết nội bộ.
- [ ] API, worker, import và service-to-service có contract/cross-entry tests dùng chung domain rules.
- [ ] Thay đổi schema/policy có kế hoạch tương thích cho client, message và dữ liệu lịch sử.

Validation nhất quán bắt đầu bằng việc phân định rõ trách nhiệm. API bảo vệ hợp đồng giao tiếp và từ chối request sai sớm; domain model bảo vệ bất biến nghiệp vụ tại mọi đường vào; database củng cố tính toàn vẹn khi lưu và cập nhật đồng thời. Dùng value object, factory, command có kiểu và lỗi có mã ổn định để giảm drift, đồng thời giữ authorization và output handling thành các kiểm soát riêng. Khi đó, dữ liệu hợp lệ ở API cũng được diễn giải đúng trong domain, còn các luồng nội bộ không thể bỏ qua quy tắc chỉ vì chúng không đi qua HTTP.
