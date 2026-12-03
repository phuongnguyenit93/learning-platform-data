# Inherent risk

Khi đánh giá một rủi ro an toàn thông tin, tổ chức cần hiểu mức phơi nhiễm trước khi ghi nhận tác dụng của các biện pháp kiểm soát. Nếu chỉ nhìn vào tình trạng đã có kiểm soát, một rủi ro có thể trông nhỏ vì tổ chức đang đầu tư mạnh để ngăn chặn nó. Điều đó không cho biết mức rủi ro sẽ như thế nào nếu các kiểm soát chưa tồn tại, chưa được triển khai hoặc không hoạt động.

**Inherent risk (rủi ro vốn có)** là mức rủi ro gắn với một kịch bản trong bối cảnh hoạt động đã xác định, được đánh giá trước khi tính đến tác dụng của các biện pháp kiểm soát. Đánh giá này giúp tổ chức nhận diện mức phơi nhiễm ban đầu, hiểu vì sao cần kiểm soát và so sánh mức rủi ro đó với mức còn lại sau khi xét hiệu lực kiểm soát.

Bài học này giải thích cách hiểu và đánh giá inherent risk, phân biệt với residual risk, current risk và target risk, cách sử dụng likelihood và impact, cách ghi nhận giả định, và cách chuyển kết quả thành quyết định xử lý rủi ro có thể giải trình.

## 1. Inherent risk là gì?

Inherent risk là rủi ro của một kịch bản trước khi ghi nhận tác dụng của các kiểm soát được thiết kế để ngăn ngừa, phát hiện hoặc giảm hậu quả của kịch bản đó. Khi đánh giá, người phân tích xem xét tài sản, mục tiêu, mối đe dọa, điểm yếu, mức phơi nhiễm và hậu quả có thể xảy ra, nhưng chưa dùng hiệu quả của kiểm soát để hạ mức likelihood hoặc impact.

Ví dụ, một kho lưu trữ đám mây chứa hồ sơ khách hàng có thể được cấu hình để truy cập qua Internet. Trước khi xét các kiểm soát như phân quyền, mã hóa, giám sát và rà soát cấu hình, tổ chức cần hiểu kịch bản người không có quyền truy cập được dữ liệu có thể xảy ra như thế nào và gây hậu quả gì. Đó là cơ sở đánh giá inherent risk.

Inherent risk không có nghĩa là:

- **Kịch bản tồi tệ nhất có thể tưởng tượng:** đánh giá vẫn phải dựa trên kịch bản hợp lý, phạm vi và bối cảnh xác định, không phóng đại hậu quả không có cơ sở.
- **Rủi ro không có bối cảnh:** cần xét loại tài sản, giá trị dữ liệu, môi trường, tác nhân, điểm yếu, hoạt động và mục tiêu của tổ chức.
- **Mức rủi ro chắc chắn xảy ra:** likelihood vẫn có thể thấp dù impact cao; inherent risk là đánh giá khả năng và hậu quả trước kiểm soát.
- **Tổng của mọi rủi ro:** mỗi kịch bản cần được nhận diện và đánh giá riêng trước khi tổng hợp ở cấp danh mục hoặc tổ chức.
- **Một điểm số cố định vĩnh viễn:** khi tài sản, bối cảnh, mối đe dọa hoặc phạm vi thay đổi, đánh giá vốn có có thể phải cập nhật.

Điều quan trọng là tổ chức phải xác định rõ phương pháp của mình: kiểm soát nào được loại khỏi đánh giá inherent, cách xử lý điều kiện nền của hệ thống và cách ghi nhận các giả định. Nếu không có quy ước chung, các đơn vị có thể chấm cùng một kịch bản theo những cơ sở khác nhau.

## 2. Vì sao cần đánh giá inherent risk?

Đánh giá inherent risk giúp nhìn thấy quy mô rủi ro trước khi kiểm soát làm thay đổi khả năng xảy ra hoặc hậu quả. Điều này hỗ trợ tổ chức:

1. **Hiểu mức phơi nhiễm ban đầu:** nhận diện kịch bản có thể gây tổn thất đáng kể nếu không có kiểm soát.
2. **Xác định nhu cầu kiểm soát:** biết vì sao cần phân quyền, mã hóa, giám sát, sao lưu, đào tạo hoặc quản lý nhà cung cấp.
3. **Đánh giá mức giảm rủi ro:** so sánh với residual risk để xem kiểm soát đã làm thay đổi rủi ro đến đâu.
4. **Ưu tiên nguồn lực:** tập trung vào kịch bản có inherent risk cao hoặc có hậu quả nghiêm trọng trước khi cân nhắc năng lực kiểm soát hiện có.
5. **Phát hiện kiểm soát quá yếu hoặc thiếu:** nếu inherent risk cao nhưng residual risk vẫn cao, tổ chức có thể cần hành động bổ sung.
6. **Giải thích quyết định chấp nhận:** lãnh đạo có thể thấy mức phơi nhiễm ban đầu, tác dụng kiểm soát và phần rủi ro còn lại được chấp nhận.
7. **So sánh phương án thiết kế:** khi lựa chọn kiến trúc, nhà cung cấp hoặc quy trình mới, tổ chức có thể so sánh mức rủi ro vốn có của các phương án trước khi quyết định kiểm soát.

