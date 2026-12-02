# Dữ liệu của người khác xuất hiện trong đầu vào

Một người dùng mở yêu cầu hỗ trợ và đính kèm ảnh chụp màn hình lỗi. Trong ảnh có tên, email và nội dung trao đổi của đồng nghiệp. Người gửi yêu cầu chỉ muốn sửa lỗi, nhưng hệ thống nhận được dữ liệu cá nhân của **một người khác**. Tình huống tương tự xảy ra khi nhân viên giới thiệu ứng viên, khách hàng nhập số điện thoại người nhận hàng, học viên tải bài tập nhóm hoặc người dùng đưa biên bản cuộc họp vào công cụ AI.

Trong chương **Chủ thể và phạm vi dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**, bài học này giải thích cách nhận diện và bảo vệ dữ liệu cá nhân thuộc về người không trực tiếp cung cấp đầu vào. Đây là nền tảng để thiết kế bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu: xác định mục đích, thu thập tối thiểu, minh bạch, thực hiện quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện dữ liệu của **người thứ ba** xuất hiện trực tiếp hoặc gián tiếp trong các loại đầu vào.
2. Phân biệt vai trò **người gửi đầu vào**, **chủ thể dữ liệu được nhắc tới** và **tổ chức tiếp nhận/xử lý**.
3. Hiểu vì sao việc người gửi có quyền sử dụng một dịch vụ không tự động cho phép tổ chức dùng dữ liệu của người khác cho mọi mục đích.
4. Đánh giá sự cần thiết, căn cứ xử lý, nghĩa vụ minh bạch, quyền truy cập, chia sẻ và lưu giữ đối với dữ liệu bên thứ ba.
5. Thiết kế biện pháp *Privacy by Design* cho biểu mẫu, tệp đính kèm, ảnh, nhật ký, kho tìm kiếm và hệ thống xử lý AI.
6. Xử lý tình huống nhận được dữ liệu của người khác ngoài dự kiến và tiếp nhận yêu cầu quyền riêng tư từ một người không có tài khoản.

## 2. Đầu vào không chỉ nói về người đang nhập

### 2.1. Ba vai trò dễ bị nhầm

Trong một lần gửi dữ liệu, cần phân biệt:

| Vai trò | Ví dụ trong yêu cầu hỗ trợ | Điều cần chú ý |
| --- | --- | --- |
| **Người gửi đầu vào** | Nhân viên A gửi ảnh chụp lỗi. | A là người thao tác, có thể không phải người mà mọi dữ liệu trong ảnh liên quan đến. |
| **Người khác có dữ liệu xuất hiện** | Đồng nghiệp B có email và nội dung hội thoại trong ảnh. | B vẫn có thể là chủ thể dữ liệu, dù chưa từng gửi yêu cầu hoặc tạo tài khoản tại hệ thống hỗ trợ. |
| **Tổ chức tiếp nhận và các bên xử lý** | Bộ phận hỗ trợ, nền tảng lưu vé hỗ trợ, nhà cung cấp công cụ. | Các bên phải làm rõ vai trò, mục đích, phạm vi sử dụng và biện pháp bảo vệ dữ liệu mà họ thực sự xử lý. |

Một người có thể giữ nhiều vai trò ở các thời điểm khác nhau. Người nhận hàng có thể vừa là chủ thể dữ liệu trong đơn hàng do người khác đặt, vừa là khách hàng trực tiếp của dịch vụ ở một giao dịch khác. **Vai trò được xác định theo hoạt động xử lý cụ thể**, không chỉ theo trạng thái “có tài khoản” hay “không có tài khoản”.

### 2.2. “Đầu vào” bao gồm những gì?

Đầu vào là mọi dữ liệu đi vào một quy trình hoặc hệ thống, kể cả thông tin người dùng không cố ý cung cấp. Nó có thể đến từ biểu mẫu, API, đồng bộ dữ liệu, nhập hàng loạt, tệp đính kèm hoặc nội dung tự do.

| Kênh đầu vào | Dữ liệu của người khác có thể xuất hiện | Cách lọt vào hệ thống |
| --- | --- | --- |
| Biểu mẫu giao hàng | Tên, địa chỉ, số điện thoại người nhận | Khách hàng mua quà cho người khác. |
| Phiếu hỗ trợ | Email, tên, mã nhân viên hoặc nội dung trao đổi của đồng nghiệp | Ảnh chụp màn hình, đoạn chat được sao chép. |
| Email và lịch họp | Danh sách người nhận, người tham dự, nội dung nhắc tới người khác | Chuyển tiếp email hoặc đồng bộ lịch. |
| Hồ sơ ứng tuyển | Thông tin ứng viên, người giới thiệu, người tham chiếu | Nhân viên gửi CV hoặc hồ sơ giới thiệu. |
| Bài tập nhóm | Họ tên thành viên, phản hồi, điểm đánh giá | Một học viên nộp bài đại diện cả nhóm. |
| Ảnh, video, âm thanh | Hình ảnh, giọng nói, vị trí, lời nói của người có mặt | Tệp ghi hình hoặc ghi âm có nhiều người. |
| Hồ sơ khám chữa bệnh hoặc người phụ thuộc | Thông tin về thân nhân, người liên hệ khẩn cấp | Hồ sơ do bệnh nhân hoặc người chăm sóc điền. |
| Bảng tính và dữ liệu nhập hàng loạt | Thông tin nhiều khách hàng, nhân viên, đối tác | Đồng bộ CRM, bảng chấm công, danh bạ. |
| API, nhật ký, dữ liệu sự kiện | Mã người dùng, địa chỉ IP, các tham chiếu đến tài khoản khác | Tích hợp hệ thống hoặc gửi thông tin lỗi. |
| Đầu vào công cụ AI | Tên, nội dung trao đổi, đánh giá năng lực, hình ảnh của người khác | Người dùng dán tài liệu, câu hỏi hoặc tải tệp lên. |

