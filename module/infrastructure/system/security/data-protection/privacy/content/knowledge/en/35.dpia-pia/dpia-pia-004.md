# Đánh giá tính cần thiết và tương xứng

> **Chương:** DPIA và PIA  
> **Phạm vi:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design đến quản lý chia sẻ, lưu giữ, xóa dữ liệu và thực hiện quyền của chủ thể dữ liệu.

## 1. Vì sao DPIA/PIA phải đánh giá tính cần thiết và tương xứng?

Khi thiết kế một tính năng mới, đội sản phẩm thường biết mình **có thể** thu thập những dữ liệu nào: GPS, lịch sử tương tác, ảnh, giọng nói, thông tin liên hệ, thiết bị, hành vi học tập hoặc dữ liệu do mô hình AI suy luận. Nhưng khả năng thu thập về mặt kỹ thuật không có nghĩa những dữ liệu đó **cần thiết** để cung cấp chức năng; và một mục đích hữu ích cũng không tự động biện minh cho mọi cách theo dõi.

**Đánh giá tính cần thiết và tương xứng** là bước quan trọng trong đánh giá tác động bảo vệ dữ liệu (Data Protection Impact Assessment – **DPIA**) hoặc đánh giá tác động quyền riêng tư (Privacy Impact Assessment – **PIA**). Bước này buộc nhóm triển khai chứng minh ba điều:

1. **Mục đích cụ thể và phù hợp:** Ta muốn giải quyết nhu cầu gì, cho ai, trên cơ sở xử lý nào và trong giới hạn nào?
2. **Tính cần thiết (necessity):** Vì sao hoạt động xử lý và các trường dữ liệu đề xuất thực sự cần để đạt mục đích đó? Có phương án ít sử dụng dữ liệu hơn mà vẫn đạt mục tiêu hợp lý không?
3. **Tính tương xứng (proportionality):** Ngay cả khi có lý do cần xử lý, phạm vi, mức độ chi tiết, thời lượng, số người có quyền truy cập, việc chia sẻ và tác động đến quyền riêng tư có cân xứng với lợi ích hợp lệ mong đạt được không?

Ví dụ, một ứng dụng dự báo thời tiết muốn hiển thị thời tiết khu vực người dùng. Mục tiêu này không nhất thiết đòi hỏi ghi lại tọa độ GPS chính xác mỗi 30 giây và giữ lịch sử nhiều năm. Nếu chỉ cần tên thành phố hoặc vị trí gần đúng một lần, việc thu thập liên tục có thể không vượt qua phép thử về tính cần thiết và tương xứng.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **hợp pháp/có cơ sở xử lý**, **cần thiết**, **tương xứng** và **rủi ro còn lại**.
- Đặt câu hỏi kiểm tra cho mỗi trường dữ liệu, luồng xử lý, bên nhận và thời hạn lưu.
- So sánh phương án hiện tại với các giải pháp ít xâm lấn hơn, kể cả giải pháp không thu dữ liệu.
- Đánh giá lợi ích, mức độ can thiệp vào quyền của cá nhân và hiệu quả của biện pháp bảo vệ.
- Ghi nhận lập luận, bằng chứng, quyết định và kế hoạch đánh giá lại theo một mẫu có thể kiểm chứng.
- Áp dụng quy trình với vị trí, analytics, dữ liệu trẻ em, dữ liệu nhạy cảm và hoạt động xử lý tự động.

## 2. Hiểu đúng các khái niệm nền tảng

| Khái niệm | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Mục đích xử lý** | Vì sao tổ chức xử lý dữ liệu và kết quả hợp lệ muốn đạt được là gì? | Gợi ý cửa hàng gần vị trí người dùng. |
| **Cơ sở xử lý hợp lệ** | Hoạt động có đáp ứng điều kiện pháp luật áp dụng để được xử lý không? | Cần xác định cơ sở phù hợp với hoạt động và nơi áp dụng; không đoán từ tên tính năng. |
| **Tính cần thiết** | Có thật sự cần dữ liệu, mức chi tiết và hoạt động này để đạt mục đích? | Chỉ cần thành phố hay cần tọa độ chính xác? |
| **Tính tương xứng** | Mức can thiệp có vừa đủ và được cân nhắc với quyền, lợi ích của người liên quan không? | Theo dõi GPS liên tục khi chỉ cần chọn một địa chỉ có thể không tương xứng. |
| **Data minimization** | Dữ liệu được thu và xử lý có giới hạn ở những gì cần cho mục đích không? | Chỉ lấy địa chỉ nhận hàng, không lấy toàn bộ danh bạ. |
| **Purpose limitation** | Dữ liệu có được dùng đúng mục đích đã xác định và thông báo không? | Vị trí phục vụ giao hàng không tự được dùng để nhắm quảng cáo. |
| **Storage limitation** | Dữ liệu có được giữ trong thời gian thực sự cần và theo nghĩa vụ áp dụng không? | Xóa tọa độ tạm sau khi hoàn thành việc xác định điểm giao nếu không cần giữ. |
| **Rủi ro còn lại (residual risk)** | Sau các kiểm soát, nguy cơ đối với cá nhân vẫn ở mức nào? | Báo cáo tổng hợp có thể vẫn làm lộ thành viên trong nhóm rất nhỏ. |

**Cần thiết không đồng nghĩa “hữu ích”, “thuận tiện” hoặc “có thể dùng trong tương lai”.** Một trường có thể giúp đội sản phẩm nghiên cứu hành vi nhưng không nhất thiết cần cho mục đích đã công bố. Ngược lại, có những hoạt động xử lý cần thiết cho chức năng chính song vẫn phải **giảm phạm vi và bổ sung biện pháp bảo vệ** để đạt tính tương xứng.

### 2.1. Phân biệt với việc đánh giá cơ sở pháp lý

Tổ chức có thể cần xác định cơ sở xử lý theo pháp luật, điều kiện đồng ý, các giới hạn đối với dữ liệu nhạy cảm hoặc nghĩa vụ chuyên ngành. **Bài kiểm tra về tính cần thiết và tương xứng không thay thế việc xác định cơ sở xử lý hợp lệ**. Việc người dùng bấm đồng ý không tự làm cho một hoạt động quá rộng, thiếu minh bạch hoặc không cần thiết trở nên phù hợp. Cũng không được mặc định rằng mọi hoạt động có ích cho kinh doanh đều là “cần thiết để thực hiện hợp đồng”.

Đối với một số cơ sở xử lý, việc chứng minh “cần thiết” là một điều kiện pháp lý có ý nghĩa cụ thể. Ngoài ra, một phép cân nhắc lợi ích (nếu pháp luật áp dụng yêu cầu) có thể là hoạt động riêng với tiêu chí riêng. Khi triển khai trong sản phẩm thực tế, cần ghi rõ **khu vực pháp lý, cơ sở xử lý và quy định áp dụng**, có người phụ trách privacy/pháp lý xác nhận.

### 2.2. DPIA và PIA có thể khác về khuôn khổ

DPIA thường được dùng để chỉ đánh giá tác động theo các quy định bảo vệ dữ liệu có yêu cầu cụ thể; PIA có thể là tên gọi rộng hơn cho đánh giá quyền riêng tư trong thiết kế. Thành phần, điều kiện bắt buộc, biểu mẫu, quyền tham vấn và thủ tục phê duyệt có thể khác tùy hệ thống pháp luật và chính sách tổ chức. Bài này trình bày **phương pháp đánh giá thực hành**, không định nghĩa một mẫu pháp lý áp dụng đồng loạt ở mọi nơi.

## 3. Chuẩn bị: biết chính xác hệ thống xử lý gì

