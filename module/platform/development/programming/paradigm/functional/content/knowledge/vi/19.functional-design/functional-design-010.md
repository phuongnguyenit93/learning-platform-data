# Cập nhật dữ liệu lồng nhau mà vẫn giữ mô hình dễ hiểu

Một ứng dụng thực tế hiếm khi chỉ có các giá trị phẳng. Dữ liệu thường lồng nhiều tầng: một không gian làm việc chứa các dự án, mỗi dự án chứa nhiều công việc, mỗi công việc lại có nhãn, người phụ trách và danh sách việc nhỏ. Khi người dùng đánh dấu **một** mục đã hoàn thành, hệ thống cần thay đổi đúng mục đó mà không vô tình sửa các phần khác.

Trong **Functional Programming**, ta thường mô tả việc cập nhật như một phép biến đổi:

\[
\operatorname{update}: State \times Action \rightarrow State
\]

Hàm nhận trạng thái cũ và thông tin cần thay đổi, rồi **trả về trạng thái mới**. Nếu hàm thuần, nó không sửa trạng thái đầu vào hoặc gọi I/O; cùng một đầu vào sẽ cho kết quả tương đương. Tuy nhiên, khi cấu trúc có nhiều tầng, những phép trải đối tượng (`...`), `map` và các callback lồng nhau có thể khiến mã dài, khó kiểm tra và dễ bỏ sót một trường.

Vấn đề thiết kế không phải “làm sao loại bỏ mọi phép gán”, mà là **giữ được một mô hình dữ liệu nhất quán, ranh giới cập nhật rõ ràng, quy tắc nghiệp vụ dễ đọc và chi phí phù hợp**. Bài học thuộc chương **Thiết kế bằng hàm** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ đi từ bản cập nhật lồng nhau thủ công đến các hàm cập nhật có mục tiêu, chia sẻ cấu trúc (*structural sharing*), lens/optics và cách kết nối các phép biến đổi thuần với lưu trữ thực tế.

Sau bài học, bạn có thể:

- Giải thích vì sao sửa trực tiếp đối tượng lồng nhau tạo rủi ro khi nhiều phần chương trình cùng dùng một trạng thái.
- Viết cập nhật bất biến cho object, array và nhánh sâu mà không sao chép toàn bộ dữ liệu.
- Giữ nguyên tham chiếu của các nhánh không đổi, và nhận biết ý nghĩa của `===` so với bình đẳng nội dung.
- Xử lý đường dẫn không tồn tại bằng kết quả lỗi tường minh, thay vì âm thầm không làm gì.
- Chọn giữa hàm cập nhật có tên, reducer, lens, traversal, thư viện hỗ trợ copy-on-write và mô hình dữ liệu chuẩn hóa.
- Hiểu ranh giới giữa phép tính trạng thái thuần với I/O, xung đột cập nhật đồng thời và kiểm thử.

## 1. Mô hình dữ liệu: nhiều tầng nhưng có ý nghĩa rõ ràng

Ta dùng một ví dụ xuyên suốt: **không gian làm việc** chứa các dự án; mỗi dự án chứa nhiều công việc; mỗi công việc có danh sách checklist.

~~~ts
type ChecklistItem = Readonly<{
  id: string;
  text: string;
  checked: boolean;
}>;

type Task = Readonly<{
  id: string;
  title: string;
  done: boolean;
  labels: readonly string[];
  details: Readonly<{
    assigneeId: string | null;
    checklist: readonly ChecklistItem[];
  }>;
}>;

type Project = Readonly<{
  id: string;
  name: string;
  archived: boolean;
  tasks: readonly Task[];
}>;

type Workspace = Readonly<{
  id: string;
  selectedProjectId: string | null;
  projects: readonly Project[];
}>;
~~~

Một giá trị mẫu:

~~~ts
const workspace: Workspace = {
  id: "w-1",
  selectedProjectId: "p-1",
  projects: [
    {
      id: "p-1",
      name: "Nền tảng học tập",
      archived: false,
      tasks: [
        {
          id: "t-1",
          title: "Thiết kế API",
          done: false,
          labels: ["backend"],
          details: {
            assigneeId: "u-1",
            checklist: [],
          },
        },
        {
          id: "t-2",
          title: "Viết tài liệu",
          done: false,
          labels: ["docs"],
          details: {
            assigneeId: null,
            checklist: [
              { id: "c-1", text: "Dàn ý", checked: false },
              { id: "c-2", text: "Ví dụ", checked: false },
            ],
          },
        },
      ],
    },
    {
      id: "p-2",
      name: "Ứng dụng nội bộ",
      archived: false,
      tasks: [],
    },
  ],
};
~~~

Đường đi tới mục checklist `c-2` là:

~~~text
Workspace
└── projects
    ├── Project p-1
    │   └── tasks
    │       ├── Task t-1
    │       └── Task t-2
    │           └── details
    │               └── checklist
    │                   ├── Item c-1
    │                   └── Item c-2  ← cần cập nhật
    └── Project p-2
~~~

`Readonly<T>` và `readonly T[]` thể hiện **ý định không sửa qua tham chiếu hiện tại** trong kiểm tra kiểu TypeScript. Chúng **không tự đóng băng đối tượng tại runtime** và không bảo đảm dữ liệu lồng sâu bất biến nếu mã khác vẫn giữ tham chiếu có thể sửa. Vì thế, trong thiết kế thực tế còn cần quy định quyền sở hữu dữ liệu, xác thực dữ liệu ngoài và trách nhiệm của callback cập nhật.

## 2. Vì sao cập nhật trực tiếp dễ gây rắc rối?

Giả sử một biến khác cùng giữ tham chiếu tới dự án đầu tiên:

~~~ts
const original = workspace;
const selected = original.projects[0];

// Không dùng cách này khi coi state là bất biến:
// (original.projects[0].tasks[1] as MutableTask).done = true;
~~~

Nếu đối tượng dùng chung bị sửa tại chỗ, cả `selected` lẫn `original` có thể quan sát giá trị mới dù không ai nhận một trạng thái mới từ hàm cập nhật. Điều đó gây khó khăn cho:

- **Suy luận:** cùng một biến có thể biểu diễn hai trạng thái khác nhau theo thời gian.
- **Kiểm thử:** thứ tự chạy kiểm thử có thể ảnh hưởng dữ liệu dùng chung.
- **Undo/redo:** snapshot “cũ” và “mới” có thể thực tế trỏ tới cùng đối tượng đã bị sửa.
- **Giao diện dựa trên so sánh tham chiếu:** nơi kiểm tra `oldState === newState` có thể không nhận ra thay đổi lồng sâu.
- **Tính đồng thời:** nhiều tác vụ cập nhật cùng đối tượng có thể ghi đè nhau.

Ta muốn một phép biến đổi có dạng:

\[
S_{\text{next}} = f(S_{\text{previous}}, \text{change})
\]

với hai tính chất quan trọng:

1. **Giá trị cũ không bị thay đổi** bởi phép cập nhật.
2. **Giá trị mới mô tả chính xác phần cần đổi**; những phần không liên quan vẫn giữ nguyên ý nghĩa.

Điều này **không yêu cầu sao chép sâu toàn bộ cấu trúc ở mọi lần cập nhật**. Thay vào đó, ta có thể tạo lại những nút nằm trên đường đi tới phần đã đổi và giữ tham chiếu của các nhánh còn lại.

## 3. Cập nhật bằng spread và map: đúng hướng nhưng dễ dài

Ví dụ muốn đặt `done = true` cho công việc `t-2` trong dự án `p-1`:

~~~ts
const nextWorkspace: Workspace = {
  ...workspace,
  projects: workspace.projects.map((project) =>
    project.id === "p-1"
      ? {
          ...project,
          tasks: project.tasks.map((task) =>
            task.id === "t-2"
              ? { ...task, done: true }
              : task
          ),
        }
      : project
  ),
};

console.assert(workspace.projects[0].tasks[1].done === false);
console.assert(nextWorkspace.projects[0].tasks[1].done === true);
~~~

Đoạn mã có một đặc tính tốt: không sửa trực tiếp `workspace`. Nó dùng `map` để tạo mảng mới tại những nơi cần truy cập và `...` để giữ các trường không đổi.

Nhưng có những điểm cần cải thiện:

- Đường đi `projects → tasks → done` lặp trực tiếp trong logic nghiệp vụ.
- Những nhánh lồng nhau làm câu hỏi “đang cập nhật **đúng mục** nào?” khó đọc hơn.
- Nếu dự án `p-1` hoặc công việc `t-2` không tồn tại, kết quả vẫn được tạo mà **không báo lỗi**.
- Nếu `done` vốn đã bằng `true`, ta vẫn tạo object và array mới dù nội dung không đổi.
- Nếu nhiều màn hình cùng thực hiện cập nhật tương tự, logic tìm mục và dựng lại nhánh dễ bị sao chép.

Với một thao tác đơn giản, viết trực tiếp như trên có thể hợp lý. Khi mô hình phát triển, ta nên **đặt tên rõ cho thao tác cập nhật** và **tách việc tìm đúng vị trí khỏi quy tắc biến đổi công việc**.

### Khi phải cập nhật sâu hơn

Đánh dấu `c-2` trong checklist cần đi thêm qua `details` và mảng `checklist`:

~~~ts
const checkedWorkspace: Workspace = {
  ...workspace,
  projects: workspace.projects.map((project) =>
    project.id !== "p-1"
      ? project
      : {
          ...project,
          tasks: project.tasks.map((task) =>
            task.id !== "t-2"
              ? task
              : {
                  ...task,
                  details: {
                    ...task.details,
                    checklist: task.details.checklist.map((item) =>
                      item.id === "c-2"
                        ? { ...item, checked: true }
                        : item
                    ),
                  },
                }
          ),
        }
  ),
};
~~~

Đây là **cập nhật bất biến hợp lệ**, nhưng cấu trúc callback lồng nhiều tầng bắt đầu che khuất quy tắc nghiệp vụ rất đơn giản: “đánh dấu ví dụ đã hoàn thành”.

## 4. Structural sharing: sao chép đường đi, không sao chép cả thế giới

**Chia sẻ cấu trúc** (*structural sharing*) nghĩa là trạng thái mới sử dụng lại những phần của trạng thái cũ **không bị thay đổi**.

~~~text
State cũ                       State mới
Workspace A                    Workspace B (mới)
    │                              │
    ├── Project p-1 (cũ)           ├── Project p-1 (mới)
    │      ├── Task t-1 ◀──────────┤      ├── Task t-1 (dùng chung)
    │      └── Task t-2 (cũ)       │      └── Task t-2 (mới)
    │                                     └── done = true
    └── Project p-2 ◀──────────────└── Project p-2 (dùng chung)
~~~

Với `nextWorkspace` ở mục 3:

~~~ts
console.assert(nextWorkspace !== workspace);
console.assert(nextWorkspace.projects !== workspace.projects);
console.assert(nextWorkspace.projects[0] !== workspace.projects[0]);

console.assert(
  nextWorkspace.projects[0].tasks[1] !==
  workspace.projects[0].tasks[1]
);

console.assert(
  nextWorkspace.projects[0].tasks[0] ===
  workspace.projects[0].tasks[0]
);

console.assert(
  nextWorkspace.projects[1] ===
  workspace.projects[1]
);
~~~

**So sánh tham chiếu (`===`) và so sánh giá trị là hai điều khác nhau.** Hai đối tượng có cùng dữ liệu có thể không `===`. Ngược lại, hai đường dẫn cùng trỏ tới một đối tượng có thể đồng thời thấy thay đổi nếu đối tượng ấy bị sửa.

Structural sharing hữu ích cho kiểm tra thay đổi ở UI và tránh cấp phát lại toàn bộ cấu trúc. Nhưng nó chỉ an toàn nếu những đối tượng được chia sẻ **không bị sửa ngầm** trong thời gian sử dụng.

## 5. Tách logic điều hướng khỏi logic thay đổi

Một hàm cập nhật có tên rõ ràng nên trả lời hai câu hỏi:

- **Đích đến:** dự án nào, công việc nào cần đổi?
- **Phép biến đổi:** thay đổi công việc đó ra sao?

Đồng thời, ta cần chính sách rõ khi không tìm thấy đích. Để tránh việc cập nhật âm thầm không thành công, dùng kiểu kết quả:

~~~ts
type UpdateError = Readonly<{
  kind: "project-not-found" | "task-not-found" | "task-id-changed";
  id: string;
}>;

type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const ok = <A, E = never>(value: A): Result<A, E> =>
  ({ ok: true, value });

const err = <A, E>(error: E): Result<A, E> =>
  ({ ok: false, error });
~~~

Hàm `modifyTask` tìm một công việc theo ID và chỉ dựng lại các nhánh cần thiết:

~~~ts
function modifyTask(
  state: Workspace,
  projectId: string,
  taskId: string,
  change: (task: Task) => Task
): Result<Workspace, UpdateError> {
  const projectIndex = state.projects.findIndex(
    (project) => project.id === projectId
  );
  if (projectIndex < 0) {
    return err<Workspace, UpdateError>({
      kind: "project-not-found",
      id: projectId,
    });
  }

  // Chỉ số đã được kiểm tra >= 0 nên phần tử phải tồn tại
  // với dữ liệu mảng ổn định trong thời gian lời gọi.
  const project = state.projects[projectIndex]!;
  const taskIndex = project.tasks.findIndex(
    (task) => task.id === taskId
  );
  if (taskIndex < 0) {
    return err<Workspace, UpdateError>({
      kind: "task-not-found",
      id: taskId,
    });
  }

  const previousTask = project.tasks[taskIndex]!;
  const nextTask = change(previousTask);

  // ID là khóa định danh, không được thay trong thao tác này.
  if (nextTask.id !== previousTask.id) {
    return err<Workspace, UpdateError>({
      kind: "task-id-changed",
      id: previousTask.id,
    });
  }

  // Callback giữ nguyên tham chiếu nghĩa là không đề nghị thay đổi.
  if (nextTask === previousTask) return ok(state);

  const nextTasks = [...project.tasks];
  nextTasks[taskIndex] = nextTask;

  const nextProjects = [...state.projects];
  nextProjects[projectIndex] = {
    ...project,
    tasks: nextTasks,
  };

  return ok({
    ...state,
    projects: nextProjects,
  });
}
~~~

Điều cần ghi nhớ:

1. `modifyTask` không biết công việc sẽ được sửa ở trường nào; nó chỉ chịu trách nhiệm **xác định đúng công việc và dựng lại đường đi**.
2. Nếu không tìm thấy dự án hoặc công việc, nó trả `Result` lỗi với mã cụ thể.
3. Nếu callback trả **chính đối tượng trước đó**, hàm giữ nguyên tham chiếu của toàn `state`. Đó là **quy ước hiệu năng** được thiết kế rõ ràng, không có nghĩa hai đối tượng bằng nội dung sẽ tự được nhận diện là giống nhau.
4. Nếu callback thay `id`, thao tác bị từ chối để giữ bất biến định danh của cấu trúc.
5. Hàm chỉ thuần khi `change` thuần và dữ liệu đầu vào ổn định. Một callback cố tình sửa `previousTask` qua ép kiểu có thể phá hợp đồng.

