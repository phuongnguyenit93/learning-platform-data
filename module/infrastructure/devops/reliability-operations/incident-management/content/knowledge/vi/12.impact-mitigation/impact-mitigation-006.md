# Áp dụng giảm chức năng có kiểm soát để giữ luồng nghiệp vụ chính

Khi một dịch vụ bắt đầu quá tải hoặc phụ thuộc bên ngoài hoạt động không ổn định, cố giữ mọi tính năng như bình thường có thể khiến cả hệ thống ngừng phục vụ. **Giảm chức năng có kiểm soát** (*graceful degradation*) là chủ động thu hẹp, làm chậm hoặc tạm dừng những khả năng ít thiết yếu để **bảo vệ luồng nghiệp vụ cốt lõi** trong một khoảng thời gian xác định. Ví dụ, một trang thương mại điện tử có thể ngừng gợi ý sản phẩm và tính toán điểm thưởng tức thời để khách hàng vẫn xem được giá, kiểm tra hàng tồn và hoàn tất đơn hợp lệ.

Trong chương **Giảm thiểu tác động** của module `DEVOPS_INCIDENT_MANAGEMENT`, giảm chức năng là một quyết định ứng cứu được điều phối bởi *Incident Command*: phát hiện và phân cấp sự cố, giới hạn ảnh hưởng, kiểm tra phục hồi, truyền thông về chức năng suy giảm, rồi điều tra nguyên nhân và cải tiến runbook qua postmortem không đổ lỗi và diễn tập. **Giảm chức năng thành công không đồng nghĩa lỗi đã được sửa tận gốc**, và cũng không có nghĩa mọi yêu cầu phải nhận HTTP 200.

**Sau bài học, người học có thể:**

1. Xác định luồng nghiệp vụ chính và phân biệt phần bắt buộc với phần có thể cắt giảm.
2. Thiết kế các mức vận hành suy giảm, hành vi thay thế và tiêu chí kích hoạt/thoát rõ ràng.
3. Lựa chọn biện pháp như bỏ qua chức năng tùy chọn, phục vụ kết quả thay thế an toàn, giới hạn tải hoặc xếp hàng công việc không gấp.
4. Bảo vệ tính đúng đắn giao dịch, xác thực, dữ liệu và quyền lợi người dùng khi hệ thống hoạt động không đầy đủ.
5. Đo tác động thực tế, điều phối trong Incident Command, truyền thông rõ ràng và khôi phục chức năng theo từng giai đoạn.

## 1. Giảm chức năng có kiểm soát là gì?

**Graceful degradation** là khả năng hệ thống tiếp tục cung cấp một **tập chức năng nhỏ hơn nhưng được xác định trước và có thể tin cậy** khi không thể duy trì đầy đủ trải nghiệm bình thường. Khác với việc để timeout ngẫu nhiên, phương án này cho người dùng một kết quả đã được thiết kế: chẳng hạn hiển thị trang sản phẩm mà không có gợi ý, hoặc thông báo một báo cáo sẽ được xử lý sau khi tài nguyên phục hồi.

Một chế độ suy giảm được coi là **có kiểm soát** khi đáp ứng các đặc điểm:

- **Có mục tiêu nghiệp vụ:** nói rõ luồng nào phải tiếp tục hoạt động và luồng nào tạm giảm.
- **Có ranh giới:** xác định người dùng, tenant, vùng, API hoặc nhóm công việc bị tác động.
- **Có hành vi đúng đắn:** lỗi phụ thuộc không biến thành thông báo thành công giả, mất yêu cầu hay bỏ qua kiểm soát an toàn.
- **Có điều kiện kích hoạt và dừng:** ai quyết định, dựa trên tín hiệu nào, trong thời gian bao lâu.
- **Có khả năng quan sát:** đo được mức sử dụng chế độ suy giảm, chất lượng luồng chính và phần nợ xử lý tồn.
- **Có truyền thông và đường khôi phục:** người dùng/đội hỗ trợ biết chức năng còn thiếu, đội trực biết điều kiện bật lại.

### So sánh các trạng thái

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **Bình thường** | Tất cả chức năng vận hành theo cam kết | Xem sản phẩm, mua hàng, gợi ý, điểm thưởng, báo cáo đều hoạt động |
| **Suy giảm có chủ đích** | Chức năng thứ yếu bị giới hạn, chức năng chính vẫn đúng và đủ an toàn | Tắt gợi ý; chậm cập nhật báo cáo; vẫn thanh toán hợp lệ |
| **Tạm dừng có kiểm soát** | Một luồng thiết yếu không thể thực hiện an toàn nên từ chối có giải thích | Tạm dừng tạo giao dịch mới khi không xác minh được trạng thái thu tiền |
| **Gián đoạn không kiểm soát** | Lỗi lan truyền, yêu cầu timeout hoặc trả dữ liệu sai, không có cam kết rõ | Mọi request treo vì service gợi ý chiếm hết thread pool |
| **Khôi phục** | Luồng đã suy giảm trở lại ngưỡng chấp nhận được, hậu quả còn tồn được xử lý/kiểm soát | Mở lại chức năng theo canary, hàng đợi xử lý xong và dữ liệu đối soát đúng |

Một hệ thống có thể **suy giảm chủ đích** mà vẫn bị đánh dấu không đạt SLO đầy đủ. Báo cáo sự cố phải phản ánh điều này: kết quả “đơn hàng thành công” không xóa đi thực tế tính năng xem lịch sử điểm thưởng đang không khả dụng.

## 2. Xác định luồng nghiệp vụ cần được bảo vệ

Trước sự cố, các nhóm sản phẩm, kỹ thuật và vận hành nên thống nhất **hành trình người dùng quan trọng** và những phụ thuộc nào là bắt buộc. Trong sự cố, IC dùng thông tin đó để ưu tiên giảm tác động; không tự quyết định rằng tính năng có vẻ “phụ” đối với đội kỹ thuật cũng là thứ yếu với khách hàng.

### Phân loại theo hậu quả của việc mất chức năng

