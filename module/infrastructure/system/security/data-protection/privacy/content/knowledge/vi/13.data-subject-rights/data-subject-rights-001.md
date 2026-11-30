# Quyền được biết và được cung cấp thông tin

Trong chương **Quyền của chủ thể dữ liệu** thuộc học phần **SECURITY_DATA_PROTECTION_PRIVACY**, một cá nhân chỉ có thể đưa ra lựa chọn có ý nghĩa hoặc thực hiện các quyền của mình nếu biết **dữ liệu nào đang được xử lý, vì mục đích gì, bởi ai, được chuyển cho những bên nào và mình có thể hỏi hoặc yêu cầu điều gì**.

Đó là lý do **quyền được biết và được cung cấp thông tin** là điểm xuất phát của quản trị quyền riêng tư. Nó không chỉ là một đoạn “chính sách quyền riêng tư” nằm ở cuối website: thông tin cần đúng với hoạt động xử lý thực tế, dễ tìm, dễ hiểu, đến được đúng người vào thời điểm phù hợp và có kênh giải đáp khi phát sinh yêu cầu.

Ví dụ, một học viên nhập email để tạo tài khoản. Nền tảng sau đó ghi tiến độ hoàn thành bài, tạo tỷ lệ hoàn thành, nhận danh sách lớp từ trường liên kết và sử dụng nhà cung cấp email để gửi thông báo. Nếu người học chỉ được nói “chúng tôi sử dụng email nhằm nâng cao trải nghiệm” thì họ chưa hiểu những luồng dữ liệu quan trọng. Nếu người học hỏi “dữ liệu về tôi đến từ đâu và được dùng để làm gì?”, câu trả lời cần có cơ sở từ các hệ thống đang vận hành, không thể chỉ sao chép một mẫu văn bản chung.

Bài học làm rõ **việc chủ động thông tin** và **việc cung cấp thông tin khi người có quyền yêu cầu**, phân biệt với quyền truy cập/cấp bản sao dữ liệu, đưa ra quy trình thực hiện và mô hình kiểm soát bằng **Privacy by Design**. Việc xác định chính xác điều kiện, thời điểm, phạm vi, ngoại lệ và thủ tục phải theo **pháp luật áp dụng tại bối cảnh cụ thể**; các ví dụ dưới đây là hướng dẫn học tập, không khẳng định một quy tắc pháp lý chung cho mọi quốc gia.

> **Nguyên tắc:** Quyền được biết chỉ có ý nghĩa khi người liên quan **nhận được thông tin trung thực, phù hợp, có thể hiểu và có thể hành động dựa trên đó**. Thông báo đẹp nhưng hệ thống xử lý khác với điều đã công bố là một khoảng trống cần sửa ở **hoạt động xử lý**, không chỉ sửa lời văn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **quyền được biết và được cung cấp thông tin** trong quản trị dữ liệu cá nhân.
2. Phân biệt **thông tin được cung cấp chủ động**, **thông tin theo yêu cầu**, **quyền truy cập dữ liệu cụ thể** và **quyền nhận bản sao/chuyển dữ liệu** khi áp dụng.
3. Nhận diện các nhóm thông tin cần xem xét: đơn vị xử lý, mục đích, loại dữ liệu, nguồn, phương thức, cơ sở/điều kiện xử lý, người nhận, lưu giữ, quyền, lựa chọn và kênh liên hệ.
4. Giải thích cách thực hiện minh bạch khi dữ liệu được thu **trực tiếp, gián tiếp, tự động hoặc được suy diễn**.
5. Thiết kế một quy trình tiếp nhận và xử lý yêu cầu thông tin có **xác minh phù hợp, phân quyền, theo dõi, phản hồi và kiểm soát tiết lộ dữ liệu của người khác**.
6. Sử dụng **data inventory, data flow map và data lineage** để tạo câu trả lời có căn cứ.
7. Nhận diện giới hạn, ngoại lệ và tình huống cần đánh giá riêng như trẻ em, đại diện, dữ liệu nhạy cảm, đối tác và quyết định tự động.
8. Xây dựng mẫu thông báo, mẫu phản hồi và checklist kiểm tra mức độ triển khai quyền trong một hệ thống.

## 2. Quyền được biết và được cung cấp thông tin là gì?

Ở mức thực hành, đây là quyền hoặc nhóm quyền giúp cá nhân được **thông tin về hoạt động xử lý dữ liệu cá nhân liên quan đến họ** theo cách và phạm vi pháp luật áp dụng quy định.

Hai hành động thường xuất hiện trong thực tế:

- **Chủ động cung cấp thông tin:** tổ chức giải thích việc xử lý dữ liệu qua thông báo quyền riêng tư, thông tin tại điểm thu thập, thông báo theo tính năng hoặc kênh phù hợp khác.
- **Cung cấp thông tin để đáp ứng một yêu cầu hợp lệ:** khi người có quyền hỏi về xử lý dữ liệu của mình, tổ chức xác minh phạm vi và cung cấp câu trả lời phù hợp với các quyền, nghĩa vụ và ngoại lệ áp dụng.

Có thể hình dung:

**Tổ chức biết rõ mình xử lý gì → diễn đạt công khai, kịp thời → người liên quan hiểu và hỏi thêm → tổ chức tra cứu có căn cứ → phản hồi an toàn, đủ phạm vi → ghi nhận và cải thiện hệ thống.**

### 2.1. Vì sao “được biết” không đồng nghĩa “đã đọc”?

Đăng một thông báo trên website không tự chứng minh mọi cá nhân đã đọc hoặc hiểu nó. Trong một số bối cảnh, luật có thể yêu cầu **thời điểm, kênh, cách trình bày hoặc nội dung cụ thể**. Cần đánh giá cách cá nhân thực sự có thể tiếp cận thông tin, đặc biệt khi:

- Dữ liệu được thu qua biểu mẫu bắt buộc.
- Tính năng mới theo dõi hoặc suy diễn thông tin.
- Dữ liệu do trường học hoặc đối tác cung cấp chứ không do cá nhân nhập.
- Người dùng chưa có tài khoản hoặc không thể truy cập kênh chính.
- Có trẻ em, người cần hỗ trợ tiếp cận hoặc người đại diện hợp lệ.

Không nên đánh đồng **đăng lên trang** với **thực hiện đầy đủ mọi nghĩa vụ thông báo**.

### 2.2. Quyền được biết không phải quyền phủ quyết mọi xử lý

Quyền thông tin giúp cá nhân hiểu và thực hiện lựa chọn/quyền phù hợp; nó không tự đồng nghĩa với quyền yêu cầu dừng mọi hoạt động xử lý bất kể căn cứ và nghĩa vụ khác. Một số hoạt động có thể được xử lý theo điều kiện không dựa vào consent; một số yêu cầu có thể có ngoại lệ theo pháp luật.

Tuy nhiên, **thiếu quyền từ chối một hoạt động trong hoàn cảnh nhất định không phải lý do để giấu mục đích hoặc không giải thích cách dùng dữ liệu** khi nghĩa vụ thông tin áp dụng.

## 3. Phân biệt các quyền và cơ chế gần nhau

Các hệ thống có thể gọi mọi yêu cầu về dữ liệu là “DSAR” hoặc “yêu cầu quyền chủ thể”, nhưng việc phân loại rõ giúp phản hồi đúng.

| Cơ chế/quyền | Câu hỏi người dùng có thể đặt | Đầu ra đặc trưng | Điểm cần phân biệt |
| --- | --- | --- | --- |
| **Được biết/được thông tin** | “Ứng dụng dùng dữ liệu của tôi để làm gì?” | Giải thích hoạt động xử lý, mục đích, nguồn, bên nhận, quyền và thông tin liên quan. | Không nhất thiết là xuất toàn bộ bản ghi dữ liệu cá nhân. |
| **Tiếp cận dữ liệu** | “Hệ thống hiện có những thông tin nào về tôi?” | Thông tin về xử lý và/hoặc dữ liệu cá nhân theo phạm vi quyền áp dụng. | Cần kiểm tra danh tính, phạm vi, ngoại lệ và dữ liệu của người khác. |
| **Nhận bản sao/chuyển dữ liệu** | “Cho tôi tập dữ liệu theo hình thức có thể dùng được.” | Bản sao hoặc gói dữ liệu theo định dạng và điều kiện được yêu cầu. | Phạm vi và định dạng phụ thuộc quyền cụ thể; không mặc nhiên giống thông báo chung. |
| **Đính chính** | “Trạng thái hoàn thành bài của tôi bị sai.” | Sửa, bổ sung hoặc xử lý yêu cầu về tính chính xác. | Cần kiểm tra nguồn và dữ liệu phái sinh. |
| **Xóa/hạn chế xử lý** | “Tôi muốn dữ liệu không còn bị dùng cho mục đích này.” | Quyết định và hành động theo quyền, căn cứ và ngoại lệ áp dụng. | Không phải luôn xóa tức thì mọi bản sao. |
| **Phản đối/rút consent** | “Tôi không muốn tiếp tục nhận bản tin.” | Cập nhật trạng thái lựa chọn và điều khiển luồng xử lý liên quan. | Không đồng nghĩa tự động xóa mọi dữ liệu nghiệp vụ. |
| **Thông báo sự cố** | “Dữ liệu có bị xâm phạm và tôi cần làm gì?” | Thông tin về sự cố theo nghĩa vụ áp dụng. | Có quy trình, điều kiện và thời điểm riêng; không thay thế thông báo xử lý thường xuyên. |

