# Điểm kiểm soát privacy theo từng giai đoạn

Dữ liệu cá nhân không đứng yên trong một cơ sở dữ liệu. Nó được đề xuất thu thập, được gửi vào hệ thống, được biến đổi, khai thác, trao đổi, lưu trong nhiều bản sao và cuối cùng cần được xóa hoặc ẩn danh theo quy tắc phù hợp. Ở mỗi bước, một quyết định kỹ thuật hay nghiệp vụ có thể làm thay đổi quyền riêng tư của người có dữ liệu.

Ví dụ, nền tảng học tập thu thập email để đăng nhập; sau đó lưu tiến độ, tạo báo cáo theo phòng ban, gửi dữ liệu cho công cụ phân tích và giữ bản sao trong kho dự phòng. Một biểu mẫu thu thập hợp lý ban đầu **không bảo đảm** toàn bộ các hoạt động tiếp theo đều phù hợp. Mỗi lần thay đổi mục đích, bên nhận hoặc thời hạn đều cần một điểm kiểm soát thích hợp.

Bài học thuộc chương **Vòng đời dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là biến nguyên tắc quyền riêng tư thành những quyết định, điều kiện kiểm tra và bằng chứng cụ thể xuyên suốt vòng đời: **xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền chủ thể, Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả các giai đoạn chính của vòng đời dữ liệu cá nhân và nhận ra rằng chúng có thể lặp lại hoặc diễn ra đồng thời.
2. Xác định **điểm kiểm soát quyền riêng tư** (*privacy control point*) ở từng giai đoạn, gồm mục tiêu, câu hỏi kiểm tra, biện pháp và bằng chứng.
3. Phân biệt điểm kiểm soát trước khi triển khai, kiểm soát khi vận hành và kiểm soát khi thay đổi hoặc chấm dứt xử lý.
4. Thiết kế cơ chế kiểm soát mục đích, tối thiểu hóa dữ liệu, truy cập, chia sẻ, lưu giữ, xóa và quyền của chủ thể dữ liệu.
5. Áp dụng bảng điểm kiểm soát vào một tình huống sản phẩm cụ thể, nhận diện khoảng trống và xác định người chịu trách nhiệm.
6. Biết khi nào phải đánh giá lại rủi ro, thực hiện đánh giá tác động quyền riêng tư và chuyển vấn đề đến bộ phận chuyên trách.

## 2. Điểm kiểm soát privacy là gì?

**Điểm kiểm soát privacy** là một thời điểm, bước công việc hoặc điều kiện kỹ thuật mà tổ chức chủ động kiểm tra và quyết định liệu hoạt động xử lý dữ liệu cá nhân có đáp ứng yêu cầu quyền riêng tư hay không. Một điểm kiểm soát tốt không dừng ở câu hỏi “Đã xem xét chưa?”, mà phải có:

- **Đối tượng kiểm tra:** luồng dữ liệu, tính năng, tập dữ liệu, nhà cung cấp hoặc yêu cầu cá nhân nào?
- **Tiêu chí chấp nhận:** mục đích, căn cứ, phạm vi dữ liệu, thông báo, phân quyền, thời hạn và các nghĩa vụ liên quan được đáp ứng ra sao?
- **Hành động nếu không đạt:** giảm dữ liệu, thay thiết kế, giới hạn truy cập, bổ sung thỏa thuận, yêu cầu đánh giá hoặc dừng bước chưa đủ điều kiện.
- **Người chịu trách nhiệm:** ai đề xuất, ai thực hiện, ai có thẩm quyền phê duyệt hoặc giải quyết ngoại lệ?
- **Bằng chứng:** quyết định và kết quả kiểm tra được ghi nhận ở đâu để có thể kiểm chứng sau này?

Ví dụ, trước khi đưa sự kiện theo dõi học tập mới vào sản phẩm, nhóm phụ trách kiểm tra sự kiện có phục vụ mục đích đã công bố hay không, có chứa thông tin không cần thiết hay không và được giữ bao lâu. Kết quả được ghi trong tài liệu thiết kế và cấu hình thu thập thực tế. Nếu chưa trả lời được, cần điều chỉnh trước khi bật thu thập.

### 2.1. Ba lớp kiểm soát bổ trợ cho nhau

| Lớp | Thời điểm | Ví dụ |
| --- | --- | --- |
| **Ngăn ngừa** | Trước khi có rủi ro hoặc trước khi dữ liệu đi sang một bước mới | Không yêu cầu trường không cần thiết; kiểm duyệt mục đích trước khi triển khai; cấu hình giới hạn truy cập mặc định. |
| **Phát hiện** | Trong lúc xử lý và vận hành | Kiểm tra luồng dữ liệu phát sinh ngoài danh mục; phát hiện quyền truy cập quá rộng; rà soát bản xuất chứa mã cá nhân. |
| **Khắc phục** | Khi phát hiện sai lệch, yêu cầu hoặc thay đổi | Thu hẹp quyền, sửa thông báo, dừng chia sẻ, xóa dữ liệu vượt mục đích, xử lý yêu cầu và sự cố theo quy trình. |

Không có lớp nào thay thế hoàn toàn lớp còn lại. Một biểu mẫu hạn chế nhập dữ liệu có thể giảm rủi ro, nhưng hệ thống vẫn cần xử lý khi người dùng tải tệp đính kèm chứa dữ liệu cá nhân ngoài dự kiến.

### 2.2. Kiểm soát privacy khác gì kiểm soát bảo mật?

Kiểm soát bảo mật giúp bảo vệ tính bí mật, toàn vẹn và sẵn sàng của thông tin. Kiểm soát privacy còn đặt câu hỏi **có nên thu thập, sử dụng, suy luận, chia sẻ và lưu dữ liệu theo cách này không**, ngay cả khi hệ thống hoàn toàn an toàn trước truy cập trái phép.

Ví dụ, một nhóm phân tích được cấp quyền hợp lệ có thể truy cập lịch sử học của hàng nghìn nhân viên. Hệ thống không bị xâm nhập, nhưng việc dùng lịch sử đó để lập xếp hạng cá nhân công khai vẫn cần đánh giá mục đích, tính cần thiết, minh bạch và tác động đối với người học.

## 3. Bản đồ vòng đời và vị trí các điểm kiểm soát

