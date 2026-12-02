# Rà soát GTK2 bị loại bỏ và thay đổi định danh múi giờ cũ

## 1. Hai thay đổi cần kiểm tra khi nâng lên Java 24

Khi một ứng dụng chuyển từ JDK cũ sang **Java 24**, mã nguồn vẫn có thể biên dịch nhưng kết quả **hiển thị desktop Linux** hoặc **xử lý lịch và múi giờ** thay đổi. Có hai điểm tương thích quan trọng:

- **JDK-8329471 — Linux Desktop GTK2 Support Is Removed:** JDK 24 **loại bỏ backend GTK 2** trong module `java.desktop`, chủ yếu ảnh hưởng **Swing GTK Look and Feel** trên Linux. **GTK 3** tiếp tục được hỗ trợ. Tùy chọn `-Djdk.gtk.version=2` hoặc `2.2` **không còn tác dụng**.
- **JDK-8340477 — Remove JDK1.1 Compatible Behavior for "EST", "MST", and "HST" Time Zones:** JDK 24 **bỏ cơ chế ánh xạ múi giờ tương thích JDK 1.1**; thuộc tính `sun.timezone.ids.oldmapping` trước đây dùng để bật chế độ ấy **không còn hiệu lực**.

Song song, dữ liệu **IANA Time Zone Database (TZDB) 2024b** thay đổi giá trị trong `ZoneId.SHORT_IDS` của `EST`, `MST`, `HST` từ **offset cố định** sang **định danh khu vực**. Đây là thay đổi **dữ liệu múi giờ**, không phải cùng một thứ với việc loại bỏ thuộc tính `oldmapping`.

Bài thuộc chương **Nâng cấp ứng dụng lên Java 24** của module **`JAVA_VERSION_JAVA24`**. Mục tiêu là nhận biết rõ điều gì **đã bị loại bỏ**, điều gì chỉ còn tồn tại nhằm **tương thích ngược**, rồi lập quy trình chuyển đổi và kiểm thử đúng với ứng dụng thật.

### Tình trạng còn áp dụng đến tháng 11/2026

| Hạng mục | Trước Java 24 | Java 24 | Java 25–27 |
| --- | --- | --- | --- |
| Backend **GTK 2** trong `java.desktop` trên Linux | Từng được hỗ trợ, phải yêu cầu riêng | **Đã loại bỏ** | Không coi GTK 2 là lựa chọn được hỗ trợ trở lại |
| Backend **GTK 3** | Đã là mặc định ưu tiên | Tiếp tục dùng cho Swing GTK LAF | Kiểm tra bản JDK, hệ thống desktop và thư viện GTK thực |
| `-Djdk.gtk.version=2/2.2` | Có thể yêu cầu GTK 2 | **Bị bỏ qua** | Xóa khỏi launcher |
| `-Dsun.timezone.ids.oldmapping` | Từng kích hoạt ánh xạ kiểu JDK 1.1 | **Không còn hoạt động** | Không dùng làm giải pháp migration |
| `ZoneId.SHORT_IDS` | Ánh xạ phụ thuộc TZDB, trước đây `EST/MST/HST` có fixed offsets | Với **TZDB 2024b+**, dùng vùng IANA | Có thể thay đổi theo bản cập nhật TZDB |
| Các ID múi giờ ba chữ | Tồn tại vì tương thích | **Không bị xóa hoàn toàn**, nhưng không nên dùng cho dữ liệu mới | Ưu tiên `ZoneId` IANA có ý nghĩa hoặc `ZoneOffset` tường minh |

**Phân biệt trạng thái:** “GTK 2 bị loại bỏ” **không** đồng nghĩa “Swing bị xóa”. “Oldmapping bị loại bỏ” **không** đồng nghĩa mọi chuỗi `EST`, `MST`, `HST` lập tức bị từ chối. Java 24 là bản **non-LTS** cũ; hệ thống cần bảo trì dài hạn nên sử dụng JDK đang được hỗ trợ, chẳng hạn **Java 25 LTS**, đồng thời vẫn áp dụng hướng dẫn chuyển đổi dưới đây.

## 2. GTK 2 biến mất trong thành phần nào?

**GTK** là thư viện giao diện đồ họa của desktop Linux. Swing hỗ trợ cơ chế **Look and Feel (LAF)** để vẽ `JFrame`, `JButton`, menu, dialog và các widget với phong cách tương ứng hệ điều hành. Trên Linux, `java.desktop` có phần native integration với thư viện GTK.

Trước Java 24, code nội bộ của JDK từng hỗ trợ cả GTK 2 và GTK 3; GTK 3 đã là lựa chọn mặc định. Trong **JDK 24**, backend GTK 2 bị xóa khỏi nguồn và runtime JDK: nếu ứng dụng cố ép GTK 2 qua system property cũ, **nó vẫn sử dụng GTK 3 khi tích hợp GTK được chọn và khả dụng**.

```text
              Ứng dụng Java Swing
                       |
                   java.desktop
                       |
                   Look and Feel
                 /               \
             Metal            GTK LookAndFeel
                                  |
                     JDK cũ: GTK 2 / GTK 3
                     JDK 24+: GTK 3

              GTK 2 backend đã bị loại bỏ
```

Đây là sơ đồ **khái niệm**, không khẳng định mọi chương trình Java trên Linux đều nạp GTK 3. Ứng dụng **headless** hoặc dùng LAF khác có thể không cần GTK.

