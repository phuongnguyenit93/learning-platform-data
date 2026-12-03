# Khoảng cách giữa target và actual

Khi tổ chức lựa chọn biện pháp xử lý một rủi ro an toàn thông tin, kế hoạch thường nêu mức rủi ro mong muốn sau khi các biện pháp được triển khai. Chẳng hạn, sau khi áp dụng xác thực đa yếu tố, rà soát quyền và giám sát tài khoản đặc quyền, tổ chức kỳ vọng rủi ro chiếm đoạt tài khoản sẽ giảm xuống mức trung bình. Tuy nhiên, kết quả kiểm tra sau triển khai có thể cho thấy nhiều tài khoản chưa được bao phủ, ngoại lệ chưa hết hạn hoặc cảnh báo chưa được xử lý đúng thời gian. Mức rủi ro thực tế vì vậy có thể cao hơn mục tiêu.

**Khoảng cách giữa target và actual** là chênh lệch giữa mức rủi ro còn lại mà tổ chức đặt mục tiêu đạt được sau xử lý và mức rủi ro còn lại được xác định từ tình trạng kiểm soát, bằng chứng và bối cảnh thực tế. Phân tích khoảng cách giúp tổ chức biết biện pháp đã tạo ra kết quả như kỳ vọng chưa, phần thiếu hụt nằm ở đâu và cần quyết định điều chỉnh nào.

Trong quản trị rủi ro an toàn thông tin, cần phân biệt rõ inherent risk, target residual risk và actual residual risk. Mục tiêu là biến kỳ vọng xử lý thành tiêu chí có thể kiểm tra, sau đó so sánh với bằng chứng vận hành. Việc này hỗ trợ quyết định về nguồn lực, thời hạn, biện pháp bổ sung, chấp nhận rủi ro và báo cáo lên cấp có thẩm quyền.

## 1. Target và actual trong quản trị rủi ro là gì?

### Target residual risk – rủi ro còn lại mục tiêu

**Target residual risk** là mức rủi ro còn lại mà tổ chức dự kiến hoặc đặt mục tiêu đạt được sau khi hoàn thành các biện pháp xử lý đã chọn và khi các biện pháp đó vận hành đúng như thiết kế. Mức mục tiêu cần phản ánh kết quả mong muốn, khẩu vị rủi ro, nghĩa vụ áp dụng và khả năng thực thi.

Target residual risk phải gắn với một kịch bản cụ thể và các điều kiện giả định. Ví dụ: “Sau khi triển khai MFA cho toàn bộ tài khoản đặc quyền, thu hồi tài khoản không còn nhu cầu và kiểm tra cảnh báo hằng ngày, rủi ro truy cập trái phép dự kiến giảm xuống mức trung bình”. Mục tiêu này cần có tiêu chí bao phủ, hiệu lực và thời điểm đánh giá rõ ràng.

### Actual residual risk – rủi ro còn lại thực tế

**Actual residual risk** là mức rủi ro còn lại được đánh giá tại thời điểm xem xét, dựa trên kiểm soát đã thực sự triển khai, phạm vi bao phủ, kết quả kiểm tra và bằng chứng vận hành. Mức này phản ánh tình trạng hiện tại của kịch bản, bao gồm cả những ngoại lệ, sai lệch, sự cố và thay đổi bối cảnh đã biết.

Actual residual risk không thể chỉ dựa trên việc dự án đã đánh dấu hoàn thành hoặc công cụ đã được cài đặt. Cần xác minh kiểm soát có hoạt động trong môi trường và phạm vi liên quan hay không, có được duy trì hay không và có làm giảm likelihood hoặc impact như dự kiến hay không.

### Inherent risk – rủi ro vốn có

**Inherent risk** là mức rủi ro của kịch bản trước khi tính đến hiệu lực của các kiểm soát. Đây là điểm tham chiếu để hiểu mức phơi nhiễm ban đầu. Khi phân tích khoảng cách target–actual, inherent risk giúp giải thích mức giảm rủi ro mà tổ chức kỳ vọng đạt được sau xử lý.

| Đại lượng | Ý nghĩa | Căn cứ chính |
|---|---|---|
| Inherent risk | Rủi ro trước khi tính hiệu lực kiểm soát | Bối cảnh, tài sản, kịch bản, likelihood và impact trước kiểm soát |
| Target residual risk | Mức rủi ro còn lại mong muốn sau xử lý | Kế hoạch xử lý, kiểm soát mục tiêu, khẩu vị và giả định |
| Actual residual risk | Mức rủi ro còn lại hiện tại | Kiểm soát đã triển khai, kiểm tra hiệu lực, dữ liệu vận hành và bối cảnh hiện tại |

## 2. Khoảng cách target–actual thể hiện điều gì?

