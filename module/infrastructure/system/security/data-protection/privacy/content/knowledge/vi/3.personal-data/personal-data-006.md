# Dữ liệu suy diễn và hồ sơ hành vi

Trong chương **Dữ liệu cá nhân** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, chúng ta đã quen với những dữ liệu được người dùng cung cấp trực tiếp, như tên hoặc email. Tuy nhiên, hệ thống số còn ghi nhận sự kiện tương tác, tính toán đặc trưng và đưa ra dự đoán về từng người. Những kết quả này tạo thành **dữ liệu suy diễn (inferred data)** và **hồ sơ hành vi (behavioral profile)** — những loại thông tin có thể tác động mạnh đến quyền riêng tư ngay cả khi người dùng chưa bao giờ tự khai báo chúng.

Bài học đặt hai khái niệm này trong **toàn bộ vòng đời dữ liệu cá nhân**: xác định mục đích xử lý, giảm thu thập, thông báo minh bạch, bảo vệ và quản lý chia sẻ, lưu giữ và xóa dữ liệu, thực hiện quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư. Tư tưởng xuyên suốt là **Privacy by Design**: xem xét những dữ liệu hệ thống *tạo ra về một người* ngay từ khi thiết kế, không chỉ những trường người đó nhập vào biểu mẫu.

> **Thông điệp chính:** Một dự đoán về cá nhân có thể không chính xác, nhưng vẫn có thể là dữ liệu cá nhân và gây ảnh hưởng thật nếu được gắn với một người có thể nhận diện hoặc dùng để đưa ra quyết định về người đó.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dữ liệu do cá nhân cung cấp, dữ liệu quan sát, dữ liệu tính toán, dữ liệu suy diễn và hồ sơ hành vi.
2. Giải thích khi nào điểm số, nhãn phân nhóm hoặc dự đoán trở thành dữ liệu cá nhân và vì sao dữ liệu suy diễn vẫn cần được quản trị.
3. Nhận diện rủi ro khi phân tích hành vi: sai lệch, suy luận thông tin nhạy cảm, tái sử dụng ngoài mục đích, theo dõi quá mức và quyết định thiếu minh bạch.
4. Thiết kế một luồng xử lý tuân theo nguyên tắc tối thiểu hóa, giới hạn mục đích, giải thích được, quản lý chia sẻ, lưu giữ và xóa.
5. Đề xuất biện pháp bảo vệ và câu hỏi đánh giá tác động quyền riêng tư cho tính năng sử dụng điểm số hoặc hồ sơ cá nhân.

## 2. Khái niệm: Từ sự kiện đến kết luận về một người

### 2.1. Phân biệt năm nhóm dữ liệu

| Nhóm | Bản chất | Ví dụ trong nền tảng học tập | Lưu ý |
| --- | --- | --- | --- |
| **Dữ liệu cung cấp trực tiếp** (provided data) | Người dùng chủ động gửi hoặc khai báo. | Email đăng ký, tên hiển thị, lựa chọn thông báo. | Mục đích thu thập vẫn cần rõ ràng. |
| **Dữ liệu quan sát** (observed data) | Hệ thống ghi nhận qua hoạt động hoặc tương tác. | Thời điểm đăng nhập, bài đã mở, thời lượng một phiên. | Người dùng có thể không nhận ra mức độ quan sát. |
| **Dữ liệu tính toán/phái sinh** (derived data) | Kết quả xử lý từ dữ liệu sẵn có theo quy tắc hoặc phép tính. | Số bài hoàn thành, tỷ lệ hoàn thành khóa học, số ngày hoạt động. | Không phải kết quả tính toán nào cũng là suy luận về tính cách hoặc tương lai. |
| **Dữ liệu suy diễn** (inferred data) | Nhận định, dự báo hoặc ước lượng thuộc tính về người dựa trên bằng chứng; thường có mức bất định. | “Có khả năng bỏ dở khóa học”, “ưa thích bài giảng dạng video”. | Là nhận định của hệ thống, không mặc nhiên là sự thật. |
| **Hồ sơ hành vi** (behavioral profile) | Tập hợp có cấu trúc các đặc trưng, mẫu hành vi và/hoặc dự đoán liên quan đến một cá nhân theo thời gian. | Hồ sơ gồm nhịp học, chủ đề quan tâm, thời điểm hoạt động, nhóm cần hỗ trợ. | Có thể kết hợp nhiều nguồn; hồ sơ vẫn là dữ liệu cá nhân nếu gắn với người có thể nhận diện. |

Trong thực tế, ranh giới giữa “phái sinh” và “suy diễn” không phải lúc nào cũng tuyệt đối. Chẳng hạn, **tỷ lệ hoàn thành = bài đã hoàn thành / tổng số bài** là phép tính xác định; nhưng dùng tỷ lệ đó để gán nhãn **“thiếu động lực”** là một bước suy diễn. Việc gán nhãn tạo thêm giả định về con người và có thể sai.

**Hồ sơ hành vi** có thể chỉ gồm dữ liệu quan sát và chỉ số tính toán, hoặc có cả dự đoán từ mô hình. Nó mô tả cách một hệ thống *tổ chức và khai thác thông tin về hành vi của người*; không đồng nghĩa với một “hồ sơ” do người dùng chủ động điền.

### 2.2. Một sơ đồ hình thành suy diễn

