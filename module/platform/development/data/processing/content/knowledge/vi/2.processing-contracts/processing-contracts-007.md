# Chọn kết quả chính xác hoặc xấp xỉ theo nhu cầu

> **Chương:** Hợp đồng xử lý  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Quyết định khi nào pipeline cần kết quả chính xác, khi nào có thể dùng kết quả xấp xỉ; mô tả rõ sai số, độ trễ, trạng thái, khả năng chạy lại và cách kiểm chứng kết quả qua Java Collections, Stream API, batch, streaming và xử lý phân tán.

Một pipeline có thể tính **đúng tuyệt đối trên dữ liệu nó đã nhận** mà vẫn làm sai quyết định nghiệp vụ nếu nguồn thiếu sự kiện, dữ liệu đến muộn, đơn vị đo bị hiểu nhầm hoặc kết quả xuất bản quá trễ. Ngược lại, một con số xấp xỉ có sai số được định nghĩa và kiểm tra có thể hữu ích hơn nhiều cho bảng điều khiển hoạt động gần thời gian thực.

Vì vậy, lựa chọn “chính xác hay xấp xỉ” là một phần của **hợp đồng xử lý**: đầu vào nào được chấp nhận, phép tính nào được thực hiện, sai số được phép đến đâu, khi nào kết quả sẵn sàng, và hệ thống phải làm gì nếu không đạt cam kết.

## 1. Phân biệt ba nghĩa thường bị trộn lẫn

Giả sử trong một giờ có các sự kiện truy cập trang sản phẩm. Cần hiển thị số khách hàng duy nhất và tổng tiền thanh toán.

**Kết quả chính xác (exact)** là kết quả phù hợp hoàn toàn với phép tính đã định nghĩa **trên tập dữ liệu hợp lệ thuộc phạm vi hợp đồng**. Ví dụ, nếu đã chốt tất cả đơn thanh toán hợp lệ của ngày D và quy tắc khử trùng lặp theo mã giao dịch, doanh thu là tổng số tiền của tập đó.

**Kết quả xấp xỉ (approximate)** là ước lượng cho cùng đại lượng mục tiêu, dùng kỹ thuật như lấy mẫu, sketch, histogram hoặc tóm tắt phân vị để giảm bộ nhớ, công tính hoặc thời gian đáp ứng. Ước lượng phải đi kèm phát biểu sai số và điều kiện áp dụng.

**Kết quả chưa hoàn tất (provisional)** là kết quả có thể thay đổi vì dữ liệu của khoảng thời gian đó chưa nhận đủ hoặc chưa hết thời gian cho phép đến muộn. Một kết quả tạm thời có thể được tính bằng thuật toán exact trên mọi bản ghi đã đến; điều đó **không** biến nó thành kết quả cuối cùng của toàn bộ dữ liệu cần có.

| Thuộc tính | Câu hỏi riêng cần trả lời | Ví dụ |
| --- | --- | --- |
| Độ chính xác của thuật toán | Có tính đúng phép toán đã định nghĩa hay dùng ước lượng? | Đếm distinct bằng Set so với HyperLogLog |
| Độ đầy đủ của dữ liệu | Đã nhận đủ bản ghi thuộc phạm vi cần tính chưa? | Đơn hàng từ một phân vùng vẫn chưa đồng bộ |
| Tính cuối cùng của kết quả | Giá trị có thể được cập nhật sau khi công bố không? | Doanh thu cửa sổ đang mở so với kỳ kế toán đã khóa |
| Độ trễ | Mất bao lâu sau thời điểm phát sinh để có kết quả? | Dashboard T+1 phút so với báo cáo T+1 ngày |
| Tính lặp lại | Cùng đầu vào và cấu hình có tái tạo cùng kết quả không? | Batch dùng snapshot cố định và công thức có phiên bản |

Ví dụ, giá trị “1.000 khách hàng” được tính chính xác trên 80% sự kiện đã tới không bảo đảm số khách hàng thực sự là 1.000. Mất dữ liệu, bản ghi sai hoặc nguồn chậm là vấn đề **chất lượng và độ đầy đủ dữ liệu**, phải quản lý riêng với sai số thuật toán.

## 2. Đi từ quyết định nghiệp vụ đến yêu cầu tính toán

Không có thuật toán nào luôn tốt nhất. Hãy hỏi: **Nếu sai khác ở con số này, ai sẽ chịu tác động và có thể sửa lại bằng cách nào?**

| Nhu cầu | Lựa chọn ban đầu | Lý do và điều kiện |
| --- | --- | --- |
| Hóa đơn, thanh toán, công nợ, sổ cái | **Exact** | Sai một đơn vị tiền vẫn có hậu quả; cần quy tắc giao dịch, làm tròn, đối soát và khả năng kiểm toán |
| Tổng số đơn đã thanh toán để chốt ca | **Exact** | Cần khử trùng lặp, xác định cutoff và khóa dữ liệu |
| Số người dùng duy nhất để hiển thị dashboard trong giờ | **Approximate có kiểm soát** | Đếm distinct trên lượng sự kiện lớn có thể tốn state; cần đo sai số với reference exact |
| Top sản phẩm đang được xem nhiều | **Exact hoặc approximate** | Đủ dùng nếu chỉ gợi ý xu hướng; cần exact nếu dùng để phân bổ thưởng hay xếp hạng có ràng buộc |
| p95/p99 độ trễ ở quy mô lớn | **Approximate có kiểm soát** | Có thể dùng histogram/sketch/thuật toán phân vị; phải xác định cách tính và độ nhạy ở đuôi phân phối |
| Thống kê dữ liệu hiếm hoặc nhóm rất nhỏ | **Ưu tiên exact** | Sai số tương đối của ước lượng dễ lớn và gây hiểu nhầm |
| Giới hạn an toàn, cảnh báo vi phạm bắt buộc | **Exact hoặc quy tắc bảo thủ đã thẩm định** | Không để sai số làm bỏ sót sự kiện quan trọng; kiểm chứng cả false negative |
| Khám phá dữ liệu lớn, truy vấn tương tác | **Approximate rồi exact khi cần** | Có thể dùng ước lượng để định hướng, sau đó xác nhận chính xác trước quyết định có rủi ro cao |

