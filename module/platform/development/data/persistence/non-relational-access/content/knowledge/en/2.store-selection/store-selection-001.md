# Xuất phát từ câu hỏi nghiệp vụ và mẫu đọc ghi thay vì tên sản phẩm

## 1. Vì sao phải bắt đầu từ nghiệp vụ?

Khi xây dựng ứng dụng Java, một câu hỏi thường gặp là: *“Nên dùng MongoDB, Redis, Cassandra hay Neo4j?”* Câu hỏi này đến quá sớm. Tên sản phẩm không cho biết dữ liệu sẽ được sử dụng như thế nào, người dùng chờ kết quả bao lâu, điều gì phải đúng ngay sau khi ghi, hoặc hệ thống sẽ xử lý thế nào khi một nút gặp lỗi.

Một điểm khởi đầu có ích hơn là: **“Người dùng cần làm gì, và để hoàn thành hành động đó, ứng dụng phải đọc hoặc ghi những dữ liệu nào?”** Từ câu trả lời, ta mới xác định được mô hình dữ liệu, chỉ mục, cách phân vùng, giao dịch, mức nhất quán, giới hạn độ trễ và cuối cùng là công nghệ lưu trữ.

Trong phạm vi **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ta khảo sát cách Java truy cập các kho NoSQL dạng document, key-value, wide-column và graph. Bài này tập trung vào *phương pháp lựa chọn*: biến yêu cầu nghiệp vụ thành các mẫu đọc/ghi có thể đo lường, rồi đối chiếu với đặc tính của từng loại kho. Việc học driver, cấu hình kết nối và thao tác cụ thể sẽ dễ hơn khi đã biết vì sao cần các thao tác đó.

Sau bài này, bạn có thể:

- Chuyển một yêu cầu nghiệp vụ thành các câu hỏi dữ liệu và mẫu truy cập rõ ràng.
- Nhận diện thao tác cần tra cứu theo khóa, lọc và sắp xếp, cập nhật nguyên tử, quét theo thời gian hoặc duyệt quan hệ.
- Phân biệt **ràng buộc bắt buộc** (tính đúng đắn, bảo mật, khả năng khôi phục) với **mục tiêu tối ưu** (độ trễ, thông lượng, chi phí).
- Hình thành giả thuyết lựa chọn MongoDB, Redis, Cassandra, Neo4j hoặc kho quan hệ, rồi kiểm chứng giả thuyết bằng dữ liệu và phép đo.

## 2. Từ câu hỏi nghiệp vụ đến hợp đồng truy cập dữ liệu

Xét một nền tảng thương mại điện tử có các tính năng: xem sản phẩm, thêm vào giỏ hàng, đặt hàng, theo dõi đơn, ghi nhận sự kiện truy cập và gợi ý sản phẩm từ quan hệ người dùng. Câu “hệ thống cần lưu sản phẩm và đơn hàng” chưa đủ để thiết kế lưu trữ.

Hãy hỏi theo từng **hành động nghiệp vụ**:

1. **Ai** thực hiện hành động và được phép thấy hoặc sửa dữ liệu nào?
2. **Dữ liệu đầu vào** là gì: mã sản phẩm, mã khách hàng, khoảng thời gian, điều kiện lọc hay một tập quan hệ?
3. **Kết quả** cần trả về gồm những trường nào, theo thứ tự nào và với giới hạn bao nhiêu bản ghi?
4. **Thao tác ghi** làm thay đổi một thực thể hay nhiều thực thể? Có quy tắc nào phải giữ đúng đồng thời không?
5. **Thời điểm phải nhìn thấy thay đổi** là ngay sau khi ghi, sau vài giây, hay có thể trễ lâu hơn?
6. **Tải và phân bố dữ liệu** ra sao: tần suất đọc/ghi, kích thước mỗi bản ghi, tăng trưởng, truy cập dồn vào vài khóa phổ biến?
7. **Khi có lỗi** thì điều gì được phép xảy ra: thử lại, đọc dữ liệu cũ, xử lý trùng sự kiện, tạm ngừng chức năng hay từ chối giao dịch?

Một mẫu truy cập (*access pattern*) có thể mô tả bằng hợp đồng:

> **Đầu vào** → **bộ lọc/khóa truy cập** → **thứ tự và giới hạn** → **dữ liệu trả về hoặc thay đổi** → **yêu cầu tính đúng đắn, độ trễ, tải và hành vi khi lỗi**.

