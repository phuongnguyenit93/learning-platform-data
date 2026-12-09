# Mô phỏng bộ đối soát đưa trạng thái hiện tại về trạng thái mong muốn

Trong bài thực hành này, bạn sẽ xây dựng một bộ đối soát (reconciler) nhỏ bằng Java để đưa cấu hình của một dịch vụ từ trạng thái hiện tại về trạng thái mong muốn. Bộ đối soát đọc desired state, quan sát actual state, tính phần chênh lệch, tạo các hành động cần thiết và kiểm tra lại kết quả.

Bài tập mô phỏng cách hoạt động của một controller trong hệ thống khai báo. Người vận hành chỉ mô tả dịch vụ cần có bao nhiêu replica, dùng image nào và phiên bản cấu hình nào. Reconciler quyết định cần cập nhật trường nào. Một vòng lặp khác của controller có thể tiếp tục quan sát readiness và chạy lại đối soát cho đến khi hệ thống hội tụ.

Bạn sẽ thực hành các nguyên tắc cốt lõi của Declarative Programming: mô tả trạng thái đích, tách quyết định khỏi thao tác, giữ hàm lập kế hoạch thuần, làm cho hành động có thể chạy lặp an toàn, và phân biệt trạng thái cấu hình với trạng thái vận hành.

Bài dùng Java 17 trở lên, không cần thư viện ngoài. Ta mô phỏng một Deployment đơn giản trong bộ nhớ để tập trung vào semantics của reconciler.

## 1. Mục tiêu thực hành

Sau bài lab, bạn có thể:

- Biểu diễn desired state và observed state bằng các kiểu dữ liệu rõ ràng.
- So sánh hai trạng thái và tạo plan xác định.
- Tách planner thuần khỏi adapter thực hiện thay đổi.
- Viết các action theo kiểu đặt giá trị đích (set-to-value) để có tính idempotent.
- Phân biệt spec đã được cập nhật với workload đã sẵn sàng.
- Xử lý lỗi giữa chừng và retry bằng cách đọc lại trạng thái.
- Chứng minh một lần reconcile lặp lại không tạo thêm thay đổi khi hệ thống đã hội tụ.
- Thiết kế test cho drift, readiness, partial failure và field ownership.

## 2. Bối cảnh và yêu cầu

Dịch vụ **catalog-api** hiện đang chạy với cấu hình:

| Thuộc tính | Trạng thái hiện tại |
|---|---|
| Replicas | 2 |
| Image | catalog-api:2.3.0 |
| Config version | catalog-config-v7 |
| Ready replicas | 2 |
| Generation | 4 |
| Observed generation | 4 |

Nhóm phát triển muốn trạng thái mong muốn là:

| Thuộc tính | Trạng thái mong muốn |
|---|---|
| Replicas | 3 |
| Image | catalog-api:2.4.1 |
| Config version | catalog-config-v8 |

Reconciler cần phát hiện ba điểm lệch và tạo các hành động để cập nhật spec. Sau khi API chấp nhận thay đổi, controller bên dưới có thể cần thời gian để rollout pod mới. Do đó, spec khớp chưa có nghĩa dịch vụ đã sẵn sàng.

Ta dùng ba khái niệm:

- **Desired state:** cấu hình mà người vận hành yêu cầu.
- **Observed state:** cấu hình và trạng thái mà hệ thống báo cáo tại thời điểm đọc.
- **Convergence:** observed spec khớp desired spec và các điều kiện readiness được thỏa.

readyReplicas và observedGeneration là dữ liệu quan sát do controller/platform quản lý. Reconciler của bài lab chỉ thay đổi image, config version và replica count; nó không tự ghi readiness.

## 3. Quy tắc đối soát

Trước khi viết code, xác định contract:

1. Tên Deployment phải khớp giữa desired và observed state.
2. Replicas không được âm.
3. Image và config version phải có giá trị.
4. Planner chỉ đọc trạng thái và tạo danh sách action; không thực hiện I/O.
5. Action phải đặt một trường thành giá trị đích, không cộng/trừ tương đối.
6. Reconciler chỉ ghi các field thuộc quyền sở hữu của nó.
7. Sau khi áp dụng plan hoặc gặp lỗi, phải đọc lại observed state.
8. Nếu một action thất bại, dừng plan hiện tại và thử lại ở vòng sau từ trạng thái mới.
9. Nếu spec đã khớp nhưng readiness chưa đủ, trả về trạng thái đang chờ controller.
10. Chỉ báo CONVERGED khi spec khớp, controller đã quan sát generation mới và đủ replica Ready.