~~~mermaid
flowchart TD
    A["1. Xác định mục đích và thiết kế"] --> B["2. Thu thập hoặc tiếp nhận"]
    B --> C["3. Kiểm tra, phân loại và lưu trữ"]
    C --> D["4. Sử dụng, phân tích và suy luận"]
    D --> E["5. Truy cập, chia sẻ và chuyển giao"]
    E --> F["6. Lưu giữ, rà soát và lưu trữ lâu dài"]
    F --> G["7. Xóa, ẩn danh hoặc kết thúc xử lý"]
    D --> C
    E --> D
    F --> D
    H["Kiểm soát xuyên suốt: minh bạch, quyền chủ thể, an ninh, đánh giá rủi ro và giải trình"] -.-> B
    H -.-> D
    H -.-> F
    E --> I{"Thay đổi mục đích, dữ liệu, bên nhận hoặc công nghệ?"}
    I -- "Có" --> A
    I -- "Không" --> F
~~~

Đây là mô hình tư duy, không phải trình tự bắt buộc của mọi hệ thống. Một luồng dữ liệu có thể có nhiều bản sao và nhánh xử lý song song; hoạt động suy luận có thể tạo ra **dữ liệu cá nhân mới**. Vì vậy, việc đã hoàn thành một đợt đánh giá không có nghĩa mọi nhánh phát sinh sau đó đều được phép triển khai mà không kiểm tra.

### 3.1. Ma trận tổng quan

| Giai đoạn | Câu hỏi kiểm soát chủ đạo | Bằng chứng thường dùng |
| --- | --- | --- |
| Mục đích và thiết kế | Vì sao cần xử lý, có căn cứ và phương án ít dữ liệu hơn không? | Hồ sơ mục đích, sơ đồ dữ liệu, đánh giá rủi ro/đánh giá tác động khi cần. |
| Thu thập | Đang thu đúng trường và minh bạch tại điểm thu chưa? | Danh mục trường, thông báo, cấu hình biểu mẫu, thử nghiệm luồng thu. |
| Phân loại và lưu trữ | Dữ liệu nằm ở đâu, ai được truy cập, thuộc nhóm nào? | Danh mục tài sản dữ liệu, phân loại, ma trận quyền, quy tắc bảo vệ. |
| Sử dụng và suy luận | Có dùng đúng mục đích, dữ liệu/điểm suy luận có chính xác và tương xứng không? | Nhật ký mục đích xử lý, hồ sơ thay đổi, kiểm thử chất lượng và tác động. |
| Chia sẻ | Bên nhận có thực sự cần, được ràng buộc và bảo vệ phù hợp không? | Danh mục bên nhận, thỏa thuận, đánh giá nhà cung cấp và luồng chuyển. |
| Lưu giữ | Vì sao còn giữ dữ liệu, thời hạn hoặc tiêu chí hết hạn là gì? | Lịch lưu giữ, cấu hình hết hạn, nhật ký rà soát và ngoại lệ. |
| Xóa/kết thúc | Đã ngừng xử lý và xử lý các bản sao theo đúng quy tắc chưa? | Nhật ký xóa, xác nhận từ bên liên quan, kết quả kiểm tra kho/bản sao. |

## 4. Giai đoạn 1 — Xác định mục đích và thiết kế

Đây là nơi ngăn vấn đề trước khi dữ liệu xuất hiện. Một nhu cầu như “cải thiện trải nghiệm” quá rộng để quyết định thu những trường nào; nhóm sản phẩm phải làm rõ **hành động, kết quả mong muốn và đối tượng bị ảnh hưởng**.

### Câu hỏi kiểm soát

1. Mục đích xử lý cụ thể là gì? Có khác với mục đích đang được vận hành không?
2. Dữ liệu nào thật sự cần để đạt mục đích đó? Có lựa chọn dùng dữ liệu tổng hợp, dữ liệu ít chi tiết hơn hoặc xử lý ngay trên thiết bị không?
3. Những người nào bị ảnh hưởng, kể cả người không trực tiếp dùng sản phẩm?
4. Căn cứ xử lý và điều kiện pháp lý áp dụng là gì? Nếu dùng sự đồng ý, cơ chế quản lý và rút lại có đáp ứng yêu cầu không?
5. Có dữ liệu nhạy cảm, nhóm dễ bị tổn thương, xử lý quy mô lớn, phân tích hành vi hoặc quyết định ảnh hưởng đáng kể đến cá nhân không?
6. Thời hạn lưu, các bên dự kiến nhận dữ liệu và cách hỗ trợ quyền của chủ thể đã được nghĩ đến chưa?

### Điểm chặn trước triển khai

Không bật tính năng thu hoặc dùng dữ liệu mới nếu mục đích, phạm vi và điều kiện pháp lý thiết yếu chưa được làm rõ. Nếu đánh giá tác động quyền riêng tư (*Privacy Impact Assessment* hoặc hình thức đánh giá theo quy định áp dụng) là cần thiết, phải thực hiện đúng thời điểm và quy trình yêu cầu.

**Bằng chứng:** mô tả mục đích có thể kiểm chứng; danh mục trường và lý do sử dụng; sơ đồ luồng dữ liệu; quyết định về căn cứ xử lý, thời hạn dự kiến và biện pháp giảm rủi ro; người phê duyệt theo quy trình tổ chức.

**Ví dụ:** để hiển thị bài đang học dở, ứng dụng có thể chỉ cần mã bài và vị trí học gần nhất. Yêu cầu vị trí địa lý chính xác của người học có thể không phục vụ mục đích này. Loại bỏ trường từ bước thiết kế giúp tránh chi phí bảo vệ, lưu giữ và xóa về sau.

## 5. Giai đoạn 2 — Thu thập hoặc tiếp nhận dữ liệu

Không phải mọi dữ liệu đến từ một biểu mẫu do chủ thể tự điền. Dữ liệu có thể được nhận qua tệp nhập hàng loạt, đối tác, API, ảnh, email, sự kiện tự động hoặc dữ liệu có người khác được nhắc tới.

### Các điểm kiểm soát