~~~mermaid
flowchart TD
    A["Sự kiện: mở bài, hoàn thành, đăng nhập"] --> B["Dữ liệu quan sát có gắn mã người học"]
    B --> C["Đặc trưng: số buổi học, tiến độ, khoảng nghỉ"]
    C --> D["Quy tắc hoặc mô hình dự đoán"]
    D --> E["Kết quả suy diễn: khả năng ngừng học"]
    E --> F["Hồ sơ hành vi cập nhật theo thời gian"]
    F --> G["Hành động: gợi ý hỗ trợ hoặc ưu tiên can thiệp"]
    G -. "Phản hồi và dữ liệu mới" .-> B
~~~

Sơ đồ cho thấy **suy diễn là một bước xử lý mới**, có mục đích, đầu vào, kết quả, người nhận và rủi ro riêng. Không thể mặc định rằng quyền sử dụng sự kiện đăng nhập cho an toàn tài khoản cũng bao gồm quyền dùng toàn bộ lịch sử đăng nhập để xếp hạng từng người theo mức độ “chăm chỉ”.

### 2.3. Dữ liệu suy diễn có phải dữ liệu cá nhân không?

Điểm quyết định không phải dữ liệu được khai báo hay tạo bởi thuật toán, mà là **nó có liên quan đến một cá nhân đã được nhận diện hoặc có thể nhận diện hay không**, theo khung pháp lý áp dụng.

- Nhãn “nguy cơ bỏ học: cao” gắn với tài khoản người học cụ thể có thể là **dữ liệu cá nhân**, dù nhãn chỉ là dự đoán.
- Mã người dùng nội bộ, mã thiết bị hoặc định danh bút danh (pseudonym) vẫn có thể liên kết lại với một người; **bút danh hóa không tự biến dữ liệu thành ẩn danh**.
- Một thống kê “30% người tham gia khóa A có nguy cơ bỏ dở” có thể là dữ liệu tổng hợp. Tuy vậy, nhóm quá nhỏ hoặc có khả năng truy ngược từng cá nhân vẫn có rủi ro tái nhận diện.
- Dự đoán về sức khỏe, hoàn cảnh cá nhân, niềm tin hoặc các thuộc tính nhạy cảm khác cần được xem xét cẩn trọng theo ngữ cảnh và quy định áp dụng, kể cả khi hệ thống chỉ suy ra gián tiếp qua hành vi.

**Một nhãn sai vẫn cần bảo vệ.** Nếu ai đó bị xếp sai vào nhóm “không đáng tin cậy” và nhãn đó ảnh hưởng đến cách đối xử, tác động đến người ấy vẫn có thật. Cần quản lý cả nguồn dữ liệu, độ tin cậy và quy trình sửa sai.

## 3. Hồ sơ hành vi được tạo ra bằng những kỹ thuật nào?

Một nền tảng có thể xây hồ sơ bằng quy tắc đơn giản hoặc mô hình học máy; bản thân tên kỹ thuật không quyết định việc xử lý có phù hợp với quyền riêng tư hay không.

| Kỹ thuật | Ví dụ đầu ra | Rủi ro cần lưu ý |
| --- | --- | --- |
| **Thống kê hoạt động** | Số phiên học mỗi tuần; khung giờ hoạt động phổ biến. | Dữ liệu có thể bị sử dụng để giám sát cá nhân quá mức. |
| **Phân nhóm theo quy tắc** | “Học đều”, “Mới quay lại”, “Đang tạm ngưng”. | Ngưỡng tùy ý có thể phân loại sai người có hoàn cảnh khác nhau. |
| **Phân cụm** (clustering) | Nhóm người có mẫu tương tác tương tự. | Nhóm có thể trở thành nhãn mang định kiến nếu diễn giải sai. |
| **Dự đoán xác suất** | Điểm khả năng người học cần hỗ trợ tuần tới. | Sai số, thay đổi theo thời gian, và quyết định dựa vào điểm số không chắc chắn. |
| **Hệ thống gợi ý** | Danh sách bài tiếp theo phù hợp với hành vi trước đó. | Tạo “vòng lặp lọc”: càng đề xuất một loại nội dung, dữ liệu càng củng cố sở thích do hệ thống suy đoán. |
| **Kết hợp nhiều nguồn** | Hồ sơ hợp nhất học tập, hỗ trợ khách hàng và tương tác tiếp thị. | Mở rộng phạm vi quan sát, tái nhận diện và sử dụng vượt mục đích ban đầu. |

Có ba khía cạnh phải ghi nhận cho mỗi kết quả suy diễn:

1. **Căn cứ tạo ra:** sự kiện/nguồn dữ liệu nào, khoảng thời gian nào, phép tính hoặc phiên bản mô hình nào.
2. **Độ chắc chắn và giới hạn:** điểm xác suất có ý nghĩa gì; dùng được cho nhóm người và tình huống nào; dữ liệu cũ hay thiếu ảnh hưởng ra sao.
3. **Mục đích sử dụng:** ai nhìn thấy, hành động nào được kích hoạt, kết quả có ảnh hưởng đáng kể đến cá nhân hay chỉ dùng để đề xuất có thể bỏ qua.

Ví dụ: mô hình cho ra **0,72** về khả năng bỏ dở khóa học. Con số đó chỉ nên được hiểu trong định nghĩa cụ thể của mô hình, thời điểm đo và cách kiểm định; **không phải khẳng định người đó có 72% “thiếu trách nhiệm”**, cũng không chứng minh nguyên nhân hành vi.

## 4. Rủi ro quyền riêng tư đặc trưng

### 4.1. Thu thập và theo dõi vượt mức cần thiết

Nền tảng có thể thu hàng trăm sự kiện như di chuột, cuộn trang, thời điểm dừng video hoặc hoạt động vào đêm khuya vì “có thể hữu ích sau này”. Thu thập càng sâu thì khả năng dựng chân dung chi tiết càng lớn, kéo theo chi phí bảo vệ, quản lý truy cập và xóa.

