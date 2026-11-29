# Lập bản đồ phụ thuộc để chạy lại đúng phần bị ảnh hưởng

> **Chương:** Thiết kế luồng  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; vận dụng vào batch, streaming và xử lý phân tán.

Một pipeline thường gồm nhiều công đoạn: đọc dữ liệu, chuẩn hóa, kiểm tra, lọc, join, gom nhóm, tổng hợp và xuất kết quả. Khi một bảng tham chiếu, một file đầu vào hoặc quy tắc biến đổi thay đổi, việc chạy lại **toàn bộ** pipeline vừa tốn tài nguyên vừa tăng thời gian chờ. Ngược lại, chỉ chạy một công đoạn mà không cập nhật các kết quả phụ thuộc vào nó sẽ để lại dữ liệu cũ, khiến báo cáo không nhất quán.

Giải pháp là **lập bản đồ phụ thuộc** (*dependency map*): ghi lại công đoạn nào đọc kết quả của công đoạn nào, dữ liệu nào đã tạo ra từng đầu ra, và phiên bản nào đã được sử dụng. Khi có thay đổi, hệ thống đi theo các quan hệ phụ thuộc để xác định **phạm vi vô hiệu hóa** (*invalidation*), sau đó chạy lại theo thứ tự có thể bảo đảm tính đúng đắn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô hình hóa pipeline bằng đồ thị có hướng không chu trình (DAG), diễn giải được phụ thuộc trực tiếp, gián tiếp và nhánh độc lập.
2. Xác định đầu ra bị ảnh hưởng khi dữ liệu, mã xử lý, cấu hình, schema hoặc cửa sổ thời gian thay đổi.
3. Tính tập công đoạn cần chạy lại bằng duyệt đồ thị, rồi sắp xếp theo thứ tự topo; phân biệt *nguồn đã được cập nhật* với *công đoạn phải thực thi*.
4. Nâng độ chính xác từ mức công đoạn xuống mức dataset, partition, khóa join hoặc time window khi có lineage đủ chi tiết.
5. Thiết kế metadata, cơ chế cache và checkpoint để quyết định có thể tái sử dụng kết quả nào; xử lý đúng retry, backfill và late event.
6. Kiểm chứng rằng kế hoạch chạy lại không bỏ sót kết quả cũ và không kích hoạt nhánh không liên quan.

## 2. Phụ thuộc là gì và vì sao phải ghi nhận?

Một công đoạn **B phụ thuộc A** khi kết quả của B có thể thay đổi nếu đầu ra của A thay đổi, trong khi các yếu tố khác giữ nguyên. Ta vẽ cạnh `A → B`, với ý nghĩa **A là upstream, B là downstream**.

Ví dụ pipeline xử lý đơn hàng:

```mermaid
flowchart LR
    O["orders (nguồn)"] --> N["normalize"]
    N --> V["validate & filter"]
    V --> E["enrich bằng giá"]
    P["prices (nguồn)"] --> E
    E --> S["daily_sales"]
    S --> D["dashboard"]
    V --> Q["quality_alert"]
```

Nếu bảng `prices` đổi, `enrich` có thể tạo số tiền mới, kéo theo `daily_sales` và `dashboard`. Nhánh `quality_alert` chỉ phụ thuộc dữ liệu sau kiểm tra hợp lệ, nên **không bị ảnh hưởng bởi thay đổi giá**, với giả thiết kiểm tra hợp lệ không đọc giá.

Nếu quy tắc ở `validate & filter` đổi, cả nhánh tính doanh thu lẫn nhánh cảnh báo chất lượng đều có thể đổi. Đây là **phụ thuộc gián tiếp**: `dashboard` không đọc trực tiếp `validate` nhưng nhận kết quả bị ảnh hưởng qua các bước trung gian.

Đồ thị này là **DAG** nếu không có vòng `A → B → … → A`. Một kế hoạch batch thông thường cần DAG để xác định thứ tự thực thi hợp lệ. Nếu logic nghiệp vụ có vòng phản hồi, hãy mô hình hóa bằng nhiều lần chạy, trạng thái qua từng phiên bản hoặc luồng sự kiện có chu trình được kiểm soát, thay vì cố sắp xếp topo một vòng lặp.

### Phân biệt quan hệ và tác vụ

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| Nút nguồn dữ liệu | `orders`, `prices` | Dataset từ hệ thống ngoài hoặc bước ingest đã hoàn tất |
| Nút biến đổi | `normalize`, `enrich` | Tác vụ có thể chạy lại |
| Nút kết quả | `daily_sales`, `dashboard` | Dataset, artifact hoặc quá trình xuất dữ liệu |
| Cạnh phụ thuộc | `prices → enrich` | Thay đổi đầu vào có thể làm thay đổi đầu ra |
| Phiên bản dữ liệu | `prices#v12` | Xác định chính xác dữ liệu đã dùng |
| Phạm vi thực thi | `daily_sales@2026-11-28/HCM` | Kết quả của một partition hoặc cửa sổ cụ thể |

