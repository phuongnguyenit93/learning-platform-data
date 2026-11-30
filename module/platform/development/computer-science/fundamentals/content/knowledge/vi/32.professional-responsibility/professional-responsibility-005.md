# Bản quyền, giấy phép phần mềm và trách nhiệm khi tái sử dụng

Một lập trình viên tìm thấy thư viện giải thuật trên GitHub. Mã nguồn được công khai, có thể tải về và chạy ngay. Liệu lập trình viên có thể chép đoạn mã đó vào sản phẩm của công ty, sửa lại, đóng gói và bán cho khách hàng? **Không thể kết luận chỉ dựa trên việc mã được công khai.** Cần biết ai nắm quyền đối với mã, chủ sở hữu cho phép những hành vi nào, điều kiện của giấy phép là gì và phần mềm sẽ được sử dụng hay phân phối theo cách nào.

Trong công việc phát triển phần mềm, **tái sử dụng** giúp tiết kiệm thời gian và tránh viết lại những thành phần đã có. Nhưng tái sử dụng có trách nhiệm đòi hỏi hiểu đồng thời **quyền tác giả**, **giấy phép**, **sự tương thích giữa các thành phần**, **nguồn gốc tài sản**, **an toàn phần mềm** và **cách lưu bằng chứng tuân thủ**. Những vấn đề này liên quan trực tiếp đến tư duy tính toán, cấu trúc dữ liệu, thuật toán, cơ sở dữ liệu, hệ điều hành và mạng máy tính.

Bài học thuộc chương **Trách nhiệm nghề nghiệp** của nền tảng Khoa học máy tính. Nội dung mang tính giáo dục và trình bày các nguyên tắc chung; quyền và nghĩa vụ cụ thể có thể phụ thuộc vào pháp luật áp dụng, hợp đồng, phiên bản giấy phép và cách kết hợp phần mềm.

**Sau bài học, bạn có thể:**

- Phân biệt quyền tác giả, quyền sở hữu, giấy phép sử dụng và các quyền liên quan.
- Hiểu ý nghĩa thực hành của giấy phép permissive, copyleft, giấy phép độc quyền và trường hợp không có giấy phép.
- Nhận diện nghĩa vụ thường gặp khi sao chép, sửa đổi, phân phối hoặc cung cấp dịch vụ qua mạng.
- Đánh giá rủi ro từ thư viện phụ thuộc trực tiếp và gián tiếp, mã sao chép, tài liệu, hình ảnh và dữ liệu.
- Thiết lập quy trình kiểm tra nguồn gốc, giấy phép, bảo mật và lưu thông tin phục vụ kiểm toán.

## 1. Quyền tác giả bảo vệ điều gì trong phần mềm?

### 1.1. Mã nguồn được bảo hộ không có nghĩa là không được dùng

Trong nhiều hệ thống pháp luật, mã nguồn và cách thể hiện cụ thể của chương trình máy tính có thể được bảo hộ theo quyền tác giả. Quyền tác giả thường phát sinh khi tác phẩm được tạo ra và đáp ứng điều kiện bảo hộ, không phụ thuộc vào việc tác giả có gắn dòng thông báo bản quyền lên từng tệp hay không. Các chi tiết về chủ sở hữu, đăng ký, ngoại lệ và thời hạn bảo hộ thay đổi theo từng quốc gia.

Cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Tác giả** | Người trực tiếp tạo ra một phần tác phẩm, theo quy định pháp luật liên quan | Lập trình viên viết thuật toán sắp xếp dưới dạng mã cụ thể |
| **Chủ sở hữu quyền** | Cá nhân/tổ chức nắm các quyền tài sản hoặc quyền liên quan, có thể khác tác giả | Công ty sở hữu mã được tạo theo hợp đồng phù hợp |
| **Quyền tác giả** | Hệ thống quyền đối với tác phẩm được bảo hộ | Quyền sao chép, phân phối, chuyển thể trong phạm vi luật áp dụng |
| **Giấy phép (license)** | Sự cho phép thực hiện một số hành vi có điều kiện | Cho phép sửa và phân phối mã nếu giữ thông báo giấy phép |
| **Hợp đồng** | Thỏa thuận có thể quy định thêm quyền và nghĩa vụ giữa các bên | Thỏa thuận cấp phép thương mại hoặc hợp đồng làm việc |

Một phần mềm có thể được bảo hộ quyền tác giả **và vẫn được cấp phép mở**. Giấy phép mã nguồn mở dựa vào quyền của chủ sở hữu để trao cho người nhận một số quyền sử dụng, sửa đổi và phân phối với những điều kiện nhất định. Vì vậy, “có bản quyền” và “mã nguồn mở” không đối lập.

### 1.2. Ý tưởng, thuật toán và cách thể hiện

Hãy xem yêu cầu: “Tìm đường đi ngắn nhất trong đồ thị có trọng số không âm”. Ý tưởng về bài toán và nguyên lý của thuật toán Dijkstra khác với **mã nguồn cụ thể** do một người viết, cách tổ chức tài liệu và những phần thể hiện sáng tạo khác.

Thông thường, quyền tác giả bảo vệ **cách thể hiện**, không độc quyền mọi ý tưởng toán học hay nguyên lý thuật toán. Tuy nhiên, việc triển khai một ý tưởng vẫn có thể đặt ra những vấn đề khác, như **sáng chế/patent**, bí mật kinh doanh, hợp đồng hoặc cách sử dụng tài liệu. Không nên suy ra “thuật toán là kiến thức phổ biến” đồng nghĩa với việc mọi đoạn mã triển khai thuật toán đều có thể sao chép nguyên văn.

Ví dụ trong công việc:

- Tự viết một cài đặt mới dựa trên mô tả thuật toán và kiến thức học được có rủi ro về **sao chép biểu đạt** khác với việc chép lại một tệp mã có tác giả.
- Việc đổi tên biến, định dạng lại tệp hoặc xóa dòng copyright **không tự làm biến mất** quyền của tác giả đối với phần mã đã sao chép.
- Một API, cấu trúc dữ liệu hay giao thức có thể mang nhiều yếu tố kỹ thuật và pháp lý khác nhau; đừng mặc định mọi hình thức tái tạo đều có cùng câu trả lời pháp lý.

### 1.3. Những quyền khác không được đồng nhất với copyright

