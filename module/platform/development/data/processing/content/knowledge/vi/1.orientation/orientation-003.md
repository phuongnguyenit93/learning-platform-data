# Các thuật ngữ: bản ghi, tập dữ liệu, sự kiện, công đoạn và luồng xử lý

> **Chương:** Định hướng  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Gọi đúng tên từng thành phần của một hệ thống xử lý dữ liệu trước khi thiết kế pipeline.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa và phân biệt **bản ghi (record)**, **tập dữ liệu (dataset)**, **sự kiện (event)**, **công đoạn xử lý (processing stage)** và **luồng xử lý (processing pipeline)**.
2. Mô tả quan hệ giữa sự kiện, bản ghi, tập dữ liệu và các phép biến đổi trong pipeline.
3. Đọc một sơ đồ pipeline, xác định nguồn, nơi nhận kết quả, khóa xử lý và các nhánh dữ liệu lỗi.
4. Biểu diễn một pipeline nhỏ bằng Java Collections và Stream API.
5. Nhận ra vấn đề về trạng thái, thời gian, tải và lỗi khi chuyển từ batch sang streaming hoặc xử lý phân tán.

## 1. Bức tranh tổng thể

Giả sử tòa nhà có nhiều cảm biến gửi nhiệt độ về hệ thống. Ban quản lý muốn biết **nhiệt độ trung bình theo phòng** để theo dõi điều hòa.

Khi cảm biến gửi thông tin **“S-01 đo được 30,0°C lúc 09:01”**, hệ thống ghi nhận **một sự kiện** dưới dạng **một bản ghi** gồm các trường như mã sự kiện, mã cảm biến, thời điểm đo và nhiệt độ. Nhiều bản ghi tạo thành **tập dữ liệu**. Hệ thống thực hiện các **công đoạn** chuẩn hóa mã, kiểm tra giá trị, loại trùng, ghép thông tin phòng rồi tổng hợp. Các công đoạn kết nối với nhau thành **luồng xử lý**.

~~~mermaid
flowchart LR
    A["Sự kiện đo nhiệt độ"] --> B["Bản ghi đầu vào"]
    B --> C["Nguồn dữ liệu"]
    C --> D["Chuẩn hóa và kiểm tra"]
    D --> E["Loại trùng"]
    E --> F["Join với danh mục cảm biến"]
    F --> G["Gom nhóm và tổng hợp"]
    G --> H["Nhiệt độ trung bình theo phòng"]
    D -->|Không hợp lệ| X["Ghi nhận / cách ly lỗi"]
    F -->|Không tìm thấy mã| X
~~~

Sơ đồ là một pipeline cụ thể. Để đọc, triển khai hoặc kiểm thử nó, ta cần hiểu đúng vai trò của từng thuật ngữ.

## 2. Bản ghi (record): một đơn vị dữ liệu có cấu trúc

**Bản ghi (record)** là một đơn vị dữ liệu mô tả đối tượng, trạng thái hoặc thông tin cụ thể thông qua các **trường (field)**. Mỗi trường có tên, kiểu dữ liệu và ý nghĩa.

Ví dụ bản ghi đo nhiệt độ:

~~~json
{
  "eventId": "EV-001",
  "sensorId": "S-01",
  "eventTime": "2026-11-01T09:01:00Z",
  "temperatureC": 30.0
}
~~~

| Trường | Kiểu dữ liệu | Ý nghĩa |
| --- | --- | --- |
| `eventId` | Chuỗi | Mã định danh một sự kiện đo |
| `sensorId` | Chuỗi | Mã cảm biến phát sinh phép đo |
| `eventTime` | Thời điểm | Khi phép đo thực sự xảy ra |
| `temperatureC` | Số | Nhiệt độ theo độ C |

