# Thang điểm impact

Trong quản trị rủi ro an toàn thông tin, một sự kiện có thể ảnh hưởng đến nhiều mục tiêu cùng lúc: dữ liệu bị lộ, hồ sơ bị sửa sai, dịch vụ ngừng hoạt động, nghĩa vụ pháp lý không được đáp ứng hoặc khách hàng mất niềm tin. Để so sánh các tình huống và ưu tiên nguồn lực, tổ chức cần một cách diễn đạt mức độ tác động nhất quán. **Thang điểm impact (thang điểm tác động)** cung cấp các mức định tính có mô tả và tiêu chí rõ ràng để người đánh giá xác định hậu quả của một kịch bản rủi ro.

Thang điểm chỉ hữu ích khi mỗi mức gắn với ảnh hưởng thực tế đến mục tiêu và bối cảnh của tổ chức. Một nhãn như “thấp”, “trung bình” hay “cao” mà không có tiêu chí sẽ khiến hai người đánh giá cùng một tình huống đưa ra kết quả khác nhau. Bài học này trình bày cách thiết kế, hiệu chỉnh và sử dụng thang impact trong đánh giá rủi ro an toàn thông tin, đồng thời chỉ ra cách ghi nhận căn cứ để quyết định có thể được giải thích và kiểm toán.

## 1. Impact là gì và dùng để trả lời câu hỏi nào?

**Impact (tác động)** mô tả mức độ mà hậu quả của một sự kiện ảnh hưởng đến mục tiêu, nghĩa vụ hoặc hoạt động của tổ chức. Tác động có thể xuất hiện ở nhiều khía cạnh như tài chính, vận hành, bảo mật thông tin, quyền riêng tư, tuân thủ, an toàn con người, uy tín và chiến lược.

Khi chấm impact, người đánh giá cần trả lời: **Nếu sự kiện trong kịch bản xảy ra, hậu quả có thể nghiêm trọng đến mức nào đối với tổ chức và các bên liên quan?** Câu hỏi này khác với câu hỏi về khả năng xảy ra. Một sự kiện rất khó xảy ra vẫn có thể có impact rất lớn; một sự kiện thường gặp có thể chỉ gây gián đoạn nhỏ.

Ví dụ:

- Một tài khoản nhân viên bị khóa trong 10 phút có thể gây gián đoạn nhỏ cho một cá nhân.
- Một tài khoản quản trị dùng chung bị chiếm quyền có thể cho phép thay đổi cấu hình trên nhiều hệ thống và làm lộ dữ liệu trên diện rộng.
- Một bản ghi dữ liệu bị sửa sai có thể làm một giao dịch cụ thể bị xử lý nhầm; nếu dữ liệu đó được đồng bộ sang nhiều hệ thống, hậu quả có thể lan rộng và khó khắc phục.

Tên sự kiện không quyết định điểm impact. Cần xem tài sản và mục tiêu bị ảnh hưởng, phạm vi, thời gian, mức nhạy cảm của dữ liệu, khả năng khôi phục, nghĩa vụ liên quan và các hậu quả trực tiếp hoặc gián tiếp.

## 2. Phân biệt impact với likelihood và risk level

Trong quy trình đánh giá rủi ro, impact là một thành phần của mức rủi ro. Các khái niệm cần được tách biệt:

| Khái niệm | Ý nghĩa | Câu hỏi chính |
|---|---|---|
| Risk event | Sự kiện có thể xảy ra | Điều gì có thể xảy ra? |
| Consequence (hậu quả) | Kết quả phát sinh từ sự kiện | Sau sự kiện, điều gì bị thay đổi hoặc tổn thất? |
| Impact (tác động) | Mức ảnh hưởng của hậu quả lên mục tiêu | Hậu quả ảnh hưởng nghiêm trọng đến đâu? |
| Likelihood (khả năng xảy ra) | Mức độ có thể xảy ra của sự kiện trong khoảng thời gian và điều kiện xác định | Sự kiện có khả năng xảy ra đến mức nào? |
| Risk level (mức rủi ro) | Mức ưu tiên được xác định từ impact, likelihood và quy tắc đánh giá của tổ chức | Cần ưu tiên quản lý rủi ro này ở mức nào? |

Một ma trận định tính thường kết hợp điểm likelihood với điểm impact để tạo mức rủi ro. Có thể biểu diễn quy tắc bằng phép nhân hoặc bảng giao nhau, nhưng kết quả chỉ là quy ước phân loại phục vụ ưu tiên. Các mức định tính thường là thang thứ bậc; khoảng cách giữa “thấp” và “trung bình” không nhất thiết bằng khoảng cách giữa “cao” và “rất cao”. Vì vậy, không nên xem phép nhân các điểm thứ bậc như một phép đo toán học chính xác.

Ví dụ, nếu hai kịch bản cùng có impact mức 5 nhưng likelihood lần lượt là “hiếm” và “có khả năng”, mức rủi ro tổng thể có thể khác nhau. Tuy nhiên, mức impact của chúng vẫn là 5 vì hậu quả nếu xảy ra có độ nghiêm trọng tương đương.

## 3. Những chiều tác động cần xem xét

Một thang impact tốt phải phản ánh các mục tiêu quan trọng của tổ chức. Trong quản trị rủi ro an toàn thông tin, không nên chỉ xem xét chi phí trực tiếp hoặc thời gian hệ thống ngừng hoạt động.