Tên một công đoạn cho biết **logic nào** có thể bị ảnh hưởng; định danh artifact kèm phiên bản, partition hoặc window cho biết **kết quả nào** cần cập nhật. Hai mức này quan trọng như nhau.

## 3. Những phụ thuộc phải có trong bản đồ

Chỉ ghi các cạnh giữa các bước ETL là chưa đủ. Một kết quả có thể phụ thuộc vào nhiều loại đầu vào:

| Loại phụ thuộc | Ví dụ thay đổi | Hệ quả có thể xảy ra |
| --- | --- | --- |
| Dữ liệu | Sửa, thêm, xóa đơn hàng; file nguồn được thay thế | Các kết quả đọc bản ghi liên quan cần xem xét chạy lại |
| Bảng tham chiếu | Giá, tỷ giá, mapping mã khu vực | Những phép join và tổng hợp sử dụng bảng tham chiếu có thể thay đổi |
| Mã xử lý | Sửa hàm chuẩn hóa hoặc điều kiện lọc | Đầu ra của công đoạn được sửa và các downstream liên quan có thể hết hiệu lực |
| Cấu hình | Ngưỡng lọc, múi giờ, quy tắc làm tròn | Kết quả có thể đổi dù dữ liệu đầu vào không đổi |
| Schema/hợp đồng | Thay kiểu hoặc ý nghĩa một trường | Parser, phép biến đổi, phép join và sink có thể cần tính lại hoặc kiểm tra tương thích |
| Thời gian/trạng thái | Dữ liệu đến muộn, đổi watermark, state phục hồi | Cửa sổ và các đầu ra nối tiếp có thể phải cập nhật |
| Phụ thuộc bên ngoài | API phân loại, snapshot ML model, bảng quy tắc | Kết quả chỉ tái lập được nếu biết phiên bản dịch vụ/model/quy tắc đã gọi |

Một công đoạn dù chỉ nhận `List<Order>` cũng có thể đang ngầm đọc biến cấu hình toàn cục hoặc đồng hồ hệ thống. Nếu không ghi những yếu tố đó, hệ thống có thể kết luận sai rằng artifact cũ vẫn dùng được. Ưu tiên truyền dữ liệu và tham số qua hợp đồng rõ ràng; ghi nhận phiên bản của mọi đầu vào có ảnh hưởng đến kết quả.

### Lineage khác với thứ tự gọi hàm

*Execution order* cho biết bước nào chạy trước. *Data lineage* chỉ ra mỗi đầu ra thực sự được tạo từ đầu vào nào và phiên bản nào. Chỉ có thứ tự gọi hàm không đủ xác định chạy lại chính xác.

Ví dụ, hai bảng báo cáo có thể cùng chạy sau bước lọc nhưng đọc hai bộ dữ liệu khác nhau. Ngược lại, một tác vụ chạy trước vào ngày hôm nay có thể đọc dữ liệu được ghi từ ngày hôm qua. Hệ thống phải ghi được **quan hệ sử dụng dữ liệu thực tế**, không suy phụ thuộc chỉ từ thời điểm thực thi.

## 4. Thuật toán xác định phần phải chạy lại

Ở mức công đoạn, quy trình gồm:

1. **Phát hiện thay đổi:** biết nút nào đã có dữ liệu mới, hoặc logic/cấu hình của nút nào đã đổi.
2. **Lan truyền ảnh hưởng:** bắt đầu từ các nút thay đổi, duyệt theo cạnh downstream và đánh dấu mọi nút đi đến được.
3. **Tạo thứ tự hợp lệ:** sắp xếp topo DAG để mỗi công đoạn chạy sau các upstream cần thiết.
4. **Tách nguồn và tác vụ:** nút nguồn đã cập nhật là điểm xuất phát của thay đổi; nếu nó không có logic tính toán, không lên lịch “chạy” nó.
5. **Tái sử dụng phần không đổi:** đọc artifact đã được xác minh của những upstream không bị ảnh hưởng.
6. **Công bố kết quả:** chỉ đánh dấu thành công khi artifact đầu ra đã hoàn tất và metadata lineage được ghi ổn định.

Khi `prices` thay đổi trong sơ đồ phía trên:

| Công đoạn | Bị ảnh hưởng? | Lý do |
| --- | --- | --- |
| `normalize` | Không | Không đọc `prices` |
| `validate & filter` | Không | Chỉ đọc dữ liệu chuẩn hóa |
| `enrich` | Có | Join trực tiếp với `prices` |
| `daily_sales` | Có | Phụ thuộc đầu ra `enrich` |
| `dashboard` | Có | Phụ thuộc tổng hợp doanh thu |
| `quality_alert` | Không | Là nhánh độc lập với dữ liệu giá |

Kế hoạch thực thi: **`enrich → daily_sales → dashboard`**. Đầu ra `validate & filter` được tái sử dụng nếu phiên bản và tính toàn vẹn của nó vẫn hợp lệ.

**Điều kiện để bỏ qua an toàn:** đồ thị phải đầy đủ. Nếu `quality_alert` cũng kiểm tra điều kiện dựa trên giá nhưng cạnh `prices → quality_alert` bị quên, việc bỏ qua bước cảnh báo sẽ là sai. Khi chưa biết chính xác quan hệ, ưu tiên đánh dấu ảnh hưởng rộng hơn thay vì để sót kết quả cần cập nhật.

## 5. Ví dụ Java 17: lập kế hoạch chạy lại bằng đồ thị

Mã sau dùng Java Collections để lưu DAG, `ArrayDeque` để lan truyền ảnh hưởng và thuật toán Kahn với `PriorityQueue` để sắp xếp topo ổn định theo tên nút. Nút `runnable=false` là nguồn đã cập nhật; nút `runnable=true` là tác vụ cần thực thi khi bị ảnh hưởng.

Có thể lưu nguyên đoạn vào `DependencyRerunDemo.java` và chạy với Java 17+:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;

public class DependencyRerunDemo {

    record Node(String id, List<String> upstream, boolean runnable) {
        Node {
            upstream = List.copyOf(upstream);
        }
    }

    static List<String> plan(List<Node> definitions, Set<String> changed) {
        // 1. Lập bảng nút và kiểm tra ID trùng.
        Map<String, Node> nodes = new LinkedHashMap<>();
        for (Node node : definitions) {
            if (nodes.putIfAbsent(node.id(), node) != null) {
                throw new IllegalArgumentException("Duplicate node: " + node.id());
            }
        }

        // 2. Tạo các cạnh producer -> consumer và indegree cho topo sort.
        Map<String, List<String>> downstream = new LinkedHashMap<>();
        Map<String, Integer> indegree = new HashMap<>();
        for (String id : nodes.keySet()) {
            downstream.put(id, new ArrayList<>());
            indegree.put(id, 0);
        }
        for (Node node : definitions) {
            for (String parent : node.upstream()) {
                if (!nodes.containsKey(parent)) {
                    throw new IllegalArgumentException("Missing node: " + parent);
                }
                downstream.get(parent).add(node.id());
                indegree.merge(node.id(), 1, Integer::sum);
            }
        }

        // 3. Tìm tất cả nút bị ảnh hưởng, gồm các nút thay đổi ban đầu.
        Set<String> affected = new HashSet<>();
        Deque<String> pending = new ArrayDeque<>();
        for (String id : changed) {
            if (!nodes.containsKey(id)) {
                throw new IllegalArgumentException("Unknown changed node: " + id);
            }
            pending.addLast(id);
        }
        while (!pending.isEmpty()) {
            String id = pending.removeFirst();
            if (affected.add(id)) {
                pending.addAll(downstream.get(id));
            }
        }

        // 4. Topo sort toàn bộ DAG; dùng tên nút để cố định thứ tự.
        PriorityQueue<String> ready = new PriorityQueue<>();
        for (var entry : indegree.entrySet()) {
            if (entry.getValue() == 0) {
                ready.add(entry.getKey());
            }
        }

        List<String> ordered = new ArrayList<>();
        while (!ready.isEmpty()) {
            String id = ready.remove();
            ordered.add(id);
            for (String child : downstream.get(id)) {
                int remaining = indegree.merge(child, -1, Integer::sum);
                if (remaining == 0) {
                    ready.add(child);
                }
            }
        }
        if (ordered.size() != nodes.size()) {
            throw new IllegalStateException("Pipeline contains a cycle");
        }

        // 5. Chỉ thực thi các tác vụ bị ảnh hưởng.
        return ordered.stream()
            .filter(id -> affected.contains(id) && nodes.get(id).runnable())
            .toList();
    }

