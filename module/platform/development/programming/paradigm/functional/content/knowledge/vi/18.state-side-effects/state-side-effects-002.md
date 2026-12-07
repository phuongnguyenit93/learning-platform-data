# Tách kết quả nghiệp vụ khỏi trạng thái cập nhật

Một lệnh rút tiền có thể tạo ra hai điều rất khác nhau: **biên nhận rút tiền** để trả cho khách hàng và **số dư mới** để sử dụng cho giao dịch kế tiếp. Nếu hàm chỉ trả về biên nhận nhưng âm thầm sửa biến số dư toàn cục, người đọc phải biết lịch sử các lời gọi mới dự đoán được kết quả. Nếu hàm chỉ trả về số dư mới, phần nghiệp vụ như mã xác nhận và số tiền thực rút có thể bị trộn vào mô hình lưu trữ. **Tách kết quả nghiệp vụ khỏi trạng thái cập nhật** giúp hai vai trò đó trở nên tường minh.

Trong **Functional Programming**, ta có thể biểu diễn một bước xử lý bằng một hàm thuần:

\[
\operatorname{step}: S \longrightarrow (A,S).
\]

Ở đây, \(S\) là **kiểu trạng thái**, \(A\) là **kiểu kết quả nghiệp vụ**. Hàm nhận **trạng thái trước**, trả về **một cặp gồm kết quả và trạng thái sau**; bản thân nó không cần sửa dữ liệu bên ngoài.

~~~text
                 step(command)
 Trạng thái S0 ------------------> (Kết quả A, Trạng thái S1)
       |                                             |
       |       không sửa S0                          |
       +------------------------------- S0 còn nguyên

Lớp ứng dụng:
  nhận command -> đọc S0 -> tính (A, S1) -> lưu S1 -> gửi A
~~~

Đây là bài học thuộc chương **Trạng thái và tác dụng phụ** trong module **FUNCTIONAL_PROGRAMMING**. Nội dung kết nối **pure function**, **dữ liệu bất biến**, **hàm bậc cao**, **hợp thành**, mô hình **State/Monad** và đánh đổi khi đưa cách tiếp cận này vào hệ thống thực tế.

Sau bài này, bạn có thể:

- Phân biệt rõ **kết quả trả cho nghiệp vụ**, **trạng thái để xử lý bước tiếp theo** và **tác dụng phụ làm thay đổi thế giới bên ngoài**.
- Viết và hợp thành các bước `S -> (A, S)` mà không sửa dữ liệu đầu vào.
- Giải thích cách `State` và `StateT` mô hình hóa luồng truyền trạng thái.
- Thiết kế xử lý lỗi mà không vô tình lưu trạng thái của thao tác thất bại.
- Nhận diện giới hạn của mô hình thuần trước vấn đề **I/O, giao dịch, đồng thời, retry** và **tính nhất quán**.

## 1. Ba khái niệm cần tách ngay từ đầu

Giả sử hệ thống quản lý giỏ hàng có lệnh **thêm hai sản phẩm**. Sau lệnh này có thể có:

1. **Kết quả nghiệp vụ (business result):** `AddedItem(productId, quantity)` hoặc số dòng đã thêm; đây là điều người gọi cần biết về thao tác.
2. **Trạng thái mới (new state):** giỏ hàng với số lượng mới, tổng tiền mới, phiên bản mới; đây là dữ liệu để xử lý các lệnh kế tiếp.
3. **Tác dụng phụ (side effect):** ghi giỏ hàng xuống database, phát sự kiện, gửi email hoặc cập nhật cache; đây là những thay đổi quan sát được bên ngoài phép tính.

Ba thứ này có thể liên quan nhưng **không đồng nhất**.

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Kết quả nghiệp vụ `A` | **Lệnh vừa làm gì?** | Biên nhận, mã đặt hàng, số tiền đã tính, thông báo xác nhận |
| Trạng thái tiếp theo `S'` | **Hệ thống sẽ tiếp tục từ trạng thái nào?** | Số dư mới, giỏ hàng mới, bộ đếm mới |
| Tác dụng phụ | **Có gì thay đổi trong thế giới bên ngoài?** | Ghi DB, gọi API, in log, gửi thông báo |

Một hàm có thể **tính ra trạng thái mới** nhưng không tự lưu nó. Đây là điểm rất quan trọng: **giá trị trạng thái trong bộ nhớ** không phải là việc commit một giao dịch vào kho dữ liệu.

## 2. Cách làm mệnh lệnh: trạng thái bị sửa ngầm

Ví dụ TypeScript sử dụng biến ngoài và sửa trực tiếp:

~~~typescript
let balanceCents = 10_000n;

function withdrawMutable(amountCents: bigint): string {
  if (amountCents <= 0n) return "Số tiền không hợp lệ";
  if (amountCents > balanceCents) return "Không đủ số dư";

  balanceCents -= amountCents;
  return "Đã rút tiền";
}

console.log(withdrawMutable(3_000n)); // "Đã rút tiền"
console.log(balanceCents);            // 7000n
~~~

Hàm `withdrawMutable` phụ thuộc biến toàn cục và thay đổi nó. Với cùng `amountCents`, kết quả có thể khác do lời gọi trước đã làm thay đổi số dư. Một phép kiểm thử phải thiết lập lại biến ngoài hoặc điều khiển chính xác thứ tự lời gọi.

Vấn đề không phải **mọi phép gán đều xấu**. Việc dùng biến cục bộ trong một hàm không tự động khiến hàm có hiệu ứng bên ngoài. Vấn đề là **trạng thái thay đổi nhưng không được thể hiện trong giao diện hàm**, làm việc suy luận về các chuỗi thao tác khó khăn hơn.

Đặc biệt, khi trạng thái chia sẻ cho nhiều yêu cầu, các phép sửa ngầm làm tăng rủi ro **race condition**, mất cập nhật và khó tái hiện lỗi. Chuyển sang mô hình giá trị bất biến có thể giúp kiểm tra logic nghiệp vụ, nhưng **không tự giải quyết tính đồng thời của kho dữ liệu**; phần này sẽ được phân biệt ở cuối bài.

## 3. Mô hình thuần: trạng thái vào, cặp kết quả và trạng thái ra

Hãy đổi thiết kế thành một hàm nhận số dư hiện tại và số tiền cần rút:

~~~typescript
type Withdrawal = Readonly<{
  amountCents: bigint;
  remainingCents: bigint;
}>;