| Chiều tác động | Nội dung cần xem xét | Ví dụ |
|---|---|---|
| Bảo mật (confidentiality) | Thông tin bị tiết lộ hoặc truy cập bởi người không có quyền; mức nhạy cảm, số lượng và nhóm chủ thể dữ liệu | Hồ sơ khách hàng bị chia sẻ công khai |
| Toàn vẹn (integrity) | Dữ liệu hoặc cấu hình bị sửa, xóa, làm sai lệch; khả năng phát hiện và khôi phục tính chính xác | Số dư tài khoản bị thay đổi trái phép |
| Sẵn sàng (availability) | Dịch vụ, dữ liệu hoặc chức năng không thể sử dụng; phạm vi và thời gian gián đoạn | Cổng giao dịch ngừng hoạt động trong giờ cao điểm |
| Quyền riêng tư | Dữ liệu cá nhân bị xử lý sai mục đích, mất kiểm soát hoặc xâm phạm quyền của chủ thể dữ liệu | Hồ sơ định danh bị truy cập ngoài phạm vi được phép |
| Pháp lý và tuân thủ | Vi phạm nghĩa vụ luật định, quy định ngành, hợp đồng hoặc yêu cầu kiểm toán | Không thông báo sự cố theo thời hạn áp dụng |
| Vận hành | Quy trình bị dừng, giảm năng suất, phát sinh xử lý thủ công hoặc tồn đọng | Bộ phận hỗ trợ không thể tiếp nhận yêu cầu |
| Tài chính | Mất doanh thu, chi phí ứng phó, khắc phục, bồi thường, phạt hoặc đầu tư khẩn cấp | Phải thuê chuyên gia điều tra và khôi phục dữ liệu |
| Uy tín và niềm tin | Khách hàng, đối tác, nhân viên hoặc công chúng thay đổi mức độ tin tưởng | Khách hàng ngừng sử dụng dịch vụ sau sự cố lộ dữ liệu |
| An toàn con người | Nguy cơ gây hại cho sức khỏe hoặc an toàn do hệ thống cung cấp thông tin hay điều khiển sai | Hệ thống y tế hiển thị sai kết quả xét nghiệm |
| Chiến lược | Khả năng đạt mục tiêu dài hạn, ra mắt sản phẩm, duy trì lợi thế hoặc tiếp cận thị trường | Dự án chuyển đổi số phải tạm dừng kéo dài |

Không phải tổ chức nào cũng cần chấm mọi chiều cho mọi rủi ro. Cần chọn các chiều phù hợp với loại tài sản, dịch vụ, ngành nghề và mục tiêu. Với hệ thống y tế, an toàn con người có thể là tiêu chí trọng yếu; với nền tảng thanh toán, toàn vẹn và khả dụng của giao dịch có thể có vai trò đặc biệt lớn.

## 4. Nguyên tắc thiết kế thang điểm impact

### 4.1. Gắn mức điểm với mục tiêu và ngưỡng có ý nghĩa

Mỗi mức phải mô tả hậu quả đối với hoạt động hoặc nghĩa vụ cụ thể. Ví dụ, “mức 4 – lớn” cần được giải thích bằng các dấu hiệu như gián đoạn dịch vụ trọng yếu vượt mục tiêu phục hồi, dữ liệu nhạy cảm của nhiều khách hàng bị lộ, hoặc phát sinh nghĩa vụ thông báo và điều tra quy mô lớn. Chỉ ghi “ảnh hưởng nghiêm trọng” không giúp người đánh giá phân biệt mức 3 với mức 4.

### 4.2. Dùng số mức vừa đủ

Thang 4 hoặc 5 mức thường đủ để phân biệt các cấp độ phục vụ quyết định. Thang quá ít mức có thể gộp các tình huống khác biệt; thang quá nhiều mức dễ tạo cảm giác chính xác nhưng khó áp dụng nhất quán. Tổ chức nên chọn số mức phù hợp với khả năng thu thập dữ liệu và nhu cầu phân cấp.

### 4.3. Mô tả tăng dần và không chồng lấn

Các mức cần có thứ tự rõ ràng từ hậu quả không đáng kể đến hậu quả nghiêm trọng nhất trong phạm vi đánh giá. Tránh mô tả khiến cùng một tình huống có thể thuộc nhiều mức mà không có quy tắc phân định. Có thể dùng ngưỡng định lượng, điều kiện định tính hoặc kết hợp cả hai.

### 4.4. Dùng nhiều tiêu chí nhưng có quy tắc tổng hợp

Một sự kiện có thể tác động đến nhiều chiều. Tổ chức cần quy định cách tổng hợp: lấy chiều nghiêm trọng nhất, dùng ngưỡng bắt buộc theo từng chiều, hoặc dùng mô hình có trọng số đã được phê duyệt. Nếu dùng điểm trung bình, cần bảo đảm một hậu quả đặc biệt nghiêm trọng không bị che khuất bởi nhiều chiều có điểm thấp.

### 4.5. Phù hợp với bối cảnh và năng lực tổ chức

Ngưỡng tài chính, số người bị ảnh hưởng, thời gian gián đoạn và mức độ nhạy cảm của dữ liệu cần phản ánh quy mô, ngành nghề, nghĩa vụ và năng lực phục hồi của tổ chức. Một ngưỡng doanh thu phù hợp với doanh nghiệp lớn có thể không phù hợp với doanh nghiệp nhỏ. Không có một bộ ngưỡng số chung cho mọi tổ chức.

### 4.6. Có thể giải thích và kiểm chứng