**Lược đồ (schema)** mô tả các trường, kiểu và ràng buộc của bản ghi. Trong ví dụ này, hệ thống có thể yêu cầu `eventId` không rỗng, `eventTime` hợp lệ và nhiệt độ ở khoảng phù hợp với loại cảm biến.

Bản ghi có thể là một hàng trong bảng SQL, một đối tượng JSON, một dòng CSV đã được phân tích hoặc một đối tượng Java. **Bản ghi không nhất thiết là sự kiện:** hàng danh mục *“S-01 thuộc PHONG_A”* mô tả thông tin tham chiếu, chứ không khẳng định một sự kiện vừa xảy ra.

### Phân biệt các khóa

- `eventId` nhận diện **một sự kiện đo**; hai bản ghi có cùng `eventId` có thể là việc gửi lại cùng sự kiện.
- `sensorId` nhận diện **một cảm biến**; một cảm biến có thể phát sinh hàng triệu sự kiện.
- `roomId` (được bổ sung sau bước join) là **khóa gom nhóm** khi tính nhiệt độ trung bình theo phòng.

Ba khóa có ba mục đích khác nhau. Nếu nhầm `sensorId` thành khóa loại trùng, pipeline sẽ bỏ gần hết các lần đo của từng cảm biến.

## 3. Tập dữ liệu (dataset): tập hợp dữ liệu trong một phạm vi

**Tập dữ liệu (dataset)** là tập hợp các đơn vị dữ liệu liên quan, được tổ chức để lưu trữ, trao đổi hoặc xử lý. Dataset có thể ở dạng bảng, tệp, dữ liệu trong bộ nhớ hoặc kết quả một truy vấn. Phạm vi và thời điểm quan sát dữ liệu cần được xác định rõ.

Ví dụ: ta lấy năm bản ghi cảm biến làm **dataset đầu vào** của một lần xử lý:

| `eventId` | `sensorId` | `eventTime` (UTC) | `temperatureC` | Ghi chú |
| --- | --- | --- | ---: | --- |
| EV-001 | ` S-01 ` | 09:01 | 30.0 | Mã có khoảng trắng cần chuẩn hóa |
| EV-002 | S-02 | 09:02 | 24.0 | Hợp lệ |
| EV-003 | S-01 | 09:03 | 32.0 | Hợp lệ |
| EV-004 | S-99 | 09:04 | 29.0 | Không có trong danh mục cảm biến |
| EV-002 | S-02 | 09:02 | 24.0 | Bản ghi gửi lại của EV-002 |

Sau mỗi công đoạn, một **dataset trung gian** có thể được tạo ra: tập bản ghi đã chuẩn hóa, tập bản ghi hợp lệ hoặc tập bản ghi đã gắn mã phòng.

| Thuộc tính dataset | Câu hỏi cần trả lời |
| --- | --- |
| **Schema** | Có những trường nào, kiểu gì, trường nào có thể thiếu? |
| **Phạm vi** | Dữ liệu thuộc ngày nào, phòng nào hoặc phiên bản nào? |
| **Khóa** | Trường nào định danh, nối nguồn hay gom nhóm? |
| **Chất lượng** | Có bản ghi trùng, null, sai định dạng hoặc thiếu tham chiếu không? |
| **Nguồn gốc** | Dữ liệu từ đâu, nhận và cập nhật khi nào? |
| **Đơn vị** | Nhiệt độ là °C hay °F, số tiền là VND hay USD? |

Trong Java, `List<Reading>` có thể biểu diễn một dataset hữu hạn; `Map<String, String>` có thể biểu diễn một dataset tra cứu. Dataset không nhất thiết là một tệp vật lý hay một bảng SQL duy nhất.

**Dataset và luồng sự kiện không đồng nghĩa.** Dataset thường được xem là tập dữ liệu theo một phạm vi hoặc thời điểm; một nguồn streaming có thể tiếp tục phát sinh bản ghi **chưa biết trước điểm kết thúc**. Ta vẫn có thể tạo các dataset hữu hạn từ những khoảng thời gian hoặc cửa sổ của luồng sự kiện đó.

