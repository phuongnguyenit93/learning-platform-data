# Đồng kiểm soát và quan hệ nhiều bên

Một nền tảng học tập có thể đồng thời phục vụ học viên, đơn vị tổ chức khóa học, giảng viên, nhà cung cấp hạ tầng, công cụ phân tích và dịch vụ gửi thông báo. Các bên đều có thể tiếp xúc với dữ liệu cá nhân, nhưng **không phải bên nào có quyền truy cập cũng có cùng vai trò hoặc trách nhiệm**. Điều cần tìm hiểu là ai quyết định dữ liệu được xử lý **để làm gì**, ai quyết định các phương thức xử lý quan trọng, ai chỉ xử lý thay mặt theo chỉ dẫn, và các bên phải phối hợp ra sao để bảo vệ quyền của chủ thể dữ liệu.

Bài học thuộc chương **Chủ thể và phạm vi dữ liệu**, module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung tập trung vào **đồng kiểm soát dữ liệu** (*joint controllership*) và các quan hệ nhiều bên theo cách tiếp cận *Privacy by Design*: xác định mục đích, giảm thu thập, thông báo minh bạch, quản lý chia sẻ, phân quyền, lưu giữ, xóa dữ liệu, thực hiện quyền của chủ thể và đánh giá tác động quyền riêng tư.

> **Nguyên tắc cốt lõi:** Xác định vai trò theo **hoạt động xử lý cụ thể và quyền quyết định thực chất**; không suy vai trò chỉ từ tên hợp đồng, sơ đồ tổ chức, việc sở hữu máy chủ hay việc một bên có thể xem dữ liệu. Cùng một tổ chức có thể giữ những vai trò khác nhau đối với những mục đích xử lý khác nhau.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chủ thể dữ liệu, bên kiểm soát dữ liệu, các bên **đồng kiểm soát**, bên kiểm soát độc lập, bên xử lý và bên xử lý phụ.
2. Phân tích khi nào hai hay nhiều bên **cùng xác định mục đích và phương thức thiết yếu** của một hoạt động xử lý; biết các dấu hiệu chưa đủ để kết luận đồng kiểm soát.
3. Lập bản đồ các luồng dữ liệu và trách nhiệm giữa nhiều bên, gồm điểm thu thập, nơi nhận, mục đích, phân quyền, lưu giữ và xóa.
4. Thiết kế cơ chế phối hợp về thông báo, căn cứ xử lý, yêu cầu của chủ thể dữ liệu, sự cố, tích hợp và thay đổi mục đích.
5. Viết các tiêu chí kiểm chứng để một thỏa thuận trách nhiệm có thể được thực thi trong sản phẩm, API và vận hành.
6. Phân tích tình huống thực tế của nền tảng học tập liên kết nhiều tổ chức, nhà cung cấp và bên phân tích.

## 2. Bắt đầu từ chủ thể dữ liệu và hoạt động xử lý

**Chủ thể dữ liệu** là cá nhân mà dữ liệu cá nhân liên quan tới. Trong nền tảng học tập, chủ thể có thể là học viên, giảng viên, người đăng ký thử, người liên hệ hỗ trợ hoặc nhân viên của tổ chức sử dụng hệ thống.

Một người có thể là chủ thể của nhiều hoạt động xử lý độc lập:

- **Đăng ký khóa học:** tên, thông tin liên hệ, lựa chọn khóa học.
- **Tổ chức giảng dạy:** lịch học, điểm danh, bài làm, phản hồi.
- **Phân tích hiệu quả học tập:** tiến độ, thời lượng, sự kiện tương tác.
- **Thanh toán:** thông tin giao dịch cần thiết.
- **Tiếp thị:** lựa chọn nhận thông tin, lịch sử tương tác với chiến dịch.
- **Chăm sóc khách hàng:** nội dung yêu cầu hỗ trợ và lịch sử xử lý.

Không nên dùng một nhãn vai trò duy nhất cho tất cả các hoạt động trên. Ví dụ, đơn vị tổ chức khóa học có thể quyết định cách dùng điểm số để chứng nhận, trong khi nền tảng có thể tự quyết định dữ liệu cần cho an ninh tài khoản của dịch vụ. Hai mục đích này cần phân tích riêng.

**Đơn vị phân tích** nên là một hoạt động xử lý đã xác định, có đầu vào, đầu ra và mục đích đủ rõ, chẳng hạn “ghi nhận điểm và cấp chứng nhận khóa A”, thay vì nhãn chung “toàn bộ dữ liệu học viên”.

## 3. Các vai trò thường gặp trong quan hệ nhiều bên

| Vai trò | Câu hỏi để nhận diện | Trách nhiệm hoặc giới hạn điển hình |
| --- | --- | --- |
| **Chủ thể dữ liệu** (*data subject*) | Dữ liệu này liên quan tới cá nhân nào? | Được cung cấp thông tin và có các quyền phù hợp theo pháp luật áp dụng; không phải bên vận hành hay tự quyết định toàn bộ hoạt động xử lý |
| **Bên kiểm soát** (*controller*) | Ai xác định mục đích và phương thức quan trọng của hoạt động xử lý? | Chịu trách nhiệm đối với cơ sở xử lý, minh bạch, giới hạn mục đích, bảo vệ quyền và quản trị hoạt động mình kiểm soát |
| **Các bên đồng kiểm soát** (*joint controllers*) | Hai hay nhiều bên có **cùng quyết định** mục đích và phương thức thiết yếu của hoạt động này không? | Cần phân định trách nhiệm và tổ chức phối hợp một cách rõ ràng, phù hợp với quy định áp dụng |
| **Các bên kiểm soát độc lập** (*independent/separate controllers*) | Mỗi bên tự quyết định mục đích/phương thức của hoạt động do mình thực hiện? | Mỗi bên tự chịu trách nhiệm cho hoạt động xử lý của mình; chia sẻ dữ liệu giữa họ vẫn cần cơ sở và kiểm soát |
| **Bên xử lý** (*processor*) | Bên này xử lý dữ liệu **thay mặt và theo chỉ dẫn** của bên kiểm soát? | Hoạt động trong phạm vi thỏa thuận/chỉ dẫn; áp dụng biện pháp bảo vệ, hỗ trợ và không tự ý dùng dữ liệu cho mục đích riêng |
| **Bên xử lý phụ** (*subprocessor*) | Một bên xử lý có thuê thêm đơn vị khác xử lý thay mình không? | Cần cơ chế chấp thuận, ràng buộc và giám sát phù hợp với hợp đồng và pháp luật áp dụng |
| **Bên nhận dữ liệu** (*recipient*) | Ai được tiết lộ hoặc chuyển giao dữ liệu? | Đây là mô tả vị trí trong luồng dữ liệu, **không tự xác định** người nhận là controller hay processor |

Các tên gọi và nghĩa vụ cụ thể khác nhau giữa các hệ thống pháp luật. Bài dùng thuật ngữ quen thuộc từ mô hình controller/processor, đặc biệt trong GDPR, để tạo phương pháp phân tích kỹ thuật và quản trị. Khi triển khai thực tế phải đối chiếu quy định, hợp đồng và hoạt động xử lý ở nơi áp dụng, không sao chép nhãn pháp lý một cách máy móc.

### 3.1. Ai sở hữu dữ liệu không phải là câu hỏi đủ

Câu “dữ liệu của công ty A” thường không cho biết ai quyết định mục đích xử lý. Tương tự:

- Bên trả phí cho dịch vụ không đương nhiên là bên kiểm soát mọi hoạt động.
- Bên giữ máy chủ hoặc quản trị cơ sở dữ liệu không đương nhiên quyết định mục đích.
- Bên có quyền dùng một công cụ không tự động được phép tái sử dụng dữ liệu cho mục đích khác.
- Một thỏa thuận tự gọi “processor” không làm thay đổi vai trò thực tế nếu bên nhận đang tự quyết định mục đích độc lập.

Để xác định vai trò, phải xem **quyền quyết định thực tế, cách sử dụng và quan hệ giữa các bên**.

## 4. Đồng kiểm soát thực chất là gì?

Trong cách tiếp cận của GDPR, **đồng kiểm soát** xuất hiện khi **hai hay nhiều bên cùng xác định mục đích và phương thức của hoạt động xử lý dữ liệu cá nhân**. Đây không nhất thiết là việc các bên ra cùng một quyết định trong mọi chi tiết; các quyết định có thể bổ sung, liên kết hoặc phụ thuộc lẫn nhau theo cách cùng tạo nên hoạt động xử lý.

Các câu hỏi quan trọng:

1. Có **mục đích chung** hoặc các quyết định gắn chặt với nhau khiến hoạt động xử lý diễn ra không?
2. Mỗi bên có tham gia quyết định **mục đích** (để làm gì) hoặc **phương thức thiết yếu** (những loại dữ liệu nào, của ai, ai nhận, thời hạn hoặc cách thức xử lý quan trọng) không?
3. Một bên có thể tự mình tiến hành cùng hoạt động với mục đích/phương thức đó nếu không có quyết định của bên còn lại không?
4. Phạm vi quyết định chung áp dụng cho **toàn bộ vòng đời** hay chỉ một giai đoạn như thu thập và chuyển giao?
5. Vai trò thực tế có thể được chứng minh bằng kế hoạch, đặc tả, hội đồng quyết định, yêu cầu tích hợp và hành vi vận hành không?

**Không nên suy ra đồng kiểm soát chỉ vì:**

- Hai bên cùng có lợi ích kinh tế hoặc cùng tham gia hợp tác.
- Hai bên ký một hợp đồng, cùng hiển thị logo hoặc cùng phát hành một sự kiện.
- Một bên xử lý dữ liệu theo hợp đồng dịch vụ cho bên kia.
- Hai bên có truy cập cùng một cơ sở dữ liệu.
- Một bên chuyển dữ liệu cho bên khác để bên nhận sử dụng cho mục đích độc lập.

Ngược lại, việc các bên **không trực tiếp xem toàn bộ dữ liệu**, không có quyền bằng nhau hoặc không cùng ký mọi thao tác kỹ thuật cũng chưa đủ để loại trừ đồng kiểm soát.

### 4.1. Đồng kiểm soát có thể chỉ áp dụng cho một phần luồng dữ liệu

Ví dụ, hai tổ chức cùng quyết định triển khai biểu mẫu đăng ký chung: lựa chọn thông tin bắt buộc, đối tượng tiếp nhận và mục đích liên hệ. Họ có thể cùng kiểm soát **giai đoạn thu thập và chuyển giao** đó. Sau khi mỗi tổ chức nhận dữ liệu và quyết định riêng cách vận hành khóa học của mình, từng tổ chức có thể là **bên kiểm soát độc lập** cho hoạt động tiếp theo.

Do đó, cần xác định **điểm bắt đầu và kết thúc của quyết định chung**. Tránh viết rằng “A và B là đồng kiểm soát mọi dữ liệu” nếu thực tế chỉ chung một quy trình cụ thể.

### 4.2. Quyết định về phương thức thiết yếu khác lựa chọn kỹ thuật thông thường

Bên xử lý thường có thể tự chọn kỹ thuật triển khai như loại phần cứng, cấu hình tối ưu, phương thức backup hoặc phân bổ nhân sự trong phạm vi chỉ dẫn. Những lựa chọn kỹ thuật thực thi không tự động biến họ thành đồng kiểm soát.

Nhưng nếu một bên tự quyết định **thu thêm dữ liệu nào, dùng dữ liệu để lập hồ sơ cho mục đích riêng, chia sẻ với ai** thì phải đánh giá lại vai trò và tính hợp lệ của hoạt động. “Chỉ là chi tiết kỹ thuật” không thể là lý do để mở rộng mục đích xử lý.

## 5. Phân biệt qua các tình huống thực tế

| Tình huống | Vai trò có thể phù hợp | Vì sao? | Điều cần xác minh |
| --- | --- | --- | --- |
| Doanh nghiệp đặt nền tảng học trực tuyến để vận hành khóa học nội bộ; doanh nghiệp quyết định học viên, nội dung, thời hạn lưu; nhà cung cấp chỉ lưu và xử lý theo chỉ dẫn | Doanh nghiệp: controller; nền tảng: processor đối với hoạt động đã mô tả | Nền tảng không tự quyết định mục đích sử dụng tiến độ cho hoạt động này | Điều khoản xử lý, chức năng nền tảng thực tế, hoạt động nền tảng tự quyết cho mục đích riêng |
| Hai trường cùng thiết kế chương trình chung, thống nhất thu điểm danh và kết quả để cấp chứng nhận chung | Có thể là đồng kiểm soát đối với chương trình/chứng nhận chung | Cùng quyết định mục đích và phương thức thiết yếu | Mỗi trường quyết định gì; phạm vi và giai đoạn chung |
| Hai đơn vị chuyển dữ liệu ứng viên cho nhau; mỗi bên tự tuyển chọn theo tiêu chí riêng | Thường là hai controller độc lập đối với quyết định tuyển chọn của mình | Quyết định mục đích/phương thức sau khi nhận dữ liệu là độc lập | Cơ sở chia sẻ, thông báo và giới hạn mục đích mỗi bên |
| Nền tảng thuê dịch vụ gửi email nhắc lịch theo danh sách và mẫu do nền tảng quyết định | Dịch vụ email có thể là processor | Gửi theo chỉ dẫn; không dùng địa chỉ cho tiếp thị riêng | Dịch vụ có phân tích/mục đích riêng hay không, bên xử lý phụ nào tham gia |
| Dịch vụ email thuê hạ tầng lưu queue để vận hành thông báo | Hạ tầng có thể là subprocessor đối với phần việc đó | Thực hiện một công đoạn thay mặt bên xử lý | Phê duyệt, hợp đồng, địa điểm lưu, quyền truy cập |
| Nền tảng tích hợp dịch vụ thanh toán có các nghĩa vụ phòng chống gian lận/quản lý giao dịch riêng | Dịch vụ thanh toán có thể là controller độc lập cho một số xử lý | Tự xác định một số mục đích theo nghĩa vụ hoặc hoạt động riêng | Tách hoạt động thanh toán/đối soát/chống gian lận, dữ liệu nào chia sẻ |
| Hai doanh nghiệp chia sẻ nền tảng phân tích và cùng quyết định thu sự kiện người dùng để xây phân khúc chung | Có thể đồng kiểm soát đối với việc thu/phân tích chung | Quyết định chung cả mục đích và phương thức phân tích | Tài liệu quyết định, vai trò từng bên, phạm vi dữ liệu, sự minh bạch |

**Các nhãn trong bảng là giả định phân tích**, không phải kết luận pháp lý chỉ từ một câu mô tả. Một nhà cung cấp nền tảng có thể đồng thời là processor cho dữ liệu học tập của khách hàng và controller độc lập cho quản trị tài khoản, an ninh hoặc dữ liệu hoạt động riêng, tùy cách hệ thống thực tế vận hành và quy định áp dụng.

## 6. Cách nhận diện vai trò theo từng hoạt động

Một bảng phân loại nên tách rõ **mục đích**, **quyết định thiết yếu** và **đường đi dữ liệu**.