### 3.1. Sơ đồ vòng lặp

~~~mermaid
flowchart TD
    A[Read desired state] --> B[Read observed state]
    B --> C[Compute diff]
    C --> D{Any actions?}
    D -- Yes --> E[Apply idempotent actions]
    E --> F[Read observed state again]
    D -- No --> F
    F --> G{Spec matches?}
    G -- No --> H[Progressing or retry]
    G -- Yes --> I{Generation observed and ready?}
    I -- No --> J[Wait for controller]
    I -- Yes --> K[Converged]
    H --> A
    J --> A
~~~

Đây là vòng lặp hội tụ. Reconciler không cần nhớ rằng lần trước nó đã gửi action nào; nó đọc trạng thái hiện tại rồi tính lại phần còn thiếu.

### 3.2. Vì sao action phải idempotent?

Giả sử action là “set replicas = 3”. Nếu request bị timeout và reconciler gửi lại, giá trị vẫn là 3. Đây là hành động idempotent theo trạng thái spec.

Nếu action là “increase replicas by 1”, retry có thể đưa số replica từ 3 lên 4. Đó là thao tác tương đối và có thể nhân đôi hiệu ứng.

Trong controller, ưu tiên diễn đạt hành động như “ensure image = X”, “ensure replicas = N”, “ensure configVersion = V”.

## 4. Chuẩn bị project

Tạo một thư mục làm việc riêng, sau đó tạo file ReconcileLab.java. Có thể biên dịch và chạy bằng JDK 17:

~~~bash
javac ReconcileLab.java
java ReconcileLab
~~~

Nếu dùng IDE, tạo một project Java 17 và đặt code dưới đây vào file ReconcileLab.java. Toàn bộ ví dụ dùng nested records và interface để giữ bài lab trong một file.

## 5. Bước 1 — Mô hình hóa desired state và observed state

Bắt đầu với hai record bất biến. Record desired chỉ chứa những field người dùng muốn khai báo. Record observed có thêm thông tin runtime như readiness và generation.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ReconcileLab {

    record DesiredDeployment(
        String name,
        int replicas,
        String image,
        String configVersion
    ) {
        DesiredDeployment {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("name is required");
            }
            if (replicas < 0) {
                throw new IllegalArgumentException("replicas must be >= 0");
            }
            if (image == null || image.isBlank()) {
                throw new IllegalArgumentException("image is required");
            }
            if (configVersion == null || configVersion.isBlank()) {
                throw new IllegalArgumentException("configVersion is required");
            }
        }
    }

    record ObservedDeployment(
        String name,
        int replicas,
        String image,
        String configVersion,
        int readyReplicas,
        long generation,
        long observedGeneration
    ) {
        ObservedDeployment {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("name is required");
            }
            if (replicas < 0) {
                throw new IllegalArgumentException("replicas must be >= 0");
            }
            Objects.requireNonNull(image, "image");
            Objects.requireNonNull(configVersion, "configVersion");
            if (readyReplicas < 0 || readyReplicas > replicas) {
                throw new IllegalArgumentException("invalid readyReplicas");
            }
            if (generation < 0 || observedGeneration < 0) {
                throw new IllegalArgumentException("generation must be >= 0");
            }
            if (observedGeneration > generation) {
                throw new IllegalArgumentException(
                    "observedGeneration cannot exceed generation"
                );
            }
        }
    }
~~~

Đây là phần đầu của file Java. Các đoạn code tiếp theo được thêm bên trong class ReconcileLab, trước dấu đóng class cuối cùng.

### 5.1. Câu hỏi kiểm tra

- Vì sao desired state không có readyReplicas?
- Vì sao observed state có cả generation và observedGeneration?
- Nếu người dùng khai báo replicas = -1, nên từ chối ở parser, model hay planner?
- Nếu platform tự thêm annotation, reconciler có nên xóa annotation đó không?

Gợi ý: chỉ quản lý những field thuộc contract và ownership của component. Không biến toàn bộ observed object thành dữ liệu mà một reconciler có quyền ghi đè.

## 6. Bước 2 — Định nghĩa action và API boundary

Planner sẽ tạo các action mô tả việc cần làm. Action không tự truy cập database hoặc gọi API; nó chỉ biết cách yêu cầu adapter thực hiện một thay đổi.

