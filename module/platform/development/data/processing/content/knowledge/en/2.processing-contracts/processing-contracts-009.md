# Xác định khả năng chạy lại và điều kiện kết quả tương đương

## 1. Vì sao cần hợp đồng chạy lại?

Trong **DATA_PROCESSING**, pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections hoặc Stream API; trên hệ thống thực tế, cùng quy tắc còn được triển khai bằng batch, streaming hoặc xử lý phân tán. Khi pipeline thất bại, dữ liệu đến muộn, cần điều tra sai lệch hoặc phải phát hành báo cáo điều chỉnh, đội ngũ thường cần **chạy lại** một phần hoặc toàn bộ phép xử lý.

“Có thể nhấn chạy lại” chưa đủ để khẳng định hệ thống đáng tin cậy. Hai lần xử lý chỉ có thể so sánh công bằng khi biết chúng đã dùng **dữ liệu nào, phiên bản quy tắc nào, mốc thời gian nào và điều kiện xuất kết quả nào**. Nếu không xác định trước những yếu tố này, cùng tên job vẫn có thể trả những con số khác nhau mà khó phân biệt lỗi với một thay đổi dữ liệu hợp lệ.

Xét báo cáo **tỷ lệ đơn giao đúng hạn theo khu vực trong một tuần**. Sau khi job thất bại, một nhân viên khởi động lại job:

- Nếu dữ liệu nguồn, quy tắc và phạm vi được cố định, kết quả cuối phải giống kết quả của một lần chạy thành công.
- Nếu trong lúc đó có thêm sự kiện giao hàng đến muộn hoặc một đơn được đính chính, báo cáo mới có thể khác một cách hợp lệ **nếu đã xác định đây là phiên bản dữ liệu mới**.
- Nếu job bị thử lại ba lần nhưng ghi ba dòng giống nhau vào bảng kết quả, phép tính trong bộ nhớ có thể đúng còn **kết quả công bố** vẫn sai.

Hợp đồng xử lý cần trả lời hai câu hỏi riêng:

1. **Khả năng chạy lại (replayability / rerunnability):** có đủ dữ liệu, metadata, phiên bản quy tắc và cơ chế ghi để tái thực hiện phạm vi xử lý đã chọn không?
2. **Điều kiện kết quả tương đương (result equivalence):** hai kết quả được coi là như nhau theo những khóa, giá trị, sai số và quy tắc so sánh cụ thể nào?

Một hệ thống có thể chạy lại được nhưng chưa bảo đảm tương đương; cũng có thể tính ra kết quả tương đương trên một tập dữ liệu thử mà chưa có đủ lịch sử nguồn để tái chạy trong sản xuất.

~~~mermaid
flowchart TD
    A["Yêu cầu chạy lại"] --> B{"Đã cố định nguồn + quy tắc + tham số?"}
    B -- "Chưa" --> C["Xác định lại phạm vi, phiên bản và mốc dữ liệu"]
    B -- "Rồi" --> D["Khôi phục dữ liệu / trạng thái"]
    D --> E["Tính toán lại và kiểm chứng"]
    E --> F{"Đạt điều kiện tương đương?"}
    F -- "Có" --> G["Công bố an toàn theo khóa và phiên bản"]
    F -- "Không" --> H["Điều tra sai lệch hoặc phát hành phiên bản điều chỉnh"]
~~~

## 2. Phân biệt các khái niệm thường bị lẫn

| Khái niệm | Câu hỏi cốt lõi | Điều không tự bảo đảm |
| --- | --- | --- |
| **Rerun** (chạy lại job) | Có khởi động được cùng tác vụ lần nữa không? | Chưa chắc dùng cùng dữ liệu hay cùng logic |
| **Replay** (phát lại dữ liệu/sự kiện) | Có phát lại cùng chuỗi sự kiện từ offset hoặc snapshot xác định không? | Chưa chắc kết quả cuối giống nhau nếu logic và tác dụng phụ thiếu tính xác định |
| **Reproducibility** (tái lập) | Có tái tạo cùng kết quả từ đầu vào, tham số và phiên bản đã chốt không? | Không tự ngăn việc ghi trùng vào đích |
| **Determinism** (tính xác định) | Với cùng đầu vào có cùng ngữ nghĩa, phép xử lý có trả cùng kết quả không? | Không tự xử lý các hiệu ứng ngoài như gửi thông báo |
| **Idempotency** (tính lũy đẳng) | Thực hiện cùng một thao tác nhiều lần có để lại trạng thái cuối giống một lần không? | Không tự chứng minh công thức nghiệp vụ đúng |
| **Equivalence** (tương đương) | Kết quả của hai lần chạy được xem là bằng nhau theo hợp đồng nào? | Không có nghĩa mọi byte, thứ tự dòng hoặc metadata thực thi phải giống hệt |
| **Correction / backfill** | Có chủ đích tính lại một giai đoạn do bổ sung dữ liệu hoặc đổi quy tắc không? | Không nên được đánh đồng với chạy lại cùng phiên bản kết quả |

