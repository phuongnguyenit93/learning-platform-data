# Chủ thể dữ liệu (data subject)

> **Chương:** Chủ thể và phạm vi dữ liệu  
> **Phạm vi học phần:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, quyền của chủ thể, *Privacy by Design*, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Mục tiêu bài học:** Nhận diện **ai là chủ thể dữ liệu**, khi nào thông tin liên quan đến một cá nhân, cách phân biệt chủ thể với các bên xử lý dữ liệu và cách đưa góc nhìn của cá nhân vào thiết kế hệ thống.

## 1. Chủ thể dữ liệu là ai?

**Chủ thể dữ liệu (*data subject*) là cá nhân mà dữ liệu cá nhân phản ánh hoặc liên quan đến.** Trong các khung bảo vệ dữ liệu phổ biến, đó là **con người** đã được xác định hoặc có thể được xác định, trực tiếp hay gián tiếp, dựa trên thông tin và bối cảnh xử lý. Phạm vi pháp lý chi tiết, bao gồm dữ liệu về người đã qua đời và các trường hợp đặc biệt, phụ thuộc quy định được áp dụng; bài này tập trung vào cá nhân trong các hoạt động xử lý thông thường.

Khái niệm này trả lời câu hỏi **“Thông tin đang nói về ai hoặc có thể liên hệ đến ai?”**. Nó không đồng nghĩa với người cung cấp dữ liệu, người sở hữu tài khoản, người trả tiền, người sử dụng ứng dụng hay tổ chức đang giữ dữ liệu.

Ví dụ, một người mua vé hội thảo cho đồng nghiệp. Người mua nhập email của mình để nhận hóa đơn nhưng nhập tên đồng nghiệp làm người tham dự. Hệ thống có thể đang xử lý dữ liệu cá nhân của **hai chủ thể khác nhau**: người mua và người tham dự. Nếu nhân viên hỗ trợ ghi chú rằng một người tham dự cần trợ giúp đặc biệt, ghi chú ấy cũng có thể liên quan đến người tham dự dù không do họ trực tiếp cung cấp.

Nhận diện đúng chủ thể quan trọng vì cùng một bản ghi có thể ảnh hưởng tới nhiều người: ai cần được thông tin, ai có thể có quyền yêu cầu xem hoặc sửa thông tin, quyền truy cập nào là phù hợp, việc lưu giữ/chia sẻ tác động đến ai và ai phải được cân nhắc trong đánh giá tác động quyền riêng tư.

### Kết quả mong đợi sau bài này

Sau khi học, bạn nên có khả năng:

1. Xác định chủ thể dữ liệu trong các luồng đăng ký, giao dịch, nhật ký, phân tích hành vi, nội dung người dùng tạo và dữ liệu từ bên thứ ba.
2. Giải thích vì sao dữ liệu không có tên vẫn có thể là dữ liệu cá nhân khi có khả năng nhận diện gián tiếp.
3. Phân biệt chủ thể dữ liệu với bên quyết định mục đích xử lý, bên xử lý thay mặt, người được ủy quyền, người liên hệ và chủ tài khoản.
4. Liệt kê các nhóm chủ thể bị tác động và các điểm xử lý của họ trên toàn bộ vòng đời dữ liệu.
5. Thiết kế bước đầu cách thông báo, tiếp nhận và xử lý yêu cầu liên quan đến dữ liệu mà không tiết lộ thông tin của người khác.
6. Nhận diện trường hợp dễ bị bỏ sót: dữ liệu trẻ em, nhân viên, ứng viên, người trong ảnh, người trong email/tài liệu và dữ liệu suy luận.

## 2. Xác định chủ thể dựa trên **mối liên hệ**, không dựa trên tên trường

Một trường chỉ có vẻ “kỹ thuật” vẫn có thể liên quan đến con người. Tùy bối cảnh, dữ liệu cá nhân có thể nhận diện trực tiếp qua họ tên, số định danh, email hoặc ảnh; cũng có thể nhận diện gián tiếp khi kết hợp thiết bị, lịch sử hoạt động, vị trí, thời gian, tài khoản hoặc các thông tin mà bên xử lý có thể tiếp cận hợp lý.

| Dữ liệu hoặc tình huống | Người có thể là chủ thể | Vì sao cần xem xét? |
| --- | --- | --- |
| Email đăng ký tài khoản cá nhân | Người dùng địa chỉ email | Email thường liên hệ đến một người xác định hoặc có thể xác định. |
| Mã khách hàng `C-1048` | Khách hàng tương ứng | Mã không chứa tên nhưng bảng liên kết có thể nhận diện người. |
| Cookie hoặc mã thiết bị | Người có hành vi được theo dõi | Mã ổn định và dữ liệu kết hợp có thể phân biệt, liên kết hoặc xác định cá nhân. |
| Lịch sử xem khóa học theo tài khoản | Học viên | Dữ liệu mô tả hành vi và sở thích của học viên, dù do hệ thống tạo ra. |
| Bản ghi CCTV tại sảnh | Những người nhận diện được trên hình | Người qua đường hoặc khách chưa đăng ký vẫn có thể là chủ thể. |
| CV do công ty tuyển dụng nhận | Ứng viên; có thể cả người giới thiệu | CV và ghi chú phỏng vấn phản ánh cá nhân; thông tin người giới thiệu cũng cần xem xét. |
| Đơn hàng mua hộ | Người đặt hàng và người nhận | Địa chỉ, số điện thoại của người nhận liên quan tới người không trực tiếp thao tác. |
| Email công việc `ten@congty.example` | Nhân viên sử dụng email | Thông tin gắn với tổ chức vẫn có thể xác định cá nhân. |
| Bảng tổng hợp “120 lượt đăng ký/tháng” | Không nhất thiết còn xác định được cá nhân từ bảng này | Phải đánh giá cách tổng hợp, kích thước nhóm và khả năng liên kết với dữ liệu khác. |
| Dữ liệu dự đoán “nguy cơ rời bỏ cao” gắn với mã tài khoản | Người được gắn nhãn dự đoán | Dữ liệu suy luận cũng có thể liên quan đến cá nhân, ngay cả khi nhãn được mô hình tạo ra. |