    public static void main(String[] args) {
        List<Node> graph = List.of(
            new Node("orders", List.of(), false),
            new Node("prices", List.of(), false),
            new Node("normalize", List.of("orders"), true),
            new Node("validate", List.of("normalize"), true),
            new Node("enrich", List.of("validate", "prices"), true),
            new Node("daily_sales", List.of("enrich"), true),
            new Node("dashboard", List.of("daily_sales"), true),
            new Node("quality_alert", List.of("validate"), true)
        );

        System.out.println(plan(graph, Set.of("prices")));
        // [enrich, daily_sales, dashboard]

        System.out.println(plan(graph, Set.of("validate")));
        // [validate, enrich, daily_sales, dashboard, quality_alert]
    }
}
```

**Độ phức tạp:** xây cạnh và duyệt lan truyền là `O(V + E)` với `V` nút và `E` cạnh; việc dùng `PriorityQueue` cho topo sort bổ sung `O(V log V)`. Tổng độ phức tạp `O(V + E + V log V)`, chưa tính chi phí chạy các stage. Nếu không cần lịch ổn định theo tên, dùng queue thông thường để topo sort trong `O(V + E)`.

**Phạm vi của ví dụ:** kế hoạch trên hoạt động ở **mức nút công đoạn**. Nó giả định mỗi cạnh đã được khai báo đúng, nguồn `prices` đã có phiên bản cập nhật hợp lệ và mỗi lần chạy lại cần tính toàn bộ đầu ra của công đoạn. Hệ thống thực tế còn cần metadata theo partition, kiểm tra cache, quản lý thất bại và cơ chế ghi artifact an toàn.

## 6. Khi nào một kết quả cũ còn hợp lệ?

Không nên quyết định chỉ bằng câu hỏi “file output có tồn tại không?”. Artifact có thể tồn tại nhưng đã được tính từ input hoặc phiên bản code cũ.

Một **dấu vân tay kết quả** (*build fingerprint*) nên gắn với tối thiểu:

- ID công đoạn và phiên bản mã xử lý/thuật toán;
- phiên bản của **từng** artifact upstream đã sử dụng;
- các cấu hình có ảnh hưởng, như filter threshold, timezone, schema, số chữ số làm tròn;
- phạm vi tính toán: partition, khóa join, time window, watermark hoặc khoảng backfill;
- phiên bản quy tắc tham chiếu hoặc mô hình ngoài nếu công đoạn gọi chúng.

Có thể định nghĩa:

```text
fingerprint(output)
    = HASH(
        stageId,
        codeVersion,
        canonicalConfig,
        sorted(upstreamArtifactId + upstreamVersion),
        scope
      )

reuse(output) nếu:
    output đã commit thành công
    AND fingerprint hiện tại == fingerprint đã lưu
    AND artifact còn tồn tại và kiểm tra toàn vẹn đạt
```

`canonicalConfig` nghĩa là cấu hình được chuẩn hóa cách biểu diễn trước khi băm; thứ tự khóa map, khoảng trắng vô nghĩa hoặc định dạng thời gian không được khiến hai cấu hình tương đương có hash khác nhau. Danh sách upstream phải được sắp xếp theo định danh ổn định nếu thứ tự đầu vào không có ý nghĩa nghiệp vụ.

Đối với dataset lớn, không nhất thiết băm toàn bộ dữ liệu mỗi lần. Có thể dùng content hash của từng object, manifest partition, phiên bản snapshot của bảng, transaction ID hoặc checksum đáng tin cậy đã được ghi lúc ingest. **Chỉ dựa vào `lastModifiedTime` hoặc số dòng là không đủ**, vì nội dung có thể đổi mà các thuộc tính ấy không thể hiện đầy đủ.

### Metadata tối thiểu để audit và chạy lại

```json
{
  "artifactId": "daily_sales@2026-11-28/HCM",
  "producer": "daily_sales",
  "codeVersion": "build-42",
  "configVersion": "rules-7",
  "upstreamVersions": {
    "enrich@2026-11-28/HCM": "snapshot-103"
  },
  "fingerprint": "example-digest",
  "outputVersion": "snapshot-104",
  "state": "COMMITTED"
}
```

Đây là mẫu minh họa về cấu trúc metadata, không phải một giá trị hash thực. Ngoài ra hệ thống vận hành nên lưu `runId`, thời gian chạy, số bản ghi, vị trí artifact, schema version, checksum, thông báo lỗi và người/tiến trình kích hoạt.

**Đánh dấu dirty không đồng nghĩa phải chạy lại vô điều kiện.** Phát hiện một thay đổi upstream có thể làm ta xem xét nút downstream, nhưng nếu giá trị đầu ra của một bước được chứng minh giữ nguyên, hệ thống có thể dừng lan truyền bằng cách so sánh phiên bản nội dung hoặc kết quả cụ thể. Muốn làm như vậy phải bảo đảm có cơ chế so sánh đáng tin và không bỏ qua phụ thuộc ẩn.

## 7. Giảm phạm vi từ công đoạn xuống partition, khóa và cửa sổ

Chỉ dùng đồ thị công đoạn thường là phương án **an toàn nhưng thô**. Nếu một ngày trong năm thay đổi, chạy lại cả năm có thể rất đắt. Có thể xây DAG chi tiết hơn với các nút như:

```text
orders@2026-11-28
  -> normalize@2026-11-28
  -> validate@2026-11-28
  -> enrich@2026-11-28/HCM
  -> daily_sales@2026-11-28/HCM
  -> dashboard@2026-11-28/HCM
