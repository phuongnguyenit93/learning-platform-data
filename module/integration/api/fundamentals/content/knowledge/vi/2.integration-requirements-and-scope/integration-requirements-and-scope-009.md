# Cân bằng tính tổng quát, sự đơn giản và nhu cầu mở rộng

Trong thiết kế API tích hợp, hai cực đoan đều gây chi phí lâu dài: tạo một API chỉ giải quyết đúng màn hình hiện tại khiến mỗi hệ thống dùng mới cần một endpoint khác, hoặc tạo một giao diện “làm được mọi thứ” với hàng chục tham số, nhiều chế độ và luật ngầm mà không client nào hiểu hết. Thiết kế hiệu quả nằm ở chỗ **đủ tổng quát cho nhu cầu đã được xác nhận, đủ đơn giản để dùng và vận hành đúng, đồng thời có ranh giới để mở rộng khi nhu cầu thay đổi**.

Bài học thuộc chương **Xác định nhu cầu tích hợp và phạm vi hợp đồng** của module `INTEGRATION_API_FUNDAMENTALS`. Trong bối cảnh thiết kế API như hợp đồng giao tiếp giữa các hệ thống, mục tiêu là học cách xác định mức trừu tượng phù hợp, kiểm soát phạm vi, cân nhắc khả năng tương thích, bảo mật, độ tin cậy và hiệu năng, rồi ra quyết định có thể giải thích và kiểm chứng.

## 1. Ba mục tiêu thường kéo theo những đánh đổi khác nhau

Trước khi bàn đến endpoint hay payload, cần phân biệt chính xác ba thuộc tính.

| Thuộc tính | Câu hỏi thiết kế | Dấu hiệu đạt được | Hiểu lầm dễ gặp |
|---|---|---|---|
| **Tính tổng quát (generality)** | Một hợp đồng có phục vụ được nhiều nhu cầu cùng bản chất không? | Nhiều consumer dùng cùng ngữ nghĩa tài nguyên và thao tác mà không cần nhánh riêng | “Thêm thật nhiều tham số thì API tổng quát” |
| **Sự đơn giản (simplicity)** | Consumer có thể hiểu, gọi, kiểm thử và xử lý lỗi với ít gánh nặng hợp lý không? | Trường, mã lỗi, quy tắc và luồng thao tác rõ ràng; ít ngoại lệ | “Ít dòng code hoặc ít endpoint là đơn giản” |
| **Khả năng mở rộng (extensibility)** | Khi xuất hiện nhu cầu mới, hệ thống và hợp đồng có thay đổi có kiểm soát được không? | Có thể thêm chức năng phù hợp mà không liên tục phá vỡ client hiện hữu | “Định nghĩa một trường `data: any` là mở rộng tốt” |

Ví dụ, một endpoint `POST /v1/query` nhận “tên bảng, danh sách cột và điều kiện” rất tổng quát về mặt cú pháp, nhưng khiến client hiểu cấu trúc lưu trữ nội bộ và khó giới hạn quyền truy cập. Ngược lại, một API chỉ trả chuỗi `"12"` cho màn hình hiển thị tồn kho có ít trường nhưng thiếu ý nghĩa đơn vị, nguồn dữ liệu và thời điểm cập nhật.

**Tổng quát không nhất thiết đối lập với đơn giản:** một mô hình tài nguyên ổn định, đặt tên tốt có thể phục vụ nhiều consumer và vẫn dễ học. Vấn đề thường nằm ở việc tổng quát hóa **trước khi có đủ bằng chứng về điểm chung**.

### Phạm vi hợp đồng không bằng phạm vi toàn hệ thống

Hệ thống nội bộ có thể quản lý kiểm kê, điều chuyển, đặt giữ hàng, dự báo nhu cầu và định giá. API tra cứu tồn kho cho đối tác chỉ cần công bố một phần chức năng đó. “Hệ thống có dữ liệu” không có nghĩa “API phải cho phép truy cập mọi dữ liệu”.

Phạm vi tích hợp cần xác định rõ:

- **Ai sử dụng:** website, POS, đối tác B2B, dịch vụ nội bộ hay hệ thống ngoài tổ chức.
- **Họ cần làm gì:** xem khả dụng để bán, đặt giữ, cập nhật tồn, hay đối soát?
- **Dữ liệu gì:** định danh SKU, địa điểm, số lượng, đơn vị, thời điểm cập nhật.
- **Ràng buộc gì:** quyền truy cập, tần suất gọi, độ trễ, mức mới của dữ liệu, quy tắc lỗi và retry.
- **Không thuộc bản phát hành này:** thao tác khác nghiệp vụ, truy vấn tùy ý, báo cáo phân tích hoặc đồng bộ hai chiều nếu chưa được yêu cầu.

## 2. Lấy bằng chứng từ nhu cầu tích hợp trước khi chọn mức trừu tượng

Giả sử một doanh nghiệp muốn công bố **khả dụng tồn kho theo sản phẩm và địa điểm**. Hai consumer đã xác nhận là website bán hàng và hệ thống POS; một đối tác B2B có thể xuất hiện sau. Đây là **tình huống minh họa**, không phải yêu cầu thực tế của một doanh nghiệp cụ thể.

