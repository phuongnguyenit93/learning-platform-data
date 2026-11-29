# Tính top K và báo cáo tổng hợp trên dữ liệu lớn

## 1. Bài toán thực hành và mục tiêu đầu ra

Trong module **DATA_PROCESSING**, chúng ta xây dựng pipeline **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp** bằng Java Collections và Stream API, sau đó xét cách vận hành với **batch, streaming và xử lý phân tán**. Bài thực hành này kết hợp các kỹ năng đó vào một yêu cầu rất phổ biến: **tìm K sản phẩm có doanh thu lớn nhất và lập báo cáo doanh thu theo khu vực trên một tập dữ liệu lớn**.

Giả sử hệ thống bán hàng có hàng triệu dòng giao dịch. Mỗi dòng là **một dòng doanh số độc lập** gồm khu vực, mã sản phẩm, trạng thái thanh toán và số tiền. Báo cáo cần:

1. **Chuẩn hóa** mã khu vực, mã sản phẩm và trạng thái.
2. **Lọc** chỉ các dòng đã thanh toán: `PAID`.
3. **Gom nhóm** và tính số dòng giao dịch, tổng doanh thu theo sản phẩm.
4. Lấy **top K sản phẩm** theo tổng doanh thu, với quy tắc xử lý bằng điểm rõ ràng.
5. Đồng thời tạo **báo cáo tổng hợp theo khu vực** (số dòng và tổng doanh thu).
6. **Đối soát** tổng tiền giữa các nhánh báo cáo; không chấp nhận tràn số, âm thầm bỏ dòng hay tính trùng.
7. Hạn chế bộ nhớ và tài nguyên khi lượng dữ liệu lớn; biết lúc nào cần đưa phép tổng hợp sang database hoặc engine phân tán.

### Điều sẽ học được

Sau khi hoàn thành, bạn có thể:

- Phân biệt lấy top K **dòng giao dịch lớn nhất** với lấy top K **nhóm sản phẩm có tổng doanh thu lớn nhất**.
- Sử dụng `HashMap` để tổng hợp, `PriorityQueue` dạng min-heap giới hạn kích thước K để tìm thứ hạng.
- Thiết kế so sánh thứ hạng **xác định** khi có nhiều nhóm bằng điểm.
- Đọc dữ liệu theo dòng thay vì nạp toàn bộ file, hiểu giới hạn bộ nhớ vẫn phụ thuộc **số khóa phân biệt**.
- Xây hai nhánh báo cáo từ cùng dòng dữ liệu và xác minh chúng cho kết quả nhất quán.
- Tránh chọn sai top K khi chia partition, shuffle, join hoặc xử lý streaming có trạng thái.

> **Phạm vi:** bài này dùng **batch hữu hạn** để trình bày thuật toán chính. Sau đó mở rộng sang xử lý streaming có cửa sổ và môi trường nhiều worker. Code Java không tự biến thành hệ thống phân tán chỉ bằng cách gọi `parallelStream()`.

## 2. Hợp đồng dữ liệu và ngữ nghĩa kinh doanh

Tệp nguồn có định dạng CSV đơn giản, gồm chính xác bốn trường:

```csv
region,productId,status,amountVnd
HN,P01,PAID,120
HCM,P02,PAID,200
HN,P01,PAID,80
DN,P03,PAID,200
HCM,P02,PAID,50
HN,P04,PAID,200
DN,P03,PAID,50
HCM,P04,PAID,50
HN,P02,PAID,50
DN,P05,PAID,150
HCM,P01,PENDING,999
HN,P03,CANCELLED,600
```

Đây là **12 dòng sự kiện doanh số**, trong đó 10 dòng được chấp nhận và 2 dòng bị loại theo trạng thái. Đơn vị ví dụ là **VND nguyên**, không chứa phần thập phân. Tên cột và giá trị chỉ phục vụ thực hành.

### Quy tắc rõ ràng trước khi tính

| Thuộc tính hoặc hành vi | Hợp đồng cho bài thực hành |
| --- | --- |
| `region` | Mã khu vực không rỗng, chuẩn hóa `trim()` và chữ hoa bằng `Locale.ROOT` |
| `productId` | Mã sản phẩm không rỗng, chuẩn hóa tương tự |
| `status` | Chỉ nhận `PAID`, `PENDING`, `CANCELLED`; chỉ `PAID` được tổng hợp |
| `amountVnd` | Số nguyên `long` không âm; phép cộng dùng `Math.addExact` |
| Mỗi dòng | Một khoản doanh số độc lập; **hai dòng giống hệt vẫn là hai khoản** theo hợp đồng mẫu |
| Dữ liệu sai | **Fail-fast toàn bộ lần chạy**: báo lỗi cùng số dòng, không công bố báo cáo một phần |
| Top K | Xếp `totalVnd` **giảm dần**; khi bằng nhau, mã sản phẩm **tăng dần** |
| K | Số nguyên dương; nếu K lớn hơn số sản phẩm có doanh thu được tổng hợp, trả tất cả nhóm có mặt |
| Số tiền 0 | Dòng `PAID` có tiền 0 vẫn được đếm là một dòng hợp lệ |

**Đừng bỏ qua quy tắc chống trùng:** tệp đơn giản không chứa `eventId`, nên **không thể xác định hai dòng giống nhau là retry hay hai khoản doanh số khác nhau**. Trong hệ thống thật, nếu nguồn có thể gửi trùng, phải đưa thêm ID và khử trùng theo khóa nghiệp vụ **trước khi cộng tiền**; việc khử trùng chính xác có thể cần state hay kho lưu trữ riêng.

Tương tự, nếu nguồn là CDC gồm `INSERT`, `UPDATE` và `DELETE`, không được coi mỗi bản ghi là doanh số mới. Khi ấy cần mô hình **giá trị hiện hành hoặc chênh lệch (delta)** và quy tắc bù trừ tương ứng.

