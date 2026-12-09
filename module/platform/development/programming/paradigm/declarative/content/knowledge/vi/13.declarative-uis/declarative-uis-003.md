# Kết xuất lại và đối chiếu mô tả mới với giao diện hiện tại

Trong giao diện khai báo, lập trình viên mô tả giao diện cần có dựa trên state và props. Khi dữ liệu thay đổi, chương trình tạo ra một mô tả giao diện mới. Framework đối chiếu mô tả mới với cấu trúc đã được tạo ở lần trước, xác định phần nào cần thêm, sửa, di chuyển hoặc loại bỏ, rồi áp dụng thay đổi lên giao diện đang hiển thị.

Quá trình này thường được gọi là **reconciliation**. Nó là cầu nối giữa mô tả khai báo và giao diện thực tế: lập trình viên nêu UI nên trông như thế nào ở trạng thái hiện tại; framework quyết định cách cập nhật cây component và các node giao diện để tiến gần tới mô tả đó.

Hiểu reconciliation giúp giải thích vì sao một lần render không đồng nghĩa với việc dựng lại toàn bộ DOM, vì sao **key** quan trọng trong danh sách, vì sao component có thể giữ hoặc mất state khi cấu trúc thay đổi, và vì sao side effect không nên được thực hiện ngay trong hàm render.

## 1. UI khai báo bắt đầu từ state

Trong cách tiếp cận khai báo, giao diện là kết quả của state và props:

\[
UI = render(state, props)
\]

Đây là mô hình khái niệm. Hàm render nhận dữ liệu hiện tại và trả về mô tả cấu trúc giao diện. Khi state thay đổi, framework gọi lại quá trình render để có mô tả mới.

Ví dụ một bộ đếm:

~~~jsx
function Counter() {
  const [count, setCount] = useState(0);

  return (
    <section>
      <p>Giá trị hiện tại: {count}</p>
      <button onClick={() => setCount(count + 1)}>
        Tăng
      </button>
    </section>
  );
}
~~~

Khi người dùng nhấn nút, state count được cập nhật. Lần render tiếp theo mô tả một đoạn văn có giá trị mới. Lập trình viên không cần tự tìm node văn bản rồi gọi API để thay nội dung; framework xử lý sự khác biệt giữa mô tả trước và sau.

Điều này khác với cách thao tác DOM trực tiếp:

~~~javascript
let count = 0;
const label = document.querySelector('#count');

document.querySelector('#increment').addEventListener('click', () => {
  count += 1;
  label.textContent = String(count);
});
~~~

Trong ví dụ imperative, mã lệnh chỉ rõ node nào cần tìm và thuộc tính nào cần sửa. Trong ví dụ khai báo, mã mô tả UI cho từng giá trị state; framework quản lý quá trình cập nhật.

Hai cách đều có thể tạo ra cùng giao diện. Khác biệt nằm ở nơi chịu trách nhiệm theo dõi trạng thái và tính toán thay đổi.

## 2. Render tạo mô tả mới, chưa nhất thiết thay đổi giao diện ngay

Trong nhiều framework, render là bước tính toán mô tả giao diện. Nó không nhất thiết ghi DOM ngay tại thời điểm hàm component chạy.

Một chu trình khái quát:

~~~text
State / props thay đổi
        |
        v
Framework lên lịch cập nhật
        |
        v
Render: tạo mô tả UI mới
        |
        v
Reconciliation: đối chiếu cây cũ và cây mới
        |
        v
Commit: áp dụng thay đổi cần thiết
        |
        v
Giao diện được cập nhật
~~~

Các framework có thể tổ chức nội bộ khác nhau. Một số dùng virtual DOM và thuật toán diff trên cây mô tả; một số theo dõi dependency hoặc signal để biết vùng giao diện nào cần tính lại; một số duy trì element/render tree riêng. Nhưng ý tưởng chung vẫn là tách việc tính toán giao diện khỏi việc áp dụng thay đổi lên nền tảng hiển thị.

### Render và commit là hai giai đoạn khác nhau

