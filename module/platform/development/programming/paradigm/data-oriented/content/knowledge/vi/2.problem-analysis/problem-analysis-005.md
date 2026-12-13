# Phân biệt yêu cầu nghiệp vụ với lựa chọn cách lưu trữ

## 1. Vì sao cần tách hai câu hỏi?

Khi bắt đầu xây dựng một tính năng, nhóm phát triển thường nghĩ ngay đến bảng dữ liệu, document, cache hoặc loại cơ sở dữ liệu sẽ sử dụng. Cách bắt đầu này dễ khiến cấu trúc lưu trữ vô tình quyết định cách hiểu nghiệp vụ: một trường được đặt tên theo cột hiện có, một trạng thái được thêm chỉ vì thuận tiện truy vấn, hoặc một quy tắc bị bỏ qua vì công nghệ đang dùng khó biểu diễn nó.

Tư duy hướng dữ liệu khuyến khích làm rõ dữ liệu, hợp đồng và phép biến đổi. Muốn làm được điều đó, trước tiên cần phân biệt:

- **Yêu cầu nghiệp vụ** mô tả hệ thống phải giúp người dùng đạt được điều gì, những điều kiện nào phải đúng và kết quả nào được chấp nhận.
- **Lựa chọn lưu trữ** mô tả hệ thống tổ chức, ghi, đọc, tìm kiếm, đồng bộ và giữ dữ liệu bằng cơ chế kỹ thuật nào.

Hai câu hỏi có liên quan nhưng không thay thế nhau. Yêu cầu nghiệp vụ định nghĩa điều hệ thống phải bảo đảm. Cách lưu trữ là một trong các phương tiện để thực hiện và duy trì những bảo đảm đó. Một yêu cầu có thể được triển khai bằng nhiều kiểu lưu trữ khác nhau; ngược lại, cùng một cơ sở dữ liệu có thể phục vụ nhiều miền nghiệp vụ với quy tắc rất khác nhau.

Ví dụ, yêu cầu “không được bán vượt số lượng hàng đang có” là quy tắc nghiệp vụ. Dùng bảng quan hệ, kho key-value hay một dịch vụ quản lý tồn kho là quyết định kỹ thuật. Nếu thay PostgreSQL bằng một hệ thống khác, quy tắc không được bán vượt hàng vẫn phải đúng.

## 2. Phân biệt bốn lớp thông tin

Một cách hữu ích để tránh trộn lẫn khái niệm là xem xét bốn lớp từ mục đích đến triển khai:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Yêu cầu nghiệp vụ** | Người dùng cần kết quả gì? Điều gì bị cấm? | Không xác nhận đơn hàng nếu không đủ tồn kho; một chỗ ngồi chỉ được giữ bởi một khách tại một thời điểm |
| **Mô hình dữ liệu logic** | Những khái niệm, thuộc tính, quan hệ và trạng thái nào tồn tại trong miền? | Sản phẩm, lô hàng, số lượng khả dụng, yêu cầu giữ hàng, thời điểm hết hạn |
| **Hợp đồng và phép biến đổi** | Dữ liệu nào hợp lệ? Quy tắc nào biến trạng thái hiện tại thành trạng thái tiếp theo? | Số lượng đặt phải dương; giữ hàng làm giảm số lượng khả dụng và tạo một lượt giữ có hạn |
| **Mô hình lưu trữ vật lý** | Dữ liệu nằm ở đâu, được tổ chức và truy cập ra sao? | Bảng SQL, document, chỉ mục, khóa cache, phân vùng, bản sao và chính sách lưu trữ |

Không nên nhảy thẳng từ câu mô tả tính năng sang tên bảng hoặc tên sản phẩm cơ sở dữ liệu. Trước khi chọn cấu trúc vật lý, cần biết ý nghĩa dữ liệu và các bảo đảm cần duy trì.

### Yêu cầu nghiệp vụ không đồng nghĩa với yêu cầu phi chức năng

Trong phân tích bài toán, nên ghi nhận thêm hai nhóm ràng buộc:

- **Yêu cầu chức năng và quy tắc nghiệp vụ:** hệ thống thực hiện hành động nào, điều kiện chấp nhận là gì, trạng thái nào được phép chuyển sang trạng thái nào.
- **Thuộc tính chất lượng:** độ trễ, thông lượng, tính sẵn sàng, độ bền dữ liệu, khả năng phục hồi và mức nhất quán mà hệ thống cần.
- **Ràng buộc vận hành hoặc tổ chức:** ngân sách, kỹ năng đội ngũ, nền tảng được phép sử dụng, chính sách lưu giữ và khả năng giám sát.

Ví dụ “người dùng có thể xem lịch sử đơn hàng” là yêu cầu chức năng. “Trang lịch sử phản hồi trong tối đa 300 ms ở phân vị p95 với tải dự kiến” là mục tiêu chất lượng. “Dữ liệu phải được giữ trong khoảng thời gian do chính sách tổ chức quy định” là ràng buộc vòng đời dữ liệu. Các yêu cầu chất lượng và vận hành có thể ảnh hưởng mạnh đến lựa chọn lưu trữ, nhưng chúng vẫn cần được phát biểu độc lập và có tiêu chí kiểm chứng.

## 3. Cách viết yêu cầu nghiệp vụ trước khi nghĩ đến cơ sở dữ liệu

Một câu yêu cầu tốt cần đủ cụ thể để người phát triển, người kiểm thử và người phụ trách nghiệp vụ cùng hiểu một hành vi. Có thể dùng cấu trúc:

**Tác nhân + hành động + điều kiện + kết quả mong đợi + trường hợp bị từ chối.**

Ví dụ:

> Khi khách hàng yêu cầu giữ một sản phẩm với số lượng dương, hệ thống chỉ chấp nhận nếu số lượng khả dụng tại thời điểm xác nhận đủ đáp ứng. Nếu không đủ, hệ thống từ chối yêu cầu và không làm giảm tồn kho.

Từ câu này, ta có thể rút ra các quy tắc kiểm chứng được:

1. Số lượng yêu cầu phải lớn hơn 0.
2. Không thể giữ nhiều hơn số lượng khả dụng.
3. Một yêu cầu bị từ chối không được làm thay đổi số lượng khả dụng.
4. Khi giữ thành công, hệ thống phải ghi nhận lượng đã giữ và thông tin cần thiết để hoàn tất hoặc giải phóng lượt giữ.
5. Hai yêu cầu đồng thời không được cùng sử dụng một đơn vị tồn kho.

Quy tắc thứ năm đặc biệt quan trọng: nó nói về **tính đúng đắn dưới cạnh tranh**, không phải về một loại cơ sở dữ liệu cụ thể. Có thể cần transaction, phép cập nhật có điều kiện, khóa hoặc một giao thức phân chia quyền sở hữu. Cơ chế cụ thể chỉ được chọn sau khi hiểu mức bảo đảm cần có.

### Tìm các bất biến nghiệp vụ

**Bất biến (invariant)** là điều kiện phải luôn đúng trong mọi trạng thái hợp lệ của miền nghiệp vụ. Hãy hỏi:

- Giá trị nào không thể âm, rỗng hoặc vượt giới hạn?
- Một thực thể có thể ở những trạng thái nào? Chuyển trạng thái nào bị cấm?
- Quan hệ nào phải duy nhất hoặc phải tồn tại?
- Một hành động có thể xảy ra bao nhiêu lần? Có cần chống xử lý lặp (idempotency) không?
- Khi thao tác thất bại giữa chừng, phần nào phải được hoàn tác?
- Dữ liệu nào cần giữ lại để giải thích hoặc kiểm toán một quyết định trong quá khứ?
- Quy tắc có phụ thuộc thời gian, múi giờ, phiên bản giá hoặc thời điểm hiệu lực không?

Không phải mọi bất biến đều được thực thi ở cùng một tầng. Một số kiểm tra thuận tiện ở hàm nghiệp vụ; một số cần ràng buộc duy nhất, khóa ngoại hoặc transaction tại nơi lưu trữ để chống cạnh tranh. Điều quan trọng là xác định rõ bất biến trước, rồi phân công nơi bảo đảm nó.

## 4. Tách mô hình nghiệp vụ khỏi mô hình lưu trữ