```mermaid
flowchart TD
    A["Chọn một hoạt động xử lý cụ thể"] --> B["Ai quyết định mục đích và phương thức thiết yếu?"]
    B --> C{"Có ít nhất hai bên cùng quyết định?"}
    C -->|"Có, đối với cùng hoạt động"| D["Đánh giá đồng kiểm soát và giới hạn phạm vi"]
    C -->|"Không"| E{"Một bên chỉ xử lý theo chỉ dẫn bên kia?"}
    E -->|"Có"| F["Đánh giá controller - processor - subprocessor"]
    E -->|"Không"| G["Đánh giá các controller độc lập / vai trò khác"]
    D --> H["Phân bổ trách nhiệm và thiết kế kiểm soát"]
    F --> H
    G --> H
    H --> I["Đối chiếu thực tế, hợp đồng, luật áp dụng và kiểm thử"]
```

Quy trình thực hiện:

1. **Khoanh đúng hoạt động:** ví dụ “gửi danh sách kết quả của khóa A cho hai đơn vị cùng cấp chứng chỉ”.
2. **Liệt kê các bên:** bộ phận sản phẩm, tổ chức khách hàng, đối tác liên kết, nhà cung cấp phân tích, nhà cung cấp hạ tầng; ghi rõ chủ thể dữ liệu là ai.
3. **Ghi mục đích từng bên:** mục đích chung hay mỗi bên có mục đích riêng? Có hoạt động nào ngoài phạm vi dịch vụ không?
4. **Ghi quyền quyết định:** ai chọn loại dữ liệu, đối tượng được xử lý, nơi nhận, cách sử dụng và thời hạn?
5. **Đối chiếu hành vi thực tế:** sự kiện được gửi đi đâu, log ở đâu, bên nào có thể tự sửa schema hoặc xuất dữ liệu?
6. **Gắn vai trò theo giai đoạn:** thu thập, sử dụng, phân tích, chuyển giao, lưu giữ, xóa; tránh nhãn áp dụng vô điều kiện.
7. **Xác nhận và lưu bằng chứng:** tài liệu phân công, thông báo, thỏa thuận, sơ đồ luồng, ma trận quyền và người duyệt.

Bảng dùng trong workshop:

| Hoạt động | Chủ thể | Mục đích / dữ liệu | Ai quyết định mục đích và phương thức thiết yếu? | Bên nhận / xử lý | Vai trò sơ bộ |
| --- | --- | --- | --- | --- | --- |
| Ghi danh khóa chung | Học viên | Tạo hồ sơ tham gia; tên, email, khóa | Trường A và đối tác B cùng quyết định quy trình | Nền tảng, đơn vị gửi email | A/B có thể đồng kiểm soát; nền tảng xử lý theo nhiệm vụ được giao nếu đúng thực tế |
| Quản lý bài tập | Học viên | Nộp bài, chấm điểm | Trường A quyết định nội dung và chính sách chấm | Nền tảng cung cấp phần mềm | A kiểm soát; nền tảng có thể xử lý |
| Gửi chiến dịch của B | Người đăng ký | Giới thiệu chương trình B | B tự quyết định chiến dịch của mình | Công cụ tiếp thị B thuê | B kiểm soát độc lập đối với chiến dịch |
| An ninh tài khoản nền tảng | Người dùng | Ngăn đăng nhập trái phép; dữ liệu sự kiện cần thiết | Nền tảng quyết định cơ chế và mục đích vận hành riêng nếu có | Dịch vụ giám sát | Cần đánh giá vai trò độc lập cho hoạt động này |

**Thời điểm quan trọng:** cập nhật bảng khi thêm mục đích, nguồn dữ liệu, trường API, bên nhận mới hoặc thay đổi quyền quyết định. Một bảng vai trò cũ không chứng minh được phân loại hiện tại.

## 7. Thỏa thuận và phân công giữa các bên

Khi các bên cùng kiểm soát một hoạt động, cần làm rõ **ai thực hiện công việc nào, bằng cơ chế nào và chủ thể dữ liệu có thể tìm thông tin ở đâu**. Với GDPR, Điều 26 quy định các đồng kiểm soát phải xác định trách nhiệm tương ứng một cách minh bạch, nhất là về quyền chủ thể và nghĩa vụ cung cấp thông tin; bản chất của thỏa thuận phải được cung cấp cho chủ thể theo quy định, và chủ thể có thể thực hiện quyền đối với từng bên bất kể phân bổ nội bộ.

Trong khuôn khổ khác, tên thỏa thuận, hình thức và nghĩa vụ có thể khác. Dù vậy, bảng phân công rõ ràng vẫn hữu ích cho vận hành.

### 7.1. Những nội dung nên làm rõ

- Hoạt động và phạm vi dữ liệu thuộc thỏa thuận; **mục đích chung và giới hạn** của từng giai đoạn.
- Vai trò và quyền quyết định của từng bên, kể cả hoạt động xử lý độc lập ngoài phạm vi chung.
- Cách xác định căn cứ xử lý phù hợp; nội dung thông báo, vị trí hiển thị và đầu mối liên hệ.
- Cơ chế thực hiện quyền của chủ thể: tiếp nhận, xác minh, chuyển yêu cầu, hạn xử lý và phản hồi.
- Quyền truy cập, kiểm soát dữ liệu, chứng cứ truy vết, kiểm toán và thời hạn lưu giữ.
- Phạm vi chia sẻ với bên thứ ba; điều kiện sử dụng processor/subprocessor và chuyển dữ liệu.
- Cơ chế phối hợp khi có sự cố, đánh giá tác động, thay đổi mục đích hoặc chấm dứt quan hệ.
- Nguyên tắc chịu trách nhiệm nội bộ, giải quyết bất đồng, người có quyền quyết định cuối cùng khi phát sinh thay đổi.

Thỏa thuận **không thay thế** việc thực hiện nghĩa vụ và quyền theo luật. Phân công “bên A nhận mọi yêu cầu” không cho phép bên B bỏ qua yêu cầu hợp lệ mà người dùng gửi trực tiếp cho B nếu pháp luật vẫn cho phép người dùng thực hiện quyền đối với B.

### 7.2. Ma trận phân công trách nhiệm minh họa

Ví dụ cho hai đối tác **A và B** cùng tổ chức chương trình chứng nhận, với đơn vị nền tảng **P** xử lý dữ liệu theo chỉ dẫn trong phạm vi này:

| Hạng mục | Đối tác A | Đối tác B | Nền tảng P | Điểm đối soát |
| --- | --- | --- | --- | --- |
| Chốt mục đích và danh mục dữ liệu cho chứng nhận chung | Đồng quyết định | Đồng quyết định | Tư vấn kỹ thuật | Biên bản và data catalog |
| Soạn và công bố thông báo chung | Chủ trì bản tiếng Việt | Rà soát/chấp thuận nội dung áp dụng | Hiển thị ở điểm thu thập | Phiên bản thông báo và kiểm thử UX |
| Tiếp nhận yêu cầu chủ thể | Đầu mối điều phối | Có kênh tiếp nhận và chuyển yêu cầu | Hỗ trợ kỹ thuật theo chỉ dẫn | Ticket, SLA nội bộ và kiểm tra phản hồi |
| Xác minh danh tính/phạm vi yêu cầu | Phụ trách theo quy trình chung | Phối hợp xác minh khi liên quan | Không tự ý tiết lộ dữ liệu | Nhật ký xác minh tối thiểu |
| Phân quyền người chấm | Xác định quy tắc nghiệp vụ | Phê duyệt nhóm thuộc B | Cưỡng chế quyền ở API | Ma trận quyền và test truy cập |
| Lưu giữ và xóa | Chốt chính sách chung | Đồng phê duyệt ngoại lệ hợp lệ | Thực thi, báo lỗi, cung cấp bằng chứng | Báo cáo job và đối soát các bản sao |
| Sự cố rò rỉ dữ liệu | Điều phối đánh giá phạm vi chung | Phối hợp xác định tác động và nghĩa vụ | Phát hiện, ngăn chặn, báo theo thỏa thuận | Hồ sơ xử lý sự cố |
| Thay đổi mục đích/sự kiện dữ liệu | Đề xuất và đánh giá | Đồng phê duyệt trong phạm vi chung | Không triển khai vượt phạm vi chỉ dẫn | Quyết định change review |

