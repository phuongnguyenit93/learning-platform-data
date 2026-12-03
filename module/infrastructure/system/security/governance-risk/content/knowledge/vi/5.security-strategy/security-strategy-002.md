# Xác định security objective

Chiến lược bảo mật chỉ có thể dẫn dắt hoạt động khi tổ chức xác định rõ mình muốn đạt được kết quả an toàn thông tin nào. Một danh sách công cụ, dự án hoặc hoạt động như mua giải pháp giám sát, đào tạo nhân viên hay vá lỗ hổng chưa phải là mục tiêu bảo mật. Đó là những phương tiện có thể được sử dụng để đạt mục tiêu. Security objective cần mô tả trạng thái hoặc kết quả bảo mật mà tổ chức muốn đạt, lý do kết quả đó quan trọng đối với hoạt động kinh doanh và cách đánh giá mức độ hoàn thành.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Việc xác định security objective kết nối các quyết định đó thành định hướng thống nhất: mục tiêu kinh doanh cho biết điều gì cần được bảo vệ; đánh giá rủi ro chỉ ra kết quả an toàn nào cần ưu tiên; khẩu vị rủi ro định hướng mức bảo vệ; chính sách, kiểm soát và kế hoạch triển khai chuyển mục tiêu thành hành động; chỉ số và bằng chứng giúp lãnh đạo theo dõi tiến độ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích security objective và phân biệt mục tiêu với biện pháp, hoạt động, chỉ số và kết quả đầu ra.
- Xây dựng mục tiêu bảo mật dựa trên mục tiêu kinh doanh, tài sản trọng yếu, nghĩa vụ và kịch bản rủi ro.
- Viết mục tiêu rõ phạm vi, kết quả mong muốn, chủ sở hữu, thời hạn và tiêu chí đo lường.
- Phân tầng mục tiêu chiến lược, chiến thuật và vận hành, đồng thời liên kết chúng với chính sách và kiểm soát.
- Ưu tiên mục tiêu theo tác động, khẩu vị rủi ro, mức phơi nhiễm và nguồn lực.
- Thiết lập cơ chế theo dõi, báo cáo, xem xét và điều chỉnh mục tiêu khi bối cảnh thay đổi.

## 1. Security objective là gì?

**Security objective (mục tiêu an toàn thông tin hoặc mục tiêu bảo mật)** là kết quả cụ thể mà tổ chức muốn đạt được để bảo vệ thông tin, hệ thống, dịch vụ, con người và hoạt động trước các rủi ro an toàn thông tin. Mục tiêu có thể liên quan đến tính bí mật, toàn vẹn, sẵn sàng, xác thực, khả năng truy vết, quyền riêng tư, tuân thủ hoặc khả năng phục hồi.

Một mục tiêu bảo mật cần trả lời được bốn câu hỏi cốt lõi:

1. **Bảo vệ điều gì?** Xác định dịch vụ, quy trình, dữ liệu, hệ thống, nhóm người dùng hoặc tài sản nằm trong phạm vi.
2. **Muốn đạt trạng thái nào?** Mô tả kết quả hoặc mức bảo vệ mong muốn, chẳng hạn chỉ người được cấp quyền mới truy cập dữ liệu nhạy cảm.
3. **Vì sao kết quả đó quan trọng?** Liên kết với mục tiêu kinh doanh, tác động nếu thất bại, nghĩa vụ hoặc mức rủi ro tổ chức chấp nhận.
4. **Làm sao biết đã đạt?** Xác định chỉ số, ngưỡng, nguồn dữ liệu, thời hạn và người chịu trách nhiệm.

Ví dụ, “triển khai xác thực đa yếu tố” mô tả một hoạt động hoặc biện pháp. Mục tiêu ở cấp kết quả có thể là: “Giảm nguy cơ truy cập trái phép vào hệ thống trọng yếu bằng cách bảo đảm mọi tài khoản đặc quyền và tài khoản truy cập từ xa đều sử dụng xác thực mạnh, được quản lý và rà soát theo quy định nội bộ”. Khi viết mục tiêu, tổ chức cần bổ sung phạm vi cụ thể, thời hạn và tiêu chí đo lường phù hợp.

### Phân biệt mục tiêu với các thành phần liên quan

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Mục tiêu kinh doanh | Tổ chức cần đạt kết quả gì? | Duy trì dịch vụ thanh toán trực tuyến trong giờ hoạt động. |
| Security objective | Kết quả an toàn thông tin nào cần đạt để hỗ trợ mục tiêu kinh doanh? | Bảo đảm giao dịch thanh toán chính xác, có thể truy vết và được xử lý bởi thành phần được ủy quyền. |
| Chiến lược bảo mật | Tổ chức sẽ định hướng và phân bổ nguồn lực ra sao để đạt mục tiêu? | Ưu tiên bảo vệ luồng giao dịch, danh tính đặc quyền, khả năng giám sát và phục hồi. |
| Chính sách | Những nguyên tắc và yêu cầu bắt buộc nào định hướng hành vi? | Giao dịch và thay đổi cấu hình phải được xác thực, phân quyền và ghi nhật ký. |
| Kiểm soát | Cơ chế nào ngăn ngừa, phát hiện hoặc khắc phục rủi ro? | Xác thực mạnh, phân tách nhiệm vụ, đối soát và cảnh báo thay đổi bất thường. |
| Hoạt động | Công việc cụ thể nào được thực hiện? | Rà soát quyền truy cập hằng quý và kiểm thử cảnh báo. |
| Chỉ số | Dùng dữ liệu nào để đánh giá tiến độ hoặc hiệu quả? | Tỷ lệ tài khoản đặc quyền đáp ứng yêu cầu xác thực; số giao dịch sai lệch được phát hiện. |

