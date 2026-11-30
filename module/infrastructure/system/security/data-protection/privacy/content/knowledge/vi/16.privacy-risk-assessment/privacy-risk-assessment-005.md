# Rủi ro suy diễn và phân biệt đối xử

## 1. Vì sao rủi ro privacy không dừng ở việc lộ dữ liệu đã thu?

Một nền tảng học trực tuyến có thể không yêu cầu học viên khai tình trạng sức khỏe, hoàn cảnh kinh tế hoặc đời sống gia đình. Tuy vậy, nếu hệ thống quan sát **thời gian truy cập, thiết bị sử dụng, vị trí, tốc độ hoàn thành bài, cách trả lời câu hỏi và lịch sử liên hệ hỗ trợ**, việc kết hợp dữ liệu có thể cho phép suy đoán những thông tin mà người học **chưa từng chủ động cung cấp**. Nếu những suy đoán đó được dùng để xếp hạng, hạn chế cơ hội hoặc đưa ra quyết định bất lợi, rủi ro quyền riêng tư chuyển thành **rủi ro phân biệt đối xử**.

Ví dụ, một mô hình gắn nhãn “nguy cơ bỏ học cao” cho người thường xem bài muộn, học bằng điện thoại cũ hoặc mất kết nối. Những tín hiệu này có thể phản ánh **điều kiện mạng, lịch làm việc, trách nhiệm chăm sóc gia đình hoặc hạn chế tiếp cận công nghệ** thay vì động lực học tập. Nếu tổ chức từ chối học bổng, không gửi cơ hội thực hành hoặc tự động giảm mức hỗ trợ cho nhóm bị gắn nhãn, mô hình có thể củng cố bất lợi có sẵn.

Bài **Rủi ro suy diễn và phân biệt đối xử** thuộc chương **Đánh giá rủi ro privacy**, trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung giúp người học kết nối **Privacy by Design, tối thiểu hóa dữ liệu, minh bạch, căn cứ xử lý, chia sẻ, lưu giữ/xóa, thực hiện quyền và PIA/DPIA** thành một phương pháp nhận diện và giảm tổn hại đối với con người.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **dữ liệu quan sát, dữ liệu dẫn xuất, suy diễn, profiling và quyết định** có liên quan tới một cá nhân.
2. Giải thích các cơ chế **liên kết dữ liệu, proxy, khả năng tái nhận dạng, suy diễn thuộc tính, suy diễn thành viên** và vòng phản hồi dữ liệu.
3. Nhận diện phân biệt đối xử **trực tiếp, gián tiếp, theo nhóm giao thoa và qua hệ thống tự động**; phân biệt bất bình đẳng quan sát được với kết luận pháp lý.
4. Thiết lập kịch bản rủi ro dựa trên **nguồn dữ liệu → hoạt động suy diễn → người sử dụng kết quả → quyết định → tổn hại**.
5. Đánh giá tính cần thiết, độ chính xác, khả năng sai lệch, tính tương xứng và tác động tới từng nhóm người.
6. Áp dụng các kiểm soát **giảm trường dữ liệu, hạn chế mục đích, kiểm soát proxy, đánh giá fairness, giám sát con người và cơ chế khiếu nại**.
7. Thiết kế minh bạch, thực hiện quyền, chia sẻ cho nhà cung cấp và thời hạn xóa đối với cả **dữ liệu đầu vào lẫn nhãn suy diễn**.
8. Xây sổ rủi ro, bộ kiểm thử, chỉ số giám sát và tài liệu PIA/DPIA cho một tính năng phân loại người học.

> **Lưu ý phạm vi pháp lý:** Các khái niệm GDPR như dữ liệu cá nhân, nhóm dữ liệu đặc biệt, profiling, quyết định tự động và DPIA được dùng làm ví dụ. Pháp luật Việt Nam và các khuôn khổ khác có điều kiện, định nghĩa, căn cứ, quyền và ngoại lệ riêng. Không suy luận rằng mọi chênh lệch thống kê là hành vi phân biệt đối xử bất hợp pháp, hoặc mọi suy diễn đều tự động thuộc một nhóm dữ liệu đặc biệt theo mọi luật. Cần đối chiếu **văn bản đang có hiệu lực, loại hoạt động, mục đích và tác động thực tế**.

## 2. Các khái niệm nền tảng

### 2.1. Dữ liệu quan sát và dữ liệu do người dùng cung cấp

**Dữ liệu do cá nhân cung cấp** là thông tin họ nhập, gửi, xác nhận hoặc lựa chọn. **Dữ liệu quan sát** là thông tin hệ thống tạo khi cá nhân tương tác, như giờ truy cập, route, IP, thiết bị, thời lượng phiên hoặc lần tạm dừng bài học.

Không phải chỉ dữ liệu trong biểu mẫu mới là dữ liệu cá nhân. Một chuỗi hành vi gắn tài khoản hoặc có khả năng liên kết tới người xác định vẫn có thể thuộc phạm vi bảo vệ.

### 2.2. Dữ liệu dẫn xuất và suy diễn

**Dữ liệu dẫn xuất** là kết quả được tính từ những dữ liệu khác. **Suy diễn (inference)** là kết luận hoặc dự đoán về một thuộc tính, trạng thái, hành vi, sở thích hay nguy cơ dựa trên dấu hiệu gián tiếp.

Ví dụ:

- Từ số bài đã hoàn thành tạo **tỷ lệ hoàn thành**.
- Từ giờ truy cập tạo nhãn **“thường học ban đêm”**.
- Từ mẫu hành vi tạo điểm **“khả năng nghỉ học”**.
- Từ lịch sử xem nội dung tạo giả thuyết về **sức khỏe, niềm tin hoặc hoàn cảnh riêng tư**.

Một điểm dự báo có thể **sai**, vẫn có thể tác động thật nếu hệ thống hoặc con người coi nó là sự thật.

### 2.3. Profiling và quyết định

**Profiling** thường là việc sử dụng xử lý tự động đối với dữ liệu cá nhân để đánh giá, phân tích hoặc dự đoán một số khía cạnh của con người. **Quyết định** là hành động tiếp theo: gửi hỗ trợ, xếp hạng, hạn chế chức năng, đề xuất cơ hội hoặc từ chối.

Cần phân biệt:

1. Hệ thống **thu tín hiệu**.
2. Hệ thống **tạo suy diễn/điểm/nhãn**.
3. Một người hoặc chương trình **dùng kết quả**.
4. Một hành động hoặc kết quả **ảnh hưởng đến cá nhân**.

Rủi ro có thể xuất hiện ngay ở bước tạo nhãn, ở bước chia sẻ nhãn hoặc khi nhãn được dùng để ra quyết định.

## 3. Sơ đồ từ dữ liệu tưởng như bình thường tới tổn hại

~~~mermaid
flowchart TD
    A[Hành vi học tập, thiết bị, lịch truy cập] --> B[Thu và liên kết dữ liệu]
    B --> C[Feature và hồ sơ cá nhân]
    C --> D[Suy diễn thuộc tính hoặc điểm rủi ro]
    D --> E[Dashboard, API, AI hoặc đối tác nhận]
    E --> F{Kết quả dùng để làm gì?}
    F --> G[Hỗ trợ tự nguyện, phù hợp]
    F --> H[Xếp hạng / hạn chế / từ chối cơ hội]
    H --> I[Bất lợi, kỳ thị, mất quyền hoặc phân biệt đối xử]
    G --> J[Đánh giá hiệu quả và quyền của người học]
    I --> K[Phản hồi, khắc phục và đánh giá lại]
~~~

Trong sơ đồ, **cùng một điểm dự báo** có thể dẫn tới tác động khác nhau. Một cảnh báo nhằm **mời người học nhận hỗ trợ tự nguyện** có thể khác rất xa việc dùng điểm đó để **tự động cắt cơ hội học bổng**. Đánh giá rủi ro phải xét **hành động theo sau suy diễn**, không chỉ độ chính xác của thuật toán.

### 3.1. Rủi ro có thể xảy ra dù không có kẻ tấn công

Một doanh nghiệp có thể vận hành hệ thống đúng thiết kế, không bị hack và không làm lộ database, nhưng vẫn gây tổn hại do suy diễn sai hoặc chính sách phân loại bất công. Đây là điểm khác quan trọng giữa **privacy risk** và cách đánh giá chỉ tập trung vào mất tính bí mật, toàn vẹn hoặc sẵn sàng của hệ thống.

### 3.2. Không chỉ dữ liệu nhạy cảm mới gây hại

Mã vùng, lịch truy cập, lựa chọn thiết bị hoặc tốc độ làm bài có vẻ bình thường nhưng có thể là **proxy** cho nguồn lực kinh tế, khuyết tật, tuổi hoặc điều kiện xã hội trong một bối cảnh cụ thể. Cần đánh giá **khả năng suy luận và cách dùng**, không chỉ nhãn của trường.

## 4. Những cơ chế suy diễn thường gặp

| Cơ chế | Cách xảy ra | Ví dụ rủi ro |
| --- | --- | --- |
| **Correlation** | Liên hệ thống kê giữa các biến | Giờ học muộn bị diễn giải như thiếu kỷ luật |
| **Proxy inference** | Trường gián tiếp phản ánh đặc điểm khác | Mã vùng được dùng thay cho điều kiện kinh tế |
| **Cross-dataset linkage** | Ghép thông tin từ nhiều hệ thống | Tiến độ học và lịch hỗ trợ tiết lộ hoàn cảnh cá nhân |
| **Behavioral profiling** | Tạo mẫu hành vi lâu dài | Điểm “khả năng rời bỏ dịch vụ” được dùng để hạn chế ưu đãi |
| **Attribute inference** | Đoán thuộc tính không khai trực tiếp | Dự đoán tình trạng sức khỏe từ nội dung từng xem |
| **Group inference** | Gán giả định về người dựa vào nhóm | Xếp tất cả người ở vùng mạng yếu là ít nghiêm túc |
| **Re-identification** | Nối dữ liệu tưởng không định danh với người thật | Ghép vị trí hiếm với lịch lớp học để nhận dạng |
| **Membership inference** | Suy đoán người có thuộc một tập dữ liệu cụ thể không | Bộc lộ khả năng một người thuộc tập hồ sơ nhạy cảm |
| **Model inversion/extraction of personal signals** | Đầu ra hoặc tương tác với mô hình bộc lộ thông tin từ dữ liệu | Nội dung mô hình tiết lộ thông tin riêng tư có liên quan |
| **Feedback loop** | Quyết định dựa trên dự đoán tạo dữ liệu mới củng cố dự đoán | Ít cơ hội hỗ trợ → điểm thấp → càng bị đánh giá thấp |

**Không cần hướng dẫn khai thác kỹ thuật** mới có thể đánh giá rủi ro. Điều quan trọng là xác định đối tượng có thể suy diễn, thông tin có thể lộ, hệ thống/bên nhận tiếp cận và tổn hại dự kiến.

### 4.1. Một suy diễn có thể tồn tại mà chưa được lưu

Hệ thống có thể tính điểm trên request rồi xóa kết quả; trong thời gian dùng để quyết định, hoạt động suy diễn vẫn cần được xem xét. Ngược lại, lưu điểm trong warehouse nhiều năm có thể mở rộng rủi ro qua các mục đích và bên nhận.

### 4.2. Suy diễn không đồng nghĩa sự thật

Điểm “70% khả năng bỏ học” là **dự báo trong điều kiện dữ liệu, nhãn và mô hình cụ thể**. Nó không chứng minh người học sẽ bỏ học và không giải thích trực tiếp nguyên nhân. Truyền đạt kết quả như chẩn đoán chắc chắn làm tăng rủi ro kỳ thị và quyết định sai.

## 5. Dữ liệu nhạy cảm có thể được suy ra từ dữ liệu không nhạy cảm

Một hệ thống không hỏi trực tiếp tình trạng sức khỏe nhưng có thể suy đoán từ:

- Nội dung khóa học hoặc bài viết người dùng thường xem.
- Lịch truy cập, gián đoạn học và yêu cầu hỗ trợ.
- Đặc trưng giọng nói hoặc cách tương tác khi làm bài.
- Lịch sử vị trí và sự kiện theo thời gian.
- Lựa chọn thiết bị hỗ trợ tiếp cận.
- Các liên hệ giữa dữ liệu cá nhân và dữ liệu bên ngoài.

**Nguy cơ chính:** Cá nhân có thể không biết hệ thống **đã tạo thuộc tính mới về họ** và sử dụng thuộc tính đó ở một bối cảnh họ không dự kiến.

### 5.1. Nhãn đặc biệt/nhạy cảm và luật áp dụng

Dưới GDPR, Điều 9 đặt ra chế độ điều kiện riêng với một số **special categories of personal data**. Việc một mô hình suy diễn thông tin về sức khỏe hoặc các đặc điểm thuộc nhóm đó cần được đánh giá cẩn thận về nội dung, độ tin cậy, mục đích, xử lý và điều kiện áp dụng.

