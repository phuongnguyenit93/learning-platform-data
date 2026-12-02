# Khi nào cần đánh giá tác động

> **Chương:** DPIA và PIA  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và quyền của chủ thể dữ liệu; thực hành Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **PIA** (*Privacy Impact Assessment*) và **DPIA** (*Data Protection Impact Assessment*) và giải thích vì sao quyết định đánh giá phải được đưa ra **trước** khi triển khai hoạt động xử lý.
2. Nhận diện những tình huống có khả năng gây **rủi ro cao đối với quyền và lợi ích của cá nhân**, chẳng hạn theo dõi quy mô lớn, hồ sơ hóa hành vi, quyết định tự động có tác động đáng kể hoặc xử lý dữ liệu nhạy cảm.
3. Thực hiện **sàng lọc DPIA/PIA** cho dự án mới, sự thay đổi về mục đích, quy mô, dữ liệu, công nghệ, người nhận hoặc vòng đời lưu giữ.
4. Phân biệt **nghĩa vụ pháp lý phải đánh giá**, **đánh giá dựa trên rủi ro** và **đánh giá tự nguyện theo chính sách tổ chức**.
5. Ghi lại được căn cứ quyết định “cần/không cần DPIA đầy đủ”, trách nhiệm phê duyệt, mốc xem xét lại và các kiểm soát cần làm ngay.
6. Liên hệ quyết định đánh giá với **giảm thu thập, minh bạch, quyền chủ thể, chia sẻ, lưu giữ, xóa** và Privacy by Design.

## 2. PIA và DPIA giải quyết câu hỏi gì?

Một ứng dụng có thể dùng dữ liệu cá nhân đúng chức năng nhưng vẫn gây tác động lớn ngoài dự kiến: kết hợp nguồn dữ liệu khiến một người bị nhận diện, thu thập vị trí quá chi tiết, tự động từ chối dịch vụ, hoặc gửi thông tin cho đối tác mà người dùng không lường trước.

**PIA (đánh giá tác động quyền riêng tư)** là cách xem xét có cấu trúc để xác định hoạt động, sản phẩm hoặc hệ thống có thể ảnh hưởng như thế nào đến quyền riêng tư, kỳ vọng và khả năng kiểm soát dữ liệu của cá nhân; sau đó chọn biện pháp giảm rủi ro và ghi lại trách nhiệm.

**DPIA (đánh giá tác động bảo vệ dữ liệu)** thường chỉ quy trình chính thức hơn, tập trung vào việc xử lý dữ liệu cá nhân và rủi ro cho quyền, lợi ích của chủ thể dữ liệu theo một khuôn khổ pháp luật hoặc tiêu chuẩn cụ thể. Ví dụ, GDPR của Liên minh châu Âu dùng thuật ngữ DPIA và đặt điều kiện thực hiện trước khi xử lý có khả năng gây rủi ro cao. Các quốc gia hoặc lĩnh vực khác có thể có tên biểu mẫu, phạm vi, nghĩa vụ và thời hạn khác.

**Không nên coi hai thuật ngữ là hoàn toàn đồng nhất trong mọi pháp luật.** Trong khóa học này:

- **PIA** là cách nói rộng cho hoạt động đánh giá tác động đến quyền riêng tư, kể cả giai đoạn thiết kế khi chưa chắc có yêu cầu pháp lý về DPIA.
- **DPIA** là đánh giá chuyên sâu về hoạt động xử lý dữ liệu cá nhân, được thực hiện theo yêu cầu pháp lý tương ứng hoặc theo quyết định quản trị rủi ro.
- **Screening (sàng lọc)** là bước ngắn để quyết định có cần đánh giá đầy đủ hay không và vì sao; sàng lọc **không thay thế** DPIA khi DPIA bắt buộc.

### 2.1. Đánh giá rủi ro cho ai?

DPIA/PIA phải nhìn từ góc độ **người bị ảnh hưởng**, không chỉ từ góc độ thiệt hại kinh doanh hay nguy cơ hệ thống bị tấn công.

| Góc nhìn | Câu hỏi ví dụ |
|---|---|
| Bảo mật kỹ thuật | Máy chủ có bị truy cập trái phép, dữ liệu có bị lộ hay sửa không? |
| Quyền riêng tư | Hoạt động xử lý có khiến cá nhân bị theo dõi, phân biệt đối xử, mất khả năng kiểm soát hoặc bị suy luận thông tin nhạy cảm không? |
| Quyền và lợi ích thực tế | Cá nhân có thể bị từ chối cơ hội, thiệt hại tài chính, ảnh hưởng danh tiếng, an toàn hoặc gặp khó khăn khi thực hiện quyền không? |
| Quản trị và tuân thủ | Mục đích, căn cứ xử lý, thông báo, người nhận, lưu giữ và trách nhiệm đã rõ chưa? |

Một hệ thống được **mã hóa rất tốt** vẫn có thể cần DPIA nếu nó thu thập lượng lớn dữ liệu không cần thiết hoặc dùng dữ liệu để tự động quyết định những việc ảnh hưởng lớn đến con người.

## 3. Ba nguồn dẫn đến quyết định phải đánh giá

Không phải hoạt động xử lý nào cũng mặc nhiên phải viết một DPIA chuyên sâu. Nhưng **mọi hoạt động đáng kể nên có cách xác định nhu cầu đánh giá**, phù hợp chính sách và pháp luật áp dụng.

### 3.1. Nguồn 1 — Quy định pháp luật hoặc cơ quan có thẩm quyền

Một khuôn khổ pháp luật có thể:

- Đòi hỏi đánh giá cho **một loại hoạt động xử lý cụ thể**, cho một nhóm dữ liệu hoặc vai trò chủ thể xử lý nhất định.
- Quy định tiêu chí như **rủi ro cao**, đặc điểm dữ liệu, giám sát có hệ thống hoặc sử dụng công nghệ mới.
- Ban hành **danh sách hoạt động cần DPIA**, danh sách được miễn hoặc hướng dẫn ngành.
- Quy định biểu mẫu, hồ sơ, cơ quan tiếp nhận, thời hạn, cách cập nhật và nghĩa vụ tham vấn hoặc thông báo riêng.
- Có thêm thủ tục liên quan **chuyển dữ liệu qua biên giới**, khác hoặc song hành với đánh giá tác động hoạt động xử lý.

**Nguyên tắc:** kiểm tra luật, văn bản hướng dẫn và chính sách hiệu lực **tại thời điểm dự án diễn ra**, theo quốc gia và vai trò xử lý. Không lấy một tiêu chí hay thời hạn của GDPR rồi áp dụng mặc nhiên cho Việt Nam hoặc mọi khu vực khác. Nếu có yêu cầu bắt buộc theo luật, một bảng chấm điểm rủi ro nội bộ thấp **không xóa nghĩa vụ đó**.

### 3.2. Nguồn 2 — Hoạt động có khả năng gây rủi ro cao

Ngay cả khi chưa có tên trong một danh sách pháp lý rõ ràng, nên xem xét DPIA nếu hoạt động có thể làm phát sinh **rủi ro đáng kể cho quyền riêng tư**.

