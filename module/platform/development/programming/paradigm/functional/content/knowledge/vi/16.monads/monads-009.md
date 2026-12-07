# Ngữ cảnh State để chuyển trạng thái tường minh

Trong **lập trình hàm (Functional Programming)**, tư duy hàm thuần khiết và dữ liệu bất biến giúp suy luận về phép tính như một quan hệ rõ ràng giữa đầu vào và đầu ra. Nhưng nhiều bài toán cần một **trạng thái thay đổi theo thời gian**: cấp số thứ tự, ghi nhận lượt xử lý, tính số dư, duyệt cây với bộ đếm hoặc xây dựng một bộ phân tích cú pháp.

Nếu mọi hàm âm thầm đọc và sửa biến toàn cục, kết quả dễ phụ thuộc vào thứ tự gọi và khó kiểm thử. **State Monad** đưa sự thay đổi đó thành **dữ liệu tường minh**: mỗi phép tính nhận một trạng thái ban đầu, tạo một giá trị kết quả cùng trạng thái tiếp theo. Khi ghép nhiều phép tính, State truyền trạng thái mới từ bước trước sang bước sau mà không đòi hỏi người viết mã phải nối thủ công từng cặp giá trị.

Bài học thuộc chương **Monad**, tập trung vào **ngữ cảnh State** như một mô hình ngôn ngữ. Ta sẽ cài đặt phiên bản tối giản bằng TypeScript để quan sát được chữ ký kiểu, thao tác `map`/`flatMap`, các luật Monad, cách chuyển trạng thái bất biến và những đánh đổi khi áp dụng vào thiết kế phần mềm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **trạng thái ẩn có thể thay đổi** với **trạng thái được truyền và trả về tường minh**.
2. Đọc và giải thích kiểu `State<S, A>`, vai trò của `S` và `A`.
3. Cài đặt `of`, `map`, `flatMap`, `get`, `put`, `modify` và `gets` cho State.
4. Xây dựng chương trình nhiều bước, bảo đảm trạng thái mới của bước trước đi vào bước tiếp theo.
5. Phát biểu ba luật Monad và lý giải vì sao chúng đúng cho State thuần khiết.
6. Nhận diện trường hợp State không tự giải quyết lỗi, tác dụng phụ, rollback, song song hoặc hiệu năng.

## 1. Vấn đề: biến trạng thái ẩn làm khó suy luận

Xem một bộ đếm dùng biến toàn cục:

```ts
let nextNumber = 100;

function allocateHiddenId(): number {
  const current = nextNumber;
  nextNumber += 1;
  return current;
}

allocateHiddenId(); // 100
allocateHiddenId(); // 101
```

Hàm `allocateHiddenId()` không nhận tham số nhưng hai lần gọi lại có thể cho kết quả khác nhau. Để biết lần gọi tiếp theo trả gì, ta phải biết mọi thao tác trước đó đã tác động lên `nextNumber`.

Đây là ví dụ của **trạng thái ẩn có thể thay đổi** (*implicit mutable state*). Cách viết này không luôn sai, nhưng nó làm xuất hiện các vấn đề:

- Kết quả phụ thuộc vào **lịch sử thực thi**, không chỉ đối số được khai báo.
- Kiểm thử phải thiết lập lại môi trường và tránh các phép kiểm thử can thiệp lẫn nhau.
- Việc hoán đổi hoặc ghép các phép tính khó suy luận, nhất là khi có bất đồng bộ.
- Hàm có **tác dụng phụ**: nó thay đổi trạng thái ngoài phạm vi giá trị trả về.

Ta có thể viết lại một bước cấp ID như một phép chuyển **thuần khiết**:

```ts
type Transition<S, A> = Readonly<{
  value: A;
  nextState: S;
}>;

function allocateId(state: number): Transition<number, number> {
  return {
    value: state,
    nextState: state + 1
  };
}

const first = allocateId(100);
// { value: 100, nextState: 101 }

const second = allocateId(first.nextState);
// { value: 101, nextState: 102 }
```

Với cùng trạng thái đầu vào `100`, `allocateId(100)` luôn cho cùng kết quả, miễn là sử dụng số nguyên hợp lệ và hàm không có phụ thuộc ẩn. Trạng thái cũ không bị sửa; trạng thái mới được **trả về như dữ liệu**.

Nhược điểm của cách truyền thủ công là càng nhiều bước, ta càng phải liên tục lấy `nextState` và chuyển vào bước kế tiếp. **State** giúp diễn đạt quy tắc ghép đó một lần rồi tái sử dụng.

## 2. Mô hình `State<S, A>`

Một tính toán State được biểu diễn bằng hàm:

\[
\boxed{\mathrm{State}\ S\ A = S \rightarrow (A,S)}
\]

Trong đó:

- `S` là **kiểu trạng thái** xuyên suốt một chuỗi tính toán.
- `A` là **kiểu giá trị kết quả** mà tính toán tạo ra.
- Đầu vào của tính toán là một trạng thái `S`.
- Đầu ra gồm **giá trị `A`** và **trạng thái mới `S`**.