```

Khi chỉ `orders@2026-11-28` thay đổi, hệ thống có thể giữ nguyên các partition ngày khác **nếu** biến đổi không đọc dữ liệu ngoài ngày đó. Điều kiện này phải được chứng minh từ hợp đồng từng stage:

| Phép xử lý | Quan hệ phụ thuộc theo phạm vi | Chú ý khi chạy lại |
| --- | --- | --- |
| Chuẩn hóa, lọc từng bản ghi | Thường phụ thuộc partition chứa bản ghi | Nếu thay đổi quy tắc chuẩn hóa thì tất cả partition dùng quy tắc cũ có thể bị ảnh hưởng |
| GroupBy theo `(day, region)` | Bản ghi trong cùng nhóm | Một bản ghi chuyển từ nhóm A sang B làm **cả hai nhóm** thay đổi |
| Join với bảng giá theo `sku` | Tất cả partition có giao dịch chứa `sku` thay đổi | Không thể giả định bảng giá theo ngày chỉ ảnh hưởng giao dịch cùng ngày nếu quy tắc hiệu lực khác |
| Sliding window 5 phút, bước 1 phút | Một sự kiện có thể thuộc nhiều cửa sổ | Cập nhật tất cả cửa sổ chứa event time tương ứng |
| Rolling average 7 ngày | Phụ thuộc nhiều ngày lân cận hoặc trước đó | Một ngày được sửa có thể ảnh hưởng nhiều kết quả tiếp theo |
| Tính tổng lũy kế toàn thời gian | Mỗi kết quả có thể phụ thuộc toàn bộ lịch sử trước nó | Có thể cần backfill một dải thời gian rộng |
| Top-N toàn hệ thống | Một bản ghi mới có thể đổi thứ hạng nhiều kết quả | Không thể giới hạn theo partition nếu phép tính thực chất toàn cục |

### Bản đồ phụ thuộc theo khóa join

Giả sử một dòng bảng `prices` của SKU `P42` được sửa. Nếu hệ thống biết các partition giao dịch nào đã sử dụng `P42`, chỉ cần đánh dấu các partition ấy và những tổng hợp downstream tương ứng.

```text
prices@sku=P42#v5
    -> enrich@2026-11-27/HCM
    -> enrich@2026-11-28/HN
    -> ...

Mỗi enrich@day/region
    -> daily_sales@day/region
    -> report liên quan
```

Để đạt mức này, cần lưu *read set* hoặc lineage về các khóa tham chiếu đã đọc. Nếu không lưu, cách an toàn là vô hiệu hóa **tất cả** partition từng đọc bảng giá ở thời điểm liên quan. Việc suy đoán rằng thay đổi `P42` chỉ ảnh hưởng đến “ngày hôm nay” có thể làm sai báo cáo những ngày trước.

### Thay đổi làm di chuyển khóa nhóm

Giả sử chuẩn hóa sửa vùng của một đơn từ `HN` thành `HCM`. Kết quả đúng phải:

1. loại đóng góp cũ khỏi `daily_sales@HN`;
2. thêm đóng góp mới vào `daily_sales@HCM`;
3. cập nhật tất cả dashboard phụ thuộc hai nhóm.

Khi áp dụng incremental processing, cần biết cả **giá trị trước** và **giá trị sau** của bản ghi, hoặc có khả năng tính lại các nhóm liên quan từ nguồn gốc. Chỉ định tuyến theo khóa mới sẽ bỏ sót việc trừ nhóm cũ.

## 8. Batch: thực thi DAG theo phiên bản và checkpoint

Trong batch, có thể triển khai tiến trình theo chuỗi bước sau:

```mermaid
flowchart LR
    A["Phát hiện thay đổi"] --> B["Tính affected closure"]
    B --> C["Topological execution plan"]
    C --> D["Đọc artifact upstream hợp lệ"]
    D --> E["Chạy công đoạn bị ảnh hưởng"]
    E --> F["Ghi output tạm + kiểm tra"]
    F --> G["Commit artifact + lineage"]