type WithdrawalStep = Readonly<{
  result: Withdrawal;
  nextBalanceCents: bigint;
}>;

function withdraw(
  currentBalanceCents: bigint,
  amountCents: bigint
): WithdrawalStep {
  const nextBalanceCents = currentBalanceCents - amountCents;

  return {
    result: {
      amountCents,
      remainingCents: nextBalanceCents
    },
    nextBalanceCents
  };
}

const before = 10_000n;
const step = withdraw(before, 3_000n);

console.log(step.result);
// { amountCents: 3000n, remainingCents: 7000n }

console.log(step.nextBalanceCents); // 7000n
console.log(before);                // 10000n, không bị thay đổi
~~~

Đoạn này **chỉ minh họa cơ chế tách kết quả và trạng thái**. Nó chưa kiểm tra số tiền rút dương hoặc khả năng đủ số dư, vì vậy chưa phải một hàm rút tiền nghiệp vụ hoàn chỉnh. Kiểm tra đầu vào và lỗi sẽ được bổ sung ở phần sau.

Hàm mới có các đặc điểm quan trọng:

- Cùng **trạng thái và lệnh đầu vào** thì trả về cùng kết quả.
- Không sửa trạng thái đầu vào; biến `before` vẫn bằng `10000n`.
- Người gọi có thể dùng `step.result` để hiển thị và `step.nextBalanceCents` làm trạng thái cho bước kế tiếp.
- Quyết định **có lưu trạng thái mới hay không** thuộc trách nhiệm khác; gọi hàm chưa có nghĩa dữ liệu đã được ghi.

Về mặt toán học, khi lệnh `C` cũng là đầu vào, cách viết đầy đủ là:

\[
\operatorname{transition}: (S,C)\rightarrow (A,S).
\]

Nếu cần biểu diễn khả năng thất bại:

\[
\operatorname{transition}: (S,C)\rightarrow
\operatorname{Either}(E,(A,S)).
\]

**Chỉ khi thành công** mới có cặp kết quả/trạng thái mới được đề xuất; nhánh lỗi giữ thông tin nguyên nhân thất bại.

## 4. Sản phẩm của hai kiểu: vì sao dùng cặp `(A, S)`?

Trong lý thuyết kiểu, cặp `(A, S)` là một **product type**: một giá trị chứa **cả `A` và `S`**. Nó khác **sum type** như `Either E A`, vốn biểu diễn **một trong các khả năng**.

| Kiểu | Ý nghĩa |
| --- | --- |
| `(A, S)` | Đồng thời có kết quả `A` và trạng thái mới `S` |
| `Either E (A, S)` | Hoặc lỗi `E`, hoặc cả kết quả `A` và trạng thái mới `S` |
| `(Either E A, S)` | Luôn có trạng thái mới `S`, đồng thời kết quả có thể thành công hoặc lỗi |

Hai kiểu cuối **không có cùng chính sách khi thất bại**. Với `Either E (A, S)`, nếu trả `Left`, người gọi không nhận được `S'` từ hàm đó. Với `(Either E A, S)`, người gọi **vẫn nhận một trạng thái** trong nhánh lỗi. Đây là một lựa chọn ngữ nghĩa, không chỉ là sở thích đặt dấu ngoặc.

Ví dụ:

~~~text
Either Error (Receipt, Account)
  Left error                   -- không có Account mới được trả
  Right (receipt, nextAccount) -- có đủ hai giá trị

(Either Error Receipt, Account)
  (Left error, nextAccount)    -- dù lỗi vẫn có Account mới
~~~

Khi thiết kế nghiệp vụ, hãy quyết định rõ: **thao tác lỗi có được phép thay đổi trạng thái nội bộ không?** Ví dụ, một lệnh sai có thể tăng bộ đếm các lần đăng nhập thất bại, nhưng một lần rút tiền bị từ chối **không được tự động trừ tiền**. Sự khác nhau này nên được thể hiện bằng kiểu hoặc bằng chính sách chuyển trạng thái được ghi rõ.

## 5. Ví dụ hoàn chỉnh: rút tiền có kiểm tra nghiệp vụ

Ta mở rộng ví dụ thành một hàm thuần có hai nhánh thành công/thất bại:

~~~typescript
type Account = Readonly<{
  id: string;
  balanceCents: bigint;
  version: number;
}>;

type Receipt = Readonly<{
  accountId: string;
  withdrawnCents: bigint;
  remainingCents: bigint;
}>;

type WithdrawalError =
  | Readonly<{ kind: "invalid-amount" }>
  | Readonly<{
      kind: "insufficient-funds";
      availableCents: bigint;
    }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type TransitionSuccess = Readonly<{
  result: Receipt;
  nextState: Account;
}>;

function withdrawAccount(
  account: Account,
  amountCents: bigint
): Result<TransitionSuccess, WithdrawalError> {
  if (amountCents <= 0n) {
    return { ok: false, error: { kind: "invalid-amount" } };
  }

  if (account.balanceCents < amountCents) {
    return {
      ok: false,
      error: {
        kind: "insufficient-funds",
        availableCents: account.balanceCents
      }
    };
  }

  const remainingCents = account.balanceCents - amountCents;

  const nextState: Account = {
    ...account,
    balanceCents: remainingCents,
    version: account.version + 1
  };

  const result: Receipt = {
    accountId: account.id,
    withdrawnCents: amountCents,
    remainingCents
  };

  return { ok: true, value: { result, nextState } };
}
~~~

Sử dụng:

~~~typescript
const original: Account = {
  id: "wallet-1",
  balanceCents: 10_000n,
  version: 3
};

const accepted = withdrawAccount(original, 3_000n);
// {
//   ok: true,
//   value: {
//     result: {
//       accountId: "wallet-1",
//       withdrawnCents: 3000n,
//       remainingCents: 7000n
//     },
//     nextState: {
//       id: "wallet-1",
//       balanceCents: 7000n,
//       version: 4
//     }
//   }
// }

const declined = withdrawAccount(original, 12_000n);
// {
//   ok: false,
//   error: {
//     kind: "insufficient-funds",
//     availableCents: 10000n
//   }
// }

console.log(original.balanceCents); // 10000n
console.log(original.version);      // 3
~~~

**Điểm then chốt:** `result` là **sự xác nhận nghiệp vụ mà người gọi có thể sử dụng**, còn `nextState` là **giá trị trạng thái đề xuất cho lần xử lý tiếp theo**. Hàm này chưa khẳng định việc rút tiền đã được **commit trong database**; nó mới **tính một chuyển trạng thái hợp lệ từ snapshot đầu vào**.