Hàm `findIndex` giả định **ID là duy nhất trong phạm vi tìm kiếm**. Nếu dữ liệu có hai công việc trùng ID, chỉ bản ghi đầu được chọn; việc xác thực tính duy nhất cần thực hiện tại ranh giới tạo hoặc nhận dữ liệu.

## 6. Viết những thao tác nghiệp vụ dễ hiểu trên nền helper

Sau khi có `modifyTask`, thao tác “đánh dấu đã hoàn thành” trở nên ngắn và nói rõ ý định:

~~~ts
function setTaskDone(
  state: Workspace,
  projectId: string,
  taskId: string,
  done: boolean
): Result<Workspace, UpdateError> {
  return modifyTask(state, projectId, taskId, (task) =>
    task.done === done
      ? task
      : { ...task, done }
  );
}

const changed = setTaskDone(workspace, "p-1", "t-2", true);

console.assert(changed.ok);
if (changed.ok) {
  console.assert(changed.value.projects[0].tasks[1].done);
  console.assert(!workspace.projects[0].tasks[1].done);

  const repeated = setTaskDone(changed.value, "p-1", "t-2", true);
  console.assert(repeated.ok);
  if (repeated.ok) {
    console.assert(repeated.value === changed.value);
  }
}
~~~

Ở đây quy tắc **“đã có đúng giá trị thì không đổi”** nằm tại thao tác nghiệp vụ, còn việc định vị và tạo lại cấu trúc nằm tại `modifyTask`.

### Đổi tiêu đề nhưng không cho phép chuỗi rỗng

Một thao tác cập nhật thực tế có thể có **lỗi kiểm tra dữ liệu** ngoài lỗi không tìm thấy đích. Ta có thể định nghĩa kiểu lỗi mở rộng:

~~~ts
type RenameError =
  | UpdateError
  | Readonly<{ kind: "invalid-title"; reason: string }>;

function renameTask(
  state: Workspace,
  projectId: string,
  taskId: string,
  newTitle: string
): Result<Workspace, RenameError> {
  const title = newTitle.trim();
  if (title.length === 0) {
    return err<Workspace, RenameError>({
      kind: "invalid-title",
      reason: "Tiêu đề không được để trống",
    });
  }
  if (title.length > 120) {
    return err<Workspace, RenameError>({
      kind: "invalid-title",
      reason: "Tiêu đề vượt 120 ký tự",
    });
  }

  return modifyTask(state, projectId, taskId, (task) =>
    task.title === title
      ? task
      : { ...task, title }
  );
}
~~~

Hàm kiểm tra `title` trước, rồi gọi helper. Trong TypeScript, `Result<Workspace, UpdateError>` là giá trị có thể dùng ở nơi nhận `Result<Workspace, RenameError>` do kiểu lỗi `UpdateError` hẹp hơn; nếu dự án dùng quy tắc kiểu hoặc thư viện khác, có thể cần một hàm chuyển kiểu lỗi tường minh.

Đây là ví dụ về **mã dễ hiểu hơn nhờ chức năng có tên theo nghiệp vụ**: nơi gọi chỉ biết `renameTask`, không cần viết lại bốn tầng `map`.

## 7. Mảng lồng nhau: cập nhật một phần tử trong checklist

Đi sâu hơn vào `Task.details.checklist`, ta nên định nghĩa một thao tác **có mục tiêu và lỗi rõ ràng**. Với ví dụ này, bổ sung một trường hợp lỗi:

~~~ts
type ChecklistError =
  | UpdateError
  | Readonly<{ kind: "checklist-item-not-found"; id: string }>;

function setChecklistChecked(
  state: Workspace,
  projectId: string,
  taskId: string,
  itemId: string,
  checked: boolean
): Result<Workspace, ChecklistError> {
  const project = state.projects.find((p) => p.id === projectId);
  if (!project) {
    return err<Workspace, ChecklistError>({
      kind: "project-not-found",
      id: projectId,
    });
  }

  const task = project.tasks.find((t) => t.id === taskId);
  if (!task) {
    return err<Workspace, ChecklistError>({
      kind: "task-not-found",
      id: taskId,
    });
  }

  const item = task.details.checklist.find((x) => x.id === itemId);
  if (!item) {
    return err<Workspace, ChecklistError>({
      kind: "checklist-item-not-found",
      id: itemId,
    });
  }

  return modifyTask(state, projectId, taskId, (current) => {
    if (item.checked === checked) return current;

    return {
      ...current,
      details: {
        ...current.details,
        checklist: current.details.checklist.map((x) =>
          x.id === itemId
            ? { ...x, checked }
            : x
        ),
      },
    };
  });
}
~~~

Ta cố ý **không** bỏ qua trường hợp không có `itemId`. Nếu người dùng nhấn vào mục đã bị xóa trên thiết bị khác, ứng dụng có thể cần hiển thị xung đột thay vì báo cập nhật thành công. Đường đi không tồn tại là một quyết định nghiệp vụ, không chỉ là một lỗi kỹ thuật.

~~~ts
const updated = setChecklistChecked(
  workspace,
  "p-1",
  "t-2",
  "c-2",
  true
);

console.assert(updated.ok);
if (updated.ok) {
  const oldItems = workspace.projects[0].tasks[1].details.checklist;
  const newItems = updated.value.projects[0].tasks[1].details.checklist;

  console.assert(oldItems[1].checked === false);
  console.assert(newItems[1].checked === true);
  console.assert(oldItems[0] === newItems[0]);
}
~~~

Với trạng thái đầu vào bất biến, callback chỉ tạo một `ChecklistItem` mới cho `c-2`. Mục `c-1` giữ nguyên tham chiếu. Nếu `checked` vốn đã đúng, hàm giữ nguyên toàn trạng thái theo quy ước `modifyTask`.

### Không phải mọi thao tác mảng là “cập nhật”

Hãy phân biệt ba loại thao tác:

- **Cập nhật phần tử hiện hữu:** tìm ID, thay đúng phần tử, báo lỗi nếu thiếu khi cần.
- **Thêm phần tử:** kiểm tra trùng ID, quyết định vị trí chèn, trả danh sách mới.
- **Xóa phần tử:** chọn chính sách nếu không tìm thấy; trong một số API, xóa phần tử không tồn tại được coi là thành công idempotent, trong API khác phải báo lỗi.

Không nên dùng một hàm “upsert” mơ hồ cho mọi trường hợp nếu việc tự động tạo mới hoặc bỏ qua mục thiếu có thể làm sai dữ liệu.

## 8. Dữ liệu tùy chọn và kiểu tổng: đừng đi xuyên một đường dẫn không chắc tồn tại

Dữ liệu lồng nhau không chỉ bao gồm object và array. Một nhánh có thể **không có giá trị**:

~~~ts
type Profile = Readonly<{
  id: string;
  address: Readonly<{
    city: string;
    postalCode: string;
  }> | null;
}>;

const profile: Profile = {
  id: "u-1",
  address: null,
};
~~~

Nếu muốn đổi `postalCode`, có ít nhất hai chính sách hợp lý:

1. **Chỉ cập nhật nếu đã có địa chỉ:** nếu `address === null`, trả lỗi.
2. **Tạo địa chỉ mới nếu thiếu:** yêu cầu cung cấp đủ thông tin cần thiết, ví dụ cả `city` lẫn `postalCode`.

Không có một phép truy cập sâu nào tự biết chính sách đúng. Với cách thứ nhất:

~~~ts
type AddressError = Readonly<{ kind: "address-missing" }>;

