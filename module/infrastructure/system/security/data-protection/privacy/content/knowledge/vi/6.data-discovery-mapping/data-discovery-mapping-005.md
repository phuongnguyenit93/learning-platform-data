# Kho dữ liệu chính và bản sao

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích sự khác biệt giữa **kho dữ liệu chính**, **bản sao vận hành**, **bản sao lưu**, **dữ liệu trong bộ nhớ đệm** và những bản sao ở hệ thống phân tích hoặc đối tác.
2. Lập bản đồ dữ liệu cá nhân đi qua các kho lưu trữ, bao gồm nơi phát sinh bản sao, người quản lý, mục đích, phạm vi truy cập và thời hạn tồn tại.
3. Nhận diện rủi ro quyền riêng tư khi dữ liệu được nhân bản, trích xuất, đồng bộ, khôi phục hoặc chia sẻ sang môi trường khác.
4. Thiết kế quy trình giữ, sửa, xóa hoặc giảm định danh dữ liệu có tính đến độ trễ đồng bộ, bản sao lưu, log, chỉ mục và hệ thống bên ngoài.
5. Áp dụng **Privacy by Design**, quản trị chia sẻ, minh bạch, quyền chủ thể dữ liệu và đánh giá tác động quyền riêng tư vào kiến trúc lưu trữ.

> **Ý chính:** Xóa một bản ghi trong cơ sở dữ liệu chính chưa chắc đã xóa thông tin về cá nhân khỏi toàn bộ hệ thống. Để quản lý quyền riêng tư trong suốt vòng đời dữ liệu, tổ chức cần biết **dữ liệu nằm ở đâu, được sao chép bằng cách nào, ai có quyền sử dụng, tồn tại trong bao lâu và điều gì xảy ra khi dữ liệu nguồn thay đổi hoặc bị xóa**.

## 2. Vì sao cần phân biệt kho chính và bản sao?

Trong một ứng dụng đơn giản, nhóm phát triển có thể hình dung thông tin khách hàng chỉ nằm trong bảng `users`. Nhưng một hoạt động đăng ký có thể đưa cùng email hoặc số điện thoại đến nhiều nơi:

- Cơ sở dữ liệu xử lý tài khoản.
- Bản sao chỉ đọc để phục vụ truy vấn.
- Bộ nhớ đệm của ứng dụng và nền tảng phân phối.
- Nhật ký truy cập, nhật ký lỗi và công cụ giám sát.
- Kho thống kê hoặc công cụ phân tích hành vi.
- Bản sao lưu và bản chụp nhanh để phục hồi sau sự cố.
- Tệp CSV được nhân viên xuất để xử lý công việc.
- Nhà cung cấp gửi email/SMS, hệ thống hỗ trợ khách hàng hoặc các đối tác có chức năng liên quan.

**Một cá nhân, nhiều nơi lưu:** Dù các nơi trên bắt nguồn từ cùng hành động của người dùng, chúng có thể có công nghệ, quyền truy cập, mục đích và thời hạn giữ khác nhau. Một số bản sao phục vụ tính sẵn sàng và khôi phục; một số tồn tại do yêu cầu nghiệp vụ; một số hình thành ngoài dự kiến vì cấu hình ghi log hoặc trích xuất tiện tay.

Vì vậy, bước **khám phá và lập bản đồ dữ liệu (data discovery and mapping)** phải đi xa hơn việc liệt kê tên database. Cần xác định cả sự phụ thuộc giữa các hệ thống và những đường đi làm phát sinh bản sao.

## 3. Các khái niệm cốt lõi

### 3.1. Kho dữ liệu chính (primary store)

**Kho dữ liệu chính** là nơi ứng dụng hoặc quy trình nghiệp vụ chủ yếu đọc, ghi và quản lý trạng thái hiện hành của một loại thông tin. Ví dụ: dịch vụ tài khoản quản lý bảng tài khoản, dịch vụ đơn hàng quản lý trạng thái đơn, hệ thống quản lý học tập quản lý kết quả bài làm.

Trong kiến trúc có nhiều dịch vụ, **không nhất thiết tồn tại một kho chính cho mọi dữ liệu cá nhân**. Cùng một người có thể có hồ sơ tài khoản ở dịch vụ A, dữ liệu thanh toán ở dịch vụ B và nội dung hỗ trợ ở dịch vụ C; mỗi loại thông tin có hệ thống chịu trách nhiệm riêng.

Thuật ngữ **source of truth** hoặc **system of record** thường chỉ hệ thống được tin cậy để xác định giá trị chuẩn cho một loại dữ liệu. Tuy nhiên:

- Nơi có **quyền ghi chính** tại thời điểm hiện tại không nhất thiết là nơi tạo ra giá trị ban đầu.
- Một tổ chức có thể dùng cơ sở dữ liệu làm nguồn chuẩn cho email tài khoản, nhưng dùng hệ thống khác làm nguồn chuẩn cho giao dịch.
- Các bản sao, bảng tổng hợp và báo cáo có thể là **nguồn đầu vào của quy trình tiếp theo** mà không trở thành nguồn chuẩn của mọi thông tin.
- Trong cụm cơ sở dữ liệu, vai trò máy chủ ghi chính có thể thay đổi khi chuyển đổi dự phòng; cần phân biệt **vai trò kỹ thuật** với **quyền sở hữu nghiệp vụ** của dữ liệu.

### 3.2. Bản sao dữ liệu (replica/copy)

**Bản sao** là phần dữ liệu được nhân bản hoặc trích từ nguồn và có thể vẫn cho phép xác định cùng một cá nhân. Bản sao có thể đầy đủ, một phần, theo thời điểm, được biến đổi hoặc đã giảm trường định danh.

Ví dụ bảng phân tích chỉ có `student_id` và `lesson_progress` vẫn có thể là bản sao liên quan đến dữ liệu cá nhân nếu `student_id` liên kết được với hồ sơ học viên.

Có hai câu hỏi khác nhau:

1. **Về vận hành:** Bản sao được tạo để tăng tốc truy vấn, chống sự cố, phân tích, tích hợp hay lưu trữ theo nghĩa vụ?
2. **Về privacy:** Bản sao có mục đích, căn cứ xử lý, phạm vi dữ liệu, người có quyền và thời hạn tồn tại phù hợp không?

Việc một bản sao có lý do vận hành chính đáng không tự giải quyết câu hỏi thứ hai.

### 3.3. Bản sao lưu (backup) không đồng nghĩa với bản sao phục vụ truy vấn

Bản sao để **đọc/sẵn sàng cao (replica)** thường được cập nhật liên tục hoặc gần thời gian thực, phục vụ truy vấn và hỗ trợ chuyển đổi khi cần. Nó có thể nhanh chóng nhận cả lỗi ghi hoặc thao tác xóa từ nguồn.

**Backup** thường là bản lưu độc lập theo thời điểm hoặc chuỗi bản lưu để phục hồi dữ liệu/hệ thống khi gặp lỗi, phá hoại hoặc xóa nhầm. Backup có thể dùng chính sách bất biến, giới hạn truy cập và vòng đời khác với database vận hành.

> **Ghi nhớ:** Replica giúp hệ thống tiếp tục hoạt động và mở rộng đọc; backup giúp quay lại trạng thái có thể phục hồi. **Replica không mặc nhiên thay thế backup**, và backup không phải nơi được phép tự do truy vấn dữ liệu cá nhân cho mục đích phân tích.

### 3.4. Dữ liệu phát sinh và chỉ mục có thể tạo thêm phạm vi lưu

Các bản sao không phải lúc nào cũng có cấu trúc giống nguồn:

- **Search index** lưu các trường cần tìm kiếm và đôi khi lưu nội dung văn bản được tách thành token.
- **Materialized view** lưu kết quả truy vấn đã được tính sẵn.
- **Kho phân tích** chứa các bảng làm sạch, kết hợp, phân nhóm hoặc báo cáo.
- **Vector index/embedding store** có thể lưu biểu diễn của văn bản, giọng nói hoặc hình ảnh.
- **Event stream** và **dead-letter queue** có thể giữ lại payload giao dịch để phục vụ xử lý bất đồng bộ và lỗi.
- **Cache** lưu một phần trạng thái để giảm độ trễ; dữ liệu vẫn có thể được tái tạo từ nguồn.

