# Đào sâu nguyên nhân bằng Five Whys và sơ đồ nhân quả

> **Trọng tâm bài học:** Dùng Five Whys để đào sâu từng cơ chế và dùng sơ đồ nhân quả để giữ được các nhánh giải thích song song cho một vấn đề sản phẩm có ranh giới. **Nguyên tắc cốt lõi:** Mỗi mắt xích phải được phân biệt giữa quan sát và giả thuyết, rồi gắn với cách kiểm chứng; số lần hỏi và mũi tên trên sơ đồ không tự chứng minh quan hệ nhân quả.

## Mục tiêu học tập

- Phân biệt triệu chứng, nguyên nhân trực tiếp, yếu tố góp phần và điều kiện hệ thống.
- Dẫn dắt một chuỗi Five Whys không đổ lỗi, không ép mọi vấn đề vào đúng năm câu hỏi.
- Dựng sơ đồ nguyên nhân–kết quả, nhận diện chỗ còn thiếu bằng chứng và tránh nhầm tương quan với quan hệ nhân quả.
- Chuyển giả thuyết nguyên nhân thành kế hoạch kiểm chứng để chọn giải pháp, ưu tiên công việc và đo hiệu quả.

Một chỉ số xấu cho biết có điều cần điều tra, nhưng hiếm khi cho biết nên xây tính năng nào. Người dùng bỏ dở nhập dữ liệu có thể vì chưa thấy giá trị, thiếu dữ liệu đầu vào, gặp lỗi định dạng hoặc không biết cách khắc phục lỗi. Mỗi cơ chế đòi hỏi một cách xử lý khác nhau.

Trong quản lý sản phẩm, **Five Whys** giúp đi từ biểu hiện đến những cơ chế có thể giải thích biểu hiện đó. **Sơ đồ nhân quả** giúp nhìn các nhánh nguyên nhân, điều kiện và tác động nối tiếp nhau. Cả hai là công cụ tổ chức việc tìm hiểu, không phải bằng chứng tự thân rằng một nguyên nhân đã được xác nhận.

## 1. Bắt đầu bằng một vấn đề có ranh giới

Trước khi hỏi “Tại sao?”, hãy xác định **ai đang gặp điều gì, ở bước nào, trong điều kiện nào và chịu hậu quả gì**. Không dùng một giải pháp mong muốn làm đề bài.

| Cách nêu | Điểm yếu hoặc giá trị |
|---|---|
| “Cần làm lại màn hình nhập dữ liệu.” | Đã chọn giải pháp trước khi xác định vấn đề. |
| “Người dùng không chịu hoàn thành thiết lập.” | Đổ lỗi và gom nhiều hành vi khác nhau vào một nhận xét. |
| “Trong nhóm cửa hàng mới đã gặp lỗi ở lần gửi tệp nhập danh mục đầu tiên, nhiều tài khoản chưa có danh mục sử dụng được trong 24 giờ kể từ đăng ký.” | Xác định nhóm, bước và kết quả; vẫn cần bổ sung số liệu và phạm vi quan sát. |

Một mẫu phát biểu có thể dùng:

> Trong [phạm vi và khoảng thời gian], [nhóm người dùng] gặp [hiện tượng quan sát được] khi [thực hiện công việc], dẫn đến [hậu quả]. Bằng chứng hiện có là [nguồn dữ liệu]; những điều chưa biết là [khoảng trống].

Ranh giới tốt giúp tránh ba sai lệch:

1. **Đổi đối tượng giữa chừng:** từ người nhập tệp bị lỗi sang mọi người đăng ký.
2. **Đổi kết quả giữa chừng:** từ có danh mục sử dụng được sang chỉ nhấn nút gửi tệp.
3. **Đổi khoảng thời gian giữa chừng:** lấy hành vi trong một phiên để giải thích kết quả sau một tháng.

Trước khi phân tích nguyên nhân, cũng cần kiểm tra vấn đề có thật không: sự kiện có bị mất, định nghĩa chỉ số có đổi, dữ liệu có trễ hoặc nhóm người dùng có thay đổi không? Lỗi đo lường là một giả thuyết cần kiểm tra, không phải lý do để phủ nhận trải nghiệm người dùng.

## 2. Bốn tầng cần phân biệt

| Tầng | Ý nghĩa | Ví dụ trong luồng nhập danh mục |
|---|---|---|
| Triệu chứng | Kết quả nhìn thấy nhưng chưa giải thích được | Tài khoản chưa có danh mục sau lần nhập đầu bị lỗi. |
| Nguyên nhân trực tiếp | Cơ chế gần với kết quả đang xét | Người dùng không xác định được ô cần sửa nên không gửi lại. |
| Yếu tố góp phần | Làm kết quả dễ xảy ra hơn, thường kết hợp với điều kiện khác | Tệp có nhiều dòng; người dùng ít quen bảng tính; hướng dẫn dùng thuật ngữ khó hiểu. |
| Điều kiện hệ thống | Cách tổ chức sản phẩm hoặc quy trình khiến cơ chế có thể lặp lại | Tiêu chí nghiệm thu chưa bao gồm khả năng tự phục hồi sau lỗi. |

Các tầng này phụ thuộc vào câu hỏi. “Tệp sai định dạng” có thể là nguyên nhân trực tiếp của việc kiểm tra dữ liệu thất bại, nhưng chưa giải thích được vì sao người dùng không sửa được tệp. Ngược lại, “thiếu tiêu chí nghiệm thu” chưa đủ để giải thích cụ thể lỗi nào làm người dùng mắc kẹt.

