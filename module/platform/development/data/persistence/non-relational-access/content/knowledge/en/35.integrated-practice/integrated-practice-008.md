# Xây dựng chỉ mục tìm kiếm dẫn xuất và khả năng tái tạo

Chỉ mục tìm kiếm dẫn xuất là một biểu diễn được xây từ dữ liệu nghiệp vụ để trả lời một nhóm truy vấn tìm kiếm. Nó có thể lược bỏ trường không cần thiết, chuẩn hóa văn bản và kết hợp dữ liệu phục vụ hiển thị. Vì dữ liệu trong chỉ mục là bản sao, thiết kế phải trả lời được hai câu hỏi: làm sao bản sao bắt kịp nguồn, và làm sao dựng lại nó khi mất dữ liệu hoặc thay đổi cách lập chỉ mục?

Bài thực hành sử dụng ứng dụng Java quản lý danh mục sản phẩm. MongoDB giữ dữ liệu gốc; một collection MongoDB khác là chỉ mục tìm kiếm dẫn xuất. Redis có thể cache kết quả tìm kiếm. Cassandra hoặc Neo4j chỉ tham gia nếu có mẫu truy cập bổ sung; chúng không phải thành phần bắt buộc của luồng tìm kiếm này.

Chọn cùng MongoDB cho nguồn và bản chiếu giúp tập trung vào giao thức đồng bộ và tái tạo, thay vì thêm một máy tìm kiếm khác vào phạm vi thực hành. Nguồn và bản chiếu vẫn có ranh giới dữ liệu, phiên bản, chỉ mục và vòng đời riêng. Có thể thay adapter tìm kiếm về sau nếu yêu cầu truy vấn vượt khả năng phương án này.

## 1. Phân biệt ba khái niệm thường bị gọi chung là chỉ mục

| Khái niệm | Ví dụ | Ai duy trì? | Khi mất thì phục hồi từ đâu? |
|---|---|---|---|
| Chỉ mục cơ sở dữ liệu | B-tree cho `tenantId, status, priceMinor` | Hệ quản trị cơ sở dữ liệu cập nhật cùng thao tác ghi tương ứng | Từ collection hoặc bảng gốc |
| Bản chiếu tìm kiếm | `product_search_g2` chứa văn bản đã chuẩn hóa và trường tìm kiếm | Ứng dụng hoặc consumer xây từ nguồn | Từ trạng thái nguồn và luồng thay đổi |
| Cache kết quả tìm kiếm | Khóa Redis chứa danh sách product ID cho một truy vấn | Tầng cache của ứng dụng | Chạy lại truy vấn trên bản chiếu |

Collection dẫn xuất vẫn cần chỉ mục vật lý của riêng nó. Việc tạo lại một text index trên collection dẫn xuất không khôi phục các document đã bị mất khỏi collection ấy. Ngược lại, khôi phục document nhưng quên tạo chỉ mục có thể giữ đúng dữ liệu mà làm độ trễ tăng mạnh.

Khả năng tái tạo phải bao gồm dữ liệu, phép biến đổi, cấu trúc chỉ mục, tuyến đọc và các mốc đồng bộ. Một bản sao dữ liệu không có quy trình phục hồi được kiểm chứng chưa đủ để gọi là có thể dựng lại.

## 2. Chốt hợp đồng tìm kiếm trước khi lập chỉ mục

Hợp đồng của bài thực hành:

- Mỗi truy vấn thuộc đúng một `tenantId` và một `locale`.
- Chỉ tìm các sản phẩm đang được phép xuất hiện công khai trong danh mục.
- Tìm theo các từ trong tên và mô tả đã chuẩn hóa; trả tối đa 20 ứng viên được xếp theo điểm liên quan.
- Phiên bản cơ bản chỉ có trang đầu. Không hứa hẹn phân trang sâu hoặc ảnh chụp kết quả ổn định giữa nhiều request.
- Chấp nhận độ trễ cập nhật tìm kiếm theo một ngưỡng do nhóm thực hành lựa chọn và đo đạc.
- Giá cuối cùng, tồn kho và quyền thực hiện giao dịch luôn được xác minh tại nguồn nghiệp vụ.

Số 20 là giới hạn sản phẩm của phòng thực hành. Nhóm cần tự đặt mục tiêu tải và độ trễ, ghi rõ giả định thử nghiệm, rồi đo trên dữ liệu có phân bố phù hợp.

### Tìm kiếm tiếng Việt cần hợp đồng cụ thể

Text index của MongoDB không tự trở thành một hệ thống tìm kiếm tiếng Việt đầy đủ. Trong bài, đặt ngôn ngữ phân tích là `none` và chủ động định nghĩa quy tắc chuẩn hóa. Không hứa hẹn tách từ tiếng Việt theo ngữ nghĩa, sửa lỗi chính tả, tìm gần đúng, autocomplete hay hiểu ý định người dùng.

Ví dụ quy tắc chuẩn hóa cho phòng thực hành:

1. Chuẩn hóa Unicode theo một dạng đã thống nhất.
2. Chuyển chữ về dạng thường theo quy tắc ổn định.
3. Nếu hợp đồng yêu cầu tìm không dấu, bỏ dấu tổ hợp sau khi phân rã và xử lý riêng `đ` thành `d`.
4. Chuẩn hóa khoảng trắng; giới hạn độ dài đầu vào và tổng lượng văn bản được lập chỉ mục.
5. Áp dụng cùng phiên bản hàm chuẩn hóa cho văn bản nguồn và chuỗi truy vấn.

Việc bỏ dấu có thể làm nhiều từ khác nghĩa trùng nhau. Đây là đánh đổi về độ chính xác, cần được đánh giá bằng bộ truy vấn mẫu, không phải một phép tối ưu luôn có lợi. Tên hiển thị vẫn giữ nguyên văn bản nguồn; văn bản chuẩn hóa chỉ phục vụ truy vấn.