**Hướng xử lý:** bắt đầu từ quyết định sản phẩm cần hỗ trợ; chọn tín hiệu ít xâm lấn nhất có thể chứng minh cần thiết. Nếu chỉ cần biết người học đã hoàn thành bài, không mặc định cần lưu toàn bộ chuyển động chuột.

### 4.2. Suy luận thuộc tính nhạy cảm bằng chỉ báo thay thế

Thời gian trực tuyến, vùng địa lý, sở thích nội dung hoặc mô hình chi tiêu có thể tương quan với một số hoàn cảnh riêng tư. Việc loại bỏ trường “thông tin nhạy cảm” khỏi biểu mẫu **không bảo đảm** mô hình sẽ không suy ra đặc điểm tương tự từ dữ liệu khác.

**Hướng xử lý:** đánh giá đầu vào, đích dự đoán, đặc trưng đại diện (proxy), mục đích và hậu quả; tránh suy đoán những thuộc tính nhạy cảm không cần thiết; giới hạn chia sẻ và quyền sử dụng kết quả.

### 4.3. Nhãn không chính xác, lỗi thời và diễn giải quá mức

Một người ít truy cập khóa học có thể do mất mạng, lịch làm việc, vấn đề thiết bị hoặc đã học ở nơi khác. Hệ thống chỉ biết “ít sự kiện”, nhưng người vận hành có thể đọc nhãn “không quan tâm” như một sự thật.

**Hướng xử lý:** dùng tên nhãn trung tính và phù hợp với chứng cứ (“ít hoạt động trong 14 ngày” thay vì “lười”), kèm thời điểm, nguồn, giới hạn và khả năng điều chỉnh; kiểm định chất lượng thường xuyên.

### 4.4. Phân biệt đối xử và vòng lặp phản hồi

Nếu hồ sơ được dùng để tự động giảm cơ hội tiếp cận khóa học, tín dụng, tuyển dụng hoặc quyền lợi, sai lệch trong dữ liệu có thể gây bất lợi không công bằng. Dữ liệu lịch sử có thể phản ánh chênh lệch cơ hội; quyết định từ mô hình lại tiếp tục tạo dữ liệu củng cố chênh lệch đó.

**Hướng xử lý:** xem xét mức ảnh hưởng của quyết định; đánh giá hiệu suất và tác động trên các nhóm phù hợp khi được phép và an toàn; có cách xem xét lại quyết định, giám sát con người và phương án khắc phục.

### 4.5. Sử dụng thứ cấp và chia sẻ thiếu minh bạch

Hồ sơ được tạo để gợi ý học tập có thể bị tái sử dụng cho tiếp thị, chấm điểm nhân viên hoặc bán cho đối tác. Một luồng chia sẻ được bảo vệ bằng TLS vẫn có thể sai về **mục đích, cơ sở xử lý hoặc quyền của cá nhân**.

**Hướng xử lý:** quản trị dữ liệu theo mục đích được phê duyệt; đánh giá riêng các mục đích mới, người nhận, điều kiện chia sẻ, thông báo và quyền lựa chọn phù hợp. Không tự suy “thu thập hợp lệ” thành “mọi suy diễn và chia sẻ đều hợp lệ”.

### 4.6. Khả năng tái nhận diện và tồn tại của kết quả

Ngay cả khi xóa sự kiện ban đầu, hệ thống có thể vẫn lưu điểm dự đoán, nhãn phân nhóm, bộ nhớ đệm, chỉ mục tìm kiếm, bản xuất, báo cáo hoặc phản hồi gửi đối tác. Kết quả tổng hợp theo nhóm quá nhỏ cũng có thể làm lộ đặc điểm của một người.

**Hướng xử lý:** lập bản đồ dòng dữ liệu từ nguồn đến **đặc trưng → suy diễn → hồ sơ → nơi tiêu thụ → bản sao**. Kế hoạch lưu giữ và xóa phải bao phủ cả dữ liệu gốc lẫn các kết quả còn liên kết với cá nhân.

## 5. Quy tắc Privacy by Design cho dữ liệu suy diễn

Hãy diễn đạt yêu cầu thiết kế dưới dạng câu hỏi có thể kiểm chứng.

| Nguyên tắc | Câu hỏi kiểm tra | Biện pháp thiết kế |
| --- | --- | --- |
| **Mục đích xác định** | Dự đoán giúp giải quyết nhu cầu thực tế nào? | Ghi mục đích cụ thể cho từng loại suy diễn và hành động; xem xét lại trước mục đích mới. |
| **Tối thiểu hóa** | Có thể đạt cùng ích lợi với ít tín hiệu, ngắn thời gian hơn không? | Chọn tập đặc trưng nhỏ; loại sự kiện không cần; dùng tổng hợp phù hợp thay vì sự kiện chi tiết. |
| **Minh bạch** | Người liên quan có biết hệ thống đang phân nhóm/dự đoán và hệ quả chính không? | Thông báo rõ loại dữ liệu, mục đích, nhóm người nhận, cách sử dụng và quyền áp dụng; giải thích dễ hiểu. |
| **Cơ sở xử lý và lựa chọn phù hợp** | Cơ sở nào áp dụng cho thu thập, tạo suy diễn và sử dụng kết quả? | Đánh giá từng hoạt động; thực hiện quyền lựa chọn hoặc rút lại khi phù hợp. |
| **Chất lượng, chính xác** | Kết quả có đủ tin cậy trong ngữ cảnh sử dụng không? | Đo sai số, kiểm tra độ mới, tránh tên nhãn quy kết; thiết kế quy trình đính chính/khiếu nại. |
| **Giới hạn truy cập và chia sẻ** | Ai cần thấy điểm, nhãn hoặc dữ liệu đầu vào? | Phân quyền theo vai trò, kiểm tra phía máy chủ, giới hạn trường, bảo vệ bản xuất và hợp đồng với bên xử lý. |
| **Lưu giữ có hạn** | Kết quả còn hữu ích bao lâu? | Đặt lịch giữ riêng cho sự kiện, đặc trưng, điểm dự đoán và hồ sơ; tự hết hạn hoặc tái tính khi cần. |
| **Thực hiện quyền** | Người dùng yêu cầu xem, sửa hoặc xóa thì những hệ thống nào phải xử lý? | Dùng bản đồ nguồn gốc và nơi lưu; truyền yêu cầu; kiểm tra ngoại lệ, kết quả và phản hồi. |
| **Trách nhiệm giải trình** | Ai chịu trách nhiệm kết luận và tác động đến người dùng? | Chủ sở hữu mục đích, phiên bản mô hình, nhật ký quyết định phù hợp và đánh giá tác động định kỳ. |