## 3. Tính tay kết quả kỳ vọng

Sau khi bỏ hai dòng không phải `PAID`, tổng theo sản phẩm là:

| Sản phẩm | Số dòng đã thanh toán | Tổng doanh thu |
| --- | ---: | ---: |
| P01 | 2 | 200 |
| P02 | 3 | 300 |
| P03 | 2 | 250 |
| P04 | 2 | 250 |
| P05 | 1 | 150 |
| **Tất cả** | **10** | **1.150** |

Với `K = 3`, ba sản phẩm đứng đầu là:

| Hạng | Mã sản phẩm | Tổng tiền | Lý do |
| ---: | --- | ---: | --- |
| 1 | **P02** | **300** | Doanh thu lớn nhất |
| 2 | **P03** | **250** | Cùng 250 với P04 nhưng mã P03 nhỏ hơn |
| 3 | **P04** | **250** | Đồng hạng tiền, xếp sau P03 theo ID |

Báo cáo theo khu vực:

| Khu vực | Số dòng PAID | Tổng doanh thu |
| --- | ---: | ---: |
| DN | 3 | 400 |
| HCM | 3 | 300 |
| HN | 4 | 450 |
| **Tất cả** | **10** | **1.150** |

Vậy phải có:

\[
\sum_{\text{products}}\mathrm{revenue}
=\sum_{\text{regions}}\mathrm{revenue}
=\mathrm{totalPaidRevenue}=1150
\]

**Không được** đối chiếu tổng của **top 3** với tổng toàn bộ dữ liệu: top 3 chỉ chứa `300 + 250 + 250 = 800`, bỏ các sản phẩm ngoài bảng xếp hạng theo yêu cầu. Đối soát tổng dữ liệu phải dùng **toàn bộ nhóm**, trước khi chỉ lấy K nhóm đầu.

## 4. Thiết kế pipeline tổng hợp không cần giữ mọi dòng nguồn

Một cách viết ngắn nhưng tốn bộ nhớ:

```java
// Không thích hợp nếu file rất lớn: giữ toàn bộ dòng trong RAM.
List<String> allLines = java.nio.file.Files.readAllLines(path);
```

Tương tự, dùng `Collectors.groupingBy(productId)` để tạo `Map<String,List<Sale>>` giữ nguyên **mọi đối tượng giao dịch theo nhóm**, trong khi báo cáo cuối chỉ cần **count** và **sum**.

Một luồng dữ liệu tiết kiệm hơn:

```mermaid
flowchart TD
    A["Tệp CSV / nguồn dữ liệu"] --> B["Đọc từng dòng, validate và normalize"]
    B --> C{"status = PAID?"}
    C -->|Không| D["Đếm filtered"]
    C -->|Có| E["Cập nhật count + sum theo productId"]
    C -->|Có| F["Cập nhật count + sum theo region"]
    E --> G["Min-heap chỉ giữ K sản phẩm tốt nhất"]
    F --> H["Báo cáo theo khu vực"]
    G --> I["Đối soát và công bố"]
    H --> I
```

Chương trình có thể đọc lần lượt từng dòng với `BufferedReader` và giữ:

- Một map `productId → (count, sum)`.
- Một map `region → (count, sum)`.
- Các bộ đếm `input / paid / filtered` và tổng doanh thu.
- Khi quét xong, một heap kích thước không quá K để chọn nhóm dẫn đầu.

Điều này tiết kiệm bộ nhớ so với giữ `N` dòng, nhưng **chưa phải thuật toán bộ nhớ hằng số**. Nếu số sản phẩm khác nhau `U` quá lớn, map vẫn chiếm bộ nhớ tương ứng `O(U)`. Khi `U` vượt khả năng một JVM, cần tổng hợp ngoài bộ nhớ hoặc phân tán như ở phần sau.

## 5. Top K đúng: so sánh, min-heap và trường hợp bằng điểm

### 5.1. Top K của bản ghi khác Top K của nhóm

Cho:

```text
P01: hai giao dịch 80 và 90  -> tổng 170
P02: một giao dịch 150      -> tổng 150
```

Nếu chọn **giao dịch lớn nhất**, kết quả là dòng `P02,150`. Nhưng nếu chọn **sản phẩm có doanh thu cao nhất**, kết quả là **P01 = 170**. Vì vậy thứ tự bắt buộc là:

**Lọc → tổng hợp theo sản phẩm → xếp hạng các sản phẩm → lấy K**, không phải lọc → lấy K giao dịch → tổng hợp.

### 5.2. Quy tắc xếp hạng xác định

Cho hai sản phẩm `a` và `b`:

1. Tổng tiền lớn hơn xếp trước.
2. Nếu tổng bằng nhau, mã sản phẩm theo thứ tự từ điển tăng dần xếp trước.

Ví dụ `P03,250` **tốt hơn** `P04,250`. Quy tắc xử lý bằng điểm phải được thống nhất ở mọi giai đoạn, đặc biệt khi chạy song song hoặc phân tán.

### 5.3. Vì sao dùng min-heap kích thước K?

Nếu sắp xếp toàn bộ `U` nhóm theo doanh thu, cần khoảng `O(U log U)` phép so sánh. Nếu chỉ muốn K nhóm cao nhất, dùng `PriorityQueue` dạng **min-heap của K ứng viên tốt nhất**:

1. Đưa các nhóm đầu tiên vào heap tới khi đủ K.
2. Phần tử ở đỉnh heap là **ứng viên tệ nhất đang được giữ**: doanh thu nhỏ nhất; khi bằng tiền thì ID lớn nhất.
3. Với ứng viên mới tốt hơn đỉnh, bỏ đỉnh và đưa ứng viên mới vào.
4. Sau khi xét mọi nhóm, chỉ sắp xếp **K ứng viên cuối** để hiển thị.

