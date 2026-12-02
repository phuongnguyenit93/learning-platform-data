# Thông báo tại thời điểm thu thập

Một ứng dụng học tập hiển thị biểu mẫu đăng ký gồm email, tên và phòng ban. Bên dưới biểu mẫu chỉ có liên kết “Chính sách quyền riêng tư” dài hàng chục trang. Trong khi đó, hệ thống còn tự gửi mã thiết bị, thời điểm truy cập và sự kiện sử dụng cho một SDK phân tích. Người học có thể không biết dữ liệu nào đã được thu, vì sao cần thu và ai sẽ nhận dữ liệu trước khi họ nhấn **Đăng ký**.

Đây là vấn đề của **thông báo tại thời điểm thu thập** (*notice at collection*, hay *just-in-time privacy notice*): đưa thông tin quyền riêng tư **đúng nơi, đúng thời điểm và đủ dễ hiểu** để cá nhân có thể nhận biết hoạt động xử lý dữ liệu liên quan đến mình.

Bài học thuộc chương **Thông báo quyền riêng tư** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung kết nối việc thông báo minh bạch với toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa thu thập, cơ sở xử lý, *Privacy by Design*, lựa chọn và quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

> **Giới hạn pháp lý:** Nghĩa vụ cung cấp thông tin, nội dung bắt buộc, thời điểm, phương thức, trường hợp miễn trừ và ngôn ngữ thông báo khác nhau theo pháp luật áp dụng, loại dữ liệu, quan hệ với cá nhân và cách thu thập trực tiếp hoặc gián tiếp. Bài này hướng dẫn cách thiết kế và kiểm soát thực tế; ví dụ không thay thế việc xác định nghĩa vụ cụ thể theo quy định hiện hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục đích của thông báo ngay tại điểm thu thập và vì sao một liên kết chính sách chung thường chưa đủ.
2. Phân biệt **thông báo**, **cơ sở xử lý**, **sự đồng ý** và **lựa chọn** trong giao diện sản phẩm.
3. Xác định điểm cần thông báo trong biểu mẫu, app, API, SDK, thiết bị, tệp đính kèm và luồng thu dữ liệu gián tiếp.
4. Thiết kế thông báo nhiều lớp với phần ngắn dễ thấy và phần chi tiết dễ truy cập, phản ánh đúng hoạt động xử lý thực tế.
5. Lập bản đồ mục đích, trường dữ liệu, bên nhận, thời hạn và quyền chủ thể để kiểm tra tính đầy đủ của thông báo.
6. Thiết lập quy trình phiên bản hóa, kiểm thử thời điểm hiển thị, cập nhật khi thay đổi và bằng chứng trách nhiệm giải trình.
7. Phân tích các tình huống khó: thu thập tự động trước khi người dùng bấm gửi, dữ liệu của người thứ ba, trẻ em và việc thay đổi mục đích.

## 2. Thông báo tại thời điểm thu thập là gì?

### 2.1. Ý nghĩa cốt lõi

**Thông báo tại thời điểm thu thập** là việc cung cấp cho người có dữ liệu những thông tin cần thiết về hoạt động thu thập và xử lý khi họ sắp cung cấp, đang cung cấp hoặc khi hệ thống bắt đầu nhận dữ liệu, theo yêu cầu về thời điểm và nội dung của pháp luật áp dụng.

Trong thiết kế sản phẩm, thông báo không chỉ là một văn bản pháp lý. Nó là **một phần của trải nghiệm ra quyết định**: người dùng hiểu vì sao hệ thống hỏi thông tin, trường nào cần, mục đích gì, có lựa chọn nào và nên liên hệ đâu khi muốn biết thêm hoặc thực hiện quyền.

Ví dụ ngắn cạnh trường email:

> Chúng tôi dùng email để tạo và bảo vệ tài khoản học tập, đồng thời gửi thông tin cần thiết về khóa học. Xem chi tiết về dữ liệu, bên nhận, thời hạn lưu và quyền của bạn trong thông báo quyền riêng tư.

Ví dụ trên chỉ nhằm minh họa cách đưa nội dung đến gần thời điểm thu. Nội dung cuối cùng còn tùy hoạt động thực tế và yêu cầu pháp luật áp dụng. Nếu cùng email còn dùng cho quảng cáo tùy chọn, cần giải thích và xử lý mục đích đó riêng, không để người dùng tự suy ra.

### 2.2. Ba thuộc tính của một thông báo hữu ích

| Thuộc tính | Ý nghĩa | Cách kiểm tra |
| --- | --- | --- |
| **Đúng thời điểm** | Người có dữ liệu nhận được thông tin khi quyết định cung cấp hoặc khi hoạt động thu bắt đầu, theo quy định áp dụng. | Có SDK gửi dữ liệu trước khi thông báo xuất hiện không? |
| **Đúng ngữ cảnh** | Thông tin gắn với trường, tính năng hoặc cảm biến thực sự thu dữ liệu. | Lời giải thích cạnh nút bật vị trí có mô tả đúng việc dùng vị trí không? |
| **Đủ rõ, đủ tìm được** | Nội dung chủ chốt dễ hiểu; phần chi tiết có thể truy cập bằng cách hợp lý. | Người dùng có biết mục đích, bên nhận quan trọng và nơi hỏi về quyền không? |

Một tài liệu đúng về mặt câu chữ nhưng **hiển thị quá muộn** có thể không đáp ứng được mục tiêu minh bạch. Ngược lại, một lời nhắc rất đẹp mà bỏ sót bên nhận, mục đích quan trọng hoặc thời hạn cũng chưa đầy đủ.

### 2.3. Thông báo khác với một lời hứa chung chung

“Chúng tôi tôn trọng quyền riêng tư” là một cam kết giá trị, không giải thích cụ thể dữ liệu nào được thu hoặc dùng để làm gì.

“Tất cả dữ liệu được dùng để cải thiện dịch vụ” quá rộng nếu không chỉ rõ hoạt động.

Một thông báo tốt cần giúp trả lời **ai thu – thu gì – vì sao – dùng/chia sẻ thế nào – giữ đến khi nào – người có dữ liệu có thể làm gì**.

## 3. Thông báo, sự đồng ý và cơ sở xử lý: ba vấn đề khác nhau

Một sai lầm phổ biến là dùng câu “Bằng cách tiếp tục, bạn đồng ý với Chính sách quyền riêng tư” như thể câu đó vừa là thông báo đầy đủ, vừa xác lập mọi căn cứ pháp lý, vừa cho phép mọi mục đích tương lai.

Thực tế cần phân biệt:

| Khái niệm | Trả lời câu hỏi | Vai trò trong thiết kế |
| --- | --- | --- |
| **Thông báo quyền riêng tư** | Dữ liệu đang được xử lý như thế nào? | Cung cấp thông tin minh bạch phù hợp về hoạt động thực tế. |
| **Cơ sở xử lý** | Vì sao hoạt động có căn cứ theo pháp luật áp dụng? | Được đánh giá riêng theo mục đích, loại dữ liệu và điều kiện. |
| **Sự đồng ý** | Cá nhân có đưa ra lựa chọn hợp lệ cho mục đích sử dụng căn cứ này không? | Nếu là căn cứ phù hợp, cần cơ chế xin, ghi nhận và quản lý/rút lại theo quy định. |
| **Lựa chọn sản phẩm** | Người dùng có thể bật, tắt hoặc cấu hình gì? | Có thể hỗ trợ quyền hoặc sở thích, nhưng không tự chứng minh cơ sở xử lý. |

