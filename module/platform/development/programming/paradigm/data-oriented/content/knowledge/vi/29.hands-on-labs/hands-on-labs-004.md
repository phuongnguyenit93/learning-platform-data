# Thiết kế ảnh chụp bất biến và cập nhật dữ liệu lồng nhau

**Bối cảnh lab:** Một ứng dụng quản lý công việc lưu `Workspace → Project → Task → ChecklistStep`. Mỗi task còn có `labels` để gắn thuộc tính mở rộng. Người dùng có thể đánh dấu checklist, thêm/xóa bước và đổi nhãn; trong khi đó dashboard, audit logger và các worker khác cần đọc **một phiên bản dữ liệu ổn định**. Nếu tất cả cùng chia sẻ một cây `Map`/`List` mutable, việc cập nhật sâu ở một task có thể làm thay đổi nội dung mà reader đã chụp, hoặc để một snapshot chứa các phần dữ liệu ở hai thời điểm khác nhau.

Mục tiêu bài thực hành là xây **ảnh chụp bất biến (immutable snapshot)**, thực hiện **copy-on-write theo đường dẫn** khi cập nhật dữ liệu lồng nhau, kiểm thử các bất biến và công bố phiên bản mới một cách có kiểm soát. Đây là một bài thuộc chương **Bài thực hành** của module `DATA_ORIENTED_PROGRAMMING`: biểu diễn dữ liệu và hợp đồng rõ ràng, hạn chế mutable shared state, tách việc biến đổi khỏi lưu trữ, đồng thời cân nhắc locality, batch, ECS và hiệu năng khi cần.

> Trong lab này, *bất biến* có nghĩa là sau khi tạo snapshot, không có API được công bố nào cho phép sửa dữ liệu có thể quan sát từ snapshot đó; toàn bộ thành phần bên trong cũng phải bảo đảm điều tương tự. **`final` và một `Map` không sửa được ở lớp ngoài vẫn chưa đủ** khi phần tử bên trong là object mutable.

## 1. Kết quả cần đạt và phạm vi thực hành

Sau khi hoàn thành, bạn cần chứng minh được:

1. `Workspace` tại version `v` không đổi khi có người thay `Map`/`List` đầu vào sau khi xây dựng.
2. Cập nhật một `ChecklistStep` tạo snapshot `v+1`, giữ nguyên các task/project không liên quan.
3. Cập nhật nhãn hoặc thêm/xóa bước không làm lệch ID, thứ tự checklist hay mối quan hệ cha–con.
4. Dữ liệu không hợp lệ hoặc version cũ bị từ chối **mà không thay đổi snapshot gốc**.
5. Một thay đổi không làm đổi giá trị (*no-op*) trả lại cùng snapshot, không tăng version theo hợp đồng của lab.
6. Reader cầm `Workspace v` có thể tiếp tục đọc phiên bản cũ trong khi writer chuẩn bị `v+1`.
7. Nếu có nhiều writer, chỉ một snapshot mới được publish tại một điểm nguyên tử; update conflict không bị lặng lẽ ghi đè.
8. Chi phí copy những `Map` lớn được nhận diện, đo được và có phương án cải tiến khi cần.

**Đầu ra học viên:** sơ đồ dữ liệu; Java 17 implementation; bộ test JUnit Jupiter 5; bảng ca thử; phép đo sơ bộ và bản ghi ngắn giải thích khi nào nên dùng copy-on-write, khi nào không.

Phạm vi ví dụ giữ nguyên **một cây trạng thái trong bộ nhớ**. Lab không xây database transaction, event store, hệ phân tán hay CRDT hoàn chỉnh. Những vấn đề như persistence, conflict merge và lịch sử undo sẽ được nêu như phần mở rộng, không được giả định là đã giải quyết chỉ vì dùng immutable records.

## 2. Hợp đồng dữ liệu và trạng thái quan sát

Mô hình logic:

```mermaid
flowchart TD
    W["Workspace (version, projects)"] --> P1["Project CORE"]
    W --> P2["Project OPS"]
    P1 --> T1["Task T-1"]
    P1 --> T2["Task T-2"]
    T1 --> S1["Step S-1: done=false"]
    T1 --> S2["Step S-2: done=false"]
    T1 --> L["labels: priority=low"]
```

Một task có các trường:

| Trường | Kiểu domain | Hợp đồng |
| --- | --- | --- |
| `taskId` | `String` | Không rỗng, là identity ổn định của task trong project. |
| `title` | `String` | Không rỗng; thay tiêu đề không đổi identity. |
| `steps` | `List<ChecklistStep>` | Thứ tự có ý nghĩa; `stepId` duy nhất trong task. |
| `labels` | `Map<String,String>` | Key/value không rỗng, map có thể là rỗng; đây là metadata có kiểu đồng nhất. |
| `projectId` | `String` | Khóa Map dự án phải trùng `Project.projectId`. |
| `version` | `long` | Version snapshot không âm, tăng đúng 1 khi có thay đổi giá trị. |

Một `Project` chứa `Map<String,Task>`; một `Workspace` chứa `Map<String,Project>`. Các map ở đây **là index theo ID**, không phải thay thế schema của `Task` hoặc `ChecklistStep`. Mỗi record có trường được định nghĩa rõ để giảm nhầm lẫn kiểu và ngữ nghĩa.

### 2.1. Bốn bất biến bắt buộc

**Bất biến A — cấu trúc hợp lệ:** không có ID rỗng, entry `null` hoặc khóa Map khác ID của record con. Không được có hai step cùng `stepId` trong một task.

**Bất biến B — ảnh chụp bất biến sâu:** snapshot không đổi sau khi đã công bố, kể cả khi caller sửa các collection từng dùng để xây snapshot. Mọi path từ root đến leaf chỉ đi qua record bất biến, `String`, collection không thể chỉnh sửa qua API, hoặc value đã được defensive copy đúng mức.

**Bất biến C — cập nhật cục bộ và chính xác:** update task T-1 chỉ đổi dữ liệu có liên quan. Task T-2 và Project OPS tiếp tục giữ nguyên giá trị. Sibling không bị xóa, nhân bản hoặc mất metadata. Những object con bất biến không đổi **có thể dùng chung tham chiếu** giữa các snapshot.

**Bất biến D — version/publish:** chỉ một `Workspace` hoàn chỉnh được đưa ra cho reader; version mới được tạo khi có thay đổi và không bao giờ làm một snapshot cũ “tự thay đổi”.

### 2.2. Cấu trúc dữ liệu cần phân biệt

```text
Workspace v0
  projects["CORE"]
    tasks["T-1"]
      steps = [("S-1", false), ("S-2", false)]
      labels = {"priority":"low"}
    tasks["T-2"]  (không đổi)
  projects["OPS"] (không đổi)

setDone("CORE", "T-1", "S-1", true)

Workspace v1
  projects["CORE"]          (Project mới)
    tasks["T-1"]             (Task mới)
      steps = [("S-1", true), ("S-2", false)]  (List mới)
      labels = {"priority":"low"}             (được reuse an toàn)
    tasks["T-2"]             (cùng immutable Task như v0)
  projects["OPS"]            (cùng immutable Project như v0)
```

Một bản sao toàn bộ đồ thị object tại mỗi thay đổi thường tốn kém không cần thiết. Nhưng chỉ tạo một `Workspace` mới trong khi vẫn giữ các `List` mutable ở bên trong cũng không đủ. Giải pháp là **copy đúng phần đường dẫn bị thay đổi**, tái sử dụng các nhánh đã chứng minh bất biến.

## 3. Bài khởi động: tại sao shallow copy không phải deep immutability?

Xét code sau:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

Map<String, Object> task = new HashMap<>();
List<String> steps = new ArrayList<>(List.of("design", "test"));
task.put("steps", steps);

Map<String, Object> snapshot = Map.copyOf(task);
steps.add("deploy");

System.out.println(snapshot.get("steps"));
// [design, test, deploy] — snapshot ngoài không sửa được,
// nhưng List bên trong vẫn là cùng object mutable.
```

Ở đây `Map.copyOf` ngăn `put/remove` qua Map kết quả, không tạo bản sao sâu cho `List` value. `Collections.unmodifiableMap` cũng không giải quyết aliasing của các value lồng nhau; nó thường chỉ là một view không sửa được.

**Nhiệm vụ 1:** Giải thích tại sao thêm `final` cho biến `snapshot` không sửa được lỗi. Sau đó đề xuất hai cách giải quyết: (1) tạo `List.copyOf(steps)` tại thời điểm dựng dữ liệu có schema; (2) chuyển sang các record/collections mà **mỗi tầng** bảo vệ đầu vào và các leaf là immutable.

### 3.1. Bảng phân biệt nhanh

| Kỹ thuật | Ngăn thay reference của biến? | Ngăn sửa collection qua reference đó? | Ngăn sửa mutable value lồng sâu? |
| --- | --- | --- | --- |
| `final Map<K,V> m` | Có | Không, nếu Map mutable | Không |
| `Collections.unmodifiableMap(m)` | Không liên quan biến | Có, qua view | Không; Map nguồn còn có thể thay |
| `Map.copyOf(m)` | Không liên quan biến | Có | Không, nếu value mutable |
| `record Task(List<Step> steps)` không defensive copy | Fields cố định | Không, nếu nhận List mutable | Không |
| `record Task` với `List.copyOf` và `Step` immutable | Fields cố định | Có, qua accessor | Có, trong đồ thị đúng kiểu của lab |

**Không có “deep freeze” tổng quát cho mọi object Java chỉ bằng gọi `Map.copyOf` một lần.** Phải hiểu rõ cấu trúc và ownership của dữ liệu.

## 4. Thiết kế API: tách phép biến đổi khỏi nơi lưu snapshot

Thay vì viết:

```java
// Pseudocode của mô hình POJO mutable, KHÔNG chạy với record của lab:
// Anti-pattern: sửa trực tiếp nhiều tầng rồi mới tăng version.
workspace.projects().get(projectId)
    .tasks().get(taskId).steps().get(stepIndex)
    .setDone(true);
