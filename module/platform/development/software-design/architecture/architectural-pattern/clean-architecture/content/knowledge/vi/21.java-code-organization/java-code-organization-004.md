# Dùng visibility và API công khai tối thiểu để bảo vệ chi tiết nội bộ

## 1. Vì sao visibility là một quyết định kiến trúc?

Trong một nền tảng học tập viết bằng Java, use case **Xem tiến độ học** cần đọc dữ liệu qua port, còn HTTP controller và SQL adapter nằm ở vòng ngoài. Nếu mọi class, constructor và method đều được khai báo `public`, các module khác có thể phụ thuộc trực tiếp vào implementation: gọi một service cụ thể, tạo entity sai trạng thái hoặc import mapper vốn chỉ dùng nội bộ. Khi thay JDBC bằng API bên ngoài hoặc tái cấu trúc use case, những điểm phụ thuộc này làm chi phí thay đổi tăng lên.

Clean Architecture sử dụng **Dependency Rule**: mã nguồn của vòng ngoài phụ thuộc vào hợp đồng hướng vào trong; chính sách nghiệp vụ không phụ thuộc framework, database hay UI. **Visibility** của Java hỗ trợ quy tắc đó bằng cách giới hạn **ai được nhìn thấy và gọi tên gì**. Ta chủ động chọn một **API công khai tối thiểu** gồm đúng các khả năng mà đối tượng sử dụng ở bên ngoài cần.

Kết quả mong muốn của bài học:

- Phân biệt chính xác `private`, package-private, `protected` và `public`.
- Chỉ công khai input/output ports, model hợp đồng và điểm lắp ghép cần thiết.
- Giấu concrete use-case service, helper, SQL mapping và chi tiết khởi tạo.
- Biết khi nào `public` là cần thiết để adapter nằm ở package/module khác hiện thực port.
- Dùng cấu trúc package, JPMS và kiểm thử phụ thuộc để giữ ranh giới, thay vì hy vọng developer “đừng import nhầm”.
- Tránh hiểu nhầm rằng visibility là **cơ chế bảo mật chống mã độc** hoặc rằng đổi mọi class thành package-private luôn tốt.

**Quy tắc trọng tâm:** *Công khai hợp đồng mà caller cần; thu hẹp mọi chi tiết còn lại đến mức nhỏ nhất vẫn đáp ứng lắp ghép, test và công cụ thực sự sử dụng.*

## 2. Bốn mức truy cập trong Java và những điểm dễ nhầm

| Modifier | Trong chính class | Cùng package | Subclass ở package khác | Class không kế thừa ở package khác |
| --- | --- | --- | --- | --- |
| `private` | Có | Không | Không (trừ qua API được phép) | Không |
| **Package-private** (không ghi modifier) | Có | Có | Không | Không |
| `protected` | Có | Có | Có, theo quy tắc truy cập kế thừa của Java | Không |
| `public` | Có | Có | Có | Có, nếu package/module cũng cho phép truy cập |

Lưu ý quan trọng:

1. **Package-private không phải `protected`.** Viết `class DefaultViewProgress` hoặc `DefaultViewProgress(...)` không có modifier là mặc định **chỉ dùng được từ cùng package**.
2. **Subpackage không thuộc package cha.** `vn.edu.learning.progress.application.internal` và `vn.edu.learning.progress.application` là **hai package khác nhau**; class package-private ở package thứ nhất không tự được package thứ hai truy cập.
3. **`protected` không đơn giản là “public cho tất cả subclass”.** Với truy cập qua đối tượng ở package khác, Java áp dụng thêm hạn chế về kiểu của reference và ngữ cảnh subclass. Đừng dùng `protected` để tạo một cổng mở rộng rộng hơn dự kiến; ưu tiên interface và composition khi không thật sự thiết kế cơ chế kế thừa.
4. Modifier quyết định **khả năng truy cập theo ngôn ngữ**; JPMS `exports`/`opens` và ranh giới class loader còn tác động đến module/runtime. Không nên coi tên thư mục hoặc JAR riêng là một access modifier.

### 2.1. Ví dụ ngắn về package-private

```java
// src/main/java/vn/edu/learning/progress/application/ProgressCountHelper.java
package vn.edu.learning.progress.application;

final class ProgressCountHelper {
    private ProgressCountHelper() {}

    static int remaining(ProgressSnapshot snapshot) {
        return snapshot.totalLessons() - snapshot.completedLessons();
    }
}
```

Class này không `public`, constructor `private`, method `static` cũng không `public`. Code **cùng package** có thể gọi `ProgressCountHelper.remaining(...)`, còn controller trong `...adapters.http` không được import class này. Ví dụ chỉ minh họa phạm vi truy cập cho một phép tính nội bộ, không đề xuất tạo helper riêng cho mọi biểu thức đơn giản.

`final` ngăn kế thừa, **không** giới hạn khả năng gọi method. `static` cũng không tự hạn chế truy cập. Không nhầm ba khái niệm đó.

### 2.2. Top-level type và member

Top-level class/interface/record ở Java thông thường chỉ có thể là `public` hoặc **package-private** (không ghi modifier). `private` và `protected` không hợp lệ trên top-level type.

Ngược lại, field, constructor, method và **nested type** có thể dùng các modifier khác nhau phù hợp ngữ cảnh. Thành phần `private` dùng để giữ bất biến nội bộ, chẳng hạn không cho caller sửa collection trực tiếp:

```java
package vn.edu.learning.progress.domain;

public final class StudyPlan {
    private final String id;
    private final int weeklyTarget;

    private StudyPlan(String id, int weeklyTarget) {
        this.id = id;
        this.weeklyTarget = weeklyTarget;
    }

    public static StudyPlan create(String id, int target) {
        if (id == null || id.isBlank() || target < 1 || target > 7) {
            throw new IllegalArgumentException("Invalid study plan");
        }
        return new StudyPlan(id, target);
    }

    public String id() { return id; }
    public int weeklyTarget() { return weeklyTarget; }
}
```

Đây là một ví dụ domain tối giản: constructor riêng và factory có validation ngăn caller tạo `StudyPlan` với mục tiêu ngoài khoảng cho phép. Thực tế còn cần mô tả lifecycle, quyền cập nhật và ID theo domain. Không công khai setter cho mọi field chỉ để ORM hoặc UI “dễ dùng” hơn.

## 3. “API công khai tối thiểu” không có nghĩa “mọi thứ đều private”

API tối thiểu là **tập hợp hợp đồng cần thiết ở một boundary**, không phải số lượng từ khóa `public` thấp nhất bằng mọi giá.