Không nên tuyên bố mọi điểm số “nguy cơ nghỉ học” đương nhiên là dữ liệu sức khỏe hoặc ngược lại coi mọi dữ liệu suy diễn là không nhạy cảm chỉ vì được tạo bằng thuật toán. Cách phân loại phụ thuộc vào **bản chất thông tin, ngữ cảnh và khuôn khổ pháp luật**.

### 5.2. Thuộc tính suy diễn có thể tác động đến người thứ ba

Một mô hình phân tích bài nhóm có thể suy đoán đặc điểm của những bạn học không trực tiếp cung cấp dữ liệu cho tính năng. Một mô hình suy đoán quan hệ gia đình hoặc mạng xã hội cũng có thể tạo thông tin về người không sử dụng dịch vụ. Cần đánh giá **phạm vi chủ thể dữ liệu**, không chỉ người tạo tài khoản.

## 6. Phân biệt đối xử trực tiếp, gián tiếp và theo nhóm giao thoa

### 6.1. Phân biệt đối xử trực tiếp

Trong ngữ cảnh khái quát, là trường hợp một người bị đối xử bất lợi trực tiếp vì một đặc điểm được bảo vệ theo khuôn khổ có liên quan. Ví dụ một quy tắc ra quyết định dùng trực tiếp thuộc tính được luật bảo vệ để loại một nhóm khỏi cơ hội, khi không có căn cứ/ngoại lệ phù hợp.

### 6.2. Phân biệt đối xử gián tiếp

Một quy tắc **có vẻ trung lập** có thể gây bất lợi không tương xứng cho một nhóm nhất định.

Ví dụ: “Chỉ người học hoàn thành bài từ 19–21 giờ mỗi ngày mới được xét hỗ trợ.” Quy tắc không gọi tên nhóm nào, nhưng có thể loại trừ không tương xứng những người có ca làm việc hoặc trách nhiệm chăm sóc gia đình vào giờ đó.

Không thể kết luận hợp pháp/bất hợp pháp chỉ từ chênh lệch; phải xem **nhóm liên quan, tác động, mục tiêu hợp lệ, tính cần thiết, tương xứng và các biện pháp thay thế** theo luật.

### 6.3. Proxy discrimination

Hệ thống không dùng trực tiếp một đặc điểm được bảo vệ nhưng dùng **đặc trưng thay thế có tương quan** với đặc điểm đó. Loại bỏ cột giới tính, tuổi hoặc khuyết tật không tự động loại bỏ ảnh hưởng của chúng nếu các đặc trưng khác vẫn mang tín hiệu thay thế.

### 6.4. Giao thoa giữa nhiều đặc điểm

Một mô hình có thể có kết quả tương đối cân bằng khi xem từng nhóm lớn, nhưng gây bất lợi mạnh với **một nhóm giao thoa nhỏ**. Ví dụ, người học có điều kiện mạng hạn chế và dùng thiết bị hỗ trợ tiếp cận có thể bị chấm thấp hơn người chỉ thuộc một trong hai điều kiện.

Cần xem tính đại diện của nhóm nhỏ và nguy cơ tiết lộ thông tin khi báo cáo; không công bố số liệu nhóm quá nhỏ có thể nhận dạng cá nhân.

### 6.5. Bất lợi theo điều kiện xã hội vẫn là rủi ro đáng xem

Không phải mọi yếu tố như loại thiết bị hoặc chất lượng Internet đều là thuộc tính được bảo vệ trong mọi luật. Tuy nhiên, nếu dùng chúng gây mất cơ hội giáo dục, đó vẫn có thể là **rủi ro fairness, quyền riêng tư và chất lượng dịch vụ** cần đánh giá.

## 7. Privacy risk khác với model quality và fairness như thế nào?

Ba lớp này liên quan nhưng không trùng nhau.

| Lớp đánh giá | Câu hỏi | Tình huống minh họa |
| --- | --- | --- |
| **Privacy** | Dữ liệu về ai được thu, liên kết, suy ra và chia sẻ? Có cần thiết/minh bạch/có căn cứ không? | Dự đoán sức khỏe từ clickstream ngoài kỳ vọng |
| **Model quality** | Dự báo có chính xác, ổn định, hiệu chuẩn và phù hợp mục đích không? | Dữ liệu huấn luyện lỗi làm điểm nguy cơ sai |
| **Fairness/non-discrimination** | Lỗi hoặc kết quả có phân bố bất lợi cho nhóm/cá nhân nào không? | Người dùng mạng yếu bị gắn nhãn tiêu cực nhiều hơn |
| **Security** | Ai có thể truy cập, thay đổi hoặc lấy dữ liệu trái phép? | Bên ngoài truy cập trái phép nhãn suy diễn |
| **Accountability** | Ai quyết định dùng mô hình và ai có thể giải thích, kiểm tra, khắc phục? | Không có owner cho quyết định từ chối cơ hội |

Một mô hình dự báo rất chính xác vẫn có thể xử lý **dữ liệu không cần thiết hoặc quá xâm nhập**. Một mô hình không dùng dữ liệu nhạy cảm có thể vẫn **gây bất lợi qua proxy**. Một quyết định có người duyệt không mặc nhiên là công bằng nếu người duyệt chỉ bấm “chấp thuận” theo gợi ý máy.

## 8. Những loại tổn hại cần đưa vào sổ rủi ro

Đừng chỉ chấm điểm “có khả năng bị lộ dữ liệu không?”. Tác động với cá nhân có thể gồm:

- **Mất cơ hội học tập, học bổng, việc làm hoặc hỗ trợ** do nhãn sai.
- **Kỳ thị và tổn hại danh dự** khi dự đoán riêng tư được chia sẻ rộng.
- **Phân biệt đối xử** trực tiếp/gián tiếp hoặc bị đối xử kém bởi proxy.
- **Mất quyền tự chủ** khi người dùng không biết bị profiling và không có cách phản đối.
- **Xâm phạm đời sống riêng tư** do thu, liên kết và suy luận thông tin vượt kỳ vọng.
- **Lo lắng, áp lực tâm lý**, nhất là khi hệ thống gắn nhãn sức khỏe hoặc nguy cơ tiêu cực.
- **Rủi ro an toàn** nếu hệ thống khuyến nghị hoặc từ chối hỗ trợ sai.
- **Thiệt hại tài chính** khi một đánh giá không phù hợp ảnh hưởng phí, quyền lợi hoặc cơ hội.
- **Tác động dây chuyền** khi một nhãn sai được bên thứ ba coi là dữ kiện thực tế.
- **Khó sửa sai** vì điểm dự báo đã lan sang mô hình, dashboard, export và hồ sơ quyết định.

### 8.1. Mức thiệt hại không tỷ lệ đơn giản với số record

Một điểm dự báo sai dẫn tới từ chối học bổng có thể gây hại hơn hàng nghìn sự kiện lỗi kỹ thuật ít liên kết. Khi đánh giá, cần xét **mức nghiêm trọng, khả năng phục hồi, tính kéo dài và bối cảnh đối tượng**.

### 8.2. Tác động có thể tích lũy

Nếu một người liên tục bị đưa vào nhóm “ít tiềm năng”, hệ thống có thể gửi ít cơ hội, giảng viên có kỳ vọng thấp hơn và người đó thực sự đạt kết quả thấp hơn. Tác động không chỉ xảy ra tại một lần quyết định; cần kiểm tra **vòng đời và vòng phản hồi**.

## 9. Xây chuỗi nhân quả của một kịch bản rủi ro

Một dòng “AI có thể phân biệt đối xử” quá chung, khó kiểm soát. Hãy viết **kịch bản cụ thể**:

~~~text
Nguồn dữ liệu
  -> Cơ chế liên kết/suy diễn
  -> Đầu ra được lưu hoặc chia sẻ
  -> Bên sử dụng đầu ra
  -> Hành động đối với cá nhân
  -> Tổn hại có thể xảy ra
  -> Các biện pháp phòng ngừa/khắc phục
~~~

Ví dụ:

> Nền tảng lưu thời gian học chi tiết và loại thiết bị. Mô hình dùng hai biến để dự đoán nguy cơ bỏ học. Tín hiệu “điện thoại cũ + truy cập đứt quãng” làm điểm nguy cơ cao hơn với người có điều kiện mạng hạn chế. Bộ phận tuyển chọn dùng điểm để giảm ưu tiên học bổng, không kiểm tra từng trường hợp. Một số người học có động lực nhưng thiếu điều kiện công nghệ bị mất cơ hội, không biết lý do và không có kênh khiếu nại.

**Mỗi mắt xích đều có kiểm soát riêng:** Không cần thu loại thiết bị chi tiết? Có thể thay mục đích của dự đoán? Có thể giới hạn đầu ra chỉ để mời hỗ trợ? Có cần con người xem xét? Có thể kiểm tra sai lệch theo điều kiện kết nối?

### 9.1. Tách sự kiện đã xảy ra khỏi giả định

Trong PIA/DPIA, ghi rõ:

- **Điều đã xác minh:** hệ thống đang dùng những trường nào, nhóm nào nhận điểm, tác vụ nào dùng điểm.
- **Điều giả định:** đặc trưng có thể liên quan tới điều kiện kinh tế, nhóm nào có thể bị ảnh hưởng.
- **Điều cần kiểm chứng:** tỷ lệ lỗi theo nhóm, mức tác động và độ tin cậy của nhãn.

Không ghi suy đoán về một nhóm người như sự thật chắc chắn.

## 10. Data mapping cho rủi ro suy diễn

Một sơ đồ chỉ có “người dùng → database” chưa đủ. Cần theo dõi **thu → kết hợp → feature → model → output → quyết định → bên nhận → retention**.

~~~mermaid
flowchart TD
    A[Người học] --> B[Web/mobile, bài học, hỗ trợ]
    B --> C[(Sự kiện và hồ sơ nghiệp vụ)]
    C --> D[Join/identity mapping]
    D --> E[Feature store]
    E --> F[Model/Rules suy diễn]
    F --> G[Điểm/nhãn về cá nhân]
    G --> H[Dashboard cho nhân viên]
    G --> I[API đến hệ thống quyết định]
    G --> J[Nhà cung cấp nếu có]
    H --> K[Can thiệp hỗ trợ hoặc xếp hạng]
    I --> K
    J --> L[Bản sao và mục đích downstream]
    G --> M[Retention, quyền và xóa]
    K --> N[Phản hồi về dữ liệu tương lai]
    N --> C
~~~

### 10.1. Metadata cần lập danh mục

| Thành phần | Nội dung cần biết |
| --- | --- |
| Data source | Người nhập, thiết bị, đối tác, dữ liệu công khai hoặc suy luận |
| Subject scope | Ai bị phân tích, người thứ ba/trẻ em có liên quan không |
| Field/precision | Trường nào, mức chính xác, tần suất và thời lượng |
| Linkage | Cách nối dữ liệu, khóa và mục đích liên kết |
| Features | Những biến dùng làm đầu vào dự đoán |
| Model/rules | Loại suy diễn, phiên bản, owner và hạn chế |
| Prediction/output | Điểm, nhãn, giải thích, độ tin cậy và nơi lưu |
| Decision | Hành động nào dựa vào kết quả, có người duyệt không |
| Recipient | Nội bộ, processor, controller khác, export và nhà xử lý phụ |
| Rights/choices | Cơ chế truy cập, phản đối, chỉnh sửa, rút hoặc các quyền khác khi áp dụng |
| Retention | Dữ liệu đầu vào, features, nhãn, log, backup và mô hình |
| Risk evidence | Kiểm thử, phản hồi người dùng, rủi ro còn lại và phê duyệt |

Không được bỏ **dữ liệu suy diễn và bản sao** khỏi data inventory chỉ vì chúng không nằm trong hồ sơ người dùng chính.

## 11. Một mô hình “nguy cơ bỏ học” có thể sai ở đâu?

### 11.1. Biến đại diện không phản ánh mục tiêu

Tỷ lệ xem video liên tục có thể không đo được khả năng học: một người tải nội dung về đọc offline, học bằng tài liệu in hoặc chuyển đổi thiết bị thường xuyên vẫn có thể hiểu bài.

### 11.2. Dữ liệu thiếu không phải là hành vi tiêu cực

Mất kết nối hoặc không bật SDK có thể dẫn đến ít sự kiện. Nếu mô hình hiểu “ít sự kiện = không học”, nó có thể gây bất lợi cho người mạng yếu hoặc ưu tiên quyền riêng tư. **Missing data** cần được xử lý như một trạng thái có nhiều nguyên nhân, không mặc định là ý thức kém.

### 11.3. Nhãn huấn luyện có thể mang thiên lệch quá khứ

Nếu nhãn “người học không phù hợp” được tạo từ đánh giá chủ quan trước đây, mô hình có thể học và tái tạo định kiến cũ. Tập huấn luyện lớn không tự sửa nhãn sai hoặc mục tiêu mang bất công.