Các thành phần cần liên kết nhưng không thể thay thế cho nhau. Nếu tổ chức chỉ đặt mục tiêu theo số lượng hoạt động, chẳng hạn “đào tạo 100% nhân viên”, tổ chức vẫn chưa biết nhân viên có nhận diện và xử lý đúng tình huống rủi ro hay không. Mục tiêu nên mô tả kết quả cần đạt; hoạt động và kiểm soát là cách tạo ra kết quả đó.

## 2. Nguồn hình thành mục tiêu bảo mật

Mục tiêu bảo mật cần xuất phát từ bối cảnh thực tế của tổ chức. Việc sao chép một bộ mục tiêu chung có thể tạo ra nhiều chỉ tiêu nhưng bỏ sót các rủi ro ảnh hưởng trực tiếp đến hoạt động.

### Mục tiêu và ưu tiên kinh doanh

Trước tiên, xác định kết quả kinh doanh cần duy trì hoặc phát triển: cung cấp dịch vụ liên tục, xử lý giao dịch chính xác, bảo vệ niềm tin khách hàng, ra mắt sản phẩm đúng hạn, duy trì chuỗi cung ứng hoặc bảo vệ sở hữu trí tuệ. Mỗi mục tiêu kinh doanh có những phụ thuộc và hậu quả khác nhau.

Ví dụ, doanh nghiệp thương mại điện tử cần bảo đảm khách hàng có thể đăng nhập, đặt hàng và thanh toán trong mùa cao điểm. Từ mục tiêu đó, tổ chức có thể xác định các kết quả bảo mật liên quan đến tính sẵn sàng của nền tảng, tính toàn vẹn của đơn hàng, bảo vệ dữ liệu cá nhân và khả năng phát hiện gian lận.

### Tài sản và hoạt động trọng yếu

Mục tiêu nên phản ánh giá trị và vai trò của tài sản trong hoạt động. Tài sản có thể gồm dữ liệu, ứng dụng, hạ tầng, thiết bị, tài khoản, khóa mật mã, quy trình, nhân sự, địa điểm và dịch vụ của nhà cung cấp. Cần xác định chủ sở hữu, mức độ quan trọng, phụ thuộc và hậu quả khi tài sản bị lộ, sửa đổi, mất hoặc không thể sử dụng.

Không nhất thiết mọi tài sản đều có cùng mức bảo vệ. Hệ thống xử lý lương, kho mã nguồn, cổng thanh toán và trang giới thiệu công khai có thể cần mục tiêu khác nhau do loại dữ liệu, tác động và mức độ phụ thuộc khác nhau.

### Đánh giá rủi ro và sự cố

Kịch bản rủi ro giúp chuyển các lo ngại chung thành mục tiêu cụ thể. Một kịch bản cần chỉ ra sự kiện hoặc mối đe dọa, điểm yếu, tài sản bị ảnh hưởng và hậu quả. Ví dụ, tài khoản quản trị bị chiếm quyền có thể làm lộ dữ liệu, thay đổi cấu hình hoặc gián đoạn dịch vụ. Mục tiêu tương ứng có thể tập trung vào quản lý danh tính đặc quyền, phát hiện hành vi bất thường và khôi phục cấu hình đáng tin cậy.

Sự cố, sự kiện suýt gây sự cố, kết quả kiểm toán, kiểm thử xâm nhập và phản hồi khách hàng cũng cung cấp bằng chứng về những mục tiêu chưa đạt hoặc chưa được xác định đầy đủ.

### Khẩu vị rủi ro và mức chấp nhận

Khẩu vị rủi ro thể hiện mức và loại rủi ro tổ chức sẵn sàng theo đuổi hoặc duy trì để đạt mục tiêu. Mục tiêu bảo mật cần tương thích với định hướng này và các giới hạn cụ thể của hoạt động. Ví dụ, tổ chức có thể chấp nhận gián đoạn ngắn đối với một dịch vụ phụ trợ, nhưng không chấp nhận sai lệch giao dịch hoặc truy cập trái phép vào dữ liệu đặc biệt nhạy cảm.

Khi mức rủi ro hiện tại vượt quá ngưỡng được phê duyệt, mục tiêu có thể yêu cầu giảm rủi ro trong thời hạn xác định. Nếu tổ chức chấp nhận rủi ro còn lại, quyết định cần do đúng cấp có thẩm quyền phê duyệt và có căn cứ, thời hạn hoặc điều kiện xem xét lại.

