# Tối giản bản sao

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **tối giản bản sao dữ liệu** là gì và vì sao việc thu thập ít dữ liệu ở đầu vào vẫn chưa đủ để bảo vệ dữ liệu trong toàn bộ vòng đời.
- Phân biệt bản sao phục vụ nghiệp vụ với bản sao cần thiết cho khả năng sẵn sàng, sao lưu và khôi phục; đánh giá sự cần thiết theo mục đích, dữ liệu chứa bên trong và thời gian tồn tại.
- Nhận diện bản sao trong database replica, cache, hàng đợi, log, trace, bản xuất, kho phân tích, backup, môi trường kiểm thử và hệ thống của bên thứ ba.
- Chọn cách giảm sao chép bằng truy vấn theo nhu cầu, giới hạn trường dữ liệu, dữ liệu tổng hợp, TTL, kiểm soát xuất, quản lý retention và xóa có xác minh.
- Thiết kế danh mục bản sao và kế hoạch xử lý khi dữ liệu gốc thay đổi, hết hạn hoặc có yêu cầu xóa hợp lệ.

## 1. Tối giản bản sao là gì?

**Tối giản bản sao** (*data copy minimization*) là việc chủ động giảm số lượng, phạm vi dữ liệu và thời gian tồn tại của các bản sao tới mức cần thiết để đáp ứng mục đích xử lý đã xác định. Đối với một bản sao được giữ lại, tổ chức cần trả lời được: **vì sao cần, ai phụ trách, ai được truy cập, chứa trường gì, được lưu ở đâu, tồn tại đến khi nào và được xử lý ra sao khi hết nhu cầu**.

Xét một ứng dụng bán hàng. Khách hàng nhập tên, điện thoại và địa chỉ giao hàng một lần. Nhưng sau khi hoàn tất đơn, thông tin đó có thể xuất hiện trong:

- Hồ sơ khách hàng và bảng đơn hàng ở cơ sở dữ liệu chính.
- Replica của database, cache và hàng đợi sự kiện.
- Tệp CSV chuyển cho đơn vị vận chuyển.
- Log lỗi chứa toàn bộ request hoặc response.
- Kho phân tích, báo cáo định kỳ, tệp tải về máy nhân viên.
- Bản sao lưu và snapshot.
- Dữ liệu production được chép sang môi trường staging hoặc kiểm thử.
- Email đính kèm gửi cho nhân viên hoặc đối tác.

Hệ thống đã **thu thập một lần**, nhưng dữ liệu nhạy cảm có thể tồn tại ở nhiều nơi, với quyền truy cập và thời hạn lưu khác nhau. Nếu chỉ xóa hàng dữ liệu ở bảng chính, các bản sao bên ngoài vẫn có thể còn nguyên.

Tối giản bản sao vì vậy là một phần của **data minimization**: chỉ giữ dữ liệu cần cho mục đích hợp lệ, tại đúng nơi cần, với độ chi tiết và thời hạn phù hợp. Hoạt động này kết nối trực tiếp với phân loại dữ liệu, hạn chế chia sẻ, masking, retention, xóa dữ liệu và bảo vệ log/bản sao/dữ liệu kiểm thử.

> Mục tiêu là **giảm bản sao không cần thiết và giảm dữ liệu nhạy cảm bên trong các bản sao cần thiết**, đồng thời duy trì yêu cầu nghiệp vụ, khả năng khôi phục và các nghĩa vụ lưu giữ áp dụng.

### 1.1. “Bản sao” có nghĩa rộng hơn một bản backup

Trong bài học này, một **bản sao logic** là một nơi khác có thể đọc hoặc tái tạo được một phần/toàn bộ dữ liệu gốc. Bản sao có thể có cùng định dạng, đã biến đổi hoặc chỉ giữ một tập trường.

| Dạng bản sao | Ví dụ | Câu hỏi khi tối giản |
|---|---|---|
| Replica vận hành | Read replica của PostgreSQL | Cần bao nhiêu replica theo nhu cầu chịu tải và sẵn sàng? Trường dữ liệu và quyền truy cập có được bảo vệ tương đương nguồn? |
| Cache | Redis lưu hồ sơ khách hàng | Có thể chỉ cache trường phục vụ màn hình? TTL bao lâu? Khi dữ liệu gốc thay đổi hoặc bị xóa thì vô hiệu hóa thế nào? |
| Event/queue | Message chứa toàn bộ đối tượng `Customer` | Consumer thực sự cần những field nào? Có thể chỉ gửi mã tham chiếu hay sự kiện tối thiểu không? |
| Export/báo cáo | CSV chứa điện thoại, địa chỉ, lịch sử mua | Người nhận cần trường nào và trong bao lâu? Có cần xuất file tĩnh không? |
| Log/trace | Request body, stack trace kèm header | Có thể chỉ lưu request ID, mã lỗi và metadata an toàn không? |
| Kho phân tích | Bảng BI nhận đồng bộ mọi cột | Có thể tổng hợp, lọc hoặc giảm độ chi tiết trước khi nạp dữ liệu không? |
| Sao lưu/snapshot | Backup theo ngày, snapshot volume | Bản sao nào cần cho mục tiêu phục hồi? Có retention, mã hóa và quy trình khôi phục/xóa rõ ràng không? |
| Dữ liệu kiểm thử | Snapshot production chuyển sang staging | Có thể dùng dữ liệu tổng hợp hoặc tập đã khử định danh phù hợp không? |
| Bên thứ ba | Đơn vị vận chuyển, nhà cung cấp hỗ trợ | Có thể truyền theo từng đơn, từng mục đích và yêu cầu xóa theo thỏa thuận không? |

