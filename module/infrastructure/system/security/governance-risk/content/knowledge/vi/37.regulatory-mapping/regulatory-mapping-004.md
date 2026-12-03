# Phân tích khoảng trống

Trong chương **Mapping quy định**, phân tích khoảng trống là quá trình so sánh các nghĩa vụ và yêu cầu áp dụng với tình trạng kiểm soát thực tế của tổ chức để xác định phần còn thiếu, chưa đầy đủ, chưa được triển khai hoặc chưa có bằng chứng chứng minh. Kết quả cho biết tổ chức đang đáp ứng đến đâu, cần khắc phục điều gì, ai chịu trách nhiệm và mức ưu tiên ra sao.

Trong module **SECURITY_GOVERNANCE_RISK**, phân tích khoảng trống kết nối yêu cầu pháp lý, quy định ngành, hợp đồng, tiêu chuẩn và chính sách với quản trị rủi ro an toàn thông tin. Một hoạt động mapping tốt giúp tổ chức hiểu nghĩa vụ nào áp dụng cho pháp nhân, dịch vụ, dữ liệu và địa điểm cụ thể; chuyển nghĩa vụ thành yêu cầu có thể kiểm tra; liên kết chúng với rủi ro, kiểm soát và bằng chứng; sau đó theo dõi khoảng trống đến khi được xử lý hoặc có quyết định hợp lệ.

## 1. Phân tích khoảng trống là gì?

**Phân tích khoảng trống (gap analysis)** là phương pháp xác định sự khác biệt giữa trạng thái hiện tại và trạng thái mục tiêu theo một tập tiêu chí đã xác định. Trong mapping quy định, trạng thái mục tiêu là các nghĩa vụ hoặc yêu cầu có hiệu lực và áp dụng cho tổ chức; trạng thái hiện tại được xác định qua chính sách, quy trình, kiểm soát, hệ thống, hồ sơ và kết quả vận hành.

Ví dụ, một nghĩa vụ yêu cầu tổ chức kiểm soát quyền truy cập dữ liệu nhạy cảm. Tổ chức đã có quy trình cấp quyền nhưng chưa rà soát định kỳ, chưa lưu bằng chứng phê duyệt và chưa thu hồi quyền khi nhân viên chuyển vị trí. Đây là khoảng trống về thiết kế hoặc vận hành tùy nội dung yêu cầu và cách kiểm soát được quy định. Phân tích cần chỉ ra chính xác yêu cầu nào chưa được đáp ứng, phạm vi bị ảnh hưởng, rủi ro phát sinh và hành động cần thực hiện.

Phân tích khoảng trống không chỉ là đánh dấu một điều khoản là “đạt” hoặc “không đạt”. Nó cần giải thích:
- Nghĩa vụ hoặc yêu cầu nào áp dụng?
- Yêu cầu đó được diễn giải thành kết quả cần đạt nào?
- Kiểm soát hiện tại đáp ứng yêu cầu đến mức nào?
- Bằng chứng nào hỗ trợ kết luận?
- Khoảng trống nằm ở thiết kế, triển khai, vận hành, phạm vi hay bằng chứng?
- Hậu quả và mức ưu tiên của khoảng trống là gì?
- Ai chịu trách nhiệm, thời hạn và biện pháp khắc phục ra sao?

## 2. Phân biệt regulatory mapping, compliance assessment và gap analysis

Ba hoạt động có quan hệ chặt chẽ nhưng trả lời những câu hỏi khác nhau.

| Hoạt động | Câu hỏi chính | Kết quả |
|---|---|---|
| Regulatory mapping — Ánh xạ quy định | Những nghĩa vụ nào áp dụng và chúng liên quan đến hoạt động, dữ liệu, hệ thống, kiểm soát nào? | Danh mục nghĩa vụ, yêu cầu và liên kết đến kiểm soát |
| Compliance assessment — Đánh giá tuân thủ | Tổ chức đang đáp ứng từng nghĩa vụ đến mức nào? | Kết quả đánh giá, bằng chứng và nhận định tuân thủ |
| Gap analysis — Phân tích khoảng trống | Còn thiếu gì so với yêu cầu và cần làm gì để đáp ứng? | Danh sách khoảng trống, mức ưu tiên và kế hoạch khắc phục |

Có thể hình dung luồng công việc như sau:

~~~mermaid
flowchart TD
    A["Nguồn quy định và cam kết"] --> B["Xác định nghĩa vụ áp dụng"]
    B --> C["Chuyển thành yêu cầu kiểm chứng"]
    C --> D["Ánh xạ với rủi ro và kiểm soát"]
    D --> E["Thu thập và đánh giá evidence"]
    E --> F["Xác định khoảng trống"]
    F --> G["Đánh giá mức độ và ưu tiên"]
    G --> H["Lập kế hoạch khắc phục"]
    H --> I["Triển khai và xác minh"]
    I --> J["Cập nhật mapping và theo dõi thay đổi"]
~~~

Mapping là nền tảng để đánh giá có cấu trúc. Gap analysis là kết quả so sánh giữa nghĩa vụ và năng lực kiểm soát hiện tại. Khi nguồn quy định hoặc hoạt động kinh doanh thay đổi, mapping và đánh giá khoảng trống cần được cập nhật.

## 3. Xác định nguồn quy định và nghĩa vụ

Nghĩa vụ tuân thủ có thể đến từ nhiều nguồn. Không phải mọi nguồn đều có tính ràng buộc như nhau, vì vậy cần ghi rõ căn cứ và bản chất của từng yêu cầu.

| Nguồn | Ví dụ | Cách xác định tính áp dụng |
|---|---|---|
| Luật và văn bản dưới luật | Luật, nghị định, thông tư, quyết định hoặc văn bản hướng dẫn | Xem pháp nhân, hoạt động, dữ liệu, địa bàn, ngày hiệu lực và điều khoản chuyển tiếp |
| Yêu cầu cơ quan quản lý | Giấy phép, điều kiện hoạt động, chỉ đạo hoặc yêu cầu báo cáo | Xác minh cơ quan có thẩm quyền, đối tượng và thời hạn |
| Quy định ngành | Yêu cầu đối với tài chính, thanh toán, viễn thông, y tế hoặc lĩnh vực chuyên biệt | Xác định giấy phép, vai trò và phạm vi dịch vụ |
| Hợp đồng | Điều khoản bảo mật, SLA, quyền audit, thông báo sự cố | Xác định bên ký, dịch vụ, dữ liệu và thời hạn hợp đồng |
| Tiêu chuẩn hoặc chương trình chứng nhận | Tiêu chuẩn hệ thống quản lý, bộ tiêu chí hoặc yêu cầu chương trình | Xác định tổ chức tự nguyện cam kết hay bị ràng buộc bởi hợp đồng/chứng nhận |
| Chính sách nội bộ | Chính sách an toàn thông tin, quản lý truy cập, lưu giữ dữ liệu | Kiểm tra phiên bản, phê duyệt, phạm vi và hiệu lực |
| Cam kết với khách hàng hoặc đối tác | Cam kết công khai, điều kiện cung cấp dịch vụ, yêu cầu mua sắm | Xác định nội dung cam kết, người nhận và tính ràng buộc |
| Quy tắc nghề nghiệp hoặc hướng dẫn | Hướng dẫn thực hành, quy tắc hiệp hội | Xác định đây là nghĩa vụ bắt buộc, cam kết hay nguồn tham khảo |