Dù không chứa tên người, các vật thể này vẫn có thể liên quan tới cá nhân hoặc bị liên kết ngược. Khi lập bản đồ dữ liệu cần ghi rõ quan hệ với nguồn và khả năng nhận diện thực tế.

## 4. Những loại kho và bản sao cần kiểm kê

| Nơi lưu/loại bản sao | Mục đích thường gặp | Cách bản sao hình thành | Câu hỏi privacy trọng tâm |
| --- | --- | --- | --- |
| **Database nghiệp vụ** | Lưu hồ sơ, giao dịch, trạng thái ứng dụng | Ghi từ API/ứng dụng | Trường nào cần thiết, nguồn chuẩn nào, thời hạn bao lâu? |
| **Read replica / standby** | Tăng năng lực đọc, tính sẵn sàng | Replication từ kho chính | Phân quyền, độ trễ đồng bộ, chính sách xóa và chuyển đổi dự phòng ra sao? |
| **Snapshot/backup** | Khôi phục sau sự cố, khôi phục điểm thời gian | Lịch sao lưu, bản chụp hoặc sao chép log phục hồi | Ai truy cập, mã hóa thế nào, giữ bao lâu, xử lý dữ liệu đã xóa khi khôi phục? |
| **Cache / CDN** | Tăng tốc phản hồi | Lưu kết quả đọc, trang, đối tượng | Dữ liệu nhạy cảm có bị cache ngoài dự kiến không? Khi nào hết hạn và vô hiệu hóa? |
| **Search index** | Tìm hồ sơ/tài liệu nhanh | Đồng bộ/trích xuất từ nguồn | Có lưu nội dung riêng tư hoặc trường không cần tìm kiếm không? |
| **Data warehouse/lake** | Báo cáo, phân tích, mô hình | Batch ETL/ELT, streaming, nhập file | Dữ liệu cá nhân có bị giữ lâu, kết hợp sai mục đích hoặc chia sẻ rộng không? |
| **Log / monitoring** | Sửa lỗi, phát hiện tấn công, kiểm toán | Ghi từ app, API, proxy, SDK | Có ghi email, token, nội dung yêu cầu, IP hoặc dữ liệu nhạy cảm không? |
| **Queue / event stream** | Kết nối hệ thống bất đồng bộ | Sự kiện, retry, bản tin lỗi | Payload có chứa PII thừa, cơ chế hết hạn và xử lý retry thế nào? |
| **Tệp xuất / báo cáo** | Chuyển giao, đối soát, hỗ trợ | CSV, Excel, PDF, trích xuất thủ công | Ai tải về, lưu ở đâu, được gửi cho ai và xóa khi nào? |
| **Môi trường thử nghiệm** | Phát triển và kiểm tra chất lượng | Clone/snapshot từ production | Có dùng dữ liệu thật không? Có thể tổng hợp hoặc giả lập không? |
| **Kho của nhà cung cấp/đối tác** | Email/SMS, hỗ trợ, thanh toán, giao nhận | API, đồng bộ, nhập/xuất | Bên nhận dùng để làm gì, lưu ở đâu, giữ bao lâu, có chia sẻ tiếp không? |
| **Thiết bị người dùng/nhân viên** | Sử dụng ngoại tuyến, tác vụ nội bộ | Đồng bộ app, download, tài liệu | Dữ liệu lưu cục bộ có được bảo vệ và xóa khi thiết bị/tài khoản đổi chủ? |

Bảng trên là **danh mục kiểm tra**, không mặc định tất cả tổ chức đều triển khai từng loại. Khi kiểm kê phải dựa trên hệ thống thực tế, cấu hình đang chạy và luồng nghiệp vụ đang sử dụng.

## 5. Một luồng dữ liệu có nhiều điểm phát sinh bản sao

Giả sử nền tảng học tập thu email để quản lý tài khoản, kết quả bài học để hiển thị tiến độ và số liên hệ phụ huynh để gửi thông báo theo mục đích phù hợp:

```mermaid
flowchart TD
    A["Người dùng gửi dữ liệu"] --> B["API đăng ký và học tập"]
    B --> C["Kho nghiệp vụ chính"]
    C --> D["Read replica"]
    C --> E["Backup / snapshot"]
    C --> F["Bộ nhớ đệm"]
    C --> G["Chỉ mục tìm kiếm"]
    C --> H["Pipeline phân tích"]
    H --> I["Kho báo cáo / dữ liệu dẫn xuất"]
    B --> J["Log / giám sát"]
    B --> K["Hàng đợi sự kiện"]
    K --> L["Nhà cung cấp thông báo"]
    C --> M["Bộ phận hỗ trợ / tệp xuất"]
```

**Mỗi cạnh của sơ đồ cần được gắn nghĩa:** Trường nào truyền đi? Gửi vào thời điểm nào? Truyền tự động hay thủ công? Bên nhận là ai? Tại điểm nhận, dữ liệu có được lưu tiếp, biến đổi hoặc chuyển tiếp không?

Sơ đồ trên mới cho thấy những luồng có thể có. Để phục vụ quản trị quyền riêng tư cần bổ sung metadata về **điểm xử lý, người phụ trách, loại dữ liệu, mục đích, người truy cập, biện pháp bảo vệ, thời hạn và cách xử lý yêu cầu quyền**.

### 5.1. Vì sao không nên chỉ nhìn sơ đồ hạ tầng?

Sơ đồ hạ tầng thường nêu tên server, cluster, bucket và giao thức. Nó có thể bỏ qua mục đích nghiệp vụ hoặc thông tin chi tiết về dữ liệu cá nhân. Ngược lại, bản ghi hoạt động xử lý (processing inventory) có thể nói “dùng dữ liệu để thông báo khóa học” nhưng không chỉ rõ bản sao ở cache, queue và log.

Cần kết hợp ít nhất ba góc nhìn:

1. **Nghiệp vụ:** Ai quyết định mục đích xử lý, loại dữ liệu nào, bên nhận nào?
2. **Luồng logic:** Hệ thống nào cung cấp, nhận và biến đổi dữ liệu?
3. **Nơi lưu thực tế:** Database, bucket, bản sao, log, backup, khu vực xử lý và các quyền truy cập hiện có.

Lập bản đồ dữ liệu không đồng nghĩa với thu thập thêm một bản sao chứa toàn bộ dữ liệu cá nhân. **Danh mục metadata** thường có thể mô tả kho và trường dữ liệu mà không cần sao chép giá trị thật.

## 6. Phân biệt bản đồ dữ liệu logic và bản đồ vật lý

### 6.1. Bản đồ logic

Bản đồ logic mô tả quan hệ nghiệp vụ giữa các nhóm thông tin, như:

- Tài khoản chứa email và trạng thái xác minh.
- Dịch vụ học tập lưu tiến độ theo mã học viên.
- Dịch vụ thông báo nhận địa chỉ liên hệ và nội dung thông báo.
- Báo cáo tổng hợp nhận số lượt hoàn thành theo khóa học.

Bản đồ logic giúp trả lời **vì sao dữ liệu được xử lý**, nhưng chưa chỉ ra mọi bản sao kỹ thuật.

### 6.2. Bản đồ vật lý

Bản đồ vật lý bổ sung:

- Tên hệ thống, cơ sở dữ liệu, bảng, bucket, chỉ mục, topic, queue hoặc vùng lưu log.
- Môi trường: production, staging, development, disaster recovery.
- Vùng hoặc khu vực lưu trữ/xử lý theo cấu hình thực tế.
- Bản sao đồng bộ, snapshot, lịch backup, bản export và phương thức phục hồi.
- Quyền truy cập, tài khoản dịch vụ, nhóm quản trị và cách mã hóa.
- Nơi mà dữ liệu được nhập vào nhà cung cấp ngoài hoặc tải về thiết bị.

Bản đồ này có thể chứa chi tiết nhạy cảm về kiến trúc. Cần quản lý quyền xem danh mục ở mức phù hợp; không nhất thiết công khai chi tiết đường dẫn nội bộ, khóa truy cập hoặc cấu hình an ninh.