### Nghĩa vụ pháp lý, hợp đồng và cam kết

Yêu cầu từ luật, quy định, giấy phép, hợp đồng, tiêu chuẩn được cam kết và chính sách nội bộ có thể tạo ra kết quả bảo mật bắt buộc. Tổ chức cần xác định yêu cầu nào áp dụng, phạm vi chủ thể và dữ liệu, thời hạn, bằng chứng và hậu quả khi không đáp ứng. Mục tiêu cần phản ánh nghĩa vụ đã được xác minh, thay vì chỉ dùng một câu chung như “tuân thủ mọi quy định”.

### Thay đổi trong môi trường hoạt động

Mở thị trường, sáp nhập, chuyển hệ thống lên đám mây, sử dụng nhà cung cấp mới, làm việc từ xa, áp dụng công nghệ mới hoặc thay đổi mô hình dữ liệu đều có thể tạo ra rủi ro mới. Mục tiêu bảo mật cần được xem xét lại khi các thay đổi làm thay đổi phạm vi, mức phơi nhiễm hoặc tác động.

## 3. Quy trình xây dựng security objective

Có thể sử dụng quy trình tám bước sau để chuyển nhu cầu kinh doanh và kết quả đánh giá rủi ro thành mục tiêu có thể quản trị.

### Bước 1: Hiểu bối cảnh và phạm vi

Xác định chiến lược kinh doanh, dịch vụ, quy trình, thị trường, bên liên quan và thay đổi đang diễn ra. Làm rõ mục tiêu áp dụng cho toàn tổ chức, một pháp nhân, một đơn vị, một sản phẩm hay một hệ thống. Phạm vi quá rộng khiến việc đo lường khó thực hiện; phạm vi quá hẹp có thể bỏ sót phụ thuộc quan trọng.

### Bước 2: Xác định kết quả kinh doanh cần hỗ trợ

Viết rõ kết quả kinh doanh, tiêu chí thành công và mức độ quan trọng. Trao đổi với chủ sở hữu nghiệp vụ để hiểu thời điểm hoạt động cần sẵn sàng, dữ liệu nào cần chính xác, thông tin nào cần giữ bí mật và hậu quả nào không thể chấp nhận.

### Bước 3: Nhận diện tài sản, phụ thuộc và bên liên quan

Lập danh mục tài sản liên quan, chủ sở hữu, người sử dụng, nhà cung cấp và luồng dữ liệu. Xác định thành phần nào có thể làm gián đoạn mục tiêu kinh doanh hoặc khiến rủi ro lan sang hoạt động khác.

### Bước 4: Phân tích kịch bản và đánh giá rủi ro

Xem xét mối đe dọa, điểm yếu, khả năng xảy ra, tác động và kiểm soát hiện có. Đánh giá theo các chiều phù hợp như tài chính, vận hành, khách hàng, pháp lý, hợp đồng, an toàn và uy tín. Ghi nhận rủi ro vốn có và rủi ro còn lại khi dữ liệu cho phép.

### Bước 5: Chọn kết quả bảo mật cần đạt

Chuyển các rủi ro ưu tiên thành trạng thái mong muốn. Ví dụ, từ rủi ro tài khoản đặc quyền bị chiếm quyền, mục tiêu có thể là giới hạn khả năng truy cập, xác minh danh tính, phát hiện hành vi bất thường và bảo đảm mọi phiên quản trị đều có thể truy vết.

### Bước 6: Viết mục tiêu rõ và có thể đo lường

Nêu phạm vi, kết quả, chỉ số hoặc tiêu chí đánh giá, chủ sở hữu và thời hạn. Nếu chưa thể định lượng đáng tin cậy, dùng tiêu chí định tính có bằng chứng kiểm chứng được và xác định công việc cần làm để xây dựng đường cơ sở dữ liệu.

### Bước 7: Ưu tiên, phê duyệt và phân bổ nguồn lực

Đánh giá mức tác động, mức rủi ro, tính cấp thiết, sự phụ thuộc, chi phí và năng lực triển khai. Chủ sở hữu nghiệp vụ và chức năng liên quan xác nhận mục tiêu; cấp quản trị phù hợp phê duyệt mức ưu tiên, nguồn lực và rủi ro còn lại.

### Bước 8: Chuyển thành kế hoạch và theo dõi

Phân rã mục tiêu thành chính sách, kiểm soát, sáng kiến, người thực hiện, mốc thời gian và bằng chứng. Thiết lập chu kỳ báo cáo và điều kiện xem xét lại. Khi kết quả đo không đạt, cần phân tích nguyên nhân và quyết định điều chỉnh biện pháp, nguồn lực hoặc mục tiêu.

## 4. Viết mục tiêu theo tiêu chí SMART

SMART là cách kiểm tra tính rõ ràng và khả năng thực hiện của mục tiêu. Có thể áp dụng linh hoạt để tránh mục tiêu mơ hồ hoặc không thể đánh giá.

