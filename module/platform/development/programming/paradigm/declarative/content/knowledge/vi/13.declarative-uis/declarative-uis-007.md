# Sự kiện người dùng và ranh giới cập nhật trạng thái

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vai trò của sự kiện người dùng trong giao diện khai báo.
- Phân biệt event, action, state transition và side effect.
- Mô tả luồng dữ liệu một chiều từ sự kiện đến trạng thái rồi tới giao diện được render.
- Xác định nơi sở hữu state và nơi được phép thay đổi state.
- Thiết kế event handler chuyển ý định người dùng thành action có ý nghĩa.
- Dùng reducer hoặc hàm chuyển trạng thái thuần để bảo đảm các chuyển đổi nhất quán.
- Đặt ranh giới giữa cập nhật state và các tác dụng phụ như gọi API, ghi dữ liệu hoặc điều hướng.
- Xử lý cập nhật bất đồng bộ, phản hồi đến sai thứ tự, nhấp lặp và trạng thái lỗi.
- Kiểm thử hành vi từ sự kiện tới state và giao diện hiển thị.

## 1. Giao diện khai báo bắt đầu từ trạng thái

Trong giao diện khai báo, lập trình viên mô tả giao diện cần hiển thị dựa trên trạng thái hiện tại. Framework hoặc UI runtime chịu trách nhiệm cập nhật cây giao diện khi trạng thái thay đổi.

Ví dụ một màn hình tìm kiếm có thể có các trạng thái:

- Chưa nhập từ khóa.
- Đang nhập từ khóa.
- Đang tải kết quả.
- Có kết quả.
- Không có kết quả.
- Gặp lỗi.

Thay vì tự điều khiển từng bước ẩn, hiện và thay nội dung của từng phần tử, ta mô tả giao diện cho mỗi trạng thái:

~~~tsx
function SearchPanel({ state }: { state: SearchState }) {
  if (state.status === "loading") {
    return <Spinner />;
  }

  if (state.status === "error") {
    return <ErrorMessage message={state.error} />;
  }

  if (state.status === "success" && state.results.length === 0) {
    return <EmptyState />;
  }

  return <ResultList items={state.results} />;
}
~~~

Đoạn mã chỉ mô tả nội dung tương ứng với state. Khi state đổi, framework tính toán giao diện mới và cập nhật phần cần thiết.

Nhưng giao diện không tự biết người dùng vừa làm gì. Người dùng có thể gõ, nhấp, chọn, kéo, gửi biểu mẫu hoặc dùng bàn phím. Những tương tác đó đi vào ứng dụng qua **sự kiện**.

Vì vậy, một UI khai báo vẫn cần một ranh giới nhận sự kiện và chuyển sự kiện thành thay đổi trạng thái có kiểm soát.

## 2. Sự kiện người dùng là đầu vào của hệ thống giao diện

Sự kiện (*event*) là thông tin cho biết một tương tác hoặc một điều kiện đã xảy ra.

Ví dụ:

- Người dùng nhấp nút Lưu.
- Người dùng thay đổi giá trị ô nhập.
- Người dùng gửi biểu mẫu.
- Người dùng chọn một mục trong danh sách.
- Người dùng nhấn Escape để đóng hộp thoại.
- Trình duyệt phát sự kiện khi một phần tử nhận focus hoặc mất focus.

Sự kiện thường mang dữ liệu về ngữ cảnh: phần tử phát sự kiện, giá trị mới, phím được nhấn, vị trí con trỏ hoặc trạng thái chuột.

Ví dụ với React:

~~~tsx
function NameField() {
  const [name, setName] = useState("");

  return (
    <input
      value={name}
      onChange={(event) => setName(event.currentTarget.value)}
    />
  );
}
~~~

Người dùng nhập ký tự, trình duyệt phát sự kiện change/input theo cơ chế của nền tảng, callback đọc giá trị mới và yêu cầu cập nhật state. Khi state đổi, input được render lại với giá trị mới.

Callback là điểm tiếp xúc giữa sự kiện bên ngoài và mô hình trạng thái bên trong ứng dụng.

### 2.1. Event không phải state

Event mô tả một điều vừa xảy ra. State mô tả tình trạng hiện tại mà ứng dụng cần ghi nhớ.

| Event | State có thể thay đổi |
|---|---|
| Người dùng nhập tên | name |
| Người dùng mở hộp thoại | dialogOpen |
| Người dùng gửi biểu mẫu | status = submitting |
| API trả về thành công | status = success, savedRecord |
| Người dùng chọn tab | activeTab |

Event thường tồn tại trong một thời điểm xử lý. State được giữ lại qua các lần render và được dùng để xác định giao diện.

