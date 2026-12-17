# Định danh thí sinh khi nộp nhiều bộ hồ sơ

> **Trọng tâm bài học:** Nhận diện đúng một thí sinh qua nhiều tài khoản và bộ hồ sơ, đồng thời giữ riêng phạm vi xét tuyển, bằng chứng và lịch sử từng hồ sơ. **Nguyên tắc cốt lõi:** Tín hiệu trùng chỉ mở đường xác minh; hợp nhất danh tính không tự hợp nhất hồ sơ, điểm, lệ phí hay quyền nhận chỗ, và mọi quyết định phải truy được cơ sở đào tạo cùng phiên bản chính sách áp dụng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt hồ sơ mới hợp lệ với hồ sơ trùng và thí sinh bị tạo trùng.
2. Xác định mã định danh nội bộ, bằng chứng danh tính và quy tắc liên kết hồ sơ.
3. Mô tả quy trình phát hiện, xác minh, hợp nhất và tách nhầm thí sinh.
4. Kiểm soát tác động của thay đổi danh tính đến xét tuyển, chỉ tiêu và nhập học.
5. Viết các điều kiện kiểm chứng cho những tình huống dễ gây nhận nhầm hoặc bỏ sót.

## 1. Bài toán: một người có thể xuất hiện ở nhiều nơi

Trong tuyển sinh, một người có thể tạo tài khoản bằng email cá nhân, nhờ phụ huynh nộp hồ sơ, dự tuyển theo hai phương thức hoặc bổ sung giấy tờ qua một kênh khác. Nếu mỗi lần xuất hiện đều được coi là một thí sinh mới, cơ sở đào tạo có thể đếm sai số người dự tuyển, gửi quyết định cho sai người hoặc cấp nhiều mã nhập học. Ngược lại, nếu cứ trùng tên hay số điện thoại là gộp, hệ thống có thể làm mất hồ sơ của hai người khác nhau.

Đơn vị cần quản lý riêng gồm:

- **Con người dự tuyển:** người mà cơ sở đào tạo đang xác minh danh tính.
- **Tài khoản thao tác:** chủ thể đăng nhập và thực hiện hành động.
- **Hồ sơ dự tuyển:** một yêu cầu xét tuyển có phạm vi xác định.
- **Phiên bản hồ sơ:** nội dung hồ sơ tại một lần sửa hoặc chốt.
- **Nguyện vọng:** lựa chọn có thứ tự trong hồ sơ, nếu quy trình có khái niệm này.
- **Lượt xét tuyển:** một lần đánh giá hồ sơ theo phương thức, đợt và chính sách cụ thể.

Mục tiêu nghiệp vụ là nhận ra đúng một người qua nhiều bộ hồ sơ, nhưng vẫn giữ nguyên ranh giới, bằng chứng và lịch sử của từng bộ hồ sơ.

Bài tập trung vào nghiệp vụ giáo dục và đào tạo, không lặp lại kiến thức BA nền tảng về cách viết yêu cầu hay tổ chức khảo sát.

## 2. Phạm vi chính sách dùng trong bài

Tất cả mã người, giấy tờ, trường và quy định dưới đây là **dữ liệu học tập giả định**, không phải quy chế chung của một quốc gia hay hướng dẫn áp dụng cho một trường có thật.

Cơ sở giả định **Trường An Minh** sử dụng:

| Ngữ cảnh | Giá trị giả định |
|---|---|
| Cơ sở đào tạo | AM |
| Kỳ tuyển sinh | TS-2027 |
| Đợt tiếp nhận hồ sơ | D1 |
| Chính sách định danh và tiếp nhận | AM-TS-ID/2027, phiên bản 1.0 |
| Thời gian tiếp nhận áp dụng | 01/03/2027 đến hết 30/06/2027, giờ Việt Nam |
| Phương thức minh họa | HB: xét học bạ; DG: xét kết quả đánh giá năng lực |
| Phạm vi chống nộp trùng | Một người có tối đa một hồ sơ đang có hiệu lực cho cùng cơ sở, kỳ tuyển sinh, đợt, phương thức và chương trình đăng ký |
| Nộp nhiều phương thức | Được có hồ sơ HB và DG độc lập cho cùng chương trình |
| Sửa hồ sơ | Tạo phiên bản mới; không tự tạo hồ sơ mới chỉ vì sửa thông tin |
| Hợp nhất danh tính | Có xác minh và phê duyệt; không tự xóa hồ sơ hoặc tự thay đổi kết quả xét tuyển |

Một trường khác có thể coi toàn bộ nguyện vọng là một hồ sơ chung, hoặc cho phép nhiều lượt nộp trong cùng phương thức. Khi đó phải thay quy tắc về phạm vi hồ sơ, không bê nguyên khóa chống trùng của ví dụ.

Mỗi quyết định nghiệp vụ phải truy được ít nhất: cơ sở áp dụng, mã chính sách, phiên bản, thời điểm hiệu lực và căn cứ chọn phiên bản. Khi chính sách đổi, cần nêu rõ hồ sơ đã nộp áp dụng quy định cũ hay được chuyển sang quy định mới. Không dùng nhãn “quy định hiện hành” mà không lưu phiên bản cụ thể.

## 3. Những đối tượng không được đánh đồng

### 3.1. Thí sinh, tài khoản và người đại diện

**Mã thí sinh nội bộ** nhận diện một người trong phạm vi quản lý đã xác định. Mã này không đổi khi người đó đổi email, đổi tên hợp lệ hoặc thay giấy tờ.

**Mã tài khoản** nhận diện phương tiện truy cập. Một tài khoản có thể được liên kết với một thí sinh; tài khoản của người đại diện có thể được ủy quyền thao tác cho nhiều thí sinh. Quyền này phải được ghi riêng, không suy từ việc dùng chung số điện thoại.

Ví dụ: tài khoản của phụ huynh nộp hồ sơ cho hai anh em. Hai hồ sơ thuộc hai thí sinh, dù cùng người nộp, email nhận thông báo và địa chỉ nhà.

Xác thực OTP chứng minh người thao tác kiểm soát một kênh liên hệ tại thời điểm đó. Nó không tự chứng minh người đó là người có tên trong học bạ hoặc giấy tờ.

### 3.2. Thí sinh và bộ hồ sơ

Theo chính sách giả định:

- Thí sinh C-041 có hồ sơ A-HB-01 theo phương thức HB.
- C-041 có thêm hồ sơ A-DG-01 theo phương thức DG.
- Cả hai cùng trỏ đến C-041, nhưng có điều kiện xét tuyển, minh chứng, lệ phí và kết quả riêng.

Đây là **hai hồ sơ hợp lệ của một người**, không phải hai thí sinh và cũng không phải hai bản trùng của cùng một hồ sơ.

Nếu C-041 sửa địa chỉ trong A-HB-01, thay đổi đó tạo A-HB-01 phiên bản 2. Nó không tạo một người mới hay một hồ sơ HB khác.

### 3.3. Hồ sơ, nguyện vọng và lượt xét

Một hồ sơ có thể chứa nhiều nguyện vọng nếu chính sách của trường thiết kế như vậy. Nguyện vọng là một lựa chọn trong hồ sơ, không tự mang danh tính con người riêng.

Một hồ sơ cũng có thể được đánh giá lại sau khi bổ sung minh chứng hoặc sau một quyết định xử lý khiếu nại. Mỗi lượt xét cần biết phiên bản hồ sơ và bộ quy tắc đã sử dụng. Không ghi đè kết quả cũ để làm như thể hồ sơ luôn có dữ liệu mới.

### 3.4. Ranh giới với nghiệp vụ học vụ

| Khái niệm | Đơn vị quản lý | Không được suy diễn |
|---|---|---|
| Hồ sơ dự tuyển | Yêu cầu xin được xét tuyển | Nộp lại hồ sơ không phải học lại |
| Học phần | Đơn vị kiến thức trong chương trình | Không phải lớp cụ thể đang mở |
| Lớp học phần | Một lần tổ chức giảng dạy học phần | Không phải một người hay một hồ sơ |
| Kỳ học | Khoảng thời gian tổ chức học vụ | Không đồng nhất với đợt tuyển sinh |
| Lần đăng ký | Một lần người học đăng ký lớp học phần | Không đồng nhất với số hồ sơ dự tuyển |
| Lần thi | Một lần dự thi gắn với học phần hoặc đăng ký theo quy chế | Không được cộng dồn từ các hồ sơ tuyển sinh |