### Ảnh hưởng theo loại chương trình

| Loại ứng dụng | Rủi ro tương thích | Điều cần làm |
| --- | --- | --- |
| Swing GTK LAF trên Linux desktop | UI/theme/font, control sizing, focus, file chooser khác GTK 2 | Chạy thử thực tế với GTK 3, screenshot và UI interaction tests |
| Swing dùng Metal hoặc LAF bên thứ ba | Không trực tiếp phụ thuộc GTK 2 của JDK | Kiểm tra startup, LAF lựa chọn, font và rendering |
| Java backend không tạo giao diện | Thường không cần GTK | Dùng headless nếu phù hợp; không cài GTK chỉ để chạy server |
| JavaFX đóng gói riêng | Chính sách GTK phụ thuộc **bản JavaFX**, không được suy trực tiếp từ Swing | Đọc tài liệu JavaFX và thử runtime tương ứng |
| Ứng dụng tự gọi **native GTK 2** ngoài JDK | Phần phụ thuộc native có thể vẫn cần GTK 2 | Kiểm kê binary riêng, lên kế hoạch nâng thư viện theo vendor |
| Windows/macOS Swing | JDK-8329471 chỉ đề cập phần **Linux GTK** | Kiểm tra desktop LAF riêng của OS, không kết luận mọi GUI bị ảnh hưởng |

### Hai cấu hình không còn giá trị trong JDK 24

```bash
# Launch scripts cũ — KHÔNG giữ để cố khôi phục GTK 2:
java -Djdk.gtk.version=2 -jar desktop-app.jar
java -Djdk.gtk.version=2.2 -jar desktop-app.jar

# Cấu hình thích hợp cho JDK 24+ thường chỉ cần:
java -jar desktop-app.jar
```

Nếu muốn dùng LAF GTK khi có sẵn, ứng dụng nên xác minh điều kiện desktop và có cơ chế fallback. **Không dùng `-Djdk.gtk.version=2` như phương án rollback**: mã backend GTK 2 đã bị xóa.

### Nhận diện mã ép GTK Look and Feel

```java
// Đoạn minh họa trong method, không phải file hoàn chỉnh.
UIManager.setLookAndFeel(
        "com.sun.java.swing.plaf.gtk.GTKLookAndFeel");
```

Chuỗi class này chỉ định **Swing GTK LookAndFeel**, **không đồng nghĩa GTK 2**. Nếu ứng dụng cần LAF giống hệ thống, một hướng bền vững hơn là thử `UIManager.getSystemLookAndFeelClassName()` và bắt lỗi khi khởi tạo; chọn LAF mặc định phù hợp nếu desktop không có GTK native.

**Không đánh đồng lỗi `HeadlessException` với lỗi GTK 2.** Một container hoặc CI runner không có display sẽ không mở được `JFrame` ngay cả khi thư viện GTK 3 được cài đúng.

## 3. Kiểm kê và kiểm tra hỗ trợ GTK 3 trên Linux

Trước khi nâng cấp, tìm các điểm phụ thuộc:

- Tham số `jdk.gtk.version` trong startup script, Dockerfile, launcher, service wrapper, build/CI.
- Gói GTK 2 cũ chỉ cài để hỗ trợ Swing.
- Code gọi `UIManager.setLookAndFeel` hoặc sửa UI defaults phụ thuộc theme GTK 2.
- Các thư viện JNI/native UI riêng và phiên bản GTK mà **chính thư viện ấy** sử dụng.
- Bản Linux, X11/Wayland, font/IME tiếng Việt, HiDPI scaling, accessibility.

**Kiểm tra JDK thực thi:**

```bash
java -version
java -XshowSettings:properties -version
```

Xem `java.home`, `java.vendor`, `os.name`, `os.arch`. Khi có nhiều JDK, `JAVA_HOME` chưa chắc là `java` được launcher tìm thấy trên `PATH`.

**Các công cụ hệ thống hỗ trợ chẩn đoán GTK 3 (tùy distro):**

```bash
# Khi máy có pkg-config và development metadata của GTK3:
pkg-config --modversion gtk+-3.0

# Khi hệ Linux có ldconfig:
ldconfig -p | grep libgtk-3
```

**Không có `pkg-config` không chứng minh thiếu GTK 3 runtime**, vì công cụ và development metadata có thể chưa được cài. Việc tồn tại `libgtk-3.so` cũng **không bảo đảm Swing GUI render đúng**: vẫn cần display, font và kiểm thử tương tác.

**Quan sát danh sách LAF bằng Java:**

```java
import java.awt.GraphicsEnvironment;
import javax.swing.UIManager;

System.out.println(GraphicsEnvironment.isHeadless());
System.out.println(UIManager.getSystemLookAndFeelClassName());
for (UIManager.LookAndFeelInfo info :
        UIManager.getInstalledLookAndFeels()) {
    System.out.println(info.getName() + ": " + info.getClassName());
}
```

Đây là fragment trong một method. `getInstalledLookAndFeels` cung cấp danh sách cấu hình LAF, **không chứng minh toàn bộ LAF có thể khởi tạo trên máy đích**. Để xác minh GTK 3 thực sự hoạt động, phải mở GUI trong **Linux desktop có display** và kiểm tra UI.

## 4. Định danh múi giờ ba chữ: hai thay đổi dễ nhầm

### 4.1. JDK 24 bỏ ánh xạ tương thích JDK 1.1

