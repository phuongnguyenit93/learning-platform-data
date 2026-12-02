# Quyền sửa dữ liệu không chính xác

Một học viên đăng ký khóa học với tên “Trần Minh An” nhưng hệ thống nhập nhầm thành “Trần Mình An”. Học viên sửa tên trong trang hồ sơ, song chứng chỉ điện tử vẫn có tên sai; dịch vụ gửi email tiếp tục dùng tên cũ và báo cáo gửi cho đơn vị tài trợ cũng chưa đổi. Trong trường hợp này, **việc cập nhật thành công một ô nhập liệu chưa có nghĩa tổ chức đã thực hiện đầy đủ yêu cầu chỉnh sửa dữ liệu cá nhân**.

Bài thuộc chương **Quyền của chủ thể dữ liệu** trong module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là quyền sửa dữ liệu không chính xác (*right to rectification*) và cách bảo đảm thông tin đúng, đủ và cập nhật phù hợp với **mục đích xử lý**. Nội dung kết nối trực tiếp với *Privacy by Design*, giảm thu thập, xác định căn cứ và mục đích, thông báo minh bạch, chia sẻ, quyền của chủ thể, lưu giữ, xóa/hủy và đánh giá tác động quyền riêng tư.

> **Tư tưởng chính:** Quyền chỉnh sửa không phải quyền tùy ý ghi đè mọi bản ghi. Quy trình cần **xác định thông tin nào không chính xác, kiểm chứng theo bối cảnh, sửa đúng bản ghi nguồn, đồng bộ những bản sao cần thiết, bảo vệ lịch sử có nghĩa vụ lưu giữ và phản hồi có bằng chứng**. Nếu không thể chỉnh sửa vì lý do chính đáng, phải giải thích theo yêu cầu pháp luật áp dụng.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Phân biệt **dữ liệu sai**, **dữ liệu thiếu**, **dữ liệu cũ**, **dữ liệu bị tranh chấp** và **bản ghi lịch sử chính xác tại thời điểm phát sinh**.
2. Giải thích quyền xem, chỉnh sửa hoặc yêu cầu chỉnh sửa dữ liệu cá nhân tại Việt Nam, đồng thời nhận biết quyền rectification theo GDPR.
3. Thiết kế quy trình tiếp nhận, xác minh thẩm quyền, đánh giá bằng chứng, sửa đổi, điều phối bên nhận và phản hồi.
4. Định nghĩa **nguồn dữ liệu có thẩm quyền**, cách xử lý bản sao, cache, data warehouse, chứng chỉ và tài liệu đã phát hành.
5. Chọn cơ chế sửa phù hợp: thay giá trị hiện hành, bổ sung phát biểu, đánh dấu tranh chấp, tạo bản điều chỉnh hoặc giữ lịch sử có kiểm soát.
6. Thiết kế API, sự kiện và tác vụ cập nhật idempotent, có version, không ghi đè dữ liệu mới bằng event cũ.
7. Xây ma trận kiểm thử cho dữ liệu nhiều hệ thống, nhiều chủ thể, nhà cung cấp và trường hợp không thể chỉnh sửa.
8. Đánh giá rủi ro và bằng chứng hoàn tất mà không thu thập thêm dữ liệu cá nhân không cần thiết.

## 2. Vì sao độ chính xác là một nguyên tắc quyền riêng tư?

Dữ liệu cá nhân được dùng để liên hệ, tính điểm, cấp chứng nhận, xác thực hoặc ra quyết định. Một giá trị không chính xác có thể gây hậu quả thực tế:

| Dữ liệu không chính xác | Tình huống | Tác động có thể xảy ra |
| --- | --- | --- |
| Họ tên | Chứng chỉ sai tên | Khó xác minh thành tích, phải cấp lại |
| Email | Email bị nhập nhầm một ký tự | Thông báo gửi đến người khác, có thể lộ thông tin |
| Ngày sinh | Gắn sai tuổi | Xử lý sai điều kiện bảo vệ trẻ em |
| Mã học viên | Liên kết nhầm tài khoản | Truy cập hoặc sửa dữ liệu của người khác |
| Điểm kiểm tra | Lỗi tính toán/lấy nhầm bài | Kết quả đánh giá và quyết định học vụ sai |
| Tiến độ | Event nạp trùng | Hệ thống cho rằng học viên hoàn thành khi chưa hoàn thành |
| Tình trạng đồng ý | CRM giữ trạng thái cũ | Tiếp tục dùng dữ liệu theo mục đích không còn điều kiện |
| Địa chỉ liên hệ | Thông tin đã đổi | Không nhận được thông báo có liên quan |

**Độ chính xác là thuộc tính theo bối cảnh và thời điểm.** Địa chỉ liên hệ tháng trước có thể đã đúng vào tháng trước nhưng không còn phù hợp để gửi thư hôm nay. Nhận xét “giảng viên đánh giá bài là chưa đạt” có thể là một ý kiến/đánh giá cần được ghi nhận nguồn, không tự biến thành “sai sự thật” chỉ vì người học không đồng ý.

### 2.1. Chính xác khác với đầy đủ, mới và nhất quán

- **Chính xác:** giá trị phản ánh đúng sự thật hoặc trạng thái theo mục đích, thời điểm và nguồn được kiểm chứng.
- **Đầy đủ:** dữ liệu có đủ phần cần thiết cho mục đích; thiếu tên đệm có thể hoặc không thể là thiếu sót tùy cách dùng.
- **Kịp thời:** bản ghi được cập nhật khi thay đổi cần được áp dụng.
- **Nhất quán:** những nơi được kỳ vọng dùng cùng một giá trị đều tham chiếu cùng phiên bản hiện hành.
- **Có nguồn gốc:** biết dữ liệu đến từ đâu, do ai xác nhận và được sửa khi nào.

Không nên biến yêu cầu “sửa cho đúng” thành lý do thu thêm mọi giấy tờ tùy thân, chi tiết gia đình hoặc thông tin sinh trắc học. **Tính cần thiết của bằng chứng xác minh** cũng phải được đánh giá.

## 3. Nền tảng pháp lý: Việt Nam và GDPR không hoàn toàn giống nhau

### 3.1. Việt Nam: Điều 3, Điều 4 và Điều 13 Luật 91/2025/QH15

Tại Việt Nam, **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, có hiệu lực từ **01/01/2026**, quy định:

- **Khoản 3 Điều 3:** nguyên tắc bảo đảm tính chính xác của dữ liệu cá nhân và chỉnh sửa, cập nhật, bổ sung khi cần thiết; việc lưu giữ cũng gắn với mục đích.
- **Điểm c khoản 1 Điều 4:** chủ thể có quyền **xem, chỉnh sửa hoặc yêu cầu chỉnh sửa** dữ liệu cá nhân.
- **Điều 13:** chủ thể có thể tự chỉnh sửa một số loại dữ liệu theo thỏa thuận với bên kiểm soát hoặc bên kiểm soát và xử lý; có thể đề nghị các bên này chỉnh sửa. Các bên có trách nhiệm chỉnh sửa theo yêu cầu/quy định, yêu cầu bên xử lý hoặc bên thứ ba chỉnh sửa khi liên quan. Việc chỉnh sửa phải bảo đảm chính xác; nếu không thể chỉnh sửa vì lý do chính đáng thì phải thông báo cho bên yêu cầu biết.

Quyền chỉnh sửa **không** có nghĩa người gửi một email bất kỳ được thay mọi hồ sơ hay yêu cầu sửa dữ liệu thuộc người khác. Điều kiện, thủ tục, danh tính/thẩm quyền, hợp đồng và các quyền, lợi ích hợp pháp liên quan phải được xem xét.

### 3.2. Việt Nam: thủ tục và thời hạn theo Nghị định 356/2025/NĐ-CP

**Nghị định số 356/2025/NĐ-CP**, có hiệu lực từ **01/01/2026**, tại **khoản 3 Điều 5** quy định đối với yêu cầu xem, chỉnh sửa/yêu cầu chỉnh sửa hoặc cung cấp dữ liệu cá nhân **theo đúng thủ tục**:

- Bên kiểm soát hoặc bên kiểm soát và xử lý phải **phản hồi trong 02 ngày làm việc**, cung cấp thông tin về thủ tục và thực hiện trong **10 ngày**.
- Trường hợp cần yêu cầu bên xử lý hoặc bên thứ ba **chỉnh sửa** thì thực hiện trong **15 ngày**.
- Tùy tính chất và độ phức tạp, việc gia hạn được quy định **tối đa một lần, không quá 10 ngày**, phải thông báo lý do và có trách nhiệm chứng minh việc gia hạn cần thiết, hợp lý.

Các mốc này cần được vận dụng **đúng tình huống, cách tính và thủ tục áp dụng**, không tự lấy thời hạn của quyền xóa hoặc rút đồng ý áp vào quyền chỉnh sửa. Hệ thống quản lý yêu cầu phải phân loại đúng quyền ngay từ đầu và rà soát văn bản hiện hành khi vận hành.