Sau nhập học, danh tính đã xác minh được liên kết với hồ sơ người học. Hồ sơ người học còn phải gắn **khóa tuyển và phiên bản chương trình áp dụng**. Ví dụ: khóa K2027, chương trình CNTT phiên bản CT-CNTT-2027-v3 của AM.

Việc nhận ra C-041 là cùng một người không đủ để kết luận họ được miễn học phần, được học lại, được công nhận tín chỉ hay được bỏ qua tiên quyết. Các quyết định đó cần dữ liệu học vụ và đúng phiên bản chính sách. Tương tự, trùng lịch, tranh suất cuối, danh sách chờ và phúc khảo điểm phải xử lý trên đúng lớp học phần, lần đăng ký, lần thi và chương trình của khóa; không suy trực tiếp từ số lượng hồ sơ tuyển sinh.

## 4. Mô hình định danh phục vụ nghiệp vụ

### 4.1. Các mã nên tồn tại độc lập

| Mã | Ý nghĩa | Phạm vi và điều cần giữ |
|---|---|---|
| candidate_id | Mã người dự tuyển nội bộ | Duy nhất trong cơ sở hoặc hệ thống dùng chung đã được thỏa thuận |
| account_id | Mã tài khoản | Lưu ai thao tác, không thay cho candidate_id |
| identity_evidence_id | Mã bằng chứng danh tính | Gắn loại giấy tờ, nơi cấp, trạng thái xác minh và lịch sử |
| application_id | Mã hồ sơ dự tuyển | Giữ riêng từng bộ hồ sơ hợp lệ |
| application_revision_id | Mã phiên bản hồ sơ | Bất biến sau khi chốt cho một lượt xét |
| evaluation_id | Mã lượt xét | Trỏ đến phiên bản hồ sơ và chính sách xét |
| offer_id | Mã đề nghị nhập học | Gắn quyết định, phạm vi chỉ tiêu, thời hạn và trạng thái |
| learner_id | Mã hồ sơ người học | Chỉ liên kết theo quy trình nhập học, không lấy email làm cầu nối |

Số giấy tờ là thuộc tính của bằng chứng danh tính, không phải mã chính duy nhất cho mọi trường hợp. Có thí sinh chưa đủ giấy tờ, có người dùng hộ chiếu, có người thay giấy tờ. Khi đổi số giấy tờ, không nên làm thay đổi mọi mã hồ sơ liên quan.

Nếu nhiều cơ sở cùng dùng một nền tảng, việc dùng chung một danh tính hay chỉ liên kết liên cơ sở phải là quyết định được phê duyệt. Không tự mở phạm vi tra cứu và hợp nhất sang mọi trường.

### 4.2. Thông tin cần giữ cho một bằng chứng

Một bản ghi bằng chứng nên cho phép phân biệt:

- Loại giấy tờ, quốc gia hoặc đơn vị có thẩm quyền cấp.
- Số gốc và giá trị chuẩn hóa phục vụ so khớp.
- Thời điểm cấp, hết hiệu lực nếu loại giấy tờ có thông tin đó.
- Họ tên, ngày sinh thể hiện trên bằng chứng.
- Nguồn tiếp nhận, người nộp và thời điểm nhận.
- Tình trạng: chưa kiểm tra, đang xác minh, được chấp nhận, bị bác bỏ hoặc đã thay thế.
- Người xác minh, phương thức xác minh và căn cứ kết luận.
- Quan hệ với bằng chứng cũ khi đổi hoặc cấp lại.

Không dùng một cờ “đã xác minh” chung để che khuất sự khác nhau giữa xác minh email, kiểm tra bản quét và đối chiếu giấy tờ theo quy trình của trường.

### 4.3. Dữ liệu hiện tại và dữ liệu tại thời điểm nộp

Cần phân biệt hai lớp:

1. **Hồ sơ danh tính hiện tại:** thông tin đã được cơ sở đào tạo chấp nhận gần nhất.
2. **Bản chụp hồ sơ khi nộp:** thông tin, tài liệu và kết quả kiểm tra dùng cho một lần xét cụ thể.

Khi thí sinh đổi tên hợp lệ sau ngày nộp, hồ sơ hiện tại có thể dùng tên mới. Hồ sơ đã chốt vẫn giữ tên và bằng chứng tại thời điểm nộp, cùng liên kết đến quyết định cập nhật. Giấy báo mới có thể dùng tên mới nếu quy trình cho phép, nhưng phải truy được vì sao khác tên trên hồ sơ cũ.

## 5. Nhận diện cùng người: tín hiệu không đồng nghĩa kết luận

### 5.1. Chuẩn hóa để tìm ứng viên đối chiếu

Chuẩn hóa giúp tìm các bản ghi có thể liên quan, không phải tự thay dữ liệu gốc:

- Bỏ khoảng trắng thừa, thống nhất chữ hoa/chữ thường cho thao tác tìm kiếm.
- Chuẩn hóa số điện thoại theo ngữ cảnh quốc gia đã biết.
- Chuẩn hóa số giấy tờ theo đúng loại; không tự bỏ ký tự hoặc số 0 đầu nếu chưa có quy tắc.
- Phân biệt ngày sinh đầy đủ với ngày sinh thiếu tháng hoặc ngày.
- Giữ nguyên tên có dấu và tên gốc; có thể có khóa tìm kiếm không dấu riêng.
- Không tự biến giá trị không biết thành một ngày sinh mặc định.

Tên “Nguyễn An” và “Nguyen An” có thể được đưa vào danh sách cần đối chiếu. Chỉ riêng việc giống nhau sau bỏ dấu không đủ để gộp.

### 5.2. Ma trận xử lý tín hiệu

| Tín hiệu | Cách hiểu nghiệp vụ | Hành động phù hợp |
|---|---|---|
| Cùng tài khoản đã liên kết đúng thí sinh, không có xung đột | Có căn cứ dùng lại liên kết hiện có | Tạo hồ sơ dưới thí sinh đó, vẫn kiểm tra phạm vi chống nộp trùng |
| Cùng giấy tờ đã xác minh, thông tin cốt lõi phù hợp | Căn cứ mạnh để xem là cùng người | Dùng liên kết đã xác minh nếu quy trình cho phép; nếu tồn tại hai mã người thì mở hồ sơ hợp nhất |
| Cùng số giấy tờ nhưng khác ngày sinh | Có thể nhập sai, dùng nhầm hoặc giả mạo | Giữ riêng trong khi xác minh; không tự gộp hoặc tự kết tội |
| Cùng họ tên và ngày sinh | Chưa đủ loại trừ người trùng tên hoặc sinh đôi | Yêu cầu thêm bằng chứng, không tự gộp |
| Cùng email hoặc điện thoại | Có thể cùng người, gia đình hoặc người đại diện | Ghi tín hiệu; không dùng làm căn cứ duy nhất |
| Khác số giấy tờ nhưng có hồ sơ đổi giấy tờ được xác minh | Có thể vẫn là cùng người | Liên kết bằng chứng mới với lịch sử, giữ candidate_id |
| Trùng ảnh hoặc tài liệu học tập | Có thể nộp lại, dùng chung tệp hoặc sai hồ sơ | Đối chiếu nguồn và người sở hữu; không kết luận chỉ từ tệp trùng |

Nếu dùng điểm tương đồng để xếp hàng kiểm tra, ngưỡng điểm phải có ý nghĩa rõ ràng. “Điểm cao” có thể nghĩa là ưu tiên kiểm tra trước, không mặc nhiên là quyền hợp nhất hoặc loại hồ sơ.

### 5.3. Hai loại sai cần theo dõi

- **Gộp nhầm:** hai người khác nhau bị coi là một. Có thể lộ dữ liệu, mất quyền xét tuyển và gửi quyết định sai.
- **Bỏ sót trùng:** một người tồn tại dưới nhiều mã. Có thể đếm sai số thí sinh hoặc thực hiện các ràng buộc theo người không nhất quán.