Mô hình nghiệp vụ mô tả khái niệm theo ngôn ngữ của bài toán. Mô hình lưu trữ được tối ưu cho khả năng ghi, đọc, truy vấn và vận hành. Hai mô hình có thể gần nhau trong ứng dụng nhỏ, nhưng không có nghĩa chúng phải trùng khít.

Ví dụ trong nghiệp vụ giữ hàng:

| Khái niệm nghiệp vụ | Cách hiểu trong miền | Cách lưu trữ có thể dùng |
|---|---|---|
| Sản phẩm | Mặt hàng được định danh | Một bản ghi sản phẩm hoặc document |
| Tồn kho khả dụng | Số lượng có thể tiếp tục được giữ | Cột số nguyên, bộ đếm nguyên tử hoặc giá trị được suy ra |
| Lượt giữ hàng | Một yêu cầu giữ có trạng thái và thời hạn | Bản ghi riêng, document hoặc sự kiện |
| Hết hạn giữ hàng | Thời điểm sau đó lượt giữ không còn hiệu lực | Timestamp có chỉ mục, hàng đợi thời hạn hoặc tác vụ quét |
| Lịch sử thay đổi | Các sự kiện giải thích vì sao số lượng thay đổi | Nhật ký sự kiện, bảng lịch sử hoặc hệ thống audit |

Tên cột và kiểu lưu trữ không nên tự định nghĩa ngữ nghĩa. Chẳng hạn, trường `reserved_quantity` có thể là tổng lượng đang giữ, tổng lượng từng được giữ, hoặc lượng giữ chưa hết hạn. Ba ý nghĩa này khác nhau dù tên trường có vẻ gần giống. Hợp đồng phải định nghĩa rõ phạm vi, đơn vị, thời điểm và quy tắc cập nhật.

### Ví dụ về phép biến đổi độc lập với lưu trữ

Ta có thể mô tả quyết định nghiệp vụ bằng một hàm nhận dữ liệu và trả kết quả:

~~~typescript
type Stock = Readonly<{
  sku: string;
  available: number;
}>;

type ReservationDecision =
  | { accepted: true; quantity: number; remaining: number }
  | { accepted: false; reason: "INVALID_QUANTITY" | "INSUFFICIENT_STOCK" };

function decideReservation(
  stock: Stock,
  quantity: number
): ReservationDecision {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    return { accepted: false, reason: "INVALID_QUANTITY" };
  }

  if (quantity > stock.available) {
    return { accepted: false, reason: "INSUFFICIENT_STOCK" };
  }

  return {
    accepted: true,
    quantity,
    remaining: stock.available - quantity,
  };
}
~~~

Hàm trên thể hiện rõ quy tắc và có thể kiểm thử bằng các giá trị đầu vào mà không cần kết nối cơ sở dữ liệu. Tuy nhiên, nó chỉ quyết định dựa trên một ảnh chụp dữ liệu đã đọc. Nếu hai yêu cầu cùng đọc `available = 5` rồi mỗi yêu cầu giữ 4 đơn vị, cả hai lời gọi riêng lẻ đều có thể trả về thành công. Vì vậy, phép tính nghiệp vụ chưa đủ để bảo đảm tính đúng đắn khi có cập nhật đồng thời.

Tầng lưu trữ phải thực hiện thay đổi theo cách nguyên tử. Với cơ sở dữ liệu quan hệ, một hướng triển khai là cập nhật có điều kiện:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

Ứng dụng kiểm tra số dòng được cập nhật: một dòng nghĩa là thao tác giữ hàng đã chiếm được số lượng; không có dòng nghĩa là mã hàng không tồn tại hoặc số lượng không còn đủ. Trong thực tế, cần phân biệt hai nguyên nhân nếu nghiệp vụ yêu cầu thông báo riêng, và việc tạo bản ghi reservation phải nằm trong cùng transaction với cập nhật tồn kho.

Điểm cần nhớ: câu lệnh SQL là **một cách thực hiện bảo đảm nghiệp vụ**. Nếu chuyển sang kho dữ liệu khác, hệ thống vẫn phải bảo đảm không giữ vượt tồn và phải xử lý cạnh tranh tương đương.