**Không có một lựa chọn pháp lý áp dụng cho mọi trường hợp.** Cơ sở xử lý, phạm vi thông báo, quyền phản đối/không tham gia và giới hạn quyết định tự động phụ thuộc luật áp dụng và bối cảnh sử dụng. Sự đồng ý không phải lúc nào cũng là cơ sở duy nhất; ngược lại, có nút “đồng ý” không mặc nhiên hợp thức hóa một mục đích không cần thiết hoặc thiếu minh bạch.

## 6. Ví dụ xuyên suốt: “Gợi ý hỗ trợ người học có nguy cơ bỏ dở”

### 6.1. Xác định mục đích trước khi tạo hồ sơ

Một nhóm muốn gửi lời mời hỗ trợ khi người học giảm hoạt động. Đầu ra dự kiến là **một gợi ý hỗ trợ có thể bỏ qua**, không phải phán xét năng lực hay chặn quyền học.

**Mục đích:** phát hiện những trường hợp có thể cần trợ giúp để đưa ra hướng dẫn hoặc tài nguyên học tập phù hợp.

**Phạm vi dữ liệu cân nhắc:** số bài hoàn thành, ngày hoạt động gần nhất, người học có yêu cầu trợ giúp hay không. Nhóm phải chứng minh từng tín hiệu cần thiết; có thể không cần vị trí chính xác, danh bạ, lịch sử truy cập ngoài nền tảng hoặc theo dõi từng thao tác chuột.

**Điều không nên suy luận:** “ít hoạt động” không chứng minh một người “lười”, “kém năng lực” hay gặp một vấn đề sức khỏe cụ thể.

### 6.2. So sánh hai cách triển khai

| Quyết định | Cách triển khai nhiều rủi ro | Cách triển khai chú trọng quyền riêng tư |
| --- | --- | --- |
| Thu thập | Giữ toàn bộ sự kiện vi mô vô thời hạn. | Chọn tín hiệu tối thiểu và lịch giữ phù hợp mục đích. |
| Kết quả | Nhãn “học viên kém” được hiển thị rộng rãi. | Tín hiệu trung tính “có thể cần hỗ trợ”, kèm ngày tạo và giới hạn. |
| Hành động | Tự động khóa cơ hội học nâng cao. | Đề xuất tài nguyên hoặc hỏi người học có muốn nhận trợ giúp không. |
| Quyền truy cập | Mọi nhân viên đều xem điểm chi tiết. | Chỉ nhóm có nhiệm vụ được xem trường dữ liệu tối thiểu. |
| Minh bạch | Không thông báo về việc lập hồ sơ. | Giải thích việc sử dụng tín hiệu và ảnh hưởng ở mức người học dễ hiểu. |
| Chia sẻ | Xuất điểm dự đoán cho bên tiếp thị. | Chia sẻ chỉ khi mục đích, cơ sở và người nhận đã được đánh giá, quản lý. |
| Lưu giữ | Điểm cũ còn mãi trong hệ thống phân tích. | Hết hạn điểm dự đoán, tính lại theo điều kiện hoặc xóa khi đủ điều kiện. |
| Sửa sai | Người học không thể phản hồi kết luận. | Có kênh giải thích, bổ sung bối cảnh và xem xét kết quả khi phù hợp. |

### 6.3. Thiết kế luồng dữ liệu có điểm kiểm soát

~~~mermaid
flowchart TD
    P["Mục đích hỗ trợ học tập được xác định"] --> Q["Chọn dữ liệu cần thiết và đánh giá rủi ro"]
    Q --> A["Thu thập sự kiện phù hợp"]
    A --> B["Tính đặc trưng tối thiểu"]
    B --> C["Tạo tín hiệu cần hỗ trợ"]
    C --> D["Chỉ người được phép sử dụng"]
    D --> E["Gợi ý hỗ trợ có thể bỏ qua"]
    E --> F["Theo dõi hiệu quả, sai lệch và phản hồi"]
    F --> G["Rà soát mục đích / hết hạn / xóa"]
    G --> H["Xóa hoặc ngừng xử lý kết quả theo quy tắc"]
    A -. "Nguồn gốc" .-> I["Danh mục luồng dữ liệu"]
    B -. "Nguồn gốc" .-> I
    C -. "Nguồn gốc" .-> I
    D -. "Mục đích và nơi nhận" .-> I
    I -. "Hỗ trợ yêu cầu dữ liệu cá nhân" .-> H