Bảng phân tích nhu cầu ban đầu:

| Câu hỏi | Website | POS | Tác động đến hợp đồng |
|---|---|---|---|
| Tra cứu gì? | Tồn có thể bán cho một SKU tại địa điểm phục vụ | Tồn có thể bán cho SKU tại cửa hàng | Có thể chung khái niệm “khả dụng theo SKU và địa điểm” |
| Cần dữ liệu nào? | Số lượng khả dụng, thời điểm cập nhật | Số lượng khả dụng, thời điểm cập nhật | Trả một biểu diễn chung thay vì theo tên ứng dụng |
| Tần suất bao nhiêu? | Phụ thuộc lượt xem/đặt hàng | Phụ thuộc số lần quét hàng | Cần đo tải thay vì đoán trước |
| Xử lý lỗi ra sao? | Không được hiển thị “còn 0” khi nguồn bị lỗi | Không được cho phép bán vượt tồn do hiểu sai lỗi | Phân biệt hết hàng với không lấy được dữ liệu |
| Có cần tra cứu hàng loạt? | Chưa được xác nhận | Chưa được xác nhận | Chưa đưa batch query vào hợp đồng đầu tiên |
| Cần quản lý giữ hàng? | Chức năng đặt hàng xử lý riêng | Quy trình bán hàng xử lý riêng | Không gộp thao tác giữ hàng vào endpoint chỉ đọc |

Hai consumer có **nhu cầu nghiệp vụ trùng nhau** ở khả năng tra cứu. Đó là tín hiệu nên tổng quát hóa *ý nghĩa* tài nguyên; chưa có bằng chứng để tạo cơ chế truy vấn tùy ý cho mọi bài toán kho.

Nên đặt câu hỏi cho các bên liên quan theo dạng tình huống cụ thể:

1. “Khi SKU không tồn tại, màn hình của bạn phải xử lý ra sao?”
2. “Nếu hệ thống tồn kho tạm thời không phản hồi, bạn muốn hiển thị gì và có được tiếp tục tạo đơn không?”
3. “Bạn cần tồn kho ở một cửa hàng, một vùng hay tất cả kho? Cách tổng hợp có quy tắc gì?”
4. “Trong một thao tác, bạn cần tra cứu một hay nhiều SKU? Có số đo nào về lượng gọi không?”
5. “Khi cần thêm kênh bán hàng, điều gì phải giống nhau và điều gì được phép khác?”

Câu trả lời giúp phân biệt **yêu cầu chắc chắn**, **giả định cần xác minh** và **khả năng tương lai**. Chỉ khả năng được nêu trong một cuộc họp không tự động trở thành phạm vi của API.

## 3. Ba thiết kế cho cùng một nhu cầu

### Phương án A — API quá riêng theo từng consumer

```http
GET /v1/website/stock/SKU-51
GET /v1/pos/quantity/SKU-51?store=HN-01
```

Hai endpoint phục vụ gần như cùng một thông tin nhưng có đường dẫn, trường và lỗi khác nhau. Nếu cả hai lại phải đọc cùng nguồn tồn kho, nhóm phát triển dễ sao chép logic và tạo kết quả lệch nhau theo kênh.

Phương án này có thể phù hợp khi website và POS **thực sự có hợp đồng nghiệp vụ khác nhau**, ví dụ một kênh chỉ công bố tình trạng “có thể đặt”, kênh kia phải tính số lượng giữ hàng tại quầy theo quy tắc riêng. Nhưng không nên tách chỉ vì có hai ứng dụng.

### Phương án B — API tài nguyên vừa đủ tổng quát

```http
GET /v1/products/SKU-51/availability?locationId=HN-01 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "sku": "SKU-51",
  "locationId": "HN-01",
  "availableQuantity": 12,
  "unit": "piece",
  "asOf": "2026-11-20T09:15:00Z"
}
```

Endpoint mô tả **khả dụng tồn kho của một SKU tại một địa điểm**, không gắn với tên ứng dụng. Giả định hợp đồng nêu rõ:

- `availableQuantity` là **số lượng có thể cam kết bán** theo quy tắc nghiệp vụ thống nhất, không đồng nghĩa tổng số vật lý còn trong kho.
- `unit` là đơn vị đo; trong ví dụ `piece` có nghĩa là từng sản phẩm, số lượng phải là số nguyên không âm.
- `asOf` là thời điểm của dữ liệu tồn kho làm căn cứ tính toán, **không đơn thuần là lúc API gửi phản hồi**.
- `locationId` là địa điểm thuộc phạm vi đã được consumer cấp quyền, không phải khóa bảng nội bộ do client được phép suy đoán.
- Ví dụ dùng `Cache-Control: no-store` để không lưu response trong HTTP cache; header này **không tự bảo đảm dữ liệu thời gian thực**. Độ mới còn phụ thuộc luồng cập nhật tồn và chính sách nghiệp vụ.

Nếu hệ thống có cơ chế quản lý kho phức tạp, API vẫn chỉ công bố những thông tin client cần. Khi thêm consumer thứ ba với cùng nhu cầu, nó có thể tái sử dụng hợp đồng này.

