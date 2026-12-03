# Tư duy giảm rủi ro từ trước khi viết code

## 1. Một quyết định thiết kế có thể tạo ra hàng trăm lỗ hổng

Giả sử nhóm phát triển được giao thêm tính năng **xuất bảng điểm** cho một nền tảng học tập. Cách tiếp cận quen thuộc là bắt đầu viết API, truy vấn điểm của lớp, tạo tệp CSV rồi trả đường dẫn tải xuống. Khi thử bằng tài khoản giảng viên, chức năng chạy đúng.

Nhưng hãy đặt các câu hỏi trước khi viết dòng code đầu tiên:

- Nếu học viên thay mã lớp trong yêu cầu, API có trả bảng điểm của lớp khác không?
- Nếu hai trường học cùng dùng nền tảng, tài khoản của trường A có thể yêu cầu báo cáo của trường B không?
- Nếu tệp CSV nằm trên kho lưu trữ có URL công khai, ai có thể đọc dữ liệu sau khi URL được chia sẻ?
- Nếu quyền của giảng viên bị thu hồi ngay sau khi báo cáo được tạo, họ còn tải được tệp không?
- Nếu dịch vụ kiểm tra quyền gặp sự cố, hệ thống sẽ từ chối hay bỏ qua bước kiểm tra?
- Nếu dịch vụ tạo báo cáo bị chiếm quyền, nó có thể đọc toàn bộ dữ liệu người dùng không?

Các câu hỏi này không chủ yếu hỏi **viết hàm như thế nào**, mà hỏi **hệ thống cho phép điều gì, tin tưởng ai và phản ứng ra sao khi giả định bị phá vỡ**. Chúng ảnh hưởng đến kiến trúc API, quyền dịch vụ, mô hình dữ liệu, cách lưu tệp và luồng xử lý lỗi. Viết code rất cẩn thận trên một kiến trúc cấp quyền quá rộng vẫn có thể tạo ra một hệ thống không an toàn.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, tư duy cốt lõi là nhận diện rủi ro trước khi triển khai rồi dùng các nguyên tắc thiết kế an toàn như **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy** và **giảm bề mặt tấn công** để đưa ra quyết định kiến trúc có thể kiểm chứng.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt rủi ro bảo mật, mối đe dọa, điểm yếu và biện pháp kiểm soát trong một quyết định thiết kế.
2. Biến yêu cầu nghiệp vụ thành các câu hỏi về tài sản, tác nhân, ranh giới tin cậy và tình huống lạm dụng.
3. Xếp ưu tiên rủi ro theo **khả năng xảy ra, tác động và bối cảnh** thay vì liệt kê biện pháp bảo mật tùy ý.
4. Chọn biện pháp ở mức kiến trúc, nêu rõ đánh đổi và tiêu chí kiểm chứng trước khi code.
5. Thực hành quy trình này với một tính năng xuất bảng điểm có xử lý nền và kho tệp riêng tư.

## 2. Từ tư duy “tính năng hoạt động” sang “tính năng hoạt động an toàn”

Yêu cầu chức năng thông thường:

> Giảng viên có thể xuất bảng điểm của lớp mình thành CSV.

Yêu cầu này **chưa nói đủ** về người không được xuất, phạm vi dữ liệu, cách thu hồi quyền hay cách xử lý sự cố. Một thiết kế an toàn phải bổ sung các thuộc tính có thể kiểm chứng, chẳng hạn:

> Chỉ giảng viên còn được phân công hoặc vai trò được ủy quyền mới có thể xuất điểm của lớp trong đúng tổ chức; báo cáo được lưu riêng tư; mọi lần tải đều được kiểm tra quyền hiện hành; khi không xác định được quyền thì không cấp quyền truy cập.

Sự khác biệt thể hiện qua các câu hỏi:

| Chỉ nhìn chức năng | Nhìn theo rủi ro thiết kế |
| --- | --- |
| API lấy dữ liệu bằng `courseId` có chạy không? | `courseId` do ai kiểm soát và có thể trỏ sang dữ liệu của người khác không? |
| Tệp có tải được không? | Ai có thể lấy tệp, trong bao lâu và sau khi quyền bị thu hồi thì sao? |
| Worker có tạo được báo cáo không? | Worker cần quyền dữ liệu đến đâu, có thể bị lạm dụng để đọc vượt phạm vi không? |
| Yêu cầu hợp lệ trả về HTTP 200 không? | Yêu cầu không được phép có bị từ chối ở mọi đường đi tương đương không? |
| Hệ thống chạy khi các dịch vụ khỏe mạnh không? | Khi kiểm tra quyền, hàng đợi hoặc kho tệp lỗi, trạng thái nào vẫn an toàn? |

Tư duy giảm rủi ro từ sớm không đòi hỏi thiết kế hoàn hảo ngay lập tức. Nó đòi hỏi những **giả định nguy hiểm được nói rõ**, những rủi ro lớn được giải quyết bằng cấu trúc phù hợp và phần rủi ro còn lại được nhận biết trước khi phát hành.

### Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Tài sản (asset)** | Thứ có giá trị cần bảo vệ | Điểm số, dữ liệu cá nhân, quyền sửa điểm, khóa truy cập |
| **Mối đe dọa (threat)** | Cách một tác nhân hoặc sự kiện có thể gây hại | Người dùng cố đọc điểm của lớp khác |
| **Điểm yếu (vulnerability/weakness)** | Điều kiện khiến đe dọa có thể trở thành sự cố | API chỉ kiểm tra đăng nhập, không kiểm tra quyền đối với lớp |
| **Rủi ro (risk)** | Khả năng xảy ra kết hợp với hậu quả của tình huống bất lợi | Lộ điểm số hàng loạt nếu ai cũng có thể sửa `courseId` |
| **Kiểm soát (control)** | Biện pháp giảm khả năng xảy ra hoặc tác động | Kiểm tra quyền trên tài nguyên, cách ly tenant, ghi nhận truy cập |
| **Rủi ro còn lại (residual risk)** | Rủi ro vẫn tồn tại sau kiểm soát | URL tải tệp có thời hạn vẫn có thể bị chia sẻ khi còn hiệu lực |

Một lỗ hổng cụ thể là một cách rủi ro biểu hiện; không phải mọi rủi ro đều bắt nguồn từ lỗi cú pháp hoặc thư viện. Chẳng hạn, đặt toàn bộ báo cáo riêng tư trong bucket công khai là một **quyết định cấu hình và kiến trúc** sai, dù code tạo CSV không có lỗi.

## 3. Bắt đầu từ tài sản, hậu quả và mục tiêu bảo vệ

Trước khi chọn framework, endpoint hay công nghệ mã hóa, hãy trả lời: **nếu hệ thống bị lạm dụng hoặc gặp lỗi thì điều gì thực sự gây thiệt hại?**

Với tính năng xuất bảng điểm, các tài sản chính bao gồm:

- **Dữ liệu:** điểm số, thông tin định danh học viên, nhận xét của giảng viên và báo cáo đã tạo.
- **Năng lực nghiệp vụ:** xuất báo cáo, sửa điểm, phân quyền giảng viên, truy cập nhiều lớp hoặc tổ chức.
- **Thông tin truy cập:** phiên đăng nhập, token, danh tính dịch vụ, khóa dùng để truy cập kho lưu trữ.
- **Tài nguyên hệ thống:** CPU tạo báo cáo, dung lượng tệp, truy vấn cơ sở dữ liệu, tài nguyên hàng đợi.

Với mỗi tài sản, đặt ba nhóm câu hỏi:

1. **Bí mật:** Ai được đọc? Lộ dữ liệu cho người khác, tổ chức khác hoặc công chúng sẽ gây hậu quả gì?
2. **Toàn vẹn:** Ai được sửa? Thay đổi trái phép có thể làm sai kết quả học tập hoặc quyết định nghiệp vụ không?
3. **Sẵn sàng:** Nếu tính năng bị quá tải hay phụ thuộc bị lỗi, ai bị ảnh hưởng, trong bao lâu và có cách phục hồi nào?

Ví dụ, bảng điểm là dữ liệu có tính riêng tư: lộ bảng điểm của một lớp đã là sự cố; lộ báo cáo của tất cả trường học có mức tác động lớn hơn đáng kể. Ngược lại, hệ thống xuất tệp chậm vài phút có thể chấp nhận được nếu nghiệp vụ không yêu cầu thời gian thực. Nhận biết những khác biệt này giúp lựa chọn **đầu tư kiểm soát phù hợp với hậu quả**, thay vì áp cùng một giải pháp cho mọi điểm.

**Kết quả cần có trước khi code:** danh sách tài sản, người có quyền hợp lệ, thao tác nhạy cảm và hậu quả của ít nhất một tình huống lộ, sửa hoặc gián đoạn.

## 4. Xác định ai tham gia và nơi niềm tin thay đổi

### 4.1. Liệt kê tác nhân và quyền thực sự cần

Không chỉ có “user” và “admin”. Với một nền tảng có nhiều trường, có thể có học viên, giảng viên, người quản lý đào tạo, dịch vụ xuất báo cáo, tài khoản vận hành và hệ thống tích hợp ngoài.

Quyền phải gắn với **danh tính + hành động + tài nguyên + phạm vi**, thay vì chỉ kiểm tra tên vai trò:

| Tác nhân | Nhu cầu chính đáng | Quyền không nên mặc định có |
| --- | --- | --- |
| Học viên | Xem điểm được công bố của chính mình | Xuất điểm cả lớp hoặc lớp khác |
| Giảng viên | Xuất điểm lớp đang phụ trách theo quy định | Đọc mọi lớp thuộc mọi trường |
| Quản lý đào tạo | Xem báo cáo trong đơn vị được phân công | Mặc định truy cập dữ liệu toàn nền tảng |
| Worker xuất báo cáo | Đọc dữ liệu cần thiết và ghi tệp kết quả | Tự sửa điểm, quản lý tài khoản, đọc mọi tenant không giới hạn |
| Công cụ vận hành | Xem trạng thái xử lý, số liệu sức khỏe | Tự động đọc nội dung bảng điểm hay lấy khóa tải tệp |