**Không có tên không có nghĩa là không có dữ liệu cá nhân.** Ngược lại, không phải mọi thông tin đều là dữ liệu cá nhân trong mọi hoàn cảnh. Cần kiểm tra mối liên hệ đến cá nhân, dữ liệu bổ trợ có thể kết hợp, phương tiện nhận dạng và ngữ cảnh của bên xử lý.

### Ba phép thử thực hành

1. **Nhận diện trực tiếp:** Chỉ từ trường thông tin, có thể xác định ai không? Ví dụ số tài khoản gắn tên người, khuôn mặt rõ trong ảnh.
2. **Nhận diện gián tiếp:** Khi kết hợp dữ liệu sẵn có hoặc có thể tiếp cận hợp lý, có thể liên hệ bản ghi với một cá nhân không? Ví dụ `user_id` với bảng người dùng, vị trí kèm thời gian và lịch sử truy cập.
3. **Liên quan đến con người:** Thông tin mô tả, đánh giá, dự đoán hoặc có thể được sử dụng để tác động đến một cá nhân cụ thể không? Ví dụ điểm tín nhiệm, mức thưởng, lịch sử học tập.

Ba phép thử là **công cụ phân tích**, không phải một công thức duy nhất có giá trị pháp lý ở mọi quốc gia. Trường hợp chưa rõ nên ghi lý do và nhờ đầu mối quyền riêng tư/pháp chế đánh giá theo khung áp dụng.

## 3. Những điểm rất dễ nhầm khi gọi tên “chủ thể dữ liệu”

### 3.1. Chủ thể dữ liệu không nhất thiết là người nhập dữ liệu

Một khách hàng nhập thông tin giao hàng của người thân; một nhân viên thêm số điện thoại khách hàng vào hệ thống chăm sóc; một quản lý nhận xét hiệu suất nhân viên; camera tự ghi hình khách ra vào. Trong mỗi trường hợp, **người dữ liệu phản ánh** là chủ thể cần quan tâm, dù thông tin được cung cấp bởi người khác hoặc được tạo tự động.

### 3.2. Chủ thể không nhất thiết phải có tài khoản hoặc hợp đồng

Khách truy cập website chưa đăng nhập, ứng viên chưa được tuyển, người được giới thiệu trong danh bạ, người xuất hiện trong ảnh hoặc đối tác được nhắc tên trong ticket hỗ trợ đều có thể trở thành chủ thể dữ liệu. Vì vậy, phạm vi kiểm kê quyền riêng tư không thể chỉ giới hạn ở bảng `users`.

### 3.3. Một bản ghi có thể chứa dữ liệu của **nhiều** chủ thể

Ví dụ một cuộc trò chuyện hỗ trợ có người gửi, người nhận và người được nhắc đến; một file CSV có dữ liệu khách hàng và thông tin nhân viên chịu trách nhiệm; một ảnh nhóm có nhiều người. Khi xử lý yêu cầu xem hoặc cung cấp bản sao dữ liệu, cần xem xét **quyền và lợi ích của những người khác**, thay vì trả toàn bộ dữ liệu chưa được rà soát.

### 3.4. Cá nhân trong quan hệ với tổ chức vẫn là cá nhân

Dữ liệu nhân viên, ứng viên, nhà thầu, người đại diện doanh nghiệp hoặc đầu mối bán hàng vẫn có thể là dữ liệu cá nhân khi liên quan đến người xác định. Dữ liệu chỉ về một pháp nhân, chẳng hạn doanh thu công ty không gắn cá nhân, không tự động là dữ liệu cá nhân. Địa chỉ email dùng chung như `support@congty.example` có thể khác với email theo tên cá nhân; phải xét nội dung và người có thể được xác định trong thực tế.

### 3.5. Bút danh khác với ẩn danh

- **Bút danh (*pseudonymization*):** Thay tên hoặc email bằng `subject_7f3` hay mã ngẫu nhiên, trong khi vẫn có khóa ánh xạ hoặc cách liên hệ ngược. Nếu còn khả năng gắn mã với cá nhân thì dữ liệu vẫn thường cần được xem xét như dữ liệu cá nhân.
- **Ẩn danh (*anonymization*):** Xử lý dữ liệu để cá nhân không còn có thể được nhận diện theo tiêu chí pháp lý và kỹ thuật áp dụng. Việc xóa một cột tên đơn lẻ không đủ để kết luận đã ẩn danh; phải đánh giá khả năng tái nhận dạng từ các dữ liệu khác.

### 3.6. Chủ thể có thể thuộc nhóm cần được cân nhắc đặc biệt

Trẻ em, người cần hỗ trợ, bệnh nhân, người lao động trong quan hệ quyền lực không cân bằng hoặc cá nhân bị theo dõi quy mô lớn có thể chịu rủi ro cao hơn tùy bối cảnh. Cách thực hiện quyền, xác minh đại diện, thiết kế thông báo, lựa chọn hoặc các yêu cầu bổ sung phải căn cứ quy định áp dụng. **Không mặc định sự đồng ý của người giám hộ hoặc người đại diện là đủ trong mọi hoàn cảnh.**

## 4. Phân biệt các vai trò xung quanh một chủ thể dữ liệu