**Chạy lại để phục hồi** là mục tiêu giữ nguyên ý nghĩa và kết quả đã cam kết cho một phiên bản xử lý. **Tính lại để điều chỉnh** là mục tiêu công bố phiên bản mới khi nguồn hoặc quy tắc thay đổi. Hai mục tiêu có thể dùng cùng chương trình, nhưng phải khác thông tin phiên bản và cách nghiệm thu.

## 3. Điều kiện tối thiểu để xác định “có thể chạy lại”

Đánh giá khả năng chạy lại theo từng lớp thay vì chỉ nhìn vào khả năng khởi động chương trình.

### 3.1. Đầu vào có thể xác định và truy xuất lại

Cần biết chính xác **phạm vi nguồn đã tiêu thụ**:

- **Batch:** snapshot ID, phiên bản bảng/đối tượng, manifest các tệp, checksum khi thích hợp, và thời điểm chốt nguồn. Đọc “bản mới nhất” từ một bảng liên tục thay đổi không bảo đảm giống lần trước.
- **Streaming:** topic/stream, partition, offset bắt đầu và kết thúc cho một lần phát lại hữu hạn; retention và khả năng đọc lại sự kiện; snapshot trạng thái hoặc phương án dựng lại từ đầu log. Chỉ ghi tên topic không đủ xác định dữ liệu.
- **Nguồn ngoài:** nếu API trả dữ liệu có thể thay đổi theo thời gian, cần lưu phản hồi có thẩm quyền hoặc một snapshot có thể phục hồi. Gọi lại API ở thời điểm khác có thể cho kết quả khác.
- **Join với danh mục/chiều dữ liệu:** phiên bản của bảng khu vực, trạng thái khách hàng hoặc tỷ giá phải được cố định hoặc có cơ chế truy vấn theo thời điểm hiệu lực. Join sự kiện cũ với danh mục “mới nhất” có thể sửa ý nghĩa báo cáo quá khứ.

Một watermark là thông tin về tiến độ event time và chính sách hoàn tất cửa sổ; **watermark không thay thế định danh snapshot/offset nguồn**. Hai lần chạy có cùng watermark vẫn có thể đã nhận các tập sự kiện khác nhau.

### 3.2. Quy tắc và tham số có thể phục hồi

Cần lưu **phiên bản chương trình**, phiên bản schema và cấu hình ảnh hưởng ý nghĩa kết quả: kỳ báo cáo, múi giờ, ngưỡng lọc, công thức, khóa join, chính sách dữ liệu trùng/thiếu, quy tắc sắp thứ tự và làm tròn. Nếu dùng mô hình hoặc tập luật bên ngoài, phải lưu cả phiên bản của chúng.

Thời gian hệ thống hiện tại, số ngẫu nhiên, ngôn ngữ/múi giờ mặc định, thứ tự HashMap, thứ tự xử lý song song hay kết quả từ API thay đổi theo từng lần chạy đều có thể là **đầu vào ẩn**. Hãy biến thành tham số cố định, loại khỏi phép tính nghiệp vụ hoặc định nghĩa rõ ý nghĩa khi chúng thay đổi.

### 3.3. Có thể phục hồi trạng thái và tác dụng phụ

Streaming thường có trạng thái trung gian: các đơn đang chờ sự kiện giao, khóa dedup, tổng tích lũy, cửa sổ chưa đóng. Cần biết checkpoint nào tương ứng với offset nào; không được nạp checkpoint mới hơn nhưng phát lại một khoảng sự kiện cũ rồi cộng trùng vào state. Nếu bắt đầu từ trạng thái rỗng thì phải có đủ lịch sử nguồn để xây lại toàn bộ state cần thiết.

Đầu ra cũng là một phần hợp đồng: ghi bằng **upsert theo khóa ổn định**, thay thế nguyên tử một phân vùng, hoặc commit giao dịch có thể phục hồi. Chạy lại một job tính đúng nhưng tiếp tục append dòng trùng hoặc gửi email nhiều lần **không được xem là phục hồi an toàn**.

### 3.4. Thông tin cần ghi cho mỗi lần chạy

| Nhóm metadata | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| Định danh tác vụ | pipeline_id, run_id, attempt_id | Phân biệt tác vụ logic và các lần thử lại |
| Nguồn | snapshot_id hoặc tập offset theo partition; checksum/manifest nếu có | Chứng minh cùng tập đầu vào |
| Logic | code_version, contract_version, schema_version | Xác định cùng quy tắc và cấu trúc |
| Tham số | tuần, múi giờ, vùng dữ liệu, ngưỡng, as_of | Tránh đầu vào ẩn làm lệch kết quả |
| Trạng thái | checkpoint_id, trạng thái khôi phục, mốc watermark | Xác định điểm tiếp tục an toàn |
| Đầu ra | output_dataset, result_version, khóa ghi, commit_id | Chống công bố lặp và truy vết kết quả |
| Kiểm chứng | input_count, rejected_count, eligible_count, checksum logic | Phát hiện mất/trùng và sai lệch |