## 5. Chọn cách lưu trữ dựa trên yêu cầu và cách truy cập dữ liệu

Sau khi hiểu quy tắc và mô hình logic, hãy mô tả những thao tác thực tế mà hệ thống cần thực hiện. Các câu hỏi hữu ích gồm:

- Dữ liệu được đọc theo khóa định danh, theo quan hệ, theo khoảng thời gian hay theo nhiều điều kiện kết hợp?
- Tỷ lệ đọc/ghi là bao nhiêu? Ghi theo từng bản ghi hay theo lô?
- Có cần cập nhật nhiều thực thể trong một giao dịch nguyên tử không?
- Có cần tìm kiếm toàn văn, tổng hợp theo cột hoặc truy vấn lịch sử dài hạn không?
- Dữ liệu có quan hệ chặt chẽ, cấu trúc linh hoạt hay kích thước lớn không đồng đều?
- Mức nhất quán nào cần thiết ngay sau khi ghi? Đọc từ bản sao trễ có chấp nhận được không?
- Dữ liệu cần tồn tại bao lâu, sao lưu và phục hồi ra sao?
- Khối lượng hiện tại và dự kiến là bao nhiêu? Đường tăng trưởng nào đã có bằng chứng?

Các câu trả lời này tạo thành **mẫu truy cập (access patterns)**. Mẫu truy cập là đầu vào quan trọng cho thiết kế vật lý, nhưng không được dùng để thay đổi ý nghĩa của yêu cầu nghiệp vụ.

### Các nhóm lưu trữ thường gặp

| Nhóm | Thường phù hợp khi | Điểm cần cân nhắc |
|---|---|---|
| Cơ sở dữ liệu quan hệ | Quan hệ rõ, truy vấn kết hợp, ràng buộc và transaction nhiều bản ghi quan trọng | Cần thiết kế schema, chỉ mục, transaction và kế hoạch mở rộng phù hợp |
| Kho document | Bản ghi có cấu trúc lồng nhau, thường được đọc/ghi theo một aggregate | Quan hệ chéo, cập nhật một phần và truy vấn nhiều document có thể phức tạp |
| Key-value | Truy cập chủ yếu theo khóa, cần thao tác đơn giản và nhanh | Truy vấn theo thuộc tính hoặc quan hệ thường hạn chế; cần thiết kế khóa và vòng đời |
| Cache | Giảm tải đọc hoặc giảm độ trễ cho dữ liệu có thể tái tạo hay có chính sách hết hạn | Không nên mặc định là nguồn dữ liệu chuẩn; cần xử lý stale data và cache invalidation |
| Event log / event store | Cần lưu chuỗi sự kiện có thứ tự để tái dựng hoặc giải thích thay đổi | Phải quản lý phiên bản sự kiện, projection, tính lặp và độ trễ đọc |
| Kho dữ liệu phân tích dạng cột | Truy vấn tổng hợp trên lượng dữ liệu lớn, đọc một số cột qua nhiều hàng | Không nhất thiết phù hợp cho cập nhật giao dịch nhỏ, thường xuyên |
| Hệ thống tìm kiếm | Tìm toàn văn, xếp hạng và lọc theo nội dung | Chỉ mục thường được cập nhật bất đồng bộ; không thay thế nguồn dữ liệu giao dịch |

Không có nhóm nào “tốt nhất” cho mọi bài toán. Một sản phẩm có thể dùng cơ sở dữ liệu giao dịch làm nguồn chuẩn, cache cho đọc nóng, hệ thống tìm kiếm cho truy vấn văn bản và kho phân tích cho báo cáo. Mỗi bản sao cần có chủ sở hữu, cách đồng bộ, độ trễ chấp nhận được và cách khôi phục rõ ràng.

### Bảng truy vết từ yêu cầu đến quyết định kỹ thuật

Một quyết định lưu trữ có thể được giải thích bằng chuỗi truy vết:

| Yêu cầu hoặc quy tắc | Dữ liệu logic | Mẫu truy cập | Cơ chế kỹ thuật cần đánh giá | Cách kiểm chứng |
|---|---|---|---|---|
| Không giữ vượt tồn kho | Sản phẩm, số lượng khả dụng, lượt giữ | Nhiều yêu cầu cùng cập nhật một mã hàng | Cập nhật nguyên tử, transaction hoặc compare-and-set | Kiểm thử cạnh tranh; tổng lượng giữ không vượt tồn |
| Tra cứu lịch sử giữ hàng | Lượt giữ, trạng thái, thời điểm | Lọc theo sản phẩm/khách và khoảng thời gian | Chỉ mục theo khóa và thời gian; bảng lịch sử hoặc event log | Đo độ trễ với dữ liệu có quy mô đại diện |
| Tự giải phóng lượt giữ hết hạn | Thời hạn, trạng thái lượt giữ | Tìm các lượt giữ đến hạn theo lô | Chỉ mục thời gian, hàng đợi trì hoãn hoặc tác vụ quét | Kiểm tra không giải phóng hai lần và không giải phóng lượt đã hoàn tất |
| Báo cáo xu hướng theo tháng | Các thay đổi tồn kho và giao dịch | Tổng hợp nhiều bản ghi theo thời gian | Bảng tổng hợp hoặc kho phân tích | Đối chiếu tổng số với nguồn giao dịch |

Bảng truy vết giúp trả lời “vì sao chọn cơ chế này?” và cũng giúp nhận ra quyết định chưa có căn cứ. Nếu một lựa chọn công nghệ không liên hệ được với quy tắc, mẫu truy cập hoặc thuộc tính chất lượng nào, có thể nó đang được chọn theo thói quen.

## 6. Những cách nhầm lẫn thường gây ra thiết kế kém

### 6.1. Để cấu trúc bảng quyết định quy tắc nghiệp vụ

Ví dụ, vì bảng hiện tại chỉ có một trường `status`, nhóm phát triển gộp “đang chờ xác nhận”, “đã thanh toán” và “đang giao” vào một chuỗi tùy ý. Sau đó nhiều phần của ứng dụng tự suy diễn trạng thái kế tiếp.

**Cách xử lý:** xác định state machine và các chuyển trạng thái hợp lệ trước; sau đó chọn cách lưu trạng thái hiện tại, lịch sử chuyển đổi hoặc cả hai.

### 6.2. Xem kiểu dữ liệu của cơ sở dữ liệu là hợp đồng đầy đủ

Một cột `INTEGER NOT NULL` không thể diễn đạt hết ý nghĩa “số lượng nguyên dương theo đơn vị sản phẩm, không vượt hạn mức nghiệp vụ”. Một cột timestamp cũng không tự nói rõ múi giờ, thời điểm hiệu lực hay cách xử lý ngày lễ.

**Cách xử lý:** mô tả đơn vị, miền giá trị, ngữ nghĩa thời gian và xác thực ở ranh giới. Dùng constraint của cơ sở dữ liệu để củng cố các bất biến có thể thực thi tại đó.

### 6.3. Chọn cơ sở dữ liệu trước khi hiểu truy vấn và tính nhất quán

Chọn một kho vì nó phổ biến hoặc vì nhóm đã quen có thể dẫn tới việc mô phỏng transaction, join hoặc unique constraint bằng nhiều bước dễ lỗi.

**Cách xử lý:** lập danh sách thao tác đọc/ghi, yêu cầu nhất quán, khối lượng và giới hạn vận hành; thử nghiệm một lát cắt đại diện trước khi cam kết.

### 6.4. Cho rằng cache là nguồn dữ liệu chuẩn

Cache có thể hết hạn, bị xóa hoặc chứa giá trị cũ. Nếu dùng cache làm nơi quyết định tồn kho cuối cùng mà không có giao thức đồng bộ phù hợp, hệ thống có thể nhận yêu cầu dựa trên dữ liệu không còn đúng.

**Cách xử lý:** chỉ rõ nguồn dữ liệu có thẩm quyền cho từng quy tắc. Nếu cache tham gia quyết định ghi, cần thiết kế nhất quán, phục hồi và xử lý lỗi như một phần của hợp đồng hệ thống.

### 6.5. Đồng nhất mô hình nghiệp vụ với ORM

