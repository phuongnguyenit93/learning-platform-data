# Quyền nhận dữ liệu có cấu trúc

> **Chương:** Quyền của chủ thể dữ liệu  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Hiểu quyền nhận dữ liệu cá nhân ở định dạng có cấu trúc, thông dụng và máy đọc được; xác định phạm vi dữ liệu phải hoặc có thể cung cấp; thiết kế xuất và chuyển dữ liệu an toàn, có thể sử dụng lại và tôn trọng quyền của những người liên quan.

Hãy tưởng tượng một người đã theo dõi quá trình tập luyện trên một ứng dụng trong nhiều năm. Giờ đây họ muốn chuyển sang ứng dụng khác. Hệ thống cũ cho phép xem hàng trăm màn hình lịch sử hoạt động và tải một bản PDF ảnh chụp tổng kết, nhưng không cung cấp cách nhập lại dữ liệu vào ứng dụng mới. Người dùng có thể **nhìn thấy dữ liệu** nhưng chưa chắc **tái sử dụng hoặc chuyển dữ liệu** một cách hiệu quả.

Ở một hệ thống thương mại điện tử, khách hàng cũng có thể muốn tải danh sách đơn, ngày giao dịch và các trường họ đã cung cấp. Nếu tổ chức chỉ gửi hình ảnh chụp màn hình, gói dữ liệu khó xử lý bằng chương trình máy tính. Nếu tổ chức xuất tất cả hồ sơ nội bộ, kể cả dữ liệu bí mật của người khác và điểm dự đoán riêng, gói dữ liệu có thể vượt phạm vi quyền hoặc gây hại.

**Quyền nhận dữ liệu có cấu trúc** liên quan trực tiếp đến khả năng người liên quan **nhận và, trong các trường hợp đủ điều kiện, chuyển dữ liệu cá nhân của mình theo cách có thể xử lý tự động**. Trong nhiều tài liệu về quyền riêng tư, nội dung này gắn với **quyền chuyển dữ liệu (right to data portability)**. Thực thi tốt đòi hỏi đồng thời hiểu điều kiện pháp lý, nguồn gốc dữ liệu, cấu trúc tệp, quyền của bên thứ ba, xác minh danh tính, bảo mật khi xuất và hiệu lực của việc chuyển.

Bài học của **SECURITY_DATA_PROTECTION_PRIVACY** đặt quyền này trong toàn bộ vòng đời dữ liệu: xác định mục đích, tối thiểu hóa thu thập và dữ liệu xuất, thông báo minh bạch, lựa chọn, Privacy by Design, quản lý chia sẻ, thời hạn lưu và xóa, hỗ trợ quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

> **Lưu ý pháp lý:** Quyền chuyển dữ liệu có điều kiện cụ thể trong từng hệ thống pháp luật; không phải mọi luật đều định nghĩa giống **Điều 20 GDPR**. Trong khung GDPR, quyền này liên quan đến dữ liệu cá nhân mà người liên quan đã cung cấp cho controller, khi xử lý dựa trên sự đồng ý hoặc hợp đồng theo những điều khoản được chỉ định và được thực hiện bằng phương tiện tự động; có các giới hạn và ngoại lệ. Bài dùng GDPR làm ví dụ để giải thích khái niệm, **không tự động áp dụng các tiêu chí đó cho Việt Nam hoặc mọi hoạt động**. Đội triển khai phải đối chiếu pháp luật hiện hành, phạm vi quyền, nghĩa vụ đặc thù và hướng dẫn của đầu mối pháp lý/quyền riêng tư trước khi đưa ra cam kết chính thức.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích ý nghĩa của dữ liệu **có cấu trúc**, **thông dụng**, **máy đọc được** và giá trị của khả năng chuyển dữ liệu giữa dịch vụ.
2. Phân biệt quyền chuyển dữ liệu với **quyền truy cập**, quyền xem bản sao, quyền đính chính, quyền xóa và các cơ chế xuất dữ liệu tự nguyện của sản phẩm.
3. Phân tích điều kiện áp dụng quyền theo một khuôn khổ pháp luật cụ thể, không mặc định toàn bộ dữ liệu trong tài khoản đều thuộc phạm vi chuyển.
4. Xác định dữ liệu **người dùng chủ động cung cấp**, dữ liệu **quan sát từ hoạt động**, và dữ liệu **được suy luận hoặc tạo ra bằng phân tích**.
5. Lựa chọn định dạng CSV, JSON, XML hoặc định dạng khác sao cho dữ liệu đủ ngữ nghĩa và có thể dùng lại.
6. Thiết kế quy trình yêu cầu, xác minh danh tính, thu thập dữ liệu, xem xét quyền của người khác, tạo gói, bảo vệ đường truyền và xóa tệp tạm.
7. Đánh giá khả năng **chuyển trực tiếp cho controller khác khi khả thi về kỹ thuật**, cùng các rủi ro ở bên nhận.
8. Xây dựng data contract, checklist kiểm thử và hồ sơ xử lý yêu cầu theo hướng Privacy by Design.

## 2. Dữ liệu có cấu trúc là gì?

### 2.1. Có cấu trúc (structured)

Dữ liệu **có cấu trúc** được tổ chức theo những trường, đối tượng, bản ghi hoặc mối quan hệ có thể xác định. Ví dụ, mỗi giao dịch có:

- Mã tham chiếu đơn hàng.
- Thời gian đặt.
- Danh sách mặt hàng.
- Số lượng, giá trị và đơn vị tiền tệ.
- Trạng thái đơn và các mốc liên quan.

Máy tính có thể tìm từng bản ghi và hiểu trường nào là thời gian, số tiền hoặc mã tham chiếu. Cấu trúc có thể là **bảng** (CSV), **đối tượng phân cấp** (JSON) hoặc **phần tử có định nghĩa** (XML), tùy trường hợp.

Một thư mục có các ảnh chụp màn hình không tự trở thành dữ liệu có cấu trúc dù tên tệp được đặt theo ngày. Một bảng PDF có thể đọc bằng mắt nhưng thường không phải cách thuận tiện để phần mềm khác xử lý hàng nghìn bản ghi.

### 2.2. Thông dụng (commonly used)

Định dạng thông dụng là định dạng có khả năng được phần mềm phổ biến và các thư viện hiện có đọc hoặc xử lý. CSV, JSON và XML thường là những lựa chọn thực hành vì có hệ sinh thái hỗ trợ rộng.

Điều này **không có nghĩa một định dạng luôn là bắt buộc**. Lựa chọn cần căn cứ vào dữ liệu, khả năng tương tác, thông số kỹ thuật và yêu cầu của luật áp dụng. Một định dạng độc quyền chỉ ứng dụng gốc hiểu có thể tạo rào cản khi người dùng muốn chuyển dữ liệu.

### 2.3. Máy đọc được (machine-readable)

Máy đọc được nghĩa là nội dung có thể được chương trình xử lý theo một cấu trúc và quy tắc kỹ thuật, thay vì chỉ nhìn bằng mắt. Ví dụ:

~~~json
{
  "schemaVersion": "1.0",
  "orders": [
    {
      "orderReference": "DEMO-001",
      "orderedAt": "2026-02-04T10:00:00Z",
      "currency": "VND",
      "items": [
        {"sku": "BOOK-A", "quantity": 2}
      ]
    }
  ]
}
~~~

Ví dụ dùng dữ liệu hoàn toàn giả lập. Một công cụ đọc JSON có thể tìm trường ngày đặt và số lượng. **Machine-readable không đồng nghĩa tự động chuyển được sang mọi hệ thống**: các bên còn phải thống nhất ngữ nghĩa, mã hóa, kiểu dữ liệu và cách ánh xạ trường.

### 2.4. Ba đặc tính phải đi cùng nhau

| Đặc tính | Câu hỏi | Dấu hiệu chưa đạt |
| --- | --- | --- |
| **Có cấu trúc** | Có thể nhận diện trường, bản ghi và quan hệ không? | Dữ liệu bị dồn thành đoạn văn không định dạng |
| **Thông dụng** | Có công cụ phổ biến có thể đọc mà không cần hệ thống độc quyền không? | Chỉ ứng dụng cũ giải mã được |
| **Máy đọc được** | Có thể xử lý bằng phần mềm mà không nhập lại thủ công không? | Chỉ là ảnh hoặc bản quét |
| **Có ngữ nghĩa sử dụng lại** | Người nhận có hiểu thời gian, đơn vị, mã trạng thái và cách liên kết không? | Tên trường mơ hồ, thiếu mô tả, lệch kiểu dữ liệu |

Hàng cuối là **thực hành chất lượng bổ sung**: dù một tệp đúng định dạng, nếu người nhận không biết trường “status=3” nghĩa là gì, việc chuyển dữ liệu vẫn khó hữu ích.

## 3. Phân biệt quyền chuyển dữ liệu với các quyền liên quan

Một người có thể muốn biết tổ chức giữ dữ liệu gì, xem một bản sao, chuyển dữ liệu sang dịch vụ khác hoặc yêu cầu xóa. Đây là những nhu cầu khác nhau.