| Kiểm soát | Ví dụ triển khai | Dấu hiệu cần xem lại |
| --- | --- | --- |
| **Thu thập tối thiểu** | Chỉ yêu cầu trường cần thiết; trường tùy chọn thực sự không bắt buộc. | Có trường “phòng khi cần sau này” mà không gắn với mục đích. |
| **Giới hạn giá trị, mức chi tiết và tần suất** | Thu trạng thái hoàn thành thay vì theo dõi từng giây của video khi không cần. | Thu dữ liệu liên tục dù nghiệp vụ chỉ cần một sự kiện cuối cùng. |
| **Thông báo đúng lúc** | Thông tin dễ hiểu tại nơi đăng ký hoặc khi bật tính năng mới. | Người dùng không thể biết vì sao dữ liệu được thu. |
| **Quản lý lựa chọn khi cần** | Lưu trạng thái lựa chọn và thời điểm, xử lý thay đổi hoặc rút lại theo điều kiện áp dụng. | Bật sẵn lựa chọn không phù hợp hoặc không thể đổi lại. |
| **Đầu vào gián tiếp** | Xác định nguồn, vai trò bên cung cấp và người có dữ liệu; rà soát thông tin người thứ ba. | Tệp đính kèm chứa dữ liệu của người không liên quan đến tác vụ. |
| **Chặn dữ liệu vượt phạm vi** | Hạn chế kiểu trường, hướng dẫn che tệp, hạn chế gửi nguyên tệp khi không cần. | Trường ghi chú tự do chứa số định danh hoặc thông tin nhạy cảm ngoài dự kiến. |

**Kiểm chứng thực tế:** xem yêu cầu thiết kế, thử nhập dữ liệu vào biểu mẫu và kiểm tra **payload thực sự đi qua mạng hoặc API**. Một giao diện chỉ hỏi tên có thể vô tình gửi kèm định danh thiết bị và sự kiện phân tích chưa được rà soát.

**Bằng chứng:** thông báo tại điểm thu, cấu hình trường, mẫu dữ liệu đầu vào đã kiểm tra, kiểm thử giao diện và API, hồ sơ nguồn dữ liệu, quy tắc tiếp nhận tệp.

## 6. Giai đoạn 3 — Phân loại, lưu trữ và bảo vệ

Sau khi tiếp nhận, tổ chức cần biết dữ liệu thuộc nhóm nào, nằm tại đâu và ai có quyền xem. Khóa định danh giả, mã người dùng hoặc dữ liệu suy luận vẫn có thể là dữ liệu cá nhân khi có khả năng liên kết đến người cụ thể.

### Các điểm kiểm soát

**6.1. Phân loại đúng bối cảnh.** Xác định dữ liệu cá nhân trực tiếp, gián tiếp, dữ liệu suy luận và những nhóm đòi hỏi mức bảo vệ cao hơn theo quy định áp dụng. Phân loại cả dữ liệu trong tệp, siêu dữ liệu và những bản sao được tạo ra khi xử lý.

**6.2. Lập bản đồ nơi lưu.** Không chỉ đánh dấu cơ sở dữ liệu chính: còn bộ nhớ đệm, kho đối tượng, nhật ký ứng dụng, kho tìm kiếm, bản sao lưu, kho phân tích, môi trường thử nghiệm và công cụ đối tác.

**6.3. Quyền truy cập tối thiểu.** Cấp quyền theo vai trò và công việc; hạn chế dữ liệu chi tiết ở môi trường kiểm thử; kiểm soát tài khoản dịch vụ và các quyền xuất dữ liệu.

**6.4. Bảo vệ dữ liệu và khóa liên kết.** Áp dụng mã hóa và các biện pháp phù hợp; nếu dùng giả danh hóa, bảo vệ bảng ánh xạ hoặc khóa liên kết riêng và kiểm soát khả năng tái nhận diện.

**6.5. Giảm tạo bản sao.** Tránh đưa bản ghi nhận diện vào mọi bảng phân tích hoặc kho thử nghiệm; cân nhắc dữ liệu tổng hợp, dữ liệu đã giảm chi tiết hoặc dữ liệu tổng hợp giả lập.

**Bằng chứng:** sơ đồ luồng dữ liệu thực tế, danh mục kho, ma trận quyền, kết quả rà soát truy cập, cấu hình bảo vệ và danh mục bản sao. Không nên đưa dữ liệu cá nhân nguyên văn vào tài liệu minh chứng nếu có thể dùng mẫu đã che.

### Phân quyền có thể đúng về bảo mật nhưng sai về mục đích

Một chuyên viên nhân sự có thể được cấp quyền truy cập dữ liệu nhân viên để thực hiện nghiệp vụ. Điều đó không tự động cho phép dùng dữ liệu học tập chi tiết làm báo cáo công khai. Điểm kiểm soát quyền riêng tư phải xét cả **ai có quyền kỹ thuật** và **họ dùng dữ liệu để làm gì**.

## 7. Giai đoạn 4 — Sử dụng, phân tích và tạo dữ liệu suy luận

Đây là giai đoạn dễ phát sinh hiện tượng *mở rộng mục đích* (*purpose creep*): dữ liệu được thu để cung cấp dịch vụ, rồi dùng cho phân tích, đánh giá nhân viên hoặc tiếp thị mà chưa đánh giá mục đích mới.

### Điểm kiểm soát trước một cách dùng mới

1. **Đối chiếu mục đích:** hoạt động có nằm trong mục đích đã được xác định và thông báo phù hợp không?
2. **Đánh giá căn cứ và nghĩa vụ:** việc sử dụng tiếp có cần điều kiện xử lý hoặc thông báo bổ sung không?
3. **Giảm trường đầu vào:** chỉ đưa vào phép tính những thuộc tính cần thiết; xem có thể xử lý ở dạng tổng hợp không.
4. **Đánh giá chất lượng và bối cảnh:** dữ liệu có thiếu, sai, lỗi thời hoặc dễ gây kết luận sai không?
5. **Xem xét tác động đến cá nhân:** kết quả có dùng để chấm điểm, phân loại, ưu tiên, hạn chế cơ hội hoặc quyết định ảnh hưởng đáng kể không?
6. **Kiểm soát đầu ra:** báo cáo và bảng điều khiển có thể làm lộ từng người qua nhóm nhỏ, bộ lọc hoặc truy vấn lặp không?
7. **Quản lý dữ liệu mới tạo:** điểm rủi ro, nhãn dự đoán và hồ sơ sở thích gắn với người cũng có thể là dữ liệu cá nhân cần phân loại và lưu giữ phù hợp.