Một hệ thống có thể xác thực đúng giảng viên nhưng vẫn cấp quyền sai nếu không kiểm tra **lớp đó có còn thuộc phân công của giảng viên**.

### 4.2. Vẽ ranh giới tin cậy, đừng giả định mọi thứ “ở phía server” là đáng tin

Ranh giới tin cậy xuất hiện khi dữ liệu hoặc thao tác đi giữa các vùng có quyền quản lý khác nhau. Ví dụ:

```mermaid
flowchart LR
    B["Trình duyệt giảng viên"] -->|"Yêu cầu, mã lớp không đáng tin mặc định"| A["API"]
    A -->|"Kiểm tra danh tính, tenant, lớp và hành động"| P["Chính sách quyền"]
    A -->|"Tác vụ đã được ràng buộc phạm vi"| Q[("Hàng đợi")]
    Q -->|"Payload cần xác minh lại"| W["Worker tạo báo cáo"]
    W -->|"Chỉ đọc trong phạm vi được cấp"| D[("Cơ sở dữ liệu")]
    W -->|"Ghi tệp riêng tư"| S[("Kho tệp")]
    B -->|"Yêu cầu tải báo cáo"| A
    A -->|"Chỉ đọc sau khi kiểm tra quyền hiện hành"| S
```

Trên sơ đồ cần chú ý:

- **Client → API:** tham số, danh tính tự khai và tên tệp đến từ môi trường do người dùng kiểm soát; phải xác thực, xác minh và giới hạn.
- **API → hàng đợi → worker:** thông điệp có thể cũ, trùng lặp, bị sửa do cấu hình sai hoặc chứa phạm vi đã hết hiệu lực. Worker không nên coi mọi trường trong payload đều là bằng chứng về quyền.
- **Worker → cơ sở dữ liệu:** một worker có tài khoản CSDL quá rộng có thể biến lỗi hoặc xâm nhập ở worker thành sự cố trên toàn nền tảng.
- **Ứng dụng → kho tệp:** việc một API từng cho phép tạo báo cáo không tự làm cho mọi URL dẫn đến báo cáo an toàn.
- **Tenant A ↔ tenant B:** dù cùng dùng dịch vụ và bảng dữ liệu, quyền của hai tổ chức vẫn phải được cô lập.

**Câu hỏi thường hữu ích:** Nếu một thành phần bị kiểm soát bởi kẻ tấn công, thành phần tiếp theo còn cơ chế nào để từ chối hành động ngoài quyền?

## 5. Nghĩ trước về cách tính năng bị lạm dụng hoặc hỏng

Thay vì chỉ mô tả “đường đi thành công”, hãy phác thảo **abuse case** (tình huống lạm dụng): một tác nhân cố dùng tính năng đúng giao diện hoặc gọi trực tiếp dịch vụ để đạt kết quả không được phép.

Ví dụ:

1. Học viên đoán mã lớp rồi gọi API xuất báo cáo thay cho giảng viên.
2. Giảng viên trường A sửa `tenantId` hoặc `courseId` để xuất dữ liệu trường B.
3. Người có đường dẫn tải báo cáo chia sẻ URL sang một nhóm chat.
4. Tài khoản giảng viên bị thu hồi quyền nhưng báo cáo cũ vẫn còn trong kho tệp.
5. Một yêu cầu bị gửi lại nhiều lần tạo hàng nghìn job, chiếm CPU và lưu trữ.
6. Worker nhận job trong lúc dịch vụ quyền không phản hồi, sau đó tiếp tục bằng quyền mặc định rộng.

Những tình huống này cần bao gồm cả **hành vi cố ý** và **sự cố ngoài ý muốn**. Người phát triển có thể không kiểm soát được sự cố mạng hoặc lỗi phụ thuộc, nhưng có thể thiết kế phản ứng an toàn.

### Dùng STRIDE để tránh bỏ sót góc nhìn

STRIDE là một cách đặt câu hỏi khi mô hình hóa đe dọa; không bắt buộc dùng mọi nhóm cho mọi tính năng:

| Nhóm | Câu hỏi với tính năng xuất báo cáo |
| --- | --- |
| **S – Spoofing (giả mạo)** | Có thể dùng token bị lộ hoặc giả mạo danh tính worker không? |
| **T – Tampering (thay đổi trái phép)** | Có thể sửa `courseId` trong job hoặc thay nội dung tệp sau khi xuất không? |
| **R – Repudiation (chối bỏ)** | Có biết ai tạo, tải và chia sẻ quyền xuất báo cáo khi cần điều tra không? |
| **I – Information Disclosure (lộ thông tin)** | URL, phản hồi lỗi, log hay báo cáo có làm lộ điểm người khác không? |
| **D – Denial of Service (từ chối dịch vụ)** | Người dùng có thể gửi nhiều job nặng để làm nghẽn hệ thống không? |
| **E – Elevation of Privilege (leo thang đặc quyền)** | Học viên, giảng viên hoặc worker có thể thực hiện thao tác vượt phạm vi không? |