**run_id** định danh một lần thực thi; **result_version** định danh bản kết quả nghiệp vụ. Một lần retry có thể tạo run_id mới nhưng vẫn xuất đúng cùng result_version; lần tính lại có chủ đích sau khi thay nguồn nên mang result_version mới.

## 4. Định nghĩa “kết quả tương đương” trước khi so sánh

Không phải hệ thống nào cũng cần hai tệp có từng byte giống nhau. Điều cần thống nhất là **mức tương đương đủ để phục vụ nghiệp vụ**.

| Mức so sánh | Điều kiện | Phù hợp khi |
| --- | --- | --- |
| **Byte-identical** | Từng byte trùng nhau, kể cả thứ tự, định dạng và metadata | Tệp ký số, artifact cần checksum y hệt |
| **Tương đương bản ghi** | Cùng tập hoặc multiset bản ghi sau chuẩn hóa; cùng khóa và giá trị, thứ tự dòng không quan trọng | Báo cáo, bảng dữ liệu, đầu ra phân tán |
| **Tương đương ngữ nghĩa** | Cùng kết quả nghiệp vụ theo độ chính xác, phép đo và ràng buộc đã công bố | Chỉ số, số thực, kết quả có trình bày khác nhau |
| **Tương đương trạng thái quan sát được** | Trạng thái đích cuối cùng giống nhau, không có cập nhật/hiệu ứng phụ thừa | Retry ghi database, khôi phục job hoặc publish |

Các mức này không thể thay thế nhau tùy tiện. Ví dụ, cùng số lượng bản ghi và cùng tổng tiền **không đủ** chứng minh tương đương ở cấp đơn hàng: một đơn có thể bị tính hai lần và một đơn khác bị bỏ sót. Ngược lại, hai tệp Parquet khác thứ tự dòng hoặc kích thước nén vẫn có thể mang cùng tập kết quả.

### 4.1. Khóa, tập kết quả và giá trị

Một định nghĩa so sánh cần chỉ ra:

1. **Khóa nghiệp vụ của dòng đầu ra** là gì, ví dụ (week_start, region, result_version). Mỗi khóa được phép có bao nhiêu dòng?
2. **So sánh tập hay multiset?** Với bảng một dòng/mỗi khóa thì khóa phải duy nhất. Với tập sự kiện được phép trùng giá trị, cần so sánh cả **số lần xuất hiện** của từng sự kiện.
3. **Những trường nào có ý nghĩa nghiệp vụ?** Ví dụ eligible_orders, on_time_orders, tỷ lệ. Các trường run_id, attempt_id, thời gian ghi vật lý có thể khác và không nên bị dùng để kết luận dữ liệu nghiệp vụ sai.
4. **Chính sách giá trị thiếu và nhóm rỗng:** NULL có khác 0 không? Một nhóm không xuất hiện có tương đương nhóm xuất hiện với số đếm 0 không? Câu trả lời phải ghi trong hợp đồng.
5. **Đơn vị và kiểu dữ liệu:** đồng so với nghìn đồng, phần trăm so với tỷ lệ 0–1, phút so với giây. Không thể so sánh nếu chưa đưa về cùng nghĩa.

Với phép đếm nguyên hoặc tổng tiền biểu diễn chính xác bằng số nguyên đơn vị nhỏ nhất, có thể yêu cầu **bằng tuyệt đối**. Với phép tính dấu phẩy động không có bảo đảm thứ tự cộng, phải công bố chính sách sai số thích hợp:

\[
|x-y| \leq \max(\varepsilon_{\mathrm{abs}},\;
\varepsilon_{\mathrm{rel}}\times\max(|x|,|y|))
\]

Trong đó ngưỡng tuyệt đối và tương đối phải được nghiệp vụ hoặc hợp đồng số học cho phép. Không sử dụng sai số để hợp thức hóa **khác biệt về số bản ghi, khóa, mẫu số hay giá trị tiền tệ cần chính xác**. Làm tròn từng phần trước khi cộng thường cho kết quả khác việc cộng rồi làm tròn; phải quy định thứ tự phép toán.

### 4.2. Các điều kiện để được quyền kỳ vọng tương đương

Gọi R(I, C, P, S) là kết quả của thuật toán với bộ dữ liệu đầu vào **I**, phiên bản quy tắc **C**, tham số **P** và snapshot/phiên bản dữ liệu phụ thuộc **S**. Trong hợp đồng đã cam kết tính xác định:

\[
(I_1,C_1,P_1,S_1)=(I_2,C_2,P_2,S_2)
\quad\Longrightarrow\quad
R_1\equiv_{\text{contract}}R_2
\]

Dấu tương đương là phép so sánh đã định nghĩa, không nhất thiết là so byte. Hệ thống còn phải đảm bảo trạng thái ghi ra sau khi retry tương ứng với **một bản kết quả hợp lệ**.