Việc người gửi nhập dữ liệu vào một trường tên “Mô tả vấn đề” không làm dữ liệu mất tính cá nhân. Một chuỗi văn bản tự do có thể chứa nhiều người, nhiều loại dữ liệu và nhiều mục đích xử lý khác nhau.

### 2.3. Dữ liệu của người khác có thể hiện diện gián tiếp

Không chỉ tên và số điện thoại mới khiến người thứ ba bị ảnh hưởng. Một mã tài khoản trong nhật ký hệ thống, lịch trình di chuyển của đồng nghiệp, nhận xét về một nhân viên hay dữ liệu suy luận như “người X có nguy cơ nghỉ việc” cũng có thể là dữ liệu cá nhân nếu liên hệ được đến người cụ thể.

Đôi khi thông tin liên quan đến **nhiều người cùng lúc**: bản ghi cuộc gọi có giọng nói của hai bên; cuộc trò chuyện chứa nội dung người A gửi cho người B; một mối quan hệ gia đình làm lộ thông tin cả người khai và thân nhân. Không nên gắn nhãn “chỉ dữ liệu của người gửi” cho toàn bộ bản ghi mà chưa xem xét các bên liên quan.

## 3. Vì sao đây là vấn đề quyền riêng tư?

### 3.1. Người gửi có thể chưa đại diện cho người được nhắc tới

Người dùng có thể có lý do hợp lý để cung cấp dữ liệu của người khác, chẳng hạn thông tin người nhận hàng hoặc một bằng chứng để báo cáo sự cố. Tuy nhiên, cần tách biệt các câu hỏi:

1. Người gửi có được phép cung cấp thông tin trong tình huống này không?
2. Tổ chức có mục đích và căn cứ phù hợp để **tiếp nhận** thông tin đó không?
3. Tổ chức có được phép **dùng tiếp, phân tích, chia sẻ hoặc lưu lâu hơn** cho những mục đích khác không?
4. Những người có dữ liệu xuất hiện cần được thông báo hoặc có cơ chế thực hiện quyền như thế nào?

Không nên suy luận rằng việc người dùng nhấn “Gửi”, chấp nhận điều khoản dịch vụ hoặc xác nhận “Tôi có quyền tải tệp lên” là **sự đồng ý của tất cả người có dữ liệu** trong tệp. Trách nhiệm và căn cứ xử lý cần được xác định theo pháp luật và hoạt động thực tế. Sự đồng ý không phải là căn cứ duy nhất trong mọi hệ thống pháp luật, và không phải hoạt động xử lý nào cũng có thể hoặc nên dựa vào sự đồng ý.

### 3.2. Người thứ ba có thể không biết dữ liệu của mình đã được chuyển đi

Khác với người trực tiếp đăng ký tài khoản, người có dữ liệu xuất hiện trong đầu vào thường không nhìn thấy biểu mẫu, thông báo hoặc chính sách của dịch vụ. Họ có thể không biết:

- Ai đang lưu hoặc sử dụng thông tin liên quan đến mình.
- Thông tin được chuyển đến nhà cung cấp hoặc quốc gia nào.
- Dữ liệu được giữ trong bao lâu và có tiếp tục dùng để huấn luyện, phân tích hoặc tạo quyết định hay không.
- Nên liên hệ đâu để hỏi, yêu cầu chỉnh sửa hoặc thực hiện quyền khác khi pháp luật áp dụng cho phép.

Việc tiếp nhận gián tiếp có thể phát sinh nghĩa vụ minh bạch riêng, bao gồm thời điểm và cách thức cung cấp thông tin hoặc các ngoại lệ theo quy định áp dụng. Vì vậy, không thể xem thông báo dành cho người gửi là câu trả lời tự động cho mọi trường hợp có người thứ ba.

### 3.3. Tác động có thể xảy ra ngoài dự tính của cả người gửi

Một tấm ảnh có tên bệnh nhân được tải lên để báo lỗi giao diện có thể bị lập chỉ mục tìm kiếm, đưa vào kho phân tích hoặc xuất hiện trong bản sao lưu. Nếu về sau ảnh được dùng làm ví dụ đào tạo nội bộ, dữ liệu đã đi xa khỏi mục đích “sửa lỗi” ban đầu.

Rủi ro tăng khi dữ liệu:

- Có mức độ riêng tư cao, như sức khỏe, sinh trắc học, tài chính hoặc thông tin về trẻ em.
- Có thể ảnh hưởng đến nghề nghiệp, học tập, uy tín hoặc quyền lợi của người được nhắc tới.
- Có quy mô lớn hoặc nhiều nguồn có thể kết hợp.
- Được chia sẻ rộng, công khai hoặc chuyển cho nhà cung cấp phụ trợ.
- Được dùng để suy luận, chấm điểm hoặc hỗ trợ quyết định về một cá nhân.