| Nhóm | Câu hỏi nhận diện | Ví dụ ở hệ thống bán hàng | Hướng ứng xử trong sự cố |
|---|---|---|---|
| **Bắt buộc về an toàn và tính đúng đắn** | Nếu bỏ qua, dữ liệu/quyền/giao dịch có sai hoặc gây hại không? | Xác thực, quyền truy cập, tính tổng tiền, tồn kho, chống thanh toán trùng | Giữ đầy đủ bảo đảm; nếu không thể thực hiện an toàn, từ chối hoặc tạm dừng luồng liên quan |
| **Luồng nghiệp vụ cốt lõi** | Người dùng có đạt mục tiêu chính khi mất luồng này không? | Xem thông tin giá chính xác, thêm giỏ, đặt hàng, biết kết quả thanh toán | Ưu tiên năng lực xử lý, giới hạn tải phía ngoài và các phần không thiết yếu |
| **Nâng cao trải nghiệm** | Bỏ trong ngắn hạn có giữ được kết quả nghiệp vụ chính không? | Gợi ý sản phẩm, hiệu ứng UI, cá nhân hóa, ảnh phụ | Tắt có kiểm soát hoặc dùng kết quả thay thế đã kiểm chứng |
| **Bất đồng bộ/không khẩn cấp** | Có thể trì hoãn mà không mất cam kết nghiệp vụ hoặc dữ liệu? | Tổng hợp báo cáo nội bộ, phân tích hành vi, email quảng bá | Giảm tốc độ, tạm dừng hoặc đưa vào hàng đợi bền vững có giới hạn |

**Phân loại tùy bối cảnh.** Công cụ báo cáo có thể là thứ yếu ở cửa hàng trực tuyến nhưng là chức năng cốt lõi của một sản phẩm phân tích dữ liệu. Tính năng kiểm tra gian lận tưởng như một service phụ vẫn có thể là **điều kiện an toàn bắt buộc** cho thanh toán. Hãy thẩm định với người hiểu nghiệp vụ, tuân thủ và cam kết dịch vụ.

### Bản đồ phụ thuộc: cắt đúng phần nào?

Giả sử một luồng mua hàng gọi đồng bộ nhiều dịch vụ:

```mermaid
flowchart TD
    U["Khách hàng mở checkout"] --> A["Checkout API"]
    A --> P["Giá và khuyến mãi bắt buộc"]
    A --> I["Kiểm tra tồn kho"]
    A --> PAY["Xác nhận thanh toán"]
    A -. "Tùy chọn" .-> R["Gợi ý mua kèm"]
    A -. "Không gấp" .-> E["Analytics / sự kiện marketing"]
    P --> DB[("Dữ liệu giá")]
    I --> DB2[("Dữ liệu tồn kho")]
    PAY --> PG["Payment Gateway"]
```

Trong ví dụ, có thể bỏ lời gọi gợi ý và giảm mức ưu tiên analytics nếu nhánh không ảnh hưởng dữ liệu đơn hàng. Không thể đơn giản bỏ kiểm tra tồn kho hoặc trả “đã thanh toán” khi gateway chưa cho biết kết quả. **Luồng chính phải giữ nguyên ý nghĩa nghiệp vụ**, ngay cả khi giao diện và các chức năng xung quanh bị rút gọn.

## 3. Thiết kế các chế độ suy giảm từ trước

Nếu chỉ nghĩ tới suy giảm sau khi hệ thống đã hỏng, đội ứng trực dễ phải sửa code trực tiếp trong lúc gấp. Một thiết kế tốt có vài **chế độ vận hành đã thử nghiệm**, mỗi chế độ chỉ rõ chức năng bật/tắt, mức ưu tiên, tác dụng phụ và cách quay về.

| Chế độ minh họa | Khi cân nhắc | Luồng vẫn cung cấp | Chức năng giảm/tắt | Điều cần đo |
|---|---|---|---|---|
| **Normal** | Hệ thống khỏe | Toàn bộ hành trình | Không có | SLI/SLO và sức chứa bình thường |
| **Degraded-L1** | Phụ thuộc tùy chọn chậm hoặc tài nguyên bắt đầu căng | Tìm, xem giá, giỏ hàng, thanh toán an toàn | Gợi ý, hiệu ứng, thống kê thời gian thực | Thành công luồng chính, p95, lỗi phụ thuộc |
| **Degraded-L2** | Quá tải có nguy cơ lan rộng | Ưu tiên xem giỏ, xác nhận đơn hợp lệ | Báo cáo nền, tác vụ không gấp; giới hạn một số yêu cầu | Tải DB, backlog/tuổi hàng đợi, từ chối có chủ đích |
| **Protect-Integrity** | Không chứng minh được tính đúng đắn của ghi/giao dịch | Các luồng đọc đã xác minh hoặc thông báo trạng thái | Tạm chặn đường ghi có nguy cơ sai, tạm dừng thanh toán mới nếu cần | Giao dịch trạng thái chưa rõ, đối soát, khả năng mở lại an toàn |
| **Restore** | Nguyên nhân đã khống chế, năng lực còn dự phòng | Chức năng chính ổn định | Mở lại dần chức năng phụ | Lỗi tái phát, tải đột biến, backlog giải phóng |

Những nhãn trên chỉ là **mẫu thiết kế**, không phải chuẩn ngành. Không tự động nhảy từ L1 sang L2 theo một con số CPU cố định trong mọi hệ thống. Quyết định nên dựa vào **tác động người dùng, tài nguyên bão hòa, tín hiệu lỗi, tốc độ xấu đi và nguy cơ dữ liệu**, cùng tiêu chí đã được xác nhận qua thử nghiệm.

### Quy tắc quan trọng khi chuyển chế độ

1. Mỗi chế độ cần có **một nguồn trạng thái rõ ràng**, được audit, tránh nhiều người thay đổi các flag xung đột.
2. Xác định **ưu tiên và phụ thuộc giữa các cờ**; ví dụ tắt gợi ý tại backend thì cờ UI không được tiếp tục cố tải gợi ý.
3. Có **đường mặc định an toàn** khi không truy cập được cấu hình; không thể mặc định “bỏ qua kiểm tra” cho bảo mật hoặc giao dịch.
4. Giảm khả năng dao động (*flapping*): điều kiện bật lại thường cần bằng chứng ổn định mạnh hơn điều kiện kích hoạt suy giảm.
5. Sửa hậu quả của tác vụ đã bắt đầu: chuyển chế độ không tự động hủy được request cũ hoặc hoàn nguyên dữ liệu đã ghi.

## 4. Các cơ chế để giữ luồng chính sống sót

### 4.1. Cắt đường phụ thuộc tùy chọn

Tắt gợi ý, làm giàu metadata, phân tích thời gian thực hoặc các phép tính hình thức bằng feature flag, circuit breaker hay thay đổi route nếu **đường OFF đã được kiểm chứng**. Một thao tác tắt chỉ hữu ích khi ngăn request thật đến phụ thuộc lỗi và giảm giữ tài nguyên.

Ví dụ: trang sản phẩm trả thông tin giá và tồn kho từ nguồn tin cậy, còn ô gợi ý có thể ẩn. Đừng chỉ ẩn component giao diện nếu backend vẫn chờ service gợi ý; và đừng để cờ tắt trên UI vô tình biến thành “không cần xác minh giá” ở backend.

### 4.2. Fallback có ý nghĩa, không tạo kết quả giả