Nếu nguồn, phiên bản danh mục, thời gian chốt, cách chuẩn hóa hoặc code đã thay đổi thì không nên tự kết luận “rerun sai” khi hai kết quả khác nhau. Trước tiên xác định đó là **thay đổi hợp lệ có phiên bản** hay một sai lệch ngoài dự kiến.

## 5. Ví dụ xuyên suốt: chạy lại KPI giao đúng hạn

Giả sử báo cáo tính theo **tuần hạn giao**, từ 00:00 thứ Hai **16/11/2026** đến trước 00:00 thứ Hai **23/11/2026** theo múi giờ **Asia/Ho_Chi_Minh**.

**Hợp đồng nghiệp vụ ví dụ:**

- Mỗi order_id là một đơn; lấy bản sửa đổi có revision cao nhất trong **tập dữ liệu nguồn đã chốt**.
- Một cặp (order_id, revision) lặp lại với nội dung **giống hệt** là bản gửi lại; nếu nội dung khác nhau, đó là xung đột cần từ chối, không tự chọn dòng đến sau.
- Đơn bị hủy trước khi lấy hàng được loại. Các đơn còn lại có promised_at trong tuần được tính vào mẫu số.
- Đơn được tính đúng hạn khi delivered_at tồn tại và delivered_at ≤ promised_at. Đơn chưa giao tại mốc chốt vẫn nằm trong mẫu số.
- Nhóm theo khu vực trong bản ghi chuẩn hóa đã chốt. Tỷ lệ OTD = 100 × số đúng hạn / số đủ điều kiện; làm tròn hai chữ số thập phân **sau phép chia**.
- Không đổi snapshot nguồn, phiên bản quy tắc, múi giờ, kỳ báo cáo hay bảng khu vực trong hai lần chạy được so sánh.

### 5.1. Tập sự kiện phiên bản được chốt

Đây là bảng **bản sửa đổi trạng thái đơn** (không phải nhiều đơn độc lập); cùng một order_id có thể xuất hiện ở nhiều revision. Giả sử nguồn và các revision đã được đối soát đến mốc chốt.

| order_id | revision | Khu vực | promised_at (giờ VN) | delivered_at (giờ VN) | Hủy trước lấy hàng | Ý nghĩa |
| --- | ---: | --- | --- | --- | --- | --- |
| DH01 | 1 | Bắc | 17/11 18:00 | Chưa có | Không | Trạng thái ban đầu |
| DH01 | 2 | Bắc | 17/11 18:00 | 17/11 17:45 | Không | Cập nhật mới nhất, đúng hạn |
| DH02 | 1 | Bắc | 18/11 18:00 | 18/11 19:30 | Không | Trễ hạn |
| DH03 | 1 | Bắc | 20/11 18:00 | Chưa có | Không | Chưa giao khi chốt |
| DH04 | 1 | Nam | 21/11 18:00 | 21/11 18:00 | Không | Đúng hạn ở mốc cam kết |
| DH05 | 1 | Nam | 22/11 18:00 | Chưa có | Có | Bị loại |
| DH01 | 2 | Bắc | 17/11 18:00 | 17/11 17:45 | Không | Gửi trùng bản sửa đổi 2 |

Tập dữ liệu ở trên có **7 dòng đầu vào**, **6 cặp (order_id, revision) duy nhất** và **5 order_id**. Chỉ **4 đơn đủ điều kiện**. Sau khử trùng và chọn revision mới nhất:

| Khu vực | eligible_orders (N) | on_time_orders (T) | OTD |
| --- | ---: | ---: | ---: |
| Bắc | 3 | 1 | 33,33% |
| Nam | 1 | 1 | 100,00% |
| Toàn bộ | 4 | 2 | 50,00% |

Giả sử chạy A theo thứ tự bảng, còn chạy B nhận các dòng trong thứ tự đảo ngược, chạy trên nhiều partition và được gửi thêm các bản sao y hệt của DH01/revision 2. Với cùng mốc nguồn và hợp đồng dedup, **kết quả nghiệp vụ của A và B phải tương đương**. Mã run_id, thời điểm bắt đầu hoặc thứ tự ghi file có thể khác.

Nếu có revision 3 của DH01 sau mốc chốt, đó là **nguồn dữ liệu khác**. Việc bổ sung revision 3 để phát hành báo cáo điều chỉnh cần một result_version mới, không phải dùng chính lần chạy A để chứng minh B không xác định.

### 5.2. Ví dụ Java Collections và Stream API

Đoạn mã Java 17 dưới đây tính từ **một tập bản sửa đổi hữu hạn đã được cố định bằng snapshot/offset phía gọi**. Nó kiểm tra trùng xung đột, chọn revision theo số phiên bản thay vì thứ tự đầu vào và dùng số nguyên cho tử số/mẫu số. Mọi thời điểm đã được chuẩn hóa thành Instant.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;