**Ví dụ:** hệ thống muốn dự báo người học có nguy cơ bỏ học. Biến “hai tuần chưa đăng nhập” không đủ chứng minh thiếu động lực; người học có thể sử dụng kênh khác. Nếu kết quả ảnh hưởng đến đánh giá lao động, cần xem lại tính chính xác, giải thích kết quả, người được xem, cơ chế xử lý phản hồi và tác động tổng thể. Đánh giá tác động quyền riêng tư có thể cần thiết tùy mức rủi ro và quy định.

**Bằng chứng:** hồ sơ mục đích sử dụng mới, bộ trường dùng trong mô hình, thử nghiệm độ chính xác và tác động, quyết định chia sẻ kết quả, quy tắc về hạn dùng và tái đánh giá.

## 8. Giai đoạn 5 — Truy cập, chia sẻ và chuyển giao

Một tệp có thể được chia sẻ nội bộ, xuất sang nhà cung cấp dịch vụ hoặc chuyển giữa các khu vực lưu trữ. Mỗi lần tạo bên nhận mới có thể mở rộng số người tiếp cận, tăng khả năng liên kết và thay đổi trách nhiệm.

### Điểm kiểm soát trước khi chia sẻ

| Câu hỏi | Biện pháp cần xác định |
| --- | --- |
| **Ai là bên nhận và vai trò thực tế của họ?** | Phân biệt bên quyết định mục đích, bên xử lý theo chỉ dẫn và các bên nhận khác theo pháp luật áp dụng. |
| **Mục đích nhận dữ liệu có phù hợp không?** | Nêu rõ việc sẽ làm, giới hạn sử dụng ngoài mục đích đã xác định. |
| **Bên nhận cần trường nào?** | Giảm dữ liệu, che định danh, tổng hợp hoặc giới hạn thời gian truy cập. |
| **Dữ liệu được chuyển đến đâu?** | Kiểm tra nơi xử lý, truy cập từ xa, yêu cầu chuyển dữ liệu xuyên biên giới khi áp dụng. |
| **Bảo vệ ra sao?** | Kiểm soát quyền, truyền tải an toàn, ràng buộc hợp đồng, xử lý sự cố và nhà cung cấp phụ. |
| **Khi kết thúc quan hệ thì sao?** | Có cơ chế trả lại, xóa hoặc xử lý bản sao và bằng chứng tương ứng. |
| **Đáp ứng yêu cầu chủ thể thế nào?** | Phân công phối hợp tra cứu, sửa, xóa hoặc hạn chế xử lý khi có yêu cầu hợp lệ. |

Trường hợp chỉ gửi báo cáo thống kê, vẫn cần kiểm tra **khả năng nhận diện lại**. Báo cáo 100% cho một nhóm chỉ có một thành viên có thể tiết lộ kết quả cá nhân. Giả danh hóa cũng không tự động biến dữ liệu thành phi cá nhân nếu vẫn có khóa liên kết hoặc dữ liệu bổ trợ.

**Điểm chặn:** chưa chuyển dữ liệu cho bên nhận mới khi mục đích, vai trò, phạm vi và biện pháp bảo vệ cần thiết chưa được xác định. Trường hợp luật yêu cầu thủ tục hoặc hồ sơ bổ sung, thực hiện trước hoặc tại thời điểm tương ứng theo quy định.

**Bằng chứng:** hồ sơ đánh giá bên nhận, danh mục luồng chia sẻ, thỏa thuận, quy tắc quyền truy cập, phương thức chuyển và quy trình kết thúc hợp tác.

## 9. Giai đoạn 6 — Lưu giữ, rà soát và lưu trữ lâu dài

Khả năng lưu trữ rẻ hoặc mong muốn “có thể dùng sau” không phải là lý do đủ cụ thể để giữ dữ liệu cá nhân vô thời hạn. Thời hạn cần dựa trên mục đích, nhu cầu thực tế, nghĩa vụ áp dụng và các yêu cầu lưu giữ hợp pháp khác.

### Các điểm kiểm soát

1. **Thiết lập lịch lưu giữ theo nhóm dữ liệu và mục đích.** Không phải mọi trường của một tài khoản đều có cùng thời hạn.
2. **Xác định mốc bắt đầu.** Tính từ thời điểm tạo, giao dịch hoàn thành, tài khoản đóng, hợp đồng kết thúc hoặc mốc khác có căn cứ.
3. **Ghi rõ quy tắc hết hạn.** Xóa, ẩn danh hoặc đưa vào diện lưu giữ hạn chế; trường hợp ngoại lệ phải có lý do và người có thẩm quyền.
4. **Rà soát dữ liệu lâu không sử dụng.** Xác định bản sao đã lỗi thời, kho thử nghiệm hoặc dữ liệu phân tích không còn cần cho mục đích.
5. **Kiểm soát lưu trữ lưu niên.** Dữ liệu được lưu để đáp ứng nghĩa vụ vẫn cần quyền truy cập hạn chế và không bị tùy tiện tái sử dụng.
6. **Đánh giá lại khi mục đích thay đổi.** Không kéo dài thời gian lưu chỉ bằng việc đặt một nhãn mục đích chung chung.

### Ví dụ cấu hình chính sách lưu giữ mang tính minh họa

~~~yaml
dataset: learning_progress
purpose: resume_and_complete_lessons
retention:
  start_event: account_closure
  duration: defined_by_approved_policy
  action_at_expiry: delete_or_anonymize
exceptions:
  require_documented_basis: true
  require_authorized_review: true
owners:
  business: training_team
  technical: platform_team
~~~

Đây là mẫu tư duy để chỉ rõ các thông tin bắt buộc phải xác định, **không phải chính sách hoặc thời hạn mặc định**. Chuỗi *defined_by_approved_policy* phải được thay bằng quy tắc thực tế đã được phê duyệt. Thời hạn, nghĩa vụ lưu giữ và ngoại lệ cần được xác định theo trường hợp cụ thể.

**Bằng chứng:** lịch lưu giữ được duyệt, danh mục tập dữ liệu, cấu hình tác vụ hết hạn, hồ sơ ngoại lệ, kết quả rà soát định kỳ và báo cáo kiểm tra dữ liệu tồn đọng.

## 10. Giai đoạn 7 — Xóa, ẩn danh hoặc kết thúc xử lý