**Replica, backup và cache có chức năng khác nhau.** Replica hỗ trợ đọc, duy trì hoạt động hoặc chuyển đổi khi sự cố; backup giúp khôi phục dữ liệu quá khứ; cache giảm độ trễ truy cập. Đừng áp dụng một chính sách “xóa hết bản sao” cho cả ba: sự cố hoặc yêu cầu tuân thủ có thể đòi hỏi duy trì một số bản sao được kiểm soát.

## 2. Vì sao cần tối giản bản sao?

Mỗi bản sao tạo thêm nơi phải bảo vệ và vận hành. Nếu bản sao tồn tại mà không có mục đích, owner hoặc thời hạn rõ ràng, nó dễ trở thành **dữ liệu bị bỏ quên**.

### 2.1. Những hệ quả phổ biến

**Bề mặt lộ lọt mở rộng.** Dữ liệu trên hệ thống chính có thể được kiểm soát chặt, nhưng bản CSV xuất ra hoặc môi trường test lại có quyền truy cập rộng. Chỉ cần một bản sao được cấu hình sai là đủ gây sự cố.

**Sai lệch quyền và nhãn phân loại.** Bản gốc được phân loại `RESTRICTED`, nhưng dữ liệu chuyển vào báo cáo hoặc queue không mang theo yêu cầu bảo vệ. Một bản xuất chứa nhiều trường có thể nhạy cảm hơn từng trường riêng lẻ do có khả năng liên kết danh tính.

**Khó đáp ứng retention và yêu cầu xóa.** Thời hạn của database, log, object storage và dịch vụ bên thứ ba không nhất thiết giống nhau. Xóa ở nguồn chưa đồng nghĩa đã xóa ở mọi nơi.

**Dữ liệu không nhất quán.** Số điện thoại được sửa ở hồ sơ nhưng bản xuất cũ vẫn dùng số trước đó; cache hoặc replica có độ trễ không mong muốn.

**Chi phí và gánh nặng vận hành tăng.** Lưu trữ, truyền tải, sao lưu, quản lý quyền, kiểm tra dữ liệu và xử lý sự cố phức tạp hơn khi cùng dữ liệu được nhân bản không kiểm soát.

Có thể dùng mô hình tư duy: **rủi ro phụ thuộc vào dữ liệu bị sao chép, số nơi truy cập, số người nhận, khả năng liên kết và thời gian tồn tại**. Đây là cách phân tích định tính, không phải công thức đánh giá rủi ro bắt buộc.

### 2.2. Không đánh đổi khả năng khôi phục để giảm số lượng bản sao

Một tổ chức có thể cần các bản sao dự phòng để đáp ứng mục tiêu mất dữ liệu chấp nhận được (RPO), thời gian khôi phục (RTO), khả năng sẵn sàng và yêu cầu lưu giữ. Giảm replica hay rút ngắn retention backup khi chưa đánh giá các yêu cầu ấy có thể gây mất dữ liệu hoặc gián đoạn dịch vụ.

Giải pháp tốt thường là **loại bản sao vô mục đích**, **thu hẹp trường và phạm vi truy cập** của bản sao có ích, đồng thời **kiểm soát chặt bản sao cần giữ**. Số lượng ít nhất về mặt kỹ thuật chưa chắc là thiết kế an toàn hoặc phù hợp nhất.

## 3. Kiểm kê bản sao trước khi quyết định giảm

Không thể tối giản những nơi chưa được nhận diện. Khi lập **data inventory**, hãy ghi nhận cả tài sản gốc và các điểm tạo bản sao trong quá trình truyền, xử lý, quan sát, phân tích, kiểm thử và sao lưu.

Ví dụ luồng dữ liệu giao hàng:

```mermaid
flowchart TD
    A[Khách hàng cung cấp thông tin] --> B[Order API]
    B --> C[(Database chính)]
    C --> D[(Replica và backup)]
    B --> E[Queue xử lý giao hàng]
    E --> F[Đối tác vận chuyển]
    B --> G[Log và trace]
    C --> H[Kho phân tích]
    C --> I[Môi trường kiểm thử]
    E --> J[CSV xuất thủ công]
```

Mỗi cạnh trong sơ đồ là nơi cần xem xét **có sao chép dữ liệu thật hay chỉ truyền tham chiếu, truyền tạm thời hay lưu giữ lâu dài**, và ai có quyền đọc.

### 3.1. Thông tin tối thiểu của một bản sao