Rủi ro được đánh giá theo **bản chất, phạm vi, bối cảnh và mục đích xử lý**, cùng độ nhạy, đối tượng chịu ảnh hưởng, khả năng xảy ra và mức độ hậu quả. Không thể kết luận chỉ bằng số lượng dòng trong database hoặc số trường dữ liệu.

### 3.3. Nguồn 3 — Chính sách và quyết định Privacy by Design

Tổ chức có thể yêu cầu PIA/đánh giá chuyên sâu khi:

- Phát triển sản phẩm mới dựa trên hành vi người dùng.
- Bắt đầu hợp tác với đối tác xử lý hoặc chia sẻ dữ liệu rộng hơn.
- Thay đổi đáng kể phương pháp định danh, lưu giữ, phân tích hay truy cập.
- Thử một công nghệ chưa có đủ bằng chứng về tính riêng tư.
- Có sự cố, khiếu nại hoặc kiểm toán cho thấy đánh giá cũ không còn phù hợp.

**Đánh giá sớm là một công cụ thiết kế.** Nếu chỉ làm hồ sơ sau khi hệ thống đã thu thập và chia sẻ dữ liệu, khả năng thay đổi kiến trúc, giao diện và quan hệ với đối tác sẽ khó khăn hơn nhiều.

## 4. Những dấu hiệu thường khiến một hoạt động cần DPIA/PIA chuyên sâu

Bảng dưới đây là **tín hiệu sàng lọc**, không phải danh sách pháp lý bắt buộc áp dụng đồng nhất ở mọi nơi.

| Dấu hiệu | Ví dụ | Vì sao đáng đánh giá |
|---|---|---|
| **Đánh giá/chấm điểm con người có hệ thống** | Chấm điểm tín dụng, hồ sơ rủi ro, xếp hạng ứng viên hoặc nhân viên | Có thể tác động cơ hội, quyền lợi, gây thiên lệch và khó phản đối |
| **Quyết định tự động có hậu quả đáng kể** | Hệ thống tự động từ chối khoản vay hoặc quyền sử dụng dịch vụ quan trọng | Khó giải thích, sai sót có thể gây hậu quả nặng và kéo dài |
| **Theo dõi thường xuyên hoặc có hệ thống** | Theo dõi vị trí liên tục, hành vi trên nhiều trang, quan sát nơi công cộng | Có thể tạo chân dung hành vi và gây hiệu ứng giám sát |
| **Xử lý dữ liệu nhạy cảm** | Sức khỏe, sinh trắc học, thông tin tài chính chi tiết hoặc dữ liệu nhạy cảm theo luật áp dụng | Lộ, suy luận hoặc lạm dụng có thể gây thiệt hại đáng kể |
| **Xử lý quy mô lớn** | Phân tích hành vi của lượng lớn khách hàng trong thời gian dài | Gia tăng số người chịu ảnh hưởng, khả năng liên kết và tác động hệ thống |
| **Kết hợp nhiều nguồn dữ liệu** | Ghép lịch sử mua hàng, vị trí, hành vi ứng dụng và dữ liệu từ bên ngoài | Có thể tạo thông tin mới mà người dùng không dự đoán được |
| **Công nghệ hoặc cách dùng mới** | Nhận diện khuôn mặt, AI suy luận thuộc tính, hệ thống sensor mới | Rủi ro và khả năng giải thích/kiểm chứng chưa rõ |
| **Người dễ bị tổn thương hoặc phụ thuộc** | Trẻ em, bệnh nhân, người lao động trong quan hệ quyền lực không cân bằng | Khả năng từ chối, tự bảo vệ hoặc thực hiện quyền có thể hạn chế |
| **Không có lựa chọn thực chất** | Dịch vụ thiết yếu buộc người dùng chịu theo dõi quá mức | Người dùng khó tránh tác động hoặc thay đổi quyết định |
| **Chia sẻ nhiều bên / xuyên biên giới** | Chuyển hồ sơ cá nhân cho nhiều nhà cung cấp hoặc công ty liên kết ở nước khác | Khó kiểm soát người nhận, bản sao, quyền và việc thực hiện xóa |
| **Lưu trữ kéo dài hoặc khó xóa** | Hồ sơ chi tiết giữ vô hạn, nhiều bản sao hoặc dữ liệu dùng huấn luyện mô hình | Tăng thời gian phơi nhiễm và khó thực hiện quyền chủ thể |
| **Hành vi không phù hợp kỳ vọng** | Dùng dữ liệu giao hàng cho quảng cáo hoặc suy luận đời sống riêng tư | Có thể là thay đổi mục đích và phá vỡ minh bạch ban đầu |

**Không phải cứ xuất hiện một dấu hiệu là kết luận pháp lý giống nhau ở mọi khu vực.** Mặt khác, nhiều dấu hiệu vừa phải có thể kết hợp thành rủi ro cao. Ví dụ, một tập dữ liệu không quá lớn nhưng kết hợp **sinh trắc học, trẻ em và quyết định tự động** vẫn cần đánh giá nghiêm túc.

### 4.1. “Quy mô lớn” không chỉ là một con số

Để nhận biết quy mô, xem đồng thời:

- Số cá nhân hoặc tỷ lệ dân số liên quan.
- Lượng và mức độ chi tiết của dữ liệu về mỗi người.
- Thời gian xử lý, tần suất và khả năng theo dõi liên tục.
- Độ rộng khu vực địa lý, kênh, tổ chức và người nhận.
- Khả năng kết hợp các bản ghi để suy ra hồ sơ cá nhân.

Ví dụ, 50.000 lượt sự kiện không đồng nghĩa 50.000 người; một hệ thống có 500 người nhưng ghi vị trí mỗi phút suốt nhiều năm có thể tạo rủi ro khác với 50.000 người chỉ có thông tin đặt lịch tối thiểu.

Không sử dụng một ngưỡng như “trên 10.000 người chắc chắn phải DPIA” trừ khi **nguồn pháp lý/chính sách áp dụng thực sự quy định**.

### 4.2. Khi nào “công nghệ mới” là tín hiệu?

Không phải cứ dùng AI, cloud hoặc microservices là bắt buộc DPIA. Điểm cần xem xét là **sự mới mẻ của cách xử lý và hệ quả đối với cá nhân**:

- Có tạo loại dữ liệu suy luận mới, ví dụ sức khỏe hoặc cảm xúc, từ tín hiệu vốn không nhạy cảm?
- Có theo dõi liên tục ở độ chi tiết chưa từng có?
- Có khó giải thích hoặc khó sửa quyết định khi mô hình sai?
- Có khó thu hồi dữ liệu khỏi mô hình, embedding, tập huấn luyện hoặc nhà cung cấp?
- Có thay đổi rõ rệt quyền kiểm soát của người dùng, người nhận hoặc phạm vi dữ liệu?

Một chatbot nội bộ chỉ trả lời câu hỏi từ tài liệu công khai có tính chất khác với chatbot đọc **hồ sơ bệnh nhân đầy đủ** và tự động khuyến nghị thay đổi quyền tiếp cận dịch vụ.

## 5. Thời điểm cần sàng lọc và đánh giá