Người chấm cần nêu được dữ kiện, giả định và nguồn bằng chứng dẫn đến mức điểm. Nếu chỉ có ý kiến chuyên gia, cần ghi người đánh giá, cơ sở nhận định và mức độ không chắc chắn. Kết quả cần đủ rõ để người khác có thể xem xét lại.

## 5. Ví dụ thang impact định tính 5 mức

Bảng dưới đây là khung minh họa. Tổ chức phải điều chỉnh ngưỡng theo mục tiêu, quy mô, nghĩa vụ và bối cảnh hoạt động trước khi sử dụng chính thức.

| Điểm | Nhãn mức | Mô tả khái quát |
|---:|---|---|
| 1 | Không đáng kể | Ảnh hưởng rất nhỏ, giới hạn trong phạm vi cá nhân hoặc chức năng phụ; xử lý bằng hoạt động thường ngày; không ảnh hưởng đáng kể đến mục tiêu hay nghĩa vụ |
| 2 | Nhỏ | Ảnh hưởng cục bộ, thời gian ngắn; có thể xử lý bằng nguồn lực của đơn vị; ít hoặc không ảnh hưởng đến khách hàng và cam kết trọng yếu |
| 3 | Trung bình | Ảnh hưởng rõ đến một quy trình hoặc một nhóm người dùng; cần phối hợp nhiều bộ phận; có thể phát sinh chi phí, tồn đọng hoặc vi phạm mục tiêu dịch vụ ở phạm vi giới hạn |
| 4 | Lớn | Ảnh hưởng đến dịch vụ hoặc dữ liệu trọng yếu, nhiều đơn vị hoặc nhóm khách hàng; cần điều phối cấp tổ chức; có thể phát sinh nghĩa vụ thông báo, điều tra, khắc phục đáng kể hoặc gián đoạn kéo dài |
| 5 | Rất lớn | Đe dọa mục tiêu trọng yếu, gây hậu quả diện rộng hoặc kéo dài; có thể ảnh hưởng nghiêm trọng đến an toàn con người, quyền lợi nhiều chủ thể, khả năng duy trì hoạt động, nghĩa vụ pháp lý hoặc sự tồn tại của tổ chức |

Không nên áp dụng nhãn một cách máy móc. Một sự kiện có thể có impact mức 5 trong chiều an toàn con người dù phạm vi kỹ thuật nhỏ. Ngược lại, số lượng lớn sự kiện nhỏ không tự động tạo thành impact mức 5 nếu hậu quả cộng dồn không đạt tiêu chí nghiêm trọng. Cần đánh giá từng kịch bản và phạm vi ảnh hưởng có căn cứ.

## 6. Ví dụ tiêu chí theo từng chiều tác động

Để tăng tính nhất quán, tổ chức có thể lập bảng tiêu chí chi tiết cho các chiều quan trọng. Bảng sau minh họa cách xây mô tả cho bốn chiều thường gặp trong an toàn thông tin.

### 6.1. Bảo mật và quyền riêng tư

| Điểm | Ví dụ tiêu chí |
|---:|---|
| 1 | Thông tin công khai hoặc dữ liệu thử nghiệm không nhạy cảm bị lộ trong phạm vi rất nhỏ; không có chủ thể dữ liệu bị ảnh hưởng |
| 2 | Một lượng nhỏ thông tin nội bộ ít nhạy cảm bị truy cập sai quyền; có thể thu hồi nhanh và xác nhận chưa phát tán rộng |
| 3 | Dữ liệu nội bộ quan trọng hoặc dữ liệu cá nhân có phạm vi giới hạn bị truy cập trái phép; cần điều tra, thông báo nội bộ hoặc xử lý quyền của người liên quan |
| 4 | Dữ liệu nhạy cảm hoặc dữ liệu cá nhân của nhiều chủ thể bị tiết lộ; phát sinh nghĩa vụ đánh giá/thông báo, điều tra chuyên sâu hoặc ảnh hưởng đáng kể đến khách hàng |
| 5 | Dữ liệu đặc biệt nhạy cảm hoặc lượng lớn dữ liệu bị lộ trên diện rộng; hậu quả nghiêm trọng đối với nhiều chủ thể, nghĩa vụ pháp lý lớn hoặc mất kiểm soát kéo dài |

### 6.2. Toàn vẹn dữ liệu

| Điểm | Ví dụ tiêu chí |
|---:|---|
| 1 | Sai lệch nhỏ, dễ phát hiện và sửa; không ảnh hưởng quyết định hoặc giao dịch |
| 2 | Một số bản ghi ít quan trọng bị sai; có thể khôi phục từ nguồn đáng tin cậy mà không làm gián đoạn đáng kể |
| 3 | Dữ liệu của một quy trình hoặc nhóm khách hàng bị sai; cần đối soát và sửa nhiều bản ghi, có thể làm chậm xử lý |
| 4 | Dữ liệu trọng yếu bị sửa hoặc xóa trên phạm vi lớn; ảnh hưởng giao dịch, báo cáo hoặc quyết định; khôi phục phức tạp |
| 5 | Tính toàn vẹn của dữ liệu cốt lõi không thể xác định hoặc khôi phục đáng tin cậy; quyết định trọng yếu có thể sai lệch và hoạt động phải dừng hoặc tái lập |

### 6.3. Khả dụng và vận hành