Không thể kết luận “cần thiết” nếu chưa biết dữ liệu nào được thu và đi đâu. Trước khi đánh giá, nhóm triển khai cần có **bản đồ hoạt động xử lý**:

| Thành phần cần mô tả | Ví dụ trong một ứng dụng giao hàng |
| --- | --- |
| **Chủ thể dữ liệu** | Người đặt hàng, người nhận, nhân viên giao hàng, người xuất hiện trong ảnh giao hàng. |
| **Mục đích cụ thể** | Gợi ý địa chỉ nhận hàng, điều phối đơn, xác nhận đã giao. |
| **Nguồn dữ liệu** | Biểu mẫu địa chỉ, GPS khi người dùng yêu cầu, hệ thống đối tác. |
| **Trường dữ liệu** | Tọa độ, địa chỉ, tên người nhận, số điện thoại, thời điểm giao. |
| **Thao tác xử lý** | Thu thập, xác thực, tính khoảng cách, hiển thị, lưu, truy vấn, chia sẻ, xóa. |
| **Nơi lưu** | Thiết bị, API, cơ sở dữ liệu, cache, bản sao lưu, nền tảng analytics. |
| **Bên nhận** | Đội vận hành có quyền phù hợp, đơn vị giao hàng, dịch vụ bản đồ. |
| **Mức chi tiết/tần suất** | Vị trí gần đúng hoặc chính xác; một lần hay cập nhật liên tục. |
| **Thời hạn lưu** | Theo mục đích từng trường; phải xác định thay vì mặc định vô hạn. |
| **Quyền và lựa chọn** | Nhập địa chỉ thủ công, từ chối GPS, truy cập/sửa/xóa khi có quyền. |
| **Biện pháp bảo vệ** | TLS, phân quyền, mã hóa, tách mục đích, không ghi dữ liệu thô vào log. |

Ngoài database chính, phải xem cả **SDK**, cookie, event analytics, log/tracing, bản export, queue, crash report, backup và dữ liệu phát sinh từ AI. Một chức năng tưởng chỉ dùng GPS để xác định địa chỉ có thể đang gửi tọa độ cùng định danh thiết bị đến bên thứ ba qua SDK; khi đó bản đồ dữ liệu ban đầu chưa hoàn chỉnh và kết luận về tính cần thiết sẽ sai.

### 3.1. Xác định “đơn vị đánh giá” đủ nhỏ

Không nên đánh giá cả dự án bằng một câu “Ứng dụng cần dữ liệu khách hàng”. Hãy tách **mục đích → hoạt động xử lý → trường dữ liệu → người nhận → thời hạn lưu**. Ví dụ:

- Mục đích A: Gợi ý điểm nhận → vị trí gần đúng khi người dùng bấm nút → xử lý tạm → không lưu lịch sử.
- Mục đích B: Theo dõi trạng thái giao hàng → trạng thái đơn và thời gian → lưu theo chính sách vận hành.
- Mục đích C: Đo quảng cáo → mã định danh và sự kiện chuyển đổi → cần đánh giá riêng về mục đích, lựa chọn và chia sẻ.

Nếu một trường phục vụ nhiều mục đích, mỗi mục đích cần có **lý do riêng và giới hạn thực thi riêng**. Không thể mượn tính cần thiết của giao hàng để biện minh cho phân tích quảng cáo.

## 4. Phương pháp đánh giá tổng thể

Quy trình có thể được tổ chức thành bảy bước liên kết:

```mermaid
flowchart TD
    A[Xác định mục đích và cơ sở xử lý] --> B[Lập bản đồ dữ liệu và luồng sử dụng]
    B --> C[Đánh giá tính cần thiết của từng hoạt động]
    C --> D[So sánh phương án ít xâm lấn hơn]
    D --> E[Đánh giá tính tương xứng và tác động]
    E --> F[Đề xuất kiểm soát và đo rủi ro còn lại]
    F --> G{Có thể chấp thuận trong khuôn khổ áp dụng?}
    G -->|Có, đủ bằng chứng| H[Ghi quyết định, điều kiện triển khai và theo dõi]
    G -->|Chưa đủ| I[Đổi thiết kế, giảm dữ liệu hoặc dừng hoạt động]
    I --> C
    H --> J[Đánh giá lại khi có thay đổi hoặc chứng cứ mới]
    J --> B
```

Kết quả không nhất thiết là “chấp nhận” hoặc “từ chối” cho cả dự án. Có thể chấp nhận tính năng gợi ý cửa hàng bằng vị trí gần đúng, yêu cầu chỉnh lại cơ chế ghi log, và không chấp thuận theo dõi liên tục để quảng cáo trong cùng một sản phẩm.

### 4.1. Ba loại đầu ra cần giữ tách biệt

1. **Kết luận cần thiết:** Có cần hoạt động và loại dữ liệu ở phạm vi hiện tại không?
2. **Kết luận tương xứng:** Các tác động dự kiến có chấp nhận được sau khi đã cân nhắc quyền của người liên quan và biện pháp giảm thiểu không?
3. **Đánh giá rủi ro còn lại:** Nguy cơ nào vẫn có thể xảy ra, mức độ thế nào, ai chịu trách nhiệm và cần xử lý gì?

Một hoạt động có thể có mục đích rõ và cần thiết nhưng vẫn cần thay đổi đáng kể để tương xứng. Ngược lại, một hoạt động không cần thiết không nên được “hợp thức hóa” chỉ bằng mã hóa, phân quyền hoặc đồng ý hình thức.

## 5. Kiểm tra tính cần thiết: có thực sự phải xử lý dữ liệu này?

### 5.1. Bắt đầu từ mục tiêu đo được

Hãy diễn đạt mục tiêu đủ cụ thể để biết khi nào đã đạt:

| Mục tiêu mơ hồ | Mục tiêu cụ thể, có thể đánh giá |
| --- | --- |
| “Nâng cao trải nghiệm” | “Hiển thị ba cửa hàng gần khu vực người dùng chọn.” |
| “Tăng an toàn” | “Phát hiện số lần thử đăng nhập sai trong một khoảng thời gian hợp lý.” |
| “Phân tích người dùng” | “Đo tỷ lệ hoàn thành bước thanh toán theo phiên bản giao diện.” |
| “Cá nhân hóa học tập” | “Đề xuất bài tiếp theo dựa trên những câu đã làm sai trong khóa hiện tại.” |
| “Lưu để phòng khi cần” | Chưa phải một mục đích đủ rõ; phải xác định yêu cầu nghiệp vụ cụ thể hoặc loại bỏ. |

Mục tiêu càng mơ hồ càng dễ dẫn đến thu thập quá rộng, tái sử dụng khó kiểm soát và không thể xác định thời hạn xóa.

### 5.2. Áp dụng bộ câu hỏi “tại sao?”

Đối với **mỗi trường**, hãy lần lượt hỏi:

1. **Vì sao cần?** Trường này đóng góp trực tiếp cho kết quả nào?
2. **Nếu bỏ đi thì sao?** Chức năng có ngừng hoạt động, giảm đáng kể hiệu quả hay vẫn đạt mục tiêu hợp lý?
3. **Có thể lấy ít hơn không?** Dùng nhóm tuổi thay ngày sinh, thành phố thay tọa độ GPS, trạng thái thay nội dung riêng tư?
4. **Có thể thu muộn hơn không?** Chỉ đọc camera khi bấm quét, chỉ xin vị trí khi bấm tìm gần tôi?
5. **Có thể xử lý tại thiết bị hoặc tổng hợp không?** Tránh gửi dữ liệu thô lên máy chủ?
6. **Có cần liên kết định danh không?** Có thể dùng request ID, thống kê ẩn danh đã đánh giá hoặc dữ liệu giả danh không?
7. **Có cần lưu lại không?** Dữ liệu có thể xử lý trong bộ nhớ rồi bỏ, hoặc chỉ lưu kết quả?
8. **Có cần chia sẻ cho bên thứ ba không?** Có phương án nội bộ hoặc bên nhận chỉ cần kết quả đã giảm chi tiết?

