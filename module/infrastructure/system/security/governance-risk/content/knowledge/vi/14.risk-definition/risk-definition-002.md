# Risk source và risk event

Trong quản trị rủi ro an toàn thông tin, việc gọi tên một rủi ro thường bắt đầu bằng hai câu hỏi: **Điều gì có thể làm phát sinh rủi ro?** và **Điều gì có thể xảy ra?** Câu hỏi thứ nhất giúp nhận diện *risk source* (nguồn rủi ro); câu hỏi thứ hai giúp xác định *risk event* (sự kiện rủi ro). Hai khái niệm liên quan chặt chẽ nhưng không đồng nghĩa. Nếu gộp chúng thành một, tổ chức dễ ghi nhận rủi ro quá chung chung, khó xác định nguyên nhân, hậu quả và biện pháp xử lý phù hợp.

Bài học này giải thích cách phân biệt nguồn rủi ro với sự kiện rủi ro, cách nối chúng thành một kịch bản có thể phân tích và cách ghi nhận bằng chứng để phục vụ quyết định quản trị.

## 1. Risk source là gì?

**Risk source (nguồn rủi ro)** là yếu tố hoặc tổ hợp yếu tố có khả năng làm phát sinh rủi ro. Nguồn rủi ro có thể nằm bên trong hoặc bên ngoài tổ chức; có thể là con người, quy trình, công nghệ, nhà cung cấp, môi trường vật lý hoặc điều kiện pháp lý và thị trường.

Một nguồn rủi ro không nhất thiết tự nó gây ra thiệt hại ngay lập tức. Nó tạo ra điều kiện hoặc khả năng để một sự kiện có thể xảy ra. Chẳng hạn, một tài khoản quản trị dùng mật khẩu yếu là một điều kiện làm tăng khả năng truy cập trái phép. Tài khoản đó chưa đồng nghĩa hệ thống đã bị xâm nhập; sự kiện xâm nhập chỉ xảy ra nếu có hành động và diễn biến cụ thể dẫn đến việc kiểm soát tài khoản bị mất.

Có thể phân loại nguồn rủi ro theo một số góc nhìn sau:

| Góc nhìn | Nhóm nguồn rủi ro | Ví dụ |
|---|---|---|
| Vị trí phát sinh | Nội bộ / bên ngoài | Nhân viên nội bộ; đối tượng tấn công bên ngoài; nhà cung cấp dịch vụ |
| Bản chất | Con người / quy trình / công nghệ / vật lý / môi trường | Sai sót thao tác; quy trình phê duyệt yếu; thiết bị lỗi; mất điện; ngập lụt |
| Ý định | Cố ý / vô ý / không có chủ thể chủ động | Tấn công có chủ đích; gửi nhầm tệp; hỏng linh kiện do hao mòn |
| Mức độ phụ thuộc | Trực tiếp / gián tiếp | Máy chủ lưu dữ liệu; dịch vụ định danh dùng chung; nhà cung cấp đường truyền |
| Khả năng tác động | Có thể kiểm soát / khó hoặc không thể kiểm soát trực tiếp | Cấu hình nội bộ; sự cố diện rộng tại nhà cung cấp; thiên tai |

Các nhóm này hỗ trợ việc rà soát có hệ thống. Chúng không phải những ngăn phân loại loại trừ lẫn nhau: một nguồn rủi ro có thể thuộc nhiều nhóm. Ví dụ, nhà cung cấp nền tảng đám mây là nguồn bên ngoài, thuộc nhóm công nghệ và cũng là một phụ thuộc quan trọng của tổ chức.

Khi xác định nguồn rủi ro, cần mô tả đủ cụ thể để người đọc hiểu nguồn nằm ở đâu và vì sao nó có thể tạo ra rủi ro. “Con người” quá rộng; “nhân viên hỗ trợ có quyền đặt lại mật khẩu nhưng không phải xác minh độc lập danh tính người yêu cầu” hữu ích hơn vì mô tả được một điều kiện có thể kiểm tra.

## 2. Risk event là gì?

**Risk event (sự kiện rủi ro)** là sự việc xảy ra hoặc thay đổi hoàn cảnh có thể tạo ra một hoặc nhiều hệ quả đối với mục tiêu. Trong quản trị rủi ro an toàn thông tin, sự kiện thường được mô tả bằng một diễn biến cụ thể như tài khoản bị chiếm quyền, dữ liệu bị gửi nhầm ra ngoài, dịch vụ ngừng hoạt động hoặc bản sao lưu không thể khôi phục khi cần.

