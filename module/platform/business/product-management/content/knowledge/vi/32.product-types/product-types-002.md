# Quản trị B2B với nhiều vai trò mua hàng, triển khai và sử dụng

> **Trọng tâm bài học:** Kết nối người quyết định mua, người đưa sản phẩm vào vận hành và người dùng trực tiếp bằng một kết quả nghiệp vụ có thể kiểm chứng. **Nguyên tắc cốt lõi:** Xác minh quyền hạn và bằng chứng ở từng chặng; ký hợp đồng, tích hợp chạy được hay có người đăng nhập đều chưa đủ để kết luận khách hàng đã nhận giá trị.

## Mục tiêu học tập

- Lập bản đồ vai trò B2B, phân biệt quyền mua, quyền chấp nhận triển khai và ảnh hưởng của người ủng hộ.
- Viết giả thuyết vấn đề liên kết nhu cầu người dùng với kết quả của tổ chức và điều kiện triển khai.
- Thiết kế thử nghiệm có phạm vi, người chịu trách nhiệm, chỉ số chính, rào chắn và quy tắc ra quyết định.
- Tính và diễn giải tỷ lệ kích hoạt theo nhóm tài khoản đủ thời gian quan sát, không nhầm với tổng người dùng hoạt động.
- Đề xuất quyết định ưu tiên hoặc mở rộng dựa trên bằng chứng, chi phí phục vụ và các điều kiện chưa đạt.

Trong sản phẩm bán cho doanh nghiệp (B2B), người ký hợp đồng thường không phải người cấu hình hệ thống, người chịu trách nhiệm triển khai hay người dùng hằng ngày. Một hợp đồng có thể được phê duyệt vì mục tiêu giảm chi phí, được nhóm công nghệ đánh giá theo khả năng tích hợp, rồi thất bại vì nhân viên không thể đưa sản phẩm vào công việc thực tế.

Vì thế, quản trị sản phẩm B2B không chỉ là hiểu một “khách hàng doanh nghiệp”. Product Manager (PM) cần hiểu một hệ thống vai trò có mục tiêu, quyền quyết định, mức ảnh hưởng và tiêu chí thành công khác nhau. Công việc của PM là kết nối giá trị cho tổ chức với khả năng mua, triển khai và sử dụng được sản phẩm, thay vì tối ưu riêng từng mắt xích.

Bài học này trình bày cách xác định vấn đề, kiểm chứng giả thuyết, định vị giá trị, ưu tiên tính năng, lập lộ trình, tổ chức ra mắt và dùng số liệu trong bối cảnh đó. Các tình huống và số liệu dưới đây là ví dụ giả định để học phương pháp, không phải chuẩn hiệu suất của thị trường.

## 1. Đơn vị khách hàng không trùng với đơn vị sử dụng

### 1.1. Phân biệt tổ chức, tài khoản và con người

Một cách phân rã hữu ích là:

```text
Tổ chức mua hàng
  ├─ Nhóm ra quyết định và phê duyệt
  ├─ Nhóm triển khai, quản trị và hỗ trợ
  └─ Các nhóm sử dụng
       ├─ Người quản lý quy trình
       └─ Người thực hiện công việc
```

“Tài khoản khách hàng” trong quản trị thương mại có thể tương ứng một doanh nghiệp, một công ty con hoặc một đơn vị kinh doanh. Trong phần mềm, một `tenant` là không gian dữ liệu và cấu hình được tách biệt theo thiết kế sản phẩm. Hai khái niệm này không nhất thiết tương ứng một-một: một tập đoàn có thể mua theo một hợp đồng nhưng vận hành nhiều không gian riêng.

PM cần thống nhất đơn vị phân tích trước khi đọc số liệu. “Có 400 người dùng hoạt động” chưa cho biết đó là 400 người ở một tài khoản lớn hay 400 người ở 40 tài khoản. Trường hợp đầu có thể che giấu rủi ro phụ thuộc một khách hàng; trường hợp sau có thể cho thấy độ phủ thị trường tốt hơn nhưng chi phí phục vụ khác hẳn.

### 1.2. Ba dòng giá trị phải gặp nhau

| Dòng giá trị | Câu hỏi trung tâm | Bằng chứng cần tìm |
|---|---|---|
| Giá trị kinh doanh | Doanh nghiệp đạt kết quả gì và có đáng chi tiền không? | Chỉ số quy trình trước/sau, tác động đã được thống nhất, ý định chi trả có cơ sở |
| Giá trị triển khai | Tổ chức có đưa được sản phẩm vào vận hành không? | Dữ liệu sẵn sàng, tích hợp hoạt động, có người phụ trách và kế hoạch chuyển đổi |
| Giá trị sử dụng | Người làm việc thực tế có hoàn thành việc tốt hơn không? | Hoàn thành tác vụ, giảm bước thừa, ít sai sót, tiếp tục sử dụng trong công việc |

Một sản phẩm có trải nghiệm tốt vẫn có thể không được mua nếu không tạo ra kết quả đủ quan trọng. Ngược lại, một đề xuất tiết kiệm chi phí hấp dẫn vẫn có thể không tạo doanh thu bền vững nếu doanh nghiệp không triển khai được hoặc người dùng tìm cách làm ngoài hệ thống.

Đây là lý do không nên dùng “đã ký hợp đồng” như bằng chứng cuối cùng rằng đã giải quyết đúng vấn đề.

## 2. Lập bản đồ các vai trò trong quyết định B2B

### 2.1. Vai trò được xác định bằng hành vi và quyền hạn

Một người có thể giữ nhiều vai trò; một vai trò cũng có thể thuộc nhiều người. Ở doanh nghiệp nhỏ, giám đốc có thể vừa duyệt ngân sách, vừa triển khai, vừa sử dụng. Ở doanh nghiệp lớn, quyền mua có thể phân tán giữa đơn vị nghiệp vụ, công nghệ và bộ phận mua sắm.

Không suy ra quyền quyết định chỉ từ chức danh. Hãy xác minh ai có thể cho phép tiến lên, ai có thể ngăn lại, ai phải thực hiện công việc và ai chịu hậu quả nếu kết quả không đạt.

| Vai trò | Điều họ thường quan tâm | Quyền hoặc ảnh hưởng cần xác minh | Câu hỏi khám phá phù hợp |
|---|---|---|---|
| Người tài trợ điều hành | Mục tiêu chiến lược, thay đổi cấp tổ chức | Có bảo trợ ưu tiên và tháo gỡ xung đột nguồn lực không? | “Dự án này phục vụ mục tiêu nào trong kỳ?” |
| Người nắm ngân sách | Lợi ích so với tổng chi phí, rủi ro đầu tư | Có quyền phân bổ hoặc phê duyệt khoản chi không? | “Ngân sách lấy từ đâu, điều kiện giải ngân là gì?” |
| Chủ sở hữu quy trình | Kết quả nghiệp vụ, quy tắc vận hành | Có quyền thay đổi quy trình và chấp nhận kết quả không? | “Ai quyết định quy trình mới đã đủ để áp dụng?” |
| Người ủng hộ nội bộ | Giải quyết vấn đề và tạo đồng thuận | Có ảnh hưởng thực tế, hiểu quy trình mua và sẵn sàng vận động không? | “Anh/chị cần bằng chứng gì để trình bày với các bên còn lại?” |
| Người đánh giá kỹ thuật | Kiến trúc, tích hợp, độ tin cậy | Có quyền yêu cầu điều kiện kỹ thuật hoặc bác phương án không? | “Hệ thống nào phải kết nối trước khi sử dụng?” |
| Nhóm an toàn thông tin, quản trị dữ liệu | Kiểm soát truy cập, xử lý dữ liệu, bằng chứng đánh giá | Có quyền chặn triển khai vì rủi ro không được chấp nhận không? | “Dữ liệu nào được phép đưa vào thử nghiệm?” |
| Mua sắm, pháp chế | Điều khoản, quy trình nhà cung cấp, nghĩa vụ các bên | Bước nào bắt buộc và ai có thẩm quyền ký? | “Cần hoàn thành hồ sơ nào trước khi đặt hàng?” |
| Người phụ trách triển khai hoặc quản trị | Cấu hình, chuyển dữ liệu, đào tạo, vận hành | Có đủ thời gian, quyền truy cập và nguồn lực không? | “Ai sẽ làm phần thiết lập và duy trì hằng tháng?” |
| Người dùng trực tiếp | Hoàn thành việc nhanh, đúng, ít phiền | Có thể chọn không dùng hoặc quay về cách cũ không? | “Hãy kể lần gần nhất anh/chị xử lý công việc này.” |
| Đội hỗ trợ vận hành nội bộ | Sự cố, yêu cầu trợ giúp, khả năng tự xử lý | Có chịu chi phí hỗ trợ sau ra mắt không? | “Khi có lỗi, ai tiếp nhận và giải quyết?” |

Các mối quan tâm trong bảng chỉ là giả thuyết mở đầu. Không nên gán cho mọi người mua vai trò “chỉ quan tâm tiền”, hoặc cho mọi người dùng vai trò “chỉ quan tâm giao diện”. Họ có thể chia sẻ mục tiêu nhưng khác nhau về cách đo và thời hạn chịu trách nhiệm.

### 2.2. Người ủng hộ không đồng nghĩa với người có quyền mua

Một người nhiệt tình trong buổi trình diễn có thể là người dùng có ảnh hưởng nhưng không biết ngân sách, không tiếp cận được người phê duyệt hoặc không có nguồn lực triển khai. Nếu PM chỉ làm việc với người đó, thông tin thu được dễ thiên về tính năng mà thiếu điều kiện để giao dịch và triển khai xảy ra.

Hãy kiểm chứng người ủng hộ qua hành động có thể quan sát: họ giới thiệu đúng người liên quan, giúp xác nhận vấn đề bằng dữ liệu, dành thời gian cho thử nghiệm và giải thích được đường đi của quyết định. Không yêu cầu họ chia sẻ thông tin nội bộ ngoài quyền hạn; mục tiêu là thiết kế sự hợp tác có căn cứ, không phải khai thác chính trị tổ chức.

### 2.3. Bản đồ quan hệ cần thể hiện sự chưa biết

Một mẫu ghi nhận tối thiểu:

| Người/nhóm | Vai trò trong quyết định | Kết quả mong muốn | Điều kiện chấp nhận | Mức ảnh hưởng đã xác minh | Bằng chứng và ngày xác nhận | Khoảng trống cần làm rõ |
|---|---|---|---|---|---|---|
| Trưởng vận hành | Chủ quy trình, người ủng hộ | Giảm chậm xử lý yêu cầu | Thử nghiệm không làm gián đoạn công việc | Có thể phê duyệt phạm vi thử nghiệm | Phỏng vấn trực tiếp | Chưa rõ quyền duyệt mua toàn công ty |
| Bộ phận tài chính | Chưa xác định người duyệt ngân sách | Kiểm soát chi phí | Chưa biết | Chưa xác minh | Người ủng hộ giới thiệu | Cần xác nhận người có thẩm quyền |

Cột “chưa biết” ngăn nhóm biến suy đoán thành sự thật. Khi một người chuyển việc hoặc dự án đổi đơn vị chủ trì, bản đồ cần được cập nhật; đây là tài liệu làm việc, không phải sơ đồ tổ chức cố định.

## 3. Khám phá vấn đề mà không nhầm yêu cầu với nhu cầu

### 3.1. Nghiên cứu theo cả chiều dọc và chiều ngang

**Theo chiều dọc:** tìm hiểu trong cùng một tài khoản, từ người nắm mục tiêu đến người dùng và người triển khai. Cách này giúp thấy bất đồng về định nghĩa thành công và các bước chuyển giao bị đứt.

**Theo chiều ngang:** gặp cùng một vai trò ở các tài khoản phù hợp với phân khúc dự kiến. Cách này giúp phân biệt một vấn đề lặp lại trên thị trường với một yêu cầu chỉ có ở một tổ chức.

Cần kết hợp hai chiều. Chỉ phỏng vấn nhiều lãnh đạo có thể bỏ lỡ thao tác gây lỗi hằng ngày. Chỉ quan sát người dùng lại có thể bỏ lỡ yêu cầu tích hợp hoặc điều kiện ngân sách khiến sản phẩm không được chọn.

### 3.2. Hỏi về sự kiện đã xảy ra

Các câu hỏi có giá trị hơn lời hứa chung chung:

- Lần gần nhất công việc bị chậm hoặc sai là khi nào? Ai phải xử lý hậu quả?
- Hiện tổ chức dùng công cụ và bước thủ công nào? Vì sao vẫn giữ cách đó?
- Một hồ sơ đi qua những người nào từ lúc tạo đến lúc hoàn tất?
- Chi phí của vấn đề nằm ở thời gian chờ, thao tác lặp lại, sai sót hay cơ hội bỏ lỡ?
- Trước đây đã thử giải pháp nào? Bước nào không đi đến sử dụng thực tế?
- Nếu có giải pháp mới, phần việc nào tổ chức phải tự làm để áp dụng?
- Ai có thể nói “không” ở mỗi giai đoạn và vì lý do gì?

Lời nói “cần có bảng điều khiển” chưa chứng minh bảng điều khiển là giải pháp tốt. Có thể nhu cầu thực là phát hiện hồ sơ quá hạn, phân công lại trách nhiệm hoặc có bằng chứng phục vụ họp vận hành.

### 3.3. Viết vấn đề theo vai trò nhưng liên kết bằng một kết quả

Ví dụ sản phẩm quản lý yêu cầu bảo trì cho chuỗi cơ sở:

- **Người quản lý vận hành:** khó biết yêu cầu nào đang bị treo nên can thiệp muộn.
- **Nhân viên tại cơ sở:** phải nhập lại thông tin qua nhiều kênh và không biết đã được tiếp nhận hay chưa.
- **Kỹ thuật viên:** nhận yêu cầu thiếu vị trí hoặc hình ảnh nên phải hỏi lại.
- **Quản trị hệ thống:** chưa có nguồn danh sách cơ sở đáng tin cậy để thiết lập quyền truy cập.
- **Người nắm ngân sách:** chưa thấy bằng chứng giải pháp mới tạo kết quả tốt hơn cách hiện tại sau khi tính cả công triển khai.

Kết quả chung có thể là giảm thời gian từ lúc phát sinh yêu cầu đến khi xử lý xong, không đánh đổi bằng việc tăng sai sót hoặc giấu các trường hợp khó. Mỗi vai trò đóng góp một phần vào kết quả đó.

Một tuyên bố vấn đề tốt có thể là:

> Với chuỗi cơ sở có đội bảo trì dùng chung, yêu cầu thiếu thông tin và không có chủ sở hữu rõ ràng làm kéo dài thời gian xử lý. Chúng ta cần kiểm chứng liệu thu thập đúng thông tin và chỉ định trách nhiệm ngay từ đầu có giảm số vòng hỏi lại mà không tăng đáng kể công nhập liệu hay không.

Tuyên bố này mô tả đối tượng, bối cảnh, cơ chế gây vấn đề và giả thuyết có thể kiểm tra. Nó chưa khóa giải pháp thành một danh sách màn hình.

## 4. Xác định phân khúc và định vị theo hệ thống giá trị

### 4.1. Hồ sơ khách hàng phù hợp không chỉ gồm quy mô và ngành

Hồ sơ khách hàng mục tiêu, thường gọi là ICP, cần đủ cụ thể để chọn nơi sản phẩm có cơ hội tạo giá trị lặp lại. Ngoài quy mô và ngành, hãy xem:

- Mức độ cấp thiết và tần suất của vấn đề.
- Độ phức tạp của quy trình, số đơn vị và nhóm liên quan.
- Hệ thống đang dùng, chất lượng dữ liệu và năng lực triển khai.
- Người chịu trách nhiệm kết quả và nguồn ngân sách.
- Điều kiện kiểm soát dữ liệu, bảo mật và vận hành.
- Mức thay đổi hành vi mà tổ chức chấp nhận.
- Khả năng được phục vụ bằng sản phẩm và mô hình hỗ trợ hiện có.

Hai doanh nghiệp cùng 500 nhân viên có thể khác nhau hoàn toàn về độ phù hợp: một bên có chủ quy trình rõ và dữ liệu dùng được; bên kia chưa thống nhất quy trình cơ bản. Khác biệt này tác động đến thời gian đạt giá trị và chi phí phục vụ, không chỉ khả năng bán.

### 4.2. Cùng một sản phẩm, nhiều cách giải thích giá trị

Định vị cốt lõi phải nhất quán nhưng có thể diễn đạt theo vai trò:

| Vai trò | Thông điệp giá trị | Bằng chứng nên đi kèm |
|---|---|---|
| Người nắm ngân sách | Có thể cải thiện hiệu quả vận hành với tổng chi phí nhìn thấy được | Mô hình giá trị, chi phí triển khai, kết quả thử nghiệm có giới hạn rõ |
| Chủ quy trình | Nhìn được yêu cầu đang mắc ở đâu và ai cần xử lý | Luồng tác vụ thật, quy tắc trách nhiệm và số liệu quy trình |
| Người dùng | Gửi đủ thông tin một lần và biết trạng thái tiếp theo | Thử tác vụ trên thiết bị, điều kiện làm việc và dữ liệu đại diện |
| Người triển khai | Có thể cấu hình, kết nối và vận hành theo năng lực hiện có | Danh sách điều kiện, tài liệu thiết lập, phương án hỗ trợ và khôi phục |

Không được hứa “không cần thay đổi quy trình” với người mua rồi yêu cầu người dùng thay đổi toàn bộ cách làm. Những thông điệp mâu thuẫn có thể giúp thắng một cuộc trao đổi nhưng làm hỏng kỳ vọng khi triển khai.

### 4.3. Chọn mô hình tiếp cận phù hợp

Sản phẩm B2B có thể được dùng thử từ dưới lên, được lãnh đạo chỉ định từ trên xuống, hoặc kết hợp cả hai. Một công cụ nhóm nhỏ có thể cho phép tự đăng ký và trải nghiệm trước khi mua. Sản phẩm đụng đến dữ liệu nhạy cảm hoặc thay đổi quy trình diện rộng có thể cần đánh giá và triển khai có kiểm soát.

PM không nên mặc định “B2B luôn bán qua đội bán hàng” hay “dùng tốt thì tự lan rộng”. Hãy kiểm tra ai có thể bắt đầu, ai có thể trả tiền, dữ liệu nào cần phê duyệt và lúc nào việc mở rộng vượt khỏi quyền của một nhóm.

## 5. Từ hành trình mua đến hành trình tạo giá trị

### 5.1. Hai hành trình có liên quan nhưng không đồng nhất

| Chặng | Tiến triển phía khách hàng | Rủi ro cần kiểm tra | Bằng chứng qua chặng |
|---|---|---|---|
| Nhận ra vấn đề | Có người chịu trách nhiệm và lý do cần thay đổi | Vấn đề không đủ ưu tiên | Tình huống thực, hậu quả, mục tiêu được xác nhận |
| Đánh giá lựa chọn | So sánh với cách hiện tại và các phương án khác | So sánh bằng danh sách tính năng nhưng bỏ qua kết quả | Tiêu chí lựa chọn, điều kiện loại trừ, người đánh giá |
| Kiểm chứng | Thử giả thuyết giá trị và tính khả thi | Bản trình diễn đẹp nhưng không vận hành được | Kết quả thử nghiệm trên phạm vi và dữ liệu đã thống nhất |
| Phê duyệt mua | Hoàn thành ngân sách và quy trình mua | Chưa xác định thẩm quyền hoặc điều khoản không phù hợp | Các phê duyệt và thỏa thuận cần thiết |
| Triển khai | Cấu hình, chuyển dữ liệu, đào tạo, phân quyền | Hợp đồng xong nhưng thiếu nguồn lực phía khách hàng | Kiểm tra sẵn sàng và chấp nhận triển khai |
| Đưa vào công việc | Người dùng hoàn thành tác vụ bằng quy trình mới | Có tài khoản nhưng vẫn làm ngoài hệ thống | Tác vụ thật hoàn tất, sử dụng lặp lại có ý nghĩa |
| Đánh giá và mở rộng | Xem giá trị, quyết định duy trì hoặc mở rộng | Mua thêm trước khi chứng minh khả năng phục vụ | Kết quả được đối chiếu, phạm vi mới và nguồn lực phù hợp |

Các chặng có thể lặp hoặc diễn ra song song. Đây là khung đặt câu hỏi, không phải quy trình bán hàng cứng nhắc áp cho mọi công ty.