function updatePostalCode(
  input: Profile,
  postalCode: string
): Result<Profile, AddressError> {
  if (input.address === null) {
    return err<Profile, AddressError>({
      kind: "address-missing",
    });
  }

  if (input.address.postalCode === postalCode) return ok(input);

  return ok({
    ...input,
    address: {
      ...input.address,
      postalCode,
    },
  });
}

console.assert(!updatePostalCode(profile, "70000").ok);
~~~

Hàm không tự thêm địa chỉ rỗng để tiện cập nhật. Nếu nghiệp vụ muốn tạo mới, nên đặt tên một thao tác riêng như `setAddress` nhận **toàn bộ giá trị địa chỉ hợp lệ**.

### Với union, phải chọn đúng biến thể

~~~ts
type Payment =
  | Readonly<{ kind: "card"; lastFour: string }>
  | Readonly<{ kind: "bank"; accountAlias: string }>;

function showPayment(payment: Payment): string {
  switch (payment.kind) {
    case "card":
      return "Thẻ ****" + payment.lastFour;
    case "bank":
      return "Tài khoản " + payment.accountAlias;
  }
}
~~~

Không nên cố áp một đường dẫn kiểu `payment.lastFour` cho mọi biến thể. Đó là lúc **pattern matching** hoặc kiểm tra nhánh phân biệt `kind` giúp giữ tính đúng đắn.

Ở mức khái niệm optics, việc tập trung vào một trường **luôn có** khác với tập trung vào trường **chỉ tồn tại ở một số trường hợp**. Trường hợp sau cần một cấu trúc hỗ trợ việc không tìm được đích, chẳng hạn *prism* hoặc *affine traversal*.

## 9. Bảo vệ các bất biến nghiệp vụ thay vì cho sửa bất kỳ trường nào

Một API cập nhật quá tổng quát như sau có vẻ linh hoạt:

~~~ts
// Minh họa kiểu API dễ tạo lỗ hổng nghiệp vụ:
type AnyTaskPatch = Partial<Task>;
~~~

Nhưng `Partial<Task>` cho phép người gọi đưa vào `id` mới, thay toàn bộ `details` hoặc truyền một danh sách checklist chưa xác thực. Nó **không bảo đảm cập nhật hợp lệ** theo quy tắc hệ thống.

Nên thiết kế bản vá theo **những trường được phép sửa**:

~~~ts
type TaskDisplayPatch = Readonly<{
  title?: string;
  done?: boolean;
}>;

type PatchError =
  | Readonly<{ kind: "invalid-title" }>
  | UpdateError;

function patchTaskDisplay(
  state: Workspace,
  projectId: string,
  taskId: string,
  patch: TaskDisplayPatch
): Result<Workspace, PatchError> {
  if (patch.title !== undefined && patch.title.trim().length === 0) {
    return err<Workspace, PatchError>({
      kind: "invalid-title",
    });
  }

  return modifyTask(state, projectId, taskId, (task) => {
    const title = patch.title === undefined
      ? task.title
      : patch.title.trim();
    const done = patch.done === undefined
      ? task.done
      : patch.done;

    return title === task.title && done === task.done
      ? task
      : { ...task, title, done };
  });
}
~~~

Hàm này không cho phép thay `id`, `labels` hoặc `details` qua patch. Thay vì trộn các chính sách khác nhau vào một đối tượng mở, ta thể hiện **quyền sửa** ngay trong giao diện.

Nếu ứng dụng cần phân biệt “trường không có trong patch” với “trường được đặt thành `undefined`”, nên định nghĩa quy tắc riêng và xác thực đầu vào tại runtime. Kiểu TypeScript không phải bộ xác thực dữ liệu JSON; một payload từ mạng có thể chứa giá trị không đúng kiểu dù đã gán nhãn `TaskDisplayPatch`.

### Hai phép cập nhật không phải lúc nào cũng giao hoán

Giả sử hai hành động cùng sửa `title`:

~~~ts
const setA = (task: Task): Task => ({ ...task, title: "A" });
const setB = (task: Task): Task => ({ ...task, title: "B" });

const target = workspace.projects[0].tasks[1];

console.assert(setB(setA(target)).title === "B");
console.assert(setA(setB(target)).title === "A");
~~~

Kết quả phụ thuộc thứ tự. **Hàm thuần không có nghĩa là mọi thay đổi có thể đảo thứ tự**. Với cập nhật trên các trường khác nhau, nhiều phép có thể độc lập về giá trị, nhưng khi chúng còn phụ thuộc quy tắc nghiệp vụ, timestamps hoặc dữ liệu khác, cần xét lại trước khi chạy đồng thời.

## 10. Reducer: diễn đạt thay đổi bằng các hành động có tên

Khi một trạng thái có nhiều kiểu cập nhật, ta có thể định nghĩa một kiểu **Action** và một **reducer** thuần:

~~~ts
type WorkspaceAction =
  | Readonly<{
      type: "task-done-set";
      projectId: string;
      taskId: string;
      done: boolean;
    }>
  | Readonly<{
      type: "task-renamed";
      projectId: string;
      taskId: string;
      title: string;
    }>
  | Readonly<{
      type: "checklist-checked-set";
      projectId: string;
      taskId: string;
      itemId: string;
      checked: boolean;
    }>;

type WorkspaceFailure =
  | UpdateError
  | RenameError
  | ChecklistError;

function reduceWorkspace(
  state: Workspace,
  action: WorkspaceAction
): Result<Workspace, WorkspaceFailure> {
  switch (action.type) {
    case "task-done-set":
      return setTaskDone(
        state,
        action.projectId,
        action.taskId,
        action.done
      );
    case "task-renamed":
      return renameTask(
        state,
        action.projectId,
        action.taskId,
        action.title
      );
    case "checklist-checked-set":
      return setChecklistChecked(
        state,
        action.projectId,
        action.taskId,
        action.itemId,
        action.checked
      );
  }
}
~~~

Mục đích của reducer không phải tạo một `switch` dài chứa toàn bộ logic. Mỗi nhánh chỉ **ủy quyền cho thao tác nghiệp vụ có tên**. Nhờ vậy:

- Tập sự kiện hợp lệ được biểu diễn bằng *discriminated union*.
- Mỗi thao tác có thể kiểm thử riêng.
- Có thể nối các hành động thuần theo thứ tự để tính trạng thái cuối.
- Kết quả lỗi được xử lý rõ ràng thay vì bỏ qua.

### Gấp một chuỗi hành động

Nếu tất cả hành động cần chạy **theo thứ tự** và dừng khi có lỗi:

~~~ts
function applyActions(
  initial: Workspace,
  actions: readonly WorkspaceAction[]
): Result<Workspace, WorkspaceFailure> {
  let current: Result<Workspace, WorkspaceFailure> = ok(initial);

  for (const action of actions) {
    if (!current.ok) return current;
    current = reduceWorkspace(current.value, action);
  }
  return current;
}

const changes: readonly WorkspaceAction[] = [
  { type: "task-renamed", projectId: "p-1",
    taskId: "t-2", title: "Viết hướng dẫn" },
  { type: "task-done-set", projectId: "p-1",
    taskId: "t-2", done: true },
];

const finalState = applyActions(workspace, changes);
console.assert(finalState.ok);
~~~

`current` là biến cục bộ được cập nhật trong hàm. Nó không sửa `initial` hoặc trạng thái bên ngoài. **Sử dụng biến cục bộ không đồng nghĩa có tác dụng phụ quan sát được**; tính thuần phụ thuộc vào hành vi toàn hàm và các hàm được gọi.