Phân loại “nhạy cảm” theo pháp luật không hoàn toàn giống nhau ở mọi nơi. Khi gặp trường hợp có tác động đáng kể, nên đánh giá rủi ro dựa trên nội dung thực tế và nghĩa vụ áp dụng, không chỉ dựa trên một nhãn kỹ thuật.

## 4. Nhận diện phạm vi dữ liệu và chủ thể liên quan

### 4.1. Xác định ai xuất hiện trong dữ liệu

Đối với nội dung tự do hoặc tài liệu đính kèm, một bản ghi có thể liên quan đồng thời đến:

- Người tải lên hoặc tạo tài liệu.
- Người được nhắc đến bằng tên, ảnh, giọng nói, địa chỉ hoặc mã định danh.
- Người bị mô tả thông qua quan hệ, hành vi hoặc đánh giá.
- Người có dữ liệu xuất hiện trong siêu dữ liệu (*metadata*), như tác giả tệp, người sửa gần nhất, danh sách người tham dự.

Ví dụ, một tệp PDF báo cáo sự cố có thể che tên trong phần thân nhưng vẫn giữ email người tạo tài liệu trong thuộc tính tệp. Do đó, rà soát dữ liệu cá nhân cần tính đến **nội dung hiển thị, dữ liệu ẩn, thuộc tính tệp và dữ liệu được hệ thống tạo thêm**.

### 4.2. Tách đầu vào cần thiết khỏi thông tin đi kèm

Một yêu cầu hỗ trợ như “Lỗi đăng nhập xảy ra khi mở trang X” có thể chỉ cần mã lỗi, phiên bản ứng dụng và bước tái hiện. Phần trò chuyện riêng tư hoặc danh sách liên hệ lọt vào ảnh chụp thường không cần thiết.

Có thể phân loại dữ liệu thành ba nhóm:

| Nhóm | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Cần thiết cho mục đích đã xác định** | Mã lỗi và màn hình thể hiện lỗi. | Tiếp nhận trong phạm vi cần thiết, bảo vệ và lưu theo quy tắc phù hợp. |
| **Liên quan nhưng có thể giảm chi tiết** | Họ tên nhân viên trên màn hình lỗi khi chỉ cần mã tài khoản giả lập. | Che hoặc thay thế định danh nếu vẫn giải quyết được vấn đề. |
| **Không liên quan hoặc vượt mục đích** | Số điện thoại cá nhân của đồng nghiệp nằm bên cạnh ảnh lỗi. | Tránh thu ngay từ đầu; nếu đã nhận, xử lý bằng quy trình giảm thiểu, chỉnh sửa hoặc xóa phù hợp. |

Phân loại này là bước xác định phạm vi xử lý; nó không tự trả lời mọi câu hỏi về căn cứ pháp lý, thời hạn lưu giữ hoặc quyền của chủ thể dữ liệu.

### 4.3. Khi nào cần đánh giá lại?

Đánh giá lại khi đầu vào được tái sử dụng cho mục đích mới, chuyển sang kho khác, chia sẻ thêm bên nhận, bổ sung công cụ AI, kết hợp với dữ liệu khác hoặc mở rộng nhóm người có thể truy cập. Dữ liệu trước đây ít rủi ro có thể trở nên dễ nhận diện hoặc gây tác động lớn sau khi được liên kết.

## 5. Bảy câu hỏi trước khi thu thập hoặc dùng dữ liệu của người khác

| Câu hỏi | Mục đích kiểm tra | Ví dụ quyết định |
| --- | --- | --- |
| **1. Ai có dữ liệu xuất hiện?** | Nhận diện đúng các chủ thể, gồm người không dùng hệ thống. | Phân biệt người gửi yêu cầu với đồng nghiệp xuất hiện trong ảnh. |
| **2. Vì sao cần dữ liệu này?** | Xác định mục đích cụ thể và hợp lý. | Chỉ cần mã lỗi và tình trạng phiên để sửa lỗi. |
| **3. Có thể giảm dữ liệu không?** | Hạn chế thu thập không cần thiết. | Hướng dẫn cắt ảnh hoặc che email trước khi gửi. |
| **4. Căn cứ xử lý và nghĩa vụ minh bạch là gì?** | Làm rõ điều kiện pháp lý và kỳ vọng của người được nhắc đến. | Xem xét căn cứ nhận thông tin người nhận hàng và cách thông báo phù hợp. |
| **5. Ai được truy cập hoặc nhận tiếp?** | Kiểm soát người dùng nội bộ, nhà cung cấp, nơi chuyển dữ liệu. | Chỉ nhân viên hỗ trợ có nhiệm vụ được xem tệp. |
| **6. Giữ đến bao giờ và xóa ra sao?** | Tránh lưu vô thời hạn và kiểm soát bản sao. | Áp dụng lịch lưu giữ của hồ sơ hỗ trợ và quy trình xử lý tệp đính kèm. |
| **7. Người liên quan yêu cầu gì được?** | Chuẩn bị thực hiện quyền theo quy định áp dụng. | Có kênh tiếp nhận yêu cầu của người chưa có tài khoản. |

Nếu chưa trả lời được một câu hỏi quan trọng, nhóm sản phẩm nên làm rõ phạm vi và liên hệ bộ phận phụ trách quyền riêng tư trước khi mở rộng xử lý.

## 6. Quy trình kiểm soát từ đầu vào đến khi xóa

