# Phân tích dữ liệu văn bản bằng Scanner và xuất báo cáo bằng Formatter

## 1. Bối cảnh bài thực hành tổng hợp

Một dịch vụ bán hàng nhận tệp văn bản chứa các giao dịch từ nhiều khu vực. Người vận hành cần đọc từng dòng, kiểm tra dữ liệu, tính tổng số lượng và doanh thu theo kênh/khu vực, sau đó xuất báo cáo dễ đọc ra một tệp UTF-8.

Bài thực hành kết hợp các kiến thức cốt lõi được đưa vào từ Java 5 và vẫn hữu ích trên Java hiện đại:

- `Scanner` để đọc văn bản, tách token và kiểm soát đầu vào.
- `Formatter` để xuất số liệu, canh cột, đặt locale và xuống dòng thống nhất.
- Generics, enhanced `for`, enum và `EnumMap` để tổ chức dữ liệu theo kiểu an toàn.
- `BigDecimal` để tính tiền chính xác; `TreeMap` để giữ thứ tự báo cáo ổn định.
- Các API hiện đại bổ sung như `Path`, `Files`, `StandardCharsets`, `LocalDate` và try-with-resources để quản lý tệp an toàn.

Mục tiêu không phải xây dựng CSV parser tổng quát, mà là tạo một **quy trình xử lý dữ liệu văn bản có hợp đồng rõ ràng**, có thể biên dịch/chạy trên JDK hiện đại và có khả năng kiểm tra lỗi.

Kết thúc bài, bạn sẽ có chương trình `SalesTextReport` nhận hai tham số: tệp đầu vào và đường dẫn báo cáo đầu ra. Chương trình không sinh báo cáo nếu phát hiện bản ghi không hợp lệ.

## 2. Đầu ra mong đợi và tiêu chí hoàn thành

Bài thực hành yêu cầu:

1. Đọc tệp UTF-8 theo từng dòng, bỏ qua dòng trống và dòng chú thích bắt đầu bằng `#`.
2. Tách đúng năm trường trên mỗi dòng bằng `Scanner`, giữ nguyên dấu tiếng Việt.
3. Kiểm tra ngày ISO 8601, tên khu vực, kênh enum, số lượng dương và đơn giá có tối đa hai chữ số thập phân.
4. Tổng hợp số bản ghi, tổng số lượng và doanh thu bằng kiểu số không gây sai số nhị phân cho tiền.
5. Xuất báo cáo văn bản UTF-8 bằng `Formatter`, gồm tổng toàn bộ, theo kênh và theo khu vực.
6. Đọc và ghi trong khối tự đóng tài nguyên.
7. Báo dòng lỗi cụ thể và tránh tạo báo cáo chứa dữ liệu tổng hợp chưa đầy đủ.
8. Giải thích giới hạn của `Scanner`/`Formatter` và cách mở rộng cho production.

Dữ liệu đầu vào và kết quả trong bài đều là ví dụ giả lập; không phụ thuộc database, network, thông tin cá nhân hoặc dịch vụ bên ngoài.

## 3. Quy ước tệp giao dịch

Mỗi dòng dữ liệu có năm trường phân cách bằng dấu chấm phẩy (`;`):

```text
date;region;channel;quantity;unitPrice
```

Quy tắc:

| Trường | Ví dụ | Quy tắc |
| --- | --- | --- |
| `date` | `2026-12-01` | Ngày ISO `yyyy-MM-dd`, phải là ngày hợp lệ |
| `region` | `Hà Nội` | Tên khu vực không rỗng, tối đa 40 ký tự |
| `channel` | `ONLINE` | Một trong `ONLINE`, `STORE`, `PARTNER` |
| `quantity` | `3` | Số nguyên dương, không dùng dấu phân nhóm |
| `unitPrice` | `125.25` | Số không âm, dùng dấu chấm thập phân, tối đa hai số lẻ |

Giá trong ví dụ được tính bằng **USD**. Không được cộng các giao dịch khác đơn vị tiền tệ nếu không có bước quy đổi rõ ràng. Dấu chấm ở `unitPrice` là **quy ước định dạng đầu vào**, không phụ thuộc locale của máy chạy.

Các trường được phép có khoảng trắng ở đầu/cuối; chương trình loại bỏ bằng `strip()`. Định dạng mẫu **không hỗ trợ dấu `;` nằm trong giá trị, dấu nháy bao trường, trường trải nhiều dòng hoặc escape**. Khi cần xử lý CSV/TSV đầy đủ, hãy dùng parser chuyên dụng đúng chuẩn giao thức thay vì mở rộng regex một cách tùy tiện.

## 4. Tệp mẫu input.txt

Tạo tệp UTF-8 tên `input.txt`:

```text
# date;region;channel;quantity;unitPrice
2026-12-01;Hà Nội;ONLINE;2;1500.50
2026-12-01;Đà Nẵng;STORE;1;250.00
2026-12-02;Hà Nội;PARTNER;3;125.25
2026-12-02;TP.HCM;ONLINE;4;99.90
2026-12-03;Đà Nẵng;ONLINE;2;375.00
```

Dòng bắt đầu bằng `#` là chú thích, không phải header CSV được parser xử lý tự động. Ứng dụng bỏ qua nó. Nếu một dòng header thật không bắt đầu bằng `#`, chương trình sẽ báo lỗi thay vì tự đoán loại dòng.

Số liệu kiểm tra bằng tay:

- Tổng số giao dịch: `5`.
- Tổng số lượng: `2 + 1 + 3 + 4 + 2 = 12`.
- Doanh thu: `2 × 1500.50 + 1 × 250.00 + 3 × 125.25 + 4 × 99.90 + 2 × 375.00 = 4776.35 USD`.

Lưu tệp bằng UTF-8. Nếu editor thêm BOM ở đầu tệp, cần xử lý BOM riêng hoặc cấu hình nguồn xuất không có BOM. Ví dụ code dưới đây giả định UTF-8 không có BOM.

## 5. Luồng xử lý đề xuất

```mermaid
flowchart TD
    A["input.txt UTF-8"] --> B["Scanner đọc từng dòng"]
    B --> C{"Dòng trống / chú thích?"}
    C -->|Có| B
    C -->|Không| D["Scanner tách 5 trường"]
    D --> E{"Kiểm tra dữ liệu"}
    E -->|Sai| F["Báo số dòng và dừng"]
    E -->|Đúng| G["Sale bất biến"]
    G --> H["Tổng hợp EnumMap / TreeMap"]
    H --> B
    B -->|EOF hợp lệ| I["Formatter tạo báo cáo UTF-8"]
    I --> J["report.txt"]
```

Bước nhập và kiểm tra dữ liệu được hoàn tất trước khi mở tệp báo cáo. Nhờ vậy, nếu dòng thứ 100 sai, ứng dụng không ghi báo cáo dựa trên 99 dòng đầu rồi khiến người đọc hiểu nhầm đây là kết quả hoàn chỉnh.

Trong ứng dụng production cần bảo vệ cả trường hợp lỗi ghi tệp, có thể ghi vào tệp tạm cùng thư mục và thay thế đích bằng thao tác move theo chính sách hỗ trợ của filesystem. Bài này tập trung vào `Scanner` và `Formatter` nên chưa triển khai cơ chế xuất tệp nguyên tử.

## 6. Hai cấp Scanner: dòng và trường

Có hai cách dùng `Scanner` trong chương trình:

- **Scanner ngoài**: đọc từng dòng bằng `hasNextLine()` và `nextLine()`.
- **Scanner trong**: đọc từng trường từ một dòng với delimiter `;`, sau khi dòng đã được kiểm tra cấu trúc.

Ví dụ đơn giản:

```java
try (Scanner fields = new Scanner("2026-12-01;Hà Nội;ONLINE;2;1500.50")) {
    fields.useDelimiter(";");

    String date = fields.next().strip();
    String region = fields.next().strip();
    String channel = fields.next().strip();
    String quantity = fields.next().strip();
    String unitPrice = fields.next().strip();
}
```

Trên dữ liệu không tin cậy, không gọi `next()` liên tiếp mà không kiểm tra. Thiếu trường sẽ gây `NoSuchElementException`, và parser cần chuyển lỗi thành thông báo có ngữ cảnh. Trong code hoàn chỉnh, hàm `requiredField()` dùng `hasNext()` và xác minh dữ liệu không rỗng trước khi trả về.

`Scanner.useDelimiter()` nhận **regex**, không phải ký tự literal theo mọi trường hợp. Dấu `;` không có ý nghĩa regex đặc biệt nên dùng trực tiếp được. Nếu delimiter là `|` hoặc `.`, cần escape regex đúng cách, ví dụ `"\\|"` và `"\\."`.

## 7. Vì sao không trộn nextInt và nextLine tùy tiện?

Nếu dùng `nextInt()` để đọc số từ scanner rồi gọi `nextLine()` ngay, phần xuống dòng còn lại có thể khiến `nextLine()` trả về chuỗi trống:

```java
Scanner scanner = new Scanner(System.in);
int count = scanner.nextInt();
String restOfLine = scanner.nextLine(); // Có thể là chuỗi rỗng.
```

`nextInt()` chỉ tiêu thụ token số, không mặc định tiêu thụ toàn bộ phần còn lại của dòng. Trong bài này, Scanner ngoài chỉ gọi `nextLine()`; Scanner trong chỉ tách token của **một dòng** và không gọi `nextLine()`. Ranh giới như vậy giúp tránh lỗi phối hợp token và line.

Để phân tích số, code hoàn chỉnh lấy trường dưới dạng `String` rồi kiểm tra định dạng trước khi gọi `Integer.parseInt()`/`BigDecimal`. Đây là lựa chọn có chủ đích để nguồn dữ liệu có một grammar số cố định, bất kể locale của máy chạy.

## 8. Charset, Locale và định dạng dữ liệu

**Charset** quyết định byte được giải mã thành ký tự như thế nào. **Locale** quyết định một số API định dạng/đọc số, ngày và văn bản cho người dùng.

Chúng là hai trách nhiệm khác nhau:

- `StandardCharsets.UTF_8` giúp đọc/ghi đúng tiếng Việt.
- `Locale.US` trong báo cáo giúp trình bày số thập phân bằng dấu chấm và dấu phân nhóm bằng dấu phẩy.
- `Locale.forLanguageTag("vi-VN")` có thể dùng nếu báo cáo phục vụ người đọc Việt Nam và hệ thống chấp nhận quy ước hiển thị của locale đó.
- `BigDecimal(String)` diễn giải con số theo grammar chuẩn với dấu chấm thập phân, không theo locale.

`Scanner` cũng có `useLocale(Locale)`, `hasNextInt()` và `nextBigDecimal()` cho những nguồn dữ liệu có quy ước số đúng với locale đã chọn. Nhưng nếu đầu vào là một giao thức máy-máy quy định `125.25`, nên xác thực định dạng tường minh và không tự động chấp nhận `125,25`.