Một HTTP adapter ở package ngoài cần gọi input port `ViewProgress`; SQL adapter cần hiện thực output port `ProgressReader`. Vì thế **các interface này phải truy cập được từ nơi sử dụng**. Nếu đặt chúng package-private trong core nhưng để adapter ở package khác, code sẽ không biên dịch hoặc phải vòng qua reflection/cấu trúc phụ.

Ngược lại, concrete implementation `DefaultViewProgress` chỉ cần được **factory ở cùng package** biết. Không cần controller biết class này hoặc khởi tạo trực tiếp.

| Thành phần | Visibility khởi điểm hợp lý | Vì sao? |
| --- | --- | --- |
| Input port của use case | `public interface` khi controller/CLI ở package khác cần dùng | Caller phụ thuộc hợp đồng |
| Command/result được dùng qua boundary | `public record` / `public sealed interface` khi cần | Contract về dữ liệu |
| Output port repository/gateway | `public interface` nếu adapter khác package implement | Đảo chiều phụ thuộc |
| Concrete use-case interactor | **Package-private final class** nếu factory ở cùng package | Không tạo dependency trực tiếp vào implementation |
| Helper mapper chỉ dùng trong package | Package-private type; `private` method/field khi có thể | Giữ tự do refactor |
| SQL implementation | Package-private class; public factory ở adapter nếu composition root cần | Ẩn JDBC/ORM mapping |
| Composition root/bootstrap | Public entry point đúng mức cần để chạy | Lắp concrete implementation |
| Framework controller | Có thể public nếu framework/DI cần; constructor không nhất thiết public nếu factory kiểm soát | Phụ thuộc yêu cầu tích hợp |

**Đặt câu hỏi ngược từ caller:** “Thành phần khác cần biết *khả năng* nào?” Nếu chỉ cần `ViewProgress.execute(query)`, đừng công khai thêm `DefaultViewProgress.loadSnapshot()`, `normalizeRow()` hoặc `JdbcProgressReader.prepareStatement()`.

## 4. Cấu trúc Java theo feature và ranh giới phụ thuộc

Ví dụ một feature tiến độ học tập:

```text
progress-core/
  src/main/java/vn/edu/learning/progress/
    domain/
      StudyPlan.java                 // API domain được kiểm soát
    application/
      ProgressQuery.java             // public command
      ProgressSnapshot.java          // public data from output port
      ProgressResult.java            // public result
      ProgressReader.java            // public output port
      ViewProgress.java              // public input port
      DefaultViewProgress.java       // PACKAGE-PRIVATE implementation
      ProgressUseCases.java          // public factory

progress-http/
  src/main/java/vn/edu/learning/progress/adapters/http/
    ProgressHttpHandler.java         // inbound adapter

progress-jdbc/
  src/main/java/vn/edu/learning/progress/adapters/jdbc/
    JdbcProgressReader.java          // PACKAGE-PRIVATE implementation
    ProgressJdbcAdapters.java        // public factory

progress-bootstrap/
  src/main/java/vn/edu/learning/progress/bootstrap/
    ApplicationMain.java             // composition root
```

Không nhất thiết cần **bốn Maven/Gradle modules**. Với dự án nhỏ, có thể tổ chức trong một module và dùng package visibility. Khi cần **chặn phụ thuộc ở cấp module/build**, tách build modules hoặc dùng JPMS/dependency rules là lựa chọn bổ sung. Đừng tách module chỉ để đạt cấu trúc mẫu nếu chưa có lợi ích về build, ownership hoặc khả năng thay thế.

### 4.1. Sơ đồ nguồn phụ thuộc

```mermaid
flowchart LR
    HTTP["progress-http<br/>inbound adapter"] --> CORE["progress-core<br/>ViewProgress port"]
    JDBC["progress-jdbc<br/>outbound adapter"] --> PORT["progress-core<br/>ProgressReader port"]
    UC["DefaultViewProgress<br/>package-private"] --> PORT
    UC --> CORE
    CORE --> DOMAIN["Domain policies"]
    ROOT["progress-bootstrap<br/>composition root"] --> HTTP
    ROOT --> JDBC
    ROOT --> CORE
```

Sơ đồ mô tả **phụ thuộc mã nguồn**. Lúc chạy, input port trỏ tới implementation use case; use case gọi output port mà JDBC adapter hiện thực. Hướng thực thi và hướng import không bắt buộc trùng nhau.

**Chú ý package:** Không nên cho mọi helper vào một package `internal` khổng lồ rồi mở public để caller ở package khác dùng. Có thể nhóm các implementation liên quan trong **cùng package** với factory của chúng, miễn không đánh đổi cohesion và việc phân chia feature rõ ràng.

## 5. Ví dụ xuyên suốt: public ports, package-private interactor

Giả định use case đọc tiến độ cho học viên đã được xác thực: query chứa learner ID do inbound adapter tin cậy cung cấp cùng course ID. Nếu đã có một bản tiến độ, trả số bài đã hoàn thành và tổng số bài; nếu chưa có lượt học, trả `NotEnrolled`. Việc xác thực token thuộc HTTP/security adapter; nguồn dữ liệu phải bảo đảm query chỉ tìm dữ liệu đúng học viên.

Các file sau dùng **Java 17+** để minh họa `record` và `sealed interface`. Mỗi top-level `public` type nằm trong **file riêng cùng tên**, đúng quy tắc Java. Đường import giữa package được trình bày khi chuyển sang adapter.

### 5.1. Input command: chỉ bộc lộ điều caller cần gửi

```java
// progress-core/.../application/ProgressQuery.java
package vn.edu.learning.progress.application;

import java.util.Objects;

public record ProgressQuery(String learnerId, String courseId) {
    public ProgressQuery {
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
        if (learnerId.isBlank() || courseId.isBlank()) {
            throw new IllegalArgumentException("Blank progress identifier");
        }
    }
}
```

Không truyền `HttpServletRequest`, `SecurityContext` hoặc ORM entity vào command. Điều này cho phép một CLI adapter gọi cùng input port.

### 5.2. Output của gateway: không mang JDBC row ra application

```java
// progress-core/.../application/ProgressSnapshot.java
package vn.edu.learning.progress.application;

public record ProgressSnapshot(int completedLessons, int totalLessons) {
    public ProgressSnapshot {
        if (totalLessons < 0 || completedLessons < 0 ||
                completedLessons > totalLessons) {
            throw new IllegalArgumentException("Invalid progress counts");
        }
    }
}
```

`ProgressSnapshot` là dữ liệu của application port, không phải bảng SQL và cũng chưa phải view model tiếng Việt. `record` công khai các component và accessor theo API; việc đổi component hoặc thứ tự constructor có thể phá source/binary compatibility. Đừng công khai record như một lựa chọn “cho nhanh” nếu nó sẽ làm lộ cấu trúc nội bộ không được phép trở thành hợp đồng.