| Trường kiểm kê | Câu hỏi cần trả lời |
|---|---|
| `source_asset` và `copy_asset` | Bản sao lấy từ đâu, nằm ở hệ thống nào, môi trường nào? |
| `purpose` | Mục đích cụ thể của bản sao? Còn cần mục đích này không? |
| `owner` | Ai chịu trách nhiệm phê duyệt, vận hành và xóa bản sao? |
| `fields` | Chứa những trường nào, có trường nhạy cảm hoặc khả năng suy ra danh tính không? |
| `classification` | Nhãn nào áp dụng theo chính sách? Có thay đổi vì dữ liệu được kết hợp không? |
| `recipient` | Những vai trò, hệ thống hoặc đối tác nào nhận và đọc dữ liệu? |
| `creation_trigger` | Bản sao được tạo theo request, sự kiện, định kỳ hay thao tác thủ công? |
| `retention` | Giữ bao lâu theo mục đích và nghĩa vụ áp dụng? Cơ chế hết hạn nào thực thi? |
| `deletion_path` | Ai/cơ chế nào xóa, vô hiệu hóa hoặc xử lý bản sao khi hết nhu cầu? |
| `downstream` | Bản sao này có tạo thêm bản sao nào khác không? |
| `evidence` | Có bằng chứng nào về quyền truy cập, TTL, thực thi xóa và kiểm tra định kỳ? |

Nếu một trường còn chưa xác minh, hãy ghi trạng thái **chưa rõ** và giao người phụ trách làm rõ. Không mặc định rằng bản sao không xuất hiện trong sơ đồ kiến trúc thì không tồn tại.

### 3.2. Tìm cả những bản sao ít được chú ý

Tại thời điểm discovery, cần kiểm tra thêm: file dump được tạo khi xử lý lỗi, thư mục tạm của job ETL, lịch sử tải file từ ứng dụng quản trị, cache của CDN hoặc client, thư được gửi kèm file, ảnh chụp cơ sở dữ liệu trước migration, chỉ mục tìm kiếm, dữ liệu phát sinh từ công cụ monitoring và nhật ký của dịch vụ bên thứ ba.

Không phải tất cả đều có thể được xóa tức thì hoặc do cùng một nhóm quản lý; kiểm kê có trách nhiệm giúp xác định đúng khả năng kiểm soát và các phụ thuộc.

## 4. Đánh giá bản sao: giữ, thu hẹp, thay thế hay loại bỏ?

Mỗi bản sao nên đi qua một chuỗi câu hỏi ra quyết định.

1. **Mục đích:** Vì sao bản sao tồn tại? Mục đích còn hiệu lực, có được cho phép và có người chịu trách nhiệm không?
2. **Sự cần thiết:** Có thể cung cấp chức năng bằng truy vấn theo nhu cầu, API có kiểm soát hoặc tham chiếu tới nguồn thay vì lưu bản copy lâu dài không?
3. **Phạm vi:** Nếu phải sao chép, có thể chỉ sao chép một phần trường, một tập bản ghi, một khoảng thời gian hoặc dữ liệu tổng hợp không?
4. **Định danh:** Có cần thông tin trực tiếp nhận diện cá nhân? Có thể dùng mã định danh trung gian, dữ liệu giả lập hoặc biến đổi phù hợp với mục tiêu không?
5. **Thời gian:** Bản sao phải tồn tại đến khi nào, sự kiện nào khiến nó hết cần thiết? TTL có giải quyết được cả các bản sao phát sinh không?
6. **Quyền và nơi nhận:** Ai đọc được, trong môi trường nào, có được chuyển tiếp hoặc xuất thêm không?
7. **Xóa và khôi phục:** Khi nguồn bị sửa/xóa hoặc bản sao hết hạn, bản sao được làm sạch thế nào? Có nguy cơ bản sao được phục hồi từ backup rồi xuất hiện trở lại không?

Các quyết định điển hình:

| Quyết định | Khi phù hợp | Ví dụ |
|---|---|---|
| **Không tạo bản sao** | Consumer chỉ cần đọc dữ liệu ngắn hạn và nguồn đủ đáp ứng | Trang hỗ trợ truy vấn API đã kiểm soát thay vì tải CSV khách hàng hằng ngày |
| **Chỉ truyền tham chiếu** | Consumer có thể truy xuất dữ liệu cần thiết với quyền phù hợp | Queue chỉ gửi `order_id` và loại sự kiện; worker đọc thông tin giao hàng trong khoảng thời gian cần xử lý |
| **Tạo bản sao thu hẹp** | Cần hoạt động độc lập, độ trễ thấp hoặc tích hợp bên ngoài | Chỉ gửi tên người nhận, địa chỉ và điện thoại cho đơn vận chuyển đang mở |
| **Biến đổi/giảm chi tiết** | Phân tích không cần dữ liệu trực tiếp định danh | Báo cáo số đơn theo tuần và vùng thay vì từng khách hàng |
| **Giữ bản sao có kiểm soát** | Cần phục hồi, điều tra sự cố, nghĩa vụ lưu giữ hoặc chịu tải | Backup mã hóa, quyền phục hồi giới hạn, retention và quy trình xử lý khi hết hạn |
| **Xóa bản sao thừa** | Không có mục đích hợp lệ hoặc đã hết hạn | Xóa export CSV cũ trong thư mục chia sẻ, sau khi xác minh không còn nghĩa vụ giữ |

