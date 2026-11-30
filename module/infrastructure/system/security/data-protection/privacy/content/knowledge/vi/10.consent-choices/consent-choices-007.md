# Đồng ý của phụ huynh hoặc người đại diện

Một nền tảng học tập cho phép trẻ em tạo tài khoản, học bài và nhận gợi ý nội dung. Khi triển khai tính năng, nhóm sản phẩm đặt câu hỏi: **“Có cần phụ huynh đồng ý không, ai được phép đồng ý, cần xác minh thế nào và nếu phụ huynh đổi ý thì hệ thống làm gì?”** Đây không chỉ là chuyện thêm một ô tích trong biểu mẫu. Câu trả lời liên quan đến quyền riêng tư của trẻ em, tư cách đại diện, căn cứ xử lý, sự minh bạch và cách dữ liệu được lưu, dùng, chia sẻ, xóa trong suốt thời gian vận hành.

Bài học thuộc chương **Đồng ý và lựa chọn** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung giải thích cách thiết kế và quản lý sự đồng ý của phụ huynh hoặc người đại diện khi một hoạt động xử lý dữ liệu cá nhân đòi hỏi cơ chế đó. Các biện pháp phải gắn với **Privacy by Design**, xác định mục đích, thu thập tối thiểu, thông báo phù hợp, quyền của chủ thể dữ liệu, quản lý bên nhận, thời hạn lưu giữ, xóa và đánh giá tác động quyền riêng tư.

> **Giới hạn pháp lý quan trọng:** Tuổi, năng lực tự quyết, ai có quyền đại diện, trường hợp cần sự đồng ý của trẻ và/hoặc người đại diện, ngoại lệ và điều kiện chứng minh **khác nhau theo pháp luật áp dụng, loại dịch vụ và hoạt động xử lý**. Không được áp dụng một ngưỡng tuổi hay quy tắc đại diện chung cho tất cả người dùng hoặc quốc gia. Bài này hướng dẫn quy trình quản trị; sản phẩm thực tế cần đối chiếu quy định hiện hành và đánh giá pháp lý phù hợp.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **chủ thể dữ liệu là trẻ em**, **cha mẹ**, **người giám hộ/người đại diện hợp pháp** và **tổ chức xử lý dữ liệu**.
2. Giải thích vì sao sự đồng ý của phụ huynh/người đại diện **không phải căn cứ mặc định** cho mọi hoạt động liên quan đến trẻ em.
3. Đánh giá điều kiện cần sự đồng ý, khả năng tự quyết của trẻ, quyền đại diện và những xung đột quyền lợi có thể phát sinh.
4. Thiết kế luồng thông tin và lựa chọn dễ hiểu, tránh ép buộc, gộp nhiều mục đích hoặc làm người dùng hiểu nhầm.
5. Chọn mức **xác minh tư cách đại diện tương xứng với rủi ro**, đồng thời tránh thu thập thêm tài liệu định danh không cần thiết.
6. Ghi nhận, quản lý phiên bản, thay đổi và rút lại sự đồng ý theo từng mục đích; thực thi giới hạn trong API và hệ thống xử lý.
7. Xử lý các tình huống phức tạp như trường học sử dụng dịch vụ, người đại diện thay đổi, trẻ đạt độ tuổi tự quyết và dữ liệu đã chia sẻ cho đối tác.

## 2. Hiểu đúng các vai trò

### 2.1. Trẻ em vẫn là chủ thể dữ liệu

Dữ liệu như tên, mã học viên, tiến độ, hình ảnh, giọng nói, lịch sử truy cập và kết quả bài tập có thể liên quan trực tiếp hoặc gián tiếp đến một trẻ cụ thể. **Trẻ là chủ thể dữ liệu của chính mình** ngay cả khi cha mẹ thực hiện một số quyền hoặc cung cấp lựa chọn thay trong phạm vi pháp luật cho phép.

Trẻ em có nhu cầu được giải thích bằng ngôn ngữ dễ hiểu, được bảo vệ khỏi việc sử dụng thông tin ngoài dự kiến và, tùy độ tuổi cùng pháp luật áp dụng, có quyền tham gia quyết định hoặc tự quyết đối với hoạt động xử lý nhất định.

### 2.2. Phụ huynh và người đại diện không đồng nghĩa tuyệt đối

Trong ngôn ngữ đời thường, "phụ huynh" có thể là cha, mẹ, người chăm sóc hoặc người đưa trẻ đến lớp. Về mặt pháp lý, **người có quyền đại diện hoặc cho phép một hoạt động xử lý cụ thể** phải được xác định theo quy định và hoàn cảnh liên quan.

| Vai trò | Có thể làm gì trong tình huống thực tế? | Điều không được tự suy đoán |
| --- | --- | --- |
| Cha/mẹ | Có thể có trách nhiệm và quyền đại diện theo quy định. | Một người tự xưng cha/mẹ luôn đủ thẩm quyền trong mọi trường hợp. |
| Người giám hộ/người đại diện hợp pháp | Có thể được giao quyền trong phạm vi pháp luật hoặc quyết định hợp lệ. | Mọi người giám hộ có quyền cho phép mọi mục đích xử lý và xem mọi thông tin. |
| Người chăm sóc/đón trẻ | Có thể được ủy quyền làm một số việc thực tế. | Việc chăm sóc hoặc đăng ký giúp mặc nhiên đồng nghĩa với thẩm quyền pháp lý rộng. |
| Giáo viên/trường học | Có thể tổ chức hoạt động giáo dục và xử lý dữ liệu theo vai trò, căn cứ, nghĩa vụ liên quan. | Giáo viên hoặc trường học luôn có thể thay cha mẹ đồng ý cho tiếp thị hay chia sẻ thương mại. |
| Trẻ em/người học | Có thể được biết, tham gia hoặc tự thực hiện lựa chọn tùy điều kiện. | Trẻ không có quyền nào chỉ vì cần người đại diện trong một hoạt động. |
| Nền tảng/nhà cung cấp | Thiết kế, thu, lưu, sử dụng, chuyển dữ liệu theo vai trò thực tế. | Có người lớn tích chọn là được dùng mọi dữ liệu cho mọi mục đích. |

Một tài khoản được gắn nhãn `parent` trong cơ sở dữ liệu **chưa phải bằng chứng đủ về thẩm quyền pháp lý**. Đồng thời, không nên đòi hồ sơ pháp lý quá mức cho một hoạt động rủi ro thấp khi có phương thức xác minh phù hợp và ít xâm phạm hơn.

### 2.3. Không phải chỉ một người có dữ liệu

Hồ sơ một trẻ có thể chứa cả tên cha mẹ, email người giám hộ, thông tin liên hệ khẩn cấp và nhận xét về người khác. Khi xác minh tư cách đại diện, hệ thống còn tạo **dữ liệu cá nhân mới về người lớn**. Cần xác định mục đích và vòng đời riêng cho dữ liệu xác minh này, không coi đây là thông tin "miễn trừ" khỏi bảo vệ quyền riêng tư.

## 3. Khi nào cần sự đồng ý của phụ huynh hoặc người đại diện?

### 3.1. Bắt đầu từ hoạt động và luật áp dụng

Trước khi chọn giao diện "Xin phụ huynh đồng ý", hãy làm rõ:

1. **Dịch vụ dành cho ai?** Trẻ em, gia đình, giáo viên hay đối tượng chung có thể gồm trẻ?
2. **Dữ liệu nào đang được xử lý?** Chỉ tài khoản học hay thêm hình ảnh, âm thanh, vị trí, dữ liệu sức khỏe, hành vi chi tiết?
3. **Mục đích cụ thể là gì?** Cung cấp khóa học, bảo đảm an toàn, cá nhân hóa, marketing, công khai thành tích hay huấn luyện mô hình?
4. **Pháp luật và vai trò nào áp dụng?** Lãnh thổ, loại dịch vụ, quan hệ học đường, người quyết định mục đích và người xử lý theo chỉ dẫn?
5. **Ai có năng lực và thẩm quyền đưa ra lựa chọn?** Cần sự đồng ý của trẻ, người đại diện, cả hai, hay có một căn cứ xử lý khác phù hợp?
6. **Có điều kiện bổ sung hoặc ngoại lệ không?** Ví dụ dữ liệu có tính nhạy cảm cao, yêu cầu an toàn, nghĩa vụ lưu giữ, dịch vụ bắt buộc theo bối cảnh?
7. **Cần chứng minh điều gì?** Bằng chứng về thông tin được cung cấp, phạm vi lựa chọn, xác minh thẩm quyền và việc xử lý rút lại?

**Không được lấy một mốc tuổi từ hệ thống pháp luật khác rồi áp dụng tự động.** Ngay trong một quốc gia, các loại hoạt động và quyền của trẻ có thể có điều kiện khác nhau.

### 3.2. Sự đồng ý không phải "giấy phép toàn phần"

Nếu pháp luật yêu cầu hoặc cho phép dùng sự đồng ý làm căn cứ cho một mục đích, sự đồng ý cần đáp ứng các điều kiện tương ứng. Một lựa chọn cho phép tạo tài khoản học tập **không tự bao gồm** việc đăng ảnh trẻ công khai, gửi quảng cáo cá nhân hóa, chuyển lịch sử học cho đối tác hoặc sử dụng phản hồi của trẻ để huấn luyện mô hình.

Ngược lại, trong một số tình huống có thể tồn tại căn cứ xử lý khác phù hợp, nghĩa vụ phải thực hiện hoặc cơ chế xử lý không dựa trên sự đồng ý. **Không dựng luồng xin đồng ý giả tạo** cho hoạt động mà thực tế cá nhân không có quyền lựa chọn theo đúng nghĩa, rồi gọi đó là căn cứ pháp lý đã hợp lệ.

### 3.3. Cần xem xét quyền và lợi ích của trẻ

Quyền của phụ huynh/người đại diện không thể được xem tách khỏi quyền riêng tư, mức độ trưởng thành và lợi ích của trẻ theo pháp luật áp dụng. Trong trường hợp có xung đột lợi ích, tranh chấp tư cách đại diện hoặc nguy cơ gây hại, phải sử dụng quy trình xem xét chuyên trách thay vì tự động xuất mọi dữ liệu cho người gửi yêu cầu.

## 4. Phân tách mục đích và lựa chọn

Một nền tảng học tập có thể có những hoạt động rất khác nhau:

| Hoạt động | Mục đích | Vấn đề cần đánh giá |
| --- | --- | --- |
| Tạo tài khoản lớp học | Cho phép học và lưu tiến độ. | Căn cứ nào phù hợp, ai có thẩm quyền thực hiện bước đăng ký? |
| Thông báo lịch học | Cung cấp thông tin cần thiết cho quá trình học. | Thông báo dịch vụ khác với tiếp thị như thế nào? |
| Gợi ý bài học | Cá nhân hóa nội dung. | Có tạo hồ sơ hành vi, cần lựa chọn hoặc minh bạch bổ sung không? |
| Sử dụng hình ảnh trong lớp | Hỗ trợ hoạt động dạy học cụ thể. | Ai xem, phạm vi chia sẻ, thời hạn và mức cần thiết? |
| Công khai ảnh/thành tích | Quảng bá chương trình hoặc vinh danh. | Mục đích công khai và hệ quả lan truyền có được đánh giá riêng không? |
| Marketing từ đối tác | Tiếp thị ngoài dịch vụ giáo dục. | Có căn cứ và điều kiện chia sẻ thực sự phù hợp không? |
| Phân tích an toàn | Phát hiện truy cập bất thường. | Căn cứ, mức dữ liệu và thời hạn của hoạt động bảo vệ ra sao? |

Không nên tạo một checkbox kiểu "Đồng ý với mọi cách sử dụng dữ liệu của trẻ hiện tại và trong tương lai" rồi dùng lại cho các hoạt động mới.

### 4.1. Mô hình lựa chọn theo mục đích

Ví dụ cấu trúc khái niệm, **không phải bản xác nhận rằng mục đích nào cũng bắt buộc dựa vào sự đồng ý**:

~~~text
Mục đích 1: Quản lý tài khoản học tập
    → Xác định căn cứ và thẩm quyền theo pháp luật áp dụng.

Mục đích 2: Gửi bản tin giới thiệu khóa học tùy chọn
    → Đánh giá riêng căn cứ, điều kiện và khả năng lựa chọn.

Mục đích 3: Đăng ảnh trẻ lên trang giới thiệu công khai
    → Đánh giá riêng rủi ro công khai, thẩm quyền và các điều kiện.

Mục đích 4: Huấn luyện AI bằng bài tập của trẻ
    → Đánh giá riêng mức cần thiết, dữ liệu, nhà cung cấp và tác động.
~~~

Một cách tiếp cận an toàn về thiết kế là chỉ **kích hoạt mục đích tùy chọn sau khi có đủ điều kiện cần thiết**, thay vì bật sẵn rồi yêu cầu người dùng đi tìm nút tắt.

## 5. Nguyên tắc thiết kế sự đồng ý có ý nghĩa

### 5.1. Cụ thể và dễ hiểu

Nội dung xin lựa chọn cần nêu rõ **ai xử lý dữ liệu, loại dữ liệu nào, mục đích gì, bên nhận quan trọng, thời hạn/tiêu chí lưu giữ, quyền và cách thay đổi lựa chọn** ở mức mà quy định yêu cầu. Dùng câu ngắn, ví dụ gần gũi; cung cấp giải thích phù hợp với cả người đại diện và trẻ khi cần.

**Ví dụ nội dung rõ hơn:**

> Chúng tôi muốn đăng ảnh hoạt động nhóm có thể nhìn thấy con bạn lên trang giới thiệu công khai của chương trình. Việc này không cần thiết để con tham gia học. Bạn có thể lựa chọn không cho phép hoặc thay đổi lựa chọn thông qua kênh được cung cấp.

Đây là nội dung minh họa, chưa phải mẫu thông báo pháp lý hoàn chỉnh. Một quyết định xuất bản thật vẫn phải đánh giá phạm vi ảnh, các trẻ khác xuất hiện, nền tảng đăng tải, thời gian sử dụng và khả năng thu hồi.

### 5.2. Không gộp hoặc ép buộc

Nút "Đồng ý" không nên bị thiết kế nổi bật khiến lựa chọn từ chối gần như không thể tìm thấy. Không gộp chức năng học thiết yếu với những cách dùng dữ liệu tùy chọn một cách đánh lạc hướng. Nếu một mục đích thật sự cần cho dịch vụ, cần giải thích rõ căn cứ và điều kiện thay vì giả vờ đó là tùy chọn.

### 5.3. Thay đổi lựa chọn phải khả thi