| Điểm | Ví dụ tiêu chí |
|---:|---|
| 1 | Gián đoạn rất ngắn ở chức năng phụ; người dùng có cách tiếp tục công việc bình thường |
| 2 | Một chức năng không trọng yếu gián đoạn trong thời gian ngắn; xử lý thủ công hoặc khởi động lại đơn giản |
| 3 | Một quy trình hoặc nhóm người dùng bị ảnh hưởng; tồn đọng cần xử lý; thời gian phục hồi tiến gần hoặc vượt mục tiêu nội bộ ở phạm vi giới hạn |
| 4 | Dịch vụ trọng yếu gián đoạn đáng kể hoặc nhiều đơn vị bị ảnh hưởng; mục tiêu phục hồi/SLA bị vi phạm; cần điều phối sự cố cấp tổ chức |
| 5 | Nhiều dịch vụ trọng yếu ngừng hoạt động kéo dài hoặc không thể phục hồi trong giới hạn chịu đựng; hoạt động cốt lõi bị đe dọa |

### 6.4. Pháp lý, tài chính và uy tín

| Điểm | Ví dụ tiêu chí |
|---:|---|
| 1 | Không phát sinh nghĩa vụ pháp lý hoặc chi phí đáng kể; không có phản ứng tiêu cực bên ngoài |
| 2 | Chi phí xử lý nhỏ trong ngân sách đơn vị; có thể cần giải trình nội bộ hoặc điều chỉnh quy trình |
| 3 | Chi phí và thời gian khắc phục đáng kể ở cấp đơn vị; có khiếu nại hoặc cần trao đổi với một số khách hàng/đối tác |
| 4 | Có khả năng phát sinh nghĩa vụ thông báo, điều tra hoặc chế tài; chi phí lớn; ảnh hưởng niềm tin của nhóm khách hàng hoặc đối tác đáng kể |
| 5 | Vi phạm nghiêm trọng hoặc kéo dài, chế tài hoặc tranh chấp lớn; ảnh hưởng diện rộng đến thương hiệu, khả năng kinh doanh hoặc khả năng đáp ứng nghĩa vụ |

Các bảng trên cần được điều chỉnh theo luật và hợp đồng thực tế. Ví dụ, việc có phải thông báo cơ quan quản lý hay chủ thể dữ liệu hay không phụ thuộc loại dữ liệu, phạm vi, mức độ sự cố và quy định áp dụng. Người đánh giá không nên tự kết luận nghĩa vụ pháp lý nếu chưa có xác nhận từ bộ phận có chuyên môn.

## 7. Cách chọn điểm impact khi có nhiều chiều

Một kịch bản có thể nhận điểm khác nhau theo từng chiều. Ví dụ, một sự cố có thể chỉ làm gián đoạn dịch vụ trong thời gian ngắn nhưng lại làm lộ dữ liệu rất nhạy cảm. Nếu chỉ lấy trung bình các điểm, mức nghiêm trọng về bảo mật có thể bị che khuất.

Tổ chức cần quy định trước một trong các cách tổng hợp sau hoặc kết hợp có kiểm soát:

1. **Lấy mức cao nhất (maximum impact):** điểm impact tổng thể bằng điểm cao nhất trong các chiều liên quan. Cách này dễ giải thích và tránh làm loãng hậu quả nghiêm trọng.
2. **Ngưỡng bắt buộc (override criteria):** một số điều kiện tự động đặt mức impact tối thiểu hoặc mức cao, chẳng hạn nguy cơ gây hại nghiêm trọng cho con người hoặc vi phạm nghĩa vụ bắt buộc. Điều kiện và thẩm quyền xác nhận phải được quy định rõ.
3. **Trọng số theo mục tiêu:** áp dụng trọng số cho các chiều nếu tổ chức có căn cứ, dữ liệu và phê duyệt. Cần kiểm tra xem điểm trung bình có che khuất một chiều nghiêm trọng hay không và duy trì các điều kiện override.
4. **Đánh giá theo kịch bản:** tách các hậu quả khác nhau thành các kịch bản riêng nếu chúng có phạm vi, đối tượng hoặc biện pháp xử lý khác nhau; không gộp mọi hậu quả vào một điểm khó giải thích.

Với nhiều tổ chức, cách lấy mức cao nhất kết hợp điều kiện override là lựa chọn dễ kiểm soát. Nếu dùng trọng số, phải ghi công thức, cách xử lý dữ liệu thiếu và lý do chọn trọng số. Không nên thay đổi quy tắc tổng hợp giữa các kỳ mà không quản lý phiên bản và đánh giá ảnh hưởng đến kết quả trước đó.

## 8. Quy trình chấm điểm impact

### Bước 1: Mô tả kịch bản rủi ro

Viết rõ nguồn rủi ro, sự kiện có thể xảy ra, tài sản và dịch vụ liên quan. Tránh bắt đầu bằng một nhãn chung như “rò rỉ dữ liệu” nếu chưa nêu loại dữ liệu, cách dữ liệu có thể bị lộ và hệ thống liên quan.

### Bước 2: Xác định mục tiêu và phạm vi

Xác định mục tiêu kinh doanh, nghĩa vụ, dịch vụ, nhóm người dùng, dữ liệu và các bên liên quan có thể bị ảnh hưởng. Làm rõ phạm vi tổ chức, địa lý, thời gian và phụ thuộc liên quan.

### Bước 3: Xác định hậu quả hợp lý

Liệt kê hậu quả trực tiếp và gián tiếp có cơ sở. Ví dụ, lộ thông tin đăng nhập có thể dẫn đến truy cập trái phép; truy cập trái phép có thể dẫn đến sao chép dữ liệu, thay đổi cấu hình hoặc gián đoạn dịch vụ. Không giả định mọi hậu quả đều chắc chắn xảy ra; ghi rõ điều kiện cần thiết cho từng nhánh.