**Không nên suy ra “streaming = approximate”.** Streaming vẫn có thể duy trì tổng hay số đếm exact theo từng khóa/cửa sổ khi thiết kế trạng thái và cơ chế giao nhận phù hợp. Ngược lại, một batch vẫn có thể dùng lấy mẫu hay sketch để đáp ứng giới hạn tài nguyên.

Trước khi quyết định, trả lời các câu hỏi:

1. **Đại lượng cần đo là gì?** Tổng tiền, số bản ghi, số khóa duy nhất, trung bình, phân vị hay xếp hạng?
2. **Dùng kết quả để làm gì?** Xem nhanh, vận hành nội bộ, phân bổ ngân sách, lập hóa đơn hay ra quyết định có tác động cao?
3. **Chi phí sai số là gì?** Sai lệch tối đa chấp nhận được theo đơn vị tuyệt đối/tương đối, và sai lệch một chiều có nghiêm trọng hơn không?
4. **Bao giờ cần kết quả?** Sau vài giây, vài phút, cuối giờ hay sau khi đối soát xong?
5. **Khối lượng và ràng buộc hệ thống ra sao?** Số lượng khóa, tỷ lệ sự kiện/giây, mức RAM, độ trễ join, độ phân tán, nhu cầu chạy lại?
6. **Có ground truth để đối chiếu không?** Nếu chưa có, sẽ xây dựng bộ dữ liệu chuẩn, lấy mẫu kiểm toán hoặc chạy exact định kỳ như thế nào?

~~~mermaid
flowchart TD
    A["Xác định metric và quyết định sử dụng"] --> B{"Sai lệch có thể gây tổn thất không chấp nhận được?"}
    B -- "Có" --> C["Ưu tiên exact, bổ sung đối soát"]
    B -- "Không hoặc đã có ngưỡng chấp nhận" --> D{"Exact có đáp ứng thời gian và tài nguyên?"}
    D -- "Có" --> E["Dùng exact để đơn giản hóa hợp đồng"]
    D -- "Không" --> F["Chọn kỹ thuật approximate phù hợp"]
    F --> G["Định nghĩa sai số và phép kiểm chứng"]
    C --> H["Xác định độ đầy đủ, trễ và phục hồi"]
    E --> H
    G --> H
    H --> I["Theo dõi SLO, xử lý trường hợp vượt ngưỡng"]
~~~

Ở mỗi nhánh, điều kiện **nhận đủ dữ liệu, xử lý trùng, lỗi và cập nhật muộn** vẫn phải được mô tả riêng.

## 3. Viết hợp đồng kết quả trước khi chọn thư viện

Một metric thiếu định nghĩa thường khó kiểm thử hơn một thuật toán khó. Hợp đồng nên chứa các thành phần sau:

| Thành phần | Nội dung bắt buộc | Ví dụ |
| --- | --- | --- |
| Tên và đơn vị | Tên metric, đơn vị, người sử dụng | unique_active_accounts, tài khoản |
| Phạm vi | Loại sự kiện, trạng thái, tenant, bộ lọc | Tài khoản có ít nhất một sự kiện hợp lệ |
| Thời gian | Event time hay processing time, timezone, kiểu cửa sổ | Cửa sổ tumbling 1 giờ theo UTC |
| Khóa và trùng lặp | Nhận diện thực thể và sự kiện gửi lại | customerId chuẩn hóa; một khách tính một lần |
| Chất lượng đầu vào | Quy tắc missing/null/invalid | customerId thiếu vào dòng dữ liệu lỗi |
| Phương pháp | Exact Set/HashMap hoặc thuật toán approximate cụ thể | HyperLogLog với p = 14 |
| Sai số | Dạng sai số, cách kiểm thử, độ lớn dữ liệu áp dụng | Điều kiện nghiệm thu ở phần dưới |
| Xuất bản | Thời điểm có bản tạm, thời điểm chốt | Cập nhật mỗi phút, chốt sau cuối giờ 5 phút |
| Đến muộn và sửa đổi | Allowed lateness, correction, retract, xóa dữ liệu | Cho nhận muộn 2 phút, sau đó chuyển luồng xử lý bổ sung |
| Phục hồi | Khả năng replay, checkpoint, idempotent sink | State và vị trí đọc khôi phục nhất quán |
| Theo dõi và fallback | Metrics, cảnh báo, hành động khi vượt ngưỡng | Cảnh báo; chạy exact batch đối chiếu, gắn nhãn kết quả |

### Ví dụ một hợp đồng approximate có thể kiểm tra

**Metric:** Số tài khoản hoạt động duy nhất mỗi giờ.