~~~

Luồng này kết hợp **bảo mật thông tin** với **quyền riêng tư**: dữ liệu được bảo vệ trong lưu trữ và truyền nhận, tính toàn vẹn được kiểm tra khi tính đặc trưng, hệ thống có cách phục hồi nếu xảy ra sự cố; đồng thời người dùng được thông báo phù hợp, mục đích được giới hạn, quyền tiếp cận hồ sơ được quản lý và thời hạn lưu giữ được áp dụng.

### 6.4. Mẫu đặc tả dữ liệu để thảo luận thiết kế

Mẫu YAML sau **chỉ minh họa cách ghi nhận quyết định thiết kế**, không tự xác nhận rằng hoạt động xử lý hợp pháp hoặc các giá trị là mức thời hạn phù hợp:

~~~yaml
data_product: learning_support_signal
data_subject: learner
purpose: de_xuat_ho_tro_hoc_tap
source_categories:
  - completion_events
  - recent_activity_summary
derived_features:
  - completed_lessons_in_recent_window
  - active_days_in_recent_window
inference:
  name: potential_support_need
  interpretation: "Tin hieu can xem xet ho tro, khong phai ket luan ve con nguoi"
  confidence_required: true
  generated_at_required: true
  model_or_rule_version_required: true
allowed_uses:
  - offer_optional_learning_support
prohibited_uses_without_new_review:
  - automatic_exclusion_from_learning
  - unrelated_marketing_or_external_scoring
access:
  - assigned_learning_support_staff
sharing:
  requires_purpose_and_recipient_review: true
retention:
  raw_events: approved_schedule_for_source_events
  derived_features: approved_schedule_for_features
  inference_and_profile: approved_schedule_for_output
rights_handling:
  map_source_and_all_downstream_copies: true
  verify_request_and_applicable_scope: true
  propagate_eligible_correction_or_deletion: true
impact_assessment:
  owner: designated_product_and_privacy_owners
  review_before_material_purpose_change: true
~~~

Một bản đặc tả dùng trong sản xuất phải bổ sung quyết định cụ thể về **chủ sở hữu, cơ sở xử lý, thời hạn lưu, nơi xử lý, người nhận, kịch bản quyền của chủ thể dữ liệu, biện pháp an toàn và kết quả đánh giá rủi ro**. Các giá trị đó cần được phê duyệt theo ngữ cảnh; không được lấy mặc định từ ví dụ minh họa.

### 6.5. Phân biệt “đặc trưng” và “phán đoán”

Giả sử dữ liệu ghi nhận:

~~~text
Người học: U-1042
Số ngày hoạt động trong 14 ngày: 2
Số bài hoàn thành trong 14 ngày: 1
Lần tương tác cuối: 5 ngày trước

Đặc trưng tính toán:
  active_days_14d = 2
  completed_lessons_14d = 1

Suy diễn từ quy tắc/mô hình:
  support_signal = "nen_hoi_nhu_cau_ho_tro"
  evaluated_at = <thời điểm đánh giá>
  confidence = <mức tin cậy được định nghĩa và kiểm định>

Hành động:
  Hiển thị gợi ý: "Bạn có muốn nhận hỗ trợ để tiếp tục khóa học không?"
~~~

Dữ liệu đầu vào mô tả sự kiện; nhãn đầu ra là một **đề xuất vận hành**. Không nên biến nó thành chẩn đoán về động lực, trí tuệ hay khả năng của người học. Mã U-1042 vẫn liên kết với một cá nhân trong hệ thống, nên bộ dữ liệu này cần được quản lý như dữ liệu có thể nhận diện.

## 7. Minh bạch và quyền của chủ thể dữ liệu

Để một thông báo về lập hồ sơ thực sự hữu ích, người dùng cần hiểu được **hoạt động chính và hậu quả**, không cần phải hiểu mọi phép toán bên trong mô hình.

Một đoạn thông báo dễ hiểu có thể viết:

> “Chúng tôi sử dụng tiến độ hoàn thành và mức độ hoạt động gần đây để gợi ý tài liệu hoặc đề nghị hỗ trợ học tập khi bạn có thể cần. Gợi ý này chỉ nhằm hỗ trợ bạn, không tự động quyết định việc được tiếp tục tham gia khóa học. Bạn có thể xem thông tin về việc xử lý dữ liệu và liên hệ qua kênh hỗ trợ để hỏi về kết quả liên quan đến mình.”

Đây là **mẫu diễn đạt**, chỉ dùng sau khi đối chiếu với cơ chế thực tế và các yêu cầu thông báo theo luật áp dụng. Nếu hệ thống có quyết định tự động ảnh hưởng đáng kể, chia sẻ bên thứ ba hoặc sử dụng mục đích khác, thông báo và cơ chế quyền cần phản ánh đúng các hoạt động đó.

Các quyền có thể phát sinh tùy pháp luật và hoàn cảnh, chẳng hạn:

- **Được biết và tiếp cận:** tìm hiểu loại thông tin đang được dùng, mục đích xử lý, kết quả suy diễn hoặc hồ sơ liên quan trong phạm vi quyền áp dụng.
- **Đính chính:** sửa dữ liệu nguồn sai và xem xét tác động của việc sửa đến đặc trưng, nhãn, điểm hoặc quyết định đã tạo.
- **Xóa/hạn chế xử lý:** xem xét dữ liệu nguồn, kết quả suy diễn, hồ sơ, bản sao và hệ thống liên quan theo điều kiện và ngoại lệ hợp lệ.
- **Phản đối, rút lại lựa chọn hoặc không tham gia:** áp dụng khi có cơ chế và căn cứ pháp lý tương ứng; thay đổi cần được triển khai xuống các hệ thống sử dụng kết quả.
- **Yêu cầu giải thích hoặc xem xét lại:** đặc biệt đáng quan tâm khi kết quả lập hồ sơ tham gia vào quyết định tự động có tác động đáng kể; mức quyền cụ thể tùy khung áp dụng.