### Bước 4: Chọn các chiều tác động phù hợp

Xem xét bảo mật, toàn vẹn, khả dụng, quyền riêng tư, tuân thủ, vận hành, tài chính, uy tín, an toàn con người và chiến lược. Chỉ chọn chiều có liên quan, nhưng không bỏ qua chiều bắt buộc theo ngành hoặc nghĩa vụ.

### Bước 5: Đối chiếu tiêu chí và bằng chứng

So sánh từng hậu quả với mô tả mức 1–5 đã được tổ chức phê duyệt. Dùng dữ liệu như số bản ghi, số người dùng, thời gian gián đoạn, thời gian khôi phục, chi phí, cam kết dịch vụ, phân loại dữ liệu và yêu cầu pháp lý. Nếu thiếu số liệu, nêu giả định và mức độ không chắc chắn.

### Bước 6: Xác định điểm theo từng chiều

Ghi điểm và lý do cho từng chiều. Nếu có nhiều hậu quả trong cùng một chiều, xem xét hậu quả nghiêm trọng nhất có cơ sở trong kịch bản. Tránh cộng dồn nhiều hậu quả trùng lặp hoặc đếm một tác động hai lần.

### Bước 7: Tổng hợp impact

Áp dụng quy tắc lấy mức cao nhất, override hoặc trọng số đã được phê duyệt. Ghi rõ điểm tổng thể, chiều quyết định điểm và lý do. Nếu các chiều có độ không chắc chắn khác nhau, nêu điều đó trong hồ sơ.

### Bước 8: Rà soát độc lập và thống nhất

Chủ sở hữu rủi ro, bộ phận an toàn thông tin và các chuyên gia liên quan xem xét căn cứ. Với tác động pháp lý, quyền riêng tư, an toàn con người hoặc tài chính lớn, cần ý kiến của bộ phận chuyên môn có thẩm quyền. Bất đồng về điểm số cần được ghi nhận và giải quyết theo quy trình.

### Bước 9: Lưu kết quả và liên kết đánh giá rủi ro

Lưu điểm impact, điểm từng chiều, giả định, bằng chứng, người đánh giá, ngày đánh giá và phiên bản thang điểm. Sau đó kết hợp với likelihood theo ma trận rủi ro để xác định mức ưu tiên và lựa chọn cách ứng phó.

## 9. Ví dụ thực hành: chia sẻ nhầm dữ liệu khách hàng

Một nhân viên vận hành cấu hình sai quyền chia sẻ trên kho lưu trữ đám mây. Một thư mục chứa hồ sơ khách hàng có thể được truy cập bởi người không có quyền trong khoảng thời gian trước khi phát hiện và thu hồi liên kết. Tổ chức đang đánh giá impact của kịch bản này.

### 9.1. Xác định kịch bản và giả định

Giả định minh họa:

- Thư mục chứa thông tin định danh và thông tin liên hệ của khách hàng.
- Có khoảng 800 hồ sơ trong phạm vi thư mục; chưa xác định được liệu người ngoài đã tải dữ liệu hay chưa.
- Quyền chia sẻ sai tồn tại khoảng 6 giờ trước khi được thu hồi.
- Nhật ký truy cập có thể giúp xác định người truy cập, nhưng việc xác minh cần điều tra bổ sung.
- Tổ chức có nghĩa vụ đánh giá sự cố và xác định yêu cầu thông báo theo quy định và hợp đồng áp dụng.

Các giả định này cần được thay bằng dữ liệu đã xác minh khi điều tra hoàn tất. Mục đích của ví dụ là minh họa cách dùng thang điểm, không khẳng định một ngưỡng pháp lý chung.

### 9.2. Chấm điểm theo chiều

| Chiều | Nhận định | Điểm minh họa | Căn cứ |
|---|---|---:|---|
| Bảo mật | Hồ sơ khách hàng có thể bị truy cập bởi người ngoài; phạm vi nhiều hồ sơ | 4 | Dữ liệu khách hàng và phạm vi ước tính cần điều tra, xác minh truy cập |
| Quyền riêng tư | Có thể ảnh hưởng quyền của nhiều chủ thể dữ liệu | 4 | Cần đánh giá loại dữ liệu, phạm vi và nghĩa vụ thông báo |
| Toàn vẹn | Chưa có dấu hiệu dữ liệu bị sửa hoặc xóa | 1 | Nhật ký và kiểm tra dữ liệu hiện chưa cho thấy sai lệch |
| Khả dụng | Dịch vụ vẫn hoạt động; không có gián đoạn đáng kể | 1 | Không ghi nhận thời gian ngừng dịch vụ |
| Vận hành | Cần điều tra, thu hồi quyền, rà soát và hỗ trợ khách hàng | 3 | Nhiều bộ phận phải phối hợp xử lý |
| Tài chính | Có chi phí điều tra, tư vấn và khắc phục; chưa đủ dữ liệu định lượng | 2–3 | Cần cập nhật sau khi có chi phí thực tế |
| Uy tín | Có thể ảnh hưởng niềm tin nếu xác nhận dữ liệu đã bị truy cập hoặc phát tán | 3 | Mức độ phụ thuộc kết quả điều tra và phản ứng của khách hàng |

Nếu quy tắc tổng hợp là lấy mức cao nhất, impact tổng thể được xếp mức 4 vì chiều bảo mật và quyền riêng tư có điểm cao nhất. Kết quả không có nghĩa chắc chắn toàn bộ hồ sơ đã bị tải xuống; điểm phản ánh hậu quả có cơ sở của kịch bản trong phạm vi giả định. Khi điều tra xác định chính xác dữ liệu, người truy cập và phạm vi, tổ chức có thể cập nhật điểm theo quy trình quản lý thay đổi đánh giá.