Không nên lưu nguyên một đối tượng event vào state để thay thế dữ liệu miền nghiệp vụ. Hãy đọc những dữ liệu cần thiết từ event, chuẩn hóa chúng rồi đưa vào action.

### 2.2. Event không phải command

Event thường mô tả điều đã xảy ra: SubmitButtonClicked, TextChanged, DialogClosed.

Command mô tả yêu cầu ứng dụng thực hiện một việc: SaveProfile, LoadOrders, DeleteItem.

Trong một số kiến trúc, event và command có thể dùng cùng kiểu dữ liệu hoặc tên gần nhau. Nhưng phân biệt về ý nghĩa giúp tránh nhầm lẫn:

- Event: thông tin đầu vào từ người dùng hoặc hệ thống.
- Action: thông điệp nội bộ mô tả một thay đổi hoặc ý định cần xử lý.
- Command: yêu cầu thực hiện một công việc.
- Effect: thao tác tương tác với bên ngoài như gọi API hoặc ghi dữ liệu.

Không phải ứng dụng nào cũng cần bốn lớp riêng biệt. Với component nhỏ, event handler có thể cập nhật state trực tiếp. Khi luồng phức tạp hơn, tách các khái niệm này giúp kiểm thử và điều phối dễ hơn.

## 3. Ranh giới cập nhật trạng thái

Một luồng giao diện khai báo thường có dạng:

~~~text
User interaction
      |
      v
Browser / platform event
      |
      v
Event handler
      |
      v
Action / state transition
      |
      v
New application state
      |
      v
Declarative render
      |
      v
Updated UI
~~~

Nếu cần giao tiếp với hệ thống bên ngoài, luồng có thêm effect:

~~~text
User event
    |
    v
Dispatch action
    |
    v
Update state to pending
    |
    v
Run effect (API / storage / navigation)
    |
    v
Dispatch success or failure action
    |
    v
Update state
    |
    v
Render result
~~~

Ranh giới quan trọng nằm ở chỗ: **sự kiện đi vào ứng dụng qua handler; trạng thái chỉ đổi thông qua cơ chế cập nhật đã được xác định; giao diện được suy ra từ trạng thái đó**.

Nhờ vậy, một hành động người dùng không cần tự tìm và sửa nhiều phần tử giao diện. Nó chỉ cần đưa ra dữ liệu hoặc ý định để mô hình trạng thái chuyển sang trạng thái tiếp theo.

## 4. Luồng dữ liệu một chiều

Luồng dữ liệu một chiều (*unidirectional data flow*) là cách tổ chức trong đó dữ liệu đi theo một hướng dễ theo dõi:

1. State được truyền xuống component để render.
2. Component phát event khi người dùng tương tác.
3. Handler chuyển event thành action.
4. Action làm thay đổi state qua một hàm hoặc cơ chế được quản lý.
5. State mới được truyền xuống để render lại.

Ví dụ:

~~~tsx
type CounterProps = {
  count: number;
  onIncrement: () => void;
};

function Counter({ count, onIncrement }: CounterProps) {
  return (
    <section>
      <p>Giá trị hiện tại: {count}</p>
      <button onClick={onIncrement}>Tăng</button>
    </section>
  );
}

function CounterPage() {
  const [count, setCount] = useState(0);

  return (
    <Counter
      count={count}
      onIncrement={() => setCount(current => current + 1)}
    />
  );
}
~~~

Counter nhận dữ liệu và callback từ component cha. Nó không tự quản lý bản sao count riêng. Khi người dùng nhấp nút, callback cập nhật state ở nơi sở hữu. Giá trị mới được truyền xuống và giao diện được render lại.

### 4.1. Vì sao luồng một chiều hữu ích?

- Dễ tìm nơi state được sở hữu.
- Dễ xác định event nào gây ra thay đổi.
- Dễ kiểm thử từng transition.
- Tránh nhiều component cùng ghi vào một dữ liệu mà không có quy ước.
- Dễ quan sát và tái hiện lỗi từ action log.

Luồng một chiều không có nghĩa mọi state phải đặt ở một component gốc. State có thể thuộc component, feature, store hoặc cache dữ liệu phía client. Điều quan trọng là mỗi phần state có chủ sở hữu và đường cập nhật rõ ràng.

## 5. Chọn nơi sở hữu state

Không phải mọi dữ liệu đều nên đặt trong global store. Hãy đặt state ở phạm vi nhỏ nhất có thể đáp ứng các nơi cần dùng.

### 5.1. State cục bộ của component

Dùng cho dữ liệu chỉ liên quan đến một phần giao diện:

- Hộp thoại đang mở hay đóng.
- Giá trị đang gõ trong ô tìm kiếm.
- Mục đang được hover.
- Tab đang chọn trong một widget.

Ví dụ:

~~~tsx
function HelpDialog() {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button onClick={() => setOpen(true)}>Trợ giúp</button>
      {open && <Dialog onClose={() => setOpen(false)} />}
    </>
  );
}
~~~

### 5.2. State được chia sẻ trong một vùng giao diện

Nếu nhiều component cần cùng một dữ liệu, có thể đưa state lên component cha chung hoặc dùng context/store theo phạm vi feature.

Ví dụ, bộ lọc của trang danh sách có thể được dùng bởi thanh lọc, số lượng kết quả và bảng dữ liệu. Nếu mỗi component giữ một bản sao độc lập, các phần có thể hiển thị mâu thuẫn.

### 5.3. Server state

Dữ liệu lấy từ API có vòng đời riêng:

- Có thể stale.
- Có thể được cache.
- Có thể refetch.
- Có thể lỗi hoặc hết hạn.
- Có thể bị cập nhật từ người dùng khác.

Server state thường nên được quản lý bởi query/cache layer phù hợp, thay vì sao chép tùy tiện vào nhiều local state. Nếu cần chỉnh sửa tạm thời, hãy xác định rõ bản nháp, bản server và thời điểm đồng bộ.

### 5.4. State dẫn xuất

Một số giá trị có thể tính từ state hiện có:

~~~tsx
const canSubmit =
  form.name.trim().length > 0 &&
  form.email.includes("@") &&
  status !== "submitting";
~~~

canSubmit là state dẫn xuất. Nếu không có lý do cần lưu riêng, hãy tính từ dữ liệu nguồn. Lưu cả name, email và canSubmit có thể tạo ra trạng thái mâu thuẫn nếu cập nhật thiếu một trường.

## 6. Action và state transition

Một action mô tả điều gì vừa xảy ra hoặc điều gì ứng dụng cần xử lý.

Ví dụ:

~~~ts
type Action =
  | { type: "nameChanged"; value: string }
  | { type: "emailChanged"; value: string }
  | { type: "submitRequested" }
  | { type: "submitSucceeded"; profileId: string }
  | { type: "submitFailed"; message: string };
~~~

Hàm chuyển trạng thái (*reducer*) nhận state hiện tại và action, sau đó trả về state mới:

~~~ts
type FormState = {
  name: string;
  email: string;
  status: "editing" | "submitting" | "success" | "error";
  error?: string;
  profileId?: string;
};

function reducer(state: FormState, action: Action): FormState {
  switch (action.type) {
    case "nameChanged":
      return { ...state, name: action.value, error: undefined };

    case "emailChanged":
      return { ...state, email: action.value, error: undefined };

    case "submitRequested":
      return { ...state, status: "submitting", error: undefined };

    case "submitSucceeded":
      return {
        ...state,
        status: "success",
        profileId: action.profileId
      };

    case "submitFailed":
      return {
        ...state,
        status: "error",
        error: action.message
      };
  }
}
~~~

Reducer nên là hàm thuần:

- Cùng state và action tạo cùng state mới.
- Không gọi API.
- Không ghi local storage.
- Không đọc thời gian hiện tại hoặc số ngẫu nhiên.
- Không sửa trực tiếp state cũ.
- Không thao tác DOM.

Nhờ vậy, reducer có thể được kiểm thử độc lập mà không cần trình duyệt hoặc mạng.

### 6.1. Bất biến của state

Một mô hình state tốt xác định những trạng thái nào hợp lệ.

Ví dụ, biểu mẫu có thể có các trạng thái:

~~~text
editing
   |
   v
submitting
   | \
   |  \----> error
   |
   +-------> success
~~~

Một số bất biến:

- Khi status là submitting, nút gửi bị vô hiệu hóa.
- Khi status là success, profileId phải có giá trị.
- Khi status là error, thông báo lỗi phải được hiển thị.
- Không cho phép hai lần submit đồng thời nếu nghiệp vụ chỉ chấp nhận một yêu cầu.

Nếu state được biểu diễn bằng nhiều Boolean độc lập như isLoading, isSuccess, hasError, có thể xuất hiện tổ hợp vô nghĩa như cả ba đều true. Một trường status dạng union hoặc state machine có thể làm miền trạng thái rõ hơn.

## 7. Event handler nên chuyển ý định, không điều khiển toàn bộ giao diện

Event handler là ranh giới nhận tương tác. Nó nên làm những việc cần thiết để biến dữ liệu sự kiện thành ý định có ý nghĩa:

- Đọc dữ liệu từ event.
- Chuẩn hóa hoặc kiểm tra đầu vào đơn giản.
- Dispatch action hoặc gọi hàm cập nhật state.
- Yêu cầu effect nếu cần tương tác bên ngoài.

Ví dụ:

~~~tsx
function SearchBox() {
  const [query, setQuery] = useState("");

  function handleChange(event: React.ChangeEvent<HTMLInputElement>) {
    setQuery(event.currentTarget.value);
  }

  return (
    <input
      value={query}
      onChange={handleChange}
      aria-label="Từ khóa tìm kiếm"
    />
  );
}
~~~

Handler không cần tự thay text của một phần tử khác hoặc tự tạo spinner bằng thao tác DOM. Spinner nên xuất hiện vì state chuyển sang loading.

### 7.1. Tránh cập nhật DOM thủ công trong UI khai báo

Ví dụ không nên dùng như cách chính trong component do framework quản lý:

~~~ts
document.querySelector("#message")!.textContent = "Đã lưu";
~~~

Nếu framework cũng đang render phần tử đó, DOM thủ công có thể bị ghi đè ở lần render tiếp theo hoặc làm DOM không còn khớp với virtual tree của framework.

Thay vào đó, cập nhật state:

~~~tsx
setStatus("saved");
~~~

và để render quyết định:

~~~tsx
{status === "saved" && <p>Đã lưu</p>}
~~~

Thao tác DOM trực tiếp vẫn có chỗ dùng, chẳng hạn tích hợp thư viện đồ họa hoặc API trình duyệt không được framework quản lý. Khi đó cần một boundary rõ ràng và quản lý vòng đời phần tử.

## 8. Ranh giới giữa state update và side effect

Render nên mô tả giao diện từ state. Một lần render có thể được gọi lại nhiều lần, vì vậy không nên đặt các thao tác có tác dụng phụ vào quá trình render.

Side effect gồm:

- Gọi HTTP API.
- Ghi database hoặc local storage.
- Gửi analytics.
- Điều hướng.
- Đặt timer.
- Đăng ký event listener ngoài vòng đời component.
- Gọi dịch vụ thanh toán hoặc hệ thống bên ngoài.

Ví dụ không nên:

~~~tsx
function Profile({ profileId }: Props) {
  const profile = fetch("/api/profiles/" + profileId);
  return <ProfileView profile={profile} />;
}
~~~

Nếu fetch được thực hiện trong render, mỗi lần render có thể phát request mới. Render không còn là phép tính thuần và có thể gây request lặp.

Một cách tổ chức rõ hơn là để effect layer xử lý việc tải dữ liệu và cập nhật state theo kết quả.

### 8.1. Tách yêu cầu, hiệu ứng và kết quả

Luồng lưu biểu mẫu:

~~~text
Submit event
     |
     v
submitRequested action
     |
     v
State: submitting
     |
     v
Save effect calls API
     |
     +---- success ----> submitSucceeded
     |
     +---- failure ----> submitFailed
                              |
                              v
                         Render error
~~~

Handler tiếp nhận ý định gửi. Reducer cập nhật state. Effect gọi API. Kết quả API trở lại dưới dạng action khác.

Cách tách này giúp UI thể hiện trạng thái pending và lỗi rõ ràng, đồng thời cho phép kiểm thử logic state mà không cần gọi API thật.

### 8.2. Effect không phải nơi lưu state thứ hai

Effect có thể đọc state hoặc nhận dữ liệu từ action để thực hiện công việc bên ngoài. Nhưng kết quả cần được đưa trở lại state qua một đường cập nhật rõ ràng.

Không nên để một biến mutable bên ngoài component trở thành nguồn dữ liệu giao diện thứ hai mà không có cơ chế đồng bộ.

### 8.3. Khi nào effect được chạy?

Tùy framework và kiến trúc:

- Event handler có thể gọi service trực tiếp rồi cập nhật state.
- Middleware có thể lắng nghe action và chạy effect.
- Effect hook có thể chạy khi một dependency thay đổi.
- Framework có thể cung cấp action hoặc server function riêng.

Dù chọn cách nào, cần xác định rõ trigger để tránh gọi lại effect ngoài ý muốn. Một effect phụ thuộc vào state thay đổi cần được bảo đảm không tự tạo vòng lặp cập nhật vô hạn.

## 9. Ví dụ đầy đủ: gửi biểu mẫu theo luồng một chiều

Ví dụ sau dùng cú pháp React/TypeScript để minh họa. Nó không phải API bắt buộc của mọi UI framework.

~~~tsx
type FormState = {
  name: string;
  status: "editing" | "submitting" | "success" | "error";
  error?: string;
};