### Phương án C — Truy vấn tổng quát quá mức

```http
POST /v1/data/query HTTP/1.1
Content-Type: application/json

{
  "entity": "inventory",
  "select": ["sku", "location", "available", "costPrice"],
  "filter": {
    "field": "sku",
    "operator": "=",
    "value": "SKU-51"
  },
  "join": ["warehouses", "reservations"],
  "sort": [{"field": "available", "direction": "desc"}]
}
```

Đây là ví dụ **chủ ý minh họa thiết kế có rủi ro**, không phải mẫu endpoint được khuyến nghị. Bên cung cấp phải xây trình phân tích biểu thức, phân quyền từng trường và phép nối, kiểm soát truy vấn tốn tài nguyên, ổn định schema và xử lý lỗi rất rộng. Consumer lại bị buộc hiểu tên thực thể, trường hoặc quan hệ của hệ thống bên trong.

Một API truy vấn tổng quát có thể có chỗ đứng trong sản phẩm phân tích dữ liệu thực thụ, khi ngôn ngữ truy vấn và cơ chế quản trị là **giá trị cốt lõi đã được yêu cầu**. Nó hiếm khi là xuất phát điểm hợp lý cho nhu cầu chỉ đọc tồn kho theo SKU.

### So sánh quyết định

| Tiêu chí | A — Theo ứng dụng | B — Theo tài nguyên nghiệp vụ | C — Truy vấn tổng quát |
|---|---|---|---|
| Hiểu và triển khai ban đầu | Dễ cho mỗi app riêng | Dễ khi các app chia sẻ ngữ nghĩa | Phức tạp do ngôn ngữ truy vấn |
| Tái sử dụng giữa consumer | Thấp nếu hợp đồng trùng lặp | Tốt trong phạm vi tra cứu khả dụng | Rộng về cú pháp nhưng có thể mơ hồ về nghiệp vụ |
| Kiểm soát quyền | Từng endpoint | Theo tài nguyên/địa điểm | Có thể cần phân quyền tới trường, phép nối, biểu thức |
| Dự đoán hiệu năng | Dễ hơn nhưng trùng logic | Dễ giới hạn tập tham số | Khó nếu cho query tùy ý |
| Chi phí thay đổi | Nhiều bản sao dễ lệch | Phụ thuộc ổn định ngữ nghĩa resource | Dễ lộ phụ thuộc lưu trữ và ảnh hưởng rộng |
| Phù hợp với nhu cầu minh họa | Hạn chế | **Lựa chọn hợp lý ban đầu** | Quá mức nếu thiếu yêu cầu phân tích tổng quát |

**Lý do chọn B:** vừa đủ cho **hai consumer và nghiệp vụ đã được xác nhận**, giữ giới hạn rõ để kiểm soát độ tin cậy và cho phép mở rộng có căn cứ. Không phải vì B luôn tốt hơn cho mọi hệ thống.

## 4. Đơn giản ở góc nhìn người dùng API, không chỉ ở phần triển khai

Một API có thể ngắn trong code server nhưng rất khó dùng vì quy tắc thiếu rõ ràng. Chẳng hạn:

```http
GET /stock?x=SKU-51&y=HN-01&mode=3
```

Client phải hỏi thêm `x`, `y`, `mode=3` nghĩa là gì, lỗi nào tương ứng với trường hợp nào và kết quả còn chính xác trong bao lâu. Đơn giản có nghĩa là **giảm số quyết định mà mỗi consumer phải tự suy đoán**.

Các cách giảm độ phức tạp hữu ích:

- **Tên gọi theo miền nghiệp vụ:** `availableQuantity` rõ hơn `q` hoặc `value`; `locationId` rõ hơn `x`.
- **Ít chế độ với ngữ nghĩa nhất quán:** tránh một endpoint mang nhiều vai trò không liên quan qua `mode` hoặc `action`.
- **Giá trị có đơn vị và thời gian:** số lượng, tiền, thời gian, tỷ lệ phần trăm và enum phải có ý nghĩa công bố.
- **Bắt buộc rõ, tùy chọn có mặc định rõ:** tham số tùy chọn không nên tạo kết quả phụ thuộc giả định bí mật của server.
- **Lỗi có thể xử lý:** phân biệt dữ liệu hợp lệ nhưng bằng 0 với lỗi thiếu quyền, sai yêu cầu hay nguồn tạm không khả dụng.
- **Không rò rỉ khái niệm nội bộ:** client không nên cần biết tên class, bảng DB, tên queue hoặc thứ tự gọi các dịch vụ bên trong.

Đôi khi **hai endpoint nhỏ có trách nhiệm rõ** đơn giản hơn một endpoint với mười nhánh. Ví dụ việc *tra cứu tồn kho* và *giữ hàng cho đơn* có tác dụng nghiệp vụ khác nhau; giữ chúng thành hai hợp đồng riêng làm yêu cầu về quyền, idempotency và giao dịch dễ hiểu hơn.

## 5. Tổng quát hóa đúng điểm chung: ngữ nghĩa trước, cơ chế sau