**Thông báo không tự tạo ra quyền xử lý.** Hiển thị chính sách không đồng nghĩa cá nhân đã đồng ý hợp lệ. Một checkbox được tích cũng không tự giải quyết các điều kiện về sự cần thiết, mục đích, chia sẻ, lưu giữ và bảo vệ.

Ngược lại, **không phải mọi hoạt động xử lý đều dựa trên sự đồng ý**. Tùy pháp luật và bối cảnh có thể tồn tại căn cứ khác. Việc giải thích minh bạch thường vẫn cần được xem xét ngay cả khi hoạt động không lấy sự đồng ý làm căn cứ.

### 3.1. Ví dụ: hai mục đích dùng cùng email

- **Mục đích A:** tạo tài khoản và gửi thông báo bắt buộc liên quan đến khóa học, được đánh giá theo căn cứ phù hợp.
- **Mục đích B:** gửi bản tin giới thiệu chương trình mới, là hoạt động riêng cần đánh giá căn cứ, thông tin và cơ chế lựa chọn phù hợp.

Không nên gộp hai mục đích vào một dòng “Email của bạn giúp chúng tôi liên hệ khi cần” rồi dùng dữ liệu cho cả marketing.

### 3.2. Không thiết kế lựa chọn gây hiểu nhầm

Thông báo minh bạch không phải là màn hình ép người dùng nhấn nút “Đồng ý” với tất cả hoạt động. Nếu có mục đích tùy chọn, giao diện nên thể hiện rõ mục đích đó, các lựa chọn thực sự có và hệ quả tương ứng. Không dùng màu sắc, độ nổi bật, việc giấu nút từ chối hoặc diễn đạt gây áp lực để làm người dùng khó lựa chọn.

## 4. Xác định các điểm thu thập thực tế

Một bài học quan trọng của *Privacy by Design* là **điểm thu thập không nhất thiết trùng nút Gửi**. Trước khi người dùng nhập xong biểu mẫu, ứng dụng đã có thể kết nối dịch vụ phân tích hoặc ghi sự kiện thiết bị.

### 4.1. Bản đồ kênh thu thập

| Điểm thu | Dữ liệu có thể xuất hiện | Vị trí hoặc thời điểm cần đánh giá thông báo |
| --- | --- | --- |
| Form tạo tài khoản | Tên, email, số điện thoại, vai trò. | Gần các trường và trước/tại thao tác gửi theo yêu cầu áp dụng. |
| Form hỗ trợ | Nội dung tự do, ảnh, file, dữ liệu người khác. | Trước khi gửi; nhắc giảm dữ liệu không cần và liên kết thông tin chi tiết. |
| Bật định vị/ghi âm/camera | Vị trí, âm thanh, hình ảnh và metadata. | Khi người dùng chuẩn bị bật quyền hoặc tính năng; phân biệt quyền hệ điều hành với nghĩa vụ thông báo của dịch vụ. |
| SDK phân tích khi mở app | IP, ID phiên, thiết bị, sự kiện sử dụng. | Kiểm tra trước khi SDK thu lần đầu, không chỉ khi tạo tài khoản. |
| Cookie/công nghệ theo dõi | ID trình duyệt, sự kiện, tương tác. | Xác định yêu cầu thông tin và lựa chọn theo từng quy định áp dụng trước khi kích hoạt khi cần. |
| Đăng nhập qua bên thứ ba | Định danh, email, hồ sơ hoặc token. | Trước hoặc tại luồng nhận dữ liệu theo điều kiện phù hợp; mô tả bên tham gia. |
| Tải tệp và nhập hàng loạt | Nhiều hồ sơ, nội dung tự do, metadata. | Trước lúc tải lên; yêu cầu người gửi kiểm tra dữ liệu của người khác. |
| API cho đối tác | Hồ sơ chuyển qua tích hợp. | Phân tích nghĩa vụ minh bạch của từng bên và nguồn thu gián tiếp. |
| Thiết bị thông minh | Cảm biến, vị trí, lịch sử hoạt động. | Ngay tại chức năng, giao diện điều khiển hoặc kênh phù hợp với thiết bị không có màn hình. |
| Điểm thu ngoại tuyến | Biểu mẫu giấy, QR, đăng ký tại sự kiện. | Tại khu vực thu, trên phiếu hoặc kênh tương đương phù hợp. |

### 4.2. Phân biệt thu trực tiếp và thu gián tiếp

**Thu trực tiếp:** người có dữ liệu tự điền, nói, tải tệp hoặc thực hiện thao tác dẫn tới dữ liệu liên quan đến họ được tiếp nhận.

**Thu gián tiếp:** dữ liệu được nhận từ người khác, trường học, đối tác, nguồn công khai, cơ sở dữ liệu liên kết hoặc suy luận từ các hoạt động khác.

Trong nhiều khung pháp lý, việc thu gián tiếp có những **quy tắc thời điểm, nội dung hoặc ngoại lệ thông báo riêng**. Vì vậy, không tự khẳng định mọi trường hợp đều phải thông báo ngay tại cùng một thời điểm như biểu mẫu thu trực tiếp, hoặc rằng người gửi dữ liệu đã thông báo thay đủ cho mọi chủ thể. Cần xác định trách nhiệm các bên và yêu cầu pháp luật áp dụng.

### 4.3. Dữ liệu do ứng dụng tự tạo cũng cần xem xét

Mã thiết bị, chỉ số rủi ro, lịch sử xem bài, nhóm hành vi hoặc điểm dự báo có thể liên quan đến một cá nhân dù người dùng không chủ động gõ chúng vào form. Thông báo cần phản ánh **hoạt động thu và xử lý thực tế**, không chỉ danh sách các trường hiển thị trên giao diện.

## 5. Nội dung nào cần xuất hiện trong thông báo?

Pháp luật áp dụng quyết định danh mục bắt buộc. Trong thực hành, nên xây một **bản đồ thông tin** để nhóm sản phẩm và bộ phận phụ trách quyền riêng tư kiểm tra từng hoạt động.

| Nhóm thông tin | Câu hỏi của người dùng | Ví dụ cách trình bày |
| --- | --- | --- |
| Đơn vị chịu trách nhiệm | Ai thu và quyết định mục đích? | Tên đơn vị vận hành và kênh liên hệ phù hợp. |
| Loại dữ liệu | Hệ thống thu thông tin gì? | Email, mã tài khoản, tiến độ học; hoặc vị trí khi bật tính năng định vị. |
| Mục đích | Dùng để làm gì? | Lưu vị trí bài đang học để tiếp tục buổi sau. |
| Cơ sở xử lý khi phải nêu | Vì sao được xử lý? | Mô tả căn cứ đã được đánh giá theo luật áp dụng; không bịa nhãn căn cứ. |
| Bắt buộc/tùy chọn | Tôi có phải cung cấp không? | Trường cần để tạo tài khoản và trường có thể bỏ qua. |
| Hệ quả không cung cấp | Nếu từ chối thì sao? | Không dùng được tính năng phụ thuộc dữ liệu, nhưng vẫn dùng phần dịch vụ không phụ thuộc nếu có. |
| Bên nhận | Ai có thể truy cập hoặc nhận tiếp? | Nhà cung cấp hạ tầng hoặc dịch vụ thông báo theo phạm vi thực tế. |
| Chuyển dữ liệu | Dữ liệu được xử lý ở đâu, có chuyển sang khu vực khác không? | Thông tin cần thiết theo quy định áp dụng về nơi xử lý/chuyển dữ liệu. |
| Thời hạn | Giữ đến khi nào? | Khoảng thời gian hoặc tiêu chí hết hạn cụ thể theo chính sách được duyệt. |
| Quyền của chủ thể | Tôi có quyền yêu cầu gì và bằng cách nào? | Kênh liên hệ, lựa chọn và quyền theo điều kiện áp dụng. |
| Quyết định tự động khi áp dụng | Dữ liệu có dùng để chấm điểm hoặc ra quyết định liên quan đến tôi? | Giải thích phù hợp về mục đích, hệ quả, quyền và kiểm soát theo luật. |
| Nguồn dữ liệu gián tiếp | Tổ chức nhận thông tin của tôi từ đâu? | Nhóm nguồn hoặc nguồn cụ thể theo nghĩa vụ áp dụng. |
| Thay đổi và phiên bản | Điều gì thay đổi so với trước? | Ngày/phiên bản và cách thông báo thay đổi quan trọng. |