type FormAction =
  | { type: "nameChanged"; value: string }
  | { type: "submitStarted" }
  | { type: "submitSucceeded" }
  | { type: "submitFailed"; message: string };

const initialState: FormState = {
  name: "",
  status: "editing"
};

function formReducer(
  state: FormState,
  action: FormAction
): FormState {
  switch (action.type) {
    case "nameChanged":
      return {
        ...state,
        name: action.value,
        status: "editing",
        error: undefined
      };

    case "submitStarted":
      return {
        ...state,
        status: "submitting",
        error: undefined
      };

    case "submitSucceeded":
      return { ...state, status: "success" };

    case "submitFailed":
      return {
        ...state,
        status: "error",
        error: action.message
      };
  }
}

function ProfileForm() {
  const [state, dispatch] = useReducer(formReducer, initialState);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();

    const name = state.name.trim();
    if (!name || state.status === "submitting") return;

    dispatch({ type: "submitStarted" });

    try {
      await saveProfile({ name });
      dispatch({ type: "submitSucceeded" });
    } catch {
      dispatch({
        type: "submitFailed",
        message: "Không thể lưu hồ sơ. Hãy thử lại."
      });
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <label>
        Tên
        <input
          value={state.name}
          onChange={event =>
            dispatch({
              type: "nameChanged",
              value: event.currentTarget.value
            })
          }
        />
      </label>

      <button
        type="submit"
        disabled={!state.name.trim() || state.status === "submitting"}
      >
        {state.status === "submitting" ? "Đang lưu..." : "Lưu"}
      </button>

      {state.status === "success" && <p>Đã lưu hồ sơ.</p>}
      {state.status === "error" && <p role="alert">{state.error}</p>}
    </form>
  );
}
~~~

Trong ví dụ:

1. Input hiển thị state.name và gửi action khi giá trị thay đổi.
2. Form nhận submit event và ngăn hành vi submit mặc định của trình duyệt.
3. Handler kiểm tra dữ liệu và trạng thái đang gửi.
4. State chuyển sang submitting, giao diện disable nút và hiển thị nhãn phù hợp.
5. API được gọi.
6. Kết quả thành công hoặc lỗi trở lại dưới dạng action.
7. Render hiển thị trạng thái cuối.

Trong ứng dụng thực tế, có thể tách API call ra service hoặc middleware. Ví dụ tập trung vào ranh giới để dễ thấy event, state transition và side effect.

## 10. Cập nhật state bất đồng bộ và dữ liệu cũ

UI runtime thường không cập nhật state ngay tại dòng code gọi setter. Framework có thể gom nhiều cập nhật thành một lần render (*batching*), và mỗi lần render có một snapshot state riêng.

Ví dụ:

~~~tsx
function Counter() {
  const [count, setCount] = useState(0);

  function handleClick() {
    setCount(count + 1);
    setCount(count + 1);
  }

  return <button onClick={handleClick}>{count}</button>;
}
~~~

Cả hai biểu thức đều đọc cùng giá trị count trong snapshot hiện tại. Kết quả có thể chỉ tăng một đơn vị.

Nếu muốn áp dụng hai lần tăng dựa trên giá trị mới nhất:

~~~tsx
setCount(current => current + 1);
setCount(current => current + 1);
~~~

Khi đó mỗi updater nhận kết quả từ updater trước theo quy tắc của framework.

Đây là ví dụ cụ thể của việc hiểu state như dữ liệu được quản lý qua các lần render, thay vì biến thông thường có thể đọc lại ngay sau khi gán.

### 10.1. Tránh stale closure

Một callback bất đồng bộ có thể giữ giá trị state từ lần render cũ:

~~~tsx
async function handleRefresh() {
  await waitForNetwork();
  setCount(count + 1);
}
~~~

Nếu count thay đổi trong lúc chờ, callback có thể dùng giá trị cũ. Nếu phép cập nhật chỉ phụ thuộc vào giá trị hiện tại, hãy dùng functional update:

~~~tsx
setCount(current => current + 1);
~~~

Nếu cần nhiều trường state nhất quán, reducer hoặc action có thể phù hợp hơn.

## 11. Phản hồi bất đồng bộ đến sai thứ tự

Một tình huống phổ biến:

1. Người dùng tìm "cat".
2. Request A được gửi.
3. Người dùng nhanh chóng đổi thành "car".
4. Request B được gửi.
5. B hoàn thành trước A.
6. A hoàn thành sau và ghi đè kết quả mới hơn.

Nếu ứng dụng chỉ cập nhật results khi bất kỳ request nào hoàn thành, giao diện có thể hiển thị kết quả không còn khớp từ khóa hiện tại.