Nếu sự đồng ý là căn cứ và pháp luật cho phép rút lại, cần có cách thực hiện dễ tìm, có thể được xác minh và đủ tin cậy. Khi rút lại, hệ thống phải biết **những luồng xử lý đang dựa trên lựa chọn đó**, không chỉ đổi màu một checkbox trên giao diện.

### 5.4. Minh bạch cho trẻ em

Thông báo dành cho người lớn không luôn đủ cho trẻ em. Khi phù hợp, hãy có bản giải thích bằng ngôn ngữ giản dị về **điều gì được ghi, ai xem được, trẻ có thể hỏi ai và có lựa chọn nào**. Tránh dùng thuật ngữ kỹ thuật hoặc thông báo dài khiến người học trẻ tuổi không thể hiểu.

## 6. Xác minh tư cách phụ huynh hoặc người đại diện

### 6.1. Ba vấn đề cần phân biệt

**Nhận diện**: người đang thao tác là tài khoản hoặc cá nhân nào?

**Xác minh thẩm quyền**: người đó có quyền thực hiện lựa chọn đối với trẻ và **mục đích này** hay không?

**Ghi nhận sự đồng ý**: sau khi đã có điều kiện phù hợp, người đó đã được thông tin và lựa chọn điều gì?

Một email khớp với thông tin người lớn chưa tự chứng minh thẩm quyền đại diện. Một tài liệu chứng minh quan hệ cũng không tự động chứng minh phạm vi cho phép với mọi hoạt động xử lý.

### 6.2. Xác minh tương xứng với rủi ro

Những yếu tố cần đánh giá trước khi chọn phương thức:

- Hậu quả nếu người không có thẩm quyền đưa ra lựa chọn.
- Dữ liệu sẽ được thu, chia sẻ hoặc công khai tới mức nào.
- Khả năng một trẻ có thể giả làm phụ huynh và mức độ dễ bị lợi dụng.
- Cơ chế hiện có trong quan hệ gia đình, nhà trường hoặc dịch vụ.
- Chi phí, sự thuận tiện và lượng dữ liệu nhạy cảm **phải thu thêm để xác minh**.
- Cách xử lý trường hợp gia đình có nhiều người đại diện hoặc thông tin quan hệ thay đổi.

Ví dụ, kiểm tra quyền truy cập vào kênh liên hệ của người đại diện có thể là một phần của quy trình ở bối cảnh phù hợp, nhưng **chỉ gửi OTP tới một địa chỉ do trẻ tự nhập không tự chứng minh quan hệ đại diện**. Với rủi ro lớn, có thể cần phương thức mạnh hơn theo luật và chính sách. Không có một phương thức duy nhất bảo đảm phù hợp mọi trường hợp.

### 6.3. Không thu giấy tờ định danh theo mặc định

Hình ảnh giấy tờ, bằng chứng giám hộ, địa chỉ và dữ liệu sinh trắc học có thể làm tăng đáng kể lượng thông tin cá nhân phải bảo vệ. Nếu chưa có lý do và điều kiện phù hợp, đòi người lớn tải giấy tờ chỉ để xác nhận một lựa chọn đơn giản có thể **đi ngược nguyên tắc tối thiểu hóa**.

Khi thật sự cần kiểm tra tài liệu, hãy cân nhắc quy trình hạn chế người được xem, che trường không cần thiết, bảo vệ tệp, kiểm soát nhà cung cấp xác minh, thời hạn giữ và khả năng chỉ lưu **kết quả xác minh** thay vì giữ bản sao tài liệu đầy đủ.

### 6.4. Thẩm quyền có thể thay đổi

Ly hôn, thay đổi giám hộ, quyết định của cơ quan có thẩm quyền, hết hạn ủy quyền hoặc trẻ đạt độ tuổi tự quyết theo luật có thể làm thay đổi quyền đưa ra lựa chọn. Cần có cơ chế **xem xét lại tư cách đại diện**, không gắn vĩnh viễn một người với toàn bộ lựa chọn trong hồ sơ của trẻ.

Nếu có yêu cầu mâu thuẫn từ nhiều người tự nhận có quyền đại diện, không nên xử lý bằng quy tắc "ai gửi request gần nhất thì thắng". Cần xác minh, hạn chế chia sẻ khi chưa rõ và chuyển đầu mối có thẩm quyền để xem xét.

## 7. Quy trình sự đồng ý từ lúc đăng ký đến khi rút lại

~~~mermaid
flowchart TD
    A["Bắt đầu tính năng liên quan đến dữ liệu của trẻ"] --> B["Xác định mục đích, căn cứ và quy định áp dụng"]
    B --> C{"Có yêu cầu cơ chế đồng ý của người đại diện?"}
    C -- "Không / căn cứ khác" --> D["Ghi căn cứ thực tế, điều kiện và kiểm soát riêng"]
    C -- "Có" --> E["Xác định ai có thẩm quyền và mức xác minh phù hợp"]
    E --> F["Thông báo rõ mục đích và lựa chọn"]
    F --> G["Xác minh thẩm quyền ở mức cần thiết"]
    G --> H{"Xác minh và lựa chọn hợp lệ?"}
    H -- "Không / chưa rõ" --> I["Chưa bật mục đích phụ thuộc sự đồng ý; hỗ trợ xử lý"]
    H -- "Có" --> J["Ghi bằng chứng theo mục đích và phiên bản"]
    J --> K["Chỉ kích hoạt phạm vi đã được cho phép"]
    K --> L["Theo dõi rút lại, đổi mục đích, thay người đại diện hoặc độ tuổi"]
    L --> M{"Cần đánh giá lại?"}
    M -- "Có" --> B
    M -- "Không" --> K
~~~

Các hoạt động có căn cứ khác hoặc ngoại lệ phù hợp không được suy diễn là "đã có sự đồng ý". Sơ đồ cũng không có nghĩa tổ chức được **thu thập vô hạn dữ liệu của trẻ trong khi chờ người đại diện xác minh**.

### 7.1. Trạng thái quản lý cần tách bạch

| Trạng thái | Ý nghĩa | Tác động tới hoạt động phụ thuộc sự đồng ý |
| --- | --- | --- |
| `not_requested` | Chưa bắt đầu yêu cầu. | Không được coi như đã cho phép. |
| `pending_verification` | Chưa hoàn tất kiểm tra quyền đại diện. | Chưa bật hoạt động cần sự đồng ý đã xác minh. |
| `pending_choice` | Đã xử lý bước xác minh cần thiết nhưng chưa có lựa chọn. | Chưa bật mục đích phụ thuộc lựa chọn. |
| `granted` | Đã ghi nhận lựa chọn hợp lệ cho phạm vi xác định. | Chỉ xử lý trong phạm vi và điều kiện đã đánh giá. |
| `denied` | Đã từ chối. | Không tiến hành hoạt động tùy chọn dựa vào sự đồng ý đó. |
| `withdrawn` | Đã rút lại theo quy định áp dụng. | Dừng các luồng phụ thuộc lựa chọn, đánh giá dữ liệu tồn đọng. |
| `review_required` | Thẩm quyền, điều kiện hoặc phạm vi đã thay đổi. | Xem xét lại; không tự tiếp tục dựa vào bằng chứng cũ khi không còn phù hợp. |

Một số sản phẩm còn cần trạng thái hết hạn hoặc bị vô hiệu theo quy định. Các mã trên chỉ là **thiết kế minh họa**; không phải tên trạng thái bắt buộc về mặt pháp lý.