| Tiêu chí | Ý nghĩa | Câu hỏi kiểm tra |
|---|---|---|
| Specific – Cụ thể | Xác định rõ kết quả và phạm vi | Hệ thống, dữ liệu, hoạt động hoặc nhóm người dùng nào được bao phủ? |
| Measurable – Đo lường được | Có chỉ số hoặc tiêu chí xác minh | Cần dữ liệu hay bằng chứng nào để biết mục tiêu đạt? |
| Achievable – Có thể đạt | Phù hợp nguồn lực, công nghệ và năng lực | Có chủ sở hữu, ngân sách, kỹ năng và thời gian cần thiết không? |
| Relevant – Liên quan | Hỗ trợ mục tiêu kinh doanh và xử lý rủi ro đáng kể | Vì sao mục tiêu này quan trọng với tổ chức? |
| Time-bound – Có thời hạn | Có mốc hoàn thành và chu kỳ xem xét | Khi nào cần đạt và khi nào cần báo cáo lại? |

Ví dụ mục tiêu chưa đủ rõ: “Tăng cường bảo mật hệ thống”. Câu này không chỉ ra hệ thống nào, trạng thái nào cần đạt và cách đo.

Một cách diễn đạt tốt hơn: “Đến cuối quý IV, bảo đảm toàn bộ tài khoản đặc quyền trong các hệ thống thanh toán thuộc phạm vi sử dụng tài khoản định danh riêng, xác thực đa yếu tố và được rà soát quyền ít nhất mỗi quý; mọi ngoại lệ phải có chủ sở hữu, lý do và phê duyệt còn hiệu lực”. Tổ chức cần xác định danh mục hệ thống, cách tính tỷ lệ bao phủ, nguồn bằng chứng và người chịu trách nhiệm trước khi phê duyệt.

SMART không có nghĩa mọi mục tiêu phải có một con số tùy ý. Nếu chưa có dữ liệu nền, tổ chức có thể đặt mục tiêu giai đoạn đầu là lập danh mục, xác định cách đo và thiết lập đường cơ sở trong thời hạn cụ thể. Sau đó mới đặt ngưỡng cải thiện phù hợp với mức rủi ro và năng lực.

## 5. Phân tầng mục tiêu và liên kết với chiến lược

Mục tiêu bảo mật thường tồn tại ở nhiều cấp độ. Phân tầng giúp chuyển định hướng dài hạn thành kết quả trung hạn và công việc vận hành có thể theo dõi.

| Cấp độ | Vai trò | Ví dụ |
|---|---|---|
| Chiến lược | Định hướng kết quả dài hạn và ưu tiên đầu tư | Bảo vệ niềm tin khách hàng bằng cách duy trì tính bí mật, toàn vẹn và sẵn sàng của các dịch vụ số trọng yếu. |
| Chiến thuật | Chuyển định hướng thành các năng lực hoặc chương trình | Thiết lập quản trị danh tính tập trung, giám sát tập trung và khả năng phục hồi cho các dịch vụ trọng yếu. |
| Vận hành | Xác định kết quả cụ thể của nhóm và quy trình | Rà soát toàn bộ tài khoản đặc quyền theo chu kỳ; kiểm thử khôi phục theo kế hoạch; điều tra cảnh báo theo mức độ ưu tiên. |

Các mục tiêu cấp thấp cần đóng góp rõ ràng cho mục tiêu cấp cao. Nếu một nhóm thực hiện nhiều hoạt động nhưng không thể giải thích chúng hỗ trợ mục tiêu nào, tổ chức nên xem xét lại thứ tự ưu tiên và cách phân bổ nguồn lực.

### Chuỗi liên kết từ kinh doanh đến kiểm soát

```text
Mục tiêu kinh doanh
        |
        v
Hoạt động, dịch vụ và tài sản trọng yếu
        |
        v
Kịch bản rủi ro và tác động
        |
        v
Security objective
        |
        v
Chính sách và yêu cầu kiểm soát
        |
        v
Sáng kiến, hoạt động và chủ sở hữu
        |
        v
Chỉ số, bằng chứng và quyết định quản trị
```

Ví dụ, mục tiêu kinh doanh “xử lý đơn hàng chính xác trong mùa cao điểm” phụ thuộc vào cơ sở dữ liệu đơn hàng và tích hợp thanh toán. Rủi ro có thể là sửa đổi trái phép dữ liệu giao dịch. Security objective có thể là “bảo đảm mọi thay đổi dữ liệu giao dịch quan trọng được xác thực, phân quyền, ghi nhận và có thể đối soát”. Các kiểm soát có thể gồm phân tách nhiệm vụ, kiểm soát thay đổi, nhật ký bất biến phù hợp và đối soát tự động. Chỉ số có thể theo dõi tỷ lệ thay đổi có phê duyệt, số sai lệch đối soát và thời gian điều tra bất thường.

## 6. Ưu tiên mục tiêu bảo mật

Tổ chức thường có nhiều mục tiêu hơn nguồn lực có thể triển khai cùng lúc. Ưu tiên cần dựa trên bằng chứng và mức rủi ro, thay vì dựa trên mức độ nổi bật của công nghệ hoặc sở thích của từng nhóm.

