# Control objective

Một tổ chức có thể sở hữu nhiều chính sách, tiêu chuẩn, quy trình và công cụ bảo mật nhưng vẫn không kiểm soát được rủi ro nếu các biện pháp đó không hướng đến kết quả rõ ràng. Chẳng hạn, doanh nghiệp có thể yêu cầu “quản lý tài khoản người dùng”, nhưng yêu cầu này chưa cho biết cần bảo vệ điều gì, rủi ro nào cần giảm, ai chịu trách nhiệm và bằng chứng nào chứng minh việc quản lý đang hiệu quả.

**Control objective (mục tiêu kiểm soát)** xác định kết quả mà một hoặc nhiều hoạt động kiểm soát cần đạt được để xử lý rủi ro, bảo vệ tài sản và hỗ trợ mục tiêu của tổ chức. Mục tiêu kiểm soát giúp kết nối yêu cầu quản trị với thiết kế, triển khai, vận hành và đánh giá các biện pháp kiểm soát.

Trong quản trị rủi ro an ninh thông tin, mục tiêu kiểm soát là cầu nối giữa việc nhận diện tài sản và rủi ro với lựa chọn biện pháp ứng phó, theo dõi rủi ro còn lại và tạo bằng chứng phục vụ quyết định, kiểm toán. Bài học này giải thích cách xây dựng mục tiêu kiểm soát rõ ràng, có thể kiểm chứng và phù hợp với bối cảnh tổ chức.

## 1. Mục tiêu kiểm soát là gì?

Mục tiêu kiểm soát là kết quả hoặc trạng thái mong muốn mà tổ chức cần đạt được thông qua các kiểm soát. Nó mô tả điều cần được bảo đảm, chẳng hạn:

- Chỉ người được cấp quyền phù hợp mới có thể truy cập dữ liệu khách hàng.
- Các thay đổi quan trọng trên hệ thống sản xuất phải được phê duyệt, kiểm thử và ghi nhận.
- Dữ liệu quan trọng phải có bản sao lưu đáp ứng yêu cầu khôi phục đã xác định.
- Các sự kiện an ninh có ý nghĩa phải được phát hiện, phân loại và chuyển đến người có trách nhiệm trong thời gian quy định.
- Rủi ro từ nhà cung cấp có quyền truy cập hệ thống nội bộ phải được đánh giá và quản lý trong suốt thời gian hợp tác.

Mục tiêu kiểm soát không nhất thiết chỉ tương ứng với một công cụ hoặc một thủ tục. Một mục tiêu có thể cần nhiều hoạt động phối hợp. Ví dụ, để bảo đảm chỉ người được phép truy cập dữ liệu nhạy cảm, tổ chức có thể cần quy trình phê duyệt quyền, xác thực mạnh, rà soát quyền định kỳ, ghi nhật ký và xử lý quyền khi nhân sự thay đổi.

Một mục tiêu tốt trả lời được câu hỏi: **Tổ chức muốn điều gì luôn đúng hoặc phải xảy ra để rủi ro được quản lý trong giới hạn chấp nhận?**

Mục tiêu kiểm soát cần xuất phát từ rủi ro, nghĩa vụ và mục tiêu kinh doanh. Nếu không có mối liên hệ này, tổ chức dễ xây dựng nhiều kiểm soát chỉ để hoàn thành danh sách hoặc đáp ứng hình thức, trong khi rủi ro quan trọng vẫn chưa được xử lý.

## 2. Phân biệt mục tiêu kiểm soát với các khái niệm liên quan

Các thuật ngữ dưới đây có quan hệ gần nhau nhưng giữ vai trò khác nhau trong khung kiểm soát.

| Khái niệm | Câu hỏi mà khái niệm trả lời | Ví dụ |
|---|---|---|
| Chính sách (policy) | Tổ chức đặt ra nguyên tắc hoặc yêu cầu gì? | Quyền truy cập phải dựa trên nhu cầu công việc và được phê duyệt |
| Mục tiêu kiểm soát (control objective) | Kết quả nào cần đạt để quản lý rủi ro? | Chỉ người có nhu cầu công việc hợp lệ mới được truy cập dữ liệu khách hàng |
| Kiểm soát (control) | Cơ chế nào giúp đạt mục tiêu hoặc giảm rủi ro? | Quy trình cấp quyền theo vai trò và rà soát quyền định kỳ |
| Hoạt động kiểm soát (control activity) | Công việc cụ thể nào được thực hiện? | Quản lý phê duyệt yêu cầu cấp quyền trước khi bộ phận vận hành thực hiện |
| Tiêu chuẩn (standard) | Tiêu chí hoặc yêu cầu kỹ thuật cụ thể nào phải tuân theo? | Tài khoản quản trị phải sử dụng xác thực đa yếu tố |
| Quy trình (procedure) | Ai thực hiện công việc, theo thứ tự và cách thức nào? | Các bước yêu cầu, phê duyệt, cấp quyền, kiểm tra và lưu hồ sơ |
| Chỉ số (metric/KPI/KRI) | Kết quả hoặc tình trạng được đo như thế nào? | Tỷ lệ tài khoản đặc quyền đã được rà soát trong kỳ |
| Bằng chứng (evidence) | Dữ liệu nào chứng minh hoạt động đã diễn ra và kết quả ra sao? | Yêu cầu cấp quyền, phê duyệt, báo cáo rà soát và nhật ký hệ thống |

