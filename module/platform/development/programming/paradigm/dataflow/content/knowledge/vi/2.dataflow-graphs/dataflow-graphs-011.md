# Phân biệt đồ thị cấp bản ghi với đồ thị cấp tác vụ

Trong lập trình **dataflow**, một hệ thống xử lý dữ liệu thường được mô tả bằng đồ thị có hướng: **nút** biểu diễn một thực thể xử lý hoặc dữ liệu; **cạnh** biểu diễn dòng dữ liệu hoặc quan hệ phụ thuộc. Nhưng câu hỏi “Đơn hàng `O-101` đã tạo ra kết quả nào?” khác hẳn câu hỏi “Tác vụ tổng hợp doanh thu phải chờ những tác vụ nào?”. Cả hai đều có thể cần một *đồ thị dataflow*, nhưng ở **mức chi tiết khác nhau**.

- **Đồ thị cấp bản ghi (record-level graph)** theo dõi các **bản ghi/sự kiện cụ thể** và quan hệ tạo ra chúng: bản ghi nào sinh ra bản ghi nào, bản ghi nào bị lọc, kết quả tổng hợp phụ thuộc vào những bản ghi đầu vào nào.
- **Đồ thị cấp tác vụ (task-level graph)** theo dõi các **đơn vị công việc thực thi** và phụ thuộc giữa chúng: tác vụ nào nhận dữ liệu từ đâu, tác vụ nào có thể chạy đồng thời, khi nào một tác vụ được lập lịch hoặc hoàn thành.

Hai đồ thị thường liên quan đến cùng một pipeline nhưng trả lời những câu hỏi khác nhau. Đồ thị cấp bản ghi hỗ trợ giải thích **nguồn gốc dữ liệu (lineage/provenance)** và tính đúng của kết quả; đồ thị cấp tác vụ hỗ trợ phân tích **lập lịch, phân vùng, đồng bộ và hiệu năng**.

> **Phạm vi thuật ngữ:** Không phải thư viện dataflow nào cũng gọi chính thức hai cách nhìn này là “record-level graph” và “task-level graph”. Trong bài, “cấp bản ghi” là đồ thị của *các thể hiện dữ liệu*; “cấp tác vụ” là đồ thị của *các thể hiện công việc*. Một **đồ thị toán tử (operator graph)** như `source → filter → map → aggregate` là cách nhìn logic ở giữa, không nên mặc nhiên coi mọi toán tử là một tác vụ runtime duy nhất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **nút dữ liệu** với **nút công việc**, cũng như ý nghĩa của cạnh ở mỗi cấp.
2. Từ một pipeline, phác họa đồ thị cấp bản ghi và đồ thị cấp tác vụ mà không đồng nhất hai cấp.
3. Giải thích fan-out, fan-in, `filter`, `join`, `groupBy`/`aggregate` và phân vùng ở từng cấp.
4. Xác định khi nào cần record lineage để tìm sai lệch dữ liệu và khi nào cần task graph để tìm điểm nghẽn hoặc phân tích lịch thực thi.
5. Liên hệ hai cấp đồ thị với `CompletableFuture`, xử lý stream và backpressure.

## 2. Ba lớp thường bị nhầm với nhau

Xét một pipeline xử lý đơn hàng:

```text
Nguồn đơn hàng → Kiểm tra hợp lệ → Tính thành tiền → Tổng hợp theo ngày → Lưu kết quả
```

Có ít nhất ba cách biểu diễn pipeline này:

| Cấp | Một nút đại diện cho | Một cạnh đại diện cho | Câu hỏi điển hình |
| --- | --- | --- | --- |
| **Đồ thị bản ghi** | Một record cụ thể, hoặc một phiên bản trung gian/kết quả của record | Quan hệ dữ liệu: đầu ra được sinh từ đầu vào nào | Tổng doanh thu ngày 06/12 gồm những đơn nào? |
| **Đồ thị toán tử logic** | `source`, `validate`, `map`, `aggregate`, `sink` | Loại dữ liệu có thể chảy giữa các bước xử lý | Pipeline có những phép biến đổi nào? |
| **Đồ thị tác vụ thực thi** | Một task/subtask cụ thể, thường gắn với một phân vùng, batch hoặc lần chạy | Phụ thuộc thực thi và trao đổi dữ liệu giữa các task | Task nào đang chạy, task nào phải chờ, dữ liệu chuyển qua partition nào? |