Đưa logic dữ liệu sang một API trung tâm **không mặc nhiên an toàn**. API vẫn cần xác thực, phân quyền theo mục đích, hạn chế trường trả về, rate limit khi thích hợp và tránh để response đi vào log hoặc cache của nơi gọi.

## 5. Các kỹ thuật tối giản bản sao theo từng nơi

### 5.1. Database, replica và các dịch vụ nội bộ

- **Giữ một nguồn dữ liệu có thẩm quyền** (*system of record*) rõ ràng; tránh nhiều bảng sao chép cùng hồ sơ chỉ vì tiện truy vấn.
- Tạo read model hoặc materialized view khi có lý do về hiệu năng, nhưng chỉ chọn trường cần thiết, xác định quyền truy cập và vòng đời riêng.
- Dùng phép chiếu trường và điều kiện truy vấn phù hợp; không dùng `SELECT *` hoặc đẩy toàn bộ object qua nhiều service khi mỗi service chỉ dùng một vài thuộc tính.
- Đánh giá replica theo nhu cầu độ trễ, năng lực đọc và khôi phục; áp dụng mã hóa, quyền truy cập và kiểm toán phù hợp với độ nhạy của dữ liệu được sao chép.
- Theo dõi luồng đồng bộ để bản sao không giữ lại dữ liệu đã được sửa/xóa ở nguồn ngoài giới hạn chính sách.

Ví dụ, service chăm sóc khách hàng chỉ cần `order_id`, trạng thái xử lý và tên hiển thị có thể dùng API trả về đúng các field ấy. Chỉ khi quy trình xác minh người mua thực sự cần, hệ thống mới cấp quyền lấy số điện thoại trong phạm vi đơn cụ thể.

### 5.2. Cache, queue và event

**Cache:** Chỉ cache các trường thực sự giúp giảm độ trễ. Giới hạn TTL, không để secret/token hoặc dữ liệu nhạy cảm trong cache nếu mục đích không đòi hỏi, và có cơ chế vô hiệu hóa khi nguồn đổi. TTL hạn chế thời gian tồn tại; TTL **không tự bảo đảm** rằng mọi bản sao hay snapshot của cache đã biến mất.

**Queue/event:** Tránh phát tán toàn bộ hồ sơ khách hàng trong thông điệp nếu consumer chỉ cần mã đơn, loại sự kiện và thời điểm. Nếu phải chứa payload nhạy cảm, cần phân quyền producer/consumer, hạn lưu thông điệp và dead-letter queue, kiểm soát việc replay, mã hóa và log.

**Mục tiêu chính:** Giảm cả kích thước payload lẫn số consumer có thể nhận thông tin không phục vụ công việc của họ. Lưu ý cách “chỉ gửi ID” có thể thêm truy vấn tới nguồn và ảnh hưởng khả năng xử lý khi nguồn gián đoạn; phải đánh giá hiệu năng và resilience trước khi chọn.

Ví dụ payload cho hàng đợi giao hàng:

```json
{
  "event_type": "OrderReadyForShipping",
  "order_id": "ORD-2026-0317",
  "shipping_request_id": "SHIP-0317",
  "occurred_at": "2026-11-30T09:00:00Z"
}
```

Thông điệp trên chỉ mang định danh nghiệp vụ giả định; worker có quyền phù hợp sẽ lấy những trường giao hàng cần thiết tại thời điểm xử lý. Nếu hệ thống vận chuyển yêu cầu payload độc lập để chịu được mất kết nối, hãy gửi **bộ trường tối thiểu** có TTL và kiểm soát truy cập tương xứng.

### 5.3. Log, trace và dữ liệu quan sát

Log/trace là một trong những bản sao dễ bị bỏ sót nhất vì được tạo tự động và có nhiều điểm thu thập.

- Log **request ID, mã lỗi, trạng thái, thời lượng, tên thao tác** và metadata đủ điều tra lỗi, thay vì toàn bộ request/response.
- Cấu hình redaction cho token, cookie, thông tin liên hệ, địa chỉ hoặc trường nhạy cảm; tránh bật chế độ log toàn bộ payload ở production.
- Kiểm tra cả application log, gateway, APM, reverse proxy, exception report và dữ liệu chụp màn hình hỗ trợ.
- Đặt retention riêng cho log nóng, lưu trữ dài hạn và bản sao khôi phục; giới hạn người đọc và đường export.
- Xác minh redaction tại **điểm tạo log**; xóa dữ liệu nhạy cảm sau khi đã đẩy sang collector có thể không xử lý được mọi bản sao phát sinh.

Masking tại giao diện không ngăn việc object gốc bị ghi vào stack trace. Chính sách bảo vệ cần áp dụng xuyên qua luồng dữ liệu.

### 5.4. Báo cáo, kho phân tích và tệp xuất