Ví dụ, “khách hàng xem lịch sử đơn hàng” nên được viết cụ thể hơn:

> Với `customerId`, trả tối đa 20 đơn mới nhất của chính khách hàng đó, sắp xếp giảm dần theo `createdAt` và có con trỏ lấy trang tiếp theo. Kết quả chỉ gồm mã đơn, thời gian, tổng tiền và trạng thái. Quyền truy cập phải được xác thực theo khách hàng. Trạng thái vừa cập nhật cần được nhìn thấy trong thời gian phù hợp với cam kết sản phẩm.

Mô tả trên chỉ ra nhiều quyết định kỹ thuật: cần tra cứu theo `customerId`, cần chỉ mục hỗ trợ thứ tự thời gian, cần giới hạn kết quả, cần phân trang ổn định và cần làm rõ độ mới của dữ liệu. Nếu chỉ ghi “danh sách đơn hàng”, ta dễ tạo truy vấn quét toàn bộ tập dữ liệu rồi mới lọc trong ứng dụng.

### 2.1. Bảng mẫu truy cập cho một hệ thống giả định

Các con số dưới đây chỉ là **giả định để luyện thiết kế**, không phải mức hiệu năng mặc định của bất kỳ cơ sở dữ liệu nào.

| Mã | Câu hỏi hoặc hành động nghiệp vụ | Mẫu đọc/ghi chủ đạo | Ràng buộc cần làm rõ |
| --- | --- | --- | --- |
| P1 | Xem chi tiết sản phẩm | Đọc một đối tượng theo `productId`; sản phẩm phổ biến bị đọc lặp lại nhiều lần | Độ mới của giá/tồn kho, khóa nóng, độ trễ đọc |
| P2 | Xem 20 đơn mới nhất của khách | Lọc theo `customerId`, sắp theo `createdAt`, phân trang | Quyền truy cập, chỉ mục, cập nhật trạng thái mới nhất |
| P3 | Thêm một sản phẩm vào giỏ | Đọc–sửa–ghi dữ liệu giỏ theo `customerId`, có thể đặt thời hạn hết hạn | Ghi đồng thời, mất phiên, khôi phục khi lỗi |
| P4 | Xác nhận đơn và giữ tồn kho | Ghi đơn, kiểm tra và giữ số lượng hàng, chống ghi trùng | **Không bán vượt tồn**, nguyên tử hoặc phối hợp giao dịch |
| P5 | Ghi nhận lượt truy cập | Ghi nối tiếp sự kiện với lưu lượng lớn, đọc theo người dùng hoặc khoảng thời gian | Dung lượng, thời gian lưu, trễ chấp nhận được, ghi trùng |
| P6 | Tìm người quen qua nhiều bậc | Bắt đầu từ người dùng, duyệt các cạnh theo hướng và điều kiện | Độ sâu duyệt, độ phân nhánh, quyền riêng tư |

Một hệ thống có thể có nhiều mẫu truy cập cùng một thực thể. Ví dụ, “đơn hàng” được tạo theo `orderId`, được liệt kê theo `customerId` và thời gian, được tra cứu để đối soát theo `paymentReference`. **Thiết kế chỉ tối ưu cho cách ghi đơn hàng có thể khiến hai cách đọc còn lại rất đắt.**

### 2.2. Ghi ra các giả định chưa biết

Đừng biến ước lượng thành sự thật. Trong tài liệu thiết kế, tách ba nhóm thông tin:

| Loại | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Đã xác nhận | Mỗi khách chỉ được xem đơn của chính mình | Đưa vào điều kiện truy vấn và kiểm tra phân quyền |
| Giả định | 95% lượt xem sản phẩm đọc cùng một tập sản phẩm phổ biến | Đo từ log hoặc dùng dữ liệu thử nghiệm có độ lệch tương ứng |
| Chưa quyết định | Sau khi trả tiền, trang lịch sử có được chậm cập nhật 3 giây không? | Hỏi chủ sản phẩm; xác định cam kết trước khi chọn phương án nhất quán |

Khi có số liệu, hãy ghi rõ khoảng thời gian đo và phân vị độ trễ (`p95`, `p99`) thay vì chỉ ghi “nhanh”. Trung bình thấp vẫn có thể che khuất trải nghiệm tệ của một nhóm người dùng.

## 3. Mẫu đọc quyết định cấu trúc tra cứu