### 11.4. Mục đích đo lường khác mục đích can thiệp

Một điểm giúp nhóm chăm sóc **tìm người cần hỗ trợ** không tự phù hợp để **xếp hạng học bổng**. Mỗi mục đích ra quyết định phải được đánh giá riêng về tính cần thiết, căn cứ, fairness và tác động.

### 11.5. Dữ liệu thay đổi theo thời gian

Hành vi học của một khóa mới, thiết bị mới hoặc sau thay đổi lịch làm việc có thể khác tập huấn luyện. Một mô hình từng cân bằng có thể tạo sai lệch khi ngữ cảnh thay đổi; cần giám sát **data drift, concept drift và tác động theo nhóm**.

## 12. Các kiểu sai lệch trong vòng đời AI/ML

| Giai đoạn | Nguồn sai lệch | Rủi ro đối với người học |
| --- | --- | --- |
| **Sampling** | Chỉ thu người bật tracking | Mô hình không đại diện nhóm ưu tiên privacy |
| **Measurement** | Event phụ thuộc thiết bị/mạng | Người truy cập offline bị đánh giá sai |
| **Labeling** | Nhãn từ quyết định chủ quan | Lặp lại định kiến của người đánh giá |
| **Representation** | Nhóm nhỏ hiếm trong dữ liệu | Độ lỗi cao nhưng không được phát hiện |
| **Feature engineering** | Biến proxy chứa thông tin nhạy cảm | Loại cột nhạy cảm nhưng tác động vẫn tồn tại |
| **Training objective** | Tối ưu tổng accuracy | Bỏ qua lỗi nghiêm trọng của nhóm thiểu số |
| **Evaluation** | Test set giống training, thiếu ngữ cảnh mới | Không phát hiện sai lệch khi triển khai |
| **Deployment** | Dùng điểm cho mục đích khác | Tổn hại vượt phạm vi được đánh giá |
| **Human use** | Người duyệt tin AI quá mức | Quyết định bất lợi không có kiểm tra thực chất |
| **Feedback** | Kết quả quyết định trở thành nhãn mới | Vòng bất công ngày càng mạnh |

### 12.1. Accuracy cao chưa đủ

Nếu 95% người học không bỏ khóa, một mô hình luôn dự đoán “không bỏ” sẽ đạt 95% accuracy nhưng **không giúp phát hiện người thực sự cần hỗ trợ**. Ngược lại, mô hình dự báo tương đối đúng tổng thể vẫn có thể có lỗi cao với nhóm dùng công nghệ hỗ trợ.

### 12.2. Dữ liệu đại diện không đồng nghĩa thu tất cả dữ liệu nhạy cảm

Để đánh giá fairness có thể cần thông tin về nhóm liên quan, nhưng việc thu thêm dữ liệu đặc biệt/nhạy cảm **tạo nghĩa vụ và rủi ro riêng**. Cần xem cơ sở pháp lý, tính cần thiết, phương án kiểm thử ít xâm nhập và quản trị truy cập; không mở rộng thu vô hạn với lý do “cần chống thiên lệch”.

## 13. Các thước đo fairness: biết dùng nhưng không thờ phụng một con số

Một hệ thống phân loại có thể được kiểm tra theo những đại lượng sau, với điều kiện có **nhãn thực tế đáng tin cậy**, nhóm so sánh phù hợp và dữ liệu đủ chất lượng.

| Thước đo | Ý nghĩa | Câu hỏi |
| --- | --- | --- |
| **Positive prediction rate** | Tỷ lệ được mô hình gắn nhãn dương theo nhóm | Nhóm nào bị gắn “nguy cơ cao” thường xuyên hơn? |
| **False positive rate (FPR)** | Trong những người thực tế không thuộc nhóm dương, tỷ lệ bị dự đoán dương | Nhóm nào bị gắn cảnh báo sai nhiều hơn? |
| **False negative rate (FNR)** | Trong người thực tế thuộc nhóm dương, tỷ lệ bị bỏ sót | Nhóm nào không được phát hiện để hỗ trợ? |
| **True positive rate (TPR)** | Trong người thực tế thuộc nhóm dương, tỷ lệ được phát hiện | Khả năng tiếp cận hỗ trợ có khác nhau? |
| **Precision / PPV** | Trong người bị dự đoán dương, bao nhiêu người thực sự dương | Có nhiều nhãn cảnh báo không đáng tin? |
| **Calibration** | Điểm dự đoán có phản ánh tần suất xảy ra thực tế không | Nhóm điểm 0,7 có khoảng 70% kết quả xảy ra không? |
| **Coverage** | Tỷ lệ người có dữ liệu đủ để mô hình áp dụng | Người học offline có bị loại khỏi đánh giá không? |
| **Error severity** | Mỗi loại lỗi gây tác động gì | Lỗi gắn nhãn sai có làm mất học bổng không? |

### 13.1. Ví dụ số giả lập

Một mô hình cảnh báo “nguy cơ bỏ học cao” được kiểm tra với hai nhóm giả định A và B. Mỗi nhóm có 100 người **thực tế không bỏ học** trong kỳ đánh giá.

- Trong nhóm A, 20 người bị gắn cảnh báo sai → **FPR = 20/100 = 20%**.
- Trong nhóm B, 5 người bị gắn cảnh báo sai → **FPR = 5/100 = 5%**.

Chênh lệch này là **tín hiệu cần điều tra**, nhất là nếu điểm cảnh báo được dùng cho quyết định bất lợi. Nó **chưa đủ** để kết luận nguyên nhân, tính hợp pháp hoặc tổng thể fairness vì còn cần kiểm tra định nghĩa nhóm, nhãn, sai số thống kê, quy mô mẫu, mục đích và tác động thật.

### 13.2. Bài toán không có một thước đo đúng cho mọi trường hợp

Các tiêu chí như **demographic parity, equal opportunity, equalized odds và calibration** có thể đưa ra yêu cầu khác nhau và **không luôn đồng thời đạt được**, đặc biệt khi tỷ lệ sự kiện nền khác nhau giữa nhóm. Việc chọn thước đo phải căn cứ **loại quyết định, hậu quả của từng loại sai, mục tiêu công bằng, luật áp dụng và ý kiến những người bị ảnh hưởng**.

Không được chọn chỉ số có vẻ đẹp nhất để khẳng định hệ thống “không phân biệt đối xử”.

### 13.3. Xem cả chất lượng hỗ trợ cuối cùng

Nếu mô hình gây khác biệt về cảnh báo nhưng đội hỗ trợ rà soát đúng và không tạo bất lợi, tác động có thể khác một hệ thống tự động từ chối. Tuy vậy vẫn cần xem **kỳ thị nội bộ, việc lưu nhãn và tác động gián tiếp**; không chỉ số người thực sự bị từ chối.

## 14. Thống kê nhóm nhỏ và nguy cơ tiết lộ trong chính hoạt động audit

Fairness audit có thể vô tình tạo một kho mới kết hợp **định danh, thuộc tính nhạy cảm, điểm rủi ro và kết quả** — một tập dữ liệu rất nhạy cảm.

### 14.1. Rủi ro khi nhóm quá nhỏ

Một bảng kết quả “tất cả người dùng một nhóm hiếm đều bị gắn nhãn sức khỏe” có thể tiết lộ thông tin, dù không có tên. Công bố theo trường học, lớp học hoặc nhóm giao thoa quá nhỏ có thể dễ nhận dạng.

### 14.2. Biện pháp thực tế

- Chỉ thu thuộc tính đánh giá khi có căn cứ/điều kiện và nhu cầu phù hợp.
- Xác định nhóm cần đánh giá từ rủi ro thực, không tự tạo nhãn nhạy cảm bằng suy đoán không đáng tin.
- Giới hạn quyền truy cập dữ liệu audit và tách khỏi nhóm vận hành quyết định.
- Sử dụng dữ liệu tổng hợp, ngưỡng kích thước nhóm hoặc phương pháp thống kê bảo vệ quyền riêng tư phù hợp.
- Giới hạn mục đích: dữ liệu audit không được dùng lại để tiếp thị, chấm điểm hay phân loại người học.
- Có lịch lưu giữ và xử lý yêu cầu quyền thích hợp.
- Với mẫu nhỏ, báo cáo **độ không chắc chắn**, không kết luận chắc chắn từ vài trường hợp.

### 14.3. Không thu thêm dữ liệu nhạy cảm chỉ để có dashboard đẹp

Nếu chưa có căn cứ để thu đặc điểm được bảo vệ, xem phương án **đánh giá chất lượng và tác động** bằng dữ liệu hiện có, khảo sát tự nguyện có điều kiện, nghiên cứu có phương pháp hoặc chuyên gia phù hợp. Không suy ra rằng cần tạo một hệ thống suy đoán dân tộc/sức khỏe cho mọi người để kiểm tra fairness.

## 15. Suy diễn từ dữ liệu vị trí, thời gian và thiết bị

### 15.1. Vị trí

Vị trí chính xác và lịch trình có thể giúp suy ra nơi ở, nơi làm việc, thói quen, mối quan hệ hoặc những địa điểm nhạy cảm. Ngay cả khu vực được làm tròn vẫn có thể bộc lộ thông tin khi kết hợp lịch lớp học hoặc timestamp hiếm.

**Thiết kế ít rủi ro:** Nếu chỉ cần tìm trung tâm học gần khu vực, cho người dùng nhập quận/thành phố hoặc dùng vị trí **theo yêu cầu, trong phiên và mức chính xác cần thiết**, thay thu GPS liên tục.

### 15.2. Thời gian hoạt động

“Thường truy cập sau nửa đêm” không đủ để kết luận người học thiếu kỷ luật, có bệnh, có vấn đề gia đình hoặc trạng thái tâm lý nhất định. Có thể có nhiều lời giải thích hợp lý: ca làm việc, múi giờ, thiết bị dùng chung hoặc lựa chọn cá nhân.

**Thiết kế ít rủi ro:** Dùng dữ liệu thời gian khi thật sự cần cho vận hành hoặc phân tích được đánh giá; hạn chế biến timestamp chính xác thành nhãn nhân cách.

### 15.3. Thiết bị và kết nối

Điện thoại cũ, băng thông thấp, phiên bị ngắt hoặc dùng trình đọc màn hình không phải bằng chứng năng lực thấp. Khi chúng trở thành đặc trưng quyết định, mô hình có thể gắn bất lợi của điều kiện tiếp cận thành nhãn “chất lượng người học”.

**Thiết kế ít rủi ro:** Tách khả năng sử dụng dịch vụ khỏi đánh giá con người; không dùng tín hiệu mạng/thiết bị để trừng phạt hoặc hạ cơ hội khi không chứng minh tính cần thiết, tương xứng và fairness.

## 16. Rủi ro suy diễn qua dữ liệu log, metric và trace

Telemetry phục vụ an toàn/quan sát có thể trở thành nguồn profiling ngoài dự kiến nếu gắn user ID hoặc nối với dữ liệu nghiệp vụ.

Ví dụ:

- Log đường dẫn chứa tên khóa học nhạy cảm.
- Trace baggage có email và mã học viên.
- Metric label gắn từng user ID khiến hoạt động của một người thành chuỗi dài hạn.
- Error report chứa text người dùng nhập.
- Session replay ghi lại nội dung biểu mẫu hoặc câu trả lời.

### 16.1. Giới hạn mục đích observability

Dữ liệu sửa lỗi không nên mặc nhiên trở thành nguồn dùng để **đánh giá kỷ luật, dự đoán sức khỏe hoặc nhắm quảng cáo**. Nếu muốn thêm mục đích mới, phải đánh giá căn cứ, sự tương thích khi luật có quy tắc, minh bạch, dữ liệu tối thiểu và rủi ro cho cá nhân.

### 16.2. Các phương án giảm suy diễn

| Dữ liệu đang có | Phương án cân nhắc |
| --- | --- |
| URL đầy đủ chứa truy vấn | Route template và mã lỗi |
| User ID trong mọi metric | Metric theo service, nhóm đủ lớn |
| Raw request body | Trường được allowlist, không ghi nội dung nhạy cảm |
| Trace nối mọi phiên | ID ngắn hạn theo request khi đủ cho debug |
| Telemetry lưu vô thời hạn | Lịch lưu theo mục đích và lớp dữ liệu |
| Session replay đại trà | Điều tra có phạm vi, mẫu phù hợp hoặc phương án không ghi nội dung |
| Cấp quyền telemetry cho mọi nhóm | Phân quyền theo nhiệm vụ, audit truy cập |

Không cắt bỏ những sự kiện an toàn thực sự cần thiết; hãy xác định **trường và thời hạn đủ cho mục đích bảo mật**.

## 17. Re-identification và liên kết các tập dữ liệu

### 17.1. Bỏ tên không nhất thiết làm dữ liệu vô danh