### 5.3. Hai port sở hữu ở phía application

```java
// progress-core/.../application/ProgressReader.java
package vn.edu.learning.progress.application;

import java.util.Optional;

public interface ProgressReader {
    // Empty = không tìm thấy lượt tiến độ thuộc đúng learner/course.
    // Lỗi truy cập dữ liệu KHÔNG được đổi thành Optional.empty().
    Optional<ProgressSnapshot> findForLearner(
            String learnerId, String courseId);
}
```

```java
// progress-core/.../application/ViewProgress.java
package vn.edu.learning.progress.application;

public interface ViewProgress {
    ProgressResult execute(ProgressQuery query);
}
```

Vì hai adapter ở package/module khác phải **gọi** hoặc **implement** các interface này, việc công khai chúng là hợp lý. Ngược lại, không có lý do để port trả `ResultSet`, `PreparedStatement`, `ResponseEntity<?>` hoặc DTO gắn vendor.

### 5.4. Result có ý nghĩa và kiểu rõ

```java
// progress-core/.../application/ProgressResult.java
package vn.edu.learning.progress.application;

public sealed interface ProgressResult
        permits ProgressResult.Found, ProgressResult.NotEnrolled {

    record Found(int completed, int total)
            implements ProgressResult {
        public Found {
            if (completed < 0 || total < 0 || completed > total) {
                throw new IllegalArgumentException("Invalid progress");
            }
        }
    }

    record NotEnrolled() implements ProgressResult {}
}
```

Các record lồng trong interface được công khai theo quy tắc member type của Java; `sealed` giới hạn implementation hợp lệ, ngăn outer adapter tự tạo một loại `ProgressResult` chưa được application định nghĩa. Đừng dùng sealed cho mọi port/interface: ở đây phù hợp với **tập kết quả đóng**; các output ports mà adapter cần hiện thực phải **mở** cho implementation từ bên ngoài.

### 5.5. Implementation không công khai

```java
// progress-core/.../application/DefaultViewProgress.java
package vn.edu.learning.progress.application;

import java.util.Objects;
import java.util.Optional;

final class DefaultViewProgress implements ViewProgress {
    private final ProgressReader reader;

    DefaultViewProgress(ProgressReader reader) {
        this.reader = Objects.requireNonNull(reader);
    }

    @Override
    public ProgressResult execute(ProgressQuery query) {
        Objects.requireNonNull(query);
        Optional<ProgressSnapshot> data = reader.findForLearner(
                query.learnerId(), query.courseId());
        if (data.isEmpty()) {
            return new ProgressResult.NotEnrolled();
        }
        ProgressSnapshot snapshot = data.get();
        return new ProgressResult.Found(
                snapshot.completedLessons(),
                snapshot.totalLessons());
    }
}
```

`DefaultViewProgress` **không có `public`** ở class và constructor. Phía HTTP adapter chỉ biết `ViewProgress`. Nếu ngày mai use case chia thành hai helper hoặc đổi class implementation, HTTP code không có import nào cần sửa.

### 5.6. Factory nhỏ để composition root lắp ghép

Một câu hỏi thực tế: nếu class implementation package-private thì bootstrap ở package khác tạo nó thế nào? Cách đơn giản là công khai **factory trả interface**, còn constructor giữ package-private.

```java
// progress-core/.../application/ProgressUseCases.java
package vn.edu.learning.progress.application;

import java.util.Objects;

public final class ProgressUseCases {
    private ProgressUseCases() {}

    public static ViewProgress viewProgress(ProgressReader reader) {
        return new DefaultViewProgress(
                Objects.requireNonNull(reader));
    }
}
```

Đây là **một bề mặt công khai nhỏ có chủ đích**: bootstrap được phép lắp `ViewProgress`, nhưng không được truy cập constructor của `DefaultViewProgress`. Factory **không** tự kết nối SQL, đọc environment variables hoặc tạo HTTP router; các chi tiết này nằm ở composition root.

Khi dùng DI framework có cơ chế tạo object khác, có thể không cần factory thủ công. Tuy nhiên, nếu container buộc mở class/constructor/reflection, hãy cân nhắc một **adapter/bootstrap factory** thay vì đổi toàn bộ core classes sang `public` chỉ cho tiện wiring.

## 6. Giấu JDBC implementation mà vẫn cho phép lắp ghép

Adapter hiện thực output port `ProgressReader` do application sở hữu. Implementation chỉ cần được biết **trong package JDBC**; composition root nhận interface qua factory.

### 6.1. Concrete adapter package-private

```java
// progress-jdbc/.../adapters/jdbc/JdbcProgressReader.java
package vn.edu.learning.progress.adapters.jdbc;

import vn.edu.learning.progress.application.ProgressReader;
import vn.edu.learning.progress.application.ProgressSnapshot;
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

final class JdbcProgressReader implements ProgressReader {
    private final DataSource dataSource;

    JdbcProgressReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public Optional<ProgressSnapshot> findForLearner(
            String learnerId, String courseId) {
        String sql = "SELECT completed_count, total_count " +
                "FROM study_progress " +
                "WHERE learner_id = ? AND course_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, learnerId);
            statement.setString(2, courseId);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new ProgressSnapshot(
                        rows.getInt("completed_count"),
                        rows.getInt("total_count")));
            }
        } catch (SQLException cause) {
            throw new IllegalStateException(
                    "Progress storage read failed", cause);
        }
    }
}
```

Đây là **ví dụ code của adapter**, giả định bảng `study_progress` có tối đa một row cho mỗi cặp learner/course và dữ liệu đếm đã được chuẩn hóa. Một hệ thống thực phải có unique constraint, kiểm soát giao dịch, xử lý giá trị SQL NULL/schema và phân loại lỗi hạ tầng phù hợp. Đặc biệt, **không được bắt `SQLException` rồi trả `Optional.empty()`**: truy vấn thất bại khác với không có bản ghi.

Ở đây adapter throw lỗi kỹ thuật tổng quát để minh họa rằng error không bị biến thành “không ghi danh”. Nếu API cần phân biệt timeout với lỗi dữ liệu hoặc dùng retry có giới hạn, hãy **chuẩn hóa kiểu lỗi tại boundary** một cách có chủ đích và đưa phần contract bắt buộc vào phía application, không đẩy `SQLException` vào use-case interface.

### 6.2. Factory ở package JDBC