Sự kiện cần thể hiện điều gì có thể xảy ra, xảy ra với đối tượng hoặc quy trình nào và trong hoàn cảnh nào. Câu “mất an toàn thông tin” chưa phải mô tả sự kiện đủ rõ. Câu “kẻ tấn công sử dụng thông tin đăng nhập bị đánh cắp để truy cập trái phép kho dữ liệu khách hàng” cho biết hành động, đối tượng bị tác động và phạm vi cần xem xét.

Một sự kiện có thể dẫn đến nhiều hệ quả. Ví dụ, việc tài khoản quản trị bị chiếm quyền có thể dẫn đến lộ dữ liệu, thay đổi cấu hình, gián đoạn dịch vụ hoặc mất khả năng kiểm soát các tài khoản khác. Ngược lại, cùng một loại hệ quả như gián đoạn dịch vụ có thể bắt nguồn từ nhiều sự kiện khác nhau: lỗi phần cứng, tấn công từ chối dịch vụ, cấu hình sai hoặc mất kết nối từ nhà cung cấp.

Khi mô tả sự kiện, nên dùng cách diễn đạt trung tính và có thể kiểm chứng. Không đưa kết luận về mức độ nghiêm trọng vào tên sự kiện nếu chưa phân tích hậu quả. “Rò rỉ toàn bộ dữ liệu nghiêm trọng” vừa giả định phạm vi vừa gộp sự kiện với đánh giá tác động. “Tệp chứa dữ liệu khách hàng được chia sẻ cho người nhận không có quyền truy cập” là mô tả có thể dùng để phân tích tiếp.

## 3. Phân biệt nguồn rủi ro, sự kiện, nguyên nhân và hậu quả

Trong hồ sơ rủi ro, các khái niệm gần nhau thường bị dùng thay thế cho nhau. Cần tách chúng để không bỏ sót mắt xích trong kịch bản.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong tình huống lộ tài khoản |
|---|---|---|
| Nguồn rủi ro | Yếu tố nào có khả năng làm phát sinh rủi ro? | Đối tượng tấn công bên ngoài có năng lực gửi thư giả mạo |
| Mối đe dọa (threat) | Tác nhân hoặc điều kiện nào có thể gây tác động không mong muốn? | Kẻ tấn công thực hiện chiến dịch lừa đảo để lấy thông tin đăng nhập |
| Điểm yếu (vulnerability) | Điều kiện nào có thể bị khai thác hoặc làm sự cố dễ xảy ra hơn? | Người dùng chưa được hướng dẫn nhận biết trang đăng nhập giả; tài khoản thiếu xác thực đa yếu tố |
| Sự kiện rủi ro | Điều gì có thể xảy ra? | Tài khoản nhân viên bị chiếm quyền và được dùng để truy cập hệ thống |
| Hậu quả (consequence) | Sự kiện dẫn đến kết quả gì? | Dữ liệu bị xem, sao chép hoặc thay đổi trái phép |
| Tác động (impact) | Hậu quả ảnh hưởng thế nào đến mục tiêu? | Vi phạm cam kết bảo mật, phát sinh chi phí ứng phó và mất niềm tin của khách hàng |

Nguồn rủi ro có thể bao gồm tác nhân đe dọa, điều kiện nội bộ hoặc sự phụ thuộc bên ngoài. Threat và vulnerability thường giúp giải thích đường dẫn từ nguồn đến sự kiện: mối đe dọa có khả năng khai thác điểm yếu trong một bối cảnh cụ thể. Tuy vậy, không nên mặc định mọi nguồn rủi ro đều là một tác nhân tấn công. Thiên tai, lỗi thiết bị, sai sót vận hành và sự cố nhà cung cấp cũng có thể là nguồn làm phát sinh rủi ro.

Hậu quả là kết quả của sự kiện; tác động mô tả hậu quả đó ảnh hưởng đến mục tiêu của tổ chức ra sao. Một sự kiện kỹ thuật giống nhau có thể tạo tác động khác nhau tùy dữ liệu, dịch vụ, thời điểm, nghĩa vụ hợp đồng và khả năng phục hồi của tổ chức. Vì vậy, không thể đánh giá rủi ro chỉ từ tên nguồn hoặc tên sự kiện.