Các chuỗi như **`EST`** (Eastern Standard Time), **`MST`** (Mountain Standard Time) và **`HST`** (Hawaii Standard Time) có lịch sử tương thích trong `java.util.TimeZone`.

Trước Java 24, một chế độ ánh xạ kiểu **JDK 1.1** từng có thể được kích hoạt bằng:

```bash
# CẤU HÌNH CŨ, KHÔNG CÒN HIỆU LỰC từ Java 24:
java -Dsun.timezone.ids.oldmapping=true -jar app.jar
```

JDK-8340477 đã **loại bỏ hành vi này**. Do đó cờ không còn giúp khôi phục cách hiểu múi giờ cũ. Hãy chuyển **cấu hình và dữ liệu** sang định danh có nghĩa, thay vì thử đổi một property không còn tác dụng.

**Không kết luận “Java 24 xóa ba mã EST/MST/HST khỏi tất cả API”.** Các tên ba chữ vẫn xuất hiện trong cơ chế tương thích của `TimeZone` và `ZoneId.SHORT_IDS`; vấn đề là chúng **mơ hồ hoặc phụ thuộc mapping**, không thích hợp cho dữ liệu lịch mới.

### 4.2. TZDB 2024b thay đổi `ZoneId.SHORT_IDS`

| Legacy ID | Giá trị cũ thường gặp | `ZoneId.SHORT_IDS` với TZDB 2024b+ | Offset thông dụng hiện nay |
| --- | --- | --- | --- |
| `EST` | Offset cố định **`-05:00`** | **`America/Panama`** | UTC−05:00 |
| `MST` | Offset cố định **`-07:00`** | **`America/Phoenix`** | UTC−07:00 |
| `HST` | Offset cố định **`-10:00`** | **`Pacific/Honolulu`** | UTC−10:00 |

Theo Oracle **JDK-8340138** và Javadoc `ZoneId.SHORT_IDS`, những giá trị này tương ứng các vùng **không có DST trong giai đoạn hiện đại**. **Đừng coi region và offset cố định là hoàn toàn tương đương trên mọi thời điểm lịch sử**: IANA có các quy tắc vùng và dữ liệu lịch sử có thể được cập nhật.

**Sự khác biệt quan trọng:** Đây là **thay đổi dữ liệu do TZDB 2024b** và có thể được backport sang JDK cũ qua update releases; **không phải mọi máy Java 23 nhất thiết có mapping cũ**. Khi so sánh môi trường, ghi **JDK vendor/build và phiên bản TZDB**, không chỉ số major version.

Oracle cũng lưu ý **việc phân tích (parsing) các tên viết tắt văn bản `EST/MST/HST` không bị thay đổi chỉ vì cập nhật ánh xạ `SHORT_IDS`**. Đừng đánh đồng **parser đọc tên múi giờ**, **`ZoneId.of(alias, SHORT_IDS)`**, và **`TimeZone.getTimeZone(alias)`**: đây là những đường xử lý khác nhau. Nếu ứng dụng dùng `DateTimeFormatter` với tên múi giờ bản địa hóa, hãy kiểm thử chính formatter, locale và dữ liệu đầu vào thực tế.

### Vì sao không nên đổi `EST` thành `America/Panama` một cách máy móc?

`EST` đôi khi được dùng với nghĩa **UTC−05:00 cố định**, đôi khi người viết thực sự muốn nói **giờ địa phương của New York**. Hai ý nghĩa đó khác nhau vào mùa hè:

| ID | 15/01/2025 | 15/07/2025 |
| --- | --- | --- |
| `America/New_York` | **UTC−05:00** | **UTC−04:00** do DST |
| `America/Panama` | **UTC−05:00** | **UTC−05:00** |
| `ZoneOffset.of("-05:00")` | **UTC−05:00** | **UTC−05:00** |
| `America/Denver` | **UTC−07:00** | **UTC−06:00** do DST |
| `America/Phoenix` | **UTC−07:00** | **UTC−07:00** |

**Múi giờ là bộ quy tắc thay đổi theo thời gian, không chỉ là offset hiện tại.** Cần biết **địa điểm và quy tắc nghiệp vụ thực** rồi mới thay alias.

### Các viết tắt khác cũng mơ hồ

`CST` có thể là **Central Standard Time** của Bắc Mỹ hoặc **China Standard Time**. Dù `ZoneId.SHORT_IDS` có `CST → America/Chicago`, nếu khách hàng ở Trung Quốc thì **`Asia/Shanghai`** mới có thể phù hợp. Tương tự, viết tắt không nên được dùng để suy ra vị trí địa lý người dùng.

**Quy tắc khuyến nghị:**

- Lịch theo địa điểm **New York**: dùng `ZoneId.of("America/New_York")`.
- Lịch theo địa điểm **Hà Nội/TP.HCM**: dùng `ZoneId.of("Asia/Ho_Chi_Minh")`.
- Lịch tại **Honolulu**: dùng `ZoneId.of("Pacific/Honolulu")`.
- Nếu hợp đồng **chỉ yêu cầu offset cố định**: dùng `ZoneOffset.of("-05:00")`, không gọi là múi giờ New York.
- Timestamp tuyệt đối: ưu tiên `Instant` hoặc biểu diễn UTC theo chuẩn của giao thức.

## 5. `TimeZone` và `ZoneId` có khác nhau khi gặp ID sai