**Fallback** là trả một kết quả thay thế khi phụ thuộc chính không dùng được. Có nhiều mức độ an toàn:

| Nhu cầu | Fallback có thể chấp nhận nếu đã thử nghiệm | Fallback nguy hiểm |
|---|---|---|
| Gợi ý sản phẩm | Danh sách rỗng hoặc danh sách phổ biến được phép công bố | Chặn toàn bộ trang sản phẩm cho tới khi gợi ý hồi phục |
| Ảnh phụ của sản phẩm | Ảnh mặc định/placeholder được ghi rõ | Thay hình của sản phẩm khác khiến khách hàng hiểu nhầm |
| Báo cáo nội bộ | Hiển thị bản snapshot với nhãn **“dữ liệu tại thời điểm…”**, nếu nghiệp vụ cho phép | Trình bày dữ liệu cũ như thông tin thời gian thực |
| Tra cứu đơn hàng | Trả trạng thái “đang cập nhật” nếu chưa có thông tin tin cậy, cùng khả năng kiểm tra lại | Khẳng định đơn đã hoàn tất khi chưa có xác nhận |
| Thanh toán | Hiển thị trạng thái chưa xác định, tra cứu qua idempotency key/đối soát | Mặc định “thành công” hoặc retry không kiểm soát khi gateway timeout |
| Phân quyền | Thực thi chế độ an toàn đã thiết kế và chính sách truy cập | Bỏ qua xác thực/ủy quyền để giảm lỗi |

Dữ liệu cache có thể dùng làm fallback **chỉ khi** còn giá trị theo yêu cầu nghiệp vụ, có nguồn gốc rõ, không vi phạm quyền truy cập và người dùng biết mức độ mới/cũ. Không dùng thông tin giá, tồn kho hoặc giới hạn tín dụng quá hạn để xác nhận giao dịch nếu chưa có thiết kế kiểm chứng riêng.

### 4.3. Bảo vệ tài nguyên bằng ưu tiên và load shedding

Khi không đủ năng lực xử lý toàn bộ nhu cầu, hệ thống có thể:

- Đặt giới hạn concurrency/quota riêng cho các lớp công việc (*bulkhead*), tránh một loại request chiếm toàn bộ pool.
- Giới hạn tốc độ theo tenant, API hoặc lớp ưu tiên, bảo vệ tính công bằng và tránh khách hàng ồn ào (*noisy neighbor*).
- Từ chối sớm yêu cầu vượt năng lực (*load shedding*) thay vì để mọi request chờ và timeout dây chuyền.
- Giảm hoặc tạm dừng tác vụ nền không gấp, dành ngân sách tài nguyên cho luồng giao dịch quan trọng.
- Giới hạn retry, dùng backoff có jitter, deadline end-to-end và circuit breaker để không khuếch đại tải từ phụ thuộc lỗi.

**Từ chối có chủ đích vẫn là một phần của graceful degradation**, nếu phản hồi đúng và có khả năng phục hồi. Với API HTTP, tùy ngữ nghĩa và hợp đồng đã thiết kế, có thể dùng `429 Too Many Requests` cho giới hạn yêu cầu hoặc `503 Service Unavailable` khi tạm không phục vụ, kèm `Retry-After` khi có thời gian thử lại phù hợp. Không hứa một thời điểm thử lại chính xác nếu không thể bảo đảm; tránh retry vô hạn gây bão tải.

### 4.4. Hoãn việc không gấp bằng hàng đợi bền vững

Một số chức năng có thể chuyển từ xử lý đồng bộ sang **nhận việc và thực hiện sau**, nếu nghiệp vụ cho phép và hệ thống đã thiết kế cơ chế này. Đặc biệt cần phân biệt:

- **Đã nhận yêu cầu (accepted):** bản ghi công việc đã được lưu bền vững, có định danh và đường kiểm tra trạng thái.
- **Đang chờ xử lý (pending):** chưa hoàn thành; người dùng không nên nhận thông báo thành công cuối cùng.
- **Hoàn tất (completed):** tác dụng nghiệp vụ đã được thực hiện và kiểm chứng theo hợp đồng.

Nếu API trả `202 Accepted`, nó phải phản ánh chính xác việc yêu cầu đã được nhận để xử lý **chứ không phải kết quả nghiệp vụ đã thành công**. Nếu queue không bền vững hoặc đã chạm giới hạn, không nhận yêu cầu rồi để mất. Phải có **giới hạn độ sâu/tuổi queue, chính sách lưu giữ, idempotency, cơ chế theo dõi/đối soát, cách replay và cách thông báo cho người dùng**.

Các job báo cáo có thể chờ, nhưng thao tác được kỳ vọng xác nhận ngay như khóa tồn kho hay thu tiền không thể tự chuyển sang “sẽ làm sau” mà không thay đổi hợp đồng nghiệp vụ và thiết kế giao dịch.

## 5. Vì sao bỏ tải phụ có thể giúp giữ luồng chính?

Giả sử một cụm xử lý tối đa khoảng **100 đơn vị năng lực xử lý mỗi giây** cho workload đã đo. Trong đợt cao điểm, luồng nghiệp vụ chính cần 72 đơn vị, còn gợi ý và phân tích trực tuyến dùng thêm 38 đơn vị. Tổng nhu cầu 110 vượt năng lực 100:

\[
\text{Tải yêu cầu} = 72 + 38 = 110 > 100.
\]

Nếu thiết kế cho phép bỏ hoàn toàn 38 đơn vị từ các chức năng không thiết yếu, tổng tải còn 72, tạo khoảng dự phòng giả định 28 đơn vị. Đây chỉ là **mô hình minh họa**. Trong thực tế:

- Không phải mọi request có cùng chi phí CPU/IO/DB; bottleneck có thể nằm ở một database hoặc quota downstream.
- Một chức năng bị tắt có thể vẫn phát sinh job, retry hoặc connection tồn dư.
- Tải không giảm tức thời do request đang chạy, backlog và cache chưa ổn định.
- Phần tài nguyên được giải phóng có thể thuộc một pool riêng, **không** giúp ích cho bottleneck của luồng chính.

Vì vậy, hãy đo **tài nguyên thực tại điểm nghẽn** cùng kết quả nghiệp vụ trước/sau. Mục tiêu không phải làm biểu đồ CPU đẹp hơn, mà là giảm lỗi và thời gian chờ của luồng cần bảo vệ.

### Khi không có cách giảm an toàn

Nếu luồng chính đang tạo dữ liệu sai hoặc không kiểm chứng được trạng thái thanh toán, ưu tiên **ngăn phát sinh tác động khó đảo ngược** thay vì cố giữ lưu lượng. Có thể tạm từ chối ghi hoặc đưa hệ thống vào chế độ chỉ đọc đã xác minh, thông báo rõ phạm vi hạn chế và tiếp tục khôi phục an toàn. *Graceful degradation* bao gồm quyền nói **“chưa thể thực hiện an toàn”** một cách minh bạch.