### 5.2. Bàn giao cần mang theo bối cảnh, không chỉ thông tin liên hệ

Gói bàn giao từ bán hàng sang triển khai nên có:

1. Vấn đề và kết quả khách hàng kỳ vọng, bao gồm cách đo và mốc nền.
2. Vai trò, chủ sở hữu quy trình, người quyết định và đầu mối vận hành.
3. Phạm vi đã mua, phần ngoài phạm vi và điều kiện phụ thuộc.
4. Những gì đã được cam kết, ai phê duyệt cam kết và hạn thực hiện nếu có.
5. Nguồn dữ liệu, tích hợp, cách cấp quyền và các đánh giá còn mở.
6. Nguồn lực phía khách hàng, phạm vi đợt đầu và tiêu chí được phép mở rộng.
7. Rủi ro đã biết và phương án xử lý khi điều kiện không đạt.

Một dòng “khách hàng muốn triển khai nhanh” không thay thế được kế hoạch có người chịu trách nhiệm và điều kiện cụ thể.

## 6. Thiết kế thử nghiệm B2B có thể dẫn đến quyết định

### 6.1. Chọn đúng sự chưa chắc chắn cần giảm

Cần phân biệt:

- **Trình diễn:** giúp các bên hiểu giải pháp, chưa chứng minh dùng được trong vận hành.
- **Kiểm chứng kỹ thuật:** kiểm tra một giả thuyết như tích hợp, độ tương thích hoặc khả năng xử lý dữ liệu. Kết quả tốt không tự chứng minh người dùng chấp nhận.
- **Thử nghiệm vận hành giới hạn:** đưa giải pháp vào một phần công việc thật để đánh giá giá trị, hành vi sử dụng và khả năng triển khai.

Nếu rủi ro lớn nhất là dữ liệu đầu vào không đủ tốt, đo mức hài lòng sau một buổi trình diễn không giúp giải quyết rủi ro đó. Nếu rủi ro là người dùng không đổi thói quen, một kết nối API chạy thành công cũng chưa đủ.

### 6.2. Mẫu thỏa thuận thử nghiệm

Ví dụ giả định với sản phẩm quản lý bảo trì:

| Thành phần | Nội dung minh họa |
|---|---|
| Giả thuyết | Biểu mẫu theo loại sự cố và người chịu trách nhiệm rõ sẽ giảm các lượt hỏi lại |
| Phạm vi | 3 cơ sở, một nhóm kỹ thuật, các yêu cầu bảo trì thông thường; không đưa các tình huống khẩn cấp vào thử nghiệm |
| Thời gian | 2 tuần thu thập mốc nền, 1 tuần thiết lập và làm quen, 4 tuần vận hành để quan sát |
| Người sở hữu | Trưởng vận hành xác nhận kết quả; quản trị khách hàng chuẩn bị dữ liệu và người dùng; phía nhà cung cấp có đầu mối triển khai |
| Chỉ số chính | Tỷ lệ yêu cầu bị trả lại vì thiếu thông tin |
| Chỉ số hỗ trợ | Trung vị thời gian đến lần xử lý đầu; tỷ lệ yêu cầu hoàn tất theo quy trình |
| Rào chắn | Không tăng đáng kể công nhập; không để mất yêu cầu; xử lý quyền truy cập đúng phạm vi |
| Ngưỡng quyết định giả định | Giảm tỷ lệ thiếu thông tin từ 30% xuống không quá 15%; trung vị nhập yêu cầu không quá 3 phút; không có sự cố mất dữ liệu hoặc truy cập sai phạm vi |
| Quyết định sau thử nghiệm | Mở rộng, điều chỉnh rồi kiểm tra lại, hoặc dừng; người có quyền quyết định được xác nhận trước |

Các ngưỡng trên chỉ minh họa cách thiết kế, không phải mục tiêu áp cho mọi sản phẩm. Trước khi bắt đầu, hai bên cần thống nhất định nghĩa “thiếu thông tin”, cách lấy mẫu, loại yêu cầu được tính và cách phát hiện yêu cầu đi ngoài hệ thống.

### 6.3. Tránh diễn giải quá mức

Giả sử mốc nền có 200 yêu cầu, 60 yêu cầu bị trả lại vì thiếu thông tin: tỷ lệ là `60 / 200 = 30%`. Trong giai đoạn thử nghiệm có 180 yêu cầu, 18 yêu cầu bị trả lại: `18 / 180 = 10%`. Mức giảm là **20 điểm phần trăm**, tương đương giảm tương đối khoảng **66,7%** so với mốc nền.

Kết quả mô tả tốt hơn chưa chứng minh toàn bộ thay đổi do sản phẩm gây ra. Có thể loại yêu cầu, nhân sự hoặc tải công việc đã thay đổi. PM cần kiểm tra những khác biệt này, xem dữ liệu theo nhóm phù hợp và nêu giới hạn trước khi dùng kết quả để bán cho tài khoản khác. Nếu có thiết kế so sánh hợp lý và khả thi, bằng chứng về tác động sẽ mạnh hơn.

Một thử nghiệm có nhiều hỗ trợ thủ công từ đội sản phẩm cũng có thể đánh giá quá cao khả năng triển khai đại trà. Cần ghi lại phần công đó thay vì coi như chi phí bằng không.

### 6.4. Kiểm chứng cả khả năng mua và cam kết triển khai

Một khách hàng đạt kết quả sử dụng nhưng không có nguồn ngân sách hoặc người chịu trách nhiệm vận hành có thể chưa sẵn sàng mua. Ngược lại, có ngân sách không có nghĩa là vấn đề phù hợp.

Các tín hiệu có giá trị gồm việc dành nhân sự triển khai, thống nhất tiêu chí thành công, chuẩn bị dữ liệu đúng phạm vi, tham gia đánh giá kết quả và làm rõ quy trình phê duyệt. Không biến thử nghiệm thành dự án tùy biến không có điểm kết thúc; thay đổi phạm vi phải đi cùng cập nhật thời gian, nguồn lực và câu hỏi cần trả lời.

## 7. Ưu tiên tính năng khi mỗi bên muốn một điều khác nhau

### 7.1. Phân loại trước khi chấm điểm

| Loại nhu cầu | Ví dụ | Cách xử lý |
|---|---|---|
| Điều kiện bắt buộc để phục vụ phân khúc mục tiêu | Tách quyền truy cập giữa các đơn vị | Xác minh mức cần thiết; coi là điều kiện khả thi, không dùng điểm số để bỏ qua rủi ro không chấp nhận được |
| Năng lực giải quyết vấn đề chung | Chỉ định người chịu trách nhiệm và cảnh báo yêu cầu tồn | Ưu tiên theo kết quả, độ phủ tài khoản phù hợp và bằng chứng |
| Cải thiện khả năng triển khai | Nhập dữ liệu có kiểm tra lỗi và xem trước | Đánh giá tác động đến thời gian đạt giá trị, công hỗ trợ và tỷ lệ triển khai thành công |
| Cấu hình hợp lý | Tùy chỉnh một số trạng thái trong giới hạn sản phẩm | Thiết kế giới hạn rõ, tránh cấu hình đến mức không thể hỗ trợ |
| Tùy biến riêng | Nhánh quy trình đặc thù của một khách hàng | Tính đủ chi phí, độ lệch chiến lược và nghĩa vụ bảo trì; có thể từ chối hoặc tách thành dịch vụ phù hợp |

Một yêu cầu được mô tả bằng công nghệ như “cần đăng nhập một lần” vẫn phải gắn với vấn đề cụ thể: cấp phát tài khoản, thu hồi quyền, trải nghiệm đăng nhập hay quy định kiểm soát. Không mặc định mọi tài khoản đều cần cùng mức giải pháp, nhưng cũng không bỏ qua yêu cầu thiết yếu chỉ vì ít người dùng trực tiếp thao tác vào tính năng đó.

### 7.2. Đánh giá giá trị ở cấp tài khoản và cấp danh mục

Trước mỗi quyết định lớn, hỏi:

1. Những tài khoản nào gặp vấn đề này? Có thuộc phân khúc mục tiêu không?
2. Đây là điều kiện mua, điều kiện triển khai, hay cải thiện khi đã dùng?
3. Bằng chứng trực tiếp là gì? Có đang nghe một người nói thay toàn bộ tổ chức không?
4. Năng lực này có tái sử dụng được mà không tạo nhiều nhánh sản phẩm không?
5. Chi phí xây dựng, vận hành, bảo mật, tài liệu và hỗ trợ dài hạn là bao nhiêu?
6. Làm việc này sẽ trì hoãn kết quả nào khác? Có phương án cấu hình hoặc thay đổi quy trình ít tốn hơn không?

Không cộng lặp doanh thu khi nhiều bên bán hàng ghi cùng một cơ hội vào nhiều tính năng. Doanh thu của hợp đồng không nên được gán toàn bộ cho từng hạng mục độc lập rồi cộng lại. Đối với cơ hội chưa chắc chắn, ghi rõ độ tin cậy và phụ thuộc thay vì trình bày như doanh thu đã có.

### 7.3. Ví dụ quyết định ưu tiên

Giả sử nhóm sản phẩm có ba đề xuất:

- Một báo cáo riêng cho khách hàng lớn, chưa thấy nhu cầu tương tự ở tài khoản khác.
- Công cụ nhập danh sách cơ sở có kiểm tra lỗi, đang làm chậm việc triển khai của nhiều tài khoản đúng phân khúc.
- Cải thiện luồng phân công, liên quan trực tiếp đến yêu cầu bị bỏ quên và mục tiêu vận hành đã chọn.

Không có thứ tự đúng chỉ từ mô tả trên. PM cần kiểm tra mức nghiêm trọng, số tài khoản bị ảnh hưởng, công sức và các cam kết hiện có. Nếu nhập dữ liệu đang chặn toàn bộ việc đạt giá trị, nó có thể được ưu tiên trước một tính năng dễ trình diễn hơn. Nếu báo cáo riêng là cam kết đã được phê duyệt trong hợp đồng, cần xử lý nghĩa vụ đó minh bạch, không đơn giản bỏ khỏi lộ trình vì điểm ưu tiên thấp.

Lộ trình nên mô tả kết quả như “giảm công thiết lập tài khoản mới” hoặc “giảm yêu cầu không có chủ sở hữu”, kèm bằng chứng và điều kiện kiểm chứng. Danh sách tính năng và ngày giao chỉ là một phần, không thay thế chiến lược sản phẩm.