**Render phase** xác định component nào cần tính lại và tạo mô tả mới. Framework có thể hoãn, gộp hoặc chạy lại phần tính toán này tùy lịch cập nhật và cơ chế đồng thời.

**Commit phase** áp dụng các thay đổi đã được xác định lên DOM, native view hoặc nền tảng UI tương ứng. Những thao tác như cập nhật thuộc tính node, gắn node mới, gỡ node cũ và đồng bộ một số ref thường thuộc giai đoạn này.

Vì render có thể được gọi lại hoặc bị bỏ qua trước khi commit, không nên đặt side effect như gọi API, ghi dữ liệu hoặc đăng ký event listener trực tiếp trong thân hàm render. Các thao tác cần đồng bộ với vòng đời UI nên được đặt trong cơ chế effect/lifecycle phù hợp.

### Mô tả UI không phải lúc nào cũng là virtual DOM

Virtual DOM là một cách triển khai phổ biến: framework tạo cây đối tượng mô tả node, so sánh cây mới với cây trước rồi tạo các thao tác cập nhật. Tuy nhiên, “declarative UI” rộng hơn virtual DOM. Framework có thể dùng compiler, dependency tracking, retained tree hoặc cơ chế cập nhật theo signal.

Vì vậy, reconciliation là khái niệm về việc làm cho cấu trúc giao diện phù hợp với mô tả mới; virtual DOM chỉ là một trong những kỹ thuật để thực hiện việc đó.

## 3. Đối chiếu cây cũ và cây mới

Giả sử lần render trước tạo ra mô tả:

~~~jsx
<section>
  <h1>Đơn hàng</h1>
  <p>Trạng thái: Đang xử lý</p>
</section>
~~~

Sau khi state thay đổi, mô tả mới là:

~~~jsx
<section>
  <h1>Đơn hàng</h1>
  <p>Trạng thái: Đã giao</p>
</section>
~~~

Framework nhận thấy cấu trúc tổng thể không đổi. Chỉ nội dung text của đoạn p khác trước. Một implementation dùng virtual DOM có thể tạo một thao tác cập nhật text node tương ứng, thay vì xóa cả section rồi tạo lại từ đầu.

Ta có thể hình dung phép đối chiếu:

| Vị trí | Mô tả cũ | Mô tả mới | Thay đổi |
|---|---|---|---|
| Root | section | section | Giữ node |
| Child 1 | h1: Đơn hàng | h1: Đơn hàng | Không đổi |
| Child 2 | p: Đang xử lý | p: Đã giao | Cập nhật text |

Reconciliation thường cần trả lời:

- Node mới có cùng loại với node cũ không?
- Hai node có cùng identity không?
- Props hoặc attributes nào đã thay đổi?
- Child nào được giữ, thêm, xóa hoặc di chuyển?
- Component nào cần render lại?
- State và lifecycle của component nào cần được giữ hoặc khởi tạo lại?

Kết quả là một tập thay đổi cần commit. Chi tiết thuật toán phụ thuộc framework và không nhất thiết luôn là phép diff tổng quát giữa hai cây bất kỳ.

Trong mô hình virtual DOM, framework thường so sánh mô tả mới với cây mô tả đã lưu từ lần render trước. Nó không nhất thiết đọc lại toàn bộ DOM đang hiển thị rồi so sánh từng node với một bản dựng mới. Cách giữ thông tin cũ giúp framework biết component identity, state và quan hệ giữa các node. Nếu một thư viện bên ngoài tự ý sửa DOM mà framework đang quản lý, hai mô hình có thể lệch nhau; cần dùng API tích hợp hoặc vùng DOM được giao quyền quản lý riêng.

## 4. Identity quyết định component nào được giữ lại

Framework cần biết một node mới có phải là sự tiếp tục của node cũ hay là một node khác. Nếu identity được nhận diện đúng, framework có thể giữ state nội bộ, DOM node, focus và một số trạng thái nền tảng. Nếu identity thay đổi, component có thể bị unmount và tạo lại.