Trong dự án, nhiều vai trò có thể xuất hiện cùng lúc. Việc gọi sai vai trò dễ dẫn đến thông báo không đúng người, giao dữ liệu nhầm bên hoặc áp dụng sai quy trình yêu cầu.

| Vai trò | Câu hỏi nhận diện | Ví dụ trong dịch vụ đặt lịch khám |
| --- | --- | --- |
| **Chủ thể dữ liệu (*data subject*)** | Dữ liệu nói về hoặc liên quan đến cá nhân nào? | Bệnh nhân có thông tin đặt lịch, lịch sử khám. |
| **Người cung cấp dữ liệu** | Ai trực tiếp nhập, gửi hoặc thu thập thông tin? | Bệnh nhân tự điền; hoặc người thân đăng ký giúp. |
| **Chủ tài khoản** | Tài khoản đăng nhập thuộc về ai? | Người thân sử dụng tài khoản gia đình. |
| **Người đại diện/được ủy quyền** | Ai có căn cứ đại diện cho cá nhân theo luật hoặc ủy quyền hợp lệ? | Người giám hộ hoặc người được ủy quyền trong phạm vi cho phép. |
| **Bên kiểm soát/quyết định xử lý** | Ai quyết định mục đích và phương tiện xử lý theo khung pháp lý áp dụng? | Tổ chức vận hành dịch vụ đặt lịch trong vai trò tương ứng. |
| **Bên xử lý thay mặt** | Ai xử lý theo chỉ dẫn của bên quyết định xử lý khi đáp ứng điều kiện của vai trò đó? | Nhà cung cấp hạ tầng quản lý lịch hẹn theo hợp đồng. |
| **Bên nhận dữ liệu** | Ai được dữ liệu chuyển đến hoặc có quyền tiếp cận? | Đơn vị gửi thông báo lịch hẹn, cơ sở chuyên môn liên quan. |
| **Người chịu trách nhiệm nội bộ** | Ai thiết kế, bảo vệ, vận hành và xử lý yêu cầu? | Product, Security, Engineering, Legal/Privacy và Support. |

Các thuật ngữ và vai trò pháp lý như controller/processor hoặc các vai trò tương đương không hoàn toàn giống nhau giữa mọi chế độ bảo vệ dữ liệu. **Người có dữ liệu không tự trở thành bên quyết định mục đích xử lý; người giữ hệ thống không tự trở thành “chủ thể” của dữ liệu trong hệ thống.** Một cá nhân cũng có thể giữ nhiều vai trò trong những tình huống khác nhau.

### Sơ đồ quan hệ

```mermaid
flowchart TD
    S["Cá nhân A: chủ thể dữ liệu"]
    F["Cá nhân B: người cung cấp/<br/>đại diện nếu có căn cứ"]
    O["Tổ chức vận hành:<br/>quyết định mục đích và phạm vi"]
    P["Nhà cung cấp:<br/>xử lý theo phạm vi được giao"]
    S -->|"Dữ liệu liên quan đến A"| O
    F -->|"Có thể gửi dữ liệu về A"| O
    O -->|"Yêu cầu xử lý có giới hạn"| P
    S -.->|"Yêu cầu liên quan đến dữ liệu"| O
    P -.->|"Hỗ trợ thực thi yêu cầu và kiểm soát"| O
```

Sơ đồ chỉ minh họa luồng phổ biến. Quyền trực tiếp, nghĩa vụ và quan hệ giữa các bên phụ thuộc hợp đồng, thực tế quyết định xử lý và quy định được áp dụng.

## 5. Phạm vi chủ thể dữ liệu thay đổi theo hoạt động kinh doanh

Nên lập danh mục **nhóm chủ thể** song song với danh mục tập dữ liệu. Tổ chức không chỉ xử lý dữ liệu khách hàng; còn có thể xử lý dữ liệu nhiều người khác mà nhóm sản phẩm không nhìn thấy trên giao diện chính.

| Nhóm chủ thể | Dữ liệu thường xuất hiện ở đâu? | Rủi ro dễ bỏ sót |
| --- | --- | --- |
| Khách hàng và người dùng ứng dụng | Form, tài khoản, thanh toán, hoạt động sử dụng, lịch sử liên hệ | Thu thập vượt mục đích; SDK bên thứ ba; giữ dữ liệu sau khi ngừng dùng. |
| Khách truy cập chưa đăng nhập | Cookie, IP, thiết bị, web analytics, camera tại cơ sở | Tưởng không có tài khoản nghĩa là không có dữ liệu cá nhân. |
| Người nhận hàng, người được mua hộ | Đơn hàng, địa chỉ, số điện thoại, ghi chú giao nhận | Không có cơ chế thông báo hoặc xử lý yêu cầu của người không sở hữu tài khoản. |
| Nhân viên và cộng tác viên | HR, chấm công, đánh giá hiệu suất, hệ thống truy cập | Theo dõi quá mức; chia sẻ dữ liệu giữa các bộ phận không cần thiết. |
| Ứng viên và người giới thiệu | CV, email tuyển dụng, đánh giá, tài liệu đính kèm | Giữ CV quá lâu; thông tin người giới thiệu không được kiểm kê. |
| Người đại diện hoặc liên hệ của đối tác | CRM, hợp đồng, chữ ký, email công việc | Coi mọi dữ liệu B2B đều nằm ngoài phạm vi bảo vệ cá nhân. |
| Học viên, phụ huynh, giáo viên | LMS, kết quả học, hồ sơ lớp, trao đổi | Dữ liệu trẻ em, kết quả học, người giám hộ và quyền truy cập chéo. |
| Người trong ảnh, video, âm thanh | CCTV, buổi họp được ghi hình, upload nội dung | Bên thứ ba xuất hiện trong file dù không trực tiếp đăng ký. |
| Người bị nhắc đến trong nội dung tự do | Chat, ticket hỗ trợ, ghi chú, bản ghi âm | Dữ liệu không được cấu trúc nên khó tìm, xuất và xóa. |