Cần tránh hai cực đoan: **không thể mặc định mọi yêu cầu đều được chấp thuận vô điều kiện**, nhưng cũng không thể lấy lý do “điểm do thuật toán tạo” để phớt lờ quyền của người liên quan. Tổ chức cần có quy trình tiếp nhận, xác minh cân xứng, phân loại yêu cầu, xử lý ngoại lệ, thông báo kết quả và ghi nhận việc thực thi.

### Khi sửa dữ liệu nguồn, phải làm gì với suy diễn?

Ví dụ người học chứng minh rằng các buổi đã tham gia ngoại tuyến chưa được đồng bộ. Hệ thống không nên chỉ sửa cột “số bài hoàn thành” rồi tiếp tục dùng điểm “nguy cơ bỏ học” tính từ dữ liệu cũ.

Một quy trình có thể là:

1. Xác minh yêu cầu và phạm vi quyền áp dụng.
2. Xác định những trường nguồn được chỉnh và các đặc trưng phụ thuộc.
3. Đánh dấu kết quả suy diễn đã lỗi thời; tính lại nếu mục đích xử lý vẫn hợp lệ.
4. Cập nhật hồ sơ, màn hình hoặc các quyết định phụ thuộc; xem xét nơi đã chia sẻ khi có nghĩa vụ hoặc cơ sở thích hợp.
5. Ghi nhận thay đổi ở mức đủ để chứng minh thực hiện và bảo vệ hệ thống, đồng thời giới hạn nội dung và thời hạn của nhật ký.

Không phải mọi nhãn đều có một “giá trị đúng” để sửa trực tiếp. Khi đó, việc **đính chính dữ liệu nguồn, đính kèm phản hồi, hạn chế dùng kết quả không chắc chắn hoặc xem xét lại quyết định** có thể là cơ chế phù hợp hơn.

## 8. Lưu giữ, xóa và quản lý vòng đời của hồ sơ

Hồ sơ hành vi thường có nhiều lớp và bản sao. Để thực thi quyền và chính sách lưu giữ, phải biết **ở đâu còn dấu vết của người đó**.

| Lớp dữ liệu | Ví dụ | Vấn đề khi lưu giữ/xóa |
| --- | --- | --- |
| **Sự kiện gốc** | Bản ghi người học mở bài. | Có thể lưu trong kho sự kiện hoặc log khác với cơ sở dữ liệu chính. |
| **Đặc trưng tính toán** | Số ngày hoạt động trong một khoảng. | Có thể được lưu tại kho đặc trưng hoặc bảng phân tích riêng. |
| **Suy diễn** | Điểm khả năng cần hỗ trợ. | Có thể đã lỗi thời nhưng vẫn được dùng như thông tin hiện tại. |
| **Hồ sơ tổng hợp** | Phân nhóm hành vi theo tháng. | Có thể liên kết nhiều thuộc tính và nhiều nguồn. |
| **Hệ thống sử dụng** | Hộp thư gợi ý, công cụ hỗ trợ, bảng điều khiển. | Kết quả có thể bị sao chép hoặc gửi sang dịch vụ khác. |
| **Bản xuất, cache, chỉ mục, sao lưu** | CSV báo cáo, bộ nhớ đệm, bản sao phục hồi. | Xóa bản ghi chính chưa bảo đảm các bản sao đã được xử lý. |
| **Dữ liệu phục vụ mô hình** | Bộ dữ liệu huấn luyện hoặc kiểm định. | Cần xem xét nguy cơ dữ liệu cá nhân tồn tại trong tập dữ liệu và ảnh hưởng của yêu cầu xóa đối với hệ thống đã huấn luyện. |

**Thời hạn giữ phải gắn với mục đích và giá trị sử dụng**, không đơn giản là “để đến khi hết dung lượng”. Đặc trưng trong 14 ngày có thể hết giá trị khi cửa sổ đo đã dịch chuyển; nhưng thời hạn cụ thể cho từng lớp phải theo lịch đã được phê duyệt.

Với yêu cầu xóa hợp lệ, tổ chức cần xác định phạm vi ở nguồn, đặc trưng, kết quả, hồ sơ, đối tác và bản sao; đánh giá ngoại lệ về lưu giữ theo luật áp dụng; hoàn thành hoặc lên lịch xử lý theo cơ chế có thể kiểm tra. Khi **khôi phục từ bản sao lưu**, các trạng thái xóa/hạn chế xử lý đã áp dụng trước sự cố cần được tái thực thi theo kiến trúc và quy trình phục hồi.

Đối với hệ thống học máy, **xóa một hàng dữ liệu nguồn không tự động loại bỏ mọi ảnh hưởng khỏi mô hình đã huấn luyện**. Cần đánh giá kiến trúc, mức độ nhạy cảm, khả năng truy xuất hoặc ghi nhớ dữ liệu, biện pháp giảm thiểu và nghĩa vụ áp dụng. Những lựa chọn như huấn luyện lại, loại bỏ mẫu khỏi các lần huấn luyện tiếp theo hoặc kỹ thuật loại ảnh hưởng khỏi mô hình chỉ nên được cam kết khi có thể kiểm chứng.