Trong nhiều framework component-based, identity thường phụ thuộc vào:

- Vị trí trong cây component.
- Loại element/component.
- Key nếu có.
- Quy tắc identity riêng của framework.

Ví dụ:

~~~jsx
function App({ showDetails }) {
  return (
    <main>
      {showDetails
        ? <DetailsPanel />
        : <SummaryPanel />}
    </main>
  );
}
~~~

Khi showDetails đổi từ false sang true, component ở vị trí đó đổi từ SummaryPanel thành DetailsPanel. Framework thường xem đây là một component khác: state nội bộ của SummaryPanel không tự chuyển sang DetailsPanel.

Nếu cùng loại component và cùng identity tiếp tục ở vị trí đó, state thường được giữ qua lần render.

### Cùng loại component có thể được giữ state

~~~jsx
function Profile({ user }) {
  return <ProfileForm user={user} />;
}
~~~

Khi prop user đổi từ người này sang người khác nhưng component ProfileForm vẫn ở cùng vị trí và có cùng identity, state nội bộ của form có thể được giữ. Nếu form có state draftName, giá trị nháp cũ có thể còn tồn tại.

Đó có thể là điều mong muốn nếu form là cùng một phiên làm việc, nhưng có thể là lỗi nếu mỗi user cần một phiên form độc lập. Khi identity nghiệp vụ đổi, cần biểu đạt điều đó bằng key hoặc chủ động reset state theo quy tắc rõ ràng.

## 5. Key trong danh sách: nối item cũ với item mới

Danh sách là nơi reconciliation dễ nhầm identity nhất. Giả sử danh sách người dùng:

~~~jsx
users.map(user => (
  <UserRow user={user} />
))
~~~

Nếu danh sách thay đổi thứ tự, framework cần xác định hàng nào tương ứng với user nào. Nếu chỉ dựa vào vị trí, item ở index 0 trước và sau có thể được coi là cùng một component dù thực chất là hai người khác nhau.

Nên gắn key ổn định theo identity dữ liệu:

~~~jsx
users.map(user => (
  <UserRow key={user.id} user={user} />
))
~~~

Key giúp framework đối chiếu item cũ và item mới theo định danh ổn định. Khi danh sách được sắp xếp lại, framework có thể giữ component tương ứng với từng user và cập nhật vị trí của chúng.

### Ví dụ khi thêm phần tử ở đầu danh sách

Danh sách cũ:

~~~text
Index 0 -> Alice
Index 1 -> Bình
Index 2 -> Chi
~~~

Danh sách mới:

~~~text
Index 0 -> An
Index 1 -> Alice
Index 2 -> Bình
Index 3 -> Chi
~~~

Nếu key là index, framework có thể ghép:

| Key cũ | Item cũ | Key mới | Item mới |
|---|---|---|---|
| 0 | Alice | 0 | An |
| 1 | Bình | 1 | Alice |
| 2 | Chi | 2 | Bình |

Các component cũ có thể bị gắn với dữ liệu mới theo vị trí, khiến state nội bộ như input đang nhập, trạng thái mở rộng hoặc lựa chọn bị chuyển sang sai hàng.

Nếu key là ID ổn định:

| Key | Item |
|---|---|
| user-1 | Alice |
| user-2 | Bình |
| user-3 | Chi |

Khi thêm An có ID riêng ở đầu, các key cũ vẫn giữ nguyên. Framework có thể nhận ra ba user cũ vẫn là các component cũ, chỉ có vị trí thay đổi.

### Không dùng random key

Nếu mỗi lần render tạo key mới:

~~~jsx
items.map(item => (
  <Row key={Math.random()} item={item} />
))
~~~

thì framework sẽ coi mỗi item là mới ở mỗi lần render. Component cũ bị loại bỏ và component mới được tạo lại. State nội bộ, focus hoặc nội dung đang nhập có thể mất; đồng thời chi phí tạo lại node tăng.

### Khi nào index key có thể chấp nhận?

