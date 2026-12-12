# Phân biệt chữ ký số với MAC và thông điệp có mã xác thực

Khi một hệ thống nhận dữ liệu qua mạng hoặc từ một nguồn không hoàn toàn đáng tin cậy, nó cần biết dữ liệu có bị sửa đổi hay không và dữ liệu có thực sự đến từ bên được phép tạo ra nó hay không. Hai cơ chế mật mã thường dùng để đáp ứng yêu cầu này là **mã xác thực thông điệp (Message Authentication Code, MAC)** và **chữ ký số (digital signature)**.

Cả hai cơ chế đều có thể giúp phát hiện việc sửa đổi dữ liệu và xác minh nguồn gốc theo một mô hình khóa nhất định. Tuy nhiên, chúng dùng loại khóa khác nhau, tạo ra bằng chứng có khả năng kiểm chứng khác nhau và phù hợp với các quan hệ tin cậy khác nhau. MAC dùng một bí mật chung giữa các bên; chữ ký số dùng khóa riêng để ký và khóa công khai để xác minh. Hiểu rõ khác biệt này giúp chọn đúng cơ chế cho xác thực giữa hai dịch vụ, xác thực thông điệp trong một nhóm, ký tài liệu hoặc xác minh dữ liệu có thể được nhiều bên kiểm tra.

Bài học giữ phạm vi ở mức nguyên lý bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai. Các ví dụ thuật toán chỉ minh họa họ cơ chế; việc lựa chọn thực tế phải theo tiêu chuẩn, chính sách và thư viện mật mã đã được đánh giá.

## 1. Mục tiêu bảo vệ của thông điệp có xác thực

Một thông điệp thường cần đáp ứng một số thuộc tính bảo mật khác nhau:

- **Toàn vẹn (integrity):** nội dung không bị thay đổi ngoài ý muốn hoặc bởi đối thủ mà không bị phát hiện.
- **Xác thực nguồn gốc dữ liệu (data origin authentication):** bên nhận có căn cứ mật mã để xác định dữ liệu được tạo bởi một bên nắm giữ khóa phù hợp.
- **Tính mới (freshness):** thông điệp thuộc phiên hoặc khoảng thời gian hiện tại, không phải dữ liệu cũ được phát lại.
- **Bí mật (confidentiality):** người không được phép không đọc được nội dung.
- **Chống chối bỏ theo một mô hình bằng chứng phù hợp:** có thể kiểm tra chữ ký bằng khóa công khai mà không cần chia sẻ khóa ký riêng.

MAC và chữ ký số chủ yếu hỗ trợ tính toàn vẹn và xác thực nguồn gốc dữ liệu. Bản thân chúng không mã hóa nội dung, do đó không cung cấp tính bí mật. Chúng cũng không tự động ngăn phát lại. Nếu yêu cầu có tính mới, giao thức cần thêm nonce, số thứ tự, thời hạn hoặc mã định danh phiên và phải kiểm tra những giá trị đó ở phía nhận.

### MAC là gì?

MAC là một giá trị xác thực được tính từ thông điệp và một khóa bí mật dùng chung. Bên gửi tính MAC, thường gọi là *tag*, rồi gửi thông điệp cùng tag cho bên nhận. Bên nhận dùng cùng khóa bí mật để tính lại tag và so sánh với tag nhận được.

Một thông điệp có mã xác thực có thể hình dung như sau:

```text
Thông điệp M + Tag = MAC(K, M)
             |
             v
          Truyền đi
             |
             v
Bên nhận tính MAC(K, M nhận được)
             |
             v
So sánh tag nhận được với tag vừa tính
             |
       +-----+-----+
       |           |
       v           v
     Khớp       Không khớp
       |           |
       v           v
 Chấp nhận*     Từ chối
```

`K` là khóa bí mật chung. Dấu sao nhắc rằng tag khớp chỉ là một điều kiện: bên nhận còn phải kiểm tra ngữ cảnh, tính mới, định dạng, quyền của bên gửi và các quy tắc nghiệp vụ khác. MAC xác nhận rằng thông điệp được tạo bởi một bên có thể sử dụng khóa chung; nó không tự xác định duy nhất thành viên nào trong nhóm đã tạo tag.

### Chữ ký số là gì?