| Nhu cầu của cá nhân | Quyền/quy trình cần xem xét | Kết quả có thể phù hợp |
| --- | --- | --- |
| “Tôi muốn biết công ty đang xử lý dữ liệu gì về tôi.” | **Quyền được thông tin/truy cập** theo luật áp dụng | Thông tin về mục đích, dữ liệu, bên nhận và bản sao trong phạm vi quyền |
| “Tôi muốn lấy những bản ghi của mình để nhập sang ứng dụng khác.” | **Quyền chuyển dữ liệu** nếu đủ điều kiện; hoặc tính năng xuất tự nguyện | Tệp có cấu trúc, thông dụng, máy đọc được |
| “Ngày sinh của tôi bị sai.” | **Quyền đính chính** theo điều kiện áp dụng | Thông tin được sửa và phản ánh ở hệ thống liên quan |
| “Tôi không muốn công ty tiếp tục lưu dữ liệu không còn cần.” | **Quyền xóa/hạn chế** nếu đủ điều kiện | Xử lý xóa hoặc hạn chế, có xét ngoại lệ/ nghĩa vụ lưu |
| “Tôi muốn chuyển dữ liệu trực tiếp cho nhà cung cấp mới.” | **Chuyển trực tiếp**, khi quyền và điều kiện kỹ thuật áp dụng | Luồng chuyển có kiểm soát, đúng bên nhận |
| “Tôi muốn toàn bộ suy luận, thuật toán và bí mật kinh doanh.” | Cần **phân tích phạm vi từng quyền** và giới hạn liên quan | Không kết luận thuộc quyền chuyển dữ liệu chỉ vì nằm trong hồ sơ |

### 3.1. Quyền truy cập không đồng nghĩa quyền chuyển dữ liệu

Quyền truy cập có thể bao phủ loại dữ liệu hoặc thông tin rộng hơn quyền chuyển dữ liệu trong một số hệ thống pháp luật. Đồng thời, cách cung cấp của quyền truy cập **không phải lúc nào cũng có cùng yêu cầu định dạng máy đọc được**.

Ví dụ, một báo cáo PDF có thể giúp người dùng đọc và kiểm tra thông tin nhưng chưa đáp ứng mục tiêu chuyển hàng nghìn bản ghi sang một ứng dụng khác. Khi nhận yêu cầu, tổ chức cần **xác định người dùng đang yêu cầu quyền nào** và không tự thay thế việc cung cấp định dạng phù hợp bằng một ảnh chụp màn hình.

### 3.2. Quyền chuyển dữ liệu không tự kích hoạt xóa dữ liệu gốc

Khi người dùng nhận gói dữ liệu, bản gốc ở tổ chức cũ **không tự động bị xóa**. Nếu cá nhân đồng thời yêu cầu xóa, cần đánh giá quyền xóa và nghĩa vụ lưu giữ theo điều kiện áp dụng. Không được tự động giữ mãi mọi dữ liệu chỉ vì người dùng đã xuất, cũng không được xóa hồ sơ bắt buộc trước khi xử lý nghĩa vụ tương ứng.

### 3.3. Tính năng “Tải dữ liệu của tôi” có thể rộng hơn quyền luật định

Một sản phẩm có thể tự nguyện cho người dùng xuất toàn bộ lịch sử học, hóa đơn hoặc cài đặt để cải thiện trải nghiệm, kể cả khi một phần dữ liệu không thuộc quyền chuyển dữ liệu theo một luật cụ thể. Đây có thể là quyết định thiết kế có ích, nhưng phải phân biệt:

- **Dữ liệu phải cung cấp theo quyền** trong trường hợp đủ điều kiện.
- **Dữ liệu sản phẩm chọn cung cấp thêm** với mục đích, quyền truy cập và biện pháp bảo vệ phù hợp.

Không nên tuyên bố “quyền luật định của bạn chỉ cho phép những gì chúng tôi đã xây trong tính năng export” hoặc ngược lại “mọi thứ hệ thống có thể export đều bắt buộc phải chuyển theo luật”.

## 4. Phạm vi quyền theo ví dụ GDPR Điều 20

GDPR là ví dụ hữu ích vì diễn đạt rõ quyền nhận dữ liệu cá nhân đã cung cấp cho controller ở định dạng **có cấu trúc, thông dụng, máy đọc được**, và quyền truyền dữ liệu đó đến controller khác **không bị cản trở** trong các điều kiện áp dụng.

### 4.1. Những điều kiện cần xem xét

Trong cách diễn đạt tại Điều 20 GDPR, các điều kiện cốt lõi bao gồm:

1. Dữ liệu cá nhân **liên quan đến người yêu cầu**.
2. Dữ liệu **người yêu cầu đã cung cấp cho controller**, được giải thích trong thực hành hướng dẫn với những sắc thái về dữ liệu chủ động cung cấp và dữ liệu quan sát.
3. Hoạt động xử lý dựa vào **sự đồng ý hoặc hợp đồng** theo các điều khoản được chỉ định trong GDPR.
4. Việc xử lý được thực hiện bằng **phương tiện tự động**.
5. Các giới hạn, quyền và lợi ích của người khác cũng phải được xem xét.

Điều 20 còn nêu việc chuyển trực tiếp giữa controller khi **khả thi về kỹ thuật**, không làm ảnh hưởng quyền và tự do của người khác; và không áp dụng theo cùng cách cho một số hoạt động cần thiết để thực hiện nhiệm vụ vì lợi ích công hoặc quyền lực công theo điều kiện luật định.

Đây **không phải phép kiểm tra chung cho mọi luật**. Cũng không nên tự đưa ra quyết định pháp lý cuối cùng chỉ bằng một bộ điều kiện kỹ thuật.

### 4.2. Không phải toàn bộ dữ liệu về một cá nhân đều thuộc phạm vi

Ví dụ một nền tảng học tập có:

- Tên tài khoản, email và thông tin người học trực tiếp khai.
- Lịch sử người học bấm mở bài, thời điểm hoàn thành.
- Điểm dự đoán khả năng hoàn thành khóa do mô hình nội bộ tạo ra.
- Ghi chú đánh giá của nhân viên, trong đó có thông tin riêng của người khác.
- Hồ sơ chống gian lận hoặc tài liệu nội bộ phục vụ mục đích khác.

Không thể kết luận **cả năm nhóm đều tự động phải được xuất theo quyền chuyển dữ liệu**, kể cả khi chúng đều liên quan đến người học. Cần phân loại nguồn gốc, hoạt động xử lý, căn cứ, phạm vi quyền và tác động đến người khác.

### 4.3. Phạm vi yêu cầu và phạm vi tự nguyện

Người dùng có thể chỉ muốn dữ liệu tập luyện trong một năm hoặc toàn bộ các bản ghi đủ điều kiện. Tổ chức cần tiếp nhận **phạm vi yêu cầu hợp lý**, không tự thu hẹp quyền bằng một giao diện xuất chỉ cho phép tải 20 bản ghi mới nhất.

Ngược lại, người dùng không nhất thiết yêu cầu toàn bộ dữ liệu nhạy cảm hay tất cả hoạt động của một tài khoản. **Giới hạn đúng phạm vi được yêu cầu** cũng là một biện pháp giảm rủi ro khi xuất tệp.

## 5. Người dùng cung cấp, dữ liệu quan sát và dữ liệu suy luận

Đây là một trong những phần khó nhất của việc thực thi quyền chuyển dữ liệu.

### 5.1. Dữ liệu chủ động cung cấp

Đây là thông tin người dùng trực tiếp nhập hoặc gửi cho controller:

- Tên hiển thị, email hoặc thông tin liên hệ.
- Thông số thiết lập tài khoản do họ chọn.
- Bản ghi tập luyện do họ nhập bằng tay.
- Các đơn đặt hàng, yêu cầu hỗ trợ hoặc thông tin biểu mẫu do họ cung cấp.

Nhưng việc cá nhân từng điền một trường **không tự giải quyết hết điều kiện pháp lý**: phải tiếp tục xem hoạt động xử lý có thỏa cơ sở, phương thức và giới hạn tương ứng không.

### 5.2. Dữ liệu quan sát từ hoạt động

Dữ liệu có thể được tạo trong quá trình người dùng sử dụng dịch vụ:

- Thời điểm tập luyện được thiết bị ghi theo hoạt động.
- Lịch sử bài học đã mở và hoàn thành.
- Các giao dịch đã thực hiện hoặc lịch sử sử dụng dịch vụ.
- Dữ liệu thiết bị thu được qua hoạt động trong những điều kiện tương ứng.

Trong hướng dẫn thực hành quyền chuyển dữ liệu dưới GDPR, dữ liệu **quan sát từ hoạt động của cá nhân** có thể được xem là nằm trong nhóm “đã cung cấp”, nhưng cần phân biệt với thông tin **được suy luận hoặc tạo ra bằng phân tích riêng**.

Không thể kết luận một trường quan sát luôn thuộc diện cung cấp chỉ từ tên trường. Cần biết **nguồn, cách hình thành, mục đích và cơ sở xử lý** của hoạt động.

### 5.3. Dữ liệu suy luận hoặc dẫn xuất

Ví dụ:

- Điểm dự đoán mức quan tâm đến một chủ đề.
- Xếp hạng rủi ro gian lận do mô hình tạo.
- Phân nhóm khách hàng do hệ thống thống kê.
- Điểm dự báo khả năng hoàn thành khóa học.

Các dữ liệu này có thể là dữ liệu cá nhân theo luật áp dụng, và có thể liên quan đến **quyền khác**, nhưng **không tự thuộc phạm vi chuyển dữ liệu** theo cách giải thích phổ biến về “dữ liệu do người dùng cung cấp” của Điều 20 GDPR. Phải phân tích riêng trước khi kết luận.

### 5.4. Bảng phân loại tham khảo