Một tiêu chuẩn tự nguyện có thể trở thành nghĩa vụ hợp đồng khi được dẫn chiếu trong thỏa thuận. Một chính sách nội bộ có thể tạo nghĩa vụ nội bộ dù không phải văn bản pháp luật. Vì vậy, không nên chỉ phân loại nguồn theo tên gọi; cần xác định ai ban hành, ai bị ràng buộc và hậu quả nếu không đáp ứng.

Đối với tổ chức hoạt động tại Việt Nam hoặc cung cấp dịch vụ xuyên biên giới, danh mục nguồn có thể bao gồm pháp luật Việt Nam, yêu cầu của cơ quan quản lý, hợp đồng với khách hàng và yêu cầu tại thị trường hoặc khu vực có liên quan. Cần sử dụng văn bản chính thức, phiên bản còn hiệu lực và đánh giá phạm vi áp dụng cụ thể. Bài học này trình bày phương pháp quản trị, không thay thế việc xác minh hiệu lực pháp lý hoặc tư vấn cho một tình huống cụ thể.

## 4. Xác định nghĩa vụ nào thực sự áp dụng

Một nguồn có thể chứa nhiều điều khoản nhưng chỉ một phần áp dụng cho một pháp nhân, dịch vụ hoặc hoạt động. Cần thực hiện đánh giá tính áp dụng thay vì sao chép toàn bộ danh sách điều khoản vào Compliance Register.

Các câu hỏi cần xem xét:
- Pháp nhân nào thực hiện hoạt động?
- Tổ chức có giấy phép hoặc vai trò nào trong chuỗi dịch vụ?
- Có xử lý, lưu trữ, truyền hoặc quyết định mục đích xử lý dữ liệu không?
- Dữ liệu thuộc loại nào và chủ thể dữ liệu ở đâu?
- Dịch vụ được cung cấp ở thị trường hoặc địa bàn nào?
- Có sử dụng nhà cung cấp, đại lý hoặc nhà thầu phụ không?
- Hợp đồng nào dẫn chiếu đến yêu cầu?
- Nghĩa vụ có hiệu lực trong kỳ nào?
- Có ngoại lệ, ngưỡng, điều kiện hoặc điều khoản chuyển tiếp không?
- Có sự kiện nào làm phát sinh nghĩa vụ, chẳng hạn sự cố hoặc yêu cầu của cơ quan có thẩm quyền?

Một nghĩa vụ chỉ nên được đánh dấu **Không áp dụng (Not applicable)** khi có căn cứ rõ ràng. Cần ghi lý do, phạm vi, người rà soát và người phê duyệt theo quy trình. Không được chọn “Không áp dụng” chỉ vì tổ chức chưa có bằng chứng hoặc chưa triển khai kiểm soát.

Các trạng thái nên phân biệt:
- **Áp dụng:** nghĩa vụ có hiệu lực với phạm vi đang xét.
- **Không áp dụng có căn cứ:** đã đánh giá và có lý do được ghi nhận.
- **Chờ xác minh:** còn thiếu thông tin để kết luận về tính áp dụng.
- **Chưa đánh giá:** chưa thực hiện việc xác định.
- **Hết hiệu lực:** nguồn hoặc điều khoản đã hết hiệu lực đối với kỳ hiện tại; vẫn có thể cần lưu lịch sử.

## 5. Quản lý phiên bản và hiệu lực của nguồn

Một sai sót phổ biến là dùng phiên bản cũ hoặc bỏ qua ngày hiệu lực. Điều này có thể khiến tổ chức đánh giá thiếu hoặc thừa nghĩa vụ.

Mỗi nguồn cần ghi nhận:
- Tên và mã nguồn.
- Cơ quan hoặc bên ban hành.
- Số hiệu, phiên bản hoặc ngày ký.
- Ngày công bố và ngày hiệu lực.
- Ngày hết hiệu lực nếu có.
- Điều khoản sửa đổi, bổ sung hoặc thay thế.
- Phạm vi pháp lý hoặc hợp đồng.
- Đường dẫn đến bản chính thức hoặc bản hợp đồng được kiểm soát.
- Người xác minh và ngày xác minh gần nhất.
- Kỳ mà nghĩa vụ được áp dụng.

Khi văn bản được sửa đổi, cần xác định điều khoản nào thay đổi, thời điểm thay đổi có hiệu lực và hoạt động nào bị ảnh hưởng. Không nên ghi đè phiên bản cũ nếu cần chứng minh tổ chức đã áp dụng yêu cầu nào trong kỳ trước. Lịch sử phiên bản giúp tái dựng nghĩa vụ tại thời điểm xảy ra sự kiện hoặc đánh giá.

## 6. Chuyển điều khoản thành yêu cầu có thể kiểm chứng

Điều khoản pháp lý hoặc hợp đồng thường được viết theo ngôn ngữ tổng quát. Để đánh giá, cần chuyển chúng thành các yêu cầu cụ thể, có thể kiểm tra và phân công.

Một yêu cầu tốt cần:
- Giữ liên kết với điều khoản nguồn.
- Diễn đạt một nghĩa vụ chính, tránh gộp nhiều nghĩa vụ không liên quan.
- Xác định chủ thể chịu trách nhiệm.
- Xác định đối tượng, dữ liệu, hệ thống hoặc quy trình áp dụng.
- Nêu kết quả cần đạt hoặc hành động phải thực hiện.
- Xác định thời hạn, tần suất hoặc sự kiện kích hoạt nếu có.
- Xác định bằng chứng có thể chứng minh.
- Ghi rõ điều kiện, ngoại lệ và giới hạn.