Nếu người dùng chỉ được nhập các từ thông thường, adapter cần kiểm tra hoặc diễn giải đầu vào theo đúng hợp đồng đó. Không vô tình để các toán tử cú pháp tìm kiếm của hệ thống lưu trữ trở thành tính năng sản phẩm chưa được xác định.

## 3. Nguồn dữ liệu và cấu trúc bản chiếu

Giả sử product ID là duy nhất toàn hệ thống, không đổi trong suốt vòng đời sản phẩm. Dù có ID duy nhất, mọi truy vấn nghiệp vụ vẫn kiểm tra tenant và quyền của người gọi.

Một document nguồn có hình dạng:

```json
{
  "_id": "p-101",
  "tenantId": "shop-a",
  "locale": "vi",
  "name": "Bàn phím cơ K1",
  "description": "Bàn phím nhỏ gọn kết nối Bluetooth",
  "categoryId": "keyboard",
  "status": "ACTIVE",
  "currency": "VND",
  "priceMinor": 1250000,
  "version": 42,
  "deleted": false
}
```

Bản chiếu chỉ giữ dữ kiện cần tìm kiếm hoặc kiểm chứng quá trình đồng bộ:

```json
{
  "_id": "p-101",
  "tenantId": "shop-a",
  "locale": "vi",
  "categoryId": "keyboard",
  "searchText": "ban phim co k1 ban phim nho gon ket noi bluetooth",
  "displayName": "Bàn phím cơ K1",
  "isDeleted": false,
  "sourceVersion": 42,
  "projectionSchemaVersion": 2,
  "sourceFingerprint": "fingerprint-of-canonical-source-snapshot"
}
```

`version` ở nguồn tăng khi thay đổi các dữ kiện liên quan đến sản phẩm. `sourceVersion` ghi phiên bản nguồn đã áp dụng vào bản chiếu. `projectionSchemaVersion` ghi phiên bản phép biến đổi; nó không được dùng thay phiên bản nguồn.

Trong ví dụ, sản phẩm ngừng được công khai sẽ được chiếu thành trạng thái không thể tìm thấy. Không sao chép dữ liệu cá nhân hoặc dữ kiện nội bộ không cần thiết vào `searchText`. Một trường không xuất hiện trong giao diện vẫn có thể bị lộ qua kết quả tìm kiếm, log hoặc API nếu đã được đưa vào bản chiếu.

### Hàm chiếu phải xác định

Có thể xem phép biến đổi là:

```text
projection = project(sourceSnapshot, projectionSpecification)
```

Cùng một snapshot và cùng specification phải cho cùng kết quả nghiệp vụ. Không gọi dịch vụ ngoài hoặc dùng thời gian hiện tại để ngẫu nhiên thay đổi nội dung tìm kiếm trong hàm này.

Nếu cần lưu thời điểm xử lý để quan sát, đặt nó ở metadata riêng và loại khỏi checksum nội dung. Nếu bản chiếu dùng giá, tồn kho hoặc độ phổ biến từ nguồn khác, phải ghi rõ các phiên bản phụ thuộc. Một `sourceVersion` của sản phẩm không chứng minh rằng tất cả dữ kiện từ mọi nguồn đều mới nhất.

## 4. Tạo chỉ mục và truy vấn có phạm vi

Mỗi thế hệ chỉ mục có collection riêng, ví dụ `product_search_g1` và `product_search_g2`. Collection mới được tạo cùng các chỉ mục cần thiết trước khi chuyển tải đọc.

```javascript
db.product_search_g2.createIndex(
  {
    tenantId: 1,
    locale: 1,
    searchText: "text"
  },
  {
    name: "tenant_locale_search_text",
    default_language: "none"
  }
)
```

Với compound text index này, truy vấn phải cung cấp điều kiện bằng nhau cho các trường đứng trước phần text. Vì vậy, tenant và locale là một phần bắt buộc của adapter truy vấn.

```javascript
db.product_search_g2.find(
  {
    tenantId: "shop-a",
    locale: "vi",
    isDeleted: false,
    $text: {
      $search: "ban phim",
      $language: "none"
    }
  },
  {
    _id: 1,
    sourceVersion: 1,
    score: { $meta: "textScore" }
  }
)
.sort({ score: { $meta: "textScore" }, _id: 1 })
.limit(20)
```

Truy vấn minh họa trả ứng viên. Tầng dịch vụ lấy dữ liệu hiển thị cần thiết từ nguồn, kiểm tra lại trạng thái công khai và quyền, rồi mới trả kết quả cho người dùng. Nếu lọc bỏ ứng viên cũ, có thể lấy dư một lượng có giới hạn; phải chặn tổng số lần truy vấn và số ứng viên đã kiểm tra.

Điểm liên quan không phải cam kết về đúng sai nghiệp vụ. Cách chuẩn hóa, độ dài mô tả và thay đổi dữ liệu có thể thay thứ hạng. Dùng bộ truy vấn và tập sản phẩm kỳ vọng để đánh giá chất lượng tìm kiếm.

MongoDB chỉ cho một text index trên một collection. Việc gộp thêm trường tìm kiếm hoặc thay cách đánh trọng số phải được thiết kế trong giới hạn ấy. Không biến ví dụ này thành lời hứa hỗ trợ mọi bộ lọc và cách xếp hạng. Khi yêu cầu thay đổi, xem kế hoạch thực thi và đánh giá lại adapter.

## 5. Ghi nguồn và ghi ý định cập nhật trong cùng giao dịch

Cách ghi sau có khoảng trống lỗi:

```text
1. Lưu sản phẩm vào MongoDB.
2. Gửi cập nhật sang chỉ mục tìm kiếm.
```

Nếu tiến trình dừng giữa hai bước, nguồn đã thay đổi nhưng chỉ mục không nhận được thông báo. Đảo thứ tự cũng không giải quyết vấn đề: chỉ mục có thể nhận dữ liệu mà nguồn chưa commit.

Trong phương án outbox, giao dịch tại nguồn thực hiện:

1. Kiểm tra phiên bản kỳ vọng và quyền sửa sản phẩm.
2. Cập nhật sản phẩm, tăng phiên bản.
3. Ghi sự kiện outbox chứa snapshot đầy đủ cho phép biến đổi tìm kiếm.
4. Commit với cấu hình độ bền phù hợp.

Một relay phát sự kiện từ outbox sang luồng có khả năng phát lại. Relay chỉ đánh dấu đã phát sau khi việc gửi được xác nhận. Nếu xác nhận không rõ hoặc relay dừng trước khi đánh dấu, sự kiện có thể được gửi lại. Consumer bắt buộc xử lý trùng an toàn.

```json
{
  "eventId": "evt-p101-42",
  "eventType": "ProductSearchSourceChanged",
  "schemaVersion": 1,
  "aggregateId": "p-101",
  "aggregateVersion": 42,
  "tenantId": "shop-a",
  "payload": {
    "locale": "vi",
    "name": "Bàn phím cơ K1",
    "description": "Bàn phím nhỏ gọn kết nối Bluetooth",
    "categoryId": "keyboard",
    "status": "ACTIVE",
    "deleted": false
  }
}
```

Snapshot đầy đủ cho phép bản chiếu áp dụng phiên bản 42 kể cả khi phiên bản 41 chưa đến. Nếu sự kiện chỉ chứa delta như “đổi tên” hoặc “thêm một thuộc tính”, quy tắc này không còn đúng: consumer phải bảo đảm thứ tự, xử lý khoảng trống hoặc lấy lại snapshot từ nguồn.

`eventId` dùng nhận diện sự kiện; `aggregateVersion` dùng so sánh phiên bản trong cùng sản phẩm. Timestamp không thay hai trường này. Các sản phẩm khác nhau có bộ đếm khác nhau, nên không so sánh phiên bản 42 của sản phẩm A với phiên bản 9 của sản phẩm B để xác định thứ tự toàn hệ thống.

Change data capture cũng có thể cung cấp luồng thay đổi. Khi dùng nó, vẫn phải xác định cấu trúc sự kiện, cách lấy snapshot cần thiết, thời hạn lưu resume token hoặc log và cách phục hồi khi mốc tiếp tục hết hiệu lực. Có CDC không đồng nghĩa có lịch sử phát lại vô hạn.

## 6. Áp dụng sự kiện bằng điều kiện phiên bản nguyên tử

Quy tắc cho từng sản phẩm:

```text
incomingVersion > storedVersion  -> thay bản chiếu bằng snapshot mới
incomingVersion = storedVersion  -> bỏ qua bản sao giống nhau
incomingVersion < storedVersion  -> bỏ qua sự kiện cũ
```

Kiểm tra rồi ghi trong hai thao tác không đủ khi nhiều consumer chạy cạnh tranh. Hai luồng có thể cùng đọc phiên bản 40, sau đó luồng 42 ghi trước luồng 41. Cần một thao tác cập nhật nguyên tử hoặc cơ chế xử lý tuần tự có bảo đảm phục hồi tương đương.

Với MongoDB, có thể dùng update pipeline theo `_id` và chọn thay toàn bộ document nếu phiên bản mới hơn. Ví dụ minh họa trong shell:

```javascript
const incoming = {
  _id: "p-101",
  tenantId: "shop-a",
  locale: "vi",
  categoryId: "keyboard",
  searchText: "ban phim co k1 ban phim nho gon ket noi bluetooth",
  displayName: "Bàn phím cơ K1",
  isDeleted: false,
  sourceVersion: NumberLong("42"),
  projectionSchemaVersion: 2,
  sourceFingerprint: "fingerprint-42"
};

db.product_search_g2.updateOne(
  { _id: incoming._id },
  [
    {
      $replaceWith: {
        $cond: [
          {
            $gt: [
              { $literal: incoming.sourceVersion },
              { $ifNull: ["$sourceVersion", NumberLong("-1")] }
            ]
          },
          { $literal: incoming },
          "$$ROOT"
        ]
      }
    }
  ],
  { upsert: true }
);
```

`$literal` bảo vệ dữ liệu đầu vào khỏi bị diễn giải như biểu thức aggregation. `_id` của snapshot thay thế phải trùng khóa đích; kiểm tra tenant và hợp đồng định danh trước khi gọi adapter. Nguồn và bản chiếu phải lưu phiên bản bằng kiểu số có độ rộng phù hợp, không làm mất chính xác khi chuyển qua JSON hoặc kiểu số của ngôn ngữ khác.

Nếu hai thao tác cùng upsert một ID chưa tồn tại gặp xung đột unique, adapter xử lý lỗi cụ thể và thử lại thao tác có điều kiện. Không coi mọi duplicate-key là thành công nếu chưa biết ràng buộc nào bị vi phạm.

Hai snapshot cùng source version nhưng khác fingerprint là lỗi hợp đồng hoặc dữ liệu, cần được ghi nhận và điều tra. Không âm thầm chọn bản đến sau. Với mỗi thế hệ, phép chiếu và schema phải cố định; nếu muốn đổi hàm chuẩn hóa, tạo thế hệ mới thay vì chờ phiên bản sản phẩm tăng để cập nhật các document cũ.

## 7. Xóa sản phẩm mà không làm dữ liệu cũ sống lại

Giả sử thứ tự đến consumer là:

```text
v42: sản phẩm đang bán
v44: đã xóa
v43: sửa tên, đến muộn
```

Nếu xử lý v44 bằng cách xóa hẳn document tìm kiếm, v43 có thể upsert lại sản phẩm vì không còn phiên bản đã lưu để so sánh. Kết quả là một sản phẩm bị xóa xuất hiện trở lại.

Một lựa chọn là giữ tombstone tối thiểu trong bản chiếu:

```json
{
  "_id": "p-101",
  "tenantId": "shop-a",
  "isDeleted": true,
  "sourceVersion": 44,
  "projectionSchemaVersion": 2,
  "sourceFingerprint": "fingerprint-44"
}
```