Nếu chỉ ghi nhận residual risk, tổ chức có thể bỏ qua việc một hệ thống đang cần nhiều lớp kiểm soát để duy trì mức rủi ro thấp. Khi kiểm soát suy yếu hoặc bị gỡ bỏ, rủi ro có thể tăng nhanh mà không được nhận diện đúng mức độ phụ thuộc.

## 3. Phân biệt inherent risk, residual risk, current risk và target risk

Các thuật ngữ này thường xuất hiện cùng nhau trong hồ sơ rủi ro. Tổ chức cần định nghĩa thống nhất để tránh so sánh các điểm số được tạo ra theo những giả định khác nhau.

| Khái niệm | Ý nghĩa | Kiểm soát được tính đến? |
|---|---|---|
| Inherent risk | Mức rủi ro của kịch bản trước khi xét tác dụng của kiểm soát | Không ghi nhận tác dụng giảm rủi ro của kiểm soát |
| Residual risk | Mức rủi ro còn lại sau khi xét các kiểm soát thực sự đang được triển khai và có hiệu lực | Có, dựa trên bằng chứng về kiểm soát hiện hữu |
| Current risk | Mức rủi ro tại thời điểm đánh giá trong trạng thái vận hành hiện tại | Thường phản ánh kiểm soát đang vận hành; một số phương pháp dùng gần nghĩa residual risk |
| Target residual risk | Mức rủi ro còn lại mà tổ chức dự kiến đạt được sau khi hoàn thành các hành động xử lý đã chọn | Có tính đến kiểm soát dự kiến, nhưng phải ghi rõ đây là trạng thái mục tiêu |

Trong nhiều phương pháp, current risk và residual risk được dùng gần như đồng nghĩa. Một số tổ chức phân biệt current risk là mức rủi ro hiện tại trong bối cảnh thực tế, còn residual risk là phần còn lại sau một tập kiểm soát cụ thể. Vì vậy, hồ sơ cần nêu định nghĩa được áp dụng thay vì giả định mọi tổ chức dùng thuật ngữ giống nhau.

Target residual risk không phải kết quả đã đạt được. Nếu biện pháp mới chỉ được đề xuất, phê duyệt hoặc đang triển khai, không được ghi nhận như một kiểm soát hiện hữu khi chấm residual risk hiện tại. Có thể ước lượng mức mục tiêu sau xử lý, nhưng phải tách riêng với trạng thái thực tế.

### 3.1. Quan hệ giữa các mức rủi ro

```text
Kịch bản + bối cảnh + tài sản + mối đe dọa + điểm yếu
                         ↓
                   Inherent risk
                         ↓
          Xét các kiểm soát hiện có và hiệu lực
                         ↓
                   Residual risk
                         ↓
             So sánh với appetite/limit
                         ↓
             Quyết định xử lý hoặc chấp nhận
                         ↓
       Triển khai hành động và kiểm tra lại
                         ↓
              Target residual risk
```

Inherent risk và residual risk cùng nói về một kịch bản hoặc một phạm vi đã xác định. Nếu phạm vi, tài sản, thời gian, sự kiện hoặc giả định thay đổi giữa hai lần chấm, chênh lệch điểm có thể không phản ánh tác dụng của kiểm soát mà phản ánh việc đã thay đổi đối tượng đánh giá.

## 4. Mối quan hệ với likelihood và impact

Inherent risk thường được đánh giá bằng cách xem xét likelihood và impact trước khi ghi nhận tác dụng kiểm soát. Residual risk được đánh giá lại sau khi xem xét hiệu lực của các kiểm soát hiện có.

| Thành phần | Khi đánh giá inherent risk | Khi đánh giá residual risk |
|---|---|---|
| Kịch bản | Giữ cùng một mô tả sự kiện và phạm vi | Giữ cùng kịch bản để so sánh; nếu thay đổi phải ghi lý do |
| Likelihood | Ước lượng khả năng xảy ra trước tác dụng giảm rủi ro của kiểm soát | Ước lượng lại sau khi xét kiểm soát phòng ngừa và các kiểm soát có thể hạn chế sự kiện leo thang |
| Impact | Ước lượng hậu quả trước tác dụng giảm thiểu của kiểm soát | Ước lượng lại nếu kiểm soát thực sự giới hạn phạm vi, thời gian hoặc mức hậu quả |
| Bằng chứng | Bối cảnh, tài sản, mối đe dọa, điểm yếu, mức phơi nhiễm và giả định | Bằng chứng thiết kế, triển khai, vận hành và hiệu lực kiểm soát |
| Kết quả | Mức rủi ro vốn có | Mức rủi ro còn lại trong trạng thái hiện tại |