**Chú ý thuật ngữ:** một số khung pháp lý nhóm quyền được biết, được cung cấp thông tin và tiếp cận theo cách khác nhau. Khi xây dựng quy trình, cần lập bảng ánh xạ tới **quy định áp dụng**, không tự suy rằng tên gọi ở hai quốc gia có cùng phạm vi.

## 4. Những thông tin cần xem xét để người dùng thực sự hiểu

Không nên soạn thông báo từ những câu mẫu quá chung. Cần căn cứ hoạt động thực tế để xác định nhóm thông tin cần truyền đạt và mức chi tiết.

### 4.1. Ai xử lý và ai chịu trách nhiệm?

Cần giúp người dùng tìm được tổ chức hoặc các tổ chức chịu trách nhiệm cho mục đích đang xét, cùng kênh liên hệ thích hợp. Có thể cần thông tin về đại diện hoặc đầu mối bảo vệ dữ liệu tùy nghĩa vụ.

**Tránh:** “Ứng dụng học tập của chúng tôi xử lý dữ liệu” nhưng không có thông tin tổ chức, người liên hệ hoặc kênh thực hiện quyền.

**Tốt hơn:** nêu tên tổ chức đã được xác minh, vai trò liên quan và kênh có người thật phụ trách; không tự tạo một địa chỉ email không tồn tại.

### 4.2. Dữ liệu gì được thu hoặc tạo?

Dữ liệu phải được mô tả ở mức nhóm dễ hiểu, bao gồm:

- **Người dùng tự cung cấp:** tên, email, câu trả lời, nội dung gửi hỗ trợ.
- **Được quan sát/tự động ghi nhận:** phiên đăng nhập, trạng thái bài học, sự kiện sử dụng theo phạm vi thực tế.
- **Nhận từ nguồn khác:** thông tin lớp học từ trường hoặc kết quả xác thực từ nhà cung cấp.
- **Tính toán:** tỷ lệ hoàn thành, tổng số bài, kỳ học.
- **Suy diễn/lập hồ sơ:** nhãn “có thể cần hỗ trợ” hoặc điểm gợi ý được tính từ dữ liệu khác.
- **Vận hành/bảo mật:** thông tin cần thiết để phát hiện lỗi hoặc truy cập trái phép.

Không nên ghi “chỉ xử lý dữ liệu bạn nhập” nếu hệ thống còn thu SDK, sự kiện hoặc dữ liệu suy diễn gắn với người.

### 4.3. Vì sao và theo điều kiện nào?

Mục đích nên đủ cụ thể để giải thích **dữ liệu được dùng vào kết quả gì**:

- Tạo tài khoản, xác thực, cấp quyền học.
- Ghi tiến độ và cấp chứng chỉ.
- Hỗ trợ người học và giải quyết yêu cầu.
- Bảo vệ tài khoản và hệ thống.
- Gửi bản tin tùy chọn.
- Gợi ý học liệu hoặc phân tích theo phạm vi và điều kiện đã được đánh giá.

Cơ sở xử lý hoặc điều kiện áp dụng **phải được xác định cho từng hoạt động** theo pháp luật. Không nên mặc định tất cả mục đích đều dựa trên consent, cũng không dùng một câu “nhằm cải thiện dịch vụ” để bao trùm quảng cáo, chia sẻ cho đối tác và chấm điểm cá nhân.

### 4.4. Nguồn dữ liệu và cách xử lý

Một người có thể biết mình đã nhập email nhưng không biết dữ liệu tiến độ được gửi từ trường liên kết hay hệ thống tạo nhãn dự đoán. Cần diễn đạt **nguồn trực tiếp/gián tiếp**, phương thức xử lý quan trọng và kết quả mới nếu liên quan.

Không nhất thiết mô tả từng dòng mã hoặc công khai bí mật bảo mật; điều cần là người dùng hiểu **bản chất, mục đích và hậu quả chính của việc xử lý**.

### 4.5. Ai nhận và dữ liệu đi đâu?

Phân biệt:

- Bộ phận nội bộ được phân quyền theo nhiệm vụ.
- Nhà cung cấp xử lý hoặc lưu trữ để cung cấp dịch vụ.
- Tổ chức khác nhận dữ liệu cho mục đích được xác định.
- Người hướng dẫn, trường liên kết hoặc người được ủy quyền khi có phạm vi phù hợp.
- Cơ quan có thẩm quyền trong trường hợp hợp lệ.

Thông tin về người nhận, vùng xử lý và chuyển giao cần được xác minh từ **data flow map, cấu hình tích hợp và hợp đồng**, rồi mô tả theo nghĩa vụ áp dụng. Không tự khẳng định “không bao giờ chia sẻ” khi đang dùng một nhà cung cấp email hoặc phân tích ngoài tổ chức.

### 4.6. Bao lâu và khi nào xóa?

Một người cần hiểu thời hạn hoặc tiêu chí lưu giữ theo mục đích: dữ liệu tài khoản, tiến độ, log, kết quả suy diễn, bản xuất, sao lưu và thông tin về yêu cầu quyền có thể có lịch giữ khác nhau.

Đừng viết “lưu vĩnh viễn cho đến khi không cần” nếu không xác định được nhu cầu. Cũng không hứa “xóa ngay mọi bản sao” khi có nghĩa vụ giữ hoặc cơ chế phục hồi riêng chưa được kiểm chứng.

### 4.7. Quyền, lựa chọn và nơi liên hệ

Cần nêu các quyền và cơ chế lựa chọn **có thể áp dụng**; hướng dẫn kênh yêu cầu, cách xác minh phù hợp và cách nhận phản hồi. Nếu xử lý dựa trên consent, cần giải thích cách thay đổi hoặc rút lại khi quyền này áp dụng.

Khi pháp luật yêu cầu, có thể cần thông tin về kênh khiếu nại hoặc cơ quan có thẩm quyền. Không đưa một tên cơ quan hoặc thời hạn pháp lý theo suy đoán.

### 4.8. Hệ quả đáng kể và các điều kiện đặc biệt

Khi dữ liệu được dùng để lập hồ sơ, suy diễn thuộc tính nhạy cảm hoặc đưa ra quyết định tự động có hậu quả đáng kể, cần đánh giá mức thông tin và quyền bổ sung theo pháp luật, đồng thời giải thích đúng **mục đích, dữ liệu đầu vào và hệ quả có ý nghĩa đối với cá nhân**.

### 4.9. Bảng tóm tắt các nhóm thông tin

| Nhóm thông tin | Câu hỏi người dùng muốn được giải đáp | Nguồn kiểm chứng trong tổ chức |
| --- | --- | --- |
| Tổ chức và liên hệ | “Ai chịu trách nhiệm? Tôi hỏi ai?” | Chủ sở hữu xử lý, danh bạ đầu mối chính thức. |
| Loại dữ liệu | “Bạn biết những gì về tôi?” | Data inventory, schema, danh mục trường. |
| Nguồn dữ liệu | “Thông tin này từ đâu?” | Biểu mẫu, API đối tác, lineage, nguồn sự kiện. |
| Mục đích/điều kiện | “Tại sao xử lý? Trên cơ sở nào?” | Hồ sơ mục đích và đánh giá điều kiện xử lý. |
| Phương thức/suy diễn | “Dữ liệu có bị kết hợp hoặc dự đoán không?” | Pipeline, mô hình, tài liệu nghiệp vụ và QA. |
| Bên nhận | “Ai khác được tiếp cận?” | Data flow map, danh mục tích hợp, hợp đồng. |
| Vị trí/chuyển giao | “Dữ liệu được xử lý ở đâu?” | Cấu hình hạ tầng, nhà cung cấp, đánh giá chuyển giao. |
| Lưu giữ/xóa | “Bạn giữ bao lâu? Khi nào xóa?” | Lịch giữ, lifecycle policy, hệ thống sao lưu. |
| Quyền và lựa chọn | “Tôi có thể làm gì?” | Quy trình quyền, consent/preference management. |
| Thay đổi | “Khi xử lý thay đổi tôi biết cách nào?” | Quản lý phiên bản notice và quy trình phát hành. |

**Danh sách này là khung rà soát**, không phải khẳng định mọi quốc gia yêu cầu các mục giống nhau trong mọi trường hợp.

## 5. Cung cấp thông tin chủ động: đúng điểm, đúng lúc

### 5.1. Thông báo nhiều lớp

Một phương án thiết kế thường hữu ích:

1. **Thông báo ngắn tại điểm thu hoặc dùng tính năng:** giải thích mục đích và dữ liệu quan trọng liên quan.
2. **Bản giải thích đầy đủ dễ tìm:** những nhóm thông tin cần thiết và kênh thực hiện quyền.
3. **Chi tiết chuyên biệt:** cookie/SDK, đối tác, dữ liệu suy diễn hoặc các nhóm đối tượng khi cần.
4. **Thông tin cập nhật:** mục đích mới, thay đổi đáng kể, phiên bản và ngày hiệu lực theo điều kiện áp dụng.

Ví dụ, dưới trường email:

> “Chúng tôi dùng email để tạo tài khoản và gửi thông báo phục vụ việc học theo phạm vi đã được đánh giá. Bạn có thể xem thông tin về dữ liệu được dùng và các quyền của mình tại Thông báo quyền riêng tư.”

Đây là **câu minh họa**. Nếu email thực tế cũng được dùng cho quảng cáo hoặc chia sẻ bên ngoài, phải giải thích đúng và đáp ứng các điều kiện riêng; không sao chép câu trên như tuyên bố đầy đủ.

### 5.2. Khi dữ liệu được thu trực tiếp

Điểm thu thập là thời cơ tốt để giải thích **dữ liệu nào cần, dữ liệu nào tùy chọn, mục đích nào và hậu quả khi không cung cấp**. Những yêu cầu cụ thể về thời điểm và hình thức thông báo phải theo quy định áp dụng.

Không nên chỉ cho người dùng xem thông báo sau khi biểu mẫu đã gửi dữ liệu.

### 5.3. Khi dữ liệu được thu gián tiếp

Một trường học có thể chuyển danh sách học viên cho nền tảng trước khi học viên đăng nhập lần đầu. Trong trường hợp này, tổ chức cần đánh giá:

- Ai quyết định mục đích và ai có nghĩa vụ thông báo?
- Cá nhân có thể nhận được thông tin bằng kênh nào?
- Có cần nêu rõ nguồn hoặc nhóm nguồn dữ liệu không?
- Thời điểm thông báo và ngoại lệ được pháp luật quy định thế nào?
- Dữ liệu có được dùng cho mục đích khác với mục đích thu ban đầu không?

**Không giả định** chỉ cần một trang footer công khai là đã đáp ứng mọi nghĩa vụ, hoặc trường đã thông báo thì nền tảng không còn trách nhiệm nào.

### 5.4. Khi mục đích thay đổi

Nếu nền tảng chuyển từ ghi tiến độ sang tạo điểm dự đoán để xếp hạng học viên, không đủ để âm thầm thêm một dòng vào notice. Cần đánh giá mục đích mới, tính cần thiết, căn cứ, sự phù hợp, hậu quả, quyền và lựa chọn trước khi triển khai.

Thông báo cần được cập nhật/truyền đạt theo điều kiện áp dụng, nhưng **bản notice mới không tự tạo consent hoặc hợp thức hóa mục đích mới**.

## 6. Minh bạch với dữ liệu được tạo và suy diễn

Người dùng thường biết dữ liệu họ đã gõ nhưng khó nhìn thấy dữ liệu **hệ thống tự tạo**. Đây là khoảng trống quan trọng đối với quyền được biết.

### 6.1. Tính toán khác suy diễn như thế nào?

**Tính toán trực tiếp:** từ 8 bài hoàn thành trên tổng 10 bài tạo ra tỷ lệ 80%. Kết quả vẫn có thể là dữ liệu cá nhân nếu gắn với học viên.

**Suy diễn:** từ tần suất học, thời gian làm bài và điểm số, mô hình dự đoán “khả năng cần hỗ trợ”. Đây là kết quả có độ không chắc chắn, có thể sai và có thể ảnh hưởng cách đối xử với người học.

### 6.2. Cần giải thích gì?

- Dữ liệu đầu vào thuộc những loại nào và từ nguồn nào.
- Mục đích tạo kết quả và ai sẽ sử dụng.
- Có chia sẻ kết quả cho người hướng dẫn hoặc đối tác không.
- Hệ quả có thể xảy ra, nhất là nếu dùng để hạn chế quyền lợi.
- Dữ liệu được giữ đến lúc nào, cập nhật ra sao.
- Quyền hoặc cơ chế xem xét, khiếu nại, đính chính dữ liệu nguồn trong phạm vi áp dụng.

Không phải lúc nào người dùng cũng có quyền nhận toàn bộ mã mô hình, tham số hoặc bí mật thương mại. Mức thông tin phải cân đối nghĩa vụ minh bạch, quyền và những hạn chế hợp lệ theo luật áp dụng.

### 6.3. Tránh biến đánh giá suy diễn thành sự thật chắc chắn

Không nên nói “chúng tôi xác định bạn thiếu động lực học” khi đó chỉ là một điểm dự đoán không chắc chắn. Câu giải thích nên nêu đúng bản chất: “hệ thống có thể đề xuất hỗ trợ dựa trên một số dấu hiệu học tập”.

Nếu kết quả dùng để ra quyết định quan trọng, phải đánh giá thêm tính chính xác, công bằng, giải thích và điều kiện pháp lý trước khi thực hiện.

## 7. Quyền thông tin liên hệ thế nào với consent và quyền lựa chọn?

**Thông báo** và **consent** là hai việc khác nhau.

Thông báo: tổ chức giải thích một hoạt động xử lý.

Consent: trong trường hợp consent là căn cứ phù hợp, người có thẩm quyền thể hiện lựa chọn cho một phạm vi/mục đích cụ thể với các điều kiện áp dụng.

Ví dụ:

- Người học cần biết dữ liệu tiến độ được xử lý để hiển thị khóa học, kể cả khi hoạt động dựa trên cơ sở không phải consent theo luật áp dụng.
- Người học có thể được lựa chọn nhận bản tin tiếp thị nếu điều kiện tương ứng áp dụng.
- Đồng ý nhận bản tin **không tự đồng ý** cho chia sẻ tiến độ với nhà tuyển dụng.
- Rút lại đồng ý cho mục đích tiếp thị không tự xóa dữ liệu tiến độ phải giữ hợp lệ cho mục đích khác.

**Không dùng nút “Tôi đã đọc” làm bằng chứng đã đồng ý với mọi hoạt động.** Ngược lại, có bằng chứng consent cũng chưa chắc đã cung cấp thông tin đầy đủ, dễ hiểu và kịp thời.

## 8. Cung cấp thông tin theo yêu cầu: phân loại trước khi trả lời

Một người gửi thông điệp: “Tôi muốn biết các bạn đang làm gì với thông tin của tôi”. Đó có thể là yêu cầu giải thích chung, yêu cầu tiếp cận dữ liệu cá nhân hoặc yêu cầu một quyền cụ thể tùy nội dung và luật áp dụng.

### 8.1. Bộ câu hỏi phân loại

1. Người yêu cầu muốn **giải thích chung** hay muốn biết dữ liệu **cụ thể của chính họ**?
2. Họ có yêu cầu bản sao, định dạng xuất hoặc lịch sử xử lý không?
3. Yêu cầu có liên quan đến nhiều mục đích/hệ thống hoặc khoảng thời gian cụ thể không?
4. Người yêu cầu là chủ thể dữ liệu, người đại diện, hay người khác?
5. Phạm vi luật áp dụng, thời hạn và ngoại lệ cần đánh giá là gì?
6. Có thông tin của người thứ ba hoặc hệ thống nhạy cảm cần bảo vệ không?
7. Có vấn đề cần khẩn cấp chuyển sang xử lý sự cố hoặc quyền khác không?

**Đừng bắt người dùng phải biết thuật ngữ pháp lý chính xác.** Một câu hỏi đời thường vẫn có thể là yêu cầu quyền; nhóm tiếp nhận cần hướng dẫn và phân loại theo nội dung thực.

### 8.2. Phản hồi chung và phản hồi cá nhân khác nhau

| Trường hợp | Ví dụ | Cách tiếp cận |
| --- | --- | --- |
| Hỏi chung về sản phẩm | “Ứng dụng có ghi vị trí không?” | Cung cấp mô tả hoạt động đã kiểm chứng và notice phù hợp; không tiết lộ tài khoản của ai. |
| Hỏi về dữ liệu của mình | “Tài khoản tôi có bị gắn nhãn dự đoán không?” | Xem đây có phải yêu cầu tiếp cận/thông tin theo quyền áp dụng, kiểm tra danh tính và phạm vi. |
| Hỏi về dữ liệu người khác | “Cho tôi tiến độ học của bạn cùng lớp.” | Không tiết lộ chỉ vì người hỏi có tài khoản; cần thẩm quyền và căn cứ. |
| Yêu cầu đại diện | “Tôi là phụ huynh muốn biết dữ liệu của con.” | Đánh giá quyền đại diện, độ tuổi, phạm vi và lợi ích của người liên quan. |
| Hỏi khi có sự cố | “Email của tôi có bị lộ không?” | Kiểm tra sự kiện và chuyển quy trình sự cố/thông báo phù hợp; không suy đoán. |