Xóa đúng nghĩa cần xét toàn bộ những nơi dữ liệu đã được sao chép hoặc chuyển tiếp. Xóa một hàng trong hệ thống chính chưa chắc đã loại bỏ bản xuất CSV, kho phân tích, chỉ mục tìm kiếm, bộ nhớ đệm, tệp đính kèm hoặc bản sao của đối tác.

### Phân biệt các kết quả xử lý

| Hành động | Ý nghĩa | Điểm cần kiểm tra |
| --- | --- | --- |
| **Xóa dữ liệu** | Loại bỏ dữ liệu theo phương thức, phạm vi và quy trình phù hợp. | Có bản sao, kho khác hoặc bên nhận nào vẫn giữ dữ liệu không? |
| **Ẩn danh hóa** | Xử lý để không còn khả năng nhận diện cá nhân bằng phương tiện hợp lý trong bối cảnh áp dụng. | Có khóa nối, thuộc tính hiếm hoặc khả năng tái nhận diện không? |
| **Giả danh hóa** | Thay, tách hoặc che định danh trực tiếp nhưng có thể còn cách liên kết. | Dữ liệu vẫn thường là dữ liệu cá nhân; không coi là đã ẩn danh. |
| **Hạn chế xử lý hoặc cách ly** | Giữ dữ liệu trong phạm vi kiểm soát đặc biệt khi chưa thể hoặc chưa được xóa. | Có căn cứ giữ, người chịu trách nhiệm và thời điểm đánh giá lại không? |

### Kiểm soát khi xóa

- Xác định **đối tượng và phạm vi**: một bản ghi, một tài khoản, một nhóm dữ liệu hay toàn bộ dữ liệu liên quan đến mục đích.
- Xác định **ngoại lệ hợp lệ**: nghĩa vụ giữ dữ liệu, yêu cầu bảo quản chứng cứ, tranh chấp hoặc điều kiện pháp lý khác; tránh xóa thiếu căn cứ.
- Thực hiện **xóa hoặc ẩn danh trên hệ thống hoạt động** theo quy trình kiểm soát.
- Xử lý **bản sao, kho phụ, chỉ mục, dữ liệu xuất và bên nhận**; nếu bản sao lưu không thể sửa trực tiếp, cần cơ chế giới hạn truy cập, vòng đời sao lưu và ngăn dữ liệu đã hết hạn quay trở lại khi khôi phục.
- Ghi nhận **kết quả** theo mức cần thiết để giải trình, tránh tạo một nhật ký mới chứa toàn bộ dữ liệu đáng lẽ phải xóa.
- Kiểm tra **phục hồi dữ liệu** và tác vụ đồng bộ: bản ghi đã xóa không được vô tình tạo lại từ nguồn cũ.

**Bằng chứng:** bản ghi yêu cầu và quyết định xử lý, nhật ký thao tác xóa, kết quả kiểm tra các kho có liên quan, xác nhận từ nhà cung cấp khi cần và danh sách ngoại lệ chưa kết thúc.

### Xóa theo quyền chủ thể và xóa theo lịch lưu giữ khác nhau thế nào?

Xóa theo lịch là hoạt động chủ động khi đến hạn. Yêu cầu xóa của chủ thể dữ liệu là một **sự kiện riêng** cần xem xét điều kiện, ngoại lệ và thời hạn phản hồi theo quy định áp dụng. Tổ chức có thể cần thực hiện sớm hơn lịch hoặc giữ lại một phần có căn cứ, kèm giải thích phù hợp.

## 11. Kiểm soát xuyên suốt: minh bạch, quyền chủ thể và trách nhiệm giải trình

Một số yêu cầu không chỉ xuất hiện tại một giai đoạn mà phải hoạt động trong suốt vòng đời.

### 11.1. Minh bạch như một hoạt động liên tục

Thông báo lúc thu thập là quan trọng, nhưng chưa đủ khi tổ chức thêm mục đích, bên nhận hoặc công nghệ mới. Cần có điểm kiểm tra trước thay đổi để đánh giá có phải cập nhật thông tin và cung cấp thông báo bổ sung hay không. Thông báo nên rõ loại dữ liệu, mục đích, bên liên quan, thời hạn hoặc tiêu chí lưu giữ, kênh liên hệ và quyền áp dụng.

### 11.2. Quyền của chủ thể dữ liệu không chỉ gắn với giao diện tài khoản

Người có dữ liệu có thể yêu cầu truy cập, sửa, xóa, hạn chế hoặc phản đối một số hoạt động, rút lại sự đồng ý khi áp dụng, hoặc thực hiện quyền khác theo pháp luật. Các yêu cầu cần được xử lý trên **toàn bộ hệ thống liên quan**, bao gồm dữ liệu do nhà cung cấp xử lý và dữ liệu của người chưa tạo tài khoản.

Quy trình nên có: kênh tiếp nhận, xác minh tương xứng, định vị dữ liệu, kiểm tra quyền và ngoại lệ, thực hiện, phản hồi đúng thời hạn và lưu dấu ở mức cần thiết. Không nên trả toàn bộ bản ghi có nhiều người cho một người yêu cầu nếu điều đó tiết lộ thông tin riêng tư của người khác.

### 11.3. An ninh và ứng phó sự cố

Phân quyền, mã hóa, quản lý khóa, giám sát và ứng phó sự cố là điều kiện cần hỗ trợ quyền riêng tư. Khi có dấu hiệu lộ lọt, truy cập trái phép hoặc gửi sai bên nhận, tổ chức phải kích hoạt quy trình xử lý sự cố, đánh giá tác động tới cá nhân và những nghĩa vụ thông báo hoặc khắc phục theo quy định áp dụng.

### 11.4. Quản lý thay đổi và đánh giá tác động

Những thay đổi có thể làm phát sinh yêu cầu xem xét mới:

- Thêm dữ liệu nhận diện, dữ liệu nhạy cảm hoặc tăng độ chi tiết thu thập.
- Dùng dữ liệu cho mục đích khác hoặc tạo dữ liệu suy luận về người.
- Kết hợp hai nguồn có thể tái nhận diện trước đây.
- Đưa dữ liệu cho đối tác mới, thay nơi xử lý hoặc hình thức chuyển dữ liệu.
- Sử dụng công cụ phân tích, chấm điểm hay AI ảnh hưởng đến người.
- Mở rộng quy mô, phạm vi người truy cập hoặc thời gian lưu.
- Thay đổi quy trình hỗ trợ thực hiện quyền hoặc xóa dữ liệu.

