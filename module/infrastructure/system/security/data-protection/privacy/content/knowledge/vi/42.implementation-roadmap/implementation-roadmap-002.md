# Từ mục đích đến dữ liệu tối thiểu

Một sản phẩm thường bắt đầu bằng một nhu cầu hợp lý: giúp khách hàng đặt hàng nhanh hơn, hỗ trợ nhân viên xử lý yêu cầu hoặc cải thiện chất lượng dịch vụ. Sau vài vòng phát triển, biểu mẫu có thêm trường mới, ứng dụng tích hợp SDK, dữ liệu được chuyển sang kho phân tích và nhiều nhóm dùng lại cùng một hồ sơ. Dần dần, tổ chức có thể không còn trả lời chính xác vì sao từng trường được thu, ai cần dùng, dữ liệu được chia sẻ ở đâu và khi nào có thể xóa.

**Từ mục đích đến dữ liệu tối thiểu** là cách triển khai nguyên tắc giới hạn mục đích và giảm thiểu dữ liệu theo một trình tự có thể quản trị: xác định kết quả cần đạt, mô tả hoạt động xử lý, chọn dữ liệu thật sự cần, kiểm tra phương án ít xâm phạm hơn, triển khai kiểm soát và xác minh hành vi thực tế. Mục tiêu là để mỗi trường dữ liệu cá nhân có lý do rõ ràng, phạm vi sử dụng phù hợp và thời hạn tồn tại có kiểm soát.

Trong chương **Tổng kết và lộ trình áp dụng** của học phần **Bảo vệ dữ liệu và quyền riêng tư**, lộ trình này kết nối Privacy by Design với các chủ đề đã học: xác định mục đích, giảm thu thập, minh bạch, quyền của chủ thể dữ liệu, chia sẻ, lưu giữ và xóa, quản lý nhà cung cấp, đánh giá tác động quyền riêng tư và kiểm toán. Bảo vệ quyền riêng tư không phải một bước rà soát cuối dự án; nó là chuỗi quyết định xuyên suốt từ ý tưởng đến vận hành và ngừng xử lý.

Sau bài học, người học có thể:

1. Chuyển nhu cầu nghiệp vụ thành mục đích xử lý cụ thể, có thể kiểm tra.
2. Lập bản đồ dữ liệu, luồng xử lý, chủ thể, hệ thống, bên nhận và owner.
3. Đánh giá tính cần thiết, tương xứng và các phương án ít dữ liệu hơn.
4. Xây dựng quy tắc thu thập tối thiểu, giới hạn sử dụng, lưu giữ và xóa.
5. Lập kế hoạch triển khai theo giai đoạn, phân công trách nhiệm, KPI và điều kiện kiểm chứng.

## 1. Bắt đầu từ kết quả cần đạt, không bắt đầu từ biểu mẫu

Khi một nhóm đề xuất thu thập trường dữ liệu mới, câu hỏi đầu tiên không nên là “thêm trường này vào database ở đâu?”. Hãy hỏi **vấn đề nào cần giải quyết, ai hưởng lợi, kết quả nào chứng minh vấn đề đã được giải quyết và dữ liệu có vai trò gì trong kết quả đó**.

Một mục đích đủ rõ cần:

- Mô tả hành động xử lý và kết quả cụ thể.
- Xác định nhóm chủ thể dữ liệu và bối cảnh sử dụng.
- Phân biệt mục đích chính với mục đích phụ/tùy chọn.
- Nêu hệ thống, bên nhận và tác vụ liên quan.
- Có owner chịu trách nhiệm, phiên bản và thời điểm xem lại.
- Được đối chiếu với điều kiện/căn cứ xử lý, thông báo và yêu cầu pháp lý áp dụng.

### Viết lại mục đích từ chung chung thành cụ thể

| Cách diễn đạt chưa đủ rõ | Mục đích cụ thể hơn | Câu hỏi tiếp theo |
|---|---|---|
| “Cải thiện trải nghiệm” | “Đo thời gian tải trang và mã lỗi theo phiên bản ứng dụng để phát hiện lỗi làm gián đoạn thao tác đặt hàng.” | Có cần ID thiết bị ổn định hay chỉ mã phiên tạm thời? |
| “Phục vụ khách hàng” | “Dùng mã đơn và thông tin liên hệ cần thiết để phản hồi yêu cầu hỗ trợ do khách hàng gửi.” | Có cần lưu toàn bộ lịch sử hội thoại không? |
| “Phân tích hành vi” | “Đếm tỷ lệ hoàn tất bước thanh toán theo phiên để tìm điểm gây lỗi.” | Có thể dùng số liệu tổng hợp thay nội dung truy vấn hoặc định danh không? |
| “Bảo đảm an toàn” | “Phát hiện đăng nhập bất thường bằng thời điểm, trạng thái xác thực và tín hiệu thiết bị đã giảm khả năng nhận dạng.” | Những trường nào thực sự cần cho phát hiện và điều tra? |
| “Cá nhân hóa” | “Sắp xếp nội dung theo danh mục người dùng chủ động chọn trong cài đặt.” | Có cần suy luận sở thích từ toàn bộ lịch sử không? |

Một câu mục đích cụ thể không tự làm hoạt động xử lý hợp pháp. Tổ chức còn phải xác định căn cứ/điều kiện xử lý theo pháp luật áp dụng, mức độ cần thiết, sự tương xứng, quyền của cá nhân và các hạn chế khác.

### Tách mục đích khi một dữ liệu được dùng nhiều cách