```

ta xây một API theo giá trị:

```text
Workspace setStepDone(Workspace old, expectedVersion,
                      projectId, taskId, stepId, done)

Workspace appendStep(Workspace old, expectedVersion,
                     projectId, taskId, ChecklistStep step)

Workspace removeStep(Workspace old, expectedVersion,
                     projectId, taskId, stepId)

Workspace putLabel(Workspace old, expectedVersion,
                   projectId, taskId, key, value)
```

**Bên trong các hàm này không có I/O, không dùng đồng hồ hệ thống và không phát event.** Kết quả hoàn toàn phụ thuộc input; nếu cần ghi DB hoặc publish, hãy để lớp điều phối thực hiện **sau khi** chọn và commit snapshot mới.

### 4.1. Quy ước failure/no-op của lab

| Trường hợp | Hành vi |
| --- | --- |
| ID project/task/step không tồn tại | `NoSuchElementException`; snapshot gốc không đổi. |
| ID mới trùng, ID rỗng hoặc label không hợp lệ | `IllegalArgumentException`; không tạo snapshot mới. |
| `expectedVersion` khác `old.version` | `ConcurrentModificationException`; không cập nhật lặng lẽ. |
| Đặt `done` bằng giá trị đã có hoặc gán lại label cùng giá trị | Trả về chính `old`, không tăng version. |
| Đổi một giá trị hợp lệ | Tạo snapshot mới có `version = old.version + 1`. |
| Không còn số version `long` để tăng | `ArithmeticException` bằng `Math.addExact`; không làm đổi `old`. |

Chính sách **no-op không tăng version** là quyết định của lab, không phải bắt buộc của mọi hệ thống. Có hệ thống đếm mọi command ngay cả khi không đổi giá trị. Khi làm sản phẩm thật, phải ghi hợp đồng version rõ ràng và kiểm thử đúng chính sách đó.

### 4.2. Copy-on-write theo đường dẫn

Một cập nhật `steps[0].done` đi qua:

```mermaid
flowchart LR
    S["Snapshot v0"] --> P["Tìm Project"]
    P --> T["Tìm Task"]
    T --> L["Clone List steps"]
    L --> R["Thay Step bất biến"]
    R --> NT["Tạo Task mới"]
    NT --> NP["Tạo Project mới với Map tasks copy"]
    NP --> NW["Tạo Workspace v1 với Map projects copy"]