Ví dụ, `State<number, string>` nhận một con số làm trạng thái và trả về một chuỗi cùng con số trạng thái sau khi xử lý.

Trong TypeScript, ta có thể mô hình hóa bằng cặp tuple:

```ts
type State<S, A> = (state: S) => readonly [value: A, nextState: S];
```

Ở đây, **`State<S,A>` là chính một hàm**. Việc tạo một giá trị hàm kiểu State mới chỉ **mô tả tính toán**; khi gọi hàm đó với trạng thái ban đầu, tính toán mới chạy.

```ts
const nextId: State<number, string> = state =>
  ["ID-" + state, state + 1] as const;

const computation = nextId; // Chưa chạy nextId.
const [id, newCounter] = computation(10);
// id === "ID-10"
// newCounter === 11
```

Sơ đồ dữ liệu:

```text
          Chương trình State<S, A>
                  │
Trạng thái S₀ ────┤ chạy
                  ▼
         [Giá trị A₁, Trạng thái S₁]
                           │
                           ▼
                Bước State kế tiếp
                           │
                           ▼
         [Giá trị A₂, Trạng thái S₂]
```

**Điểm mấu chốt:** State không phải một đối tượng toàn cục tự đổi giá trị theo thời gian. Nó là **quy ước về kiểu hàm và cách ghép hàm**. Chúng ta chủ động cung cấp `S₀` và nhận lại `Sₙ`.

### 2.1. State khác với chỉ trả về trạng thái mới

Một hàm `S → S` có thể cập nhật trạng thái, nhưng không biểu diễn riêng kết quả hữu ích `A`. Một hàm `S → A` có thể đọc trạng thái để tính kết quả, nhưng không chuyển nó đi. State kết hợp cả hai:

| Kiểu | Có giá trị kết quả? | Có trạng thái tiếp theo? |
|---|---|---|
| `S → A` | Có | Không |
| `S → S` | Kết quả chính là trạng thái | Có |
| `S → (A,S)` | Có, tách riêng | Có |

Sự phân tách hai giá trị `A` và `S` cũng giúp tránh nhầm **điều mà chương trình đã tạo ra** với **dữ liệu cần để tiếp tục chạy chương trình**.

## 3. Ba thao tác nền tảng: `of`, `map` và `flatMap`

Để State trở thành một Monad theo nghĩa thông dụng, ta cần cách:

1. **Đưa một giá trị thuần vào ngữ cảnh State**.
2. **Biến đổi giá trị kết quả**, giữ nguyên trạng thái.
3. **Ghép bước tiếp theo dựa trên giá trị trước đó**, đồng thời truyền trạng thái mới.

### 3.1. `of`: trả giá trị mà không đổi trạng thái

`of`, còn gọi là `pure` hoặc `return` trong những cách trình bày khác, đưa một giá trị `A` vào State:

```ts
function of<S, A>(value: A): State<S, A> {
  return state => [value, state] as const;
}

const greeting = of<number, string>("Xin chào");
const output = greeting(42);

// output = ["Xin chào", 42]
```

Trạng thái đầu vào `42` được giữ nguyên. Chỉ giá trị `"Xin chào"` được đóng gói vào kiểu tính toán State.

### 3.2. `map`: chỉ biến đổi giá trị `A`

`mapState` nhận một State sinh giá trị `A` cùng hàm thuần `A → B`, tạo State sinh `B`. **Trạng thái tiếp theo của bước gốc không bị thay đổi bởi `map`**:

```ts
function mapState<S, A, B>(
  program: State<S, A>,
  transform: (value: A) => B
): State<S, B> {
  return initial => {
    const [value, next] = program(initial);
    return [transform(value), next] as const;
  };
}

const description = mapState(
  nextId,
  id => "Đã tạo " + id
);

const [message, counter] = description(10);
// message === "Đã tạo ID-10"
// counter === 11
```

`mapState` không can thiệp vào phần chuyển trạng thái của `nextId`. Nó chỉ đổi `"ID-10"` thành `"Đã tạo ID-10"`.

### 3.3. `flatMap`: nối các phép tính có trạng thái

Phép nối đặc trưng của Monad thường được gọi là `bind`, `chain` hoặc `flatMap`:

\[
\operatorname{flatMap}:
\operatorname{State}<S,A>
\times (A\rightarrow\operatorname{State}<S,B>)
\rightarrow \operatorname{State}<S,B>.
\]

`flatMap` có thể chọn **bước State kế tiếp dựa trên kết quả `A`** của bước trước. Nó bảo đảm trạng thái mới `S₁` chứ không phải trạng thái cũ `S₀` được truyền vào bước mới.

```ts
function flatMapState<S, A, B>(
  program: State<S, A>,
  nextProgram: (value: A) => State<S, B>
): State<S, B> {
  return initial => {
    const [value, nextState] = program(initial);
    return nextProgram(value)(nextState);
  };
}
```

Diễn giải từng dòng:

1. `program(initial)` trả về `[value, nextState]`.
2. `nextProgram(value)` chọn và tạo một phép tính State mới dựa trên `value`.
3. Gọi phép tính ấy bằng `nextState` để nhận kết quả cuối cùng.