Trong thực tế, một hệ thống thanh toán cần các quy tắc mạnh hơn, chẳng hạn chống giao dịch trùng, sổ cái bất biến, kiểm tra quyền truy cập và nguyên tử giao dịch. Ví dụ này chủ yếu minh họa mô hình giá trị; **không nên dùng trực tiếp làm hệ thống thanh toán thật**.

### 5.1. Vì sao kết quả và trạng thái có thể chứa một số trường trùng nhau?

`remainingCents` có trong cả `Receipt` và `Account` nhưng **không đồng nghĩa** hai object nên gộp thành một:

- Biên nhận là một **bản ghi nghiệp vụ**, có thể được hiển thị hoặc lưu làm chứng cứ.
- Account là **trạng thái vận hành**, có thể có nhiều trường nội bộ không nên lộ cho người gọi.
- Sau một giao dịch khác, số dư hiện tại có thể thay đổi; biên nhận cũ vẫn mô tả **số dư ngay sau giao dịch cũ**.

Việc tách hai kiểu cho phép thay đổi cách lưu trạng thái mà không buộc API trả cho người dùng phụ thuộc hoàn toàn vào mô hình lưu trữ.

## 6. Hợp thành hai bước chuyển trạng thái

Khi có nhiều lệnh, **trạng thái mới của bước trước** trở thành **trạng thái vào của bước sau**:

~~~text
S0 --step1--> (A1, S1)
                 |
                 +---- S1 --step2--> (A2, S2)

Kết quả cuối: (A2, S2)
Kết quả A1 có thể được giữ riêng nếu nghiệp vụ cần cả lịch sử.
~~~

Ví dụ nhỏ, không có lỗi, để nhìn rõ quy tắc:

~~~typescript
type Step<S, A> = (state: S) => Readonly<{
  value: A;
  nextState: S;
}>;

const increase: Step<number, number> = (state) => ({
  value: state + 1,   // kết quả nghiệp vụ của bước này
  nextState: state + 1
});

const double: Step<number, string> = (state) => ({
  value: `Đã nhân đôi ${state}`,
  nextState: state * 2
});

function chainSteps<S, A, B>(
  first: Step<S, A>,
  next: (value: A) => Step<S, B>
): Step<S, B> {
  return (state0) => {
    const step1 = first(state0);
    return next(step1.value)(step1.nextState);
  };
}

const workflow = chainSteps(increase, (_number) => double);
console.log(workflow(3));
// { value: "Đã nhân đôi 4", nextState: 8 }
~~~

Hàm `chainSteps` thực hiện đúng nguyên tắc:

1. Chạy `first` trên `S0`, nhận `(A1, S1)`.
2. Dùng kết quả `A1` để chọn bước tiếp theo nếu cần.
3. Chạy bước tiếp theo trên **S1**, không phải S0.
4. Trả `(A2, S2)` mà không cần biến trạng thái toàn cục.

Ở ví dụ, callback không dùng `_number` vì bước hai cố định. Nhưng callback có thể phụ thuộc vào giá trị nghiệp vụ của bước một, khiến mô hình này là **một dạng `bind` cho phép tính truyền trạng thái**.

### 6.1. Nếu muốn giữ cả hai kết quả nghiệp vụ

Không phải mọi chuỗi `bind` đều phải bỏ kết quả trước. Ta có thể **gói kết quả trước vào kết quả cuối**:

~~~typescript
function bothSteps<S, A, B>(
  first: Step<S, A>,
  second: Step<S, B>
): Step<S, readonly [A, B]> {
  return (initial) => {
    const a = first(initial);
    const b = second(a.nextState);
    return {
      value: [a.value, b.value] as const,
      nextState: b.nextState
    };
  };
}

console.log(bothSteps(increase, double)(3));
// { value: [4, "Đã nhân đôi 4"], nextState: 8 }
~~~

**Giữ kết quả nào là quyết định của phần nghiệp vụ**, còn đường truyền trạng thái giữa các bước là quy luật của phép hợp thành.

## 7. Mô hình State trong Haskell

Trong FP, có một cách viết rất quen thuộc:

\[
\operatorname{State}\;s\;a \approx s\rightarrow(a,s).
\]

Đây là mô hình của một phép tính có trạng thái: khi cung cấp trạng thái ban đầu `s`, nó trả **giá trị nghiệp vụ kiểu `a`** và **trạng thái cuối kiểu `s`**.

Có thể mô tả một kiểu dữ liệu tối giản:

~~~haskell
newtype SimpleState s a =
  SimpleState { runSimpleState :: s -> (a, s) }
~~~

Trong mã ứng dụng Haskell, thường dùng `State` từ thư viện `mtl` hoặc `transformers`. Ví dụ với `Control.Monad.State.Strict`:

~~~haskell
import Control.Monad.State.Strict (State, get, put, runState)

incrementAndReturnOld :: State Int Int
incrementAndReturnOld = do
  old <- get
  put (old + 1)
  pure old

example :: (Int, Int)
example = runState incrementAndReturnOld 10
-- (10,11)
~~~

Trong `example`:

- `10` là **trạng thái ban đầu**.
- Giá trị trả về `10` là **kết quả nghiệp vụ**: số đếm *trước khi* tăng.
- Trạng thái cuối `11` là **số đếm sau khi tăng**.

Nếu đổi bài toán sang trả về số mới:

~~~haskell
incrementAndReturnNew :: State Int Int
incrementAndReturnNew = do
  old <- get
  let next = old + 1
  put next
  pure next

runState incrementAndReturnNew 10
-- (11,11)
~~~

Cả hai phép tính đều thay đổi **trạng thái được truyền trong mô hình State**, nhưng chọn **kết quả nghiệp vụ khác nhau**. Không có gì bắt buộc giá trị `a` phải bằng `s`.

### 7.1. `get`, `put` và `modify` có ý nghĩa gì?

Trong `State`:

~~~haskell
get    :: State s s
put    :: s -> State s ()
modify :: (s -> s) -> State s ()
~~~

`get` mô tả phép tính trả ra trạng thái hiện hành; `put` mô tả phép tính **thay trạng thái được truyền trong computation** bằng một trạng thái mới; `modify` biến đổi trạng thái theo một hàm. `State` **không tự sửa biến toàn cục hoặc database** chỉ vì phương thức tên là `put`.

