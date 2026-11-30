# Thay đổi mục đích và yêu cầu xem xét lại

Trong chương **Giới hạn mục đích** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, một hệ thống có thể đã thu thập dữ liệu cá nhân cho mục đích được xác định rõ, nhưng nhu cầu kinh doanh, sản phẩm và kỹ thuật sẽ thay đổi theo thời gian. Khi đó, câu hỏi không chỉ là **“dữ liệu đã có sẵn, liệu chúng ta có thể tái sử dụng không?”**, mà phải là **“mục đích mới có phù hợp với phạm vi xử lý ban đầu, căn cứ áp dụng, kỳ vọng của chủ thể dữ liệu và những quyền, biện pháp bảo vệ cần thiết không?”**

Ví dụ, nền tảng học tập thu tiến độ hoàn thành bài để hiển thị kết quả và cấp chứng chỉ. Sau đó nhóm sản phẩm muốn dùng lịch sử này để gợi ý hỗ trợ học tập; nhóm tiếp thị muốn kết hợp điểm số với dữ liệu quảng cáo; bộ phận tuyển dụng muốn dùng nó để xếp hạng ứng viên. Cả ba đề xuất cùng sử dụng dữ liệu đã có nhưng **mục đích, hệ quả và phạm vi người nhận khác nhau**, nên không thể nhận chung một quyết định.

Bài học hướng dẫn cách nhận diện thay đổi mục đích, thực hiện **purpose change review** (xem xét lại mục đích xử lý), ra quyết định có bằng chứng và cập nhật kiểm soát theo **Privacy by Design**. Việc xem xét phải bao trùm dữ liệu nguồn, dữ liệu được tạo mới, luồng chia sẻ, thông báo minh bạch, quyền của chủ thể dữ liệu, thời hạn lưu giữ và đánh giá tác động quyền riêng tư.

> **Nguyên tắc thực hành:** Có quyền truy cập dữ liệu hoặc có khả năng kỹ thuật để tính toán không đồng nghĩa có quyền sử dụng dữ liệu cho một mục đích mới. Đánh giá lại trước khi triển khai; ghi nhận quyết định, điều kiện và người chịu trách nhiệm; kiểm tra việc triển khai có đúng phạm vi đã được chấp thuận hay không.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **giới hạn mục đích** và phân biệt thay đổi mục đích với thay đổi kỹ thuật không làm đổi mục đích.
2. Nhận diện những dấu hiệu của **purpose creep**: mục đích dần mở rộng mà không có quyết định và thông báo phù hợp.
3. Đánh giá một hoạt động tái sử dụng theo mối liên hệ với mục đích ban đầu, bối cảnh thu thập, tính chất dữ liệu, hậu quả đối với cá nhân và các biện pháp bảo vệ.
4. Xác định khi nào cần xem xét lại **cơ sở xử lý, minh bạch, lựa chọn của người dùng, bên nhận, thời hạn lưu giữ và quyền của chủ thể dữ liệu** theo luật áp dụng.
5. Xây dựng hồ sơ và quy trình phê duyệt thay đổi mục đích với trạng thái, người quyết định và điều kiện triển khai rõ ràng.
6. Chuyển kết quả xem xét thành cơ chế kỹ thuật: phân quyền theo mục đích, giới hạn trường, data flow map, tách pipeline, lịch giữ và kiểm tra sau phát hành.
7. Nhận biết trường hợp cần đánh giá tác động quyền riêng tư (PIA/DPIA) và xử lý rủi ro còn lại.

## 2. Giới hạn mục đích là gì?

**Mục đích xử lý dữ liệu cá nhân** là kết quả cụ thể mà tổ chức cần đạt khi thu thập, sử dụng, tạo, lưu hoặc chia sẻ dữ liệu liên quan đến một người. Mục đích phải đủ cụ thể để người chịu trách nhiệm xác định **dữ liệu nào cần thiết, hành vi nào được phép và khi nào hoạt động phải dừng**.

**Giới hạn mục đích** (purpose limitation) đòi hỏi việc xử lý được gắn với các mục đích xác định, phù hợp với điều kiện và quy định áp dụng. Tái sử dụng dữ liệu cho mục đích khác cần được đánh giá trước: mối liên hệ, sự tương thích, căn cứ xử lý, nghĩa vụ minh bạch và quyền của cá nhân có thể thay đổi.

Một mô tả như “thu thập mọi dữ liệu để cải thiện trải nghiệm, phân tích kinh doanh và các mục đích khác trong tương lai” thường **quá rộng để hỗ trợ quyết định tối thiểu hóa và kiểm soát cụ thể**. Mô tả tốt cần nêu chức năng hoặc lợi ích rõ ràng, phạm vi dữ liệu và nhóm người nhận, chẳng hạn “ghi trạng thái hoàn thành bài để hiển thị tiến độ cho học viên và xác định điều kiện cấp chứng chỉ”.

### 2.1. Mục đích, hoạt động xử lý và tính năng

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Mục đích** | Tại sao xử lý dữ liệu? | Hiển thị tiến độ học tập và cấp chứng chỉ. |
| **Hoạt động xử lý** | Dữ liệu được xử lý như thế nào? | Thu sự kiện, ghi cơ sở dữ liệu, tính tỷ lệ, hiển thị. |
| **Tính năng kỹ thuật** | Thành phần nào thực hiện? | API tiến độ, kho sự kiện, trang học viên. |
| **Cơ sở xử lý** | Điều kiện/căn cứ nào cho phép hoạt động theo luật áp dụng? | Phải xác định theo mục đích và hoàn cảnh cụ thể. |
| **Người nhận** | Ai được tiếp cận hoặc nhận dữ liệu? | Học viên, người hướng dẫn được phân quyền, nhà cung cấp khi cần. |

Việc **thay một cơ sở dữ liệu bằng cơ sở dữ liệu khác** có thể là thay đổi kỹ thuật nhưng vẫn làm phát sinh rủi ro về lưu trữ, nơi xử lý và bảo mật. Việc **không thay API hay bảng dữ liệu nhưng dùng báo cáo cho tuyển dụng** có thể là thay đổi mục đích lớn. Vì vậy, cần xét **bản chất hoạt động và tác động**, không chỉ xét mã nguồn có thay đổi hay không.

### 2.2. Phân biệt một số dạng thay đổi

| Dạng thay đổi | Ví dụ | Cách xem xét |
| --- | --- | --- |
| **Điều chỉnh kỹ thuật** | Chuyển kho tiến độ sang hạ tầng mới mà vẫn cùng mục đích. | Rà soát bảo mật, vị trí xử lý, bên nhận, retention; có thể chưa phát sinh mục đích mới. |
| **Mở rộng hoạt động trong mục đích đã xác định** | Thêm biểu đồ tiến độ cho chính người học. | Kiểm tra phạm vi dữ liệu, người xem và thông báo hiện có; ghi nhận thay đổi. |
| **Tái sử dụng cho mục đích khác có liên hệ** | Dùng số bài hoàn thành để gợi ý học liệu phù hợp. | Đánh giá tính tương thích, căn cứ, minh bạch, lựa chọn, tác động và dữ liệu phát sinh. |
| **Mục đích thứ cấp khác biệt đáng kể** | Dùng kết quả học tập để xếp hạng cho nhà tuyển dụng. | Xem xét đầy đủ; có thể cần mục đích/cơ sở mới và các điều kiện bổ sung hoặc không triển khai. |
| **Chia sẻ cho bên nhận mới** | Chuyển lịch sử học cho đơn vị quảng cáo. | Đánh giá đồng thời thay đổi mục đích, người nhận, trách nhiệm và nghĩa vụ chia sẻ. |
| **Tạo dữ liệu suy diễn mới** | Gắn nhãn “nguy cơ bỏ học” theo hành vi. | Đánh giá mục đích suy diễn, độ tin cậy, tác động, lưu giữ và quyền liên quan. |