## 8. Ghi nhận bằng chứng mà không tích trữ dữ liệu thừa

Khi dùng sự đồng ý của người đại diện, hồ sơ nên đủ để giải trình nhưng không trở thành kho chứa vô hạn giấy tờ gia đình.

### 8.1. Những trường có thể cần quản lý

| Thành phần | Tại sao cần | Điểm tối thiểu hóa |
| --- | --- | --- |
| Mã trẻ/chủ thể | Liên hệ lựa chọn với đúng người. | Dùng tham chiếu nội bộ được bảo vệ, không xuất hồ sơ đầy đủ. |
| Mã mục đích | Xác định hoạt động được cho phép. | Không dùng một flag toàn cục cho mọi mục đích. |
| Mã người đại diện | Biết ai đưa ra lựa chọn. | Giới hạn dữ liệu định danh và quyền xem hồ sơ. |
| Cơ sở xác minh thẩm quyền | Giải thích cách thẩm quyền được kiểm tra. | Có thể ghi phương thức và kết quả; không mặc định giữ toàn bộ giấy tờ. |
| Phiên bản thông báo | Biết thông tin nào đã được trình bày. | Lưu mã phiên bản và bản nội dung được quản lý tập trung. |
| Lựa chọn, thời điểm, kênh | Chứng minh thao tác cho mục đích cụ thể. | Tránh đưa IP, GPS hoặc dấu vết thiết bị không cần vào mọi hồ sơ. |
| Trạng thái rút lại/thay đổi | Điều phối các luồng xử lý. | Chỉ lưu dấu cần thiết, có thời hạn phù hợp. |
| Người chịu trách nhiệm | Xử lý tranh chấp và yêu cầu quyền. | Hạn chế việc nhân bản dữ liệu nhạy cảm qua ticket/chat. |

### 8.2. JSON minh họa về hồ sơ lựa chọn

~~~json
{
  "subject_ref": "TEST-CHILD-014",
  "purpose_id": "optional-public-gallery",
  "representative_ref": "TEST-GUARDIAN-003",
  "authority_check": {
    "method": "approved_contextual_verification",
    "result": "verified",
    "evidence_ref": "VERIFY-DEMO-381"
  },
  "notice_version": "gallery-notice-v2",
  "choice": "granted",
  "recorded_at": "2026-11-30T09:00:00+07:00",
  "channel": "guardian-portal",
  "withdrawn_at": null,
  "review_required_at": null
}
~~~

Dữ liệu này **hoàn toàn giả định**. Một trường `verified` hoặc mã `evidence_ref` không tự chứng minh cách xác minh đã đáp ứng yêu cầu. Cần có quy trình và bằng chứng thực tế phù hợp, được bảo vệ và giữ trong thời hạn có căn cứ. Thời điểm nêu trong mẫu chỉ dùng làm ví dụ, không phải một thời hạn hay điều kiện pháp lý.

### 8.3. Tránh dùng một cờ toàn cục

Thiết kế dễ gây lỗi:

~~~json
{
  "child_id": "TEST-CHILD-014",
  "parent_consented": true
}
~~~

Thiết kế này không cho biết sự đồng ý dành cho ảnh công khai, marketing, phân tích hay mọi hoạt động; cũng không có phiên bản thông báo, người thực hiện hoặc trạng thái rút lại. **Mục đích và căn cứ cần là một phần của mô hình dữ liệu**, không suy ra từ ý nghĩa chung chung của một boolean.

## 9. Thực thi ở API và hệ thống xử lý

Một giao diện có lựa chọn đúng nhưng backend vẫn gửi dữ liệu cho đối tác dù trạng thái chưa hợp lệ là một hệ thống **không thực thi được quyền riêng tư**.

### 9.1. Điểm kiểm soát ở backend

- Gắn mã mục đích ổn định cho hoạt động thực tế; không dựa vào văn bản mô tả tùy ý từ client.
- Xác thực người gửi request và kiểm tra tư cách đại diện theo phạm vi đã được xác định.
- Với mục đích dựa vào sự đồng ý, kiểm tra trạng thái, phiên bản và những điều kiện liên quan **trước khi xử lý**.
- Phân biệt quyền **đưa ra lựa chọn** và quyền **xem dữ liệu học tập chi tiết**; chúng không nhất thiết trùng nhau.
- Xử lý các sự kiện rút lại và thay đổi thẩm quyền trên những luồng đồng bộ và bất đồng bộ.
- Đảm bảo log kiểm soát vừa đủ chứng minh, không ghi cả thông tin cá nhân hoặc giấy tờ định danh không cần thiết.
- Không để client tự gửi `guardian_verified=true` rồi server tin ngay mà không kiểm tra dữ liệu đáng tin cậy.

### 9.2. Pseudocode cho một mục đích tùy chọn

~~~typescript
// Mã minh họa logic, không phải triển khai pháp lý hoặc bảo mật hoàn chỉnh.
type Decision = "allow" | "deny" | "review";

function evaluateOptionalUse(input: {
  purposeId: string;
  childRef: string;
  requiresRepresentativeConsent: boolean;
  authorityValid: boolean;
  choiceStatus: string;
  noticeVersionAccepted: string | null;
  currentNoticeVersion: string;
}): Decision {
  // Căn cứ, điều kiện và yêu cầu độ tuổi phải được xác định
  // trong chính sách áp dụng, không tự suy từ cờ boolean của client.
  if (!input.requiresRepresentativeConsent) return "review";
  if (!input.authorityValid) return "review";
  if (input.choiceStatus !== "granted") return "deny";
  if (input.noticeVersionAccepted !== input.currentNoticeVersion) {
    return "review";
  }
  return "allow";
}
~~~

**Lưu ý:** không phải mọi thay đổi phiên bản thông báo đều mặc nhiên bắt buộc lấy lại sự đồng ý. Quyết định đó phải dựa trên thay đổi nội dung và điều kiện pháp luật áp dụng. Mã chỉ cho thấy một cách gắn kiểm soát với mục đích; hệ thống thật cần xác thực, phân quyền, trạng thái căn cứ, chống giả mạo, ghi nhận sự kiện và xử lý bất đồng bộ.

### 9.3. Rút lại phải có tác dụng xuyên hệ thống

Nếu một mục đích dùng dữ liệu qua **API → queue → dịch vụ xử lý → nhà cung cấp → kho phân tích**, sự kiện rút lại không thể chỉ cập nhật một trang cài đặt. Tổ chức cần xác định:

1. Luồng nào dựa vào lựa chọn này?
2. Tác vụ nào chưa thực hiện, đang chờ hoặc có khả năng được chạy lại?
3. Bên nhận nào cần được phối hợp theo điều kiện áp dụng?
4. Dữ liệu đã thu có cần xóa, hạn chế hoặc giữ lại theo nghĩa vụ/ngoại lệ phù hợp không?
5. Có cơ chế ngăn yêu cầu cũ hoặc bản sao khôi phục **bật lại mục đích** sau khi bị rút lại không?

Không nên hứa rằng mọi bản sao trên internet đều có thể bị thu hồi tức thời, đặc biệt với nội dung từng được công khai. Điều quan trọng là hạn chế công khai ngay từ đầu, quản lý rủi ro và giải thích phạm vi xử lý thực tế.

## 10. Trẻ đạt độ tuổi tự quyết hoặc người đại diện thay đổi