```

Hai `Map` dọc đường (projects và tasks trong project vừa thay đổi) được dựng lại. Các `Project` và `Task` không đổi vẫn là object bất biến có thể **structural share**. Cách làm này **chưa phải persistent HAMT**, vì `HashMap`/`Map.copyOf` vẫn sao chép các entry của những Map trên đường cập nhật; xem mục hiệu năng.

## 5. Chuẩn bị môi trường lab

Mục tiêu là Java 17, không cần database hay framework để chạy phần mẫu.

```text
JDK 17+
SnapshotLab.java               # mã mẫu chạy độc lập
SnapshotLabTest.java           # JUnit Jupiter 5, nếu chạy test
```

Phần `SnapshotLab.java` sử dụng `record`, `Map.copyOf`, `List.copyOf`, `Math.addExact` và `AtomicReference` thuộc Java SE. Phần JUnit Jupiter 5 cần dependency/test runner trong project của bạn; JUnit không có sẵn trong Java SE.

**Quy trình học:** tự thiết kế trước từ mục 2–4, triển khai hàm `setStepDone`, chạy các ca vàng, sau đó đối chiếu mã tham chiếu ở mục tiếp theo. Không chép mã tham chiếu rồi coi một lần in ra kết quả đúng là đủ.

## 6. Mã tham chiếu Java 17: record bất biến và cập nhật theo đường dẫn

Tạo `SnapshotLab.java`. Đoạn mã dưới đây gồm bốn record domain, ba thao tác trên checklist, một thao tác trên labels, lớp lưu snapshot và các kiểm tra thủ công trong `main`. Mọi thao tác `setStepDone`, `appendStep`, `removeStep` và `putLabel` **trả `Workspace` mới** hoặc chính snapshot cũ nếu không thay đổi; chúng không sửa đối số đầu vào.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

public final class SnapshotLab {
    private SnapshotLab() {}

    private static String requiredText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                field + " không được rỗng");
        }
        return value;
    }

    public record ChecklistStep(String stepId, boolean done) {
        public ChecklistStep {
            requiredText(stepId, "stepId");
        }
    }

    public record Task(
        String taskId,
        String title,
        List<ChecklistStep> steps,
        Map<String, String> labels
    ) {
        public Task {
            requiredText(taskId, "taskId");
            requiredText(title, "title");
            Objects.requireNonNull(steps, "steps");
            Objects.requireNonNull(labels, "labels");

            // Các Step chỉ chứa String/boolean, không có mutable fields.
            steps = List.copyOf(steps);
            Set<String> stepIds = new HashSet<>();
            for (ChecklistStep step : steps) {
                if (!stepIds.add(step.stepId())) {
                    throw new IllegalArgumentException(
                        "Trùng stepId: " + step.stepId());
                }
            }

            // Label là metadata động nhưng value có kiểu String.
            for (var entry : labels.entrySet()) {
                requiredText(entry.getKey(), "label key");
                requiredText(entry.getValue(), "label value");
            }
            labels = Map.copyOf(labels);
        }
    }

    public record Project(
        String projectId,
        Map<String, Task> tasks
    ) {
        public Project {
            requiredText(projectId, "projectId");
            Objects.requireNonNull(tasks, "tasks");
            for (var entry : tasks.entrySet()) {
                if (entry.getValue() == null ||
                    !Objects.equals(
                        entry.getKey(), entry.getValue().taskId())) {
                    throw new IllegalArgumentException(
                        "Map key phải trùng taskId");
                }
            }
            tasks = Map.copyOf(tasks);
        }
    }

    public record Workspace(
        long version,
        Map<String, Project> projects
    ) {
        public Workspace {
            if (version < 0L) {
                throw new IllegalArgumentException(
                    "Version không được âm");
            }
            Objects.requireNonNull(projects, "projects");
            for (var entry : projects.entrySet()) {
                if (entry.getValue() == null ||
                    !Objects.equals(
                        entry.getKey(),
                        entry.getValue().projectId())) {
                    throw new IllegalArgumentException(
                        "Map key phải trùng projectId");
                }
            }
            projects = Map.copyOf(projects);
        }
    }

    private static void requireVersion(
        Workspace state, long expectedVersion
    ) {
        Objects.requireNonNull(state, "state");
        if (state.version() != expectedVersion) {
            throw new ConcurrentModificationException(
                "Dự kiến version " + expectedVersion +
                ", thực tế " + state.version());
        }
    }

    private static Project requireProject(
        Workspace state, String projectId
    ) {
        Project project = state.projects().get(projectId);
        if (project == null) {
            throw new NoSuchElementException(
                "Không có project: " + projectId);
        }
        return project;
    }

    public static Task taskAt(
        Workspace state, String projectId, String taskId
    ) {
        Objects.requireNonNull(state, "state");
        Project project = requireProject(state, projectId);
        Task task = project.tasks().get(taskId);
        if (task == null) {
            throw new NoSuchElementException(
                "Không có task: " + taskId);
        }
        return task;
    }

    private static int indexOfStep(Task task, String stepId) {
        for (int i = 0; i < task.steps().size(); i++) {
            if (task.steps().get(i).stepId().equals(stepId)) {
                return i;
            }
        }
        throw new NoSuchElementException(
            "Không có step: " + stepId);
    }

    // Copy đúng đường: Task -> Project -> Workspace.
    private static Workspace replaceTask(
        Workspace oldState,
        String projectId,
        String taskId,
        Task newTask
    ) {
        Project oldProject = requireProject(oldState, projectId);
        Task oldTask = taskAt(oldState, projectId, taskId);
        Objects.requireNonNull(newTask, "newTask");
        if (!newTask.taskId().equals(taskId)) {
            throw new IllegalArgumentException(
                "Không thể thay identity của task");
        }
        if (oldTask.equals(newTask)) {
            return oldState; // No-op: giữ cùng version, reference.
        }

        // Tính version trước khi chuẩn bị commit; overflow sẽ fail.
        long newVersion = Math.addExact(oldState.version(), 1L);

        Map<String, Task> newTasks =
            new HashMap<>(oldProject.tasks());
        newTasks.put(taskId, newTask);
        Project newProject = new Project(projectId, newTasks);

        Map<String, Project> newProjects =
            new HashMap<>(oldState.projects());
        newProjects.put(projectId, newProject);
        return new Workspace(newVersion, newProjects);
    }

    public static Workspace setStepDone(
        Workspace oldState, long expectedVersion,
        String projectId, String taskId,
        String stepId, boolean done
    ) {
        requireVersion(oldState, expectedVersion);
        Task task = taskAt(oldState, projectId, taskId);
        int row = indexOfStep(task, stepId);
        ChecklistStep oldStep = task.steps().get(row);
        if (oldStep.done() == done) {
            return oldState;
        }

        List<ChecklistStep> nextSteps =
            new ArrayList<>(task.steps());
        nextSteps.set(row, new ChecklistStep(stepId, done));
        Task changed = new Task(
            task.taskId(), task.title(), nextSteps, task.labels());
        return replaceTask(
            oldState, projectId, taskId, changed);
    }

    public static Workspace appendStep(
        Workspace oldState, long expectedVersion,
        String projectId, String taskId,
        ChecklistStep step
    ) {
        requireVersion(oldState, expectedVersion);
        Objects.requireNonNull(step, "step");
        Task task = taskAt(oldState, projectId, taskId);
        for (ChecklistStep existing : task.steps()) {
            if (existing.stepId().equals(step.stepId())) {
                throw new IllegalArgumentException(
                    "Trùng stepId: " + step.stepId());
            }
        }
        List<ChecklistStep> nextSteps =
            new ArrayList<>(task.steps());
        nextSteps.add(step);
        Task changed = new Task(
            task.taskId(), task.title(), nextSteps, task.labels());
        return replaceTask(
            oldState, projectId, taskId, changed);
    }

    // Xóa ổn định: các step còn lại giữ thứ tự.
    public static Workspace removeStep(
        Workspace oldState, long expectedVersion,
        String projectId, String taskId,
        String stepId
    ) {
        requireVersion(oldState, expectedVersion);
        Task task = taskAt(oldState, projectId, taskId);
        int row = indexOfStep(task, stepId);
        List<ChecklistStep> nextSteps =
            new ArrayList<>(task.steps());
        nextSteps.remove(row);
        Task changed = new Task(
            task.taskId(), task.title(), nextSteps, task.labels());
        return replaceTask(
            oldState, projectId, taskId, changed);
    }

    public static Workspace putLabel(
        Workspace oldState, long expectedVersion,
        String projectId, String taskId,
        String key, String value
    ) {
        requireVersion(oldState, expectedVersion);
        requiredText(key, "label key");
        requiredText(value, "label value");
        Task task = taskAt(oldState, projectId, taskId);
        if (value.equals(task.labels().get(key))) {
            return oldState;
        }
        Map<String, String> nextLabels =
            new HashMap<>(task.labels());
        nextLabels.put(key, value);
        Task changed = new Task(
            task.taskId(), task.title(), task.steps(), nextLabels);
        return replaceTask(
            oldState, projectId, taskId, changed);
    }

    // Ranh giới công bố: một reference chứa trọn snapshot.
    public static final class Store {
        private final AtomicReference<Workspace> current;

        public Store(Workspace initial) {
            current = new AtomicReference<>(
                Objects.requireNonNull(initial, "initial"));
        }

        public Workspace read() {
            return current.get();
        }

        // CAS một lần; false nghĩa là caller cần đọc và quyết định lại.
        public boolean setStepDoneIfVersion(
            long expectedVersion,
            String projectId, String taskId,
            String stepId, boolean done
        ) {
            Workspace before = current.get();
            if (before.version() != expectedVersion) {
                return false;
            }
            Workspace after = setStepDone(
                before, expectedVersion,
                projectId, taskId, stepId, done);
            return current.compareAndSet(before, after);
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // Cố ý dùng mutable builders để kiểm tra defensive copy.
        List<ChecklistStep> builderSteps =
            new ArrayList<>(List.of(
                new ChecklistStep("S-1", false),
                new ChecklistStep("S-2", false)));
        Map<String, String> builderLabels =
            new HashMap<>(Map.of("priority", "low"));

        Task first = new Task(
            "T-1", "Prepare release",
            builderSteps, builderLabels);
        Task sibling = new Task(
            "T-2", "Review",
            List.of(new ChecklistStep("S-9", true)),
            Map.of());

        Map<String, Task> builderTasks = new HashMap<>();
        builderTasks.put("T-1", first);
        builderTasks.put("T-2", sibling);
        Project core = new Project("CORE", builderTasks);
        Project ops = new Project("OPS", Map.of());

        Map<String, Project> builderProjects = new HashMap<>();
        builderProjects.put("CORE", core);
        builderProjects.put("OPS", ops);
        Workspace v0 = new Workspace(0L, builderProjects);

        // Caller sửa nguồn, snapshot v0 vẫn không đổi.
        builderSteps.add(new ChecklistStep("INJECTED", true));
        builderLabels.put("priority", "hacked");
        builderTasks.clear();
        builderProjects.clear();
        check(taskAt(v0, "CORE", "T-1").steps().size() == 2,
            "Builder steps đã ảnh hưởng snapshot");
        check("low".equals(
            taskAt(v0, "CORE", "T-1").labels().get("priority")),
            "Builder labels đã ảnh hưởng snapshot");

        Workspace v1 = setStepDone(
            v0, 0L, "CORE", "T-1", "S-1", true);
        Workspace v2 = appendStep(
            v1, 1L, "CORE", "T-1",
            new ChecklistStep("S-3", false));
        Workspace v3 = putLabel(
            v2, 2L, "CORE", "T-1", "priority", "high");
        Workspace v4 = removeStep(
            v3, 3L, "CORE", "T-1", "S-2");

        Task oldTask = taskAt(v0, "CORE", "T-1");
        Task finalTask = taskAt(v4, "CORE", "T-1");
        check(!oldTask.steps().get(0).done(),
            "v0 đã bị sửa ngầm");
        check(oldTask.steps().size() == 2,
            "Số step v0 bị thay đổi");
        check(finalTask.steps().equals(List.of(
            new ChecklistStep("S-1", true),
            new ChecklistStep("S-3", false))),
            "Cập nhật danh sách step sai");
        check("high".equals(finalTask.labels().get("priority")),
            "Cập nhật label sai");
        check(v4.version() == 4L, "Version sai");

        // Hai nhánh không liên quan được tái sử dụng.
        check(taskAt(v0, "CORE", "T-2") ==
              taskAt(v4, "CORE", "T-2"),
            "Sibling immutable không được reuse");
        check(v0.projects().get("OPS") ==
              v4.projects().get("OPS"),
            "Project OPS không được reuse");

        Workspace noop = setStepDone(
            v4, 4L, "CORE", "T-1", "S-1", true);
        check(noop == v4, "No-op phải trả lại same snapshot");

        Store store = new Store(v0);
        boolean firstPublish = store.setStepDoneIfVersion(
            0L, "CORE", "T-1", "S-1", true);
        boolean stalePublish = store.setStepDoneIfVersion(
            0L, "CORE", "T-1", "S-2", true);
        check(firstPublish && !stalePublish,
            "CAS/version guard không đúng");
        check(store.read().version() == 1L,
            "Publish version sai");
        check(!oldTask.steps().get(0).done(),
            "Reader giữ v0 phải thấy v0");

        System.out.println("v0 = " + v0.version());
        System.out.println("v4 = " + v4.version());
        System.out.println(finalTask.steps());
        // v0 = 0; v4 = 4
        // [ChecklistStep[stepId=S-1, done=true],
        //  ChecklistStep[stepId=S-3, done=false]]
    }
}
```

### 6.1. Đọc code theo đường cập nhật

Khi gọi `setStepDone(v0, 0, "CORE", "T-1", "S-1", true)`:

1. Kiểm tra version, tìm project, task và step theo **ID ổn định**.
2. Clone danh sách step từ task cũ rồi thay **một Step immutable** ở đúng index.
3. Tạo `Task` mới. Constructor của Task dùng `List.copyOf` và `Map.copyOf`, vì vậy caller không được phép chỉnh sửa các collection bên trong snapshot.
4. Tạo Map `tasks` mới chứa Task vừa thay, giữ nguyên các Task còn lại (cùng các reference bất biến).
5. Tạo `Project` mới cho project đang thay.
6. Tạo Map `projects` mới chứa Project vừa thay, giữ nguyên Project OPS.
7. Tạo `Workspace(version+1, projects)` hoàn chỉnh; **không có lời gọi nào sửa `v0`**.

Nếu step đã có đúng `done=true`, hàm trả chính `v0` mà không tạo snapshot mới. Nếu version sai hoặc ID không có, thao tác ném lỗi trước khi có bất kỳ thay đổi nào trên snapshot đầu vào.

### 6.2. Vì sao dùng Map trong snapshot không mâu thuẫn DOP?