**Không có quy tắc tự động** rằng mọi mục đích mới đều bị cấm hoặc mọi mục đích có vẻ “hữu ích” đều được phép. Kết luận cần dựa trên hoàn cảnh, khung pháp luật và bằng chứng về biện pháp bảo vệ.

## 3. Khi nào phải kích hoạt xem xét lại?

Một yêu cầu thay đổi mục đích không nhất thiết xuất hiện dưới tên “mục đích mới”. Nó có thể nằm trong đề xuất phân tích dữ liệu, yêu cầu của đối tác hoặc một dòng cấu hình mới trong pipeline.

Các dấu hiệu quan trọng gồm:

1. **Người sử dụng khác:** trước đây chỉ nhóm học tập dùng, nay tiếp thị, tuyển dụng hoặc đối tác mới muốn truy cập.
2. **Kết quả hoặc hành động khác:** trước đây chỉ hiển thị tiến độ, nay dùng để phân loại, đánh giá hoặc tự động quyết định quyền lợi.
3. **Nguồn dữ liệu mới:** ghép hồ sơ học với định danh quảng cáo, lịch sử thanh toán hay dữ liệu công khai.
4. **Mức chi tiết khác:** từ thống kê tổng hợp chuyển sang theo dõi từng cá nhân; từ dữ liệu tháng sang sự kiện từng giây.
5. **Dữ liệu suy diễn mới:** tạo điểm số, đặc trưng, hồ sơ hành vi hoặc dự đoán chưa có trong thiết kế ban đầu.
6. **Thời hạn giữ dài hơn:** dữ liệu vốn cần cho khóa học nay được giữ vô thời hạn “để nghiên cứu trong tương lai”.
7. **Người nhận hoặc vùng xử lý mới:** đẩy dữ liệu sang nhà cung cấp, mô hình AI hoặc kho ở vị trí khác.
8. **Thông báo/đồng ý/điều kiện cũ không còn khớp:** nội dung thông báo ban đầu không đề cập cách dùng mới.
9. **Biến đổi lợi ích và rủi ro:** hoạt động chuyển từ hỗ trợ người dùng sang giám sát, chấm điểm hoặc từ chối quyền lợi.

Ngay khi nhận diện một dấu hiệu đáng kể, nhóm nên mở **hồ sơ xem xét thay đổi** trước khi đưa luồng mới vào sản xuất. Với thay đổi đơn giản, kết quả có thể là rà soát ngắn và lưu bằng chứng; với thay đổi rủi ro cao, cần đánh giá sâu hơn.

## 4. Bộ tiêu chí đánh giá mục đích mới

Để xem xét tính tương thích hoặc phù hợp của việc xử lý tiếp theo, có thể dùng năm góc nhìn thực hành. Đây là **khung đặt câu hỏi**, không tự thay thế các tiêu chí pháp lý cụ thể tại mỗi nơi.

### 4.1. Mối liên hệ giữa mục đích mới và mục đích ban đầu

- Mục đích mới có giúp thực hiện trực tiếp nhu cầu đã xác định khi thu dữ liệu không?
- Nếu không có mục đích mới, tính năng ban đầu vẫn hoạt động đầy đủ chứ?
- Mục đích mới chỉ là cách trình bày thông tin sẵn có, hay tạo ra **quyết định và hậu quả mới**?
- Có thể dùng tập dữ liệu tách biệt, dữ liệu tổng hợp hoặc thu mới đúng phạm vi thay vì tái sử dụng không?

Ví dụ, từ tiến độ học sang **trang biểu đồ tiến độ của chính người học** có liên hệ rõ hơn so với từ tiến độ học sang **chấm điểm uy tín để gửi nhà tuyển dụng**.

### 4.2. Bối cảnh thu thập và kỳ vọng hợp lý của cá nhân

- Người học được giải thích mục đích ban đầu như thế nào?
- Dữ liệu được cung cấp bắt buộc để dùng dịch vụ hay do người dùng tự chọn?
- Quan hệ giữa người dùng và tổ chức tạo ra kỳ vọng gì về quyền riêng tư?
- Có chênh lệch về quyền thương lượng, hoàn cảnh phụ thuộc, hoặc nhóm cần bảo vệ đặc biệt không?
- Nếu người dùng biết cách dùng mới, họ có thể coi đó là diễn biến tự nhiên hay bất ngờ đáng kể?

Kỳ vọng hợp lý không thay thế căn cứ pháp lý, nhưng cho thấy mức độ **minh bạch, tính công bằng và rủi ro đối với cá nhân**. Đừng dựa vào điều khoản dài, khó hiểu để coi mọi sự kết hợp dữ liệu đều được người dùng dự đoán trước.

### 4.3. Bản chất và độ nhạy cảm của dữ liệu

- Có dữ liệu trẻ em, sức khỏe, tài chính, định danh nhạy cảm hoặc thuộc tính được bảo vệ theo luật áp dụng không?
- Dữ liệu có định danh trực tiếp, bút danh hay có khả năng liên kết ngược với người?
- Kết hợp nhiều nguồn có thể làm lộ thuộc tính trước đây không được thu trực tiếp không?
- Kết quả tạo mới là số liệu khách quan hay dự đoán có thể sai?

Mã nội bộ và bút danh hóa **không tự làm dữ liệu trở thành ẩn danh**. Nhãn suy diễn không chắc chắn vẫn có thể là dữ liệu cá nhân khi dùng để đánh giá một người.

### 4.4. Hậu quả của xử lý mới đối với chủ thể dữ liệu

Cần xác định:

- Liệu xử lý mới chỉ thay đổi nội dung gợi ý mà người dùng có thể bỏ qua?
- Có làm tăng theo dõi, quảng cáo cá nhân hóa hoặc chia sẻ với bên ngoài?
- Có ảnh hưởng đến giá, quyền truy cập, đánh giá hiệu suất, cơ hội học tập, việc làm hoặc các lợi ích khác?
- Có tạo ra sai lệch, phân biệt đối xử, tình huống mất kiểm soát, hoặc suy luận nhạy cảm?
- Có cách giải thích, phản hồi và xem xét lại quyết định khi cần không?

Hệ quả càng lớn thì mức rà soát cần càng sâu và biện pháp bảo vệ phải phù hợp hơn. Độ chính xác dự đoán cao trên dữ liệu thử nghiệm **không đủ để chứng minh việc dùng dự đoán là chính đáng**.

### 4.5. Biện pháp bảo vệ thực tế

Những biện pháp có thể giảm rủi ro:

- Giảm số trường, giảm độ chi tiết hoặc tần suất sử dụng.
- Tách định danh, giới hạn truy cập theo nhiệm vụ và mục đích.
- Dùng thống kê tổng hợp hoặc ẩn danh thực chất khi đáp ứng nhu cầu.
- Giới hạn thời gian, phạm vi người dùng, người nhận và khu vực xử lý.
- Có quy trình thông báo, lựa chọn, yêu cầu quyền và xem xét lại quyết định.
- Thử nghiệm trên dữ liệu giả, đánh giá tác động trước khi chạy thật.
- Kiểm chứng khả năng đính chính, xóa và xử lý bản sao trong hệ thống phụ thuộc.

**Biện pháp giảm rủi ro không tự tạo ra căn cứ xử lý.** Một luồng có mã hóa tốt vẫn có thể không được phép nếu mục đích, điều kiện sử dụng hoặc chia sẻ không phù hợp.

### 4.6. Ma trận đánh giá

| Tiêu chí | Câu hỏi trọng tâm | Dấu hiệu cần nghiên cứu sâu |
| --- | --- | --- |
| Liên hệ mục đích | Có liên hệ thực chất với mục đích ban đầu không? | Dùng dữ liệu học tập để xếp hạng tuyển dụng hoặc tiếp thị không liên quan. |
| Bối cảnh/kỳ vọng | Cá nhân có thể dự đoán hợp lý việc xử lý này không? | Thông báo chỉ nói về cấp chứng chỉ nhưng dữ liệu được bán cho bên ngoài. |
| Tính chất dữ liệu | Có nhạy cảm hoặc dễ suy luận sâu không? | Dữ liệu trẻ em, kết hợp nhiều nguồn, suy đoán sức khỏe. |
| Hậu quả | Hoạt động có ảnh hưởng đáng kể hoặc khó đảo ngược không? | Từ chối quyền lợi bằng điểm dự đoán, chấm điểm con người. |
| Biện pháp | Có thể giảm dữ liệu, giới hạn phạm vi và thực hiện quyền không? | Không biết nơi nhận, thiếu lịch giữ, không có đường sửa/xóa. |

Ma trận chỉ hỗ trợ tổ chức câu hỏi. Một kết luận kiểu “được xử lý tiếp trong phạm vi đã cho phép”, “phải xác lập điều kiện mới”, “cần sửa thiết kế” hoặc “không được triển khai” phải có **lý do được ghi nhận**, không suy ra từ việc đếm số ô đã đánh dấu.

## 5. Cơ sở xử lý, minh bạch và lựa chọn khi đổi mục đích

Khi thay đổi mục đích, tổ chức phải rà soát **từng hoạt động xử lý** theo khung pháp lý đang áp dụng. Cần phân biệt ba câu hỏi:

1. **Mục đích mới có phù hợp với nguyên tắc giới hạn mục đích và điều kiện sử dụng dữ liệu ban đầu không?**
2. **Có căn cứ xử lý hợp lệ cho hoạt động cụ thể hay không?**
3. **Người liên quan được thông báo gì và có quyền lựa chọn, phản đối, rút lại đồng ý hoặc thực hiện quyền khác ở mức nào?**

Ba câu hỏi có liên quan nhưng **không thay thế nhau**. Một hoạt động cần có căn cứ phù hợp và vẫn phải đáp ứng các nghĩa vụ khác về mục đích, minh bạch, tối thiểu hóa, bảo mật, quyền và lưu giữ. Không thể khắc phục mục đích không phù hợp chỉ bằng cách thêm một dòng vào chính sách hoặc đổi tên dữ liệu.

### 5.1. Có luôn phải xin đồng ý lại không?

**Không thể trả lời chung cho mọi hệ thống pháp luật và mọi hoạt động.** Khi sự đồng ý là căn cứ được áp dụng và mục đích mới vượt phạm vi đồng ý hợp lệ trước đó, cần đánh giá việc xin đồng ý mới trước khi xử lý tiếp, cùng điều kiện về cách đưa ra và rút lại. Trường hợp hoạt động dựa trên cơ sở khác, phải xác định cơ sở đó có áp dụng cho mục đích mới không và những quyền/điều kiện tương ứng.

Cần tránh hai cách làm sai:

- **Cho rằng cứ hỏi đồng ý là đủ:** nếu việc xử lý không cần thiết, bị cấm hoặc không thể đáp ứng điều kiện tự nguyện/minh bạch thì một nút xác nhận không tự giải quyết vấn đề.
- **Cho rằng mục đích mới “gần giống” nên khỏi rà soát:** sự thay đổi về dữ liệu, hậu quả, người nhận hay kỳ vọng vẫn có thể đáng kể.

### 5.2. Thông báo cần cập nhật những gì?

Thông báo được thiết kế để người dùng hiểu hoạt động thực tế, không chỉ liệt kê tên công nghệ. Khi có thay đổi liên quan, cần cân nhắc giải thích:

- Mục đích mới và mối liên hệ với mục đích ban đầu.
- Loại dữ liệu được dùng, dữ liệu phát sinh như nhãn hoặc điểm số.
- Nhóm người nhận hoặc tổ chức liên quan nếu có chia sẻ.
- Hệ quả quan trọng của việc lập hồ sơ hoặc quyết định tự động khi áp dụng.
- Thời hạn giữ mới hoặc cách xác định thời hạn.
- Các lựa chọn và quyền của chủ thể dữ liệu cùng kênh thực hiện.
- Thời điểm thay đổi có hiệu lực, cách xử lý dữ liệu được thu trước đó khi có yêu cầu liên quan.

**Ví dụ thông báo minh họa:**

> “Chúng tôi dự kiến sử dụng tiến độ học tập gần đây để đề xuất hỗ trợ khi bạn có thể gặp khó khăn trong khóa học. Kết quả này được dùng cho gợi ý hỗ trợ và không tự động quyết định quyền tham gia khóa học. Bạn có thể xem thông tin chi tiết về dữ liệu được dùng, việc lưu giữ và các quyền liên quan tại mục Quyền riêng tư.”

Mẫu chỉ phù hợp khi phản ánh **đúng cách triển khai thực tế**, đã được đánh giá về mục đích và các điều kiện áp dụng. Nếu kết quả được gửi cho người quản lý, dùng trong tuyển dụng hoặc để từ chối quyền lợi, thông báo phải mô tả trung thực các hoạt động đó.

## 6. Quy trình xem xét thay đổi mục đích từ đề xuất đến quyết định

Một **purpose change review** nên là bước trong quy trình phát triển sản phẩm, quản trị dữ liệu và phê duyệt nhà cung cấp. Bảy bước dưới đây giúp hình thành hồ sơ có thể kiểm tra.

### Bước 1 — Ghi lại trạng thái hiện tại

Xác định:

- Mục đích ban đầu và nội dung đã thông báo.
- Loại dữ liệu, nguồn thu, thời điểm thu và nhóm chủ thể liên quan.
- Cơ sở xử lý được xác định cho hoạt động hiện tại theo quy định áp dụng.
- Hệ thống lưu, bên nhận, thời hạn và các lựa chọn/giới hạn đang có.
- Các điều kiện/phê duyệt trước đây liên quan đến dữ liệu.

Không nên bắt đầu bằng “có bảng này, lấy một bản sao là được” khi chưa biết nguồn dữ liệu và giới hạn mục đích.