~~~mermaid
flowchart TD
    A["Người dùng gửi biểu mẫu, ảnh, tệp hoặc yêu cầu AI"] --> B["Hiển thị hướng dẫn giảm dữ liệu bên thứ ba"]
    B --> C["Tiếp nhận có kiểm soát"]
    C --> D{"Có dữ liệu cá nhân của người khác?"}
    D -- "Có hoặc chưa rõ" --> E["Đánh giá sự cần thiết, mục đích và căn cứ xử lý"]
    D -- "Không" --> F["Xử lý theo phân loại dữ liệu phù hợp"]
    E --> G{"Dữ liệu có cần cho mục đích?"}
    G -- "Không" --> H["Giảm thiểu, che hoặc xóa theo quy trình"]
    G -- "Có" --> I["Phân quyền, bảo vệ, thông báo và quản lý chia sẻ"]
    I --> J["Giải quyết yêu cầu hợp lệ; kiểm tra thời hạn lưu"]
    H --> K["Ghi nhận quyết định và kiểm tra bản sao liên quan"]
    J --> K
    F --> K
~~~

Sơ đồ trên mô tả quy trình quản trị. Trong triển khai thật, một số bước kiểm tra sẽ diễn ra đồng thời, và nghĩa vụ thông báo hoặc thời hạn xử lý yêu cầu cần tuân theo quy định cụ thể.

### 6.1. Trước khi người dùng gửi

Biện pháp hiệu quả nhất thường nằm ở thiết kế giao diện:

- Giải thích rõ mục đích cần thông tin và đưa ví dụ đầu vào phù hợp.
- Với trường mô tả tự do, nhắc người dùng tránh nhập thông tin cá nhân không cần thiết của người khác.
- Với ảnh/tệp đính kèm, cho phép xem trước, cắt ảnh hoặc che phần không liên quan.
- Cung cấp trường chuyên dụng khi thật sự cần dữ liệu người nhận hoặc người liên hệ, tránh gom mọi thông tin vào phần ghi chú.
- Không mặc định đồng bộ toàn bộ danh bạ, lịch hay hộp thư nếu chức năng chỉ cần một mục chọn.

Các hướng dẫn này giảm rủi ro nhưng không thể chuyển hết trách nhiệm cho người nhập. Tổ chức vẫn cần kiểm soát những dữ liệu thực tế đã được nhận.

### 6.2. Khi tiếp nhận

Hệ thống cần đánh giá phạm vi dữ liệu và giới hạn truy cập sớm nhất có thể theo khả năng của quy trình. Dữ liệu trong tệp có thể cần bảo vệ cả khi chưa phân tích nội dung. Cần cân nhắc:

- Kiểm tra loại tệp và hạn chế quyền tải xuống.
- Phân quyền theo vụ việc, tránh đưa toàn bộ tệp vào nơi nhiều người có thể xem.
- Phát hiện mẫu dữ liệu định danh khi phù hợp và thiết lập bước rà soát.
- Bảo vệ bản sao, tệp tạm, chỉ mục tìm kiếm và bản xuất báo cáo.
- Ghi nhận thao tác xử lý ở mức cần thiết, không tạo thêm nhật ký chứa nguyên văn dữ liệu riêng tư.

Các công cụ nhận diện tự động có thể **bỏ sót, nhận nhầm hoặc hiểu sai ngữ cảnh**. Không nên coi kết quả quét mẫu là căn cứ duy nhất để kết luận tệp không chứa dữ liệu của người khác.

### 6.3. Khi dùng dữ liệu

Chỉ dùng dữ liệu trong phạm vi mục đích và căn cứ đã được đánh giá. Một phiếu hỗ trợ có thể cần được nhân viên kỹ thuật xem để sửa lỗi, nhưng không vì thế mà được tự động công khai làm tài liệu hướng dẫn hoặc nhập nguyên văn vào một dịch vụ phân tích bên ngoài.

Khi cần chia sẻ nội bộ, có thể tạo một bản đã loại bỏ thông tin không liên quan. Khi chuyển cho nhà cung cấp, cần xác định họ nhận trường nào, để làm gì, theo vai trò nào, bảo vệ ra sao và có được sử dụng cho mục đích riêng hay không.

### 6.4. Khi lưu giữ và kết thúc xử lý

Đầu vào có thể xuất hiện trong cơ sở dữ liệu chính, kho tệp, nhật ký, bản sao lưu, dữ liệu huấn luyện/thử nghiệm, chỉ mục tìm kiếm và dữ liệu xuất cho đối tác. Cần lập bản đồ các nơi đó để có thời hạn lưu giữ và quy trình xóa hoặc ẩn danh phù hợp.

Nếu một trường không cần thiết đã được lưu ngoài dự kiến, việc xóa phải cân nhắc các nghĩa vụ giữ lại hợp pháp, bản sao và hệ thống nhận tiếp. Không nên hứa rằng “xóa tại màn hình là xóa ngay ở mọi nơi” khi kiến trúc chưa hỗ trợ điều đó.

## 7. Một số tình huống thường gặp

### Tình huống A: Ảnh chụp màn hình chứa hội thoại của đồng nghiệp

**Bối cảnh:** Nhân viên hỗ trợ nhận ảnh lỗi có phần thông báo ứng dụng và cửa sổ chat bên cạnh. Cửa sổ chat hiển thị tên cùng số điện thoại đồng nghiệp.