## 4. Nối nguồn rủi ro với sự kiện thành kịch bản

Một kịch bản rủi ro có thể được diễn đạt theo chuỗi:

```text
Nguồn rủi ro
    ↓ tác động trong một bối cảnh, có thể qua điểm yếu
Sự kiện rủi ro
    ↓ tạo ra
Hậu quả
    ↓ ảnh hưởng đến
Mục tiêu của tổ chức
```

Chuỗi này không hàm ý mọi tình huống đều diễn ra theo một đường thẳng đơn giản. Một sự kiện có thể cần nhiều nguồn kết hợp; một nguồn có thể dẫn đến nhiều sự kiện; và một sự kiện có thể tạo ra nhiều hậu quả. Mục đích của sơ đồ là giúp người phân tích chỉ ra quan hệ nhân quả cần xem xét, thay vì chỉ liệt kê các từ khóa rời rạc.

Có thể dùng mẫu câu sau để ghi nhận kịch bản:

> Do **[nguồn rủi ro]**, trong điều kiện **[bối cảnh hoặc điểm yếu liên quan]**, **[sự kiện rủi ro]** có thể xảy ra, dẫn đến **[hậu quả]** và ảnh hưởng đến **[mục tiêu]**.

Ví dụ:

> Do đối tượng bên ngoài thực hiện chiến dịch giả mạo thư đăng nhập, trong khi một số tài khoản nhân viên chưa bật xác thực đa yếu tố, tài khoản có thể bị chiếm quyền và được sử dụng để truy cập kho dữ liệu khách hàng. Sự kiện này có thể làm lộ dữ liệu, phát sinh nghĩa vụ thông báo và ảnh hưởng đến cam kết bảo mật với khách hàng.

Kịch bản trên tách được bốn lớp thông tin:

1. Nguồn: đối tượng bên ngoài có khả năng thực hiện chiến dịch giả mạo.
2. Bối cảnh/điểm yếu: tài khoản chưa bật xác thực đa yếu tố.
3. Sự kiện: tài khoản bị chiếm quyền và được dùng để truy cập kho dữ liệu.
4. Hậu quả và mục tiêu bị ảnh hưởng: dữ liệu bị lộ, nghĩa vụ tuân thủ và cam kết bảo mật bị tác động.

Sau khi có kịch bản, tổ chức mới có cơ sở phân tích khả năng xảy ra, mức độ hậu quả, mức rủi ro và lựa chọn cách ứng phó. Các biện pháp như bật xác thực đa yếu tố, lọc thư giả mạo, huấn luyện người dùng, giới hạn quyền truy cập và giám sát đăng nhập có thể tác động vào các mắt xích khác nhau. Việc chọn biện pháp cần dựa trên đánh giá và mức rủi ro chấp nhận được, không chỉ dựa vào việc nguồn rủi ro có tồn tại hay không.

## 5. Ví dụ phân tích trong môi trường doanh nghiệp

Giả sử một doanh nghiệp sử dụng dịch vụ đám mây để lưu trữ hồ sơ khách hàng. Nhân viên vận hành có quyền thay đổi cấu hình chia sẻ thư mục.

| Thành phần | Mô tả |
|---|---|
| Tài sản và mục tiêu | Hồ sơ khách hàng; mục tiêu bảo mật, tuân thủ và duy trì niềm tin |
| Nguồn rủi ro | Nhân viên vận hành; quy trình thay đổi cấu hình thiếu bước rà soát độc lập; nền tảng lưu trữ bên ngoài |
| Bối cảnh/điểm yếu | Quyền chia sẻ rộng; thay đổi cấu hình không được kiểm tra tự động; nhật ký chưa được cảnh báo kịp thời |
| Sự kiện rủi ro | Thư mục chứa hồ sơ khách hàng bị chuyển sang chế độ cho phép người không có quyền truy cập |
| Hậu quả có thể có | Người ngoài xem hoặc tải hồ sơ; dữ liệu bị phát tán; doanh nghiệp phải điều tra và xử lý sự cố |
| Mục tiêu bị ảnh hưởng | Bảo mật dữ liệu, nghĩa vụ hợp đồng, tuân thủ và uy tín |

Trong ví dụ này, “nhân viên vận hành” không tự động là người gây lỗi; nguồn rủi ro được ghi nhận để hiểu vai trò và điều kiện có thể dẫn đến sự kiện. Nguyên nhân cụ thể có thể là thao tác nhầm, hướng dẫn không rõ, quyền quá rộng hoặc giao diện gây hiểu nhầm. Cần xác minh bằng nhật ký thay đổi, cấu hình, quy trình phê duyệt và phỏng vấn người liên quan trước khi kết luận.