## 4. Sự kiện (event): thông tin về điều đã xảy ra

**Sự kiện (event)** biểu thị một điều đã xảy ra, thường gắn với thời điểm và đối tượng phát sinh. Ví dụ:

- Cảm biến S-01 đo nhiệt độ 30°C lúc 09:01.
- Đơn hàng O-100 được tạo lúc 10:15.
- Người dùng nhấn nút thanh toán lúc 10:16.
- Yêu cầu hủy đơn được tiếp nhận lúc 10:17.

Sự kiện thường được **biểu diễn thành bản ghi sự kiện**. Tuy nhiên:

> **Sự kiện** nói về điều đã xảy ra; **bản ghi** là cách hệ thống biểu diễn và lưu trữ thông tin về điều đó.

Một sự kiện có thể được gửi qua mạng nhiều lần và tạo thành nhiều bản ghi đầu vào. Ngược lại, bản ghi tổng hợp *“nhiệt độ trung bình PHONG_A = 31°C”* là kết quả tính toán, không nhất thiết là một sự kiện đo từ cảm biến.

### Ba loại thời điểm thường gặp

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện thực sự xảy ra | Cảm biến đo lúc 09:01 |
| **Ingestion time** | Thời điểm hệ thống nhận sự kiện | Máy chủ nhận lúc 09:01:03 |
| **Processing time** | Thời điểm chương trình xử lý sự kiện | Pipeline xử lý lúc 09:01:05 |

Chúng **không nhất thiết trùng nhau**. Khi mạng mất kết nối, phép đo lúc 09:01 có thể chỉ được nhận lúc 09:08. Nếu tính báo cáo theo thời gian đo, pipeline phải có quy tắc đối với **sự kiện đến muộn**.

### Phân biệt sự kiện, lệnh và trạng thái

- **Lệnh (command)** diễn đạt yêu cầu hành động: *“Hãy bật điều hòa phòng A.”*
- **Sự kiện (event)** ghi nhận điều đã xảy ra: *“Điều hòa phòng A đã bật.”*
- **Trạng thái (state)** mô tả hoặc lưu tình hình hiện tại: *“Điều hòa phòng A đang bật.”*

Lệnh có thể thất bại và không tạo sự kiện thành công. Trạng thái có thể được cập nhật từ nhiều sự kiện; ba khái niệm có quan hệ nhưng không thay thế nhau.

## 5. Công đoạn xử lý (processing stage): một bước có trách nhiệm riêng

**Công đoạn xử lý (processing stage)** là một bước nhận dữ liệu đầu vào, thực hiện một nhiệm vụ đã định rồi chuyển dữ liệu hoặc kết quả đến công đoạn tiếp theo. Một công đoạn có thể có nhiều đầu vào và nhiều đầu ra.

| Công đoạn | Đầu vào | Nhiệm vụ | Đầu ra |
| --- | --- | --- | --- |
| **Chuẩn hóa** | Bản ghi gốc | Cắt khoảng trắng, chuẩn mã cảm biến | Bản ghi đồng nhất |
| **Kiểm tra / lọc** | Bản ghi chuẩn hóa | Kiểm tra khóa, giá trị và điều kiện | Bản ghi hợp lệ; bản ghi lỗi |
| **Loại trùng** | Bản ghi hợp lệ | Chỉ tính một lần mỗi `eventId` | Sự kiện duy nhất |
| **Join** | Sự kiện + danh mục cảm biến | Bổ sung `roomId` theo `sensorId` | Bản ghi đã biết phòng |
| **Gom nhóm** | Bản ghi có `roomId` | Tập hợp các phép đo cùng phòng | Nhóm theo phòng |
| **Tổng hợp** | Các nhóm | Đếm và tính trung bình | Chỉ số theo phòng |
| **Ghi kết quả** | Chỉ số theo phòng | Lưu hoặc xuất kết quả | Bảng chỉ số / dashboard |

