# Xử lý dữ liệu (data processing) là gì và tạo ra giá trị nào?

> **Chương:** Định hướng  
> **Module:** DATA_PROCESSING  
> **Chủ đề:** Từ dữ liệu thô đến kết quả đáng tin cậy để hỗ trợ quyết định và vận hành.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích data processing là gì, đầu vào và đầu ra của một quy trình xử lý dữ liệu.
2. Nhận diện các bước chuẩn hóa, lọc, biến đổi, loại trùng, join, gom nhóm và tổng hợp.
3. Mô tả giá trị nghiệp vụ mà một pipeline đúng và đáng tin cậy tạo ra.
4. Phân biệt xử lý batch, streaming và xử lý phân tán ở mức định hướng.
5. Nhận biết vì sao trạng thái, cửa sổ thời gian, điều tiết tải, xử lý lỗi và kiểm chứng kết quả là những vấn đề quan trọng.

## 1. Data processing là gì?

**Xử lý dữ liệu (data processing)** là quá trình nhận dữ liệu đầu vào, áp dụng các quy tắc và phép tính xác định để tạo ra dữ liệu đầu ra phù hợp với mục đích sử dụng. Đầu vào có thể đến từ cơ sở dữ liệu, tệp CSV, API, nhật ký ứng dụng, sự kiện giao dịch hoặc cảm biến. Đầu ra có thể là dữ liệu đã làm sạch, bảng tổng hợp, chỉ số theo thời gian, thông báo cảnh báo hoặc một bộ dữ liệu để hệ thống khác sử dụng.

Ví dụ, hệ thống bán hàng ghi lại hàng nghìn dòng giao dịch mỗi ngày. Các dòng này có thể chứa mã hàng viết khác kiểu, đơn hàng được gửi lại nhiều lần, số lượng sai hoặc sản phẩm không có trong danh mục. Muốn biết **doanh thu thực tế theo mặt hàng**, ta phải áp dụng quy tắc xử lý trước khi cộng các con số.

Một quy trình có thể hình dung như sau:

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu thô"] --> B["Chuẩn hóa và kiểm tra"]
    B --> C["Lọc và loại trùng"]
    C --> D["Biến đổi và join"]
    D --> E["Gom nhóm, tổng hợp"]
    E --> F["Dữ liệu đáng tin cậy"]
    F --> G["Báo cáo, cảnh báo, quyết định"]
    B -->|Bản ghi lỗi| H["Ghi nhận / cách ly để xử lý"]
~~~

Không phải pipeline nào cũng cần đủ các bước, và thứ tự có thể thay đổi theo quy tắc nghiệp vụ. Điều cốt lõi là **đầu ra phải có ý nghĩa rõ ràng, tái lập được và kiểm chứng được**.

### Từ dữ liệu đến giá trị

| Tầng | Ví dụ trong hệ thống bán hàng | Câu hỏi được giải quyết |
| --- | --- | --- |
| Dữ liệu thô | Sự kiện “bán 2 bút”, mã sản phẩm nhập không thống nhất | Điều gì đã được ghi nhận? |
| Dữ liệu đã xử lý | Giao dịch hợp lệ, chuẩn mã hàng, không tính trùng | Bản ghi nào được phép tính? |
| Thông tin | Số lượng và doanh thu của từng mặt hàng | Đã bán bao nhiêu, thu bao nhiêu? |
| Nhận định | Mặt hàng bán nhanh hoặc sụt doanh thu | Điều gì đang diễn ra? |
| Hành động | Điều chỉnh tồn kho, ưu tiên nhập hàng, kiểm tra bất thường | Nên làm gì tiếp theo? |

Data processing trực tiếp tạo ra **dữ liệu đầu ra và thông tin có thể sử dụng**; giá trị kinh doanh xuất hiện khi những kết quả đó giúp một hệ thống hoặc con người ra quyết định và hành động tốt hơn.

## 2. Xử lý dữ liệu tạo ra những giá trị nào?

| Giá trị | Cách pipeline đóng góp | Ví dụ |
| --- | --- | --- |
| **Độ tin cậy** | Kiểm tra hợp lệ, thống nhất định dạng, loại trùng, đối soát | Không cộng doanh thu của sự kiện gửi lại |
| **Khả năng nhìn thấy tình hình** | Gom nhóm và tổng hợp theo mặt hàng, ngày, khu vực | Có báo cáo doanh thu theo sản phẩm |
| **Tốc độ phản ứng** | Cập nhật chỉ số theo kỳ hoặc ngay khi có sự kiện | Phát hiện đơn hàng bất thường sớm |
| **Tự động hóa** | Áp dụng cùng quy tắc cho nhiều bản ghi | Không phải tổng hợp bảng tính thủ công |
| **Khả năng mở rộng** | Chia dữ liệu và công việc khi tải tăng | Xử lý lượng giao dịch lớn hơn |
| **Kiểm soát và truy vết** | Ghi lý do loại bản ghi, theo dõi đầu vào/đầu ra, tái chạy | Giải thích vì sao hai báo cáo khác nhau |

