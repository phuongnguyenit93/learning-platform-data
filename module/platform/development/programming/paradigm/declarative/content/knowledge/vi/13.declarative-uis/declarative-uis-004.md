# Danh tính thành phần, khóa ổn định và bảo toàn trạng thái

## 1. Vì sao giao diện khai báo cần danh tính ổn định?

Trong giao diện khai báo, ứng dụng mô tả cây giao diện cần hiển thị dựa trên dữ liệu và trạng thái hiện tại. Khi dữ liệu thay đổi, framework tính toán cây mới rồi so sánh với cây trước đó để cập nhật giao diện thật.

Ví dụ một danh sách công việc:

~~~jsx
function TaskList({ tasks }) {
  return (
    <ul>
      {tasks.map(task => (
        <TaskRow task={task} />
      ))}
    </ul>
  );
}
~~~

Nếu danh sách chỉ thêm một hàng ở cuối, framework có thể dễ dàng nhận ra phần lớn hàng cũ vẫn còn. Nhưng khi người dùng sắp xếp lại, lọc, chèn hoặc xóa ở giữa danh sách, framework cần xác định hàng nào trong cây mới tương ứng với hàng nào trong cây cũ.

Nếu nhận diện sai, trạng thái gắn với một thành phần có thể bị chuyển sang dữ liệu khác. Ví dụ, người dùng đang nhập ghi chú cho công việc A; sau khi danh sách được sắp xếp, ô nhập vẫn giữ nội dung cũ nhưng lại xuất hiện ở hàng công việc B. Giao diện có thể trông hợp lệ trong khi trạng thái bên trong đã gắn sai đối tượng.

Danh tính thành phần (component identity) và khóa ổn định (stable key) giúp framework nhận biết một phần tử giao diện qua nhiều lần render. Chúng là nền tảng để bảo toàn trạng thái, focus, nội dung nhập, animation và các tài nguyên gắn với vòng đời của thành phần.

## 2. Phân biệt danh tính dữ liệu, danh tính thành phần và vị trí hiển thị

Ba khái niệm thường bị nhầm lẫn:

- **Danh tính dữ liệu:** đối tượng nghiệp vụ nào đang được biểu diễn, ví dụ task có ID là T-42.
- **Danh tính thành phần:** instance giao diện nào đang sở hữu state, effect, focus hoặc vòng đời.
- **Vị trí hiển thị:** phần tử đang đứng ở vị trí thứ mấy trong danh sách hoặc ở nhánh nào của cây giao diện.

Vị trí có thể thay đổi mà danh tính dữ liệu không đổi. Task T-42 có thể chuyển từ hàng thứ hai lên hàng đầu sau khi sắp xếp. Nếu framework dùng vị trí làm dấu hiệu nhận dạng duy nhất, state có nguy cơ gắn với hàng cũ ở vị trí đó thay vì task T-42.

Một khóa tốt thường được lấy từ danh tính dữ liệu ổn định. Nó cho framework biết phần tử giao diện đại diện cho cùng một đối tượng qua các lần render, dù thứ tự hoặc dữ liệu hiển thị thay đổi.

Không phải mọi thành phần đều cần một khóa do người dùng chỉ định. Thành phần đơn lẻ ở một vị trí cố định trong cây có thể được nhận diện bằng cấu trúc cha, vị trí và loại thành phần. Khóa trở nên đặc biệt quan trọng ở các tập hợp phần tử có thể thay đổi thứ tự hoặc thành viên.

## 3. Framework đối chiếu cây giao diện như thế nào?

Một mô hình khái quát:

~~~text
State + Data
    |
    v
Render cây giao diện mới
    |
    v
Đối chiếu cây cũ và cây mới
    |
    +--> Giữ lại thành phần có cùng identity
    |
    +--> Cập nhật props của thành phần được giữ
    |
    +--> Di chuyển hoặc sắp xếp lại phần tử
    |
    +--> Tạo thành phần mới
    |
    +--> Gỡ thành phần không còn tồn tại
    |
    v
Commit thay đổi lên giao diện thật
~~~

Đây là mô hình khái niệm; thuật toán cụ thể khác nhau giữa React, Vue, Flutter, SwiftUI, Jetpack Compose và các framework khác. Điểm chung là framework cần một quy tắc để xác định phần tử mới có tiếp tục đại diện cho cùng một thực thể giao diện hay không.

Khi framework nhận ra cùng một thành phần, nó có thể giữ state và cập nhật dữ liệu đầu vào. Khi nhận ra thành phần đã biến mất hoặc identity đã đổi, framework có thể gỡ instance cũ, giải phóng tài nguyên và tạo instance mới.

## 4. Identity trong React: loại thành phần, vị trí và key

Trong React, state được gắn với vị trí của component trong render tree. Loại element và key tham gia xác định vị trí logic đó. Với các phần tử anh em trong cùng một danh sách, key giúp React ghép phần tử mới với phần tử cũ đúng cách.

Ví dụ:

~~~jsx
function TaskList({ tasks }) {
  return (
    <ul>
      {tasks.map(task => (
        <TaskRow key={task.id} task={task} />
      ))}
    </ul>
  );
}
~~~

Nếu task T-42 vẫn còn trong danh sách và key vẫn là T-42, React có thể giữ instance TaskRow tương ứng khi task chuyển vị trí. Props task được cập nhật theo dữ liệu mới, trong khi state cục bộ của thành phần được bảo toàn.

Có ba quy tắc quan trọng:

1. **Cùng loại element:** một component TaskRow được đối chiếu với component TaskRow cùng vị trí logic. Nếu loại component thay đổi, React thường gỡ cây con cũ và tạo cây mới.
2. **Cùng key trong phạm vi anh em:** key ổn định giúp React nhận ra phần tử nào tiếp tục tồn tại dù thứ tự thay đổi.
3. **Cùng ngữ cảnh cha:** key không phải ID toàn cục. Chuyển một component sang một parent khác thường tạo một vị trí identity khác; state không tự chuyển theo key giữa hai parent.

Không nên hiểu key như một thuộc tính dữ liệu được gắn vào DOM. Key là thông tin dành cho quá trình đối chiếu của React.

## 5. Vì sao dùng array index làm key dễ gây lỗi?

Ví dụ không ổn định:

~~~jsx
function TaskList({ tasks }) {
  return (
    <ul>
      {tasks.map((task, index) => (
        <TaskRow key={index} task={task} />
      ))}
    </ul>
  );
}
~~~

Giả sử danh sách ban đầu:

| Vị trí | Key | Task |
| ---: | ---: | --- |
| 0 | 0 | T-10 |
| 1 | 1 | T-20 |
| 2 | 2 | T-30 |

Người dùng mở rộng hàng T-20 và nhập ghi chú cục bộ. Sau đó T-10 bị xóa. Danh sách mới:

| Vị trí | Key | Task |
| ---: | ---: | --- |
| 0 | 0 | T-20 |
| 1 | 1 | T-30 |

React nhìn thấy key 0 vẫn tồn tại và có thể giữ instance trước đó ở vị trí 0. Nhưng instance đó trước đây đại diện cho T-10, nay nhận props T-20. State cục bộ từng thuộc về T-10 có thể xuất hiện trên T-20. Tương tự, state của T-20 có thể bị gắn sang T-30.

Index chỉ an toàn khi vị trí là identity thực sự và danh sách không thể chèn, xóa, lọc hoặc sắp xếp lại theo cách làm thay đổi vị trí của phần tử. Ví dụ một danh sách cố định, bất biến thứ tự và không có thao tác thêm/xóa có thể dùng index, nhưng dùng ID ổn định thường dễ bảo trì hơn.

## 6. Dùng ID nghiệp vụ ổn định

Nếu mỗi bản ghi có một ID ổn định, hãy dùng ID đó làm key:

~~~jsx
function TaskList({ tasks }) {
  return (
    <ul>
      {tasks.map(task => (
        <TaskRow key={task.id} task={task} />
      ))}
    </ul>
  );
}
~~~

Khi danh sách được sắp xếp, lọc hoặc chèn phần tử mới, key vẫn gắn với cùng task. Framework có thể nhận ra phần tử được di chuyển thay vì nhầm nó với một phần tử khác ở vị trí cũ.

Một key ổn định nên có các đặc điểm:

- Duy nhất trong tập hợp anh em được render.
- Không đổi giữa các lần render của cùng một đối tượng.
- Không phụ thuộc thứ tự hiện tại của mảng.
- Không được tạo ngẫu nhiên lại trong mỗi lần render.
- Không đổi chỉ vì một thuộc tính hiển thị như tên hoặc trạng thái được sửa.

Nếu ID chỉ duy nhất trong một tenant hoặc một nguồn dữ liệu, cần thêm namespace phù hợp. Ví dụ hai nguồn đều có bản ghi ID 17 thì key có thể là cặp source và record ID.

## 7. Key phải duy nhất trong phạm vi anh em, không cần toàn ứng dụng

Trong React, hai phần tử có cùng key trong cùng một danh sách anh em sẽ gây cảnh báo và khiến quá trình đối chiếu không còn rõ ràng. Tuy nhiên, cùng một key có thể được dùng ở hai danh sách độc lập dưới hai parent khác nhau.

Ví dụ:

~~~jsx
<section>
  <ActiveTasks>
    {activeTasks.map(task => (
      <TaskRow key={task.id} task={task} />
    ))}
  </ActiveTasks>

  <ArchivedTasks>
    {archivedTasks.map(task => (
      <TaskRow key={task.id} task={task} />
    ))}
  </ArchivedTasks>
</section>
~~~

Mỗi danh sách có phạm vi anh em riêng. Nếu một task có thể xuất hiện đồng thời trong hai danh sách, state của hai hàng vẫn là hai instance khác nhau vì chúng nằm dưới hai parent khác nhau.