Một dataset không có email nhưng có **timestamp chi tiết, mã thiết bị, vị trí và chuỗi bài đã xem** có thể vẫn liên kết với một cá nhân. Hash email hoặc thay user ID bằng mã giả thường là **pseudonymization**, không tự bảo đảm dữ liệu đã ẩn danh hiệu quả.

### 17.2. Ghép dữ liệu qua nhiều bên

Một nhà cung cấp có dữ liệu hành vi có thể liên kết dữ liệu với nguồn khác trong phạm vi khả năng kỹ thuật hoặc điều kiện xử lý của họ. Khi đánh giá rủi ro, cần xem:

- Bên nhận có định danh hoặc khóa đối chiếu nào?
- Có thể nối sự kiện qua thiết bị, tài khoản hoặc mạng không?
- Tập dữ liệu có các tổ hợp hiếm không?
- Có dữ liệu công khai/từ đối tác nào làm tăng khả năng xác định cá nhân?
- Có hoạt động xử lý/mục đích thứ cấp của vendor không?

### 17.3. Giảm rủi ro liên kết

Chỉ gửi **dữ liệu cần cho nhiệm vụ**, giảm độ chi tiết, không dùng chung ID xuyên mục đích khi không cần, tách quyền truy cập và kiểm tra dữ liệu tổng hợp có còn khả năng nhận dạng hay không. Hợp đồng và biện pháp bảo mật cần đi cùng **giới hạn payload và kiểm chứng hành vi nhà cung cấp**.

## 18. Rủi ro suy diễn qua mô hình AI và mô hình ngôn ngữ

Một mô hình AI có thể tạo nhãn hoặc câu trả lời mới về người dùng, không chỉ lưu dữ liệu đầu vào.

### 18.1. Các điểm cần xét

1. **Prompt/input:** có gửi toàn bộ hồ sơ cá nhân khi chỉ cần một câu hỏi hiện tại không?
2. **Retrieval:** bộ truy xuất có lấy tài liệu của người khác hoặc dữ liệu nhạy cảm ngoài phạm vi không?
3. **Embeddings/features:** có thể liên kết với tài khoản hoặc suy ra thông tin riêng tư không?
4. **Output:** mô hình có bịa hoặc suy đoán đặc điểm nhạy cảm về người học không?
5. **Action:** câu trả lời/điểm dự đoán có được dùng để xếp hạng hoặc quyết định bất lợi không?
6. **Logging:** prompt, output, safety logs và evaluation datasets được giữ ở đâu?
7. **Training use:** nhà cung cấp hoặc tổ chức có dùng lại dữ liệu cho huấn luyện chung không?
8. **Rights:** có cách tìm, dừng, hạn chế, giải thích hoặc xử lý dữ liệu liên quan khi áp dụng quyền không?

### 18.2. Phân biệt suy diễn sai với sự thật

Một chatbot viết “người học này có dấu hiệu rối loạn tâm lý” dựa vào vài câu hỏi không có giá trị chẩn đoán. Nếu hệ thống lưu câu đó thành thuộc tính hồ sơ và gửi cho giảng viên, suy đoán sai có thể trở thành một **dữ kiện được tổ chức đối xử như thật**.

Kiểm soát cần xem: hạn chế prompt, yêu cầu căn cứ khi tạo nhãn, không tạo thuộc tính nhạy cảm khi không cần, đánh dấu độ không chắc chắn, kiểm tra con người, giới hạn bên nhận và khả năng sửa/xóa theo luật.

### 18.3. Suy diễn thành viên và rò rỉ từ mô hình

Một mô hình có thể bộc lộ dấu hiệu rằng một cá nhân thuộc tập dữ liệu huấn luyện hoặc chứa thông tin riêng tư trong đầu ra. Cần xem **quy mô dữ liệu, khả năng ghi nhớ, phân quyền truy vấn, đánh giá rủi ro lộ thông tin, giới hạn mục đích và biện pháp kỹ thuật phù hợp**.

Mục tiêu đánh giá là ngăn lộ, không phải cung cấp quy trình khai thác hệ thống của người khác.

## 19. Nhãn và quyết định: chọn mục đích sử dụng trước khi tạo mô hình

Một trường “risk_score” mơ hồ rất dễ bị các phòng ban dùng cho nhiều mục đích.

### 19.1. Hai cách dùng cùng điểm

| Mục đích sử dụng | Tác động tiềm tàng | Yêu cầu thiết kế |
| --- | --- | --- |
| Mời học viên nhận hỗ trợ học tập tự nguyện | Có thể hữu ích nếu không kỳ thị và chính xác | Giới hạn chia sẻ, kiểm tra sai lệch, quyền từ chối phù hợp |
| Loại người khỏi danh sách học bổng | Rủi ro bất lợi đáng kể | Đánh giá căn cứ riêng, tính cần thiết, fairness, quyền và giám sát con người |
| Điều chỉnh nhắc học cá nhân | Có thể thay đổi trải nghiệm | Kiểm tra mục đích, lựa chọn, hạn chế theo dõi |
| Bán danh sách “ít tiềm năng” cho đối tác | Rủi ro mục đích thứ cấp và chia sẻ | Không coi là tự được phép vì đã có điểm |
| Tự động báo cho gia đình về “vấn đề tâm lý” | Có nguy cơ lộ dữ liệu nhạy cảm và sai sự thật | Đánh giá loại thông tin, thẩm quyền, độ tin cậy, tác động và luật |

### 19.2. Không gắn điểm dự báo thành thuộc tính danh tính vĩnh viễn

Nhãn “nguy cơ cao” có thể phù hợp **trong một thời điểm, mô hình và mục đích xác định**. Nếu giữ vĩnh viễn trên hồ sơ, mô hình mới hoặc điều kiện sống thay đổi không xóa được định kiến cũ. Cần quản lý **phiên bản, thời điểm hiệu lực, độ tin cậy, khả năng sửa và lịch lưu**.

## 20. Nghĩa vụ pháp lý và điều kiện xử lý cần đánh giá

### 20.1. GDPR: nguyên tắc cơ bản

Trong phạm vi GDPR có thể liên quan:

- **Điều 5(1)(a):** xử lý hợp pháp, công bằng, minh bạch.
- **Điều 5(1)(b)–(c):** giới hạn mục đích và tối thiểu hóa dữ liệu.
- **Điều 5(1)(d)–(e):** tính chính xác và giới hạn lưu giữ.
- **Điều 6:** cơ sở xử lý dữ liệu cá nhân.
- **Điều 9:** điều kiện bổ sung với một số nhóm dữ liệu đặc biệt.
- **Điều 12–15:** thông tin, minh bạch và quyền truy cập theo điều kiện.
- **Điều 16–18, 21:** một số quyền chỉnh sửa, xóa, hạn chế và phản đối trong phạm vi áp dụng.
- **Điều 22:** quy tắc riêng với quyết định chỉ dựa trên xử lý tự động, bao gồm profiling, tạo ra hệ quả pháp lý hoặc ảnh hưởng đáng kể tương tự theo điều kiện của điều khoản.
- **Điều 25:** data protection by design và by default.
- **Điều 35:** yêu cầu DPIA khi loại xử lý có khả năng dẫn đến rủi ro cao đối với quyền và tự do cá nhân theo tiêu chí áp dụng.

Không phải mọi **gợi ý bài học** đều thuộc Điều 22, nhưng cũng không được bỏ qua Điều 22 khi một hệ thống tự động quyết định quyền lợi có tác động đáng kể. Phải đánh giá **mức tự động hóa thực chất và hệ quả**.

### 20.2. Điều kiện cho dữ liệu suy diễn nhạy cảm

Nếu đầu ra hoặc hoạt động xử lý làm xuất hiện dữ liệu thuộc nhóm đặc biệt/nhạy cảm, cần đánh giá loại dữ liệu và chế độ tương ứng. Không tự động hợp thức hóa việc suy luận dữ liệu sức khỏe chỉ vì **người dùng đã đồng ý với hoạt động analytics chung**.

### 20.3. Quy định về phân biệt đối xử khác luật bảo vệ dữ liệu

Một hành vi có thể đồng thời chịu điều chỉnh bởi **luật chống phân biệt đối xử, giáo dục, lao động, tài chính, bảo vệ người tiêu dùng hoặc quy định AI chuyên ngành**, tùy quốc gia. Không suy luận rằng tuân thủ GDPR hoặc luật dữ liệu là đủ để bảo đảm quyết định là công bằng trong mọi lĩnh vực.

### 20.4. Luật Việt Nam cần kiểm tra đúng thời điểm

Việt Nam có khuôn khổ bảo vệ dữ liệu cá nhân và các quy định liên quan đến quyền, xử lý dữ liệu, bảo mật và những lĩnh vực cụ thể. Khi triển khai tại Việt Nam phải đối chiếu **quy định hiện hành và văn bản hướng dẫn áp dụng**, đặc biệt với dữ liệu nhạy cảm, trẻ em, thông báo, căn cứ xử lý và đánh giá tác động. Không sao chép nguyên điều kiện của GDPR thành một quy tắc nội địa chưa được xác minh.

## 21. Rủi ro đối với trẻ em và người dễ bị tổn thương

Trẻ em, người cần hỗ trợ tiếp cận hoặc người trong bối cảnh phụ thuộc vào dịch vụ giáo dục có thể chịu hậu quả lớn từ suy diễn và phân loại.

### 21.1. Ví dụ rủi ro

- AI gắn nhãn “khả năng kém” cho trẻ dựa trên tốc độ đọc, không xét nhu cầu hỗ trợ.
- Hệ thống giám sát thi nhận diện sai do thiết bị và môi trường khác nhau.
- Điểm dự báo về sức khỏe hoặc tâm lý được chia sẻ cho nhiều nhân viên không có nhiệm vụ.
- Dữ liệu hành vi của trẻ được dùng cho nhắm quảng cáo hoặc xây hồ sơ dài hạn ngoài kỳ vọng.

### 21.2. Biện pháp ưu tiên

- Tránh tạo **nhãn tiêu cực không cần thiết** hoặc suy diễn thuộc tính đặc biệt/nhạy cảm.
- Không dùng một điểm dự đoán làm căn cứ duy nhất cho quyết định ảnh hưởng lớn khi luật/quy trình yêu cầu giám sát và kiểm tra.
- Cung cấp thông tin dễ hiểu phù hợp đối tượng, xem quyền và vai trò người đại diện theo luật.
- Đảm bảo người có dữ liệu có kênh **sửa thông tin sai, phản hồi và yêu cầu xem xét** khi áp dụng.
- Giới hạn người nhận, thời hạn lưu và khả năng sử dụng lại nhãn.
- Đánh giá tác động không chỉ trên người học “trung bình”, mà với nhóm có điều kiện tiếp cận khác nhau.

## 22. Khung đánh giá rủi ro PIA/DPIA theo kịch bản tổn hại

Một cách làm thực hành gồm **mười bước**, được điều chỉnh theo mức rủi ro và khuôn khổ áp dụng.

1. **Mô tả hoạt động xử lý:** mục đích, người liên quan, dữ liệu, hệ thống và kết quả dự kiến.
2. **Xác định cơ sở/điều kiện:** hoạt động có được xử lý không, có dữ liệu đặc biệt hoặc yêu cầu pháp lý riêng không?
3. **Vẽ data flow:** nguồn, liên kết, features, nhãn, quyết định, bên nhận, lưu giữ, xóa.
4. **Nhận diện kịch bản suy diễn:** thông tin nào có thể bị đoán hoặc gắn nhãn không mong muốn?
5. **Nhận diện kịch bản phân biệt:** quyết định nào có thể gây bất lợi, cho nhóm/cá nhân nào?
6. **Kiểm tra sự cần thiết và tương xứng:** có cách ít dữ liệu, ít suy diễn hoặc ít tác động hơn không?
7. **Đánh giá khả năng và mức tổn hại:** xét công nghệ, bối cảnh, độ nhạy, độ tin cậy và người nhận.
8. **Thiết kế kiểm soát và kiểm thử:** dữ liệu, mô hình, công bằng, quyền, giám sát con người.
9. **Đánh giá rủi ro còn lại:** khi nào phải thay thiết kế, không phát hành hoặc tham vấn theo quy định?
10. **Theo dõi sau triển khai:** drift, khiếu nại, thay đổi mục đích, bên nhận và bằng chứng.

**Quan trọng:** Một bản DPIA/PIA chỉ có danh sách mối đe dọa kỹ thuật mà không xác định **tổn hại với cá nhân** sẽ dễ bỏ sót rủi ro của suy diễn và phân biệt đối xử.

## 23. Phương pháp chấm mức rủi ro: hỗ trợ quyết định, không thay phán đoán

Có thể dùng ma trận nội bộ **khả năng × mức độ tác động** để ưu tiên kiểm soát. Nhưng phải ghi rõ các giả định và giới hạn.

### 23.1. Mức ảnh hưởng minh họa