**Không có bước nào đọc hoặc viết một biến toàn cục**. Phần “truyền trạng thái” được mã hóa trong chính `flatMapState`.

### 3.4. Cấp hai ID liên tiếp

Ghép `nextId` hai lần để có hai ID khác nhau:

```ts
const allocateTwo: State<number, readonly [string, string]> =
  flatMapState(
    nextId,
    firstId =>
      mapState(
        nextId,
        secondId => [firstId, secondId] as const
      )
  );

const [ids, finalCounter] = allocateTwo(10);

// ids = ["ID-10", "ID-11"]
// finalCounter === 12
```

Nếu thay `nextState` bằng `initial` trong hiện thực `flatMapState`, ID thứ hai cũng sẽ là `"ID-10"`. Đó là lỗi thường gặp khi tự truyền trạng thái và là lý do **ngữ nghĩa ghép State phải được định nghĩa nhất quán**.

| Bước | Trạng thái đi vào | Giá trị sinh ra | Trạng thái đi ra |
|---|---:|---|---:|
| `nextId` thứ nhất | `10` | `ID-10` | `11` |
| `nextId` thứ hai | `11` | `ID-11` | `12` |
| Kết quả chung | `10` | `[ID-10, ID-11]` | `12` |

## 4. Thao tác chuẩn với trạng thái: `get`, `put`, `modify`, `gets`

Nhờ `flatMapState`, ta có thể kết hợp những thao tác State nhỏ. Bốn thao tác sau xuất hiện rất thường xuyên trong thư viện lập trình hàm.

### 4.1. `get`: đọc trạng thái hiện tại

`getState` trả trạng thái hiện tại làm **giá trị kết quả** mà không thay đổi trạng thái:

```ts
function getState<S>(): State<S, S> {
  return state => [state, state] as const;
}

const inspect = getState<number>();
// inspect(5) = [5, 5]
```

### 4.2. `put`: thay toàn bộ trạng thái

`putState` đặt một trạng thái mới; giá trị trả về là `void` vì mục tiêu chính là cập nhật trạng thái:

```ts
function putState<S>(next: S): State<S, void> {
  return _current => [undefined, next] as const;
}

const overwrite = putState<number>(99);
// overwrite(5) = [undefined, 99]
```

Khác với gán `globalState = 99`, thao tác này **trả về trạng thái mới** khi được chạy; nó không sửa biến ngoài.

### 4.3. `modify`: chuyển đổi trạng thái theo một hàm

`modifyState` mô tả phép cập nhật `S → S` bằng hàm được cung cấp:

```ts
function modifyState<S>(
  update: (state: S) => S
): State<S, void> {
  return current => [undefined, update(current)] as const;
}

const increase = modifyState<number>(n => n + 1);
// increase(5) = [undefined, 6]
```

Hàm `update` nên là **thuần khiết**: tạo trạng thái mới thay vì sửa trạng thái đang nhận. Nếu `update` có tác dụng phụ, việc đưa nó vào State không tự động biến chương trình thành thuần khiết.

### 4.4. `gets`: chỉ đọc một phần có ý nghĩa

`getsState` lấy một thuộc tính hoặc đại lượng được suy ra từ trạng thái và **không thay đổi** trạng thái:

```ts
function getsState<S, A>(
  select: (state: S) => A
): State<S, A> {
  return mapState(getState<S>(), select);
}

type CounterState = Readonly<{
  nextId: number;
  issued: readonly string[];
}>;

const readNextId = getsState(
  (state: CounterState) => state.nextId
);

const [next, sameState] = readNextId({
  nextId: 100,
  issued: []
});
// next === 100
// sameState vẫn là { nextId: 100, issued: [] }.
```

Tóm tắt chữ ký:

| Thao tác | Chữ ký | Ý nghĩa |
|---|---|---|
| `get` | `State<S,S>` | Trả trạng thái dưới dạng giá trị |
| `put(s)` | `State<S,void>` | Thay trạng thái thành `s` |
| `modify(f)` | `State<S,void>` | Cập nhật bằng phép biến đổi `S → S` |
| `gets(f)` | `State<S,A>` | Đọc kết quả `A` được suy ra từ `S` |

## 5. Ví dụ nghiệp vụ: cấp mã và lưu lịch sử bất biến

Thay vì chỉ dùng một số đếm, ta mô hình hóa trạng thái của một bộ cấp mã:

```ts
type IssuerState = Readonly<{
  nextId: number;
  issuedIds: readonly string[];
}>;

const initialIssuer: IssuerState = {
  nextId: 100,
  issuedIds: []
};
```

Trạng thái có hai thông tin tách biệt:

- `nextId`: ID kế tiếp có thể cấp.
- `issuedIds`: các ID đã được cấp, theo thứ tự.

Một bước cấp mã nên thực hiện theo đúng trình tự: đọc `nextId` hiện tại, tạo chuỗi ID, sinh trạng thái mới có bộ đếm tăng lên và lưu ID vừa cấp.