Để kết luận cần thiết, nhóm triển khai phải có **lập luận và bằng chứng**: yêu cầu chức năng, phép thử kỹ thuật, đánh giá phương án thay thế hoặc nghĩa vụ được xác minh. “Đội marketing muốn có nhiều dữ liệu hơn” là nhu cầu nghiệp vụ, chưa tự chứng minh dữ liệu chi tiết cần thiết.

### 5.3. Đánh giá tính cần thiết ở từng chiều

| Chiều xem xét | Cách kiểm tra | Ví dụ thay đổi |
| --- | --- | --- |
| **Loại dữ liệu** | Cần thông tin gì để đạt mục tiêu? | Không cần ngày sinh khi chỉ cần xác định đủ tuổi sử dụng chức năng. |
| **Độ chi tiết** | Cần mức chính xác nào? | Dùng vị trí khu vực thay GPS chính xác cho dự báo thời tiết. |
| **Tần suất** | Cần thu liên tục hay theo sự kiện? | Gửi số lần lỗi theo giờ thay log mọi thao tác người dùng. |
| **Thời điểm** | Có thể thu đúng khi người dùng bắt đầu tính năng? | Chỉ mở micro khi người dùng chủ động ghi âm. |
| **Quy mô chủ thể** | Có cần xử lý mọi người dùng không? | Thử nghiệm có kiểm soát với mẫu nhỏ và dữ liệu tối thiểu. |
| **Khả năng liên kết** | Có cần ID cố định xuyên phiên/thiết bị? | Đo độ trễ bằng request ID ngắn hạn. |
| **Thời hạn lưu** | Cần giữ bao lâu để hoàn thành mục đích? | Xóa vị trí tạm sau khi gợi ý địa chỉ. |
| **Bên nhận** | Ai thực sự cần dữ liệu thô? | Gửi kết quả tổng hợp cho dashboard thay bảng dữ liệu từng người. |

### 5.4. Đánh giá phương án thay thế: không chỉ hỏi “có cách khác không?”

Cần so sánh **hiệu quả đạt mục đích, mức xâm lấn, chi phí vận hành hợp lý, tính khả thi và rủi ro còn lại**. Không phải mọi phương án thay thế đều tương đương, nhưng nhóm phát triển phải giải thích được vì sao phương án ít dữ liệu không đủ.

Ví dụ: đo lỗi tìm kiếm bằng log chứa toàn bộ từ khóa người dùng sẽ giúp tái hiện một số lỗi, nhưng từ khóa có thể tiết lộ sức khỏe, tài chính hoặc vấn đề gia đình. Có thể thử trước với mã lỗi, thời gian, loại truy vấn, request ID, dữ liệu kiểm thử và khả năng tái hiện bằng môi trường nội bộ. Chỉ khi có nhu cầu được xác định, mới cân nhắc thêm dữ liệu ở phạm vi rất hạn chế cùng cơ chế bảo vệ chặt hơn.

## 6. Kiểm tra tính tương xứng: phạm vi can thiệp có cân bằng?

Giả sử xác định GPS cần cho tính năng dẫn đường. Điều đó **không mặc nhiên cho phép** thu vị trí nền khi người dùng không điều hướng, lưu lộ trình nhiều năm hoặc chia sẻ cho mạng quảng cáo. Tính tương xứng đòi hỏi cân nhắc mức độ tác động tới cá nhân so với lợi ích và mục đích hợp lệ thực sự đạt được.

### 6.1. Những yếu tố phải cân nhắc

| Yếu tố | Câu hỏi kiểm tra |
| --- | --- |
| **Lợi ích và tính quan trọng của mục đích** | Dữ liệu giúp cung cấp dịch vụ thiết yếu, bảo vệ an toàn hay chỉ tối ưu chi tiết nhỏ? Ai thực sự được lợi? |
| **Mức xâm lấn** | Dữ liệu có tiết lộ đời sống riêng tư, sức khỏe, quan hệ, vị trí hay hành vi chi tiết không? |
| **Kỳ vọng hợp lý của người dùng** | Người dùng có thể dự đoán dữ liệu nào sẽ được thu, trong tình huống nào, để phục vụ điều gì? |
| **Quyền tự quyết và lựa chọn** | Có thể từ chối, thay đổi, dùng phương án khác hoặc rút lại lựa chọn khi áp dụng không? |
| **Chủ thể dễ bị tổn thương** | Có trẻ em, bệnh nhân hoặc người có nguy cơ bị theo dõi, kỳ thị hay phụ thuộc không? |
| **Mức độ tự động hóa** | Dữ liệu có dùng để lập hồ sơ, phân loại, suy luận hoặc quyết định ảnh hưởng quyền lợi không? |
| **Quy mô và tính liên tục** | Thu một lần hay liên tục trong nhiều năm? Có liên kết nhiều nguồn/thiết bị không? |
| **Bên nhận và khả năng kiểm soát** | Dữ liệu có sang nhà cung cấp quảng cáo, đối tác ngoài nước hoặc nhiều bộ phận nội bộ không? |
| **Hậu quả nếu sai/lộ** | Có gây lừa đảo, kỳ thị, tổn thất tài chính, nguy hiểm thể chất hay tổn hại lâu dài không? |
| **Biện pháp giảm thiểu** | Mã hóa, phân quyền, masking, giới hạn retention, giảm độ chi tiết có thật sự giảm rủi ro không? |
| **Khả năng giải trình** | Có thể chứng minh quyết định và xem lại khi công nghệ hoặc mục đích đổi không? |

Không nên coi “giá trị kinh doanh cao” tự động thắng quyền riêng tư của người dùng. Một sản phẩm có thể cần đổi thiết kế hoặc từ bỏ một số cách xử lý dù chúng có tiềm năng tăng doanh thu.

### 6.2. Ba câu hỏi thực hành cho tính tương xứng

**Câu hỏi A — Có giới hạn đúng phạm vi?** Nếu chỉ cần vị trí khi khách mở bản đồ, quyền nền 24/7 thường là phạm vi rộng hơn cần thiết. Nếu chỉ cần một ảnh đơn thuốc, quyền đọc toàn bộ thư viện ảnh gây ra can thiệp không tương ứng.

**Câu hỏi B — Có bảo đảm và lựa chọn phù hợp?** Một công cụ phân tích thu dữ liệu chi tiết của trẻ em và gửi đến nhiều bên nhận sẽ khó bảo vệ hơn nếu thiếu giới hạn truy cập, thông báo phù hợp lứa tuổi và biện pháp giảm dữ liệu.

**Câu hỏi C — Có còn hậu quả lớn dù áp dụng biện pháp bảo vệ?** Một thuật toán mã hóa mạnh giảm nguy cơ lộ bản lưu, nhưng không ngăn người có quyền giải mã sử dụng dữ liệu sai mục đích. Nếu nguy cơ lập hồ sơ, kỳ thị hoặc quyết định sai vẫn còn lớn, cần đánh giá lại chính hoạt động xử lý.

### 6.3. Tương xứng không có nghĩa phải đánh đổi quyền bằng một điểm số

Có thể dùng ma trận để nhất quán giữa các nhóm, nhưng không nên tạo công thức “lợi ích 8 điểm trừ rủi ro 7 điểm = hợp lệ”. Những yêu cầu pháp lý bắt buộc, giới hạn mục đích, quyền của trẻ em và nguy cơ tổn hại nghiêm trọng không thể tự động được vượt qua bằng một phép cộng trừ. Quyết định cần lập luận định tính, dẫn chứng và người có thẩm quyền phê duyệt theo quy trình áp dụng.

