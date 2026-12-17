# Quản lý quan hệ giữa các tập thực thể bằng định danh

Một màn hình Angular quản lý công việc thường cần hiển thị tên dự án, người được giao, các nhãn và danh sách nhiệm vụ. Dữ liệu ban đầu có thể trông rất đơn giản: mỗi nhiệm vụ chứa luôn object dự án, object người được giao và mảng object nhãn. Nhưng khi người dùng đổi tên một thành viên, chuyển nhiệm vụ sang dự án khác hoặc sửa tên nhãn, nhiều bản sao lồng nhau sẽ bắt đầu không nhất quán.

**Cách giải quyết cốt lõi:** lưu từng loại thực thể ở **một tập chuẩn hóa**; biểu diễn quan hệ bằng **ID**; sau đó dùng NgRx selectors tạo **read model** đầy đủ cho Angular template. Entity State/Entity Adapter giúp quản lý các tập bản ghi; chúng không tự làm nhiệm vụ database có khóa ngoại, không tự join quan hệ và không tự bảo vệ quyền truy cập.

Bài thuộc chương **Entity state** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun nghiên cứu cách tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS, NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **“Quản lý quan hệ giữa các tập thực thể bằng định danh”**.

Sau bài học, bạn có thể:

- Phân biệt **entity**, **entity collection**, **foreign-key-like ID**, **join entity** và **view model**.
- Mô hình hóa quan hệ một-một, một-nhiều, nhiều-một và nhiều-nhiều mà không tạo các bản sao writable độc lập.
- Thiết kế EntityState và NgRx Entity Adapter cho nhiều tập bản ghi cùng feature.
- Tạo selector lấy entity theo ID, ghép thông tin dự án/người/nhãn, xử lý quan hệ thiếu, loading và error.
- Chọn nơi lưu quan hệ (foreign key trên child hay join table), nơi lưu index dẫn xuất và ranh giới cập nhật.
- Xử lý thêm/sửa/xóa/move quan hệ bằng actions + reducer bất biến, đồng thời theo hợp đồng backend.
- Tránh response HTTP cũ làm lẫn tập dữ liệu giữa workspace hoặc phiên đăng nhập.
- Dùng cùng relational selectors qua Observable/AsyncPipe hoặc Signal ở phiên bản NgRx hỗ trợ.
- Kiểm thử tính toàn vẹn, chuyển trạng thái, selector memoization và phạm vi riêng tư.

## 1. Vấn đề của object lồng nhau: một sự thật xuất hiện ở nhiều nơi

Giả sử API trả các nhiệm vụ sau:

~~~typescript
// Mẫu ANTI-PATTERN nếu lưu nguyên dưới dạng nguồn writable.
const tasks = [
  {
    id: 't1',
    title: 'Thiết kế bộ lọc',
    project: { id: 'p1', name: 'Cổng quản trị' },
    assignee: { id: 'u1', displayName: 'An' },
    labels: [
      { id: 'l1', name: 'Gấp' },
      { id: 'l2', name: 'Frontend' },
    ],
  },
  {
    id: 't2',
    title: 'Sửa lỗi đăng nhập',
    project: { id: 'p1', name: 'Cổng quản trị' },
    assignee: { id: 'u1', displayName: 'An' },
    labels: [{ id: 'l1', name: 'Gấp' }],
  },
];
~~~

Đổi tên thành viên `u1` từ **An** thành **An Nguyễn** đòi cập nhật cả `tasks[0].assignee` lẫn `tasks[1].assignee`. Một component có thể cập nhật t1 nhưng quên t2. Cùng một thành viên tồn tại dưới nhiều object có thể bị cập nhật không đồng bộ, hoặc backend response cũ ghi đè tên mới ở một chỗ.

~~~mermaid
flowchart LR
  T1["Task t1"] --> U1A["Bản sao user u1: An"]
  T2["Task t2"] --> U1B["Bản sao user u1: An"]
  T1 --> P1A["Bản sao project p1"]
  T2 --> P1B["Bản sao project p1"]
~~~

Vấn đề không phải object lồng nhau bị cấm tuyệt đối. Một response DTO hoặc view model có thể lồng dữ liệu rất hợp lý. Vấn đề phát sinh khi **nhiều bản sao cùng tự nhận là nguồn cập nhật** của cùng một entity.

### Thiết kế chuẩn hóa hơn

~~~text
projects
  p1 -> { id:"p1", name:"Cổng quản trị", ownerMemberId:"u1" }

members
  u1 -> { id:"u1", displayName:"An" }

tasks
  t1 -> { id:"t1", projectId:"p1", assigneeMemberId:"u1", ... }
  t2 -> { id:"t2", projectId:"p1", assigneeMemberId:"u1", ... }

labels
  l1 -> { id:"l1", name:"Gấp" }
  l2 -> { id:"l2", name:"Frontend" }

taskLabelLinks
  (t1,l1), (t1,l2), (t2,l1)

UI chỉ tạo TaskDetailsVm bằng cách ghép theo ID.
~~~

Giờ đổi tên thành viên chỉ cần một bản ghi ở `members['u1']`. Các selector đọc `members` và `tasks` có thể tái tạo view model mới khi nguồn thay đổi. Không phải chạy một effect đi tìm rồi sửa mọi object user đã bị sao chép.

## 2. Entity, collection, ID và quan hệ: định nghĩa rõ

- **Entity:** một đối tượng có identity ổn định trong miền nghiệp vụ, ví dụ nhiệm vụ `t1` hoặc thành viên `u1`.
- **Entity ID:** định danh bền vững đủ để tham chiếu entity trong phạm vi được xác định. ID khác với vị trí của phần tử trong một mảng.
- **Entity collection:** tập các entity cùng loại, có thể chuẩn hóa theo `ids` và `entities`.
- **Foreign-key-like field:** trường lưu ID của entity liên quan, ví dụ `task.projectId`.
- **Join entity/link:** bản ghi kết nối hai entity khi quan hệ nhiều-nhiều, ví dụ `{taskId:'t1',labelId:'l1'}`.
- **Derived view model:** dữ liệu đã ghép để render, ví dụ `{taskTitle,projectName,assigneeName,labelNames}`. Không nên coi đây là một tập canonical writable mới.
- **Referential integrity:** quy tắc bảo đảm ID tham chiếu đến entity tồn tại và thuộc scope hợp lệ, hoặc được phép vắng mặt theo contract.

Một entity có thể có ID giống nhau ở hai tenant. Khi đó phải xác định **identity có phải ghép với tenant/workspace hay không**. Không tự tin rằng `id='t1'` là duy nhất toàn hệ thống nếu backend chỉ bảo đảm unique trong workspace.

### Vì sao không dùng index mảng làm ID?

~~~typescript
// PHẢN VÍ DỤ: lưu mối quan hệ dựa trên vị trí.
const selectedTaskIndex = 2;

// Khi sort/filter/insert:
tasks.sort(...);
// Index 2 có thể trỏ sang task khác.
~~~

Định danh phải có ý nghĩa độc lập với thứ tự hiển thị. Khi sort hoặc phân trang thay đổi, `selectedTaskId='t3'` vẫn tham chiếu đúng task; `selectedTaskIndex=2` thì không.

## 3. Các loại quan hệ giữa các tập thực thể

| Loại | Ví dụ | Mô hình ID thường dùng | Ghi chú |
|---|---|---|---|
| Một-một | User ↔ profile | `profile.userId` hoặc `user.profileId` | Chọn owner rõ, tránh hai field đồng bộ hai chiều vô điều kiện |
| Một-nhiều | Project → Tasks | `task.projectId` | Các task con truy ngược qua index/filter theo project ID |
| Nhiều-một | Task → Assignee | `task.assigneeMemberId` | Nhiều task có cùng một member ID |
| Nhiều-nhiều | Task ↔ Labels | Join entities `{taskId,labelId}` hoặc một tập ID chuẩn | Link có vòng đời/quyền ghi riêng |
| Tùy chọn | Task có thể chưa được giao | `assigneeMemberId: string | null` | `null` nghĩa là unassigned, không có nghĩa member bị thiếu trong cache |
| Phân cấp | Folder → parent folder | `folder.parentId` | Cần chặn chu trình khi nghiệp vụ yêu cầu DAG/tree |
| Xuyên phạm vi | Task → Project trong workspace | `task.projectId` + scope | Không được join dữ liệu tenant A với tenant B |

Một ID duy nhất trên child thường đủ cho quan hệ một-nhiều:

~~~text
Project p1
   ^
   | task.projectId
   +---- Task t1
   +---- Task t2

Đừng vừa lưu:
  project.taskIds = ["t1","t2"]
vừa lưu:
  task.projectId = "p1"
như HAI nguồn writable độc lập nếu không có cơ chế nhất quán.
~~~

Có thể giữ `project.taskIds` như **index dẫn xuất/cache** khi yêu cầu hiệu năng, nhưng nó cần một owner và chính sách cập nhật; nếu không, việc chuyển t2 từ p1 sang p2 có thể khiến t2 xuất hiện ở cả hai dự án.

### Chọn hướng lưu khóa quan hệ

Với Project → Tasks, một field `task.projectId` có nghĩa rõ: mỗi task thuộc đúng một project. Với Task ↔ Labels, mỗi task có nhiều label và mỗi label gắn cho nhiều task; nên cân nhắc một join collection khi cần cập nhật/đếm/kiểm thử link độc lập. Không có quy tắc “mọi quan hệ phải thành bảng riêng” ở phía client; chọn dựa trên ý nghĩa nghiệp vụ và API.

## 4. NgRx EntityState quản lý collection, không tự quản lý relationship

NgRx Entity cung cấp cấu trúc **`EntityState<T>`** thường gồm:

~~~typescript
import { EntityState } from '@ngrx/entity';

interface Member {
  readonly id: string;
  readonly displayName: string;
}

type MembersState = EntityState<Member>;

// Ý nghĩa cấu trúc:
// {
//   ids: ['u1', 'u2'],
//   entities: {
//     u1: {id:'u1',displayName:'An'},
//     u2: {id:'u2',displayName:'Bình'}
//   }
// }
~~~

**`ids`** lưu thứ tự ID; **`entities`** cho phép lookup theo key. Adapter có helpers như `addOne`, `upsertOne`, `updateOne`, `removeOne`, `removeMany`, `setAll`. Nhưng adapter không biết:

- Task thuộc Project nào.
- Nếu xóa Label, những TaskLabelLink nào phải xóa hoặc giữ tombstone.
- Nếu xóa Member, assignment phải chuyển sang null, giữ ghost hay bị chặn.
- Link có thuộc tenant/workspace được phép hay không.
- Response đã lỗi thời so với request đang hiển thị hay chưa.

**NgRx Entity là công cụ cập nhật một tập entity bất biến; quan hệ và toàn vẹn dữ liệu vẫn là trách nhiệm của mô hình state, reducer, Effect và backend.**

### Hai cực đoan cần tránh

1. **Không chuẩn hóa:** lặp object user/project ở từng task khiến cập nhật phân tán và khó nhất quán.
2. **Chuẩn hóa máy móc mọi value:** chỉ vì có một object `{x,y}` không có nghĩa nó là một entity cần ID/store riêng. Một địa chỉ immutable thuộc độc quyền một order có thể hợp lý dưới dạng value object lồng trong entity nếu không được chia sẻ hoặc cập nhật riêng.

Một cách quyết định: “Đối tượng này có identity độc lập, được tham chiếu từ nhiều nơi hoặc được cập nhật độc lập không?” Nếu có, normalized entity có thể hữu ích.

## 5. Mô hình dữ liệu xuyên tập: Project, Task, Member, Label và Link

Giả sử mỗi workspace chứa nhiều dự án, thành viên, nhiệm vụ và nhãn. Backend trả một snapshot trong cùng phạm vi đã xác minh.

~~~typescript
// workspace-graph.models.ts
export interface WorkspaceProject {
  readonly id: string;
  readonly workspaceId: string;
  readonly name: string;
  readonly ownerMemberId: string;
}

export interface WorkspaceMember {
  readonly id: string;
  readonly workspaceId: string;
  readonly displayName: string;
  readonly version: number;
}

export type TaskStatus = 'todo' | 'doing' | 'done';

export interface WorkspaceTask {
  readonly id: string;
  readonly projectId: string;
  readonly title: string;
  readonly assigneeMemberId: string | null;
  readonly status: TaskStatus;
  readonly version: number;
}

export interface WorkspaceLabel {
  readonly id: string;
  readonly workspaceId: string;
  readonly name: string;
}

export interface TaskLabelLink {
  readonly id: string;
  readonly taskId: string;
  readonly labelId: string;
}

export interface WorkspaceGraphSnapshot {
  readonly projects: readonly WorkspaceProject[];
  readonly members: readonly WorkspaceMember[];
  readonly tasks: readonly WorkspaceTask[];
  readonly labels: readonly WorkspaceLabel[];
  readonly taskLabelLinks: readonly TaskLabelLink[];
}
~~~

Các trường tham chiếu:

~~~mermaid
erDiagram
    WORKSPACE_PROJECT ||--o{ WORKSPACE_TASK : "task.projectId"
    WORKSPACE_MEMBER ||--o{ WORKSPACE_PROJECT : "project.ownerMemberId"
    WORKSPACE_MEMBER |o--o{ WORKSPACE_TASK : "task.assigneeMemberId"
    WORKSPACE_TASK ||--o{ TASK_LABEL_LINK : "link.taskId"
    WORKSPACE_LABEL ||--o{ TASK_LABEL_LINK : "link.labelId"
~~~

`TaskLabelLink` là **một entity quan hệ**. Nếu backend cung cấp link ID chính thức, dùng ID đó. Nếu không, có thể tạo khóa composite từ cặp ID:

~~~typescript
export function taskLabelLinkId(
  taskId: string,
  labelId: string,
): string {
  // Mã hóa cấu trúc tuple tránh các va chạm nối chuỗi
  // như 'a:b' + 'c' so với 'a' + 'b:c'.
  return JSON.stringify([taskId, labelId]);
}

const link: TaskLabelLink = {
  id: taskLabelLinkId('t1', 'l1'),
  taskId: 't1',
  labelId: 'l1',
};
~~~

Cách này bảo đảm cùng tuple tạo cùng key theo biểu diễn chuỗi JSON của hai ID. Nó không biến link thành record có định danh bền vững xuyên hệ thống nếu backend có lifecycle riêng; khi một link có thêm `createdBy`, `createdAt`, quyền hoặc metadata, cân nhắc ID được server cung cấp.

**Không ghép `taskId + ':' + labelId` mà bỏ qua khả năng ID chứa dấu `:`.** Nếu ID vốn là UUID theo hợp đồng được kiểm soát, rủi ro khác; tuy nhiên encode tuple rõ ràng giúp tránh một lỗi dễ bỏ sót.

## 6. Chuẩn hóa nhiều tập trong một feature state

Để dễ theo dõi bài học, ta dùng một feature `workspaceGraph` với **năm collection độc lập** bên trong, cộng metadata của lượt tải. NgRx không bắt buộc phải gom tất cả vào một reducer; ứng dụng lớn có thể chia thành nhiều feature. Điều bắt buộc là các relation selectors có thể đọc đúng phạm vi đã đăng ký.

~~~typescript
// workspace-graph.adapters.ts
import {
  createEntityAdapter,
  EntityState,
} from '@ngrx/entity';
import {
  WorkspaceProject,
  WorkspaceMember,
  WorkspaceTask,
  WorkspaceLabel,
  TaskLabelLink,
} from './workspace-graph.models';

export const projectsAdapter =
  createEntityAdapter<WorkspaceProject>({
    selectId: (project) => project.id,
    sortComparer: false,
  });

export const membersAdapter =
  createEntityAdapter<WorkspaceMember>({
    selectId: (member) => member.id,
    sortComparer: false,
  });

export const tasksAdapter =
  createEntityAdapter<WorkspaceTask>({
    selectId: (task) => task.id,
    sortComparer: false,
  });

export const labelsAdapter =
  createEntityAdapter<WorkspaceLabel>({
    selectId: (label) => label.id,
    sortComparer: false,
  });

export const linksAdapter =
  createEntityAdapter<TaskLabelLink>({
    selectId: (link) => link.id,
    sortComparer: false,
  });

export type ProjectsCollection = EntityState<WorkspaceProject>;
export type MembersCollection = EntityState<WorkspaceMember>;
export type TasksCollection = EntityState<WorkspaceTask>;
export type LabelsCollection = EntityState<WorkspaceLabel>;
export type LinksCollection = EntityState<TaskLabelLink>;
~~~

Với `sortComparer:false`, adapter không tự áp sort theo nghiệp vụ. `selectAll` trả theo thứ tự `ids` hiện hành; nếu UI cần “task mới cập nhật gần nhất”, viết selector có sorting rõ ràng hoặc chọn comparer thích hợp. Không ngầm coi thứ tự nhận từ API là một invariant bền vững.

### Feature state có scope và request identity

~~~typescript
// workspace-graph.state.ts
import {
  ProjectsCollection,
  MembersCollection,
  TasksCollection,
  LabelsCollection,
  LinksCollection,
  projectsAdapter,
  membersAdapter,
  tasksAdapter,
  labelsAdapter,
  linksAdapter,
} from './workspace-graph.adapters';

export type GraphStatus =
  | 'idle' | 'loading' | 'ready' | 'error';

export interface WorkspaceGraphState {
  readonly workspaceId: string | null;
  readonly sessionEpoch: number;
  readonly status: GraphStatus;
  readonly activeRequestId: string | null;
  readonly error: string | null;
  readonly projects: ProjectsCollection;
  readonly members: MembersCollection;
  readonly tasks: TasksCollection;
  readonly labels: LabelsCollection;
  readonly taskLabelLinks: LinksCollection;
}

export const initialWorkspaceGraphState: WorkspaceGraphState = {
  workspaceId: null,
  sessionEpoch: 0,
  status: 'idle',
  activeRequestId: null,
  error: null,
  projects: projectsAdapter.getInitialState(),
  members: membersAdapter.getInitialState(),
  tasks: tasksAdapter.getInitialState(),
  labels: labelsAdapter.getInitialState(),
  taskLabelLinks: linksAdapter.getInitialState(),
};
~~~

Ở đây **mỗi collection có một nguồn canonical snapshot phía client**: không đồng thời lưu `task.project` object đầy đủ và `task.projectId` rồi cập nhật cả hai. Khi một thành viên thay tên, reducer chỉ cập nhật member entity; selector tạo view model từ member mới.

### Có nên dùng một root Store cho toàn bộ không?

NgRx Store tổng thể có thể có nhiều feature. Gom nhiều collection vào cùng `workspaceGraph` chỉ là cách biểu diễn dễ học và hữu ích khi cần tải snapshot tương đối nhất quán. Nếu Projects và Members có lifecycle khác, tách feature vẫn hợp lý. Quan hệ qua ID không yêu cầu tất cả entity phải nằm trong một reducer; cần chuẩn hóa **hợp đồng selector, scope, thời điểm dữ liệu sẵn sàng và quyền ghi**.

## 7. Actions cho tải snapshot và thay đổi thực thể đã được xác nhận

**Tách ý định tải** khỏi **phản hồi hợp lệ**. Các action success mang identity của request và session để reducer từ chối response cũ.

~~~typescript
// workspace-graph.actions.ts
import { createActionGroup, props } from '@ngrx/store';
import {
  WorkspaceGraphSnapshot,
  WorkspaceTask,
  WorkspaceMember,
  TaskLabelLink,
} from './workspace-graph.models';

export const WorkspaceGraphActions = createActionGroup({
  source: 'Workspace Graph',
  events: {
    'Scope Changed': props<{
      workspaceId: string | null;
      sessionEpoch: number;
    }>(),
    'Load Requested': props<{
      workspaceId: string;
      sessionEpoch: number;
      requestId: string;
    }>(),
    'Load Succeeded': props<{
      workspaceId: string;
      sessionEpoch: number;
      requestId: string;
      snapshot: WorkspaceGraphSnapshot;
    }>(),
    'Load Failed': props<{
      workspaceId: string;
      sessionEpoch: number;
      requestId: string;
      message: string;
    }>(),
    'Task Confirmed': props<{
      workspaceId: string;
      sessionEpoch: number;
      task: WorkspaceTask;
    }>(),
    'Member Confirmed': props<{
      workspaceId: string;
      sessionEpoch: number;
      member: WorkspaceMember;
    }>(),
    'Task Label Linked Confirmed': props<{
      workspaceId: string;
      sessionEpoch: number;
      link: TaskLabelLink;
    }>(),
    'Task Label Unlinked Confirmed': props<{
      workspaceId: string;
      sessionEpoch: number;
      taskId: string;
      labelId: string;
    }>(),
    'Task Deleted Confirmed': props<{
      workspaceId: string;
      sessionEpoch: number;
      taskId: string;
      deletedVersion: number;
    }>(),
  },
});
~~~

`Task Confirmed` khác với “Người dùng muốn đổi người được giao”. Nó chỉ nên được phát từ workflow đã nhận bản ghi canonical sau khi backend kiểm tra quyền và commit. Nếu người dùng đang nhập, **draft** thuộc form/local owner; nếu mutation đang chờ, có thể có optimistic overlay riêng.

### Đồ thị action → collection

~~~text
ScopeChanged
  -> reset tất cả 5 collections

LoadRequested
  -> status loading, nhận request ID mới

LoadSucceeded (đúng scope + request)
  -> setAll 5 collections theo snapshot

TaskConfirmed (đúng scope, version mới, project tồn tại)
  -> upsertOne chỉ tasks
  -> tất cả relational selectors đọc task mới

TaskDeletedConfirmed (đúng scope)
  -> removeOne tasks
  -> removeMany những link trỏ task bị xóa
  -> selectors không thấy link mồ côi
~~~

Ví dụ chọn **snapshot toàn phần**. Nếu API chỉ trả một trang task hoặc cập nhật incremental, `setAll` cả collection sẽ xóa dữ liệu các trang khác: cần thiết kế cache key/pagination hoặc `upsertMany` theo ý nghĩa của API, không thay tùy tiện.

## 8. Reducer bất biến cập nhật nhiều collection và bảo vệ phạm vi

NgRx reducer là nơi các action được áp vào state. Với quan hệ giữa nhiều tập entity, reducer cần bảo vệ **identity của request**, **scope** và **tính toàn vẹn của các link**. Không dùng `entity.project.tasks.push(task)` hoặc thay object liên quan ở mọi nơi.

~~~typescript
// workspace-graph.reducer.ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';

import { WorkspaceGraphActions } from './workspace-graph.actions';
import {
  initialWorkspaceGraphState as initial,
} from './workspace-graph.state';
import {
  projectsAdapter,
  membersAdapter,
  tasksAdapter,
  labelsAdapter,
  linksAdapter,
} from './workspace-graph.adapters';
import { taskLabelLinkId } from './workspace-graph.models';

export const workspaceGraphFeature = createFeature({
  name: 'workspaceGraph',
  reducer: createReducer(
    initial,

    // Chỉ auth/workspace coordinator phát theo scope đã xác minh.
    on(
      WorkspaceGraphActions.scopeChanged,
      (_state, { workspaceId, sessionEpoch }) => ({
        ...initial,
        workspaceId,
        sessionEpoch,
      })
    ),

    on(
      WorkspaceGraphActions.loadRequested,
      (state, { workspaceId, sessionEpoch, requestId }) => {
        if (
          state.workspaceId !== workspaceId
          || state.sessionEpoch !== sessionEpoch
        ) {
          return state;
        }

        // Demo clear-on-request để không lộ snapshot cũ.
        return {
          ...state,
          status: 'loading' as const,
          activeRequestId: requestId,
          error: null,
          projects: projectsAdapter.removeAll(state.projects),
          members: membersAdapter.removeAll(state.members),
          tasks: tasksAdapter.removeAll(state.tasks),
          labels: labelsAdapter.removeAll(state.labels),
          taskLabelLinks: linksAdapter.removeAll(
            state.taskLabelLinks
          ),
        };
      }
    ),

    on(
      WorkspaceGraphActions.loadSucceeded,
      (state, {
        workspaceId,
        sessionEpoch,
        requestId,
        snapshot,
      }) => {
        if (
          state.status !== 'loading'
          || state.workspaceId !== workspaceId
          || state.sessionEpoch !== sessionEpoch
          || state.activeRequestId !== requestId
        ) {
          return state;
        }

        // Giả thiết snapshot đã được validate trước action.
        return {
          ...state,
          status: 'ready' as const,
          activeRequestId: null,
          error: null,
          projects: projectsAdapter.setAll(
            snapshot.projects,
            state.projects
          ),
          members: membersAdapter.setAll(
            snapshot.members,
            state.members
          ),
          tasks: tasksAdapter.setAll(
            snapshot.tasks,
            state.tasks
          ),
          labels: labelsAdapter.setAll(
            snapshot.labels,
            state.labels
          ),
          taskLabelLinks: linksAdapter.setAll(
            snapshot.taskLabelLinks,
            state.taskLabelLinks
          ),
        };
      }
    ),

    on(
      WorkspaceGraphActions.loadFailed,
      (state, {
        workspaceId,
        sessionEpoch,
        requestId,
        message,
      }) => {
        if (
          state.status !== 'loading'
          || state.workspaceId !== workspaceId
          || state.sessionEpoch !== sessionEpoch
          || state.activeRequestId !== requestId
        ) {
          return state;
        }

        return {
          ...state,
          status: 'error' as const,
          activeRequestId: null,
          error: message,
        };
      }
    ),

    on(
      WorkspaceGraphActions.taskConfirmed,
      (state, { workspaceId, sessionEpoch, task }) => {
        if (
          state.status !== 'ready'
          || state.workspaceId !== workspaceId
          || state.sessionEpoch !== sessionEpoch
          || !state.projects.entities[task.projectId]
          || (
            task.assigneeMemberId !== null
            && !state.members.entities[task.assigneeMemberId]
          )
        ) {
          return state;
        }

        const existing = state.tasks.entities[task.id];

        // Ví dụ domain yêu cầu server tăng version đơn điệu.
        if (existing && existing.version >= task.version) {
          return state;
        }

        return {
          ...state,
          tasks: tasksAdapter.upsertOne(task, state.tasks),
        };
      }
    ),

    on(
      WorkspaceGraphActions.memberConfirmed,
      (state, { workspaceId, sessionEpoch, member }) => {
        if (
          state.status !== 'ready'
          || state.workspaceId !== workspaceId
          || state.sessionEpoch !== sessionEpoch
          || member.workspaceId !== workspaceId
        ) {
          return state;
        }

        const oldMember = state.members.entities[member.id];
        if (oldMember && oldMember.version >= member.version) {
          return state;
        }

        return {
          ...state,
          members: membersAdapter.upsertOne(
            member,
            state.members
          ),
        };
      }
    ),

    on(
      WorkspaceGraphActions.taskLabelLinkedConfirmed,
      (state, { workspaceId, sessionEpoch, link }) => {
        if (
          state.status !== 'ready'
          || state.workspaceId !== workspaceId
          || state.sessionEpoch !== sessionEpoch
          || !state.tasks.entities[link.taskId]
          || !state.labels.entities[link.labelId]
          || link.id !== taskLabelLinkId(
            link.taskId, link.labelId
          )
        ) {
          return state;
        }

        return {
          ...state,
          taskLabelLinks: linksAdapter.upsertOne(
            link,
            state.taskLabelLinks
          ),
        };
      }
    ),

    on(
      WorkspaceGraphActions.taskLabelUnlinkedConfirmed,
      (state, { workspaceId, sessionEpoch, taskId, labelId }) => {
        if (
          state.status !== 'ready'
          || state.workspaceId !== workspaceId
          || state.sessionEpoch !== sessionEpoch
        ) {
          return state;
        }

        return {
          ...state,
          taskLabelLinks: linksAdapter.removeOne(
            taskLabelLinkId(taskId, labelId),
            state.taskLabelLinks
          ),
        };
      }
    ),

    on(
      WorkspaceGraphActions.taskDeletedConfirmed,
      (state, {
        workspaceId, sessionEpoch, taskId, deletedVersion,
      }) => {
        const currentTask = state.tasks.entities[taskId];
        if (
          state.status !== 'ready'
          || state.workspaceId !== workspaceId
          || state.sessionEpoch !== sessionEpoch
          || !currentTask
          || currentTask.version > deletedVersion
        ) {
          return state;
        }

        // Dọn những links trỏ task bị xóa.
        const affectedLinkIds = state.taskLabelLinks.ids.filter(
          (id) =>
            state.taskLabelLinks.entities[id]?.taskId === taskId
        );

        return {
          ...state,
          tasks: tasksAdapter.removeOne(
            taskId,
            state.tasks
          ),
          taskLabelLinks: linksAdapter.removeMany(
            affectedLinkIds,
            state.taskLabelLinks
          ),
        };
      }
    )
  ),
});
~~~

### Các invariant của reducer

1. Khi scope đổi, cả năm collection được reset; không còn snapshot riêng tư của scope trước.
2. Chỉ một `LoadSucceeded` có `workspaceId/sessionEpoch/requestId` khớp active request mới được `setAll`.
3. `Task Confirmed` chỉ áp khi snapshot đang `ready` và tham chiếu project/assignee hợp lệ theo contract demo.
4. `Task Confirmed` có version cũ hoặc trùng version **không ghi đè** bản đã xác nhận mới hơn, theo giả định version tăng đơn điệu của API.
5. Khi task bị xóa theo xác nhận backend, các link liên quan cũng bị xóa; không để link mồ côi trong snapshot client.
6. Reducer thuần và bất biến: không phát HTTP, không tự gọi `Date.now` hay sinh ID ngẫu nhiên.

### Tại sao không tự động xóa mọi entity liên quan?

Nếu xóa **Task t1**, thường link `(t1,l1)` cần được dọn cùng task; nhưng không nên xóa luôn **Label l1**, bởi l1 còn được Task t2 sử dụng. Tương tự, xóa Project p1 có thể bị nghiệp vụ từ chối nếu còn tasks, hoặc được backend cascade/xử lý chuyển dự án. **Không dùng cascade theo cảm tính ở client.** Chính sách phải xuất phát từ domain/backend và được phản ánh bằng action đã xác nhận.

### Khi nào reducer ví dụ cần mở rộng?

- Snapshot chỉ tải một trang hoặc subset: `setAll` năm collection không còn phù hợp.
- Nhiều request theo project chạy song song: cần request ID theo key thay vì một active ID.
- Member được deactivated nhưng không bị xóa: có thể giữ record với `active=false`, không coi reference thiếu.
- Đổi task assignee có trạng thái optimistic: nên giữ pending overlay tách khỏi confirmed entity.
- API version có thể không tăng theo số nguyên liên tục: cần một chiến lược so version được hợp đồng xác nhận.

**Quan trọng:** check `task.projectId` tồn tại trong collection không chứng minh backend đã xác thực quyền. Backend vẫn phải kiểm tra authorization và transaction.

## 9. Selector nền: lấy các entity collections và index theo quan hệ

NgRx Entity Adapter có `getSelectors(selectState)` để tạo selector đọc normalized slice. Từ một nguồn, ta xây thêm các index **dẫn xuất** khi cần.

~~~typescript
// workspace-graph.selectors.ts
import { createSelector } from '@ngrx/store';
import { workspaceGraphFeature } from './workspace-graph.reducer';
import {
  projectsAdapter,
  membersAdapter,
  tasksAdapter,
  labelsAdapter,
  linksAdapter,
} from './workspace-graph.adapters';

const projectSelectors = projectsAdapter.getSelectors(
  workspaceGraphFeature.selectProjects
);
const memberSelectors = membersAdapter.getSelectors(
  workspaceGraphFeature.selectMembers
);
const taskSelectors = tasksAdapter.getSelectors(
  workspaceGraphFeature.selectTasks
);
const labelSelectors = labelsAdapter.getSelectors(
  workspaceGraphFeature.selectLabels
);
const linkSelectors = linksAdapter.getSelectors(
  workspaceGraphFeature.selectTaskLabelLinks
);

export const selectAllProjects = projectSelectors.selectAll;
export const selectAllMembers = memberSelectors.selectAll;
export const selectAllTasks = taskSelectors.selectAll;
export const selectAllLabels = labelSelectors.selectAll;
export const selectAllLinks = linkSelectors.selectAll;

export const selectProjectEntities =
  projectSelectors.selectEntities;
export const selectMemberEntities =
  memberSelectors.selectEntities;
export const selectTaskEntities = taskSelectors.selectEntities;
export const selectLabelEntities = labelSelectors.selectEntities;
~~~

Các selector này trả **những reference được quản lý trong Store**. Không `push` vào array `selectAllTasks` hoặc sửa object trong `selectTaskEntities`. Consumer không nên import private raw entities khi chỉ cần view model.

### Index tasks theo projectId

~~~typescript
// Trong workspace-graph.selectors.ts
export const selectTaskIdsByProject = createSelector(
  selectAllTasks,
  (tasks): Readonly<Record<string, readonly string[]>> => {
    // Object không prototype tránh xung đột với key
    // như "__proto__" khi dùng ID tùy ý làm key.
    const byProject: Record<string, string[]> =
      Object.create(null);

    for (const task of tasks) {
      const ids = byProject[task.projectId] ?? [];
      ids.push(task.id);
      byProject[task.projectId] = ids;
    }

    return byProject;
  }
);
~~~

Index `taskIdsByProject` chỉ là **derived read model** từ `task.projectId`, không phải nguồn quan hệ writable thứ hai. Khi reducer chuyển t2 từ p1 sang p2 bằng `upsertOne` và immutable reference của tasks đổi, selector recompute index để t2 nằm dưới p2.

Nếu chỉ có một màn hình nhỏ đọc task của một project, `filter` trực tiếp có thể đơn giản hơn. Index trở nên đáng cân nhắc khi nhiều component/query cần group tasks liên tục hoặc số entity lớn.

### Index labels theo taskId thông qua link collection

~~~typescript
export const selectLabelIdsByTask = createSelector(
  selectAllLinks,
  (links): Readonly<Record<string, readonly string[]>> => {
    const byTask: Record<string, string[]> =
      Object.create(null);

    for (const link of links) {
      const ids = byTask[link.taskId] ?? [];
      ids.push(link.labelId);
      byTask[link.taskId] = ids;
    }

    return byTask;
  }
);
~~~

Khi một link được thêm/xóa, `selectLabelIdsByTask` có thể được tính lại. **Đừng lưu đồng thời `task.labelIds` và `taskLabelLinks` làm hai nguồn writable** nếu không có invariant và cơ chế nhất quán rõ. Với ví dụ này, link collection là nguồn duy nhất cho quan hệ nhiều-nhiều.

### Không đếm “task theo project” bằng cách nhìn `project.tasks.length`

`WorkspaceProject` không có mảng tasks: nó chỉ có định danh và metadata của project. Số lượng task thuộc project được tính từ `selectTaskIdsByProject()` (hoặc derived selector khác). Cấu trúc này giúp cập nhật task không phải sửa một object project lồng nhau.

## 10. Ghép nhiều tập thực thể thành TaskDetailsVm

Component cần hiển thị:

~~~text
Task t1
  title        = "Thiết kế bộ lọc"
  projectName  = "Cổng quản trị"
  assigneeName = "An"
  labels       = ["Gấp", "Frontend"]
~~~

Dữ liệu đầy đủ chỉ nên tồn tại dưới dạng **ViewModel derived**. Không dispatch action `TaskDetailsVmUpdated` mỗi khi member đổi tên.

### 10.1. Type read model phân biệt tình huống

~~~typescript
// workspace-graph.read-models.ts
import { TaskStatus } from './workspace-graph.models';

export interface LabelSummary {
  readonly id: string;
  readonly name: string;
}

export interface TaskDetails {
  readonly id: string;
  readonly title: string;
  readonly status: TaskStatus;
  readonly projectId: string;
  readonly projectName: string;
  readonly assigneeMemberId: string | null;
  readonly assigneeName: string | null;
  readonly labels: readonly LabelSummary[];
}

export type TaskDetailsVm =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'error'; readonly message: string }
  | { readonly kind: 'notFound' }
  | {
      readonly kind: 'brokenRelation';
      readonly message: string;
    }
  | { readonly kind: 'ready'; readonly task: TaskDetails };
~~~

Vì GET có thể đang chạy, `Task t1 chưa có trong entities` **không đủ** để kết luận task không tồn tại. Chỉ trả `notFound` khi **snapshot đã ready và đầy đủ theo hợp đồng**. Nếu API phân trang hoặc chỉ có một subset, nên có `unloaded`/`notIncluded` hoặc query riêng theo ID thay vì gán “notFound”.

### 10.2. Selector factory ghép dữ liệu theo ID

~~~typescript
// workspace-graph.selectors.ts
import { TaskDetailsVm, LabelSummary } from
  './workspace-graph.read-models';

export function selectTaskDetailsVm(taskId: string) {
  return createSelector(
    workspaceGraphFeature.selectStatus,
    workspaceGraphFeature.selectError,
    selectTaskEntities,
    selectProjectEntities,
    selectMemberEntities,
    selectLabelEntities,
    selectLabelIdsByTask,
    (
      status,
      error,
      tasks,
      projects,
      members,
      labels,
      labelsByTask
    ): TaskDetailsVm => {
      if (status === 'idle') {
        return { kind: 'idle' };
      }

      if (status === 'loading') {
        return { kind: 'loading' };
      }

      if (status === 'error') {
        return {
          kind: 'error',
          message: error ?? 'Không tải được dữ liệu.',
        };
      }

      const task = tasks[taskId];

      if (!task) {
        return { kind: 'notFound' };
      }

      const project = projects[task.projectId];

      if (!project) {
        return {
          kind: 'brokenRelation',
          message: 'Task tham chiếu project chưa có.',
        };
      }

      let assigneeName: string | null = null;

      if (task.assigneeMemberId !== null) {
        const assignee = members[task.assigneeMemberId];

        if (!assignee) {
          return {
            kind: 'brokenRelation',
            message: 'Không tìm thấy thành viên được giao.',
          };
        }

        assigneeName = assignee.displayName;
      }

      const summaries: LabelSummary[] = [];

      for (const labelId of labelsByTask[task.id] ?? []) {
        const label = labels[labelId];

        if (!label) {
          return {
            kind: 'brokenRelation',
            message: 'Có nhãn chưa được tải hoặc đã bị xóa.',
          };
        }

        summaries.push({
          id: label.id,
          name: label.name,
        });
      }

      return {
        kind: 'ready',
        task: {
          id: task.id,
          title: task.title,
          status: task.status,
          projectId: task.projectId,
          projectName: project.name,
          assigneeMemberId: task.assigneeMemberId,
          assigneeName,
          labels: summaries,
        },
      };
    }
  );
}
~~~

**Tại sao selector này đáng tin cậy hơn object lồng nhau?**

- Tên project luôn đến từ **`projects`**.
- Tên assignee luôn đến từ **`members`**.
- Tên nhãn luôn đến từ **`labels`** thông qua **`taskLabelLinks`**.
- Nếu rename member, reducer cập nhật một member entity. Selector có input `members` thay đổi nên có thể tạo ViewModel mới khi consumer đọc.
- Nếu task không được giao, `assigneeMemberId=null` → tên null, không tạo quan hệ giả.
- Nếu task tham chiếu entity không có, ViewModel nêu **brokenRelation**, không che bằng chuỗi “Không rõ” trong mọi trường hợp.

Cách dùng `brokenRelation` là **chính sách của snapshot đầy đủ**. Nếu backend cho phép assignment tới người đã ngừng hoạt động hoặc tải member lazy, có thể dùng một trạng thái `unresolved`/`inactiveMember` khác. Không phải mọi reference thiếu đều là dữ liệu sai.

### 10.3. Memoization selector factory

`selectTaskDetailsVm('t1')` trả một memoized selector. Nếu gọi lại factory trong mỗi lần render, ta tạo nhiều selector với cache riêng. Một component cần một task ID cố định nên tạo một instance selector tại thời điểm biết ID; nếu route ID thay đổi, dùng pipeline/Signal phù hợp để chuyển sang instance theo ID mới.

Không tạo root `Map<string,Selector>` tăng vô hạn cho mọi task đã từng xem nếu không có cache eviction policy. Với nhiều task cards hiển thị cùng lúc, xét hiệu năng: mỗi factory selector nhận nhiều input collections; một list selector join theo index có thể tối ưu hơn việc tạo hàng nghìn selector riêng.

## 11. Selector cho quan hệ một-nhiều: danh sách task theo project

Có hai nhu cầu khác nhau:

- Một trang project cần **tất cả task thuộc p1**.
- Một dashboard cần **số lượng task theo từng project**.

Cả hai có thể dùng cùng nguồn `task.projectId`.

~~~typescript
// workspace-graph.selectors.ts
export function selectTasksForProject(projectId: string) {
  return createSelector(
    selectAllTasks,
    (tasks) =>
      tasks.filter((task) => task.projectId === projectId)
  );
}

export function selectTaskCountForProject(projectId: string) {
  return createSelector(
    selectTaskIdsByProject,
    (index) => (index[projectId] ?? []).length
  );
}
~~~

Sử dụng:

~~~typescript
const p1Tasks = store.select(
  selectTasksForProject('p1')
);

const countSignal = store.selectSignal(
  selectTaskCountForProject('p1')
);
~~~

Đoạn code giả định `store` đã inject; `selectSignal` yêu cầu phiên bản NgRx Store có API này (từ NgRx v16). Selector không tự dispatch action tải dữ liệu; nếu collection chưa ready, count có thể tạm bằng 0, nên UI có nghiệp vụ nhạy cảm phải kết hợp `status` thay vì tuyên bố “dự án không có nhiệm vụ” trước khi GET hoàn tất.

### “Derived index” không có quyền trở thành bản chính

Một số ứng dụng lưu thêm:

~~~typescript
interface ProjectWithTaskIds {
  readonly id: string;
  readonly taskIds: readonly string[];
}
~~~

Điều này **không tự sai** nếu backend xác định `taskIds` là quan hệ canonical hoặc reducer duy trì index theo quy tắc rõ. Nhưng trong mô hình bài này, **`task.projectId` là nguồn quan hệ**, còn `taskIdsByProject` được computed qua selector. Nếu duy trì cả hai writable mà không có transaction logic, có thể tạo quan hệ A→B nhưng index vẫn chứa task dưới A.

## 12. Quan hệ nhiều-nhiều: join entities và tính nhất quán

Với Task ↔ Label, có hai biểu diễn thường gặp:

**Phương án A — ID array trên task:**

~~~typescript
interface TaskWithLabelIds {
  readonly id: string;
  readonly labelIds: readonly string[];
}
~~~

Ưu điểm: dễ đọc/chỉnh khi mỗi link không có metadata, API luôn cập nhật trọn bộ labels của một task. Nhược: khó query ngược “nhãn l1 đang có những task nào?” nếu không tạo index; update list phải cập nhật task entity, và việc backend quản lý quan hệ độc lập có thể không khớp.

**Phương án B — join collection:**

~~~typescript
interface TaskLabelLink {
  readonly id: string;
  readonly taskId: string;
  readonly labelId: string;
}

// links:
// {id:'["t1","l1"]', taskId:'t1', labelId:'l1'}
// {id:'["t1","l2"]', taskId:'t1', labelId:'l2'}
// {id:'["t2","l1"]', taskId:'t2', labelId:'l1'}
~~~

Ưu điểm: biểu diễn link độc lập, có thể thêm/xóa một link và query hai chiều; dễ mở rộng metadata cho quan hệ. Nhược: có thêm collection và cần chính sách cascade, validation, lookup index.

### 12.1. Tạo link theo tuple có chủ đích

~~~typescript
import { taskLabelLinkId } from './workspace-graph.models';

function linkTaskToLabel(
  taskId: string,
  labelId: string,
): TaskLabelLink {
  return {
    id: taskLabelLinkId(taskId, labelId),
    taskId,
    labelId,
  };
}
~~~

Khi backend xác nhận link đã tạo, reducer có thể gọi `linksAdapter.addOne(...)` hoặc `upsertOne(...)` trên collection. Nhưng nếu ID tuple không trùng định dạng backend dùng, phải normalize ID ngay tại API boundary; không để cùng link có hai ID khác nhau.

### 12.2. Một link phải tham chiếu hai entity hợp lệ

Một snapshot đầy đủ nên bảo đảm:

~~~text
∀ link trong taskLabelLinks:
  tasks.entities[link.taskId] tồn tại
  labels.entities[link.labelId] tồn tại
  task và label cùng thuộc workspace được tải
  không có hai link trùng cùng (taskId, labelId)
~~~

`EntityAdapter` chỉ bảo đảm quản lý map theo **`link.id`**. Nó không biết `link.taskId` và `link.labelId` có tồn tại hay không. Nếu hai link cùng tuple nhưng có ID khác nhau, `setAll` vẫn có thể giữ cả hai; muốn unique theo tuple cần validate riêng hoặc dùng composite ID thống nhất.

### 12.3. Query ngược Label → Tasks

~~~typescript
export const selectTaskIdsByLabel = createSelector(
  selectAllLinks,
  (links): Readonly<Record<string, readonly string[]>> => {
    const byLabel: Record<string, string[]> =
      Object.create(null);

    for (const link of links) {
      const ids = byLabel[link.labelId] ?? [];
      ids.push(link.taskId);
      byLabel[link.labelId] = ids;
    }

    return byLabel;
  }
);

export function selectTaskCountForLabel(labelId: string) {
  return createSelector(
    selectTaskIdsByLabel,
    (index) => (index[labelId] ?? []).length
  );
}
~~~

Đây là index dẫn xuất. Nếu API trả link không hợp lệ/trùng tuple, count có thể bị sai; validate quan hệ trước khi đưa snapshot vào Store và/hoặc dedup link theo hợp đồng.

## 13. Xóa, di chuyển và đổi quan hệ: cần một chính sách domain rõ

Các thao tác có thể xảy ra:

| Thao tác | Nơi thay đổi chính | Quan hệ chịu ảnh hưởng | Điều không nên tự suy |
|---|---|---|---|
| Rename Member u1 | `members[u1].displayName` | Các task đang tham chiếu u1 tự hiện tên mới | Không sửa mọi task.assigneeName bản sao |
| Move Task t1 từ p1 sang p2 | `tasks[t1].projectId` | Derived project-task index tự đổi | Không tự sửa hai array project taskIds độc lập |
| Add Label l2 cho t1 | Thêm link `(t1,l2)` | Task detail và label→tasks index | Không tự thêm label entity mới nếu chưa xác nhận |
| Remove Label l1 khỏi t1 | Xóa link `(t1,l1)` | Các selector relational tính lại | Không xóa Label l1 nếu t2 còn dùng |
| Delete Task t1 | Remove task + dọn links t1 | Task details thành notFound | Không xóa Project hoặc Member liên quan |
| Delete Project p1 | **Phụ thuộc hợp đồng domain** | Task.projectId thuộc p1 | Không cascade ngầm nếu server chưa xác nhận |
| Deactivate Member u1 | Có thể đổi status member | Task assignment còn ý nghĩa lịch sử | Không tự set null nếu nghiệp vụ muốn giữ người cũ |
| Logout/đổi workspace | Reset hoặc key theo auth scope | Tất cả collections riêng tư | Không replay data A vào phiên B |

### 13.1. Đổi projectId chứ không sao chép project object

~~~typescript
// Sau khi PATCH task được backend xác nhận:
const confirmedTask: WorkspaceTask = {
  id: 't1',
  projectId: 'p2',
  title: 'Thiết kế bộ lọc',
  assigneeMemberId: 'u1',
  status: 'doing',
  version: 8,
};

store.dispatch(WorkspaceGraphActions.taskConfirmed({
  workspaceId: 'alpha',
  sessionEpoch: 12,
  task: confirmedTask,
}));
~~~

Reducer `taskConfirmed` ở mục 8 dùng `upsertOne`. Selector `selectTaskIdsByProject` tự chuyển task t1 khỏi p1 sang p2 khi source change. Không cần action `RemoveTaskIdFromProjectP1` và `AddTaskIdToProjectP2` nếu những danh sách chỉ là derived index.

### 13.2. Xóa entity nào thì dọn link nào?

Trong ví dụ reducer, `TaskDeletedConfirmed` xóa task và mọi `TaskLabelLink` thuộc nó **trong cùng transition reducer**. Nhưng xóa Label l1 cần một transition khác: xóa label và mọi link có `labelId='l1'`. Không xóa các Task bởi chúng có thể còn nhiều label khác.

~~~typescript
// Ý tưởng trong một reducer on(LabelDeletedConfirmed):
const affectedIds = state.taskLabelLinks.ids.filter(
  (id) =>
    state.taskLabelLinks.entities[id]?.labelId === labelId
);

return {
  ...state,
  labels: labelsAdapter.removeOne(labelId, state.labels),
  taskLabelLinks: linksAdapter.removeMany(
    affectedIds,
    state.taskLabelLinks
  ),
};
~~~

Đây là **một đoạn minh họa**, chỉ được áp khi action là kết quả backend xác nhận và scope phù hợp; không dùng như lệnh xóa client vô điều kiện. Backend còn phải quyết định xóa cứng, soft-delete, giữ lịch sử hay từ chối xóa Label đang dùng.

### 13.3. Nếu quan hệ tạm thời “dangling” có hợp lệ không?

Một ứng dụng có thể tải từng collection từ endpoint độc lập. Task đã đến nhưng member chưa đến. Khi đó thiếu member trong `entities` không đồng nghĩa dữ liệu sai; nó có thể là trạng thái **đang tải tham chiếu**.

Cần phân biệt:

- **Snapshot atomic/full:** tất cả entity bắt buộc phải có cùng lúc; thiếu reference là lỗi hợp đồng.
- **Snapshot partial/incremental:** thiếu reference có thể là “chưa tải”; UI cần `unresolved`/skeleton thay vì báo quan hệ hỏng.
- **Historical reference:** người được giao đã bị xóa khỏi directory, nhưng task lưu `assigneeDisplayNameSnapshot` hợp lệ cho audit; lúc này tên snapshot có nghĩa nghiệp vụ khác với live member profile.

Không dùng cùng một selector “trả chuỗi tên hoặc '-'” cho mọi chính sách trên, vì nó che sự khác biệt quan trọng của domain.

## 14. Kiểm tra tính toàn vẹn trước khi nhận một snapshot

Khi một GET trả nhiều collection, một lỗi thường thấy là `tasks` chứa `projectId` chưa có trong `projects`, hoặc `taskLabelLinks` chứa nhãn đã bị xóa. Nếu API hứa trả **snapshot đầy đủ theo cùng workspace**, những reference đó là bất thường và cần được kiểm soát.

### 14.1. Kiểm tra ID trùng và khóa ngoại

~~~typescript
// workspace-graph.integrity.ts
import {
  WorkspaceGraphSnapshot,
  taskLabelLinkId,
} from './workspace-graph.models';

function duplicateIds<T extends { readonly id: string }>(
  collection: readonly T[],
): boolean {
  const ids = collection.map((item) => item.id);
  return new Set(ids).size !== ids.length;
}

export function checkGraphIntegrity(
  snapshot: WorkspaceGraphSnapshot,
  expectedWorkspaceId: string,
): readonly string[] {
  const problems: string[] = [];

  if (duplicateIds(snapshot.projects)) {
    problems.push('Project có ID trùng.');
  }
  if (duplicateIds(snapshot.members)) {
    problems.push('Member có ID trùng.');
  }
  if (duplicateIds(snapshot.tasks)) {
    problems.push('Task có ID trùng.');
  }
  if (duplicateIds(snapshot.labels)) {
    problems.push('Label có ID trùng.');
  }
  if (duplicateIds(snapshot.taskLabelLinks)) {
    problems.push('TaskLabelLink có ID trùng.');
  }

  const projects = new Map(
    snapshot.projects.map((project) => [project.id, project])
  );
  const members = new Map(
    snapshot.members.map((member) => [member.id, member])
  );
  const tasks = new Map(
    snapshot.tasks.map((task) => [task.id, task])
  );
  const labels = new Map(
    snapshot.labels.map((label) => [label.id, label])
  );

  for (const project of snapshot.projects) {
    if (project.workspaceId !== expectedWorkspaceId) {
      problems.push('Project nằm ngoài workspace hiện hành.');
    }

    if (!members.has(project.ownerMemberId)) {
      problems.push('Project có ownerMemberId không hợp lệ.');
    }
  }

  for (const member of snapshot.members) {
    if (member.workspaceId !== expectedWorkspaceId) {
      problems.push('Member nằm ngoài workspace hiện hành.');
    }
  }

  for (const task of snapshot.tasks) {
    const parent = projects.get(task.projectId);

    if (!parent) {
      problems.push('Task có projectId không tồn tại.');
      continue;
    }

    if (parent.workspaceId !== expectedWorkspaceId) {
      problems.push('Task tham chiếu project ngoài workspace.');
    }

    if (
      task.assigneeMemberId !== null
      && !members.has(task.assigneeMemberId)
    ) {
      problems.push('Task có assigneeMemberId không hợp lệ.');
    }

    if (
      !Number.isSafeInteger(task.version)
      || task.version < 0
    ) {
      problems.push('Task.version phải là số nguyên hợp lệ.');
    }
  }

  for (const label of snapshot.labels) {
    if (label.workspaceId !== expectedWorkspaceId) {
      problems.push('Label nằm ngoài workspace hiện hành.');
    }
  }

  const tuples = new Set<string>();

  for (const link of snapshot.taskLabelLinks) {
    const expectedId = taskLabelLinkId(
      link.taskId,
      link.labelId
    );

    if (link.id !== expectedId) {
      problems.push('Link ID khác biểu diễn tuple chuẩn.');
    }

    if (tuples.has(expectedId)) {
      problems.push('Link cùng cặp task-label bị trùng.');
    }

    tuples.add(expectedId);

    if (!tasks.has(link.taskId)) {
      problems.push('Link trỏ tới task không tồn tại.');
    }

    if (!labels.has(link.labelId)) {
      problems.push('Link trỏ tới label không tồn tại.');
    }
  }

  return problems;
}
~~~

**Giới hạn quan trọng:** hàm này nhận một `WorkspaceGraphSnapshot` **đã có hình dạng typed đúng**; nó kiểm tra **quan hệ và một số ràng buộc** chứ không tự bảo đảm mọi JSON từ mạng có schema hợp lệ. `HttpClient.get<WorkspaceGraphSnapshot>` chỉ áp kiểu TypeScript tại compile time. Với API không hoàn toàn đáng tin hoặc contract thay đổi, cần **parse/validate unknown payload** trước (type guards hoặc schema validator), rồi chạy integrity check.

### 14.2. Chọn chính sách với dữ liệu không hợp lệ

Không có một chính sách duy nhất cho mọi hệ thống:

| Nguồn | Lỗi quan hệ | Chính sách có thể chọn |
|---|---|---|
| Snapshot atomic đầy đủ | Task có projectId không có trong projects | Từ chối snapshot, phát LoadFailed, báo telemetry không nhạy cảm |
| Multi-endpoint tải độc lập | Task đến trước Project | Giữ trạng thái unresolved/loading, đợi collection liên quan |
| Dữ liệu lịch sử | Thành viên được giao đã bị xóa | Hiển thị tên lịch sử từ snapshot được phép, không coi người còn active |
| Soft-delete | Label bị ẩn nhưng link lịch sử còn | Tái hiện theo policy lịch sử; không xóa link tùy ý |
| Client có dữ liệu offline | Một số relation chưa đồng bộ | Dùng partial-sync state và reconcile có version |
| Backend multi-tenant | Link cross-workspace | Từ chối/điều tra contract và kiểm tra authorization phía server |

Trên client, **không tự đoán danh tính** của entity bị thiếu bằng cách dùng ID làm tên hiển thị nếu điều đó có thể gây hiểu nhầm người dùng. Trả một trạng thái UI có ý nghĩa hoặc hiển thị fallback được định nghĩa trong sản phẩm.

## 15. Tải quan hệ qua HTTP và Effects, không gọi API trong selector

Một API có thể trả cả graph trong một GET hoặc chia thành nhiều endpoint. Ở đây dùng một snapshot endpoint cho ví dụ, có `requestId` và `sessionEpoch` để chống response cũ.

~~~typescript
// workspace-graph.effects.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Store } from '@ngrx/store';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  filter,
  map,
  of,
  switchMap,
  takeUntil,
  withLatestFrom,
} from 'rxjs';

import { WorkspaceGraphActions } from './workspace-graph.actions';
import { workspaceGraphFeature } from './workspace-graph.reducer';
import { WorkspaceGraphSnapshot } from './workspace-graph.models';
import { checkGraphIntegrity } from './workspace-graph.integrity';

@Injectable()
export class WorkspaceGraphEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(WorkspaceGraphActions.loadRequested),
      withLatestFrom(
        this.store.select(workspaceGraphFeature.selectWorkspaceId),
        this.store.select(workspaceGraphFeature.selectSessionEpoch)
      ),

      // Không GET cho action thuộc scope không còn hiệu lực.
      filter(([action, workspaceId, sessionEpoch]) =>
        action.workspaceId === workspaceId
        && action.sessionEpoch === sessionEpoch
      ),

      // Với một active graph request: lượt mới thay lượt cũ.
      switchMap(([action]) => {
        const { workspaceId, sessionEpoch, requestId } = action;

        return this.http.get<WorkspaceGraphSnapshot>(
          '/api/workspaces/'
          + encodeURIComponent(workspaceId)
          + '/graph'
        ).pipe(
          map((snapshot) => {
            const errors = checkGraphIntegrity(
              snapshot,
              workspaceId
            );

            if (errors.length > 0) {
              throw new Error('Graph integrity failed');
            }

            return WorkspaceGraphActions.loadSucceeded({
              workspaceId,
              sessionEpoch,
              requestId,
              snapshot,
            });
          }),
          catchError(() =>
            of(WorkspaceGraphActions.loadFailed({
              workspaceId,
              sessionEpoch,
              requestId,
              message: 'Không tải được dữ liệu liên kết.',
            }))
          ),
          takeUntil(this.actions$.pipe(
            ofType(WorkspaceGraphActions.scopeChanged)
          ))
        );
      })
    )
  );
}
~~~