`Map<String,Project>` và `Map<String,Task>` là **index theo ID** cho số lượng project/task thay đổi. Chúng có giá trị miền được xác định bằng kiểu record, không phải `Map<String,Object>` thay cho mọi field. Đây là sự phân chia vai trò rõ ràng:

- **Record:** hợp đồng cấu trúc của Workspace/Project/Task/Step.
- **Map:** tra cứu một entity theo ID.
- **List:** danh sách step có thứ tự.
- **Hàm biến đổi:** nhận snapshot và trả giá trị mới.
- **Store:** một nơi duy nhất công bố reference của snapshot hiện hành.

Với dữ liệu lớn và các vòng xử lý CPU nóng, bạn có thể cân nhắc lưu phần số trong primitive arrays/SoA. Nhưng muốn update bất biến ở dạng cột phải giữ cùng permutation/identity giữa các cột; chưa nên đánh đổi correctness chỉ để tránh object trong lab này.

### 6.3. Map.copyOf là bất biến lớp Map, không phải persistent Map

Mỗi lần `replaceTask` thực hiện hai phép tạo `HashMap` mới từ các Map cũ, rồi các record constructor dùng `Map.copyOf`. Với `P` project và `T` task trong project đang đổi, chi phí copy entry là xấp xỉ `O(P+T)`, chưa tính clone danh sách step `O(S)` hoặc labels `O(L)` khi cần. Đây là **copy-on-write theo đường dẫn ở mức object**, không đạt `O(log N)` cho cập nhật map lớn như một số persistent tree/HAMT.

Điều đáng giữ là **nhánh không đổi được share an toàn**; điều đáng đo là chi phí dựng lại các bảng index đang lớn. Không nên gán một độ phức tạp mặc định “O(1)” chỉ vì các object leaf không đổi được tái sử dụng.

## 7. JUnit Jupiter 5: kiểm thử đúng bất biến, không chỉ đúng một output

Bước này tạo file `SnapshotLabTest.java`. Bộ test dùng một số ví dụ **có kết quả tính bằng tay**, sau đó thực hiện các chuỗi thao tác có seed tái lập. Không gọi `Store` trong phép thử tính toán thuần trừ khi cần xác minh publish; bản thân `setStepDone` phải chạy được ngoài lớp lưu trữ.