**Phân tích:** Bộ phận kỹ thuật cần thấy thông báo lỗi, không cần biết số điện thoại hoặc nội dung trò chuyện. Đồng nghiệp trong ảnh là người có dữ liệu cá nhân xuất hiện dù họ không phải người yêu cầu hỗ trợ.

**Cách xử lý:** Hướng dẫn người gửi cắt ảnh hoặc che vùng chat. Nếu tệp đã vào hệ thống, giảm phạm vi người xem, cân nhắc thay bằng bản đã xử lý và xử lý bản gốc theo chính sách phù hợp. Kiểm tra xem tệp đã bị đưa vào bản xuất, chỉ mục hoặc công cụ hỗ trợ khác chưa.

### Tình huống B: Người dùng điền thông tin người nhận hàng

**Bối cảnh:** Khách hàng mua quà cho bạn và nhập họ tên, số điện thoại, địa chỉ của người nhận.

**Phân tích:** Những trường này có thể cần để giao hàng. Người nhận là một chủ thể dữ liệu riêng; hoạt động xử lý của tổ chức cần được xác định rõ, bao gồm mục đích giao hàng và các bên nhận thông tin.

**Cách xử lý:** Chỉ yêu cầu thông tin cần cho giao hàng, thông báo phù hợp, giới hạn người truy cập và nhà vận chuyển được nhận, đặt thời hạn lưu và có kênh hỗ trợ người nhận. Không dùng thông tin người nhận để thêm họ vào danh sách marketing chỉ vì người mua đã hoàn tất đơn hàng.

### Tình huống C: Nhân viên chuyển tiếp CV của ứng viên

**Bối cảnh:** Một nhân viên giới thiệu người quen bằng cách gửi CV vào hệ thống tuyển dụng. CV có thông tin liên hệ của ứng viên và người tham chiếu.

**Phân tích:** Ứng viên có thể chưa tương tác với công ty; người tham chiếu có thể càng chưa biết việc họ được nêu tên. Mục đích đánh giá ứng viên và mục đích liên hệ người tham chiếu không nhất thiết trùng nhau.

**Cách xử lý:** Thiết kế quy trình giới thiệu có thông tin hướng dẫn rõ ràng cho người gửi; đánh giá căn cứ và nghĩa vụ thông báo đối với ứng viên, người tham chiếu; hạn chế xem hồ sơ và kiểm soát lúc nào việc liên hệ tham chiếu là cần thiết. Không tự động sử dụng dữ liệu để xây dựng hồ sơ tiếp thị hoặc chia sẻ cho bộ phận không liên quan.

### Tình huống D: Bài tập nhóm có nhận xét về thành viên

**Bối cảnh:** Người học nộp bảng tính có tên thành viên và cột “điểm đóng góp”. Giáo viên hoặc quản lý xem tệp.

**Phân tích:** Đây có thể là dữ liệu về từng thành viên, bao gồm đánh giá chủ quan. Một người nộp bài không mặc nhiên đại diện cho kỳ vọng hoặc quyền của các thành viên còn lại.

**Cách xử lý:** Làm rõ mục đích thu thập và người xem, giới hạn mức chi tiết, có cách phản hồi khi nhận xét không chính xác và phân quyền báo cáo. Tránh đưa điểm đánh giá cá nhân lên bảng công khai nếu không có căn cứ và nhu cầu phù hợp.

### Tình huống E: Dán biên bản họp vào công cụ AI

**Bối cảnh:** Người dùng muốn AI tóm tắt cuộc họp nên dán biên bản có họ tên, email, phát biểu và nhận xét về đồng nghiệp.

**Phân tích:** Dữ liệu của người khác đã trở thành đầu vào của một hệ thống xử lý bổ sung. Cần làm rõ công cụ được phép dùng trong phạm vi nào, nhà cung cấp có thể truy cập hoặc dùng dữ liệu cho mục đích riêng không, thông tin nào thực sự cần cho bản tóm tắt và kết quả sẽ được chuyển cho ai.

**Cách xử lý:** Ưu tiên công cụ đã được tổ chức phê duyệt cho loại dữ liệu đó; bỏ hoặc thay thế định danh không cần thiết; hạn chế nội dung nhạy cảm; rà soát điều kiện xử lý, lưu giữ và chia sẻ; không tự ý đưa tài liệu chứa thông tin người khác lên một dịch vụ không được phép sử dụng trong công việc.

Ví dụ yêu cầu sau có thể giảm dữ liệu so với việc đưa nguyên bản biên bản:

~~~text
Hãy tóm tắt các quyết định và công việc tiếp theo từ ghi chú
đã loại bỏ họ tên, email, số điện thoại và nhận xét cá nhân.
Chỉ trả về đầu việc, người phụ trách theo mã vai trò và hạn hoàn thành.
~~~

Việc thay tên bằng mã vai trò có thể **giảm lộ diện**, nhưng bản tóm tắt vẫn có thể liên quan đến cá nhân nếu vai trò hoặc ngữ cảnh đủ để liên kết. Đây không phải bảo đảm ẩn danh.

## 8. Quyền của người không trực tiếp dùng dịch vụ

Người có dữ liệu trong đầu vào vẫn có thể có các quyền theo pháp luật áp dụng, dù họ không phải người gửi, không có tài khoản hoặc chưa từng nhìn thấy giao diện dịch vụ. Tùy trường hợp, các quyền có thể gồm được biết, truy cập, chỉnh sửa, yêu cầu xóa hoặc hạn chế xử lý, phản đối một số mục đích và các quyền khác theo quy định.