Quyền thực hiện lựa chọn có thể thay đổi theo thời gian. Cần có những **sự kiện đánh giá lại** được xác định trong chính sách sản phẩm:

- Trẻ đạt ngưỡng tuổi hoặc điều kiện năng lực tự quyết theo luật áp dụng.
- Người đại diện được thay đổi, ủy quyền hết hạn hoặc thẩm quyền bị tranh chấp.
- Mục đích xử lý, bên nhận hoặc mức độ chia sẻ thay đổi đáng kể.
- Công nghệ mới làm tăng khả năng theo dõi, tạo hồ sơ hoặc suy luận.
- Trẻ hoặc người đại diện đưa ra yêu cầu quyền riêng tư.

**Không tự động chuyển sự đồng ý của cha mẹ thành sự đồng ý độc lập của trẻ khi đủ tuổi.** Cần xem xét ngữ cảnh, căn cứ tiếp tục xử lý, khả năng thông báo/lựa chọn và nghĩa vụ áp dụng. Đồng thời không nên tiếp tục trao quyền truy cập rộng cho người đại diện khi pháp luật và quyền riêng tư của người đã trưởng thành không còn cho phép.

### Tình huống tranh chấp

Hai người liên hệ cùng khẳng định có quyền thay mặt một trẻ. Một người yêu cầu cung cấp toàn bộ nhật ký học tập, người còn lại phản đối. Đây không phải chỉ là vấn đề đồng bộ tài khoản. Tổ chức cần **xác minh quyền đại diện, xét quyền lợi và sự riêng tư của trẻ, bảo vệ dữ liệu trong thời gian chờ xử lý và chuyển đầu mối có thẩm quyền**. Không dùng quy tắc "người nào có mật khẩu trước" để quyết định quyền nhận thông tin.

## 11. Mối quan hệ với minh bạch và quyền của chủ thể dữ liệu

Sự đồng ý của người đại diện không có nghĩa trẻ không còn quyền được bảo vệ. Cần xem xét các nghĩa vụ và quyền theo luật áp dụng, chẳng hạn:

- Được cung cấp thông tin phù hợp độ tuổi về những gì được xử lý.
- Có kênh đặt câu hỏi hoặc phản ánh khi dữ liệu sai, bị chia sẻ quá rộng hoặc gây tác động bất lợi.
- Được xem xét yêu cầu truy cập, chỉnh sửa, xóa, hạn chế hoặc phản đối xử lý trong điều kiện cho phép.
- Được bảo vệ khi thông tin của nhiều người cùng xuất hiện trong ảnh, bài tập nhóm hoặc hội thoại.
- Được đánh giá quyền tự quyết tăng lên theo độ tuổi và khả năng trưởng thành khi luật có quy định.

**Yêu cầu của cha mẹ không mặc nhiên là yêu cầu được xem mọi nội dung riêng tư.** Nhất là với dữ liệu nhạy cảm hoặc bối cảnh có xung đột lợi ích, tổ chức cần phân tích vai trò, quyền, ngoại lệ và an toàn của trẻ theo quy định.

## 12. Tối thiểu hóa dữ liệu trong quy trình xin đồng ý

Một quy trình bảo vệ quyền riêng tư không nên tạo ra một nguồn rủi ro mới. Hãy thiết kế theo câu hỏi **“Cần biết điều gì để ra quyết định hợp lệ, và cần giữ bằng chứng trong bao lâu?”**

| Bước | Dữ liệu có thể phát sinh | Kiểm soát tối thiểu hóa |
| --- | --- | --- |
| Xác định điều kiện theo tuổi | Tuổi hoặc nhóm tuổi. | Cân nhắc chỉ thu mức độ thông tin tuổi cần thiết; ngày sinh đầy đủ chỉ khi có mục đích/căn cứ. |
| Liên hệ người đại diện | Email hoặc kênh liên hệ phù hợp. | Không nhập toàn bộ danh bạ gia đình nếu chỉ cần một kênh. |
| Xác minh thẩm quyền | Thông tin quan hệ hoặc bằng chứng bổ sung. | Chọn phương thức tương xứng; hạn chế giữ bản sao giấy tờ. |
| Trình bày thông báo | Phiên bản chính sách và mục đích. | Dùng mã phiên bản, không sao chép lại hồ sơ trẻ vào thông báo. |
| Ghi lựa chọn | Mã trẻ, người đại diện, mục đích, trạng thái. | Không ghi mặc định IP, GPS, thiết bị hoặc biometrics nếu không cần. |
| Rút lại/đổi lựa chọn | Trạng thái mới và nhật ký xử lý. | Lưu dấu cần thiết để giải trình, theo thời hạn có căn cứ. |
| Kết thúc quan hệ | Hồ sơ lựa chọn và dữ liệu chứng minh. | Xóa hoặc hạn chế lưu theo nghĩa vụ, tránh giữ vô thời hạn. |

Đặc biệt, tài liệu thẩm quyền và thông tin quan hệ gia đình có thể là dữ liệu nhạy cảm trong bối cảnh cụ thể. Chỉ những người có nhiệm vụ mới nên xem phần cần thiết.

## 13. Chia sẻ dữ liệu của trẻ với nhà cung cấp hoặc đối tác

Một tính năng có thể cần nhà cung cấp gửi email xác nhận, lưu khóa học hoặc vận hành công cụ hỗ trợ. Nhưng chia sẻ dữ liệu sang bên nhận mới có thể thay đổi **mục đích, nơi xử lý, quyền truy cập, thời hạn và mức độ rủi ro**.

Trước khi chuyển dữ liệu của trẻ, cần làm rõ:

1. Bên nhận cần làm gì và vai trò thực tế của họ là gì?
2. Dữ liệu nào là tối thiểu, có thể dùng mã nội bộ hoặc dữ liệu tổng hợp không?
3. Căn cứ xử lý, điều kiện chia sẻ và sự đồng ý của người đại diện (khi áp dụng) có bao phủ hoạt động này không?
4. Có bên nhận phụ hoặc chuyển dữ liệu xuyên biên giới không? Những nghĩa vụ nào phát sinh?
5. Dữ liệu có thể được dùng cho marketing, huấn luyện AI hoặc phát triển sản phẩm riêng của đối tác không?
6. Ai xử lý yêu cầu rút lại, quyền chủ thể, xóa và kết thúc hợp tác?

**Một điều khoản “đối tác được sử dụng dữ liệu để cải thiện dịch vụ” quá chung chung** có thể không phản ánh mục đích thực tế và không thay thế các điều kiện pháp lý cần thiết. Với trẻ em, hệ quả từ việc công khai hoặc dùng dữ liệu để suy luận có thể kéo dài nhiều năm.

## 14. Lưu giữ, xóa và hậu quả của việc rút lại

Nếu phụ huynh hoặc người đại diện rút lại sự đồng ý theo điều kiện áp dụng, tổ chức cần tách:

- **Hoạt động đang dựa vào sự đồng ý đó**: cần được dừng hoặc xử lý theo nghĩa vụ tương ứng.
- **Dữ liệu đã thu cho mục đích đó**: đánh giá yêu cầu xóa/hạn chế, nơi lưu, bản sao và đối tác.
- **Hoạt động khác có căn cứ độc lập hợp lệ**: không tự coi rút lại cho một mục đích là xóa mọi dữ liệu, cũng không lợi dụng căn cứ khác để tiếp tục cùng một hoạt động không phù hợp.
- **Nghĩa vụ bảo quản hợp pháp**: có thể yêu cầu giữ giới hạn một số hồ sơ, cần kiểm soát mục đích và thời hạn.