Index key có thể đủ nếu danh sách thực sự tĩnh: thứ tự không đổi, không chèn/xóa giữa danh sách và item không mang state nội bộ cần gắn với identity. Nếu có thể thêm, xóa, sắp xếp hoặc lọc item, nên dùng khóa ổn định từ dữ liệu.

Key cần duy nhất trong phạm vi danh sách anh em (siblings), không nhất thiết duy nhất trên toàn ứng dụng. Key cũng là gợi ý cho reconciliation, không phải prop nghiệp vụ tự động được truyền vào component con trong mọi framework.

## 6. Thêm, xóa, di chuyển và đổi loại node

Khi mô tả mới khác mô tả cũ, reconciliation có thể tạo ra một số dạng thay đổi:

| Thay đổi trong mô tả | Hành động khái quát |
|---|---|
| Có node mới | Mount/insert node |
| Node cũ không còn | Unmount/remove node |
| Cùng identity, props đổi | Giữ node và cập nhật phần cần thiết |
| Item đổi vị trí nhưng key giữ nguyên | Di chuyển hoặc sắp xếp lại node theo cơ chế framework |
| Type hoặc key đổi | Thường tạo identity mới, loại node cũ và mount node mới |
| Child chuyển từ có sang không | Gỡ subtree tương ứng |

Ví dụ conditional rendering:

~~~jsx
function StatusMessage({ error }) {
  return (
    <div>
      {error
        ? <p className='error'>Không thể tải dữ liệu</p>
        : <p className='success'>Đã tải dữ liệu</p>}
    </div>
  );
}
~~~

Khi error đổi, node p có thể được thay bằng một node p khác tùy identity và cấu trúc mô tả. Nếu hai nhánh dùng cùng loại element ở cùng vị trí, framework có thể giữ element và cập nhật props/text; nếu khác loại hoặc key, component có thể bị tạo lại.

Không nên dựa vào chi tiết tối ưu nội bộ để lưu state nghiệp vụ. State cần được đặt ở component hoặc store có identity phù hợp, thay vì phụ thuộc vào việc framework tình cờ giữ một node.

## 7. State update không đồng nghĩa một lần cập nhật DOM

Một sự kiện có thể tạo nhiều state update. Framework có thể batch các update để tránh render/commit nhiều lần liên tiếp.

Ví dụ:

~~~jsx
function Example() {
  const [count, setCount] = useState(0);
  const [label, setLabel] = useState('Ban đầu');

  function handleClick() {
    setCount(count + 1);
    setLabel('Đã nhấn');
  }

  return (
    <button onClick={handleClick}>
      {label}: {count}
    </button>
  );
}
~~~

Framework có thể gộp hai cập nhật state thành một lần render/commit. Vì vậy, không nên giả định mỗi lệnh setState tạo ra một lần cập nhật giao diện độc lập.

Nếu giá trị mới phụ thuộc vào giá trị state trước đó, functional update thường rõ ràng và an toàn hơn:

~~~jsx
setCount(previous => previous + 1);
setCount(previous => previous + 1);
~~~

Trong framework có cơ chế queue update, hai hàm cập nhật được áp dụng tuần tự lên state trước đó, cho kết quả tăng hai đơn vị. Cách viết dựa trên closure:

~~~jsx
setCount(count + 1);
setCount(count + 1);
~~~

có thể chỉ yêu cầu cùng một giá trị mới nếu cả hai lệnh đọc cùng snapshot count. Chi tiết batching và scheduling khác nhau giữa framework; hãy dùng API state update theo hợp đồng của framework đang sử dụng.

### State là snapshot cho một lần render

Trong mô hình component function như React, biến state mà hàm render nhìn thấy thuộc về lần render đó. Gọi setter yêu cầu framework cập nhật state và render lại; nó không biến biến local hiện tại thành giá trị mới ngay lập tức.

~~~jsx
function Counter() {
  const [count, setCount] = useState(0);

  function handleClick() {
    setCount(count + 1);
    console.log(count);
  }

  return <button onClick={handleClick}>{count}</button>;
}
~~~