Khoảng cách cho biết kết quả hiện tại đang lệch bao nhiêu so với kết quả mong muốn. Nếu actual residual risk cao hơn target residual risk, tổ chức chưa đạt mục tiêu giảm rủi ro. Nếu actual thấp hơn target, kết quả hiện tại tốt hơn mức mục tiêu, nhưng vẫn cần xác minh rằng cách đánh giá và phạm vi so sánh nhất quán.

Với thang điểm mà giá trị cao hơn thể hiện rủi ro cao hơn, có thể biểu diễn chênh lệch như sau:

\[
\text{Risk Gap} = R_{actual} - R_{target}
\]

- **Risk Gap > 0:** actual cao hơn target; tồn tại thiếu hụt so với mục tiêu.
- **Risk Gap = 0:** actual bằng target theo phương pháp đo đang dùng.
- **Risk Gap < 0:** actual thấp hơn target; kết quả tốt hơn mục tiêu theo thang đo đó.

Đây là cách biểu diễn đơn giản. Không phải mọi thang rủi ro đều cho phép trừ điểm có ý nghĩa toán học. Với thang định tính hoặc ma trận thứ bậc, nên so sánh mức phân loại, vị trí trên ma trận và các chiều likelihood/impact thay vì diễn giải hiệu số như một lượng rủi ro chính xác.

### Target không đồng nghĩa với khẩu vị rủi ro

Khẩu vị rủi ro (risk appetite) mô tả mức và loại rủi ro tổ chức sẵn sàng chấp nhận để theo đuổi mục tiêu. Target residual risk là kết quả dự kiến của một kế hoạch xử lý cụ thể. Target thường cần nằm trong giới hạn được chấp nhận, nhưng hai khái niệm không giống nhau.

Ví dụ, khẩu vị có thể cho phép rủi ro ở mức trung bình đối với một hệ thống hỗ trợ nội bộ. Kế hoạch kiểm soát đặt mục tiêu giảm rủi ro xuống thấp. Nếu actual vẫn ở mức trung bình, tổ chức có thể đang nằm trong khẩu vị nhưng chưa đạt mục tiêu kiểm soát đã cam kết. Ngược lại, actual vượt khẩu vị cần được xử lý hoặc chuyển cấp, ngay cả khi target ban đầu cũng được đặt ở mức cao.

## 3. Điều kiện để so sánh target và actual một cách công bằng

Trước khi kết luận có khoảng cách, cần bảo đảm hai giá trị được xác định trên cùng cơ sở. So sánh hai con số được tạo ra từ phạm vi hoặc phương pháp khác nhau có thể dẫn đến quyết định sai.

Các điều kiện cần thống nhất:

1. **Cùng kịch bản rủi ro:** nguyên nhân, sự kiện và tác động phải tương ứng.
2. **Cùng tài sản và phạm vi:** hệ thống, dữ liệu, người dùng, địa điểm và phụ thuộc được xét phải giống nhau hoặc có điều chỉnh rõ ràng.
3. **Cùng khoảng thời gian:** ví dụ đánh giá cho 12 tháng tiếp theo hoặc cho một chu kỳ vận hành cụ thể.
4. **Cùng tiêu chí likelihood và impact:** dùng cùng thang đo, định nghĩa và ngưỡng.
5. **Cùng cách tổng hợp:** cùng ma trận, trọng số, công thức hoặc phương pháp định lượng.
6. **Cùng cách xử lý kiểm soát:** xác định rõ target giả định kiểm soát nào hoạt động và actual có bằng chứng nào.
7. **Cùng đơn vị và nguồn dữ liệu:** nếu dùng tiền tệ, tần suất hoặc chỉ số kỹ thuật, phải dùng cùng đơn vị và quy tắc quy đổi.
8. **Ghi rõ giả định:** nêu điều kiện về nhà cung cấp, nhân sự, cấu hình, nguồn lực và thay đổi có thể ảnh hưởng đến kết quả.

Nếu phạm vi đã thay đổi, không nên cố ép hai mức vào một phép so sánh trực tiếp. Cần cập nhật kịch bản hoặc lập đường cơ sở mới, đồng thời lưu lịch sử để giải thích vì sao mục tiêu hoặc actual thay đổi.

## 4. Xây dựng target residual risk có thể kiểm chứng

Một target chỉ hữu ích khi mô tả kết quả và điều kiện cần đạt. Mục tiêu như “giảm rủi ro xuống thấp” thường chưa đủ rõ để kiểm tra.

Target nên nêu:

- Kịch bản và phạm vi rủi ro được xử lý.
- Mức residual risk mong muốn theo thang đo đã phê duyệt.
- Các biện pháp kiểm soát hoặc hành động cần hoàn thành.
- Phạm vi bao phủ và tiêu chí hiệu lực của từng kiểm soát.
- Thời điểm dự kiến đạt mục tiêu.
- Giả định, phụ thuộc và điều kiện cần để đạt mục tiêu.
- Người chịu trách nhiệm và người có thẩm quyền phê duyệt mục tiêu.
- Cách đo và bằng chứng cần có để xác nhận kết quả.