- **Nguồn:** Sự kiện hợp lệ có customerId, tính theo event time, cửa sổ một giờ theo UTC. Chuẩn hóa định danh bằng cùng một quy tắc ở tất cả worker.
- **Mục đích:** Dashboard theo dõi lưu lượng; không dùng làm chứng từ tính phí.
- **Cách tính:** HyperLogLog với độ chính xác p = 14, cùng thuật toán băm và cấu hình trên mọi phân vùng; merge các sketch tương thích.
- **Xuất bản:** Giá trị tạm cập nhật mỗi phút. Với sự kiện đến muộn được chấp nhận trong 2 phút sau cuối cửa sổ, kết quả chốt mục tiêu sẵn sàng trong 5 phút sau cuối giờ.
- **Nghiệm thu sai số:** Trên tập kiểm định đại diện, ít nhất 95% cửa sổ có **sai số tương đối không quá 2%** khi giá trị exact tham chiếu từ 1.000 tài khoản trở lên; với cửa sổ nhỏ hơn 1.000, yêu cầu **sai số tuyệt đối không quá 20 tài khoản**. Kiểm tra riêng các nhóm có nhiều định danh trùng, lượng truy cập thấp và dữ liệu dồn đột biến.
- **Vi phạm:** Nếu sai số vượt ngưỡng hoặc kết quả không có đúng hạn, gắn trạng thái chất lượng, cảnh báo và chạy phép đối chiếu exact; tránh tự động coi ước lượng là số chốt đáng tin cậy.

Đây là **tiêu chí nghiệm thu thực nghiệm** trên nhiều cửa sổ, không phải tuyên bố rằng từng kết quả riêng lẻ có xác suất 95% nằm trong ngưỡng 2%. Muốn công bố *khoảng tin cậy thống kê*, phải nêu phương pháp và giả định thống kê riêng. Ngoài ra, cửa sổ có nguồn dữ liệu không đầy đủ vẫn phải được gắn cờ dù sketch có sai số thuật toán thấp.

## 4. Khi đã chọn exact, vẫn phải định nghĩa thế nào là “đúng”

### 4.1. Exact trên tập dữ liệu nào?

Với doanh thu theo sản phẩm, quy tắc nghiệp vụ có thể là:

\[
R(p, W) = \sum_{\substack{e\in E_W\\e.productId=p\\e\text{ hợp lệ, không trùng}}} e.amount
\]

Trong đó **E_W** là tập sự kiện thuộc cửa sổ W theo hợp đồng; số tiền dùng đúng đơn vị tiền tệ và quy tắc giao dịch. Công thức không tự giải quyết việc một giao dịch hoàn tiền được biểu diễn bằng sự kiện âm, bản ghi đảo bút toán hay trạng thái thay thế. Cần thống nhất mô hình ấy trước khi cộng.

**Exact trong số học** cũng cần được phân biệt:

- Với số tiền thập phân có giới hạn chữ số, **BigDecimal** giữ phép tính thập phân theo quy tắc đã xác định; chọn scale và RoundingMode rõ ràng ở nơi nghiệp vụ yêu cầu làm tròn.
- **double** lưu dạng nhị phân dấu phẩy động; nhiều giá trị thập phân không biểu diễn chính xác. Phép cộng song song có thể khác thứ tự và sai lệch ở các bit cuối do tính không kết hợp tuyệt đối của số học floating point.
- Exact về phép tổng không tự bảo đảm **đã nhận đủ đầu vào**, không thay thế khử trùng lặp và không tự tạo bảo đảm “exactly-once”.
- Một phép toán phi kết hợp hoặc phụ thuộc thứ tự (ví dụ chọn bản ghi đầu tiên) có thể cho kết quả khác khi thay đổi thứ tự xử lý; phải nêu rõ cách giải quyết xung đột.

### 4.2. Java Collections và Stream API cho tổng doanh thu exact

Đoạn sau dùng **Java 17+**, nhận danh sách bản ghi đã xác định đơn vị tiền. Nếu có dữ liệu không hợp lệ hoặc cùng eventId nhưng nội dung mâu thuẫn, chương trình **báo lỗi** thay vì chọn đại một giá trị. Việc xử lý lỗi thành hàng đợi cách ly sẽ thuộc lớp ingestion trong ứng dụng thực tế.

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ExactRevenueDemo {
    record Sale(String eventId, String productId, BigDecimal amount) {}

    static Map<String, BigDecimal> revenueByProduct(List<Sale> input) {
        Map<String, Sale> uniqueByEventId = input.stream()
            .map(sale -> {
                Objects.requireNonNull(sale, "Null sale");
                if (sale.eventId() == null || sale.eventId().isBlank()
                        || sale.productId() == null
                        || sale.productId().isBlank()
                        || sale.amount() == null
                        || sale.amount().signum() <= 0) {
                    throw new IllegalArgumentException(
                        "Invalid sale: " + sale
                    );
                }
                return sale;
            })
            .collect(Collectors.toMap(
                Sale::eventId,
                Function.identity(),
                (oldSale, newSale) -> {
                    if (!oldSale.equals(newSale)) {
                        throw new IllegalStateException(
                            "Conflicting eventId: " + oldSale.eventId()
                        );
                    }
                    return oldSale; // Sự kiện gửi lại với cùng payload
                },
                LinkedHashMap::new
            ));

        return uniqueByEventId.values().stream()
            .collect(Collectors.groupingBy(
                Sale::productId,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, Sale::amount, BigDecimal::add
                )
            ));
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale("E1", "SP1", new BigDecimal("100.00")),
            new Sale("E2", "SP1", new BigDecimal("25.00")),
            new Sale("E3", "SP2", new BigDecimal("80.00")),
            new Sale("E1", "SP1", new BigDecimal("100.00"))
        );

        System.out.println(revenueByProduct(sales));
        // {SP1=125.00, SP2=80.00}
    }
}
~~~