Một phép `map` hoặc `filter` trong Java có thể hiện thực một phần việc của stage. Nhưng **stage ở mức thiết kế không bắt buộc tương ứng một dòng mã, một hàm hay một máy chủ**. Một stage có thể gộp nhiều phép toán, chạy song song hoặc tách nhiều nhánh.

### Stateless và stateful

- **Stateless (không trạng thái):** xử lý từng bản ghi dựa trên dữ liệu của chính nó cùng quy tắc cố định, ví dụ xóa khoảng trắng trong `sensorId`.
- **Stateful (có trạng thái):** phải nhớ thông tin từ bản ghi trước hoặc dữ liệu bên ngoài, ví dụ loại trùng theo `eventId`, đếm số lần đo theo phòng hay tính trung bình trong cửa sổ thời gian.

Join với một `Map` danh mục cố định có thể được triển khai như tra cứu cho từng bản ghi. Khi danh mục thay đổi theo thời gian, phải quy định sử dụng phiên bản danh mục nào, để kết quả có thể kiểm chứng và tái lập.

## 6. Luồng xử lý (processing pipeline): đường đi từ nguồn đến kết quả

**Luồng xử lý (processing pipeline)** là tập hợp các công đoạn kết nối với nhau theo đường đi dữ liệu, từ **nguồn (source)** đến **đích nhận kết quả (sink)**, nhằm giải quyết một mục tiêu xử lý xác định.

Một pipeline cần trả lời những câu hỏi:

1. **Nguồn vào là gì?** Tệp, bảng dữ liệu, API, hàng đợi thông điệp hay luồng sự kiện?
2. **Mỗi công đoạn làm gì?** Chuẩn hóa, lọc, biến đổi, join, nhóm, tổng hợp?
3. **Dữ liệu đi đâu?** Bản ghi hợp lệ, bản ghi lỗi, trường hợp thiếu tham chiếu?
4. **Kết quả ghi ở đâu?** Bảng số liệu, tệp, dịch vụ API hay hệ thống cảnh báo?
5. **Kiểm chứng ra sao?** Schema, số lượng, trùng lặp, công thức, độ trễ?

Pipeline thường được vẽ thành một chuỗi bước, nhưng cũng có thể **rẽ nhánh, hợp nhánh hoặc có nhiều nguồn**. Join là ví dụ về công đoạn cần hai nguồn:

~~~mermaid
flowchart TD
    A["Nguồn sự kiện cảm biến"] --> B["Chuẩn hóa"]
    B --> C{"Dữ liệu hợp lệ?"}
    C -->|Không| X["Bản ghi lỗi / quarantine"]
    C -->|Có| D["Loại trùng theo eventId"]
    E["Dataset danh mục cảm biến"] --> F["Join theo sensorId"]
    D --> F
    F --> G["Gom nhóm theo roomId"]
    G --> H["Tính số đo và trung bình"]
    H --> I["Sink: bảng chỉ số theo phòng"]
~~~

**Pipeline** là toàn bộ tổ chức các công đoạn; **stage** là một bước có nhiệm vụ riêng. **Data flow** mô tả đường dữ liệu di chuyển giữa chúng. **Event stream** là nguồn sự kiện có thể đến liên tục. Các nghĩa của từ “luồng” có liên hệ nhưng không đồng nhất.

## 7. Java 17: liên kết năm thuật ngữ trong một ví dụ

Đoạn mã sau mô phỏng **batch hữu hạn** gồm năm bản ghi sự kiện cảm biến. Stage lọc chỉ chấp nhận nhiệt độ từ -40°C đến 100°C (giả định của bài) và mã cảm biến đã có trong danh mục. Sự kiện có `eventId` lặp lại chỉ được tính một lần; sau đó join mã phòng và tính trung bình.