### 3.3. GDPR: quyền rectification và các nghĩa vụ liên quan

Trong khung **GDPR** của Liên minh châu Âu:

- **Điều 5(1)(d)** nêu nguyên tắc về tính chính xác và việc thực hiện các bước hợp lý để sửa hoặc xóa dữ liệu không chính xác đối với mục đích xử lý.
- **Điều 16** quy định quyền yêu cầu chỉnh sửa dữ liệu cá nhân không chính xác **không chậm trễ vô lý**; có thể hoàn thiện dữ liệu chưa đầy đủ, kể cả bằng một tuyên bố bổ sung, xét theo mục đích xử lý.
- **Điều 18(1)(a)** liên quan quyền hạn chế xử lý trong thời gian kiểm chứng độ chính xác khi chủ thể tranh chấp độ chính xác, theo điều kiện luật.
- **Điều 19** quy định nghĩa vụ thông báo việc chỉnh sửa cho các bên nhận đã được tiết lộ dữ liệu, trừ những trường hợp luật cho phép, và thông tin về bên nhận khi chủ thể yêu cầu.
- **Điều 12** quy định điều kiện phản hồi và thời hạn chung đối với các quyền có liên quan.

**Không đồng nhất** cách diễn đạt, thời hạn và ngoại lệ của GDPR với luật Việt Nam. Nền tảng phục vụ nhiều khu vực pháp lý cần xác định khuôn khổ nào thực sự áp dụng cho từng hoạt động.

### 3.4. Phân biệt phạm vi trách nhiệm

| Vấn đề | Cách đánh giá |
| --- | --- |
| Chủ thể tự sửa | Chỉ các trường và thao tác đã được cho phép, có xác minh phù hợp |
| Chủ thể đề nghị sửa | Tiếp nhận, xác minh và quyết định theo thủ tục |
| Processor giữ bản sao | Điều phối theo vai trò/chỉ dẫn, kiểm chứng kết quả |
| Bên thứ ba độc lập nhận dữ liệu | Xác định trách nhiệm và cơ chế thông báo/phối hợp theo luật áp dụng |
| Có tranh chấp về sự thật | Đánh giá bằng chứng, nguồn và khả năng hạn chế trong lúc xác minh |
| Không thể sửa vì lý do chính đáng | Thông báo và giải thích phù hợp, không chỉ đóng ticket im lặng |

> Tài liệu này cung cấp kiến thức và cách thiết kế hệ thống, không phải kết luận pháp lý cho một yêu cầu cụ thể. Các ví dụ vận hành phải được đối chiếu luật, loại dữ liệu, nhiệm vụ nghiệp vụ và nghĩa vụ chuyên ngành khi triển khai.

## 4. Nhận diện chính xác “dữ liệu không chính xác”

Một yêu cầu chỉnh sửa có thể thuộc nhiều loại khác nhau.

| Nhóm | Ví dụ | Cách xử lý sơ bộ |
| --- | --- | --- |
| **Nhập sai (typo)** | “Minh” thành “Mình” | Đối chiếu nguồn, sửa giá trị |
| **Sai liên kết** | Điểm A lưu vào tài khoản B | Kiểm tra identity mapping và ảnh hưởng bảo mật |
| **Dữ liệu đã cũ** | Email hoặc số điện thoại cũ | Xác minh cách liên hệ mới, cập nhật các đích |
| **Thiếu thông tin cần thiết** | Họ tên chưa đủ để cấp chứng chỉ chính xác | Xác minh và bổ sung đúng mức |
| **Sai do tính toán** | Điểm tổng cộng sai vì thuật toán làm tròn | Kiểm tra nguồn và tính lại, đánh giá tác động |
| **Sai từ nguồn thứ ba** | Đối tác nhập sai ngày hoàn tất khóa | Xác minh trách nhiệm, sửa nguồn và bản sao |
| **Dữ liệu suy luận sai** | Mô hình gắn nhãn “nguy cơ bỏ học” không có cơ sở | Xem khả năng kiểm chứng, mục đích và biện pháp điều chỉnh |
| **Tranh chấp đánh giá** | Học viên cho rằng giảng viên chấm chưa công bằng | Quy trình khiếu nại/đánh giá thay vì tùy ý ghi đè |
| **Lịch sử đúng nhưng hiện tại thay đổi** | Địa chỉ tại thời điểm giao dịch cũ | Giữ dấu vết lịch sử có kiểm soát, cập nhật liên hệ hiện hành |

### 4.1. Phải trả lời “đúng cho mục đích nào, tại thời điểm nào?”

Ví dụ hệ thống có:

- `current_email` để gửi thông báo hôm nay;
- `invoice_email_at_purchase` để chứng minh thông tin trên giao dịch đã phát sinh;
- `notification_recipient_email` tại nhà cung cấp email;
- `marketing_contact_email` trong hệ thống tiếp thị nếu hoạt động phù hợp.

Việc người học đổi email hiện tại không nhất thiết làm hóa đơn lịch sử trở thành “sai”. Tuy nhiên, nếu hóa đơn ngay từ đầu ghi nhầm do lỗi hệ thống, cần xử lý theo quy trình chứng từ và yêu cầu pháp lý liên quan.

**Cùng một chuỗi dữ liệu có thể có ý nghĩa khác nhau** khi là giá trị hiện hành, bản ghi tại thời điểm hoặc dữ liệu có nguồn gốc từ người khác.

## 5. Phân biệt quyền chỉnh sửa với những quyền khác

| Quyền/cơ chế | Mục tiêu | Không nên nhầm với |
| --- | --- | --- |
| Xem/truy cập dữ liệu | Biết dữ liệu đang xử lý | Chỉ xem không tự sửa được |
| **Chỉnh sửa dữ liệu** | Sửa giá trị sai hoặc hoàn thiện thông tin theo điều kiện | Tự hủy hoặc tạo bản ghi tùy ý |
| Xóa dữ liệu | Loại bỏ dữ liệu trong phạm vi và điều kiện áp dụng | Không phải cách giải quyết mọi tranh chấp về điểm |
| Hạn chế xử lý | Giới hạn sử dụng một phần dữ liệu khi đủ điều kiện | Không nhất thiết xóa bản ghi nguồn |
| Phản đối xử lý | Yêu cầu không tiếp tục hoạt động trong hoàn cảnh luật quy định | Không đồng nghĩa dữ liệu đang sai |
| Rút đồng ý | Thay đổi căn cứ cho những hoạt động dựa trên consent | Không tự sửa thông tin liên hệ |
| Khiếu nại học vụ | Xem xét phương pháp đánh giá, điểm hoặc quyết định | Không được bỏ qua chỉ vì hệ thống có nút sửa hồ sơ |

Một yêu cầu thực tế có thể chứa **nhiều quyền**. “Điểm của tôi sai, đừng dùng nó để xếp hạng trong lúc chấm lại” cần xem xét cả **sửa dữ liệu** và **xử lý trong thời gian tranh chấp**. Không nên tự cho rằng việc tiếp nhận yêu cầu sửa buộc mọi xử lý phải dừng ngay ở mọi khuôn khổ, nhưng phải đánh giá điều kiện áp dụng và nguy cơ tiếp tục dùng dữ liệu sai.

## 6. Nguồn dữ liệu có thẩm quyền: sửa ở đâu?

Trong kiến trúc phân tán, sửa đúng chỗ là bước khó nhất.

**System of Record (SoR)** là hệ thống được xác định có thẩm quyền cho một loại thông tin hoặc một thuộc tính trong ngữ cảnh cụ thể. Không nên mặc định mọi thông tin cá nhân đều có cùng một SoR.

| Thuộc tính | Nguồn có thẩm quyền minh họa | Các bản sao/đầu ra thường gặp |
| --- | --- | --- |
| Email hiện hành | Identity/Profile Service | CRM, Notification, Support |
| Họ tên hiển thị | Profile Service sau xác minh | Chứng chỉ mới, dashboard |
| Họ tên trên chứng chỉ | Hồ sơ xác minh phục vụ cấp chứng chỉ | PDF chứng chỉ, trang xác minh |
| Điểm kết quả | Grading/Assessment Service | Progress, Certificate, Partner reports |
| Trạng thái hoàn thành | Learning Progress Service | Analytics warehouse, dashboard |
| Địa chỉ ở thời điểm giao dịch | Hệ thống giao dịch/chứng từ | Báo cáo kế toán, lưu trữ chứng từ |
| Trạng thái consent | Consent/Preference Service | Marketing worker, SDK, processor |

Lựa chọn SoR không phải chỉ theo nơi nào có dữ liệu “đầu tiên”. Cần xác định:

- Trường nào được phép tự sửa, trường nào cần xác minh bởi đơn vị chịu trách nhiệm?
- Có nhiều giá trị hợp lệ theo mục đích và thời điểm không?
- Bản ghi đến từ chủ thể, tổ chức giáo dục hay cơ quan có thẩm quyền?
- Có cần bảo toàn lịch sử và điều chỉnh bằng bản ghi bổ sung không?
- Ai quyết định khi hai nguồn mâu thuẫn?