### Ví dụ tiêu chí target

Thay vì ghi “rủi ro tài khoản đặc quyền ở mức thấp”, có thể mô tả:

> Target residual risk: rủi ro truy cập trái phép vào hệ thống trọng yếu ở mức trung bình hoặc thấp theo ma trận đã phê duyệt sau khi 100% tài khoản đặc quyền thuộc phạm vi được quản lý qua MFA, tài khoản không còn nhu cầu được thu hồi, quyền được rà soát theo lịch và cảnh báo đăng nhập bất thường được xử lý trong thời hạn quy định. Các ngoại lệ phải có owner, biện pháp bù đắp, ngày hết hạn và phê duyệt đúng thẩm quyền.

Mô tả này liên kết mức rủi ro mong muốn với điều kiện kiểm soát có thể kiểm tra. Nếu tiêu chí bao phủ chưa đạt, tổ chức không nên mặc nhiên ghi nhận target đã hoàn thành.

## 5. Xác định actual residual risk bằng bằng chứng

Actual residual risk phải phản ánh tình trạng kiểm soát thực tế. Việc đánh giá nên xem xét ít nhất ba lớp:

### Thiết kế kiểm soát

Kiểm soát có được thiết kế để xử lý đúng nguyên nhân hoặc tác động của kịch bản không? Ví dụ, MFA có bao phủ loại tài khoản có nguy cơ cao không, hay chỉ áp dụng cho nhân viên thông thường?

### Triển khai và phạm vi bao phủ

Kiểm soát đã được triển khai trên toàn bộ phạm vi cần thiết chưa? Có hệ thống cũ, tài khoản dịch vụ, tài khoản khẩn cấp, nhà thầu hoặc môi trường thử nghiệm bị bỏ sót không?

### Hiệu lực vận hành

Kiểm soát có hoạt động nhất quán theo thời gian không? Có được giám sát, rà soát, bảo trì và xử lý ngoại lệ không? Bằng chứng có cho thấy kiểm soát đạt kết quả mong đợi không?

| Loại bằng chứng | Ví dụ | Điều cần xác minh |
|---|---|---|
| Cấu hình | Báo cáo chính sách MFA, cấu hình phân quyền, cấu hình lưu trữ | Cấu hình áp dụng cho đúng phạm vi và môi trường sản xuất |
| Bao phủ | Danh sách tài khoản, hệ thống, thiết bị hoặc dữ liệu thuộc phạm vi | Có tài sản hoặc đối tượng nào bị bỏ sót không |
| Vận hành | Nhật ký, cảnh báo, kết quả rà soát và hồ sơ xử lý | Kiểm soát hoạt động đúng tần suất và được xử lý khi có sai lệch |
| Kiểm thử | Kết quả thử đăng nhập, kiểm tra khôi phục, kiểm thử cấu hình | Kết quả chứng minh mục tiêu kiểm soát đạt được đến đâu |
| Sự cố | Sự cố, near miss, lỗi và phát hiện kiểm toán | Có sự kiện cho thấy giả định hoặc hiệu lực kiểm soát không đúng không |
| Ngoại lệ | Danh sách ngoại lệ, phê duyệt và biện pháp bù đắp | Ngoại lệ có còn hiệu lực, có owner và ngày hết hạn không |

Nếu bằng chứng thiếu hoặc không đáng tin cậy, actual residual risk cần phản ánh sự bất định đó. Không nên tự động đánh giá thấp rủi ro chỉ vì chưa có dữ liệu về sự cố.

## 6. Các nguyên nhân thường tạo ra khoảng cách target–actual

Khoảng cách có thể đến từ nhiều nguyên nhân. Cần tìm nguyên nhân gốc thay vì chỉ ghi nhận “dự án chậm”.

### Biện pháp chưa được triển khai đầy đủ

Một số kiểm soát chưa được cấu hình, chưa triển khai trên toàn bộ hệ thống hoặc chưa hoàn thành kiểm thử. Ví dụ, MFA đã bật cho quản trị viên chính nhưng còn tài khoản dịch vụ và tài khoản khẩn cấp chưa được xử lý.

### Phạm vi kiểm soát không bao phủ kịch bản

Thiết kế có thể chỉ xử lý một phần nguyên nhân hoặc một nhóm tài sản. Ví dụ, giám sát chỉ thu thập nhật ký từ ứng dụng nhưng không có nhật ký của nhà cung cấp định danh, khiến khả năng phát hiện hành vi bất thường thấp hơn dự kiến.

### Kiểm soát triển khai nhưng vận hành không hiệu quả

Nhật ký không được xem xét, cảnh báo không có người xử lý, quyền không được rà soát hoặc bản sao lưu chưa được kiểm thử. Có công cụ không đồng nghĩa có năng lực kiểm soát thực tế.

### Giả định trong kế hoạch không đúng