Trong ví dụ này:

1. **Component/facade** phát `Load Requested` theo scope đã xác minh.
2. **Effect** lấy snapshot, chạy integrity check, dispatch `Load Succeeded` hoặc `Load Failed`.
3. **Reducer** so `workspaceId/sessionEpoch/requestId` rồi mới `setAll` 5 collections.
4. **Selectors** ghép quan hệ từ state hiện hành.
5. **Template** đọc ViewModel; không trực tiếp gọi HTTP.

`switchMap` unsubscribe GET cũ khi yêu cầu mới hợp lệ đến. `takeUntil(scopeChanged$)` ngừng theo dõi GET khi logout/đổi workspace. Nhưng cancel subscription phía client **không tự hủy công việc backend**; reducer vẫn cần request identity guard để từ chối action lỗi thời từ nguồn khác.

### 15.1. Kết hợp nhiều HTTP endpoint bằng forkJoin

Nếu API tách `projects`, `tasks`, `members`, `labels` và `links` thành năm GET độc lập, có thể phối hợp bằng `forkJoin`:

~~~typescript
import { forkJoin } from 'rxjs';

// Đặt bên trong một Effect/command owner.
// Đây là các Observable HTTP hữu hạn, sẽ complete.
const graph$ = forkJoin({
  projects: http.get<WorkspaceProject[]>('/api/projects'),
  members: http.get<WorkspaceMember[]>('/api/members'),
  tasks: http.get<WorkspaceTask[]>('/api/tasks'),
  labels: http.get<WorkspaceLabel[]>('/api/labels'),
  taskLabelLinks: http.get<TaskLabelLink[]>('/api/task-label-links'),
});
~~~

