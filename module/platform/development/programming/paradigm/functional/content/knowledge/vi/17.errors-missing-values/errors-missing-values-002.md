# Phân biệt không có kết quả, đầu vào không hợp lệ và lỗi thực thi

Một hàm tìm khách hàng theo mã có thể trả về **không có khách hàng nào**. Một người dùng có thể nhập **mã khách hàng không hợp lệ**. Hoặc hệ thống có thể **không truy cập được cơ sở dữ liệu** mặc dù mã được nhập hoàn toàn hợp lệ. Nếu cả ba trường hợp đều bị biểu diễn bằng `null`, `Nothing` hoặc một thông báo `"Có lỗi"`, chương trình đánh mất thông tin quan trọng: nên cho phép tìm lại, yêu cầu sửa đầu vào hay cảnh báo sự cố hạ tầng?

Trong **Functional Programming**, một lựa chọn thiết kế mạnh là **biểu diễn từng khả năng bằng kiểu dữ liệu tường minh**. Tính thuần, dữ liệu bất biến và các kiểu tổng (*sum types*) giúp tách logic nghiệp vụ khỏi tác dụng phụ, khiến mã gọi hàm phải xem xét các trường hợp được dự kiến. Nhưng không phải mọi lỗi đều nên bị biến thành giá trị: lỗi lập trình ngoài dự kiến, lỗi môi trường không thể khôi phục và việc hủy tác vụ cần được xử lý phù hợp với ranh giới thực thi.

Bài thuộc chương **Lỗi và giá trị thiếu** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là phân biệt đúng ba khái niệm, chọn kiểu `Maybe`/`Option`, `Either`/`Result` hay cơ chế ngoại lệ một cách có căn cứ, rồi kết hợp chúng với `map`, `flatMap`/`bind` và lớp biên I/O.

Sau bài này, bạn có thể:

- Phân loại **không có kết quả**, **đầu vào không hợp lệ** và **lỗi thực thi** theo hợp đồng nghiệp vụ.
- Chọn cấu trúc dữ liệu biểu diễn chính xác từng trạng thái, kể cả khi chúng có thể xuất hiện cùng lúc.
- Viết hàm tổng quát, ưu tiên **hàm thuần** cho kiểm tra/biến đổi dữ liệu và cô lập **tác dụng phụ** ở lớp biên.
- Phân biệt xử lý lỗi dự kiến bằng `Either`/`Result` với bắt ngoại lệ, retry, timeout và hủy tác vụ.
- Tránh các lỗi phổ biến khi dùng `null`, `undefined`, `Nothing`, mã HTTP hoặc `catch` quá rộng.

## 1. Ba trạng thái khác nhau trong cùng một tình huống

Giả sử người dùng gửi chuỗi mã `"42"` để tìm hồ sơ. Trước khi trả lời, hệ thống phải xét:

1. **Đầu vào có hợp lệ không?** Ví dụ mã phải là số nguyên dương trong phạm vi cho phép.
2. **Nếu hợp lệ, có hồ sơ tương ứng không?** Một mã chưa từng tồn tại có thể là một kết quả tra cứu bình thường.
3. **Trong quá trình tra cứu, hệ thống có hoạt động được không?** Cơ sở dữ liệu có thể timeout, mất kết nối hoặc trả lỗi giao thức.

~~~text
Chuỗi mã từ người dùng
         |
         v
  [Kiểm tra đầu vào]
     |          |
   Sai         Đúng
     |          |
     v          v
InputError   [Tra cứu]
               |      \
               |       \-- Không kết nối/timeout --> ExecutionError
               |
          Có hồ sơ?
            /    \
          Có      Không
           |        |
           v        v
       Found(User)  NotFound
~~~

| Trạng thái | Điều nó khẳng định | Phản hồi thường phù hợp |
| --- | --- | --- |
| **Không có kết quả** (*absence/not found*) | Phép tra cứu **đã thực hiện được**, nhưng không có giá trị tương ứng trong phạm vi tìm kiếm | Hiển thị danh sách rỗng, tạo mới, báo không tìm thấy hoặc chọn cách xử lý nghiệp vụ |
| **Đầu vào không hợp lệ** (*invalid input*) | Yêu cầu **không đáp ứng quy tắc đầu vào**; chưa nên thực hiện thao tác nghiệp vụ dựa trên dữ liệu đó | Hiển thị lỗi ở trường tương ứng; yêu cầu sửa hoặc từ chối yêu cầu |
| **Lỗi thực thi** (*execution failure*) | Có vấn đề khi **thực hiện** một thao tác: I/O, kết nối, quyền truy cập, môi trường hoặc lỗi phần mềm | Ghi nhận lỗi, xử lý hạ tầng, retry có kiểm soát hoặc thông báo sự cố |

**Không có kết quả không tự động là lỗi.** Trong chức năng tìm kiếm, trả danh sách rỗng là trạng thái hợp lệ. Nhưng trong chức năng chuyển tiền đến một tài khoản bắt buộc phải tồn tại, "không tìm thấy tài khoản đích" có thể là **lỗi nghiệp vụ**. Vì vậy, cách đặt tên và kiểu trả về phải dựa trên **hợp đồng của từng chức năng**, không chỉ dựa vào cấu trúc dữ liệu.

**Đầu vào không hợp lệ cũng không đồng nghĩa sự cố hệ thống.** Người dùng nhập chữ thay cho số là tình huống được dự kiến; cơ sở dữ liệu bị mất kết nối là một loại thất bại khác. Việc trộn chúng khiến ứng dụng có thể retry những yêu cầu không bao giờ thành công, hoặc yêu cầu người dùng sửa dữ liệu khi lỗi nằm ở máy chủ.

## 2. Thiết kế theo trạng thái đầu ra thay vì dùng một giá trị đặc biệt

Đoạn mã sau nhập nhằng:

~~~typescript
function findUser(rawId: string): User | null {
  // null có nghĩa là mã sai, không tìm thấy hay lỗi truy cập?
  throw new Error("Đây chỉ là ví dụ giao diện thiếu thông tin");
}
~~~

Lời gọi `findUser("abc")`, `findUser("999")` và `findUser("1")` khi database bị ngắt không thể được phân biệt nếu tất cả đều nhận `null`.

Một hợp đồng rõ hơn là:

~~~text
parseId : String -> Result<Id, InputError>
lookup  : Id     -> Effect<Result<Option<User>, InfrastructureError>>
~~~

Ở đây:

- `Result<Id, InputError>` nói rằng **kiểm tra đầu vào có thể thất bại**.
- `Option<User>` nói rằng **tra cứu có thể không tìm thấy** ngay cả khi đã chạy thành công.
- `Result<Option<User>, InfrastructureError>` nói rằng **chạy tra cứu có thể bị lỗi hạ tầng**, ngoài khả năng không tìm thấy.
- `Effect<...>` là ký hiệu khái niệm cho một tác vụ I/O, chẳng hạn `IO` trong Haskell hoặc một hàm trả `Promise` trong TypeScript.

Đọc từ trong ra ngoài: **nếu tác vụ chạy được và không có lỗi hạ tầng, kết quả vẫn có thể là không tìm thấy**. Từng lớp kiểu mang một ý nghĩa khác nhau; không cần gộp chúng thành một `null` chung.

## 3. `Option` / `Maybe`: mô hình hóa có hoặc không có giá trị

Về mặt khái niệm:

\[
\operatorname{Option}(A)=\operatorname{None}\mid\operatorname{Some}(A).
\]

Trong Haskell:

~~~haskell
data Maybe a = Nothing | Just a
~~~

`Maybe a` có **hai khả năng**:

- `Just x`: một giá trị `x` kiểu `a` đã có mặt;
- `Nothing`: **không có giá trị `a`**.

~~~haskell
Just 0       :: Maybe Int
Just ""      :: Maybe String
Nothing      :: Maybe Int
Just Nothing :: Maybe (Maybe Int)
~~~

`Just 0` khác `Nothing`: số không là **giá trị hợp lệ**, không phải vắng mặt. `Just ""` cũng có giá trị là chuỗi rỗng; có coi chuỗi rỗng là **đầu vào không hợp lệ** hay không phụ thuộc quy tắc của ứng dụng.

### 3.1. Khi nào `Maybe` là lựa chọn tốt?

Một tra cứu thuần:

~~~haskell
import qualified Data.Map.Strict as Map
import Data.Map.Strict (Map)

findLabel :: Map Int String -> Int -> Maybe String
findLabel labels identifier =
  Map.lookup identifier labels

exampleLabels :: Map Int String
exampleLabels = Map.fromList [(1, "Sách"), (2, "Bút")]

findLabel exampleLabels 1
-- Just "Sách"

findLabel exampleLabels 9
-- Nothing
~~~

Đây là một **tra cứu trong dữ liệu có sẵn**, không có I/O. Không tìm được khóa là kết quả dự kiến của `Map.lookup`, nên `Maybe` tự nhiên.

Nếu **không tìm thấy** phải kèm lý do cụ thể như `"đã bị xóa"`, `"ẩn do quyền truy cập"` hoặc `"không thuộc phạm vi"`, `Maybe` có thể **quá ít thông tin**. Khi đó hãy dùng một kiểu trạng thái có nhiều nhánh hoặc `Either/Result` với lỗi nghiệp vụ thích hợp.

### 3.2. `map` và `bind` giữ nguyên ngữ nghĩa vắng mặt

~~~haskell
fmap length (Just "Lan")
-- Just 3

fmap length (Nothing :: Maybe String)
-- Nothing

positive :: Int -> Maybe Int
positive n = if n > 0 then Just n else Nothing

Just 8 >>= positive
-- Just 8

Just (-8) >>= positive
-- Nothing
~~~

`fmap` chỉ biến đổi khi có giá trị. `>>=` đưa giá trị đã có vào một hàm **cũng trả về `Maybe`**, đồng thời giữ kết quả ở **một lớp `Maybe`**. Những phép hợp thành này thuận tiện, nhưng **không nói được tại sao `Nothing` xuất hiện**. Nếu thông tin đó quan trọng cho người dùng hoặc vận hành, cần một kiểu lỗi giàu ngữ nghĩa hơn.

## 4. `Either` / `Result`: biểu diễn nguyên nhân thất bại được dự kiến

Về mặt khái niệm:

\[
\operatorname{Result}(A,E)=\operatorname{Ok}(A)\mid\operatorname{Err}(E).
\]

Trong Haskell, `Either e a` thường được diễn giải như:

~~~haskell
Right value :: Either Error Value
Left  error :: Either Error Value
~~~

Ví dụ:

~~~haskell
data InputError
  = MissingId
  | NotAnInteger String
  | NonPositiveId Integer
  deriving (Eq, Show)

parseId :: String -> Either InputError Integer
parseId text =
  case reads text :: [(Integer, String)] of
    [(n, rest)] | all (== ' ') rest && n > 0 -> Right n
    [(n, rest)] | all (== ' ') rest && n <= 0 ->
      Left (NonPositiveId n)
    _ -> if null text then Left MissingId
         else Left (NotAnInteger text)
~~~

Đây là bản minh họa cách mã hóa nguyên nhân lỗi bằng constructor. Một triển khai thực tế nên xác định rõ chính sách khoảng trắng, dấu cộng/trừ, giới hạn kích thước chuỗi và độ dài mã cho phép.

**Lợi ích quan trọng:** lỗi là **dữ liệu có kiểu**, thay vì dựa vào so sánh chuỗi thông báo. Người gọi có thể xử lý `MissingId` khác `NotAnInteger` hoặc `NonPositiveId`, đồng thời compiler hỗ trợ kiểm tra mẫu (*pattern matching*) với các nhánh.

### 4.1. Không dùng `Either` như chiếc túi chứa mọi thứ

Không phải mọi `Left` đều giống nhau:

~~~text
Either InputError UserId
Either BusinessError Receipt
Either InfrastructureError (Maybe User)
~~~

Ba kiểu biểu diễn **ba tầng thất bại khác nhau**. Nếu muốn gom vào một kiểu cho tầng API, nên dùng **sum type có tên các nhánh rõ ràng**, ví dụ `RequestFailure = InvalidInput InputError | StorageFailure InfrastructureError`, thay vì mất thông tin bằng chuỗi `"error"`.

## 5. Ví dụ Haskell hoàn chỉnh: hợp lệ, không tìm thấy, tìm thấy

Ta có thể tách **parse mã** và **tra cứu thuần**. Khi tra cứu một bản đồ dữ liệu có sẵn, ba trạng thái được biểu diễn bởi `Either InputError (Maybe User)`:

~~~haskell
import Data.Char (isSpace)
import Data.Map.Strict (Map)
import qualified Data.Map.Strict as Map
import Text.Read (readMaybe)

data InputError
  = MissingId
  | NotAnInteger String
  | NonPositiveId Integer
  deriving (Eq, Show)

data User = User
  { userId :: Integer
  , userName :: String
  } deriving (Eq, Show)