Các lợi ích này **không tự xuất hiện chỉ vì có mã xử lý**. Một phép cộng chạy rất nhanh nhưng tính cả dữ liệu trùng vẫn tạo ra kết quả sai. Giá trị phụ thuộc vào quy tắc nghiệp vụ, chất lượng dữ liệu, cách vận hành và khả năng kiểm chứng.

## 3. Một pipeline thường làm những công việc gì?

| Bước | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Chuẩn hóa (normalize)** | Đưa cùng loại dữ liệu về biểu diễn thống nhất | “ pen ” và “PEN” cùng trở thành “PEN” |
| **Kiểm tra và lọc (validate/filter)** | Xác định bản ghi hợp lệ và bản ghi không dùng để tính toán | Số lượng phải lớn hơn 0 |
| **Loại trùng (deduplicate)** | Tránh tính lại cùng một sự kiện khi dữ liệu được gửi lại | Một mã sự kiện chỉ được tính một lần |
| **Biến đổi (transform)** | Tạo trường mới hoặc đổi cấu trúc dữ liệu | Thành tiền = số lượng × đơn giá |
| **Join / bổ sung dữ liệu** | Ghép dữ liệu từ các nguồn theo khóa và quy tắc | Ghép mã sản phẩm với bảng giá |
| **Gom nhóm (group)** | Tập hợp các bản ghi có chung khóa | Nhóm giao dịch theo mã hàng |
| **Tổng hợp (aggregate)** | Tính tổng, đếm, min/max, trung bình hoặc chỉ số khác | Tổng số lượng, tổng doanh thu mỗi mã hàng |
| **Xuất kết quả** | Ghi kết quả đến nơi cần dùng | Bảng báo cáo, dashboard, hệ thống cảnh báo |

Điều quan trọng là định nghĩa rõ **bản ghi hợp lệ**, **khóa nhận diện sự kiện**, **cách join khi thiếu dữ liệu** và **công thức tổng hợp**. Không nên âm thầm xóa dữ liệu lỗi trong hệ thống thực tế: cần lưu số lượng bản ghi bị loại, nguyên nhân và cách xử lý tiếp theo.

## 4. Tình huống minh họa: doanh thu cửa hàng

Giả sử cửa hàng nhận được năm sự kiện bán hàng. Mỗi sự kiện có mã duy nhất, mã hàng và số lượng:

| Mã sự kiện | Mã hàng đầu vào | Số lượng | Xử lý |
| --- | --- | ---: | --- |
| E-001 | “ pen ” | 2 | Chuẩn hóa thành PEN, chấp nhận |
| E-002 | “book” | 1 | Chuẩn hóa thành BOOK, chấp nhận |
| E-003 | “PEN” | 0 | Không hợp lệ: số lượng bằng 0 |
| E-004 | “UNKNOWN” | 3 | Không có sản phẩm tương ứng trong danh mục |
| E-001 | “ pen ” | 2 | Sự kiện E-001 được gửi lại, không tính lần hai |

Danh mục giá dùng cho ví dụ:

| Mã hàng | Đơn giá |
| --- | ---: |
| PEN | 5.000 VND |
| BOOK | 20.000 VND |

Sau khi chuẩn hóa, kiểm tra, loại trùng và join với bảng giá, kết quả tổng hợp là:

| Mã hàng | Số lượng hợp lệ | Doanh thu |
| --- | ---: | ---: |
| BOOK | 1 | 20.000 VND |
| PEN | 2 | 10.000 VND |
| **Tổng cộng** | **3** | **30.000 VND** |

Với năm bản ghi đầu vào, pipeline chỉ tính hai sự kiện hợp lệ, duy nhất. Nếu cộng mọi bản ghi mà không kiểm tra, chỉ số sẽ không phản ánh đúng hoạt động bán hàng.

**Giả định của ví dụ:** mã sự kiện định danh duy nhất một giao dịch; danh mục và đơn giá phù hợp với thời điểm giao dịch. Trong hệ thống thật, giá có thể thay đổi theo thời gian: thường cần lưu giá tại thời điểm bán hoặc join với phiên bản giá có hiệu lực vào lúc sự kiện xảy ra. Không nên lấy giá hiện tại để tính lại doanh thu lịch sử.