Kho dữ liệu chỉ trả lời hiệu quả những dạng truy vấn mà mô hình lưu trữ và cơ chế tra cứu của nó hỗ trợ. Để đánh giá một mẫu đọc, tối thiểu phải xác định:

- **Điểm vào**: khóa duy nhất, tập giá trị, thuộc tính cần lọc, khoảng thời gian hay nút bắt đầu trong đồ thị.
- **Điều kiện lọc**: bằng nhau, nằm trong khoảng, nhiều điều kiện kết hợp hoặc tìm kiếm văn bản.
- **Sắp xếp và phân trang**: trường nào, tăng hay giảm, giới hạn, con trỏ và cách xử lý bản ghi mới xuất hiện giữa hai lần đọc.
- **Hình dạng kết quả**: một đối tượng, danh sách ngắn, tập hợp lớn, phép tổng hợp hay một đường đi/tiểu đồ thị.
- **Mức phân tán**: truy vấn tác động đến một khóa phân vùng, nhiều phân vùng hay toàn bộ tập dữ liệu.

Ví dụ, `GET /customers/{id}/orders?limit=20` nghe đơn giản, nhưng nếu dữ liệu được phân vùng ngẫu nhiên theo `orderId`, việc tìm đơn theo `customerId` có thể phải hỏi rất nhiều phân vùng. Ngược lại, khi đồng định vị các đơn theo khách hàng, cần tiếp tục cân nhắc khách hàng có lượng đơn bất thường lớn và giới hạn kích thước phân vùng.

Chỉ mục là một **chi phí có chủ đích**: giúp tăng tốc một số cách đọc nhưng tiêu thụ dung lượng và làm phát sinh thêm công việc lúc ghi. Không nên lập chỉ mục mọi trường “để phòng khi cần”; hãy gắn mỗi chỉ mục với truy vấn cụ thể và đo độ chọn lọc cùng chi phí duy trì.

### Ví dụ: truy vấn lịch sử đơn hàng trên document store

Nếu dùng MongoDB, một thiết kế giả định có thể lưu mỗi đơn hàng thành một document, với các trường `customerId`, `createdAt`, `status`, `totalAmount`. Mẫu đọc P2 gợi ý chỉ mục ghép:

```javascript
db.orders.createIndex({ customerId: 1, createdAt: -1, _id: -1 });

db.orders.find(
  { customerId: "c-101" },
  { _id: 1, createdAt: 1, status: 1, totalAmount: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
```

Đây là ví dụ về **sự liên hệ giữa truy vấn và chỉ mục**, chưa phải lời khuyên chọn MongoDB. Trong môi trường thật, cần dùng `explain` để xác minh kế hoạch truy vấn, lượng dữ liệu phải đọc và hiệu quả của chỉ mục. Muốn phân trang qua nhiều lần gọi, dùng cặp `(createdAt, _id)` của bản ghi cuối làm con trỏ và bổ sung điều kiện “nhỏ hơn cặp này” tương ứng với thứ tự giảm dần. Cần xử lý rõ bản ghi có cùng thời điểm tạo và các thay đổi giữa các trang.

Nếu yêu cầu nghiệp vụ lại là “liệt kê tất cả đơn đang lỗi trên toàn hệ thống theo mức ưu tiên” thì chỉ mục trên không đủ. Đó là **một mẫu truy cập khác**, cần được khảo sát riêng.

## 4. Mẫu ghi quyết định ranh giới nguyên tử và xử lý lỗi

Mẫu ghi phải mô tả **điều kiện trước khi ghi**, **thay đổi**, **bất biến sau khi ghi** (*invariant*) và **hành vi khi thử lại**.

Ví dụ: “Giữ 2 sản phẩm từ tồn kho” có bất biến `availableStock >= 0`. Nếu hai khách đặt mua đồng thời, thao tác “đọc tồn kho → trừ ở Java → ghi lại” có thể gây mất cập nhật nếu thiếu cơ chế đồng bộ. Cần một thao tác cập nhật có điều kiện hoặc giao dịch thích hợp tại nơi giữ tồn kho có thẩm quyền.

Tương tự, “tạo đơn” thường liên quan nhiều bản ghi: đơn hàng, tồn kho, thanh toán, lịch sử nghiệp vụ. Việc một kho hỗ trợ cập nhật nguyên tử **một đối tượng** không tự động đảm bảo một quy trình qua **nhiều đối tượng và nhiều dịch vụ** được thực hiện nguyên tử.