Target có thể dựa trên giả định nhà cung cấp hỗ trợ tính năng, ngân sách được phê duyệt, nhân sự có kỹ năng hoặc hệ thống cũ có thể nâng cấp. Khi giả định không đúng, kết quả thực tế sẽ lệch khỏi kế hoạch.

### Nguồn lực và phụ thuộc không được quản lý

Thiếu ngân sách, nhân lực, cửa sổ thay đổi, quyền phê duyệt hoặc phụ thuộc nhà cung cấp làm chậm triển khai. Các phụ thuộc cần có owner và mốc kiểm soát riêng.

### Bối cảnh rủi ro thay đổi

Số lượng người dùng tăng, dữ liệu nhạy cảm hơn, hệ thống mở thêm kết nối, xuất hiện kỹ thuật tấn công mới hoặc nhà cung cấp thay đổi dịch vụ có thể làm actual residual risk tăng, ngay cả khi kiểm soát ban đầu vẫn được duy trì.

### Target đặt không thực tế hoặc đo sai

Target có thể quá tham vọng, không tương xứng với nguồn lực hoặc không có tiêu chí đo lường. Cũng có thể target và actual dùng thang điểm, phạm vi hoặc giả định khác nhau, khiến khoảng cách được tính sai.

## 7. Phương pháp phân tích khoảng cách

Một cách phân tích có cấu trúc giúp xác định mức độ chênh lệch, nguồn gốc và quyết định cần thiết.

### Bước 1: Xác nhận đường cơ sở

Xác nhận kịch bản, phạm vi, thời gian, mục tiêu và phương pháp đo. Nếu đường cơ sở thay đổi, ghi rõ phiên bản và lý do.

### Bước 2: Thu thập actual

Thu thập bằng chứng về thiết kế, triển khai, bao phủ và hiệu lực vận hành của các kiểm soát. Cập nhật thay đổi và sự kiện mới kể từ khi đặt target.

### Bước 3: Đánh giá lại residual risk

Đánh giá likelihood và impact dựa trên tình trạng thực tế. Tách rõ kiểm soát đã hoạt động, kiểm soát đang triển khai, kiểm soát chưa có và ngoại lệ.

### Bước 4: So sánh với target

Đặt actual cạnh target theo từng chiều, không chỉ nhìn điểm tổng. Xác định chiều nào vượt mục tiêu: likelihood, impact, phạm vi, thời gian phát hiện, khả năng phục hồi hoặc độ bao phủ kiểm soát.

### Bước 5: Phân tích nguyên nhân

Phân loại nguyên nhân thuộc thiết kế, triển khai, vận hành, nguồn lực, phụ thuộc, giả định, dữ liệu hay thay đổi bối cảnh. Tìm nguyên nhân gốc và kiểm tra liệu có rủi ro liên quan khác bị ảnh hưởng không.

### Bước 6: Xác định phương án và quyết định

Đề xuất biện pháp bổ sung, thay đổi thiết kế, điều chỉnh nguồn lực, biện pháp tạm thời, thay đổi target có căn cứ hoặc chấp nhận rủi ro trong đúng thẩm quyền. Không điều chỉnh target chỉ để làm cho actual có vẻ đạt mục tiêu.

### Bước 7: Giao hành động và theo dõi

Mỗi hành động cần owner, đầu ra, thời hạn, tiêu chí hoàn thành, bằng chứng và cách báo cáo. Xác định thời điểm đánh giá lại actual và điều kiện chuyển cấp.

## 8. Đo lường khoảng cách bằng điểm số và chỉ số

### So sánh theo ma trận định tính

Với thang định tính, có thể so sánh trực tiếp các mức phân loại nếu định nghĩa và phạm vi nhất quán.

| Chiều | Target | Actual | Nhận định |
|---|---|---|---|
| Likelihood | 2 – Ít khả năng | 3 – Có thể | Khả năng xảy ra cao hơn mục tiêu |
| Impact | 3 – Trung bình | 4 – Cao | Tác động tiềm tàng lớn hơn dự kiến |
| Mức tổng hợp | Trung bình | Cao | Chưa đạt target; cần phân tích nguyên nhân |

### So sánh bằng điểm bán định lượng

Nếu tổ chức dùng thang điểm, có thể biểu diễn:

\[
G = R_{actual} - R_{target}
\]

Ví dụ minh họa: target = 6 điểm và actual = 12 điểm thì G = 6 điểm. Kết quả cho thấy actual cao hơn target theo cách chấm điểm đã chọn. Tuy nhiên, nếu điểm được tạo từ ma trận likelihood × impact với thang thứ bậc, “6 điểm chênh lệch” không có nghĩa rủi ro tăng chính xác gấp đôi hoặc tăng một lượng tuyệt đối. Cần xem từng chiều và mức phân loại.

### So sánh theo chỉ số kiểm soát

Với các kiểm soát có tiêu chí vận hành, có thể đo khoảng cách cụ thể:

| Chỉ số | Target | Actual | Khoảng cách |
|---|---:|---:|---:|
| Tài khoản đặc quyền được MFA bảo vệ | 100% | 92% | Thiếu 8 điểm phần trăm |
| Tài khoản không còn nhu cầu đã thu hồi | 100% | 96% | Thiếu 4 điểm phần trăm |
| Cảnh báo nghiêm trọng được xử lý trong SLA | 95% | 80% | Thiếu 15 điểm phần trăm |
| Hệ thống trọng yếu có kiểm thử phục hồi đạt yêu cầu | 100% | 75% | Thiếu 25 điểm phần trăm |

Các chỉ số này không tự thay thế đánh giá rủi ro, nhưng giúp giải thích vì sao actual residual risk chưa đạt target. Cần kiểm tra mẫu số, thời gian đo, ngoại lệ và chất lượng dữ liệu trước khi kết luận.

## 9. Ví dụ: khoảng cách target–actual đối với rủi ro tài khoản đặc quyền

Một tổ chức đánh giá rủi ro chiếm đoạt tài khoản đặc quyền có thể dẫn đến truy cập trái phép vào hệ thống chứa dữ liệu khách hàng. Inherent risk được đánh giá cao. Kế hoạch xử lý gồm triển khai MFA, rà soát quyền, thu hồi tài khoản không còn nhu cầu và giám sát đăng nhập bất thường.

### Target đã được phê duyệt

Sau xử lý, tổ chức đặt target residual risk ở mức trung bình với các điều kiện:

- MFA áp dụng cho toàn bộ tài khoản đặc quyền trong phạm vi.
- Tài khoản không còn nhu cầu được thu hồi.
- Quyền được chủ sở hữu rà soát định kỳ.
- Cảnh báo đăng nhập bất thường được phân công và xử lý trong SLA.
- Ngoại lệ có phê duyệt, biện pháp bù đắp và ngày hết hạn.

### Actual sau khi kiểm tra

Kết quả kiểm tra cho thấy:

| Thành phần | Target | Actual | Phát hiện |
|---|---|---|---|
| MFA | 100% tài khoản đặc quyền | 92% | Một số tài khoản dịch vụ chưa được xử lý |
| Thu hồi quyền | 100% tài khoản không còn nhu cầu | 96% | Còn tài khoản nhà thầu cũ chờ xác nhận owner |
| Rà soát quyền | Hoàn thành theo chu kỳ | 88% hoàn thành đúng hạn | Hai hệ thống chưa có xác nhận của chủ sở hữu |
| Xử lý cảnh báo | 95% trong SLA | 80% trong SLA | Thiếu nhân sự trực và cảnh báo bị phân loại sai |

Vì các điều kiện quan trọng chưa đạt, actual residual risk được đánh giá ở mức cao theo phương pháp minh họa, cao hơn target trung bình.

### Phân tích nguyên nhân và hành động

| Nguyên nhân | Hành động | Owner gợi ý | Bằng chứng đóng |
|---|---|---|---|
| Tài khoản dịch vụ chưa hỗ trợ MFA chuẩn | Thiết kế cơ chế xác thực thay thế hoặc giới hạn quyền và luồng truy cập | Chủ sở hữu IAM | Cấu hình, kiểm thử và danh sách tài khoản bao phủ |
| Tài khoản nhà thầu cũ chưa có owner xác nhận | Đối chiếu hợp đồng, xác nhận chủ sở hữu và thu hồi quyền không cần thiết | Quản lý nhà cung cấp | Danh sách quyền và biên bản xác nhận/thu hồi |
| Rà soát quyền chậm | Thiết lập lịch, nhắc việc và chuyển cấp khi quá hạn | Chủ sở hữu hệ thống | Báo cáo hoàn thành và ngoại lệ được phê duyệt |
| Cảnh báo xử lý chậm | Điều chỉnh phân loại, phân ca trực và kiểm tra SLA | Trưởng nhóm SOC | Báo cáo thời gian xử lý và kết quả kiểm tra mẫu |

Sau khi hành động hoàn tất, tổ chức phải kiểm tra lại các chỉ số và đánh giá residual risk. Chỉ khi bằng chứng cho thấy kiểm soát đạt tiêu chí, actual mới có thể được cập nhật. Nếu vẫn còn ngoại lệ, rủi ro cần được đánh giá và chấp nhận theo đúng thẩm quyền.

## 10. Xử lý khi actual cao hơn target

Khi actual residual risk cao hơn mục tiêu, tổ chức cần chọn cách xử lý dựa trên nguyên nhân, mức độ và thời hạn. Một số lựa chọn:

- **Bổ sung kiểm soát:** khi thiết kế hiện tại chưa xử lý đủ nguyên nhân hoặc tác động.
- **Mở rộng phạm vi:** khi kiểm soát chưa bao phủ một số hệ thống, tài khoản, dữ liệu hoặc nhà cung cấp.
- **Cải thiện vận hành:** khi công cụ có nhưng thiếu giám sát, nhân sự, quy trình hoặc xử lý cảnh báo.
- **Tăng nguồn lực hoặc thay đổi lộ trình:** khi thiếu ngân sách, năng lực hoặc phụ thuộc làm chậm tiến độ.
- **Áp dụng biện pháp tạm thời:** giảm phơi nhiễm trong khi chờ giải pháp dài hạn, ví dụ giới hạn truy cập, tăng giám sát hoặc tạm dừng chức năng rủi ro.
- **Thay đổi hoạt động hoặc tránh rủi ro:** khi không thể giảm rủi ro đến mức chấp nhận bằng biện pháp khả thi.
- **Chuyển cấp hoặc chấp nhận rủi ro:** chỉ khi người có thẩm quyền xem xét căn cứ, tác động và nghĩa vụ; việc chấp nhận không làm biến mất khoảng cách so với target.

Nếu target không còn khả thi do bối cảnh thay đổi, tổ chức có thể đề xuất điều chỉnh target. Việc điều chỉnh phải có căn cứ, đánh giá tác động đến khẩu vị và nghĩa vụ, phê duyệt đúng thẩm quyền và lưu lịch sử. Không được sửa target chỉ để che giấu việc không hoàn thành kế hoạch.

## 11. Xử lý khi actual thấp hơn target

Actual thấp hơn target có thể là kết quả tích cực, nhưng vẫn cần kiểm tra tính hợp lệ:

- Phạm vi actual có bao phủ đầy đủ tài sản và kịch bản không?
- Có dùng cùng thang đo, thời gian và giả định với target không?
- Dữ liệu có thiếu sự cố, ngoại lệ hoặc tài khoản chưa được quản lý không?
- Kiểm soát có thực sự hoạt động hay chỉ có cấu hình trên giấy?
- Mức rủi ro thấp hơn có bền vững khi lưu lượng, dữ liệu hoặc môi trường thay đổi không?

Nếu kết quả tốt hơn dự kiến được xác minh, tổ chức có thể cân nhắc điều chỉnh nguồn lực hoặc cập nhật target cho chu kỳ tiếp theo. Tuy nhiên, không nên tự động giảm kiểm soát cần thiết vì rủi ro có thể tăng lại khi bối cảnh thay đổi.

## 12. Liên kết khoảng cách với khẩu vị và quyết định quản trị

Phân tích target–actual cần trả lời hai câu hỏi riêng:

1. Actual có đạt target đã cam kết không?
2. Actual có nằm trong khẩu vị và giới hạn được phê duyệt không?

Hai câu trả lời có thể khác nhau:

| Actual so với target | Actual so với khẩu vị | Hàm ý quản trị |
|---|---|---|
| Đạt target | Trong khẩu vị | Duy trì kiểm soát và theo dõi theo kế hoạch |
| Chưa đạt target | Trong khẩu vị | Phân tích nguyên nhân, quyết định tiếp tục khắc phục hoặc điều chỉnh kế hoạch có phê duyệt |
| Chưa đạt target | Vượt khẩu vị | Cần xử lý ưu tiên và chuyển cấp theo thẩm quyền; xem xét biện pháp tạm thời |
| Đạt target | Vượt khẩu vị | Target có thể đặt quá cao hoặc khẩu vị/đánh giá cần xem xét; không được kết luận an toàn chỉ vì đạt target |
| Actual thấp hơn target | Trong khẩu vị | Xác minh kết quả, duy trì kiểm soát và cân nhắc tối ưu nguồn lực |

Target là cam kết hoặc kỳ vọng của kế hoạch xử lý; khẩu vị là giới hạn quản trị. Nếu target không đủ để đưa rủi ro vào khẩu vị, kế hoạch cần được thiết kế lại.

## 13. Báo cáo khoảng cách target–actual

Một báo cáo hữu ích nên giúp người ra quyết định hiểu khoảng cách, nguyên nhân, tác động và lựa chọn cần phê duyệt. Báo cáo nên có:

- Kịch bản, tài sản, phạm vi và ngày đánh giá.
- Inherent risk, target residual risk và actual residual risk.
- Phương pháp, thang đo, giả định và giới hạn dữ liệu.
- So sánh likelihood, impact, mức tổng hợp và các chỉ số kiểm soát.
- Nguyên nhân chênh lệch và bằng chứng hỗ trợ.
- Tác động nếu không xử lý hoặc nếu tiếp tục chậm trễ.
- Hành động đề xuất, owner, thời hạn, nguồn lực và biện pháp tạm thời.
- Quyết định cần cấp quản trị xem xét, bao gồm chấp nhận rủi ro hoặc điều chỉnh target nếu phù hợp.
- Thời điểm đánh giá lại và điều kiện chuyển cấp.

### Ví dụ cấu trúc báo cáo tóm tắt