Ví dụ minh họa:

| Nội dung điều khoản ở mức khái quát | Yêu cầu được chuyển thành nội dung kiểm chứng |
|---|---|
| Bảo vệ dữ liệu khỏi truy cập trái phép | Tổ chức xác định nhóm người được phép truy cập, áp dụng cơ chế xác thực và phân quyền theo vai trò, ghi nhận truy cập và xử lý quyền không còn phù hợp |
| Thông báo sự cố theo thời hạn áp dụng | Tổ chức có quy trình xác định sự kiện thuộc diện thông báo, đầu mối quyết định, dữ liệu cần thu thập và cách theo dõi thời hạn |
| Lưu hồ sơ trong khoảng thời gian quy định | Tổ chức xác định loại hồ sơ, thời hạn lưu, nơi lưu, quyền truy cập và quy trình hủy hoặc giữ lại khi có yêu cầu |
| Giám sát nhà cung cấp | Tổ chức thẩm định nhà cung cấp theo mức độ rủi ro, đưa yêu cầu vào hợp đồng và theo dõi việc thực hiện trong suốt thời hạn dịch vụ |

Không nên viết lại điều khoản theo cách làm thay đổi nghĩa vụ. Với điều khoản có cách diễn giải pháp lý phức tạp, cần lưu nguyên văn, ghi cách diễn giải nội bộ và nhờ chức năng pháp chế hoặc chuyên gia phù hợp xác nhận trước khi đánh giá.

## 7. Mô hình ánh xạ nghĩa vụ, rủi ro, kiểm soát và evidence

Một mô hình mapping hữu ích liên kết các đối tượng sau:

1. **Nguồn (Source):** văn bản pháp luật, hợp đồng, tiêu chuẩn hoặc chính sách.
2. **Điều khoản (Clause):** phần cụ thể tạo ra nghĩa vụ.
3. **Nghĩa vụ (Obligation):** điều tổ chức phải làm hoặc phải đạt.
4. **Yêu cầu kiểm chứng (Requirement):** cách diễn đạt nghĩa vụ thành tiêu chí đánh giá.
5. **Rủi ro (Risk):** hậu quả nếu nghĩa vụ không được đáp ứng.
6. **Kiểm soát (Control):** cơ chế giảm rủi ro hoặc chứng minh đáp ứng.
7. **Bằng chứng (Evidence):** thông tin chứng minh thiết kế và vận hành.
8. **Chủ sở hữu (Owner):** người chịu trách nhiệm về nghĩa vụ hoặc kiểm soát.
9. **Đánh giá (Assessment):** kết quả so sánh trạng thái thực tế với yêu cầu.
10. **Khoảng trống và hành động (Gap/Action):** phần chưa đáp ứng và kế hoạch khắc phục.

Quan hệ thường là nhiều-nhiều. Một nghĩa vụ có thể được đáp ứng bởi nhiều kiểm soát; một kiểm soát có thể hỗ trợ nhiều nghĩa vụ. Không nên ép quan hệ thành một điều khoản tương ứng đúng một kiểm soát.

Ví dụ:

~~~text
Nguồn quy định
  -> Điều khoản về bảo vệ dữ liệu
    -> Nghĩa vụ giới hạn truy cập
      -> Yêu cầu xác thực và phân quyền
        -> Rủi ro truy cập trái phép
          -> Kiểm soát IAM, MFA, access review
            -> Evidence: cấu hình, ticket, log, biên bản rà soát
              -> Đánh giá: chưa bao phủ tài khoản dịch vụ
                -> Gap: thiếu quy trình rà soát tài khoản dịch vụ
                  -> Action: bổ sung population và thủ tục review
~~~

Mapping cần có mã định danh ổn định để tránh liên kết bằng tên tự do. Khi một điều khoản thay đổi, tổ chức có thể tìm ra các yêu cầu, rủi ro, kiểm soát và bằng chứng bị ảnh hưởng.

## 8. Quy trình phân tích khoảng trống

Một quy trình thực tế có thể triển khai theo các bước sau.

### Bước 1: Xác định mục tiêu và phạm vi

Nêu rõ mục đích đánh giá, pháp nhân, đơn vị, dịch vụ, hệ thống, dữ liệu, địa điểm, kỳ và nguồn nghĩa vụ. Xác định người sử dụng kết quả và cấp phê duyệt.

### Bước 2: Thu thập nguồn và xác minh hiệu lực

Thu thập văn bản chính thức, hợp đồng, tiêu chuẩn và chính sách liên quan. Ghi phiên bản, ngày hiệu lực, điều khoản sửa đổi và nguồn tham chiếu.

### Bước 3: Xác định tính áp dụng

Đánh giá từng nguồn theo pháp nhân, hoạt động, vai trò, dữ liệu, địa bàn và điều kiện. Ghi căn cứ cho trường hợp không áp dụng hoặc còn chờ xác minh.

### Bước 4: Trích xuất nghĩa vụ

Chia điều khoản thành các nghĩa vụ rõ ràng. Giữ nguyên tham chiếu nguồn và lưu diễn giải đã được xác nhận.

### Bước 5: Xác định trạng thái mục tiêu

Mô tả kết quả tổ chức cần đạt, phạm vi, tần suất, thời hạn, trách nhiệm và bằng chứng mong đợi.

### Bước 6: Ánh xạ với rủi ro và kiểm soát

Liên kết nghĩa vụ với Risk Register, Control Register, chính sách, quy trình, hệ thống và owner. Xác định phần nghĩa vụ chưa có kiểm soát tương ứng.

### Bước 7: Thu thập và đánh giá evidence

Kiểm tra tài liệu thiết kế, cấu hình, hồ sơ thực hiện, log, mẫu giao dịch và kết quả vận hành. Xác minh đúng kỳ, đúng phạm vi và nguồn gốc.

### Bước 8: Xác định và phân loại khoảng trống

So sánh yêu cầu với trạng thái thực tế. Ghi rõ nội dung thiếu, nguyên nhân sơ bộ, phạm vi, bằng chứng và loại gap.

### Bước 9: Đánh giá mức độ và ưu tiên

Xem xét tính bắt buộc, thời hạn, hậu quả, xác suất, phạm vi ảnh hưởng, khả năng tái diễn và mức phơi nhiễm. Xác định biện pháp tạm thời khi cần.

### Bước 10: Lập và phê duyệt kế hoạch khắc phục