Ba lớp có quan hệ nhưng **không có ánh xạ một-một**. Một toán tử `map` có thể triển khai thành nhiều subtasks xử lý các phân vùng; một subtask xử lý hàng nghìn bản ghi; một bản ghi có thể đi qua nhiều toán tử hoặc nhiều task; một bản ghi tổng hợp có thể phụ thuộc hàng triệu bản ghi gốc.

Lưu ý thêm: có hệ thống gọi node của *operator DAG* là “task”, trong khi hệ thống khác chỉ dùng từ “task” cho một **đơn vị lập lịch vật lý**. Khi đọc tài liệu của một runtime, cần kiểm tra định nghĩa cụ thể trước khi suy luận về số luồng, số worker hay độ song song.

## 3. Ví dụ xuyên suốt: tổng hợp doanh thu

Giả sử dữ liệu đầu vào gồm ba đơn hàng ngày `2026-12-06`; đơn có `quantity <= 0` bị loại. Mỗi đơn hợp lệ tạo một bản ghi có `amount = quantity × unitPrice`, sau đó các bản ghi được cộng theo ngày.

| Record đầu vào | Ngày | `quantity` | `unitPrice` (USD) | Kết quả |
| --- | --- | ---: | ---: | --- |
| `O-101` | 2026-12-06 | 2 | 30 | Hợp lệ, `amount = 60` |
| `O-102` | 2026-12-06 | 0 | 20 | Không hợp lệ, bị loại |
| `O-103` | 2026-12-06 | 1 | 50 | Hợp lệ, `amount = 50` |

Vậy tổng doanh thu đầu ra cho ngày này là **110 USD**, được đóng góp bởi `O-101` và `O-103`.

### 3.1. Cùng pipeline ở cấp toán tử

```mermaid
flowchart LR
    S[Source] --> V[Validate / Filter]
    V --> M[Map: tính amount]
    M --> A[Aggregate: group by day]
    A --> K[Sink]
```

Đây là **sơ đồ logic**: nó diễn đạt các phép biến đổi và quan hệ đầu vào/đầu ra giữa chúng. Hình này chưa cho biết có bao nhiêu đơn cụ thể, bao nhiêu task hoặc bao nhiêu luồng.

### 3.2. Đồ thị cấp bản ghi: truy vết từng dữ liệu cụ thể

```mermaid
flowchart LR
    R1["Đơn O-101: 2 × 30"] -->|validate| V1["O-101 hợp lệ"]
    V1 -->|map| A1["Ngày 06/12, amount = 60"]
    R2["Đơn O-102: 0 × 20"] -->|validate| X["Bản ghi bị loại: quantity = 0"]
    R3["Đơn O-103: 1 × 50"] -->|validate| V3["O-103 hợp lệ"]
    V3 -->|map| A3["Ngày 06/12, amount = 50"]
    A1 -->|contributes to| T["Tổng ngày 06/12 = 110"]
    A3 -->|contributes to| T
```

**Cách đọc:** mỗi hộp là *một thể hiện dữ liệu*, bao gồm record gốc, phiên bản sau biến đổi, bản ghi bị loại hoặc kết quả tổng hợp; chữ trên cạnh chỉ phép biến đổi/quan hệ. Hình cho thấy kết quả `110` được tạo từ hai record có `amount` là `60` và `50`. Nhánh `O-102` kết thúc ở kết quả loại bỏ, nên **không** đóng góp vào tổng. Trong hệ thống thực tế, một `filter` có thể chỉ bỏ record mà không phát bản ghi “bị loại”; ở đây hộp đó được dùng để minh họa quyết định, hoặc tương ứng với một luồng lỗi nếu ứng dụng có ghi nhận.

Ở cấp này, câu hỏi quan trọng gồm:

- Bản ghi nguồn nào góp vào kết quả cuối?
- Record nào biến mất vì điều kiện lọc, hoặc sinh ra nhiều bản ghi do một phép `flatMap`?
- Khi một số liệu sai, phải truy về những đầu vào và phiên bản trung gian nào?
- Nếu cần xử lý lại một đầu vào, những đầu ra nào có khả năng bị ảnh hưởng?