~~~java
    interface DeploymentApi {
        ObservedDeployment get(String name);

        void setImage(String name, String image);

        void setConfigVersion(String name, String configVersion);

        void scale(String name, int replicas);
    }

    sealed interface Action
        permits SetImage, SetConfigVersion, ScaleReplicas {

        String description();

        void apply(DeploymentApi api, String name);
    }

    record SetImage(String value) implements Action {
        @Override
        public String description() {
            return "Set image to " + value;
        }

        @Override
        public void apply(DeploymentApi api, String name) {
            api.setImage(name, value);
        }
    }

    record SetConfigVersion(String value) implements Action {
        @Override
        public String description() {
            return "Set config version to " + value;
        }

        @Override
        public void apply(DeploymentApi api, String name) {
            api.setConfigVersion(name, value);
        }
    }

    record ScaleReplicas(int value) implements Action {
        @Override
        public String description() {
            return "Scale replicas to " + value;
        }

        @Override
        public void apply(DeploymentApi api, String name) {
            api.scale(name, value);
        }
    }
~~~

DeploymentApi là ranh giới giữa logic đối soát và hệ thống bên ngoài. Trong lab, ta dùng implementation trong bộ nhớ. Trong ứng dụng thật, adapter có thể gọi Kubernetes API, cloud API hoặc một service quản lý deployment.

### 6.1. Vì sao không gọi API trong planner?

Planner cần có thể chạy lặp lại với cùng input và cho cùng plan. Nếu planner vừa so sánh vừa ghi resource, test sẽ khó cô lập và việc xem trước thay đổi có thể gây side effect.

Tách planner giúp ta:

- Unit test diff mà không cần cluster.
- Hiển thị plan trước khi apply.
- So sánh plan giữa hai phiên bản policy.
- Thêm logging và approval ở ranh giới thực thi.
- Thử nhiều adapter mà không đổi logic quyết định.

## 7. Bước 3 — Viết planner thuần

Planner nhận desired state và observed state, rồi trả danh sách action theo thứ tự xác định.

~~~java
    static List<Action> plan(
        DesiredDeployment desired,
        ObservedDeployment actual
    ) {
        if (!desired.name().equals(actual.name())) {
            throw new IllegalArgumentException("deployment name mismatch");
        }

        List<Action> actions = new ArrayList<>();

        if (!desired.image().equals(actual.image())) {
            actions.add(new SetImage(desired.image()));
        }

        if (!desired.configVersion().equals(actual.configVersion())) {
            actions.add(new SetConfigVersion(desired.configVersion()));
        }

        if (desired.replicas() != actual.replicas()) {
            actions.add(new ScaleReplicas(desired.replicas()));
        }

        return List.copyOf(actions);
    }
~~~

Plan có thứ tự ổn định: image, config version, rồi replica count. Trong lab, thứ tự này chỉ nhằm giúp output và test xác định. Hệ thống thật cần chọn thứ tự theo rollout strategy, availability, quota và dependency giữa các field.

### 7.1. Kiểm tra tính thuần

Planner không sửa desired, không sửa actual, không gọi API và không đọc clock. Với cùng hai record, nó luôn tạo cùng danh sách action.

Đây là thuộc tính có thể kiểm thử:

~~~java
List<Action> first = plan(desired, actual);
List<Action> second = plan(desired, actual);

if (!first.equals(second)) {
    throw new AssertionError("planner must be deterministic");
}
~~~

### 7.2. Vì sao trả về immutable list?

List.copyOf ngăn caller sửa plan sau khi được tạo. Điều này giúp plan trở thành một artifact rõ ràng có thể log, review hoặc so sánh.

## 8. Bước 4 — Mô phỏng API có thể thay đổi trạng thái

Tạo một implementation đơn giản lưu observed state trong bộ nhớ. Mỗi lần cập nhật spec, generation tăng. Readiness không tự tăng ngay vì controller cần thời gian xử lý.