Giao owner, hành động, nguồn lực, thời hạn, tiêu chí hoàn thành và cách xác minh. Trình đúng thẩm quyền đối với rủi ro hoặc ngoại lệ.

### Bước 11: Triển khai, xác minh và cập nhật trạng thái

Thực hiện khắc phục, thu thập evidence mới và kiểm tra hiệu lực. Cập nhật trạng thái nghĩa vụ, kiểm soát, rủi ro và hành động.

### Bước 12: Theo dõi thay đổi và tái đánh giá

Theo dõi sửa đổi quy định, hợp đồng, hoạt động, dữ liệu và công nghệ. Tái đánh giá khi nghĩa vụ hoặc phạm vi thay đổi.

## 9. Phân loại khoảng trống

Phân loại giúp xác định đúng nguyên nhân và chọn hành động phù hợp. Một gap có thể thuộc nhiều nhóm, nhưng cần ghi nhóm chính và các yếu tố liên quan.

| Loại khoảng trống | Mô tả | Ví dụ |
|---|---|---|
| Thiếu kiểm soát (control design gap) | Chưa có cơ chế đáp ứng yêu cầu | Không có quy trình phê duyệt quyền truy cập |
| Thiếu triển khai (implementation gap) | Kiểm soát đã thiết kế nhưng chưa áp dụng đủ phạm vi | Quy trình có nhưng một số hệ thống chưa được đưa vào |
| Thiếu hiệu lực vận hành (operating effectiveness gap) | Kiểm soát được triển khai nhưng không thực hiện đúng hoặc không đạt kết quả | Rà soát quyền bị bỏ lỡ nhiều kỳ |
| Thiếu bằng chứng (evidence gap) | Có thể đã thực hiện nhưng không có hồ sơ đủ để chứng minh | Không lưu kết quả phê duyệt hoặc log |
| Khoảng trống phạm vi (scope gap) | Bỏ sót pháp nhân, dịch vụ, dữ liệu, địa điểm hoặc bên thứ ba | Chưa đánh giá nhà thầu phụ xử lý dữ liệu |
| Khoảng trống diễn giải (interpretation gap) | Nghĩa vụ chưa được hiểu hoặc chuyển thành yêu cầu đúng | Quy trình chỉ kiểm tra tài khoản nhân viên, bỏ qua tài khoản dịch vụ |
| Khoảng trống quản trị (governance gap) | Thiếu owner, thẩm quyền, giám sát hoặc báo cáo | Không ai chịu trách nhiệm theo dõi nghĩa vụ hợp đồng |
| Khoảng trống thời hạn (timeliness gap) | Có kiểm soát nhưng thực hiện sau thời hạn yêu cầu | Thông báo sự cố trễ hạn |
| Khoảng trống bên thứ ba (third-party gap) | Thiếu kiểm soát hoặc bằng chứng tại nhà cung cấp | Hợp đồng không có quyền audit hoặc thông báo sự cố |
| Khoảng trống thay đổi (change-management gap) | Không cập nhật khi yêu cầu hoặc hoạt động thay đổi | Văn bản mới có hiệu lực nhưng mapping vẫn dùng phiên bản cũ |

Cần phân biệt thiếu bằng chứng với bằng chứng chứng minh không tuân thủ. Nếu không có hồ sơ, kết luận phù hợp thường là chưa đủ bằng chứng hoặc không thể xác nhận, trừ khi tiêu chí yêu cầu chính việc lưu hồ sơ và việc thiếu hồ sơ đã là một sai lệch. Cách kết luận phải bám vào yêu cầu và thủ tục đánh giá.

## 10. Đánh giá mức độ đáp ứng

Có thể dùng một thang trạng thái thống nhất để đánh giá từng nghĩa vụ hoặc yêu cầu.

| Trạng thái | Ý nghĩa | Điều kiện sử dụng |
|---|---|---|
| Đáp ứng (Compliant) | Yêu cầu được đáp ứng trong phạm vi và kỳ đánh giá | Có bằng chứng phù hợp về thiết kế, triển khai và vận hành theo yêu cầu |
| Đáp ứng một phần (Partially compliant) | Một phần yêu cầu hoặc phạm vi chưa được đáp ứng | Có kiểm soát nhưng còn thiếu một số điều kiện hoặc nhóm đối tượng |
| Không đáp ứng (Non-compliant) | Có bằng chứng cho thấy yêu cầu không được đáp ứng | Thiếu hoặc thất bại ở nội dung trọng yếu của nghĩa vụ |
| Chưa đủ bằng chứng (Insufficient evidence) | Không thể kết luận do bằng chứng thiếu hoặc không đáng tin cậy | Chưa xác minh được tình trạng thực tế |
| Không áp dụng (Not applicable) | Nghĩa vụ không áp dụng cho phạm vi đang xét | Có phân tích và phê duyệt căn cứ không áp dụng |
| Chưa đánh giá (Not assessed) | Chưa thực hiện đánh giá | Còn nằm trong kế hoạch hoặc chưa có nguồn lực |

Trạng thái cần được gắn với kỳ và phạm vi. Một nghĩa vụ có thể đáp ứng cho một dịch vụ nhưng chưa được đánh giá ở dịch vụ khác. Một kiểm soát có thể hoạt động hiện tại nhưng không có bằng chứng cho kỳ trước. Không nên đưa ra trạng thái chung cho toàn tổ chức nếu chỉ kiểm tra một mẫu hoặc một hệ thống.

Có thể bổ sung mức tin cậy như cao, trung bình hoặc thấp để mô tả chất lượng evidence, nhưng không dùng mức tin cậy thay cho trạng thái tuân thủ.

## 11. Phân biệt gap, risk, issue và finding

Các thuật ngữ có liên quan nhưng không đồng nghĩa.

- **Gap:** khoảng cách giữa yêu cầu và trạng thái hiện tại.
- **Risk:** khả năng một sự kiện gây hậu quả đối với mục tiêu.
- **Issue:** vấn đề đã xảy ra hoặc đang tồn tại cần xử lý.
- **Finding:** nhận định được ghi nhận qua hoạt động đánh giá dựa trên tiêu chí và bằng chứng.
- **Non-compliance:** tình trạng không đáp ứng một nghĩa vụ hoặc yêu cầu có tính áp dụng.
- **Exception:** quyết định cho phép sai khác có kiểm soát trong phạm vi và thời hạn được phê duyệt.