**Không phải mọi dòng đều luôn bắt buộc ở mọi quốc gia hay giao diện.** Mục tiêu của bảng là tránh bỏ quên thông tin đáng kể; nội dung và cách trình bày cuối cùng phải phù hợp nghĩa vụ pháp lý và bối cảnh.

### 5.1. Ưu tiên thông tin cần để hiểu tại điểm thu

Ở nơi người dùng đang chọn cung cấp một loại dữ liệu, nên đặc biệt rõ:

- **Dữ liệu vừa được hỏi sẽ dùng cho mục đích cụ thể nào.**
- **Trường đó có thực sự cần cho tính năng hay là tùy chọn.**
- **Có hoạt động chia sẻ hoặc sử dụng nào có ý nghĩa đặc biệt đối với lựa chọn không.**
- **Có thể tìm toàn bộ thông báo và kênh liên hệ ở đâu.**

Không nên rút gọn đến mức người dùng không thể hiểu hoạt động quan trọng; cũng không nên nhồi toàn bộ bản mô tả dài vào một tooltip khó đọc.

### 5.2. Cẩn trọng với câu khẳng định tuyệt đối

Những câu như “không bao giờ chia sẻ dữ liệu” hoặc “xóa ngay lập tức ở mọi nơi” có thể không đúng nếu dịch vụ dùng nhà cung cấp hạ tầng, có bản sao lưu hoặc phải giữ theo nghĩa vụ pháp lý.

Chỉ tuyên bố điều mà nhóm vận hành **có thể chứng minh bằng kiến trúc và chính sách thực tế**. Nếu thời hạn được mô tả bằng tiêu chí, tiêu chí đó phải đủ cụ thể và đã được xác định.

## 6. Thông báo nhiều lớp và thông báo theo ngữ cảnh

**Thông báo nhiều lớp** (*layered notice*) kết hợp một đoạn ngắn dễ thấy ở điểm thu với tài liệu chi tiết có cấu trúc rõ ràng. Cách này giúp người dùng hiểu ngay nội dung quan trọng và vẫn có thể xem các nghĩa vụ/thông tin sâu hơn.

### 6.1. Ba lớp có thể thiết kế

| Lớp | Nơi xuất hiện | Nội dung điển hình |
| --- | --- | --- |
| Lớp 1: tại điểm thu | Bên cạnh trường, nút, popup đúng thời điểm, bảng cài đặt. | Dữ liệu, mục đích trực tiếp, tính bắt buộc hoặc tùy chọn và đường dẫn xem thêm. |
| Lớp 2: tóm tắt theo hoạt động | Màn hình giải thích ngắn, bảng “Dữ liệu của tôi”. | Nhóm dữ liệu, bên nhận, thời hạn, lựa chọn, quyền và các thông tin thiết yếu khác. |
| Lớp 3: tài liệu đầy đủ | Trung tâm quyền riêng tư hoặc trang chính sách có thể truy cập. | Thông tin chi tiết theo yêu cầu pháp luật, vai trò, quy trình, liên hệ, hiệu lực và phiên bản. |

**Một liên kết tới lớp 3 không tự thay thế nội dung bắt buộc phải cung cấp tại lớp 1 hoặc lớp 2** nếu pháp luật yêu cầu. Ngược lại, thiết kế nhiều lớp phải tránh mâu thuẫn: lớp 1 nói “chỉ gửi email giao dịch” nhưng lớp 3 lại mô tả email còn được dùng cho quảng cáo mặc định.

### 6.2. Ví dụ giao diện đăng ký tài khoản

~~~text
Tạo tài khoản học tập

Email *       [________________________]
              Dùng để đăng nhập, bảo vệ tài khoản
              và nhận thông báo cần thiết về khóa học.
              [Xem thông tin quyền riêng tư]

Tên hiển thị * [________________________]
              Hiển thị trong tài khoản học tập của bạn.

Nhận bản tin khóa học mới (tùy chọn)
[ ] Tôi muốn nhận bản tin giới thiệu khóa học.
    [Tìm hiểu dữ liệu được dùng cho bản tin]

[ Tạo tài khoản ]
~~~

Mẫu chỉ minh họa cấu trúc. Hoạt động nào dựa trên sự đồng ý, hoạt động nào bắt buộc, nội dung cần hiển thị, cách ghi nhận lựa chọn và liệu có được gộp một số thông báo hay không phải được xác định theo bối cảnh pháp lý và nghiệp vụ cụ thể.

### 6.3. Ví dụ thông báo khi bật vị trí

~~~text
Bật gợi ý khóa học theo khu vực?

Nếu bạn bật tính năng, ứng dụng sẽ sử dụng
vị trí ở mức cần thiết để tìm lớp gần bạn.
Bạn có thể bỏ qua và tìm khóa học theo thành phố.

[Tìm hiểu cách sử dụng vị trí]

[Không bật]       [Tiếp tục]
~~~

Sau giao diện đó, hệ điều hành có thể hiện hộp thoại xin quyền vị trí. **Hộp thoại quyền của hệ điều hành không tự thay thế thông báo quyền riêng tư của nhà cung cấp dịch vụ**. Cần kiểm tra hệ thống thu vị trí khi nào, độ chính xác nào và có tiếp tục thu ở nền hay không.

### 6.4. Nội dung phải phù hợp khả năng tiếp cận

Cân nhắc ngôn ngữ, độ tuổi, khả năng đọc, trình đọc màn hình, bàn phím, tương phản, kích thước chữ và thiết bị màn hình nhỏ. Không giấu thông tin quan trọng trong icon không có nhãn, hover chỉ dùng được bằng chuột hoặc liên kết hỏng trên điện thoại.

## 7. Xác định thời điểm bằng dòng chảy dữ liệu thực tế

Một biểu mẫu có thể hiện thông báo trước khi gửi, nhưng **hệ thống đã thu dữ liệu từ trước** qua auto-save, analytics, session replay hoặc SDK. Do đó, nhóm phải kiểm tra thời điểm **dữ liệu thật sự rời thiết bị, được ghi nhận hoặc được bên thứ ba nhận**.

~~~mermaid
flowchart TD
    A["Mở màn hình hoặc kích hoạt tính năng"] --> B["Xác định mọi điểm phát sinh/thu dữ liệu"]
    B --> C["Đối chiếu mục đích và nghĩa vụ thông báo"]
    C --> D{"Người dùng đã được thông tin đúng lúc?"}
    D -- "Chưa" --> E["Chặn hoặc điều chỉnh luồng thu khi cần; thiết kế thông báo"]
    D -- "Có" --> F["Tiếp nhận dữ liệu trong phạm vi đã đánh giá"]
    E --> G["Kiểm tra UX + API + SDK + gateway"]
    G --> D
    F --> H["Áp dụng căn cứ, lựa chọn, phân quyền và lưu giữ"]
    H --> I["Giám sát thay đổi dữ liệu/mục đích/bên nhận"]
    I --> J{"Có thay đổi đáng kể?"}
    J -- "Có" --> C
    J -- "Không" --> H