Ở đây:

1. **map** kiểm tra hợp đồng đầu vào và dừng khi gặp lỗi thay vì âm thầm biến đổi một giao dịch sai.
2. **toMap** khử trùng lặp theo eventId; việc dùng **record.equals** đòi các trường trùng khớp theo phép so sánh Java, kể cả scale của BigDecimal. Nếu nghiệp vụ coi 100.0 và 100.00 là cùng số tiền, cần chuẩn hóa biểu diễn trước phép so sánh.
3. **groupingBy + reducing** cộng BigDecimal theo productId và tạo Map sắp theo khóa để đầu ra ổn định, thuận tiện kiểm chứng.
4. Kết quả là exact **trên tập được truyền vào** theo quy tắc trên. Nếu đầu vào chưa đủ hoặc có sự kiện thanh toán đến muộn, phải chốt/reconcile theo hợp đồng thời gian; ví dụ không giải quyết toàn bộ bài toán ấy.

**Giới hạn tài nguyên:** HashMap khử trùng lặp giữ một bản ghi cho mỗi eventId trong batch. Với luồng dài không giới hạn, phải đặt phạm vi dedup và thiết kế state bền vững/TTL; không thể giữ tất cả mã giao dịch mãi trong RAM.

## 5. Khi approximate đem lại lợi ích thực sự

Chỉ nên thêm xấp xỉ khi phép exact không đáp ứng đủ yêu cầu **độ trễ, RAM, I/O, chi phí lưu trữ hoặc khả năng merge phân tán**. Đừng sử dụng approximate vì tên thuật toán nghe hiện đại nếu phép exact vốn đã rẻ.

| Bài toán | Cách exact phổ biến | Cách approximate thường dùng | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| Số giá trị duy nhất | HashSet các khóa đã thấy | HyperLogLog | Sai số số lượng distinct; chuẩn hóa khóa, hashing, merge |
| Phân vị p95/p99 | Lưu/sắp xếp tất cả giá trị hoặc cấu trúc exact phù hợp | KLL sketch, t-digest, histogram, lấy mẫu | Sai số theo **rank** hay theo **giá trị**; dữ liệu đuôi dài |
| Tần suất/top-k | Map đếm đầy đủ từng khóa | Count-Min Sketch kết hợp ứng viên heavy hitter | Đếm quá ước lượng, va chạm băm, khả năng bỏ sót top-k |
| Trung bình từ dữ liệu cực lớn | Tổng và đếm chính xác | Lấy mẫu xác suất | Sai lệch chọn mẫu, phương sai, phân tầng |
| Tổng tiền theo sản phẩm | BigDecimal cộng chính xác | Thường **không cần** approximate | Nếu số nhóm ít, exact thường rẻ và an toàn hơn |

### 5.1. HyperLogLog: đổi bộ nhớ lấy sai số

Đếm khách hàng duy nhất với Set cần giữ nhiều định danh khi cardinality lớn. HyperLogLog (HLL) lưu một bộ thanh ghi tóm tắt dựa trên giá trị băm. Ước lượng cardinality được tính từ trạng thái này; các sketch cùng cấu hình có thể gộp lại khi dữ liệu được chia partition.

Với HLL cổ điển, sai số chuẩn tương đối (*relative standard error*, RSE) thường xấp xỉ:

\[
\mathrm{RSE}\ \approx\ \frac{1{,}04}{\sqrt{m}},\quad m = 2^p
\]

Nếu p = 14, số thanh ghi m = 16.384 và RSE lý thuyết khoảng **0,81%** trong điều kiện thích hợp. Đây **không phải** ngưỡng sai số tối đa, và cũng không có nghĩa mọi lần đo đều sai khác dưới 0,81%. Hành vi thực tế còn phụ thuộc thuật toán băm, cách triển khai, hiệu chỉnh bias và cardinality.

HLL chuẩn phù hợp với **thêm phần tử và merge**, nhưng không hỗ trợ xóa chính xác từng định danh. Nếu phải thu hồi một lượt truy cập hoặc áp dụng yêu cầu xóa dữ liệu, cần thiết kế bổ sung: tính lại cửa sổ từ dữ liệu gốc, sketch hỗ trợ cập nhật phù hợp, hoặc một mô hình exact cho phần bị sửa.

### 5.2. Phân vị: xác định đang đo sai số nào

Một kết quả p99 ước lượng bằng 850 ms có thể được đánh giá theo ít nhất hai cách:

- **Rank error:** Phần tử ước lượng thực chất nằm tại phân vị nào (ví dụ p98,8 hay p99,2)? Các thuật toán sketch thường mô tả bảo đảm theo thứ hạng.
- **Value error:** Giá trị bao nhiêu mili giây so với phân vị exact? Nếu phân phối có đuôi dài, sai số rank nhỏ vẫn có thể gây sai số giá trị lớn.

Bởi vậy, ghi “p99 sai số 1%” mà không nêu đó là **1% rank, 1% giá trị hay 1 điểm phần trăm phân vị** là chưa đủ để nghiệm thu.

### 5.3. Count-Min Sketch: hiểu thiên lệch