Có thể hình dung mối quan hệ theo chuỗi:

\`\`\`text
Mục tiêu kinh doanh và nghĩa vụ
              |
              v
       Kịch bản rủi ro
              |
              v
       Mục tiêu kiểm soát
              |
              v
   Kiểm soát và hoạt động cụ thể
              |
              v
     Chỉ số và bằng chứng
              |
              v
 Đánh giá hiệu lực, rủi ro còn lại
\`\`\`

Ví dụ, chính sách có thể yêu cầu “quyền truy cập phải được quản lý”. Mục tiêu kiểm soát cụ thể hóa kết quả cần đạt: quyền truy cập vào hệ thống tài chính chỉ được cấp cho người có nhiệm vụ hợp lệ và được phê duyệt. Hoạt động kiểm soát có thể gồm phê duyệt của quản lý, cấp quyền theo vai trò, kiểm tra xung đột nhiệm vụ và rà soát định kỳ. Báo cáo cấp quyền và nhật ký là bằng chứng để đánh giá.

Nếu chỉ ghi một công cụ như “triển khai IAM”, tổ chức mới nêu giải pháp dự kiến, chưa xác định đầy đủ mục tiêu kiểm soát. Công cụ có thể hỗ trợ mục tiêu nhưng hiệu quả phụ thuộc vào cấu hình, dữ liệu danh tính, quy trình, người vận hành và phạm vi áp dụng.

## 3. Vai trò của mục tiêu kiểm soát trong quản trị rủi ro

Mục tiêu kiểm soát giúp tổ chức chuyển kết quả đánh giá rủi ro thành yêu cầu có thể thực hiện. Nó có ít nhất năm vai trò.

**Kết nối rủi ro với hành động.** Khi đã xác định kịch bản rủi ro, mục tiêu kiểm soát cho biết trạng thái nào cần đạt để giảm khả năng xảy ra hoặc hạn chế hậu quả.

**Định hướng lựa chọn kiểm soát.** Nhiều giải pháp có thể cùng phục vụ một mục tiêu. Việc xác định kết quả trước giúp tổ chức so sánh giải pháp theo hiệu quả, chi phí, tính khả thi và rủi ro còn lại.

**Làm rõ trách nhiệm.** Mục tiêu kiểm soát có thể được giao cho chủ sở hữu kiểm soát, đơn vị nghiệp vụ hoặc bộ phận kỹ thuật cụ thể. Nhờ đó, tổ chức biết ai chịu trách nhiệm thiết kế, vận hành và cung cấp bằng chứng.

**Tạo cơ sở đánh giá.** Nếu mục tiêu diễn đạt rõ kết quả và tiêu chí, người đánh giá có thể xác định kiểm soát được thiết kế phù hợp và vận hành hiệu quả hay không.

**Hỗ trợ quyết định và kiểm toán.** Mục tiêu kiểm soát liên kết yêu cầu, rủi ro, hoạt động và bằng chứng. Người quản lý có thể giải thích vì sao một kiểm soát tồn tại và kết quả nào chứng minh nó đang hoạt động.

Mục tiêu kiểm soát không thay thế việc đánh giá rủi ro. Khi tài sản, mối đe dọa, lỗ hổng hoặc mục tiêu kinh doanh thay đổi, mục tiêu kiểm soát cũng có thể cần được cập nhật.

## 4. Đặc điểm của một mục tiêu kiểm soát tốt

Mục tiêu kiểm soát cần đủ cụ thể để có thể thiết kế và đánh giá, nhưng vẫn đủ ổn định để không bị gắn cứng với một sản phẩm hoặc công nghệ.

### 4.1. Gắn với rủi ro và tài sản

Mục tiêu phải chỉ ra tài sản, quy trình hoặc mục tiêu cần bảo vệ. Ví dụ “tăng cường bảo mật” quá chung; “ngăn người không có quyền truy cập dữ liệu định danh khách hàng” xác định rõ kết quả cần đạt.

### 4.2. Mô tả kết quả, không chỉ liệt kê giải pháp

Câu “cài đặt hệ thống giám sát” mô tả một hoạt động hoặc công cụ. Câu “các sự kiện truy cập đặc quyền bất thường phải được phát hiện và chuyển đến nhóm trực vận hành trong thời gian quy định” mô tả kết quả kiểm soát.

Giải pháp cụ thể có thể được lựa chọn sau khi đã hiểu mục tiêu, rủi ro và môi trường vận hành.

### 4.3. Có thể kiểm chứng

Người đánh giá cần biết loại bằng chứng nào có thể chứng minh mục tiêu đạt hoặc không đạt. Nếu mục tiêu dùng từ như “đầy đủ”, “kịp thời”, “phù hợp” mà không có tiêu chí, cần làm rõ cách xác định các từ đó.

Ví dụ, “sao lưu dữ liệu quan trọng thường xuyên” cần được cụ thể hóa bằng phạm vi dữ liệu, tần suất, thời gian lưu, yêu cầu khôi phục và cách kiểm tra.

### 4.4. Phù hợp với khẩu vị và nghĩa vụ

Mức bảo vệ cần tương xứng với tác động và mức rủi ro tổ chức chấp nhận. Các yêu cầu pháp lý, hợp đồng và chính sách bắt buộc phải được đưa vào khi xây dựng mục tiêu. Mục tiêu không được đặt thấp hơn nghĩa vụ mà tổ chức phải đáp ứng.

### 4.5. Có chủ sở hữu và phạm vi

Cần xác định ai chịu trách nhiệm đạt mục tiêu, áp dụng cho hệ thống, đơn vị, môi trường hoặc nhóm dữ liệu nào. Mục tiêu quá rộng nhưng không có chủ sở hữu thường khó vận hành và khó đánh giá.

### 4.6. Có thể duy trì trong thực tế

Mục tiêu cần tính đến nguồn lực, năng lực, kiến trúc và quy trình của tổ chức. Nếu mục tiêu đòi hỏi kiểm soát liên tục nhưng tổ chức không có khả năng trực vận hành, cần thiết kế phương án phù hợp và xác định rủi ro còn lại.

### 4.7. Không phụ thuộc không cần thiết vào một công nghệ

Mục tiêu “mọi máy chủ phải dùng sản phẩm X” có thể trở nên lỗi thời khi kiến trúc thay đổi. Mục tiêu “hoạt động quản trị máy chủ phải được xác thực, giới hạn quyền và ghi nhận để truy vết” tập trung vào kết quả, trong khi tiêu chuẩn kỹ thuật có thể quy định công cụ phù hợp ở từng môi trường.

## 5. Cấu trúc viết mục tiêu kiểm soát

Một câu mục tiêu có thể được viết theo cấu trúc:

> **[Tài sản hoặc hoạt động] phải [trạng thái/kết quả cần đạt] để [rủi ro hoặc hậu quả cần ngăn ngừa/giảm thiểu], trong [phạm vi hoặc điều kiện áp dụng].**

Ví dụ:

> Quyền truy cập vào dữ liệu khách hàng phải được cấp dựa trên nhu cầu công việc, được phê duyệt bởi người có thẩm quyền và được rà soát định kỳ để giảm nguy cơ truy cập trái phép hoặc sử dụng dữ liệu vượt mục đích.

Câu này nêu tài sản, trạng thái cần đạt, mục đích quản lý rủi ro và một số điều kiện quan trọng. Từ mục tiêu đó, tổ chức có thể thiết kế nhiều hoạt động kiểm soát.

Một mục tiêu có thể được phân rã thành các tiêu chí:

- **Đối tượng:** dữ liệu khách hàng trong môi trường sản xuất.
- **Kết quả:** chỉ tài khoản hợp lệ với quyền phù hợp được truy cập.
- **Phê duyệt:** quyền mới hoặc thay đổi quyền phải có phê duyệt.
- **Rà soát:** quyền được kiểm tra theo chu kỳ và khi nhân sự thay đổi.
- **Truy vết:** hoạt động truy cập quan trọng được ghi nhận.
- **Xử lý sai lệch:** quyền không còn phù hợp được thu hồi trong thời hạn quy định.

Không phải mọi chi tiết đều cần xuất hiện trong câu mục tiêu. Có thể lưu chúng trong tiêu chí thiết kế hoặc thủ tục kiểm soát để câu mục tiêu vẫn dễ đọc.

### Kiểm tra tính rõ ràng

Sau khi viết, hãy thử hỏi:

1. Có xác định được tài sản hoặc hoạt động cần bảo vệ không?
2. Kết quả mong muốn có được diễn đạt rõ không?
3. Có liên hệ với một rủi ro hoặc nghĩa vụ cụ thể không?
4. Có thể xác định bằng chứng để kiểm tra không?
5. Có thể chỉ định người chịu trách nhiệm và phạm vi áp dụng không?

Nếu chưa trả lời được, mục tiêu cần được viết lại hoặc bổ sung tiêu chí.

## 6. Phân cấp mục tiêu kiểm soát

Trong tổ chức lớn, mục tiêu kiểm soát thường được tổ chức theo nhiều cấp để vừa thống nhất định hướng, vừa đủ cụ thể cho vận hành.

| Cấp | Nội dung | Ví dụ |
|---|---|---|
| Cấp tổ chức | Kết quả quản trị áp dụng rộng cho toàn doanh nghiệp | Thông tin quan trọng được bảo vệ phù hợp với phân loại và nghĩa vụ |
| Cấp lĩnh vực | Mục tiêu theo miền quản trị như danh tính, dữ liệu, nhà cung cấp, vận hành | Quyền truy cập đặc quyền được giới hạn và giám sát |
| Cấp quy trình | Mục tiêu cho một quy trình nghiệp vụ hoặc kiểm soát cụ thể | Yêu cầu cấp quyền phải được phê duyệt trước khi thực hiện |
| Cấp hệ thống | Kết quả cần đạt trên một ứng dụng, nền tảng hoặc môi trường | Thay đổi cấu hình sản xuất phải được ghi nhật ký và có thể truy vết |

Các cấp cần liên kết với nhau. Mục tiêu cấp hệ thống nên hỗ trợ mục tiêu quy trình; mục tiêu quy trình hỗ trợ mục tiêu lĩnh vực; mục tiêu lĩnh vực góp phần đáp ứng định hướng và nghĩa vụ của tổ chức.

Không nên tạo quá nhiều tầng khiến mục tiêu bị lặp lại hoặc khó xác định trách nhiệm. Số cấp phụ thuộc quy mô, mức độ phức tạp và cách tổ chức quản trị.

## 7. Xây dựng mục tiêu kiểm soát từ kịch bản rủi ro

Quy trình thực tế có thể gồm sáu bước.

### Bước 1 – Xác định tài sản và mục tiêu kinh doanh

Làm rõ dữ liệu, hệ thống, dịch vụ, quy trình hoặc con người cần bảo vệ. Xác định hoạt động đó hỗ trợ mục tiêu nào và mức độ trọng yếu ra sao.

Ví dụ: hệ thống thanh toán xử lý giao dịch khách hàng, cần duy trì tính toàn vẹn, tính sẵn sàng và khả năng truy vết.

### Bước 2 – Mô tả kịch bản rủi ro

Xác định nguyên nhân hoặc điều kiện, sự kiện có thể xảy ra và hậu quả. Tránh bắt đầu từ tên công cụ hoặc giải pháp.

Ví dụ: do quyền quản trị được cấp quá rộng và không được rà soát, tài khoản không còn nhu cầu có thể bị lạm dụng để thay đổi cấu hình thanh toán, gây sai lệch giao dịch và gián đoạn dịch vụ.

### Bước 3 – Xác định kết quả cần đạt

Hỏi tổ chức cần bảo đảm điều gì để giảm khả năng hoặc tác động của kịch bản. Có thể cần nhiều mục tiêu nếu rủi ro có nhiều nguyên nhân hoặc hậu quả.

Ví dụ:

- Chỉ người được phê duyệt mới có quyền quản trị hệ thống thanh toán.
- Quyền quản trị được rà soát khi nhân sự thay đổi và theo chu kỳ.
- Thay đổi cấu hình quan trọng phải được ghi nhận và truy vết.
- Dấu hiệu sử dụng quyền bất thường phải được phát hiện và xử lý.

### Bước 4 – Xác định tiêu chí đánh giá

Chọn tiêu chí để xác định mục tiêu đạt hay chưa. Tiêu chí có thể gồm phạm vi bao phủ, thời hạn, độ chính xác, tần suất, tỷ lệ tuân thủ hoặc mức độ hoàn thành.

Ví dụ: 100% yêu cầu cấp quyền quản trị phải có phê duyệt trước khi cấp; tất cả tài khoản đặc quyền phải được rà soát ít nhất theo chu kỳ đã phê duyệt và khi có thay đổi nhân sự trọng yếu.

Các con số phải dựa trên chính sách và mức độ rủi ro của tổ chức, không sao chép tùy tiện từ ví dụ.

### Bước 5 – Chọn kiểm soát và hoạt động

Xác định biện pháp phòng ngừa, phát hiện và khắc phục cần thiết. Cân nhắc kiểm soát thủ công, tự động hoặc kết hợp; xác định chủ sở hữu kiểm soát và nguồn lực.

### Bước 6 – Xác định bằng chứng và cách theo dõi

Nêu dữ liệu cần thu thập, nơi lưu, người xác nhận, tần suất đánh giá và hành động khi mục tiêu không đạt. Bằng chứng cần đủ tin cậy để người khác có thể kiểm tra lại.

## 8. Mối quan hệ giữa mục tiêu kiểm soát và loại kiểm soát

Mục tiêu kiểm soát mô tả kết quả; các hoạt động có thể thuộc nhiều loại khác nhau.

| Loại kiểm soát | Vai trò | Ví dụ |
|---|---|---|
| Phòng ngừa (preventive) | Giảm khả năng sự kiện xảy ra | Phê duyệt quyền, xác thực đa yếu tố, phân tách nhiệm vụ |
| Phát hiện (detective) | Nhận biết sự kiện hoặc sai lệch đã xảy ra/đang xảy ra | Giám sát nhật ký, cảnh báo truy cập bất thường, rà soát quyền |
| Khắc phục (corrective) | Khôi phục trạng thái phù hợp hoặc hạn chế hậu quả | Thu hồi quyền, khôi phục dữ liệu, xử lý cấu hình sai |
| Chỉ đạo (directive) | Hướng dẫn hành vi và cách thực hiện | Chính sách, tiêu chuẩn, đào tạo và hướng dẫn vận hành |
| Bù trừ (compensating) | Giảm rủi ro khi kiểm soát chính chưa thể thực hiện đầy đủ | Cô lập hệ thống cũ và tăng giám sát trong thời gian chuyển đổi |

Một mục tiêu có thể cần kết hợp các loại kiểm soát. Ví dụ, mục tiêu bảo vệ quyền truy cập dữ liệu cần phòng ngừa bằng phê duyệt và xác thực; phát hiện bằng nhật ký và rà soát; khắc phục bằng thu hồi quyền và xử lý truy cập sai.

Ngoài loại chức năng, tổ chức còn có thể phân loại kiểm soát theo cách vận hành:

- **Thủ công:** con người thực hiện và ghi nhận, ví dụ quản lý phê duyệt quyền.
- **Tự động:** hệ thống thực hiện theo quy tắc, ví dụ tự khóa tài khoản sau điều kiện xác định.
- **Kết hợp:** hệ thống thu thập và đề xuất, con người xem xét hoặc phê duyệt.

Phân loại giúp đánh giá phụ thuộc, tần suất, khả năng sai sót và bằng chứng cần thiết. Một kiểm soát tự động vẫn cần được quản lý cấu hình, thay đổi và giám sát.

## 9. Ánh xạ mục tiêu kiểm soát với rủi ro và yêu cầu

Một khung kiểm soát cần duy trì khả năng truy vết hai chiều: từ rủi ro đến mục tiêu và kiểm soát, cũng như từ yêu cầu hoặc kiểm soát quay lại mục tiêu và rủi ro được hỗ trợ.

Ví dụ ánh xạ cho rủi ro truy cập trái phép:

| Thành phần | Nội dung |
|---|---|
| Tài sản | Cơ sở dữ liệu khách hàng |
| Mục tiêu kinh doanh | Bảo vệ dữ liệu, duy trì niềm tin và đáp ứng nghĩa vụ |
| Kịch bản rủi ro | Người không còn nhu cầu công việc vẫn có thể truy cập dữ liệu |
| Mục tiêu kiểm soát 1 | Quyền truy cập chỉ được cấp theo nhu cầu công việc và phê duyệt |
| Mục tiêu kiểm soát 2 | Quyền không còn phù hợp được phát hiện và thu hồi kịp thời |
| Mục tiêu kiểm soát 3 | Truy cập quan trọng được ghi nhận và có thể truy vết |
| Hoạt động kiểm soát | Phê duyệt cấp quyền, rà soát định kỳ, tự động thu hồi khi tài khoản bị vô hiệu hóa, giám sát nhật ký |
| Bằng chứng | Phiếu yêu cầu, phê duyệt, báo cáo rà soát, nhật ký cấp/thu hồi và báo cáo cảnh báo |

Ánh xạ có thể được quản lý bằng ma trận:

| Risk ID | Control objective ID | Control ID | Owner | Evidence |
|---|---|---|---|---|
| R-ACCESS-01 | CO-IAM-01 | AC-01 | Chủ sở hữu IAM | Hồ sơ phê duyệt quyền |
| R-ACCESS-01 | CO-IAM-02 | AC-02 | Quản lý đơn vị | Báo cáo rà soát quyền |
| R-ACCESS-01 | CO-IAM-03 | AC-03 | Nhóm vận hành SOC | Nhật ký và cảnh báo truy cập |

Mã trong ví dụ chỉ mang tính minh họa. Tổ chức cần thiết kế quy tắc định danh phù hợp và duy trì quan hệ khi thay đổi hệ thống.

Ánh xạ giúp phát hiện hai vấn đề:

- **Rủi ro chưa có mục tiêu hoặc kiểm soát:** một kịch bản quan trọng chưa được xử lý đầy đủ.
- **Kiểm soát không có căn cứ:** một hoạt động tồn tại nhưng không liên kết với rủi ro, nghĩa vụ hoặc mục tiêu cần bảo vệ.

Một kiểm soát có thể hỗ trợ nhiều mục tiêu; một mục tiêu có thể được hỗ trợ bởi nhiều kiểm soát. Vì vậy, không nên ép quan hệ một-một nếu thực tế phức tạp hơn.

## 10. Đo lường mức độ đạt mục tiêu kiểm soát

Mục tiêu cần có tiêu chí đánh giá phù hợp. Có thể kết hợp ba nhóm thông tin:

**Chỉ số thực hiện (KPI):** đo mức độ hoạt động hoặc kết quả của kiểm soát. Ví dụ, tỷ lệ yêu cầu cấp quyền có phê duyệt trước khi thực hiện.

**Chỉ báo rủi ro (KRI):** phản ánh mức phơi lộ hoặc xu hướng rủi ro. Ví dụ, số tài khoản đặc quyền không có chủ sở hữu hoặc số quyền truy cập quá hạn chưa thu hồi.

**Bằng chứng vận hành:** xác nhận kiểm soát được thực hiện trong thực tế. Ví dụ, phiếu phê duyệt, báo cáo rà soát, nhật ký hệ thống và hồ sơ xử lý ngoại lệ.

Một số chỉ số minh họa:

| Mục tiêu kiểm soát | Chỉ số có thể dùng | Cách diễn giải |
|---|---|---|
| Quyền được cấp có phê duyệt | Tỷ lệ yêu cầu có phê duyệt hợp lệ trước khi cấp | Giá trị thấp cho thấy quy trình cấp quyền có sai lệch |
| Quyền được rà soát | Tỷ lệ tài khoản trong phạm vi đã được rà soát đúng kỳ | Cần kiểm tra cả chất lượng và kết quả rà soát |
| Quyền không còn phù hợp được thu hồi | Thời gian từ khi có sự kiện nhân sự đến khi quyền bị thu hồi | Thời gian kéo dài làm tăng cửa sổ phơi lộ |
| Truy cập quan trọng có thể truy vết | Tỷ lệ hệ thống trọng yếu gửi nhật ký cần thiết | Phạm vi thiếu nhật ký làm giảm khả năng điều tra |
| Kiểm soát hoạt động ổn định | Tỷ lệ lần kiểm tra đạt yêu cầu | Cần phân tích nguyên nhân của các lần không đạt |

Không nên xem một KPI tốt là bằng chứng đầy đủ rằng rủi ro đã thấp. Ví dụ, tỷ lệ rà soát quyền đạt 100% không chứng minh người rà soát đã kiểm tra đúng hoặc các quyền không phù hợp đã được thu hồi. Cần kết hợp kết quả, chất lượng và bằng chứng xử lý.

### Thiết lập ngưỡng và hành động

Mỗi chỉ số cần có:

- Định nghĩa và công thức tính.
- Phạm vi và nguồn dữ liệu.
- Tần suất đo và thời điểm báo cáo.
- Người sở hữu chỉ số và người xác nhận.
- Ngưỡng bình thường, cảnh báo và hành động.
- Cách xử lý khi dữ liệu thiếu hoặc không đáng tin cậy.

Ngưỡng cần được xác định theo khẩu vị, mức độ trọng yếu và khả năng vận hành. Nếu chỉ số vượt ngưỡng, cần đánh giá xem mục tiêu kiểm soát có không đạt, rủi ro có tăng hay dữ liệu đo có vấn đề.

## 11. Đánh giá thiết kế và hiệu lực vận hành

Khi đánh giá một mục tiêu kiểm soát, cần phân biệt hai câu hỏi.

**Thiết kế có phù hợp không?** Kiểm soát được chọn có khả năng đạt mục tiêu và xử lý kịch bản rủi ro không? Phạm vi, tần suất, trách nhiệm và tiêu chí có hợp lý không?

**Kiểm soát có vận hành hiệu quả không?** Hoạt động có thực sự diễn ra theo thiết kế trong khoảng thời gian đánh giá không? Có bằng chứng, ngoại lệ hoặc sai lệch nào không?

Ví dụ, quy trình yêu cầu quản lý phê duyệt trước khi cấp quyền. Về thiết kế, cần xem người phê duyệt có hiểu nhu cầu, có thẩm quyền và có tiêu chí kiểm tra quyền phù hợp không. Về vận hành, cần lấy mẫu yêu cầu trong kỳ để xác minh thời điểm phê duyệt, người phê duyệt, quyền được cấp và dấu vết thực hiện.

Có thể đánh giá theo các bước:

1. Xác định mục tiêu, rủi ro, phạm vi và tiêu chí.
2. Xem xét tài liệu thiết kế, vai trò và quy trình.
3. Kiểm tra cấu hình hoặc cơ chế kiểm soát.
4. Thu thập bằng chứng vận hành trong kỳ.
5. Đối chiếu kết quả với tiêu chí và xác định sai lệch.
6. Đánh giá ảnh hưởng đến rủi ro hiện tại và rủi ro còn lại.
7. Ghi nhận phát hiện, chủ sở hữu hành động và thời hạn khắc phục.

Không nên kết luận hiệu lực chỉ dựa trên một buổi phỏng vấn hoặc một tài liệu quy trình. Cần chọn bằng chứng phù hợp với bản chất kiểm soát, tần suất và mức độ rủi ro.

## 12. Ví dụ thực hành: Mục tiêu kiểm soát cho sao lưu và khôi phục

Một doanh nghiệp cung cấp dịch vụ trực tuyến lưu trữ dữ liệu giao dịch và hồ sơ khách hàng. Rủi ro được nhận diện là sự cố hạ tầng, lỗi vận hành hoặc mã độc có thể làm dữ liệu không thể truy cập hoặc bị mất, gây gián đoạn dịch vụ và ảnh hưởng nghĩa vụ với khách hàng.

### 12.1. Xác định mục tiêu kiểm soát

Mục tiêu tổng quát:

> Dữ liệu và hệ thống trọng yếu phải có khả năng được khôi phục trong giới hạn thời gian và mức mất dữ liệu mà tổ chức đã phê duyệt, nhằm duy trì hoạt động và đáp ứng nghĩa vụ với khách hàng.

Mục tiêu này mô tả kết quả cần đạt. Tổ chức cần phân rã theo nhóm tài sản, mức độ trọng yếu và yêu cầu khôi phục.

### 12.2. Xây dựng tiêu chí

| Tiêu chí | Nội dung minh họa |
|---|---|
| Phạm vi | Hệ thống giao dịch, cơ sở dữ liệu khách hàng và cấu hình cần thiết để khôi phục |
| Tần suất | Tần suất sao lưu phù hợp với mức mất dữ liệu tối đa được chấp nhận |
| Khả năng khôi phục | Có thể khôi phục trong thời gian mục tiêu đã phê duyệt |
| Tính độc lập | Bản sao lưu được bảo vệ trước lỗi hoặc sự cố ảnh hưởng đến môi trường chính |
| Kiểm thử | Thực hiện kiểm thử khôi phục theo lịch và sau thay đổi trọng yếu |
| Bằng chứng | Nhật ký sao lưu, kết quả kiểm tra tính toàn vẹn, biên bản khôi phục và hành động khắc phục |

Các mục tiêu thời gian khôi phục (RTO) và điểm khôi phục (RPO) phải xuất phát từ phân tích tác động kinh doanh và được người có thẩm quyền phê duyệt. Không nên tự đặt một con số chung cho tất cả hệ thống.

### 12.3. Lựa chọn hoạt động kiểm soát

| Mục tiêu thành phần | Hoạt động kiểm soát | Bằng chứng |
|---|---|---|
| Bản sao được tạo đúng phạm vi và lịch | Lập lịch sao lưu, giám sát tác vụ và cảnh báo thất bại | Nhật ký sao lưu và cảnh báo |
| Bản sao được bảo vệ | Phân quyền, mã hóa và tách biệt bản sao theo kiến trúc | Cấu hình, kết quả rà soát quyền |
| Có thể khôi phục | Kiểm thử khôi phục định kỳ trong môi trường phù hợp | Biên bản kiểm thử, thời gian và kết quả |
| Sai lệch được xử lý | Giao người phụ trách và theo dõi hành động khắc phục | Phiếu xử lý, ngày hoàn thành và xác nhận |

### 12.4. Đánh giá và theo dõi

Nếu tỷ lệ tác vụ sao lưu thành công cao nhưng kiểm thử khôi phục thất bại, mục tiêu kiểm soát vẫn chưa đạt. Tổ chức cần xác định nguyên nhân, đánh giá mức ảnh hưởng, kích hoạt phương án dự phòng và cập nhật rủi ro.

Báo cáo định kỳ nên thể hiện tỷ lệ sao lưu thành công, kết quả kiểm thử khôi phục, thời gian khôi phục thực tế so với RTO, mức dữ liệu mất so với RPO và các hành động chưa hoàn thành. Những chỉ số này cung cấp góc nhìn về kết quả, nhưng vẫn cần xem xét bằng chứng và bối cảnh của từng hệ thống.

## 13. Quản trị thay đổi đối với mục tiêu kiểm soát

Mục tiêu kiểm soát có thể cần thay đổi khi tổ chức thay đổi chiến lược, hệ thống, tài sản, nghĩa vụ hoặc mức chấp nhận rủi ro.

Các tình huống thường kích hoạt rà soát:

- Tổ chức triển khai dịch vụ hoặc mô hình kinh doanh mới.
- Dữ liệu được phân loại lại hoặc xuất hiện loại dữ liệu nhạy cảm mới.
- Kiến trúc chuyển sang đám mây, container hoặc nhà cung cấp mới.
- Có sự cố hoặc phát hiện cho thấy mục tiêu hiện tại chưa xử lý được kịch bản.
- Yêu cầu pháp lý, hợp đồng hoặc tiêu chuẩn áp dụng thay đổi.
- Kiểm soát không hiệu quả hoặc chi phí vận hành không còn phù hợp.
- Kết quả kiểm toán chỉ ra khoảng trống về phạm vi hoặc trách nhiệm.

Khi sửa mục tiêu, cần đánh giá ảnh hưởng đến kiểm soát, chỉ số, thủ tục, tài liệu đào tạo và bằng chứng. Thay đổi phải có người đề xuất, người rà soát, người phê duyệt, ngày hiệu lực và lịch sử phiên bản.

Không nên xóa mục tiêu cũ mà không lưu lịch sử nếu nó đã được dùng làm căn cứ cho đánh giá hoặc quyết định. Việc duy trì dấu vết giúp giải thích vì sao yêu cầu thay đổi và tác động của thay đổi đến các kỳ đánh giá trước.

## 14. Những sai lầm thường gặp

**Viết mục tiêu quá chung.** “Bảo đảm an toàn hệ thống” không cho biết tài sản, kết quả, phạm vi hay tiêu chí. Cần cụ thể hóa thành trạng thái có thể kiểm chứng.

**Nhầm mục tiêu với giải pháp.** “Mua phần mềm giám sát” là lựa chọn triển khai. Mục tiêu cần mô tả sự kiện hoặc sai lệch nào phải được phát hiện và xử lý.

**Đặt mục tiêu không gắn với rủi ro.** Nếu không biết mục tiêu xử lý kịch bản nào, tổ chức khó chứng minh giá trị và ưu tiên nguồn lực.

**Chỉ đo số lượng hoạt động.** Số cuộc rà soát hoặc số cảnh báo không tự chứng minh mục tiêu đạt. Cần xem chất lượng, kết quả và hành động xử lý.

**Không xác định phạm vi và chủ sở hữu.** Mục tiêu có thể bị bỏ sót ở một hệ thống hoặc đơn vị nếu không rõ ai chịu trách nhiệm.

**Tạo mục tiêu trùng lặp.** Nhiều mục tiêu gần giống nhau làm tăng chi phí theo dõi và gây nhầm lẫn. Cần xem xét hợp nhất hoặc phân biệt rõ phạm vi.

**Đưa mọi chi tiết kỹ thuật vào câu mục tiêu.** Mục tiêu sẽ nhanh lỗi thời và khó tái sử dụng. Chi tiết cấu hình nên được ghi ở tiêu chuẩn hoặc thủ tục.

**Không cập nhật khi bối cảnh thay đổi.** Mục tiêu cũ có thể không còn xử lý được rủi ro mới. Cần có cơ chế rà soát và quản lý phiên bản.

## 15. Bài tập tình huống

Một công ty cung cấp nền tảng bán hàng trực tuyến cho phép nhân viên hỗ trợ khách hàng truy cập hồ sơ đơn hàng. Qua đánh giá, tổ chức phát hiện một số tài khoản cũ vẫn còn quyền truy cập sau khi nhân viên chuyển bộ phận. Nhật ký truy cập chưa được rà soát thường xuyên, vì vậy việc sử dụng quyền không còn phù hợp có thể không được phát hiện kịp thời.

### Nhiệm vụ

1. Xác định tài sản, mục tiêu kinh doanh và kịch bản rủi ro.
2. Viết hai mục tiêu kiểm soát riêng: một mục tiêu cho cấp quyền và một mục tiêu cho rà soát/thu hồi quyền.
3. Đề xuất ít nhất hai hoạt động kiểm soát cho mỗi mục tiêu.
4. Xác định chỉ số và bằng chứng có thể dùng để đánh giá.
5. Chỉ định vai trò chịu trách nhiệm cho mục tiêu và từng hoạt động.
6. Mô tả hành động cần thực hiện nếu phát hiện quyền truy cập không còn phù hợp.

### Gợi ý phân tích

Tài sản là hồ sơ đơn hàng và dữ liệu khách hàng. Mục tiêu kinh doanh là duy trì dịch vụ hỗ trợ đồng thời bảo vệ thông tin và đáp ứng nghĩa vụ liên quan. Kịch bản rủi ro là nhân viên không còn nhu cầu công việc vẫn truy cập dữ liệu, dẫn đến xem hoặc sử dụng thông tin vượt phạm vi.

Mục tiêu kiểm soát thứ nhất có thể là: “Quyền truy cập hồ sơ đơn hàng phải được cấp theo vai trò và nhu cầu công việc đã được phê duyệt.” Hoạt động có thể gồm yêu cầu cấp quyền, phê duyệt của quản lý và cấp quyền theo vai trò được định nghĩa.

Mục tiêu thứ hai có thể là: “Quyền truy cập không còn phù hợp phải được phát hiện và thu hồi kịp thời khi nhân sự thay đổi vai trò hoặc chấm dứt công việc.” Hoạt động có thể gồm đồng bộ dữ liệu nhân sự với hệ thống danh tính, rà soát quyền định kỳ và cảnh báo tài khoản tồn tại ngoài trạng thái nhân sự hợp lệ.

Chỉ số có thể gồm tỷ lệ yêu cầu có phê duyệt, thời gian thu hồi quyền sau thay đổi nhân sự, tỷ lệ rà soát hoàn thành và số quyền không phù hợp được phát hiện. Bằng chứng gồm yêu cầu, phê duyệt, dữ liệu nhân sự, nhật ký cấp/thu hồi và kết quả rà soát. Khi phát hiện quyền sai, cần thu hồi hoặc giới hạn theo quy trình, đánh giá hoạt động đã diễn ra, xác định ảnh hưởng và lưu hồ sơ xử lý.

## 16. Tự kiểm tra kiến thức

**Câu 1.** Mục tiêu kiểm soát mô tả điều gì?

- A. Tên sản phẩm bảo mật tổ chức sẽ mua.
- B. Kết quả hoặc trạng thái cần đạt để quản lý rủi ro và bảo vệ mục tiêu.
- C. Danh sách nhân sự vận hành hệ thống.
- D. Báo cáo kiểm toán cuối năm.

Đáp án: **B**. Mục tiêu kiểm soát xác định kết quả mong muốn; công cụ và hoạt động cụ thể được lựa chọn để đạt kết quả đó.

**Câu 2.** Vì sao câu “triển khai phần mềm giám sát” chưa phải là một mục tiêu kiểm soát đầy đủ?

Đáp án gợi ý: Câu này nêu giải pháp, chưa mô tả sự kiện cần phát hiện, phạm vi giám sát, thời gian xử lý, trách nhiệm và kết quả mong muốn.

**Câu 3.** Một tổ chức báo cáo 100% tác vụ sao lưu thành công. Có thể kết luận dữ liệu chắc chắn khôi phục được không?

Đáp án: **Không**. Cần kiểm thử khôi phục, kiểm tra tính toàn vẹn, phạm vi bản sao và khả năng đáp ứng RTO/RPO.

**Câu 4.** Một mục tiêu kiểm soát có thể được hỗ trợ bởi nhiều hoạt động kiểm soát không?

Đáp án: **Có**. Một mục tiêu có thể cần phối hợp phòng ngừa, phát hiện và khắc phục; ví dụ quản lý quyền cần phê duyệt, rà soát, ghi nhật ký và thu hồi.

**Câu 5.** Khi nào cần rà soát hoặc cập nhật mục tiêu kiểm soát?

Đáp án gợi ý: Khi tài sản, hệ thống, rủi ro, nghĩa vụ, kiến trúc, hoạt động hoặc khẩu vị rủi ro thay đổi; hoặc khi kiểm toán, sự cố và đánh giá hiệu lực cho thấy mục tiêu chưa phù hợp.

**Câu 6.** Bằng chứng nào giúp đánh giá mục tiêu kiểm soát cấp quyền đã đạt?

Đáp án gợi ý: Hồ sơ yêu cầu và phê duyệt, danh sách quyền thực tế, kết quả rà soát, nhật ký cấp/thu hồi và bằng chứng xử lý các quyền không phù hợp.

---

Mục tiêu kiểm soát giúp tổ chức xác định rõ kết quả cần đạt trước khi lựa chọn giải pháp. Khi mục tiêu gắn với tài sản, kịch bản rủi ro, tiêu chí kiểm chứng, chủ sở hữu và bằng chứng, khung kiểm soát trở thành cơ sở để thiết kế hoạt động, đánh giá hiệu lực và theo dõi rủi ro còn lại một cách nhất quán.