public final class ReplayableOtd {
    public record Revision(
            String orderId,
            long version,
            String region,
            Instant promisedAt,
            Instant deliveredAt,
            boolean canceledBeforePickup) {}

    private record RevisionKey(String orderId, long version) {}

    public record Totals(long eligible, long onTime) {
        public BigDecimal ratePct() {
            return eligible == 0 ? null
                    : BigDecimal.valueOf(onTime)
                        .multiply(BigDecimal.valueOf(100))
                        .divide(BigDecimal.valueOf(eligible),
                                2, RoundingMode.HALF_UP);
        }
    }

    public static SortedMap<String, Totals> compute(
            List<Revision> input, LocalDate weekStart) {

        Objects.requireNonNull(input);
        Objects.requireNonNull(weekStart);
        if (weekStart.getDayOfWeek() != DayOfWeek.MONDAY) {
            throw new IllegalArgumentException("Week must start on Monday");
        }

        // Dedup theo (orderId, version), từ chối payload xung đột.
        Map<RevisionKey, Revision> distinct = new HashMap<>();
        for (Revision r : input) {
            Objects.requireNonNull(r, "revision");
            if (r.orderId() == null || r.orderId().isBlank()
                    || r.region() == null || r.region().isBlank()
                    || r.promisedAt() == null || r.version() <= 0) {
                throw new IllegalArgumentException("Invalid revision");
            }
            RevisionKey key = new RevisionKey(r.orderId(), r.version());
            Revision old = distinct.putIfAbsent(key, r);
            if (old != null && !old.equals(r)) {
                throw new IllegalArgumentException(
                        "Conflicting revision: " + key);
            }
        }

        // Chọn trạng thái phiên bản cao nhất của từng đơn.
        Map<String, Revision> latest = new HashMap<>();
        for (Revision r : distinct.values()) {
            Revision old = latest.get(r.orderId());
            if (old == null || r.version() > old.version()) {
                latest.put(r.orderId(), r);
            }
        }

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant from = weekStart.atStartOfDay(zone).toInstant();
        Instant until = weekStart.plusDays(7).atStartOfDay(zone).toInstant();

        Map<String, List<Revision>> groups = latest.values().stream()
                .filter(r -> !r.canceledBeforePickup())
                .filter(r -> !r.promisedAt().isBefore(from)
                          && r.promisedAt().isBefore(until))
                .collect(Collectors.groupingBy(
                        Revision::region, TreeMap::new,
                        Collectors.toList()));

        SortedMap<String, Totals> result = new TreeMap<>();
        groups.forEach((region, orders) -> {
            long onTime = orders.stream()
                    .filter(r -> r.deliveredAt() != null
                            && !r.deliveredAt().isAfter(r.promisedAt()))
                    .count();
            result.put(region, new Totals(orders.size(), onTime));
        });
        return Collections.unmodifiableSortedMap(result);
    }
}
~~~

**Giới hạn phạm vi của ví dụ:** Hàm không tự tạo snapshot nguồn, không lưu checkpoint và không thực hiện commit vào database. Bên gọi phải cung cấp **toàn bộ các revision liên quan trong cùng một cut dữ liệu**, không dùng lẫn kết quả từ những offset khác nhau. Phiên bản revision phải tăng theo quy tắc nguồn có thẩm quyền; nếu có nhiều nhánh sửa đổi hoặc bản ghi bị xóa, cần mô hình giải quyết xung đột và tombstone tương ứng. Hàm cũng giả định trường region và promisedAt hợp lệ theo hợp đồng đầu vào.

Trong ví dụ này, thay thứ tự input hay số bản sao y hệt của một revision không làm đổi kết quả. Nếu đổi công thức, snapshot hay phiên bản danh mục, đó là một hợp đồng so sánh khác. Việc dùng TreeMap giúp thứ tự theo khóa ổn định khi duyệt/xuất, nhưng **thứ tự bản ghi không thay thế định nghĩa tương đương theo khóa và giá trị**.

## 6. Khác biệt giữa batch, streaming và xử lý phân tán

### Batch: tái tạo toàn kỳ và thay thế kết quả an toàn

Trong batch, cách đơn giản để tái lập báo cáo là chạy lại cùng snapshot với cùng code_version, contract_version, tham số kỳ và cùng nguồn join. Xử lý trong vùng staging riêng; kiểm tra số đếm, khóa và bất biến; chỉ sau đó mới **publish hoặc thay thế nguyên tử** dữ liệu của một result_version.

Nếu job thất bại giữa chừng, bản staging không hoàn chỉnh không được xuất hiện như báo cáo thành công. Có thể dùng transaction, ghi sang partition tạm rồi hoán đổi, hoặc cơ chế commit của bảng lưu trữ. Chỉ xóa partition đích rồi ghi lần lượt mà không có biện pháp bảo vệ có thể khiến người đọc nhìn thấy báo cáo rỗng hoặc nửa chừng.