### 6.3. Liên kết hai bản đồ

Ví dụ mục “email tài khoản” trong bản đồ logic cần liên kết đến bảng `accounts.email`, chỉ mục tìm kiếm tài khoản, cấu hình log liên quan, backup của database và luồng gửi email bên thứ ba. Nhờ đó, khi có một mục đích mới hoặc yêu cầu xóa, tổ chức có thể xác định các nơi cần kiểm tra thay vì chỉ sửa một bảng.

## 7. Quy trình khám phá kho chính và bản sao

### Bước 1: Xác định phạm vi và trách nhiệm

Xác định sản phẩm, nhóm người dùng, loại dữ liệu, mục đích và chủ sở hữu nghiệp vụ. Chẳng hạn, khảo sát “dữ liệu của học viên trong chức năng học và thông báo” là phạm vi rõ hơn “mọi dữ liệu của cả công ty”.

Một kho có thể do đội hạ tầng vận hành nhưng **người chịu trách nhiệm về mục đích và thời hạn lưu** lại là đội sản phẩm hoặc nghiệp vụ. Cần xác định cả hai đầu mối.

### Bước 2: Liệt kê nguồn và luồng nhập dữ liệu

Khám phá dữ liệu đi vào từ biểu mẫu, API, tệp nhập, SDK, tích hợp đối tác, hệ thống cũ và dữ liệu suy luận. Ghi trường dữ liệu, lý do sử dụng, liệu trường có thể nhận diện một người và có cơ sở xử lý thích hợp hay không.

Không chỉ nhìn dữ liệu người dùng chủ động nhập: **IP, cookie, ID thiết bị, thông tin lỗi, địa chỉ người nhận, nội dung tệp đính kèm** cũng có thể xuất hiện ngoài biểu mẫu.

### Bước 3: Xác định kho chịu trách nhiệm và các điểm nhân bản

Từ từng nguồn nghiệp vụ, lần theo truy vấn/ghi, cơ chế đồng bộ, CDC (change data capture), sự kiện, ETL/ELT, backup, snapshot, cache, log và quá trình xuất dữ liệu.

Tại bước này nên kiểm tra **cấu hình và cơ chế thực tế** của hệ thống được phép kiểm kê. Ví dụ một dịch vụ tắt logging ở application vẫn có thể ghi ở reverse proxy hoặc dịch vụ quan sát; việc nhìn một file cấu hình chưa chứng minh toàn bộ luồng không lưu thông tin.

### Bước 4: Phân loại dữ liệu ở mỗi điểm đến

Với từng điểm:

- Có dữ liệu cá nhân hoặc dữ liệu có thể liên kết đến một người không?
- Có trường định danh trực tiếp, dữ liệu nhạy cảm, dữ liệu trẻ em, dữ liệu vị trí, nội dung giao tiếp, dữ liệu suy luận không?
- Bản sao giữ **toàn bộ hồ sơ**, một tập trường, thống kê hay chỉ metadata?
- Dữ liệu là bản sao nguyên dạng, đã biến đổi, được bút danh hóa hay đã được đánh giá ẩn danh?
- Có thể nối về danh tính thông qua bảng ánh xạ hoặc dữ liệu phụ trợ không?

Không nên gắn nhãn “ẩn danh” chỉ vì một bảng đã loại cột `name` hoặc được mã hóa.

### Bước 5: Ghi rõ người có quyền truy cập và bên nhận

Phân biệt người có quyền vận hành hạ tầng, người có quyền truy cập nội dung, người có thể xuất dữ liệu và bên thứ ba được nhận. Một nhân viên phân tích có thể chỉ cần biểu đồ tổng hợp, trong khi tài khoản dịch vụ đồng bộ cần truy cập tập trường hạn chế.

Rà soát các quyền rộng như truy vấn toàn bộ bảng, tải bucket, sao chép snapshot hoặc truy cập backup. **Backup chứa dữ liệu cá nhân thực tế vẫn cần phân quyền**, dù không phục vụ công việc thường ngày.

### Bước 6: Gắn thời hạn lưu và cơ chế xóa

Với từng kho và bản sao, xác định:

- Mục đích lưu và thời hạn hoặc điều kiện hết hạn.
- Cơ chế tự động hoặc thủ công xóa, vô hiệu hóa, làm mới, tổng hợp hay giảm định danh.
- Độ trễ đồng bộ chấp nhận được.
- Điều gì xảy ra với bản sao sau khi có yêu cầu chỉnh sửa, xóa hoặc hạn chế xử lý hợp lệ.
- Cách xử lý bản sao lưu và bản xuất không thể thay đổi từng bản ghi ngay.
- Cách ngăn dữ liệu đã bị xóa được khôi phục ngoài dự kiến.

### Bước 7: Kiểm chứng với chủ hệ thống và bằng chứng vận hành

Một bản đồ tự khai báo dễ thiếu hệ thống cũ, file xuất tồn tại lâu hoặc tài khoản dịch vụ ít được để ý. Cần đối chiếu với người quản lý thực tế, luồng ứng dụng và cấu hình liên quan.

Nên ưu tiên **metadata, schema, chính sách cấu hình và quyền**. Việc quét giá trị dữ liệu cá nhân thật phải có phạm vi, quyền truy cập và kiểm soát thích hợp; không cần gom dữ liệu thô vào báo cáo khám phá.

### Bước 8: Cập nhật khi hệ thống thay đổi

Bản đồ dữ liệu là tài liệu vận hành sống. Cần rà soát khi ra mắt tính năng, thay đổi nhà cung cấp, chuyển vùng lưu trữ, thêm SDK, tạo dashboard, bật log chi tiết hoặc đổi thời hạn backup. Nếu chỉ lập sơ đồ một lần rồi bỏ đó, nguy cơ thiếu bản sao tăng theo thời gian.

## 8. Mẫu sổ kiểm kê kho và bản sao

Một bản ghi danh mục hữu ích có thể gồm các trường sau:

| Trường | Mục đích của trường | Ví dụ minh họa |
| --- | --- | --- |
| `asset_id` | Mã duy nhất của kho hoặc luồng | `STORE-LEARNING-01` |
| Tên và loại kho | Hiểu dạng lưu trữ | Database nghiệp vụ |
| Chủ sở hữu nghiệp vụ | Chịu trách nhiệm về mục đích xử lý | Nhóm sản phẩm học tập |
| Người vận hành kỹ thuật | Quản lý cấu hình và vận hành | Nhóm nền tảng |
| Môi trường và khu vực | Xác định nơi lưu/xử lý | Production, khu vực theo cấu hình thực tế |
| Loại dữ liệu | Kiểm kê trường/danh mục thông tin | Mã học viên, tiến độ, email |
| Khả năng nhận diện | Có thể liên kết người không | Có, qua mã tài khoản |
| Mục đích | Biết vì sao tồn tại | Hiển thị tiến độ học |
| Nguồn và luồng đến | Lần đường tạo bản sao | API học tập |
| Đích và các luồng ra | Truy tìm các nơi nhận tiếp | Read replica, hệ thống báo cáo |
| Truy cập | Xác định người và dịch vụ được xem | Theo vai trò được cấp |
| Biện pháp bảo vệ | Kiểm soát rủi ro kỹ thuật | Mã hóa, phân quyền, nhật ký phù hợp |
| Thời hạn và căn cứ giữ | Tránh lưu vô hạn | Theo mục đích và nghĩa vụ áp dụng |
| Quy tắc sửa/xóa | Đáp ứng quyền và quản trị vòng đời | Xóa theo quy trình, đồng bộ downstream |
| Trạng thái kiểm chứng | Biết thông tin được xác minh khi nào | Đã kiểm chứng, ngày rà soát |
| Bên nhận bên ngoài | Quản lý chia sẻ/đối tác | Dịch vụ thông báo nếu có |

**Điểm quan trọng:** Bảng kiểm kê là metadata về nơi lưu và luồng xử lý. Không nên điền họ tên, số giấy tờ hoặc thông tin cá nhân thật vào cột ví dụ để “dễ hiểu”. Việc công bố danh mục cho các nhóm khác nhau có thể cần che phần chi tiết kỹ thuật nhạy cảm.