parseId :: String -> Either InputError Integer
parseId raw
  | all isSpace raw = Left MissingId
  | otherwise =
      case readMaybe raw :: Maybe Integer of
        Nothing -> Left (NotAnInteger raw)
        Just n | n <= 0 -> Left (NonPositiveId n)
               | otherwise -> Right n

findUser :: Map Integer User -> Integer -> Maybe User
findUser users identifier = Map.lookup identifier users

queryUser :: Map Integer User -> String
          -> Either InputError (Maybe User)
queryUser users raw = do
  identifier <- parseId raw
  pure (findUser users identifier)

users :: Map Integer User
users = Map.fromList
  [(1, User 1 "Lan"), (3, User 3 "Minh")]
~~~

Kiểm tra:

~~~haskell
queryUser users "1"
-- Right (Just (User {userId = 1, userName = "Lan"}))

queryUser users "2"
-- Right Nothing

queryUser users "-2"
-- Left (NonPositiveId (-2))

queryUser users "abc"
-- Left (NotAnInteger "abc")

queryUser users "   "
-- Left MissingId
~~~

Các trạng thái khác nhau **ở cấu trúc kiểu**, không phụ thuộc người đọc có hiểu đúng thông báo hay không:

| Kết quả | Diễn giải |
| --- | --- |
| `Right (Just user)` | Đầu vào hợp lệ, đã tìm thấy hồ sơ |
| `Right Nothing` | Đầu vào hợp lệ, tra cứu thành công nhưng **không thấy hồ sơ** |
| `Left inputError` | Đầu vào không hợp lệ; **không chạy bước tra cứu** |

`queryUser` ở đây hoàn toàn **thuần** vì dùng `Map` đã được cung cấp làm tham số; nó không tự truy cập database. Chính việc phân tách này làm mã dễ kiểm thử, dễ suy luận và ít nhầm lẫn giữa **quy tắc đầu vào** với **sự cố hạ tầng**.

### 5.1. Vì sao không ép `Nothing` thành `Left` ngay?

Ta **có thể** chuyển `Nothing` thành lỗi nghiệp vụ nếu hợp đồng yêu cầu một hồ sơ bắt buộc phải tồn tại:

~~~haskell
data DomainError = UserNotFound Integer
  deriving (Eq, Show)

requireUser :: Map Integer User -> Integer
            -> Either DomainError User
requireUser users identifier =
  case Map.lookup identifier users of
    Just user -> Right user
    Nothing   -> Left (UserNotFound identifier)
~~~

Việc chuyển đổi này là **quyết định ở tầng nghiệp vụ**, không phải một luật rằng mọi `Nothing` đều là `Left`. Cùng một `Map.lookup` có thể phục vụ giao diện tìm kiếm (vắng mặt là bình thường) hoặc lệnh bắt buộc hồ sơ có sẵn (vắng mặt là lỗi nghiệp vụ).

## 6. Lỗi thực thi: ranh giới giữa giá trị lỗi và ngoại lệ

Những hoạt động như **đọc tệp, gọi HTTP, truy vấn database, gửi thông điệp** có thể thất bại dù dữ liệu đầu vào hoàn toàn hợp lệ.

Ví dụ:

- Đọc tệp có thể gặp lỗi quyền truy cập hoặc thiết bị lưu trữ.
- Gọi API có thể timeout, bị giới hạn tốc độ hoặc mất kết nối.
- Database có thể không sẵn sàng, trả lỗi giao thức hoặc gặp xung đột giao dịch.
- Trong mã còn có thể xuất hiện **bug** như truy cập sai chỉ số, giả định bất biến sai hoặc đệ quy không kết thúc.

Không nên tự động xếp **mọi ngoại lệ** vào một nhánh nghiệp vụ "không tìm thấy". Thất bại thực thi có nhiều dạng:

| Loại thất bại | Có thường được dự kiến? | Hướng xử lý |
| --- | --- | --- |
| **Lỗi hạ tầng có thể hồi phục** | Có: mất kết nối tạm thời, timeout theo hợp đồng | Chuyển thành lỗi có kiểu ở biên, retry/hủy/ghi log theo chính sách |
| **Lỗi nghiệp vụ** | Có: hạn mức không đủ, đơn hàng đã đóng | Trả lỗi miền rõ ràng; không retry máy móc |
| **Lỗi lập trình / bất biến bị vi phạm** | Không nên là kết quả bình thường | Giữ tín hiệu lỗi, quan sát, sửa code; không che bằng `None` |
| **Hủy tác vụ** | Có trong nhiều hệ bất đồng bộ | Lan truyền hoặc biểu diễn trạng thái hủy riêng, không giả thành không tìm thấy |

**Nguyên tắc:** chỉ chuyển những thất bại mà tầng hiện tại *hiểu và biết cách xử lý* thành các nhánh lỗi cụ thể; để các lỗi ngoài dự kiến đi tới ranh giới giám sát thích hợp. Tránh `catch` toàn bộ lỗi rồi trả `Nothing` hoặc chuỗi `"Không có dữ liệu"`.

### 6.1. Haskell: bắt đúng lớp lỗi I/O

Ví dụ sau đọc **toàn bộ bytes của một tệp** và đưa `IOException` thành giá trị `Either`:

~~~haskell
import Control.Exception (IOException, try)
import qualified Data.ByteString as BS

loadFile :: FilePath -> IO (Either IOException BS.ByteString)
loadFile path =
  try (BS.readFile path)
~~~

Đây là một **hành động `IO`**. Khi thực hiện, nó có thể trả `Right bytes` hoặc `Left ioException`. Chú ý:

- `IO (Either IOException ByteString)` **không giống** `Either IOException ByteString`: phải chạy hành động I/O mới biết kết quả.
- `try` ở ví dụ bắt **`IOException`**, không giả định mọi lỗi đều là lỗi đọc tệp.
- Ở tầng API, nên **chuyển ngoại lệ hạ tầng thành kiểu lỗi phù hợp** để không làm lộ đường dẫn nội bộ, thông tin cấu hình hoặc stack trace cho người dùng.
- Các loại lỗi ngoài phạm vi dự kiến vẫn cần cơ chế giám sát, xử lý an toàn và có thể yêu cầu dừng thao tác.

`BS.readFile` ở đây là đọc ByteString nghiêm ngặt; cách bắt lỗi của các tác vụ I/O lười hoặc stream có thể phụ thuộc **thời điểm dữ liệu thực sự được đọc**. Vì thế không chỉ quan tâm *có `try` hay không* mà còn quan tâm **ngoại lệ phát sinh trong phạm vi thực thi nào**.

## 7. TypeScript: mô hình hóa ba trường hợp bằng kiểu tường minh

Trong TypeScript, có thể xây một kiểu `Result` và `Option` tối giản bằng **discriminated unions**:

~~~typescript
type Option<T> =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "some"; value: T }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

const none = <T>(): Option<T> => ({ kind: "none" });
const some = <T>(value: T): Option<T> => ({ kind: "some", value });

const ok = <T, E = never>(value: T): Result<T, E> =>
  ({ ok: true, value });

const err = <E, T = never>(error: E): Result<T, E> =>
  ({ ok: false, error });

type User = Readonly<{ id: number; name: string }>;

type InputIssue =
  | Readonly<{ kind: "missing-id" }>
  | Readonly<{ kind: "invalid-id"; raw: string }>;

type StorageIssue =
  | Readonly<{ kind: "storage-unavailable" }>;

type QueryIssue = InputIssue | StorageIssue;
~~~

Giờ có thể định nghĩa một hàm kiểm tra đầu vào **thuần**:

~~~typescript
function parseUserId(raw: string): Result<number, InputIssue> {
  const text = raw.trim();
  if (text === "") {
    return err({ kind: "missing-id" });
  }

  // Quy ước nghiệp vụ: chỉ nhận chữ số thập phân dương,
  // không chấp nhận số 0 hoặc số có số 0 ở đầu.
  if (!/^[1-9][0-9]*$/.test(text)) {
    return err({ kind: "invalid-id", raw });
  }

  const value = Number(text);
  if (!Number.isSafeInteger(value)) {
    return err({ kind: "invalid-id", raw });
  }

  return ok(value);
}
~~~

Quy tắc **có cho phép `001`, dấu `+`, khoảng trắng hay số nguyên rất lớn không** phải được quyết định bởi hợp đồng nghiệp vụ. Đây là một chính sách mẫu, không phải quy luật chung cho mọi mã định danh.

### 7.1. Ranh giới repository: thành công nhưng có thể thiếu dữ liệu

~~~typescript
interface UserRepository {
  findById(id: number): Promise<Option<User>>;
}

class StorageUnavailable extends Error {
  constructor() {
    super("Storage unavailable");
    this.name = "StorageUnavailable";
  }
}

async function queryUser(
  rawId: string,
  repository: UserRepository
): Promise<Result<Option<User>, QueryIssue>> {
  const parsed = parseUserId(rawId);

  if (!parsed.ok) {
    return err(parsed.error);
  }

  try {
    const found = await repository.findById(parsed.value);
    return ok(found);
  } catch (error: unknown) {
    if (error instanceof StorageUnavailable) {
      return err({ kind: "storage-unavailable" });
    }

    // Không che lỗi lập trình/ngoại lệ ngoài phạm vi đã nhận diện.
    throw error;
  }
}
~~~

Ở hợp đồng này, repository nên trả **`none` chỉ khi truy vấn thực sự hoàn tất và không có hồ sơ**, chứ không dùng `none` khi database timeout. Với lỗi kết nối đã nhận diện, `queryUser` chuyển thành nhánh `storage-unavailable`. Lỗi khác vẫn có thể làm Promise bị **reject**, để tầng biên xử lý và ghi nhận; đây là hành vi **cố ý** thay vì ngụy trang mọi lỗi thành một kết quả thông thường.

Một repository minh họa:

~~~typescript
const fakeRepository: UserRepository = {
  async findById(id: number): Promise<Option<User>> {
    return id === 1
      ? some({ id: 1, name: "Lan" })
      : none<User>();
  }
};

async function demo(): Promise<void> {
  console.log(await queryUser("1", fakeRepository));
  // { ok: true, value: { kind: "some", value: { id: 1, name: "Lan" } } }

  console.log(await queryUser("2", fakeRepository));
  // { ok: true, value: { kind: "none" } }

  console.log(await queryUser("abc", fakeRepository));
  // { ok: false, error: { kind: "invalid-id", raw: "abc" } }
}

void demo();
~~~

Đây là **mô hình giảng dạy**. Trong ứng dụng thực tế còn cần ánh xạ lỗi từ driver, kết nối, timeout, giám sát và chính sách retry. Phần quan trọng là giữ **rõ nguồn gốc** của từng loại trạng thái.

## 8. Không phải `null`, `undefined`, `false`, `0` hay chuỗi rỗng đều là "không có"

Các ngôn ngữ đa phong cách thường sử dụng giá trị đặc biệt để biểu diễn vắng mặt. Nhưng một **giá trị falsy** không đồng nghĩa thiếu dữ liệu.

~~~typescript
const quantity = 0;
const enabled = false;
const note = "";

console.log(quantity ?? 10); // 0
console.log(enabled ?? true); // false
console.log(note ?? "N/A"); // ""

console.log(quantity || 10); // 10 -- sai nếu 0 là giá trị hợp lệ
console.log(enabled || true); // true -- sai nếu false là giá trị hợp lệ
~~~

`??` chỉ dùng giá trị thay thế khi toán hạng trái là **`null` hoặc `undefined`**. `||` lại dùng khi toán hạng trái **falsy**, nên có thể đánh mất `0`, `false` hoặc `""`.

### 8.1. Vắng mặt khác giá trị `null` được cung cấp tường minh

Trong một API JSON, hai payload sau có thể mang ý nghĩa khác nhau:

~~~json
{}
~~~

~~~json
{"middleName": null}
~~~

Payload đầu **không có trường** `middleName`; payload thứ hai có trường và giá trị của nó là `null`. Trong cập nhật từng phần (*PATCH*), ứng dụng có thể quy định "vắng trường = không thay đổi", còn `"middleName": null` là "xóa giá trị"; đây là **quy ước của API**, không tự động đúng với mọi giao diện.

JavaScript cũng khác biệt trong tuần tự hóa:

~~~typescript
JSON.stringify({ name: undefined }); // "{}"
JSON.stringify({ name: null });      // '{"name":null}'
~~~

Với `Map<K,V>`, `.get(key)` trả `undefined` khi khóa thiếu, nhưng nếu kiểu dữ liệu **cho phép lưu `undefined`** thì một giá trị `undefined` cũng có thể đã được lưu. Khi cần phân biệt, dùng `.has(key)` hoặc một kiểu `Option` rõ ràng.

## 9. Xử lý "không tìm thấy" như dữ liệu hay như lỗi miền?

Không có một quy tắc duy nhất áp dụng cho mọi chức năng. Hãy so sánh:

| Chức năng | "Không tìm thấy" thường có nghĩa | Cách biểu diễn có thể chọn |
| --- | --- | --- |
| Tìm kiếm sản phẩm theo từ khóa | Tìm thành công, không có kết quả phù hợp | `[]` hoặc `Option` tùy đầu ra |
| Tra cứu khóa trong cấu hình tùy chọn | Khóa không được khai báo | `Maybe Value`, kèm mặc định nếu hợp đồng cho phép |
| Lấy hồ sơ theo mã trong một API | Hồ sơ không tồn tại trong phạm vi truy cập | `Option<User>` nội bộ; có thể ánh xạ thành HTTP 404 |
| Tạo giao dịch cho tài khoản đích bắt buộc tồn tại | Không đạt điều kiện nghiệp vụ | `Either DomainError Receipt` với `AccountNotFound` |
| Chờ một sự kiện sẽ đến trong tương lai | Chưa thấy sự kiện trong thời gian đã xét | Trạng thái chờ/timeout, không khẳng định vắng mặt vĩnh viễn |

**Cùng một thực tế có thể được ánh xạ khác nhau ở các tầng**. Repository có thể trả `Option<User>`, tầng nghiệp vụ chuyển `None` thành `DomainError`, rồi tầng HTTP đổi thành mã trạng thái và thông điệp. Nên làm rõ vị trí chuyển đổi để tránh **mỗi tầng tự phỏng đoán nguyên nhân**.

Không được nhầm `NotFound` với `Forbidden`. Một số API **cố ý che giấu sự tồn tại** của tài nguyên khi người gọi không có quyền, nhằm tránh rò rỉ thông tin. Vì vậy, thông báo công khai và phân loại lỗi nội bộ có thể khác nhau theo chính sách bảo mật; không thể từ mỗi mã 404 suy ra chắc chắn database không có bản ghi.

## 10. Kiểm tra đầu vào: lỗi cú pháp, lỗi miền và lỗi dữ liệu

**Đầu vào không hợp lệ** có nhiều cấp độ:

1. **Không đúng hình dạng/cú pháp**: `"abc"` ở trường đòi số nguyên, JSON sai cấu trúc.
2. **Đúng cú pháp nhưng không đúng miền giá trị**: tuổi `-1`, số lượng `0` trong yêu cầu đặt ít nhất một sản phẩm.
3. **Không thỏa quy tắc nghiệp vụ**: mã ưu đãi hết hạn, đơn hàng đã đóng, tổng tiền vượt hạn mức.
4. **Không đáp ứng điều kiện hiện tại của hệ thống**: xung đột phiên bản cập nhật, giao dịch trùng khóa, quyền truy cập không đủ.

Các loại này **không nhất thiết cùng một lớp lỗi**. Chẳng hạn dữ liệu sai cú pháp có thể phát hiện bằng hàm thuần ở biên; hạn mức tài khoản phụ thuộc trạng thái hiện tại và thường được xác minh tại tầng nghiệp vụ/giao dịch.

### 10.1. Thiết kế kiểu lỗi có thể hành động được

~~~typescript
type ValidationIssue =
  | Readonly<{ kind: "required"; field: "email" | "age" }>
  | Readonly<{ kind: "format"; field: "email" }>
  | Readonly<{ kind: "range"; field: "age"; min: number; max: number }>;
~~~

Các nhánh giữ **mã lỗi ổn định** và dữ liệu có cấu trúc. Câu chữ hiển thị cho người dùng có thể được dịch/ngữ cảnh hóa sau đó, không nên dùng văn bản lỗi làm khóa điều khiển logic.

Một kiểm tra dữ liệu nên xác định được **tiêu chí hợp lệ** trước khi thực thi. Nếu một lỗi chỉ có thể biết sau khi gọi dịch vụ ngoài, cần xem xét nó là lỗi nghiệp vụ, lỗi phân quyền hay lỗi hạ tầng thay vì tự nhận là lỗi định dạng.

## 11. Fail-fast và tích lũy lỗi: `Monad` khác `Applicative` ở đâu?

Giả sử một biểu mẫu gồm email và tuổi, **hai trường có thể kiểm tra độc lập**. Muốn hiển thị tất cả vấn đề cùng lúc, ta cần phân biệt hai mục tiêu:

- **Fail-fast**: khi một bước thất bại, dừng và trả lỗi đó.
- **Error accumulation**: chạy các bước kiểm tra độc lập rồi **gộp các lỗi**, để người dùng sửa một lần.

Với `Either e` và `>>=` trong Haskell:

~~~haskell
checkA :: String -> Either String Int
checkA text =
  if null text then Left "A rong" else Right (length text)

checkB :: String -> Either String Int
checkB text =
  if null text then Left "B rong" else Right (length text)

checkTogether :: String -> String -> Either String (Int, Int)
checkTogether a b = do
  x <- checkA a
  y <- checkB b
  pure (x, y)
~~~

Nếu `checkA` trả `Left`, biểu thức `do` không tiếp tục kết hợp giá trị từ `checkB`. Điều này hợp lý khi **bước sau phụ thuộc bước trước** hoặc người gọi chỉ cần nguyên nhân thất bại đầu tiên.

Nếu muốn tích lũy **nhiều lỗi độc lập**, có thể dùng một kiểu `Validation` với Applicative, trong đó các lỗi có phép gộp rõ ràng, chẳng hạn danh sách không rỗng:

~~~text
validateEmail : Input -> Validation<[Issue], Email>
validateAge   : Input -> Validation<[Issue], Age>

createProfile <$> validateEmail input <*> validateAge input

Nếu cả hai sai:
Failure([emailIssue, ageIssue])
~~~

Đoạn trên là **mã giả mô tả kiểu**, không phải API dựng sẵn của mọi ngôn ngữ. Không thể trông chờ Monad `Either` chuẩn tự biến thành cơ chế tích lũy lỗi chỉ bằng thay `>>=` thành `<*>`. Cần một **kiểu hoặc instance với luật gộp lỗi được xác định**.

## 12. Khi các trạng thái nằm trong nhiều lớp ngữ cảnh

Để diễn tả đầy đủ bài toán tra cứu thật, một chữ ký kiểu có thể là:

~~~haskell
queryRemote :: String
            -> IO (Either QueryError (Maybe User))
~~~

Đọc từ trong ra ngoài:

1. **`Maybe User`**: truy vấn thành công nhưng có thể không có hồ sơ.
2. **`Either QueryError ...`**: yêu cầu có thể bị từ chối do đầu vào sai hoặc sự cố đã được chuyển thành lỗi có kiểu.
3. **`IO ...`**: để có kết quả, phải thực hiện hành động tương tác hệ thống.

Đây là **chữ ký khái niệm**; `QueryError` và `User` cần được định nghĩa trong dự án cụ thể. Nếu runtime xuất hiện ngoại lệ ngoài hợp đồng, thực thi `IO` vẫn có thể thất bại theo cơ chế ngoại lệ; sự hiện diện của `Either` **không tự bảo đảm mọi lỗi runtime đều đã được bắt**.