~~~

Sơ đồ là mô hình quản trị; một số loại thu thập có thời điểm và điều kiện pháp lý đặc thù. **Không suy ra rằng mọi SDK đều phải dừng trong mọi trường hợp**; cần đánh giá loại dữ liệu, mục đích và nghĩa vụ áp dụng trước khi quyết định kỹ thuật.

### 7.1. Các câu hỏi kiểm thử thời điểm

1. Khi tải trang lần đầu, những request nào đã được gửi?
2. Có dữ liệu nào được lưu ngay khi gõ (auto-save), trước khi nhấn gửi không?
3. SDK có tạo định danh hoặc gửi event trước khi giao diện thông báo xuất hiện không?
4. Khi nhấn từ chối một mục đích tùy chọn, request liên quan còn được gửi không?
5. Khi mở deeplink vào giữa luồng, người dùng có bỏ qua màn hình thông báo không?
6. Khi app hoạt động ngoại tuyến rồi đồng bộ, thời điểm thu và thông báo có được quản lý phù hợp không?
7. Có màn hình hoặc hệ thống nào chỉ hiện thông báo sau khi dữ liệu đã tải xong không?
8. Mỗi lần thêm sự kiện, endpoint hoặc SDK mới có bước đánh giá lại không?

Một test UI chỉ chụp màn hình chưa đủ. Cần kiểm tra **request mạng, log phát sinh và cấu hình thực tế** để biết việc thu có diễn ra trước thông báo hay không.

## 8. Những tình huống thu thập đặc biệt

### 8.1. SDK phân tích và telemetry

SDK có thể tự động thu IP, đặc tính thiết bị, sự kiện mở app, ID cài đặt, route hoặc thao tác. Nếu thông báo chỉ mô tả “dữ liệu người dùng nhập”, nội dung có thể bỏ sót một phần xử lý quan trọng.

Kiểm soát phù hợp gồm lập danh mục SDK, nhóm dữ liệu thực tế, mục đích, bên nhận, cơ chế lựa chọn khi cần, thời hạn và thời điểm khởi chạy. Việc tích hợp một thư viện “miễn phí” không miễn nghĩa vụ đối với dữ liệu được gửi tới nhà cung cấp.

### 8.2. Cookie và công nghệ tương tự

Không nên chỉ viết “Trang web sử dụng cookie” khi những công nghệ đó có chức năng khác nhau như duy trì phiên, đo lường, cá nhân hóa hoặc quảng cáo. Tùy pháp luật, có thể cần thông tin và/hoặc lựa chọn trước khi kích hoạt một số loại công nghệ. Những hoạt động dùng chung tên “cookie” không mặc nhiên có cùng điều kiện xử lý.

### 8.3. Ảnh, video, âm thanh và tệp đính kèm

Người dùng tải ảnh chụp lỗi có thể vô tình gửi tên, email, số điện thoại của đồng nghiệp. Tài liệu còn có thể chứa metadata như vị trí hoặc người tạo tệp.

Thông báo tại điểm tải lên nên nêu **mục đích nhận tệp, các loại thông tin cần thiết, người có thể xem, thời hạn/xử lý phù hợp và cách người gửi giảm dữ liệu thừa**. Nếu có dữ liệu của người khác, tổ chức vẫn phải xem xét nghĩa vụ liên quan đến các chủ thể đó; việc người gửi đã nhìn thấy thông báo không tự động thay cho mọi nghĩa vụ đối với người khác.

### 8.4. Dữ liệu trẻ em

Một thông báo dành cho trẻ có thể cần ngôn ngữ, hình thức và kênh phù hợp độ tuổi. Khi quy định yêu cầu người đại diện tham gia hoặc đồng ý, thông báo dành cho phụ huynh/người giám hộ phải gắn với đúng mục đích và điều kiện.

Không tự dùng một ngưỡng tuổi chung. Không coi việc cha mẹ xem thông báo là đủ chứng minh quyền đại diện, sự đồng ý hoặc quyền truy cập mọi dữ liệu của trẻ.

### 8.5. Thu thập tại sự kiện và biểu mẫu giấy

Ở quầy đăng ký, người tham dự có thể điền tên, đơn vị và email vào phiếu. Thông tin quyền riêng tư nên xuất hiện hoặc được cung cấp qua kênh phù hợp **tại thời điểm phát sinh việc thu**, theo nghĩa vụ áp dụng. Một mã QR có thể hỗ trợ truy cập tài liệu chi tiết, nhưng cần cân nhắc người không có điện thoại hoặc không thể quét.

### 8.6. Dữ liệu nhận qua API hoặc đối tác

Một đối tác gửi danh sách người học vào nền tảng. Cần xác định ai thu ban đầu, ai quyết định mục đích, ai xử lý theo chỉ dẫn, thông báo đã cung cấp cho những người có dữ liệu, nghĩa vụ thông báo gián tiếp và ngoại lệ liên quan. Không chỉ dựa vào câu “đối tác xác nhận đã thông báo” mà bỏ qua đánh giá trách nhiệm và luồng dữ liệu thực tế.

### 8.7. Thiết bị không có màn hình

Thiết bị cảm biến hoặc máy chấm công có thể không hiện văn bản dài. Có thể cân nhắc bảng thông tin tại nơi sử dụng, kênh kỹ thuật số đi kèm, hướng dẫn nhanh hoặc phương thức phù hợp với yêu cầu áp dụng. **Phương thức thay thế phải giúp người liên quan thực sự tiếp cận thông tin**, không chỉ tạo một tài liệu tồn tại đâu đó.

## 9. Viết thông báo rõ ràng, không gây hiểu nhầm

### 9.1. Viết từ mục đích tới dữ liệu

Cách viết mạnh: “Chúng tôi dùng tiến độ bài học để hiển thị vị trí bạn đã dừng, để bạn tiếp tục lần sau.”

Cách viết yếu: “Chúng tôi xử lý thông tin vì những mục đích hợp pháp, phù hợp nhu cầu vận hành và cải thiện trải nghiệm người dùng.”

Câu mạnh giúp kiểm tra **có thật sự cần dữ liệu đó hay không**. Câu yếu quá rộng để hỗ trợ lựa chọn hoặc giám sát mở rộng mục đích.

### 9.2. Từ ngữ cần giải thích

| Thuật ngữ khó | Cách giải thích dễ hiểu hơn |
| --- | --- |
| “Định danh thiết bị” | Mã giúp hệ thống phân biệt thiết bị hoặc phiên, có thể liên quan đến bạn. |
| “Dữ liệu suy luận” | Thông tin hệ thống dự đoán hoặc suy ra từ hoạt động của bạn. |
| “Nhà cung cấp xử lý” | Đơn vị cung cấp công cụ/hạ tầng để thực hiện một phần dịch vụ. |
| “Lưu giữ theo chính sách” | Cần nêu thời hạn hoặc tiêu chí đủ rõ, không chỉ dẫn lại một nhãn chung. |
| “Cá nhân hóa” | Ví dụ: chọn bài gợi ý từ chủ đề bạn đã học; nói rõ dữ liệu nào được dùng. |
| “Chia sẻ với đối tác” | Nói rõ nhóm bên nhận, mục đích và thông tin bắt buộc khác theo luật áp dụng. |