**Khi thiết kế tính năng mới, hỏi thêm:** “Ai khác có thể xuất hiện trong dữ liệu ngoài người trực tiếp sử dụng tính năng?”. Câu hỏi này đặc biệt quan trọng với biểu mẫu nhập hộ, danh bạ, ảnh, ticket và tài liệu đính kèm.

## 6. Nhận diện chủ thể trên toàn bộ vòng đời dữ liệu

Chủ thể dữ liệu là điểm quy chiếu để kiểm tra **từng hành động** đối với dữ liệu cá nhân, từ trước khi thu thập đến khi kết thúc xử lý.

| Giai đoạn | Câu hỏi lấy chủ thể làm trung tâm | Bằng chứng/kiểm soát có thể thiết kế |
| --- | --- | --- |
| **Xác định mục đích** | Dữ liệu liên quan đến ai? Vì sao cần xử lý cho mục đích cụ thể? | Danh mục nhóm chủ thể, mục đích, loại dữ liệu và người phụ trách. |
| **Giảm thiểu khi thu thập** | Có thể làm việc này mà không cần nhận diện cá nhân, hoặc với ít dữ liệu hơn không? | Biểu mẫu tối giản, trường tùy chọn rõ ràng, cơ chế tổng hợp. |
| **Thông báo minh bạch** | Những cá nhân nào cần được thông tin, và họ biết điều gì về cách xử lý? | Thông báo phù hợp ngữ cảnh, ngôn ngữ dễ hiểu, kênh liên hệ. |
| **Sử dụng/phân tích** | Cá nhân có bị theo dõi, suy luận hoặc phân loại theo cách ngoài mục đích không? | Kiểm soát mục đích, kiểm soát truy cập, đánh giá dữ liệu suy luận. |
| **Chia sẻ dữ liệu** | Dữ liệu của ai đi đến bên nhận nào; bên đó dùng vào việc gì? | Data flow map, danh mục bên nhận, thỏa thuận và phân quyền phù hợp. |
| **Lưu giữ** | Dữ liệu liên quan đến cá nhân cần tồn tại trong bao lâu và vì sao? | Lịch lưu giữ theo mục đích, điều kiện hết hạn, ngoại lệ có căn cứ. |
| **Thực hiện quyền** | Người yêu cầu liên quan đến những bản ghi nào; quyền/ngoại lệ nào áp dụng? | Quy trình xác minh, định vị dữ liệu, xem/sửa/xóa/hạn chế theo phạm vi. |
| **Xóa/ẩn danh** | Dữ liệu còn ở đâu sau khi xóa bản ghi chính? Có thể nhận dạng lại không? | Xử lý kho chính, log, cache, bản sao, nhà cung cấp, backup; kiểm thử khôi phục. |
| **Đánh giá tác động** | Điều gì có thể gây bất lợi cho những người bị ảnh hưởng? | Đánh giá nguy cơ, biện pháp giảm thiểu, người quyết định, kế hoạch rà soát. |

Đây là góc nhìn **Privacy by Design**: xác định chủ thể, mục đích và tác động ngay từ lúc thiết kế, thay vì chờ đến khi phát sinh yêu cầu hoặc sự cố.

## 7. Chủ thể dữ liệu có những quyền gì?

Quyền của chủ thể phụ thuộc quy định pháp luật áp dụng, loại dữ liệu, mục đích, căn cứ xử lý và các ngoại lệ hợp lệ. Không nên trình bày mọi quyền dưới đây như một danh sách **luôn áp dụng y hệt** ở mọi quốc gia.

| Nhóm quyền thường gặp | Ý nghĩa khi vận hành sản phẩm | Ví dụ câu hỏi người dùng có thể gửi |
| --- | --- | --- |
| Được thông tin, minh bạch | Hiểu ai xử lý, dữ liệu nào, mục đích, bên nhận và cách liên hệ. | “Vì sao ứng dụng cần vị trí của tôi?” |
| Tiếp cận/xem thông tin | Được biết hoặc nhận dữ liệu thuộc phạm vi quyền khi đủ điều kiện. | “Tôi có thể xem hồ sơ đang lưu về mình không?” |
| Chỉnh sửa/cập nhật | Sửa dữ liệu không chính xác theo quy định áp dụng. | “Số điện thoại trong hồ sơ của tôi bị sai.” |
| Xóa dữ liệu | Yêu cầu xóa trong những trường hợp phù hợp, xét nghĩa vụ lưu giữ và ngoại lệ. | “Tôi ngừng sử dụng dịch vụ; dữ liệu nào có thể được xóa?” |
| Rút lại đồng ý | Rút lại đồng ý khi việc xử lý dựa trên sự đồng ý và quyền rút lại áp dụng. | “Tôi không muốn tiếp tục nhận bản tin.” |
| Phản đối hoặc hạn chế xử lý | Yêu cầu dừng/hạn chế hoạt động xử lý khi pháp luật và hoàn cảnh cho phép. | “Đừng dùng lịch sử này để lập hồ sơ quảng cáo.” |
| Chuyển dữ liệu, nhận bản sao dạng phù hợp | Có thể được cung cấp dữ liệu theo dạng phù hợp khi quyền áp dụng. | “Tôi có thể lấy dữ liệu của mình để chuyển sang dịch vụ khác không?” |
| Quyền liên quan quyết định tự động và khiếu nại | Được áp dụng các biện pháp hoặc kênh bảo vệ trong các bối cảnh tương ứng. | “Tại sao điểm đánh giá tự động ảnh hưởng tới tôi?” |