### Streaming: khôi phục trạng thái, độ trễ và phiên bản cửa sổ

Streaming cần phân biệt **event time** (khi sự kiện nghiệp vụ xảy ra), **processing time** (khi hệ thống xử lý) và **thời điểm cam kết** dùng để chọn cửa sổ báo cáo. Nếu một giao hàng đến trễ 10 phút, hai lần chạy có lịch nhận sự kiện khác nhau; quy tắc về late data, watermark, cửa sổ và phiên bản công bố phải giải thích rõ khi nào kết quả tạm và khi nào chốt.

Replay từ offset đã chọn có thể cần khôi phục checkpoint đồng bộ hoặc dựng lại state từ sự kiện gốc. Replay khi bỏ sót một phần lịch sử trạng thái khiến kết quả khác dù logic không thay đổi. Nếu quá thời gian lưu trữ nguồn, pipeline **không còn đủ khả năng phát lại toàn bộ** trừ khi có snapshot trạng thái và log tiếp nối hợp lệ.

Với hệ thống nhận bản ghi ít nhất một lần, cần dedup theo khóa sự kiện/phiên bản. Với hệ thống công bố kết quả nhiều lần, cần sink idempotent, giao dịch hoặc khóa phiên bản để tránh phát sinh bản ghi lặp. Cam kết “exactly once” của một engine chỉ nên hiểu trong **phạm vi các nguồn, trạng thái và sink được engine hỗ trợ**; các hiệu ứng ngoài như gửi email, gọi API thanh toán hoặc ghi vào hệ thống khác vẫn cần chính sách riêng.

### Phân tán: thay đổi thứ tự thực thi nhưng giữ ý nghĩa

Thay số partition, mức song song hoặc thứ tự merge có thể làm đổi thứ tự dòng và thứ tự cộng. Với số đếm nguyên, kết quả vẫn có thể giống tuyệt đối nếu cùng khóa, cùng tập dữ liệu và không đếm trùng. Với số thực dấu phẩy động, tổng song song có thể chênh lệch do **phép cộng không kết hợp tuyệt đối**; dùng số học chính xác cho tiền hoặc xác định sai số cho phép nếu nghiệp vụ chấp nhận.

Join phân tán có thể làm nhân bản bản ghi khi khóa không duy nhất. Đặc biệt, khi một bản ghi giao hàng join nhiều phiên bản khu vực, cần điều kiện **hiệu lực theo thời gian** hoặc quy tắc chọn bản ghi, không được tùy ý join với toàn bộ lịch sử rồi tổng hợp. Thay repartition hoặc retry cũng không được làm cho một đơn xuất hiện nhiều lần trong mẫu số.

| Tình huống | Điều cần cố định hoặc kiểm chứng |
| --- | --- |
| Batch chạy lại sau lỗi | Snapshot, tham số, phiên bản code, giao dịch publish |
| Streaming khôi phục | Offset tương thích checkpoint, state, quy tắc late event |
| Phân tán đổi số task | Dedup, khóa join, luật gộp, sai số tính toán |
| Backfill dữ liệu cũ | Phạm vi quá khứ, nguồn lịch sử, version đầu ra mới |
| Retry ghi kết quả | Khóa nghiệp vụ, upsert/transaction, không phát sinh hiệu ứng phụ trùng |

## 7. Tiêu chí nghiệm thu và kế hoạch kiểm chứng

Một yêu cầu triển khai tốt có thể viết cụ thể:

> **Với cùng source_cut, code_version, contract_version, tham số kỳ và dữ liệu tham chiếu**, pipeline phải xuất cùng các dòng theo khóa (week_start, region, result_version), với eligible_orders và on_time_orders bằng tuyệt đối; tỷ lệ phần trăm được tính từ hai số đếm và làm tròn hai chữ số. Lần retry sau lỗi không được tạo thêm dòng, không hiển thị bản chưa commit và không làm thay đổi một result_version đã công bố.

Nếu đầu ra có trường thời điểm thực thi, so sánh **bỏ qua metadata vận hành** nhưng vẫn kiểm tra trường này đúng định dạng. Nếu đầu ra chứa số thực cần dung sai, ghi ngưỡng và lý do ngay trong hợp đồng. Không suy ra tương đương chỉ từ tổng số dòng hay checksum gộp dễ va chạm.

### 7.1. Các phép kiểm thử thiết thực