Để thực hiện quyền một cách có trách nhiệm, tổ chức nên có quy trình:

1. **Tiếp nhận yêu cầu:** cho phép người liên quan tìm được kênh liên hệ; không yêu cầu họ tạo tài khoản mới khi việc đó không cần thiết.
2. **Xác minh phù hợp:** xác minh người yêu cầu ở mức tương xứng với rủi ro; không đòi thêm giấy tờ định danh quá mức.
3. **Xác định dữ liệu liên quan:** tìm trong hồ sơ, tệp đính kèm và các hệ thống được phép truy cập; xem xét cả bản sao và bên nhận.
4. **Cân nhắc quyền và ngoại lệ:** đánh giá yêu cầu theo pháp luật, quyền lợi của người khác, nghĩa vụ lưu giữ và giới hạn thực tế.
5. **Thực hiện và phản hồi:** xử lý trong thời hạn áp dụng, giải thích phạm vi đã xử lý và lưu dấu ở mức cần thiết để giải trình.

Một điểm khó là **cùng một tệp có dữ liệu của nhiều người**. Khi đáp ứng yêu cầu xem thông tin của B, tổ chức không nên mặc nhiên cung cấp toàn bộ đoạn hội thoại chứa dữ liệu riêng tư của A hoặc C. Cần đánh giá quyền của các bên và biện pháp che phù hợp.

Một điểm khó khác là người yêu cầu có thể không biết mã hồ sơ hoặc ai đã tải dữ liệu của họ lên. Tổ chức nên thiết kế khả năng tra cứu đủ để xử lý yêu cầu hợp lệ mà không biến cơ chế tìm kiếm thành nơi tiết lộ thông tin cho người không có quyền.

## 9. Privacy by Design cho hệ thống nhận đầu vào

### 9.1. Ở giao diện

- **Giới hạn trường nhập:** chỉ yêu cầu dữ liệu cần cho tác vụ; dùng lựa chọn có cấu trúc thay cho văn bản tự do khi hợp lý.
- **Cảnh báo đúng thời điểm:** khi người dùng tải ảnh/tệp, hướng dẫn kiểm tra thông tin người khác và cách che những phần không liên quan.
- **Xem trước dữ liệu:** cho phép xác nhận nội dung trước khi gửi và loại bỏ phần không cần thiết.
- **Tách mục đích:** nếu muốn dùng dữ liệu cho phân tích, đào tạo hoặc mục đích mới, thiết kế quy trình đánh giá riêng.
- **Thông tin dễ hiểu:** giải thích người nhận, mục đích và kênh liên hệ bằng ngôn ngữ phù hợp.

### 9.2. Ở dịch vụ và lưu trữ

- **Phân quyền theo nhiệm vụ:** giới hạn quyền xem, tải xuống và xuất tệp; tránh đường dẫn công khai hoặc quyền mặc định quá rộng.
- **Giảm sao chép:** cân nhắc chỉ lưu tham chiếu hoặc kết quả cần thiết thay vì nhân bản nguyên tệp vào nhiều kho.
- **Xử lý tệp an toàn:** kiểm tra tệp, mã hóa phù hợp và quản lý tệp tạm, bản xem trước, dữ liệu tìm kiếm, nhật ký.
- **Quản lý bên nhận:** xác định ai vận hành hạ tầng, ai phân tích dữ liệu, bên nào quyết định mục đích và điều kiện chuyển dữ liệu.
- **Lưu giữ có thời hạn:** thực hiện cơ chế hết hạn, xóa hoặc ẩn danh; có phương án với bản sao lưu và trường hợp phải giữ vì nghĩa vụ pháp lý.
- **Theo dõi thay đổi:** đánh giá lại khi tích hợp công cụ mới hoặc tạo dữ liệu suy luận từ nội dung ban đầu.

### 9.3. Ở quy trình vận hành

- Quy định khi nào nhân viên phải che dữ liệu trước khi chia sẻ ca hỗ trợ.
- Tạo kênh xử lý sự cố lộ dữ liệu và yêu cầu từ người ngoài hệ thống.
- Đào tạo nhân viên về việc tài liệu “do khách hàng gửi” vẫn có thể chứa dữ liệu của nhiều người.
- Đặt kiểm tra quyền riêng tư trước khi dùng kho tệp làm dữ liệu thử nghiệm, demo hoặc nguồn cho mô hình AI.
- Ghi nhận trách nhiệm của nhóm sản phẩm, bảo mật, vận hành, pháp lý và đơn vị nhận dữ liệu.

Phát hiện tự động giúp mở rộng quy mô kiểm soát nhưng không thay thế đánh giá bối cảnh; hệ thống vẫn cần cách xử lý trường hợp nhận nhầm và bỏ sót.

## 10. Nếu đã nhận dữ liệu ngoài dự kiến, phải làm gì?

Tình huống điển hình: người dùng gửi một tệp để báo lỗi, trong đó có hồ sơ cá nhân của 30 người không liên quan. Nhóm xử lý không nên tiếp tục phân phối tệp rộng rãi chỉ để hỏi xem có nên giữ hay không.

### Quy trình đề xuất

**Bước 1 — Ngừng lan truyền không cần thiết.** Giới hạn quyền truy cập và tránh tạo thêm bản sao khi chưa rõ phạm vi xử lý.