- Chỉ chuyển trường phục vụ mục đích phân tích; sử dụng tổng hợp, lấy mẫu hoặc giảm độ chi tiết khi phù hợp.
- Gắn nhãn dữ liệu và kiểm soát export, quyền tải, thời hạn tồn tại, lưu trữ của người nhận.
- Tránh nhân nhiều bản CSV theo từng lần chạy nếu có thể truy vấn dashboard được kiểm soát.
- Với báo cáo lặp lại, quy định người phụ trách và cơ chế ghi đè/xóa bản cũ khi không còn cần thiết.
- Tính đến rủi ro tái nhận diện khi kết hợp nhiều bộ dữ liệu đã lược bỏ tên: **bỏ tên và số điện thoại chưa chắc đã ẩn danh**.

Số liệu tổng hợp theo tuần có thể đủ cho dự báo giao hàng; không nhất thiết phải lưu lịch sử địa chỉ riêng của từng khách hàng ở kho phân tích.

### 5.5. Dữ liệu kiểm thử và phát triển

Ưu tiên dữ liệu tổng hợp có đặc tính và trường hợp biên phù hợp. Nếu thực sự cần dữ liệu gần với production, cần quy trình phê duyệt, chọn lọc trường và bản ghi, biến đổi có kiểm chứng, kiểm soát truy cập, retention và xóa sau kiểm thử.

**Pseudonymization** thay định danh bằng giá trị thay thế vẫn có thể cho phép liên kết hoặc nhận diện lại, đặc biệt khi tồn tại bảng ánh xạ; dữ liệu như vậy vẫn có thể cần bảo vệ như dữ liệu cá nhân. **Anonymization** đòi hỏi đánh giá khả năng nhận diện lại trong ngữ cảnh và phương pháp thích hợp; không thể khẳng định chỉ bằng việc che vài ký tự.

Không cho rằng staging “an toàn hơn” chỉ vì không phục vụ người dùng thật. Bản snapshot có đầy đủ dữ liệu ở nơi cấp quyền rộng thường làm tăng rủi ro đáng kể.

### 5.6. Sao lưu, snapshot và khôi phục

Backup là bản sao cần thiết khi hệ thống phải đáp ứng yêu cầu phục hồi. Tối giản backup tập trung vào **retention có căn cứ, số bản lưu phù hợp, quyền truy cập chặt, mã hóa, quản lý khóa, hạn chế tạo snapshot thủ công và quy trình hủy an toàn**.

Cần phân biệt:

- **Dữ liệu đang hoạt động:** có thể cập nhật hoặc xóa theo workflow của ứng dụng.
- **Backup có thể ghi đè/hết hạn:** được loại bỏ theo lịch lưu giữ, cơ chế vòng đời và chính sách đã xác minh.
- **Backup bất biến hoặc chịu yêu cầu giữ:** có thể chưa thể xóa riêng từng bản ghi ngay lập tức; cần giới hạn truy cập, thời hạn hết hạn phù hợp và ghi nhận cách xử lý theo nghĩa vụ hiện hành.

Khi khôi phục backup cũ, bản ghi đã bị xóa ở hệ thống chính có thể xuất hiện lại. Vì vậy cần **quy trình khôi phục đi kèm danh sách yêu cầu xóa hoặc quy tắc đồng bộ trạng thái xóa** để tái áp dụng trước khi đưa dữ liệu phục hồi vào sử dụng bình thường. Không được giả định rằng “xóa ở production” đồng nghĩa “xóa khỏi mọi backup”.

Hủy khóa mã hóa có thể là một thành phần của *cryptographic erasure* trong một số thiết kế, nhưng chỉ được coi là giải pháp xử lý dữ liệu khi đã xác minh phạm vi mã hóa, bản sao khóa, đường phục hồi và yêu cầu chính sách. Không coi đây là cách xóa phổ quát cho mọi hệ thống.

### 5.7. Bên thứ ba và thiết bị người dùng

Khi dữ liệu được đưa tới đối tác vận chuyển, nền tảng email, dịch vụ hỗ trợ hoặc thiết bị của nhân viên, bản sao có thể nằm ngoài quyền kiểm soát trực tiếp của ứng dụng.

Cần xác định bộ trường và mục đích chuyển giao, cách truyền an toàn, hạn chế chia sẻ tiếp, thời gian lưu giữ, trách nhiệm xóa và bằng chứng/đầu mối xác nhận trong thỏa thuận phù hợp. Nếu chỉ cần trạng thái giao hàng, cân nhắc nhận lại trạng thái theo mã đơn thay vì gửi tiếp toàn bộ hồ sơ khách hàng.

Đặc biệt lưu ý file tải về máy cá nhân, thư đính kèm và thư mục chia sẻ: **thu hồi quyền truy cập trên ứng dụng không đồng nghĩa thu hồi tất cả bản sao đã tải xuống**. Vì thế nên hạn chế khả năng tạo bản xuất không cần thiết ngay từ đầu.

## 6. Ví dụ trước và sau: quy trình giao hàng

Một cửa hàng trực tuyến có bảng `customers` chứa `full_name`, `phone`, `address`, `date_of_birth` và `marketing_preferences`. Đơn vị vận chuyển chỉ cần người nhận, địa chỉ, số liên hệ và mã vận đơn trong khoảng thời gian thực hiện giao hàng.