## 6. Thiết kế cơ chế kích hoạt, dừng và bật lại

Không nên để một biểu đồ đơn lẻ quyết định toàn bộ trạng thái sản phẩm. Tập tín hiệu hợp lý thường gồm **tác động thực tế + độ bão hòa hệ thống + xu hướng**, có người chịu trách nhiệm diễn giải.

| Tín hiệu | Gợi ý hành động | Cần kiểm tra thêm |
|---|---|---|
| p95 trang tăng, Recommendation API timeout | Bỏ nhánh gợi ý có thể giúp luồng xem/đặt hàng | Luồng chính còn độc lập hay vẫn có call khác tới phụ thuộc lỗi? |
| DB connection dùng gần giới hạn, backlog tăng | Giảm concurrency, tạm dừng báo cáo nặng | Có làm quá hạn tác vụ hoặc ảnh hưởng kiểm tra tồn kho/đơn hàng? |
| Checkout lỗi, nhưng analytics vẫn tăng tải | Ưu tiên checkout, dừng analytics chưa gấp | Có mất sự kiện nghiệp vụ bắt buộc hay chỉ dừng sự kiện marketing? |
| Tỷ lệ giao dịch ghi trùng bắt đầu xuất hiện | Cô lập đường ghi/retry gây hại, escalations nghiệp vụ | Cần tra cứu trạng thái bên thứ ba và đối soát trước khi mở lại |
| Tải hồi phục và lỗi giảm trong một cửa sổ | Cân nhắc bật lại từng phần | Có còn backlog, cache lạnh hoặc lỗi xuất hiện theo chu kỳ dài? |

### Ngưỡng kích hoạt/thoát và chống dao động

Với mỗi chế độ suy giảm, xác định:

1. **Điều kiện vào:** tập SLI và giới hạn tài nguyên có ý nghĩa, mức nghiêm trọng và thời gian xác nhận.
2. **Thời gian tối thiểu hoặc khoảng quan sát:** tránh bật/tắt liên tục do nhiễu; không cứng nhắc trì hoãn khi dữ liệu đang bị phá hỏng.
3. **Điều kiện ra:** yêu cầu tín hiệu khỏe ổn định, còn headroom, backlog và tính đúng đắn đã kiểm tra.
4. **Ngưỡng dừng/rollback:** nếu giảm chức năng lại làm hỏng luồng chính, cần dừng và chọn phương án khác.
5. **Quyền kiểm soát:** khi nào được tự động chuyển, khi nào cần IC xác nhận hoặc chuyên gia nghiệp vụ phê duyệt theo quy trình.

Một chính sách có thể dùng ngưỡng khác nhau để **bật suy giảm nhanh** và **khôi phục chậm hơn** (*hysteresis*), tránh trạng thái dao động. Không có ngưỡng phần trăm mặc định áp dụng cho mọi dịch vụ: phải lấy từ SLO, tải đại diện và thử nghiệm.

## 7. Mã giả: làm giàu trang sản phẩm có fallback an toàn

Ví dụ sau chỉ minh họa **chức năng gợi ý sản phẩm không thiết yếu**; không phải đoạn mã sản xuất. Các thành phần `flags`, `bulkhead`, `recommender` và `metrics` được giả định đã có.

```python
async def get_product_page(request, catalog, recommender, flags, bulkhead, metrics):
    # Luồng bắt buộc: chỉ trả kết quả khi giá và dữ liệu sản phẩm hợp lệ.
    product = await catalog.get_verified_product(request.product_id)

    # Nhánh suy giảm: gợi ý có thể vắng mặt mà trang vẫn đúng nghiệp vụ.
    recommendations = []
    degraded = not flags.evaluate(
        "recommendations.enabled",
        context={"tenant": request.tenant_id},
        default=False,  # An toàn chỉ vì gợi ý là tính năng không bắt buộc.
    )

    if not degraded:
        acquired = await bulkhead.try_acquire(timeout_ms=5)
        if acquired:
            try:
                recommendations = await recommender.find(
                    product.id,
                    timeout_ms=100,  # Ngưỡng minh họa.
                )
            except RecommendationUnavailable:
                degraded = True
            finally:
                bulkhead.release()
        else:
            degraded = True

    if degraded:
        metrics.increment("product_page_degraded", tags={"reason": "recommendation"})

    return {
        "product": product,
        "recommendations": recommendations,
        "recommendations_available": not degraded,
    }
```

Điểm quan trọng: request chỉ được trả thành công khi **dữ liệu sản phẩm bắt buộc** đã được kiểm chứng; nhánh gợi ý có thể bị bỏ qua. Ứng dụng thật cần xử lý timeout/cancellation, circuit breaker, trạng thái lỗi cụ thể, khả năng giải phóng slot khi có exception và kiểm thử đồng thời. Đặc biệt không áp dụng kiểu `except` rồi trả thành công cho tính giá, phân quyền hoặc giao dịch tài chính.

Đừng dựa vào mã ví dụ để thay thế việc đặt deadline toàn tuyến. Một luồng gọi nhiều phụ thuộc đồng bộ nên phân bổ ngân sách thời gian và giới hạn retry; nếu mỗi phụ thuộc chờ toàn bộ timeout của người dùng, “fallback” có thể đến quá muộn để còn ý nghĩa.

## 8. Quy trình Incident Command khi kích hoạt chế độ suy giảm

```mermaid
flowchart TD
    A["Phát hiện tác động lên người dùng"] --> B["Xác định luồng chính, điểm nghẽn và chức năng có thể giảm"]
    B --> C["Chọn chế độ suy giảm / phạm vi dự kiến"]
    C --> D{"Đường suy giảm có an toàn với dữ liệu và quyền?"}
    D -->|Chưa / Không| E["Tham vấn chuyên gia; từ chối có chủ đích hoặc đổi phương án"]
    E --> C
    D -->|Có| F["IC chốt owner, tiêu chí dừng, thông báo"]
    F --> G["Kích hoạt có audit; giới hạn phạm vi khi phù hợp"]
    G --> H["Đo hiệu lực, luồng chính, tải hạ nguồn, dữ liệu và backlog"]
    H --> I{"Luồng chính đã phục hồi an toàn?"}
    I -->|Chưa| J["Dừng/hoàn tác khi an toàn hoặc giảm sâu hơn"]
    J --> C
    I -->|Rồi| K["Theo dõi ổn định; ghi nhận dịch vụ đang suy giảm"]
    K --> L["Sửa nguyên nhân, mở lại từng bước, đóng backlog"]
```

### Bước 1 — Đo tác động và xác định ưu tiên