**Giới hạn:** đồ thị cấp bản ghi không tự chỉ ra có bao nhiêu worker được chạy. Một worker hoàn toàn có thể xử lý `O-101` rồi `O-103` tuần tự, dù chúng là hai nhánh độc lập về dữ liệu.

### 3.3. Đồ thị cấp tác vụ: phụ thuộc giữa các đơn vị công việc

Giả sử nguồn được chia thành hai phân vùng: `P0` chứa `O-101`, `O-102`; `P1` chứa `O-103`. Runtime tạo hai tác vụ thực thi `validate + map` và một tác vụ tổng hợp:

```mermaid
flowchart LR
    S0["Task nguồn P0"] --> T0["Task validate + map P0"]
    S1["Task nguồn P1"] --> T1["Task validate + map P1"]
    T0 -->|Dữ liệu ngày 06/12| G["Task aggregate ngày 06/12"]
    T1 -->|Dữ liệu ngày 06/12| G
    G --> W["Task ghi kết quả"]
```

**Cách đọc:** mỗi hộp là một task/subtask cụ thể; các cạnh cho biết **trao đổi dữ liệu và phụ thuộc thực thi**. Hai task `validate + map` có thể được lập lịch độc lập nếu đủ tài nguyên. Task tổng hợp phải tiếp nhận các đóng góp từ cả hai phân vùng trước khi coi tổng **cuối cùng của batch** là hoàn chỉnh.

Ở pipeline streaming, task tổng hợp có thể **bắt đầu chạy và cập nhật trạng thái** ngay khi nhận record đầu tiên, thay vì đợi toàn bộ task nguồn kết thúc. Cạnh vào task tổng hợp lúc này mô tả **dòng dữ liệu liên tục**, không nhất thiết là hàng rào đợi upstream hoàn tất. Để kết luận khi nào phát tổng cuối theo cửa sổ thời gian, cần biết quy tắc window, watermark/triggers và xử lý dữ liệu đến muộn.

Số task trong hình chỉ là một **cấu hình giả định**. Runtime có thể gộp `validate` và `map` thành một task, mở rộng `aggregate` thành nhiều subtasks theo khóa, hoặc tái phân vùng dữ liệu qua network. Không thể suy số task thực tế chỉ từ sơ đồ toán tử logic.

## 4. Bảng phân biệt hai cấp đồ thị

| Khía cạnh | Cấp bản ghi | Cấp tác vụ |
| --- | --- | --- |
| **Đơn vị nút** | Một record/sự kiện hoặc một record kết quả | Một tác vụ, subtask, partition-task hay lần chạy công việc |
| **Nghĩa của cạnh** | Quan hệ sinh dữ liệu, tiêu thụ, đóng góp hoặc lineage | Phụ thuộc đầu vào, chuyển dữ liệu, điều kiện sẵn sàng để thực thi |
| **Số nút** | Thường tăng theo lượng dữ liệu thực tế và số biến đổi | Thường liên hệ với số stage, số partition, mức song song và lần chạy |
| **Thời gian** | Record/sự kiện cụ thể xuất hiện và biến đổi khi nào | Task được lập lịch, bắt đầu, chờ, chạy và hoàn tất khi nào |
| **Fan-out** | Một record tạo nhiều record hoặc được nhiều phép xử lý tiêu thụ | Một task cung cấp đầu ra cho nhiều task downstream |
| **Fan-in** | Nhiều record tạo một record tổng hợp/join | Nhiều task cung cấp dữ liệu cho một task/nhóm task |
| **Thích hợp để tìm** | Sai lệch kết quả, nguồn gốc dữ liệu, bản ghi thiếu/trùng | Điểm nghẽn, phụ thuộc, tải lệch, phân vùng, lịch chạy, retry task |
| **Rủi ro khi đọc sai** | Nhầm lineage thành thứ tự thực thi hoặc máy chạy | Nhầm cạnh task thành quan hệ một-một giữa các bản ghi |

**Phép tự kiểm tra:** Nếu thay `O-101` bằng `O-999` nhưng giữ nguyên cấu trúc pipeline và cấu hình parallelism, **đồ thị bản ghi** sẽ thay đổi danh tính các nút record; **đồ thị tác vụ** có thể giữ nguyên hình dạng. Nếu tăng parallelism từ 2 lên 4 và không đổi dữ liệu, **đồ thị tác vụ** có thể có nhiều subtask hơn; quan hệ nguồn gốc của record đầu ra **có thể vẫn giống** nếu kết quả và logic biến đổi không đổi.