```ts
function issueOne(): State<IssuerState, string> {
  return flatMapState(
    getsState((state: IssuerState) => state.nextId),
    number => {
      const issuedId = "ORD-" + number;

      return flatMapState(
        modifyState((state: IssuerState): IssuerState => ({
          ...state,
          nextId: state.nextId + 1,
          issuedIds: [...state.issuedIds, issuedId]
        })),
        () => of<IssuerState, string>(issuedId)
      );
    }
  );
}

const issueTwo = flatMapState(
  issueOne(),
  firstId =>
    mapState(
      issueOne(),
      secondId => [firstId, secondId] as const
    )
);

const [newIds, issuerAfter] = issueTwo(initialIssuer);

// newIds = ["ORD-100", "ORD-101"]
// issuerAfter = {
//   nextId: 102,
//   issuedIds: ["ORD-100", "ORD-101"]
// }
// initialIssuer không bị thay đổi.
```

Lưu ý: `issueOne()` **tạo ra phép tính State**. Lời gọi `issueTwo(initialIssuer)` mới **chạy chuỗi chuyển trạng thái**. Việc tạo phép tính không tự ghi lịch sử hay sinh ID bên ngoài.

### 5.1. Bất biến giúp kiểm tra tính đúng đắn

Với `IssuerState` khởi tạo bằng `nextId = 100` và lịch sử rỗng, sau `k` lần cấp ID thành công, ta mong đợi:

\[
\begin{aligned}
\text{nextId} &= 100 + k,\\
\text{issuedIds.length} &= k,\\
\text{issuedIds}[i] &= \text{ORD-}(100+i)
\quad\text{với }0\le i<k.
\end{aligned}
\]

Một bước `issueOne` bảo toàn các bất biến trên, miễn là bộ đếm còn trong miền **số nguyên an toàn** và không bị cập nhật từ đường khác phá vỡ quy tắc. Trạng thái ban đầu không bị sửa, còn mỗi bước trả ra một trạng thái mới.

Trong hệ thống thực, `issuedIds` có thể rất dài. Việc nối `[...state.issuedIds, issuedId]` sao chép lịch sử ở mỗi bước; nếu cấp `n` mã liên tiếp, tổng chi phí sao chép có thể tăng tới `O(n²)`. Khi yêu cầu hiệu năng cao, ta có thể lưu ít thông tin hơn, dùng cấu trúc dữ liệu bất biến có **structural sharing**, hoặc đặt phần dựng dữ liệu hiệu quả trong một ranh giới rõ ràng. State **không mặc định tối ưu việc lưu dữ liệu**.

### 5.2. Điểm chạy và lấy riêng giá trị/trạng thái

Sau khi mô tả chương trình, thường có hai nhu cầu khác nhau: chỉ lấy giá trị tính được hoặc chỉ lấy trạng thái cuối.

```ts
function evalState<S, A>(
  program: State<S, A>,
  initial: S
): A {
  return program(initial)[0];
}

function execState<S, A>(
  program: State<S, A>,
  initial: S
): S {
  return program(initial)[1];
}

const valueOnly = evalState(issueOne(), initialIssuer);
// "ORD-100"

const stateOnly = execState(issueOne(), initialIssuer);
// { nextId: 101, issuedIds: ["ORD-100"] }
```

Hai lời gọi trên là **hai lần chạy riêng biệt** với **cùng trạng thái ban đầu**. Chúng không nối tiếp nhau và không tạo ra một bộ đếm tiến lên tự động. Nếu cần chạy tiếp, phải lấy trạng thái đã trả về và truyền nó vào chương trình kế tiếp.

## 6. Ba luật Monad trên State

Việc có một hàm tên `flatMap` chưa đủ để một cấu trúc là Monad đúng luật. State tuân theo **ba luật Monad** khi `of` và `flatMap` có ngữ nghĩa chuẩn và các phép chuyển trạng thái được xét là những hàm thuần khiết.

Ta dùng:

- `of(a)`: đưa `a` vào State, không đổi trạng thái;
- `flatMap(m, f)`: chạy `m` rồi dùng giá trị của nó để chọn và chạy `f`;
- `m : State<S,A>`;
- `f : A → State<S,B>` và `g : B → State<S,C>`.

Hai State được coi là **tương đương** khi chạy với cùng một trạng thái hợp lệ thì cho cùng **giá trị kết quả và trạng thái cuối** theo quan hệ bằng nhau đã quy ước. Không cần hai giá trị hàm TypeScript có cùng tham chiếu.

### 6.1. Luật đơn vị trái (left identity)

\[
\operatorname{flatMap}(\operatorname{of}(a),f)
\;\equiv\; f(a).
\]

`of(a)` không đổi trạng thái; `flatMap` lấy lại đúng `a` để chọn `f(a)` và chạy nó với trạng thái ban đầu. Vì vậy thêm `of` trước một phép tính không làm đổi ý nghĩa phép tính.

### 6.2. Luật đơn vị phải (right identity)

\[
\operatorname{flatMap}(m,\operatorname{of})
\;\equiv\; m.
\]