Email có thể được dùng để đăng nhập, gửi biên nhận, xử lý hỗ trợ và tiếp thị. Đừng gộp tất cả vào mục đích “quản lý tài khoản”. Tách các hoạt động khi chúng khác về người nhận, điều kiện xử lý, lựa chọn, retention hoặc tác động.

Việc tách giúp tổ chức biết lựa chọn nào cần được quản lý riêng, consumer nào được nhận dữ liệu, khi nào một luồng phải dừng và thông báo nào cần cập nhật. Nó cũng ngăn mục đích phụ âm thầm mở rộng chỉ vì dữ liệu đã có sẵn.

## 2. Lập bản đồ dữ liệu trước khi quyết định thu thập

Một quyết định giảm dữ liệu chỉ đáng tin nếu tổ chức biết dữ liệu đi qua những đâu. Bản đồ cần bao gồm cả nguồn, xử lý trung gian, bản sao, đầu ra và bên nhận.

### Các câu hỏi để kiểm kê

| Chiều kiểm kê | Câu hỏi |
|---|---|
| Chủ thể | Dữ liệu của khách hàng, nhân viên, trẻ em, ứng viên hay người liên hệ? |
| Nguồn | Cá nhân cung cấp, thiết bị tự sinh, hệ thống nội bộ hay bên thứ ba? |
| Loại dữ liệu | Định danh, liên hệ, vị trí, giao dịch, nội dung tự do, dữ liệu nhạy cảm hay suy luận? |
| Hoạt động | Thu, ghi, đọc, phân tích, chia sẻ, hiển thị, suy luận, xuất, lưu hoặc xóa? |
| Hệ thống | Web/mobile, API, microservice, database, event queue, cache, log, backup? |
| Bên nhận | Nhóm nội bộ, SDK, đối tác, cloud, nhà cung cấp, bên xử lý phụ? |
| Mục đích | Mỗi trường được dùng ở bước nào và để đạt kết quả gì? |
| Vòng đời | Dữ liệu bắt đầu được lưu khi nào, hết hạn lúc nào, xóa ở đâu? |
| Trách nhiệm | Owner, người phê duyệt, người vận hành và đầu mối xử lý quyền? |

Không chỉ xem data catalog hoặc sơ đồ được khai báo. Cần đối chiếu schema, API request/response, SDK, cấu hình, luồng mạng trên môi trường thử, báo cáo, file export và quy trình thủ công. Những bản sao ở bảng tính, notebook, support tool hoặc log thường không xuất hiện trong sơ đồ kiến trúc ban đầu.

### Sơ đồ luồng dữ liệu minh họa

```mermaid
flowchart LR
    A[Người dùng] --> B[Web / Mobile]
    B --> C[API Gateway]
    C --> D[Profile / Order Service]
    D --> E[(Database)]
    D --> F[Event Queue]
    F --> G[Analytics]
    D --> H[Nhà cung cấp giao hàng]
    E --> I[Backup]
    G --> J[Dashboard]
    K[Privacy policy / purpose registry] --> C
    K --> F
    K --> H
```

Sơ đồ chỉ mang tính minh họa. Bản đồ thực tế phải thể hiện loại dữ liệu, mục đích, vùng xử lý, quyền truy cập và bản sao ở mỗi mũi tên. Nếu chưa biết dữ liệu được gửi tới đâu, không thể kết luận đã giảm thu thập chỉ dựa trên form đầu vào.

## 3. Phân loại và đánh giá mức độ nhạy cảm

Mục đích và trường dữ liệu phải được đánh giá theo **ngữ cảnh**, không chỉ tên cột.

| Nhóm | Ví dụ | Điều cần lưu ý |
|---|---|---|
| Định danh trực tiếp | Họ tên, email, số điện thoại, số giấy tờ | Có thể nhận dạng người ngay hoặc qua tài khoản. |
| Định danh gián tiếp | Ngày giờ, địa chỉ, vị trí, nghề, tổ chức, mã thiết bị | Kết hợp dữ liệu khác có thể nhận dạng. |
| Nội dung tự do | Hội thoại, ghi chú, ảnh, file đính kèm | Có thể chứa thông tin ngoài dự kiến, của cả người thứ ba. |
| Dữ liệu nhạy cảm | Sức khỏe, sinh trắc, tài chính hoặc nhóm được bảo vệ theo luật áp dụng | Cần kiểm soát bổ sung và đánh giá rủi ro sâu hơn. |
| Dữ liệu trẻ em | Hồ sơ học tập, hành vi, vị trí, thông tin gia đình | Xem xét lợi ích tốt nhất, cách thông báo, đại diện và điều kiện pháp lý. |
| Dữ liệu suy luận | Sở thích, điểm rủi ro, khả năng, cảm xúc hoặc dự đoán | Có thể tác động tới cá nhân dù không được cung cấp trực tiếp. |
| Bí mật xác thực | Mật khẩu, token, khóa API, OTP | Không thu hoặc ghi log như dữ liệu hồ sơ thông thường. |

Một vài trường có vẻ ít nhạy cảm, như khu vực rộng và thời gian đăng nhập, khi ghép với lịch sử hoạt động có thể tạo hồ sơ rất chi tiết. Cần kiểm tra tổ hợp, tính hiếm, khả năng liên kết và hậu quả khi bị lộ hoặc sử dụng sai.

## 4. Áp dụng kiểm tra tính cần thiết