Trong handler này, log thường đọc snapshot count của render đã tạo handler, không phải giá trị mới vừa yêu cầu. Hiểu snapshot giúp tránh đọc state ngay sau setter rồi cho rằng UI hoặc biến local đã đổi tức thì.

## 8. Vì sao render cần thuần và có thể lặp lại?

Framework có thể gọi render nhiều lần để tính toán, kiểm tra, xử lý cập nhật đồng thời hoặc bỏ một kết quả render chưa commit. Vì vậy, render nên là phép tính thuần theo state và props:

~~~jsx
function Greeting({ name }) {
  return <h1>Xin chào, {name}</h1>;
}
~~~

Với cùng input, render nên tạo mô tả tương đương và không tự thay đổi hệ thống bên ngoài.

Ví dụ không phù hợp:

~~~jsx
function BadComponent({ orderId }) {
  fetch('/api/orders/' + orderId);
  document.title = 'Đơn hàng';
  return <h1>Đơn hàng</h1>;
}
~~~

Nếu render được gọi nhiều lần, request có thể bị gửi lặp và document title bị thay đổi trong giai đoạn tính toán. Một render bị bỏ không nên để lại tác dụng phụ.

Các tác vụ như gọi API, đăng ký subscription, tạo timer hoặc đồng bộ với hệ thống bên ngoài cần được đặt trong event handler hoặc effect/lifecycle phù hợp. Cần chọn nơi dựa trên nguyên nhân của tác vụ:

- Hành động do người dùng kích hoạt, như gửi form, thường thuộc event handler.
- Đồng bộ hóa với một hệ thống bên ngoài theo state/props, như subscribe một channel, thường thuộc effect/lifecycle.
- Tính giá trị có thể suy ra từ props/state nên thực hiện trong render hoặc selector/memoization, không cần effect riêng nếu không có side effect.

## 9. Effects và cleanup sau khi giao diện commit

Effect cho phép component đồng bộ với hệ thống bên ngoài sau khi UI đã được commit. Ví dụ, một component cần đăng ký theo dõi trạng thái của một phòng chat:

~~~jsx
function ChatRoom({ roomId }) {
  useEffect(() => {
    const connection = connectToRoom(roomId);
    connection.open();

    return () => {
      connection.close();
    };
  }, [roomId]);

  return <p>Phòng: {roomId}</p>;
}
~~~

Khi roomId thay đổi, framework chạy cleanup của effect cũ rồi chạy effect mới theo hợp đồng của framework. Khi component unmount, cleanup giúp giải phóng subscription hoặc tài nguyên.

Effect không phải nơi mặc định để tính mọi dữ liệu dẫn xuất. Ví dụ:

~~~jsx
const fullName = firstName + ' ' + lastName;
~~~

thường nên được tính trực tiếp trong render thay vì copy vào state rồi đồng bộ bằng effect. Nếu lưu cùng một dữ liệu ở nhiều state riêng, chúng có thể lệch nhau.

### Dependency phải phản ánh dữ liệu effect sử dụng

Nếu effect đọc roomId nhưng không khai báo đúng dependency, effect có thể tiếp tục dùng giá trị cũ. Ngược lại, dependency thay đổi liên tục có thể làm effect cleanup và chạy lại quá thường xuyên.

Khi thiết kế effect, cần xác định:

- Hệ thống bên ngoài nào đang được đồng bộ?
- Effect cần những giá trị nào?
- Khi nào phải hủy hoặc thay thế subscription?
- Cleanup có an toàn khi chạy nhiều lần không?
- Nếu request cũ hoàn tất sau request mới, làm sao tránh ghi dữ liệu lỗi thời?

Reconciliation của UI và reconciliation của hệ thống bên ngoài có liên quan nhưng không giống nhau. UI framework đối chiếu mô tả giao diện; effect/controller đồng bộ side effect với các hệ thống ngoài.

## 10. Tối ưu: render lại không nhất thiết cập nhật DOM