### 14.1. Kiểm soát bản sao

Có thể cần rà soát database, bộ nhớ đệm, queue, kho ảnh, nhật ký, tệp xuất, môi trường test, bản sao lưu và nhà cung cấp. Các bản sao không chỉnh sửa trực tiếp cần được quản lý bằng quyền truy cập, vòng đời sao lưu và cơ chế tránh khôi phục dữ liệu đã hết hạn vào hệ thống hoạt động.

### 14.2. Không hứa xóa bằng mọi giá hoặc giữ mãi bằng chứng

Bằng chứng về sự đồng ý có thể cần lưu trong một thời hạn phù hợp để giải trình; tuy nhiên, không nên giữ nguyên ảnh giấy tờ người đại diện hoặc toàn bộ hồ sơ trẻ vô thời hạn chỉ vì một lựa chọn từng được ghi nhận. Lịch lưu giữ, sự kiện tính hạn và ngoại lệ phải được xác định theo mục đích và nghĩa vụ áp dụng.

## 15. Tình huống xuyên suốt: khóa học có học viên là trẻ em

### 15.1. Bối cảnh

Nền tảng triển khai khóa học kỹ năng số cho người học có thể chưa đủ tuổi tự quyết theo pháp luật áp dụng. Sản phẩm dự kiến:

- Tạo tài khoản để học và lưu tiến độ.
- Gửi thông báo bài tập cho người liên hệ.
- Hiển thị ảnh hoạt động nhóm trong khu vực lớp học.
- Đề xuất công khai một số ảnh trên mạng xã hội của chương trình.
- Sử dụng lịch sử tương tác để huấn luyện mô hình gợi ý.

Nhóm phát triển ban đầu định tạo một trường duy nhất:

~~~json
{
  "student_id": "TEST-CHILD-014",
  "parent_approved": true
}
~~~

**Vấn đề:** trường này không thể trả lời người nào có thẩm quyền, cho phép hoạt động nào, trong phạm vi nào, với thông báo nào và còn hiệu lực hay không. Nó cũng không thể thay việc đánh giá căn cứ cho những hoạt động **không sử dụng sự đồng ý**.

### 15.2. Phân tích từng mục đích

| Hoạt động | Câu hỏi pháp lý và nghiệp vụ | Phương án giảm rủi ro |
| --- | --- | --- |
| Tài khoản học tập | Căn cứ cung cấp dịch vụ và ai có thẩm quyền đăng ký? | Chỉ yêu cầu định danh/thuộc tính cần thiết; xác định căn cứ theo bối cảnh. |
| Lưu tiến độ | Cần những trường nào để tiếp tục bài học? | Mã học viên, bài, trạng thái phù hợp; không ghi mọi click nếu không cần. |
| Thông báo bài tập | Gửi ai, cho mục đích gì? | Tách thông báo nghiệp vụ khỏi marketing; giới hạn kênh liên hệ. |
| Ảnh trong khu vực lớp | Ai xem, có những trẻ nào trong ảnh? | Quyền xem theo lớp và thời hạn phù hợp; xử lý nhiều chủ thể. |
| Ảnh đăng công khai | Ai được nhìn, chia sẻ và tải lại? | Đánh giá riêng, lựa chọn/căn cứ phù hợp và biện pháp tránh công khai không cần. |
| Huấn luyện AI | Nội dung nào được dùng, nhà cung cấp nào tham gia? | Ưu tiên dữ liệu giả hoặc dữ liệu ít nhận diện; đánh giá mục đích mới và tác động. |

Không được mặc định rằng mục đích tạo tài khoản hợp pháp thì các mục đích còn lại đều hợp pháp hoặc đã được phụ huynh cho phép.

### 15.3. Thiết kế hành trình người dùng

**Bước 1 — Phân tích điều kiện:** xác định phạm vi luật, loại dịch vụ, độ tuổi/năng lực và căn cứ của từng hoạt động.

**Bước 2 — Giảm dữ liệu trước thu:** loại bỏ trường không cần; thiết kế lựa chọn theo từng mục đích cần sự đồng ý.

**Bước 3 — Cung cấp thông tin rõ:** người đại diện biết mục đích, phạm vi, bên nhận và quyền; trẻ có giải thích phù hợp.

**Bước 4 — Xác minh phù hợp:** kiểm tra người đưa ra lựa chọn có thẩm quyền với hoạt động được yêu cầu, ở mức tương xứng rủi ro.

**Bước 5 — Ghi nhận bằng chứng:** lưu mã mục đích, người đại diện, phương thức/kết quả xác minh, thông báo, trạng thái và thời điểm ở mức cần thiết.

**Bước 6 — Thực thi theo mục đích:** bật hoạt động đủ điều kiện, giữ mục đích chưa đủ điều kiện ở trạng thái không hoạt động.

**Bước 7 — Điều phối thay đổi:** khi rút lại, đổi người đại diện, thay bên nhận hoặc trẻ đạt điều kiện tự quyết, rà soát lại các luồng liên quan.

### 15.4. Minh họa trạng thái riêng từng mục đích

~~~json
{
  "subject_ref": "TEST-CHILD-014",
  "purposes": {
    "learning_account": {
      "basis_record_ref": "PENDING-LEGAL-REVIEW"
    },
    "optional_public_gallery": {
      "consent_status": "pending_verification"
    },
    "optional_marketing": {
      "consent_status": "denied"
    },
    "ai_training_on_student_work": {
      "basis_record_ref": "PENDING-LEGAL-REVIEW",
      "processing_enabled": false
    }
  }
}
~~~

Mẫu này cố ý không điền một căn cứ pháp lý giả định cho mọi hoạt động. **`PENDING-LEGAL-REVIEW` không có nghĩa được phép triển khai.** Việc một trạng thái không dựa vào sự đồng ý cũng cần được xác định và kiểm tra theo điều kiện áp dụng.

### 15.5. Rút lại lựa chọn đăng ảnh công khai

Giả sử người đại diện có thẩm quyền từng đưa ra lựa chọn hợp lệ cho việc đăng ảnh và sau đó rút lại. Tổ chức cần xác định bài đăng, kho ảnh, công cụ quản lý nội dung và bên nhận nào có thể kiểm soát. Cần xử lý theo quyền, điều kiện và nghĩa vụ thực tế; đồng thời không hứa rằng mọi bản sao do người ngoài đã tải xuống đều có thể thu hồi hoàn toàn.

Bài học là **thiết kế giảm công khai và quyền truy cập ngay từ đầu thường hiệu quả hơn cố thu hồi dữ liệu sau khi đã lan truyền**.

## 16. Những trường hợp phức tạp cần chuyển đánh giá

### 16.1. Trường học đăng ký tài khoản thay học sinh

Trường học có thể có chức năng tổ chức hoạt động giáo dục và những căn cứ/điều kiện xử lý riêng. Không được suy luận rằng **trường luôn đại diện cho cha mẹ** đối với mọi hoạt động, nhất là marketing, ảnh công khai hoặc dữ liệu được dùng ngoài mục đích giáo dục. Cần xem vai trò các bên, luật áp dụng, quan hệ hợp đồng/chỉ dẫn, tính cần thiết và điều kiện thông báo.