Không dùng locale mặc định của máy cho giao thức dữ liệu. Một tệp hợp lệ không được chuyển thành lỗi chỉ vì chạy ở container có locale khác.

## 9. Vì sao phải dùng BigDecimal cho tiền?

Số nhị phân dấu phẩy động như `double` không biểu diễn chính xác mọi giá trị thập phân. Với tiền, phép cộng lặp lại và nhân số lượng có thể tạo sai lệch khi so sánh hoặc làm tròn.

Không nên viết:

```java
double price = 0.1;
double total = price + price + price;
```

Nên dùng:

```java
BigDecimal price = new BigDecimal("0.10");
BigDecimal total = price.multiply(BigDecimal.valueOf(3));

System.out.println(total); // 0.30
```

Không khởi tạo từ `new BigDecimal(0.1)` nếu mục tiêu là giữ nguyên ý nghĩa số thập phân `0.1`. Hãy dùng chuỗi hợp lệ hoặc `BigDecimal.valueOf(double)` trong trường hợp đầu vào bắt buộc là double và bạn hiểu cách chuyển đổi.

Trong bài này, đơn giá tối đa hai số lẻ, số lượng nguyên dương. `price.multiply(BigDecimal.valueOf(quantity))` và `total.add(...)` đều chính xác; không cần làm tròn giữa các bước. Với thuế, chiết khấu hoặc quy đổi tiền tệ, phải đặt chính sách `RoundingMode` rõ ràng.

## 10. Chương trình Java hoàn chỉnh

Tạo tệp `SalesTextReport.java`. Chương trình dùng cú pháp chạy trên JDK 17 trở lên, trong đó có các API Java hiện đại bổ sung sau Java 5 như `java.time`, `Files` và `String.strip()`. Những nền tảng mang tính kế thừa Java 5 vẫn là `Scanner`, `Formatter`, generics, enum, enhanced for và `EnumMap`.

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.EnumMap;
import java.util.Formatter;
import java.util.Locale;
import java.util.Map;
import java.util.Scanner;
import java.util.TreeMap;

public final class SalesTextReport {

    private enum Channel {
        ONLINE, STORE, PARTNER
    }

    private static final int MAX_LINE_LENGTH = 4096;
    private static final int MAX_REGION_LENGTH = 40;

    private static final class Sale {
        final LocalDate date;
        final String region;
        final Channel channel;
        final int quantity;
        final BigDecimal unitPrice;

        Sale(LocalDate date, String region, Channel channel,
                int quantity, BigDecimal unitPrice) {
            this.date = date;
            this.region = region;
            this.channel = channel;
            this.quantity = quantity;
            this.unitPrice = unitPrice;
        }
    }

    private static final class Totals {
        long records;
        long quantity;
        BigDecimal revenue = BigDecimal.ZERO;

        void add(Sale sale) {
            records = Math.addExact(records, 1L);
            quantity = Math.addExact(quantity, (long) sale.quantity);

            BigDecimal lineRevenue =
                    sale.unitPrice.multiply(
                            BigDecimal.valueOf(sale.quantity));
            revenue = revenue.add(lineRevenue);
        }
    }

    private static final class Aggregates {
        final Totals all = new Totals();

        final EnumMap<Channel, Totals> byChannel =
                new EnumMap<>(Channel.class);

        final Map<String, Totals> byRegion = new TreeMap<>();

        void add(Sale sale) {
            all.add(sale);

            byChannel.computeIfAbsent(
                    sale.channel, key -> new Totals()).add(sale);

            byRegion.computeIfAbsent(
                    sale.region, key -> new Totals()).add(sale);
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Cách dùng: java SalesTextReport <input> <output>");
        }

        Path input = Paths.get(args[0]).toAbsolutePath().normalize();
        Path output = Paths.get(args[1]).toAbsolutePath().normalize();

        if (input.equals(output)) {
            throw new IllegalArgumentException(
                    "Đường dẫn input và output phải khác nhau");
        }

        Aggregates result = analyze(input);
        writeReport(output, result);

        System.out.printf(Locale.US,
                "Đã xử lý %,d bản ghi; %,d sản phẩm.%n",
                result.all.records, result.all.quantity);
    }

    private static Aggregates analyze(Path input) throws IOException {
        Aggregates result = new Aggregates();

        try (Scanner lines = new Scanner(
                Files.newBufferedReader(input, StandardCharsets.UTF_8))) {

            long lineNumber = 0L;

            while (lines.hasNextLine()) {
                String rawLine = lines.nextLine();
                lineNumber++;

                if (rawLine.length() > MAX_LINE_LENGTH) {
                    throw new IllegalArgumentException(
                            "Dòng " + lineNumber + ": vượt độ dài cho phép");
                }

                String line = rawLine.strip();
                if (line.isEmpty() || line.startsWith("#")) {
                    continue;
                }

                try {
                    result.add(parseSale(line));
                } catch (IllegalArgumentException e) {
                    throw new IllegalArgumentException(
                            "Dòng " + lineNumber + ": "
                            + e.getMessage(), e);
                }
            }

            // Scanner có thể lưu IOException thay vì ném ngay.
            if (lines.ioException() != null) {
                throw new IOException(
                        "Lỗi đọc tệp: " + input, lines.ioException());
            }
        }

        return result;
    }

