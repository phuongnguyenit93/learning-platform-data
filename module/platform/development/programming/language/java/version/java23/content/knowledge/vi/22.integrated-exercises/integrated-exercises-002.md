# Tạo chương trình nhỏ rồi chuyển thành lớp, package rõ ràng

Bài thực hành này bắt đầu bằng một chương trình quản lý công việc (Task Tracker) trong một file Java. Sau khi chạy được, ta tách chương trình thành các lớp và package có trách nhiệm rõ ràng: model miền nghiệp vụ, service xử lý use case, interface lưu trữ, implementation lưu trữ và điểm vào CLI.

Mục tiêu không phải tạo thật nhiều file. Mục tiêu là biết **khi nào một kiểu dữ liệu cần trở thành lớp riêng, package nào sở hữu trách nhiệm nào, thành phần nào được phép gọi thành phần nào và constructor phải bảo vệ invariant ra sao**.

Ví dụ dùng cú pháp Java ổn định từ Java 17: record, compact constructor, List.copyOf, Objects.requireNonNull và String.strip. Không dùng preview feature, incubator API hoặc thư viện ngoài. Có thể dùng JDK 17 trở lên; các lệnh javac --release 17 bên dưới cũng chạy được trên JDK 27.

## 1. Chuẩn bị môi trường

Kiểm tra JDK và compiler:

```bash
java --version
javac --version
```

Compiler phải hỗ trợ --release 17. Nếu máy đang dùng JDK 17, 21, 25 hoặc 27 thì đều có thể làm bài này. Mức --release 17 giữ source syntax, Java SE API và class-file target ở Java 17; nó không đổi JDK đang chạy compiler.

Tạo một thư mục làm việc riêng:

```text
task-tracker/
```

Trên Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force task-tracker
Set-Location task-tracker
```

Trên Linux/macOS:

```bash
mkdir -p task-tracker
cd task-tracker
```

## 2. Bước đầu: viết chương trình trong một file

Tạo file TaskApp.java ở thư mục gốc:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class TaskApp {

    private record Task(long id, String title, boolean completed) {
        Task {
            if (id <= 0) {
                throw new IllegalArgumentException("id must be positive");
            }

            title = Objects.requireNonNull(title, "title").strip();
            if (title.isEmpty()) {
                throw new IllegalArgumentException("title must not be blank");
            }
        }

        Task complete() {
            return completed ? this : new Task(id, title, true);
        }
    }

    public static void main(String[] args) {
        List<Task> tasks = new ArrayList<>();

        tasks.add(new Task(1, "Read Java 27 release notes", false));
        tasks.add(new Task(2, "Split application into packages", false));

        Task first = tasks.get(0);
        tasks.set(0, first.complete());

        for (Task task : tasks) {
            String marker = task.completed() ? "[x]" : "[ ]";
            System.out.printf("%s #%d %s%n",
                marker, task.id(), task.title());
        }
    }
}
```

Biên dịch và chạy:

```bash
javac --release 17 TaskApp.java
java TaskApp
```

Kết quả mong đợi:

```text
[x] #1 Read Java 27 release notes
[ ] #2 Split application into packages
```

Có thể chạy trực tiếp source file trên JDK 17 trở lên mà không tạo class file tường minh:

```bash
java TaskApp.java
```

Source-file mode là một cách chạy tiện lợi cho chương trình nhỏ. Trong phần refactor, ta vẫn dùng javac -d để nhìn rõ output và package structure.

### Nhận xét bản một file

Bản đầu có ưu điểm là ít cấu hình, dễ chạy và đủ cho một ví dụ nhỏ. Khi chức năng phát triển, một file sẽ nhanh chóng gom nhiều trách nhiệm:

- Task biểu diễn dữ liệu và quy tắc của một công việc.
- ArrayList đang đóng vai trò lưu trữ.
- main vừa tạo dữ liệu, vừa điều phối nghiệp vụ, vừa in kết quả.
- Không có ranh giới rõ giữa logic nghiệp vụ và cách lưu dữ liệu.

Nếu sau này thay danh sách trong bộ nhớ bằng database hoặc file, code nghiệp vụ sẽ phải biết thêm chi tiết lưu trữ. Khi muốn kiểm thử service độc lập, ta cũng khó thay thế phần lưu trữ.

## 3. Xác định trách nhiệm trước khi tạo package