Khi đối tượng nghiệp vụ kế thừa trực tiếp lớp ORM hoặc mang theo lazy-loading, transaction và quan hệ cơ sở dữ liệu, việc kiểm thử và thay đổi cách lưu trữ có thể trở nên khó khăn. Tuy nhiên, không phải ứng dụng nào cũng cần một lớp mapping riêng cho mọi bảng.

**Cách xử lý:** tách khi sự khác biệt về ngữ nghĩa, vòng đời hoặc nhu cầu thay đổi tạo ra giá trị rõ ràng. Với ứng dụng nhỏ, dùng cùng một kiểu có thể hợp lý nếu các phụ thuộc lưu trữ không làm rò rỉ vào quy tắc cốt lõi.

### 6.6. Chuẩn hóa hoặc phi chuẩn hóa theo khẩu hiệu

Chuẩn hóa giúp giảm dữ liệu lặp và tránh cập nhật không nhất quán. Phi chuẩn hóa có thể giảm số lần đọc hoặc giúp truy vấn theo mẫu phổ biến. Cả hai đều có chi phí.

**Cách xử lý:** giữ mô hình logic dễ hiểu; chỉ tạo bản sao hoặc dữ liệu tổng hợp khi có mẫu truy cập và số đo chứng minh lợi ích. Xác định cách cập nhật, sửa sai và tái tạo dữ liệu dẫn xuất.

## 7. Một quy trình phân tích có thể áp dụng

Hãy đi qua các bước sau cho mỗi tính năng hoặc luồng dữ liệu:

**Bước 1 — Mô tả kết quả người dùng cần.** Viết bằng ngôn ngữ nghiệp vụ, tránh tên bảng, tên cache hoặc tên dịch vụ.

**Bước 2 — Liệt kê quy tắc và trường hợp biên.** Ghi rõ điều kiện chấp nhận/từ chối, bất biến, chuyển trạng thái, thao tác lặp, lỗi giữa chừng và cập nhật đồng thời.

**Bước 3 — Xác định dữ liệu logic.** Đặt tên khái niệm, thuộc tính, quan hệ, đơn vị, miền giá trị, vòng đời và nguồn gốc dữ liệu. Đánh dấu dữ liệu gốc với dữ liệu dẫn xuất.

**Bước 4 — Viết hợp đồng xử lý.** Xác định đầu vào, đầu ra, lỗi có thể xảy ra và phép biến đổi trạng thái. Tách quy tắc có thể kiểm thử độc lập khỏi I/O khi điều đó giúp làm rõ trách nhiệm.

**Bước 5 — Liệt kê mẫu truy cập và thuộc tính chất lượng.** Đưa ra truy vấn, tần suất, khối lượng, mức nhất quán, độ trễ, độ bền và yêu cầu phục hồi. Phân biệt số liệu đã đo với dự báo.

**Bước 6 — Đánh giá một vài phương án lưu trữ.** Với từng phương án, ghi cơ chế bảo đảm bất biến, ưu điểm cho mẫu truy cập, chi phí vận hành, giới hạn và phương án di chuyển.

**Bước 7 — Kiểm chứng bằng lát cắt nhỏ.** Tạo thử nghiệm có dữ liệu đại diện, kiểm tra tính đúng đắn trước rồi đo hiệu năng. Không dùng benchmark chỉ đo một vòng lặp nếu nút thắt thực tế nằm ở transaction, mạng hoặc truy vấn.

**Bước 8 — Ghi lại quyết định.** Lưu bối cảnh, lựa chọn, phương án đã cân nhắc, hệ quả, giả định và điều kiện cần xem xét lại. Khi yêu cầu hoặc tải thay đổi, có cơ sở để đánh giá lại.

## 8. Ví dụ hoàn chỉnh: giữ chỗ cho một buổi học

Giả sử một nền tảng cho phép học viên giữ chỗ trong lớp có giới hạn số lượng.

### 8.1. Phát biểu yêu cầu nghiệp vụ