Sau khi biết mục đích và luồng dữ liệu, hãy đánh giá từng trường theo nguyên tắc: **nếu bỏ trường này, kết quả cần đạt có còn thực hiện được với chất lượng chấp nhận được không?**

Một quy trình có thể dùng:

1. Xác định chức năng hoặc quyết định cụ thể cần dữ liệu.
2. Chỉ ra dữ liệu/đặc trưng đang được dùng ở bước nào.
3. Nêu lý do dữ liệu đó đóng góp cần thiết cho kết quả.
4. So sánh với cách ít dữ liệu hơn hoặc không xử lý dữ liệu cá nhân.
5. Thử phương án thay thế bằng dữ liệu giả lập, tổng hợp hoặc giảm chi tiết.
6. Ghi kết quả, giới hạn và người phê duyệt.

### Ma trận đánh giá trường dữ liệu

| Trường | Nhu cầu được nêu | Phương án giảm | Quyết định minh họa |
|---|---|---|---|
| Email | Xác nhận đơn và liên hệ khi giao hàng có vấn đề | Tách email giao dịch/tiếp thị; chỉ gửi cho dịch vụ cần | Giữ cho mục đích giao dịch; marketing quản lý riêng. |
| Địa chỉ giao hàng | Tính phí và giao đơn | Chỉ dùng địa chỉ của đơn hiện tại; không chia sẻ lịch sử toàn bộ | Giữ ở dịch vụ đơn hàng, giới hạn consumer. |
| GPS chính xác liên tục | Gợi ý cửa hàng gần | Vị trí gần đúng, xử lý tại thiết bị hoặc nhập khu vực thủ công | Không thu liên tục nếu không cần. |
| Ngày sinh đầy đủ | Kiểm soát ngưỡng tuổi ở tính năng có yêu cầu | Token/nhãn kết quả xác minh tuổi hoặc nhóm tuổi phù hợp | Chọn giải pháp ít chi tiết nếu đáp ứng. |
| Ghi chú hỗ trợ tự do | Hiểu vấn đề của khách hàng | Mã loại vấn đề, nội dung đã giảm dữ liệu, giới hạn quyền | Không đưa nguyên văn vào analytics nếu không cần. |
| Device ID ổn định | Đếm lỗi ứng dụng | Mã phiên tạm thời hoặc thống kê tổng hợp | Loại định danh bền vững nếu không chứng minh được cần thiết. |

Không phải lúc nào bỏ trường cũng đúng; cần xét yêu cầu dịch vụ, nghĩa vụ lưu giữ hoặc kiểm soát an toàn. Nhưng quyết định giữ phải có lý do cụ thể, giới hạn và kỳ xem lại, không phải “có thể hữu ích sau này”.

## 5. So sánh phương án ít dữ liệu hơn

Đối với mỗi trường, xem xét nhiều lựa chọn thay vì chỉ có hai trạng thái “thu” hoặc “không thu”.

| Cấp độ | Phương án | Ví dụ |
|---|---|---|
| 1 | Không thu | Không lấy ngày sinh nếu chức năng không cần tuổi. |
| 2 | Người dùng tự cung cấp có chọn lọc | Cho nhập khu vực thay vì bật GPS. |
| 3 | Giảm độ chi tiết | Dùng nhóm tuổi hoặc vùng địa lý rộng. |
| 4 | Giảm thời gian/phạm vi | Chỉ xử lý trong phiên hoặc đơn hàng đang hoạt động. |
| 5 | Tách/giả danh | Thay ID trực tiếp bằng token, khóa liên kết giữ riêng. |
| 6 | Tổng hợp | Chỉ truyền số lượng lỗi theo phiên bản ứng dụng. |
| 7 | Xử lý tại nguồn/thiết bị | Tính toán cục bộ, chỉ gửi kết quả cần thiết. |
| 8 | Kiểm soát tăng cường | Phân quyền, mã hóa, audit, hạn chế export và xóa có kiểm chứng. |

Các biện pháp ở cấp cao không thay thế việc xem xét bỏ dữ liệu. Mã hóa một trường không cần thiết không làm cho việc thu thập nó trở nên cần thiết; giả danh cũng không tự biến dữ liệu cá nhân thành dữ liệu vô danh.

### Chấm điểm phương án

Có thể dùng ma trận định tính:

| Tiêu chí | Câu hỏi |
|---|---|
| Giá trị nghiệp vụ | Phương án có đáp ứng kết quả cần đạt không? |
| Lượng dữ liệu | Cần bao nhiêu trường, độ chi tiết và khoảng thời gian? |
| Tác động cá nhân | Có thể tạo hậu quả nào khi sử dụng sai hoặc lộ? |
| Khả năng giải thích | Có thể nói rõ với người dùng dữ liệu được dùng ra sao không? |
| Vận hành | Có thể thực thi quyền, retention và xóa trong mọi bản sao không? |
| Chi phí/độ phức tạp | Có cần công nghệ hoặc quy trình không tương xứng không? |

Không để tổng điểm tự động quyết định tính hợp pháp. Nếu phương án có tác động cao, dữ liệu nhạy cảm hoặc chủ thể dễ bị tổn thương, phải xem xét đánh giá tác động, tham vấn và phê duyệt theo yêu cầu áp dụng.

## 6. Chuyển quyết định thành quy tắc dữ liệu tối thiểu

Sau khi chọn phương án, cần biến nó thành **quy tắc mà kỹ sư, chủ dữ liệu và nhà cung cấp có thể thực thi**.

### Data contract tối thiểu