Không phải mọi kiểm soát đều tác động đến cả likelihood và impact. Kiểm soát phòng ngừa thường làm giảm khả năng sự kiện xảy ra. Kiểm soát phát hiện và ứng phó có thể giới hạn thời gian tồn tại, phạm vi lan truyền hoặc mức tổn thất, từ đó có thể giảm impact của kịch bản đã xác định. Kiểm soát khôi phục có thể giảm thời gian gián đoạn hoặc mức mất dữ liệu.

Ví dụ, MFA có thể làm giảm khả năng tài khoản bị chiếm quyền thành công. Phân đoạn mạng có thể giới hạn số hệ thống bị ảnh hưởng khi một tài khoản bị xâm nhập. Sao lưu đã kiểm thử có thể giảm hậu quả mất dữ liệu hoặc gián đoạn kéo dài. Khi chấm residual risk, cần xác định kiểm soát nào ảnh hưởng đến thành phần nào và có bằng chứng gì.

## 5. Xác định ranh giới đánh giá inherent risk

Trước khi chấm điểm, cần làm rõ ranh giới để tránh vô tình tính tác dụng kiểm soát vào inherent risk hoặc phóng đại rủi ro.

### 5.1. Xác định tài sản và mục tiêu

Chọn tài sản, dịch vụ, quy trình hoặc hoạt động cần đánh giá. Xác định giá trị và mục tiêu cần bảo vệ như bảo mật, toàn vẹn, khả dụng, quyền riêng tư, tuân thủ, an toàn con người, tài chính hoặc uy tín.

Ví dụ, “hệ thống đám mây” là phạm vi quá rộng. “Kho lưu trữ chứa hồ sơ định danh và thông tin liên hệ của khách hàng, được ứng dụng chăm sóc khách hàng truy cập” cụ thể hơn và giúp xác định hậu quả.

### 5.2. Xác định sự kiện rủi ro

Mô tả sự kiện có thể xảy ra, không chỉ ghi tên mối đe dọa hoặc điểm yếu. “Mật khẩu yếu” là điểm yếu; “tài khoản hỗ trợ bị chiếm quyền và được dùng để tải hồ sơ khách hàng” là một sự kiện có thể phân tích.

### 5.3. Xác định bối cảnh và giả định trước kiểm soát

Ghi nhận mức phơi nhiễm, số lượng người dùng, loại dữ liệu, phụ thuộc, môi trường triển khai, năng lực tác nhân và điều kiện hoạt động. Không đưa tác dụng của các kiểm soát đang được đánh giá vào điểm inherent. Tuy nhiên, không được bỏ qua các đặc điểm vốn có của tài sản và môi trường: loại dữ liệu, kiến trúc, kết nối Internet, vị trí địa lý và mức độ phụ thuộc vẫn là bối cảnh của kịch bản.

### 5.4. Phân biệt điều kiện nền với kiểm soát

Một số đặc điểm của hệ thống có thể khó phân loại. Ví dụ, hệ thống chạy trong mạng nội bộ là đặc điểm kiến trúc và mức phơi nhiễm; tường lửa, kiểm soát truy cập mạng và giám sát là các kiểm soát. Tổ chức cần định nghĩa rõ điều kiện nào thuộc bối cảnh nền và điều kiện nào được xem là biện pháp kiểm soát để các nhóm chấm nhất quán.

### 5.5. Chọn khung thời gian

Likelihood cần có khoảng thời gian rõ ràng, chẳng hạn 12 tháng hoặc vòng đời dự án. Inherent risk và residual risk phải sử dụng cùng khung thời gian khi so sánh, trừ khi phương pháp có lý do khác và ghi rõ sự khác biệt.

## 6. Quy trình đánh giá inherent risk

Quy trình dưới đây có thể áp dụng cho một kịch bản rủi ro trong sổ đăng ký rủi ro.

### Bước 1: Xác định phạm vi và mục tiêu

Chọn tài sản, dịch vụ, quy trình, đơn vị và khoảng thời gian đánh giá. Xác định mục tiêu hoặc nghĩa vụ có thể bị ảnh hưởng. Tham chiếu danh mục tài sản, phân loại dữ liệu, BIA, sơ đồ kiến trúc và các phụ thuộc liên quan.

### Bước 2: Xây dựng kịch bản rủi ro

Kết nối nguồn rủi ro, điều kiện hoặc điểm yếu, sự kiện, hậu quả và mục tiêu. Có thể sử dụng mẫu:

> Do **[nguồn rủi ro]**, trong bối cảnh **[tài sản/phạm vi/điều kiện]**, **[sự kiện]** có thể xảy ra, dẫn đến **[hậu quả]** và ảnh hưởng đến **[mục tiêu]**.