| Bản ghi | Nguồn gốc | Hướng phân tích quyền chuyển dữ liệu |
| --- | --- | --- |
| Email người dùng tự nhập | Chủ động cung cấp | Ứng viên rõ ràng nếu các điều kiện khác được đáp ứng |
| Chiều cao người dùng nhập trong ứng dụng | Chủ động cung cấp | Xem mục đích, cơ sở, cách xử lý và phạm vi |
| Sự kiện hoàn thành bài học | Quan sát từ hành vi | Có thể thuộc dữ liệu quan sát, cần rà soát theo luật |
| Số bước chân từ cảm biến khi dùng dịch vụ | Quan sát | Cần xem nguồn, hoạt động và quyền liên quan |
| Điểm dự đoán sức khỏe từ thuật toán | Suy luận/dẫn xuất | Không tự thuộc diện chuyển như dữ liệu cung cấp; có thể có quyền khác |
| Ghi chú điều tra nội bộ chứa dữ liệu người khác | Nội bộ/hỗn hợp | Đánh giá phạm vi và quyền bên thứ ba |
| Số đơn đặt hàng tổng hợp của tất cả khách | Tổng hợp nhiều người | Không tự là dữ liệu cá nhân riêng của người yêu cầu |
| Nhật ký truy cập chứa định danh và dữ liệu an ninh | Dữ liệu quan sát, mục đích khác nhau | Xem điều kiện riêng, phạm vi quyền và dữ liệu của bên khác |

**Điểm cần nhớ:** Một hệ thống có thể phân loại cùng một trường khác nhau theo cách nó được tạo và sử dụng. Tài liệu data lineage giúp giải thích nguồn và biến đổi, thay vì suy từ vị trí của trường trong database.

## 6. Dữ liệu “thuộc về người dùng” và dữ liệu của người khác

Một cuộc hội thoại, đơn hàng hoặc ảnh nhóm có thể liên quan đến **nhiều người**. Khi cá nhân yêu cầu chuyển dữ liệu, tổ chức phải xem tác động lên quyền và tự do của những người khác theo luật áp dụng.

### 6.1. Các tình huống hỗn hợp

- Lịch sử nhắn tin có nội dung và định danh của hai hoặc nhiều người.
- Một đơn hàng có người mua và người nhận khác nhau.
- Nhật ký làm việc có thông tin của đồng nghiệp hoặc khách khác.
- Album ảnh chứa hình người khác.
- Ghi chú hỗ trợ do nhân viên viết có thông tin riêng tư của bên thứ ba.

Không dùng hai kết luận cực đoan: **“có người khác nên từ chối mọi dữ liệu”** hoặc **“đó là tài khoản của tôi nên có thể xuất toàn bộ thông tin của mọi người”**.

### 6.2. Biện pháp giảm ảnh hưởng

Tùy mục đích, loại dữ liệu và luật áp dụng, có thể cân nhắc:

1. Tách bản ghi liên quan trực tiếp đến người yêu cầu khỏi thông tin không thuộc phạm vi.
2. Giới hạn trường có thể nhận diện người khác khi không cần cho quyền tương ứng.
3. Ẩn hoặc thay thế một số định danh trong phạm vi luật cho phép, có đánh giá về mất ngữ nghĩa.
4. Xử lý an toàn nội dung hỗn hợp như hội thoại, ảnh hoặc giao dịch nhiều người.
5. Cân nhắc hạn chế sử dụng bởi bên nhận trong hoạt động chuyển trực tiếp.
6. Ghi lý do các trường bị loại trừ, đồng thời bảo đảm quyền của người yêu cầu được đáp ứng trong phạm vi hợp lệ.

**Ẩn danh hóa không phải thao tác băm đơn giản.** Một mã ổn định hoặc nội dung đủ đặc trưng vẫn có thể xác định cá nhân. Việc ẩn trường cũng phải tính đến khả năng gói xuất còn dùng lại được.

### 6.3. Bí mật thương mại và thông tin nội bộ

Hệ thống có thể chứa quy tắc, mô hình, hồ sơ nội bộ hoặc thông tin thương mại đặc thù. Cần phân biệt **dữ liệu cá nhân thuộc phạm vi quyền** với **cấu trúc thuật toán hoặc đánh giá nội bộ**. Không dùng lý do bí mật thương mại để từ chối mù quáng toàn bộ yêu cầu; cũng không tự cung cấp tất cả nội dung nội bộ nếu điều đó vượt phạm vi luật hoặc ảnh hưởng quyền người khác.

## 7. Chọn định dạng: CSV, JSON, XML và những vấn đề tương thích

Không có một loại tệp tối ưu cho mọi dữ liệu. Người phụ trách phải chọn định dạng phù hợp với loại bản ghi, khả năng tương tác và điều kiện luật áp dụng.

| Định dạng | Phù hợp | Ưu điểm | Thách thức |
| --- | --- | --- | --- |
| **CSV** | Bản ghi dạng bảng: đơn hàng, giao dịch, sự kiện đơn giản | Phổ biến, dễ nhập vào bảng tính và công cụ dữ liệu | Quan hệ lồng nhau, kiểu dữ liệu, dấu phân cách, lỗi ký tự và mã dạng công thức |
| **JSON** | Hồ sơ có đối tượng lồng nhau, nhiều nhóm dữ liệu và mối quan hệ | Thông dụng cho API, hỗ trợ cấu trúc phân cấp | Cần schema và cách biểu diễn giá trị null/thiếu nhất quán |
| **XML** | Một số hệ thống trao đổi dữ liệu có schema XML | Có công cụ và tiêu chuẩn xác thực | Có thể dài, phức tạp, cần kiểm soát parser an toàn |
| **Định dạng chuyên ngành mở** | Dữ liệu y tế, tài chính hoặc bản ghi chuyên biệt | Có thể giữ ngữ nghĩa và tăng tương tác khi có chuẩn được chấp nhận | Yêu cầu hiểu đúng tiêu chuẩn, phiên bản và khả năng tương thích |
| **PDF/ảnh** | Bản trình bày để người dùng đọc, chứng từ | Dễ xem bằng mắt | Thường không thay thế gói cấu trúc cho mục đích chuyển dữ liệu |

Một gói xuất có thể có **nhiều tệp**: JSON cho hồ sơ, CSV cho sự kiện lớn, README/dictionary cho trường và tệp riêng cho tài liệu đính kèm khi phù hợp. Việc có thêm PDF giải thích không làm sai mục đích, nhưng **không nên coi PDF đơn lẻ là đủ** nếu quyền được thực hiện yêu cầu định dạng có cấu trúc, thông dụng và máy đọc được.

### 7.1. Mã hóa ký tự

Nên dùng mã hóa ký tự rõ ràng, chẳng hạn **UTF-8**, để tên tiếng Việt và nội dung đa ngôn ngữ không bị biến dạng. Gói xuất cần có khai báo định dạng và công cụ giải nén phù hợp nếu được nén.

### 7.2. Ngày giờ và múi giờ

Thời gian cần có định dạng nhất quán, ví dụ chuẩn ISO 8601 với múi giờ hoặc quy ước UTC. Nếu chỉ xuất “06/07/2026”, hệ thống nhận có thể hiểu ngày và tháng khác nhau tùy quốc gia.

### 7.3. Đơn vị và tiền tệ

Một trường số “distance=10” chưa đủ nếu không biết **km hay m**. “amount=125000” cần biết **đơn vị tiền tệ**, thuế hoặc tính chất của số liệu. Dữ liệu có cấu trúc vẫn khó nhập lại nếu thiếu ngữ nghĩa.

### 7.4. Giá trị thiếu và null

Phải phân biệt:

- Trường **không tồn tại** trong bản ghi.
- Trường tồn tại nhưng giá trị **null**.
- Chuỗi rỗng do người dùng để trống.
- Dữ liệu đã bị xóa hoặc không còn được lưu.
- Trường bị loại khỏi gói vì **không thuộc phạm vi quyền** hoặc nhằm bảo vệ người khác.

Không nên đổi tất cả thành chuỗi rỗng khiến người nhận không biết dữ liệu chưa được thu hay đã bị loại.

### 7.5. Mã tham chiếu và quan hệ

Trong dữ liệu nhiều bảng, cần giữ mối liên hệ theo mã tham chiếu phù hợp (đơn – chi tiết đơn – trạng thái giao). Mã xuất phải tránh lộ khóa bí mật hoặc cho phép truy cập tài nguyên của người khác. Tránh xuất session token, API key, mật khẩu hoặc mã khôi phục dưới danh nghĩa “dữ liệu tài khoản”.

### 7.6. CSV và nguy cơ công thức khi mở bằng bảng tính

Nếu dữ liệu do người dùng nhập bắt đầu bằng ký tự khiến phần mềm bảng tính diễn giải thành công thức, việc mở CSV không an toàn có thể dẫn đến rủi ro **CSV/formula injection**. Khi thiết kế gói:

- Áp dụng escaping và quy tắc bảo vệ khi xuất cho ứng dụng bảng tính nếu cần.
- Ghi rõ loại dữ liệu, mã hóa và khuyến cáo nhập **dưới dạng dữ liệu**, không thực thi.
- Không phá hỏng khả năng tái sử dụng bằng cách sửa nội dung gốc không có kiểm soát.
- Kiểm thử bằng những giá trị bắt đầu bằng ký tự đặc biệt và có dấu phân cách hoặc xuống dòng.

Kỹ thuật cụ thể phụ thuộc phần mềm đích và định dạng; không có một tiền tố escape giải quyết mọi công cụ.

## 8. Mẫu gói dữ liệu có cấu trúc

Giả sử một ứng dụng học tập có tính năng xuất **hồ sơ do người học cung cấp và hoạt động học được quan sát**, trong những điều kiện quyền/căn cứ phù hợp. Ví dụ dưới dùng dữ liệu giả.

### 8.1. JSON minh họa

~~~json
{
  "formatVersion": "1.0",
  "exportedAt": "2026-03-01T08:30:00Z",
  "timeZonePolicy": "timestamps-in-UTC",
  "dataSubject": {
    "displayName": "Nguoi Hoc Mau",
    "contactEmail": "learner@example.invalid"
  },
  "courses": [
    {
      "courseReference": "COURSE-101",
      "enrolledAt": "2026-01-05T09:00:00Z",
      "completedAt": null
    }
  ],
  "learningEvents": [
    {
      "eventReference": "EVT-001",
      "courseReference": "COURSE-101",
      "eventType": "lesson_completed",
      "occurredAt": "2026-02-01T14:10:00Z"
    }
  ]
}
~~~