Ví dụ, thiếu rà soát quyền truy cập là một gap. Nếu quyền không phù hợp có thể dẫn đến truy cập trái phép, đó là risk. Khi phát hiện tài khoản đã bị sử dụng trái phép, đó là issue hoặc incident tùy quy trình. Nếu audit xác nhận yêu cầu rà soát bắt buộc không được thực hiện, auditor có thể ghi finding hoặc non-compliance theo tiêu chí. Một ngoại lệ được phê duyệt có thể giải thích sai khác được chấp nhận trong thời hạn, nhưng không tự động xóa bỏ nghĩa vụ hoặc rủi ro.

Phân biệt rõ giúp không đóng gap chỉ vì đã tạo ticket, không coi mọi risk là vi phạm và không dùng exception thay cho khắc phục nguyên nhân gốc.

## 12. Đánh giá mức ưu tiên của khoảng trống

Không phải mọi khoảng trống đều có cùng mức độ khẩn cấp. Ưu tiên cần phản ánh hậu quả, nghĩa vụ và thời gian tổ chức còn phơi nhiễm.

Các yếu tố nên xem xét:
- Mức bắt buộc và hậu quả nếu vi phạm nghĩa vụ.
- Thời hạn pháp lý, hợp đồng hoặc yêu cầu của cơ quan quản lý.
- Mức nhạy cảm của dữ liệu và tính trọng yếu của dịch vụ.
- Quy mô người dùng, khách hàng, giao dịch hoặc tài sản bị ảnh hưởng.
- Khả năng xảy ra và mức tác động của rủi ro.
- Khoảng thời gian gap đã tồn tại.
- Khả năng bị khai thác hoặc tái diễn.
- Mức độ kiểm soát bù đắp đang hoạt động.
- Phát hiện lặp lại hoặc ảnh hưởng nhiều đơn vị.
- Khả năng khắc phục và phụ thuộc bên thứ ba.

Một thang ưu tiên tham khảo:

| Mức | Đặc điểm | Hướng xử lý |
|---|---|---|
| Nghiêm trọng (Critical) | Có thể gây vi phạm hoặc tác động rất lớn, thời hạn gần/quá hạn, kiểm soát trọng yếu thất bại | Hành động tức thời, nâng cấp lãnh đạo và áp dụng biện pháp tạm thời |
| Cao (High) | Ảnh hưởng đáng kể đến nghĩa vụ, dữ liệu hoặc dịch vụ trọng yếu | Kế hoạch ưu tiên, owner rõ và theo dõi thường xuyên |
| Trung bình (Medium) | Phạm vi hoặc tác động có giới hạn, còn kiểm soát bù đắp | Khắc phục theo thời hạn được duyệt và theo dõi |
| Thấp (Low) | Sai lệch nhỏ, ít ảnh hưởng và không làm mất mục tiêu kiểm soát chính | Đưa vào kế hoạch cải thiện và rà soát định kỳ |

Thang này chỉ là mô hình tham khảo. Nghĩa vụ có thời hạn bắt buộc hoặc điều kiện không thể miễn trừ cần được xử lý theo yêu cầu tương ứng, không được hạ mức chỉ vì chi phí khắc phục cao. Không nên tính điểm trung bình máy móc giữa mức phạt, tác động và xác suất; cần ghi rõ lý do xếp hạng và các yếu tố làm tăng mức ưu tiên.

## 13. Lập kế hoạch khắc phục khoảng trống

Một gap chỉ được quản lý đến kết quả khi có hành động, owner, thời hạn và tiêu chí xác minh. Kế hoạch cần giải quyết nguyên nhân và phạm vi, không chỉ xử lý một trường hợp riêng lẻ.

Một kế hoạch nên ghi:
- Gap ID và nghĩa vụ liên quan.
- Mô tả khoảng trống và bằng chứng.
- Phạm vi tài sản, dịch vụ, dữ liệu và đơn vị.
- Nguyên nhân gốc hoặc giả thuyết cần xác minh.
- Rủi ro và mức ưu tiên.
- Hành động khắc phục dài hạn.
- Biện pháp tạm thời hoặc bù đắp.
- Action owner và người chịu trách nhiệm tổng thể.
- Nguồn lực, ngân sách và phụ thuộc.
- Ngày bắt đầu, hạn hoàn thành và mốc trung gian.
- Tiêu chí hoàn thành và cách kiểm tra.
- Người xác minh độc lập phù hợp.
- Trạng thái, bằng chứng và quyết định phê duyệt.

Cần phân biệt:
- **Correction:** sửa sai lệch cụ thể đã phát hiện.
- **Corrective action:** xử lý nguyên nhân để ngăn tái diễn.
- **Compensating control:** biện pháp bù đắp trong khi kiểm soát chính chưa thể đáp ứng.
- **Risk acceptance:** quyết định chấp nhận rủi ro còn lại bởi đúng cấp có thẩm quyền, nếu được phép.

Chấp nhận rủi ro không phải cách thay thế nghĩa vụ bắt buộc. Nếu một yêu cầu pháp lý hoặc hợp đồng không cho phép miễn trừ, tổ chức phải tìm cách đáp ứng, thay đổi hoạt động hoặc xử lý theo cơ chế pháp lý phù hợp.

## 14. Xác minh việc đóng gap

Không nên đóng một gap chỉ vì action owner báo đã hoàn thành. Cần kiểm tra kết quả so với tiêu chí ban đầu.

Các bước xác minh:
1. Đối chiếu hành động đã triển khai với yêu cầu và phạm vi.
2. Kiểm tra cấu hình, quy trình hoặc tài liệu mới.
3. Kiểm tra bằng chứng vận hành trong kỳ phù hợp.
4. Kiểm tra mẫu hoặc toàn bộ đối tượng theo kế hoạch.
5. Xác nhận biện pháp tạm thời được gỡ bỏ hoặc chuyển thành kiểm soát chính thức đúng lúc.
6. Đánh giá lại rủi ro còn lại.
7. Xác nhận không còn phần phạm vi bị bỏ sót.
8. Ghi kết luận, người kiểm tra, ngày và bằng chứng.
9. Cập nhật trạng thái mapping, Control Register và Risk Register.

Trạng thái gap có thể gồm: Mới ghi nhận, Đang phân tích, Đã xác nhận, Đang khắc phục, Chờ xác minh, Đã đóng, Chấp nhận có thời hạn (nếu được phép) hoặc Quá hạn. Cần tách trạng thái hành động khỏi trạng thái tuân thủ: action hoàn tất không tự động có nghĩa nghĩa vụ đã đáp ứng.