Thao tác thay toàn bộ document đồng thời loại các trường văn bản cũ, giữ phiên bản 44 và ngăn v43 áp dụng. Trong bài thực hành, nguồn cũng dùng soft delete với phiên bản tăng liên tục; không tái sử dụng product ID và không dọn tombstone trong thời gian thử nghiệm.

Trong vận hành, thời hạn giữ tombstone phải bao phủ phạm vi phát lại, trì hoãn và phục hồi được hỗ trợ. Nếu xóa tombstone trong khi vẫn cho phép phát lại một sự kiện cũ hơn nó, khả năng tái xuất hiện dữ liệu vẫn còn. Khi không giữ đủ lịch sử phiên bản, cần một thế hệ chỉ mục mới có đường bootstrap an toàn, không đơn giản phát lại dữ liệu tùy ý vào thế hệ đang chạy.

Tombstone chỉ giữ dữ kiện kỹ thuật cần thiết. Xóa khỏi kết quả tìm kiếm không tự xóa bản sao trong cache, event log, backup hoặc metadata có thể nhận diện người dùng. Khi dữ liệu có yêu cầu xóa trên nhiều nơi, quy trình xóa cần liệt kê các bản sao và bằng chứng hoàn tất riêng.

## 8. Checkpoint là mốc công việc đã áp dụng, không chỉ là mốc đã nhận

Một consumer tối thiểu có trình tự:

```text
nhận bản ghi
  -> kiểm tra schema và định danh
  -> biến đổi theo specification của thế hệ
  -> ghi bản chiếu có điều kiện phiên bản
  -> xác nhận áp dụng hoặc bỏ qua an toàn
  -> tiến checkpoint
```

Nếu ghi checkpoint trước khi ghi bản chiếu, tiến trình có thể dừng ở giữa và bỏ mất một cập nhật sau khi khởi động lại. Ghi bản chiếu trước checkpoint có thể khiến sự kiện chạy lại; cập nhật nguyên tử theo phiên bản làm trường hợp này an toàn.

Checkpoint thuộc về từng consumer của từng thế hệ. Không dùng checkpoint của `g1` để kết luận `g2` đã nhận đủ dữ liệu. Nếu stream chia partition, mốc đồng bộ là một vector vị trí theo partition, không nhất thiết là một số toàn cục.

Khi xử lý song song trong một partition, chỉ tiến tới mốc liên tục mà mọi bản ghi trước đó đã hoàn tất. Ví dụ offset 103 đã ghi nhưng 102 còn lỗi, checkpoint không được vượt 102 chỉ vì lấy số lớn nhất đã xử lý.

### Sự kiện lỗi không được biến thành hoàn tất giả

Một thông điệp sai schema có thể được đưa vào khu vực cách ly để điều tra. Tuy nhiên, việc consumer bỏ qua nó không chứng minh bản chiếu đầy đủ. Trạng thái thế hệ phải giữ số lượng lỗi chưa giải quyết và chặn chuyển tuyến nếu lỗi ảnh hưởng phạm vi tìm kiếm.

Với batch write, kiểm tra kết quả từng thao tác và xử lý thất bại từng phần. Thành công của một số sản phẩm không cho phép xác nhận toàn bộ batch. Giới hạn số công việc đang chạy để lỗi ở kho đích không làm bộ nhớ Java hoặc hàng chờ nội bộ tăng không giới hạn.

## 9. Dựng lại một thế hệ mới trong lúc nguồn vẫn thay đổi

Không xóa collection đang phục vụ rồi dựng lại ngay trên đó. Người dùng sẽ nhìn thấy tập dữ liệu thiếu hoặc trạng thái trộn giữa hai phiên bản hàm chiếu. Tạo một thế hệ độc lập giúp kiểm tra trước khi chuyển tải.

```mermaid
flowchart LR
    S[(MongoDB: sản phẩm gốc)] --> E[Outbox và luồng phát lại]
    E --> C1[Consumer g1]
    E --> C2[Consumer g2]
    S --> B[Quét baseline theo khóa bất biến]
    B --> I2[(product_search_g2)]
    C1 --> I1[(product_search_g1)]
    C2 --> I2
    R[Route đang hoạt động] --> I1
    V[Kiểm tra và bắt kịp] --> R
```

### 9.1. Điều kiện để quy trình có thể đúng

- Có thể duyệt nguồn đầy đủ theo một khóa bất biến, chẳng hạn `_id`, với phân trang không bỏ sót do cập nhật trường khác.
- Snapshot đọc từ nguồn chứa source version tương ứng và đủ dữ kiện để chiếu.
- Mọi thay đổi cần phản ánh đều tạo sự kiện một cách đáng tin cậy.
- Luồng giữ được các thay đổi từ mốc bắt đầu bootstrap đến khi `g2` bắt kịp.
- Sự kiện và baseline dùng chung quy tắc áp dụng phiên bản.
- Các trạng thái xóa được giữ đủ để không bị sự kiện cũ làm sống lại.

Phòng thực hành quét cả sản phẩm đã soft delete, không lọc baseline chỉ theo `ACTIVE`. Dùng một kiểu đọc nguồn phù hợp, chẳng hạn đọc đã majority commit trên primary; ghi rõ cấu hình và phạm vi hỗ trợ. Quét trên một trường liên tục thay đổi, như `updatedAt`, có thể làm bản ghi dịch chuyển qua cursor và bị bỏ sót.

### 9.2. Trình tự bootstrap