**Danh mục cảm biến:**

| `sensorId` | `roomId` |
| --- | --- |
| S-01 | PHONG_A |
| S-02 | PHONG_B |

Lưu mã thành tệp **ProcessingTermsDemo.java**:

~~~java
import java.time.Instant;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ProcessingTermsDemo {
    // Record: cau truc mot ban ghi su kien do nhiet do.
    record Reading(String eventId, String sensorId,
                   Instant eventTime, double temperatureC) {}

    public static void main(String[] args) {
        // Dataset tra cuu: sensorId -> roomId.
        Map<String, String> roomBySensor = Map.of(
            "S-01", "PHONG_A",
            "S-02", "PHONG_B"
        );

        // Dataset dau vao: 5 ban ghi, gom mot ban ghi thieu tham chieu
        // va mot ban ghi gui lai cua su kien EV-002.
        List<Reading> input = List.of(
            new Reading("EV-001", " S-01 ",
                Instant.parse("2026-11-01T09:01:00Z"), 30.0),
            new Reading("EV-002", "S-02",
                Instant.parse("2026-11-01T09:02:00Z"), 24.0),
            new Reading("EV-003", "S-01",
                Instant.parse("2026-11-01T09:03:00Z"), 32.0),
            new Reading("EV-004", "S-99",
                Instant.parse("2026-11-01T09:04:00Z"), 29.0),
            new Reading("EV-002", "S-02",
                Instant.parse("2026-11-01T09:02:00Z"), 24.0)
        );

        // Stage 1, 2: chuan hoa va loc ban ghi.
        List<Reading> valid = input.stream()
            .map(e -> new Reading(
                e.eventId().trim().toUpperCase(Locale.ROOT),
                e.sensorId().trim().toUpperCase(Locale.ROOT),
                e.eventTime(),
                e.temperatureC()
            ))
            .filter(e -> !e.eventId().isBlank()
                && e.eventTime() != null
                && Double.isFinite(e.temperatureC())
                && e.temperatureC() >= -40.0
                && e.temperatureC() <= 100.0
                && roomBySensor.containsKey(e.sensorId()))
            .toList();

        // Stage 3: loai trung theo eventId.
        Map<String, Reading> unique = valid.stream()
            .collect(Collectors.toMap(
                Reading::eventId,
                Function.identity(),
                (first, repeated) -> first,
                LinkedHashMap::new
            ));

        // Stage 4-6: join roomId, group va aggregate (trung binh).
        Map<String, Double> avgByRoom = unique.values().stream()
            .collect(Collectors.groupingBy(
                e -> roomBySensor.get(e.sensorId()),
                TreeMap::new,
                Collectors.averagingDouble(Reading::temperatureC)
            ));

        // Sink minh hoa: in ket qua.
        avgByRoom.forEach((room, avg) ->
            System.out.printf(Locale.ROOT, "%s: %.1f C%n", room, avg)
        );
        System.out.println("Unique valid events: " + unique.size());
    }
}
~~~

Chạy ví dụ:

~~~bash
javac ProcessingTermsDemo.java
java ProcessingTermsDemo
~~~

Kết quả mong đợi:

~~~text
PHONG_A: 31.0 C
PHONG_B: 24.0 C
Unique valid events: 3
~~~

**Liên hệ thuật ngữ với mã nguồn:**

| Thuật ngữ | Biểu hiện trong chương trình |
| --- | --- |
| **Record** | Mỗi đối tượng `Reading` có bốn trường |
| **Dataset** | `input`, `valid`, `unique.values()` và `roomBySensor` |
| **Event** | Mỗi lần cảm biến thực sự đo; EV-002 bị gửi lại nhưng vẫn là cùng một sự kiện |
| **Stage** | Chuẩn hóa/lọc; loại trùng; join/gom nhóm/tổng hợp |
| **Pipeline** | Đường dữ liệu từ `input` qua các công đoạn tới kết quả in ra |