## 8. Thiết kế sản phẩm để có thể triển khai và vận hành

### 8.1. Phân biệt người quản trị với người dùng cuối

Trải nghiệm B2B thường bao gồm cả “sản phẩm để quản trị sản phẩm”:

- Tạo tổ chức, nhóm, đơn vị và quan hệ giữa các đơn vị.
- Mời, cấp vai trò, thay đổi và thu hồi quyền của thành viên.
- Nhập dữ liệu, xử lý lỗi và tránh tạo bản ghi trùng.
- Thiết lập quy trình trong giới hạn hỗ trợ được.
- Theo dõi thay đổi quan trọng và chẩn đoán sự cố.
- Quản lý tích hợp, thông báo và cấu hình theo môi trường vận hành.
- Xuất dữ liệu hoặc kết thúc sử dụng theo thỏa thuận và chính sách phù hợp.

Những năng lực này không tự động cần mức độ phức tạp giống nhau cho mọi phân khúc. PM phải quyết định dựa trên rủi ro, công việc và mô hình phục vụ, thay vì xây toàn bộ danh mục “tính năng doanh nghiệp” trước khi biết ai cần.

### 8.2. Phân quyền phải phản ánh trách nhiệm thực tế

Trong ví dụ bảo trì, người gửi có thể xem yêu cầu của mình; quản lý cơ sở xem phạm vi cơ sở; kỹ thuật viên được giao xử lý xem thông tin cần thiết; quản trị tổ chức quản lý thành viên theo thẩm quyền. Việc dùng chức danh làm tên vai trò không đủ để bảo đảm quyền đúng.

PM cần cùng kỹ thuật và người phụ trách dữ liệu làm rõ:

- Đối tượng nào cần được bảo vệ và phạm vi nào được phép truy cập.
- Ai có quyền cấp quyền cho ai, và cần phê duyệt ở đâu.
- Điều gì xảy ra khi một người đổi nhóm, nghỉ việc hoặc một tài khoản ngừng hợp đồng.
- Hành động nào cần ghi nhận để điều tra và đối chiếu trách nhiệm.
- Cách kiểm tra quyền khi dùng tích hợp hoặc xuất dữ liệu, không chỉ trên giao diện.

Không dùng dữ liệu thật ngoài phạm vi cho phép để làm bản trình diễn hay thử nghiệm. Tài liệu kiểm soát và câu trả lời đánh giá cần được người có trách nhiệm xác nhận; PM không tự hứa tuân thủ một yêu cầu mà tổ chức chưa chứng minh được.

### 8.3. Tích hợp là một phần của trải nghiệm

Với người dùng, một luồng nhập dữ liệu thất bại hoặc trạng thái không được cập nhật có thể là “sản phẩm không dùng được”, dù từng màn hình hoạt động đúng. Hãy đưa vào yêu cầu sản phẩm:

- Hệ thống nào là nguồn dữ liệu gốc cho từng trường quan trọng.
- Ai xử lý khi dữ liệu không hợp lệ hoặc kết nối bị gián đoạn.
- Cách người vận hành biết việc đồng bộ đã thành công hay cần can thiệp.
- Cách tránh thao tác lặp gây trùng và cách đối chiếu sau khi khôi phục.
- Giới hạn đã thống nhất với khách hàng về thời gian cập nhật và khả năng phục vụ.

Đây là quyết định về kết quả vận hành và trách nhiệm. Chi tiết kỹ thuật cần được thiết kế và xác minh bởi nhóm có chuyên môn, thay vì ghi lời hứa tuyệt đối như “không bao giờ mất dữ liệu”.

## 9. Triển khai là quá trình thay đổi hành vi tổ chức

### 9.1. Một kế hoạch triển khai tối thiểu

| Chặng triển khai | Đầu ra cần đạt | Người chịu trách nhiệm phía khách hàng | Điều kiện để đi tiếp |
|---|---|---|---|
| Khởi động | Phạm vi, mục tiêu, đầu mối, lịch và rủi ro | Chủ quy trình hoặc người bảo trợ được phân công | Hai bên hiểu giống nhau về kết quả và nguồn lực |
| Chuẩn bị | Dữ liệu, tích hợp, phân quyền, tài liệu | Quản trị và người phụ trách kỹ thuật | Các kiểm tra sẵn sàng đạt; lỗi quan trọng đã xử lý |
| Làm quen giới hạn | Nhóm đại diện thực hiện được tác vụ | Người quản lý nhóm và người dùng đại diện | Hoàn thành tình huống công việc, không chỉ xem hướng dẫn |
| Vận hành đợt đầu | Một phạm vi thật chạy theo quy trình mới | Chủ quy trình | Đạt tiêu chí sử dụng, chất lượng và hỗ trợ |
| Mở rộng | Thêm nhóm hoặc đơn vị với điều kiện đã kiểm chứng | Chủ triển khai | Nguồn lực hỗ trợ đủ, rủi ro đợt trước được giải quyết |
| Bàn giao vận hành | Có người tiếp nhận, cách đo và cơ chế xử lý sự cố | Người quản trị, hỗ trợ nội bộ | Không phụ thuộc vào cá nhân trong đội dự án |

Với quy trình có ảnh hưởng lớn, cần có phương án quay lại hoặc tiếp tục công việc khi hệ thống mới chưa dùng được. Nếu chạy song song với cách cũ trong một thời gian, phải chỉ rõ đâu là nguồn dữ liệu chính và ai đối chiếu; chạy song song không kiểm soát có thể làm tăng nhập liệu và gây mâu thuẫn dữ liệu.

### 9.2. Xác định trách nhiệm ở từng quyết định

Có thể dùng RACI: người thực hiện, người chịu trách nhiệm cuối cùng, bên cần tham vấn và bên cần được thông tin. Không cần biến mọi công việc nhỏ thành một ma trận lớn. Bắt đầu từ những quyết định dễ bị bỏ trống:

- Ai chấp nhận dữ liệu đã đủ tốt để chuyển?
- Ai đồng ý mở quyền cho nhóm người dùng đầu tiên?
- Ai quyết định dừng hoặc lùi ngày triển khai?
- Ai xác nhận kết quả thử nghiệm và cho phép mở rộng?
- Ai tiếp nhận sự cố sau khi dự án bàn giao?

Với mỗi quyết định, nên có một đầu mối chịu trách nhiệm cuối cùng được xác nhận. Nếu thực tế cần nhiều cấp phê duyệt, ghi rõ trình tự và điều kiện thay vì để tất cả cùng “phụ trách” nhưng không ai chốt.

### 9.3. Đào tạo theo công việc, không theo menu

Người gửi yêu cầu cần biết tạo một yêu cầu đủ thông tin và kiểm tra phản hồi. Kỹ thuật viên cần biết nhận việc, cập nhật và hoàn tất. Quản trị cần biết thêm người và thu hồi quyền. Một buổi giới thiệu toàn bộ menu cho mọi người thường không thay thế được hướng dẫn theo nhiệm vụ.

Đo khả năng hoàn thành tình huống điển hình sau hướng dẫn, theo dõi các điểm người dùng cần trợ giúp và sửa thiết kế nếu cùng một lỗi lặp lại. Không dùng đào tạo như giải pháp mặc định cho vấn đề do giao diện hoặc quy trình gây ra.

## 10. Đo thành công ở cả cấp tài khoản, nhóm và cá nhân

### 10.1. Xây chuỗi đo từ điều kiện đến kết quả

```mermaid
flowchart TD
    A["Xác nhận vai trò và kết quả cần đạt"] --> B["Kiểm tra dữ liệu, quyền và nguồn lực"]
    B --> C{"Đủ điều kiện triển khai?"}
    C -->|Chưa| D["Chỉ định người xử lý điều kiện còn thiếu"]
    D --> B
    C -->|Đủ| E["Hoàn thành thiết lập và kết nối"]
    E --> F["Đạt giá trị đầu tiên bằng tác vụ thật"]
    F --> G["Sử dụng lặp lại trong công việc"]
    G --> H["Đối chiếu kết quả nghiệp vụ và rào chắn"]
    H --> I{"Đủ bằng chứng để mở rộng?"}
    I -->|Có| J["Quyết định duy trì hoặc mở rộng có kiểm soát"]
    I -->|Chưa| K["Điều chỉnh hoặc dừng theo nguyên nhân"]
    K --> A
```

Các mũi tên thể hiện giả thuyết cần theo dõi, không khẳng định quan hệ nhân quả đã được chứng minh. Ví dụ sử dụng tăng có thể do đợt đào tạo hoặc lượng công việc tăng, chưa chắc do sản phẩm tạo giá trị hơn.

### 10.2. Định nghĩa các chỉ số bằng mẫu số rõ ràng

| Chỉ số | Cách định nghĩa minh họa | Lưu ý |
|---|---|---|
| Tỷ lệ hoàn thành triển khai | Số tài khoản trong một nhóm bắt đầu triển khai đã đạt tiêu chí sẵn sàng / tổng tài khoản của nhóm đó | Chọn thời hạn quan sát nhất quán; không trộn tài khoản vừa bắt đầu với tài khoản đã đủ thời gian |
| Thời gian đến giá trị đầu tiên | Từ mốc khởi động đã thống nhất đến sự kiện giá trị đầu tiên | Ghi rõ mốc bắt đầu; báo cáo trung vị và phần chậm, không chỉ trung bình |
| Tỷ lệ kích hoạt tài khoản | Tài khoản đạt sự kiện giá trị đã định nghĩa / tài khoản đủ điều kiện trong cùng nhóm quan sát | Tạo quản trị viên hoặc đăng nhập một lần thường chưa phải giá trị |
| Độ phủ sử dụng | Người hoặc nhóm có tác vụ có ý nghĩa / người hoặc nhóm được xác định là cần tham gia | Phân biệt được cấp tài khoản, được mời và thực sự cần dùng |
| Kết quả quy trình | Ví dụ tỷ lệ thiếu thông tin, thời gian chờ hoặc tỷ lệ xử lý lại | Cần mốc nền, phân loại công việc và kiểm tra tác dụng phụ |
| Chi phí phục vụ | Công triển khai, hỗ trợ và vận hành theo tài khoản hoặc phân khúc | Ghi nhận cả công thủ công chưa xuất hiện trong sản phẩm |
| Duy trì khách hàng | Tài khoản tiếp tục tại thời điểm đánh giá / tài khoản đến hạn đánh giá trong nhóm | Không đưa tài khoản chưa đến hạn vào mẫu số để làm đẹp tỷ lệ |