Doanh nghiệp có thể giảm khả năng xảy ra bằng cách áp dụng nguyên tắc quyền tối thiểu, yêu cầu phê duyệt hai người cho thay đổi nhạy cảm và kiểm tra cấu hình tự động. Có thể giảm thời gian phát hiện bằng cảnh báo khi quyền chia sẻ thay đổi; có thể hạn chế hậu quả bằng mã hóa, phân loại dữ liệu và quy trình thu hồi quyền. Những biện pháp này cần được gắn với kịch bản và mục tiêu cụ thể để đánh giá hiệu quả.

## 6. Cách nhận diện và ghi nhận trong sổ đăng ký rủi ro

Khi làm việc với một quy trình, hệ thống hoặc tài sản, người phân tích có thể đi theo các bước sau:

1. **Xác định mục tiêu và phạm vi.** Làm rõ hệ thống, dữ liệu, dịch vụ hoặc hoạt động đang được xem xét; xác định yêu cầu bảo mật, tính sẵn sàng, tính toàn vẹn, tuân thủ và cam kết liên quan.
2. **Liệt kê nguồn rủi ro.** Xem xét con người, quy trình, công nghệ, nhà cung cấp, địa điểm, môi trường và các phụ thuộc. Dùng thông tin từ sơ đồ hệ thống, danh mục tài sản, hợp đồng, quy trình và hồ sơ sự cố.
3. **Mô tả sự kiện có thể xảy ra.** Viết sự kiện dưới dạng một diễn biến cụ thể, có đối tượng và phạm vi. Tránh dùng các nhãn quá rộng như “rủi ro mạng”, “lỗi con người” hoặc “mất dữ liệu”.
4. **Làm rõ đường dẫn.** Xác định bối cảnh, điểm yếu, mối đe dọa hoặc điều kiện khiến nguồn có thể dẫn đến sự kiện. Ghi rõ giả định và phần chưa có bằng chứng.
5. **Xác định hậu quả và mục tiêu bị ảnh hưởng.** Xem xét dữ liệu, khách hàng, hoạt động, nghĩa vụ pháp lý, tài chính và uy tín. Một sự kiện có thể có nhiều hậu quả.
6. **Kiểm tra tính đầy đủ.** Hỏi xem người khác có thể hiểu nguồn, sự kiện và hậu quả mà không cần giải thích miệng hay không. Kiểm tra xem có đang nhầm nguyên nhân với sự kiện hoặc sự kiện với tác động hay không.
7. **Ghi bằng chứng và chủ sở hữu.** Lưu nguồn thông tin, ngày rà soát, người xác nhận, tài sản hoặc quy trình liên quan và người chịu trách nhiệm theo dõi rủi ro.

Một bản ghi tối thiểu có thể dùng cấu trúc sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mã và tên rủi ro | Mã định danh ổn định; tên ngắn, dễ hiểu |
| Phạm vi/tài sản | Hệ thống, dữ liệu, quy trình hoặc dịch vụ liên quan |
| Nguồn rủi ro | Yếu tố hoặc tổ hợp yếu tố có thể làm phát sinh rủi ro |
| Sự kiện rủi ro | Diễn biến cụ thể có thể xảy ra |
| Bối cảnh và điểm yếu | Điều kiện, điểm yếu hoặc phụ thuộc liên quan |
| Hậu quả và mục tiêu | Kết quả có thể phát sinh và mục tiêu bị ảnh hưởng |
| Bằng chứng/giả định | Nhật ký, cấu hình, hợp đồng, sự cố trước đây, phỏng vấn hoặc giả định cần xác minh |
| Chủ sở hữu và ngày rà soát | Người có trách nhiệm theo dõi; thời điểm cập nhật gần nhất |

Sổ đăng ký rủi ro có thể có thêm các trường về khả năng xảy ra, mức độ tác động, mức rủi ro vốn có, biện pháp kiểm soát, rủi ro còn lại và quyết định chấp nhận. Những trường này nên được điền trong bước phân tích và đánh giá tương ứng. Việc ghi rõ nguồn và sự kiện từ đầu giúp các bước sau có cơ sở nhất quán.

## 7. Những lỗi thường gặp