```java
// progress-jdbc/.../adapters/jdbc/ProgressJdbcAdapters.java
package vn.edu.learning.progress.adapters.jdbc;

import vn.edu.learning.progress.application.ProgressReader;
import javax.sql.DataSource;
import java.util.Objects;

public final class ProgressJdbcAdapters {
    private ProgressJdbcAdapters() {}

    public static ProgressReader reader(DataSource dataSource) {
        return new JdbcProgressReader(
                Objects.requireNonNull(dataSource));
    }
}
```

Điểm mở công khai của adapter là `ProgressJdbcAdapters.reader(DataSource)`. Nó trả **port**, không trả `JdbcProgressReader`. Bootstrap không phụ thuộc tên concrete class, còn SQL implementation có thể đổi sang JPA, MyBatis hoặc remote API nếu vẫn giữ semantic contract.

**Điểm đánh đổi:** kiểu `DataSource` được công khai trong factory **của adapter JDBC**, nơi chi tiết hạ tầng được phép xuất hiện. Nó **không** được đưa vào factory của application hoặc domain.

### 6.3. HTTP handler phụ thuộc input port, không phụ thuộc concrete class

```java
// progress-http/.../adapters/http/ProgressHttpHandler.java
package vn.edu.learning.progress.adapters.http;

import vn.edu.learning.progress.application.ProgressQuery;
import vn.edu.learning.progress.application.ProgressResult;
import vn.edu.learning.progress.application.ViewProgress;
import java.util.Map;
import java.util.Objects;

public final class ProgressHttpHandler {
    public record Reply(int statusCode, Map<String, Object> body) {}

    private final ViewProgress useCase;

    public ProgressHttpHandler(ViewProgress useCase) {
        this.useCase = Objects.requireNonNull(useCase);
    }

    public Reply get(String trustedLearnerId, String courseId) {
        if (trustedLearnerId == null || trustedLearnerId.isBlank()) {
            return new Reply(
                    401, Map.<String, Object>of("error", "unauthenticated"));
        }
        if (courseId == null || courseId.isBlank()) {
            return new Reply(
                    400, Map.<String, Object>of("error", "invalid_course_id"));
        }
        ProgressResult result = useCase.execute(
                new ProgressQuery(trustedLearnerId, courseId));
        if (result instanceof ProgressResult.Found found) {
            return new Reply(200, Map.<String, Object>of(
                    "completed", found.completed(),
                    "total", found.total()));
        }
        return new Reply(
                404, Map.<String, Object>of("error", "not_enrolled"));
    }
}
```

Handler không import `DefaultViewProgress` hoặc JDBC adapter. Framework thực sẽ parse route, xác thực phiên và truyền **principal đã được middleware đáng tin cung cấp** vào handler. Đoạn này không tự xác thực token; không được coi việc gọi tham số `trustedLearnerId` là đủ bảo vệ endpoint. Exception từ storage cần được global error handler chuyển thành response an toàn mà **không** giả thành 404.

### 6.4. Bootstrap nối các interface

```java
// progress-bootstrap/.../bootstrap/ProgressWiring.java
package vn.edu.learning.progress.bootstrap;

import javax.sql.DataSource;
import vn.edu.learning.progress.application.ProgressReader;
import vn.edu.learning.progress.application.ProgressUseCases;
import vn.edu.learning.progress.application.ViewProgress;
import vn.edu.learning.progress.adapters.http.ProgressHttpHandler;
import vn.edu.learning.progress.adapters.jdbc.ProgressJdbcAdapters;

public final class ProgressWiring {
    private ProgressWiring() {}

    public static ProgressHttpHandler createHandler(DataSource dataSource) {
        ProgressReader reader = ProgressJdbcAdapters.reader(dataSource);
        ViewProgress useCase = ProgressUseCases.viewProgress(reader);
        return new ProgressHttpHandler(useCase);
    }
}
```

Bootstrap hợp lệ vì **vòng ngoài được phép biết các port và factory ở trong**, còn application không import JDBC, HTTP hoặc container. Nếu thay SQL bằng service khác, chủ yếu thay **wiring + adapter**, không phải domain/use case.

### 6.5. Biểu hiện của một API công khai quá rộng

Nếu application thêm:

```java
// Phản ví dụ: controller có thể khởi tạo và gọi helper nội bộ.
public class DefaultViewProgress {
    public DefaultViewProgress(JdbcProgressReader reader) { /* ... */ }
    public ProgressSnapshot loadRawDatabaseRow(...) { /* ... */ }
}
```

thì constructor lộ loại implementation hạ tầng và method lộ chi tiết chưa phải use-case contract. Đó là vi phạm cả **phụ thuộc hướng vào trong** và **giới hạn API**. Cách sửa không chỉ là đổi `JdbcProgressReader` thành tên “generic”; cần đảo chiều phụ thuộc qua `ProgressReader` và thu hẹp surface.

## 7. Package boundaries và JPMS: hai lớp giới hạn khác nhau

Java package-private chặn mã nguồn ở **package khác** gọi class không công khai. Nhưng một **public class** trong một package có thể vẫn bị các module khác import khi chạy thuần classpath, kể cả package có tên `.internal`. Đối với ứng dụng tổ chức theo **Java Platform Module System (JPMS)** trên module path, còn có thể quy định package nào được `exports`.

### 7.1. Ví dụ `module-info.java`

```java
// progress-core/src/main/java/module-info.java
module vn.edu.learning.progress.core {
    exports vn.edu.learning.progress.application;
}
```

```java
// progress-jdbc/src/main/java/module-info.java
module vn.edu.learning.progress.jdbc {
    requires java.sql;
    requires vn.edu.learning.progress.core;
    exports vn.edu.learning.progress.adapters.jdbc;
}
```

```java
// progress-http/src/main/java/module-info.java
module vn.edu.learning.progress.http {
    requires vn.edu.learning.progress.core;
    exports vn.edu.learning.progress.adapters.http;
}
```

```java
// progress-bootstrap/src/main/java/module-info.java
module vn.edu.learning.progress.bootstrap {
    requires java.sql;
    requires vn.edu.learning.progress.core;
    requires vn.edu.learning.progress.jdbc;
    requires vn.edu.learning.progress.http;
}
```

Ý nghĩa:

- Mọi type `public` **trong package đã exports** có thể được module yêu cầu đọc và truy cập theo quy tắc JPMS.
- `DefaultViewProgress` vẫn **package-private**, dù nằm trong package đã exports; từ module khác không thể import class này.
- Nếu một package internal **không được exports**, mã nguồn của module khác không thể sử dụng type của package đó như API thường, kể cả class có modifier `public`.
- `requires` chỉ ra phụ thuộc module được cho phép. Trong ví dụ, core **không** requires JDBC/HTTP.