## 7. Áp dụng theo vòng đời dữ liệu cá nhân

Tính cần thiết và tương xứng không chỉ được kiểm tra ở biểu mẫu thu thập. Một trường có thể cần khi xử lý đơn hàng nhưng **không cần tồn tại trong log, bản export, hệ thống phân tích và bản sao lưu lâu dài**.

| Giai đoạn | Kiểm tra tính cần thiết | Kiểm tra tính tương xứng và biện pháp |
| --- | --- | --- |
| **Xác định mục đích** | Mục đích có cụ thể, phù hợp và tách khỏi mục đích khác? | Lợi ích của mục đích có biện minh được cho mức xử lý dự kiến? |
| **Thu thập** | Cần những trường nào, độ chi tiết và tần suất ra sao? | Xin đúng thời điểm; có phương án nhập tay, tắt chức năng tùy chọn hoặc dùng dữ liệu ít nhạy cảm? |
| **Truy cập/sử dụng** | Vai trò nào cần dữ liệu thô? | Phân quyền theo nhiệm vụ, kiểm soát truy xuất hàng loạt, ghi audit tối thiểu. |
| **Phân tích và suy luận** | Có cần liên kết dữ liệu từng cá nhân hay chỉ cần kết quả tổng hợp? | Tránh hồ sơ hành vi quá chi tiết, đánh giá nguy cơ tái định danh và hậu quả suy luận. |
| **Chia sẻ** | Bên nhận có thật sự cần từng trường? | Bảo vệ bằng hợp đồng, phân quyền, kênh an toàn, kiểm tra mục đích sử dụng và khả năng chia sẻ tiếp. |
| **Lưu giữ** | Cần dữ liệu thô trong bao lâu? | Retention theo mục đích, không giữ vô hạn; quản lý cache, backup và log. |
| **Quyền của chủ thể** | Cần liên kết dữ liệu thế nào để hỗ trợ yêu cầu hợp lệ? | Hỗ trợ truy cập, sửa, hạn chế, xóa, thay đổi lựa chọn theo luật áp dụng mà không thu thêm quá nhiều dữ liệu xác minh. |
| **Kết thúc xử lý** | Có còn lý do giữ dữ liệu hay cần xóa/ẩn danh? | Xóa có kiểm soát, xử lý bản sao và bên nhận; không làm mất dữ liệu phải giữ vì nghĩa vụ hợp lệ. |

### 7.1. Khi quyết định lưu giữ

“Có khả năng có ích cho phân tích trong tương lai” không phải cách xác định thời hạn lưu. Cần phân biệt các phần: dữ liệu phục vụ giao dịch đang diễn ra, dữ liệu cần cho bảo hành/hỗ trợ khi có cơ sở, dữ liệu cần cho nghĩa vụ lưu giữ cụ thể và dữ liệu tùy chọn cho phân tích. Mỗi phần có thể có hạn lưu và mức truy cập khác nhau.

Đối với backup, cần thiết kế lịch xóa/ghi đè và quy trình khôi phục sao cho dữ liệu đã hết hạn không được âm thầm đưa trở lại môi trường hoạt động. Cần ghi nhận các giới hạn kỹ thuật và pháp lý về xóa với minh bạch phù hợp.

### 7.2. Khi quyết định chia sẻ

Ví dụ đối tác giao hàng cần tên người nhận, điểm giao và phương thức liên hệ; họ thường không cần toàn bộ lịch sử mua sắm hoặc phân tích hành vi của người đặt. Việc dữ liệu được chuyển qua HTTPS không tự làm cho **số trường chia sẻ** trở nên cần thiết. Đánh giá phải xem cả cách đối tác sử dụng, lưu giữ và chia sẻ tiếp.

## 8. Phân tích phương án thay thế một cách có cấu trúc

Để tránh lập luận cảm tính, lập bảng cho **ít nhất hai hoặc ba phương án**, trong đó có phương án ít xâm lấn hơn và phương án không xử lý dữ liệu khi thực tế khả thi.

### 8.1. Mẫu bảng so sánh

| Tiêu chí | A — Không thu dữ liệu mới | B — Thu tối thiểu | C — Thu dữ liệu chi tiết |
| --- | --- | --- | --- |
| Mục tiêu đạt được | Kết quả có thể giảm, cần mô tả cụ thể | Đạt phần lớn mục tiêu hợp lý | Có thể tăng độ chính xác/chức năng |
| Dữ liệu xử lý | Dữ liệu sẵn có hoặc đầu vào thủ công | Nhóm dữ liệu, sự kiện có chọn lọc, dữ liệu theo phiên | Dữ liệu thô, lịch sử chi tiết, định danh ổn định |
| Khả năng nhận diện | Thường thấp hơn nếu không phát sinh liên kết mới | Phụ thuộc cách thiết kế mã tham chiếu và mức tổng hợp | Thường tăng nếu gắn ID xuyên phiên |
| Bên nhận | Hạn chế | Chỉ thành phần cần thiết | Có thể cần thêm nền tảng phân tích/bên thứ ba |
| Tác động riêng tư | Cần đánh giá nhưng thường ít hoạt động xử lý hơn | Có thể cân bằng mục tiêu và quyền riêng tư | Cần biện minh cao và kiểm soát mạnh hơn |
| Chi phí/khả thi | Có thể phải cải tiến UX | Có thêm công việc thiết kế và kiểm thử | Có thể thuận tiện cho analytics nhưng tăng trách nhiệm và rủi ro |
| Quyết định | Chấp nhận nếu đủ đáp ứng mục đích | Ưu tiên khi đủ đáp ứng mục đích | Chỉ xem xét nếu phần tăng thêm thực sự cần, hợp lệ và tương xứng |

Kết luận cần giải thích **vì sao phương án ít xâm lấn hơn không đáp ứng**, nếu nhóm chọn cách xử lý nhiều dữ liệu hơn. Không thể chỉ viết “phương án C chính xác hơn” mà không cho biết chính xác hơn bao nhiêu, có ý nghĩa gì và ảnh hưởng quyền riêng tư tăng như thế nào.

### 8.2. Cách thu thập bằng chứng

- **Thử nghiệm chức năng với dữ liệu giả hoặc dữ liệu đã được phép sử dụng:** Đo phương án ít dữ liệu có đáp ứng mục tiêu thực tế không.
- **Ngưỡng chất lượng từ yêu cầu sản phẩm:** Xác định trước mức độ chính xác/tốc độ tối thiểu cần thiết, tránh đặt ngưỡng sau khi đã chọn giải pháp nhiều dữ liệu.
- **Đo phạm vi dữ liệu:** Bao nhiêu trường, bao nhiêu phiên, bao nhiêu ngày, có định danh trực tiếp không.
- **Đánh giá rủi ro:** Xem kịch bản lộ, truy cập sai, tái định danh, sử dụng sai mục đích, kết quả dự đoán sai.
- **Khả năng hỗ trợ quyền:** Có thể tìm, xuất, sửa, xóa theo yêu cầu hợp lệ và xử lý dữ liệu bên thứ ba không.
- **Ý kiến người liên quan:** Khi phù hợp, tham vấn đại diện người dùng, nhóm bị ảnh hưởng, nhân sự quản trị dữ liệu và người chuyên trách quyền riêng tư.

## 9. Ví dụ chi tiết: ứng dụng giao hàng xin quyền vị trí