**Căn cứ xử lý không mặc nhiên luôn là đồng ý.** Một hoạt động có thể thuộc căn cứ khác theo luật áp dụng; cách xác minh quyền và xử lý yêu cầu phải bám vào hoạt động thực tế. Thời hạn trả lời, biểu mẫu và ngoại lệ cần được Legal/Privacy xác nhận theo quy định tương ứng.

### Quy trình tiếp nhận yêu cầu từ chủ thể

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu"] --> B["Phân loại yêu cầu và xác minh<br/>danh tính / thẩm quyền phù hợp"]
    B --> C["Xác định người liên quan, phạm vi dữ liệu<br/>và điều kiện áp dụng"]
    C --> D{ "Có đủ căn cứ và thông tin<br/>để thực hiện?" }
    D -->|"Chưa"| E["Yêu cầu bổ sung tối thiểu /<br/>chuyển đầu mối có thẩm quyền"]
    E --> C
    D -->|"Có"| F["Thực hiện trên các hệ thống<br/>và bên nhận liên quan"]
    F --> G["Rà soát dữ liệu người khác,<br/>kiểm tra kết quả"]
    G --> H["Phản hồi và lưu bằng chứng<br/>ở mức cần thiết"]
```

Trong quy trình này có hai nguy cơ đối lập: **bác bỏ hoặc làm khó người có quyền thật** và **tiết lộ dữ liệu cho người mạo danh**. Vì vậy, xác minh nên phù hợp rủi ro; không tự yêu cầu ảnh giấy tờ nhạy cảm khi có phương thức xác thực ít dữ liệu hơn mà vẫn đủ tin cậy. Khi có nhiều người trong cùng tài liệu, phải cân nhắc quyền và thông tin của người khác trước khi cung cấp.

### Người đại diện, trẻ em và người liên quan thứ ba

Người thực hiện yêu cầu có thể là chính chủ thể hoặc người đại diện hợp lệ, trong những điều kiện được pháp luật hoặc ủy quyền cho phép. Một người biết mật khẩu, trả phí dịch vụ hoặc là người thân **không tự động** có quyền truy cập toàn bộ dữ liệu của cá nhân khác. Quy trình nên kiểm tra quyền đại diện và phạm vi, ưu tiên cách thức an toàn, ít dữ liệu, nhất là khi liên quan đến trẻ em hoặc dữ liệu nhạy cảm.

## 8. Ví dụ thực hành: một đặt hàng, ba chủ thể

Một sàn thương mại điện tử lưu đơn hàng:

- **An** đặt mua một món quà; tài khoản và lịch sử mua thuộc về An.
- **Bình** là người nhận; tên, số điện thoại và địa chỉ giao nhận của Bình được An nhập hộ.
- **Chi** là nhân viên hỗ trợ; tên nhân viên và nhận xét xử lý tình huống nằm trong ticket liên quan đơn hàng.

Một dòng đơn hàng có thể liên hệ đến An và Bình; một ticket có thể chứa dữ liệu của cả ba người. Khi thiết kế hệ thống, nhóm dự án cần tách **vai trò nghiệp vụ** khỏi **danh tính của người mà dữ liệu phản ánh**.

```mermaid
flowchart LR
    A["An: người mua"] --> O["Đơn hàng #O-128"]
    B["Bình: người nhận"] --> O
    O --> T["Ticket hỗ trợ #T-56"]
    C["Chi: nhân viên hỗ trợ"] --> T
    O --> S["Dịch vụ vận chuyển"]
    T --> L["Kho lưu hỗ trợ"]
```

| Câu hỏi | Cách trả lời theo góc nhìn chủ thể |
| --- | --- |
| Ai là chủ thể trong dữ liệu đơn hàng? | An và Bình; tùy trường dữ liệu có thể thêm những người khác. |
| Người nào cung cấp số điện thoại của Bình? | An. Nhưng Bình vẫn là người mà số điện thoại liên quan. |
| Nếu Bình yêu cầu sửa số điện thoại? | Tiếp nhận và xác minh phù hợp, kiểm tra phạm vi quyền và tính chính xác, cập nhật nơi cần thiết mà không tiết lộ lịch sử mua riêng tư của An. |
| Nếu An yêu cầu bản sao đơn hàng? | Xác định phần có thể cung cấp; cân nhắc che hoặc giới hạn dữ liệu của Bình, Chi theo luật áp dụng và tình huống. |
| Nếu mục đích giao hàng đã hoàn thành? | Rà soát thời hạn giữ theo từng mục đích, bên vận chuyển, file xuất và thông tin liên quan; xử lý xóa/hạn chế khi đủ điều kiện. |
| Nếu Chi để lại ghi chú đánh giá về Bình? | Xem xét đây có phải dữ liệu cá nhân liên quan Bình không, ai được quyền xem, giữ bao lâu và xử lý quyền như thế nào. |

**Bài học:** Quan hệ “tài khoản → đơn hàng” không đủ để triển khai đầy đủ quyền của chủ thể. Hệ thống cần biết **mối liên hệ giữa bản ghi, mục đích và những cá nhân được phản ánh**, đồng thời tránh cho một người truy cập dữ liệu thuộc người khác.

## 9. Biến nhận diện chủ thể thành thiết kế dữ liệu có thể kiểm chứng

### 9.1. Bản đồ chủ thể – dữ liệu – mục đích

Một tổ chức có thể xây dựng *data subject inventory* cùng với *data inventory*. Với mỗi hoạt động xử lý, ghi ít nhất:

| Trường trong bảng kiểm kê | Ví dụ ứng dụng học trực tuyến |
| --- | --- |
| Nhóm chủ thể | Học viên, giáo viên, phụ huynh hoặc người giám hộ, nhân viên hỗ trợ |
| Mục đích cụ thể | Cấp tài khoản học, xác nhận hoàn thành khóa, gửi thông báo nghiệp vụ |
| Loại dữ liệu | Mã học viên, email, kết quả học, nhật ký truy cập cần thiết |
| Nguồn dữ liệu | Học viên nhập, trường học cung cấp, hệ thống tạo từ hoạt động học |
| Nhận diện/khóa liên kết | `learner_id`, quan hệ với tài khoản người giám hộ nếu có |
| Hệ thống xử lý | LMS, cơ sở dữ liệu học tập, hệ thống gửi thông báo, log |
| Bên được tiếp cận/chia sẻ | Giáo viên phụ trách, nhân viên được phân quyền, nhà cung cấp theo phạm vi |
| Thông báo, căn cứ và quyền | Tài liệu/kết luận đã được đầu mối Legal/Privacy xác minh theo bối cảnh |
| Lưu giữ và kết thúc xử lý | Điều kiện hết hạn theo mục đích; cách xóa, ẩn danh hoặc tiếp tục giữ hợp lệ |
| Đầu mối xử lý yêu cầu | Nhóm hỗ trợ/Privacy, chủ sở hữu dữ liệu và nhóm kỹ thuật |
| Rủi ro đặc thù | Trẻ em, điểm học tập, chia sẻ quá mức, suy luận về năng lực học tập |

Bảng kiểm kê cần phản ánh **hệ thống thực tế**; đừng chỉ lấy dữ liệu từ biểu mẫu. Một bản ghi do người dùng tạo có thể chứa thông tin người khác, và dữ liệu được hệ thống suy luận có thể vẫn liên quan đến một cá nhân.

### 9.2. Thiết kế kỹ thuật: tách chủ thể khỏi vai trò nghiệp vụ

Trong hệ thống có nhiều người liên quan tới một bản ghi, có thể dùng một mô hình quan hệ minh họa:

```text
Order
  id: O-128
  buyer_subject_ref: subject_A
  recipient_subject_ref: subject_B
  purpose: fulfill_order