Phần chọn top K tốn khoảng `O(U log K + K log K)` thời gian và `O(K)` bộ nhớ bổ sung. Việc tổng hợp map trước đó vẫn tốn khoảng `O(N)` thời gian trung bình và `O(U + R)` bộ nhớ, với `R` là số khu vực khác nhau.

**Quy ước bộ so sánh là quan trọng:** trong heap, “bé hơn” nghĩa là **tệ hơn** để đỉnh có thể bị thay thế. Khi hiển thị, ta dùng bộ so sánh **tốt nhất đứng trước**. Dùng sai chiều ở bước tie-break sẽ trả nhóm khác khi số tiền bằng nhau.

## 6. Chương trình Java 11 đầy đủ: đọc lớn theo dòng, tổng hợp, top K

Lưu dưới tên `TopKLargeDataReport.java`. Chương trình dùng **JDK 11+**, không cần thư viện ngoài. Một tham số là đường dẫn CSV, tham số còn lại là K. Mỗi dòng được xử lý tuần tự đúng một lần, không đọc cả file vào bộ nhớ.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.TreeMap;

public final class TopKLargeDataReport {
    private static final String HEADER =
            "region,productId,status,amountVnd";

    static final class Stats {
        long count;
        long revenue;

        void add(long amount) {
            // Tính trước, không cập nhật nửa chừng khi phép cộng tràn.
            long newCount = Math.addExact(count, 1L);
            long newRevenue = Math.addExact(revenue, amount);
            count = newCount;
            revenue = newRevenue;
        }
    }

    static final class Report {
        long inputRows;
        long paidRows;
        long filteredRows;
        long paidRevenue;
        final Map<String, Stats> byProduct = new HashMap<>();
        final Map<String, Stats> byRegion = new HashMap<>();
    }

    static final class RankedProduct {
        final String productId;
        final long count;
        final long revenue;

        RankedProduct(String productId, Stats stats) {
            this.productId = productId;
            this.count = stats.count;
            this.revenue = stats.revenue;
        }
    }

    // Phần tử "tệ nhất" được xếp trước để nằm ở đỉnh min-heap.
    private static final Comparator<RankedProduct> WORST_FIRST =
            (a, b) -> {
                int byRevenue = Long.compare(a.revenue, b.revenue);
                return byRevenue != 0
                        ? byRevenue
                        : b.productId.compareTo(a.productId);
            };

    // Thứ tự hiển thị: doanh thu giảm dần, ID tăng dần.
    private static final Comparator<RankedProduct> BEST_FIRST =
            (a, b) -> {
                int byRevenue = Long.compare(b.revenue, a.revenue);
                return byRevenue != 0
                        ? byRevenue
                        : a.productId.compareTo(b.productId);
            };

    private static String normalizedKey(String raw, long lineNo) {
        String value = raw.trim().toUpperCase(Locale.ROOT);
        if (value.isEmpty() || !value.matches("[A-Z0-9_-]+")) {
            throw new IllegalArgumentException(
                    "Dòng " + lineNo + ": mã khóa không hợp lệ");
        }
        return value;
    }

    static Report aggregate(Path source) throws IOException {
        Report report = new Report();

        try (BufferedReader reader = Files.newBufferedReader(
                source, StandardCharsets.UTF_8)) {
            String actualHeader = reader.readLine();
            if (!HEADER.equals(actualHeader)) {
                throw new IllegalArgumentException(
                        "Header CSV không đúng hợp đồng");
            }

            String line;
            long lineNo = 1L;
            while ((line = reader.readLine()) != null) {
                lineNo = Math.addExact(lineNo, 1L);
                report.inputRows = Math.addExact(report.inputRows, 1L);

                // CSV minh họa: không hỗ trợ trường có dấu phẩy trong nháy.
                String[] f = line.split(",", -1);
                if (f.length != 4) {
                    throw new IllegalArgumentException(
                            "Dòng " + lineNo + ": sai số cột");
                }

                String region = normalizedKey(f[0], lineNo);
                String product = normalizedKey(f[1], lineNo);
                String status = f[2].trim()
                        .toUpperCase(Locale.ROOT);
                if (!status.equals("PAID")
                        && !status.equals("PENDING")
                        && !status.equals("CANCELLED")) {
                    throw new IllegalArgumentException(
                            "Dòng " + lineNo + ": trạng thái không hợp lệ");
                }

                final long amount;
                try {
                    amount = Long.parseLong(f[3].trim());
                } catch (NumberFormatException ex) {
                    throw new IllegalArgumentException(
                            "Dòng " + lineNo + ": amount không hợp lệ", ex);
                }
                if (amount < 0L) {
                    throw new IllegalArgumentException(
                            "Dòng " + lineNo + ": amount âm");
                }

                if (!status.equals("PAID")) {
                    report.filteredRows =
                            Math.addExact(report.filteredRows, 1L);
                    continue;
                }

                report.byProduct
                        .computeIfAbsent(product, key -> new Stats())
                        .add(amount);
                report.byRegion
                        .computeIfAbsent(region, key -> new Stats())
                        .add(amount);
                report.paidRevenue =
                        Math.addExact(report.paidRevenue, amount);
                report.paidRows =
                        Math.addExact(report.paidRows, 1L);
            }
        }
        return report;
    }

    static List<RankedProduct> topK(
            Map<String, Stats> byProduct, int k) {
        if (k <= 0) {
            throw new IllegalArgumentException("K phải lớn hơn 0");
        }

        PriorityQueue<RankedProduct> heap = new PriorityQueue<>(
                Math.max(1, Math.min(k, byProduct.size())),
                WORST_FIRST);

        for (Map.Entry<String, Stats> entry : byProduct.entrySet()) {
            RankedProduct candidate =
                    new RankedProduct(entry.getKey(), entry.getValue());

            if (heap.size() < k) {
                heap.offer(candidate);
            } else if (WORST_FIRST.compare(candidate, heap.peek()) > 0) {
                heap.poll();
                heap.offer(candidate);
            }
        }

        List<RankedProduct> result = new ArrayList<>(heap);
        result.sort(BEST_FIRST);
        return result;
    }