### Bước 2 — Mô tả mục đích mới và kết quả dự kiến

Ghi **kết quả kinh doanh hoặc lợi ích cho người dùng** bằng một câu cụ thể; sau đó ghi hoạt động xử lý để đạt kết quả đó.

Ví dụ: “Dự đoán học viên có thể cần hỗ trợ để hiển thị lời mời tư vấn tự nguyện trong giao diện” là mô tả cụ thể hơn “tận dụng AI để tăng tương tác”.

Cũng cần nêu hành động đầu ra: gợi ý, gửi thông báo, thay đổi giá, xếp hạng hay loại trừ. Không nên che phần ảnh hưởng đến người dùng sau một tên mô hình chung chung.

### Bước 3 — Lập bản đồ dữ liệu và luồng mới

Liệt kê trường nguồn, phép biến đổi, dữ liệu phát sinh, hệ thống sử dụng, tài khoản được quyền, bản sao, người nhận, tần suất, vị trí xử lý và thời hạn giữ. Đối chiếu với **data flow map và data lineage** để biết tác động lan tới đâu.

### Bước 4 — Đánh giá khả năng sử dụng phù hợp và điều kiện pháp lý

Áp dụng các tiêu chí ở mục 4, sau đó xem xét cơ sở xử lý, nghĩa vụ minh bạch và các quyền phát sinh theo luật áp dụng. Trường hợp rủi ro hoặc vấn đề pháp lý phức tạp cần người phụ trách chuyên môn đánh giá; nhóm kỹ thuật không nên tự suy kết luận từ khả năng truy vấn dữ liệu.

### Bước 5 — Thiết kế phương án ít xâm lấn hơn

Trước khi phê duyệt, so sánh với cách đạt mục tiêu bằng ít dữ liệu hơn:

- Dùng thống kê tổng hợp thay vì hồ sơ từng người.
- Chỉ dùng sự kiện hoàn thành thay vì theo dõi mọi thao tác.
- Chỉ đưa ra lời mời hỗ trợ thay vì tự động hạn chế quyền học.
- Thu dữ liệu bổ sung tại thời điểm người dùng dùng tính năng, khi có điều kiện phù hợp.
- Không chia sẻ dữ liệu định danh nếu kết quả có thể tạo bên trong tổ chức.

Nếu phương án có ít rủi ro hơn đáp ứng được nhu cầu, cần nêu lý do khi không chọn phương án đó.

### Bước 6 — Ra quyết định và xác định điều kiện

Một số kết quả thực hành:

| Kết luận | Ý nghĩa hành động |
| --- | --- |
| **Có thể tiếp tục theo phạm vi đã được xem xét** | Ghi nhận lý do, điều kiện, biện pháp và các thay đổi nhỏ cần cập nhật. |
| **Chỉ triển khai sau khi đáp ứng điều kiện bổ sung** | Hoàn thiện căn cứ, minh bạch, lựa chọn, hợp đồng, giảm dữ liệu, kiểm soát hoặc PIA/DPIA khi cần. |
| **Cần thiết kế lại** | Giảm hệ quả, bỏ dữ liệu, thay mục đích hoặc giới hạn nơi nhận rồi đánh giá lại. |
| **Không phê duyệt** | Không thực hiện luồng xử lý mới vì thiếu điều kiện hoặc rủi ro không chấp nhận được. |
| **Chưa đủ thông tin** | Giữ trạng thái chờ; chưa coi là phê duyệt; giao người xác minh nguồn, nhà cung cấp hoặc yêu cầu pháp lý. |

**Phê duyệt phải có phạm vi**: mục đích được chấp thuận, trường dữ liệu, người sử dụng, hành động, thời hạn, bên nhận, kịch bản quyền và thời điểm rà soát. Không dùng kết luận “đồng ý dùng dữ liệu phân tích” như giấy phép cho mọi trường hợp tương lai.

### Bước 7 — Triển khai, kiểm tra và theo dõi thay đổi

Trước khi phát hành, đối chiếu mã, cấu hình, phân quyền, pipeline và thông báo với phạm vi đã phê duyệt. Sau phát hành, theo dõi luồng mới có phát sinh dữ liệu hoặc người nhận ngoài thiết kế không; kiểm tra lịch giữ, xử lý lựa chọn, yêu cầu quyền và sự cố.

~~~mermaid
flowchart TD
    A["Đề xuất dùng dữ liệu cho mục đích mới"] --> B["Xác nhận mục đích ban đầu và nguồn dữ liệu"]
    B --> C["Mô tả mục đích mới, tác động và data flow"]
    C --> D["Đánh giá liên hệ, bối cảnh, dữ liệu, hậu quả, biện pháp"]
    D --> E["Rà soát cơ sở xử lý, thông báo, quyền và PIA nếu cần"]
    E --> F{"Đã có đủ điều kiện và bằng chứng?"}
    F -->|"Thiếu thông tin"| G["Bổ sung chứng cứ / giữ trạng thái chờ"]
    G --> E
    F -->|"Không phù hợp"| H["Từ chối hoặc yêu cầu thiết kế lại"]
    H --> C
    F -->|"Đủ điều kiện"| I["Phê duyệt phạm vi và biện pháp cụ thể"]
    I --> J["Cấu hình kiểm soát, cập nhật thông báo, kiểm tra"]
    J --> K["Phát hành và giám sát"]
    K --> L["Đổi phạm vi? Rà soát lại trước thay đổi"]
    L --> C
~~~

Sơ đồ là khung quản trị minh họa. Quyền phê duyệt, điều kiện pháp lý và mức độ đánh giá phải được xác định theo hệ thống quản trị và pháp luật cụ thể.

## 7. Ví dụ xuyên suốt: Bốn đề xuất dùng lại dữ liệu học tập

Giả sử nền tảng ghi **mã học viên, khóa học, trạng thái hoàn thành và thời điểm hoàn thành** nhằm hiển thị tiến độ và xét cấp chứng chỉ. Khi thu dữ liệu, nền tảng đã xác định những mục đích và điều kiện xử lý liên quan theo thiết kế ban đầu.

### 7.1. Trường hợp A — Thêm biểu đồ tiến độ cho chính học viên

**Đề xuất:** tính tỷ lệ hoàn thành theo tuần và hiển thị trên trang cá nhân của học viên.

**Đánh giá ban đầu:** có mối liên hệ gần với mục đích hiển thị tiến độ; dữ liệu sử dụng gần với nguồn hiện tại; người nhận vẫn là chính học viên. Tuy vậy, vẫn cần kiểm tra rằng phép tính, thời hạn, bản sao và nội dung thông báo phù hợp; không mặc định phê duyệt nếu có thêm một luồng chia sẻ mới.

**Thiết kế giảm rủi ro:** tính từ dữ liệu nguồn hoặc chỉ lưu chỉ số cần thiết; không ghi thêm lịch sử hoạt động vi mô; bảo vệ quyền xem theo tài khoản.

**Quyết định học tập minh họa:** có thể phù hợp với mục đích ban đầu nếu điều kiện và thông báo thực tế bao phủ hoạt động; vẫn cần ghi nhận rà soát.

### 7.2. Trường hợp B — Dự đoán nhu cầu hỗ trợ

**Đề xuất:** dùng lịch sử tiến độ để đánh giá ai có thể cần tư vấn học tập, sau đó hiển thị lời mời hỗ trợ có thể bỏ qua.