Sau khi chạy `m` và nhận `[a,s_1]`, `of(a)` trả lại `[a,s_1]`. Không có bước cập nhật nào được thêm vào; giá trị và trạng thái cuối đều giống như chạy `m`.

### 6.3. Luật kết hợp (associativity)

\[
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
\;\equiv\;
\operatorname{flatMap}\left(
  m,\;
  a\mapsto\operatorname{flatMap}(f(a),g)
\right).
\]

Trong cả hai cách đặt ngoặc, chuỗi thực thi về mặt ngữ nghĩa là:

```text
m(s0)       -> [a, s1]
f(a)(s1)    -> [b, s2]
g(b)(s2)    -> [c, s3]

Kết quả cuối: [c, s3]
```

Luật kết hợp cho phép **đổi cách nhóm các phép nối State** nhưng vẫn bảo toàn thứ tự các bước. Nó **không** nói rằng có thể đảo `m`, `f` và `g`; đổi thứ tự có thể đổi cả giá trị lẫn trạng thái.

### 6.4. Điều gì xảy ra nếu quên truyền trạng thái mới?

Giả sử ta cài đặt sai:

```ts
function brokenFlatMap<S, A, B>(
  program: State<S, A>,
  nextProgram: (a: A) => State<S, B>
): State<S, B> {
  return initial => {
    const [value] = program(initial);
    return nextProgram(value)(initial); // SAI: dùng lại initial
  };
}
```

`brokenFlatMap` bỏ đi trạng thái của bước đầu. Hai phép cấp ID liên tiếp vì thế không tăng bộ đếm đúng cách. Cách viết này còn phá **luật đơn vị phải** nếu `m` có cập nhật trạng thái. Chẳng hạn, `brokenFlatMap(nextId, of)` sẽ trả ID được cấp nhưng trạng thái cũ, không tương đương với `nextId`.

Các luật Monad không chỉ là hình thức ký hiệu: chúng là **hợp đồng kiểm tra khả năng tái cấu trúc chương trình**.

## 7. State là tường minh, không đồng nghĩa với “tự động thuần khiết”

Kiểu `State<S,A>` chỉ nói **dữ liệu trạng thái đi qua hàm thế nào**. Nó không thể tự kiểm tra xem thân hàm có thay đổi đối tượng đầu vào, ghi log hay đọc biến ngoài hay không.

Ví dụ sau **không phải** chuyển trạng thái thuần khiết dù có đúng chữ ký State:

```ts
type MutableCounter = { count: number };

const badIncrement: State<MutableCounter, number> = state => {
  state.count += 1; // Sửa chính đối tượng được truyền vào.
  return [state.count, state] as const;
};

const originalCounter = { count: 0 };
const firstRun = badIncrement(originalCounter);
const secondRun = badIncrement(originalCounter);

// originalCounter.count === 2
// Hai lần chạy với cùng tham chiếu cho kết quả khác nhau.
```

Phiên bản ưu tiên dữ liệu bất biến:

```ts
type Counter = Readonly<{ count: number }>;

const goodIncrement: State<Counter, number> = state => {
  const next: Counter = { count: state.count + 1 };
  return [next.count, next] as const;
};

const original: Counter = { count: 0 };
const a = goodIncrement(original);
const b = goodIncrement(original);

// a và b cùng biểu diễn [1, { count: 1 }].
// original.count vẫn bằng 0.
```

`Readonly<T>` trong TypeScript hỗ trợ kiểm tra kiểu nhưng **không đóng băng đối tượng tại thời điểm chạy**. Với cấu trúc lồng nhau hoặc tham chiếu chia sẻ, muốn bảo đảm không thay đổi dữ liệu cũ cần có kỷ luật cập nhật bất biến và, khi phù hợp, công cụ bất biến ở runtime.

### 7.1. Tính toán State chạy lúc nào?

Khi tạo `issueOne()`, ta nhận một hàm đại diện cho phép tính. Chỉ khi gọi hàm bằng trạng thái ban đầu, ví dụ `issueOne()(initialIssuer)`, các bước mới được đánh giá. Điều này tương tự một cách **mô tả rồi chạy** phép tính, nhưng không nên đồng nhất State với **lazy evaluation mặc định** của một ngôn ngữ.

Đặc biệt, biểu thức tạo hàm, tham số được tính trước khi tạo State, và những tác dụng phụ nằm bên ngoài thân State vẫn có thể chạy sớm. Muốn kiểm soát thời điểm tương tác với cơ sở dữ liệu hoặc mạng, ta cần thiết kế ranh giới thực thi riêng.

### 7.2. State không tự đồng bộ các luồng tính toán

Hai lần chạy:

```ts
const program = issueOne();

const left = program(initialIssuer);
const right = program(initialIssuer);

// Cả left và right đều cấp "ORD-100" trong mô hình thuần.
```