Nếu kiểm soát cần một khoảng thời gian để chứng minh hiệu lực, có thể giữ gap ở trạng thái chờ xác minh hoặc theo dõi. Khi phát hiện tái diễn, mở lại gap hoặc tạo gap mới có liên kết và giữ lịch sử trước đó.

## 15. Quản trị sổ đăng ký nghĩa vụ và mapping

Một Compliance Obligations Register hoặc Regulatory Mapping Register nên có đủ dữ liệu để theo dõi nguồn, tính áp dụng, yêu cầu, kiểm soát và kết quả.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Nguồn | Source ID, tên, cơ quan ban hành, loại nguồn, URL hoặc vị trí tài liệu | Nhận diện nguồn chính thức |
| Phiên bản | Số hiệu, phiên bản, ngày công bố, ngày hiệu lực, ngày hết hiệu lực | Theo dõi thời gian áp dụng |
| Điều khoản | Clause ID, điều khoản, trích dẫn hoặc tham chiếu | Truy nguyên căn cứ |
| Tính áp dụng | Pháp nhân, hoạt động, dữ liệu, địa bàn, điều kiện, trạng thái áp dụng | Xác định đối tượng bị ràng buộc |
| Nghĩa vụ | Obligation ID, diễn giải, yêu cầu kiểm chứng, thời hạn/tần suất | Chuyển nguồn thành yêu cầu |
| Liên kết | Risk ID, Control ID, Policy ID, Process ID, Evidence ID | Kết nối quản trị và vận hành |
| Trách nhiệm | Legal owner, compliance owner, control owner, action owner | Giao trách nhiệm |
| Đánh giá | Trạng thái tuân thủ, kỳ, kết quả, mức tin cậy, người đánh giá | Theo dõi đáp ứng |
| Khoảng trống | Gap ID, loại gap, mô tả, mức ưu tiên, nguyên nhân | Quản lý phần chưa đáp ứng |
| Khắc phục | Action ID, kế hoạch, hạn, nguồn lực, trạng thái và kết quả | Theo dõi đến khi đóng |
| Lịch sử | Phiên bản, thay đổi, người cập nhật, ngày và lý do | Tạo audit trail |

Có thể tách thành nhiều bảng hoặc hệ thống, chẳng hạn Source Register, Obligation Register, Control Register, Risk Register và Action Register. Điều quan trọng là mỗi đối tượng có mã ổn định và liên kết hai chiều để truy xuất.

## 16. Vai trò và trách nhiệm

Phân tích khoảng trống cần sự phối hợp giữa pháp chế, tuân thủ, an ninh thông tin, nghiệp vụ và chủ sở hữu hệ thống.

| Vai trò | Trách nhiệm |
|---|---|
| Legal / Regulatory Affairs | Xác minh nguồn, hiệu lực, phạm vi và diễn giải pháp lý |
| Compliance / GRC | Quản lý register, điều phối mapping, đánh giá và báo cáo gap |
| Risk owner | Đánh giá rủi ro do gap và đề xuất xử lý |
| Control owner | Giải thích thiết kế, vận hành và bằng chứng của kiểm soát |
| Business / Process owner | Xác nhận hoạt động, dữ liệu, quy trình và phạm vi thực tế |
| Asset / System owner | Xác nhận hệ thống, cấu hình, phụ thuộc và triển khai khắc phục |
| Data owner / Privacy function | Xác định dữ liệu, mục đích, quyền truy cập và nghĩa vụ liên quan |
| Procurement / Vendor management | Đánh giá điều khoản và nghĩa vụ nhà cung cấp |
| Action owner | Thực hiện kế hoạch khắc phục và cung cấp bằng chứng |
| Approver / Lãnh đạo | Phê duyệt nguồn lực, ưu tiên, ngoại lệ hoặc rủi ro trong thẩm quyền |
| Kiểm toán nội bộ | Đánh giá độc lập độ tin cậy của mapping và bằng chứng theo phạm vi |

Người diễn giải pháp lý không nhất thiết là người vận hành kiểm soát. Cần ghi rõ ai xác định nghĩa vụ, ai xác nhận tính áp dụng, ai thực hiện kiểm soát và ai phê duyệt rủi ro. Không để một cá nhân tự diễn giải nghĩa vụ, tự đánh giá và tự phê duyệt kết luận đối với vấn đề trọng yếu nếu quy trình yêu cầu phân tách trách nhiệm.

## 17. Theo dõi thay đổi quy định và nghĩa vụ

Mapping nhanh chóng lỗi thời nếu tổ chức không theo dõi thay đổi từ bên ngoài và bên trong.

Nguồn kích hoạt rà soát có thể gồm:
- Văn bản mới, sửa đổi, thay thế hoặc hết hiệu lực.
- Hướng dẫn mới từ cơ quan quản lý.
- Hợp đồng mới, gia hạn hoặc sửa đổi điều khoản.
- Thay đổi giấy phép, pháp nhân hoặc mô hình kinh doanh.
- Dịch vụ mới, thị trường mới hoặc loại dữ liệu mới.
- Thay đổi nhà cung cấp, nhà thầu phụ hoặc vị trí xử lý dữ liệu.
- Sự cố, khiếu nại hoặc phát hiện audit.
- Thay đổi công nghệ, kiến trúc hoặc quy trình.
- Thay đổi chính sách nội bộ hoặc khẩu vị rủi ro.

Một quy trình theo dõi thay đổi nên:
1. Tiếp nhận tín hiệu từ nguồn đáng tin cậy.
2. Xác minh nguồn và phiên bản.
3. Phân tích điều khoản bị thay đổi.
4. Xác định pháp nhân, dịch vụ, dữ liệu và quy trình bị ảnh hưởng.
5. Cập nhật nghĩa vụ và yêu cầu.
6. Đánh giá ảnh hưởng đến rủi ro, kiểm soát và hợp đồng.
7. Mở gap hoặc action khi cần.
8. Thông báo cho owner và cấp quản lý.
9. Theo dõi thời hạn chuyển đổi và xác minh triển khai.
10. Lưu lịch sử và bằng chứng rà soát.

Không nên chỉ dựa vào email hoặc tin tức tóm tắt để thay đổi trạng thái nghĩa vụ. Cần xác minh văn bản chính thức, ngày hiệu lực và điều kiện áp dụng. Nếu chưa đủ căn cứ, ghi trạng thái chờ xác minh và giao người xử lý.

## 18. Làm việc với nghĩa vụ của bên thứ ba