Tách chương trình theo lý do thay đổi, không tách theo số lượng dòng:

| Thành phần | Trách nhiệm | Có nên được dùng từ package khác? |
| --- | --- | --- |
| domain.Task | Dữ liệu công việc và invariant của nó | Có; đây là kiểu miền nghiệp vụ được các tầng sử dụng. |
| application.TaskRepository | Hợp đồng lưu và tìm công việc | Có; application cần hợp đồng, không cần biết implementation. |
| application.TaskService | Use case thêm, hoàn tất và liệt kê công việc | Có; đây là API mà CLI gọi. |
| infrastructure.InMemoryTaskRepository | Lưu dữ liệu trong bộ nhớ | Không; implementation là chi tiết nội bộ của package. |
| infrastructure.TaskRepositories | Factory tạo repository mặc định | Có; đây là điểm công khai để composition root lấy implementation. |
| cli.Main | Khởi tạo dependency và giao tiếp qua console | Có; đây là entry point của ứng dụng. |

Ta sẽ dùng bốn package:

- com.example.tasks.domain: model và quy tắc nghiệp vụ.
- com.example.tasks.application: use case và repository interface.
- com.example.tasks.infrastructure: implementation kỹ thuật.
- com.example.tasks.cli: điểm vào chương trình.

Đây là cách chia nhỏ vừa đủ cho bài tập. Một ứng dụng rất nhỏ có thể chưa cần đủ bốn package; chỉ tạo ranh giới khi có trách nhiệm hoặc lý do thay đổi khác nhau.

## 4. Cấu trúc thư mục sau refactor

Tạo cấu trúc sau:

```text
task-tracker/
└── src/
    └── com/
        └── example/
            └── tasks/
                ├── domain/
                │   └── Task.java
                ├── application/
                │   ├── TaskRepository.java
                │   └── TaskService.java
                ├── infrastructure/
                │   ├── InMemoryTaskRepository.java
                │   └── TaskRepositories.java
                └── cli/
                    └── Main.java
```

Tên package viết thường và phản ánh namespace của ứng dụng. Đường dẫn thư mục khớp với dòng package ở đầu file. Mỗi top-level public class/interface/record nằm trong file cùng tên; một file có thể có thêm top-level type package-private nếu thật sự cần, nhưng bài này để mỗi implementation riêng nhằm dễ quan sát.

## 5. Tạo domain model và bảo vệ invariant

File src/com/example/tasks/domain/Task.java:

```java
package com.example.tasks.domain;

import java.util.Objects;

public record Task(long id, String title, boolean completed) {

    public Task {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        title = Objects.requireNonNull(title, "title").strip();
        if (title.isEmpty()) {
            throw new IllegalArgumentException("title must not be blank");
        }
    }

    public Task complete() {
        return completed ? this : new Task(id, title, true);
    }
}
```

Task là public vì application service và CLI cần sử dụng kiểu này. Các component của record là private final field và accessor công khai được compiler tạo ra. Compact canonical constructor là nơi xác thực và chuẩn hóa dữ liệu trước khi record được khởi tạo.

Invariant của Task:

1. id phải lớn hơn 0.
2. title không được null.
3. title sau khi strip() không được rỗng.
4. complete() trả về một Task mới đã hoàn tất; object cũ không bị thay đổi.

Nhờ constructor bảo vệ invariant, mọi Task hợp lệ đều có thể được dùng mà không phải lặp lại kiểm tra title ở từng nơi. Không cung cấp setter để caller không thể tạo trạng thái không hợp lệ sau khi khởi tạo.

record phù hợp với data carrier có trạng thái được xác định ngay khi tạo. Nếu model sau này có vòng đời phức tạp, identity, kế thừa hoặc state transition nhiều hơn, có thể chuyển thành final class với field private final và constructor tương ứng.

## 6. Tạo repository interface ở application layer

File src/com/example/tasks/application/TaskRepository.java:

```java
package com.example.tasks.application;

import com.example.tasks.domain.Task;
import java.util.List;
import java.util.Optional;

public interface TaskRepository {
    void save(Task task);

    Optional<Task> findById(long id);

    List<Task> findAll();
}
```

TaskRepository là public vì application layer cần khai báo dependency với một hợp đồng mà infrastructure có thể implement. Interface không để lộ Map, TreeMap, SQL, JDBC hoặc tên database cụ thể.