Count-Min Sketch ước lượng số lần xuất hiện của khóa bằng các bảng đếm theo hàm băm. Va chạm có thể làm **đếm cao hơn** giá trị thực trong mô hình chỉ cộng không âm. Nếu dùng CMS để tìm top-k, chỉ sketch đếm thôi chưa nhất thiết trả về danh sách mọi khóa tiềm năng; phải duy trì hoặc phát hiện tập ứng viên. Với sự kiện trừ/thu hồi, cần kiểm tra biến thể thuật toán và bảo đảm của nó.

### 5.4. Lấy mẫu: gọn nhẹ nhưng dễ bị lệch

Lấy 1.000 bản ghi đầu tiên trong mỗi lô không bảo đảm đại diện: dòng dữ liệu có thể được sắp theo giờ, phân vùng hoặc nhóm khách hàng. Một phương pháp lấy mẫu xác suất có thiết kế rõ (ví dụ reservoir sampling trên một luồng hữu hạn) hữu ích hơn vì mọi quan sát có cơ hội được chọn theo quy tắc đã biết.

Tuy nhiên, lấy mẫu có thể kém hiệu quả với **sự kiện hiếm** hoặc phân vị rất cao. Phân vị p99 thường cần kiểm chứng trên nhiều cửa sổ và trên các trường hợp có độ trễ bất thường. Với dữ liệu chia theo nhiều nguồn có quy mô rất khác nhau, việc lấy cùng số lượng mẫu ở mỗi nguồn mà không điều chỉnh trọng số có thể tạo thiên lệch.

## 6. Ví dụ Java: ước lượng p95 bằng reservoir sampling

Đoạn **Java 17+** dưới đây giữ tối đa 256 số đo độ trễ trong reservoir và tính phân vị p95 của mẫu. Phần tạo danh sách 10.000 số đo chỉ để có dữ liệu kiểm thử và so với p95 exact; trong pipeline thật có thể đẩy từng số đo vào sampler mà không lưu toàn bộ danh sách.

~~~java
import java.util.*;
import java.util.stream.LongStream;

public class ApproximateP95Demo {
    // Reservoir sampling trên luồng duyệt tuần tự; mẫu đều theo số bản ghi.
    static List<Long> sample(Iterable<Long> values, int capacity, long seed) {
        if (capacity <= 0) throw new IllegalArgumentException("capacity");
        List<Long> reservoir = new ArrayList<>(capacity);
        Random random = new Random(seed);
        int seen = 0;

        for (Long value : values) {
            if (value == null || value < 0) {
                throw new IllegalArgumentException("Invalid latency");
            }
            seen++;
            if (reservoir.size() < capacity) {
                reservoir.add(value);
            } else {
                int position = random.nextInt(seen);
                if (position < capacity) {
                    reservoir.set(position, value);
                }
            }
        }
        return reservoir;
    }

    // Định nghĩa nearest-rank cho percentile 0 < q <= 1.
    static long nearestRankPercentile(List<Long> values, double q) {
        if (values.isEmpty() || !(q > 0 && q <= 1)) {
            throw new IllegalArgumentException("values / q");
        }
        List<Long> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        int index = (int) Math.ceil(q * sorted.size()) - 1;
        return sorted.get(index);
    }

    public static void main(String[] args) {
        // Fixture có phần lớn độ trễ thấp và một số đỉnh độ trễ.
        List<Long> all = LongStream.range(0, 10_000)
            .map(i -> 10 + (i % 200) + (i % 97 == 0 ? 600 : 0))
            .boxed()
            .toList();

        long exactP95 = nearestRankPercentile(all, 0.95);
        List<Long> reservoir = sample(all, 256, 42L);
        long estimatedP95 = nearestRankPercentile(reservoir, 0.95);

        System.out.println("exact p95 = " + exactP95 + " ms");
        System.out.println("sample p95 = " + estimatedP95 + " ms");
        System.out.println("absolute error = "
            + Math.abs(exactP95 - estimatedP95) + " ms");
    }
}
~~~

Điểm cần hiểu:

- Thuật toán reservoir giữ **O(k) phần tử** với k = 256 và cập nhật qua mỗi quan sát, còn cách tính p95 exact bằng sắp xếp trong ví dụ cần lưu mọi giá trị để đối chiếu.
- Dùng cùng seed và **cùng thứ tự sự kiện** cho kết quả mẫu tái tạo được. Seed cố định không tạo ra bảo đảm sai số; kết quả khác khi thứ tự hoặc đầu vào thay đổi.
- Kích thước mẫu 256 chỉ là lựa chọn minh họa, **không** mặc nhiên đạt sai số ±2% hay bất kỳ cam kết nào. Phải đo trên phân phối và quy mô thật.
- Bộ đếm **int seen** minh họa cho số phần tử tối đa trong phạm vi int; với luồng lớn hơn giới hạn đó cần bộ đếm long và phép sinh số ngẫu nhiên có cận kiểu long phù hợp.
- Reservoir theo cửa sổ cần xác định cách nhận late events và kết thúc cửa sổ. Nếu phải xóa hay thu hồi bản ghi đã lấy mẫu, thuật toán cần cấu trúc hoặc cách tính lại phù hợp.
- Trong hệ thống phân tán, ghép tùy tiện hai reservoir có kích thước bằng nhau không tạo mẫu đều toàn cục nếu số sự kiện của hai partition khác nhau. Cần lấy mẫu có trọng số theo quy mô hoặc thuật toán merge được thiết kế riêng.