~~~java
    static final class InMemoryDeploymentApi implements DeploymentApi {
        private ObservedDeployment state;
        private boolean failNextScale;

        InMemoryDeploymentApi(ObservedDeployment initial) {
            this.state = Objects.requireNonNull(initial);
        }

        @Override
        public ObservedDeployment get(String name) {
            checkName(name);
            return state;
        }

        @Override
        public void setImage(String name, String image) {
            checkName(name);
            if (state.image().equals(image)) {
                return;
            }

            state = new ObservedDeployment(
                state.name(),
                state.replicas(),
                image,
                state.configVersion(),
                0,
                state.generation() + 1,
                state.observedGeneration()
            );
        }

        @Override
        public void setConfigVersion(String name, String configVersion) {
            checkName(name);
            if (state.configVersion().equals(configVersion)) {
                return;
            }

            state = new ObservedDeployment(
                state.name(),
                state.replicas(),
                state.image(),
                configVersion,
                0,
                state.generation() + 1,
                state.observedGeneration()
            );
        }

        @Override
        public void scale(String name, int replicas) {
            checkName(name);

            if (failNextScale) {
                failNextScale = false;
                throw new IllegalStateException("simulated API failure");
            }

            if (state.replicas() == replicas) {
                return;
            }

            int ready = Math.min(state.readyReplicas(), replicas);
            state = new ObservedDeployment(
                state.name(),
                replicas,
                state.image(),
                state.configVersion(),
                ready,
                state.generation() + 1,
                state.observedGeneration()
            );
        }

        void failNextScale() {
            failNextScale = true;
        }

        void markReady(int readyReplicas) {
            int ready = Math.min(readyReplicas, state.replicas());
            state = new ObservedDeployment(
                state.name(),
                state.replicas(),
                state.image(),
                state.configVersion(),
                ready,
                state.generation(),
                state.generation()
            );
        }

        private void checkName(String name) {
            if (!state.name().equals(name)) {
                throw new IllegalArgumentException("deployment not found");
            }
        }
    }
~~~

Khi image hoặc config đổi, lab đặt ready replicas về 0 để mô phỏng rollout cần khởi động lại. Đây là giả định đơn giản cho bài tập, không phải quy tắc chung của mọi orchestrator.

markReady mô phỏng controller bên dưới đã xử lý generation mới và báo replica sẵn sàng. Reconciler không gọi method này; đó là trách nhiệm của hệ thống quản lý workload.

Trong adapter giả lập, mỗi setter tạo một lần cập nhật spec và tăng generation. API thực tế có thể patch nhiều field trong một request để tránh tạo nhiều lần rollout; hãy chọn granularity theo contract và khả năng atomic update của nền tảng.

## 9. Bước 5 — Viết vòng reconcile

Vòng reconcile thực hiện bốn việc:

1. Đọc observed state.
2. Tính plan.
3. Thực hiện action cho đến khi hết hoặc gặp lỗi.
4. Đọc lại trạng thái và phân loại kết quả.

~~~java
    enum Status {
        CONVERGED,
        WAITING_FOR_CONTROLLER,
        PROGRESSING,
        RETRY_PENDING
    }

    record Result(
        Status status,
        List<Action> actions,
        ObservedDeployment observed,
        String detail
    ) {
        Result {
            actions = List.copyOf(actions);
        }
    }

    static boolean specMatches(
        DesiredDeployment desired,
        ObservedDeployment actual
    ) {
        return desired.name().equals(actual.name())
            && desired.replicas() == actual.replicas()
            && desired.image().equals(actual.image())
            && desired.configVersion().equals(actual.configVersion());
    }

    static Result reconcile(
        DesiredDeployment desired,
        DeploymentApi api
    ) {
        ObservedDeployment before = api.get(desired.name());
        List<Action> actions = plan(desired, before);

        String failure = null;

        for (Action action : actions) {
            try {
                action.apply(api, desired.name());
            } catch (RuntimeException exception) {
                failure = action.description()
                    + " failed: "
                    + exception.getClass().getSimpleName();
                break;
            }
        }

        ObservedDeployment after = api.get(desired.name());

        if (failure != null) {
            return new Result(
                Status.RETRY_PENDING,
                actions,
                after,
                failure
            );
        }

        if (!specMatches(desired, after)) {
            return new Result(
                Status.PROGRESSING,
                actions,
                after,
                "Observed spec still differs from desired spec"
            );
        }

        boolean generationObserved =
            after.observedGeneration() >= after.generation();

        boolean replicasReady =
            after.readyReplicas() >= desired.replicas();

        if (!generationObserved || !replicasReady) {
            return new Result(
                Status.WAITING_FOR_CONTROLLER,
                actions,
                after,
                "Spec matches; waiting for generation and readiness"
            );
        }

        return new Result(
            Status.CONVERGED,
            actions,
            after,
            "Desired spec and readiness are satisfied"
        );
    }
~~~

### 9.1. Ý nghĩa các trạng thái

| Status | Ý nghĩa |
|---|---|
| CONVERGED | Spec khớp, generation đã được quan sát và đủ replica Ready |
| WAITING_FOR_CONTROLLER | Spec đã khớp nhưng rollout/readiness chưa hoàn tất |
| PROGRESSING | Đã chạy action nhưng observed spec vẫn còn lệch |
| RETRY_PENDING | Một action thất bại; cần đọc lại và thử đối soát ở vòng sau |