| Loại quyền hoặc nghĩa vụ | Liên quan đến | Cần kiểm tra riêng |
|---|---|---|
| **Quyền tác giả** | Mã nguồn, tài liệu, hình ảnh và những tác phẩm được bảo hộ | Điều kiện sao chép, sửa đổi, phân phối |
| **Sáng chế/patent** | Giải pháp kỹ thuật đủ điều kiện trong phạm vi pháp luật liên quan | Giấy phép có cấp quyền sử dụng sáng chế không; có rủi ro khi khai thác không |
| **Nhãn hiệu/trademark** | Tên thương mại, logo, dấu hiệu nhận diện | Có được dùng thương hiệu để quảng bá hoặc ngụ ý được chứng thực không |
| **Bí mật kinh doanh** | Thông tin chưa công khai được bảo vệ theo điều kiện luật và nghĩa vụ bảo mật | Mã có được tiết lộ hoặc lấy đúng thẩm quyền không |
| **Hợp đồng và dữ liệu cá nhân** | Cam kết với khách hàng, nhà cung cấp, người dùng | Có giới hạn việc xử lý hoặc chuyển dữ liệu không |

Một giấy phép mã nguồn mở thường **không** trao quyền tùy ý sử dụng nhãn hiệu của dự án; một giấy phép sử dụng phần mềm cũng **không** tự hợp pháp hóa việc đưa dữ liệu cá nhân vào hệ thống. Trách nhiệm nghề nghiệp bắt đầu bằng việc xác định đúng đối tượng và quyền đang xét.

## 2. Mã công khai, mã nguồn mở và mã không có giấy phép

Có ba tình huống thường bị nhầm:

1. **Mã nguồn công khai (source-available):** ai đó có thể xem mã. Quyền sao chép, sửa đổi, phân phối vẫn do giấy phép hoặc quy định pháp luật quyết định.
2. **Phần mềm mã nguồn mở (open source):** có giấy phép đáp ứng các tiêu chí mã nguồn mở, cho phép sử dụng, nghiên cứu, sửa đổi và phân phối theo các điều kiện tương ứng. Một giấy phép giới hạn “chỉ dùng phi thương mại” nhìn chung không phải giấy phép mã nguồn mở theo định nghĩa Open Source Initiative.
3. **Không tìm thấy giấy phép:** không có nghĩa mặc nhiên thuộc phạm vi công cộng (*public domain*), cũng không đồng nghĩa được tự do sao chép. Cần tìm thêm thông tin quyền, hỏi chủ sở hữu hoặc chọn tài nguyên khác có quyền rõ ràng.

Ví dụ, một repository có nút **Download ZIP** và `README.md` hướng dẫn chạy ứng dụng. Hai điều này chứng minh người dùng có thể truy cập mã, **không** thay cho văn bản cấp phép. Tương tự, dòng `"license": "MIT"` trong metadata là một manh mối quan trọng, nhưng khi kiểm tra nghiêm túc vẫn nên đối chiếu với tệp `LICENSE`, phần mã cụ thể, thư viện kèm theo và phiên bản sử dụng.

**Public domain** là trường hợp tác phẩm không còn hoặc không thuộc một số quyền độc quyền liên quan theo quy định áp dụng. `CC0-1.0` là công cụ pháp lý nhằm từ bỏ quyền tới phạm vi tối đa có thể và cấp phép dự phòng ở những nơi việc từ bỏ toàn bộ quyền không có hiệu lực. Không nên đồng nhất CC0 với việc mọi quyền khác (ví dụ nhãn hiệu, quyền riêng tư, bằng sáng chế) đều được giải quyết.

## 3. Các nhóm giấy phép phần mềm phổ biến

Giấy phép thường được phân loại theo điều kiện duy trì quyền khi phần mềm được sửa đổi, kết hợp và phân phối. Cần xem **đúng văn bản và phiên bản**, bởi các giấy phép mang tên gần giống có thể có điều kiện khác nhau.

### 3.1. Permissive: cho phép rộng, nhưng không vô điều kiện

Các giấy phép permissive thường cho phép sử dụng, sửa và phân phối dưới nhiều mô hình, kể cả phần mềm thương mại hoặc mã đóng. Đổi lại, người phân phối vẫn phải làm những việc như **giữ bản quyền và nội dung giấy phép**, tùy từng văn bản.

| Giấy phép tiêu biểu | Quyền sử dụng điển hình | Nghĩa vụ/điểm cần lưu ý |
|---|---|---|
| **MIT** (`MIT`) | Sử dụng, sao chép, sửa đổi, phân phối, cấp phép tiếp, bán bản sao theo điều kiện giấy phép | Giữ thông báo copyright và thông báo cho phép trong bản sao hoặc phần đáng kể của phần mềm |
| **BSD 3-Clause** (`BSD-3-Clause`) | Cho phép rộng, tương tự nhóm permissive | Giữ các thông báo yêu cầu; không dùng tên chủ sở hữu/người đóng góp để quảng bá hay ngụ ý chứng thực khi chưa được phép |
| **Apache License 2.0** (`Apache-2.0`) | Cho phép rộng và có điều khoản cấp phép sáng chế rõ ràng từ bên đóng góp theo phạm vi văn bản | Giữ license, thông báo phù hợp, đánh dấu tệp đã sửa khi cần; xử lý `NOTICE` nếu dự án có tệp này và trường hợp phân phối thuộc điều khoản tương ứng |

**Ví dụ:** một ứng dụng dùng thư viện `MIT` có thể vẫn là phần mềm mã đóng. Nhưng việc biên dịch thư viện vào ứng dụng và bán sản phẩm **không loại bỏ** nghĩa vụ giữ thông báo bản quyền và giấy phép thích hợp khi phân phối.

Không nên phát biểu “MIT hoàn toàn không liên quan đến patent”; văn bản MIT khác Apache-2.0 ở cách đề cập quyền sáng chế rõ ràng. Với sản phẩm có rủi ro patent quan trọng, cần đánh giá theo văn bản cụ thể và pháp luật áp dụng.

### 3.2. Copyleft: một số quyền đi kèm điều kiện chia sẻ tương ứng

Copyleft cho phép sử dụng và sửa đổi nhưng đặt điều kiện đối với việc **phân phối những phần mềm/phần sửa đổi thuộc phạm vi được giấy phép điều chỉnh**. Mục tiêu thường là bảo đảm những người nhận tiếp tục có các quyền đối với phần mã được bảo vệ.