    private static long sumRevenue(Map<String, Stats> groups) {
        long sum = 0L;
        for (Stats value : groups.values()) {
            sum = Math.addExact(sum, value.revenue);
        }
        return sum;
    }

    private static long sumCounts(Map<String, Stats> groups) {
        long sum = 0L;
        for (Stats value : groups.values()) {
            sum = Math.addExact(sum, value.count);
        }
        return sum;
    }

    static void printReport(Report report, int k) {
        if (Math.addExact(report.paidRows, report.filteredRows)
                != report.inputRows
                || sumCounts(report.byProduct) != report.paidRows
                || sumCounts(report.byRegion) != report.paidRows
                || sumRevenue(report.byProduct) != report.paidRevenue
                || sumRevenue(report.byRegion) != report.paidRevenue) {
            throw new IllegalStateException(
                    "Đối soát dữ liệu không thành công");
        }

        System.out.printf(Locale.ROOT,
                "INPUT=%d PAID=%d FILTERED=%d PRODUCTS=%d REGIONS=%d TOTAL=%d%n",
                report.inputRows, report.paidRows,
                report.filteredRows, report.byProduct.size(),
                report.byRegion.size(), report.paidRevenue);

        System.out.println("TOP_" + k + "_PRODUCTS");
        System.out.println("productId,paidRows,totalVnd");
        for (RankedProduct item : topK(report.byProduct, k)) {
            System.out.println(
                    item.productId + "," + item.count + "," + item.revenue);
        }

        System.out.println("REGION_REPORT");
        System.out.println("region,paidRows,totalVnd");
        for (Map.Entry<String, Stats> entry :
                new TreeMap<>(report.byRegion).entrySet()) {
            Stats value = entry.getValue();
            System.out.println(entry.getKey() + ","
                    + value.count + "," + value.revenue);
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            System.err.println(
                    "Cách dùng: java TopKLargeDataReport <input.csv> <K>");
            return;
        }

        int k = Integer.parseInt(args[1]);
        if (k <= 0) {
            throw new IllegalArgumentException("K phải lớn hơn 0");
        }
        Report report = aggregate(Paths.get(args[0]));
        // Chỉ công bố khi toàn bộ file đã được xác thực và đối soát.
        printReport(report, k);
    }
}
```

### Cách chạy

Lưu 12 dòng mẫu ở mục 2 vào `sales.csv`, đặt cùng thư mục với `TopKLargeDataReport.java`:

```bash
javac TopKLargeDataReport.java
java TopKLargeDataReport sales.csv 3
```

Kết quả kỳ vọng:

```text
INPUT=12 PAID=10 FILTERED=2 PRODUCTS=5 REGIONS=3 TOTAL=1150
TOP_3_PRODUCTS
productId,paidRows,totalVnd
P02,3,300
P03,2,250
P04,2,250
REGION_REPORT
region,paidRows,totalVnd
DN,3,400
HCM,3,300
HN,4,450
```

Chương trình ghi báo cáo ra standard output để học cách đối soát. Trong hệ thống thật, trước khi dùng kết quả cho báo cáo tài chính hoặc bảng điều khiển, cần ghi vào **sink có cơ chế commit** và chỉ công bố trạng thái thành công khi sink xác nhận theo hợp đồng.

## 7. Giải thích thiết kế và độ phức tạp của lời giải

### 7.1. Vì sao đọc theo dòng?

`Files.newBufferedReader` đọc tuần tự; ở mỗi vòng lặp chỉ cần giữ dòng hiện tại và các cấu trúc tổng hợp. Không có `List<String>` chứa toàn bộ N dòng.

Với N dòng và U sản phẩm, R khu vực:

| Thành phần | Thời gian điển hình | Bộ nhớ thêm |
| --- | --- | --- |
| Đọc, parse, chuẩn hóa và lọc | `O(N)` theo số trường có giới hạn | Bộ đệm và một dòng hiện tại |
| Cập nhật map sản phẩm và khu vực | Trung bình `O(N)` với hash map | `O(U + R)` |
| Tạo top K bằng min-heap | `O(U log K)` | `O(K)` |
| Sắp xếp K kết quả đã chọn | `O(K log K)` | `O(K)` |
| Sắp xếp các khu vực để hiển thị | `O(R log R)` | `O(R)` |

Trong thực tế, chi phí còn phụ thuộc kích thước chuỗi, hashing, GC, I/O đĩa, dữ liệu lệch khóa và cấu trúc map. Với **số khóa phân biệt rất lớn**, `O(U)` vẫn có thể vượt heap Java.

### 7.2. Vì sao không giữ danh sách giao dịch theo nhóm?

Không cần `Map<String,List<Sale>>` vì mỗi nhóm chỉ sử dụng hai đại lượng `count` và `revenue`. Mỗi lần gặp dòng đã thanh toán, ta tăng số dòng và cộng doanh thu vào `Stats`. Điều này giúp giảm số object được giữ lại và phạm vi dữ liệu thô bị lưu trong heap.

### 7.3. Cần hiểu đúng `Math.addExact`

Ví dụ dùng số `long` và `Math.addExact` để **phát hiện tràn** khi tổng vượt miền. Nó không tự hỗ trợ số tiền thập phân hay chuyển đổi tiền tệ. Nếu số liệu nghiệp vụ có phần lẻ, cần mô hình phù hợp như **đơn vị nhỏ nhất** đã được quy định hoặc `BigDecimal` với quy tắc scale/rounding rõ ràng.

Nếu một bước cộng bị tràn, ví dụ **fail-fast** chứ không xuất bản báo cáo một phần. Trong pipeline dài, phải đảm bảo không ghi kết quả cuối trước khi kiểm chứng phép tính và không để các side effect ngoài hệ thống thoát khỏi cơ chế rollback/compensation.

### 7.4. Thứ tự bản ghi có ảnh hưởng gì?

Đối với số nguyên không tràn, phép cộng có tính kết hợp và giao hoán; đổi thứ tự đầu vào không đổi tổng của một nhóm. Nhưng thứ tự duyệt `HashMap` không được bảo đảm. Bộ so sánh với tie-break ID khiến **kết quả top K xác định** bất kể thứ tự duyệt map.

Với doanh thu tính bằng `double`, thứ tự cộng có thể tạo sai khác làm tròn. Không nên áp dụng chứng minh tính xác định của số nguyên cho phép cộng số thực mà không quy định dung sai hoặc thuật toán phù hợp.

## 8. Vì sao streaming top K khác với báo cáo batch?

Chương trình Java ở mục 6 xử lý **file hữu hạn**, tạo kết quả khi quét hết file. Với **luồng sự kiện liên tục**, các câu hỏi quan trọng thay đổi:

- Top K của **toàn bộ lịch sử** hay của **cửa sổ 5 phút gần nhất**?
- Một bản ghi đến muộn được đưa vào cửa sổ cũ trong bao lâu?
- Khi một sản phẩm từ hạng 3 xuống hạng 4, sink phải **rút kết quả cũ** hay chỉ ghi kết quả mới?
- Nếu sản phẩm bị hủy/hoàn tiền, có sự kiện điều chỉnh âm hay cần xử lý theo trạng thái đơn hàng?
- Top K được phát **sau mỗi sự kiện**, theo chu kỳ, hay chỉ khi window đã chốt?

### 8.1. Top K cửa sổ với event time

Ví dụ yêu cầu **top 3 sản phẩm theo doanh thu cho mỗi cửa sổ 5 phút**:

```text
Window: [10:00, 10:05)
  productId=P01 -> sum=500
  productId=P02 -> sum=900
  productId=P03 -> sum=900
  productId=P04 -> sum=300