| Phép thử | Cách tạo tình huống | Điều kiện PASS |
| --- | --- | --- |
| Lặp lại nguyên vẹn | Cùng snapshot và tham số, chạy hai lần | Tập bản ghi theo khóa và giá trị nghiệp vụ bằng nhau |
| Đảo thứ tự đầu vào | Xáo trộn thứ tự revision | Chọn cùng revision hợp lệ, cùng KPI |
| Gửi lại cùng sự kiện | Nhân bản revision giống hệt | Không tăng số đơn và KPI |
| Xung đột nguồn | Cùng (order_id, revision), payload khác | Job phát hiện và xử lý lỗi theo hợp đồng |
| Thay partition | Chạy cùng dữ liệu với số partition khác | Đạt đúng mức tương đương đã chọn |
| Retry sau commit hoặc giữa commit | Tiêm lỗi tại điểm ghi/commit được hỗ trợ | Trạng thái công bố hợp lệ, không ghi trùng hoặc lộ bản nửa chừng |
| Khôi phục streaming | Restart từ checkpoint và offset tương thích | Kết quả sau khôi phục tương đương với xử lý liên tục trên cùng phạm vi |
| Sự kiện đến trễ | Gửi sự kiện ngoài thứ tự nhưng nằm trong chính sách | Kết quả tạm/chốt/điều chỉnh đúng contract_version |
| Join với dimension lịch sử | Thay phiên bản bảng khu vực | Chạy lại phiên bản cũ vẫn dùng dimension đã chốt |
| Biên cửa sổ | Hạn giao đúng mốc đầu/cuối tuần | Khoảng đầu vào được áp dụng nhất quán: [start, end) |
| Tham số không hợp lệ | Thiếu nguồn, sai schema, mất offset | Từ chối/đánh dấu thất bại, không công bố bản tưởng như đầy đủ |

Có thể dùng **kiểm thử biến hình (metamorphic testing)**: thay đổi thứ tự nhập, cách chia lô, số partition hoặc thêm bản sao sự kiện, rồi yêu cầu kết quả không đổi theo quy tắc nghiệp vụ. Loại kiểm thử này đặc biệt hữu ích khi xử lý batch, streaming và phân tán có lịch thực thi khác nhau.

### 7.2. Cách so sánh đúng

1. Chọn **hai bản chạy đủ điều kiện so sánh**: đối chiếu source_cut, code_version, contract_version, kỳ, múi giờ, tham số và dimension version.
2. Chuẩn hóa đầu ra theo cùng schema và đơn vị, bỏ qua những trường vận hành đã quy định không tham gia so sánh.
3. Kiểm tra **khóa duy nhất**, số dòng, tập/multiset khóa. So sánh số đếm, trạng thái NULL và các giá trị theo chính sách sai số.
4. Kiểm tra bất biến nghiệp vụ: 0 ≤ on_time_orders ≤ eligible_orders; tổng các vùng khớp với tổng toàn bộ nếu các vùng phân hoạch đầy đủ; tỷ lệ suy ra đúng từ tử số và mẫu số.
5. Đối chiếu trạng thái **sink sau lần retry** với trạng thái chỉ commit một lần, đồng thời kiểm tra audit log và trạng thái công bố.
6. Lưu **biên bản so sánh** cùng run_id, result_version, sai lệch được phát hiện và quyết định xử lý. Nếu có khác biệt đầu vào hoặc quy tắc, ghi đây là một lần điều chỉnh và so với kỳ vọng của phiên bản mới.

Một phép so sánh chỉ nhìn nội dung JSON theo thứ tự trả về có thể báo sai lệch do thứ tự không có ý nghĩa; một phép so sánh chỉ nhìn giá trị tổng cộng lại có thể bỏ lọt việc tráo hoặc thiếu từng khóa. Phương án đúng bắt đầu từ **ngữ nghĩa đầu ra đã ký kết**.

## 8. Mẫu hợp đồng chạy lại để thống nhất trước khi viết pipeline

Ví dụ minh họa phần nội dung có thể được lưu trong một cấu hình hoặc đặc tả nghiệp vụ; tên trường là gợi ý, không đại diện cho một chuẩn bắt buộc:

~~~yaml
pipeline_id: on_time_delivery_by_region
contract_version: "1.0"
result_version: "2026-W47-v1"
time_zone: Asia/Ho_Chi_Minh

business_interval:
  from_inclusive: "2026-11-16T00:00:00+07:00"
  to_exclusive: "2026-11-23T00:00:00+07:00"
  basis: promised_at

replay_inputs:
  order_revisions_snapshot: "orders-snapshot-2026-W47-close"
  region_dimension_version: "regions-v12"
  schema_version: "orders-revision-v3"
  code_version: "otd-pipeline-commit-abc123"
  # Với stream: lưu offset riêng cho từng partition.

rules:
  entity_key: order_id
  duplicate_revision_key: [order_id, revision]
  revision_conflict: reject
  state_selection: highest_revision_in_source_cut
  canceled_before_pickup: exclude
  not_delivered_at_cutoff: included_in_denominator
  on_time: "delivered_at <= promised_at"

output:
  key: [week_start, region, result_version]
  exact_fields: [eligible_orders, on_time_orders]
  rate_field: on_time_rate_pct
  rate_precision: 2
  empty_denominator: null
  publish: atomic_replace_or_idempotent_upsert

equivalence:
  level: business_records_by_key
  ignore_operational_fields: [run_id, attempt_id, processed_at]
  exact_integer_counts: true
  tolerate_duplicate_output_keys: false