Tổng quát hóa bền vững không bắt đầu từ việc gộp tất cả thuộc tính và phương thức. Nó bắt đầu từ **một khái niệm có cùng ý nghĩa giữa các consumer**.

Ví dụ, khi website và POS cùng hỏi “còn có thể bán bao nhiêu đơn vị SKU này ở địa điểm này?”, API có thể công bố một resource `availability`. Tuy nhiên, nếu đối tác B2B muốn “số lượng có thể giao trước ngày hẹn, tính cả hàng đang vận chuyển”, câu hỏi đó có **ngữ nghĩa khác**: cần dự báo nguồn hàng, thời gian giao và ràng buộc cung ứng. Tái sử dụng tên `availableQuantity` cho kết quả mới mà không đổi hợp đồng sẽ khiến client cũ hiểu sai.

Một số dấu hiệu nên tạo **khả năng riêng** thay vì thêm cờ vào endpoint cũ:

| Dấu hiệu | Hệ quả thiết kế |
|---|---|
| Quy tắc nghiệp vụ khác bản chất | Tài nguyên/hoạt động riêng để ngữ nghĩa không nhập nhằng |
| Quyền truy cập hoặc tính nhạy cảm khác rõ rệt | Hợp đồng riêng hoặc ranh giới phân quyền riêng, không dựa vào client ẩn field |
| SLO, dữ liệu nguồn và vòng đời rất khác | Cân nhắc tách thao tác để kiểm soát lỗi và tải |
| Một dạng trả về chỉ phục vụ giao diện cụ thể | Xác minh có nên có BFF/adapter phù hợp thay vì làm phình API lõi |
| Nhu cầu mới giữ nguyên ý nghĩa, chỉ cần trường mô tả thêm | Cân nhắc mở rộng biểu diễn theo quy tắc tương thích |

**Không phải mọi sự khác biệt đều cần thêm endpoint.** Trường lọc theo `locationId` là biến thể cùng một khái niệm nếu các địa điểm tuân theo cùng quy tắc; nhưng “kho dự kiến tuần tới” có thể cần tài nguyên dự báo riêng.

## 6. Khả năng mở rộng bắt đầu từ ranh giới giữa hợp đồng và nội bộ

Khả năng mở rộng không nhất thiết đến từ framework tổng quát. Nhiều khi chỉ cần giữ lớp API công khai độc lập với cách hệ thống xử lý và lưu trữ.

```mermaid
flowchart LR
  subgraph Consumers["Các consumer hiện tại và tương lai"]
    W["Website"]
    P["POS"]
    B["Đối tác B2B"]
  end
  W --> API
  P --> API
  B -. "Nếu cùng ngữ nghĩa" .-> API
  API["Hợp đồng API<br/>availability + schema + lỗi"] --> APP["Use case tra cứu<br/>kiểm tra quyền và quy tắc"]
  APP --> DOMAIN["Quy tắc tính tồn khả dụng"]
  DOMAIN --> ADAPT["Adapter nguồn dữ liệu"]
  ADAPT --> ERP["ERP / WMS hiện tại"]
  ADAPT -. "Có thể bổ sung" .-> NEW["Nguồn tồn kho khác"]
```

Sơ đồ cho thấy hai hướng tiến hóa độc lập:

- **Nội bộ thay đổi:** chuyển ERP, thêm WMS, tối ưu cache hay chuyển cách tính tồn. Nếu ý nghĩa và dữ liệu công bố không đổi, consumer không cần chỉnh sửa.
- **Consumer mới:** có thể dùng hợp đồng hiện có nếu cùng câu hỏi nghiệp vụ, hoặc yêu cầu một resource/tính năng khác nếu khác bản chất.

Một response DTO rõ ràng đóng vai trò bộ lọc dữ liệu công bố. Không nên trả trực tiếp entity ORM hoặc toàn bộ cấu trúc ERP chỉ để “dự phòng cho tương lai”. Việc này làm client phụ thuộc vào những trường tưởng như có sẵn nhưng không có cam kết hỗ trợ.

### Mở rộng theo đường khớp nối cụ thể

| Nhu cầu được xác nhận sau này | Hướng mở rộng nên đánh giá | Vì sao |
|---|---|---|
| Thêm `freshness` hoặc trường mô tả không bắt buộc | Thêm trường response nếu consumer hiện tại chịu được trường lạ và ngữ nghĩa mới được định nghĩa rõ | Không thay ngữ nghĩa cũ |
| Tra cứu 50 SKU một lần | Thêm endpoint batch có giới hạn đầu vào và schema riêng | Tránh N request nhưng vẫn kiểm soát chi phí xử lý |
| Nhiều nguồn kho | Thêm adapter/cấu hình nội bộ, giữ hợp đồng nếu cùng định nghĩa khả dụng | Giấu cấu trúc hệ thống nguồn |
| Dự báo tồn theo ngày giao | Thiết kế một khả năng mới sau khi phân tích nghiệp vụ | Tránh làm lệch ý nghĩa `availableQuantity` hiện có |
| Đồng bộ biến động tồn theo thời gian | Đánh giá webhook/sự kiện hoặc polling tùy tính chất tích hợp | Nhu cầu giao tiếp và độ tin cậy khác tra cứu |
| Một đối tác cần trường tùy biến | Xác minh có hợp đồng miền chung hay metadata được chuẩn hóa | Tránh trường `extensions: any` trở thành đường tắt thiếu kiểm soát |