**Thực hiện sàng lọc sớm trong vòng đời dự án**, tốt nhất ngay khi có ý tưởng rõ về mục đích, dữ liệu và luồng xử lý; hoàn thành DPIA bắt buộc hoặc cần thiết trước khi đưa hoạt động có rủi ro vào vận hành thực tế.

| Thời điểm | Hành động mong đợi |
|---|---|
| **Khởi tạo ý tưởng / yêu cầu nghiệp vụ** | Ghi mục đích, loại dữ liệu, nhóm người, vai trò xử lý và dấu hiệu rủi ro; chạy screening ban đầu |
| **Thiết kế kiến trúc / chọn nhà cung cấp** | Kiểm tra ranh giới dữ liệu, cơ chế chia sẻ, tính cần thiết và phương án ít xâm phạm hơn |
| **Trước thu thập, thử nghiệm với dữ liệu thật hoặc vận hành** | Hoàn thiện đánh giá cần thiết, kiểm soát, phê duyệt và điều kiện triển khai |
| **Trong pilot/triển khai từng giai đoạn** | Xác minh giả định, giới hạn người tham gia, theo dõi rủi ro và cập nhật khi sai lệch |
| **Trước thay đổi đáng kể** | Sàng lọc lại cho mục đích, công nghệ, dữ liệu, phạm vi, nhà cung cấp hoặc người nhận mới |
| **Đánh giá định kỳ hoặc khi xảy ra sự kiện kích hoạt** | Xem lại biện pháp và rủi ro khi có sự cố, khiếu nại, phát hiện mới, thay đổi pháp luật hoặc luồng xử lý |
| **Khi kết thúc hoạt động xử lý** | Xác nhận thời hạn lưu, xóa, chuyển giao, bản sao và trách nhiệm hậu xử lý |

**Không dùng DPIA như một biên bản hợp thức hóa sau khi đã triển khai.** Khi đã đưa dữ liệu thật vào thử nghiệm, dự án đã bắt đầu xử lý. Nếu sàng lọc xác định phải đánh giá trước, cần đưa đánh giá vào giai đoạn thiết kế và phê duyệt thí điểm tương ứng.

### 5.1. Phải đánh giá lại nếu đã có DPIA cũ?

Có thể **cập nhật đánh giá hiện hữu** khi vẫn là hoạt động xử lý có liên quan, nhưng cần xem sự thay đổi ảnh hưởng thế nào đến giả định ban đầu.

Những ví dụ thay đổi đáng kể:

- Từ thống kê số lượt truy cập sang theo dõi hành vi theo ID cá nhân lâu dài.
- Từ dữ liệu người trưởng thành sang thêm dữ liệu trẻ em.
- Từ chỉ lưu trong nước sang chia sẻ cho nhà cung cấp khác khu vực.
- Từ hỗ trợ gợi ý cho nhân viên sang tự động ra quyết định không có kiểm tra con người.
- Từ lưu 30 ngày sang giữ bản ghi nhiều năm hoặc dùng để huấn luyện mô hình.
- Từ xử lý một nguồn sang liên kết thêm vị trí, giao dịch và hồ sơ bên thứ ba.
- Từ kết quả xuất nội bộ sang công bố hoặc chia sẻ với nhóm người nhận rộng hơn.
- Một sự cố thực tế cho thấy người nhận có thể tái nhận dạng dữ liệu từng được coi là ít rủi ro.

Với thay đổi nhỏ và được bao phủ bởi DPIA hiện có, có thể **ghi bổ sung quyết định không cần đánh giá lại đầy đủ**, cùng căn cứ và người phê duyệt. Không nên mặc định mọi lần chỉnh UI đều cần một DPIA mới.

## 6. Quy trình screening để quyết định có cần DPIA đầy đủ

Một quy trình ngắn có thể giảm bỏ sót và tránh lạm dụng biểu mẫu dài cho những thay đổi ít rủi ro.

```mermaid
flowchart TD
    A["Có dự án hoặc thay đổi hoạt động xử lý"] --> B["Xác định mục đích, dữ liệu, đối tượng, người nhận và vòng đời"]
    B --> C{"Quy định áp dụng hoặc danh mục bắt buộc yêu cầu đánh giá?"}
    C -- "Có" --> G["Thực hiện DPIA/hồ sơ theo yêu cầu"]
    C -- "Không hoặc chưa xác định" --> D["Sàng lọc dấu hiệu rủi ro cho quyền cá nhân"]
    D --> E{"Có khả năng rủi ro cao hoặc chưa đủ bằng chứng loại trừ?"}
    E -- "Có" --> G
    E -- "Không" --> F["Ghi quyết định screening, lý do và kiểm soát tối thiểu"]
    F --> H["Triển khai theo phê duyệt và theo dõi điều kiện kích hoạt lại"]
    G --> I["Xác định biện pháp, rủi ro còn lại, chủ sở hữu và phê duyệt"]
    I --> J{"Rủi ro còn lại và yêu cầu pháp lý đã được xử lý?"}
    J -- "Chưa" --> K["Điều chỉnh thiết kế, giới hạn phạm vi hoặc tham vấn theo quy định"]
    K --> I
    J -- "Đạt điều kiện" --> H
```

**Lưu ý với nhánh “chưa xác định”**: không được xem sự thiếu hiểu biết về luật là một dấu hiệu “không có nghĩa vụ”. Cần nhờ bộ phận phụ trách kiểm tra. Trong thời gian chờ xác định, việc thử nghiệm với dữ liệu cá nhân có rủi ro cao phải được kiểm soát theo chính sách và yêu cầu áp dụng.

### 6.1. Mười câu hỏi screening trọng tâm

| Câu hỏi | Ví dụ câu trả lời làm tăng mức xem xét |
|---|---|
| 1. Mục đích và căn cứ xử lý đã rõ, có phù hợp mục đích ban đầu không? | “Dùng lại log dịch vụ để lập hồ sơ quảng cáo” |
| 2. Có dữ liệu nhạy cảm hoặc suy luận thuộc tính nhạy cảm không? | “Suy ra bệnh lý từ hành vi sử dụng” |
| 3. Có đối tượng dễ bị tổn thương hoặc quan hệ phụ thuộc không? | “Theo dõi trẻ em hoặc nhân viên” |
| 4. Có giám sát thường xuyên/hệ thống không? | “GPS theo từng phút suốt thời gian làm việc” |
| 5. Có quyết định tự động ảnh hưởng đáng kể không? | “Tự động chặn tài khoản nhận hỗ trợ thiết yếu” |
| 6. Có xử lý dài hạn, quy mô lớn hoặc liên kết nhiều nguồn không? | “Ghép hồ sơ 5 năm với dữ liệu đối tác” |
| 7. Có chia sẻ dữ liệu cho bên mới hoặc chuyển tới phạm vi mới không? | “Thêm 3 đối tác quảng cáo, chuyển sang vùng mới” |
| 8. Người dùng có biết, có lựa chọn và thực hiện quyền thực chất không? | “Không có cách phản đối hay xóa bản phân tích” |
| 9. Có thể thay bằng dữ liệu ít hơn, tổng hợp hoặc ẩn danh được đánh giá không? | “Chỉ cần xu hướng nhưng giữ vị trí từng người” |
| 10. Nếu sai, ai bị ảnh hưởng, nghiêm trọng tới đâu và có dễ khắc phục không? | “Một quyết định sai làm mất cơ hội việc làm” |