**Không nên tự đặt trường dataSubject chứa toàn bộ hồ sơ** rồi để hệ thống export tất cả. Những trường ở gói thực phải được xác định theo phạm vi quyền, loại dữ liệu liên quan, cơ sở xử lý và quyền của người khác. Thời gian trong mẫu chỉ để minh họa định dạng, không phải dữ liệu thật của cá nhân.

### 8.2. CSV minh họa

~~~csv
eventReference,courseReference,eventType,occurredAt
EVT-001,COURSE-101,lesson_completed,2026-02-01T14:10:00Z
EVT-002,COURSE-101,lesson_started,2026-02-02T08:20:00Z
~~~

Tệp CSV phải được tạo với escaping đúng cho dấu phẩy, dấu nháy kép và xuống dòng. Nếu mã tham chiếu có số 0 đầu, cần giữ nó **dưới dạng chuỗi**, không ép thành số làm thay đổi định danh.

### 8.3. Data dictionary đi kèm

| Trường | Kiểu | Ý nghĩa | Nguồn |
| --- | --- | --- | --- |
| formatVersion | String | Phiên bản cấu trúc gói | Hệ thống xuất |
| exportedAt | Timestamp ISO 8601 | Mốc tạo gói theo UTC | Hệ thống xuất |
| displayName | String | Tên hiển thị người học khai | Chủ động cung cấp |
| contactEmail | String | Email người học khai | Chủ động cung cấp |
| courseReference | String | Mã tham chiếu khóa, không chứa khóa bí mật | Hệ thống nghiệp vụ |
| enrolledAt | Timestamp hoặc null | Thời điểm đăng ký | Giao dịch người học thực hiện |
| eventType | Enum | Loại sự kiện; định nghĩa trong danh mục mã | Hoạt động quan sát |
| occurredAt | Timestamp | Thời điểm sự kiện phát sinh | Hoạt động quan sát |

Dictionary giúp người nhận không phải đoán tên trường. Có thể bổ sung bảng enum, quy tắc làm tròn, trạng thái bị loại khỏi gói và tham chiếu thông tin schema.

### 8.4. Không đặt dữ liệu bí mật trong tài liệu mô tả

README hoặc manifest không nên chứa token truy cập, mật khẩu, khóa riêng, liên kết vĩnh viễn tới dữ liệu hoặc thông tin của người thứ ba. Gói xuất cần có **mục đích rõ, cấu trúc đủ dùng và mức thông tin cá nhân tối thiểu**.

## 9. Quy trình xử lý yêu cầu từ đầu đến cuối

Việc xuất dữ liệu không bắt đầu ở nút “Tải xuống”. Nó bắt đầu từ **yêu cầu và việc xác định quyền phù hợp**.

### Bước 1 — Tiếp nhận yêu cầu

Nhận yêu cầu qua kênh đã công bố hoặc kênh hợp lệ khác. Ghi nhận cá nhân muốn **nhận bản sao, chuyển dữ liệu, hoặc cả hai**, phạm vi dữ liệu, định dạng mong muốn nếu phù hợp và có yêu cầu chuyển trực tiếp không.

Không nên buộc người dùng biết chính xác tên điều luật hoặc ID hệ thống mới được phục vụ. Nếu yêu cầu mơ hồ, có thể hướng dẫn làm rõ phạm vi nhưng không dùng việc hỏi lại để trì hoãn không hợp lý.

### Bước 2 — Xác minh danh tính ở mức tương xứng

Kiểm tra người yêu cầu có quyền đối với dữ liệu và tài khoản không. Xác minh phải **đủ an toàn để tránh lộ gói dữ liệu cho kẻ mạo danh**, nhưng không nên thu thêm giấy tờ nhạy cảm khi có phương án xác thực phù hợp ít xâm lấn hơn.

Đối với dữ liệu nhạy cảm hoặc gói có phạm vi lớn, mức bảo đảm danh tính có thể cần cao hơn. Không dùng liên kết email đã bị thay đổi hoặc số điện thoại không được xác minh như bằng chứng chắc chắn trong mọi trường hợp.

### Bước 3 — Xác định quyền và căn cứ pháp lý

Đầu mối phụ trách phân tích:

- Cá nhân và dịch vụ liên quan.
- Quyền nào đang được thực hiện, điều kiện và ngoại lệ.
- Nhóm dữ liệu phù hợp theo nguồn gốc và cách xử lý.
- Các hoạt động có dữ liệu của người khác.
- Thời hạn xử lý và những yêu cầu phản hồi theo luật áp dụng.

Nếu một phần yêu cầu không thuộc quyền chuyển dữ liệu nhưng có thể thuộc quyền truy cập hoặc tính năng xuất khác, cần phân loại và phản hồi chính xác. **Không dùng một danh mục kỹ thuật để thay thế quyết định phạm vi quyền.**

### Bước 4 — Khám phá nguồn và bản sao

Lập danh sách nguồn dữ liệu liên quan: database, hồ sơ tài khoản, event store, ứng dụng di động, kho phân tích, nhà cung cấp theo chỉ dẫn, hàng đợi và bản sao thích hợp. Phân biệt **nguồn dữ liệu chính**, **dữ liệu quan sát**, **dữ liệu suy luận** và **bản sao**.

Tránh thiếu những dữ liệu đủ điều kiện chỉ vì chúng ở dịch vụ khác; cũng tránh xuất bản sao trùng lặp không tạo giá trị. Data lineage là đầu vào quan trọng.

### Bước 5 — Lọc, kiểm tra quyền người khác và tối thiểu hóa gói

Lọc theo đúng người, dữ liệu và phạm vi được xác định. Kiểm tra dữ liệu hỗn hợp có thông tin người khác hoặc thông tin không thuộc phạm vi. Loại trừ bí mật xác thực, khóa hệ thống và những nội dung không được phép hoặc không cần cung cấp.

**Tối thiểu hóa ở đây không có nghĩa tự ý cắt bỏ dữ liệu thuộc phạm vi quyền.** Nó nghĩa là tránh đưa vào gói dữ liệu ngoài phạm vi hoặc không cần để thực thi đúng quyền.

### Bước 6 — Chuyển đổi thành cấu trúc dùng được

Xuất theo schema đã được kiểm soát, dùng định dạng thông dụng và máy đọc được. Kiểm tra UTF-8, mốc thời gian, mã tham chiếu, đơn vị và liên kết giữa các bản ghi. Tạo data dictionary khi cần.

### Bước 7 — Xác minh chất lượng và bảo mật

Đối chiếu số bản ghi, khoảng thời gian, nguồn dữ liệu, tính nhất quán, nguy cơ lộ dữ liệu người khác và khả năng mở bằng công cụ thông dụng. Đảm bảo tệp không chứa token, mật khẩu hoặc thông tin nội bộ không thuộc phạm vi.

### Bước 8 — Giao gói hoặc chuyển trực tiếp

Cung cấp qua kênh được bảo vệ, chỉ cho người đã xác minh hoặc controller đích được xác định đúng khi điều kiện cho phép. Với chuyển trực tiếp, phải kiểm tra khả năng kỹ thuật và phạm vi được yêu cầu trước khi tạo kết nối.

### Bước 9 — Hoàn tất, phản hồi và xóa tệp tạm

Ghi nhận yêu cầu được xử lý ra sao, những phần không được cung cấp và lý do phù hợp nếu luật yêu cầu. Xóa hoặc giới hạn lưu gói xuất tạm, bản sao trong queue/cache và token tải. **Không tự xóa dữ liệu gốc** nếu không có yêu cầu và căn cứ xóa tương ứng.

### Bước 10 — Cải tiến

Ghi các nguồn bị thiếu, trường khó hiểu, dữ liệu trùng hoặc lỗi xuất và cập nhật data catalog, schema và kiểm thử cho yêu cầu sau. Hồ sơ vận hành phải được bảo vệ và có thời hạn lưu riêng.

## 10. Sơ đồ hành trình và điểm kiểm soát

~~~mermaid
flowchart TD
    A[Tiếp nhận yêu cầu nhận hoặc chuyển dữ liệu] --> B[Xác minh người yêu cầu ở mức phù hợp]
    B --> C[Xác định quyền, điều kiện và phạm vi]
    C --> D{Yêu cầu đủ điều kiện cho dữ liệu nào?}
    D -- Chưa rõ --> E[Đánh giá pháp lý hoặc làm rõ phạm vi]
    E --> C
    D -- Có phần đủ điều kiện --> F[Truy xuất nguồn và data lineage]
    F --> G[Lọc dữ liệu thuộc phạm vi, xem quyền người khác]
    G --> H[Tạo gói có cấu trúc và data dictionary]
    H --> I[Kiểm tra toàn vẹn, bảo mật và khả năng đọc]
    I --> J{Nhận gói hay chuyển trực tiếp?}
    J -- Nhận --> K[Giao gói an toàn cho người yêu cầu]
    J -- Chuyển trực tiếp --> L[Xác minh controller đích và tính khả thi]
    L --> M[Chuyển an toàn đúng phạm vi]
    K --> N[Phản hồi, ghi bằng chứng và xóa bản tạm]
    M --> N
~~~

Sơ đồ là **mẫu workflow**, không kết luận điều kiện quyền hoặc thời hạn theo mọi quốc gia. Tại mỗi điểm điều kiện chưa được xác minh, quy trình phải có người phụ trách đánh giá thay vì tự động cung cấp hoặc từ chối toàn bộ.

## 11. Xác minh danh tính và tránh xuất nhầm dữ liệu