Các yếu tố có thể xem xét gồm:

- **Tác động kinh doanh:** mức ảnh hưởng đến doanh thu, vận hành, khách hàng, an toàn con người, nghĩa vụ và uy tín.
- **Mức rủi ro:** khả năng xảy ra, mức độ nghiêm trọng, phạm vi ảnh hưởng và khả năng lan rộng.
- **Khoảng cách với khẩu vị rủi ro:** rủi ro hiện tại có vượt ngưỡng hoặc giới hạn đã phê duyệt không?
- **Tính bắt buộc và thời hạn:** có nghĩa vụ pháp lý, hợp đồng, giấy phép hoặc thời hạn khắc phục nào cần đáp ứng không?
- **Mức độ phụ thuộc:** mục tiêu có phải điều kiện để triển khai các mục tiêu khác hoặc duy trì dịch vụ trọng yếu không?
- **Khả năng thực hiện:** có đủ nhân lực, kỹ năng, ngân sách, dữ liệu và sự hỗ trợ của chủ sở hữu không?
- **Hiệu quả dự kiến:** biện pháp có giảm rủi ro đáng kể và có thể kiểm chứng không?

Có thể sử dụng ma trận ưu tiên đơn giản để hỗ trợ thảo luận:

| Mức ưu tiên | Đặc điểm | Cách xử lý |
|---|---|---|
| Khẩn cấp | Rủi ro vượt giới hạn, tác động rất lớn hoặc có thời hạn bắt buộc gần | Báo cáo cấp có thẩm quyền, xác định biện pháp giảm thiểu tức thời và kế hoạch khắc phục có người chịu trách nhiệm. |
| Cao | Rủi ro đáng kể đối với dịch vụ hoặc dữ liệu trọng yếu | Đưa vào kế hoạch ưu tiên, cấp nguồn lực và theo dõi tiến độ thường xuyên. |
| Trung bình | Có rủi ro nhưng tác động hoặc mức phơi nhiễm thấp hơn; kiểm soát hiện tại còn hỗ trợ | Lập kế hoạch xử lý theo lộ trình và theo dõi xu hướng. |
| Thấp | Tác động hạn chế và nằm trong giới hạn chấp nhận đã phê duyệt | Duy trì kiểm soát, theo dõi thay đổi và xem xét lại theo chu kỳ. |

Đây là khung tham khảo, không phải thang điểm bắt buộc. Tổ chức cần định nghĩa tiêu chí và ngưỡng phù hợp. Một nghĩa vụ bắt buộc hoặc rủi ro gây hậu quả nghiêm trọng có thể cần ưu tiên cao ngay cả khi xác suất được đánh giá thấp. Không nên dùng điểm số tổng hợp để che khuất một tác động nghiêm trọng hoặc một điều kiện bắt buộc.

## 7. Đo lường mức độ đạt mục tiêu

Mục tiêu cần được theo dõi bằng chỉ số và bằng chứng phù hợp. Có thể kết hợp chỉ số kết quả, chỉ số rủi ro và chỉ số hiệu quả kiểm soát.

### Ba nhóm chỉ số

- **KPI (Key Performance Indicator):** đo kết quả hoặc hiệu suất của hoạt động, ví dụ thời gian khôi phục thực tế, tỷ lệ dịch vụ trọng yếu đáp ứng mục tiêu sẵn sàng hoặc tỷ lệ yêu cầu quyền riêng tư được xử lý đúng hạn.
- **KRI (Key Risk Indicator):** cảnh báo mức phơi nhiễm hoặc xu hướng rủi ro, ví dụ số tài khoản đặc quyền không có chủ sở hữu, số lỗ hổng nghiêm trọng quá hạn trên hệ thống trọng yếu hoặc mức tập trung vào một nhà cung cấp.
- **Chỉ số hiệu quả kiểm soát:** cho biết kiểm soát có được thực hiện và vận hành như thiết kế hay không, ví dụ tỷ lệ tài khoản được rà soát, tỷ lệ bản sao lưu khôi phục thành công hoặc tỷ lệ thay đổi có phê duyệt.

Ví dụ cho mục tiêu bảo vệ tài khoản đặc quyền:

| Thành phần | Nội dung |
|---|---|
| Mục tiêu | Giảm nguy cơ truy cập trái phép vào hệ thống trọng yếu thông qua tài khoản đặc quyền. |
| Phạm vi | Tất cả tài khoản đặc quyền trong danh mục hệ thống trọng yếu đã được phê duyệt. |
| KPI | Tỷ lệ hệ thống trọng yếu có danh mục tài khoản đặc quyền được xác nhận đầy đủ. |
| KRI | Số tài khoản đặc quyền không có chủ sở hữu hoặc có quyền không còn phù hợp. |
| Chỉ số kiểm soát | Tỷ lệ tài khoản đặc quyền dùng xác thực mạnh; tỷ lệ rà soát quyền hoàn thành đúng hạn. |
| Bằng chứng | Danh mục tài khoản, cấu hình xác thực, biên bản rà soát, phê duyệt ngoại lệ và nhật ký truy cập. |
| Chủ sở hữu | Chủ sở hữu hệ thống phối hợp với quản trị danh tính và an toàn thông tin. |

