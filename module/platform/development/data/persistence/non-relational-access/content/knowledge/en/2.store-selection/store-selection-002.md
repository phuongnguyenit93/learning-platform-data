# Đánh giá hình dạng dữ liệu, kích thước bản ghi và tốc độ tăng trưởng

Khi lựa chọn kho dữ liệu NoSQL cho ứng dụng Java, câu hỏi đầu tiên không nên là “MongoDB, Redis, Cassandra hay Neo4j nhanh hơn?”, mà là **dữ liệu có hình dạng gì, mỗi đơn vị lưu trữ lớn đến đâu và khối lượng đó thay đổi như thế nào theo thời gian?** Ba yếu tố này quyết định cách đặt khóa, tổ chức bản ghi, lập chỉ mục, chia dữ liệu, bố trí bộ nhớ và dự trù chi phí vận hành. Chúng phải được xem cùng với kiểu truy vấn, tỷ lệ đọc/ghi, độ trễ và yêu cầu nhất quán.

Sau bài học, người học có thể:

- Mô tả một tập dữ liệu bằng cấu trúc, quan hệ, độ biến thiên, phân phối khóa và cách truy cập thường gặp.
- Đo kích thước bản ghi điển hình và các trường hợp lớn bất thường, phân biệt dữ liệu logic với dung lượng thực tế trong kho lưu trữ.
- Ước tính tốc độ tăng số bản ghi, tốc độ ghi đỉnh, dung lượng lưu giữ và tác động của bản sao, chỉ mục, TTL.
- Nhận diện các rủi ro đặc thù của MongoDB, Redis, Cassandra và Neo4j trước khi chọn mô hình truy cập từ Java.
- Xây dựng một thử nghiệm đủ đại diện để xác nhận hoặc bác bỏ phương án lưu trữ.

## 1. Bắt đầu từ đơn vị dữ liệu và thao tác truy cập

Một thực thể nghiệp vụ không nhất thiết tương ứng với một bản ghi vật lý. Đơn hàng có thể gồm một document chứa thông tin hiện tại, nhiều sự kiện thay đổi trạng thái và một số khóa cache; một thiết bị có thể tạo hàng triệu dòng đo theo thời gian; một khách hàng có thể có hàng nghìn quan hệ với khách hàng khác.

Hãy xác định **đơn vị được đọc, ghi và cập nhật cùng nhau** trước khi thiết kế schema. Với mỗi loại dữ liệu, cần trả lời:

| Câu hỏi khảo sát | Ví dụ cần ghi nhận | Ý nghĩa đối với thiết kế |
| --- | --- | --- |
| Ứng dụng đọc bằng khóa nào? | `orderId`, `customerId`, `deviceId` + khoảng thời gian | Quyết định khóa truy cập, chỉ mục và partition key |
| Đọc một thực thể hay nhiều thực thể liên quan? | Xem một đơn hàng; duyệt bạn của bạn | Phân biệt document lookup với graph traversal |
| Ghi mới hay cập nhật tại chỗ? | Append sự kiện; tăng bộ đếm; sửa thuộc tính hồ sơ | Ảnh hưởng cách tổ chức bản ghi và khả năng tranh chấp |
| Dữ liệu có tăng bên trong một bản ghi? | Mảng `statusHistory` được nối thêm mỗi lần đổi trạng thái | Dễ tạo document hoặc giá trị lớn không giới hạn |
| Khóa và lưu lượng phân bố ra sao? | 1% thiết bị gửi 50% số sự kiện | Phát hiện hot key và hot partition |
| Dữ liệu sống bao lâu? | Session 30 phút; log 180 ngày; hồ sơ nhiều năm | Quyết định TTL, chính sách lưu giữ và dung lượng ổn định |
| Thao tác cần nhất quán ở mức nào? | Đọc ngay sau ghi; cập nhật đồng thời nhiều thực thể | Ảnh hưởng giao dịch, đường đọc/ghi và lựa chọn engine |