## 9. Quy trình xử lý một yêu cầu thông tin có thể kiểm chứng

Một quy trình thực hành có thể chia thành tám bước.

### Bước 1 — Tiếp nhận qua kênh phù hợp

Cung cấp điểm liên hệ dễ tìm: cổng tài khoản, email chính thức, biểu mẫu hoặc kênh khác theo luật áp dụng. Ghi mã yêu cầu, thời điểm nhận, kênh và nội dung tối thiểu.

Nếu người dùng hỏi qua kênh hỗ trợ thông thường, đội hỗ trợ cần biết cách **chuyển yêu cầu quyền** mà không để mất hoặc bỏ qua.

### Bước 2 — Xác định phạm vi quyền và thời hạn

Xem yêu cầu thuộc nhóm thông tin, tiếp cận, bản sao hay quyền khác; đối chiếu quy định áp dụng về phạm vi, ngoại lệ, thời hạn, cách phản hồi và trường hợp cần làm rõ.

**Không tự đặt một thời hạn cố định cho mọi quốc gia hoặc mọi loại yêu cầu.** Hệ thống có thể thiết lập mốc nội bộ ngắn hơn nghĩa vụ pháp lý để quản lý, nhưng phải đánh dấu rõ đây là mục tiêu vận hành.

### Bước 3 — Xác minh đúng mức

Nếu chỉ cung cấp thông tin công khai, không cần bắt người hỏi gửi giấy tờ. Nếu phản hồi sẽ tiết lộ dữ liệu của tài khoản cá nhân, cần kiểm tra danh tính và thẩm quyền phù hợp với rủi ro.

Ưu tiên cơ chế sẵn có như **phiên đăng nhập đã xác thực** hoặc cách xác minh tương xứng, thay vì mặc định yêu cầu ảnh giấy tờ tùy thân, sinh trắc học hay nhiều dữ liệu nhạy cảm.

### Bước 4 — Tìm nguồn sự thật

Tra các hồ sơ đã kiểm chứng: data inventory, data flow map, hệ thống nguồn, mục đích được duyệt, bản thông báo có hiệu lực, danh sách bên nhận, lịch giữ và các kết quả phái sinh.

Nếu có thông tin chưa xác minh, ghi nhận khoảng trống và người chịu trách nhiệm. **Không điền suy đoán** vào câu trả lời cho cá nhân như thể là sự thật.

### Bước 5 — Xác định phần cần cung cấp và bảo vệ người thứ ba

Xác định nội dung thuộc phạm vi quyền, cách trình bày và ngoại lệ theo luật áp dụng. Kiểm tra dữ liệu của người khác, thông tin nhạy cảm về an toàn hệ thống, bí mật hợp lệ và quyền của người liên quan.

Nếu cần ẩn, tách hoặc giải thích một phần, phải có quyết định được quản trị; không dùng câu “vì bảo mật nên không thể nói gì” để từ chối toàn bộ thông tin khi có phần có thể cung cấp hợp lệ.

### Bước 6 — Soạn phản hồi rõ ràng

Trả lời câu hỏi người dùng thực sự đặt, bằng ngôn ngữ phù hợp. Nên phân biệt:

- Những hoạt động đang được thực hiện.
- Dữ liệu và nguồn nào liên quan.
- Mục đích, người nhận và thời hạn/tiêu chí giữ.
- Dữ liệu hoặc kết quả tạo ra nếu thuộc phạm vi cần cung cấp.
- Quyền và kênh xử lý tiếp theo.
- Phần nào chưa thể cung cấp, theo quyết định và căn cứ áp dụng nếu cần.

### Bước 7 — Gửi qua kênh an toàn và đúng người

Không gửi một tệp chứa toàn bộ hồ sơ cá nhân đến địa chỉ email chưa xác minh. Cân nhắc cổng đăng nhập, liên kết có thời hạn, quyền truy cập giới hạn, mã hóa hoặc phương án an toàn phù hợp với nội dung.

Cần phòng trường hợp **gửi nhầm người nhận** khi xử lý nhiều yêu cầu cùng lúc.

### Bước 8 — Đóng yêu cầu và học từ khoảng trống

Ghi trạng thái, mốc xử lý, quyết định, bằng chứng tối thiểu và phản hồi; quản lý thời hạn lưu hồ sơ. Nếu nhiều người liên tục hỏi “tại sao hệ thống biết điều này?”, có thể notice đang thiếu hoặc dữ liệu đang được xử lý ngoài kỳ vọng; cần chuyển thành thay đổi thiết kế.

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu thông tin"] --> B["Tiếp nhận và phân loại"]
    B --> C["Xác định quyền, phạm vi, thời hạn theo luật áp dụng"]
    C --> D{"Có tiết lộ dữ liệu gắn với tài khoản?"}
    D -- "Có" --> E["Xác minh danh tính và thẩm quyền tương xứng"]
    D -- "Không" --> F["Đối chiếu thông tin công khai đã kiểm chứng"]
    E --> G["Tra nguồn, luồng dữ liệu, mục đích và hệ thống liên quan"]
    F --> G
    G --> H["Kiểm tra phạm vi, quyền người khác và ngoại lệ"]
    H --> I["Soạn câu trả lời dễ hiểu"]
    I --> J["Gửi đúng người bằng kênh phù hợp"]
    J --> K["Ghi nhận tối thiểu và cải thiện notice/quy trình"]
~~~

Sơ đồ không ấn định kết luận pháp lý; mỗi bước cần được cấu hình theo luật và tổ chức thực tế.

## 10. Xác minh danh tính mà vẫn tối thiểu hóa dữ liệu

### 10.1. Hai rủi ro đối nghịch

**Xác minh quá ít** có thể làm lộ dữ liệu cá nhân cho kẻ mạo danh. **Xác minh quá nhiều** lại thu thêm giấy tờ và dữ liệu nhạy cảm không cần thiết.

Ví dụ, một người đăng nhập tài khoản và yêu cầu mô tả các mục đích xử lý có thể đã đủ cơ sở xác thực cho một số thông tin; nhưng yêu cầu gửi toàn bộ hồ sơ nhạy cảm đến email mới thay đổi có thể cần kiểm tra bổ sung theo mức rủi ro.

### 10.2. Nguyên tắc thiết kế

- Bắt đầu từ **mức bảo đảm hiện có** thay vì yêu cầu giấy tờ mặc định.
- Chỉ hỏi thêm thông tin khi thật cần cho loại phản hồi hoặc phạm vi yêu cầu.
- Không thu mật khẩu, mã OTP qua nhân viên hỗ trợ hoặc bằng các kênh không thích hợp.
- Đảm bảo người yêu cầu có thể sử dụng phương án thay thế khi không có ứng dụng hoặc khả năng tiếp cận đặc biệt.
- Xác minh thẩm quyền đại diện **theo phạm vi và thời điểm**, không suy từ quan hệ gia đình hoặc việc biết thông tin tài khoản.
- Có lịch xóa/hạn chế truy cập đối với bằng chứng xác minh đã hoàn thành mục đích.

### 10.3. Người đại diện và trẻ em

Một phụ huynh có thể có những quyền và trách nhiệm nhất định trong hoàn cảnh cụ thể, nhưng việc đã thanh toán học phí **không tự cho quyền nhận toàn bộ nhật ký học tập, dữ liệu tư vấn hay hồ sơ suy diễn** của người học.

Cần xem tuổi, năng lực, quyền đại diện, phạm vi ủy quyền, luật áp dụng và lợi ích của chủ thể. Đối với trẻ em, thông tin nên có phiên bản ngôn ngữ dễ hiểu và kênh phù hợp, không chỉ văn bản pháp lý dài dành cho người lớn.

## 11. Từ data inventory đến câu trả lời đáng tin cậy

Không thể trả lời tốt nếu nhóm hỗ trợ chỉ biết nội dung website mà không biết hệ thống ghi những gì.

### 11.1. Danh mục dữ liệu

Data inventory nên ghi:

- Loại dữ liệu; nhóm chủ thể và nguồn.
- Mục đích được xác định và người chịu trách nhiệm.
- Kho dữ liệu, thời hạn giữ, quyền truy cập.
- Trạng thái tự thu, nhập từ nguồn khác hay được suy diễn.
- Người nhận và hệ thống phụ thuộc.
- Cách xem xét, sửa, hạn chế hoặc xóa khi quyền áp dụng.

### 11.2. Data flow map

Bản đồ luồng cho thấy dữ liệu đi từ trình duyệt qua API vào kho, rồi sang job phân tích, dashboard, log, backup hoặc nhà cung cấp. Nó giúp đánh giá **thông tin về người nhận, nơi xử lý và các bản sao**.

### 11.3. Data lineage

Nếu một kết quả được tạo từ sự kiện gốc, lineage cho phép xác định nguồn nào đã được dùng và tác động khi dữ liệu nguồn bị sửa. Nhờ đó, phản hồi về “điểm hỗ trợ được tạo từ những nhóm dữ liệu nào?” có thể dựa trên cấu trúc thực tế.