    private static Sale parseSale(String line) {
        int separators = 0;
        for (int i = 0; i < line.length(); i++) {
            if (line.charAt(i) == ';') {
                separators++;
            }
        }

        if (separators != 4) {
            throw new IllegalArgumentException(
                    "cần đúng 5 trường, cách nhau bằng 4 dấu ;");
        }

        try (Scanner fields = new Scanner(line)) {
            fields.useDelimiter(";");

            String dateText = requiredField(fields, "date");
            String region = requiredField(fields, "region");
            String channelText = requiredField(fields, "channel");
            String quantityText = requiredField(fields, "quantity");
            String priceText = requiredField(fields, "unitPrice");

            if (fields.hasNext()) {
                throw new IllegalArgumentException("thừa trường dữ liệu");
            }

            if (region.length() > MAX_REGION_LENGTH) {
                throw new IllegalArgumentException("region quá dài");
            }
            for (int i = 0; i < region.length(); i++) {
                if (Character.isISOControl(region.charAt(i))) {
                    throw new IllegalArgumentException(
                            "region chứa ký tự điều khiển");
                }
            }

            LocalDate date;
            try {
                date = LocalDate.parse(dateText);
            } catch (DateTimeParseException e) {
                throw new IllegalArgumentException(
                        "date phải là ngày ISO hợp lệ", e);
            }

            Channel channel;
            try {
                channel = Channel.valueOf(channelText);
            } catch (IllegalArgumentException e) {
                throw new IllegalArgumentException(
                        "channel không hợp lệ: " + channelText, e);
            }

            if (!quantityText.matches("[1-9][0-9]*")) {
                throw new IllegalArgumentException(
                        "quantity phải là số nguyên dương");
            }

            int quantity;
            try {
                quantity = Integer.parseInt(quantityText);
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException(
                        "quantity vượt giới hạn int", e);
            }

            if (!priceText.matches("(0|[1-9][0-9]*)(\\.[0-9]{1,2})?")) {
                throw new IllegalArgumentException(
                        "unitPrice phải là số không âm, tối đa 2 số lẻ");
            }

            BigDecimal unitPrice = new BigDecimal(priceText);

            return new Sale(date, region, channel, quantity, unitPrice);
        }
    }