Với một hàm `reduce` hoặc `fold` trừu tượng, ta cũng có thể diễn đạt cùng quy tắc. Phiên bản vòng lặp trên làm cơ chế **dừng khi lỗi** rõ hơn và tránh một số lần gọi callback không cần thiết.

## 11. Lens: trừu tượng hóa một tiêu điểm luôn tồn tại

Khi có nhiều phép cập nhật những trường **luôn tồn tại** trong các bản ghi lồng nhau, một khái niệm từ lập trình hàm là **lens**. Ta có thể hình dung lens như một cặp thao tác:

- `get(s)`: đọc **phần đang được tập trung** từ `s`.
- `set(s, a)`: trả về một `s` mới có phần tập trung được thay bằng `a`.

Giao diện đơn giản:

~~~ts
type Lens<S, A> = Readonly<{
  get: (source: S) => A;
  set: (source: S, value: A) => S;
}>;

function modifyLens<S, A>(
  lens: Lens<S, A>,
  source: S,
  transform: (value: A) => A
): S {
  return lens.set(source, transform(lens.get(source)));
}
~~~

Ví dụ nhỏ cho cấu hình:

~~~ts
type AppConfig = Readonly<{
  theme: "light" | "dark";
  notifications: Readonly<{
    emailEnabled: boolean;
    dailyDigest: boolean;
  }>;
}>;

const notificationsLens: Lens<
  AppConfig,
  AppConfig["notifications"]
> = {
  get: (config) => config.notifications,
  set: (config, notifications) =>
    config.notifications === notifications
      ? config
      : { ...config, notifications },
};

const emailEnabledLens: Lens<
  AppConfig["notifications"],
  boolean
> = {
  get: (notifications) => notifications.emailEnabled,
  set: (notifications, emailEnabled) =>
    notifications.emailEnabled === emailEnabled
      ? notifications
      : { ...notifications, emailEnabled },
};
~~~

Hai lens có thể **hợp thành** thành lens đi thẳng tới trường lồng:

~~~ts
function composeLens<S, A, B>(
  outer: Lens<S, A>,
  inner: Lens<A, B>
): Lens<S, B> {
  return {
    get: (source) => inner.get(outer.get(source)),
    set: (source, value) => {
      const oldInnerSource = outer.get(source);
      const nextInnerSource = inner.set(oldInnerSource, value);
      return outer.set(source, nextInnerSource);
    },
  };
}

const config: AppConfig = {
  theme: "dark",
  notifications: {
    emailEnabled: false,
    dailyDigest: true,
  },
};

const emailLens = composeLens(
  notificationsLens,
  emailEnabledLens
);

const changedConfig = modifyLens(
  emailLens,
  config,
  (enabled) => !enabled
);

console.assert(config.notifications.emailEnabled === false);
console.assert(changedConfig.notifications.emailEnabled === true);
console.assert(changedConfig.theme === config.theme);
~~~

Nhờ `composeLens`, người viết logic sử dụng `emailLens` mà không cần tự gọi `get` và `set` ở từng tầng.

### Ba định luật lens

Một lens “đúng luật” thường cần thỏa ba tính chất **về giá trị**:

1. **Get–Put:** đọc rồi ghi lại cùng giá trị không làm thay đổi **ý nghĩa** nguồn.
2. **Put–Get:** ghi một giá trị rồi đọc lại thì nhận đúng giá trị vừa ghi.
3. **Put–Put:** ghi lần lượt `a` rồi `b` có kết quả tương đương với ghi `b` trực tiếp.

\[
\begin{aligned}
\operatorname{set}(s,\operatorname{get}(s)) &\equiv s \\
\operatorname{get}(\operatorname{set}(s,a)) &= a \\
\operatorname{set}(\operatorname{set}(s,a),b)
&\equiv\operatorname{set}(s,b)
\end{aligned}
\]

Với object, `≡` thường là **bằng nội dung**, không bắt buộc cùng tham chiếu. Hai lens trên còn cố gắng giữ nguyên tham chiếu khi không có thay đổi, nhưng đó là một **tối ưu bổ sung**, không phải nội dung cốt lõi của luật lens.

Nếu `set` âm thầm sửa những trường khác, từ chối giá trị hợp lệ hoặc có tác dụng phụ, cần kiểm tra lại các luật và mục đích API trước khi gọi đó là lens.

## 12. Lens không thay thế việc tìm phần tử trong mảng

Lens phù hợp nhất khi một phần **luôn tồn tại và có đúng một vị trí**. Với mảng `tasks`, thao tác “tập trung vào task có ID `t-2`” không chắc thành công: công việc có thể bị xóa, hoặc dữ liệu có thể bị trùng ID.

Không nên dùng một lens tổng quát rồi giả định:

~~~text
workspace.projects[0].tasks[1].details.checklist[1]
~~~

luôn là **mục `c-2`**. Sau thao tác chèn, sắp xếp hoặc lọc, chỉ số có thể trỏ sang phần tử khác.

Những khái niệm optics rộng hơn giúp mô tả sự khác biệt:

| Công cụ | Tiêu điểm | Trường hợp phù hợp |
| --- | --- | --- |
| **Lens** | Một giá trị luôn tồn tại | Trường cố định trong bản ghi |
| **Prism** | Một biến thể có thể có hoặc không | Nhánh `kind: "card"` trong union |
| **Optional/Affine traversal** | Tối đa một giá trị, có thể thiếu | Tìm phần tử theo khóa hoặc trường tùy chọn |
| **Traversal** | Không, một hoặc nhiều giá trị | Cập nhật tất cả task phù hợp predicate |

Tên gọi và API chính xác tùy thư viện, nhưng ý tưởng quan trọng là: **khả năng có hoặc không có tiêu điểm phải xuất hiện trong hợp đồng**. Nếu truy cập theo ID có thể thất bại, hãy làm rõ trả về `Option`/`Result` hoặc chính sách “không đổi” chứ đừng dùng ép kiểu để giả định phần tử luôn có.

### Khi nào không cần thư viện optics?

Nếu ứng dụng chỉ có vài phép cập nhật sâu, những hàm có tên như `setTaskDone`, `renameTask` và `setChecklistChecked` thường dễ đọc hơn một hệ abstraction tổng quát.

Lens hoặc traversal trở nên hữu ích khi **nhiều phép cập nhật lặp lại cùng một đường đi**, khi mô hình dữ liệu có các trường cố định được hợp thành nhiều nơi hoặc khi đội ngũ đã thống nhất cách dùng. Một abstraction chỉ đáng có khi nó giảm độ phức tạp **đối với người bảo trì**, không phải chỉ giảm số ký tự.

## 13. “Viết như đang sửa” bằng copy-on-write có phù hợp không?

Một số thư viện hỗ trợ mô hình **copy-on-write**: người viết thể hiện ý định bằng cú pháp sửa dữ liệu trên một **bản nháp được quản lý**, còn thư viện tạo ra trạng thái mới và giữ nguyên nguồn ban đầu.

Ví dụ ý tưởng theo cú pháp của thư viện như Immer:

~~~ts
// Minh họa khi dự án đã cài thư viện cung cấp produce.
import { produce } from "immer";

const next = produce(workspace, (draft) => {
  const project = draft.projects.find((p) => p.id === "p-1");
  const task = project?.tasks.find((t) => t.id === "t-2");
  if (task) {
    task.done = true;
  }
});
~~~

Trong đoạn này, các phép gán tác động lên **draft** do thư viện quản lý, không phải `workspace` gốc. Đây là ví dụ về cú pháp biểu đạt phép cập nhật; để biên dịch/chạy thật cần import và cài thư viện, đồng thời kiểm tra cách nó xử lý các đối tượng được hỗ trợ.

Điểm cần cân nhắc:

- Có thể giúp tránh nhiều lớp spread trong đoạn cập nhật sâu.
- Vẫn phải xác định **chính sách khi không tìm thấy `project` hoặc `task`**. Ví dụ này bỏ qua nếu thiếu; API nghiệp vụ có thể cần trả lỗi.
- Không thay thế việc xác thực quy tắc nghiệp vụ, quyền sửa và định danh.
- Không nên dùng cú pháp “mutate draft” để suy ra mọi thứ bên ngoài draft cũng được sao chép và bảo vệ.
- Tính năng structural sharing, freezing, patch generation và hiệu năng phụ thuộc phiên bản/cấu hình thư viện; cần đánh giá trong môi trường dự án.

Mục tiêu không phải “cấm” mọi cú pháp gán, mà là **phân biệt việc sửa trạng thái thật đang được chia sẻ với việc mô tả một phép biến đổi tạo ra trạng thái mới**.

## 14. Khi cấu trúc quá sâu: cân nhắc chuẩn hóa dữ liệu

Đôi khi mã cập nhật dài không chỉ do cú pháp. Nó có thể là dấu hiệu **mô hình dữ liệu quá lồng** cho những thao tác thường xuyên.

Ví dụ, nếu nhiều nơi cần tìm công việc bằng ID, có thể tách bảng tra:

~~~ts
type ProjectIndex = Readonly<{
  id: string;
  name: string;
  taskIds: readonly string[];
}>;

type NormalizedWorkspace = Readonly<{
  projectsById: Readonly<Record<string, ProjectIndex>>;
  tasksById: Readonly<Record<string, Task>>;
}>;
~~~

Thay vì duyệt `projects` rồi `tasks`, ta có thể truy cập theo ID:

~~~ts
function markDoneNormalized(
  state: NormalizedWorkspace,
  taskId: string
): Result<NormalizedWorkspace, UpdateError> {
  const task = state.tasksById[taskId];
  if (task === undefined) {
    return err<NormalizedWorkspace, UpdateError>({
      kind: "task-not-found",
      id: taskId,
    });
  }
  if (task.done) return ok(state);

  return ok({
    ...state,
    tasksById: {
      ...state.tasksById,
      [taskId]: { ...task, done: true },
    },
  });
}
~~~

Đây là **chuẩn hóa dữ liệu**: quan hệ giữa dự án và công việc được biểu diễn bằng `taskIds` thay vì lồng toàn bộ object `Task`. Ưu điểm là dễ định vị theo ID và tránh các bản sao dữ liệu trùng lặp ở nhiều nhánh.

Nhưng nó tạo thêm trách nhiệm:

- Duy trì tính nhất quán giữa `taskIds` và `tasksById`.
- Xử lý trường hợp ID trong quan hệ không tồn tại trong bảng.
- Giữ thứ tự hiển thị riêng nếu `taskIds` mang thứ tự.
- Khi xóa task, quyết định có xóa mọi tham chiếu và dữ liệu liên quan hay không.

Một object `Record` được spread vẫn có thể phải **sao chép nhiều khóa**; chuẩn hóa giảm đường đi cập nhật, **không bảo đảm độ phức tạp hằng số về chi phí sao chép**. Với dữ liệu rất lớn, có thể cân nhắc cấu trúc bền vững (*persistent data structures*) hoặc cơ sở dữ liệu phù hợp.

### Chọn mô hình theo thao tác thực sự phổ biến

Nếu phần lớn màn hình hiển thị **toàn bộ cây dự án** và chỉ cập nhật hiếm khi, cấu trúc lồng nhau có thể là mô hình dễ đọc nhất. Nếu phần lớn thao tác đều **tìm/chỉnh task theo ID** từ nhiều nơi, chuẩn hóa có thể đơn giản hóa mã và giảm tình trạng lưu cùng một task ở nhiều vị trí.

Không nên chuẩn hóa chỉ vì mọi thứ lồng nhau đều “xấu”, hoặc cố giữ mọi thứ lồng sâu chỉ vì đó là dữ liệu JSON đã nhận. Mô hình là một quyết định thiết kế dựa trên **truy vấn, cập nhật, tính nhất quán và cách sử dụng**.

## 15. Chi phí: không phải cập nhật bất biến luôn tốn O(n) của toàn hệ thống

Với một **chuỗi object cố định** từ root tới một trường, spread thường sao chép các object trên **đường đi**. Nếu chiều sâu là `d`, số tầng cần tạo mới thường theo `d`, nhưng chi phí còn phụ thuộc số trường được sao chép ở mỗi object.

Với **mảng**, `map` hoặc `slice`/spread tạo một mảng mới có chi phí tỷ lệ số phần tử của mảng đó, ngay cả khi chỉ một phần tử đổi. Với `modifyTask` ở mục 5:

- Tìm dự án bằng `findIndex` duyệt tối đa `p` dự án.
- Tìm task bằng `findIndex` duyệt tối đa `t` task trong dự án.
- Khi thay đổi, tạo một mảng dự án mới kích thước `p` và mảng task mới kích thước `t`.
- Chỉ tạo lại đúng một `Task`, một `Project` và một `Workspace`; các nhánh còn lại được chia sẻ.

Vì vậy, chi phí thời gian và bộ nhớ phụ thuộc **kích thước những mảng trên đường đi**, không chỉ số tầng. Nếu `projects` và `tasks` đều rất lớn, việc sao chép các mảng này có thể đáng kể.

### Tránh tạo trạng thái mới khi giá trị không đổi

~~~ts
function setLabelIfMissing(
  task: Task,
  label: string
): Task {
  if (task.labels.includes(label)) return task;
  return {
    ...task,
    labels: [...task.labels, label],
  };
}
~~~

Với cùng dữ liệu đầu vào ổn định, hàm chỉ thêm nhãn khi chưa có. Nhờ trả nguyên `task` khi không đổi, helper `modifyTask` có thể tránh dựng lại root. Điều này có ích khi UI dùng tham chiếu để xác định phần dữ liệu nào cần cập nhật.

Tuy nhiên, **không được lấy `===` làm tiêu chuẩn duy nhất cho tính đúng**: khác tham chiếu không có nghĩa nội dung khác, và cùng tham chiếu không bảo đảm dữ liệu không bị mã khác sửa. Khi cần, hãy kiểm tra **giá trị nghiệp vụ** bằng các thuộc tính cụ thể hoặc phép so sánh phù hợp.

### Cân nhắc chi phí trừu tượng

Hàm cập nhật tổng quát, lens, traversal, copy-on-write và persistent collections đều có chi phí: phân bổ object, tạo closure, học API hoặc mã hóa thêm metadata. Tối ưu nên dựa trên **đường cập nhật nóng thực tế** và các phép đo, không chỉ vào số lượng spread trong một đoạn mã.

## 16. Cập nhật cục bộ và cập nhật bền vững khác nhau

Hàm `setTaskDone` tạo ra một **giá trị Workspace mới trong bộ nhớ**. Nó chưa hề ghi vào cơ sở dữ liệu. Nếu hai người cùng sửa task, cả hai có thể bắt đầu từ cùng snapshot:

~~~text
                  Workspace revision 12
                      /         \
                     /           \
            Người A               Người B
       đổi title thành X       đổi title thành Y
          snapshot A             snapshot B
                     \           /
                      \         /
                Cả hai cố lưu
~~~

Nếu backend không kiểm soát xung đột, thay đổi của một người có thể ghi đè thay đổi của người kia. **Tính bất biến của dữ liệu trong bộ nhớ không tự bảo đảm nhất quán khi nhiều người cùng cập nhật.**

Một mẫu hợp đồng lưu đơn giản là **optimistic concurrency control**:

~~~ts
type PersistedWorkspace = Readonly<{
  revision: number;
  state: Workspace;
}>;

type SaveResult =
  | Readonly<{ ok: true; revision: number }>
  | Readonly<{ ok: false; kind: "version-conflict" }>;

type WorkspaceStore = Readonly<{
  load: () => Promise<PersistedWorkspace>;
  saveIfRevisionMatches: (
    expectedRevision: number,
    next: Workspace
  ) => Promise<SaveResult>;
}>;

async function persistTaskDone(
  store: WorkspaceStore,
  projectId: string,
  taskId: string,
  done: boolean
): Promise<Result<SaveResult, UpdateError>> {
  const snapshot = await store.load();
  const changed = setTaskDone(
    snapshot.state, projectId, taskId, done
  );
  if (!changed.ok) return changed;

  const saved = await store.saveIfRevisionMatches(
    snapshot.revision,
    changed.value
  );
  return ok(saved);
}
~~~

Ở đây **lớp lưu trữ có tác dụng phụ** nằm ngoài `setTaskDone` thuần. `saveIfRevisionMatches` là một **hợp đồng phải được thực thi nguyên tử ở tầng lưu trữ**; tên hàm và kiểu TypeScript không tự cung cấp tính nguyên tử.

Nếu nhận `version-conflict`, ứng dụng có thể tải lại, hiển thị xung đột, hoặc **áp dụng lại hành động nghiệp vụ trên snapshot mới** nếu việc đó an toàn. Không nên tự động ghi đè toàn bộ trạng thái bằng dữ liệu cũ.

Việc sửa title, cập nhật checklist và thêm nhãn có thể có **quy tắc giải quyết xung đột khác nhau**. Ví dụ thêm một nhãn có thể idempotent theo ID nhãn, còn thay title có thể cần quyết định người dùng nào thắng. Quy luật và chính sách này phải được thiết kế, không thể suy ra từ việc dùng spread hoặc reducer.

## 17. Kiểm thử: giá trị, tính bất biến, tham chiếu và trường hợp lỗi

Với thao tác cập nhật dữ liệu lồng nhau, chỉ kiểm tra “trường `done` đã bằng `true`” là chưa đủ. Hãy kiểm tra cả **đầu vào cũ** và **nhánh không liên quan**.

~~~ts
const outcome = setTaskDone(workspace, "p-1", "t-2", true);
console.assert(outcome.ok);

if (outcome.ok) {
  const next = outcome.value;

  // Giá trị nghiệp vụ đúng.
  console.assert(next.projects[0].tasks[1].done === true);

  // Đầu vào không bị sửa.
  console.assert(workspace.projects[0].tasks[1].done === false);

  // Những nhánh không đổi được dùng lại.
  console.assert(next.projects[1] === workspace.projects[1]);
  console.assert(
    next.projects[0].tasks[0] ===
    workspace.projects[0].tasks[0]
  );

  // Những nhánh bị thay đổi có tham chiếu mới.
  console.assert(next !== workspace);
  console.assert(next.projects[0] !== workspace.projects[0]);
  console.assert(
    next.projects[0].tasks[1] !== workspace.projects[0].tasks[1]
  );
}
~~~

### Kiểm thử khi không tìm thấy đường dẫn

~~~ts
const missingProject = setTaskDone(
  workspace, "khong-co-du-an", "t-2", true
);
const missingTask = setTaskDone(
  workspace, "p-1", "khong-co-task", true
);

console.assert(!missingProject.ok);
if (!missingProject.ok) {
  console.assert(missingProject.error.kind === "project-not-found");
}

console.assert(!missingTask.ok);
if (!missingTask.ok) {
  console.assert(missingTask.error.kind === "task-not-found");
}
~~~

### Những bất biến đáng kiểm tra bằng thuộc tính

- **Không làm thay đổi input:** trước và sau khi gọi hàm, dữ liệu nguồn giữ nguyên giá trị.
- **Đúng mục tiêu:** chỉ task có ID được chọn thay đổi; task khác không đổi.
- **Không tự thêm hoặc xóa phần tử:** phép cập nhật không làm đổi số lượng dự án, task hoặc checklist nếu đó không phải mục đích.
- **ID không thay đổi:** khóa định danh của task được cập nhật vẫn giữ nguyên.
- **Idempotent ở mức giá trị:** đặt `done=true` hai lần cho cùng kết quả như một lần, nếu không có quy tắc phụ thêm.
- **Phần tử thiếu có chính sách rõ:** báo lỗi hay không đổi có chủ đích, không thành công giả.
- **Thứ tự mảng ổn định:** thao tác đổi một trường không tự sắp xếp lại danh sách.
- **Tính hợp thành:** một chuỗi hành động thuần cho kết quả nhất quán khi thực thi đúng thứ tự.

Kiểm thử thuộc tính có thể tạo nhiều dữ liệu lồng nhau, ID và hành động ngẫu nhiên để tìm phản ví dụ. Nhưng công cụ kiểm thử không thay thế **hợp đồng dữ liệu**: nếu hệ thống cho phép ID trùng, phải nêu rõ hành vi mong muốn khi chọn theo ID.

### Không nhầm kiểm thử thuần với kiểm thử lưu trữ

Các kiểm thử trên không chứng minh backend xử lý version conflict đúng, thao tác lưu có nguyên tử hay giao diện đồng bộ dữ liệu giữa thiết bị. Những vấn đề đó cần kiểm thử tích hợp hoặc hệ thống với cấu hình hạ tầng tương ứng.

## 18. Những sai lầm thường gặp và cách nhận diện

| Dấu hiệu | Vấn đề tiềm ẩn | Cách cải thiện |
| --- | --- | --- |
| `state.projects[0].tasks[1].done = true` | Sửa trực tiếp dữ liệu dùng chung | Tạo trạng thái mới hoặc dùng draft do thư viện quản lý đúng cách |
| Nhiều tầng `map` sao chép ở nhiều nơi | Logic định vị bị lặp, khó bảo trì | Đặt tên helper theo đường đi hoặc thao tác nghiệp vụ |
| `map` không tìm thấy phần tử vẫn trả “thành công” | Lỗi dữ liệu hoặc xung đột bị che mất | Trả `Option`/`Result` với chính sách rõ |
| `Partial<Task>` mở cho mọi trường | Người gọi có thể thay ID và dữ liệu không hợp lệ | Giới hạn patch vào những trường được phép |
| Tạo lại root dù không có thay đổi | UI và bộ nhớ làm việc thừa | Trả nguyên tham chiếu cũ nếu không đổi |
| Ép `!` sau `find` | Giả định phần tử tồn tại mà không kiểm tra | Xử lý trường hợp thiếu tường minh |
| Sao chép nông rồi sửa đối tượng con được chia sẻ | Đầu vào cũ bị thay đổi gián tiếp | Dựng lại mọi nút trên đường đi cần sửa |
| Dùng index làm định danh lâu dài | Thay đổi thứ tự làm cập nhật nhầm mục | Dùng khóa ổn định và xác thực duy nhất |
| Clone sâu toàn bộ trạng thái cho một trường | Chi phí lớn, mất nhiều tham chiếu | Structural sharing hoặc cấu trúc phù hợp |
| Tin rằng `Readonly` bảo vệ runtime hoàn toàn | Dữ liệu ngoài vẫn có thể bị sửa | Kiểm soát quyền sở hữu, xác thực hoặc đóng băng khi cần |
| Tin rằng trạng thái bất biến không có lost update | Hai request có thể cùng ghi từ snapshot cũ | Revision/transaction và chính sách xung đột |