Chữ ký số dùng một cặp khóa có quan hệ mật mã: khóa riêng dùng để tạo chữ ký, khóa công khai tương ứng dùng để xác minh chữ ký. Bên ký giữ bí mật khóa riêng. Bên xác minh có thể nhận khóa công khai qua một cơ chế phân phối và xác minh tin cậy phù hợp.

Quy trình khái quát:

```text
Bên ký                         Bên xác minh
-------                        ------------
Thông điệp M                   Nhận M và chữ ký S
     |                               |
     v                               v
Tạo S bằng khóa riêng          Xác minh S bằng khóa công khai
     |                               |
     v                               v
Gửi M và S                     Chữ ký hợp lệ hoặc không hợp lệ
```

Chữ ký gắn với nội dung được ký. Nếu nội dung thay đổi, việc xác minh phải thất bại, trừ trường hợp có lỗ hổng trong thuật toán, cách triển khai hoặc cách xác định dữ liệu cần ký. Bất kỳ ai có khóa công khai phù hợp đều có thể kiểm tra chữ ký mà không cần biết khóa riêng.

## 2. Khác biệt cốt lõi về mô hình khóa

Sự khác biệt quan trọng nhất nằm ở việc ai có khả năng tạo bằng chứng và ai có khả năng kiểm tra bằng chứng.

| Đặc điểm | MAC | Chữ ký số |
|---|---|---|
| Loại mật mã | Mật mã khóa bí mật (đối xứng) | Mật mã khóa công khai (bất đối xứng) |
| Khóa tạo bằng chứng | Khóa bí mật chung | Khóa riêng của bên ký |
| Khóa kiểm tra | Cùng khóa bí mật chung | Khóa công khai tương ứng |
| Ai có thể tạo bằng chứng hợp lệ? | Bất kỳ bên nào nắm khóa chung | Bên có quyền sử dụng khóa riêng |
| Ai có thể xác minh? | Bên nắm khóa chung | Bất kỳ bên nào có khóa công khai đúng và chính sách xác minh phù hợp |
| Bằng chứng có thể công khai? | Không nên công khai nếu tag cho phép kiểm tra theo khóa chung; khóa phải giữ bí mật | Có thể công khai chữ ký và khóa công khai |
| Phù hợp điển hình | Xác thực thông điệp giữa các bên cùng chia sẻ bí mật | Ký tài liệu, xác minh phát hành hoặc xác thực giữa các miền không chia sẻ khóa bí mật |
| Chi phí vận hành | Phải phân phối và bảo vệ bí mật cho từng nhóm hoặc quan hệ | Phải bảo vệ khóa riêng và phân phối, xác minh khóa công khai |

Với MAC, nếu ba hệ thống A, B và C cùng giữ một khóa bí mật, cả ba đều có thể tạo tag mà hai bên còn lại chấp nhận. Khi nhận một tag hợp lệ, B biết tag được tạo bởi một bên nắm khóa, nhưng không thể chứng minh riêng A đã tạo nó vì C cũng có cùng khả năng.

Với chữ ký số, nếu chỉ A được phép sử dụng khóa riêng và B, C chỉ giữ khóa công khai, B và C có thể xác minh chữ ký của A nhưng không thể tạo chữ ký mới của A chỉ từ khóa công khai. Điều này tạo ra sự phân biệt giữa người ký và người xác minh, miễn là việc quản lý khóa riêng và liên kết khóa công khai với danh tính được bảo đảm.

## 3. MAC: xác thực trong một miền chia sẻ bí mật

MAC phù hợp khi các bên có quan hệ tin cậy và có thể chia sẻ một khóa bí mật qua kênh phân phối an toàn. Bên gửi và bên nhận cần thống nhất thuật toán, khóa, cách mã hóa thông điệp đầu vào và cách xử lý tag.

### Các họ MAC phổ biến

- **HMAC:** xây dựng MAC từ hàm băm mật mã cùng khóa bí mật. HMAC không đơn giản là nối khóa vào thông điệp rồi băm; cấu trúc của nó được thiết kế để sử dụng hàm băm an toàn hơn.
- **CMAC:** xây dựng MAC dựa trên mã khối, thường được sử dụng với một thuật toán mã khối đã được chuẩn hóa.
- **Các MAC dựa trên mật mã khác:** một số thiết kế dùng cấu trúc hoặc phép toán chuyên biệt để đạt hiệu năng và thuộc tính phù hợp với môi trường nhất định.