| Giấy phép | Phạm vi điều kiện đáng chú ý | Điều cần phân biệt |
|---|---|---|
| **MPL 2.0** (`MPL-2.0`) | Copyleft chủ yếu ở **cấp tệp** chứa mã được bảo vệ | Khi phân phối phần mềm kết hợp, cần xét nghĩa vụ công bố nguồn của các tệp covered và quyền đối với các tệp khác |
| **LGPL 3.0** (`LGPL-3.0-only` hoặc `LGPL-3.0-or-later`) | Điều khoản copyleft liên quan đến thư viện, sửa thư viện và cách kết hợp/liên kết | Một số cách kết hợp phần mềm độc quyền được cho phép khi đáp ứng điều kiện, trong đó có yêu cầu liên quan đến sửa hoặc thay thế thư viện ở trường hợp áp dụng |
| **GPL 3.0** (`GPL-3.0-only` hoặc `GPL-3.0-or-later`) | Copyleft mạnh khi phân phối một tác phẩm kết hợp thuộc phạm vi GPL | Trách nhiệm cung cấp mã nguồn tương ứng và cấp phép theo GPL có thể phát sinh khi *convey* phần mềm được GPL điều chỉnh |
| **AGPL 3.0** (`AGPL-3.0-only` hoặc `AGPL-3.0-or-later`) | Tương tự copyleft mạnh, kèm yêu cầu quan trọng với **phiên bản AGPL đã sửa đổi** mà người dùng tương tác từ xa qua mạng | Không chỉ nhìn việc giao tệp cài đặt; phải xét điều khoản về tương tác qua mạng và phạm vi tác phẩm được bảo vệ |

Cách diễn đạt “chỉ cần dùng một dòng GPL thì toàn bộ công ty phải công khai mã” là **không chính xác**. Nghĩa vụ tùy vào việc có sao chép hay kết hợp thành tác phẩm thuộc phạm vi giấy phép hay không, hình thức phân phối, phiên bản giấy phép, ngoại lệ, và các yếu tố pháp lý cụ thể. Ngược lại, tự tuyên bố “chỉ gọi qua API” hoặc “chỉ liên kết động” cũng **không tự chứng minh** rằng mọi nghĩa vụ copyleft đã biến mất. Cần xem kiến trúc, điều khoản và cách cung cấp thực tế.

### 3.3. Phần mềm độc quyền, cấp phép kép và ngoại lệ

**Giấy phép độc quyền/proprietary** thường quy định riêng số người dùng, máy cài đặt, thời hạn, tính năng, hình thức phân phối hoặc quyền sửa đổi. Điều khoản có thể cho phép miễn phí một số cách dùng nhưng vẫn không phải mã nguồn mở.

**Cấp phép kép (dual licensing)** cho phép người nhận lựa chọn một trong hai giấy phép nếu chủ sở hữu thực sự đã cấp quyền như vậy. Một dự án có thể cung cấp GPL và giấy phép thương mại riêng; nếu muốn sử dụng theo điều kiện thương mại, phải có quyền hoặc hợp đồng phù hợp.

**Ngoại lệ (license exception)** có thể thay đổi nghĩa vụ mặc định đối với trường hợp nhất định, ví dụ ngoại lệ liên kết hoặc *Classpath exception*. Không thể suy nghĩa vụ từ nhãn “GPL” nếu bỏ qua phiên bản cụ thể, hậu tố `-only`/`-or-later`, điều khoản ngoại lệ và những tệp được cấp phép khác nhau.

### 3.4. Tài liệu, hình ảnh, phông chữ và dữ liệu có giấy phép riêng

Một repository có thể chứa mã dưới MIT nhưng hình ảnh dưới giấy phép Creative Commons, phông chữ dưới `OFL-1.1`, tập dữ liệu dưới thỏa thuận khác và tên thương mại được bảo hộ riêng.

**Creative Commons** thường dùng cho tác phẩm như văn bản, ảnh và nội dung sáng tạo khác; Creative Commons khuyến nghị tránh dùng các giấy phép CC thông dụng như CC BY hoặc CC BY-SA để cấp phép **phần mềm** vì chúng không được thiết kế cho các vấn đề đặc thù của phần mềm. Với mã nguồn, nên ưu tiên những giấy phép chuyên dụng phù hợp.

Tập dữ liệu cũng cần kiểm tra **quyền thu thập và sử dụng**, dữ liệu cá nhân, hạn chế theo hợp đồng, nguồn gốc nhãn và quyền đối với các thành phần bên trong. Một tập dữ liệu tải được từ Internet không tự động cho phép dùng để huấn luyện sản phẩm thương mại.

## 4. Khi nào nghĩa vụ giấy phép phát sinh?

Muốn hiểu trách nhiệm, phải phân biệt **hành vi thực tế** mà nhóm phát triển sẽ làm.

| Hoạt động | Ví dụ | Vấn đề cần kiểm tra |
|---|---|---|
| **Xem hoặc đánh giá mã** | Đọc repository để hiểu thuật toán | Điều khoản truy cập và nguồn hợp pháp; xem mã không tự cấp quyền sao chép để sử dụng lại |
| **Dùng nội bộ** | Chạy thư viện trên máy phát triển hoặc máy chủ nội bộ | Các quyền sử dụng và nghĩa vụ có thể tồn tại; nhiều nghĩa vụ công bố nguồn ở một số giấy phép gắn với việc phân phối |
| **Sửa mã** | Thay đổi hàm xử lý trong thư viện | Chủ sở hữu cho phép sửa không; tệp sửa có phải ghi chú; có nghĩa vụ cấp phép khi phân phối không |
| **Phân phối phần mềm** | Gửi ứng dụng desktop, thiết bị, thư viện, container image cho khách hàng | Thông báo, license, mã nguồn tương ứng, quyền nhận và phân phối tiếp tùy giấy phép |
| **Cung cấp dịch vụ qua mạng** | Chạy backend trên máy chủ để khách tương tác | Phân biệt việc dùng nội bộ với phân phối; lưu ý điều khoản tương tác qua mạng của AGPL khi áp dụng |
| **Đưa mã tới trình duyệt** | Gửi JavaScript bundle từ server xuống máy người dùng | Mã thực sự được truyền cho bên nhận; cần đánh giá nghĩa vụ phân phối phù hợp |
| **Cung cấp SDK/API client** | Phát hành package cho đối tác tích hợp | Kiểm tra license của SDK và các thành phần được đóng gói |