Đừng cố tạo một danh sách đe dọa dài chỉ để đủ biểu mẫu. Mỗi tình huống có ý nghĩa nên nối được với một **tài sản**, **đường đi**, **hậu quả** và **quyết định có thể thay đổi thiết kế**.

## 6. Ưu tiên rủi ro trước khi lựa chọn biện pháp

Không phải mọi tình huống đều cần cùng mức đầu tư. Có thể dùng thang **khả năng xảy ra** và **tác động** theo mức thấp / trung bình / cao, có lý do giải thích:

- Khả năng xảy ra chịu ảnh hưởng bởi mức phơi bày, độ dễ khai thác, đối tượng có thể tiếp cận và kiểm soát hiện có.
- Tác động phản ánh số người hoặc tổ chức bị ảnh hưởng, độ nhạy dữ liệu, khả năng gián đoạn và mức khó phục hồi.
- Mức ưu tiên là một **quyết định theo bối cảnh**, không phải kết quả chính xác tuyệt đối từ một công thức nhân số.

Một bảng đánh giá ban đầu cho tính năng xuất báo cáo:

| Rủi ro | Khả năng giả định | Tác động | Ưu tiên | Cơ sở nhận định |
| --- | --- | --- | --- | --- |
| API xuất bảng điểm không kiểm tra quyền trên lớp | Cao | Cao | Rất cao | Người dùng đã đăng nhập có thể thay ID và thử trực tiếp |
| Kho tệp báo cáo đặt ở chế độ công khai | Trung bình | Cao | Cao | Một URL lộ có thể tiết lộ dữ liệu cá nhân |
| Worker có quyền đọc toàn bộ tenant | Trung bình | Cao | Cao | Khi worker lỗi hoặc bị chiếm quyền, phạm vi ảnh hưởng rộng |
| Job xuất báo cáo bị gửi lặp gây quá tải | Trung bình | Trung bình | Trung bình | Tác động đến độ sẵn sàng; có thể giảm bằng giới hạn tài nguyên |
| Báo cáo xuất chậm khi tải cao | Cao | Thấp đến trung bình | Theo SLA | Nghiệp vụ có thể chấp nhận xử lý bất đồng bộ |

Các mức trên **chỉ là giả định minh họa**. Khi có dữ liệu thực về số người dùng, hệ thống quyền, cách triển khai, mức phơi bày và yêu cầu pháp lý, nhóm cần đánh giá lại. Không thể kết luận mọi hệ thống có cùng mức rủi ro.

Một kiểm soát ưu tiên tốt thường xử lý **nguyên nhân gốc**. Nếu truy vấn không giới hạn theo tenant, tăng thời lượng log hoặc thêm cảnh báo không thể thay thế việc sửa quy tắc truy cập dữ liệu.

## 7. Biến rủi ro thành quyết định kiến trúc

Sau khi nhận diện rủi ro, nhóm phải chọn **điểm kiểm soát nằm ở đâu, ai chịu trách nhiệm và trạng thái lỗi sẽ ra sao**.

### 7.1. Chọn bất biến bảo mật

**Bất biến bảo mật (security invariant)** là điều hệ thống phải giữ đúng ở mọi đường đi hợp lệ, kể cả khi người dùng sửa tham số hoặc một thành phần gặp lỗi.

Với chức năng xuất bảng điểm:

1. Không ai được tạo hoặc tải báo cáo của lớp ngoài phạm vi quyền hiện hành.
2. Mỗi tác vụ và mỗi báo cáo thuộc một tenant và một phạm vi dữ liệu được máy chủ xác định.
3. Không có báo cáo nào công khai theo mặc định.
4. Lỗi tra cứu quyền không biến thành quyền truy cập.
5. Worker tạo báo cáo không có quyền thay đổi điểm hay quản trị người dùng.
6. Báo cáo không tồn tại vô hạn; chính sách lưu giữ và xóa phải rõ ràng.

Những bất biến này giúp nhóm đánh giá các giải pháp khác nhau mà không phụ thuộc ngay vào framework cụ thể.

### 7.2. Áp dụng các nguyên tắc thiết kế an toàn tại đúng chỗ

| Nguyên tắc | Quyết định kiến trúc cụ thể | Rủi ro được giảm |
| --- | --- | --- |
| **Đặc quyền tối thiểu** | Worker chỉ có quyền cần để đọc điểm đúng phạm vi, tạo tệp và cập nhật trạng thái job | Giảm tác động khi worker hoặc khóa dịch vụ bị lộ |
| **Mặc định an toàn** | Tệp mới tạo được lưu riêng tư; không có quy tắc quyền thì từ chối | Tránh tài nguyên mới tự động công khai |
| **Phòng vệ chiều sâu** | Kiểm tra quyền tại API; ràng buộc tenant trong truy vấn; phân quyền kho tệp; kiểm soát đường tải | Một sai sót đơn lẻ khó trở thành lộ dữ liệu diện rộng |
| **Xử lý lỗi an toàn** | Khi không kiểm tra được quyền, không trả báo cáo; trả lỗi phù hợp và ghi sự cố có kiểm soát | Ngăn việc “bỏ qua để tiếp tục” khi phụ thuộc lỗi |
| **Giảm bề mặt tấn công** | Không mở đường đọc kho tệp công khai; tắt endpoint debug; giới hạn API và khả năng tạo job | Ít đường để truy cập hoặc lạm dụng |
| **Kiểm tra quyền nhất quán** | Kiểm tra cả tạo job, xem trạng thái job và tải tệp | Tránh bỏ sót một đường đi tới cùng dữ liệu |