Không nhất thiết tồn tại một “nguyên nhân gốc” duy nhất. IHI lưu ý có thể có nhiều nguyên nhân và những người nhìn thấy các phần khác nhau của hệ thống có thể trả lời khác nhau. [IHI: 5 Whys](https://www.ihi.org/library/tools/5-whys-finding-root-cause). Cùng một kết quả có thể đến từ nhiều con đường; một điều kiện chỉ gây vấn đề khi kết hợp với điều kiện khác. Mục tiêu thực tế là tìm **cơ chế có bằng chứng và điểm can thiệp có ích**, không phải tìm câu cuối cùng nghe sâu sắc nhất.

## 3. Five Whys: hỏi theo cơ chế, không theo số đếm

Five Whys là cách lặp lại câu hỏi “Vì sao điều này xảy ra?” để làm rõ các mắt xích phía sau một hiện tượng. Tên gọi gợi ý đào sâu, không quy định phải có đúng năm câu trả lời. [ASQ: Five Whys and Five Hows](https://asq.org/quality-resources/five-whys).

### 3.1. Chuẩn bị bằng chứng trước cuộc thảo luận

Thu thập dữ liệu đủ để hiểu hành vi trong phạm vi đã chọn:

- Phễu sự kiện và định nghĩa từng sự kiện.
- Mã lỗi, trạng thái tác vụ, lịch sử gửi lại đã được xử lý phù hợp về quyền riêng tư.
- Quan sát thao tác và lời kể của người dùng về lần gần nhất họ gặp vấn đề.
- Nội dung hướng dẫn, thông báo và điều kiện thiết bị có liên quan.
- Tiêu chí nghiệm thu, quyết định thiết kế và ràng buộc vận hành của luồng đó.

Chỉ thu thập thông tin cần cho câu hỏi. Khi cần xem tệp hoặc phiên thao tác chứa dữ liệu nhạy cảm, ưu tiên dữ liệu giả lập, bản che thông tin và quyền truy cập tối thiểu. Không biến việc phân tích nguyên nhân thành lý do sao chép mọi dữ liệu của khách hàng.

### 3.2. Dẫn dắt từng mắt xích

Với mỗi câu trả lời, hỏi thêm:

- Đây là quan sát, lời giải thích của một người hay giả thuyết của nhóm?
- Nó tác động tới kết quả qua bước trung gian nào?
- Bằng chứng nào hỗ trợ? Có trường hợp tương tự mà kết quả không xảy ra không?
- Có nhánh giải thích khác cũng phù hợp với dữ liệu không?

Ví dụ, thay vì dừng ở “người dùng không hiểu”, hãy hỏi “Họ cần hiểu thông tin nào để làm bước tiếp theo? Thông tin đó hiện xuất hiện ở đâu? Có quan sát nào cho thấy họ đã hoặc chưa tìm được nó?”.

Hãy cho phép chuỗi phân nhánh. Nếu ba nhóm người dừng lại vì ba lý do khác nhau, giữ ba nhánh và chọn nhánh đáng kiểm chứng trước. Không ghép ba câu chuyện thành một chuỗi tuyến tính để có đủ năm dòng.

### 3.3. Tránh câu hỏi dẫn dắt và đổ lỗi

| Không nên hỏi | Nên hỏi |
|---|---|
| “Có phải bạn bỏ cuộc vì thông báo quá tệ?” | “Sau khi thấy thông báo này, bạn đã làm gì tiếp theo?” |
| “Vì sao người dùng không đọc hướng dẫn?” | “Ở bước đó, người dùng nhìn thấy thông tin gì và đang cần quyết định gì?” |
| “Ai quên thiết kế phần xử lý lỗi?” | “Quyết định và tiêu chí nào khiến trạng thái lỗi chưa được xử lý đầy đủ?” |
| “Tại sao đội kỹ thuật làm sai?” | “Hợp đồng dữ liệu, kiểm thử và cách truyền thông lỗi hiện hoạt động ra sao?” |

Không đổ lỗi không có nghĩa là bỏ qua trách nhiệm. Nhóm vẫn cần người phụ trách hành động sửa đổi, nhưng không dùng tên người làm nguyên nhân thay cho cơ chế.

### 3.4. Khi nào nên dừng?

Có thể tạm dừng chuỗi khi:

- Đã mô tả được một cơ chế cụ thể, trong phạm vi rõ ràng, có cách kiểm chứng.
- Đã tìm được điểm can thiệp khả thi và hiểu tác dụng dự kiến của nó.
- Câu hỏi tiếp theo vượt khỏi dữ liệu hoặc quyền ảnh hưởng hiện tại; phần chưa biết được ghi thành câu hỏi điều tra.
- Các câu trả lời bắt đầu lặp lại hoặc trở thành những khái quát khó kiểm chứng như “văn hóa chưa tốt”.

Nếu câu trả lời tiếp theo chỉ là phỏng đoán, hãy ghi “chưa biết” thay vì điền một nguyên nhân cho đủ chuỗi. Dừng để lấy bằng chứng tốt hơn là đào sâu bằng tưởng tượng.

## 4. Sản phẩm mẫu: hồ sơ điều tra khả năng phục hồi khi nhập danh mục

**Toàn bộ số liệu và sản phẩm trong ví dụ này là giả định để học, không phải kết quả nghiên cứu thực tế.**

Một sản phẩm quản lý bán hàng cho phép cửa hàng mới nhập danh mục qua tệp CSV. Giá trị người dùng cần là có danh mục đúng để bắt đầu sử dụng, không phải chỉ tải tệp lên thành công.

Nhóm theo dõi 100 tài khoản cửa hàng mới, mỗi tài khoản được quan sát đủ 24 giờ kể từ lúc đăng ký. Phễu được định nghĩa theo tài khoản duy nhất:

| Bước/kết quả | Số tài khoản | Cách hiểu |
|---|---:|---|
| Đăng ký mới | 100 | Mẫu ban đầu. |
| Mở luồng nhập tệp | 80 | Có 20 tài khoản chưa mở luồng. |
| Gửi tệp lần đầu | 52 | Có 28 tài khoản mở nhưng chưa gửi. |
| Lần gửi đầu thành công | 32 | Có danh mục sử dụng được từ lần gửi đầu. |
| Lần gửi đầu bị lỗi | 20 | Đây là nhóm được chọn để điều tra khả năng phục hồi. |
| Trong nhóm bị lỗi, gửi lại thành công trong cửa sổ quan sát | 4 | Không cộng thêm vào số 52 tài khoản gửi lần đầu. |
| Tổng có danh mục sử dụng được trong 24 giờ | 36 | Bằng 32 thành công ngay cộng 4 phục hồi thành công. |

Trong mô hình ví dụ, không có đường tạo danh mục khác và không có tác vụ còn chờ xử lý sau cửa sổ quan sát. Vì vậy, 64 tài khoản chưa hoàn thành được chia thành 20 chưa mở, 28 mở nhưng chưa gửi, và 16 gửi lỗi nhưng chưa phục hồi thành công. Trong thực tế, phải kiểm tra các đường đi khác và thời gian xử lý trước khi dùng cách phân rã này.

**Phạm vi điều tra được chọn:** 16 tài khoản chưa có danh mục trong 24 giờ kể từ đăng ký, dù đã gửi tệp và nhận lỗi ở lần gửi đầu. Phân tích nhánh này không tự giải thích được 48 tài khoản chưa gửi tệp.

### 4.1. Một chuỗi Five Whys có ghi mức độ chắc chắn

Nhóm phỏng vấn có quan sát lại thao tác với 8 trong 16 tài khoản chưa phục hồi. Sáu người trong nhóm được phỏng vấn nói rằng họ không biết dòng hoặc ô nào cần sửa. Nhóm đồng thời kiểm tra giao diện và thấy thông báo “Tệp không hợp lệ” không chỉ vị trí lỗi.

| Mắt xích | Câu hỏi và câu trả lời tạm thời | Tình trạng bằng chứng |
|---|---|---|
| 1 | Vì sao một số tài khoản chưa gửi lại thành công? Có người không xác định được phần cần sửa nên dừng hoặc tìm hỗ trợ. | Có quan sát/lời kể ở mẫu nhỏ; chưa biết mức phổ biến trong toàn bộ 16 tài khoản. |
| 2 | Vì sao họ không xác định được phần cần sửa? Thông báo không nêu dòng, cột và giá trị mong đợi. | Giao diện xác nhận thiếu thông tin; tác động lên khả năng phục hồi vẫn là giả thuyết cần kiểm chứng. |
| 3 | Vì sao giao diện không nêu vị trí? Trong luồng hiện tại, giao diện chỉ nhận mã lỗi chung thay vì chi tiết lỗi theo dòng. | Cần xác minh bằng hợp đồng và phản hồi thực tế của luồng; nếu đúng, đây là cơ chế kỹ thuật có thể kiểm tra. |
| 4 | Vì sao hợp đồng chỉ có lỗi chung? Đặc tả ban đầu tập trung vào chấp nhận/từ chối tệp, chưa mô tả nhu cầu tự sửa lỗi. | Chỉ kết luận sau khi đối chiếu đặc tả và trao đổi với người tham gia quyết định. |
| 5 | Vì sao nhu cầu tự sửa chưa được đưa vào? Có thể tiêu chí nghiệm thu chỉ đo đường thành công, không đo phục hồi sau thất bại. | Giả thuyết về quy trình; chưa được xác nhận chỉ từ dữ liệu phễu. |

Hai dòng cuối không trở thành sự thật chỉ vì chúng nối được thành câu chuyện hợp lý. Nếu chưa đọc được đặc tả hoặc chưa kiểm tra được quyết định, giữ nguyên nhãn giả thuyết và giao việc xác minh.

Chuỗi này cũng không chứng minh “mọi lỗi nhập tệp đều do thông báo”. Tệp không thể sửa trên điện thoại, thiếu dữ liệu nguồn, kết nối gián đoạn hoặc người dùng không còn nhu cầu vẫn có thể là những nhánh khác.

### 4.2. Điều có thể và chưa thể kết luận

**Có thể nói:** thông báo hiện thiếu chỉ dẫn cụ thể; trong mẫu phỏng vấn, nhiều người mô tả khó khăn tìm chỗ cần sửa. Đây là cơ sở để ưu tiên kiểm chứng khả năng phục hồi sau lỗi.

**Chưa thể nói:** 75% toàn bộ người dùng bỏ dở vì thông báo. Con số 6/8 đến từ mẫu có chủ đích trong nhóm chưa phục hồi, không đại diện cho toàn bộ người đăng ký và không tự chứng minh nguyên nhân.

**Chưa thể hứa:** sửa thông báo sẽ làm tỷ lệ hoàn thành tăng từ 36% lên 52%. Trong phễu đơn giản này, 16 điểm phần trăm chỉ là trần số học nếu toàn bộ 16 tài khoản chưa phục hồi đều được cứu và mọi thứ khác giữ nguyên. Chưa có bằng chứng rằng một thay đổi sẽ đạt mức đó, hoặc rằng thông báo là trở ngại chính của cả 16 tài khoản.

### 4.3. Đầu ra hoàn chỉnh: phiếu quyết định và tiêu chí kiểm chứng

Dưới đây là sản phẩm bàn giao của PM trong chính tình huống giả định trên. Chuỗi đầu-cuối là: chốt phạm vi từ phễu → ghi trạng thái bằng chứng trong Five Whys → chọn mắt xích cần kiểm chứng → bàn giao quy tắc cho nguyên mẫu → dùng kết quả để cập nhật quyết định. Đây là **quyết định điều tra**, chưa phải kết quả thử nghiệm hay cam kết tăng trưởng.

| Trường của phiếu | Nội dung đã điền |
|---|---|
| Vấn đề | Trong 20 tài khoản gửi lỗi lần đầu, có 16 tài khoản chưa có danh mục sử dụng được trong 24 giờ kể từ đăng ký; cần tìm trở ngại phục hồi của nhánh này. |
| Bằng chứng đầu vào | Phễu 100 tài khoản đã quan sát đủ cửa sổ; 4/20 phục hồi; 6/8 người được phỏng vấn trong nhóm chưa phục hồi nói khó tìm chỗ sửa; giao diện đang chỉ báo “Tệp không hợp lệ”. Các dữ kiện đều thuộc ví dụ giả định ở mục 4. |
| Giả thuyết ưu tiên | Thiếu vị trí lỗi và cách sửa làm tăng công tìm lỗi, từ đó góp phần khiến người gặp lỗi không hoàn thành. Chưa gán nguyên nhân này cho toàn bộ 16 tài khoản. |
| Lời giải thích thay thế | Người dùng biết lỗi nhưng thiết bị không thuận tiện để chỉnh bảng tính; hoặc đã không còn nhu cầu tiếp tục. Chưa nhánh nào được xác nhận từ dữ liệu hiện có. |
| Bước xác minh trước nguyên mẫu | Kỹ sư kiểm tra phản hồi lỗi bằng tệp giả lập: có vị trí dòng/cột tin cậy hay chỉ mã lỗi chung? Nhà nghiên cứu kiểm tra người dùng hiện có xác định đúng chỗ sai không. |
| Phạm vi nguyên mẫu | Dùng tệp giả lập, thay chỉ dẫn sau lỗi; giữ nguyên quy tắc hợp lệ và bước nhập đúng. Không đồng thời đổi mẫu CSV hoặc thêm đường nhập tay. |
| Tín hiệu cần quan sát | Người tham gia tự chỉ đúng ô lỗi, sửa đúng và hoàn thành mà không được chỉ chỗ; ghi cả ca bỏ dở, số lần gửi lại và thời gian, không chỉ ghi người thành công. |
| Điều kiện xem xét lại | Nếu người dùng đã hiểu và sửa đúng mà vẫn dừng do không có công cụ chỉnh tệp, chuyển ưu tiên sang nhánh thiết bị; nếu chỉ dẫn mới vẫn không giúp tìm lỗi, sửa hoặc bỏ phương án chỉ dẫn đó. |
| Phân công và mốc xem lại | PM giữ phạm vi và quyết định; kỹ sư xác minh lỗi; nhà nghiên cứu tổ chức quan sát; phân tích dữ liệu rà định nghĩa sự kiện. Xem lại sau khi hoàn tất cả kiểm tra phản hồi lỗi và các phiên quan sát đã lên kế hoạch, trước khi duyệt đầu tư luồng mới. |
| Quyết định hiện tại | Cho phép chuẩn bị phép thử cơ chế nhỏ, chưa duyệt xây lại toàn bộ luồng. Chỉ cân nhắc thử nghiệm trên sản phẩm thật sau khi kiểm tra cơ chế và chất lượng dữ liệu đạt yêu cầu. |

**Bảng quy tắc bàn giao cho nguyên mẫu:** áp dụng cho lỗi định dạng, không tự nới điều kiện dữ liệu hợp lệ.

| Điều kiện quan sát được | Hành vi cần có | Bằng chứng nghiệm thu |
|---|---|---|
| Có dòng/cột lỗi đã được xác minh | Chỉ đúng vị trí, giải thích giá trị cần nhập bằng ngôn ngữ quen thuộc, giữ đường gửi lại sau sửa. | Người tham gia chỉ đúng ô trên tệp giả lập và sửa thành giá trị hợp lệ mà không cần người điều phối chỉ chỗ. |
| Chỉ có mã lỗi chung, chưa biết vị trí | Nói rõ chưa xác định vị trí; cung cấp cách đối chiếu mẫu và đường hỗ trợ phù hợp, không tạo số dòng/cột giả. | Nguyên mẫu không bịa vị trí; kỹ sư ghi đây là khoảng trống cần xử lý trước khi thử chỉ dẫn theo dòng/cột. |
| Tệp đã sửa nhưng vẫn không hợp lệ | Hiển thị lỗi hiện tại và cho sửa tiếp; không báo đã nhập thành công, không ghi dữ liệu chưa hợp lệ. | Ca kiểm thử sai vẫn bị chặn; dữ liệu cũ không bị ghi đè sai. |
| Người dùng chưa thể chỉnh tệp trên thiết bị hiện tại | Cho biết họ có thể quay lại bằng thiết bị phù hợp và cách liên hệ hỗ trợ; ghi nhận nhánh trở ngại này riêng. | Không coi việc đã đọc thông báo là phục hồi; trạng thái hoàn thành chỉ đổi khi có danh mục dùng được. |

Tiêu chí **Given–When–Then** dùng để kiểm tra đầu ra này:

- **AC1:** Cho một tệp giả lập bị lỗi ở vị trí đã xác minh, khi người dùng xem chỉ dẫn và sửa đúng rồi gửi lại, thì danh mục hợp lệ được tạo và tài khoản được tính thành công đúng một lần. Thành công chỉ được tính trong chỉ số 24 giờ nếu thực sự xảy ra trong cửa sổ đó.
- **AC2:** Cho phản hồi không có vị trí lỗi, khi hiển thị hướng dẫn, thì không có dòng/cột tự suy đoán và tài khoản vẫn chưa được tính hoàn thành. Điều này giữ ranh giới giữa thiếu bằng chứng và thông tin đã biết.
- **AC3:** Cho tệp đã sửa nhưng còn lỗi, khi gửi lại, thì không có danh mục sai được chấp nhận; người dùng nhận được trạng thái chưa hoàn thành và có bước tiếp theo. Tăng tỷ lệ phục hồi không được đánh đổi tính đúng đắn dữ liệu.

### 4.4. Vì sao thiết kế như vậy và xử lý biên ra sao?

1. **Tách nhóm bị lỗi khỏi toàn phễu:** mẫu số 20 giúp đo phục hồi đúng nhánh; vẫn theo dõi 36/100 ở toàn luồng để không hứa tác động rộng hơn bằng chứng. Sáu lời kể là dấu hiệu cần điều tra, không phải tỷ lệ nguyên nhân của 100 tài khoản.
2. **Chỉ thay một mắt xích trong nguyên mẫu:** giữ mẫu CSV và quy tắc kiểm tra giúp quan sát xem chỉ dẫn có cải thiện khả năng tìm và sửa lỗi hay không. Đây là lựa chọn học về cơ chế, chưa phải chứng minh tác động trên sản phẩm thật.
3. **Ràng buộc độ tin cậy của vị trí lỗi:** chỉ dẫn chi tiết chỉ hữu ích nếu dòng/cột đúng. Khi máy chủ chưa trả thông tin đó, phải ghi nhận khoảng trống thay vì xây giao diện khiến người dùng sửa nhầm.
4. **Đặt tiêu chí bảo vệ trước khi duyệt:** giữ chặn dữ liệu sai và kiểm tra trùng để tránh tối ưu “thành công” bằng cách bỏ qua lỗi. Quy tắc ghi nhận theo tài khoản bảo vệ phép đo khỏi số lần gửi lại tăng lên.

**Trường hợp biên:** tài khoản gặp lỗi ở giờ thứ 23 sau đăng ký và có danh mục ở giờ thứ 25. Trong ví dụ, tài khoản đó vẫn thuộc nhóm chưa hoàn thành trong 24 giờ dù đã phục hồi sau đó. Ghi riêng phục hồi muộn để học về cơ chế; không đổi cửa sổ thành 24 giờ từ lúc gặp lỗi sau khi đã xem kết quả. Nếu muốn dùng cửa sổ mới cho thử nghiệm tiếp theo, phải chốt trước và không so trực tiếp với 4/20 của cửa sổ cũ.

## 5. Từ một chuỗi sang sơ đồ nhiều nhánh

Five Whys hữu ích để đi sâu, nhưng dễ bỏ qua nguyên nhân song song. Có hai cách biểu diễn thường dùng, với mục đích khác nhau.

### 5.1. Sơ đồ xương cá: lập bản đồ nguyên nhân ứng viên

Sơ đồ xương cá đặt kết quả cần giải thích ở “đầu cá”, các nhóm yếu tố ở các nhánh. Công cụ giúp sắp xếp những nguyên nhân có thể có thành nhóm để điều tra. [ASQ: Fishbone Diagram](https://asq.org/quality-resources/fishbone). Với sản phẩm số, không cần ép theo một bộ nhãn cố định. Có thể dùng:

| Nhánh | Câu hỏi gợi mở cho ví dụ nhập danh mục |
|---|---|
| Nhu cầu và bối cảnh | Người dùng đã có danh mục nguồn chưa? Họ đang thử sản phẩm hay cần bắt đầu bán ngay? |
| Dữ liệu đầu vào | Định dạng ngày, dấu thập phân, mã hàng và cột bắt buộc có rõ không? |
| Giao diện và nội dung | Có xem trước, chỉ ra vị trí lỗi và hướng dẫn sửa bằng ngôn ngữ quen thuộc không? |
| Hệ thống và tích hợp | Có tác vụ chậm, lỗi mạng, giới hạn tệp hoặc sai khác giữa kiểm tra phía giao diện và máy chủ không? |
| Quy trình và hỗ trợ | Người dùng có biết tìm hỗ trợ ở đâu? Đội hỗ trợ có đủ thông tin để giúp họ không? |
| Đo lường | “Thành công” có nghĩa là nhận tệp hay danh mục thực sự đã dùng được? |

Các nhánh là **danh sách ứng viên để điều tra**, không phải nguyên nhân đã được chứng minh. Không cần điền đầy mọi nhánh cho đẹp. Một nhánh không liên quan nên được bỏ hoặc ghi rõ chưa có dấu hiệu.

### 5.2. Sơ đồ mũi tên: làm rõ cơ chế và quan hệ trung gian

Một sơ đồ nhân quả dùng các nút cho biến hoặc trạng thái và các mũi tên cho quan hệ tác động được đề xuất. Hướng mũi tên cần diễn đạt được một câu như: “Khi yếu tố A thay đổi, thông qua cơ chế nào nó có thể làm B thay đổi?”.

Sơ đồ dưới đây là **mô hình giả thuyết**, không phải kết luận nhân quả:

```mermaid
flowchart LR
    A[Quy tắc định dạng khó hiểu] --> B[Tệp không đạt kiểm tra]
    B --> C[Cần sửa tệp để tiếp tục]
    D[Thông báo thiếu vị trí và cách sửa] --> E[Khó xác định phần cần sửa]
    C --> E
    E --> F[Tốn công sửa và gửi lại]
    F --> G[Chưa có danh mục trong 24 giờ]
    H[Khó sửa bảng tính trên thiết bị đang dùng] --> F
    I[Chưa có dữ liệu nguồn sẵn sàng] --> J[Chưa gửi tệp lần đầu]
    J --> G
```

Nhánh “chưa có dữ liệu nguồn” giúp giữ bức tranh toàn luồng, nhưng nằm ngoài nhánh phục hồi đã chọn để kiểm chứng trước. Không dùng nó để giải thích thay cho dữ liệu của nhóm đã gửi tệp.

Trong sơ đồ này, việc nhận lỗi tạo ra nhu cầu sửa; thông báo thiếu thông tin làm việc sửa khó hơn. Hai điều kiện kết hợp mới tạo ra cơ chế đang xét. Một mũi tên đơn giản không thể hiện đầy đủ mức độ tương tác đó, nên cần ghi chú bên cạnh khi sử dụng sơ đồ trong quyết định.

### 5.3. Quy tắc vẽ để sơ đồ có ích

1. **Nút đủ cụ thể:** “Không nêu dòng bị lỗi” rõ hơn “UX kém”.
2. **Cùng một nghĩa cho mỗi nút:** không để “thành công” lúc là tải lên, lúc là dùng được danh mục.
3. **Mỗi mũi tên có cơ chế và bằng chứng cần tìm:** nếu không giải thích được, đánh dấu là còn suy đoán.
4. **Giữ đúng thứ tự thời gian:** yếu tố xuất hiện sau kết quả không thể giải thích kết quả trước đó theo cùng một hướng thời gian.
5. **Không dùng độ đậm hoặc số mũi tên thay cho mức ảnh hưởng:** cần dữ liệu riêng để ước lượng tác động.
6. **Giới hạn sơ đồ theo câu hỏi:** giữ các nút liên quan đến quyết định; chuyển chi tiết khác vào danh sách câu hỏi chưa biết.

Nếu có vòng phản hồi, chẳng hạn lỗi làm tăng yêu cầu hỗ trợ, hỗ trợ chậm làm người dùng khó phục hồi rồi tạo thêm yêu cầu, hãy mô tả qua các thời điểm khác nhau. Không gọi một sơ đồ có vòng là đồ thị có hướng không chu trình. Với mục tiêu thảo luận, chỉ cần ghi rõ vòng phản hồi; với phân tích nhân quả chính thức, cần mô hình phù hợp và giả định rõ ràng hơn.

## 6. Không nhầm tương quan với nguyên nhân

Một ví dụ dễ mắc: người từng liên hệ hỗ trợ có tỷ lệ hoàn thành thấp hơn. Không thể từ đó kết luận “liên hệ hỗ trợ làm giảm hoàn thành” và đề xuất giấu nút hỗ trợ.

Có thể **độ phức tạp của tệp** vừa làm tăng nhu cầu liên hệ hỗ trợ, vừa làm giảm khả năng nhập thành công. Đây là một yếu tố gây nhiễu cho cách đọc đơn giản giữa liên hệ hỗ trợ và kết quả.

```mermaid
flowchart LR
    X[Độ phức tạp của tệp] --> S[Liên hệ hỗ trợ]
    X --> Y[Khó hoàn thành nhập danh mục]
    S --> R[Nhận hướng dẫn phù hợp]
    R --> Z[Có thể phục hồi thành công]
```

Mũi tên hỗ trợ → hướng dẫn → phục hồi cũng mới là giả thuyết trong ví dụ. Sơ đồ giúp nhìn thấy một lời giải thích thay thế mà bảng tỷ lệ đơn giản đã bỏ qua.

Một số bẫy khác:

- **Nhân quả ngược:** không phải đọc hướng dẫn làm người dùng chậm; người gặp khó khăn mới phải đọc nhiều hướng dẫn.
- **Chọn mẫu lệch:** chỉ hỏi người đã gửi yêu cầu hỗ trợ sẽ bỏ sót người bỏ đi mà không nói gì.
- **Nhầm trung gian với nguyên nhân độc lập:** “tốn thời gian sửa” có thể là bước trung gian giữa thông báo khó hiểu và bỏ dở, không phải một vấn đề tách rời cần cộng thêm tác động.
- **Yếu tố đồng thời thay đổi:** nhóm vừa đổi thông báo, mẫu CSV và kênh thu hút khách hàng thì không thể gán mọi thay đổi kết quả cho thông báo.
- **Lấy lời kể làm bằng chứng duy nhất:** người dùng có thể mô tả chính xác khó khăn của họ nhưng không biết toàn bộ cơ chế hệ thống. Cần đối chiếu với thao tác và dữ liệu.

Phân nhóm hoặc điều chỉnh thống kê có thể giúp phân tích, nhưng không tự loại hết yếu tố gây nhiễu chưa được đo. Không tùy tiện đưa mọi biến vào mô hình chỉ vì chúng có sẵn.

## 7. Chuyển sơ đồ thành kế hoạch kiểm chứng

Sau buổi phân tích, đầu ra hữu ích không phải “đã tìm ra gốc rễ”, mà là một danh sách giả thuyết có thể làm đúng hoặc làm sai.

Mẫu giả thuyết:

> Với [nhóm/điều kiện], [yếu tố] góp phần gây [kết quả] qua [cơ chế]. Nếu đúng, khi [can thiệp hoặc quan sát], ta kỳ vọng thấy [tín hiệu]. Bằng chứng khiến ta xem xét lại là [tín hiệu ngược].

Áp dụng cho ví dụ:

> Với người gặp lỗi định dạng ở lần nhập đầu, thông báo không chỉ vị trí và cách sửa làm tăng công sức tìm lỗi, khiến một phần người dùng không gửi lại thành công. Nếu đúng, phiên bản chỉ dẫn rõ hơn phải giúp họ tìm đúng lỗi và sửa được, không chỉ khiến họ nhấn thử lại nhiều lần.

### 7.1. Kiểm tra mắt xích trước khi đầu tư lớn

| Câu hỏi | Cách kiểm tra | Điều có thể học được | Giới hạn |
|---|---|---|---|
| Thông báo thực tế có thiếu thông tin không? | Kiểm tra các trạng thái lỗi đại diện và phản hồi dữ liệu tương ứng. | Xác nhận điều kiện kỹ thuật/giao diện có tồn tại. | Chưa biết tác động lên hành vi. |
| Người dùng có tìm được lỗi nhờ chỉ dẫn mới không? | Quan sát thử nguyên mẫu với tệp giả lập có lỗi, không gợi ý chỗ sửa. | Kiểm tra cơ chế hiểu và sửa lỗi. | Môi trường thử có thể dễ hơn tác vụ thực tế. |
| Khó khăn có phổ biến trong nhóm mục tiêu không? | Bổ sung sự kiện phân loại lỗi, theo dõi gửi lại và nghiên cứu nhiều kiểu tệp/thiết bị. | Ước lượng phạm vi vấn đề tốt hơn. | Dữ liệu quan sát vẫn có yếu tố gây nhiễu. |
| Thay đổi có cải thiện kết quả sản phẩm không? | Thử nghiệm có đối chứng ngẫu nhiên nếu khả thi, hoặc thiết kế so sánh phù hợp với giới hạn được nêu rõ. | Ước lượng tác động của phiên bản trong điều kiện thử. | Cần đủ mẫu, đủ thời gian và tránh nhiễu giữa nhóm. |

Không cần bắt đầu ngay bằng thử nghiệm lớn. Nếu nguyên mẫu vẫn không giúp người dùng tìm đúng lỗi, hãy sửa cơ chế trước. Nếu quy mô mẫu nhỏ, dùng nghiên cứu định tính để giảm bất định nhưng không tuyên bố đã đo được mức tăng trưởng đáng tin cậy.

### 7.2. Xác định chỉ số trước khi triển khai

Trong ví dụ, nên tách ba loại:

- **Chỉ số kết quả theo nhánh trong ví dụ:** tỷ lệ tài khoản phục hồi thành công trong 24 giờ kể từ đăng ký ở nhóm gặp lỗi nhập lần đầu; tử số và mẫu số đều theo tài khoản, không theo số lần bấm. Nếu chọn cửa sổ riêng tính từ lúc gặp lỗi cho lần đo tiếp theo, phải định nghĩa lại và không so trực tiếp với số liệu dùng cửa sổ cũ.
- **Chỉ số cơ chế:** khả năng chỉ đúng chỗ sai, số lần gửi lại trước thành công, thời gian từ nhận lỗi đến có danh mục. Thời gian cần được đọc cùng tỷ lệ bỏ dở, không chỉ tính trên người thành công rồi kết luận mọi người đều nhanh hơn.
- **Chỉ số bảo vệ:** danh mục sai nhưng bị chấp nhận, lỗi trùng dữ liệu do gửi lại, tải hỗ trợ và thời gian xử lý hệ thống. Không đánh đổi tính đúng đắn dữ liệu để tăng tỷ lệ “thành công”.

Tỷ lệ có danh mục trong 24 giờ của toàn bộ tài khoản mới vẫn là kết quả chung cần theo dõi. Một thay đổi giúp nhánh phục hồi nhưng có thể chưa đủ lớn để tạo dịch chuyển rõ ở toàn phễu.

Trong thử nghiệm chỉ đổi thông báo sau khi lỗi đã xảy ra, có thể phân nhóm tại thời điểm nhận lỗi và đo trên những tài khoản đủ điều kiện đó. Nếu thay đổi cả mẫu tệp trước khi gửi, can thiệp có thể làm thay đổi ai bị lỗi. Khi ấy, chỉ so sánh người còn bị lỗi giữa hai phiên bản sẽ tạo ra hai nhóm khác nhau; cần xác định lại đơn vị phân nhóm và kết quả chính từ trước can thiệp.

Chốt trước cửa sổ quan sát, điều kiện tham gia, cách xử lý dữ liệu thiếu và mức cải thiện có ý nghĩa với quyết định. Không dừng thử ngay khi thấy một ngày có số đẹp hoặc đổi chỉ số chính sau khi xem kết quả.

## 8. Từ nguyên nhân đến ưu tiên sản phẩm

Ngay cả khi hiểu đúng một nguyên nhân, nhóm vẫn cần lựa chọn cách can thiệp. Không tự động chọn giải pháp gần nguyên nhân sâu nhất hoặc giải pháp có nhiều tính năng nhất.

| Phương án | Cơ chế nhắm đến | Câu hỏi trước khi ưu tiên |
|---|---|---|
| Chỉ rõ dòng/cột lỗi và ví dụ sửa | Giảm công tìm và sửa lỗi | Máy chủ có trả được chi tiết tin cậy không? Người dùng có hiểu cách diễn đạt không? |
| Xem trước và ánh xạ cột trước khi nhập | Ngăn một phần lỗi trước khi gửi | Có làm luồng dài hơn với người đang dùng tệp đúng không? |
| Hỗ trợ nhập một danh mục nhỏ bằng tay | Tạo đường đạt giá trị khác khi chưa có tệp phù hợp | Nhóm nào cần đường này? Có làm tăng nhập trùng hoặc công duy trì không? |
| Bắt mọi người xem khóa hướng dẫn dài | Tăng kiến thức trước khi làm | Có bằng chứng thiếu kiến thức là trở ngại chính không, hay đang chuyển gánh nặng cho người dùng? |

Ưu tiên dựa trên phạm vi bị ảnh hưởng, mức đau, độ chắc của cơ chế, hiệu quả kỳ vọng, chi phí và rủi ro. Khi bằng chứng còn yếu, công việc ưu tiên có thể là bổ sung quan sát hoặc thử nguyên mẫu, chưa phải đưa một tính năng lớn lên lộ trình.

Phân biệt hai lớp hành động:

1. **Can thiệp trải nghiệm:** giúp người dùng hoàn thành công việc hiện tại, chẳng hạn sửa thông báo và luồng gửi lại.
2. **Can thiệp hệ thống:** giảm khả năng tái diễn, chẳng hạn thêm tiêu chí phục hồi sau lỗi vào đặc tả, kiểm thử và theo dõi sau ra mắt.

Chỉ sửa quy trình sẽ không tự cứu người dùng đang mắc kẹt. Chỉ vá giao diện có thể bỏ lại cơ chế khiến lỗi tương tự xuất hiện ở luồng khác. Hai lớp có thể bổ trợ nhau, nhưng mỗi lớp cần mục tiêu và người phụ trách riêng.

Khi ra mắt, triển khai theo phạm vi phù hợp, theo dõi chất lượng dữ liệu và khả năng quay lại phiên bản trước nếu xuất hiện lỗi. Sau đó cập nhật sơ đồ bằng kết quả: giữ giả thuyết được hỗ trợ, sửa hoặc bỏ giả thuyết không còn phù hợp. Một thay đổi không tạo hiệu quả chưa chắc bác bỏ toàn bộ cơ chế; cũng có thể cách triển khai không thực sự thay đổi yếu tố dự định. Cần kiểm tra cả mức độ can thiệp đã đến được người dùng.

## 9. Tổ chức một buổi phân tích ngắn nhưng có đầu ra

Có thể dành khoảng 45–60 phút cho một vấn đề đã có dữ liệu ban đầu. Đây là khung tham khảo, không phải yêu cầu phải làm đủ trong một buổi.

1. **Chốt câu hỏi:** thống nhất nhóm người dùng, bước bị ảnh hưởng, kết quả và khoảng thời gian.
2. **Tách sự thật khỏi suy đoán:** đặt dữ liệu quan sát ở một vùng, giả thuyết ở vùng khác.
3. **Đi sâu một nhánh bằng Five Whys:** người điều phối hỏi về cơ chế, ghi rõ “chưa biết” khi cần.
4. **Mở rộng thành sơ đồ:** thêm nguyên nhân song song, điều kiện và lời giải thích thay thế.
5. **Chọn bất định quyết định nhất:** ưu tiên kiểm tra mắt xích mà nếu sai sẽ làm đổi quyết định đầu tư.
6. **Giao việc tiếp theo:** chốt bằng chứng cần tìm, người phụ trách, thời điểm xem lại và điều kiện quyết định.

Thành phần có thể gồm PM, người nghiên cứu hoặc thiết kế, kỹ sư, phân tích dữ liệu và hỗ trợ khách hàng tùy vấn đề. Không cần mời đông nếu vai trò không có dữ liệu liên quan. PM giữ câu hỏi và quyết định sản phẩm; chuyên môn khác giúp tránh suy đoán thay cho cơ chế thực tế.

Một biên bản tối thiểu nên giữ được:

```text
Vấn đề và phạm vi:
Kết quả người dùng cần đạt:
Các quan sát đã xác nhận, nguồn và thời điểm:
Chuỗi Five Whys / sơ đồ giả thuyết:
Mắt xích chưa có bằng chứng:
Lời giải thích thay thế:
Kiểm tra tiếp theo và dấu hiệu bác bỏ:
Người phụ trách, thời điểm xem lại:
Quyết định hiện tại và điều kiện đổi quyết định:
```

Ghi lại nguồn và thời điểm giúp nhóm biết một kết luận chỉ còn đúng với phiên bản hay nhóm người dùng nào. Một sơ đồ cũ không tự trở thành chân lý cho các đợt ra mắt sau.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Hỏi năm lần rồi tuyên bố tìm được nguyên nhân gốc | Tạo cảm giác chắc chắn giả tạo | Gắn bằng chứng với từng mắt xích; dừng ở phần chưa biết. |
| Câu trả lời nào cũng dẫn đến tính năng đã muốn làm | Hợp thức hóa giải pháp có sẵn | Bắt buộc nêu ít nhất một lời giải thích thay thế và dấu hiệu bác bỏ. |
| Chọn một ca rất nổi bật làm đại diện | Ưu tiên sai phạm vi | Đặt ca đó vào dữ liệu nhóm; phân biệt mức nghiêm trọng với mức phổ biến. |
| Dừng ở “do người dùng”, “do kỹ thuật” | Không có cơ chế để hành động | Mô tả điều kiện, thông tin và hành vi cụ thể. |
| Vẽ sơ đồ quá nhiều nút | Không biết nên kiểm tra gì trước | Quay lại câu hỏi quyết định và chọn vài đường tác động quan trọng. |
| Cộng tác động của các nhánh chồng lấn | Phóng đại lợi ích kỳ vọng | Kiểm tra cùng một người có nằm trong nhiều nhánh hay không. |
| Chỉ đo số lần gửi lại | Có thể khuyến khích thử đi thử lại mà không thành công | Đo kết quả sử dụng được và chất lượng dữ liệu. |
| Chờ hiểu mọi nguyên nhân mới xử lý | Trì hoãn giảm đau cho người dùng | Thử can thiệp nhỏ, có thể đảo ngược và có đo lường; tiếp tục điều tra song song. |

## Bài thực hành

Các bài dưới đây độc lập, dùng số liệu giả định và tăng dần từ khoanh phạm vi đến thiết kế phép kiểm chứng. Không cần dùng đáp án bài trước để giải bài sau.

1. **Khoanh phạm vi vấn đề.** Đầu vào: 20 tài khoản gửi tệp lần đầu bị lỗi; 4 tài khoản trong số đó có danh mục dùng được trong 24 giờ kể từ đăng ký, 16 chưa có. Nhóm đang muốn “làm lại màn hình nhập”. Đầu ra: viết một phát biểu vấn đề gồm nhóm, hiện tượng, mốc thời gian; nêu một điều chưa biết. Không chọn sẵn giải pháp hoặc quy lỗi cho người dùng.
2. **Phân rã phễu.** Đầu vào: 100 tài khoản đã được quan sát đủ 24 giờ kể từ đăng ký; 80 mở luồng, 52 gửi lần đầu, 32 thành công ngay, 20 lỗi lần đầu và 4 trong nhóm lỗi phục hồi trong cửa sổ đó. Không có đường tạo danh mục khác hoặc tác vụ còn chờ. Đầu ra: tính số chưa hoàn thành ở từng nhánh, tỷ lệ phục hồi và tỷ lệ hoàn thành chung; kiểm tra tổng không đếm trùng.
3. **Hỏi sâu nhưng có thể bác bỏ.** Đầu vào: giao diện chỉ báo “Tệp không hợp lệ”; 6/8 người được phỏng vấn có chủ đích trong nhóm chưa phục hồi nói khó tìm ô sai. Đầu ra: viết ba câu hỏi không dẫn dắt, gồm ít nhất một câu có thể làm yếu giả thuyết “thiếu chỉ dẫn làm khó sửa”; viết thêm một câu giải thích vì sao 6/8 không phải tỷ lệ nguyên nhân của mọi tài khoản mới.
4. **Xử lý ngoại lệ về thời gian và thông tin.** Đầu vào: tài khoản A nhận lỗi ở giờ 23, hoàn thành ở giờ 25 sau đăng ký; tài khoản B nhận mã lỗi chung không có vị trí; cửa sổ chính đã chốt là 24 giờ từ đăng ký. Đầu ra: một bảng hai hàng nêu trạng thái đo lường hoặc cách hiển thị cần giữ, hành vi sai cần tránh và lý do. Không tự tạo vị trí lỗi cho B hoặc đổi cửa sổ cho A.
5. **Dựng sơ đồ có lời giải thích thay thế.** Đầu vào: biết thông báo thiếu vị trí và 16 tài khoản lỗi lần đầu chưa có danh mục sau cửa sổ quan sát; chưa biết vai trò của thiết bị và độ phức tạp tệp. Đầu ra: vẽ sơ đồ ít nhất 5 nút với hai nhánh giải thích, ghi rõ quan sát/giả thuyết, và chọn một mũi tên kèm bằng chứng cần tìm. Không dùng số mũi tên để kết luận mức ảnh hưởng.
6. **Thiết kế phép thử cơ chế.** Đầu vào: nhóm muốn thử chỉ dẫn dòng/cột trên tệp giả lập; vị trí lỗi đã được xác minh, quy tắc hợp lệ không thay đổi; chưa có kết quả thử. Đầu ra: lập kế hoạch ngắn gồm người tham gia, tác vụ, một kết quả chính, một chỉ số bảo vệ, dấu hiệu phải xem xét lại giả thuyết và quyết định tiếp theo. Phân biệt kết quả nguyên mẫu với tác động khi ra mắt.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Phạm vi:** “Trong nhóm 20 tài khoản gặp lỗi ở lần gửi tệp đầu, 16 chưa có danh mục sử dụng được trong 24 giờ kể từ đăng ký. Cần điều tra điều gì ngăn họ sửa và gửi lại thành công.” Chưa biết tỷ trọng từng trở ngại phục hồi. Phát biểu này giữ đúng nhóm và cửa sổ, chưa suy diễn nguyên nhân hoặc đưa giải pháp làm đề bài.
2. **Phân rã:** chưa mở = 100 − 80 = 20; mở chưa gửi = 80 − 52 = 28; lỗi chưa phục hồi = 20 − 4 = 16; tổng chưa hoàn thành = 20 + 28 + 16 = 64. Phục hồi = 4/20 = 20%; hoàn thành chung = (32 + 4)/100 = 36%. Tổng 64 + 36 = 100, và 4 là nhóm con của 20 bị lỗi nên không cộng thêm vào 52 lượt tài khoản gửi đầu.
3. **Câu hỏi kiểm chứng:** “Sau khi thấy thông báo, bạn đã làm gì?”; “Bạn dựa vào đâu để xác định phần cần sửa?”; “Nếu đã xác định và sửa đúng, điều gì còn ngăn bạn hoàn thành?”. Câu cuối tìm nhánh có thể làm yếu giải thích chỉ dựa vào thông báo. **Giới hạn 6/8:** mẫu nhỏ, chọn có chủ đích trong nhóm chưa phục hồi; lời kể không đại diện toàn bộ người đăng ký và không tự chứng minh nhân quả. Vì vậy không thể kết luận 75% mọi tài khoản bỏ dở do thông báo.
4. **Hai trường hợp:**

   | Tài khoản | Cách xử lý đúng | Sai cần tránh và lý do |
   |---|---|---|
   | A | Chưa hoàn thành trong chỉ số 24 giờ; ghi riêng rằng phục hồi ở giờ 25. | Không đổi sang 24 giờ từ lúc gặp lỗi sau khi xem dữ liệu, vì làm mất tính so sánh của chỉ số đã chốt. |
   | B | Hiển thị chưa xác định được vị trí, chỉ dẫn đối chiếu mẫu và đường hỗ trợ; chưa tính hoàn thành khi chưa có danh mục. | Không bịa dòng/cột để làm thông báo có vẻ hữu ích, vì có thể khiến người dùng sửa nhầm và làm hỏng dữ liệu. |

5. **Sơ đồ gợi ý:** các trạng thái đã biết được gắn nhãn “quan sát”; các cơ chế và nhánh thiết bị vẫn là giả thuyết. Mũi tên thể hiện điều cần kiểm tra, không phải kết luận đã chứng minh.

   ```mermaid
   flowchart LR
       A["Thông báo thiếu vị trí - quan sát"] --> B["Khó tìm ô sai - giả thuyết"]
       B --> C["Khó sửa và gửi lại - giả thuyết"]
       D["Thiết bị khó chỉnh tệp - giả thuyết"] --> C
       E["Tệp phức tạp - giả thuyết"] --> B
       C --> F["16 tài khoản chưa hoàn thành - quan sát"]
   ```

   Chọn A → B: quan sát người thuộc nhóm mục tiêu với tệp giả lập có lỗi, kiểm tra họ có chỉ đúng vị trí từ thông báo hiện tại và chỉ dẫn mới không. Nếu họ đã tìm đúng ô nhưng không thể chỉnh trên thiết bị, cần điều tra nhánh D thay vì quy toàn bộ kết quả cho A.
6. **Kế hoạch gợi ý:** mời người có bối cảnh nhập danh mục tương tự nhóm mục tiêu, có điều kiện thiết bị khác nhau; cho họ sửa tệp giả lập bằng nguyên mẫu, người điều phối không chỉ vị trí. Kết quả chính là tỷ lệ người tự sửa đúng và hoàn thành tác vụ; chỉ số bảo vệ là số ca dữ liệu còn sai nhưng bị chấp nhận. Ghi cả bỏ dở, thời gian và số lần gửi lại để lý giải cơ chế. Nếu người dùng hiểu lỗi nhưng vẫn không thể sửa vì công cụ/thiết bị, xem lại giả thuyết ưu tiên. Nếu cơ chế có dấu hiệu hoạt động và không vi phạm chất lượng, chuẩn bị phép đo trên sản phẩm thật với mẫu số, cửa sổ và quy tắc quyết định chốt trước; không dùng thử nguyên mẫu nhỏ để hứa mức tăng trưởng.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào “tệp sai định dạng” là nguyên nhân trực tiếp nhưng chưa giải thích đủ vấn đề sản phẩm?
2. Điều gì khiến một chuỗi Five Whys cần tạm dừng dù mới hỏi ba lần?
3. Sơ đồ xương cá và sơ đồ mũi tên phục vụ những câu hỏi khác nhau nào?
4. Vì sao việc người liên hệ hỗ trợ có tỷ lệ hoàn thành thấp không đủ để kết luận nên bỏ nút hỗ trợ?
5. Nếu vừa đổi thông báo, vừa đổi mẫu CSV, vì sao chỉ so nhóm còn bị lỗi giữa hai phiên bản có thể sai lệch?
6. Vì sao thời gian hoàn thành ngắn hơn trong nhóm thành công chưa đủ để kết luận khả năng phục hồi tốt hơn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Khi câu hỏi là vì sao kiểm tra dữ liệu thất bại, định dạng sai có thể giải thích trực tiếp. Khi câu hỏi là vì sao người dùng không phục hồi, phải tìm thêm cơ chế hiểu lỗi, chỉnh sửa hoặc động lực tiếp tục; đổi kết quả đang giải thích sẽ đổi tầng nguyên nhân cần xét.
2. Khi mắt xích tiếp theo chưa có bằng chứng, vượt phạm vi hiện tại hoặc chỉ còn suy đoán. Ghi khoảng trống và cách xác minh giúp chuỗi có thể kiểm chứng; hỏi thêm cho đủ năm không tăng độ tin cậy.
3. Xương cá sắp xếp các nguyên nhân ứng viên theo nhóm để không bỏ sót hướng điều tra. Mũi tên làm rõ hướng tác động và bước trung gian giữa các yếu tố; cả hai vẫn cần dữ liệu để kiểm chứng, không tự đo được mức ảnh hưởng.
4. Độ phức tạp tệp có thể đồng thời làm tăng nhu cầu hỗ trợ và giảm khả năng hoàn thành. Đây là lời giải thích gây nhiễu; hỗ trợ còn có thể giúp phục hồi, nên bỏ nút chỉ từ tương quan có thể làm vấn đề nặng hơn.
5. Mẫu CSV mới có thể ngăn lỗi trước khi người dùng nhận thông báo, làm thành phần nhóm còn bị lỗi khác nhau. Phải xác định đơn vị phân nhóm và kết quả chính từ trước can thiệp, thay vì so hai nhóm đã bị chính can thiệp chọn lọc.
6. Những người khó nhất có thể đã bỏ dở và không còn nằm trong nhóm đo thời gian. Cần đọc thời gian cùng tỷ lệ hoàn thành trên toàn nhóm đủ điều kiện và chất lượng dữ liệu để tránh kết luận từ phần mẫu sống sót.

</details>

## Checklist nghiệm thu

- [ ] Phát biểu vấn đề nêu đúng nhóm, bước, kết quả cần đạt và cửa sổ thời gian; không chứa giải pháp định sẵn.
- [ ] Phễu dùng một đơn vị tài khoản, các nhánh không đếm trùng; tử số và mẫu số của phục hồi được viết rõ.
- [ ] Mỗi mắt xích Five Whys ghi được đâu là quan sát, đâu là giả thuyết và nguồn cần kiểm tra.
- [ ] Chuỗi không ép đủ năm lần hỏi, không dùng tên người hoặc “UX kém” thay cho cơ chế cụ thể.
- [ ] Sơ đồ có ít nhất một lời giải thích thay thế; hướng mũi tên phù hợp thứ tự thời gian và ghi rõ phần chưa kiểm chứng.
- [ ] Không dùng 6/8 từ mẫu phỏng vấn có chủ đích làm tỷ lệ nguyên nhân của toàn bộ người đăng ký.
- [ ] Phép kiểm chứng có tác vụ, tín hiệu ủng hộ, dấu hiệu xem xét lại và giới hạn kết luận rõ ràng.
- [ ] Chỉ dẫn dòng/cột chỉ dùng khi vị trí tin cậy; ca thiếu vị trí có nhánh xử lý không bịa thông tin.
- [ ] Ca hoàn thành muộn vẫn tuân thủ cửa sổ đã chốt; dữ liệu bỏ dở không bị loại để làm thời gian đẹp hơn.
- [ ] Tiêu chí bảo vệ chặn dữ liệu sai và trùng được kiểm tra; kế hoạch có người phụ trách, mốc xem lại và điều kiện đổi quyết định.

## Kết luận

Five Whys làm rõ chiều sâu của một giả thuyết; sơ đồ nhân quả mở rộng tầm nhìn sang các nhánh và điều kiện khác. Giá trị của chúng nằm ở việc giúp nhóm đặt câu hỏi chính xác, tìm bằng chứng còn thiếu và chọn điểm can thiệp, không ở số lần hỏi hay hình vẽ đẹp.

Một phân tích tốt kết thúc bằng câu rõ ràng: **ta đã biết gì, đang giả định gì, sẽ kiểm tra điều gì tiếp theo và kết quả nào khiến ta đổi quyết định sản phẩm**.

## Tài liệu tham khảo

1. [ASQ — Five Whys and Five Hows](https://asq.org/quality-resources/five-whys): Tra cách lặp câu hỏi để đi sâu vào vấn đề, phối hợp với sơ đồ nguyên nhân–kết quả và lưu ý số lần hỏi có thể ít hoặc nhiều hơn năm.
2. [ASQ — Fishbone Diagram](https://asq.org/quality-resources/fishbone): Tra cách phát biểu kết quả cần giải thích, phân nhóm các nguyên nhân có thể có và chọn nhánh cần điều tra tiếp.
3. [IHI — 5 Whys: Finding the Root Cause](https://www.ihi.org/library/tools/5-whys-finding-root-cause): Tra hướng dẫn và ví dụ Five Whys; đối chiếu lưu ý có thể có nhiều nguyên nhân và góc nhìn hệ thống khác nhau.
4. [IHI — Cause and Effect Diagram](https://www.ihi.org/library/tools/cause-and-effect-diagram): Tra sơ đồ nguyên nhân–kết quả và biến thể theo bước quy trình để tổ chức nhiều yếu tố góp phần. Công cụ tổ chức giả thuyết, không thay phép kiểm chứng nhân quả.