Một component có thể render lại nhưng kết quả mô tả không thay đổi. Framework có thể nhận ra không có mutation cần thiết và không ghi DOM cho phần đó.

Ví dụ:

~~~jsx
function ProductCard({ product }) {
  return (
    <article>
      <h2>{product.name}</h2>
      <p>{product.price}</p>
    </article>
  );
}
~~~

Nếu ProductCard render lại với cùng name và price, framework có thể không cần cập nhật text node. Nhưng bản thân quá trình render và so sánh vẫn có chi phí.

### Render cost và commit cost

Hai loại chi phí nên được phân biệt:

- **Render cost:** chạy hàm component, tính toán dữ liệu, tạo mô tả node và reconciliation.
- **Commit cost:** áp dụng mutation lên DOM/native UI, đồng bộ layout/paint hoặc cập nhật platform view.

Một giao diện có thể render nhiều nhưng commit ít; cũng có thể render ít nhưng commit một thay đổi nặng như đo layout, tạo nhiều node hoặc kích hoạt công việc nền tảng.

### Memoization

Memoization lưu kết quả tính toán hoặc bỏ qua render khi input không đổi theo một quy tắc so sánh.

~~~jsx
const visibleProducts = useMemo(
  () => products.filter(product => product.active),
  [products]
);
~~~

Ở đây danh sách được lọc lại khi tham chiếu products thay đổi theo quy tắc dependency của framework. Memoization hữu ích khi phép tính tốn kém hoặc identity ổn định có lợi cho component con.

Không nên thêm memoization ở mọi nơi. Nó cũng có chi phí lưu cache, so sánh dependency và làm code phức tạp hơn. Hãy đo trước khi tối ưu.

### Structural sharing và cập nhật bất biến

Khi state là object hoặc array, nên tạo giá trị mới thay vì sửa trực tiếp object cũ:

~~~jsx
setUser(previous => ({
  ...previous,
  displayName: 'An'
}));
~~~

Tham chiếu mới giúp framework và các công cụ memoization nhận diện phần state đã thay đổi. Structural sharing giữ lại tham chiếu của các nhánh không đổi để tránh tạo lại toàn bộ cấu trúc.

Nếu sửa trực tiếp:

~~~javascript
user.displayName = 'An';
setUser(user);
~~~

thì tham chiếu object có thể vẫn như cũ. Một số cơ chế so sánh identity có thể không nhận ra thay đổi hoặc memoized child không được cập nhật như mong đợi. Quy tắc cụ thể phụ thuộc framework, nhưng immutable update thường tạo hợp đồng dễ dự đoán hơn.

## 11. Reconciliation không thay thế việc thiết kế state tốt

Nếu state được mô hình hóa dư thừa, UI dễ rơi vào trạng thái mâu thuẫn. Ví dụ lưu cả danh sách products và danh sách visibleProducts trong state:

~~~jsx
const [products, setProducts] = useState([]);
const [visibleProducts, setVisibleProducts] = useState([]);
~~~

Mỗi lần products hoặc bộ lọc thay đổi, ứng dụng phải đồng bộ hai state. Nếu một nhánh quên cập nhật visibleProducts, UI hiển thị dữ liệu cũ.

Nếu visibleProducts chỉ là kết quả lọc từ products và filter, hãy suy ra:

~~~jsx
const visibleProducts = products.filter(matchesFilter);
~~~

Chỉ lưu state độc lập khi nó thực sự có vòng đời riêng. Một state model gọn giúp render xác định và reconciliation dễ dự đoán.

### State nên nằm ở đâu?

State nên được đặt ở component hoặc store có phạm vi sở hữu phù hợp:

- State chỉ dùng trong một component: local state.
- State dùng chung giữa nhiều component anh em: nâng lên component cha chung.
- State dùng rộng trong một vùng ứng dụng: context hoặc store phù hợp.
- State đến từ server: quản lý cache, trạng thái tải và đồng bộ theo API riêng.

Không nên nâng mọi state lên global store. Phạm vi state càng rộng, thay đổi của nó càng có khả năng kích hoạt nhiều phần giao diện tính lại.