Tỷ lệ cảnh báo được xác nhận, số ca tách sau gộp và thời gian xử lý tranh chấp giúp trường điều chỉnh quy trình. Không nên giảm số cảnh báo bằng cách tự gộp nhiều hơn mà không xem hậu quả.

## 6. Quy trình tiếp nhận nhiều bộ hồ sơ

### Bước 1: Xác định người thao tác

Ghi nhận tài khoản, vai trò và quyền đại diện. Nếu phụ huynh đang nộp cho con, màn hình cần thể hiện rõ “nộp cho thí sinh nào” trước khi chọn chương trình.

Không lấy tên chủ tài khoản hoặc tên người thanh toán để ghi đè tên thí sinh.

### Bước 2: Tìm hoặc tạo danh tính tạm thời

Hệ thống tìm trong phạm vi được phép bằng các tín hiệu đã nêu. Kết quả có thể là:

- Dùng lại một liên kết đã xác minh.
- Tạo thí sinh tạm thời khi chưa tìm thấy.
- Chuyển sang kiểm tra khi có nhiều bản ghi hoặc xung đột.

Thông báo cho người nộp không được tiết lộ danh sách người khác có cùng số điện thoại hoặc giấy tờ. Chỉ dẫn họ vào luồng xác minh hoặc khôi phục quyền truy cập phù hợp.

### Bước 3: Xác định phạm vi hồ sơ

Với AM-TS-ID/2027 v1.0, phạm vi gồm:

> Cơ sở + kỳ tuyển sinh + đợt + phương thức + chương trình + thí sinh đã quy về danh tính chuẩn.

Nếu đã có hồ sơ đang hiệu lực trong cùng phạm vi, trả về hồ sơ hiện có để sửa theo quyền được phép. Không tự tạo hồ sơ mới chỉ vì yêu cầu gửi lại sau mất kết nối.

Một mã chống xử lý lặp cho thao tác nộp giúp phân biệt “gửi lại cùng yêu cầu” với “nộp một yêu cầu khác”. Mã này không thay cho kiểm tra trùng theo nghiệp vụ.

### Bước 4: Chốt phiên bản và nhận hồ sơ

Khi nộp, lưu:

- Người nộp và thí sinh được đại diện.
- Phiên bản dữ liệu, danh sách minh chứng và trạng thái danh tính.
- Phạm vi chương trình, phương thức và đợt.
- Chính sách tiếp nhận áp dụng.
- Mã biên nhận và thời điểm tiếp nhận.

Tiếp nhận kỹ thuật thành công không đồng nghĩa hồ sơ đủ điều kiện xét tuyển. Nếu danh tính còn tranh chấp, hồ sơ có thể ở trạng thái đã nhận nhưng chờ xác minh theo chính sách của trường.

### Bước 5: Xét tuyển bằng dữ liệu đã chốt

Mỗi lượt xét đọc đúng phiên bản hồ sơ và minh chứng hợp lệ. Không lấy điểm từ hồ sơ HB, cộng với kết quả có lợi từ hồ sơ DG rồi coi đó là một hồ sơ “tổng hợp”, trừ khi phương thức được ban hành có quy tắc kết hợp đó.

Danh tính chung giúp biết các hồ sơ thuộc cùng người; quy tắc của từng phương thức mới quyết định dữ liệu nào được sử dụng.

### Bước 6: Liên kết kết quả và nhập học

Các đề nghị nhập học vẫn có mã và trạng thái riêng. Khi người trúng tuyển xác nhận nhập học, hệ thống áp dụng ràng buộc nhận chỗ theo chính sách cụ thể, không suy rằng có hai hồ sơ nghĩa là được giữ hai chỗ.

Sau xác nhận, liên kết người dự tuyển với hồ sơ người học và chương trình của khóa. Không hợp nhất lịch sử học tập chỉ vì hai hồ sơ nhập học có cùng số điện thoại.

## 7. Vòng đời xác minh và hợp nhất danh tính

Trạng thái danh tính và trạng thái hồ sơ là hai trục độc lập. Một người có thể đang được xác minh trong khi một hồ sơ bị rút và hồ sơ khác đang chờ bổ sung.

### 7.1. Luồng xử lý trường hợp nghi trùng

```mermaid
flowchart TD
    A["Phát hiện hai mã có thể cùng người"] --> B["Mở ca đối chiếu"]
    B --> C{Đủ bằng chứng?}
    C -->|Chưa đủ| D["Yêu cầu bổ sung theo quy trình"]
    D --> B
    C -->|Đủ| E{Kết luận}
    E -->|Hai người khác nhau| F["Giữ riêng và ghi căn cứ"]
    E -->|Cùng một người| G["Lập phương án hợp nhất"]
    E -->|Còn tranh chấp| H["Chờ xử lý và hạn chế hành động có rủi ro"]
    G --> I["Phê duyệt và kiểm tra tác động"]
    I --> J["Hợp nhất liên kết, giữ lịch sử và mã cũ"]
    J --> K["Rà soát xung đột hồ sơ và quyết định"]
```

### 7.2. Hợp nhất là một quyết định có phạm vi

Giả sử C-041 và C-088 được xác nhận là cùng người:

1. Chọn một mã chuẩn theo quy tắc của AM, không theo ngẫu nhiên bản ghi nào vừa được mở.
2. Ghi C-088 là mã cũ được ánh xạ về C-041; tra cứu bằng mã cũ vẫn tìm được lịch sử phù hợp.
3. Chuyển hoặc quy chiếu các liên kết hồ sơ theo phương án đã phê duyệt.
4. Lưu giá trị trước/sau, bằng chứng, người đề xuất, người phê duyệt và lý do chọn dữ liệu.
5. Đánh dấu các xung đột hồ sơ cần giải quyết riêng.
6. Đối chiếu báo cáo, thông báo và hệ thống nhận dữ liệu sau thay đổi.

Không xóa vật lý C-088 để che mất nguồn gốc. Không tự chọn bản có điểm cao hơn, hồ sơ nộp sớm hơn hoặc bản ghi mới hơn làm dữ liệu đúng cho mọi trường.

### 7.3. Xung đột phát hiện sau hợp nhất

Trước hợp nhất:

- C-041 có A-HB-01 đang hiệu lực.
- C-088 có A-HB-09 trong cùng chương trình, phương thức và đợt.
- C-088 còn có A-DG-03.

Sau xác minh cùng người:

- A-DG-03 vẫn có thể là hồ sơ hợp lệ độc lập theo quy tắc nhiều phương thức.
- A-HB-01 và A-HB-09 trở thành cặp xung đột trong cùng phạm vi chống nộp trùng.
- Không được tự xóa một hồ sơ HB hoặc tự dồn lệ phí.
- Cán bộ xử lý theo điều khoản lựa chọn, rút hoặc thay thế hồ sơ của chính sách áp dụng.
- Nếu một hồ sơ đã có quyết định trúng tuyển, cần quy trình xem xét quyết định, không chỉ cập nhật khóa liên kết.

Tạm dừng hành động nào phải tương xứng với rủi ro, có lý do và thời hạn xử lý. Không mặc nhiên khóa toàn bộ hồ sơ của người đó nếu chỉ một hồ sơ đang tranh chấp.

### 7.4. Tách sau gộp nhầm

Khả năng tách phải được tính từ lúc thiết kế nghiệp vụ:

- Biết hồ sơ nào ban đầu thuộc mã nào.
- Biết bằng chứng và quyền tài khoản đã bị chuyển ra sao.
- Xác định quyết định, thông báo và giao dịch nào đã dùng danh tính gộp.
- Phê duyệt việc phân bổ lại từng liên kết khi bằng chứng chưa đủ rõ.
- Kiểm tra lại quyền truy cập và gửi thông báo sửa sai theo quy trình.
- Giữ dấu vết gộp nhầm và tách; không viết lại lịch sử như chưa từng xảy ra.

Bản ghi ánh xạ mã cũ đơn thuần không đủ để tách an toàn nếu không giữ nguồn gốc của các liên kết và thay đổi.

## 8. Không để định danh làm sai xét tuyển và chỉ tiêu