Hãy phân loại yêu cầu ghi:

| Câu hỏi | Ví dụ | Hệ quả thiết kế |
| --- | --- | --- |
| Thay đổi một đối tượng hay nhiều đối tượng? | Cập nhật trạng thái một đơn so với cập nhật đơn và tồn kho | Xem phạm vi nguyên tử và giao dịch thực tế |
| Có cần điều kiện kiểm tra–ghi không? | Chỉ trừ kho nếu còn đủ số lượng | Dùng atomic conditional update, giao dịch hoặc cơ chế tương đương |
| Lệnh có thể được gửi lại không? | Client timeout khi đã tạo đơn | Dùng `idempotencyKey`, ràng buộc duy nhất và lưu kết quả đã xử lý |
| Có thể chấp nhận cập nhật bất đồng bộ không? | Cập nhật bộ đếm lượt xem | Hàng đợi hoặc ghi theo lô có thể phù hợp |
| Mất dữ liệu trong sự cố có chấp nhận được không? | Giỏ tạm so với thanh toán đã xác nhận | Xác định yêu cầu độ bền, sao lưu và khôi phục |

**Phân biệt ba khái niệm:**

- *Atomicity*: một phạm vi thao tác được thực hiện trọn vẹn hoặc không thực hiện.
- *Consistency*: có thể chỉ tính toàn vẹn nghiệp vụ, hoặc mức nhất quán của các lượt đọc/ghi trong hệ phân tán; phải nói rõ đang dùng nghĩa nào.
- *Durability*: dữ liệu đã được xác nhận ghi tồn tại qua các loại sự cố theo cam kết của cấu hình và hệ thống.

Một phản hồi thành công từ API không thể được coi là bằng chứng về cả ba tính chất nếu chưa xác định điểm commit, cơ chế xác nhận ghi, cấu hình sao chép và cách xử lý retry.

## 5. Gắn mẫu truy cập với mô hình kho dữ liệu

Các tên sản phẩm dưới đây là **ứng viên để kiểm thử**, không phải bảng xếp hạng tuyệt đối.

| Mô hình / ví dụ | Khi mẫu truy cập gợi ý nên khảo sát | Câu hỏi phải kiểm chứng |
| --- | --- | --- |
| **Document – MongoDB** | Đọc/ghi đối tượng có cấu trúc lồng nhau; thường lấy cả đối tượng; truy vấn theo trường và chỉ mục; schema cần phát triển có kiểm soát | Document có ranh giới phù hợp không? Chỉ mục phục vụ đủ đường đọc không? Giao dịch nhiều document có cần thiết và tốn kém không? |
| **Key-value – Redis** | Tra theo khóa, dữ liệu tạm, phiên, cache, bộ đếm và thao tác đơn giản cần độ trễ thấp | Có chấp nhận giá trị hết hạn/cũ không? Cần cơ chế lưu bền nào? Cache miss, eviction, hot key và đồng bộ với nguồn chính xử lý ra sao? |
| **Wide-column – Cassandra** | Lượng ghi lớn, truy cập dự đoán trước theo khóa phân vùng và thứ tự clustering, triển khai phân tán nhiều nút | Khóa phân vùng có phân bố đều không? Truy vấn có được thiết kế quanh partition không? Cần mức nhất quán nào, chịu được tombstone và hoạt động sửa chữa dữ liệu ra sao? |
| **Graph – Neo4j** | Truy vấn phụ thuộc các mối quan hệ, đường đi hoặc duyệt nhiều bước; cấu trúc quan hệ có ý nghĩa nghiệp vụ | Độ sâu và độ phân nhánh có giới hạn không? Truy vấn bắt đầu từ đâu? Duyệt qua nút bậc rất cao có vượt ngân sách độ trễ không? |
| **Relational – ví dụ PostgreSQL** | Quan hệ có cấu trúc, giao dịch nhiều bảng và ràng buộc toàn vẹn mạnh; SQL đáp ứng tốt các mẫu đọc/ghi | Có thực sự tồn tại vấn đề cần đổi mô hình lưu trữ không? Chỉ mục, phân vùng hoặc thiết kế lại truy vấn đã giải quyết được chưa? |