**Đánh giá ban đầu:** có liên hệ với việc học nhưng tạo ra **dữ liệu suy diễn mới**. Điểm số có thể sai, dẫn đến cách đối xử khác nhau; cần hiểu loại dữ liệu đầu vào, độ tin cậy, thời gian hiệu lực và người nhìn thấy.

**Thiết kế giảm rủi ro:** dùng các đặc trưng tối thiểu, tên nhãn trung tính như “có thể cần hỗ trợ”; không tự động hạ quyền hoặc loại học viên; giới hạn người xem và lịch giữ; kênh giải thích/sửa dữ liệu nguồn.

**Kết luận minh họa:** cần xem xét lại đầy đủ theo quy trình, đánh giá mục đích và căn cứ xử lý, minh bạch, quyền và rủi ro trước triển khai. Không thể kết luận hợp lệ chỉ vì mục đích mới “có lợi cho người học”.

### 7.3. Trường hợp C — Đẩy dữ liệu sang nền tảng quảng cáo

**Đề xuất:** gửi email, tiến độ và nhóm hành vi sang đơn vị quảng cáo để cá nhân hóa chiến dịch.

**Đánh giá ban đầu:** mục đích khác đáng kể so với cấp chứng chỉ; thêm người nhận ngoài tổ chức, kết hợp dữ liệu và khả năng theo dõi; người dùng có thể không kỳ vọng việc này.

**Thiết kế và quyết định:** kiểm tra tính cần thiết, mục đích và điều kiện chia sẻ; xét phương án không dùng dữ liệu học tập định danh hoặc sử dụng thống kê phù hợp; xem căn cứ, minh bạch, quyền lựa chọn, hợp đồng, giữ/xóa và vị trí xử lý. **Không triển khai truyền dữ liệu chỉ vì bảng nguồn đã tồn tại**. Nếu không thể đáp ứng điều kiện, không phê duyệt.

### 7.4. Trường hợp D — Cung cấp điểm học tập cho nhà tuyển dụng

**Đề xuất:** sử dụng dữ liệu học tập và điểm dự đoán để xếp hạng ứng viên tuyển dụng bên ngoài.

**Đánh giá ban đầu:** khác xa mục đích hỗ trợ học tập, tác động có thể đáng kể đến cơ hội cá nhân, phát sinh kết hợp nguồn và sai lệch; người nhận mới. Đây là dấu hiệu cần **đánh giá sâu về tính cần thiết, tính phù hợp, quyền, công bằng, giải thích và quyết định tự động**.

**Quyết định minh họa:** không cho phép luồng này chỉ bằng ủy quyền đọc tiến độ của nhóm tuyển dụng hoặc một thông báo chung. Nếu không có điều kiện và biện pháp phù hợp, phải dừng hoặc thiết kế lại.

### 7.5. So sánh bốn trường hợp

| Tiêu chí | A: Biểu đồ cá nhân | B: Gợi ý hỗ trợ | C: Quảng cáo | D: Tuyển dụng |
| --- | --- | --- | --- | --- |
| Liên hệ với mục đích ban đầu | Gần | Có liên hệ nhưng có suy diễn mới | Xa hơn | Khác biệt lớn |
| Dữ liệu mới | Chỉ số tính toán | Điểm/nhãn suy diễn | Hồ sơ kết hợp | Điểm đánh giá và kết quả xếp hạng |
| Người nhận | Học viên | Học viên/nhân viên hỗ trợ có quyền | Đối tác quảng cáo | Nhà tuyển dụng |
| Hệ quả | Theo dõi tiến độ | Tác động tới hỗ trợ, có thể sai | Theo dõi/nhắm mục tiêu | Có thể ảnh hưởng cơ hội việc làm |
| Trọng tâm rà soát | Phạm vi, hiển thị, lưu giữ | Độ tin cậy, minh bạch, quyền | Mục đích, chia sẻ, lựa chọn | Tác động đáng kể, công bằng, điều kiện sử dụng |

Bảng thể hiện **các yếu tố cần đánh giá**, không phải kết luận pháp lý cho một sản phẩm thực tế. Kết quả cuối cùng phụ thuộc dữ kiện, quy định áp dụng và phương án triển khai.

## 8. Quản trị mục đích trong kiến trúc dữ liệu và API

Một chính sách trên giấy sẽ khó được thực hiện nếu bất kỳ dịch vụ nào cũng có thể truy vấn toàn bộ kho dữ liệu. Cần chuyển các mục đích đã được xem xét thành **kiểm soát có thể thực thi**.

### 8.1. Tách vai trò, mục đích và phạm vi dữ liệu

Để cấp quyền sử dụng dữ liệu, có thể đánh giá đồng thời:

- **Ai** đang truy cập (nhân viên, dịch vụ, đối tác)?
- **Để làm gì** (mục đích đã được phê duyệt nào)?
- **Đối với dữ liệu nào** (loại trường, nhóm chủ thể, tập bản ghi)?
- **Cho hành động gì** (xem, tính toán, tạo nhãn, xuất, chia sẻ)?
- **Trong thời hạn và kênh nào**?
- **Có điều kiện người dùng/luật và trạng thái quyền nào** cần áp dụng?

Kiểm soát truy cập theo vai trò (RBAC) có thể kết hợp thuộc tính (ABAC) và điều kiện phạm vi tài nguyên. Trường “purpose_id” trong một yêu cầu API không đủ bảo vệ nếu client tự gán giá trị đó; server phải kiểm tra **mục đích nào được cho phép đối với caller và loại dữ liệu**.

### 8.2. Đặc tả minh họa cho một mục đích được phê duyệt

~~~yaml
processing_purpose:
  id: learning_progress_display
  description: "Hiển thị tiến độ và kiểm tra điều kiện cấp chứng chỉ"
  owner: assigned_learning_product_owner
  status: approved_for_defined_scope
  data_categories:
    - learner_internal_id
    - course_id
    - completion_status
    - required_completion_time
  allowed_processing:
    - record_valid_completion
    - calculate_progress
    - display_to_authenticated_learner
  allowed_recipients:
    - learner
    - assigned_instructor_if_scoped_and_authorized
  excluded_without_new_review:
    - unrelated_marketing
    - external_employment_scoring
    - sensitive_attribute_inference
  retention_ref: approved_learning_progress_schedule
  rights_handling:
    correction_path: progress_correction_workflow
    deletion_review_path: learner_data_rights_workflow
  source_review:
    business_owner: assigned_learning_product_owner
    privacy_decision_ref: verified_review_record
~~~

Đây là **mẫu cấu trúc**, không phải chính sách đã được phê duyệt của hệ thống thật. Các giá trị phải được tạo hoặc xác minh bằng quy trình quản trị. Các trường “allowed” trong cấu hình không tự tạo ra tính hợp lệ nếu đánh giá nền tảng không đầy đủ.

### 8.3. Kiểm tra thực thi phía máy chủ