Khi chọn MAC, cần dùng thuật toán đã được chuẩn hóa và chấp nhận trong chính sách. Không tự thiết kế hàm MAC bằng cách ghép khóa, băm hoặc mã hóa theo một công thức riêng. Một công thức có vẻ hợp lý vẫn có thể có điểm yếu mà chỉ xuất hiện dưới các kiểu tấn công cụ thể.

### MAC bảo vệ điều gì?

Giả sử A gửi thông điệp `M` cho B. Hai bên chia sẻ khóa `K`. A tính `T = MAC(K, M)` rồi gửi cặp `(M, T)`. B nhận cặp này và tính `T' = MAC(K, M nhận được)`. Nếu `T'` khớp với `T` theo phép so sánh an toàn, B có căn cứ cho rằng nội dung không bị sửa đổi kể từ khi được một bên nắm khóa tạo tag.

Điều đó dựa trên các giả định: khóa bí mật chưa bị lộ; thuật toán MAC còn an toàn; tag có độ dài phù hợp; dữ liệu được mã hóa thành chuỗi byte nhất quán; và bên nhận thực hiện xác minh đúng cách. Nếu đối thủ biết khóa, họ có thể tính tag cho thông điệp tùy ý. Nếu hai thông điệp khác nhau bị diễn giải thành cùng một chuỗi byte do quy tắc mã hóa nhập nhằng, hệ thống có thể xác thực nhầm nội dung logic.

### MAC không xác định duy nhất người gửi

Vì mọi bên có khóa chung đều có thể tạo tag, MAC không cung cấp bằng chứng độc lập để phân biệt ai trong số các bên chia sẻ khóa đã tạo thông điệp. Nếu một dịch vụ cần ghi nhận trách nhiệm riêng của từng tác nhân, dùng chung một khóa MAC cho toàn bộ nhóm có thể không đáp ứng yêu cầu kiểm toán.

Có thể cấp khóa riêng cho từng cặp bên để thu hẹp phạm vi giả mạo. Ví dụ, A và B chia sẻ `K_AB`, còn A và C chia sẻ `K_AC`. Khi B xác minh tag bằng `K_AB`, C không thể tạo tag hợp lệ cho quan hệ A-B nếu không có `K_AB`. Tuy nhiên, B vẫn có thể tạo tag giả rồi tuyên bố A đã gửi, bởi B cũng nắm khóa `K_AB`. MAC không tạo ra bằng chứng công khai để phân xử giữa hai bên cùng giữ bí mật.

## 4. Chữ ký số: xác minh công khai và trách nhiệm của khóa riêng

Chữ ký số phù hợp khi một bên cần tạo bằng chứng, còn nhiều bên khác cần kiểm tra mà không được quyền ký thay. Bên ký dùng khóa riêng; bên xác minh dùng khóa công khai. Khóa công khai có thể được phân phối rộng, nhưng bên nhận phải biết khóa đó thực sự thuộc về danh tính mà họ đang kiểm tra.

### Tính toàn vẹn và xác thực nguồn gốc

Một chữ ký hợp lệ cho thấy chữ ký tương ứng với nội dung được xác minh và được tạo bằng khóa riêng tương ứng với khóa công khai đang dùng, theo giả định an toàn của thuật toán. Nếu nội dung bị thay đổi, chữ ký không còn xác minh được. Nếu một khóa riêng bị lộ, đối thủ có thể tạo chữ ký mới có vẻ hợp lệ dưới khóa công khai đó.

Chữ ký số thường được áp dụng cho tài liệu, gói phát hành, bản cập nhật, cấu hình, giao dịch hoặc thông điệp cần có thể được nhiều bên xác minh độc lập. Ví dụ, một nhà phát hành có thể ký một gói phần mềm; người nhận kiểm tra chữ ký bằng khóa công khai được phân phối qua kênh tin cậy trước khi quyết định cài đặt. Chữ ký không chứng minh phần mềm không có lỗi hoặc an toàn; nó chỉ hỗ trợ xác minh nguồn phát hành và tính toàn vẹn theo khóa được tin cậy.

### Liên kết khóa công khai với danh tính