Mỗi hoạt động xử lý có thể ghi:

- Use ID và owner.
- Mục đích cụ thể và phiên bản phê duyệt.
- Trường/nhóm dữ liệu được phép thu hoặc nhận.
- Trường bị cấm hoặc không cần thiết.
- Chủ thể và nguồn dữ liệu.
- Consumer/bên nhận và mục đích của bên nhận.
- Thời hạn hoặc điều kiện lưu giữ.
- Điều kiện xử lý và tham chiếu thông báo phù hợp.
- Kiểm soát truy cập, logging, chia sẻ và xóa.
- Bằng chứng kiểm thử và ngày xác minh gần nhất.

Ví dụ metadata:

```yaml
use_id: USE-ORDER-014
name: order_delivery_contact
owner: order_service_owner
purpose: coordinate_delivery_for_active_order
data_subjects:
  - customer
allowed_fields:
  - order_id
  - delivery_name
  - delivery_address
  - delivery_phone
excluded_fields:
  - marketing_profile
  - support_internal_notes
  - unrelated_order_history
consumer:
  - order_service
  - approved_delivery_provider
retention_ref: ORDER-RET-02
notice_ref: PRIVACY-NOTICE-CHECKOUT
approval_ref: PRIVACY-REVIEW-014
verification_status: approved
```

Đây là định dạng minh họa do tổ chức tự thiết kế, không phải chuẩn pháp lý. Trạng thái approved chỉ có ý nghĩa nếu được gắn với người phê duyệt, phiên bản, điều kiện xử lý và bằng chứng thực tế.

### Thực thi qua API và schema

Một quy tắc tốt cần được kiểm tra ở nhiều lớp:

1. Form hoặc SDK chỉ yêu cầu trường cần.
2. API validation từ chối trường không được phép.
3. Service layer chỉ truy vấn field allowlist.
4. Event chỉ phát dữ liệu cần cho consumer đã duyệt.
5. Vendor integration giới hạn payload và quyền.
6. Log/trace tránh ghi payload nhạy cảm.
7. Retention job xử lý dữ liệu đúng thời điểm.

Không dựa vào frontend để bảo vệ dữ liệu. Client có thể bị sửa; backend và pipeline phải thực thi chính sách ở phía tin cậy.

## 7. Quản lý mục đích và thay đổi trong vòng đời

Mục đích có thể thay đổi khi sản phẩm bổ sung tính năng, kết nối vendor, chuyển môi trường hoặc kết hợp dữ liệu. Mỗi thay đổi cần một cổng review tương ứng.

### Trường hợp kích hoạt review

- Thêm trường vào form, API, event hoặc bảng dữ liệu.
- Dùng dữ liệu cũ cho analytics, AI/ML, marketing hoặc quyết định mới.
- Thêm SDK, nhà cung cấp, bên xử lý phụ hoặc quốc gia xử lý.
- Thay thời hạn lưu hoặc bổ sung bản sao lưu.
- Dùng dữ liệu suy luận, ghép nhiều nguồn hoặc mở rộng nhóm chủ thể.
- Có khiếu nại, yêu cầu quyền, sự cố hoặc phát hiện audit cho thấy thực tế khác tài liệu.

### Quy trình change review

```mermaid
flowchart TD
    A[Đề xuất thay đổi] --> B[So sánh mục đích và data map hiện tại]
    B --> C{Có dữ liệu cá nhân mới hoặc mục đích mới?}
    C -- Không --> D[Ghi quyết định và kiểm tra tác động phụ]
    C -- Có --> E[Đánh giá tính cần thiết và điều kiện xử lý]
    E --> F[Giảm trường / giới hạn bên nhận]
    F --> G[PIA/DPIA và tham vấn nếu cần]
    G --> H[Cập nhật notice, contract, policy]
    H --> I[Kiểm thử và phê duyệt]
    I --> J[Phát hành và giám sát]
    D --> J
```

Một thay đổi được duyệt trong backlog không đồng nghĩa được phép triển khai ngay. Cần xác định điều kiện trước phát hành và kiểm chứng hành vi runtime.

## 8. Kết nối với minh bạch và quyền của chủ thể dữ liệu

Khi mục đích và tập dữ liệu đã rõ, tổ chức mới có thể giải thích chính xác:

- Dữ liệu nào được thu và từ nguồn nào.
- Vì sao dữ liệu cần thiết cho hoạt động cụ thể.
- Bên nào nhận dữ liệu và vai trò của họ.
- Dữ liệu được giữ trong bao lâu hoặc theo tiêu chí nào.
- Lựa chọn nào tùy chọn, cách thay đổi và hệ quả.
- Cách yêu cầu truy cập, sửa, xóa, phản đối hoặc quyền khác khi áp dụng.

Thông báo phải phản ánh thực tế. Nếu API đã bỏ GPS liên tục nhưng SDK vẫn nhận tọa độ, nội dung minh bạch vẫn sai. Ngược lại, thông báo nói rõ mục đích không làm cho việc thu vượt mức trở nên chấp nhận được.

### Kiểm tra quyền dữ liệu từ đầu đến cuối

| Quyền/yêu cầu | Kiểm soát liên quan đến tối thiểu hóa |
|---|---|
| Truy cập | Xác định dữ liệu nào thuộc phạm vi và loại thông tin của người khác/bí mật hợp lệ. |
| Sửa | Xác định nguồn chính, cập nhật các bản sao hoặc xử lý sự khác biệt có kiểm soát. |
| Xóa | Map raw data, feature, cache, vector, backup và vendor; xử lý ngoại lệ hợp lệ. |
| Phản đối/rút lựa chọn khi áp dụng | Ngừng mục đích tương ứng ở API, queue, chiến dịch và consumer. |
| Hạn chế xử lý khi áp dụng | Đánh dấu trạng thái, chặn downstream và giữ bằng chứng. |