**Bước 2 — Xác định nội dung và tác động.** Đánh giá loại dữ liệu, số người liên quan, mục đích ban đầu, khả năng nhận diện và những nơi tệp đã đi qua. Nếu có dấu hiệu lộ lọt hoặc truy cập không được phép, thực hiện quy trình ứng phó sự cố tương ứng.

**Bước 3 — Kiểm tra sự cần thiết và căn cứ.** Phân tách phần thông tin cần cho yêu cầu ban đầu khỏi phần không liên quan; phối hợp đầu mối phụ trách quyền riêng tư khi cần.

**Bước 4 — Giảm thiểu phù hợp.** Cân nhắc yêu cầu bản đã che, sửa/loại bỏ phần không cần, xóa bản không còn mục đích hợp lệ hoặc hạn chế xử lý theo quy định. Nếu phải giữ chứng cứ hay nhật ký để tuân thủ nghĩa vụ, cần tách phạm vi và bảo vệ phù hợp.

**Bước 5 — Kiểm tra hệ thống liên quan.** Xác định tệp đã được gửi cho bên thứ ba, lập chỉ mục, đưa vào báo cáo hoặc sao lưu chưa; điều phối biện pháp tương ứng.

**Bước 6 — Ngăn lặp lại.** Điều chỉnh giao diện, hướng dẫn, quyền truy cập hoặc quy trình để giảm nguy cơ nhận dữ liệu thừa trong các lần sau.

**Không nên tự ý xóa không thể khôi phục** một hồ sơ đang phải được bảo quản theo nghĩa vụ pháp lý hoặc quy trình điều tra; quyết định giữ, hạn chế hay xóa phải có căn cứ và người phụ trách.

## 11. Bài tập tình huống: trợ lý học tập nhận tệp khảo sát nhóm

**Đề bài:** Một nền tảng học tập cho phép giáo viên tải tệp khảo sát để trợ lý AI lập báo cáo mức độ hài lòng. Giáo viên gửi bảng:

~~~csv
respondent_code,team,comment,contact_email
S-101,Team A,"Bài học hữu ích",member101@example.invalid
S-102,Team A,"Đồng nghiệp P thường nghỉ học vì đang điều trị",member102@example.invalid
S-103,Team B,"Muốn có thêm ví dụ thực hành",member103@example.invalid
~~~

Các email và tên nhân vật là dữ liệu giả định dùng minh họa. Mục đích đã nêu của chức năng là **tổng hợp chủ đề phản hồi để cải thiện khóa học**.

### Phân tích theo từng lớp

| Lớp | Quan sát | Quyết định cần xem xét |
| --- | --- | --- |
| Người gửi | Giáo viên tải bảng và yêu cầu tóm tắt. | Xác định quyền thao tác, phạm vi chức năng và hướng dẫn gửi dữ liệu. |
| Người trả lời | Các dòng có mã phản hồi và email. | Đánh giá có cần email để tổng hợp chủ đề không; xem khả năng mã nối đến người. |
| Người được nhắc tới | Dòng S-102 chứa thông tin về đồng nghiệp P. | Nhận diện P là người có dữ liệu xuất hiện ngoài vai trò người trả lời; thông tin có thể có độ nhạy cảm cao. |
| Nhà cung cấp AI | Có thể nhận tệp hoặc bản trích phục vụ xử lý. | Xác định công cụ được phép, dữ liệu chuyển đi, mục đích, lưu giữ và điều kiện sử dụng. |
| Báo cáo kết quả | Có thể vô tình lặp lại nguyên văn thông tin về P. | Giảm chi tiết và tránh xuất thông tin cá nhân ngoài mục đích tổng hợp chủ đề. |

### Thiết kế đầu vào phù hợp hơn

Đối với mục đích phân tích chủ đề, có thể thiết kế quy trình để loại bỏ email khi không cần, rà soát nhận xét chứa thông tin về người khác và chỉ dùng phần nội dung phục vụ đánh giá chất lượng khóa học. Ví dụ đầu vào sau khi đánh giá và giảm thiểu:

~~~json
{
  "purpose": "Tổng hợp chủ đề phản hồi khóa học",
  "comments": [
    "Bài học hữu ích",
    "Người học mong có phương án học linh hoạt",
    "Muốn có thêm ví dụ thực hành"
  ],
  "output": "Chỉ tổng hợp chủ đề ở mức nhóm; không liệt kê cá nhân"
}
~~~

Đây là **ví dụ minh họa dữ liệu đã được biên tập lại**. Không được tự sửa nội dung phản hồi rồi trình bày như lời nói nguyên văn của người trả lời; nếu tạo dữ liệu tóm tắt hoặc biến đổi, cần phân biệt rõ với bản gốc và lưu dấu xử lý phù hợp. Trước khi dùng tệp gốc hoặc bản biến đổi, vẫn phải đánh giá căn cứ xử lý và rủi ro còn lại.

### Câu hỏi thảo luận

1. Trong bảng ban đầu có mấy nhóm chủ thể dữ liệu?
2. Email người trả lời có cần thiết cho mục đích tổng hợp chủ đề không?
3. Dòng nhắc đến P đặt ra vấn đề gì khi dùng công cụ AI?
4. Nếu giáo viên muốn gửi nguyên bảng cho nhiều giáo viên khác, cần kiểm tra điều gì?
5. Nên lưu lại bản gốc, bản giảm thiểu và báo cáo kết quả như thế nào?