Ví dụ, API `GET /orders/{id}` cần đọc toàn bộ thông tin hiện tại của một đơn hàng. Nhưng API `GET /orders/{id}/events?from=...` cần đọc **dãy sự kiện theo thời gian**. Có thể lưu đơn hàng hiện tại trong một document và lưu lịch sử ở tập bản ghi riêng. Nếu nhúng toàn bộ lịch sử vào mảng `events` của một document, bản ghi sẽ ngày càng lớn dù thông tin đơn hàng cốt lõi không thay đổi.

## 2. Phân tích hình dạng dữ liệu

“Hình dạng” không chỉ là JSON có những trường nào. Cần khảo sát ít nhất sáu chiều sau:

1. **Cấu trúc:** phẳng, lồng nhau, dạng cột thưa (sparse), cặp khóa–giá trị hay mạng quan hệ.
2. **Biến thiên schema:** mọi bản ghi cùng trường hay mỗi loại khách hàng, sự kiện có những trường tùy chọn khác nhau; schema thay đổi nhanh đến mức nào.
3. **Quan hệ và cách điều hướng:** đọc một đối tượng trọn vẹn, join các đối tượng hay duyệt nhiều bước qua các cạnh.
4. **Cập nhật:** thay thế toàn bản ghi, cập nhật một vài trường, nối thêm một phần tử, tăng đếm hoặc chỉ ghi nối tiếp (append-only).
5. **Phân phối:** khóa nào phổ biến, số phần tử trong mảng, số sự kiện trên mỗi thiết bị, số quan hệ trên mỗi nút; đo cả phân vị cao và phần tử cực đại.
6. **Chiều thời gian:** trường nào tăng theo tuổi đối tượng, dữ liệu nào hết hạn, sự kiện đến trễ hay cần truy vấn theo cửa sổ thời gian.

### Hình dạng nào gợi ý mô hình nào?

| Hình dạng và truy vấn chủ đạo | Mô hình đáng thử | Điều cần kiểm tra |
| --- | --- | --- |
| Đối tượng có thuộc tính lồng nhau, thường đọc/cập nhật theo ID | Document trong **MongoDB** | Kích thước BSON, mảng tăng không giới hạn, chỉ mục, tính nguyên tử của cập nhật |
| Giá trị nhỏ, truy cập trực tiếp theo khóa, bộ đếm hoặc session có TTL | Key–value trong **Redis** | Tổng bộ nhớ, số khóa, overhead của cấu trúc dữ liệu, eviction và chính sách lưu bền |
| Dòng sự kiện có lưu lượng ghi lớn, truy vấn dự đoán được theo thực thể và thời gian | Wide-column trong **Cassandra** | Partition key, kích thước partition, hot partition, tombstone và compaction |
| Quan hệ thay đổi thường xuyên, cần duyệt nhiều bước qua đồ thị | Graph trong **Neo4j** | Số cạnh/nút, nút bậc rất cao, độ sâu duyệt và độ chọn lọc điểm bắt đầu |

Đây là **gợi ý để lập danh sách thử nghiệm**, không phải quy tắc một kiểu dữ liệu chỉ dùng được một sản phẩm. Chẳng hạn MongoDB có thể lưu sự kiện theo thời gian; Neo4j vẫn có thuộc tính dạng document nhỏ; Redis có nhiều cấu trúc dữ liệu. Quyết định cuối cùng phụ thuộc truy vấn thực tế và kết quả đo.

### Ví dụ: tách trường có kích thước bị chặn khỏi lịch sử tăng mãi

Thông tin hiện tại của đơn hàng thường có kích thước hữu hạn:

```json
{
  "orderId": "ORD-1001",
  "customerId": "C-42",
  "status": "PAID",
  "items": [{ "sku": "SKU-7", "quantity": 2, "unitPrice": 150000 }]
}
```

Trong khi đó, mỗi lần đổi trạng thái có thể thành một bản ghi sự kiện độc lập:

```json
{
  "orderId": "ORD-1001",
  "eventId": "EV-9381",
  "eventTime": "2026-11-01T09:30:00Z",
  "type": "STATUS_CHANGED",
  "from": "CREATED",
  "to": "PAID"
}
```