Nếu một vài câu trả lời chưa rõ, kết quả screening nên là **“cần bổ sung thông tin”** hoặc chuyển đánh giá chuyên sâu, thay vì tích “không” để hoàn thành quy trình.

### 6.2. Kết quả screening có ba trạng thái thực dụng

- **Cần DPIA/PIA đầy đủ:** có nghĩa vụ áp dụng, dấu hiệu rủi ro cao hoặc chính sách tổ chức yêu cầu; phải xác định người phụ trách và thời điểm hoàn thành trước xử lý.
- **Chưa cần đánh giá đầy đủ:** đã có căn cứ rõ rằng hoạt động ít rủi ro và không thuộc điều kiện bắt buộc; ghi nhận kiểm soát và **sự kiện cần đánh giá lại**.
- **Chưa thể kết luận:** thiếu dữ liệu về người nhận, mục đích, tác động, công nghệ hoặc quy định; yêu cầu bổ sung thông tin và hạn chế triển khai chưa kiểm soát.

Tránh chỉ có hai nút “Có/Không” khi nhóm dự án còn chưa biết hoạt động sẽ gửi những trường dữ liệu nào cho SDK ngoài.

## 7. Ví dụ những trường hợp thường cần đánh giá chuyên sâu

### 7.1. Nhận diện khuôn mặt tại nơi làm việc

**Đề xuất:** doanh nghiệp dùng camera nhận diện khuôn mặt để chấm công và giám sát ra vào.

**Tín hiệu:** xử lý đặc điểm sinh trắc học; theo dõi có hệ thống; quan hệ lao động có sự mất cân bằng quyền lực; quyết định liên quan giờ công, quyền lợi; nguy cơ lộ template sinh trắc.

**Quyết định screening:** nên chuyển **DPIA/PIA chuyên sâu và kiểm tra nghĩa vụ pháp lý** trước thử nghiệm với dữ liệu thật.

**Phương án thay thế cần xem xét:** thẻ nhân viên, xác thực thiết bị, chấm công ít xâm phạm hơn; giới hạn diện tích camera, không dùng sinh trắc nếu không cần.

**Câu hỏi lớn:** liệu mục đích chấm công có thật sự cần thu thập nhận diện khuôn mặt không; ai có thể xem và dữ liệu bị xóa ra sao khi nghỉ việc?

### 7.2. Ứng dụng sức khỏe chia sẻ thông tin với nền tảng phân tích

**Đề xuất:** ứng dụng thu triệu chứng, giờ dùng thuốc và vị trí để phân tích mức độ tương tác, sau đó chia sẻ sự kiện mức cá nhân cho nhà cung cấp cloud.

**Tín hiệu:** dữ liệu sức khỏe nhạy cảm, liên kết nguồn, thời gian dài, bên nhận ngoài, khả năng tái nhận dạng và nguy cơ suy luận bệnh trạng.

**Quyết định screening:** cần DPIA/PIA chuyên sâu và kiểm tra các yêu cầu riêng về chia sẻ, hợp đồng, địa điểm xử lý, chuyển dữ liệu và thời hạn lưu.

**Giảm thiểu cần xem xét:** dữ liệu tổng hợp theo nhóm, giảm trường vị trí, tách định danh, rút ngắn thời gian giữ, hạn chế truy cập, bảo đảm người dùng được thông tin và thực hiện quyền.

### 7.3. Hệ thống AI quyết định quyền tiếp cận dịch vụ

**Đề xuất:** mô hình AI chấm điểm để tự động chấp nhận/từ chối hồ sơ nhận trợ cấp hoặc vay vốn.

**Tín hiệu:** đánh giá con người có hệ thống, có thể gây hậu quả đáng kể, nguy cơ sai/thiên lệch và khó giải thích; nhiều nguồn dữ liệu và chu kỳ tái sử dụng.

**Quyết định screening:** nên thực hiện DPIA/PIA chuyên sâu; kiểm tra thêm nghĩa vụ liên quan quyết định tự động, tính công bằng và khả năng con người xem xét theo pháp luật áp dụng.

**Giảm thiểu:** kiểm tra tính cần thiết của đặc trưng đầu vào, đánh giá sai lệch theo nhóm, quy trình phúc tra, kênh khiếu nại và giới hạn ảnh hưởng của kết quả máy.

### 7.4. Theo dõi vị trí người giao hàng liên tục

**Đề xuất:** ứng dụng giao hàng ghi GPS mỗi vài giây, gồm thời gian nhân viên không trong ca, và giữ dữ liệu nhiều năm.

**Tín hiệu:** giám sát vị trí có hệ thống, quan hệ lao động, độ chính xác cao, thời gian lưu dài và khả năng suy ra nơi ở hoặc sinh hoạt cá nhân.

**Quyết định screening:** cần sàng lọc nghiêm ngặt; có khả năng cần DPIA đầy đủ, nhất là khi dữ liệu được phân tích đánh giá hiệu suất hoặc chia sẻ cho bên khác.

**Giảm thiểu:** chỉ định vị khi đang xử lý chuyến giao, hạ độ chính xác khi phù hợp, giới hạn người xem, rút ngắn retention, dừng thu ngoài giờ và làm rõ cách phản đối.

### 7.5. Sáp nhập hai bộ dữ liệu khách hàng

**Đề xuất:** nối lịch sử mua hàng của khách với dữ liệu mạng xã hội và thiết bị để dự đoán thu nhập và xu hướng sức khỏe.

**Tín hiệu:** thay đổi mục đích, liên kết nguồn và tạo thuộc tính mới nhạy cảm; người dùng khó dự đoán hoặc hạn chế suy luận.

**Quyết định screening:** nên đánh giá chuyên sâu **trước khi làm phép nối với dữ liệu thật**, xem có căn cứ cho mục đích mới và cách giải thích cho người dùng.

**Giảm thiểu:** hạn chế biến đầu vào, phân tích gộp/ẩn danh được đánh giá, loại suy luận nhạy cảm không cần thiết, thiết kế quyền và xóa dữ liệu phái sinh.

## 8. Khi nào có thể chỉ cần screening và kiểm soát thông thường?

Một số hoạt động có phạm vi nhỏ, mục đích rõ, không có xử lý nhạy cảm hoặc tác động đáng kể, không giám sát/ghép nguồn mới và có kiểm soát sẵn có. Ví dụ:

| Tình huống | Hướng xử lý minh họa |
|---|---|
| Thay đổi màu giao diện ứng dụng, không thêm thu thập/sử dụng dữ liệu | Ghi nhận không có thay đổi xử lý dữ liệu; thường không cần DPIA đầy đủ |
| Trang web nhớ lựa chọn chế độ tối trong `localStorage`, không gửi lên server | Screening ngắn về nơi lưu, thời hạn và không gắn ID cá nhân |
| Thêm trường “ngôn ngữ ưa thích” để hiển thị giao diện | Kiểm tra mục đích, nơi lưu, quyền và minh bạch; có thể không cần DPIA đầy đủ |
| Thay cách gửi email xác nhận đơn hàng giữa hai dịch vụ nội bộ, không tăng dữ liệu/người nhận/lưu giữ | Cập nhật sơ đồ luồng và kiểm soát; đánh giá lại nếu có nhà cung cấp mới |
| Thống kê đếm tổng đơn hàng theo tháng, không giữ dữ liệu mức cá nhân trong kết quả | Kiểm tra rủi ro nhóm nhỏ và đường xử lý từ dữ liệu gốc; có thể sàng lọc thay vì đánh giá đầy đủ |
| Sửa lỗi API không thay đổi dữ liệu, mục đích, người nhận hoặc khả năng truy cập | Ghi nhận phạm vi thay đổi, xác minh không có tác động mới |

**Các ví dụ không phải miễn trừ pháp lý.** Một dự án dù được coi là rủi ro thấp vẫn có thể cần hồ sơ theo quy định áp dụng hoặc chính sách ngành. Quyết định thực tế cần dựa trên dữ liệu, công nghệ, người nhận và pháp luật tương ứng.

### 8.1. Không cần DPIA đầy đủ không có nghĩa không cần bảo vệ riêng tư

Dù kết luận screening là chưa cần DPIA chuyên sâu, nhóm vẫn phải:

- Xác định mục đích và cơ sở xử lý phù hợp.
- Chỉ thu thập, chia sẻ và giữ những trường cần thiết.
- Thông báo minh bạch và thực hiện quyền chủ thể theo quy định.
- Kiểm soát truy cập, log, mã hóa, xử lý sự cố và xóa dữ liệu.
- Ghi nhận ai quyết định, dựa trên điều kiện nào và khi nào phải xem lại.

Đây là các kiểm soát của **Privacy by Design**, không phải những việc chỉ làm khi có một văn bản DPIA.

## 9. Đánh giá rủi ro: tiêu chí định lượng hỗ trợ, không thay luật

Một tổ chức có thể dùng bảng mức độ ảnh hưởng và khả năng xảy ra để **ưu tiên screening và xác định mức nghiên cứu cần thiết**. Ví dụ:

| Mức hậu quả | Ví dụ tác động đối với cá nhân |
|---|---|
| **Thấp** | Bất tiện nhỏ, sửa chữa nhanh, không gây hậu quả kéo dài |
| **Trung bình** | Tiết lộ thông tin riêng gây phiền toái đáng kể hoặc giảm khả năng kiểm soát |
| **Cao** | Rủi ro phân biệt đối xử, thiệt hại tài chính, mất cơ hội hoặc tổn hại danh tiếng rõ rệt |
| **Rất cao** | Nguy hiểm an toàn cá nhân, thiệt hại nghiêm trọng khó đảo ngược hoặc tác động tới nhóm dễ bị tổn thương |

| Khả năng xảy ra | Gợi ý xem xét |
|---|---|
| **Hiếm** | Cần nhiều điều kiện khó đồng thời xảy ra và đã có kiểm soát được kiểm chứng |
| **Có thể** | Có đường tấn công/sử dụng sai khả thi hoặc kiểm soát còn phụ thuộc thao tác thủ công |
| **Dễ xảy ra** | Sản phẩm mặc định làm lộ thông tin hoặc nhiều bên có quyền vượt nhu cầu |
| **Rất dễ xảy ra** | Tác động là một phần của chính mục đích thiết kế, ví dụ giám sát liên tục |

Có thể trình bày rủi ro **trước kiểm soát** và **sau kiểm soát**, ghi kịch bản, người bị ảnh hưởng, mức độ không chắc chắn và bằng chứng hỗ trợ.

Không nên cộng các điểm số rồi kết luận “7 điểm thì chắc chắn không cần DPIA”. **Không có công thức số học phổ quát** thay cho điều kiện pháp lý; một rủi ro hậu quả rất cao cần đánh giá ngay cả khi xác suất khó ước lượng.

### 9.1. Một lỗi chấm điểm thường gặp

Nhóm dự án đánh giá “xác suất hacker xâm nhập thấp nhờ mã hóa mạnh” và xếp rủi ro toàn dự án thấp. Nhưng dự án **cố ý** ghi âm cuộc họp nhân viên để suy ra cảm xúc và xếp hạng hiệu suất.

Rủi ro quyền riêng tư không chỉ là hacker. Việc suy luận và đánh giá con người có thể gây tác động ngay cả khi không có cuộc tấn công nào. DPIA/PIA phải xem **tác động của chính hoạt động xử lý đúng theo thiết kế**, cùng lạm dụng và sự cố.

## 10. Một bản ghi screening tốt gồm những gì?

Mẫu dưới đây là **hồ sơ minh họa**, dùng các giá trị giả và kết luận cần được phê duyệt theo quy trình nội bộ; không phải mẫu bắt buộc của bất kỳ cơ quan nào.

```yaml
screening_id: "privacy-screen-2026-014"
project: "Thong ke xu huong su dung tinh nang"
owner: "Product Analytics Team"
reviewed_on: "2026-11-30"
purpose: "Bao cao so luot su dung theo ngay"
data_categories:
  - "Ma su kien khong dinh danh"
  - "Ngay"
  - "Nhom tinh nang"
data_subjects: "Nguoi dung ung dung"
processing_context:
  profiling: false
  automated_significant_decisions: false
  sensitive_data: false
  systematic_tracking: false
  combining_external_sources: false
  new_recipients: false
  large_scale_or_long_retention: false
applicable_legal_duty_checked: "Pending legal confirmation"
preliminary_result: "Chua the ket luan"
open_questions:
  - "SDK co tu tao dinh danh thiet bi hay khong?"
  - "Co gui raw IP cho doi tac hay khong?"
actions:
  - "Kiem tra payload thuc te truoc pilot"
  - "Privacy/Legal xac nhan quy dinh ap dung"
reassessment_triggers:
  - "Them tracking theo nguoi dung"
  - "Them nha cung cap analytics"
```

**Vì sao kết quả là “chưa thể kết luận”?** Tên trường “mã sự kiện không định danh” chưa chứng minh SDK không thu thập IP hoặc mã thiết bị. Người chịu trách nhiệm phải xem **luồng dữ liệu thực tế**, hợp đồng, cấu hình và thông tin đầu ra trước khi quyết định.

### 10.1. Các trường tối thiểu có thể ghi khi kết luận

- **Định danh dự án và phiên bản:** phần nào, chức năng nào, trong môi trường nào.
- **Mục đích và căn cứ xử lý:** có thay đổi mục đích hay không; điều kiện nào áp dụng.
- **Phạm vi:** loại dữ liệu, đối tượng chịu ảnh hưởng, quy mô, hệ thống và bên nhận.
- **Dấu hiệu rủi ro:** có/không/chưa rõ, kèm bằng chứng và ngoại lệ.
- **Nguồn pháp lý và chính sách:** phiên bản/tài liệu đang áp dụng, người đã kiểm tra.
- **Kết luận:** cần DPIA đầy đủ, chưa cần hoặc chưa thể kết luận; nêu lý do.
- **Kiểm soát ngay và điều kiện trước khi triển khai:** giảm thu thập, tách quyền, thay đổi kiến trúc, minh bạch.
- **Chủ sở hữu, người rà soát và mốc đánh giá lại:** ai có quyền quyết định và điều kiện nào kích hoạt việc xem xét.