Ở đây, `input.stream()` là **Java Stream API** để duyệt và biến đổi dữ liệu của một `List` trong một lượt chạy. Nó **không tự biến chương trình thành hệ thống streaming liên tục**, cũng không tự cung cấp lưu trạng thái bền vững, checkpoint, chạy phân tán hay backpressure.

**Giới hạn của ví dụ:** Các chuỗi đầu vào được giả định không null; hệ thống thực cần kiểm tra null trước `trim()`. Hai bản ghi trùng `eventId` nhưng có nội dung khác nhau phải được phát hiện và giải quyết theo quy tắc. Cần lưu bản ghi bị loại kèm lý do thay vì bỏ qua im lặng. Việc giữ `unique` trong bộ nhớ chỉ loại trùng trong một lần chạy, không bảo đảm không tính lại dữ liệu khi chương trình khởi động lại.

## 8. Khi xử lý theo batch, streaming và phân tán

Các thuật ngữ nền tảng vẫn giữ nguyên; khác biệt nằm ở cách các nguồn, stage và trạng thái được triển khai:

| Khía cạnh | Batch trên tập hữu hạn | Streaming liên tục | Xử lý phân tán |
| --- | --- | --- | --- |
| **Bản ghi / sự kiện** | Đọc nhiều bản ghi theo một đợt | Nhận bản ghi sự kiện theo thời gian | Bản ghi phân tới nhiều tiến trình hoặc máy |
| **Dataset** | Tập dữ liệu của một kỳ/lần chạy | Có thể là một cửa sổ hoặc trạng thái cập nhật liên tục | Dataset có thể được phân vùng |
| **Stage** | Chạy khi lô được kích hoạt | Thường hoạt động lâu dài hoặc theo micro-batch | Có thể là nhiều tác vụ song song |
| **Pipeline** | Theo lịch hoặc yêu cầu | Liên tục nhận sự kiện mới | Các công đoạn trao đổi dữ liệu qua mạng |
| **Vấn đề nổi bật** | Tái chạy, đối soát, dữ liệu đến muộn | Trạng thái, sự kiện trễ, backpressure, retry | Phân vùng khóa, đồng bộ, lỗi nút và khôi phục |

**Batch** và **streaming** mô tả cách xử lý dữ liệu theo thời gian; **phân tán** mô tả cách tổ chức tài nguyên tính toán. Một hệ thống có thể vừa batch vừa phân tán hoặc vừa streaming vừa phân tán.

Với ví dụ cảm biến, nếu cần trung bình nhiệt độ **mỗi 5 phút**, pipeline phải xác định cửa sổ theo **event time** hay **processing time**. Phép đo lúc 09:03 nhận được lúc 09:08 có thể làm thay đổi kết quả cửa sổ 09:00–09:05. Chính sách **watermark**, dữ liệu trễ và thời điểm chốt/cập nhật cửa sổ cần được làm rõ.

Khi phân tán, công đoạn loại trùng theo `eventId` và tổng hợp theo `roomId` cần bảo đảm các bản ghi liên quan đến cùng khóa được xử lý nhất quán. Nếu tốc độ dữ liệu vào vượt tốc độ xử lý ở phía sau, hệ thống cần **điều tiết tải (backpressure)**. Khi phải **retry** sau lỗi, cùng một sự kiện có thể được nhận lại; thiết kế cần tránh tính trùng và có cơ chế khôi phục trạng thái.