Bảng này là **ví dụ vận hành**, không xác lập thay các nghĩa vụ pháp lý của các bên. Phân chia phải điều chỉnh theo người kiểm soát thực tế, hợp đồng và nơi pháp luật áp dụng. Một nhiệm vụ có “đầu mối” vẫn cần các bên khác phối hợp đúng trách nhiệm.

### 7.3. Quan hệ controller – processor và processor – subprocessor

Nếu một bên chỉ xử lý thay mặt bên kiểm soát, thỏa thuận xử lý dữ liệu thường cần nêu hoạt động xử lý, loại dữ liệu và chủ thể, mục đích, thời hạn, chỉ dẫn, bảo mật, phân quyền, nhà thầu phụ, hỗ trợ thực hiện quyền, sự cố, kiểm toán và xử lý khi kết thúc dịch vụ. Trong mô hình GDPR, Điều 28 đưa ra các yêu cầu cụ thể cho quan hệ controller/processor và việc dùng subprocessor.

Không coi một thỏa thuận “không tiết lộ thông tin” (NDA) là đủ để thay thế các cơ chế quản trị xử lý dữ liệu. Cũng không tự động xem mọi subprocessor là bên nhận được tự do dùng dữ liệu cho mục đích riêng.

## 8. Bản đồ luồng dữ liệu nhiều bên

Khi một luồng có nhiều tổ chức, cần thể hiện rõ **dữ liệu nào đi qua ranh giới nào**, mục đích, bên quyết định và cơ chế xóa/thu hồi tương ứng.

```mermaid
flowchart LR
    S["Chủ thể: học viên"] --> F["Biểu mẫu đăng ký chung"]
    A["Đối tác A: đồng kiểm soát"] -. "Cùng quyết định mục đích" .-> F
    B["Đối tác B: đồng kiểm soát"] -. "Cùng quyết định mục đích" .-> F
    F --> API["Nền tảng P: API theo chỉ dẫn"]
    API --> DB[("Kho ghi danh chung")]
    DB --> CA["Nhân sự A được phân quyền"]
    DB --> CB["Nhân sự B được phân quyền"]
    API --> E["Dịch vụ email: xử lý theo hợp đồng"]
    E --> SP["Hạ tầng gửi thư: xử lý phụ nếu có"]
    DB --> DEL["Quy trình lưu giữ, xóa và đối soát"]
    E --> DEL
```

Đây chỉ là **một cấu hình giả định**. Nếu P tự xử lý dữ liệu vì mục đích độc lập, cần thêm một hoạt động và vai trò tương ứng. Không nên cố ép nhiều mục đích vào một đường luồng duy nhất.

Mỗi đường truyền tối thiểu nên ghi:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Nguồn → đích | Bản ghi đi từ hệ thống/tổ chức nào đến đâu? |
| Trường dữ liệu | Tên, email, mã học viên, kết quả, ID thiết bị hay dữ liệu nào? |
| Mục đích | Việc truyền trường đó có cần thiết cho hoạt động được xác định không? |
| Quyền quyết định | Ai phê duyệt truyền, ai chỉ thực hiện? |
| Phạm vi truy cập | Ai được đọc, sửa, xuất hoặc kết hợp với nguồn khác? |
| Lưu giữ | Bên nhận giữ bao lâu; có bản sao ở log, queue, backup không? |
| Yêu cầu chủ thể | Khi có yêu cầu phù hợp, bên nào tìm và xử lý bản ghi? |
| Bằng chứng | Đặc tả API/event, hợp đồng, log tối thiểu, test quyền, báo cáo xóa |

Một dữ liệu được chia sẻ an toàn qua TLS vẫn có thể bị sử dụng sai mục đích nếu người nhận tự kết hợp và tái sử dụng ngoài phạm vi đã được đánh giá.

## 9. Thông báo minh bạch khi có nhiều bên

Một trong những nguyên nhân phổ biến gây hiểu nhầm là người dùng thấy **một biểu mẫu duy nhất** nhưng dữ liệu lại được nhiều tổ chức xử lý.

Thông báo ở điểm thu thập nên giúp người dùng hiểu, theo quy định áp dụng:

1. **Những tổ chức nào** tham gia quyết định/tiếp nhận dữ liệu, với vai trò và phạm vi tương ứng.
2. **Mục đích của hoạt động chung**; đâu là mục đích riêng nếu có.
3. **Loại dữ liệu cần thiết** và vì sao cần từng nhóm trường.
4. **Bên nhận hoặc nhóm bên nhận** và các chuyển giao liên quan.
5. **Căn cứ xử lý** và cách người dùng thực hiện lựa chọn hoặc yêu cầu phù hợp.
6. **Thời hạn lưu giữ** hoặc tiêu chí xác định thời hạn ở từng phạm vi.
7. **Kênh liên hệ và thực hiện quyền**, gồm cách yêu cầu được chuyển giữa các bên.
8. Thông tin bổ sung theo quy định cụ thể, chẳng hạn về chuyển dữ liệu, quyết định tự động hoặc khiếu nại nếu áp dụng.

Ví dụ mô tả ngắn trong giao diện, cần điều chỉnh để phản ánh thực tế:

> “Thông tin đăng ký của bạn được đối tác A và đối tác B sử dụng để quản lý chương trình chứng nhận chung. Nền tảng P hỗ trợ lưu trữ và vận hành theo phạm vi được giao. Bạn có thể xem thông tin chi tiết về dữ liệu, thời hạn lưu và cách liên hệ tại [thông tin quyền riêng tư].”

**Không dùng mẫu này nguyên xi** nếu P còn sử dụng dữ liệu cho mục đích tự quyết, nếu A/B không thực sự đồng kiểm soát hoặc nếu có bên nhận khác cần được nêu. Một lời thông báo đơn giản nhưng sai vai trò có thể tạo kỳ vọng sai và làm chậm việc xử lý yêu cầu.

### 9.1. Dữ liệu dùng cho hai mục đích khác nhau

Nếu A và B cùng tổ chức khóa học nhưng B muốn thêm thông tin học viên vào chiến dịch tiếp thị riêng:

- Mục đích tiếp thị cần được phân tích tách biệt với mục đích chứng nhận chung.
- Phải xem xét căn cứ xử lý, sự minh bạch, lựa chọn phù hợp và quyền chủ thể.
- Hợp đồng hợp tác học tập không tự động cho phép mở rộng sang tiếp thị.
- Kỹ thuật cần giới hạn luồng xuất và quyền xem tương ứng.

Thông báo minh bạch phải mô tả **mục đích thực tế**, không thể dùng từ chung như “nâng cao dịch vụ” để bao trùm mọi hành vi sử dụng về sau.

## 10. Quyền của chủ thể dữ liệu: tiếp nhận một nơi, phối hợp nhiều nơi