**Không đưa hồ sơ người dùng thật vào biểu mẫu screening.** Mô tả theo loại dữ liệu, sơ đồ, số liệu, tham chiếu hoặc ví dụ giả để giảm rủi ro mới khi lưu hồ sơ đánh giá.

## 11. Khi đã quyết định cần DPIA, phải chuẩn bị gì?

Bài này tập trung vào **thời điểm và điều kiện kích hoạt**, nhưng để quyết định có ý nghĩa, cần biết đầu ra DPIA đầy đủ thường phải giải quyết những nhóm vấn đề sau.

1. **Mô tả hoạt động xử lý:** mục đích, hệ thống, luồng dữ liệu, vai trò bên xử lý và người nhận, bản sao, thời gian lưu.
2. **Tính cần thiết và tương xứng:** vì sao phải dùng những trường dữ liệu này, có phương án ít xâm phạm hơn không, mục đích có rõ và phù hợp không?
3. **Rủi ro đối với cá nhân:** các kịch bản lộ, suy luận, theo dõi, phân biệt đối xử, khó thực hiện quyền, dùng sai mục đích; khả năng và mức độ hậu quả.
4. **Biện pháp giảm rủi ro:** giảm thu thập, ẩn danh/giả danh hóa khi phù hợp, mã hóa, phân quyền, giới hạn lưu, kiểm soát bên thứ ba, minh bạch và quyền chủ thể.
5. **Rủi ro còn lại và quyết định:** ai chấp nhận, ai phải điều chỉnh, điều kiện nào ngăn triển khai, có yêu cầu tham vấn cơ quan có thẩm quyền theo quy định không?
6. **Quản trị và xem xét lại:** tài liệu phê duyệt, người theo dõi, mốc kiểm tra, bằng chứng thực hiện biện pháp, quy trình khi hoạt động thay đổi.

Không nên coi DPIA là “phê duyệt một lần để không cần xem lại”. Nếu rủi ro còn lại cao hoặc nghĩa vụ pháp luật chưa được xử lý, dự án có thể phải **điều chỉnh thiết kế, giới hạn phạm vi hoặc thực hiện thủ tục theo quy định** trước khi triển khai.

### 11.1. Privacy by Design trong phương án giảm tác động

| Vấn đề phát hiện khi screening | Phương án thiết kế có thể xem xét |
|---|---|
| Thu thập vị trí liên tục nhưng chỉ cần thống kê theo vùng | Chỉ lưu khu vực rộng, giảm tần suất hoặc tổng hợp trên thiết bị |
| Theo dõi hành vi bằng ID vĩnh viễn | Giới hạn ID, thời hạn, phạm vi và tách mục đích |
| Dùng hồ sơ đầy đủ cho một báo cáo | Tạo projection tối thiểu, tổng hợp theo nhóm và giới hạn truy cập |
| Bên thứ ba nhận toàn bộ dữ liệu | Chia sẻ trường cần thiết, điều kiện hợp đồng, kiểm toán, cơ chế xóa |
| Quyết định tự động tác động đáng kể | Kiểm tra con người phù hợp, giải thích và cơ chế khiếu nại/khắc phục |
| Dữ liệu khó xóa do nhiều bản sao | Data lineage, TTL theo mục đích, điều phối xóa và quản lý backup |
| Chủ thể không hiểu hoạt động xử lý | Thông báo rõ ràng, quyền lựa chọn, kênh thực hiện quyền và phản hồi |

Mục tiêu không phải có một bản DPIA dài, mà là **thay đổi cách xử lý dữ liệu để rủi ro đối với người dùng giảm xuống có thể chứng minh được**.

## 12. Vai trò và trách nhiệm khi quyết định có DPIA

| Vai trò | Trách nhiệm gợi ý |
|---|---|
| **Chủ dự án / chủ mục đích xử lý** | Mô tả mục đích thật, dữ liệu, đối tượng, phương án và rủi ro; không né screening bằng cách mô tả chung |
| **Product / Business Analyst** | Chuyển nhu cầu thành luồng sử dụng, xem phương án ít dữ liệu hơn và yêu cầu minh bạch |
| **Engineering / Architecture** | Lập sơ đồ dữ liệu, nơi lưu, API, event, SDK, đối tác, retention, khả năng xóa và biện pháp kỹ thuật |
| **Security** | Đánh giá truy cập trái phép, rò rỉ, xác thực, mã hóa, log, tích hợp và phản ứng sự cố |
| **Privacy / DPO hoặc đầu mối tương đương** | Hướng dẫn screening, quyền chủ thể, rủi ro riêng tư, DPIA và điều kiện xem xét lại |
| **Legal / Compliance** | Xác định luật, vai trò xử lý, nghĩa vụ pháp lý, yêu cầu tham vấn/thông báo hoặc thủ tục đặc thù |
| **Procurement / Vendor Management** | Thu thập thông tin người nhận, vị trí xử lý, hợp đồng, subprocessor, thời hạn và xóa |
| **Người có thẩm quyền phê duyệt** | Quyết định có căn cứ, yêu cầu sửa thiết kế hoặc dừng triển khai khi điều kiện chưa đạt |

Nếu bên xử lý dữ liệu (*processor*) cung cấp dịch vụ cho bên quyết định mục đích (*controller*), sự phân công trách nhiệm cụ thể theo luật/hợp đồng có thể khác. **Nhà cung cấp cần hỗ trợ đủ thông tin**, còn quyết định ai phải lập hoặc nộp hồ sơ phải căn cứ vào vai trò pháp lý thực tế. Không kết luận chỉ dựa trên tên “service owner”.

### 12.1. Không biến screening thành cuộc bỏ phiếu cảm tính

Một ý kiến “có vẻ an toàn vì tất cả đều dùng cloud lớn” không thay thế chứng cứ. Hồ sơ cần những đầu vào kiểm tra được:

- Sơ đồ luồng và mẫu payload **đã loại dữ liệu thật**.
- Danh mục dữ liệu và lý do cần từng trường.
- Danh sách bên nhận, SDK, subprocessor và vị trí lưu.
- Thời hạn giữ của bản gốc, log, cache, backup và bản xuất.
- Quy trình đồng ý/thông báo/phản đối/rút lựa chọn khi áp dụng.
- Kịch bản xóa và xử lý yêu cầu chủ thể dữ liệu.
- Phân tích tác động đến con người và phương án thay thế.

## 13. Phân biệt DPIA với các đánh giá liên quan

Các thủ tục có liên hệ nhưng trả lời các câu hỏi khác nhau.