Trong hệ thống thật, lỗi đọc state, lỗi authorization, resource không tồn tại và conflict version nên có error category riêng. Lab gom lỗi action vào RETRY_PENDING để tập trung vào hành vi retry.

Result.actions giữ danh sách action đã được lập kế hoạch. Khi kết quả là RETRY_PENDING, danh sách này không có nghĩa mọi action đều đã được áp dụng; cần xem observed state để xác định tiến độ thực tế.

### 9.2. Không phát lại plan cũ một cách mù quáng

Nếu một action thất bại giữa chừng, các action trước đó có thể đã thành công. Vòng tiếp theo phải gọi reconcile lại, đọc actual state mới và tạo plan mới.

Ví dụ image và config đã được cập nhật nhưng scale thất bại. Lần tiếp theo planner chỉ tạo ScaleReplicas(3). Đây là lý do state là nguồn sự thật; không cần lưu rồi replay nguyên danh sách action cũ.

## 10. Bước 6 — Chạy kịch bản hội tụ

Thêm method main sau vào cuối class:

~~~java
    static void printResult(String label, Result result) {
        System.out.println(label + ": " + result.status());

        if (result.actions().isEmpty()) {
            System.out.println("  No actions required");
        } else {
            result.actions().forEach(action ->
                System.out.println("  " + action.description())
            );
        }

        System.out.println("  " + result.detail());
    }

    public static void main(String[] args) {
        DesiredDeployment desired = new DesiredDeployment(
            "catalog-api",
            3,
            "catalog-api:2.4.1",
            "catalog-config-v8"
        );

        InMemoryDeploymentApi api = new InMemoryDeploymentApi(
            new ObservedDeployment(
                "catalog-api",
                2,
                "catalog-api:2.3.0",
                "catalog-config-v7",
                2,
                4,
                4
            )
        );

        Result first = reconcile(desired, api);
        printResult("Reconcile 1", first);

        api.markReady(3);

        Result second = reconcile(desired, api);
        printResult("Reconcile 2", second);

        Result third = reconcile(desired, api);
        printResult("Reconcile 3", third);

        if (first.status() != Status.WAITING_FOR_CONTROLLER) {
            throw new AssertionError("first reconcile should wait");
        }
        if (second.status() != Status.CONVERGED) {
            throw new AssertionError("second reconcile should converge");
        }
        if (!third.actions().isEmpty()) {
            throw new AssertionError("third reconcile should be a no-op");
        }
    }
}
~~~

Ghép các đoạn code trong bài theo thứ tự vào cùng file ReconcileLab.java, sau đó chạy:

~~~bash
javac ReconcileLab.java
java ReconcileLab
~~~

### 10.1. Output dự kiến

~~~text
Reconcile 1: WAITING_FOR_CONTROLLER
  Set image to catalog-api:2.4.1
  Set config version to catalog-config-v8
  Scale replicas to 3
  Spec matches; waiting for generation and readiness

Reconcile 2: CONVERGED
  No actions required
  Desired spec and readiness are satisfied

Reconcile 3: CONVERGED
  No actions required
  Desired spec and readiness are satisfied
~~~

Lần đầu, reconciler sửa ba field. Spec đã khớp nhưng readiness chưa đạt nên nó báo đang chờ. Sau khi mô phỏng controller báo ba replica Ready và observed generation cập nhật, lần thứ hai hội tụ. Lần thứ ba không tạo action nào.

## 11. Bước 7 — Mô phỏng lỗi giữa chừng và retry

Chạy kịch bản retry trong một method riêng. Đặt method này bên trong class ReconcileLab, trước dấu đóng class cuối cùng; có thể gọi demonstrateRetry() từ main hoặc một test. API giả lập sẽ cho hai action đầu thành công rồi cố ý làm action scale thất bại một lần.