Một khóa công khai tự nó không cho biết thuộc về ai. Bên xác minh cần cơ chế tin cậy để liên kết khóa với danh tính: chứng chỉ số do CA phát hành, danh sách khóa được ghim (key pinning), danh mục khóa được quản trị hoặc một quy trình xác minh ngoài băng phù hợp.

Nếu đối thủ thay khóa công khai của nhà phát hành bằng khóa của họ, rồi gửi tài liệu và chữ ký tự tạo, phép xác minh toán học vẫn có thể thành công dưới khóa giả. Vì vậy, kiểm tra chữ ký phải đi kèm kiểm tra nguồn gốc khóa công khai và chính sách danh tính. Đây là lý do chữ ký số và hạ tầng khóa công khai (PKI) thường được sử dụng cùng nhau.

### Chữ ký không tự động tạo ra tính không thể chối bỏ tuyệt đối

Chữ ký số có lợi thế so với MAC khi cần người khác kiểm tra mà không chia sẻ bí mật ký. Tuy nhiên, không nên diễn giải điều đó thành bảo đảm tuyệt đối rằng một cá nhân chắc chắn đã ký và không thể phủ nhận. Cần xem xét ai kiểm soát khóa riêng, khóa có thể bị chia sẻ hoặc đánh cắp hay không, thiết bị ký có bị xâm nhập không, quy trình xác minh danh tính khi cấp khóa ra sao, thời điểm ký được chứng minh thế nào và luật áp dụng quy định gì.

Chữ ký số tạo bằng chứng mật mã gắn với một khóa. Để quy kết bằng chứng đó cho một tổ chức hoặc cá nhân, cần thêm quản lý danh tính, bảo vệ khóa, nhật ký, quy trình vận hành và đôi khi cả yêu cầu pháp lý. Chữ ký hợp lệ không tự chứng minh người có tên trên chứng chỉ đã trực tiếp thực hiện hành động tại một thời điểm cụ thể.

## 5. MAC, hàm băm và chữ ký không phải cùng một thứ

Các cơ chế thường xuất hiện cạnh nhau nhưng cung cấp thuộc tính khác nhau:

| Cơ chế | Đầu vào chính | Có bí mật hoặc khóa nào? | Xác thực nguồn gốc? | Ghi chú |
|---|---|---|---|---|
| Hàm băm mật mã | Thông điệp | Không cần khóa | Không, nếu chỉ dùng riêng | Tạo dấu vân tay dữ liệu; ai cũng có thể tính lại |
| MAC | Thông điệp và khóa bí mật chung | Có, khóa đối xứng | Có, trong nhóm nắm khóa | Mọi bên giữ khóa đều có thể tạo và xác minh |
| Chữ ký số | Thông điệp và khóa riêng để ký | Có, cặp khóa riêng/công khai | Có, theo khóa công khai đã được liên kết với danh tính | Người xác minh không cần giữ khóa ký |
| Mã hóa | Thông điệp và khóa mã hóa | Có, tùy hệ mã | Không nhất thiết | Mục tiêu chính là giữ bí mật |
| Mã hóa có xác thực (AEAD) | Thông điệp, khóa và dữ liệu bổ sung tùy chọn | Có, khóa đối xứng | Có, giữa các bên có khóa phù hợp | Kết hợp bí mật và xác thực trong một cơ chế được thiết kế thống nhất |

Một giá trị băm không khóa không thể chứng minh ai tạo ra dữ liệu. Nếu đối thủ thay nội dung và tính lại hash, bên nhận không thể phát hiện việc thay đổi chỉ bằng cách so sánh hash được truyền cùng dữ liệu qua cùng kênh không tin cậy. MAC hoặc chữ ký cần được dùng để bảo vệ giá trị băm hoặc dữ liệu theo một thiết kế chuẩn; thông thường thư viện thực hiện các bước này thay cho người dùng.

Mã hóa cũng không tự động bảo vệ tính toàn vẹn. Một hệ mã chỉ cung cấp bí mật có thể không phát hiện được mọi sửa đổi. Khi cần cả bí mật và xác thực, nên dùng cơ chế AEAD đã được chuẩn hóa hoặc một giao thức đã được đánh giá, thay vì tự ghép mã hóa và MAC. Nếu phải kết hợp các cơ chế riêng theo một tiêu chuẩn, thứ tự xử lý, khóa độc lập, dữ liệu được xác thực và cách xử lý lỗi phải tuân thủ chính xác thiết kế đó.