Một số điểm quan trọng:

- Việc phần mềm **được bán lấy tiền** không làm mất tính chất mã nguồn mở; nhiều giấy phép mở cho phép hoạt động thương mại.
- “Chỉ chạy phần mềm GPL trên máy chủ và người dùng gọi qua API” có thể khác việc gửi phần mềm GPL cho họ. Nhưng khi xét AGPL, không thể bỏ qua điều khoản mạng đối với phiên bản được sửa đổi.
- Tải một Docker image chứa thành phần của bên thứ ba để **giao cho khách hàng** không giống việc chỉ chạy container trên hạ tầng của mình. Image có thể chứa mã và gói phụ thuộc cần kiểm tra.
- Với phần mềm GPL/LGPL/AGPL, nghĩa vụ không chỉ phụ thuộc đường biên “tĩnh/động”, mà có thể phụ thuộc tác phẩm kết hợp, quyền của người nhận, ngoại lệ và phạm vi luật áp dụng.

**Nguyên tắc:** xác định chính xác *ai nhận cái gì, dưới dạng nào, ở thời điểm nào và có quyền làm gì tiếp theo*. Sau đó mới xác định nghĩa vụ. Không đưa ra kết luận pháp lý chỉ dựa trên một tên giấy phép hay một sơ đồ kiến trúc đơn giản.

## 5. Hiểu sự tương thích giấy phép

Một chương trình thường không được viết bằng một thư viện duy nhất. Có phần mã do nhóm tạo, thư viện mã nguồn mở, code generator, runtime, gói của hệ điều hành và các nội dung bên ngoài.

**Tương thích giấy phép** nghĩa là có thể đồng thời đáp ứng các điều khoản áp dụng cho hình thức kết hợp và phân phối đã chọn. Tương thích **không đồng nghĩa** tất cả thành phần phải đổi thành cùng một giấy phép.

### 5.1. Một số tình huống để suy luận

| Kết hợp/hoạt động | Cách đánh giá ban đầu |
|---|---|
| Ứng dụng mã đóng dùng thư viện MIT và phân phối | Thường có thể thực hiện nếu tuân thủ điều kiện MIT, gồm thông báo thích hợp |
| Dự án GPL nhận mã MIT | Thường có thể kết hợp theo điều kiện phù hợp; vẫn phải giữ thông báo và quyền đối với phần MIT |
| Sản phẩm độc quyền tích hợp mã GPL rồi phân phối | Có nguy cơ mâu thuẫn nếu cách kết hợp tạo tác phẩm thuộc nghĩa vụ GPL; cần xem ngoại lệ, phương án khác hoặc giấy phép thương mại |
| Ứng dụng dùng thư viện LGPL | Có thể có cách kết hợp phù hợp, nhưng phải đáp ứng các điều kiện liên quan đến thư viện và khả năng sửa/thay thế khi áp dụng |
| Dịch vụ dùng mã AGPL đã sửa đổi để người dùng tương tác qua mạng | Cần đánh giá nghĩa vụ cung cấp mã nguồn của phiên bản được sửa đổi theo điều khoản AGPL |
| Hình ảnh CC BY xuất hiện trong ứng dụng | Cần tuân thủ yêu cầu ghi công và điều khoản riêng của hình ảnh; giấy phép mã của ứng dụng không tự bao phủ ảnh |
| Thư viện hoàn toàn không có thông tin giấy phép | Chưa đủ căn cứ để coi là có quyền tái sử dụng trong sản phẩm |

Các hàng trên là **định hướng phân tích**, không thay thế việc kiểm tra văn bản giấy phép và cách kết hợp thực tế.

### 5.2. Phân biệt “mã tôi viết” với “mã tôi có quyền phân phối”

Giả sử nhóm tự viết `app.py` nhưng sao chép thư viện `helper.py` từ một nguồn không rõ quyền. Nhóm có thể sở hữu quyền đối với những phần tự sáng tạo, nhưng điều đó không tự giải quyết quyền phân phối phần đã sao chép.

Tương tự, **thay đổi mã nguồn** không tự khiến toàn bộ phần được sử dụng lại trở thành tài sản độc quyền của người sửa. Quyền đối với phần sửa và phần gốc có thể thuộc những chủ thể khác nhau, tùy giấy phép và pháp luật.

**Cấp phép dự án** còn phụ thuộc quyền của người đóng góp. Nếu có nhiều người ngoài tổ chức tham gia, cần có cơ chế xác minh họ được phép đóng góp mã và dự án có quyền phân phối phần đó theo giấy phép đã công bố. Một số dự án sử dụng thỏa thuận đóng góp (`CLA`) hoặc xác nhận nguồn gốc đóng góp (`DCO`); hai cơ chế này có mục đích và tác dụng pháp lý khác nhau, không thể thay thế cho việc đọc giấy phép.

## 6. Tái sử dụng thư viện phụ thuộc: cây phụ thuộc cũng là một bài toán trách nhiệm

Một ứng dụng web có thể khai báo chỉ ba gói chính nhưng trình quản lý gói tải thêm hàng chục hoặc hàng trăm gói **gián tiếp (transitive dependencies)**.

~~~mermaid
flowchart TD
    A[Ứng dụng đặt hàng] --> B[Thư viện giao diện]
    A --> C[Thư viện xử lý dữ liệu]
    B --> D[Thư viện biểu tượng]
    B --> E[Thư viện định dạng]
    C --> E
    C --> F[Thư viện đọc tệp]
~~~

Nếu chỉ kiểm tra `B` và `C`, nhóm sẽ bỏ sót `D`, `E` và `F`. Một gói dùng chung có thể xuất hiện từ nhiều nhánh. Việc kiểm tra quyền và rủi ro cần dựa trên **cấu trúc phụ thuộc thực tế của bản dựng hoặc bản phát hành**.

### 6.1. Duyệt đồ thị phụ thuộc

Có thể biểu diễn mỗi thư viện hoặc phiên bản gói như một đỉnh, quan hệ “phụ thuộc vào” là cạnh. Thuật toán DFS hoặc BFS giúp thu thập các đỉnh có thể đến từ ứng dụng gốc.

Ví dụ Python đơn giản, dữ liệu hoàn toàn **giả lập**:

~~~python
dependencies = {
    "app": ["ui", "data"],
    "ui": ["icons", "format"],
    "data": ["format", "file-reader"],
    "icons": [],
    "format": [],
    "file-reader": [],
}

def reachable_packages(root, graph):
    stack = [root]
    visited = set()

    while stack:
        package = stack.pop()
        if package in visited:
            continue
        visited.add(package)
        stack.extend(graph.get(package, []))

    return sorted(visited - {root})

print(reachable_packages("app", dependencies))
# ['data', 'file-reader', 'format', 'icons', 'ui']
~~~

Với danh sách kề, duyệt mỗi đỉnh và cạnh một lần có độ phức tạp thời gian thường là **`O(V + E)`**, trong đó `V` là số gói và `E` là số quan hệ phụ thuộc. `visited` ngăn xử lý trùng lặp và giúp tránh vòng lặp nếu đồ thị có chu trình.

**Giới hạn của ví dụ:** danh sách tên chưa nói lên phiên bản, nội dung thực sự được đóng gói, giấy phép của tệp hay quy định về phân phối. Trình quản lý gói có thể chọn phiên bản theo hệ điều hành, kiến trúc, lockfile, tính năng và thời điểm. Vì thế, kết quả cần dựa trên **các gói hiện diện trong bản dựng cụ thể**, không chỉ một danh sách lý thuyết.

### 6.2. Thông tin cần quản lý cho mỗi thành phần

Một bản kiểm kê thành phần phần mềm thường ghi lại:

| Trường | Vì sao cần |
|---|---|
| Tên và **phiên bản chính xác** | Điều khoản và mã có thể thay đổi giữa các phiên bản |
| Nguồn tải, repository và mã kiểm tra tính toàn vẹn | Kiểm chứng thành phần thực sự được đưa vào sản phẩm |
| Giấy phép hoặc **nhiều giấy phép** ở cấp thành phần/tệp | Một package có thể có mã nhúng và tài sản theo license khác |
| Thành phần trực tiếp hay gián tiếp | Tìm đường phụ thuộc dẫn tới thành phần |
| Dùng lúc build, chạy trên server hay được chuyển cho khách | Nghĩa vụ phụ thuộc cách sử dụng và phân phối |
| Tệp `LICENSE`, `NOTICE` và thông tin bản quyền | Giữ bằng chứng, tạo bộ thông báo khi cần |
| Người phụ trách và quyết định phê duyệt | Truy vết trách nhiệm khi có câu hỏi hoặc thay đổi |
| Phiên bản ứng dụng/bản phát hành liên quan | Biết một nghĩa vụ ảnh hưởng những bản phát hành nào |

Một **Software Bill of Materials (SBOM)** là bản kiểm kê các thành phần phần mềm. Các định dạng như **SPDX** và **CycloneDX** có thể giúp chuẩn hóa thông tin trao đổi giữa công cụ và tổ chức. Tuy nhiên, **SBOM không tự chứng minh đã tuân thủ**: dữ liệu license có thể thiếu hoặc sai, mã tự sao chép có thể không nằm trong dependency manager, và một thành phần có thể có nhiều giấy phép ở mức tệp.

### 6.3. Nhận diện giấy phép bằng SPDX

SPDX cung cấp các định danh rõ ràng, giúp giảm nhầm lẫn giữa tên gọi giống nhau. Ví dụ:

~~~text
MIT
Apache-2.0
BSD-3-Clause
MPL-2.0
GPL-3.0-only
GPL-3.0-or-later
AGPL-3.0-only
LGPL-3.0-only
~~~

`GPL-3.0-only` và `GPL-3.0-or-later` **không giống nhau**: cách viết `or-later` thể hiện sự cho phép chọn các phiên bản sau trong phạm vi điều khoản, còn `only` giới hạn ở phiên bản được chỉ định.

Một header nguồn minh họa:

~~~python
# SPDX-FileCopyrightText: 2026 Nhóm ví dụ
# SPDX-License-Identifier: MIT

def normalize_score(value, maximum):
    if maximum <= 0:
        raise ValueError("maximum must be positive")
    return value / maximum
~~~

Dòng header trong một **tệp do nhóm tự tạo và có quyền cấp phép** có thể giúp máy móc nhận diện điều khoản. Không được tùy tiện thêm `SPDX-License-Identifier: MIT` vào mã của bên thứ ba để “đổi giấy phép”. Header cũng không thay thế các văn bản, thông báo hay nghĩa vụ khác mà giấy phép yêu cầu.

## 7. Quy trình tái sử dụng an toàn trong dự án

Một quy trình hiệu quả cần diễn ra **trước khi merge vào nhánh chính hoặc xuất bản sản phẩm**, sau đó duy trì trong vòng đời phát triển.

### Bước 1 — Xác định nhu cầu và nguồn gốc

Ghi rõ chức năng cần dùng, nguồn phát hành, tác giả hoặc đơn vị duy trì, phiên bản và mục đích sử dụng. Kiểm tra gói tải có phải từ nguồn chính thức hoặc nguồn đáng tin hay không. Không sao chép mã chỉ vì có mặt trong một đoạn trả lời trực tuyến.

### Bước 2 — Kiểm tra quyền sử dụng

Đọc `LICENSE`, `COPYING`, `NOTICE`, metadata và hướng dẫn cấp phép; kiểm tra điều khoản có bao phủ tệp, hình ảnh, mã sinh tự động và thành phần đi kèm không. Với trường hợp giấy phép mơ hồ, mâu thuẫn, không có giấy phép hoặc hợp đồng hạn chế, yêu cầu làm rõ từ chủ sở hữu hoặc người phụ trách pháp lý trước khi dùng để phân phối.

### Bước 3 — Đánh giá cách tích hợp và cách phát hành

Đặt những câu hỏi cụ thể: mã sẽ nằm trong ứng dụng desktop, SDK, thư viện, firmware, gói trình duyệt, Docker image hay backend? Ai có quyền truy cập? Nhóm có chỉnh sửa mã gốc không? Có những điều khoản copyleft hoặc điều khoản mạng liên quan không? Có thể chuyển sang thư viện khác hoặc mua giấy phép thương mại nếu cần không?

### Bước 4 — Đảm bảo thông báo và nguồn được yêu cầu

Giữ thông báo copyright, bản license, yêu cầu ghi công, tệp `NOTICE` hoặc việc cung cấp mã nguồn tương ứng **khi giấy phép cụ thể yêu cầu**. Đừng tự động gom tất cả mã thành một giấy phép duy nhất: cần giữ đúng quyền của từng thành phần.

