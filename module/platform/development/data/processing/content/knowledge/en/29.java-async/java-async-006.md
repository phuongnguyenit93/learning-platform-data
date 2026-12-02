# Tập hợp kết quả và xử lý lỗi khi nhiều tác vụ cùng chạy

Một pipeline **DATA_PROCESSING** cần đọc 12 phân vùng giao dịch, chuẩn hóa dữ liệu, kiểm tra các bản ghi, join danh mục sản phẩm rồi tổng hợp doanh thu theo ngày. Nếu xử lý từng phân vùng tuần tự, thời gian chờ I/O có thể lớn. Java cho phép chạy nhiều công việc độc lập cùng lúc bằng `ExecutorService` và `CompletableFuture`; tuy nhiên, khi công việc được phân tán thành nhiều tác vụ, câu hỏi quan trọng không chỉ là “chạy nhanh hơn bao nhiêu?” mà còn là:

- Làm thế nào biết **mọi tác vụ bắt buộc** đã hoàn tất và thu thập đúng kết quả?
- Nếu **một** tác vụ thất bại, các tác vụ khác vẫn chạy thì kết quả nào được phép công bố?
- Nếu một tác vụ **timeout** sau khi sink đã commit nhưng client chưa nhận phản hồi, retry có làm cộng tiền hai lần không?
- Có được chọn kết quả của tác vụ nhanh nhất, bỏ những tác vụ chậm, rồi gọi đó là thống kê cuối cùng?
- Làm thế nào giữ thứ tự kết quả, chặn việc khởi tạo quá nhiều tác vụ và tránh khóa nghẽn thread pool?

Những vấn đề ấy thuộc **fan-out/fan-in**: chia công việc thành các nhánh chạy đồng thời, sau đó **tập hợp kết quả, quyết định lỗi và commit** ở ranh giới được thiết kế rõ. Trong Java 17, `CompletableFuture.allOf`, `anyOf`, `thenCombine`, `thenCompose`, `handle`, `exceptionally` và các cơ chế timeout là những công cụ thiết yếu; nhưng **không API nào tự biến một tập kết quả trong RAM thành giao dịch nghiệp vụ đúng một lần**.

Bài thuộc chương **Java bất đồng bộ** của module **DATA_PROCESSING**. Các ví dụ đặt trong luồng chuẩn hóa, lọc, biến đổi, gom nhóm, join, tổng hợp bằng Java Collections và Stream API, đồng thời liên hệ tới batch, streaming, phân tán, state, cửa sổ thời gian, backpressure, retry và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Future` và `CompletableFuture`, trạng thái kết thúc **thành công/thất bại/hủy**, cùng việc blocking ở `get` hoặc `join`.
2. Thiết kế **fan-out/fan-in** bằng `supplyAsync`, `thenCombine`, `thenCompose` và `allOf`.
3. Biết `allOf` chỉ cung cấp **barrier hoàn tất**, không tự tạo `List<T>`, không tự khôi phục task lỗi và không tự commit kết quả.
4. Chọn đúng `handle`, `exceptionally`, `whenComplete`, `exceptionallyCompose` để biến lỗi thành outcome hoặc khôi phục có kiểm soát.
5. Hiểu `anyOf` là **kết quả hoàn tất đầu tiên (thành công hoặc thất bại)**, không phải thuật toán “lấy tác vụ thành công nhanh nhất”.
6. Xây dựng kết quả gộp có danh tính, thứ tự, khóa nghiệp vụ, **dedup** và quy tắc xử lý lỗi rõ ràng.
7. Phân biệt **fail toàn run**, **partial/provisional**, **skip**, **quarantine** và fallback; không biến lỗi nguồn thành số 0.
8. Thiết kế timeout, cancellation, retry có deadline, idempotency và quản lý vòng đời `ExecutorService`.
9. Giới hạn concurrency, queue depth, bytes in flight; nhận biết starvation/deadlock khi task chờ task khác trên cùng pool.
10. Viết chương trình Java 17 chạy được với ba phân vùng thành công, một tình huống phân vùng lỗi, và kiểm tra không công bố kết quả thiếu.
11. Áp dụng cho batch, streaming/window, phân tán, source offsets, checkpoint và sink transaction.
12. Thiết kế fault injection và đối soát kết quả khi thành công, timeout, retry, completion order thay đổi hoặc một nhánh thất bại.

## 2. Mô hình fan-out/fan-in trong pipeline

Thay vì một thread đợi từng I/O:

```text
Read partition 0 -> process 0 -> wait
Read partition 1 -> process 1 -> wait
Read partition 2 -> process 2 -> wait
MERGE -> publish
```

Ta có thể cho những tác vụ **độc lập** chạy đồng thời:

```mermaid
flowchart LR
    A[Run với source snapshot cố định] --> B[Phân vùng P0]
    A --> C[Phân vùng P1]
    A --> D[Phân vùng P2]
    B --> E[Future P0]
    C --> F[Future P1]
    D --> G[Future P2]
    E --> H[Barrier / collect outcomes]
    F --> H
    G --> H
    H --> I{Đủ mọi required unit?}
    I -->|YES| J[Dedup / join / aggregate]
    I -->|NO| K[BLOCK / retry / quarantine]
    J --> L[Validate + durable commit]
    L --> M[Publish result]
```

**Fan-out:** mỗi task nhận một phạm vi xác định, ví dụ `(partitionId,offsetStart,offsetEnd,sourceVersion)`. **Fan-in:** đợi và đánh giá mọi task bắt buộc, đối soát phạm vi, rồi merge **chỉ các kết quả thuộc committed/accepted attempt**.

Một kết quả `P0` đã xong sớm **không** có nghĩa báo cáo tổng của `P0+P1+P2` được phép mang trạng thái `FINAL`. Cần phân biệt **tiến độ bên trong** với **sản phẩm đã công bố**.

### 2.1. Ba cấp độ hoàn thành

| Cấp độ | Ví dụ | Ý nghĩa |
|---|---|---|
| Task completion | `future.isDone() == true` | Task kết thúc thành công, thất bại hoặc hủy |
| Run aggregation | Toàn bộ required outcomes có kết quả hợp lệ | Có đủ đầu vào để đối soát run |
| Publication completion | Output bền vững, quality gate PASS, pointer commit | Consumer được phép nhìn thấy version |

Một task `isDone()` có thể là **exceptional completion**. `allOf` hoàn thành exceptionally cũng là “done”, chứ không phải dữ liệu sẵn sàng. Và việc `allOf.join()` không ném exception **không** chứng minh nội dung nghiệp vụ đúng: vẫn phải kiểm tra uniqueness, currency, join cardinality, overflow, reference version và trạng thái source.

### 2.2. Khi nào được fan-out?

Fan-out phù hợp khi công việc có thể chạy độc lập:

- Đọc/parse các partition có ranh giới rõ;
- Tra cứu nhiều dịch vụ/nguồn tham chiếu không phụ thuộc lẫn nhau;
- Tạo partial `COUNT/SUM` theo partition và merge;
- Validate các phần của một source snapshot hữu hạn.

Không được mặc định song song hóa những thao tác có **phụ thuộc thứ tự**, shared mutable state hoặc ranh giới transaction bắt buộc. Ví dụ event `OrderCorrected` chỉ có ý nghĩa sau revision gốc; việc xử lý song song không theo khóa và thứ tự có thể tạo kết quả sai.

## 3. `CompletableFuture<T>` biểu diễn một kết quả sẽ có sau

Một `CompletableFuture<T>` có thể hoàn tất:

1. **Normally:** có giá trị `T` (có thể null nếu API cho phép).
2. **Exceptionally:** có exception làm nguyên nhân.
3. **Cancelled:** trạng thái hủy, cũng là dạng hoàn tất exceptional theo hợp đồng `CompletableFuture`.

Ví dụ:

```java
CompletableFuture<Long> f =
    CompletableFuture.supplyAsync(() -> expensiveRead());
```

`supplyAsync` nhận `Supplier<T>` trả giá trị. Với việc không truyền executor, mặc định các async methods sử dụng **ForkJoinPool.commonPool()** trong điều kiện triển khai thông thường (có cơ chế fallback khi parallelism thấp). Đối với pipeline cần giới hạn kết nối hoặc kiểm soát tải, **nên truyền executor có chủ đích**, không để mọi task tràn vào common pool.

### 3.1. Phân biệt `runAsync` và `supplyAsync`

| API | Lambda | Future kết quả |
|---|---|---|
| `CompletableFuture.runAsync(Runnable,executor)` | Không trả dữ liệu | `CompletableFuture<Void>` |
| `CompletableFuture.supplyAsync(Supplier<T>,executor)` | Trả dữ liệu `T` | `CompletableFuture<T>` |

Nếu task cần tạo partial aggregate hoặc dữ liệu join, `supplyAsync` thường rõ hơn việc viết vào một `List` global rồi trả `Void`.

### 3.2. Không lấy `isDone` để quyết định thành công

```java
if (future.isDone()) {
    // Không suy ra future đã thành công!
}
```

`isDone()` trả true cho cả normal, exceptional và cancelled. Nếu cần kiểm tra tình trạng, có thể dùng `isCompletedExceptionally()`/`isCancelled()`; nhưng cách tốt nhất để lập quyết định nghiệp vụ thường là **thu outcome có kiểu rõ** thay vì đọc nhiều cờ rồi gọi `get` ở các thời điểm khác nhau.

### 3.3. `get` và `join`

```java
T a = future.get();  // Checked: InterruptedException, ExecutionException.
T b = future.join(); // Unchecked: CompletionException hoặc CancellationException.
```

`get()` có thể bị ngắt, và nguyên nhân lỗi của task thường được bọc trong `ExecutionException`. `join()` thuận tiện trong composition nhưng khi future kết thúc exceptionally, thường ném `CompletionException` bao nguyên nhân; canceled future có thể ném `CancellationException`.

**Điều quan trọng:** cả `get` và `join` có thể **block thread hiện tại** nếu future chưa hoàn tất. Đừng gọi `join` bên trong chính một task đang chiếm thread trong pool nhỏ để đợi một task khác còn đang nằm trong queue cùng pool: có nguy cơ starvation/deadlock.

## 4. Xác định các phụ thuộc: `thenApply`, `thenCombine`, `thenCompose`

Ba họ API giải quyết ba kiểu quan hệ khác nhau.

### 4.1. `thenApply`: biến đổi kết quả một task

```java
CompletableFuture<RawPartition> rawFuture =
        CompletableFuture.supplyAsync(
                () -> readPartition(partitionId), ioExecutor);

CompletableFuture<ValidatedPartition> validated =
        rawFuture.thenApply(AsyncLesson::validateAndNormalize);
```

`thenApply` dùng kết quả sẵn có để tính một giá trị mới. Hàm non-async **có thể thực thi trên thread hoàn tất stage trước hoặc thread gọi phương thức**, tùy completion timing; không dựa vào thread cụ thể. Nếu bước CPU nặng, cân nhắc `thenApplyAsync(function,cpuExecutor)` để kiểm soát tài nguyên rõ ràng.

### 4.2. `thenCombine`: hai việc độc lập, cần cả hai

```java
CompletableFuture<Orders> ordersFuture =
        CompletableFuture.supplyAsync(
                () -> readOrders(), ioExecutor);
CompletableFuture<Products> productsFuture =
        CompletableFuture.supplyAsync(
                () -> readProductReference(), ioExecutor);

CompletableFuture<EnrichedOrders> enriched =
        ordersFuture.thenCombine(productsFuture,
                (orders, products) -> join(orders, products));
```

Hai future được khởi chạy độc lập. Callback combine chỉ có thể tạo result bình thường khi **cả hai đều thành công**. Nếu một nhánh lỗi, resulting stage kết thúc exceptionally theo quy tắc composition; không tự tạo một bảng sản phẩm rỗng để “cho job chạy tiếp”.

### 4.3. `thenCompose`: việc sau phụ thuộc giá trị của việc trước

```java
CompletableFuture<Order> orderFuture = fetchOrder(orderId);
CompletableFuture<Payment> paymentFuture =
        orderFuture.thenCompose(
                order -> fetchPaymentFor(order.paymentId()));