## 5. Fan-out, fan-in, filter và join ở hai cấp

### 5.1. Fan-out không nhất thiết là tăng số task

Một record có thể được dùng cho cả tính tổng tiền và phát hiện gian lận:

```text
Record O-101 ──> [amount record]
             └──> [fraud-score record]
```

Đây là **fan-out cấp bản ghi**: cùng một record nguồn dẫn tới hai kết quả. Hai phép xử lý có thể nằm trong một task, hoặc được phân phối tới các task khác nhau. Ở đồ thị cấp tác vụ, fan-out là **một task gửi dữ liệu tới nhiều task**; tùy runtime, đó có thể là broadcast (cùng record tới mọi downstream), chia tuyến theo khóa, round-robin hoặc trao đổi dữ liệu theo quy tắc khác.

### 5.2. Fan-in không chỉ là hai mũi tên chụm lại

Trong ví dụ doanh thu, `amount=60` và `amount=50` góp vào **một record tổng = 110**: fan-in cấp bản ghi. Ở cấp tác vụ, `Task P0` và `Task P1` cùng cung cấp dữ liệu cho `Task aggregate` là fan-in về **kênh đầu vào/quan hệ phụ thuộc**. Hai upstream không nhất thiết phải kết thúc cùng lúc.

Với `join`, còn phải trả lời **ghép theo khóa nào** và **khi nào đủ dữ liệu**. Ví dụ một đơn hàng `O-101` ghép với tỷ giá của cùng ngày để tạo record đã quy đổi. Nếu một ngày có nhiều bản ghi tỷ giá, join có thể tạo nhiều dòng; nếu thiếu tỷ giá, inner join có thể không tạo dòng nào. Đồ thị record lineage cần ghi đúng các đầu vào tạo nên từng dòng kết quả. Đồ thị task cho biết join được phân vùng, trao đổi dữ liệu và thực thi ở đâu.

### 5.3. Filter làm mất nhánh dữ liệu, không nhất thiết ngừng task

`O-102` bị lọc vì `quantity = 0` nghĩa là nó **không sinh record ở luồng chính**. Task `filter` vẫn tiếp tục xử lý những record khác. Do đó “một record dừng” không có nghĩa “một task đã kết thúc”. Khi có side output hoặc dead-letter queue, record bị loại có thể tạo **record lỗi** ở một nhánh khác.

## 6. Từ đồ thị logic sang tác vụ vật lý

Một operator graph chỉ mô tả **hợp đồng biến đổi**, còn việc biến nó thành task graph phụ thuộc cơ chế thực thi. Các bước thường gặp:

1. **Chia dữ liệu:** nguồn được chia theo file, partition, offset, range, key hoặc cửa sổ. Mỗi đơn vị có thể được gán cho một hoặc nhiều task theo lịch thực thi.
2. **Tạo/ghép tác vụ:** runtime có thể gộp các operator nối tiếp (operator fusion/chaining) trong cùng subtask để giảm chi phí truyền và lập lịch.
3. **Phân phối đầu ra:** edge `map → groupBy` có thể cần *shuffle* để các record cùng khóa hội tụ về một nhóm task xử lý trạng thái/aggregate.
4. **Lập lịch và chạy:** task được đặt trên thread, process, máy hoặc worker phù hợp; có thể chạy đồng thời, theo đợt hoặc nối tiếp tùy phụ thuộc và tài nguyên.
5. **Hoàn tất hoặc phát kết quả:** batch cần xác định khi dữ liệu đầu vào đã hết; stream có thể xuất kết quả từng phần, theo trigger/window hoặc cập nhật liên tục.

Ví dụ cùng một pipeline `source → filter → map → groupBy → sink`:

- **Logic:** 5 operator trong một đồ thị.
- **Vật lý giả định:** 4 subtask đọc và lọc dữ liệu, 2 subtask aggregate theo khóa, 1 subtask ghi dữ liệu. Số task cụ thể còn tùy cấu hình và optimizer.
- **Bản ghi:** một triệu đơn đầu vào có thể sinh nhiều thể hiện bản ghi trung gian và hàng nghìn kết quả tổng hợp. Không có lý do gì phải tạo một triệu *task* tương ứng với một triệu record.