| Hoạt động | Câu hỏi trọng tâm | Không thay thế được |
|---|---|---|
| **PIA / DPIA** | Hoạt động xử lý tác động thế nào đến quyền riêng tư, quyền và lợi ích của cá nhân? | Không thay thế trực tiếp biện pháp bảo mật kỹ thuật |
| **Security risk assessment** | Có những đe dọa, lỗ hổng và hậu quả kỹ thuật nào đối với hệ thống/thông tin? | Không tự đánh giá tính cần thiết, công bằng, minh bạch của mục đích |
| **Transfer impact assessment / hồ sơ chuyển dữ liệu** | Dữ liệu đi đến đâu, theo điều kiện và cơ chế pháp lý nào, người nhận/cơ quan tại nơi đến có tác động gì? | Không tự đánh giá toàn bộ mục đích xử lý nội bộ |
| **Vendor assessment** | Nhà cung cấp bảo mật, quản trị và xử lý dữ liệu theo hợp đồng ra sao? | Không thay quyền quyết định mục đích/rủi ro của bên giao dữ liệu |
| **AI impact / fairness assessment** | Mô hình có sai lệch, không công bằng, khó giải thích hoặc tác động thế nào? | Không tự thay DPIA khi có hoạt động xử lý dữ liệu cá nhân cần DPIA |
| **Data protection notice / consent flow** | Người dùng được thông báo gì và thực hiện lựa chọn thế nào? | Không thay đánh giá tác động và kiểm soát vòng đời dữ liệu |

**Ví dụ:** chuyển dữ liệu khách hàng cho một nhà cung cấp xử lý ở nước ngoài có thể khiến tổ chức cần **đánh giá tác động hoạt động xử lý**, **đánh giá/hồ sơ chuyển dữ liệu** và **đánh giá nhà cung cấp**, tùy pháp luật và hoàn cảnh. Không nên gộp các yêu cầu thành một checklist vài ô rồi mặc nhiên cho rằng mọi nghĩa vụ đã hoàn thành.

## 14. Những lỗi screening thường dẫn đến bỏ sót DPIA

### 14.1. Chỉ xét dữ liệu “người dùng nhập”

Dữ liệu cá nhân còn có thể được **suy ra hoặc tạo ra**: điểm tín nhiệm, đặc điểm hành vi, hồ sơ rủi ro, vị trí dự đoán hoặc embedding liên kết với cá nhân. Chỉ hỏi “có nhập CMND hay email không” sẽ bỏ qua nhiều hệ thống analytics và AI.

### 14.2. Chỉ xét database chính

Dữ liệu có thể đi vào log, trace, cache, data warehouse, môi trường thử, bản export, dịch vụ support và bên thứ ba. Screening phải nắm **từ thu thập đến xóa**.

### 14.3. Coi giả danh hóa hoặc mã hóa là miễn DPIA

Mã hóa giúp giảm nguy cơ đọc trái phép; giả danh hóa giúp giảm liên kết trực tiếp với danh tính. Nhưng người có khóa/bảng ánh xạ hoặc dữ liệu bổ trợ vẫn có thể liên kết; mục đích giám sát và các hậu quả xã hội vẫn cần xem xét.

### 14.4. Chỉ quan tâm số lượng người bị ảnh hưởng

Một hoạt động nhỏ nhưng nhắm vào người dễ bị tổn thương, dữ liệu rất nhạy cảm hoặc quyết định có hậu quả lớn vẫn có thể đáng đánh giá chuyên sâu.

### 14.5. Đợi đến trước ngày phát hành mới làm

Lúc này hợp đồng bên thứ ba, mô hình dữ liệu và UI đã chốt; việc đổi phương án ít thu thập hơn tốn kém. Screening phải xuất hiện tại **ý tưởng và thiết kế**, trước khi xử lý dữ liệu thật nếu điều kiện yêu cầu.

### 14.6. Nhân bản kết luận DPIA cũ cho mục đích mới

Một bản DPIA cho “phân tích độ ổn định ứng dụng” không mặc nhiên bao phủ “dùng sự kiện kỹ thuật để nhắm quảng cáo”. Phải sàng lọc khi mục đích, người nhận hoặc phương pháp thay đổi.

### 14.7. Ghi “đã đồng ý” là xong

Sự đồng ý, khi có vai trò, không loại bỏ nhu cầu đánh giá rủi ro, tính cần thiết, khả năng thực hiện quyền hoặc nghĩa vụ DPIA theo luật. Trong bối cảnh quan hệ phụ thuộc, cần xem xét tính tự nguyện thực chất và các căn cứ xử lý phù hợp.

### 14.8. Không có người chịu trách nhiệm phê duyệt

Nếu screening chỉ nằm trong file cá nhân của lập trình viên, không ai đảm bảo kết luận còn đúng khi sản phẩm tăng quy mô. Cần gắn với quy trình change management và owner cụ thể.

## 15. Tình huống tích hợp: từ phân tích cơ bản tới hồ sơ hóa khách hàng

**Giai đoạn 1 — Trang bán hàng đếm số lượt xem theo ngày.**  
Ứng dụng chỉ gửi mã sự kiện không chứa ID ổn định và xuất báo cáo số lượt theo ngày. Nhóm xác minh không có SDK thu thập IP/ID khác ngoài dự kiến, thời hạn lưu ngắn, không liên kết hồ sơ cá nhân. Sau khi kiểm tra nghĩa vụ hiện hành, tổ chức có thể ghi kết quả **screening ngắn** nếu không có dấu hiệu cần DPIA đầy đủ.

**Giai đoạn 2 — Thêm ID người dùng để theo dõi hành trình mua hàng.**  
Sản phẩm kết nối sự kiện với tài khoản qua nhiều thiết bị và giữ dài hạn. Cần **sàng lọc lại** vì có định danh ổn định, mục đích mới và tăng khả năng suy luận hành vi.

**Giai đoạn 3 — Thêm dữ liệu vị trí và lịch sử mua từ đối tác để dự đoán tình trạng kinh tế.**  
Hệ thống kết hợp nhiều nguồn, suy ra thuộc tính nhạy cảm về đời sống và chia sẻ điểm dự đoán cho nhóm marketing. Có nhiều dấu hiệu rủi ro; nên **đánh giá DPIA/PIA chuyên sâu trước khi triển khai**, cùng kiểm tra quyền lựa chọn, cơ sở xử lý, bên nhận, phương án thay thế và thời hạn.

**Giai đoạn 4 — Tự động quyết định hạn mức trả góp dựa trên hồ sơ.**  
Hoạt động chuyển từ gợi ý marketing sang quyết định có thể ảnh hưởng tài chính. Phải **đánh giá lại đầy đủ theo phạm vi mới**, không dùng bản screening của giai đoạn 1 làm bằng chứng.

### 15.1. Kết luận quản trị từ tình huống

Cùng một sản phẩm có thể trải qua nhiều mức rủi ro theo thời gian. Điều quyết định **không phải tên sản phẩm hay thư viện dùng**, mà là:

- Dữ liệu thực sự được thu thập/nhận, kể cả dữ liệu suy luận.
- Mục đích ban đầu và mục đích sử dụng mới.
- Mức độ định danh, theo dõi và liên kết nguồn.
- Số lượng và đặc điểm chủ thể bị ảnh hưởng.
- Quyết định hoặc hậu quả tác động tới người dùng.
- Người nhận, nơi xử lý, thời gian lưu và khả năng thực hiện quyền.
- Nghĩa vụ pháp lý và điều kiện phê duyệt tại thời điểm hiện hành.

## 16. Checklist quyết định “khi nào cần DPIA/PIA”

- [ ] Hoạt động xử lý và mục đích đã được mô tả đủ cụ thể; đã kiểm tra **cơ sở xử lý và luật áp dụng**.
- [ ] Đã xác định dự án mới hay thay đổi đáng kể so với hoạt động đã được đánh giá.
- [ ] Đã phân loại dữ liệu trực tiếp, dữ liệu suy luận, dữ liệu nhạy cảm và đối tượng dễ bị tổn thương.
- [ ] Đã xem xét quy mô, thời gian, tần suất, khu vực và khả năng kết hợp nguồn.
- [ ] Đã đánh giá theo dõi có hệ thống, hồ sơ hóa, quyết định tự động và tác động đến cơ hội/quyền lợi.
- [ ] Đã liệt kê bên nhận, SDK, nhà cung cấp, vị trí xử lý, chuyển dữ liệu và bản sao.
- [ ] Đã xem phương án **ít dữ liệu hơn**, giới hạn mục đích, thời hạn và cách xóa.
- [ ] Đã xem liệu người dùng được thông báo và có thể thực hiện các quyền liên quan ra sao.
- [ ] Đã kiểm tra các danh mục/điều kiện DPIA bắt buộc theo pháp luật và chính sách có hiệu lực.
- [ ] Nếu chưa rõ yếu tố rủi ro quan trọng, đã ghi kết quả **“chưa thể kết luận”** và việc cần bổ sung.
- [ ] Nếu cần DPIA, đã giao owner và chặn triển khai hoạt động rủi ro cho đến khi điều kiện phù hợp được xử lý.
- [ ] Nếu chưa cần DPIA đầy đủ, đã ghi lý do, người rà soát, kiểm soát tối thiểu và **mốc kích hoạt đánh giá lại**.
- [ ] Đã phân biệt DPIA với security review, đánh giá nhà cung cấp và đánh giá chuyển dữ liệu nếu có.
- [ ] Đã có cơ chế xem xét khi thay đổi mục đích, đối tác, công nghệ, mức độ nhạy cảm, quy mô hoặc xuất hiện sự cố.

## 17. Tự kiểm tra

**Câu 1.** Một website chỉ nhớ chế độ sáng/tối trong trình duyệt và không gửi khóa lưu trữ lên server. Có nhất thiết phải làm DPIA đầy đủ không?

**Gợi ý:** Không thể kết luận nghĩa vụ pháp lý chung cho mọi trường hợp. Thường có thể thực hiện screening ngắn nếu dữ liệu ít rủi ro và không có xử lý bổ sung; vẫn phải kiểm tra quy định/chính sách áp dụng và dữ liệu thực tế của SDK.

**Câu 2.** Một công ty nhận diện khuôn mặt nhân viên để chấm công, nhưng template được mã hóa mạnh. Có thể kết luận không cần DPIA vì xác suất lộ dữ liệu thấp không?

**Gợi ý:** Không. Phải xem tính cần thiết, sinh trắc học, quan hệ lao động, theo dõi và tác động đến cá nhân; mã hóa chỉ giảm một phần rủi ro.

**Câu 3.** Một dịch vụ đã hoàn thành DPIA cho việc gửi thông báo đơn hàng. Sau đó đội marketing muốn dùng lịch sử mua và vị trí để phân khúc quảng cáo. Có được dùng lại kết luận cũ không?

**Gợi ý:** Phải sàng lọc mục đích mới và rất có thể cần đánh giá bổ sung hoặc đầy đủ vì có thay đổi mục đích, dữ liệu và người nhận; đồng thời kiểm tra căn cứ xử lý.

**Câu 4.** Dự án chưa biết nhà cung cấp analytics có thu ID thiết bị hay chuyển dữ liệu ra nước ngoài không. Nên chọn “không cần DPIA” cho kịp tiến độ?

**Gợi ý:** Không. Kết luận là “chưa thể kết luận”; cần thu thập thông tin luồng dữ liệu, quyền truy cập và điều kiện pháp lý trước khi quyết định triển khai.

**Câu 5.** Một mô hình tự động từ chối cấp dịch vụ nhưng không bị hacker tấn công. Có thể phát sinh rủi ro quyền riêng tư không?

**Gợi ý:** Có. Việc xử lý đúng thiết kế vẫn có thể gây thiên lệch, thiếu minh bạch, khó giải thích hoặc tước cơ hội; DPIA phải đánh giá rủi ro với con người chứ không chỉ bảo mật.

**Câu 6.** Một hoạt động có điểm rủi ro nội bộ thấp nhưng thuộc danh mục phải đánh giá theo luật đang áp dụng. Quyết định nào đúng?

**Gợi ý:** Phải thực hiện đánh giá theo nghĩa vụ pháp lý. Điểm nội bộ không thay thế quy định.

**Câu 7.** Một hoạt động được screening là chưa cần DPIA đầy đủ cách đây sáu tháng, nay thêm bên nhận dữ liệu và tăng thời hạn giữ từ một tháng lên ba năm. Có phải làm lại screening không?

**Gợi ý:** Có. Đây là thay đổi người nhận và vòng đời; cần kiểm tra lại mục đích, rủi ro, căn cứ và kết luận.

**Câu 8.** Thời điểm đúng để bắt đầu screening là trước khi viết code, trước pilot có dữ liệu thật hay ngay trước khi phát hành?

**Gợi ý:** Nên bắt đầu từ giai đoạn ý tưởng/thiết kế khi đủ thông tin mục đích và luồng dữ liệu, cập nhật khi thiết kế rõ hơn; hoàn thành đánh giá cần thiết trước hoạt động xử lý thuộc điều kiện yêu cầu, kể cả pilot dùng dữ liệu thật.

### Ghi nhớ cốt lõi

**Cần sàng lọc nhu cầu PIA/DPIA khi bắt đầu hoặc thay đổi một hoạt động xử lý dữ liệu cá nhân; cần đánh giá chuyên sâu khi pháp luật/chính sách yêu cầu hoặc khi có khả năng gây rủi ro cao đối với quyền và lợi ích của cá nhân.** Các dấu hiệu quan trọng gồm dữ liệu nhạy cảm, giám sát có hệ thống, hồ sơ hóa và quyết định tự động, đối tượng dễ bị tổn thương, quy mô lớn, liên kết nguồn, công nghệ mới, chia sẻ nhiều bên và vòng đời khó kiểm soát. Quyết định phải có **bằng chứng, người chịu trách nhiệm, thời điểm phê duyệt và điều kiện xem xét lại**. DPIA/PIA hiệu quả giúp **thay đổi thiết kế trước khi rủi ro xảy ra**, gắn chặt với giảm thu thập, minh bạch, quyền chủ thể, lưu giữ, xóa và Privacy by Design.