### 11.1. Gắn request identity

Có thể gắn ID cho mỗi request và chỉ nhận kết quả của request hiện hành:

~~~ts
type SearchState = {
  query: string;
  activeRequestId: number | null;
  results: Result[];
  status: "idle" | "loading" | "success" | "error";
  error?: string;
};

type SearchAction =
  | { type: "searchStarted"; requestId: number; query: string }
  | { type: "searchSucceeded"; requestId: number; results: Result[] }
  | { type: "searchFailed"; requestId: number; message: string };

function searchReducer(
  state: SearchState,
  action: SearchAction
): SearchState {
  switch (action.type) {
    case "searchStarted":
      return {
        ...state,
        query: action.query,
        activeRequestId: action.requestId,
        status: "loading",
        error: undefined
      };

    case "searchSucceeded":
      if (action.requestId !== state.activeRequestId) return state;
      return {
        ...state,
        results: action.results,
        status: "success",
        error: undefined
      };

    case "searchFailed":
      if (action.requestId !== state.activeRequestId) return state;
      return {
        ...state,
        status: "error",
        error: action.message
      };
  }
}
~~~

Kết quả chỉ được áp dụng nếu request ID khớp với request đang hoạt động. Kết quả cũ bị bỏ qua.

### 11.2. Hủy request

Một số API hỗ trợ AbortController hoặc cơ chế cancellation. Khi người dùng bắt đầu tìm kiếm mới, ứng dụng có thể hủy request cũ để tiết kiệm tài nguyên.

Cancellation không phải lúc nào cũng ngăn được tác dụng phụ phía server. Server có thể đã nhận và xử lý request trước khi client hủy. Vì vậy, các thao tác ghi dữ liệu vẫn cần xử lý tính lặp an toàn và tính nhất quán ở phía server.

## 12. Nhấp lặp, submit lặp và tính idempotent

Người dùng có thể nhấp nút nhiều lần vì:

- Mạng chậm.
- Không thấy phản hồi.
- Nút chưa được disable.
- Thiết bị phát sự kiện lặp.
- Ứng dụng retry sau timeout.

Với thao tác đọc, gọi lặp có thể chỉ gây tốn tài nguyên. Với thao tác tạo đơn hàng, thanh toán hoặc gửi email, gọi lặp có thể tạo tác dụng phụ trùng.

### 12.1. Chặn lặp ở giao diện

Có thể chuyển state sang submitting và disable nút:

~~~tsx
<button disabled={status === "submitting"}>
  Gửi yêu cầu
</button>
~~~

Đây là cải thiện trải nghiệm và giảm thao tác lặp từ UI. Nó không phải cơ chế bảo đảm duy nhất.

### 12.2. Idempotency ở tầng nghiệp vụ

Với lệnh quan trọng, server nên hỗ trợ idempotency key hoặc định danh yêu cầu để nhận diện retry của cùng một thao tác.

Ví dụ:

~~~text
POST /orders
Idempotency-Key: request-7f2...

Body:
  cartId: cart-123
~~~

Nếu client gửi lại cùng key, server có thể trả kết quả đã ghi nhận thay vì tạo đơn hàng mới, theo hợp đồng API.

Không nên giả định một event handler chỉ chạy đúng một lần. Hãy thiết kế tác dụng phụ theo khả năng retry và xử lý lặp.

## 13. Event propagation và ranh giới component

Trong DOM, nhiều sự kiện có thể lan truyền từ phần tử con lên phần tử cha qua cơ chế bubbling.

Ví dụ:

~~~tsx
<div onClick={() => openRow()}>
  <button onClick={() => deleteRow()}>
    Xóa
  </button>
</div>
~~~

Khi nhấp nút Xóa, sự kiện có thể tiếp tục bubble lên div và đồng thời gọi openRow. Nếu hai hành vi không nên cùng xảy ra, cần xử lý propagation có chủ đích:

~~~tsx
<button
  onClick={(event) => {
    event.stopPropagation();
    deleteRow();
  }}
>
  Xóa
</button>
~~~

Các khái niệm cần phân biệt:

- target: phần tử khởi phát sự kiện.
- currentTarget: phần tử đang xử lý handler.
- stopPropagation(): ngăn sự kiện tiếp tục lan truyền.
- preventDefault(): ngăn hành vi mặc định của trình duyệt khi phù hợp.

Không nên gọi stopPropagation một cách tùy tiện vì nó có thể phá vỡ hành vi của component cha hoặc công cụ hỗ trợ. Hãy thiết kế vùng tương tác rõ ràng để người dùng và assistive technology hiểu được hành vi.