**Điểm cẩn thận:** Một số API thực sự tạo một `CompletableFuture` cho mỗi record. Khi đó *mỗi record cũng có một task bất đồng bộ* ở mức API; nhưng một future không đồng nghĩa một thread, và các future vẫn có thể được executor giới hạn số worker. Ranh giới hai cấp là **ngữ nghĩa của nút đang vẽ**, không phải quy tắc cứng “mỗi record luôn chạy trong một task dùng chung”.

## 7. Ví dụ Java: cùng dữ liệu, hai lớp phụ thuộc

Ví dụ Java 17 sau mô phỏng chuyển đổi ba đơn hàng thành hai record hợp lệ, rồi tổng hợp thành một record doanh thu. `CompletableFuture` diễn đạt phụ thuộc của các **công việc bất đồng bộ**; `Line` và `DailyTotal` là **dữ liệu** do các công việc tạo ra.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.Collectors;

public class TwoGraphLevels {
    record Order(String id, String day, int quantity, int unitPrice) {}
    record Line(String sourceOrderId, String day, int amount) {}
    record DailyTotal(String day, int amount, List<String> sourceIds) {}

    static Optional<Line> validateAndMap(Order o) {
        if (o.quantity() <= 0 || o.unitPrice() < 0) {
            return Optional.empty();
        }
        return Optional.of(new Line(
            o.id(), o.day(), o.quantity() * o.unitPrice()
        ));
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("O-101", "2026-12-06", 2, 30),
            new Order("O-102", "2026-12-06", 0, 20),
            new Order("O-103", "2026-12-06", 1, 50)
        );

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            // Mỗi future biểu diễn một công việc xử lý một đơn cụ thể.
            List<CompletableFuture<Optional<Line>>> futures = orders.stream()
                .map(o -> CompletableFuture.supplyAsync(
                    () -> validateAndMap(o), executor
                ))
                .toList();

            // Quan hệ giữa các công việc: tổng hợp chờ các xử lý đầu vào.
            CompletableFuture<Void> ready = CompletableFuture.allOf(
                futures.toArray(new CompletableFuture[0])
            );

            CompletableFuture<List<DailyTotal>> totals = ready.thenApply(
                ignored -> {
                    List<Line> validLines = futures.stream()
                        .map(CompletableFuture::join)
                        .flatMap(Optional::stream)
                        .toList();

                    Map<String, List<Line>> byDay = validLines.stream()
                        .collect(Collectors.groupingBy(
                            Line::day, TreeMap::new, Collectors.toList()
                        ));

                    List<DailyTotal> result = new ArrayList<>();
                    byDay.forEach((day, lines) -> result.add(new DailyTotal(
                        day,
                        lines.stream().mapToInt(Line::amount).sum(),
                        lines.stream().map(Line::sourceOrderId).toList()
                    )));
                    return result;
                }
            );

            System.out.println(totals.join());
            // [DailyTotal[day=2026-12-06, amount=110,
            //             sourceIds=[O-101, O-103]]]
        } finally {
            executor.shutdown();
        }
    }
}
```

Nhìn vào chương trình theo hai lớp:

- **Công việc:** có ba future xử lý đầu vào, `allOf` biểu diễn điểm đồng bộ, và `thenApply` tính tổng sau khi các future hoàn tất thành công. Executor hai luồng giới hạn số việc có thể chạy đồng thời tại thời điểm đó; nó không quyết định có bao nhiêu bản ghi kết quả.
- **Bản ghi:** `O-101 → Line(amount=60)`, `O-102 → (không có Line)`, `O-103 → Line(amount=50)`, rồi hai `Line` đóng góp vào `DailyTotal(amount=110)`. Trường `sourceIds` giữ dấu vết đóng góp ở ví dụ nhỏ này.

Ví dụ mang tính giáo dục: mã tạo một future cho mỗi đơn, giữ toàn bộ dữ liệu trong bộ nhớ và dùng `int` cho tiền. Khi xử lý dữ liệu lớn, cần giới hạn công việc đang chờ, có chiến lược lỗi/timeout, dùng kiểu số tiền phù hợp và mô hình streaming hoặc batch theo phân vùng. `CompletableFuture.allOf` **không cung cấp backpressure kiểu request/demand** cho producer.

## 8. Streaming: một đồ thị task, rất nhiều record đi qua

Trong Reactive Streams, một `Publisher` có thể phát rất nhiều phần tử; các operator lọc, biến đổi, chia luồng, ghép và tổng hợp tạo ra nhiều **quan hệ record** trên một **cấu trúc xử lý** tương đối ổn định. Một subscriber gửi `request(n)` để công bố số phần tử muốn nhận; mức độ backpressure thực tế qua từng toán tử và kênh phụ thuộc thư viện, cấu hình và ranh giới tích hợp.

```text
Luồng Order → filter(valid) → map(amount) → groupBy(day) → aggregate → Sink
              (nhiều record/s)                 (trạng thái)