### 8.1. Ví dụ cấu trúc metadata

```yaml
asset_id: STORE-LEARNING-01
asset_type: operational_database
data_domain: learning_progress
contains_personal_data: true
primary_business_owner: learning_product_team
processing_purpose: show_student_progress
upstream:
  - learning_api
downstream:
  - read_replica_learning
  - analytics_pipeline_aggregated
  - database_backup
retention_rule: see_approved_retention_policy
deletion_handling: propagate_to_dependent_stores
last_reviewed: 2026-11-30
```

Đây là ví dụ cấu trúc, không phải quy tắc YAML bắt buộc hoặc bằng chứng rằng hệ thống đã triển khai các biện pháp nêu trong đó. Nội dung `retention_rule` phải dẫn tới chính sách thực tế được phê duyệt; thông tin người chịu trách nhiệm và kiểm soát cần được kiểm chứng.

## 9. Độ trễ đồng bộ: Vì sao sửa một nơi chưa đủ?

Trong hệ thống phân tán, dữ liệu có thể được nhân bản hoặc chuyển theo lịch. Một thay đổi ở nguồn có thể đến các bản sao vào các thời điểm khác nhau.

| Cơ chế | Tình huống điển hình | Điều cần tính đến |
| --- | --- | --- |
| **Đồng bộ gần tức thời** | Read replica hoặc đồng bộ cơ sở dữ liệu | Có thể có độ trễ; lỗi ghi hoặc xóa có thể cũng lan sang replica |
| **CDC / luồng sự kiện** | Chuyển thay đổi từ database đến search/analytics | Event có thể đến trễ, lặp hoặc thất bại; cần xử lý cập nhật/xóa |
| **Batch theo lịch** | Xuất dữ liệu vào kho phân tích mỗi đêm | Dữ liệu phân tích có thể lỗi thời giữa các lần chạy |
| **Cache có TTL** | Cache hồ sơ 30 phút | Bản cũ có thể tồn tại đến khi hết hạn nếu không vô hiệu hóa sớm |
| **Snapshot/backup** | Bản lưu tại một thời điểm | Không tự thay đổi theo xóa/sửa ở nguồn; cần quy trình vòng đời/khôi phục |
| **File xuất thủ công** | CSV gửi để đối soát | Khó theo dõi nếu không có người nhận, địa điểm lưu và ngày hết hạn |
| **Hệ thống đối tác** | API gửi danh sách người nhận thông báo | Bên nhận có thể giữ bản sao riêng; cần trách nhiệm cập nhật/xóa tương ứng |

**Ví dụ:** Người dùng đổi số điện thoại trong ứng dụng. Database chính cập nhật ngay, nhưng danh sách gửi SMS hôm trước vẫn nằm ở file xuất, kho phân tích chưa đồng bộ và job gửi tin nhắn đang chờ xử lý. Nếu không có quy trình xử lý thay đổi, tin nhắn có thể gửi tới số cũ.

### 9.1. Mô hình hóa luồng cập nhật và xóa

```mermaid
flowchart TD
    A["Nguồn chính nhận yêu cầu sửa / xóa hợp lệ"] --> B["Xác định dữ liệu và các bản sao phụ thuộc"]
    B --> C["Cập nhật / xóa theo quy tắc tại nguồn"]
    C --> D["Đồng bộ replica, search, cache, pipeline"]
    D --> E["Theo dõi kết quả, retry và lỗi bất đồng bộ"]
    B --> F["Rà soát snapshot, backup, file xuất"]
    B --> G["Thông báo / phối hợp bên nhận khi cần"]
    E --> H["Đối soát kết quả và ghi nhận"]
    F --> H
    G --> H
```

Sơ đồ minh họa cách quản trị, không áp đặt rằng mọi nơi lưu phải có cùng thời điểm xóa. Với backup, nghĩa vụ lưu giữ và đặc tính phục hồi có thể đòi một phương án riêng. Điều quan trọng là mô tả rõ **ngoại lệ, giới hạn, thời hạn và kiểm soát chống sử dụng lại**.

### 9.2. Trường hợp cập nhật và xóa không đồng thời

Ví dụ các hệ thống phân tích có thể nhận sự kiện `profile_updated` trước sự kiện `account_deleted`, hoặc ngược lại nếu có lỗi. Bởi vậy cần thiết kế tính lặp an toàn (**idempotency**), phiên bản/thời gian thay đổi phù hợp, retry và đối soát để ngăn bản ghi cũ được tạo lại.

Không nên coi “đã gửi event xóa” là bằng chứng rằng mọi đích đã hoàn tất xóa. Cần trạng thái hoặc cách kiểm chứng tương xứng với mức rủi ro của hệ thống.

## 10. Bản sao lưu, snapshot và khôi phục: những điểm đặc biệt

### 10.1. Vì sao xóa chọn lọc trong backup có thể khó?

Một bản sao lưu có thể chứa hàng triệu bản ghi tại một thời điểm, được nén, mã hóa hoặc lưu dưới dạng chuỗi thay đổi phụ thuộc nhau. Sửa một bản ghi trong mọi điểm phục hồi có thể bất khả thi hoặc làm hỏng khả năng khôi phục đáng tin cậy.

Do đó, cách quản trị cần được xác định theo luật áp dụng, loại backup, mục đích phục hồi và rủi ro thực tế. Ví dụ các biện pháp có thể gồm:

- Đặt **thời hạn lưu backup hữu hạn** và cơ chế hết hạn theo chính sách.
- Giới hạn người có quyền truy cập backup và quy trình phục hồi.
- Mã hóa, quản lý khóa và bảo vệ bản sao khỏi truy cập trái phép.
- Không cho phép truy vấn backup để tiếp thị hoặc phân tích ngoài mục đích phục hồi.
- Có sổ ghi nhận những thay đổi/xóa cần được áp dụng lại khi khôi phục dữ liệu cũ.
- Kiểm tra quy trình khôi phục, bao gồm làm sạch hoặc cập nhật dữ liệu sau phục hồi.

Không được tuyên bố “đã xóa khỏi mọi bản sao” khi thực tế bản backup còn chứa dữ liệu trong vòng đời được xác định. Thông báo và quy trình phải phản ánh cách hệ thống vận hành.

### 10.2. Nguy cơ dữ liệu đã xóa tái xuất hiện sau khôi phục

Một người yêu cầu xóa hồ sơ, hệ thống đã xử lý trong kho chính và cache. Một tháng sau xảy ra sự cố, đội vận hành khôi phục dữ liệu từ bản backup được tạo trước thời điểm xóa. Nếu không có quy trình đối soát, hồ sơ cũ có thể **xuất hiện trở lại**.

Biện pháp vận hành là quản lý danh sách hoặc cơ chế ghi nhận các thao tác cần tái áp dụng sau khôi phục, thiết lập bước kiểm tra bắt buộc trước khi phục vụ người dùng và xác nhận rằng downstream không tái nhận dữ liệu đã bị xử lý. Cơ chế ghi nhận cũng có thể chứa dữ liệu cá nhân nên phải **tối thiểu hóa, bảo vệ và có thời hạn phù hợp**.

### 10.3. Bảo mật bản sao lưu không chỉ là mã hóa

Cần xét người có quyền tạo snapshot, sao chép sang môi trường khác, tải về, giải mã, chia sẻ đường dẫn hoặc phục hồi sang dự án mới. Một snapshot được mã hóa nhưng có quyền truy cập hoặc chia sẻ quá rộng vẫn có thể tạo rủi ro.

Nên có phân quyền theo công việc, quy trình phê duyệt trường hợp đặc biệt, kiểm tra quyền định kỳ và ghi nhận hành động quản trị phù hợp. Không dùng snapshot dữ liệu thật làm bộ dữ liệu thử nghiệm mặc định khi có thể dùng dữ liệu giả hoặc dữ liệu đã giảm định danh hợp lý.

## 11. Cache, log, chỉ mục tìm kiếm và tệp xuất: các bản sao dễ bị quên

### 11.1. Cache

Cache có thể nằm tại ứng dụng, Redis, trình duyệt, proxy hoặc CDN. Việc không lưu trường dữ liệu vào database mới không có nghĩa thông tin không tồn tại trong cache.