Đừng tạo trước mọi “điểm mở rộng”. Một extension point chỉ có ích nếu có **quy tắc ai được bổ sung, schema nào hợp lệ, cách nâng phiên bản và chính sách bảo mật**.

## 7. Bảo vệ khả năng tương thích khi mở rộng

Hợp đồng không chỉ là hình dạng JSON. Nó gồm URI, HTTP method, schema, ý nghĩa trường, quyền, mã lỗi và hành vi mà client dựa vào. Có thể thay đổi code nội bộ mà không ảnh hưởng consumer; ngược lại, giữ nguyên endpoint nhưng âm thầm đổi cách tính số lượng có thể làm hỏng tích hợp.

| Loại thay đổi | Nguy cơ với client hiện tại | Cách cân nhắc |
|---|---|---|
| Thêm trường tùy chọn vào response | Thường thấp nếu client bỏ qua trường lạ; không bảo đảm với parser nghiêm ngặt | Kiểm tra hợp đồng và consumer trước khi phát hành |
| Thêm trường tùy chọn vào request | Server mới có thể chấp nhận, nhưng server cũ có thể từ chối request mới | Triển khai khả năng phía server trước khi client sử dụng |
| Thêm một giá trị enum trong response | Có thể làm hỏng client dùng nhánh xử lý đầy đủ các giá trị | Định nghĩa hành vi fallback hoặc quản lý như thay đổi không tương thích |
| Đổi tên hoặc xóa trường bắt buộc | Cao | Dùng giai đoạn chuyển tiếp hoặc phiên bản mới |
| Đổi `availableQuantity` từ đơn vị chiếc sang thùng | Rất cao dù JSON vẫn hợp lệ | Không thay âm thầm đơn vị/ngữ nghĩa; thiết kế hợp đồng mới |
| Thay ý nghĩa `404` và `503` | Có thể khiến client hiển thị hoặc retry sai | Giữ quy tắc lỗi ổn định và kiểm thử |
| Chuyển GET thành POST yêu cầu body | Ảnh hưởng URL, cache, SDK và cách gọi | Cân nhắc endpoint mới thay vì thay đổi phá vỡ |

**Thêm trường không luôn tương thích.** Khi consumer dùng schema đóng, chữ ký số theo byte hoặc parse toàn bộ response theo model cố định, thay đổi tưởng như cộng thêm có thể gây lỗi. Tương thích phải được kiểm tra bằng cách các bên **thực sự sử dụng** hợp đồng, không suy từ định dạng.

### Ví dụ tiến hóa có kiểm soát

Ban đầu:

```json
{
  "sku": "SKU-51",
  "locationId": "HN-01",
  "availableQuantity": 12,
  "unit": "piece",
  "asOf": "2026-11-20T09:15:00Z"
}
```

Nếu sau này yêu cầu người dùng biết dữ liệu có thể bị trễ, nhóm thiết kế cân nhắc thêm trường `freshness` hoặc một cơ chế mô tả chất lượng dữ liệu. Trước khi thêm, phải xác định rõ **ngưỡng, nguồn tính toán và hành vi client khi dữ liệu cũ**. Chỉ thêm một boolean `isFresh` mà không định nghĩa “fresh” nghĩa là gì vẫn để lại một hợp đồng mơ hồ.

Khi cần thay đổi lớn, có thể duy trì `/v1` và đưa hợp đồng mới dưới `/v2` với kế hoạch di chuyển. Phiên bản trong URL là một lựa chọn; header/media type versioning cũng tồn tại. Điều quyết định là **quy trình thông báo, hỗ trợ song song, kiểm thử và thời điểm kết thúc hỗ trợ**, không phải cách đánh số.

## 8. Giữ mở rộng trong giới hạn bảo mật, hiệu năng và độ tin cậy

API tổng quát hơn thường cho caller nhiều lựa chọn hơn. Mỗi lựa chọn tạo thêm một điều kiện phải bảo đảm.

### Bảo mật và phạm vi dữ liệu

Nếu thêm tham số `locationId`, server phải **kiểm tra quyền trên địa điểm được yêu cầu**, không chỉ xác thực token. Khi mở rộng khả năng lọc, phân trang hoặc chọn trường, không để client suy luận dữ liệu của địa điểm khác thông qua tổng số bản ghi, thời gian phản hồi hoặc các trường bị trả nhầm.

Không công bố biểu thức truy vấn trực tiếp tới database nếu mục tiêu chỉ là API nghiệp vụ. Nếu có yêu cầu truy vấn tổng quát thật sự, cần ràng buộc trường, toán tử, số bản ghi, thời gian thực thi, quyền và kiểm soát chi phí từng truy vấn.

### Hiệu năng và giới hạn vận hành