```

Hãy phân biệt rõ:

1. **Đồ thị task/operator** cho biết stage nào nối stage nào, các đường đi qua buffer, queue hoặc partition, số subtask và khả năng vận hành.
2. **Record lineage** cho biết từng event đã đi qua nhánh nào, có bị lọc hoặc được ghép vào kết quả của cửa sổ nào.
3. **Backpressure** xuất hiện do tốc độ upstream và khả năng tiêu thụ downstream không khớp. Nó thường được chẩn đoán qua task/operator graph và các chỉ số queue, throughput, thời gian chờ. Để giải thích *vì sao một record trễ*, còn cần biết dấu vết record hoặc trace tương ứng.

Với tổng hợp theo ngày trên stream vô hạn, không thể đơn giản chờ “mọi record của mọi ngày” mà không xác định chính sách đóng kỳ. Cần xem event time, window, watermark, sự kiện đến muộn, trạng thái và cơ chế cập nhật đầu ra. Một bản ghi tổng ngày có thể được phát nhiều phiên bản (partial/update/final), nên **lineage** phải gắn với **phiên bản kết quả và quy tắc cửa sổ** nếu mục tiêu là kiểm toán chính xác.

## 9. Quan hệ giữa đồ thị bản ghi, tác vụ và hệ thống phân tán

Trong xử lý phân tán, các bản ghi có thể đi qua các tác vụ ở nhiều node khác nhau:

```mermaid
flowchart LR
    subgraph W1[Worker 1]
        P0["Task map P0"]
    end
    subgraph W2[Worker 2]
        P1["Task map P1"]
    end
    subgraph W3[Worker 3]
        A["Task aggregate: key = 06/12"]
    end
    P0 -->|shuffle theo day| A
    P1 -->|shuffle theo day| A