Hợp đồng của findById dùng Optional để thể hiện trường hợp không tìm thấy. findAll trả về một danh sách snapshot; implementation không nên đưa collection nội bộ có thể bị caller sửa trực tiếp ra ngoài.

## 7. Tạo application service

File src/com/example/tasks/application/TaskService.java:

```java
package com.example.tasks.application;

import com.example.tasks.domain.Task;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicLong;

public final class TaskService {

    private final TaskRepository repository;
    private final AtomicLong nextId = new AtomicLong(1);

    public TaskService(TaskRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Task addTask(String title) {
        Task task = new Task(nextId.getAndIncrement(), title, false);
        repository.save(task);
        return task;
    }

    public Task completeTask(long id) {
        Task current = repository.findById(id)
            .orElseThrow(() -> new NoSuchElementException("Task not found: " + id));

        Task completed = current.complete();
        repository.save(completed);
        return completed;
    }

    public List<Task> listTasks() {
        return List.copyOf(repository.findAll());
    }
}
```

TaskService là public vì CLI gọi các use case qua service. Constructor nhận TaskRepository, không nhận InMemoryTaskRepository; do đó service không phụ thuộc vào cách lưu trữ cụ thể.

Constructor kiểm tra repository không null. Đây là invariant của service: một service được tạo thành công luôn có repository hợp lệ.

AtomicLong chỉ tạo ID tăng dần trong một instance service của bài tập. Nó không phải cơ chế ID phân tán và cũng không tự đồng bộ việc lưu trữ. Trong hệ thống production, ID thường đến từ database sequence, UUID hoặc một dịch vụ cấp ID phù hợp.

List.copyOf tạo snapshot không thể sửa qua reference được trả về. Caller có thể duyệt danh sách nhưng không thể thêm/xóa phần tử trong snapshot để làm thay đổi repository.

## 8. Tạo implementation package-private

File src/com/example/tasks/infrastructure/InMemoryTaskRepository.java:

```java
package com.example.tasks.infrastructure;

import com.example.tasks.application.TaskRepository;
import com.example.tasks.domain.Task;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.TreeMap;

final class InMemoryTaskRepository implements TaskRepository {

    private final Map<Long, Task> tasks = new TreeMap<>();

    @Override
    public void save(Task task) {
        Objects.requireNonNull(task, "task");
        tasks.put(task.id(), task);
    }

    @Override
    public Optional<Task> findById(long id) {
        return Optional.ofNullable(tasks.get(id));
    }

    @Override
    public List<Task> findAll() {
        return List.copyOf(tasks.values());
    }
}
```

Điểm cần chú ý: InMemoryTaskRepository không có từ khóa public. Đây là top-level package-private class, chỉ code trong com.example.tasks.infrastructure mới có thể tham chiếu trực tiếp tên lớp này.

Package trong Java không có quan hệ cha-con theo thư mục. Package com.example.tasks.infrastructure.internal là package khác, không được truy cập package-private type của com.example.tasks.infrastructure chỉ vì tên của nó có cùng tiền tố.

Các method implement interface phải là public vì chúng triển khai method public của interface. Package-private ở đây áp dụng cho kiểu implementation, không làm giảm visibility của method cần implement.

TreeMap giữ thứ tự theo ID để output của ví dụ ổn định. Field tasks là private để không ai có thể truy cập trực tiếp collection nội bộ.

## 9. Mở factory công khai cho infrastructure

File src/com/example/tasks/infrastructure/TaskRepositories.java:

```java
package com.example.tasks.infrastructure;

import com.example.tasks.application.TaskRepository;

public final class TaskRepositories {

    private TaskRepositories() {
    }

    public static TaskRepository inMemory() {
        return new InMemoryTaskRepository();
    }
}
```

TaskRepositories là public để package CLI có thể yêu cầu một TaskRepository. Factory trả về interface, còn class implementation vẫn package-private.

Đây là ranh giới API quan trọng:

```text
com.example.tasks.cli
        |
        | gọi factory, nhận interface
        v
TaskRepositories.inMemory()
        |
        | tạo object nội bộ
        v
InMemoryTaskRepository (package-private)
        |
        | implements
        v
TaskRepository (public interface)
```

Nếu sau này thay InMemoryTaskRepository bằng JDBC hoặc file repository, có thể đổi factory mà không cần để CLI biết tên implementation. Với ứng dụng lớn, composition root có thể tự lắp dependency bằng dependency injection container; factory ở đây giữ ví dụ độc lập và dễ chạy.