### 9.3. Phân biệt impact với likelihood

Sau khi chấm impact, nhóm đánh giá mới xem xét khả năng sự kiện xảy ra trong kỳ đánh giá. Các yếu tố như quyền chia sẻ mặc định, số lần thay đổi cấu hình, cơ chế phê duyệt, kiểm tra tự động và khả năng phát hiện có thể ảnh hưởng đến likelihood. Chúng không làm thay đổi điểm impact trừ khi chúng có tác dụng hạn chế phạm vi hoặc thời gian hậu quả trong kịch bản đã xác định.

Nếu quyền chia sẻ sai đã bị thu hồi, nguy cơ sự kiện tiếp tục diễn ra có thể giảm. Tuy nhiên, việc thu hồi không xóa bỏ hậu quả đã phát sinh trong khoảng thời gian quyền truy cập mở. Cần phân biệt hành động giảm khả năng tái diễn với bằng chứng cho thấy phạm vi tác động đã được giới hạn.

## 10. Impact trước kiểm soát và impact còn lại

Trong một số phương pháp, tổ chức đánh giá rủi ro vốn có (inherent risk) trước khi tính đến kiểm soát và rủi ro còn lại (residual risk) sau khi xét kiểm soát đang vận hành. Cần nêu rõ giả định kiểm soát nào được dùng khi chấm impact.

Kiểm soát có thể ảnh hưởng đến impact nếu nó thực sự làm giảm phạm vi, thời gian hoặc mức độ hậu quả. Ví dụ:

- Phân đoạn mạng có thể giới hạn số hệ thống bị ảnh hưởng khi một máy chủ bị xâm nhập.
- Mã hóa có thể giảm hậu quả của việc mất thiết bị nếu khóa không bị lộ và dữ liệu không thể đọc được.
- Bản sao lưu đã kiểm thử có thể giảm thời gian gián đoạn và mức mất dữ liệu.
- Giám sát và cảnh báo sớm có thể giúp phát hiện và thu hồi quyền chia sẻ sai nhanh hơn, từ đó giảm phạm vi phơi nhiễm.

Một số kiểm soát chủ yếu làm giảm likelihood chứ không làm giảm mức độ hậu quả nếu sự kiện vẫn xảy ra. Ví dụ, đào tạo nhận biết phishing có thể giảm khả năng người dùng cung cấp mật khẩu; nếu tài khoản vẫn bị chiếm quyền và kẻ tấn công có quyền truy cập rộng, impact tiềm tàng có thể không đổi.

Không nên trừ điểm impact theo tỷ lệ phần trăm kiểm soát hoặc tự động giảm một bậc chỉ vì có biện pháp bảo vệ. Cần có bằng chứng rằng kiểm soát làm thay đổi hậu quả của kịch bản, chẳng hạn kết quả diễn tập, cấu hình phân đoạn, thời gian phát hiện, phạm vi dữ liệu thực tế hoặc khả năng khôi phục. Nếu phương pháp của tổ chức chỉ đánh giá impact tiềm tàng của sự kiện độc lập với kiểm soát, hãy giữ điểm impact đó và phản ánh hiệu quả kiểm soát ở phần likelihood hoặc đánh giá rủi ro còn lại theo quy định.

## 11. Bằng chứng và hồ sơ chấm impact

Điểm số cần có căn cứ để người khác có thể hiểu và đánh giá lại. Hồ sơ nên lưu tối thiểu:

| Trường | Nội dung cần ghi |
|---|---|
| Mã kịch bản và mô tả | Nguồn rủi ro, sự kiện, tài sản và mục tiêu liên quan |
| Phạm vi đánh giá | Đơn vị, hệ thống, dữ liệu, dịch vụ, nhóm người dùng và khoảng thời gian |
| Chiều tác động | Các khía cạnh được đánh giá và lý do chọn |
| Điểm theo chiều | Điểm, nhãn mức và mô tả tiêu chí được áp dụng |
| Impact tổng thể | Điểm tổng hợp và quy tắc tổng hợp đã dùng |
| Căn cứ và giả định | Dữ liệu, ước tính, điều kiện và khoảng trống thông tin |
| Nguồn bằng chứng | Nhật ký, báo cáo, BIA, SLA, phân loại dữ liệu, hợp đồng hoặc ý kiến chuyên gia |
| Kiểm soát được xét | Kiểm soát nào ảnh hưởng đến phạm vi hoặc thời gian hậu quả; bằng chứng hiệu lực |
| Người đánh giá và phê duyệt | Vai trò, đơn vị, ngày đánh giá và người xác nhận |
| Phiên bản thang điểm | Phiên bản tiêu chí có hiệu lực tại thời điểm đánh giá |

Nguồn bằng chứng có thể gồm:

- Danh mục tài sản, phân loại dữ liệu và sơ đồ luồng dữ liệu.
- Phân tích tác động kinh doanh (BIA), mục tiêu RTO/RPO và cam kết SLA.
- Nhật ký truy cập, giám sát, cấu hình, báo cáo sự cố và kết quả điều tra.
- Hợp đồng, yêu cầu pháp lý, nghĩa vụ thông báo và điều khoản với khách hàng.
- Số liệu chi phí, thời gian xử lý, số lượng người dùng hoặc bản ghi bị ảnh hưởng.
- Kết quả kiểm thử khôi phục, diễn tập ứng phó và đánh giá kiểm soát.