Quyền nhận dữ liệu có cấu trúc có thể tạo ra **gói dữ liệu tập trung**, chứa thông tin vốn đang phân tán trong nhiều hệ thống. Một sai sót xác minh hoặc đường dẫn tải có thể gây lộ toàn bộ lịch sử cá nhân.

### 11.1. Các rủi ro cụ thể

1. Người tấn công chiếm được phiên người dùng và yêu cầu export.
2. API bỏ qua phân quyền tenant và lấy cả hồ sơ của khách khác.
3. Nhân viên hỗ trợ gửi gói đến email khác với địa chỉ đã được xác minh.
4. Liên kết tải có thể được đoán, được lưu trong log hoặc không hết hạn.
5. Tệp tạm nằm trong bucket cho phép truy cập công khai.
6. Mã job của người dùng A được người dùng B truy cập do kiểm tra ID không đầy đủ.
7. Gói xuất có dữ liệu nhạy cảm được gửi trực tiếp trong email không có bảo vệ thích hợp.

### 11.2. Biện pháp cần xem xét

- Kiểm tra **xác thực và phân quyền theo đúng chủ thể** tại điểm tiếp nhận, tạo gói và tải gói.
- Dùng cơ chế xác minh bổ sung theo rủi ro trong trường hợp phù hợp.
- Áp dụng nguyên tắc ít quyền cho export worker và kho tạm.
- Tạo mã gói khó đoán, token truy cập có phạm vi và thời hạn ngắn theo chính sách; không đưa token vào log.
- Bảo vệ kết nối và dữ liệu lưu tạm bằng biện pháp tương xứng, có thể gồm mã hóa phù hợp.
- Giới hạn truy cập và số lần tải khi cần, chống lạm dụng và phát hiện bất thường.
- Định kỳ dọn gói tạm, queue và metadata theo lịch lưu.
- Có kênh phản hồi an toàn khi không thể cung cấp qua phương thức được yêu cầu.

Những biện pháp này cần được chọn **theo mô hình rủi ro thực tế**, không tạo thêm bước xác minh quá mức gây cản trở việc thực hiện quyền hợp lệ.

### 11.3. Không đưa toàn bộ dữ liệu vào audit log

Audit nên ghi những dữ kiện như: mã yêu cầu, trạng thái, mốc thao tác, thành phần thực thi, mã gói và kết quả giao ở mức cần thiết. **Không log toàn bộ tệp xuất, token tải, mã xác thực hoặc nội dung nhạy cảm** chỉ để phục vụ điều tra về sau.

## 12. Chuyển dữ liệu trực tiếp sang controller khác

### 12.1. Ý nghĩa của chuyển trực tiếp

Trong khung như Điều 20 GDPR, người liên quan có thể yêu cầu dữ liệu được chuyển **trực tiếp từ controller này sang controller khác**, khi khả thi về mặt kỹ thuật. Mục tiêu là giảm việc người dùng phải tải một gói rồi tự chuyển bằng tay.

Tuy nhiên, “khả thi” không có nghĩa **mọi dịch vụ bắt buộc phải có API tương thích với mọi đối thủ cạnh tranh**, và không nên bị dùng như lý do mặc định để từ chối nếu có cách chuyển thực tế phù hợp.

### 12.2. Các câu hỏi trước khi thực hiện

- Người dùng đã yêu cầu chuyển cho **đúng tổ chức đích** nào?
- Có đủ cách xác thực/ủy quyền hợp lệ để tránh chuyển nhầm hoặc mạo danh?
- Controller đích có kênh nhận dữ liệu được xác minh không?
- Định dạng và phạm vi chuyển có được thống nhất mà không mở rộng dữ liệu không?
- Có thông tin của người khác cần bảo vệ không?
- Trách nhiệm sau khi nhận và thông báo liên quan được xác định ra sao?
- Có cách phản hồi lỗi, tiếp tục, hủy hoặc retry mà không tạo bản sao vô hạn không?

Một kết nối API có thể đáp ứng kỹ thuật truyền nhưng vẫn thiếu kiểm soát mục đích, quyền, dữ liệu của bên thứ ba hoặc xác minh đích. Phải xử lý cả hai khía cạnh **khả thi về kỹ thuật** và **điều kiện pháp lý**.

### 12.3. Ba mô hình trao đổi

| Mô hình | Cách thực hiện | Điểm mạnh | Điều cần chú ý |
| --- | --- | --- | --- |
| **Người dùng tải xuống rồi tự nhập** | Cung cấp CSV/JSON và hướng dẫn nhập | Dễ áp dụng khi không có kết nối trực tiếp | Người dùng tự quản lý tệp nhạy cảm; nguy cơ gửi nhầm |
| **Chuyển trực tiếp qua API** | Controller gửi đúng phạm vi đến endpoint đã xác minh | Giảm thao tác thủ công | Xác minh đích, ủy quyền, giới hạn dữ liệu, lỗi/retry |
| **Trao đổi qua cơ chế liên thông được thống nhất** | Hai hệ thống dùng chuẩn mở hoặc bộ schema đã thỏa thuận | Giữ ngữ nghĩa và tương thích tốt | Phiên bản, quản trị schema, trách nhiệm và điều kiện xử lý |

### 12.4. Việc chuyển không làm nhà cung cấp cũ “mất” mọi nghĩa vụ

Sau khi chuyển, bên cũ có thể còn nghĩa vụ lưu chứng từ, hỗ trợ yêu cầu quyền hoặc xóa bản tạm; bên mới có trách nhiệm xử lý dữ liệu nhận theo vai trò và mục đích của mình. **Không coi hành động chuyển dữ liệu là sự đồng ý cho mọi mục đích mà bên mới có thể nghĩ đến**.

## 13. Ví dụ TypeScript: thiết kế export an toàn

Đoạn mã minh họa **tách dữ liệu cho gói xuất bằng allowlist và phạm vi tài khoản**. Nó không phải một endpoint production, không tự kiểm tra toàn bộ điều kiện pháp lý và không nên sử dụng nguyên bản làm cơ chế cung cấp dữ liệu nhạy cảm.

~~~ts
type LearningRecord = {
  ownerAccountId: string;
  courseReference: string;
  occurredAt: string;
  eventType: "lesson_started" | "lesson_completed";
  internalRiskScore?: number;
  sessionToken?: string;
  staffNote?: string;
};

type PortableLearningEvent = {
  courseReference: string;
  occurredAt: string;
  eventType: "lesson_started" | "lesson_completed";
};

type ExportRequestContext = {
  authenticatedAccountId: string;
  requestedAccountId: string;
  purposeScopeApproved: boolean;
  rightsScopeReviewed: boolean;
};

function preparePortableEvents(
  context: ExportRequestContext,
  records: LearningRecord[]
): PortableLearningEvent[] | null {
  if (
    !context.purposeScopeApproved ||
    !context.rightsScopeReviewed ||
    context.authenticatedAccountId !== context.requestedAccountId
  ) {
    return null;
  }

  // Bảo vệ theo chủ thể; áp dụng filter ngay tại tầng truy vấn
  // trong hệ thống thật để tránh nạp dữ liệu người khác vào RAM.
  const subjectRecords = records.filter(
    record => record.ownerAccountId === context.requestedAccountId
  );

  return subjectRecords.map(record => ({
    courseReference: record.courseReference,
    occurredAt: record.occurredAt,
    eventType: record.eventType
  }));
}

// Gói minh họa KHÔNG chứa internalRiskScore, sessionToken, staffNote.
// Trước khi xuất thật còn phải đánh giá:
// - Dữ liệu thuộc phạm vi quyền hay không.
// - Quyền và tự do của những người khác.
// - Tính toàn vẹn, lưu tạm, xác thực tải và hết hạn truy cập.
// - Nơi lưu gói, nhật ký và quy trình xóa gói tạm.
~~~

**Giới hạn quan trọng:** Hai cờ boolean trong ví dụ **không phải bằng chứng pháp lý**. Hệ thống thật cần một quy trình phê duyệt đáng tin cậy, xác thực người yêu cầu, đánh giá theo đúng hoạt động xử lý và quyền, chống truy cập chéo tài khoản, giới hạn kích thước, bảo vệ dữ liệu tạm và cơ chế kiểm toán. Việc loại trường staffNote ở ví dụ không kết luận mọi ghi chú nhân viên luôn nằm ngoài mọi quyền.

### 13.1. API contract minh họa

~~~yaml
operation: "request_portable_export"
requester: "authenticated_data_subject"
export_scope:
  data_categories:
    - "profile_fields_provided_by_subject"
    - "eligible_observed_learning_events"
  selected_date_range: "Có thể chọn theo phạm vi yêu cầu"
format_options:
  - "application/json"
  - "text/csv"
approval:
  rights_scope: "reviewed_for_applicable_law"
  third_party_rights: "reviewed"
delivery:
  method: "authenticated_download"
  token: "short_lived_scope_limited"
  object_storage: "private"
  transport: "protected_channel"
verification:
  - "record_count_reconciled"
  - "schema_validated"
  - "no_other_subject_records"
  - "no_credentials_in_export"
  - "temporary_files_expire"
retention: "Theo lịch đã phê duyệt cho gói tạm và audit"
~~~

Mẫu này diễn đạt **thiết kế quản trị và kiểm soát**, không phải đặc tả giao thức hoặc lời khẳng định các điều kiện pháp lý đã tự động đạt.

## 14. Kiểm tra tính toàn vẹn và khả năng dùng lại

### 14.1. Gói đúng định dạng nhưng thiếu bản ghi

Một hệ thống có thể xuất JSON hợp lệ nhưng chỉ lấy 1000 bản ghi đầu tiên. Nếu phạm vi yêu cầu có 20.000 bản ghi đủ điều kiện, vấn đề nằm ở **tính đầy đủ**, không phải định dạng.