## 14. Biểu mẫu và sự kiện bàn phím

Một form HTML có hành vi mặc định khi submit, thường là gửi dữ liệu và điều hướng hoặc tải lại trang theo cấu hình form. Trong SPA, handler thường gọi preventDefault để ứng dụng kiểm soát luồng gửi.

~~~tsx
<form onSubmit={handleSubmit}>
  <input name="email" type="email" required />
  <button type="submit">Đăng ký</button>
</form>
~~~

Nên dùng submit event của form thay vì chỉ xử lý click trên nút. Cách này hỗ trợ người dùng nhấn Enter và các phương thức submit khác của trình duyệt.

### 14.1. Accessibility là một phần của event model

Mỗi tương tác cần có cách sử dụng bằng bàn phím và thông tin phù hợp cho công nghệ hỗ trợ:

- Dùng button thật cho hành động, không biến div thành nút nếu không cần thiết.
- Dùng label liên kết với input.
- Giữ focus hợp lý khi mở hoặc đóng dialog.
- Cung cấp thông báo lỗi có thể được đọc bằng screen reader.
- Không chỉ dùng màu sắc để biểu đạt trạng thái.
- Đảm bảo Enter, Space, Escape và phím điều hướng có hành vi dự đoán được.

Một giao diện khai báo tốt mô tả cả trạng thái hiển thị lẫn khả năng tương tác của phần tử.

## 15. State transition và state machine

Với luồng đơn giản, một vài state và action là đủ. Với luồng nhiều bước, state machine giúp giới hạn các chuyển đổi hợp lệ.

Ví dụ quy trình đặt hàng:

~~~text
cart
  |
  v
checking
  | \
  |  \----> rejected
  |
  v
paymentPending
  | \
  |  \----> paymentFailed
  |
  v
confirmed
~~~

Có thể mô tả trạng thái và transition:

| Trạng thái hiện tại | Event / action | Trạng thái tiếp theo |
|---|---|---|
| cart | checkoutRequested | checking |
| checking | validationPassed | paymentPending |
| checking | validationFailed | rejected |
| paymentPending | paymentSucceeded | confirmed |
| paymentPending | paymentFailed | paymentFailed |

Một reducer có thể từ chối action không hợp lệ:

~~~ts
case "paymentSucceeded":
  if (state.status !== "paymentPending") return state;
  return { ...state, status: "confirmed" };
~~~

Điều này ngăn một callback cũ hoặc một event đến sai thời điểm chuyển state từ rejected sang confirmed ngoài ý muốn.

State machine hữu ích khi:

- Có nhiều trạng thái và transition.
- Một số event chỉ hợp lệ trong một số trạng thái.
- Có bước chờ bất đồng bộ.
- Cần audit lịch sử chuyển trạng thái.
- Cần kiểm thử mọi đường đi hợp lệ.

Không nên dùng state machine phức tạp cho một Boolean đơn giản. Chọn mô hình theo độ phức tạp thật của nghiệp vụ.

## 16. Kiểm thử từ event đến giao diện

Một bài kiểm thử UI khai báo nên kiểm tra chuỗi hành vi:

~~~text
Given initial state
When user triggers an event
Then expected action / transition occurs
And rendered UI reflects the new state
~~~

### 16.1. Unit test cho reducer

Kiểm tra state transition độc lập:

~~~ts
const next = formReducer(initialState, {
  type: "nameChanged",
  value: "Lan"
});

expect(next.name).toBe("Lan");
expect(next.status).toBe("editing");
~~~

Unit test phù hợp để kiểm tra bất biến, action không hợp lệ, transition lỗi và các trạng thái biên.

### 16.2. Component interaction test

Mô phỏng người dùng nhập và nhấn submit:

- Input hiển thị giá trị mới.
- Nút bị disable khi đang gửi.
- Loading indicator xuất hiện.
- Kết quả thành công được hiển thị.
- Lỗi có thông báo phù hợp.
- Không có request thứ hai khi thao tác lặp trong lúc pending nếu chính sách cấm.

Nên ưu tiên tương tác qua role, label và hành vi người dùng thay vì truy cập implementation detail của component.

### 16.3. Test effect riêng

Mock service hoặc dùng API test server để kiểm tra:

- Đúng payload được gửi.
- Thành công tạo action success.
- Thất bại tạo action failure.
- Request cũ không ghi đè kết quả mới.
- Cancellation được xử lý.
- Retry không gây tác dụng phụ trùng theo hợp đồng.

### 16.4. Test bất biến và trạng thái không hợp lệ

Tạo các action đến sai thứ tự:

- Success đến khi chưa có request.
- Response của request cũ đến sau request mới.
- Người dùng đóng dialog khi request còn pending.
- Submit được gọi hai lần.
- Component unmount trước khi response về.

Xác định rõ ứng dụng nên bỏ qua, hủy, lưu kết quả hoặc hiển thị trạng thái nào. Không để callback bất đồng bộ cập nhật state của một luồng đã kết thúc mà không có chính sách.

## 17. Những hiểu lầm thường gặp

**“UI khai báo không cần event handler.”** Không đúng. Event handler là boundary để đưa tương tác bên ngoài vào mô hình state.

**“Event chính là state.”** Không đúng. Event mô tả điều vừa xảy ra; state mô tả tình trạng hiện tại cần ghi nhớ.

**“Chỉ cần gọi setter là mọi side effect được xử lý.”** Không đúng. State update và gọi API, ghi storage hoặc điều hướng là hai loại công việc khác nhau.

**“Render chỉ chạy một lần.”** Không đúng. Framework có thể render lại nhiều lần; render cần tránh tác dụng phụ và phải an toàn khi được gọi lại.

**“Có thể sửa object state trực tiếp.”** Không nên. Mutating state có thể khiến framework không nhận ra thay đổi hoặc làm dữ liệu cũ bị thay đổi ngoài dự kiến.

**“Ẩn nút là đủ để ngăn submit lặp.”** Không đủ. Server vẫn cần bảo vệ thao tác quan trọng bằng idempotency và kiểm tra nghiệp vụ.

**“Request trả về sau cùng luôn là kết quả mới nhất.”** Không đúng. Thứ tự hoàn thành có thể khác thứ tự gửi; cần request identity hoặc cancellation.

**“Mọi state nên đặt trong global store.”** Không đúng. State nên thuộc phạm vi nhỏ nhất đáp ứng nhu cầu chia sẻ.

**“Ngăn bubbling giải quyết mọi xung đột event.”** Không đúng. Cần thiết kế vùng tương tác và hành vi component rõ ràng.

**“Kiểm thử reducer là đủ.”** Không đủ. Cần kiểm tra cả event thật, effect, phản hồi bất đồng bộ và giao diện được render.

## 18. Quy trình thiết kế event và state boundary

Khi xây dựng một tương tác UI, hãy làm theo các bước:

1. **Xác định event**: người dùng hoặc nền tảng có thể làm điều gì?
2. **Xác định dữ liệu cần đọc**: giá trị mới, ID mục được chọn, phím hoặc ngữ cảnh.
3. **Đặt tên action theo ý nghĩa**: mô tả điều xảy ra hoặc yêu cầu nghiệp vụ.
4. **Xác định state sở hữu**: component, feature store hay server-state cache.
5. **Định nghĩa transition hợp lệ**: state nào được chuyển sang state nào?
6. **Tính state dẫn xuất**: tránh lưu nhiều bản sao có thể mâu thuẫn.
7. **Tách side effect**: API, storage, navigation và analytics cần boundary rõ.
8. **Xử lý bất đồng bộ**: pending, success, failure, cancellation và response cũ.
9. **Bảo vệ thao tác lặp**: disable phù hợp ở UI và idempotency ở server khi cần.
10. **Render từ state**: để framework cập nhật giao diện theo mô hình khai báo.
11. **Kiểm thử theo hành vi**: event, transition, effect và kết quả hiển thị.
12. **Quan sát và ghi nhận lỗi**: lưu action hoặc correlation ID phù hợp để tái hiện vấn đề.

## Kết luận

Trong giao diện khai báo, sự kiện người dùng là đầu vào để ứng dụng chuyển từ trạng thái hiện tại sang trạng thái tiếp theo. Event handler nhận tương tác, chuẩn hóa dữ liệu và đưa ý định vào cơ chế cập nhật state. Giao diện được render từ state mới, vì vậy các phần hiển thị có thể nhất quán mà không cần sửa DOM thủ công.

Ranh giới giữa state update và side effect giúp luồng xử lý dễ dự đoán. State transition nên có quy tắc rõ; API, storage và các tác vụ bên ngoài cần được quản lý riêng; kết quả bất đồng bộ phải được kiểm tra trước khi áp dụng để tránh response cũ hoặc thao tác lặp làm sai trạng thái.

Khi thiết kế một tương tác, hãy xác định ai sở hữu state, event nào được chấp nhận, transition nào hợp lệ và effect nào cần chạy. Kiểm thử cả reducer, tương tác người dùng và kết quả render sẽ giúp giao diện giữ được tính khai báo trong khi vẫn phản hồi chính xác với hành động thực tế.