`java.util.TimeZone` vẫn tồn tại để tương thích. Nếu truyền một ID mà JDK **không hiểu**, `TimeZone.getTimeZone(String)` có thể **trả về GMT** mà không ném lỗi. Đây là lý do không nên dùng API này như **bộ kiểm tra dữ liệu múi giờ**.

```java
import java.time.DateTimeException;
import java.time.ZoneId;
import java.util.TimeZone;

System.out.println(TimeZone.getTimeZone("No/Such_Zone").getID());
// GMT — fallback mà nhiều ứng dụng có thể không nhận ra.

try {
    ZoneId.of("No/Such_Zone");
} catch (DateTimeException expected) {
    System.out.println("Invalid ZoneId rejected");
}
```

Fragment trên nằm trong một method. `ZoneId.of` **từ chối tên vùng không hợp lệ/không có dữ liệu**, giúp fail fast ở biên API.

Nếu cần **đọc dữ liệu ba chữ còn tồn tại** trong giai đoạn chuyển đổi:

```java
String oldId = "EST";
System.out.println(ZoneId.SHORT_IDS.get(oldId));
// America/Panama trên JDK dùng TZDB 2024b+

ZoneId compatible = ZoneId.of(oldId, ZoneId.SHORT_IDS);
System.out.println(compatible); // America/Panama
```

**Đây chỉ là đường xử lý tương thích, không phải quy tắc chuẩn hóa dữ liệu mới.** Đừng đưa `SHORT_IDS` vào validation của giao thức chỉ cho phép IANA region IDs. Chọn đúng `ZoneId` theo ngữ cảnh kinh doanh, lưu lại mapping decision và test dữ liệu lịch sử.

## 6. DST gap và overlap: kiểm thử cần có trước migration

Với vùng có DST, một `LocalDateTime` không phải lúc nào cũng ánh xạ duy nhất tới một thời điểm `Instant`:

- **Gap:** `2025-03-09 02:30` tại `America/New_York` **không tồn tại**; đồng hồ chuyển từ 02:00 sang 03:00.
- **Overlap:** `2025-11-02 01:30` tại `America/New_York` **xảy ra hai lần** khi đồng hồ lùi một giờ.

`java.time.zone.ZoneRules.getValidOffsets(LocalDateTime)` giúp kiểm tra:

| Số offsets | Ý nghĩa | Ứng dụng nên làm |
| --- | --- | --- |
| **0** | Giờ local trong **gap**, không có thời điểm hợp lệ | Từ chối hoặc áp dụng gap policy được xác định trước |
| **1** | Giờ local hợp lệ, không mơ hồ | Chuyển sang `ZonedDateTime` theo offset hợp lệ |
| **2** | Giờ local thuộc **overlap**, hai offset đều có thể xảy ra | Chọn offset theo chính sách nghiệp vụ, hoặc yêu cầu người dùng xác nhận |

**Không lấy `LocalDateTime.atZone(zone)` làm bước xác thực duy nhất**: method có quy tắc xử lý gap/overlap mặc định, có thể điều chỉnh giờ mà người dùng nhập. Với đặt lịch quan trọng, validate trước bằng `ZoneRules` và lưu **`Instant` + `ZoneId` hoặc offset** theo yêu cầu nghiệp vụ.

## 7. Chương trình Java hoàn chỉnh: kiểm tra GTK và múi giờ

Tạo file **`GtkTimezoneMigrationAudit.java`**. Ví dụ:

1. In JDK, OS, trạng thái **headless**, LAF hệ thống và danh sách LAF có thể kiểm tra.
2. In ánh xạ `EST/MST/HST` từ chính `ZoneId.SHORT_IDS` ở runtime.
3. Đối chiếu offset mùa đông/mùa hè tại New York/Panama và Denver/Phoenix.
4. Minh họa `TimeZone.getTimeZone` trả GMT khi ID sai, còn `ZoneId.of` từ chối.
5. Kiểm tra **DST gap/overlap** của New York.
6. Chỉ khi nhận tham số `show-gui` và có display, mở một cửa sổ Swing để thử nghiệm giao diện, không ép GTK 2.