Ví dụ trang hồ sơ có email, số điện thoại hoặc kết quả học tập không nên vô tình được cache công khai hoặc dùng chung giữa người dùng. Khi người dùng thay đổi/xóa dữ liệu, cần kiểm tra chính sách TTL, invalidation, cache key và việc dữ liệu có được tái tạo từ nguồn cũ hay không.

### 11.2. Nhật ký vận hành

Log phục vụ bảo mật, phát hiện lỗi và kiểm toán; tuy nhiên chúng có thể vô tình chứa dữ liệu cá nhân:

- URL mang email hoặc số điện thoại ở tham số query.
- Nội dung request/response được ghi toàn bộ trong chế độ debug.
- Token xác thực, cookie, mã phiên.
- Ảnh chụp lỗi, thông điệp chứa tên học viên hoặc dữ liệu tư vấn.
- IP, thiết bị và chuỗi hành vi truy cập.

Cần xác định log nào cần thiết cho mục tiêu vận hành, **không ghi trường nhạy cảm không cần**, áp dụng che thông tin khi phù hợp, phân quyền và chính sách hết hạn. Giải pháp “ghi tất cả để tiện điều tra” thường tạo lượng dữ liệu ngoài nhu cầu, kể cả với dữ liệu của trẻ em hoặc nhóm dễ bị tổn thương.

### 11.3. Search index và dữ liệu dẫn xuất

Search index có thể lưu bản sao trường tên, email, nội dung hồ sơ hoặc đoạn trích văn bản để tìm nhanh. Xóa bảng nguồn nhưng quên xóa index có thể khiến kết quả tìm kiếm tiếp tục trả về dữ liệu cũ. Cần rà soát trigger đồng bộ, cập nhật, xóa và quyền truy vấn.

### 11.4. File xuất và thiết bị cá nhân

Tệp CSV, bảng tính và bản PDF thường ít có cơ chế hết hạn tự động như database. Dữ liệu có thể được lưu trong máy nhân viên, thư mục đồng bộ hoặc gửi qua email. Do đó cần quy trình hạn chế xuất, ghi nhận người nhận, vị trí lưu, mục đích và thời hạn xóa phù hợp.

Không nên giả định rằng tệp “chỉ nội bộ” thì không liên quan đến privacy. Việc truy cập hợp lệ về kỹ thuật vẫn cần tuân thủ mục đích và phạm vi xử lý.

## 12. Hạn chế bản sao bằng Privacy by Design

**Privacy by Design** không có nghĩa là cấm nhân bản dữ liệu khi có lý do vận hành hợp lý. Trọng tâm là **mỗi bản sao tồn tại vì một mục đích rõ ràng, giữ lượng thông tin cần thiết, được bảo vệ và có vòng đời quản lý được**.

### 12.1. Câu hỏi trước khi tạo bản sao mới

1. Bản sao có cần thiết để đạt tính năng hoặc yêu cầu phục hồi không?
2. Chỉ cần một số trường, chỉ số tổng hợp, mã tách biệt hay cần bản đầy đủ?
3. Bản sao có thể được tạo theo yêu cầu thay vì lưu dài hạn không?
4. Có thể truy vấn thống kê tại nguồn rồi chỉ truyền kết quả ít định danh hơn không?
5. Những nhóm nào được quyền đọc hoặc trích xuất?
6. Thời hạn lưu, làm mới và xóa được cấu hình từ lúc tạo chưa?
7. Dữ liệu có được chia sẻ qua quốc gia, đối tác hoặc mục đích mới cần đánh giá riêng không?
8. Ai nhận thông báo và chịu trách nhiệm khi nguồn bị sửa, xóa hoặc mục đích kết thúc?

### 12.2. Ví dụ so sánh thiết kế

| Nhu cầu | Cách làm dễ phát sinh bản sao quá mức | Lựa chọn giảm rủi ro |
| --- | --- | --- |
| Báo cáo tỷ lệ học viên hoàn tất khóa học | Sao chép toàn bộ bảng học viên có tên, email và bài làm | Gửi số đếm tổng hợp theo khóa/kỳ khi đáp ứng mục tiêu |
| Gửi thông báo lịch học | Xuất toàn bộ hồ sơ học viên và phụ huynh cho đối tác | Chỉ chuyển kênh liên hệ, nội dung và đối tượng nhận cần thiết |
| Kiểm thử hiệu năng | Clone production chứa hồ sơ thật vào môi trường dev | Dùng dữ liệu tổng hợp/giả lập hoặc kỹ thuật giảm định danh phù hợp |
| Tra cứu tên trong ứng dụng | Xây search index chứa tất cả trường riêng tư | Chỉ đánh chỉ mục trường thực sự cần tìm; kiểm tra quyền theo bản ghi |
| Khôi phục sau sự cố | Giữ snapshot không thời hạn ở nhiều nơi không quản lý | Lịch backup có thời hạn, phân quyền, khôi phục được kiểm thử |
| Phát hiện lỗi | Ghi nguyên request chứa toàn bộ hồ sơ vào log | Log metadata cần thiết, che/bỏ dữ liệu cá nhân không phục vụ chẩn đoán |

### 12.3. Đừng đánh đồng giảm định danh với ẩn danh

Việc thay `email` bằng `student_id` ở kho phân tích có thể giảm việc nhân viên nhìn thấy trực tiếp email, nhưng nếu có bảng ánh xạ hoặc chuỗi hành vi dễ nhận diện thì dữ liệu vẫn có thể liên hệ đến học viên. Cần phân loại đúng, tránh tuyên bố “ẩn danh” khi mới thực hiện bút danh hóa.

## 13. Quyền của chủ thể dữ liệu khi có nhiều bản sao

Tùy pháp luật áp dụng, chủ thể dữ liệu có thể có quyền được thông tin, truy cập, chỉnh sửa, yêu cầu xóa, hạn chế hoặc phản đối xử lý, rút lại đồng ý và các quyền khác theo điều kiện cụ thể.

**Một yêu cầu không chỉ là tác vụ của database chính.** Cần biết các nơi đang xử lý cùng dữ liệu hoặc dữ liệu phát sinh từ nó và cách xử lý yêu cầu trong phạm vi quyền, nghĩa vụ và ngoại lệ áp dụng.

### 13.1. Ví dụ: người dùng sửa email

Người dùng cập nhật email đã xác minh. Việc cần xem xét:

- Cập nhật nguồn chuẩn theo quy trình xác thực phù hợp.
- Cập nhật replica, index, cache và các hệ thống downstream cần email mới.
- Tránh job thông báo gửi tới email cũ sau khi thay đổi.
- Xác định dữ liệu nào ở log hoặc backup được giữ cho mục đích và thời hạn hợp lệ, thay vì sửa tùy tiện vào bản ghi kiểm toán.
- Xác định đối tác nào cần thông tin cập nhật; giới hạn thông báo trong phạm vi phù hợp.

### 13.2. Ví dụ: yêu cầu xóa hồ sơ

Sau khi xác minh người yêu cầu và căn cứ xử lý, cần đánh giá:

1. Dữ liệu nào thuộc phạm vi yêu cầu và dữ liệu nào có căn cứ giữ/ngoại lệ hợp lệ?
2. Kho nào là nguồn chuẩn? Các kho phụ thuộc nào có bản sao hoặc dẫn xuất?
3. Có cơ chế xóa/không dùng ở search, cache, analytics, queue, file export và đối tác không?
4. Backup được quản lý theo vòng đời nào và có nguy cơ dữ liệu tái xuất hiện khi phục hồi không?
5. Bằng chứng nào cho thấy đã xử lý yêu cầu và những phần nào còn phụ thuộc ngoại lệ hoặc thời hạn kỹ thuật hợp lệ?
6. Cần phản hồi cho người dùng nội dung nào theo quy định áp dụng?

Không được **xóa bừa bãi mọi bản ghi** nếu có nghĩa vụ lưu giữ hợp pháp, dữ liệu liên quan nhiều người hoặc yêu cầu cần xác minh. Mặt khác, không thể coi việc ẩn tài khoản trên giao diện là bằng chứng dữ liệu đã được xóa khỏi toàn bộ nơi xử lý.