## 10. Tạo CLI entry point

File src/com/example/tasks/cli/Main.java:

```java
package com.example.tasks.cli;

import com.example.tasks.application.TaskRepository;
import com.example.tasks.application.TaskService;
import com.example.tasks.domain.Task;
import com.example.tasks.infrastructure.TaskRepositories;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        TaskRepository repository = TaskRepositories.inMemory();
        TaskService service = new TaskService(repository);

        Task first = service.addTask("Read Java 27 release notes");
        service.addTask("Split application into packages");
        service.completeTask(first.id());

        for (Task task : service.listTasks()) {
            String marker = task.completed() ? "[x]" : "[ ]";
            System.out.printf("%s #%d %s%n",
                marker, task.id(), task.title());
        }
    }
}
```

Main chỉ điều phối khởi tạo và gọi service. Nó không biết repository dùng TreeMap, không tự validate title và không tự thay đổi trạng thái task.

Constructor của Main là private vì đây là utility/entry class chỉ cần static main. Không cần tạo object Main.

## 11. Biên dịch toàn bộ package bằng javac

Đứng tại thư mục task-tracker.

### Linux/macOS

Tạo argfile chứa danh sách source:

```bash
find src -name '*.java' -print > sources.txt
javac --release 17 -d out @sources.txt
```

Chạy:

```bash
java -cp out com.example.tasks.cli.Main
```

### Windows PowerShell

```powershell
$sourceFiles = Get-ChildItem -Path src -Filter *.java -Recurse |
    ForEach-Object { $_.FullName }

javac --release 17 -d out $sourceFiles
java -cp out com.example.tasks.cli.Main
```

-d out yêu cầu compiler đặt class file vào thư mục output và tự tạo cây thư mục package tương ứng. Ví dụ:

```text
out/
└── com/
    └── example/
        └── tasks/
            ├── domain/
            │   └── Task.class
            ├── application/
            │   ├── TaskRepository.class
            │   └── TaskService.class
            ├── infrastructure/
            │   ├── InMemoryTaskRepository.class
            │   └── TaskRepositories.class
            └── cli/
                └── Main.class
```

Kết quả mong đợi:

```text
[x] #1 Read Java 27 release notes
[ ] #2 Split application into packages
```

Không cần --enable-preview, --add-modules hoặc dependency bên ngoài. Tất cả source sử dụng Java SE API ổn định và cú pháp Java 17.

## 12. So sánh trước và sau refactor

| Tiêu chí | Một file | Sau refactor |
| --- | --- | --- |
| Entry point | TaskApp.main vừa điều phối vừa xử lý | cli.Main chỉ lắp dependency và gọi service. |
| Domain model | Record lồng trong TaskApp | domain.Task độc lập và có invariant. |
| Nghiệp vụ | Nằm trong main | application.TaskService. |
| Lưu trữ | ArrayList nằm trong main | TaskRepository là hợp đồng, implementation nằm trong infrastructure. |
| Thay đổi storage | Phải sửa code chính | Thay implementation/factory, service giữ nguyên hợp đồng. |
| Visibility | Hầu hết logic bị gói trong một class | Chỉ public API cần thiết được public; implementation package-private. |
| Kiểm thử | Khó thay storage hoặc gọi riêng use case | Có thể truyền fake/in-memory repository vào service. |

Package không tự động tạo ra kiến trúc tốt. Nếu mọi lớp đều public, mọi package đều gọi chéo tùy ý và domain phụ thuộc trực tiếp database, ta chỉ chuyển code từ một file thành nhiều file. Ranh giới có ý nghĩa khi dependency đi theo chiều đã thiết kế và implementation được ẩn sau API nhỏ.

## 13. Kiểm tra invariant và API boundary

Sau khi chạy chương trình, thử tạo Task không hợp lệ trong một test nhỏ hoặc JShell:

```java
import com.example.tasks.domain.Task;

new Task(0, "Invalid id", false);
new Task(1, "   ", false);
new Task(1, null, false);
```

Mỗi biểu thức phải ném IllegalArgumentException hoặc NullPointerException tương ứng. Không có object Task sai invariant được tạo thành công.

Kiểm tra package-private bằng cách thử import InMemoryTaskRepository từ com.example.tasks.cli. Compiler phải báo lỗi vì class không public và không thể truy cập từ package khác. CLI chỉ được dùng TaskRepositories.inMemory() và TaskRepository.