| Trường | Nội dung minh họa |
|---|---|
| Rủi ro | Chiếm đoạt tài khoản đặc quyền |
| Inherent risk | Cao |
| Target residual risk | Trung bình |
| Actual residual risk | Cao |
| Khoảng cách | Actual cao hơn target một mức phân loại |
| Nguyên nhân chính | MFA chưa bao phủ toàn bộ, rà soát quyền chậm, cảnh báo xử lý ngoài SLA |
| Tác động | Khả năng truy cập trái phép vào hệ thống dữ liệu khách hàng vẫn cao hơn mục tiêu |
| Hành động | Xử lý tài khoản dịch vụ, thu hồi quyền cũ, cải thiện quy trình rà soát và SOC |
| Chủ sở hữu | Chủ sở hữu rủi ro hệ thống và các owner kiểm soát liên quan |
| Quyết định cần thiết | Bổ sung nguồn lực và xem xét biện pháp tạm thời |

## 14. Chỉ số theo dõi việc thu hẹp khoảng cách

Có thể dùng các chỉ số để theo dõi tiến triển theo thời gian:

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Mức actual so với target | So sánh theo cùng thang đo và phạm vi | Cho biết đã đạt mục tiêu chưa |
| Tỷ lệ hoàn thành kiểm soát mục tiêu | Số kiểm soát đạt tiêu chí chia cho tổng số kiểm soát mục tiêu | Theo dõi mức triển khai và bao phủ |
| Tỷ lệ kiểm soát vận hành hiệu quả | Số kiểm soát vượt qua kiểm tra chia cho số kiểm soát được kiểm tra | Đánh giá chất lượng vận hành |
| Số ngoại lệ chưa xử lý | Đếm theo mức độ và thời gian tồn tại | Nhận diện phần phơi nhiễm còn lại |
| Thời gian xử lý khoảng cách | Thời gian từ lúc phát hiện đến khi xác minh đạt target | Đo tốc độ khắc phục |
| Số lần gia hạn | Đếm các hành động bị gia hạn và nguyên nhân | Phát hiện kế hoạch thiếu thực tế hoặc phụ thuộc chưa xử lý |
| Tỷ lệ tái phát hiện | Số khoảng trống xuất hiện lại sau khi đóng | Đánh giá tính bền vững của biện pháp |

Không nên tối ưu chỉ số bằng cách hạ target, giảm phạm vi kiểm tra hoặc loại ngoại lệ khỏi mẫu số. Định nghĩa và quy tắc tính phải được duy trì nhất quán, có lịch sử thay đổi và được người có trách nhiệm rà soát.

## 15. Bằng chứng và hồ sơ cần lưu

Để phân tích khoảng cách có thể kiểm tra, hồ sơ nên bao gồm:

- Bản ghi rủi ro và mô tả kịch bản đã được phê duyệt.
- Inherent risk và căn cứ đánh giá ban đầu.
- Target residual risk, tiêu chí đo và giả định.
- Kế hoạch xử lý, thiết kế kiểm soát, owner và thời hạn.
- Bằng chứng triển khai, phạm vi bao phủ và kiểm tra hiệu lực.
- Dữ liệu vận hành, sự cố, ngoại lệ và kết quả kiểm thử.
- Actual residual risk và cách tính/đánh giá.
- Phân tích khoảng cách, nguyên nhân và tác động.
- Quyết định bổ sung biện pháp, gia hạn, điều chỉnh target hoặc chấp nhận rủi ro.
- Báo cáo theo dõi, xác minh kết quả và lịch sử cập nhật.

Hồ sơ cần có phiên bản, thời điểm, người lập, người rà soát và người phê duyệt. Bằng chứng về hệ thống, tài khoản, dữ liệu và nhà cung cấp có thể nhạy cảm; cần phân loại, giới hạn truy cập và lưu theo yêu cầu áp dụng.

## 16. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong phân tích target–actual |
|---|---|
| Chủ sở hữu rủi ro | Xác nhận kịch bản, target, actual, nguyên nhân chênh lệch và kế hoạch xử lý |
| Chủ sở hữu tài sản/dịch vụ | Cung cấp phạm vi, giá trị, phụ thuộc và tác động nghiệp vụ |
| Owner kiểm soát | Triển khai, vận hành, cung cấp bằng chứng và xử lý sai lệch của kiểm soát |
| Công nghệ/vận hành | Cung cấp cấu hình, nhật ký, kết quả kiểm thử và thông tin thay đổi |
| An toàn thông tin | Đánh giá kiểm soát bảo mật, mối đe dọa và hiệu lực giảm rủi ro |
| Risk/GRC | Duy trì phương pháp, thách thức giả định, kiểm tra tính nhất quán và tổng hợp khoảng cách |
| Compliance/pháp chế | Xác định nghĩa vụ và đánh giá hệ quả nếu actual vượt yêu cầu |
| Ban điều hành/người có thẩm quyền | Phê duyệt nguồn lực, ngoại lệ, điều chỉnh target và chấp nhận rủi ro theo thẩm quyền |
| Kiểm toán nội bộ | Đánh giá độc lập tính phù hợp và hiệu lực của cơ chế quản trị, đo lường và báo cáo |