Kịch bản cần đủ cụ thể để người đánh giá hiểu cùng một sự kiện. Nếu có nhiều sự kiện với hậu quả hoặc cách xử lý khác nhau, nên tách thành các kịch bản riêng.

### Bước 3: Xác định bối cảnh trước kiểm soát

Ghi nhận mức phơi nhiễm, số lượng tài sản hoặc chủ thể bị ảnh hưởng, loại dữ liệu, đường truy cập, mối đe dọa, điểm yếu và phụ thuộc. Xác định các giả định quan trọng và nguồn dữ liệu. Không ghi nhận điểm giảm rủi ro từ kiểm soát trong bước này.

### Bước 4: Ước lượng inherent likelihood

Đánh giá khả năng kịch bản xảy ra trong khung thời gian đã chọn. Cân nhắc lịch sử sự cố, cơ hội phơi nhiễm, mức độ hoạt động của mối đe dọa, năng lực tác nhân, điểm yếu và điều kiện môi trường. Dùng thang likelihood đã được tổ chức phê duyệt và ghi căn cứ.

### Bước 5: Ước lượng inherent impact

Đánh giá hậu quả nếu sự kiện xảy ra trước khi tính đến tác dụng giảm thiểu của kiểm soát. Xem xét bảo mật, toàn vẹn, khả dụng, quyền riêng tư, pháp lý, tài chính, vận hành, uy tín và an toàn con người khi phù hợp. Ghi phạm vi, thời gian và giả định về hậu quả.

### Bước 6: Xác định inherent risk level

Kết hợp likelihood và impact theo ma trận hoặc quy tắc đã được phê duyệt. Không tự tạo cách nhân hoặc quy đổi điểm ngoài phương pháp của tổ chức. Nếu dùng thang thứ bậc, cần nhớ điểm số là phân loại phục vụ ưu tiên, không nhất thiết là đại lượng toán học có khoảng cách bằng nhau.

### Bước 7: Ghi nhận kết quả và mức độ tin cậy

Lưu điểm theo từng chiều, mức tổng thể, căn cứ, giả định, khoảng trống dữ liệu, người đánh giá và ngày đánh giá. Nếu chưa đủ thông tin, đánh dấu kết quả sơ bộ và giao nhiệm vụ xác minh.

### Bước 8: Xác định và đánh giá kiểm soát hiện có

Sau khi ghi nhận inherent risk, lập danh sách kiểm soát liên quan. Xác định mục đích, chủ sở hữu, phạm vi, thiết kế, cách triển khai và bằng chứng vận hành. Việc này tạo cơ sở để đánh giá residual risk ở bước tiếp theo.

### Bước 9: Đánh giá residual risk và so sánh với appetite

Ước lượng lại likelihood và impact sau khi xét kiểm soát thực sự có hiệu lực. Xác định mức rủi ro còn lại, so sánh với khẩu vị và giới hạn. Nếu residual risk vượt ngưỡng, đề xuất xử lý, chuyển cấp hoặc xin quyết định chấp nhận theo đúng thẩm quyền.

## 7. Ví dụ thang điểm và cách so sánh

Tổ chức có thể dùng ma trận likelihood-impact đã phê duyệt để phân loại rủi ro. Bảng dưới đây chỉ minh họa cách diễn đạt mức inherent và residual, không phải ngưỡng áp dụng chung.

| Mức | Likelihood | Impact | Cách hiểu chung |
|---:|---|---|---|
| 1 | Rất hiếm | Không đáng kể | Khả năng rất thấp và hậu quả nhỏ |
| 2 | Hiếm | Nhỏ | Có thể xảy ra nhưng không thường gặp; hậu quả cục bộ |
| 3 | Có thể | Trung bình | Có đường dẫn khả thi; hậu quả ảnh hưởng quy trình hoặc nhóm người dùng |
| 4 | Có khả năng cao | Lớn | Có nhiều điều kiện thuận lợi; hậu quả ảnh hưởng dịch vụ hoặc dữ liệu trọng yếu |
| 5 | Gần như chắc chắn | Rất lớn | Sự kiện được kỳ vọng xảy ra; hậu quả đe dọa mục tiêu trọng yếu |

Không nên hiểu bảng này là công thức tự động ghép hai mức. Tổ chức cần dùng ma trận risk level chính thức để xác định vùng thấp, trung bình, cao hoặc rất cao. Một số ma trận có thể phân loại hai tổ hợp điểm giống nhau vào cùng một vùng; một số điều kiện đặc biệt có thể kích hoạt mức tối thiểu theo quy định.

### 7.1. Ví dụ: tài khoản hỗ trợ bị chiếm quyền

Một doanh nghiệp có hệ thống hỗ trợ khách hàng trên nền tảng đám mây. Tài khoản của nhân viên hỗ trợ có thể truy cập hồ sơ khách hàng. Kịch bản được xác định như sau:

> Do đối tượng bên ngoài thực hiện chiến dịch phishing và nhân viên có thể cung cấp thông tin đăng nhập, tài khoản hỗ trợ có thể bị chiếm quyền và được dùng để truy cập trái phép hồ sơ khách hàng, gây lộ dữ liệu và ảnh hưởng đến cam kết bảo mật.

**Đánh giá inherent risk:**

- Tài khoản được truy cập qua Internet và có quyền xem nhiều hồ sơ khách hàng.
- Chiến dịch phishing là mối đe dọa có tiền lệ trong môi trường hoạt động.
- Khi chưa xét MFA, lọc email, giám sát đăng nhập và giới hạn quyền, đường dẫn chiếm quyền có thể khả thi.
- Nếu truy cập thành công, dữ liệu của nhiều khách hàng có thể bị xem hoặc tải xuống.
- Nhóm đánh giá minh họa likelihood vốn có ở mức 4 và impact vốn có ở mức 4. Mức rủi ro tổng thể phải được tra theo ma trận của tổ chức.

**Đánh giá kiểm soát và residual risk:**

| Kiểm soát | Tác dụng dự kiến | Bằng chứng cần kiểm tra |
|---|---|---|
| MFA chống phishing | Giảm khả năng thông tin đăng nhập bị sử dụng thành công | Cấu hình, phạm vi tài khoản, báo cáo ngoại lệ, kết quả kiểm thử |
| Lọc email và bảo vệ liên kết | Giảm cơ hội email độc hại đến người dùng | Báo cáo chặn, mẫu thư lọt qua, cấu hình và kiểm thử |
| Quyền tối thiểu | Giảm số hồ sơ mà tài khoản có thể truy cập | Ma trận quyền, kết quả rà soát quyền, log truy cập |
| Giám sát đăng nhập bất thường | Phát hiện và hỗ trợ khóa tài khoản sớm | Quy tắc cảnh báo, lịch trực, hồ sơ xử lý cảnh báo |
| Quy trình ứng phó | Giới hạn thời gian và phạm vi sự cố | Kết quả diễn tập, thời gian phát hiện/khóa tài khoản, hồ sơ sự cố |

Giả sử các kiểm soát đã được triển khai rộng, kiểm thử đạt yêu cầu và không có ngoại lệ trọng yếu, nhóm đánh giá có thể ước lượng likelihood còn lại ở mức 2 hoặc 3 tùy bằng chứng. Impact có thể vẫn ở mức 4 nếu khi tài khoản bị chiếm quyền, quyền truy cập còn lại vẫn cho phép xem nhiều hồ sơ. Nếu quyền được phân đoạn theo từng nhóm khách hàng và giám sát giúp thu hồi nhanh, impact của kịch bản có thể giảm, nhưng phải có bằng chứng rằng phạm vi hậu quả thực sự bị giới hạn.

Điểm residual risk cuối cùng cần dựa trên đánh giá kiểm soát thực tế. Không được tự động giảm hai bậc chỉ vì có năm kiểm soát trong bảng. Mỗi kiểm soát cần được xem xét về thiết kế, phạm vi bao phủ và hiệu lực vận hành.

## 8. Đánh giá hiệu lực kiểm soát trước khi xác định residual risk

Sự tồn tại của một kiểm soát trong chính sách hoặc danh sách công cụ không chứng minh kiểm soát có hiệu lực. Trước khi giảm điểm từ inherent sang residual, cần đánh giá tối thiểu ba khía cạnh:

1. **Thiết kế (design):** kiểm soát có xử lý đúng nguyên nhân hoặc đường dẫn của kịch bản không? Có phù hợp với mục tiêu, rủi ro và phạm vi không?
2. **Triển khai (implementation):** kiểm soát đã được cấu hình và áp dụng cho các tài sản, người dùng, quy trình liên quan chưa? Có ngoại lệ hoặc phạm vi bỏ sót không?
3. **Vận hành (operating effectiveness):** kiểm soát có hoạt động ổn định trong thời gian đánh giá không? Có bằng chứng kiểm thử, giám sát, rà soát và xử lý sai lệch không?

Ví dụ, chính sách yêu cầu MFA cho mọi tài khoản đặc quyền là bằng chứng về thiết kế chính sách. Báo cáo cấu hình cho thấy MFA bật trên các tài khoản trong phạm vi là bằng chứng triển khai. Nhật ký xác thực, kiểm thử tình huống bypass, rà soát ngoại lệ và hồ sơ khắc phục cung cấp thêm bằng chứng về vận hành.

### 8.1. Bằng chứng có thể sử dụng