Người dùng không nên phải hiểu toàn bộ sơ đồ hệ thống mới biết gửi yêu cầu truy cập, chỉnh sửa, xóa hoặc các yêu cầu khác thuộc phạm vi quyền của họ. Nên có **đầu mối rõ ràng** và quy trình chuyển yêu cầu đến đúng bên có trách nhiệm.

Tuy nhiên, các quyền và ngoại lệ phụ thuộc loại dữ liệu, mục đích, nghĩa vụ lưu trữ và pháp luật áp dụng. Không hứa “xóa tất cả ngay lập tức” nếu quy định cho phép hoặc yêu cầu giữ lại một số hồ sơ.

```mermaid
flowchart TD
    R["Nhận yêu cầu từ chủ thể"] --> V["Xác minh danh tính và phạm vi với mức dữ liệu tối thiểu"]
    V --> T["Xác định hoạt động, bên kiểm soát và kho dữ liệu liên quan"]
    T --> C{"Yêu cầu thuộc phạm vi chung hay riêng?"}
    C -->|"Chung"| J["Đầu mối phối hợp các đồng kiểm soát và processor"]
    C -->|"Riêng"| I["Chuyển tới controller chịu trách nhiệm hoạt động đó"]
    J --> E["Đánh giá điều kiện, ngoại lệ và thực hiện phù hợp"]
    I --> E
    E --> Q["Đối soát các hệ thống, bản sao và bên nhận"]
    Q --> F["Phản hồi chủ thể, lưu chứng cứ tối thiểu và đóng yêu cầu"]
```

### 10.1. Quy trình xử lý cần định nghĩa cụ thể

| Bước | Câu hỏi cần có lời đáp |
| --- | --- |
| Tiếp nhận | Người dùng gửi yêu cầu tới A, B hay P? Có chuyển tiếp an toàn không? |
| Xác minh | Cần xác minh ở mức nào để tránh tiết lộ dữ liệu cho người không có quyền? |
| Phân loại | Yêu cầu liên quan hoạt động chung, hoạt động riêng hay cả hai? |
| Phân trách nhiệm | Ai đưa ra quyết định nghiệp vụ, ai thao tác kỹ thuật, ai phản hồi? |
| Thời hạn | Mốc tiếp nhận nào được tính; thời hạn theo luật áp dụng là gì; cơ chế cảnh báo trễ? |
| Thực thi | Những kho dữ liệu và đối tác nào phải được xử lý; ngoại lệ được quản lý thế nào? |
| Kiểm chứng | Làm sao biết việc sửa/xóa/hạn chế thực sự được thực hiện? |
| Phản hồi | Chủ thể nhận kết quả, lý do hạn chế và kênh tiếp tục làm việc ra sao? |

**Điểm quan trọng:** Phân công đầu mối là cách tổ chức công việc nội bộ. Trong mô hình GDPR, cơ chế Điều 26 không loại bỏ khả năng chủ thể thực hiện quyền đối với từng đồng kiểm soát. Cần thiết kế tiếp nhận và chuyển tiếp tương ứng, không từ chối máy móc rằng “hãy chỉ gửi cho đối tác bên kia”.

### 10.2. Ví dụ một yêu cầu xóa

Học viên đề nghị xóa hồ sơ sau khóa học. A tiếp nhận yêu cầu. Việc xử lý có thể bao gồm:

1. Xác minh phù hợp và xác định những hồ sơ nào thuộc người yêu cầu.
2. Tra cứu thỏa thuận vai trò để biết dữ liệu đăng ký chung, bài làm, chứng chỉ, email nhắc lịch, log và dữ liệu do từng bên dùng riêng.
3. A và B xác định điều kiện xử lý, những dữ liệu có nghĩa vụ lưu giữ hợp lệ, thời hạn liên quan và kết quả cần thông báo.
4. P thực hiện thao tác theo chỉ dẫn: đánh dấu hạn chế, xóa/cập nhật các kho có liên quan, xử lý hàng đợi và đối soát index, cache, bản xuất.
5. Các bên nhận hoặc processor liên quan được thông báo/điều phối theo phạm vi nghĩa vụ.
6. A tổng hợp kết quả, ngoại lệ hợp lệ và gửi phản hồi; lưu bằng chứng tối thiểu cần thiết về việc đã xử lý.

Không nên xóa dữ liệu chung một cách đơn phương khi chưa xác định tác động tới quyền và nghĩa vụ của các bên; cũng không được dùng sự bất đồng giữa các bên để bỏ mặc yêu cầu hợp lệ.

## 11. Kiểm soát kỹ thuật để ràng buộc mục đích và bên nhận

Hợp đồng và thông báo chỉ hữu ích khi luồng dữ liệu tuân thủ chúng. Nên triển khai:

- **Phân vùng dữ liệu theo tổ chức/tenant và mục đích:** dùng khóa phân vùng, quyền cấp bản ghi và chính sách truy vấn tương ứng; tránh một tenant đọc dữ liệu tenant khác.
- **Hợp đồng API/event tối thiểu:** trường dữ liệu được gửi phải nằm trong danh sách cho phép cho đúng người nhận và mục đích.
- **Phân quyền theo hành động và tài nguyên:** quyền đọc điểm khác quyền xuất danh sách email hoặc chuyển sang nền tảng tiếp thị.
- **Nhật ký kiểm toán có kiểm soát:** ghi ai thực hiện chia sẻ, với bên nhận, mục đích và thời điểm; tránh ghi nguyên dữ liệu cá nhân hoặc khóa bí mật.
- **Cơ chế hết hạn và xóa theo phạm vi:** phân biệt dữ liệu chung với dữ liệu xử lý riêng của mỗi bên; có cách quản lý bản sao và nghĩa vụ giữ lại.
- **Quy trình phê duyệt thay đổi:** không tự động thêm trường vào event hoặc gửi sang bên nhận mới chỉ vì hệ thống có kết nối sẵn.
- **Thu hồi/giới hạn truy cập:** khóa token, giới hạn quyền dịch vụ và ngừng luồng chia sẻ khi thỏa thuận hết hiệu lực hoặc thay đổi phạm vi.

### 11.1. Ví dụ: không cho chia sẻ trường ngoài phạm vi đã duyệt

TypeScript dưới đây minh họa một kiểm soát tại backend. Hệ thống có danh sách quan hệ chia sẻ đã được phê duyệt theo **bên gửi, bên nhận, mục đích và trường dữ liệu**.

```ts
type Purpose = "joint_course_delivery" | "support" | "marketing";
type DataField = "studentId" | "courseId" | "email" | "progress";

type SharePolicy = {
  sourceOrgId: string;
  recipientOrgId: string;
  purpose: Purpose;
  allowedFields: readonly DataField[];
  active: boolean;
};

type ShareRequest = {
  sourceOrgId: string;
  recipientOrgId: string;
  purpose: Purpose;
  fields: DataField[];
};

type Actor = {
  orgId: string;
  permittedActions: ReadonlySet<string>;
};

function assertShareAuthorized(
  actor: Actor,
  request: ShareRequest,
  policies: SharePolicy[],
): void {
  if (
    actor.orgId !== request.sourceOrgId ||
    !actor.permittedActions.has("export_personal_data")
  ) {
    throw new Error("Forbidden");
  }

  const matchingPolicy = policies.find(
    (p) =>
      p.active &&
      p.sourceOrgId === request.sourceOrgId &&
      p.recipientOrgId === request.recipientOrgId &&
      p.purpose === request.purpose,
  );

  if (
    !matchingPolicy ||
    !request.fields.every((field) =>
      matchingPolicy.allowedFields.includes(field),
    )
  ) {
    throw new Error("Share not permitted by policy");
  }
}
```