**JPMS không bắt buộc cho mọi dự án Java.** Khi dùng classpath hoặc build system không dùng named modules, chỉ `module-info.java` nằm trong tài liệu không tự đem lại strong encapsulation. Nếu muốn bảo vệ ở cấp build, có thể dùng Maven/Gradle dependency graph, dependency-checking tests và CI rules phù hợp.

### 7.2. `exports` khác `opens`

| Cơ chế | Mục đích | Dấu hiệu nên dùng |
| --- | --- | --- |
| `exports package;` | Cho phép module khác truy cập API `public` của package bằng mã thông thường | Input/output ports cần caller dùng |
| `exports package to other.module;` | Chỉ export package cho các named modules được liệt kê | Hợp đồng chỉ dành cho adapters đã xác định |
| `opens package to framework.module;` | Cho phép **deep reflection** tại runtime cho module cụ thể | ORM/serializer/DI có nhu cầu phản chiếu đã xác minh |
| Không exports/opens | Giữ package nội bộ trong named module | Implementation và helper không cần public API |

Ví dụ một adapter JPA có thể cần mở **chính package của persistence entities** cho ORM:

```java
// Cú pháp minh họa, tên module ORM tùy thư viện và runtime thực tế.
opens vn.edu.learning.progress.adapters.jpa.entity
    to org.hibernate.orm.core;
```

Không nên vì JPA phải dùng reflection mà viết `opens vn.edu.learning.progress.domain` cho mọi module. Cần lựa chọn vị trí entity/persistence mapping và giới hạn reflective access. `opens` **không giống** `exports`; nó dành cho phản chiếu, không phải giấy phép cho mã Java bình thường import type qua boundary.

**Lưu ý:** Các cấu hình `--add-opens` hoặc `--add-exports` ở runtime có thể nới giới hạn, và nhiều framework/agent dùng reflection. Visibility/JPMS chủ yếu là **công cụ kiểm soát phụ thuộc và bảo trì**, không phải tường bảo mật dành cho mã không đáng tin chạy cùng tiến trình.

### 7.3. Không biến package thành “module logic” theo tên

Các tên:

```text
com.example.domain
com.example.domain.internal
com.example.domain.internal.impl
```

không tạo quan hệ cha-con về visibility. Nếu `internal.impl` cần thấy type package-private ở `domain`, việc di chuyển file sang subpackage có thể làm lỗi compile. Đừng sửa bằng cách mở `public` hàng loạt; cân nhắc đặt các type cần cộng tác trong cùng package, đưa một contract hẹp ra ngoài, hoặc tách lại boundary.

## 8. Visibility và sự tiến hóa của API

Thêm `public` có chi phí dài hạn: caller ngoài package có thể bắt đầu phụ thuộc vào type/method đó, khiến việc đổi chữ ký hoặc semantics trở thành thay đổi phá tương thích.

### 8.1. Không expose internal type trong chữ ký public

Phản ví dụ:

```java
// InternalRow ở package persistence, vốn không thuộc contract.
public InternalRow loadProgress(String learnerId, String courseId) {
    // ...
}
```

Khi method public trả type không truy cập được từ caller (hoặc type phản chiếu DB schema), caller có thể không dùng API đúng cách; framework serialization/reflection cũng có thể gặp vấn đề. Cách làm tốt hơn là chuyển sang `ProgressSnapshot` hoặc một result model thuộc application API với ngữ nghĩa ổn định.

### 8.2. Public record và public constructor là lời hứa

Nếu công khai `public record ProgressSnapshot(int completedLessons, int totalLessons)`, constructor canonical và accessor của record là một phần API. Đổi hai component thành ba component có thể phá code gọi constructor, test hoặc binary compatibility.

Không phải mọi dữ liệu cần `record` công khai. Có thể dùng class/record package-private cho mapping nội bộ và public DTO hẹp để giữ quyền thay đổi cấu trúc.

### 8.3. `protected` làm mở rộng API kế thừa

Khi cho một subclass ở package khác override method `protected`, method đó trở thành **extension point**. Sau này sửa thứ tự gọi hook, thay hợp đồng hoặc bỏ method có thể làm subclass lỗi. Nếu mục đích là thay persistence adapter, thường một **public interface** và implementation mới rõ ràng hơn việc cho subclass thừa kế `DefaultViewProgress`.

**Đừng đổi method từ `private` sang `protected` chỉ để test**. Điều đó mở rộng API kế thừa mà không phục vụ use-case boundary.

### 8.4. Chọn đúng interface hẹp

Interface cũng có thể quá rộng:

```java
// Phản ví dụ: trộn những khả năng không cùng lý do thay đổi.
public interface LearningPlatformService {
    ProgressResult viewProgress(ProgressQuery query);
    void sendEmail(String to, String body);
    void rebuildSearchIndex();
    void runDatabaseMigration();
}
```

Interface này ép controller, email adapter, search service và migration tool nhìn thấy những operation không thuộc cùng một nhu cầu. Tốt hơn là các port theo **capability/use case** như `ViewProgress`, `EmailSender`, `SearchIndexWriter`. Nhưng cũng đừng tạo interface một method vô nghĩa cho từng helper thuần cục bộ. Port có giá trị khi bảo vệ một boundary thực.

## 9. Kiểm thử qua hợp đồng công khai, không mở implementation vì test

Một lập luận thường gặp là “Class package-private khó test, hãy đổi thành public”. Cách đó dễ tạo dependency không mong muốn. Với ví dụ trên, nên kiểm thử hành vi use case qua **`ViewProgress`** và fake `ProgressReader`.

### 9.1. Unit test chỉ dùng API hợp đồng

```java
// progress-core/src/test/java/.../application/ViewProgressTest.java
package vn.edu.learning.progress.application;

import org.junit.jupiter.api.Test;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ViewProgressTest {
    @Test
    void returnsProgressFromReader() {
        ProgressReader fake = (learnerId, courseId) ->
                Optional.of(new ProgressSnapshot(2, 5));
        ViewProgress useCase = ProgressUseCases.viewProgress(fake);

        ProgressResult result = useCase.execute(
                new ProgressQuery("learner-7", "clean-architecture"));

        assertEquals(new ProgressResult.Found(2, 5), result);
    }

    @Test
    void missingEnrollmentHasDistinctResult() {
        ProgressReader fake = (learnerId, courseId) ->
                Optional.empty();
        ViewProgress useCase = ProgressUseCases.viewProgress(fake);

        assertEquals(new ProgressResult.NotEnrolled(),
                useCase.execute(
                        new ProgressQuery("learner-7", "unknown")));
    }
}
```