    private static String requiredField(
            Scanner scanner, String fieldName) {

        if (!scanner.hasNext()) {
            throw new IllegalArgumentException(
                    "thiếu trường " + fieldName);
        }

        String value = scanner.next().strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                    "trường " + fieldName + " rỗng");
        }
        return value;
    }

    private static void writeReport(
            Path output, Aggregates result) throws IOException {

        BufferedWriter writer =
                Files.newBufferedWriter(output, StandardCharsets.UTF_8);

        try (Formatter out = new Formatter(writer, Locale.US)) {
            out.format("BÁO CÁO GIAO DỊCH - ĐƠN VỊ USD%n");
            out.format("====================================%n");
            out.format("Tổng bản ghi : %,d%n", result.all.records);
            out.format("Tổng số lượng: %,d%n", result.all.quantity);
            out.format("Tổng doanh thu: %,.2f USD%n%n",
                    result.all.revenue);

            out.format("THEO KÊNH%n");
            out.format("%-18s %10s %12s %18s%n",
                    "Kênh", "Bản ghi", "Số lượng", "Doanh thu USD");

            for (Channel channel : Channel.values()) {
                Totals totals = result.byChannel.get(channel);
                if (totals == null) {
                    continue;
                }

                out.format("%-18s %,10d %,12d %,18.2f%n",
                        channel.name(), totals.records,
                        totals.quantity, totals.revenue);
            }

            out.format("%nTHEO KHU VỰC%n");
            out.format("%-18s %10s %12s %18s%n",
                    "Khu vực", "Bản ghi", "Số lượng", "Doanh thu USD");

            for (Map.Entry<String, Totals> entry
                    : result.byRegion.entrySet()) {

                Totals totals = entry.getValue();

                out.format("%-18s %,10d %,12d %,18.2f%n",
                        entry.getKey(), totals.records,
                        totals.quantity, totals.revenue);
            }

            out.flush();

            // Formatter có thể ghi nhớ IOException nội bộ.
            if (out.ioException() != null) {
                throw new IOException(
                        "Lỗi định dạng/ghi báo cáo", out.ioException());
            }
        }
    }
}
```

Chương trình không dùng database và không có dependency ngoài JDK. Nó cố ý xử lý dữ liệu tuần tự để việc đọc, kiểm tra và cộng dồn có thể theo dõi rõ ràng. Với tệp nhỏ hoặc vừa, cách này dễ kiểm thử hơn việc đưa concurrency vào khi chưa có nhu cầu.

Lưu ý: `MAX_LINE_LENGTH` kiểm tra sau khi `nextLine()` đã đọc dòng. Nó không phải biện pháp giới hạn bộ nhớ tuyệt đối trước đầu vào độc hại dài vô hạn. Nếu nhận dữ liệu không tin cậy ở quy mô lớn, dùng reader có giới hạn dòng ngay từ tầng nhập.

## 11. Biên dịch và chạy

Dùng JDK 17 trở lên để có đầy đủ các API và cú pháp trong ví dụ:

```text
javac -encoding UTF-8 SalesTextReport.java
java SalesTextReport input.txt report.txt
```

Chạy từ thư mục chứa source và `input.txt` hoặc truyền đường dẫn đầy đủ cho hai tham số. Khi hoàn tất thành công, chương trình in:

```text
Đã xử lý 5 bản ghi; 12 sản phẩm.
```

Tệp `report.txt` được ghi UTF-8. Nếu xảy ra lỗi dữ liệu trong quá trình `analyze()`, chương trình dừng trước khi gọi `writeReport()`. Nếu lỗi ghi xảy ra ở pha xuất, có thể còn file đầu ra chưa hoàn chỉnh; triển khai production nên dùng ghi tạm và thay thế nguyên tử khi filesystem cho phép.

## 12. Kiểm tra kết quả tổng hợp

Từ năm dòng mẫu, chương trình phải tính được:

| Nhóm | Bản ghi | Số lượng | Doanh thu (USD) |
| --- | ---: | ---: | ---: |
| Tổng | 5 | 12 | 4,776.35 |
| ONLINE | 3 | 8 | 4,150.60 |
| STORE | 1 | 1 | 250.00 |
| PARTNER | 1 | 3 | 375.75 |
| Hà Nội | 2 | 5 | 3,376.75 |
| Đà Nẵng | 2 | 3 | 1,000.00 |
| TP.HCM | 1 | 4 | 399.60 |

Tổng doanh thu theo kênh phải khớp tổng doanh thu theo khu vực và tổng toàn bộ:

\[
4150.60 + 250.00 + 375.75 = 4776.35
\]

\[
3376.75 + 1000.00 + 399.60 = 4776.35
\]

Thứ tự kênh là thứ tự enum: `ONLINE`, `STORE`, `PARTNER`. Thứ tự khu vực theo `TreeMap` mặc định dựa trên so sánh chuỗi Unicode, không nhất thiết là thứ tự bảng chữ cái tiếng Việt. Nếu cần sắp xếp ngôn ngữ tự nhiên, dùng `Collator` của locale phù hợp với chính sách trình bày.

## 13. Đọc Formatter và các format specifier

`Formatter` cho phép tạo báo cáo có layout ổn định bằng chuỗi format và argument:

| Mẫu | Công dụng | Ví dụ |
| --- | --- | --- |
| `%s` | Chèn chuỗi | Tên khu vực |
| `%-18s` | Căn trái trong độ rộng tối thiểu 18 | Cột tên |
| `%10d` | Căn phải số nguyên, rộng tối thiểu 10 | Số bản ghi |
| `%,10d` | Số nguyên có dấu nhóm theo locale | `1,000` với US |
| `%,18.2f` | Số thập phân hai chữ số, có phân nhóm | `4,776.35` với US |
| `%n` | Xuống dòng theo nền tảng | Tách hàng báo cáo |
| `%%` | In ký tự phần trăm literal | `100%` |

**Độ rộng** trong Formatter là độ rộng tối thiểu theo đơn vị ký tự Java, không phải bộ đo chính xác pixel trong mọi font/terminal. Tên Unicode có dấu hoặc ký tự có độ rộng hiển thị đặc biệt có thể làm bảng lệch trong một số terminal.

Format string phải do chương trình kiểm soát; dữ liệu đầu vào chỉ được truyền như argument. Ví dụ, tên khu vực chứa ký tự `%` khi truyền qua `%s` sẽ được in như dữ liệu, không bị diễn giải thành chỉ thị định dạng.

## 14. Kiểm soát Locale của báo cáo

Trong code, `new Formatter(writer, Locale.US)` làm cho dấu nhóm và dấu thập phân có ý nghĩa nhất quán theo quy tắc US.

Nếu cần báo cáo cho người dùng Việt Nam, có thể tạo formatter bằng:

```java
Locale reportLocale = Locale.forLanguageTag("vi-VN");