Sửa tại **bản sao read-only** rồi để đồng bộ nguồn cũ ghi đè lại là một lỗi phổ biến.

## 7. Thiết kế kênh yêu cầu chỉnh sửa và trải nghiệm người dùng

Một nền tảng học tập nên cung cấp ít nhất hai đường tiếp nhận phù hợp:

1. **Tự phục vụ** cho trường cho phép sửa như email hoặc số điện thoại, có kiểm soát xác minh và tác động.
2. **Yêu cầu cần rà soát** cho họ tên pháp lý trên chứng chỉ, điểm đánh giá, dữ liệu xuất phát từ bên thứ ba hoặc khi người dùng không còn truy cập được tài khoản.

Giao diện phải giúp người dùng hiểu:

- Dữ liệu hiện có mà tổ chức đang dùng là gì (trong phạm vi cho phép hiển thị)?
- Người dùng muốn sửa **trường nào** và **thành giá trị nào**?
- Có cần giải thích/bằng chứng không và tại sao?
- Việc đổi sẽ ảnh hưởng những chức năng nào?
- Kênh xử lý tiếp theo, mã yêu cầu và trạng thái ở đâu?
- Khi không sửa được hoặc chỉ sửa một phần, có lý do và kênh phản hồi không?

### 7.1. Mẫu ngôn ngữ UI cho yêu cầu chỉnh sửa

> **Yêu cầu chỉnh sửa thông tin**
>
> Bạn có thể tự cập nhật một số thông tin liên hệ trong tài khoản. Nếu phát hiện họ tên trên chứng chỉ hoặc dữ liệu học tập không chính xác, hãy gửi yêu cầu qua **[kênh thực tế của nền tảng]**, cho biết thông tin cần kiểm tra và lý do. Chúng tôi sẽ xác minh theo mức cần thiết, xử lý theo quy định áp dụng và thông báo kết quả hoặc lý do không thể chỉnh sửa toàn bộ.

Đây là **mẫu học thuật**, không được đăng nguyên xi với placeholder. Thời hạn, loại chứng cứ và quy trình cụ thể phải phản ánh chính sách, pháp luật và hệ thống thực.

### 7.2. Tránh thao tác “gây khó” hoặc thu thừa dữ liệu

- Không yêu cầu người dùng tải ảnh căn cước cho mọi lỗi chính tả có thể kiểm chứng bằng tài khoản hiện tại.
- Không bắt người đã mất tài khoản đăng nhập lại bằng phương thức không thể thực hiện.
- Không dùng câu “mọi dữ liệu do hệ thống tạo ra là chính xác, không thể sửa” để vô hiệu hóa yêu cầu.
- Không buộc người dùng tạo tài khoản mới để sửa một giá trị cũ; như vậy có thể sinh thêm bản sao và mất liên kết.
- Không tự hiển thị dữ liệu của người khác trong biểu mẫu “gợi ý hồ sơ trùng”.

## 8. Xác minh danh tính và bằng chứng chỉnh sửa theo rủi ro

Yêu cầu thay đổi email, điểm hoặc hồ sơ định danh có thể bị lạm dụng để chiếm tài khoản hoặc sửa hồ sơ của người khác. Cần **xác minh tương xứng** với hậu quả của thao tác.

| Loại sửa | Rủi ro chính | Ví dụ kiểm soát |
| --- | --- | --- |
| Tên hiển thị không dùng cho chứng thực | Mạo danh hoặc nội dung không phù hợp | Phiên đăng nhập hợp lệ và kiểm tra dữ liệu |
| Email đăng nhập | Chiếm quyền tài khoản, mất thông báo | Xác minh quyền kiểm soát địa chỉ mới, bảo vệ phiên hiện tại |
| Số điện thoại khôi phục | Chiếm quyền khôi phục tài khoản | Quy trình xác minh thay đổi thông tin nhạy cảm |
| Họ tên trên chứng chỉ | Gắn sai danh tính với thành tích | Bằng chứng phù hợp, người phụ trách duyệt |
| Điểm hoặc kết quả | Gian lận/học vụ và ảnh hưởng nhiều người | Đối chiếu bài nộp, thang điểm, lịch sử chấm |
| Mã học viên/tenant | Lộ/can thiệp dữ liệu người khác | Không cho client tự sửa khóa nhận dạng |
| Thông tin từ đối tác | Sai phạm vi trách nhiệm | Xác nhận nguồn và thỏa thuận phối hợp |

Không chỉ dựa vào tên, email hoặc ID do người yêu cầu **tự khai**. Mặt khác, nếu bằng chứng đáng tin đã có trong hệ thống, không nên lặp lại yêu cầu cung cấp giấy tờ không cần.

### 8.1. Quyền đại diện và dữ liệu trẻ em

Khi phụ huynh hoặc người đại diện yêu cầu sửa dữ liệu trẻ em, cần kiểm tra thẩm quyền và điều kiện riêng theo pháp luật áp dụng. Không suy luận rằng mọi người cùng họ, cùng địa chỉ hoặc cùng đăng nhập có quyền sửa mọi hồ sơ.

Nếu một bài nộp nhóm liên quan nhiều học viên, việc sửa trường thuộc A không được làm sai dữ liệu hoặc quyền của B và C.

## 9. Chuẩn hóa quy trình xử lý yêu cầu chỉnh sửa

```mermaid
flowchart TD
    A["Người dùng phát hiện dữ liệu sai"] --> B["Tự sửa được?"]
    B -->|"Có"| C["Xác thực, kiểm tra chính sách/kiểu dữ liệu"]
    B -->|"Không"| D["Tiếp nhận yêu cầu, ghi mã và thời gian"]
    C --> E["Ghi vào nguồn có thẩm quyền"]
    D --> F["Xác minh chủ thể và thẩm quyền"]
    F --> G["Phân tích mục đích, bối cảnh và bằng chứng"]
    G --> H{"Có đủ cơ sở sửa?"}
    H -->|"Cần làm rõ"| I["Yêu cầu bổ sung hợp lý / xem hạn chế khi phù hợp"]
    I --> G
    H -->|"Có"| E
    H -->|"Không thể vì lý do chính đáng"| J["Thông báo lý do, xử lý phần có thể và kênh tiếp theo"]
    E --> K["Phát sự kiện/chỉ dẫn sửa các bản sao liên quan"]
    K --> L["Đối soát cache, search, analytics, processor và đầu ra"]
    L --> M{"Mọi đích bắt buộc đạt?"}
    M -->|"Chưa"| N["Theo dõi lỗi, retry, biện pháp giảm rủi ro"]
    N --> L
    M -->|"Đạt"| O["Phản hồi kết quả, lưu bằng chứng tối thiểu"]
```

Quy trình thực tế cần kiểm tra luật áp dụng và thời hạn của từng yêu cầu; không phải tất cả trường đều được tự sửa hoặc tự động từ chối nếu thiếu bằng chứng ban đầu.

### 9.1. Các bước có người chịu trách nhiệm

1. **Nhận yêu cầu:** phân loại dữ liệu và vấn đề; ghi thời điểm, kênh, phạm vi.
2. **Xác minh:** danh tính/thẩm quyền ở mức phù hợp, tránh lộ thông tin người khác.
3. **Xác định nguồn:** dùng data map để tìm bản ghi gốc, bản sao và bên nhận.
4. **Đánh giá:** dữ liệu nào là sai, mức tin cậy của chứng cứ, có tranh chấp hay lịch sử cần giữ?
5. **Quyết định:** sửa, bổ sung, đánh dấu tranh chấp, áp dụng hạn chế khi có điều kiện, hoặc thông báo lý do không thể sửa.
6. **Thực thi:** cập nhật đúng SoR và cơ chế phụ thuộc, không để event cũ ghi đè.
7. **Đối soát:** kiểm tra kết quả trên mọi đích thuộc phạm vi, gồm nhà cung cấp.
8. **Phản hồi:** nêu trường đã sửa, phần còn lại, lý do và cách tiếp tục.
9. **Audit:** giữ bằng chứng đủ dùng nhưng không sao chép toàn bộ giấy tờ/hồ sơ nhạy cảm.

## 10. Trạng thái yêu cầu: không đồng nhất “đã gửi” với “đã sửa”