Test này không biết `DefaultViewProgress`. Nếu implementation sau này đổi tên/tách class mà result không đổi, test vẫn bảo vệ **hành vi ứng dụng**. Hai test cố ý không kiểm HTTP status hoặc SQL; phần đó thuộc adapter tests.

**Lưu ý:** Test dùng JUnit 5, phải cấu hình dependency test riêng trong build. Chúng ta chỉ minh họa test, không tuyên bố đã chạy build trong bài học.

### 9.2. Khi nào test trực tiếp class package-private?

Nếu class có thuật toán nội bộ đủ phức tạp và đáng kiểm riêng, có thể đặt test **cùng package** để truy cập package-private. Không cần sửa visibility production chỉ cho test.

Tuy nhiên:

- Test package giống tên nhưng nằm trong **named module khác** không đương nhiên có quyền truy cập như cùng runtime package. Với JPMS, test harness có thể cần `--patch-module` hoặc cách tích hợp hợp lệ tương ứng.
- Đừng dùng reflection đặt `setAccessible(true)` như mặc định để kiểm private helper. Test observable behavior qua API thường bền vững hơn.
- Nếu helper chỉ có giá trị qua use case, test qua port đã đủ; tách thêm test có thể nhân đôi nỗ lực mà không tăng niềm tin.

### 9.3. Negative compilation: một giới hạn nên được compiler bảo vệ

Đoạn mã dưới đây đặt ở **package ngoài** phải **không biên dịch**:

```java
// Ví dụ để minh họa một hành vi bị cấm, KHÔNG thêm vào mã chạy.
package vn.edu.learning.progress.adapters.http;

import vn.edu.learning.progress.application.DefaultViewProgress;
// error: DefaultViewProgress is not public in ...
```

Vì vậy, khi reviewer hỏi “HTTP adapter có thể phụ thuộc thẳng implementation không?”, ta có thể chỉ ra một **giới hạn do compiler áp đặt**, không chỉ một thỏa thuận đặt tên. Tương tự, với JPMS, truy cập type public ở package chưa được `exports` sẽ bị từ chối trong cấu hình module-path phù hợp.

### 9.4. Kiểm quy tắc import tự động

Visibility không chặn một developer đưa thư viện framework vào **một class application mới** nếu build graph cho phép. Để bảo vệ Dependency Rule, có thể kết hợp:

- Build modules: `progress-core` không khai báo dependency vào `progress-http`, JDBC driver, Spring MVC hoặc Hibernate.
- Tests kiến trúc: kiểm package `..domain..` và `..application..` không phụ thuộc `..adapters..` hay lớp framework.
- `jdeps` và dependency graph: kiểm dependency thực trong artifact.
- Review API signatures: cấm vendor/framework types lọt qua input/output ports.

Ví dụ ArchUnit ở dạng minh họa:

```java
// Bài test kiến trúc: dùng ArchUnit với dependency test.
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

var coreMustNotDependOnAdapters = noClasses()
    .that().resideInAnyPackage(
        "..progress.application..",
        "..progress.domain..")
    .should().dependOnClassesThat()
    .resideInAnyPackage(
        "..progress.adapters..",
        "org.springframework..",
        "jakarta.persistence..");
```

Trong dự án thật, test cần import những application classes của ArchUnit, lấy `JavaClasses` từ class importer và gọi `rule.check(classes)`; các tên package phải sửa theo dự án. Đây là ví dụ **quy tắc**, không phải file test độc lập. Cũng cần kiểm **dependency qua build**, vì một unit test chỉ scan những class được import có thể bỏ sót module/class ngoài phạm vi scan.

### 9.5. Contract test cho adapter

Output port công khai cho phép cùng một test suite chạy với `InMemoryProgressReader`, JDBC adapter và provider mới:

| Case | Lời hứa của `ProgressReader` |
| --- | --- |
| Có bản ghi của learner/course | Trả `ProgressSnapshot` hợp lệ |
| Không có bản ghi | Trả `Optional.empty()` |
| DB tạm lỗi | Không giả thành `Optional.empty()` |
| Learner khác cùng course | Không trả tiến độ người không có quyền |
| Dữ liệu count không hợp lệ | Không biến thành tiến độ hợp lệ giả |

Khi thay JDBC bằng API bên ngoài, phần **port contract** vẫn giữ nguyên; adapter integration tests mới phải chứng minh API mới đáp ứng được.

## 10. Reflection, ORM và DI: ngoại lệ có kiểm soát, không phải lý do mở toàn bộ API

Java framework đôi khi dùng reflection/proxy để tạo object. Một ORM có thể đòi hỏi constructor no-arg ở mức truy cập nhất định; một DI container có thể cần tìm bean constructor; serializer có thể cần truy cập getter/record components. Tuy nhiên, yêu cầu đó **không giống nhau giữa các thư viện, phiên bản và cách dùng**.

### 10.1. Các lựa chọn theo mức xâm lấn

1. **Factory/constructor injection trực tiếp:** Giữ core class package-private; bootstrap gọi factory.
2. **Module-specific configuration:** Dùng provider method/config ở vòng ngoài để DI nhận interface mà không scan nội bộ core.
3. **Adapter persistence model:** Nếu ORM phải dùng annotation/no-arg constructor, đặt persistence entity trong adapter rồi map sang domain model.
4. **Giới hạn reflective access:** Với JPMS, chỉ `opens` đúng package cho đúng framework module khi cần.
5. **Công khai class có chủ đích:** Chỉ khi đó là constraint kỹ thuật được xác minh và đã cân nhắc trade-off; ghi rõ vì sao nó phải công khai.

Không nên tạo annotation `@Entity` trong domain chỉ vì JDBC adapter cần dùng ORM. Domain có thể có factory và bất biến riêng; adapter chuyển đổi từ persistence model bằng constructor/factory hợp lệ.

### 10.2. Sự khác nhau giữa “công khai cho runtime” và “công khai làm hợp đồng”

Một framework có thể buộc class kỹ thuật `public` để khởi tạo. Điều đó **không có nghĩa** class đó nên được dùng làm API business. Có thể đặt nó trong package adapter, đánh dấu internal theo convention, tránh `exports` package của nó khi dùng JPMS và bổ sung import rules.

Vì vậy, nếu một ràng buộc công cụ buộc mở access, hãy **giới hạn phạm vi** bằng module/package và docs thay vì bỏ hoàn toàn nguyên tắc API tối thiểu.

### 10.3. Visibility không phải security boundary chống code không đáng tin

Reflection được cấp quyền, instrumentation/JNI, `--add-opens` và code chạy cùng tiến trình có thể tiếp cận những thứ không thể gọi từ Java source thông thường. Mục tiêu bài này là **tính đúng đắn phụ thuộc và khả năng bảo trì**, không phải che secrets. Secrets cần quản lý ở runtime IAM/config và không đặt trong constant của class “private”.