### 7.1. Bộ kiểm thử minh họa

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Random;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SnapshotLabTest {
    private static SnapshotLab.Workspace initial() {
        var first = new SnapshotLab.Task(
            "T-1", "Prepare",
            List.of(
                new SnapshotLab.ChecklistStep("S-1", false),
                new SnapshotLab.ChecklistStep("S-2", false)),
            Map.of("priority", "low"));
        var sibling = new SnapshotLab.Task(
            "T-2", "Review", List.of(), Map.of());
        var core = new SnapshotLab.Project(
            "CORE", Map.of("T-1", first, "T-2", sibling));
        var ops = new SnapshotLab.Project("OPS", Map.of());
        return new SnapshotLab.Workspace(
            0L, Map.of("CORE", core, "OPS", ops));
    }

    private static SnapshotLab.Task first(
            SnapshotLab.Workspace state) {
        return SnapshotLab.taskAt(state, "CORE", "T-1");
    }

    @Test
    void defensiveCopyProtectsEveryNestedCollection() {
        List<SnapshotLab.ChecklistStep> steps =
            new ArrayList<>(List.of(
                new SnapshotLab.ChecklistStep("A", false)));
        Map<String, String> labels =
            new HashMap<>(Map.of("priority", "low"));
        var task = new SnapshotLab.Task(
            "T-1", "Prepare", steps, labels);

        Map<String, SnapshotLab.Task> tasks =
            new HashMap<>(Map.of("T-1", task));
        var project = new SnapshotLab.Project("CORE", tasks);
        Map<String, SnapshotLab.Project> projects =
            new HashMap<>(Map.of("CORE", project));
        var snapshot = new SnapshotLab.Workspace(0L, projects);

        steps.add(new SnapshotLab.ChecklistStep("B", true));
        labels.put("priority", "hacked");
        tasks.clear();
        projects.clear();

        var observed = SnapshotLab.taskAt(
            snapshot, "CORE", "T-1");
        assertEquals(List.of(
            new SnapshotLab.ChecklistStep("A", false)),
            observed.steps());
        assertEquals("low", observed.labels().get("priority"));
        assertEquals(1, snapshot.projects().size());

        assertThrows(UnsupportedOperationException.class,
            () -> observed.steps().add(
                new SnapshotLab.ChecklistStep("C", true)));
        assertThrows(UnsupportedOperationException.class,
            () -> observed.labels().put("other", "x"));
        assertThrows(UnsupportedOperationException.class,
            () -> snapshot.projects().put(
                "X", new SnapshotLab.Project("X", Map.of())));
    }

    @Test
    void updateOneDeepStepKeepsOldSnapshotAndSiblings() {
        var before = initial();
        var after = SnapshotLab.setStepDone(
            before, 0L, "CORE", "T-1", "S-1", true);

        assertEquals(0L, before.version());
        assertEquals(1L, after.version());
        assertFalse(first(before).steps().get(0).done());
        assertTrue(first(after).steps().get(0).done());
        assertEquals(first(before).steps().get(1),
                     first(after).steps().get(1));

        // Hai nhánh không đổi có thể reuse cùng object immutable.
        assertSame(
            SnapshotLab.taskAt(before, "CORE", "T-2"),
            SnapshotLab.taskAt(after, "CORE", "T-2"));
        assertSame(
            before.projects().get("OPS"),
            after.projects().get("OPS"));
        assertNotSame(
            before.projects().get("CORE"),
            after.projects().get("CORE"));
        assertNotSame(first(before), first(after));
    }

    @Test
    void addRemoveAndLabelEditKeepCorrectPathAndVersion() {
        var v0 = initial();
        var v1 = SnapshotLab.appendStep(
            v0, 0L, "CORE", "T-1",
            new SnapshotLab.ChecklistStep("S-3", false));
        var v2 = SnapshotLab.removeStep(
            v1, 1L, "CORE", "T-1", "S-1");
        var v3 = SnapshotLab.putLabel(
            v2, 2L, "CORE", "T-1", "priority", "high");

        assertEquals(List.of(
            new SnapshotLab.ChecklistStep("S-2", false),
            new SnapshotLab.ChecklistStep("S-3", false)),
            first(v3).steps());
        assertEquals("high", first(v3).labels().get("priority"));
        assertEquals(3L, v3.version());

        assertEquals(2, first(v0).steps().size());
        assertEquals("low", first(v0).labels().get("priority"));
        assertEquals(0L, v0.version());
        assertSame(
            SnapshotLab.taskAt(v0, "CORE", "T-2"),
            SnapshotLab.taskAt(v3, "CORE", "T-2"));
    }

    @Test
    void noOpReturnsExactSameSnapshotAndDoesNotCountEvent() {
        var v0 = initial();
        var noStepChange = SnapshotLab.setStepDone(
            v0, 0L, "CORE", "T-1", "S-2", false);
        assertSame(v0, noStepChange);

        var noLabelChange = SnapshotLab.putLabel(
            v0, 0L, "CORE", "T-1", "priority", "low");
        assertSame(v0, noLabelChange);
        assertEquals(0L, v0.version());
    }

    @Test
    void invalidCommandsNeverMutateOldSnapshot() {
        var v0 = initial();
        var original = first(v0);

        assertThrows(ConcurrentModificationException.class,
            () -> SnapshotLab.setStepDone(
                v0, 99L, "CORE", "T-1", "S-1", true));
        assertThrows(NoSuchElementException.class,
            () -> SnapshotLab.setStepDone(
                v0, 0L, "CORE", "T-1", "missing", true));
        assertThrows(NoSuchElementException.class,
            () -> SnapshotLab.removeStep(
                v0, 0L, "UNKNOWN", "T-1", "S-1"));
        assertThrows(IllegalArgumentException.class,
            () -> SnapshotLab.appendStep(
                v0, 0L, "CORE", "T-1",
                new SnapshotLab.ChecklistStep("S-2", false)));
        assertThrows(IllegalArgumentException.class,
            () -> SnapshotLab.putLabel(
                v0, 0L, "CORE", "T-1", "", "x"));
        assertThrows(IllegalArgumentException.class,
            () -> new SnapshotLab.Project(
                "CORE", Map.of("wrong", original)));
        assertThrows(IllegalArgumentException.class,
            () -> new SnapshotLab.Task(
                "T-3", "Test",
                List.of(
                    new SnapshotLab.ChecklistStep("D", true),
                    new SnapshotLab.ChecklistStep("D", false)),
                Map.of()));

        assertEquals(original, first(v0));
        assertEquals(0L, v0.version());
    }

    @Test
    void versionOverflowIsRejectedWithoutChangingInput() {
        var base = initial();
        var max = new SnapshotLab.Workspace(
            Long.MAX_VALUE, base.projects());

        assertThrows(ArithmeticException.class,
            () -> SnapshotLab.setStepDone(
                max, Long.MAX_VALUE,
                "CORE", "T-1", "S-1", true));
        assertEquals(Long.MAX_VALUE, max.version());
        assertFalse(first(max).steps().get(0).done());
    }

    @Test
    void casPublishesOneCompleteVersionAndRejectsStaleWrite() {
        var original = initial();
        var store = new SnapshotLab.Store(original);
        var heldByReader = store.read();

        assertTrue(store.setStepDoneIfVersion(
            0L, "CORE", "T-1", "S-1", true));
        assertFalse(store.setStepDoneIfVersion(
            0L, "CORE", "T-1", "S-2", false));

        var published = store.read();
        assertEquals(1L, published.version());
        assertTrue(first(published).steps().get(0).done());
        assertFalse(first(published).steps().get(1).done());
        assertEquals(0L, heldByReader.version());
        assertFalse(first(heldByReader).steps().get(0).done());
    }

    @Test
    void deterministicRandomTraceMatchesIndependentListModel() {
        for (int trial = 0; trial < 16; trial++) {
            long seed = 0x2026_5EEDL + trial;
            Random random = new Random(seed);
            var actual = initial();

            // Oracle mô tả danh sách hàng, không copy Workspace Map.
            List<SnapshotLab.ChecklistStep> model =
                new ArrayList<>(first(actual).steps());
            Map<String, String> modelLabels =
                new HashMap<>(first(actual).labels());
            long nextStep = 3L;

            for (int step = 0; step < 350; step++) {
                long oldVersion = actual.version();
                var beforeTask = first(actual);
                int operation = model.isEmpty()
                    ? 0 : random.nextInt(5);

                switch (operation) {
                    case 0, 4 -> { // Append step mới duy nhất.
                        var value = new SnapshotLab.ChecklistStep(
                            "S-" + nextStep++, random.nextBoolean());
                        actual = SnapshotLab.appendStep(
                            actual, oldVersion,
                            "CORE", "T-1", value);
                        model.add(value);
                    }
                    case 1 -> { // Toggle một step hiện hành.
                        int index = random.nextInt(model.size());
                        var old = model.get(index);
                        boolean done = random.nextBoolean();
                        actual = SnapshotLab.setStepDone(
                            actual, oldVersion, "CORE", "T-1",
                            old.stepId(), done);
                        model.set(index,
                            new SnapshotLab.ChecklistStep(
                                old.stepId(), done));
                    }
                    case 2 -> { // Stable remove theo ID.
                        int index = random.nextInt(model.size());
                        String id = model.get(index).stepId();
                        actual = SnapshotLab.removeStep(
                            actual, oldVersion,
                            "CORE", "T-1", id);
                        model.remove(index);
                    }
                    case 3 -> { // Gán label mới hoặc no-op.
                        String value = "P" + random.nextInt(4);
                        actual = SnapshotLab.putLabel(
                            actual, oldVersion,
                            "CORE", "T-1",
                            "priority", value);
                        modelLabels.put("priority", value);
                    }
                    default -> throw new AssertionError(
                        "Operation ngoài miền");
                }

                var expectedTask = new SnapshotLab.Task(
                    "T-1", "Prepare", model, modelLabels);
                assertEquals(expectedTask, first(actual),
                    "seed=" + seed + ", step=" + step +
                    ", op=" + operation);
                boolean changed = !expectedTask.equals(beforeTask);
                assertEquals(oldVersion + (changed ? 1L : 0L),
                    actual.version(),
                    "Version không đúng, seed=" + seed +
                    ", step=" + step);
            }
        }
    }
}
```

### 7.2. Những lỗi test phải bắt được

| Mutation cố ý trong code | Ca kiểm thử phát hiện |
| --- | --- |
| Bỏ `List.copyOf(steps)` trong constructor `Task`. | Sửa `builderSteps` sau khi chụp, hoặc gọi `steps().add`. |
| Bỏ `Map.copyOf(labels)`. | Thay `builderLabels` sau khi chụp hoặc `labels().put`. |
| Chỉ tạo `Workspace` mới, sửa `Task.steps` cũ. | Snapshot v0 thay đổi, test old/new và random trace. |
| Khi thay T-1, bỏ quên T-2 trong new Map. | Kiểm tra sibling bằng reference và equality. |
| Dùng `stepIndex` cũ làm ID sau khi xóa. | Appended/removed trace và kiểm tra thứ tự step. |
| `version++` ngay cả khi no-op. | Test no-op và randomized version assertion. |
| Chấp nhận `expectedVersion` lỗi thời. | Test stale write và exception. |
| Không kiểm tra duplicate step ID. | Test append trùng và constructor duplicate. |
| Version tăng bằng `version+1` và cho phép overflow. | Test `Long.MAX_VALUE`. |
| Không atomically publish root reference. | Test/cấu trúc concurrency, xem mục 9. |

Mutation testing là phương pháp **đưa lỗi vào bản thử có chủ đích** để xem test có phát hiện hay không; không để lại lỗi trong production. Test ngẫu nhiên có seed giúp tái lập, nhưng không thay thế golden examples hoặc bằng chứng đồng bộ đa luồng.

### 7.3. Tại sao không chỉ kiểm tra version và số step?

Một thao tác sai có thể vẫn tăng version đúng và giữ số step đúng nhưng gán `done` của S-1 cho S-2. Test cần đối chiếu **ID + trạng thái + thứ tự** của từng `ChecklistStep`. Tương tự, hai Map có cùng số entry vẫn có thể chứa sai task hoặc sai label.

Hãy so **nội dung domain** bằng record equality, rồi bổ sung kiểm tra reference sharing chỉ khi đây là lựa chọn thiết kế có chủ ý. Không nên dùng `assertSame` cho các object phải được tái tạo khác, hoặc dựa vào thứ tự iteration `Map.copyOf` để so kết quả.

## 8. Nhiệm vụ nâng cao: chọn mức độ “sao chụp sâu” phù hợp

### 8.1. Vì sao `List.copyOf` đủ trong ví dụ này?

`ChecklistStep` là record gồm `String stepId` và `boolean done`. `String` bất biến, `boolean` là primitive; vì vậy, **một bản sao danh sách chứa các Step bất biến** là đủ để bảo vệ nội dung trong phạm vi mô hình này. `Task` copy danh sách và map labels; `Project` copy map tasks có value là Task bất biến; `Workspace` copy map projects có value là Project bất biến.

Nói cách khác, bất biến sâu có thể đạt được bằng cách **bảo vệ ở từng ranh giới chứa collection** và buộc leaf cũng bất biến. Không cần clone đệ quy mọi record immutable mỗi khi tạo snapshot mới.

**Giới hạn khi tạo snapshot:** defensive copy bảo vệ khỏi mutation **sau khi** copy hoàn tất. Nếu thread khác đang sửa builder Map/List **trong lúc** constructor chụp dữ liệu, snapshot có thể không đại diện cho một thời điểm logic nhất quán hoặc phép copy có thể thất bại. Cần một owner duy nhất, lock/barrier hoặc nguồn immutable đã được publish trước khi bắt đầu dựng snapshot; `Map.copyOf` không biến thao tác đọc nhiều collection mutable thành transaction nguyên tử.

### 8.2. Trường hợp chưa đủ: Step chứa mảng mutable

Nếu thay định nghĩa thành:

```java
record UnsafeStep(String stepId, byte[] attachmentBytes) {}
```

thì record vẫn không deep immutable:

```java
byte[] bytes = {1, 2, 3};
UnsafeStep step = new UnsafeStep("S-1", bytes);
bytes[0] = 99;
// step.attachmentBytes()[0] == 99
```

Muốn snapshot bất biến, cần **defensive copy khi nhận và khi trả** mảng, hoặc thay `byte[]` bằng một kiểu value/snapshot có contract ownership đủ mạnh.

Ví dụ một class (không dùng record để tránh lộ raw accessor):

```java
import java.util.Arrays;
import java.util.Objects;

final class AttachmentSnapshot {
    private final byte[] bytes;

    AttachmentSnapshot(byte[] source) {
        bytes = Objects.requireNonNull(
            source, "source").clone();
    }

    public byte[] copyBytes() {
        return bytes.clone();
    }

    public int size() {
        return bytes.length;
    }
}
```

`AttachmentSnapshot` không cung cấp phương thức trả raw `bytes`; caller chỉ nhận một bản sao. Mô hình này có chi phí copy bộ nhớ, nên với attachment lớn cần cân nhắc immutable blob storage, content-addressing hoặc ownership hand-off có hợp đồng rõ. **Đừng dùng `byte[]` mutable làm value trong `Map.copyOf` rồi gọi nó là snapshot bất biến.**

### 8.3. Date, collection nested và reference đến service

Một số loại đối tượng cần lưu ý:

| Field con | Có bất biến theo giá trị không? | Cách xử lý |
| --- | --- | --- |
| `String`, `Instant`, `BigInteger` | Có, theo API thường dùng | Có thể share giữa snapshots. |
| `List<ImmutableStep>` | Có nếu tạo immutable list và Step bất biến | `List.copyOf` khi nhận, không expose mutable alias. |
| `Map<String,String>` | Có nếu immutable map, String immutable | Validate rồi `Map.copyOf`. |
| `List<List<MutableThing>>` | Không tự động | Defensive copy theo từng tầng hoặc chuyển leaf thành immutable type. |
| `byte[]` hoặc `Date` mutable | Không | Copy khi nhận/trả hoặc đổi kiểu value. |
| Object giữ connection/cache/service | Không phải domain snapshot thuần | Giữ ở tầng service/infrastructure, không nhét vào state value. |

## 9. Publish snapshot: tính bất biến và tính nguyên tử là hai việc khác nhau

Một thao tác `setStepDone` **chưa tự làm cho ứng dụng nhiều luồng an toàn**. Nó chỉ biến đổi theo giá trị. Nếu reader/writer dùng nhiều reference riêng cho project, task và version, reader vẫn có nguy cơ thấy trạng thái không nhất quán.

### 9.1. Anti-pattern: publish từng field

```text
Writer:
    currentProjects = newProjects;
    currentVersion  = oldVersion + 1;