Giả sử ứng dụng muốn giúp người mua chọn nhanh địa chỉ nhận hàng. Phương án ban đầu là xin quyền GPS chính xác và chạy nền từ lúc mở app, giữ lịch sử vị trí 12 tháng để “cải thiện đề xuất”.

### 9.1. Tách mục đích

| Thành phần | Mục đích được đề xuất | Nhận định ban đầu |
| --- | --- | --- |
| Gợi ý địa chỉ hiện tại | Điền gần đúng địa chỉ trên biểu mẫu | Có thể có nhu cầu xử lý vị trí, nhưng không nhất thiết cần GPS nền. |
| Theo dõi tài xế giao hàng | Cập nhật trạng thái giao đơn | Đây là luồng khác, chủ thể và phạm vi quyền khác; cần đánh giá riêng. |
| Phân tích cửa hàng phù hợp | Tổng hợp nhu cầu theo khu vực | Có thể xử lý dữ liệu theo vùng thay vì theo dõi cá nhân liên tục. |
| Gợi ý quảng cáo dựa trên hành trình | Lập hồ sơ vị trí | Là mục đích riêng; không được mượn lý do “giao hàng” để biện minh. |

### 9.2. So sánh ba phương án

| Phương án | Khả năng đạt mục tiêu gợi ý địa chỉ | Dữ liệu và tác động | Quyết định sơ bộ |
| --- | --- | --- | --- |
| **A. Nhập địa chỉ thủ công** | Đạt chức năng đặt hàng, nhưng có thể tốn thao tác | Không yêu cầu GPS; người dùng chủ động cung cấp địa chỉ cần giao | Cần giữ làm lựa chọn cơ bản. |
| **B. Vị trí khi người dùng bấm “Dùng vị trí hiện tại”** | Hỗ trợ điền nhanh, có thể cần người dùng xác nhận | Chỉ truy cập tại thời điểm cần; không cần tự lưu lịch sử liên tục | Có cơ sở để xem xét chấp thuận khi các điều kiện khác được đáp ứng. |
| **C. GPS chính xác luôn bật ở nền, lưu 12 tháng** | Không chứng minh được lợi ích bổ sung đáng kể cho việc điền địa chỉ | Lộ lịch trình dài hạn; tăng rủi ro theo dõi và tái sử dụng | Không vượt qua đánh giá cần thiết/tương xứng cho mục đích này theo dữ kiện giả định. |

### 9.3. Thiết kế thay thế

1. Mặc định hiển thị **nhập địa chỉ** và chọn trên bản đồ, không yêu cầu GPS khi mở ứng dụng.
2. Khi người dùng bấm **Dùng vị trí hiện tại**, giải thích ngắn, xin phạm vi quyền phù hợp với tính năng và kiểm tra lựa chọn đã cấp.
3. Ưu tiên mức độ chính xác đủ dùng; nếu cần tọa độ chính xác cho điểm đón cụ thể thì giải thích tại thời điểm cần.
4. Hiển thị địa chỉ gợi ý để người dùng sửa hoặc xác nhận.
5. Không kích hoạt thu vị trí nền chỉ để điền biểu mẫu.
6. Không đưa tọa độ chính xác vào log, SDK marketing, ticket hỗ trợ hoặc kho phân tích theo mặc định.
7. Chỉ lưu phần địa chỉ cần cho đơn hàng và xóa dữ liệu vị trí tạm khi không còn mục đích.

**Kết luận mẫu:** “Cần xử lý vị trí trong phiên khi người dùng chủ động yêu cầu để gợi ý địa chỉ; không có bằng chứng tính cần thiết của GPS nền và lưu lịch sử 12 tháng cho mục đích này. Chọn phương án B cùng lựa chọn nhập tay A, giới hạn phạm vi, truy cập, bên nhận và retention.” Đây là kết luận dựa trên giả định ví dụ, không thay thế kiểm tra luật hoặc ứng dụng thực tế.

## 10. Ví dụ dữ liệu trẻ em và dữ liệu nhạy cảm

### 10.1. Phân tích hiệu quả học tập

Một nền tảng học dành cho học sinh muốn đo xem bài nào khó để giáo viên hỗ trợ. Phương án ban đầu ghi **mọi thao tác chuột, thời điểm mở trang, nội dung chat, vị trí và định danh ổn định**, rồi lưu vô thời hạn.

**Kiểm tra cần thiết:** Để xác định bài khó, có thể chỉ cần số lần thử và kết quả theo câu hỏi, tổng hợp theo lớp hoặc nhóm đủ lớn. Không thấy lý do cần GPS, nội dung chat riêng tư hoặc liên kết lịch sử duyệt từ nhiều dịch vụ. Khi cần hỗ trợ một học sinh cụ thể, giáo viên được phân quyền có thể xem tiến độ theo mục đích, không cần kho tracking toàn bộ hành vi.

**Kiểm tra tương xứng:** Trẻ em có thể chịu tác động lâu dài từ việc lập hồ sơ, xếp nhãn năng lực hoặc dự đoán sức khỏe tâm lý. Cần xem kỳ vọng của trẻ/người đại diện, tính minh bạch phù hợp độ tuổi, quyền người học, nguy cơ lộ hồ sơ và quyền xem của giáo viên/đối tác. Không nên đưa dữ liệu trẻ em vào quảng cáo chỉ vì SDK analytics đang có sẵn.

**Thiết kế có thể chấp nhận để đánh giá tiếp:** Thu kết quả học tập thật sự cần, dùng mã tham chiếu trong xử lý kỹ thuật, tổng hợp cho dashboard cấp lớp, phân quyền giáo viên theo lớp, hạn chế thời gian lưu sự kiện chi tiết, kiểm thử tái định danh ở nhóm nhỏ và thiết lập quy trình xử lý quyền của trẻ/người đại diện theo pháp luật.

### 10.2. Ứng dụng sức khỏe: dữ liệu chỉ cần ở phạm vi nào?

Giả sử ứng dụng nhắc lịch uống thuốc muốn xin toàn bộ bệnh án để gửi nhắc nhở. Cần hỏi: liệu chỉ **tên thuốc, lịch uống và thông báo do người dùng tự thiết lập** có đủ không? Nếu đủ, thu toàn bộ chẩn đoán, lịch xét nghiệm, danh bạ người thân là vượt nhu cầu. Ngay cả với dữ liệu thuốc cần thiết, việc đưa nguyên tên bệnh vào thông báo trên màn hình khóa có thể làm lộ thông tin riêng tư.

Biện pháp tương xứng có thể gồm xử lý lịch cục bộ, thông báo chung không hiện chi tiết nhạy cảm, bảo vệ bản lưu, giới hạn quyền truy cập và cơ chế xóa. Khi có nhu cầu kết nối hồ sơ y tế, cần đánh giá riêng cơ sở xử lý, người nhận và rủi ro với từng loại thông tin.

## 11. Đánh giá tác động đến quyền và lợi ích của cá nhân

DPIA/PIA không nên dừng ở rủi ro “server có thể bị hack”. Cần xem **hậu quả đến người thật** nếu dữ liệu bị lộ, sai lệch, sử dụng ngoài mục đích hoặc nếu hệ thống đưa ra kết luận không chính xác.