~~~

Trong hệ thống thực tế, định danh nguồn phải tham chiếu đến snapshot còn tồn tại hoặc các offset còn truy xuất được; chuỗi mô tả đẹp nhưng không trỏ tới dữ liệu thực **không tạo ra khả năng replay**. Quyền truy cập, thời gian lưu giữ dữ liệu và khả năng tái tạo dimension cũng phải được xác nhận với nhóm vận hành.

## 9. Những sai lầm thường gặp và cách xử lý

**Dùng NOW() trong phép tính báo cáo rồi yêu cầu chạy lại ra cùng kết quả.** Mỗi lần chạy sử dụng một mốc mới. Chuyển mốc thời gian thành tham số as_of đã chốt; phân biệt thời điểm dữ liệu có hiệu lực với thời điểm thực thi.

**Lấy dữ liệu “mới nhất” ở mỗi lần join.** Bảng khu vực hoặc tỷ giá được cập nhật có thể khiến báo cáo lịch sử đổi dù nguồn đơn hàng không đổi. Ghi version của dimension hoặc áp dụng join theo thời điểm hiệu lực.

**Cho rằng retry là idempotent vì code tính toán thuần.** Nếu kết quả được append hoặc gửi thông báo nhiều lần, trạng thái ngoài vẫn khác. Thiết kế khóa ghi ổn định và cam kết đầu ra có thể thử lại an toàn.

**Dựa vào thứ tự arrival để chọn trạng thái mới nhất.** Trên streaming/phân tán, sự kiện có thể đến trễ hoặc đảo thứ tự. Sử dụng version/sequencing do nguồn định nghĩa và cơ chế xử lý trùng/xung đột rõ ràng.

**So sánh hai bản chạy trên hai phạm vi đầu vào khác nhau.** Khác biệt có thể do dữ liệu đến trễ, bổ sung hoặc sửa đổi. Kiểm tra source_cut trước; nếu nguồn thay đổi, phân loại thành một phiên bản kết quả điều chỉnh.

**Đòi các tổng số thực phải bằng bit sau khi đổi chiến lược parallel.** Với phép cộng floating point, thứ tự cộng có thể thay đổi bit kết quả. Dùng BigDecimal hoặc số nguyên nhỏ nhất cho tài chính; ở trường hợp phù hợp mới dùng dung sai được công bố.

**Chỉ kiểm tra số dòng và KPI trung bình.** Hai tập có thể cùng tổng nhưng sai từng khóa, bị trùng hoặc mất dữ liệu. So sánh tập/multiset theo khóa và các bất biến nghiệp vụ.

## 10. Bài thực hành tự kiểm tra

Một pipeline nhận sự kiện có khóa (order_id, revision) và phát hành báo cáo tuần. Lần chạy A đọc đến offset 2.000, dùng phiên bản code C7 và vùng khu vực D3. Lần chạy B dùng C7 và D3 nhưng đọc đến offset 2.015, trong đó có sự kiện đính chính của một đơn thuộc tuần đã báo cáo. B trả tỷ lệ thấp hơn A.

**Câu hỏi 1:** B có chứng minh A bị lỗi không? **Không.** Hai bản chạy có phạm vi nguồn khác nhau. Cần xác định bản đính chính có hợp lệ và có thuộc kỳ báo cáo hay không; sau đó xử lý báo cáo mới như một phiên bản điều chỉnh theo chính sách.

**Câu hỏi 2:** Muốn kiểm tra A có tái lập được không, cần làm gì? **Phát lại đúng phạm vi nguồn đến offset 2.000 trên mọi partition tương ứng**, với C7, D3 và cùng toàn bộ tham số; sau đó so sánh kết quả theo khóa, số đếm, quy tắc làm tròn và trạng thái sink.

**Câu hỏi 3:** Nếu chạy lại A cho đúng các số đếm nhưng tạo thêm một dòng giống hệt ở bảng báo cáo, có đạt không? **Không.** Tính toán đã tương đương, song trạng thái công bố không đạt tính lũy đẳng và khóa đầu ra bị trùng.

**Câu hỏi 4:** Nếu tăng mức song song từ 2 lên 8, các tệp đầu ra đảo thứ tự nhưng mọi khóa và giá trị đều đúng, có đạt không? **Có**, nếu hợp đồng chọn mức tương đương bản ghi và không quy định thứ tự dòng; **không** nếu sản phẩm thực sự yêu cầu artifact byte-identical.

Trước khi chốt thiết kế pipeline, hãy ghi rõ **dữ liệu nào có thể được truy xuất lại, điều kiện nào làm hai lần chạy được phép so sánh, phép so sánh nào quyết định PASS/FAIL và cơ chế nào giữ trạng thái công bố an toàn khi retry**. Những điều kiện này biến yêu cầu mơ hồ “chạy lại phải giống” thành một hợp đồng xử lý có thể thực hiện, kiểm thử và vận hành.