### 12.1. Tại sao thứ tự các lớp có ý nghĩa?

~~~text
IO (Either Error (Maybe A))
  -- Một hành động; khi hoàn thành có thể lỗi hoặc thành công và có/không A.

Maybe (Either Error A)
  -- Bản thân toàn bộ phép tính có thể thiếu; nếu có mới xem xét lỗi/thành công.

Either Error (Maybe A)
  -- Kết quả thuần của việc kiểm tra: lỗi hoặc có/không A.
~~~

Các kiểu này **không hoán đổi tùy ý**. Mỗi cách đặt lớp thể hiện những quyết định: lớp nào nắm quyền tạo kết quả, lớp nào biểu diễn thất bại và việc thiếu dữ liệu xuất hiện ở cấp nào.

Các công cụ như **`ExceptT`**, **`MaybeT`** trong Haskell có thể giảm việc tháo/lắp nhiều lớp ngữ cảnh, nhưng cần hiểu kiểu cơ sở trước. Dù dùng transformer, vẫn phải phân biệt **không tìm thấy**, **lỗi có kiểu** và **ngoại lệ runtime** theo hợp đồng.

### 12.2. `map` và `bind` giúp đi qua lớp ngữ cảnh nào?

~~~haskell
uppercaseMaybe :: Maybe String -> Maybe String
uppercaseMaybe = fmap (map toUpper)
  where
    toUpper c =
      if c >= 'a' && c <= 'z'
      then toEnum (fromEnum c - 32)
      else c
~~~

Ví dụ trên chỉ minh họa `fmap` biến đổi **giá trị đã có bên trong `Maybe`**. Phần đổi chữ in hoa đang giới hạn ở ký tự ASCII; trong ứng dụng thực tế cần thư viện xử lý Unicode phù hợp.

Khi một hàm biến đổi trả lại `Maybe` hoặc `Either`, dùng `>>=`/`flatMap` ở **lớp tương ứng** để không tạo lớp lồng nhau ngoài ý muốn. Nếu muốn thay đổi ý nghĩa từ vắng mặt thành lỗi, đó phải là **phép chuyển đổi có chủ đích**, không phải một hiệu ứng phụ của `map`.

## 13. HTTP: đừng đồng nhất mã trạng thái với kiểu lỗi nội bộ

Một API có thể ánh xạ kết quả tới HTTP, nhưng quy tắc cụ thể tùy **hợp đồng tài nguyên và phương thức**:

| Trạng thái nội bộ | Mã HTTP thường được cân nhắc | Lưu ý |
| --- | --- | --- |
| Dữ liệu yêu cầu sai cú pháp hoặc định dạng | `400 Bad Request` | Có thể dùng mã khác trong một hợp đồng cụ thể |
| Dữ liệu đúng cú pháp nhưng vi phạm quy tắc miền | `400` hoặc `422 Unprocessable Content` | Tùy định nghĩa và chuẩn áp dụng của API |
| Tài nguyên yêu cầu không tìm thấy trong phạm vi được công khai | `404 Not Found` | Không áp dụng máy móc cho mọi tìm kiếm rỗng |
| Xung đột trạng thái hiện tại | `409 Conflict` | Hữu ích với cập nhật phiên bản hoặc trạng thái bất tương thích |
| Hệ thống gặp lỗi máy chủ ngoài dự kiến | `500 Internal Server Error` | Không lộ stack trace hay dữ liệu nhạy cảm |
| Dịch vụ tạm thời không sẵn sàng | `503 Service Unavailable` | Có thể kèm hướng dẫn retry hợp lệ |

Một **tìm kiếm danh sách rỗng** thường vẫn trả `200` với dữ liệu `[]`; không bắt buộc biến thành `404`. Ngược lại, lấy một **tài nguyên định danh cụ thể** mà không có đối tượng thường cân nhắc `404`.

**Chú ý quyền riêng tư và phân quyền:** đôi khi hệ thống chủ động không tiết lộ tài nguyên có tồn tại hay không. Mã phản hồi công khai phải tuân theo chính sách bảo mật, không nhất thiết phản ánh nguyên trạng mọi phân loại nội bộ.

## 14. Retry, timeout và hủy: chỉ dành cho đúng loại thất bại

Nếu `parseUserId("abc")` trả lỗi đầu vào, gọi lại với **cùng chuỗi** sẽ không giúp gì. Trái lại, một lỗi mạng thoáng qua **có thể** hồi phục sau khi retry.

| Loại trạng thái | Retry tự động có hợp lý không? | Điều cần xét |
| --- | --- | --- |
| Không có kết quả tra cứu | Thường không, nếu dữ liệu ổn định | Có trường hợp dữ liệu được tạo sau và cần polling có hạn |
| Đầu vào sai định dạng | Không | Cần người gửi sửa dữ liệu |
| Vi phạm quy tắc nghiệp vụ | Không mặc định | Trạng thái miền có thể thay đổi, cần chính sách rõ |
| Lỗi kết nối tạm thời | Có thể | Giới hạn số lần, backoff, timeout, quan sát lỗi |
| Lỗi xác thực/quyền | Thường không nên retry vô hạn | Có thể cần gia hạn hoặc cấp lại thông tin xác thực |
| Lỗi lập trình | Không | Cần sửa hoặc rollback code |
| Tác vụ bị hủy | Không nên tự tạo lại nếu chưa có ý định | Phải tôn trọng tín hiệu hủy |

**Idempotency (tính lặp lại an toàn)** rất quan trọng khi retry thao tác có ghi dữ liệu. Nếu một yêu cầu thanh toán timeout sau khi máy chủ đã thực hiện thành công, retry không có cơ chế chống trùng có thể tạo **giao dịch thứ hai**. Vì vậy, không thể chọn retry chỉ dựa vào việc có exception.

Timeout cũng không chứng minh rằng thao tác phía bên kia **chưa xảy ra**. Nó chỉ cho biết người gọi **không nhận được kết quả xác nhận trong giới hạn thời gian**. Các hệ thống có giao dịch cần cách kiểm tra trạng thái và định danh yêu cầu để xử lý an toàn.

### 14.1. Đừng bắt lỗi quá rộng

~~~typescript
// Thiết kế nguy hiểm:
async function unsafeFind(id: number): Promise<User | null> {
  try {
    return await remoteLookup(id);
  } catch {
    return null; // Mất phân biệt: không tìm thấy hay hệ thống lỗi?
  }
}
~~~