Thiết kế này cho phép đọc trạng thái hiện tại bằng khóa đơn hàng và đọc lịch sử theo `orderId` + thời gian. Nếu hai phần được lưu ở các hệ khác nhau, ứng dụng phải xác định rõ nguồn dữ liệu chuẩn, cơ chế đồng bộ và cách xử lý khi một bước ghi thất bại. Việc tách bản ghi giải quyết vấn đề tăng kích thước; tự nó không bảo đảm tính nhất quán xuyên các kho.

## 3. Đo kích thước bản ghi đúng cách

Kích thước **payload logic** là số byte của nội dung ứng dụng; **kích thước lưu trữ vật lý** còn chịu tác động của metadata, khóa, chỉ mục, định dạng mã hóa, nén, phiên bản dữ liệu, cấu trúc phân vùng và bản sao. Cần tránh lấy độ dài một chuỗi JSON rồi coi đó là số byte đĩa hoặc byte RAM của database.

Thay vì chỉ dùng giá trị trung bình, đo **P50, P95, P99, cực đại** cho kích thước bản ghi và cho số phần tử trong cấu trúc có thể tăng:

| Thước đo | Câu hỏi được trả lời |
| --- | --- |
| Trung bình | Dùng để ước tính khối lượng logic tổng thể trong điều kiện đại diện |
| P50 | Một bản ghi điển hình lớn bao nhiêu? |
| P95/P99 | Đuôi phân phối có gây quá tải bộ nhớ, truyền mạng hoặc độ trễ không? |
| Max, kích thước theo tuổi | Có document, value, partition hoặc nút tăng bất thường không? |
| Số bản ghi/khóa và số cạnh/nút | Có tập trung dữ liệu quá nhiều vào một khóa hoặc một nút không? |

Ví dụ cùng có trung bình 2 KB nhưng tập A gần như toàn bản ghi 2 KB, còn tập B có 99% bản ghi nhỏ và 1% bản ghi vài trăm KB. Tập B dễ phát sinh chi phí đọc/ghi và phân bổ bộ nhớ bất thường; trung bình không biểu hiện được rủi ro đó.

### Điểm cần đo theo từng loại lưu trữ

- **MongoDB:** đo kích thước BSON của document, số phần tử mảng, kích thước chỉ mục và working set. MongoDB giới hạn kích thước **một BSON document ở 16 MiB**; blob lớn nên được quản lý qua giải pháp phù hợp như GridFS hoặc object storage kèm tham chiếu. Không nên đợi document chạm giới hạn mới tách dữ liệu.
- **Redis:** đo byte thực tế mà key/value và cấu trúc dữ liệu chiếm trong RAM, kể cả overhead của nhiều khóa nhỏ, allocator và replication. TTL giúp giới hạn số khóa còn sống nhưng cần kiểm tra chính sách loại bỏ khóa và mức memory headroom.
- **Cassandra:** đo kích thước **partition** bên cạnh kích thước row; số row trong partition và phân bố theo partition key có thể quan trọng hơn kích thước một row. Phân vùng quá lớn hoặc quá nóng khiến đọc, compaction và phục hồi khó dự đoán.
- **Neo4j:** đo kích thước thuộc tính của node/relationship, số quan hệ trên node và số node/edge phải duyệt ở mỗi truy vấn. Một “supernode” có hàng triệu cạnh có thể gây vấn đề dù từng node nhỏ.

### Đo sơ bộ payload từ ứng dụng Java

Có thể lấy mẫu các đối tượng điển hình, serialize bằng Jackson rồi tính phân phối kích thước UTF-8. Đoạn mã sau **chỉ minh họa phép đo**, dữ liệu thật cần hàng nghìn mẫu đại diện cho nhiều nhóm người dùng và nhiều thời điểm:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