| Mức | Mô tả khái quát |
| --- | --- |
| 1 – Thấp | Bất tiện nhỏ, dễ sửa, ít tác động tới người có dữ liệu |
| 2 – Hạn chế | Khó chịu hoặc mất riêng tư có thể khắc phục tương đối dễ |
| 3 – Đáng kể | Bị gắn nhãn, ảnh hưởng cơ hội hoặc tiết lộ thông tin gây tổn hại thực tế |
| 4 – Nghiêm trọng | Mất quyền lợi đáng kể, kỳ thị kéo dài hoặc lộ thông tin rất nhạy cảm |
| 5 – Rất nghiêm trọng | Tác động sâu, khó đảo ngược tới quyền, an toàn hoặc sinh kế của cá nhân |

### 23.2. Khả năng xảy ra minh họa

| Mức | Tiêu chí cần mô tả |
| --- | --- |
| 1 – Rất khó xảy ra | Có biện pháp mạnh, đường xảy ra ít hợp lý theo bằng chứng |
| 2 – Khó xảy ra | Chỉ xảy ra khi nhiều yếu tố bất thường cùng xuất hiện |
| 3 – Có thể xảy ra | Có điểm yếu hoặc hoàn cảnh phù hợp, chưa có kết luận chắc |
| 4 – Dễ xảy ra | Có nhiều điều kiện, thiếu kiểm soát và bằng chứng cảnh báo |
| 5 – Rất dễ xảy ra | Sự cố/lỗi đã quan sát hoặc quy trình gần như tất yếu tạo rủi ro |

Một điểm **4 × 4 = 16** có thể dùng để ưu tiên xử lý trong hệ thống chấm nội bộ. Nhưng **điểm số không tự quyết định tính hợp pháp**; một rủi ro ảnh hưởng nghiêm trọng có thể cần dừng phát hành dù xác suất ước tính không cao.

### 23.3. Cần xem yếu tố khó định lượng

- Người dễ bị tổn thương.
- Bất lợi không thể khôi phục hoàn toàn.
- Khả năng người dùng **không biết** có suy diễn hoặc quyết định.
- Bản sao ở bên thứ ba và độ khó sửa nhãn.
- Quy mô và khả năng lặp lại qua hàng nghìn người.
- Thiếu dữ liệu để ước lượng sai lệch.
- Quy tắc pháp luật định lượng không thể thay bằng risk score.

## 24. Sổ rủi ro mẫu cho suy diễn và phân biệt đối xử

| ID | Kịch bản | Tổn hại có thể xảy ra | Kiểm soát trọng tâm |
| --- | --- | --- | --- |
| INF-01 | Suy diễn sức khỏe từ nội dung học | Tiết lộ, kỳ thị, can thiệp sai | Không tạo nhãn nếu không cần; hạn mục đích và quyền |
| INF-02 | Ghép vị trí và lịch học để nhận dạng | Lộ lịch trình, mất riêng tư | Giảm precision, liên kết, thời gian giữ |
| INF-03 | Nhà cung cấp dùng ID để nối với nguồn khác | Hồ sơ đa mục đích ngoài kỳ vọng | Recipient allowlist, hợp đồng, kiểm chứng và giảm ID |
| INF-04 | AI bịa thuộc tính cá nhân rồi lưu hồ sơ | Hồ sơ sai, kỳ thị kéo dài | Không tự ghi nhãn nhạy cảm, review và sửa |
| DIS-01 | Điểm dự báo phạt người mạng yếu | Mất cơ hội học tập không tương xứng | Kiểm tra proxy, missingness, kênh hỗ trợ |
| DIS-02 | Mô hình sai lệch với người dùng công nghệ hỗ trợ | Thiếu hỗ trợ, đánh giá bất lợi | Kiểm thử nhóm, thay thiết kế và can thiệp phù hợp |
| DIS-03 | Dùng nhãn hỗ trợ để xét học bổng | Tái sử dụng sai mục đích, giảm quyền lợi | Purpose gate, cấm mục đích thứ cấp không được duyệt |
| DIS-04 | Dữ liệu huấn luyện chứa nhãn chủ quan | Khuếch đại thiên lệch quá khứ | Label audit, reviewer và dữ liệu kiểm chứng |
| INF-05 | Báo cáo fairness nhóm quá nhỏ | Lộ nhóm đặc biệt hoặc định danh gián tiếp | Giới hạn công bố, quyền và phương pháp bảo vệ |
| INF-06 | Điểm suy diễn được giữ mãi | Hồ sơ lỗi thời, lan sang quyết định khác | TTL, version, ngừng dùng và xóa phù hợp |
| DIS-05 | Người duyệt mặc nhiên theo AI | Tác động bất lợi thiếu xem xét thực chất | Giám sát có thẩm quyền, lý do và quyền phản hồi |
| INF-07 | Event analytics dùng lại cho profiling | Suy diễn ngoài kỳ vọng và mục đích | Tách hệ thống, cơ sở, điều kiện, lựa chọn và minh bạch |

Sổ này là điểm khởi đầu để chọn **kịch bản phù hợp với hệ thống thật**. Mỗi rủi ro cần có owner, bằng chứng, mức trước/sau kiểm soát và quyết định xử lý.

## 25. Privacy by Design: cắt chuỗi tổn hại ở nhiều điểm

Một chiến lược tốt không chỉ “làm AI công bằng hơn”; nó có thể **không tạo dữ liệu và không tạo nhãn có nguy cơ cao** ngay từ đầu.

~~~mermaid
flowchart LR
    A[Thu thập tối thiểu] --> B[Giảm liên kết và proxy]
    B --> C[Giới hạn feature/suy diễn]
    C --> D[Giới hạn người nhận và mục đích dùng]
    D --> E[Giám sát quyết định và quyền]
    E --> F[Xóa, sửa, kiểm tra tác động]
~~~

### 25.1. Các lớp phòng ngừa

- **Không thu:** bỏ dữ liệu không cần cho mục đích cụ thể.
- **Không kết hợp:** tránh nối nguồn không có lý do hoặc điều kiện phù hợp.
- **Không suy diễn:** bỏ việc tạo thuộc tính nhạy cảm hoặc không hữu ích.
- **Không đưa vào quyết định:** cấm dùng nhãn cho mục đích có thể gây bất lợi nếu chưa đánh giá.
- **Không chia sẻ rộng:** chỉ vai trò và bên nhận cần nhiệm vụ mới xem.
- **Không lưu lâu:** nhãn/feature có hạn hiệu lực, retention và lịch xóa.
- **Không bỏ quyền:** có minh bạch, truy cập, sửa sai, phản hồi và xem xét khi áp dụng.
- **Không phát hành khi rủi ro không thể giảm phù hợp:** có ngưỡng dừng và escalation.

### 25.2. Kiểm soát cần nối với hệ thống thật

Một quy tắc trong tài liệu “không dùng điểm để từ chối học bổng” chưa đủ nếu API điểm vẫn được cấp cho bộ phận xét học bổng. Cần **purpose-based access control, interface giới hạn trường, audit và test**, không chỉ đào tạo nhân viên.

## 26. Feature review: đánh giá proxy và tính cần thiết

Trước khi dùng một feature cho suy diễn, nên lập bảng:

| Feature | Lợi ích dự kiến | Nguy cơ suy diễn/proxy | Thử nghiệm và quyết định |
| --- | --- | --- | --- |
| Số bài đã hoàn thành | Biết tiến độ học | Có thể lệch khi học offline | Xem dữ liệu offline, mục đích và ngưỡng |
| Lịch truy cập từng giờ | Dự báo lịch học | Suy đoán việc làm, gia đình, sinh hoạt | Giảm precision hoặc không dùng |
| Loại điện thoại | Tối ưu giao diện kỹ thuật | Proxy cho điều kiện tài chính | Chỉ dùng cho chất lượng ứng dụng, không chấm người học |
| Điểm đánh giá học vụ | Hỗ trợ nhận biết nội dung khó | Nhãn chủ quan, khác biệt chấm | Kiểm tra chất lượng và công bằng |
| Mã vùng | Gợi ý địa điểm thực hành | Proxy địa lý/xã hội | Dùng khi cần tìm cơ sở, tránh xếp hạng khả năng |
| Nội dung chat hỗ trợ | Giải quyết yêu cầu hỗ trợ | Có thể chứa dữ liệu rất nhạy cảm | Không tự đưa vào scoring |
| Dấu hiệu dùng công nghệ hỗ trợ | Cải thiện khả năng tiếp cận | Có thể suy ra khuyết tật | Hạn mục đích và quyền, không dùng đánh giá năng lực |
| ID marketing | Phân biệt chiến dịch | Liên kết xuyên bối cảnh | Không đưa vào model học vụ nếu không cần |

### 26.1. Không chỉ loại cột nhạy cảm

Đánh giá feature nên xem **khả năng liên kết với đặc điểm được bảo vệ, cơ chế sinh dữ liệu, sai số theo nhóm và mục đích sử dụng cuối**. Loại bỏ một trường mà giữ nhiều proxy khác có thể ít hiệu quả.

### 26.2. Có thể chọn không dùng model

Nếu mục tiêu là phát hiện người chưa hoàn thành bài, đôi khi chỉ cần **cho người học tự đặt nhắc nhở** hoặc gửi lời mời hỗ trợ chung theo điều kiện thích hợp, thay vì tạo nhãn “có vấn đề” về từng người. Tính cần thiết của profiling phải được so với phương án không profiling.

## 27. Giám sát con người phải có ý nghĩa

Một nút “approve AI recommendation” không đủ khi người duyệt không có thời gian, quyền, dữ kiện hoặc khả năng đi ngược mô hình.

### 27.1. Điều kiện để giám sát có hiệu quả

- Người duyệt hiểu mục đích, giới hạn và độ không chắc chắn của điểm.
- Có thông tin bổ sung phù hợp để nhận ra dữ liệu thiếu hoặc sai.
- Có thẩm quyền **thay đổi hoặc bác bỏ** đề xuất của mô hình.
- Có thời gian và quy trình đánh giá theo từng trường hợp khi tác động cao.
- Các quyết định bất lợi có lý do và được kiểm tra.
- Có cơ chế ghi nhận override, lỗi hệ thống và phản hồi.
- Không dùng dashboard khiến con người mặc nhiên tin một con số tuyệt đối.

### 27.2. Cần kiểm tra tác động người duyệt

Nhân viên có thể bị ảnh hưởng bởi nhãn “nguy cơ cao” dù họ không ra quyết định tự động. Đây là **automation bias/anchoring**. Một thiết kế có thể giảm tác động bằng việc chỉ hiển thị thông tin thật sự cần, đặt cảnh báo về độ tin cậy và yêu cầu đánh giá nguyên nhân trước khi ra quyết định.

### 27.3. Không giao trách nhiệm cho “AI”

Controller/tổ chức phải xác định **ai quyết định đưa mô hình vào quy trình và ai chịu trách nhiệm khắc phục**. Nhà cung cấp mô hình có thể hỗ trợ kỹ thuật nhưng không làm biến mất trách nhiệm của bên quyết định mục đích sử dụng.

## 28. Minh bạch: nói rõ dữ liệu suy diễn và tác động

Người dùng thường nhìn thấy điểm học và khóa học, nhưng không biết có nhãn riêng như **“ít tiềm năng”**, **“khả năng rời bỏ”** hoặc **“mức ưu tiên hỗ trợ”**.

### 28.1. Câu hỏi thông báo cần trả lời

- Những nhóm dữ liệu nào được thu và dùng để tạo điểm?
- Mục đích suy diễn là gì?
- Đầu ra là chỉ số thống kê, gợi ý hỗ trợ hay dùng để ra quyết định có ảnh hưởng?
- Ai xem được kết quả, có chia sẻ cho bên thứ ba không?
- Kết quả được lưu trong bao lâu?
- Cá nhân có những quyền/lựa chọn và kênh khiếu nại nào?
- Có rủi ro sai hoặc dữ liệu không đầy đủ không?
- Có điều kiện riêng về quyết định tự động/profiling theo luật áp dụng không?

### 28.2. Ví dụ thông báo theo ngữ cảnh

> “Tính năng hỗ trợ học tập có thể sử dụng tiến độ bài và các chỉ số học tập được mô tả để đề xuất khi nào bạn có thể cần thêm tài liệu. Kết quả là dự báo, không phải kết luận chắc chắn về năng lực. Vui lòng xem phần Quyền riêng tư để biết mục đích, dữ liệu, bên nhận, thời hạn và các quyền áp dụng.”

Mẫu này chỉ được sử dụng khi **đúng với hệ thống thật**. Nếu nhãn còn được dùng để quyết định học bổng, một thông báo như vậy có thể gây hiểu lầm nghiêm trọng.

### 28.3. Không dùng thông báo để hợp thức hóa một mục đích sai

Nói rõ “chúng tôi dự đoán tình trạng sức khỏe từ lịch sử xem bài” không tự làm hoạt động đó hợp pháp hoặc cần thiết. Minh bạch là một yêu cầu; **căn cứ, điều kiện, tính cần thiết và fairness** vẫn cần được đánh giá riêng.