| Loại tác động | Tình huống minh họa | Điều cần xem xét |
| --- | --- | --- |
| **Mất bí mật đời tư** | Lộ địa chỉ, kết quả khám, lịch sử tìm kiếm | Ai có thể biết điều gì, đối tượng có nhận diện được không? |
| **Theo dõi và mất quyền tự quyết** | GPS hoặc hành vi truy cập liên tục được liên kết | Người dùng có lựa chọn thực chất, biết về theo dõi và giới hạn được phạm vi không? |
| **Thiệt hại tài chính và gian lận** | Lộ giấy tờ định danh, thông tin tài chính | Dữ liệu có thể được dùng để mạo danh, chiếm đoạt hay lừa đảo không? |
| **Kỳ thị hoặc ảnh hưởng cơ hội** | Hồ sơ sức khỏe, dự đoán kết quả học tập, xếp hạng cá nhân | Có quyết định ảnh hưởng đến việc làm, giáo dục, dịch vụ hoặc đối xử công bằng không? |
| **An toàn thể chất** | Công khai địa chỉ nơi trú ẩn hoặc vị trí chi tiết | Có nguy cơ bị tìm kiếm, quấy rối hoặc bạo lực không? |
| **Tác động với trẻ em/người yếu thế** | Lưu hồ sơ học tập, hành vi, vị trí dài hạn | Tổn hại có thể kéo dài và khó khắc phục; ai có quyền đại diện và hỗ trợ? |
| **Mất tính chính xác/toàn vẹn** | Sai hồ sơ y tế, dữ liệu bị gắn nhầm người | Có dẫn tới quyết định hoặc hành động sai ảnh hưởng người liên quan không? |
| **Không thực hiện được quyền** | Dữ liệu nằm ở nhiều nhà cung cấp không thể xác định | Có tìm, truy xuất, sửa, hạn chế hoặc xóa theo quy định được không? |

Đánh giá nên ghi cả **mức độ nghiêm trọng** và **khả năng xảy ra** theo phương pháp nhất quán; đối với rủi ro hiếm nhưng gây hại cực kỳ lớn, vẫn cần xem xét và kiểm soát phù hợp. Đừng dùng số lượng lớn người bị ảnh hưởng như tiêu chí duy nhất: dữ liệu của một người có thể gây hậu quả nghiêm trọng.

## 12. Rủi ro ban đầu, biện pháp kiểm soát và rủi ro còn lại

Đánh giá tính tương xứng có thể thay đổi khi có những biện pháp giảm thiểu thực chất. Nhưng **không được dùng biện pháp bảo vệ để bỏ qua câu hỏi tính cần thiết**.

| Rủi ro được nhận diện | Biện pháp giảm thiểu | Giới hạn cần thừa nhận |
| --- | --- | --- |
| GPS chính xác liên tục tiết lộ hành trình | Chỉ truy cập khi dùng chức năng, giảm độ chính xác, không lưu lịch sử | Vị trí gần đúng qua nhiều ngày vẫn có thể cho thấy thói quen. |
| Truy cập quá rộng dữ liệu sức khỏe | Phân quyền theo vai trò/mục đích, mã hóa trường, audit | Người có quyền hợp lệ vẫn có thể lạm dụng; cần giám sát và quy trình xử lý. |
| Analytics liên kết người dùng lâu dài | Dùng dữ liệu tổng hợp, giảm định danh, giới hạn retention | Nhóm nhỏ hoặc nhiều nguồn có thể khiến dữ liệu tái định danh. |
| Dữ liệu trẻ em bị chia sẻ ngoài mục đích | Không gửi SDK quảng cáo, kiểm soát API, giới hạn đối tác | Có thể còn rủi ro từ log, backup, quyền người dùng khác. |
| Bản xuất CSV chứa dữ liệu cá nhân | Chặn xuất hàng loạt mặc định, phê duyệt quyền, thời hạn hết hiệu lực | File đã tải có thể bị sao chép; cần chính sách sử dụng và giám sát. |
| Yêu cầu xóa bỏ sót bản sao | Data lineage, retention, quy trình xử lý backup/đối tác | Một số bản lưu có thể còn thời hạn nghĩa vụ hợp lệ; cần ghi nhận rõ. |

### 12.1. Phân biệt ba trạng thái quyết định

- **Phải thay đổi/loại bỏ:** Dữ liệu hoặc hoạt động không cần thiết, không có cơ sở xử lý phù hợp, mục đích quá mơ hồ hoặc xâm lấn vượt mức có thể biện minh.
- **Có thể triển khai kèm điều kiện:** Hoạt động cần thiết, phạm vi được giảm, kiểm soát đã định nghĩa, rủi ro còn lại có thể được chấp nhận trong khuôn khổ áp dụng và điều kiện được kiểm chứng trước go-live.
- **Chưa thể quyết định:** Thiếu bản đồ dữ liệu, bằng chứng phương án thay thế, thông tin SDK, đánh giá pháp lý hoặc chưa biết rủi ro có thể giảm đến đâu.

Quyết định “chấp nhận rủi ro” về mặt nội bộ **không cho phép vượt qua yêu cầu pháp luật bắt buộc**. Nếu mức rủi ro còn lại cao hoặc quy định yêu cầu thủ tục đặc biệt, cần chuyển cấp, tham vấn hoặc thực hiện bước tiếp theo theo khuôn khổ áp dụng trước khi triển khai.

## 13. Mẫu ghi nhận đánh giá có thể áp dụng trong dự án

Một kết luận kiểu “đã review DPIA” không đủ để người khác kiểm tra. Nên có bản ghi cho từng mục đích/hoạt động quan trọng, lưu cùng tài liệu thiết kế và người có thẩm quyền phê duyệt.

### 13.1. Ví dụ YAML minh họa

```yaml
assessment_id: DPIA-DEMO-004
feature: suggest_delivery_address
purpose: goi_y_dia_chi_theo_yeu_cau_nguoi_dung
legal_basis_review:
  status: needs_jurisdiction_specific_confirmation
data_subjects: [customers]
data_categories: [approximate_location]
collection_trigger: user_taps_use_current_location
frequency: on_demand
retention:
  temporary_location: until_suggestion_confirmed_or_session_ends
sharing:
  third_party: only_if_necessary_and_reviewed
alternatives:
  - manual_address_entry
  - approximate_location_on_demand
  - precise_background_tracking
selected_option: approximate_location_on_demand
necessity:
  decision: justified_for_optional_address_suggestion
  rationale: reduces_manual_steps_without_continuous_tracking
proportionality:
  decision: conditionally_acceptable
  safeguards:
    - manual_entry_remains_available
    - no_background_location
    - no_raw_location_in_logs
    - strict_access_and_retention
residual_risks:
  - inference_from_short_lived_location
required_actions:
  - validate_network_payloads
  - confirm_third_party_processing
  - review_access_and_deletion_flow
owner: product_privacy_engineering
approval: pending
reassessment_trigger: new_tracking_purpose_or_data_recipient
```

**Đây là dữ liệu giả để học tập.** Các giá trị như `approved`, `conditionally_acceptable` hay thời hạn lưu là quyết định nội bộ minh họa, không tự bảo đảm tuân thủ pháp luật. Việc thiếu cơ sở xử lý đã xác nhận phải được xử lý trước khi đưa hoạt động tương ứng vào vận hành.

### 13.2. Bằng chứng cần liên kết vào bản ghi

- Sơ đồ luồng dữ liệu và danh mục trường theo từng mục đích.
- Tài liệu yêu cầu tính năng và lý do không thể bỏ trường dữ liệu.
- Kết quả so sánh phương án thay thế; thước đo hiệu quả đã thống nhất.
- Cấu hình SDK, quyền truy cập, chính sách log, retention, hợp đồng hoặc thông tin bên nhận.
- Rủi ro và hậu quả với chủ thể, gồm cả người dễ bị tổn thương khi liên quan.
- Danh sách biện pháp cần hoàn thành trước triển khai và kết quả kiểm thử.
- Ý kiến đầu mối privacy/pháp lý, quyết định của người có thẩm quyền và ngày cần rà soát lại.