## 12. Input có trạng thái và vấn đề giữ focus

Một input có thể được điều khiển bởi state:

~~~jsx
function SearchBox() {
  const [query, setQuery] = useState('');

  return (
    <input
      value={query}
      onChange={event => setQuery(event.target.value)}
    />
  );
}
~~~

State query là nguồn giá trị của input. Khi người dùng nhập, event cập nhật state; render mới mô tả giá trị input; commit đồng bộ giá trị lên DOM.

Nếu reconciliation liên tục thay input bằng một node mới do key ngẫu nhiên hoặc component type thay đổi, focus và vị trí con trỏ có thể bị mất. Nếu input giữ identity, framework thường có thể giữ DOM node và trạng thái tương tác tốt hơn.

### Controlled và uncontrolled

- Controlled input lấy giá trị từ state của ứng dụng; thay đổi đi qua event và state update.
- Uncontrolled input để DOM giữ giá trị hiện tại; ứng dụng đọc giá trị khi cần thông qua ref hoặc form submission.

Chọn mô hình theo yêu cầu. Controlled phù hợp khi cần validation tức thời, đồng bộ với state hoặc điều khiển UI theo giá trị. Uncontrolled có thể đơn giản hơn cho form ít cần đồng bộ từng lần nhập.

Reconciliation phải tôn trọng identity của input; nhưng việc giữ selection/caret còn phụ thuộc loại cập nhật và cách framework đồng bộ thuộc tính DOM.

## 13. Reconciliation và các mô hình cập nhật khác

Declarative UI không phải mô hình duy nhất. Một số cách tiếp cận:

| Mô hình | Cách cập nhật | Điểm mạnh | Điều cần chú ý |
|---|---|---|---|
| DOM imperative | Mã gọi trực tiếp API thay node/attribute | Kiểm soát cụ thể từng thao tác | Người viết tự quản lý trạng thái và đồng bộ |
| Virtual DOM reconciliation | Tạo cây mô tả mới, đối chiếu với cây trước | Mô tả UI theo state, tối ưu mutation | Diff và component identity có chi phí |
| Fine-grained reactivity | Theo dõi dependency, cập nhật đúng vùng phụ thuộc | Có thể tránh render lại cây lớn | Cần hiểu dependency và tracking |
| Retained-mode UI tree | Giữ cây phần tử và cập nhật node theo state | Tích hợp layout/paint và lifecycle của platform | Quy tắc identity và lifecycle tùy framework |

Các mô hình có thể kết hợp. Một framework có thể dùng compiler để tạo dependency tracking, retained tree để giữ node và một bước reconciliation cho một số cấu trúc.

Điểm chung của UI khai báo là mô tả giao diện dựa trên dữ liệu, sau đó runtime quản lý quá trình cập nhật.

## 14. Lỗi thường gặp khi hiểu sai reconciliation

### Nghĩ rằng mọi lần render đều tạo lại toàn bộ DOM

Render thường tạo mô tả mới. Framework đối chiếu và chỉ commit những thay đổi cần thiết theo thuật toán của nó. Tạo lại toàn bộ DOM không phải ý nghĩa mặc định của declarative rendering.

### Nghĩ rằng component không render thì DOM chắc chắn không đổi

Một số cập nhật có thể đến từ component cha, framework, browser hoặc hệ thống bên ngoài. Ngoài ra, render và commit là các giai đoạn khác nhau; cần đo và quan sát đúng nơi.

### Dùng index hoặc random làm key

Index có thể làm identity lệch khi danh sách chèn/xóa/sắp xếp. Random key khiến component bị coi là mới qua mỗi render. Nên dùng khóa ổn định theo dữ liệu.

### Đặt side effect trong render

Render có thể chạy lại hoặc không commit. Side effect trong render dễ bị lặp và tạo trạng thái ngoài giao diện không đồng bộ.

### Lưu dữ liệu dẫn xuất thành state riêng