Reader xen giữa hai phép gán:
    thấy projects của v1
    thấy version của v0
```

Khi nhiều field có quan hệ invariant, một số assignment không tự trở thành **một transaction**. Giải pháp minh họa là đặt toàn bộ `version + projects` vào **cùng `Workspace` bất biến**, rồi công bố **một reference**.

### 9.2. Vì sao `AtomicReference<Workspace>` giúp?

`Store` giữ một `AtomicReference` trỏ tới root của cây dữ liệu bất biến. Reader:

```java
SnapshotLab.Workspace held = store.read();
// Dùng duy nhất held cho toàn bộ một lượt tính/toàn bộ báo cáo.
```

Writer xây `next` bên ngoài vùng quan sát rồi gọi `compareAndSet(before, next)`. Nếu CAS thành công, reader lấy reference sau đó có thể thấy `next`; reader đã giữ `before` vẫn tiếp tục thấy version cũ. Java AtomicReference có ngữ nghĩa bộ nhớ phù hợp để **publish đúng object đã xây**, miễn là các object bên trong thật sự không bị sửa sau publish.

**Cẩn trọng:** nếu một reader gọi `store.read()` nhiều lần trong cùng báo cáo, nó có thể thấy hai phiên bản khác nhau giữa các lần gọi. Để có **consistency theo snapshot**, reader phải giữ **một** `Workspace held` xuyên suốt phép đọc.

### 9.3. Hai writer và optimistic concurrency

Giả sử cùng nhìn thấy `v7`:

```text
Writer A: toggle S-1, build v8A
Writer B: putLabel priority=high, build v8B

CAS(A, expected=v7): success → current=v8A
CAS(B, expected=v7): fail    → current vẫn v8A
```

Nếu B tự động lặp lại với snapshot mới, B phải **đọc và quyết định lại** trên v8A. Không nên âm thầm giả định mọi operation được phép retry:

- Một hàm thay đổi thuần, xác định và không có side effect có thể **rebase/retry** nếu hợp đồng cho phép.
- Một lệnh có điều kiện dựa trên phiên bản cũ phải trả **conflict** cho caller, không tự áp lên dữ liệu mới.
- Một lệnh phát event, trừ tiền hay gửi email tuyệt đối không nên bị gọi lại tự do trong CAS retry lambda.

Trong `Store` của lab, `setStepDoneIfVersion` thực hiện **một lần thử**: trả `false` nếu version không khớp hoặc CAS thất bại. Caller có thể trả HTTP 409, báo conflict trong UI, hoặc đọc lại và phát một command mới theo chính sách ứng dụng.

### 9.4. Snapshot bộ nhớ không phải transaction của database

`AtomicReference` giải quyết **công bố root trong cùng JVM**. Nó **không tự**:

- Ghi thay đổi bền vững lên đĩa.
- Đồng bộ nhiều JVM/server.
- Bảo đảm dữ liệu trong database và cache cùng một transaction.
- Gộp hai cập nhật cạnh tranh.
- Cấp ID duy nhất trên nhiều node.
- Duy trì event exactly-once.

Nếu mở rộng lên distributed state, cần transaction/version ở persistence layer, optimistic locking thực tế, event ordering/idempotency hoặc giao thức consensus phù hợp. Không lấy ví dụ CAS này làm cam kết nhất quán xuyên mạng.

### 9.5. Kiểm thử đa luồng có điều phối

Để thử một `Store` có hai writer, có thể dùng `CountDownLatch`:

1. Cả A và B lấy cùng snapshot/expected version.
2. Cho hai writer đến rào chắn (latch/barrier), rồi cùng gọi update.
3. Kiểm tra **đúng một** CAS thành công khi cả hai thay đổi cùng version và mỗi writer chỉ thử một lần.
4. Kiểm tra snapshot hiện tại tương ứng **một thay đổi hoàn chỉnh**, không lai hai trạng thái.
5. Kiểm tra snapshot `held` trước đó không đổi.

Test đa luồng có timeout và phải kết thúc các thread; một lần test pass không chứng minh mọi lịch xen kẽ đều đúng. Lập luận về memory visibility dựa trên Java Memory Model và API đồng bộ, còn stress tests giúp phát hiện lỗi triển khai cụ thể.

## 10. Chi phí bộ nhớ và hiệu năng của copy-on-write

Immutable snapshot làm reasoning và rollback cục bộ dễ hơn, nhưng không miễn phí. Với:

- `P` project trong Workspace.
- `T` task trong project bị thay.
- `S` step trong task bị thay.
- `L` label của task.

Một cập nhật trong implementation minh họa có thể phải duyệt/copy các entry và phần tử tương ứng:

\[
T_{\mathrm{update}} \approx O(P+T+S+L)
\]

Đây là **ước lượng trên biểu diễn cụ thể của ví dụ**, không phải công thức chung cho mọi immutable data structure. Khi `putLabel` thay đổi, code cũng có thể copy `steps` qua constructor; khi cập nhật `done`, copy labels có thể xảy ra tùy cách `Map.copyOf` xử lý map nguồn. Không hứa hẹn mức chia sẻ nội bộ của từng collection do JVM quyết định.

### 10.1. Ma trận hình dạng dữ liệu

| Kịch bản | Dự kiến có thể đắt ở đâu? | Việc cần đo |
| --- | --- | --- |
| Một project có 1 triệu task | Copy Map tasks mỗi update | Thời gian/allocations khi thay một task. |
| 100.000 project, mỗi project vài task | Copy Map projects | Update một project phải copy nhiều root entries. |
| Một task có 100.000 checklist steps | Clone List steps khi toggle | CPU/memory và GC. |
| Một task có nhiều labels | Copy Map labels mỗi lần thay | Allocation và latency. |
| Nhiều reader giữ snapshots cũ lâu | GC chưa giải phóng cây dữ liệu cũ | Retained heap và áp lực memory. |
| 100 write/s với cùng Workspace | CAS conflicts/retry | Conflict rate, tail latency, throughput. |
| Nhiều lượt đọc, ít update | Copy-on-write có thể hợp lý | Read latency, memory, update budget. |

### 10.2. Structural sharing không đồng nghĩa “không cấp phát”

Trong `replaceTask`, code cấp phát:

- Một `ArrayList`/`HashMap` tạm khi sửa leaf hoặc labels.
- Một `Task` mới, `Project` mới, `Workspace` mới.
- Các Map đã copy theo đường dẫn.

Những object **không đổi** như Task T-2 và Project OPS có thể dùng chung tham chiếu giữa `v0` và `v1`. Tuy nhiên, các container map ở cấp cha vẫn được tạo lại. Nếu giữ nhiều root snapshot, GC phải giữ những object đang còn được root cũ tham chiếu.

Đây là lý do cần quy định **snapshot retention**: reader được giữ root tối đa bao lâu, audit history lưu bao nhiêu phiên bản và khi nào bỏ reference cũ. Bất biến giúp an toàn để share; không tự động giải quyết vòng đời bộ nhớ.

### 10.3. Khi nào dùng persistent collection thật?

Khi map có hàng triệu entry và update nhỏ diễn ra liên tục, có thể nghiên cứu persistent map/tree hoặc các thư viện immutable collection chuyên dụng với structural sharing sâu hơn. Nhưng phải đo:

- Chi phí lookup so với `HashMap`.
- Chi phí update/allocations.
- Bộ nhớ retained qua nhiều snapshot.
- Khả năng serializing/GC.
- Hợp đồng null, ordering và equality.
- Tính tương thích với Java/JVM và workload thực.

Đừng đổi cấu trúc chỉ vì chữ “persistent” nghe hấp dẫn. Một batch mutable builder thuộc quyền sở hữu của **một writer**, rồi đóng băng một lần ở ranh giới publish, có thể nhanh và dễ hiểu hơn cho workload cập nhật hàng loạt.

### 10.4. Batch updates: đóng gói nhiều thay đổi vào một snapshot

Nếu có 100 thao tác chỉnh checklist liên tiếp, cách ngây thơ:

```text
v0 → v1 → v2 → ... → v100
100 lần copy root Map projects/tasks.
```

Một cách khác là áp dụng nhiều lệnh trên **bản nháp mutable chỉ thuộc một writer**, validate toàn bộ, rồi tạo snapshot bất biến và publish **một lần**. Cần lưu ý:

- Không cho reader thấy bản nháp mutable.
- Xác định chính sách thất bại: toàn bộ batch rollback hay cho phép partial progress?
- Tính version tăng một lần mỗi batch hay mỗi command?
- Nếu command có thứ tự nghiệp vụ, không đảo thứ tự tùy tiện.
- Tạo test so với mô hình tham chiếu theo đúng chính sách commit.

Ví dụ hiện tại tăng version mỗi thay đổi có ý nghĩa vì mỗi lời gọi tạo một snapshot. Khi đổi sang batch commit, hợp đồng version phải được cập nhật và kiểm thử lại, không mặc nhiên giữ y như cũ.

## 11. Kết nối với bố trí bộ nhớ, SoA, ECS và SIMD

Lab này chọn cây record/Map/List vì cần biểu diễn **trạng thái ứng dụng và lịch sử phiên bản**. Nó không cố chứng minh kiểu dữ liệu này là nhanh nhất cho mọi phép tính.

Trong Data-Oriented Programming, có thể tách hai lớp:

1. **Ảnh chụp domain bất biến:** chứa ID, cấu trúc và quy tắc công bố, thuận lợi cho đọc/đối chiếu.
2. **Buffer tính toán thuộc quyền sở hữu rõ ràng:** chứa mảng primitive, vector hoặc batch để xử lý nhiều phần tử với locality tốt.

```mermaid
flowchart LR
    A["Workspace v17 immutable"] --> B["Validate & select tasks"]
    B --> C["Pack: taskIds[], doneFlags[]"]
    C --> D["Batch compute / SIMD nếu phù hợp"]
    D --> E["Domain commands / changes"]
    E --> F["Copy-on-write -> Workspace v18"]
    F --> G["CAS publish root"]