Final top 3:
  P02=900, P03=900, P01=500
```

Một sự kiện có **event time 10:04:58** nhưng được nhận lúc **10:06** vẫn có thể ảnh hưởng cửa sổ cũ nếu chính sách watermark/grace cho phép. Nếu đã chốt và công bố kết quả không sửa được, cần quy tắc rõ về dữ liệu trễ và correction.

Trong Kafka Streams, Flink hoặc Spark Structured Streaming, state của phép tổng hợp thường được tổ chức theo khóa và cửa sổ. Không được chỉ giữ heap top K rồi quên những khóa còn lại nếu điểm số của một khóa có thể **thay đổi, giảm hoặc được hiệu chỉnh**: một ứng viên trước đó không nằm trong top K có thể cần quay lại khi khóa dẫn đầu bị giảm. Cần dữ liệu nền/cơ chế state phù hợp để cập nhật thứ hạng chính xác.

### 8.2. Tốc độ xử lý và tốc độ công bố đầu ra

Một phút có thể nhận 120.000 sự kiện nhưng chỉ công bố **một bảng top 3** cho mỗi cửa sổ. Điều này không có nghĩa throughput xử lý chậm: số **input records** và số **output reports** khác nhau.

Theo dõi tách biệt `records_processed/s`, `windows_finalized/s`, `topK_updates/s`, độ trễ từ `eventTime` đến lúc công bố kết quả cuối, consumer lag, state size và tỷ lệ late events.

### 8.3. Backpressure và giới hạn trạng thái

Khi nguồn đẩy sự kiện nhanh hơn processor hoặc sink có thể xử lý, hàng đợi và state tăng. Một engine streaming cần cơ chế giới hạn tải, checkpoint, TTL/cleanup theo cửa sổ đã kết thúc và kế hoạch phục hồi. Nếu số nhóm `(window, productId)` rất lớn, state có thể tốn đáng kể tài nguyên dù mỗi báo cáo chỉ chứa K dòng.

## 9. Dữ liệu lớn vượt RAM: SQL, external aggregation và phân tán

### 9.1. Đẩy phép tổng hợp xuống database hoặc engine SQL

Nếu dữ liệu ở một hệ thống có khả năng tổng hợp tốt, cân nhắc **projection và aggregation tại nơi lưu trữ** thay vì tải tất cả dòng sang JVM:

```sql
SELECT
    UPPER(TRIM(product_id)) AS product_id,
    COUNT(*) AS paid_rows,
    SUM(amount_vnd) AS total_vnd
FROM sales
WHERE UPPER(TRIM(status)) = 'PAID'
GROUP BY UPPER(TRIM(product_id))
ORDER BY total_vnd DESC, product_id ASC
LIMIT 3;
```

Truy vấn trên là **mẫu SQL khái niệm**. Cách viết `LIMIT`, kiểu số của `SUM`, cách xử lý `NULL`, thứ tự chuỗi (*collation*) và hỗ trợ pushdown phụ thuộc database. Trong hệ thống thật, cần kiểm soát dữ liệu hỏng, trạng thái không hợp lệ và tràn số theo cùng hợp đồng của pipeline.

Để lập báo cáo khu vực, dùng một truy vấn `GROUP BY region` tương ứng. Khi hai báo cáo phải cùng snapshot, đọc chúng trên **cùng snapshot/transaction hoặc nguồn dữ liệu versioned**; nếu không, dữ liệu thay đổi giữa hai truy vấn có thể khiến tổng của hai báo cáo lệch nhau mà không phải lỗi phép cộng.

### 9.2. Khi map tổng hợp không vừa bộ nhớ

Các lựa chọn:

1. **External aggregation:** chia dữ liệu thành các phần, tổng hợp tạm và ghi kết quả trung gian theo khóa vào kho ngoài bộ nhớ; sau đó merge theo khóa.
2. **Partition theo khóa:** đưa cùng mã sản phẩm về một vùng xử lý hoặc kết hợp partial aggregates trước khi reduce.
3. **Kho key-value có hỗ trợ ghi trên đĩa** hoặc engine nhóm dữ liệu ngoài bộ nhớ.
4. **Engine phân tán** khi dữ liệu, CPU hoặc I/O vượt khả năng một máy, với khả năng xử lý shuffle và phục hồi task.

Không giải quyết vấn đề **U quá lớn** bằng cách chỉ tăng K hoặc giảm K: heap chỉ tốn `O(K)`, còn state của phép tổng hợp mới là phần `O(U)`.

### 9.3. Cách mở rộng sang nhiều worker

Trình tự chính xác cho top K **doanh thu cộng dồn theo sản phẩm**:

```mermaid
flowchart TD
    A["Nguồn dữ liệu lớn"] --> B["Nhiều partition đầu vào"]
    B --> C["Filter PAID + normalize"]
    C --> D["Local pre-aggregation theo productId"]
    D --> E["Shuffle và global reduce theo productId"]
    E --> F["Mỗi khóa có tổng doanh thu cuối cùng"]
    F --> G["Top K cục bộ trên các khóa đã hoàn tất"]
    G --> H["Merge ứng viên để ra global top K"]
    H --> I["Kiểm chứng và ghi báo cáo"]