| Trạng thái minh họa | Ý nghĩa | Điều kiện chuyển tiếp |
| --- | --- | --- |
| `received` | Đã tiếp nhận | Có mã, mốc và phân loại ban đầu |
| `verification_pending` | Cần xác minh thẩm quyền | Chưa được cấp quyền sửa nhạy cảm |
| `assessment_pending` | Đang đối chiếu nguồn/bằng chứng | Có người phụ trách và deadline |
| `disputed` | Độ chính xác đang bị tranh chấp | Xem biện pháp hạn chế khi luật áp dụng |
| `approved_for_correction` | Đã xác định phạm vi cần sửa | Có quyết định và đích xác định |
| `source_updated` | Nguồn có thẩm quyền đã đổi | Bản sao chưa chắc hoàn tất |
| `propagation_pending` | Đang đồng bộ/báo bên nhận | Có retry, trạng thái từng đích |
| `partially_completed` | Một số đích chưa xong hoặc có ngoại lệ | Cần khắc phục/giải thích |
| `verified_completed` | Đã đối soát đủ phạm vi được duyệt | Có bằng chứng và phản hồi |
| `not_correctable_with_reason` | Không thể sửa vì lý do chính đáng đã xem xét | Có thông báo phù hợp và đường tiếp theo |

Không cho phép sửa một cách tùy ý từ `received` sang `verified_completed` nếu chưa kiểm chứng. Ngược lại, không cần giả vờ sửa một dữ liệu đúng: **kết luận không chỉnh sửa có lý do chính đáng cũng cần được ghi nhận, giải thích và bảo vệ quyền liên quan**.

## 11. Chọn phương pháp chỉnh sửa theo loại dữ liệu

Có ít nhất năm chiến lược kỹ thuật/nghiệp vụ:

| Phương pháp | Dùng khi | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Sửa giá trị hiện hành** | Email, số liên hệ hiện tại được xác minh | Trạng thái cũ ở cache/processor, chiếm quyền tài khoản |
| **Bổ sung dữ liệu** | Tên chưa đủ, thiếu yếu tố bắt buộc cho mục đích | Thu thừa, thay đổi giá trị lịch sử |
| **Ghi bản điều chỉnh/correction event** | Chứng chỉ đã phát hành, kết quả nghiệp vụ cần dấu vết | Giữ bản cũ công khai, bản mới không được dùng |
| **Gắn trạng thái đang tranh chấp** | Điểm thi hoặc dữ liệu đánh giá chưa thể kết luận | Tiếp tục dùng dữ liệu bị tranh chấp trong quyết định rủi ro |
| **Sửa ánh xạ/lineage** | Dữ liệu của A bị gán nhầm cho B | Lộ/can thiệp hồ sơ người khác, báo cáo sai |

Sửa bản ghi không đồng nghĩa phải xóa sạch lịch sử thay đổi. **Có trường hợp cần giữ bản gốc theo nghĩa vụ**, nhưng phải bảo vệ mục đích của bản gốc, tránh sử dụng nó như dữ liệu hiện hành.

### 11.1. Ví dụ: chứng chỉ đã ký số

Nếu tên trên chứng chỉ PDF đã được ký số, sửa trực tiếp vài byte có thể làm sai tính toàn vẹn chữ ký. Giải pháp phù hợp có thể là:

1. Xác minh tên đúng và thẩm quyền yêu cầu.
2. Đánh dấu bản cũ **không còn hiệu lực sử dụng** trong hệ thống xác minh khi phù hợp.
3. Cấp bản chứng chỉ đã đính chính với mã/phiên bản và chữ ký mới.
4. Liên kết lịch sử đính chính, bảo vệ bản cũ theo nghĩa vụ.
5. Cập nhật trang xác minh chứng chỉ và thông báo bên nhận liên quan trong phạm vi cần thiết.

Đây là quyết định thiết kế kết hợp nghiệp vụ và pháp lý, **không phải quy tắc bắt buộc giống nhau cho mọi chứng chỉ**.

## 12. Đánh giá độ chính xác của điểm và quyết định học vụ

Một điểm số là **dữ liệu cá nhân liên quan đến người học**, nhưng sửa điểm cần quy trình kiểm chứng khác với sửa lỗi chính tả.

Các câu hỏi:

- Có bị ghép nhầm bài nộp với học viên không?
- Có lỗi tính điểm, import/export, làm tròn hoặc xử lý bài nộp muộn không?
- Thang điểm/rubric được áp dụng đúng phiên bản không?
- Kết quả là dữ kiện số học sai hay đánh giá chuyên môn đang bị tranh chấp?
- Có dữ liệu của người khác, giảng viên hoặc đơn vị đánh giá độc lập không?
- Có quyết định ảnh hưởng đáng kể đã dựa trên điểm cần xem xét lại không?

Ví dụ, nếu điểm hiện là 65 do hệ thống bỏ sót 20 điểm câu tự luận đã được giảng viên chấm, việc sửa có cơ sở kỹ thuật. Nếu người học không đồng ý với nhận xét chuyên môn, cần kênh phúc khảo và ghi nhận kết quả, không tự thay bằng một giá trị do học viên chọn.

### 12.1. Tranh chấp không phải lý do bỏ qua quyền

Nếu chưa xác định được sự thật, cần **xác minh, ghi nhận tình trạng tranh chấp và cân nhắc biện pháp đối với việc sử dụng dữ liệu** theo luật áp dụng. Trong GDPR, Điều 18(1)(a) có cơ chế hạn chế xử lý trong thời gian xác minh độ chính xác khi đủ điều kiện.

Không nên tuyên bố “hệ thống tạo dữ liệu nên luôn chính xác” hoặc “bất kỳ dữ liệu nào người dùng phản đối đều phải xóa ngay”. Cả hai đều thiếu phân tích.

## 13. Mô hình trường dữ liệu: thời điểm và phiên bản

Một bảng chỉ có `student_id` và `email` không phản ánh đầy đủ tình huống khi nhiều thay đổi cạnh tranh nhau.

Một bản ghi có thể phân biệt:

```yaml
recordId: profile-student-demo
subjectRef: subject-demo
field: contactEmail
currentValue: learner-new@example.test
version: 8
validFrom: "2026-11-20T09:00:00Z"
sourceSystem: identity_service
verificationLevel: verified_control_of_new_email
sourceRequestRef: rectification-request-104
lastCorrectionAt: "2026-11-20T09:00:00Z"
downstreamStatus:
  notification_service: verified
  support_system: pending
```

**Mẫu này chỉ để minh họa cấu trúc**, không phải lời khuyên đưa địa chỉ email thật lên log, bảng audit hay tài liệu hướng dẫn. Với dữ liệu nhạy cảm, bằng chứng thường nên lưu dạng tham chiếu và hạn chế đọc nội dung trước/sau khi sửa.

### 13.1. Thời gian hiệu lực và thời gian ghi nhận

Phân biệt:

- **Valid time:** từ khi nào giá trị được coi là đúng trong thế giới nghiệp vụ.
- **Transaction time:** khi nào hệ thống ghi nhận hoặc sửa dữ liệu.
- **Review time:** khi nào quyết định xác minh đã được đưa ra.
- **Propagation time:** khi nào từng bản sao/bên nhận đã áp dụng.

Nếu một điểm được sửa ngày 20/11 do lỗi đã xảy ra từ tháng 10, hệ thống có thể cần sửa các quyết định dẫn xuất trong giai đoạn giữa hai mốc. Không được chỉ sửa timestamp `updated_at` rồi bỏ qua báo cáo hoặc chứng chỉ đã phát hành.

## 14. Cập nhật an toàn trong database: tránh ghi đè trạng thái mới

Ví dụ SQL minh họa **optimistic concurrency** để ngăn một yêu cầu cũ ghi đè thông tin mới:

```sql
-- Ví dụ PostgreSQL, dữ liệu và tên bảng giả lập.
UPDATE student_profiles
SET
    contact_email = :verified_new_email,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE student_id = :verified_student_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version
RETURNING student_id, version;
```

Một hàng được trả về chỉ chứng minh update theo điều kiện đã diễn ra; **không tự chứng minh thẩm quyền người gọi**, việc xác minh email mới hoặc việc đồng bộ các nơi khác.

Nếu không có hàng nào được trả về:

- Có thể phiên bản đã đổi; phải đọc lại trạng thái và đánh giá xung đột.
- Có thể sai tenant hoặc ID; không tiết lộ sự tồn tại của dữ liệu người khác.
- Không tự bỏ điều kiện `version` để “chạy cho xong”.
- Cần kiểm tra bên nào có quyền chỉnh sửa trường này.

Thao tác update nên nằm trong giao dịch phù hợp với việc ghi **correction event/outbox** để tránh “DB đổi nhưng sự kiện đồng bộ không được phát”.

## 15. Đồng bộ các nơi lưu và dữ liệu dẫn xuất

Một sửa đổi phải được xem xét theo **bản đồ dữ liệu**, không chỉ một service.

```mermaid
flowchart LR
    U["Học viên / người đại diện hợp lệ"] --> R["Cổng yêu cầu"]
    R --> V["Xác minh và quyết định sửa"]
    V --> S[("Source of Record")]
    S --> O["Transactional Outbox"]
    O --> E["Correction Event Bus"]
    E --> C["Cache / Search"]
    E --> N["Notification / CRM"]
    E --> W["Warehouse / Analytics"]
    E --> P["Processor / Third party theo trách nhiệm"]
    C --> Q["Đối soát"]
    N --> Q
    W --> Q
    P --> Q
    Q --> A["Phản hồi và audit tối thiểu"]
```