### 9.3. Không dùng thiết kế gây áp lực

Những biểu hiện đáng cảnh giác:

- Nút tiếp tục đồng thời kích hoạt mục đích quảng cáo tùy chọn mà không thể hiện rõ.
- Nút “Từ chối” khó thấy hoặc bị giấu qua nhiều bước hơn nút “Chấp nhận”.
- Diễn đạt “Không đồng ý nghĩa là bạn không được bảo vệ” để thúc ép một lựa chọn không liên quan.
- Dùng các ô chọn mặc định trong tình huống đòi hỏi lựa chọn chủ động theo quy định.
- Gộp thông báo giao dịch với tiếp thị không cần thiết.

Mức độ hợp pháp của từng mẫu giao diện phụ thuộc quy định và bối cảnh; điểm thiết kế chung là **không để cách trình bày làm sai lệch ý nghĩa quyết định của người dùng**.

## 10. Mẫu thông báo tại điểm thu cho nền tảng học tập

### 10.1. Biểu mẫu đăng ký

~~~text
Vì sao chúng tôi hỏi email?

Chúng tôi dùng email để tạo, bảo vệ và quản lý tài khoản
học tập và gửi thông tin cần thiết về dịch vụ.

Email là trường cần thiết cho cách đăng ký này.
Bạn có thể tìm thông tin về bên nhận, thời hạn lưu,
quyền của mình và kênh liên hệ trong:

[Xem thông báo quyền riêng tư đầy đủ]

Nếu bạn muốn nhận bản tin khóa mới, lựa chọn đó
được trình bày riêng ở bước tiếp theo.
~~~

Mẫu không xác lập căn cứ pháp lý; phải được đối chiếu với cách hệ thống thực tế vận hành. Nếu email không thật sự bắt buộc để dùng tính năng, không nên ghi là bắt buộc.

### 10.2. Tải ảnh lỗi

~~~text
Trước khi gửi ảnh chụp màn hình

Chúng tôi dùng ảnh để xem lỗi mà bạn báo cáo.
Vui lòng chỉ gửi vùng cần thiết và che email, số điện thoại,
hội thoại hoặc thông tin của người khác không liên quan.

Ảnh có thể được nhân viên hỗ trợ được phân quyền xem.
[Xem cách chúng tôi lưu, chia sẻ và xử lý ảnh]
~~~

Nếu ảnh được chuyển tiếp cho nhà cung cấp hoặc lưu lâu hơn, nội dung chi tiết phải thể hiện đúng hoạt động đã đánh giá. Không nên hứa tất cả ảnh đều được xóa tức thì nếu có yêu cầu giữ chứng cứ hoặc bản sao được quản lý khác.

### 10.3. Bật chức năng gợi ý

~~~text
Gợi ý bài học tiếp theo

Nếu bạn bật tính năng, hệ thống sử dụng chủ đề
và trạng thái hoàn thành bài học để đề xuất nội dung.
Bạn có thể tiếp tục tìm bài học thủ công nếu không bật.

[Xem chi tiết mục đích, dữ liệu và lựa chọn]
~~~

Việc tính năng cần sự đồng ý hay căn cứ khác phải được phân tích theo luật áp dụng; không suy ra từ chữ “nếu bạn bật” trong ví dụ này.

### 10.4. Giải thích ngắn cho trẻ em khi phù hợp

~~~text
Ứng dụng ghi nhớ bài con đã học để lần sau con học tiếp.
Con có thể hỏi người lớn phụ trách hoặc liên hệ với
chúng tôi nếu con muốn biết thông tin của con được
dùng như thế nào.

[Xem giải thích dễ hiểu]
~~~

Bản giải thích cho trẻ nên bổ sung, không tự thay thế thông tin hoặc quy trình của người đại diện khi pháp luật yêu cầu.

## 11. Nối thông báo với bản đồ dữ liệu và mục đích

Một thông báo khó chính xác khi nhóm viết nội dung không biết hệ thống đang thu gì. Vì vậy, cần có bản đồ hoạt động xử lý và nguồn dữ liệu thực tế.

### 11.1. Mẫu đối chiếu trước khi viết

| Thành phần | Câu hỏi kiểm tra | Chủ sở hữu thường tham gia |
| --- | --- | --- |
| Tính năng | Tác vụ và mục đích cụ thể là gì? | Chủ sản phẩm, nghiệp vụ. |
| Trường dữ liệu | API/SDK có gửi những trường nào? | Kỹ sư phần mềm/dữ liệu. |
| Nguồn | Thu trực tiếp, gián tiếp hay tự sinh? | Nghiệp vụ, nhóm dữ liệu. |
| Cơ sở xử lý | Đã được đánh giá trong bối cảnh nào? | Phụ trách quyền riêng tư/pháp lý. |
| Bên nhận | Gateway, hạ tầng, đối tác, hệ thống phân tích nào nhận? | Nền tảng, bảo mật, quản lý đối tác. |
| Thời hạn | Loại dữ liệu này ở những kho nào và hết hạn ra sao? | Vận hành, quản trị dữ liệu. |
| Quyền | Yêu cầu truy cập, chỉnh sửa, xóa được xử lý ở đâu? | Quyền riêng tư, hỗ trợ, kỹ thuật. |
| Nội dung thông báo | Thông báo tại điểm thu và bản chi tiết có khớp không? | UX/content, pháp lý, sản phẩm. |
| Thay đổi | Điều gì cần được cập nhật khi triển khai tính năng mới? | Chủ sản phẩm và các nhóm liên quan. |

Không nên sao chép dữ liệu thật của người dùng vào bảng quản trị chỉ để liệt kê loại trường; nên dùng **mô tả danh mục và tham chiếu**.

### 11.2. Không dùng thông báo thay thế việc giảm thu

Nếu công cụ gợi ý chỉ cần chủ đề đã học, không thể hợp thức hóa việc gửi vị trí GPS và toàn bộ lịch sử tương tác bằng cách viết thêm vào thông báo “chúng tôi có thể thu nhiều loại dữ liệu”. **Tối thiểu hóa và giới hạn mục đích vẫn phải được đánh giá riêng.**

Một thông báo càng dài không có nghĩa tổ chức càng được phép xử lý nhiều dữ liệu.

## 12. Thông báo thay đổi khi tính năng hoặc mục đích thay đổi

Một thông báo đúng lúc phát hành phiên bản đầu tiên có thể trở nên sai nếu sau đó ứng dụng thêm SDK, thay nhà cung cấp, tăng mức chi tiết hoặc dùng dữ liệu cho một mục đích khác.

### 12.1. Các sự kiện cần rà soát

- Thêm trường biểu mẫu, loại tệp, quyền thiết bị hoặc tín hiệu hành vi.
- Bật analytics, session replay, công cụ hỗ trợ AI hoặc mô hình suy luận mới.
- Chuyển dữ liệu tới nhà cung cấp mới hoặc thay phạm vi sử dụng của đối tác.
- Thay đổi mục đích từ hỗ trợ dịch vụ sang marketing, chấm điểm hay công khai.
- Kéo dài thời hạn lưu, thay cách xóa hoặc bổ sung kho dữ liệu.
- Tiếp nhận dữ liệu gián tiếp từ nguồn mới hoặc mở rộng nhóm chủ thể.
- Mở thị trường mới, thay loại người dùng hoặc đưa tính năng đến trẻ em.
- Thay đổi quyền, kênh liên hệ hoặc cơ chế lựa chọn của người dùng.