### Xây dựng chỉ số có thể sử dụng

Mỗi chỉ số nên có định nghĩa, công thức, phạm vi, nguồn dữ liệu, tần suất đo, người chịu trách nhiệm, ngưỡng cảnh báo và hành động khi vượt ngưỡng. Ví dụ, “tỷ lệ tài khoản được bảo vệ” cần làm rõ mẫu số gồm những loại tài khoản nào, tài khoản dịch vụ có được tính không, tài khoản ngoại lệ được xử lý thế nào và dữ liệu lấy từ hệ thống nào.

Không nên chỉ đo số lượng hoạt động. Số lượng khóa đào tạo đã tổ chức không cho biết nhân viên có xử lý đúng email lừa đảo hay không; số lượng lỗ hổng đã đóng không cho biết hệ thống trọng yếu còn lỗ hổng nghiêm trọng nào quá hạn. Cần kết hợp dữ liệu hoạt động với kết quả và xu hướng rủi ro.

Khi số liệu chưa đầy đủ, cần công bố rõ giới hạn và kế hoạch cải thiện chất lượng dữ liệu. Một chỉ số không đáng tin cậy có thể dẫn đến quyết định sai, vì vậy chất lượng đo lường cũng là một phần của governance.

## 8. Phân công trách nhiệm và phê duyệt mục tiêu

Mục tiêu bảo mật cần có chủ sở hữu chịu trách nhiệm về kết quả. Bộ phận an toàn thông tin có thể điều phối phương pháp và tư vấn, nhưng chủ sở hữu nghiệp vụ phải tham gia xác định tác động, phạm vi và mức ưu tiên.

| Vai trò | Trách nhiệm đối với security objective |
|---|---|
| Hội đồng quản trị hoặc lãnh đạo cấp cao | Phê duyệt định hướng và mục tiêu trọng yếu; giám sát rủi ro; bảo đảm nguồn lực và trách nhiệm giải trình. |
| Lãnh đạo an toàn thông tin | Đề xuất mục tiêu, xây dựng phương pháp, tổng hợp rủi ro và báo cáo tiến độ. |
| Chủ sở hữu nghiệp vụ hoặc sản phẩm | Xác định kết quả kinh doanh, tác động, phạm vi và chấp nhận trách nhiệm đối với rủi ro thuộc hoạt động. |
| Chủ sở hữu tài sản hoặc hệ thống | Xác nhận phạm vi kỹ thuật, triển khai kiểm soát và cung cấp bằng chứng. |
| Công nghệ thông tin và vận hành | Vận hành biện pháp, duy trì dữ liệu đo lường, xử lý sự cố và báo cáo sai lệch. |
| Pháp chế, quyền riêng tư và tuân thủ | Xác nhận yêu cầu áp dụng và tư vấn các nghĩa vụ liên quan. |
| Quản trị rủi ro | Hỗ trợ đánh giá, theo dõi rủi ro còn lại, tổng hợp ngoại lệ và báo cáo. |
| Kiểm toán nội bộ hoặc chức năng đảm bảo | Đánh giá độc lập tính phù hợp của mục tiêu, kiểm soát và bằng chứng. |

Mỗi mục tiêu nên có một chủ sở hữu chịu trách nhiệm cuối cùng, kể cả khi nhiều nhóm cùng thực hiện. Cần phân biệt người đề xuất, người phê duyệt, người thực hiện, người được tham vấn và người nhận báo cáo. Người vận hành kiểm soát không mặc nhiên có quyền chấp nhận rủi ro kinh doanh còn lại.

### Hồ sơ phê duyệt mục tiêu

Một hồ sơ mục tiêu có thể bao gồm:

- Mã và tên mục tiêu.
- Lý do kinh doanh và kịch bản rủi ro liên quan.
- Phạm vi, hệ thống, dữ liệu, đơn vị và bên thứ ba liên quan.
- Kết quả mong muốn và tiêu chí đánh giá.
- Chỉ số, đường cơ sở, ngưỡng, nguồn dữ liệu và tần suất báo cáo.
- Chủ sở hữu, người phê duyệt và các nhóm phối hợp.
- Thời hạn, mốc triển khai, nguồn lực và phụ thuộc.
- Rủi ro còn lại, ngoại lệ, giả định và điều kiện xem xét lại.

Hồ sơ cần được quản lý phiên bản và lưu cùng quyết định phê duyệt. Khi mục tiêu thay đổi, cần ghi lại lý do, tác động, người phê duyệt và ngày hiệu lực.

## 9. Tình huống thực hành: xác định mục tiêu cho nền tảng giao dịch

Một doanh nghiệp cung cấp nền tảng giao dịch trực tuyến đặt mục tiêu tăng số lượng khách hàng và duy trì dịch vụ trong các đợt cao điểm. Nền tảng gồm ứng dụng web, dịch vụ xác thực, cơ sở dữ liệu giao dịch, cổng thanh toán, hệ thống hỗ trợ khách hàng và hạ tầng đám mây. Dữ liệu gồm thông tin tài khoản, lịch sử giao dịch và dữ liệu liên hệ.