Không phải mọi yêu cầu đều dẫn đến xóa tất cả dữ liệu. Cần đánh giá quyền, ngoại lệ và thời hạn theo pháp luật áp dụng, sau đó giải thích kết quả phù hợp cho cá nhân.

## 9. Lưu giữ và xóa là một phần của tối thiểu hóa

Dữ liệu thu ít nhưng giữ vô thời hạn vẫn tạo rủi ro. Mỗi use unit cần sự kiện bắt đầu tính thời hạn, thời điểm/điều kiện kết thúc, owner và phương pháp xử lý.

### Ví dụ lịch retention

| Dữ liệu | Sự kiện kích hoạt | Xử lý khi hết hạn |
|---|---|---|
| Địa chỉ giao hàng gắn với đơn đang hoạt động | Đơn hoàn tất và hết nhu cầu vận hành | Xóa hoặc giới hạn lưu theo nghĩa vụ giao dịch áp dụng. |
| Mã phiên phân tích lỗi | Kết thúc kỳ phân tích được duyệt | Xóa/ẩn danh hóa theo chính sách. |
| Ticket hỗ trợ | Đóng ticket và hết thời hạn cần xử lý | Xóa, giảm dữ liệu hoặc lưu phần bắt buộc theo quy định. |
| Consent/preference evidence | Hết mục đích chứng minh hoặc hết thời hạn áp dụng | Xử lý theo chính sách chứng cứ và nghĩa vụ. |
| Audit log | Kết thúc thời hạn an ninh/giải trình được duyệt | Xóa an toàn hoặc giảm khả năng nhận dạng phù hợp. |

Thời hạn trong bảng là mô tả loại sự kiện, **không đưa ra số ngày áp dụng chung**. Phải xác định theo mục đích, yêu cầu luật, hợp đồng và chính sách có hiệu lực. Ngoại lệ lưu giữ cần có căn cứ, dữ liệu tối thiểu, quyền truy cập và ngày xem lại.

### Xóa phải theo lineage

```mermaid
flowchart LR
    A[Hồ sơ nguồn] --> B[API / Event]
    B --> C[Cache / Search]
    B --> D[Warehouse]
    D --> E[Dashboard / Export]
    B --> F[Vendor]
    A --> G[Backup]
    X[Yêu cầu xóa hợp lệ] --> A
    X --> C
    X --> D
    X --> E
    X --> F
    X --> G
```

Một yêu cầu xóa không thể được đánh dấu hoàn tất chỉ vì bản ghi đã biến mất khỏi màn hình hồ sơ. Cần kiểm tra các bản sao, backup, bên xử lý và khả năng dữ liệu được tạo lại. Nếu có ngoại lệ, phải ghi rõ vì sao giữ, giữ gì, trong bao lâu và ai được phép dùng.

## 10. Vai trò và trách nhiệm triển khai

| Vai trò | Trách nhiệm |
|---|---|
| Product/Business Owner | Xác định kết quả, mục đích, trường cần và chấp nhận đánh đổi có căn cứ. |
| Data Owner/Steward | Duy trì catalog, phân loại, lineage và chất lượng metadata. |
| Engineering/Architecture | Thiết kế field allowlist, API, event, pipeline, retention và xóa. |
| Privacy/DPO nếu có | Định nghĩa tiêu chí, xem xét quyền, tác động và giám sát quy trình. |
| Legal/Compliance | Xác định yêu cầu pháp lý, hợp đồng và thủ tục áp dụng. |
| Security/IAM | Kiểm soát truy cập, bảo vệ hệ thống, log và quản lý bí mật. |
| Procurement/Vendor Owner | Quản lý nhà cung cấp, mục đích nhận, hợp đồng và bằng chứng xóa. |
| Support/Operations | Phản ánh tác động thực tế, vận hành quyền chủ thể và xử lý ngoại lệ. |
| Internal Audit/Risk | Kiểm chứng thiết kế và hiệu lực vận hành độc lập phù hợp. |
| Lãnh đạo có thẩm quyền | Cung cấp nguồn lực, quyết định ưu tiên và xử lý rủi ro còn lại. |

Một người có thể kiêm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng cần phân biệt người đề xuất, người phê duyệt và người kiểm chứng khi rủi ro đòi hỏi độc lập.

## 11. Lộ trình triển khai theo giai đoạn

Không cần thay đổi tất cả hệ thống cùng lúc. Hãy chọn phạm vi có giá trị và rủi ro cao, tạo phương pháp đo được, sau đó mở rộng.