### 15.1. Mỗi đích có phương án khác nhau

| Đích | Thường phải kiểm tra | Cạm bẫy |
| --- | --- | --- |
| Database nguồn | Đã sửa đúng giá trị, bản ghi, tenant và phiên bản? | Sửa sai người hoặc sai nguồn |
| Replica/cache | Có làm mới/xóa phiên bản cũ không? | UI thấy cũ dù nguồn đã mới |
| Search index | Có reindex các trường chứa giá trị cũ không? | Kết quả tìm kiếm vẫn hiển thị sai |
| Object/PDF | Có cấp lại/đính chính tài liệu không? | Chỉnh sửa phá chữ ký hoặc mất lịch sử |
| Email provider | Tên/địa chỉ dùng cho lần gửi tiếp theo đã đúng? | Tiếp tục gửi cho email cũ, lộ dữ liệu |
| CRM | Đối tác có nhận và áp dụng thay đổi theo phạm vi không? | Mới báo nhận, chưa sửa |
| Warehouse | View/tập dữ liệu dẫn xuất có cần cập nhật hay đánh dấu lịch sử? | Tái tạo giá trị cũ trong batch job |
| Dashboard | Hiển thị giá trị đúng hoặc cảnh báo đang tranh chấp? | Báo cáo đã xuất tiếp tục bị hiểu là hiện hành |
| Backup/snapshot | Restore có phục hồi trạng thái cũ không? | Lấy lại dữ liệu sai sau khôi phục |
| Logs/audit | Có cần giữ lịch sử đúng mục đích và quyền hạn? | Sửa mọi log phá bằng chứng hoặc lộ giá trị nhạy cảm |

**Không mặc định:** tất cả log và snapshot phải bị viết lại ngay lập tức. Cần phân tích mục đích của bản ghi lịch sử, nghĩa vụ, chính sách backup, quyền truy cập và cách khôi phục dữ liệu đúng trạng thái sau sự cố. Nhưng không được tiếp tục lấy giá trị cũ làm nguồn hiện hành khi đã được xác định là sai.

## 16. Điều phối bất đồng bộ: event không được tạo sai lệch mới

Ví dụ một yêu cầu sửa email được xác minh:

1. Identity Service cập nhật `email` từ v7 lên v8.
2. Giao dịch ghi `CorrectionApproved` vào outbox.
3. Notification Service và CRM nhận sự kiện, cập nhật bản sao.
4. Job xuất dữ liệu cũ còn chứa email v7 đến muộn.
5. Nếu không kiểm tra version, job cũ có thể ghi đè v8 và tái tạo thông tin sai.

### 16.1. Hợp đồng sự kiện minh họa

```json
{
  "eventType": "PersonalDataCorrected",
  "correctionId": "CORR-DEMO-104",
  "subjectRef": "scoped-subject-id",
  "dataClass": "contact_email",
  "sourceVersion": 8,
  "effectiveAt": "2026-11-20T09:00:00Z",
  "originSystem": "identity_service",
  "targetHint": "authorized-consumer-scope"
}
```

Nên truyền **tham chiếu và phiên bản** thay vì broadcast toàn bộ email cũ/mới qua event bus nếu consumer có thể đọc dữ liệu đã được bảo vệ từ API theo quyền. Nếu cần truyền giá trị để cập nhật, phải giới hạn người nhận, bảo vệ kênh, thời hạn và log.

### 16.2. Những tính chất kỹ thuật cần có

- **Idempotency:** xử lý cùng `correctionId` nhiều lần không tạo nhiều bản ghi sai.
- **Monotonic versioning:** không áp dụng sự kiện phiên bản thấp hơn trạng thái đã ghi.
- **Transactional outbox:** không mất sự kiện khi DB đã commit mà queue bị lỗi.
- **Retry + dead-letter:** có cơ chế theo dõi và xử lý lỗi bền vững.
- **Reconciliation:** kiểm tra các đích sau sự kiện, không chỉ dựa vào trạng thái “đã phát”.
- **Scoped identity:** mã tham chiếu đúng tenant và subject, không phát lộ người dùng khác.
- **Chặn ghi ngược:** batch import từ đối tác không tự coi dữ liệu cũ là nguồn có thẩm quyền.

## 17. Ví dụ TypeScript: lập kế hoạch và kiểm tra sửa đổi

Đoạn mã sau minh họa cách tách **quyết định đã xác minh** khỏi **tác vụ kỹ thuật cần thực hiện**. Nó không phải công cụ tự phán định yêu cầu pháp lý.

```ts
type Target = "identity" | "search" | "notification" | "crm";

type VerifiedCorrection = {
  requestId: string;
  subjectRef: string;
  tenantId: string;
  field: "displayName" | "contactEmail";
  verified: true;
  approved: true;
  sourceVersion: number;
  newValueRef: string; // Tham chiếu tới giá trị được bảo vệ.
};

type Task = {
  target: Target;
  correctionId: string;
  sourceVersion: number;
  status: "queued" | "applied" | "failed" | "not_applicable";
};

function planCorrection(
  request: VerifiedCorrection,
  mappedTargets: readonly Target[],
): Task[] {
  // Phải xác thực và kiểm chứng approved ở backend trước khi gọi.
  const unique = [...new Set(mappedTargets)];
  return unique.map((target) => ({
    target,
    correctionId: request.requestId,
    sourceVersion: request.sourceVersion,
    status: "queued",
  }));
}

function shouldApplyVersion(
  incomingVersion: number,
  storedVersion: number,
): boolean {
  return Number.isInteger(incomingVersion)
    && incomingVersion > storedVersion;
}

function isReconciled(tasks: readonly Task[]): boolean {
  return tasks.length > 0 && tasks.every((t) =>
    t.status === "applied" || t.status === "not_applicable",
  );
}
```

**Giới hạn của ví dụ:**

- Kiểu `verified: true` không tự xác minh danh tính; việc tạo đối tượng phải nằm sau quy trình đáng tin cậy.
- `mappedTargets` phải được tạo từ data map/backend đã phê duyệt, không từ client tự khai.
- `not_applicable` cần có lý do đã kiểm tra, không là cách bỏ qua một đích lỗi.
- Không truyền `newValueRef` nếu tham chiếu có thể bị dùng để đọc dữ liệu trái quyền.
- Version cần có **phạm vi nhất quán**: theo chủ thể, trường, nguồn và tenant, không ghép bừa các dãy version của hệ thống khác.
- Việc đánh giá nguồn, kiểm soát tài liệu lịch sử, ngoại lệ và quyền của người khác vẫn cần lớp nghiệp vụ.
- Để kết luận hoàn tất, ngoài trạng thái tác vụ còn cần kiểm chứng **dữ liệu thực tế tại các đích bắt buộc**.

## 18. Test TypeScript: chống ghi đè và thiếu đích

Ví dụ dùng Vitest để minh họa kiểm thử unit; giả định các hàm ở mục trước được export từ module ứng dụng.

```ts
import { describe, expect, it } from "vitest";

describe("personal data rectification", () => {
  it("rejects stale versions", () => {
    expect(shouldApplyVersion(7, 8)).toBe(false);
    expect(shouldApplyVersion(8, 8)).toBe(false);
    expect(shouldApplyVersion(9, 8)).toBe(true);
  });

  it("creates one task for each distinct mapped target", () => {
    const request: VerifiedCorrection = {
      requestId: "CORR-104",
      subjectRef: "subject-demo",
      tenantId: "tenant-demo",
      field: "contactEmail",
      verified: true,
      approved: true,
      sourceVersion: 8,
      newValueRef: "vault-value-104",
    };
    const tasks = planCorrection(
      request, ["identity", "search", "search", "notification"],
    );
    expect(tasks).toHaveLength(3);
  });

  it("does not close when a mandatory target is still pending", () => {
    expect(isReconciled([
      {
        target: "identity", correctionId: "CORR-104",
        sourceVersion: 8, status: "applied",
      },
      {
        target: "crm", correctionId: "CORR-104",
        sourceVersion: 8, status: "queued",
      },
    ])).toBe(false);
  });
});
```

Đây chỉ là các test **logic điều phối**. Test tích hợp phải xác nhận bản ghi thực sự được sửa đúng người, cache được làm mới, processor thực hiện thay đổi, dữ liệu cũ không trở lại sau import/replay/restore và phản hồi với chủ thể có bằng chứng. Trong production, cần thêm bảo vệ truy cập, lỗi mạng, giao dịch, timeout, tenant isolation và quản lý vòng đời log.

## 19. Tranh chấp dữ liệu và nguy cơ ra quyết định từ thông tin sai

Không phải mọi yêu cầu có thể được kết luận ngay. Khi dữ liệu đang bị tranh chấp, rủi ro lớn nhất đôi khi là **tiếp tục sử dụng nó để đưa ra quyết định** trước khi xác minh.

Ví dụ:

- Điểm cuối kỳ bị tranh chấp nhưng hệ thống tự động từ chối cấp chứng nhận.
- Sai ngày sinh khiến học viên bị phân loại sai nhóm tuổi.
- Bản ghi cảnh báo gian lận có khả năng liên kết nhầm tài khoản.
- Mô hình phân tích “nguy cơ bỏ học” dùng nguồn dữ liệu thiếu hoặc sai.

Một thiết kế có thể lưu trạng thái `accuracy_under_review` cho một trường/tập dữ liệu, sau đó xác định **những hoạt động phải được hạn chế** nếu pháp luật và mức rủi ro yêu cầu. Không nên tự hiểu “có tranh chấp” = “mọi xử lý phải dừng” hoặc “chỉ cần sửa hiển thị là xong”.

### 19.1. Đánh giá bằng chứng

| Bằng chứng | Có thể chứng minh | Giới hạn |
| --- | --- | --- |
| Chủ thể khai giá trị mới | Có yêu cầu cần xem xét | Không tự chứng minh mọi dữ liệu khác là sai |
| Xác minh quyền kiểm soát email | Người dùng kiểm soát email mới | Không chứng minh họ có quyền sửa điểm |
| Bài nộp và rubric | Nguồn để kiểm tra điểm | Vẫn có thể cần đánh giá chuyên môn |
| Log import phiên bản | Xác định nguyên nhân lỗi nạp | Log có thể thiếu hoặc bị sai phạm vi |
| Chứng từ đã ký | Trạng thái tài liệu ở thời điểm | Thay đổi hiện tại có thể cần điều chỉnh chứ không sửa lịch sử |
| Xác nhận bên thứ ba | Hỗ trợ đối soát bản sao | Cần xem bên thứ ba có thẩm quyền/đủ dữ liệu không |

Không nên lưu bản sao vô hạn của giấy tờ xác minh trong ticket. Nếu cần lưu chứng cứ, áp dụng mục đích, phân quyền và thời hạn phù hợp.

## 20. Quản lý bên xử lý và bên nhận độc lập

Theo Điều 13 Luật Việt Nam, bên kiểm soát hoặc bên kiểm soát và xử lý cần xử lý việc chỉnh sửa theo quy định và yêu cầu bên xử lý/bên thứ ba chỉnh sửa khi liên quan. Trong GDPR, Điều 19 quy định nghĩa vụ thông báo tới các bên nhận đã nhận dữ liệu trong phạm vi và ngoại lệ được quy định.

### 20.1. Giao việc không có nghĩa đã hoàn tất

Một quy trình nên phân biệt:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `sent` | Đã gửi thông báo/yêu cầu sửa đến bên nhận |
| `acknowledged` | Bên nhận xác nhận tiếp nhận |
| `applied` | Bên nhận báo đã sửa/áp dụng |
| `verified` | Có đối soát hoặc bằng chứng cần thiết |
| `failed` | Chưa thực hiện, cần retry hoặc xử lý sự cố |
| `exception_reviewed` | Có giới hạn/ngoại lệ đã đánh giá, không tự coi là sửa xong |

Hợp đồng và danh mục bên xử lý nên nêu **cách tiếp nhận chỉ dẫn sửa, định danh bản ghi, thời hạn hợp tác, xác nhận kết quả, cách xử lý bản sao và quy trình khi hợp đồng kết thúc**.

### 20.2. Bên nhận không phải lúc nào cũng là processor

Nếu nền tảng gửi tiến độ cho một trường đối tác để họ tự quyết định việc xét học bổng, trường đó có thể có vai trò và nghĩa vụ **độc lập**. Cần đánh giá quan hệ và cơ chế liên lạc phù hợp, không hứa “chúng tôi sửa được tất cả dữ liệu của mọi đối tác” nếu không có quyền hoặc khả năng như vậy.

Tuy nhiên, thiếu quyền sửa trực tiếp ở bên độc lập không miễn trách nhiệm **xác định, thông báo và phối hợp đúng phạm vi theo luật áp dụng**.

## 21. Câu chuyện thực hành: sửa tên trên chứng chỉ đã cấp

### 21.1. Bối cảnh

Học viên H có hai dữ liệu:

- Profile ghi tên đúng sau khi họ tự sửa.
- Chứng chỉ PDF cũ còn tên sai và có mã xác minh công khai.
- Search index vẫn tìm theo tên sai.
- Một trường đối tác đã nhận bản báo cáo thành tích trước đó.

### 21.2. Phân tích các điểm sai

| Thành phần | Trạng thái | Quy trình cần kiểm tra |
| --- | --- | --- |
| Profile Service | Đúng | Giá trị được xác minh và có version |
| Certificate Service | Sai | Nguồn tên, chữ ký, quy trình đính chính/cấp lại |
| Trang xác minh | Sai | Vô hiệu/đánh dấu bản cũ, liên kết bản mới |
| Search index | Cũ | Reindex theo version đúng |
| Partner report | Chứa tên cũ | Thông báo/điều phối theo vai trò và nghĩa vụ |
| Analytics | Có thể có dữ liệu liên kết | Kiểm tra có tên hoặc mã dẫn xuất cần sửa không |
| Backup | Có snapshot cũ | Restore không đưa giá trị sai trở lại làm bản hiện hành |

### 21.3. Trình tự giải quyết

1. Tiếp nhận yêu cầu đính chính, xác minh đúng học viên.
2. Đối chiếu chứng cứ tên theo quy trình chứng chỉ.
3. Xác định bản chứng chỉ nào đang có hiệu lực; ghi quyết định sửa.
4. Cấp lại/đính chính phù hợp và cập nhật dịch vụ xác minh.
5. Làm mới search index, các trang hiện hành và thông báo bên nhận có liên quan.
6. Theo dõi partner đã nhận và áp dụng yêu cầu khi có trách nhiệm.
7. Kiểm tra một yêu cầu truy vấn mới không trả bản chứng chỉ cũ như bản còn hiệu lực.
8. Trả lời học viên với phạm vi đã sửa, phần còn chờ và cách kiểm chứng.
9. Lưu bằng chứng tối thiểu, không phát hành dữ liệu cá nhân không cần.

### 21.4. Tiêu chí pass/fail

- **Pass:** chứng chỉ mới đúng tên, chữ ký/phiên bản hợp lệ; trang xác minh thể hiện trạng thái đúng; search không tiếp tục dùng tên cũ như hiện hành; bản ghi điều phối đối tác có kết quả; phản hồi học viên trung thực.
- **Fail:** UI sửa đúng nhưng chứng chỉ cũ vẫn được xác nhận là hiện hành; partner chưa xử lý nhưng ticket ghi hoàn tất; một job import ban đêm ghi đè lại tên sai; hồ sơ của một học viên khác bị thay do lỗi ID.

## 22. Bảng kiểm thử từ đầu đến cuối

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| RECT-01 | Học viên tự sửa tên hiển thị trong phạm vi cho phép | Cập nhật đúng nguồn và phiên bản |
| RECT-02 | Người dùng sửa email đăng nhập nhưng chưa xác minh quyền kiểm soát | Không cho chiếm quyền hoặc chuyển thông báo nhạy cảm |
| RECT-03 | Học viên A sửa dữ liệu học viên B bằng ID trên URL | Backend từ chối, không lộ hồ sơ B |
| RECT-04 | Tài khoản tenant A cố sửa bản ghi tenant B | Từ chối theo bản ghi và tenant |
| RECT-05 | Yêu cầu chỉnh sửa dữ liệu trẻ qua người đại diện | Kiểm tra thẩm quyền, không đoán quan hệ |
| RECT-06 | Tên trên chứng chỉ sai do lỗi nhập | Đính chính/cấp lại theo quy trình, bản cũ được quản trị |
| RECT-07 | Tranh chấp điểm thi mà chưa có kết luận | Ghi tình trạng, xác minh theo quy trình học vụ |
| RECT-08 | Điểm bị sai do lỗi tính toán đã chứng minh | Sửa nguồn, tính lại các kết quả dẫn xuất cần thiết |
| RECT-09 | Một yêu cầu bị từ chối vì lý do chính đáng | Thông báo lý do/phạm vi theo luật, không đóng im lặng |
| RECT-10 | Source DB sửa xong nhưng cache còn cũ | Không đánh dấu toàn bộ đã hoàn tất |
| RECT-11 | Search index dùng tên cũ | Reindex hoặc loại trừ phiên bản cũ |
| RECT-12 | CRM nhận yêu cầu nhưng chưa cập nhật | Trạng thái khác `verified_completed` |
| RECT-13 | Event phiên bản cũ đến sau bản mới | Không ghi đè giá trị hiện hành |
| RECT-14 | Một event bị nhận nhiều lần | Không tạo sửa trùng, phiên bản sai hoặc gửi lặp ngoài kiểm soát |
| RECT-15 | Queue thất bại khi DB đã cập nhật | Outbox/retry bảo đảm đối soát |
| RECT-16 | Job ETL đêm nạp lại tên cũ | Phát hiện stale source và chặn ghi ngược |
| RECT-17 | Chứng từ giao dịch giữ địa chỉ tại thời điểm phát sinh | Phân biệt lịch sử đúng và địa chỉ hiện hành |
| RECT-18 | Bản sửa điểm ảnh hưởng chứng chỉ đã cấp | Có quy trình đánh giá và cấp lại/đính chính khi phù hợp |
| RECT-19 | Bài nhóm chứa dữ liệu của nhiều người | Không sửa dữ liệu người khác ngoài phạm vi |
| RECT-20 | Học viên không còn đăng nhập | Có kênh nhận và xác minh thay thế |
| RECT-21 | Email bị gửi tới địa chỉ sai trước khi sửa | Xem nguy cơ lộ dữ liệu, giảm rủi ro và sửa luồng liên quan |
| RECT-22 | Đã sửa tên nhưng file export cũ vẫn được dùng | Xác định phạm vi các bên nhận và xử lý theo nghĩa vụ |
| RECT-23 | Restore backup mang dữ liệu sai quay lại | Hệ thống áp dụng lại correction event/đối soát |
| RECT-24 | Người dùng cung cấp bằng chứng có dữ liệu nhạy cảm thừa | Không lưu thừa, kiểm soát kênh/bằng chứng |
| RECT-25 | Yêu cầu đúng thủ tục sắp vượt mốc áp dụng | Có cảnh báo deadline và quy trình gia hạn hợp lệ khi cần |
| RECT-26 | Người dùng yêu cầu kiểm chứng kết quả | Phản hồi rõ trường đã sửa và phần chưa thể sửa |
| RECT-27 | Một hệ thống đích bị bỏ sót trong data map | Kiểm thử phát hiện thiếu phạm vi và khắc phục |
| RECT-28 | Bên nhận độc lập tự quản mục đích riêng | Không hứa sửa thay mọi nơi; đánh giá phối hợp theo luật |