Khi bằng chứng chưa đầy đủ, ghi rõ điều chưa biết và cách kiểm tra tiếp theo. Có thể dùng khoảng điểm tạm thời hoặc mức thận trọng theo quy tắc đã phê duyệt, nhưng cần đánh dấu đây là đánh giá sơ bộ và đặt thời hạn cập nhật.

## 12. Hiệu chỉnh và duy trì thang điểm

Thang điểm sẽ mất tính nhất quán nếu mỗi đơn vị tự diễn giải hoặc thay đổi ngưỡng mà không phối hợp. Tổ chức nên quản lý thang điểm như một phần của phương pháp quản trị rủi ro.

### 12.1. Hiệu chỉnh trước khi áp dụng

Chọn một tập kịch bản đại diện, chẳng hạn mất dịch vụ định danh, lộ dữ liệu cá nhân, sai lệch dữ liệu thanh toán, ransomware và mất nhà cung cấp. Yêu cầu các nhóm đánh giá độc lập bằng cùng một thang. So sánh kết quả, xác định mức nào gây bất đồng và sửa mô tả cho rõ hơn.

### 12.2. Hướng dẫn người đánh giá

Đào tạo cách phân biệt sự kiện, hậu quả, impact và likelihood; cách chọn chiều tác động; cách sử dụng tiêu chí; cách ghi giả định và bằng chứng; cách xử lý trường hợp nằm giữa hai mức. Cần cung cấp ví dụ đã được thống nhất để làm chuẩn tham chiếu.

### 12.3. Rà soát khác biệt giữa các đơn vị

Định kỳ chọn một số hồ sơ để chấm lại hoặc thảo luận liên phòng ban. Nếu cùng một loại hậu quả được chấm khác nhau, xác định nguyên nhân là do bối cảnh khác nhau, dữ liệu khác nhau hay tiêu chí chưa đủ rõ. Không nên ép các đơn vị có bối cảnh khác nhau dùng một ngưỡng không phù hợp chỉ để tạo sự đồng nhất bề ngoài.

### 12.4. Cập nhật khi bối cảnh thay đổi

Rà soát thang điểm khi chiến lược, quy mô, loại dữ liệu, nghĩa vụ pháp lý, mức độ trọng yếu của dịch vụ hoặc năng lực phục hồi thay đổi. Khi sửa tiêu chí, ghi phiên bản, ngày hiệu lực, lý do, người phê duyệt và ảnh hưởng đến khả năng so sánh với đánh giá cũ.

### 12.5. Theo dõi chất lượng áp dụng

Có thể theo dõi tỷ lệ hồ sơ có căn cứ cho điểm, tỷ lệ hồ sơ phải chấm lại, mức độ khác biệt giữa các đơn vị, số lần thay đổi điểm sau khi có thêm bằng chứng và thời gian hoàn tất rà soát. Các chỉ số này giúp nhận diện vấn đề phương pháp; không nên dùng riêng chúng để đánh giá hiệu suất cá nhân.

## 13. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong chấm impact |
|---|---|
| Chủ sở hữu rủi ro | Mô tả kịch bản, cung cấp bối cảnh, xác nhận mục tiêu bị ảnh hưởng và chịu trách nhiệm về đánh giá trong phạm vi |
| Bộ phận an toàn thông tin | Phân tích hậu quả kỹ thuật, dữ liệu, quyền truy cập, khả năng lan truyền và hiệu lực kiểm soát |
| Chủ sở hữu dịch vụ/dữ liệu | Xác nhận mức trọng yếu, phạm vi dữ liệu, ảnh hưởng đến người dùng và mục tiêu dịch vụ |
| Quản trị rủi ro | Duy trì phương pháp, hướng dẫn cách chấm, kiểm tra tính nhất quán và tổng hợp kết quả |
| Pháp chế/tuân thủ/quyền riêng tư | Tư vấn nghĩa vụ, mức độ nhạy cảm và hậu quả pháp lý hoặc quyền của chủ thể dữ liệu |
| Tài chính/vận hành/nhân sự chuyên môn | Cung cấp dữ liệu chi phí, thời gian gián đoạn, năng lực phục hồi hoặc tác động nhân sự |
| Cấp phê duyệt theo phân quyền | Xác nhận kết quả trọng yếu, xử lý bất đồng và bảo đảm quyết định phù hợp thẩm quyền |

Người đánh giá cần khai báo khi thiếu dữ liệu hoặc có xung đột lợi ích. Với các kịch bản có hậu quả đặc biệt nghiêm trọng, nên có thẩm định độc lập từ chuyên gia phù hợp thay vì để một cá nhân tự quyết định toàn bộ điểm số.

## 14. Những sai lầm thường gặp