| Giai đoạn | Công việc chính | Đầu ra cần có | Điều kiện chuyển bước |
|---|---|---|---|
| **0. Khởi động** | Chốt sponsor, phạm vi, nhóm chủ thể, mục tiêu và tiêu chí ưu tiên. | Charter, owner, nguyên tắc, lịch và nguồn lực. | Có người chịu trách nhiệm và phạm vi rõ. |
| **1. Khám phá** | Kiểm kê mục đích, trường dữ liệu, hệ thống, API, SDK và vendor. | Data map, purpose register, danh sách khoảng trống. | Xác định được luồng đang hoạt động và mẫu số ban đầu. |
| **2. Đánh giá** | Xem tính cần thiết, tương xứng, tác động và phương án ít dữ liệu hơn. | Risk register, decision log, PIA/DPIA khi cần. | Mỗi trường trọng yếu có quyết định và owner. |
| **3. Thiết kế** | Viết data contract, schema, policy, notice, retention và quyền. | Kiến trúc mục tiêu, backlog kiểm soát, test plan. | Control và communicate khớp với mục đích. |
| **4. Thí điểm** | Triển khai ở một sản phẩm/luồng có đại diện, chạy test và đo KPI. | Kết quả pilot, lỗi, bằng chứng, bài học. | Kiểm soát chính có hiệu lực và rủi ro còn lại được xử lý. |
| **5. Mở rộng** | Chuẩn hóa mẫu, tích hợp SDLC, vendor review và dashboard. | Quy trình tổ chức, catalog bao phủ rộng, training. | Các nhóm có thể duy trì mà không phụ thuộc một cá nhân. |
| **6. Duy trì** | Giám sát thay đổi, audit, xử lý quyền, retention và cải tiến. | KPI theo kỳ, finding, remediation và quyết định cập nhật. | Có vòng phản hồi liên tục và chủ việc rõ. |

### Ví dụ phân bổ 90 ngày

Mốc sau chỉ là **kịch bản lập kế hoạch minh họa**, không phải thời hạn chuẩn:

| Khoảng thời gian | Trọng tâm | Kết quả thực tế |
|---|---|---|
| Ngày 1–15 | Chọn một luồng: đăng ký và quản lý hồ sơ. | Owner, mục đích, data map sơ bộ, danh sách bên nhận. |
| Ngày 16–30 | Đối chiếu schema/API/runtime và đánh giá tính cần thiết. | Danh sách trường cần/không cần, rủi ro và phương án thay thế. |
| Ngày 31–45 | Thiết kế API/policy/notice và retention. | Data contract, field allowlist, bản notice và test cases. |
| Ngày 46–60 | Triển khai thí điểm và kiểm thử quyền/xóa/log. | Bằng chứng kỹ thuật, finding, kết quả remediation. |
| Ngày 61–75 | Đánh giá người dùng, hỗ trợ và bên xử lý. | Phản hồi, cập nhật luồng, bằng chứng vendor. |
| Ngày 76–90 | Audit thí điểm, chốt KPI và kế hoạch mở rộng. | Baseline đã xác minh, quyết định ưu tiên, backlog giai đoạn sau. |

Nếu có rủi ro đang gây hại hoặc một nghĩa vụ pháp lý cần xử lý ngay, không chờ tới mốc trong kế hoạch thí điểm. Kích hoạt quy trình phù hợp và ưu tiên khoanh vùng.

## 12. Đo lường tiến độ và hiệu quả

KPI phải giúp ra quyết định, không tạo động lực điền hồ sơ hình thức. Nên kết hợp chỉ số **bao phủ**, **chất lượng**, **hiệu lực kiểm soát** và **tác động giảm dữ liệu**.

| Chỉ số | Cách hiểu | Lưu ý |
|---|---|---|
| Tỷ lệ data-use unit có mục đích verified | Số đơn vị có mục đích cụ thể và đối chiếu thực tế / tổng đơn vị trong scope. | Mẫu số phải bao gồm luồng chưa rõ. |
| Mức bao phủ kiểm kê | Phần hệ thống, API, SDK, vendor đã đối soát. | Không coi catalog tự khai là toàn diện. |
| Tỷ lệ trường dư được loại bỏ | Số trường không cần đã ngừng thu/chia sẻ / tổng trường dư xác nhận. | Cần bằng chứng runtime, không chỉ xóa khỏi biểu mẫu. |
| Tỷ lệ endpoint có field/object authorization | Endpoint đã có kiểm soát và test đạt / endpoint trong scope. | Tách riêng rủi ro cao. |
| Tỷ lệ yêu cầu quyền xử lý đúng | Mẫu yêu cầu end-to-end đáp ứng quy trình/hạn áp dụng. | Xem cả lỗi, ngoại lệ và downstream. |
| Tỷ lệ dữ liệu quá hạn được xử lý | Dữ liệu vượt retention đã được xử lý hợp lệ. | Ngoại lệ phải ghi riêng. |
| Tỷ lệ vendor được rà soát | Bên nhận có purpose, phạm vi, owner và bằng chứng còn hiệu lực. | Vendor mới không được bỏ qua. |
| Thời gian khắc phục phát hiện | Thời gian từ finding tới bằng chứng đạt. | Không chỉ tính thời gian đóng ticket. |
| Số luồng nhạy cảm chưa rõ mục đích | Khoảng trống ưu tiên cao đang tồn tại. | Không để tỷ lệ tổng che khuất. |

### Công thức ví dụ

Tỷ lệ đơn vị có mục đích đã xác minh:

\[
\text{Verified purpose rate} =
\frac{\text{Số data-use unit đáp ứng đủ tiêu chí verified}}
{\text{Tổng data-use unit đang hoạt động trong phạm vi}}
\times 100\%
\]

Ví dụ có 120 đơn vị; 84 đơn vị được xác minh đủ, 18 đơn vị chỉ có mô tả nhưng thiếu kiểm chứng, 18 đơn vị còn thiếu hoặc mơ hồ. KPI chính là 84/120 = 70%, không phải 85%. Cách tính phải được giữ ổn định và báo kèm độ bao phủ inventory để tránh tỷ lệ đẹp giả.