### 13.3. Quy trình phối hợp

```mermaid
flowchart TD
    A["Tiếp nhận và xác minh yêu cầu"] --> B["Xác định quyền, phạm vi và ngoại lệ"]
    B --> C["Tra danh mục dữ liệu và phụ thuộc"]
    C --> D["Phân công chủ kho chính"]
    C --> E["Phân công chủ replica / phân tích / log / backup"]
    C --> F["Phối hợp với bên nhận ngoài khi cần"]
    D --> G["Thực hiện và xác minh theo từng loại kho"]
    E --> G
    F --> G
    G --> H["Đối soát và phản hồi theo quy định"]
```

Mục tiêu không phải áp đặt mọi yêu cầu đều làm theo một thao tác duy nhất. Mục tiêu là có **bản đồ, người chịu trách nhiệm và khả năng kiểm chứng kết quả** trên nhiều hệ thống.

## 14. Quản lý chia sẻ, nhà cung cấp và chuyển nơi lưu

Khi dữ liệu được gửi cho đơn vị xử lý email, nền tảng phân tích, dịch vụ lưu trữ, đơn vị vận chuyển hoặc đối tác khác, tổ chức cần biết bên nhận **có tạo thêm bản sao ở hệ thống và nhà thầu phụ nào không**, sử dụng cho mục đích gì và giữ trong bao lâu.

Các điểm cần xem xét:

- Phạm vi trường dữ liệu và sự cần thiết đối với dịch vụ nhận.
- Vai trò và trách nhiệm các bên theo hoạt động xử lý.
- Điều kiện sử dụng lại, chuyển tiếp, truy cập từ xa hoặc giao cho nhà thầu phụ.
- Khu vực xử lý/lưu dữ liệu và yêu cầu liên quan đến việc chuyển dữ liệu theo luật áp dụng.
- Quyền truy cập, bảo mật, sao lưu, thời hạn lưu và quy trình xóa/hoàn trả.
- Cơ chế phối hợp khi dữ liệu nguồn thay đổi, có sự cố hoặc phát sinh yêu cầu từ cá nhân.

**Ví dụ:** Nhà cung cấp gửi thông báo cần địa chỉ nhận và nội dung thông báo của từng lượt gửi; họ không mặc nhiên cần toàn bộ kết quả học tập, bản chụp giấy tờ hoặc lịch sử tương tác. Việc ký thỏa thuận bảo mật là một bước quản trị nhưng không tự chứng minh mọi trường đã gửi đều cần thiết.

## 15. Bảo vệ bản sao theo mức rủi ro

Bảo vệ kho chính chưa đủ nếu một bản sao đầy đủ được để ở nơi có quyền truy cập rộng hơn. Cần xác định rủi ro theo **loại dữ liệu, quy mô, mức độ nhận diện, nơi lưu và số người có thể truy cập**.

| Rủi ro | Biện pháp phù hợp cần xem xét |
| --- | --- |
| Đọc dữ liệu cá nhân trái phép | Phân quyền theo vai trò, xác thực mạnh khi phù hợp, kiểm soát tài khoản dịch vụ |
| Truy vấn hoặc xuất hàng loạt | Hạn chế khả năng export, giám sát truy vấn và quyền tạo snapshot |
| Dữ liệu đi qua mạng hoặc lưu không được bảo vệ | Bảo vệ đường truyền, mã hóa và quản lý khóa phù hợp |
| Bản sao ngoài phạm vi quản trị | Danh mục dữ liệu, quy trình phê duyệt tích hợp, kiểm kê export và nơi lưu |
| Log/queue chứa quá nhiều dữ liệu | Giảm payload, che thông tin, cấu hình thời hạn và quyền truy cập |
| Bản cũ vẫn phục vụ sau khi sửa/xóa | Cập nhật và đối soát downstream, TTL, invalidation, cơ chế retry phù hợp |
| Bản sao lưu bị lạm dụng | Giới hạn quyền, chính sách lưu, kiểm soát restore và hành động sau khôi phục |
| Bản sao trong môi trường thử nghiệm | Dữ liệu giả, tổng hợp hoặc giảm định danh; bảo vệ môi trường tương xứng |
| Chia sẻ với đối tác quá phạm vi | Giới hạn trường, mục đích, bên nhận, thời hạn và trách nhiệm xử lý yêu cầu |

Một số kiểm soát phục vụ an ninh thông tin (**security**) và một số phục vụ quyền riêng tư (**privacy**). Ví dụ mã hóa giúp giảm nguy cơ bị đọc trái phép, còn quyết định **không chuyển bảng khách hàng đầy đủ** giải quyết trực tiếp rủi ro thu thập và chia sẻ vượt mức. Cần kết hợp cả hai.

## 16. Khi nào cần đánh giá tác động quyền riêng tư?

Việc tạo bản sao kỹ thuật để đáp ứng yêu cầu sẵn sàng của dịch vụ có thể có rủi ro khác với việc nhân bản toàn bộ hồ sơ khách hàng sang kho phân tích, liên kết nhiều hệ thống và chia sẻ cho bên thứ ba.

Khi thay đổi làm tăng **quy mô, khả năng nhận diện, thời gian giữ, đối tượng truy cập hoặc khả năng liên kết**, cần cân nhắc thực hiện đánh giá tác động quyền riêng tư (PIA) hoặc hình thức tương ứng theo chính sách và quy định áp dụng.

Đặt các câu hỏi:

1. Vì sao phải tạo thêm kho hoặc bản sao? Có phương án xử lý ít dữ liệu hơn không?
2. Bản sao chứa loại dữ liệu gì, có trẻ em hoặc thông tin có thể gây tác động lớn đến cá nhân không?
3. Có trường hoặc kết quả suy luận mà dữ liệu nguồn chưa từng được sử dụng cho mục đích đó không?
4. Ai có thể đọc, nối danh tính, xuất hoặc chuyển tiếp bản sao?
5. Bản sao được lưu ở đâu, đối tác/nhà thầu phụ nào tham gia?
6. Thời hạn và điều kiện xóa có rõ không? Nếu đồng bộ lỗi thì điều gì xảy ra?
7. Khi dữ liệu nguồn được sửa hoặc có yêu cầu quyền, các bản sao được cập nhật thế nào?
8. Nếu backup được khôi phục, có thể làm tái xuất hiện dữ liệu đã xóa không?
9. Có thể đo/kiểm chứng rủi ro đã giảm và phân công người theo dõi sau triển khai không?

Nghĩa vụ cụ thể về **PIA/DPIA**, chuyển dữ liệu, bảo mật, thời hạn lưu và quyền của cá nhân tùy thuộc pháp luật và hoạt động xử lý thực tế. Bài học này cung cấp phương pháp rà soát kỹ thuật và quản trị, không ấn định một thời hạn hoặc ngưỡng pháp lý chung.

## 17. Tình huống thực hành: Nền tảng học tập phát hiện nhiều bản sao

### 17.1. Bối cảnh

Một nền tảng học trực tuyến có các chức năng đăng ký, làm bài, xem tiến độ và nhận thông báo. Đội sản phẩm cho rằng dữ liệu học viên chỉ nằm trong database tài khoản và database bài học. Khi chuẩn bị tính năng đáp ứng yêu cầu xóa, nhóm kỹ thuật phát hiện thêm:

- Một **read replica** dùng cho dashboard quản trị.
- Một **snapshot hằng ngày** giữ theo lịch backup của hạ tầng.
- Một **search index** chứa tên học viên và thông tin lớp.
- Một **warehouse** chứa mã học viên, kết quả và lịch sử hoạt động.
- **Log** có URL chứa email của người dùng.
- Một số **file CSV** từng được gửi cho bộ phận phân tích.
- Một **nhà cung cấp thông báo** nhận email và lịch gửi.

Dữ liệu được bảo vệ khi truyền và database được phân quyền, nhưng chưa có bản đồ đầy đủ các bản sao.

### 17.2. Lập ma trận dữ liệu