- **Chấm điểm theo cảm giác:** Dùng nhãn “cao” vì sự kiện nghe đáng sợ mà không đối chiếu tiêu chí và hậu quả cụ thể.
- **Nhầm impact với likelihood:** Sự kiện hiếm không có nghĩa impact thấp; khả năng xảy ra phải được chấm riêng.
- **Chấm theo tên sự kiện:** “Ransomware” hoặc “lộ dữ liệu” không tự quyết định điểm. Cần xét hệ thống, dữ liệu, phạm vi và khả năng phục hồi trong kịch bản.
- **Chỉ xem xét tài chính:** Có thể bỏ sót quyền riêng tư, an toàn con người, tuân thủ, toàn vẹn và niềm tin khách hàng.
- **Dùng ngưỡng không phù hợp:** Sao chép số tiền, số bản ghi hoặc thời gian gián đoạn từ tổ chức khác mà không xét quy mô và nghĩa vụ của mình.
- **Lấy trung bình làm mất hậu quả nghiêm trọng:** Một chiều có tác động rất lớn có thể bị che bởi nhiều chiều thấp nếu không có quy tắc tổng hợp phù hợp.
- **Tự động giảm impact vì có kiểm soát:** Không có bằng chứng rằng kiểm soát thực sự giới hạn hậu quả mà vẫn hạ điểm.
- **Dùng giả định như dữ kiện:** Ước tính chưa xác minh cần được đánh dấu và cập nhật khi có thông tin mới.
- **Đếm trùng hậu quả:** Một tổn thất được mô tả dưới nhiều nhãn có thể bị cộng nhiều lần và làm sai mức tổng hợp.
- **Không quản lý phiên bản:** Thay đổi thang điểm nhưng không ghi ngày hiệu lực làm kết quả giữa các kỳ khó so sánh.
- **Không ghi lý do:** Chỉ lưu con số mà không lưu căn cứ khiến quyết định khó giải thích và kiểm toán.

## 15. Bài tập tự kiểm tra

Một tổ chức cung cấp dịch vụ lưu trữ hồ sơ nhân sự trên nền tảng đám mây. Một tài khoản hỗ trợ bị chiếm quyền và kẻ tấn công tải xuống một tập tin chứa thông tin liên hệ, mã nhân viên và dữ liệu lương của 120 nhân viên. Dịch vụ không bị gián đoạn; tổ chức phát hiện sự cố sau 2 giờ và thu hồi quyền truy cập. Chưa có bằng chứng cho thấy dữ liệu bị chỉnh sửa.

Hãy:

1. Xác định các chiều impact có liên quan.
2. Đưa ra điểm impact cho từng chiều theo thang 5 mức minh họa trong bài.
3. Chọn quy tắc tổng hợp và giải thích impact tổng thể.
4. Liệt kê ít nhất ba bằng chứng cần xác minh trước khi chốt điểm.
5. Nêu thông tin nào có thể khiến điểm impact thay đổi sau điều tra.

**Gợi ý trả lời:**

- Bảo mật và quyền riêng tư là hai chiều chính vì dữ liệu lương và thông tin nhân sự đã bị tải xuống bởi tài khoản bị chiếm quyền. Vận hành có thể ở mức thấp đến trung bình do cần điều tra và hỗ trợ nhân viên; khả dụng ở mức thấp vì dịch vụ vẫn hoạt động; toàn vẹn tạm thời ở mức thấp nếu chưa có dấu hiệu chỉnh sửa.
- Với tiêu chí minh họa, bảo mật/quyền riêng tư có thể ở mức 3 hoặc 4 tùy phân loại dữ liệu lương, phạm vi người bị ảnh hưởng, khả năng phát tán và nghĩa vụ áp dụng. Cần giải thích căn cứ, không chọn điểm chỉ dựa vào số lượng 120.
- Nếu lấy mức cao nhất, điểm tổng thể theo ví dụ có thể là 4 khi dữ liệu được xác định là nhạy cảm và hậu quả đáp ứng tiêu chí mức 4. Nếu chưa đủ dữ liệu, ghi điểm sơ bộ hoặc khoảng điểm theo quy trình.
- Bằng chứng gồm nhật ký tải xuống và đăng nhập, danh mục trường dữ liệu, phân loại dữ liệu nhân sự, danh tính và vị trí truy cập, thời gian quyền bị lạm dụng, bằng chứng phát tán bên ngoài, hợp đồng và tư vấn pháp chế/tuân thủ.
- Điểm có thể thay đổi nếu phát hiện thêm dữ liệu nhạy cảm, nhiều người bị ảnh hưởng hơn, dữ liệu được phát tán, có nghĩa vụ thông báo, có bằng chứng chỉnh sửa hoặc kiểm soát đã giới hạn được phạm vi hậu quả.

Không thể kết luận nghĩa vụ thông báo hoặc chế tài chỉ từ mô tả bài tập. Cần đối chiếu quy định và hợp đồng áp dụng, loại dữ liệu, vai trò của tổ chức và kết quả điều tra với bộ phận chuyên môn có thẩm quyền.

## 16. Kết nối thang impact với chu trình đánh giá rủi ro

Thang impact cung cấp ngôn ngữ chung để đánh giá hậu quả. Kết quả được kết hợp với likelihood, khẩu vị và giới hạn rủi ro để xác định mức ưu tiên; từ đó tổ chức lựa chọn xử lý, phân công chủ sở hữu, theo dõi rủi ro còn lại và xem xét lại khi có bằng chứng mới.

```text
Mô tả kịch bản rủi ro
          ↓
Xác định hậu quả và mục tiêu bị ảnh hưởng
          ↓
Chấm impact theo từng chiều
          ↓
Tổng hợp impact theo quy tắc đã phê duyệt
          ↓
Kết hợp với likelihood
          ↓
Xác định mức rủi ro và so sánh với appetite
          ↓
Xử lý → Theo dõi → Rà soát lại
```

Một thang điểm impact có chất lượng giúp các đơn vị đánh giá hậu quả theo cùng một cách, làm rõ lý do ưu tiên và tạo bằng chứng cho quyết định. Thang điểm cần được hiệu chỉnh theo bối cảnh tổ chức, gắn với dữ liệu và quản lý phiên bản để luôn hỗ trợ đúng mục tiêu quản trị rủi ro an toàn thông tin.