Đối với dữ liệu lớn, cần xác định cách phân trang, đồng bộ snapshot, xử lý bản ghi được cập nhật trong lúc xuất, kiểm soát lỗi và đối chiếu số lượng. Không tạo gói trùng lặp hoặc thiếu dữ liệu do job retry.

### 14.2. Quan hệ và thứ tự thời gian

Gói sự kiện cần giữ mốc thời gian và mã liên kết ổn định đủ để người dùng dựng lại lịch sử. Nếu xuất thông tin đơn và mặt hàng ở hai tệp, mã tham chiếu cần cho phép đối chiếu. Nếu dùng nhiều múi giờ, phải mô tả cách chuyển đổi.

### 14.3. Tự động kiểm thử schema

Một bộ kiểm thử có thể gồm:

| Phép thử | Lỗi cần phát hiện |
| --- | --- |
| Parse JSON/CSV | Tệp lỗi cú pháp, encoding không đúng |
| Kiểm tra schema | Thiếu trường bắt buộc, sai kiểu dữ liệu |
| Kiểm tra ngày giờ | Mốc thời gian không có múi giờ, định dạng mơ hồ |
| Kiểm tra quan hệ | Mã khóa học/đơn không khớp bản ghi liên quan |
| So khớp phạm vi | Thiếu trang, sai kỳ dữ liệu, dư tenant khác |
| Kiểm tra dữ liệu nhạy cảm ngoài phạm vi | Token, mật khẩu, thông tin người khác |
| Kiểm tra khả năng nhập lại | Hệ thống thử nghiệm đọc được trường, danh mục mã và mối quan hệ |
| Kiểm tra quyền tải | Người không được phép không thể tải gói |
| Kiểm tra vòng đời gói | Tệp, link và queue tạm hết hạn/xóa theo thiết kế |

Không dùng dữ liệu cá nhân thật trong bộ test không được bảo vệ. Có thể dùng dữ liệu giả, các chuỗi Unicode tiếng Việt, ID có số 0 đầu, ký tự đặc biệt và bản ghi nhiều trang.

### 14.4. Không bảo đảm “nhập vào mọi đối thủ” nhưng phải giảm cản trở không cần thiết

Quyền nhận dữ liệu theo định dạng máy đọc được không đồng nghĩa bất kỳ ứng dụng nào cũng phải nhập được ngay mà không cần ánh xạ. Tuy nhiên, việc xuất một định dạng kỳ dị, thiếu tài liệu và không có công cụ nào đọc được có thể đi ngược mục tiêu hữu ích của khả năng chuyển dữ liệu.

Tổ chức nên **ưu tiên định dạng mở, thông dụng, có phiên bản và data dictionary**, nhất là khi dữ liệu gồm nhiều bản ghi.

## 15. Phối hợp nhà cung cấp và nguồn dữ liệu phân tán

Một ứng dụng có thể lưu profile trong database chính, sự kiện trong data warehouse, thanh toán ở nhà cung cấp ngoài và hỗ trợ khách ở SaaS khác. Việc thực hiện quyền không nên chỉ phụ thuộc vào một nút SQL trên bảng users.

### 15.1. Bản đồ hệ thống theo quyền

| Nguồn | Dữ liệu có thể liên quan | Việc cần xem xét |
| --- | --- | --- |
| Hệ thống tài khoản | Trường người dùng khai và cấu hình | Phạm vi trường, kiểu dữ liệu và quyền truy cập |
| Hệ thống giao dịch | Đơn, thanh toán, dịch vụ người dùng thực hiện | Dữ liệu đủ điều kiện, thông tin người khác, nghĩa vụ lưu chứng từ |
| Event store | Dữ liệu quan sát theo thời gian | Phân trang, retention và căn cứ xử lý |
| Kho phân tích | Bản sao, dữ liệu dẫn xuất/suy luận | Phân biệt dữ liệu quan sát và kết quả phân tích |
| Nhà cung cấp SaaS | Thông tin được xử lý thay mặt hoặc vì mục đích riêng | Vai trò, hợp đồng, hỗ trợ quyền và phạm vi trả dữ liệu |
| Kho tệp/đính kèm | Dữ liệu người dùng tải lên | Định dạng gốc, nội dung hỗn hợp, an toàn tệp |
| Log/backup | Bản sao phục vụ vận hành/phục hồi | Điều kiện quyền, bảo mật, dữ liệu người khác, khả năng truy xuất |

Không tự coi **mọi bản sao** là một tập dữ liệu mới phải xuất trùng lặp. Cần truy vết nguồn chính, lọc dữ liệu phù hợp và giải thích những phạm vi luật cho phép hoặc không yêu cầu.

### 15.2. Hợp đồng với processor

Nếu một bên xử lý dữ liệu thay mặt controller, quan hệ giữa các bên có thể cần quy định hỗ trợ thực hiện quyền của chủ thể dữ liệu theo pháp luật tương ứng. Khi thiết kế hệ thống, cần xác định:

- Ai tiếp nhận yêu cầu và ai có quyền quyết định phạm vi?
- Nhà cung cấp có thể tìm và trả đúng dữ liệu trong hệ thống của họ không?
- Có cấu trúc và phương thức xuất phù hợp không?
- Có kiểm soát truy cập, hạn lưu và xóa tệp tạm không?
- Làm thế nào tránh chồng chéo hoặc chuyển thẳng cho một bên chưa được xác minh?

Không giao toàn bộ quyết định pháp lý cho một API của vendor chỉ vì vendor cung cấp chức năng “Export all”.

### 15.3. Mục đích xử lý khác nhau dẫn đến phạm vi khác nhau

Một dữ liệu như email có thể được dùng cho đăng nhập, gửi giao dịch và quảng cáo, với điều kiện xử lý khác nhau. Việc xác định phạm vi quyền chuyển dữ liệu cần dựa vào **hoạt động xử lý và các điều kiện pháp lý**, không chỉ tên cột email.

## 16. Lưu giữ, xóa và quyền sau khi chuyển dữ liệu

### 16.1. Gói tạm là dữ liệu cá nhân cần bảo vệ

Khi xuất, hệ thống tạo ra **bản sao tập trung mới**. Cần quyết định:

- Gói lưu ở đâu, có mã hóa hoặc biện pháp bảo vệ phù hợp không?
- Ai có thể tải và được phép tải trong bao lâu?
- Có bản sao ở CDN, cache, hàng đợi, hệ thống sao lưu hoặc log không?
- Khi kết thúc, gói và token tải được vô hiệu hóa hoặc xóa thế nào?
- Dữ liệu kiểm toán còn được giữ bao lâu và vì sao?

Không lưu gói export vĩnh viễn chỉ để tránh tạo lại khi người dùng muốn tải sau này. Nếu tổ chức cần lưu theo nghĩa vụ hoặc mục đích phù hợp, phải đánh giá và hạn chế tương ứng.

### 16.2. Dữ liệu nguồn không tự xóa sau export

Việc nhận gói chuyển dữ liệu là **một hoạt động khác** với yêu cầu xóa. Đối với dữ liệu gốc, có thể còn:

- Hoạt động dịch vụ đang diễn ra.
- Giao dịch và nghĩa vụ lưu chứng từ.
- Yêu cầu hoặc tranh chấp chưa hoàn tất.
- Lựa chọn/xử lý cá nhân muốn chấm dứt theo quyền và điều kiện luật định.

Không nên dùng một công tắc “Export & Delete” mà không giải thích riêng hai hệ quả. Cần làm rõ quyền xóa, ngoại lệ và phạm vi của từng yêu cầu theo luật áp dụng.

### 16.3. Sau khi chuyển cho bên mới

Bên nhận mới có thể chịu trách nhiệm và nghĩa vụ riêng đối với dữ liệu được tiếp nhận. Người dùng cần biết họ đang chuyển dữ liệu cho bên nào, loại gì và mục đích dự kiến trong phạm vi thông tin phải cung cấp.

Không nên hứa controller cũ có thể tự động kiểm soát mọi cách bên mới dùng dữ liệu sau khi chuyển; phạm vi trách nhiệm và điều kiện xử lý phải được xác định theo vai trò và pháp luật liên quan.

## 17. Liên hệ với Privacy by Design và quyền riêng tư toàn vòng đời

Một thiết kế tốt không chờ tới khi có yêu cầu đầu tiên mới nghĩ đến khả năng xuất dữ liệu. Ngay khi xây cơ sở dữ liệu, API hoặc tính năng theo dõi, cần cân nhắc:

1. **Nguồn gốc dữ liệu:** Biết dữ liệu nào người dùng nhập, dữ liệu nào được quan sát, suy luận hoặc nhận từ người khác.
2. **Mục đích/cơ sở xử lý:** Gắn hoạt động xử lý với mục đích và căn cứ phù hợp, vì phạm vi quyền có thể phụ thuộc các yếu tố đó.
3. **Định danh an toàn:** Có khóa liên kết dữ liệu đúng cá nhân mà không lộ thông tin của tenant hoặc người khác.
4. **Schema có phiên bản:** Trường được định nghĩa rõ, có kiểu dữ liệu, đơn vị, thời gian và danh mục mã.
5. **Lưu trữ có thể truy xuất:** Không để dữ liệu đủ điều kiện chỉ còn trong log vô cấu trúc hoặc hệ thống vendor không hỗ trợ truy xuất trong thời hạn yêu cầu.
6. **Tối thiểu hóa:** Không thu dữ liệu không cần thiết và không xuất dữ liệu ngoài phạm vi.
7. **Quyền người khác:** Ghi nhận dữ liệu hỗn hợp và cơ chế xem xét phù hợp.
8. **Bảo mật và phân quyền:** Tránh biến công cụ thực hiện quyền thành cổng trích xuất dữ liệu hàng loạt cho kẻ tấn công.
9. **Retirement và xóa:** Có quy trình với dữ liệu tạm, dữ liệu đã hết mục đích và các bản sao.
10. **Kiểm thử:** Duy trì bài kiểm tra định dạng, quyền truy cập, phạm vi và khả năng dùng lại qua các lần thay đổi sản phẩm.