Không nên suy diễn rằng document store không có giao dịch, Redis luôn mất dữ liệu, Cassandra luôn nhất quán cuối cùng, hoặc graph database chỉ dùng cho mạng xã hội. Các hệ thống có tính năng, cấu hình và đánh đổi khác nhau; **đúng chức năng phải được kiểm chứng theo phiên bản, cấu hình triển khai và tải cụ thể**.

### 5.1. Ba bẫy khi lựa chọn quá sớm

**Bẫy 1: Chọn kho trước rồi ép nghiệp vụ khớp với nó.** Chẳng hạn, lưu mọi truy vấn vào một kho key-value có thể buộc ứng dụng tự xây dựng tập chỉ mục và phép kết hợp mà không ai chịu trách nhiệm duy trì nhất quán.

**Bẫy 2: Chỉ tối ưu thao tác ghi.** Một hệ thống ghi sự kiện rất nhanh nhưng màn hình tra cứu sự kiện theo người dùng lại phải quét toàn bộ dữ liệu là hệ thống chưa đáp ứng yêu cầu truy cập.

**Bẫy 3: Cho rằng sử dụng nhiều kho luôn tốt hơn.** Mỗi kho mới kéo theo đồng bộ dữ liệu, backup, vận hành, kiểm soát truy cập, quan sát lỗi và khó khăn khi khôi phục. Chỉ tách nhiều kho khi lợi ích đo được vượt chi phí phối hợp.

## 6. Tình huống thiết kế: một nghiệp vụ, nhiều mẫu truy cập

Giả sử nhóm phát triển Java có các yêu cầu sau:

**A. Giỏ hàng theo khách hàng.** Đọc bằng `customerId`, sửa một phần giỏ thường xuyên, dữ liệu có thể hết hạn sau một thời gian. Redis đáng để thử nếu mô hình giỏ cho phép dữ liệu tạm và nhóm đã xác định cách đồng bộ/khôi phục. Nếu mất giỏ sau sự cố là không thể chấp nhận, cần mô hình lưu bền và chính sách phục hồi tương ứng; không thể dùng nhãn “cache” để thay thế quyết định nghiệp vụ.

**B. Hồ sơ và lịch sử đơn hàng.** Màn hình thường lấy một document đơn hàng với các dòng hàng đã chốt, địa chỉ giao nhận tại thời điểm mua và trạng thái. MongoDB có thể phù hợp cho cách đọc theo đối tượng nếu dữ liệu trong document có vòng đời và kích thước hợp lý. Tuy nhiên, số lượng đơn của khách không nên tăng mãi trong *một* document khách hàng: danh sách đơn cần phân trang và có thể là tập document riêng. Nếu khâu đặt hàng cần ràng buộc nhiều thực thể chặt chẽ, hãy đánh giá giao dịch và cả phương án cơ sở dữ liệu quan hệ.

**C. Chuỗi sự kiện truy cập.** Hệ thống nhận liên tục các sự kiện; phần lớn truy vấn hỏi “các sự kiện gần đây của thiết bị X” hoặc “sự kiện trong ngày D”. Cassandra đáng khảo sát nếu truy vấn có thể mô hình hóa theo khóa phân vùng như `(deviceId, dayBucket)` và cột sắp xếp theo thời gian. Phải dự báo kích thước partition, xử lý sự kiện đến muộn và tránh partition quá nóng. Một truy vấn phân tích tự do trên toàn hệ thống có thể cần pipeline hoặc kho phân tích chuyên biệt.

**D. Phát hiện các tài khoản liên kết đáng ngờ.** Nếu câu hỏi chính là “từ tài khoản này, tìm những tài khoản chia sẻ thiết bị hoặc phương thức thanh toán trong tối đa ba bước”, Neo4j đáng thử vì cấu trúc quan hệ là trọng tâm. Cần giới hạn độ sâu, số quan hệ được duyệt và kiểm soát quyền truy cập, vì truy vấn từ một nút có rất nhiều cạnh vẫn có thể tốn kém.

Những kết luận này vẫn chỉ là **giả thuyết kiến trúc**. Tải thật, yêu cầu khôi phục, vận hành và chi phí có thể dẫn tới lựa chọn khác. Không nhất thiết phải triển khai bốn kho trong cùng sản phẩm.

### 6.1. Ví dụ Java: định nghĩa giao kèo nghiệp vụ trước adapter lưu trữ

Ở tầng ứng dụng, mô tả truy vấn mà nghiệp vụ cần, chưa buộc mã gọi một driver cụ thể:

```java
import java.time.Instant;
import java.util.List;

record OrderSummary(
    String orderId,
    Instant createdAt,
    String status,
    long totalAmountMinorUnits
) {}

record OrderPage(List<OrderSummary> items, String nextCursor) {}

interface OrderHistoryQuery {
    // customerId phải được xác thực và kiểm tra quyền ở biên ứng dụng.
    OrderPage latestForCustomer(String customerId, String cursor, int limit);
}

interface InventoryReservation {
    // Cài đặt phải đảm bảo không giữ vượt tồn và xử lý yêu cầu lặp.
    boolean tryReserve(String sku, int quantity, String idempotencyKey);
}
```

`OrderHistoryQuery` nhấn mạnh mẫu **lọc theo khách + lấy mới nhất + phân trang**. `InventoryReservation` nhấn mạnh **ghi có điều kiện + tính lặp an toàn**. Hai nhu cầu có thể dẫn tới cơ chế lưu trữ khác nhau; chính interface không bảo đảm tính nguyên tử hoặc idempotency. Adapter dùng MongoDB, Redis, Cassandra, Neo4j hay SQL phải triển khai đúng hợp đồng và được kiểm thử khi có truy cập đồng thời, timeout và retry.

Ở phía ứng dụng Java, `cursor` cần có định dạng được kiểm soát (có thể mã hóa và ký để tránh chỉnh sửa), `limit` phải được giới hạn, và `customerId` phải được đối chiếu với danh tính đã xác thực. Không được tin rằng có tham số `customerId` thì người dùng được phép xem dữ liệu đó.

### 6.2. Đọc và ghi cùng dữ liệu nhưng cần hình dạng khác nhau

Đối với một đơn hàng, luồng ghi có thể cần kiểm tra hạn mức, tồn kho và thanh toán; luồng đọc lịch sử chỉ cần 4 trường để hiển thị danh sách. Ta có thể cân nhắc:

```mermaid
flowchart LR
    U[Hành động người dùng] --> S[Dịch vụ Java]
    S --> W[Ghi: bảo vệ bất biến]
    W --> D[(Nguồn dữ liệu có thẩm quyền)]
    D --> P[Đồng bộ có kiểm soát]
    P --> R[(Mô hình đọc / cache nếu cần)]
    S --> Q[Đọc: lọc, sắp xếp, phân trang]
    Q --> R
```

Sơ đồ mô tả **một phương án tùy chọn**: tách mô hình đọc và ghi khi có lý do rõ ràng. Nếu chỉ một kho đã xử lý tốt cả hai, thêm mô hình đọc riêng có thể không đáng. Nếu tách, phải chỉ rõ dữ liệu nào là nguồn có thẩm quyền, cách phát thay đổi, khả năng đồng bộ lại, độ trễ cập nhật và hành vi khi bản sao chưa kịp cập nhật. Cơ chế outbox cùng xử lý sự kiện lặp an toàn có thể cần thiết trong các luồng phối hợp nhiều hệ thống.

## 7. Đặt các giới hạn đo được trước khi chọn công nghệ

Một kho dữ liệu được xem là phù hợp khi nó đáp ứng **toàn bộ điều kiện bắt buộc** và đạt mục tiêu vận hành với mức chi phí chấp nhận được.

| Khía cạnh | Câu hỏi kiểm chứng | Ví dụ tiêu chí chấp nhận do nhóm tự đặt |
| --- | --- | --- |
| Đúng đắn | Có giữ được bất biến khi hai yêu cầu ghi đồng thời? | Không có lần đặt hàng nào làm tồn kho âm trong bài thử cạnh tranh |
| Độ trễ | Người dùng chờ bao lâu ở tải bình thường và đỉnh? | `p95` đọc lịch sử đơn dưới 100 ms tại tải mục tiêu |
| Thông lượng | Hệ thống phục vụ bao nhiêu yêu cầu/giây? | Đạt lượng ghi dự báo và mức đỉnh ngắn hạn với headroom đã định |
| Độ mới của dữ liệu | Sau ghi bao lâu người đọc phải thấy kết quả? | Đọc lại đơn sau xác nhận hiển thị trạng thái đã cam kết |
| Khả dụng | Mất một nút hoặc lỗi mạng thì hệ thống hành xử ra sao? | Các thao tác được xác định rõ: thành công, từ chối hoặc thử lại an toàn |
| Phục hồi | Mất vùng lưu trữ, xóa nhầm hoặc lỗi ứng dụng thì mất bao nhiêu dữ liệu? | Có mục tiêu RPO/RTO, backup và lần phục hồi thử nghiệm thành công |
| Bảo mật | Ai được đọc/ghi, dữ liệu nhạy cảm lưu ở đâu? | Phân quyền, mã hóa, lưu dấu truy cập và thời hạn lưu được xác minh |
| Vận hành | Đội ngũ có giám sát, nâng cấp và khôi phục được không? | Có metric, cảnh báo, quy trình sự cố và người chịu trách nhiệm |