```

Hai task `map` có thể cùng xử lý nhiều record nhưng nằm trên các worker khác nhau. `shuffle` chuyển record có cùng khóa về task tổng hợp; chính **cơ chế phân phối** này tạo chi phí mạng, buffer và khả năng mất cân bằng tải (*data skew*).

Nếu ngày `06/12` có hàng triệu record nhưng những ngày khác rất ít, việc dùng `day` làm khóa có thể dồn phần lớn công việc về một task. Đồ thị tác vụ giúp thấy **task nào nóng** và ở đâu có shuffle; đồ thị bản ghi giúp thấy **những record nào thuộc khóa nóng**. Có thể giảm skew bằng chia nhỏ tổng hợp cục bộ và kết hợp kết quả nếu phép toán hỗ trợ gộp, nhưng phải xét đúng ngữ nghĩa, nhất là với trung bình, phần tử duy nhất, thứ tự hoặc window.

Khi retry, runtime có thể chạy lại một task và xử lý lại bản ghi. Vì vậy cần tách **lần xử lý** khỏi **danh tính record logic**: một record có thể được xử lý nhiều lần nhưng hệ thống hướng tới kết quả cuối không bị nhân đôi theo ngữ nghĩa delivery/checkpoint/transaction được thiết kế. Không được mặc định chỉ nhìn một cạnh trong task graph là đủ để khẳng định “exactly once”.

## 10. Chọn cấp đồ thị khi tìm lỗi

| Vấn đề quan sát được | Ưu tiên nhìn | Những thông tin cần thu thập |
| --- | --- | --- |
| Tổng doanh thu sai 30 USD | **Record graph** | `sourceId`, record trung gian, điều kiện lọc, phép join/aggregate, phiên bản đầu ra |
| Một đơn hợp lệ biến mất | **Record graph** | Nhánh `filter`, side output, offset, dead-letter queue, ID đầu vào/đầu ra |
| Một task dùng CPU 100%, các task khác nhàn rỗi | **Task graph** | Partition/key, độ lệch phân phối, CPU, queue, mức song song, shuffle |
| Throughput giảm và hàng đợi tăng | **Task graph** | Tốc độ upstream/downstream, mức demand, buffer, độ trễ từng stage |
| Nhiều output bị trùng sau restart | **Cả hai** | Record ID và lineage, retry task, offset/checkpoint, giao dịch ghi sink |
| Một record rất chậm dù toàn pipeline còn nhanh | **Cả hai** | Trace thời điểm record đi qua các task, queue wait, sự kiện đến muộn |

Lưu ý rằng record lineage cho hàng triệu hoặc hàng tỷ record có thể tốn rất nhiều chi phí lưu trữ và quan sát. Các hệ thống thực tế thường dùng định danh, metadata, logs, tracing, sampling, lineage ở cấp dataset hoặc ghi lineage chi tiết có chọn lọc, tùy yêu cầu kiểm toán. Task graph thường dễ biểu diễn gọn hơn nhưng không thay thế được lịch sử bản ghi cụ thể.

## 11. Bài tập thực hành

**Bài toán.** Một pipeline nhận bốn sự kiện click:

| ID | User | Loại sự kiện | Thời điểm |
| --- | --- | --- | --- |
| `C1` | `U1` | `click` | 10:00 |
| `C2` | `U2` | `view` | 10:01 |
| `C3` | `U1` | `click` | 10:02 |
| `C4` | `U2` | `click` | 10:03 |

Pipeline `source → filter(type == click) → keyBy(user) → count → sink` đếm click theo user. Giả sử dữ liệu chia làm hai partition, `P0 = {C1, C2}` và `P1 = {C3, C4}`.

1. Vẽ **đồ thị bản ghi**: `C2` bị loại; `C1` và `C3` đóng góp vào kết quả `U1 = 2`; `C4` đóng góp vào `U2 = 1`. Chú thích output có được cập nhật từng lần click hay chỉ phát tổng cuối.
2. Vẽ **đồ thị tác vụ**: hai task đọc và lọc theo partition, sau đó `keyBy(user)` chuyển record tới các task đếm. Chỉ ra các cạnh shuffle và giải thích vì sao `U1` phải được tập hợp đúng khóa.
3. Nếu `U1` phát 100.000 sự kiện/giây và `U2` chỉ phát 10 sự kiện/giây, xác định đồ thị nào giúp tìm **data skew** và cần đo chỉ số gì.
4. Nếu kết quả `U1 = 3` dù chỉ có hai click hợp lệ, nêu cách kiểm tra lại **record ID, duplicate, retry và ngữ nghĩa xử lý/ghi**.

**Gợi ý kiểm tra:** đầu ra đúng là `U1 = 2`, `U2 = 1`; `C2` không có trong đóng góp click. Mức song song của task không quyết định số click, và sự kiện lặp do retry cần được xử lý theo cơ chế đảm bảo đúng của pipeline.

## 12. Ghi nhớ

Hãy luôn làm rõ **“nút của đồ thị là cái gì?”** trước khi đọc các cạnh:

- **Đồ thị cấp bản ghi:** *dữ liệu cụ thể nào sinh ra dữ liệu nào?* Phù hợp với lineage, truy nguyên, kiểm chứng và lỗi thiếu/trùng bản ghi.
- **Đồ thị cấp tác vụ:** *công việc nào phụ thuộc công việc nào, được chạy và trao đổi dữ liệu ra sao?* Phù hợp với scheduling, parallelism, shuffle, bottleneck và backpressure.
- **Đồ thị toán tử logic** là cầu nối: mô tả phép biến đổi, nhưng có thể được ánh xạ thành nhiều task và tạo nhiều đường đi record khác nhau.

Trong thiết kế và vận hành dataflow, cần phối hợp các cấp: dùng operator graph để hiểu pipeline, task graph để hiểu cách thực thi, và record graph để giải thích kết quả thực tế.