### 8.1. Đếm người và đếm hồ sơ khác nhau

Một báo cáo có thể cần đồng thời:

- Số hồ sơ theo phương thức.
- Số thí sinh không trùng theo danh tính đã xác nhận.
- Số mã tạm thời đang chờ đối chiếu.
- Số hồ sơ chờ xác minh danh tính.
- Số đề nghị nhập học và số người đã xác nhận.

Ví dụ: 3 hồ sơ thuộc 2 người là kết quả hợp lệ. Không sửa báo cáo thành 2 hồ sơ chỉ để số liệu bằng nhau.

Khi danh tính bị hợp nhất sau ngày chốt báo cáo, cần phân biệt báo cáo tại thời điểm chốt với báo cáo được tính lại sau đối chiếu. Cả hai phải có mốc dữ liệu và định nghĩa chỉ tiêu rõ ràng.

### 8.2. Tranh suất cuối

Giả sử AM có thêm chính sách đề nghị nhập học **AM-OFFER/2027 v1.0** cho nhóm chỉ tiêu CNTT-D1:

- Số xác nhận nhập học có hiệu lực không vượt chỉ tiêu của nhóm.
- Một người chỉ có một xác nhận nhập học có hiệu lực trong nhóm.
- Giữ chỗ có hạn sử dụng; danh sách chờ chỉ chuyển thành chỗ đã cấp khi xác nhận được nguồn chỗ còn hiệu lực.

Đây là quy định riêng của ví dụ, không phải hệ quả tự nhiên của việc có cùng candidate_id.

Nếu hai yêu cầu xác nhận từ hai hồ sơ của C-041 đến đồng thời khi còn một suất, nghiệp vụ phải bảo đảm cả ràng buộc theo người và chỉ tiêu đều được kiểm tra trong cùng một quyết định có hiệu lực. Kết quả không được là hai xác nhận rồi chờ sửa báo cáo sau.

Nếu danh tính còn bị tách thành C-041 và C-088, kiểm tra theo mã thí sinh riêng có thể bỏ sót. Vì vậy trường phải quy định mức xác minh danh tính cần đạt trước hành động giữ hoặc nhận chỗ và cách xử lý các ca chưa rõ. Không hứa rằng chỉ một trường dữ liệu duy nhất sẽ tự giải quyết mọi cuộc tranh suất.

Danh sách chờ phải biết đúng người, hồ sơ, nhóm chỉ tiêu, thứ tự theo chính sách và trạng thái xác minh. Hợp nhất danh tính không được tự cho một người hai vị trí ưu tiên; cách xử lý vị trí trùng phải được ban hành và ghi quyết định.

### 8.3. Lệ phí và hoàn tiền

Người thanh toán có thể không phải thí sinh. Mỗi khoản thu phải trỏ đến nghĩa vụ thu và hồ sơ phù hợp, có mã giao dịch riêng.

Sau hợp nhất hai mã thí sinh:

- Không biến hai khoản thanh toán thành một chỉ vì người nộp là một.
- Không tự lấy lệ phí hồ sơ rút để bù sang hồ sơ khác.
- Không tự hoàn tiền nếu chưa có quyết định và chính sách hoàn phí áp dụng.
- Vẫn tra được khoản nào thu cho hồ sơ nào và ai đã phê duyệt điều chỉnh.

## 9. Phân quyền và dấu vết cần có

| Vai trò | Nhu cầu hợp lý trong ví dụ | Hạn chế cần nêu |
|---|---|---|
| Thí sinh | Xem hồ sơ của mình, đề nghị sửa và cung cấp bằng chứng | Không tự gộp mã hoặc xem dữ liệu người bị nghi trùng |
| Người đại diện | Thao tác đúng người và phạm vi được ủy quyền | Không mặc nhiên được xem mọi hồ sơ chung số điện thoại |
| Cán bộ tiếp nhận | Phát hiện sai lệch và mở ca đối chiếu | Không tự thay kết quả xét tuyển |
| Cán bộ xác minh | Đối chiếu bằng chứng, đề xuất kết luận | Chỉ truy cập dữ liệu cần thiết cho ca được giao |
| Người phê duyệt | Duyệt hợp nhất hoặc tách có tác động lớn | Theo phân quyền và nguyên tắc kiểm soát của trường |
| Kiểm tra nội bộ | Truy vết quyết định và tác động | Không thay đổi hồ sơ qua chức năng xem lịch sử |

Nhật ký nghiệp vụ tối thiểu cho một ca định danh gồm:

- Mã ca, các mã người liên quan và phạm vi cơ sở.
- Tín hiệu phát hiện, tài liệu căn cứ và kết luận.
- Thông tin trước/sau cùng nguồn từng giá trị được giữ lại.
- Người thực hiện, người phê duyệt và thời điểm.
- Danh sách hồ sơ, quyền truy cập, kết quả và giao dịch bị tác động.
- Chính sách và phiên bản áp dụng.
- Tình trạng đồng bộ sang hệ thống nhập học, học vụ hoặc báo cáo.

Giấy tờ và dữ liệu đối chiếu chỉ nên hiển thị trong phạm vi cần thiết. Màn hình danh sách và nhật ký thông thường nên dùng giá trị che bớt; không ghi toàn bộ số giấy tờ vào mọi thông báo. Thời hạn lưu, cách cung cấp bản sao và xử lý yêu cầu sửa dữ liệu phải theo chính sách được trường phê duyệt cùng yêu cầu pháp lý áp dụng, không tự đặt một thời hạn chung trong bài.

## 10. Sản phẩm mẫu: đối chiếu năm hồ sơ trước xét tuyển

### 10.1. Bối cảnh và đầu vào

Dùng đúng chính sách AM-TS-ID/2027 v1.0 ở mục 2. Các hồ sơ đều thuộc AM, TS-2027, D1 và chương trình CNTT. Các số giấy tờ dưới đây chỉ là nhãn giả định đã che, không phải số có thể sử dụng.

| Hồ sơ | Mã thí sinh hiện tại | Phương thức | Dữ kiện |
|---|---|---|---|
| A01 | C01 | HB | Trần Minh Anh, sinh 12/05/2009; giấy tờ G-A đã được xác minh; liên hệ P |
| A02 | C02 | DG | Tran Minh Anh, sinh 12/05/2009; nhập G-A; đăng nhập tài khoản khác, chưa đối chiếu bản gốc |
| A03 | C03 | HB | Trần Minh Ánh, sinh 12/05/2009; giấy tờ G-B đã được xác minh; cũng dùng liên hệ P |
| A04 | C04 | HB | Trần Minh Anh, sinh 12/05/2009; giấy tờ G-C; có hồ sơ chứng minh đổi từ G-A sang G-C, đang chờ xác minh |
| A05 | C05 | HB | Lê Gia Bảo, sinh 21/09/2009; nhập G-A nhưng tên và ngày sinh khác; chưa có bằng chứng được chấp nhận |

Thông tin bổ sung:

- P là liên hệ của người đại diện cho C01 và C03, không phải bằng chứng hai người là một.
- A01 và A04 đều đang được ghi nhận là hồ sơ có hiệu lực dưới hai mã khác nhau.
- A02 mới được tiếp nhận, chưa được xét tuyển.
- Không hồ sơ nào trong bảng đã có đề nghị nhập học.
- Các ca phải được đánh giá từ dữ kiện của chính ca; không mặc nhiên coi mọi bản ghi mang G-A là cùng người.

Các câu hỏi xử lý của ca mẫu:

1. Chỉ ra các cặp cần đối chiếu, các cặp chưa được gộp và lý do.
2. Nếu xác minh thành công việc đổi G-A sang G-C của cùng một người, hồ sơ nào xung đột phạm vi và hồ sơ nào có thể độc lập?
3. Nêu những dữ liệu phải giữ khi chọn C01 làm mã chuẩn.
4. Xác định có được tính điểm DG vào hồ sơ HB không.
5. Đề xuất cách báo cáo số hồ sơ và số người khi các ca đối chiếu chưa kết thúc.

### 10.2. Kết luận xử lý tại thời điểm tiếp nhận