Đây là **ví dụ minh họa điều kiện kiểm soát**, không phải hệ thống ủy quyền hoàn chỉnh. Trước khi truy vấn và truyền dữ liệu thật, ứng dụng còn cần xác thực danh tính; kiểm tra quyền trên **từng bản ghi và chủ thể**; đánh giá căn cứ xử lý, hạn lưu, giới hạn chuyển dữ liệu và thỏa thuận; khóa chính sách theo phiên bản; ngăn *race condition*; kiểm soát kênh truyền; xử lý yêu cầu chủ thể và ghi nhận sự kiện kiểm toán phù hợp.

Đặc biệt, việc `SharePolicy` tồn tại **không tự chứng minh** hoạt động chia sẻ được phép theo pháp luật. Chính sách kỹ thuật là kết quả được chuyển hóa từ quyết định hợp lệ, không thể tự tạo ra căn cứ xử lý.

### 11.2. Kiểm thử luồng nhiều bên

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Nhân viên A đọc kết quả riêng mà chỉ nhân viên B được phép xem | Backend từ chối, không rò rỉ qua API hoặc log |
| API gửi email cho đối tác chỉ được nhận mã lớp và trạng thái | Contract test thất bại; trường `email` không đi ra |
| Thay `recipientOrgId` trong yêu cầu để trỏ sang tổ chức khác | Bị từ chối nếu không có quyền và chính sách phù hợp |
| Bên xử lý gửi event tới subprocessor chưa được phép | Luồng bị chặn hoặc không được triển khai; có cảnh báo/thẩm định |
| Chủ thể yêu cầu truy cập dữ liệu chung, nhưng hồ sơ nằm ở hai kho | Điều phối đúng hai bên, hợp nhất phản hồi có kiểm soát |
| Hết hợp đồng nhưng token chia sẻ còn hiệu lực | Token bị vô hiệu hóa; không còn quyền truy cập ngoài phạm vi |
| Job xóa ở kho chính thành công nhưng bản sao ở analytics còn dữ liệu | Báo lỗi đối soát, còn hạng mục xử lý, không báo xóa hoàn tất sai sự thật |
| Đối tác thêm mục đích `marketing` vào job hiện hành | Chặn đến khi có đánh giá và cơ chế cho phép tương ứng |

## 12. Chia sẻ dữ liệu, bên xử lý phụ và chuyển giao

### 12.1. Chia sẻ giữa hai bên kiểm soát độc lập

Trong quan hệ hai controller độc lập, bên gửi cần xem xét **mục đích và căn cứ của việc chia sẻ**, giới hạn trường, yêu cầu thông báo và các điều kiện áp dụng. Bên nhận cũng phải đánh giá **mục đích và căn cứ cho việc sử dụng của mình**.

Không thể mặc định trách nhiệm của bên nhận biến mất chỉ vì bên gửi đã có một biểu mẫu đồng ý hoặc một chính sách quyền riêng tư. Cũng không nên sao chép toàn bộ hồ sơ khi bên nhận chỉ cần mã xác nhận trạng thái tham gia.

### 12.2. Bên xử lý phụ

Một processor có thể dùng subprocessor để gửi email, lưu hạ tầng hoặc giám sát. Điều đó thường cần:

- Thẩm định năng lực, biện pháp bảo vệ và phạm vi cần xử lý.
- Cơ chế chấp thuận/phê duyệt theo hợp đồng và quy định áp dụng.
- Điều khoản ràng buộc nghĩa vụ, bảo mật, thời hạn và hỗ trợ quyền chủ thể tương ứng.
- Danh sách subprocessor, địa điểm xử lý và thay đổi có thể ảnh hưởng đến rủi ro.
- Quy trình ứng phó sự cố, chấm dứt dịch vụ, hoàn trả hoặc xóa dữ liệu.
- Chứng cứ kiểm tra thay vì chỉ dựa vào tuyên bố “nhà cung cấp đạt chuẩn”.

Subprocessor không vì được thuê mà có quyền dùng dữ liệu cho phát triển sản phẩm, quảng cáo hoặc lập hồ sơ của chính họ.

### 12.3. Dữ liệu qua biên giới và nhiều khu vực pháp lý

Một luồng có thể đi qua nhiều quốc gia, nhà cung cấp và cơ chế pháp lý. Cần ghi rõ địa điểm xử lý, bên chuyển và nhận dữ liệu, các chủ thể bị ảnh hưởng, biện pháp bảo vệ, hạn chế mục đích và quy trình phản hồi. Yêu cầu chuyển dữ liệu xuyên biên giới có thể bổ sung nghĩa vụ cụ thể khác nhau tùy nơi áp dụng.

**Không đồng nhất** nơi đặt máy chủ với toàn bộ địa điểm xử lý: nhân viên hỗ trợ từ xa, log trong dịch vụ thứ ba hoặc bản sao lưu tại khu vực khác cũng có thể làm phát sinh luồng cần đánh giá.

## 13. Lưu giữ, xóa dữ liệu và kết thúc quan hệ hợp tác

Các bên thường gặp vướng mắc khi kết thúc hợp đồng: ai được giữ dữ liệu chứng nhận, ai xóa bản sao phân tích, còn bản ghi trong hệ thống gửi email hay sao lưu không?

Cần lên kế hoạch từ đầu:

1. **Phân loại bộ dữ liệu:** dữ liệu của hoạt động chung, dữ liệu phục vụ riêng từng bên và dữ liệu do processor tạo ra trong phạm vi xử lý.
2. **Xác định quy tắc lưu giữ:** theo mục đích, nghĩa vụ và căn cứ áp dụng; tránh một mốc “giữ mãi” cho mọi hệ thống.
3. **Ghi rõ điểm có bản sao:** kho chính, hệ thống học, analytics, log, backup, export, công cụ hỗ trợ, queue và bên nhận.
4. **Quy định hành động khi kết thúc:** ngừng thu thập/chia sẻ, thu hồi quyền, trả lại/xóa/giới hạn xử lý theo chỉ dẫn và nghĩa vụ.
5. **Đối soát ngoại lệ hợp lệ:** hồ sơ có nghĩa vụ lưu, khiếu nại đang xử lý hoặc các trường hợp khác phải được xem xét có giới hạn.
6. **Theo dõi kết quả:** ai chạy job, ai xác nhận, ai xử lý thất bại, bao giờ kiểm tra lại.
7. **Bảo vệ bằng chứng:** lưu kết quả công việc ở mức tối thiểu, có thời hạn và quyền truy cập phù hợp.

Ví dụ: A và B ngừng đồng tổ chức khóa học. Nền tảng P không nên tự động đưa toàn bộ dữ liệu chung vào tài khoản riêng của B hoặc xóa mọi dữ liệu ngay mà chưa có quyết định hợp lệ. Cần tách những bản ghi nào thuộc chương trình chung, nghĩa vụ chứng nhận cần lưu của từng bên, các bản sao tại P và các chỉ dẫn xử lý khi chấm dứt.

**Quản trị vòng đời** là yêu cầu liên tục; một bản ghi được xóa khỏi giao diện không đồng nghĩa mọi bản sao hoặc việc sử dụng bởi bên nhận đã chấm dứt.

## 14. Phối hợp sự cố và đánh giá tác động quyền riêng tư

### 14.1. Sự cố trong một hệ thống có thể ảnh hưởng nhiều bên

Giả sử nền tảng P phát hiện API xuất danh sách học viên cho sai tổ chức. Việc phản ứng phải bao gồm cả an toàn thông tin và nghĩa vụ quyền riêng tư:

1. **Ngăn chặn:** vô hiệu hóa token, endpoint hoặc luồng xuất gây lỗi; bảo toàn chứng cứ phù hợp.
2. **Đánh giá phạm vi:** những dữ liệu nào, của ai, giai đoạn nào, bên nhận nào và bản sao nào có khả năng bị ảnh hưởng?
3. **Xác định vai trò:** P cần báo cho bên kiểm soát nào; A/B có phải phối hợp đánh giá và thông báo theo nghĩa vụ của họ không?
4. **Phối hợp xử lý:** yêu cầu bên nhận hạn chế sử dụng, xóa/hoàn trả khi phù hợp; sửa phân quyền và luồng dữ liệu.
5. **Xem xét nghĩa vụ thông báo:** cơ quan, chủ thể và các bên liên quan theo quy định và mức độ ảnh hưởng; thời hạn phụ thuộc nơi áp dụng.
6. **Rút kinh nghiệm:** bổ sung kiểm thử phân vùng, review API/event, hợp đồng và kế hoạch khắc phục.

Không nên mặc định bên phát hiện sự cố là bên duy nhất chịu mọi trách nhiệm; cũng không nên chờ tất cả các bên đồng thuận về mọi chi tiết rồi mới ngăn chặn sự cố đang diễn ra.

### 14.2. Khi nào cần đánh giá tác động?

Một hoạt động phối hợp nhiều bên dễ làm tăng rủi ro do dữ liệu di chuyển, ghép nối và mở rộng quyền truy cập. Cần xem xét **đánh giá tác động quyền riêng tư** (*Privacy Impact Assessment*, PIA) hoặc quy trình tương ứng theo pháp luật áp dụng, nhất là khi:

- Hai bên định kết hợp hồ sơ người dùng từ nhiều nguồn để lập chân dung hoặc chấm điểm.
- Hoạt động bao gồm dữ liệu nhạy cảm, giám sát hành vi, định vị chi tiết hoặc số lượng lớn chủ thể.
- Thêm bên nhận mới, thay đổi mục đích, triển khai quyết định tự động có tác động đáng kể.
- Cần chuyển dữ liệu qua nhiều khu vực pháp lý hoặc có chuỗi subprocessor phức tạp.
- Người dùng khó nhận biết ai đang quyết định việc xử lý hoặc khó thực hiện quyền.

PIA nên chỉ ra: hoạt động, mục đích, bên tham gia và vai trò, luồng và mức độ cần thiết của dữ liệu, khả năng liên kết/tái định danh, rủi ro đối với chủ thể, biện pháp bảo vệ, rủi ro còn lại, người phê duyệt và thời điểm đánh giá lại. Không biến PIA thành một ô checkbox chỉ ký sau khi sản phẩm đã thu thập dữ liệu.

## 15. Tình huống xuyên suốt: chương trình chứng nhận chung A–B trên nền tảng P

**Bối cảnh:** Trường A và doanh nghiệp B đồng tổ chức khóa đào tạo. Họ cùng quyết định mục tiêu cấp chứng nhận, dữ liệu ghi danh, cách tính kết quả và tiêu chí nhận chứng chỉ. Nền tảng P cung cấp biểu mẫu, kho học viên và API tính điểm theo chỉ dẫn. P thuê dịch vụ E gửi nhắc lịch. Sau đó B đề xuất dùng thông tin liên hệ của người học để mời họ tham gia tuyển dụng.

### 15.1. Phân tách hoạt động

| Hoạt động | Ai quyết định? | Phân loại sơ bộ | Ranh giới cần bảo vệ |
| --- | --- | --- | --- |
| Ghi danh và chứng nhận chung | A và B cùng xác định mục đích và phương thức thiết yếu | A/B có thể đồng kiểm soát | Chỉ thu dữ liệu cần thiết; thông báo vai trò chung |
| Lưu trữ/đánh giá kết quả theo chỉ dẫn | A/B quyết định, P thực thi | P có thể là processor trong phạm vi này | P không tái sử dụng dữ liệu ngoài chỉ dẫn |
| Gửi thông báo học tập | A/B xác định nhu cầu; P điều phối; E gửi | E có thể là processor/subprocessor tùy chuỗi hợp đồng thực tế | Chỉ gửi dữ liệu tối thiểu; kiểm soát nhà cung cấp |
| Phân tích an ninh nền tảng phục vụ mục đích riêng | P tự quyết định nếu đúng thực tế | Cần đánh giá P là controller độc lập cho hoạt động riêng | Tách dữ liệu và thông báo/phạm vi nếu áp dụng |
| Mời học viên ứng tuyển tại B | B tự quyết định mục đích tuyển dụng | B có thể là controller độc lập cho hoạt động này | Không tự động dùng dữ liệu học tập chung cho mục đích mới |

### 15.2. Lỗi thiết kế dễ xuất hiện

- Form ghi danh chỉ hiển thị logo của A, không giải thích vai trò thực tế của B.
- API của P trả toàn bộ hồ sơ học viên cho mọi token của tổ chức B dù token chỉ cần xem tỷ lệ hoàn thành.
- Dịch vụ E được gửi cả điểm bài thi mặc dù chỉ cần email, tiêu đề và thời gian nhắc.
- Hệ thống phân tích mặc định sao chép dữ liệu cá nhân để “phân tích sau”.
- B được xuất danh sách email để tuyển dụng qua nút xuất CSV có sẵn mà không có kiểm soát mục đích riêng.
- Khi một học viên yêu cầu sửa thông tin, A cập nhật kho chính nhưng bản sao chứng chỉ ở B không được đối soát.
- Hết hợp đồng, token của B và các bản export vẫn có thể truy cập.

### 15.3. Phương án triển khai có thể kiểm chứng

| Quy tắc | Thiết kế | Bằng chứng |
| --- | --- | --- |
| Xác định rõ giai đoạn đồng kiểm soát | A/B ghi mục đích, quyết định chung và phạm vi dữ liệu | Bản đồ hoạt động, biên bản quyết định |
| Minh bạch tại điểm thu | Form hiển thị thông báo phù hợp và đầu mối quyền của chủ thể | Kiểm thử UX, phiên bản nội dung |
| Thu thập tối thiểu | API allowlist trường cần cho đăng ký/chứng nhận | Schema, test trường dư |
| Giới hạn dữ liệu sang E | Payload email chỉ có định danh gửi/địa chỉ, mẫu và thời gian cần thiết | Contract test, cấu hình tích hợp |
| Tách mục đích tuyển dụng | Luồng riêng tại B, kiểm tra căn cứ xử lý và lựa chọn/thông báo cần thiết | Hồ sơ review mục đích, test quyền xuất |
| Thực hiện quyền xuyên hệ thống | Ticket có routing A/B/P, kiểm tra bản sao và ngoại lệ | SLA nội bộ, kết quả đối soát |
| Kết thúc hợp tác an toàn | Thu hồi token, xử lý dữ liệu và bản sao theo quyết định hợp lệ | Kết quả job và kiểm thử quyền sau thu hồi |

**Câu hỏi phân tích:** Nếu B không trực tiếp vận hành hệ thống P và không xem được log P, liệu B có thể là đồng kiểm soát đối với ghi danh chung không? Có thể, nếu B thực sự cùng quyết định mục đích và phương thức thiết yếu. Ngược lại, việc B xem được điểm của học viên không tự chứng minh B là đồng kiểm soát mọi hoạt động mà P thực hiện.

## 16. Các phản mẫu thường gặp