Tại sản phẩm dùng theo chu kỳ tháng, người dùng không hoạt động mỗi ngày chưa chắc là rủi ro. Chọn nhịp đo phù hợp với công việc, thay vì mặc định dùng số người hoạt động hằng ngày cho mọi B2B.

### 10.3. Ví dụ: tổng người dùng tăng nhưng triển khai chưa tốt

Giả sử một nhóm có 20 tài khoản bắt đầu triển khai và đều đã qua đủ thời hạn quan sát. Tiêu chí kích hoạt là có ít nhất hai nhóm phối hợp xử lý và hoàn tất 10 yêu cầu thật theo quy trình đã định nghĩa. Có 12 tài khoản đạt tiêu chí, nên tỷ lệ kích hoạt là `12 / 20 = 60%`.

Nếu tám tài khoản còn lại chưa kích hoạt nhưng 12 tài khoản đầu có thêm nhiều thành viên, tổng người dùng hoạt động vẫn có thể tăng. Chỉ số tổng đó không xóa đi vấn đề triển khai của tám tài khoản còn lại.

Hãy chia nguyên nhân: dữ liệu chưa sẵn sàng, chưa có người chịu trách nhiệm, người dùng không thấy lợi ích, cấu hình quá khó, hoặc tích hợp thất bại. Mỗi nguyên nhân cần một hành động khác nhau; gửi cùng một email nhắc đăng nhập cho tất cả không giải quyết được gốc vấn đề.

### 10.4. Phân biệt duy trì doanh thu với duy trì tài khoản

Với sản phẩm có doanh thu định kỳ, có thể theo dõi một nhóm khách hàng đầu kỳ:

```text
GRR = (Doanh thu định kỳ đầu kỳ − doanh thu mất do rời bỏ − doanh thu giảm)
      / Doanh thu định kỳ đầu kỳ

NRR = (Doanh thu định kỳ đầu kỳ − doanh thu mất do rời bỏ − doanh thu giảm
       + doanh thu mở rộng)
      / Doanh thu định kỳ đầu kỳ
```

Ví dụ đầu kỳ là 100 triệu đồng/tháng, mất 10 triệu do rời bỏ, giảm 5 triệu và mở rộng thêm 20 triệu từ chính nhóm đầu kỳ: GRR là 85%, NRR là 105%. Doanh thu từ khách hàng mới không nằm trong các phép tính này.

NRR trên 100% có thể cùng tồn tại với việc mất nhiều tài khoản nhỏ. Vì vậy cần đọc cả duy trì tài khoản, kết quả sử dụng và sự tập trung doanh thu. Các chỉ số doanh thu cũng không thay thế bằng chứng người dùng đang được phục vụ tốt.

Nếu mô hình không có doanh thu định kỳ, dùng chỉ số phù hợp như mua lại, duy trì hợp đồng dịch vụ hoặc mở rộng phạm vi, không ép áp dụng NRR.

### 10.5. Thu thập dữ liệu có mục đích

Thiết kế sự kiện đo cần gắn với tổ chức, vai trò và tác vụ đủ để trả lời câu hỏi sản phẩm. Không thu thập nội dung công việc hoặc thông tin cá nhân chỉ vì có thể thu thập. Hạn chế quyền xem dữ liệu, ưu tiên số liệu tổng hợp và tôn trọng các giới hạn đã thống nhất với khách hàng.

Nếu muốn dùng điểm sức khỏe tài khoản tổng hợp nhiều tín hiệu, phải giữ được các tín hiệu gốc và kiểm tra điểm đó có liên quan đến kết quả thực hay không. Một điểm “xanh” không nên che việc khách hàng mất người phụ trách hoặc chưa đạt mục tiêu nghiệp vụ.

## 11. Kinh tế triển khai và tổng chi phí sở hữu

### 11.1. Giá trị không bằng giá mua thấp

Tổng chi phí sở hữu có thể gồm phí sản phẩm, công thiết lập, tích hợp, làm sạch dữ liệu, đào tạo, vận hành, hỗ trợ và chi phí thay đổi hoặc ngừng sử dụng. PM cần giúp tổ chức thấy phần chi phí liên quan đến phạm vi quyết định, tránh chỉ so giá trên mỗi tài khoản người dùng.

Ví dụ giả định cho năm đầu:

| Khoản | Cách tính | Chi phí |
|---|---|---:|
| Phí sản phẩm | 12 tháng × 8 triệu đồng | 96 triệu đồng |
| Công triển khai nội bộ | 80 giờ × 300.000 đồng/giờ | 24 triệu đồng |
| Tích hợp ban đầu | Ước tính phạm vi đã chọn | 20 triệu đồng |
| Tổng chi phí năm đầu trong mô hình | 96 + 24 + 20 | 140 triệu đồng |

Giả sử giải pháp giúp tránh 100 giờ công mỗi tháng, được định giá 200.000 đồng/giờ, giá trị thời gian là 20 triệu đồng/tháng. Nếu chỉ đạt mức này trong 9 tháng của năm đầu, tổng giá trị thời gian là 180 triệu đồng. Chênh lệch trong mô hình là 40 triệu đồng; tỷ suất chênh lệch trên chi phí là khoảng `40 / 140 = 28,6%`.

Đây chưa phải dự báo chắc chắn. Cần kiểm tra cách quy đổi giờ công, phần thời gian thực sự được giải phóng, tốc độ áp dụng và các chi phí chưa đưa vào. Thời gian tiết kiệm không tự biến thành tiền mặt tiết kiệm nếu nhân sự và chi tiêu không thay đổi. Không gọi toàn bộ 180 triệu đồng là khoản tiền chắc chắn thu về.

### 11.2. Tính khả thi cho cả hai phía

Một khách hàng có thể tạo doanh thu cao nhưng yêu cầu quá nhiều công triển khai và bảo trì riêng. Với nhà cung cấp, cần theo dõi chi phí phục vụ, khả năng tái sử dụng và mức phụ thuộc vào chuyên gia. Với khách hàng, cần biết ai sẽ duy trì cấu hình và dữ liệu sau khi đội dự án rút đi.

Sản phẩm bền vững phải vừa tạo kết quả có ý nghĩa cho khách hàng, vừa có mô hình cung cấp có thể lặp lại. “Đội dự án đã làm được một lần” chưa đồng nghĩa “sản phẩm có thể phục vụ phân khúc này ở quy mô lớn”.

## 12. Cách PM phối hợp mà không trở thành điểm nghẽn

### 12.1. Phân biệt trách nhiệm giữa các nhóm

- **Bán hàng:** dẫn dắt cơ hội thương mại và làm rõ quy trình mua trong phạm vi được phân công.
- **PM:** xác định vấn đề thị trường, chiến lược, ưu tiên sản phẩm, kết quả cần kiểm chứng và giới hạn giải pháp.
- **Thiết kế và kỹ thuật:** cùng khám phá, thiết kế, xây dựng và xác minh tính dùng được, tính khả thi, chất lượng.
- **Triển khai:** tổ chức đưa giải pháp vào môi trường khách hàng, quản lý phụ thuộc và mức sẵn sàng.
- **Chăm sóc thành công khách hàng:** theo dõi áp dụng, kết quả và rủi ro trong quá trình sử dụng theo mô hình tổ chức.
- **Hỗ trợ và vận hành:** tiếp nhận, xử lý và rút kinh nghiệm từ sự cố, yêu cầu trợ giúp.
- **Bộ phận chuyên trách:** đánh giá các vấn đề an toàn thông tin, dữ liệu, hợp đồng hoặc tài chính theo thẩm quyền.

Tên đội và ranh giới có thể khác nhau. Điều quan trọng là không để lời hứa thương mại, quyết định sản phẩm và kế hoạch triển khai tách rời nhau.

### 12.2. Quản lý cam kết trước khi cam kết trở thành nợ

Nhóm cần một cách ghi nhận yêu cầu có nguồn gốc, vấn đề, tài khoản liên quan, tác động, phụ thuộc và người quyết định. Trạng thái “đang khám phá”, “đã ưu tiên”, “đã cam kết” và “đã phát hành” phải có nghĩa khác nhau.

Không biến một ý tưởng trong lộ trình thành hạn giao chắc chắn nếu chưa được phê duyệt. Khi có yêu cầu từ một thương vụ lớn, PM nên cùng các bên làm rõ phương án và đánh đổi trước khi đội bán hàng hoặc triển khai hứa thay cho sản phẩm.

Sau phát hành, cần phân biệt ba mức:

1. Tính năng đã có trên hệ thống.
2. Tài khoản đã bật và triển khai đúng.
3. Người dùng đã đưa vào công việc và đạt kết quả.

Thông báo ra mắt giải quyết mức đầu, không tự giải quyết hai mức sau. Tài liệu quản trị, hướng dẫn theo vai trò, truyền thông trong tổ chức và hỗ trợ đợt đầu đều có thể là phần của kế hoạch ra mắt.

## 13. Sản phẩm mẫu: bộ quyết định thử nghiệm và mở rộng B2B

### 13.1. Bối cảnh và đầu vào

Một nhà cung cấp phần mềm bảo trì đang kiểm chứng phân khúc chuỗi cơ sở có đội kỹ thuật dùng chung. Ca giả định này nối tiếp ví dụ ở mục 6: ba cơ sở thử yêu cầu bảo trì thông thường; tình huống khẩn cấp tiếp tục theo quy trình hiện hành. Vấn đề là thiếu thông tin và trách nhiệm phân công, không phải thiếu báo cáo tùy biến. Dùng hai tuần làm mốc nền, một tuần thiết lập và làm quen, rồi bốn tuần quan sát. Mốc nền có 200 yêu cầu, 60 yêu cầu phải hỏi lại vì thiếu thông tin.

Trong ca này, thẩm quyền đã được xác minh trực tiếp: giám đốc vận hành chấp nhận kết quả nghiệp vụ; trưởng tài chính duyệt mua và phần chi phí mở rộng; quản trị khách hàng chuẩn bị danh sách cơ sở và thành viên; đầu mối công nghệ chấp nhận điều kiện dữ liệu, phân quyền; kỹ thuật viên và nhân viên cơ sở xác nhận khả năng làm tác vụ. Trưởng cơ sở tích cực là người ủng hộ, không được duyệt mua thay tài chính. PM phía nhà cung cấp chốt phạm vi sản phẩm; đầu mối triển khai quản lý các điều kiện để bắt đầu. Đây là phân công của ca học tập, không phải quyền hạn mặc định của các chức danh.