Điều đó **không phải lỗi của State Monad**. Ta đã cung cấp cùng đầu vào cho hai phép tính độc lập, nên chúng có cùng kết quả. Nếu dùng State để mô phỏng cấp ID trong một dịch vụ có nhiều yêu cầu đồng thời, cần thêm cơ chế **phân phối và lưu trạng thái có kiểm soát** ở ranh giới hệ thống, chẳng hạn transaction hoặc thao tác nguyên tử. State không thay thế cơ sở dữ liệu, khóa đồng bộ hay tính nhất quán giữa tiến trình.

## 8. State kết hợp với lỗi: tránh nhầm kết quả thất bại và rollback

Một ứng dụng thường vừa thay đổi trạng thái vừa có thể thất bại. Ta có thể để giá trị `A` của State là kiểu `Result`:

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

type Wallet = Readonly<{
  balanceCents: number;
}>;

function debit(
  amountCents: number
): State<Wallet, Result<number, string>> {
  return current => {
    if (!Number.isSafeInteger(amountCents) || amountCents <= 0) {
      return [
        { ok: false, error: "Số tiền không hợp lệ" },
        current
      ] as const;
    }

    if (amountCents > current.balanceCents) {
      return [
        { ok: false, error: "Không đủ số dư" },
        current
      ] as const;
    }

    const nextBalance = current.balanceCents - amountCents;
    const next: Wallet = { balanceCents: nextBalance };

    return [
      { ok: true, value: nextBalance },
      next
    ] as const;
  };
}

const [outcome, after] = debit(300)({ balanceCents: 500 });

// outcome = { ok: true, value: 200 }
// after = { balanceCents: 200 }
```

Giả sử số dư đầu vào là số nguyên không âm, nằm trong giới hạn an toàn và được xác thực ở ranh giới hệ thống. Khi thất bại, **hàm `debit` này** chủ động trả lại trạng thái cũ; đó là **chính sách do ta cài đặt**, không phải khả năng tự động của mọi State.

### 8.1. `flatMapState` không tự hiểu `Result`

Nếu `State<Wallet, Result<A,E>>` là kiểu ta chọn, `flatMapState` chỉ biết nó nhận một giá trị `A` nào đó theo kiểu tổng quát. Nó không tự hiểu `{ ok: false }` nghĩa là phải ngừng chuỗi. Muốn dừng sớm, cần viết nhánh điều kiện:

```ts
function debitTwo(
  firstAmount: number,
  secondAmount: number
): State<Wallet, Result<number, string>> {
  return flatMapState(
    debit(firstAmount),
    firstResult => {
      if (!firstResult.ok) {
        return of<Wallet, Result<number, string>>(firstResult);
      }

      return debit(secondAmount);
    }
  );
}

const [result, finalWallet] = debitTwo(300, 400)({
  balanceCents: 500
});

// result = { ok: false, error: "Không đủ số dư" }
// finalWallet = { balanceCents: 200 }
```

Tại sao số dư cuối vẫn là `200`? Bước thứ nhất đã thành công và tạo trạng thái `200`. Bước thứ hai thất bại và **giữ nguyên trạng thái tại thời điểm bước hai bắt đầu**, tức `200`. Không có rollback của bước thứ nhất.

Nếu nghiệp vụ yêu cầu **hoặc cả hai lần ghi nợ đều thành công, hoặc không lần nào được áp dụng**, ta phải thiết kế quy tắc giao dịch. Trong mô hình thuần khiết, có thể khôi phục trạng thái ban đầu nếu toàn bộ phép tính thất bại:

```ts
function atomicDebitTwo(
  firstAmount: number,
  secondAmount: number
): State<Wallet, Result<number, string>> {
  return initial => {
    const [result, calculatedState] =
      debitTwo(firstAmount, secondAmount)(initial);

    return result.ok
      ? [result, calculatedState] as const
      : [result, initial] as const;
  };
}

const [atomicResult, atomicState] = atomicDebitTwo(300, 400)({
  balanceCents: 500
});