## 6. Chọn MAC hay chữ ký số theo mô hình tin cậy

Không có cơ chế nào luôn tốt hơn trong mọi tình huống. Cần xác định ai gửi, ai nhận, có bao nhiêu bên xác minh, bên nào được phép tạo bằng chứng và bằng chứng có cần được kiểm tra độc lập hay không.

| Yêu cầu hoặc bối cảnh | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Hai dịch vụ đã thiết lập quan hệ chia sẻ bí mật | MAC | Cả hai có thể xác thực thông điệp bằng khóa đối xứng đã phân phối an toàn |
| Nhiều bên chỉ cần xác minh dữ liệu do một nhà phát hành ký | Chữ ký số | Bên xác minh chỉ cần khóa công khai và không thể tạo chữ ký thay nhà phát hành |
| Thông điệp nội bộ trong một nhóm nhỏ cùng tin cậy | MAC có thể phù hợp | Chi phí tính toán và quản lý khóa có thể thấp, nếu không cần phân biệt người tạo tag trong nhóm |
| Tài liệu cần lưu trữ và xác minh sau này bởi bên độc lập | Chữ ký số thường phù hợp hơn | Không cần chia sẻ bí mật ký với bên kiểm tra; vẫn cần bằng chứng về danh tính và thời điểm |
| Xác thực bản cập nhật hoặc gói phát hành công khai | Chữ ký số | Người nhận có thể kiểm tra nguồn phát hành bằng khóa công khai đã tin cậy |
| Xác thực dữ liệu trong giao thức giữa các bên có khóa phiên | MAC hoặc AEAD theo giao thức | Có thể xác thực hiệu quả với khóa phiên; AEAD còn bảo vệ bí mật nếu cần |

Khi chọn, hãy cân nhắc cả quy mô và vòng đời khóa. Một khóa MAC chung cho hàng nghìn bên khiến việc thu hồi và xác định phạm vi lộ khóa khó khăn. Cặp khóa chữ ký giúp tách quyền ký và quyền xác minh, nhưng đòi hỏi bảo vệ khóa riêng, xác minh khóa công khai, quản lý chứng chỉ và xử lý thu hồi. Chi phí vận hành có thể quan trọng hơn chi phí tính toán của một phép MAC hay chữ ký.

## 7. Rủi ro và lỗi thiết kế thường gặp

### Chia sẻ khóa quá rộng

Khi nhiều bên cùng nắm một khóa MAC, bất kỳ bên nào bị xâm nhập đều có thể tạo tag cho thông điệp tùy ý trong phạm vi khóa đó. Hãy giới hạn số bên dùng chung, tách khóa theo cặp hoặc theo miền tin cậy và thiết kế khả năng luân chuyển khóa. Không dùng cùng một khóa cho những mục đích mật mã khác nhau.

### Không xác thực toàn bộ ngữ cảnh

Nếu chỉ MAC hoặc ký phần thân thông điệp mà bỏ qua trường người gửi, người nhận, loại giao dịch, phiên bản hoặc mục đích, đối thủ có thể chuyển một thông điệp hợp lệ sang ngữ cảnh khác. Hãy xác thực một biểu diễn thông điệp đầy đủ, có cấu trúc và bao gồm các trường ảnh hưởng đến ý nghĩa hoặc quyền xử lý.

### Mã hóa thông điệp không nhất quán

Hai bên có thể diễn giải cùng dữ liệu theo cách khác nhau do thứ tự trường, khoảng trắng, Unicode, số, giá trị mặc định hoặc biểu diễn nhiều dạng. Khi tính MAC hoặc chữ ký, phải xác định chính xác chuỗi byte được bảo vệ. Có thể dùng định dạng chuẩn hóa hoặc quy tắc tuần tự hóa có tính xác định; không tự chuẩn hóa bằng các thao tác không được đặc tả.

### So sánh tag không an toàn

Việc so sánh tag cần tránh để thời gian thực hiện tiết lộ vị trí byte đầu tiên khác nhau. Sử dụng hàm so sánh an toàn theo thời gian không phụ thuộc dữ liệu từ thư viện mật mã đáng tin cậy. Đồng thời, xác minh đúng độ dài tag và từ chối tag sai định dạng; không tự cắt ngắn tag tùy ý để giảm chi phí.