## 29. Quyền của chủ thể dữ liệu đối với dữ liệu suy diễn

Tùy khuôn khổ, người dùng có thể có quyền được thông tin, truy cập dữ liệu cá nhân, chỉnh sửa dữ liệu sai, xóa, hạn chế, phản đối, rút đồng ý hoặc những quyền liên quan tới quyết định tự động.

### 29.1. Access không nên chỉ xuất dữ liệu đầu vào

Một yêu cầu truy cập có thể liên quan tới **nhãn/điểm suy diễn** đang gắn với người dùng, không chỉ biểu mẫu họ đã điền. Trong phạm vi GDPR, Điều 15 có quy định về quyền truy cập dữ liệu và các thông tin xử lý, và Điều 15(1)(h) liên quan thông tin về một số quyết định tự động.

Cần xác định các nguồn như **feature store, prediction logs, dashboard, profile table và đối tác** trong inventory của hệ thống quyền.

### 29.2. Chỉnh sửa dữ liệu sai và ghi nhận tranh chấp

Nếu một người học cho biết dữ liệu “không đăng nhập” thực ra là học offline, hệ thống cần quy trình xem xét thông tin, sửa dữ liệu nguồn khi thích hợp, đánh giá nhãn suy diễn và những quyết định chịu ảnh hưởng. Không nên trả lời “AI đã tính nên không sửa được”.

Một suy diễn có thể không có “giá trị đúng” đơn giản như ngày sinh, nhưng vẫn có thể có **đầu vào sai, cách diễn giải thiếu chính xác hoặc quyết định không công bằng** cần xem xét.

### 29.3. Rút đồng ý, phản đối và xóa

Nếu hoạt động chỉ dựa trên sự đồng ý bị rút, cần dừng các hoạt động tương lai trong phạm vi liên quan theo luật; dữ liệu/nhãn đã có phải được đánh giá về lưu giữ/xóa và ngoại lệ. Nếu có quyền phản đối phù hợp, cần quy trình thực thi quyền đó theo căn cứ thực tế, không ép người dùng chọn sai loại quyền.

### 29.4. Quyền quyết định tự động

Đối với các trường hợp thuộc GDPR Điều 22 và điều kiện áp dụng, cần xem các quy tắc và biện pháp bảo vệ, có thể gồm **can thiệp của con người, bày tỏ quan điểm và phản đối quyết định** trong những trường hợp luật quy định. Không nên khái quát quyền này cho mọi lời gợi ý tự động, nhưng phải nhận diện khi hệ quả đạt ngưỡng đáng kể.

## 30. Chia sẻ dữ liệu suy diễn cho đối tác và nhà cung cấp

Một **điểm nguy cơ, nhãn sở thích hoặc hồ sơ suy luận** có thể được đối tác xem như thông tin có giá trị hơn dữ liệu thô. Điều này làm tăng nguy cơ sử dụng lại ngoài mục đích ban đầu.

### 30.1. Cần phân biệt vai trò

- **Controller:** quyết định mục đích/phương tiện xử lý trong phạm vi luật áp dụng.
- **Processor:** xử lý thay mặt theo chỉ dẫn và nghĩa vụ phù hợp.
- **Subprocessor:** tham gia theo chuỗi được phép.
- **Controller độc lập:** quyết định mục đích xử lý riêng, cần đánh giá trách nhiệm/chia sẻ.
- **Bên cùng kiểm soát:** cùng quyết định trong trường hợp có điều kiện pháp lý tương ứng.

Một đối tác được cấp “risk score” để hỗ trợ học tập không mặc nhiên được dùng nó để **đánh giá tuyển dụng hoặc tiếp thị dự đoán**.

### 30.2. Hợp đồng và kỹ thuật phải song hành

- Mô tả mục đích được phép và **mục đích bị cấm**.
- Giới hạn trường, loại output, định danh và bản sao.
- Không cho dùng lại dữ liệu để huấn luyện chung nếu chưa đánh giá/được phép.
- Xác định dữ liệu suy diễn phát sinh thuộc vai trò nào.
- Kiểm soát chuyển quốc tế, nhà xử lý phụ và quyền truy cập.
- Có lịch lưu/xóa và cơ chế hỗ trợ quyền.
- Có cách xử lý khi phát hiện nhãn sai hoặc bị dùng ngoài mục đích.
- Kiểm thử payload, API và log thực, không dựa duy nhất DPA.

### 30.3. Không chia sẻ danh sách nhãn cho người không cần nhiệm vụ

Giảng viên có thể cần biết **người học yêu cầu hỗ trợ tài liệu** mà không cần biết mô hình suy diễn “tình trạng tâm lý”, “điều kiện kinh tế” hoặc “nguy cơ cao”. Chỉ chia sẻ **hành động cần thiết** khi phù hợp và đủ điều kiện có thể giảm rủi ro kỳ thị.

## 31. Lưu giữ, xóa và hết hiệu lực của nhãn suy diễn

Nhãn suy diễn không nên trở thành thuộc tính vĩnh viễn của con người.

### 31.1. Tách các loại dữ liệu

| Loại | Câu hỏi retention |
| --- | --- |
| Dữ liệu nghiệp vụ gốc | Cần giữ bao lâu cho chức năng/căn cứ? |
| Raw tracking events | Có thật sự cần và trong bao lâu? |
| Features | Có thể tính khi cần thay vì lưu dài hạn? |
| Điểm/nhãn cá nhân | Hết hiệu lực khi nào, khi nào phải tái đánh giá? |
| Lịch sử quyết định | Có nghĩa vụ giải trình hoặc lưu giữ riêng không? |
| Model training dataset | Có bản sao/phiên bản và điều kiện dùng không? |
| Prediction logs | Có thể ghi metadata tối thiểu thay nội dung nhạy cảm? |
| Bên nhận và vendor | Bản sao tồn tại ở đâu, cơ chế xóa/trả? |
| Backup/cache/queue | Có khôi phục hoặc phát lại nhãn cũ không? |

### 31.2. Nhãn cũ có thể tiếp tục gây hại sau khi mô hình đổi

Nếu điểm “ít tiềm năng” được lưu trong hệ thống tuyển chọn, model mới có thể đã sửa sai nhưng điểm cũ vẫn còn ảnh hưởng. Cần quản lý **nguồn, phiên bản, thời gian, trạng thái hiệu lực và ranh giới dùng kết quả**.

### 31.3. Xóa đầu vào không tự xóa mọi đầu ra

Dữ liệu cá nhân đã sinh ra feature, nhãn, report hoặc bản sao ở vendor có thể vẫn tồn tại. Khi có yêu cầu quyền hoặc hết mục đích, cần đánh giá cả **dữ liệu dẫn xuất, đầu ra và bản sao** theo nghĩa vụ áp dụng. Không khẳng định vô điều kiện rằng xóa một dòng ở database chính là hoàn tất.

## 32. Kiểm thử suy diễn và fairness trước phát hành

Một bộ kiểm thử cần kiểm tra **độ chính xác, rủi ro riêng tư, tác động và hành vi vận hành**. Không chỉ chạy một benchmark accuracy rồi coi như xong.

### 32.1. Test dữ liệu và tính cần thiết

1. Model chỉ nhận các trường trong feature contract được phê duyệt.
2. Dữ liệu của người không đủ điều kiện xử lý không đi vào pipeline liên quan.
3. Không có thông tin sức khỏe, văn bản riêng tư hay ID ngoài mục đích trong payload.
4. Data source không trộn tenant hoặc hồ sơ của người khác.
5. Dữ liệu thiếu/offline được xử lý rõ, không tự coi là kết quả xấu.
6. Data lineage cho phép xác định input, output và bên nhận.
7. Nhãn suy diễn có version/hiệu lực và retention.
8. Không tự động gửi nhãn cho bộ phận không được duyệt.

### 32.2. Test mô hình và tác động

9. Kiểm tra FPR/FNR/TPR theo những nhóm phù hợp và được phép đánh giá.
10. Kiểm tra calibration, coverage và độ không chắc chắn.
11. So sánh lỗi khi mạng chập chờn, thiết bị cũ, dùng assistive technology hoặc hoạt động offline với dữ liệu giả lập/thực nghiệm phù hợp.
12. Kiểm tra robustness khi input bị thiếu và khi chương trình học thay đổi.
13. Kiểm tra nhãn ground truth và các trường hợp bị label sai.
14. Xem tác động của quyết định theo sau: hỗ trợ, hạn chế, từ chối hay xếp hạng.
15. Kiểm tra override/giám sát con người có hiệu lực.
16. Kiểm tra cách phản hồi khi người học tranh chấp nhãn.
17. Kiểm tra nhóm giao thoa với phương pháp bảo vệ dữ liệu phù hợp.

### 32.3. Test AI và nhà cung cấp

18. Prompt/embedding/log không nhận trường nhạy cảm ngoài hợp đồng.
19. Kết quả AI không được tự động ghi thành thuộc tính hồ sơ mà không qua kiểm soát.
20. Đầu ra không tiết lộ thông tin của người học khác qua khả năng truy xuất.
21. Update model/SDK không mở mục đích và trường thu mới ngoài review.
22. Nhà cung cấp không dùng kết quả cho mục đích mới thiếu điều kiện.
23. Cơ chế xóa, truy xuất và ngừng xử lý có thể vận hành.
24. Khi mô hình không chắc hoặc thiếu dữ liệu, hệ thống có trạng thái **không kết luận** thay vì phán đoán tùy tiện.

## 33. Giám sát sau phát hành: drift, khiếu nại và vòng phản hồi

Một mô hình đã được kiểm thử có thể trở nên rủi ro khi **người dùng, nguồn dữ liệu, chương trình học hoặc mục đích sử dụng thay đổi**.

### 33.1. Chỉ số cần cân nhắc

| Chỉ số | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| FPR/FNR theo nhóm phù hợp | Phát hiện lỗi không đồng đều | Mẫu nhỏ và nhãn thiếu tin cậy |
| Calibration theo giai đoạn | Điểm còn phù hợp thực tế không | Không dùng dự báo như chắc chắn |
| Tỷ lệ dữ liệu thiếu | Có nhóm bị thiếu vì mạng/thiết bị? | Không đồng nhất thiếu dữ liệu với năng lực |
| Tỷ lệ model override | Nhân viên có thực sự xem xét? | Override thấp không tự chứng minh mô hình đúng |
| Khiếu nại về nhãn/đánh giá | Phát hiện tổn hại thực tế | Người học có thể không biết bị phân loại |
| Số trường ngoài contract | Data creep qua SDK/ETL | Cần phát hiện tại nguồn |
| Số lần dùng nhãn ngoài mục đích | Purpose creep | Kiểm tra API, export, quyền truy cập |
| Thời gian nhãn còn hiệu lực | Có lưu điểm cũ quá lâu? | Retention và stale decisions |
| Chênh lệch cơ hội sau quyết định | Nhóm nào có kết quả bất lợi? | Cần xem nhân quả và điều kiện luật |
| Tỷ lệ trường hợp cần hỗ trợ nhưng bị bỏ sót | Tác động của false negatives | Phải kiểm tra kênh hỗ trợ thay thế |

### 33.2. Các tín hiệu phải kích hoạt review

- Thêm nguồn dữ liệu, SDK, model hoặc feature mới.
- Đổi mục đích từ **hỗ trợ** sang **đánh giá/loại trừ**.
- Thay ngưỡng phân loại hoặc quyết định.
- Có chênh lệch lỗi mới theo nhóm.
- Nhận phản hồi về nhãn sai hoặc kỳ thị.
- Bên nhận mới hoặc nhà cung cấp đổi điều kiện dùng dữ liệu.
- Lộ dữ liệu suy diễn hoặc model output.
- Phát hiện một nhóm người dùng bị thiếu dữ liệu có hệ thống.
- Thay luật hoặc phát sinh nghĩa vụ mới.

### 33.3. Không tạo giám sát đời tư quá mức để đo fairness

Giám sát cần đủ để phát hiện rủi ro nhưng không nên đòi thu thêm lịch sử vị trí, sức khỏe hoặc thuộc tính đặc biệt của mọi người. Dùng **số liệu tổng hợp, nghiên cứu có điều kiện, dữ liệu được bảo vệ và cơ chế đánh giá được phê duyệt**.

## 34. Cấu trúc hồ sơ PIA/DPIA cho một hệ thống suy diễn

~~~yaml
# Mẫu học tập; giá trị placeholder phải thay bằng kết luận trước sản xuất.
assessment_id: privacy-inference-risk-example
product: learning_support
owner: product_and_privacy_owners
purpose: identify_learners_who_may_benefit_from_support
data_subjects:
  - learners
  - vulnerable_groups_if_applicable
data_sources:
  - learning_progress
  - optional_support_interactions_if_appropriate
features:
  - approved_course_completion_signals
excluded_features:
  - health_inferences
  - exact_location
  - raw_private_messages
  - arbitrary_device_fingerprint
inference:
  output: support_need_probability
  confidence_and_limitations: documented