public class PayloadSizeCheck {
    public static void main(String[] args) throws Exception {
        List<Map<String, Object>> samples = List.of(
            Map.of("orderId", "O-1", "items", List.of(Map.of("sku", "A", "qty", 1))),
            Map.of("orderId", "O-2", "items", List.of(Map.of("sku", "B", "qty", 4))),
            Map.of("orderId", "O-3", "items", List.of(Map.of("sku", "C", "qty", 2)))
        );

        ObjectMapper mapper = new ObjectMapper();
        long[] bytes = new long[samples.size()];
        for (int i = 0; i < samples.size(); i++) {
            bytes[i] = mapper.writeValueAsBytes(samples.get(i)).length;
        }
        Arrays.sort(bytes);

        double average = Arrays.stream(bytes).average().orElse(0);
        int p95Index = Math.max(0, (int) Math.ceil(bytes.length * 0.95) - 1);
        System.out.printf("avg=%.1f bytes, p95=%d bytes, max=%d bytes%n",
                average, bytes[p95Index], bytes[bytes.length - 1]);
    }
}
```

Kích thước JSON UTF-8 trên đây **không bằng** kích thước BSON của MongoDB, encoding của Cassandra, dữ liệu Redis trong RAM hoặc cấu trúc lưu Neo4j. Sau bước ước lượng, phải ghi dữ liệu thử nghiệm bằng **driver Java thực tế**, đọc thống kê của hệ lưu trữ, kiểm tra kích thước chỉ mục, độ trễ và bộ nhớ/đĩa. Nếu cần P99 đáng tin cậy, phải có đủ mẫu và tách phân phối theo từng loại bản ghi; ba mẫu trong ví dụ chỉ để minh họa cách tính.

## 4. Ước tính tăng trưởng theo thời gian

Cần tách bốn đại lượng:

1. **Tốc độ phát sinh:** số bản ghi mới mỗi giây/ngày, phân biệt trung bình và đỉnh.
2. **Kích thước mỗi bản ghi:** trung bình và đuôi phân phối; lưu ý bản ghi có thể lớn dần do cập nhật hoặc mảng nối thêm.
3. **Thời gian lưu giữ:** số ngày, TTL, chính sách archive, xóa và tuân thủ lưu trữ.
4. **Chi phí vận hành:** replication, chỉ mục, nén, compaction, snapshot, headroom và quá trình mở rộng/migration.

Với loại sự kiện có kích thước tương đối ổn định:

```text
Logical bytes/ngày ≈ số sự kiện/ngày × byte logic trung bình/sự kiện
Logical bytes còn sống ≈ tổng logical bytes của các ngày nằm trong retention
Bytes cluster ước lượng ≈ logical bytes còn sống × hệ số vật lý × số bản sao
                         + chỉ mục và phần chiếm dụng vận hành chưa tính vào hệ số