Snippet giả định `http` đã inject và các interface đã import; endpoint chỉ mang tính minh họa và trong production phải truyền/filter theo workspace được xác minh. `forkJoin` đợi **tất cả source complete** rồi phát một object. Nếu một GET lỗi và không có fallback, luồng chung lỗi; Effect phải dispatch failure phù hợp.

**Không nhầm “cùng nhận trong forkJoin” với snapshot transaction atomic.** Năm request có thể quan sát dữ liệu ở năm thời điểm khác nhau. Nếu miền nghiệp vụ yêu cầu tính nhất quán chặt, backend có thể cần snapshot version, transaction token hoặc một endpoint trả bundle nhất quán. Client không tự tạo atomicity chỉ bằng RxJS.

### 15.2. Khi dùng combineLatest

`combineLatest` phù hợp khi nhiều nguồn có thể phát các snapshot mới liên tục và ViewModel cần cập nhật khi bất kỳ nguồn nào đổi. Nó chờ **mỗi nguồn đã phát ít nhất một lần**. Nếu dùng để ghép năm nguồn chưa cùng version, có thể tạm nhìn thấy Task mới với Member cũ. Với graph cần commit atomic, nên có version reconciliation/gating ở owner thay vì coi mọi emission trung gian là trạng thái đã xác nhận.