```

Nếu cập nhật batch cần đồng bộ `taskIds[]` và `doneFlags[]`, mọi phép sort/compact phải dùng chung permutation. **Không** vì dữ liệu dạng cột mà bỏ identity hoặc gán step cho nhầm task. Với ECS, entity handle/generation còn phải ngăn việc tái sử dụng slot làm reference cũ trỏ nhầm entity mới.

Chi phí `pack/compute/unpack` chỉ có lợi nếu kernel mới tiết kiệm đủ hoặc batch được reuse. Kết hợp immutable domain snapshot với buffer tạm mutable được sở hữu riêng có thể là một lựa chọn cân bằng: dễ suy luận ở ranh giới, hiệu quả bên trong đường nóng.

## 12. Lộ trình thực hiện lab theo các mốc nghiệm thu

Thực hiện các mốc theo thứ tự, **chỉ chuyển mốc khi test của mốc trước đã đạt**. Các giá trị dưới đây là dữ liệu mẫu, không lấy từ hệ thống sản xuất.

### Mốc A — Mô hình bất biến và snapshot đầu tiên

Tạo một Workspace `v0` với:

```text
version = 0

CORE:
  T-1 "Prepare"
    S-1: false
    S-2: false
    priority: low
  T-2 "Review"
    S-9: true

OPS:
  (chưa có task)
```

**Đầu việc:** dùng record constructor để validate ID, danh sách step và keys của Map. Tạo snapshot từ `HashMap`/`ArrayList` builder, rồi sửa/clear các builder. Kiểm tra Workspace vẫn chứa cùng các bản ghi.

**Tiêu chí đạt:** mọi field và quan hệ ID → object vẫn đúng; sửa collection trả về từ accessor bị từ chối; giá trị lồng nhau không biến đổi sau khi builder bị sửa.

### Mốc B — Ba thay đổi liên tiếp

Thực hiện:

```text
v1 = setStepDone(v0, 0, "CORE", "T-1", "S-1", true)
v2 = appendStep(v1, 1, "CORE", "T-1", ("S-3", false))
v3 = putLabel(v2, 2, "CORE", "T-1", "priority", "high")
v4 = removeStep(v3, 3, "CORE", "T-1", "S-2")
```

**Kết quả kỳ vọng ở `v4`:**

```text
version = 4
CORE / T-1:
  steps = [("S-1", true), ("S-3", false)]
  labels = {"priority":"high"}
CORE / T-2: không đổi
OPS: không đổi
```

**Điều đặc biệt cần kiểm:** `v0` vẫn có `S-1=false`, `S-2=false` và `priority=low`. Mọi reader đang giữ `v0` tiếp tục đọc được các giá trị đó. Cũng phải kiểm `T-2` và `OPS` giữ nguyên object bất biến, còn `CORE` và `T-1` có object mới.

### Mốc C — Lỗi và idempotency

Thử:

```text
setStepDone(v4, 4, "CORE", "T-1", "S-1", true)
putLabel(v4, 4, "CORE", "T-1", "priority", "high")
appendStep(v4, 4, "CORE", "T-1", ("S-1", false))
removeStep(v4, 4, "CORE", "T-1", "missing")
setStepDone(v4, 3, "CORE", "T-1", "S-1", false)
```

Hai lệnh đầu là no-op, trả **cùng reference `v4`**. Ba lệnh sau phải từ chối theo kiểu lỗi được quy định, không sửa `v4`. Với yêu cầu thao tác có thể lặp lại (*idempotent*), cần phân biệt no-op thành công với lỗi “không tồn tại”: lab chủ ý cho `removeStep(missing)` ném exception. Một API thực tế có thể chọn chính sách khác, nhưng phải thống nhất.

### Mốc D — Store công bố và xử lý conflict

Tạo `Store(v0)`, cho hai thao tác dùng cùng expected version 0. Lệnh đầu publish thành công; lệnh thứ hai bị từ chối do version cũ. Kiểm tra:

- `Store.read()` trả đúng một root có version 1.
- Các trường của root mới khớp nhau và không có cập nhật dở dang.
- Snapshot `v0` do reader giữ vẫn nguyên vẹn.
- Caller có khả năng báo conflict và đọc lại, không lặng lẽ ghi đè.

**Tiêu chí đạt:** có test xác định cho stale version; với test hai thread bổ sung, dùng barrier/latch thay vì chèn `Thread.sleep` và cầu may.

## 13. Thử nghiệm mở rộng cho học viên

### 13.1. Thêm API `renameTask`

Thiết kế:

```text
renameTask(old, expectedVersion, projectId, taskId, newTitle)
  -> Workspace