~~~text
function authorizeProcessing(actor, dataset, action, declaredPurpose):
    actorContext = authenticateActor(actor)

    approvedScope = loadCurrentApprovedPurpose(declaredPurpose)

    if approvedScope is absent or suspended:
        return DENY_OR_REVIEW

    if not actorContext.isAllowedFor(approvedScope, action):
        return DENY

    if not dataset.fieldsAreWithin(approvedScope.allowedDataCategories):
        return DENY

    if not recipientAndSubjectConditionsHold(actorContext, dataset):
        return REVIEW

    if not applicablePrivacyChoicesAndRestrictionsHold(dataset, approvedScope):
        return DENY_OR_REVIEW

    return AUTHORIZE_MINIMAL_SCOPED_RESULT
~~~

Mã giả chỉ thể hiện logic quản trị. Trong thực tế, **căn cứ pháp lý, quyền của người dùng và điều kiện xử lý** phải được thiết kế thành quy tắc đã đánh giá; không thể “kiểm tra” chúng bằng một biến boolean chưa được xác minh. Cần bảo vệ log để tránh chính công cụ kiểm toán tạo ra luồng thu thập dư thừa.

### 8.4. Kiểm soát tại các điểm chuyển dữ liệu

| Điểm kiểm soát | Mục tiêu |
| --- | --- |
| **API nguồn** | Chỉ trả trường cần, theo chủ thể/tài nguyên, kiểm tra quyền theo mục đích. |
| **Job ETL/ELT** | Dùng dữ liệu tối thiểu, ghi nguồn gốc và phép biến đổi, ngăn mục đích chưa phê duyệt. |
| **Data warehouse** | Phân vùng hoặc tách bảng/view theo phạm vi người dùng và mục đích; quản lý quyền xuất. |
| **Hệ thống phân tích/AI** | Ghi đầu vào, kết quả mới, mô hình/phiên bản, người nhận, thời hạn và giới hạn dùng. |
| **API đối tác** | Danh sách trường, mục đích, người nhận, điều kiện chia sẻ, hạn mức và cơ chế thu hồi. |
| **Log, cache, bản xuất** | Hạn chế nội dung cá nhân, quản lý truy cập, lịch giữ và cách xóa. |
| **Quản lý lựa chọn** | Trạng thái hợp lệ cần được áp dụng đến các pipeline liên quan khi quyền đó áp dụng. |

**Một người được phép xem dữ liệu để xử lý hỗ trợ không mặc nhiên được phép xuất dữ liệu để quảng cáo**. Mục đích và hành động phải là điều kiện được kiểm tra tại thời điểm sử dụng, không chỉ một lần khi tạo tài khoản.

## 9. Mục đích mới ảnh hưởng vòng đời dữ liệu thế nào?

Thay đổi mục đích thường đi kèm **thay đổi dữ liệu tạo ra, nơi nhận, thời hạn lưu và cách thực hiện quyền**. Vì vậy, review phải bao phủ toàn bộ vòng đời.

| Giai đoạn | Câu hỏi khi có mục đích mới |
| --- | --- |
| **Xác định mục đích** | Mục đích mới có thực sự cần và được mô tả cụ thể không? |
| **Thu thập** | Có thu thêm trường, theo dõi thêm sự kiện hoặc dùng nguồn mới không? |
| **Tạo dữ liệu** | Có tính điểm, dự đoán, phân nhóm hoặc hồ sơ mới về cá nhân không? |
| **Minh bạch** | Thông báo và lựa chọn có phản ánh đúng hoạt động mới không? |
| **Sử dụng** | Ai được truy cập và thực hiện hành động nào theo mục đích mới? |
| **Chia sẻ** | Có người nhận, đối tác, khu vực xử lý hoặc hợp đồng mới không? |
| **Lưu giữ** | Mục đích mới có thực sự đòi giữ lâu hơn không; thời hạn phù hợp là gì? |
| **Đính chính** | Dữ liệu nguồn sai có lan sang kết quả mới; sửa ở đâu? |
| **Xóa/hạn chế** | Những kho, cache, bản xuất, đối tác và kết quả suy diễn nào cần xử lý? |
| **Đánh giá tác động** | Có rủi ro mới đối với cá nhân và biện pháp giảm thiểu tương ứng không? |

### 9.1. Dữ liệu cũ không mặc nhiên được chuyển sang mục đích mới

Một dự án có thể muốn “áp dụng mô hình cho toàn bộ lịch sử 5 năm”. Cần rà soát riêng việc sử dụng **dữ liệu đã thu trước ngày mục đích mới được xác định**, nhất là nếu thông báo/căn cứ ban đầu không bao phủ cách xử lý mới hoặc quyền lựa chọn có thay đổi.

Không nên giả định chỉ cần **đổi chính sách từ hôm nay** là đủ để xử lý mọi dữ liệu quá khứ. Hệ thống phải xác định phạm vi người, giai đoạn và dữ liệu đủ điều kiện, sau đó thực hiện các nghĩa vụ áp dụng.

### 9.2. Không kéo dài thời hạn lưu giữ bằng một tên mục đích chung

“Có thể dùng dữ liệu để nghiên cứu sau này” không tự tạo lý do giữ vô thời hạn. Mỗi mục đích cần lịch giữ tương xứng với nhu cầu và nghĩa vụ áp dụng; dữ liệu kết quả có thể có lịch giữ khác dữ liệu nguồn.

Nếu mục đích mới bị từ chối hoặc kết thúc, phải xử lý quyền truy cập, bản sao và lịch giữ gắn với mục đích đó. Không để pipeline đã vô hiệu nhưng kho phân tích vẫn chứa dữ liệu mãi mãi.

### 9.3. Quyền của chủ thể dữ liệu phải đi theo luồng

Việc thực hiện quyền xem, đính chính, xóa, hạn chế, phản đối hay rút lại đồng ý **phụ thuộc khung pháp lý và điều kiện áp dụng**. Tuy nhiên, ở góc độ thiết kế, bản đồ luồng cần cho phép nhóm xác định:

- Những kết quả nào dùng dữ liệu của người yêu cầu.
- Những hệ thống và đối tác nào đã nhận hoặc tạo bản sao.
- Thay đổi trạng thái quyền có cần dừng job, cập nhật đặc trưng, tính lại suy diễn hoặc xóa kết quả không.
- Những ngoại lệ lưu giữ hợp lệ nào cần ghi nhận và giải thích.

Ví dụ, nếu người học sửa tiến độ bị tính sai, một điểm dự đoán được tạo từ dữ liệu cũ có thể phải được đánh dấu lỗi thời, tính lại hoặc ngừng sử dụng theo yêu cầu thích hợp.

## 10. Đánh giá tác động quyền riêng tư khi đổi mục đích

Một hoạt động mới có thể tăng rủi ro đáng kể dù **không thu thêm trường dữ liệu nào**. Chỉ cần chuyển cách sử dụng từ “hiển thị tiến độ” thành “quyết định học viên có được tham gia chương trình” thì tác động đã khác.

Nên cân nhắc PIA/DPIA hoặc cập nhật đánh giá trước đó, đặc biệt khi:

- Kết hợp nhiều tập dữ liệu cá nhân để tạo hồ sơ chi tiết.
- Theo dõi hành vi thường xuyên, phân tích quy mô lớn hoặc dữ liệu nhạy cảm.
- Xử lý dữ liệu trẻ em hoặc nhóm có thể dễ chịu tổn hại.
- Dùng suy diễn hoặc quyết định tự động ảnh hưởng đáng kể đến con người.
- Chia sẻ cho bên thứ ba, chuyển giao phức tạp hoặc mở rộng phạm vi người nhận.
- Khó giải thích hoạt động, khó thực hiện quyền hoặc thiếu khả năng xóa.
- Hoạt động mới khiến người dùng mất kiểm soát hoặc khác xa kỳ vọng khi cung cấp dữ liệu.