Đầu ra đầu tiên là các quyết định đối chiếu có căn cứ, chưa phải danh sách trúng tuyển:

- **A01 và A02:** có tín hiệu mạnh để đối chiếu vì dùng cùng G-A, nhưng A02 chưa được xác minh và khác tài khoản. Không coi việc gõ đúng số giấy tờ là đủ để chuyển quyền truy cập hoặc gộp ngay.
- **A01 và A03:** không gộp chỉ từ tên gần giống, cùng ngày sinh hoặc cùng P. Hai bằng chứng được xác minh khác nhau và quan hệ đại diện chung phải được xem đúng ngữ cảnh.
- **A01 và A04:** cần kiểm tra bằng chứng thay giấy tờ. Nếu xác nhận cùng người, giữ một danh tính chuẩn với lịch sử G-A và G-C. Hai hồ sơ HB trong cùng phạm vi trở thành xung đột; quyết định hồ sơ có hiệu lực phải theo quy trình của AM, không tự xóa A04.
- **A05:** số giấy tờ xung đột với họ tên và ngày sinh, cần ca xác minh riêng. Chưa đủ căn cứ kết luận là C01, gian lận hay chỉ nhập nhầm. Không đưa C05 vào một chuỗi gộp theo tính bắc cầu chỉ vì nhiều hàng cùng ghi G-A.
- **Sau khi A02 được xác minh là cùng người với C01:** A02 thuộc DG nên có thể tồn tại độc lập với hồ sơ HB hợp lệ. Không cộng điểm giữa hai phương thức nếu chính sách xét tuyển không cho phép.
- **Dữ liệu phải giữ:** mã cũ, hồ sơ và phiên bản, nguồn bằng chứng, quyền đại diện, lịch sử xác minh, khoản thu, kết luận xử lý xung đột và mọi liên kết đã thay đổi.
- **Báo cáo trước kết luận:** có 5 hồ sơ đã ghi nhận trong bảng; đây chưa phải khẳng định cả 5 đều hợp lệ để xét. Có 5 mã thí sinh hiện tại, không đủ cơ sở kết luận có đúng 5 người. Báo riêng số ca chờ đối chiếu và không trình bày số mã như số người không trùng đã xác minh.

Không cộng tình huống giả định “đã xác minh thành công” vào số liệu thực tế trước khi kết luận đó xảy ra.

### 10.3. Nhánh hoàn tất và bộ quyết định đầu ra

Để đi hết quy trình định danh, **riêng nhánh tiếp diễn giả định này** bổ sung các kết quả đã được cán bộ có thẩm quyền xác minh và phê duyệt. Đây không phải dữ kiện đã có tại thời điểm ở mục 10.1:

- Ca ID-01 xác nhận C01, C02 và C04 là cùng một người; bằng chứng G-A được thay bởi G-C hợp lệ. C01 được chọn làm mã chuẩn, C02 và C04 thành mã cũ có ánh xạ.
- Ca ID-02 kết luận C03 là người khác C01. Quyền đại diện dùng liên hệ P được kiểm tra riêng cho từng người.
- Ca ID-03 xác nhận C05 nhập nhầm G-A; bằng chứng đúng G-D được chấp nhận, người này độc lập với C01 và C03. Lưu cả giá trị trước sửa và căn cứ, không sửa nội dung phiên bản đã chốt.
- Quyết định xử lý xung đột HS-01 ghi nhận yêu cầu rút A04 hợp lệ của người có quyền, được AM chấp thuận theo AM-TS-ID/2027 v1.0. A01 tiếp tục hiệu lực; không suy ra quy tắc chung rằng luôn giữ hồ sơ nộp trước. Nhánh này chưa quyết định hoàn hay chuyển lệ phí.
- Sau xác minh, cán bộ tiếp nhận xác nhận A02, A03 và A05 được tiếp tục hiệu lực theo quy trình tiếp nhận của AM. Kết luận này chỉ giải quyết tiếp nhận và định danh, chưa khẳng định đủ điều kiện xét tuyển.

**Sổ quyết định sau hoàn tất định danh** là sản phẩm bàn giao cho bộ phận xét tuyển:

| Hồ sơ | Danh tính chuẩn | Kết quả định danh và xử lý hồ sơ | Căn cứ phải tra được |
|---|---|---|---|
| A01, HB | C01 | Giữ hồ sơ tiếp tục hiệu lực; dùng đúng phiên bản được chốt cho lượt xét | ID-01, HS-01; lịch sử G-A → G-C; AM-TS-ID/2027 v1.0 |
| A02, DG | C01, mã cũ C02 | Giữ hồ sơ riêng theo DG; liên kết về C01, không lấy điểm sang A01 | ID-01; phiên bản A02; chính sách từng phương thức |
| A03, HB | C03 | Giữ riêng; quyền của người đại diện chỉ áp dụng trong phạm vi đã được kiểm tra | ID-02; bằng chứng G-B; bản ghi quyền đại diện |
| A04, HB | C01, mã cũ C04 | Đã rút theo HS-01; vẫn lưu nội dung, biên nhận và lịch sử liên kết | ID-01, HS-01; trạng thái trước/sau; nghĩa vụ phí gốc |
| A05, HB | C05 | Giữ riêng; thêm phiên bản sửa dữ liệu phù hợp sau xác minh | ID-03; lịch sử giá trị nhập nhầm và bằng chứng G-D |

Đi kèm sổ này là người đề xuất/phê duyệt, thời điểm, nguồn từng bằng chứng, các quyền bị thay đổi, danh sách hệ thống đã nhận cập nhật và kết quả đối chiếu. Tài khoản từng dùng C02/C04 không được tự động xem mọi hồ sơ của C01 chỉ vì mã đã được hợp nhất.

Tại mốc **sau** các quyết định trên: có 5 hồ sơ được ghi nhận trong lịch sử, 4 hồ sơ tiếp tục hiệu lực, 1 hồ sơ đã rút và 3 người đã xác minh. Đây chỉ là số của nhánh hoàn tất; báo cáo chốt trước quyết định vẫn giữ 5 mã hiện tại và các ca chờ đối chiếu như mục 10.2. Bốn hồ sơ tiếp tục hiệu lực chưa đồng nghĩa bốn hồ sơ đủ điều kiện xét hoặc bốn người trúng tuyển.

**Bộ điều kiện nghiệm thu bàn giao:**

| Mã | Given — dữ kiện | When — sự kiện | Then — kết quả bắt buộc |
|---|---|---|---|
| AC-ID-01 | ID-01 đã được phê duyệt, có C02/C04 là mã cũ | Tra cứu bằng mã cũ trong phạm vi được phép | Quy về C01, truy được nguồn gốc từng hồ sơ và không cấp thêm quyền ngoài thẩm quyền |
| AC-ID-02 | A01 và A04 cùng phạm vi HB sau hợp nhất | Thực hiện HS-01 | Chỉ A01 tiếp tục hiệu lực, A04 lưu trạng thái rút và lịch sử; không xóa giao dịch hoặc tự hoàn phí |
| AC-ID-03 | A02 là hồ sơ DG của C01 | Chuyển A01 sang một lượt xét HB | Lượt xét dùng phiên bản A01 và quy tắc HB, không cộng điểm từ A02 |
| AC-ID-04 | ID-03 kết luận C05 là người khác và đã sửa bằng chứng | Tính lại báo cáo sau đối chiếu | Có 3 người đã xác minh, không kéo C05 vào C01 chỉ vì số G-A từng trùng |
| AC-ID-05 | Hệ thống nhập học còn giữ hai mã người cho C01/C02 | Rà soát bàn giao | Chưa kết thúc ca đồng bộ; đối chiếu và xử lý liên kết sai, không chỉ sửa tên hiển thị |

**Vì sao thiết kế như vậy:**