### 11.4. Bảng truy vết mẫu

| Câu hỏi của học viên | Hệ thống cần kiểm tra | Thông tin có thể xác minh |
| --- | --- | --- |
| “Tại sao các bạn có email tôi?” | Biểu mẫu đăng ký hoặc nguồn danh sách lớp. | Nguồn, mục đích, điều kiện và mốc liên quan. |
| “Ai xem được tiến độ của tôi?” | Quy tắc phân quyền, cổng báo cáo. | Nhóm người được phép và phạm vi lớp/khóa. |
| “Có hồ sơ dự đoán về tôi không?” | Job suy diễn, feature store, dịch vụ gợi ý. | Loại kết quả, mục đích, nơi dùng và quyền áp dụng. |
| “Dữ liệu có gửi cho bên ngoài không?” | Tích hợp email, phân tích, hợp đồng. | Nhóm bên nhận và loại dữ liệu theo luồng. |
| “Các bạn giữ thông tin bao lâu?” | Lịch giữ và cấu hình kho. | Thời hạn hoặc tiêu chí, ngoại lệ đã đánh giá. |
| “Rút đồng ý rồi sao vẫn có dữ liệu?” | Trạng thái lựa chọn, luồng nguồn, bản sao. | Hoạt động nào đã dừng, dữ liệu nào còn trên cơ sở khác hợp lệ. |

**Không phải mọi dữ liệu trong mỗi kho đều phải cung cấp trực tiếp trong mọi yêu cầu**. Phạm vi quyền và ngoại lệ cần được xác định; bảng này là công cụ tìm chứng cứ.

## 12. Ví dụ kỹ thuật: đăng ký và tiến độ học tập

### 12.1. Mô hình luồng minh họa

~~~mermaid
flowchart LR
    U["Học viên"] -->|"Dữ liệu đăng ký"| WEB["Web/mobile"]
    S["Trường liên kết"] -->|"Danh sách lớp nếu có"| IMPORT["Điểm nhận dữ liệu"]
    WEB --> API["API học tập"]
    IMPORT --> API
    API --> ACC[("Kho tài khoản")]
    API --> PROG[("Kho tiến độ")]
    PROG --> JOB["Tính tỷ lệ và gợi ý được đánh giá"]
    JOB --> WH[("Kho báo cáo/kết quả")]
    API --> LOG[("Log vận hành tối thiểu")]
    API --> MAIL["Dịch vụ email ngoài tổ chức"]
    WH --> VIEW["Cổng người hướng dẫn theo quyền"]
    U --> RIGHT["Cổng yêu cầu thông tin"]
    RIGHT --> SERVICE["Nhóm xử lý quyền"]
    SERVICE --> ACC
    SERVICE --> PROG
    SERVICE --> WH
~~~

Đây là **kiến trúc giả định**. Khi viết notice và xây quy trình thật, phải kiểm tra các nút có thực sự tồn tại, nhận những trường gì, bên nào quyết định mục đích và có sao lưu/bản xuất nào bị bỏ qua không.

### 12.2. Một bảng thông tin dành cho người học

| Hoạt động | Dữ liệu | Mục đích | Bên xem/nhận | Điều kiện và quyền cần giải thích |
| --- | --- | --- | --- | --- |
| Tạo tài khoản | Email và mã tài khoản. | Xác thực, quản lý tài khoản. | Dịch vụ tài khoản, hỗ trợ đúng quyền. | Cơ sở xử lý, kênh liên hệ, lịch giữ. |
| Ghi tiến độ | Mã bài, trạng thái, mốc thời gian cần thiết. | Hiển thị tiến độ và xét chứng chỉ. | Học viên; người hướng dẫn theo phân quyền nếu phù hợp. | Quyền xem/sửa, dữ liệu tính toán. |
| Tính tỷ lệ | Số bài hoàn thành và kết quả tỷ lệ. | Tổng hợp tiến độ. | Kho báo cáo và giao diện được phép. | Đây là dữ liệu tạo từ nguồn; cần kiểm tra cập nhật khi nguồn sai. |
| Gửi email | Địa chỉ và nội dung tối thiểu. | Thông báo được đánh giá. | Nhà cung cấp gửi email. | Mục đích, người nhận, lưu giữ và lựa chọn nếu có. |
| Gợi ý cá nhân | Dữ liệu học tập cần thiết và kết quả suy diễn. | Đề xuất học liệu/hỗ trợ nếu triển khai. | Hệ thống gợi ý, người được phân quyền. | Cơ sở/điều kiện, độ tin cậy, hậu quả và quyền. |
| Bảo mật | Sự kiện vận hành đã giới hạn. | Phát hiện lỗi và lạm dụng. | Nhóm bảo mật/vận hành liên quan. | Dữ liệu thu tối thiểu, thời hạn, bảo vệ. |

Nội dung phải được **điều chỉnh theo hệ thống và luật thực tế**; bảng không tự xác định cơ sở hoặc thời hạn.

### 12.3. Trường hợp hỏi về nhãn suy diễn

Một học viên nói: “Tại sao tôi được hệ thống đề nghị liên hệ cố vấn? Các bạn có đánh giá tôi là người học yếu không?”

Một câu trả lời tốt phải trước hết xác minh sự kiện: có hệ thống gợi ý không, nhãn được tính từ dữ liệu nào, có được lưu hay chỉ tính tạm, ai nhận kết quả và chức năng có hậu quả gì. Khi trả lời, không biến dự đoán thành sự thật, không công bố dữ liệu của học viên khác và giải thích những quyền/cơ chế liên quan.

Nếu nhóm nhận ra hệ thống đã dùng một nhãn chưa có mục đích hoặc chưa được thông báo phù hợp, cần **đánh giá và sửa chính hoạt động**, không chỉ nghĩ ra lời giải thích để hợp thức hóa.

## 13. Thiết kế kỹ thuật để hỗ trợ quyền thông tin

Một hệ thống có thể triển khai **catalog nguồn sự thật và các mẫu phản hồi có kiểm soát** thay vì yêu cầu mỗi nhân viên tự diễn giải từ đầu.

### 13.1. Metadata theo hoạt động xử lý

~~~yaml
processing_activity:
  id: learner_progress
  title_vi: "Theo dõi tiến độ học tập"
  subject_categories:
    - learner
  data_categories:
    - learner_internal_id
    - lesson_id
    - completion_status
    - required_completion_time
    - derived_progress_summary
  sources:
    - authenticated_learning_application
    - verified_school_import_if_applicable
  purpose: display_progress_and_support_certificate_eligibility
  legal_basis_review: approved_basis_reference_required
  data_recipients:
    - learner
    - authorized_instructor_with_scoped_access
  retention: approved_retention_reference_required
  rights_information:
    contact_channel: verified_privacy_request_channel
    identity_assurance: risk_based
    correction_dependency: review_derived_progress
  owner: assigned_learning_product_owner
  last_verified_at: null
  verification_status: pending
~~~

Mẫu trên nhằm mô tả **các trường metadata nên quản lý**, không phải hồ sơ thực tế đã phê duyệt. Những giá trị pending hoặc required phải được người có trách nhiệm xác minh. Không nên tự tạo căn cứ xử lý hoặc thời hạn lưu để điền đủ mẫu.

### 13.2. Mẫu bản ghi yêu cầu

~~~yaml
rights_request:
  request_id: DSR-00042
  category: information_request
  received_at: "2026-11-30T02:00:00Z"
  channel: authenticated_portal
  subject_reference: learner_internal_reference
  requester_role: data_subject
  identity_verification:
    required_level: determine_from_disclosure_risk
    status: pending_or_verified
  scope:
    processing_activities:
      - learner_progress
      - account_management
  applicable_law_review: required
  owner: assigned_rights_team
  status: received
  evidence_references: []
  response_delivery:
    method: determine_safe_channel
    completed_at: null
  retention_ref: approved_rights_case_schedule
~~~

Đây là bản ghi **minh họa**. Trong thực tế, trạng thái xác minh phải rõ; không cấp quyền truy cập dữ liệu cá nhân dựa trên cấu hình “pending”.

### 13.3. Kiểm tra truy cập khi tạo phản hồi

~~~text
function prepareInformationResponse(request):
    rules = determineApplicableRightsRules(request)
    classification = classifyRequestedInformation(request)

    if classification.disclosesAccountPersonalData:
        identity = verifyRequesterAndAuthority(request)
        if identity is not sufficient:
            return REQUEST_PROPORTIONATE_VERIFICATION

    activities = lookUpVerifiedProcessingActivities(request.scope)
    if activities contain unresolvedFacts:
        escalateToResponsibleOwners()

    result = selectInformationWithinApplicableScope(activities, rules)
    result = reviewThirdPartyDataAndLawfulExceptions(result, rules)
    result = composeClearResponse(result, request.language)

    return deliverThroughApprovedSecureChannel(result)
~~~

Đây là mã giả về cấu trúc quy trình, không phải thuật toán pháp lý. Hàm determineApplicableRightsRules cần được xây từ quy tắc đã đánh giá; không suy ra một quyền hay ngoại lệ chỉ từ tên yêu cầu.