- Học viên có thể yêu cầu giữ một chỗ trong lớp còn chỗ trống.
- Một học viên không thể có hai lượt giữ còn hiệu lực cho cùng một lớp.
- Khi giữ chỗ thành công, hệ thống dành một chỗ trong thời hạn quy định.
- Nếu hết hạn mà chưa xác nhận, chỗ được giải phóng để người khác sử dụng.
- Khi lớp đã đủ chỗ, yêu cầu mới phải bị từ chối.

Những quy tắc này không nói phải dùng bảng SQL, Redis hay document store. Chúng nói hệ thống phải bảo vệ giới hạn chỗ và vòng đời lượt giữ.

### 8.2. Mô hình dữ liệu logic

| Khái niệm | Thuộc tính tiêu biểu | Ý nghĩa |
|---|---|---|
| Lớp học | `classId`, `capacity`, `schedule` | Lớp có định danh, sức chứa và lịch |
| Lượt giữ chỗ | `reservationId`, `studentId`, `classId`, `status`, `expiresAt` | Một yêu cầu giữ chỗ có thời hạn |
| Chỗ còn khả dụng | `classId`, `availableSeats` | Số chỗ có thể tiếp tục được giữ tại thời điểm xác định |

Có thể biểu diễn các trạng thái lượt giữ là `HELD`, `CONFIRMED`, `EXPIRED` và `CANCELLED`. Chuyển từ `HELD` sang `CONFIRMED` hoặc `EXPIRED` cần tuân theo điều kiện thời gian và quy tắc nghiệp vụ. Một lượt đã xác nhận không thể bị tác vụ hết hạn chuyển ngược thành `EXPIRED`.

### 8.3. Mẫu truy cập

- Đọc thông tin lớp và số chỗ còn lại.
- Tạo lượt giữ và giảm số chỗ khả dụng.
- Tìm lượt giữ theo học viên và lớp để chống giữ trùng.
- Tìm lượt giữ đến hạn để giải phóng chỗ.
- Xem danh sách học viên đã xác nhận.

Các thao tác tạo lượt giữ, chống giữ trùng và giảm số chỗ cần phối hợp để tránh hai yêu cầu cùng chiếm một chỗ cuối cùng. Tác vụ hết hạn cũng cần cập nhật trạng thái và trả chỗ theo cách không chạy hai lần gây tăng số chỗ sai.

### 8.4. Một phương án lưu trữ quan hệ

Có thể dùng các bảng `class`, `reservation` và một trường đếm chỗ khả dụng trong `class`. Ràng buộc duy nhất có điều kiện hoặc một cơ chế tương đương có thể ngăn nhiều lượt giữ đang hiệu lực của cùng học viên cho cùng lớp. Transaction bao gồm việc kiểm tra/giảm chỗ và tạo lượt giữ.

Để tránh tranh chấp ở chỗ cuối cùng, thao tác cập nhật có điều kiện có thể có dạng:

~~~sql
UPDATE class
SET available_seats = available_seats - 1
WHERE class_id = :class_id
  AND available_seats > 0;
~~~

Ứng dụng chỉ tạo lượt giữ khi cập nhật thành công, trong cùng transaction. Nếu transaction thất bại, cả hai thay đổi phải được hoàn tác. Khi giải phóng lượt giữ, cần bảo đảm chỉ lượt đang ở trạng thái `HELD` và đã hết hạn mới được chuyển trạng thái và trả lại chỗ; điều kiện cập nhật trạng thái phải ngăn việc giải phóng lặp.

Đây là một phương án, không phải yêu cầu nghiệp vụ. Một hệ thống khác có thể dùng một dịch vụ quản lý chỗ ngồi hoặc cơ chế lưu trữ khác, miễn là vẫn bảo đảm cùng các bất biến, có thể phục hồi khi lỗi và hỗ trợ các mẫu truy cập cần thiết.

### 8.5. Điều gì sẽ khiến ta chọn phương án khác?

Nếu lớp có số lượng rất lớn và lượt giữ phát sinh liên tục, cần đo tải ghi trên cùng một bản ghi đếm chỗ. Nếu người dùng thường xuyên tìm lớp theo nhiều tiêu chí, cần đánh giá chỉ mục và hệ thống tìm kiếm. Nếu cần báo cáo xu hướng đăng ký dài hạn, có thể đưa dữ liệu dẫn xuất sang kho phân tích. Mỗi thay đổi này giải quyết một mẫu truy cập hoặc thuộc tính chất lượng; không làm thay đổi định nghĩa “một chỗ chỉ được cấp cho một học viên”.