1. Tách kết luận cùng người khỏi quyết định hiệu lực hồ sơ để không biến một thao tác gộp mã thành hành động rút hồ sơ hoặc sửa kết quả tuyển sinh không được phép.
2. Giữ mã cũ, phiên bản và nguồn bằng chứng để tái hiện báo cáo tại thời điểm chốt, xử lý khiếu nại và có đường tách nếu gộp nhầm.
3. Tách quyền truy cập khỏi ánh xạ danh tính để người từng kiểm soát một tài khoản không tự thừa hưởng mọi hồ sơ, dù tài khoản đó đã tham gia nộp hồ sơ của cùng thí sinh.
4. Gắn sổ quyết định với AM và phiên bản chính sách, rồi mới bàn giao cho xét tuyển; việc nhập học sau này vẫn phải nối tới đúng khóa K2027 và CT-CNTT-2027-v3, không tự công nhận tín chỉ.

**Ngoại lệ cần quay lại xác minh:** Nếu bằng chứng đổi G-A → G-C bị bác bỏ thì ID-01 không được ban hành như nhánh trên; C04 vẫn là ca chưa kết luận, A04 chưa được tự rút theo giả định HS-01. Nếu phát hiện sai sau khi đã gộp, mở ca tách, xác định hồ sơ/quyền/quyết định bị tác động và phê duyệt phân bổ lại, không dùng thao tác xóa ánh xạ để coi lịch sử chưa từng tồn tại.

## 11. Các điều kiện kiểm chứng quan trọng

Các điều kiện dưới đây bám theo chính sách giả định của AM; khi áp dụng cho cơ sở khác phải thay phạm vi và kết quả mong đợi tương ứng.

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Cùng người nộp HB và DG | Hai hồ sơ độc lập cùng liên kết một thí sinh; không báo trùng chỉ vì cùng người |
| Gửi lại cùng yêu cầu sau mất mạng | Nhận lại biên nhận cũ; không tạo thêm hồ sơ hoặc nghĩa vụ lệ phí |
| Hai tài khoản đồng thời nộp cùng phạm vi cho một người đã xác minh | Không sinh hai hồ sơ có hiệu lực; phản hồi được hồ sơ hoặc ca xử lý phù hợp |
| Hai anh em dùng chung số phụ huynh | Giữ hai danh tính, hai quyền đại diện đúng người; không lộ hồ sơ cho sai người |
| Hai người trùng tên và ngày sinh | Không tự gộp khi thiếu căn cứ phân biệt |
| Nhập số giấy tờ người khác | Không cấp quyền xem hồ sơ đã tồn tại và không tự đổi chủ hồ sơ |
| Thay giấy tờ có bằng chứng được chấp nhận | Giữ mã thí sinh, thêm lịch sử bằng chứng, không tăng số người |
| Một hồ sơ sửa tên sau khi chốt xét | Tạo thay đổi có kiểm soát; kết quả cũ vẫn truy được phiên bản đã dùng |
| Hợp nhất làm xuất hiện hai hồ sơ HB cùng phạm vi | Mở xử lý xung đột; không tự xóa, chọn điểm cao hay dồn phí |
| Hợp nhất hai mã có quyền truy cập khác nhau | Kiểm tra lại quyền; không mặc nhiên cấp mọi hồ sơ cho mọi tài khoản cũ |
| Gộp nhầm rồi tách | Khôi phục đúng liên kết và quyền theo bằng chứng; giữ dấu vết quyết định |
| Có hai yêu cầu xác nhận cho suất cuối | Với AM-OFFER/2027 v1.0, không vượt chỉ tiêu và không cấp hai xác nhận cùng nhóm cho một người |
| Có vị trí chờ trùng sau hợp nhất | Xử lý theo chính sách nhóm chỉ tiêu; không tự nhận hai quyền ưu tiên |
| Chuyển từ dự tuyển sang người học | Liên kết được nguồn danh tính và đúng chương trình của khóa, không tự công nhận tín chỉ |
| Đổi phiên bản chính sách giữa kỳ tiếp nhận | Tái hiện được phiên bản áp dụng cho từng hồ sơ và căn cứ chuyển đổi nếu có |

Ngoài kết quả trên màn hình, cần kiểm chứng số liệu báo cáo, nhật ký, quyền truy cập và dữ liệu gửi sang hệ thống khác. Một hợp nhất hiển thị đúng tên nhưng vẫn gửi hai người sang hệ thống nhập học chưa phải kết quả hoàn tất.

## 12. Câu hỏi cần chốt với cơ sở đào tạo

Trước khi triển khai thật, cần có câu trả lời được xác nhận cho những điểm sau:

1. Mã thí sinh có hiệu lực trong một cơ sở, một kỳ hay toàn hệ thống? Người quay lại năm sau được nhận diện thế nào?
2. Một hồ sơ được định nghĩa theo chương trình, phương thức hay toàn bộ tập nguyện vọng?
3. Khi nào danh tính phải đạt mức xác minh nào: lúc nộp, xét, nhận chỗ hay nhập học?
4. Giấy tờ chưa đầy đủ, giấy tờ nước ngoài và thay giấy tờ được xử lý theo quy trình nào?
5. Ai được đề xuất, phê duyệt hợp nhất, tách và sửa thông tin đã dùng để ra quyết định?
6. Khi hợp nhất phát sinh hai hồ sơ cùng phạm vi, điều khoản nào chọn hồ sơ tiếp tục có hiệu lực?
7. Quyết định, danh sách chờ, lệ phí và báo cáo đã chốt được xử lý ra sao khi phát hiện trùng muộn?
8. Có những quyền nào của người đại diện, thời hạn và điều kiện chấm dứt quyền?
9. Khi chính sách đổi, nhóm hồ sơ nào chịu tác động và cách truy vết phiên bản thế nào?
10. Khi nhập học, cơ chế nào nối danh tính tuyển sinh với người học và chương trình áp dụng cho khóa mà không làm sai lịch sử học vụ?

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Gộp hai thí sinh vì chung điện thoại phụ huynh | Nhầm kênh liên hệ với danh tính; có thể lộ hồ sơ và làm mất quyền dự tuyển của một người | “Cùng P thì cùng người” → giữ từng candidate_id, xác minh bằng chứng độc lập và ghi quyền đại diện cho đúng người |
| Lấy số giấy tờ nhập trên biểu mẫu làm mã người bất biến | Bỏ qua nhập sai, thay giấy tờ và chưa xác minh; đổi giấy tờ có thể tạo người mới hoặc mở nhầm hồ sơ | “Gõ G-A thì được xem hồ sơ C01” → chỉ mở ca đối chiếu; dùng mã nội bộ ổn định và kiểm tra quyền trước khi truy cập |
| Cấm mọi hồ sơ thứ hai của một người | Không định nghĩa phạm vi chống trùng; loại nhầm hồ sơ DG hợp lệ khi đã có HB | “Một người chỉ có một hồ sơ” → kiểm tra cơ sở + kỳ + đợt + phương thức + chương trình + danh tính chuẩn theo AM-TS-ID/2027 v1.0 |
| Gửi lại yêu cầu là sinh hồ sơ và lệ phí mới | Nhầm lần truyền yêu cầu với yêu cầu nghiệp vụ mới; mất mạng tạo nộp trùng và thu hai lần | “Mỗi lần bấm là hồ sơ mới” → dùng mã chống xử lý lặp trả biên nhận cũ, đồng thời vẫn kiểm tra phạm vi hồ sơ cho yêu cầu khác mã |
| Hợp nhất rồi xóa hồ sơ trùng hoặc chọn điểm cao nhất | Nhầm hợp nhất người với giải quyết hiệu lực hồ sơ; mất dấu vết xét tuyển, lệ phí và quyết định cũ | “Gộp C02 thì xóa A02” → giữ A02 cùng phiên bản, mở xử lý xung đột nếu cùng phạm vi; việc rút/chọn hồ sơ phải có quyết định riêng |
| Báo số candidate_id là số người không trùng, rồi sửa luôn báo cáo chốt | Bỏ qua danh tính tạm thời và mốc báo cáo; số liệu không giải trình được khi có hợp nhất muộn | “5 mã = 5 người” → tách số hồ sơ, mã hiện tại, người đã xác minh và ca chờ; báo cáo tính lại ghi mốc mới, không ghi đè báo cáo đã chốt |
| Cấp hai xác nhận khi hai hồ sơ của một người tranh suất cuối | Chỉ kiểm tra từng hồ sơ hoặc kiểm tra chỉ tiêu tách rời ràng buộc theo người | “HB và DG đều còn chỗ lúc kiểm tra” → quyết định có hiệu lực phải đồng thời bảo toàn chỉ tiêu và một xác nhận/người/nhóm theo AM-OFFER/2027 v1.0 |