~~~java
static void demonstrateRetry() {
    DesiredDeployment retryDesired = new DesiredDeployment(
        "catalog-api", 3, "catalog-api:2.4.1", "catalog-config-v8"
    );

    ObservedDeployment initialState = new ObservedDeployment(
        "catalog-api", 2, "catalog-api:2.3.0", "catalog-config-v7",
        2, 4, 4
    );

    InMemoryDeploymentApi flakyApi =
        new InMemoryDeploymentApi(initialState);

    flakyApi.failNextScale();

    Result failed = reconcile(retryDesired, flakyApi);
    if (failed.status() != Status.RETRY_PENDING) {
        throw new AssertionError("expected retry pending");
    }

    ObservedDeployment afterFailure = flakyApi.get("catalog-api");
    if (!afterFailure.image().equals("catalog-api:2.4.1")
        || !afterFailure.configVersion().equals("catalog-config-v8")
        || afterFailure.replicas() != 2) {
        throw new AssertionError("unexpected partial state");
    }

    List<Action> retryPlan = plan(retryDesired, afterFailure);
    if (retryPlan.size() != 1
        || !(retryPlan.get(0) instanceof ScaleReplicas scale)
        || scale.value() != 3) {
        throw new AssertionError("retry should only scale to 3");
    }

    Result retried = reconcile(retryDesired, flakyApi);
    if (retried.status() != Status.WAITING_FOR_CONTROLLER) {
        throw new AssertionError("expected to wait for readiness");
    }

    flakyApi.markReady(3);
    Result completed = reconcile(retryDesired, flakyApi);
    if (completed.status() != Status.CONVERGED) {
        throw new AssertionError("retry flow should converge");
    }
}
~~~

Giả sử image và config đã được cập nhật trước khi scale thất bại. Observed state lúc này có thể là:

| Field | Observed sau lỗi |
|---|---|
| Replicas | 2 |
| Image | catalog-api:2.4.1 |
| Config version | catalog-config-v8 |
| Ready replicas | 0 |

Planner chỉ tạo action scale lên 3 vì image và config đã đúng. Nếu scale thành công, spec khớp nhưng reconciler vẫn chờ controller báo readiness.

### 11.1. Bài kiểm tra

- Xác nhận lần đầu trả RETRY_PENDING.
- Xác nhận image và config đã được giữ lại.
- Xác nhận lần retry chỉ có ScaleReplicas.
- Xác nhận không có action nào tăng replica quá 3.
- Gọi reconcile thêm lần nữa sau khi markReady và xác nhận CONVERGED.

Không dùng lại plan cũ để chạy lại tất cả action. Luôn đọc observed state và tính diff mới.

## 12. Bước 8 — Viết test cho planner

Planner là hàm thuần nên có thể test độc lập, không cần DeploymentApi.

Các trường hợp tối thiểu:

| Test | Desired | Observed | Plan mong đợi |
|---|---|---|---|
| Đã khớp | Cùng spec | Cùng spec | Rỗng |
| Sai image | Image mới | Image cũ | SetImage |
| Sai config | Config mới | Config cũ | SetConfigVersion |
| Scale up | 3 | 2 | ScaleReplicas(3) |
| Scale down | 1 | 3 | ScaleReplicas(1) |
| Nhiều drift | Khác cả ba field | Spec cũ | Ba action theo thứ tự |
| Sai identity | Tên khác | Tên khác | Validation error |

Ví dụ test không dùng framework:

Nếu ghép test vào cùng file, đặt method này bên trong class ReconcileLab, trước dấu đóng class cuối cùng. Hoặc chuyển nó sang một test class riêng trong cùng package.

~~~java
static void testAlreadyConverged() {
    DesiredDeployment desired = new DesiredDeployment(
        "catalog-api", 2, "catalog-api:2.4.1", "cfg-v8"
    );

    ObservedDeployment actual = new ObservedDeployment(
        "catalog-api", 2, "catalog-api:2.4.1", "cfg-v8",
        2, 5, 5
    );

    if (!plan(desired, actual).isEmpty()) {
        throw new AssertionError("expected empty plan");
    }
}
~~~

Có thể gọi các test method từ main hoặc dùng JUnit trong project riêng.

## 13. Bước 9 — Kiểm thử tính idempotent

Tính idempotent của reconciler được thể hiện bằng việc chạy lại sau khi hội tụ không tạo thêm mutation.

Một test có thể:

1. Tạo actual state khác desired.
2. Reconcile để áp dụng thay đổi.
3. Mô phỏng controller hoàn tất readiness.
4. Reconcile lần nữa.
5. Ghi nhận số lần API write.
6. Reconcile lần thứ ba và xác nhận số write không tăng.

Không chỉ kiểm tra actions().isEmpty(). Trong hệ thống thật, adapter có thể vẫn gửi API update dù giá trị không đổi. Cần kiểm tra cả số lần ghi ở boundary và đảm bảo adapter bỏ qua no-op hoặc dùng patch semantics phù hợp.

### 13.1. Phân biệt idempotent state với idempotent side effect

set replicas = 3 có thể idempotent đối với spec. Nhưng nếu mỗi lần reconcile đều gửi notification “đã scale”, notification vẫn có thể lặp.