```

Không nên xuất bản một file đầu ra đang ghi dở và lập tức đánh dấu nó hợp lệ. Một cách làm thực dụng:

1. Ghi kết quả mới vào đường dẫn tạm gắn với `runId` hoặc phiên bản riêng.
2. Kiểm tra khả năng đọc, schema, checksum, số bản ghi và các điều kiện nghiệp vụ thích hợp.
3. Commit/publish output và metadata theo cách nhất quán; ở hệ thống lưu trữ có transaction, sử dụng transaction. Ở object storage, có thể tạo dữ liệu bất biến rồi publish con trỏ/manifest phiên bản khi dữ liệu đã sẵn sàng.
4. Chỉ sau khi artifact upstream có trạng thái `COMMITTED` mới chạy hoặc công bố kết quả downstream tương ứng.

Nếu `enrich` thất bại, `daily_sales` chưa thể tính bằng dữ liệu mới. Kế hoạch phải giữ `daily_sales` ở trạng thái chờ, đồng thời artifact cũ có thể được giữ để phục vụ phiên bản báo cáo đã commit trước đó; không được âm thầm trộn dữ liệu mới ở một nhánh với dữ liệu cũ ở nhánh khác nếu hợp đồng snapshot yêu cầu tính nhất quán.

### Chạy song song công đoạn độc lập

Topo sort không bắt buộc mọi công đoạn chạy tuần tự. Sau `validate`, `quality_alert` và `enrich` có thể chạy đồng thời nếu các đầu vào đã sẵn sàng. Scheduler quản lý **in-degree còn lại** của từng nút và chỉ khởi chạy khi toàn bộ upstream cần thiết đã commit.

Nếu tài nguyên hạn chế, có thể xếp hàng theo ưu tiên hoặc điều tiết số task đồng thời. Quy tắc này đặc biệt hữu ích cho pipeline phân tán, nơi nhiều partition của cùng một stage có thể chạy song song nhưng vẫn phải tôn trọng cạnh phụ thuộc theo partition.

## 9. Streaming và late event: bản đồ phụ thuộc động

Đối với streaming, đầu ra có thể được cập nhật liên tục. Phụ thuộc phải xét theo **sự kiện, key, cửa sổ và state**, thay vì chỉ theo file hoặc một lần chạy batch.

Ví dụ cửa sổ cố định 5 phút theo event time:

```text
eventTime=10:02:30, region=HCM
    -> window[10:00, 10:05), HCM
    -> revenue_window[10:00, 10:05), HCM
    -> realtime_dashboard[10:00, 10:05), HCM