1. Tạo generation ID, collection rỗng, bộ chỉ mục và metadata cho `g2`. Cố định specification, phiên bản chuẩn hóa và schema sự kiện được hỗ trợ.
2. Ghi mốc `H0` của luồng trước khi bắt đầu quét. Nếu luồng có nhiều partition, lưu đủ vector mốc và bảo đảm retention bao phủ chúng.
3. Bắt đầu consumer riêng cho `g2` từ `H0`, hoặc bảo đảm giữ dữ liệu để phát lại từ đó sau khi quét. Không lấy thời gian quét kết thúc làm mốc bắt đầu nghe.
4. Quét toàn bộ nguồn theo khóa bất biến, đưa từng snapshot qua cùng hàm chiếu và `applyIfNewer`.
5. Tiếp tục xử lý luồng đến khi `g2` bắt kịp một mốc kiểm tra đã chọn và độ trễ đầu cuối nằm trong hợp đồng.
6. Đối soát dữ liệu, đánh giá chất lượng truy vấn và kiểm tra lỗi chưa giải quyết.
7. Chỉ sau khi đạt điều kiện mới đổi route sang `g2`.

Baseline và sự kiện có thể đến đan xen. Nếu baseline v42 đến sau sự kiện v43, điều kiện phiên bản giữ v43. Nếu baseline v44 đến trước một sự kiện v43 còn nằm trong backlog của relay, v43 cũng bị bỏ qua.

Việc quét có thể đọc các sản phẩm ở những thời điểm khác nhau; đây không phải một ảnh chụp toàn cục. Quy trình dựa vào sự kết hợp baseline đầy đủ và luồng thay đổi liên tục để hội tụ. Nếu không bảo đảm được các điều kiện đó, cần dùng một snapshot nhất quán cùng mốc log tương ứng hoặc một quy trình có khoảng dừng ghi được thiết kế rõ ràng.

### 9.3. Phân biệt bắt kịp broker với bắt kịp nguồn

Consumer đã xử lý đến cuối luồng hiện tại chưa có nghĩa outbox tại nguồn đã được phát hết. Phải đo riêng:

```text
nguồn commit -> relay phát -> consumer áp dụng -> truy vấn nhìn thấy
```

Khi so sánh hai thế hệ, chọn cùng một mốc luồng `Hcheck` cho cả hai và kiểm tra chúng đã vượt mốc đó. Đồng thời kiểm tra backlog/tuổi sự kiện chưa phát tại outbox. Hệ thống vẫn có thể cho phép cập nhật mới sau `Hcheck`; hợp đồng độ cũ phải phản ánh thực tế đó.

Nếu retention hết trước khi consumer mới bắt kịp, không tiếp tục rồi đánh dấu đầy đủ. Hủy lần bootstrap ấy hoặc khởi tạo lại từ nguồn với mốc được bảo vệ. Thời gian dựng lại phải được so với retention ngay từ lúc lập kế hoạch dung lượng.

## 10. Đối soát và chuyển tuyến đọc

### 10.1. Không dùng mỗi số lượng document

Hai tập dữ liệu có thể cùng số document nhưng sai ID, sai phiên bản hoặc sai trạng thái xóa. Bộ kiểm tra nên có:

| Kiểm tra | Phát hiện được |
|---|---|
| Đếm theo tenant, locale và trạng thái | Thiếu một nhóm dữ liệu lớn hoặc lệch phạm vi |
| So ID và source version theo các dải khóa | Thiếu sản phẩm, bản chiếu đứng sau hoặc tombstone bị mất |
| Fingerprint của nội dung chiếu chuẩn hóa | Sai phép biến đổi hoặc trường tìm kiếm |
| Bộ truy vấn nghiệp vụ cố định | Sai chất lượng tìm kiếm dù nội dung có vẻ đầy đủ |
| Truy vấn chéo tenant và dữ liệu ngừng công khai | Lỗi cách ly và lọc kết quả |
| Lỗi chưa xử lý, checkpoint, tuổi outbox | Khoảng trống đồng bộ chưa được giải quyết |

Trong hệ thống đang ghi, nguồn và bản chiếu có thể thay đổi giữa hai lần đọc đối soát. Nếu version khác nhau, thử lại hoặc ghi nhận là chưa cùng mốc; không kết luận ngay dữ liệu hỏng. Có thể đối soát trên một ảnh chụp cùng mốc, hoặc chia dải và xác nhận lại các ID có thay đổi.

Checksum cần dùng thứ tự trường, mã hóa chuỗi và quy tắc chuẩn hóa ổn định. Không đưa `processedAt` vào checksum nội dung. Đếm đúng và checksum đúng cũng không thay thế đánh giá chất lượng truy vấn.

### 10.2. Route là một con trỏ có phiên bản

Ví dụ metadata tuyến đọc:

```json
{
  "_id": "catalog-search-vi",
  "activeGeneration": "g1",
  "querySchemaVersion": 2,
  "routeVersion": 17
}
```

Đổi route bằng cập nhật có điều kiện trên generation và route version kỳ vọng. Nếu người vận hành khác đã đổi route trước, lần cập nhật sau phải phát hiện xung đột.

```javascript
db.search_routes.updateOne(
  {
    _id: "catalog-search-vi",
    activeGeneration: "g1",
    routeVersion: 17
  },
  {
    $set: { activeGeneration: "g2" },
    $inc: { routeVersion: 1 }
  }
)
```

Phải kiểm tra kết quả khớp một document. Generation được lựa chọn từ registry do ứng dụng kiểm soát, không ghép tên collection tùy ý từ tham số người dùng.

Một request đọc route một lần rồi giữ nguyên generation trong toàn bộ quá trình lấy ứng viên và xử lý kết quả. Nếu application cache route, một số request có thể tiếp tục dùng `g1` cho đến khi cache hết hạn. Giữ `g1` tồn tại qua thời hạn đó và qua các request đang chạy.

Trước khi đổi route, mọi instance phục vụ phải hiểu `querySchemaVersion` của thế hệ đích. Đổi tên collection không giải quyết được sự không tương thích giữa code truy vấn cũ và cấu trúc dữ liệu mới.

### 10.3. Rollback cần dữ liệu cũ vẫn được cập nhật

Trong cửa sổ rollback, tiếp tục consumer của `g1`. Nếu dừng nó ngay khi chuyển tuyến, rollback có thể đưa người dùng về một thế hệ đã lỗi thời. Khi cần quay lại, kiểm tra sức khỏe và độ trễ `g1`, rồi cập nhật route có điều kiện.