### 13.2. Đầu ra hoàn chỉnh: phiếu quyết định và tiêu chí nghiệm thu

**Phiếu thử nghiệm BT-01** được các đầu mối có thẩm quyền chấp nhận trước khi đưa dữ liệu thật vào:

| Thành phần | Quy tắc vận hành của BT-01 |
|---|---|
| Giả thuyết | Biểu mẫu theo loại sự cố và chỉ định người chịu trách nhiệm giảm hỏi lại mà không tăng gánh nặng nhập liệu |
| Trong phạm vi | Ba cơ sở, một đội kỹ thuật; tạo, phân công, xử lý và hoàn tất yêu cầu bảo trì thông thường |
| Ngoài phạm vi | Yêu cầu khẩn cấp, báo cáo riêng, mở thêm cơ sở hoặc nhập thêm loại dữ liệu khi chưa xét duyệt |
| Điều kiện bắt đầu | Chủ quy trình xác nhận loại yêu cầu; quản trị đối chiếu danh sách cơ sở; công nghệ chấp nhận dữ liệu và kết quả kiểm tra quyền; đầu mối hỗ trợ và quy trình dự phòng sẵn sàng |
| Định nghĩa chỉ số | Tử số là số yêu cầu bị trả lại ít nhất một lần vì thiếu thông tin cần để xử lý, kể cả trường đã điền nhưng chưa đủ rõ; mẫu số là toàn bộ yêu cầu đã tiếp nhận trong phạm vi của cửa sổ đo, tính cả hồ sơ chưa hoàn tất; một hồ sơ chỉ đếm một lần ở tử số |
| Cách thu bằng chứng | Đối chiếu mã yêu cầu giữa hệ thống và sổ ghi nhận đầu vào được chủ quy trình duy trì; đánh dấu lý do hỏi lại; đo thời gian nhập theo cùng cách ở các đợt; không thu nội dung nhạy cảm vào báo cáo đo |
| Điều kiện đánh giá | Chốt đợt bốn tuần, áp dụng cùng quy tắc thời gian theo dõi sau tiếp nhận như mốc nền; nếu còn hồ sơ chưa đủ thời gian đánh giá thì chờ đủ, không mặc định chúng không thiếu thông tin; kiểm tra theo cơ sở và loại yêu cầu; xác minh dữ liệu, tác vụ thật và công hỗ trợ thủ công |
| Ngưỡng minh họa | Tỷ lệ hỏi lại không quá 15%; trung vị nhập không quá ba phút; không ghi nhận mất yêu cầu hoặc truy cập sai phạm vi; điều kiện dữ liệu và nguồn lực mở rộng phải được chấp nhận |
| Trách nhiệm quyết định | Giám đốc vận hành chấp nhận kết quả; công nghệ xác nhận điều kiện kỹ thuật và dữ liệu; tài chính phê duyệt mua/chi phí; người triển khai xác nhận năng lực phục vụ đợt tiếp theo |
| Bàn giao sau thử nghiệm | Lưu số liệu, giới hạn bằng chứng, cấu hình, người vận hành, đầu mối hỗ trợ và quyết định có tên người chấp nhận; không chuyển việc sang đội hỗ trợ chỉ bằng thông báo đã phát hành |

Ba tiêu chí **Given–When–Then** chuyển phiếu thành tình huống nghiệm thu được:

| Mã | Given — Điều kiện | When — Hành động | Then — Kết quả cần kiểm tra |
|---|---|---|---|
| AC-01 | Người gửi thuộc cơ sở A, có quyền tạo và dữ liệu cơ sở đã đối chiếu | Gửi yêu cầu thiếu trường vị trí bắt buộc | Hệ thống chỉ rõ trường cần bổ sung, không báo đã tiếp nhận thành công; khi hợp lệ, tạo mã yêu cầu và cho biết đầu mối tiếp nhận |
| AC-02 | Yêu cầu hợp lệ đã có mã, nằm trong phạm vi ba cơ sở | Điều phối viên phân công cho kỹ thuật viên đủ quyền | Ghi người chịu trách nhiệm và trạng thái; người gửi tra được trạng thái được phép xem; kỹ thuật viên truy cập được thông tin cần cho công việc |
| AC-03 | Thành viên chỉ được xem dữ liệu cơ sở A | Tìm hoặc mở yêu cầu thuộc cơ sở B bằng giao diện hay đường dẫn trực tiếp | Không lộ dữ liệu cơ sở B; kết quả kiểm tra được công nghệ xác nhận trước khi vận hành, không chỉ kiểm tra việc ẩn nút trên giao diện |

**Bảng quyết định cuối đợt** được áp dụng theo thứ tự từ trên xuống; hàng đầu tiên khớp là hành động cần thực hiện:

| Ưu tiên | Điều kiện quan sát | Quyết định và người tiếp nhận |
|---|---|---|
| 1 | Ghi nhận mất yêu cầu hoặc truy cập sai phạm vi | Tạm dừng phần bị ảnh hưởng, kích hoạt quy trình dự phòng đã thống nhất và chuyển đầu mối sự cố; chỉ tiếp tục sau xử lý và tái xác nhận, dù chỉ số chính tốt |
| 2 | Dữ liệu đo chưa đủ tin cậy, loại công việc thay đổi lớn hoặc còn công hỗ trợ chưa ghi nhận | Chưa kết luận đạt; chủ quy trình và triển khai xác định phần dữ liệu cần bổ sung và phạm vi kiểm tra lại |
| 3 | Dữ liệu đủ nhưng tỷ lệ hỏi lại hoặc thời gian nhập vượt ngưỡng | Chưa mở rộng; PM cùng người dùng xác định nguyên nhân và thống nhất thử nghiệm điều chỉnh hoặc dừng |
| 4 | Chỉ số và rào chắn đạt nhưng chưa có phê duyệt chi phí, dữ liệu hoặc nguồn lực đợt tiếp | Ghi nhận đạt thử nghiệm trong phạm vi cũ, chưa mở rộng; giao đúng người xử lý điều kiện còn thiếu |
| 5 | Các điều kiện trên đều đã đạt và có phê duyệt cần thiết | Cho phép triển khai đợt tiếp theo trong phạm vi đã duyệt, giữ cách đo và kiểm tra sẵn sàng cho từng cơ sở mới |

### 13.3. Kết quả đầu-cuối và nhánh ngoại lệ

Cuối đợt, sau khi mọi hồ sơ đủ thời gian đánh giá đã thống nhất, số liệu giả định của bốn tuần là 18/180 yêu cầu phải hỏi lại, tức 10%, giảm 20 điểm phần trăm so với mốc nền 30%. Trung vị nhập là 2,6 phút; đối chiếu không ghi nhận yêu cầu thất lạc hoặc truy cập sai; ba cơ sở đều có tác vụ thật. Chủ quy trình xác nhận không có thay đổi lớn về cách phân loại và đã lưu phân bố loại yêu cầu; đầu mối triển khai ghi đủ công hỗ trợ. Kết quả đạt ngưỡng thử nghiệm nhưng chưa phải bằng chứng nhân quả hoặc bảo đảm không có rủi ro.

Ban đầu tài chính chưa duyệt chi phí đợt tiếp, nên áp dụng hàng 4: **đạt thử nghiệm, chưa mở rộng**. Sau khi tài chính duyệt phạm vi thêm hai cơ sở, công nghệ chấp nhận danh sách và quyền, triển khai xác nhận người phụ trách cùng năng lực hỗ trợ, chủ quy trình cho phép đợt hai theo hàng 5. Đầu ra cuối cùng là quyết định mở thêm đúng hai cơ sở với phiếu bàn giao đầy đủ, không phải mở toàn bộ chuỗi vì một tỷ lệ đẹp.

**Ngoại lệ:** Nếu phát hiện người cơ sở A xem được yêu cầu cơ sở B thì hàng 1 có ưu tiên cao nhất. Giữ bằng chứng theo quy trình sự cố, hạn chế phần bị ảnh hưởng và bảo đảm công việc tiếp tục theo phương án dự phòng; thông báo qua các đầu mối được ủy quyền. Không dùng việc giảm hỏi lại để bù trừ lỗi quyền truy cập, và không dùng dữ liệu thử nghiệm vượt phạm vi đã chấp nhận.

### 13.4. Vì sao thiết kế như vậy?

1. **Tách chấp nhận giá trị khỏi quyền chi tiền:** người dùng hài lòng và chủ quy trình đồng ý không thay thế phê duyệt tài chính; tách vai trò giúp tránh cam kết mở rộng không có nguồn lực.
2. **Đặt điều kiện bắt đầu trước chỉ số kết quả:** sai danh sách cơ sở hoặc sai quyền có thể làm thử nghiệm vừa không an toàn vừa không đo được; kiểm tra chúng sớm tránh học từ dữ liệu không hợp lệ.
3. **Đếm theo yêu cầu và giữ hồ sơ chưa hoàn tất:** đếm từng lượt hỏi lại sẽ đo một đại lượng khác; chỉ giữ hồ sơ hoàn tất có thể loại mất các ca khó và làm đẹp tỷ lệ.
4. **Dùng bảng quyết định có thứ tự:** ngoại lệ dữ liệu và quyền được xử lý trước ngưỡng kinh doanh; việc đạt chỉ số không tự động kích hoạt mở rộng.
5. **Mở theo đợt nhỏ và bàn giao có người nhận:** kết quả ở ba cơ sở chưa chứng minh năng lực phục vụ mọi cơ sở; đợt hai tạo cơ hội kiểm tra tính lặp lại và chi phí triển khai.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Xem người ký hợp đồng là đại diện duy nhất | Sản phẩm đáp ứng kỳ vọng lãnh đạo nhưng khó dùng | Nghiên cứu trực tiếp người dùng và người triển khai trong cùng tài khoản |
| Coi người nói nhiều nhất là người quyết định | Kế hoạch dựa vào ảnh hưởng chưa được kiểm chứng | Xác nhận quyền mua, quyền chặn và đường đi của phê duyệt |
| Chỉ nghe khách hàng lớn nhất | Lộ trình thành dự án riêng, làm yếu định vị | Đối chiếu với phân khúc mục tiêu, nhu cầu lặp lại và chi phí dài hạn |
| Đếm tài khoản được tạo là đã triển khai | Báo cáo tốt trong khi công việc vẫn chạy ngoài hệ thống | Định nghĩa sự kiện giá trị và xác minh tác vụ thật |
| Đạt kiểm chứng kỹ thuật rồi tuyên bố thành công | Tích hợp chạy nhưng tổ chức không áp dụng | Kiểm chứng riêng hành vi, vận hành và kết quả nghiệp vụ |
| Giao hết việc áp dụng cho đội chăm sóc khách hàng | Vấn đề sản phẩm lặp lại qua từng tài khoản | Đưa nguyên nhân triển khai và hỗ trợ vào khám phá, ưu tiên sản phẩm |
| Dùng đào tạo để chữa mọi khó khăn | Tăng công hỗ trợ mà lỗi vẫn tồn tại | Quan sát tác vụ, sửa các điểm thiết kế hoặc quy trình có vấn đề |
| Chỉ dựa vào một người ủng hộ | Dự án mất đà khi người đó rời vị trí | Xây quan hệ làm việc phù hợp với nhiều vai trò và lưu bối cảnh quyết định |
| Trộn số liệu mọi tài khoản thành một tổng | Tài khoản lớn che sự thất bại của các nhóm khác | Đọc theo nhóm bắt đầu, phân khúc, cấp tài khoản và loại vai trò |
| Tăng sử dụng bằng bắt buộc nhưng không đo kết quả | Có nhiều hoạt động mà không thêm giá trị | Đọc cả chất lượng, công việc ngoài hệ thống và kết quả nghiệp vụ |