Các trị số trong cột ví dụ chỉ nhằm minh họa cách viết tiêu chí; không áp dụng mặc định cho mọi ứng dụng.

### 7.1. Kiểm tra dữ liệu và tải có tính đại diện

Benchmark trên vài nghìn bản ghi phân bố đều không phản ánh hệ thống có hàng trăm triệu bản ghi với vài khách hàng hoặc sản phẩm cực kỳ phổ biến. Bộ dữ liệu thử nghiệm cần mô phỏng:

- **Kích thước thực**: số đối tượng, kích thước trung bình và cực đại, số lượng quan hệ/cạnh, tốc độ tăng trưởng và thời gian lưu.
- **Phân bố không đều**: sản phẩm bán chạy, khóa nóng, khách hàng có lịch sử dài, nút đồ thị nhiều cạnh.
- **Đọc/ghi hỗn hợp**: thao tác đọc khi nền đang ghi, index đang được cập nhật, có TTL/expire hoặc quá trình compact/garbage collection.
- **Đường đi lỗi**: timeout sau khi đã ghi, retry trùng, khởi động lại node, replica chậm, mạng gián đoạn, cache miss, hết dung lượng dự phòng.
- **Đặc điểm truy vấn**: lấy trang đầu và trang sâu, quét theo thời gian, số lần duyệt quan hệ, trường dữ liệu cần trả về.

Với mỗi thử nghiệm, lưu cấu hình máy, sơ đồ triển khai, hệ số sao chép, dữ liệu đầu vào, truy vấn/driver, kết quả `p50/p95/p99`, tốc độ lỗi, mức sử dụng CPU, bộ nhớ, đĩa và mạng. Kết quả không có ngữ cảnh triển khai khó dùng để so sánh.

### 7.2. Chứng minh bằng truy vấn, không chỉ bằng nhãn tính năng

Với một ứng viên, thực hiện vòng đánh giá:

1. Viết truy vấn hoặc thao tác ghi thực sự cho từng mẫu P1–P6 phù hợp.
2. Chỉ ra khóa truy cập, chỉ mục hoặc partition được dùng và các giới hạn về phân trang.
3. Xem kế hoạch truy vấn, số bản ghi/partition phải quét và các thao tác mạng phát sinh.
4. Thử với tải và phân bố dữ liệu dự kiến, bao gồm trường hợp bất thường.
5. Mô phỏng ghi cạnh tranh, timeout, retry, mất kết nối và khôi phục.
6. Tính cả chi phí vận hành và khả năng đội ngũ duy trì hệ thống.

Ví dụ, với Cassandra, việc truy vấn nhanh theo `(deviceId, dayBucket)` không chứng minh rằng truy vấn tùy ý “lọc mọi sự kiện có `type = 'ERROR'` trong toàn cụm” cũng nhanh. Với Redis, latency đọc khóa thấp không chứng minh tính bền của dữ liệu đã ghi. Với MongoDB, có thể tạo chỉ mục không đồng nghĩa mọi tổ hợp bộ lọc/sắp xếp đều hiệu quả. Với Neo4j, một truy vấn hai bước trên đồ thị nhỏ không đại diện cho việc duyệt từ nút có hàng triệu quan hệ.

## 8. Lưu quyết định bằng một bản ghi kiến trúc ngắn

Để tránh quyết định dựa vào sở thích sản phẩm, nhóm có thể tạo *Architecture Decision Record* (ADR) cho từng nhóm dữ liệu quan trọng:

```text
Quyết định: Kho phục vụ lịch sử đơn hàng của khách

Nghiệp vụ:
  - Khách xem 20 đơn mới nhất và mở chi tiết một đơn.
  - Đơn đã xác nhận không được biến mất sau sự cố trong phạm vi cam kết.

Mẫu truy cập:
  - Q1: customerId -> 20 đơn mới nhất, phân trang theo thời gian + ID.
  - Q2: orderId -> một đơn; kiểm tra quyền sở hữu.
  - W1: tạo đơn; W2: thay đổi trạng thái có kiểm soát.

Bất biến:
  - Không xem đơn của khách khác.
  - Không ghi trùng đơn khi API được gọi lại cùng idempotencyKey.

Giả thuyết:
  - Dùng document theo từng order và chỉ mục cho Q1, Q2.
  - Đánh giá thêm cơ sở dữ liệu quan hệ nếu giao dịch nhiều thực thể
    là trung tâm của nghiệp vụ.

Kiểm chứng:
  - Truy vấn có dùng chỉ mục khi dữ liệu lớn và phân bố lệch?
  - Tải đọc/ghi hỗn hợp có đạt p95 mục tiêu?
  - Khi timeout/đứt kết nối, retry có tạo đơn trùng không?
  - Backup và restore có đáp ứng RPO/RTO?

Quyết định cuối: Chưa chọn cho đến khi có kết quả kiểm chứng.
```

ADR nên ghi thêm ngày quyết định, chủ sở hữu, phương án đã khảo sát và lý do loại từng phương án. Khi nghiệp vụ thay đổi, cần cập nhật cả mẫu truy cập và quyết định; không chỉ thêm một index hoặc kho mới để đối phó triệu chứng.

## 9. Bài luyện tập: chọn kho cho một tính năng mới

Một ứng dụng Java quản lý vận chuyển yêu cầu ba màn hình:

- Màn hình A: nhập `shipmentId`, hiển thị trạng thái hiện tại và 10 mốc vận chuyển gần nhất.
- Màn hình B: nhập `warehouseId` và ngày, liệt kê sự kiện quét kiện hàng theo thứ tự thời gian với khả năng phân trang; thiết bị đẩy sự kiện liên tục.
- Màn hình C: tìm chuỗi chuyển tiếp từ một kho tới kho khác, có thể đi qua nhiều trạm trung gian, đồng thời loại bỏ các tuyến đang bị khóa.

**Yêu cầu thực hiện:** Trước khi nhắc tên sản phẩm, hãy viết riêng cho A, B, C: khóa đầu vào, kết quả, bộ lọc, sắp xếp, tần suất đọc/ghi, độ mới cần thiết, bất biến nghiệp vụ và tình huống lỗi. Sau đó đề xuất *tối đa hai ứng viên* cho mỗi màn hình và cách chứng minh tính phù hợp.

**Gợi ý đối chiếu:**

- A chủ yếu là tra cứu theo khóa và tập mốc gần nhất; có thể dùng một nguồn dữ liệu lưu bền cùng cache nếu đo được lợi ích. Phải giải thích trạng thái hiện tại có thể bị cũ đến mức nào.
- B là bài toán ghi liên tục và đọc theo `warehouseId`/khoảng thời gian; thiết kế partition và retention có thể quan trọng hơn tên kho. Cần thử tải với kho hàng có lưu lượng bất thường cao.
- C chủ yếu là bài toán quan hệ/đường đi; graph store đáng kiểm thử, nhưng phải đo độ sâu, số cạnh duyệt và hiệu năng khi tuyến có nhiều kết nối.

Không có một tên sản phẩm duy nhất được suy ra từ ba mô tả này. Câu trả lời tốt phải chứng minh mô hình và thao tác thực tế thỏa mãn các ràng buộc đã đặt.

## 10. Những điều cần mang sang bước thiết kế tiếp theo

Trước khi triển khai driver hay repository Java, tài liệu lựa chọn kho nên có đủ: danh sách mẫu đọc/ghi có ưu tiên, đường đi truy vấn chủ đạo, ranh giới tính đúng đắn, cơ chế retry và xử lý trùng, kỳ vọng nhất quán/độ bền, phân bố dữ liệu, chỉ số đo tải, cách khôi phục và lý do chấp nhận đánh đổi vận hành.

**Nguyên tắc trung tâm:** bắt đầu từ *nghiệp vụ hỏi gì và ghi gì*; xác định *hệ thống phải trả lời và bảo vệ điều gì*; sau đó mới chọn *mô hình lưu trữ và sản phẩm có thể chứng minh được các điều đó*. Tên công nghệ là kết quả của quá trình thiết kế, không phải đầu vào thay thế cho quá trình ấy.