**Bài thử quan trọng:** Chạy nhiều seed và nhiều bộ dữ liệu (đều, lệch, nhiều outlier, ít điểm dữ liệu), so với nearest-rank exact. Ghi tỷ lệ cửa sổ đạt ngưỡng sai số giá trị/rank đã công bố. Nếu SLA đòi độ chính xác p99 rất cao, nên đánh giá sketch phân vị chuyên dụng thay vì chỉ tăng reservoir một cách cảm tính.

## 7. Batch, streaming và phân tán thay đổi hợp đồng thế nào?

### Batch

Trong batch, tập dữ liệu hữu hạn có thể được chốt và chạy lại. Nếu có đủ RAM, đếm distinct bằng HashSet hay sắp xếp toàn bộ độ trễ thường dễ kiểm chứng. Khi dữ liệu vượt ngân sách tài nguyên, có thể dùng phân vùng, external sort hoặc approximate. **Kích thước lớn không bắt buộc phải approximate**: thuật toán exact vẫn có thể hoạt động với hệ lưu trữ ngoài RAM và xử lý phân tán, đổi lại chi phí và thời gian.

Hợp đồng batch nên chốt **phiên bản đầu vào, dữ liệu tham chiếu, công thức, timestamp cutoff và nơi ghi kết quả**. Nếu vừa dùng nguồn mới vừa dùng snapshot tham chiếu cũ mà không ghi rõ, phép tính có thể tái chạy ra khác.

### Streaming

Streaming có thể giữ tổng hoặc đếm chính xác theo khóa mà chỉ cần state nhỏ nếu phép tính có thể cập nhật tăng dần. Nhưng distinct exact lâu dài có thể cần nhiều khóa trong state. Sketch thường hữu ích hơn với distinct, phân vị hoặc top-k ở cardinality cao.

Với cửa sổ theo **event time**, phải xác định:

- **Window:** Biên trái gồm, biên phải loại; ví dụ [10:00, 10:05) và [10:05, 10:10).
- **Watermark:** Chỉ báo tiến độ thời gian sự kiện của luồng, giúp quyết định khi nào kích hoạt/chốt cửa sổ theo chính sách. Watermark không chứng minh rằng nguồn đã gửi đủ mọi sự kiện.
- **Allowed lateness:** Khoảng cho phép cập nhật cửa sổ khi có sự kiện đến muộn; cần chỉ ra liệu đầu ra phát lại giá trị mới, dùng update/upsert, hay tạo bản điều chỉnh.
- **State TTL:** Giới hạn trạng thái retained; TTL quá ngắn ảnh hưởng khử trùng lặp và sửa sự kiện muộn, TTL quá dài gây tăng tài nguyên.

Ví dụ, tổng tiền cửa sổ 10:00–10:05 đã được xuất bản lúc 10:06; đơn phát sinh lúc 10:04 nhưng chỉ đến lúc 10:07. Thuật toán cộng BigDecimal vẫn exact trên số bản ghi đã đến lúc 10:06, nhưng kết quả tạm **thiếu đơn**. Thiết kế phải quy định có cập nhật báo cáo lúc 10:07 hay đưa vào đối soát riêng. Sketch approximate cũng phải xử lý vấn đề đầy đủ dữ liệu ấy tương tự.

### Phân tán

Với tổng/đếm exact, có thể tính **partial aggregate** theo partition và gộp nếu phép kết hợp tương thích. Với average, cần gộp **sum + count**, không nên lấy trung bình đơn giản từ hai average của partition kích thước khác nhau.

Với approximate, phải hỏi sketch có tính **mergeable** hay không, state có cùng phiên bản thuật toán, precision và hàm băm hay không. Chẳng hạn HLL thường merge được khi cùng cấu hình; reservoir sampling cần cơ chế gộp mẫu có trọng số phù hợp. Tái phân vùng và replay phải khôi phục state nhất quán để tránh làm thay đổi tập sự kiện đã tính.

## 8. Tính chính xác không đồng nghĩa với giao nhận exactly-once

Ba khái niệm cần giữ tách biệt:

| Khái niệm | Cam kết liên quan | Phản ví dụ |
| --- | --- | --- |
| Exact computation | Phép toán khớp định nghĩa trên dữ liệu đầu vào | BigDecimal cộng đúng nhưng cùng sự kiện bị tính hai lần |
| Exactly-once processing/effect | Mỗi sự kiện có hiệu lực đúng một lần theo phạm vi bảo đảm đã định | Checkpoint thành công nhưng sink ngoài hệ thống ghi trùng khi retry |
| Complete & final output | Đã xét đủ dữ liệu thuộc phạm vi và xử lý cập nhật muộn | Ghi đúng một lần nhưng thiếu sự kiện do nguồn chưa gửi |

Để tránh lỗi khi retry, pipeline có thể cần:

1. **Dedup bằng khóa sự kiện ổn định**, có chính sách xử lý cùng khóa khác nội dung.
2. **Checkpoint/offset và state nhất quán** trước khi xác nhận công việc hoàn tất.
3. **Sink idempotent hoặc giao dịch** để khởi động lại không nhân đôi hiệu quả ghi.
4. **Replay/backfill** với cùng semantics khi khôi phục hoặc sửa dữ liệu.

Sketch approximate thường không tự bảo vệ khỏi replay. Cộng một bản ghi lặp vào histogram/CMS có thể làm sai ước lượng; với HLL distinct, lặp lại cùng định danh thường không làm tăng distinct nhưng cũng không giải quyết vấn đề **sai định danh, xóa, sửa hoặc trễ**.