~~~haskell
import Control.Monad.State.Strict
  (State, get, modify, runState)

takeTicket :: State Int String
takeTicket = do
  current <- get
  modify (+1)
  pure ("TICKET-" ++ show current)

runState takeTicket 100
-- ("TICKET-100",101)
~~~

Ví dụ vé minh họa sự tách biệt: **mã vé** là kết quả nghiệp vụ, còn **bộ đếm tiếp theo** là trạng thái được truyền. Nếu cần cấp mã vé duy nhất trong hệ thống phân tán thật, phải có cơ chế **cấp phát nguyên tử và bền vững** ở biên; chỉ `runState` trong bộ nhớ không bảo đảm tính duy nhất giữa các tiến trình.

## 8. `State` là một Monad: `bind` truyền trạng thái đúng thứ tự

`State s` có thể trở thành một Monad bởi nó biết nối hai phép tính `s -> (a,s)` mà bước sau cần giá trị từ bước trước.

Quy tắc khái niệm:

~~~text
runState (pure x) s0
    = (x, s0)

runState (m >>= f) s0:
    (a, s1) = runState m s0
    (b, s2) = runState (f a) s1
    kết quả  = (b, s2)
~~~

Sơ đồ này cho thấy `pure` **không thay đổi trạng thái**; `>>=` đưa **`s1` từ bước trước** vào bước sau. Đây là sự khác biệt so với việc người viết mã phải tự quản lý một biến trạng thái có thể sửa chung cho mọi hàm.

### 8.1. Hợp thành trong cú pháp `do`

~~~haskell
import Control.Monad.State.Strict
  (State, get, put, runState)

issueTwoTickets :: State Int (String, String)
issueTwoTickets = do
  firstNumber <- get
  put (firstNumber + 1)

  secondNumber <- get
  put (secondNumber + 1)

  pure (
    "TICKET-" ++ show firstNumber,
    "TICKET-" ++ show secondNumber
    )

runState issueTwoTickets 100
-- (("TICKET-100","TICKET-101"),102)
~~~

Biểu thức `do` chỉ là cách viết có cấu trúc để nối các bước Monad. Trong `State`, `get`/`put` mô tả **luồng trạng thái ảo**; biến `firstNumber`/`secondNumber` là các tên giá trị bất biến trong phạm vi tương ứng, không phải các ô nhớ được gán lại.

### 8.2. Luật Monad giúp suy luận về phép nối

Ba luật Monad:

~~~text
pure a >>= f         = f a
m >>= pure           = m
(m >>= f) >>= g      = m >>= (\x -> f x >>= g)
~~~

Với `State`, sự tương đương nghĩa là khi chạy với **cùng trạng thái đầu**, hai biểu thức cho **cùng kết quả và trạng thái cuối** theo ngữ nghĩa của phép tính. Luật kết hợp cho phép **đổi cách nhóm phép nối** mà không hoán đổi thứ tự các chuyển trạng thái.

Không nên nhầm với kết hợp của phép cộng số thực dấu phẩy động trong một reducer; đó là một luật đại số khác với những giả thiết riêng.

## 9. Vì sao đôi khi kết quả và trạng thái phải có kiểu khác nhau?

Một hệ thống tồn kho:

~~~text
Trạng thái S:
  { items: Map<ProductId, Quantity>, version: Number }

Kết quả nghiệp vụ A:
  { accepted: Bool, movedQuantity: Quantity, requestId: Id }
~~~

Một lệnh chuyển kho có thể **trả phiếu điều chuyển** cho người gọi nhưng vẫn cần lưu **toàn bộ bảng tồn kho mới**. Người dùng không cần biết mọi sản phẩm trong kho để xác nhận một lần chuyển; cũng không nên có thể tùy tiện đặt toàn bộ trạng thái từ dữ liệu trong phiếu.

Ví dụ khác:

| Bài toán | Kết quả `A` | Trạng thái `S'` |
| --- | --- | --- |
| Cấp số thứ tự | Số thứ tự vừa cấp | Số kế tiếp sẽ cấp |
| Đặt hàng | Biên nhận hoặc đơn hàng mới | Giỏ hàng và tồn kho sau giữ chỗ |
| Chơi trò chơi | Phần thưởng hoặc thông báo hành động | Bản đồ, điểm và lượt chơi mới |
| Phân tích cú pháp | Một nút AST vừa đọc | Vị trí con trỏ và thông tin phân tích mới |
| Chạy workflow | Quyết định điều hướng | Trạng thái tiến trình sau bước xử lý |
| Bộ sinh số giả ngẫu nhiên thuần | Giá trị ngẫu nhiên giả được sinh | Seed/trạng thái bộ sinh mới |

Ví dụ số giả ngẫu nhiên đặc biệt hữu ích để hiểu ý tưởng: một hàm **không cần gọi nguồn ngẫu nhiên toàn cục** mà nhận seed và trả `(sample, nextSeed)`. Khi biết seed và thuật toán, kết quả có thể **tái lập**. Nhưng seed trong ví dụ PRNG thông thường **không thay thế** nguồn ngẫu nhiên mật mã cần thiết cho khóa hoặc token bảo mật.

## 10. Sai lầm khi dùng object có thể thay đổi

Chỉ đổi chữ ký trả về thành `(A,S)` **không đủ** để có tính thuần nếu `S'` chính là object cũ đã bị sửa.

~~~typescript
type Counter = { count: number };

function wrongStep(state: Counter) {
  state.count += 1; // sửa trạng thái bên ngoài
  return {
    value: state.count,
    nextState: state
  };
}

const originalCounter = { count: 10 };
const output = wrongStep(originalCounter);
console.log(originalCounter.count); // 11: đầu vào đã bị sửa
console.log(output.nextState === originalCounter); // true
~~~

Sửa bằng cách **tạo giá trị mới**:

~~~typescript
type ImmutableCounter = Readonly<{ count: number }>;

function correctStep(state: ImmutableCounter) {
  const nextState: ImmutableCounter = {
    count: state.count + 1
  };

  return {
    value: nextState.count,
    nextState
  };
}

const beforeCounter: ImmutableCounter = { count: 10 };
const afterCounter = correctStep(beforeCounter);

console.log(beforeCounter.count);       // 10
console.log(afterCounter.nextState.count); // 11
~~~

`Readonly` giúp TypeScript phát hiện một số thao tác sửa trực tiếp tại **thời điểm kiểm tra kiểu**, nhưng **không tự bảo đảm bất biến sâu ở runtime**. Với object chứa mảng, `Map` hoặc object lồng nhau, cần cẩn thận việc chia sẻ tham chiếu:

~~~typescript
type Basket = Readonly<{
  items: readonly string[];
}>;

function addItem(basket: Basket, item: string): Basket {
  return {
    ...basket,
    items: [...basket.items, item]
  };
}
~~~

Hàm trả một mảng mới và giữ mảng gốc nguyên vẹn. Nếu mỗi trạng thái lớn được sao chép toàn bộ, chi phí có thể đáng kể; khi đó có thể cân nhắc **persistent data structures** hoặc cập nhật cấu trúc chia sẻ phần không đổi mà vẫn bảo toàn ngữ nghĩa bất biến.

## 11. Từ bước thuần đến lưu trữ: functional core, imperative shell

Mô hình chuyển trạng thái thuần không có nghĩa ứng dụng thực tế **không được phép ghi database**. Mục tiêu là **đặt phép ghi ở ranh giới rõ ràng**, sau khi logic nghiệp vụ đã được tính và kiểm tra.

Một luồng xử lý thường gặp:

~~~text
        API / Command Handler
                |
                v
       Đọc trạng thái từ DB
                |
                v
      Chạy hàm transition thuần
           /           \
         lỗi         thành công
          |             |
          v             v
   Trả lỗi có kiểu   (A, S')
                        |
                        v
                Kiểm tra phiên bản /
                lưu S' trong transaction
                     /       \
                  lỗi         thành công
                   |              |
                   v              v
           trả lỗi hệ thống     trả A
                              + phát event
                              theo chính sách
~~~

**Trước khi commit**, `A` thường chỉ là **kết quả được đề xuất**. Nếu lưu `S'` thất bại, không nên xác nhận giao dịch đã hoàn thành chỉ vì hàm transition thuần đã tính được một biên nhận.

### 11.1. Phân tách lớp nghiệp vụ và lớp I/O

Giả sử có repository với hợp đồng:

~~~typescript
interface AccountRepository {
  load(id: string): Promise<Account | null>;

  saveIfVersionMatches(
    expectedVersion: number,
    nextState: Account
  ): Promise<boolean>;
}
~~~

`load` và `saveIfVersionMatches` là **tác vụ có hiệu ứng**. Ta có thể viết handler:

~~~typescript
type WithdrawOutcome =
  | Readonly<{ ok: true; receipt: Receipt }>
  | Readonly<{ ok: false; reason: string }>;

async function executeWithdrawal(
  repository: AccountRepository,
  accountId: string,
  amountCents: bigint
): Promise<WithdrawOutcome> {
  const before = await repository.load(accountId);
  if (before === null) {
    return { ok: false, reason: "account-not-found" };
  }

  const decision = withdrawAccount(before, amountCents);
  if (!decision.ok) {
    return { ok: false, reason: decision.error.kind };
  }

  const saved = await repository.saveIfVersionMatches(
    before.version,
    decision.value.nextState
  );
  if (!saved) {
    return { ok: false, reason: "version-conflict" };
  }

  return { ok: true, receipt: decision.value.result };
}
~~~

Ví dụ chỉ mô tả **nguyên tắc tách lớp**:

- `withdrawAccount` là **functional core**: cùng đầu vào cho cùng quyết định.
- `executeWithdrawal` là **imperative shell**: đọc/lưu dữ liệu, quyết định khi nào trả kết quả cho bên ngoài.
- `saveIfVersionMatches` phải được triển khai sao cho **kiểm tra phiên bản và cập nhật nguyên tử** tại nơi lưu trữ; một lời gọi có tên phù hợp nhưng làm hai thao tác tách rời vẫn có thể bị race.
- Các ngoại lệ từ `load`/`saveIfVersionMatches` chưa được bắt trong ví dụ; ứng dụng thật cần chính sách lỗi hạ tầng, retry, timeout và giám sát.

**Không được coi mã này là một triển khai giao dịch tài chính đầy đủ.** Trong thiết kế thật phải xử lý idempotency, tính nguyên tử giữa nhiều bản ghi, xác nhận kết quả khi timeout và phân quyền.

## 12. Trạng thái bất biến không thay thế giao dịch nguyên tử

Hai yêu cầu đồng thời có thể đọc cùng một trạng thái:

~~~text
DB: balance = 100, version = 7

Request A: load -> S0 (100, v7)
Request B: load -> S0 (100, v7)

A: withdraw 70 -> đề xuất S_A = (30, v8)
B: withdraw 70 -> đề xuất S_B = (30, v8)

Nếu cả hai đều ghi đè mà không kiểm soát:
  A có thể báo thành công và B cũng báo thành công
  trong khi DB chỉ có một lần trừ số dư
~~~

Hai hàm chuyển trạng thái có thể đều **thuần** và **không sửa object dùng chung**, nhưng hệ thống vẫn sai vì **hai người gọi dùng snapshot cũ**. Giải pháp có thể bao gồm:

- **Optimistic concurrency control**: chỉ lưu nếu `version` vẫn khớp; nếu không, xử lý xung đột hoặc đọc lại rồi xét nghiệp vụ một lần nữa.
- **Transaction/lock** phù hợp để kiểm tra và cập nhật trên một phạm vi nguyên tử.
- **Idempotency key** để xử lý lệnh lặp khi mất phản hồi.
- **Event log/ledger** hoặc cơ chế kế toán chuyên dụng khi yêu cầu tính đúng đắn cao.

Việc **tái chạy** transition thuần trên snapshot mới là một lợi thế: logic có thể gọi lại với đầu vào mới mà không phát sinh I/O trong chính hàm đó. Tuy nhiên, một lệnh rút tiền có thể không còn hợp lệ trên trạng thái mới; **không được mặc định retry sẽ luôn thành công**.

### 12.1. Commit và phát sự kiện cũng là hai việc khác nhau

Nếu lưu `S'` thành công nhưng phát sự kiện thất bại, người tiêu thụ khác có thể không nhận được thông tin cập nhật. Ngược lại, nếu phát sự kiện trước rồi lưu thất bại, hệ thống có thể thông báo một thay đổi chưa từng được commit.

Một thiết kế thường được cân nhắc là **transactional outbox**: ghi trạng thái mới và một bản ghi sự kiện cần phát **trong cùng transaction**, rồi một tiến trình riêng phát sự kiện sau. Kỹ thuật này không tự cho exactly-once end-to-end; người nhận vẫn nên xử lý trùng lặp theo cơ chế phù hợp.

Kết quả nghiệp vụ `A` và sự kiện miền không nhất thiết giống nhau. `A` trả lời yêu cầu hiện tại; **domain event** ghi lại một sự thật nghiệp vụ đã được xác nhận theo quy tắc hệ thống, chẳng hạn `FundsWithdrawn`.

## 13. Khi thất bại: có trả trạng thái mới hay không?

Đây là một quyết định khó hơn so với việc dùng `Result` thay `throw`. Xét hai kiểu đầu ra:

~~~text
Kiểu 1:  S -> Either Error (A, S)
Kiểu 2:  S -> (Either Error A, S)
~~~

**Kiểu 1** phù hợp khi thao tác thất bại **không cung cấp trạng thái mới để commit**. Ví dụ lệnh rút tiền thiếu số dư: người gọi nhận `InsufficientFunds`, không nhận một `Account` đã bị trừ.

**Kiểu 2** có thể phù hợp khi lỗi nghiệp vụ vẫn **phải cập nhật một trạng thái được cho phép**, như tăng bộ đếm số lần xác thực thất bại. Ví dụ:

~~~typescript
type LoginState = Readonly<{
  failedAttempts: number;
}>;

type LoginResult =
  | Readonly<{ ok: true; message: string }>
  | Readonly<{ ok: false; error: "wrong-password" }>;

function recordAttempt(
  state: LoginState,
  passwordMatches: boolean
): Readonly<{ result: LoginResult; nextState: LoginState }> {
  if (passwordMatches) {
    return {
      result: { ok: true, message: "Đăng nhập hợp lệ" },
      nextState: { failedAttempts: 0 }
    };
  }

  return {
    result: { ok: false, error: "wrong-password" },
    nextState: { failedAttempts: state.failedAttempts + 1 }
  };
}
~~~

Ngay cả khi kết quả nghiệp vụ là **thất bại**, trạng thái bộ đếm vẫn thay đổi theo **quy tắc nghiệp vụ**. Vì thế, không thể nói mọi lỗi đều cần rollback mọi trạng thái; phải phân biệt **trạng thái nào được phép thay đổi trên đường thất bại**.

### 13.1. Ảnh hưởng của thứ tự kết hợp hiệu ứng trong StateT/ExceptT

Trong Haskell, các dạng biến đổi Monad có thể biểu diễn hai hợp đồng này:

~~~text
StateT s (Either e) a
  khi chạy với s
  -> Either e (a, s)

ExceptT e (State s) a
  khi chạy với s
  -> (Either e a, s)
~~~

Đây là **chữ ký khái niệm sau khi chạy các lớp wrapper**. Dạng thứ nhất không trả trạng thái mới trên nhánh `Left`; dạng thứ hai vẫn có một trạng thái sau khi tính, kể cả khi kết quả là `Left`.

**Chú ý:** lựa chọn thứ tự transformer chỉ quyết định **ngữ nghĩa kết quả trạng thái của phép tính được mô hình hóa**. Nó **không tự tạo rollback database**, không hoàn tác email đã gửi hoặc lời gọi HTTP đã thực hiện. Hành động I/O cần ranh giới transaction hoặc cơ chế bù trừ riêng.

## 14. Kết quả nghiệp vụ và sự kiện: khi nào dùng event sourcing?

Một số hệ thống chọn lưu **chuỗi sự kiện nghiệp vụ** thay vì chỉ lưu snapshot trạng thái cuối. Khi đó có thể mô hình hóa:

\[
\operatorname{decide}: (S,C)\rightarrow \operatorname{Either}(E,(A,[Event])),
\]

và:

\[
\operatorname{evolve}: (S,Event)\rightarrow S.
\]

Trong thiết kế này:

- `decide` kiểm tra lệnh theo trạng thái hiện hành, cho biết **kết quả nghiệp vụ và các sự kiện đề xuất**.
- `evolve` biến trạng thái bằng cách **áp dụng một sự kiện**.
- Hạ tầng chịu trách nhiệm **ghi sự kiện nguyên tử**, kiểm soát phiên bản, xử lý lặp và dựng lại trạng thái khi cần.

Ví dụ:

~~~text
S0: tồn kho 10
Command: giữ 3 sản phẩm

decide(S0, Reserve(3))
  -> (ReservationAccepted, [StockReserved(3)])

evolve(S0, StockReserved(3))
  -> S1: tồn kho khả dụng 7
~~~

Với event sourcing, giá trị `A` và sự kiện có thể có ý nghĩa khác nhau: `A` phục vụ phản hồi cho lệnh; event phục vụ lưu lịch sử sự thật đã chấp nhận và dựng trạng thái. **Không phải mọi ứng dụng cần event sourcing**; sử dụng trạng thái bất biến và hàm transition thuần đã hữu ích ngay cả khi lưu snapshot thông thường.

Một lưu ý quan trọng: **sự kiện đề xuất chưa phải sự kiện đã được commit**. Chỉ khi kho sự kiện chấp nhận việc ghi theo các điều kiện nhất quán thì ứng dụng mới được xác nhận các sự kiện đó là đã xảy ra.

## 15. Kiểm thử hàm chuyển trạng thái

Thiết kế tường minh `(A, S')` giúp kiểm thử **cả kết quả lẫn trạng thái**, không cần giả lập database khi kiểm tra logic nghiệp vụ.

Ví dụ TypeScript:

~~~typescript
import assert from "node:assert/strict";

const account: Account = {
  id: "wallet-1",
  balanceCents: 10_000n,
  version: 3
};

const accepted = withdrawAccount(account, 3_000n);
assert.equal(accepted.ok, true);

if (accepted.ok) {
  assert.deepEqual(accepted.value.result, {
    accountId: "wallet-1",
    withdrawnCents: 3_000n,
    remainingCents: 7_000n
  });

  assert.deepEqual(accepted.value.nextState, {
    id: "wallet-1",
    balanceCents: 7_000n,
    version: 4
  });
}

assert.deepEqual(account, {
  id: "wallet-1",
  balanceCents: 10_000n,
  version: 3
});

const rejected = withdrawAccount(account, 12_000n);
assert.deepEqual(rejected, {
  ok: false,
  error: {
    kind: "insufficient-funds",
    availableCents: 10_000n
  }
});
~~~

### 15.1. Bất biến đáng kiểm tra

Với lệnh rút tiền thành công và số tiền hợp lệ:

1. **Không sửa trạng thái ban đầu**: `account` không thay đổi.
2. **Bảo toàn quan hệ tiền**: số dư trước bằng số tiền rút cộng số dư sau.
3. **Không âm**: `nextBalanceCents >= 0n`.
4. **Biên nhận khớp trạng thái mới**: `receipt.remainingCents === nextState.balanceCents`.
5. **Phiên bản được cập nhật theo chính sách**: `nextState.version === previous.version + 1`.
6. **Trường hợp thất bại** không trả `nextState` để commit.

Lưu ý, các bất biến này chỉ đúng trong **miền dữ liệu hợp lệ** do hợp đồng định nghĩa, chẳng hạn số dư đầu không âm và phiên bản nằm trong phạm vi an toàn. Dùng `bigint` giúp tính số nguyên chính xác nhưng không tự xác nhận rằng dữ liệu snapshot ban đầu luôn hợp lệ.

### 15.2. Kiểm thử riêng lớp I/O

Handler `executeWithdrawal` cần kiểm thử **khác** với hàm thuần:

- Repository không tìm thấy tài khoản.
- `saveIfVersionMatches` trả `false` do tranh chấp phiên bản.
- Lỗi kết nối hoặc timeout từ database.
- Không trả thành công nếu lưu trạng thái chưa hoàn tất.
- Không phát sự kiện trùng hoặc xác nhận sai khi retry.

Việc tách hai lớp giúp kiểm thử logic nghiệp vụ **nhanh, quyết định, không phụ thuộc môi trường**, còn phần I/O được kiểm thử bằng giả lập repository hoặc môi trường tích hợp.

## 16. Hiệu năng, tính lười và quản lý trạng thái lớn

Trạng thái bất biến không đồng nghĩa mọi lần cập nhật đều phải sao chép toàn bộ cây dữ liệu. Với cấu trúc dữ liệu có thể chia sẻ phần không đổi, nhiều phiên bản trạng thái có thể dùng chung các nhánh an toàn.

Tuy nhiên, giữ lịch sử dài có chi phí:

~~~text
S0 -> S1 -> S2 -> S3 -> ... -> Sn
~~~

Nếu lưu **mọi** `Si`, bộ nhớ có thể tăng theo số phiên bản và kích thước phần thay đổi; nếu chỉ giữ `Sn`, ta thường cần ít bộ nhớ hơn. Khả năng chia sẻ cấu trúc không tự bảo đảm chi phí hằng số, đặc biệt khi các object con vẫn có thể sửa.

**Lazy evaluation** có thể trì hoãn việc tạo hoặc đánh giá trạng thái cho đến khi consumer cần. Trong Haskell, một chuỗi cập nhật lười có thể tích tụ biểu thức chưa đánh giá (**thunks**), nên các phiên bản strict của `State` hoặc cấu trúc dữ liệu nghiêm ngặt có thể phù hợp cho trạng thái lớn. Nhưng strictness không thay thế thiết kế giới hạn bộ nhớ.

Nếu chạy một pipeline `State` qua hàng triệu sự kiện:

- Kiểm tra trạng thái có tăng kích thước ở từng bước không.
- Chỉ giữ lịch sử trung gian khi cần quan sát, kiểm toán hoặc khôi phục.
- Đo chi phí cấp phát, sao chép và garbage collection.
- Đặt giới hạn cho vòng lặp, luồng sự kiện và bộ đệm I/O.

Tính thuần giúp tách việc tối ưu hóa **cách biểu diễn trạng thái** khỏi logic nghiệp vụ, nhưng không làm mọi thuật toán trở nên nhanh.

## 17. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| “Trả `(A,S)` nghĩa là đã cập nhật database.” | Chỉ có **giá trị trạng thái mới**; commit là tác dụng phụ riêng. |
| “Kết quả nghiệp vụ chính là trạng thái mới.” | `A` và `S` có vai trò khác nhau, dù có thể chứa trường trùng nhau. |
| “Dùng `Readonly` là bảo đảm không có mutation.” | TypeScript `Readonly` là kiểm tra kiểu và chủ yếu nông; cần tránh sửa tham chiếu lồng nhau ở runtime. |
| “Hàm thuần loại bỏ mọi vấn đề concurrency.” | Hai yêu cầu vẫn có thể tính từ snapshot cũ; lưu cần kiểm soát nguyên tử. |
| “`State` Monad chắc chắn có side effect.” | `State s a` có thể chỉ là hàm thuần `s -> (a,s)`. |
| “`put` trong State ghi vào bộ nhớ dùng chung.” | `put` đổi **trạng thái logic được truyền**, không tự ghi DB hoặc biến toàn cục. |
| “Nếu lệnh lỗi thì mọi trạng thái đều phải giữ nguyên.” | Có nghiệp vụ yêu cầu tăng bộ đếm lỗi, ghi dấu vết hoặc cập nhật trạng thái được cho phép. |
| “Có `Either` là tự động rollback mọi thay đổi đã thực hiện.” | `Either` chỉ biểu diễn giá trị; hiệu ứng ngoài cần transaction hoặc bù trừ. |
| “Kết quả transition thành công thì có thể báo khách hàng ngay.” | Với nghiệp vụ cần lưu bền vững, phải xác nhận commit thành công trước. |
| “Hàm `bind` cho phép đổi thứ tự các cập nhật.” | Luật kết hợp đổi cách nhóm, **không hoán đổi thứ tự** các bước có phụ thuộc. |
| “Event sourcing chỉ là lưu mọi snapshot trạng thái.” | Event sourcing lưu các sự kiện nghiệp vụ được chấp nhận; snapshot chỉ là một kỹ thuật hỗ trợ. |
| “Bất biến luôn khiến hiệu năng kém.” | Chi phí phụ thuộc cấu trúc dữ liệu, chia sẻ bộ nhớ và cách tiêu thụ. |

## 18. Bài tập thực hành có lời giải

### Bài 1 — Phân biệt `A` và `S`

Một hệ thống cấp mã vé dùng bộ đếm ban đầu `200`. Khi cấp vé, nó trả chuỗi `"TICKET-200"` và bộ đếm tiếp theo `201`. Hãy xác định `A` và `S`.

**Lời giải:** `A` là chuỗi `"TICKET-200"` được cấp; `S` là số đếm, ban đầu `200`, sau bước là `201`. Một hàm thuần có thể có dạng `issueTicket(200) = ("TICKET-200",201)` mà không tự cập nhật cơ sở dữ liệu.

### Bài 2 — Kiểm tra hai bước hợp thành

Cho:

~~~text
step1(s) = (s + 1, s + 1)
step2(s) = ("double", s * 2)
~~~

Tính `step1` rồi `step2` với `s = 3`, trong đó bước hai dùng trạng thái mới từ bước một.

**Lời giải:** `step1(3) = (4,4)`; tiếp theo `step2(4) = ("double",8)`. Nếu chỉ giữ kết quả cuối, nhận `("double",8)`; nếu giữ cả hai, nhận `((4,"double"),8)`. **Không được** chạy bước hai trên trạng thái gốc `3`.

### Bài 3 — Chọn kiểu lỗi

Một lệnh `reserveStock` nếu số lượng đặt lớn hơn tồn kho phải **không trả trạng thái giảm kho**. Nên dùng `Either Error (Receipt, Stock)` hay `(Either Error Receipt, Stock)`?

**Gợi ý:** `Either Error (Receipt, Stock)` diễn đạt rõ rằng **nhánh thất bại không có trạng thái mới để commit**. Nhưng nếu nghiệp vụ yêu cầu ghi bộ đếm số lần từ chối vào trạng thái, cần một mô hình khác hoặc tách chính sách trạng thái theo từng loại lỗi.

### Bài 4 — Phát hiện sửa trạng thái đầu vào

~~~typescript
function addItemWrong(
  state: { items: string[] },
  item: string
) {
  state.items.push(item);
  return { value: item, nextState: state };
}
~~~

Vì sao hàm không thuần theo mô hình trạng thái bất biến? Hãy sửa.

**Lời giải:** `push` thay đổi trực tiếp mảng được người gọi giữ. Bản sửa:

~~~typescript
function addItemCorrect(
  state: Readonly<{ items: readonly string[] }>,
  item: string
) {
  const nextState = {
    ...state,
    items: [...state.items, item]
  };
  return { value: item, nextState };
}
~~~

Mảng mới được tạo và đầu vào không bị sửa. Nếu phần tử `item` là một object có thể mutate, cần thêm chính sách bất biến cho chính object đó.

### Bài 5 — Cạnh tranh cập nhật

Số dư là `100`, hai yêu cầu cùng đọc `100` và cùng muốn rút `70`. Vì sao hai lần tính thuần đều có thể cho ra số dư `30`, nhưng hệ thống vẫn phải kiểm soát ở bước lưu?

**Lời giải:** cả hai hàm nhìn thấy **snapshot trước cùng phiên bản**. Nếu chúng đều báo thành công và ghi đè `30`, hệ thống thực tế đã xác nhận hai lần rút mà chỉ ghi nhận một lần trừ tiền. Cần kiểm soát phiên bản hoặc transaction nguyên tử để tối đa một thao tác dựa trên snapshot đó được commit; yêu cầu còn lại phải được xét lại từ trạng thái mới.

### Bài 6 — Dạng State trong Haskell

Cho:

~~~haskell
import Control.Monad.State.Strict (State, get, put, runState)

step :: State Int String
step = do
  old <- get
  put (old + 2)
  pure ("Before:" ++ show old)
~~~

Tính `runState step 10`.

**Đáp án:** `("Before:10",12)`. Chuỗi là kết quả nghiệp vụ; số `12` là trạng thái cuối. Mã không ghi ra tệp hay biến toàn cục.

### Bài 7 — Biên nhận trước hay sau khi commit?

Một hàm `decide` thuần trả `Right (receipt,nextState)`, nhưng database trả lỗi khi lưu `nextState`. Có nên phản hồi rằng giao dịch đã hoàn tất không?

**Lời giải:** **không**. Quyết định thuần chỉ chứng minh thao tác hợp lệ với snapshot đã xét. Cần xác nhận commit bền vững theo hợp đồng hệ thống trước khi gửi biên nhận thành công. Nếu lỗi ở giai đoạn chưa biết commit có xảy ra hay chưa (ví dụ timeout), phải dùng mã định danh thao tác và cơ chế xác nhận/idempotency phù hợp thay vì khẳng định thất bại hoặc thành công vô căn cứ.

## 19. Checklist áp dụng vào thiết kế phần mềm

Khi viết một bước xử lý có trạng thái theo phong cách Functional Programming, hãy tự trả lời:

1. **Trạng thái đầu vào `S` là gì?** Có bao gồm dữ liệu không liên quan hoặc các tham chiếu có thể sửa ngầm không?
2. **Kết quả nghiệp vụ `A` là gì?** Người gọi thực sự cần thông tin nào để xử lý hoặc hiển thị?
3. **Trạng thái mới `S'` là gì?** Nó cần giữ bất biến nào và cung cấp cho bước tiếp theo ra sao?
4. **Lỗi được biểu diễn thế nào?** Nhánh thất bại có được trả `S'` hay không?
5. **Có tác dụng phụ nào bị giấu trong transition?** Đọc đồng hồ, số ngẫu nhiên, database hay gửi sự kiện nên được đưa qua dữ liệu đầu vào hoặc qua lớp biên rõ ràng.
6. **Có mutation chia sẻ không?** Cả object gốc và object lồng nhau có giữ nguyên sau khi gọi hàm không?
7. **Chuỗi bước có truyền đúng trạng thái mới không?** Bước sau có chạy trên `S1` thay vì `S0`?
8. **Kết quả đã được commit chưa?** Có đang thông báo thành công trước khi lưu dữ liệu bền vững?
9. **Đồng thời và retry được kiểm soát ra sao?** Cơ chế optimistic locking, transaction và idempotency có đúng hợp đồng không?
10. **Kiểm thử đã bao phủ cả `A` lẫn `S'` chưa?** Đã kiểm tra tính bất biến, đường lỗi và xung đột khi lưu?

Tách **kết quả nghiệp vụ** khỏi **trạng thái cập nhật** không nhằm loại bỏ trạng thái khỏi phần mềm. Nó biến việc thay đổi trạng thái thành **một phép chuyển giá trị có thể đọc, kiểm thử và hợp thành**, còn các thao tác thực sự thay đổi thế giới được đặt tại ranh giới có trách nhiệm rõ ràng. Mô hình `S -> (A,S)` cùng với các biến thể xử lý lỗi, `State` Monad và dữ liệu bất biến giúp lý luận về nghiệp vụ; database transaction, giám sát và kiểm soát đồng thời mới giúp đưa những quyết định đó vào hệ thống thực tế một cách đáng tin cậy.