Các external effects như email, ticket, payment hoặc audit event cần idempotency key hoặc outbox/dedup riêng. Không suy ra chúng được bảo vệ chỉ vì resource spec hội tụ.

## 14. Bước 10 — Kiểm tra field ownership

Giả sử platform tự gắn annotation platform.example/managed-by hoặc cập nhật status. Reconciler của ứng dụng không sở hữu những field này.

Mở rộng model bằng một map metadata nếu muốn, nhưng cần chỉ rõ field nào thuộc desired contract và field nào chỉ là observed metadata.

Quy tắc thực hành:

- Planner chỉ tạo action cho field nó sở hữu.
- Adapter patch đúng field, không gửi lại toàn bộ object nếu có nguy cơ ghi đè field của controller khác.
- Khi gặp conflict do field manager khác, ghi nhận conflict và dừng hoặc chuyển theo policy.
- Không xóa field lạ chỉ vì nó không có trong desired object.
- Không đưa status/readiness vào desired spec trừ khi domain thực sự quản lý nó.

### 14.1. Thử thách mở rộng

Thêm một field ownerTeam do người dùng quản lý và một field lastObservedAt do controller quản lý.

- Desired state có thể chứa ownerTeam.
- Observed state có cả hai field.
- Reconciler chỉ được sửa ownerTeam.
- lastObservedAt không được tạo action dù giá trị khác.

Viết test chứng minh planner không cố gắng đồng bộ field ngoài quyền sở hữu.

## 15. Thử thách mở rộng: dry-run và approval

Thêm chế độ dryRun:

- Planner vẫn tạo plan.
- Reconciler trả về plan nhưng không gọi action.
- Output hiển thị field nào sẽ thay đổi.
- Không tăng generation hoặc thay đổi observed state.

Tiếp theo, thêm approval token hoặc boolean trong lab để chỉ cho phép apply khi plan đã được chấp thuận. Trong hệ thống thật, approval phải gắn với plan digest/version; nếu desired state thay đổi sau approval, cần tính lại plan và yêu cầu duyệt lại.

## 16. Thử thách mở rộng: optimistic concurrency

Giữa lúc đọc observed state và apply action, một controller khác có thể cập nhật resource. Khi đó, plan được tạo từ snapshot cũ.

Mô phỏng bằng generation:

1. Đọc generation = 7.
2. Một writer khác cập nhật resource thành generation = 8.
3. Reconciler gửi patch dựa trên generation 7.
4. API trả conflict.
5. Reconciler đọc lại state mới và tính plan mới.

Trong hệ thống thật, dùng resource version, ETag hoặc compare-and-set token theo API. Không ghi đè mù một thay đổi mới hơn.

## 17. Thử thách mở rộng: resource chưa tồn tại và resource bị xóa

Lab hiện giả định Deployment đã tồn tại. Hãy mở rộng:

- Nếu chưa tồn tại, tạo resource từ desired state.
- Nếu resource bị xóa ngoài dự kiến, xác định controller có quyền recreate hay không.
- Nếu desired state yêu cầu replicas = 0, phân biệt scale-to-zero với xóa resource.
- Nếu desired state bị xóa khỏi registry, xác định garbage collection có được phép hay cần finalizer/approval.

Không phải mọi controller đều nên tự tạo lại mọi resource. Hành vi cần dựa trên ownership và lifecycle contract.

## 18. Quan sát và debug reconciler

Thêm log/metric có cấu trúc để biết mỗi vòng làm gì:

~~~text
reconcile_total{resource="catalog-api"}
reconcile_actions_total{action="set_image"}
reconcile_failures_total{reason="api_conflict"}
reconcile_duration_seconds
reconcile_waiting_for_readiness
~~~

Trong log, có thể ghi:

- Resource identity.
- Desired version hoặc digest.
- Observed generation.
- Action types.
- Result status.
- Error category.
- Correlation/reconcile ID.

Tránh đưa toàn bộ payload hoặc secret vào log. Metric label nên có cardinality thấp; không gắn ID duy nhất của mọi resource nếu số lượng lớn.

Khi reconciler không hội tụ, điều tra:

1. Desired state có ổn định không?
2. Actual state thay đổi bởi actor nào?
3. Có field ngoài ownership đang được so sánh?
4. API patch có bị conflict hoặc admission mutation?
5. Action có tạo side effect khiến diff lặp lại?
6. Controller có cập nhật observed generation không?
7. Readiness có thực sự đạt?
8. Retry/backoff có làm queue tăng?

## 19. Bài tập tổng hợp