Chỉ dọn `g1` sau khi hết cửa sổ rollback, không còn request sử dụng và không còn cache route trỏ tới nó. Việc dọn thế hệ là một bước riêng, có kiểm tra đúng tên generation; không đưa lệnh xóa rộng theo prefix vào đường xử lý request.

## 11. Redis cache phải nhận biết thế hệ chỉ mục

Một khóa cache có thể được dựng từ:

```text
search:{generation}:{tenant}:{locale}:{queryFingerprint}
```

`queryFingerprint` được tính trên biểu diễn chuẩn hóa của truy vấn, bộ lọc, giới hạn kết quả, cách xếp hạng và phạm vi quyền nếu kết quả phụ thuộc quyền. Tránh dùng trực tiếp chuỗi tìm kiếm tùy ý vào tên khóa và log. Ký tự phân tách hoặc ID tenant phải được mã hóa nhất quán để không va chạm.

Đưa generation vào khóa giúp request dùng `g2` không nhận kết quả được tính trên `g1`. Cache thế hệ cũ có thể tự hết hạn theo TTL. Không cần quét toàn bộ Redis bằng một thao tác chặn để đổi tuyến.

Cache nên giữ danh sách ứng viên hoặc dữ liệu công khai theo hợp đồng. Tầng trả kết quả vẫn xác minh trạng thái và quyền tại nguồn. TTL không thay cho quy trình xóa nhạy cảm và không bảo đảm cache phản ánh thay đổi ngay lập tức.

Khi Redis lỗi, có thể bỏ qua cache và truy vấn bản chiếu nếu ngân sách tải cho phép. Cache không được trở thành nơi duy nhất lưu generation đang hoạt động hoặc checkpoint phục hồi.

## 12. Tổ chức các thành phần Java

Tách rõ phần nghiệp vụ, phép chiếu thuần và adapter lưu trữ. Khung giao diện sau chỉ minh họa ranh giới; các kiểu dữ liệu cụ thể và xử lý lỗi cần được triển khai trong bài thực hành:

```java
interface ProjectionMapper {
    SearchDocument project(ProductSnapshot source, ProjectionSpec spec);
}

interface SearchProjectionStore {
    ApplyResult applyIfNewer(GenerationId generation, SearchDocument incoming);
    CandidatePage search(GenerationId generation, SearchQuery query);
}

interface GenerationRegistry {
    SearchRoute currentRoute();
    boolean compareAndSwitch(SearchRoute expected, SearchRoute replacement);
}

interface ProjectionCheckpoint {
    void markApplied(GenerationId generation, PartitionOffset offset);
}
```

`markApplied` không có nghĩa “ghi số offset lớn nhất”. Triển khai phải quản lý mốc liên tục đã hoàn tất cho từng partition. `ApplyResult` nên phân biệt đã cập nhật, sự kiện trùng, sự kiện cũ và xung đột cùng phiên bản khác nội dung.

MongoDB Java Driver được dùng cho nguồn, outbox và bản chiếu trong phương án này. Chọn API đồng bộ hoặc Reactive Streams theo mô hình xử lý của ứng dụng; dùng lại client theo vòng đời ứng dụng và giới hạn session/transaction đúng phạm vi. Không chia sẻ transaction đang hoạt động giữa những công việc consumer độc lập.

Nếu thêm Redis, Lettuce hoặc Jedis là các lựa chọn Java cần đánh giá theo topology và mô hình đồng thời. Với Cassandra hoặc Neo4j, dùng driver phù hợp phiên bản máy chủ và JDK của dự án. Chốt phiên bản từ ma trận tương thích khi triển khai, thay vì sao chép một phiên bản thư viện không được kiểm chứng.

Trong consumer, đặt timeout cho thao tác đích, giới hạn số công việc đang chạy, backoff có giới hạn và điều kiện retry theo lỗi cụ thể. Một thao tác áp dụng phiên bản đã được thiết kế idempotent có thể thử lại sau timeout chưa rõ kết quả. Không suy ra mọi thao tác khác trong cùng pipeline đều có đặc tính đó.

Không phát email, thanh toán hay tác dụng phụ không liên quan từ consumer tìm kiếm. Mục đích của consumer này là đưa một bản chiếu đến trạng thái có thể dự đoán và dựng lại.

## 13. Khi bản chiếu liên quan Cassandra hoặc Neo4j

Trong module truy cập NoSQL, cùng một hệ thống có thể giữ lịch sử đơn trong Cassandra hoặc graph khách hàng trong Neo4j. Việc đưa những dữ kiện này vào tìm kiếm tạo thêm phụ thuộc, cần được thiết kế rõ ràng.

| Nhu cầu | Điểm cần làm rõ |
|---|---|
| Thêm “đã bán gần đây” từ sự kiện đơn hàng | Cửa sổ thời gian, cách bù sự kiện đến muộn và cách dựng lại số đếm |
| Tìm khách có quan hệ từ graph | Phiên bản hoặc mốc tính toán của dữ kiện graph; quyền tại nguồn |
| Đọc dữ liệu nguồn từ Cassandra | Partition nào phải đọc, có manifest hoặc luồng thay đổi nào để quét đầy đủ |
| Thay adapter tìm kiếm bằng kho khác | Ngữ nghĩa cập nhật có điều kiện, xử lý xóa, refresh/visibility và checkpoint của kho đó |

Không lấy một bảng Cassandra thiết kế cho “đơn của khách trong tháng” rồi mặc định có thể quét hiệu quả mọi đơn để dựng chỉ mục toàn cục. Nếu cần quy trình xuất toàn bộ, thiết kế đường xuất, manifest các partition hoặc luồng sự kiện tương ứng; không dùng `ALLOW FILTERING` như một lối tắt không giới hạn.