- **Một SKU:** endpoint đơn giản, dễ cache hoặc giới hạn tải tùy yêu cầu; nhưng gọi hàng trăm SKU liên tiếp có thể tạo chi phí mạng lớn.
- **Batch:** giảm số round-trip nhưng cần quy định số phần tử tối đa, thứ tự kết quả, lỗi từng phần, timeouts và giới hạn kích thước request/response.
- **Filter/sort:** tăng sức biểu đạt nhưng có thể mở rộng phạm vi quét hoặc tạo truy vấn chậm; nên chỉ mở những điều kiện được sử dụng và đánh chỉ mục phù hợp.
- **Dữ liệu tồn kho:** thời gian thay đổi nhanh; chính sách cache cần gắn với hành vi nghiệp vụ. Đối với bước chốt bán, việc ra quyết định cuối có thể cần kiểm tra/giữ hàng bằng thao tác nghiệp vụ khác, không dựa vào phản hồi GET cũ.

Đừng giả định một endpoint nhiều chế độ sẽ nhanh hơn nhiều endpoint độc lập. Đo trên tải thực tế bằng p50/p95 latency, số lần truy cập nguồn, kích thước payload, tỷ lệ lỗi và chi phí vận hành.

### Độ tin cậy và hành vi lỗi

Kết quả `availableQuantity: 0` nghĩa là **không còn số lượng có thể bán** trong phạm vi đã hỏi. Nó không có nghĩa “ERP đã timeout” hoặc “không xác định được SKU”. Nếu nguồn tạm thời không khả dụng, API có thể trả `503 Service Unavailable` theo chính sách lỗi đã công bố, thay vì chuyển lỗi thành 0.

| Tình huống | Phản hồi minh họa | Hành vi consumer |
|---|---|---|
| SKU hợp lệ, hết hàng | `200 OK` với `availableQuantity: 0` | Hiển thị hết hàng |
| SKU không tồn tại hoặc không nhìn thấy theo chính sách | `404 Not Found` | Không giả định có thể đặt |
| Tham số sai kiểu/định dạng | `400 Bad Request` | Sửa request, không retry nguyên trạng |
| Consumer không có quyền xem địa điểm | `403 Forbidden` | Không thử lặp vô hạn |
| Nguồn tồn kho tạm lỗi | `503 Service Unavailable` | Retry có giới hạn/backoff nếu hợp đồng cho phép |

Nếu cần trả **dữ liệu cũ khi mất kết nối**, phải thống nhất trước thời gian cũ tối đa, cách biểu diễn trạng thái stale và quyết định nào được dùng dữ liệu đó. Một thay đổi “tăng độ tin cậy” ở server có thể làm client bán vượt tồn nếu không công bố chính sách độ mới.

Đối với thao tác ghi như đặt giữ hàng, còn cần quyết định về **idempotency key, timeout, retry, xung đột và khả năng trả kết quả trễ**. Không nên đẩy các quy tắc này vào cùng endpoint đọc chỉ để đạt vẻ “tổng quát”.

## 9. Khung đánh giá trước khi thêm một tính năng tổng quát

Khi có đề xuất “nên làm API tổng quát hơn để sau này dùng được”, thay vì đồng ý hoặc bác bỏ ngay, đánh giá qua năm câu hỏi:

1. **Nhu cầu nào đã được xác nhận?** Consumer nào, thao tác nào, tần suất nào và điều kiện chấp nhận nào?
2. **Điểm chung là ngữ nghĩa hay chỉ là hình dạng dữ liệu?** Hai request trông giống nhau nhưng quy tắc nghiệp vụ có khác không?
3. **Chi phí của tính tổng quát mới là gì?** Thêm quyền, nhánh lỗi, tham số, hợp đồng schema, điều kiện cache, năng lực giám sát hay gánh nặng vận hành?
4. **Cần thay đổi gì nếu trì hoãn?** Có thể thêm endpoint/field/adapter sau này mà không phá vỡ client không?
5. **Bằng chứng nào kích hoạt mở rộng?** Số consumer thực tế, nhu cầu batch, giới hạn hiệu năng, ràng buộc pháp lý hoặc đối tác đã ký hợp đồng?

Một bảng chấm điểm đơn giản giúp trao đổi trong nhóm:

| Tiêu chí | Giữ endpoint theo nhu cầu hiện tại | Mở rộng query tổng quát ngay |
|---|---|---|
| Bao phủ use case đã xác nhận | Đạt | Đạt |
| Thời gian đưa vào sử dụng | Thấp hơn | Cao hơn nếu phải xây DSL/engine |
| Chi phí phân quyền, giới hạn truy vấn | Dễ kiểm soát | Tăng đáng kể |
| Khả năng bổ sung batch khi cần | Có thể thêm endpoint riêng | Đã hỗ trợ nếu engine được xây đúng |
| Rủi ro lệ thuộc schema nội bộ | Thấp nếu DTO rõ ràng | Cao nếu query phơi mô hình lưu trữ |
| Bằng chứng cho nhu cầu tương lai | Chưa có | Chưa có |

Bảng này là ví dụ định tính; không nên gán điểm số giả tạo để tạo cảm giác khách quan. Khi cần quyết định đầu tư lớn, bổ sung chi phí phát triển, vận hành, tải thử nghiệm và dữ liệu sử dụng từ các consumer.