| Phản mẫu | Vấn đề | Cách khắc phục |
| --- | --- | --- |
| “Hợp đồng gọi P là processor, nên mọi hoạt động của P đều chỉ là xử lý thay mặt” | Bỏ qua mục đích P tự quyết định nếu có | Phân loại theo hoạt động và kiểm tra hệ thống thực tế |
| “Đã cùng làm dự án thì chắc chắn đồng kiểm soát” | Đồng dự án không đồng nghĩa cùng quyết định mục đích/phương thức | Kiểm tra quyết định thiết yếu và phạm vi chung |
| “A là đầu mối quyền chủ thể, B không cần tiếp nhận” | Có thể bỏ qua quyền gửi yêu cầu tới từng bên theo luật áp dụng | Thiết kế cơ chế phối hợp, xử lý yêu cầu trực tiếp |
| “Một bên nhận dữ liệu chỉ là đối tác nên có thể dùng lại” | Chia sẻ không xóa yêu cầu mục đích và căn cứ riêng | Giới hạn mục đích, hợp đồng, kiểm tra trước khi chia sẻ |
| “Có NDA là đủ” | NDA không mô tả đầy đủ trách nhiệm xử lý hoặc quyền chủ thể | Thỏa thuận xử lý/đồng kiểm soát phù hợp, kiểm soát kỹ thuật |
| “Bên xử lý có thể tự thêm subprocessor khi cần” | Phát sinh bên nhận và vị trí xử lý chưa được quản trị | Phê duyệt và ràng buộc chuỗi cung ứng |
| “Xóa ở P là toàn bộ dữ liệu đã xóa” | Dữ liệu có thể còn ở A, B, E, export và backup | Bản đồ vòng đời, đối soát và xử lý các ngoại lệ |
| “Ẩn nút trên giao diện là đã phân quyền” | API có thể bị gọi trực tiếp hoặc token dùng sai phạm vi | Kiểm tra quyền ở backend và tầng dữ liệu |
| “Đồng kiểm soát nghĩa là mọi bên chịu cùng trách nhiệm kỹ thuật” | Nhầm lẫn vai trò pháp lý với phân công công việc | Ghi rõ đầu mối thực thi và nghĩa vụ của từng bên |
| “Đã đồng ý một lần cho mục đích chung thì dùng được mọi mục đích mới” | Mục đích mới cần đánh giá riêng | Review nhu cầu, căn cứ, thông báo, lựa chọn và quyền |

## 17. Checklist khi thiết kế tích hợp nhiều bên

Đánh dấu khi có tài liệu hoặc bằng chứng kiểm chứng:

- [ ] Đã xác định các nhóm **chủ thể dữ liệu** liên quan và từng hoạt động xử lý cụ thể.
- [ ] Đã liệt kê bên quyết định mục đích/phương thức thiết yếu, bên xử lý theo chỉ dẫn và bên nhận.
- [ ] Đã kiểm tra phạm vi **đồng kiểm soát**, hoạt động kiểm soát độc lập và chuỗi processor/subprocessor.
- [ ] Có sơ đồ luồng dữ liệu qua tổ chức, API, event, kho lưu, log, bản sao và bên ngoài.
- [ ] Có bảng trường dữ liệu, mục đích, căn cứ xử lý và lý do cần thiết tại từng luồng.
- [ ] Thông báo và kênh liên hệ phản ánh đúng các bên và trách nhiệm thực tế.
- [ ] Có thỏa thuận hoặc cơ chế phân công phù hợp về quyền chủ thể, sự cố, thay đổi và kết thúc hợp tác.
- [ ] Có phân quyền backend theo tổ chức, tài nguyên, hành động và mục đích; có ca kiểm thử trái quyền.
- [ ] Không xuất dữ liệu sang bên nhận hoặc subprocessor mới khi chưa đánh giá/phê duyệt phù hợp.
- [ ] Đã xác định hạn lưu và cách đối soát xóa/giới hạn xử lý trên các bản sao.
- [ ] Có quy trình chuyển, theo dõi và phản hồi yêu cầu của chủ thể dù yêu cầu đến bất kỳ bên nào có trách nhiệm.
- [ ] Có cơ chế rà soát lại vai trò và PIA khi thêm mục đích, trường, bên nhận hoặc kết nối mới.

### Câu hỏi tự kiểm tra

1. Sự khác biệt giữa **đồng kiểm soát** và **hai bên kiểm soát độc lập** nằm ở quyết định nào, thay vì việc cùng được truy cập dữ liệu?
2. Vì sao một bên có thể là processor cho dữ liệu học tập nhưng là controller độc lập cho một hoạt động vận hành riêng?
3. Hai đơn vị cùng chọn mục đích và schema form đăng ký, nhưng sau khi nhận dữ liệu mỗi đơn vị quản lý người học riêng. Nên phân tích vai trò theo những giai đoạn nào?
4. Một yêu cầu xóa gửi đến đối tác B, trong khi thỏa thuận chỉ định A là đầu mối. B nên làm gì?
5. Khi thêm subprocessor, cần kiểm tra những điều khoản, dữ liệu và cơ chế giám sát nào?
6. Vì sao giới hạn trường trong API và kiểm tra quyền theo `recipientOrgId` không tự động thay thế việc xác định căn cứ xử lý?
7. Nếu hợp tác A–B chấm dứt, những việc gì phải được đối soát ngoài xóa database chính?
8. Có thể kết luận vai trò chỉ từ một cụm từ trong hợp đồng mà không xem hoạt động thực tế không? Vì sao?

### Bài tập áp dụng

Một nền tảng giáo dục nhận dữ liệu từ trường A, cho doanh nghiệp B tham gia đánh giá bài tập và thuê dịch vụ C gửi email thông báo. Hãy thực hiện:

1. Chọn **ba hoạt động xử lý** tách biệt (ví dụ ghi danh, chấm điểm chung và tuyển dụng riêng) và liệt kê mục đích/dữ liệu của mỗi hoạt động.
2. Vẽ luồng dữ liệu qua A, B, nền tảng và C; ghi bên quyết định, bên thực thi, bên nhận và mọi bản sao.
3. Lập ma trận trách nhiệm tối thiểu cho thông báo, phân quyền, yêu cầu chủ thể, sự cố, lưu giữ và kết thúc hợp tác.
4. Viết **ba tiêu chí kiểm thử pass/fail**, trong đó có một kiểm thử truy cập chéo tổ chức, một kiểm thử payload chia sẻ và một kiểm thử xử lý yêu cầu chủ thể.
5. Nêu một thay đổi mới (thêm trường, bên nhận hoặc mục đích) khiến tổ chức phải đánh giá lại vai trò và rủi ro.

**Tiêu chí đánh giá:** Phân loại vai trò cần được chứng minh bằng **quyền quyết định thực chất**; thỏa thuận, sơ đồ, mã nguồn, kiểm thử và quy trình vận hành phải nhất quán với nhau.

## 18. Ghi nhớ

Đồng kiểm soát xuất hiện khi **hai hay nhiều bên cùng quyết định mục đích và phương thức thiết yếu** của một hoạt động xử lý. Hai tổ chức cùng tiếp cận dữ liệu chưa chắc là đồng kiểm soát; cùng một tổ chức cũng có thể giữ vai trò khác nhau ở các hoạt động khác nhau. Hãy phân loại **theo mục đích và giai đoạn**, sau đó chuyển kết luận thành trách nhiệm rõ ràng cho thông báo, quyền chủ thể, giới hạn chia sẻ, phân quyền, lưu giữ, xóa, đánh giá tác động và ứng phó sự cố.

Trong mọi luồng dữ liệu nhiều bên, luôn hỏi: **“Ai thực sự quyết định việc xử lý này, ai được làm gì theo mục đích nào, và ai có thể chứng minh yêu cầu quyền riêng tư đã được thực hiện từ đầu đến cuối?”**