`remoteLookup` ở đây chỉ là hàm giả định để minh họa sai lầm. Một lỗi hạ tầng hoặc bug bị đổi thành **không tìm thấy**, dễ làm ứng dụng đưa ra quyết định sai. Hãy bắt **những lớp lỗi có thể nhận diện**, ánh xạ sang kiểu lỗi cụ thể và để lỗi ngoài dự kiến được ghi nhận ở tầng phù hợp.

## 15. Cách thông báo lỗi mà không làm rò rỉ dữ liệu

Một lỗi tốt có thể có **ba lớp thông tin**:

1. **Mã lỗi ổn định cho phần mềm:** ví dụ `INVALID_ID`, `USER_NOT_FOUND`, `STORAGE_UNAVAILABLE`.
2. **Thông điệp an toàn cho người dùng:** "Mã phải là số nguyên dương", "Không tìm thấy hồ sơ", "Dịch vụ tạm thời không sẵn sàng".
3. **Thông tin chẩn đoán nội bộ:** mã yêu cầu, thời điểm, tên thao tác, loại ngoại lệ đã nhận diện, chỉ số độ trễ, dấu vết phù hợp chính sách.

Thông điệp cho người dùng **không nên** là stack trace, chuỗi kết nối database, đường dẫn tệp nội bộ hoặc dữ liệu cá nhân. Log nội bộ cũng cần hạn chế thông tin nhạy cảm, dùng mã truy vết phù hợp và chính sách lưu giữ.

Trường hợp không tìm thấy thường không cần mức log **ERROR** như sự cố hạ tầng; nếu mọi lần tra cứu trống đều được báo lỗi nghiêm trọng, giám sát dễ quá tải. Tương tự, lỗi đầu vào dự kiến cần được phân tích theo tần suất và nguyên nhân, không nhất thiết là bug ứng dụng.

## 16. Kiểm thử theo từng nhánh, không chỉ theo "đường thành công"

Với một hàm trả `Result<Option<User>, QueryIssue>`, kiểm thử nên bao phủ ít nhất:

| Tình huống | Đầu ra mong đợi | Điều bổ sung cần kiểm chứng |
| --- | --- | --- |
| Mã hợp lệ, có hồ sơ | `Ok(Some(user))` | Đúng ID và dữ liệu |
| Mã hợp lệ, không có hồ sơ | `Ok(None)` | Repository đã thực sự trả không tìm thấy |
| Mã rỗng hoặc chỉ khoảng trắng | `Err(MissingId)` | Không gọi repository |
| Mã sai định dạng/ngoài phạm vi | `Err(InvalidId)` | Không gọi repository |
| Kho dữ liệu tạm thời không sẵn sàng | `Err(StorageUnavailable)` | Không bị chuyển nhầm thành `None` |
| Repo ném ngoại lệ ngoài phạm vi | Rejection/lan truyền theo hợp đồng | Không che lỗi lập trình |

Với một repo giả có bộ đếm:

~~~typescript
let calls = 0;

const countingRepository: UserRepository = {
  async findById(id: number): Promise<Option<User>> {
    calls++;
    return none<User>();
  }
};

async function checkInvalidInput(): Promise<void> {
  const result = await queryUser("not-a-number", countingRepository);
  console.assert(!result.ok);
  console.assert(calls === 0);
}

void checkInvalidInput();
~~~

Kiểm thử này chứng minh một bất biến quan trọng: **dữ liệu không hợp lệ bị chặn trước khi gây tác dụng phụ truy cập kho**. Với môi trường thực tế, nên kiểm tra thêm timeout, hủy, chuyển lỗi hạ tầng, bảo mật thông điệp và các trường hợp dữ liệu cạnh tranh thay đổi.

### 16.1. Kiểm thử luật hợp thành

Nếu đã xây `Option`/`Result` có `map` và `flatMap`, cần kiểm tra cả ba luật Monad trong ngữ cảnh tương ứng:

~~~text
flatMap(pure(x), f) = f(x)
flatMap(value, pure) = value
flatMap(flatMap(value, f), g)
  = flatMap(value, x => flatMap(f(x), g))
~~~

Các phép bằng nhau nói về **kết quả có cùng ý nghĩa**, không phải cùng tham chiếu object. Hàm thuần và dữ liệu bất biến làm việc kiểm chứng dễ hơn. Tuy nhiên, tuân theo luật Monad **không tự xác định** lúc nào vắng mặt là nghiệp vụ bình thường hay lỗi; điều đó vẫn thuộc hợp đồng ứng dụng.

## 17. Những ngộ nhận cần tránh

| Ngộ nhận | Điều chính xác hơn |
| --- | --- |
| "`Nothing` có nghĩa là xảy ra lỗi." | `Nothing` chỉ biểu diễn **không có giá trị**; ý nghĩa nghiệp vụ phụ thuộc hợp đồng. |
| "Mọi đầu vào sai nên ném exception." | Lỗi đầu vào được dự kiến thường thích hợp với `Result/Either` có kiểu để người gọi xử lý. |
| "Mọi exception đều là lỗi nhập liệu." | Ngoại lệ có thể do I/O, bug hoặc điều kiện vận hành; phải phân loại đúng. |
| "Không thấy dữ liệu thì database có vấn đề." | Truy vấn hoàn tất nhưng không có bản ghi là kết quả bình thường của nhiều phép tìm kiếm. |
| "Nếu không có hồ sơ thì luôn trả HTTP 404." | Kết quả tìm kiếm rỗng có thể là HTTP 200; mã phụ thuộc hợp đồng API. |
| "Dùng `null` cho mọi thất bại là đủ." | Sẽ làm mất nguyên nhân và dẫn đến retry, hiển thị và giám sát sai. |
| "`0`, `false`, `\"\"` đều là không có dữ liệu." | Chúng có thể là giá trị hợp lệ và không nên bị kiểm tra bằng `||` như vắng mặt. |
| "Một `catch` bao mọi thứ khiến chương trình an toàn." | Có thể che bug, làm sai ngữ nghĩa hoặc nuốt tín hiệu hủy. |
| "Timeout nghĩa là tác vụ chắc chắn chưa chạy." | Timeout chỉ nói rằng chưa có xác nhận trong thời hạn; thao tác có thể đã hoàn tất ở nơi khác. |
| "`Either` tự gom lỗi của mọi trường." | Monad `Either` chuẩn fail-fast; muốn tích lũy lỗi độc lập cần cấu trúc riêng. |
| "`IO (Either E A)` bảo đảm không bao giờ có ngoại lệ." | `Either` chỉ biểu diễn những lỗi được xử lý theo hợp đồng; runtime vẫn có thất bại khác. |

## 18. Bài tập có hướng giải