Nhà cung cấp có thể tạo nghĩa vụ trực tiếp hoặc ảnh hưởng đến khả năng tổ chức đáp ứng nghĩa vụ của mình. Cần phân tích cả điều khoản hợp đồng và trách nhiệm thực tế.

Các nội dung cần mapping:
- Yêu cầu bảo mật và quyền truy cập.
- Vị trí xử lý, lưu trữ và truyền dữ liệu.
- Nhà thầu phụ và cơ chế phê duyệt.
- Thông báo và phối hợp xử lý sự cố.
- Lưu giữ, hoàn trả và xóa dữ liệu.
- SLA, tính sẵn sàng và khôi phục.
- Quyền audit và cung cấp báo cáo assurance.
- Nghĩa vụ hỗ trợ điều tra và cung cấp bằng chứng.
- Điều kiện chấm dứt, chuyển đổi và thoát dịch vụ.

Một hợp đồng có điều khoản bảo mật không đủ để chứng minh nhà cung cấp thực hiện đúng. Cần ánh xạ điều khoản với kiểm soát giám sát, bằng chứng như báo cáo đánh giá, SLA, biên bản rà soát và kết quả xử lý phát hiện. Tổ chức vẫn cần quản lý phần trách nhiệm thuộc mình theo mô hình dịch vụ và yêu cầu áp dụng.

## 19. Ví dụ: phân tích khoảng trống cho nghĩa vụ bảo vệ dữ liệu khách hàng

Một doanh nghiệp cung cấp dịch vụ số xử lý thông tin khách hàng qua ứng dụng, hệ thống hỗ trợ và nền tảng cloud. Nhóm GRC tiến hành mapping nghĩa vụ liên quan đến bảo vệ dữ liệu, kiểm soát truy cập, lưu giữ và xử lý sự cố. Các nghĩa vụ cụ thể được xác minh từ văn bản và hợp đồng áp dụng cho pháp nhân, hoạt động và kỳ đánh giá.

### 19.1. Chuyển nghĩa vụ thành yêu cầu

Nhóm làm rõ các yêu cầu cần kiểm chứng:
- Chỉ người có nhu cầu công việc và phê duyệt hợp lệ mới được truy cập dữ liệu.
- Quyền được rà soát và thu hồi khi không còn phù hợp.
- Hoạt động truy cập quan trọng được ghi nhận và có thể kiểm tra.
- Dữ liệu được lưu giữ theo mục đích và thời hạn đã xác định.
- Có quy trình tiếp nhận, đánh giá và xử lý sự cố liên quan đến dữ liệu.

Đây là các yêu cầu minh họa; tổ chức phải đối chiếu với điều khoản thực tế và xác nhận diễn giải trước khi dùng trong đánh giá chính thức.

### 19.2. Ánh xạ với kiểm soát hiện có

| Yêu cầu | Kiểm soát hiện tại | Evidence dự kiến |
|---|---|---|
| Phê duyệt trước khi cấp quyền | Workflow IAM | Ticket, phê duyệt, log cấp quyền |
| Rà soát quyền định kỳ | Access review | Population, xác nhận owner, log thu hồi |
| Ghi nhận truy cập | Logging và SIEM | Cấu hình, log, báo cáo giám sát |
| Lưu giữ dữ liệu có kiểm soát | Data retention process | Lịch lưu giữ, cấu hình, hồ sơ xóa |
| Xử lý sự cố dữ liệu | Incident response | Quy trình, ticket, timeline, quyết định và thông báo |

### 19.3. Kết quả phát hiện

Đánh giá cho thấy:
- Workflow cấp quyền đã áp dụng cho nhân viên chính thức.
- Tài khoản dịch vụ chưa có owner được xác nhận.
- Access review chưa bao phủ một số tài khoản nhà cung cấp.
- Log được thu thập nhưng chưa có bằng chứng xác nhận tính đầy đủ của nguồn.
- Quy trình lưu giữ đã có nhưng một số hệ thống chưa được ánh xạ vào lịch.

Các phát hiện tạo thành những gap khác nhau: khoảng trống phạm vi, triển khai, vận hành và bằng chứng. Không nên gộp tất cả thành một mục “IAM chưa tuân thủ” vì mỗi vấn đề có owner và cách khắc phục khác nhau.

### 19.4. Ưu tiên và khắc phục

Nhóm đánh giá mức độ ảnh hưởng, dữ liệu liên quan, quyền truy cập, thời hạn nghĩa vụ và biện pháp bù đắp. Kế hoạch có thể gồm:
1. Chỉ định owner cho tài khoản dịch vụ và tài khoản nhà cung cấp.
2. Bổ sung các nhóm tài khoản còn thiếu vào population rà soát.
3. Thiết lập quy trình xác minh nguồn log và cảnh báo khi mất dữ liệu.
4. Ánh xạ các hệ thống vào lịch lưu giữ và kiểm tra cấu hình.
5. Thực hiện rà soát lại sau khắc phục và lưu bằng chứng.

Risk owner theo dõi rủi ro còn lại; control owner xác nhận hiệu lực; GRC cập nhật mapping và trạng thái gap. Gap chỉ được đóng khi có bằng chứng cho thấy yêu cầu được đáp ứng trong phạm vi và kỳ phù hợp.

## 20. Báo cáo kết quả phân tích khoảng trống

Báo cáo cần giúp lãnh đạo hiểu nghĩa vụ nào chưa được đáp ứng, rủi ro là gì và quyết định nào cần đưa ra.

Một báo cáo nên có:
- Mục tiêu, phạm vi, pháp nhân, dịch vụ và kỳ đánh giá.
- Danh sách nguồn và phiên bản được sử dụng.
- Phương pháp xác định tính áp dụng.
- Số lượng nghĩa vụ theo nguồn và nhóm.
- Kết quả đáp ứng theo trạng thái.
- Gap theo loại, mức ưu tiên và đơn vị chịu trách nhiệm.
- Nghĩa vụ có thời hạn hoặc yêu cầu khẩn cấp.
- Khoảng trống bằng chứng và giới hạn đánh giá.
- Rủi ro còn lại và biện pháp tạm thời.
- Kế hoạch khắc phục, nguồn lực và mốc hoàn thành.
- Các quyết định cần lãnh đạo phê duyệt.
- Giả định, giới hạn và ngày cập nhật gần nhất.

Dashboard nên cho phép truy xuất từ số liệu tổng hợp đến nghĩa vụ, điều khoản, kiểm soát và evidence. Một biểu đồ tỷ lệ tuân thủ cao không đủ nếu không cho thấy nghĩa vụ trọng yếu chưa đáp ứng hoặc phần chưa đánh giá.