```java
import java.awt.GraphicsEnvironment;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.List;
import java.util.TimeZone;
import javax.swing.JButton;
import javax.swing.JFrame;
import javax.swing.SwingUtilities;
import javax.swing.UIManager;
import javax.swing.WindowConstants;

public class GtkTimezoneMigrationAudit {
    private static final Instant WINTER =
            Instant.parse("2025-01-15T12:00:00Z");
    private static final Instant SUMMER =
            Instant.parse("2025-07-15T12:00:00Z");

    private static void printZone(String name) {
        ZoneId zone = ZoneId.of(name);
        System.out.printf("%-23s winter=%s summer=%s%n",
                name,
                zone.getRules().getOffset(WINTER),
                zone.getRules().getOffset(SUMMER));
    }

    private static void auditZones() {
        System.out.println("SHORT_IDS from runtime:");
        for (String id : List.of("EST", "MST", "HST")) {
            String mapped = ZoneId.SHORT_IDS.get(id);
            System.out.println(id + " -> " + mapped);
            if (mapped != null) {
                ZoneId alias = ZoneId.of(id, ZoneId.SHORT_IDS);
                System.out.println("  resolved: " + alias.getId());
            }
        }

        printZone("America/New_York");
        printZone("America/Panama");
        printZone("America/Denver");
        printZone("America/Phoenix");
        printZone("Pacific/Honolulu");
        printZone("Asia/Ho_Chi_Minh");
        System.out.println("Fixed UTC-05:00: "
                + ZoneOffset.of("-05:00").getId());

        System.out.println("Unknown TimeZone fallback: "
                + TimeZone.getTimeZone("No/Such_Zone").getID());
        try {
            ZoneId.of("No/Such_Zone");
            throw new AssertionError("Expected invalid zone ID");
        } catch (DateTimeException expected) {
            System.out.println("Unknown ZoneId: rejected");
        }

        ZoneRules nyRules = ZoneId.of("America/New_York").getRules();
        LocalDateTime gap = LocalDateTime.of(2025, 3, 9, 2, 30);
        LocalDateTime overlap = LocalDateTime.of(2025, 11, 2, 1, 30);
        System.out.println("NY gap valid offsets: "
                + nyRules.getValidOffsets(gap).size());
        System.out.println("NY overlap valid offsets: "
                + nyRules.getValidOffsets(overlap).size());
    }

    private static void auditGui(boolean showGui) {
        boolean headless = GraphicsEnvironment.isHeadless();
        System.out.println("Headless: " + headless);
        System.out.println("Requested jdk.gtk.version: "
                + System.getProperty("jdk.gtk.version", "<unset>"));
        System.out.println("System LAF: "
                + UIManager.getSystemLookAndFeelClassName());

        for (UIManager.LookAndFeelInfo info :
                UIManager.getInstalledLookAndFeels()) {
            System.out.println("Installed LAF: "
                    + info.getName() + " / " + info.getClassName());
        }

        if (!showGui || headless) {
            System.out.println("GUI not requested/available");
            return;
        }

        SwingUtilities.invokeLater(() -> {
            try {
                UIManager.setLookAndFeel(
                        UIManager.getSystemLookAndFeelClassName());
            } catch (Exception e) {
                System.err.println("System LAF unavailable: "
                        + e.getClass().getSimpleName());
                // Giữ LookAndFeel mặc định thay vì ép GTK 2.
            }

            JFrame frame = new JFrame("JDK desktop migration smoke test");
            frame.setDefaultCloseOperation(
                    WindowConstants.DISPOSE_ON_CLOSE);
            frame.add(new JButton("Kiểm tra font / theme / focus"));
            frame.setSize(460, 140);
            frame.setLocationRelativeTo(null);
            frame.setVisible(true);
        });
    }

    public static void main(String[] args) {
        System.out.println("JDK: " + Runtime.version());
        System.out.println("OS: " + System.getProperty("os.name"));
        auditZones();
        auditGui(args.length > 0 && "show-gui".equals(args[0]));
    }
}
```

### Biên dịch và chạy với JDK 24

```bash
java -version
javac -version
javac --release 24 GtkTimezoneMigrationAudit.java

# Kiểm tra dữ liệu và LAF metadata, không cần display:
java -Djava.awt.headless=true GtkTimezoneMigrationAudit
```

**Không cần `--enable-preview` hoặc `--add-modules`**: chương trình sử dụng `java.time`, AWT và Swing chuẩn. Để kiểm tra **GTK 3 thật** trên **Linux desktop có display**, chạy:

```bash
java GtkTimezoneMigrationAudit show-gui
```

Ở PowerShell, dùng từng lệnh trên một dòng. Trên Windows/macOS, phần audit múi giờ vẫn có ích nhưng GUI được mở bằng LAF của **hệ điều hành ấy**, không chứng minh GTK 3 Linux.

### Một số dòng đầu ra kỳ vọng trên JDK 24 / TZDB 2024b+

```text
EST -> America/Panama
MST -> America/Phoenix
HST -> Pacific/Honolulu
America/New_York        winter=-05:00 summer=-04:00
America/Panama          winter=-05:00 summer=-05:00
America/Denver          winter=-07:00 summer=-06:00
America/Phoenix         winter=-07:00 summer=-07:00
Unknown TimeZone fallback: GMT
Unknown ZoneId: rejected
NY gap valid offsets: 0
NY overlap valid offsets: 2
```

**Đây là kỳ vọng theo dữ liệu và quy tắc DST năm 2025, không phải log đã đo từ máy thật.** Bản JDK/vendor, TZDB, `Headless` và danh sách LAF có thể khác. Các dòng cho `Pacific/Honolulu` và `Asia/Ho_Chi_Minh` vẫn được in nhưng không bắt buộc có vị trí giống hệt mẫu.

**Đặc biệt:** `getInstalledLookAndFeels()` **không chứng minh** backend GTK 3 đã nạp thành công; phải thật sự mở GUI trên Linux desktop và kiểm tra hiển thị, focus/IME, accessibility, các lỗi native ở stderr.

## 8. Chuyển từ alias cũ sang dữ liệu giờ theo đúng mục đích

### 8.1. Định nghĩa khác nhau của `Instant` và `LocalDateTime`

`Instant` là **một thời điểm tuyệt đối** trên trục UTC; `LocalDateTime` là ngày giờ địa phương **không kèm múi giờ/offset**; `ZonedDateTime` kết hợp ngày giờ với vùng/quy tắc vùng.