**Gợi ý:** Ít nhất có người trả lời và người được nhắc tới; cũng phải xét vai trò giáo viên và các bên nhận. Phân tích sự cần thiết, khả năng nhận diện, thông tin có mức độ riêng tư cao, mục đích xử lý, quyền truy cập, điều kiện chia sẻ và thời hạn lưu phù hợp.

## 12. Ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Người dùng gửi lên thì họ đã chịu mọi trách nhiệm.” | Tổ chức tiếp nhận vẫn cần xác định mục đích, vai trò, căn cứ và biện pháp bảo vệ trong phạm vi xử lý của mình. |
| “Người không có tài khoản không phải chủ thể dữ liệu.” | Người được nhắc đến vẫn có thể là chủ thể dữ liệu nếu thông tin liên quan đến họ. |
| “Chỉ cần thông báo cho người gửi đầu vào.” | Có thể phát sinh nghĩa vụ minh bạch đối với người được nhắc tới, tùy quy định và ngoại lệ áp dụng. |
| “Che tên là bảo đảm ẩn danh.” | Mã, ngữ cảnh, thuộc tính hiếm hoặc dữ liệu bổ trợ vẫn có thể cho phép nhận diện. |
| “Tệp chỉ để hỗ trợ nên không ảnh hưởng quyền riêng tư.” | Nội dung hỗ trợ có thể chứa dữ liệu không liên quan, dữ liệu nhạy cảm hoặc được sao chép qua nhiều hệ thống. |
| “AI chỉ tóm tắt nên gửi nguyên tệp cũng được.” | Cần kiểm tra dữ liệu nào cần thiết, điều kiện sử dụng công cụ, bên nhận, lưu giữ và kết quả đầu ra. |
| “Dữ liệu của người khác chỉ xuất hiện khi nhập họ tên.” | Ảnh, giọng nói, mã định danh, lời nhận xét và suy luận cũng có thể liên quan tới người khác. |
| “Xóa tệp ở giao diện là xóa khỏi mọi nơi.” | Cần xem bản sao, chỉ mục, nhật ký, đối tác và cơ chế xóa của từng hệ thống. |

## 13. Tự kiểm tra hiểu biết

**Câu 1.** Khách hàng gửi ảnh chụp màn hình có địa chỉ email của đồng nghiệp. Đồng nghiệp có được coi là một chủ thể dữ liệu trong hoạt động này không?

**Gợi ý:** Có thể có. Người bị nhắc tới không cần phải là người trực tiếp sử dụng dịch vụ mới là chủ thể dữ liệu.

**Câu 2.** Người dùng xác nhận “Tôi đồng ý với điều khoản”. Tổ chức có thể coi đây là sự đồng ý hợp lệ của tất cả người có thông tin trong tệp không?

**Gợi ý:** Không thể mặc nhiên coi như vậy. Cần đánh giá vai trò người gửi, căn cứ xử lý và điều kiện thực tế theo quy định áp dụng.

**Câu 3.** Để kiểm tra một mã lỗi, nhân viên hỗ trợ có cần chuyển toàn bộ đoạn hội thoại riêng tư trong ảnh cho nhóm phát triển không?

**Gợi ý:** Thông thường không, nếu phần hội thoại không cần để giải quyết lỗi. Nên giảm thiểu thông tin và giới hạn người nhận.

**Câu 4.** Một trợ lý AI nhận biên bản họp có nhận xét về đồng nghiệp. Những điểm nào cần kiểm tra trước khi sử dụng?

**Gợi ý:** Mục đích, sự cần thiết, dữ liệu của người khác, điều kiện công cụ và nhà cung cấp, giới hạn chia sẻ, lưu giữ, mức độ riêng tư của nội dung, quyền chủ thể và tác động của đầu ra.

**Câu 5.** Một người không có tài khoản liên hệ yêu cầu biết liệu tổ chức có giữ thông tin của họ trong tệp do người khác tải lên. Tổ chức nên làm gì?

**Gợi ý:** Tiếp nhận yêu cầu qua kênh phù hợp, xác minh tương xứng, tìm dữ liệu trong phạm vi có thể, áp dụng quyền và ngoại lệ theo pháp luật, bảo vệ thông tin của những người khác và phản hồi trong thời hạn thích hợp.

## 14. Kết luận

**Đầu vào của một người có thể chứa dữ liệu của nhiều người.** Người gửi không phải lúc nào cũng là chủ thể duy nhất, và những người không trực tiếp dùng dịch vụ vẫn có thể bị tác động bởi quyết định thu thập, lưu trữ, phân tích, chia sẻ và xóa dữ liệu của tổ chức.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, cách tiếp cận nhất quán là: xác định đúng **ai có dữ liệu xuất hiện**, chỉ thu thập phần cần thiết cho **mục đích đã được đánh giá**, bảo đảm **căn cứ xử lý và minh bạch phù hợp**, giới hạn **truy cập và bên nhận**, hỗ trợ **quyền của chủ thể dữ liệu**, quản lý **thời hạn lưu và xóa** và đánh giá tác động khi rủi ro tăng.

Ngay khi thiết kế biểu mẫu, tính năng tải tệp hoặc luồng xử lý AI, hãy đặt câu hỏi: **“Ngoài người gửi, còn ai có thể xuất hiện trong đầu vào này, và chúng ta bảo vệ họ như thế nào?”**