| Vị trí | Trước khi tối giản | Sau khi tối giản |
|---|---|---|
| Event `OrderCreated` | Sao chép nguyên object khách hàng | Chỉ gửi `order_id`, `shipment_id` và trạng thái; worker tra cứu dữ liệu cần thiết khi xử lý |
| Tích hợp vận chuyển | Gửi toàn bộ hồ sơ khách hàng | Chỉ gửi tên nhận hàng, địa chỉ giao, số liên hệ và mã đơn cần thiết |
| File CSV xuất định kỳ | Lưu mọi đơn và hồ sơ khách hàng trong thư mục chung | Loại bỏ job nếu có API tích hợp; khi buộc phải xuất thì chọn đúng đơn/field, hạn truy cập và thời hạn |
| Log lỗi | Ghi đầy đủ JSON request chứa địa chỉ, điện thoại | Ghi mã giao dịch, loại lỗi, trạng thái và correlation ID; lọc dữ liệu nhạy cảm trước khi ghi |
| Warehouse | Đồng bộ toàn bộ bảng `customers` | Chỉ nạp chỉ tiêu tổng hợp cần cho báo cáo; đánh giá rủi ro liên kết |
| Staging | Khôi phục snapshot production không qua biến đổi | Sinh dữ liệu tổng hợp hoặc dùng tập đã biến đổi, phê duyệt và giới hạn thời gian |
| Backup chính | Snapshot không có owner/retention xác định | Giữ số thế hệ cần cho khôi phục, có lịch hết hạn, quyền và kiểm tra restore |

**Kết quả mong đợi** không được xác định đơn giản bằng “còn một bản sao”. Điều cần đạt là các nơi nhận dữ liệu đều có mục đích rõ, chứa ít trường nhạy cảm nhất có thể, chỉ tồn tại trong thời hạn cần thiết và có cơ chế quản lý xóa.

### 6.1. Ví dụ hợp đồng payload

**Trước:** gửi toàn bộ object khách hàng cho service giao hàng, dù nhiều field không được dùng:

```json
{
  "order_id": "ORD-0317",
  "customer": {
    "full_name": "Nguyen Van A",
    "phone": "0900000000",
    "address": "123 Duong Vi Du",
    "date_of_birth": "1990-01-01",
    "marketing_preferences": {"email": true}
  }
}
```

**Sau:** chỉ tạo payload khi cần gửi đơn và giới hạn ở thông tin cần vận chuyển:

```json
{
  "shipment_id": "SHIP-0317",
  "recipient": {
    "name": "Nguyen Van A",
    "phone": "0900000000",
    "delivery_address": "123 Duong Vi Du"
  }
}
```

Trong ví dụ trên, dữ liệu liên hệ vẫn nhạy cảm và phải được bảo vệ khi truyền, xử lý, lưu trữ và xóa ở hệ thống vận chuyển. Phạm vi field hẹp hơn **không thay thế** các biện pháp xác thực, phân quyền, mã hóa và thỏa thuận xử lý dữ liệu.

## 7. Chính sách vòng đời cho một bản sao

Một thiết kế tối giản bản sao cần **quy tắc có thể vận hành**, không chỉ ghi “xóa sau khi dùng”. Có thể biểu diễn metadata cho bản sao xuất gửi vận chuyển như sau:

```yaml
copy_id: shipping.partner_export
source_asset: orders.shipping_details
owner: logistics-platform
purpose: fulfill_active_shipments
classification: RESTRICTED
allowed_fields:
  - shipment_id
  - recipient_name
  - recipient_phone
  - delivery_address
allowed_recipients:
  - contracted_shipping_partner
creation_condition: shipment_ready
retention:
  trigger: delivery_closed
  duration: "30 days"
  exception: approved_hold_only
deletion:
  action: expire_export_and_verify_downstream
  responsible_team: logistics-platform
  verify_evidence: deletion_job_report
review_trigger:
  - new_field
  - new_recipient
  - changed_purpose
  - retention_policy_update
```

Đây là **cấu hình mô tả minh họa**, không phải cấu hình được công cụ nào tự động thực thi. Mốc 30 ngày chỉ là giả định bài tập, không phải thời hạn pháp lý chuẩn. Trong hệ thống thật, chủ sở hữu dữ liệu và bộ phận phụ trách chính sách cần xác nhận thời hạn, ngoại lệ và trách nhiệm với đối tác trước khi áp dụng.

### 7.1. Xóa theo vòng đời và xử lý dữ liệu sao chép

Một chuỗi xử lý tiêu biểu:

1. Dữ liệu nguồn được sửa, đơn giao hàng hoàn tất hoặc thời hạn retention hết.
2. Hệ thống xác định những bản sao liên quan thông qua inventory và sơ đồ downstream.
3. Workflow gửi tín hiệu hết hạn/xóa tới cache, kho xuất, bảng tạm hoặc đối tác theo quyền và hợp đồng.
4. Các nơi nhận xác nhận kết quả hoặc trả lỗi; lỗi được ghi nhận để xử lý lại mà không ghi payload nhạy cảm vào log.
5. Backup và bản sao bất biến được xử lý theo lịch lưu giữ, quy trình khôi phục và ngoại lệ đã phê duyệt.
6. Bằng chứng thực thi được lưu ở mức metadata cần thiết: mã yêu cầu, tài sản, thời điểm, kết quả, người phụ trách.