IC xác minh người dùng nào chịu ảnh hưởng, các hành trình bị hỏng, mức nghiêm trọng theo thang tổ chức và xu hướng xấu đi. *Technical lead* dựng đường phụ thuộc, chỉ ra tài nguyên bị bão hòa và cách một chức năng thứ yếu có thể lan truyền lỗi. Nếu chưa chắc nguyên nhân, ghi rõ **giả thuyết** thay vì kết luận.

**Mục tiêu ứng cứu phải có thể đo được**, ví dụ: “Giữ tỉ lệ xác nhận đặt hàng hợp lệ trong giới hạn chấp nhận của dịch vụ, ngăn giao dịch trùng, dù tính năng gợi ý tạm tắt.” Tránh mục tiêu chung chung như “giảm CPU”.

### Bước 2 — Chọn chế độ và kiểm tra tính an toàn

Với từng biện pháp, hỏi:

- Tác động bị cắt cụ thể là gì? Chức năng phụ đã thực sự tách khỏi điểm nghẽn chưa?
- Nhóm khách hàng và chức năng nào sẽ bị suy giảm? Có cần cập nhật giao diện, API contract hoặc hỗ trợ không?
- Dữ liệu, quyền truy cập, tính tiền, kiểm tra gian lận và sự kiện bắt buộc vẫn đúng chứ?
- Nếu chuyển công việc vào queue, có lưu bền vững, giới hạn tuổi, định danh theo dõi và cách replay không?
- Có đường hoàn tác an toàn và rủi ro của chính việc bật lại không?
- Bằng chứng nào sẽ chứng minh chức năng chính phục hồi?

**Suy giảm được lập kế hoạch** thường đáng tin cậy hơn vá một nhánh code mới trong sự cố. Nếu đường OFF chưa được thử hoặc phụ thuộc lẫn nhau không rõ, xem đây là thay đổi có rủi ro, cần bổ sung kiểm tra hoặc dùng một biện pháp cô lập đã kiểm chứng.

### Bước 3 — Phân vai, ghi nhận và thực hiện

**Incident Commander** điều phối quyết định, thứ tự ưu tiên, mốc đánh giá và truyền thông. **Technical lead/on-call** chịu trách nhiệm kiểm tra chế độ, triển khai thay đổi, theo dõi số liệu và cách quay lui. **Communications lead** công bố tác động lên người dùng và thời điểm cập nhật tiếp. Mời đại diện nghiệp vụ/dữ liệu/bảo mật khi một hành động có thể thay đổi kết quả giao dịch hoặc ràng buộc pháp lý.

Ghi **chế độ cũ, chế độ mới, các flag/rule liên quan, phạm vi, người thao tác, lý do, thời điểm, kết quả kỳ vọng và điều kiện dừng**. Tránh nhiều người cùng bật/tắt các rule khác nhau khiến không thể biết tác động từ đâu.

### Bước 4 — Xác nhận cả trạng thái kỹ thuật và trải nghiệm người dùng

Đo tại ba lớp:

1. **Cấu hình đã đổi:** chế độ/flag/quota có giá trị mới.
2. **Hành vi đã đổi:** yêu cầu thực tế không còn đi nhánh phụ, concurrency và retry giảm, công việc không gấp được hoãn theo thiết kế.
3. **Người dùng được bảo vệ:** tỉ lệ hoàn tất hành trình chính, độ trễ, lỗi, tính đúng đắn dữ liệu và lượng yêu cầu bị từ chối có chủ đích đều được nhìn thấy.

Nếu chỉ báo cấu hình “Degraded-L1 ON”, chưa thể tuyên bố giảm thiểu thành công. Nếu 5xx giảm vì hệ thống âm thầm bỏ qua xác nhận thanh toán hoặc xóa request khỏi queue, đó **không** phải phục hồi.

### Bước 5 — Theo dõi, bàn giao, khôi phục và sửa lâu dài

Duy trì quan sát trong cửa sổ phù hợp với cơ chế lỗi, đặc biệt khi hệ thống có cache, backlog hoặc lỗi tích lũy theo giờ. Truyền thông phần chức năng vẫn bị tắt. Sau khi nguyên nhân được khắc phục, có đủ headroom và hậu quả tồn dư đã được xử lý, **mở lại theo mức kiểm soát** thay vì bật đồng loạt. Gỡ các biện pháp tạm thời khi an toàn và theo dõi kết quả sau mở lại.

## 9. Ví dụ xuyên suốt: đợt cao điểm bán hàng

**Bối cảnh giả định:** Một website bán hàng nhận nhiều lượt truy cập trong đợt khuyến mãi. Recommendation API và pipeline cập nhật điểm thưởng bắt đầu chậm. Product API gọi Recommendation đồng bộ; worker điểm thưởng tranh chấp kết nối database với checkout. Người dùng bắt đầu bị timeout khi mở sản phẩm và đặt hàng.

Các số liệu bên dưới **chỉ minh họa**; không dùng làm ngưỡng SLO hoặc SEV cho hệ thống thực tế.

| Mốc | Quan sát | Quyết định và bằng chứng |
|---|---|---|
| 20:01 | p95 trang sản phẩm tăng lên 5 giây; checkout 5xx đạt 9%; DB pool gần đầy | IC mở sự cố, ưu tiên luồng xem sản phẩm và tạo đơn hợp lệ |
| 20:05 | Trace cho thấy nhiều request chờ Recommendation; worker điểm thưởng tăng số connection | Xác định hai tải thứ yếu có thể cắt/hoãn; xác nhận không phụ thuộc kết quả thanh toán |
| 20:08 | Kích hoạt chế độ Degraded-L1: ẩn/bỏ gọi gợi ý ở backend | Giảm request phụ; hiển thị nội dung sản phẩm cốt lõi |
| 20:10 | Tạm giảm concurrency worker điểm thưởng, đảm bảo event nguồn đã được lưu bền vững | Bảo vệ pool; backlog điểm thưởng tăng có kiểm soát |
| 20:15 | Product p95 còn 750 ms; checkout 5xx còn 0,4%; kiểm tra giá, tồn kho, giao dịch không sai | Xác nhận luồng chính phục hồi; chức năng phụ vẫn suy giảm |
| 20:24 | Backlog điểm thưởng tiếp tục tăng nhưng dự kiến còn trong giới hạn lưu giữ | Thông báo phần điểm thưởng cập nhật chậm; theo dõi thời hạn xử lý |
| Sau ổn định | Sửa timeout/retry, tách pool và tối ưu worker; kiểm thử tải, mở lại từng bước | Loại bỏ cơ chế lan truyền và gỡ chế độ suy giảm an toàn |

### Vì sao không “tắt luôn điểm thưởng”?