Ví dụ một phần tệp `THIRD-PARTY-NOTICES.md`, chỉ nhằm minh họa cấu trúc:

~~~markdown
# Third-party notices

## example-format (tên giả định)
- Phiên bản: 2.4.0 (giả định)
- Nguồn: kho phát hành đã được dự án xác minh
- Giấy phép: MIT (giả định; phải đối chiếu bản gốc)
- Bản thông báo copyright: giữ nguyên từ gói gốc
- Toàn văn giấy phép: đính kèm trong hồ sơ/bản phát hành thích hợp
~~~

**Không nên** tự viết lại nội dung copyright hoặc điều khoản thay vì giữ nguyên văn bản mà chủ sở hữu đã cấp. Một tệp thông báo dạng bảng **không đủ** nếu giấy phép yêu cầu gửi kèm toàn văn license, mã nguồn tương ứng hoặc cách tiếp cận nguồn cụ thể.

### Bước 5 — Gắn kiểm tra vào quy trình kỹ thuật

Có thể thiết lập quy trình:

~~~mermaid
flowchart TD
    A[Đề xuất thư viện hoặc tài sản] --> B[Kiểm tra nguồn gốc và phiên bản]
    B --> C{Quyền và giấy phép rõ ràng?}
    C -->|Chưa| D[Hỏi chủ sở hữu, thay thế hoặc tạm dừng]
    C -->|Có| E[Phân tích cách dùng, cách phát hành và tương thích]
    E --> F{Đáp ứng được điều kiện?}
    F -->|Không| D
    F -->|Có| G[Kiểm tra bảo mật, chất lượng và dữ liệu]
    G --> H[Ghi SBOM, thông báo và quyết định]
    H --> I[Tích hợp và kiểm thử]
    I --> J[Kiểm tra bản phát hành cuối]
    J --> K[Theo dõi cập nhật và thay đổi quyền]
~~~

Đưa những bước dễ tự động hóa vào CI, chẳng hạn cảnh báo package thiếu thông tin license, thay đổi license giữa các phiên bản, gói phụ thuộc mới, hoặc các lỗ hổng bảo mật đã được công bố. **Công cụ phát hiện là tín hiệu hỗ trợ**; các trường hợp phức tạp vẫn cần con người xem điều khoản và sự phù hợp thực tế.

## 8. Những tình huống thường gặp trong nghề nghiệp

### 8.1. Sao chép đoạn trả lời trên diễn đàn

Một người thấy đoạn code giải quyết vấn đề và muốn dán vào thư viện nội bộ. Đoạn code có thể là tác phẩm được bảo hộ, và điều khoản của nơi đăng có thể áp dụng theo cách khác nhau tùy nền tảng, loại nội dung, thời điểm và đối tượng sử dụng.

Cần xác minh **nguồn gốc, giấy phép và quyền sử dụng**, đặc biệt khi đoạn code dài hoặc mang tính sáng tạo. Việc thêm link tới diễn đàn có thể là ghi nguồn, nhưng **ghi nguồn không tự thay thế giấy phép**. Có thể tự viết lại cách giải từ kiến thức và yêu cầu kỹ thuật, hoặc dùng tài liệu được cấp quyền rõ ràng.

### 8.2. Fork repository và bỏ dòng copyright

Nhóm fork một thư viện permissive, cải thiện tốc độ rồi bỏ hết header vì “phần lớn là mình sửa”. Hành động đó có thể vi phạm nghĩa vụ giữ thông báo của giấy phép gốc. Cách xử lý là giữ thông báo của các bên có quyền, ghi nhận phần sửa và cung cấp các thông tin mà giấy phép yêu cầu khi phát hành. Nếu muốn đổi giấy phép toàn bộ thư viện, phải kiểm tra quyền đối với tất cả phần mã liên quan.

### 8.3. Dùng thư viện GPL trong sản phẩm thương mại

Không thể kết luận rằng “GPL cấm bán phần mềm”: GPL cho phép phân phối thương mại theo điều kiện của nó. Vấn đề là **sản phẩm kết hợp có được phân phối theo cách đáp ứng nghĩa vụ GPL không**. Nếu mục tiêu là giữ kín mã trong một sản phẩm kết hợp mà việc phân phối sẽ bị điều khoản GPL chi phối, nhóm nên phân tích cấu trúc tích hợp, ngoại lệ hiện có, sự phù hợp của việc cung cấp nguồn và khả năng mua giấy phép khác hoặc thay thư viện.

### 8.4. Dịch vụ SaaS sửa mã AGPL

Nhóm chỉnh sửa phần mềm AGPL và đặt trên máy chủ để khách hàng tương tác từ xa. AGPL có điều khoản liên quan đến việc cung cấp mã nguồn của phiên bản đã sửa cho những người tương tác qua mạng, tùy điều kiện áp dụng. Nhóm cần đọc đúng phiên bản và chuẩn bị cơ chế cung cấp nguồn phù hợp nếu phát sinh nghĩa vụ. Chỉ vì không giao file cài đặt cho khách hàng **không đủ** để bỏ qua vấn đề.

### 8.5. Dùng ảnh, font và bộ dữ liệu từ cùng một kho

Kho giao diện ghi `LICENSE: MIT` ở thư mục gốc, nhưng font có giấy phép riêng và dữ liệu thử nghiệm được lấy từ nguồn ngoài. Nhóm phải xác minh **phạm vi áp dụng** của từng văn bản. Tên license ở root chưa chắc bao phủ ảnh, tài liệu, mẫu thử hoặc dữ liệu đi kèm. Đồng thời phải xét quyền riêng tư và quy định xử lý dữ liệu nếu có thông tin cá nhân.

### 8.6. Dùng mã do AI hỗ trợ sinh ra

Mã được đề xuất bởi công cụ AI vẫn cần **kiểm thử chức năng, bảo mật, quyền sử dụng và nguồn gốc ở mức thích hợp**. Không nên mặc định mọi đoạn mã sinh ra là duy nhất hoặc không tương đồng với mã có bản quyền. Nếu phần đầu ra có dấu hiệu sao chép nguyên một thư viện hay chứa header của dự án khác, phải kiểm tra nguồn và điều kiện trước khi đưa vào sản phẩm. Thêm vào đó, không tự ý gửi mã bí mật hoặc dữ liệu cá nhân tới công cụ bên ngoài khi chưa được phép theo chính sách và hợp đồng liên quan.