**Không đưa dữ liệu cá nhân thật vào bản đánh giá** nếu chỉ cần mô tả schema, số lượng ước tính và một vài ví dụ giả. Bản DPIA/PIA cũng có thể chứa thông tin nhạy cảm về hệ thống và rủi ro, cần phân quyền truy cập và quản lý phiên bản.

## 14. Ví dụ kiểm soát tự động ở quy trình phát triển

Kiểm tra bằng con người là thiết yếu, nhưng có thể dùng công cụ hỗ trợ phát hiện các trường mới chưa được đánh giá. Ví dụ dưới đây là **pseudocode TypeScript** để gợi ý yêu cầu rà soát, không phải bộ máy quyết định hợp pháp hay tương xứng:

```ts
type ReviewResult = "review_required" | "ready_for_human_review";

interface ProcessingChange {
  newPurpose: boolean;
  newSensitiveField: boolean;
  involvesChildren: boolean;
  expandsRecipients: boolean;
  increasesRetention: boolean;
  enablesBackgroundCollection: boolean;
  alternativesDocumented: boolean;
  necessityRationaleDocumented: boolean;
  proportionalityRationaleDocumented: boolean;
}

function checkDpiaEvidence(change: ProcessingChange): ReviewResult {
  const materialChange =
    change.newPurpose ||
    change.newSensitiveField ||
    change.involvesChildren ||
    change.expandsRecipients ||
    change.increasesRetention ||
    change.enablesBackgroundCollection;

  if (
    materialChange ||
    !change.alternativesDocumented ||
    !change.necessityRationaleDocumented ||
    !change.proportionalityRationaleDocumented
  ) {
    return "review_required";
  }

  return "ready_for_human_review";
}
```

Kết quả `ready_for_human_review` nghĩa là có các phần tài liệu tối thiểu để người có thẩm quyền xem xét, **không phải đã đạt yêu cầu**. Các cờ phải xuất phát từ nguồn đáng tin cậy trong quy trình thay đổi thiết kế. Trường hợp tăng rủi ro có thể nằm ngoài danh sách này, nên code review và rà soát quyền riêng tư vẫn cần thiết.

### 14.1. Các điểm chặn trong vòng đời phát triển

1. **Khi xác định yêu cầu:** Mỗi mục đích xử lý mới phải có chủ sở hữu và bảng trường dữ liệu.
2. **Khi review thiết kế:** So sánh phương án ít xâm lấn; rà soát tính cần thiết và phạm vi truy cập/chia sẻ.
3. **Khi sửa schema hoặc API:** Kiểm tra trường mới, nguồn dữ liệu mới, thay đổi đối tượng nhận, SDK và retention.
4. **Trước phát hành:** Xác minh biện pháp giảm thiểu bằng test chức năng, quyền truy cập, network và dữ liệu trong log.
5. **Sau phát hành:** Theo dõi rủi ro thực tế, phát hiện thu thập ngoài dự tính, phản hồi yêu cầu người dùng và đánh giá lại khi thay đổi.

## 15. Vai trò và trách nhiệm trong đánh giá

Tính cần thiết và tương xứng không nên do một nhóm tự tuyên bố. Các bên nhìn thấy những khía cạnh khác nhau:

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Product owner** | Xác định mục đích, lợi ích hợp lệ, yêu cầu chức năng và tiêu chí thành công. |
| **Kỹ thuật/kiến trúc** | Vẽ luồng dữ liệu, đưa phương án ít xâm lấn, đánh giá khả thi và triển khai kiểm soát. |
| **Data/analytics** | Chứng minh mức chi tiết, độ chính xác, khả năng tổng hợp thực sự cần để trả lời câu hỏi phân tích. |
| **Security** | Đánh giá truy cập, truyền/lưu, lạm dụng quyền, rò rỉ, kiểm soát và nguy cơ còn lại. |
| **Privacy/DPO hoặc đầu mối bảo vệ dữ liệu** | Rà soát tác động đến quyền của cá nhân, tính cần thiết/tương xứng, mục đích và biện pháp bảo vệ. |
| **Pháp lý/tuân thủ** | Xác định cơ sở xử lý, yêu cầu với dữ liệu nhạy cảm/trẻ em, nghĩa vụ đặc thù và thủ tục áp dụng. |
| **Bên vận hành/nhà cung cấp** | Xác nhận cấu hình xử lý thực tế, trường nhận, retention, quyền truy cập và khả năng xóa. |
| **Người phê duyệt có thẩm quyền** | Ra quyết định có điều kiện dựa trên hồ sơ, chấp nhận hoặc yêu cầu xử lý rủi ro trong phạm vi pháp luật. |

Nếu thành phần dữ liệu hoặc luồng xử lý chưa được mô tả đủ, nhóm privacy không thể đánh giá chỉ dựa trên tên tính năng. Ngược lại, đội kỹ thuật cần nhận được quyết định cụ thể như **bỏ trường GPS nền**, **tắt capture body trong APM**, **giảm retention**, thay vì nhận xét chung “cần bảo mật tốt hơn”.

## 16. Những lỗi thường gặp khi đánh giá

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Cần để cải thiện sản phẩm” là toàn bộ lý do | Mục đích mơ hồ, khó xác định giới hạn | Viết mục tiêu cụ thể và chỉ số thực sự cần. |
| Nhầm “hữu ích” với “cần thiết” | Thu thêm trường/dữ liệu lâu dài không phục vụ chức năng | Thử bỏ trường hoặc thay bằng dữ liệu tổng hợp. |
| Chỉ so sánh giữa hai biến thể cùng xâm lấn | Bỏ sót giải pháp không thu hoặc xử lý cục bộ | Đưa phương án ít dữ liệu và phương án không xử lý vào bảng so sánh. |
| Có sự đồng ý nên mặc định được thu mọi thứ | Bỏ qua giới hạn mục đích, sự cần thiết và các điều kiện pháp lý khác | Đánh giá từng mục đích và loại dữ liệu độc lập. |
| Mã hóa mạnh được xem là đủ tương xứng | Vẫn có lạm dụng quyền, profiling, chia sẻ sai mục đích | Xem toàn bộ can thiệp đến quyền, không chỉ an ninh lưu trữ. |
| Đánh giá “ứng dụng” thay vì từng hoạt động | Gộp giao hàng, marketing, analytics và đo lường vào một lý do | Chia nhỏ theo mục đích và người nhận. |
| Chỉ tính dữ liệu database chính | Bỏ sót SDK, log, cache, export, queue và backup | Lập bản đồ dữ liệu đầy đủ trước kết luận. |
| Quyết định retention “càng lâu càng tốt” | Gia tăng nguy cơ và khó thực hiện xóa | Xác định thời hạn từ mục đích, nghĩa vụ và cơ chế xóa. |
| Đánh giá rủi ro chỉ cho tổ chức | Bỏ qua tác động kỳ thị, theo dõi, mất an toàn với cá nhân | Dùng bảng hậu quả cho chủ thể dữ liệu. |
| Sử dụng một tổng điểm để tự phê duyệt | Bỏ sót điều kiện bắt buộc, rủi ro hiếm nhưng nghiêm trọng | Giữ lập luận định tính và đường chuyển cấp có thẩm quyền. |
| Không xem xét lại khi thêm SDK/mục đích | Quyết định cũ không còn phản ánh xử lý thực tế | Gắn trigger đánh giá lại vào thay đổi sản phẩm. |
| “Không thể xóa ở nhà cung cấp” nhưng vẫn chia sẻ | Mất khả năng kiểm soát vòng đời dữ liệu và thực hiện quyền | Đánh giá lại nhà cung cấp, hợp đồng và kiến trúc chia sẻ. |

## 17. Bài tập tình huống: đo mức độ gắn bó trong ứng dụng học tập