### 10.1. Những điều cần ghi trong đánh giá

| Thành phần | Nội dung thực hành |
| --- | --- |
| **Mục đích mới** | Kết quả và lợi ích cụ thể, chủ thể được hưởng lợi. |
| **Tính cần thiết** | Vì sao dùng dữ liệu cá nhân và phương án ít xâm lấn nào đã xem xét. |
| **Dữ liệu nguồn và kết quả** | Loại dữ liệu, độ nhạy cảm, khả năng nhận diện, dự đoán mới. |
| **Mối liên hệ/kỳ vọng** | Điểm giống/khác với thu thập ban đầu và kỳ vọng hợp lý của cá nhân. |
| **Người nhận và hệ thống** | Data flow map, hợp đồng, khu vực xử lý, quyền truy cập. |
| **Tác động đến cá nhân** | Sai lệch, giám sát, mất quyền, tiết lộ, phân biệt đối xử. |
| **Quyền và minh bạch** | Thông báo, lựa chọn, cách phản hồi và giải quyết yêu cầu hợp lệ. |
| **Giảm thiểu** | Giảm trường, phân quyền, tách pipeline, giới hạn thời gian, giám sát. |
| **Rủi ro còn lại** | Mức độ, người chịu trách nhiệm, quyết định có chấp nhận hay không. |
| **Kế hoạch kiểm chứng** | Thử nghiệm, phát hành, rà soát sau thay đổi và thời điểm đánh giá lại. |

Việc **PIA/DPIA có bắt buộc hay không, khi nào, thủ tục thế nào** phụ thuộc pháp luật và bối cảnh. Khung này giúp học tập và chuẩn bị đánh giá, không phải xác nhận tuân thủ cho một hoạt động cụ thể.

## 11. Mẫu hồ sơ đề nghị xem xét lại mục đích

Một biểu mẫu nội bộ nên đủ cụ thể để người có thẩm quyền đưa ra quyết định và đội phát triển triển khai đúng phạm vi.

~~~yaml
purpose_change_request:
  request_id: PCR-2026-017
  title: "Gợi ý hỗ trợ học tập từ tiến độ gần đây"
  requester: assigned_product_owner
  original_purpose:
    id: learning_progress_display
    description: "Hiển thị tiến độ và xác định điều kiện cấp chứng chỉ"
  proposed_purpose:
    id: optional_learning_support
    description: "Đưa ra lời mời hỗ trợ học tập có thể bỏ qua"
  data_sources:
    - completion_events
    - recent_activity_summary
  generated_data:
    - support_signal
    - model_evaluated_at
  recipients:
    - authenticated_learner
    - assigned_support_team_with_scoped_access
  decisions_triggered:
    - optional_support_suggestion
  prohibited_without_new_review:
    - learner_exclusion
    - external_marketing
    - employment_scoring
  review:
    connection_with_original_purpose: requires_assessment
    context_and_expectations: requires_assessment
    data_sensitivity: requires_assessment
    consequences: requires_assessment
    safeguards: requires_assessment
    applicable_basis: requires_legal_review
    transparency_and_rights: requires_review
    privacy_impact_assessment: determine_if_required
  data_lifecycle:
    retention: requires_approved_schedule
    correction_propagation: design_required
    deletion_path: design_required
  approval:
    status: pending
    authorized_decision_maker: to_be_assigned
    conditions: []
    evidence_reference: null
~~~

**Mẫu chỉ là minh họa**, không phải hồ sơ phê duyệt thật. Nếu các trường đang ở trạng thái “pending” hoặc “requires_assessment”, pipeline mới chưa được coi là đã qua xem xét.

### 11.1. Những yếu tố làm quyết định có thể kiểm chứng

Một quyết định cuối cần tối thiểu:

- Định danh của đề xuất, mục đích ban đầu và mục đích mới.
- Phiên bản dữ liệu/luồng tại thời điểm đánh giá.
- Tiêu chí đánh giá và lý do chấp nhận, điều kiện, sửa hoặc từ chối.
- Người quyết định theo thẩm quyền, ngày, hiệu lực và tài liệu kèm theo.
- Trường dữ liệu, người dùng, hệ thống và người nhận được phép trong phạm vi.
- Các biện pháp phải hoàn thành trước phát hành; cách kiểm chứng.
- Sự kiện kích hoạt xem xét lại: mục đích đổi, tăng tác động, đổi nguồn, chia sẻ mới, sai lệch hoặc sự cố.

Không cần lưu tài liệu cá nhân đầy đủ trong hồ sơ quyết định nếu chỉ cần mã tham chiếu và kết quả đánh giá; **hồ sơ phê duyệt cũng phải tuân nguyên tắc tối thiểu hóa và lưu giữ**.

## 12. Các lỗi vận hành thường gặp

| Sai sót | Vì sao có rủi ro? | Cách xử lý |
| --- | --- | --- |
| **“Dữ liệu của công ty nên dùng thế nào cũng được.”** | Quyền truy cập không đồng nghĩa quyền xử lý mọi mục đích. | Xác minh mục đích, điều kiện, quyền chủ thể và người nhận. |
| **Đổi tên mục đích quá chung.** | “Phân tích trải nghiệm” có thể che việc xếp hạng hoặc giám sát. | Mô tả hành động cụ thể và hệ quả. |
| **Đã mã hóa nên không cần xem xét.** | Mã hóa không thay thế tính phù hợp của mục đích. | Rà soát cả cơ sở, minh bạch, lựa chọn và tối thiểu hóa. |
| **Đã xin đồng ý cho mọi xử lý trong tương lai.** | Phạm vi không cụ thể có thể không đáp ứng điều kiện và kỳ vọng. | Đánh giá từng mục đích và cơ chế hợp lệ tương ứng. |
| **Chỉ thay đổi dashboard, không đổi dữ liệu.** | Người xem và quyết định sử dụng có thể đã khác. | Xem mục đích, người nhận và hậu quả dù không đổi API. |
| **Phê duyệt thử nghiệm, rồi chạy toàn bộ dữ liệu thật.** | Mức rủi ro và phạm vi khác so với điều kiện ban đầu. | Giới hạn thử nghiệm; đánh giá lại trước mở rộng. |
| **Cập nhật thông báo nhưng không đổi pipeline.** | Luồng có thể không tuân lựa chọn hoặc giới hạn dữ liệu. | Kiểm tra thực thi tại API, ETL, công cụ phân tích và bên nhận. |
| **Dữ liệu cũ luôn được chuyển sang xử lý mới.** | Các điều kiện tại thời điểm thu có thể khác. | Rà soát phạm vi hồi tố và dữ liệu đủ điều kiện. |
| **Bỏ qua dữ liệu suy diễn và bản sao.** | Điểm/nhãn mới vẫn có thể là dữ liệu cá nhân cần xóa/đính chính. | Cập nhật data lineage, retention và đường xử lý quyền. |
| **Một phê duyệt dùng mãi mãi.** | Mô hình, bên nhận hoặc mục đích có thể thay đổi. | Phê duyệt theo phạm vi và kích hoạt review lại khi thay đổi. |