Nếu một phần tử được render trong cùng một mảng từ nhiều nguồn, key phải phân biệt được các bản ghi. Có thể tạo khóa ghép:

~~~jsx
<Row
  key={record.source + ":" + record.id}
  record={record}
/>
~~~

Khóa ghép cần tránh va chạm do ký tự phân cách có thể xuất hiện trong dữ liệu. Với ID phức tạp, nên dùng một quy tắc mã hóa hoặc namespace rõ ràng thay vì nối chuỗi tùy tiện.

## 8. Key không phải prop: truyền ID riêng nếu component cần dùng

Trong React, key là thuộc tính đặc biệt của element và không được chuyển thành prop thông thường của component. Nếu TaskRow cần biết ID để gọi API hoặc cập nhật state bên ngoài, hãy truyền ID riêng:

~~~jsx
{tasks.map(task => (
  <TaskRow
    key={task.id}
    taskId={task.id}
    task={task}
  />
))}
~~~

Component nhận taskId như prop bình thường. Không nên đọc props.key để lấy ID; giá trị đó không được cung cấp như một prop thông thường.

Tách key và prop ID giúp rõ hai trách nhiệm:

- key phục vụ reconciliation.
- taskId phục vụ logic nghiệp vụ.

Hai giá trị có thể cùng lấy từ một ID dữ liệu, nhưng không nên nhầm vai trò của chúng.

## 9. Cùng key nhưng khác component type vẫn có thể reset state

Key không phải yếu tố duy nhất quyết định identity. Loại component cũng quan trọng.

~~~jsx
function Screen({ mode, record }) {
  if (mode === "edit") {
    return <Editor key={record.id} record={record} />;
  }

  return <Preview key={record.id} record={record} />;
}
~~~

Khi mode đổi từ edit sang preview, component type đổi từ Editor sang Preview. Dù key có cùng giá trị, React không xem hai component type khác nhau là cùng một instance state. Cây cũ bị thay bằng cây mới.

Điều này thường đúng với ý định: state nhập liệu của Editor không nên tự biến thành state của Preview. Khi thiết kế giao diện, hãy xác định component nào cần giữ state khi chuyển chế độ và component nào cần được khởi tạo lại.

## 10. Thay key có chủ ý để reset state

Đổi key có thể yêu cầu React tạo một instance mới. Đây là kỹ thuật hữu ích khi một component cần state mới hoàn toàn cho một đối tượng khác.

~~~jsx
function DocumentScreen({ document }) {
  return (
    <DocumentEditor
      key={document.id}
      document={document}
    />
  );
}
~~~

Khi document.id đổi, DocumentEditor được xem là instance khác. State cục bộ như nội dung draft, trạng thái mở panel hoặc lỗi validation sẽ được khởi tạo lại theo component mới.

Đây là lựa chọn rõ ràng hơn việc tự viết nhiều effect để xóa từng state khi ID thay đổi. Tuy nhiên, nếu người dùng cần giữ draft khi chuyển qua lại giữa các tài liệu, state nên được lưu bên ngoài component và lập chỉ mục theo document ID.

### Không tạo key mới ở mỗi lần render

Không nên:

~~~jsx
<DocumentEditor
  key={Math.random()}
  document={document}
/>
~~~

Mỗi render tạo key mới, khiến React gỡ component cũ và tạo component mới. State bị reset, effect cleanup và chạy lại, input có thể mất focus và công việc khởi tạo bị lặp.

Tương tự, không dùng timestamp hiện tại hoặc UUID được tạo trực tiếp trong biểu thức render làm key cho một phần tử vốn vẫn là cùng một đối tượng.

## 11. Stable key không đồng nghĩa state luôn được giữ

Key ổn định giúp framework nhận diện cùng phần tử khi phần tử vẫn tham gia cây render ở một vị trí cấu trúc tương thích. Nó không phải kho lưu trữ state lâu dài.

Nếu một hàng bị lọc khỏi cây, component có thể bị unmount. Khi nó xuất hiện lại sau đó với cùng key, framework thường tạo instance mới và state cục bộ đã mất.

Ví dụ:

~~~jsx
const visibleTasks = tasks.filter(task => task.visible);

return visibleTasks.map(task => (
  <TaskRow key={task.id} task={task} />
));
~~~

Khi task.visible chuyển thành false, TaskRow bị gỡ khỏi cây. Khi chuyển lại true, component được tạo lại. Key vẫn ổn định nhưng không giữ state qua khoảng thời gian component không tồn tại.

Nếu state cần tồn tại qua thao tác lọc, chuyển tab hoặc rời màn hình, hãy đưa state lên parent còn sống, vào store hoặc cache được lập chỉ mục theo ID nghiệp vụ.

## 12. State cục bộ và state gắn với dữ liệu

Không phải mọi state đều nên nằm trong component:

| Loại state | Ví dụ | Nơi lưu phù hợp |
| --- | --- | --- |
| State tạm của một instance | Tooltip đang mở, animation đang chạy | Local component state |
| State theo bản ghi | Draft, đánh dấu hoàn thành, ghi chú của task | Store hoặc parent map theo task ID nếu cần tồn tại khi unmount |
| State chia sẻ giữa màn hình | Bộ lọc, lựa chọn workspace | Parent chung, URL hoặc app-level store |
| State từ server | Nội dung task, quyền truy cập, phiên bản | Server/cache dữ liệu có cơ chế đồng bộ |
| State cần khôi phục | Bản nháp qua refresh hoặc đóng trình duyệt | Storage hoặc backend theo chính sách |

Stable key giải quyết việc gắn local state với instance đang tồn tại. Nó không thay thế chiến lược lưu trữ cho state cần sống lâu hơn vòng đời của component.

## 13. Ví dụ lỗi state khi reorder một danh sách

Một hàng có thể chứa state cục bộ:

~~~jsx
function TaskRow({ task }) {
  const [note, setNote] = React.useState("");
  const [expanded, setExpanded] = React.useState(false);

  return (
    <li>
      <button onClick={() => setExpanded(value => !value)}>
        {task.title}
      </button>
      {expanded && (
        <input
          value={note}
          onChange={event => setNote(event.target.value)}
          placeholder="Ghi chú riêng"
        />
      )}
    </li>
  );
}
~~~

Nếu list dùng index làm key và được sắp xếp lại theo tiêu đề, note và expanded có thể đi theo vị trí. Nếu list dùng task.id làm key, state tiếp tục đi theo đúng task khi phần tử di chuyển trong cùng danh sách.

~~~jsx
function TaskList({ tasks }) {
  return (
    <ul>
      {tasks.map(task => (
        <TaskRow key={task.id} task={task} />
      ))}
    </ul>
  );
}
~~~

Nếu note là dữ liệu người dùng cần lưu lâu dài, vẫn nên lưu nó theo task ID trong model hoặc store. Local state phù hợp cho tương tác tạm thời; dữ liệu nghiệp vụ cần có vòng đời rõ ràng và cơ chế lưu phù hợp.

## 14. Controlled input và uncontrolled input

Controlled input lấy giá trị từ state hoặc model bên ngoài:

~~~jsx
function TaskTitle({ task, onChange }) {
  return (
    <input
      value={task.title}
      onChange={event => onChange(task.id, event.target.value)}
    />
  );
}
~~~

Giá trị hiển thị được xác định bởi dữ liệu của task. Khi reorder với key sai, input có thể vẫn hiển thị đúng tiêu đề nếu parent cập nhật value chính xác, nhưng focus, selection, trạng thái component con hoặc dữ liệu local khác vẫn có thể bị gắn sai.

Uncontrolled input giữ giá trị chủ yếu trong DOM:

~~~jsx
function TaskNote() {
  return <input defaultValue="" placeholder="Ghi chú" />;
}
~~~

Nếu React tái sử dụng DOM node cho một task khác do key không ổn định, nội dung người dùng nhập có thể vẫn nằm ở node đó và xuất hiện dưới hàng dữ liệu mới.

Controlled input giúp model là nguồn giá trị hiển thị; stable key vẫn cần để giữ identity của component và DOM phù hợp. Hai kỹ thuật giải quyết hai vấn đề liên quan nhưng khác nhau.

## 15. Dữ liệu bất đồng bộ và optimistic UI

Giao diện thường tạo một phần tử trước khi server cấp ID chính thức. Ví dụ người dùng thêm task mới, ứng dụng hiển thị ngay hàng đó trong khi request đang chạy.

Một chiến lược là tạo client ID ổn định:

~~~jsx
const newTask = {
  clientKey: crypto.randomUUID(),
  id: null,
  title: "Việc mới",
  saving: true
};
~~~

Render dùng clientKey làm key:

~~~jsx
{tasks.map(task => (
  <TaskRow
    key={task.clientKey}
    task={task}
  />
))}
~~~

Khi server trả về ID, cập nhật thuộc tính nghiệp vụ nhưng giữ clientKey trong suốt vòng đời UI:

~~~jsx
const savedTask = {
  ...task,
  id: response.id,
  saving: false
};
~~~

Nếu đổi key từ clientKey tạm sang server ID ngay khi request hoàn tất, component có thể remount và mất state tạm như focus hoặc nội dung đang nhập. Giữ một UI identity ổn định giúp tránh việc xác nhận từ server làm mất tương tác đang diễn ra.

Trong một số ứng dụng, server ID có sẵn ngay khi tạo bản ghi. Khi đó có thể dùng server ID làm key từ đầu. Điều quan trọng là key không đổi giữa các lần render của cùng một hàng.

### Trường hợp request thất bại

Nếu tạo task thất bại, UI có thể giữ hàng ở trạng thái lỗi để người dùng sửa và thử lại, hoặc xóa hàng optimistic. Nếu giữ lại, clientKey tiếp tục nhận diện đúng hàng. Nếu xóa, component unmount và local state sẽ mất; draft cần giữ lại thì nên được lưu ở state của parent/store trước khi xóa.