### Quy tắc thực hành

- **Tổng quát hóa điểm chung chắc chắn:** tên tài nguyên, giá trị và hành vi có ý nghĩa giống nhau.
- **Giữ cụ thể nơi nghiệp vụ khác nhau:** vòng đời, quyền, dữ liệu và điều kiện lỗi cần được nói rõ.
- **Đặt giới hạn cho mọi khả năng mở rộng:** kích thước, số trường, số phần tử, rate limit và phạm vi quyền.
- **Ưu tiên mở rộng cộng thêm khi tương thích thực tế:** nhưng kiểm tra consumer, không mặc định là an toàn.
- **Tách tính linh hoạt nội bộ khỏi hợp đồng công khai:** mã bên trong có thể plug-in nhiều nguồn, còn client vẫn thấy một hợp đồng nhất quán.

## 10. Ví dụ tài liệu quyết định thiết kế ngắn

Một **API Decision Record** có thể dài một trang nhưng đủ để tránh hiểu lầm. Dưới đây là mẫu áp dụng cho ví dụ tồn kho.

> **Quyết định:** Phiên bản đầu tiên công bố `GET /v1/products/{sku}/availability` với tham số `locationId` bắt buộc.
>
> **Vấn đề:** Website và POS đều cần số lượng có thể bán của một SKU tại một địa điểm; không consumer nào hiện yêu cầu truy vấn nhiều SKU hoặc báo cáo tồn lịch sử.
>
> **Phạm vi:** Chỉ đọc khả dụng tồn kho; trả `sku`, `locationId`, `availableQuantity`, `unit`, `asOf`. Không cho sửa tồn, giữ hàng, join tùy ý hoặc tìm kiếm toàn bộ lịch sử.
>
> **Ngữ nghĩa:** Số lượng không âm theo đơn vị chiếc; `asOf` là thời điểm dữ liệu làm căn cứ tính; nguồn tạm không khả dụng được báo thành lỗi riêng, không biểu diễn bằng 0.
>
> **Rủi ro:** Gọi lặp nhiều SKU có thể tăng tải; dữ liệu có độ trễ giữa nguồn và API; quyền xem theo địa điểm phải được thực thi.
>
> **Phương án chưa chọn:** Endpoint theo từng ứng dụng và cổng truy vấn tổng quát. Chưa có dữ liệu chứng minh chi phí của chúng phù hợp.
>
> **Điều kiện xem lại:** Có consumer thực sự cần truy vấn hàng loạt, xuất hiện ngữ nghĩa dự báo khác tra cứu hiện tại, hoặc đo tải/độ trễ cho thấy giao diện một SKU không đáp ứng.
>
> **Kiểm thử chấp nhận:** Hai consumer đọc được cùng schema; phân biệt 0 với 503; chặn địa điểm không được cấp quyền; kiểm tra đơn vị, thời điểm và khả năng xử lý trường response bổ sung.

Các giá trị thời gian đáp ứng, giới hạn tần suất hay độ mới cụ thể chỉ nên điền sau khi nhóm đã thống nhất với consumer và kiểm chứng hệ thống nguồn. Hồ sơ quyết định giúp việc “chưa làm” trở thành một **giới hạn có lý do và điều kiện xem lại**.

## 11. Quy trình thực tế để thiết kế theo từng bước

```mermaid
flowchart TD
  R["Thu thập consumer, use case<br/>và điều kiện thành công"] --> S["Phân loại: đã xác nhận,<br/>giả định, nhu cầu tương lai"]
  S --> M["Tìm ngữ nghĩa nghiệp vụ chung<br/>và ranh giới quyền dữ liệu"]
  M --> C["Thiết kế hợp đồng nhỏ nhất<br/>đủ cho use case hiện tại"]
  C --> V["Review schema, lỗi, bảo mật,<br/>hiệu năng và tương thích"]
  V --> T["Thử nghiệm với consumer thật"]
  T --> D{"Đã đáp ứng<br/>điều kiện chấp nhận?"}
  D -->|Chưa| C
  D -->|Rồi| P["Công bố, quan sát<br/>và ghi nhận giả định"]
  P --> N{"Có nhu cầu mới<br/>được xác nhận?"}
  N -->|Có| M
```

**Bước 1 — Viết kịch bản trước endpoint.** Mỗi kịch bản nói rõ ai gọi, nhằm quyết định gì, yêu cầu dữ liệu nào, khi thiếu dữ liệu thì làm gì. Hạn chế mô tả kiểu “cần API linh hoạt”.

**Bước 2 — Tìm điểm chung thực sự.** Dùng ngôn ngữ miền nghiệp vụ để xác định tài nguyên. Nếu hai consumer chỉ dùng từ giống nhau nhưng có quy tắc khác, cần hỏi thêm.

**Bước 3 — Xác định phần ngoài phạm vi.** Liệt kê các khả năng chưa triển khai để các bên không tự hiểu rằng API cung cấp mọi chức năng của hệ thống nguồn.