decisions:
  allowed:
    - offer_non_punitive_optional_support
  prohibited_without_new_review:
    - deny_scholarship
    - penalize_learner
    - send_sensitive_label_to_unrelated_partner
legal_review:
  basis_and_conditions: requires_real_documented_conclusion
  special_data_check: required_if_relevant
  automated_decision_check: documented
privacy_risks:
  - sensitive_attribute_inference
  - cross_dataset_linkage
  - secondary_use
fairness_risks:
  - proxy_bias_from_connectivity
  - unequal_model_error
  - stigmatizing_labels
controls:
  - minimal_features
  - purpose_based_access
  - subgroup_quality_testing_when_lawful
  - human_review
  - correction_and_feedback
  - retention_and_deletion
data_recipients: documented_and_approved
rights_and_transparency: implemented_per_applicable_law
evidence:
  - data_flow_diagram
  - feature_review
  - performance_and_fairness_results
  - red_team_and_privacy_tests
risk_after_controls: pending_evidence_based_assessment
decision: pending_authorized_approval
review_triggers:
  - new_data_source
  - new_use_or_recipient
  - model_version_change
  - complaints_or_disparate_impact
~~~

**Không được dùng placeholder như “pending” làm bằng chứng hoàn tất.** Hồ sơ thực cần gắn rõ từng kiểm soát với kết quả đo/kiểm thử, trách nhiệm, rủi ro còn lại, quyết định phát hành và những nghĩa vụ tham vấn/đánh giá chính thức nếu pháp luật yêu cầu.

## 35. Tình huống xuyên suốt: mô hình hỗ trợ học tập trở thành công cụ loại trừ

### 35.1. Bối cảnh

Nền tảng giả định **LearnPath** cung cấp khóa học trực tuyến. Nhóm sản phẩm muốn giúp học viên khó theo kịp, nên xây mô hình **SupportScore** dự đoán ai có thể cần hỗ trợ thêm.

Dữ liệu ban đầu:

- Tiến độ và bài đã hoàn thành.
- Số phiên truy cập tuần gần nhất.
- Thời gian học trong ngày.
- Loại thiết bị và chất lượng kết nối.
- Số lần liên hệ bộ phận hỗ trợ.
- Mốc hoàn thành bài kiểm tra.
- Một số nhãn từ lịch sử nhân viên đánh giá “chuyên cần”.

Dự kiến **đầu ra** là điểm 0–100 và nhãn LOW/MEDIUM/HIGH. Nhóm hỗ trợ xem bảng để mời học viên trao đổi.

Một năm sau, bộ phận xét học bổng muốn dùng lại SupportScore để **loại người được dự báo có nguy cơ nghỉ học cao**. Tập dữ liệu còn được gửi cho nhà cung cấp AI để phân tích chung.

### 35.2. Những rủi ro phải phát hiện

| Dữ liệu/quyết định | Rủi ro | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Loại thiết bị/kết nối | Proxy cho điều kiện tiếp cận | Có liên quan thực sự tới việc cần hỗ trợ hay chỉ đo chất lượng mạng? |
| Giờ học | Suy đoán lịch làm việc/gia đình | Tại sao cần giờ chính xác thay tiến độ? |
| Số ticket hỗ trợ | Người chủ động xin hỗ trợ bị phạt | Có đang đảo ngược mục đích hỗ trợ? |
| Nhãn “chuyên cần” | Định kiến từ đánh giá chủ quan | Ai gắn nhãn, có nhất quán và được xem lại? |
| Điểm HIGH | Kỳ thị và lỗi dự báo | Người nhận có coi đây là sự thật không? |
| Quyết định học bổng | Tác động bất lợi đáng kể | Có căn cứ, cần thiết, công bằng và quyền xem xét không? |
| Gửi vendor AI | Sử dụng thứ cấp/bên nhận | Có được phép dùng dữ liệu và đầu ra cho mục đích đó? |
| Lưu điểm dài hạn | Hồ sơ lỗi thời ảnh hưởng tương lai | Khi nào hết hiệu lực và xóa/sửa? |

### 35.3. Phương án thiết kế lại

1. **Giữ mục đích hỗ trợ phi trừng phạt:** SupportScore không được tự dùng để loại học bổng.
2. **Giảm dữ liệu đầu vào:** thử mô hình không dùng loại thiết bị, giờ truy cập hoặc nội dung ticket.
3. **Xử lý missingness:** học offline hoặc mất mạng không bị tự diễn giải thành lười học.
4. **Đánh giá nhãn:** kiểm tra “chuyên cần” có dựa trên sự kiện xác minh được hay ý kiến chủ quan.
5. **Đánh giá nhóm:** kiểm tra lỗi theo điều kiện kết nối và những nhóm phù hợp có thể đánh giá hợp lệ.
6. **Giám sát con người có ý nghĩa:** chỉ đưa gợi ý hỗ trợ có thể kiểm tra, không tự ra quyết định bất lợi.
7. **Minh bạch:** nói rõ mục đích, dữ liệu, khả năng sai và người xem nhãn.
8. **Quyền:** có kênh để học viên cung cấp bối cảnh, sửa dữ liệu sai và thực hiện quyền theo luật.
9. **Giới hạn bên nhận:** API và dashboard chỉ cấp điểm cho nhóm hỗ trợ được duyệt, không cho hệ thống học bổng truy cập mặc định.
10. **Retention:** điểm có hiệu lực theo giai đoạn và không giữ vĩnh viễn.
11. **Vendor review:** chỉ chia sẻ dữ liệu thật sự cần trong điều kiện được phép; kiểm tra hợp đồng, mục đích thứ cấp và nơi lưu.
12. **PIA/DPIA:** đánh giá riêng nếu đề xuất mở rộng sang quyết định ảnh hưởng lớn; không chỉ sửa dòng thông báo.

### 35.4. Sơ đồ kiến trúc sau điều chỉnh

~~~mermaid
flowchart TD
    A[Tiến độ học cần thiết] --> B[Feature review và purpose gate]
    B --> C[Model hỗ trợ đã kiểm thử]
    C --> D[Đề xuất hỗ trợ tự nguyện]
    D --> E[Nhân viên được ủy quyền xem xét]
    E --> F[Người học nhận hỗ trợ hoặc lựa chọn phù hợp]
    C -.->|Không cấp quyền mặc định| G[Hệ thống xét học bổng]
    C --> H[Kiểm tra fairness, log tối thiểu, retention]
    H --> I[Giám sát sai lệch và phản hồi]
    I --> B
~~~

### 35.5. Nếu mô hình không đạt tiêu chí

Nhóm có thể **không phát hành mô hình** và dùng một phương án ít rủi ro: cho học viên tự yêu cầu hỗ trợ, nhắc chung có lựa chọn hoặc phân công giảng viên phản hồi dựa trên thông tin học tập cần thiết. Không phải mọi vấn đề sản phẩm đều cần profiling.

## 36. Tình huống phụ: giám sát thi trực tuyến và người có nhu cầu tiếp cận

Một dịch vụ coi việc người làm bài nhìn ra ngoài màn hình, có tiếng động hoặc đổi tư thế là “dấu hiệu gian lận”. Các tín hiệu có thể bị ảnh hưởng bởi **khuyết tật, môi trường gia đình, thiết bị, ngôn ngữ hoặc khả năng kết nối**.

Nếu hệ thống tự hủy bài hoặc từ chối chứng chỉ chỉ dựa trên điểm nghi ngờ, có nguy cơ **suy diễn sai, thiếu công bằng và tác động đáng kể**.

### Cách đánh giá

- Có thực sự cần thu video, âm thanh liên tục hoặc dữ liệu sinh trắc cho mục tiêu cụ thể?
- Có cách kiểm tra năng lực ít xâm nhập hơn không?
- Sai số theo thiết bị, môi trường và nhu cầu tiếp cận khác nhau thế nào?
- Có dữ liệu nhạy cảm nào phát sinh từ video/giọng nói không?
- Quyết định cuối có người xem xét thực chất không?
- Người học có biết bị ghi nhận những gì và có cơ chế phản hồi không?
- Dữ liệu giám sát, clip, nhãn và báo cáo được giữ/được chia sẻ tới đâu?

Không nên chỉ tập trung tăng accuracy của mô hình gian lận nếu bản thân cách thu và ra quyết định **không cần thiết hoặc gây hại quá mức**.

## 37. Tình huống phụ: phân khúc học viên theo mã vùng

Một nền tảng cung cấp học bổng ưu tiên cho người học ở một số khu vực dựa trên mã bưu chính. Mục tiêu có thể là hỗ trợ nơi thiếu cơ hội, nhưng mã vùng cũng có thể là **proxy** cho đặc điểm xã hội hoặc nhóm được bảo vệ trong một bối cảnh.

Cần phân biệt:

1. **Mục tiêu chính sách** là gì và có được phép/tương xứng không?
2. Mã vùng có đo đúng điều kiện cần hỗ trợ không, hay chỉ là proxy yếu?
3. Có cá nhân đáng được hỗ trợ nhưng sống trong khu vực không được ưu tiên?
4. Kết quả có gây tác động bất lợi không tương xứng, và cho ai?
5. Có cách trực tiếp hoặc ít rủi ro hơn để xác định nhu cầu hỗ trợ?
6. Dữ liệu được giữ, công khai hoặc chia sẻ ở mức nào?

Một chênh lệch kết quả giữa các vùng **không tự động chứng minh phân biệt đối xử bất hợp pháp**. Nhưng nếu không có phân tích nhu cầu, độ chính xác và tác động, chính sách có thể gây loại trừ khó nhận thấy.

## 38. Checklist PIA/DPIA và kiểm thử rủi ro suy diễn

### A. Phạm vi và căn cứ

- [ ] Mỗi hoạt động suy diễn có mục đích cụ thể, owner và kết quả cần đạt.
- [ ] Đã xác định cơ sở/điều kiện xử lý theo luật áp dụng.
- [ ] Đã đánh giá có dữ liệu đặc biệt/nhạy cảm, trẻ em hay người dễ bị tổn thương.
- [ ] Đã phân biệt dữ liệu quan sát, suy diễn, nhãn và quyết định.
- [ ] Đã xem phương án **không suy diễn** hoặc dùng dữ liệu ít hơn.
- [ ] Đã kiểm tra ranh giới giữa mục đích hỗ trợ và mục đích gây bất lợi.
- [ ] Đã xem quy tắc riêng cho quyết định tự động và luật chuyên ngành khi liên quan.

### B. Dữ liệu, model và công bằng

- [ ] Data flow bao gồm liên kết, feature store, model, output, bên nhận và bản sao.
- [ ] Feature nào cũng có lý do cần thiết; proxy được đánh giá.
- [ ] Dữ liệu thiếu/offline không bị tự suy thành đặc điểm tiêu cực.
- [ ] Nhãn huấn luyện có nguồn, tiêu chí và kiểm tra thiên lệch.
- [ ] Đã đo độ chính xác, calibration, FPR/FNR và độ không chắc chắn phù hợp.
- [ ] Đã xem chênh lệch nhóm/giao thoa khi có cơ sở và điều kiện xử lý dữ liệu audit.
- [ ] Không tạo thêm tập dữ liệu nhạy cảm không cần chỉ để kiểm toán fairness.
- [ ] Đã kiểm tra rủi ro suy diễn thuộc tính và tái nhận dạng.
- [ ] Có giải pháp cho model không chắc, người dùng ngoài phân phối hoặc nhóm thiếu dữ liệu.
- [ ] Không dùng một fairness metric để che dấu các tác động khác.

### C. Quyết định và quyền

- [ ] Mỗi điểm/nhãn có mục đích dùng được phép và người nhận phù hợp.
- [ ] Không tự động dùng điểm hỗ trợ để loại trừ cơ hội.
- [ ] Giám sát con người có thẩm quyền và khả năng xem xét thực chất.
- [ ] Có thông tin minh bạch về dữ liệu, suy diễn, tác động và quyền.
- [ ] Có quy trình xử lý dữ liệu sai, tranh chấp nhãn và khiếu nại.
- [ ] Có cơ chế hạn chế/rút/phản đối/xóa theo nghĩa vụ cụ thể khi áp dụng.
- [ ] Nhãn có phiên bản, hiệu lực và retention.
- [ ] Bên thứ ba không mặc nhiên được dùng lại nhãn cho mục đích riêng.

### D. Vận hành và giải trình

- [ ] Có sổ rủi ro theo kịch bản tổn hại đối với con người.
- [ ] Các biện pháp giảm rủi ro có owner, hạn hoàn thành và test.
- [ ] Có điểm dừng phát hành khi rủi ro còn lại không thể chấp nhận/pháp luật yêu cầu.
- [ ] Đã kiểm thử quyền truy cập và hạn chế dữ liệu suy diễn.
- [ ] Có giám sát drift, khiếu nại và tác động sau quyết định.
- [ ] Có trigger review khi thay data source, model, mục đích, ngưỡng hoặc bên nhận.
- [ ] Đã sàng lọc nhu cầu DPIA/đánh giá tác động chính thức khi có yêu cầu.
- [ ] Có cơ chế giám sát việc xóa, thu hồi nhãn và cập nhật quyết định sai.