// atomicResult.ok === false
// atomicState.balanceCents === 500
```

Đây là “rollback” **trên dữ liệu trạng thái thuần khiết**, không phải transaction của cơ sở dữ liệu. Nếu hai bước đã thực sự gửi tiền, gọi API hoặc ghi log ra bên ngoài, trả lại đối tượng `initial` không thể hoàn tác những tác dụng phụ đó.

Các thư viện thường có những cách kết hợp `State` với `Either/Result` hoặc các **monad transformer**. **Thứ tự các lớp ngữ cảnh** ảnh hưởng ngữ nghĩa có thể quan sát được, chẳng hạn trạng thái có còn khả dụng khi xảy ra lỗi hay không. Vì vậy cần xác định chính sách lỗi và rollback trước khi chọn cấu trúc kết hợp.

## 9. Phân biệt State, Reader, Writer và trạng thái toàn cục

Ba ngữ cảnh trong lập trình hàm thường dễ bị nhầm với nhau:

| Ngữ cảnh | Mô hình kiểu giản lược | Dùng khi |
|---|---|---|
| **Reader** | `R → A` | Đọc cấu hình hoặc môi trường chung **không thay đổi** giữa các bước |
| **Writer** | `(A, W)` | Tạo giá trị đồng thời tích lũy thông tin phụ `W` qua phép gộp phù hợp |
| **State** | `S → (A, S)` | Cần vừa đọc vừa **chuyển trạng thái** qua các bước |
| **Biến toàn cục có thể thay đổi** | Trạng thái nằm ngoài chữ ký hàm | Chia sẻ mutable state; cần quản lý phụ thuộc và đồng bộ riêng |

Nếu chỉ cần đọc một cấu hình cố định như `currency` hoặc `locale`, mô hình Reader có thể diễn đạt ý định rõ hơn State. Nếu mỗi bước chỉ tạo thêm log, Writer có thể phù hợp hơn. Khi bước sau phải nhận trạng thái **đã được biến đổi** bởi bước trước, State là ứng viên tự nhiên.

State không phải lựa chọn tốt nhất cho mọi trường hợp. Đối với một phép biến đổi đơn giản từ một đối tượng đầu vào thành đối tượng đầu ra, **hàm thuần khiết thông thường `S → S`** thường trực tiếp và dễ đọc hơn.

## 10. Kiểm thử State và các luật

Một lợi ích quan trọng của State là **điểm chạy tường minh**: ta có thể truyền trạng thái mẫu vào chương trình và đối chiếu cặp kết quả.

```ts
const [allocated, updated] = issueOne()({
  nextId: 7,
  issuedIds: []
});

if (allocated !== "ORD-7") {
  throw new Error("ID sai");
}

if (updated.nextId !== 8) {
  throw new Error("Bộ đếm không tăng");
}

if (updated.issuedIds.join(",") !== "ORD-7") {
  throw new Error("Lịch sử không chính xác");
}
```

Không cần reset biến toàn cục trước mỗi ca kiểm thử; trạng thái khởi tạo được truyền trực tiếp. Với chương trình thuần khiết, chạy lại cùng đầu vào phải nhận cùng cặp giá trị/trạng thái theo quan hệ bằng nhau đã xác định.

### 10.1. Kiểm tra luật Monad bằng trạng thái quan sát được

Vì hai hàm JavaScript khác tham chiếu vẫn có thể biểu diễn cùng phép tính State, ta kiểm tra **kết quả khi chạy cùng các trạng thái mẫu**, thay vì dùng `===` để so sánh hai hàm.

```ts
const m: State<number, number> =
  state => [state * 2, state + 1] as const;

const f = (n: number): State<number, number> =>
  state => [n + state, state + 2] as const;

const g = (n: number): State<number, string> =>
  state => [String(n) + ":" + String(state), state + 3] as const;

const states = [0, 1, 5, 20];

function sameNumberState<A>(
  left: State<number, A>,
  right: State<number, A>,
  initial: number
): boolean {
  const a = left(initial);
  const b = right(initial);
  return Object.is(a[0], b[0]) && Object.is(a[1], b[1]);
}