**Mỗi ca test** cần nêu điều kiện trước, môi trường, dữ liệu giả lập, phạm vi pháp luật/chính sách, hành động, kết quả dự kiến và bằng chứng đầu cuối. Chỉ kiểm tra response HTTP 200 không chứng minh quyền đã được đáp ứng.

## 23. Kiểm tra thời hạn và chất lượng phản hồi

Theo phạm vi đã nêu tại **khoản 3 Điều 5 Nghị định 356/2025/NĐ-CP**, những mốc 02 ngày làm việc phản hồi, 10 ngày thực hiện, 15 ngày khi cần bên xử lý/bên thứ ba chỉnh sửa và khả năng gia hạn một lần tối đa 10 ngày là những tham số nghiệp vụ đáng chú ý ở Việt Nam. Cần kiểm tra **đúng thời điểm bắt đầu tính, điều kiện yêu cầu hợp lệ và việc thông báo gia hạn** theo quy định, không chỉ cộng ngày trong mã nguồn.

### 23.1. Một bản ghi deadline nên có

```yaml
requestId: CORR-DEMO-104
rightType: rectification
jurisdiction: VN
receivedAt: "2026-11-20T09:00:00Z"
proceduralValidity: to_be_verified
acknowledgement:
  status: pending
  dueRuleRef: VN_DECREE_356_ART_5_P3
execution:
  status: pending
  requiresThirdParty: true
  dueRuleRef: VN_DECREE_356_ART_5_P3
extension:
  requested: false
  approved: false
  reasonRef: null
ownerRole: rights_operations
```

**Không tự biến các trường minh họa thành quyết định pháp lý.** Hệ thống thật phải làm rõ lịch ngày làm việc, thời điểm nhận hợp lệ, múi giờ, các điều kiện, ngoại lệ, phạm vi gia hạn và người phê duyệt.

### 23.2. Phản hồi hoàn tất nên có gì?

- Xác định yêu cầu và dữ liệu được xem xét theo phạm vi.
- Nêu phần đã sửa, bổ sung hoặc đính chính và hiệu lực, tránh hiển thị dữ liệu nhạy cảm không cần.
- Nêu phần còn chờ ở processor/đối tác, nếu có, và hướng tiếp tục.
- Giải thích trường hợp không thể sửa vì lý do chính đáng theo luật.
- Nêu cách liên hệ, khiếu nại hoặc yêu cầu xem xét lại theo quy định áp dụng.
- Bảo vệ kênh phản hồi để không gửi thông tin nhạy cảm tới email chưa xác minh.

**Không nói “đã sửa toàn bộ” khi chỉ sửa bảng nguồn.** Ngược lại, nếu một bản lịch sử được giữ đúng nghĩa vụ, cần phân biệt bản đó với dữ liệu hiện hành đã được sửa.

## 24. Theo dõi sự cố, rủi ro và cải tiến Privacy by Design

Một lỗi sửa dữ liệu có thể tiết lộ vấn đề hệ thống lớn hơn:

- Nhập liệu không kiểm tra format hoặc nhập nhầm ID.
- Không có nguồn dữ liệu có thẩm quyền rõ ràng.
- Dữ liệu bị sao chép tới nhiều nơi mà không có lineage.
- Không có quyền theo bản ghi/tenant.
- ETL dùng `SELECT *` và chuyển trường liên hệ không cần thiết.
- Bên xử lý không có kênh nhận yêu cầu chỉnh sửa.
- Job restore không áp dụng lại các thay đổi sau snapshot.
- Một quyết định quan trọng dựa vào dữ liệu không có chất lượng được kiểm chứng.

Nếu dữ liệu sai đã làm lộ thông tin, cấp nhầm quyền hoặc gây thiệt hại, cần xem xét **quy trình sự cố và nghĩa vụ liên quan**, không coi đó chỉ là lỗi chính tả đã sửa.

### 24.1. Đánh giá tác động quyền riêng tư khi nào?

Nên xem xét đánh giá tác động phù hợp khi:

- Hệ thống xử lý dữ liệu nhạy cảm hoặc trẻ em.
- Tên/mã định danh sai có thể làm lộ hồ sơ giữa các tenant.
- Dữ liệu sai ảnh hưởng quyết định tự động có tác động đáng kể.
- Nhiều bên nhận và kho dữ liệu khiến không thể cập nhật đồng bộ.
- Một thuật toán suy luận tạo nhãn cá nhân khó kiểm chứng.
- Quy trình sửa cần thu thập giấy tờ nhận dạng có rủi ro lớn.
- Không thể xác minh nguồn/độ chính xác nhưng vẫn sử dụng dữ liệu để ra quyết định.

**Cải thiện từ gốc**: thu ít dữ liệu hơn, thiết kế validation theo mục đích, chuẩn hóa identity, hạn chế bản sao, có data lineage, version và quy trình quyền từ đầu.

## 25. Chỉ số để biết quyền chỉnh sửa có được thực hiện thực chất

| Chỉ số | Ý nghĩa | Cách tránh hiểu nhầm |
| --- | --- | --- |
| Tỷ lệ yêu cầu có phân loại và owner | Khả năng tiếp nhận và giao việc | Có owner chưa chứng minh đã sửa |
| Thời gian từ nhận đến phản hồi | Theo dõi mốc thủ tục | Dùng đúng lịch làm việc/luật áp dụng |
| Thời gian từ duyệt đến sửa SoR | Hiệu quả thực thi kỹ thuật | Chưa gồm bên nhận |
| Tỷ lệ đích đã đối soát | Độ bao phủ end-to-end | Phải biết tổng đích thực sự |
| Số yêu cầu chưa hoàn tất theo mức độ rủi ro | Công việc còn tồn | Đừng chỉ đếm ticket đã đóng |
| Số lỗi ghi đè bởi event cũ | Chất lượng đồng bộ | Số thấp có thể do thiếu giám sát |
| Số tranh chấp dữ liệu lặp lại | Chất lượng nguồn/tính điểm | Phân biệt khiếu nại có cơ sở và đã giải quyết |
| Tỷ lệ yêu cầu không thể sửa có giải thích | Minh bạch kết quả | Không dùng nhãn ngoại lệ để đóng nhanh |
| Lỗi dữ liệu trở lại sau restore | Chất lượng khôi phục | Cần diễn tập có kiểm chứng |
| Số trường dữ liệu không có owner | Rủi ro governance | Chỉ số độ bao phủ, không phải số vi phạm |

Đặt ngưỡng cảnh báo và SLA nội bộ theo rủi ro và quy định, không tự coi một tỷ lệ “99% đã đóng” là bằng chứng đáp ứng mọi quyền nếu 1% còn lại là dữ liệu gây quyết định sai nghiêm trọng.

## 26. Checklist triển khai quyền chỉnh sửa