Nếu bản chiếu kết hợp sản phẩm v42 với một điểm quan hệ từ Neo4j, `sourceVersion = 42` chỉ mô tả phần sản phẩm. Cần biểu diễn các phiên bản phụ thuộc hoặc tạo một aggregate enrichment có vòng đời phiên bản riêng. Không so sánh các bộ đếm độc lập như thể chúng cùng một trật tự.

Quan hệ bị xóa, tài khoản bị khóa hoặc quyền thay đổi có thể cần vô hiệu hóa kết quả và kiểm tra tại nguồn. Một chỉ mục tìm kiếm dẫn xuất không trở thành nguồn phân quyền chỉ vì chứa đủ trường để lọc sơ bộ.

## 14. Bài thực hành: từ dữ liệu gốc đến hai thế hệ chỉ mục

### Bước 1: Chuẩn bị nguồn và bộ truy vấn

Tạo dữ liệu có các trường hợp sau. Mỗi hàng đại diện cho một product ID duy nhất; không dùng lại ID để đưa phiên bản về số nhỏ hơn.

| Product ID | Tenant | Tên | Trạng thái ban đầu | Phiên bản |
|---|---|---|---|---|
| p-101 | shop-a | Bàn phím cơ K1 | ACTIVE | 10 |
| p-102 | shop-a | Chuột không dây M1 | ACTIVE | 5 |
| p-103 | shop-a | Bàn phím thử nghiệm | DRAFT | 3 |
| p-104 | shop-b | Bàn phím cơ K2 | ACTIVE | 7 |

Bộ truy vấn gồm `ban phim`, `bàn phím`, `chuot`, từ không có kết quả và chuỗi dài vượt giới hạn. Kiểm tra cùng truy vấn trên hai tenant. Xác định trước những kết quả phải có hoặc không được có; không chỉ kiểm tra response HTTP thành công.

Tạo `g1` bằng specification đầu tiên và route trỏ tới nó. Trong metadata của generation, lưu ít nhất trạng thái, specification ID, collection đích, vector checkpoint, mốc bootstrap và lỗi chưa giải quyết. Checkpoint và route phải được lưu bền vững, không chỉ giữ trong bộ nhớ Java hoặc Redis cache.

### Bước 2: Kiểm tra xử lý trùng và sai thứ tự

Phát hoặc mô phỏng chuỗi snapshot đầy đủ cho p-101:

```text
v10 ACTIVE
v11 ACTIVE với tên mới
v11 lặp lại cùng nội dung
v12 DELETED
v11 ACTIVE đến muộn
```

Kết quả mong đợi:

- Phiên bản cuối của bản chiếu là 12.
- Tìm kiếm không trả p-101.
- Sự kiện v11 cuối không tạo lại sản phẩm.
- Sự kiện v11 lặp không sinh thêm document.

Thử một sự kiện cùng phiên bản nhưng nội dung khác. Hệ thống phải báo xung đột hợp đồng; không coi đây là một bản sao hợp lệ. Thử hai consumer ghi các phiên bản khác nhau đồng thời để kiểm tra điều kiện cập nhật thực sự nằm ở kho dữ liệu.

### Bước 3: Dựng `g2` với specification mới

Thay đổi quy tắc chiếu có ý nghĩa, chẳng hạn bổ sung mô tả vào văn bản tìm kiếm hoặc điều chỉnh một quy tắc chuẩn hóa đã được thống nhất. Giữ `g1` hoạt động.

Tạo `g2`, chốt `H0` trước quét và bắt đầu bảo vệ phần log cần phát lại. Ghi rõ quy ước offset: nếu `H0` là vị trí bản ghi kế tiếp cần đọc, consumer phải đọc từ chính vị trí đó; không tăng thêm một lần và bỏ mất bản ghi biên.

Trong khi baseline đang chạy:

1. Đổi tên p-102, tăng phiên bản từ 5 lên 6 và ghi outbox.
2. Công khai p-103 ở phiên bản 4 rồi xóa ở phiên bản 5.
3. Tạo một sản phẩm mới có khóa nhỏ hơn cursor baseline hiện tại để xác minh luồng thay đổi bù được phần quét không đi qua.
4. Làm chậm relay hoặc consumer để quan sát độ trễ từng chặng.

Khi `g2` bắt kịp, p-102 phải chứa tên mới; p-103 không được tìm thấy; sản phẩm mới phải xuất hiện nếu thỏa hợp đồng công khai. Kiểm tra quyền và tenant như trên `g1`.

### Bước 4: Dừng giữa chừng và phục hồi

Dừng consumer sau khi đã ghi một document nhưng trước khi checkpoint tương ứng được lưu. Khởi động lại từ checkpoint bền vững. Sự kiện được áp dụng lại phải trở thành no-op hoặc kết quả tương đương an toàn.

Dừng tiến trình quét sau một dải khóa. Metadata phải cho biết specification và dải đã hoàn tất để có thể tiếp tục đúng generation. Nếu không đủ thông tin để bảo đảm tiếp tục, khởi tạo lại generation mới thay vì đoán mốc.

Mô phỏng mất phần log cần thiết cho `H0` trong môi trường thử. Thế hệ đó phải bị đánh dấu không đủ điều kiện chuyển tuyến; không tự nhảy tới offset hiện tại rồi báo hoàn thành.

### Bước 5: Chuyển tuyến và quay lại

Đối soát `g2`, kiểm tra checkpoint, tuổi outbox, độ trễ đầu cuối và lỗi chưa giải quyết. Chạy bộ truy vấn kỳ vọng. Thực hiện cập nhật route có điều kiện và xác minh request mới thực sự dùng `g2`.

Giữ consumer `g1` chạy trong cửa sổ rollback của bài thực hành. Thay đổi một sản phẩm sau khi chuyển tuyến, xác minh cả hai thế hệ bắt kịp, rồi thử quay lại `g1`. Cache kết quả phải đi theo generation, không trả dữ liệu trộn giữa hai thế hệ.

Các bước trên là yêu cầu thực hành cho người học. Những đoạn mã minh họa trong bài chưa phải một hệ thống đã được chạy, đo hoặc kiểm thử sẵn.