SupportTicket
  id: T-56
  order_ref: O-128
  assigned_staff_subject_ref: subject_C
  purpose: customer_support
```

Các mã `subject_A/B/C` ở đây chỉ là ký hiệu mô phỏng. **Không suy ra rằng mọi hệ thống phải tạo một bảng định danh tập trung cho mọi người**: cách lưu định danh phải phù hợp kiến trúc, rủi ro và nguyên tắc thu thập tối thiểu. Hệ thống thực tế còn cần quyền truy cập theo vai trò/ngữ cảnh; thông tin liên kết không có nghĩa An được xem tất cả dữ liệu của Bình hoặc Chi.

Khi lập API xử lý quyền dữ liệu, không nên giả định `requester_user_id == subject_id` là đủ cho mọi tình huống. Có những chủ thể không có tài khoản, người nhận hàng được nhập hộ hoặc đại diện hợp lệ. Ngược lại, người có tài khoản cũng có thể không được phép lấy dữ liệu của một chủ thể khác. Cần kiểm chứng **danh tính, quan hệ, thẩm quyền và phạm vi dữ liệu** trước khi thực hiện.

### 9.3. Đừng để mô hình dữ liệu tạo ra khả năng truy cập chéo

Ví dụ về quy tắc phân quyền ở mức giả mã:

```pseudo
function handleSubjectAccessRequest(request):
    requester = verifyIdentityWithProportionateChecks(request)
    scope = validateAuthorityAndApplicableRights(
        requester,
        request.targetSubject,
        request.requestedData
    )
    if scope.isNotAuthorized:
        return safeResponseWithoutDisclosingThirdPartyData()

    records = findRelatedRecordsAcrossApprovedSystems(scope)
    records = applyExceptionsAndProtectOtherSubjects(records, scope)
    result = fulfillApplicableRequest(records, scope)
    recordMinimalAuditEvidence(result)
    return secureResponse(result)