Nhiều bản sao dữ liệu cần đồng bộ làm tăng nguy cơ state mâu thuẫn. Hãy suy ra dữ liệu nếu nó có thể tính trực tiếp từ state hiện có.

### Dùng memoization để chữa mọi vấn đề

Memoization không thay thế state model tốt, key ổn định hoặc thuật toán hiệu quả. Hãy xác định chi phí thực tế trước khi thêm cache.

## 15. Kiểm thử reconciliation và hành vi giao diện

Kiểm thử UI nên tập trung vào hành vi người dùng quan sát được, đồng thời kiểm tra các trường hợp identity và lifecycle quan trọng.

### Bộ tình huống cơ bản

| Tình huống | Điều cần xác nhận |
|---|---|
| State đổi một giá trị text | UI hiển thị nội dung mới |
| State không đổi | Không phát sinh mutation không cần thiết nếu framework bảo đảm |
| Component cùng identity render lại | State nội bộ được giữ theo hợp đồng |
| Component type hoặc key đổi | State cũ được reset khi identity mới được tạo |
| Danh sách thêm item ở đầu | State của item cũ vẫn gắn với đúng key |
| Danh sách sắp xếp lại | Nội dung, focus và state đi theo identity item |
| Item bị xóa | Component tương ứng được unmount và cleanup chạy |
| Effect dependency đổi | Cleanup cũ và setup mới diễn ra đúng |
| Input cập nhật | Giá trị, focus và caret hoạt động đúng |
| Render bị gọi nhiều lần | Không có side effect lặp từ render |

### Kiểm thử ở các tầng

- **Unit test:** kiểm tra hàm render/selector hoặc logic tạo view model.
- **Component test:** render component, phát event và xác nhận nội dung/attributes.
- **Integration test:** kiểm tra nhiều component cùng state store, routing và data loading.
- **End-to-end test:** kiểm tra thao tác người dùng, focus, keyboard, navigation và hành vi trình duyệt.
- **Performance profiling:** đo render duration, commit duration, số component render và các thao tác layout/paint đáng kể.

Không nên kiểm thử bằng cách phụ thuộc quá sâu vào cấu trúc nội bộ của virtual DOM. Ưu tiên kiểm tra giao diện và hành vi theo hợp đồng công khai; dùng profiler hoặc công cụ framework khi cần chẩn đoán hiệu năng.

## 16. Quy trình phân tích một lần UI cập nhật

Khi một giao diện không cập nhật như mong muốn hoặc bị render quá nhiều, hãy lần lượt kiểm tra:

1. State hoặc props nào đã thay đổi?
2. Giá trị mới có thực sự khác theo quy tắc so sánh của framework không?
3. Component nào được lên lịch render?
4. Mô tả mới có khác mô tả cũ ở node, type, props hoặc children nào?
5. Key và component identity có ổn định không?
6. Framework có commit mutation nào không?
7. Effect nào chạy lại do dependency thay đổi?
8. Có state dẫn xuất bị lưu trùng và đồng bộ sai không?
9. Có side effect trong render hoặc event handler bị đăng ký lặp không?
10. Profiler cho thấy chi phí nằm ở render, commit, layout hay công việc bên ngoài?

Quy trình này giúp tách lỗi state, lỗi identity, lỗi reconciliation và lỗi side effect thay vì chỉ thêm memoization hoặc buộc component render lại.

## Kết luận

Trong UI khai báo, state và props tạo ra mô tả giao diện mới. Reconciliation đối chiếu mô tả đó với cấu trúc đã có để xác định node/component nào được giữ, cập nhật, thêm, di chuyển hoặc loại bỏ; commit mới áp dụng thay đổi lên giao diện thực tế. Identity và key giúp framework nối item cũ với item mới, đặc biệt trong danh sách. Render nên thuần vì có thể được gọi lại hoặc không commit; side effect thuộc event handler hoặc effect/lifecycle phù hợp. Khi state được mô hình hóa gọn, key ổn định và các giai đoạn render/reconcile/commit được hiểu đúng, giao diện sẽ dễ dự đoán, kiểm thử và tối ưu hơn.