### Bỏ qua phát lại

Một thông điệp có MAC hoặc chữ ký hợp lệ vẫn có thể được gửi lại nhiều lần. Nếu một yêu cầu chuyển tiền, thay đổi quyền hoặc thực hiện hành động không được phép lặp lại, cần đưa nonce, số thứ tự, mã giao dịch hoặc thông tin thời gian vào phần được xác thực và kiểm tra trạng thái đã sử dụng. Chỉ đính kèm timestamp mà không kiểm tra độ lệch thời gian và lưu trạng thái chống phát lại có thể chưa đủ.

### Dùng sai khóa hoặc sai mục đích

Không tái sử dụng cùng khóa cho MAC, mã hóa, chữ ký hoặc các giao thức độc lập. Dùng cơ chế dẫn xuất khóa chuẩn để tạo khóa riêng cho từng mục đích và miền giao thức khi thiết kế yêu cầu. Một khóa có thể bị lộ ở một ngữ cảnh và gây ảnh hưởng ngoài dự kiến nếu được tái sử dụng ở ngữ cảnh khác.

### Tin khóa công khai mà không xác minh nguồn gốc

Chữ ký có thể xác minh toán học dưới bất kỳ khóa công khai nào. Nếu khóa không được liên kết đáng tin cậy với người ký mong đợi, kết quả xác minh không có ý nghĩa xác thực danh tính. Cần kiểm tra chứng chỉ, chuỗi tin cậy, danh tính, mục đích sử dụng, thời hạn và trạng thái thu hồi theo chính sách.

### Coi chữ ký hợp lệ là bằng chứng nội dung an toàn

Chữ ký hợp lệ chỉ cho biết nội dung phù hợp với chữ ký và khóa được kiểm tra. Nó không chứng minh nội dung không chứa mã độc, không có lỗi, đúng về mặt nghiệp vụ hoặc được cấp quyền sử dụng trong mọi hoàn cảnh. Hệ thống vẫn phải kiểm tra nguồn, chính sách, định dạng và nội dung theo mục đích.

## 8. Quản lý khóa trong suốt vòng đời

An toàn của MAC và chữ ký phụ thuộc trực tiếp vào bảo vệ khóa. Thuật toán tốt không bù được một khóa bị lưu trữ hoặc phân phối sai.

### Tạo và phân phối khóa

Khóa phải được tạo bằng nguồn ngẫu nhiên mật mã phù hợp và có độ mạnh đáp ứng chính sách. Với MAC, các bên phải nhận cùng bí mật qua một kênh bảo vệ, có xác minh danh tính và kiểm soát quyền truy cập. Với chữ ký số, khóa riêng được tạo và giữ trong miền kiểm soát của bên ký; khóa công khai được phân phối cùng bằng chứng tin cậy hoặc qua kênh đã xác minh.

### Lưu trữ và sử dụng

Giới hạn người, dịch vụ và quy trình có thể sử dụng khóa. Tránh đưa bí mật vào mã nguồn, log, thông điệp lỗi hoặc kho lưu trữ không được bảo vệ. Có thể sử dụng kho khóa chuyên dụng hoặc phần cứng bảo mật nếu mức rủi ro yêu cầu. Cần kiểm soát cả quyền gọi thao tác MAC/ký, không chỉ khả năng đọc giá trị khóa.

### Luân chuyển và hết hạn

Khóa cần được luân chuyển theo chu kỳ hoặc khi có sự kiện rủi ro. Trong giai đoạn chuyển đổi, bên gửi và bên nhận cần biết khóa nào đang hoạt động, khóa nào chỉ được chấp nhận để xác minh dữ liệu cũ, và thời điểm ngừng chấp nhận khóa cũ. Không để một bí mật cũ tiếp tục có hiệu lực vô thời hạn chỉ vì chưa có lỗi xác thực.

### Thu hồi và ứng phó sự cố