## 11. Quy trình refactor codebase đang public quá mức

Một dự án cũ có thể có `public class` gần như ở mọi file. Không nên đổi hàng loạt rồi hy vọng mọi thứ vẫn đúng.

**Bước 1 — Khảo sát caller.** Tìm những module/package đang import từng class. Phân loại: caller hợp lệ qua boundary, caller tình cờ phụ thuộc implementation, caller framework/reflection.

**Bước 2 — Liệt kê API business cần giữ.** Chọn input ports, output ports, command/result và factories có người dùng thật. Không mặc định mọi public method đều là hợp đồng.

**Bước 3 — Đảo phụ thuộc trước khi thu hẹp.** Nếu controller import `DefaultViewProgress`, hãy cho nó nhận `ViewProgress` qua constructor rồi lắp ở bootstrap.

**Bước 4 — Thu hẹp implementation.** Chuyển concrete class/constructor/helper về package-private hoặc private sau khi caller bên ngoài đã chuyển sang port/factory. Đừng đổi visibility khi còn external callers hợp lệ.

**Bước 5 — Xem lại package layout.** Nếu việc thu hẹp làm nổ nhu cầu dùng helper qua subpackage, đánh giá cohesion và boundary; không mở public bừa để chữa compiler error.

**Bước 6 — Kiểm framework integration.** Test DI, ORM mapping, Jackson/JSON serialization, transaction proxies và startup theo đúng framework/runtime đang dùng.

**Bước 7 — Kiểm binary/source compatibility.** Với thư viện được module/ứng dụng khác dùng, đổi public API có thể phá caller đã compile. Có thể cần giai đoạn deprecation/facade trước khi loại bỏ.

**Bước 8 — Thêm quy tắc phòng tái diễn.** Dùng architectural tests, module dependency constraints và review checklist; đo import vào `..internal..` hoặc constructor concrete ở vòng ngoài.

### 11.1. Không biến refactor thành “đổi folder” thuần túy

Đổi thư mục `service/` thành `usecase/` không có nghĩa Dependency Rule được giữ. Phải xem **ai import ai**, public signatures chứa kiểu nào và caller có thể truy cập trực tiếp implementation không. Một boundary tốt có thể tồn tại trong một module nhỏ; một dự án chia thành nhiều module vẫn sai nếu core import SDK hoặc public method trả ORM entity.

## 12. Những anti-pattern cần nhận diện

| Anti-pattern | Vì sao gây hại? | Hướng cải thiện |
| --- | --- | --- |
| Mọi class và constructor đều `public` | Adapter khác có thể kết nối thẳng implementation; refactor lan rộng | Public ports và factory cần thiết, implementation package-private |
| Controller `new DefaultViewProgress(new Jdbc...)` | Controller biết chi tiết use case và storage | Constructor injection theo `ViewProgress`; bootstrap lắp ghép |
| Public port trả `ResultSet` hoặc ORM entity | Caller phụ thuộc DB schema/driver | DTO/record thuộc application contract |
| `protected` chỉ để test helper | Tạo extension point kế thừa không cần thiết | Test qua API, hoặc test cùng package có chủ đích |
| Tách type vào subpackage rồi mở `public` để dùng | Vô tình mở surface chỉ do cấu trúc folder | Xem lại cohesion/package và boundary |
| Ép core class public chỉ vì DI scan | Framework quyết định shape của core | Dùng provider/factory ở bootstrap; cấu hình reflection tối thiểu |
| Đặt `public static` cho mọi helper | Helper trở thành API khó xóa | Private method hoặc package-private utility |
| Cho domain import `@Entity`, JDBC hoặc HTTP | Vi phạm Dependency Rule | Model persistence ở adapter, map sang domain |
| Dùng `exports` cho toàn bộ package `..internal..` | Named modules bên ngoài dễ import chi tiết | Export chính xác package hợp đồng |
| Nhầm `opens` với `exports` | Deep reflection bị mở rộng hoặc API không dùng được | Chọn cơ chế đúng nhu cầu runtime/compile |
| Đổi public record component tùy tiện | Phá constructor, accessor, API client | Xem record như hợp đồng có version |
| Đặt interface cho từng private helper | Tăng cấu trúc mà không bảo vệ boundary thật | Interface ở dependency boundary/capability cần thay thế |
| Nghĩ visibility tự bảo vệ secret | Mã trong cùng runtime có thể dùng reflection/instrumentation | IAM, secret management và runtime security riêng |

### 12.1. Khi nào không nên giấu implementation hoàn toàn?

Một thư viện Java được thiết kế để **người dùng bên ngoài kế thừa hoặc tạo extension** có thể cần public implementation/base class hoặc `protected` hooks. Khi đó extension point là một phần sản phẩm, nên có contract, tài liệu, versioning và compatibility tests tương ứng. “Minimal” ở đây nghĩa **chỉ mở những gì đã cam kết cho việc mở rộng**, không phải cấm mọi public class.

Tương tự, một framework có thể cần proxy subclass hay reflective constructor thật. Điều chỉnh visibility khi có bằng chứng kỹ thuật cụ thể là hợp lý; điều sai là mở cả domain/core vì “chắc framework cần”.

## 13. Bài tập: thu hẹp API của chức năng cấp chứng chỉ

Code legacy đang có:

```java
// Phản ví dụ từ một codebase chưa phân tách ranh giới.
public class IssueCertificateService {
    public IssueCertificateService(JdbcCertificateRepository repository) {
        // ...
    }

    public CertificateEntity issue(String learnerId, String courseId) {
        // ...
        throw new UnsupportedOperationException("illustrative only");
    }

    public CertificateEntity loadJpaEntity(String id) {
        // ...
        throw new UnsupportedOperationException("illustrative only");
    }
}
```

Tưởng tượng HTTP controller, batch job và email consumer đều import `IssueCertificateService`; một số caller còn gọi `loadJpaEntity()` để lấy thông tin hiển thị.

### 13.1. Yêu cầu thực hiện