- [ ] Chủ thể có kênh xem và gửi yêu cầu chỉnh sửa dễ tiếp cận.
- [ ] Có phương án cho người không còn đăng nhập và người đại diện hợp lệ.
- [ ] Quy trình xác minh phù hợp với loại dữ liệu, không thu quá nhiều giấy tờ.
- [ ] Mỗi trường có owner và nguồn có thẩm quyền theo mục đích.
- [ ] Hệ thống phân biệt giá trị hiện hành, lịch sử đúng thời điểm và dữ liệu bị tranh chấp.
- [ ] Có quy trình kiểm tra điểm/chứng chỉ/tài liệu đã ký, không sửa vô kiểm soát.
- [ ] Có cơ chế khiếu nại hoặc xem xét bằng chứng nếu chưa thể kết luận giá trị đúng.
- [ ] Có đánh giá khả năng hạn chế sử dụng khi dữ liệu bị tranh chấp theo luật áp dụng.
- [ ] API không cho sửa dữ liệu của người hoặc tenant khác.
- [ ] Database dùng giao dịch và version để tránh ghi đè thay đổi mới.
- [ ] Có outbox/sự kiện idempotent, retry và reconciliation các hệ thống phụ thuộc.
- [ ] Có data map cho cache, search, warehouse, object, CRM, nhà cung cấp và bản xuất.
- [ ] Hợp đồng hoặc workflow bên xử lý có thể nhận, thực hiện và xác nhận yêu cầu.
- [ ] Backup/restore không đưa dữ liệu sai quay lại thành giá trị hiện hành.
- [ ] Có trạng thái phân biệt giao việc, thực hiện và xác minh hoàn tất.
- [ ] Có phản hồi rõ ràng khi không thể sửa vì lý do chính đáng.
- [ ] Deadline được cấu hình theo loại quyền, luật và điều kiện thủ tục đã xác minh.
- [ ] Bằng chứng sửa đổi không lưu thừa giá trị cũ/mới hoặc giấy tờ nhạy cảm.
- [ ] Có test cross-tenant, stale event, offline job, processor không phản hồi và restore.
- [ ] Privacy notice mô tả đúng quyền, kênh liên hệ, điều kiện và quy trình thực tế.

## 27. Câu hỏi tự kiểm tra và bài tập

### Câu hỏi

1. Vì sao dữ liệu “đã cũ” khác với dữ liệu “sai ngay từ đầu”? Cho ví dụ về email liên hệ và hóa đơn lịch sử.
2. Điều 13 Luật 91/2025/QH15 cho phép chủ thể thực hiện những hình thức chỉnh sửa nào?
3. Tại sao việc người dùng tự nhập giá trị mới không luôn đủ để đổi kết quả bài thi?
4. Một trường dữ liệu ở năm database, bạn xác định **source of truth** như thế nào?
5. Nếu CRM vẫn có email cũ, vì sao không thể tuyên bố yêu cầu sửa đã hoàn tất toàn hệ thống?
6. Version tăng đơn điệu giúp tránh lỗi nào khi event gửi sai thứ tự?
7. Khi cấp lại chứng chỉ có chữ ký số, vì sao không nên sửa trực tiếp file cũ?
8. Khi điểm bị tranh chấp, trường hợp nào cần xem xét việc hạn chế xử lý trong thời gian xác minh?
9. Vì sao không nên dùng ảnh căn cước làm yêu cầu mặc định cho mọi lỗi nhập liệu?
10. Nghị định 356/2025/NĐ-CP quy định các mốc xử lý gì tại khoản 3 Điều 5 và cần chú ý điều kiện nào?
11. Một email sai từng được gửi nhầm cho người khác có thể tạo ra loại rủi ro nào ngoài độ chính xác?
12. Sự khác nhau giữa `acknowledged`, `applied` và `verified` tại bên xử lý là gì?
13. Nếu bản sao lưu khôi phục dữ liệu đã sửa trở lại giá trị cũ, cần cải thiện bước nào?
14. Khi yêu cầu sửa một kết quả liên quan người khác, kiểm soát quyền nào là bắt buộc?
15. Vì sao một test HTTP 200 không chứng minh mọi bản sao của dữ liệu đã được chỉnh sửa?

### Bài tập thực hành

Nền tảng học trực tuyến có:

- `identity_db`: tên, email, số điện thoại, khóa định danh học viên.
- `learning_db`: bài nộp, điểm và tiến độ.
- `certificate_service`: chứng chỉ PDF có chữ ký và trang kiểm chứng.
- `analytics_warehouse`: tổng hợp theo khóa và báo cáo học viên.
- `notification_provider`: tên và email dùng để gửi tin.
- `partner_school`: đối tác nhận báo cáo điểm.
- `backup_archive`: snapshot theo lịch.

Học viên A yêu cầu: **“Tên trên chứng chỉ sai một ký tự, điểm bài cuối kỳ thấp hơn điểm đã được thông báo, và email hiện tại của tôi đã đổi.”**

Hãy:

1. Phân loại thành **ba yêu cầu chỉnh sửa** riêng, nêu chứng cứ và người có thẩm quyền xác nhận mỗi loại.
2. Lập bảng **trường → SoR → nơi có bản sao → phạm vi sửa → owner → bằng chứng**.
3. Đề xuất quy trình bảo toàn tính toàn vẹn của chứng chỉ đã ký và phát hành bản đính chính.
4. Xây chính sách đối với điểm đang tranh chấp, giải thích điều kiện tiếp tục/hạn chế sử dụng trong lúc xác minh.
5. Viết ít nhất **tám ca kiểm thử**, gồm cross-tenant, email mới chưa xác minh, event cũ ghi đè, báo cáo đối tác, cache, certificate verification, restore và vendor không phản hồi.
6. Thiết kế trạng thái từng yêu cầu và deadline theo luật áp dụng; xác định khi nào được trả lời “đã hoàn thành”.
7. Mô tả cách giữ bằng chứng cần thiết mà không lưu thừa giấy tờ tùy thân hoặc thông tin người khác.
8. Nếu phát hiện điểm sai đã được dùng để từ chối chứng nhận, đề xuất các bước đánh giá tác động và khắc phục quyết định dẫn xuất.

**Tiêu chí đánh giá:** Lời giải phải thể hiện được **dữ liệu nào sai, sự thật được xác minh bởi ai, sửa tại đâu, bản nào cần đính chính, bên nhận nào cần phối hợp, khi nào được coi là đã đối soát xong và người học được thông báo thế nào**.

## 28. Ghi nhớ và nguồn tham khảo

- **Quyền chỉnh sửa không phải quyền ghi đè tùy ý.** Mục đích, thời điểm, nguồn và bằng chứng quyết định giá trị cần sửa.
- **Tính chính xác là nguyên tắc xuyên vòng đời.** Dữ liệu sai có thể tạo ra quyết định sai hoặc rủi ro tiết lộ.
- **Việt Nam có quy định tại Điều 3, 4 và 13 Luật 91/2025/QH15**, cùng thủ tục tại Điều 5 Nghị định 356/2025/NĐ-CP.
- **GDPR có Điều 16 về rectification**, cùng các quy định liên quan đến tính chính xác, hạn chế xử lý và thông báo bên nhận.
- **Sửa nguồn chưa đủ:** phải đối soát cache, search, warehouse, chứng chỉ, vendor và cơ chế khôi phục.
- **Khi sự thật đang bị tranh chấp**, cần cơ chế đánh giá và hạn chế sử dụng nếu điều kiện áp dụng yêu cầu, không tùy tiện đổi hay bỏ qua.
- **Đã gửi lệnh khác đã thực hiện và xác minh.** Bằng chứng phải phản ánh kết quả thật.
- **Privacy by Design giảm sai từ gốc** bằng validation, nguồn thẩm quyền, dữ liệu tối thiểu, version và luồng quyền rõ ràng.

**Nguồn chính thức để kiểm chứng khi áp dụng:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://congbao.cdnchinhphu.vn/CongBaoCP/VanBan/2025/6/45578/57730-1-2025971-97291-2025-qh15.pdf), đặc biệt Điều 3, Điều 4 và Điều 13 (Công báo Chính phủ).
2. [Nghị định 356/2025/NĐ-CP](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/01/356-nd.signed.pdf), đặc biệt khoản 3 Điều 5 về thủ tục yêu cầu xem/chỉnh sửa/cung cấp dữ liệu cá nhân (Cổng thông tin văn bản Chính phủ).
3. [GDPR — Quy định (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), đặc biệt Điều 5(1)(d), 12, 16, 18 và 19 (EUR-Lex).
4. [European Data Protection Board](https://www.edpb.europa.eu/) — nguồn hướng dẫn áp dụng GDPR và quyền của chủ thể dữ liệu.

Nội dung bài là hướng dẫn học tập và thiết kế hệ thống. Khi triển khai thật, cần đối chiếu đầy đủ luật áp dụng, thủ tục, nghĩa vụ ngành và quy trình được tổ chức phê duyệt.

Hãy tự hỏi sau mỗi yêu cầu: **“Chúng ta đã xác minh cái gì sai, sửa đúng nguồn nào, đồng bộ tới đâu, bảo toàn lịch sử nào và có bằng chứng cho người học biết kết quả thật hay chưa?”**