Khi khóa MAC bị lộ, mọi bên nắm khóa có thể bị nghi ngờ; cần xác định phạm vi hệ thống dùng khóa, thay khóa và vô hiệu hóa khóa cũ. Khi khóa riêng ký bị lộ, cần thu hồi hoặc đánh dấu khóa/chứng chỉ không còn đáng tin, ngừng phát hành bằng khóa đó và đánh giá các chữ ký được tạo trong khoảng thời gian có thể bị ảnh hưởng. Nếu không thể xác định thời điểm xâm phạm, cần áp dụng giả định thận trọng theo chính sách ứng phó.

Với chữ ký lưu trữ lâu dài, việc xác minh sau nhiều năm còn phụ thuộc vào khả năng kiểm tra chuỗi chứng chỉ, trạng thái thu hồi tại thời điểm liên quan, thuật toán còn an toàn và bằng chứng về thời điểm ký. Chỉ lưu chữ ký và khóa công khai có thể không đủ cho một quy trình xác minh dài hạn.

## 9. Xác minh thông điệp theo một quy trình rõ ràng

Một quy trình xác minh có thể được mô tả ở mức tổng quát như sau:

1. **Kiểm tra cấu trúc:** xác nhận thông điệp, tag hoặc chữ ký có định dạng và độ dài hợp lệ.
2. **Xác định ngữ cảnh:** lấy đúng loại thông điệp, người gửi dự kiến, người nhận, phiên, mục đích và chính sách áp dụng.
3. **Chọn đúng khóa và thuật toán:** khóa phải thuộc miền tin cậy phù hợp, đang có hiệu lực và được phép dùng cho mục đích này.
4. **Xác minh mật mã:** tính lại MAC bằng bí mật chung hoặc xác minh chữ ký bằng khóa công khai.
5. **Kiểm tra tính mới:** xác minh nonce, số thứ tự, timestamp hoặc mã giao dịch theo quy tắc chống phát lại.
6. **Áp dụng chính sách:** kiểm tra danh tính, quyền, trạng thái tài khoản và giới hạn nghiệp vụ trước khi thực hiện hành động.
7. **Ghi nhận kết quả:** lưu thông tin kiểm toán cần thiết, tránh ghi khóa, bí mật hoặc dữ liệu nhạy cảm không cần thiết.

Nếu xác minh thất bại, thông điệp phải bị từ chối trước khi thực hiện tác động nghiệp vụ. Không nên tiếp tục xử lý theo chế độ không xác thực chỉ để tăng khả năng tương thích, trừ khi một chính sách riêng đã đánh giá và giới hạn rõ ràng trường hợp đó.

## 10. Ví dụ lựa chọn theo tình huống

### Hai dịch vụ trao đổi thông điệp nội bộ

Hai dịch vụ A và B đã thiết lập một khóa MAC riêng cho quan hệ của chúng. Mỗi thông điệp chứa mã định danh người gửi, người nhận, loại thao tác, mã phiên và nội dung. MAC được tính trên toàn bộ biểu diễn đã chuẩn hóa. B xác minh tag, kiểm tra thông điệp thuộc phiên hiện tại và xác nhận mã giao dịch chưa được xử lý trước khi thực hiện thao tác.

Nếu A và B cần xác minh độc lập thông điệp, một khóa riêng theo cặp giúp hạn chế phạm vi. Nếu có thêm dịch vụ C, không nên tự động chia sẻ cùng khóa của A-B với C nếu không muốn C có khả năng tạo thông điệp mà A-B chấp nhận.

### Nhà phát hành công bố tài liệu cho nhiều người nhận

Một nhà phát hành ký tài liệu bằng khóa riêng. Người nhận tải tài liệu, chữ ký và thông tin chứng chỉ hoặc khóa công khai. Mỗi người tự xác minh chữ ký và kiểm tra khóa công khai thuộc đúng nhà phát hành, chứng chỉ còn được chấp nhận và tài liệu đúng phiên bản mong đợi.

Người nhận không cần giữ bí mật chung với nhà phát hành. Nếu nhà phát hành cần thu hồi quyền ký hoặc thay khóa, họ cập nhật thông tin tin cậy theo quy trình đã công bố. Chữ ký hợp lệ không thay thế bước kiểm tra phiên bản, nguồn phân phối hoặc chính sách cài đặt.

### Dữ liệu cần bí mật và xác thực trong cùng một phiên