## 16. Danh sách lồng nhau cần key ở từng cấp

Ví dụ nhóm task theo dự án:

~~~jsx
function ProjectList({ projects }) {
  return projects.map(project => (
    <section key={project.id}>
      <h2>{project.name}</h2>
      {project.tasks.map(task => (
        <TaskRow key={task.id} task={task} />
      ))}
    </section>
  ));
}
~~~

Project cần key trong danh sách project anh em. Task cần key trong danh sách task của project đó. Key của task không thay thế key của project.

Nếu muốn một fragment chứa nhiều phần tử đại diện cho cùng một project, dùng Fragment có key:

~~~jsx
import { Fragment } from "react";

function ProjectList({ projects }) {
  return projects.map(project => (
    <Fragment key={project.id}>
      <h2>{project.name}</h2>
      <ProjectSummary project={project} />
    </Fragment>
  ));
}
~~~

Cú pháp fragment rút gọn không nhận key. Phạm vi key luôn gắn với danh sách anh em trực tiếp, không phải toàn bộ cây ứng dụng.

## 17. Sort, filter, pagination và tab

Một phần tử có thể đi qua nhiều chế độ hiển thị:

- Sắp xếp theo tên hoặc ngày.
- Lọc theo trạng thái.
- Chuyển giữa trang.
- Chuyển tab.
- Chuyển từ danh sách sang dạng lưới.

Nếu các phần tử vẫn nằm trong cùng một tập hợp anh em và chỉ đổi thứ tự, stable key giúp framework nhận diện chúng. Nhưng nếu việc chuyển tab làm component bị unmount, local state có thể mất dù key giống nhau.

Với phân trang, chỉ các bản ghi của trang hiện tại có thể được render. Khi người dùng rời trang, các hàng trang cũ có thể unmount. Nếu cần giữ draft giữa các trang, lưu draft theo ID ở tầng cao hơn.

Với chuyển chế độ list/grid, nếu hai chế độ tạo hai loại component khác nhau, framework có thể tạo instance mới. Nếu muốn giữ state dùng chung, hãy đặt state ở parent hoặc store và truyền vào cả hai cách hiển thị.

## 18. Virtualization và danh tính phần tử

Danh sách lớn thường dùng virtualization: chỉ render các hàng đang nằm trong vùng nhìn thấy và một số hàng đệm. Khi cuộn, component hiển thị có thể được tái sử dụng cho dữ liệu khác hoặc bị gỡ khỏi cây.

Trong trường hợp này, state cục bộ của hàng không nên là nơi duy nhất lưu thông tin cần gắn với một bản ghi lâu dài. Ví dụ checkbox đã chọn, draft hoặc trạng thái mở rộng nên được lưu trong cấu trúc theo item ID nếu cần tồn tại khi hàng đi ra khỏi viewport.

Một số thư viện virtualization nhận callback cung cấp item key. Hãy truyền ID ổn định của dữ liệu thay vì index nếu danh sách có thể thay đổi thứ tự hoặc thành viên.

Virtualization có thể tối ưu số node và chi phí render, nhưng nó thay đổi vòng đời mount/unmount của hàng. Thiết kế state cần tính đến việc một hàng có thể không tồn tại trong cây giao diện trong một khoảng thời gian.

## 19. Key trong các framework khác

Khái niệm khóa ổn định không chỉ có trong React. Cú pháp và chi tiết identity khác nhau, nhưng mục đích chung là giúp framework nhận diện phần tử khi danh sách thay đổi.

### Vue

Trong Vue, có thể dùng key trong v-for:

~~~vue
<TaskRow
  v-for="task in tasks"
  :key="task.id"
  :task="task"
/>
~~~

Key giúp Vue theo dõi identity của node và component khi sắp xếp lại danh sách. Nếu không có key, Vue có thể dùng chiến lược patch tại chỗ dựa trên vị trí, phù hợp với một số danh sách đơn giản nhưng không an toàn cho mọi component có state hoặc DOM state.

### Svelte

Svelte hỗ trợ keyed each block:

~~~svelte
{#each tasks as task (task.id)}
  <TaskRow {task} />
{/each}
~~~

Biểu thức trong ngoặc là khóa của từng item. Khi item di chuyển, runtime có thể giữ đúng block tương ứng thay vì chỉ cập nhật theo index.

### Flutter

Flutter dùng Key để xác định Element tương ứng với Widget trong cây. ValueKey thường phù hợp khi có ID dữ liệu:

~~~dart
ListView(
  children: tasks.map((task) {
    return TaskTile(
      key: ValueKey(task.id),
      task: task,
    );
  }).toList(),
)
~~~

ObjectKey dùng identity của object; ValueKey dùng giá trị so sánh. UniqueKey tạo một khóa mới và do đó không phù hợp để giữ identity qua các lần build nếu đối tượng vẫn là cùng một task. GlobalKey có phạm vi và mục đích đặc biệt, chẳng hạn truy cập state hoặc di chuyển một subtree trong các trường hợp cần thiết; không nên dùng GlobalKey cho mọi hàng danh sách.

### Jetpack Compose

Trong Compose, LazyColumn có thể nhận key cho từng item:

~~~kotlin
LazyColumn {
    items(
        items = tasks,
        key = { task -> task.id }
    ) { task ->
        TaskRow(task = task)
    }
}
~~~

Key giúp Compose giữ identity của item khi danh sách thay đổi. Nếu không khai báo key phù hợp, một số state có thể gắn theo vị trí thay vì item nghiệp vụ.

### SwiftUI

Trong SwiftUI, ForEach thường dùng Identifiable hoặc một thuộc tính id ổn định:

~~~swift
ForEach(tasks) { task in
    TaskRow(task: task)
}
~~~

Nếu dữ liệu không conform Identifiable, có thể chỉ rõ id key path. ID cần ổn định trong vòng đời mà ứng dụng muốn framework xem là cùng một phần tử.

## 20. useId không phải công cụ tạo key cho danh sách

Trong React, useId được dùng để tạo ID liên kết các phần tử giao diện, thường phục vụ accessibility như htmlFor và aria-describedby. Không nên dùng useId để tạo key cho mỗi item trong một danh sách.

Key danh sách phải đến từ identity của dữ liệu. useId được thiết kế cho ID trong cây giao diện và hỗ trợ tính nhất quán giữa server rendering và client hydration trong các điều kiện của React; nó không thay thế ID bản ghi.

Ví dụ:

~~~jsx
function SearchField() {
  const inputId = React.useId();

  return (
    <>
      <label htmlFor={inputId}>Tìm kiếm</label>
      <input id={inputId} />
    </>
  );
}
~~~

Trong danh sách, vẫn dùng:

~~~jsx
{tasks.map(task => (
  <TaskRow key={task.id} task={task} />
))}
~~~

## 21. Server rendering và hydration

Với server-side rendering, server tạo HTML ban đầu rồi client hydrate để gắn logic tương tác. Nếu server và client tạo ra cây khác nhau, framework có thể báo hydration mismatch hoặc phải sửa DOM ngoài dự kiến.

Danh tính và cấu trúc danh sách cần nhất quán giữa hai phía:

- Cùng dữ liệu và cùng thứ tự đầu vào tại thời điểm render.
- Key lấy từ dữ liệu ổn định, không phụ thuộc random hoặc thời gian hiện tại.
- Không tạo ID ngẫu nhiên độc lập ở server và client nếu ID đó ảnh hưởng cấu trúc hoặc liên kết.
- Không dựa vào trạng thái chỉ có ở trình duyệt để thay đổi cây ban đầu trước hydration.

Key không nhất thiết xuất hiện trong HTML, nhưng nó ảnh hưởng đến cách framework đối chiếu cây. Dữ liệu khác nhau giữa server và client vẫn có thể gây mismatch dù key được tạo ổn định.

## 22. Key, focus, selection và animation

Identity không chỉ ảnh hưởng state do lập trình viên tạo. DOM node có thể chứa trạng thái do trình duyệt quản lý:

- Phần tử input đang focus.
- Vị trí con trỏ trong text field.
- Selection range.
- Trạng thái mở của một số phần tử native.
- Animation hoặc transition đang chạy.

Nếu component bị remount do key thay đổi, DOM node cũ có thể bị gỡ và node mới được tạo. Focus hoặc selection có thể mất. Nếu framework nhận diện đúng phần tử và di chuyển nó, một số trạng thái DOM có thể được giữ.

Animation theo danh sách cũng cần identity ổn định. Framework animation cần biết phần tử nào vừa xuất hiện, biến mất hoặc di chuyển để chạy transition đúng. Key ngẫu nhiên khiến mọi phần tử trông như vừa bị xóa và tạo mới ở mỗi render.

## 23. Component type cũng cần ổn định

Một lỗi identity khác xảy ra khi khai báo component function bên trong một component khác:

~~~jsx
function Parent({ value }) {
  function Editor() {
    const [draft, setDraft] = React.useState("");
    return <input value={draft} onChange={e => setDraft(e.target.value)} />;
  }

  return <Editor />;
}
~~~

Mỗi lần Parent render, function Editor mới được tạo với một identity function khác. React có thể xem đó là một component type mới, gỡ instance cũ và tạo instance mới. Draft có thể bị reset dù không có key thay đổi.

Đặt component ở cấp module:

~~~jsx
function Editor() {
  const [draft, setDraft] = React.useState("");
  return <input value={draft} onChange={e => setDraft(e.target.value)} />;
}

function Parent() {
  return <Editor />;
}
~~~

Component type ổn định giúp React giữ identity qua các lần render. Trường hợp component factory có chủ ý hoặc HOC cần được thiết kế sao cho không tạo type mới trong mỗi render.

## 24. Đổi key có thể là công cụ thiết kế vòng đời

Có lúc remount là hành vi mong muốn:

- Chuyển sang một bản ghi hoàn toàn khác và cần xóa draft cũ.
- Mở một phiên chỉnh sửa mới.
- Reset trạng thái wizard khi bắt đầu một quy trình mới.
- Khởi tạo lại một vùng giao diện có state không còn hợp lệ sau khi đổi context.

Ví dụ:

~~~jsx
function ProfilePage({ user }) {
  return <ProfileEditor key={user.id} user={user} />;
}
~~~

Khi user.id đổi, editor được khởi tạo lại. Cần chắc chắn các thay đổi chưa lưu đã được lưu hoặc người dùng đã xác nhận bỏ trước khi reset. Nếu không, đổi key có thể làm mất dữ liệu nhập.

Nếu chỉ muốn reset một phần state, có thể quản lý state đó riêng và cập nhật có chủ ý thay vì remount toàn bộ component.

## 25. Kiểm thử identity và bảo toàn state

Một kiểm thử chỉ xác nhận danh sách hiển thị đúng thứ tự chưa đủ. Cần kiểm tra state có tiếp tục thuộc đúng item hay không.

Các ca nên có:

1. Thêm item ở đầu, giữa và cuối.
2. Xóa item ở đầu, giữa và cuối.
3. Sắp xếp tăng dần và giảm dần.
4. Lọc rồi bỏ lọc.
5. Chuyển trang hoặc tab.
6. Chuyển item giữa các nhóm.
7. Cập nhật object bằng một object mới nhưng giữ cùng ID.
8. Đổi ID hoặc thay component type và xác minh state reset đúng lúc.
9. Tạo optimistic item rồi nhận ID từ server.
10. Kiểm tra focus, text selection, draft và trạng thái mở rộng sau reorder.

Ví dụ kiểm thử hành vi:

- Mở rộng task T-20.
- Nhập ghi chú "gọi khách hàng".
- Sắp xếp danh sách theo tên.
- Xác nhận ghi chú vẫn thuộc task T-20.
- Xóa T-20 rồi xác nhận state cục bộ của nó không xuất hiện trên task khác.

Nên kiểm tra bằng dữ liệu ID cụ thể thay vì chỉ dựa vào vị trí hàng. Khi có thể, dùng test nhiều lần sắp xếp ngẫu nhiên để phát hiện lỗi liên quan thứ tự.

## 26. Kiểm thử property-based cho danh sách

Có thể mô hình hóa các thao tác danh sách như một chuỗi biến đổi:

~~~text
Initial items
  -> insert(id)
  -> remove(id)
  -> reorder(permutation)
  -> filter(predicate)
  -> replace object with same id
  -> render
~~~

Các thuộc tính cần giữ:

- Mỗi ID dữ liệu đang hiển thị chỉ có một key trong phạm vi danh sách.
- Một item còn tồn tại với cùng ID và cùng component type trong cùng danh sách phải giữ identity theo hợp đồng của framework.
- State của item không được chuyển sang ID khác sau reorder.
- Khi item bị unmount, không giả định local state tự tồn tại sau đó.
- Khi key đổi có chủ ý, state reset theo thiết kế.

Property-based test có thể sinh danh sách và phép hoán vị, sau đó so sánh state hiển thị theo ID. Đây là cách tìm lỗi mà một vài ví dụ cố định có thể bỏ sót.

## 27. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Dùng index trong danh sách có reorder/insert/delete | State có thể gắn sai item | Dùng ID ổn định |
| Dùng random hoặc timestamp trong render | Remount ở mọi lần render | Dùng khóa bền vững từ dữ liệu |
| Dùng tên hiển thị làm key | Đổi tên làm reset identity; tên có thể trùng | Dùng ID bất biến |
| Dùng key trùng trong cùng danh sách | Reconciliation không xác định rõ | Đảm bảo uniqueness trong sibling set |
| Nghĩ key là prop component | Component không nhận được key như prop | Truyền ID riêng |
| Dùng key toàn cục cho mọi cấp | Không hiểu phạm vi sibling | Đặt key ở từng danh sách trực tiếp |
| Nghĩ stable key giữ state sau unmount | State bị mất khi item bị gỡ khỏi cây | Lưu state bên ngoài theo ID |
| Dùng useId làm key dữ liệu | Trộn ID giao diện với identity bản ghi | Dùng ID nghiệp vụ |
| Tạo component type bên trong render | Type thay đổi và có thể remount | Định nghĩa component ổn định bên ngoài |
| Đổi key để ép cập nhật mọi thứ | Mất focus, draft và state không cần reset | Cập nhật props/state có chủ ý |

## 28. Quy trình chọn key cho một danh sách

Khi thiết kế một danh sách khai báo, có thể làm theo các bước:

1. Xác định thực thể dữ liệu mà mỗi phần tử đại diện.
2. Xác định ID nào ổn định qua lần fetch, sort, filter và update.
3. Kiểm tra ID có duy nhất trong tập hợp anh em không.
4. Nếu ID chỉ duy nhất trong một nguồn hoặc tenant, tạo namespace hoặc khóa ghép.
5. Nếu item chưa có server ID, tạo client key ổn định và giữ nó sau khi server xác nhận.
6. Dùng key ở đúng cấp danh sách, kể cả danh sách lồng nhau hoặc fragment.
7. Không tạo lại key trong render và không dùng thuộc tính hiển thị dễ thay đổi.
8. Xác định state nào cần tồn tại qua unmount và lưu state đó ở tầng phù hợp.
9. Xác định trường hợp nào đổi key có chủ ý để reset state.
10. Kiểm thử insert, delete, reorder, filter, pagination, optimistic update và focus.

## 29. Ví dụ hoàn chỉnh: danh sách công việc có thể sắp xếp và chỉnh sửa

Ví dụ sau lưu draft theo task ID ở parent để draft vẫn tồn tại khi hàng bị lọc khỏi danh sách. Key giúp React giữ identity của TaskRow khi item đổi vị trí trong cây:

~~~jsx
function TaskRow({ task, draft, onDraftChange }) {
  return (
    <li>
      <strong>{task.title}</strong>
      <input
        value={draft}
        onChange={event => onDraftChange(task.id, event.target.value)}
        aria-label={"Ghi chú cho " + task.title}
      />
    </li>
  );
}

function TaskList({ tasks }) {
  const [drafts, setDrafts] = React.useState({});
  const [query, setQuery] = React.useState("");
  const [sortByTitle, setSortByTitle] = React.useState(false);

  const visibleTasks = React.useMemo(() => {
    const filtered = tasks.filter(task =>
      task.title.toLowerCase().includes(query.toLowerCase())
    );

    return sortByTitle
      ? [...filtered].sort((a, b) => a.title.localeCompare(b.title))
      : filtered;
  }, [tasks, query, sortByTitle]);

  function updateDraft(taskId, value) {
    setDrafts(current => ({
      ...current,
      [taskId]: value
    }));
  }

  return (
    <>
      <input
        value={query}
        onChange={event => setQuery(event.target.value)}
        placeholder="Lọc công việc"
      />
      <button onClick={() => setSortByTitle(value => !value)}>
        Đổi thứ tự
      </button>
      <ul>
        {visibleTasks.map(task => (
          <TaskRow
            key={task.id}
            task={task}
            draft={drafts[task.id] ?? ""}
            onDraftChange={updateDraft}
          />
        ))}
      </ul>
    </>
  );
}
~~~

Trong ví dụ:

- task.id là identity dữ liệu ổn định và làm key của TaskRow.
- sort chỉ thay thứ tự, không thay ID.
- draft được lưu trong parent theo task ID, nên vẫn còn khi task tạm thời bị lọc khỏi cây.
- input là controlled, giá trị được lấy từ map drafts.
- khi task bị xóa khỏi nguồn dữ liệu, cần có chính sách xóa draft tương ứng hoặc giữ lại để phục hồi tùy nghiệp vụ.

Đây là ví dụ minh họa. Ứng dụng lớn có thể dùng reducer, form store hoặc cache riêng thay cho object state đơn giản.

## 30. Checklist review code

Khi review component có danh sách, hãy hỏi:

- Mỗi phần tử có key không?
- Key có ổn định qua các lần render không?
- Key có duy nhất trong nhóm anh em không?
- Có dùng index trong danh sách có thể thay đổi không?
- Key có phụ thuộc tên hoặc thuộc tính có thể sửa không?
- Có key ngẫu nhiên hoặc timestamp được tạo trong render không?
- Component type có được định nghĩa ổn định không?
- State nào thuộc item và state nào thuộc vị trí/màn hình?
- Item bị filter, paginate hoặc virtualize có bị unmount không?
- State cần giữ qua unmount đã được lưu bên ngoài chưa?
- Việc đổi key có làm mất draft hoặc focus không?
- Có kiểm thử reorder, insert, delete và optimistic update không?

## Kết luận

Danh tính thành phần xác định phần tử giao diện nào tiếp tục tồn tại qua các lần render. Trong danh sách động, khóa ổn định giúp framework ghép đúng phần tử mới với phần tử cũ khi dữ liệu được chèn, xóa, lọc hoặc sắp xếp lại. ID nghiệp vụ bất biến thường là nguồn key phù hợp; index, random, timestamp hoặc thuộc tính hiển thị dễ thay đổi có thể làm state gắn sai hoặc bị reset ngoài ý muốn.

Key chỉ hỗ trợ nhận diện trong phạm vi cấu trúc render mà framework quản lý. Nó không giữ state sau khi component unmount, không thay thế store cho dữ liệu cần sống lâu dài và không tự giải quyết việc component type thay đổi. Khi kết hợp stable key, component type ổn định, chiến lược lưu state theo ID và kiểm thử các thao tác danh sách thực tế, giao diện khai báo có thể bảo toàn tương tác đúng với đối tượng mà người dùng đang làm việc.