### Bài 1 — Phân loại ba tình huống

Một chức năng kiểm tra mã vé:

1. Người dùng nhập `"hello"` trong trường số nguyên.
2. Mã `"123"` hợp lệ, truy vấn thành công nhưng không có vé tương ứng.
3. Mã `"123"` hợp lệ, kết nối tới kho vé bị timeout.

**Lời giải:** (1) **đầu vào không hợp lệ**; (2) **không có kết quả**; (3) **lỗi thực thi/hạ tầng**. Ba tình huống cần kết quả hoặc mã lỗi khác nhau để đưa ra hành động tiếp theo chính xác.

### Bài 2 — Đọc kiểu lồng nhau

Giải thích:

~~~haskell
Either InputError (Maybe User)
~~~

**Lời giải:** `Left err` nghĩa là kiểm tra đầu vào thất bại; `Right Nothing` nghĩa là đầu vào hợp lệ và tra cứu không thấy hồ sơ; `Right (Just user)` nghĩa là tìm thấy. **Không có lớp `IO`** ở chữ ký này, nên chính kiểu này không yêu cầu thực thi I/O để nhận giá trị; nếu dùng database thật, cần biểu diễn hiệu ứng bổ sung.

### Bài 3 — Khi nào `None` phải chuyển thành lỗi?

Một hàm `findCoupon(code)` trả `Option<Coupon>`. Chức năng xem danh sách coupon tùy chọn và chức năng áp dụng coupon bắt buộc tồn tại có cần diễn giải `None` giống nhau không?

**Gợi ý lời giải:** không. Với danh sách tùy chọn, `None` có thể được hiểu là không có đề xuất. Với lệnh áp dụng một mã bắt buộc, tầng nghiệp vụ có thể chuyển `None` thành `CouponNotFound`, một lỗi miền có kiểu, để hiển thị thông báo và không tiến hành giảm giá.

### Bài 4 — Sửa lỗi `||`

~~~typescript
function defaultQuantity(value: number | null): number {
  return value || 1;
}
~~~

**Lời giải:** nếu `0` hợp lệ thì `||` đổi nó thành `1`. Để mặc định chỉ khi thiếu:

~~~typescript
function defaultQuantity(value: number | null): number {
  return value ?? 1;
}
~~~

Nếu quy tắc nghiệp vụ **cấm số lượng 0**, cần **kiểm tra và trả lỗi đầu vào**, không lặng lẽ thay `0` thành giá trị mặc định.

### Bài 5 — Không nuốt lỗi cơ sở dữ liệu

Một repository trả `null` khi **không tìm thấy**, nhưng cũng trả `null` trong mọi `catch` khi mất kết nối. Hãy đề xuất kiểu trả về tốt hơn.

**Lời giải:** có thể chọn `Promise<Result<Option<User>, RepositoryError>>`. `Ok(None)` cho truy vấn thành công mà không có hồ sơ; `Err(RepositoryError)` cho lỗi đã được nhận diện. Các bug ngoài phạm vi nên được báo hoặc lan truyền tới lớp giám sát, không giả thành `None`.

### Bài 6 — Kiểm tra độc lập và phụ thuộc

Biểu mẫu có trường email và tuổi. Hai trường độc lập, hệ thống muốn hiển thị mọi lỗi cùng lúc. Bước sau phải gọi kho dữ liệu để kiểm tra email đã được sử dụng chưa.

**Gợi ý lời giải:** kiểm tra định dạng email và khoảng tuổi bằng **Validation Applicative** để tích lũy lỗi. Khi cả hai hợp lệ, mới chạy thao tác I/O để kiểm tra trùng email. Lỗi kết nối phải tách khỏi lỗi định dạng; việc trùng email có thể là **xung đột nghiệp vụ**. Nếu email đã tồn tại, cần chọn cách hiển thị theo chính sách bảo mật và chống liệt kê tài khoản.

### Bài 7 — Timeout của thao tác thanh toán

Khách hàng gửi yêu cầu thanh toán, kết nối timeout trước khi có phản hồi. Có nên trả `"thanh toán thất bại, chưa trừ tiền"` và tự gửi lại yêu cầu ngay không?

**Lời giải:** không đủ dữ kiện để khẳng định **chưa trừ tiền**. Cần cơ chế xác nhận trạng thái, khóa chống trùng/idempotency key và chính sách retry có giới hạn phù hợp với hệ thống thanh toán. Timeout là **thiếu xác nhận trong thời hạn**, không phải bằng chứng giao dịch chưa chạy.

## 19. Checklist thiết kế hàm xử lý lỗi

Trước khi chọn `Maybe`, `Either`, `Result` hay exception, hãy tự hỏi:

1. **Đây là dữ liệu không tồn tại, dữ liệu đầu vào sai hay thao tác thực thi thất bại?**
2. **Nếu không tìm thấy, đó là kết quả bình thường hay vi phạm điều kiện nghiệp vụ?**
3. **Có cần giữ lý do lỗi để người dùng sửa hoặc hệ thống retry không?**
4. **Hàm thuần có thể kiểm tra điều gì trước khi làm I/O?**
5. **Kiểu lỗi có nhánh rõ ràng và compiler hỗ trợ xử lý bao quát không?**
6. **Các trường kiểm tra độc lập cần gom lỗi hay fail-fast?**
7. **Nếu có nhiều lớp ngữ cảnh, thứ tự `IO`/`Result`/`Option` có phản ánh đúng ý nghĩa không?**
8. **Ngoại lệ nào được chuyển thành lỗi có kiểu, ngoại lệ nào cần lan truyền hoặc báo giám sát?**
9. **Có nguy cơ che dấu bug, nuốt hủy tác vụ hoặc retry thao tác ghi gây trùng không?**
10. **Thông điệp công khai và log nội bộ đã tránh rò rỉ dữ liệu nhạy cảm chưa?**
11. **Đã kiểm thử đầy đủ cả thành công, vắng mặt, đầu vào không hợp lệ và lỗi thực thi chưa?**

Tư duy cốt lõi của **Functional Programming** không phải "không bao giờ có lỗi", mà là **mô tả những khả năng được dự kiến bằng kiểu và phép biến đổi giá trị**, dùng `map`/`bind` để hợp thành các bước một cách nhất quán, và **cô lập hiệu ứng** tại những ranh giới rõ ràng. Khi phân biệt đúng **không có kết quả**, **đầu vào không hợp lệ** và **lỗi thực thi**, chương trình dễ suy luận hơn, kiểm thử chính xác hơn và đưa ra hành động phục hồi phù hợp thay vì đánh mất thông tin trong một giá trị `null` duy nhất.