## 21. Chỉ số theo dõi mapping và gap

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Tỷ lệ nghĩa vụ đã xác định tính áp dụng | Nghĩa vụ có kết luận áp dụng / tổng nghĩa vụ trong danh mục | Đo mức hoàn chỉnh của applicability assessment |
| Tỷ lệ nghĩa vụ được ánh xạ kiểm soát | Nghĩa vụ có ít nhất một liên kết kiểm soát / tổng nghĩa vụ áp dụng | Phát hiện nghĩa vụ chưa có kiểm soát |
| Tỷ lệ nghĩa vụ có evidence | Nghĩa vụ có evidence được xác minh / tổng nghĩa vụ cần bằng chứng | Đo khả năng chứng minh |
| Tỷ lệ gap nghiêm trọng còn mở | Gap nghiêm trọng chưa đóng / tổng gap nghiêm trọng | Theo dõi rủi ro tuân thủ trọng yếu |
| Tỷ lệ khắc phục đúng hạn | Gap được xác minh đóng đúng hạn / gap đến hạn trong kỳ | Đo hiệu quả thực hiện |
| Tuổi gap trung bình | Tổng số ngày gap còn mở / số gap đang mở | Phát hiện tồn đọng |
| Tỷ lệ nguồn được rà soát phiên bản | Nguồn đã xác minh hiệu lực trong kỳ / tổng nguồn cần rà soát | Đo cập nhật quy định |
| Tỷ lệ gap tái diễn | Gap lặp lại cùng nguyên nhân / tổng gap đóng trong kỳ | Đánh giá chất lượng khắc phục |
| Tỷ lệ nghĩa vụ chưa đánh giá | Nghĩa vụ chưa được đánh giá / tổng nghĩa vụ áp dụng | Nhận diện điểm mù |
| Tỷ lệ nhà cung cấp trọng yếu được mapping | Nhà cung cấp trọng yếu có nghĩa vụ và kiểm soát được mapping / tổng nhà cung cấp trọng yếu | Theo dõi rủi ro chuỗi cung ứng |

Cần thống nhất mẫu số và kỳ đo. Không nên loại nghĩa vụ chưa đánh giá khỏi mẫu số để làm tỷ lệ tuân thủ tăng. Cần báo cáo riêng “chưa đánh giá”, “chưa đủ bằng chứng” và “không áp dụng có căn cứ”.

## 22. Những sai lầm thường gặp

- **Chỉ lập danh sách văn bản:** không chuyển điều khoản thành nghĩa vụ và kiểm soát có thể kiểm tra.
- **Dùng nguồn không chính thức:** dựa trên bản tóm tắt hoặc văn bản cũ mà không xác minh hiệu lực.
- **Không xác định pháp nhân và phạm vi:** áp dụng hoặc loại trừ nghĩa vụ sai đối tượng.
- **Đánh dấu không áp dụng thiếu căn cứ:** dùng N/A để che việc chưa đánh giá.
- **Gộp nhiều nghĩa vụ vào một dòng:** khó giao owner, kiểm tra và xác định gap.
- **Ánh xạ một-một cứng nhắc:** bỏ qua quan hệ nhiều-nhiều giữa nghĩa vụ và kiểm soát.
- **Coi có chính sách là đã tuân thủ:** không kiểm tra triển khai và vận hành.
- **Coi thiếu evidence luôn đồng nghĩa không tuân thủ:** không phân biệt tình trạng thực tế và khả năng chứng minh.
- **Không quản lý phiên bản:** dùng điều khoản hết hiệu lực hoặc bỏ qua thay đổi.
- **Không cập nhật khi dịch vụ thay đổi:** bỏ sót dữ liệu, nhà cung cấp hoặc thị trường mới.
- **Chỉ xếp ưu tiên theo mức phạt:** bỏ qua tác động vận hành, dữ liệu, khách hàng và thời hạn.
- **Đóng gap khi ticket hoàn tất:** không xác minh kiểm soát đã đạt mục tiêu.
- **Dùng risk acceptance thay cho nghĩa vụ bắt buộc:** tạo cảm giác đã xử lý nhưng vẫn không đáp ứng yêu cầu.
- **Không liên kết với Risk Register:** khoảng trống không được phản ánh trong quyết định rủi ro.
- **Không lưu lịch sử:** không thể chứng minh nghĩa vụ và kiểm soát tại thời điểm trước đây.

## 23. Tự kiểm tra trước khi phê duyệt kết quả gap analysis

1. Nguồn quy định và hợp đồng có phải bản chính thức, đúng phiên bản và đúng kỳ không?
2. Tính áp dụng đã được xác định theo pháp nhân, hoạt động, dữ liệu, địa bàn và vai trò chưa?
3. Các trường hợp không áp dụng có căn cứ và người xác nhận không?
4. Điều khoản đã được chuyển thành yêu cầu cụ thể, không làm thay đổi ý nghĩa chưa?
5. Mỗi nghĩa vụ có mã, owner và liên kết đến rủi ro, kiểm soát không?
6. Mapping có bao phủ bên thứ ba, hệ thống dùng chung và giao diện không?
7. Evidence có đúng kỳ, đúng phạm vi, có nguồn gốc và đủ tin cậy không?
8. Đã phân biệt gap thiết kế, triển khai, vận hành, phạm vi và bằng chứng chưa?
9. Trạng thái tuân thủ có phân biệt chưa đánh giá, chưa đủ evidence và N/A không?
10. Mức ưu tiên có xét nghĩa vụ, thời hạn, tác động và rủi ro không?
11. Kế hoạch khắc phục có owner, hạn, nguồn lực và tiêu chí xác minh không?
12. Việc đóng gap có được kiểm tra độc lập phù hợp và cập nhật các register liên quan không?
13. Có quy trình theo dõi thay đổi và rà soát lại mapping không?
14. Báo cáo có nêu rõ giới hạn, giả định và quyết định cần lãnh đạo xử lý không?

Phân tích khoảng trống giúp tổ chức biến các nghĩa vụ phân tán thành yêu cầu có thể quản lý và kiểm chứng. Khi nguồn được xác minh, tính áp dụng được làm rõ, nghĩa vụ được liên kết với rủi ro, kiểm soát và evidence, các gap được ưu tiên và theo dõi đến khi xác minh đóng, tổ chức có thể quản trị tuân thủ chủ động và giải trình rõ ràng về tình trạng rủi ro an toàn thông tin.