## 9. Đánh giá tác động quyền riêng tư (PIA/DPIA)

Lập hồ sơ có thể thay đổi đáng kể rủi ro ngay cả khi dữ liệu nguồn vốn đã được lưu từ trước. **Đánh giá tác động quyền riêng tư** nên được đưa vào giai đoạn thiết kế và rà soát lại khi đổi mục đích, bổ sung nguồn, thay mô hình hoặc bắt đầu dùng suy diễn để đưa ra quyết định mới.

Một bộ câu hỏi thực hành:

1. **Mục đích và sự cần thiết:** lý do tạo nhãn/điểm là gì? Có giải pháp ít xâm lấn hơn không?
2. **Dữ liệu và nguồn gốc:** thu thập từ đâu, người dùng được thông báo thế nào, dữ liệu cũ hay chưa đầy đủ đến mức nào?
3. **Khả năng nhận diện:** có định danh trực tiếp, bút danh hoặc cách ghép lại nhiều nguồn để nhận diện không?
4. **Thông tin nhạy cảm:** có suy ra thuộc tính nhạy cảm hoặc dùng các biến đại diện không?
5. **Hệ quả quyết định:** điểm số chỉ gợi ý nội dung hay tác động đến quyền lợi, cơ hội, giá cả, đánh giá con người?
6. **Độ tin cậy và công bằng:** sai số nào chấp nhận được? Chất lượng có khác nhau giữa các nhóm hoàn cảnh không? Có cách phản hồi và khắc phục không?
7. **Minh bạch và quyền:** người liên quan hiểu gì; có thể thực hiện quyền phù hợp qua kênh nào; hệ thống đáp ứng ra sao?
8. **Truy cập và chia sẻ:** nhân viên/đối tác nào thấy kết quả và được phép sử dụng cho hành động nào?
9. **Lưu giữ và xóa:** mỗi lớp dữ liệu còn bao lâu; có xử lý được hệ thống phụ trợ, sao lưu, dữ liệu huấn luyện không?
10. **Trách nhiệm và giám sát:** ai quyết định chấp nhận rủi ro; có theo dõi thay đổi của mô hình và sự cố sau triển khai không?

Kết quả đánh giá cần ghi rõ **mức ảnh hưởng đến cá nhân, khả năng xảy ra, biện pháp giảm thiểu, rủi ro còn lại, người phụ trách và quyết định xử lý**. Trường hợp cần PIA/DPIA theo pháp luật phải áp dụng quy trình và ngưỡng tương ứng; danh sách câu hỏi ở đây chỉ là khung học tập.

### Chỉ số theo dõi thiết kế và vận hành

Có thể dùng những chỉ số phù hợp mục đích:

- Tỷ lệ đặc trưng đã xác định được mục đích và lịch giữ.
- Tỷ lệ hồ sơ còn hạn và được gắn thời điểm/phiên bản tạo.
- Tần suất kiểm định sai số dự đoán, sai lệch theo nhóm có cơ sở đánh giá và tình trạng trôi dữ liệu.
- Số lần truy cập hoặc xuất hồ sơ ngoài phạm vi được cho phép.
- Tỷ lệ yêu cầu đính chính/xóa hợp lệ được xử lý tới các hệ thống liên quan.
- Số mục đích mới hoặc người nhận mới đã được đánh giá trước khi sử dụng.

Khi đo lường, nên dùng thống kê tổng hợp và hạn chế tạo thêm bản ghi hành vi chi tiết chỉ để theo dõi chỉ số.

## 10. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Thuật toán tạo ra điểm số nên điểm đó không thuộc dữ liệu cá nhân.” | Nếu điểm liên quan đến người được nhận diện hoặc có thể nhận diện, nó vẫn có thể là dữ liệu cá nhân. |
| “Dự đoán không phải sự thật nên không cần quản lý.” | Dự đoán có thể sai nhưng vẫn ảnh hưởng hành động hoặc quyết định đối với cá nhân. |
| “Ẩn tên là đã ẩn danh.” | Định danh bút danh hoặc khả năng liên kết nhiều tập dữ liệu vẫn có thể nhận diện lại người. |
| “Dữ liệu đã có sẵn nên có thể suy diễn cho bất kỳ mục đích mới nào.” | Mục đích tạo và sử dụng kết quả cần được đánh giá riêng, cùng cơ sở và thông báo phù hợp. |
| “Chỉ cần giữ dữ liệu thô 30 ngày, hồ sơ giữ vô thời hạn cũng được.” | Hồ sơ và điểm suy diễn cần thời hạn lưu giữ riêng, dựa trên mục đích và nghĩa vụ áp dụng. |
| “Mô hình chính xác 90% nên quyết định về mọi người đều công bằng.” | Độ chính xác tổng thể không bảo đảm phù hợp với từng tình huống hoặc các nhóm chịu tác động. |
| “Đã xóa hồ sơ trong cơ sở dữ liệu chính là xong.” | Có thể vẫn còn ở kho đặc trưng, chỉ mục, công cụ khác, bản xuất, sao lưu và dữ liệu huấn luyện. |
| “Thông báo dài và nhiều thuật ngữ là đủ minh bạch.” | Thông báo phải giúp người đọc hiểu được hoạt động và hệ quả chính trong bối cảnh sử dụng. |

## 11. Tình huống luyện tập

### Tình huống A — Suy diễn vượt mục đích

Một ứng dụng học tập lưu thời điểm mở bài để hiển thị tiến độ. Một bộ phận khác muốn dùng lịch sử này để xếp hạng “mức độ tận tâm” và gửi bảng xếp hạng cho quản lý của người học.