**Không phải mọi chỉnh sửa dấu câu đều đòi hỏi cùng một hình thức thông báo lại.** Cần đánh giá mức độ thay đổi, nghĩa vụ thời điểm, ảnh hưởng thực chất và điều kiện xử lý theo pháp luật áp dụng.

### 12.2. Mẫu quy trình thay đổi

1. Nhóm sản phẩm ghi nhận thay đổi về tính năng, mục đích hoặc loại dữ liệu.
2. Nhóm kỹ thuật cập nhật bản đồ luồng thu và các bên nhận thực tế.
3. Đầu mối quyền riêng tư xác định thông tin, căn cứ, lựa chọn và thời điểm cần cung cấp lại khi áp dụng.
4. UX/content cập nhật phần thông báo theo ngữ cảnh và tài liệu chi tiết.
5. QA kiểm tra hiển thị, deeplink, nhiều thiết bị, ngôn ngữ và request dữ liệu thực tế.
6. Nhóm triển khai chỉ bật thu thập mới khi các điều kiện trước phát hành đã được hoàn thành.
7. Vận hành ghi phiên bản, ngày hiệu lực, nơi hiển thị và kết quả kiểm chứng phù hợp.

### 12.3. Lưu bằng chứng nhưng không theo dõi quá mức

Có thể lưu phiên bản tài liệu, thời gian hiệu lực, mã vị trí giao diện, kết quả test và quyết định phê duyệt. **Không mặc định lưu video toàn bộ hành vi đọc chính sách, vị trí hoặc dấu vân tay thiết bị** của mọi người dùng chỉ để chứng minh đã có thông báo.

Nếu một mục đích thực sự dùng sự đồng ý, bằng chứng lựa chọn cần được quản lý riêng theo điều kiện áp dụng. Việc lưu sự kiện “đã hiển thị thông báo” không đồng nghĩa có sự đồng ý hợp lệ.

## 13. Ví dụ metadata và bằng chứng kiểm chứng

### 13.1. Mô tả điểm thu bằng YAML

~~~yaml
collection_point_id: signup-email-v1
screen: learning-signup
data_categories:
  - account_email
purpose_id: create-and-secure-learning-account
data_source: user_entered
notice:
  short_text_location: beside_email_field
  full_notice_ref: privacy-notice-v3
  display_trigger: before_form_submission
  language_policy: user_accessible_language
  evidence_ref: signup-notice-qa-report
processing:
  recipients_ref: account-processing-map
  retention_rule_ref: account-retention-policy
change_triggers:
  - new_data_field
  - new_sdk
  - new_recipient
  - purpose_changed
owner: learning-product-team
status: illustrative_only
~~~

Đây là **mẫu kiểm kê kỹ thuật** chứ không phải một mẫu thông báo hợp lệ mặc định. Mục `display_trigger` cần được kiểm chứng đối với các request đã chạy khi trang mới mở. Những tham chiếu phải trỏ tới tài liệu được quản lý thực tế.

### 13.2. Ví dụ JSON của một đợt kiểm thử

~~~json
{
  "test_case": "NOTICE-SIGNUP-001",
  "collection_point": "signup-email-v1",
  "expected_notice_version": "privacy-notice-v3",
  "checks": {
    "notice_visible_before_submit": true,
    "notice_link_accessible": true,
    "additional_sdk_collection_reviewed": true,
    "request_fields_match_documented_scope": true,
    "optional_marketing_separated": true
  },
  "test_result": "illustrative_pass_only"
}
~~~

Giá trị `true` mang tính minh họa; QA thực tế phải kiểm tra trình duyệt, ứng dụng, cấu hình SDK, endpoint, phiên bản ngôn ngữ và tình huống ngoại lệ. Không coi mẫu JSON là bằng chứng một hệ thống thật đã tuân thủ.

### 13.3. Một yêu cầu kiểm thử có thể viết thành tiêu chí chấp nhận

~~~text
Given: Người dùng chưa đăng ký và mở màn hình tạo tài khoản
When: Người dùng xem trường email và bắt đầu thao tác
Then:
  - Nội dung giải thích mục đích email phải dễ tìm và dễ hiểu.
  - Có liên kết hoạt động đến thông báo chi tiết đúng phiên bản.
  - Mục đích bản tin tùy chọn không được gộp vào mục đích tài khoản.
  - Các request tự động phát sinh trước khi gửi đã được đối chiếu
    với mục đích và nghĩa vụ thông báo/lựa chọn tương ứng.
  - Nội dung hiển thị, payload và bên nhận thực tế phải nhất quán.
~~~

Tiêu chí kiểm thử phải dựa trên hệ thống và quy định áp dụng, không sao chép nguyên mẫu rồi đánh dấu đạt mà không quan sát hành vi thật.

## 14. Tình huống xuyên suốt: ứng dụng học tập có ba điểm thu

### 14.1. Bối cảnh

Nền tảng học tập “Lớp học giả lập” triển khai:

1. Form tạo tài khoản hỏi email, tên hiển thị và phòng ban.
2. SDK đo hiệu năng gửi mã phiên, thời gian tải và một số thông tin thiết bị khi mở ứng dụng.
3. Tính năng gửi phản hồi cho phép nhập văn bản tự do và ảnh chụp lỗi.

Nhóm sản phẩm đã có trang chính sách chung, nhưng chỉ đưa liên kết ở cuối trang đăng ký và chưa rà soát SDK.

### 14.2. Phân tích theo từng điểm thu

| Điểm thu | Ai có dữ liệu? | Điều phải làm rõ tại thời điểm thu |
| --- | --- | --- |
| Đăng ký | Người học; đôi khi có dữ liệu người khác do nhập sai hoặc nhập hộ. | Từng trường phục vụ mục đích gì; bắt buộc hay tùy chọn; thông tin chi tiết và quyền. |
| SDK hiệu năng | Người dùng thiết bị, phiên sử dụng; có thể liên kết tài khoản. | SDK bắt đầu gửi khi nào, trường nào, bên nhận nào, mục đích và thời hạn. |
| Phản hồi và ảnh lỗi | Người gửi; những người có dữ liệu trong ảnh/nhận xét. | Mục đích hỗ trợ, dữ liệu cần gửi, hướng dẫn che, quyền truy cập và lưu giữ. |

### 14.3. Quyết định thiết kế

**Với form đăng ký:** đặt câu giải thích ngắn cạnh email và phòng ban, chỉ giữ trường cần thiết cho mục đích đã được đánh giá; liên kết tới thông báo đầy đủ. Nếu phòng ban không cần cho tài khoản, có thể bỏ hoặc để tùy chọn phù hợp. Tách riêng mục đích gửi tin marketing nếu có.

**Với SDK:** kiểm kê tất cả request và thuộc tính gửi ra trước khi nhấn đăng ký. So sánh với mục đích giám sát hiệu năng đã xác định. Đánh giá liệu thông báo, cơ sở xử lý và cơ chế lựa chọn cần có đã đáp ứng chưa; giảm trường và thay thời điểm khởi chạy khi cần.

**Với ảnh lỗi:** hiện giải thích trước khi tải lên, hướng dẫn cắt vùng liên quan và che thông tin người khác. Kiểm soát trường tự do, người xem, tệp gốc, nhật ký, bản sao và thời hạn. Xem xét nghĩa vụ liên quan đến dữ liệu của người thứ ba.

### 14.4. Ví dụ phát hiện sai lệch

Trong thử nghiệm, QA phát hiện:

- Trang đăng ký nói chỉ thu dữ liệu để tạo tài khoản.
- SDK đã gửi mã định danh thiết bị và lịch sử màn hình cho một bên ngoài.
- Thông báo chi tiết chưa mô tả rõ hoạt động và bên nhận đó.

**Cách xử lý:** không chỉ thêm một câu chung vào chính sách. Trước hết cần xác định mục đích SDK, dữ liệu cần thiết, vai trò bên nhận, căn cứ, thời điểm và điều kiện xử lý, phương án giảm dữ liệu hoặc dừng luồng chưa đủ điều kiện. Sau đó cập nhật nội dung và vị trí thông báo, kiểm tra lại request, ghi quyết định và bằng chứng.

### 14.5. Bài học sau khi khắc phục

Thông báo đúng không chỉ là **nội dung trong file**. Nó phải khớp với **thời điểm và dữ liệu thực tế**. Một thay đổi nhỏ ở SDK có thể làm sai thông báo trước đó dù nhóm UX không sửa một dòng nào.

## 15. Quyền chủ thể, chia sẻ và lưu giữ: thông báo phải khớp vòng đời

Thông báo tại điểm thu là cửa ngõ minh bạch, nhưng dữ liệu còn tiếp tục được sử dụng, chia sẻ và lưu giữ. Không nên giải thích lúc thu theo cách tách rời những gì xảy ra sau đó.

### 15.1. Quyền của người có dữ liệu

Người dùng nên biết cách liên hệ hoặc thực hiện quyền theo điều kiện áp dụng, ví dụ yêu cầu truy cập, sửa, xóa, hạn chế, phản đối hoặc thay đổi lựa chọn. Không được cam kết một quyền tuyệt đối trong mọi hoàn cảnh nếu pháp luật có điều kiện và ngoại lệ.

Đối với người không có tài khoản nhưng có dữ liệu trong tệp do người khác gửi, cần cân nhắc kênh yêu cầu phù hợp và cách xác minh tương xứng.

### 15.2. Chia sẻ

Nếu nền tảng sử dụng nhà cung cấp gửi email, lưu tệp, phân tích hoặc AI, cần đánh giá **nhóm bên nhận, vai trò, mục đích và thông tin phải cung cấp**. Không tuyên bố “dữ liệu không chia sẻ với ai” nếu hạ tầng thực tế có những bên tiếp nhận phù hợp, và không che mục đích quảng cáo riêng dưới tên chung “đối tác công nghệ”.

### 15.3. Lưu giữ và xóa

Nêu khoảng thời gian hoặc tiêu chí lưu giữ đúng theo chính sách đã được xác định, có thể khác nhau giữa tài khoản, sự kiện kỹ thuật, tệp hỗ trợ và dữ liệu lựa chọn. Khi xóa hoặc hết hạn, cần xem cả log, queue, kho tệp, bản sao lưu và bên nhận.

Một lời hứa xóa “ngay lập tức trên mọi hệ thống” chưa chắc khả thi. Phải mô tả theo quy định và năng lực thực tế, có cơ chế quản trị ngoại lệ giữ dữ liệu hợp pháp.

### 15.4. Đánh giá tác động

Khi thu dữ liệu nhạy cảm, theo dõi sâu, dữ liệu trẻ em, phân loại hoặc suy luận ảnh hưởng đáng kể đến con người, cần sàng lọc rủi ro và đánh giá tác động khi pháp luật hoặc mức rủi ro yêu cầu. **Thông báo đầy đủ không thay thế biện pháp giảm rủi ro hoặc căn cứ xử lý phù hợp.**

## 16. Phân công trách nhiệm và bằng chứng

| Nhóm vai trò | Trách nhiệm | Bằng chứng phù hợp |
| --- | --- | --- |
| Chủ sản phẩm | Định nghĩa mục đích, điểm thu, trường và điều kiện bật tính năng. | Yêu cầu sản phẩm, danh sách điểm thu. |
| UX/content | Viết thông báo ngắn, chi tiết, thiết kế dễ hiểu và dễ tiếp cận. | Bản thiết kế, phiên bản nội dung, kiểm thử trải nghiệm. |
| Phụ trách quyền riêng tư/pháp lý | Xác định nghĩa vụ thông tin, cơ sở, quyền, điều kiện thời điểm. | Nhận xét, phê duyệt theo quy trình, tham chiếu pháp lý. |
| Kỹ sư frontend/mobile | Đặt thông báo đúng nơi, điều khiển SDK, đảm bảo liên kết và trạng thái lựa chọn. | Cấu hình ứng dụng, network trace, kiểm thử. |
| Backend/data engineer | Lập bản đồ dữ liệu, mục đích, event, bên nhận và nơi lưu. | Schema, pipeline, nhật ký kiểm tra có giới hạn. |
| Bảo mật/vận hành | Kiểm soát quyền, log, sự cố và vòng đời dữ liệu. | Kiểm tra phân quyền, kết quả rà soát. |
| Quản lý nhà cung cấp | Xác định vai trò, dữ liệu chuyển và điều kiện dùng tiếp. | Danh mục bên nhận, hồ sơ đánh giá và hợp đồng. |
| QA | Kiểm chứng đúng thời điểm trên thiết bị và luồng thật. | Test case, kết quả kiểm tra mạng, ảnh chụp đã loại dữ liệu thừa. |

Phân công thực tế có thể khác. Điều cốt lõi là **không để chỉ một nhóm viết nội dung trong khi nhóm khác âm thầm thay luồng thu thập**.

## 17. Những lỗi phổ biến

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Chỉ đặt liên kết chính sách ở footer. | Người dùng có thể không nhận ra thông tin liên quan đến trường vừa nhập. | Thêm giải thích ngắn đúng ngữ cảnh và liên kết chi tiết. |
| Hiển thị thông báo sau khi SDK đã thu dữ liệu. | Dữ liệu đã xử lý trước thời điểm minh bạch được dự kiến. | Kiểm kê request, điều chỉnh thời điểm và điều kiện thu. |
| Dùng "bằng cách tiếp tục, bạn đồng ý" cho mọi mục đích. | Gộp thông báo, căn cứ và sự đồng ý không đúng bản chất. | Phân tích căn cứ, tách mục đích và lựa chọn. |
| Chỉ liệt kê trường trong form. | Bỏ sót ID, log, cảm biến và suy luận. | Lập bản đồ dữ liệu từ thiết bị đến bên nhận. |
| Thông báo nói một đằng, pipeline làm một nẻo. | Người có dữ liệu bị hiểu sai về cách xử lý thực tế. | So sánh nội dung với schema, SDK và request mạng. |
| Gọi mọi bên ngoài là "đối tác tin cậy". | Không giải thích rõ nhóm bên nhận hoặc mục đích quan trọng. | Mô tả theo phạm vi pháp luật và luồng thực tế. |
| Mặc định trường không cần thiết là bắt buộc. | Thu dữ liệu vượt mục đích. | Rà soát sự cần thiết và mức chi tiết của từng trường. |
| Thông báo dài nhưng không có bản dễ hiểu. | Người dùng khó tìm thông tin để quyết định. | Thiết kế nhiều lớp, ngôn ngữ rõ và khả năng tiếp cận. |
| Thay SDK nhưng không sửa thông báo. | Nội dung nhanh chóng lỗi thời. | Bắt buộc đánh giá thay đổi điểm thu trong quy trình phát hành. |
| Coi "đã hiển thị" là "đã đồng ý". | Không chứng minh được lựa chọn hợp lệ khi cần. | Quản lý sự đồng ý bằng cơ chế và bằng chứng riêng. |
| Hứa xóa mọi bản sao ngay khi yêu cầu. | Có thể không phù hợp khả năng kỹ thuật hoặc nghĩa vụ giữ lại. | Xác định quy tắc thực, ngoại lệ và cách phản hồi chính xác. |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Một biểu mẫu có liên kết chính sách dài ở cuối trang. Vì sao nhóm sản phẩm vẫn cần đánh giá thông báo tại điểm thu?