### 17.1. Gắn với quyền được thông tin

Thông báo quyền riêng tư và phần trợ giúp nên giúp người dùng biết **có thể yêu cầu loại dữ liệu nào, kênh liên hệ, cách xác minh, định dạng được hỗ trợ và giới hạn/ngoại lệ theo luật áp dụng**. Không mô tả sai quyền hoặc quảng bá tính năng xuất tự nguyện như nghĩa vụ pháp lý áp dụng cho mọi dữ liệu.

### 17.2. Gắn với tối thiểu hóa dữ liệu

Tối thiểu hóa không chỉ là giới hạn dữ liệu thu. Gói chuyển dữ liệu cũng phải:

- Có đủ dữ liệu đúng phạm vi được yêu cầu.
- Không chứa dữ liệu của người khác ngoài phạm vi phù hợp.
- Không mang theo token, khóa hệ thống hoặc thông tin không cần.
- Không giữ bản sao tạm quá mục đích vận hành.

### 17.3. Gắn với chia sẻ và kiểm soát bên nhận

Với yêu cầu chuyển trực tiếp, danh tính và kênh nhận của controller đích phải được xác minh. Nếu gói được tải về để người dùng tự gửi, cần hướng dẫn bảo vệ tệp và nhận diện rủi ro. Trong cả hai trường hợp, phải hạn chế các bên nội bộ có thể xem gói dữ liệu tập trung.

### 17.4. Gắn với đánh giá tác động quyền riêng tư

Một hệ thống tự động xuất dữ liệu quy mô lớn có thể tạo rủi ro cao nếu xử lý dữ liệu sức khỏe, tài chính, sinh trắc, trẻ em hoặc dữ liệu hỗn hợp nhiều người. **PIA/DPIA**, khi cần theo luật và bối cảnh, có thể đánh giá nguy cơ mạo danh, chia sẻ nhầm, tái nhận diện, trích xuất hàng loạt, lỗi phân quyền và việc lưu gói tạm.

Điều kiện bắt buộc thực hiện đánh giá tác động khác nhau theo luật; không dùng một ngưỡng tự đặt làm kết luận pháp lý chung.

## 18. Các tình huống thực hành

### Tình huống A — Ứng dụng sức khỏe chỉ cung cấp ảnh chụp màn hình

Người dùng ghi lại hoạt động và các chỉ số trong nhiều năm, muốn chuyển sang ứng dụng khác. Hệ thống chỉ cho tải ảnh hoặc PDF trang tổng quan, không có bản ghi theo ngày giờ.

**Phân tích:** Dữ liệu trình bày để đọc có thể không đủ phục vụ mục tiêu máy đọc được. Cần xác định người dùng yêu cầu quyền nào, loại dữ liệu nào đủ điều kiện, có nguồn tự nhập hoặc quan sát nào và các giới hạn do dữ liệu sức khỏe áp dụng.

**Hướng xử lý:** Đánh giá quyền và nguồn; thiết kế CSV/JSON hoặc tiêu chuẩn phù hợp có schema, múi giờ, đơn vị và mã tham chiếu; bảo vệ tệp và kênh giao; kiểm thử khả năng nhập lại bằng dữ liệu giả.

**Bài học:** **Đọc được bằng mắt** và **xử lý lại bằng máy** là hai nhu cầu khác nhau.

### Tình huống B — Tải toàn bộ cơ sở dữ liệu người dùng

Một kỹ sư tạo nút “Tải dữ liệu của tôi” bằng truy vấn tất cả bản ghi gắn với user ID. Gói gồm profile, lịch sử bài học, điểm rủi ro nội bộ, token phiên và một số cuộc hội thoại có dữ liệu của người khác.

**Phân tích:** Chỉ lọc bằng user ID chưa đủ để quyết định phạm vi quyền. Có dữ liệu suy luận, bí mật xác thực và thông tin hỗn hợp. Rủi ro lớn cả về quyền riêng tư lẫn an ninh.

**Hướng xử lý:** Xây data catalog theo nguồn, mục đích và phạm vi; dùng allowlist; kiểm tra dữ liệu hỗn hợp; bỏ bí mật xác thực; phân biệt các quyền khác nhau; có review trước khi cung cấp.

**Bài học:** **Export all** không đồng nghĩa thực hiện đúng quyền chuyển dữ liệu.

### Tình huống C — Người dùng muốn chuyển lịch sử học sang nền tảng mới

Một người có dữ liệu khóa học, thời điểm hoàn thành và sở thích đã tự chọn. Nền tảng mới hỗ trợ CSV, nhưng nền tảng cũ xuất file có một cột duy nhất chứa chuỗi JSON không có hướng dẫn, thời gian thiếu múi giờ và mã trạng thái bằng số.

**Phân tích:** Dữ liệu có thể máy đọc được về mặt cú pháp nhưng khó dùng lại vì thiếu cấu trúc ở mức phù hợp và thiếu ngữ nghĩa.

**Hướng xử lý:** Xuất các bảng CSV tách theo thực thể hoặc JSON có schema; ghi tài liệu enum, thời gian, quan hệ, kiểu trường; kiểm thử import thực tế; không đưa trường không thuộc phạm vi vào chỉ để “đủ schema”.

**Bài học:** Một gói **có thể dùng lại** cần định dạng và mô tả nhất quán, không chỉ tên đuôi tệp.

### Tình huống D — Bên mới yêu cầu nhận trực tiếp qua API

Người dùng yêu cầu dịch vụ A chuyển dữ liệu sang dịch vụ B. B đưa một endpoint, nhưng địa chỉ do một tài khoản không xác minh gửi qua email và không có bằng chứng controller đích thực sự kiểm soát endpoint đó.

**Phân tích:** Có khả năng chuyển về mặt kỹ thuật nhưng chưa rõ **đích nhận có đúng không**. Nếu gửi gói dữ liệu tập trung tới endpoint giả, hậu quả có thể nghiêm trọng.

**Hướng xử lý:** Xác thực yêu cầu và đích, phân quyền theo phạm vi, thỏa thuận format, bảo vệ kênh, kiểm tra khả năng kỹ thuật và chỉ gửi sau khi đáp ứng điều kiện; có phương án người dùng tự nhận gói an toàn khi chuyển trực tiếp chưa khả thi.

**Bài học:** **Khả thi kỹ thuật** không thay thế yêu cầu **đúng bên nhận và đúng phạm vi**.

### Tình huống E — Một cuộc hội thoại có dữ liệu của người thứ ba

Người dùng yêu cầu chuyển toàn bộ lịch sử trao đổi trong ứng dụng. Một số bản ghi có số điện thoại, thông tin sức khỏe hoặc địa chỉ do người khác gửi.

**Phân tích:** Dữ liệu có thể liên quan đến nhiều chủ thể. Phải cân bằng quyền và tự do của người khác với phạm vi quyền đang thực hiện, theo luật áp dụng.

**Hướng xử lý:** Rà soát từng loại dữ liệu hỗn hợp, xác định phần cần cung cấp, biện pháp bảo vệ phù hợp và cách giải thích giới hạn nếu có; không xóa mù quáng mọi hội thoại hoặc xuất toàn bộ không kiểm soát.

**Bài học:** Quyền nhận dữ liệu có cấu trúc cần thực thi **mà không gây ảnh hưởng không phù hợp đến người khác**.

### Tình huống F — Liên kết tải dữ liệu xuất hiện trong log

Ứng dụng tạo file JSON và gửi link tải cho người dùng. Link chứa token dài hạn trong URL; hệ thống log request và công cụ phân tích bên thứ ba tự thu toàn bộ URL.

**Phân tích:** Dù nội dung gói đã đúng, **kênh tải** có thể làm lộ dữ liệu nếu token bị thu bởi bên không được phép. Mỗi bản ghi export tập trung nhiều dữ liệu nên hậu quả có thể lớn.

**Hướng xử lý:** Dùng cơ chế tải đã xác thực và phạm vi chặt; token ngắn hạn hoặc phương thức bảo vệ tương ứng; tránh log URL chứa bí mật, không gửi token tới analytics; giám sát truy cập, xóa tệp tạm và thử nghiệm mạo danh.

**Bài học:** **Bảo mật khâu giao gói** là một phần của việc thực thi quyền, không chỉ bước phụ kỹ thuật.

### Tình huống G — Người dùng muốn chuyển rồi xóa tài khoản

Một người yêu cầu gửi dữ liệu học tập đủ điều kiện sang ứng dụng mới, đồng thời muốn xóa tài khoản cũ. Bộ phận hỗ trợ trả lời rằng đã xuất là phải xóa ngay toàn bộ giao dịch và chứng từ.

**Phân tích:** Chuyển dữ liệu và xóa là hai quyền/quy trình riêng. Có thể còn nghĩa vụ lưu giữ hợp lệ hoặc dữ liệu không còn cần phải được xử lý theo mục đích riêng.

**Hướng xử lý:** Ghi nhận hai yêu cầu và phạm vi, thực hiện xuất an toàn trước khi thay đổi khả năng truy cập nếu phù hợp, đánh giá quyền xóa và ngoại lệ theo luật, xử lý bản sao/nhà cung cấp và phản hồi minh bạch.

**Bài học:** Không gộp các quyền thành một hành động kỹ thuật duy nhất khiến người dùng mất dữ liệu hoặc tổ chức bỏ qua nghĩa vụ.