Dung lượng cần cấp ≈ bytes cluster ước lượng / mức sử dụng mục tiêu
```

“Hệ số vật lý” phải đo trên dữ liệu và engine thực tế: nén có thể giảm dung lượng, còn metadata hay cơ chế lưu trữ có thể tăng dung lượng. Chỉ mục và bản sao phải được tính đúng một lần; tránh cộng trùng khi dùng số liệu đo toàn cluster. Sao lưu nằm ngoài cluster cần dự toán riêng.

**Ví dụ định lượng:** dịch vụ Java nhận `2.000.000` sự kiện/ngày, trung bình `1,5 KB` mỗi sự kiện (dùng KB thập phân), giữ `180 ngày`, không có tăng trưởng trong khoảng này.

| Đại lượng | Cách tính | Kết quả xấp xỉ |
| --- | --- | ---: |
| Payload logic/ngày | 2.000.000 × 1,5 KB | 3 GB/ngày |
| Payload logic còn sống | 3 GB × 180 | 540 GB |
| Ba bản sao, trước overhead/nén | 540 GB × 3 | 1,62 TB |
| Tốc độ ghi trung bình | 2.000.000 / 86.400 | 23,1 sự kiện/giây |
| Đỉnh gấp 20 lần trung bình | 23,1 × 20 | 463 sự kiện/giây |

Con số 1,62 TB **chưa phải dung lượng cần mua**: còn phụ thuộc nén, chỉ mục, compaction, hệ số dự phòng, backup và phân bố dữ liệu giữa các node. Tốc độ ghi đỉnh cũng phải được đo theo cửa sổ vài giây/phút, không chỉ suy từ số bản ghi mỗi ngày. Nếu lưu lượng tăng 30% mỗi năm, cùng một cửa sổ giữ 180 ngày sẽ chứa nhiều sự kiện hơn khi sang năm; không được lấy 540 GB làm dự báo cố định.

Với một đối tượng tăng kích thước qua từng lần cập nhật, cần mô hình thêm:

```text
Size(object, t) ≈ size_ban_đầu + số_phần_tử_tăng_đến_t × byte_mỗi_phần_tử
```

Ví dụ một mảng thêm 500 byte mỗi ngày sẽ tăng khoảng 182,5 KB/năm cho **mỗi đối tượng**, chưa kể overhead; nếu có 1 triệu đối tượng thì phần tăng này đã đáng kể. Đối với Redis, TTL có thể làm tổng bộ nhớ đi vào trạng thái ổn định; đối với Cassandra, xóa/TTL vẫn phát sinh tombstone và cần thời gian compaction để thu hồi dung lượng; đối với document, mảng tăng liên tục có thể đòi hỏi tách thành tập bản ghi riêng.

Để dự báo sát hơn, lập ba kịch bản: **cơ sở**, **lưu lượng tăng nhanh**, **có đỉnh bất thường**. Mỗi kịch bản nên nêu số người dùng/thiết bị, bản ghi trên mỗi người mỗi ngày, thay đổi kích thước payload, retention và chi phí sao lưu. Xem xét cả việc dữ liệu lịch sử được cập nhật hoặc xóa, chứ không giả định mọi thứ chỉ được append.

## 5. Chuyển kết quả khảo sát thành phương án NoSQL

### MongoDB: ranh giới document phải phù hợp với ranh giới đọc và cập nhật

MongoDB hợp lý khi phần lớn truy vấn lấy một aggregate theo ID và các trường liên quan thường được sử dụng cùng nhau. Có thể nhúng tập dữ liệu con **nhỏ, có giới hạn** để giảm số lượt truy vấn. Khi một mảng tăng theo giao dịch hoặc thời gian, hãy cân nhắc lưu phần đó dưới dạng các document riêng, với chỉ mục phục vụ truy vấn thường dùng.

Cần thử nghiệm P95/P99 kích thước document, số trường tùy chọn, độ chọn lọc của chỉ mục, tốc độ cập nhật và mức tăng của working set. Nếu triển khai sharding, phải xem việc phân bố shard key có tạo ra điểm nóng do ghi tập trung theo thời gian hay không.

### Redis: đo số khóa và byte trong RAM, cùng thời gian sống

Redis thường phù hợp để lưu session, cache kết quả hoặc giá trị đọc qua khóa với độ trễ thấp. Một triệu khóa rất nhỏ vẫn có overhead đáng kể; một vài giá trị lớn có thể làm tăng độ trễ thao tác và áp lực truyền dữ liệu. Đo tổng số key còn sống, phân bố TTL, bộ nhớ thực tế cho từng loại giá trị, peak memory và hành vi khi gần giới hạn bộ nhớ.

Không nên mặc định Redis là nơi lưu dữ liệu nguồn lâu dài chỉ vì truy cập nhanh. Nếu dùng Redis làm nguồn dữ liệu chính, phải thiết kế rõ durability, persistence/replication và quy trình phục hồi phù hợp với mức mất dữ liệu chấp nhận được.

### Cassandra: thiết kế partition theo truy vấn và kiểm soát độ phình

Với dữ liệu sự kiện thiết bị, chỉ dùng partition key `tenantId` có thể dồn tất cả dữ liệu của tenant lớn vào một partition. Một phương án thử nghiệm là dùng `(tenantId, deviceId, dayBucket)` làm các thành phần partition key, rồi sắp xếp sự kiện theo `eventTime` trong clustering columns. Cách này hỗ trợ truy vấn một thiết bị trong một ngày; truy vấn nhiều ngày cần truy cập nhiều partition và tổng hợp ở ứng dụng.

Nếu một thiết bị có lưu lượng cực cao, có thể cần bucket theo giờ hoặc bổ sung phân mảnh có kiểm soát. Cần kiểm tra cả số partition phải đọc cho một yêu cầu và kích thước partition P99. TTL giúp giới hạn dữ liệu còn sống nhưng có thể tạo nhiều tombstone; thử nghiệm ghi, đọc và compaction trên dữ liệu có TTL đại diện.

### Neo4j: hình dạng quan hệ và độ phân nhánh mới là trọng tâm

Với bài toán “tìm sản phẩm được mua bởi bạn của bạn” hay “đường đi ngắn giữa hai thực thể”, số lượng node đơn lẻ chưa mô tả đủ tải. Cần đo số relationship trên mỗi node, bậc nút cực đại, độ sâu traversal, độ chọn lọc của truy vấn tìm node xuất phát và tần suất cập nhật cạnh.

Chọn mô hình graph khi quan hệ và phép duyệt thực sự là truy vấn chủ đạo. Nếu ứng dụng chỉ đọc hồ sơ theo ID, biểu diễn mọi thứ thành graph có thể làm hệ thống phức tạp hơn mà không mang lại lợi ích đo được.

## 6. Ví dụ: thiết kế dữ liệu cho một nền tảng bán hàng

Một hệ thống Java xử lý các chức năng: xem đơn hàng, giữ session đăng nhập, lưu sự kiện giao hàng và gợi ý các sản phẩm có quan hệ. Bốn nhóm dữ liệu có đặc tính rất khác nhau:

| Nhóm dữ liệu | Hình dạng và tăng trưởng | Truy vấn chính | Hướng thiết kế để thử |
| --- | --- | --- | --- |
| Đơn hàng hiện tại | Document có danh sách mặt hàng thường giới hạn; số đơn tăng theo khách | Lấy đơn bằng ID, tra các đơn gần đây của khách | MongoDB, nhúng `items` nhưng tách lịch sử trạng thái tăng không giới hạn |
| Session | Key–value nhỏ, nhiều lần đọc/ghi, tự hết hạn | Lấy theo session ID, gia hạn hoặc xóa | Redis với TTL và giám sát số khóa/bộ nhớ |
| Sự kiện giao hàng | Append-only, tăng liên tục, cần giữ 180 ngày | Đọc theo đơn/thiết bị và thời gian | Cassandra với partition theo truy vấn và bucket thời gian; MongoDB cũng cần được thử nếu quy mô phù hợp |
| Quan hệ giữa sản phẩm | Node/cạnh, số liên kết biến thiên | Duyệt sản phẩm liên quan nhiều bước | Neo4j khi traversal phức tạp là yêu cầu trọng tâm |

Bảng chỉ là **tập giả thuyết**. Không bắt buộc một hệ thống phải dùng cả bốn database. Nếu yêu cầu nhỏ, cách đơn giản hơn có thể tốt hơn: ít hệ thống vận hành, ít đồng bộ dữ liệu, ít loại driver và ít điểm lỗi. Ngược lại, khi tách kho, ứng dụng phải xác định độ nhất quán mong muốn và cơ chế xử lý ghi thất bại giữa các kho.

Trong Java, lớp truy cập dữ liệu cần thể hiện rõ truy vấn mục tiêu. Chẳng hạn, thay vì viết hàm chung chung `findAllEvents()` rồi lọc trên bộ nhớ, hãy thiết kế lời gọi như `findEvents(orderId, from, to, pageSize)` và bảo đảm khóa/partition hỗ trợ thao tác đó. Driver, timeout, retry, idempotency và kích thước trang kết quả phải được thử dưới tải tương đương sản xuất. Retry một thao tác ghi không idempotent có thể làm tăng đếm hoặc tạo bản ghi trùng, bất kể lựa chọn lưu trữ nào.

## 7. Quy trình đánh giá và kiểm chứng

Một quyết định chọn kho dữ liệu nên đi kèm hồ sơ đo và một phép thử có thể lặp lại:

1. **Lấy mẫu đại diện:** thu thập (hoặc tổng hợp mô phỏng có kiểm soát) nhiều loại dữ liệu, gồm bản ghi P99, thực thể lâu đời, tenant lớn và các trường tùy chọn. Ẩn dữ liệu nhạy cảm trong tập thử.
2. **Thống kê hình dạng:** số trường, độ sâu lồng nhau, số item trong mảng, số sự kiện/khóa, số cạnh/node, top khóa nóng và các truy vấn phổ biến.
3. **Đo kích thước:** đo payload từ Java, ghi bằng driver của từng ứng viên, rồi thu kích thước dữ liệu, chỉ mục, bộ nhớ hoặc partition thực tế. Tách dữ liệu logic, dữ liệu vật lý và dung lượng nhân bản.
4. **Dự báo:** tính ngày hiện tại, 6 tháng, 1 năm và thời điểm lưu lượng tăng đột biến; áp dụng retention và dự tính yêu cầu mở rộng, backup, phục hồi.
5. **Chạy tải điển hình:** thử đồng thời đọc, ghi, cập nhật, truy vấn phân trang, key nóng, phân vị payload cao và TTL/xóa. Đo thông lượng, latency P95/P99, lỗi, GC phía Java và mức tải hệ lưu trữ.
6. **Ghi quyết định:** nêu mô hình được chọn, truy vấn được tối ưu, đánh đổi về consistency, giới hạn đã quan sát, phương án khi kích thước hoặc lưu lượng tăng vượt dự báo.

| Tín hiệu khi thử nghiệm | Diễn giải và hành động khả dĩ |
| --- | --- |
| P99 document tăng rất nhanh theo tuổi đơn hàng | Xem lại mảng lịch sử, tách event và giới hạn kích thước aggregate |
| Redis memory tăng dù số session mới ổn định | Kiểm tra TTL, key không hết hạn, kích thước giá trị và overhead thực |
| Cassandra có ít partition rất lớn hoặc quá nóng | Đổi/bổ sung bucket trong partition key và đo lại fan-out truy vấn |
| Neo4j truy vấn chậm ở một số node có nhiều cạnh | Kiểm tra điểm xuất phát, độ chọn lọc và cách mô hình quan hệ |
| Dung lượng ổn nhưng độ trễ đỉnh vượt mục tiêu | Xem phân phối khóa, kích thước truy vấn, chỉ mục, working set và contention |

Không có ngưỡng kích thước hay thông lượng “tốt cho mọi ứng dụng”. Một partition 20 MB, document 2 MB hoặc giá trị cache 50 KB có thể phù hợp trong workload này nhưng không phù hợp trong workload khác. Sử dụng giới hạn kỹ thuật chính thức làm rào chắn, đồng thời sử dụng **SLO và kết quả benchmark của chính hệ thống** để quyết định ngưỡng vận hành.

## 8. Bài tập áp dụng

Một ứng dụng Java thu thập vị trí của `50.000` xe. Mỗi xe gửi `12` bản ghi/phút, mỗi bản ghi trung bình `800 byte` (định nghĩa byte payload logic), giữ dữ liệu 30 ngày. API chính là “lấy lịch sử của một xe trong khoảng 2 giờ”.

**Yêu cầu:** (a) tính bản ghi/giây trung bình và dung lượng logic trong 30 ngày; (b) đề xuất khóa truy vấn và bucket thời gian; (c) nêu ba phép đo cần thực hiện trước khi chọn MongoDB hoặc Cassandra.

**Gợi ý đối chiếu:** `50.000 × 12 / 60 = 10.000` bản ghi/giây trung bình; mỗi ngày có `864.000.000` bản ghi, tương đương `691,2 GB` payload logic/ngày; 30 ngày khoảng `20,736 TB` logic, chưa tính nén, chỉ mục và bản sao. Truy vấn chủ đạo có thể dùng `vehicleId` kết hợp bucket ngày/giờ và sắp xếp theo timestamp. Cần đo phân phối sự kiện theo xe (đặc biệt xe gửi nhiều bất thường), kích thước partition/document và số bucket phải đọc trong một truy vấn 2 giờ; cuối cùng chạy thử đỉnh ghi và độ trễ truy vấn với retention/TTL thực tế.

**Điểm cần ghi nhớ:** quyết định chọn document, key–value, wide-column hay graph chỉ đáng tin cậy khi hình dạng và cách truy cập được mô tả bằng số liệu; kích thước được đo theo phân phối; và tăng trưởng được tính cả theo **dung lượng còn sống** lẫn **tải đọc/ghi đỉnh**.