## 15. Ma trận lỗi và hành vi phục hồi

| Điểm lỗi | Nguy cơ | Cách xử lý cần chứng minh |
|---|---|---|
| Nguồn commit, relay chưa phát | Chỉ mục chậm dữ liệu | Outbox còn bản ghi; relay phục hồi và phát tiếp |
| Relay gửi thành công nhưng chưa đánh dấu | Sự kiện lặp | Consumer áp dụng phiên bản an toàn |
| Ghi bản chiếu xong nhưng chưa checkpoint | Phát lại sau khởi động | Không nhân đôi và không làm lùi phiên bản |
| Snapshot cũ đến sau tombstone | Sản phẩm bị xóa xuất hiện lại | Tombstone giữ phiên bản và loại sự kiện cũ |
| Một phần batch thất bại | Checkpoint vượt qua khoảng trống | Chỉ xác nhận mốc liên tục đã áp dụng |
| Baseline mất kết nối | Thế hệ mới thiếu dữ liệu | Tiếp tục theo dải đã xác nhận hoặc dựng lại generation mới |
| Retention không còn mốc cần thiết | Không thể chứng minh đầy đủ | Chặn cutover, lập lại bootstrap |
| Hai người đổi route đồng thời | Ghi đè quyết định mới hơn | Compare-and-switch phát hiện xung đột |
| Ứng dụng còn cache route cũ | Request vẫn dùng generation cũ | Giữ generation cũ đủ lâu và quan sát lưu lượng |
| Redis giữ kết quả generation cũ | Kết quả không đúng thế hệ | Đưa generation vào namespace cache |
| Dữ liệu nguồn đã đổi quyền công khai | Kết quả cũ có thể lộ dữ liệu | Kiểm tra trạng thái/quyền trước khi trả dữ liệu nhạy cảm |

Đối với lỗi kho đích, retry phải có ngân sách và cơ chế giảm tải. Không thử lại vô hạn trong request người dùng. Với lỗi schema hoặc phiên bản cùng số khác nội dung, retry lặp lại cùng dữ liệu thường không giải quyết nguyên nhân; cần sửa hợp đồng hoặc dữ liệu rồi phát lại theo quy trình kiểm soát.

## 16. Đo khả năng tái tạo như một năng lực vận hành

Không chỉ đo độ trễ truy vấn. Bộ đo cần phản ánh cả khả năng phục hồi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tuổi sự kiện outbox chưa phát lâu nhất | Phát hiện nguồn đã đổi nhưng sự kiện chưa ra luồng |
| Độ trễ và checkpoint theo generation/partition | Phát hiện bản chiếu chậm và khoảng trống áp dụng |
| Thông lượng baseline và thông lượng consumer | Ước lượng thời gian dựng lại và tốc độ bắt kịp |
| Số lỗi schema, xung đột fingerprint, sự kiện cách ly | Phát hiện bản chiếu chưa đủ điều kiện tin cậy |
| Số ID thiếu, lệch phiên bản, lệch checksum | Đo sai lệch thực tế so với nguồn |
| p50/p95/p99 tìm kiếm, tỉ lệ lỗi, số ứng viên bị lọc bỏ | Đánh giá hiệu năng và ảnh hưởng của dữ liệu cũ |
| Thời gian đổi route, rollback và dọn generation cũ | Đánh giá quy trình chuyển đổi |
| Dung lượng hai thế hệ, log và cache trong lúc dựng lại | Kiểm tra đủ tài nguyên cho phục hồi |

Nếu tốc độ xử lý phần tăng thêm không vượt tốc độ dữ liệu mới phát sinh trong điều kiện thực tế, thế hệ mới có thể không bao giờ bắt kịp. Tăng số consumer chỉ giúp khi partitioning, kho đích và giới hạn kết nối cho phép; nó không loại bỏ các điểm nghẽn khác.

Thời gian dựng lại phải gồm tạo collection/chỉ mục, quét baseline, phát lại, bắt kịp, đối soát và chuyển tuyến. Đo cả khi nguồn vẫn nhận tải ghi. Tác vụ tái tạo cần giới hạn tài nguyên để không chiếm hết I/O và làm suy giảm dịch vụ đang hoạt động.

Mỗi kết quả đo phải ghi quy mô dữ liệu, kích thước document, phân bố tenant, lượng cập nhật, số kết nối và cấu hình quan tâm. Không lấy số đo trên một bộ dữ liệu đều và nhỏ để cam kết cho tenant có tải cực lớn.

## 17. Kết quả cần bàn giao

Bài thực hành hoàn tất khi có các bằng chứng sau:

1. Hợp đồng tìm kiếm: chuẩn hóa, phạm vi tenant, trường công khai, giới hạn kết quả và độ cũ chấp nhận.
2. Specification của phép chiếu cùng schema nguồn/sự kiện; phân biệt source version, projection schema version và generation ID.
3. Cập nhật bản chiếu nguyên tử theo phiên bản, xử lý sự kiện trùng, sai thứ tự và tombstone.
4. Quy trình bootstrap mô tả rõ baseline, `H0`, retention, checkpoint và điều kiện bắt kịp.
5. Kết quả đối soát dữ liệu và bộ truy vấn nghiệp vụ trên thế hệ mới.
6. Thử nghiệm dừng/khởi động lại, lỗi từng phần, cutover và rollback; ghi rõ trường hợp cần can thiệp.
7. Kế hoạch giữ/dọn generation, cache và tombstone phù hợp phạm vi phục hồi được hỗ trợ.

Khả năng tái tạo trở thành đáng tin cậy khi một thế hệ mới có thể được xây từ nguồn, theo kịp các thay đổi đang diễn ra, chứng minh được mức đầy đủ và nhận tải đọc bằng một bước chuyển tuyến có thể quan sát. Khi đó, thay đổi cách chuẩn hóa hoặc phục hồi mất chỉ mục là một quy trình đã biết, thay vì một chuỗi thao tác khẩn cấp dựa trên phỏng đoán.