### 13.4. Trạng thái quy trình và xử lý lỗi

Có thể quản lý yêu cầu theo các trạng thái:

**Received → Classified → Verification needed/Verified → Gathering → Review → Ready → Delivered → Closed**, với nhánh cần làm rõ, không đủ thẩm quyền hoặc ngoại lệ có giải thích.

Kỹ thuật cần kiểm soát:

- Phân quyền người xử lý yêu cầu và theo dõi truy cập.
- Lọc thông tin người khác trong dữ liệu trộn.
- Ngăn gửi nhầm người hoặc gửi qua liên kết công khai.
- Không ghi nội dung hồ sơ nhạy cảm đầy đủ vào log công cụ hỗ trợ.
- Cơ chế rà soát mốc thời hạn theo luật áp dụng, nghỉ lễ hoặc trường hợp đặc biệt.
- Tự hết hạn đối với gói dữ liệu tải xuống và bản sao làm việc không còn cần.
- Truy vết phản hồi và quyết định ở mức tối thiểu để giải trình.

## 14. Minh bạch nhưng không gây tiết lộ trái phép

Quyền thông tin và bảo vệ dữ liệu không mâu thuẫn: **cung cấp đúng người, đúng phạm vi** là cách thực hiện cả hai mục tiêu.

### 14.1. Yêu cầu chứa dữ liệu của người khác

Ví dụ, một báo cáo nhóm nhỏ gồm tiến độ của nhiều học viên. Người A yêu cầu biết số liệu liên quan mình. Không nên gửi toàn bộ bảng chứa tên và kết quả của B, C, D chỉ vì bản báo cáo dễ xuất dưới định dạng CSV.

Cần tách dữ liệu, ẩn phần người khác hoặc đánh giá ngoại lệ/biện pháp thích hợp theo luật áp dụng.

### 14.2. Bí mật bảo mật và chống gian lận

Việc giải thích hệ thống dùng nhật ký để phát hiện truy cập trái phép có thể phù hợp; nhưng không nhất thiết công bố khóa bảo mật, danh sách chi tiết luật phát hiện tấn công hoặc thông tin giúp xâm nhập. Cần đánh giá mức thông tin cá nhân có quyền biết và những hạn chế hợp lệ, không giấu toàn bộ việc xử lý dưới lý do “bí mật”.

### 14.3. Đối tác có nghĩa vụ và quyền riêng

Nếu dữ liệu được chuyển tới nhà cung cấp, phải biết vai trò, loại dữ liệu, mục đích, điều kiện hợp đồng và quyền truy cập thực tế. **Không tự giả định** bên nhận đã xóa dữ liệu hoặc không có bản ghi phụ trợ nếu chưa xác minh.

Một yêu cầu thông tin có thể cần phối hợp nhiều bộ phận, nhưng trách nhiệm phản hồi không nên bị bỏ trống do dữ liệu nằm ở hệ thống ngoài tổ chức.

### 14.4. Yêu cầu quá rộng hoặc lặp lại

Các khung pháp lý có thể có điều kiện riêng về việc làm rõ phạm vi, ngoại lệ hoặc xử lý yêu cầu không hợp lý. Nhân viên không nên tự từ chối chỉ vì yêu cầu làm mất thời gian; cũng không nên cung cấp toàn bộ dữ liệu mà không phân loại. Cần dùng quy trình đã được pháp lý/quyền riêng tư đánh giá.

## 15. Các vấn đề về thời điểm, phiên bản và ngôn ngữ

### 15.1. Người dùng đã được thông báo khi nào?

Thông tin chủ động có thể cần xuất hiện tại điểm thu; thông tin gián tiếp có thể có nghĩa vụ về thời điểm khác; thay đổi đáng kể có thể cần truyền đạt trước hoạt động mới. **Không có một công thức ngày cố định đúng cho mọi luật và mọi hoạt động.**

Quản trị nên tách:

- Ngày nội dung được phê duyệt.
- Ngày notice thực sự được công bố.
- Ngày có hiệu lực cho phạm vi cụ thể.
- Ngày hoạt động xử lý được phép bắt đầu.
- Thời điểm cá nhân có lựa chọn liên quan, nếu có.

Những mốc này **không tự động trùng nhau**.

### 15.2. Lưu và truy xuất phiên bản trước

Nếu người dùng hỏi về hoạt động năm trước, bản notice hiện tại có thể không phản ánh nội dung cũ. Nên giữ **snapshot thông báo theo phạm vi và thời gian** cùng lịch sử thay đổi phù hợp, và phân biệt nó với hồ sơ consent.

Bản notice cũ là chứng cứ về nội dung đã công bố; nó không tự chứng minh người dùng đã đọc hay đã đồng ý, và không thay thế việc xem dữ liệu thực tế đã được xử lý.

### 15.3. Hỗ trợ nhiều ngôn ngữ và tiếp cận

Thông tin nên được diễn đạt bằng ngôn ngữ phù hợp với người dùng, hỗ trợ trình đọc màn hình, thiết bị di động, bàn phím và các kênh khác khi cần. Bản dịch phải không làm mất mục đích, quyền, ngoại lệ hay tên bên nhận quan trọng.

Với trẻ em, có thể cần phiên bản phù hợp khả năng hiểu; **bản dễ đọc không được trái nghĩa với bản đầy đủ**.

## 16. Mẫu thông tin và mẫu phản hồi để thực hành

**Toàn bộ mẫu dưới đây chỉ để luyện tập.** Dấu ngoặc vuông chỉ thông tin phải được xác minh và thay thế trước khi sử dụng; không được công bố bản có placeholder.

### 16.1. Mẫu thông báo ngắn tại điểm thu

> **Thông tin về dữ liệu học tập**
>
> Khi bạn tạo tài khoản và tham gia khóa học, [tên tổ chức chịu trách nhiệm] có thể xử lý [các nhóm thông tin đã xác minh] để [các mục đích đã xác minh]. Hệ thống ghi [các sự kiện phù hợp] và có thể tính [chỉ số đã xác minh] để hiển thị tiến độ. Dữ liệu có thể được xử lý bởi [nhóm hệ thống/bên nhận thực tế] trong phạm vi các điều kiện áp dụng. Xem [đường dẫn thông báo quyền riêng tư đúng phiên bản] để biết nguồn dữ liệu, thời hạn lưu giữ, quyền và cách liên hệ qua [kênh chính thức].

Mẫu chỉ nên được áp dụng sau khi đã kiểm tra **loại dữ liệu, người nhận, mục đích và quyền**; nếu không có dữ liệu tính toán hoặc bên nhận nêu trên, cần sửa đúng tình huống.

### 16.2. Mẫu phản hồi yêu cầu biết mục đích

> **Về câu hỏi: “Dữ liệu tiến độ của tôi được dùng để làm gì?”**
>
> Chúng tôi đã tiếp nhận yêu cầu ngày [ngày xác minh]. Theo phạm vi đã được kiểm tra, dữ liệu tiến độ được dùng cho [mục đích đã xác minh] và có thể tạo [chỉ số/kết quả đã xác minh]. Những loại dữ liệu liên quan gồm [danh mục phù hợp]; nguồn dữ liệu là [nguồn tương ứng]. Dữ liệu được tiếp cận bởi [nhóm người/bên nhận trong phạm vi]; được lưu theo [thời hạn/tiêu chí đã phê duyệt].
>
> Đối với những quyền có thể áp dụng, bạn có thể liên hệ [kênh có người tiếp nhận] để yêu cầu thông tin bổ sung, xem hoặc sửa dữ liệu sai. [Giải thích phạm vi, ngoại lệ hoặc phần chưa thể cung cấp theo quyết định đã xem xét, nếu liên quan.]

Mẫu này **không thay thế phản hồi cá nhân khi người yêu cầu thực sự muốn biết dữ liệu cụ thể của mình**. Khi có nội dung nhạy cảm hoặc bản sao dữ liệu, phải bảo đảm danh tính, thẩm quyền và kênh an toàn.

### 16.3. Mẫu câu khi cần làm rõ

> “Để cung cấp thông tin đúng phạm vi, bạn muốn biết về hoạt động xử lý dữ liệu trong toàn bộ tài khoản, hay riêng dữ liệu tiến độ và kết quả gợi ý? Bạn không cần giải thích lý do yêu cầu. Chúng tôi sẽ xử lý theo quyền và thủ tục áp dụng, đồng thời chỉ yêu cầu thông tin xác minh thêm nếu thực sự cần để bảo vệ dữ liệu của bạn.”

Việc hỏi làm rõ **không được dùng để gây cản trở hoặc tự động kéo dài thời hạn** ngoài điều kiện áp dụng. Nội dung yêu cầu đã đủ rõ thì nên tiến hành ngay.

## 17. Đo lường chất lượng thực hiện quyền thông tin

Không nên đánh giá chỉ bằng số email đã gửi. Cần đo liệu thông tin **đúng, đủ, có thể tiếp cận và phản ánh luồng xử lý thật**.