## 9. Checklist trước khi chốt thiết kế lưu trữ

Hãy dùng checklist sau trong buổi phân tích hoặc review thiết kế:

- [ ] Yêu cầu được viết bằng ngôn ngữ nghiệp vụ, không phụ thuộc tên bảng hoặc công nghệ.
- [ ] Các bất biến, trạng thái hợp lệ và trường hợp từ chối đã được liệt kê.
- [ ] Đơn vị, miền giá trị, thời gian hiệu lực và nguồn gốc dữ liệu đã rõ.
- [ ] Mô hình logic phân biệt dữ liệu gốc với dữ liệu dẫn xuất.
- [ ] Các phép biến đổi quan trọng có đầu vào, đầu ra và lỗi xác định.
- [ ] Mẫu đọc/ghi, tính đồng thời và yêu cầu nhất quán đã được mô tả.
- [ ] Mục tiêu độ trễ, thông lượng, độ bền và phục hồi có cách đo hoặc tiêu chí nghiệm thu.
- [ ] Mỗi lựa chọn lưu trữ gắn với một yêu cầu, mẫu truy cập hoặc ràng buộc cụ thể.
- [ ] Đã xác định nguồn dữ liệu có thẩm quyền và cách đồng bộ các bản sao/cache.
- [ ] Có cách kiểm thử bất biến, cạnh tranh và phục hồi sau lỗi.
- [ ] Chi phí vận hành, di chuyển và tiến hóa schema được cân nhắc.

## 10. Bài tập tự luyện

**Bài tập 1 — Tách câu yêu cầu:** Với tính năng “người dùng có thể hủy đơn hàng”, hãy viết ít nhất năm quy tắc nghiệp vụ. Làm rõ thời điểm nào được hủy, hoàn tiền ra sao, đơn đã giao có được hủy không và thao tác lặp được xử lý thế nào. Không đề cập bảng hay cơ sở dữ liệu.

**Bài tập 2 — Tạo hai mô hình:** Với một giỏ hàng, mô tả mô hình dữ liệu logic gồm sản phẩm, dòng hàng, số lượng và giá tại thời điểm đặt. Sau đó phác thảo một mô hình lưu trữ quan hệ và một mô hình document. Chỉ ra phần nào khác nhau và quy tắc nào phải giữ nguyên.

**Bài tập 3 — Truy vết quyết định:** Chọn một yêu cầu như “xem lịch sử giao dịch trong 12 tháng”. Liệt kê mẫu truy cập, khối lượng dự kiến, mục tiêu độ trễ và hai phương án lưu trữ. Ghi cách kiểm chứng từng phương án bằng dữ liệu đại diện.

**Bài tập 4 — Phát hiện lỗi cạnh tranh:** Hai yêu cầu cùng đọc số chỗ còn lại bằng 1 rồi cùng ghi giảm xuống 0. Giải thích vì sao kiểm tra ở tầng ứng dụng riêng lẻ chưa đủ, và nêu cơ chế nguyên tử cần có ở tầng lưu trữ.

Bạn hoàn thành tốt chủ đề khi có thể giải thích một quyết định lưu trữ bằng yêu cầu và bằng chứng cụ thể, đồng thời chỉ ra những quy tắc nghiệp vụ vẫn phải đúng nếu thay đổi công nghệ lưu trữ.

## Kết luận

Hãy bắt đầu bằng việc xác định **người dùng cần điều gì, trạng thái nào hợp lệ và hệ thống phải bảo đảm điều gì**. Từ đó xây mô hình dữ liệu logic và hợp đồng xử lý. Chỉ sau khi hiểu cách dữ liệu được đọc, ghi, chia sẻ và giữ qua thời gian mới chọn mô hình lưu trữ vật lý. Cách phân tách này giúp thiết kế hướng dữ liệu giữ được ý nghĩa nghiệp vụ, dễ kiểm thử và có thể thay đổi kỹ thuật khi tải hoặc yêu cầu tiến hóa.