Đoạn mã sau dùng **vùng địa lý** cho lịch New York:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant storedUtc = Instant.parse("2025-07-15T12:00:00Z");
ZoneId userZone = ZoneId.of("America/New_York");
ZonedDateTime local = storedUtc.atZone(userZone);
System.out.println(local.getOffset()); // -04:00
```

Đây là fragment trong một method. **Không** lưu duy nhất `"EST"` hoặc `"-05:00"` rồi dùng cho lịch 09:00 lặp lại mỗi ngày tại New York: khi vào mùa hè, offset đổi sang `-04:00`.

**Nguyên tắc lưu trữ:**

- Event đã xảy ra: lưu `Instant`/UTC và metadata múi giờ nếu cần hiển thị theo bối cảnh.
- Lịch lặp theo **giờ địa phương**: lưu **`LocalDateTime/LocalTime` cùng `ZoneId` IANA**, quy tắc recurrence và policy cho gap/overlap.
- Hợp đồng chỉ yêu cầu offset: sử dụng `ZoneOffset` hoặc `OffsetDateTime`, không giả danh một thành phố.
- Khi truyền qua nhiều service: chuẩn hóa timezone ID, tránh mặc định `user.timezone` của từng process khác nhau.

**Đặc biệt khi chuyển dữ liệu lịch sử:** nếu bản ghi đã lưu một `Instant` chính xác, **không được tính lại hay dịch chuyển thời điểm đó** chỉ vì alias timezone thay đổi. Chỉ sửa **metadata vùng và logic diễn giải thời gian địa phương** theo kết quả rà soát nghiệp vụ; luôn giữ dữ liệu gốc/audit trail để đối chiếu.

### 8.2. Bảng quyết định mapping có ý nghĩa nghiệp vụ

| Dữ liệu cũ | Điều phải xác minh | Giá trị mới có thể đúng |
| --- | --- | --- |
| `EST` cho lịch ở New York | Có theo DST của New York không? | `America/New_York` |
| `EST` với hợp đồng UTC−05:00 cố định | Có thực sự không theo mùa không? | `ZoneOffset.of("-05:00")` |
| `MST` cho Denver | Có theo giờ mùa hè tại Denver không? | `America/Denver` |
| `MST` cho Phoenix | Địa điểm thật là Phoenix? | `America/Phoenix` |
| `HST` cho Honolulu | Thật sự là lịch tại Hawaii? | `Pacific/Honolulu` |
| `CST` cho khách Trung Quốc | Ý định là China Standard Time? | `Asia/Shanghai` |
| `VST` cho Việt Nam | Lịch theo địa phương Việt Nam? | `Asia/Ho_Chi_Minh` |
| ID trống, typo hoặc nguồn gốc chưa biết | Có dữ liệu địa điểm/audit log đáng tin? | **Đánh dấu cần xử lý**, không tự mặc định thành GMT |

**Không thay chuỗi `EST` bằng `America/Panama` trong mọi bảng dữ liệu** chỉ vì `SHORT_IDS` trả về như vậy. Legacy alias có thể là mã trong **văn bản tự do, tên sản phẩm hoặc dữ liệu không phải timezone**, và khi đúng là timezone vẫn có thể mang nhiều nghĩa.

### 8.3. Xóa cấu hình không còn hiệu lực

Trong Java 24+, loại bỏ hai hệ cấu hình legacy:

```bash
# Không giữ các cờ sau:
# -Djdk.gtk.version=2
# -Djdk.gtk.version=2.2
# -Dsun.timezone.ids.oldmapping=true