## 5. Hiện thực pipeline cơ bản bằng Java Collections và Stream API

Module **DATA_PROCESSING** sử dụng Java Collections và Stream API để thực hành chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp; từ đó mở rộng sang batch, streaming và xử lý phân tán. Ví dụ sau là một **batch trong bộ nhớ**, chạy trên **Java 17 trở lên**.

Lưu thành tệp **DataProcessingIntro.java**:

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class DataProcessingIntro {
    record RawEvent(String eventId, String productCode, int quantity) {}
    record Event(String eventId, String productCode, int quantity) {}
    record Sale(String productCode, long quantity, BigDecimal revenue) {}
    record Summary(long quantity, BigDecimal revenue) {}

    public static void main(String[] args) {
        // Danh mục đơn giá dùng để bổ sung thông tin cho giao dịch (join).
        Map<String, BigDecimal> priceBySku = Map.of(
            "PEN", new BigDecimal("5000"),
            "BOOK", new BigDecimal("20000")
        );

        List<RawEvent> source = List.of(
            new RawEvent("E-001", " pen ", 2),
            new RawEvent("E-002", "book", 1),
            new RawEvent("E-003", "PEN", 0),
            new RawEvent("E-004", "UNKNOWN", 3),
            new RawEvent("E-001", " pen ", 2)
        );

        // Chuẩn hóa rồi lọc các bản ghi không đủ điều kiện tính toán.
        List<Event> valid = source.stream()
            .map(raw -> new Event(
                raw.eventId().trim().toUpperCase(Locale.ROOT),
                raw.productCode().trim().toUpperCase(Locale.ROOT),
                raw.quantity()
            ))
            .filter(event -> !event.eventId().isBlank()
                && event.quantity() > 0
                && priceBySku.containsKey(event.productCode()))
            .toList();

        // Cùng một eventId chỉ được tính một lần.
        Map<String, Event> uniqueByEventId = valid.stream()
            .collect(Collectors.toMap(
                Event::eventId,
                Function.identity(),
                (first, replay) -> first,
                LinkedHashMap::new
            ));

        // Join với đơn giá, tính thành tiền, gom nhóm và tổng hợp theo mã hàng.
        Map<String, Summary> summaryBySku = uniqueByEventId.values().stream()
            .map(event -> new Sale(
                event.productCode(),
                event.quantity(),
                priceBySku.get(event.productCode())
                    .multiply(BigDecimal.valueOf(event.quantity()))
            ))
            .collect(Collectors.toMap(
                Sale::productCode,
                sale -> new Summary(sale.quantity(), sale.revenue()),
                (a, b) -> new Summary(
                    a.quantity() + b.quantity(),
                    a.revenue().add(b.revenue())
                ),
                TreeMap::new
            ));

        summaryBySku.forEach((sku, summary) ->
            System.out.printf("%s | %d | %s VND%n",
                sku, summary.quantity(), summary.revenue().toPlainString())
        );

        BigDecimal grandTotal = summaryBySku.values().stream()
            .map(Summary::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println("TONG | " + grandTotal.toPlainString() + " VND");

        // Đối chiếu một kết quả đã biết cho bộ dữ liệu minh họa.
        if (grandTotal.compareTo(new BigDecimal("30000")) != 0) {
            throw new IllegalStateException("Doanh thu tong khong khop!");
        }
    }
}
~~~

Chạy chương trình:

~~~bash
javac DataProcessingIntro.java
java DataProcessingIntro
~~~

Kết quả mong đợi:

~~~text
BOOK | 1 | 20000 VND
PEN | 2 | 10000 VND
TONG | 30000 VND
~~~

### Đọc hiểu ví dụ

- **List** chứa các sự kiện đầu vào; **Map** chứa bảng giá, hỗ trợ tra đơn giá bằng mã hàng.
- **stream().map(...)** chuẩn hóa chuỗi và tính thành tiền; **filter(...)** chỉ giữ bản ghi đáp ứng điều kiện.
- **Collectors.toMap(...)** với khóa là mã sự kiện loại bản ghi gửi lại; lần xuất hiện đầu được giữ trong ví dụ.
- **TreeMap** sắp xếp kết quả theo mã hàng; hàm gộp của **toMap** cộng số lượng và số tiền khi nhiều giao dịch có cùng mã hàng.
- **BigDecimal** phù hợp hơn kiểu số thực nhị phân cho tiền tệ trong ví dụ này; trong ứng dụng thật còn cần quy định đơn vị tiền, làm tròn và chính sách tính thuế.

Đoạn mã là mô hình đơn giản để nhìn rõ các phép xử lý. Trong hệ thống thực, nếu hai bản ghi có **cùng eventId nhưng nội dung khác nhau**, không thể mặc nhiên lấy bản ghi đầu: cần phát hiện xung đột và áp dụng quy tắc xử lý. Điều kiện **trim()** cũng giả định các trường chuỗi không null; đầu vào không tin cậy cần kiểm tra null trước. Bản ghi bị loại phải được ghi nhận để đối soát, không chỉ biến mất sau **filter**.

**Lưu ý về thuật ngữ:** **Java Stream API** là cách biểu diễn chuỗi thao tác trên dữ liệu trong Java. Việc dùng **stream()** trên một **List** không tự biến chương trình thành hệ thống xử lý sự kiện liên tục (stream processing), cũng không tự tạo phân tán, lưu trạng thái bền vững hay chịu lỗi.

## 6. Batch, streaming và xử lý phân tán khác nhau thế nào?

| Khía cạnh | Batch processing | Stream processing | Distributed processing |
| --- | --- | --- | --- |
| Cách nhận dữ liệu | Theo tập, lô hoặc lịch chạy | Sự kiện đến liên tục | Dữ liệu/công việc được chia trên nhiều tiến trình hoặc máy |
| Khi có kết quả | Sau khi xử lý lô hoặc từng phần của lô | Thường cập nhật theo sự kiện hoặc cửa sổ thời gian | Tùy cách tổ chức batch hoặc stream |
| Ví dụ | Báo cáo doanh thu cuối ngày | Phát hiện giao dịch đáng ngờ gần thời gian thực | Tổng hợp dữ liệu lớn trên nhiều nút |
| Vấn đề nổi bật | Dữ liệu đến muộn, tái chạy, đối soát theo kỳ | Trạng thái, sự kiện trễ, thứ tự, backpressure | Chia dữ liệu, truyền qua mạng, đồng bộ và khôi phục |

**Batch** và **streaming** chủ yếu mô tả cách dữ liệu được xử lý theo thời gian. **Distributed** mô tả cách chia tài nguyên tính toán. Vì vậy một hệ thống có thể vừa **batch vừa phân tán**, hoặc vừa **streaming vừa phân tán**.

Chọn cách xử lý theo yêu cầu thực tế:

- Báo cáo được phép chậm vài giờ, dữ liệu gọn, dễ tái chạy: có thể bắt đầu bằng batch.
- Cảnh báo cần xuất hiện trong vài giây sau sự kiện: cân nhắc streaming, cùng chi phí kiểm soát trạng thái và lỗi.
- Một máy không đáp ứng được dữ liệu hoặc tốc độ xử lý: cân nhắc phân tán, sau khi đo được nút thắt thực tế.

Không có mô hình nào mặc nhiên tốt hơn; cần cân bằng **độ trễ, tính chính xác, chi phí, mức độ phức tạp và khả năng vận hành**.

## 7. Những câu hỏi kỹ thuật xuất hiện khi hệ thống lớn lên

### Trạng thái (state) và khóa xử lý

Ví dụ **“đã thấy eventId E-001 chưa?”** đòi hỏi nhớ tập mã sự kiện đã xử lý. Tổng doanh thu tích lũy theo mã hàng cũng là một dạng trạng thái. Với dữ liệu liên tục, trạng thái có thể tăng mãi nếu không có cách lưu, dọn dẹp, khôi phục và quy định thời gian giữ phù hợp. Khi phân tán, các sự kiện cùng khóa thường cần được đưa đến đúng nơi quản lý trạng thái của khóa đó.

### Cửa sổ thời gian (window) và sự kiện đến muộn

Yêu cầu **“tính số đơn hàng trong mỗi 5 phút”** phải xác định 5 phút theo **thời điểm sự kiện xảy ra (event time)** hay **thời điểm hệ thống nhận/xử lý (processing time)**. Sự kiện gửi lúc 10:04 nhưng đến lúc 10:07 có thể làm thay đổi kết quả cửa sổ 10:00–10:05 nếu tính theo event time. Hệ thống streaming thường cần một chính sách về **mức độ chờ sự kiện trễ, watermark và cập nhật hoặc chốt kết quả**.

### Điều tiết tải (backpressure)

Nếu nguồn tạo 10.000 sự kiện/giây nhưng công đoạn phía sau chỉ xử lý 6.000, hàng đợi sẽ tăng. Cần cơ chế điều tiết tốc độ, bộ đệm có giới hạn, mở rộng năng lực hoặc chiến lược xử lý quá tải. Nếu không, có thể tăng độ trễ, cạn bộ nhớ hoặc mất dữ liệu.

### Lỗi, retry và tính lặp an toàn

Lỗi có thể do dữ liệu không hợp lệ, nguồn khác không truy cập được hoặc tiến trình dừng giữa chừng. **Retry** giúp vượt lỗi tạm thời, nhưng cũng có thể làm cùng sự kiện bị tính hai lần. Cần khóa nhận diện, thao tác **idempotent** (lặp lại không làm thay đổi kết quả ngoài dự kiến), checkpoint hay cơ chế khôi phục phù hợp. Các cam kết như **at-least-once** hoặc **exactly-once** chỉ có ý nghĩa khi xét cả đường đi đến nơi ghi kết quả, không chỉ riêng một phép biến đổi. Bản ghi không thể xử lý nên có đường cách ly và thông tin lý do để truy vết.

### Kiểm chứng kết quả

Một pipeline “chạy thành công” chưa chắc tính đúng. Cần kiểm tra cả:

1. **Hợp đồng dữ liệu:** trường bắt buộc, kiểu dữ liệu, khóa duy nhất, giá trị cho phép.
2. **Số lượng và đối soát:** bao nhiêu bản ghi đầu vào, hợp lệ, trùng, lỗi và đầu ra; các con số có khớp quy tắc không.
3. **Tính đúng của phép tính:** thử với bộ dữ liệu nhỏ có kết quả đã biết, dữ liệu biên và giá trị tiền.
4. **Tái xử lý:** chạy lại lô hoặc phát lại sự kiện có làm tăng doanh thu sai không.
5. **Độ mới và giám sát:** dữ liệu cập nhật đến thời điểm nào, có công đoạn nào trễ hoặc thất bại không.

Với ví dụ ở trên, phép đối soát đơn giản là **5 bản ghi đầu vào = 2 sự kiện hợp lệ duy nhất + 1 bản ghi số lượng sai + 1 bản ghi không có danh mục + 1 bản ghi trùng**. Kết quả cần bằng **3 sản phẩm** và **30.000 VND**. Trong hệ thống thực, hãy lưu các chỉ số và lý do này thay vì chỉ kiểm tra tổng doanh thu.

## 8. Bài tự kiểm tra

**Tình huống 1.** Cửa hàng nhận thêm sự kiện mới **E-005, BOOK, 1**. Giả sử danh mục giá không đổi, doanh thu BOOK và tổng doanh thu sau xử lý là bao nhiêu?

**Tình huống 2.** Một sự kiện E-001 được gửi lại sau khi chương trình khởi động lại. Vì sao việc loại trùng trong **Map** chỉ sống trong bộ nhớ chưa đủ để đảm bảo không tính hai lần giữa các lần chạy?

**Tình huống 3.** Báo cáo bán hàng được cập nhật mỗi đêm; một hệ thống khác phải phát hiện bất thường trong vài giây. Hệ thống nào phù hợp để bắt đầu với batch và hệ thống nào cần cân nhắc streaming? Vì sao?

**Đáp án gợi ý:**

1. BOOK có 2 sản phẩm và **40.000 VND**; tổng doanh thu là **50.000 VND**.
2. Khi khởi động lại, trạng thái trong bộ nhớ mất đi; cần lưu trạng thái hoặc thiết kế thao tác ghi đầu ra lặp an toàn và cơ chế khôi phục tương ứng.
3. Báo cáo cuối ngày có thể dùng batch; yêu cầu cảnh báo trong vài giây phù hợp hơn với streaming, nếu thiết kế đủ khả năng xử lý lỗi, trạng thái và độ trễ.

## Ghi nhớ

Xử lý dữ liệu là **chuỗi biến đổi có quy tắc từ đầu vào thành đầu ra có thể kiểm chứng**. Trong DATA_PROCESSING, bạn sẽ đi từ các phép xử lý bằng **Java Collections và Stream API** tới các bài toán phức tạp hơn của **batch, streaming và xử lý phân tán**. Hãy luôn bắt đầu bằng câu hỏi **“kết quả này có ý nghĩa gì, được tính theo quy tắc nào và chứng minh tính đúng bằng cách nào?”**; đó là nền tảng để dữ liệu thực sự hỗ trợ quyết định và tạo giá trị.