## Bài thực hành

Các bài dưới đây **độc lập**, không cộng dữ kiện hoặc kết quả giữa các bài. Dùng AM-TS-ID/2027 v1.0, trừ khi đề nêu thêm AM-OFFER/2027 v1.0; tất cả mã là giả định.

### Bài 1 — Phân loại người, hồ sơ và phiên bản

**Đầu vào:** Trong AM/TS-2027/D1/CNTT, C11 và C12 đã được xác minh là hai người khác nhau. C11 có H11 theo HB và D11 theo DG, C12 có H12 theo HB; cả ba hồ sơ hiệu lực. H11 phiên bản r1 đã chốt cho lượt xét E11; sau đó C11 sửa địa chỉ tạo r2, chưa chốt cho lượt xét nào.

**Đầu ra yêu cầu:** Lập bảng số người, số hồ sơ, số phiên bản H11; chỉ rõ phiên bản dùng cho E11 và kiểm chứng hồ sơ nào vi phạm phạm vi chống trùng. Giải thích vì sao sửa địa chỉ không tạo một hồ sơ dự tuyển mới.

### Bài 2 — Chặn gộp nhầm và lộ dữ liệu

**Đầu vào:** C21 và C22 cùng tên Nguyễn Hoài An, cùng ngày sinh và số điện thoại của người đại diện. C21 có bằng chứng G21 được chấp nhận; C22 chỉ mới nhập số G21 và chưa đối chiếu. Tài khoản T22 chỉ có quyền nộp cho C22 và yêu cầu xem hồ sơ H21 của C21. Chưa có kết luận hai mã là cùng người.

**Đầu ra yêu cầu:** Nêu kết luận được phép/chưa được phép, ba bước xử lý tiếp theo và một thông báo ngắn cho T22 không làm lộ dữ liệu H21. Không tự giả định C22 gian lận hoặc là C21.

### Bài 3 — Hợp nhất muộn sau khi có quyết định

**Đầu vào:** C31 và C32 đã được xác minh cùng người. Hai hồ sơ H31 và H32 cùng AM/TS-2027/D1/HB/CNTT đang hiệu lực; H32 đã có đề nghị O32 chưa được xác nhận. Mỗi hồ sơ có khoản lệ phí riêng; báo cáo B0 đã chốt trước khi xác minh. Cơ sở chưa cung cấp điều khoản chọn hồ sơ tiếp tục hiệu lực và thẩm quyền xem xét O32.

**Đầu ra yêu cầu:** Lập phương án xử lý theo thứ tự, nêu tối thiểu năm thông tin phải bảo toàn, liệt kê quyết định chưa được tự làm và cách phân biệt B0 với báo cáo tính lại. Không tự quyết định giữ H31 hay H32 khi thiếu chính sách.

### Bài 4 — Tổng hợp định danh với tranh suất cuối

**Đầu vào:** AM-OFFER/2027 v1.0 áp dụng cho nhóm CNTT-D1 có chỉ tiêu 30; hiện có 29 xác nhận hiệu lực của 29 người khác C41, không có giữ chỗ nào đang hiệu lực. C41 đã được xác minh; hồ sơ H41 (HB) và D41 (DG) cùng liên kết đúng C41, đều có đề nghị đủ điều kiện xác nhận trong nhóm. Hai yêu cầu R-H và R-D đến đồng thời; R-H đã được xử lý thành công nhưng bên nộp chưa nhận được phản hồi nên gửi lại chính R-H. C42 là người khác đã xác minh, có một vị trí chờ W42, chưa có đề nghị được cấp chỗ; không có hủy xác nhận hay tăng chỉ tiêu trong ca này.

**Đầu ra yêu cầu:** Viết ít nhất bốn điều kiện Given–When–Then phủ hai yêu cầu đồng thời, gửi lại cùng yêu cầu, kiểm tra số chỗ và xử lý W42. Chỉ ra các mã phải ghi trên quyết định để kiểm toán. Đề cho biết R-H thành công; không cần thiết kế quy tắc phân thắng nếu thay đổi thứ tự xử lý ở tình huống khác.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

1. **Bài 1:** Có 2 người đã xác minh và 3 hồ sơ hiệu lực. H11 có 2 phiên bản r1/r2 nhưng vẫn là một hồ sơ; E11 phải truy được r1 đã chốt, không tự đọc r2 vì r2 chỉ là thay đổi sau đó. Không có hồ sơ vi phạm phạm vi chống trùng: H11 và D11 khác phương thức; H12 thuộc người khác. Như vậy việc sửa địa chỉ thay đổi nội dung, không thay đơn vị yêu cầu xét tuyển.
2. **Bài 2:** Chỉ có căn cứ mở ca nghi trùng, chưa có căn cứ hợp nhất hay cấp quyền xem H21. Ba bước: (a) giữ C21/C22 riêng và ghi tín hiệu xung đột; (b) tiếp nhận, kiểm tra bằng chứng đúng phạm vi của T22 theo quy trình AM; (c) người có thẩm quyền kết luận, rồi kiểm tra quyền độc lập trước mọi liên kết hoặc truy cập. Thông báo phù hợp: “Thông tin cần được xác minh bổ sung. Vui lòng thực hiện quy trình xác minh danh tính để tiếp tục; quyền truy cập chỉ được cập nhật sau khi có kết quả phù hợp.” Không xác nhận cho T22 rằng H21 tồn tại hoặc mô tả người đang sở hữu G21 vì thông tin nhập trùng không chứng minh quyền biết dữ liệu đó.
3. **Bài 3:** Trước hết xác nhận phạm vi, phiên bản chính sách và phương án hợp nhất đã được phê duyệt; ghi rõ H31/H32 xung đột sau quy về một người. Mở xử lý hiệu lực hồ sơ và xem xét O32 theo thẩm quyền, yêu cầu bổ sung điều khoản còn thiếu trước khi quyết định hồ sơ tiếp tục hoặc hủy/sửa đề nghị. Chỉ hạn chế hành động có rủi ro trong phạm vi được cho phép, ghi lý do và thời hạn, không tự khóa mọi hồ sơ. Phải giữ mã cũ/chuẩn, phiên bản H31/H32, bằng chứng và kết luận xác minh, O32 cùng trạng thái, hai khoản thu, quyền tài khoản, người phê duyệt và các liên kết trước/sau. Không tự xóa hồ sơ, hủy O32, chọn điểm tốt hơn hay dồn/hoàn phí. B0 giữ mốc chốt và cách đếm ban đầu; báo cáo tính lại ghi mốc mới, căn cứ hợp nhất và tình trạng xung đột. Hai hồ sơ được ghi nhận không tự biến thành một hồ sơ chỉ vì còn một người.
4. **Bài 4:** Bộ điều kiện có thể viết như sau:
   - **Given** còn đúng 1 suất và hai hồ sơ cùng C41, **When** R-H/R-D được xử lý đồng thời với R-H thành công như đề, **Then** chỉ có một xác nhận hiệu lực của C41 trong CNTT-D1; R-D nhận kết quả đã có xác nhận hoặc bị từ chối theo quy trình, không cấp xác nhận thứ hai.
   - **Given** R-H đã thành công, **When** nhận lại cùng mã yêu cầu R-H, **Then** trả lại cùng kết quả/biên nhận, không tạo xác nhận hay giao dịch mới. Chống lặp bảo vệ việc gửi lại; quy tắc theo người vẫn cần cho R-D là yêu cầu khác.
   - **Given** ban đầu có 29 xác nhận và vừa cấp một cho C41, **When** đối chiếu nhóm chỉ tiêu, **Then** có 30 xác nhận hiệu lực, 0 suất còn lại và chỉ 1 xác nhận của C41. Không được xuất hiện trạng thái nghiệp vụ đã cam kết là 31 xác nhận rồi sửa sau.
   - **Given** W42 vẫn chờ và không có chỗ được giải phóng, **When** xử lý danh sách chờ, **Then** W42 chưa được chuyển thành chỗ đã cấp. Vị trí chờ không phải quyền chiếm suất đã cấp cho C41.
   - Quyết định phải có cơ sở AM, nhóm CNTT-D1, candidate_id chuẩn C41, application_id H41, offer_id tương ứng, mã xác nhận, R-H, phiên bản AM-OFFER/2027 v1.0, thời điểm và người/tác nhân thực hiện; lưu cả kết quả R-D và liên kết kết quả gửi lại. Nhờ vậy có thể chứng minh cả ràng buộc theo người và chỉ tiêu, không chỉ đếm theo hồ sơ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xác minh OTP thành công không đủ để kết luận tài khoản là chủ thể có tên trên học bạ?