### 16.2. Trẻ không có người đại diện dễ xác minh

Thiếu tài liệu hoặc không thể liên hệ người đại diện không làm tổ chức được tự bỏ qua điều kiện xử lý. Cần có phương án hỗ trợ phù hợp và chuyển chuyên trách đánh giá; tránh tích lũy dữ liệu của trẻ trong trạng thái chờ vô thời hạn.

### 16.3. Người đại diện và trẻ có mong muốn khác nhau

Theo độ tuổi, tính chất thông tin và pháp luật áp dụng, ý chí và quyền của trẻ có thể cần được cân nhắc độc lập. Nhóm sản phẩm không nên tự áp dụng quy tắc giản đơn “người lớn luôn thắng” hoặc “trẻ luôn tự quyết”. Khi liên quan đến dữ liệu nhạy cảm, an toàn của trẻ hoặc xung đột gia đình, cần quy trình xem xét có thẩm quyền.

### 16.4. Trẻ có dữ liệu trong ảnh/bài tập do người khác gửi

Một người đại diện cho trẻ A không tự động có thẩm quyền với trẻ B và C xuất hiện trong cùng ảnh nhóm. Khi công khai hoặc chuyển bài tập có thông tin của nhiều trẻ, cần nhận diện **tất cả người có dữ liệu**, mục đích và căn cứ/điều kiện liên quan, giảm chi tiết hoặc chọn nội dung thay thế nếu cần.

### 16.5. Trẻ đạt tuổi mới khi tính năng đang hoạt động

Không tự động suy rằng trạng thái sự đồng ý cũ được tiếp tục mãi hoặc tất cả quyền của người đại diện mất ngay trong mọi bối cảnh. Cần xác định quy tắc chuyển tiếp thực tế, quyền và nghĩa vụ theo luật, thông tin cần cung cấp cho người học và cách xử lý các hoạt động tiếp tục.

## 17. Đánh giá tác động quyền riêng tư

Các hệ thống xử lý dữ liệu trẻ em có thể cần mức cân nhắc cao hơn, nhất là khi có:

- Theo dõi hành vi lâu dài, dữ liệu vị trí chính xác hoặc nhận diện sinh trắc học.
- Dữ liệu sức khỏe, hoàn cảnh gia đình hoặc thông tin dễ gây kỳ thị.
- Gợi ý hoặc chấm điểm dẫn tới quyết định ảnh hưởng đáng kể đến cơ hội học tập.
- Công khai hình ảnh, vị trí hoặc thông tin liên hệ của trẻ.
- Chia sẻ cho nhiều đối tác, đưa dữ liệu vào mô hình AI hoặc chuyển sang phạm vi pháp lý khác.
- Khó đáp ứng yêu cầu rút lại, xóa hoặc ngăn kết quả suy luận sai.

Một đánh giá tác động phù hợp xem **mục đích, sự cần thiết, quyền của trẻ, nguy cơ gây hại, phương án ít dữ liệu hơn, biện pháp bảo vệ và rủi ro còn lại**. Việc bắt buộc đánh giá, mẫu hồ sơ và thẩm quyền quyết định phải được xác định theo quy định áp dụng. **Không dùng một checkbox có người đại diện tích chọn để bỏ qua đánh giá tác động khi thực tế có rủi ro cao.**

## 18. Trách nhiệm của các bên

| Nhóm vai trò | Công việc chính | Bằng chứng cần có |
| --- | --- | --- |
| Chủ sản phẩm/nghiệp vụ | Xác định mục đích, tính năng tùy chọn và những nhóm trẻ bị ảnh hưởng. | Mô tả hoạt động, phạm vi dữ liệu và quyết định thiết kế. |
| Phụ trách quyền riêng tư/pháp lý | Xác định luật, căn cứ, thẩm quyền đại diện, nghĩa vụ và đánh giá tác động. | Hồ sơ phân tích, yêu cầu bổ sung và điều kiện chấp thuận. |
| Thiết kế sản phẩm/UX | Thông tin dễ hiểu, lựa chọn thực chất, khả năng thay đổi/rút lại. | Luồng giao diện, nội dung thông báo, kiểm thử khả năng hiểu. |
| Kỹ sư phần mềm/dữ liệu | Quản lý trạng thái lựa chọn, enforcement, API, luồng chia sẻ, log, xóa. | Schema, kiểm thử backend, bản đồ dữ liệu. |
| Bảo mật | Bảo vệ tài khoản người đại diện, hồ sơ xác minh và dữ liệu trẻ. | Rà soát quyền, kiểm tra bảo vệ và ứng phó sự cố. |
| Nhóm vận hành/hỗ trợ | Giải quyết trường hợp xác minh lỗi, tranh chấp, yêu cầu quyền. | Quy trình có đầu mối và lịch sử xử lý phù hợp. |
| Quản lý nhà cung cấp | Kiểm tra bên nhận, điều kiện sử dụng tiếp, thời hạn và kết thúc hợp tác. | Hồ sơ bên nhận, thỏa thuận và phương án phối hợp. |

Đội sản phẩm không nên tự gán ngưỡng tuổi hoặc phương thức xác minh hợp lệ khi chưa có căn cứ. Nhóm pháp lý cũng không thể thay nhóm kỹ thuật thực thi sự thay đổi trạng thái trên toàn bộ hệ thống.

## 19. Những sai lầm phổ biến

| Sai lầm | Vì sao không phù hợp | Hướng xử lý |
| --- | --- | --- |
| "Chỉ cần một checkbox cha mẹ đồng ý mọi thứ." | Không xác định đúng phạm vi, mục đích và điều kiện. | Tách hoạt động, đánh giá căn cứ và ghi lựa chọn theo mục đích. |
| "Một ngưỡng tuổi áp dụng cho toàn bộ quốc gia và sản phẩm." | Quy định và điều kiện có thể khác theo luật, vai trò, hoạt động. | Xác định khung áp dụng và duy trì quy tắc có kiểm soát. |
| "Ai nhập email phụ huynh cũng là người đại diện." | Email không chứng minh quan hệ hoặc thẩm quyền. | Xác minh tương xứng với rủi ro và bối cảnh. |
| "Cứ thu ảnh giấy tờ để chắc chắn." | Tạo thêm dữ liệu nhạy cảm và rủi ro lưu giữ. | Chọn phương thức cần thiết, giảm dữ liệu chứng minh. |
| "Trường học dùng dịch vụ nên đồng ý thay mọi phụ huynh." | Vai trò giáo dục không mặc nhiên mở rộng tới mục đích khác. | Đánh giá riêng căn cứ, thẩm quyền và điều kiện cho từng mục đích. |
| "Phụ huynh muốn xem gì cũng phải cung cấp." | Có thể xung đột quyền riêng tư hoặc lợi ích của trẻ. | Xác minh quyền, phạm vi, ngoại lệ và an toàn của trẻ. |
| "Trẻ đủ tuổi thì tự động kế thừa sự đồng ý cũ." | Căn cứ, quyền và phạm vi có thể cần đánh giá lại. | Có quy trình chuyển tiếp và thông báo khi cần. |
| "Bỏ nút đồng ý là đã rút lại ở mọi hệ thống." | Queue, đối tác hoặc bản sao có thể còn xử lý. | Điều phối theo mục đích, bên nhận, lưu giữ và xóa. |
| "Chỉ cần bảo mật tốt, mục đích nào cũng được." | Bảo mật không thay cho căn cứ, tính cần thiết hoặc minh bạch. | Gắn thiết kế quyền riêng tư với hoạt động xử lý thực. |
| "Cứ đăng ảnh rồi xóa nếu bị phản đối." | Dữ liệu công khai có thể bị sao chép không kiểm soát. | Hạn chế công khai từ đầu, đánh giá quyền và cách dùng. |

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Nền tảng chỉ ghi `parent_consented=true`. Tại sao chưa đủ?