Nếu cơ chế xóa chưa thể hoàn tất do giới hạn kỹ thuật hoặc nghĩa vụ lưu giữ, cần ghi rõ tồn đọng, thời hạn xử lý và biện pháp hạn chế truy cập trong lúc chờ; không báo “đã xóa hoàn toàn” khi chưa có bằng chứng.

## 8. Đo lường và kiểm tra hiệu quả

Chỉ đếm số bản copy hoặc dung lượng tiết kiệm có thể dẫn tới quyết định sai. Các chỉ số nên gắn với **rủi ro, mục đích sử dụng và khả năng kiểm soát**.

| Chỉ số tham khảo | Diễn giải |
|---|---|
| Tỷ lệ bản sao có owner và purpose | Bao nhiêu bản sao đã có người phụ trách và lý do tồn tại được xác nhận? |
| Tỷ lệ bản sao nhạy cảm được phân loại | Bao nhiêu copy chứa dữ liệu nhạy cảm đã có nhãn và kiểm soát tương ứng? |
| Số bản sao không còn mục đích | Những bản sao được đề xuất xóa sau khi đánh giá nghiệp vụ, pháp lý và khôi phục |
| Phạm vi trường bị sao chép | Bao nhiêu field nhạy cảm được chuyển tới từng downstream? Có thể giảm không? |
| Tỷ lệ bản sao có retention/deletion path | Bao nhiêu bản sao có cách hết hạn và bằng chứng thực thi rõ ràng? |
| Thời gian xử lý bản sao hết hạn | Từ lúc đến hạn tới khi hoàn tất xử lý hoặc ghi nhận ngoại lệ |
| Số phát hiện trong log/test/export | Bản sao dữ liệu nhạy cảm bị phát hiện ngoài các vị trí được chấp thuận |

**Cần đo đúng phạm vi:** Một hệ thống không thể tuyên bố “đã xóa toàn bộ dữ liệu” khi chỉ mới dọn bảng nguồn; cũng không thể kết luận minimization thành công khi giảm dung lượng nhờ nén mà vẫn sao chép tất cả các field nhạy cảm.

Nên kết hợp khảo sát owner, rà soát schema và luồng dữ liệu, kiểm tra cấu hình TTL/retention, đánh giá quyền truy cập, kiểm tra bản xuất và thử nghiệm quy trình khôi phục/xóa. Quá trình kiểm tra chỉ sử dụng mẫu dữ liệu theo phạm vi được phép.

## 9. Sai lầm thường gặp

| Nhận định hoặc cách làm sai | Vấn đề | Cách xử lý tốt hơn |
|---|---|---|
| “Dữ liệu đã được mã hóa nên bản sao nào cũng an toàn.” | Mã hóa không quyết định ai được cấp khóa và quyền, cũng không làm mất mục đích lưu giữ | Vẫn giới hạn nơi lưu, trường, quyền, thời gian và cách xóa |
| “Có backup thì phải xóa bớt ngay để tối giản.” | Có thể phá vỡ mục tiêu khôi phục hoặc nghĩa vụ giữ | Đánh giá RPO/RTO, yêu cầu lưu giữ, số phiên bản và retention trước khi thay đổi |
| “Đã xóa trong database là xong.” | Cache, log, export, analytics, test và backup có thể còn dữ liệu | Theo dõi lineage và deletion path cho từng nơi |
| “Thay tên bằng mã ID là ẩn danh.” | ID có thể liên kết với bảng khác hoặc dữ liệu gián tiếp | Phân biệt pseudonymization với anonymization và đánh giá khả năng nhận diện lại |
| “Gửi cả object qua queue cho tiện.” | Mở rộng số consumer tiếp cận dữ liệu không cần thiết | Thiết kế sự kiện tối thiểu hoặc tham chiếu, có cân nhắc khả năng chịu lỗi |
| “TTL đủ để đảm bảo xóa sạch.” | Có thể còn dead-letter queue, snapshot, bản sao bên thứ ba hoặc backup | Kết hợp TTL với kiểm kê, lifecycle và xác minh xóa |
| “Môi trường test không có khách hàng nên không nhạy cảm.” | Dữ liệu production sao chép vẫn chứa dữ liệu của người thật | Ưu tiên dữ liệu tổng hợp và kiểm soát mọi ngoại lệ |
| “Chỉ cần cấm export là không có bản sao.” | Ứng dụng vẫn tạo log, cache, trace và dữ liệu cho đối tác | Kiểm tra toàn luồng ở các lớp ứng dụng và hạ tầng |

## 10. Bài thực hành: rà soát bản sao của hệ thống hỗ trợ khách hàng