2. candidate_id ổn định và số giấy tờ có vai trò khác nhau như thế nào khi thí sinh thay giấy tờ?
3. Tại sao mã chống xử lý lặp không thay thế được phạm vi chống nộp trùng?
4. Nếu hợp nhất hai mã thí sinh đúng về danh tính, có được cộng mọi quyền của hai tài khoản cũ cho nhau không?
5. Khi đổi tên sau ngày chốt xét, vì sao cần giữ cả dữ liệu hiện tại và bản chụp đã dùng ra quyết định?
6. Cùng một người đã nhập học lần nữa có tự được học lại, bỏ qua tiên quyết hoặc công nhận tín chỉ từ lần học trước không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. OTP chứng minh kiểm soát kênh liên hệ tại thời điểm xác thực, không chứng minh quan hệ giữa người thao tác và người trên học bạ. Kênh có thể thuộc phụ huynh hoặc người đại diện; xác minh danh tính và quyền đại diện vẫn là hai kiểm tra riêng.
2. candidate_id nhận diện người trong phạm vi đã xác định; số giấy tờ thuộc một bằng chứng có loại, nguồn và trạng thái xác minh. Khi thay giấy tờ hợp lệ, giữ mã người, bổ sung bằng chứng và lịch sử liên hệ với giấy tờ cũ để không tăng sai số người.
3. Mã chống xử lý lặp nhận ra cùng một thao tác bị truyền lại. Hai yêu cầu khác mã, khác tài khoản vẫn có thể nhằm cùng người và cùng phạm vi hồ sơ; vì vậy phải kiểm tra quy tắc nghiệp vụ bên cạnh chống xử lý lặp.
4. Không. Hợp nhất xác nhận hai mã là cùng người, không xác nhận mọi người từng kiểm soát tài khoản đều có quyền tương đương. Phải kiểm tra chủ thể, phạm vi và hiệu lực ủy quyền cho từng hồ sơ; nếu không sẽ làm lộ dữ liệu sau hợp nhất.
5. Dữ liệu hiện tại phục vụ nhận diện và liên hệ, còn bản chụp giải thích quyết định tại thời điểm xét. Ghi đè bản chụp bằng tên mới sẽ làm mất khả năng chứng minh quyết định đã dựa trên dữ liệu nào; cần lịch sử thay đổi và căn cứ sửa tên.
6. Không. Phải nối đúng learner_id, khóa và phiên bản chương trình áp dụng rồi kiểm chứng chính sách của AM về học lại, tiên quyết và công nhận tín chỉ. Học phần, lớp học phần, lần đăng ký, kỳ học và lần thi là các đơn vị khác nhau; danh tính chung không quyết định điểm phúc khảo, trùng lịch hay một kết quả học tập được chuyển sang chương trình nào.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa được một người, tài khoản, hồ sơ, phiên bản hồ sơ và lượt xét; không dùng một mã thay cho tất cả.
- [ ] Mỗi quy tắc chống nộp trùng chỉ rõ cơ sở, kỳ tuyển sinh, đợt, phương thức, chương trình và phiên bản chính sách áp dụng.
- [ ] Thử cùng người nộp HB và DG: giữ hai hồ sơ hợp lệ khi chính sách cho phép, không cộng điểm tùy ý.
- [ ] Thử cùng điện thoại hoặc tên/ngày sinh: không tự gộp, không lộ dữ liệu của người nghi trùng.
- [ ] Thử thay giấy tờ hợp lệ: giữ mã người và lưu bằng chứng cũ/mới cùng quyết định xác minh.
- [ ] Gửi lại cùng yêu cầu và gửi hai yêu cầu khác mã trong cùng phạm vi: không tạo thêm hồ sơ hiệu lực hoặc nghĩa vụ phí trái chính sách.
- [ ] Hợp nhất có danh sách liên kết trước/sau, người phê duyệt, mã cũ, nguồn bằng chứng và bước kiểm tra quyền; có dữ kiện đủ để tách khi gộp nhầm.
- [ ] Hợp nhất phát sinh hồ sơ trùng hoặc đề nghị đã ban hành: mở quyết định xử lý riêng, không tự xóa hồ sơ, dồn phí hay sửa kết quả.
- [ ] Báo cáo phân biệt số hồ sơ, mã hiện tại, người đã xác minh và ca chờ; giữ được báo cáo chốt và báo cáo tính lại với mốc riêng.
- [ ] Kiểm thử hai yêu cầu tranh suất cuối theo AM-OFFER/2027 v1.0: không vượt chỉ tiêu, không cấp hai xác nhận cho một người/nhóm và không coi vị trí chờ là chỗ đã cấp.
- [ ] Bàn giao sang nhập học đã đối chiếu danh tính chuẩn, learner_id, khóa và chương trình áp dụng; không tự chuyển kết quả học vụ hoặc công nhận tín chỉ.
- [ ] Màn hình, nhật ký và dữ liệu đồng bộ che thông tin định danh phù hợp, chỉ người có quyền xem bằng chứng cần thiết và truy được trạng thái xử lý ở hệ thống nhận.

## 13. Tóm tắt

Một người có thể có nhiều tài khoản, nhiều bằng chứng và nhiều hồ sơ hợp lệ. Mỗi lớp dữ liệu cần mã, vòng đời và căn cứ riêng.

Định danh tốt không chỉ là tìm bản ghi trùng. Nó còn phải tránh gộp nhầm, giữ bằng chứng, kiểm soát quyền truy cập và bảo toàn quyết định đã ban hành. Hợp nhất danh tính không đồng nghĩa hợp nhất hồ sơ, cộng điểm, gộp lệ phí, nhận thêm chỗ hay công nhận tín chỉ.

Mọi quy tắc có tác động đến quyền dự tuyển và học tập phải gắn với cơ sở đào tạo, phạm vi áp dụng và phiên bản chính sách cụ thể.

## Tài liệu tham khảo

Các nguồn sau hỗ trợ thiết kế và đối chiếu thuật ngữ, **không thay thế quy chế tuyển sinh, quyết định phân quyền hoặc chính sách học vụ của cơ sở đào tạo**. Khi triển khai cần ghi rõ phiên bản tài liệu được lựa chọn; AM-TS-ID/2027 và AM-OFFER/2027 vẫn là chính sách giả định của bài.

1. **NIST SP 800-63A — Digital Identity Guidelines, phần Identity Proofing and Enrollment** ([NIST](https://www.nist.gov/)). Tra cứu sự khác nhau giữa bằng chứng, kiểm tra bằng chứng và kết luận danh tính để thiết kế ca xác minh thí sinh; tìm đúng số hiệu và phiên bản trong thư viện NIST, không áp một mức đảm bảo chung cho mọi trường.
2. **NIST SP 800-63B — Digital Identity Guidelines, phần Authentication** ([NIST](https://www.nist.gov/)). Tra cứu vai trò của xác thực và phương tiện xác thực để kiểm chứng vì sao kiểm soát tài khoản/OTP không đồng nghĩa đã chứng minh danh tính hay quyền đại diện.
3. **PESC — Education Data Standards, nhóm tiêu chuẩn College Admissions** ([PESC](https://www.pesc.org/)). Tra cứu danh mục và đặc tả dữ liệu trao đổi trong tuyển sinh để đối chiếu thông tin người dự tuyển, định danh và bộ hồ sơ khi tích hợp; chọn đúng chuẩn/phiên bản và ánh xạ với phạm vi hồ sơ của cơ sở, không coi chuẩn trao đổi là quy tắc được phép gộp người.