| Loại bằng chứng | Câu hỏi cần trả lời |
|---|---|
| Chính sách và tiêu chuẩn | Kiểm soát được yêu cầu như thế nào? Phạm vi nào phải tuân thủ? |
| Cấu hình và danh sách tài sản | Kiểm soát đã được triển khai ở đâu và cho đối tượng nào? |
| Nhật ký và báo cáo giám sát | Kiểm soát có hoạt động và phát hiện sự kiện không? |
| Kết quả kiểm thử | Kiểm soát có ngăn chặn hoặc giới hạn kịch bản theo thiết kế không? |
| Rà soát quyền và ngoại lệ | Có quyền quá rộng, tài khoản bỏ sót hoặc ngoại lệ hết hạn không? |
| Hồ sơ sự cố và khắc phục | Khi kiểm soát thất bại, tổ chức phát hiện và xử lý ra sao? |
| Diễn tập phục hồi | Biện pháp giảm thiểu hậu quả có thực sự đáp ứng thời gian và phạm vi yêu cầu không? |

Nếu bằng chứng yếu hoặc đã lỗi thời, không nên ghi nhận toàn bộ tác dụng kiểm soát. Có thể đánh dấu mức tin cậy thấp, yêu cầu kiểm thử hoặc giữ residual risk ở mức thận trọng theo phương pháp đã phê duyệt.

## 9. Cách kiểm soát làm thay đổi likelihood và impact

Phân tích kiểm soát cần liên kết với kịch bản. Không phải kiểm soát nào cũng giảm cùng một thành phần.

| Nhóm kiểm soát | Tác động thường gặp | Ví dụ |
|---|---|---|
| Phòng ngừa | Giảm khả năng sự kiện khởi phát hoặc thành công | MFA, vá lỗi, quyền tối thiểu, lọc email |
| Phát hiện | Giảm thời gian không phát hiện; có thể hạn chế sự kiện leo thang và phạm vi hậu quả | EDR, SIEM, cảnh báo truy cập bất thường |
| Ứng phó | Hạn chế thời gian, phạm vi hoặc hậu quả sau khi sự kiện bắt đầu | Cô lập thiết bị, khóa tài khoản, quy trình điều phối sự cố |
| Phục hồi | Giảm thời gian gián đoạn, mức mất dữ liệu hoặc chi phí khôi phục | Bản sao lưu, DR site, kiểm thử khôi phục |
| Chuyển giao/chia sẻ | Phân bổ một phần hậu quả tài chính hoặc trách nhiệm theo thỏa thuận | Bảo hiểm, hợp đồng dịch vụ, điều khoản bồi thường |

Chuyển giao không nhất thiết làm giảm likelihood hoặc impact kỹ thuật. Bảo hiểm có thể giảm phần tổn thất tài chính mà tổ chức phải tự gánh chịu, nhưng không làm dữ liệu bị lộ trở lại an toàn hoặc loại bỏ nghĩa vụ pháp lý. Hợp đồng với nhà cung cấp cũng không bảo đảm nhà cung cấp có thể khôi phục đúng thời hạn nếu năng lực và điều khoản không được kiểm chứng.

Đối với kiểm soát phát hiện, cần làm rõ sự kiện được định nghĩa ở giai đoạn nào. Nếu kịch bản là “tài khoản bị chiếm quyền”, cảnh báo có thể không ngăn được việc chiếm quyền ban đầu nhưng giúp ngăn truy cập sâu hơn. Nếu kịch bản là “tài khoản bị chiếm quyền và dữ liệu bị tải xuống”, phát hiện sớm có thể giảm khả năng kịch bản hoàn tất hoặc giảm phạm vi dữ liệu bị lấy. Ranh giới kịch bản quyết định cách phản ánh tác dụng.

## 10. Từ residual risk đến quyết định xử lý

Sau khi xác định residual risk, tổ chức so sánh kết quả với khẩu vị và giới hạn rủi ro. Các lựa chọn xử lý thường gồm:

- **Tránh rủi ro:** dừng hoặc thay đổi hoạt động tạo ra rủi ro không thể chấp nhận.
- **Giảm rủi ro:** bổ sung hoặc cải thiện kiểm soát để giảm likelihood, impact hoặc cả hai.
- **Chia sẻ/chuyển giao:** phân bổ một phần rủi ro qua hợp đồng, nhà cung cấp hoặc bảo hiểm, đồng thời vẫn quản lý phần trách nhiệm còn lại.
- **Chấp nhận rủi ro:** giữ lại residual risk khi quyết định phù hợp khẩu vị, thẩm quyền, nghĩa vụ và điều kiện của tổ chức.

Nếu residual risk vượt khẩu vị, cần có hành động, chủ sở hữu, thời hạn, nguồn lực và cơ chế chuyển cấp. Nếu tổ chức đề xuất chấp nhận tạm thời, hồ sơ cần ghi lý do, phạm vi, thời hạn, kiểm soát bù trừ, người phê duyệt và điều kiện xem xét lại. Việc chấp nhận không làm biến mất rủi ro và không thay thế nghĩa vụ pháp lý hoặc hợp đồng.