Nếu hai bên cần vừa giữ bí mật nội dung vừa phát hiện sửa đổi, hãy sử dụng một cơ chế AEAD hoặc giao thức đã được chuẩn hóa. Khóa và nonce phải được quản lý đúng quy tắc của cơ chế. Nếu dữ liệu bổ sung không mã hóa nhưng ảnh hưởng đến ý nghĩa thông điệp, cần đưa nó vào vùng dữ liệu được xác thực theo thiết kế AEAD.

## 11. Bảng kiểm lựa chọn và triển khai

Trước khi chọn cơ chế, hãy trả lời các câu hỏi sau:

- Những bên nào được phép tạo thông điệp xác thực?
- Những bên nào chỉ cần xác minh mà không được phép tạo bằng chứng?
- Có bao nhiêu bên chia sẻ khóa, và một bên bị xâm nhập sẽ ảnh hưởng đến những ai?
- Khóa được phân phối, lưu trữ, luân chuyển và thu hồi như thế nào?
- Bên xác minh lấy khóa công khai từ đâu và xác minh mối liên hệ với danh tính ra sao?
- Toàn bộ trường nào của thông điệp phải được bảo vệ, gồm người gửi, người nhận, loại thao tác và phiên?
- Hệ thống xử lý phát lại bằng nonce, số thứ tự, timestamp hoặc mã giao dịch như thế nào?
- Có yêu cầu giữ bằng chứng để bên thứ ba xác minh độc lập về sau không?
- Có yêu cầu bí mật nội dung hay cần cơ chế AEAD?
- Thuật toán, độ dài khóa và độ dài tag có nằm trong chính sách hiện hành không?
- Hệ thống xử lý lỗi xác minh, khóa hết hạn, khóa bị lộ và thay đổi thuật toán ra sao?

| Nếu yêu cầu chính là... | Hướng lựa chọn ban đầu |
|---|---|
| Xác thực thông điệp giữa các bên cùng giữ bí mật | MAC |
| Một bên ký, nhiều bên xác minh độc lập | Chữ ký số |
| Xác minh công khai tài liệu hoặc bản phát hành | Chữ ký số |
| Bí mật và toàn vẹn trong một giao thức đối xứng | AEAD hoặc giao thức chuẩn có xác thực |
| Chỉ phát hiện dữ liệu thay đổi nhưng không cần xác thực nguồn gốc | Hàm băm có thể hỗ trợ, nhưng phải phân phối hash qua kênh tin cậy |

Đây là hướng lựa chọn ban đầu; quyết định cuối cùng phải xét mô hình đe dọa, tiêu chuẩn áp dụng, khả năng quản lý khóa và yêu cầu kiểm toán.

## 12. Những điều cần ghi nhớ

MAC và chữ ký số đều có thể bảo vệ tính toàn vẹn và xác thực nguồn gốc dữ liệu, nhưng khác nhau về mô hình khóa và khả năng quy kết. MAC dùng bí mật chung, hiệu quả cho các bên đã chia sẻ khóa; bất kỳ bên nào nắm khóa đều có thể tạo tag. Chữ ký số dùng khóa riêng để ký và khóa công khai để xác minh, cho phép tách quyền ký khỏi quyền kiểm tra và hỗ trợ xác minh độc lập.

Một thông điệp có MAC là nội dung đi kèm tag được tính từ nội dung và khóa bí mật. Một thông điệp có chữ ký là nội dung đi kèm chữ ký được tạo bằng khóa riêng. Cả hai cần xác thực đúng dữ liệu và ngữ cảnh, bảo vệ khóa, xử lý phát lại và áp dụng chính sách danh tính. Hàm băm không khóa không thay thế MAC hoặc chữ ký; mã hóa không tự bảo đảm xác thực; chữ ký hợp lệ cũng không tự chứng minh nội dung an toàn hay người có tên trên chứng chỉ trực tiếp thực hiện hành động.

Chọn đúng cơ chế đòi hỏi hiểu rõ ai được phép tạo bằng chứng, ai cần xác minh, khóa được quản lý ra sao và hệ thống phải chứng minh điều gì. Khi các câu hỏi đó được trả lời rõ ràng, MAC và chữ ký số trở thành những thành phần có thể kết hợp trong một thiết kế bảo mật nhất quán, thay vì những phép toán được thêm vào mà không có mô hình tin cậy cụ thể.