## 19. Bảng kiểm cho sản phẩm, kỹ thuật và vận hành

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Người dùng đang yêu cầu **truy cập, bản sao, chuyển hay xóa**? | Hồ sơ yêu cầu và phạm vi được xác nhận |
| Đã đánh giá **điều kiện pháp lý** của quyền chuyển dữ liệu chưa? | Căn cứ theo luật áp dụng, loại xử lý và người phụ trách |
| Có thể phân biệt dữ liệu cung cấp, quan sát, suy luận và của người khác không? | Data catalog, lineage và quy tắc phân loại |
| Có nguồn dữ liệu đủ điều kiện nằm ở hệ thống khác hoặc nhà cung cấp không? | Bản đồ hệ thống và đầu mối hỗ trợ quyền |
| Có kiểm tra dữ liệu hỗn hợp và quyền người khác chưa? | Phân tích phạm vi, cách tách/giới hạn có lý do |
| Định dạng có cấu trúc, thông dụng và máy đọc được không? | JSON/CSV/XML hợp lệ và tài liệu định dạng |
| Có schema, đơn vị, múi giờ và danh mục mã rõ không? | Data dictionary, version và sample import |
| Có đủ bản ghi, đúng thời kỳ, không thiếu trang/trùng lặp không? | Đối chiếu nguồn, số bản ghi và kiểm thử pagination |
| Gói có chứa token, bí mật hệ thống hoặc trường ngoài phạm vi không? | Allowlist, kiểm thử dữ liệu nhạy cảm |
| Người yêu cầu được xác minh tương xứng với mức rủi ro không? | Hồ sơ xác thực/ủy quyền theo chính sách |
| Có chống truy cập chéo tenant và đoán ID gói không? | Test phân quyền và kiểm tra tải xuống |
| Tệp tạm và token tải được bảo vệ, hết hạn theo lịch không? | Cấu hình lưu trữ, xóa và test vòng đời |
| Có phản hồi rõ những phần không thể cung cấp và lý do phù hợp không? | Mẫu phản hồi, trạng thái yêu cầu và review |
| Nếu chuyển trực tiếp, có xác minh đúng controller đích không? | Quy trình xác thực đích, kênh và phạm vi |
| Có giảm thiểu ảnh hưởng đến quyền người khác khi chuyển trực tiếp không? | Kiểm tra dữ liệu hỗn hợp và biện pháp bảo vệ |
| Có tách yêu cầu xóa khỏi yêu cầu chuyển không? | Quy trình hai quyền với điều kiện độc lập |
| Bản ghi audit có đủ chứng minh nhưng không chứa quá nhiều dữ liệu không? | Mẫu audit, quyền và retention |
| Có thử dữ liệu tiếng Việt, timestamp, null, dấu phẩy và số 0 đầu không? | Bộ test dữ liệu biên và import thử |
| Có cơ chế kiểm tra lại sau thay đổi schema hoặc vendor không? | Change control, test và owner |
| Có sàng lọc PIA/DPIA hoặc rủi ro bảo mật khi export dữ liệu nhạy cảm không? | Hồ sơ đánh giá khi phù hợp |

## 20. Những nhầm lẫn thường gặp

**“Quyền nhận dữ liệu có cấu trúc đồng nghĩa công ty phải gửi mọi dữ liệu trong tài khoản.”** Không đúng. Phạm vi phụ thuộc quyền, nguồn gốc, cơ sở/cách xử lý, dữ liệu của người khác và luật áp dụng.

**“PDF là định dạng máy đọc được vì máy tính mở được.”** Mở được trên máy khác với khả năng chương trình trích xuất và tái sử dụng dữ liệu theo cấu trúc.

**“CSV hoặc JSON tự động bảo đảm chuyển dữ liệu thành công.”** Không. Còn cần schema, kiểu dữ liệu, đơn vị, mốc thời gian, quan hệ, độ đầy đủ và khả năng tương tác.

**“Dữ liệu suy luận cũng như dữ liệu người dùng cung cấp.”** Cần phân biệt nguồn gốc và phạm vi quyền; trong khung như GDPR, việc chuyển dữ liệu có những điều kiện riêng đối với dữ liệu đã cung cấp.

**“Đã xuất dữ liệu thì phải xóa dữ liệu gốc.”** Chuyển dữ liệu và xóa là quy trình khác nhau, có điều kiện và ngoại lệ riêng.

**“Chỉ cần kiểm tra user ID trong câu lệnh SQL là đủ an toàn.”** Không. Cần xác minh người yêu cầu, phân quyền, phạm vi và bảo mật kênh giao, chống truy cập chéo tài khoản.

**“Có tên người khác trong một bản ghi thì luôn phải từ chối toàn bộ.”** Cần đánh giá quyền và tự do của những người liên quan theo luật áp dụng, xem biện pháp cân bằng phù hợp.

**“Không có API bên nhận thì phải từ chối luôn quyền nhận tệp.”** Điều kiện chuyển trực tiếp và quyền nhận dữ liệu có thể khác nhau; khi chuyển trực tiếp không khả thi, vẫn cần xem nghĩa vụ cung cấp tệp theo phạm vi quyền.

**“Đã gửi link tải là hoàn thành an toàn.”** Nếu link lộ, không có phân quyền hoặc không hết hạn, gói dữ liệu có thể bị truy cập trái phép.

**“Lưu mã hóa dữ liệu ở bên thứ ba thì không cần quản lý nhà cung cấp.”** Phải xem vai trò, quyền truy cập thực tế, cách xuất, giữ và xóa, cũng như điều kiện hỗ trợ quyền.

**“Có thể xuất tất cả nhật ký, token, khóa và ghi chú nội bộ vì tài khoản là của người dùng.”** Điều này vừa có nguy cơ bảo mật vừa có thể vượt phạm vi quyền.

**“Đã chuyển dữ liệu cho ứng dụng mới thì ứng dụng cũ không còn trách nhiệm nào.”** Bên cũ vẫn phải xem nghĩa vụ đối với dữ liệu còn giữ, gói xuất và phản hồi quyền theo luật áp dụng.

**“Mọi quốc gia đều có cùng tiêu chí chuyển dữ liệu như GDPR.”** Không. Cần đối chiếu khung pháp luật và điều kiện thực tế thay vì áp nguyên một mẫu toàn cầu.

## 21. Câu hỏi tự kiểm tra

1. Một ứng dụng giao dịch chỉ cho tải PDF danh sách đơn. Bạn cần kiểm tra những gì để đánh giá có đáp ứng yêu cầu nhận dữ liệu có cấu trúc không?
2. Hãy phân biệt dữ liệu do người dùng nhập, dữ liệu quan sát và điểm dự đoán do mô hình tạo ra. Nhóm nào cần xem xét riêng khi áp dụng quyền theo khung như GDPR?
3. Một người yêu cầu toàn bộ lịch sử trò chuyện có dữ liệu nhạy cảm của người khác. Tổ chức nên tránh hai kết luận cực đoan nào?
4. Vì sao CSV có các cột không mô tả và thời gian không có múi giờ có thể khiến dữ liệu khó dùng lại?
5. Tại sao gói export cần được xem như một đối tượng dữ liệu cá nhân mới có thời hạn lưu và bảo vệ?
6. Người dùng muốn chuyển trực tiếp qua API nhưng endpoint nhận không được xác minh. Những điều kiện nào cần kiểm tra trước khi gửi?
7. Vì sao chức năng xuất nội bộ không tự xác định phạm vi quyền luật định?
8. Một lần export chứa thiếu 40% sự kiện do giới hạn phân trang. Lỗi nằm ở định dạng, tính đầy đủ hay cả hai?
9. Người dùng vừa muốn nhận dữ liệu vừa muốn xóa tài khoản. Làm thế nào phân biệt hai quy trình và các ngoại lệ có thể có?
10. Sau khi đổi nhà cung cấp event store, nhóm cần cập nhật những bản đồ, data contract và bài kiểm thử nào để vẫn phục vụ yêu cầu hợp lệ?

**Khung phân tích:** Đi theo chuỗi **yêu cầu → quyền và điều kiện → xác minh danh tính → nguồn gốc/phạm vi dữ liệu → quyền người khác → định dạng và ngữ nghĩa → kiểm tra đầy đủ/bảo mật → giao hoặc chuyển đúng đích → xóa tệp tạm → phản hồi và bằng chứng**. Nếu một bước còn chưa rõ, ghi trạng thái cần rà soát thay vì suy đoán kết luận pháp lý.

## Kết luận

**Quyền nhận dữ liệu có cấu trúc** hướng đến khả năng cá nhân nhận và sử dụng lại dữ liệu của mình theo định dạng **có cấu trúc, thông dụng và máy đọc được**, trong phạm vi và điều kiện pháp luật áp dụng. Quyền này khác với việc chỉ xem hồ sơ, khác với quyền xóa và không tự bao trùm mọi dữ liệu suy luận hoặc thông tin của người khác.

Muốn thực thi quyền có ý nghĩa thực tế, tổ chức cần **hiểu nguồn gốc và cơ sở xử lý của dữ liệu, phân loại phạm vi, bảo vệ quyền của người khác, lựa chọn schema có thể dùng lại, kiểm tra đầy đủ và tính toàn vẹn, xác minh đúng người và đúng bên nhận, bảo vệ gói xuất, xử lý các bản sao tạm và lưu bằng chứng thích hợp**. Khi các bước đó được thiết kế sẵn trong kiến trúc, danh mục dữ liệu, API và quy trình xử lý yêu cầu, **Privacy by Design** giúp người liên quan thực sự kiểm soát và di chuyển dữ liệu cá nhân của họ mà không tạo thêm rủi ro trong toàn bộ vòng đời dữ liệu.