| Chỉ số | Cách đo tham khảo | Cần tránh |
| --- | --- | --- |
| **Độ bao phủ hoạt động xử lý** | Hoạt động đã có mô tả được xác minh / hoạt động đã nhận diện trong phạm vi. | Xem những hoạt động chưa kiểm kê là không tồn tại. |
| **Tính chính xác notice** | Số trường hợp văn bản không khớp data flow và cấu hình. | Chỉ kiểm tra lỗi chính tả. |
| **Khả năng tìm kênh liên hệ** | Kiểm thử hành trình người dùng và chức năng đường dẫn. | Cho rằng có link footer là đủ cho mọi nhóm. |
| **Phân loại yêu cầu đúng** | Yêu cầu được phân loại đúng loại quyền và mức xác minh. | Trả mọi yêu cầu bằng một thư mẫu chung. |
| **Đúng thời hạn** | Yêu cầu được xử lý trong hạn theo quy tắc áp dụng. | Dùng một con số cố định cho mọi khu vực. |
| **Phản hồi an toàn** | Trường hợp gửi đúng người, đúng quyền, không lộ người thứ ba. | Tối ưu tốc độ bằng cách bỏ xác minh cần thiết. |
| **Lệch dữ liệu nguồn** | Các câu hỏi phát hiện dữ liệu/luồng chưa được thông báo. | Che khoảng trống bằng lời văn mơ hồ. |
| **Thực hiện quyền tiếp theo** | Yêu cầu đính chính/xóa/liên hệ được chuyển đúng kênh và xử lý tiếp. | Đóng yêu cầu khi mới gửi một liên kết. |

Có thể theo dõi thời gian trung vị, số yêu cầu bị trả lại vì thông tin thiếu hoặc số link hỏng, nhưng cần định nghĩa rõ mẫu số và phạm vi. **Không thu thêm lịch sử hành vi cá nhân quá mức chỉ để đo hiệu quả của trung tâm quyền riêng tư**.

## 18. Quyền được biết trong đánh giá tác động quyền riêng tư

Một hoạt động có thể rủi ro cao vì người dùng **không nhận ra dữ liệu đang được dùng để đánh giá mình**. Khi cân nhắc PIA/DPIA hoặc một rà soát quyền riêng tư, cần xem:

- Hoạt động đã có mục đích cụ thể và cần thiết chưa?
- Người dùng có hiểu những nguồn dữ liệu và kết quả suy diễn quan trọng không?
- Có người nhận ngoài dự kiến, dữ liệu kết hợp hoặc vị trí xử lý mới không?
- Có nhóm nhạy cảm, trẻ em hoặc người phụ thuộc có nhu cầu thông tin riêng không?
- Có quyết định tự động hoặc lập hồ sơ ảnh hưởng quyền lợi không?
- Notice có được đưa đến đúng thời điểm và kênh không?
- Nếu cá nhân hỏi thêm, tổ chức có dữ liệu và quy trình để trả lời không?
- Có cách phản ánh sai sót, đính chính hoặc hạn chế xử lý khi quyền áp dụng không?
- Những dữ liệu nào có thể **không thu, không chia sẻ hoặc không suy diễn** thay vì chỉ giải thích thêm?

**Minh bạch là biện pháp quan trọng nhưng không tự loại bỏ rủi ro**. Một luồng thu dữ liệu quá mức hoặc mục đích không phù hợp không trở thành chấp nhận được chỉ vì được nêu chi tiết trong notice.

## 19. Những lỗi thường gặp

| Sai sót | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| **“Chúng tôi coi trọng quyền riêng tư.”** nhưng không giải thích hoạt động. | Người dùng không biết dữ liệu gì được xử lý. | Nêu mục đích, loại dữ liệu, nguồn, người nhận và quyền cụ thể. |
| Chỉ nói về email và tên do người dùng nhập. | Bỏ sót dữ liệu tự thu, phân tích và suy diễn. | Kiểm kê SDK, sự kiện, job và dữ liệu tạo ra. |
| Gộp quyền thông tin với consent. | Hiểu sai căn cứ xử lý và lựa chọn. | Tách minh bạch, điều kiện xử lý và consent khi áp dụng. |
| Chỉ mở một trang chính sách sau khi thu dữ liệu. | Có thể thiếu thông tin đúng thời điểm. | Thiết kế thông báo ngữ cảnh và kiểm tra yêu cầu về thời điểm. |
| Phản hồi yêu cầu cá nhân bằng link chung duy nhất. | Không trả lời dữ liệu/phạm vi cụ thể mà người dùng hỏi. | Phân loại yêu cầu, tra hệ thống và phản hồi đúng phạm vi. |
| Yêu cầu giấy tờ tùy thân cho mọi câu hỏi chung. | Thu thêm dữ liệu nhạy cảm không cần thiết. | Xác minh tương xứng với loại thông tin sẽ tiết lộ. |
| Gửi bản báo cáo chứa thông tin người khác. | Tiết lộ dữ liệu không có thẩm quyền. | Lọc theo chủ thể/tài nguyên, kiểm tra kết quả trước gửi. |
| Người thân yêu cầu dữ liệu là tự động được nhận. | Bỏ qua năng lực/đại diện và quyền chủ thể. | Xác minh thẩm quyền theo mục đích và luật áp dụng. |
| Khẳng định “không chia sẻ dữ liệu” khi dùng đối tác. | Thông báo sai về người nhận. | Rà soát data flow và hợp đồng trước công bố. |
| Ghi “dữ liệu được xóa ngay khi yêu cầu” vô điều kiện. | Không phản ánh nghĩa vụ giữ và hệ thống phụ thuộc. | Giải thích quyền, phạm vi, ngoại lệ và quy trình thực tế. |
| Không có thông tin về điểm dự đoán. | Người dùng không biết mình đang bị lập hồ sơ. | Rà soát nguồn, mục đích, hệ quả và mức giải thích phù hợp. |
| Notice được sửa nhưng pipeline không thay đổi. | Khoảng cách giữa lời nói và hành vi xử lý. | Sửa hoạt động xử lý và kiểm tra triển khai. |
| Không lưu phiên bản notice có hiệu lực trước đó. | Khó giải trình thông tin ở thời điểm cũ. | Quản lý phiên bản/snapshot và lịch sử thay đổi. |
| Hệ thống hỗ trợ ghi toàn bộ yêu cầu vào log công khai. | Chính quy trình quyền trở thành nguồn lộ dữ liệu. | Ghi log tối thiểu và phân quyền xử lý. |

## 20. Tình huống thực hành

### Tình huống A — Học viên hỏi dữ liệu từ đâu

Học viên phát hiện mình đã được tự động ghi danh vào khóa học dù chưa từng điền biểu mẫu trên nền tảng. Nhóm hỗ trợ trả lời: “Vì đã có tài khoản nên hệ thống có dữ liệu của bạn”.

**Câu hỏi:** Còn thiếu thông tin gì?

**Gợi ý:** Cần kiểm tra nguồn danh sách từ trường hoặc đối tác, tổ chức chịu trách nhiệm, mục đích, căn cứ/điều kiện, nguồn và thời điểm thông báo, người nhận, quyền và kênh giải quyết. Không được suy đoán nguồn nếu chưa kiểm chứng.

### Tình huống B — Phụ huynh hỏi dữ liệu của người học

Một người gọi điện nói mình là phụ huynh, muốn biết lịch sử đăng nhập và nội dung trao đổi riêng của con với cố vấn.

**Câu hỏi:** Có thể cung cấp ngay không?

**Gợi ý:** Không. Cần xác minh người yêu cầu và quyền đại diện theo tuổi, bối cảnh và pháp luật; phân loại thông tin có thể được cung cấp, dữ liệu nhạy cảm và quyền người liên quan. Việc biết ngày sinh hoặc trường học không tự chứng minh thẩm quyền.

### Tình huống C — Câu trả lời chung che dữ liệu suy diễn

Một học viên hỏi: “Hệ thống có đánh giá tôi có thể bỏ học không?”. Nhóm hỗ trợ chỉ gửi thông báo ghi “chúng tôi phân tích dữ liệu để cải thiện dịch vụ”, trong khi thực tế có mô hình chấm điểm.

**Câu hỏi:** Cần cải thiện ở đâu?

**Gợi ý:** Kiểm tra mô hình có tồn tại, dữ liệu nguồn/kết quả, mục đích, người nhận, tác động và quyền áp dụng; trả lời đúng phạm vi đã xác minh. Đồng thời đánh giá sửa notice, mục đích và rủi ro; không mặc định điểm dự đoán là dữ liệu phi cá nhân.

### Tình huống D — Một yêu cầu đến nhầm kênh

Học viên gửi câu hỏi về dữ liệu cá nhân qua hộp thư giảng viên. Giảng viên không biết quy trình và chuyển tiếp cho nhiều người, kèm ảnh chụp tài khoản.

**Câu hỏi:** Quy trình cần gì?