# Ví dụ cấu hình timezone mặc định khi ứng dụng thực sự cần:
java -Duser.timezone=Asia/Ho_Chi_Minh -jar app.jar
```

`-Duser.timezone=Asia/Ho_Chi_Minh` là cấu hình mặc định **cấp process**, không thay `ZoneId` của từng khách hàng. Ứng dụng phục vụ nhiều quốc gia nên truyền timezone tường minh theo request/record.

## 9. Quy trình nâng cấp có kiểm soát

### Bước 1 — Kiểm kê

Ghi nhận **JDK vendor/build**, OS, desktop, launch scripts và những dependency native. Tìm `jdk.gtk.version=2`/`2.2` và `sun.timezone.ids.oldmapping`. Kiểm tra các trường dữ liệu **thật sự là timezone**: `user.timezone`, `ZoneId.SHORT_IDS`, `TimeZone.getTimeZone`, `Calendar`, `SimpleDateFormat`, `DateTimeFormatter`, DB columns, JSON API payloads.

### Bước 2 — Xác định nguồn chân lý của timezone

Đối với lịch, hỏi **địa điểm/ngữ cảnh nghiệp vụ** là gì, có yêu cầu DST không, timestamp cũ là UTC hay local. Xác định trường hợp **không thể tự suy ra** từ EST/MST/HST, lập kế hoạch xác nhận hoặc xử lý thủ công có audit trail.

### Bước 3 — Thay mã và chuẩn hóa schema

Chuyển business logic sang **`java.time`**. Dùng `ZoneId.of(regionId)` để validate; với alias cũ chỉ dùng `ZoneId.of(alias, SHORT_IDS)` trong bước **đọc dữ liệu migration đã kiểm soát**, không là policy mặc định. Version hóa dữ liệu đã convert và tránh mất dấu vùng/offset ban đầu khi cần rollback.

### Bước 4 — Kiểm thử Swing trên desktop Linux

Chạy trên **distro, GTK 3, display server, font, DPI** thực tế. Kiểm tra dialogs, menu, popup, focus order, input method (đặc biệt Unicode tiếng Việt), file chooser, accessibility và fallback LAF. Đừng lấy container headless làm bằng chứng UI production đúng.

### Bước 5 — Kiểm thử ngày giờ, TZDB và locale

Kiểm tra **mùa đông/mùa hè**, **DST gap/overlap**, ngày lịch sử, ID không hợp lệ và alias mơ hồ. JDK 24 cũng cập nhật **CLDR 46**; cách hiển thị tên múi giờ và format bản địa hóa có thể đổi, dù `Instant` không đổi. Không so sánh chuỗi zone display name như thể đó là IANA ID.

### Bước 6 — Triển khai canary và rollback

Theo dõi GUI crashes, lỗi khởi tạo LAF, `DateTimeException`, sai lệch giờ hẹn, dữ liệu còn alias và sự khác biệt giữa services chạy nhiều JDK/TZDB versions. Khi có regression, **không đảo ngược schema một cách mù quáng**: khôi phục theo audit log/bản ghi nguồn và xử lý policy một cách có kiểm soát.

## 10. Ma trận kiểm thử từ JDK cũ lên Java 24+

| Bài thử | Môi trường | Kỳ vọng |
| --- | --- | --- |
| Swing GTK 3 GUI | JDK 24+ / Linux desktop thực | UI hoạt động; không cần GTK 2 của JDK |
| `-Djdk.gtk.version=2` | JDK 24+ / Swing GTK LAF | Cờ không còn làm JVM chọn GTK 2 |
| Audit GUI headless | `-Djava.awt.headless=true` | Không tạo `JFrame`; audit timezone vẫn hoạt động |
| `-Dsun.timezone.ids.oldmapping=true` | JDK 24+ | Thuộc tính **không có tác dụng** |
| `ZoneId.SHORT_IDS.get("EST")` | JDK có TZDB 2024b+ | `America/Panama` |
| `ZoneId.SHORT_IDS.get("MST")` | JDK có TZDB 2024b+ | `America/Phoenix` |
| `ZoneId.SHORT_IDS.get("HST")` | JDK có TZDB 2024b+ | `Pacific/Honolulu` |
| New York mùa hè | `2025-07-15` / TZDB hiện hành | `-04:00`; Panama `-05:00` |
| Denver mùa hè | `2025-07-15` / TZDB hiện hành | `-06:00`; Phoenix `-07:00` |
| New York gap | `2025-03-09 02:30` | `getValidOffsets` trả **0** |
| New York overlap | `2025-11-02 01:30` | `getValidOffsets` trả **2** |
| ID sai | `TimeZone.getTimeZone` vs `ZoneId.of` | Legacy fallback **GMT**; hiện đại ném `DateTimeException` |
| Nhiều JVM khác TZDB | Staging/production | Quy tắc mapping, serialization và lịch vẫn theo hợp đồng đã test |

**Đây là các trường hợp cần thực thi trên chính JVM/distro/TZDB của sản phẩm**, không phải số liệu benchmark đã đo. Nếu một bản cập nhật JDK cũ đã mang TZDB 2024b, nó có thể thấy mapping mới trước Java 24.

## 11. Lỗi thường gặp khi migration

| Triệu chứng/hiểu nhầm | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| “Java 24 xóa Swing.” | Chỉ **backend GTK 2** trong JDK bị loại bỏ | Swing vẫn hoạt động; thử GTK 3 hoặc LAF phù hợp |
| Có `jdk.gtk.version=2` nhưng giao diện khác bản cũ | Cờ này **bị bỏ qua** trong JDK 24+ | Gỡ cờ, kiểm thử theme/font/layout GTK 3 |
| Swing không mở trong container | Thiếu display hoặc headless, không nhất thiết là lỗi GTK | Kiểm tra `GraphicsEnvironment.isHeadless()` |
| GTK LAF không tải được | Thiếu GTK 3/native dependencies hoặc môi trường desktop | Fallback LAF, kiểm tra OS và log nạp native |
| Server Java vẫn chạy dù không cài GTK | Không sử dụng Swing GTK LAF | Không cài GTK chỉ vì JVM có module `java.desktop` |
| “EST/MST/HST bị xóa hoàn toàn.” | Bỏ **oldmapping** chứ không xóa mọi alias | Chuẩn hóa vùng IANA; biết API legacy vẫn tồn tại |
| `sun.timezone.ids.oldmapping=true` không sửa lỗi | Thuộc tính đã **vô hiệu** | Sửa dữ liệu/timezone ID, không thêm JVM flag |
| Lịch New York sai vào mùa hè khi dùng EST | Đã chọn `America/Panama` hoặc `-05:00` thay vì vùng New York | Dùng `America/New_York` cho lịch New York |
| Lịch Denver sai khi dùng MST | Chọn Phoenix không DST thay vì Denver | Dùng `America/Denver` theo nghiệp vụ |
| `TimeZone.getTimeZone("Typo/Zone")` không ném | Legacy API fallback GMT | Validate bằng `ZoneId.of`, log ID sai |
| Event giờ local bị nhảy/nhân đôi vào DST | **Gap** hoặc **overlap** của vùng địa lý | Validate `ZoneRules.getValidOffsets` trước chuyển |
| Hiển thị zone name thay đổi giữa JDK | TZDB/CLDR cập nhật labels | So theo offset/ID/ngữ nghĩa, test locale |
| `-Duser.timezone=EST` áp cho mọi người dùng | Một process default không phản ánh nhiều vùng khách hàng | Lưu `ZoneId` cho từng user/record |
| Các dịch vụ hiểu alias khác nhau | Chạy JDK/TZDB khác nhau hoặc default không thống nhất | Chuẩn hóa hợp đồng giao tiếp, migration theo version |

## 12. Bài tập vận dụng

1. **GTK:** JDK 24 chạy `-Djdk.gtk.version=2` trên Linux có còn load GTK 2 của JDK không? **Không**; cờ đã mất tác dụng, backend JDK còn GTK 3.
2. **Phạm vi:** Dịch vụ Java HTTP headless có cần GTK 3 chỉ vì Java 24 bỏ GTK 2? **Không**, nếu không dùng GUI.
3. **Múi giờ cũ:** `-Dsun.timezone.ids.oldmapping=true` còn khôi phục cách JDK 1.1 xử lý `EST` không? **Không**.
4. **Ba mapping:** TZDB 2024b+ ánh xạ `EST/MST/HST` tới đâu? **`America/Panama`, `America/Phoenix`, `Pacific/Honolulu`**.
5. **Đặt lịch:** Muốn 09:00 hằng ngày tại New York, dùng `America/Panama` hay `America/New_York`? **America/New_York** vì cần DST.
6. **Tính đúng đắn:** `LocalDateTime` có luôn tương ứng đúng một `Instant` không? **Không** khi gặp gap/overlap.
7. **Parsing:** `TimeZone.getTimeZone` với ID không tồn tại có nhất thiết ném exception không? **Không**; có thể trả GMT.
8. **Đồng bộ:** Hai services có cùng source nhưng khác TZDB có thể hiển thị/đổi offset khác nhau cho lịch sử không? **Có**; phải kiểm soát dữ liệu và kiểm thử.
9. **Rollback:** Có nên dùng `SHORT_IDS` để thay hàng loạt `EST` bằng `America/Panama`? **Không**; phải xác nhận ngữ nghĩa từng loại lịch và vị trí.

### Checklist triển khai

- [ ] Xác nhận JDK vendor/build, OS, desktop/headless và phiên bản TZDB của runtime thực.
- [ ] Xóa `-Djdk.gtk.version=2/2.2` khỏi startup Java 24+.
- [ ] Kiểm thử Swing GTK 3 trên desktop Linux thật khi ứng dụng có UI.
- [ ] Không cố cài lại backend GTK 2 vào JDK hoặc ép class LAF để né removal.
- [ ] Loại `sun.timezone.ids.oldmapping` khỏi các launch scripts và configuration templates.
- [ ] Kiểm kê timezone aliases **đúng trường dữ liệu**, xác minh ý nghĩa nghiệp vụ.
- [ ] Dùng **`ZoneId` IANA** cho vùng địa lý; **`ZoneOffset`** khi cần fixed offset.
- [ ] Dùng **`Instant`** cho timestamp tuyệt đối, lưu vùng cho lịch lặp địa phương.
- [ ] Test mùa đông/hè, **gap/overlap**, timestamps lịch sử và ID không hợp lệ.
- [ ] Không coi `TimeZone.getTimeZone` fallback GMT là validation thành công.
- [ ] Kiểm tra CLDR/locale, khả năng giao tiếp giữa services dùng JDK/TZDB khác bản.
- [ ] Ghi audit log, rollback policy và chạy trên JDK còn nhận cập nhật bảo mật.

## Tài liệu chính thức và còn áp dụng

1. [Oracle — Consolidated JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **JDK-8329471** bỏ GTK 2 của `java.desktop`, **JDK-8340477** bỏ `sun.timezone.ids.oldmapping`, **JDK-8340138** về TZDB 2024b và `ZoneId.SHORT_IDS`.
2. [Oracle — JDK 24 Migration Guide: Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-and-components.html): liệt kê hai thay đổi GTK 2 và múi giờ kiểu JDK 1.1 trong Java 24.
3. [Oracle — JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html): các thay đổi từ JDK 24 tiếp tục liên quan khi nâng lên bản mới hơn.
4. [Oracle — Java SE 24 `ZoneId`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/ZoneId.html): `ZoneId.SHORT_IDS` và cách parse/validate IANA region IDs.
5. [Oracle — Java SE 24 `TimeZone`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/TimeZone.html): legacy three-letter aliases, `TimeZone.getTimeZone` fallback GMT khi ID không hợp lệ.
6. [Oracle — Java SE 24 `ZoneRules`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/zone/ZoneRules.html): `getValidOffsets` để phân biệt DST gap/overlap.
7. [Oracle — Java SE 24 `UIManager`](https://docs.oracle.com/en/java/javase/24/docs/api/java.desktop/javax/swing/UIManager.html): quản lý/kiểm tra Swing Look and Feel.
8. [Oracle — Java SE 24 `GraphicsEnvironment`](https://docs.oracle.com/en/java/javase/24/docs/api/java.desktop/java/awt/GraphicsEnvironment.html): `isHeadless()` và điều kiện tạo GUI.
9. [Oracle — Java SE 24 `Instant`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/Instant.html) và [`ZonedDateTime`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/ZonedDateTime.html): timestamp tuyệt đối và giờ địa phương theo vùng.
10. [IANA — Time Zone Database](https://www.iana.org/time-zones): nguồn quy tắc timezone có thể thay đổi giữa các bản cập nhật.