### Xác định nhu cầu và rủi ro

Chủ sở hữu nghiệp vụ xác định ba kết quả kinh doanh quan trọng: khách hàng có thể thực hiện giao dịch đúng thời điểm; giao dịch được ghi nhận chính xác; dữ liệu khách hàng được bảo vệ. Đánh giá rủi ro nhận diện các kịch bản như chiếm quyền tài khoản, sửa đổi dữ liệu giao dịch, gián đoạn dịch vụ, rò rỉ dữ liệu qua công cụ hỗ trợ và lỗi từ nhà cung cấp.

### Xây dựng các mục tiêu

| Mã | Security objective | Lý do kinh doanh | Ví dụ tiêu chí theo dõi |
|---|---|---|---|
| SO-01 | Bảo đảm tính sẵn sàng và khả năng khôi phục của các thành phần trọng yếu trong giới hạn đã được chủ dịch vụ phê duyệt. | Duy trì giao dịch và giảm tác động của gián đoạn. | Thời gian sẵn sàng; thời gian khôi phục thực tế; kết quả diễn tập khôi phục so với RTO/RPO. |
| SO-02 | Bảo vệ tính toàn vẹn và khả năng truy vết của dữ liệu giao dịch từ lúc tạo đến khi đối soát. | Ngăn sai lệch giao dịch và hỗ trợ điều tra. | Số sai lệch đối soát; tỷ lệ thay đổi quan trọng có phê duyệt và nhật ký đầy đủ. |
| SO-03 | Hạn chế truy cập dữ liệu khách hàng theo đúng thẩm quyền và mục đích được phê duyệt. | Duy trì niềm tin và đáp ứng nghĩa vụ bảo vệ dữ liệu. | Tỷ lệ quyền được rà soát; số truy cập bất thường; thời gian xử lý quyền khi nhân sự thay đổi. |
| SO-04 | Phát hiện và xử lý kịp thời các hành vi có dấu hiệu chiếm quyền tài khoản hoặc lạm dụng đặc quyền. | Giảm khả năng gian lận và giảm thời gian kẻ tấn công hoạt động. | Thời gian phát hiện; thời gian điều tra; tỷ lệ cảnh báo trọng yếu được xử lý đúng hạn. |

Các mục tiêu trên cần được cụ thể hóa bằng phạm vi hệ thống, ngưỡng và thời hạn dựa trên dữ liệu thực tế. Ví dụ, RTO và RPO phải được xác định từ phân tích tác động kinh doanh và năng lực kỹ thuật; không nên chọn một con số chung cho mọi dịch vụ.

### Phân rã mục tiêu thành kế hoạch

Với SO-02, tổ chức có thể phân rã công việc thành kiểm soát thay đổi dữ liệu, phân tách nhiệm vụ, nhật ký bảo vệ khỏi sửa đổi trái phép, đối soát tự động và quy trình xử lý ngoại lệ. Chủ sở hữu dữ liệu xác định giao dịch nào cần bảo vệ đặc biệt; nhóm kỹ thuật triển khai kiểm soát; an toàn thông tin theo dõi hiệu quả; kiểm toán kiểm tra độc lập bằng chứng.

Nếu chỉ số sai lệch tăng, tổ chức cần xác định nguyên nhân là lỗi ứng dụng, thay đổi trái phép, dữ liệu nguồn không chính xác hay kiểm soát đối soát không đủ. Kết quả điều tra có thể dẫn đến điều chỉnh kiểm soát, cập nhật mục tiêu hoặc mở hồ sơ rủi ro mới.

### Báo cáo cho lãnh đạo

Báo cáo nên thể hiện trạng thái mục tiêu, xu hướng rủi ro, mức sai lệch so với ngưỡng, hành động đang thực hiện, quyết định cần lãnh đạo hỗ trợ và rủi ro còn lại. Một báo cáo chỉ liệt kê số dự án hoàn thành sẽ không cho biết dịch vụ và dữ liệu có đang được bảo vệ tốt hơn hay không.

## 10. Theo dõi và xem xét lại security objective

Mục tiêu không phải tài liệu tĩnh. Tổ chức cần xem xét định kỳ và khi có sự kiện làm thay đổi bối cảnh.

Các sự kiện có thể kích hoạt rà soát gồm:

- Thay đổi chiến lược, mô hình kinh doanh hoặc mức độ ưu tiên dịch vụ.
- Ra mắt sản phẩm, mở thị trường hoặc xử lý loại dữ liệu mới.
- Thay đổi kiến trúc, nhà cung cấp, hạ tầng hoặc luồng dữ liệu.
- Sự cố nghiêm trọng, xu hướng tấn công mới hoặc lỗ hổng ảnh hưởng diện rộng.
- Thay đổi luật, quy định, hợp đồng hoặc yêu cầu khách hàng.
- Kết quả kiểm toán, đánh giá rủi ro hoặc kiểm thử cho thấy mục tiêu không còn phù hợp.
- Nguồn lực hoặc năng lực thực tế thay đổi khiến kế hoạch không còn khả thi.