**Gợi ý:** Hướng dẫn nhân viên nhận diện/chuyển yêu cầu, kênh chính thức, giảm chia sẻ dữ liệu, phân quyền xử lý và kiểm soát log/bằng chứng. Không nên yêu cầu học viên tiếp tục gửi hồ sơ cho nhiều bộ phận để tìm đúng người.

### Tình huống E — Thông báo sai về thời hạn lưu

Notice ghi “tiến độ chỉ tồn tại trong thời gian khóa học”, nhưng warehouse giữ lịch sử chi tiết qua nhiều năm, backup và bản xuất không có lịch.

**Câu hỏi:** Có thể chỉ sửa câu trong notice không?

**Gợi ý:** Không. Cần đánh giá nhu cầu giữ, điều kiện xử lý, kho phụ thuộc, sao lưu, lịch xóa và quyền; sửa luồng/retention nếu cần rồi mới diễn đạt trung thực. Đăng một câu rộng hơn không tự tạo căn cứ giữ vô hạn.

### Tình huống F — Quyền thông tin và quyết định học bổng

Nền tảng dùng dữ liệu tiến độ tạo điểm suy diễn để tự động loại học viên khỏi danh sách xét học bổng. Người học chỉ biết khi thấy kết quả “không đủ điều kiện”.

**Câu hỏi:** Cần xem xét những gì?

**Gợi ý:** Mục đích xử lý, căn cứ, tính cần thiết, độ tin cậy của điểm, quyết định tự động có tác động đáng kể, mức thông tin phải cung cấp, quyền và cơ chế xem xét lại theo luật áp dụng; cân nhắc PIA/DPIA. Không coi một dòng thông báo chung là đủ.

### Tình huống G — Yêu cầu xem dữ liệu của người khác

Một người hướng dẫn có quyền truy cập báo cáo lớp A. Họ yêu cầu xuất toàn bộ lịch sử học của học viên thuộc lớp B để “so sánh hiệu quả giảng dạy”.

**Câu hỏi:** Có thể dựa vào vai trò giảng viên để cấp ngay không?

**Gợi ý:** Không. Phải kiểm tra mục đích và thẩm quyền với từng tài nguyên/nhóm, quyền của học viên lớp B, phương án thống kê tổng hợp nếu phù hợp và quy tắc chia sẻ. Quyền xem lớp A không tự cấp quyền lớp B.

## 21. Câu hỏi tự kiểm tra

**Câu hỏi 1.** Một bản notice được đăng trên website có chứng minh tất cả người dùng đã được thông tin phù hợp chưa?

**Gợi ý:** Chưa chắc. Cần xem nội dung, khả năng tìm thấy, thời điểm, kênh, đối tượng, dữ liệu thu trực tiếp/gián tiếp và nghĩa vụ áp dụng.

**Câu hỏi 2.** Nếu người dùng hỏi “Các bạn biết gì về tôi?”, chỉ cần gửi liên kết tới chính sách chung là đủ không?

**Gợi ý:** Không thể mặc định. Cần xác định đây có phải yêu cầu truy cập/thông tin cá nhân theo quyền áp dụng, xác minh phù hợp và phản hồi đúng phạm vi.

**Câu hỏi 3.** Vì sao dữ liệu suy diễn phải được đưa vào quá trình rà soát minh bạch?

**Gợi ý:** Vì kết quả tạo ra từ hệ thống vẫn có thể gắn với cá nhân và ảnh hưởng tới cách họ được đối xử, dù họ không nhập giá trị đó.

**Câu hỏi 4.** Nhóm hỗ trợ có nên yêu cầu ảnh giấy tờ tùy thân cho một câu hỏi chung về thời hạn lưu dữ liệu?

**Gợi ý:** Không nên mặc định. Kiểm tra mức thông tin sẽ được tiết lộ; áp dụng biện pháp xác minh tương xứng, tránh thu thập quá mức.

**Câu hỏi 5.** Nếu người dùng rút consent cho tiếp thị, mọi dữ liệu tài khoản và tiến độ có phải xóa ngay không?

**Gợi ý:** Không thể kết luận chung. Cần tách hoạt động/mục đích, căn cứ, quyền xóa, ngoại lệ và nghĩa vụ giữ áp dụng. Việc dừng tiếp thị không tự đồng nghĩa xóa tất cả dữ liệu phục vụ mục đích khác hợp lệ.

**Câu hỏi 6.** Privacy notice có thể tự làm một hoạt động xử lý vượt mục đích trở nên hợp lệ không?

**Gợi ý:** Không. Minh bạch là một thành phần, còn mục đích, căn cứ, tối thiểu hóa, bảo mật, quyền, lưu giữ và các điều kiện khác vẫn phải được đáp ứng.

## 22. Danh sách kiểm tra triển khai

- [ ] Đã xác định phạm vi **quyền được biết/được cung cấp thông tin** theo hệ thống pháp luật áp dụng.
- [ ] Có người chịu trách nhiệm và kênh thực hiện quyền dễ tìm, hoạt động thật.
- [ ] Đã kiểm kê các nhóm chủ thể, loại dữ liệu, nguồn trực tiếp/gián tiếp, dữ liệu quan sát và suy diễn.
- [ ] Mỗi mục đích xử lý được mô tả cụ thể; cơ sở/điều kiện đã được xem xét thích hợp.
- [ ] Có danh mục người nhận, hệ thống, đối tác và vùng xử lý liên quan được xác minh.
- [ ] Có thời hạn hoặc tiêu chí lưu giữ phù hợp, kiểm tra cả dữ liệu phái sinh, log, bản xuất và backup.
- [ ] Thông báo không nhầm với consent và không tự khẳng định mọi xử lý đều dựa vào đồng ý.
- [ ] Có nội dung ngắn tại điểm thu, bản đầy đủ dễ truy cập và thông tin cập nhật theo yêu cầu.
- [ ] Đã rà soát tình huống dữ liệu nhận gián tiếp, người dùng chưa có tài khoản và thay đổi mục đích.
- [ ] Đã kiểm tra thông tin về lập hồ sơ, suy diễn và quyết định tự động có hệ quả.
- [ ] Có cơ chế tiếp nhận, phân loại, xác minh tương xứng và chuyển yêu cầu đúng nhóm.
- [ ] Có quy trình đánh giá đại diện, trẻ em, quyền người thứ ba và những ngoại lệ liên quan.
- [ ] Nhân viên không yêu cầu dữ liệu xác minh quá mức hoặc chia sẻ yêu cầu rộng qua nhiều nhóm.
- [ ] Có khả năng tra cứu data inventory, data flow map, lineage và bản notice theo phiên bản.
- [ ] Phản hồi được kiểm tra về tính chính xác, phạm vi, người nhận và kênh gửi an toàn.
- [ ] Có cách theo dõi thời hạn theo luật áp dụng và trạng thái ngoại lệ/thiếu thông tin.
- [ ] Có hồ sơ xử lý tối thiểu đủ giải trình; bảo vệ, lưu giữ và xóa hồ sơ đó theo lịch phù hợp.
- [ ] Kênh phản hồi liên kết được với đính chính, xóa, hạn chế, lựa chọn hoặc khiếu nại theo quyền áp dụng.
- [ ] Những mâu thuẫn giữa notice và hệ thống được xử lý như vấn đề của **hoạt động xử lý**, không chỉ lỗi biên tập.
- [ ] Đã đánh giá tác động quyền riêng tư hoặc điều kiện bổ sung nếu loại dữ liệu/rủi ro đòi hỏi.
- [ ] Có chu kỳ kiểm tra kênh, nội dung, bản dịch và thay đổi dữ liệu trước/sau phát hành.

## 23. Tổng kết

**Quyền được biết và được cung cấp thông tin** giúp cá nhân hiểu những dữ liệu liên quan đến họ được thu, nhận, tạo, sử dụng, chia sẻ, lưu giữ và xóa trong phạm vi nào; ai chịu trách nhiệm và họ có thể thực hiện những quyền hoặc lựa chọn gì.

Có hai việc cần làm tốt: **chủ động thông tin minh bạch, đúng lúc** và **trả lời yêu cầu phù hợp, an toàn, có chứng cứ**. Cần phân biệt thông tin chung với yêu cầu tiếp cận dữ liệu cá nhân cụ thể, phân biệt thông báo với consent, và bảo vệ dữ liệu của người thứ ba khi phản hồi.

Trong **SECURITY_DATA_PROTECTION_PRIVACY**, quyền thông tin là mắt xích của **Privacy by Design** và toàn bộ vòng đời dữ liệu: xác định mục đích rõ, giảm thu thập, giải thích dữ liệu quan sát/suy diễn, quản lý chia sẻ, lưu giữ và xóa, hỗ trợ các quyền khác và đánh giá tác động khi cần.

**Một tổ chức không chỉ cần có khả năng nói “chúng tôi bảo vệ quyền riêng tư”; họ cần giải thích được dữ liệu đi đâu, vì sao, trong bao lâu, và thực tế xử lý phải đúng với điều đã giải thích.**