```

**Điểm cần đặc biệt cẩn thận:** không thể luôn tính **top K theo từng partition từ tổng chưa hoàn tất** rồi chỉ merge các ứng viên đó để ra top K toàn cục.

Phản ví dụ với `K = 1`:

| Partition 1 | Tiền | Partition 2 | Tiền |
| --- | ---: | --- | ---: |
| A | 100 | B | 100 |
| X | 60 | X | 60 |

Top 1 ở partition 1 là A, ở partition 2 là B; nếu loại X sớm thì chỉ còn ứng viên A và B. Nhưng **tổng toàn cục X = 120** mới là lớn nhất! Phải **gộp tất cả phần của cùng productId trước khi quyết định top K theo tổng doanh thu toàn cục**.

Sau bước **global reduce**, khi mỗi sản phẩm có đúng **một tổng hoàn chỉnh** thuộc một partition phân công, có thể chọn top K giữa các nhóm hoàn chỉnh trên từng partition rồi merge các danh sách ứng viên thành top K toàn cục, với **cùng một bộ so sánh xác định**. Lý do: một nhóm nằm trong top K toàn cục cũng không thể bị quá K nhóm tốt hơn nó loại khỏi top K trong chính partition chứa nhóm đó.

Đây cũng là nơi phải tách **shuffle để gom theo productId** với **bước lựa chọn top K**; gọi `parallelStream()` trên JVM không tự cung cấp mạng, checkpoint, shuffle hoặc cơ chế khôi phục của engine phân tán.

## 10. Join, skew và kết quả báo cáo tổng hợp

Một bài báo cáo thực tế thường cần join dữ liệu giao dịch với danh mục sản phẩm:

```text
sales:   region, productId, status, amountVnd
catalog: productId, category, displayName
report:  category, paidRows, totalVnd
```

Khi đó cần chú ý:

- **Projection sớm:** chỉ đưa `productId, category` qua join nếu báo cáo không cần dữ liệu khác trong catalog.
- **Cardinality:** nếu mỗi `productId` có đúng một dòng catalog, left join không được nhân bản dòng doanh số; nếu catalog có nhiều dòng cùng khóa, tổng tiền có thể bị nhân lên.
- **Unmatched keys:** catalog thiếu một số `productId`; quyết định gán `UNKNOWN`, từ chối, hay tách nhóm lỗi phải được mô tả và đo lường.
- **Định nghĩa top K:** nếu sau join đổi báo cáo từ top sản phẩm thành top **loại sản phẩm**, phải thực hiện tổng hợp **theo category** rồi mới chọn K.
- **Data skew:** một sản phẩm bán chạy có thể chiếm phần lớn lưu lượng; số partition tăng không tự phá một khóa “nóng” thành nhiều khóa độc lập. Có thể dùng pre-aggregation, salting có gộp lại hoặc chiến lược partition phù hợp.

Ví dụ, báo cáo `GROUP BY category` có thể cho doanh thu khác với top K sản phẩm. **Không được** lấy top K sản phẩm trước rồi cộng theo category và coi đó là top K category; những sản phẩm ngoài top K vẫn góp doanh thu của category.

## 11. Kiểm thử tính đúng và bất biến

Một thuật toán hiệu quả nhưng xếp sai khi bằng điểm hoặc làm thiếu dữ liệu **không đạt yêu cầu**. Tạo một **oracle đơn giản** trên tập nhỏ để so sánh:

1. Đọc toàn bộ đầu vào nhỏ vào bộ nhớ.
2. Chuẩn hóa, lọc và tổng hợp theo đúng hợp đồng.
3. Sắp xếp **tất cả** nhóm theo `(revenue DESC, productId ASC)`.
4. Lấy `min(K, numberOfGroups)` dòng đầu.
5. So sánh danh sách kết quả với thuật toán min-heap.

### Những trường hợp cần kiểm tra

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| File chỉ có header | Không có nhóm, top K rỗng, tổng bằng 0 |
| Mọi dòng là `PENDING` hoặc `CANCELLED` | Không có nhóm PAID, đối soát `paid=0` |
| `K=1` | Đúng một nhóm tốt nhất nếu có nhóm |
| `K=3` với dữ liệu mẫu | `P02, P03, P04` |
| K lớn hơn số khóa | Trả tất cả nhóm có mặt, không thêm nhóm giả |
| Các nhóm cùng doanh thu | Sắp đúng theo `productId ASC` |
| Mã vùng/sản phẩm có khoảng trắng, khác chữ hoa | Cùng nhóm theo quy tắc normalize |
| Dòng PAID tiền 0 | Vẫn tăng `count`, không thay đổi `sum` |
| CSV sai số cột, amount âm, status lạ | Fail-fast có số dòng, không công bố báo cáo |
| Tổng tiền vượt `Long.MAX_VALUE` | Báo lỗi tràn, không trả kết quả số âm |
| Đổi thứ tự dòng | Không đổi map tổng hợp và danh sách top K |
| Chia đầu vào thành nhiều phần | Sau khi gộp **đầy đủ theo khóa**, kết quả bằng chạy toàn bộ |
| Hai bản ghi có nội dung giống nhau | Đếm hai lần theo hợp đồng append-only của ví dụ |

### Các bất biến cốt lõi

Với mỗi tệp hoàn toàn hợp lệ:

\[
\mathrm{inputRows}=\mathrm{paidRows}+\mathrm{filteredRows}
\]

\[
\mathrm{paidRows}
=\sum_{p}\mathrm{paidCountByProduct}(p)
=\sum_{r}\mathrm{paidCountByRegion}(r)
\]

\[
\mathrm{totalPaidRevenue}
=\sum_p \mathrm{revenueByProduct}(p)
=\sum_r \mathrm{revenueByRegion}(r)
\]

Nếu pipeline có phép **join một-nhiều**, **deduplication**, **update/retraction** hoặc **quy đổi tiền**, những bất biến phải được điều chỉnh theo hợp đồng dữ liệu thực tế.

### Gợi ý property-based testing

Sinh một danh sách nhỏ gồm:

- Số sản phẩm từ 0 tới 30, số khu vực từ 0 tới 6, khóa có thể lặp;
- Số tiền nguyên không âm nhỏ để không tràn;
- `PAID/PENDING/CANCELLED` phân bố ngẫu nhiên;
- K trong khoảng `[1,40]`;
- Các trường hợp tất cả khóa cùng tiền, mọi dòng cùng sản phẩm, danh sách rỗng.

Sau đó đối chiếu top K từ heap với oracle sắp xếp toàn bộ nhóm, thử **hoán vị đầu vào** và **chia/gộp partition**. Với test tạo tràn số hoặc dữ liệu lỗi, kiểm tra ngoại lệ theo hợp đồng thay vì tiếp tục giả định các bất biến thành công.

**Lưu ý:** test theo thuộc tính kiểm chứng các trường hợp sinh ra, không phải chứng minh toán học hoàn chỉnh. Trong hệ thống lớn, cần thêm test tích hợp cho database, file lỗi, partition thất bại, retry và tính nhất quán của snapshot nguồn.

## 12. Đo hiệu năng khi dữ liệu đủ lớn

Hãy đo ít nhất bốn nhóm chỉ số:

| Nhóm | Chỉ số | Câu hỏi vận hành |
| --- | --- | --- |
| **Nguồn** | Bản ghi đọc/s, byte/s, lỗi I/O, độ trễ nguồn | Có đọc đủ nhanh và đủ dữ liệu không? |
| **Tính toán** | Bản ghi PAID/s, CPU, heap, GC, số khóa U, độ lớn state | Nút thắt nằm ở parse/aggregate hay bộ nhớ? |
| **Xếp hạng** | Thời gian build top K, kích thước heap, số nhóm được xét | Có sử dụng đúng thuật toán `O(U log K)`? |
| **Công bố** | Kết quả ack/s, ghi/commit latency, lỗi sink | Đã ghi đủ báo cáo và xác nhận thành công chưa? |

**Thông lượng xử lý** và **tốc độ công bố đầu ra** dùng đơn vị khác nhau. Ví dụ một batch đọc một triệu dòng, tổng hợp thành 20.000 sản phẩm và chỉ công bố top 10; không thể nhìn 10 output records rồi kết luận pipeline bỏ mất 999.990 dòng. Cần đối soát bằng số dòng hợp lệ, tổng tiền và toàn bộ nhóm **trước khi rút gọn top K**.

Khi thử tải:

1. Dùng tập dữ liệu đại diện về **số dòng N, số khóa U, phân bố hot key** và kích thước record.
2. Đo riêng thời gian đọc, normalize/filter, cập nhật map, chọn top K và ghi kết quả.
3. Tăng N với U cố định, rồi tăng U với N cố định để thấy hai kiểu áp lực khác nhau.
4. Theo dõi kích thước heap, GC pause, memory pressure, file I/O, queue và sink acknowledgment.
5. So sánh một luồng với parallel/distributed **chỉ sau khi xác minh tính đúng**.

Với batch đã nạp đủ vào RAM, Java Stream API và `Collectors.groupingBy` có thể rất tiện. Nhưng **đưa toàn bộ file vào `List` chỉ để tận dụng `parallelStream`** thường không phải chiến lược tốt khi dữ liệu lớn hơn RAM.

## 13. Lỗi, idempotency và công bố an toàn

### 13.1. Không công bố kết quả nửa chừng

Với file lỗi ở dòng cuối, chương trình đã có thể tính nhiều nhóm trước khi phát hiện vấn đề. Nếu đang gửi từng nhóm ra hệ ngoài trong lúc còn đọc, một báo cáo **không đầy đủ** có thể đã đến đích.

Thiết kế batch an toàn hơn:

```text
READING -> VALIDATING -> AGGREGATING -> VERIFYING
        -> WRITING_STAGING -> COMMITTING -> COMPLETED
                  \-> FAILED / QUARANTINED (theo chính sách)