## 9. Các nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Mọi bản ghi đều là sự kiện.” | Bản ghi là hình thức biểu diễn; bản ghi tham chiếu hoặc tổng hợp không nhất thiết là sự kiện. |
| “Hai bản ghi đầu vào luôn là hai sự kiện khác nhau.” | Một sự kiện có thể gửi lại và xuất hiện thành nhiều bản ghi. |
| “`sensorId` là khóa duy nhất của sự kiện.” | `sensorId` định danh cảm biến, `eventId` định danh lần đo; một cảm biến tạo nhiều sự kiện. |
| “Dataset luôn là một file CSV.” | Dataset có thể được biểu diễn bằng tệp, bảng, bộ nhớ hoặc kết quả truy vấn. |
| “Một stage phải ứng với một dòng code.” | Stage được xác định bằng trách nhiệm xử lý, không phải số dòng hay số máy. |
| “Pipeline luôn là một chuỗi thẳng.” | Pipeline có thể có nhiều nguồn, nhánh, hợp nhánh và đường lỗi. |
| “Java Stream API đồng nghĩa với hệ thống stream processing.” | Java Stream API cung cấp phép biến đổi trên nguồn dữ liệu; xử lý sự kiện liên tục còn có vấn đề trạng thái, thời gian và lỗi. |
| “Chạy thành công nghĩa là tính đúng.” | Phải kiểm tra số lượng, hợp lệ, trùng lặp, join, phép tổng hợp và độ mới kết quả. |

## 10. Tự kiểm tra

### Câu hỏi

1. Dữ liệu `{"sensorId":"S-01","roomId":"PHONG_A"}` là bản ghi hay sự kiện? Vì sao?
2. Vì sao bảng đầu vào có **5 bản ghi** nhưng chỉ **3 sự kiện hợp lệ và duy nhất** được dùng để tính trung bình?
3. Dùng `eventId`, `sensorId` hay `roomId` cho các việc: (a) loại trùng sự kiện, (b) join danh mục, (c) tổng hợp theo phòng?
4. Nếu thêm stage **đổi từ độ C sang độ F**, công đoạn này thường là stateless hay stateful? Nêu công thức.
5. Sự kiện xảy ra lúc 09:04 nhưng đến hệ thống lúc 09:07. Phải quy định gì trước khi tính trung bình trong cửa sổ 09:00–09:05?
6. Có thể coi `List.stream()` là hệ thống streaming phân tán không? Giải thích.

### Gợi ý trả lời

1. Đó là **một bản ghi thông tin tham chiếu** về cảm biến và phòng; nó không tự ghi nhận một sự việc mới xảy ra.
2. `EV-004` không có cảm biến tương ứng trong danh mục; `EV-002` xuất hiện hai lần. Sau khi loại một bản ghi không hợp lệ và một bản ghi gửi lại, còn `EV-001`, `EV-002`, `EV-003`.
3. (a) `eventId`; (b) `sensorId`; (c) `roomId`.
4. Thông thường là **stateless** vì xử lý từng giá trị độc lập: **°F = °C × 9/5 + 32**.
5. Chọn event time hay processing time, quy định nhận dữ liệu trễ và cách cập nhật/chốt cửa sổ.
6. **Không.** `List.stream()` là các phép xử lý trên nguồn Java; streaming phân tán cần thêm nguồn liên tục, điều phối, quản lý trạng thái, thời gian, tải và lỗi.

## Ghi nhớ

- **Bản ghi (record):** đơn vị dữ liệu gồm các trường.
- **Tập dữ liệu (dataset):** tập hợp các đơn vị dữ liệu được tổ chức để lưu trữ hoặc xử lý.
- **Sự kiện (event):** điều đã xảy ra, thường được biểu diễn bằng bản ghi sự kiện.
- **Công đoạn (stage):** bước xử lý có trách nhiệm rõ ràng và đầu vào/đầu ra xác định.
- **Luồng xử lý (pipeline):** các công đoạn kết nối từ nguồn tới kết quả, có thể gồm nhiều nguồn và nhánh lỗi.

Trong module **DATA_PROCESSING**, năm khái niệm này là nền tảng chung để thiết kế pipeline **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp** bằng **Java Collections và Stream API**, rồi mở rộng sang **batch, streaming, xử lý phân tán, quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả**.