Tự hoàn thành các yêu cầu sau trước khi xem phần gợi ý:

- [ ] Thêm validation cho image tag và config version.
- [ ] Planner không tạo action nếu field đã khớp.
- [ ] Plan có thứ tự xác định.
- [ ] Mỗi action dùng setter idempotent.
- [ ] Reconciler dừng khi action thất bại.
- [ ] Retry đọc observed state mới và tạo plan mới.
- [ ] Spec khớp nhưng chưa Ready phải trả trạng thái chờ.
- [ ] Chỉ CONVERGED khi generation đã được quan sát và đủ replica Ready.
- [ ] Reconcile lần thứ ba sau hội tụ không tạo action hoặc write mới.
- [ ] Field do controller khác sở hữu không bị sửa.
- [ ] Có test cho drift, partial failure, readiness và no-op.
- [ ] Có dry-run hiển thị plan mà không tạo side effect.

### 19.1. Tiêu chí hoàn thành

Bài lab đạt yêu cầu khi:

1. Cùng desired/observed input luôn tạo cùng plan.
2. Plan không thực hiện I/O.
3. Apply một phần rồi crash vẫn có thể tiếp tục an toàn.
4. Retry không nhân đôi replica hoặc external effect.
5. Reconciler phân biệt spec convergence với readiness.
6. Khi actual state bị drift, vòng tiếp theo phát hiện và tạo plan sửa.
7. Không ghi đè field ngoài ownership.
8. Có thể giải thích từng trạng thái kết quả bằng dữ liệu quan sát.

## 20. Gợi ý phân tích và đáp án

### 20.1. Vì sao planner phải thuần?

Planner là phần quyết định “cần làm gì”. Nếu nó gọi API, đọc clock hoặc sửa state, cùng input có thể tạo kết quả khác và khó test. Pure planner giúp deterministic plan, dry-run và review.

### 20.2. Vì sao phải đọc lại sau apply?

API có thể từ chối, chuẩn hóa hoặc cập nhật bất đồng bộ. Action được gửi thành công không chứng minh desired state đã được áp dụng. Read-after-write cho biết observed state thực tế tại thời điểm kiểm tra.

### 20.3. Vì sao readiness tách khỏi spec?

Spec mô tả yêu cầu. Readiness mô tả hệ thống đã thực hiện được yêu cầu chưa. Một Deployment có thể có replicas = 3 nhưng chỉ 2 pod Ready. Nếu chỉ so spec, reconciler báo hoàn tất quá sớm.

### 20.4. Vì sao retry phải tính diff mới?

Một phần action có thể đã thành công trước lỗi. Recompute từ actual state tránh chạy lại những thay đổi đã hoàn tất và giảm rủi ro lặp side effect.

### 20.5. Vì sao setter tốt hơn increment?

Setter mô tả trạng thái đích. Increment mô tả thao tác tương đối, dễ nhân đôi khi retry. Reconciler cần có thể chạy nhiều lần mà không làm state trôi xa khỏi desired.

## 21. Liên hệ với SQL, Java Stream, constraint và DSL

Bài lab mô phỏng controller nhưng nguyên tắc có thể áp dụng rộng hơn:

| Mô hình khai báo | Desired/observed tương ứng | Công việc của engine |
|---|---|---|
| SQL | Query intent và database state/statistics | Chọn access path và physical plan |
| Java Stream | Pipeline definition và source characteristics | Thực thi lazy operations |
| Constraint solving | Constraints/domains và search state | Propagate, branch, tìm nghiệm |
| Query/policy DSL | AST/spec và runtime context | Resolve, optimize, evaluate |
| Desired state | Manifest và actual resource | Diff, apply, reconcile |

Điểm chung là người dùng mô tả điều kiện hoặc kết quả. Engine chọn cách thực thi. Vì vậy, cần có cách quan sát plan, phân biệt ý định với state thực tế và xác định ai sở hữu từng phần.

## 22. Nguyên tắc ghi nhớ

Một reconciler tốt không phải là script chạy một lần để sửa vài field. Nó là vòng lặp có thể chạy lặp, đọc trạng thái hiện tại, tính chênh lệch, áp dụng các hành động an toàn và kiểm tra điều kiện hội tụ.

**Desired state là mục tiêu; observed state là bằng chứng; plan là quyết định; action là tác động; readiness là điều kiện hoàn tất.** Giữ các khái niệm này tách biệt, thiết kế action idempotent và luôn tính lại diff sau lỗi để hệ thống có thể tự phục hồi trước drift và retry.