Lưu ý: bảo mật ở giao diện giúp trải nghiệm rõ ràng, nhưng quyền trên tài nguyên cần được thực thi ở thành phần máy chủ có thẩm quyền. Một ID hợp lệ, token còn hạn hoặc job tồn tại **không tự chứng minh** người gọi có quyền đọc dữ liệu tương ứng.

### 7.3. So sánh phương án trước khi viết code

Giả sử báo cáo lớn nên phải tạo bất đồng bộ. Nhóm cân nhắc cách cho phép tải:

| Phương án | Lợi ích | Rủi ro / đánh đổi |
| --- | --- | --- |
| URL kho tệp công khai | Đơn giản, tải nhanh | Ai có URL cũng đọc được; khó thu hồi; không phù hợp với dữ liệu nhạy cảm |
| URL ký tạm thời sau khi kiểm tra quyền | Kho tệp phục vụ tải trực tiếp; giảm tải API | URL có thể được dùng bởi người nhận khác trong thời hạn hiệu lực; thu hồi quyền tức thời có thể không chặn URL đã cấp |
| Tải qua API có xác thực và kiểm tra quyền hiện hành | Mỗi lượt tải có thể áp dụng chính sách mới nhất; kiểm soát truy cập tập trung | Tăng tải ứng dụng và chi phí truyền; cần thiết kế hiệu năng, timeout và truyền dữ liệu an toàn |

Nếu nghiệp vụ yêu cầu quyền bị thu hồi có hiệu lực **ngay khi tải**, phương án tải qua API kiểm tra quyền từng lần phù hợp hơn. Nếu chấp nhận cửa sổ thời gian ngắn cho URL ký, phải ghi rõ độ dài cửa sổ, cách bảo vệ URL, khả năng chia sẻ và rủi ro còn lại. Không có một lựa chọn tối ưu cho mọi hệ thống; điều quan trọng là **tiêu chí lựa chọn được ghi trước**.

## 8. Thực hành thiết kế tính năng xuất báo cáo

### 8.1. Chốt hợp đồng bảo mật trước khi triển khai

API có thể được mô tả ở mức thiết kế:

```text
POST /courses/{courseId}/grade-exports
  - Yêu cầu danh tính hợp lệ
  - Xác định tenant từ ngữ cảnh đã xác thực
  - Kiểm tra quyền export trên courseId trong tenant đó
  - Tạo job gắn tenant, course, requester và phạm vi được phép
  - Trả jobId, không trả ngay URL công khai

GET /grade-exports/{jobId}
  - Kiểm tra người gọi có quyền xem trạng thái job
  - Không tiết lộ job thuộc tenant khác

GET /grade-exports/{jobId}/download
  - Kiểm tra quyền hiện hành với dữ liệu được xuất
  - Chỉ đọc đối tượng trong kho lưu trữ riêng tư
  - Từ chối khi quyền không xác minh được
```

Đặc biệt, `jobId` là **mã định danh**, không phải mật khẩu hay giấy phép truy cập. Có biết `jobId` cũng không được vượt qua kiểm tra quyền.

### 8.2. Làm rõ luồng xử lý và trách nhiệm từng thành phần

1. Người dùng yêu cầu xuất báo cáo, gửi `courseId`.
2. API xác thực, xác định tenant từ danh tính đã được xác minh, tra cứu lớp và đánh giá quyền theo hành động `exportGrades`.
3. Khi được phép, API tạo job gồm các trường cần thiết. Không tin `tenantId`, vai trò hay danh sách học viên do client tự gửi.
4. Worker nhận job, kiểm tra tính hợp lệ và ràng buộc phạm vi xử lý; sử dụng danh tính dịch vụ với quyền tối thiểu. Nếu chính sách quyền có thể thay đổi trong thời gian chờ, thiết kế phải quy định cách tái xác minh trước khi tạo báo cáo.
5. Worker tạo tệp trong kho riêng tư, gắn với job và chính sách lưu giữ; API chỉ cho tải sau khi kiểm tra quyền thích hợp.
6. Khi job hết hạn hoặc không cần nữa, hệ thống xóa tệp theo chính sách; các lỗi và lần truy cập quan trọng có dấu vết đủ để điều tra mà không ghi lộ dữ liệu.

Một đoạn **pseudocode** giúp chỉ ra vị trí kiểm soát:

```ts
async function requestGradeExport(request) {
  const principal = requireAuthenticatedPrincipal(request);
  const course = await courses.findWithinTenant(
    request.params.courseId,
    principal.tenantId
  );
  if (!course) return notFound();

  const allowed = await policy.can(
    principal,
    "exportGrades",
    course
  );
  if (!allowed) return forbidden();

  // tenantId và requesterId lấy từ ngữ cảnh tin cậy phía server.
  const job = await exports.create({
    tenantId: principal.tenantId,
    courseId: course.id,
    requesterId: principal.id,
    state: "PENDING"
  });
  await queue.enqueue({ jobId: job.id });
  return accepted({ jobId: job.id });
}
```

Đây là mã minh họa vị trí quyết định, chưa phải triển khai hoàn chỉnh. Hệ thống thực cần xử lý việc ghi job và gửi thông điệp sao cho nhất quán khi một bước thất bại (chẳng hạn qua outbox), chống gửi job trùng và kiểm soát tính hợp lệ của worker. API tải và worker vẫn phải có các kiểm tra tương ứng; kiểm tra ở API tạo job **không phải quyền vĩnh viễn**.

### 8.3. Thiết kế cả đường lỗi

| Sự cố | Hành vi mong đợi | Lý do |
| --- | --- | --- |
| Không xác thực được người gọi | Từ chối yêu cầu nhạy cảm | Không có danh tính để quyết định quyền |
| Dịch vụ quyền không phản hồi | Không cấp thêm quyền hoặc trả dữ liệu; báo lỗi có kiểm soát | Tránh biến lỗi phụ thuộc thành bỏ qua xác minh |
| Job được gửi lại | Xử lý idempotent hoặc phát hiện trùng theo chính sách | Tránh tệp trùng và tăng tải ngoài dự kiến |
| Worker hết quyền truy cập dữ liệu | Job thất bại có kiểm soát; không tự tăng quyền | Bảo vệ ranh giới quyền dịch vụ |
| Kho tệp không truy cập được | Không trả tệp khác hoặc đường dẫn công khai thay thế | Giữ bất biến về bí mật dữ liệu |
| Người dùng mất quyền trước khi tải | Từ chối lượt tải mới theo chính sách quyền hiện hành | Đảm bảo thu hồi quyền có hiệu lực ở đường tải |
| Job chạy quá lâu hoặc tệp quá lớn | Giới hạn thời gian, kích thước và tài nguyên | Bảo vệ tính sẵn sàng |

Với mọi lỗi, thông tin trả về phía client phải đủ để người dùng xử lý nhưng không làm lộ cấu trúc kho tệp, dữ liệu của tenant khác hoặc bí mật dịch vụ. Nhật ký phục vụ điều tra nên có mã tương quan, danh tính và kết quả kiểm tra theo phạm vi cho phép; tránh ghi bảng điểm, token hay URL tải nhạy cảm vào log.

### 8.4. Chuyển bất biến thành tiêu chí kiểm thử

Không cần chờ có code mới nghĩ đến kiểm thử. Viết điều kiện **được phép** và **bị từ chối** ngay trong tài liệu thiết kế:

| Tình huống kiểm thử | Kết quả cần đạt |
| --- | --- |
| Giảng viên đang phụ trách lớp tạo và tải báo cáo | Được phép trong đúng phạm vi |
| Học viên gọi trực tiếp API tạo job | Bị từ chối |
| Giảng viên thay `courseId` sang lớp không phụ trách | Bị từ chối |
| Giảng viên tenant A gửi ID lớp thuộc tenant B | Không đọc được dữ liệu tenant B |
| Người dùng đoán `jobId` của người khác | Không xem trạng thái hoặc tải tệp |
| Quyền giảng viên bị thu hồi sau khi job hoàn thành | Lượt tải sau thu hồi bị từ chối theo chính sách đã chọn |
| Dịch vụ quyền timeout | Không tạo quyền mới hoặc trả báo cáo ngoài quyền |
| Worker dùng danh tính dịch vụ gọi chức năng sửa điểm | Bị từ chối bởi phân quyền thực tế |
| Người dùng tạo nhiều job vượt hạn mức | Bị giới hạn hoặc điều tiết theo chính sách tài nguyên |

Danh sách này là **hợp đồng kiểm chứng thiết kế** để phát triển và kiểm thử sau đó. Nó giúp reviewer phát hiện thiếu kiểm soát từ khi chưa cần chạy chương trình.

## 9. Một quy trình ngắn dùng trong buổi review kiến trúc

Có thể thực hiện buổi rà soát trong giai đoạn thiết kế tính năng bằng bảy bước:

1. **Viết mục tiêu nghiệp vụ trong một câu.** Nêu rõ ai cần làm gì và trên tài nguyên nào.
2. **Chọn tài sản quan trọng.** Hỏi thiệt hại cụ thể nếu bị đọc sai, sửa sai hoặc không thể sử dụng.
3. **Vẽ luồng dữ liệu cùng ranh giới tin cậy.** Bao gồm người dùng, dịch vụ nền, dữ liệu, nhà cung cấp ngoài và đường quản trị.
4. **Tìm tình huống lạm dụng và lỗi phụ thuộc.** Xét thay ID, dùng quyền cũ, giả mạo nguồn, gửi lại thông điệp, tràn tài nguyên và lỗi xác thực/ủy quyền.
5. **Xếp ưu tiên dựa trên bằng chứng và giả định.** Ghi rõ điều nào đã biết, điều nào cần thử nghiệm hoặc xác nhận với chủ sở hữu nghiệp vụ.
6. **Chọn kiểm soát ở đúng ranh giới và ghi đánh đổi.** Dùng nguyên tắc đặc quyền tối thiểu, mặc định từ chối, phòng vệ chiều sâu, xử lý lỗi an toàn và thu hẹp các điểm vào.
7. **Định nghĩa bất biến cùng tiêu chí kiểm chứng.** Viết trường hợp thành công, trường hợp bị từ chối và các điều kiện phải giữ khi sự cố xảy ra.

### Mẫu ghi nhận một quyết định thiết kế

Một bản ghi ngắn giúp nhóm không đánh mất lý do đã chọn phương án:

```text
Quyết định: Tải báo cáo điểm qua API có kiểm tra quyền hiện hành.

Bối cảnh:
- Báo cáo chứa thông tin cá nhân của học viên.
- Quyền phụ trách lớp có thể bị thay đổi bất kỳ lúc nào.

Rủi ro chính:
- Người ngoài phạm vi giữ URL cũ và tiếp tục tải được báo cáo.

Các phương án:
- URL công khai: loại vì không kiểm soát được người tải.
- URL ký ngắn hạn: nhanh, nhưng tồn tại cửa sổ chia sẻ URL.
- Tải qua API: kiểm tra lại quyền mỗi lượt, có chi phí truyền tải.

Lựa chọn:
- API xác minh danh tính và quyền trên lớp trước khi đọc tệp riêng tư.

Rủi ro còn lại / đánh đổi:
- API chịu tải truyền tệp; cần giới hạn kích thước và giám sát.

Tiêu chí kiểm chứng:
- Sau khi thu hồi quyền, mọi yêu cầu tải mới đều bị từ chối.
- Người dùng tenant khác không thể lấy báo cáo bằng jobId.

Chủ sở hữu / thời điểm xem lại:
- Nhóm phụ trách tính năng; đánh giá lại khi đổi mô hình quyền
  hoặc chuyển cơ chế phân phối tệp.
```

Mục tiêu của bản ghi không phải tạo thêm thủ tục hành chính, mà là giúp người triển khai và reviewer hiểu **tại sao một kiểm soát tồn tại** và lúc nào cần đánh giá lại nó.

## 10. Những dấu hiệu đang suy nghĩ quá muộn

Trong các buổi review, hãy chú ý những câu sau:

**“Đợi làm xong API rồi thêm quyền.”** Nếu quyền theo tenant hoặc theo tài nguyên chưa có trong mô hình dữ liệu, bổ sung sau có thể yêu cầu sửa tất cả truy vấn và đường xuất dữ liệu. Nên xác định phạm vi quyền trước.

**“Frontend đã ẩn nút rồi.”** Người dùng có thể gọi API trực tiếp hoặc sửa tham số. Giao diện không phải ranh giới thực thi quyền trên dữ liệu.

**“Tất cả service ở mạng nội bộ nên tin nhau.”** Một dịch vụ nội bộ vẫn có thể bị cấu hình sai hoặc bị chiếm quyền. Quyền kết nối và dữ liệu cần theo nhu cầu thực tế.

**“Có log thì nếu lộ dữ liệu sẽ tìm được.”** Log hỗ trợ phát hiện và điều tra; nó không ngăn dữ liệu bị trả sai. Cần chặn ngay tại đường truy cập.

**“Khi auth bị lỗi cứ cho chạy để không gián đoạn.”** Với thao tác nhạy cảm, cấp quyền khi không xác minh được có thể gây hậu quả nghiêm trọng. Thiết kế khả năng sẵn sàng của hệ thống quyền, thay vì tự động mở quyền trong sự cố.

**“Đã dùng HTTPS nên đường tải tệp an toàn.”** HTTPS bảo vệ kênh truyền; nếu một URL vốn cho phép người không có quyền tải tệp thì HTTPS không khắc phục lỗi đó.

**“Phải triển khai mọi biện pháp bảo mật có thể.”** Kiểm soát dư thừa không phù hợp có thể tăng độ phức tạp. Nên chọn kiểm soát dựa trên rủi ro, giá trị tài sản, đường tấn công và khả năng vận hành, rồi đánh giá rủi ro còn lại.

## 11. Bài tập thực hành: quyết định trước khi xây một tính năng mới

**Đề bài:** Nền tảng học tập muốn cho giảng viên gửi bài nộp của học viên đến một dịch vụ chấm bài bên ngoài. Kết quả chấm trả về qua webhook. Nhóm đang cân nhắc gửi toàn bộ tệp cùng thông tin học viên và để webhook cập nhật thẳng điểm số.

Hãy tự trả lời:

1. Tài sản nào cần bảo vệ? Dữ liệu nào thực sự cần gửi ra khỏi hệ thống?
2. Những ranh giới tin cậy nào xuất hiện khi tệp và kết quả chấm đi qua dịch vụ bên ngoài?
3. Nếu có người giả mạo webhook hoặc gửi lại kết quả cũ, điều gì có thể bị sửa sai?
4. Dịch vụ chấm ngoài có cần biết họ tên, email và mã định danh nội bộ của học viên không?
5. Nếu dịch vụ chấm bị gián đoạn hoặc trả dữ liệu không hợp lệ, trạng thái an toàn của bài nộp và điểm là gì?
6. Ba tiêu chí kiểm thử quan trọng cần viết trước khi code là gì?

### Hướng trả lời tham khảo

**Tài sản và tối thiểu hóa dữ liệu:** tệp bài nộp, danh tính học viên, nhận xét và điểm là tài sản. Chỉ gửi những trường cần thiết để chấm; có thể dùng mã yêu cầu ngẫu nhiên thay cho thông tin cá nhân nếu nghiệp vụ cho phép. Việc chuyển dữ liệu ra ngoài cần phù hợp quy định bảo vệ dữ liệu của tổ chức.

**Ranh giới tin cậy:** từ API sang hệ thống bên ngoài, từ hệ thống bên ngoài vào webhook, từ webhook vào dịch vụ ghi điểm và từ dịch vụ đó sang cơ sở dữ liệu. Không tự động coi dữ liệu do đối tác trả về là hợp lệ hay có quyền cập nhật điểm.

**Chống giả mạo và gửi lại:** xác minh danh tính nguồn gửi bằng cơ chế phù hợp (ví dụ chữ ký thông điệp được kiểm tra đúng cách); liên kết kết quả với yêu cầu đã tạo, kiểm soát thời điểm hoặc mã sự kiện và xử lý trùng lặp. Kết quả phải qua kiểm tra định dạng, trạng thái bài nộp và quy tắc nghiệp vụ trước khi được ghi.

**Đặc quyền tối thiểu:** tích hợp chỉ có quyền cần để nhận tệp và trả kết quả. Thành phần nhận webhook không nên sở hữu quyền quản trị toàn bộ điểm số; dịch vụ nghiệp vụ là nơi quyết định có chấp nhận cập nhật hay không.

**Lỗi an toàn:** webhook không hợp lệ bị từ chối; nếu không thể xác minh nguồn hoặc trạng thái bài nộp, giữ nguyên điểm hiện có và ghi nhận để xử lý. Gián đoạn của đối tác không dẫn đến tự chấm đạt hay tự công bố điểm.

**Tiêu chí kiểm thử:** một webhook giả mạo không sửa được điểm; một kết quả bị gửi lại không tạo cập nhật sai hoặc lặp; một kết quả thuộc bài nộp khác hoặc tenant khác bị từ chối. Có thể bổ sung kiểm thử khi đối tác timeout và khi quyền giảng viên bị thu hồi.

## 12. Checklist trước khi bắt đầu code

Đánh dấu từng mục trong review thiết kế:

- [ ] Tôi biết tài sản cần bảo vệ và hậu quả nếu chúng bị lộ, sửa hoặc gián đoạn.
- [ ] Tôi đã chỉ rõ ai có thể thực hiện từng hành động trên tài nguyên nào, trong tenant/phạm vi nào.
- [ ] Luồng dữ liệu và các ranh giới tin cậy đã được vẽ hoặc mô tả.
- [ ] Các giả định như “đã đăng nhập”, “ở mạng nội bộ” hay “URL khó đoán” đã được kiểm tra.
- [ ] Tôi đã mô tả ít nhất một đường lạm dụng, một trường hợp vượt quyền và một tình huống phụ thuộc bị lỗi.
- [ ] Quyền dịch vụ, API, truy cập dữ liệu và cấu hình mặc định được giới hạn ở mức cần thiết.
- [ ] Biện pháp kiểm soát nằm ở nơi có thẩm quyền thực thi, kể cả các đường xử lý nền và tải dữ liệu.
- [ ] Rủi ro ưu tiên cao được giải quyết bằng quyết định cụ thể; rủi ro còn lại được ghi nhận.
- [ ] Có tiêu chí kiểm thử rõ ràng cho cả đường được phép lẫn đường bị từ chối.
- [ ] Người phụ trách và thời điểm cần đánh giá lại quyết định đã được xác định.

### Điều cần ghi nhớ

Tư duy secure design bắt đầu bằng câu hỏi **“điều gì có thể gây hại và quyết định nào giúp giảm hại?”** trước câu hỏi **“viết code như thế nào?”**. Đi từ tài sản, tác nhân, ranh giới tin cậy và tình huống lạm dụng tới lựa chọn kiến trúc, bất biến bảo mật và tiêu chí kiểm chứng. Làm như vậy giúp ngăn lỗi được lặp lại trong nhiều tính năng, giới hạn tác động khi một thành phần gặp sự cố và làm rõ các đánh đổi ngay từ giai đoạn thiết kế.