**Câu hỏi:** Những quyết định nào cần được xem xét lại trước khi triển khai?

**Gợi ý:** Mục đích mới khác với hiển thị tiến độ; nhãn “tận tâm” có thể suy diễn vượt quá bằng chứng; chia sẻ cho người quản lý làm thay đổi người nhận và tác động tới cá nhân. Cần xem xét sự cần thiết, căn cứ xử lý, tính minh bạch, mức ảnh hưởng, quyền liên quan, chất lượng suy diễn và giải pháp ít xâm lấn hơn.

### Tình huống B — Xóa dữ liệu nguồn nhưng còn điểm số

Một học viên có yêu cầu xóa hợp lệ và hồ sơ chính đã được xử lý. Hệ thống gợi ý vẫn lưu nhóm “dễ bỏ học” và tiếp tục sử dụng nhãn này.

**Câu hỏi:** Lỗ hổng quy trình nằm ở đâu?

**Gợi ý:** Việc quản lý vòng đời dữ liệu chưa bao phủ **kết quả suy diễn và hệ thống sử dụng**. Cần danh mục nguồn gốc, nơi nhận, lịch giữ và quy trình truyền yêu cầu theo phạm vi áp dụng, bao gồm xử lý khôi phục từ bản sao lưu.

### Tình huống C — Dự đoán sai ảnh hưởng cơ hội

Hệ thống dùng số buổi truy cập để dự đoán khả năng theo kịp khóa học và tự động không cho một nhóm người đăng ký lớp nâng cao. Một người thuộc nhóm bị chặn vì thường học ngoại tuyến.

**Câu hỏi:** Vì sao đây là rủi ro vượt quá độ chính xác thông thường của mô hình?

**Gợi ý:** Hệ thống tạo **quyết định có hậu quả đối với cá nhân** từ đặc trưng không phản ánh đủ thực tế. Cần đánh giá tính cần thiết và tương xứng của quyết định tự động, chất lượng dữ liệu, công bằng, khả năng giải thích, cơ chế xem xét lại và lựa chọn ít tác động hơn.

### Tình huống D — Hồ sơ “ẩn danh” theo nhóm nhỏ

Một báo cáo chỉ hiển thị thống kê nhóm gồm ba người trong một lớp học rất nhỏ; đồng nghiệp biết rõ lịch làm việc của từng người và đoán được ai thuộc nhóm “học đêm”.

**Câu hỏi:** Vì sao bỏ tên khỏi báo cáo chưa chắc đủ?

**Gợi ý:** Kết hợp thống kê nhóm nhỏ với thông tin sẵn có có thể dẫn tới **tái nhận diện hoặc tiết lộ thuộc tính**. Cần đánh giá cỡ nhóm, dữ liệu phụ trợ, ngưỡng công bố, cách tổng hợp và rủi ro còn lại.

## 12. Danh sách kiểm tra cho nhóm phát triển

Trước khi phát hành tính năng có suy diễn hoặc hồ sơ hành vi, nhóm nên xác nhận:

- [ ] Mục đích lập hồ sơ và hành động dự kiến đã được mô tả cụ thể, có chủ sở hữu.
- [ ] Các trường đầu vào và đặc trưng có lý do cần thiết; thu thập tối thiểu và hợp mục đích.
- [ ] Đã đánh giá việc tạo suy diễn, sử dụng kết quả và chia sẻ theo cơ sở xử lý áp dụng.
- [ ] Thông báo cho người liên quan phản ánh đúng loại dữ liệu, mục đích, việc lập hồ sơ và hệ quả quan trọng.
- [ ] Tên nhãn và cách dùng điểm số không biến suy đoán thành khẳng định về tính cách hoặc năng lực.
- [ ] Đã kiểm tra chất lượng, độ mới, sai số, khả năng gây bất lợi và cách xem xét lại khi cần.
- [ ] Truy cập, API, bản xuất và đối tác được giới hạn đúng vai trò và mục đích.
- [ ] Có tài liệu dòng dữ liệu từ sự kiện đến đặc trưng, suy diễn, hồ sơ và nơi tiêu thụ.
- [ ] Thời hạn lưu giữ và cách xóa/đính chính bao phủ cả kết quả suy diễn, bản sao và trường hợp khôi phục.
- [ ] Đã thực hiện đánh giá tác động phù hợp và giao người chịu trách nhiệm kiểm tra sau triển khai.

## Tổng kết kiến thức

**Dữ liệu suy diễn** là kết quả nhận định hoặc dự đoán về một người từ các tín hiệu có sẵn; **hồ sơ hành vi** là tập hợp có cấu trúc các quan sát, đặc trưng và suy diễn mô tả mẫu hành vi của người đó. Chúng có thể là dữ liệu cá nhân khi liên quan đến một người được nhận diện hoặc có thể nhận diện, cho dù chúng được tạo tự động hoặc có độ chính xác chưa chắc chắn.

Áp dụng **Privacy by Design** có nghĩa là quản trị cả phần dữ liệu mà hệ thống *thu thập* lẫn phần hệ thống *tự tạo*: dùng đúng mục đích, ít dữ liệu cần thiết, minh bạch, hạn chế chia sẻ, kiểm tra chất lượng, bảo đảm quyền phù hợp của chủ thể dữ liệu, lưu giữ có hạn và đánh giá tác động trước các hoạt động có rủi ro. Đây là nền tảng để tạo ra các tính năng cá nhân hóa hữu ích mà vẫn tôn trọng quyền riêng tư trong suốt vòng đời dữ liệu.