### Cân bằng mục tiêu số với rủi ro

Một luồng chứa dữ liệu trẻ em, vị trí chính xác hoặc thông tin sức khỏe chưa rõ mục đích cần ưu tiên xử lý dù chỉ chiếm một tỷ lệ nhỏ. KPI tổng cao không tự động làm rủi ro đó chấp nhận được. Dashboard nên có phân tích theo nhóm dữ liệu, bên nhận, hệ thống và owner.

## 13. Tình huống tổng hợp: cải tiến quy trình đăng ký thành viên

**Bối cảnh:** một nền tảng bán lẻ yêu cầu người dùng nhập họ tên, email, số điện thoại, ngày sinh đầy đủ, địa chỉ, giới tính và bật GPS ngay khi đăng ký. Các trường được lưu chung trong bảng người dùng và chuyển cho CRM, analytics cùng một nhà cung cấp quảng cáo. Nhóm sản phẩm cho rằng dữ liệu này giúp “cá nhân hóa và chăm sóc tốt hơn”.

### Bước 1 — Viết lại mục đích

Tách nhu cầu:

- Tạo và bảo vệ tài khoản.
- Gửi thông tin giao dịch.
- Giao hàng theo đơn.
- Gửi tiếp thị khi điều kiện/lựa chọn áp dụng cho phép.
- Đo lỗi và hiệu năng ứng dụng.
- Gợi ý cửa hàng gần khu vực người dùng khi họ chủ động yêu cầu.

### Bước 2 — Xác định trường cần

| Trường hiện thu | Đánh giá | Hướng xử lý |
|---|---|---|
| Họ tên | Có thể cần cho hồ sơ/giao hàng | Tách tên hiển thị với tên nhận hàng nếu nghiệp vụ yêu cầu. |
| Email | Cần cho một số tác vụ tài khoản/giao dịch | Tách mục đích tiếp thị và trạng thái lựa chọn. |
| Số điện thoại | Chỉ cần cho tác vụ cần liên hệ hoặc xác minh | Đánh giá trường hợp nào thật sự bắt buộc. |
| Ngày sinh đầy đủ | Chưa có lý do cho mọi người dùng | Bỏ hoặc dùng cơ chế xác minh tuổi ít dữ liệu hơn nếu cần. |
| Giới tính | Không cần cho đăng ký cơ bản | Không thu nếu chưa chứng minh nhu cầu và điều kiện phù hợp. |
| Địa chỉ | Chỉ cần khi đặt hàng/giao hàng | Thu theo giao dịch, không bắt buộc lúc đăng ký chung. |
| GPS liên tục | Không cần cho đăng ký | Chỉ yêu cầu khi mở tính năng vị trí và giới hạn độ chi tiết/thời gian. |

### Bước 3 — Kiểm tra consumer

CRM chỉ nhận trường cần cho chăm sóc khách hàng; analytics nhận event đã giảm dữ liệu; nhà cung cấp quảng cáo chỉ nhận dữ liệu được đánh giá, phê duyệt và minh bạch phù hợp. Nếu không thể giải thích mục đích và điều kiện cho một luồng, không chuyển dữ liệu chỉ để giữ tích hợp sẵn có.

### Bước 4 — Thiết kế lại

Đăng ký chỉ thu dữ liệu cần để tạo tài khoản. Địa chỉ được hỏi khi đặt hàng. Vị trí chỉ dùng khi người dùng chủ động mở tính năng gần đây, với lựa chọn thay thế. Email tiếp thị tách khỏi biên nhận. Schema, API và event được cập nhật; backend kiểm tra allowlist và consumer.

### Bước 5 — Kiểm chứng

Thử tạo tài khoản mới và quan sát payload, database, event, SDK, log và vendor. Xác nhận các trường đã bỏ không còn được gửi âm thầm từ client cũ. Kiểm tra người dùng có thể thay đổi lựa chọn và dữ liệu downstream phản ánh đúng; rà soát retention và xử lý dữ liệu cũ theo quyết định hợp lệ.

### Kết quả cần ghi

- Mục đích và use ID trước/sau.
- Trường đã bỏ, trường giảm chi tiết và trường giữ lại cùng lập luận.
- Bên nhận và payload được phép.
- Cập nhật thông báo và lựa chọn.
- Kết quả test, ngoại lệ và rủi ro còn lại.
- Owner, deadline, bằng chứng đóng và ngày review tiếp theo.

Tình huống cho thấy tối thiểu hóa thường cần thay đổi **cả quy trình sản phẩm lẫn hạ tầng dữ liệu**. Chỉ ẩn một trường khỏi màn hình hoặc bỏ nó khỏi một bảng không đủ nếu dữ liệu vẫn được thu, log hoặc chuyển qua SDK.

## 14. Quản lý rủi ro và ngoại lệ trong lộ trình