**Gợi ý:** Không biết ai có thẩm quyền, cho mục đích nào, với thông báo và phiên bản nào, phạm vi nào, còn hiệu lực không, có bằng chứng xác minh và rút lại không.

**Câu 2.** Có nên áp dụng cùng một ngưỡng tuổi xin đồng ý cho mọi người dùng trên thế giới không?

**Gợi ý:** Không. Phải xác định pháp luật, bối cảnh dịch vụ, hoạt động, năng lực tự quyết và tư cách đại diện.

**Câu 3.** Một trẻ nhập email người lớn rồi OTP được xác nhận. Điều này có tự chứng minh người đó có quyền đại diện không?

**Gợi ý:** Không. Xác minh kiểm soát kênh liên hệ khác với xác minh tư cách pháp lý, nhất là ở hoạt động rủi ro cao.

**Câu 4.** Cha mẹ đồng ý tạo tài khoản để con học. Công ty có thể tự động đăng ảnh trẻ lên mạng xã hội không?

**Gợi ý:** Không thể suy ra. Công khai ảnh là mục đích/phạm vi mới cần đánh giá riêng căn cứ, thẩm quyền, tính cần thiết, rủi ro và điều kiện minh bạch.

**Câu 5.** Người đại diện rút lại lựa chọn marketing. Có cần xóa ngay toàn bộ hồ sơ học tập không?

**Gợi ý:** Không mặc nhiên. Cần dừng luồng phụ thuộc lựa chọn đó và đánh giá dữ liệu liên quan, trong khi hoạt động khác có căn cứ hợp lệ/ngoại lệ phù hợp được xử lý riêng.

**Câu 6.** Người đại diện yêu cầu xem nhật ký riêng tư của trẻ nhưng có tranh chấp thẩm quyền. Nhóm hỗ trợ nên làm gì?

**Gợi ý:** Hạn chế tiết lộ khi chưa rõ, xác minh quyền, đánh giá quyền riêng tư và lợi ích của trẻ, chuyển chuyên trách theo quy trình.

**Câu 7.** Tại sao giữ ảnh giấy tờ của mọi phụ huynh mãi mãi có thể trái nguyên tắc tối thiểu hóa?

**Gợi ý:** Đây là dữ liệu cá nhân bổ sung, có thể không cần giữ nguyên bản sau khi xác minh; cần mục đích, thời hạn và biện pháp phù hợp.

**Câu 8.** Khi trẻ đạt điều kiện tự quyết theo luật, cần xem xét gì với lựa chọn cũ?

**Gợi ý:** Căn cứ tiếp tục xử lý, quyền của trẻ, thẩm quyền người đại diện, thông báo hoặc lựa chọn mới nếu cần và các luồng đang hoạt động.

**Câu 9.** Vì sao bài tập nhóm chứa hình ảnh nhiều trẻ cần kiểm tra nhiều chủ thể dữ liệu?

**Gợi ý:** Một người gửi hoặc một người đại diện không tự quyết thay cho tất cả người xuất hiện trong tài liệu.

## 21. Checklist áp dụng trong sản phẩm

Trước khi triển khai chức năng xử lý dữ liệu của trẻ có liên quan đến sự đồng ý:

- [ ] Đã xác định từng mục đích cụ thể, dữ liệu cần thiết và nhóm trẻ bị ảnh hưởng.
- [ ] Đã xác định luật, phạm vi lãnh thổ, vai trò các bên và điều kiện theo độ tuổi/năng lực.
- [ ] Đã xác định liệu hoạt động thực sự dựa vào sự đồng ý hay một căn cứ khác theo luật áp dụng.
- [ ] Đã xác định ai có thẩm quyền đại diện và những ngoại lệ/tranh chấp phải xử lý.
- [ ] Đã chọn phương thức xác minh tương xứng, tránh thu thập tài liệu nhạy cảm không cần.
- [ ] Đã xây thông báo dễ hiểu cho người đại diện và, khi phù hợp, cho trẻ.
- [ ] Các mục đích tùy chọn được phân tách; không gộp hoặc mặc định bật vô căn cứ.
- [ ] Có hồ sơ lựa chọn theo mã mục đích, phiên bản thông báo, kết quả xác minh và thời điểm phù hợp.
- [ ] Backend kiểm tra điều kiện và trạng thái trước khi thực hiện mục đích phụ thuộc sự đồng ý.
- [ ] Có luồng thay đổi/rút lại được thực thi trên API, queue, kho phân tích và bên nhận liên quan.
- [ ] Có quy trình xử lý khi tư cách đại diện thay đổi, trẻ đạt điều kiện tự quyết hoặc phát sinh tranh chấp.
- [ ] Có kênh thực hiện quyền cá nhân và biện pháp bảo vệ quyền riêng tư của trẻ khi người khác yêu cầu truy cập.
- [ ] Các luồng chia sẻ, nhà cung cấp và mục đích dùng tiếp được đánh giá.
- [ ] Thời hạn/tiêu chí lưu, xóa hoặc hạn chế xử lý được xác định cho dữ liệu trẻ và bằng chứng đại diện.
- [ ] Có sàng lọc và đánh giá tác động quyền riêng tư khi tính chất/rủi ro hoặc luật yêu cầu.
- [ ] Có người chịu trách nhiệm, hồ sơ quyết định và điều kiện đánh giá lại khi thay đổi.

Checklist là công cụ hỗ trợ nhận diện khoảng trống, **không phải chứng nhận tuân thủ pháp luật**. Không tự ý bật hoạt động cần điều kiện chưa được xác minh chỉ vì giao diện đã có ô tích.

## 22. Kết luận

**Sự đồng ý của phụ huynh hoặc người đại diện chỉ có ý nghĩa khi đúng người có thẩm quyền, đúng mục đích, đúng bối cảnh và được quản lý theo điều kiện pháp luật áp dụng.** Trẻ em vẫn là chủ thể dữ liệu với quyền và lợi ích riêng; quyền đại diện không đồng nghĩa một giấy phép vô hạn đối với mọi thông tin và hoạt động xử lý trong hiện tại hoặc tương lai.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, thiết kế tốt bắt đầu từ việc xác định mục đích và căn cứ, giảm thu thập, minh bạch phù hợp độ tuổi, xác minh tương xứng, ghi nhận lựa chọn, thực thi quyền, kiểm soát chia sẻ, đặt hạn lưu/xóa và đánh giá tác động. Sự đồng ý không nằm yên trên một biểu mẫu: nó cần được phản ánh trong toàn bộ hệ thống và đánh giá lại khi người có quyền quyết định hoặc phạm vi xử lý thay đổi.

**Trước khi yêu cầu một phụ huynh hoặc người đại diện nhấn “Đồng ý”, hãy hỏi: “Ai thực sự có thẩm quyền, họ đang cho phép đúng hoạt động nào, trẻ được bảo vệ ra sao và chúng ta xử lý thế nào khi lựa chọn thay đổi?”**