## 9. Thiết kế kiểm chứng cho exact và approximate

Một con số “trông hợp lý” chưa đủ. Chọn bộ kiểm chứng phù hợp với hợp đồng.

| Tầng kiểm chứng | Exact | Approximate |
| --- | --- | --- |
| Đơn vị | Đúng từng phép chuẩn hóa, lọc, join, tổng; kiểm tra biên | Thuật toán khởi tạo, thêm phần tử, merge, ước lượng trên tập nhỏ |
| Tích hợp | So kết quả với expected output cố định | So cùng dữ liệu với reference exact offline |
| Dữ liệu lỗi | Null, trùng, sai đơn vị, khóa xung đột, hoàn tiền | Thêm thử cardinality thấp, dữ liệu lệch, nhiều khóa trùng |
| Thời gian | Event đến muộn, sửa/cancel, chốt cửa sổ | Kiểm tra ảnh hưởng late data, cửa sổ ít phần tử |
| Phục hồi | Retry, crash, backfill không đếm lặp/thiếu | Snapshot/restore không làm lệch sketch so với quy tắc |
| Phân tán | So một worker và nhiều worker cùng data | Đo sai lệch do merge, rebalance, shard không đều |
| Chấp nhận | Bằng giá trị tham chiếu sau chuẩn hóa/rounding quy định | Tỷ lệ đạt ngưỡng sai số trên nhiều cửa sổ và seed |
| Vận hành | Data lag, records rejected, mismatch khi đối soát | Sai số đo định kỳ, confidence nếu có, freshness, trạng thái fallback |

### Một ví dụ đo sai số đúng cách

Giả sử có N cửa sổ dữ liệu kiểm thử với kết quả exact tham chiếu \(x_i\) và kết quả approximate \(a_i\). Khi \(x_i > 0\), sai số tương đối của từng cửa sổ là:

\[
e_i = \frac{|a_i - x_i|}{x_i}
\]

Nếu \(x_i = 0\), không được chia cho 0; hãy dùng sai số tuyệt đối hoặc ngưỡng riêng. Không nên chỉ báo cáo **sai số trung bình**: các sai lệch âm và dương có thể che khuất cửa sổ rất kém. Hãy theo dõi sai số tuyệt đối lớn nhất, phân vị sai số, tỷ lệ cửa sổ đạt SLA và phân tích theo nhóm khối lượng.

Với phân vị, nếu hợp đồng nói **rank error**, cần đo vị trí thứ hạng tương ứng với giá trị ước lượng trên dữ liệu exact đã sắp xếp. Nếu hợp đồng nói **value error**, đo chênh lệch đơn vị thời gian. Nếu metric hỗ trợ cảnh báo ngưỡng, cần thêm false positive/false negative gần ngưỡng kích hoạt.

**Tần suất đối chiếu:** Có thể chạy exact trên một số batch/cửa sổ được chọn định kỳ hoặc trên dữ liệu kiểm định độc lập, lưu lại phiên bản dữ liệu và thuật toán. Khi phát hiện drift, phát cảnh báo, tăng độ chính xác hoặc chuyển sang kết quả exact tùy mức ảnh hưởng.

### Các trường hợp biên cần có

- Tập rỗng, một bản ghi, tất cả cùng một khóa, tất cả khóa khác nhau.
- Số tiền rất lớn, thập phân nhiều chữ số, số âm/hoàn tiền theo hợp đồng.
- Định danh khác chữ hoa/thường hoặc thừa khoảng trắng; trường null.
- Phân phối lệch mạnh, heavy hitter, event hiếm, độ trễ có đuôi rất dài.
- Dữ liệu vượt giới hạn int, có nhiều partition kích thước khác nhau.
- Sự kiện đến sai thứ tự, quá muộn, bị lặp, hoặc điều chỉnh sau khi công bố.
- Crash giữa ghi output và lưu offset, retry liên tiếp, sink chậm và backpressure.
- Thay phiên bản schema/thuật toán hoặc precision của sketch giữa đợt chạy.

## 10. Hiệu năng, chi phí và rủi ro quyết định

Lập bảng so sánh tối thiểu trên **cùng dữ liệu và cùng yêu cầu nghiệp vụ**:

| Tiêu chí | Gợi ý đo |
| --- | --- |
| Latency | p50/p95 thời gian xử lý hoặc thời gian công bố metric |
| Throughput | Sự kiện/giây trong tải đều và tải đột biến |
| Memory/state | Dung lượng theo số khóa, cửa sổ, partition |
| I/O và mạng | Dung lượng shuffle/merge, đọc nguồn và ghi sink |
| Accuracy | Sai số thuật toán trên dữ liệu exact tham chiếu |
| Completeness | Số sự kiện mất, đến muộn, lỗi, chưa xử lý |
| Recovery | Thời gian khôi phục và mức sai khác sau replay |
| Complexity | Chi phí vận hành, dễ kiểm toán, thay đổi thuật toán |

Một phương pháp xấp xỉ tiết kiệm RAM nhưng đòi đối soát phức tạp có thể **tổng chi phí cao hơn** exact với một metric đơn giản. Ví dụ sum và count cập nhật được theo khóa bằng lượng state nhỏ; nên giữ exact trong đa số trường hợp. Với distinct trên hàng chục triệu khách hàng, HLL có thể giảm state đáng kể và cho tốc độ phản hồi phù hợp dashboard.