```

Yêu cầu:

- `newTitle` không rỗng.
- ID task không thay đổi.
- Giữ nguyên steps/labels.
- Nếu title mới bằng title cũ, trả lại snapshot cũ.
- Nếu có thay đổi, tăng version đúng một.
- Không thay các task/project không liên quan.

**Gợi ý:** tạo Task mới với title mới, sau đó dùng helper `replaceTask`, không sửa record cũ. Test input title rỗng không làm thay state.

### 13.2. Viết `removeLabel` với hợp đồng rõ

Bạn cần quyết định:

1. Label không tồn tại thì trả no-op hay ném lỗi?
2. Loại bỏ một label có làm tăng version không?
3. Nếu caller yêu cầu xóa label nhưng không có quyền, lỗi xuất hiện ở validation/auth layer nào?
4. Metadata Map cần giới hạn số lượng hay kích thước key/value không?

Đừng chỉ viết `labels.remove(key)` trên Map của snapshot; phải dựng một map mới. Viết test để chứng minh không mất các label khác và không sửa task cũ.

### 13.3. Gộp thay đổi thành một commit

Thiết kế `applyBatch(Workspace base, long expectedVersion, List<Command>)` với hai lệnh:

```text
SetDone("CORE", "T-1", "S-1", true)
PutLabel("CORE", "T-1", "priority", "high")
```

Đề xuất chính sách **all-or-nothing**: nếu command thứ hai lỗi, cả batch không được publish. Dùng một bản nháp thuộc quyền sở hữu của writer, validate tất cả, rồi tạo **một Workspace mới** và một CAS. Viết rõ version tăng theo **batch commit**, không phải theo từng command.

**Thử đối kháng:** command đầu hợp lệ, command thứ hai label rỗng. Snapshot ban đầu và store không được có ảnh hưởng từ command đầu. Không cho phép caller quan sát bản nháp mutable trước commit.

### 13.4. Dùng ID và phiên bản để tạo history đọc-only

Thử giữ:

```java
List<SnapshotLab.Workspace> history = List.of(v0, v1, v2, v3, v4);
```

Mỗi snapshot phải cho đúng trạng thái tại version của nó. Tính tổng số step đã hoàn thành trong `CORE` theo từng phiên bản. Sau đó trả lời:

- Khi giữ 10.000 snapshot, object nào được share và object nào bị giữ trong heap?
- Khi chỉ giữ 10 snapshot gần nhất, những root cũ nào có thể GC nếu không còn reader giữ?
- Có cần lưu lịch sử bền vững hay chỉ một cửa sổ rollback trong bộ nhớ?
- Nếu cần replay sau restart, bạn sẽ lưu **command log** hay **snapshot**, và xử lý schema version ra sao?

Không lấy `List<Workspace>` trong RAM làm cơ chế audit durable: khi JVM restart thì lịch sử mất.

### 13.5. Thử đưa buffer SoA vào đường xử lý

Một dashboard cần đếm số checklist đã hoàn thành trên 100.000 task. Có thể so:

- Truy cập cây `Workspace` và duyệt từng `Task.steps()`.
- Dựng batch `taskId[]`, `stepId[]`, `doneFlag[]`; duyệt `boolean[]` theo từng block.

Giữ cùng logical records và cùng số step. Đo riêng **pack**, **compute-only** và **pack + compute**; đồng thời kiểm tra tương đương theo step ID, không chỉ tổng count. Nếu chuyển từ Map/List sang SoA mỗi lần gọi mà chỉ duyệt một lần, packing có thể đắt hơn phần kernel tiết kiệm.

## 14. Các lỗi phổ biến khi làm lab

| Lỗi | Triệu chứng | Cách phát hiện / sửa |
| --- | --- | --- |
| `record` chứa `ArrayList` nguồn nhưng không copy | Caller thêm step và snapshot đổi | Defensive copy trong constructor; test alias. |
| Chỉ dùng `Collections.unmodifiableMap` bên ngoài | Map nguồn hoặc value nested vẫn sửa được | Snapshot riêng và immutable children. |
| Copy Map cấp Workspace nhưng mutate Task cũ | Hai snapshot cùng thấy task đổi | Thay Task bằng record mới và copy path. |
| Tưởng `final` làm object bất biến | List/Map bên trong vẫn sửa được | Tách final reference và immutable graph. |
| Rebuild Workspace rồi bỏ quên sibling | Project OPS hoặc Task T-2 biến mất | Goldens và structural-sharing assertions. |
| Dùng index của checklist làm identity | Sau remove/insert cập nhật nhầm step | Dùng `stepId`; chỉ index nội bộ để tra trong snapshot hiện tại. |
| Không kiểm tra duplicate step ID | Update theo ID mơ hồ | Validate uniqueness khi tạo Task và khi append. |
| Nâng version trước khi validate | Command lỗi vẫn làm tiến version | Hàm biến đổi thuần; commit sau validate. |
| Một no-op vẫn tạo version mới ngoài hợp đồng | Conflict không cần thiết | Test `assertSame` và version invariant. |
| Dùng `version + 1` không check overflow | Version có thể wrap âm | `Math.addExact`. |
| Reader gọi `store.read()` cho từng field | Một báo cáo trộn v0 và v1 | Giữ một root snapshot cho toàn lượt đọc. |
| Writer publish từng map/field riêng | Reader thấy trạng thái nửa cũ nửa mới | Publish một immutable root reference. |
| CAS thất bại nhưng coi như thành công | Lost update | Return conflict, lấy snapshot mới và quyết định lại. |
| Tự động retry lambda có side effect | Gửi event/trừ tiền nhiều lần | Pure change proposal + commit side effect riêng. |
| Giữ toàn bộ lịch sử vô hạn | Retained heap/GC tăng mạnh | Retention và quản lý vòng đời snapshots. |
| Gọi mọi immutable update là `O(1)` | Sao chép map lớn vẫn tốn `O(P+T)` | Benchmark theo hình dạng dữ liệu. |
| Xem Map là vật cản của DOP | Bỏ index theo ID hữu ích | Map cho lookup, record cho domain, batch cho kernel. |
| Tối ưu SoA nhưng quên ánh xạ identity | `doneFlag` gắn sai step | Test tuple `(taskId,stepId,done)` sau reorder. |

## 15. Checklist kiểm tra trước khi nghiệm thu

```text
Mô hình Workspace/Project/Task/Step có schema và identity rõ?
ID không rỗng; Map key luôn khớp ID con?
Step ID duy nhất trong task, có giữ thứ tự checklist?
Null/empty/value invalid được xác định chính xác?
Mỗi constructor có defensive copy collection đầu vào?
Leaf có mutable array/list/date cần bảo vệ không?
Snapshot sau tạo không expose mutable references?
Chỉnh builder sau tạo không làm đổi snapshot?
setStepDone/appendStep/removeStep/putLabel có return new state?
Không có writer sửa trực tiếp bất kỳ object trong old snapshot?
Có kiểm tra expectedVersion và xử lý stale conflict?
No-op có giữ cùng reference và version theo hợp đồng?
Command lỗi có giữ nguyên state, version và siblings?
Version tăng bằng Math.addExact, không wrap?
Chỉ clone đường dẫn bị thay và reuse immutable branches?
Tất cả Map khác ID được validate/không mất entry?
Reader giữ một root trong suốt lượt đọc?
AtomicReference/CAS chỉ publish snapshot hoàn chỉnh?
Có test stale writer và reader giữ v0?
Có JUnit golden examples, lỗi input và random trace có seed?
Có bằng chứng compilation/test execution từ môi trường dự án?
Có kiểm tra retained heap và chi phí copy khi số entry tăng?
Có chính sách retention, cleanup, ownership và rollback?
Nếu pack sang SoA, có tính setup và giữ identity/validity?
```

## 16. Câu hỏi tự đánh giá và tiêu chí hoàn thành

Trước khi xem đáp án, hãy tự trả lời:

1. **Vì sao `Map.copyOf(workspaceProjects)` không đủ nếu `Project` chứa `ArrayList<Task>` mutable?** Đưa một ví dụ sửa nguồn sau khi tạo snapshot.
2. **Sự khác nhau giữa immutable snapshot và atomic publication là gì?** Nêu một race xảy ra nếu publish hai field riêng lẻ.
3. **Cập nhật step S-1 cần tạo lại những object nào?** Chỉ ra nhánh nào có thể structural share.
4. **Nếu Map có một triệu task, tại sao copy-on-write ở lab chưa chắc rẻ?** Nêu hình dạng dữ liệu và phép đo cần thực hiện.
5. **Khi một CAS thất bại, tại sao không tự động gửi lại payment/email trong callback?** Liên hệ side effect và retry.
6. **Nếu Step chứa `byte[]`, phải sửa constructor và accessor thế nào?** Phân tích copy-on-read/copy-on-write và ownership.
7. **Nếu hai writer cập nhật hai task khác nhau cùng version, có bắt buộc một writer thất bại không?** Với CAS một root và mỗi writer chỉ thử một lần: có; nếu muốn gộp, phải xác định lại chiến lược retry/merge.
8. **Nếu `putLabel` đặt lại đúng giá trị cũ, version có tăng không?** Trả lời theo hợp đồng lab và so với lựa chọn event counter khác.
9. **Nếu reader giữ `v5` và writer publish `v6`, reader có bị buộc đọc v6 không?** Không: reader đã giữ root v5 và cần hoàn thành trên snapshot đó.
10. **Khi nào chuyển phần xử lý checklist sang mảng/SoA sẽ đáng giá?** Nêu tính đúng, kích thước batch, số lượt xử lý, chi phí packing và phép đo thực tế.

### 16.1. Rubric nghiệm thu

| Tiêu chí | Bằng chứng tối thiểu | Trạng thái mong đợi |
| --- | --- | --- |
| Hợp đồng dữ liệu | Bảng type/ID/version/null và biểu đồ cây | Các invariant được giải thích rõ. |
| Immutable construction | Test sửa builders và chặn mutation qua accessor | Snapshot đầu tiên không đổi. |
| Path copying | Test old/new và sibling references | Chỉ đường dẫn liên quan được tạo lại. |
| Semantic updates | Golden expected sau 4 thay đổi | Steps, labels, version đúng. |
| Validation/error | Các ca stale, duplicate, missing, invalid label | Input lỗi không thay đổi old snapshot. |
| No-op/overflow | Test equality/reference và `Long.MAX_VALUE` | Hợp đồng version đúng. |
| Publication | Store CAS và stale writer test | Không có lost update ngầm. |
| Property/random | Seed, trace, oracle danh sách độc lập | So từng bước, tái hiện khi fail. |
| Hiệu năng | Bảng kích thước Map/List, alloc/latency nếu đã chạy | Nêu chính xác chi phí và giới hạn. |
| Thiết kế mở rộng | Batch/SoA/ECS/retention có điều kiện | Không đánh đổi correctness để lấy tốc độ. |

**Lưu ý về thực thi:** Mã và test trong tài liệu là ví dụ để học viên đặt vào một project Java 17 và chạy. Việc soạn bài Markdown không đồng nghĩa mã đã được biên dịch hoặc JUnit đã chạy; cần ghi kết quả thực tế từ công cụ build của project nếu muốn đánh dấu những tiêu chí đó là đã kiểm chứng.

**Kết luận:** Thiết kế **ảnh chụp bất biến** không phải chỉ thêm `final` hoặc bọc `Map.copyOf` ở lớp ngoài. Ta phải xác định hợp đồng cho mọi tầng của dữ liệu lồng nhau, bảo vệ collection/leaf khỏi mutable aliasing, rồi cập nhật bằng cách tạo **các giá trị mới dọc đường dẫn** và chia sẻ những nhánh đã bất biến. Hàm biến đổi thuần giải quyết tính đúng của từng snapshot; `AtomicReference`/CAS hỗ trợ công bố một root nguyên vẹn và phát hiện xung đột writer trong cùng JVM. Sau khi có golden tests, oracle, kiểm thử lỗi và quản lý phiên bản, mới đo chi phí copy, retention, batch/SoA hay SIMD để chọn đánh đổi phù hợp với workload thực.