## 39. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Không hỏi thông tin sức khỏe thì không thể suy ra sức khỏe.” | Hành vi, nội dung và dữ liệu liên kết có thể tạo suy diễn nhạy cảm. |
| “Không lưu giới tính/tuổi nghĩa là model không thiên lệch.” | Proxy và dữ liệu huấn luyện vẫn có thể tạo kết quả bất lợi. |
| “Suy diễn là do máy tạo nên không phải dữ liệu cá nhân.” | Nhãn/điểm về người xác định hoặc định danh được có thể là dữ liệu cá nhân. |
| “Model accuracy 99% là đủ an toàn.” | Accuracy chung không phản ánh sai số nhóm, mục đích hoặc tổn hại. |
| “Nếu kết quả chênh lệch nhóm thì chắc chắn là bất hợp pháp.” | Cần xác định nguyên nhân, bối cảnh, luật áp dụng và tính tương xứng. |
| “Không có dữ liệu thuộc nhóm được bảo vệ thì khỏi kiểm tra fairness.” | Cần đánh giá rủi ro và phương pháp kiểm chứng hợp pháp, không suy diễn vô cớ. |
| “Cứ thu đủ mọi thuộc tính nhạy cảm để audit fairness.” | Audit cũng phải có căn cứ, giới hạn dữ liệu, quyền và retention. |
| “Hash ID khiến không ai có thể liên kết dữ liệu.” | Hash và pseudonym có thể vẫn cho phép đối chiếu và nhận dạng. |
| “Dữ liệu tổng hợp luôn không lộ người nào.” | Nhóm nhỏ và truy vấn giao thoa có thể làm lộ thông tin. |
| “Dự báo là sự thật về người học.” | Dự báo có sai số, thiếu dữ liệu và độ không chắc chắn. |
| “Có người bấm duyệt nghĩa là không phải quyết định tự động.” | Cần xem can thiệp của con người có thực chất và điều kiện luật. |
| “Một điểm dùng để hỗ trợ thì cũng dùng được để loại học bổng.” | Mục đích, hệ quả và điều kiện xử lý phải đánh giá riêng. |
| “Dữ liệu quan sát chỉ là telemetry kỹ thuật.” | Telemetry có thể tiết lộ hành vi và làm nguồn profiling. |
| “Chỉ cần thông báo về AI là có quyền suy diễn mọi thứ.” | Minh bạch không thay thế căn cứ, điều kiện, tính cần thiết và fairness. |
| “Chỉ xóa input là xóa được điểm suy diễn ở mọi nơi.” | Feature, output, bản sao và vendor có vòng đời riêng. |
| “Một lần DPIA rồi thì mọi phiên bản model đều ổn.” | Thay đổi data, ngưỡng, mục đích hoặc người nhận có thể làm thay rủi ro. |
| “Fairness metric đẹp nghĩa là không có tổn hại.” | Cần xem quyết định thực tế, quyền, sự bất lợi và phản hồi người dùng. |
| “Model được vendor chứng nhận thì controller khỏi đánh giá.” | Bên triển khai vẫn phải đánh giá mục đích và tác động trong bối cảnh riêng. |

## 40. Câu hỏi tự kiểm tra

**Câu 1.** Một nền tảng không hỏi tình trạng tài chính nhưng dùng loại điện thoại để xếp hạng học bổng. Có thể phát sinh rủi ro nào?

**Gợi ý:** Loại thiết bị có thể là proxy cho điều kiện kinh tế trong bối cảnh nhất định; cần xem mục đích, độ chính xác, sai lệch, tác động và phương án thay thế.

**Câu 2.** Điểm AI “khả năng bỏ học 0,8” có phải sự thật rằng học viên chắc chắn bỏ học không?

**Gợi ý:** Không. Đây là dự báo phụ thuộc mô hình và dữ liệu; cần kiểm tra calibration, sai số, bối cảnh và cách diễn giải.

**Câu 3.** Vì sao loại bỏ cột thuộc tính nhạy cảm chưa đủ để ngăn phân biệt đối xử?

**Gợi ý:** Các feature còn lại có thể là proxy, nhãn huấn luyện có thiên lệch và cách dùng đầu ra có thể gây bất lợi.

**Câu 4.** Nếu mô hình có accuracy tổng thể 96%, có cần xem FPR/FNR theo nhóm phù hợp không?

**Gợi ý:** Có thể cần. Accuracy tổng thể che giấu khác biệt về lỗi và hậu quả đối với nhóm hoặc cá nhân.

**Câu 5.** Một nhóm chỉ có ba học viên, dashboard fairness công khai tỷ lệ cả ba bị gắn nhãn sức khỏe. Rủi ro gì?

**Gợi ý:** Công bố nhóm nhỏ có thể làm suy ra thông tin cá nhân; cần giới hạn công bố, quyền và xử lý kết quả phù hợp.

**Câu 6.** Khi AI gắn nhãn “nguy cơ cao” dựa trên dữ liệu học thiếu do mất mạng, vì sao cần xem missingness?

**Gợi ý:** Thiếu dữ liệu không tự chứng minh người học không học; lỗi đo lường có thể tạo tác động không công bằng.

**Câu 7.** Một mô hình ban đầu dùng để mời nhận hỗ trợ, nay dùng để từ chối học bổng. Có được dựa vào PIA cũ mà không xét gì thêm không?

**Gợi ý:** Không. Mục đích và mức tác động thay đổi; cần đánh giá lại căn cứ, fairness, quyền, quyết định và rủi ro.

**Câu 8.** Data minimization giúp giảm rủi ro suy diễn thế nào?

**Gợi ý:** Không thu các trường không cần, giảm độ chi tiết/tần suất, hạn chế liên kết, bên nhận và vòng đời, tránh tạo nhãn rủi ro không cần.

**Câu 9.** Privacy risk và discrimination risk giống nhau hoàn toàn không?

**Gợi ý:** Không. Xâm phạm riêng tư có thể xảy ra mà chưa có quyết định phân biệt; phân biệt có thể phát sinh từ mô hình/luật quyết định dù không bị hack. Hai loại cần đánh giá liên thông.

**Câu 10.** Có thể mặc nhiên suy đoán đặc điểm nhạy cảm của mọi học viên chỉ để kiểm toán fairness không?

**Gợi ý:** Không. Thu và suy diễn dữ liệu kiểm toán cần căn cứ/điều kiện, tính cần thiết, giới hạn truy cập và phương pháp phù hợp.

**Câu 11.** Một nhãn sai đã được sửa trong model mới nhưng bản cũ còn ở CRM. Điều gì cần làm?

**Gợi ý:** Kiểm tra nơi nhãn được lưu/chia sẻ, quyền, lịch lưu, khả năng sửa hoặc dừng dùng, tác động quyết định cũ và bản sao bên nhận.

**Câu 12.** Vì sao “human in the loop” không mặc nhiên loại bỏ rủi ro?

**Gợi ý:** Nếu người duyệt không có dữ liệu/khả năng bác bỏ model, họ có thể chỉ hợp thức hóa kết quả tự động. Cần giám sát thực chất.

## 41. Bài tập tình huống tổng hợp: đánh giá rủi ro hệ thống phân loại học viên

**Bối cảnh:** Nền tảng **BrightLearning** có 30.000 tài khoản học trực tuyến. Nhóm sản phẩm đề xuất hệ thống **LearnerPotential** dự đoán khả năng hoàn thành chương trình và gửi nhãn tới giảng viên. Dữ liệu đầu vào:

- Tiến độ, điểm bài tập và lịch học.
- Loại thiết bị, chất lượng kết nối.
- Vị trí địa lý ở mức khu vực.
- Giờ truy cập và số lần vắng mặt trên mạng.
- Ticket hỗ trợ và nội dung câu hỏi cá nhân.
- Bài tập có thông tin người học khác.
- Lịch sử chiến dịch marketing.
- Dữ liệu từ một nhà cung cấp AI bên ngoài.

Dự án dùng score để **mời hỗ trợ học tập**, nhưng bộ phận học bổng và đối tác tuyển dụng muốn truy cập cùng nhãn. Đội nghiên cứu dự định giữ tất cả features và điểm dự đoán vô thời hạn để “cải tiến mô hình”. Một số người học dùng kết nối chậm, công nghệ hỗ trợ hoặc thường học offline.

### Nhiệm vụ

1. **Vẽ sơ đồ dữ liệu:** nguồn, joins, features, output, quyết định, vendor, log, backup và nơi điểm được chia sẻ.
2. **Phân biệt mục đích:** hỗ trợ, học bổng, tuyển dụng, marketing, AI training; xem có thể dùng chung dữ liệu/căn cứ không.
3. **Feature review:** chỉ rõ feature nào thật sự cần, feature nào là proxy và các phương án ít dữ liệu hơn.
4. **Inference scenarios:** mô tả ít nhất bốn suy diễn nhạy cảm hoặc ngoài kỳ vọng có thể xảy ra.
5. **Discrimination scenarios:** mô tả ít nhất bốn cách dữ liệu/nhãn có thể gây bất lợi trực tiếp, gián tiếp hoặc qua vòng phản hồi.
6. **Chất lượng dữ liệu:** xem missingness, người học offline, nhãn chủ quan và định nghĩa hoàn thành chương trình.
7. **Fairness audit:** chọn các phép đo phù hợp với hậu quả, nhóm được phép đánh giá, quy mô mẫu và độ không chắc chắn.
8. **Hạn chế thu dữ liệu audit:** thiết kế quy trình đánh giá nhóm mà không tạo kho thuộc tính nhạy cảm không cần thiết.
9. **Điều kiện pháp lý:** liệt kê những câu hỏi về căn cứ xử lý, dữ liệu nhạy cảm, quyết định tự động, luật chống phân biệt đối xử và DPIA.
10. **Quyết định:** định nghĩa các mục đích được phép/cấm dùng LearnerPotential, ai có quyền và cách kiểm soát ở API/dashboard.
11. **Human oversight:** quy định ai xem xét, có quyền bác bỏ và có thể tiếp nhận phản hồi thế nào.
12. **Minh bạch và quyền:** soạn thông báo có ý nghĩa về score; mô tả cách người học truy cập, tranh chấp, sửa hoặc xóa trong điều kiện luật.
13. **Retention:** xác định thời hạn/tiêu chí cho raw events, features, nhãn, model versions, prediction logs và vendor.
14. **Risk register:** lập ít nhất tám dòng theo mẫu nguồn → suy diễn → quyết định → tổn hại → biện pháp → rủi ro còn lại.
15. **Validation:** đề xuất tối thiểu mười hai test gồm proxy, missingness, nhóm nhỏ, model drift, thay mục đích, vendor và quyền.
16. **Go/no-go:** nêu điều kiện nào bắt buộc sửa thiết kế hoặc dừng triển khai nếu chưa thể giảm rủi ro thích hợp.

### Tiêu chí đạt

Bài làm không chỉ đưa ra một chỉ số fairness. Nó phải cho thấy **mỗi kịch bản suy diễn có nguồn dữ liệu và hành động cụ thể**, những bất lợi đối với con người được đánh giá, dữ liệu/nhãn được giới hạn theo mục đích và thời hạn, người có dữ liệu có khả năng biết/phản hồi, và kết quả kiểm thử dẫn tới quyết định phát hành có trách nhiệm. Phương án tốt có thể chọn **không dùng model** cho mục đích chưa chứng minh tính cần thiết hoặc tác động chấp nhận được.

## 42. Ghi nhớ

**Rủi ro suy diễn** là nguy cơ tổ chức hoặc người khác tạo ra thông tin mới về cá nhân từ dữ liệu trực tiếp, hành vi, nguồn liên kết, thuật toán hoặc kết quả AI — đặc biệt khi suy diễn đó vượt ngoài mục đích, sự hiểu biết hoặc kỳ vọng hợp lý của người có dữ liệu. **Rủi ro phân biệt đối xử** phát sinh khi những đặc trưng, nhãn hoặc quyết định tạo bất lợi không tương xứng hoặc vi phạm những chuẩn mực/quy định áp dụng đối với một cá nhân hay nhóm người.

Đánh giá tốt phải đi hết chuỗi **dữ liệu → liên kết → suy diễn → bên sử dụng → quyết định → tổn hại**. Những biện pháp quan trọng gồm **không thu hoặc không suy diễn dữ liệu không cần, đánh giá proxy và sai lệch, kiểm thử fairness phù hợp, giới hạn mục đích/đầu ra/bên nhận, giám sát con người thực chất, minh bạch, thực hiện quyền, retention/xóa và PIA/DPIA**. Không có một chỉ số fairness hay một tài liệu tuân thủ nào thay thế được việc kiểm chứng tác động đối với con người.