```

Nếu một sự kiện của 10:02 đến sau khi kết quả cửa sổ đã được phát:

- Nếu chính sách **cho phép late event**, cập nhật state của đúng cửa sổ còn được phép sửa, sau đó phát một phiên bản kết quả mới hoặc changelog/retraction theo hợp đồng sink.
- Nếu sự kiện đã quá hạn cho phép, chuyển sang nhánh xử lý sự kiện muộn, dead-letter hoặc backfill, tùy yêu cầu nghiệp vụ; không tự sửa output đã công bố mà không có dấu vết.
- Với sliding window, một sự kiện có thể ảnh hưởng nhiều cửa sổ. Bản đồ dependency phải biết công thức xác định tất cả cửa sổ liên quan.

Watermark cho biết tiến độ event time theo chính sách của engine; **không phải** bằng chứng tuyệt đối rằng sẽ không bao giờ có dữ liệu muộn. Quyết định khi nào đóng cửa sổ và cho phép cập nhật trễ phải rõ ràng.

### State, checkpoint và phân tán

Một operator streaming thường sở hữu trạng thái theo `(key, window)` hoặc `key`, checkpoint lưu phiên bản nhất quán của state và offset/position đầu vào. Khi đổi code, bảng tham chiếu hoặc schema, cần xác định liệu checkpoint cũ còn tương thích:

- Nếu có thể khôi phục state với phiên bản mới, ghi rõ quy tắc migration.
- Nếu không, có thể cần replay từ đầu vào lưu trữ được hoặc backfill một khoảng thời gian đã xác định.
- Khi partition đổi chủ trong hệ thống phân tán, state và vị trí tiêu thụ phải được chuyển/phục hồi nhất quán; không được tính hai lần một đóng góp khi giao việc lại.
- Sink cần cơ chế idempotent, transaction hoặc phiên bản kết quả để retry/replay không tạo ra ghi trùng.

**Backpressure** không làm thay đổi quan hệ logic trong DAG, nhưng làm tăng thời gian một task phải chờ upstream và có thể giữ buffer lâu hơn. Scheduler không được coi công đoạn đã hoàn thành chỉ vì đã đưa message vào queue; phải dùng mốc commit/ack phù hợp với bảo đảm giao nhận đã chọn.

## 10. Các chiến lược vô hiệu hóa và tối ưu

| Chiến lược | Khi phù hợp | Đổi lại |
| --- | --- | --- |
| Chạy lại toàn bộ | Pipeline nhỏ; metadata không đáng tin; thay đổi ảnh hưởng rộng | Đơn giản nhưng tốn chi phí |
| Chạy lại theo stage DAG | Các bước có phụ thuộc rõ, đầu ra mỗi stage tái sử dụng được | Có thể tính thừa partition không đổi |
| Chạy lại theo partition/window | Dữ liệu được phân vùng, phép xử lý giữ locality | Phải theo dõi quan hệ xuyên partition |
| Chạy lại theo khóa hoặc read set | Join, lookup hoặc aggregation có lineage chi tiết | Metadata lớn và phức tạp hơn |
| Incremental update / changelog | Cập nhật nhỏ, có before/after và phép toán hỗ trợ | Phải xử lý xóa, đổi khóa, retry, duplicate và phép toán không đảo được |
| Fingerprint + cache artifact | Công đoạn xác định, đầu vào và tham số có phiên bản | Cache invalidation và storage lifecycle cần quản lý |

**Ưu tiên tính đúng đắn trước tối ưu phạm vi.** Nếu không chứng minh được một output không phụ thuộc thay đổi, hãy tính lại phạm vi lớn hơn. Sau khi có lineage đáng tin cậy và số đo thực tế về thời gian, CPU, I/O, mới thu hẹp từ stage xuống partition và read set.

### Tính xác định và tái lập

Để `fingerprint` có ý nghĩa, cùng một tổ hợp đầu vào và cấu hình phải tạo ra kết quả tương đương theo hợp đồng. Những tác nhân gây khó tái lập gồm:

- `Instant.now()`, random không cố định seed hoặc API ngoài trả kết quả thay đổi mà không có phiên bản;
- xử lý song song với accumulator chia sẻ không an toàn;
- thứ tự duyệt `HashMap` bị dùng làm thứ tự xuất báo cáo dù không có cam kết;
- kết quả số dấu phẩy động phụ thuộc thứ tự cộng, cách làm tròn hoặc locale;
- timezone/schema/logic parse bị thay đổi nhưng không ghi nhận.

Với Java Stream API, nên ưu tiên các phép `map`, `filter` không có side effect; dùng `groupingBy` hoặc `toMap` với merge function có ý nghĩa rõ, và không cập nhật một `HashMap` chung từ `parallelStream().forEach(...)`. Đầu ra cần được sắp xếp tường minh nếu downstream phụ thuộc vào thứ tự.

## 11. Kiểm thử đúng và đủ phạm vi chạy lại

Một hệ thống lên lịch cần chứng minh hai đặc tính:

- **Soundness (không bỏ sót):** mọi kết quả có thể bị ảnh hưởng bởi thay đổi đều được vô hiệu hóa hoặc được chứng minh vẫn hợp lệ.
- **Precision (không tính thừa):** những kết quả đã chứng minh độc lập có thể được giữ nguyên.

Soundness là yêu cầu bắt buộc; precision là mục tiêu tối ưu. Chỉ đếm số task đã bỏ qua không chứng minh kế hoạch là đúng.

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Thay đổi `prices` | Lên lịch `enrich`, `daily_sales`, `dashboard`; giữ `quality_alert` |
| Thay đổi code `validate` | Lên lịch cả hai nhánh doanh thu và cảnh báo chất lượng |
| Một thay đổi có nhiều đường tới cùng nút | Mỗi nút bị ảnh hưởng chỉ được lên lịch một lần |
| DAG có chu trình | Từ chối tạo kế hoạch topo và trả lỗi |
| Nút upstream không tồn tại | Trả lỗi khai báo dependency thay vì chạy với dữ liệu thiếu |
| Đầu ra cũ tồn tại nhưng input version đổi | Không tái sử dụng output chỉ vì file còn tồn tại |
| Sửa SKU chỉ xuất hiện trong hai partition | Chỉ giới hạn phạm vi khi có lineage chứng minh read set của các partition |
| Di chuyển một bản ghi từ vùng A sang B | Cả A và B được cập nhật |
| Late event trong cửa sổ còn cho phép | Phát kết quả mới theo version hoặc changelog, không thay đổi âm thầm bản đã phát |
| Task lỗi giữa lúc ghi | Không publish artifact dở; retry không ghi trùng sink |

Một kiểm thử tích hợp quan trọng là **so sánh kết quả incremental/selective rerun với full recompute** trên cùng một snapshot dữ liệu. Tạo các thay đổi có chủ ý: sửa, thêm, xóa bản ghi; đổi khóa join; sửa config; gửi sự kiện trễ; sau đó so sánh output theo tập hợp và giá trị nghiệp vụ. Nếu khác nhau, bản đồ phụ thuộc hoặc logic cập nhật có thể đang thiếu một cạnh.

### Quan sát khi chạy production

Ghi số lượng nút/partition bị đánh dấu dirty, số task thực thi, cache hit, thời gian chờ upstream, lỗi retry, lượng dữ liệu đọc lại và phiên bản artifact cuối cùng. Với một quyết định **bỏ qua** công đoạn, nên truy được lý do: fingerprint khớp, phiên bản artifact nào được giữ lại và quan hệ phụ thuộc nào đã được xét.

## 12. Quy trình áp dụng vào một pipeline thực tế

1. Liệt kê dataset, stage và artifact được tiêu thụ giữa các bước normalize, filter, transform, group, join, aggregate và sink.
2. Vẽ cạnh `producer → consumer`; bổ sung cấu hình, bảng tham chiếu, schema và trạng thái thời gian có thể ảnh hưởng đầu ra.
3. Kiểm tra đồ thị không có chu trình đối với những bước phải sắp topo; nhận diện nhánh độc lập.
4. Gán định danh ổn định cho artifact, partition và phiên bản; lưu lineage sau mỗi lần chạy thành công.
5. Khi có thay đổi, tính downstream closure; tạo lịch theo topo; giữ các upstream không đổi đã có artifact hợp lệ.
6. Chạy và ghi đầu ra có kiểm tra, chỉ publish khi hoàn chỉnh; hỗ trợ retry và khôi phục.
7. Nếu chi phí lớn, bổ sung lineage ở mức partition/key/window và kiểm chứng bằng so sánh với full recompute trước khi tối ưu sâu.

## 13. Bài tập vận dụng

Thiết kế bản đồ phụ thuộc cho pipeline xử lý đơn hàng sau:

```text
orders.csv -> normalize -> valid_orders -> join_catalog
                                   |             |
                                   v             v
                            data_quality     revenue_by_day_region
                                                     |
                                                     v
                                                 dashboard