**Bước 4 — Thiết kế và thử hợp đồng.** Mẫu request/response, schema, trạng thái HTTP, lỗi, quyền và quy tắc tương thích cần được kiểm tra bằng dữ liệu thật hoặc dữ liệu mô phỏng sát thực tế.

**Bước 5 — Theo dõi sau phát hành.** Ghi nhận nhu cầu mới, lỗi tích hợp, latency, tần suất gọi, tỷ lệ cache hit nếu có, và yêu cầu mở rộng. Một điểm mở rộng mới nên giải quyết vấn đề quan sát được.

## 12. Bài tập phân biệt tổng quát hóa hữu ích và mở rộng quá mức

Dùng API tồn kho của ví dụ. Hãy quyết định liệu nên **giữ hợp đồng**, **mở rộng tương thích**, **thêm khả năng riêng**, hay **chưa thực hiện**. Nêu lý do về ngữ nghĩa, chi phí và tương thích.

**Tình huống 1.** Một cửa hàng mới muốn tra cứu SKU và `locationId` theo cùng quy tắc, đã được cấp quyền cho địa điểm của mình.

**Tình huống 2.** Website cần tra cứu 80 SKU khi mở trang danh mục; số lần gọi và độ trễ thực tế được đo cho thấy endpoint đơn lẻ gây quá nhiều round-trip.

**Tình huống 3.** Đối tác muốn xem lịch sử tồn theo tháng và dự báo khả dụng ở ngày giao hàng trong tương lai.

**Tình huống 4.** Nhóm phát triển đề xuất thêm `filterLanguage` nhận biểu thức bất kỳ để “khỏi phải viết API mới về sau”, chưa có consumer nào yêu cầu.

**Tình huống 5.** API sẽ thêm `sourceName` vào response để hỗ trợ quan sát, nhưng một client hiện dùng schema đóng và từ chối trường lạ.

**Tình huống 6.** Hệ thống ERP trả timeout; một đề xuất muốn trả `200 OK` với `availableQuantity: 0` vì “client sẽ không bị lỗi”.

### Đáp án gợi ý

1. **Giữ hợp đồng:** cùng nghiệp vụ và hình dạng request. Mở cấu hình/quyền cho địa điểm mới theo chính sách; không cần endpoint theo cửa hàng.
2. **Thêm khả năng batch riêng khi đã có số đo:** ví dụ một endpoint truy vấn batch với giới hạn SKU, định nghĩa phần tử lỗi và thời gian phản hồi. Tiếp tục hỗ trợ endpoint một SKU để consumer cũ không phải đổi ngay.
3. **Thêm khả năng riêng sau phân tích:** dự báo theo thời gian có ngữ nghĩa và chất lượng dữ liệu khác tồn khả dụng hiện tại; không nên đổi ý nghĩa `availableQuantity`.
4. **Chưa triển khai:** thiếu bằng chứng sử dụng; cơ chế biểu thức tùy ý tăng gánh nặng phân quyền, parsing và kiểm soát tài nguyên.
5. **Kiểm tra và chuẩn bị tương thích:** trường response mới tưởng như không phá vỡ nhưng client đóng schema có thể lỗi. Cần cập nhật/đàm phán consumer hoặc phương án versioning phù hợp.
6. **Không đồng nhất lỗi với 0:** hết hàng là kết quả nghiệp vụ hợp lệ; mất nguồn là trạng thái không xác định. Trả lỗi phù hợp, hoặc chỉ dùng dữ liệu stale nếu có hợp đồng minh bạch và được consumer chấp nhận.

## 13. Checklist trước khi chốt phạm vi API

- [ ] Các consumer và tình huống nghiệp vụ **đã xác nhận** được ghi lại.
- [ ] Tài nguyên, hoạt động và dữ liệu công bố có **ngữ nghĩa chung rõ ràng**.
- [ ] Những khả năng chưa hỗ trợ được nói rõ, cùng lý do và điều kiện xem lại.
- [ ] Không phụ thuộc trực tiếp vào tên bảng, class, workflow hoặc schema lưu trữ nội bộ.
- [ ] Không có cờ chế độ hoặc ngôn ngữ truy vấn tổng quát nếu chưa có nhu cầu xác thực.
- [ ] Request/response schema, đơn vị, timestamp, trường tùy chọn và lỗi đã được định nghĩa.
- [ ] Quyền truy cập, giới hạn tải, độ mới dữ liệu và hành vi khi nguồn lỗi đã được cân nhắc.
- [ ] Kế hoạch mở rộng không âm thầm đổi ý nghĩa trường hoặc phá vỡ consumer cũ.
- [ ] Có tiêu chí kiểm thử chấp nhận với consumer và tín hiệu quan sát để đánh giá lần sau.

Cân bằng ba mục tiêu này là quá trình **ra quyết định theo nhu cầu tích hợp đã biết, giữ các ranh giới nghiệp vụ rõ ràng và để lại con đường phát triển có kiểm soát**. Một API tốt không cần dự đoán mọi chức năng tương lai; nó cần giải quyết đúng vấn đề hiện tại bằng hợp đồng đủ ổn định, đủ minh bạch và có thể tiến hóa khi xuất hiện bằng chứng mới.