## 13. Tình huống luyện tập

### Tình huống 1 — Thống kê tổng hợp cho cải tiến khóa học

Từ sự kiện hoàn thành bài, nhóm nội dung muốn tạo thống kê số người dừng ở từng phần để cải tiến thiết kế khóa học. Kết quả chỉ cần thống kê nhóm đủ lớn; nhóm không cần danh sách tên người học.

**Câu hỏi:** Nên cân nhắc điều gì trước khi xử lý?

**Gợi ý:** Làm rõ mục đích cải tiến nội dung và mối liên hệ với mục đích thu thập; kiểm tra cơ sở, minh bạch và quyền áp dụng; xem có thể dùng dữ liệu tổng hợp thực chất và giới hạn giữ nguồn hay không. Không khẳng định mọi thống kê đều ẩn danh, đặc biệt với nhóm rất nhỏ.

### Tình huống 2 — Bộ phận tiếp thị muốn dùng kết quả học

Nhóm tiếp thị có quyền đọc một số bảng báo cáo. Họ muốn trích xuất email của học viên đã hoàn thành khóa nâng cao để chạy chiến dịch quảng cáo từ hệ thống bên ngoài.

**Câu hỏi:** Quyền đọc báo cáo có đủ để triển khai không?

**Gợi ý:** Không. Đây là mục đích và người nhận mới, cần đánh giá riêng về tính cần thiết, phạm vi dữ liệu, căn cứ xử lý, thông báo, lựa chọn, điều kiện chia sẻ, giữ/xóa và quyền người học. Phải chặn luồng khi chưa đáp ứng điều kiện.

### Tình huống 3 — Mô hình hỗ trợ vô tình trở thành công cụ chấm điểm

Ban đầu mô hình “có thể cần hỗ trợ” chỉ đề xuất tài liệu cho học viên. Sau đó quản lý muốn dùng điểm này để loại một số người khỏi chương trình học bổng.

**Câu hỏi:** Có phải mục đích vẫn như cũ vì không thay mô hình?

**Gợi ý:** Không. **Hậu quả và hành động đã thay đổi đáng kể**. Cần đánh giá lại toàn bộ mục đích, độ tin cậy, công bằng, ảnh hưởng đến cơ hội, điều kiện xử lý và cách xem xét quyết định. Có thể cần dừng đề xuất hoặc thiết kế lại.

### Tình huống 4 — Dùng log để đánh giá nhân viên

Log ứng dụng ban đầu được ghi nhằm điều tra sự cố và bảo vệ hệ thống. Một quản lý đề xuất dùng số lần nhân viên truy cập hệ thống để xếp hạng hiệu suất làm việc.

**Câu hỏi:** Có thể xem đây là chức năng bảo mật mở rộng?

**Gợi ý:** Không nên mặc định. Mục đích đánh giá hiệu suất khác với điều tra sự cố; log có thể thiếu ngữ cảnh và gây kết luận sai. Phải xem mục đích mới, bối cảnh kỳ vọng, tính chính xác, hệ quả, quyền, minh bạch và cơ sở áp dụng.

### Tình huống 5 — Dự án thử nghiệm được mở rộng

Một thử nghiệm gợi ý nội dung với dữ liệu tổng hợp và 100 hồ sơ thử nghiệm được chấp thuận trong phạm vi giới hạn. Nhóm sau đó chuyển sang phân tích lịch sử chi tiết của mọi học viên và chia sẻ kết quả với nhà cung cấp mới.

**Câu hỏi:** Có cần xem xét lại không?

**Gợi ý:** Có. Phạm vi người, độ chi tiết, người nhận và tác động khác với điều kiện thử nghiệm. Phê duyệt cũ không tự mở rộng; cần cập nhật data flow map, đánh giá điều kiện pháp lý, thông báo, lưu giữ, bảo vệ và PIA/DPIA nếu áp dụng.

## 14. Danh sách kiểm tra trước khi đổi mục đích

- [ ] Mục đích ban đầu và nội dung thông báo/căn cứ xử lý đã được xác định.
- [ ] Mục đích mới mô tả **kết quả, hành động và người chịu tác động** đủ cụ thể.
- [ ] Đã phân tích liên hệ với mục đích cũ và kỳ vọng trong bối cảnh thu thập.
- [ ] Đã xác định loại dữ liệu, độ nhạy cảm, dữ liệu suy diễn và khả năng liên kết với cá nhân.
- [ ] Đã đánh giá tác động có thể xảy ra, sai lệch, phân biệt đối xử hoặc quyết định tự động.
- [ ] Đã so sánh phương án ít dữ liệu hơn hoặc ít ảnh hưởng hơn.
- [ ] Đã xem xét cơ sở xử lý, nghĩa vụ minh bạch, đồng ý/lựa chọn và quyền theo luật áp dụng.
- [ ] Đã lập bản đồ nguồn → biến đổi → kết quả → hệ thống dùng → bên nhận/bản sao.
- [ ] Đã đánh giá nhà cung cấp, vai trò, điều kiện chia sẻ và nơi xử lý mới.
- [ ] Đã xác định quyền truy cập theo mục đích và hành động, không cấp quyền rộng mặc định.
- [ ] Đã cập nhật lịch giữ cho dữ liệu nguồn và dữ liệu mới; có đường đính chính, xóa/hạn chế phù hợp.
- [ ] Đã xem xét PIA/DPIA hoặc cập nhật đánh giá khi mức rủi ro thay đổi.
- [ ] Quyết định, người phê duyệt, điều kiện, bằng chứng và thời điểm rà soát lại được ghi nhận.
- [ ] Đã kiểm tra API, ETL, cấu hình, thông báo và quyền người dùng trước khi phát hành.
- [ ] Những mục đích chưa đủ điều kiện vẫn ở trạng thái chờ hoặc không được triển khai.

## 15. Ghi nhớ

**Giới hạn mục đích** yêu cầu dữ liệu cá nhân được xử lý cho những mục đích xác định và phù hợp với các điều kiện áp dụng. **Thay đổi mục đích** có thể xảy ra dù không có trường dữ liệu mới hoặc thay đổi mã nguồn đáng kể: chỉ cần người dùng dữ liệu, người nhận hoặc **hệ quả của việc sử dụng** thay đổi.

Khi xem xét lại, cần trả lời: **mục đích mới liên hệ thế nào với mục đích ban đầu; cá nhân có thể kỳ vọng điều gì; dữ liệu nhạy cảm hoặc suy diễn ra sao; hậu quả gì có thể xảy ra; biện pháp nào thực sự giảm rủi ro; căn cứ, minh bạch và các quyền nào áp dụng**.

Trong **SECURITY_DATA_PROTECTION_PRIVACY**, cách tiếp cận **Privacy by Design** là biến quyết định về mục đích thành phạm vi dữ liệu và kiểm soát cụ thể tại các hệ thống thu, lưu, xử lý, chia sẻ và xóa. **Mỗi lần mở rộng cách dùng dữ liệu cần một quyết định có bằng chứng trước khi xử lý, và một cơ chế kiểm tra để việc triển khai không vượt khỏi phạm vi đã được xem xét.**