catalog.csv --------------------------------> join_catalog
exchange_rates.csv -------------------------> revenue_by_day_region
```

Giả sử `catalog.csv` cập nhật giá của SKU `P42`; chỉ hai partition đơn hàng của ngày 27 và 28/11 có sử dụng SKU này. `exchange_rates.csv` giữ nguyên. Hãy:

1. Vẽ DAG gồm các nguồn, stage, nhánh `data_quality`, báo cáo doanh thu và dashboard.
2. Xác định công đoạn phải chạy lại theo mức stage. Giải thích vì sao `data_quality` có thể giữ nguyên.
3. Đề xuất bản đồ lineage mức partition/`sku` để không phải tính lại toàn bộ lịch sử. Nêu điều kiện nào khiến việc giới hạn hai partition là không an toàn.
4. Viết `Set<String> affected` và dùng `Deque<String>` để lấy downstream closure; sắp kế hoạch theo topo.
5. Thiết kế metadata cần lưu để biết `revenue_by_day_region@2026-11-28/HCM` đã dùng phiên bản catalog và tỷ giá nào.
6. Giả lập lỗi khi ghi dashboard và một bản ghi bị sửa từ `HN` sang `HCM`; nêu chính sách retry, commit và các nhóm phải cập nhật.
7. Chọn một bộ dữ liệu nhỏ, tính full recompute và selective rerun; chứng minh kết quả cuối tương đương.

**Tiêu chí đạt:** bản đồ có đủ các cạnh ảnh hưởng đến đầu ra; kế hoạch chạy lại không bỏ sót nhánh; các upstream hợp lệ được tái sử dụng; thứ tự thực thi đúng; và mọi quyết định skip/rerun đều truy được về phiên bản dữ liệu, code và cấu hình.

## Ghi nhớ

**Bản đồ phụ thuộc là cơ sở để chạy lại đúng phần bị ảnh hưởng, không chỉ là sơ đồ trình tự chạy.** Với DATA_PROCESSING, mỗi kết quả cần có quan hệ rõ với dữ liệu, stage và phiên bản đã tạo ra nó. Dùng DAG để tìm downstream closure và sắp topo; dùng lineage, fingerprint và snapshot/partition để thu hẹp phạm vi; dùng commit nhất quán, checkpoint và kiểm thử đối chiếu full recompute để giữ tính đúng đắn khi có lỗi, retry, late event và xử lý phân tán.