Mục tiêu không phải dùng một kỹ thuật cho mọi dòng code. Với cấu trúc nhỏ, một phép spread ngắn có thể dễ đọc hơn lens. Với dữ liệu bảng lớn, chuẩn hóa có thể giảm công việc định vị. Với một thao tác nghiệp vụ quan trọng, hàm có tên rõ ràng và kiểu lỗi tường minh thường đáng giá hơn một API cập nhật cực kỳ tổng quát.

## 19. Bài tập thực hành

### Bài 1 — Cập nhật một trường mà không sửa input

Dựa trên `Workspace` mẫu, viết một hàm `renameProject(state, projectId, name)`. Yêu cầu:

- Tạo trạng thái mới khi tên thật sự đổi.
- Không sửa dữ liệu đầu vào.
- Giữ nguyên tham chiếu của các dự án khác.
- Trả lỗi rõ nếu không tìm thấy dự án.
- Không thay `id` hoặc `tasks`.

Kiểm tra trường hợp dự án có tên mới trùng tên cũ.

### Bài 2 — Cập nhật checklist bằng đường dẫn ID

Sử dụng `setChecklistChecked` để đặt `c-1` thành `true` trong task `t-2` của dự án `p-1`. Kiểm tra mục `c-2` và dự án `p-2` không đổi. Thử tìm `c-99` và giải thích vì sao kết quả cần là lỗi chứ không phải một trạng thái mới giống trạng thái cũ được xem như thành công.

### Bài 3 — Thêm nhãn không trùng

Viết `addTaskLabel(state, projectId, taskId, label)` bằng `modifyTask`. Chuẩn hóa nhãn theo quy tắc tự chọn, báo lỗi nếu nhãn rỗng, và **không thêm hai lần** nếu nhãn đã có. Kiểm tra bất biến `labels` và tham chiếu của task khi gọi lại với cùng nhãn.

### Bài 4 — Bảo vệ khóa định danh

Thử gọi `modifyTask` với callback trả về `{ ...task, id: "t-other" }`. Dự đoán kết quả. Vì sao hàm cập nhật thông thường nên từ chối thay ID, trong khi một thao tác **đổi định danh** có thể cần chính sách riêng về những nơi đang tham chiếu tới ID cũ?

### Bài 5 — Lens và ba định luật

Từ `notificationsLens` và `emailEnabledLens`, hợp thành `emailLens`. Với `config` mẫu, kiểm tra ba quy luật Get–Put, Put–Get, Put–Put theo **giá trị cấu hình**, không chỉ theo `===`. Thử thêm logic phụ khiến setter tự đổi `dailyDigest`; chỉ ra luật nào có thể bị vi phạm.

### Bài 6 — Reducer và thứ tự cập nhật

Tạo chuỗi hành động: đổi tiêu đề task, đánh dấu hoàn thành và đặt checklist `c-2` là hoàn thành. Dùng `applyActions` để tính trạng thái cuối. Sau đó đổi thứ tự hai hành động **cùng sửa tiêu đề** thành hai giá trị khác nhau, và giải thích vì sao kết quả có thể thay đổi dù reducer thuần.

### Bài 7 — Chuẩn hóa hay giữ lồng nhau?

Giả sử ứng dụng có 10.000 dự án và mỗi dự án có nhiều task. Nhân viên thường tìm task theo ID để đổi trạng thái; màn hình khác cần hiển thị toàn bộ task của một dự án theo thứ tự. Hãy so sánh một mô hình lồng nhau với mô hình `projectsById`/`tasksById`. Nêu cách giữ thứ tự và cách xử lý việc xóa task khỏi cả bảng lẫn danh sách tham chiếu.

### Bài 8 — Cập nhật từ hai thiết bị

Thiết bị A và B đều đọc revision `7`. A đổi tiêu đề, B đánh dấu task hoàn thành. Mô tả điều gì xảy ra nếu cả hai ghi đè toàn bộ Workspace. Thiết kế cách dùng `saveIfRevisionMatches` và đề xuất chính sách tải lại hoặc áp dụng lại hành động sau xung đột. Giải thích vì sao **việc có hai phép cập nhật thuần** chưa đủ để bảo đảm không mất dữ liệu.

### Bài 9 — Xác định ranh giới tác dụng phụ

Thiết kế một hành động “đánh dấu hoàn thành và gửi thông báo”. Phần nào nên là phép chuyển dữ liệu thuần? Phần nào cần I/O? Nếu gửi thông báo thất bại sau khi lưu trạng thái, bạn sẽ xử lý như thế nào để tránh gửi trùng hoặc bỏ sót công việc khi retry?

## 20. Quy trình chọn cách cập nhật phù hợp

Khi cần thay đổi dữ liệu lồng nhau, hãy đi theo các câu hỏi thực tế:

1. **Đích cập nhật có chắc tồn tại không?** Nếu không, chọn rõ kết quả lỗi, không đổi hoặc tạo mới.
2. **Định danh có ổn định không?** Ưu tiên ID thay cho vị trí mảng nếu dữ liệu có thể chèn, xóa, sắp xếp.
3. **Thao tác có bất biến nghiệp vụ không?** Giới hạn trường được sửa, xác thực input, giữ các trường không liên quan.
4. **Cần tạo lại những nhánh nào?** Chỉ dựng lại đường đi có thay đổi và dùng chung các nhánh còn lại.
5. **Cập nhật có lặp lại ở nhiều nơi không?** Nếu có, tạo helper có tên hoặc abstraction đơn giản theo đúng hợp đồng.
6. **Độ sâu đến từ cú pháp hay mô hình dữ liệu?** Nếu thao tác chủ yếu theo ID, cân nhắc chuẩn hóa; nếu cần toàn cây, giữ dữ liệu lồng nhau có thể tự nhiên hơn.
7. **Có lưu vào hệ thống ngoài không?** Tách phép tính thuần khỏi I/O và quản lý revision, giao dịch, xung đột, retry.
8. **Đã kiểm tra cả giá trị lẫn tính bất biến chưa?** Thử đường dẫn thiếu, nhánh không đổi, không-op, ID trùng và các thao tác cùng sửa một trường.

Không nhất thiết bắt đầu bằng lens, reducer tổng quát hay một thư viện immutable. Bắt đầu bằng **một hàm có tên rõ, một kiểu dữ liệu rõ và một hợp đồng cập nhật đúng**; chỉ đưa thêm abstraction khi các thao tác lặp lại đủ nhiều để làm mô hình đơn giản hơn.

## Ghi nhớ

**Cập nhật dữ liệu lồng nhau theo phong cách hàm không phải sao chép toàn bộ đối tượng ở mỗi lần thay đổi.** Ta thường chỉ tạo lại những phần nằm trên đường đi tới trường được sửa, còn những nhánh không đổi được **chia sẻ cấu trúc**. Điều đó giúp giữ trạng thái cũ có ý nghĩa, giảm cập nhật ngoài ý muốn và hỗ trợ suy luận bằng hàm thuần.

Để mô hình vẫn dễ hiểu, hãy **đặt tên thao tác theo nghiệp vụ**, xử lý rõ đường dẫn thiếu, bảo vệ khóa định danh và những quy tắc bất biến, phân biệt giá trị với tham chiếu, và không lạm dụng abstraction. Lens, traversal, reducer, copy-on-write và chuẩn hóa dữ liệu đều là các công cụ có đánh đổi — không phải mục tiêu tự thân. Cuối cùng, hãy luôn tách **tính trạng thái mới trong bộ nhớ** khỏi **ghi trạng thái bền vững**, bởi tính bất biến không tự giải quyết xung đột đồng thời, giao dịch hay tác dụng phụ của hệ thống thực.