Nếu điểm thưởng là quyền lợi đã cam kết, việc không hiển thị cập nhật ngay **không được làm mất quyền lợi**. Có thể hoãn *việc tính và hiển thị* chỉ khi sự kiện giao dịch nguồn được lưu bền vững, có khóa chống trùng, cơ chế replay và đối soát. Nếu hệ thống điểm thưởng tham gia trực tiếp vào tính tổng tiền hoặc áp dụng giảm giá trước khi thanh toán, phần đó **không phải chức năng có thể tùy tiện hoãn**.

### Điều gì cần công bố cho người dùng?

Ví dụ: “Tính năng đề xuất sản phẩm đang tạm thời không khả dụng. Việc đặt hàng và thanh toán vẫn hoạt động; cập nhật điểm thưởng có thể chậm hơn thông thường. Chúng tôi đang theo dõi và sẽ thông báo khi xử lý hoàn tất.” Chỉ dùng thông điệp này nếu **đã kiểm chứng** các luồng chính thực sự hoạt động; nếu checkout còn lỗi phải thông báo đúng tình trạng.

## 10. Tình huống khác và giới hạn nghiệp vụ

| Bối cảnh | Phần có thể suy giảm nếu thiết kế cho phép | Phần phải bảo vệ | Sai lầm dễ gặp |
|---|---|---|---|
| **Ứng dụng gọi xe** | Bản đồ nâng cao, ước tính thời gian từ nguồn phụ, gợi ý điểm đến | Xác nhận chuyến, vị trí/điều kiện an toàn cần thiết, trạng thái và tính tiền chính xác | Trả giá hoặc điểm đón sai nhưng vẫn báo thành công |
| **Nền tảng nội dung** | Cá nhân hóa, thumbnail, thông báo đẩy không gấp | Quyền xem nội dung, phát/tải đúng tài nguyên được cấp phép | Fallback cache làm lộ nội dung của tenant khác |
| **SaaS phân tích** | Báo cáo ít quan trọng, refresh chart thời gian thực | Truy vấn cốt lõi theo cam kết, chính sách dữ liệu và quyền truy cập | Hiển thị snapshot cũ như dữ liệu mới |
| **Ngân hàng/thanh toán** | Một số báo cáo/phân tích hoặc giao diện không thiết yếu | Trạng thái tài khoản, giới hạn giao dịch, xác thực, chống trùng và đối soát | Bỏ xác minh nghiệp vụ để giảm timeout |
| **Hệ thống gửi thông báo** | Hoãn email marketing, giảm tần suất digest | Cảnh báo an toàn hoặc thông báo bắt buộc theo cam kết và ưu tiên | Dùng chung quota để marketing làm chậm thông báo khẩn cấp |
| **Đặt vé/tồn kho** | Gợi ý, bộ lọc phụ, cập nhật số liệu thống kê | Khóa chỗ, chống oversell, báo kết quả đặt vé trung thực | Cho đặt chỗ khi trạng thái tồn kho không tin cậy |

**Đúng nghĩa nghiệp vụ quan trọng hơn vẻ ngoài “hệ thống còn hoạt động”.** Một ứng dụng trả HTTP 200 nhưng xác nhận giao dịch khi chưa kiểm chứng có thể gây tác động lớn hơn việc trả lỗi có chủ đích và cho người dùng kiểm tra trạng thái sau.

## 11. Đo hiệu quả của chế độ suy giảm

Để nhận biết biện pháp có giảm thiệt hại hay không, dashboard nên tách **mức suy giảm có chủ đích** khỏi **lỗi không mong muốn**. Nếu chỉ bỏ traffic bị từ chối khỏi mẫu đo, tỷ lệ thành công có thể trông tốt lên trong khi khách hàng vẫn không hoàn thành mục tiêu.

| Nhóm chỉ số | Câu hỏi | Ví dụ tín hiệu |
|---|---|---|
| **Luồng chính** | Người dùng có đạt mục tiêu quan trọng không? | Tỷ lệ đặt hàng thành công, kết quả thanh toán đúng, latency p95 |
| **Phạm vi suy giảm** | Bao nhiêu người dùng/tính năng không đầy đủ? | Số request dùng fallback, tỷ lệ request bị load shedding, tenant/vùng ảnh hưởng |
| **Tài nguyên** | Có thật đã giải phóng bottleneck không? | Connection pool, in-flight, CPU, queue age, retry và downstream saturation |
| **Tính đúng đắn** | Có mất, trùng hoặc sai dữ liệu/giao dịch? | Đối soát đơn, trạng thái thanh toán chưa rõ, replay duplicate |
| **Nợ công việc** | Việc được hoãn có xử lý được sau đó không? | Backlog depth/age, DLQ, thời gian xử lý bù, tỷ lệ quá hạn |
| **Khôi phục** | Mở lại có an toàn, không gây tải dồn? | Lỗi khi canary bật lại, headroom, tốc độ giảm backlog |

Các metric cần gắn với vùng/API/chế độ suy giảm ở mức cardinality hợp lý và tránh đưa định danh cá nhân vào log/nhãn. Quan sát qua nhiều lát cắt giúp thấy tác động bất công: ví dụ tenant nhỏ bị giới hạn quá mạnh trong khi tenant lớn tiếp tục tiêu hết quota.

### Phân biệt bốn cột mốc

1. **Mode activated:** cấu hình suy giảm đã được áp dụng.
2. **Impact mitigated:** tác động tổng thể đã giảm có bằng chứng, nhưng có thể còn tính năng thiếu hoặc hàng đợi.
3. **Core service recovered:** luồng nghiệp vụ chính và dữ liệu đạt tiêu chí chấp nhận trong khoảng quan sát phù hợp.
4. **Fully restored / permanent fix:** chức năng đầy đủ được mở lại an toàn, tồn đọng được xử lý, nguyên nhân và biện pháp phòng ngừa đã được theo dõi/kiểm chứng theo quy trình.

Đừng dùng một nhãn “resolved” cho tất cả nếu công cụ/tổ chức có định nghĩa riêng; trong truyền thông, nêu rõ chức năng **đang hoạt động**, chức năng **chưa hoạt động** và rủi ro còn lại.

## 12. Mẫu runbook kích hoạt graceful degradation

Mẫu YAML này là **nhật ký/khung quyết định minh họa**, không phải cấu hình có thể thực thi trực tiếp. Mọi ngưỡng và đường dẫn thao tác của hệ thống thật phải được kiểm thử và điền theo hạ tầng thực.