- **Gọi tên nguồn như thể đó là sự kiện:** “nhân viên”, “nhà cung cấp” hoặc “hacker” chưa cho biết điều gì có thể xảy ra. Hãy mô tả sự kiện cụ thể mà nguồn có thể góp phần tạo ra.
- **Gọi tên điểm yếu như thể đó là rủi ro hoàn chỉnh:** “thiếu xác thực đa yếu tố” là một điểm yếu hoặc điều kiện kiểm soát. Cần xác định sự kiện có thể xảy ra và hậu quả đối với mục tiêu.
- **Gộp sự kiện với hậu quả:** “mất uy tín” thường là tác động hoặc hậu quả; hãy tìm sự kiện đứng trước nó, chẳng hạn dữ liệu khách hàng bị công khai trái phép.
- **Chỉ tập trung vào tấn công có chủ đích:** Lỗi vận hành, lỗi phần mềm, sự cố điện, thiên tai và phụ thuộc nhà cung cấp cũng có thể tạo ra sự kiện rủi ro.
- **Viết sự kiện quá mơ hồ:** “hệ thống gặp sự cố” không đủ để xác định phạm vi, khả năng phát hiện hoặc biện pháp ứng phó. Hãy chỉ rõ dịch vụ nào, dạng gián đoạn nào và điều kiện nào.
- **Khẳng định nguyên nhân khi chưa có bằng chứng:** Phân biệt dữ kiện đã xác minh với giả định. Không quy trách nhiệm cho cá nhân chỉ vì vai trò của họ xuất hiện trong mô tả nguồn.
- **Cho rằng một nguồn chỉ tạo ra một sự kiện:** Một nhà cung cấp có thể gây ra gián đoạn, mất dữ liệu hoặc lộ dữ liệu qua các kịch bản khác nhau. Hãy tách các sự kiện nếu chúng có hậu quả hoặc cách xử lý khác nhau.

## 8. Bài tập tự kiểm tra

Một công ty cho phép nhân viên truy cập hệ thống nhân sự từ xa. Một số máy tính chưa được cập nhật bản vá bảo mật. Công ty nhận được cảnh báo về một lỗ hổng có thể bị khai thác từ xa. Hãy xác định nguồn rủi ro, sự kiện rủi ro, điểm yếu, hậu quả và mục tiêu có thể bị ảnh hưởng.

**Gợi ý trả lời:**

- Nguồn rủi ro có thể gồm tác nhân bên ngoài có khả năng khai thác lỗ hổng và các máy tính thuộc phạm vi chưa được cập nhật.
- Điểm yếu là phần mềm trên máy tính chưa có bản vá phù hợp; cần xác minh phiên bản và mức độ phơi nhiễm thực tế.
- Sự kiện có thể là máy tính bị khai thác từ xa, sau đó bị chiếm quyền hoặc được dùng làm điểm truy cập vào hệ thống nhân sự.
- Hậu quả có thể gồm truy cập trái phép, sao chép hoặc sửa đổi dữ liệu nhân sự, gián đoạn hoạt động xử lý nhân sự.
- Mục tiêu bị ảnh hưởng có thể là bảo mật và tính toàn vẹn của dữ liệu, tính sẵn sàng của hệ thống, nghĩa vụ bảo vệ dữ liệu và niềm tin của nhân viên.

Không nên kết luận rằng sự cố chắc chắn sẽ xảy ra chỉ vì có cảnh báo lỗ hổng. Cần xác minh hệ thống có phiên bản bị ảnh hưởng hay không, máy có thể truy cập từ mạng bên ngoài hay không, biện pháp bảo vệ hiện có là gì và dấu hiệu khai thác đã xuất hiện chưa. Các bằng chứng đó sẽ hỗ trợ đánh giá khả năng xảy ra và lựa chọn biện pháp xử lý.

## 9. Ghi nhớ khi áp dụng

Risk source trả lời **yếu tố nào có thể làm phát sinh rủi ro**; risk event trả lời **điều gì có thể xảy ra**. Để biến hai thông tin này thành một hồ sơ có thể quản trị, cần nối chúng với bối cảnh hoặc điểm yếu, hậu quả và mục tiêu bị ảnh hưởng. Mô tả càng cụ thể, việc xác minh bằng chứng, phân công chủ sở hữu, đánh giá mức rủi ro và lựa chọn biện pháp ứng phó càng có cơ sở.