Đánh giá chi phí phải bao gồm nhu cầu **phục hồi state**, lưu kết quả tạm, hiệu chỉnh dữ liệu muộn và chi phí người sử dụng khi con số thay đổi sau khi đã xem.

## 11. Bài thực hành theo lộ trình

**Tình huống:** Một hệ thống nhận sự kiện giao dịch và sự kiện truy cập sản phẩm; đội vận hành muốn số liệu gần thời gian thực, còn kế toán cần số liệu chốt chính xác.

### Bài 1 — Ký hợp đồng dữ liệu

Soạn hai hợp đồng độc lập:

- **Doanh thu đã thanh toán theo sản phẩm trong ngày:** exact; BigDecimal; xác định đơn vị tiền, timezone/cutoff, sự kiện hoàn tiền, khóa giao dịch, quy tắc trùng và đối soát.
- **Số tài khoản duy nhất xem sản phẩm trong một giờ:** approximate để hiển thị; định nghĩa chuẩn hóa customerId, HLL hoặc phương pháp được chọn, ngưỡng sai số và thời điểm chốt.

**Đạt khi:** Người khác có thể tính lại kết quả expected và kiểm tra xem nguồn nào/sự kiện nào thuộc metric mà không phải đoán.

### Bài 2 — Thực hiện exact bằng Collections và Stream API

Dùng ít nhất 20 giao dịch gồm bản ghi trùng, khóa sai, hai sản phẩm, bản ghi điều chỉnh; viết pipeline chuẩn hóa, lọc/loại lỗi, dedup, join danh mục sản phẩm, groupingBy và reducing. Lưu riêng lỗi có lý do, không âm thầm bỏ dữ liệu. Đối soát tổng doanh thu theo sản phẩm bằng tổng doanh thu hợp lệ sau dedup.

**Đạt khi:** Chạy lại trên cùng snapshot cho kết quả như nhau và nêu được chính sách khi hai payload có cùng eventId nhưng khác số tiền.

### Bài 3 — Đo một kỹ thuật approximate

Tạo nhiều cửa sổ với cardinality khác nhau, nhiều sự kiện lặp, phân phối lưu lượng lệch. Tính distinct exact bằng Set cho bộ chuẩn; tính approximate bằng HLL (hoặc thử p95 với reservoir sampling). Ghi sai số từng cửa sổ, RAM, throughput và số lần vượt ngưỡng.

**Đạt khi:** Báo cáo giải thích được sai số tương đối/tuyệt đối, khoảng áp dụng và trường hợp xấp xỉ chưa phù hợp. Không ghi “sai số nhỏ” mà thiếu số liệu.

### Bài 4 — Thử streaming và phục hồi

Cho sự kiện 10:04 đến sau 10:06, cố tình gửi trùng, dừng worker trước khi ghi offset, tăng tải đầu vào để sink chậm. Thử kết quả provisional, update/final, checkpoint và idempotent sink; theo dõi độ trễ cùng state. So sánh output final với batch chuẩn đã áp dụng cùng chính sách cutoff/late data.

**Đạt khi:** Có thể giải thích rõ vì sao kết quả thay đổi, sự kiện nào bị giữ/loại/chuyển nhánh và cơ chế nào ngăn double count sau replay.

### Bài 5 — Viết quyết định thiết kế

Nêu hai phương án exact và approximate, dữ liệu benchmark, SLA về sai số/độ trễ, và điều kiện chuyển từ approximate sang exact. Nếu metric là doanh thu dùng để thanh toán, ghi lý do giữ exact. Nếu metric là distinct dùng cho dashboard, trình bày cách đối chiếu và thông báo tính tạm thời cho người xem.

## 12. Checklist trước khi đưa metric vào vận hành

- [ ] Người dùng metric và **quyết định được hỗ trợ** đã được xác định.
- [ ] Phạm vi sự kiện, khóa, lọc, join, timezone, cửa sổ và đơn vị đã có hợp đồng.
- [ ] Exact/approximate được chọn dựa trên **chi phí sai số** và giới hạn tài nguyên.
- [ ] Nếu approximate: có thuật toán, cấu hình, cách đo sai số, bộ chuẩn và ngưỡng nghiệm thu.
- [ ] Sai số thuật toán được phân biệt với **dữ liệu thiếu, trễ, lỗi hoặc lặp**.
- [ ] Có trạng thái provisional/final và chính sách sửa kết quả khi late event.
- [ ] Retry/replay, dedup, snapshot và cơ chế ghi sink được thiết kế nhất quán.
- [ ] Đã thử phân tán, khôi phục, ngưỡng tải và tình huống dữ liệu lệch.
- [ ] Dashboard/API cho biết giá trị đang tạm thời hay đã chốt, thời điểm cập nhật, và khi cần có thông tin về độ chính xác.
- [ ] Có giám sát SLO, quy trình đối soát và phương án xử lý khi vượt sai số.

**Tiêu chí cốt lõi của bài học:** Không hỏi đơn giản “thuật toán nào chính xác hơn”, mà phải xác định **độ đúng cần thiết để ra quyết định**, **độ đầy đủ và thời gian của dữ liệu**, **chi phí duy trì kết quả**, và **cách chứng minh hệ thống đáp ứng cam kết**. Một thiết kế DATA_PROCESSING tốt có thể dùng exact cho doanh thu, approximate cho lượt truy cập distinct và xuất bản cả hai với hợp đồng khác nhau nhưng đều rõ ràng, kiểm chứng được.