```yaml
incident_id: "INC-EXAMPLE-406"
service: "shopping-platform"
requested_mode: "Degraded-L1"
previous_mode: "Normal"
impact:
  symptoms: "Product p95 tăng, checkout 5xx tăng"
  critical_journeys:
    - "Xem sản phẩm và giá đáng tin cậy"
    - "Đặt hàng và thanh toán hợp lệ"
  suspected_cause: "Recommendation timeout, worker điểm thưởng tranh chấp DB pool"
decision:
  incident_commander: "IC ca trực"
  technical_owner: "On-call Shopping"
  communications_owner: "Communications lead"
  rationale: "Giải phóng tài nguyên cho Product và Checkout"
activation:
  scope: "Production; theo vùng và tenant được đánh giá"
  changes:
    - "Bỏ lời gọi Recommendation ở backend"
    - "Giảm concurrency worker điểm thưởng"
  prerequisites:
    - "Nhánh không có gợi ý đã kiểm thử"
    - "Sự kiện điểm thưởng được lưu bền vững"
    - "Giới hạn backlog/tuổi hàng đợi được giám sát"
  previous_values: "Lưu revision, flag, quota trước khi đổi"
expected_effect:
  - "Giảm request chờ và connection DB"
  - "Product, Checkout hồi phục theo SLI"
validation:
  - "Đo tỉ lệ sử dụng fallback và request thực tế đến Recommendation"
  - "Xác minh giá, tồn kho, trạng thái đơn và thanh toán"
  - "Theo dõi 5xx, p95, DB pool, backlog và DLQ"
  - "Đối soát sự kiện điểm thưởng không bị mất hoặc trùng"
stop_conditions:
  - "Luồng checkout xấu đi hoặc xuất hiện giao dịch sai"
  - "Backlog đến gần giới hạn lưu giữ"
  - "Tải được chuyển sang thành phần khác và gây lỗi"
failure_response: "Dừng thay đổi bổ sung, đánh giá rollback an toàn hoặc chế độ bảo vệ sâu hơn"
residual_risk:
  - "Không có gợi ý sản phẩm"
  - "Điểm thưởng cập nhật chậm"
review: "Theo mốc do IC thống nhất và tại bàn giao ca"
restoration:
  prerequisites:
    - "Nguyên nhân đã được khống chế/kiểm chứng"
    - "Luồng chính ổn định, có headroom và backlog trong giới hạn"
  approach: "Mở lại chức năng theo phạm vi nhỏ, tăng từng bước"
follow_up:
  - "Sửa timeout/retry, kiểm thử failure mode"
  - "Cải thiện quota/bulkhead và cảnh báo backlog"
  - "Cập nhật runbook, postmortem và diễn tập"
```

Runbook thực tế nên chỉ đến nơi điều khiển flag/quota, dashboard, người có quyền thay đổi, quy trình rollback, thời gian để cấu hình lan truyền và cách bàn giao khi đổi ca. Không ghi token hoặc thông tin bí mật vào nội dung bài/runbook.

## 13. Truyền thông trong khi dịch vụ suy giảm

Thông báo hiệu quả cần **trung thực về mức dịch vụ hiện tại**, thay vì chỉ nói “đã giảm tải”. Với người dùng, diễn đạt theo chức năng bị ảnh hưởng và hành động họ có thể thực hiện; với nội bộ, thêm nguyên nhân nghi ngờ, bằng chứng và ngưỡng theo dõi.

Một thông báo nội bộ mẫu:

> “Đơn hàng và checkout đang chịu độ trễ cao do tải phụ thuộc tăng. Đội ứng trực đã kích hoạt chế độ giảm chức năng: tạm tắt gợi ý và giảm xử lý điểm thưởng không gấp. Chúng tôi đang xác minh tỷ lệ đơn hoàn tất và đối soát giao dịch; chưa tuyên bố hệ thống khôi phục đầy đủ. Bản cập nhật tiếp theo theo mốc của Incident Commander.”

Khi đã có bằng chứng:

> “Luồng xem sản phẩm, đặt hàng và thanh toán đã trở lại mức chấp nhận được trong cửa sổ theo dõi hiện tại. Gợi ý sản phẩm vẫn tạm ngừng và điểm thưởng có thể cập nhật chậm. Đội đang tiếp tục theo dõi backlog và sẽ thông báo khi các chức năng này được mở lại.”

Không đưa ra thời hạn khôi phục thiếu căn cứ. Nếu các điều kiện suy giảm ảnh hưởng nghĩa vụ hoặc quyền lợi khách hàng, phối hợp bộ phận nghiệp vụ/hỗ trợ để thông báo chính xác theo chính sách tổ chức.

## 14. Khôi phục đầy đủ sau khi đã ổn định

Chuyển từ chế độ suy giảm về bình thường cũng là một thay đổi có rủi ro. Nếu mở lại Recommendation và worker điểm thưởng cùng lúc, tài nguyên có thể bị chiếm hết một lần nữa; nếu dồn backlog quá nhanh, DB đang hồi phục có thể sập lại.

Quy trình đề xuất:

1. **Xác minh cơ chế gây lỗi đã được kiểm soát:** sửa timeout/retry, tách pool, mở rộng năng lực đã kiểm chứng hoặc điều chỉnh kiến trúc theo kết luận điều tra.
2. **Đánh giá phần hậu quả tồn:** lượng công việc trong queue, giao dịch trạng thái chưa rõ, dữ liệu cache cũ, thông báo chậm, lỗi có thể tái phát theo chu kỳ.
3. **Khôi phục có thứ tự:** tăng tốc xử lý backlog với quota an toàn, mở lại tính năng ít rủi ro cho một phần lưu lượng, theo dõi kết quả rồi mở rộng.
4. **Dùng tiêu chí dừng rõ:** nếu luồng cốt lõi xấu đi, tài nguyên vượt ngưỡng hoặc dữ liệu bất thường, ngừng tăng tốc và quay về chế độ bảo vệ được kiểm chứng.
5. **Xác nhận trạng thái cuối:** luồng cốt lõi lẫn phần chức năng đã suy giảm đạt yêu cầu, tác vụ bị hoãn được xử lý/đối soát, người dùng được cập nhật.
6. **Đóng vòng lặp cải tiến:** ghi postmortem không đổ lỗi, giao owner cho hành động phòng ngừa, cập nhật runbook và diễn tập chuyển mode.

Một chế độ suy giảm kéo dài có thể trở thành **nợ vận hành**: mất tính năng, backlog tích tụ hoặc nhóm trực sau không biết vì sao flag đang OFF. Vì vậy, mỗi biện pháp phải có owner, mốc đánh giá và điều kiện gỡ.

## 15. Sai lầm thường gặp