Việc đánh giá tác động quyền riêng tư giúp xem xét mục đích, mức độ cần thiết, các bên liên quan, rủi ro đối với cá nhân, biện pháp giảm thiểu và rủi ro còn lại. **Khi nào bắt buộc thực hiện, ai phê duyệt và hồ sơ cần có** phải dựa trên pháp luật cùng chính sách tổ chức áp dụng; không đặt một ngưỡng tùy ý cho mọi tình huống.

## 12. Vai trò và bằng chứng kiểm soát

Điểm kiểm soát chỉ hiệu quả khi có người sở hữu và cách chứng minh đã thực hiện.

| Nhóm vai trò | Trách nhiệm điển hình | Bằng chứng hoặc kết quả |
| --- | --- | --- |
| Chủ sở hữu nghiệp vụ/sản phẩm | Nêu mục đích, lợi ích, sự cần thiết và quyết định thay đổi yêu cầu. | Hồ sơ mục đích, yêu cầu dữ liệu, người phê duyệt nghiệp vụ. |
| Kỹ sư phần mềm/dữ liệu | Thực hiện giảm thu thập, phân quyền, lưu giữ, xóa, kiểm soát luồng dữ liệu. | Cấu hình, thiết kế kỹ thuật, kết quả kiểm tra và nhật ký vận hành phù hợp. |
| Bảo mật | Đánh giá biện pháp bảo vệ, quyền truy cập và sự cố an ninh. | Rà soát phân quyền, hồ sơ rủi ro an ninh, bằng chứng ứng phó. |
| Phụ trách quyền riêng tư/pháp lý | Tư vấn nghĩa vụ, căn cứ, thông báo, quyền chủ thể và đánh giá tác động khi cần. | Nhận xét, quyết định, phương án xử lý và hồ sơ đánh giá. |
| Mua sắm/quản lý nhà cung cấp | Kiểm soát phạm vi và điều kiện bên nhận xử lý dữ liệu. | Hồ sơ đánh giá, hợp đồng, danh mục bên xử lý và điều kiện kết thúc. |
| Vận hành/chăm sóc người dùng | Tiếp nhận yêu cầu, áp dụng quy trình hạn chế/xóa và phản hồi. | Vé xử lý, kết quả và đầu mối phối hợp. |

Bảng này minh họa cách phân công; chức danh thực tế có thể khác. Cần xác định rõ ai **thực hiện** và ai có thẩm quyền **ra quyết định**, nhất là với ngoại lệ lưu giữ, chia sẻ dữ liệu mới hoặc chấp nhận rủi ro còn lại.

### 12.1. Một kiểm soát nên được mô tả ra sao?

Mẫu thực hành:

~~~text
Mã kiểm soát: PRIV-LC-04
Giai đoạn: Trước khi xuất dữ liệu cho nhà cung cấp
Đối tượng: Dữ liệu tiến độ người học
Tiêu chí: Mục đích và bên nhận được duyệt;
          chỉ xuất trường cần thiết;
          có thỏa thuận và quyền truy cập phù hợp
Người thực hiện: Chủ sở hữu luồng tích hợp
Người quyết định: Theo quy trình phê duyệt của tổ chức
Bằng chứng: Hồ sơ luồng chia sẻ, danh sách trường,
            kết quả rà soát và cấu hình quyền
Nếu không đạt: Tạm dừng xuất, điều chỉnh phạm vi,
               chuyển đánh giá theo quy trình
Rà soát lại khi: Thay bên nhận, trường dữ liệu hoặc mục đích
~~~

Mã chỉ dùng minh họa, không phải tên kiểm soát bắt buộc. Giá trị của mẫu nằm ở **tiêu chí rõ và hành động khi không đạt**, không nằm ở việc có một biểu mẫu được điền.

## 13. Tình huống xuyên suốt: nền tảng học tập muốn thêm tính năng gợi ý

### Bối cảnh

Nền tảng đang lưu mã tài khoản, khóa đã đăng ký và trạng thái hoàn thành để người học tiếp tục khóa học. Nhóm sản phẩm muốn thêm gợi ý bài tiếp theo. Một đề xuất ban đầu là ghi mọi lần nhấp chuột, gửi toàn bộ lịch sử học cho công cụ phân tích bên ngoài và giữ dữ liệu vô thời hạn để “tối ưu mô hình”.

Hãy dùng các điểm kiểm soát để đánh giá đề xuất.

### Bước 1 — Làm rõ mục đích trước khi thiết kế

Mục tiêu có thể viết lại thành: “Gợi ý tối đa ba bài phù hợp dựa trên khóa đang học và lịch sử hoàn thành gần đây”. Từ đó, nhóm có thể kiểm tra liệu **mã khóa, chủ đề và trạng thái hoàn thành** đã đủ để gợi ý chưa, thay vì thu mọi sự kiện nhấp chuột.

**Quyết định:** bỏ các trường chưa có lý do rõ; đánh giá mục đích, căn cứ và thông báo; xem xét nguy cơ từ việc cá nhân hóa.

### Bước 2 — Kiểm soát lúc thu

Ghi nhận các sự kiện thực sự cần thiết với tên trường nhất quán và mục đích đã xác định. Không tự động đưa các đoạn văn bản tự do hoặc dữ liệu không liên quan vào sự kiện phân tích. Kiểm tra payload trong môi trường thử nghiệm để chắc chắn cấu hình thu thập khớp tài liệu.

**Quyết định:** chỉ bật những sự kiện qua kiểm tra; sửa thông báo và cơ chế lựa chọn khi cần.

### Bước 3 — Kiểm soát lưu và sử dụng

Quy định kho chứa dữ liệu, người có quyền truy cập và thời hạn. Khi tạo điểm dự đoán cho tài khoản cụ thể, coi đó là dữ liệu có thể liên quan đến cá nhân; đánh giá độ chính xác và tác động khi gợi ý hoặc báo cáo được dùng để quyết định về người học.

**Quyết định:** quyền chi tiết chỉ dành cho người có nhiệm vụ; báo cáo tổng thể dùng dữ liệu tổng hợp đã kiểm tra nguy cơ nhận diện.