| Nơi lưu | Dữ liệu có thể có | Mục đích hợp lý cần xác minh | Việc cần làm |
| --- | --- | --- | --- |
| Database tài khoản | Email, trạng thái, mã tài khoản | Quản lý đăng nhập và liên hệ | Xác định nguồn chuẩn, mục đích, quyền và thời hạn |
| Database bài học | Mã học viên, kết quả, tiến độ | Cung cấp tính năng học | Xác định dữ liệu phụ thuộc và quyền truy cập |
| Read replica | Phần dữ liệu database được nhân bản | Tăng tốc dashboard, sẵn sàng | Xác minh đồng bộ thay đổi, hạn chế quyền đọc |
| Snapshot/backup | Bản lưu theo thời điểm | Khôi phục sự cố | Kiểm tra vòng đời, quyền và quy trình restore |
| Search index | Tên, lớp, mã hồ sơ | Tìm kiếm học viên | Giảm trường, kiểm tra quyền tìm kiếm và xóa chỉ mục |
| Warehouse | Hoạt động, kết quả và mã học viên | Phân tích chất lượng học tập | Xem báo cáo có thể dùng dữ liệu tổng hợp không |
| Log | URL và metadata truy cập | Sửa lỗi, bảo mật | Loại email khỏi URL/log nếu không cần; đặt thời hạn |
| CSV xuất thủ công | Danh sách, chỉ số học tập | Công việc phân tích cụ thể | Kiểm kê vị trí, người nhận, hạn xử lý và xóa khi hết mục đích |
| Đối tác thông báo | Email và nội dung thông báo | Gửi thông tin liên quan tới khóa học | Rà soát trường được chuyển, điều kiện giữ và xóa |

### 17.3. Một yêu cầu xóa đi qua hệ thống thế nào?

Giả sử học viên gửi yêu cầu xóa dữ liệu qua kênh hỗ trợ. Quy trình không nên bắt đầu bằng lệnh xóa toàn bộ bảng. Trước tiên phải xác minh người yêu cầu và các quyền/ngoại lệ áp dụng. Khi phạm vi đã được xác định, danh mục dữ liệu dẫn đến các tác vụ cho chủ kho tài khoản, bài học, search, phân tích, file xuất và đối tác.

Đối với replica, việc xóa phù hợp từ nguồn có thể lan theo cơ chế đồng bộ, nhưng cần kiểm chứng. Với cache và search, có thể cần vô hiệu hóa hoặc xử lý riêng. Với warehouse, phải cập nhật cả bản ghi cá nhân và dữ liệu phát sinh còn liên kết. Với backup, cần áp dụng chính sách vòng đời và kiểm soát restore phù hợp; phải tránh dữ liệu đã xử lý bị phục hồi lại để sử dụng không đúng.

Đội xử lý cần lưu **trạng thái hoàn thành, ngoại lệ, tác vụ còn tồn và cách phản hồi** theo quy trình. Việc xóa khỏi giao diện tài khoản chỉ là một phần của kết quả.

### 17.4. Thiết kế lại để hạn chế bản sao không cần thiết

1. Điều chỉnh ứng dụng để tránh đưa email vào URL và log không cần thiết.
2. Thay báo cáo xuất chi tiết bằng số liệu tổng hợp trong trường hợp mục đích không cần danh tính.
3. Giới hạn trường được lập chỉ mục và quyền tìm kiếm theo vai trò.
4. Gắn chủ sở hữu và chính sách hết hạn cho file xuất, kho phân tích và bản sao lưu.
5. Định nghĩa luồng cập nhật/xóa từ nguồn tới những hệ thống phụ thuộc, có giám sát lỗi.
6. Xem lại thông báo minh bạch và điều kiện chia sẻ với nhà cung cấp thông báo.
7. Đưa việc đánh giá bản sao mới vào quy trình phát hành tính năng và tích hợp đối tác.

**Bài học từ tình huống:** Khám phá kho dữ liệu và bản sao không dừng ở việc tìm file hay bảng. Kết quả phải giúp tổ chức **quyết định loại dữ liệu nào cần tồn tại, tại sao, ở đâu, trong bao lâu và được xử lý thế nào khi điều kiện thay đổi**.

## 18. Quy trình vận hành và trách nhiệm

| Vai trò | Công việc cốt lõi |
| --- | --- |
| **Chủ sở hữu nghiệp vụ/sản phẩm** | Quyết định mục đích, phạm vi dữ liệu cần thiết, thời hạn và giá trị của bản sao |
| **Kiến trúc sư/kỹ sư** | Mô tả hệ thống nguồn, cơ chế đồng bộ, cache, queue, index, lưu/xóa và đối soát |
| **Quản trị dữ liệu/data governance** | Duy trì danh mục, phân loại dữ liệu, bản đồ lineage, chủ sở hữu và trạng thái kiểm chứng |
| **Bộ phận hạ tầng/SRE** | Quản lý replication, backup, restore, môi trường, quyền hạ tầng và tính sẵn sàng |
| **Security** | Đánh giá truy cập, mã hóa, khả năng xuất dữ liệu, giám sát và ứng phó sự cố |
| **Privacy/pháp chế/tuân thủ** | Rà soát mục đích, căn cứ xử lý, minh bạch, quyền chủ thể, đối tác và đánh giá tác động |
| **Vận hành/hỗ trợ** | Tiếp nhận, phân loại và phối hợp yêu cầu; ghi nhận kết quả và phản hồi phù hợp |
| **Nhà cung cấp/đối tác** | Chỉ xử lý trong phạm vi được phép, bảo vệ bản sao và phối hợp xử lý thay đổi, yêu cầu, sự cố |

Cần một **người chịu trách nhiệm theo dõi từ đầu tới cuối** đối với mỗi yêu cầu có nhiều kho tham gia; nếu chỉ giao riêng từng nhóm mà không đối soát kết quả, dễ có bản sao bị bỏ sót.

### 18.1. Những chỉ số có thể theo dõi

Một số chỉ số quản trị hữu ích:

- Tỷ lệ kho và luồng dữ liệu có chủ sở hữu, mục đích và thời hạn đã xác minh.
- Số bản sao thiếu lịch hết hạn hoặc chưa rõ nơi lưu.
- Tỷ lệ luồng tích hợp đối tác đã được kiểm kê.
- Số tác vụ cập nhật/xóa downstream thất bại và thời gian được khắc phục.
- Số bản sao hoặc file xuất không còn mục đích sử dụng được loại bỏ.
- Tỷ lệ kiểm tra khôi phục có bước đối soát dữ liệu đã được xử lý theo yêu cầu.
- Tần suất rà soát danh mục khi thay đổi kiến trúc hoặc nhà cung cấp.

Dùng chỉ số ở mức vận hành/tổng hợp khi đủ phục vụ mục đích; không nên tạo thêm hệ thống theo dõi chi tiết từng cá nhân chỉ để báo cáo hiệu quả quản trị quyền riêng tư.

## 19. Checklist kiểm kê và quản lý kho dữ liệu

- [ ] Đã xác định **kho nghiệp vụ chính** cho từng loại dữ liệu và người chịu trách nhiệm về mục đích xử lý.
- [ ] Đã phân biệt kho chuẩn nghiệp vụ với vai trò primary/standby ở mức cơ sở dữ liệu.
- [ ] Đã kiểm kê replica, snapshot, backup, cache, search index, log, queue, warehouse và file xuất có liên quan.
- [ ] Đã xác định dữ liệu cá nhân trực tiếp, gián tiếp, dữ liệu nhạy cảm và dữ liệu dẫn xuất ở từng điểm.
- [ ] Đã ghi nguồn và đích của mỗi luồng, bao gồm CDC, ETL/ELT, SDK, API và đồng bộ thủ công.
- [ ] Có mục đích rõ ràng và căn cứ xử lý thích hợp cho bản sao và việc sử dụng theo ngữ cảnh.
- [ ] Mỗi nơi lưu có người quản lý kỹ thuật và người chịu trách nhiệm nghiệp vụ được xác định.
- [ ] Đã rà soát quyền đọc, ghi, export, tạo snapshot và quyền của tài khoản dịch vụ.
- [ ] Đã thiết kế biện pháp bảo vệ dữ liệu khi truyền/lưu và giới hạn truy cập phù hợp.
- [ ] Cache, index, log, queue và warehouse có cơ chế cập nhật, hết hạn hoặc xóa được hiểu rõ.
- [ ] Bản sao lưu có thời hạn, quyền truy cập giới hạn và quy trình phục hồi giảm nguy cơ tái xuất hiện dữ liệu đã xóa.
- [ ] File xuất và bản sao ở thiết bị, môi trường thử nghiệm hoặc đối tác có cơ chế kiểm kê và xử lý khi hết mục đích.
- [ ] Có khả năng xác định các bản sao phụ thuộc khi chủ thể dữ liệu yêu cầu sửa, truy cập hoặc xóa theo phạm vi quyền áp dụng.
- [ ] Có cơ chế ghi nhận và kiểm chứng kết quả xử lý nhiều nơi, bao gồm các tác vụ lỗi.
- [ ] Đã xem xét phương án giảm bản sao, bỏ trường không cần thiết hoặc chỉ chia sẻ thống kê tổng hợp.
- [ ] Đã đánh giá tác động quyền riêng tư khi thêm kho, chuyển nơi lưu, tăng khả năng kết hợp dữ liệu hoặc mở rộng chia sẻ.
- [ ] Danh mục có ngày rà soát và được cập nhật khi sản phẩm, hệ thống hoặc bên nhận thay đổi.