```

Ví dụ Java ghi console sau khi hoàn tất và đối soát; với sink thật, có thể ghi bản báo cáo vào **vùng staging gắn runId**, kiểm tra count/hash/total, rồi commit hoặc chuyển con trỏ phiên bản báo cáo theo giao dịch/hợp đồng hệ thống đích.

### 13.2. Retry không được cộng trùng

Khi xử lý event hoặc file có thể chạy lại:

- Xác định **run ID, batch ID, source snapshot** và khóa idempotency.
- Đừng ghi kết quả kiểu “cộng thêm vào doanh thu hiện tại” nếu retry có thể chạy hai lần mà không phát hiện.
- Ưu tiên **upsert theo khóa kết quả** như `(reportDate, productId, reportVersion)` hoặc công bố một bản báo cáo nguyên tử đã đối soát.
- Với Kafka/streaming, checkpoint/transaction có phạm vi bảo đảm cụ thể; **exactly-once ở một stage không tự đảm bảo exactly-once cho mọi sink bên ngoài**.
- Tách sự kiện nghiệp vụ bị phát trùng với task retry; hai loại trùng lặp cần cơ chế phát hiện khác nhau.

### 13.3. Dữ liệu nhạy cảm và lineage

Không cần đưa email, địa chỉ, số điện thoại vào phép tính top K theo mã sản phẩm. Hãy projection trước aggregation, join và shuffle. Log lỗi nên chứa **mã lỗi, số dòng hoặc ID có kiểm soát**, không ghi nguyên bản ghi có thông tin khách hàng. Lineage có thể lưu **nguồn file, snapshot, phiên bản transform, số dòng hợp lệ/bị loại và kiểm chứng tổng**, giúp truy vết khi kết quả bất thường.

### 13.4. Sự khác biệt giữa báo cáo chính xác và xấp xỉ

Với tập khóa quá lớn hoặc yêu cầu độ trễ thấp, một số thuật toán **heavy hitters/approximate top K** dùng bộ nhớ nhỏ hơn nhưng trả ứng viên/điểm số xấp xỉ. Chúng có thể phù hợp để giám sát xu hướng, nhưng phải công bố **sai số và phạm vi bảo đảm**.

Nếu hợp đồng yêu cầu **top K doanh thu chính xác để đối soát tài chính**, không nên thay bằng thuật toán xấp xỉ mà không thông báo. Đặc biệt khi chỉ cần top K theo **tổng doanh thu từng khóa**, loại ứng viên dựa trên số lần xuất hiện mà bỏ qua số tiền có thể làm sai thứ hạng.

## 14. Bài tập mở rộng và tiêu chí hoàn thành

### Bài tập A — Top K theo số lượng

Thay tiêu chí xếp hạng từ `totalVnd DESC` thành `paidRows DESC`, tie-break vẫn bằng `productId ASC`. Không thay đổi phép tổng hợp vì `Stats` đã có cả số dòng và doanh thu.

**Câu hỏi kiểm chứng:** với dữ liệu mẫu, sản phẩm nào dẫn đầu theo số dòng? `P02` có 3 dòng, còn P01/P03/P04 có 2 dòng. Với K lớn hơn 1, tie-break theo mã sản phẩm sẽ quyết định thứ tự các nhóm cùng 2 dòng.

### Bài tập B — Top K cho từng khu vực

Đổi khóa tổng hợp thành cặp `(region, productId)`. Sau khi có doanh thu cuối theo cặp:

1. Nhóm cặp theo khu vực.
2. Dùng một heap kích thước K **cho mỗi khu vực**.
3. Sắp từng top K theo cùng quy tắc `revenue DESC, productId ASC`.
4. Đối soát tổng theo từng khu vực **trước khi chỉ giữ K sản phẩm**.

**Không lấy top K toàn quốc rồi lọc theo khu vực**, vì sản phẩm đứng đầu riêng ở một khu vực có thể không xuất hiện trong bảng toàn quốc.

### Bài tập C — Join danh mục sản phẩm

Tạo danh mục `(productId, category)` có khóa duy nhất, join với dữ liệu bán hàng rồi lập **top 3 category** theo doanh thu. Kiểm chứng `count/sum` không đổi qua join khi mọi sản phẩm có đúng một category hợp lệ; thêm trường hợp thiếu khóa để xác định chính sách `UNKNOWN` hoặc từ chối.

### Bài tập D — Dữ liệu nhiều partition

Chia tệp thành hai phần. Thử **top K từ partial sums** rồi merge và dùng phản ví dụ X/A/B ở mục 9 để chứng minh cách làm sai. Sau đó sửa bằng **global reduce theo khóa trước**; so top K sau sửa với kết quả xử lý toàn bộ tệp.

### Checklist đánh giá

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Đúng hợp đồng | Filter, chuẩn hóa, giá trị âm, trạng thái và tie-break được định nghĩa rõ |
| Đúng kết quả | K=3 cho `P02, P03, P04` với doanh thu `300, 250, 250` |
| Đối soát | Số dòng `12=10+2`; tổng các nhóm sản phẩm và khu vực đều bằng `1150` |
| Giới hạn bộ nhớ | Không giữ toàn bộ N dòng; hiểu map vẫn giữ U sản phẩm và R khu vực |
| Top K hiệu quả | Heap không quá K phần tử; tie-break xác định |
| Dữ liệu lớn | Có phương án external aggregation/SQL/distributed khi U vượt RAM |
| Phân tán đúng | Không bỏ khóa trước global aggregation; partition retry không nhân đôi kết quả |
| Streaming đúng | Xác định window, lateness, state, cập nhật/rút lại kết quả và thời điểm công bố |
| An toàn vận hành | Không xuất bản báo cáo một phần khi lỗi; có runId, commit/idempotency |
| Đo đạc | Có throughput, heap/GC, số khóa, độ trễ ghi/ack và kiểm chứng kết quả |

**Ghi nhớ:** bài toán **top K của doanh thu tổng hợp** luôn cần xác định **khóa và phép gộp**, hoàn tất số liệu của mỗi nhóm, rồi **mới chọn K nhóm cao nhất**. Trong một JVM, `HashMap` kết hợp min-heap kích thước K là lời giải hữu ích khi số khóa còn vừa bộ nhớ. Với dữ liệu thực sự lớn, cần **external hoặc distributed aggregation trước khi xếp hạng**, cùng đối soát count/sum, quy tắc tie-break, xử lý lỗi và công bố kết quả có kiểm soát.