```

Hàm tiếp theo trả một `CompletableFuture<Payment>`; `thenCompose` làm phẳng tương đương `flatMap` cho future. Nếu viết `thenApply(order -> fetchPaymentFor(...))`, bạn sẽ nhận `CompletableFuture<CompletableFuture<Payment>>`, thường không đúng cấu trúc cần dùng.

### 4.4. Bảng lựa chọn

| Quan hệ | API | Giá trị |
|---|---|---|
| A → tính B đồng bộ từ A | `thenApply` | `CompletableFuture<B>` |
| A → tạo future B phụ thuộc A | `thenCompose` | `CompletableFuture<B>` |
| A và B độc lập → ghép khi cả hai xong | `thenCombine` | `CompletableFuture<C>` |
| N future độc lập → barrier hoàn tất | `allOf` | `CompletableFuture<Void>` |
| N future → lấy kết quả của một future hoàn tất sớm | `anyOf` | `CompletableFuture<Object>` |

Các đoạn ngắn trong mục 4 là **mã minh họa về API**; các kiểu như `Orders`, `Payment`, `AsyncLesson` và methods fetch/join cần do ứng dụng định nghĩa. Mục 14 có chương trình Java 17 chạy được độc lập.

## 5. `allOf`: barrier, **không** phải List kết quả

Giả sử đã có ba future:

```java
List<CompletableFuture<PartitionResult>> futures =
        List.of(future0, future1, future2);

CompletableFuture<Void> barrier = CompletableFuture.allOf(
        futures.toArray(CompletableFuture<?>[]::new));

barrier.join(); // Có thể ném CompletionException.
```

Điểm cần hiểu:

- `allOf` trả `CompletableFuture<Void>`, không phải `CompletableFuture<List<PartitionResult>>`.
- Future từ `allOf` hoàn tất khi **tất cả future thành phần hoàn tất**, dù bình thường hay exceptional. Nếu một hoặc nhiều future lỗi, barrier hoàn tất exceptionally.
- `allOf` **không tự hủy** các future khác khi một future lỗi.
- `allOf` trên mảng rỗng trả một future hoàn tất bình thường; tuy nhiên một run có **0 required partitions** không mặc nhiên là dữ liệu hợp lệ, phải dựa vào source scope contract.
- Sau barrier thành công, có thể lấy từng kết quả bằng `join` mà **không phải chờ thêm** cho các future thành phần. Nhưng không được bỏ qua ngoại lệ/barrier state.

### 5.1. Thu danh sách kết quả sau barrier

```java
CompletableFuture<List<PartitionResult>> gathered =
        CompletableFuture.allOf(
                futures.toArray(CompletableFuture<?>[]::new))
        .thenApply(ignored -> futures.stream()
                .map(CompletableFuture::join)
                .toList());
```

`thenApply` chỉ chạy bình thường nếu barrier đã thành công. `List` nhận được theo **thứ tự của danh sách futures đầu vào**, không phải thứ tự tác vụ hoàn thành.

**Không viết:**

```java
// KHÔNG TỐT: gọi join lần lượt khi mới submit,
// khiến thread điều phối bị block và che mất lỗi tổ hợp.
for (CompletableFuture<PartitionResult> f : futures) {
    results.add(f.join());
}
```

Đoạn này không nhất thiết làm các task ngừng chạy song song vì futures đã submit, nhưng thread điều phối block theo từng vị trí và thường khó thiết kế timeout/tổng hợp nhiều lỗi hơn. `allOf` hoặc thu kết quả qua completion callbacks thể hiện rõ barrier.

### 5.2. `allOf` không tự giữ mọi nguyên nhân lỗi

Nếu P0 lỗi do schema và P2 lỗi do timeout, `barrier.join()` chỉ ném một exception được chọn theo quy tắc của implementation/hợp đồng, không tạo cho bạn một báo cáo lỗi đầy đủ từng partition. Muốn liệt kê **mọi** failure, hãy giữ future riêng, chuyển từng future thành **outcome** trước khi tập hợp.

## 6. Thu cả thành công và thất bại: dùng `handle` để biến mỗi future thành outcome

Mô hình phù hợp cho một batch cần đối soát toàn bộ:

```text
CompletableFuture<PartitionResult>
  --handle--> CompletableFuture<TaskOutcome>

Mọi TaskOutcome đều được hoàn tất bình thường:
  SUCCESS(partitionId,result)
  FAILURE(partitionId,error)

allOf(outcomeFutures)
  -> List<TaskOutcome> theo partitionId
  -> kiểm tra đủ expected
  -> nếu có required failure: BLOCK/RETRY
  -> nếu đủ success: merge, verify, publish
```

Ví dụ ngắn:

```java
CompletableFuture<TaskOutcome> monitored =
        rawFuture.handle((result, throwable) -> {
            if (throwable != null) {
                return TaskOutcome.failure(
                        partitionId, unwrap(throwable));
            }
            return TaskOutcome.success(partitionId, result);
        });
```

Trong demo đầy đủ, `TaskOutcome` có kiểu cụ thể, `unwrap` là hàm lấy nguyên nhân lỗi khỏi `CompletionException`/`ExecutionException`. Khi `handle` không ném lỗi, `monitored` hoàn tất bình thường ngay cả khi `rawFuture` thất bại; vì thế một barrier trên các future đã chuyển outcome có thể chờ tất cả mà **không short-circuit mất thông tin lỗi**.

### 6.1. Điều kiện của outcome đáng tin

Mỗi outcome nên có:

```text
runId
partitionId / workUnitId
attemptId
sourceSnapshot / offsetRange
status = SUCCESS | FAILED | CANCELLED | TIMED_OUT
result hoặc errorCode/cause (không trộn mơ hồ)
startedAt / completedAt (nếu cần)
commitStatus tách riêng task completion
```

Một task có `SUCCESS` nhưng trả source scope khác hoặc version mapping khác cũng phải **bị từ chối khi validate**. Kết quả type-safe chưa thay được metadata/provenance.

### 6.2. Khi fallback được phép

Giả sử đọc metadata tùy chọn từ một API phụ, và business contract cho phép dùng cache đã được chốt:

```java
CompletableFuture<Reference> reference =
        fetchReferenceAsync()
            .exceptionally(error -> cachedReferenceAtApprovedVersion);
```

Nếu cache là **đúng phiên bản** và có provenance thì fallback có thể hợp lệ. Nếu nhánh thất bại là **required sales partition** và ta thay bằng `List.of()`, báo cáo tổng sẽ thiếu tiền. Việc lấp lỗi bằng giá trị rỗng **không** được xem là recovery thành công nếu hợp đồng yêu cầu completeness.

### 6.3. Nhiều lỗi cùng xảy ra

Khi collect outcomes, bạn có thể phân loại:

| Lỗi P0 | Lỗi P1 | Hành động |
|---|---|---|
| Không | Không | Merge/validate |
| Schema không hợp lệ | Không | STOP hoặc quarantine đúng policy; chưa FINAL |
| Timeout nguồn | Không | Retry bounded, giữ phạm vi chưa hoàn tất |
| Timeout nguồn | Quota exhausted | Backoff, áp backpressure, có thể BLOCK |
| Dữ liệu tham chiếu thiếu | Partition hợp lệ | Không tự sinh join fallback sai |
| Không | Hủy theo deadline | Run chưa có đủ bằng chứng để FINAL |

Tùy nghiệp vụ, các nhánh **optional** có thể cho phép PROVISIONAL. Nhưng trạng thái output phải nói rõ `missingPartitions`, nguồn/độ đầy đủ, và được consumer chấp nhận. **Không tự đổi một required failure thành success với số 0** chỉ để barrier không ném exception.

## 7. `anyOf`, “race” và vấn đề tác vụ đầu tiên hoàn tất

`CompletableFuture.anyOf(f0,f1,...)` hoàn tất cùng trạng thái/giá trị của **một future hoàn tất đầu tiên**. Future nhanh nhất có thể hoàn tất **thất bại**, không phải thành công.

```java
CompletableFuture<Object> first =
        CompletableFuture.anyOf(primary, secondary);
```

Cần nhớ:

- Kiểu result là `Object` vì các future có thể khác kiểu; caller cần mô hình kiểu/cast an toàn.
- Nếu future đầu tiên thất bại, `first` cũng thất bại; nó **không đợi** future còn lại thành công.
- `anyOf` không tự hủy các future thua cuộc; network calls khác vẫn có thể chạy và gây side effect.
- Với **mảng rỗng**, `anyOf` trả một future chưa hoàn tất (không phải một result rỗng đã xong).
- Tính “đầu tiên” dựa vào thời điểm hoàn tất quan sát được, **không** phải event time hoặc thứ tự business key.

### 7.1. Khi `anyOf` phù hợp

Một trường hợp có thể hợp lý là **hedged read**: đọc cùng một snapshot bất biến từ hai replica tương đương, lấy response đầu tiên hợp lệ theo policy và đóng/gỡ yêu cầu dư theo client protocol. Tuy nhiên, nếu replica khác version hoặc dữ liệu chưa cùng consistency contract, “nhanh nhất” có thể là snapshot cũ hoặc sai.

### 7.2. Khi `anyOf` không phù hợp

Nếu P0, P1, P2 **mỗi phân vùng giữ một phần giao dịch khác nhau**, chọn kết quả đầu tiên hoàn tất sẽ làm mất dữ liệu của các phân vùng còn lại. `anyOf` không thay `allOf` đối với fan-in của các **required** partial aggregates.

### 7.3. “First successful” không phải `anyOf` mặc định

Nếu cần **first successful result**, phải xây cơ chế bỏ qua những exceptional completions trước, tiếp tục đợi các ứng viên còn lại, tổng hợp failure nếu tất cả lỗi, và quyết định timeout/cancellation cho các task thua. Cách dễ nhất cho một số nhu cầu là chờ các outcome, sau đó chọn theo quy tắc đã định; nếu ưu tiên latency phải xây state machine riêng hoặc dùng library có contract rõ. Không tự suy `anyOf` đã có semantics “first successful”.

## 8. Phân biệt `exceptionally`, `handle` và `whenComplete`

Ba phương thức dễ bị nhầm vì đều có thể liên quan tới lỗi.

| Phương thức | Chạy lúc bình thường? | Chạy lúc lỗi? | Có thể đổi kết quả? | Vai trò phù hợp |
|---|---|---|---|---|
| `exceptionally(fn)` | Không | Có | Có: tạo giá trị fallback | Khôi phục lỗi bằng một giá trị thay thế hợp lệ |
| `handle((value,error) -> ...)` | Có | Có | Có: trả kiểu kết quả mới | Chuyển sang typed outcome / thống kê lỗi |
| `whenComplete((value,error) -> ...)` | Có | Có | Không phải phép chuyển giá trị của stage gốc | Ghi nhận/cleanup/observability |
| `exceptionallyCompose(fn)` | Không | Có | Có: nối sang một future fallback | Recovery bất đồng bộ |

### 8.1. `exceptionally`: chỉ chạy khi stage lỗi

```java
CompletableFuture<Reference> future =
        fetchRemoteReference()
        .exceptionally(error -> approvedSnapshotCache);
```

Nếu remote thành công, giữ kết quả remote. Nếu remote thất bại, tạo fallback `approvedSnapshotCache`.

**Điều kiện:** fallback phải thật sự tương đương theo hợp đồng. Đừng viết:

```java
// SAI nếu salesPartition là nguồn bắt buộc:
CompletableFuture<List<Sale>> sales =
        loadRequiredSalesAsync()
        .exceptionally(error -> List.of());
```

Đoạn này biến sự cố đọc nguồn thành dữ liệu rỗng như thể **không có giao dịch**, khiến tổng doanh thu sai mà downstream không biết.

### 8.2. `handle`: luôn nhận cả giá trị và lỗi

```java
CompletableFuture<Outcome> outcome =
        requiredPartition.handle((value, error) ->
                error == null
                    ? Outcome.success(value)
                    : Outcome.failure(unwrap(error)));
```

Tốt để thu đủ kết quả và lỗi của mọi task. Tuy nhiên nếu chính `handle` ném exception, future trả về vẫn có thể kết thúc exceptionally. Cần giữ callback đơn giản và không tạo side effect ngoài không kiểm soát.

### 8.3. `whenComplete`: dùng để quan sát, không mặc định recovery

```java
CompletableFuture<PartitionResult> observed =
        requiredPartition.whenComplete((value, error) -> {
            // Ghi telemetry có kiểm soát.
            if (error != null) {
                logFailureCode(error);
            }
        });