## 20. Những hiểu lầm thường gặp

**“Dữ liệu của chúng ta chỉ nằm trong database chính.”** Chưa chắc. Replication, log, cache, backup, search, phân tích, file xuất và nhà cung cấp có thể giữ dữ liệu hoặc bản sao liên quan đến cá nhân.

**“Read replica là backup nên không cần cơ chế sao lưu riêng.”** Sai về mặt kiến trúc phổ biến: replica có thể nhận cả thao tác ghi lỗi/xóa nhầm và không thay thế kế hoạch phục hồi theo thời điểm.

**“Đã xóa ở bảng `users` tức là xóa xong.”** Chưa đủ. Cần rà soát những nơi nhận, bản dẫn xuất, cache, index, backup, file xuất và đối tác trong phạm vi nghĩa vụ áp dụng.

**“Mã khách hàng không phải dữ liệu cá nhân vì không chứa họ tên.”** Sai nếu mã có thể tra về danh tính hoặc kết hợp với dữ liệu khác để xác định người.

**“Backup phải được giữ vĩnh viễn để an toàn.”** Không đúng như một nguyên tắc chung. Thời hạn lưu backup cần dựa trên nhu cầu phục hồi, nghĩa vụ phù hợp và quản trị rủi ro.

**“Chỉ cần mã hóa bản sao là có thể giữ bao lâu cũng được.”** Sai. Mã hóa giải quyết một phần rủi ro an toàn thông tin, không thay cho giới hạn mục đích, tối thiểu hóa và thời hạn lưu.

**“Log là dữ liệu kỹ thuật nên không liên quan quyền riêng tư.”** Sai. Log có thể chứa email, IP, token, thông tin thiết bị và nội dung có khả năng nhận diện người.

**“Tệp xuất nội bộ sẽ được quản lý giống database.”** Không thể mặc định. File tải về có thể nằm ở nhiều thiết bị hoặc thư mục mà không có cơ chế xóa tự động.

**“Có sơ đồ hạ tầng thì đã có bản đồ privacy.”** Chưa đủ. Cần ghép kiến trúc với mục đích, loại dữ liệu, quyền truy cập, thời hạn, bên nhận và cách thực hiện quyền cá nhân.

**“Sao chép dữ liệu vào kho phân tích là không có rủi ro vì chỉ sử dụng nội bộ.”** Sai. Việc kết hợp dữ liệu, quyền xem quá rộng hoặc lưu quá lâu vẫn có thể gây tác động tới cá nhân dù không có tấn công mạng.

## 21. Câu hỏi tự kiểm tra

1. Vì sao cần phân biệt **system of record** với máy chủ database đang giữ vai trò primary?
2. Nêu ít nhất sáu nơi dữ liệu cá nhân có thể tồn tại ngoài bảng nghiệp vụ ban đầu.
3. Replica và backup khác nhau ở mục đích và cơ chế cập nhật thế nào? Vì sao chỉ có replica không bảo đảm phục hồi xóa nhầm?
4. Hệ thống đã xóa email ở database chính nhưng search index vẫn tìm ra hồ sơ cũ. Thiếu kiểm soát gì?
5. Một kho phân tích chỉ có `student_id` và điểm bài làm. Vì sao chưa thể tuyên bố dữ liệu đã ẩn danh?
6. Khi có yêu cầu xóa hợp lệ, vì sao cần xem xét cả cache, queue, log, file xuất và đối tác?
7. Một backup cũ được phục hồi và làm tái xuất hiện hồ sơ đã xóa. Quy trình vận hành nào có thể phòng ngừa?
8. Vì sao cần đưa mục đích, chủ sở hữu và thời hạn lưu vào danh mục dữ liệu, ngoài tên bảng và đường dẫn kỹ thuật?
9. Nếu báo cáo chỉ cần tổng số học viên hoàn thành bài, cách nào giảm số bản sao mức cá nhân?
10. Khi tích hợp nhà cung cấp gửi thông báo, những câu hỏi nào cần hỏi về dữ liệu được chuyển, bản sao, bên nhận tiếp và thời hạn?

**Gợi ý trả lời:**

1. System of record là trách nhiệm logic/nghiệp vụ về giá trị chuẩn; primary là vai trò kỹ thuật có thể chuyển đổi khi failover.
2. Read replica, backup, snapshot, cache, search index, warehouse, queue, log, file xuất, thiết bị hoặc kho của đối tác.
3. Replica thường theo trạng thái nguồn nên có thể nhân cả lỗi/xóa; backup hỗ trợ khôi phục trạng thái ở thời điểm hoặc chuỗi phục hồi.
4. Thiếu đồng bộ thao tác xóa/cập nhật và kiểm chứng index phụ thuộc.
5. `student_id` có thể liên kết lại với tài khoản và điểm số là thông tin về một người.
6. Chúng có thể còn giữ bản sao hoặc thông tin dẫn xuất; yêu cầu cần được xử lý theo phạm vi và ngoại lệ áp dụng trên toàn chuỗi.
7. Có lịch hết hạn, kiểm soát restore và cơ chế đối soát/tái áp dụng thay đổi, xóa hợp lệ sau khi khôi phục.
8. Để quyết định vì sao bản sao tồn tại, ai chịu trách nhiệm, khi nào hết hạn và xử lý quyền ra sao.
9. Tính tổng hợp tại nguồn và chỉ truyền số đếm cần thiết; kiểm tra nguy cơ tiết lộ từ nhóm quá nhỏ.
10. Trường tối thiểu, mục đích, khu vực lưu, người có quyền, nhà thầu phụ, thời hạn và phối hợp khi sửa/xóa/sự cố.

## 22. Ghi nhớ

- **Kho chính** giữ trạng thái nghiệp vụ có thẩm quyền; **bản sao** có nhiều loại, phục vụ đọc, phục hồi, phân tích, tìm kiếm, log hoặc tích hợp. Cần biết vai trò và trách nhiệm của từng loại.
- **Một bản sao vẫn có thể là dữ liệu cá nhân** dù đã được mã hóa, bút danh hóa, bỏ họ tên hoặc chỉ còn một phần hồ sơ.
- **Bản đồ dữ liệu** cần nối mục đích xử lý với luồng logic và nơi lưu thực tế: nguồn → bản sao → dữ liệu dẫn xuất → bên nhận → vòng đời.
- **Privacy by Design** ưu tiên không tạo bản sao không cần thiết, chỉ chuyển trường tối thiểu, hạn chế người truy cập và gắn thời hạn/xóa từ khi thiết kế.
- **Quyền của chủ thể dữ liệu và chính sách lưu giữ** phải được xem xét trên toàn chuỗi phụ thuộc; đặc biệt chú ý độ trễ đồng bộ, backup, cache, log, file xuất và đối tác.
- Một kho dữ liệu được quản trị tốt phải trả lời được: **“Dữ liệu này ở đâu, vì sao có ở đó, ai được sử dụng, đến khi nào và điều gì xảy ra khi nguồn thay đổi hoặc cá nhân thực hiện quyền?”**