Trong mỗi kỳ xem xét, cần đánh giá mục tiêu còn liên quan không, chỉ số có phản ánh đúng kết quả không, ngưỡng còn phù hợp không, kiểm soát có hiệu quả không và rủi ro còn lại có nằm trong giới hạn được phê duyệt không. Có thể tiếp tục, điều chỉnh, thay thế hoặc kết thúc một mục tiêu khi có căn cứ và phê duyệt phù hợp.

Nếu mục tiêu không đạt, không nên tự động hạ ngưỡng để làm đẹp báo cáo. Cần phân tích nguyên nhân, tác động và rủi ro; xác định hành động khắc phục, chủ sở hữu, thời hạn và nhu cầu báo cáo lên cấp cao hơn. Việc chấp nhận phần rủi ro còn lại cần được phê duyệt đúng thẩm quyền.

## 11. Những sai lầm thường gặp

**Viết mục tiêu thành tên công cụ hoặc dự án.** “Triển khai SIEM”, “mua EDR” hay “di chuyển lên đám mây” mô tả phương tiện hoặc hoạt động. Cần xác định kết quả bảo mật mà khoản đầu tư đó hỗ trợ.

**Dùng câu quá chung.** “Tăng cường an toàn thông tin” không cho biết phạm vi, trạng thái mong muốn hay cách đo. Hãy mô tả tài sản, rủi ro, kết quả và tiêu chí xác minh.

**Không liên kết với mục tiêu kinh doanh.** Mục tiêu có thể tạo thêm công việc nhưng không giảm rủi ro trọng yếu. Cần nêu rõ hoạt động hoặc giá trị được bảo vệ và hậu quả nếu không đạt.

**Đặt quá nhiều chỉ tiêu nhưng không có ưu tiên.** Một danh sách dài khiến nguồn lực bị phân tán. Cần ưu tiên theo tác động, rủi ro, nghĩa vụ và khả năng thực hiện.

**Đặt chỉ tiêu số học tùy ý.** Mục tiêu 100% hoặc thời hạn rất ngắn không tự động làm tăng an toàn. Ngưỡng cần dựa trên phạm vi, dữ liệu nền, năng lực và mức rủi ro được chấp nhận.

**Không chỉ định chủ sở hữu.** Mục tiêu không có người chịu trách nhiệm thường không được theo dõi đến cùng. Mỗi mục tiêu cần một chủ sở hữu rõ ràng và các vai trò phối hợp.

**Đo hoạt động thay cho kết quả.** Số lượng bản vá hoặc khóa đào tạo không chứng minh rủi ro đã giảm. Cần kết hợp KPI, KRI, chỉ số kiểm soát và bằng chứng thực tế.

**Không cập nhật khi bối cảnh thay đổi.** Mục tiêu cũ có thể không còn phù hợp sau khi tổ chức thay đổi dịch vụ, dữ liệu hoặc nhà cung cấp. Cần gắn rà soát mục tiêu với quản lý thay đổi và chu kỳ đánh giá rủi ro.

## 12. Câu hỏi tự kiểm tra

1. Phân biệt security objective với một hoạt động triển khai kiểm soát. Hãy đưa ra một ví dụ cho mỗi loại.
2. Vì sao mục tiêu bảo mật cần bắt đầu từ mục tiêu kinh doanh và tài sản trọng yếu?
3. Hãy viết lại mục tiêu “tăng cường bảo mật tài khoản” theo tiêu chí SMART.
4. KPI, KRI và chỉ số hiệu quả kiểm soát khác nhau như thế nào? Nêu ví dụ cho mục tiêu bảo vệ tài khoản đặc quyền.
5. Ai nên chịu trách nhiệm cuối cùng đối với mục tiêu bảo vệ một quy trình kinh doanh trọng yếu? Vai trò của bộ phận an toàn thông tin là gì?
6. Khi mục tiêu không đạt ngưỡng đã phê duyệt, tổ chức cần thực hiện những bước nào trước khi chấp nhận rủi ro còn lại?
7. Nêu ba thay đổi có thể khiến tổ chức cần xem xét lại security objective.

## Kết luận

Security objective mô tả kết quả bảo mật mà tổ chức cần đạt để hỗ trợ mục tiêu kinh doanh và xử lý rủi ro quan trọng. Mục tiêu có chất lượng phải xuất phát từ bối cảnh, tài sản và kịch bản rủi ro; nêu rõ phạm vi, kết quả, chủ sở hữu, thời hạn và tiêu chí đánh giá; được ưu tiên và phê duyệt theo thẩm quyền; rồi chuyển thành chính sách, kiểm soát và kế hoạch có bằng chứng. Việc theo dõi chỉ số và xem xét khi có thay đổi giúp chiến lược bảo mật luôn gắn với nhu cầu hoạt động và mức rủi ro tổ chức chấp nhận.