Người triển khai kiểm soát cần cung cấp bằng chứng, nhưng quyết định chấp nhận rủi ro phải thuộc đúng người có thẩm quyền. Risk/GRC có thể phản biện và giám sát; kiểm toán nội bộ duy trì vai trò bảo đảm độc lập.

## 17. Những sai lệch thường gặp

- **Đặt target mơ hồ:** không có tiêu chí bao phủ, thời hạn hoặc bằng chứng nên không thể xác minh đã đạt hay chưa.
- **Coi target là khẩu vị:** đạt target nhưng actual vẫn vượt giới hạn chấp nhận.
- **Coi dự án hoàn thành là actual đã đạt:** chưa kiểm tra phạm vi và hiệu lực vận hành.
- **So sánh khác phạm vi:** target chỉ áp dụng một nhóm hệ thống nhưng actual tính trên toàn bộ hoặc ngược lại.
- **Dùng thang đo khác nhau:** thay đổi ma trận hoặc định nghĩa mà không hiệu chỉnh.
- **Chỉ nhìn điểm tổng:** bỏ qua việc likelihood hoặc impact tăng mạnh ở một chiều.
- **Bỏ qua ngoại lệ:** tính kiểm soát là hoàn thành dù còn nhiều tài khoản hoặc hệ thống chưa được bao phủ.
- **Không cập nhật khi bối cảnh thay đổi:** actual tăng do tài sản, dữ liệu hoặc mối đe dọa thay đổi nhưng báo cáo vẫn dùng giả định cũ.
- **Điều chỉnh target để che khoảng cách:** hạ mục tiêu mà không có căn cứ hoặc phê duyệt.
- **Chấp nhận rủi ro không đúng thẩm quyền:** dùng quyết định của owner kiểm soát thay cho phê duyệt của người có thẩm quyền.
- **Đóng hành động thiếu bằng chứng:** đánh dấu hoàn thành nhưng không kiểm tra kết quả.

## 18. Liên hệ với các khung và phương pháp

Các khung quản trị và tiêu chuẩn cung cấp nguyên tắc để tổ chức thiết lập tiêu chí, đánh giá rủi ro, xử lý và theo dõi kết quả:

- **ISO/IEC 27001** yêu cầu tổ chức có quy trình đánh giá và xử lý rủi ro an toàn thông tin, xác định tiêu chí chấp nhận và duy trì thông tin dạng văn bản về kết quả. Việc so sánh target–actual có thể hỗ trợ theo dõi hiệu quả xử lý và cải tiến.
- **ISO/IEC 27005** cung cấp hướng dẫn quản lý rủi ro an toàn thông tin, bao gồm đánh giá, xử lý, chấp nhận và theo dõi rủi ro. Phân tích khoảng cách giúp xác định biện pháp có đạt kết quả dự kiến không.
- **NIST SP 800-30** hỗ trợ đánh giá khả năng xảy ra và tác động; có thể dùng cùng dữ liệu kiểm soát để cập nhật actual residual risk.
- **NIST Cybersecurity Framework 2.0** hỗ trợ xác định hồ sơ hiện tại, hồ sơ mục tiêu và ưu tiên cải thiện. Việc so sánh kết quả hiện tại với mục tiêu giúp tổ chức điều chỉnh hành động theo bối cảnh.
- **COBIT** hỗ trợ liên kết mục tiêu quản trị, quản lý rủi ro và hiệu quả kiểm soát với mục tiêu doanh nghiệp.

Các khung tham chiếu không bắt buộc một công thức duy nhất để tính khoảng cách target–actual. Tổ chức cần định nghĩa thang đo, tiêu chí, bằng chứng và cơ chế phê duyệt phù hợp với phương pháp quản trị của mình.

## Kết luận

Khoảng cách giữa target và actual cho biết mức rủi ro còn lại hiện tại có đạt kết quả mà tổ chức mong muốn sau xử lý hay không. Target residual risk phải được mô tả bằng tiêu chí và giả định có thể kiểm chứng; actual residual risk phải dựa trên kiểm soát đã triển khai, phạm vi bao phủ, hiệu lực vận hành và bối cảnh hiện tại.

Phân tích có ý nghĩa cần so sánh cùng kịch bản, phạm vi, thời gian và phương pháp; xem xét cả likelihood, impact, chỉ số kiểm soát và ngoại lệ; tìm nguyên nhân gốc; sau đó giao hành động, nguồn lực, thời hạn và cấp quyết định phù hợp. Đạt target không tự động có nghĩa actual nằm trong khẩu vị, và việc điều chỉnh target không thể thay thế xử lý khoảng trống. Bằng chứng và lịch sử quyết định giúp tổ chức giải trình, theo dõi và cải thiện quản trị rủi ro an toàn thông tin.