| Rủi ro triển khai | Hệ quả | Hành động |
|---|---|---|
| Inventory thiếu SDK, log hoặc export | Mẫu số sai; luồng ẩn không được quản lý. | Đối chiếu runtime, procurement, network, source và đội vận hành. |
| Mục đích viết quá rộng | Không thể biết dữ liệu nào thực sự cần. | Chuẩn hóa mô tả theo tác vụ, consumer và kết quả. |
| Owner không rõ | Không ai duyệt thay đổi hoặc xử lý khi mục đích lệch. | Gán owner và người thay thế; đưa trách nhiệm vào quy trình. |
| Hệ thống cũ khó xóa | Bản sao còn tồn tại ngoài kiểm soát. | Lập kế hoạch migration, cô lập, retention và xử lý ngoại lệ. |
| Vendor không cung cấp bằng chứng | Không chứng minh được phạm vi lưu/chia sẻ/xóa. | Giảm dữ liệu, sửa hợp đồng, chọn nhà cung cấp khác hoặc dừng luồng. |
| Chạy theo KPI | Gắn nhãn purpose hình thức để tăng tỷ lệ. | Audit mẫu, đo chất lượng, công bố độ bao phủ và rủi ro cao riêng. |
| Không đồng bộ client/server | Trường đã bỏ ở UI nhưng vẫn vào API/SDK. | Test payload ở runtime và release gate. |
| Thiếu nguồn lực | Backlog quyền riêng tư bị trì hoãn. | Ưu tiên theo tác động, giới hạn scope và báo cáo quyết định còn mở. |

### Quản lý ngoại lệ

Một số dữ liệu cần lưu theo nghĩa vụ pháp lý, hợp đồng hoặc nhu cầu bảo vệ quyền lợi. Ngoại lệ cần ghi:

- Dữ liệu và mục đích lưu tiếp.
- Căn cứ/điều kiện và người xác nhận.
- Phạm vi, người có thể truy cập và tác vụ được phép.
- Ngày bắt đầu, hạn hoặc sự kiện xem lại.
- Biện pháp ngăn dùng lại cho mục đích khác.
- Cách xử lý khi hết ngoại lệ.

Không dùng “backup”, “có thể cần sau này” hoặc “phòng trường hợp tranh chấp” làm lý do chung để giữ mọi dữ liệu vô thời hạn.

## 15. Checklist và cam kết vận hành

### Checklist từ mục đích đến dữ liệu tối thiểu

- [ ] Mục đích mô tả kết quả cụ thể, chủ thể, tác vụ và owner.
- [ ] Các mục đích khác nhau được tách khi khác hoạt động, bên nhận, điều kiện hoặc retention.
- [ ] Data map bao gồm nguồn, API, SDK, database, event, log, cache, export, backup và vendor.
- [ ] Dữ liệu được phân loại theo khả năng nhận dạng, độ nhạy và tác động khi kết hợp.
- [ ] Mỗi trường có lập luận cần thiết; đã thử phương án không thu hoặc ít dữ liệu hơn khi phù hợp.
- [ ] Data contract quy định allowed fields, excluded fields, consumer, retention và bằng chứng.
- [ ] API/pipeline thực thi allowlist ở backend, không dựa vào frontend.
- [ ] Thông báo và lựa chọn phản ánh đúng hoạt động xử lý.
- [ ] Quyền chủ thể có workflow và kiểm tra downstream.
- [ ] Lịch lưu giữ, ngoại lệ và xóa bao phủ bản sao, nhà cung cấp và dữ liệu phát sinh.
- [ ] PIA/DPIA/tham vấn được thực hiện khi điều kiện và rủi ro yêu cầu.
- [ ] Có kiểm thử runtime, log, quyền, vendor, xóa và khả năng tái tạo dữ liệu.
- [ ] KPI báo định nghĩa, scope, coverage, xu hướng và luồng rủi ro cao riêng.
- [ ] Mỗi việc chưa đạt có owner, hạn, bằng chứng đóng và cơ chế nâng cấp.
- [ ] Có trigger review khi thêm mục đích, dữ liệu, consumer hoặc thay đổi pháp luật.

### Cam kết vận hành tối thiểu

Mỗi đội sản phẩm cần trả lời được năm câu hỏi trước khi đưa một luồng dữ liệu cá nhân mới vào vận hành:

1. **Vì sao cần dữ liệu này?**
2. **Nếu thu ít hơn hoặc không thu thì điều gì không thể thực hiện?**
3. **Ai được dùng, nhận và giữ dữ liệu?**
4. **Người liên quan được thông tin và thực hiện lựa chọn/quyền ra sao?**
5. **Bằng chứng nào cho thấy hệ thống thực hiện đúng quyết định?**

### Câu hỏi tự kiểm tra

1. Vì sao cần định nghĩa mục đích trước khi thiết kế form và schema?
2. Cùng một trường email dùng cho giao dịch và tiếp thị có cần tách hoạt động xử lý không? Giải thích.
3. Những nguồn nào thường bị bỏ sót khi lập data map?
4. Phân biệt giảm độ chi tiết, giả danh và ẩn danh hóa trong mục tiêu tối thiểu hóa.
5. Tại sao mã hóa dữ liệu không thay thế câu hỏi về tính cần thiết?
6. Khi nào cần mở lại đánh giá mục đích và rủi ro sau khi hệ thống đã phát hành?
7. Một ngoại lệ lưu giữ hợp lệ cần giới hạn những gì?
8. Làm sao chứng minh trường đã bỏ khỏi giao diện cũng không còn được gửi qua API hoặc SDK?

**Lộ trình tốt bắt đầu từ lý do xử lý, đi qua từng trường và từng luồng, rồi kết thúc bằng kiểm chứng vận hành.** Khi mục đích rõ, dữ liệu được giảm đến mức cần thiết, bên nhận và thời hạn được kiểm soát, thông báo phản ánh đúng thực tế và mỗi quyết định có owner cùng bằng chứng, tổ chức có thể duy trì quyền riêng tư như một phần của cách thiết kế và vận hành sản phẩm.