**Tình huống:** Một nhóm vận hành lưu thông tin khách hàng trong PostgreSQL. Mỗi đêm, job xuất toàn bộ bảng khách hàng thành CSV để nhóm hỗ trợ tra cứu. Ứng dụng hỗ trợ cache hồ sơ trong 24 giờ, ghi request body vào log để gỡ lỗi, tạo snapshot production vào staging mỗi tuần và có bản backup phục hồi theo chính sách nội bộ. Khách hàng có thể yêu cầu cập nhật thông tin liên hệ hoặc xóa dữ liệu theo quy trình áp dụng.

**Yêu cầu thực hiện:**

1. Lập danh sách các bản sao và nơi dữ liệu có thể tiếp tục được sao chép, gồm database, CSV, máy tải về, cache, log, staging và backup.
2. Với từng bản sao, ghi mục đích, owner, loại/nhãn dữ liệu, người được phép đọc, retention và cách xử lý khi hết hạn.
3. Đề xuất cách xử lý cho mỗi nơi theo bốn lựa chọn: giữ có kiểm soát, thu hẹp, thay thế bằng truy xuất theo nhu cầu hoặc loại bỏ.
4. Mô tả các bước cần làm khi số điện thoại được sửa hoặc khi có yêu cầu xóa hợp lệ; chỉ ra đâu là dữ liệu có thể xóa ngay và đâu có thể chịu lịch retention hoặc ngoại lệ.
5. Nêu ít nhất ba kiểm tra chứng minh thiết kế đã hạn chế bản sao nhạy cảm.

### Gợi ý đáp án

| Nơi lưu | Hướng tối giản có cơ sở | Điều kiện và kiểm tra |
|---|---|---|
| PostgreSQL chính | Giữ dữ liệu phục vụ tài khoản theo mục đích xác định | Quyền truy cập, chính sách retention và xóa hợp lệ |
| CSV xuất hằng đêm | Thay bằng ứng dụng hỗ trợ truy vấn API theo quyền; nếu buộc xuất, chọn đúng trường/hồ sơ và tự động hết hạn | Kiểm tra danh sách file hiện có và người đã tải; tránh tạo thêm bản sao ngoài kiểm soát |
| Cache 24 giờ | Cache ít field, hạ TTL khi phù hợp và vô hiệu hóa theo sự kiện cập nhật/xóa | Test trường hợp khách hàng sửa điện thoại hoặc xóa hồ sơ |
| Log request body | Bỏ payload nhạy cảm, chỉ giữ request ID và dữ liệu kỹ thuật cần thiết | Kiểm tra log thành công và log lỗi không chứa thông tin liên hệ |
| Staging production snapshot | Thay bằng dữ liệu tổng hợp; ngoại lệ cần phê duyệt, biến đổi và thời hạn rõ | Kiểm tra dữ liệu kiểm thử không cho phép truy ngược thông tin cá nhân trái phép |
| Backup phục hồi | Giữ số bản và thời hạn phù hợp RPO/RTO, nghĩa vụ lưu giữ và chính sách | Test khôi phục có tái áp dụng các yêu cầu xóa đã thực hiện |

Một đáp án tốt phải giải thích **vì sao bản sao còn cần thiết**, **dữ liệu nào được phép ở lại**, **ai được truy cập** và **bằng chứng nào xác nhận việc hết hạn hoặc xóa**. Đáp án không nên tự đặt thời hạn cố định cho mọi hệ thống hay đòi xóa ngay các bản sao thuộc phạm vi lưu giữ bắt buộc mà chưa đánh giá.

## 11. Checklist áp dụng khi thiết kế tính năng mới

Trước khi thêm trường dữ liệu vào event, cache, log, bảng đồng bộ hoặc đối tác, hãy tự kiểm tra:

- [ ] Đã xác định mục đích nghiệp vụ và owner của bản sao.
- [ ] Đã cân nhắc truy xuất theo nhu cầu hoặc tham chiếu thay vì sao chép.
- [ ] Payload chỉ chứa đúng field, đối tượng và khoảng thời gian cần thiết.
- [ ] Nhãn nhạy cảm và biện pháp bảo vệ đi theo dữ liệu tới nơi nhận.
- [ ] Có quy định truy cập, TTL/retention và xử lý sau khi hết mục đích.
- [ ] Đã xem xét các bản sao gián tiếp trong log, trace, queue, cache, export, backup và test.
- [ ] Có cơ chế cập nhật hoặc xóa theo thay đổi từ nguồn và quy trình phục hồi.
- [ ] Các ngoại lệ vì sẵn sàng, khôi phục hoặc nghĩa vụ giữ dữ liệu được ghi rõ.
- [ ] Có cách xác minh kết quả và người chịu trách nhiệm khi xử lý lỗi.

**Ghi nhớ:** Tối giản bản sao không kết thúc ở việc giảm số bảng hoặc tệp. Cốt lõi là biết dữ liệu đã lan tới đâu, giữ mỗi bản sao có mục đích với phạm vi và thời hạn hợp lý, và bảo đảm các biện pháp bảo vệ cùng quy trình xóa vẫn áp dụng khi dữ liệu rời khỏi nguồn.