```

`whenComplete` thường **chuyển tiếp** result/exception gốc. Nếu callback quan sát cũng ném lỗi, resulting stage có quy tắc ưu tiên lỗi của `whenComplete`; không dùng callback quan sát làm giao thức phục hồi. Tránh gọi remote logger chậm hay synchronous database write trong callback vì có thể kéo dài completion path và làm nghẽn executor.

### 8.4. `exceptionallyCompose`: khôi phục bằng một future khác

```java
CompletableFuture<Reference> reference =
        fetchFromPrimary()
        .exceptionallyCompose(error -> fetchFromReplica());
```

`exceptionallyCompose` có trong Java 17, cho phép fallback bất đồng bộ mà không tạo nested future. Nhưng fallback chỉ hợp lệ nếu replica có **đúng snapshot/version/quyền dữ liệu** và không tạo effect trùng. Với lỗi có tính permanent như invalid schema, không mặc định thử các nguồn khác rồi nuốt lỗi.

### 8.5. Lỗi bị bọc nhiều lớp

Khi stage lỗi, `join()` có thể ném `CompletionException`. `get()` có thể ném `ExecutionException`. Để phân loại:

```java
static Throwable unwrap(Throwable failure) {
    Throwable current = failure;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

Không phải mọi wrapper đều là `CompletionException`: ứng dụng có thể có exception nghiệp vụ với cause; không tự lột bỏ vô hạn tất cả exception nếu điều đó làm mất `errorCode`/context quan trọng. Khi hiển thị lỗi cho người dùng, log/correlation ID phù hợp; tránh leak payload nhạy cảm qua exception message.

## 9. Phân loại lỗi theo khả năng khôi phục

Không phải mọi exception đều đáng retry. Cần tách **lỗi dữ liệu**, **lỗi hạ tầng tạm thời**, **lỗi code** và **lỗi không rõ đã commit**.

| Loại | Ví dụ | Chính sách thông thường |
|---|---|---|
| Permanent data error | Record thiếu event ID, sai schema | STOP/QUARANTINE theo contract; không retry vô hạn |
| Semantic conflict | Hai payload khác nhau cùng event ID | STOP và điều tra; không lấy kết quả bất kỳ |
| Transient network error | 503, reset connection, rate limit | Retry có giới hạn, backoff+jitter |
| Resource overload | Executor queue đầy, downstream throttle | Backpressure, giảm concurrency, giới hạn retry |
| Timeout đọc nguồn | Nguồn không phản hồi đúng deadline | Phân loại unknown/incomplete, retry có budget |
| Timeout **sau** sink write | Commit có thể đã xảy ra nhưng mất ACK | **Tra idempotency key/commit marker**, không ghi lại mù |
| Cancellation | User hủy job hoặc deadline hết | Dừng cấp task mới, cleanup/đợi task đang chạy theo policy |
| Programming bug | Null bất ngờ, invariant fail | STOP, quan sát/khắc phục; không biến thành dữ liệu rỗng |
| Quarantine sink lỗi | Không thể lưu record bị loại một cách bền vững | Không ACK như đã xử lý; BLOCK/retry |
| Join reference unavailable | Snapshot tham chiếu bắt buộc không có | BLOCK hoặc fallback đúng version nếu policy cho phép |

### 9.1. Fail whole-run, best-effort và partial output

Với một job báo cáo tài chính cần **12/12 phân vùng**, bất kỳ phân vùng required nào thiếu đều khiến trạng thái `FINAL` không hợp lệ. Có thể vẫn giữ partial results trong staging để khôi phục, nhưng **không** để dashboard đọc như báo cáo cuối.

Với dashboard telemetry được phép best-effort, hệ có thể xuất `PROVISIONAL` khi chỉ có 11/12 phân vùng, nhưng phải mang metadata:

```text
datasetId        = telemetry-hourly
runId            = run-20261129-10
expectedUnits    = 12
completedUnits   = 11
missingUnits     = [P7]
visibility       = PROVISIONAL
dataQuality      = PARTIAL
revision         = 2
publishedAt      = ...
```

**Mức độ hoàn tất là một phần của hợp đồng xuất bản.** Không coi `Optional.empty()` của một phân vùng required là “0 contribution” nếu chưa có bằng chứng đơn vị đó thực sự không có record.

### 9.2. Fail-fast và wait-all là hai mục tiêu khác nhau

- **Fail-fast notification:** nhận ra sớm lỗi nghiêm trọng, dừng cấp thêm task và báo người điều phối.
- **Wait-all cleanup/barrier:** đảm bảo các task đã được khởi chạy đi tới trạng thái xác định để thu lỗi, giải phóng tài nguyên và không còn ghi sink ngầm sau khi run bị tuyên bố kết thúc.

`CompletableFuture.allOf` thích hợp cho barrier vì nó đợi tất cả complete. Nếu cần fail-fast, phải bổ sung cơ chế báo lỗi và ngừng scheduling; nhưng **không** được mặc định `cancel` đã thực sự ngắt mọi network request hoặc rollback side effect. Trong hệ có sink ngoài, cần cleanup/commit protocol độc lập.

## 10. Deadline, timeout và hủy tác vụ

Một batch có 20 shard; 19 shard xong trong 2 giây, một shard treo 5 phút. Nếu dùng `allOf.join()` không giới hạn, thread điều phối có thể chờ không kết thúc.

Java 17 có:

```java
future.orTimeout(2, TimeUnit.SECONDS);
future.completeOnTimeout(fallbackValue, 2, TimeUnit.SECONDS);
future.get(2, TimeUnit.SECONDS);
```

**Những phương thức này khác nhau rất quan trọng.**

| API | Tác dụng | Lưu ý |
|---|---|---|
| `get(timeout,unit)` | Chỉ giới hạn **thời gian thread gọi chờ** | Future/task có thể vẫn chạy |
| `orTimeout(timeout,unit)` | Hoàn tất **future đó** exceptionally với `TimeoutException` nếu chưa xong | Không bảo đảm ngắt/đóng I/O phía dưới |
| `completeOnTimeout(value,timeout,unit)` | Hoàn tất future bằng fallback nếu hết hạn | Fallback phải hợp đồng cho phép; task nền có thể tiếp tục |
| `cancel(true)` với `CompletableFuture` | Đánh dấu future bị hủy nếu còn chưa hoàn tất | `mayInterruptIfRunning` không có hiệu lực interrupt task tương đương như nhiều người nghĩ |
| Client socket/request timeout | Giới hạn một thao tác I/O thực tế | Phải được cấu hình ở client/transport |
| Run deadline | Giới hạn tổng công việc theo thời gian | Cần ngừng scheduling, cleanup, kiểm tra commit |

### 10.1. Timeout của future **không** tự dừng việc đang chạy

Nếu thực hiện:

```java
CompletableFuture<Output> f = CompletableFuture.supplyAsync(
        () -> writeToDatabase(), executor);

f.orTimeout(1, TimeUnit.SECONDS);
```

Sau 1 giây, `f` có thể hoàn tất bằng lỗi timeout. **Không được suy ra database write đã dừng**. Task nền có thể đang gửi/đợi phản hồi và thậm chí commit thành công sau đó. Khi retry, phải dùng `idempotencyKey` hoặc truy vấn trạng thái giao dịch; không gửi thêm effect mới với khóa khác chỉ vì `f` timeout.

### 10.2. `orTimeout` và `completeOnTimeout` sửa chính CompletableFuture được gọi

Hai API **trả về chính `CompletableFuture` đã được cấu hình** theo mô tả JDK; chúng không phải lúc nào cũng tạo một wrapper độc lập bảo vệ upstream. Nếu nhiều consumer dùng cùng future, gắn timeout vào nó có thể tác động các consumer khác. Khi cần timeout theo **riêng một nhánh quan sát**, thiết kế future phụ/dependent có chủ ý và hiểu cancellation propagation.

### 10.3. Hủy không phải rollback

Một user nhấn “Hủy job”:

```text
Cancellation requested
  -> Stop submitting new tasks
  -> Signal cooperative cancellation / close transport when supported
  -> Wait/cancel pending work according to policy
  -> Identify committed vs unknown effects
  -> Decide rollback/compensation or keep committed prefix
  -> Never publish incomplete run as FINAL
```

`CompletableFuture.cancel(true)` không mang ý nghĩa “interrupt chính thread thực thi” như cách một số `FutureTask` trong `ExecutorService` có thể xử lý. Phải dựa vào tài liệu executor/client đang dùng để ngừng công việc vật lý và phân biệt **task cancellation** với **transaction rollback**.

### 10.4. Ngân sách thời gian nhiều tầng

Giả sử run deadline 30 giây, I/O timeout mỗi attempt 5 giây, retry tối đa 2 lần. Cần chặn retry khi thời gian còn lại không đủ, không cộng ba lần timeout mà vượt deadline. Dùng **monotonic time** (`System.nanoTime()` cho khoảng thời gian trong một JVM) khi đo thời hạn; không lấy `Instant.now()` thay cho elapsed time trong logic bị ảnh hưởng bởi clock adjustment.

### 10.5. Xử lý interrupt đúng

Với blocking `Future.get` hoặc `awaitTermination`, nếu nhận `InterruptedException`:

```java
try {
    value = future.get();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Run interrupted", e);
}
```

Đây là mẫu khôi phục cờ interrupt khi lớp hiện tại không muốn khai báo `throws InterruptedException`. Khi method có quyền truyền exception lên caller, có thể ném tiếp nguyên `InterruptedException` theo contract. **Không nuốt interrupt** rồi tiếp tục coi run đã hoàn tất.

## 11. Giới hạn concurrency và queue: bất đồng bộ không có nghĩa vô hạn

Một anti-pattern:

```java
// KHÔNG NÊN với nguồn vô hạn/khối lượng rất lớn:
List<CompletableFuture<Output>> all = events.stream()
        .map(e -> CompletableFuture.supplyAsync(
                () -> callExternalService(e)))
        .toList();
```

Nếu tạo một `CompletableFuture`, closure và request cho **mỗi event** rồi chờ ở cuối, hàng triệu future có thể nằm trong queue hoặc treo ở sink. `Executors.newFixedThreadPool(n)` giới hạn số **thread đang chạy**, nhưng queue của nó thường **không giới hạn**, nên không phải cơ chế backpressure đầy đủ.

### 11.1. ThreadPoolExecutor có hàng đợi giới hạn

```java
ThreadPoolExecutor ioPool = new ThreadPoolExecutor(
        8, 8,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());
```

Ý nghĩa:

- Tối đa 8 worker threads trong cấu hình này.
- Queue giữ tối đa 64 **task đang chờ**.
- Khi pool/queue bão hòa, `AbortPolicy` từ chối submission bằng `RejectedExecutionException`; cần xử lý ở **caller**, không phải một `CompletableFuture` đã được tạo thành công.
- Số phần tử queue **không** tự giới hạn số byte payload/response trong RAM hoặc số future đã được giữ ở ngoài pool.

Đây là đoạn cấu hình minh họa. Ở production, cần đặt chiến lược queue/rejection, monitoring và shutdown theo workload; không mặc định 8/64 là cấu hình tối ưu.

### 11.2. Submission failure có thể xảy ra **đồng bộ**

```java
try {
    CompletableFuture<Result> f = CompletableFuture.supplyAsync(
            () -> process(input), ioPool);
    // Chỉ có f nếu submission được chấp nhận.
} catch (RejectedExecutionException overloaded) {
    // Pause nguồn / retry scheduling với backoff / fail run,
    // không coi result là empty success.
}
```

Khi submit bị reject, chưa có future thành công để gọi `handle`. Bộ điều phối phải ghi nhận work unit chưa được nhận, không mất nó khỏi expected set.

### 11.3. Byte budget quan trọng hơn chỉ giới hạn task count

Hai record có thể khác nhau từ 1 KiB đến 10 MiB. Một queue 64 task không bảo đảm giữ dưới 64 MiB. Hệ cần cân nhắc:

```text
maxRunningTasks
maxQueuedTasks
maxOutstandingPayloadBytes
maxInFlightNetworkRequests
maxRetriesPerRecord
maxSourceLag / queueWait
```

Byte budget nên bao phủ cả task đã dequeue nhưng vẫn giữ payload/response trong RAM cho tới khi commit/giải phóng. Với streaming, có thể dùng giới hạn theo weight/semaphore, bounded batch, pause nguồn hoặc durable spool.

### 11.4. Thread starvation khi chờ task trên cùng pool

Ví dụ pool 1 thread:

```java
ExecutorService one = Executors.newFixedThreadPool(1);

CompletableFuture<Integer> outer =
        CompletableFuture.supplyAsync(() -> {
            CompletableFuture<Integer> inner =
                    CompletableFuture.supplyAsync(() -> 42, one);
            return inner.join(); // Có nguy cơ deadlock/starvation.
        }, one);
```

`outer` chiếm thread duy nhất rồi block đợi `inner`; `inner` không có thread để chạy. Tránh block `join` bên trong worker cùng pool; biểu diễn phụ thuộc bằng `thenCompose/thenCombine` ở **bên ngoài** hoặc dùng một executor phù hợp khi cần I/O blocking.

### 11.5. Phân biệt CPU-bound và I/O-bound

| Loại | Ví dụ | Lưu ý |
|---|---|---|
| CPU-bound | Normalize, hash/dedup, serialize, aggregate | Giới hạn theo CPU cores/memory; quá nhiều thread tăng contention |
| I/O-bound blocking | JDBC, HTTP client sync, file read | Cần giới hạn connection và thread; pool có thể lớn hơn CPU nhưng theo đo đạc |
| I/O async nonblocking | HTTP client async, event loop | Không block event-loop; vẫn cần in-flight requests/byte budget |

Không trộn tác vụ I/O treo lâu và CPU aggregate nặng vào cùng common pool mà không xét starvation. Khi dùng `thenApplyAsync`, truyền executor cụ thể để tránh đẩy thêm workload không kiểm soát.

## 12. Tập hợp kết quả phải **giữ danh tính và thứ tự có ý nghĩa**

Với ba future tương ứng P0, P1, P2, **thứ tự hoàn tất** có thể là P2 → P0 → P1. Nếu dùng `whenComplete` gọi `results.add(...)` vào `ArrayList` chung:

```java
// SAI nếu không đồng bộ và cần mapping chính xác theo partition:
future.whenComplete((r,e) -> results.add(r));
```

Bạn vừa có:

- Data race vì `ArrayList` không thread-safe;
- Thứ tự hoàn tất không phải partition order;
- Khả năng thêm null/kết quả lỗi nếu không kiểm tra;
- Không có liên kết chắc chắn giữa result và source range;
- Không có ranh giới kết thúc trước khi consumer đọc list;
- Không có idempotency nếu task retry/worker tái chạy.

**Cách tốt:** mỗi `CompletableFuture<UnitOutcome>` mang `unitId` riêng; sau barrier, map outcomes theo expected set và sort theo `unitId` khi cần output ổn định. Sau đó validate toàn bộ trước khi merge hoặc publish.

### 12.1. SUM/COUNT nên được gộp theo khóa nghiệp vụ

Với hai partial độc lập:

```text
P0: PHONE/USD count=2 sum=1500
P1: PHONE/USD count=1 sum=-100
=> PHONE/USD count=3 sum=1400
```

Không cộng PHONE/USD vào PHONE/EUR nếu chưa quy đổi có version. Không cộng hai partial của **cùng source unit nhưng khác attempt**. Với phép trung bình, merge `(sum,count)` rồi mới chia; không lấy trung bình đều các partial averages.

### 12.2. Những phép không tự merge như SUM

- `COUNT(DISTINCT)`: hai partition có thể cùng event ID; cần dedup đúng phạm vi hoặc sketch gần đúng theo contract.
- `JOIN`: một event có thể match nhiều record; phải xác định cardinality, composite identity và chống fanout sai.
- `FIRST/LAST`: cần event time/tie-break, không chọn task hoàn tất sớm.
- `TOP-K`: cần comparator và phép merge candidate đúng.
- `MEDIAN/PERCENTILE`: cần state/algorithm riêng, không lấy average của medians.
- `CORRECTION`: cần link fact/revision và delta/retraction semantics.

### 12.3. Tránh “merge as arrive” vào shared mutable Map không kiểm soát

```java
// NGUY HIỂM nếu nhiều task cùng gọi và stats mutable:
sharedHashMap.computeIfAbsent(key, k -> new Stats())
             .add(delta);
```

`ConcurrentHashMap` có thể bảo vệ các thao tác map, nhưng **không** tự làm `Stats.add` trên object mutable an toàn hay đảm bảo exactly-once effect. Một cách dễ kiểm chứng là **partition-local immutable result** và **single-threaded final merge** sau barrier; khi kết quả quá lớn, dùng merge phân tầng và reducer có ownership/commit protocol.

## 13. Tập kết quả **được tính xong** khác **được phép công bố**

Giả sử P0, P1 hoàn tất, P2 timeout. Một API không được công bố bảng doanh thu như FULL/FINAL chỉ vì đã có hai `PartitionResult` hợp lệ. Tối thiểu cần:

1. **Expected set:** chính xác những partition/offset ranges bắt buộc cho run.
2. **Outcomes:** mỗi unit có kết quả hoặc lý do chưa hoàn tất; không bị mất khi task submit reject.
3. **Uniqueness:** mỗi unit/attempt chỉ có một result được chấp nhận, mỗi event chỉ có một business effect theo contract.
4. **Consistency:** source snapshot, logicVersion, referenceVersion, currency và window tương thích.
5. **Reconciliation:** tổng `COUNT/SUM` đối chiếu nguồn được chấp nhận; quarantine/skip có lý do.
6. **Durability:** output đã ghi bền vững trong staging hoặc transaction.
7. **Atomic publication:** consumer không thấy nửa tập kết quả.
8. **Retry/commit ambiguity:** mất ACK được xử lý bằng identity/ledger, không bằng đoán.

Sơ đồ quyết định:

```mermaid
flowchart TD
    A[Thu tất cả required outcomes] --> B{Thiếu / failure?}
    B -->|Có| C[Retry bounded / BLOCK / PROVISIONAL nếu được phép]
    B -->|Không| D[Merge theo key + dedup]
    D --> E{Quality/reconcile PASS?}
    E -->|Không| F[STOP + điều tra / quarantine]
    E -->|Có| G[Write staging + durable commit]
    G --> H{Commit confirmed?}
    H -->|Không rõ| I[Tra idempotency/transaction]
    H -->|Có| J[Publish version nguyên tử]
    J --> K[Consumer đọc snapshot]
```

Một `List<PartitionResult>` sau `allOf` là **candidate data**, không phải giao dịch đã commit. Nếu quy định nghiệp vụ cho phép một số partition optional, phải gắn explicit `COMPLETENESS=PARTIAL` và schema/version phù hợp. Khi không có căn cứ chấp thuận dữ liệu một phần, mặc định **không publish FINAL**.

## 14. Chương trình Java 17 hoàn chỉnh: thu outcomes và chặn kết quả thiếu

Ví dụ sau mô phỏng ba đơn vị công việc độc lập. Mỗi work unit trả một danh sách `Sale` đã normalize. Một bản `E-03` được giao lại giữa hai partition; bước fan-in **dedup theo event ID** rồi tính `COUNT/SUM` theo `(currency,category)`. Chúng ta chạy hai tình huống:

1. **Ba đơn vị thành công:** có đủ P0/P1/P2, dữ liệu hợp lệ, thu sáu business events duy nhất, tổng 4.600 USD cent.
2. **Thêm P3 bị lỗi:** có ba đơn vị thành công và một đơn vị lỗi; không tạo `FinalReport`, không “cộng tạm” rồi coi đó là FINAL.

Trong mô hình này, `FinalReport` chỉ là **candidate trong RAM đã đạt gate về số task**. Chương trình không thật sự ghi database, checkpoint hoặc publish snapshot; tên `finalCandidate` nhấn mạnh sự phân biệt ấy.

Chép toàn bộ đoạn sau vào `AsyncFanInDemo.java` và dùng Java 17:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public class AsyncFanInDemo {
    record RawSale(
            String eventId,
            String kind,
            String currency,
            String category,
            long amountCents
    ) {}

    record Sale(
            String eventId,
            String kind,
            String currency,
            String category,
            long amountCents
    ) {}

    record WorkUnit(
            int unitId,
            List<RawSale> rows,
            boolean simulateFailure
    ) {
        WorkUnit {
            rows = List.copyOf(rows);
        }
    }

    record UnitResult(int unitId, List<Sale> sales) {
        UnitResult {
            sales = List.copyOf(sales);
        }
    }

    // result hoặc error: một outcome cho một đơn vị.
    record Outcome(
            int unitId, UnitResult result, Throwable error
    ) {}

    record GroupKey(String currency, String category) {}

    record Stats(long count, long sumCents) {
        Stats plus(Stats other) {
            return new Stats(
                    Math.addExact(count, other.count()),
                    Math.addExact(sumCents, other.sumCents()));
        }
    }

    record FinalReport(
            int expectedUnits,
            int businessAttempts,
            int uniqueEvents,
            long totalCents,
            Map<GroupKey, Stats> groups
    ) {
        FinalReport {
            groups = Map.copyOf(groups);
        }
    }

    record RunSummary(
            int expectedUnits,
            int succeededUnits,
            List<Integer> failedUnitIds,
            Optional<FinalReport> finalCandidate
    ) {
        RunSummary {
            failedUnitIds = List.copyOf(failedUnitIds);
        }
    }

    static String upperRequired(String raw, String field) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return raw.strip().toUpperCase(Locale.ROOT);
    }

    static boolean isBusinessEvent(RawSale raw) {
        Objects.requireNonNull(raw, "raw sale");
        String kind = upperRequired(raw.kind(), "kind");
        if ("HEARTBEAT".equals(kind)) {
            if (raw.amountCents() != 0L) {
                throw new IllegalArgumentException(
                        "Nonzero HEARTBEAT");
            }
            return false;
        }
        return true;
    }

    static Sale normalize(RawSale raw) {
        String id = upperRequired(raw.eventId(), "eventId");
        String kind = upperRequired(raw.kind(), "kind");
        if (!"SALE".equals(kind) && !"CORRECTION".equals(kind)) {
            throw new IllegalArgumentException(
                    "Unsupported kind: " + kind);
        }
        String currency = upperRequired(
                raw.currency(), "currency");
        String category = upperRequired(
                raw.category(), "category");

        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException(
                    "This demo expects USD only");
        }
        if ("SALE".equals(kind) && raw.amountCents() < 0L) {
            throw new IllegalArgumentException(
                    "Negative SALE outside demo contract");
        }
        return new Sale(id, kind, currency, category,
                raw.amountCents());
    }

    static UnitResult process(WorkUnit unit) {
        if (unit.simulateFailure()) {
            throw new IllegalStateException(
                    "SOURCE_UNAVAILABLE unit=" + unit.unitId());
        }
        List<Sale> normalized = unit.rows().stream()
                .filter(AsyncFanInDemo::isBusinessEvent)
                .map(AsyncFanInDemo::normalize)
                .toList();
        return new UnitResult(unit.unitId(), normalized);
    }

    static Throwable unwrap(Throwable failure) {
        Throwable current = failure;
        while ((current instanceof CompletionException
                    || current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }

    static RunSummary execute(
            List<WorkUnit> requiredUnits, Executor executor
    ) {
        if (requiredUnits.isEmpty()) {
            throw new IllegalArgumentException(
                    "Required unit set must be explicit");
        }
        Set<Integer> ids = new HashSet<>();
        for (WorkUnit unit : requiredUnits) {
            if (unit == null || unit.unitId() < 0
                    || !ids.add(unit.unitId())) {
                throw new IllegalArgumentException(
                        "Duplicate/invalid work unit ID");
            }
        }

        List<CompletableFuture<Outcome>> settled =
                new ArrayList<>(requiredUnits.size());

        for (WorkUnit unit : requiredUnits) {
            try {
                CompletableFuture<Outcome> outcome =
                        CompletableFuture.supplyAsync(
                            () -> process(unit), executor)
                        .handle((result, error) -> {
                            if (error != null) {
                                return new Outcome(
                                        unit.unitId(),
                                        null,
                                        unwrap(error));
                            }
                            return new Outcome(
                                    unit.unitId(), result, null);
                        });
                settled.add(outcome);
            } catch (RejectedExecutionException rejected) {
                // Submission có thể bị từ chối đồng bộ.
                // Giữ outcome thất bại của unit trong expected set.
                settled.add(CompletableFuture.completedFuture(
                        new Outcome(
                                unit.unitId(), null, rejected)));
            }
        }

        // Mỗi future đã được handle: lỗi task thành Outcome,
        // không làm mất failure của một partition khác.
        CompletableFuture.allOf(
                settled.toArray(new CompletableFuture<?>[0]))
                .join();

        List<Outcome> completed = settled.stream()
                .map(CompletableFuture::join)
                .sorted(Comparator.comparingInt(Outcome::unitId))
                .toList();

        List<Integer> failedIds = completed.stream()
                .filter(outcome -> outcome.error() != null
                        || outcome.result() == null)
                .map(Outcome::unitId)
                .toList();

        int succeededUnits = completed.size() - failedIds.size();
        if (!failedIds.isEmpty()) {
            // Không tạo báo cáo FINAL từ partial results.
            return new RunSummary(requiredUnits.size(),
                    succeededUnits, failedIds, Optional.empty());
        }

        Map<String, Sale> uniqueById = new LinkedHashMap<>();
        int attempts = 0;

        // Merge theo thứ tự unit ID để audit/tái lập dễ hơn.
        // Nhóm có thể trùng event ID giữa các unit.
        for (Outcome outcome : completed) {
            UnitResult result = outcome.result();
            if (result.unitId() != outcome.unitId()) {
                throw new IllegalStateException(
                        "Wrong result/unit identity");
            }
            for (Sale sale : result.sales()) {
                attempts = Math.addExact(attempts, 1);
                Sale previous = uniqueById.putIfAbsent(
                        sale.eventId(), sale);
                if (previous != null && !previous.equals(sale)) {
                    throw new IllegalStateException(
                            "Conflicting event ID: "
                            + sale.eventId());
                }
            }
        }

        Map<GroupKey, Stats> groups = uniqueById.values()
                .stream()
                .collect(Collectors.toMap(
                        sale -> new GroupKey(
                                sale.currency(), sale.category()),
                        sale -> new Stats(1L, sale.amountCents()),
                        Stats::plus));

        long total = groups.values().stream()
                .mapToLong(Stats::sumCents)
                .reduce(0L, Math::addExact);

        FinalReport candidate = new FinalReport(
                requiredUnits.size(),
                attempts,
                uniqueById.size(),
                total,
                groups);

        return new RunSummary(
                requiredUnits.size(),
                succeededUnits,
                List.of(),
                Optional.of(candidate));
    }

    public static void main(String[] args)
            throws InterruptedException {
        WorkUnit p0 = new WorkUnit(0, List.of(
                new RawSale("E-01", "SALE",
                        "USD", "PHONE", 1200L),
                new RawSale("E-02", "SALE",
                        "USD", "BOOK", 500L)
        ), false);

        WorkUnit p1 = new WorkUnit(1, List.of(
                new RawSale("E-03", "SALE",
                        "USD", "PHONE", 300L),
                new RawSale("E-04", "SALE",
                        "USD", "LAPTOP", 2500L)
        ), false);

        WorkUnit p2 = new WorkUnit(2, List.of(
                new RawSale("H-01", "HEARTBEAT",
                        "-", "-", 0L),
                new RawSale("E-03", "SALE",
                        "USD", "phone", 300L),
                new RawSale("E-05", "CORRECTION",
                        "USD", "PHONE", -100L),
                new RawSale("E-06", "SALE",
                        "USD", "BOOK", 200L)
        ), false);

        WorkUnit p3Fails = new WorkUnit(3, List.of(
                new RawSale("E-07", "SALE",
                        "USD", "PHONE", 999L)
        ), true);

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            RunSummary ok = execute(List.of(p0, p1, p2), pool);
            System.out.println("successRun="
                    + ok.succeededUnits() + "/"
                    + ok.expectedUnits()
                    + " failed=" + ok.failedUnitIds()
                    + " finalCandidate="
                    + ok.finalCandidate().isPresent());

            FinalReport report =
                    ok.finalCandidate().orElseThrow();
            System.out.println("businessAttempts="
                    + report.businessAttempts());
            System.out.println("uniqueEvents="
                    + report.uniqueEvents());
            System.out.println("totalCents="
                    + report.totalCents());

            Map<String, Stats> ordered = new TreeMap<>();
            report.groups().forEach((key, stats) ->
                    ordered.put(key.currency() + "/"
                            + key.category(), stats));
            ordered.forEach((key, stats) ->
                    System.out.println(key
                            + " count=" + stats.count()
                            + " sum=" + stats.sumCents()));

            RunSummary incomplete = execute(
                    List.of(p0, p1, p2, p3Fails), pool);
            System.out.println("failureRun="
                    + incomplete.succeededUnits() + "/"
                    + incomplete.expectedUnits()
                    + " failed=" + incomplete.failedUnitIds()
                    + " finalCandidate="
                    + incomplete.finalCandidate().isPresent());
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }
}
```

Kết quả các dòng `System.out.println`:

```text
successRun=3/3 failed=[] finalCandidate=true
businessAttempts=7
uniqueEvents=6
totalCents=4600
USD/BOOK count=2 sum=700
USD/LAPTOP count=1 sum=2500
USD/PHONE count=3 sum=1400
failureRun=3/4 failed=[3] finalCandidate=false
```

### 14.1. Điều gì được bảo đảm trong mô hình?

1. **Fan-out:** các `WorkUnit` có thể chạy trên nhiều thread của `ExecutorService`, không cần tuần tự đọc P0 rồi P1 rồi P2.
2. **Tách lỗi:** `handle` chuyển mỗi future thành `Outcome(unitId,result,error)`; vì thế failure của P3 không che mất result của P0–P2.
3. **Barrier:** `allOf` trên các outcome futures chỉ đi qua khi mọi unit đã kết thúc.
4. **Đúng tập required:** `execute` kiểm tra unit ID hợp lệ và không trùng; chỉ có `FinalReport` khi **tất cả** unit đã thành công.
5. **Tái lập thứ tự merge:** kết quả được sort theo `unitId`; không lấy completion order làm thứ tự nghiệp vụ.
6. **Dedup cross-unit:** cùng E-03/cùng nội dung canonical chỉ tính một effect; cùng ID nhưng payload mâu thuẫn gây exception.
7. **Số học kiểm soát:** `Stats::plus` và tổng cuối dùng `Math.addExact` cho count/sum trong ví dụ.
8. **Tách result khỏi mutable state:** `List.copyOf` và `Map.copyOf` cùng immutable records giữ candidate result không bị sửa qua API thông thường.
9. **Submission overload:** `RejectedExecutionException` được ghi nhận thành outcome thất bại chứ không làm mất unit khỏi tập expected.
10. **Vòng đời executor:** `shutdown` và `awaitTermination` giúp dừng nhận task mới và thu dọn pool sau khi demo xong.

### 14.2. Những giới hạn không được suy rộng

- `CompletableFuture.supplyAsync` không tự giữ source offsets, checkpoint, watermark, retry state hoặc sink transaction.
- `finalCandidate=true` **không** nghĩa báo cáo đã được commit/publish bền vững; vẫn cần quality gate, reconcile, staging và publication pointer.
- `List.copyOf` không deep-copy mọi object: demo dùng records bất biến nên phù hợp.
- Tập `WorkUnit` trong RAM là source scope đã biết; production cần gắn file/partition offset range và source snapshot đúng.
- Demo dùng `newFixedThreadPool(3)` trên ba/bốn đơn vị hữu hạn; internal queue không phải bounded budget cho dữ liệu streaming vô hạn.
- `simulatedFailure` là lỗi được tạo cố ý; không có actual network I/O, deadline, exponential backoff hoặc transaction ambiguity.
- `execute` không tự retry; P3 lỗi làm run không có finalCandidate. Chính sách retry thực tế phải xét permanent/transient, attempt ID, deadline và idempotency.
- Khi dedup thấy same ID/different payload, `execute` ném exception. Production cần chuyển nó thành failure outcome của **giai đoạn fan-in**, ghi audit và chặn publish.
- Dữ liệu ví dụ chỉ có USD. Nếu có nhiều currency, tổng `totalCents` toàn cục không có ý nghĩa nếu chưa tách hoặc convert theo tỷ giá được version.
- Correction âm được giả định là **delta hợp lệ đã kiểm chứng**; nghiệp vụ thật cần link fact gốc, ID/revision, quy tắc retraction và đối soát.
- `Math.addExact` phát hiện overflow trung gian; nếu cần bảo đảm kết quả độc lập với mọi thứ tự merge trong miền số lớn, dùng số nguyên rộng hơn (ví dụ `BigInteger`).
- Một reader có thể lấy `FinalReport` trong RAM từ demo nhưng đó không phải snapshot đã công bố. Muốn công bố phải dùng cơ chế durable/atomic publication riêng.

### 14.3. Nếu cần xử lý lỗi của chính fan-in

Không chỉ các work units mới thất bại. Bước final merge có thể lỗi do duplicate conflict, overflow, reference mismatch hoặc validator. Vì vậy production nên coi fan-in là một **giai đoạn có trạng thái lỗi riêng**:

```text
unitOutcomes: all SUCCESS
    -> merge started
    -> conflict / overflow
    -> run state = BLOCKED
    -> no publish
```

Không đặt `published=true` ngay sau `allOf.join()` rồi mới merge; nếu bước merge lỗi, trạng thái public sẽ nói sai.

## 15. Retry có giới hạn: đừng xem future lỗi là lý do gọi lại vô tận

Giả sử P2 đọc nguồn bị lỗi HTTP 503. Một retry policy phù hợp có thể có:

```text
maxAttempts = 3 (gồm cả lần đầu)
perAttemptTimeout = 2 giây
overallDeadline = 8 giây
backoff = exponential có jitter
retryable = 429 / 503 / network transient
nonRetryable = schema conflict / invalid business key
idempotencyKey = (runId,partitionId,sourceSnapshot,logicVersion)
```

Các thông số này **chỉ là ví dụ**; phải dựa vào SLA, capacity của dịch vụ, đặc điểm lỗi và chính sách dữ liệu.

### 15.1. Retry phải giữ cùng danh tính logic

Một unit `P2` có thể được chạy bởi ba attempts:

```text
P2 attempt 1 -> NETWORK_TIMEOUT
P2 attempt 2 -> NETWORK_TIMEOUT
P2 attempt 3 -> SUCCESS
```

Không tạo ba unit output độc lập với ba ID rồi merge cả ba. Tập nguồn cần một logical `workUnitId=P2`, còn `attemptId` chỉ để ghi dấu thực thi; **chỉ một attempt được chấp nhận/commit**.

### 15.2. Retry sau khi ghi sink khác retry đọc nguồn

Đọc một source snapshot bất biến có thể thường được retry khi rõ lỗi transient. Nhưng với ghi database:

```text
Client gửi update event E-17
Database commit thành công
Response/ACK bị mất
Client thấy TimeoutException
```

Retry vô điều kiện bằng `revenue = revenue + amount` có thể cộng hai lần. Cần dùng:

- `eventId`/`idempotencyKey` cho hiệu lực nghiệp vụ;
- Unique constraint hoặc ledger `(projectionId,eventId)`;
- Transaction ghi ledger cùng aggregate/sink effect khi có thể;
- Tra commit marker nếu timeout làm kết quả không rõ;
- Outbox/inbox hoặc transactional sink connector khi nhiều hệ.

**Future lỗi không chứng minh side effect bên ngoài đã rollback.**

### 15.3. Retry không được khuếch đại quá tải

Nếu sink đang chịu 100 requests/s mà 30% timeout, việc mỗi task retry ngay ba lần có thể đẩy tải còn cao hơn. Cần:

1. Phân loại lỗi retryable.
2. Có retry budget toàn run và theo key/partition.
3. Exponential backoff với jitter.
4. Tôn trọng `Retry-After` hoặc giới hạn của downstream.
5. Giảm concurrency/circuit-break theo policy khi overload kéo dài.
6. Đo số in-flight và byte, không chỉ số thread.
7. Dừng khi hết overall deadline, không biến một lỗi nhỏ thành retry storm.

### 15.4. Hạn chế của `CompletableFuture.delayedExecutor`

Java 17 có `CompletableFuture.delayedExecutor(delay,unit,executor)` để lên lịch tiếp tục sau một khoảng trễ. Đó là công cụ hữu ích để xây backoff **không block thread bằng `Thread.sleep`**. Tuy nhiên nó không tự cung cấp max attempts, jitter, circuit breaker, idempotency, source progress hoặc bounded scheduling. Nếu executor bị reject, việc lên lịch cũng phải được tính là chưa hoàn tất, không bỏ quên unit.

### 15.5. Lỗi permanent không nên được bao bằng fallback sai

`IllegalArgumentException("invalid currency")` là một tín hiệu có thể thuộc dữ liệu sai theo contract. Thay nó bằng `new PartitionResult(id,List.of())` sẽ âm thầm làm thiếu doanh thu. Cần lưu raw record vào quarantine theo identity và quy tắc commit, hoặc BLOCK run nếu không thể đảm bảo kết quả.

## 16. Thu nhiều lỗi rồi quyết định: tránh “chỉ thấy lỗi đầu tiên”

Một run có 20 partitions, ba lỗi khác nhau:

```text
P3  -> SCHEMA_VERSION_UNSUPPORTED
P7  -> SOURCE_TIMEOUT
P15 -> RATE_LIMITED
```

Nếu chỉ gọi `allOf(...).join()` rồi bắt một `CompletionException`, báo cáo điều tra có thể mất P7/P15. Thiết kế `Outcome` giúp:

```text
OUTCOMES:
  P0  SUCCESS
  P1  SUCCESS
  P2  SUCCESS
  P3  FAILURE(SCHEMA_VERSION_UNSUPPORTED)
  ...
  P7  FAILURE(SOURCE_TIMEOUT)
  ...
  P15 FAILURE(RATE_LIMITED)

DECISION:
  requiredComplete = false
  retryableUnits = [P7,P15]
  blockedUnits   = [P3]
  finalPublish   = false
```

### 16.1. Không nên lấy message của Throwable làm mã lỗi duy nhất

Error text có thể thay đổi theo phiên bản thư viện hoặc chứa dữ liệu nhạy cảm. Nên dùng **typed exception**, error code ổn định hoặc kết quả phân loại:

```java
enum ErrorKind {
    INVALID_DATA,
    REFERENCE_MISSING,
    SOURCE_TIMEOUT,
    RATE_LIMITED,
    SINK_COMMIT_UNKNOWN,
    CANCELLED,
    INTERNAL_BUG
}
```

`Throwable` và stack trace có thể được giữ trong logs/traces theo quyền để điều tra. Consumer và metric label dùng `ErrorKind`, `stage`, `runId` (có giới hạn cardinality) thay vì raw message.

### 16.2. Audit từng attempt và quyết định cuối là hai dữ liệu khác nhau

Một unit có ba attempts có thể tạo ba dòng attempt audit; nhưng **logical status** của P2 chỉ là một status:

```text
P2 attempts = 3
P2 committed accepted result = 1
P2 final status = SUCCESS
```

Metrics `attempts_total=3` không có nghĩa đã nhập ba lần doanh thu. Cần tách `attemptId`, `logicalUnitId` và `resultCommitId`.

### 16.3. Nhóm lỗi theo mức nghiêm trọng

Trong một hệ, phát hiện P3 sai schema có thể cần **dừng khởi tạo thêm task** vì toàn bộ source version có thể không được hỗ trợ. Trong hệ khác, chỉ P3 cần quarantine. Quyết định phải dựa vào contract:

| Chính sách | Điều kiện | Hệ quả |
|---|---|---|
| STOP WHOLE RUN | Dữ liệu bắt buộc không thể xử lý đáng tin | Không FINAL |
| RETRY UNIT | Transient error và còn budget | Giữ unit pending |
| SKIP RECORD | Bản ghi bị loại theo rule nghiệp vụ đã định | Audit reason, không cộng |
| QUARANTINE | Record cần được giữ để sửa/replay | Durable record + source identity |
| PROVISIONAL | Consumer cho phép dữ liệu thiếu và gắn nhãn | Nêu scope/độ đầy đủ |
| FINAL | Mọi required gate PASS và output commit | Có thể công bố atomic snapshot |

Đừng đưa cả lỗi mã nguồn và lỗi dữ liệu vào một `exceptionally(error -> emptyList)` duy nhất.

## 17. Kết quả gộp và tính chính xác của Java Collections/Stream API

Trong module DATA_PROCESSING, một task có thể đọc/normalize rồi trả:

```java
record PartitionPartial(
        int partitionId,
        Map<GroupKey, Stats> totals,
        Set<String> distinctEventIds
) {}
```

Nhưng cấu trúc partial cần được thiết kế theo tính chất toán học của phép gộp.

### 17.1. SUM/COUNT có phép merge theo key

Với các **tập input không trùng**:

```text
Partial A: PHONE/USD count=2 sum=1500
Partial B: PHONE/USD count=1 sum=-100
=> Combined: PHONE/USD count=3 sum=1400
```

`Stats::plus` với `Math.addExact` giúp tránh silent overflow. Tuy nhiên nếu các partial **chứa cùng E-03** ở hai partition, chỉ cộng partial stats **không** thể biết cần trừ duplicate. Demo mục 14 cố ý thu normalized events rồi dedup cross-partition trước aggregate. Với quy mô lớn, có thể repartition theo event ID trước khi aggregate hoặc dùng durable dedup state/ledger.

### 17.2. Trung bình gộp bằng cặp `(sum,count)`

```text
Partition A: sumA=100, countA=2  -> avgA=50
Partition B: sumB=900, countB=9  -> avgB=100

Global avg = (100+900)/(2+9)
           = 1000/11 ≈ 90.91
```

Trung bình hai giá trị 50 và 100 bằng 75 là **sai** nếu cần average của 11 event. Giữ `sum,count` nguyên vẹn tới final; chỉ chia/làm tròn một lần theo chính sách tiền/precision.

### 17.3. `COUNT(DISTINCT)` không cộng các distinct count cục bộ

```text
P0 distinct IDs = {E1,E2}
P1 distinct IDs = {E2,E3}

2 + 2 = 4          (sai toàn cục)
|union IDs| = 3    (đúng toàn cục)
```

Với exact distinct, cần merge tập ID hoặc phân vùng theo identity. Sketch gần đúng có thể giảm RAM nhưng không dùng để xóa giao dịch bắt buộc. Kết quả async chạy song song **không làm thay đổi** quy tắc toán học của phép tổng hợp.

### 17.4. Không chia sẻ một `HashMap` mutable giữa tất cả task

```java
// ANTI-PATTERN: HashMap không thread-safe và mutable Stats
// không tự có atomic update.
tasks.forEach(task -> CompletableFuture.runAsync(
        () -> sharedMap.get(key).add(amount), executor));
```

Thay vào đó:

- Mỗi task trả result bất biến/không chia sẻ;
- Fan-in sau barrier dùng một owner merge theo key;
- Hoặc có reducer theo partition/key, state backend và transaction;
- Nếu dùng concurrent map, hiểu rõ synchronization của **cả map và value**, dedup, retry, rollback.

### 17.5. Sort kết quả theo business key khi cần

Completion order của futures là chi tiết scheduling. Muốn output ổn định, sort theo `(currency,category,businessDay,windowStart)` với comparator/tie-break; không dựa vào thứ tự hoàn tất hoặc iteration của `HashMap`.

### 17.6. Collector không thay commit protocol

Một collector associative đúng chỉ chứng minh state có thể merge theo quy tắc; nó không tự chứng minh **mỗi partial đến đúng một lần** sau retry, hay sink đã publish nguyên tử. Khi mapper chạy lại và gửi partial cũ thêm lần nữa, tổng vẫn có thể bị nhân đôi.

## 18. Batch hữu hạn: chia việc, khôi phục và công bố theo run

Một job xử lý 20 file:

```text
Run R:
 expectedUnitIds = {F00,...,F19}
 sourceSnapshot = S42
 logicVersion = sales-v5
 referenceVersion = products-v8

For each F:
 read -> normalize -> filter -> join -> partial summary

allOf/outcomes -> compare expected/actual -> merge
               -> stage -> reconcile -> atomic publish
```

### 18.1. Một file lỗi không làm “đã xong 19/20” thành FINAL

Nếu F19 timeout, vẫn có thể giữ output F00..F18 trong staging. Khi retry F19 thành công và đã kiểm chứng, merge mới được phép tạo ứng viên đầy đủ. Không dùng `completeOnTimeout(emptyList)` để khiến `allOf` trở thành success giả.

### 18.2. Đề xuất state của mỗi work unit

```text
unitId
required = true/false
sourceRange/fileChecksum
attemptId
status = PENDING/RUNNING/SUCCEEDED/FAILED/COMMITTED
errorKind
outputChecksum/rowCount
logicVersion/referenceVersion
commitMarker
```

Task `SUCCEEDED` ở runtime chưa chắc output đã `COMMITTED` bền vững. Một lần retry mất ACK có thể sinh hai kết quả trung gian; chỉ một attempt được chọn commit theo protocol.

### 18.3. Khi kết quả lớn hơn RAM

Không bắt buộc thu mọi record của 20 file vào một `List<CompletableFuture<List<Event>>>` rồi tạo list tổng khổng lồ. Có thể:

1. Task ghi partial result vào staging có key riêng, manifest/checksum.
2. Future trả **metadata nhỏ** `(unitId,partPath,count,checksum)`.
3. Fan-in kiểm tra manifests/commit markers.
4. Reducer đọc partial theo chunk và merge có memory budget.
5. Publish một snapshot/table version sau khi validation PASS.

Với nhiều file hoặc nhiều triệu event, cách này kiểm soát heap tốt hơn thu mọi payload vào RAM, miễn storage và manifest protocol bảo đảm tính đúng.

## 19. Streaming: Java Future khác một runtime stream processing

`CompletableFuture` là abstraction cho một computation sẽ hoàn tất. `java.util.stream.Stream` là abstraction duyệt một sequence. Cả hai **không tự cung cấp**:

- Checkpoint đồng bộ source/state/sink;
- Event-time watermark và allowed lateness;
- Keyed state/remote state store;
- Partition rebalance và fencing;
- Backpressure end-to-end trên nguồn liên tục;
- Semantics exactly-once khi nhiều sink không cùng transaction;
- Distributed shuffle và retry có bền vững.

### 19.1. Một cửa sổ cần nhiều enrichment async

Ví dụ một window thu 3 sự kiện và cần hai nguồn tham chiếu:

```text
Events W = [10:00,10:05)
  -> enrich product reference async
  -> enrich currency rates async
  -> join/groupBy
  -> ON_TIME / LATE revision
  -> FINAL khi watermark đạt điều kiện
```

Nếu một enrichment required timeout, không được tự dùng object rỗng rồi publish FINAL. Nếu reference cache fallback được hợp đồng cho phép, phải giữ version và quality metadata. Nếu late event hợp lệ còn được chấp nhận, kết quả ON_TIME chưa phải FINAL.

### 19.2. Bounded async I/O và event ordering

Với nguồn liên tục, một event chậm có thể khiến các event sau hoàn tất trước. Nếu mỗi event có riêng future:

- Completion order không bảo đảm event-time/offset order.
- Để commit source offset theo prefix liên tiếp, cần lưu tiến độ các offset trước đó; không ACK offset 105 nếu 104 chưa commit theo contract.
- Nếu keyed state yêu cầu thứ tự theo business key, cần serialize xử lý per key hoặc sắp xếp/merge theo version/event-time với policy.
- Cần bounded async requests/bytes để không làm window state và queue nở vô hạn.

### 19.3. Window revisions khác các business facts mới

```text
W0: EARLY    revision 1 -> sum=300
W0: ON_TIME  revision 2 -> sum=450
W0: FINAL    revision 3 -> sum=500
```

Consumer của **full-value UPSERT** phải giữ giá trị revision mới nhất là 500, **không** cộng 300+450+500 thành 1250. Async task có thể tạo nhiều lần tính; giá trị business output phụ thuộc vào semantics của kết quả, không phải số lần future hoàn tất.

### 19.4. Timeout với watermark và state TTL

Nếu một key có enrichment async chưa trả, watermark có thể đã tiến qua cửa sổ nhưng record đó vẫn ở in-flight. Engine cần quy định cách phối hợp watermark, pending async operations và allowed lateness. Không xóa state trước thời hạn chỉ để giảm memory, cũng không kéo watermark vượt chính sách để che việc một future chậm. Kết quả late hoặc missing phải đi qua đường được hợp đồng cho phép.

## 20. Phân tán: future cục bộ không thay được coordinator/commit

Ở một cụm gồm nhiều máy, một task trên node A có thể chết, mạng tách hoặc coordinator được bầu lại. `CompletableFuture` trong JVM của coordinator không đủ để chứng minh trạng thái durable của task trên node khác.

### 20.1. Các tình huống phân tán

| Tình huống | Điều cần làm |
|---|---|
| Worker crash trước khi ghi output | Retry unit từ source snapshot |
| Worker ghi output rồi mất kết nối | Kiểm tra commit marker trước khi retry |
| Hai attempts cùng hoàn tất | Chỉ một result hợp lệ của logical unit được commit |
| Worker cũ quay lại sau rescale | Fencing generation/lease token để không ghi đè mới |
| Network partition làm coordinator nghi timeout | Phân biệt unknown với rolled back |
| Một reducer thiếu partial | Không tạo FINAL thiếu unit |
| Partial dùng khác logic/reference version | Reject/rebuild |
| Một hot key làm reducer chậm | Skew handling và bounded state; không bỏ event |
| Checkpoint và sink commit không nhất quán | Recovery protocol, transaction/outbox |

### 20.2. Sơ đồ commit

```mermaid
flowchart LR
    A[Logical unit + source snapshot] --> B[Attempt A]
    A --> C[Attempt B retry]
    B --> D[Staging result A]
    C --> E[Staging result B]
    D --> F{Commit protocol + fencing}
    E --> F
    F --> G[Một accepted attempt / unit]
    G --> H[Fan-in all required units]
    H --> I[Validate + publish snapshot]
```

Mục đích của fencing là bảo đảm attempt cũ không được commit sau attempt mới đã thắng, **không phải** làm mọi attempt biến mất. Audit/metrics có thể ghi cả hai attempts; business result chỉ lấy kết quả được chấp nhận.

### 20.3. “Quorum” không mặc định là đủ dữ liệu

Nếu bạn đọc cùng một object đã replicated trên 3 replica, quorum hoặc first-success với consistency contract phù hợp có thể tạo dữ liệu hợp lệ. Nhưng nếu ba partition mỗi cái chứa **một phần khác nhau** của doanh thu, “2/3 hoàn thành” **không** phải quorum của cùng thông tin—đó là thiếu 1/3 phạm vi. Đừng mang chính sách quorum của hệ replication sang thống kê phân vùng mà không xét nghĩa của dữ liệu.

## 21. Kiểm chứng end-to-end và fault injection

### 21.1. Bất biến về tập required

```text
ExpectedUnitIDs = committed/acceptedUnitIDs

Với mỗi logical unit:
  acceptedAttemptCount == 1

Không có missing, duplicate hoặc wrong-version unit
trong snapshot FINAL.
```

Trong demo, `succeededUnits == expectedUnits` là điều kiện tối thiểu để tạo candidate; production còn yêu cầu accepted commit marker và source scope chứng minh sự đầy đủ.

### 21.2. Bất biến về COUNT/SUM

```text
Unique accepted event IDs
  -> SUM/COUNT theo (currency,category,window,...)
  -> đối chiếu baseline tuần tự cùng source snapshot

Retry cùng eventId/payload không đổi output.
Conflicting eventId/payload phải STOP hoặc
đi theo correction/revision policy.
```

Với 6 unique events của demo:

| Nhóm | COUNT | SUM (cent) |
|---|---:|---:|
| USD/BOOK | 2 | 700 |
| USD/LAPTOP | 1 | 2.500 |
| USD/PHONE | 3 | 1.400 |
| **Tổng** | **6** | **4.600** |

Nếu chạy input theo completion order khác, output vẫn phải là tập tương đương. Nếu một partial thiếu, không được “sửa” số tiền bằng cách cho group còn lại mang nhãn FINAL.

### 21.3. Ma trận thử nghiệm

| Ca thử | Kỳ vọng |
|---|---|
| 3/3 units success | Thu 3 outcomes, dedup, tổng đúng |
| 1 required unit lỗi | Không có FINAL candidate |
| 2 unit lỗi khác nhau | Giữ **cả hai** lỗi trong outcome report |
| Unit ID trùng | Từ chối run trước fan-out |
| Submission bị reject | Unit vẫn có outcome failure, không biến mất |
| Same event ID/payload giao lại | Một business effect |
| Same event ID/payload khác | BLOCK merge, không publish |
| Nhánh A hoàn tất sau B/C | Output không phụ thuộc completion order |
| Future hoàn tất exceptionally | `allOf` đơn thuần exceptional; `handle` outcome vẫn thu đầy đủ |
| Future bị hủy | Trạng thái CANCELLED/FAIL, không coi success |
| `anyOf` gặp lỗi trước success | Future trả lỗi đầu, không phải “first success” |
| `orTimeout` nhưng task nền vẫn ghi sink | Không ghi lại side effect mù |
| `completeOnTimeout(emptyList)` cho required unit | Test phải từ chối fallback sai |
| Executor queue đầy | Backpressure/rejection được xử lý có chủ ý |
| Pool 1 thread, task chờ inner task cùng pool | Test phát hiện starvation, thay design composition |
| Retry sau mất ACK | Không cộng effect hai lần |
| Merge `long` overflow | STOP hoặc chuyển sang kiểu số phù hợp |
| Hai currency khác nhau | Không cộng thành một tổng không có đơn vị |
| Partial average khác trọng số | Merge `sum,count`, không average các average |
| Mapper retry partial | Chỉ một accepted attempt |
| One partition schema drift | Chặn publish hoặc quarantine theo policy |
| Window late event | Revision/correction theo allowed lateness |
| Sink notification timeout sau commit | Tra transaction/outbox, không đoán rollback |
| Reader đang xem snapshot cũ | Không thấy hỗn hợp revision cũ/mới |

### 21.4. Fault injection theo đúng ranh giới

Một bài test mạnh nên gây lỗi ở:

1. **Trước khi submit** một unit;
2. **Sau submit, trước kết quả**;
3. **Sau tính toán, trước staging**;
4. **Trong lúc staging**;
5. **Sau staging, trước quality gate**;
6. **Sau validation, trước commit**;
7. **Sau commit, trước ACK**;
8. **Sau publication pointer commit, trước notification**.

Đối với mỗi điểm, kiểm tra trạng thái unit, run, source progress, số effect đã commit và phiên bản mà consumer nhìn thấy. Nếu gặp failure, retry phải giữ identity cũ; không được tạo “doanh thu mới” từ một attempt trùng.

## 22. Observability: đo task, run và commit riêng

Với các tác vụ async, chỉ đo “task completed” thường không đủ. Nên phân biệt:

| Chỉ số | Điều được đo | Không được suy ra |
|---|---|---|
| `tasks_submitted_total` | Số lần submit được thử/được chấp nhận theo định nghĩa | Số work unit duy nhất |
| `executor_rejections_total` | Lần bị từ chối khi đầy/shutdown | Unit đã được xử lý |
| `tasks_in_flight` | Task đang được xử lý/chưa kết thúc | Byte RAM chính xác |
| `executor_queue_depth` | Task đang đợi trong executor queue | Toàn bộ requests đang chờ ở các hệ khác |
| `outstanding_bytes` | Payload/response còn in-flight | Tổng retained heap/RSS |
| `task_success_total` | Attempts hoàn tất bình thường | Output đã commit |
| `task_failure_total{kind=...}` | Attempts thất bại theo loại | Số record nghiệp vụ mất |
| `retry_attempts_total` | Số lần thử lại | Số transaction mới |
| `time_to_complete_seconds` | Phân bố task latency | Thời gian publish cuối |
| `queue_wait_seconds` | Độ trễ đợi worker | Hiệu lực nghiệp vụ |
| `run_required_units_missing` | Số logical units chưa đủ kết quả | Nguyên nhân mất dữ liệu |
| `fan_in_merge_seconds` | Chi phí merge/dedup/validation | Sink đã ghi bền vững |
| `publication_commit_seconds` | Thời gian commit publication | Mọi cache đã refresh |
| `source_lag` / `watermark_lag` | Tiến độ so với nguồn/event time | Đã nhận mọi event vật lý |

Nên liên kết log/trace bằng `runId`, `unitId`, `attemptId` và correlation ID, nhưng **không** dùng `eventId`/raw payload làm metric label có cardinality vô hạn. Log có thể lặp/mất; số giao dịch chính xác cần dựa vào committed ledger/result.

### 22.1. Phân biệt task latency và fan-in latency

```text
Task P0: 1s
Task P1: 2s
Task P2: 9s

Nếu cùng khởi động:
  Fan-in >= khoảng 9s (+ overhead)
  Không phải 1 + 2 + 9 = 12s
```

Với các tác vụ phụ thuộc, tổng critical path khác với max đơn giản. Ví dụ đọc metadata → rồi mới fetch detail có chain phụ thuộc. Nên đo **critical path**, queue wait, network time, CPU time và commit latency riêng để tối ưu đúng điểm nghẽn.

### 22.2. p99 toàn cụm không phải trung bình các p99

Khi một partition bị skew, p99 của nó có thể lớn dù trung bình toàn cụm thấp. Không lấy trung bình p99 của từng worker như p99 global; dùng histogram phân bố với bucket/semantics phù hợp hoặc dữ liệu mẫu đủ để tính percentile đúng.

### 22.3. Backpressure alert

Đặt cảnh báo khi:

- Queue depth/bytes tăng đều;
- Nhiều submission bị reject;
- Timeouts/retries vượt budget;
- Executor active threads luôn chạm giới hạn;
- Sink p99 và commit latency tăng;
- Source lag/watermark lag tăng dù CPU không cao;
- Số missing required units không giảm tới deadline.

**Không tăng concurrency một cách mù quáng**: nếu nguyên nhân là sink rate limit, thêm thread có thể làm timeout và áp lực memory nặng hơn.

## 23. Lỗi thường gặp khi tập hợp nhiều tác vụ

1. **Dùng `allOf` như thể nó trả `List<T>`.** Kết quả của nó là `CompletableFuture<Void>`.
2. **Gọi `allOf.join()` rồi bỏ qua exception và vẫn publish.** Barrier exceptional là thất bại.
3. **Chỉ báo một exception từ `allOf`, không giữ lỗi theo từng partition.** Khó khôi phục.
4. **Thay required failure bằng `List.of()` trong `exceptionally`.** Biến thiếu nguồn thành kết quả 0.
5. **Nhầm `whenComplete` với `handle`.** Callback quan sát không tự recovery.
6. **Dùng `anyOf` để gom các partition có dữ liệu khác nhau.** Chọn một phần, mất các phần còn lại.
7. **Nghĩ `anyOf` luôn trả thành công đầu tiên.** Nó có thể trả exception đầu tiên.
8. **Gọi `isDone` rồi tin task đã success.** Done có thể là exceptional/cancelled.
9. **Dùng `get(timeout)` và nghĩ đã hủy task vật lý.** Nó chỉ giới hạn thời gian chờ.
10. **Gắn `orTimeout` rồi suy rằng database đã rollback.** Task nền vẫn có thể commit.
11. **Gọi `cancel(true)` trên CompletableFuture như cam kết interrupt công việc.** Không có bảo đảm ấy.
12. **Chỉ định timeout riêng trên một future chia sẻ mà không xét ảnh hưởng consumer khác.** Trạng thái chung bị đổi.
13. **Quên xử lý `RejectedExecutionException` khi submit.** Một required unit mất khỏi tập theo dõi.
14. **Dùng `newFixedThreadPool` và tưởng queue mặc định đã bounded.** Có thể tích tụ rất nhiều task.
15. **Tạo một future cho mỗi record của luồng vô hạn.** RAM/queue tăng không kiểm soát.
16. **Dùng `Thread.sleep` trên worker pool để chờ retry backoff.** Chiếm thread xử lý.
17. **Cho task gọi `join` chờ task khác trong cùng pool một thread.** Starvation/deadlock.
18. **Dựa vào completion order như thứ tự event time/partition.** Scheduler không mang business semantics.
19. **Ghi vào `ArrayList` global trong `whenComplete` đồng thời.** Data race và dữ liệu không định danh.
20. **Dùng `ConcurrentHashMap` rồi coi mutable value có update nguyên tử.** Race ở cấp object value vẫn có thể xảy ra.
21. **Cộng partial sum của nhiều retry attempts.** Nhân đôi dữ liệu.
22. **Không dedup cùng event ID xuất hiện ở nhiều source partitions.** Tổng sai khi redelivery/repartition.
23. **Dedup theo orderId thay vì event ID/revision.** Làm mất correction hợp lệ.
24. **Gộp nhiều currency hoặc reference version.** Sai phạm vi/đơn vị.
25. **Coi số task SUCCEEDED là số unit đã COMMITTED.** Thiếu durable marker.
26. **Công bố partial result là FINAL khi một required partition còn lỗi.** Dashboard nhìn thấy báo cáo thiếu.
27. **Coi future normal completion là bằng chứng quality gate.** Join fanout/schema/overflow vẫn có thể sai.
28. **Nuốt `InterruptedException` rồi tiếp tục như run thành công.** Vi phạm cancellation policy.
29. **Giữ `Throwable.getMessage()` làm nhãn metrics.** Có thể rò dữ liệu, bùng cardinality.
30. **Chỉ test đường thành công, không test timeout sau commit.** Bỏ qua một nguồn duplicate rất nguy hiểm.
31. **Gắn một fallback mặc định cho cả lỗi permanent và transient.** Che bug/data corruption.
32. **Lẫn `CompletableFuture` với distributed streaming runtime.** Future không có watermark/checkpoint/source replay.
33. **Không shutdown executor.** Thread/resource tồn tại vượt vòng đời run.
34. **Tuyên bố “exactly once” chỉ vì `allOf` chạy một lần.** Replay và transaction ngoài JVM vẫn có thể tạo effect trùng.

## 24. Bài tập vận dụng

**Bài 1 — Nhận diện quan hệ.** Cho ba thao tác: đọc orders, đọc product reference và fetch payment theo `order.paymentId`. Với từng cặp, chọn `thenCombine` hay `thenCompose` và giải thích.

**Bài 2 — `runAsync` và `supplyAsync`.** Một task chỉ dọn cache, một task trả `PartitionResult`. Chọn API nào? Vì sao tránh ghi kết quả chung vào global `ArrayList`?

**Bài 3 — `get` và `join`.** Mô tả các loại exception liên quan; vì sao gọi `join` trên future chưa xong có thể block và gây starvation?

**Bài 4 — `allOf`.** Ba future xong tại t=1s,2s,5s. Khi nào barrier có thể hoàn tất? Kiểu kết quả của barrier là gì?

**Bài 5 — Một lỗi trong `allOf`.** P0/P1 thành công, P2 exceptional. `allOf.join()` sẽ thế nào? Các task P0/P1 có tự bị cancel không?

**Bài 6 — Tập hợp đủ lỗi.** Có P3 lỗi schema, P7 timeout và P15 rate-limited. Xây dựng `Outcome(unitId,result,errorKind)` và mô tả cách dùng `handle` + `allOf` giữ cả ba lỗi.

**Bài 7 — `whenComplete`.** Tại sao ghi log trong `whenComplete` không tương đương recovery? So với `exceptionally` và `handle`.

**Bài 8 — Fallback.** Một required sales partition timeout. Có được dùng `exceptionally(e -> List.of())` không? Nêu trường hợp fallback tương đương hợp lệ.

**Bài 9 — `anyOf`.** Future A lỗi ở 100 ms, Future B thành công ở 200 ms. `anyOf(A,B)` trả gì? Làm sao thiết kế first-success semantics thực sự?

**Bài 10 — First-success read.** Khi đọc cùng reference snapshot từ hai replica, những điều kiện consistency/version nào phải được xác minh trước khi chọn response nhanh nhất?

**Bài 11 — Timeout.** Phân biệt `get(2,SECONDS)`, `orTimeout(2,SECONDS)` và `completeOnTimeout(default,2,SECONDS)`. Task nền có chắc bị ngắt không?

**Bài 12 — Cancellation.** User hủy run khi hai task đang ghi sink. Vì sao `CompletableFuture.cancel(true)` không tự rollback? Mô tả cleanup và kiểm tra commit markers.

**Bài 13 — Uncertain commit.** HTTP write request timeout nhưng database có thể đã commit. Thiết kế idempotency key và cách kiểm tra để tránh ghi gấp đôi.

**Bài 14 — Overload.** Executor 8 thread/queue 64 bị đầy khi cần submit unit thứ 73. Tại sao phải bắt `RejectedExecutionException` ở caller và giữ unit trong expected set?

**Bài 15 — Byte budget.** Một queue 64 task nhưng mỗi payload 10 MiB. Có thể giữ ít nhất bao nhiêu byte payload chỉ riêng queue ở kịch bản đó? Vì sao cần giới hạn cả in-flight payload?

**Bài 16 — Deadlock/starvation.** Pool có một thread; outer future chạy trên pool đó rồi `join` inner future cũng submit vào cùng pool. Phân tích lý do bị kẹt và viết lại quan hệ bằng `thenCompose`.

**Bài 17 — Java demo.** Chạy `AsyncFanInDemo` và giải thích `businessAttempts=7`, `uniqueEvents=6`, `totalCents=4600`.

**Bài 18 — Partial failure.** Trong demo, P3 lỗi nhưng P0–P2 thành công. Vì sao `finalCandidate=false`? Có thể giữ partial data ở đâu để retry mà không công bố thiếu?

**Bài 19 — Duplicate conflict.** Thay bản E-03 ở P2 từ 300 thành 301. Điều gì xảy ra ở fan-in? Vì sao không được giữ một bản tùy theo thứ tự hoàn tất?

**Bài 20 — Completion order.** Thêm độ trễ giả lập khác nhau vào P0/P1/P2 sao cho P2 xong trước P0. Kết quả tổng và thứ tự print của demo có được phép thay đổi không?

**Bài 21 — Retry unit.** P2 retry ba attempts. Thiết kế `workUnitId`/`attemptId` và commit marker để chỉ lấy một partial.

**Bài 22 — Error policy.** Phân loại schema error, 503, rate limit, duplicate ID conflict, sink commit unknown và cancellation vào RETRY/STOP/QUARANTINE/UNKNOWN.

**Bài 23 — Multi-currency.** Thêm các record EUR. Thiết kế `GroupKey(currency,category)`, kiểm tra vì sao `totalCents` toàn cục không còn mang một currency cụ thể.

**Bài 24 — Partial average.** P0 có `sum=100,count=2`, P1 có `sum=900,count=9`. Gộp trung bình đúng theo sum/count và giải thích vì sao average của averages sai.

**Bài 25 — COUNT DISTINCT.** P0 có {E1,E2}, P1 có {E2,E3}. Tính unique global và thiết kế dedup cross-partition.

**Bài 26 — Streaming window.** Một cửa sổ phát EARLY=300, ON_TIME=450, FINAL=500 dưới full-value upsert. Consumer giữ bao nhiêu? Vì sao không cộng ba revision?

**Bài 27 — Watermark.** Một enrichment future giữ sự kiện của cửa sổ còn pending, trong khi watermark đã tới ngưỡng FINAL. Engine cần xem những policy nào trước khi xóa window state?

**Bài 28 — Multi-sink.** Database commit thành công, webhook notification thất bại. Có thể coi hai sink atomic không? Đề xuất outbox và idempotent relay.

**Bài 29 — Monitoring.** Đề xuất metrics phân biệt submission, queue wait, task latency, retry, committed unit, source lag, publication commit và outstanding bytes.

**Bài 30 — Fault injection.** Lập bảng kết quả đúng khi crash trước submit, sau submit, sau staging, trước transaction commit, sau commit trước ACK và sau publication trước notification.

**Bài 31 — Correctness test.** Tạo một baseline tuần tự cho dataset 100.000 event, rồi fan-out trên nhiều mức concurrency. Đối chiếu `SUM/COUNT` theo group và kiểm tra output không phụ thuộc completion order.

**Bài 32 — Review kiến trúc.** Đánh giá đoạn giả mã:

```java
for (Event event : events) {
    CompletableFuture.supplyAsync(() -> write(event))
        .exceptionally(e -> null);
}
publishFinal();
```

Liệt kê ít nhất sáu lỗi về completion, error swallowing, bounded concurrency, idempotency, durable commit, source progress và publication.

### Gợi ý bài 9

```text
A: exceptional completion at 100ms
B: successful completion at 200ms

anyOf(A,B) => exceptional completion từ A.
Không phải B dù B thành công sau đó.
```

Để chọn first successful, cần một thuật toán hoặc utility có hợp đồng rõ: bỏ qua các failure riêng lẻ, tiếp tục chờ ứng viên còn lại, fail khi **tất cả** fail và quản lý timeout/hủy những call không còn cần thiết.

### Gợi ý bài 15

```text
64 task × 10 MiB = 640 MiB payload
```

Đây mới là giả định riêng payload của queue. Còn task đang chạy, request buffers, result retained, object headers, GC và native memory. Queue bounded theo số phần tử không đủ để khẳng định tổng bộ nhớ dưới 640 MiB.

### Gợi ý bài 32

```text
Không đợi futures kết thúc;
Không thu failure theo ID;
exceptionally(e -> null) che lỗi required;
Không giới hạn task/in-flight bytes;
Không có idempotency với external sink;
Không có transaction/commit markers;
Không có deadline/cancellation/cleanup;
publishFinal() chạy dù sink còn pending hoặc failed;
Không kiểm chứng source scope/reconciliation.
```

Một cách viết lại cần nhận diện **tập required units**, tạo future có bounded concurrency, thu typed outcomes, retry theo policy, validate, commit durable rồi mới publish. Không chỉ thêm `allOf` mà giữ các lỗi còn lại.

## 25. Ghi nhớ

**Tập hợp kết quả bất đồng bộ là một bài toán về tính đúng, không chỉ về tốc độ.** `supplyAsync` khởi chạy công việc, `thenApply/thenCompose/thenCombine` biểu diễn phụ thuộc, `allOf` tạo barrier hoàn tất còn `anyOf` lấy kết quả hoàn tất sớm, kể cả khi đó là lỗi. `exceptionally` khôi phục bằng fallback, `handle` chuyển success/failure thành outcome, `whenComplete` chủ yếu để quan sát. **Không** biến một lỗi required source thành kết quả rỗng rồi tính đó là thành công.

Trong **DATA_PROCESSING**, mỗi kết quả cần có **workUnitId, source scope, attemptId, logic/reference version**, khóa nhóm và currency. Khi fan-in, phải đối chiếu expected units, giữ mọi lỗi, khử trùng lặp theo identity, merge đúng `SUM/COUNT`, kiểm tra overflow và quan hệ join/window. Timeout/cancellation của `CompletableFuture` **không tự rollback** I/O; retry phải có deadline, backoff, idempotency và kiểm tra commit không rõ. Executor phải có concurrency/queue/byte budget và cơ chế backpressure thực sự.

Với batch, chỉ dùng một committed attempt mỗi unit; với streaming, không lấy completion order thay event time, không cộng các revision UPSERT như event mới; với phân tán, cần checkpoint, fencing và transactional publication. **Future hoàn tất ≠ công việc đã commit ≠ kết quả được phép nhìn thấy.** Một pipeline đáng tin phải qua đủ ba ranh giới: **thu hết các kết quả bắt buộc, xác minh tính đúng, và công bố nguyên tử sau khi output bền vững**.