## 9. Trách nhiệm nghề nghiệp vượt ra ngoài việc “đúng license”

Một dự án có thể hoàn toàn tuân thủ giấy phép nhưng vẫn gây hại do thư viện lỗi thời, chứa lỗ hổng, xâm phạm quyền riêng tư hoặc hoạt động thiếu minh bạch.

| Trách nhiệm | Câu hỏi phải trả lời | Hành động kỹ thuật |
|---|---|---|
| **Tính hợp pháp và nguồn gốc** | Có quyền dùng và phân phối các thành phần không? | Ghi license, nguồn, phiên bản, quyền của người đóng góp |
| **An toàn bảo mật** | Thư viện có lỗ hổng, mã độc hoặc chuỗi cung ứng đáng ngờ không? | Kiểm tra chữ ký/hash, cảnh báo lỗ hổng, cập nhật và kiểm thử |
| **Chất lượng** | Mã có hoạt động đúng với dữ liệu biên, lỗi mạng, cạnh tranh luồng không? | Kiểm thử, đánh giá độ phức tạp, quan sát và xử lý lỗi |
| **Quyền riêng tư** | Dữ liệu được thu thập, chia sẻ và lưu đúng thẩm quyền không? | Tối thiểu hóa dữ liệu, quản lý truy cập, thời hạn lưu và xóa |
| **Minh bạch** | Người nhận biết quyền, giới hạn và thành phần sử dụng lại đến đâu? | Thông báo, tài liệu, SBOM, hướng dẫn truy cập nguồn khi cần |
| **Khả năng duy trì** | Có kế hoạch khi gói ngừng được bảo trì, đổi giấy phép hoặc đổi API không? | Pin phiên bản, theo dõi thay đổi, chọn thư viện thay thế |
| **Tôn trọng đóng góp** | Có giữ thông tin ghi công và điều kiện của những người tạo ra phần mềm không? | Không xóa thông báo có nghĩa vụ giữ; ghi nhận đóng góp phù hợp |

Giấy phép **không chứng minh mã an toàn**, và kết quả quét bảo mật **không chứng minh giấy phép hợp lệ**. Hai quy trình phải được đánh giá riêng và nối với quyết định kỹ thuật chung.

## 10. Liên hệ với các nền tảng khoa học máy tính

Bài toán tái sử dụng có vẻ thuộc pháp lý và đạo đức, nhưng việc thực hiện hàng ngày dựa trên nhiều kiến thức nền tảng.

| Nền tảng | Liên hệ thực tiễn |
|---|---|
| **Tư duy tính toán** | Phân rã bài toán thành thành phần, quyền, hành vi sử dụng, điều kiện và kết quả cần kiểm chứng |
| **Logic** | Biểu diễn điều kiện “nếu phân phối tác phẩm thuộc phạm vi giấy phép thì phải thực hiện nghĩa vụ tương ứng”; không đảo chiều kết luận sai |
| **Cấu trúc dữ liệu và đồ thị** | Biểu diễn dependency graph, duyệt DFS/BFS để thu thập tất cả thư viện có thể tới |
| **Thuật toán và độ phức tạp** | Kiểm kê gói, tìm thay thế, cập nhật cấu trúc phụ thuộc trong hệ thống lớn với chi phí phù hợp |
| **Biểu diễn thông tin** | Metadata giấy phép, biểu thức SPDX, hash phiên bản, chữ ký và cấu trúc SBOM |
| **Cơ sở dữ liệu** | Lưu quyền, nguồn, phiên bản, quyết định chấp thuận, thời điểm phát hành và lịch sử kiểm toán |
| **Hệ điều hành** | Các gói hệ thống, thư viện dùng chung, firmware, file nhị phân và runtime cũng có thể là thành phần bên thứ ba |
| **Mạng và kiến trúc phần mềm** | Phân biệt phân phối ứng dụng/client SDK với chạy mã trên server; xem luồng JavaScript đến trình duyệt, container/image và tương tác SaaS |

Đặc biệt, **kiến trúc ảnh hưởng nghĩa vụ**. Một phần mềm chỉ gọi API của dịch vụ ngoài có cấu trúc phân phối khác so với việc sao chép toàn bộ thư viện vào binary. Tuy vậy, không nên dùng mẹo thay đổi đường truyền hoặc tên module để khẳng định tự động tránh được mọi nghĩa vụ; cần đánh giá cấu trúc thực sự và phạm vi pháp lý tương ứng.

Một hệ thống quản lý phụ thuộc tốt cho phép truy vấn: “Bản phát hành `1.8.0` đang chứa những thành phần nào?”, “Thư viện này được đưa vào qua nhánh phụ thuộc nào?”, “License có thay đổi sau khi nâng cấp không?” và “Nếu gói này bị thu hồi hoặc có lỗ hổng, những ứng dụng nào bị ảnh hưởng?”. Đó là lý do tri thức về đồ thị, truy vấn dữ liệu và quản lý phiên bản trực tiếp hỗ trợ trách nhiệm nghề nghiệp.

## 11. Bài thực hành: lựa chọn thư viện cho một ứng dụng

Một nhóm chuẩn bị phát hành ứng dụng quản lý phòng học. Ứng dụng có **backend** chạy trên máy chủ, **frontend JavaScript** gửi tới trình duyệt và phiên bản **desktop** cung cấp cho trường học. Nhóm cân nhắc các tài sản sau (mọi tên thành phần đều giả định):

| Thành phần | Thông tin thu thập | Dự kiến dùng | Hướng xử lý |
|---|---|---|---|
| `calendar-utils` | MIT; có tệp LICENSE | Gói trong ứng dụng desktop | Kiểm tra và giữ thông báo bản quyền/license phù hợp |
| `report-engine` | Apache-2.0; có LICENSE và NOTICE | Tạo báo cáo trên server, có thể đóng gói bản desktop | Kiểm tra yêu cầu kèm license, NOTICE, dấu sửa đổi theo phạm vi phát hành |
| `legacy-parser` | GPL-3.0-only | Tích hợp trực tiếp vào desktop mã đóng | Xem phạm vi tác phẩm kết hợp và nghĩa vụ phân phối; cân nhắc phương án khác hoặc giấy phép hợp lệ |
| `attendance-api` | AGPL-3.0-only; nhóm định sửa mã | Chạy dịch vụ người dùng tương tác qua mạng | Kiểm tra điều khoản AGPL về mã sửa và nghĩa vụ cung cấp nguồn khi áp dụng |
| `classroom-icons` | CC BY 4.0 | Hiển thị trên frontend | Giữ ghi công, đường dẫn giấy phép và thông tin sửa đổi theo điều kiện |
| `sample-students.csv` | Không rõ chủ sở hữu và quyền sử dụng | Làm dữ liệu minh họa | Chưa đưa vào bản phát hành; xác minh quyền và dữ liệu cá nhân hoặc thay bằng dữ liệu giả tự tạo |