### Bước 4 — Kiểm soát bên nhận

Nếu công cụ ngoài chỉ cần số liệu tổng hợp để đo hiệu suất tính năng, không xuất lịch sử học cấp cá nhân. Nếu thực sự cần xử lý dữ liệu cấp người, đánh giá vai trò nhà cung cấp, mục đích, trường dữ liệu, nơi xử lý, thỏa thuận, bảo vệ và quy trình khi kết thúc hợp tác.

**Quyết định:** không chuyển bản dữ liệu đầy đủ khi chưa được xác định phạm vi và điều kiện.

### Bước 5 — Kiểm soát thời hạn và xóa

Xác định thời gian cần dùng sự kiện để cải thiện gợi ý, cách xóa khi hết hạn, khi tài khoản đóng hoặc có yêu cầu hợp lệ. Xem xét kho phân tích, bản sao, dữ liệu xuất và bản sao lưu.

**Quyết định:** không chọn “lưu mãi”; đặt mốc rà soát, quy tắc hết hạn và bằng chứng kiểm tra.

### Bảng kết quả đánh giá mẫu

| Đề xuất | Kết quả kiểm soát | Hành động |
| --- | --- | --- |
| Thu mọi lần nhấp chuột | **Chưa đạt**: chưa chứng minh sự cần thiết. | Giới hạn sự kiện, thử mô hình với ít dữ liệu hơn. |
| Dùng trạng thái hoàn thành để gợi ý | **Cần đánh giá thêm** mục đích và căn cứ cụ thể. | Làm rõ thông báo, chất lượng dữ liệu và tác động. |
| Xuất mọi lịch sử cho bên ngoài | **Chưa đạt**: phạm vi và điều kiện bên nhận chưa rõ. | Đánh giá lại nhu cầu; ưu tiên dữ liệu tổng hợp hoặc giới hạn trường. |
| Lưu dữ liệu vô thời hạn | **Chưa đạt**: thiếu cơ sở và quy tắc hết hạn. | Xác định thời hạn/tiêu chí lưu giữ và quy trình xóa. |
| Hiển thị báo cáo nhóm đủ lớn | **Có thể phù hợp** sau kiểm tra nguy cơ nhận diện. | Thử bộ lọc, thuộc tính hiếm và khả năng đối chiếu. |

Các đánh giá ở đây là **kết quả minh họa theo dữ kiện đã cho**, không phải kết luận tuân thủ cho một hệ thống thực tế.

## 14. Cách triển khai kiểm soát trong quy trình nhóm

### 14.1. Đưa kiểm soát vào các mốc công việc

| Mốc công việc | Điểm kiểm tra cụ thể |
| --- | --- |
| Phê duyệt ý tưởng | Mục đích, người bị ảnh hưởng, loại dữ liệu và phương án giảm thu thập. |
| Duyệt thiết kế | Luồng dữ liệu, thông báo, quyền, thời hạn, quyền chủ thể và đánh giá tác động khi cần. |
| Trước khi phát hành | Dữ liệu thực sự được gửi/nhận, cấu hình quyền, kho lưu, điều kiện nhà cung cấp và quy tắc xóa. |
| Sau khi phát hành | Sai lệch thu thập, quyền dư thừa, kho phụ phát sinh, yêu cầu chủ thể và hoạt động sử dụng mới. |
| Trước khi thay đổi lớn | So sánh thay đổi về mục đích, dữ liệu, người nhận, công nghệ, phạm vi và lưu giữ. |
| Khi ngừng chức năng | Dừng thu, kết thúc tích hợp, xác định dữ liệu cần giữ có căn cứ và xóa/ẩn danh phần còn lại. |

Những mốc này có thể gắn với phiếu công việc, quy trình phát hành, rà soát kiến trúc hoặc đánh giá nhà cung cấp sẵn có. Mục tiêu là làm cho việc kiểm tra diễn ra **đúng lúc ra quyết định**, thay vì chỉ lập báo cáo sau khi dữ liệu đã đi qua nhiều hệ thống.

### 14.2. Chỉ số giúp nhận biết kiểm soát có hoạt động

Các chỉ số có thể theo dõi tùy tính chất tổ chức:

- Tỷ lệ luồng dữ liệu cá nhân có chủ sở hữu, mục đích và danh mục bên nhận rõ ràng.
- Tỷ lệ trường dữ liệu mới đã được đánh giá sự cần thiết trước khi phát hành.
- Số luồng chia sẻ được phát hiện nhưng chưa có trong danh mục.
- Số tập dữ liệu đã hết hạn nhưng vẫn tồn tại ngoài ngoại lệ được phê duyệt.
- Tỷ lệ yêu cầu chủ thể được xử lý theo thời hạn áp dụng.
- Kết quả rà soát quyền truy cập và số trường hợp quyền vượt nhu cầu.
- Tỷ lệ biện pháp giảm rủi ro từ đánh giá tác động được thực hiện và kiểm chứng.

Đừng tối ưu các tỷ lệ bằng cách đóng phiếu khi chưa xử lý. Chỉ số có ý nghĩa khi phản ánh **tình trạng thực tế** và có cách xác minh mẫu.

## 15. Các lỗi phổ biến và cách khắc phục

| Sai lầm | Vì sao gây vấn đề | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm soát tại thời điểm thu | Dữ liệu tiếp tục bị dùng, chia sẻ và lưu trong những bước sau. | Đặt điểm kiểm tra theo cả vòng đời và thay đổi mục đích. |
| Gộp mọi dữ liệu vào một thời hạn lưu | Các mục đích và nghĩa vụ có thể khác nhau. | Phân loại theo tập dữ liệu, mục đích và sự kiện bắt đầu tính hạn. |
| Xem danh sách quyền là đủ | Người có quyền kỹ thuật vẫn có thể dùng dữ liệu sai mục đích. | Kết hợp kiểm soát mục đích, phạm vi sử dụng và người nhận. |
| Xóa trên cơ sở dữ liệu chính rồi đóng việc | Bản sao, chỉ mục và đối tác có thể còn dữ liệu. | Lập bản đồ các kho và kiểm chứng quy trình xóa/kết thúc. |
| Coi bỏ tên là ẩn danh | Mã nối và dữ liệu bổ trợ vẫn có thể nhận diện người. | Đánh giá rủi ro tái nhận diện trong bối cảnh bên nhận. |
| Chỉ cập nhật chính sách sau khi tính năng chạy | Người có dữ liệu không được thông báo phù hợp tại thời điểm cần thiết. | Kiểm tra minh bạch trước thay đổi và trước khi triển khai. |
| Gắn nhãn “đã duyệt” mà thiếu tiêu chí | Không ai biết kiểm soát nào đã được thực hiện. | Lưu kết quả, bằng chứng, người quyết định và điều kiện rà soát lại. |
| Giao toàn bộ quyền riêng tư cho nhóm pháp lý | Những lựa chọn thu, lưu và xóa nằm trong thiết kế và vận hành hàng ngày. | Phân công trách nhiệm nghiệp vụ, kỹ thuật, bảo mật và quyền riêng tư. |