Kiểm tra hợp đồng service:

```java
TaskRepository repository = TaskRepositories.inMemory();
TaskService service = new TaskService(repository);

Task created = service.addTask("Check API boundary");
Task completed = service.completeTask(created.id());

if (!completed.completed()) {
    throw new AssertionError("Task should be completed");
}

if (service.listTasks().size() != 1) {
    throw new AssertionError("Expected exactly one task");
}
```

Đoạn kiểm tra này có thể đặt tạm trong Main hoặc chuyển thành unit test ở bước học tiếp theo. Khi đã kiểm tra xong, giữ entry point gọn và tách test vào test source set.

## 14. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| public class không khớp tên file | Tên file không khớp public top-level type. | Đặt Task.java cho Task, Main.java cho Main. |
| package không tồn tại | Package declaration hoặc source path sai, hoặc compile thiếu file. | Kiểm tra dòng package, cây thư mục và danh sách source truyền cho javac. |
| cannot find symbol | Thiếu import, source chưa compile hoặc gọi sai API. | Kiểm tra import và compile toàn bộ source cùng lúc. |
| class không public và không thể truy cập | Đang gọi implementation package-private từ package khác. | Dùng public interface/factory thay vì mở implementation. |
| Could not find or load main class | Chạy sai class name hoặc classpath root. | Dùng -cp out và tên đầy đủ com.example.tasks.cli.Main. |
| Task nhận title rỗng hoặc null | Constructor chưa kiểm tra invariant. | Đặt validation trong canonical constructor, không rải kiểm tra ở CLI. |
| Service phụ thuộc InMemoryTaskRepository | Application biết chi tiết infrastructure. | Constructor nhận TaskRepository interface. |
| Danh sách trả ra bị caller sửa | Repository trả collection nội bộ trực tiếp. | Trả snapshot bằng List.copyOf. |

## 15. Bài tập mở rộng

1. Thêm deleteTask(long id) vào TaskRepository và TaskService; quyết định rõ hành vi khi ID không tồn tại.
2. Thêm findTask(long id) cho service, trả Optional<Task> thay vì trả null.
3. Viết FileTaskRepository trong infrastructure. Không sửa TaskService; chỉ thay factory hoặc lắp implementation mới tại Main.
4. Viết fake repository trong test để kiểm tra service mà không cần filesystem/database.
5. Thêm CLI argument add, complete và list, nhưng giữ parsing command line trong package cli.
6. Tạo module Java sau khi package boundary ổn định; chỉ export package là public API cần thiết.

Sau mỗi bước, chạy lại lệnh compile và chương trình. Nếu một thay đổi buộc application service phải import class implementation, hãy xem lại chiều dependency.

## 16. Tiêu chí hoàn thành

- [ ] Chương trình một file chạy và in đúng hai task.
- [ ] Task từ chối ID không hợp lệ, title null hoặc blank.
- [ ] Refactor tạo đúng bốn package domain, application, infrastructure, cli.
- [ ] TaskService chỉ phụ thuộc TaskRepository.
- [ ] InMemoryTaskRepository là package-private.
- [ ] TaskRepositories công khai factory trả về TaskRepository.
- [ ] Tất cả field đều private; model không có setter phá invariant.
- [ ] Compile bằng javac --release 17 thành công.
- [ ] Chạy bằng java -cp out com.example.tasks.cli.Main cho output như mong đợi.
- [ ] Không dùng preview/incubator flag hoặc dependency ngoài.

Kết quả của bài tập là một chương trình nhỏ có thể chạy được, có API boundary dễ hiểu và có cấu trúc đủ rõ để thay storage hoặc thêm use case mà không làm main phình ra.

## Tài liệu tham khảo

- [Java SE 27 – javac command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): compile source, --release, class output và source file.
- [Java SE 27 – java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): classpath và launcher.
- [Java Language Specification – Packages](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html): package declaration, compilation units và package membership.
- [Java Language Specification – Classes and Objects](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html): class declaration, constructor và access control.
- [Java Language Specification – Records](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10): record declaration và canonical constructor.
- [Java SE 27 API – List.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): immutable list snapshot.
- [Dev.java – Java source-file launch](https://dev.java/learn/launching-java-programs/): chạy một file source trực tiếp bằng launcher.