```

Đây là **giả mã về trách nhiệm thiết kế**, không phải thuật toán đủ để tự động đáp ứng mọi nghĩa vụ pháp lý. Bước xác minh, phạm vi xử lý, ngoại lệ, thời hạn phản hồi và bằng chứng cần theo quy định cũng như quy trình của tổ chức.

## 10. Dữ liệu nhạy cảm, suy luận và xử lý quy mô lớn ảnh hưởng thế nào?

“Chủ thể dữ liệu” trả lời **ai**; loại dữ liệu và bối cảnh trả lời **mức độ tác động**. Cùng một cá nhân có thể bị xử lý email liên hệ thông thường, dữ liệu sức khỏe, vị trí chi tiết, thông tin tài chính hoặc nhãn suy luận về hành vi. Nhóm dữ liệu được coi là nhạy cảm và mức bảo vệ bổ sung phụ thuộc khung pháp lý, nhưng tác động thực tế đối với cá nhân luôn cần được xem xét.

Các dấu hiệu cần đánh giá sâu hơn gồm:

- **Dữ liệu nhạy cảm theo ngữ cảnh:** hồ sơ sức khỏe, thông tin tài chính, sinh trắc học, dữ liệu có thể gây bất lợi nghiêm trọng nếu lộ hoặc dùng sai.
- **Suy luận và lập hồ sơ (*profiling*):** hệ thống gán nhãn, điểm, khả năng dự đoán cho một người; nhãn được tạo ra vẫn có thể phản ánh cá nhân.
- **Liên kết nhiều nguồn:** dữ liệu ban đầu có vẻ ít nhận diện nhưng khi ghép với vị trí, thời gian, hành vi hoặc kho khác lại có thể xác định người.
- **Quy mô hoặc tính hệ thống:** theo dõi nhiều người, trong thời gian dài, tại nhiều ngữ cảnh có thể làm tăng rủi ro.
- **Nhóm bị ảnh hưởng dễ chịu bất lợi:** trẻ em hoặc người phụ thuộc vào dịch vụ có thể có ít khả năng kiểm soát thực tế.

Khi có dấu hiệu như vậy, Product, Security, Engineering và Legal/Privacy nên cùng đánh giá **sự cần thiết, tính tương xứng, phương án giảm dữ liệu, minh bạch, kiểm soát truy cập, lưu giữ và rủi ro với cá nhân**. Một số bối cảnh đòi hỏi PIA/DPIA hoặc biện pháp khác theo luật áp dụng; không mặc định mọi xử lý đều phải dùng cùng một mẫu đánh giá.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Chỉ người tạo tài khoản mới là chủ thể.” | Bỏ quên khách vãng lai, người nhận hàng, người trong ảnh, người được nhắc tên. | Kiểm kê nhóm chủ thể theo **mọi nguồn và hoạt động xử lý**, không chỉ theo bảng người dùng. |
| “Tôi chỉ lưu mã người dùng nên không có dữ liệu cá nhân.” | Bỏ sót khả năng tái liên kết và theo dõi. | Đánh giá khóa ánh xạ, dữ liệu kết hợp và khả năng nhận dạng trong bối cảnh. |
| “Người nhập dữ liệu có quyền quyết định toàn bộ dữ liệu đó.” | Có thể tiết lộ hoặc xử lý vượt quyền đối với người khác. | Xác minh ai được dữ liệu phản ánh, quyền đại diện và phạm vi xử lý. |
| “Thông tin nhân viên công ty khác là dữ liệu doanh nghiệp.” | Không nhận diện dữ liệu cá nhân trong CRM, hợp đồng hoặc email. | Xem trường thông tin có gắn với người xác định hay không. |
| “Dữ liệu mô hình dự đoán không phải dữ liệu cá nhân.” | Bỏ qua tác động của nhãn, điểm hoặc quyết định liên quan cá nhân. | Kiểm kê dữ liệu suy luận và mục đích sử dụng nó. |
| “Một yêu cầu xóa chỉ cần `DELETE FROM users`.” | Dữ liệu tồn tại trong log, cache, đơn hàng, ticket, bản sao và nhà cung cấp. | Theo dấu quan hệ chủ thể–dữ liệu xuyên các kho; xét điều kiện xóa và ngoại lệ. |
| “Ai có email xác thực đều có quyền xem mọi dữ liệu liên quan.” | Lộ thông tin của người khác trong đơn hàng, hội thoại, ảnh nhóm. | Kiểm tra thẩm quyền, giới hạn phạm vi, che thông tin của chủ thể khác khi cần. |
| “Dữ liệu đã tổng hợp luôn hoàn toàn ẩn danh.” | Có thể tái nhận diện nhóm nhỏ hoặc kết hợp với nguồn khác. | Đánh giá kích thước nhóm, độ chi tiết, dữ liệu bổ trợ và rủi ro suy luận. |

## 12. Bài tập tình huống

### Bài tập A — Phân loại chủ thể trong một hệ thống tuyển dụng

Hệ thống tuyển dụng lưu CV ứng viên, email của người giới thiệu, ghi chú của người phỏng vấn, điểm đánh giá từ công cụ hỗ trợ sàng lọc và nhật ký đăng nhập của nhân viên HR.

**Yêu cầu:**

1. Liệt kê tất cả nhóm chủ thể dữ liệu, kể cả người không có tài khoản tuyển dụng.
2. Với từng loại dữ liệu, đánh dấu nguồn tạo: chủ thể cung cấp, người khác cung cấp hay hệ thống suy luận/tạo ra.
3. Chỉ ra ba điểm có thể phát sinh dữ liệu của nhiều chủ thể cùng lúc.
4. Mô tả cách tiếp nhận một yêu cầu xem dữ liệu từ ứng viên mà vẫn cân nhắc thông tin của người giới thiệu và người đánh giá.
5. Đề xuất hai thay đổi giúp giảm thu thập hoặc rủi ro chia sẻ dữ liệu.

**Gợi ý đáp án:** Ít nhất cần xét ứng viên, người giới thiệu, người phỏng vấn và nhân viên HR; điểm đánh giá suy luận có thể liên quan đến ứng viên; CV/ghi chú/email có thể chứa thông tin nhiều người. Việc trả lời yêu cầu cần xác minh và áp dụng phạm vi quyền, ngoại lệ cũng như bảo vệ dữ liệu của người thứ ba theo khung áp dụng.

### Bài tập B — Mã định danh có thật sự vô danh?

Một dashboard hiển thị các sự kiện gồm `visitor_93af`, thời điểm nhấp chuột, loại thiết bị, trang đã xem. Nhóm phân tích nói dữ liệu “ẩn danh” vì không có tên hoặc email. Tuy nhiên, một hệ thống khác lưu bảng ánh xạ `visitor_93af` với tài khoản có email.

**Yêu cầu:** Phân tích dữ liệu có thể liên quan đến ai, vì sao xóa cột email chưa đủ và đề xuất ba biện pháp giảm rủi ro. Cân nhắc giới hạn thời gian giữ, quyền truy cập bảng ánh xạ, hạn chế độ chi tiết hoặc tổng hợp sự kiện, cùng khả năng xóa khi người dùng có quyền yêu cầu.

**Gợi ý đáp án:** Khi hệ thống có thể liên kết mã với tài khoản, không nên tự kết luận dữ liệu đã ẩn danh; chủ thể là cá nhân gắn tài khoản. Có thể giảm định danh và khả năng liên kết, áp dụng thời hạn giữ có căn cứ, hạn chế truy cập và xem xét phân tích tổng hợp nếu đủ đáp ứng mục đích.

### Bài tập C — Thiết kế luồng quyền dữ liệu cho người không có tài khoản

Một khách nhận hàng chưa đăng ký ứng dụng muốn sửa số điện thoại giao hàng. Họ cung cấp mã đơn hàng do người mua chuyển. Nhóm hỗ trợ có thể tìm đơn, nhưng đơn còn chứa thông tin thanh toán và lịch sử mua của người mua.

**Yêu cầu:** Thiết kế quy trình xác minh phù hợp cho yêu cầu sửa thông tin người nhận; mô tả **thông tin nào không được trả ra** chỉ vì người yêu cầu biết mã đơn; xác định nhóm nào cần tham gia nếu việc sửa ảnh hưởng đối tác giao nhận. Không mặc định mọi yêu cầu phải được chấp thuận nếu chưa xác minh điều kiện pháp lý hoặc thẩm quyền.

**Gợi ý đáp án:** Cần xác minh quan hệ với thông tin nhận hàng bằng phương thức tương xứng; chỉ xử lý dữ liệu liên quan trong phạm vi quyền; không tiết lộ phương thức thanh toán, giá trị đơn hàng hoặc dữ liệu riêng của người mua; cập nhật nơi nhận dữ liệu liên quan khi được phép và cần thiết.

## 13. Checklist khi bổ sung một loại dữ liệu hoặc tính năng

Trước khi ra mắt một biểu mẫu, SDK, hoạt động phân tích, kênh hỗ trợ hoặc nhà cung cấp mới, kiểm tra:

- [ ] Đã liệt kê **tất cả nhóm chủ thể**, gồm người không có tài khoản và người được bên khác nhắc đến chưa?
- [ ] Đã xác định dữ liệu cá nhân trực tiếp, gián tiếp, bút danh và dữ liệu suy luận chưa?
- [ ] Mục đích và tính cần thiết của từng nhóm dữ liệu đã được Product mô tả cụ thể chưa?
- [ ] Đã xem xét phương án không thu hoặc giảm khả năng nhận diện cá nhân chưa?
- [ ] Legal/Privacy đã xác minh nghĩa vụ, căn cứ, thông báo và quyền theo khung áp dụng chưa?
- [ ] Đã biết dữ liệu đến từ đâu và đi đâu, gồm log, công cụ phân tích, bên thứ ba và bản sao chưa?
- [ ] Đã mô tả việc xử lý khi **người yêu cầu khác chủ tài khoản** hoặc khi **một bản ghi chứa nhiều người** chưa?
- [ ] Biện pháp xác minh, phân quyền, che dữ liệu và kiểm tra quyền đại diện có tương xứng chưa?
- [ ] Đã xác định thời hạn lưu, điều kiện xóa và cách xử lý dữ liệu trong hệ thống phụ chưa?
- [ ] Đã đánh giá tác động đối với chủ thể có nguy cơ cao, và có đầu mối theo dõi rủi ro còn lại chưa?

Checklist nhằm phát hiện điểm cần xử lý; dấu tích không tự chứng minh tuân thủ hoặc thay thế đánh giá của người có thẩm quyền.

## 14. Câu hỏi tự kiểm tra cuối bài

1. Vì sao một người không có tài khoản vẫn có thể là chủ thể dữ liệu?
2. Một mã thiết bị không chứa tên nhưng có thể liên kết với lịch sử hoạt động. Bạn sẽ đánh giá như thế nào?
3. Người mua và người nhận khác nhau. Ai là chủ thể của dữ liệu đơn hàng?
4. Chủ thể dữ liệu khác bên quyết định mục đích xử lý ở điểm nào?
5. Vì sao dữ liệu dự đoán do AI tạo ra có thể vẫn là dữ liệu cá nhân?
6. Khi nhận yêu cầu truy cập một ticket có thông tin ba người, bạn cần kiểm tra điều gì trước khi cung cấp?
7. Một ứng dụng lưu dữ liệu người dùng ở log, kho phân tích và nhà cung cấp. Những nơi đó ảnh hưởng thế nào đến thực thi quyền và xóa?
8. Có thể áp dụng cùng quyền, thời hạn và thủ tục cho mọi cá nhân ở mọi quốc gia không? Vì sao?

**Định hướng tự đối chiếu:** Một câu trả lời đạt yêu cầu phải xác định **cá nhân cụ thể hoặc nhóm cá nhân bị phản ánh**, chỉ ra khả năng nhận diện theo bối cảnh, phân biệt người cung cấp với chủ thể, xét dữ liệu của người khác, mô tả mục đích và vòng đời, đồng thời chỉ rõ điều kiện pháp lý cần xác minh thay vì tự khẳng định.

## 15. Ghi nhớ

**Chủ thể dữ liệu là con người mà thông tin liên quan đến**, kể cả khi họ không tự nhập dữ liệu, không đăng nhập hoặc không xuất hiện bằng họ tên trong bản ghi. Bảo vệ quyền riêng tư bắt đầu từ việc nhận diện đúng tất cả những con người có thể bị tác động, sau đó xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền theo quy định áp dụng và kiểm soát việc sử dụng, chia sẻ, lưu giữ, xóa dữ liệu trong toàn bộ hệ thống.

Khi đối diện với một trường dữ liệu mới, hãy hỏi theo thứ tự: **“Nó liên quan đến ai? Có thể nhận diện bằng cách nào? Được xử lý để làm gì? Ai được tiếp cận? Người ấy có thể được thông tin và thực hiện quyền ra sao? Khi nào và bằng cách nào việc xử lý kết thúc?”**. Trả lời được sáu câu hỏi này bằng bằng chứng là nền tảng để áp dụng *Privacy by Design* và đánh giá tác động quyền riêng tư một cách có ý nghĩa.