try (Formatter out = new Formatter(
        Files.newBufferedWriter(output, StandardCharsets.UTF_8),
        reportLocale)) {
    out.format("Tổng doanh thu: %,.2f%n", total);
    out.flush();
    if (out.ioException() != null) {
        throw new IOException("Ghi báo cáo thất bại", out.ioException());
    }
}
```

Định dạng ký tự phân nhóm và thập phân của locale có thể phụ thuộc dữ liệu locale/provider trong runtime. Vì thế, trong hệ thống có contract output nghiêm ngặt, hãy viết snapshot test theo runtime được hỗ trợ hoặc dùng định dạng máy-máy cố định.

**Không dùng cùng một báo cáo được format cho con người làm dữ liệu đầu vào cho hệ thống khác** nếu giao thức chưa quy định rõ locale, delimiter và escaping. Khi cần trao đổi dữ liệu máy-máy, ưu tiên CSV/JSON được định nghĩa chặt chẽ bằng thư viện phù hợp.

## 15. Dùng Scanner có kiểm soát lỗi

`Scanner` rất thuận tiện, nhưng vài điểm cần nhớ:

- `next()` và `nextInt()` có thể ném exception nếu thiếu token hoặc token sai kiểu.
- `hasNext()` giúp kiểm tra token trước khi đọc, nhưng không thay thế validation theo schema.
- `useDelimiter(regex)` dùng biểu thức chính quy; regex phức tạp có thể tốn CPU trên đầu vào xấu.
- `hasNextLine()` và `nextLine()` phù hợp với định dạng có ranh giới dòng rõ ràng.
- `ioException()` trả về IOException cuối được Scanner ghi nhận trong quá trình đọc, nếu có.
- `close()` sẽ đóng nguồn có thể đóng được mà Scanner sở hữu.

Trong chương trình mẫu, `Scanner` ngoài được tạo từ reader mở bằng `Files.newBufferedReader()`, nên khi kết thúc try-with-resources, cả Scanner và reader đều được đóng. Scanner trong được đóng sau khi parser xử lý từng dòng.

Không nên đóng một Scanner xây trên `System.in` nếu chương trình còn cần đọc console sau đó, bởi vì đóng Scanner có thể đóng luôn stream gốc. Trường hợp bài này dùng file riêng nên đóng là chính xác.

## 16. Vì sao check số lượng và đơn giá trước khi parse?

Dữ liệu ở tệp ngoài có thể sai theo nhiều cách. Ví dụ:

```text
2026-12-01;Hà Nội;ONLINE;0;1500.50
2026-12-01;Hà Nội;ONLINE;-2;1500.50
2026-12-01;Hà Nội;ONLINE;2;1500,50
2026-12-01;Hà Nội;ONLINE;2;15.999
2026-02-30;Hà Nội;ONLINE;2;1500.50
2026-12-01;Hà Nội;UNKNOWN;2;1500.50
```

Chương trình từ chối các dòng này vì số lượng phải dương, giá dùng dấu chấm và tối đa hai số lẻ, ngày phải tồn tại thật và channel phải thuộc enum.

Kiểm tra regex trước khi parse giúp thông báo lỗi rõ ràng. Sau đó `Integer.parseInt()` vẫn cần bắt lỗi nếu số vượt phạm vi `int`. `BigDecimal(String)` sẽ xử lý số thập phân đã qua bước kiểm tra grammar.

Cách xử lý trong bài là **fail-fast**: gặp một dòng sai thì dừng toàn bộ. Một hệ thống nhập liệu lớn có thể chọn chính sách khác, ví dụ thu thập lỗi vào file quarantine và chỉ tổng hợp dòng hợp lệ. Khi đó báo cáo phải ghi rõ số dòng được chấp nhận và số dòng bị từ chối; không được âm thầm bỏ qua lỗi.

## 17. Vì sao dùng EnumMap, TreeMap và generics?

Kênh giao dịch là một tập giá trị hữu hạn nên `enum` phản ánh domain chính xác hơn một chuỗi tự do. `Channel.valueOf()` phân biệt chữ hoa/chữ thường, giúp nhận biết dữ liệu vi phạm schema.

`EnumMap<Channel, Totals>` có lợi khi key là enum: kiểu an toàn, duyệt gọn và thường tiết kiệm tài nguyên. `TreeMap<String, Totals>` giữ các khu vực trong thứ tự xác định theo comparator của map.

Generics tránh phải ép kiểu thủ công và giúp compiler phát hiện lỗi ghép nhầm key/value. `computeIfAbsent()` là API bổ sung sau Java 5 nhưng được dùng rộng rãi trong JDK hiện đại; nó thuận tiện để tạo bộ tổng hợp khi gặp key mới.

Đối với báo cáo cần preserve thứ tự xuất hiện trong tệp, thay `TreeMap` bằng `LinkedHashMap`. Đối với báo cáo theo thứ tự chữ cái tiếng Việt, cấu hình comparator theo `Collator` và đảm bảo chính sách phân biệt tên khu vực.

## 18. Bộ nhớ và thông lượng của chương trình

Chương trình duyệt từng dòng và chỉ giữ object của một dòng trong quá trình parse. Nó không tải toàn bộ file vào một danh sách giao dịch. Tuy vậy, các tổng hợp theo khu vực và kênh vẫn tăng theo số key duy nhất.

Ước lượng bộ nhớ:

- Nhiều dòng cùng một khu vực: số phần tử map không tăng theo số dòng.
- Rất nhiều giá trị khu vực khác nhau: `byRegion` tăng theo số key duy nhất.
- Dòng đầu vào cực dài: `nextLine()` có thể tạo chuỗi rất lớn trước khi code kiểm tra giới hạn ký tự.
- Mỗi dòng tạo một Scanner mới và biên dịch/áp dụng regex delimiter; có overhead đáng kể.

`Scanner` phù hợp cho bài học, CLI nội bộ và nguồn dữ liệu vừa phải. Với tệp nhiều triệu dòng hoặc yêu cầu throughput cao, hãy đo thực tế và cân nhắc `BufferedReader` với parser đơn giản hơn hoặc streaming parser chuyên dụng. Không giả định Scanner luôn là lựa chọn nhanh nhất.

Nếu muốn chia nhỏ luồng xử lý bằng executor, phải giữ quyền sở hữu kết quả tổng hợp và tránh ghi vào `EnumMap`/`TreeMap` đồng thời không đồng bộ. Bản mẫu tuần tự đơn giản, chính xác và đủ để kiểm chứng kết quả.

## 19. Xử lý lỗi ghi báo cáo

`Formatter` có một chi tiết dễ bỏ qua: một số IOException từ đích ghi có thể được giữ lại nội bộ thay vì được ném ngay ở lời gọi `format()`. Sau khi ghi, có thể gọi `flush()` rồi kiểm tra `ioException()`.

Trong code đầy đủ:

```java
out.flush();
if (out.ioException() != null) {
    throw new IOException(
            "Lỗi định dạng/ghi báo cáo", out.ioException());
}
```

Nếu tạo `Formatter` trên `BufferedWriter`, đóng Formatter cũng đóng nguồn đích. Try-with-resources là cách rõ ràng để đảm bảo tài nguyên được giải phóng.

Nếu ứng dụng cần bảo đảm không có báo cáo dở dang khi mất điện hoặc hết dung lượng đĩa, cần thêm bước xuất tệp tạm, xác minh ghi hoàn tất và thay thế đích. Việc dùng `Formatter` không tự cung cấp transaction hay tính nguyên tử của filesystem.

## 20. Kiểm thử: dữ liệu hợp lệ và lỗi

Tạo các ca kiểm thử độc lập và xác minh cả việc chương trình có hay không tạo báo cáo:

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| File mẫu 5 bản ghi | Tổng 12 sản phẩm, doanh thu 4776.35 USD |
| File trống | Báo cáo tổng 0 và bảng nhóm rỗng |
| Chỉ dòng chú thích | Không có giao dịch |
| Tên khu vực có dấu tiếng Việt | Giữ nguyên khi đọc và ghi UTF-8 |
| Dòng thiếu một trường | Báo lỗi có số dòng |
| Dòng thừa dấu `;` | Từ chối vì sai số trường |
| `quantity=0` hoặc âm | Từ chối |
| `quantity` vượt phạm vi `int` | Báo lỗi rõ ràng |
| `unitPrice=1.999` | Từ chối vì vượt hai số lẻ |
| `unitPrice=1,99` | Từ chối vì vi phạm định dạng nguồn |
| Ngày không tồn tại | Từ chối qua `LocalDate.parse` |
| `channel` không thuộc enum | Từ chối |
| Nhiều dòng cùng kênh/khu vực | Các tổng cộng chính xác |
| Input và output trùng đường dẫn | Từ chối trước khi ghi |
| Thư mục output không có quyền ghi | Báo lỗi I/O |
| Scanner gặp lỗi đọc | Phát hiện qua `ioException()` |

Chạy các ca kiểm thử trên môi trường staging/local. Với tính toán tiền, hãy so sánh bằng `BigDecimal.compareTo()` khi muốn so sánh giá trị mà không phân biệt scale, hoặc `equals()` khi scale là một phần contract.

## 21. Quy trình xác minh kết quả

Một quy trình kiểm tra thủ công hợp lý:

1. Tạo file mẫu bằng UTF-8 và giữ nguyên dấu tiếng Việt.
2. Biên dịch source trên JDK mục tiêu.
3. Chạy chương trình và kiểm tra exit status.
4. Đối chiếu tổng bản ghi/số lượng/doanh thu với phép tính tay.
5. Cộng doanh thu của ba kênh; kết quả phải bằng tổng toàn bộ.
6. Cộng doanh thu của các khu vực; kết quả phải bằng tổng toàn bộ.
7. Kiểm tra phân nhóm enum và tên vùng.
8. Cố ý sửa một dòng thành sai định dạng và xác minh báo lỗi số dòng.
9. Kiểm tra output lỗi không bị nhầm thành báo cáo hợp lệ.
10. Thử một bản ghi có dấu tiếng Việt và xem lại file ở UTF-8.

Với CI, nên đưa phần parse và aggregate vào các test unit riêng để tái sử dụng; không bắt test phải chạy `main()` và so sánh toàn bộ file khi chỉ cần kiểm tra một phép tính.

## 22. Các lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng charset mặc định | Tiếng Việt bị lỗi trên máy khác | Đặt UTF-8 tường minh |
| Dùng delimiter regex mà không escape | Tách sai trường | Escape metacharacter regex |
| Gọi `next()` khi hết token | Ném exception thiếu ngữ cảnh | Gọi `hasNext()` và báo tên trường |
| Trộn `nextInt()` với `nextLine()` tùy tiện | Bỏ qua dòng hoặc đọc chuỗi trống | Tách scanner theo dòng và trường |
| Dùng `double` tính tiền | Sai số nhị phân | Dùng `BigDecimal` từ chuỗi |
| Tin locale mặc định | Dữ liệu đầu vào thay đổi cách hiểu | Định nghĩa grammar và locale rõ |
| Không kiểm tra số cột | Dữ liệu lệch schema | Đếm delimiter và kiểm tra trường |
| Bỏ qua dữ liệu lỗi | Tổng hợp thiếu nhưng không có cảnh báo | Fail-fast hoặc quarantine minh bạch |
| Giữ tất cả giao dịch trong danh sách | Tốn heap theo số dòng | Tổng hợp streaming |
| Đóng `System.in` ngoài ý muốn | Không thể đọc console tiếp | Quản lý ownership của Scanner |
| Không check `Formatter.ioException()` | Có thể bỏ sót lỗi ghi | Flush và kiểm tra sau khi format |
| Coi bảng Formatter là CSV | Không có quoting/escaping chuẩn | Dùng định dạng máy-máy chuyên dụng |
| Tự động ghi đè input bằng output | Mất dữ liệu gốc | Kiểm tra đường dẫn và chính sách ghi |
| Cho nhiều thread sửa `TreeMap` không bảo vệ | Race condition | Một owner hoặc cơ chế đồng bộ đúng |

## 23. Mở rộng bài thực hành

Có thể nâng cấp từng phần sau khi phiên bản cơ bản hoạt động ổn định:

- **Lọc theo ngày:** dùng `LocalDate` để chọn khoảng thời gian và loại bỏ bản ghi ngoài phạm vi.
- **Thống kê theo ngày:** dùng `TreeMap<LocalDate, Totals>` để xem xu hướng ngày.
- **Tính trung bình:** chia doanh thu cho số lượng với scale và `RoundingMode` được chọn rõ ràng.
- **Sắp xếp theo doanh thu:** tạo danh sách các cặp key/totals rồi dùng comparator, không sửa map trong lúc duyệt.
- **Top-N khu vực:** dùng heap/priority queue khi số lượng khu vực lớn.
- **Báo cáo nhiều locale:** tách report renderer khỏi parser, tránh để locale hiển thị tác động đến dữ liệu nguồn.
- **Báo cáo máy-máy:** dùng parser/serializer CSV hoặc JSON có định nghĩa escaping.
- **Quarantine dữ liệu lỗi:** gom lỗi theo dòng cùng số lượng bị loại và không báo tổng như đã xử lý toàn bộ.
- **Giới hạn tài nguyên:** chặn dòng quá dài trước khi cấp phát, giới hạn số key và dung lượng tệp.
- **Xuất nguyên tử:** ghi tệp tạm cùng filesystem rồi di chuyển theo khả năng hỗ trợ.

Đừng thêm concurrency hay thư viện lớn chỉ để một bài thực hành nhỏ chạy được. Mỗi cải tiến cần dựa trên yêu cầu tính đúng, hiệu năng và khả năng bảo trì.

## 24. Bài tập tự đánh giá

**Bài 1.** Vì sao chương trình dùng Scanner ngoài theo dòng thay vì đọc tất cả token của tệp bằng một Scanner duy nhất?

**Đáp án:** Cần giữ số dòng để báo lỗi, bỏ qua chú thích và ngăn dữ liệu ở dòng này “tràn” sang trường của dòng khác.

**Bài 2.** Vì sao `new BigDecimal("0.10")` phù hợp với tiền hơn `new BigDecimal(0.10)`?

**Đáp án:** Chuỗi mang biểu diễn thập phân chính xác; double là số nhị phân có thể không biểu diễn chính xác giá trị đó.

**Bài 3.** `%n` trong Formatter khác gì `\n` trong format string?

**Đáp án:** `%n` dùng dấu xuống dòng phù hợp nền tảng; `\n` là ký tự newline cố định trong chuỗi Java. Với báo cáo văn bản, `%n` thường là lựa chọn thuận tiện.

**Bài 4.** Vì sao `Locale.US` chỉ áp dụng cho đầu ra trong bài này?

**Đáp án:** Grammar đầu vào đã cố định dấu chấm thập phân. Locale chỉ quyết định cách trình bày báo cáo cho người đọc.

**Bài 5.** `EnumMap` tốt ở điểm nào khi nhóm theo Channel?

**Đáp án:** Key là enum, kiểu an toàn, duyệt theo thứ tự tự nhiên của hằng enum và thường tiết kiệm bộ nhớ.

**Bài 6.** Khi input có một dòng sai, chương trình mẫu có tạo báo cáo chứa tổng các dòng trước đó không?

**Đáp án:** Không. Toàn bộ pha phân tích hoàn tất trước pha tạo báo cáo, nên lỗi parse dừng chương trình trước khi mở output.

**Bài 7.** Vì sao không dùng Formatter tạo tệp CSV bằng cách canh cột cố định?

**Đáp án:** Canh cột để người đọc nhìn, không thực hiện đúng quy tắc delimiter, quoting và escaping của CSV.

**Bài 8.** Khi số tên khu vực khác nhau tăng lên hàng triệu, bộ nhớ chương trình còn là hằng số không?

**Đáp án:** Không. Số nhóm trong `TreeMap` tăng theo số key duy nhất, dù chương trình không giữ mọi giao dịch gốc.

## 25. Checklist trước khi đưa vào môi trường vận hành

1. Có hợp đồng đầu vào về charset, delimiter, số cột, loại số và locale không?
2. Dòng trống/chú thích/header có chính sách riêng không?
3. Các kiểu dữ liệu ngày, enum, quantity và price được kiểm tra trước khi cộng dồn không?
4. Đơn vị tiền tệ có thống nhất và được ghi trong báo cáo không?
5. Có dùng `BigDecimal` cho các phép tính tiền không?
6. Có xử lý thiếu/thừa trường và số dòng lỗi không?
7. Có giới hạn số lượng và kích thước dữ liệu không tin cậy không?
8. Scanner/reader/writer/Formatter có được đóng bằng try-with-resources không?
9. Có kiểm tra `Scanner.ioException()` và `Formatter.ioException()` không?
10. Output có tránh trùng input và tránh báo cáo dở dang không?
11. Có kiểm tra kết quả bằng tổng theo nhóm đối chiếu tổng toàn bộ không?
12. Có kiểm thử tiếng Việt, file trống và dữ liệu sai không?
13. Thứ tự nhóm và locale báo cáo có được quyết định tường minh không?
14. Báo cáo cho người đọc có bị dùng nhầm làm dữ liệu máy-máy không?
15. Hiệu năng và memory footprint có được kiểm chứng với file kích thước thực tế không?

## 26. Tài liệu tham khảo

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html): tokenization, delimiter regex, `hasNextLine()`, `nextLine()` và `ioException()`.
- [Java SE API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): cú pháp format, locale, field width, `%n` và `ioException()`.
- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): phép toán thập phân chính xác.
- [Java SE API — EnumMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): map với enum key.
- [Java SE API — Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): reader/writer với charset xác định.
- [Java SE API — LocalDate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html): kiểm tra ngày theo ISO 8601.

**Ghi nhớ:** `Scanner` phù hợp để đọc tệp từng dòng và phân tích token theo một schema rõ ràng; `Formatter` phù hợp để tạo báo cáo văn bản cho người đọc. Tách grammar nguồn khỏi locale hiển thị, dùng `BigDecimal` cho tiền, đóng tài nguyên đúng vòng đời và không âm thầm bỏ qua bản ghi sai. Chương trình có thể ngắn gọn, nhưng kết quả phải kiểm chứng được.