for (const initial of states) {
  const leftUnit = flatMapState(
    of<number, number>(4),
    f
  );
  if (!sameNumberState(leftUnit, f(4), initial)) {
    throw new Error("Vi phạm left identity");
  }

  const rightUnit = flatMapState(
    m,
    value => of<number, number>(value)
  );
  if (!sameNumberState(rightUnit, m, initial)) {
    throw new Error("Vi phạm right identity");
  }

  const leftAssoc = flatMapState(flatMapState(m, f), g);
  const rightAssoc = flatMapState(
    m,
    value => flatMapState(f(value), g)
  );
  if (!sameNumberState(leftAssoc, rightAssoc, initial)) {
    throw new Error("Vi phạm associativity");
  }
}
```

Đoạn kiểm thử trên chỉ bao phủ **những trạng thái và hàm đã chọn**. Nó không tự chứng minh luật cho mọi `S`, `A` hoặc mọi phép tính có thể viết. Một lập luận hình thức dựa trên định nghĩa `of`/`flatMap` và sự truyền trạng thái xuyên suốt ba bước mới cho cơ sở tổng quát. Với dữ liệu phức tạp hơn, cách so sánh cặp đầu ra cũng cần phù hợp với ngữ nghĩa thực tế, thay vì luôn dùng `Object.is`.

## 11. Những đánh đổi khi đưa State vào thiết kế

**Ưu điểm:**

- Trạng thái là **đầu vào và đầu ra tường minh** của phép tính.
- Có thể viết các bước nhỏ và dùng `flatMap` để ghép theo thứ tự mà không truyền thủ công `S`.
- Hàm thuần khiết và dữ liệu bất biến giúp kiểm thử, suy luận bằng phép thay thế, cũng như phân tích **luật Monad**.
- Thuận tiện mô hình hóa parser, trình biên dịch, máy trạng thái, bộ cấp ID trong bộ nhớ hoặc thuật toán mang trạng thái tạm.

**Giới hạn:**

- Nhiều lớp `flatMap` có thể làm mã khó đọc nếu không có helper, cú pháp `do` hoặc cơ chế tương đương.
- State chứa dữ liệu lớn có thể tốn chi phí sao chép; nên cân nhắc cấu trúc có **structural sharing** hoặc thiết kế trạng thái gọn hơn.
- State **không tự xử lý lỗi**, rollback, I/O, lưu bền, đồng bộ đồng thời hoặc transaction.
- `State<S,A>` không ngăn mã tùy tiện sửa đối tượng đầu vào; việc bảo toàn tính thuần khiết phụ thuộc vào cách hiện thực.
- Với cập nhật quá đơn giản, một hàm `S → S` hoặc một `reduce` với accumulator rõ ràng thường dễ hiểu hơn.

Quy tắc thực hành: hãy chọn State khi **cần ghép nhiều phép tính mà bước sau phải nhận trạng thái sau bước trước**, đồng thời ta muốn phần chuyển trạng thái là dữ liệu có thể kiểm tra. Nếu chỉ đọc một giá trị hoặc chỉ biến đổi một đối tượng một lần, không nên thêm lớp trừu tượng chỉ vì có thể.

## 12. Câu hỏi và bài tập ôn tập

**Câu 1.** Kiểu `State<S,A> = S → (A,S)` biểu diễn gì? Vai trò của `A` và `S` khác nhau như thế nào?

**Câu 2.** Vì sao gọi `issueOne()` chưa cấp ID, còn gọi `issueOne()(initialIssuer)` thì có giá trị ID và trạng thái mới?

**Câu 3.** Dùng `flatMapState(nextId, ...)` để cấp hai ID. Nếu trạng thái đầu vào là `20`, giá trị cuối và trạng thái cuối phải là gì?

**Câu 4.** Phân biệt `getState`, `putState`, `modifyState`, `getsState` theo việc đọc/ghi dữ liệu và kiểu kết quả.

**Câu 5.** Vì sao `brokenFlatMap` ở phần 6 không tuân luật Monad? Cho phản ví dụ có cập nhật trạng thái.

**Câu 6.** Một State trả `Result` có lỗi ở bước thứ hai. Tại sao trạng thái cuối chưa chắc tự quay về trạng thái ban đầu?

**Câu 7.** Việc dùng `Readonly<T>` có đủ chứng minh `State<S,A>` là thuần khiết không? Vì sao?

**Câu 8.** Hai tiến trình cùng gọi `issueOne()` với cùng `initialIssuer`. State có tự đảm bảo hai ID khác nhau không? Nếu ứng dụng cần bảo đảm ID duy nhất toàn hệ thống thì cần thêm điều gì?

<details>
<summary>Đáp án gợi ý</summary>

1. Đó là phép tính nhận trạng thái `S`, trả **giá trị `A`** và **trạng thái tiếp theo `S`**. `A` là đầu ra hữu ích của bước tính; `S` là dữ liệu để bước tiếp theo dùng.
2. `issueOne()` chỉ tạo một hàm kiểu State. Lời gọi thứ hai cung cấp trạng thái để **chạy** hàm và tạo cặp kết quả.
3. Hai giá trị là `"ID-20"` và `"ID-21"`; trạng thái cuối là `22`.
4. `get` đọc toàn bộ `S`; `put` đặt `S`; `modify` dùng hàm `S→S`; `gets` đọc giá trị `A` suy ra từ `S` mà không đổi trạng thái.
5. Nó chạy bước tiếp theo với `initial` thay vì trạng thái mới, làm mất cập nhật. Ví dụ `brokenFlatMap(nextId, of)` không giữ được trạng thái tăng từ `10` lên `11`, nên vi phạm đơn vị phải.
6. Vì `flatMapState` không tự hiểu `Result` và không tự rollback; bước trước có thể đã tạo trạng thái mới. Cần chọn và cài đặt chính sách giao dịch riêng.
7. Không. `Readonly` là hạn chế của hệ thống kiểu và không ngăn mọi thay đổi tham chiếu tại runtime, không chặn I/O hoặc đọc trạng thái ngoài.
8. Không. Cùng trạng thái ban đầu sẽ cho cùng kết quả trong mô hình thuần khiết. Ứng dụng cần đồng bộ truy cập và lưu bền nguyên tử ở ranh giới hệ thống, tùy yêu cầu nhất quán.

</details>

## Ghi nhớ

- **State Monad** biểu diễn phép tính bằng `S → (A,S)`: giá trị kết quả và trạng thái tiếp theo là hai phần dữ liệu rõ ràng.
- **`of`** trả giá trị không đổi trạng thái; **`map`** biến đổi giá trị; **`flatMap`** truyền trạng thái mới tới phép tính kế tiếp và cho phép bước tiếp theo phụ thuộc vào giá trị vừa tạo.
- **`get`, `put`, `modify` và `gets`** là những thao tác dựng chương trình State từ các hành vi nhỏ.
- Ba luật **đơn vị trái, đơn vị phải và kết hợp** giúp suy luận và ghép các phép tính State một cách nhất quán.
- State làm **trạng thái tường minh**, nhưng **không tự tạo tính thuần khiết, tính bất biến, rollback, transaction hay sự đồng bộ**; những đặc tính đó phải được thiết kế và kiểm tra theo ngữ cảnh sử dụng.