Nhóm có thể lập **hồ sơ quyết định** như sau:

~~~text
Thành phần: calendar-utils (tên giả định)
Phiên bản: 1.2.3 (giả định)
Nguồn: URL/commit/tag chính thức đã xác minh
Phạm vi: desktop distribution
Giấy phép được xác minh: MIT
Điều kiện áp dụng: giữ copyright và thông báo license
Tệp/đầu ra cần kèm: nội dung license phù hợp trong bản phát hành
Rủi ro khác: theo dõi bảo mật và tương thích runtime
Người phê duyệt: nhóm phụ trách được ủy quyền
Ngày phê duyệt: YYYY-MM-DD
Bằng chứng: vị trí bản LICENSE của đúng phiên bản
~~~

Hồ sơ này không phải hợp đồng và không thay thế giấy phép gốc. Nó giúp nhóm biết **đã xem xét điều gì** và biết **phải kiểm tra lại ở đâu** khi phiên bản hoặc cách phát hành thay đổi.

Trước khi phát hành desktop, nhóm phải kiểm tra binary/container cuối cùng để biết những thành phần nào thực sự có mặt. Trước khi phát hành frontend, nhóm xem JavaScript bundle, hình ảnh và font được gửi xuống thiết bị người dùng. Trước khi sửa dịch vụ AGPL, nhóm rà soát nghĩa vụ phù hợp với cách dùng qua mạng. Các bước này giúp trách nhiệm nghề nghiệp trở thành một phần có thể kiểm chứng của quy trình kỹ thuật.

## 12. Những ngộ nhận cần loại bỏ

| Ngộ nhận | Vì sao sai hoặc thiếu |
|---|---|
| “Có thể xem code thì có thể bán code.” | Quyền truy cập không tự cấp quyền sao chép hoặc phân phối |
| “Không có copyright notice nghĩa là không có bản quyền.” | Việc bảo hộ thường không phụ thuộc vào dòng thông báo |
| “Mã nguồn mở cấm kiếm tiền.” | Nhiều giấy phép mở cho phép bán, tư vấn và phân phối thương mại |
| “MIT nghĩa là không phải giữ thông báo gì.” | MIT có điều kiện giữ thông báo copyright và cấp phép |
| “Dùng GPL thì mọi mã trong công ty tự động phải công khai.” | Nghĩa vụ phụ thuộc phạm vi tác phẩm, cách phân phối và điều khoản cụ thể |
| “Chạy trên cloud luôn loại bỏ mọi nghĩa vụ copyleft.” | AGPL có các điều khoản liên quan đến tương tác mạng khi áp dụng |
| “Đổi tên biến, chú thích lại là hết bản quyền của người gốc.” | Việc sửa đổi bề ngoài không tự tạo ra quyền với phần đã sao chép |
| “Tệp LICENSE ở root áp dụng cho mọi ảnh và dữ liệu trong repo.” | Tài sản kèm theo có thể có quyền hoặc điều khoản riêng |
| “Dependency manager báo license MIT là đủ bằng chứng.” | Metadata có thể sai/thiếu; cần đối chiếu phiên bản, văn bản và nội dung được đóng gói |
| “Quét license đã xong thì phần mềm an toàn.” | Bảo mật, quyền riêng tư và chất lượng cần kiểm chứng riêng |

## 13. Checklist trước khi tái sử dụng hoặc phát hành

Trước khi đưa tài sản bên thứ ba vào sản phẩm, hãy trả lời đầy đủ:

1. **Nguồn gốc:** ai tạo hoặc có quyền phân phối? Nguồn tải, phiên bản, checksum và phạm vi tài sản đã được xác minh chưa?
2. **Quyền:** giấy phép có tồn tại, hợp lệ đối với tệp cụ thể và cho phép cách dùng đang dự định không? Có giấy phép kép, ngoại lệ hay điều khoản riêng không?
3. **Sự kết hợp:** phần mềm sẽ chạy nội bộ, kết hợp vào binary, gửi JavaScript, phát hành SDK, chuyển container cho khách hay phục vụ qua mạng?
4. **Nghĩa vụ:** cần giữ copyright, kèm license/NOTICE, ghi chú thay đổi, cung cấp mã nguồn tương ứng, cho phép thay thế thư viện hoặc thực hiện nghĩa vụ mạng nào không?
5. **Phụ thuộc:** đã kiểm kê cả phụ thuộc gián tiếp, tệp nhúng, ảnh, phông chữ, dữ liệu và công cụ sinh mã chưa?
6. **Chất lượng và an toàn:** có kiểm thử chức năng, kiểm tra lỗ hổng, quyền riêng tư và độ tin cậy của nguồn tải không?
7. **Bằng chứng:** đã lưu quyết định, văn bản license của đúng phiên bản, người phụ trách, SBOM và bản thông báo cho bản phát hành chưa?
8. **Theo dõi:** ai chịu trách nhiệm khi cập nhật, thay đổi license hoặc nhận yêu cầu từ chủ sở hữu quyền?

**Kết luận:** Tái sử dụng phần mềm là hoạt động kỹ thuật và cũng là một quyết định nghề nghiệp. **Bản quyền** xác định những quyền cần được tôn trọng; **giấy phép** cho biết chủ sở hữu cho phép hành vi nào và kèm những điều kiện gì; **trách nhiệm khi tái sử dụng** đòi hỏi kiểm tra nguồn gốc, nghĩa vụ, tính tương thích, an toàn và sự minh bạch trong suốt vòng đời sản phẩm. Nắm vững logic, đồ thị phụ thuộc, quy trình đánh giá và lưu vết giúp biến nguyên tắc tôn trọng quyền của người khác thành những thao tác có thể thực hiện và kiểm tra được.