**Gợi ý:** Người dùng có thể không nhận ra mục đích từng trường và các hoạt động quan trọng; thời điểm hiển thị, ngữ cảnh và khả năng tiếp cận cần được kiểm tra.

**Câu 2.** App tự gửi mã thiết bị tới SDK ngay khi mở, trước khi người dùng xem thông báo. Cần kiểm tra điều gì?

**Gợi ý:** Dữ liệu thực tế, mục đích, bên nhận, căn cứ, điều kiện minh bạch/lựa chọn và thời điểm khởi chạy; thay đổi luồng thu nếu chưa đáp ứng yêu cầu.

**Câu 3.** Đã hiện chính sách có đồng nghĩa người dùng đồng ý hợp lệ cho quảng cáo không?

**Gợi ý:** Không. Thông báo và sự đồng ý là hai cơ chế khác nhau; cần đánh giá căn cứ và điều kiện thực tế.

**Câu 4.** Vì sao thông báo không nên chỉ nói về trường người dùng nhập trên màn hình?

**Gợi ý:** SDK, log, IP, session, metadata, cảm biến và dữ liệu suy luận có thể là dữ liệu cá nhân được xử lý ngoài form.

**Câu 5.** Người dùng tải ảnh lỗi có email đồng nghiệp. Cần chú ý gì?

**Gợi ý:** Có dữ liệu người thứ ba; hướng dẫn giảm nội dung trước khi gửi, giới hạn truy cập/lưu giữ và xem xét nghĩa vụ với các chủ thể liên quan.

**Câu 6.** Tại sao popup hệ điều hành xin quyền vị trí chưa chắc đủ?

**Gợi ý:** Nó không nhất thiết mô tả đầy đủ mục đích, thời hạn, bên nhận và các điều kiện của dịch vụ; cần kiểm tra nghĩa vụ thông báo phù hợp.

**Câu 7.** Nhóm phát triển đổi nhà cung cấp phân tích nhưng UI không thay đổi. Có cần rà soát thông báo không?

**Gợi ý:** Có, vì bên nhận, vai trò, dữ liệu, mục đích hoặc điều kiện xử lý có thể thay đổi.

**Câu 8.** Trong thu thập gián tiếp, có được mặc định người cung cấp dữ liệu đã thay tổ chức thông báo cho mọi người không?

**Gợi ý:** Không. Cần xác định trách nhiệm từng bên, thời điểm, nội dung và ngoại lệ theo luật áp dụng.

**Câu 9.** Vì sao không nên lưu video mọi người đọc thông báo để chứng minh minh bạch?

**Gợi ý:** Việc thu thêm hành vi và định danh có thể vượt mức cần thiết; có thể dùng phiên bản, bản thiết kế, kết quả kiểm thử và bằng chứng phù hợp hơn.

**Câu 10.** Một thông báo nói “chúng tôi chỉ thu email để tạo tài khoản”, nhưng email cũng tự động được chuyển cho công cụ tiếp thị. Vấn đề là gì?

**Gợi ý:** Nội dung không khớp thực tế, có mục đích/bên nhận khác chưa được trình bày và có thể chưa đáp ứng căn cứ, lựa chọn hoặc các điều kiện xử lý.

## 19. Checklist triển khai thông báo tại điểm thu

Trước khi phát hành hoặc thay đổi một luồng thu dữ liệu cá nhân, xác nhận:

- [ ] Đã xác định hoạt động xử lý, chủ thể và mục đích cụ thể.
- [ ] Đã rà soát dữ liệu thu qua form, API, SDK, cookie, thiết bị, tệp và dữ liệu tự sinh.
- [ ] Đã xác định thời điểm thu thực tế, kể cả trước nút gửi hoặc đăng nhập.
- [ ] Đã phân biệt thu trực tiếp, gián tiếp và nghĩa vụ tương ứng theo luật áp dụng.
- [ ] Đã xác định căn cứ xử lý; không coi thông báo tự tạo ra sự đồng ý.
- [ ] Đã giảm trường, độ chi tiết, tần suất và dữ liệu không cần thiết.
- [ ] Nội dung tại điểm thu giải thích rõ dữ liệu/mục đích quan trọng và yêu cầu cung cấp khi áp dụng.
- [ ] Thông báo chi tiết có thông tin cần thiết về đơn vị, bên nhận, lưu giữ, quyền và các mục khác theo luật.
- [ ] Thông báo theo ngữ cảnh và bản chi tiết nhất quán, đường dẫn hoạt động.
- [ ] Giao diện dễ hiểu, dễ tiếp cận, phù hợp ngôn ngữ và nhóm người dùng.
- [ ] Mục đích tùy chọn và sự đồng ý (khi là căn cứ phù hợp) được quản lý riêng.
- [ ] Đã kiểm tra bên nhận, SDK, công cụ phụ và việc chuyển dữ liệu.
- [ ] Đã xác định thời hạn/tiêu chí lưu, xóa và trách nhiệm xử lý yêu cầu quyền.
- [ ] Đã kiểm tra tình huống trẻ em, người thứ ba hoặc dữ liệu nhạy cảm khi liên quan.
- [ ] Đã rà soát rủi ro và đánh giá tác động khi cần.
- [ ] Có kiểm thử request mạng, trạng thái trước/sau lựa chọn, deeplink, offline và lỗi tải trang.
- [ ] Có phiên bản, ngày hiệu lực, chủ sở hữu và bằng chứng kiểm chứng phù hợp.
- [ ] Có trigger đánh giá lại khi thêm trường, mục đích, SDK, bên nhận hoặc thời hạn.
- [ ] Trường hợp chưa đủ điều kiện đã được xử lý trước khi bật thu thập liên quan.

Checklist là công cụ kiểm tra thiết kế và vận hành, **không phải giấy chứng nhận tuân thủ pháp luật**. Nghĩa vụ chính xác phải được xác định theo quy định áp dụng.

## 20. Kết luận

**Thông báo tại thời điểm thu thập hiệu quả khi người có dữ liệu hiểu được hoạt động xử lý trong đúng bối cảnh và trước/tại thời điểm thích hợp theo pháp luật áp dụng.** Không thể chỉ dựa vào một tài liệu dài được đặt ở nơi khó thấy, cũng không thể coi việc hiển thị thông báo là sự đồng ý cho mọi mục đích.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, thông báo là điểm kết nối giữa **mục đích, dữ liệu tối thiểu, căn cứ xử lý, lựa chọn, quyền chủ thể, bên nhận, lưu giữ, xóa và đánh giá tác động**. Điều quan trọng nhất là nội dung hiển thị **khớp với dữ liệu thực sự được thu và cách hệ thống thực sự xử lý**, kể cả SDK và các dịch vụ trung gian.

**Trước khi thêm một trường, sự kiện hoặc công cụ thu dữ liệu, hãy hỏi: “Người có dữ liệu sẽ biết điều gì về việc thu này, họ biết vào lúc nào, và chúng ta có thể chứng minh nội dung đó đúng với thực tế không?”**