Target residual risk là mức dự kiến sau khi hoàn tất hành động. Cần ghi rõ kiểm soát nào chưa triển khai, thời gian dự kiến, phụ thuộc, rủi ro trong giai đoạn chuyển tiếp và cách xác minh kết quả. Sau khi triển khai, phải kiểm tra hiệu lực và đánh giá lại để xác nhận mức thực tế.

## 11. Ghi nhận inherent và residual risk trong Risk Register

Một hồ sơ có thể lưu cả hai mức trong cùng bản ghi để theo dõi quá trình xử lý. Cần tránh chỉ ghi điểm cuối cùng mà không có căn cứ về mức vốn có và kiểm soát.

| Trường | Nội dung cần ghi |
|---|---|
| Mã/tên rủi ro | Mã định danh và tên kịch bản cụ thể |
| Tài sản/mục tiêu | Hệ thống, dữ liệu, dịch vụ, quy trình và mục tiêu bị ảnh hưởng |
| Kịch bản | Nguồn rủi ro, điều kiện, sự kiện và hậu quả |
| Khung thời gian | Kỳ đánh giá likelihood |
| Inherent likelihood/impact | Điểm và căn cứ trước khi xét kiểm soát |
| Inherent risk level | Mức tổng thể theo ma trận được phê duyệt |
| Kiểm soát hiện có | Mô tả, chủ sở hữu, phạm vi và loại kiểm soát |
| Bằng chứng hiệu lực | Kết quả kiểm thử, nhật ký, cấu hình, rà soát và diễn tập |
| Residual likelihood/impact | Điểm sau khi xét kiểm soát thực tế |
| Residual risk level | Mức rủi ro còn lại theo cùng phương pháp |
| Appetite/limit | Ngưỡng áp dụng và trạng thái so sánh |
| Quyết định xử lý | Tránh, giảm, chia sẻ/chuyển giao hoặc chấp nhận |
| Target residual risk | Mức dự kiến sau khi hoàn thành hành động, nếu có |
| Chủ sở hữu và hạn xử lý | Người chịu trách nhiệm, thời hạn và trạng thái |
| Giả định và độ tin cậy | Khoảng trống dữ liệu, nguồn thông tin, người đánh giá và ngày cập nhật |

Giữ cùng mã kịch bản và phạm vi khi cập nhật các lần đánh giá để có thể truy vết. Nếu kịch bản thay đổi, cần tạo phiên bản hoặc bản ghi mới theo quy tắc quản lý của tổ chức, đồng thời giải thích vì sao không thể so sánh trực tiếp với điểm cũ.

## 12. Những sai lầm thường gặp

- **Đồng nhất inherent risk với mức rủi ro cao nhất có thể tưởng tượng:** đánh giá phải dựa trên kịch bản hợp lý và bối cảnh có căn cứ.
- **Tính kiểm soát vào inherent risk:** làm giảm mức vốn có trước khi ghi nhận điểm ban đầu khiến tổ chức không thấy mức phơi nhiễm trước kiểm soát.
- **Dùng kịch bản khác nhau để so sánh:** thay đổi phạm vi, tài sản hoặc hậu quả giữa hai lần chấm khiến chênh lệch không còn phản ánh hiệu quả kiểm soát.
- **Coi kiểm soát trên giấy là kiểm soát hiệu lực:** chính sách hoặc công cụ chưa chứng minh triển khai và vận hành.
- **Tự động trừ điểm theo số lượng kiểm soát:** nhiều kiểm soát không đồng nghĩa mức rủi ro giảm tương ứng; cần xét thiết kế, phạm vi và hiệu lực.
- **Cho rằng mọi kiểm soát đều giảm likelihood:** sao lưu hoặc ứng phó có thể chủ yếu giảm impact; cần liên kết với kịch bản.
- **Bỏ qua điều kiện nền:** không xét mức phơi nhiễm, loại dữ liệu, kiến trúc và phụ thuộc sẽ làm đánh giá vốn có thiếu thực tế.
- **Đánh giá target như trạng thái hiện tại:** kiểm soát chưa hoàn thành không được tính vào residual risk hiện tại.
- **Không xác định appetite và thẩm quyền:** có điểm residual nhưng không biết vượt ngưỡng hay ai được quyết định sẽ làm hồ sơ thiếu khả năng hành động.
- **Không cập nhật khi bối cảnh thay đổi:** thay đổi hệ thống, mối đe dọa, nhà cung cấp hoặc mục tiêu có thể làm cả inherent và residual risk thay đổi.
- **Không lưu bằng chứng và giả định:** điểm số không có căn cứ sẽ khó được rà soát, giải thích hoặc kiểm toán.

## 13. Bài tập tự kiểm tra