Một nền tảng học ngoại ngữ phục vụ cả người lớn và học sinh muốn tăng tỷ lệ hoàn thành khóa học. Nhóm sản phẩm đề xuất:

- Theo dõi mọi lần chạm, thời điểm mở ứng dụng và toàn bộ nội dung nhập vào bài tập.
- Gửi sự kiện gắn email, mã thiết bị và vị trí GPS chính xác đến một SDK analytics bên ngoài.
- Giữ dữ liệu thô trong năm năm để có thể huấn luyện mô hình dự đoán.
- Tạo nhãn “nguy cơ bỏ học” để giáo viên và nhân viên chăm sóc khách hàng xem.
- Hiển thị màn hình “Đồng ý cải thiện trải nghiệm” trước khi sử dụng, không có lựa chọn theo mục đích.

**Yêu cầu:**

1. Viết lại mục đích thành một hoặc hai câu cụ thể, có thể đo được.
2. Xác định trường/hoạt động nào chưa được chứng minh là cần thiết.
3. Đề xuất ít nhất hai phương án ít xâm lấn hơn nhưng vẫn hỗ trợ mục đích.
4. Chỉ ra những yếu tố ảnh hưởng tính tương xứng, nhất là với dữ liệu trẻ em và nhãn suy luận.
5. Nêu biện pháp giảm thiểu, rủi ro còn lại và điều kiện trước khi triển khai.

### Hướng giải tham khảo

**(1) Mục đích:** “Đo tỷ lệ học viên hoàn thành từng bài và nhận diện dạng bài thường bị bỏ dở để cải thiện nội dung”, hoặc “Gợi ý bài ôn tập từ kết quả trả lời trong khóa đang học”. Đây là những mục đích có thể xem xét riêng; không gộp quảng cáo và theo dõi vị trí.

**(2) Tính cần thiết:** GPS chính xác, định danh thiết bị xuyên ứng dụng, toàn bộ thao tác và nội dung tự do, lưu dữ liệu thô năm năm chưa có bằng chứng cần cho việc tính tỷ lệ hoàn thành. Việc huấn luyện mô hình trong tương lai là mục đích khác phải được xác định và đánh giá riêng. Email có thể chỉ cần để quản lý tài khoản, không nhất thiết xuất hiện trong mọi sự kiện phân tích.

**(3) Phương án thay thế:** (A) Đo số lượt bắt đầu/hoàn thành bài theo phiên bản nội dung và nhóm đủ lớn, không dùng định danh trực tiếp. (B) Với chức năng gợi ý cá nhân, chỉ xử lý kết quả câu hỏi cần thiết trong khóa học, theo phạm vi tài khoản và thời hạn xác định; xem xét xử lý tại thiết bị hoặc dữ liệu được giảm chi tiết.

**(4) Tính tương xứng:** Có trẻ em, khả năng lập hồ sơ dài hạn, dữ liệu nhập tự do có thể chứa nội dung nhạy cảm, suy luận “nguy cơ bỏ học” có thể sai và ảnh hưởng cách giáo viên đối xử, nhà cung cấp analytics có thể liên kết định danh với nguồn khác. Giao diện đồng ý chung không tự chứng minh phạm vi xử lý tương xứng.

**(5) Biện pháp và kết luận:** Tách mục đích, giảm trường và tần suất, bỏ GPS, giới hạn người xem nhãn dự đoán, đánh giá sai lệch, tổng hợp báo cáo, xác định retention ngắn theo chức năng và rà soát nhà cung cấp. Dữ liệu cá nhân trẻ em phải được xem xét theo nghĩa vụ và quyền phù hợp. **Chưa chấp thuận phương án ban đầu**; chỉ xem xét triển khai biến thể ít xâm lấn sau khi xác định cơ sở xử lý, chứng minh tính cần thiết, kiểm thử kiểm soát và xử lý rủi ro còn lại.

## 18. Checklist đánh giá tính cần thiết và tương xứng

- [ ] Mục đích đã được mô tả cụ thể, có kết quả đo được và không gộp các mục đích độc lập.
- [ ] Đã xác định cơ sở xử lý, giới hạn pháp luật và thủ tục riêng khi liên quan dữ liệu nhạy cảm hoặc trẻ em.
- [ ] Đã xác định đúng chủ thể dữ liệu, nhóm dễ bị tổn thương và người khác có thể bị ảnh hưởng.
- [ ] Có bản đồ dữ liệu từ nguồn đến API, SDK, log, phân tích, bên thứ ba, lưu giữ và xóa.
- [ ] Mỗi loại dữ liệu có lý do cần thiết rõ ràng; không thu chỉ vì thuận tiện hoặc “dùng sau”.
- [ ] Đã kiểm tra khả năng giảm độ chi tiết, tần suất, thời điểm, liên kết định danh và thời gian giữ.
- [ ] Đã so sánh phương án không thu hoặc thu tối thiểu với phương án xử lý nhiều dữ liệu hơn.
- [ ] Đã nêu bằng chứng vì sao phương án ít xâm lấn không đủ nếu chọn phương án rộng hơn.
- [ ] Đã đánh giá mức can thiệp, kỳ vọng người dùng, quyền từ chối/rút lại và hậu quả đối với con người.
- [ ] Đã phân tích dữ liệu trẻ em, dữ liệu sức khỏe, vị trí, sinh trắc, suy luận và nguy cơ tái định danh khi liên quan.
- [ ] Đã giới hạn vai trò truy cập, đối tác nhận dữ liệu và việc sử dụng dữ liệu cho mục đích khác.
- [ ] Có kiểm soát kỹ thuật phù hợp: mã hóa, masking/giả danh, xử lý cục bộ, log tối thiểu và kiểm toán.
- [ ] Có thời hạn lưu rõ cho dữ liệu thô, bản tổng hợp, log, cache, backup và bản xuất.
- [ ] Có quy trình hỗ trợ quyền của chủ thể, bao gồm truy cập, sửa, hạn chế hoặc xóa khi áp dụng.
- [ ] Rủi ro ban đầu, kiểm soát, rủi ro còn lại và điều kiện triển khai được ghi riêng.
- [ ] Có chủ sở hữu, người rà soát privacy/pháp lý, bằng chứng, phiên bản và phê duyệt có thẩm quyền.
- [ ] Có điều kiện đánh giá lại khi bổ sung mục đích, trường dữ liệu, đối tác, thuật toán hoặc thời hạn lưu.
- [ ] Có kiểm thử thực tế để xác minh dữ liệu được thu và chia sẻ đúng như tài liệu DPIA/PIA.

## 19. Ghi nhớ

**Đánh giá tính cần thiết và tương xứng là quá trình chứng minh hoạt động xử lý dữ liệu được giới hạn đúng với mục đích và quyền của người liên quan.** Tính cần thiết hỏi liệu có phải xử lý dữ liệu này, ở mức chi tiết và thời gian đó, để đạt mục tiêu hợp lệ hay không; tính tương xứng hỏi cách xử lý đã hạn chế can thiệp đến quyền riêng tư đến mức hợp lý và được bảo vệ đủ chưa. Cả hai đòi hỏi so sánh phương án thay thế, bằng chứng, đánh giá hậu quả cho con người và quyết định có thể giải trình. Mã hóa, phân quyền và sự đồng ý không tự biện minh cho việc thu thập thừa hoặc sử dụng ngoài mục đích. Phương pháp này là một phần thiết yếu của **Privacy by Design**, giúp tổ chức bảo vệ dữ liệu cá nhân từ khi xác định nhu cầu, thiết kế thu thập, chia sẻ đến lúc xóa và xử lý yêu cầu của chủ thể dữ liệu.