| Sai lầm | Vì sao gây hại | Cách làm đúng |
|---|---|---|
| “Graceful degradation nghĩa là trả HTTP 200 bằng mọi giá.” | Xác nhận sai giao dịch hoặc che mất tác động thật | Chỉ trả thành công khi kết quả nghiệp vụ đã đạt; nếu không, phản hồi trạng thái trung thực |
| “Dịch vụ phụ nào cũng tắt được.” | Có thể bỏ qua bảo mật, kiểm tra gian lận hoặc tính giá bắt buộc | Phân loại chức năng cùng nghiệp vụ và xác minh đường OFF |
| “Ẩn UI là đã giảm tải backend.” | Lời gọi/job nền vẫn chạy và tranh tài nguyên | Chặn tại điểm phát sinh tải, xác minh bằng trace/metric |
| “Cho vào queue là xong.” | Queue có thể mất, đầy, hết TTL hoặc replay trùng | Chỉ nhận khi đã lưu bền vững; giám sát backlog, idempotency, đối soát |
| “Đáp cache bất kỳ vẫn tốt hơn lỗi.” | Có thể sai giá, sai tồn kho, lộ quyền hoặc vượt giới hạn tuổi dữ liệu | Chỉ dùng snapshot được phép và ghi rõ độ mới khi cần |
| “CPU giảm thì người dùng đã phục hồi.” | Luồng checkout vẫn có thể lỗi, bị chặn hoặc sai dữ liệu | Đo outcome nghiệp vụ, không chỉ hạ tầng |
| “Thấy xanh lại thì bật mọi chức năng cùng lúc.” | Tải dồn gây tái phát và làm đứt công việc tồn | Khôi phục theo giai đoạn, ngưỡng dừng và theo dõi hạ nguồn |
| “Mode suy giảm chỉ là kỹ thuật, không cần báo ai.” | Người dùng không biết khả năng đang thiếu hoặc chậm | IC phối hợp truyền thông, ghi phạm vi và mốc cập nhật |

## 16. Bài tập tình huống

**Tình huống A — Cắt tính năng nào?** Product API đang chậm vì Recommendation chiếm phần lớn số request chờ; cùng lúc hệ thống kiểm tra tồn kho cũng dùng tài nguyên database. Một thành viên đề nghị bỏ cả gợi ý và kiểm tra tồn kho để bảo đảm trang tải nhanh.

*Gợi ý:* Có thể tắt gợi ý đã có fallback an toàn. Không được tự bỏ kiểm tra tồn kho nếu điều đó khiến xác nhận đơn sai hoặc bán vượt số lượng; cần cô lập tài nguyên, điều chỉnh tải hoặc tạm từ chối giao dịch khi không kiểm chứng được tồn kho.

**Tình huống B — Chuyển sang xử lý sau có hợp lệ?** API xuất báo cáo có thể mất vài phút. Đội trực muốn trả `202 Accepted` và xử lý bất đồng bộ, nhưng queue chỉ ở RAM và mất khi worker restart.

*Gợi ý:* Chưa đủ điều kiện. Muốn trả accepted phải có đường nhận việc đáng tin cậy, định danh và khả năng tra cứu, giới hạn queue, xử lý trùng và chính sách thất bại. Nếu chưa có, nên giới hạn/từ chối với thông báo phù hợp thay vì hứa thực hiện rồi làm mất việc.

**Tình huống C — Chỉ số “đẹp” có đáng tin?** Sau khi tắt feature gợi ý, HTTP 5xx giảm từ 10% còn 1% nhưng 40% yêu cầu checkout nhận thông điệp “thử lại sau”. Product team đề nghị đóng sự cố vì lỗi HTTP đã giảm.

*Gợi ý:* Chưa thể kết luận khôi phục luồng chính. Phải đo tỉ lệ hoàn tất checkout và phân loại các yêu cầu bị giới hạn, kiểm tra backlog/giao dịch dở dang và truyền thông mức suy giảm thực tế.

**Tình huống D — Mở lại có an toàn?** Sau một giờ bình ổn, backlog tích 500 nghìn job không khẩn cấp. Đội trực định khởi động toàn bộ consumer cùng lúc để xử lý nhanh rồi bật gợi ý cho 100% khách hàng.

*Gợi ý:* Dễ tạo tải đột biến lên DB và phụ thuộc. Cần xác minh capacity, tăng concurrency theo ngưỡng, theo dõi queue age/lỗi và mở feature theo canary. Chỉ xác nhận khôi phục đầy đủ khi dữ liệu/job tồn được xử lý theo nghĩa vụ và các chức năng hoạt động ổn định.

## 17. Checklist dùng trong ca trực

**Trước khi giảm chức năng**

- [ ] Xác định luồng nghiệp vụ chính, chức năng phụ, yêu cầu bảo mật và tính đúng đắn không thể bỏ qua.
- [ ] Đo tác động, điểm nghẽn, nhóm người dùng bị ảnh hưởng và xu hướng tải.
- [ ] Xác minh nhánh OFF/fallback/quota/queue đã thử nghiệm và không tạo trạng thái sai.
- [ ] Chọn phạm vi, người quyết định, người thao tác, ngưỡng dừng, cách quay lui và tín hiệu thành công.
- [ ] Chuẩn bị thông điệp về chức năng bị tắt/chậm, có mốc cập nhật.

**Sau khi kích hoạt**

- [ ] Xác minh mode/rule đã có hiệu lực trên request và job thực tế.
- [ ] Kiểm tra giao dịch chính, độ trễ, lỗi, tải hạ nguồn và tính đúng đắn dữ liệu.
- [ ] Đo request bị từ chối, fallback được dùng, backlog/DLQ và tuổi tác vụ.
- [ ] Ghi nhật ký quyết định, tác động còn tồn, owner và mốc đánh giá lại.
- [ ] Sau sửa lỗi, mở lại có kiểm soát, xử lý tồn đọng và cập nhật runbook/postmortem/diễn tập.

## Ghi nhớ

**Giảm chức năng có kiểm soát là bảo toàn ý nghĩa của luồng nghiệp vụ chính khi phải hy sinh một phần trải nghiệm hoặc năng lực không thiết yếu.** Phương án cần được chuẩn bị trước, có cơ chế giới hạn tải/fallback an toàn, có bằng chứng thực tế và có thể truyền thông rõ ràng. Luồng quan trọng vẫn phải đúng về giá, quyền, dữ liệu và kết quả giao dịch; khi không thể bảo đảm các điều kiện này, từ chối có chủ đích có thể an toàn hơn trả thành công sai.

Trong Incident Command, hãy chọn chức năng được giảm theo **tác động nghiệp vụ**, xác minh không tạo lỗi mới, theo dõi cả người dùng và tài nguyên, khôi phục theo từng bước và xử lý đầy đủ công việc tồn. Postmortem không đổ lỗi và diễn tập sau đó phải biến chế độ suy giảm thành một công cụ ứng cứu đã kiểm chứng, thay vì một thao tác khẩn cấp không ai hiểu rõ.