Một doanh nghiệp sử dụng nền tảng đám mây để lưu hồ sơ khách hàng. Kho lưu trữ có thể được truy cập từ Internet. Tổ chức đã triển khai mã hóa dữ liệu, MFA cho nhân viên, rà soát quyền hằng quý và giám sát tải xuống bất thường. Tuy nhiên, báo cáo gần nhất cho thấy một số tài khoản dịch vụ chưa nằm trong phạm vi MFA và chưa có bằng chứng kiểm thử đầy đủ cho cảnh báo tải dữ liệu.

Hãy đánh giá kịch bản:

> Tài khoản có quyền truy cập kho lưu trữ bị chiếm quyền và được sử dụng để tải hồ sơ khách hàng trái phép.

Trả lời:

1. Mô tả inherent risk trước khi tính đến các kiểm soát đã nêu.
2. Xác định các kiểm soát có thể làm giảm likelihood và các kiểm soát có thể làm giảm impact.
3. Phân biệt bằng chứng thiết kế, triển khai và vận hành của từng kiểm soát.
4. Nêu những thông tin còn thiếu trước khi chấm residual risk.
5. Đề xuất cách ghi nhận residual risk và hành động nếu mức này vượt appetite.

**Gợi ý trả lời:**

- Inherent risk cần xem xét khả năng tài khoản có quyền truy cập Internet bị chiếm quyền trong bối cảnh có dữ liệu khách hàng và kho lưu trữ có mức phơi nhiễm đã nêu. Hậu quả có thể gồm dữ liệu bị truy cập hoặc tải xuống trái phép, nghĩa vụ điều tra và ảnh hưởng niềm tin. Khi chấm inherent, chưa giảm điểm vì MFA, mã hóa, rà soát quyền hoặc giám sát.
- MFA và rà soát quyền có thể giảm khả năng chiếm quyền thành công hoặc giảm phạm vi truy cập. Mã hóa có thể giảm khả năng đọc dữ liệu nếu khóa được bảo vệ độc lập và kẻ tấn công không truy cập được dữ liệu ở dạng rõ. Giám sát tải xuống có thể giúp phát hiện và giới hạn phạm vi nếu cảnh báo hoạt động và phản ứng kịp thời.
- Chính sách MFA là bằng chứng thiết kế; danh sách tài khoản và cấu hình là bằng chứng triển khai; log xác thực và kiểm thử bypass là bằng chứng vận hành. Tương tự, cần xem cấu hình mã hóa, quyền truy cập khóa và kiểm thử khôi phục; với giám sát, cần xem rule, độ bao phủ, lịch trực, cảnh báo mẫu và hồ sơ xử lý.
- Cần xác minh số tài khoản dịch vụ, quyền thực tế, cách dữ liệu được mã hóa, vị trí và quyền truy cập khóa, khả năng tải hàng loạt, log đầy đủ hay không, ngưỡng cảnh báo và thời gian phản ứng.
- Chỉ sau khi xác minh kiểm soát mới ước lượng residual likelihood và impact. Nếu residual risk vượt appetite, lập kế hoạch khắc phục, giới hạn quyền, mở rộng MFA, kiểm thử cảnh báo, giao chủ sở hữu và thời hạn; mọi ngoại lệ cần được phê duyệt theo thẩm quyền.

Điểm số cụ thể phụ thuộc thang và ma trận của tổ chức, dữ liệu thực tế và định nghĩa kịch bản. Không thể suy ra residual risk thấp chỉ vì có bốn biện pháp kiểm soát được liệt kê.

## 14. Kết nối inherent risk với chu trình quản trị rủi ro

Inherent risk giúp tổ chức hiểu mức phơi nhiễm trước kiểm soát. Residual risk cho biết phần rủi ro còn lại sau khi xét hiệu lực kiểm soát. Hai kết quả được so sánh với khẩu vị và giới hạn để xác định có cần xử lý, chuyển cấp hoặc chấp nhận hay không. Khi biện pháp mới được triển khai, tổ chức kiểm tra hiệu lực và đánh giá lại.

```text
Nhận diện tài sản và mục tiêu
              ↓
       Xây dựng kịch bản
              ↓
      Đánh giá inherent risk
              ↓
    Nhận diện và kiểm tra kiểm soát
              ↓
      Đánh giá residual risk
              ↓
     So sánh với risk appetite
              ↓
 Xử lý / Chia sẻ / Tránh / Chấp nhận
              ↓
   Kiểm tra hiệu lực và đánh giá lại
```

Đánh giá inherent risk có giá trị khi tổ chức giữ được ranh giới rõ ràng giữa bối cảnh rủi ro và tác dụng kiểm soát, sử dụng cùng một kịch bản khi so sánh và lưu bằng chứng cho từng kết luận. Cách làm này giúp lãnh đạo hiểu mức phơi nhiễm ban đầu, hiệu quả kiểm soát và phần rủi ro còn lại cần được quản trị.