## Bài thực hành

Các bài dưới đây là những ca độc lập; không cộng số liệu giữa các bài. Với dữ kiện chưa có, ghi rõ cần xác minh thay vì tự đặt thành sự thật.

### Bài 1 — Phân biệt vai trò và bằng chứng quyền hạn

Một doanh nghiệp thử phần mềm mua sắm nội bộ. Chị Lan trưởng phòng mua sắm đã được xác nhận có quyền chấp nhận nghiệp vụ và cho phép thử quy trình, nhưng nói mình không duyệt ngân sách; anh Huy phụ trách công nghệ kiểm tra đăng nhập và dữ liệu; anh Bình giới thiệu giải pháp trong các buổi họp và muốn dùng sớm; năm nhân viên sẽ tạo đề nghị mua. Chưa xác định ai quản trị thành viên hoặc ký mua sản phẩm.

**Đầu ra:** Lập bảng bốn người/nhóm đã biết với vai trò và giới hạn quyền đã xác nhận; liệt kê hai vai trò còn thiếu và một câu hỏi kiểm chứng cho mỗi vai trò đó. Nêu vì sao không được giao quyền quyết định mua cho Bình chỉ vì anh nhiệt tình.

### Bài 2 — Chọn đúng mẫu số kích hoạt

Một nhóm có 18 tài khoản bắt đầu triển khai, nhưng tại thời điểm báo cáo chỉ 15 tài khoản đã đủ 30 ngày quan sát theo quy tắc định trước. Trong 15 tài khoản đó, 9 tài khoản đạt tiêu chí: ít nhất hai phòng ban hoàn tất tổng cộng 20 đề nghị mua thật. Sáu tài khoản chưa đạt gồm bốn tài khoản bị chặn bởi dữ liệu phòng ban và hai tài khoản chưa đưa vào công việc. Ba tài khoản chưa đủ 30 ngày chưa được phân loại kết quả. Tổng người dùng hoạt động của cả nhóm vẫn tăng từ 200 lên 280.

**Đầu ra:** Tính tỷ lệ kích hoạt đúng, viết một câu báo cáo kèm mẫu số/thời hạn, phân biệt với mức tăng người dùng, rồi đề xuất một hành động cho mỗi nhóm nguyên nhân chưa đạt. Không dùng số tài khoản chưa đủ thời gian để làm tốt hay xấu tỷ lệ.

### Bài 3 — Xử lý ngoại lệ trước khi mở rộng

Một thử nghiệm đạt mục tiêu giảm thời gian duyệt từ ba ngày xuống hai ngày. Trước đợt mở rộng, người ủng hộ chuyển bộ phận; danh sách người phụ trách chưa được cập nhật. Kiểm tra còn phát hiện một quản lý phòng A mở được hồ sơ phòng B ngoài quyền đã duyệt. Đội bán hàng đề nghị mở rộng ngay vì khách hàng đánh giá tích cực; chưa có phê duyệt mở rộng hoặc cam kết ngày giao.

**Đầu ra:** Viết quyết định có/không mở rộng và lý do; lập danh sách bốn hành động theo thứ tự, mỗi hành động có vai trò chịu trách nhiệm; nêu điều kiện để xem xét mở rộng lại. Phân biệt xử lý sự cố quyền truy cập với việc khôi phục người chịu trách nhiệm nghiệp vụ.

### Bài 4 — Thiết kế quyết định thử nghiệm tổng hợp

Một sản phẩm B2B giúp các đơn vị dịch vụ tiếp nhận và phân công yêu cầu của khách hàng. Giám đốc vận hành của một doanh nghiệp có 12 chi nhánh muốn mua để giảm yêu cầu bị bỏ quên. Một trưởng chi nhánh nhiệt tình đề nghị thử trước. Bộ phận công nghệ nói cần làm rõ dữ liệu được đưa vào hệ thống; tài chính chưa chỉ định người duyệt ngân sách. Nhân viên hiện nhập lại yêu cầu vào cả bảng tính và nhóm nhắn tin.

Đội bán hàng đề nghị ưu tiên báo cáo theo mẫu riêng của doanh nghiệp này. Đội triển khai cho biết nhiều tài khoản khác đang mất thời gian làm sạch danh sách chi nhánh và người phụ trách trước khi sử dụng. Chưa có số liệu đáng tin về tỷ lệ yêu cầu bị bỏ quên. Không có cam kết về tính năng hoặc ngày giao nào đã được phê duyệt.

Hãy thực hiện:

1. Lập bản đồ vai trò đã biết và những vai trò còn phải xác minh. Không tự xem người nhiệt tình là người có quyền mua.
2. Viết ba câu hỏi khám phá cho người dùng, chủ quy trình và người triển khai để tách vấn đề gốc khỏi yêu cầu báo cáo.
3. Đề xuất phạm vi thử nghiệm, mốc nền cần thu thập, một chỉ số chính và hai rào chắn.
4. Nêu bằng chứng cần có để so sánh báo cáo riêng với công cụ chuẩn hóa dữ liệu triển khai. Chưa đủ dữ liệu thì không ép đưa ra một thứ tự chắc chắn.
5. Xác định ai cần chấp nhận kết quả thử nghiệm và những điều kiện phải đạt trước khi mở rộng cả 12 chi nhánh.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 và cách lập luận</summary>

**Bài 1 — Bản đồ vai trò**

| Người/nhóm | Vai trò có bằng chứng | Giới hạn cần giữ rõ |
|---|---|---|
| Lan | Chủ quy trình cho phép thử | Không có quyền duyệt ngân sách theo thông tin đã cho |
| Huy | Người đánh giá công nghệ và dữ liệu | Không suy ra quyền chấp nhận nghiệp vụ hoặc ký mua |
| Bình | Ứng viên người ủng hộ nội bộ | Việc giới thiệu và muốn dùng không chứng minh quyền mua |
| Năm nhân viên | Người dùng tạo đề nghị | Cần quan sát tác vụ thật, không để người khác trả lời thay toàn bộ |

Hai khoảng trống cần xử lý là người có thẩm quyền phê duyệt mua và người quản trị. Hỏi: “Ai duyệt khoản chi, ai ký mua, và các bước phê duyệt nào phải hoàn tất?”; “Ai cấp, thay đổi và thu hồi quyền thành viên khi vận hành?”. Một vai trò mua có thể cần nhiều người theo trình tự; không ép họ thành một người chỉ để hoàn thiện bảng. Bình có thể giúp kết nối các đầu mối nhưng chưa có bằng chứng để quyết định thay họ.

**Bài 2 — Kích hoạt theo nhóm đủ thời gian**

Tỷ lệ kích hoạt là `9 / 15 = 60%`. Câu báo cáo: “Trong 15 tài khoản thuộc nhóm bắt đầu triển khai đã đủ 30 ngày quan sát, 9 tài khoản đạt tiêu chí kích hoạt, tương đương 60%; ba tài khoản còn lại của nhóm chưa đủ thời gian nên chưa đưa vào phép tính.” Phải giữ ba tài khoản đó trong danh sách theo dõi cho kỳ sau, không loại vĩnh viễn để làm đẹp số liệu.

Người dùng hoạt động tăng `(280 − 200) / 200 = 40%` là chỉ số cấp người dùng, khác đơn vị và tập quan sát nên không thay thế tỷ lệ kích hoạt tài khoản. Với bốn tài khoản bị dữ liệu phòng ban chặn, quản trị và triển khai đối chiếu nguồn chuẩn, sửa lỗi nhập rồi kiểm tra sẵn sàng. Với hai tài khoản chưa đưa vào công việc, chủ quy trình và PM quan sát một tác vụ thực để phân biệt thiếu phân công, quy trình không phù hợp hay khó dùng; chỉ chọn đào tạo khi đúng nguyên nhân. Hai nhóm cần hành động khác nhau vì đang bị chặn ở hai chặng khác nhau.

**Bài 3 — Chưa mở rộng**

Không mở rộng khi lỗi quyền còn tồn tại và trách nhiệm nghiệp vụ chưa rõ. Chỉ số thời gian tốt không bù được việc dữ liệu lộ ngoài quyền. Bốn hành động theo thứ tự:

1. Đầu mối an toàn thông tin/công nghệ phối hợp vận hành hạn chế phần truy cập bị ảnh hưởng, tiếp nhận sự cố và bảo toàn bằng chứng theo quy trình; sử dụng phương án dự phòng để công việc không bị bỏ quên.
2. Nhóm kỹ thuật sửa nguyên nhân, cùng công nghệ khách hàng kiểm tra lại quyền ở các đường truy cập liên quan; người có trách nhiệm xác nhận điều kiện tiếp tục, không chỉ kiểm tra giao diện đã ẩn hồ sơ.
3. Người bảo trợ hoặc lãnh đạo nghiệp vụ chỉ định chủ quy trình mới và người quản trị cập nhật danh sách, quyền, đầu mối hỗ trợ; PM xác nhận lại bản đồ vai trò và mục tiêu với họ.
4. Chủ quy trình, công nghệ và triển khai rà soát lại kết quả, kế hoạch nguồn lực; người có quyền mua duyệt phạm vi/chi phí trước khi quyết định mở theo đợt.

Điều kiện xem xét lại là sự cố được xử lý và xác nhận, người chịu trách nhiệm mới nhận bàn giao, dữ liệu/quyền đã đối chiếu, kết quả còn đáng tin và đủ các phê duyệt cần thiết. Không đợi tìm người ủng hộ mới rồi mới hạn chế truy cập sai; hai việc giải quyết hai loại rủi ro khác nhau.

**Bài 4 — Thiết kế tổng hợp**

- Giám đốc vận hành có thể là người bảo trợ hoặc chủ quy trình, nhưng quyền ngân sách vẫn phải xác nhận. Trưởng chi nhánh là ứng viên người ủng hộ; công nghệ là bên đánh giá điều kiện dữ liệu. Cần tìm người quản trị, người triển khai, người dùng đại diện và đầu mối phê duyệt mua.
- Ba câu hỏi cụ thể: với người dùng, “Lần gần nhất một yêu cầu bị bỏ quên, anh/chị đã nhập ở đâu và phải nhập lại vì sao?”; với chủ quy trình, “Khi yêu cầu đi qua các nhóm, ai nhận trách nhiệm và khi nào anh/chị coi là bị bỏ quên?”; với triển khai, “Danh sách chi nhánh/người phụ trách được lấy từ đâu và lỗi nào đã chặn lần thiết lập gần nhất?”. Các câu này tìm cơ chế gây lỗi; hỏi “có muốn một báo cáo đẹp hơn không?” không đủ.
- Đề xuất để thảo luận là thử hai chi nhánh đại diện trong một loại yêu cầu thông thường, chưa phải phạm vi được duyệt. Chủ quy trình phải xác nhận định nghĩa “bị bỏ quên”, thời hạn quan sát và thu mốc nền bằng cách đối chiếu cả bảng tính lẫn nhóm nhắn tin. Chỉ số chính là tỷ lệ yêu cầu vượt ngưỡng thời gian đã thống nhất mà chưa có người chịu trách nhiệm. Hai rào chắn là thời gian nhập và số yêu cầu thất lạc qua đối chiếu đầu vào. Cần thống nhất ngưỡng và quyền sử dụng dữ liệu trước khi bắt đầu, vì đề chưa có số liệu để đặt mục tiêu đáng tin.
- Yêu cầu báo cáo cần được truy ngược đến quyết định mà báo cáo hỗ trợ. Công cụ chuẩn hóa dữ liệu cần có bằng chứng về số tài khoản bị chặn, công làm thủ công và ảnh hưởng đến thời gian đạt giá trị. So sánh cả công sức, độ tin cậy, khả năng tái sử dụng và đánh đổi chiến lược.
- Mở rộng cần chủ quy trình chấp nhận kết quả, điều kiện kỹ thuật và dữ liệu được giải quyết, nguồn lực triển khai rõ, người dùng hoàn thành việc thật, có cơ chế hỗ trợ và quyết định mua phù hợp. Một nhận xét tích cực trong buổi trình diễn không thay thế các điều kiện này.

</details>

## Câu hỏi tự kiểm tra

1. Một người đồng thời dùng sản phẩm và duyệt ngân sách có làm việc lập bản đồ vai trò trở nên thừa không? Vì sao?
2. Hợp đồng mua, tài khoản thương mại và `tenant` khác nhau như thế nào khi chọn đơn vị đo?
3. Vì sao kết nối kỹ thuật thành công chưa đủ để kết luận thử nghiệm B2B đạt giá trị?
4. Sự khác biệt giữa giảm 20 điểm phần trăm và giảm tương đối 20% là gì?
5. Nếu NRR đạt 105%, có thể kết luận mọi phân khúc khách hàng đều được giữ lại tốt không?
6. Vì sao một năng lực quản trị ít được dùng trực tiếp vẫn có thể ưu tiên hơn tính năng được yêu cầu nhiều?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. **Không thừa.** Một người có thể giữ nhiều vai trò nhưng quyền quyết định, nhiệm vụ và tiêu chí chấp nhận của từng vai trò vẫn cần tách ra. Khi người đó đổi vị trí, nhóm biết trách nhiệm nào cần bàn giao thay vì chỉ mất một tên liên hệ.
2. **Đó là ba đơn vị không mặc định tương ứng một-một.** Một hợp đồng có thể bao nhiều đơn vị thương mại hoặc không gian phần mềm; một `tenant` là ranh giới dữ liệu/cấu hình theo thiết kế. Chọn và ghi rõ đơn vị giúp tránh đếm trùng, trộn doanh thu hợp đồng với mức dùng của từng không gian hoặc để một tập đoàn che rủi ro danh mục.
3. **Nó chỉ giảm một bất định kỹ thuật.** Người dùng có thể vẫn nhập lại ở công cụ cũ, thiếu chủ quy trình hoặc chưa đạt kết quả nghiệp vụ. Cần thêm bằng chứng tác vụ thật, hành vi lặp lại, điều kiện vận hành và kết quả đã thống nhất.
4. **Điểm phần trăm là chênh lệch hai tỷ lệ; giảm tương đối lấy mức giảm chia cho tỷ lệ ban đầu.** Từ 30% xuống 10% là giảm 20 điểm phần trăm và khoảng 66,7% tương đối. Giảm tương đối 20% từ 30% thì còn 24%, không phải 10%.
5. **Không.** Mở rộng doanh thu ở một số khách hàng có thể che việc nhiều tài khoản khác rời bỏ; khách hàng mới không nằm trong NRR của nhóm đầu kỳ. Cần đọc thêm duy trì tài khoản, phân khúc và mức tập trung doanh thu để biết chất lượng duy trì.
6. **Tần suất thao tác không bằng mức độ cần thiết.** Cấp/thu hồi quyền hoặc nhập dữ liệu có thể quyết định toàn bộ khả năng triển khai đúng phân khúc. Ưu tiên dựa trên rủi ro, điều kiện tạo giá trị và chi phí phục vụ, không chỉ số người bấm tính năng.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ đơn vị phân tích là hợp đồng, tài khoản, nhóm hay người dùng; kiểm tra cách ánh xạ với `tenant` nếu có.
- [ ] Bản đồ vai trò có bằng chứng quyền mua, quyền chặn, quyền chấp nhận nghiệp vụ và các vị trí còn chưa xác minh.
- [ ] Có nghiên cứu người dùng lẫn người triển khai; không chỉ dùng ý kiến người ký hoặc một người ủng hộ.
- [ ] Phạm vi thử nghiệm nêu trong/ngoài phạm vi, thời hạn quan sát và người có quyền quyết định thay đổi.
- [ ] Điều kiện bắt đầu kiểm tra dữ liệu, phân quyền, tích hợp, nguồn lực khách hàng và đầu mối hỗ trợ.
- [ ] Chỉ số chính có tử số, mẫu số, mốc nền, quy tắc đếm và cách phát hiện công việc ngoài hệ thống.
- [ ] Rào chắn có ngưỡng được chấp nhận; sự cố dữ liệu/quyền dẫn đến hành động cụ thể, không bị bù bởi chỉ số kinh doanh.
- [ ] Có quy tắc mở rộng, điều chỉnh hoặc dừng; phê duyệt kết quả không bị nhầm với phê duyệt chi phí.
- [ ] Kế hoạch bàn giao có người vận hành, cách xử lý gián đoạn, nguồn dữ liệu chính và công hỗ trợ thủ công đã ghi nhận.
- [ ] Báo cáo phân tách nhóm đủ thời gian quan sát, nêu giới hạn bằng chứng và không biến tương quan thành kết luận nhân quả.

## Kết luận

Quản trị B2B là quản trị mối liên kết giữa quyết định mua, khả năng triển khai và giá trị trong công việc thực tế. PM cần biết ai muốn kết quả gì, ai có quyền quyết định, ai phải làm phần việc nào và bằng chứng nào cho thấy sản phẩm đã có tác dụng.

Một quyết định sản phẩm tốt không chỉ giúp thắng hợp đồng tiếp theo. Nó còn giúp khách hàng phù hợp triển khai được, người dùng đạt kết quả, tổ chức nhìn thấy giá trị và nhà cung cấp phục vụ được nhiều tài khoản mà không phải xây lại sản phẩm cho từng nơi.

## Tài liệu tham khảo

1. [OpenStax — Principles of Marketing, 4.2: Buyers and Buying Situations in a B2B Market](https://openstax.org/books/principles-marketing/pages/4-2-buyers-and-buying-situations-in-a-b2b-market)
   Tra cứu các vai trò trong nhóm mua B2B và lý do cần xác định vai trò của từng người thay vì xem doanh nghiệp là một người mua duy nhất.
2. [OpenStax — Principles of Marketing, 4.4: Stages in the B2B Buying Process](https://openstax.org/books/principles-marketing/pages/4-4-stages-in-the-b2b-buying-process)
   Đối chiếu các bước mua của tổ chức; dùng để tách tiến triển phê duyệt mua khỏi bằng chứng triển khai và giá trị sử dụng trong bài.
3. [Microsoft Learn — Create a training plan for your Dynamics 365 implementation projects](https://learn.microsoft.com/en-us/dynamics365/guidance/implementation-guide/training-strategy-training-plan-scope-and-audience)
   Tra cứu cách xác định phạm vi, nhóm đối tượng và nhu cầu đào tạo theo thay đổi quy trình trong triển khai phần mềm doanh nghiệp.
4. [Microsoft Learn — Get organizations ready after user acceptance testing](https://learn.microsoft.com/en-us/dynamics365/guidance/implementation-guide/change-management-get-ready)
   Tra cứu việc chuẩn bị tổ chức, truyền thông, đào tạo và xử lý mối quan tâm của các nhóm trước khi đưa giải pháp vào vận hành. Hướng dẫn dành cho Dynamics 365; cần điều chỉnh khi áp dụng cho sản phẩm B2B khác.