### 15.3. Khi chỉ tải một phần entity

Nếu ứng dụng lazy-load member cho từng task, **không** chạy `setAll(membersFromOnePage)` trên toàn bộ member collection, vì sẽ xóa những member khác. Có thể dùng `upsertMany` hoặc cache keyed theo workspace/project/page, kèm tracking scope và trạng thái tải riêng. Với partial graph, selector phải biểu đạt `unresolved` thay vì coi missing reference là hỏng dữ liệu.

## 16. Angular component: đọc relational ViewModel qua Signal hoặc Observable

Component Angular không cần biết `ids/entities`; nó đọc selector đã ghép. Với NgRx Store hỗ trợ `selectSignal` (từ v16):

~~~typescript
// task-detail.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { selectTaskDetailsVm } from './workspace-graph.selectors';

@Component({
  selector: 'app-task-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (taskVm(); as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Hãy chọn workspace.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải quan hệ...</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
        @case ('notFound') {
          <p>Không có task này trong snapshot đã tải.</p>
        }
        @case ('brokenRelation') {
          <p role="alert">{{ vm.message }}</p>
        }
        @case ('ready') {
          <h2>{{ vm.task.title }}</h2>
          <p>Dự án: {{ vm.task.projectName }}</p>
          <p>
            Người được giao:
            {{ vm.task.assigneeName ?? 'Chưa giao' }}
          </p>

          <ul>
            @for (label of vm.task.labels; track label.id) {
              <li>{{ label.name }}</li>
            }
          </ul>
        }
      }
    }
  `,
})
export class TaskDetailComponent {
  private readonly store = inject(Store);

  // Demo ID cố định. Với route động, xem bên dưới.
  readonly taskVm = this.store.selectSignal(
    selectTaskDetailsVm('t1')
  );
}
~~~

Đây là **read-only Signal**: không có `taskVm.set(...)`. Việc user đổi task phải đi qua command/workflow được backend xác nhận, rồi reducer cập nhật normalized collection. Cùng `selectTaskDetailsVm('t1')` cũng dùng được với Observable:

~~~typescript
// Trong component dùng Store.select + AsyncPipe.
readonly taskVm$ = this.store.select(
  selectTaskDetailsVm('t1')
);

// Template:
// @if (taskVm$ | async; as vm) { ... }
~~~

`Store.select` hoạt động ở các phiên bản NgRx cũ hơn; `Store.selectSignal` chỉ khả dụng khi package đã hỗ trợ. Nếu dùng Angular `toSignal(store.select(...))` để bridge, khởi tạo một lần trong injection context và xét initialValue/requireSync đúng nguồn.

### 16.1. ID lấy từ route phải xử lý khi route thay đổi

~~~typescript
import { ActivatedRoute } from '@angular/router';
import { AsyncPipe } from '@angular/common';
import {
  map,
  distinctUntilChanged,
  switchMap,
  of,
} from 'rxjs';

// Đặt trong component có Store/ActivatedRoute được inject.
const route = inject(ActivatedRoute);
const store = inject(Store);

const taskVm$ = route.paramMap.pipe(
  map((params) => params.get('taskId')),
  distinctUntilChanged(),
  switchMap((taskId) =>
    taskId === null
      ? of({ kind: 'notFound' } as const)
      : store.select(selectTaskDetailsVm(taskId))
  )
);
~~~

Đây là `switchMap` chuyển **subscription đọc selector theo ID**. Nó không hủy mutation server và không fetch HTTP; nếu route ID chưa nằm trong cache và tính năng cần GET riêng, hãy gửi command `TaskLoadRequested` qua Effect. Với nhiều task ID liên tiếp, tránh tạo selector factory trong một getter được template gọi mỗi lần render.

### 16.2. Local Signal sở hữu lựa chọn; Store sở hữu entity

~~~typescript
import { computed, signal, inject } from '@angular/core';
import { Store } from '@ngrx/store';

const store = inject(Store);
const selectedTaskId = signal<string | null>('t1');

const tasksById = store.selectSignal(
  selectTaskEntities
);

const selectedTitle = computed(() => {
  const id = selectedTaskId();
  return id === null
    ? null
    : tasksById()[id]?.title ?? null;
});
~~~

Snippet này chỉ hợp lý **bên trong feature** đã được phép đọc raw entity selector, và là một ví dụ ngắn cho dependency. Consumer ngoài feature nên được cấp **public selector/read model** thay vì raw dictionary. `selectedTaskId` là local UI state; nó không nên tạo thêm một writable copy của toàn bộ `WorkspaceTask`.

### 16.3. Không tạo vòng đồng bộ giữa entity và view model

~~~typescript
// ANTI-PATTERN tư duy:
// effect(() => localTask.set(storeTask()));
// effect(() => dispatchTaskUpdate(localTask()));
//
// Chỉ vì join ViewModel thay đổi do member đổi tên,
// application lại gửi PATCH cho task không thay đổi!
~~~

Derived ViewModel phải chỉ đọc. Form draft cho người dùng sửa task là nguồn riêng, gửi mutation **khi người dùng Save**, không được tự cập nhật server mỗi khi một selector join được tính lại.

## 17. Bảo vệ dữ liệu giữa user/tenant và request bất đồng bộ

Khi user A logout rồi user B đăng nhập trong cùng tab, một root Store có thể giữ lại `tasks`/`members` của A nếu không có reset. Nếu chỉ tạo selector join theo ID, UI B có nguy cơ hiển thị tên member hoặc task của A.

~~~text
Session A:
  workspaceId = alpha
  sessionEpoch = 10
  GET graph A pending

logout:
  ScopeChanged(null, epoch=11)
  -> clear all five collections immediately
  -> Effects unsubscribe GET A

login B:
  workspaceId = alpha   (có thể trùng tên workspace)
  sessionEpoch = 12
  GET graph B new requestId

GET A returns late:
  Reducer checks epoch/requestId
  -> reject old result
~~~

Ở đây **workspaceId alone chưa đủ** khi cùng workspace có thể xuất hiện qua nhiều phiên hoặc membership thay đổi. Bản ghi thực thể có ID đơn giản cũng chưa chắc unique qua tenant. Nên có auth scope đáng tin (user/tenant/workspace/session epoch) để key cache và guard action.

### Quy tắc cụ thể

1. Auth coordinator xác định khi nào phiên thật sự đổi; component con không tự set `sessionEpoch` từ input.
2. `ScopeChanged` reset private entities/links/draft/optimistic data theo chính sách phù hợp.
3. Effect unsubscribe request pending khi scope đổi, reducer từ chối mọi success/error thuộc request cũ.
4. Query cache, persisted Store và Service Worker/IndexedDB nếu có phải tuân thủ cùng scope/isolation policy.
5. Backend xác thực credentials/authorization của **mỗi request**, không tin vào `workspaceId` trong URL là bằng chứng quyền.
6. Nếu cần hiển thị lịch sử offline, phải có chính sách lưu trữ/bảo vệ dữ liệu riêng; không mặc định root cache là nguồn chân lý hợp pháp xuyên session.

### Optimistic update trên quan hệ

Khi user yêu cầu đổi assignee cho task, có thể hiển thị dự đoán trước API:

~~~text
Confirmed task:
  assigneeMemberId = "u1"
  version = 7

Pending mutation:
  operationId = "assign-31"
  desiredAssigneeMemberId = "u2"

ViewModel:
  assignee đang dự đoán là "u2"
  UI hiển thị "Đang lưu..."
~~~

Không nên cập nhật `WorkspaceTask` canonical lên version giả rồi quên cách rollback. Một thiết kế rõ hơn giữ **confirmed collection** và **pending overlay** theo `taskId + operationId`; response success/409/403 áp theo identity/version, lỗi gỡ overlay đúng operation. Nếu backend xử lý hai mutation cùng entity ngược thứ tự, operation ID ở client chưa đủ: cần version/concurrency policy từ backend.

## 18. Chi phí selector join và chiến lược index trên dữ liệu lớn

Lookup `entities[id]` thường thuận tiện hơn quét toàn mảng khi lấy một entity. Tuy nhiên, relational selector **vẫn có thể tốn O(N)** khi filter hoặc tạo index.

| Tác vụ | Cách làm đơn giản | Chi phí / lưu ý |
|---|---|---|
| Lấy task theo ID | `selectTaskEntities()[taskId]` | Lookup theo key, không scan toàn task |
| Lấy project của task | `projects[task.projectId]` | Lookup theo key sau khi có task |
| Task theo project | `selectAllTasks.filter(t => t.projectId === id)` | O(số task) cho một lượt tính |
| Labels của task | Filter toàn links theo taskId | O(số link), lặp ở nhiều card có thể đắt |
| Index labelsByTask | Xây một map từ tất cả links | O(số link) khi input thay, lookup từng task nhanh hơn |
| Dashboard đếm task mỗi project | Index taskIdsByProject | Xây O(số task), lookup per project |
| Toàn bộ TaskDetailsVm cho 10.000 task | Join từng task + labels + members | Có thể tốn nhiều CPU/memory; cần phân trang/virtualization |
| Một task rename | Immutable upsertOne | Tránh thay toàn bộ mảng lồng user/project ở mọi task |

**Memoization không tự biết “chỉ task t1 đổi”.** Nếu selector nhận cả `selectTaskEntities` dictionary và reducer tạo dictionary mới khi update t2, projector của `selectTaskDetailsVm('t1')` có thể chạy lại dù bản ghi t1 không đổi. Với tập rất lớn, cân nhắc selector theo ID, tách feature state, stable refs, per-entity component inputs, virtual scrolling hoặc caching theo key có eviction rõ. Đo lường thực tế trước khi thêm quá nhiều index writable.

### Một nguy cơ khác: index dẫn xuất có thể chứa reference sai nếu nguồn sai

`selectTaskIdsByProject` không tạo tính toàn vẹn; nếu task có `projectId='missing'`, index vẫn có key `missing`. Đảm bảo integrity ở API/reducer; selector chỉ phản ánh các nguồn được cho là hợp lệ hoặc trả trạng thái broken/unresolved có chủ đích.

### Xử lý trạng thái chọn và eager/lazy join

Một list row đôi khi chỉ cần `task.title` và `status`, không cần join cả project, assignee và labels. Đừng tạo ViewModel đầy đủ cho 10.000 rows nếu chỉ một detail panel cần nó. Công bố selector chuyên biệt như `selectTaskListRowsVm` và `selectTaskDetailsVm(id)` theo consumer. Điều này cũng giúp tách quyền đọc trường nhạy cảm ở UI nhưng **không thay thế giới hạn dữ liệu từ backend**.

## 19. Dữ liệu kiểm thử: ba nhiệm vụ chia sẻ project, member và label

Ta dùng một workspace Alpha đầy đủ để kiểm tra các quan hệ. Mẫu này được dùng độc lập với API thật:

~~~typescript
// workspace-graph.fixture.ts
import {
  WorkspaceGraphSnapshot,
  taskLabelLinkId,
} from './workspace-graph.models';

export const graphFixture: WorkspaceGraphSnapshot = {
  projects: [
    {
      id: 'p1',
      workspaceId: 'alpha',
      name: 'Web Admin',
      ownerMemberId: 'u1',
    },
    {
      id: 'p2',
      workspaceId: 'alpha',
      name: 'Mobile App',
      ownerMemberId: 'u2',
    },
  ],
  members: [
    {
      id: 'u1',
      workspaceId: 'alpha',
      displayName: 'An',
      version: 4,
    },
    {
      id: 'u2',
      workspaceId: 'alpha',
      displayName: 'Bình',
      version: 1,
    },
  ],
  tasks: [
    {
      id: 't1',
      projectId: 'p1',
      title: 'Thiết kế bộ lọc',
      assigneeMemberId: 'u1',
      status: 'doing',
      version: 3,
    },
    {
      id: 't2',
      projectId: 'p1',
      title: 'Sửa đăng nhập',
      assigneeMemberId: 'u1',
      status: 'todo',
      version: 2,
    },
    {
      id: 't3',
      projectId: 'p2',
      title: 'Kiểm thử push',
      assigneeMemberId: null,
      status: 'done',
      version: 1,
    },
  ],
  labels: [
    { id: 'l1', workspaceId: 'alpha', name: 'Gấp' },
    { id: 'l2', workspaceId: 'alpha', name: 'Giao diện' },
  ],
  taskLabelLinks: [
    {
      id: taskLabelLinkId('t1', 'l1'),
      taskId: 't1',
      labelId: 'l1',
    },
    {
      id: taskLabelLinkId('t1', 'l2'),
      taskId: 't1',
      labelId: 'l2',
    },
    {
      id: taskLabelLinkId('t2', 'l1'),
      taskId: 't2',
      labelId: 'l1',
    },
    {
      id: taskLabelLinkId('t3', 'l2'),
      taskId: 't3',
      labelId: 'l2',
    },
  ],
};
~~~

Kiểm tra nhanh bằng tay:

| Quan hệ | Kết quả từ dữ liệu mẫu |
|---|---|
| Project p1 → Tasks | t1, t2 |
| Project p2 → Tasks | t3 |
| Member u1 → Tasks | t1, t2 |
| Member u2 → Tasks | Chưa được giao task nào |
| Label l1 → Tasks | t1, t2 |
| Label l2 → Tasks | t1, t3 |
| Task t1 → Labels | Gấp, Giao diện |
| Task t2 → Labels | Gấp |
| Task t3 → Assignee | null, tức chưa giao |

Đây là **một graph**, không phải năm bản danh sách lồng nhau. Mọi bài kiểm thử đều bắt đầu từ cùng snapshot có khóa ngoại rõ.

## 20. Kiểm thử reducer và relational selectors bằng Store thật

Viết test theo hành vi người dùng, không chỉ gọi projector rời rạc. Với TestBed, dispatch actions vào reducer thật, rồi đọc selector. Các ví dụ dùng `Store.selectSignal` nên yêu cầu phiên bản NgRx hỗ trợ API này (từ v16); dự án cũ có thể đọc bằng `Store.select`/subscribe hoặc `AsyncPipe` với cấu hình tương thích.

### 20.1. Chuẩn bị TestBed và helper tải graph

~~~typescript
// workspace-graph.reducer.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  Store,
  provideStore,
  provideState,
} from '@ngrx/store';
import { workspaceGraphFeature } from './workspace-graph.reducer';
import { WorkspaceGraphActions } from './workspace-graph.actions';
import { WorkspaceGraphSnapshot } from './workspace-graph.models';
import { graphFixture } from './workspace-graph.fixture';
import {
  selectTaskDetailsVm,
  selectTaskCountForProject,
  selectTaskCountForLabel,
} from './workspace-graph.selectors';

describe('WorkspaceGraph relationships', () => {
  let store: Store;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(workspaceGraphFeature),
      ],
    });

    store = TestBed.inject(Store);

    store.dispatch(WorkspaceGraphActions.scopeChanged({
      workspaceId: 'alpha',
      sessionEpoch: 12,
    }));
  });

  function loadGraph(
    snapshot: WorkspaceGraphSnapshot = graphFixture,
    requestId = 'graph-1',
  ): void {
    store.dispatch(WorkspaceGraphActions.loadRequested({
      workspaceId: 'alpha',
      sessionEpoch: 12,
      requestId,
    }));

    store.dispatch(WorkspaceGraphActions.loadSucceeded({
      workspaceId: 'alpha',
      sessionEpoch: 12,
      requestId,
      snapshot,
    }));
  }

  // Các test sau đặt trong describe này.
});
~~~

Ở đây test không chạy HTTP, vì reducer không có side effect. Việc dùng `loadGraph` chỉ giúp tạo state `ready` xác định. Nếu cần chứng minh GET thực sự unsubscribe, viết test Effect ở mục 21.

### 20.2. Ghép task t1 đúng project, member và labels

~~~typescript
it('join nhiều collections thành TaskDetailsVm', () => {
  const vm = store.selectSignal(selectTaskDetailsVm('t1'));

  expect(vm().kind).toBe('idle');
  loadGraph();

  const result = vm();
  expect(result.kind).toBe('ready');

  if (result.kind === 'ready') {
    expect(result.task.projectName).toBe('Web Admin');
    expect(result.task.assigneeName).toBe('An');
    expect(result.task.labels.map((l) => l.name)).toEqual([
      'Gấp',
      'Giao diện',
    ]);
  }

  expect(
    store.selectSignal(selectTaskCountForProject('p1'))()
  ).toBe(2);

  expect(
    store.selectSignal(selectTaskCountForLabel('l1'))()
  ).toBe(2);
});
~~~

Không dùng `task.project.name` hoặc `task.assignee.displayName` trong Store; projector lấy dữ liệu từ các collection tương ứng bằng ID.

### 20.3. Rename member một lần, nhiều task hiện tên mới

~~~typescript
it('một Member Confirmed cập nhật tất cả quan hệ đọc', () => {
  loadGraph();

  const t1 = store.selectSignal(selectTaskDetailsVm('t1'));
  const t2 = store.selectSignal(selectTaskDetailsVm('t2'));

  store.dispatch(WorkspaceGraphActions.memberConfirmed({
    workspaceId: 'alpha',
    sessionEpoch: 12,
    member: {
      id: 'u1',
      workspaceId: 'alpha',
      displayName: 'An Nguyễn',
      version: 5,
    },
  }));

  const v1 = t1();
  const v2 = t2();

  expect(v1.kind).toBe('ready');
  expect(v2.kind).toBe('ready');

  if (v1.kind === 'ready' && v2.kind === 'ready') {
    expect(v1.task.assigneeName).toBe('An Nguyễn');
    expect(v2.task.assigneeName).toBe('An Nguyễn');
  }

  // Không có action cập nhật t1 hoặc t2!
});
~~~

Cả t1 và t2 tham chiếu u1 bằng ID. Vì ViewModel phụ thuộc `members`, đổi u1 làm các ViewModel phản ánh tên mới dù `tasks` không đổi.

### 20.4. Move task từ p1 sang p2

~~~typescript
it('đổi projectId làm derived project counts cập nhật', () => {
  loadGraph();

  const p1 = store.selectSignal(
    selectTaskCountForProject('p1')
  );
  const p2 = store.selectSignal(
    selectTaskCountForProject('p2')
  );

  expect(p1()).toBe(2);
  expect(p2()).toBe(1);

  store.dispatch(WorkspaceGraphActions.taskConfirmed({
    workspaceId: 'alpha',
    sessionEpoch: 12,
    task: {
      id: 't2',
      projectId: 'p2',
      title: 'Sửa đăng nhập',
      assigneeMemberId: 'u1',
      status: 'doing',
      version: 3,
    },
  }));

  expect(p1()).toBe(1);
  expect(p2()).toBe(2);
});
~~~

Không dispatch hai action phụ để “bỏ t2 khỏi project p1” và “thêm t2 vào project p2”: `task.projectId` là nguồn quan hệ, index tự suy ra.

### 20.5. Thêm/gỡ link không xóa label dùng chung

~~~typescript
it('thêm rồi gỡ link theo cặp ID', () => {
  loadGraph();
  const t2 = store.selectSignal(selectTaskDetailsVm('t2'));

  store.dispatch(
    WorkspaceGraphActions.taskLabelLinkedConfirmed({
      workspaceId: 'alpha',
      sessionEpoch: 12,
      link: {
        id: JSON.stringify(['t2', 'l2']),
        taskId: 't2',
        labelId: 'l2',
      },
    })
  );

  const afterLink = t2();
  if (afterLink.kind === 'ready') {
    expect(afterLink.task.labels.map((l) => l.id)).toEqual([
      'l1',
      'l2',
    ]);
  }

  store.dispatch(
    WorkspaceGraphActions.taskLabelUnlinkedConfirmed({
      workspaceId: 'alpha',
      sessionEpoch: 12,
      taskId: 't2',
      labelId: 'l1',
    })
  );

  const afterUnlink = t2();
  if (afterUnlink.kind === 'ready') {
    expect(afterUnlink.task.labels.map((l) => l.id))
      .toEqual(['l2']);
  }

  // l1 vẫn được t1 sử dụng; collection labels không bị xóa.
  expect(
    store.selectSignal(selectTaskCountForLabel('l1'))()
  ).toBe(1);
});
~~~

Với hai mutation đối nghịch chạy đồng thời, test này chỉ mô tả chuỗi action **đã được backend xác nhận theo thứ tự**. Production có thể cần thêm operation ID hoặc link version để stale “LinkedConfirmed” không tái tạo link sau một “UnlinkedConfirmed” mới hơn.

### 20.6. Delete task dọn link mà giữ label

~~~typescript
it('xóa t1 chỉ dọn liên kết của t1', () => {
  loadGraph();

  store.dispatch(
    WorkspaceGraphActions.taskDeletedConfirmed({
      workspaceId: 'alpha',
      sessionEpoch: 12,
      taskId: 't1',
      deletedVersion: 3,
    })
  );

  expect(
    store.selectSignal(selectTaskDetailsVm('t1'))().kind
  ).toBe('notFound');

  expect(
    store.selectSignal(selectTaskCountForProject('p1'))()
  ).toBe(1);

  expect(
    store.selectSignal(selectTaskCountForLabel('l1'))()
  ).toBe(1);

  expect(
    store.selectSignal(selectTaskCountForLabel('l2'))()
  ).toBe(1);

  // Labels l1/l2 vẫn tồn tại; chỉ task và các link của t1 bị xóa.
});
~~~

### 20.7. Không chấp nhận version cũ

~~~typescript
it('Member Confirmed cũ không ghi đè phiên bản mới hơn', () => {
  loadGraph();

  store.dispatch(WorkspaceGraphActions.memberConfirmed({
    workspaceId: 'alpha',
    sessionEpoch: 12,
    member: {
      id: 'u1',
      workspaceId: 'alpha',
      displayName: 'An phiên bản cũ',
      version: 3, // Store hiện đang có version=4.
    },
  }));

  const result = store.selectSignal(
    selectTaskDetailsVm('t1')
  )();

  if (result.kind === 'ready') {
    expect(result.task.assigneeName).toBe('An');
  }
});
~~~

### 20.8. Response workspace cũ bị reducer từ chối

~~~typescript
it('success Alpha không xuất hiện khi Beta đang hiện hành', () => {
  store.dispatch(WorkspaceGraphActions.loadRequested({
    workspaceId: 'alpha',
    sessionEpoch: 12,
    requestId: 'a-1',
  }));

  store.dispatch(WorkspaceGraphActions.scopeChanged({
    workspaceId: 'beta',
    sessionEpoch: 13,
  }));

  store.dispatch(WorkspaceGraphActions.loadRequested({
    workspaceId: 'beta',
    sessionEpoch: 13,
    requestId: 'b-1',
  }));

  const status = store.selectSignal(
    workspaceGraphFeature.selectStatus
  );

  store.dispatch(WorkspaceGraphActions.loadSucceeded({
    workspaceId: 'alpha',
    sessionEpoch: 12,
    requestId: 'a-1',
    snapshot: graphFixture,
  }));

  expect(status()).toBe('loading');

  const members = store.selectSignal(
    workspaceGraphFeature.selectMembers
  )();

  expect(members.ids).toEqual([]);
});
~~~

**Không chỉ cần kiểm tra workspace ID.** Nếu user đăng xuất rồi đăng nhập lại vào cùng workspace, epoch/request ID vẫn phải phân biệt phiên cũ và phiên mới.

### 20.9. Kiểm tra snapshot có link không hợp lệ

~~~typescript
import { checkGraphIntegrity } from
  './workspace-graph.integrity';

it('báo link trỏ tới task không tồn tại', () => {
  const invalid: WorkspaceGraphSnapshot = {
    ...graphFixture,
    taskLabelLinks: [
      ...graphFixture.taskLabelLinks,
      {
        id: JSON.stringify(['missing', 'l1']),
        taskId: 'missing',
        labelId: 'l1',
      },
    ],
  };

  const problems = checkGraphIntegrity(invalid, 'alpha');

  expect(problems).toContain(
    'Link trỏ tới task không tồn tại.'
  );
});
~~~

Với test này, feature vẫn phải có **cơ chế validate trước khi phát LoadSucceeded**. Một reducer không tự gọi integrity checker trong mỗi selector chỉ vì dữ liệu đến từ mạng.

## 21. Kiểm thử Effect: thay workspace thì HTTP cũ bị hủy

Reducer có thể từ chối result cũ nhưng không chứng minh HTTP đã unsubscribe. Dùng Angular `HttpTestingController` để kiểm tra Effect của mục 15.

~~~typescript
// workspace-graph.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  Store,
  provideStore,
  provideState,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { WorkspaceGraphEffects } from './workspace-graph.effects';
import { workspaceGraphFeature } from './workspace-graph.reducer';
import { WorkspaceGraphActions } from './workspace-graph.actions';

describe('WorkspaceGraphEffects cancellation', () => {
  it('hủy GET Alpha khi scope chuyển sang Beta', () => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore(),
        provideState(workspaceGraphFeature),
        provideEffects(WorkspaceGraphEffects),
      ],
    });

    const store = TestBed.inject(Store);
    const http = TestBed.inject(HttpTestingController);

    store.dispatch(WorkspaceGraphActions.scopeChanged({
      workspaceId: 'alpha',
      sessionEpoch: 12,
    }));

    store.dispatch(WorkspaceGraphActions.loadRequested({
      workspaceId: 'alpha',
      sessionEpoch: 12,
      requestId: 'a-1',
    }));

    const requestA = http.expectOne(
      '/api/workspaces/alpha/graph'
    );

    expect(requestA.cancelled).toBeFalse();

    store.dispatch(WorkspaceGraphActions.scopeChanged({
      workspaceId: 'beta',
      sessionEpoch: 13,
    }));

    expect(requestA.cancelled).toBeTrue();

    const state = store.selectSignal(
      workspaceGraphFeature.selectWorkspaceId
    );
    expect(state()).toBe('beta');

    http.verify({ ignoreCancelled: true });
  });
});
~~~

Trong test chủ động cancel request, `ignoreCancelled:true` có chủ đích. Những test success/failure thông thường nên dùng `http.verify()` strict và flush request đã chờ. Không cố flush một `TestRequest` đã cancelled.

**Lưu ý:** frontend hủy GET để tiết kiệm tài nguyên và tránh callback cũ; backend có thể đã nhận request. Backend auth vẫn là lớp quyết định quyền, không được suy ra từ hành vi `requestA.cancelled` trong test.

## 22. Identity và scope trong ứng dụng nhiều workspace

Một tên ID như `'t1'` có vẻ đơn giản, nhưng ý nghĩa **duy nhất** của nó phải được quyết định trước khi thiết kế Store:

- **Unique toàn hệ thống:** `taskId='t1'` chỉ có thể đại diện đúng một task trong mọi workspace.
- **Unique trong workspace:** hai workspace A và B có thể cùng dùng ID `'t1'` cho hai task khác nhau.
- **Unique trong project:** task ID có thể trùng giữa hai project trong cùng workspace.
- **Temporary client ID:** draft task chưa được backend cấp ID, sau khi POST thành công nhận một ID thật khác.
- **Link ID:** được backend cấp riêng hoặc suy ra từ cặp foreign keys theo định dạng xác định.

Nếu backend chỉ đảm bảo uniqueness trong workspace, một **root cache dùng chung** keyed bởi mỗi `taskId` sẽ không an toàn khi giữ dữ liệu nhiều workspace song song. Có hai giải pháp phổ biến:

### 22.1. Mỗi lần chỉ giữ một scope

Mô hình `workspaceGraph` ở bài này reset cả năm collections khi `ScopeChanged`. Các ID được hiểu trong **workspace đang active**. Khi chuyển scope, không giữ entity của workspace trước; `sessionEpoch` và `requestId` chống response cũ.

~~~text
Workspace alpha active:
  tasks.entities["t1"] = Task Alpha

ScopeChanged(beta):
  clear tasks, projects, members, labels, links

Workspace beta active:
  tasks.entities["t1"] = Task Beta

Hai task không tồn tại đồng thời dưới cùng một key.
~~~

### 22.2. Cache đồng thời nhiều workspace theo composite key

Nếu sản phẩm phải mở đồng thời nhiều workspace, có thể dùng composite key tách namespace:

~~~typescript
export function scopedEntityKey(
  workspaceId: string,
  entityId: string,
): string {
  return JSON.stringify([workspaceId, entityId]);
}

const alphaKey = scopedEntityKey('alpha', 't1');
const betaKey = scopedEntityKey('beta', 't1');

console.log(alphaKey === betaKey); // false
~~~

Lúc đó **mọi foreign key và selector** cũng phải dùng chung identity semantics; không đủ chỉ thay `Task.id` rồi giữ `projectId` cũ không có scope. Có thể tổ chức thành dictionary `byWorkspaceId`, mỗi phần chứa một normalized graph độc lập; lựa chọn nào cũng phải có chính sách eviction, authorization và reset khi logout.

**Định danh không phải quyền truy cập:** dù key ghép workspace, backend vẫn phải xác thực user/tenant/permission. Tên key dài hơn không tự làm dữ liệu an toàn.

### 22.3. Temporary ID và việc chuyển sang server ID

Ví dụ user tạo task offline với `tempId='local-73'`, sau POST backend trả `id='t900'`. Nếu có link hoặc selection tham chiếu temp ID, chỉ đổi `tasks.entities` key mà quên cập nhật `TaskLabelLink.taskId` sẽ làm graph hỏng.

Một transition đã xác nhận phải:

1. Nhận mapping `tempId → serverId` từ workflow được backend xác nhận.
2. Thay task key/ID theo policy.
3. Thay **mọi reference** từ temp ID đến server ID (links, selection, các command pending liên quan) trong một thao tác nhất quán.
4. Xử lý request cũ vẫn dùng temp ID theo operation identity.
5. Nếu API đã cấp ID trước khi tạo link, ưu tiên chỉ tạo link sau khi nhận ID thật để giảm remapping.

Với operation phức tạp, có thể giữ bảng `tempToServerId` có vòng đời rõ cho đến khi toàn bộ pending commands được reconcile. Không dùng một effect rải rác tự sửa từng collection và hy vọng mọi lần ghi đến đúng thứ tự.

## 23. Khi nào nên giữ dữ liệu lồng và khi nào nên chuẩn hóa?

Không phải mọi object cần tách thành EntityState. Quyết định theo **identity, vòng đời, quyền ghi và cách truy vấn**:

| Tình huống | Lựa chọn thường hợp lý | Giải thích |
|---|---|---|
| Member xuất hiện trong hàng nghìn tasks | Member collection + `assigneeMemberId` | Một lần rename, nhiều consumer thấy kết quả mới |
| Task thuộc đúng một project | `task.projectId` | Một foreign-key-like field làm nguồn quan hệ |
| Task có nhiều labels chia sẻ giữa tasks | Join collection hoặc `labelIds` có owner rõ | Tùy nhu cầu query ngược, metadata, API |
| Địa chỉ snapshot cố định của một đơn | Value object lồng trong Order | Không có identity/vòng đời độc lập |
| Lịch sử giá ở thời điểm mua | Snapshot giá của order line | Không nên join với giá catalog hiện tại rồi viết lại lịch sử |
| Quyền hiện tại của người đăng nhập | Auth/session state có scope | Không coi field role trên một task DTO là nguồn phân quyền |
| Danh sách 20 task của trang 2 | Cache theo query/page hoặc query key | `setAll` chung không được xóa trang khác nếu cần cache nhiều trang |
| Profile member đang chỉnh sửa nhưng chưa Save | Draft FormGroup/Signal riêng | Không sửa confirmed Member entity trên mỗi phím |
| Link Task–Label có metadata `addedBy/addedAt` | Join entity có ID/lifecycle riêng | Quan hệ có identity và business meaning độc lập |
| Dữ liệu thống kê lớn do backend tổng hợp | Aggregate response riêng | Không nhất thiết tải mọi entity để đếm/tính tổng |
| Dữ liệu offline đa workspace | Partition/cache theo scope với version policy | Cần chống trộn tenant và reconcile |
| View row dùng một lần | Derived `computed`/selector từ nguồn ID | Không thêm writable collection mới |

### Một điểm dễ nhầm: giá trị snapshot có thể cố ý không “live”

Giả sử hóa đơn ghi nhận `unitPriceAtPurchase = 120000`. Giá sản phẩm trong Catalog hôm sau đổi thành 130000. **Hóa đơn lịch sử phải giữ giá lúc giao dịch**, không join với giá hiện hành rồi “cập nhật” tiền đã thanh toán. Chuẩn hóa không có nghĩa luôn thay tất cả snapshot bằng tham chiếu live.

Tương tự, tên nhân viên trong một biên bản pháp lý có thể là **snapshot tại thời điểm ký**, không phải tên live từ `members`. Khi model hóa, phân biệt rõ **reference đến thực thể hiện tại** và **snapshot có tính pháp lý/lịch sử**.

### Quan hệ dẫn xuất không phải một lệnh cập nhật

Khi selector `selectTaskDetailsVm('t1')` phản ánh tên thành viên mới, không phát `TaskUpdated` để ghi lại `assigneeName` vào task. Derived view không phải một thay đổi của Task entity; đó là cùng một quan hệ được trình bày với giá trị mới của Member.

## 24. Bài thực hành: thiết kế và cập nhật graph quan hệ theo ID

Dùng **dữ liệu học tập ở mục 19**, không phụ thuộc một hệ thống nội bộ khác. Các tập gồm:

- Projects: p1 = **Web Admin** (owner u1), p2 = **Mobile App** (owner u2).
- Members: u1 = **An**, version 4; u2 = **Bình**, version 1.
- Tasks: t1 thuộc p1, giao u1, version 3; t2 thuộc p1, giao u1, version 2; t3 thuộc p2, chưa giao, version 1.
- Labels: l1 = **Gấp**, l2 = **Giao diện**.
- Links: (t1,l1), (t1,l2), (t2,l1), (t3,l2).
- Workspace là `alpha`, `sessionEpoch=12`, toàn bộ snapshot đã được server xác nhận.
- Mỗi task thuộc đúng một project, member có thể được giao cho nhiều task, một task có thể có nhiều label.

### Phần A — Phân loại nguồn dữ liệu và quan hệ

1. Quan hệ Project → Task có nên lưu `project.tasks: WorkspaceTask[]` bên cạnh `task.projectId` không? Vì sao?
2. Quan hệ Task ↔ Label là một-nhiều hay nhiều-nhiều?
3. Một lần đổi tên u1 cần cập nhật bao nhiêu `WorkspaceTask` nếu state đã chuẩn hóa?
4. Nếu màn hình cần `task.projectName` và `task.assigneeName`, hai giá trị ấy nên là fields writable của task hay derived view?
5. Có được suy một task không tồn tại chỉ vì `tasks.entities[taskId]` trả undefined khi graph còn loading không?
6. Nếu backend trả `taskId='t1'` ở hai workspace khác nhau, model một graph active và model đa-workspace cache phải xử lý khác nhau thế nào?
7. Một hóa đơn lịch sử nên lấy giá từ Catalog hiện tại hay giữ snapshot giá tại thời điểm thanh toán?

### Phần B — Tính các selector ban đầu

| Câu hỏi | Hãy tính |
|---|---|
| `selectTaskCountForProject('p1')` | ? |
| `selectTaskCountForProject('p2')` | ? |
| `selectTaskCountForLabel('l1')` | ? |
| `selectTaskCountForLabel('l2')` | ? |
| `selectTaskDetailsVm('t1').task.projectName` | ? |
| `selectTaskDetailsVm('t1').task.assigneeName` | ? |
| `selectTaskDetailsVm('t2').task.labels` | ? |
| `selectTaskDetailsVm('t3').task.assigneeName` | ? |

### Phần C — Thực hiện các mutation theo thứ tự

**Các bước sau cộng dồn trên cùng một graph, không độc lập:**

1. Backend xác nhận **đổi tên u1** thành “An Nguyễn”, version tăng từ 4 lên 5. Áp `MemberConfirmed`.
2. Backend xác nhận **chuyển t2** từ p1 sang p2, task version tăng từ 2 lên 3. Áp `TaskConfirmed` với `projectId='p2'`.
3. Backend xác nhận **gắn l2 vào t2**. Áp `TaskLabelLinkedConfirmed` cho cặp (t2,l2).
4. Backend xác nhận **gỡ l1 khỏi t1**. Áp `TaskLabelUnlinkedConfirmed` cho cặp (t1,l1).
5. Backend xác nhận **xóa t1**, với `deletedVersion=3`. Áp `TaskDeletedConfirmed`.

Sau mỗi bước, hãy ghi project counts, label counts và tên người được giao ở các task còn tồn tại. Giải thích những collection nào **không** phải cập nhật khi đổi tên member, move task và remove link.

### Phần D — Timeline response đến muộn

| Mốc | Sự kiện |
|---|---|
| t=0 ms | Scope Alpha epoch 12, GET a1 đang pending |
| t=40 ms | Logout/đổi scope sang Beta epoch 13, reducer reset |
| t=60 ms | GET b1 của Beta bắt đầu |
| t=100 ms | GET b1 trả snapshot Beta và được xác nhận |
| t=140 ms | Callback cũ `LoadSucceeded(a1, Alpha, epoch12)` vẫn cố dispatch |
| t=190 ms | User đăng nhập lại Alpha, epoch 14 |
| t=230 ms | Một callback từ phiên Alpha epoch12 trả muộn |

Trả lời:

1. NgRx Effects có thể làm gì để tiết kiệm request Alpha?
2. Reducer cần kiểm tra những trường nào để không nhận a1 ở t=140?
3. Có được dùng `workspaceId='alpha'` một mình để nhận callback ở t=230 không?
4. Nếu các collection của Alpha chưa tải ở epoch14, `selectTaskDetailsVm('t1')` nên trả `notFound` hay `loading/idle`?
5. Việc gọi `store.selectSignal` có tự giải quyết race này không?
6. Logout có cần xóa `taskLabelLinks` và `members` hay chỉ xóa `tasks`?

### Phần E — Viết kiểm thử

Đề xuất ít nhất tám test: join t1 đầy đủ; rename u1 làm t1/t2 đổi tên mà tasks không đổi; move t2 thay project counts; link duplicate không tạo count ảo; unlink l1 khỏi t1 giữ Label l1; delete t1 dọn links; invalid snapshot thiếu project/label; stale success sau scopeChanged; HTTP cancel theo `HttpTestingController`; và tình huống task chưa giao có `assigneeName=null`.

### Đáp án tự đối chiếu — nguồn và phép tính ban đầu

- Project → Task: `task.projectId` làm nguồn, `taskIdsByProject` là selector dẫn xuất; không cần một mảng task object writable nữa trong Project.
- Task ↔ Label: quan hệ **nhiều-nhiều**, biểu diễn qua link collection.
- Rename u1: cập nhật **1 Member entity**, **0 Task entities**. Relational selector phản ánh tên mới cho cả t1 và t2.
- `projectName`, `assigneeName`: derived ViewModel. Chỉ lưu snapshot lịch sử nếu domain thực sự yêu cầu.
- Khi graph còn loading, thiếu task là **chưa tải**, không phải đã xác nhận notFound.
- Nhiều workspace active cần partition/composite ID; một graph active có thể reset khi đổi scope.
- Hóa đơn lịch sử giữ giá đã được xác nhận tại thời điểm giao dịch, không dùng catalog live để sửa quá khứ.

**Giá trị ban đầu:**

| Selector | Kết quả |
|---|---|
| `TaskCount(p1)` | 2 (t1, t2) |
| `TaskCount(p2)` | 1 (t3) |
| `TaskCount(l1)` | 2 (t1, t2) |
| `TaskCount(l2)` | 2 (t1, t3) |
| `t1.projectName` | Web Admin |
| `t1.assigneeName` | An |
| `t2.labels` | Chỉ l1 = Gấp |
| `t3.assigneeName` | null (chưa giao) |

### Đáp án tự đối chiếu — sau chuỗi mutation

<text>Trong bảng dưới, số đếm là kết quả **sau từng bước cộng dồn**.</text>

| Bước | Count p1 | Count p2 | Count l1 | Count l2 | Thay đổi |
|---|---:|---:|---:|---:|---|
| Ban đầu | 2 | 1 | 2 | 2 | u1 tên An |
| 1. Rename u1 | 2 | 1 | 2 | 2 | t1 và t2 cùng hiển thị “An Nguyễn”; tasks không thay |
| 2. Move t2 → p2 | 1 | 2 | 2 | 2 | task t2 đổi `projectId` |
| 3. Link (t2,l2) | 1 | 2 | 2 | 3 | l2 có t1, t2, t3 |
| 4. Unlink (t1,l1) | 1 | 2 | 1 | 3 | l1 còn t2 |
| 5. Delete t1 | 0 | 2 | 1 | 2 | Xóa t1 và link (t1,l2); labels vẫn tồn tại |

Nếu áp các bước **độc lập trên snapshot ban đầu**, kết quả sẽ khác; bảng này cố ý cộng dồn để kiểm tra liên hệ giữa các tập thực thể.

### Đáp án tự đối chiếu — response cũ

- `scopeChanged` reset đầy đủ private collections, còn Effect có thể ngừng GET A bằng `takeUntil`; GET mới có thể supersede A bằng `switchMap`.
- Reducer chỉ nhận kết quả có **workspaceId + sessionEpoch + activeRequestId** khớp, với `status='loading'`.
- Khi quay lại Alpha epoch14, callback epoch12 vẫn cũ dù workspace ID giống nhau.
- `selectTaskDetailsVm` trả `idle`/`loading` khi chưa tải xong, không trả `notFound` giả.
- `selectSignal` chỉ thay cách đọc Store; nó không kiểm soát identity của HTTP.
- Logout cần reset **cả project/member/task/label/link collections**, nếu các collection thuộc scope riêng tư; không chỉ xóa tasks.

## 25. Lỗi thường gặp khi quản lý quan hệ theo ID

| Triệu chứng | Nguyên nhân điển hình | Hướng sửa |
|---|---|---|
| Rename member chỉ đổi tên ở một task | Lưu nhiều bản copy member lồng trong tasks | Member entity chuẩn + assigneeMemberId |
| Task nằm ở hai project sau khi move | Cùng giữ `task.projectId` và `project.taskIds` như hai nguồn | Một owner quan hệ, index dẫn xuất |
| Xóa task vẫn còn label link mồ côi | Reducer chỉ xóa tasks | Dọn related links theo domain policy |
| Xóa Label l1 làm mất luôn Task t2 | Tưởng label sở hữu task | Xóa link/label, giữ task độc lập |
| Label count bị nhân đôi | Hai link có cùng tuple nhưng ID khác | Composite link ID + kiểm tra uniqueness |
| Cùng ID xuất hiện ở tenant A và B | Cache keyed mỗi `id` không kèm scope | Partition cache hoặc scoped key |
| User B thấy tên member A | Logout chỉ hủy subscription, Store còn dữ liệu | Reset toàn bộ private collections + auth guard |
| Missing assignee hiển thị “Chưa giao” sai | Không phân biệt null với foreign key không resolve | Null → unassigned, missing ID → unresolved/broken |
| GET chưa xong nhưng UI báo 404 | Selector xem `undefined` như notFound | Gắn kết quả với loading/ready/error |
| Snapshot từ 5 endpoint bị trộn version | `forkJoin` bị hiểu thành transaction | Snapshot version/gating/backend contract |
| GET một trang xóa toàn bộ cache | Dùng `setAll` trên partial data | Upsert theo key/page hoặc cache riêng |
| Relation link vào project khác workspace | Chỉ kiểm tra ID tồn tại, không kiểm tra scope | Validate tenant/workspace/ownership |
| Response cũ ghi vào session mới | Chỉ so workspaceId, không so epoch/request ID | Scope guard + switchMap/takeUntil |
| Chọn Task theo index bị sai sau sort | Array index được coi như identity | Dùng Task ID ổn định |
| Link key nối bằng dấu `:` bị collision | Hai ID có thể chứa delimiter | JSON tuple key hoặc server link ID |
| Selector join chạy rất nặng ở list | Mỗi card filter toàn links | Index, phân trang, memoization, virtualization |
| State không cập nhật UI dù reducer có chạy | Mutate entity object tại chỗ | Entity Adapter immutable update |
| Form gõ làm ghi thẳng task canonical | Draft và confirmed state trộn | Draft local + Save command + server response |
| Tăng giá lịch sử khi giá catalog đổi | Dùng live join nơi cần historical snapshot | Lưu snapshot có chủ đích theo domain |
| Đổi ID temp → real làm mất label links | Không remap foreign keys | Transition remap nhất quán/transaction |
| Member bị xóa làm project owner mồ côi | Chính sách xóa user chưa được định nghĩa | Disable/transfer/restrict, backend quyết định |
| `selectSignal` được gọi trên NgRx cũ | API chưa hỗ trợ | Dùng `Store.select` hoặc bridge hợp lệ |
| Optimistic unlink bị late link ghi đè | Thiếu operation/version guard | Serial policy hoặc link version/command ID |
| Root cache giữ selector cho vô hạn IDs | Selector factory/cache thiếu eviction | Scope theo route/feature, quản lý vòng đời |
| Mapper public trả raw DTO bí mật | Spread toàn entity vào ViewModel | Chỉ map field cần thiết, backend giảm dữ liệu |

**Khi debug**, hãy tách ba nguyên nhân: **nguồn collection sai** (HTTP/reducer), **quan hệ ID sai** (link/foreign key/integrity), hoặc **ViewModel join sai** (selector/index). Chỉ sửa template không chữa được một Store có dữ liệu sai.

## 26. Checklist thiết kế quan hệ Entity State

- [ ] Mỗi entity có ID ổn định, unique trong phạm vi đã xác định?
- [ ] Có phân biệt ID unique toàn hệ thống với ID unique theo workspace/tenant?
- [ ] Tập entity chia theo loại, không sao chép object lồng nhau thành nhiều nguồn writable?
- [ ] Quan hệ một-nhiều dùng foreign key rõ, ví dụ `task.projectId`?
- [ ] Quan hệ tùy chọn phân biệt `null` với reference chưa được tải/không tồn tại?
- [ ] Quan hệ nhiều-nhiều dùng join collection hoặc tập IDs có owner/chính sách nhất quán rõ?
- [ ] Nếu dùng composite link ID, encoding tránh collision và phù hợp backend contract?
- [ ] Có kiểm tra duplicate IDs và duplicate link tuples?
- [ ] Có kiểm tra foreign keys, workspace scope và quan hệ cross-tenant ở API/domain boundary?
- [ ] `EntityAdapter` chỉ được dùng để update collection bất biến; domain vẫn quyết định cascade/restrict?
- [ ] Khi xóa Task, dọn link theo contract; không vô tình xóa Label hoặc Member dùng chung?
- [ ] Khi xóa Label/Member/Project, đã xác định chính sách restrict/cascade/soft-delete/transfer?
- [ ] `setAll` chỉ dùng khi response thật sự là snapshot toàn phần của collection?
- [ ] Partial page/stream được cache theo query/page/scope với merge policy phù hợp?
- [ ] Relational selectors tạo ViewModel từ ID, không giữ một writable bản sao đã join?
- [ ] Index `taskIdsByProject` và `labelIdsByTask` là derived, không cạnh tranh với source relations?
- [ ] `createSelector` được memoize, projector thuần, không dispatch/HTTP?
- [ ] Selector factory theo ID có vòng đời rõ, không khởi tạo vô hạn trong getter?
- [ ] UI phân biệt `idle/loading/ready/error/notFound/unresolved/brokenRelation` theo hợp đồng?
- [ ] Component dùng `AsyncPipe` hoặc `selectSignal` đúng phiên bản, không sửa raw entities?
- [ ] Draft form và optimistic overlay tách confirmed state, response ghi server có version guard?
- [ ] Member/task confirmed updates có policy stale version và operation identity khi cần?
- [ ] Client auth scope reset project/member/task/label/link collections khi logout/đổi tenant?
- [ ] Effect có chính sách hủy request cũ và reducer có requestId/sessionEpoch guard?
- [ ] Backend xác thực quyền và business constraints, không tin ID do frontend truyền?
- [ ] Multi-HTTP graph có snapshot consistency policy, không coi `forkJoin` là database transaction?
- [ ] Temporary ID đổi sang server ID có remap mọi references một cách nhất quán?
- [ ] Dữ liệu lịch sử cần snapshot có được giữ riêng, không live join nhầm?
- [ ] Test bao phủ join, rename fan-out, move, link/unlink, delete cascade, missing ID và stale request?
- [ ] Tối ưu index, pagination và selector complexity dựa trên nhu cầu thực tế?

**Kết luận:** NgRx Entity State giúp quản lý các **tập thực thể chuẩn hóa**, còn **ID** là cách nối chúng với nhau. Quan hệ một-nhiều có thể được mô hình hóa bằng `task.projectId`, quan hệ nhiều-nhiều bằng `TaskLabelLink`, và các mảng ngược như `taskIdsByProject` nên là **selector dẫn xuất** nếu chỉ phục vụ đọc. Reducer thực hiện cập nhật bất biến theo nghiệp vụ, Effects quản lý I/O, selector ghép thành ViewModel cho Angular; còn backend bảo đảm quyền và tính đúng của dữ liệu được xác nhận. Khi tách rõ các trách nhiệm, đổi tên một member, chuyển task hoặc xóa link sẽ không buộc ứng dụng duy trì hàng loạt bản sao quan hệ không nhất quán.

### Tài liệu tham khảo

- [NgRx — Entity](https://ngrx.io/guide/entity)
- [NgRx — Entity Adapter](https://ngrx.io/guide/entity/adapter)
- [NgRx — Entity Selectors](https://ngrx.io/guide/entity/adapter#entity-selectors)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx — Actions](https://ngrx.io/guide/store/actions)
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Store Testing](https://ngrx.io/guide/store/testing)
- [NgRx — Feature Creators](https://ngrx.io/guide/store/feature-creators)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — Router](https://angular.dev/guide/routing)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil)
- [RxJS — forkJoin](https://rxjs.dev/api/index/function/forkJoin)
- [RxJS — combineLatest](https://rxjs.dev/api/index/function/combineLatest)