1. Xác định **phần công khai hiện tại nào là use-case contract**, phần nào là implementation hoặc chi tiết persistence.
2. Đề xuất `IssueCertificate` input port: command chứa actor/learner/course ID theo policy, result phân biệt `ISSUED`, `ALREADY_ISSUED`, `NOT_ELIGIBLE`.
3. Tạo output port `CertificateRepository` ở application để tách JDBC khỏi interactor.
4. Đưa ORM entity, SQL query và mapper vào adapter persistence; không đưa chúng vào chữ ký input port.
5. Làm `DefaultIssueCertificate` package-private; chọn factory hoặc DI wiring cụ thể để bootstrap có thể tạo qua port.
6. Chỉ công khai các command, result, ports, factory cần thiết cho controller và adapter.
7. Đặt test xác minh HTTP controller gọi `IssueCertificate`, không import `DefaultIssueCertificate` hoặc `JdbcCertificateRepository`.
8. Viết unit test use case qua fake repository và integration test cho JDBC adapter.
9. Với JPMS, xác định package nào `exports`, package ORM nào cần `opens` và có thật cần mở hay không.
10. Đề xuất cách di chuyển những caller cũ đang dùng `loadJpaEntity()` mà không phá tương thích đột ngột.

### 13.2. Khung lời giải về visibility

| Type/capability sau refactor | Visibility | Người tiêu thụ |
| --- | --- | --- |
| `IssueCertificate` interface | `public` | HTTP, batch, message consumer |
| `IssueCommand` và `IssueResult` | `public` theo contract | Inbound adapters |
| `CertificateRepository` output port | `public` | JDBC adapter + use case |
| `DefaultIssueCertificate` | **Package-private final** | Factory cùng package |
| Constructor của implementation | Package-private | Factory, test nội bộ khi cần |
| `JpaCertificateRow` và mapper | Package-private/`private` trong adapter | JDBC/JPA implementation |
| `CertificateUseCases.create(...)` | `public` nếu bootstrap cần | Composition root |
| `IssueCertificateHttpController` | Theo nhu cầu framework | Router/DI ở vòng ngoài |
| `loadJpaEntity()` | **Không còn trong API application** | Thay bằng query/read model đúng mục đích |

### 13.3. Hướng giải cho API hẹp

```java
// certificates/application/IssueCertificate.java
package vn.edu.learning.certificates.application;

public interface IssueCertificate {
    IssueResult execute(IssueCommand command);
}
```

```java
// certificates/application/DefaultIssueCertificate.java
package vn.edu.learning.certificates.application;

// Triển khai trong package; constructor không công khai.
final class DefaultIssueCertificate implements IssueCertificate {
    private final CertificateRepository repository;

    DefaultIssueCertificate(CertificateRepository repository) {
        this.repository = repository;
    }

    @Override
    public IssueResult execute(IssueCommand command) {
        // 1. Kiểm tra domain policy và idempotency.
        // 2. Gọi repository qua output port.
        // 3. Trả result của application, không trả ORM entity.
        throw new UnsupportedOperationException("exercise skeleton");
    }
}
```

Hai đoạn code là **khung bài tập**, chưa phải chương trình hoàn chỉnh: người học phải định nghĩa `IssueCommand`, `IssueResult`, `CertificateRepository` và implementation nghiệp vụ. Không dùng code này để cấp chứng chỉ thật. Điểm trọng tâm là **controller không cần biết `DefaultIssueCertificate` tồn tại**.

### 13.4. Tiêu chí chấm bài

Một phương án tốt trả lời được:

- Nếu thay JDBC bằng persistence khác, caller nào bắt buộc phải sửa? Lý do?
- Có thể đổi tên/tách `DefaultIssueCertificate` mà controller và test hợp đồng vẫn giữ nguyên không?
- Có loại `public` nào xuất hiện chỉ vì test hoặc vì package layout chưa hợp lý không?
- Có hợp đồng nào vô tình chứa DB row, HTTP type hoặc SDK type không?
- Có tính đến framework reflection, backward compatibility và phạm vi `exports` khi triển khai thật không?

## 14. Checklist review Java visibility và public API

- [ ] **Hợp đồng:** Mọi type `public` đều có caller hợp lệ ngoài package hoặc là extension point được cam kết?
- [ ] **Implementation:** Use-case implementation có thể package-private, constructor không công khai và được khởi tạo qua factory/DI?
- [ ] **Input/output ports:** Controller và persistence adapter chỉ phụ thuộc interface do vòng trong sở hữu?
- [ ] **Method/field:** Field mutable và helper không cần công khai đã là `private`?
- [ ] **Kế thừa:** Không dùng `protected` nếu không chủ ý hỗ trợ subclass bên ngoài?
- [ ] **Package:** Có nhớ subpackage là package khác; không mở public hàng loạt để nối subpackage?
- [ ] **API types:** Public signature không lộ JDBC, ORM, HTTP/framework hoặc dữ liệu nội bộ không ổn định?
- [ ] **JPMS/build:** Package cần API được `exports` đúng phạm vi, không export toàn bộ internal; core không cần dependency vòng ngoài?
- [ ] **Reflection:** Chỉ mở `opens` khi có yêu cầu thực của ORM/DI/serializer, không mở core vô điều kiện?
- [ ] **Test:** Use case có unit test qua input port + fake output port; adapter có contract/integration test?
- [ ] **Kiến trúc:** CI có cách phát hiện core import adapters/framework mà visibility riêng không chặn?
- [ ] **Tương thích:** Thu hẹp/chỉnh public API đã xem xét caller ngoài module và lộ trình migration?
- [ ] **Bảo mật:** Không nhầm kiểm soát mã nguồn với bảo vệ secret, quyền runtime và dữ liệu người dùng?

## 15. Kết luận

**Visibility là một công cụ thực thi thiết kế**, không chỉ là phong cách code. Với Java, `private` bảo vệ chi tiết bên trong class, **package-private** cho phép các implementation cộng tác trong phạm vi package mà không trở thành API, `protected` tạo khả năng mở rộng theo kế thừa, còn `public` là một cam kết đối với caller được phép nhìn thấy type. JPMS `exports`/`opens` và ràng buộc build có thể bổ sung các lớp kiểm soát ở ranh giới module.

Trong Clean Architecture, hãy công khai **input port, output port, command/result và điểm lắp ghép thực sự cần thiết**; giấu concrete interactors, SQL mapping và helper bằng mức truy cập hẹp hơn. Để bootstrap tạo implementation package-private, dùng **factory trả interface** hoặc wiring tương đương. Kiểm thử hành vi qua API đó và xác minh Dependency Rule bằng build/architecture tests, thay vì làm mọi class public cho dễ test hoặc cho DI tự quét.

**Câu hỏi tự đánh giá:** “Nếu ngày mai thay framework, database hoặc cách triển khai use case, những class ở vòng ngoài có thể tiếp tục dùng hợp đồng ổn định mà không cần biết tên class, constructor hay helper nội bộ nào đã thay đổi không?” Nếu có, API công khai đang đủ nhỏ để bảo vệ ranh giới và vẫn đủ rõ để hệ thống vận hành.