## 16. Bài tập tự kiểm tra

**Câu 1.** Một tính năng mới được yêu cầu thu vị trí chính xác của người học để hiển thị khóa đang học dở. Điểm kiểm soát nào cần được kích hoạt trước?

**Gợi ý:** Kiểm soát mục đích, tính cần thiết và giảm thu thập ở giai đoạn thiết kế; xác định vì sao vị trí cần cho mục đích đã nêu.

**Câu 2.** Nhóm kỹ thuật đã mã hóa dữ liệu và kiểm soát truy cập. Họ có thể dùng dữ liệu cho bất kỳ hoạt động phân tích nào không?

**Gợi ý:** Không. Cần kiểm tra mục đích, căn cứ xử lý, phạm vi dữ liệu, minh bạch, tác động và điều kiện dùng tiếp.

**Câu 3.** Một nhà cung cấp mới được thêm vào luồng gửi email tự động. Những điểm nào cần rà soát?

**Gợi ý:** Vai trò và mục đích bên nhận, trường dữ liệu cần chuyển, điều kiện hợp đồng, địa điểm xử lý, bảo vệ, thời hạn, nhà cung cấp phụ và hỗ trợ quyền chủ thể.

**Câu 4.** Người học yêu cầu xóa dữ liệu trong khi hệ thống có các bản sao lưu không sửa trực tiếp được. Nhóm vận hành cần làm gì?

**Gợi ý:** Xác minh và đánh giá yêu cầu theo điều kiện áp dụng; xử lý dữ liệu đang hoạt động, kiểm soát vòng đời bản sao lưu và ngăn bản ghi đã hết hạn bị khôi phục; ghi nhận giới hạn và quyết định có căn cứ.

**Câu 5.** Một báo cáo đã được duyệt nay bổ sung bộ lọc theo tổ có một nhân viên. Vì sao cần đánh giá lại?

**Gợi ý:** Bộ lọc mới có thể cho phép suy ra thông tin cá nhân từ dữ liệu tổng hợp. Đây là thay đổi bối cảnh và nguy cơ nhận diện.

**Câu 6.** Vì sao cần có bằng chứng ở mỗi điểm kiểm soát?

**Gợi ý:** Để giải thích tiêu chí đã xem xét, ai chịu trách nhiệm, kết quả ra sao và điều gì phải khắc phục; đồng thời hỗ trợ kiểm tra hoạt động thực tế và trách nhiệm giải trình.

## 17. Checklist thực hành cho một luồng dữ liệu

Trước khi đánh dấu luồng xử lý đã sẵn sàng, hãy xác nhận:

- [ ] Mục đích cụ thể, phạm vi và căn cứ xử lý đã được xác định.
- [ ] Các nhóm chủ thể dữ liệu và rủi ro chính đã được nhận diện.
- [ ] Mỗi trường dữ liệu có lý do cần thiết; các trường dư thừa đã được loại bỏ.
- [ ] Thông báo minh bạch và cơ chế lựa chọn, khi cần, đã được thiết kế.
- [ ] Luồng thu thập thực tế khớp với thiết kế và tài liệu.
- [ ] Các nơi lưu, bản sao, bên nhận và người có quyền truy cập đã được lập danh mục.
- [ ] Dữ liệu được dùng đúng mục đích; suy luận và báo cáo được đánh giá tác động khi cần.
- [ ] Các luồng chia sẻ và điều kiện với nhà cung cấp đã được xem xét.
- [ ] Có thời hạn hoặc tiêu chí lưu giữ, ngoại lệ có căn cứ và cách xử lý hết hạn.
- [ ] Có quy trình xóa/ẩn danh, kể cả bản sao và cơ chế khôi phục phù hợp.
- [ ] Có quy trình thực hiện quyền của chủ thể dữ liệu trên những hệ thống liên quan.
- [ ] Các trường hợp cần đánh giá tác động và phê duyệt đã được xử lý.
- [ ] Có chủ sở hữu, bằng chứng kiểm tra và điều kiện đánh giá lại khi thay đổi.

Nếu một mục chưa đạt, cần ghi rõ ảnh hưởng và hành động tiếp theo; không được dùng checklist như một lời chứng nhận tuân thủ độc lập.

## 18. Kết luận

Điểm kiểm soát privacy giúp chuyển cam kết bảo vệ quyền riêng tư thành **quyết định có tiêu chí, hành động có người chịu trách nhiệm và kết quả có thể kiểm chứng**. Chúng phải xuất hiện khi xác định mục đích, thu thập, phân loại, lưu trữ, sử dụng, suy luận, chia sẻ, lưu giữ và xóa dữ liệu; đồng thời được kích hoạt lại khi mục đích, công nghệ, bên nhận hoặc bối cảnh thay đổi.

Đối với module **SECURITY_DATA_PROTECTION_PRIVACY**, một vòng đời dữ liệu đáng tin cậy là vòng đời mà tổ chức luôn biết **vì sao dữ liệu được xử lý, dữ liệu nào thực sự cần, ai có thể bị ảnh hưởng, ai được xem, giữ trong bao lâu và kết thúc xử lý như thế nào**. Các điểm kiểm soát gắn với *Privacy by Design*, minh bạch, quyền của chủ thể dữ liệu và đánh giá tác động giúp trả lời những câu hỏi đó trong hoạt động hằng ngày.

**Khi thiết kế một luồng dữ liệu, hãy hỏi tại mỗi bước: “Điều kiện nào phải được kiểm tra trước khi dữ liệu đi tiếp, ai quyết định và bằng chứng nằm ở đâu?”**
